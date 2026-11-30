import json
from copy import deepcopy

from agentnix.config.rendering import assign, lookup
from agentnix.errors import StackError


DEFAULTS = {
    "codex": {
        "approvalPolicy": (("approval_policy",), "on-request"),
        "approvalsReviewer": (("approvals_reviewer",), "auto_review"),
        "sandboxMode": (("sandbox_mode",), "workspace-write"),
    },
    "claude-code": {
        "allow": (("permissions", "allow"), ["Bash(git status *)", "Bash(git diff *)"]),
        "ask": (("permissions", "ask"), ["Bash(git push *)"]),
        "deny": (("permissions", "deny"), ["Bash(git push --force *)", "Bash(git push -f *)"]),
    },
}


def render(
    agent_id: str, agent_config: dict, *, defaults: bool, current=None, owned=None
) -> tuple[dict, dict]:
    native = deepcopy(agent_config.get("settings", {}))
    options = agent_config.get("permissions", {})
    fields = DEFAULTS.get(agent_id)
    if fields is None:
        if "permissions" in agent_config:
            raise StackError(f"{agent_id} does not support managed permissions")
        return native, {}

    unsupported = options.keys() - fields.keys() - {"enable"}
    if unsupported:
        raise StackError(
            f"Unsupported permissions for {agent_id}: {', '.join(sorted(unsupported))}"
        )
    if not options.get("enable", True):
        return native, {}

    applied = {}
    for option, (path, default) in fields.items():
        existing = lookup(native, path)
        if option in options:
            value = options[option]
            if existing["present"] and existing["value"] != value:
                raise StackError(
                    f"{agent_id} permissions.{option} conflicts with settings.{'.'.join(path)}"
                )
        elif defaults and not existing["present"]:
            record = (owned or {}).get(json.dumps(list(path)))
            original = record["original"] if record else lookup(current or {}, path)
            if original["present"]:
                continue
            value = default
        else:
            continue
        applied[option] = deepcopy(value)
        assign(native, path, {"present": True, "value": deepcopy(value)})
    return native, applied
