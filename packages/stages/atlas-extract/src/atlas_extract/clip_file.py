"""Write a date's clipped track points to a Parquet file.

Rows are sorted by aircraft and time, which keeps the file small and lets a
reader take one aircraft's points in order. Every row also names the
release, config and code it came from.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import duckdb

from atlas_extract.clips import ClipPoint
from atlas_parquet.writer import write_rows
from atlas_schemas.clips import CLIP_COLUMNS
from atlas_schemas.provenance import Provenance


def write_clip_file(
    connection: duckdb.DuckDBPyConnection,
    points: Sequence[ClipPoint],
    provenance: Provenance,
    path: Path,
) -> None:
    """Write POINTS to PATH, a file with no rows when POINTS is empty."""
    ordered = sorted(points, key=lambda clip: (clip.point.address, clip.point.time))
    rows = (clip_row(clip, provenance) for clip in ordered)
    write_rows(connection, rows, CLIP_COLUMNS, path)


def clip_row(clip: ClipPoint, provenance: Provenance) -> dict[str, object]:
    point = clip.point
    reported = point.reported
    modes = reported.autopilot_modes
    return {
        "date": provenance.date.isoformat(),
        "address": point.address,
        "event_keys": list(clip.event_keys),
        "time": point.time,
        "lat": point.lat,
        "lon": point.lon,
        "baro_altitude_ft": point.baro_altitude_ft,
        "on_ground": point.on_ground,
        "geom_altitude_ft": point.geom_altitude_ft,
        "ground_speed_kt": point.ground_speed_kt,
        "track_deg": point.track_deg,
        "baro_rate_fpm": point.baro_rate,
        "position_source": point.source,
        "squawk": reported.squawk,
        "emergency": reported.emergency,
        "category": reported.category,
        "selected_altitude_ft": reported.selected_altitude_ft,
        "selected_heading_deg": reported.selected_heading_deg,
        "altimeter_setting_hpa": reported.altimeter_setting_hpa,
        "autopilot_modes": None if modes is None else list(modes),
        "position_accuracy_nac_p": reported.nac_p,
        **provenance.columns(),
    }
