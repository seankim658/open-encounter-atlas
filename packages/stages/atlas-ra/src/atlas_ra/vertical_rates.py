"""Record how fast an event's aircraft was climbing or descending, as numbers only.

The rate is read at the event's first message and again a fixed time
later, each from the clip point nearest that moment. A moment with no
point close enough has no rate, rather than one borrowed from further
away.
"""

from __future__ import annotations

import bisect
from collections.abc import Sequence
from dataclasses import dataclass

from atlas_advisory.events import AdvisoryEvent
from atlas_ra.clip_tracks import RateSample
from atlas_schemas.config import RaConfig


@dataclass(frozen=True)
class VerticalRates:
    """Barometric vertical rates in feet per minute, None where no point was close enough."""

    start_fpm: int | None
    later_fpm: int | None


class RateReader:
    """Read an event's vertical rates with the configured offset and tolerance."""

    def __init__(self, settings: RaConfig) -> None:
        self._settings = settings

    def for_event(self, event: AdvisoryEvent, samples: Sequence[RateSample]) -> VerticalRates:
        """Read EVENT's rates from SAMPLES, its aircraft's rates in time order."""
        tolerance = self._settings.rate_tolerance_seconds
        later = event.start + self._settings.rate_offset_seconds
        return VerticalRates(
            start_fpm=rate_near(samples, event.start, tolerance),
            later_fpm=rate_near(samples, later, tolerance),
        )


def rate_near(samples: Sequence[RateSample], moment: float, tolerance: float) -> int | None:
    """Return the rate of the sample nearest MOMENT within TOLERANCE, the earlier on a tie."""
    times = [sample.time for sample in samples]
    after = bisect.bisect_left(times, moment)
    nearby = samples[max(after - 1, 0) : after + 1]
    if not nearby:
        return None
    nearest = min(nearby, key=lambda sample: abs(sample.time - moment))
    if abs(nearest.time - moment) > tolerance:
        return None
    return nearest.rate_fpm
