"""Optional per-user systemd scheduling for standalone managed installations."""

import copy
import hashlib
import json
import os
import shutil
from pathlib import Path
from agentnix.errors import StackError
from agentnix.state.lockfile import write_json
from agentnix.state.ownership import Link
from agentnix.state.paths import native_config_home


def validate(settings: dict, mode: str):
    if settings.get("activate") and mode != "managed":
        raise StackError("Automatic activation is available only in managed mode")
    schedule = settings.get("schedule", "daily")
    if any(character in schedule for character in ("\n", "\r", "\x00")):
        raise StackError("A schedule must be a single systemd OnCalendar expression")


def quote(argument):
    if any(c in str(argument) for c in ("\n", "\r", "\x00")):
        raise StackError("Systemd command arguments must be single-line values")
    return (
        '"'
        + str(argument)
        .replace("%", "%%")
        .replace("$", "$$")
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        + '"'
    )


def unit_paths(paths):
    name = "agentnix-" + hashlib.sha256(str(paths.state).encode()).hexdigest()[:12]
    root = native_config_home(paths.home) / "systemd/user"
    return (
        root / (name + ".service"),
        root / (name + ".timer"),
        root / "timers.target.wants" / (name + ".timer"),
    )


def prepare(paths, config):
    if config.get("schedulerManagedExternally") or not config.get("updates", {}).get("enable"):
        return [], None
    launcher = os.environ.get("AGENTNIX_COMMAND") or shutil.which("agentnix")
    if not launcher:
        raise StackError("Install agentnix before enabling scheduled updates")
    value = copy.deepcopy(config)
    value["lockFile"] = str(paths.lockfile(config))
    for kind in ("skills", "prompts"):
        for entry in value[kind].values():
            if not entry.get("enable", True):
                continue
            source = entry["source"]
            if source["type"] == "local":
                path = Path(source["path"]).expanduser()
                source["path"] = str(
                    path if path.is_absolute() else (paths.project or paths.config.parent) / path
                )
    identity = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:24]
    directory = paths.state / "schedules" / identity
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    manifest = directory / "config.json"
    write_json(manifest, value)
    command = [
        launcher,
        "--config",
        str(manifest),
        "--state-dir",
        str(paths.state),
        "update",
        "--all",
    ]
    if paths.project:
        command[1:1] = ["--project", str(paths.project), "--resolved-config"]
    selected = config["updates"].get("plugins", [])
    if selected:
        command += ["--plugins", *selected]
    if not config["updates"].get("activate", False):
        command += ["--no-activate"]
    service_file, timer_file, enabled_timer = unit_paths(paths)
    (directory / "update.service").write_text(
        "[Unit]\nDescription=Update AI applications\n[Service]\nType=oneshot\nExecStart="
        + " ".join(map(quote, command))
        + "\n"
    )
    (directory / "update.timer").write_text(
        "[Unit]\nDescription=Schedule AI application updates\n[Timer]\nOnCalendar="
        + config["updates"].get("schedule", "daily")
        + "\nPersistent=true\nRandomizedDelaySec=15m\nUnit="
        + service_file.name
        + "\n[Install]\nWantedBy=timers.target\n"
    )
    # A dedicated state-directory suffix allows independent environments.
    return [
        Link(service_file, directory / "update.service"),
        Link(timer_file, directory / "update.timer"),
        Link(enabled_timer, directory / "update.timer"),
    ], timer_file.name


def active_units(state):
    manifest = state / "ownership.json"
    if not manifest.exists():
        return {}
    links = json.loads(manifest.read_text()).get("links", {})
    return {
        Path(name).name: record["value"]["value"]
        for name, record in links.items()
        if name.endswith(".timer") and Path(name).name.startswith("agentnix-")
    }


def reconcile(before, after, runner):
    if before == after:
        return []
    try:
        for timer in before.keys() - after.keys():
            runner.run(["systemctl", "--user", "stop", timer], timeout=15)
        runner.run(["systemctl", "--user", "daemon-reload"], timeout=15)
        for timer in after:
            runner.run(["systemctl", "--user", "restart", timer], timeout=15)
        return ["User update timers reconciled"]
    except StackError:
        return [
            "Timer files changed. A user systemd session is unavailable; log in again or run systemctl --user daemon-reload and start/stop the agentnix timer."
        ]
