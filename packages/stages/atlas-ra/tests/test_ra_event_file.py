from __future__ import annotations

import datetime as dt
from dataclasses import replace
from pathlib import Path
from typing import Any

import duckdb
import pytest
from ra_event_kit import DATE, MIDNIGHT, PROVENANCE, events_of, raw_message

from atlas_parquet.writer import connect
from atlas_ra.approach import ClosestApproach
from atlas_ra.event_file import write_event_file
from atlas_ra.results import EventResult
from atlas_ra.vertical_rates import VerticalRates
from atlas_schemas.ra_events import RA_EVENT_COLUMNS, ra_events_key

ENCOUNTER = "2026-11-29:a71aa5:a8c6e8:01:58:34.2"
APPROACH = ClosestApproach(
    threat="a8c6e8",
    time=MIDNIGHT + 7143.58,
    horizontal_nm=0.517,
    vertical_ft=212.6,
    slant_ft=3147.4,
    max_gap_s=0.71,
)
DESCENDING = VerticalRates(start_fpm=-880, later_fpm=-1136)


def utc(seconds: float) -> dt.datetime:
    return dt.datetime.fromtimestamp(MIDNIGHT + seconds, dt.UTC)


@pytest.fixture
def connection(tmp_path: Path) -> duckdb.DuckDBPyConnection:
    return connect(400, tmp_path / "spill")


def written(
    connection: duckdb.DuckDBPyConnection, results: list[EventResult], tmp_path: Path
) -> list[dict[str, Any]]:
    path = tmp_path / "ra_events.parquet"
    write_event_file(connection, results, PROVENANCE, path)
    relation = duckdb.read_parquet(str(path))
    return [dict(zip(relation.columns, row, strict=True)) for row in relation.fetchall()]


def crj_event() -> EventResult:
    messages = [
        raw_message(
            "a71aa5", 7114.2, advisory="Climb", threat="a8c6e8", flight="EDV5236 ", t="CRJ9"
        ),
        raw_message("a71aa5", 7120.0, advisory="Climb", threat="a8c6e8"),
        raw_message("a71aa5", 7171.0, advisory="Clear of Conflict"),
    ]
    (event,) = events_of(messages)
    return EventResult(event, ENCOUNTER, APPROACH, DESCENDING)


def test_file_has_the_shared_columns_and_types(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = tmp_path / "ra_events.parquet"
    write_event_file(connection, [crj_event()], PROVENANCE, path)
    relation = duckdb.read_parquet(str(path))
    types = [str(kind) for kind in relation.types]
    expected = [
        kind.replace("TIMESTAMPTZ", "TIMESTAMP WITH TIME ZONE") for _, kind in RA_EVENT_COLUMNS
    ]
    assert relation.columns == [name for name, _ in RA_EVENT_COLUMNS]
    assert types == expected


def test_row_records_the_event_its_closest_approach_and_rates(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    [row] = written(connection, [crj_event()], tmp_path)
    assert row == {
        "date": DATE,
        "event_key": "2026-11-29:a71aa5:01:58:34.2",
        "encounter_key": ENCOUNTER,
        "address": "a71aa5",
        "callsign": "EDV5236",
        "aircraft_type": "CRJ9",
        "start_utc": utc(7114.2),
        "end_utc": utc(7171.0),
        "advisories": ["Climb", "Clear of Conflict"],
        "threat_addresses": ["a8c6e8"],
        "threat_method": "reported",
        "lat": 35.52,
        "lon": -80.99,
        "altitude_ft": 6600,
        "cpa_threat_address": "a8c6e8",
        "cpa_utc": utc(7143.58),
        "cpa_horizontal_nm": 0.517,
        "cpa_vertical_ft": 213,
        "cpa_slant_ft": 3147,
        "cpa_method": "interpolated",
        "cpa_max_gap_s": 1,
        "cpa_at_data_edge": False,
        "vertical_rate_start_fpm": -880,
        "vertical_rate_later_fpm": -1136,
        "source_repository": "adsblol/globe_history_2026",
        "source_release": "v2026.11.29-planes-readsb-prod-0",
        "config_sha256": "c" * 64,
        "pipeline_version": "0.1.0+abc1234",
    }


def test_event_with_no_reported_threat_leaves_threat_and_approach_empty(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    (event,) = events_of([raw_message("a0b1c2", 10)])
    [row] = written(
        connection, [EventResult(event, None, None, VerticalRates(None, None))], tmp_path
    )
    assert row["threat_addresses"] == []
    empty = (
        "encounter_key", "callsign", "aircraft_type", "threat_method", "cpa_threat_address",
        "cpa_utc", "cpa_horizontal_nm", "cpa_vertical_ft", "cpa_slant_ft", "cpa_method",
        "cpa_max_gap_s", "cpa_at_data_edge", "vertical_rate_start_fpm", "vertical_rate_later_fpm",
    )  # fmt: skip
    assert {name: row[name] for name in empty} == dict.fromkeys(empty)


def test_longest_gap_is_rounded_up_so_it_never_reads_inside_a_limit(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    result = crj_event()
    gaps = [replace_gap(result, gap) for gap in (30.0, 29.01)]
    rows = written(connection, [gaps[0]], tmp_path) + written(connection, [gaps[1]], tmp_path)
    assert [row["cpa_max_gap_s"] for row in rows] == [30, 30]


def replace_gap(result: EventResult, gap: float) -> EventResult:
    return replace(result, approach=replace(APPROACH, max_gap_s=gap))


def test_rows_keep_the_order_given(connection: duckdb.DuckDBPyConnection, tmp_path: Path) -> None:
    events = events_of([raw_message("a8c6e8", 10), raw_message("a71aa5", 20)])
    results = [EventResult(event, None, None, VerticalRates(None, None)) for event in events]
    assert [row["address"] for row in written(connection, results, tmp_path)] == [
        "a8c6e8",
        "a71aa5",
    ]


def test_date_without_events_writes_a_file_with_no_rows(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    assert written(connection, [], tmp_path) == []


def test_event_file_key_names_the_date() -> None:
    assert ra_events_key(DATE) == "ra_events/2026-11-29.parquet"
