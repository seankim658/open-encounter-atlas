"""Keep pipeline stages from running beside the host's other batch jobs."""

from __future__ import annotations

import fcntl
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from atlas_runtime.errors import RuntimeSetupError

logger = logging.getLogger(__name__)


@contextmanager
def batch_lock(path: Path | None) -> Iterator[None]:
    """Hold an exclusive flock on PATH, waiting while another job holds it.

    Any job that takes flock on the same file, such as one started with the
    flock(1) command, is kept apart. A PATH of None takes no lock. The lock
    file is created when missing, but its folder must already exist.
    """
    if path is None:
        yield
        return
    try:
        handle = path.open("a")
    except OSError as error:
        raise RuntimeSetupError(f"cannot open the batch lock file {path}: {error}") from error
    with handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            logger.info("waiting for the batch lock %s, which another job holds", path)
            fcntl.flock(handle, fcntl.LOCK_EX)
        logger.info("holding the batch lock %s", path)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
