import contextlib
import os
import sys
import tempfile


@contextlib.contextmanager
def capture_stderr() -> None:
    with tempfile.TemporaryFile(mode="w+b") as tmp_fl:
        stderr_fd = sys.stderr.fileno()
        saved_fd = os.dup(stderr_fd)

        try:
            sys.stderr.flush()
            os.dup2(tmp_fl.fileno(), stderr_fd)
            yield tmp_fl
        finally:
            sys.stderr.flush()
            os.dup2(saved_fd, stderr_fd)
            os.close(saved_fd)
