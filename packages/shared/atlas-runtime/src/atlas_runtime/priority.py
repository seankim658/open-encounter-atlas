"""Run below the CPU priority of the host's long-running services."""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

STAGE_NICENESS = 10


def lower_cpu_priority() -> int:
    """Raise this process's niceness to at least 10 and return the niceness it runs at.

    Services start at niceness 0, so the stage yields the CPU to them. A
    process already started nicer, such as under a systemd unit with Nice=19,
    is left as it is.
    """
    current = os.getpriority(os.PRIO_PROCESS, 0)
    if current < STAGE_NICENESS:
        os.setpriority(os.PRIO_PROCESS, 0, STAGE_NICENESS)
        current = STAGE_NICENESS
    logger.info("running at niceness %d", current)
    return current
