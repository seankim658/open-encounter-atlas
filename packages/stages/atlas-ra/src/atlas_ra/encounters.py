"""Pair advisory events of two aircraft into encounters.

Two events can pair when at least one reports the other's aircraft as its
threat and their messages overlap or come within the pairing window. An
encounter holds at most two events, so an event that could pair more than
one way takes, in order of preference, a pair whose events report each
other, then the pair closest in time, then the earliest.

An encounter's key is built from source fields alone, as the date, the two
addresses in sorted order and the UTC time of the earlier event's first
message, so it stays the same across rebuilds.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations

from atlas_advisory.events import AdvisoryEvent


@dataclass(frozen=True)
class Candidate:
    """Two events that may pair, the one starting first as EARLIER."""

    earlier: AdvisoryEvent
    later: AdvisoryEvent
    mutual: bool
    gap_s: float

    def preference(self) -> tuple[bool, float, float, str, str]:
        return (not self.mutual, self.gap_s, self.earlier.start, self.earlier.key, self.later.key)


def pair_events(
    events: Sequence[AdvisoryEvent], date: dt.date, window_seconds: float
) -> dict[str, str]:
    """Return the encounter key of each paired event, by event key.

    Events that pair with none are left out.
    """
    keys: dict[str, str] = {}
    candidates = sorted(candidates_among(events, window_seconds), key=Candidate.preference)
    for candidate in candidates:
        earlier, later = candidate.earlier, candidate.later
        if earlier.key in keys or later.key in keys:
            continue
        keys[earlier.key] = keys[later.key] = encounter_key(date, earlier, later)
    return keys


def candidates_among(events: Sequence[AdvisoryEvent], window_seconds: float) -> list[Candidate]:
    """List every two EVENTS that may pair, each pair once."""
    found = []
    for first, second in combinations(events, 2):
        candidate = as_candidate(first, second)
        if candidate is not None and candidate.gap_s <= window_seconds:
            found.append(candidate)
    return found


def as_candidate(first: AdvisoryEvent, second: AdvisoryEvent) -> Candidate | None:
    """Return FIRST and SECOND as a candidate when at least one reports the other, else None."""
    first_names = second.address in first.threats
    second_names = first.address in second.threats
    if first.address == second.address or not (first_names or second_names):
        return None
    earlier, later = sorted((first, second), key=lambda event: (event.start, event.key))
    gap = max(0.0, later.start - earlier.end)
    return Candidate(earlier, later, first_names and second_names, gap)


def encounter_key(date: dt.date, earlier: AdvisoryEvent, later: AdvisoryEvent) -> str:
    low, high = sorted((earlier.address, later.address))
    return f"{date.isoformat()}:{low}:{high}:{earlier.messages[0].utc_time}"
