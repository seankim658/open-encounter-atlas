from __future__ import annotations

import datetime as dt
import gzip
import json
import math
from pathlib import Path
from typing import Any

import pytest

from atlas_advisory.events import AdvisoryEvent, group_events
from atlas_advisory.messages import AdvisoryMessage
from atlas_extract.clips import EARTH_RADIUS_NM, ClipPlan, clip_track, distance_nm
from atlas_extract.traces import Track, parse_trace_file
from atlas_schemas.config import AdvisoryConfig

FIXTURES = Path(__file__).parent / "fixtures"
DATE = dt.date(2026, 11, 29)
MIDNIGHT = 1795910400.0
SETTINGS = AdvisoryConfig(event_gap_seconds=60, clip_seconds=300, nearby_nm=5, nearby_ft=2000)
NM_PER_DEGREE_LAT = EARTH_RADIUS_NM * math.pi / 180
HOME = (35.5, -80.9, 6600)


def message(
    address: str,
    seconds: float,
    threat: str | None = None,
    position: tuple[float, float, int] | None = HOME,
) -> AdvisoryMessage:
    clock = dt.datetime.fromtimestamp(MIDNIGHT + seconds, dt.UTC)
    lat, lon, altitude = position if position else (None, None, None)
    return AdvisoryMessage(
        address=address,
        time=MIDNIGHT + seconds,
        utc=clock.strftime("%Y-%m-%d %H:%M:%S.") + str(clock.microsecond // 100_000),
        advisory="Climb",
        complement="",
        threat_identity="01" if threat else "10",
        threat=threat,
        callsign=None,
        aircraft_type=None,
        source_type="adsb_icao",
        lat=lat,
        lon=lon,
        altitude_ft=altitude,
        on_ground=False,
        baro_rate=None,
    )


def events(*messages: AdvisoryMessage) -> list[AdvisoryEvent]:
    return group_events(messages, DATE, SETTINGS.event_gap_seconds)


def track(address: str, *points: tuple[float, float, float, Any]) -> Track:
    """Build a track from (seconds after midnight, lat, lon, altitude) points."""
    rows = [
        [seconds, lat, lon, alt, 250.0, 39.0, 0, 0, None, "adsb_icao", None, None, None, None]
        for seconds, lat, lon, alt in points
    ]
    body = {"icao": address, "timestamp": MIDNIGHT, "trace": rows}
    return parse_trace_file(gzip.compress(json.dumps(body).encode()), f"trace_full_{address}.json")


def steady(address: str, lat_offset_nm: float = 0, altitude: Any = 6600) -> Track:
    """Build a track holding still from 0 to 2,000 seconds, north of HOME by LAT_OFFSET_NM."""
    lat = HOME[0] + lat_offset_nm / NM_PER_DEGREE_LAT
    return track(address, *[(seconds, lat, HOME[1], altitude) for seconds in range(0, 2001, 10)])


def clipped_keys(plan: ClipPlan, candidate: Track) -> set[str]:
    return {
        key
        for point in clip_track(candidate, plan.windows_for(candidate))
        for key in point.event_keys
    }


def test_event_clips_its_aircraft_and_threat_within_the_margin() -> None:
    [event] = events(message("a71aa5", 1000, "a8c6e8"), message("a71aa5", 1030, "a8c6e8"))
    plan = ClipPlan([event], SETTINGS)
    for address in ("a71aa5", "a8c6e8"):
        points = clip_track(steady(address), plan.windows_for(steady(address)))
        assert [point.point.time - MIDNIGHT for point in points] == list(range(700, 1331, 10))
        assert {point.event_keys for point in points} == {(event.key,)}
    assert plan.windows_for(steady("abcdef")) == []


def test_point_in_two_windows_is_kept_once_naming_both_events() -> None:
    first, second = events(message("a71aa5", 1000, "a8c6e8"), message("a71aa5", 1200, "a8c6e8"))
    points = clip_track(
        steady("a71aa5"), ClipPlan([first, second], SETTINGS).windows_for(steady("a71aa5"))
    )
    times = [point.point.time - MIDNIGHT for point in points]
    assert times == list(range(700, 1501, 10))
    shared = [point.event_keys for point in points if 900 <= point.point.time - MIDNIGHT <= 1300]
    assert set(shared) == {tuple(sorted((first.key, second.key)))}


@pytest.mark.parametrize(
    ("offset_nm", "altitude", "near"),
    [
        (4.9, 6600, True),
        (0, 8500, True),
        (5.1, 6600, False),
        (0, 8700, False),
        (0, "ground", False),
    ],
)
def test_event_without_threat_clips_aircraft_near_it(
    offset_nm: float, altitude: Any, near: bool
) -> None:
    [event] = events(message("a2c205", 1000), message("a2c205", 1020))
    plan = ClipPlan([event], SETTINGS)
    assert clipped_keys(plan, steady("c0ffee", offset_nm, altitude)) == (
        {event.key} if near else set()
    )
    assert clipped_keys(plan, steady("a2c205")) == {event.key}


def test_nearby_position_is_interpolated_between_points() -> None:
    [event] = events(message("a2c205", 1000))
    near_lat = HOME[0] + 4 / NM_PER_DEGREE_LAT
    far_lat = HOME[0] + 8 / NM_PER_DEGREE_LAT
    passing = track("c0ffee", (900, near_lat, HOME[1], 6600), (1400, far_lat, HOME[1], 6600))
    leaving = track("c0ffee", (700, near_lat, HOME[1], 6600), (1000.5, far_lat, HOME[1], 6600))
    plan = ClipPlan([event], SETTINGS)
    assert clipped_keys(plan, passing) == {event.key}
    assert clipped_keys(plan, leaving) == set()


def test_aircraft_whose_track_misses_the_first_message_is_not_near() -> None:
    [event] = events(message("a2c205", 1000))
    later = track("c0ffee", (1001, HOME[0], HOME[1], 6600), (1100, HOME[0], HOME[1], 6600))
    assert clipped_keys(ClipPlan([event], SETTINGS), later) == set()


def test_event_naming_a_threat_does_not_search_nearby() -> None:
    [event] = events(message("a71aa5", 1000, "a8c6e8"))
    assert clipped_keys(ClipPlan([event], SETTINGS), steady("c0ffee")) == set()


def test_event_without_a_position_is_listed_as_unsearched() -> None:
    [event] = events(message("738a48", 1000, position=None))
    plan = ClipPlan([event], SETTINGS)
    assert plan.unsearched == [event.key]
    assert clipped_keys(plan, steady("c0ffee")) == set()
    assert clipped_keys(plan, steady("738a48")) == {event.key}


def test_distance_of_one_degree_of_latitude() -> None:
    assert distance_nm(35.0, -80.0, 36.0, -80.0) == pytest.approx(60.04, abs=0.01)
    assert distance_nm(35.0, -80.0, 35.0, -80.0) == 0


def test_charlotte_encounter_clips_both_real_tracks() -> None:
    """Both aircraft named each other, so each track serves both events in their overlap."""
    crj, erj = events(
        message("a71aa5", 7114.2, "a8c6e8"),
        message("a71aa5", 7171.0, "a8c6e8"),
        message("a8c6e8", 7114.5, "a71aa5"),
        message("a8c6e8", 7168.0, "a71aa5"),
    )
    plan = ClipPlan([crj, erj], SETTINGS)
    for address in ("a71aa5", "a8c6e8"):
        raw = (FIXTURES / f"trace_full_{address}.json").read_bytes()
        candidate = parse_trace_file(raw, address)
        points = clip_track(candidate, plan.windows_for(candidate))
        document = json.loads(gzip.decompress(raw))
        expected = [
            document["timestamp"] + row[0]
            for row in document["trace"]
            if MIDNIGHT + 6814.2 <= document["timestamp"] + row[0] <= MIDNIGHT + 7471.0
        ]
        assert [point.point.time for point in points] == expected
        assert len(points) > 100
        both = tuple(sorted((crj.key, erj.key)))
        middle = [
            p.event_keys for p in points if MIDNIGHT + 6815 <= p.point.time <= MIDNIGHT + 7468
        ]
        assert set(middle) == {both}
        assert all(point.point.baro_altitude_ft for point in points)
