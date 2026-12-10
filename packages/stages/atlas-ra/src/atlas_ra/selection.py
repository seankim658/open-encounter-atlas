"""Choose which advisory events the stage keeps.

An event is left out when every message is "Clear of Conflict", when every
message reports its aircraft on the ground, when its first message has no
position, or when that position is outside the region. The first of these
that applies is the one counted.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import StrEnum

from atlas_advisory.events import AdvisoryEvent

CLEAR_OF_CONFLICT = "Clear of Conflict"

RegionTest = Callable[[float, float], bool]
"""Say whether a latitude and longitude lie inside the region."""


class Exclusion(StrEnum):
    CLEAR_OF_CONFLICT_ONLY = "only clear of conflict"
    ON_GROUND = "on the ground"
    NO_POSITION = "no position at the first message"
    OUTSIDE_REGION = "outside the region"


@dataclass(frozen=True)
class Selection:
    """The events kept, and how many were left out for each reason."""

    kept: tuple[AdvisoryEvent, ...]
    left_out: Counter[Exclusion] = field(default_factory=Counter)


def select_events(events: Iterable[AdvisoryEvent], in_region: RegionTest) -> Selection:
    """Keep the EVENTS no exclusion applies to, in their given order."""
    kept = []
    left_out: Counter[Exclusion] = Counter()
    for event in events:
        reason = exclusion(event, in_region)
        if reason is None:
            kept.append(event)
        else:
            left_out[reason] += 1
    return Selection(tuple(kept), left_out)


def exclusion(event: AdvisoryEvent, in_region: RegionTest) -> Exclusion | None:
    """Return the first reason EVENT is left out, or None when it is kept."""
    if all(message.advisory == CLEAR_OF_CONFLICT for message in event.messages):
        return Exclusion.CLEAR_OF_CONFLICT_ONLY
    if all(message.on_ground for message in event.messages):
        return Exclusion.ON_GROUND
    first = event.messages[0]
    if first.lat is None or first.lon is None:
        return Exclusion.NO_POSITION
    if not in_region(first.lat, first.lon):
        return Exclusion.OUTSIDE_REGION
    return None
