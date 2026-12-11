"""Check a date's event results before they are stored.

A broken rule fails the whole date, so the file already stored stays as it
was rather than being replaced by one that is wrong.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from atlas_ra.results import EventResult


class InvariantError(Exception):
    """A date's results break a rule every advisory event file must keep."""


def check_results(results: Sequence[EventResult]) -> None:
    """Raise InvariantError naming the first rule RESULTS break and the event that breaks it."""
    repeated = [key for key, count in Counter(r.event.key for r in results).items() if count > 1]
    if repeated:
        raise InvariantError(f"event key {repeated[0]} appears more than once")
    for result in results:
        check_result(result)


def check_result(result: EventResult) -> None:
    event = result.event
    if event.start > event.end:
        raise InvariantError(
            f"event {event.key} starts at {event.start} after it ends at {event.end}"
        )
    approach = result.approach
    if approach is None:
        return
    distances = {
        "horizontal distance": approach.horizontal_nm,
        "vertical distance": approach.vertical_ft,
        "slant distance": approach.slant_ft,
        "longest gap": approach.max_gap_s,
    }
    for name, value in distances.items():
        if not value >= 0:
            raise InvariantError(f"event {event.key} has a {name} of {value}, below 0")
