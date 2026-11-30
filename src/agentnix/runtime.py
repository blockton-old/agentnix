"""Resolve credential references only immediately before executing a child."""

import json
import os
import re
from pathlib import Path
from agentnix.errors import StackError


def environment(references: dict) -> dict:
    result = os.environ.copy()
    for name, reference in references.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise StackError("Invalid environment variable name")
        if "env" in reference:
            if reference["env"] not in os.environ:
                raise StackError(f"Required environment variable is unset: {reference['env']}")
            result[name] = os.environ[reference["env"]]
        else:
            try:
                result[name] = Path(reference["file"]).expanduser().read_text().rstrip("\r\n")
            except OSError as exc:
                raise StackError(f"Cannot read credential file for {name}") from exc
        if "\x00" in result[name]:
            raise StackError(f"Invalid credential format for {name}")
    return result


def execute(spec_path: Path, arguments: list[str]):
    spec = json.loads(spec_path.read_text())
    if "remoteMcp" in spec:
        if arguments:
            raise StackError("An authenticated MCP launcher takes no arguments")
        from agentnix.integrations.mcp import definition
        from agentnix.integrations.mcp_bridge import run

        server = definition(spec["remoteMcp"])
        reference = server["auth"]["bearerToken"]
        run(server["url"], environment({"AGENTNIX_MCP_TOKEN": reference})["AGENTNIX_MCP_TOKEN"])
        return
    env = environment(spec["environment"])
    command = [*spec["command"], *arguments]
    os.execvpe(command[0], command, env)
