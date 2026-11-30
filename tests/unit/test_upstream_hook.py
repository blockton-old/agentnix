import json
import sys
import types
from types import SimpleNamespace
from agentnix.resources import data_path


def test_exact_release_hook_scopes_primary_source_and_keeps_dependency_versions(
    tmp_path, monkeypatch
):
    package = types.ModuleType("updater")
    package.__path__ = []
    version = types.ModuleType("updater.version")
    version.fetch_github_latest_release = lambda *args, **kwargs: "dependency-version"
    version.fetch_npm_version = lambda *args, **kwargs: "dependency-npm"
    version.should_update = lambda *args, **kwargs: False
    http = types.ModuleType("updater.http")
    http.fetch_text = lambda url, *args, **kwargs: "original-pointer"
    fetch = types.ModuleType("updater.fetch")

    class Fetcher:
        def resolve(self, purl, policy=None):
            return "dependency-purl"

    fetch.PurlFetcher = Fetcher
    fetch.Resolved = lambda **kwargs: SimpleNamespace(**kwargs)
    for name, module in {
        "updater": package,
        "updater.version": version,
        "updater.http": http,
        "updater.fetch": fetch,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)
    target = {"version": "1.2.3", "tag": "v1.2.3", "repository": "owner/repo", "package": "pi"}
    (tmp_path / ".agentnix-target.json").write_text(json.dumps(target))
    script = tmp_path / "scripts/updater/__init__.py"
    namespace = {"__file__": str(script), "__package__": "updater"}
    exec((data_path("catalog") / "recipes/pin_hook.py.txt").read_text(), namespace)
    assert version.fetch_github_latest_release("owner", "repo") == "1.2.3"
    assert version.fetch_github_latest_release("another", "dependency") == "dependency-version"
    assert version.fetch_npm_version("@earendil-works/pi-coding-agent") == "1.2.3"
    assert version.fetch_npm_version("some-dependency") == "dependency-npm"
    exact = Fetcher().resolve(
        SimpleNamespace(type="npm", namespace="@earendil-works", name="pi-coding-agent")
    )
    assert exact.version == "1.2.3"
    assert (
        Fetcher().resolve(SimpleNamespace(type="npm", namespace=None, name="other"))
        == "dependency-purl"
    )
    assert version.should_update("9.0.0", "1.2.3")
