"""Nix operations. All process invocations use argument arrays, never a shell."""

import json
import os
import shutil
import tempfile
from pathlib import Path
from agentnix.errors import StackError
from agentnix.resources import data_path
from agentnix.sources.git import fetch
from agentnix.sources.process import Runner

FLAGS = ["--extra-experimental-features", "nix-command flakes"]


class Builder:
    def __init__(self, runner=None):
        self.runner = runner or Runner()

    def nix(self, *args, cwd=None, timeout=3600):
        return self.runner.run(
            ["nix", *FLAGS, *args], cwd=cwd, env=self.runner.build_environment(), timeout=timeout
        )

    def system(self):
        return self.nix("eval", "--impure", "--raw", "--expr", "builtins.currentSystem")

    def recipe_source(self, agent):
        if agent.id == "zcode":
            path = os.environ.get("AGENTNIX_FLAKE")
            if path:
                return Path(path), "project"
            source = Path(__file__).resolve().parents[3]
            if (source / "flake.nix").exists():
                return source, "project"
            raise StackError("ZCode recipe is unavailable; use the Nix-packaged CLI")
        spec = json.loads((data_path("catalog") / "recipes/llm-agents.json").read_text())["source"]
        path = os.environ.get("AGENTNIX_RECIPES")
        if path:
            return Path(path), os.environ.get("AGENTNIX_RECIPE_REV", spec["rev"])
        path, actual = fetch(spec["url"], spec["rev"], self.runner)
        if actual != spec["narHash"]:
            raise StackError("Pinned recipe source hash does not match")
        return path, spec["rev"]

    def copy_recipe(self, source: Path, destination: Path):
        shutil.copytree(
            source,
            destination,
            symlinks=True,
            ignore=shutil.ignore_patterns(
                ".git",
                "__pycache__",
                ".pytest_cache",
                ".ruff_cache",
                ".venv",
                "dist",
                "result",
                "result-*",
                "agentnix-artifacts",
                ".agentnix",
            ),
        )
        # copytree preserves the Nix store root's read-only mode too. Moving a
        # directory between parents and running updaters both require it writable.
        destination.chmod(destination.stat().st_mode | 0o700)
        for path in destination.rglob("*"):
            if not path.is_symlink():
                path.chmod(path.stat().st_mode | 0o200 | (0o100 if path.is_dir() else 0))

    def metadata(self, source: Path, attribute: str, system: str):
        target = f"path:{source}#packages.{system}.{attribute}"
        value = json.loads(
            self.nix(
                "eval",
                "--json",
                target,
                "--apply",
                """p:
          let s = p.src or {}; in {
            version = p.version;
            source = if builtins.isAttrs s then {
              revision = s.rev or (s.tag or null);
              urls = s.urls or (if s ? url then [s.url] else []);
              hash = s.outputHash or null;
            } else {};
          }""",
            )
        )
        return {**value, "attribute": attribute}

    def build(self, source: Path, attribute: str, system: str):
        result = json.loads(
            self.nix(
                "build",
                "--no-link",
                "--json",
                f"path:{source}#packages.{system}.{attribute}",
                timeout=7200,
            )
        )
        return Path(result[0]["outputs"]["out"])

    def check(self, output: Path, agent):
        with tempfile.TemporaryDirectory(prefix="agentnix-check-") as temporary:
            env = self.runner.build_environment()
            env.update(
                HOME=temporary,
                XDG_CONFIG_HOME=temporary + "/config",
                XDG_STATE_HOME=temporary + "/state",
                XDG_CACHE_HOME=temporary + "/cache",
            )
            self.runner.run(
                [
                    str(agent.command_path(output)),
                    "--version" if agent.id != "zcode" else "--help",
                ],
                cwd=Path(temporary),
                env=env,
                timeout=60,
            )

    def check_configuration(self, outputs, documents, links, changes, paths, config):
        """Run non-model host diagnostics against a private candidate HOME."""
        diagnostics = {
            "codex": ["features", "list"],
            "claude-code": ["plugin", "list", "--json"],
            "pi": ["list"],
            "opencode": ["debug", "config"],
            "mimo": ["debug", "config"],
            "gemini": ["extensions", "list"],
            "qwen": ["extensions", "list"],
            "kimi": ["doctor"],
            "zcode": ["doctor", "--json"],
        }
        from agentnix.agents.registry import get
        from agentnix.state.generations import capture, materialize
        from agentnix.state.paths import native_config_home

        planned = {item["path"]: item["after"] for item in changes}
        with tempfile.TemporaryDirectory(prefix="agentnix-config-check-") as temporary:
            home, project = Path(temporary) / "home", Path(temporary) / "project"
            home.mkdir()
            project.mkdir()
            config_home = native_config_home(paths.home)

            def mapped(path):
                if paths.project and path.is_relative_to(paths.project):
                    return project / path.relative_to(paths.project)
                if path.is_relative_to(config_home):
                    return home / ".config" / path.relative_to(config_home)
                if path.is_relative_to(paths.home):
                    return home / path.relative_to(paths.home)
                raise StackError("Native configuration target is outside the selected scope")

            for doc in documents:
                item = dict(planned.get(str(doc.path.absolute()), capture(doc.path)))
                if item["kind"] == "file":
                    native_roots = {entry.path.parent for entry in documents} | {
                        entry.path.parent for entry in links
                    }
                    native_roots.difference_update({paths.home, paths.project})
                    for original in sorted(
                        native_roots, key=lambda item: len(str(item)), reverse=True
                    ):
                        item["value"] = item["value"].replace(str(original), str(mapped(original)))
                    materialize(mapped(doc.path), item)
            for link in links:
                # Scheduler units are not application inputs.
                if "systemd" not in link.path.parts:
                    materialize(mapped(link.path), {"kind": "link", "value": str(link.target)})
            environment = self.runner.build_environment()
            environment.update(
                HOME=str(home),
                XDG_CONFIG_HOME=str(home / ".config"),
                XDG_STATE_HOME=str(home / ".local/state"),
                XDG_CACHE_HOME=str(home / ".cache"),
                OPENCODE_DISABLE_MODELS_FETCH="1",
                OPENCODE_DISABLE_AUTOUPDATE="1",
            )
            for provider_name, provider in config["providers"].items():
                variable = provider["credential"].get(
                    "env", "AGENTNIX_" + provider_name.upper().replace("-", "_") + "_KEY"
                )
                environment[variable] = "agentnix-validation-placeholder"
            for agent in config["agents"].values():
                for variable in agent.get("environment", {}):
                    environment[variable] = "agentnix-validation-placeholder"
            environment["ANTHROPIC_API_KEY"] = "agentnix-validation-placeholder"
            for name, output in outputs.items():
                if name in diagnostics:
                    self.runner.run(
                        [str(get(name).command_path(output)), *diagnostics[name]],
                        cwd=project,
                        env=environment,
                        timeout=90,
                    )

    def hash(self, source: Path):
        return self.nix("hash", "path", str(source))

    def root(self, output: Path, root: Path):
        root.parent.mkdir(parents=True, exist_ok=True)
        self.runner.run(
            ["nix-store", "--add-root", str(root), "--indirect", "--realise", str(output)],
            env=self.runner.build_environment(),
        )

    def update_recipe(self, source: Path, agent, target: dict, system: str):
        # Upstream updaters use .# references. Isolate them from any enclosing
        # consumer checkout; no commits or global Git configuration are needed.
        gitdir = source / ".git"
        if gitdir.exists():
            raise StackError("Updater requires a disposable recipe copy without Git metadata")
        environment = self.runner.build_environment()
        self.runner.run(["git", "init", "--quiet", str(source)], env=environment)
        try:
            self.runner.run(["git", "-C", str(source), "add", "--all"], env=environment)
            self._update_recipe(source, agent, target, system)
        except StackError as exc:
            raise StackError(
                f"{agent.id} {target['version']}: the pinned recipe could not regenerate complete build metadata. Check connectivity or refresh the recipe input for upstream packaging changes; the active generation was retained. {exc}"
            ) from exc
        finally:
            shutil.rmtree(gitdir, ignore_errors=True)
            # Updater imports can embed transient staging paths in bytecode.
            # Keep those runtime caches out of the locked recipe and exports.
            for cache in source.rglob("__pycache__"):
                if cache.is_dir() and not cache.is_symlink():
                    shutil.rmtree(cache)

    def _update_recipe(self, source: Path, agent, target: dict, system: str):
        attribute = agent.package
        if agent.id == "zcode":
            self.nix(
                "flake",
                "update",
                "zcode",
                "--flake",
                "path:" + str(source),
                "--override-input",
                "zcode",
                "github:zai-org/ZCode/" + target["rev"],
                cwd=source,
            )
            path = source / "nix/packages/zcode-cli.json"
            value = json.loads(path.read_text())
            value.update(
                version=target["version"],
                pnpmHash="sha256-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            )
            path.write_text(json.dumps(value, indent=2) + "\n")
            import re
            import subprocess

            result = subprocess.run(
                [
                    "nix",
                    *FLAGS,
                    "build",
                    "--no-link",
                    "--json",
                    f"path:{source}#packages.{system}.{attribute}.pnpmDeps",
                ],
                env=self.runner.build_environment(),
                capture_output=True,
                text=True,
                timeout=7200,
            )
            matches = re.findall(r"got:\s+(sha256-[A-Za-z0-9+/]+=)", result.stderr)
            if not matches:
                raise StackError(
                    "Cannot resolve ZCode workspace dependency hash; upstream packaging may have changed"
                )
            value["pnpmHash"] = matches[-1]
            path.write_text(json.dumps(value, indent=2) + "\n")
            return
        # Upstream updateScript carries all required tools and regenerates dependency metadata.
        # A scoped hook selects an exact release without overriding unrelated dependency lookups.
        hook = source / "scripts/updater/__init__.py"
        if hook.exists():
            text = hook.read_text()
            if "# agentnix exact-release hook" not in text:
                patch = (data_path("catalog") / "recipes/pin_hook.py.txt").read_text()
                hook.write_text(text + "\n\n" + patch)
            (source / ".agentnix-target.json").write_text(
                json.dumps({**target, "repository": agent.repository, "package": agent.package})
            )
        self.runner.run(
            ["git", "-C", str(source), "add", "--all"], env=self.runner.build_environment()
        )
        # Qwen's custom updater discovers its own latest version via Git and
        # ignores the exact-release hook. Use nix-update with our selected pin.
        use_script = False
        if agent.id != "qwen":
            try:
                self.nix(
                    "eval",
                    "--raw",
                    f"path:{source}#packages.{system}.{attribute}.updateScript.name",
                )
                use_script = True
            except StackError:
                pass
        if not use_script:
            self.runner.run(
                ["nix-update", "--flake", "--version", target["version"], attribute],
                cwd=source,
                env=self.runner.build_environment(),
                timeout=7200,
            )
        else:
            self.nix(
                "run",
                f"path:{source}#packages.{system}.{attribute}.updateScript",
                cwd=source,
                timeout=7200,
            )
        if agent.id == "omp":
            from agentnix.updates.compatibility import prepare_omp_toolchain

            prepare_omp_toolchain(self, source, system)
        actual = self.metadata(source, attribute, system)["version"]
        if actual != target["version"]:
            raise StackError(
                f"{agent.id} recipe produced version {actual}, expected {target['version']}; refusing activation"
            )
