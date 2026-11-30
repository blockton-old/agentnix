import copy
import hashlib
import shutil
import tempfile
import uuid
from pathlib import Path
from agentnix.agents.registry import selected, get
from agentnix.errors import StackError
from agentnix.state.lockfile import read_lock
from agentnix.updates.builder import Builder
from agentnix.updates.resolver import resolve


class Engine:
    def __init__(self, paths, config, builder=None):
        self.paths, self.config = paths, config
        self.builder = builder or Builder()
        self.system = self.builder.system()
        self.lockfile = paths.lockfile(config)
        self.lock = read_lock(self.lockfile, self.system)
        if self.lock["system"] != self.system:
            raise StackError(
                "This lockfile belongs to a different platform; use a separate lockfile"
            )

    def prepare(self, names, *, update=False, pin=None):
        candidate = copy.deepcopy(self.lock)
        enabled = selected(self.config)
        candidate["agents"] = {k: v for k, v in candidate["agents"].items() if k in enabled}
        outputs = {}
        assets = self.lockfile.parent / "agentnix-artifacts"
        assets.mkdir(parents=True, exist_ok=True, mode=0o700)
        for name in names:
            if name not in enabled:
                raise StackError(f"Enable {name} before installing or updating it")
            agent = get(name)
            old = copy.deepcopy(candidate["agents"].get(name))
            requested = (
                pin or self.config["agents"][name].get("version") or candidate["pins"].get(name)
            )
            locked_revision = old.get("source", {}).get("rev") if name == "zcode" and old else None
            target = (
                resolve(agent, self.config["agents"][name], requested)
                if (update or (requested and (not old or old["version"] != requested)))
                and not (requested and requested == locked_revision)
                else None
            )
            if old and (target is None or target["version"] == old["version"]):
                source = self._source(old)
                output = self.builder.build(source, old["recipe"]["attribute"], self.system)
            else:
                original, revision = self.builder.recipe_source(agent)
                if old and old["recipe"]["attribute"] == agent.package:
                    original, revision = self._source(old), old["recipe"]["upstreamRevision"]
                with tempfile.TemporaryDirectory(prefix="staging-", dir=assets) as temp:
                    source = Path(temp) / "recipe"
                    self.builder.copy_recipe(original, source)
                    current = self.builder.metadata(source, agent.package, self.system)
                    if target and target["version"] != current["version"]:
                        self.builder.update_recipe(source, agent, target, self.system)
                    metadata = self.builder.metadata(source, agent.package, self.system)
                    output = self.builder.build(source, agent.package, self.system)
                    self.builder.check(output, agent)
                    nar_hash = self.builder.hash(source)
                    destination = assets / hashlib.sha256(nar_hash.encode()).hexdigest()[:24]
                    if not destination.exists():
                        shutil.move(str(source), destination)
                    old = {
                        "version": metadata["version"],
                        "recipe": {
                            "path": str(destination.relative_to(self.lockfile.parent)),
                            "narHash": nar_hash,
                            "upstreamRevision": revision,
                            "attribute": agent.package,
                        },
                        "source": {
                            "repository": agent.repository,
                            **(target or {}),
                            **metadata.get("source", {}),
                        },
                        "dependencies": dependency_metadata(destination, agent.package),
                        "output": str(output),
                    }
            self.builder.check(output, agent)
            old["output"] = str(output)
            candidate["agents"][name] = old
            outputs[name] = output
            self.builder.root(
                output,
                self.paths.state / "roots" / hashlib.sha256(str(output).encode()).hexdigest()[:24],
            )
        # Rebuild unchanged entries when assembling a complete managed environment.
        for name, entry in candidate["agents"].items():
            if name not in outputs:
                output = self.builder.build(
                    self._source(entry), entry["recipe"]["attribute"], self.system
                )
                self.builder.check(output, get(name))
                outputs[name] = output
                entry["output"] = str(output)
        return candidate, outputs

    def _source(self, entry):
        root = self.lockfile.parent.resolve()
        source = (root / entry["recipe"]["path"]).resolve()
        if not source.is_relative_to(root) or not source.exists():
            raise StackError(
                "Recipe artifact is missing or outside the lockfile directory; restore the exported artifacts"
            )
        if self.builder.hash(source) != entry["recipe"]["narHash"]:
            raise StackError("Recipe artifact hash mismatch; refusing to evaluate modified recipes")
        return source

    def environment(self, candidate, outputs):
        generation = self.paths.state / "environments" / uuid.uuid4().hex
        binary = generation / "bin"
        binary.mkdir(parents=True, mode=0o700)
        for name, output in outputs.items():
            agent = get(name)
            (binary / agent.executable).symlink_to(agent.command_path(output))
        return generation


def dependency_metadata(source, attribute):
    """Index build inputs retained in the supplementary recipe snapshot."""
    candidates = [source / "flake.lock"]
    directory = source / "packages" / attribute
    if directory.exists():
        candidates.extend(path for path in directory.rglob("*") if path.is_file())
    if attribute == "zcode-cli":
        candidates.extend((source / "nix/packages").glob("zcode-cli.*"))
    return [
        {
            "path": str(path.relative_to(source)),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in sorted(set(candidates))
        if path.is_file()
    ]
