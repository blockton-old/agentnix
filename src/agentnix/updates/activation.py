import os
import shlex
import shutil
import hashlib
import json
from pathlib import Path
from agentnix.errors import StackError
from agentnix.state.lockfile import write_json


def create_runtime(state: Path, commands: dict) -> Path:
    launcher = os.environ.get("AGENTNIX_COMMAND") or shutil.which("agentnix")
    shell = shutil.which("sh")
    if not launcher or not shell:
        raise StackError("Install agentnix and a POSIX shell before generating runtime launchers")
    identity = hashlib.sha256(
        json.dumps([launcher, shell, commands], sort_keys=True).encode()
    ).hexdigest()[:24]
    directory = state / "environments" / identity
    ready = (directory / ".ready").exists()
    if not ready:
        (directory / "bin").mkdir(parents=True, mode=0o700, exist_ok=True)
    for name, spec in commands.items():
        spec_path = directory / f"{name}.json"
        executable = directory / "bin" / name
        script = (
            f'#!{shell}\nexec {shlex.quote(launcher)} _exec {shlex.quote(str(spec_path))} "$@"\n'
        )
        if ready:
            try:
                valid = (
                    not spec_path.is_symlink()
                    and not executable.is_symlink()
                    and json.loads(spec_path.read_text()) == spec
                    and executable.read_text() == script
                    and executable.stat().st_mode & 0o777 == 0o700
                )
            except (OSError, ValueError):
                valid = False
            if not valid:
                raise StackError(
                    "Managed runtime generation was modified; restore it from backup before reapplying"
                )
        else:
            write_json(spec_path, spec)
            executable.write_text(script)
            executable.chmod(0o700)
    if not ready:
        (directory / ".ready").touch()
    return directory


def restore_runtime(state: Path, runtime: Path) -> Path:
    binaries = runtime / "bin"
    if (
        runtime.resolve().parent != (state / "environments").resolve()
        or not (runtime / ".ready").is_file()
        or not (binaries / "zcode").is_file()
        or (binaries / "zcode-cli").exists()
    ):
        return runtime

    # Regenerate launcher names while preserving the historical commands and their references.
    commands = {
        ("zcode-cli" if executable.name == "zcode" else executable.name): json.loads(
            (runtime / f"{executable.name}.json").read_text()
        )
        for executable in binaries.iterdir()
    }
    return create_runtime(state, commands)
