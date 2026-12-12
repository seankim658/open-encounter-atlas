from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import duckdb
import pytest
from ra_event_kit import DATE, MIDNIGHT, PROVENANCE, events_of, raw_message

from atlas_parquet.writer import connect
from atlas_ra.message_file import write_message_file
from atlas_schemas.ra_messages import RA_MESSAGE_COLUMNS, ra_messages_key


def utc(seconds: float) -> dt.datetime:
    return dt.datetime.fromtimestamp(MIDNIGHT + seconds, dt.UTC)


@pytest.fixture
def connection(tmp_path: Path) -> duckdb.DuckDBPyConnection:
    return connect(400, tmp_path / "spill")


def written(
    connection: duckdb.DuckDBPyConnection, messages: list[dict[str, Any]], tmp_path: Path
) -> list[dict[str, Any]]:
    path = tmp_path / "ra_messages.parquet"
    write_message_file(connection, events_of(messages), PROVENANCE, path)
    relation = duckdb.read_parquet(str(path))
    return [dict(zip(relation.columns, row, strict=True)) for row in relation.fetchall()]


def test_file_has_the_shared_columns_and_types(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = tmp_path / "ra_messages.parquet"
    write_message_file(connection, events_of([raw_message("a71aa5", 10)]), PROVENANCE, path)
    relation = duckdb.read_parquet(str(path))
    expected = [
        kind.replace("TIMESTAMPTZ", "TIMESTAMP WITH TIME ZONE") for _, kind in RA_MESSAGE_COLUMNS
    ]
    assert relation.columns == [name for name, _ in RA_MESSAGE_COLUMNS]
    assert [str(kind) for kind in relation.types] == expected


def test_row_records_the_message_as_its_aircraft_reported_it(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    message = raw_message("a71aa5", 7114.2, advisory="Climb", threat="a8c6e8")
    message["acas_ra"]["advisory_complement"] = "Do not pass below"
    [row] = written(connection, [message], tmp_path)
    assert row == {
        "date": DATE,
        "event_key": "2026-11-29:a71aa5:01:58:34.2",
        "address": "a71aa5",
        "time_utc": utc(7114.2),
        "advisory": "Climb",
        "advisory_complement": "Do not pass below",
        "threat_identity_type": "01",
        "threat_address": "a8c6e8",
        "lat": 35.52,
        "lon": -80.99,
        "altitude_ft": 6600,
        "on_ground": False,
        "source_repository": "adsblol/globe_history_2026",
        "source_release": "v2026.11.29-planes-readsb-prod-0",
        "config_sha256": "c" * 64,
        "pipeline_version": "0.1.0+abc1234",
    }


def test_message_naming_no_threat_or_complement_leaves_them_empty(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    [row] = written(connection, [raw_message("a0b1c2", 10, position=None)], tmp_path)
    assert row["threat_identity_type"] == "00"
    empty = ("advisory_complement", "threat_address", "lat", "lon")
    assert {name: row[name] for name in empty} == dict.fromkeys(empty)


def test_message_on_the_ground_has_no_altitude(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    messages = [raw_message("a0b1c2", 10), raw_message("a0b1c2", 20, altitude="ground")]
    rows = written(connection, messages, tmp_path)
    assert [(row["altitude_ft"], row["on_ground"]) for row in rows] == [(6600, False), (None, True)]


def test_each_event_keeps_its_messages_together_in_time_order(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    messages = [
        raw_message("a8c6e8", 10),
        raw_message("a71aa5", 20),
        raw_message("a8c6e8", 30, advisory="Descend"),
        raw_message("a71aa5", 40, advisory="Clear of Conflict"),
    ]
    rows = written(connection, messages, tmp_path)
    assert [(row["address"], row["advisory"]) for row in rows] == [
        ("a8c6e8", "Climb"),
        ("a8c6e8", "Descend"),
        ("a71aa5", "Climb"),
        ("a71aa5", "Clear of Conflict"),
    ]


def test_date_without_events_writes_a_file_with_no_rows(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    assert written(connection, [], tmp_path) == []


def test_message_file_key_names_the_date() -> None:
    assert ra_messages_key(DATE) == "ra_messages/2026-11-29.parquet"
