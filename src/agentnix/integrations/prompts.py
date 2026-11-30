from pathlib import Path
from agentnix.errors import StackError


def validate(path: Path):
    if not path.is_file() or path.suffix != ".md" or not path.read_text().strip():
        raise StackError("Prompt sources must be nonempty Markdown files")
