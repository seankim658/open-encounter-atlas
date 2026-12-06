from __future__ import annotations

import subprocess
import sys

# Niceness can never be lowered again without privileges, so each case runs
# in its own interpreter rather than in the test process.
PROGRAM = """
import os
from atlas_runtime.priority import lower_cpu_priority
os.setpriority(os.PRIO_PROCESS, 0, {start})
print(lower_cpu_priority(), os.getpriority(os.PRIO_PROCESS, 0))
"""


def run_from(start: int) -> str:
    result = subprocess.run(
        [sys.executable, "-c", PROGRAM.format(start=start)],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def test_niceness_is_raised_to_ten() -> None:
    assert run_from(0) == "10 10"


def test_a_nicer_process_is_left_alone() -> None:
    assert run_from(19) == "19 19"
