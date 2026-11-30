import pytest
from agentnix.agents.registry import get
from agentnix.errors import StackError
from agentnix.updates import resolver


def test_npm_latest_cannot_implicitly_select_prerelease(monkeypatch):
    monkeypatch.setattr(
        resolver,
        "fetch_json",
        lambda _: {
            "dist-tags": {"latest": "0.2.2-rc.5", "next": "0.2.2-rc.5"},
            "versions": {"0.2.2-rc.5": {"dist": {"tarball": "https://example.com/package.tgz"}}},
        },
    )
    with pytest.raises(StackError, match="latest points to a prerelease"):
        resolver.resolve(get("deepseek-harness"), {})
    assert (
        resolver.resolve(get("deepseek-harness"), {"channel": "preview"})["version"] == "0.2.2-rc.5"
    )
    assert resolver.resolve(get("deepseek-harness"), {}, "0.2.2-rc.5")["version"] == "0.2.2-rc.5"


@pytest.mark.parametrize("name", ["qwen", "kimi"])
def test_stable_selects_numeric_cli_tags_without_release_api(monkeypatch, name):
    from agentnix.sources.process import Runner

    prefix = get(name).tagPrefix

    def forbidden(*args, **kwargs):
        raise AssertionError("Stable CLI discovery must not depend on the release API")

    monkeypatch.setattr(resolver, "fetch_json", forbidden)
    monkeypatch.setattr("agentnix.sources.github.fetch_json", forbidden)
    monkeypatch.setattr(
        Runner,
        "run",
        lambda *a, **k: "\n".join(
            "a" * 40 + "\trefs/tags/" + tag
            for tag in [
                prefix + "0.29.9",
                prefix + "0.29.10",
                prefix + "1.0.0-rc.1",
                "sdk-v9.0.0",
                prefix + "9.0.0-sdk",
            ]
        ),
    )
    assert resolver.resolve(get(name), {})["version"] == "0.29.10"


@pytest.mark.parametrize("name", ["qwen", "kimi"])
def test_exact_pin_does_not_discover_latest(monkeypatch, name):
    monkeypatch.setattr(resolver, "_stable_cli_tag", lambda *a: pytest.fail("Unexpected discovery"))
    assert resolver.resolve(get(name), {}, "0.29.0")["version"] == "0.29.0"
