import json
import os
import tempfile
from pathlib import Path
from agentnix.config.loader import read_json
from agentnix.config.validation import validate
from agentnix.errors import StackError


def atomic_write(path: Path, content: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp = tempfile.mkstemp(prefix=".agentnix-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_json(path: Path, value: dict) -> None:
    atomic_write(path, json.dumps(value, indent=2, sort_keys=True) + "\n")


def empty_lock(system: str) -> dict:
    return {
        "schemaVersion": 1,
        "system": system,
        "agents": {},
        "plugins": {},
        "sources": {},
        "pins": {},
    }


def read_lock(path: Path, system: str) -> dict:
    value = read_json(path) if path.exists() else empty_lock(system)
    validate(value, "lock")
    if value["system"] != system:
        raise StackError("This lockfile belongs to a different platform; use a separate lockfile")
    return value
