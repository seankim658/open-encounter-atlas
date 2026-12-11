from __future__ import annotations

from pathlib import Path

import duckdb
import pytest
from ra_event_kit import CRJ_KEY, ERJ_KEY, MIDNIGHT, write_clip_file

from atlas_ra.clip_tracks import ClipPoints, ClipTrack, Fix, RateSample, TrackSample


def sample(seconds: float, lat: float, altitude: float = 6000) -> TrackSample:
    return TrackSample(MIDNIGHT + seconds, lat, -80.0, altitude)


TRACK = ClipTrack([sample(0, 35.0, 6000), sample(10, 35.1, 7000), sample(40, 35.4, 7000)])


def test_position_between_points_is_interpolated_with_their_gap() -> None:
    fix = TRACK.at(MIDNIGHT + 2.5)
    assert fix is not None
    assert (fix.lat, fix.lon, fix.altitude_ft) == pytest.approx((35.025, -80.0, 6250))
    assert fix.gap_s == 10


def test_position_on_a_point_has_no_gap() -> None:
    assert TRACK.at(MIDNIGHT + 10) == Fix(35.1, -80.0, 7000, 0)


def test_position_outside_the_track_is_unknown() -> None:
    assert TRACK.at(MIDNIGHT - 1) is None
    assert TRACK.at(MIDNIGHT + 41) is None


def test_track_without_samples_is_refused() -> None:
    with pytest.raises(ValueError, match="at least one sample"):
        ClipTrack([])


def point(
    address: str, keys: list[str], seconds: float, altitude: int | None, rate: int | None = None
) -> dict[str, object]:
    return {
        "baro_rate_fpm": rate,
        "address": address,
        "event_keys": keys,
        "time": MIDNIGHT + seconds,
        "lat": 35.0,
        "lon": -80.0,
        "baro_altitude_ft": altitude,
    }


def test_tracks_hold_each_aircraft_points_of_one_event_in_time_order(tmp_path: Path) -> None:
    path = tmp_path / "clips.parquet"
    write_clip_file(
        path,
        [
            point("a71aa5", [CRJ_KEY], 20, 6100),
            point("a71aa5", [CRJ_KEY, ERJ_KEY], 10, 6000),
            point("a8c6e8", [ERJ_KEY], 10, 6500),
            point("a8c6e8", [CRJ_KEY], 15, None),
        ],
    )
    points = ClipPoints(duckdb.connect(), path)
    crj = points.tracks_for(CRJ_KEY)
    assert sorted(crj) == ["a71aa5"]
    assert (crj["a71aa5"].start, crj["a71aa5"].end) == (MIDNIGHT + 10, MIDNIGHT + 20)
    assert sorted(points.tracks_for(ERJ_KEY)) == ["a71aa5", "a8c6e8"]
    assert points.tracks_for("2026-11-29:c0ffee:00:00:00.0") == {}


def test_rates_hold_one_aircraft_points_of_one_event_that_have_a_rate(tmp_path: Path) -> None:
    path = tmp_path / "clips.parquet"
    write_clip_file(
        path,
        [
            point("a71aa5", [CRJ_KEY], 30, None, rate=-900),
            point("a71aa5", [CRJ_KEY], 10, 6000, rate=-800),
            point("a71aa5", [CRJ_KEY], 20, 6100),
            point("a71aa5", [ERJ_KEY], 25, 6100, rate=500),
            point("a8c6e8", [CRJ_KEY], 15, 6500, rate=-1200),
        ],
    )
    points = ClipPoints(duckdb.connect(), path)
    assert points.rates_for(CRJ_KEY, "a71aa5") == [
        RateSample(MIDNIGHT + 10, -800),
        RateSample(MIDNIGHT + 30, -900),
    ]
    assert points.tracks_for(CRJ_KEY)["a71aa5"].end == MIDNIGHT + 20
    assert points.rates_for(CRJ_KEY, "c0ffee") == []
