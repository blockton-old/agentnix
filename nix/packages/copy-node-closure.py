"""Copy the installed production dependency graph without registry resolution.

pnpm deploy --legacy discards the workspace lock and attempts network resolution.
Walk the already installed, locked graph instead, preserving per-package versions.
"""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path


def matches(values, current):
    if not values:
        return True
    if "!" + current in values:
        return False
    positive = [value for value in values if not value.startswith("!")]
    return not positive or current in positive or "any" in positive


def deploy(entry, destination, cpu):
    workspace = Path.cwd().resolve()
    pending, metadata, dependencies = [entry.resolve()], {}, {}
    while pending:
        package = pending.pop()
        if package in metadata:
            continue
        if not package.is_relative_to(workspace):
            raise ValueError("A production dependency escapes the build workspace")
        manifest = json.loads((package / "package.json").read_text())
        metadata[package] = manifest
        resolved = {}
        optional = manifest.get("optionalDependencies", {})
        peer = manifest.get("peerDependencies", {})
        for name in {**peer, **manifest.get("dependencies", {}), **optional}:
            found = next(
                (
                    base / "node_modules" / name
                    for base in (package, *package.parents)
                    if (base / "node_modules" / name / "package.json").is_file()
                ),
                None,
            )
            if found is None:
                if name in optional or name in peer:
                    continue
                raise ValueError(
                    f"Missing locked production dependency: {manifest['name']} -> {name}"
                )
            found = found.resolve()
            child = json.loads((found / "package.json").read_text())
            if not all(
                matches(child.get(key), value)
                for key, value in [("os", "linux"), ("cpu", cpu), ("libc", "glibc")]
            ):
                continue
            resolved[name] = found
            pending.append(found)
        dependencies[package] = resolved
    targets = {
        source: destination
        / "packages"
        / hashlib.sha256(str(source.relative_to(workspace)).encode()).hexdigest()[:20]
        for source in metadata
    }
    for source, target in targets.items():
        shutil.copytree(
            source,
            target,
            symlinks=True,
            ignore=shutil.ignore_patterns("node_modules", ".git", "*.map", "test", "tests"),
        )
    for source, entries in dependencies.items():
        for name, dependency in entries.items():
            link = targets[source] / "node_modules" / name
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(os.path.relpath(targets[dependency], link.parent))
    (destination / "entry").symlink_to(os.path.relpath(targets[entry.resolve()], destination))


if __name__ == "__main__":
    deploy(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
