"""Give each date its own scratch folder, removed however the date ends."""

from __future__ import annotations

import datetime as dt
import logging
import re
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from atlas_runtime.errors import RuntimeSetupError

logger = logging.getLogger(__name__)

STAGE_NAME = re.compile(r"^[a-z][a-z0-9-]*$")


@contextmanager
def date_scratch(root: Path, stage: str, date: dt.date) -> Iterator[Path]:
    """Yield an empty folder at ROOT/STAGE/DATE and delete it when the block ends.

    A folder left behind by a run that was killed is cleared before use, so
    every date starts empty and nothing piles up across runs.
    """
    if not STAGE_NAME.match(stage):
        raise RuntimeSetupError(f"stage name {stage!r} must be lower-case letters, digits and '-'")
    folder = root / stage / date.isoformat()
    if folder.exists():
        logger.warning("clearing scratch left by an earlier run in %s", folder)
        shutil.rmtree(folder)
    try:
        folder.mkdir(parents=True)
    except OSError as error:
        raise RuntimeSetupError(f"cannot create the scratch folder {folder}: {error}") from error
    try:
        yield folder
    finally:
        shutil.rmtree(folder)
