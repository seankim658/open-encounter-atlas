from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from atlas_extract.traces import (
    NOT_REPORTED,
    AircraftRecord,
    ReportedState,
    TraceFormatError,
    Track,
    parse_trace_file,
)

FIXTURES = Path(__file__).parent / "fixtures"
SOURCE = "traces/a5/trace_full_a71aa5.json"
START = 1795910400.0
DETAIL = {
    "type": "adsb_icao",
    "squawk": "2155",
    "emergency": "none",
    "category": "A3",
    "nav_altitude_mcp": 7008,
    "nav_heading": 118.12,
    "nav_qnh": 1015.2,
    "nav_modes": ["autopilot", "lnav"],
    "nac_p": 10,
    "sil": 3,
}


def row(offset: Any, **changes: Any) -> list[Any]:
    """Return a 14-value row, with any named value replaced."""
    names = [
        "offset", "lat", "lon", "alt", "gs", "track", "flags", "rate",
        "detail", "source", "geom_alt", "geom_rate", "ias", "roll",
    ]  # fmt: skip
    values = [
        offset,
        35.5,
        -80.9,
        6600,
        250.0,
        39.0,
        0,
        -900,
        None,
        "adsb_icao",
        6800,
        -896,
        230,
        0.5,
    ]
    for name, value in changes.items():
        values[names.index(name)] = value
    return values


def trace(*rows: list[Any], **document: Any) -> bytes:
    body = {"icao": "a71aa5", "t": "CRJ9", "timestamp": START, "trace": list(rows)} | document
    return gzip.compress(json.dumps(body).encode())


def read(raw: bytes) -> Track:
    return parse_trace_file(raw, SOURCE)


def refused(raw: bytes) -> str:
    with pytest.raises(TraceFormatError) as raised:
        read(raw).point(0)
    return str(raised.value)


def test_real_trace_reads_every_row_in_time_order() -> None:
    track = parse_trace_file((FIXTURES / "trace_full_a71aa5.json").read_bytes(), SOURCE)
    assert track.address == "a71aa5"
    assert len(track.times) == 2758
    assert track.times == sorted(track.times)
    first = track.point(0)
    assert (first.time, first.lat, first.lon) == (START + 2095.88, 37.247947, -93.39597)
    assert first.on_ground
    assert first.baro_altitude_ft is None
    assert first.source == "adsb_icao"


def test_real_trace_row_with_detail_keeps_its_reported_state() -> None:
    track = parse_trace_file((FIXTURES / "trace_full_a71aa5.json").read_bytes(), SOURCE)
    assert track.point(412).reported == ReportedState(
        squawk="2155",
        emergency="none",
        category="A3",
        selected_altitude_ft=7008,
        selected_heading_deg=118.12,
        altimeter_setting_hpa=1015.2,
        autopilot_modes=None,
        nac_p=10,
    )


def test_real_trace_keeps_its_aircraft_record() -> None:
    track = parse_trace_file((FIXTURES / "trace_full_a71aa5.json").read_bytes(), SOURCE)
    assert track.record() == AircraftRecord(
        address="a71aa5",
        registration="N557NN",
        aircraft_type="CRJ9",
        type_description="BOMBARDIER Regional Jet CRJ-900",
        owner_operator="AMERICAN AIRLINES INC",
        year_built=2014,
        database_flags=(),
    )


def test_record_leaves_out_what_the_database_does_not_give() -> None:
    record = read(trace(row(1), t=None)).record()
    assert record == AircraftRecord("a71aa5", None, None, None, None, None, None)


@pytest.mark.parametrize(
    ("flags", "names"),
    [
        (1, ("military",)),
        (2, ("interesting",)),
        (12, ("pia", "ladd")),
        (15, ("military", "interesting", "pia", "ladd")),
    ],
)
def test_database_flags_are_named(flags: int, names: tuple[str, ...]) -> None:
    assert read(trace(row(1), dbFlags=flags)).record().database_flags == names


@pytest.mark.parametrize(
    ("document", "expected"),
    [
        ({"r": 557}, "registration must be text or null, got 557"),
        ({"t": ["CRJ9"]}, "aircraft type must be text or null, got ['CRJ9']"),
        ({"desc": 1}, "type description must be text or null, got 1"),
        ({"ownOp": False}, "owner or operator must be text or null, got False"),
        ({"year": 2014}, "year must be four digits of text or null, got 2014"),
        ({"year": "14"}, "year must be four digits of text or null, got '14'"),
        ({"year": "2014a"}, "year must be four digits of text or null, got '2014a'"),
        ({"dbFlags": "0"}, "dbFlags must be a whole number or null, got '0'"),
        ({"dbFlags": 16}, "dbFlags must set only the bits of military (1), interesting (2), "
            "pia (4), ladd (8), got 16"),
        ({"dbFlags": -1}, "dbFlags must set only the bits of military (1), interesting (2), "
            "pia (4), ladd (8), got -1"),
    ],
)  # fmt: skip
def test_bad_record_value_is_refused_naming_the_file(
    document: dict[str, Any], expected: str
) -> None:
    track = read(trace(row(1), **document))
    with pytest.raises(TraceFormatError) as raised:
        track.record()
    assert str(raised.value) == f"{SOURCE}: {expected}"


def test_record_is_not_checked_until_it_is_read() -> None:
    track = read(trace(row(1), year="unknown"))
    assert track.point(0).time == START + 1


def test_airborne_row_keeps_its_values() -> None:
    point = read(trace(row(100.5))).point(0)
    assert point.time == START + 100.5
    assert (point.lat, point.lon, point.baro_altitude_ft, point.geom_altitude_ft) == (
        35.5,
        -80.9,
        6600,
        6800,
    )
    assert (point.ground_speed_kt, point.track_deg, point.baro_rate) == (250.0, 39.0, -900)
    assert not point.on_ground


def test_geometric_rate_is_not_kept_as_barometric() -> None:
    point = read(trace(row(1, flags=4))).point(0)
    assert point.baro_rate is None
    assert point.baro_altitude_ft == 6600


def test_geometric_altitude_is_not_kept_as_barometric() -> None:
    point = read(trace(row(1, flags=8, alt=6800))).point(0)
    assert point.baro_altitude_ft is None
    assert point.geom_altitude_ft == 6800


def test_ground_row_has_no_altitude() -> None:
    point = read(trace(row(1, alt="ground", geom_alt=None))).point(0)
    assert point.on_ground
    assert point.baro_altitude_ft is None


def test_row_from_an_older_readsb_has_no_geometric_values() -> None:
    point = read(trace(row(1)[:10])).point(0)
    assert point.geom_altitude_ft is None
    assert point.source == "adsb_icao"


def test_detail_values_are_kept_as_reported() -> None:
    reported = read(trace(row(1, detail=DETAIL))).point(0).reported
    assert reported == ReportedState(
        squawk="2155",
        emergency="none",
        category="A3",
        selected_altitude_ft=7008,
        selected_heading_deg=118.12,
        altimeter_setting_hpa=1015.2,
        autopilot_modes=("autopilot", "lnav"),
        nac_p=10,
    )


def test_row_without_detail_reports_nothing() -> None:
    assert read(trace(row(1))).point(0).reported == NOT_REPORTED


def test_detail_leaves_out_what_it_does_not_report() -> None:
    reported = read(trace(row(1, detail={"type": "adsb_icao", "squawk": "1200"}))).point(0).reported
    assert reported == ReportedState(squawk="1200")


def test_reported_value_is_not_carried_to_a_later_row() -> None:
    track = read(trace(row(1, detail=DETAIL), row(2)))
    assert track.point(1).reported == NOT_REPORTED


def test_empty_autopilot_modes_are_kept_apart_from_none_reported() -> None:
    reported = read(trace(row(1, detail={"nav_modes": []}))).point(0).reported
    assert reported.autopilot_modes == ()


def test_upper_case_address_is_read_in_lower_case() -> None:
    assert read(trace(row(1), icao="A71AA5")).address == "a71aa5"


def test_indexes_between_includes_both_ends() -> None:
    track = read(trace(row(10), row(20), row(30), row(40)))
    assert list(track.indexes_between(START + 20, START + 30)) == [1, 2]
    assert list(track.indexes_between(START + 41, START + 50)) == []


def test_bracket_finds_the_rows_either_side() -> None:
    track = read(trace(row(10), row(20)))
    assert track.bracket(START + 15) == (0, 1)
    assert track.bracket(START + 20) == (1, 1)
    assert track.bracket(START + 5) is None
    assert track.bracket(START + 25) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (b"plain", f"{SOURCE} is not gzipped JSON"),
        (gzip.compress(b"[]"), f"{SOURCE}: the document must be an object"),
        (trace(row(1), icao=None), f"{SOURCE}: icao must be an address, got None"),
        (trace(row(1), timestamp="today"), f"{SOURCE}: timestamp must be a number, got 'today'"),
        (trace(row(1)[:9]), f"{SOURCE} row 1: must be a list of at least 10 values"),
        (trace(row(1), row("2")), f"{SOURCE} row 2: time offset must be a number, got '2'"),
        (trace(row(5), row(4)), f"{SOURCE} row 2: time 4 is earlier than the row before"),
    ],
)
def test_bad_file_is_refused_when_read(raw: bytes, expected: str) -> None:
    with pytest.raises(TraceFormatError) as raised:
        read(raw)
    assert str(raised.value).startswith(expected)


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"lat": 95.0}, "latitude must be a number from -90 to 90, got 95.0"),
        ({"lon": None}, "longitude must be a number from -180 to 180, got None"),
        ({"alt": "high"}, "altitude must be a whole number or null, got 'high'"),
        ({"alt": 6600.5}, "altitude must be a whole number or null, got 6600.5"),
        ({"gs": True}, "ground speed must be a number or null, got True"),
        ({"source": 3}, "position source must be text or null, got 3"),
    ],
)
def test_bad_value_is_refused_naming_the_row(change: dict[str, Any], expected: str) -> None:
    assert refused(trace(row(1, **change))) == f"{SOURCE} row 1: {expected}"


@pytest.mark.parametrize(
    ("detail", "expected"),
    [
        ("adsb_icao", "detail must be an object or null, got 'adsb_icao'"),
        ({"squawk": 2155}, "squawk must be text matching [0-7]{4} or null, got 2155"),
        ({"squawk": "2158"}, "squawk must be text matching [0-7]{4} or null, got '2158'"),
        ({"squawk": "215"}, "squawk must be text matching [0-7]{4} or null, got '215'"),
        ({"emergency": 0}, "emergency must be text or null, got 0"),
        ({"category": "E1"}, "category must be text matching [A-D][0-7] or null, got 'E1'"),
        (
            {"nav_altitude_mcp": 7008.5},
            "selected altitude must be a whole number or null, got 7008.5",
        ),
        ({"nav_heading": "118"}, "selected heading must be a number or null, got '118'"),
        ({"nav_qnh": False}, "altimeter setting must be a number or null, got False"),
        (
            {"nav_modes": "autopilot"},
            "autopilot modes must be a list of text or null, got 'autopilot'",
        ),
        (
            {"nav_modes": ["lnav", 1]},
            "autopilot modes must be a list of text or null, got ['lnav', 1]",
        ),
        ({"nac_p": 16}, "NACp must be a whole number from 0 to 15 or null, got 16"),
        ({"nac_p": -1}, "NACp must be a whole number from 0 to 15 or null, got -1"),
        ({"nac_p": "9"}, "NACp must be a whole number or null, got '9'"),
    ],
)
def test_bad_detail_value_is_refused_naming_the_row(detail: object, expected: str) -> None:
    assert refused(trace(row(1, detail=detail))) == f"{SOURCE} row 1: {expected}"


@pytest.mark.parametrize("nac_p", [0, 11, 12, 13, 15])
def test_every_nac_p_the_field_can_hold_is_kept_as_reported(nac_p: int) -> None:
    assert read(trace(row(1, detail={"nac_p": nac_p}))).point(0).reported.nac_p == nac_p


def test_detail_values_extraction_does_not_keep_are_not_read() -> None:
    reported = read(trace(row(1, detail={"sil": "high", "ias": None}))).point(0).reported
    assert reported == NOT_REPORTED
