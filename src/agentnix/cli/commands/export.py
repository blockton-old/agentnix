import copy
import shutil
import tempfile
from pathlib import Path
from agentnix.errors import StackError
from agentnix.integrations import mcp
from agentnix.state.lockfile import read_lock, write_json
from agentnix.service import native_system
from agentnix.updates.builder import Builder
from agentnix.state.locking import locked


def export_environment(paths, config, destination: Path, dry_run=False, builder=None):
    if dry_run:
        return _export_environment(paths, config, destination, True, builder or Builder())
    lockfile = paths.lockfile(config)
    with locked(paths.state), locked(lockfile.parent / ("." + lockfile.name + ".guard")):
        if (paths.state / "pending.json").exists():
            raise StackError("Recover the interrupted transaction before exporting")
        return _export_environment(paths, config, destination, False, builder or Builder())


def _export_environment(paths, config, destination: Path, dry_run, builder):
    destination = destination.expanduser().absolute()
    if destination.exists():
        raise StackError("Export destination already exists")
    lockfile = paths.lockfile(config)
    lock = read_lock(lockfile, native_system())
    if dry_run:
        return {
            "dryRun": True,
            "destination": str(destination),
            "includes": ["manifest", "lockfile", "recipe and content artifacts"],
            "excludes": ["credentials", "sessions", "configuration backups"],
        }
    for provider in config["providers"].values():
        # Values are references only. Never copy credential-file contents.
        if not isinstance(provider.get("credential"), dict):
            raise StackError("Export requires credential references")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".agentnix-export-", dir=destination.parent) as temp:
        root = Path(temp) / "environment"
        root.mkdir(mode=0o700)
        artifact_root = root / ".agentnix" if paths.project else root
        artifact_root.mkdir(exist_ok=True)
        portable = copy.deepcopy(config)
        portable["mcp"] = mcp.managed_servers(portable["mcp"], paths.project)
        portable["mode"] = "managed"
        portable["updates"] = {"enable": False}
        missing = [
            name
            for name, value in config["agents"].items()
            if value.get("enable", True) and name not in lock["agents"]
        ]
        if missing:
            raise StackError(
                "Resolve every enabled application before exporting: " + ", ".join(missing)
            )
        portable["lockFile"] = (
            ".agentnix/agentnix.lock.json" if paths.project else "agentnix.lock.json"
        )
        for kind in ("skills", "prompts"):
            for name, value in config[kind].items():
                if value.get("enable", True):
                    entry = lock["sources"].get(kind + "-" + name)
                    if not entry or entry["source"] != value["source"]:
                        raise StackError("Apply content source changes before exporting")
        for name, value in config["plugins"].items():
            if value.get("enable", True):
                entry = lock["plugins"].get(name)
                if not entry or (
                    value.get("version") and value["version"].removeprefix("v") != entry["version"]
                ):
                    raise StackError("Resolve enabled plugin versions before exporting")
        for name, value in portable["mcp"].items():
            if (
                value.get("enable", True)
                and lock.get("mcp", {}).get(name, {}).get("request") != value
            ):
                raise StackError("Apply MCP configuration changes before exporting")
        lock["mcp"] = {
            name: entry
            for name, entry in lock.get("mcp", {}).items()
            if name in portable["mcp"] and portable["mcp"][name].get("enable", True)
        }
        portable.pop("runtimePackages", None)
        portable.pop("runtimeVersions", None)
        portable.pop("runtimeLockFile", None)
        portable.pop("schedulerManagedExternally", None)
        artifacts = {}
        for entry in lock["agents"].values():
            artifacts[entry["recipe"]["path"]] = entry["recipe"]["narHash"]
        for kind in ("plugins", "sources"):
            for entry in lock[kind].values():
                artifacts[entry["path"]] = entry.get("narHash", entry.get("hash"))
        for relative in artifacts:
            source = (lockfile.parent / relative).resolve()
            if not source.is_relative_to(lockfile.parent.resolve()) or not source.is_dir():
                raise StackError("Export artifact is missing or outside the lockfile directory")
            expected = artifacts[relative]
            if expected and expected.startswith("sha256-") and builder.hash(source) != expected:
                raise StackError("Export artifact hash mismatch")
            if expected and not expected.startswith("sha256-"):
                import hashlib

                files = list(source.iterdir())
                if (
                    len(files) != 1
                    or not files[0].is_file()
                    or hashlib.sha256(files[0].read_bytes()).hexdigest() != expected
                ):
                    raise StackError("Export prompt artifact hash mismatch")
            target = artifact_root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, target, symlinks=True)
        for name, entry in lock.get("mcp", {}).items():
            value = copy.deepcopy(entry["definition"])
            for key in ("schemaVersion", "name", "description", "catalog"):
                value.pop(key, None)
            portable["mcp"][name] = value
        for kind in ("skills", "prompts"):
            for name, value in portable[kind].items():
                entry = lock["sources"].get(kind + "-" + name)
                if entry:
                    path = entry["path"] + ("/" + name + ".md" if kind == "prompts" else "")
                    value["source"] = {
                        "type": "local",
                        "path": (".agentnix/" if paths.project else "") + path,
                    }
        write_json(artifact_root / "config.json", portable)
        write_json(artifact_root / "agentnix.lock.json", lock)
        if paths.project:
            write_json(root / "config.json", {"schemaVersion": 1})
        (root / "README.md").write_text(
            "# Exported AI environment\n\nRun `agentnix --config ./config.json "
            + ("--project . " if paths.project else "")
            + "apply`. Supply the referenced credentials separately. Nix may need network access to rebuild package outputs.\n"
        )
        shutil.move(root, destination)
    return {"destination": str(destination), "artifacts": len(artifacts)}
