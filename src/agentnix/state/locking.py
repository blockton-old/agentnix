import fcntl
from contextlib import contextmanager
from pathlib import Path
from agentnix.errors import StackError


@contextmanager
def locked(state: Path):
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state / "operation.lock").open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise StackError("Another agentnix operation is running for this environment") from exc
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)
