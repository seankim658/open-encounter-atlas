"""The columns of a date's clip file, the track points kept around its advisory events.

Extraction writes the file and the advisory stage reads it, so both take its
columns from here. Each row is one track point of one aircraft, listing the
keys of every event it serves. The values after the position source are those
the point's trace row reports in its object of extra detail, null on a row
that reports none.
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
    ("squawk", "VARCHAR"),
    ("emergency", "VARCHAR"),
    ("category", "VARCHAR"),
    ("selected_altitude_ft", "INTEGER"),
    ("selected_heading_deg", "DOUBLE"),
    ("altimeter_setting_hpa", "DOUBLE"),
    ("autopilot_modes", "VARCHAR[]"),
    ("position_accuracy_nac_p", "INTEGER"),
    ("source_repository", "VARCHAR"),
    ("source_release", "VARCHAR"),
    ("config_sha256", "VARCHAR"),
    ("pipeline_version", "VARCHAR"),
)
"""Each column's name and DuckDB type. TIME is UNIX seconds."""


def clips_key(date: dt.date) -> str:
    return f"clips/{date.isoformat()}.parquet"
