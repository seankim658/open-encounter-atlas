from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import duckdb
import pytest
from ra_event_kit import (
    CRJ_KEY,
    ERJ_KEY,
    MIDNIGHT,
    RA_SETTINGS,
    charlotte_points,
    events_of,
    raw_message,
    write_clip_file,
)

from atlas_advisory.events import AdvisoryEvent
from atlas_ra.approach import FEET_PER_NM, ApproachFinder
from atlas_ra.clip_tracks import ClipPoints, ClipTrack, TrackSample

FINDER = ApproachFinder(RA_SETTINGS)
LAT = 35.0


def line(start_lon: float, end_lon: float, altitude: float, every: float = 10) -> ClipTrack:
    """Fly along latitude LAT from START_LON to END_LON over 100 seconds, a point every EVERY."""
    count = round(100 / every)
    return ClipTrack(
        [
            TrackSample(
                MIDNIGHT + index * every,
                LAT,
                start_lon + (end_lon - start_lon) * index / count,
                altitude,
            )
            for index in range(count + 1)
        ]
    )


def event_naming(*threats: str) -> AdvisoryEvent:
    named: tuple[str | None, ...] = threats or (None,)
    messages = [raw_message("a71aa5", 1, threat=threat) for threat in named]
    (event,) = events_of(messages)
    return event


def test_head_on_tracks_are_closest_where_they_cross() -> None:
    approach = FINDER.closest(line(-81.0, -80.9, 6000), "a8c6e8", line(-80.9, -81.0, 6500))
    assert approach is not None
    assert approach.time == MIDNIGHT + 50
    assert approach.horizontal_nm == pytest.approx(0, abs=1e-9)
    assert approach.vertical_ft == 500
    assert approach.slant_ft == pytest.approx(500)
    assert approach.max_gap_s == 0


def test_closest_point_inside_the_shared_time_is_not_at_the_data_edge() -> None:
    approach = FINDER.closest(line(-81.0, -80.9, 6000), "a8c6e8", line(-80.9, -81.0, 6500))
    assert approach is not None
    assert approach.at_data_edge is False


def test_closest_point_where_a_track_begins_is_at_the_data_edge() -> None:
    late = ClipTrack(
        [TrackSample(MIDNIGHT + t, LAT, -80.95 + (t - 50) / 500, 6500) for t in range(50, 101, 10)]
    )
    approach = FINDER.closest(line(-81.0, -80.9, 6000), "a8c6e8", late)
    assert approach is not None
    assert approach.time == MIDNIGHT + 50
    assert approach.at_data_edge is True


def test_closest_point_where_a_track_ends_is_at_the_data_edge() -> None:
    early = ClipTrack(
        [TrackSample(MIDNIGHT + t, LAT, -80.9 - t / 1000, 6500) for t in range(0, 41, 10)]
    )
    approach = FINDER.closest(line(-81.0, -80.9, 6000), "a8c6e8", early)
    assert approach is not None
    assert approach.time == MIDNIGHT + 40
    assert approach.at_data_edge is True


def test_slant_combines_horizontal_and_vertical_distance() -> None:
    approach = FINDER.closest(line(-81.0, -81.0, 6000), "a8c6e8", line(-80.99, -80.99, 6300))
    assert approach is not None
    horizontal_ft = approach.horizontal_nm * FEET_PER_NM
    assert approach.slant_ft == pytest.approx((horizontal_ft**2 + 300**2) ** 0.5)


def test_gap_reported_is_the_longer_of_the_two_clips() -> None:
    approach = FINDER.closest(
        line(-81.0, -80.9, 6000, every=4), "a8c6e8", line(-80.9, -81.0, 6500, every=20)
    )
    assert approach is not None
    assert approach.time == MIDNIGHT + 50
    assert approach.max_gap_s == 20


def test_closest_point_on_a_gap_at_the_limit_is_kept() -> None:
    other = ClipTrack([TrackSample(MIDNIGHT + t, LAT, -80.9 - t / 1000, 6500) for t in (35, 65)])
    approach = FINDER.closest(line(-81.0, -80.9, 6000), "a8c6e8", other)
    assert approach is not None
    assert approach.max_gap_s == 30


def test_closest_point_on_a_gap_over_the_limit_is_unknown() -> None:
    other = ClipTrack([TrackSample(MIDNIGHT + t, LAT, -80.9 - t / 1000, 6500) for t in (30, 61)])
    assert FINDER.closest(line(-81.0, -80.9, 6000), "a8c6e8", other) is None


def test_tracks_sharing_no_time_have_no_closest_point() -> None:
    later = ClipTrack([TrackSample(MIDNIGHT + 200, LAT, -80.9, 6500)])
    assert FINDER.closest(line(-81.0, -80.9, 6000), "a8c6e8", later) is None


def test_steps_start_at_the_shared_time_even_off_the_whole_second() -> None:
    other = ClipTrack([TrackSample(MIDNIGHT + 49.5, LAT, -80.95, 6500)])
    approach = FINDER.closest(line(-81.0, -80.9, 6000), "a8c6e8", other)
    assert approach is not None
    assert approach.time == MIDNIGHT + 49.5


def test_event_takes_its_closest_threat_by_slant() -> None:
    tracks = {
        "a71aa5": line(-81.0, -80.9, 6000),
        "a8c6e8": line(-80.9, -81.0, 6800),
        "a26b80": line(-80.9, -81.0, 6400),
    }
    approach = FINDER.for_event(event_naming("a8c6e8", "a26b80"), tracks)
    assert approach is not None
    assert (approach.threat, approach.vertical_ft) == ("a26b80", 400)


def test_threat_without_a_known_closest_point_is_passed_over() -> None:
    gappy = ClipTrack([TrackSample(MIDNIGHT + t, LAT, -80.9 - t / 1000, 6100) for t in (0, 100)])
    tracks = {
        "a71aa5": line(-81.0, -80.9, 6000),
        "a8c6e8": gappy,
        "a26b80": line(-80.9, -81.0, 6800),
    }
    approach = FINDER.for_event(event_naming("a8c6e8", "a26b80", "c0ffee"), tracks)
    assert approach is not None
    assert approach.threat == "a26b80"


def test_event_without_its_own_track_or_a_threat_has_no_closest_point() -> None:
    threat_only = {"a8c6e8": line(-80.9, -81.0, 6500)}
    assert FINDER.for_event(event_naming("a8c6e8"), threat_only) is None
    own_only = {"a71aa5": line(-81.0, -80.9, 6000)}
    assert FINDER.for_event(event_naming(), own_only) is None


@pytest.fixture
def charlotte(tmp_path: Path) -> ClipPoints:
    path = tmp_path / "clips.parquet"
    write_clip_file(path, charlotte_points())
    return ClipPoints(duckdb.connect(), path)


def test_charlotte_encounter_is_closest_half_a_minute_after_the_advisories(
    charlotte: ClipPoints,
) -> None:
    messages = [
        raw_message("a71aa5", 7114.2, threat="a8c6e8"),
        raw_message("a8c6e8", 7114.5, threat="a71aa5"),
    ]
    crj, erj = events_of(messages)
    assert (crj.key, erj.key) == (CRJ_KEY, ERJ_KEY)
    from_crj = FINDER.for_event(crj, charlotte.tracks_for(CRJ_KEY))
    from_erj = FINDER.for_event(erj, charlotte.tracks_for(ERJ_KEY))
    assert from_crj is not None
    assert from_erj is not None
    assert from_crj.threat == "a8c6e8"
    assert from_erj.threat == "a71aa5"
    assert replace(from_erj, threat="a8c6e8") == from_crj
    assert from_crj.time == pytest.approx(MIDNIGHT + 7143.6, abs=0.1)
    assert from_crj.horizontal_nm == pytest.approx(0.52, abs=0.01)
    assert from_crj.vertical_ft == pytest.approx(213, abs=1)
    assert from_crj.slant_ft == pytest.approx(3147, abs=5)
    assert from_crj.max_gap_s < 1
