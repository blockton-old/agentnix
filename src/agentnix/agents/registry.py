from importlib import import_module
from agentnix.errors import StackError

NAMES = (
    "codex",
    "claude-code",
    "pi",
    "omp",
    "zcode",
    "mimo",
    "deepseek-harness",
    "opencode",
    "gemini",
    "qwen",
    "kimi",
)


def agent_id(name: str) -> str:
    return "zcode" if name == "zcode-cli" else name


def get(name: str):
    if name not in NAMES:
        raise StackError(f"Unknown application: {name}")
    return import_module(f"agentnix.agents.{name.replace('-', '_')}.adapter").AGENT


def selected(config: dict):
    return {
        name: get(name) for name, value in config["agents"].items() if value.get("enable", True)
    }
