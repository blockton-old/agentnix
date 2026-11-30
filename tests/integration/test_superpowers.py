import json
from pathlib import Path
import pytest
from agentnix.errors import StackError
from agentnix.integrations.plugins import superpowers
from agentnix.state.ownership import plan
from agentnix.state.generations import Transactions


@pytest.fixture
def plugin(tmp_path):
    source = tmp_path / "superpowers"
    files = {
        "package.json": {
            "version": "7.0.2",
            "pi": {"skills": ["./skills"], "extensions": ["./.pi/extensions/superpowers.ts"]},
        },
        ".codex-plugin/plugin.json": {"name": "superpowers", "skills": "./skills/", "hooks": {}},
        ".claude-plugin/plugin.json": {"name": "superpowers"},
        ".kimi-plugin/plugin.json": {
            "name": "superpowers",
            "sessionStart": {"skill": "using-superpowers"},
        },
        "gemini-extension.json": {"name": "superpowers", "contextFileName": "GEMINI.md"},
        "hooks/hooks.json": {
            "hooks": {
                "SessionStart": [
                    {"hooks": [{"type": "command", "command": "${CLAUDE_PLUGIN_ROOT}/hooks/start"}]}
                ]
            }
        },
    }
    for name, value in files.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
    for name in [
        "skills/using-superpowers/SKILL.md",
        ".pi/extensions/superpowers.ts",
        "index.js",
        "GEMINI.md",
        "LICENSE",
    ]:
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Fixture resource")
    return source


@pytest.mark.parametrize("host", sorted(superpowers.NATIVE))
def test_registration_is_idempotent_owned_and_reversible(plugin, paths, host):
    settings = {"agents": [host]}
    docs, links, notices = superpowers.render(plugin, settings, paths, {"opencode": "1.19.6"})
    changes, _ = plan(paths.state, docs, links)
    transaction = Transactions(paths.state)
    transaction.commit(changes, label="install")
    docs, links, _ = superpowers.render(plugin, settings, paths, {"opencode": "1.19.6"})
    changes, _ = plan(paths.state, docs, links)
    assert transaction.commit(changes, label="reapply") is None
    before = [link.path for link in links]
    changes, _ = plan(paths.state, [], [])
    transaction.commit(changes, label="disable")
    assert all(not path.is_symlink() for path in before)
    transaction.rollback()
    assert all(path.is_symlink() for path in before)
    assert notices


def test_pi_requires_both_skills_and_startup_extension(plugin, paths):
    docs, _, _ = superpowers.render(plugin, {"agents": ["pi"]}, paths, {})
    package = Path(docs[0].fields["packages"][0])
    metadata = json.loads((package / "package.json").read_text())
    assert (package / metadata["pi"]["extensions"][0]).is_file()
    assert (package / metadata["pi"]["skills"][0] / "using-superpowers/SKILL.md").is_file()


def test_qwen_keeps_upstream_session_start_hook(plugin, paths):
    _, links, _ = superpowers.render(plugin, {"agents": ["qwen"]}, paths, {})
    manifest = json.loads((links[0].target / "qwen-extension.json").read_text())
    assert manifest["hooks"] == json.loads((plugin / "hooks/hooks.json").read_text())["hooks"]


@pytest.mark.parametrize(
    "version,key", [("1.19.6", "plugin"), ("2.0.4", "plugins"), ("2.1.0", "plugins")]
)
def test_opencode_version_specific_configuration(plugin, paths, version, key):
    docs, _, _ = superpowers.render(plugin, {"agents": ["opencode"]}, paths, {"opencode": version})
    assert key in docs[0].fields


def test_opencode_rejects_unsupported_v2(plugin, paths):
    with pytest.raises(StackError, match="2.0.4"):
        superpowers.render(plugin, {"agents": ["opencode"]}, paths, {"opencode": "2.0.3"})


@pytest.mark.parametrize("host", ["omp", "mimo", "zcode", "deepseek-harness"])
def test_unsupported_native_hosts_fail_explicitly(plugin, paths, host):
    with pytest.raises(StackError, match="unsupported"):
        superpowers.render(plugin, {"agents": [host]}, paths, {})


def test_foreign_skill_install_is_not_duplicated(plugin, paths):
    duplicate = paths.home / ".agents/skills/superpowers"
    duplicate.mkdir(parents=True)
    with pytest.raises(StackError, match="duplicate"):
        superpowers.render(plugin, {"agents": ["codex"]}, paths, {})


def test_other_pi_packages_survive_install_and_disable(plugin, paths):
    config = paths.home / ".pi/agent/settings.json"
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"packages": ["npm:other@1.0.0"], "theme": "light"}))
    docs, links, _ = superpowers.render(plugin, {"agents": ["pi"]}, paths, {})
    changes, _ = plan(paths.state, docs, links, adopt=True)
    transaction = Transactions(paths.state)
    transaction.commit(changes, label="adopt")
    assert json.loads(config.read_text())["packages"][0] == "npm:other@1.0.0"
    changes, _ = plan(paths.state, [], [])
    transaction.commit(changes, label="disable")
    assert json.loads(config.read_text()) == {"packages": ["npm:other@1.0.0"], "theme": "light"}


def test_missing_bootstrap_rejects_pinned_release(plugin, paths):
    (plugin / ".pi/extensions/superpowers.ts").unlink()
    with pytest.raises(StackError, match="does not contain"):
        superpowers.render(plugin, {"agents": ["pi"]}, paths, {})


@pytest.mark.parametrize(
    "host,key", [("pi", "packages"), ("opencode", "plugins"), ("kimi", "plugins")]
)
def test_skills_only_rejects_existing_native_registration(plugin, paths, host, key):
    from agentnix.agents.registry import get

    path = (
        paths.home / ".kimi-code/plugins/installed.json"
        if host == "kimi"
        else get(host).config_path(paths.home, None)
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({key: ["/external/superpowers"]}))
    with pytest.raises(StackError, match="already registered"):
        superpowers.render(plugin, {"agents": [host], "mode": "skills-only"}, paths, {})


def test_qwen_generated_manifest_edits_are_not_overwritten(plugin, paths):
    _, links, _ = superpowers.render(plugin, {"agents": ["qwen"]}, paths, {})
    manifest = links[0].target / "qwen-extension.json"
    manifest.write_text('{"name": "externally-edited"}')
    with pytest.raises(StackError, match="changed externally"):
        superpowers.render(plugin, {"agents": ["qwen"]}, paths, {})
    assert "externally-edited" in manifest.read_text()
