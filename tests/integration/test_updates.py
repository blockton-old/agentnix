import base64
import copy
import hashlib
import json
import shutil
from pathlib import Path
import pytest
from agentnix.errors import StackError
from agentnix.service import Service
from agentnix.sources.process import Runner
from agentnix.state.generations import Transactions
from agentnix.state.lockfile import read_lock
from agentnix.cli.commands.export import export_environment


class FakeBuilder:
    def __init__(self, root):
        self.workspace = root
        self.runner = Runner()
        self.fail = None
        self.check_fail = False
        self.updates = []

    def system(self):
        from agentnix.service import native_system

        return native_system()

    def recipe_source(self, agent):
        source = self.workspace / "upstream" / agent.id
        source.mkdir(parents=True, exist_ok=True)
        (source / "version").write_text("1.0.0")
        return source, "a" * 40

    def copy_recipe(self, source, target):
        shutil.copytree(source, target)

    def metadata(self, source, attribute, system):
        return {"version": (source / "version").read_text(), "attribute": attribute}

    def update_recipe(self, source, agent, target, system):
        self.updates.append((agent.id, target["version"]))
        (source / "version").write_text(target["version"])
        (source / "dependencies.lock").write_text("regenerated-" + target["version"])

    def build(self, source, attribute, system):
        if self.fail == attribute:
            raise StackError("Simulated failed build")
        output = self.workspace / "store" / (attribute + "-" + (source / "version").read_text())
        (output / "bin").mkdir(parents=True, exist_ok=True)
        return output

    def check(self, output, agent):
        if self.check_fail:
            raise StackError("Simulated startup failure")

    def root(self, output, root):
        pass

    def check_configuration(self, *args):
        pass

    def hash(self, path):
        digest = hashlib.sha256()
        for file in sorted(path.rglob("*")):
            if file.is_file():
                digest.update(str(file.relative_to(path)).encode())
                digest.update(file.read_bytes())
        return "sha256-" + base64.b64encode(digest.digest()).decode()


@pytest.fixture
def setup(paths, config, tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTNIX_COMMAND", "/test/agentnix")
    config["agents"] = {"codex": {"enable": True}, "pi": {"enable": True}}
    builder = FakeBuilder(tmp_path)
    monkeypatch.setattr(
        "agentnix.updates.engine.resolve",
        lambda agent, settings, pin=None: {"version": pin or "2.0.0", "tag": "v2.0.0"},
    )
    return Service(paths, config, builder), builder


@pytest.mark.parametrize("failure", ["build", "startup", "network"])
def test_failed_update_preserves_entire_active_generation(setup, monkeypatch, failure):
    service, builder = setup
    service.apply()
    lockfile = service.paths.lockfile(service.config)
    old_lock = lockfile.read_bytes()
    active = (service.paths.state / "current").readlink()
    if failure == "build":
        builder.fail = "pi"
    elif failure == "startup":
        builder.check_fail = True
    else:

        def unavailable(*args, **kwargs):
            raise StackError("Network unavailable")

        monkeypatch.setattr("agentnix.updates.engine.resolve", unavailable)
    with pytest.raises(StackError):
        service.apply(update_names=["codex", "pi"])
    assert lockfile.read_bytes() == old_lock
    assert (service.paths.state / "current").readlink() == active
    assert not (service.paths.state / "pending.json").exists()


def test_update_export_and_rollback_are_reproducible(setup, tmp_path):
    service, builder = setup
    service.apply()
    original = (service.paths.state / "current").readlink()
    result = service.apply(update_names=["codex", "pi"])
    assert result["versions"] == {"codex": "2.0.0", "pi": "2.0.0"}
    lock = read_lock(service.paths.lockfile(service.config), builder.system())
    for entry in lock["agents"].values():
        assert (
            service.paths.lockfile(service.config).parent
            / entry["recipe"]["path"]
            / "dependencies.lock"
        ).exists()
    destination = tmp_path / "export"
    export_environment(service.paths, service.config, destination, builder=builder)
    assert json.loads((destination / "agentnix.lock.json").read_text()) == lock
    Transactions(service.paths.state).rollback()
    assert (service.paths.state / "current").readlink() == original
    assert (
        read_lock(service.paths.lockfile(service.config), builder.system())["agents"]["pi"][
            "version"
        ]
        == "1.0.0"
    )


def test_prepared_update_does_not_activate(setup):
    service, builder = setup
    service.apply()
    original = (service.paths.state / "current").readlink()
    service.apply(update_names=["codex"], activate=False)
    assert (service.paths.state / "current").readlink() == original
    service.apply()
    assert (service.paths.state / "current").readlink() != original


def test_explicit_version_is_honored_on_first_apply(setup):
    service, builder = setup
    service.config["agents"]["codex"]["version"] = "0.9.0"
    result = service.apply()
    assert result["versions"]["codex"] == "0.9.0"
    assert builder.updates == [("codex", "0.9.0")]


def test_modified_recipe_rejected_before_build(setup):
    service, builder = setup
    service.apply()
    lockfile = service.paths.lockfile(service.config)
    lock = json.loads(lockfile.read_text())
    (lockfile.parent / lock["agents"]["codex"]["recipe"]["path"] / "version").write_text(
        "untrusted"
    )
    with pytest.raises(StackError, match="hash mismatch"):
        service.apply()


def test_export_rejects_modified_artifacts(setup, tmp_path):
    service, builder = setup
    service.apply()
    lockfile = service.paths.lockfile(service.config)
    lock = json.loads(lockfile.read_text())
    (lockfile.parent / lock["agents"]["codex"]["recipe"]["path"] / "version").write_text(
        "untrusted"
    )
    with pytest.raises(StackError, match="hash mismatch"):
        export_environment(service.paths, service.config, tmp_path / "export", builder=builder)
    assert not (tmp_path / "export").exists()


def test_modes_cannot_own_same_environment(setup):
    service, _ = setup
    service.apply()
    service.config["mode"] = "declarative"
    with pytest.raises(StackError, match="other installation mode"):
        service.apply(configuration_only=True)


def test_disabling_all_agents_removes_active_commands(setup):
    service, builder = setup
    service.apply()
    config = copy.deepcopy(service.config)
    config["agents"] = {}
    Service(service.paths, config, builder).apply()
    assert list((service.paths.state / "current/bin").iterdir()) == []
    assert not read_lock(service.paths.lockfile(config), builder.system())["agents"]


def test_export_never_copies_credential_values_or_backups(setup, tmp_path):
    service, builder = setup
    secret = tmp_path / "runtime-key"
    secret.write_text("PRIVATE-CREDENTIAL-SENTINEL")
    service.config["providers"] = {
        "test": {
            "baseUrl": "https://provider.example/v1",
            "protocol": "responses",
            "credential": {"file": str(secret)},
        }
    }
    service.config["agents"]["codex"].update(provider="test", model="example-model")
    native = service.paths.home / ".codex/config.toml"
    native.parent.mkdir(parents=True)
    native.write_text('unmanaged_auth = "PRIVATE-BACKUP-SENTINEL"\n')
    service.apply(adopt=True)
    destination = tmp_path / "public-export"
    export_environment(service.paths, service.config, destination, builder=builder)
    for path in destination.rglob("*"):
        if path.is_file():
            assert b"PRIVATE-CREDENTIAL-SENTINEL" not in path.read_bytes()
            assert b"PRIVATE-BACKUP-SENTINEL" not in path.read_bytes()
    assert "PRIVATE-BACKUP-SENTINEL" in native.read_text()


def test_project_export_preserves_project_scope(setup, tmp_path):
    from agentnix.state.paths import Paths
    from agentnix.config.loader import load

    original, builder = setup
    project = tmp_path / "project"
    project.mkdir()
    paths = Paths(original.paths.home, original.paths.config, project / ".agentnix/state", project)
    service = Service(paths, original.config, builder)
    service.apply()
    destination = tmp_path / "export-project"
    export_environment(paths, service.config, destination, builder=builder)
    assert (destination / ".agentnix/config.json").is_file()
    assert (destination / ".agentnix/agentnix.lock.json").is_file()
    assert "--project ." in (destination / "README.md").read_text()
    resolved = load(destination / "config.json", destination)
    assert resolved["lockFile"] == ".agentnix/agentnix.lock.json"


def test_shared_lockfile_serializes_different_state_directories(setup):
    from agentnix.state.locking import locked

    service, _ = setup
    lockfile = service.paths.lockfile(service.config)
    with locked(lockfile.parent / ("." + lockfile.name + ".guard")):
        with pytest.raises(StackError, match="Another agentnix"):
            service.apply()
    assert not (service.paths.state / "current").exists()


def test_pin_cannot_override_a_conflicting_declared_version(setup):
    service, builder = setup
    service.config["agents"]["pi"]["version"] = "1.0.0"
    with pytest.raises(StackError, match="conflicts with the configured version"):
        service.apply(update_names=["pi"], pin="2.0.0")
    assert not service.paths.state.exists()
    assert not builder.updates


def test_identical_prompts_have_independent_verified_artifacts(setup, tmp_path):
    service, builder = setup
    prompt = tmp_path / "prompt.md"
    prompt.write_text("Review this code.\n")
    service.config["prompts"] = {
        name: {"agents": ["pi"], "source": {"type": "local", "path": str(prompt)}}
        for name in ("review", "audit")
    }
    service.apply()
    for name in ("review", "audit"):
        assert (
            service.paths.home / ".pi/agent/prompts" / (name + ".md")
        ).read_text() == prompt.read_text()
    target = (service.paths.home / ".pi/agent/prompts/review.md").resolve()
    target.write_text("modified cached prompt")
    with pytest.raises(StackError, match="Prompt artifact hash mismatch"):
        service.apply()


def test_prompt_validation_is_not_skipped(setup, tmp_path):
    service, _ = setup
    prompt = tmp_path / "prompt.md"
    prompt.write_text("")
    service.config["prompts"] = {
        "empty": {"agents": ["pi"], "source": {"type": "local", "path": str(prompt)}}
    }
    with pytest.raises(StackError, match="nonempty Markdown"):
        service.apply()
    assert not (service.paths.state / "current").exists()


def test_preview_checks_settings_even_with_integrations(setup):
    service, _ = setup
    service.config["agents"]["pi"]["settings"] = {"theme": "dark"}
    service.config["skills"] = {
        "plan": {"agents": ["pi"], "source": {"type": "catalog", "name": "planning"}}
    }
    preview = service.preview()
    assert {item["path"]: item["fields"] for item in preview["configuration"]}[
        str(service.paths.home / ".pi/agent/settings.json")
    ] == ["theme"]
    assert not preview["configurationComplete"]
    assert not service.paths.state.exists()
    service.apply()
    settings = service.paths.home / ".pi/agent/settings.json"
    settings.write_text('{"theme": "external"}')
    with pytest.raises(StackError, match="changed externally"):
        service.preview()


def test_permission_defaults_overrides_and_restoration(setup):
    from agentnix.config.rendering import parse

    service, builder = setup
    config = service.config
    config["agents"]["claude-code"] = {"permissions": {"allow": []}}
    config["agents"]["codex"]["settings"] = {"approval_policy": "never"}
    service = Service(service.paths, config, builder)
    preview = service.preview()
    fields = {field for item in preview["configuration"] for field in item["fields"]}
    assert fields >= {"approval_policy", "approvals_reviewer", "sandbox_mode", "permissions.allow"}
    assert preview["permissions"]["codex"] == {
        "approvalsReviewer": "auto_review",
        "sandboxMode": "workspace-write",
    }

    codex_path = service.paths.home / ".codex/config.toml"
    codex_path.parent.mkdir(parents=True)
    codex_path.write_text('approvals_reviewer = "user"\n')
    service.apply(adopt=True)
    assert parse(codex_path.read_text(), "toml") == {
        "approval_policy": "never",
        "approvals_reviewer": "user",
        "sandbox_mode": "workspace-write",
    }
    claude_settings = json.loads((service.paths.home / ".claude/settings.json").read_text())
    assert claude_settings["permissions"]["allow"] == []
    assert claude_settings["permissions"]["ask"] == ["Bash(git push *)"]

    config["agents"]["codex"]["permissions"] = {"approvalPolicy": "on-request"}
    with pytest.raises(StackError, match="permissions.approvalPolicy conflicts"):
        service.preview()
    config["agents"]["codex"]["permissions"] = {"enable": False}
    service.apply()
    assert parse(codex_path.read_text(), "toml") == {
        "approval_policy": "never",
        "approvals_reviewer": "user",
    }


def test_permission_defaults_preserve_or_restore_existing_unmanaged_controls(setup):
    from agentnix.config.rendering import parse

    service, _ = setup
    native = service.paths.home / ".codex/config.toml"
    native.parent.mkdir(parents=True)
    native.write_text('sandbox_mode = "read-only"\napprovals_reviewer = "user"\n')
    settings = service.config["agents"]["codex"]
    settings["permissions"] = {"enable": False}
    settings["settings"] = {"model": "fixture-model"}
    service.apply(adopt=True)
    del settings["permissions"]
    service.apply()
    previous = parse(native.read_text(), "toml")
    assert previous["sandbox_mode"] == "read-only"
    assert previous["approvals_reviewer"] == "user"

    settings["permissions"] = {"sandboxMode": "workspace-write", "approvalsReviewer": "auto_review"}
    service.apply()
    del settings["permissions"]
    service.apply()
    assert parse(native.read_text(), "toml") == previous


def test_user_mcp_bearer_config_and_project_launchers(setup, tmp_path):
    from agentnix.config.rendering import parse
    from agentnix.state.paths import Paths

    initial, builder = setup
    config = initial.config
    config["agents"]["opencode"] = {"enable": True}
    project = tmp_path / "project"
    project_paths = Paths(
        initial.paths.home, initial.paths.config, project / ".agentnix/state", project
    )
    Service(project_paths, config, builder).apply()
    secret = tmp_path / "runtime-key"
    secret.write_text("FIXTURE-TOKEN-VALUE\n")
    reference = {"file": str(secret)}
    server = {
        "url": "https://api.z.ai/api/mcp/web_search_prime/mcp",
        "transport": "http",
        "agents": ["codex", "opencode"],
        "auth": {"bearerToken": reference},
    }
    config["mcp"] = {"zai-search": server}
    service = Service(initial.paths, config, builder)
    assert service.preview()["integrations"][0]["authentication"] == "bearer"
    service.apply()
    codex_config = service.paths.home / ".codex/config.toml"
    entry = parse(codex_config.read_text(), "toml")["mcp_servers"]["zai-search"]
    command = service.paths.state.joinpath("current/bin/mcp-zai-search").resolve()
    assert entry == {"command": str(command), "args": []}
    bridge = json.loads((service.paths.state / "current/mcp-zai-search.json").read_text())
    assert bridge["remoteMcp"] == {
        "transport": "http",
        "url": server["url"],
        "auth": {"bearerToken": reference},
    }
    opencode_config = service.paths.home / ".config/opencode/opencode.json"
    native = json.loads(opencode_config.read_text())["mcp"]["zai-search"]
    assert native == {"type": "local", "enabled": True, "command": [str(command)]}
    assert not (project / ".codex/config.toml").exists()
    assert not (project / "opencode.json").exists()

    for paths in (service.paths, project_paths):
        for agent in server["agents"]:
            launcher = json.loads((paths.state / "current" / f"{agent}.json").read_text())
            assert launcher["environment"] == {}
        destination = tmp_path / ("export-project" if paths.project else "export-user")
        export_environment(paths, config, destination, builder=builder)
        root = destination / ".agentnix" if paths.project else destination
        manifest = json.loads((root / "config.json").read_text())
        assert ("zai-search" in manifest["mcp"]) is (paths.project is None)
        for file in destination.rglob("*.json"):
            assert "FIXTURE-TOKEN-VALUE" not in file.read_text()

    config["mcp"]["zai-search"]["enable"] = False
    disabled = tmp_path / "export-disabled"
    export_environment(service.paths, config, disabled, builder=builder)
    assert (
        json.loads((disabled / "config.json").read_text())["mcp"]["zai-search"]["enable"] is False
    )
    assert "zai-search" not in json.loads((disabled / "agentnix.lock.json").read_text())["mcp"]


def test_prepared_update_is_not_reported_as_active(setup):
    service, _ = setup
    service.apply()
    service.apply(update_names=["pi"], activate=False)
    status = service.inspection()["agents"]["pi"]
    assert status["activeVersion"] == "1.0.0"
    assert status["preparedVersion"] == "2.0.0"
    service.apply()
    assert service.inspection()["agents"]["pi"]["activeVersion"] == "2.0.0"
    Transactions(service.paths.state).rollback()
    assert service.inspection()["agents"]["pi"]["activeVersion"] == "1.0.0"


def test_declarative_bootstrap_export_and_staged_lock(setup, tmp_path):
    service, builder = setup
    service.config["mode"] = "declarative"
    service.config["runtimePackages"] = {
        name: str(builder.workspace / "store" / (name + "-1.0.0")) for name in service.enabled
    }
    service.config["runtimeVersions"] = {name: "1.0.0" for name in service.enabled}
    service.apply(configuration_only=True)
    service.apply(update_names=["pi"], activate=False)
    service.apply(configuration_only=True)
    status = service.inspection()["agents"]["pi"]
    assert status["activeVersion"] == "1.0.0"
    assert status["preparedVersion"] == "2.0.0"
    exported = tmp_path / "export-declarative"
    export_environment(service.paths, service.config, exported, builder=builder)
    manifest = json.loads((exported / "config.json").read_text())
    assert manifest["mode"] == "managed"
    assert manifest["updates"] == {"enable": False}
    assert "runtimePackages" not in manifest
    assert (
        json.loads((exported / "agentnix.lock.json").read_text())["agents"]["pi"]["version"]
        == "2.0.0"
    )


def test_declarative_activation_without_runtime_bindings_fails(setup):
    service, _ = setup
    service.config["mode"] = "declarative"
    with pytest.raises(StackError, match="runtime package bindings"):
        service.apply(configuration_only=True)
    assert not (service.paths.state / "current").exists()


def test_declarative_rebuild_can_reselect_an_older_supplied_lock(setup, tmp_path):
    service, builder = setup
    cfg = service.config
    cfg.update(
        mode="declarative",
        runtimePackages={
            name: str(builder.workspace / "store" / f"{name}-1.0.0") for name in service.enabled
        },
        runtimeVersions={name: "1.0.0" for name in service.enabled},
    )
    service.apply(configuration_only=True)
    original = copy.deepcopy(cfg)
    lock = service.paths.lockfile(cfg)
    original_dir = tmp_path / "old-lock"
    original_dir.mkdir()
    shutil.copytree(lock.parent / "agentnix-artifacts", original_dir / "agentnix-artifacts")
    original_lock = original_dir / lock.name
    shutil.copyfile(lock, original_lock)
    original["runtimeLockFile"] = str(original_lock)
    service.apply(update_names=["pi"], activate=False)
    cfg["runtimePackages"]["pi"] = str(builder.workspace / "store/pi-2.0.0")
    cfg["runtimeVersions"]["pi"] = "2.0.0"
    service.apply(configuration_only=True)
    reverted = Service(service.paths, original, builder)
    reverted.apply(configuration_only=True)
    status = reverted.inspection()["agents"]["pi"]
    assert status["activeVersion"] == "1.0.0"
    assert status["preparedVersion"] == "2.0.0"


def test_apply_uses_locked_zcode_commit_without_resolving_again(setup, monkeypatch):
    original, builder = setup
    original.config["agents"] = {"zcode": {"enable": True}}
    service = Service(original.paths, original.config, builder)
    revision = "a" * 40
    monkeypatch.setattr(
        "agentnix.updates.engine.resolve",
        lambda *args: {
            "version": "1.0.0-unstable-aaaaaaa",
            "rev": revision,
        },
    )
    service.apply(update_names=["zcode"], pin=revision)

    def offline(*args):
        raise AssertionError("A resolved exact commit must not be looked up again")

    monkeypatch.setattr("agentnix.updates.engine.resolve", offline)
    service.apply()
    assert service.inspection()["agents"]["zcode"]["activeVersion"] == "1.0.0-unstable-aaaaaaa"


def test_zcode_legacy_recipe_launch_and_update_after_rename(setup, monkeypatch):
    original, builder = setup
    original.config["agents"] = {"zcode": {"enable": True}}
    service = Service(original.paths, original.config, builder)
    service.apply()
    lockfile = service.paths.lockfile(service.config)
    lock = read_lock(lockfile, builder.system())
    entry = lock["agents"]["zcode"]
    assert entry["recipe"]["attribute"] == "zcode-cli"
    legacy_recipe = lockfile.parent / entry["recipe"]["path"]
    legacy_package = builder.build(legacy_recipe, "zcode", builder.system())
    legacy_command = legacy_package / "bin/zcode"
    legacy_command.touch()
    entry["output"] = str(legacy_package)
    entry["recipe"]["attribute"] = "zcode"
    lockfile.write_text(json.dumps(lock))

    service.apply()
    runtime = service.paths.state / "current"
    assert [file.name for file in (runtime / "bin").iterdir()] == ["zcode-cli"]
    assert json.loads((runtime / "zcode-cli.json").read_text())["command"] == [str(legacy_command)]

    copy_recipe = builder.copy_recipe

    def verify_current_recipe(source, destination):
        assert source != legacy_recipe
        copy_recipe(source, destination)

    monkeypatch.setattr(builder, "copy_recipe", verify_current_recipe)
    service.apply(update_names=["zcode"])
    updated = read_lock(lockfile, builder.system())["agents"]["zcode"]
    assert updated["recipe"]["attribute"] == "zcode-cli"
    assert json.loads((runtime / "zcode-cli.json").read_text())["command"] == [
        str(Path(updated["output"]) / "bin/zcode-cli")
    ]


def test_zcode_declarative_default_upgrades_with_a_legacy_prepared_lock(setup, monkeypatch):
    original, builder = setup
    new_output = str(builder.workspace / "store/zcode-cli-1.0.0")
    original.config.update(
        mode="declarative",
        agents={"zcode": {"enable": True}},
        runtimePackages={"zcode": new_output},
        runtimeVersions={"zcode": "1.0.0"},
    )
    service = Service(original.paths, original.config, builder)
    service.apply(configuration_only=True)
    lockfile = service.paths.lockfile(service.config)
    active_lock = service.paths.state / "active-lock.json"
    legacy = read_lock(lockfile, builder.system())
    legacy["agents"]["zcode"]["recipe"]["attribute"] = "zcode"
    legacy["agents"]["zcode"]["output"] = str(builder.workspace / "store/zcode-older")
    legacy["agents"]["zcode"]["version"] = "0.9.0"
    legacy["pins"]["zcode"] = "a" * 40
    for path in (lockfile, active_lock):
        path.write_text(json.dumps(legacy))

    def offline(*args):
        raise AssertionError("Activation should use the declared base package")

    monkeypatch.setattr("agentnix.updates.engine.resolve", offline)
    service.apply(configuration_only=True)
    assert read_lock(lockfile, builder.system()) == legacy
    active = read_lock(active_lock, builder.system())["agents"]["zcode"]
    assert active["output"] == new_output
    assert active["recipe"]["attribute"] == "zcode-cli"


def test_fresh_declarative_home_imports_supplied_recipe_lock(setup, tmp_path):
    from agentnix.state.paths import Paths

    service, builder = setup
    service.apply(update_names=["pi", "codex"])
    source_lock = service.paths.lockfile(service.config)
    supplied = json.loads(source_lock.read_text())
    cfg = copy.deepcopy(service.config)
    cfg.update(
        mode="declarative",
        runtimeLockFile=str(source_lock),
        runtimePackages={k: v["output"] for k, v in supplied["agents"].items()},
        runtimeVersions={k: v["version"] for k, v in supplied["agents"].items()},
    )
    paths = Paths(tmp_path / "new-home", tmp_path / "new-config.json", tmp_path / "new-state")
    fresh = Service(paths, cfg, builder)
    fresh.apply(configuration_only=True)
    assert fresh.inspection()["agents"]["pi"]["activeVersion"] == "2.0.0"
    export_environment(paths, cfg, tmp_path / "new-export", builder=builder)


def test_export_refuses_unresolved_applications(setup, tmp_path):
    service, builder = setup
    with pytest.raises(StackError, match="Resolve every enabled"):
        export_environment(service.paths, service.config, tmp_path / "export", builder=builder)
    assert not (tmp_path / "export").exists()


def test_mcp_export_pins_resolved_catalog_definition(setup, tmp_path):
    from agentnix.config.validation import validate

    service, builder = setup
    service.config["mcp"] = {"local": {"agents": ["pi"], "command": "/test/mcp", "args": []}}
    service.apply()
    lock = json.loads(service.paths.lockfile(service.config).read_text())
    assert lock["mcp"]["local"]["definition"]["command"] == "/test/mcp"
    exported = tmp_path / "export-mcp"
    export_environment(service.paths, service.config, exported, builder=builder)
    cfg = json.loads((exported / "config.json").read_text())
    validate(cfg)
    assert cfg["mcp"]["local"]["command"] == "/test/mcp"


def test_plugin_configuration_only_does_not_activate_prepared_apps(setup):
    service, _ = setup
    service.apply()
    service.apply(update_names=["pi"], activate=False)
    service.apply(configuration_only=True)
    status = service.inspection()["agents"]["pi"]
    assert status["activeVersion"] == "1.0.0"
    assert status["preparedVersion"] == "2.0.0"


def test_export_cannot_silently_substitute_an_old_content_source(setup, tmp_path):
    service, builder = setup
    service.apply()
    service.config["skills"] = {
        "new": {"agents": ["pi"], "source": {"type": "catalog", "name": "planning"}}
    }
    with pytest.raises(StackError, match="Apply content source changes"):
        export_environment(
            service.paths, service.config, tmp_path / "new-content-export", builder=builder
        )
