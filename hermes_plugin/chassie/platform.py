"""Cross-platform file locking for the standalone Hermes plugin."""
from contextlib import contextmanager
from pathlib import Path
import sys


@contextmanager
def file_lock(path, *, blocking=True):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as file:
        file.seek(0)
        if not file.read(1):
            file.seek(0)
            file.write(b'0')
            file.flush()
        file.seek(0)
        if sys.platform == 'win32':
            import msvcrt
            try:
                msvcrt.locking(file.fileno(), 2 if blocking else 1, 1)
            except OSError as exc:
                if not blocking:
                    raise BlockingIOError(str(exc)) from exc
                raise
            try:
                yield
            finally:
                file.seek(0)
                msvcrt.locking(file.fileno(), 0, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX if blocking else fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                yield
            finally:
                fcntl.flock(file, fcntl.LOCK_UN)
