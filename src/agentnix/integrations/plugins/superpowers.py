"""Pinned Superpowers assets and host-specific native registration."""

import hashlib
import json
import os
import shutil
from pathlib import Path
from agentnix.agents.registry import get
from agentnix.config.rendering import parse, lookup
from agentnix.errors import StackError
from agentnix.resources import data_path
from agentnix.sources.git import fetch
from agentnix.sources.github import release
from agentnix.state.ownership import Document, Link

NATIVE = {"codex", "claude-code", "gemini", "opencode", "pi", "qwen", "kimi"}
REQUIRED = {
    "codex": ".codex-plugin/plugin.json",
    "claude-code": ".claude-plugin/plugin.json",
    "gemini": "gemini-extension.json",
    "opencode": "index.js",
    "pi": ".pi/extensions/superpowers.ts",
    "qwen": ".claude-plugin/plugin.json",
    "kimi": ".kimi-plugin/plugin.json",
}


def prepare(builder, lockfile, previous=None, *, update=False, version=None):
    spec = json.loads((data_path("catalog") / "plugins/superpowers.json").read_text())["source"]
    if (
        previous
        and not update
        and (not version or previous["version"] == version.removeprefix("v"))
    ):
        source = (lockfile.parent / previous["path"]).resolve()
        if (
            not source.is_relative_to(lockfile.parent.resolve())
            or not source.exists()
            or builder.hash(source) != previous["narHash"]
        ):
            raise StackError(
                "Superpowers artifact is missing or modified; restore its exported source"
            )
        return source, previous
    requested_version = None
    revision = spec["rev"]
    if update or version:
        target = release("obra/superpowers", "v", version=version)
        requested_version = target["version"]
        ref = "refs/tags/" + target["tag"]
        refs = builder.runner.run(
            ["git", "ls-remote", spec["url"], ref, ref + "^{}"],
            env=builder.runner.build_environment(),
        )
        if not refs:
            raise StackError("Cannot resolve the Superpowers release commit")
        revision = refs.splitlines()[-1].split()[0]
    initial = os.environ.get("AGENTNIX_SUPERPOWERS")
    if initial and revision == spec["rev"]:
        source = Path(initial)
        nar_hash = builder.hash(source)
    else:
        source, nar_hash = fetch(spec["url"], revision, builder.runner)
    if revision == spec["rev"] and nar_hash != spec["narHash"]:
        raise StackError("Superpowers source hash does not match its pinned revision")
    destination = lockfile.parent / "agentnix-artifacts" / ("superpowers-" + revision)
    if not destination.exists():
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        shutil.copytree(source, destination, symlinks=True)
    if builder.hash(destination) != nar_hash:
        raise StackError("Cached Superpowers source was modified")
    metadata = json.loads((destination / "package.json").read_text())
    if requested_version and metadata.get("version") != requested_version:
        raise StackError("Superpowers release metadata does not match the requested version")
    if (
        not (destination / "LICENSE").exists()
        or not (destination / "skills/using-superpowers/SKILL.md").exists()
    ):
        raise StackError("Superpowers source is missing required resources")
    return destination, {
        "version": metadata["version"],
        "rev": revision,
        "narHash": nar_hash,
        "path": str(destination.relative_to(lockfile.parent)),
        "url": spec["url"],
    }


def _list_with_owned(path, format, key, value, state):
    """Preserve other plugins while replacing our previously owned registration."""
    current = parse(path.read_text(), format) if path.exists() else {}
    items = list(current.get(key, []))
    manifest = state / "ownership.json"
    old = json.loads(manifest.read_text()) if manifest.exists() else {"documents": {}}
    owned = old["documents"].get(str(path.absolute()), {}).get("fields", {}).get(json.dumps([key]))
    original = owned["original"].get("value", []) if owned else items
    if owned:
        if lookup(current, (key,)) != owned["value"]:
            raise StackError(f"Plugin list changed externally: {path}")
        items = list(original)
    if any("superpowers" in str(item) for item in items):
        raise StackError(f"Superpowers is already registered outside agentnix: {path}")
    return items + [value]


def validate_host(source, name):
    if not (source / REQUIRED[name]).is_file():
        raise StackError(f"Pinned Superpowers revision does not contain the {name} integration")
    package = json.loads((source / "package.json").read_text())
    if name == "pi":
        pi = package.get("pi", {})
        if "./.pi/extensions/superpowers.ts" not in pi.get(
            "extensions", []
        ) or "./skills" not in pi.get("skills", []):
            raise StackError("Pinned Superpowers Pi package is missing bootstrap registration")
    if name in {"claude-code", "qwen"}:
        hooks = source / "hooks/hooks.json"
        if not hooks.is_file() or not json.loads(hooks.read_text()).get("hooks", {}).get(
            "SessionStart"
        ):
            raise StackError(f"Pinned Superpowers {name} package is missing its SessionStart hook")
    if name == "gemini":
        manifest = json.loads((source / "gemini-extension.json").read_text())
        if manifest.get("contextFileName") != "GEMINI.md" or not (source / "GEMINI.md").is_file():
            raise StackError("Pinned Superpowers Gemini bootstrap has changed")
    if name == "kimi":
        manifest = json.loads((source / ".kimi-plugin/plugin.json").read_text())
        if manifest.get("sessionStart", {}).get("skill") != "using-superpowers":
            raise StackError("Pinned Superpowers Kimi bootstrap has changed")


def detect_native_duplicates(name, paths):
    manifest = paths.state / "ownership.json"
    owned = (
        json.loads(manifest.read_text()) if manifest.exists() else {"documents": {}, "links": {}}
    )
    roots = []
    if name in {"codex", "claude-code"}:
        directory = paths.home / (".codex" if name == "codex" else ".claude")
        for cache in (directory / "plugins/cache").glob("*/superpowers/*"):
            if not (cache / REQUIRED[name]).is_file():
                continue
            if not any(
                Path(path) == cache or Path(path).is_relative_to(cache) for path in owned["links"]
            ):
                raise StackError(
                    f"An unmanaged native Superpowers installation already exists: {cache}"
                )
        settings = directory / ("config.toml" if name == "codex" else "settings.json")
        if settings.exists():
            value = parse(settings.read_text(), "toml" if name == "codex" else "json")
            key = "plugins" if name == "codex" else "enabledPlugins"
            records = owned["documents"].get(str(settings.absolute()), {}).get("fields", {})
            for identifier in value.get(key, {}):
                if identifier.startswith("superpowers@"):
                    field = [key, identifier, "enabled"] if name == "codex" else [key, identifier]
                    if json.dumps(field) not in records:
                        raise StackError(
                            f"An unmanaged Superpowers registration already exists in {settings}"
                        )
    elif name in {"gemini", "qwen"}:
        roots.append(paths.home / ("." + name) / "extensions/superpowers")
    elif name == "opencode":
        roots.append(
            (
                paths.project / ".opencode"
                if paths.project
                else get(name).config_path(paths.home, None).parent
            )
            / "plugins/superpowers.js"
        )
    if name in {"pi", "opencode", "kimi"}:
        agent = get(name)
        path = (
            paths.home / ".kimi-code/plugins/installed.json"
            if name == "kimi"
            else agent.config_path(paths.home, paths.project)
        )
        keys = {"pi": ["packages"], "opencode": ["plugin", "plugins"], "kimi": ["plugins"]}[name]
        for key in keys:
            _list_with_owned(
                path, agent.format if name != "kimi" else "json", key, None, paths.state
            )
    for path in roots:
        if path.exists() and str(path.absolute()) not in owned["links"]:
            raise StackError(f"An unmanaged native Superpowers installation already exists: {path}")


def render(source, settings, paths, versions):
    documents, links, notices = [], [], []
    for name in settings["agents"]:
        agent = get(name)
        mode = settings.get("mode", "native")
        detect_native_duplicates(name, paths)
        roots = (
            {agent.content_path("skills", paths.home, paths.project)} if agent.skillsPath else set()
        )
        roots.add((paths.project or paths.home) / ".agents/skills")
        for root in roots:
            for duplicate in [root / "superpowers", root / "using-superpowers"]:
                if duplicate.exists():
                    owner = paths.state / "ownership.json"
                    owned = json.loads(owner.read_text()).get("links", {}) if owner.exists() else {}
                    if str(duplicate.absolute()) not in owned:
                        raise StackError(
                            f"Existing Superpowers skills would cause duplicate loading: {duplicate}"
                        )
        if mode == "skills-only":
            if not agent.skillsPath:
                raise StackError(f"{name} has no tested skills discovery path")
            for skill in sorted((source / "skills").iterdir()):
                if (skill / "SKILL.md").is_file():
                    links.append(
                        Link(
                            agent.content_path("skills", paths.home, paths.project) / skill.name,
                            skill,
                        )
                    )
            notices.append(f"{name}: partial skills-only integration; no runtime bootstrap")
            continue
        if name not in NATIVE:
            raise StackError(
                f"Native Superpowers integration is unsupported for {name}; explicitly select skills-only where supported"
            )
        validate_host(source, name)
        if paths.project and name in {"gemini", "qwen", "kimi"}:
            raise StackError(
                f"{name} native Superpowers installation is user-scoped; configure it globally"
            )
        config_path = agent.config_path(paths.home, paths.project)
        if name == "codex":
            if paths.project:
                raise StackError("Codex plugin installation is user-scoped; configure it globally")
            version = json.loads((source / "package.json").read_text())["version"]
            cache = paths.home / ".codex/plugins/cache/superpowers-dev/superpowers" / version
            links.extend(Link(cache / child.name, child) for child in sorted(source.iterdir()))
            documents.append(
                Document(
                    config_path,
                    {
                        "marketplaces": {
                            "superpowers-dev": {"source_type": "local", "source": str(source)}
                        },
                        "plugins": {"superpowers@superpowers-dev": {"enabled": True}},
                    },
                    "toml",
                )
            )
        elif name == "claude-code":
            if paths.project:
                raise StackError("Claude plugin installation is user-scoped; configure it globally")
            version = json.loads((source / "package.json").read_text())["version"]
            cache = paths.home / ".claude/plugins/cache/superpowers-dev/superpowers" / version
            links.append(Link(cache, source))
            documents.append(
                Document(
                    paths.home / ".claude/plugins/known_marketplaces.json",
                    {
                        "superpowers-dev": {
                            "source": {"source": "directory", "path": str(source)},
                            "installLocation": str(source),
                            "autoUpdate": False,
                        }
                    },
                )
            )
            documents.append(
                Document(
                    paths.home / ".claude/plugins/installed_plugins.json",
                    {
                        "version": 2,
                        "plugins": {
                            "superpowers@superpowers-dev": [
                                {
                                    "scope": "user",
                                    "installPath": str(cache),
                                    "version": version,
                                    "installedAt": "1970-01-01T00:00:00.000Z",
                                    "lastUpdated": "1970-01-01T00:00:00.000Z",
                                }
                            ]
                        },
                    },
                )
            )
            documents.append(
                Document(
                    config_path,
                    {
                        "extraKnownMarketplaces": {
                            "superpowers-dev": {
                                "source": {"source": "directory", "path": str(source)}
                            }
                        },
                        "enabledPlugins": {"superpowers@superpowers-dev": True},
                    },
                )
            )
        elif name in {"opencode", "pi"}:
            version = versions.get(name, "")
            if name == "opencode" and not version:
                raise StackError("Resolve the OpenCode version before registering Superpowers")
            if name == "opencode":
                import re

                match = re.match(r"^(\d+)\.(\d+)\.(\d+)", version)
                if not match:
                    raise StackError("Cannot determine OpenCode plugin configuration version")
                numbers = tuple(map(int, match.groups()))
                if (2, 0, 0) <= numbers < (2, 0, 4):
                    raise StackError("Superpowers requires OpenCode V2 2.0.4 or later")
            key = (
                "packages"
                if name == "pi"
                else ("plugins" if int(version.split(".")[0]) >= 2 else "plugin")
            )
            documents.append(
                Document(
                    config_path,
                    {
                        key: _list_with_owned(
                            config_path, agent.format, key, str(source), paths.state
                        )
                    },
                    agent.format,
                )
            )
        elif name in {"gemini", "qwen"}:
            # Both extension loaders discover local extension roots. The Qwen manifest
            # is generated from the upstream Claude plugin entry points.
            if name == "gemini":
                links.append(Link(paths.home / ".gemini/extensions/superpowers", source))
            else:
                destination = (
                    paths.state
                    / "plugin-hosts"
                    / ("qwen-" + hashlib.sha256(str(source).encode()).hexdigest()[:12])
                )
                destination.mkdir(parents=True, exist_ok=True, mode=0o700)
                for child in source.iterdir():
                    target = destination / child.name
                    if target.exists() or target.is_symlink():
                        if not target.is_symlink() or target.readlink() != child:
                            raise StackError("Managed Qwen plugin resources changed externally")
                    else:
                        target.symlink_to(child)
                from agentnix.state.lockfile import write_json

                manifest = {
                    "name": "superpowers",
                    "version": json.loads((source / "package.json").read_text())["version"],
                    "hooks": json.loads((source / "hooks/hooks.json").read_text())["hooks"],
                }
                manifest_path = destination / "qwen-extension.json"
                if manifest_path.exists():
                    if json.loads(manifest_path.read_text()) != manifest:
                        raise StackError("Managed Qwen plugin manifest changed externally")
                else:
                    write_json(manifest_path, manifest)
                links.append(Link(paths.home / ".qwen/extensions/superpowers", destination))
        elif name == "kimi":
            path = paths.home / ".kimi-code/plugins/installed.json"
            record = {
                "id": "superpowers",
                "root": str(source),
                "source": "local-path",
                "enabled": True,
                "installedAt": "1970-01-01T00:00:00.000Z",
                "originalSource": str(source),
            }
            documents.append(
                Document(
                    path,
                    {
                        "version": 1,
                        "plugins": _list_with_owned(path, "json", "plugins", record, paths.state),
                    },
                )
            )
        notices.append(
            f"{name}: restart or start a new session; host trust and hook approvals remain host-controlled"
        )
    return documents, links, notices
