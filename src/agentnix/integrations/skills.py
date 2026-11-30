from pathlib import Path
import re
import yaml
from agentnix.errors import StackError


def validate(path: Path):
    file = path / "SKILL.md"
    if not file.is_file():
        raise StackError(f"Skill source has no SKILL.md: {path}")
    text = file.read_text()
    try:
        metadata = yaml.safe_load(text.split("---", 2)[1]) if text.startswith("---\n") else None
    except (ValueError, yaml.YAMLError, IndexError) as exc:
        raise StackError(f"Invalid skill metadata: {file}") from exc
    if (
        not isinstance(metadata, dict)
        or not isinstance(metadata.get("name"), str)
        or not isinstance(metadata.get("description"), str)
        or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(metadata.get("name", "")))
        or not metadata.get("description")
    ):
        raise StackError(f"Skill needs a valid name and description: {file}")
    return metadata["name"]
