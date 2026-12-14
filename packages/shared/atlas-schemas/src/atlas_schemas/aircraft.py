"""The columns of a date's aircraft file, the record of each aircraft its clips hold.

Extraction writes the file and publishing reads it, so both take its
columns from here. Each row is one aircraft, with what adsb.lol's aircraft
database says of it on that date.
"""

from __future__ import annotations

import datetime as dt

AIRCRAFT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("date", "DATE"),
    ("address", "VARCHAR"),
    ("registration", "VARCHAR"),
    ("aircraft_type", "VARCHAR"),
    ("type_description", "VARCHAR"),
    ("owner_operator", "VARCHAR"),
    ("year_built", "INTEGER"),
    ("database_flags", "VARCHAR[]"),
    ("source_repository", "VARCHAR"),
    ("source_release", "VARCHAR"),
    ("config_sha256", "VARCHAR"),
    ("pipeline_version", "VARCHAR"),
)
"""Each column's name and DuckDB type."""


def aircraft_key(date: dt.date) -> str:
    return f"aircraft/{date.isoformat()}.parquet"
