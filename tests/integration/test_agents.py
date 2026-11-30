import pytest
from agentnix.agents.registry import get, NAMES
from agentnix.integrations.mcp import render
from agentnix.providers.registry import render as provider
from agentnix.errors import StackError


@pytest.mark.parametrize("name", NAMES)
def test_agents_have_unique_native_config_locations(name, paths):
    agent = get(name)
    assert agent.config_path(paths.home, None).is_relative_to(paths.home)


@pytest.mark.parametrize(
    "name", ["codex", "claude-code", "opencode", "mimo", "gemini", "qwen", "kimi", "zcode"]
)
def test_stdio_configuration_contains_pinned_executable(name, paths):
    result = render(
        "test",
        {"agents": [name], "transport": "stdio", "args": ["--flag"]},
        get(name),
        paths,
        "/nix/store/test/bin/mcp",
    )
    assert "/nix/store/test/bin/mcp" in str(result.fields)


def test_codex_http_configuration(paths):
    result = render(
        "docs", {"url": "https://example.com/mcp", "transport": "http"}, get("codex"), paths
    )
    assert result.fields == {"mcp_servers": {"docs": {"url": "https://example.com/mcp"}}}


def test_codex_forwards_environment_reference_to_local_bridge(paths):
    result = render(
        "docs",
        {
            "transport": "http",
            "url": "https://example.com/mcp",
            "auth": {"bearerToken": {"env": "DOCS_MCP_KEY"}},
        },
        get("codex"),
        paths,
        "/test/bin/mcp-docs",
    )
    assert result.fields == {
        "mcp_servers": {
            "docs": {
                "command": "/test/bin/mcp-docs",
                "args": [],
                "env_vars": ["DOCS_MCP_KEY"],
            }
        }
    }


def test_opencode_uses_custom_xdg_config_home(paths, tmp_path, monkeypatch):
    config_home = tmp_path / "my-config"
    monkeypatch.setenv("HOME", str(paths.home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_home))
    agent = get("opencode")
    assert agent.config_path(paths.home, None) == config_home / "opencode/opencode.json"
    assert agent.content_path("skills", paths.home, None) == config_home / "opencode/skills"


def test_pi_mcp_rejected(paths):
    with pytest.raises(StackError, match="MCP"):
        render("test", {}, get("deepseek-harness"), paths)


def test_provider_uses_reference_not_secret(paths, config):
    config["providers"]["custom"] = {
        "baseUrl": "https://example.com/v1",
        "protocol": "responses",
        "credential": {"file": "/private/key"},
    }
    result = provider(
        get("codex"), {"provider": "custom", "model": "example"}, config, paths.home, None
    )
    assert result[0].fields["model_providers"]["custom"]["env_key"] == "AGENTNIX_CUSTOM_KEY"
    assert "/private/key" not in str(result[0].fields)
