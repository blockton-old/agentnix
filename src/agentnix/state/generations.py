"""Write-ahead file transactions shared by configuration and package activation."""

import json
import os
import uuid
from pathlib import Path
from agentnix.errors import StackError
from agentnix.state.lockfile import atomic_write, write_json
from agentnix.state.paths import check_project_parent


def capture(path: Path) -> dict:
    if path.is_symlink():
        return {"kind": "link", "value": os.readlink(path)}
    if path.is_file():
        return {"kind": "file", "value": path.read_text(), "mode": path.stat().st_mode & 0o777}
    if path.exists():
        raise StackError(f"Refusing to replace a directory: {path}")
    return {"kind": "absent"}


def materialize(path: Path, item: dict) -> None:
    kind = item["kind"]
    if kind == "absent":
        path.unlink(missing_ok=True)
    elif kind == "file":
        atomic_write(path, item["value"], item.get("mode", 0o600))
    elif kind == "link":
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = path.parent / f".agentnix-{uuid.uuid4().hex}"
        try:
            temporary.symlink_to(item["value"])
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    else:
        raise StackError("Corrupt transaction entry")


def change(path: Path, after: dict) -> dict:
    return {"path": str(path.absolute()), "before": capture(path), "after": after}


def text_change(path: Path, text: str, mode: int = 0o600) -> dict:
    return change(path, {"kind": "file", "value": text, "mode": mode})


class Transactions:
    def __init__(self, state: Path, project: Path | None = None, *, external=()):
        self.state = state
        self.project = project
        self.external = {path.absolute() for path in external}
        self.journal = state / "pending.json"

    def _check_target(self, path: Path):
        check_project_parent(path, self.project)
        if self.project and not (
            path.is_relative_to(self.project)
            or path.is_relative_to(self.state.absolute())
            or path in self.external
        ):
            raise StackError(f"Transaction target is outside the selected project: {path}")

    def recover(self) -> bool:
        if not self.journal.exists():
            return False
        journal = json.loads(self.journal.read_text())
        if journal["status"] == "pending":
            for item in journal["changes"]:
                self._check_target(Path(item["path"]))
            for item in reversed(journal["changes"]):
                current = capture(Path(item["path"]))
                if current not in (item["before"], item["after"]):
                    raise StackError(
                        f"Recovery conflict at {item['path']}; restore or back up this file first"
                    )
                materialize(Path(item["path"]), item["before"])
        self.journal.unlink()
        return True

    def commit(self, changes: list[dict], *, label: str) -> str | None:
        self.recover()
        changes = [entry for entry in changes if entry["before"] != entry["after"]]
        if not changes:
            return None
        for entry in changes:
            self._check_target(Path(entry["path"]))
            if capture(Path(entry["path"])) != entry["before"]:
                raise StackError(f"Concurrent edit detected at {entry['path']}")
        generation = uuid.uuid4().hex
        last = self.state / "last.json"
        changes.append(text_change(last, json.dumps({"generation": generation}) + "\n"))
        journal = {
            "schemaVersion": 1,
            "status": "pending",
            "generation": generation,
            "label": label,
            "changes": changes,
        }
        write_json(self.journal, journal)
        try:
            for entry in changes:
                self._check_target(Path(entry["path"]))
                if capture(Path(entry["path"])) != entry["before"]:
                    raise StackError(f"Concurrent edit detected at {entry['path']}")
                materialize(Path(entry["path"]), entry["after"])
            journal["status"] = "committed"
            write_json(self.state / "generations" / generation / "transaction.json", journal)
            write_json(self.journal, journal)
            self.journal.unlink()
        except Exception:
            self.recover()
            raise
        return generation

    def rollback(self, dry_run: bool = False, *, restore_runtime=None) -> dict:
        if not dry_run:
            self.recover()
        last = self.state / "last.json"
        if not last.exists():
            raise StackError("No generation is available to roll back")
        generation = json.loads(last.read_text())["generation"]
        previous = json.loads(
            (self.state / "generations" / generation / "transaction.json").read_text()
        )
        changes = []
        for item in reversed(previous["changes"]):
            path = Path(item["path"])
            if path == last:
                continue
            self._check_target(path)
            if capture(path) != item["after"]:
                raise StackError(
                    f"Rollback conflict at {item['path']}; file changed since activation"
                )
            changes.append(change(path, item["before"]))
        if not dry_run:
            if restore_runtime:
                for entry in changes:
                    target = entry["after"]
                    if (
                        entry["path"] == str((self.state / "current").absolute())
                        and target["kind"] == "link"
                    ):
                        entry["after"] = {
                            **target,
                            "value": str(restore_runtime(Path(target["value"]))),
                        }
            self.commit(changes, label=f"rollback:{generation}")
        return {"generation": generation, "files": [c["path"] for c in changes], "dryRun": dry_run}
