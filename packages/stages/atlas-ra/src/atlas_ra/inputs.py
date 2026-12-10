"""Read what extraction kept for a date, its advisory messages and its clip file.

The advisory stage groups the messages into events again, with the same
rule extraction used. The clip file names the events each point serves, so
every event it names must be one of the regrouped events, or the two
stages grouped differently.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable
from pathlib import Path

import duckdb

from atlas_advisory.events import AdvisoryEvent, group_events
from atlas_advisory.messages import parse_advisory_file
from atlas_schemas.clips import clips_key
from atlas_schemas.raw_advisories import ADVISORY_FILE_NAME, raw_advisory_key
from atlas_storage.store import ObjectNotFoundError, ObjectStore


class RaInputError(Exception):
    """What extraction kept for a date is missing or disagrees with itself."""


def load_events(store: ObjectStore, date: dt.date, gap_seconds: float) -> list[AdvisoryEvent]:
    """Group DATE's kept advisory messages into events, split by GAP_SECONDS."""
    key = raw_advisory_key(date, ADVISORY_FILE_NAME)
    raw = get_kept(store, key)
    return group_events(parse_advisory_file(raw, key), date, gap_seconds)


def fetch_clip_file(store: ObjectStore, date: dt.date, scratch: Path) -> Path:
    """Copy DATE's clip file into SCRATCH and return its path there."""
    path = scratch / "clips.parquet"
    path.write_bytes(get_kept(store, clips_key(date)))
    return path


def get_kept(store: ObjectStore, key: str) -> bytes:
    try:
        return store.get(key)
    except ObjectNotFoundError as error:
        raise RaInputError(f"extraction has stored no {key}") from error


def clip_event_keys(connection: duckdb.DuckDBPyConnection, clip_file: Path) -> set[str]:
    """Return the key of every event the points of CLIP_FILE serve."""
    rows = connection.execute(
        "SELECT DISTINCT unnest(event_keys) FROM read_parquet(?)", [str(clip_file)]
    ).fetchall()
    return {str(row[0]) for row in rows}


def check_event_keys(events: Iterable[AdvisoryEvent], clip_keys: set[str]) -> None:
    """Fail when the clip file serves an event that is not among EVENTS.

    An event with no points is allowed, since its aircraft may have no track.
    """
    unknown = sorted(clip_keys - {event.key for event in events})
    if unknown:
        raise RaInputError(
            f"the clip file serves {len(unknown)} events the advisory messages do not group "
            f"into, such as {unknown[0]}, so extraction grouped them with another event gap"
        )
