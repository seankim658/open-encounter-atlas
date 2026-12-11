from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import pytest
from ra_event_kit import MIDNIGHT, events_of, raw_message

from atlas_advisory.events import AdvisoryEvent
from atlas_ra.approach import ClosestApproach
from atlas_ra.invariants import InvariantError, check_results
from atlas_ra.results import EventResult
from atlas_ra.vertical_rates import VerticalRates

NO_RATES = VerticalRates(None, None)
APPROACH = ClosestApproach("a8c6e8", MIDNIGHT + 20, 0.5, 200.0, 3000.0, 1.0)


def result(seconds: float = 10, approach: ClosestApproach | None = APPROACH) -> EventResult:
    (event,) = events_of([raw_message("a71aa5", seconds), raw_message("a71aa5", seconds + 5)])
    return EventResult(event, None, approach, NO_RATES)


def test_sound_results_pass() -> None:
    check_results([result(10), result(200, approach=None)])


def test_repeated_event_key_fails() -> None:
    with pytest.raises(
        InvariantError, match=r"event key 2026-11-29:a71aa5:00:00:10\.0 appears more than once"
    ):
        check_results([result(10), result(10)])


def test_event_ending_before_it_starts_fails() -> None:
    sound = result()
    backwards = AdvisoryEvent(sound.event.key, sound.event.address, sound.event.messages[::-1])
    with pytest.raises(InvariantError, match=r"starts at .* after it ends at"):
        check_results([replace(sound, event=backwards)])


@pytest.mark.parametrize(
    ("field", "name"),
    [
        ("horizontal_nm", "horizontal distance"),
        ("vertical_ft", "vertical distance"),
        ("slant_ft", "slant distance"),
        ("max_gap_s", "longest gap"),
    ],
)
@pytest.mark.parametrize("value", [-0.1, math.nan])
def test_distance_below_zero_or_not_a_number_fails(field: str, name: str, value: float) -> None:
    changes: dict[str, Any] = {field: value}
    broken = replace(APPROACH, **changes)
    with pytest.raises(InvariantError, match=f"has a {name} of {value}, below 0"):
        check_results([result(approach=broken)])


def test_distance_of_zero_passes() -> None:
    touching = replace(APPROACH, horizontal_nm=0.0, vertical_ft=0.0, slant_ft=0.0, max_gap_s=0.0)
    check_results([result(approach=touching)])
