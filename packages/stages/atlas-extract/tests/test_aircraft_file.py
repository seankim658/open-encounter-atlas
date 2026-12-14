from __future__ import annotations

import dataclasses
import datetime as dt
from pathlib import Path
from typing import Any

import duckdb
import pytest

from atlas_extract.aircraft_file import write_aircraft_file
from atlas_extract.traces import AircraftRecord
from atlas_parquet.writer import connect
from atlas_schemas.aircraft import AIRCRAFT_COLUMNS, aircraft_key
from atlas_schemas.provenance import Provenance

DATE = dt.date(2026, 11, 29)
PROVENANCE = Provenance(
    date=DATE,
    repository="adsblol/globe_history_2026",
    release_tag="v2026.11.29-planes-readsb-prod-0",
    config_sha256="c" * 64,
    pipeline_version="0.1.0+abc1234",
)
CRJ = AircraftRecord(
    address="a71aa5",
    registration="N557NN",
    aircraft_type="CRJ9",
    type_description="BOMBARDIER Regional Jet CRJ-900",
    owner_operator="AMERICAN AIRLINES INC",
    year_built=2014,
    database_flags=(),
)
UNKNOWN = AircraftRecord("ad0001", None, None, None, None, None, None)


@pytest.fixture
def connection(tmp_path: Path) -> duckdb.DuckDBPyConnection:
    return connect(400, tmp_path / "spill")


def written(
    connection: duckdb.DuckDBPyConnection, records: list[AircraftRecord], tmp_path: Path
) -> Path:
    path = tmp_path / "aircraft.parquet"
    write_aircraft_file(connection, records, PROVENANCE, path)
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
    assert columns(written(connection, [CRJ], tmp_path)) == list(AIRCRAFT_COLUMNS)


def test_row_keeps_each_value_and_names_its_source(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    flagged = dataclasses.replace(CRJ, database_flags=("pia", "ladd"))
    [row] = rows(written(connection, [flagged], tmp_path))
    assert row == {
        "date": DATE,
        "address": "a71aa5",
        "registration": "N557NN",
        "aircraft_type": "CRJ9",
        "type_description": "BOMBARDIER Regional Jet CRJ-900",
        "owner_operator": "AMERICAN AIRLINES INC",
        "year_built": 2014,
        "database_flags": ["pia", "ladd"],
        "source_repository": "adsblol/globe_history_2026",
        "source_release": "v2026.11.29-planes-readsb-prod-0",
        "config_sha256": "c" * 64,
        "pipeline_version": "0.1.0+abc1234",
    }


def test_no_flags_stay_an_empty_list_apart_from_none_given(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    found = rows(written(connection, [CRJ, UNKNOWN], tmp_path))
    assert [row["database_flags"] for row in found] == [[], None]


def test_values_the_database_does_not_give_are_null(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    [row] = rows(written(connection, [UNKNOWN], tmp_path))
    unknown = ("registration", "aircraft_type", "type_description", "owner_operator", "year_built")
    assert all(row[name] is None for name in unknown)


def test_rows_are_ordered_by_address(connection: duckdb.DuckDBPyConnection, tmp_path: Path) -> None:
    found = rows(written(connection, [UNKNOWN, CRJ], tmp_path))
    assert [row["address"] for row in found] == ["a71aa5", "ad0001"]


def test_date_without_aircraft_writes_a_file_with_no_rows(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = written(connection, [], tmp_path)
    assert rows(path) == []
    assert columns(path) == list(AIRCRAFT_COLUMNS)


def test_aircraft_file_key_names_the_date() -> None:
    assert aircraft_key(DATE) == "aircraft/2026-11-29.parquet"
