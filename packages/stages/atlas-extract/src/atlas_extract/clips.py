"""Choose which track points to keep around each advisory event.

Every event keeps the points of its own aircraft and of each threat it
names, from a set time before its first message to the same time after its
last. An event naming no threat address also keeps the points of every
aircraft within a set distance and height of its aircraft at its first
message, so a likely threat can be found later. A point that falls in the
windows of several events is kept once, listing every event it serves.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from atlas_advisory.events import AdvisoryEvent
from atlas_extract.traces import Track, TrackPoint
from atlas_schemas.config import AdvisoryConfig

EARTH_RADIUS_NM = 3440.065


@dataclass(frozen=True)
class ClipWindow:
    event_key: str
    start: float
    end: float


@dataclass(frozen=True)
class NearbySearch:
    """Where an event's aircraft was at its first message, to find aircraft near it."""

    window: ClipWindow
    address: str
    time: float
    lat: float
    lon: float
    altitude_ft: int


@dataclass(frozen=True)
class ClipPoint:
    point: TrackPoint
    event_keys: tuple[str, ...]


class ClipPlan:
    """The clip windows of a date's events, looked up by the track being read."""

    def __init__(self, events: Iterable[AdvisoryEvent], settings: AdvisoryConfig) -> None:
        self._settings = settings
        self._by_address: defaultdict[str, list[ClipWindow]] = defaultdict(list)
        self._searches: list[NearbySearch] = []
        self.unsearched: list[str] = []
        for event in events:
            self._add(event)

    def windows_for(self, track: Track) -> list[ClipWindow]:
        """Return the windows TRACK's points must be clipped to, nearest search included."""
        windows = list(self._by_address.get(track.address, ()))
        for search in self._searches:
            if search.address != track.address and self._is_near(track, search):
                windows.append(search.window)
        return windows

    def _add(self, event: AdvisoryEvent) -> None:
        margin = self._settings.clip_seconds
        window = ClipWindow(event.key, event.start - margin, event.end + margin)
        for address in (event.address, *event.threats):
            self._by_address[address].append(window)
        if not event.threats:
            self._add_search(event, window)

    def _add_search(self, event: AdvisoryEvent, window: ClipWindow) -> None:
        first = event.messages[0]
        if first.lat is None or first.lon is None or first.altitude_ft is None:
            self.unsearched.append(event.key)
            return
        self._searches.append(
            NearbySearch(window, event.address, first.time, first.lat, first.lon, first.altitude_ft)
        )

    def _is_near(self, track: Track, search: NearbySearch) -> bool:
        position = position_at(track, search.time)
        if position is None:
            return False
        lat, lon, altitude_ft = position
        horizontal = distance_nm(lat, lon, search.lat, search.lon)
        vertical = abs(altitude_ft - search.altitude_ft)
        return horizontal <= self._settings.nearby_nm and vertical <= self._settings.nearby_ft


def clip_track(track: Track, windows: Iterable[ClipWindow]) -> list[ClipPoint]:
    """Return TRACK's points inside any of WINDOWS in time order, naming the events each serves."""
    keys_by_index: defaultdict[int, list[str]] = defaultdict(list)
    for window in windows:
        for index in track.indexes_between(window.start, window.end):
            if window.event_key not in keys_by_index[index]:
                keys_by_index[index].append(window.event_key)
    return [
        ClipPoint(track.point(index), tuple(sorted(keys)))
        for index, keys in sorted(keys_by_index.items())
    ]


def position_at(track: Track, time: float) -> tuple[float, float, float] | None:
    """Interpolate TRACK's latitude, longitude and barometric altitude at TIME.

    Returns None when TIME is outside the track or either point around it
    has no barometric altitude, as on the ground.
    """
    bracket = track.bracket(time)
    if bracket is None:
        return None
    before, after = track.point(bracket[0]), track.point(bracket[1])
    if before.baro_altitude_ft is None or after.baro_altitude_ft is None:
        return None
    span = after.time - before.time
    share = (time - before.time) / span if span else 0.0
    return (
        before.lat + (after.lat - before.lat) * share,
        before.lon + (after.lon - before.lon) * share,
        before.baro_altitude_ft + (after.baro_altitude_ft - before.baro_altitude_ft) * share,
    )


def distance_nm(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance between two positions, in nautical miles."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    half_dphi = (phi2 - phi1) / 2
    half_dlambda = math.radians(lon2 - lon1) / 2
    a = math.sin(half_dphi) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(half_dlambda) ** 2
    return 2 * EARTH_RADIUS_NM * math.asin(math.sqrt(a))
