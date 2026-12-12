from __future__ import annotations

import datetime as dt
import hashlib
import logging
from pathlib import Path

import pytest
from extract_release_kit import DATE, FakeRelease, ok_manifest

from atlas_extract.cli import Services, parse_arguments, run
from atlas_records.completions import load_completion_record
from atlas_records.manifests import save_manifest
from atlas_runtime.errors import RuntimeSetupError
from atlas_storage.local import LocalStore

REPOSITORY_CONFIG = Path(__file__).parents[4] / "config" / "detection.toml"
EXTRACT_URL = "https://hc-ping.com/extract-check"
PLENTY = 50_000_000_000


class Harness:
    def __init__(self, root: Path, release: FakeRelease) -> None:
        self.root = root
        self.release = release
        self.store = LocalStore(root / "private")
        self.now = dt.datetime(2026, 11, 30, 6, 30, tzinfo=dt.UTC)
        self.free = PLENTY
        self.pings: list[tuple[str, str]] = []
        self.environment = {
            "ATLAS_STORAGE_URL": f"file:{root}/private",
            "ATLAS_PUBLIC_STORAGE_URL": f"file:{root}/public",
            "ATLAS_SCRATCH_DIR": str(root / "scratch"),
            "ATLAS_CONFIG_FILE": str(REPOSITORY_CONFIG),
            "ATLAS_HEALTHCHECK_EXTRACT_URL": EXTRACT_URL,
        }

    def run(self, *argv: str) -> int:
        services = Services(
            self.release, lambda: self.now, lambda: None, self.record_ping, lambda _: self.free
        )
        return run(parse_arguments(list(argv)), self.environment, services)

    def record_ping(self, url: str, body: bytes) -> None:
        self.pings.append((url.split("?")[0], body.decode()))

    def add_date(self, date: dt.date) -> None:
        save_manifest(self.store, ok_manifest(self.release.assets(), date))

    def built(self) -> list[dt.date]:
        return sorted(
            date
            for date in (DATE - dt.timedelta(days=days) for days in range(40))
            if load_completion_record(self.store, "extract", date)
        )


@pytest.fixture
def harness(tmp_path: Path, release: FakeRelease) -> Harness:
    return Harness(tmp_path, release)


def test_named_date_is_extracted_and_pings_success(harness: Harness) -> None:
    harness.add_date(DATE)
    assert harness.run("2026-11-29") == 0
    assert harness.built() == [DATE]
    assert harness.store.exists("clips/2026-11-29.parquet")
    assert harness.pings[-1] == (EXTRACT_URL, "extract: 1 dates run, 0 failed")


def test_nightly_run_builds_unbuilt_dates_newest_first_up_to_the_limit(
    harness: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    for days in range(4):
        harness.add_date(DATE - dt.timedelta(days=days))
    with caplog.at_level(logging.INFO):
        assert harness.run("--nightly", "--max-dates", "2") == 0
    assert harness.built() == [DATE - dt.timedelta(days=1), DATE]
    assert "2 more dates wait for a later run: 2026-11-27, 2026-11-26" in caplog.text

    assert harness.run("--nightly") == 0
    assert harness.built() == [DATE - dt.timedelta(days=days) for days in (3, 2, 1, 0)]


def test_nightly_run_with_nothing_to_build_succeeds(harness: Harness) -> None:
    assert harness.run("--nightly") == 0
    assert harness.pings[-1] == (EXTRACT_URL, "extract: 0 dates run, 0 failed")


def test_date_that_fails_fails_the_run(harness: Harness) -> None:
    assert harness.run("2026-11-29") == 1
    assert harness.pings[-1][0] == f"{EXTRACT_URL}/fail"
    assert "has no ok source manifest" in harness.pings[-1][1]


def test_too_little_free_disk_stops_the_run_and_pings_failure(harness: Harness) -> None:
    harness.add_date(DATE)
    harness.free = 14_000_000_000
    with pytest.raises(
        RuntimeSetupError, match=r"extraction needs 15 GB free under .*, but only 14\.0 GB is"
    ):
        harness.run("--nightly")
    assert harness.pings == [(f"{EXTRACT_URL}/fail", harness.pings[0][1])]
    assert "extract cannot start: extraction needs 15 GB free" in harness.pings[0][1]
    assert harness.built() == []


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["--nightly", "2026-11-29"],
        ["2026-11-29", "--max-dates", "2"],
        ["--nightly", "--max-dates", "0"],
    ],
)
def test_bad_arguments_exit_with_status_2(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        parse_arguments(argv)
    assert raised.value.code == 2


def test_run_keeps_the_config_it_ran_with(harness: Harness) -> None:
    harness.run("2026-11-29")
    raw = REPOSITORY_CONFIG.read_bytes()
    stored = harness.root / "private" / "configs" / f"{hashlib.sha256(raw).hexdigest()}.toml"
    assert stored.read_bytes() == raw
