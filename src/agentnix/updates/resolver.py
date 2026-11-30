from agentnix.sources.github import release, fetch_json
from agentnix.errors import StackError


def _stable_cli_tag(agent):
    # These repositories publish several release streams. The latest redirect
    # and a truncated API list cannot reliably identify the selected CLI.
    import re
    from agentnix.sources.process import Runner

    runner = Runner()
    tags = runner.run(
        ["git", "ls-remote", "--tags", "--refs", f"https://github.com/{agent.repository}.git"],
        env=runner.build_environment(),
        timeout=60,
    )
    versions = []
    for line in tags.splitlines():
        parts = line.split()
        if len(parts) == 2 and (
            match := re.fullmatch(
                r"refs/tags/" + re.escape(agent.tagPrefix) + r"(\d+\.\d+\.\d+)", parts[1]
            )
        ):
            versions.append(match[1])
    if not versions:
        raise StackError(f"No stable {agent.id} CLI release tags found in the official repository")
    version = max(versions, key=lambda value: tuple(map(int, value.split("."))))
    return release(agent.repository, agent.tagPrefix, version=version)


def resolve(agent, settings, pin=None):
    version = pin or settings.get("version")
    if agent.id in {"qwen", "kimi"} and not version and settings.get("channel") != "preview":
        return _stable_cli_tag(agent)
    if agent.id in {"pi", "deepseek-harness"}:
        package = "@earendil-works%2Fpi-coding-agent" if agent.id == "pi" else "@deepseek-ai%2Fdsh"
        data = fetch_json("https://registry.npmjs.org/" + package)
        explicit_version = version is not None
        version = version or data["dist-tags"].get(
            "next" if settings.get("channel") == "preview" else "latest"
        )
        if version not in data["versions"]:
            raise StackError(
                f"Requested {agent.id} version is unavailable; preview releases require channel=preview"
            )
        if not explicit_version and settings.get("channel") != "preview" and "-" in version:
            raise StackError(
                f"{agent.id} latest points to a prerelease; select channel=preview or an exact version"
            )
        return {
            "version": version,
            "tag": version,
            "url": data["versions"][version]["dist"]["tarball"],
        }
    if agent.id == "zcode":
        import re

        if version and re.fullmatch(r"[0-9a-f]{40}", version):
            revision = version
        elif settings.get("channel") == "preview":
            revision = fetch_json("https://api.github.com/repos/zai-org/ZCode/commits/main")["sha"]
        else:
            raise StackError(
                "ZCode CLI source updates require channel=preview or an exact commit pin"
            )
        metadata = fetch_json(
            "https://raw.githubusercontent.com/zai-org/ZCode/"
            + revision
            + "/apps/zcode-cli/package.json"
        )
        return {
            "version": metadata["version"] + "-unstable-" + revision[:7],
            "rev": revision,
            "tag": revision,
            "url": "https://github.com/zai-org/ZCode/commit/" + revision,
        }
    return release(
        agent.repository,
        agent.tagPrefix,
        preview=settings.get("channel") == "preview",
        version=version,
    )
