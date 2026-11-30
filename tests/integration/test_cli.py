import json
from agentnix.cli.main import main


def test_init_and_dry_run_do_not_mutate(tmp_path, capsys):
    path = tmp_path / "config.json"
    assert main(["--config", str(path), "init", "--agents", "pi", "--dry-run", "--json"]) == 0
    assert not path.exists()
    capsys.readouterr()
    assert main(["--config", str(path), "init", "--agents", "pi", "--json"]) == 0
    capsys.readouterr()
    state = tmp_path / "state"
    assert (
        main(["--config", str(path), "--state-dir", str(state), "apply", "--dry-run", "--json"])
        == 0
    )
    assert json.loads(capsys.readouterr().out)["dryRun"] is True
    assert not state.exists()


def test_list_does_not_require_nix(monkeypatch, capsys):
    monkeypatch.setenv("PATH", "")
    assert main(["list", "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)) == 11


def test_agentnix_uses_default_user_and_project_paths(tmp_path, monkeypatch):
    from agentnix.state.paths import Paths

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    project = tmp_path / "project"
    project.mkdir()
    assert main(["init", "--agents", "pi"]) == 0
    assert main(["--project", str(project), "init", "--agents", "pi"]) == 0
    assert json.loads((tmp_path / "config/agentnix/config.json").read_text())["schemaVersion"] == 1
    assert (project / ".agentnix/config.json").is_file()
    user_paths = Paths.discover()
    assert user_paths.state == tmp_path / "state/agentnix"
    assert user_paths.lockfile({}) == user_paths.state / "agentnix.lock.json"
    project_paths = Paths.discover(project)
    assert project_paths.state == project / ".agentnix/state"
    assert project_paths.lockfile({}) == project / ".agentnix/agentnix.lock.json"


def test_zcode_cli_command_name_alias_preserves_agent_id(tmp_path, capsys):
    path = tmp_path / "config.json"
    config_args = ["--config", str(path)]
    assert main([*config_args, "init", "--agents", "zcode-cli"]) == 0
    assert json.loads(path.read_text())["agents"] == {"zcode-cli": {"enable": True}}
    capsys.readouterr()
    assert main([*config_args, "update", "zcode-cli", "--dry-run", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["agents"] == ["zcode"]


def test_rollback_restores_legacy_zcode_under_cli_name(tmp_path, monkeypatch):
    from agentnix.state.generations import Transactions, change
    from agentnix.updates.activation import create_runtime

    monkeypatch.setenv("AGENTNIX_COMMAND", "/fixture/agentnix")
    state = tmp_path / "state"
    current = state / "current"
    old = {"command": ["/old/bin/zcode"], "environment": {}}
    pi = {"command": ["/old/bin/pi"], "environment": {}}
    legacy = create_runtime(state, {"zcode": old, "pi": pi})
    updated = create_runtime(
        state, {"zcode-cli": {"command": ["/new/bin/zcode-cli"], "environment": {}}}
    )
    transaction = Transactions(state)
    transaction.commit([change(current, {"kind": "link", "value": str(legacy)})], label="apply")
    transaction.commit([change(current, {"kind": "link", "value": str(updated)})], label="apply")
    args = ["--config", str(tmp_path / "config.json"), "--state-dir", str(state), "rollback"]
    assert main([*args, "--dry-run"]) == 0
    assert current.readlink() == updated
    assert set((state / "environments").iterdir()) == {legacy, updated}

    assert main(args) == 0
    assert {path.name for path in (current / "bin").iterdir()} == {"zcode-cli", "pi"}
    assert json.loads((current / "zcode-cli.json").read_text()) == old
    assert json.loads((current / "pi.json").read_text()) == pi
    assert (legacy / "bin/zcode").exists()


def test_project_timer_snapshot_keeps_project_scope_without_reloading_override(
    tmp_path, capsys, monkeypatch
):
    monkeypatch.setenv("AGENTNIX_COMMAND", "/fixture/agentnix")
    from shlex import split
    from agentnix.config.loader import load
    from agentnix.state.paths import Paths
    from agentnix.updates.scheduler import prepare

    project = tmp_path / "project"
    local = project / ".agentnix/config.json"
    local.parent.mkdir(parents=True)
    local.write_text('{"agents":{"pi":{"enable":true}}}')
    user = tmp_path / "user.json"
    user.write_text('{"updates":{"enable":true}}')
    paths = Paths(tmp_path / "home", user, project / ".agentnix/state", project)
    links, _ = prepare(paths, load(user, project))
    exec_start = next(
        line for line in links[0].target.read_text().splitlines() if line.startswith("ExecStart=")
    )
    args = split(exec_start.removeprefix("ExecStart="))[1:]
    local.write_text('{"agents":{"pi":{"enable":false},"codex":{"enable":true}}}')
    assert main(args[: args.index("update")] + ["status", "--json"]) == 0
    status = json.loads(capsys.readouterr().out)
    assert list(status["agents"]) == ["pi"]
    assert status["scope"] == str(project)


def test_invalid_schema_returns_machine_error(tmp_path, capsys):
    config = tmp_path / "config.json"
    config.write_text('{"mode":"bad"}')
    assert main(["--config", str(config), "status", "--json"]) == 1
    assert "error" in json.loads(capsys.readouterr().err)
