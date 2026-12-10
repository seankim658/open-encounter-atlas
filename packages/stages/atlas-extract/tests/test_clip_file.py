from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import duckdb
import pytest

from atlas_extract.clip_file import Provenance, connect, write_clip_file
from atlas_extract.clips import ClipPoint
from atlas_extract.traces import TrackPoint
from atlas_schemas.clips import CLIP_COLUMNS, clips_key

DATE = dt.date(2026, 11, 29)
PROVENANCE = Provenance(
    date=DATE,
    repository="adsblol/globe_history_2026",
    release_tag="v2026.11.29-planes-readsb-prod-0",
    config_sha256="c" * 64,
    pipeline_version="0.1.0+abc1234",
)
CRJ = "2026-11-29:a71aa5:01:58:34.2"
ERJ = "2026-11-29:a8c6e8:01:58:34.5"


def clip(address: str, time: float, keys: tuple[str, ...] = (CRJ,), **changes: Any) -> ClipPoint:
    fields: dict[str, Any] = {
        "address": address,
        "time": time,
        "lat": 35.5,
        "lon": -80.9,
        "baro_altitude_ft": 6600,
        "on_ground": False,
        "geom_altitude_ft": 6800,
        "ground_speed_kt": 250.5,
        "track_deg": 39.0,
        "baro_rate": -900,
        "source": "adsb_icao",
    }
    return ClipPoint(TrackPoint(**(fields | changes)), keys)


@pytest.fixture
def connection(tmp_path: Path) -> duckdb.DuckDBPyConnection:
    return connect(400, tmp_path / "spill")


def written(connection: duckdb.DuckDBPyConnection, points: list[ClipPoint], tmp_path: Path) -> Path:
    path = tmp_path / "clips.parquet"
    write_clip_file(connection, points, PROVENANCE, path)
    return path


def rows(path: Path) -> list[dict[str, Any]]:
    result = duckdb.read_parquet(str(path))
    return [dict(zip(result.columns, row, strict=True)) for row in result.fetchall()]


def columns(path: Path) -> list[tuple[str, str]]:
    result = duckdb.read_parquet(str(path))
    return [(name, str(kind)) for name, kind in zip(result.columns, result.types, strict=True)]


def test_file_has_the_shared_columns_and_types(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = written(connection, [clip("a71aa5", 1.0)], tmp_path)
    assert columns(path) == list(CLIP_COLUMNS)


def test_rows_keep_each_value_and_name_their_source(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    [row] = rows(written(connection, [clip("a71aa5", 1795917514.27, (CRJ, ERJ))], tmp_path))
    assert row == {
        "date": DATE,
        "address": "a71aa5",
        "event_keys": [CRJ, ERJ],
        "time": 1795917514.27,
        "lat": 35.5,
        "lon": -80.9,
        "baro_altitude_ft": 6600,
        "on_ground": False,
        "geom_altitude_ft": 6800,
        "ground_speed_kt": 250.5,
        "track_deg": 39.0,
        "baro_rate_fpm": -900,
        "position_source": "adsb_icao",
        "source_repository": "adsblol/globe_history_2026",
        "source_release": "v2026.11.29-planes-readsb-prod-0",
        "config_sha256": "c" * 64,
        "pipeline_version": "0.1.0+abc1234",
    }


def test_missing_values_are_written_as_null(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    ground = clip(
        "a71aa5", 1.0, baro_altitude_ft=None, on_ground=True, geom_altitude_ft=None,
        ground_speed_kt=None, track_deg=None, baro_rate=None, source=None,
    )  # fmt: skip
    [row] = rows(written(connection, [ground], tmp_path))
    assert row["on_ground"] is True
    nullable = ("baro_altitude_ft", "geom_altitude_ft", "ground_speed_kt", "track_deg")
    assert all(row[name] is None for name in (*nullable, "baro_rate_fpm", "position_source"))


def test_rows_are_ordered_by_aircraft_then_time(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    points = [clip("a8c6e8", 2.0), clip("a71aa5", 3.0), clip("a8c6e8", 1.0), clip("a71aa5", 1.0)]
    order = [(row["address"], row["time"]) for row in rows(written(connection, points, tmp_path))]
    assert order == [("a71aa5", 1.0), ("a71aa5", 3.0), ("a8c6e8", 1.0), ("a8c6e8", 2.0)]


def test_date_without_points_writes_a_file_with_no_rows(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = written(connection, [], tmp_path)
    assert rows(path) == []
    assert columns(path) == list(CLIP_COLUMNS)


def test_writing_twice_replaces_the_file(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    written(connection, [clip("a71aa5", 1.0), clip("a71aa5", 2.0)], tmp_path)
    assert len(rows(written(connection, [clip("a71aa5", 1.0)], tmp_path))) == 1


def test_path_with_a_quote_is_written(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = tmp_path / "it's" / "clips.parquet"
    path.parent.mkdir()
    write_clip_file(connection, [clip("a71aa5", 1.0)], PROVENANCE, path)
    assert path.exists()


def test_connection_caps_memory_and_spills_to_the_scratch_folder(tmp_path: Path) -> None:
    settings = connect(400, tmp_path / "spill").execute(
        "SELECT current_setting('memory_limit'), current_setting('temp_directory'), "
        "current_setting('threads')"
    )
    assert settings.fetchall() == [("381.4 MiB", str(tmp_path / "spill"), 1)]


def test_staging_file_is_removed(connection: duckdb.DuckDBPyConnection, tmp_path: Path) -> None:
    written(connection, [clip("a71aa5", 1.0)], tmp_path)
    assert sorted(path.name for path in tmp_path.iterdir()) == ["clips.parquet"]


def test_large_clip_file_is_split_into_row_groups(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    points = [clip("a71aa5", float(second)) for second in range(45_000)]
    path = written(connection, points, tmp_path)
    groups = duckdb.execute(
        "SELECT DISTINCT row_group_id FROM parquet_metadata(?)", [str(path)]
    ).fetchall()
    assert len(groups) == 3
    assert duckdb.read_parquet(str(path)).aggregate("count(*)").fetchall() == [(45_000,)]


def test_clip_file_key_names_the_date() -> None:
    assert clips_key(DATE) == "clips/2026-11-29.parquet"
