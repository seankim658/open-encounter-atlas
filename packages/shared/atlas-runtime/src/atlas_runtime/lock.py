"""Keep pipeline stages from running beside the host's other batch jobs."""

from __future__ import annotations

import fcntl
import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from atlas_runtime.errors import RuntimeSetupError

logger = logging.getLogger(__name__)

LOCK_FILE_MODE = 0o666


@contextmanager
def batch_lock(path: Path | None) -> Iterator[None]:
    """Hold an exclusive flock on PATH, waiting while another job holds it.

    Any job that takes flock on the same file, such as one started with the
    flock(1) command, is kept apart. A PATH of None takes no lock. The lock
    file is created when missing, but its folder must already exist. Like
    flock(1), it is opened read-only, so a job only needs to be able to read
    a lock file another user owns.
    """
    if path is None:
        yield
        return
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_CREAT | os.O_CLOEXEC, LOCK_FILE_MODE)
    except OSError as error:
        raise RuntimeSetupError(f"cannot open the batch lock file {path}: {error}") from error
    with os.fdopen(descriptor, "rb") as handle:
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
