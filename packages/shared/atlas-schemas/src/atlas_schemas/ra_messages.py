"""The columns of a date's advisory message file, one row per message of each kept event.

The advisory stage writes the file and publishing reads it, so both take its
columns from here. Each message names the event it belongs to, so a reader
joins it to the event file by event key. Position and altitude are the
aircraft's own, as the message reported them.
"""

from __future__ import annotations

import datetime as dt

RA_MESSAGE_COLUMNS: tuple[tuple[str, str], ...] = (
    ("date", "DATE"),
    ("event_key", "VARCHAR"),
    ("address", "VARCHAR"),
    ("time_utc", "TIMESTAMPTZ"),
    ("advisory", "VARCHAR"),
    ("advisory_complement", "VARCHAR"),
    ("threat_identity_type", "VARCHAR"),
    ("threat_address", "VARCHAR"),
    ("lat", "DOUBLE"),
    ("lon", "DOUBLE"),
    ("altitude_ft", "INTEGER"),
    ("on_ground", "BOOLEAN"),
    ("source_repository", "VARCHAR"),
    ("source_release", "VARCHAR"),
    ("config_sha256", "VARCHAR"),
    ("pipeline_version", "VARCHAR"),
)
"""Each column's name and DuckDB type."""


def ra_messages_key(date: dt.date) -> str:
    return f"ra_messages/{date.isoformat()}.parquet"
