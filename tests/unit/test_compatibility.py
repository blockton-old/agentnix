import pytest
from agentnix.errors import StackError
from agentnix.updates.compatibility import patch_omp_recipe


RECIPE = """{
  inputsUnused,
  rustc,
  cargo,
  unpinCargoMsrvHook,
}:
let
  versionData = {};
in {
  nativeBuildInputs = [
    unpinCargoMsrvHook
    rustc
    cargo
    bindgenHook
  ];
}
"""


def test_omp_uses_exact_nightly_and_preserves_msrv_checks():
    patched = patch_omp_recipe(RECIPE)
    assert "toolchainSpec.date}.minimal" in patched
    assert "agentnix-support/rust-overlay" in patched
    assert "    toolchain\n" in patched
    assert "unpinCargoMsrvHook" not in patched
    assert "    bindgenHook\n" in patched
    assert patch_omp_recipe(patched) == patched


def test_changed_recipe_shape_stops_adaptation():
    with pytest.raises(StackError, match="layout changed"):
        patch_omp_recipe("unknown newer recipe")


def test_qwen_update_uses_selected_version_instead_of_upstream_latest(tmp_path):
    from agentnix.agents.registry import get
    from agentnix.updates.builder import Builder

    commands = []

    class RecordingRunner:
        def build_environment(self):
            return {}

        def run(self, args, **kwargs):
            commands.append(args)

    class PinnedBuilder(Builder):
        def nix(self, *args, **kwargs):
            pytest.fail("The latest-only Qwen updateScript must not be invoked")

        def metadata(self, *args):
            return {"version": "0.29.0"}

    PinnedBuilder(RecordingRunner())._update_recipe(
        tmp_path, get("qwen"), {"version": "0.29.0", "tag": "v0.29.0"}, "x86_64-linux"
    )
    assert ["nix-update", "--flake", "--version", "0.29.0", "qwen-code"] in commands
