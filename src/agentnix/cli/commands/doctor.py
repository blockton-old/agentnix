import json
from pathlib import Path
from agentnix.state.lockfile import read_lock
from agentnix.service import native_system
from agentnix.errors import StackError
from agentnix.integrations import mcp
from agentnix.runtime import environment


def diagnose(service, probe_mcp=False):
    findings = []
    paths = service.paths
    prepared = read_lock(paths.lockfile(service.config), native_system())
    active_file = paths.state / "active-lock.json"
    lock = read_lock(active_file, native_system()) if active_file.exists() else prepared
    if active_file.exists() and lock != prepared:
        findings.append(
            {
                "level": "info",
                "message": "Prepared lock differs from the active generation; apply or rebuild to activate it",
            }
        )
    if (paths.state / "pending.json").exists():
        findings.append(
            {
                "level": "error",
                "message": "An interrupted transaction needs recovery; run apply or rollback",
            }
        )
    for name in service.enabled:
        entry = lock["agents"].get(name)
        if not entry and name not in service.config.get("runtimePackages", {}):
            findings.append(
                {"level": "error", "message": f"{name}: package has not been resolved; run apply"}
            )
        elif entry and not Path(entry["output"]).exists():
            findings.append(
                {
                    "level": "error",
                    "message": f"{name}: Nix output is missing; run apply to rebuild",
                }
            )
    references = {}
    for agent_id in service.enabled:
        agent = service.config["agents"][agent_id]
        references.update(agent.get("environment", {}))
        provider = agent.get("provider")
        if provider:
            references["AGENTNIX_" + provider.upper().replace("-", "_")] = service.config[
                "providers"
            ][provider]["credential"]
    servers = mcp.managed_servers(service.config["mcp"], paths.project)
    for server in servers.values():
        if server.get("enable", True):
            references.update(server.get("environment", {}))
    try:
        environment(references)
    except StackError as exc:
        findings.append({"level": "error", "message": str(exc)})
    for name, server in servers.items():
        if "auth" in server and server.get("enable", True):
            try:
                environment({"AGENTNIX_MCP_TOKEN": server["auth"]["bearerToken"]})
            except StackError as exc:
                findings.append({"level": "error", "message": f"{name}: {exc}"})
    for name, plugin in service.config["plugins"].items():
        if not plugin.get("enable", True):
            continue
        if name not in lock["plugins"]:
            findings.append({"level": "error", "message": f"{name}: plugin has not been resolved"})
        else:
            entry = lock["plugins"][name]
            source = paths.lockfile(service.config).parent / entry["path"]
            from agentnix.integrations.plugins import superpowers

            try:
                if not source.resolve().is_relative_to(
                    paths.lockfile(service.config).parent.resolve()
                ):
                    raise StackError("Plugin artifact is outside the lock directory")
                if service.builder.hash(source) != entry["narHash"]:
                    raise StackError("Plugin artifact hash mismatch")
                for agent in plugin["agents"]:
                    superpowers.detect_native_duplicates(agent, paths)
                    if plugin.get("mode", "native") == "native":
                        superpowers.validate_host(source, agent)
            except (StackError, OSError, ValueError):
                findings.append(
                    {
                        "level": "error",
                        "message": f"{name}: locked resources or registration are invalid; restore artifacts and run apply",
                    }
                )
            if not (source / "skills/using-superpowers/SKILL.md").exists():
                findings.append(
                    {"level": "error", "message": f"{name}: skill resources are missing"}
                )
            findings.append(
                {
                    "level": "info",
                    "message": f"{name}: restart target applications after changes; native trust/approval may still be required",
                }
            )
    manifest = paths.state / "ownership.json"
    if manifest.exists():
        from agentnix.config.rendering import parse, lookup
        from agentnix.state.generations import capture

        owned = json.loads(manifest.read_text())
        for name, value in owned["documents"].items():
            try:
                current = parse(Path(name).read_text(), value["format"])
                if any(
                    lookup(current, tuple(json.loads(key))) != record["value"]
                    for key, record in value["fields"].items()
                ):
                    findings.append(
                        {"level": "error", "message": f"Managed fields changed externally: {name}"}
                    )
            except (OSError, StackError):
                findings.append(
                    {
                        "level": "error",
                        "message": f"Managed configuration is missing or invalid: {name}",
                    }
                )
        for name, value in owned["links"].items():
            if capture(Path(name)) != value["value"]:
                findings.append(
                    {"level": "error", "message": f"Managed link changed externally: {name}"}
                )
    if probe_mcp:
        from agentnix.integrations.probe import stdio

        for name, value in servers.items():
            if not value.get("enable", True):
                continue
            entry = lock.get("mcp", {}).get(name, {}).get("definition") or mcp.definition(value)
            if entry.get("transport", "stdio") != "stdio":
                findings.append(
                    {"level": "info", "message": f"{name}: remote MCP probe is not supported"}
                )
                continue
            command = entry.get("command")
            # The applied native configuration records the exact built executable.
            runtime = paths.state / "current/bin" / ("mcp-" + name)
            if runtime.exists():
                command = str(runtime)
            elif "package" in entry:
                findings.append(
                    {
                        "level": "error",
                        "message": f"{name}: apply its runtime wrapper before probing",
                    }
                )
                continue
            try:
                result = stdio(
                    [command, *entry.get("args", [])], env=environment(entry.get("environment", {}))
                )
                findings.append(
                    {"level": "info", "message": f"{name}: MCP handshake passed", **result}
                )
            except (StackError, OSError) as exc:
                findings.append(
                    {
                        "level": "error",
                        "message": f"{name}: "
                        + (str(exc) if isinstance(exc, StackError) else "cannot start MCP server"),
                    }
                )
    return {
        "ok": not any(item["level"] == "error" for item in findings),
        "findings": findings,
        "verification": "Local structure and credential presence only; no model calls or host trust bypass.",
    }
