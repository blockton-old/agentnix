from pathlib import Path
from agentnix.errors import StackError
from agentnix.resources import data_path
from agentnix.sources.git import fetch, subdirectory


def resolve(source: dict, kind: str, runner, base: Path) -> Path:
    if source["type"] == "catalog":
        name = source["name"]
        root = data_path("catalog") / kind
        return subdirectory(root, name if kind == "skills" else name + ".md")
    if source["type"] == "local":
        path = Path(source["path"]).expanduser()
        root = path if path.is_absolute() else base / path
        if not root.exists():
            raise StackError(f"Local source does not exist: {root}")
        return subdirectory(root, source.get("subdir", "."))
    root, _ = fetch(source["url"], source["rev"], runner)
    return subdirectory(root, source.get("subdir", "."))
