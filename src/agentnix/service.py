"""Application orchestration. Presentation lives in cli/, host mappings in agents/."""

import copy
import json
import platform
import shutil
import uuid
from pathlib import Path
from agentnix.agents.registry import get, selected
from agentnix.config.loader import read_json
from agentnix.config.rendering import parse
from agentnix.errors import StackError
from agentnix.integrations import mcp, permissions, skills, prompts
from agentnix.integrations.plugins import registry as plugin_registry
from agentnix.providers.registry import render as render_provider
from agentnix.sources.local import resolve as resolve_content
from agentnix.state.generations import Transactions, text_change, change
from agentnix.state.lockfile import empty_lock, read_lock
from agentnix.state.locking import locked
from agentnix.state.ownership import Document, Link, plan
from agentnix.updates.builder import Builder
from agentnix.updates.engine import Engine
from agentnix.updates.activation import create_runtime
from agentnix.updates.scheduler import validate as validate_schedule
from agentnix.updates import scheduler


def native_system():
    machine = platform.machine()
    return {"x86_64": "x86_64-linux", "aarch64": "aarch64-linux"}.get(machine, machine + "-linux")


def preflight(config, project=None):
    enabled = selected(config)
    validate_schedule(config.get("updates", {}), config["mode"])
    if project:
        for name, server in config["mcp"].items():
            if "auth" not in server or not server.get("enable", True):
                continue
            for target in enabled.keys() & set(server["agents"]):
                native = config["agents"][target].get("settings", {}).get(enabled[target].mcpKey)
                if isinstance(native, dict) and name in native:
                    raise StackError(
                        f"Authenticated MCP server {name} must be configured at user scope"
                    )
    for section in ("mcp", "skills", "prompts", "plugins"):
        entries = (
            mcp.managed_servers(config[section], project) if section == "mcp" else config[section]
        )
        for name, item in entries.items():
            if not item.get("enable", True):
                continue
            if section == "mcp":
                mcp.definition(item)
            for target in item["agents"]:
                if target not in enabled:
                    raise StackError(f"{section}.{name} targets disabled application {target}")
                agent = get(target)
                if (
                    section == "plugins"
                    and item.get("mode") == "skills-only"
                    and not agent.skillsPath
                ):
                    raise StackError(f"{target} has no tested skills discovery path")
                if section == "mcp" and not agent.mcpKey:
                    raise StackError(f"{target} has no native MCP configuration adapter")
                if section == "mcp" and "auth" in item and target not in mcp.BEARER_AGENTS:
                    raise StackError(f"{target} does not support MCP bearer authentication")
                if section in ("skills", "prompts") and not agent.capabilities()[section]:
                    raise StackError(f"{target} has no supported {section} adapter")
            if section == "plugins":
                plugin = plugin_registry.get(name)
                if item.get("mode", "native") == "native":
                    for target in item["agents"]:
                        if target not in plugin.NATIVE:
                            raise StackError(
                                f"Native {name} integration is unsupported for {target}"
                            )

    # User-supplied native settings must also keep credentials out of generated/store files.
    def check(value):
        if isinstance(value, dict):
            for key, item in value.items():
                normalized = key.lower().replace("_", "").replace("-", "")
                if (
                    normalized.endswith(("apikey", "apitoken", "accesstoken", "password", "secret"))
                    or normalized
                    in {
                        "apikey",
                        "apitoken",
                        "accesstoken",
                        "authorization",
                        "password",
                        "secret",
                    }
                ) and isinstance(item, str):
                    if item and not item.startswith(("{env:", "${")):
                        raise StackError(
                            "Literal credentials are forbidden in settings; use credential references"
                        )
                check(item)
        elif isinstance(value, list):
            for item in value:
                check(item)

    for item in config["agents"].values():
        check(item.get("settings", {}))
    return enabled


class Service:
    def __init__(self, paths, config, builder=None):
        self.paths, self.config = paths, config
        self.builder = builder or Builder()
        self.enabled = preflight(config, paths.project)

    def inspection(self):
        lock = read_lock(self.paths.lockfile(self.config), native_system())
        active_path = self.paths.state / "active-lock.json"
        active = read_lock(active_path, native_system()) if active_path.exists() else None
        return {
            "mode": self.config["mode"],
            "scope": str(self.paths.project or "global"),
            "agents": {
                name: {
                    "version": lock["agents"].get(name, {}).get("version"),
                    "activeVersion": (active or {}).get("agents", {}).get(name, {}).get("version"),
                    "preparedVersion": lock["agents"].get(name, {}).get("version"),
                    "capabilities": agent.capabilities(),
                }
                for name, agent in self.enabled.items()
            },
            "plugins": {
                k: {"version": v.get("version"), "rev": v.get("rev")}
                for k, v in lock["plugins"].items()
            },
            "pendingRecovery": (self.paths.state / "pending.json").exists(),
        }

    def preview(self, operation="apply", names=None, plugins=None):
        # A dry run intentionally does not fetch sources, evaluate flakes, or create directories.
        docs, policies = self._basic_documents()
        integrations = {
            kind: mcp.managed_servers(self.config[kind], self.paths.project)
            if kind == "mcp"
            else self.config[kind]
            for kind in ("mcp", "skills", "prompts", "plugins")
        }
        pending = any(
            value.get("enable", True)
            for entries in integrations.values()
            for value in entries.values()
        )
        _, summary = plan(
            self.paths.state, docs, [], adopt=True, partial=pending, project=self.paths.project
        )
        manifest = self.paths.state / "ownership.json"
        owned = read_json(manifest).get("documents", {}) if manifest.exists() else {}
        adoption = [
            str(doc.path)
            for doc in docs
            if doc.path.exists() and str(doc.path.absolute()) not in owned
        ]
        return {
            "dryRun": True,
            "operation": operation,
            "mode": self.config["mode"],
            "agents": list(self.enabled if names is None else names),
            "plugins": list(self.config["plugins"]) if plugins is None else plugins,
            "configuration": summary,
            **({"permissions": policies} if policies else {}),
            "requiresAdoption": sorted(set(adoption)),
            "configurationComplete": not pending,
            "integrations": [
                {
                    "kind": kind,
                    "name": name,
                    "agents": value.get("agents", []),
                    "enable": value.get("enable", True),
                    "mode": value.get("mode", "native"),
                    **({"authentication": "bearer"} if "auth" in value else {}),
                }
                for kind, entries in integrations.items()
                for name, value in entries.items()
            ],
            "note": "Basic setting changes and ownership conflicts are checked locally. Integration targets are listed separately; their file-level diff requires source resolution during apply.",
        }

    def _basic_documents(self):
        docs = []
        policies = {}
        defaults = self.paths.project is None
        manifest = self.paths.state / "ownership.json"
        owned = read_json(manifest).get("documents", {}) if defaults and manifest.exists() else {}
        for name, agent in self.enabled.items():
            item = self.config["agents"][name]
            current, fields = {}, {}
            if (
                defaults
                and name in permissions.DEFAULTS
                and item.get("permissions", {}).get("enable", True)
            ):
                path = agent.config_path(self.paths.home, None)
                if path.is_file() and not path.is_symlink():
                    current = parse(path.read_text(), agent.format)
                fields = owned.get(str(path.absolute()), {}).get("fields", {})
            settings, controls = permissions.render(
                name, item, defaults=defaults, current=current, owned=fields
            )
            if controls:
                policies[name] = controls
            if settings:
                docs.append(
                    Document(
                        agent.config_path(self.paths.home, self.paths.project),
                        settings,
                        agent.format,
                    )
                )
            docs.extend(
                render_provider(agent, item, self.config, self.paths.home, self.paths.project)
            )
        return docs, policies

    def _declare_renamed_zcode(self, binding, prepared, active):
        records = [entry for entry in (prepared, active) if entry]
        if any(entry["output"] == binding for entry in records) or not any(
            entry["recipe"]["attribute"] == "zcode" for entry in records
        ):
            return None
        # Home Manager's default now points to the renamed package. Preserve the prepared lock.
        base = Engine(self.paths, {**self.config, "agents": {"zcode": {}}}, self.builder)
        base.lock = empty_lock(base.system)
        candidate, _ = base.prepare(["zcode"])
        record = candidate["agents"]["zcode"]
        return record if record["output"] == binding else None

    def apply(
        self,
        *,
        update_names=None,
        update_plugins=None,
        adopt=False,
        configuration_only=False,
        activate=True,
        pin=None,
    ):
        if pin and update_names:
            declared = self.config["agents"][update_names[0]].get("version")
            if declared and declared != pin:
                raise StackError(
                    "The requested pin conflicts with the configured version; edit the configuration first"
                )
        state, lockfile = self.paths.state, self.paths.lockfile(self.config)
        with locked(state), locked(lockfile.parent / ("." + lockfile.name + ".guard")):
            transaction = Transactions(
                state, self.paths.project, external=(lockfile, *scheduler.unit_paths(self.paths))
            )
            transaction.recover()
            documents, _ = self._basic_documents()
            links = []
            previous_timers = scheduler.active_units(state)
            owner_file = state / "mode.json"
            if owner_file.exists() and read_json(owner_file)["mode"] != self.config["mode"]:
                raise StackError(
                    "This environment already belongs to the other installation mode; use a separate state directory"
                )
            candidate = read_lock(lockfile, native_system())
            outputs = {}
            declared_records = {}
            prior_active = read_lock(state / "active-lock.json", native_system())
            if not configuration_only and self.enabled:
                engine = Engine(self.paths, self.config, self.builder)
                names = list(update_names) if update_names is not None else list(self.enabled)
                # Ensure every enabled application is initialized before assembling an environment.
                missing = [
                    name
                    for name in self.enabled
                    if name not in candidate["agents"] and name not in names
                ]
                candidate, outputs = engine.prepare(names, update=update_names is not None, pin=pin)
                if missing:
                    engine.lock = candidate
                    candidate, extra = engine.prepare(missing)
                    outputs.update(extra)
            elif configuration_only:
                if self.config["mode"] == "declarative":
                    bindings = self.config.get("runtimePackages", {})
                    if set(self.enabled) - set(bindings):
                        raise StackError(
                            "Declarative activation requires Home Manager runtime package bindings"
                        )
                    missing = [name for name in self.enabled if name not in candidate["agents"]]
                    if self.config.get("runtimeLockFile"):
                        supplied_path = Path(self.config["runtimeLockFile"])
                        supplied = read_lock(supplied_path, native_system())
                        for name in self.enabled:
                            entry = supplied["agents"].get(name)
                            if not entry or entry["output"] != bindings[name]:
                                continue
                            if name not in missing and any(
                                record and record["output"] == bindings[name]
                                for record in (
                                    candidate["agents"].get(name),
                                    prior_active["agents"].get(name),
                                )
                            ):
                                continue
                            source = supplied_path.parent / entry["recipe"]["path"]
                            if not source.resolve().is_relative_to(supplied_path.parent.resolve()):
                                raise StackError("Consumer recipe escapes its lock directory")
                            if self.builder.hash(source) != entry["recipe"]["narHash"]:
                                raise StackError("Consumer recipe artifact hash mismatch")
                            dest = lockfile.parent / entry["recipe"]["path"]
                            if not dest.exists():
                                dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                                shutil.copytree(source, dest, symlinks=True)
                            if self.builder.hash(dest) != entry["recipe"]["narHash"]:
                                raise StackError("Consumer recipe destination hash mismatch")
                            declared_records[name] = entry
                            if name in missing:
                                candidate["agents"][name] = copy.deepcopy(entry)
                                missing.remove(name)
                    if missing:
                        engine = Engine(self.paths, self.config, self.builder)
                        engine.lock = candidate
                        candidate, _ = engine.prepare(missing)
                        for name in missing:
                            if candidate["agents"][name]["output"] != bindings[name]:
                                raise StackError(
                                    "Declared package differs from its recipe; prepare and import the consumer lock before activation"
                                )
                    if "zcode" in self.enabled and not self.config.get("runtimeLockFile"):
                        record = self._declare_renamed_zcode(
                            bindings["zcode"],
                            candidate["agents"].get("zcode"),
                            prior_active["agents"].get("zcode"),
                        )
                        if record:
                            declared_records["zcode"] = record
                for name, value in (
                    self.config.get("runtimePackages", {})
                    if self.config["mode"] == "declarative"
                    else {k: v["output"] for k, v in prior_active["agents"].items()}
                ).items():
                    if name in self.enabled:
                        outputs[name] = Path(value)
            candidate["agents"] = {
                k: v for k, v in candidate["agents"].items() if k in self.enabled
            }
            candidate["sources"] = {}
            if pin and update_names:
                candidate["pins"][update_names[0]] = pin
            notices = []
            commands = {}
            for name, output in outputs.items():
                agent = self.enabled[name]
                item = self.config["agents"][name]
                environment = copy.deepcopy(item.get("environment", {}))
                provider = self.config["providers"].get(item.get("provider"))
                if provider:
                    reference = provider["credential"]
                    variable = reference.get(
                        "env", f"AGENTNIX_{item['provider'].upper().replace('-', '_')}_KEY"
                    )
                    environment[variable] = reference
                    if name == "claude-code":
                        environment["ANTHROPIC_API_KEY"] = reference
                commands[agent.executable] = {
                    "command": [str(agent.command_path(output))],
                    "environment": environment,
                }
            enabled_plugins = {
                k: v for k, v in self.config["plugins"].items() if v.get("enable", True)
            }
            candidate["plugins"] = {
                k: v for k, v in candidate["plugins"].items() if k in enabled_plugins
            }
            versions = {name: value["version"] for name, value in candidate["agents"].items()}
            if configuration_only:
                if self.config["mode"] == "declarative":
                    versions.update(
                        {name: record["version"] for name, record in declared_records.items()}
                    )
                    versions.update(self.config.get("runtimeVersions", {}))
                else:
                    if set(self.enabled) - set(outputs):
                        raise StackError("Apply enabled applications before updating plugins")
                    versions.update(
                        {name: item["version"] for name, item in prior_active["agents"].items()}
                    )
            for name, value in enabled_plugins.items():
                plugin = plugin_registry.get(name)
                source, entry = plugin.prepare(
                    self.builder,
                    lockfile,
                    candidate["plugins"].get(name),
                    update=name in (update_plugins or []),
                    version=value.get("version"),
                )
                candidate["plugins"][name] = entry
                docs, additions, messages = plugin.render(source, value, self.paths, versions)
                documents.extend(docs)
                links.extend(additions)
                notices.extend(messages)
            base = self.paths.project or self.paths.config.parent
            for kind, validator in (("skills", skills.validate), ("prompts", prompts.validate)):
                for name, value in self.config[kind].items():
                    if not value.get("enable", True):
                        continue
                    source = resolve_content(value["source"], kind, self.builder.runner, base)
                    validated = validator(source)
                    content_name = validated if kind == "skills" else name + ".md"
                    # Snapshot local/catalog content so later edits cannot silently alter an active generation.
                    if source.is_dir():
                        for child in source.rglob("*"):
                            if child.is_symlink() and (
                                Path(child.readlink()).is_absolute()
                                or not child.resolve().is_relative_to(source.resolve())
                            ):
                                raise StackError(
                                    "Content symlinks must be relative and remain inside their source directory"
                                )
                        nar_hash = self.builder.hash(source)
                    else:
                        import hashlib

                        nar_hash = hashlib.sha256(source.read_bytes()).hexdigest()
                    import hashlib

                    dest = (
                        lockfile.parent
                        / "agentnix-artifacts"
                        / (kind + "-" + hashlib.sha256((name + nar_hash).encode()).hexdigest()[:24])
                    )
                    if not dest.exists():
                        dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                        if source.is_dir():
                            shutil.copytree(source, dest, symlinks=True)
                        else:
                            dest.mkdir()
                            shutil.copy2(source, dest / (name + ".md"))
                    if source.is_dir() and self.builder.hash(dest) != nar_hash:
                        raise StackError("Content artifact hash mismatch")
                    target = dest if source.is_dir() else dest / (name + ".md")
                    if not source.is_dir() and (
                        not target.is_file()
                        or hashlib.sha256(target.read_bytes()).hexdigest() != nar_hash
                    ):
                        raise StackError("Prompt artifact hash mismatch")
                    candidate["sources"][kind + "-" + name] = {
                        "path": str(dest.relative_to(lockfile.parent)),
                        "hash": nar_hash,
                        "source": value["source"],
                    }
                    for agent_name in value["agents"]:
                        links.append(
                            Link(
                                self.enabled[agent_name].content_path(
                                    kind, self.paths.home, self.paths.project
                                )
                                / content_name,
                                target,
                            )
                        )
            mcp_commands = {}
            resolved_mcp = {}
            previous_mcp = candidate.get("mcp", {})
            candidate["mcp"] = {}
            managed_mcp = mcp.managed_servers(self.config["mcp"], self.paths.project)
            for name, value in managed_mcp.items():
                if not value.get("enable", True):
                    continue
                old_entry = previous_mcp.get(name, {})
                entry = (
                    copy.deepcopy(old_entry["definition"])
                    if "auth" not in value and old_entry.get("request") == value
                    else mcp.definition(value)
                )
                entry.pop("catalog", None)
                resolved_mcp[name] = entry
                candidate["mcp"][name] = {
                    "request": copy.deepcopy(value),
                    "definition": copy.deepcopy(entry),
                }
                if value.get("catalog") == "filesystem" and not entry.get("args"):
                    raise StackError("Filesystem MCP requires explicit allowed directory arguments")
                command = entry.get("command")
                if "package" in entry:
                    result = json.loads(
                        self.builder.nix(
                            "build",
                            "--no-link",
                            "--json",
                            entry["source"]["flake"] + "#" + entry["package"],
                        )
                    )
                    output = Path(result[0]["outputs"]["out"])
                    command = str(output / "bin" / entry["command"])
                    if not Path(command).is_file():
                        raise StackError(
                            f"{name}: the catalog package no longer provides its expected executable"
                        )
                    self.builder.root(output, state / "roots" / ("mcp-" + uuid.uuid4().hex))
                mcp_commands[name] = command
                if "auth" in entry:
                    commands["mcp-" + name] = {
                        "remoteMcp": {key: entry[key] for key in ("transport", "url", "auth")}
                    }
                elif entry.get("transport", "stdio") == "stdio":
                    commands["mcp-" + name] = {
                        "command": [command],
                        "environment": entry.get("environment", {}),
                    }
            runtime = create_runtime(state, commands)
            import os

            launcher = os.environ.get("AGENTNIX_COMMAND") or shutil.which("agentnix")
            if launcher and str(Path(launcher)).startswith("/nix/store/"):
                cli_output = Path("/nix/store") / Path(launcher).parts[3]
                self.builder.root(cli_output, state / "roots" / cli_output.name)
            for name, value in managed_mcp.items():
                if not value.get("enable", True):
                    continue
                command = (
                    str(runtime / "bin" / ("mcp-" + name))
                    if "mcp-" + name in commands
                    else mcp_commands[name]
                )
                for agent_name in value["agents"]:
                    documents.append(
                        mcp.render(
                            name, resolved_mcp[name], self.enabled[agent_name], self.paths, command
                        )
                    )
            schedule_links, _timer = scheduler.prepare(self.paths, self.config)
            links.extend(schedule_links)
            changes, summary = plan(
                state, documents, links, adopt=adopt, project=self.paths.project
            )
            if documents or links:
                self.builder.check_configuration(
                    outputs, documents, links, changes, self.paths, self.config
                )
            changes.extend(
                [
                    text_change(owner_file, json.dumps({"mode": self.config["mode"]}) + "\n"),
                    text_change(lockfile, json.dumps(candidate, indent=2, sort_keys=True) + "\n"),
                ]
            )
            if runtime and activate:
                active = copy.deepcopy(candidate)
                prior = read_lock(state / "active-lock.json", native_system())
                for name, output in outputs.items():
                    matches = [
                        record
                        for record in (
                            candidate["agents"].get(name),
                            prior["agents"].get(name),
                            declared_records.get(name),
                        )
                        if record
                        and record["output"] == str(output)
                        and record["version"] == versions[name]
                    ]
                    if not matches:
                        raise StackError(
                            "Activated packages do not match the consumer lock; rebuild Home Manager with lockSource"
                        )
                    active["agents"][name] = copy.deepcopy(matches[0])
                changes.append(
                    text_change(state / "active-lock.json", json.dumps(active, indent=2) + "\n")
                )
                changes.append(change(state / "current", {"kind": "link", "value": str(runtime)}))
            if not activate:
                # Stage lock metadata only. Configuration and active package pointers stay untouched.
                changes = [
                    c
                    for c in changes
                    if c["path"] in {str(lockfile.absolute()), str(owner_file.absolute())}
                ]
                summary = []
            generation = transaction.commit(
                changes, label="update" if update_names is not None or update_plugins else "apply"
            )
            if activate:
                notices.extend(
                    scheduler.reconcile(
                        previous_timers, scheduler.active_units(state), self.builder.runner
                    )
                )
            return {
                "generation": generation,
                "mode": self.config["mode"],
                "configuration": summary,
                "versions": {k: v["version"] for k, v in candidate["agents"].items()},
                "notices": notices,
                "activated": activate,
                "path": str(state / "current/bin") if runtime else None,
            }
