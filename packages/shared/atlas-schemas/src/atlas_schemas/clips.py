"""The columns of a date's clip file, the track points kept around its advisory events.

Extraction writes the file and the advisory stage reads it, so both take its
columns from here. Each row is one track point of one aircraft, listing the
keys of every event it serves.
"""

from __future__ import annotations

import datetime as dt

CLIP_COLUMNS: tuple[tuple[str, str], ...] = (
    ("date", "DATE"),
    ("address", "VARCHAR"),
    ("event_keys", "VARCHAR[]"),
    ("time", "DOUBLE"),
    ("lat", "DOUBLE"),
    ("lon", "DOUBLE"),
    ("baro_altitude_ft", "INTEGER"),
    ("on_ground", "BOOLEAN"),
    ("geom_altitude_ft", "INTEGER"),
    ("ground_speed_kt", "DOUBLE"),
    ("track_deg", "DOUBLE"),
    ("baro_rate_fpm", "INTEGER"),
    ("position_source", "VARCHAR"),
    ("source_repository", "VARCHAR"),
    ("source_release", "VARCHAR"),
    ("config_sha256", "VARCHAR"),
    ("pipeline_version", "VARCHAR"),
)
"""Each column's name and DuckDB type. TIME is UNIX seconds."""


def clips_key(date: dt.date) -> str:
    return f"clips/{date.isoformat()}.parquet"
