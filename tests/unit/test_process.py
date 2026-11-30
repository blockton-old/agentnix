import sys
import time
import pytest
from agentnix.sources.process import Runner
from agentnix.errors import StackError


def test_timeout_terminates_descendants_before_they_write(tmp_path):
    target = tmp_path / "descendant-output"
    child = (
        "import time,pathlib; time.sleep(0.5); pathlib.Path("
        + repr(str(target))
        + ").write_text('leaked')"
    )
    parent = (
        "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',"
        + repr(child)
        + "]); time.sleep(10)"
    )
    with pytest.raises(StackError, match="Cannot complete"):
        Runner().run([sys.executable, "-c", parent], timeout=0.15)
    time.sleep(0.6)
    assert not target.exists()


def test_readonly_recipe_root_can_be_updated_and_promoted(tmp_path):
    import shutil
    from agentnix.updates.builder import Builder

    original = tmp_path / "store-source"
    original.mkdir()
    (original / "flake.nix").write_text("{}")
    original.chmod(0o555)
    staging = tmp_path / "staging"
    staging.mkdir()
    copied = staging / "recipe"
    try:
        Builder().copy_recipe(original, copied)
        assert copied.stat().st_mode & 0o200
        (copied / "generated.json").write_text("{}")
        shutil.move(copied, tmp_path / "artifact")
        assert (tmp_path / "artifact/generated.json").exists()
    finally:
        original.chmod(0o755)


def test_nix_build_failure_exposes_only_a_safe_log_command(monkeypatch):
    import subprocess

    derivation = "/nix/store/" + "a" * 32 + "-omp-19.3.0.drv"

    class Failed:
        returncode = 1

        def communicate(self, **kwargs):
            return "PRIVATE-STDOUT", f"PRIVATE-STDERR\nerror: Cannot build '{derivation}'."

    monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: Failed())
    with pytest.raises(StackError) as result:
        Runner().run(["nix", "build", ".#omp"])
    assert f"nix log {derivation}" in str(result.value)
    assert "PRIVATE" not in str(result.value)


@pytest.mark.parametrize("failed", [False, True])
def test_updater_removes_runtime_caches_on_success_and_failure(tmp_path, failed):
    from types import SimpleNamespace
    from agentnix.updates.builder import Builder

    class NoProcesses:
        def build_environment(self):
            return {}

        def run(self, *args, **kwargs):
            pass

    class CacheBuilder(Builder):
        def _update_recipe(self, source, *args):
            cache = source / "scripts/__pycache__"
            cache.mkdir(parents=True)
            (cache / "updater.pyc").write_bytes(b"temporary staging path")
            (source / "metadata.json").write_text("{}")
            if failed:
                raise StackError("updater failed")

    builder = CacheBuilder(NoProcesses())
    args = (tmp_path, SimpleNamespace(id="omp"), {"version": "19.3.0"}, "x86_64-linux")
    if failed:
        with pytest.raises(StackError, match="updater failed"):
            builder.update_recipe(*args)
    else:
        builder.update_recipe(*args)
    assert not list(tmp_path.rglob("__pycache__"))
    assert (tmp_path / "metadata.json").read_text() == "{}"
