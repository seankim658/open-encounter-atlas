from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import pytest
from publish_kit import (
    DATE,
    EVENTS_BUILT_AT,
    PUBLISH_CONFIG,
    PUBLISH_CONFIG_SHA256,
    RA_CONFIG,
    RA_CONFIG_SHA256,
    event_key,
    point,
    save_advisory_outputs,
    save_aircraft_file,
    save_record,
)

from atlas_publish.aircraft_file import AircraftFileError
from atlas_publish.builder import BuildError, DateBuilder, PublishContext
from atlas_records.completions import load_completion_record
from atlas_schemas.ra_events import ra_events_key
from atlas_schemas.ra_messages import ra_messages_key
from atlas_storage.local import LocalStore

CRJ = event_key("a71aa5")
PUBLISHED_AT = dt.datetime(2026, 11, 30, 7, 0, tzinfo=dt.UTC)
CONTEXT = PublishContext(
    clip_row_group_rows=4096,
    config_sha256=PUBLISH_CONFIG_SHA256,
    pipeline_version="0.1.0+abc1234",
    memory_limit_mb=256,
)
STAGED_EVENTS = "staging/ra/events/2026-11-29.parquet"
STAGED_MESSAGES = "staging/ra/messages/2026-11-29.parquet"
STAGED_CLIPS = "staging/ra/clips/2026-11-29.parquet"
STAGED_AIRCRAFT = "staging/ra/aircraft/2026-11-29.parquet"


class Setup:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.store = LocalStore(root / "private")
        self.scratch = root / "scratch"
        self.scratch.mkdir()

    def save_outputs(self) -> None:
        save_advisory_outputs(self.store, [CRJ], [point("a71aa5", [CRJ], 7114.0)], self.root)

    def build(self) -> str:
        builder = DateBuilder(self.store, CONTEXT)
        return builder.build(DATE, self.scratch, PUBLISHED_AT).describe(DATE)


@pytest.fixture
def setup(tmp_path: Path) -> Setup:
    return Setup(tmp_path)


def test_a_date_is_staged_with_its_events_and_messages_unchanged(setup: Setup) -> None:
    setup.save_outputs()
    setup.build()
    assert setup.store.get(STAGED_EVENTS) == setup.store.get(ra_events_key(DATE))
    assert setup.store.get(STAGED_MESSAGES) == setup.store.get(ra_messages_key(DATE))
    assert setup.store.exists(STAGED_CLIPS)


def test_a_staged_date_records_its_completion(setup: Setup) -> None:
    setup.save_outputs()
    setup.build()
    record = load_completion_record(setup.store, "publish", DATE)
    assert record is not None
    assert record.completed_at == PUBLISHED_AT
    assert record.config_sha256 == PUBLISH_CONFIG_SHA256


def test_summary_counts_events_messages_rows_row_groups_and_aircraft(setup: Setup) -> None:
    setup.save_outputs()
    summary = setup.build()
    assert summary.startswith(
        "publish 2026-11-29: 1 events, 1 messages, 1 clip rows in 1 row groups and "
        "1 aircraft staged"
    )


def test_a_missing_aircraft_file_is_refused(setup: Setup) -> None:
    setup.save_outputs()
    setup.store.delete("aircraft/2026-11-29.parquet")
    with pytest.raises(
        BuildError, match=re.escape("private store holds no aircraft/2026-11-29.parquet")
    ):
        setup.build()
    assert not setup.store.exists(STAGED_EVENTS)


def test_an_aircraft_without_a_record_is_refused(setup: Setup) -> None:
    setup.save_outputs()
    save_aircraft_file(setup.store, [], setup.scratch)
    with pytest.raises(AircraftFileError, match="such as a71aa5"):
        setup.build()
    assert not setup.store.exists(STAGED_AIRCRAFT)


def test_a_date_without_a_manifest_is_refused(setup: Setup) -> None:
    with pytest.raises(BuildError, match="no ok source manifest to publish from"):
        setup.build()


def test_a_date_without_current_advisory_events_is_refused(setup: Setup) -> None:
    setup.save_outputs()
    setup.store.delete("runs/ra/2026-11-29.json")
    with pytest.raises(BuildError, match=re.escape("has no advisory events of v2026.11.29")):
        setup.build()


def test_events_older_than_the_latest_extraction_are_refused(setup: Setup) -> None:
    setup.save_outputs()
    save_record(setup.store, "extract", EVENTS_BUILT_AT + dt.timedelta(minutes=5))
    with pytest.raises(BuildError, match="built after its latest extraction"):
        setup.build()
    assert not setup.store.exists(STAGED_CLIPS)


def test_a_missing_event_file_is_refused(setup: Setup) -> None:
    setup.save_outputs()
    setup.store.delete(ra_events_key(DATE))
    with pytest.raises(
        BuildError, match=re.escape("private store holds no ra_events/2026-11-29.parquet")
    ):
        setup.build()


def test_a_missing_message_file_is_refused(setup: Setup) -> None:
    setup.save_outputs()
    setup.store.delete(ra_messages_key(DATE))
    with pytest.raises(
        BuildError, match=re.escape("private store holds no ra_messages/2026-11-29.parquet")
    ):
        setup.build()
    assert not setup.store.exists(STAGED_EVENTS)


def test_every_config_the_files_and_entry_name_is_staged(setup: Setup) -> None:
    setup.save_outputs()
    setup.build()
    staged = [
        f"staging/config/{PUBLISH_CONFIG_SHA256}.toml",
        f"staging/config/{RA_CONFIG_SHA256}.toml",
    ]
    assert setup.store.list_keys("staging/config/") == sorted(staged)
    assert setup.store.get(f"staging/config/{RA_CONFIG_SHA256}.toml") == RA_CONFIG
    assert setup.store.get(f"staging/config/{PUBLISH_CONFIG_SHA256}.toml") == PUBLISH_CONFIG


def test_a_config_the_private_store_lacks_is_refused(setup: Setup) -> None:
    setup.save_outputs()
    setup.store.delete(f"configs/{RA_CONFIG_SHA256}.toml")
    with pytest.raises(BuildError, match=f"no detection config with SHA-256 {RA_CONFIG_SHA256}"):
        setup.build()
    assert not setup.store.exists(STAGED_EVENTS)
