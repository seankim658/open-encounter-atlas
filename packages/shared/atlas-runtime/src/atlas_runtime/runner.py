"""Run one stage over a list of dates under the host's batch rules."""

from __future__ import annotations

import datetime as dt
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from atlas_runtime.healthchecks import HealthcheckMonitor
from atlas_runtime.lock import batch_lock
from atlas_runtime.priority import lower_cpu_priority
from atlas_runtime.scratch import date_scratch
from atlas_runtime.settings import RuntimeSettings

logger = logging.getLogger(__name__)

DateProcessor = Callable[[dt.date, Path], None]
Finisher = Callable[[], None]


@dataclass(frozen=True)
class Failure:
    """A date, or the finishing step, that raised, and why."""

    subject: str
    reason: str


class StageRunner:
    """Run a stage's work for each date, at low priority and under the batch lock.

    Each date gets its own scratch folder. A date that raises is logged with
    its traceback and recorded, and the rest still run. A finishing step,
    when given, runs once after the dates, still under the lock, and its
    failure is recorded the same way. The run is reported to Healthchecks.io
    as a success only when every date and the finishing step succeeded.
    """

    def __init__(
        self,
        settings: RuntimeSettings,
        monitor: HealthcheckMonitor,
        lower_priority: Callable[[], object] = lower_cpu_priority,
    ) -> None:
        self._settings = settings
        self._monitor = monitor
        self._lower_priority = lower_priority

    def run(
        self,
        stage: str,
        dates: Sequence[dt.date],
        process: DateProcessor,
        finish: Finisher | None = None,
    ) -> int:
        """Return 0 when every date and FINISH succeeded and 1 when any failed."""
        self._lower_priority()
        with batch_lock(self._settings.lock_file):
            self._monitor.start()
            try:
                failures = self._run_each(stage, dates, process)
                if finish is not None:
                    failures += run_finish(stage, finish)
            except BaseException as error:
                self._monitor.fail(f"{stage} stopped before finishing: {error!r}")
                raise
            summary = summarize(stage, len(dates), failures)
            logger.info("%s", summary)
            if failures:
                self._monitor.fail(summary)
                return 1
            self._monitor.success(summary)
            return 0

    def _run_each(
        self, stage: str, dates: Sequence[dt.date], process: DateProcessor
    ) -> list[Failure]:
        failures = []
        for date in dates:
            started = time.monotonic()
            try:
                with date_scratch(self._settings.scratch_root, stage, date) as scratch:
                    process(date, scratch)
            except Exception as error:
                logger.exception("%s %s failed", stage, date)
                failures.append(Failure(date.isoformat(), describe_error(error)))
                continue
            logger.info("%s %s done in %.1f s", stage, date, time.monotonic() - started)
        return failures


def run_finish(stage: str, finish: Finisher) -> list[Failure]:
    try:
        finish()
    except Exception as error:
        logger.exception("%s finishing failed", stage)
        return [Failure("finishing", describe_error(error))]
    return []


def describe_error(error: Exception) -> str:
    return f"{type(error).__name__}: {error}"


def summarize(stage: str, count: int, failures: list[Failure]) -> str:
    """Count the dates that failed, and name each date or step that did."""
    dates_failed = sum(1 for failure in failures if failure.subject != "finishing")
    lines = [f"{stage}: {count} dates run, {dates_failed} failed"]
    lines += [f"{failure.subject} failed: {failure.reason}" for failure in failures]
    return "\n".join(lines)


def configure_logging() -> None:
    """Log to standard error with UTC timestamps, one line per record."""
    formatter = logging.Formatter(
        "%(asctime)sZ %(levelname)s %(name)s %(message)s", datefmt="%Y-%m-%dT%H:%M:%S"
    )
    formatter.converter = time.gmtime
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
