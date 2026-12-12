from __future__ import annotations

import datetime as dt
import hashlib
import logging
from pathlib import Path

import pytest
from ra_event_kit import DATE, charlotte_points, real_advisory_file, save_extraction

from atlas_geometry.region import RegionError
from atlas_ra.cli import Services, parse_arguments, run
from atlas_records.completions import load_completion_record, save_completion_record
from atlas_storage.local import LocalStore

REPOSITORY_CONFIG = Path(__file__).parents[4] / "config" / "detection.toml"
RA_URL = "https://hc-ping.com/ra-check"


class Harness:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.store = LocalStore(root / "private")
        self.now = dt.datetime(2026, 11, 30, 7, 0, tzinfo=dt.UTC)
        self.pings: list[tuple[str, str]] = []
        self.environment = {
            "ATLAS_STORAGE_URL": f"file:{root}/private",
            "ATLAS_PUBLIC_STORAGE_URL": f"file:{root}/public",
            "ATLAS_SCRATCH_DIR": str(root / "scratch"),
            "ATLAS_CONFIG_FILE": str(REPOSITORY_CONFIG),
            "ATLAS_HEALTHCHECK_RA_URL": RA_URL,
        }

    def run(self, *argv: str) -> int:
        services = Services(lambda: self.now, lambda: None, self.record_ping)
        return run(parse_arguments(list(argv)), self.environment, services)

    def record_ping(self, url: str, body: bytes) -> None:
        self.pings.append((url.split("?")[0], body.decode()))

    def extract(self) -> None:
        save_extraction(self.store, real_advisory_file(), charlotte_points(), self.root)

    def record(self) -> dt.datetime | None:
        record = load_completion_record(self.store, "ra", DATE)
        return record.completed_at if record else None


@pytest.fixture
def harness(tmp_path: Path) -> Harness:
    return Harness(tmp_path)


def test_named_date_is_built_and_pings_success(harness: Harness) -> None:
    harness.extract()
    assert harness.run("2026-11-29") == 0
    assert harness.store.exists("ra_events/2026-11-29.parquet")
    assert harness.record() == harness.now
    assert harness.pings[-1] == (RA_URL, "ra: 1 dates run, 0 failed")


def test_run_logs_each_date_with_events_in_the_region(
    harness: Harness, caplog: pytest.LogCaptureFixture
) -> None:
    harness.extract()
    with caplog.at_level(logging.INFO):
        harness.run("2026-11-29")
    assert "ra 2026-11-29: 3 of 10 events kept" in caplog.text
    assert "0 outside the region left out" in caplog.text


def test_region_file_that_does_not_match_its_digest_stops_the_run(harness: Harness) -> None:
    config = harness.root / "config" / "detection.toml"
    (config.parent / "region").mkdir(parents=True)
    config.write_bytes(REPOSITORY_CONFIG.read_bytes())
    (config.parent / "region" / "us48-12nm.geojson").write_text("{}")
    harness.environment["ATLAS_CONFIG_FILE"] = str(config)
    harness.extract()
    with pytest.raises(RegionError, match="but the config names"):
        harness.run("2026-11-29")
    assert harness.pings[0][0] == f"{RA_URL}/fail"
    assert "ra cannot start: the region boundary" in harness.pings[0][1]
    assert harness.record() is None


def test_nightly_run_builds_an_extracted_date_once(harness: Harness) -> None:
    harness.extract()
    assert harness.run("--nightly") == 0
    built_at = harness.record()
    harness.now += dt.timedelta(hours=1)
    assert harness.run("--nightly") == 0
    assert harness.record() == built_at
    assert harness.pings[-1] == (RA_URL, "ra: 0 dates run, 0 failed")


def test_nightly_run_builds_again_after_extraction_rebuilds(harness: Harness) -> None:
    harness.extract()
    harness.run("--nightly")
    extraction = load_completion_record(harness.store, "extract", DATE)
    assert extraction is not None
    later = extraction.model_copy(update={"completed_at": harness.now + dt.timedelta(minutes=5)})
    save_completion_record(harness.store, later)
    harness.now += dt.timedelta(hours=1)
    assert harness.run("--nightly") == 0
    assert harness.record() == harness.now


def test_nightly_run_waits_for_extraction(harness: Harness) -> None:
    assert harness.run("--nightly") == 0
    assert harness.record() is None


def test_named_date_not_extracted_fails_the_run(harness: Harness) -> None:
    assert harness.run("2026-11-29") == 1
    assert harness.pings[-1][0] == f"{RA_URL}/fail"
    assert "has no ok source manifest" in harness.pings[-1][1]


@pytest.mark.parametrize(
    "argv",
    [[], ["--nightly", "2026-11-29"], ["2026-11-29", "--max-dates", "2"]],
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
