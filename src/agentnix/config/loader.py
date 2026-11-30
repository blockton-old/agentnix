import json
from pathlib import Path
from agentnix.agents.registry import agent_id, get
from agentnix.config.merge import merge
from agentnix.config.validation import validate
from agentnix.errors import StackError

DEFAULT = {
    "schemaVersion": 1,
    "mode": "managed",
    "agents": {},
    "providers": {},
    "mcp": {},
    "skills": {},
    "prompts": {},
    "plugins": {},
    "updates": {},
}


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise StackError(f"Cannot read valid JSON from {path}") from exc
    if not isinstance(data, dict):
        raise StackError(f"Expected an object in {path}")
    return data


def _normalize_agent_names(config: dict) -> None:
    agents = config.get("agents", {})
    if "zcode-cli" in agents:
        if "zcode" in agents:
            raise StackError("Use one agent entry for the ZCode CLI: agents.zcode-cli")
        agents["zcode"] = agents.pop("zcode-cli")
    for section in ("mcp", "skills", "prompts", "plugins"):
        for item in config.get(section, {}).values():
            if "agents" in item:
                item["agents"] = list(dict.fromkeys(map(agent_id, item["agents"])))


def load(global_path: Path, project: Path | None = None, profile: str | None = None) -> dict:
    raw = read_json(global_path) if global_path.exists() else {}
    validate(raw, partial=True)
    _normalize_agent_names(raw)
    result = merge(DEFAULT, raw)
    if profile:
        if profile not in raw.get("profiles", {}):
            raise StackError(f"Unknown profile: {profile}")
        selected_profile = raw["profiles"][profile]
        _normalize_agent_names(selected_profile)
        result = merge(result, selected_profile)
    if project:
        override = read_json(project / ".agentnix/config.json")
        validate(override, partial=True)
        _normalize_agent_names(override)
        for name, server in override.get("mcp", {}).items():
            if "auth" in server or "auth" in result["mcp"].get(name, {}):
                raise StackError(
                    f"Authenticated MCP server {name} must be configured at user scope"
                )
        user_lock = result.pop("lockFile", None)
        if user_lock and "lockFile" in override:
            user_path = (global_path.parent / Path(user_lock).expanduser()).resolve()
            project_path = (project / Path(override["lockFile"]).expanduser()).resolve()
            if user_path == project_path:
                raise StackError("Project lockFile must differ from the user lockFile")
        result = merge(result, override)
        for name, plugin in list(result["plugins"].items()):
            if (
                plugin.get("enable", True)
                and plugin.get("mode", "native") == "native"
                and "agents" in plugin
                and "agents" not in override.get("plugins", {}).get(name, {})
            ):
                targets = [
                    agent
                    for agent in plugin.get("agents", [])
                    if "project" in get(agent).capabilities()["nativePluginScopes"]
                ]
                if targets:
                    plugin["agents"] = targets
                else:
                    del result["plugins"][name]
    result.pop("profiles", None)
    validate(result)
    return result
