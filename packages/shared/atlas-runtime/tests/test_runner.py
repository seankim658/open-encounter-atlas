from __future__ import annotations

import datetime as dt
import fcntl
import logging
import re
from pathlib import Path

import pytest

from atlas_runtime.healthchecks import HealthcheckMonitor
from atlas_runtime.runner import StageRunner
from atlas_runtime.settings import RuntimeSettings

DATES = [dt.date(2026, 11, 29), dt.date(2026, 11, 30), dt.date(2026, 12, 1)]
URL = "https://hc-ping.com/fetch-check"


class Recorder:
    def __init__(self) -> None:
        self.pings: list[tuple[str, str]] = []

    def __call__(self, url: str, body: bytes) -> None:
        endpoint = re.sub(r"\?rid=.*$", "", url).removeprefix(URL)
        self.pings.append((endpoint or "/success", body.decode()))


class Harness:
    def __init__(self, root: Path) -> None:
        self.settings = RuntimeSettings(
            lock_file=root / "batch.lock",
            scratch_root=root / "scratch",
            healthcheck_url=URL,
            config_file=root / "detection.toml",
        )
        self.recorder = Recorder()
        self.priority_lowered = 0
        self.runner = StageRunner(
            self.settings, HealthcheckMonitor(URL, self.recorder), self.lower_priority
        )

    def lower_priority(self) -> None:
        self.priority_lowered += 1


@pytest.fixture
def harness(tmp_path: Path) -> Harness:
    return Harness(tmp_path)


def test_every_date_runs_in_its_own_scratch_under_the_lock(harness: Harness) -> None:
    seen: list[tuple[dt.date, Path, bool]] = []

    def process(date: dt.date, scratch: Path) -> None:
        lock_file = harness.settings.lock_file
        assert lock_file is not None
        with lock_file.open("a") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = False
            except BlockingIOError:
                locked = True
        seen.append((date, scratch, locked))

    assert harness.runner.run("fetch", DATES, process) == 0
    assert [date for date, _, _ in seen] == DATES
    assert all(locked for _, _, locked in seen)
    assert [scratch.name for _, scratch, _ in seen] == ["2026-11-29", "2026-11-30", "2026-12-01"]
    assert not any(scratch.exists() for _, scratch, _ in seen)
    assert harness.priority_lowered == 1
    assert harness.recorder.pings == [
        ("/start", ""),
        ("/success", "fetch: 3 dates run, 0 failed"),
    ]


def test_a_failed_date_is_reported_and_the_rest_still_run(
    harness: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    ran: list[dt.date] = []

    def process(date: dt.date, scratch: Path) -> None:
        ran.append(date)
        if date == DATES[1]:
            raise ConnectionError("GitHub did not answer")

    with caplog.at_level(logging.ERROR):
        assert harness.runner.run("fetch", DATES, process) == 1
    assert ran == DATES
    assert "fetch 2026-11-30 failed" in caplog.text
    assert "Traceback" in caplog.text
    assert harness.recorder.pings[-1] == (
        "/fail",
        "fetch: 3 dates run, 1 failed\n2026-11-30 failed: ConnectionError: GitHub did not answer",
    )


def test_an_interrupted_run_reports_failure_and_stops(harness: Harness) -> None:
    def process(date: dt.date, scratch: Path) -> None:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        harness.runner.run("fetch", DATES, process)
    assert harness.recorder.pings[-1] == (
        "/fail",
        "fetch stopped before finishing: KeyboardInterrupt()",
    )
    assert not (harness.settings.scratch_root / "fetch" / "2026-11-29").exists()


def test_finishing_runs_once_after_the_dates_under_the_lock(harness: Harness) -> None:
    order: list[str] = []

    def finish() -> None:
        lock_file = harness.settings.lock_file
        assert lock_file is not None
        with lock_file.open("a") as handle, pytest.raises(BlockingIOError):
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        order.append("finish")

    def process(date: dt.date, scratch: Path) -> None:
        order.append(date.isoformat())

    assert harness.runner.run("publish", DATES, process, finish) == 0
    assert order == ["2026-11-29", "2026-11-30", "2026-12-01", "finish"]
    assert harness.recorder.pings[-1] == ("/success", "publish: 3 dates run, 0 failed")


def test_finishing_runs_when_no_date_is_due(harness: Harness) -> None:
    finished: list[bool] = []
    assert (
        harness.runner.run("publish", [], lambda date, scratch: None, lambda: finished.append(True))
        == 0
    )
    assert finished == [True]


def test_a_failed_finish_is_reported_without_counting_as_a_date(
    harness: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    def finish() -> None:
        raise OSError("public store did not answer")

    with caplog.at_level(logging.ERROR):
        assert harness.runner.run("publish", DATES, lambda date, scratch: None, finish) == 1
    assert "publish finishing failed" in caplog.text
    assert harness.recorder.pings[-1] == (
        "/fail",
        "publish: 3 dates run, 0 failed\nfinishing failed: OSError: public store did not answer",
    )
