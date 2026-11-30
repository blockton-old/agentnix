"""Opt-in real update, native startup, export/restore, and rollback in private homes."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

cli, agent, version = sys.argv[1:]
original = hashlib.sha256(Path("flake.lock").read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix="agentnix-upstream-") as directory:
    root = Path(directory)
    environment = {
        key: value
        for key, value in os.environ.items()
        if key in {"PATH", "SSL_CERT_FILE", "NIX_SSL_CERT_FILE", "NIX_CONFIG"}
    }
    environment.update(
        HOME=str(root / "home"),
        XDG_CONFIG_HOME=str(root / "config"),
        XDG_STATE_HOME=str(root / "state"),
        XDG_CACHE_HOME=str(root / "cache"),
    )
    (root / "home").mkdir()

    def run(*args):
        result = subprocess.run(
            [cli, *args],
            env=environment,
            cwd=root,
            capture_output=True,
            text=True,
            timeout=14400,
        )
        if result.returncode:
            print(result.stderr, file=sys.stderr, end="", flush=True)
            result.check_returncode()
        print(result.stdout, end="", flush=True)
        return json.loads(result.stdout)

    executable = run("list", "--json")[agent]["executable"]
    run("init", "--agents", agent)
    run("apply")
    lockfile = root / "state/agentnix/agentnix.lock.json"
    before = json.loads(lockfile.read_text())["agents"][agent]
    if version == "latest":
        run("update", agent)
    else:
        run("pin", agent, version)
    after = json.loads(lockfile.read_text())["agents"][agent]
    assert before["version"] != after["version"], (
        "Target matches the base version; select another exact release to exercise update and rollback"
    )
    assert run("status", "--json")["agents"][agent]["activeVersion"] == after["version"]
    arguments = (
        ["--smoke-test"] if agent == "omp" else ["--help" if agent == "zcode" else "--version"]
    )
    subprocess.run(
        [str(root / "state/agentnix/current/bin" / executable), *arguments],
        env=environment,
        cwd=root,
        check=True,
        timeout=120,
    )
    run("doctor", "--json")
    run("export", str(root / "export"))
    run("rollback")
    assert json.loads(lockfile.read_text())["agents"][agent] == before
    assert run("status", "--json")["agents"][agent]["activeVersion"] == before["version"]

    environment.update(
        HOME=str(root / "restored-home"),
        XDG_CONFIG_HOME=str(root / "restored-config"),
        XDG_STATE_HOME=str(root / "restored-state"),
    )
    (root / "restored-home").mkdir()
    manifest = str(root / "export/config.json")
    run("--config", manifest, "apply")
    assert (
        run("--config", manifest, "status", "--json")["agents"][agent]["activeVersion"]
        == after["version"]
    )
    subprocess.run(
        [str(root / "restored-state/agentnix/current/bin" / executable), *arguments],
        env=environment,
        cwd=root,
        check=True,
        timeout=120,
    )
    print(
        f"Verified {agent}: {before['version']} -> {after['version']}, rollback, and exported restoration"
    )
assert hashlib.sha256(Path("flake.lock").read_bytes()).hexdigest() == original
