import json
import re
from pathlib import Path
from agentnix.errors import StackError


def fetch(url: str, revision: str, runner) -> tuple[Path, str]:
    if not url.startswith("https://") or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise StackError("Git sources require an HTTPS URL and an exact 40-character commit")
    value = json.loads(
        runner.run(
            [
                "nix",
                "flake",
                "prefetch",
                "--json",
                "--extra-experimental-features",
                "nix-command flakes",
                f"git+{url}?rev={revision}",
            ],
            env=runner.build_environment(),
        )
    )
    return Path(value["storePath"]), value["hash"]


def subdirectory(root: Path, subdir: str = ".") -> Path:
    child = (root / subdir).resolve()
    if not child.is_relative_to(root.resolve()) or not child.exists():
        raise StackError("Source subdirectory must exist inside the selected source")
    return child
