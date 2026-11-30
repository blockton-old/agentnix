import json
import pytest
from agentnix.config.loader import load
from agentnix.config.validation import validate
from agentnix.errors import StackError
from agentnix.service import preflight


def test_precedence_and_list_replacement(tmp_path):
    global_path = tmp_path / "global.json"
    global_path.write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "agents": {"pi": {"settings": {"theme": "dark", "skills": ["a"]}}},
                "profiles": {
                    "work": {
                        "agents": {"pi": {"settings": {"skills": ["b"], "quietStartup": True}}}
                    }
                },
            }
        )
    )
    project = tmp_path / "project"
    (project / ".agentnix").mkdir(parents=True)
    (project / ".agentnix/config.json").write_text(
        json.dumps({"agents": {"pi": {"settings": {"theme": "light"}}}})
    )
    value = load(global_path, project, "work")
    assert value["agents"]["pi"]["settings"] == {
        "theme": "light",
        "skills": ["b"],
        "quietStartup": True,
    }


def test_unknown_profile(tmp_path):
    with pytest.raises(StackError, match="Unknown profile"):
        load(tmp_path / "missing", profile="missing")


def test_zcode_cli_name_matches_legacy_agent_across_config_overlays(tmp_path):
    user = tmp_path / "config.json"
    user.write_text(
        json.dumps(
            {
                "agents": {"zcode-cli": {"enable": True}},
                "profiles": {"preview": {"agents": {"zcode": {"channel": "preview"}}}},
                "mcp": {"docs": {"agents": ["zcode-cli"], "command": "test"}},
            }
        )
    )
    project = tmp_path / "project"
    local = project / ".agentnix/config.json"
    local.parent.mkdir(parents=True)
    local.write_text(json.dumps({"agents": {"zcode-cli": {"enable": False}}}))

    config = load(user, project, "preview")
    assert config["agents"] == {"zcode": {"enable": False, "channel": "preview"}}
    assert config["mcp"]["docs"]["agents"] == ["zcode"]

    user.write_text(json.dumps({"agents": {"zcode": {}, "zcode-cli": {}}}))
    with pytest.raises(StackError, match="Use one agent entry"):
        load(user)


def test_project_keeps_separate_lock_and_inherits_only_project_plugins(tmp_path):
    user = tmp_path / "config.json"
    lock = str(tmp_path / "user.lock.json")
    user.write_text(
        json.dumps(
            {
                "lockFile": lock,
                "plugins": {"superpowers": {"agents": ["codex", "opencode"]}},
            }
        )
    )
    project = tmp_path / "project"
    local = project / ".agentnix/config.json"
    local.parent.mkdir(parents=True)
    local.write_text("{}")
    selected = load(user, project)
    assert "lockFile" not in selected
    assert selected["plugins"]["superpowers"]["agents"] == ["opencode"]
    local.write_text(json.dumps({"lockFile": lock}))
    with pytest.raises(StackError, match="must differ"):
        load(user, project)


@pytest.mark.parametrize(
    "project_server",
    [
        {"url": "https://different.example/mcp"},
        {"auth": {"bearerToken": {"env": "OTHER_KEY"}}},
    ],
)
def test_project_cannot_rebind_user_mcp_credentials(tmp_path, project_server):
    global_path = tmp_path / "config.json"
    global_path.write_text(
        json.dumps(
            {
                "mcp": {
                    "search": {
                        "url": "https://search.example/mcp",
                        "transport": "http",
                        "agents": ["codex"],
                        "auth": {"bearerToken": {"env": "SEARCH_KEY"}},
                    }
                }
            }
        )
    )
    project = tmp_path / "project"
    (project / ".agentnix").mkdir(parents=True)
    (project / ".agentnix/config.json").write_text(json.dumps({"mcp": {"search": project_server}}))
    with pytest.raises(StackError, match="must be configured at user scope"):
        load(global_path, project)


@pytest.mark.parametrize(
    "value",
    [
        {"unknown": True},
        {"mode": "other"},
        {"schemaVersion": 2},
        {"mcp": {"search": {"agents": ["codex"], "auth": {"bearerToken": "literal"}}}},
        {
            "providers": {
                "test": {
                    "baseUrl": "https://example.com",
                    "protocol": "responses",
                    "credential": {"env": "KEY", "file": "/secret"},
                }
            }
        },
    ],
)
def test_invalid_config(value):
    with pytest.raises(StackError):
        validate(value)


def test_secret_reference_and_environment_names(config):
    config["agents"] = {"pi": {"environment": {"API_KEY": {"file": "/run/user/1000/key"}}}}
    validate(config)


def test_literal_secrets_rejected_without_echoing(config):
    config["agents"] = {"pi": {"settings": {"apiKey": "secret-fixture-value"}}}
    with pytest.raises(StackError) as error:
        preflight(config)
    assert "secret-fixture-value" not in str(error.value)


def test_targets_disabled_agent(config):
    config["plugins"] = {"superpowers": {"enable": True, "agents": ["pi"]}}
    with pytest.raises(StackError, match="disabled"):
        preflight(config)


def test_unsupported_native_plugin(config):
    config["agents"] = {"omp": {"enable": True}}
    config["plugins"] = {"superpowers": {"enable": True, "agents": ["omp"]}}
    with pytest.raises(StackError, match="unsupported"):
        preflight(config)


def test_partial_profile_and_project_entries_merge_before_validation(tmp_path):
    from agentnix.config.loader import load
    import json

    global_file = tmp_path / "config.json"
    global_file.write_text(
        json.dumps(
            {
                "agents": {"pi": {"enable": True}},
                "skills": {
                    "plan": {"agents": ["pi"], "source": {"type": "catalog", "name": "planning"}}
                },
                "profiles": {"work": {"skills": {"plan": {"agents": ["pi"]}}}},
            }
        )
    )
    project = tmp_path / "project"
    (project / ".agentnix").mkdir(parents=True)
    (project / ".agentnix/config.json").write_text(
        json.dumps({"skills": {"plan": {"enable": False}}})
    )
    result = load(global_file, project, "work")
    assert result["skills"]["plan"]["source"]["name"] == "planning"
    assert result["skills"]["plan"]["enable"] is False


def test_credential_reference_can_change_kind_without_retaining_old_key():
    from agentnix.config.merge import merge

    assert merge({"credential": {"env": "OLD"}}, {"credential": {"file": "/run/key"}}) == {
        "credential": {"file": "/run/key"}
    }


def test_disabled_content_does_not_require_source_or_targets():
    from agentnix.config.validation import validate

    validate(
        {"skills": {"unused": {"enable": False}}, "plugins": {"superpowers": {"enable": False}}}
    )


def test_profile_can_switch_runtime_reference_and_source_types():
    from agentnix.config.merge import merge

    original = {"environment": {"KEY": {"env": "OLD"}}, "source": {"type": "local", "path": "old"}}
    changed = merge(
        original,
        {
            "environment": {"KEY": {"file": "/run/key"}},
            "source": {"type": "catalog", "name": "planning"},
        },
    )
    assert changed["environment"]["KEY"] == {"file": "/run/key"}
    assert changed["source"] == {"type": "catalog", "name": "planning"}
