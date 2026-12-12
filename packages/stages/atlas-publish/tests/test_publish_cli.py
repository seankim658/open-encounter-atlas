from __future__ import annotations

import datetime as dt
import hashlib
import logging
from pathlib import Path

import pytest
from publish_kit import DATE, event_key, point, save_advisory_outputs, save_record

from atlas_publish.cli import Services, parse_arguments, run
from atlas_publish.release import ReleaseSettingsError
from atlas_records.completions import load_completion_record
from atlas_storage.local import LocalStore

REPOSITORY_CONFIG = Path(__file__).parents[4] / "config" / "detection.toml"
PUBLISH_URL = "https://hc-ping.com/publish-check"
CRJ = event_key("a71aa5")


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
            "ATLAS_HEALTHCHECK_PUBLISH_URL": PUBLISH_URL,
        }

    def run(self, *argv: str) -> int:
        services = Services(lambda: self.now, lambda: None, self.record_ping)
        return run(parse_arguments(list(argv)), self.environment, services)

    def record_ping(self, url: str, body: bytes) -> None:
        self.pings.append((url.split("?")[0], body.decode()))

    def save_outputs(self) -> None:
        points = [point("a71aa5", [CRJ], 7114.0)]
        save_advisory_outputs(self.store, [CRJ], points, self.root / "kit")


@pytest.fixture
def harness(tmp_path: Path) -> Harness:
    return Harness(tmp_path)


def test_named_date_is_staged_and_pings_success(harness: Harness) -> None:
    harness.save_outputs()
    assert harness.run("2026-11-29") == 0
    assert harness.store.exists("staging/ra/clips/2026-11-29.parquet")
    assert harness.pings[-1] == (PUBLISH_URL, "publish: 1 dates run, 0 failed")


def test_staging_writes_nothing_to_the_public_store(harness: Harness) -> None:
    harness.save_outputs()
    harness.run("2026-11-29")
    assert not (harness.root / "public").exists() or not any((harness.root / "public").iterdir())


def test_run_keeps_the_config_it_ran_with(harness: Harness) -> None:
    harness.save_outputs()
    harness.run("2026-11-29")
    sha256 = hashlib.sha256(REPOSITORY_CONFIG.read_bytes()).hexdigest()
    assert harness.store.get(f"configs/{sha256}.toml") == REPOSITORY_CONFIG.read_bytes()


def test_run_logs_what_each_date_staged(harness: Harness, caplog: pytest.LogCaptureFixture) -> None:
    harness.save_outputs()
    with caplog.at_level(logging.INFO):
        harness.run("2026-11-29")
    assert "publish 2026-11-29: 1 events, 1 messages and 1 clip rows" in caplog.text


def test_nightly_run_stages_a_date_whose_events_are_new(harness: Harness) -> None:
    harness.save_outputs()
    assert harness.run("--nightly") == 0
    record = load_completion_record(harness.store, "publish", DATE)
    assert record is not None
    assert record.completed_at == harness.now


def test_nightly_run_stages_a_date_again_once_its_events_are_rebuilt(harness: Harness) -> None:
    harness.save_outputs()
    harness.run("--nightly")
    save_record(harness.store, "ra", harness.now + dt.timedelta(minutes=1))
    harness.now += dt.timedelta(minutes=2)
    harness.run("--nightly")
    record = load_completion_record(harness.store, "publish", DATE)
    assert record is not None
    assert record.completed_at == harness.now


def test_nightly_run_waits_for_advisory_events(harness: Harness) -> None:
    harness.save_outputs()
    harness.store.delete("runs/ra/2026-11-29.json")
    assert harness.run("--nightly") == 0
    assert load_completion_record(harness.store, "publish", DATE) is None


def test_a_date_that_cannot_be_published_fails_the_run(harness: Harness) -> None:
    assert harness.run("2026-11-29") == 1
    url, body = harness.pings[-1]
    assert url == f"{PUBLISH_URL}/fail"
    assert body.startswith("publish: 1 dates run, 1 failed")


def test_a_released_layer_reaches_the_public_store(harness: Harness) -> None:
    harness.save_outputs()
    harness.environment["ATLAS_PUBLISH_RELEASED_LAYERS"] = "ra"
    assert harness.run("2026-11-29") == 0
    assert (harness.root / "public" / "index.json").exists()
    assert (harness.root / "public" / "ra" / "clips" / "2026-11-29.parquet").exists()


def test_a_nightly_run_with_no_due_date_still_releases(harness: Harness) -> None:
    harness.save_outputs()
    harness.run("--nightly")
    harness.environment["ATLAS_PUBLISH_RELEASED_LAYERS"] = "ra"
    assert harness.run("--nightly") == 0
    assert (harness.root / "public" / "ra" / "events" / "2026-11-29.parquet").exists()


def test_an_unknown_released_layer_stops_the_run(harness: Harness) -> None:
    harness.environment["ATLAS_PUBLISH_RELEASED_LAYERS"] = "approaches"
    with pytest.raises(ReleaseSettingsError):
        harness.run("--nightly")
    assert harness.pings[-1][0] == f"{PUBLISH_URL}/fail"
