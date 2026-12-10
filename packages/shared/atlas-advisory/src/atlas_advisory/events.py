"""Group each aircraft's advisory messages into events.

An event runs until more than the configured gap passes without a message
from its aircraft. A change of instruction or of threat stays in the same
event, and the event lists every threat its messages name.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from atlas_advisory.messages import AdvisoryMessage


@dataclass(frozen=True)
class AdvisoryEvent:
    """One aircraft's run of advisory messages for one encounter, in time order.

    KEY is built from source fields alone, as the date, the address and the
    UTC time of the first message, so it stays the same across rebuilds.
    """

    key: str
    address: str
    messages: tuple[AdvisoryMessage, ...]

    @property
    def start(self) -> float:
        return self.messages[0].time

    @property
    def end(self) -> float:
        return self.messages[-1].time

    @property
    def threats(self) -> tuple[str, ...]:
        """List the reported threat addresses in the order first seen."""
        named = (message.threat for message in self.messages if message.threat is not None)
        return tuple(dict.fromkeys(named))


def group_events(
    messages: Iterable[AdvisoryMessage], date: dt.date, gap_seconds: float
) -> list[AdvisoryEvent]:
    """Group MESSAGES into events, ordered by start time and then address.

    A message starts a new event when more than GAP_SECONDS have passed
    since its aircraft's previous message.
    """
    by_address: defaultdict[str, list[AdvisoryMessage]] = defaultdict(list)
    for message in messages:
        by_address[message.address].append(message)
    events = []
    for address, own in by_address.items():
        for run in split_on_gaps(sorted(own, key=lambda message: message.time), gap_seconds):
            events.append(AdvisoryEvent(event_key(date, run[0]), address, tuple(run)))
    return sorted(events, key=lambda event: (event.start, event.address))


def split_on_gaps(
    messages: list[AdvisoryMessage], gap_seconds: float
) -> list[list[AdvisoryMessage]]:
    """Split time-ordered MESSAGES wherever more than GAP_SECONDS separate two of them."""
    runs: list[list[AdvisoryMessage]] = []
    for message in messages:
        if runs and message.time - runs[-1][-1].time <= gap_seconds:
            runs[-1].append(message)
        else:
            runs.append([message])
    return runs


def event_key(date: dt.date, first: AdvisoryMessage) -> str:
    return f"{date.isoformat()}:{first.address}:{first.utc_time}"
