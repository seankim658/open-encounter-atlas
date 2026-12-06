from __future__ import annotations

import re
import subprocess
import sys

# configure_logging replaces the root handlers, which would remove pytest's own,
# so it runs in a separate interpreter.
PROGRAM = """
import logging
from atlas_runtime.runner import configure_logging
configure_logging()
logging.getLogger("atlas_fetch").info("fetched %s", "2026-11-29")
logging.getLogger("atlas_fetch").debug("not shown")
"""


def test_log_lines_carry_a_utc_timestamp_level_and_logger() -> None:
    result = subprocess.run(
        [sys.executable, "-c", PROGRAM], capture_output=True, text=True, check=True
    )
    assert result.stdout == ""
    assert re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z INFO atlas_fetch fetched 2026-11-29\n",
        result.stderr,
    )
