"""Write a date's clipped track points to a Parquet file with DuckDB.

Rows are sorted by aircraft and time, which keeps the file small and lets a
reader take one aircraft's points in order. Every row also names the
release, config and code it came from.

The points pass to DuckDB through a JSON-lines scratch file. Handing DuckDB
the same points as Python lists took about four times the memory, and the
stage shares a small host. One thread and row groups of ROW_GROUP_ROWS rows
keep DuckDB's own buffers small for the same reason.
"""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import duckdb

from atlas_extract.clips import ClipPoint
from atlas_schemas.clips import CLIP_COLUMNS

ROW_GROUP_ROWS = 20_000


@dataclass(frozen=True)
class Provenance:
    """What every row of a date's outputs was built from."""

    date: dt.date
    repository: str
    release_tag: str
    config_sha256: str
    pipeline_version: str


def connect(memory_limit_mb: int, spill_dir: Path) -> duckdb.DuckDBPyConnection:
    """Open an in-memory DuckDB on one thread that spills to SPILL_DIR past MEMORY_LIMIT_MB."""
    return duckdb.connect(
        ":memory:",
        config={
            "memory_limit": f"{memory_limit_mb}MB",
            "temp_directory": str(spill_dir),
            "threads": 1,
        },
    )


def write_clip_file(
    connection: duckdb.DuckDBPyConnection,
    points: Sequence[ClipPoint],
    provenance: Provenance,
    path: Path,
) -> None:
    """Write POINTS to PATH as zstd-compressed Parquet, a file with no rows when POINTS is empty."""
    staged = path.with_name(path.name + ".jsonl")
    try:
        write_json_lines(points, provenance, staged)
        relation = connection.read_json(
            str(staged), columns=dict(CLIP_COLUMNS), format="newline_delimited"
        )
        relation.write_parquet(str(path), compression="zstd", row_group_size=ROW_GROUP_ROWS)
    finally:
        staged.unlink(missing_ok=True)


def write_json_lines(points: Sequence[ClipPoint], provenance: Provenance, path: Path) -> None:
    ordered = sorted(points, key=lambda clip: (clip.point.address, clip.point.time))
    with path.open("w", encoding="utf-8") as staged:
        for clip in ordered:
            staged.write(json.dumps(clip_row(clip, provenance)) + "\n")


def clip_row(clip: ClipPoint, provenance: Provenance) -> dict[str, object]:
    point = clip.point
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
        "source_repository": provenance.repository,
        "source_release": provenance.release_tag,
        "config_sha256": provenance.config_sha256,
        "pipeline_version": provenance.pipeline_version,
    }
