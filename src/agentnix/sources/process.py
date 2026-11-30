import os
import subprocess
from pathlib import Path
from agentnix.errors import StackError


class Runner:
    def run(
        self,
        args: list[str],
        *,
        cwd: Path | None = None,
        env: dict | None = None,
        timeout: int = 3600,
    ) -> str:
        process = None
        try:
            process = subprocess.Popen(
                args,
                cwd=cwd,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )
            stdout, stderr = process.communicate(timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as exc:
            if process is not None:
                import signal

                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate()
            raise StackError(
                f"Cannot complete {Path(args[0]).name}; check installation and connectivity"
            ) from exc
        if process.returncode:
            # Extract only a constrained derivation path, never raw output: the
            # latter may contain credentials or application configuration.
            hint = ""
            if Path(args[0]).name in {"nix", "nix-build"}:
                import re

                failed = re.search(
                    r"(?:[Cc]annot build|builder for) ['\"]?(/nix/store/[a-z0-9]{32}-[A-Za-z0-9+._=-]+\.drv)",
                    stderr,
                )
                if failed:
                    hint = f". Build log: nix log {failed.group(1)}"
            raise StackError(
                f"{Path(args[0]).name} failed with exit code {process.returncode}; "
                "the previous environment was retained" + hint
            )
        return stdout.strip()

    def build_environment(self) -> dict:
        # Build/update tools never inherit provider credentials.
        allowed = {
            "PATH",
            "HOME",
            "USER",
            "TMPDIR",
            "NIX_PATH",
            "NIX_SSL_CERT_FILE",
            "SSL_CERT_FILE",
            "XDG_CACHE_HOME",
            "NIX_REMOTE",
            "NIX_CONFIG",
            "LANG",
            "TERM",
        }
        return {key: value for key, value in os.environ.items() if key in allowed}
