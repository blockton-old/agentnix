from agentnix.updates import scheduler
from agentnix.errors import StackError
import pytest


def test_schedule_uses_resolved_manifest_and_no_shell(paths, config, monkeypatch):
    monkeypatch.setenv("AGENTNIX_COMMAND", "/nix/store/fixture/bin/agentnix")
    config["updates"] = {
        "enable": True,
        "schedule": "daily",
        "activate": True,
        "plugins": ["superpowers"],
    }
    links, timer = scheduler.prepare(paths, config)
    service = links[0].target.read_text()
    assert '"/nix/store/fixture/bin/agentnix"' in service
    assert '"update" "--all" "--plugins" "superpowers"' in service
    assert "--no-activate" not in service
    assert "sh -c" not in service
    assert timer.startswith("agentnix-") and timer.endswith(".timer")


def test_disabling_schedule_stops_previous_timer():
    calls = []

    class RecordingRunner:
        def run(self, args, **kwargs):
            calls.append(args)

    scheduler.reconcile({"agentnix-test.timer": "/old"}, {}, RecordingRunner())
    assert ["systemctl", "--user", "stop", "agentnix-test.timer"] in calls
    assert ["systemctl", "--user", "daemon-reload"] in calls


def test_unchanged_schedule_is_idempotent():
    class UnusedRunner:
        def run(self, *args, **kwargs):
            raise AssertionError("An unchanged schedule must not restart")

    assert scheduler.reconcile({"timer": "same"}, {"timer": "same"}, UnusedRunner()) == []


def test_systemd_arguments_escape_expansion_and_reject_newlines():
    assert scheduler.quote('a%$"') == '"a%%$$\\""'
    with pytest.raises(StackError):
        scheduler.quote("argument\nExecStart=bad")
