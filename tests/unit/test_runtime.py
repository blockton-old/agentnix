import pytest
from agentnix.runtime import environment
from agentnix.errors import StackError


def test_runtime_resolves_file_and_environment(tmp_path, monkeypatch):
    key = tmp_path / "key"
    key.write_text("private-value\n")
    monkeypatch.setenv("EXISTING", "existing-value")
    env = environment({"FILE_KEY": {"file": str(key)}, "OTHER_KEY": {"env": "EXISTING"}})
    assert env["FILE_KEY"] == "private-value"
    assert env["OTHER_KEY"] == "existing-value"


def test_missing_secret_does_not_echo_values(monkeypatch):
    monkeypatch.delenv("MISSING", raising=False)
    with pytest.raises(StackError, match="MISSING"):
        environment({"KEY": {"env": "MISSING"}})


def test_launcher_upgrade_produces_new_generation(tmp_path, monkeypatch):
    from agentnix.updates.activation import create_runtime

    monkeypatch.setenv("AGENTNIX_COMMAND", "/nix/store/old/bin/agentnix")
    first = create_runtime(tmp_path, {"pi": {"command": ["/package/pi"], "environment": {}}})
    monkeypatch.setenv("AGENTNIX_COMMAND", "/nix/store/new/bin/agentnix")
    second = create_runtime(tmp_path, {"pi": {"command": ["/package/pi"], "environment": {}}})
    assert first != second
    assert "/nix/store/new/bin/agentnix" in (second / "bin/pi").read_text()


def test_modified_runtime_spec_is_not_silently_reused(tmp_path, monkeypatch):
    import pytest
    from agentnix.errors import StackError
    from agentnix.updates.activation import create_runtime

    monkeypatch.setenv("AGENTNIX_COMMAND", "/nix/store/cli/bin/agentnix")
    commands = {"pi": {"command": ["/package/pi"], "environment": {}}}
    directory = create_runtime(tmp_path, commands)
    (directory / "pi.json").write_text('{"command": ["changed"]}')
    with pytest.raises(StackError, match="generation was modified"):
        create_runtime(tmp_path, commands)
