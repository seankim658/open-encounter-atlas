"""The columns of a date's advisory event file, one row per kept advisory event.

The advisory stage writes the file and publishing reads it, so both take its
columns from here. Times are UTC timestamps, distances are in nautical
miles across and feet up, and vertical rates are in feet per minute. The
later vertical rate is taken the detection config's rate offset after the
first message, so its name carries no number of seconds.
"""

from __future__ import annotations

import datetime as dt

RA_EVENT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("date", "DATE"),
    ("event_key", "VARCHAR"),
    ("encounter_key", "VARCHAR"),
    ("address", "VARCHAR"),
    ("callsign", "VARCHAR"),
    ("aircraft_type", "VARCHAR"),
    ("start_utc", "TIMESTAMPTZ"),
    ("end_utc", "TIMESTAMPTZ"),
    ("advisories", "VARCHAR[]"),
    ("threat_addresses", "VARCHAR[]"),
    ("threat_method", "VARCHAR"),
    ("lat", "DOUBLE"),
    ("lon", "DOUBLE"),
    ("altitude_ft", "INTEGER"),
    ("cpa_threat_address", "VARCHAR"),
    ("cpa_utc", "TIMESTAMPTZ"),
    ("cpa_horizontal_nm", "DOUBLE"),
    ("cpa_vertical_ft", "INTEGER"),
    ("cpa_slant_ft", "INTEGER"),
    ("cpa_method", "VARCHAR"),
    ("cpa_max_gap_s", "INTEGER"),
    ("cpa_at_data_edge", "BOOLEAN"),
    ("vertical_rate_start_fpm", "INTEGER"),
    ("vertical_rate_later_fpm", "INTEGER"),
    ("source_repository", "VARCHAR"),
    ("source_release", "VARCHAR"),
    ("config_sha256", "VARCHAR"),
    ("pipeline_version", "VARCHAR"),
)
"""Each column's name and DuckDB type."""


def ra_events_key(date: dt.date) -> str:
    return f"ra_events/{date.isoformat()}.parquet"
