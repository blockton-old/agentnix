from agentnix.errors import StackError
from agentnix.integrations.plugins import superpowers


def get(name):
    if name != "superpowers":
        raise StackError(f"Unknown plugin: {name}")
    return superpowers
