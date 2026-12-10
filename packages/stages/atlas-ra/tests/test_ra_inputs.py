from __future__ import annotations

from pathlib import Path

import duckdb
import pytest
from ra_event_kit import (
    DATE,
    GAP_SECONDS,
    advisory_file,
    events_of,
    raw_message,
    write_clip_file,
)

from atlas_ra.inputs import (
    RaInputError,
    check_event_keys,
    clip_event_keys,
    fetch_clip_file,
    load_events,
)
from atlas_storage.local import LocalStore

CRJ_KEY = "2026-11-29:a71aa5:00:00:10.0"
ERJ_KEY = "2026-11-29:a8c6e8:00:00:11.0"
LATER_CRJ_KEY = "2026-11-29:a71aa5:00:01:00.0"
MESSAGES = [
    raw_message("a71aa5", 10, threat="a8c6e8"),
    raw_message("a8c6e8", 11, threat="a71aa5"),
    raw_message("a71aa5", 60, threat="a8c6e8"),
]


@pytest.fixture
def store(tmp_path: Path) -> LocalStore:
    return LocalStore(tmp_path / "private")


@pytest.fixture
def connection() -> duckdb.DuckDBPyConnection:
    return duckdb.connect()


def test_kept_messages_are_grouped_into_events(store: LocalStore) -> None:
    store.put("raw/acas/2026-11-29/acas.json.gz", advisory_file(MESSAGES))
    events = load_events(store, DATE, GAP_SECONDS)
    assert [event.key for event in events] == [CRJ_KEY, ERJ_KEY]


def test_events_split_by_the_gap_given(store: LocalStore) -> None:
    store.put("raw/acas/2026-11-29/acas.json.gz", advisory_file(MESSAGES))
    events = load_events(store, DATE, 30)
    assert [event.key for event in events] == [CRJ_KEY, ERJ_KEY, LATER_CRJ_KEY]


def test_missing_advisory_file_names_its_key(store: LocalStore) -> None:
    with pytest.raises(RaInputError, match=r"no raw/acas/2026-11-29/acas\.json\.gz"):
        load_events(store, DATE, GAP_SECONDS)


def test_clip_file_is_copied_to_scratch(store: LocalStore, tmp_path: Path) -> None:
    store.put("clips/2026-11-29.parquet", b"parquet bytes")
    path = fetch_clip_file(store, DATE, tmp_path)
    assert path.read_bytes() == b"parquet bytes"


def test_missing_clip_file_names_its_key(store: LocalStore, tmp_path: Path) -> None:
    with pytest.raises(RaInputError, match=r"no clips/2026-11-29\.parquet"):
        fetch_clip_file(store, DATE, tmp_path)


def test_clip_event_keys_lists_each_key_once(
    tmp_path: Path, connection: duckdb.DuckDBPyConnection
) -> None:
    path = tmp_path / "clips.parquet"
    write_clip_file(
        path,
        [
            {"address": "a71aa5", "event_keys": [CRJ_KEY]},
            {"address": "a8c6e8", "event_keys": [CRJ_KEY, ERJ_KEY]},
        ],
    )
    assert clip_event_keys(connection, path) == {CRJ_KEY, ERJ_KEY}


def test_clip_file_without_points_serves_no_events(
    tmp_path: Path, connection: duckdb.DuckDBPyConnection
) -> None:
    path = tmp_path / "clips.parquet"
    write_clip_file(path, [])
    assert clip_event_keys(connection, path) == set()


def test_events_without_points_pass_the_key_check() -> None:
    check_event_keys(events_of(MESSAGES), {CRJ_KEY})


def test_clip_key_of_an_event_not_grouped_fails() -> None:
    with pytest.raises(
        RaInputError, match=r"serves 1 events .* such as 2026-11-29:a71aa5:00:01:00\.0"
    ):
        check_event_keys(events_of(MESSAGES), {CRJ_KEY, LATER_CRJ_KEY})
