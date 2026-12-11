"""Read the clip points of each event's aircraft, as tracks and as vertical rates.

Tracks hold only points with a barometric altitude, since closest
approaches compare barometric altitudes. A point readsb gave a geometric
altitude for, or one on the ground, leaves a longer gap between the points
around it. Rates hold only points with a barometric vertical rate.
"""

from __future__ import annotations

import bisect
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import duckdb

POINTS_TABLE = "clip_points"


@dataclass(frozen=True, slots=True)
class TrackSample:
    time: float
    lat: float
    lon: float
    altitude_ft: float


@dataclass(frozen=True, slots=True)
class RateSample:
    time: float
    rate_fpm: int


@dataclass(frozen=True, slots=True)
class Fix:
    """An aircraft's position at a moment, and the time between the points it lies between."""

    lat: float
    lon: float
    altitude_ft: float
    gap_s: float


class ClipTrack:
    """One aircraft's samples around one event, in time order."""

    def __init__(self, samples: Sequence[TrackSample]) -> None:
        if not samples:
            raise ValueError("a clip track needs at least one sample")
        self._samples = tuple(samples)
        self._times = [sample.time for sample in samples]

    @property
    def start(self) -> float:
        return self._times[0]

    @property
    def end(self) -> float:
        return self._times[-1]

    def at(self, time: float) -> Fix | None:
        """Interpolate the position at TIME, or return None outside the track."""
        after = bisect.bisect_left(self._times, time)
        if after == len(self._times):
            return None
        if self._times[after] == time:
            sample = self._samples[after]
            return Fix(sample.lat, sample.lon, sample.altitude_ft, 0.0)
        if after == 0:
            return None
        return interpolate(self._samples[after - 1], self._samples[after], time)


def interpolate(before: TrackSample, after: TrackSample, time: float) -> Fix:
    span = after.time - before.time
    share = (time - before.time) / span
    return Fix(
        lat=before.lat + (after.lat - before.lat) * share,
        lon=before.lon + (after.lon - before.lon) * share,
        altitude_ft=before.altitude_ft + (after.altitude_ft - before.altitude_ft) * share,
        gap_s=span,
    )


class ClipPoints:
    """A date's clip points, loaded once and read by event.

    The points fill a table of CONNECTION, so a connection holds one date's points.
    """

    def __init__(self, connection: duckdb.DuckDBPyConnection, clip_file: Path) -> None:
        self._connection = connection
        points = connection.read_parquet(str(clip_file))
        points.filter("baro_altitude_ft IS NOT NULL OR baro_rate_fpm IS NOT NULL").project(
            "address, event_keys, time, lat, lon, baro_altitude_ft, baro_rate_fpm"
        ).create(POINTS_TABLE)

    def tracks_for(self, event_key: str) -> dict[str, ClipTrack]:
        """Return, by address, the track of every aircraft clipped for EVENT_KEY."""
        rows = self._connection.execute(
            f"SELECT address, time, lat, lon, baro_altitude_ft FROM {POINTS_TABLE} "  # noqa: S608
            "WHERE list_contains(event_keys, ?) AND baro_altitude_ft IS NOT NULL "
            "ORDER BY address, time",
            [event_key],
        ).fetchall()
        samples: defaultdict[str, list[TrackSample]] = defaultdict(list)
        for address, time, lat, lon, altitude in rows:
            samples[address].append(TrackSample(time, lat, lon, altitude))
        return {address: ClipTrack(points) for address, points in samples.items()}

    def rates_for(self, event_key: str, address: str) -> list[RateSample]:
        """Return ADDRESS's barometric vertical rates clipped for EVENT_KEY, in time order."""
        rows = self._connection.execute(
            f"SELECT time, baro_rate_fpm FROM {POINTS_TABLE} "  # noqa: S608
            "WHERE list_contains(event_keys, ?) AND address = ? AND baro_rate_fpm IS NOT NULL "
            "ORDER BY time",
            [event_key, address],
        ).fetchall()
        return [RateSample(time, rate) for time, rate in rows]
