import json
from urllib.parse import urlsplit
from agentnix.resources import data_path
from agentnix.errors import StackError
from agentnix.state.ownership import Document


BEARER_AGENTS = {"codex", "opencode"}


def definition(value):
    result = {}
    if "catalog" in value:
        path = data_path("catalog") / "mcp" / (value["catalog"] + ".json")
        if not path.exists():
            raise StackError(f"Unknown MCP catalog entry: {value['catalog']}")
        result = json.loads(path.read_text())
    result.update(value)
    if result.get("transport", "stdio") == "http":
        if not result.get("url"):
            raise StackError("A Streamable HTTP MCP server requires a URL")
        if result.get("environment"):
            raise StackError(
                "MCP environment mappings require stdio; use auth.bearerToken for remote credentials"
            )
        if "auth" in result:
            try:
                url = urlsplit(result["url"])
                host, _ = url.hostname, url.port
            except ValueError:
                raise StackError("Invalid authenticated MCP endpoint") from None
            if not host or url.username is not None or url.password is not None:
                raise StackError(
                    "Authenticated MCP endpoints need a hostname and no URL credentials"
                )
            if url.scheme != "https" and not (
                url.scheme == "http" and host in {"localhost", "127.0.0.1", "::1"}
            ):
                raise StackError("Authenticated MCP endpoints require HTTPS outside loopback")
        result.pop("package", None)
    elif "auth" in result:
        raise StackError("MCP bearer authentication requires Streamable HTTP")
    elif not result.get("command"):
        raise StackError("A stdio MCP server requires a command or a catalog entry")
    if result.get("package") and not result.get("source", {}).get("flake"):
        raise StackError("Packaged MCP servers require a pinned flake source")
    return result


def managed_servers(servers, project):
    return {name: entry for name, entry in servers.items() if not project or "auth" not in entry}


def render(name, value, agent, paths, command=None):
    value = definition({**value, **({"command": command} if command else {})})
    if not agent.mcpKey:
        raise StackError(f"{agent.id} does not have a supported native MCP adapter")
    transport = value.get("transport", "stdio")
    if "auth" in value:
        if paths.project or agent.id not in BEARER_AGENTS:
            raise StackError("MCP bearer authentication requires user scope and Codex or OpenCode")
        if not command:
            raise StackError(f"Authenticated MCP server {name} requires its managed launcher")
        transport = "stdio"
    entry = (
        {"url": value["url"]}
        if transport == "http"
        else {
            "command": command or value.get("command"),
            "args": [] if "auth" in value else value.get("args", []),
        }
    )
    if transport == "stdio" and not entry["command"]:
        raise StackError(f"MCP server {name} needs an executable")
    path = agent.config_path(paths.home, paths.project)
    format = agent.format
    fields = None
    if agent.id in ("opencode", "mimo"):
        entry = (
            {"type": "remote", "url": value["url"], "enabled": True}
            if transport == "http"
            else {"type": "local", "command": [entry["command"], *entry["args"]], "enabled": True}
        )
    elif agent.id == "pi":
        path = (
            paths.project / ".pi/mcp.json" if paths.project else paths.home / ".pi/agent/mcp.json"
        )
    elif agent.id == "codex":
        reference = value.get("auth", {}).get("bearerToken", {})
        if "env" in reference:
            entry["env_vars"] = [reference["env"]]
    elif agent.id == "claude-code":
        path = paths.project / ".mcp.json" if paths.project else paths.home / ".claude.json"
        entry["type"] = "http" if transport == "http" else "stdio"
    elif agent.id == "kimi":
        path = (paths.project or paths.home) / ".kimi-code/mcp.json"
        format = "json"
        entry["type"] = "http" if transport == "http" else "stdio"
    elif agent.id == "zcode":
        entry["type"] = "http" if transport == "http" else "stdio"
        fields = {"features": {"mcp": True}, "mcp": {"servers": {name: entry}}}
    elif transport == "http":
        entry = {"httpUrl": value["url"]}
    return Document(path, fields or {agent.mcpKey: {name: entry}}, format)
