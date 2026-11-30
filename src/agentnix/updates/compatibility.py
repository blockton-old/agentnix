"""Versioned recipe adaptations retained inside consumer-owned snapshots."""

import json
import re
import shutil
import tomllib
from pathlib import Path
from agentnix.errors import StackError
from agentnix.resources import data_path
from agentnix.sources.git import fetch


def patch_omp_recipe(text):
    if "# agentnix: use upstream's pinned Rust toolchain" in text:
        return text
    if "  rustc,\n  cargo,\n" not in text or "  versionData = " not in text:
        raise StackError(
            "The omp recipe toolchain layout changed; refresh its compatibility adapter"
        )
    text = text.replace("  rustc,\n  cargo,\n", "  inputs,\n  system,\n", 1)
    text = text.replace(
        "  versionData = ",
        """  # agentnix: use upstream's pinned Rust toolchain
  toolchainSpec = builtins.fromJSON (builtins.readFile ./agentnix-toolchain.json);
  toolchainPkgs = import inputs.nixpkgs {
    inherit system;
    overlays = [ (import ../../agentnix-support/rust-overlay) ];
  };
  toolchain = toolchainPkgs.rust-bin.nightly.${toolchainSpec.date}.minimal;
  versionData = """,
        1,
    )
    if "    rustc\n    cargo\n" not in text:
        raise StackError(
            "The omp recipe build-tool list changed; refusing an incomplete adaptation"
        )
    text = text.replace("    rustc\n    cargo\n", "    toolchain\n", 1)
    # The exact upstream compiler satisfies MSRV; don't erase that constraint.
    text = text.replace("  unpinCargoMsrvHook,\n", "").replace("    unpinCargoMsrvHook\n", "")
    return text


def prepare_omp_toolchain(builder, source, system):
    result = json.loads(
        builder.nix("build", "--no-link", "--json", f"path:{source}#packages.{system}.omp.src")
    )
    application = Path(result[0]["outputs"]["out"])
    specification = application / "rust-toolchain.toml"
    if not specification.is_file():
        raise StackError("omp no longer declares its Rust toolchain; review upstream compatibility")
    declared = tomllib.loads(specification.read_text())["toolchain"]["channel"]
    if not re.fullmatch(r"nightly-\d{4}-\d{2}-\d{2}", declared):
        raise StackError(
            "omp requires a toolchain format not supported by the pinned recipe adapter"
        )
    spec = json.loads((data_path("catalog") / "recipes/omp-toolchain.json").read_text())["source"]
    overlay, actual = fetch(spec["url"], spec["rev"], builder.runner)
    if actual != spec["narHash"]:
        raise StackError("Rust toolchain manifest source hash mismatch")
    destination = source / "agentnix-support/rust-overlay"
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(overlay, destination, symlinks=True)
    # Recipe staging remains disposable and movable, including this nested source.
    for path in [destination, *destination.rglob("*")]:
        if not path.is_symlink():
            path.chmod(path.stat().st_mode | 0o200 | (0o100 if path.is_dir() else 0))
    package = source / "packages/omp"
    recipe = package / "package.nix"
    patched = patch_omp_recipe(recipe.read_text())
    (package / "agentnix-toolchain.json").write_text(
        json.dumps(
            {"channel": declared, "date": declared.removeprefix("nightly-"), "source": spec},
            indent=2,
        )
        + "\n"
    )
    recipe.write_text(patched)
