from __future__ import annotations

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

from atlas_ra.clip_tracks import ClipPoints, RateSample
from atlas_ra.vertical_rates import RateReader, VerticalRates, rate_near

READER = RateReader(RA_SETTINGS)


def samples(*points: tuple[float, int]) -> list[RateSample]:
    return [RateSample(MIDNIGHT + seconds, rate) for seconds, rate in points]


def test_rate_is_taken_from_the_nearest_sample() -> None:
    rates = samples((8, -800), (11, -900), (13, -1000))
    assert rate_near(rates, MIDNIGHT + 10, 5) == -900


def test_equally_near_samples_give_the_earlier_rate() -> None:
    rates = samples((8, -800), (12, -900))
    assert rate_near(rates, MIDNIGHT + 10, 5) == -800


def test_sample_at_the_tolerance_counts() -> None:
    assert rate_near(samples((15, -800)), MIDNIGHT + 10, 5) == -800


def test_sample_beyond_the_tolerance_gives_no_rate() -> None:
    assert rate_near(samples((4, -800), (16, -900)), MIDNIGHT + 10, 5) is None


def test_moments_outside_the_samples_use_the_nearest_end() -> None:
    rates = samples((8, -800), (12, -900))
    assert rate_near(rates, MIDNIGHT + 5, 5) == -800
    assert rate_near(rates, MIDNIGHT + 16, 5) == -900


def test_no_samples_give_no_rate() -> None:
    assert rate_near([], MIDNIGHT + 10, 5) is None


def test_event_rates_are_read_at_its_start_and_the_offset_after() -> None:
    (event,) = events_of([raw_message("a71aa5", 10), raw_message("a71aa5", 40)])
    rates = samples((10, -800), (23, -1500), (26, -1600), (40, 0))
    assert READER.for_event(event, rates) == VerticalRates(start_fpm=-800, later_fpm=-1600)


def test_event_without_samples_near_its_moments_has_no_rates() -> None:
    (event,) = events_of([raw_message("a71aa5", 10)])
    assert READER.for_event(event, samples((60, -800))) == VerticalRates(None, None)


@pytest.fixture
def charlotte(tmp_path: Path) -> ClipPoints:
    path = tmp_path / "clips.parquet"
    write_clip_file(path, charlotte_points())
    return ClipPoints(duckdb.connect(), path)


def test_charlotte_aircraft_both_descend_faster_after_their_advisories(
    charlotte: ClipPoints,
) -> None:
    crj, erj = events_of(
        [
            raw_message("a71aa5", 7114.2, threat="a8c6e8"),
            raw_message("a8c6e8", 7114.5, threat="a71aa5"),
        ]
    )
    from_crj = READER.for_event(crj, charlotte.rates_for(CRJ_KEY, "a71aa5"))
    from_erj = READER.for_event(erj, charlotte.rates_for(ERJ_KEY, "a8c6e8"))
    assert from_crj == VerticalRates(start_fpm=-880, later_fpm=-1136)
    assert from_erj == VerticalRates(start_fpm=-1216, later_fpm=-1984)
