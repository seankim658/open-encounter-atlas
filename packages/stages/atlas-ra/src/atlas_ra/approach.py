"""Find the closest point of approach between an event's aircraft and its threats.

Both aircraft are interpolated at fixed steps through the time their clips
share, and the step with the smallest slant distance is the closest point.
That point is left out when either aircraft's points either side of it are
further apart than the configured gap, since a straight line across a long
gap can place an aircraft where it never was.

A closest point at the first or last step where both aircraft have a
position is marked as at the edge of the data. The aircraft may have come
closer outside it, where one of them was not received or the clip had
ended, so the slant distance is only an upper bound.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace

from atlas_advisory.events import AdvisoryEvent
from atlas_geometry.distance import distance_nm
from atlas_ra.clip_tracks import ClipTrack, Fix
from atlas_schemas.config import RaConfig

FEET_PER_NM = 1852 / 0.3048


@dataclass(frozen=True)
class ClosestApproach:
    """The closest point of approach to one threat.

    MAX_GAP_S is the longer of the two times between the points either side
    of the closest point, one from each aircraft's clip. AT_DATA_EDGE says
    the closest point is the first or last step where both aircraft have a
    position.
    """

    threat: str
    time: float
    horizontal_nm: float
    vertical_ft: float
    slant_ft: float
    max_gap_s: float
    at_data_edge: bool = False


class ApproachFinder:
    """Measure closest approaches with the configured step and gap limit."""

    def __init__(self, settings: RaConfig) -> None:
        self._settings = settings

    def for_event(
        self, event: AdvisoryEvent, tracks: Mapping[str, ClipTrack]
    ) -> ClosestApproach | None:
        """Return the closest approach to any threat EVENT reports, or None when none is known.

        TRACKS holds, by address, the clipped track of each aircraft of the
        event. A threat without a track, or whose closest point rests on a
        gap over the limit, is passed over.
        """
        own = tracks.get(event.address)
        if own is None:
            return None
        found = []
        for threat in event.threats:
            other = tracks.get(threat)
            approach = self.closest(own, threat, other) if other else None
            if approach is not None:
                found.append(approach)
        return min(found, key=lambda approach: approach.slant_ft, default=None)

    def closest(self, own: ClipTrack, threat: str, other: ClipTrack) -> ClosestApproach | None:
        """Return OWN's closest approach to OTHER, the track of THREAT.

        Returns None when the tracks share no time or their closest point
        rests on a gap over the limit.
        """
        best: ClosestApproach | None = None
        shared: list[float] = []
        for time in self._steps(max(own.start, other.start), min(own.end, other.end)):
            first, second = own.at(time), other.at(time)
            if first is None or second is None:
                continue
            shared.append(time)
            approach = separation(threat, time, first, second)
            if best is None or approach.slant_ft < best.slant_ft:
                best = approach
        if best is None or best.max_gap_s > self._settings.cpa_max_gap_seconds:
            return None
        return replace(best, at_data_edge=best.time in (shared[0], shared[-1]))

    def _steps(self, start: float, end: float) -> Iterator[float]:
        step = self._settings.cpa_step_seconds
        count = math.floor((end - start) / step) if end >= start else -1
        return (start + index * step for index in range(count + 1))


def separation(threat: str, time: float, first: Fix, second: Fix) -> ClosestApproach:
    horizontal = distance_nm(first.lat, first.lon, second.lat, second.lon)
    vertical = abs(first.altitude_ft - second.altitude_ft)
    return ClosestApproach(
        threat=threat,
        time=time,
        horizontal_nm=horizontal,
        vertical_ft=vertical,
        slant_ft=math.hypot(horizontal * FEET_PER_NM, vertical),
        max_gap_s=max(first.gap_s, second.gap_s),
    )
