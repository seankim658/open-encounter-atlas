"""Read one aircraft's day of track points from a release's trace file.

A trace file is gzipped JSON holding the aircraft's address, the start of
the day as a UNIX time, and one row per reported position. A row lists the
seconds since that start, latitude, longitude, altitude in feet or
"ground", ground speed, track, a bit field of flags, vertical rate, an
object of extra detail or null, the position source, geometric altitude,
geometric vertical rate, indicated airspeed and roll angle. Older readsb
versions stop after the position source.

Every row's time is checked when the file is read. The other fields of a
row are checked only when a clip uses it, since most of a day's rows lie
outside every clip.
"""

from __future__ import annotations

import gzip
import json
import zlib
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from typing import TypeGuard

ON_GROUND = "ground"
SHORTEST_ROW = 10
FLAG_RATE_IS_GEOMETRIC = 4
FLAG_ALTITUDE_IS_GEOMETRIC = 8

Row = list[object]


class TraceFormatError(Exception):
    """A trace file cannot be read or a row in it breaks a rule."""


@dataclass(frozen=True, slots=True)
class TrackPoint:
    """One reported position, with the values readsb gives for it.

    BARO_ALTITUDE_FT and BARO_RATE are None when readsb reports the
    geometric value in their place, and BARO_ALTITUDE_FT is None on the
    ground.
    """

    address: str
    time: float
    lat: float
    lon: float
    baro_altitude_ft: int | None
    on_ground: bool
    geom_altitude_ft: int | None
    ground_speed_kt: float | None
    track_deg: float | None
    baro_rate: int | None
    source: str | None


class Track:
    """One aircraft's rows for the day, in time order, read into points on demand."""

    def __init__(self, address: str, times: list[float], rows: list[Row], source: str) -> None:
        self.address = address
        self.times = times
        self._rows = rows
        self._source = source

    def indexes_between(self, start: float, end: float) -> range:
        """Return the indexes of the rows timed from START to END, both included."""
        return range(bisect_left(self.times, start), bisect_right(self.times, end))

    def bracket(self, time: float) -> tuple[int, int] | None:
        """Return the indexes of the rows either side of TIME, or None outside the track."""
        after = bisect_left(self.times, time)
        if after == len(self.times):
            return None
        if self.times[after] == time:
            return after, after
        return (after - 1, after) if after > 0 else None

    def point(self, index: int) -> TrackPoint:
        return to_point(
            self.address, self.times[index], self._rows[index], f"{self._source} row {index + 1}"
        )


def parse_trace_file(raw: bytes, source: str) -> Track:
    """Read a gzipped trace file, naming SOURCE in any error."""
    try:
        document = json.loads(gzip.decompress(raw))
    except (OSError, EOFError, zlib.error, ValueError) as error:
        raise TraceFormatError(f"{source} is not gzipped JSON: {error}") from error
    if not isinstance(document, dict):
        raise TraceFormatError(f"{source}: the document must be an object")
    address = document.get("icao")
    start = document.get("timestamp")
    rows = document.get("trace")
    if not isinstance(address, str) or not address:
        raise TraceFormatError(f"{source}: icao must be an address, got {address!r}")
    if not is_number(start):
        raise TraceFormatError(f"{source}: timestamp must be a number, got {start!r}")
    if not isinstance(rows, list):
        raise TraceFormatError(f"{source}: trace must be a list of rows")
    return Track(address.lower(), row_times(float(start), rows, source), rows, source)


def row_times(start: float, rows: list[Row], source: str) -> list[float]:
    """Return each row's UNIX time, refusing rows that are malformed or out of order."""
    times: list[float] = []
    for number, row in enumerate(rows, start=1):
        if not isinstance(row, list) or len(row) < SHORTEST_ROW:
            raise TraceFormatError(
                f"{source} row {number}: must be a list of at least {SHORTEST_ROW} values"
            )
        offset = row[0]
        if not is_number(offset):
            raise TraceFormatError(
                f"{source} row {number}: time offset must be a number, got {offset!r}"
            )
        time = start + float(offset)
        if times and time < times[-1]:
            raise TraceFormatError(
                f"{source} row {number}: time {offset} is earlier than the row before"
            )
        times.append(time)
    return times


def to_point(address: str, time: float, row: Row, source: str) -> TrackPoint:
    flags = optional_int(row, 6, source, "flags") or 0
    on_ground = row[3] == ON_GROUND
    altitude_is_baro = not on_ground and not flags & FLAG_ALTITUDE_IS_GEOMETRIC
    rate_is_baro = not flags & FLAG_RATE_IS_GEOMETRIC
    return TrackPoint(
        address=address,
        time=time,
        lat=coordinate(row, 1, source, "latitude", 90),
        lon=coordinate(row, 2, source, "longitude", 180),
        baro_altitude_ft=optional_int(row, 3, source, "altitude") if altitude_is_baro else None,
        on_ground=on_ground,
        geom_altitude_ft=optional_int(row, 10, source, "geometric altitude"),
        ground_speed_kt=optional_float(row, 4, source, "ground speed"),
        track_deg=optional_float(row, 5, source, "track"),
        baro_rate=optional_int(row, 7, source, "vertical rate") if rate_is_baro else None,
        source=optional_str(row, 9, source, "position source"),
    )


def value_at(row: Row, index: int) -> object:
    """Return ROW[INDEX], or None past the end of a row from an older readsb."""
    return row[index] if index < len(row) else None


def optional_int(row: Row, index: int, source: str, name: str) -> int | None:
    value = value_at(row, index)
    if value is None:
        return None
    if is_number(value) and float(value).is_integer():
        return int(value)
    raise TraceFormatError(f"{source}: {name} must be a whole number or null, got {value!r}")


def optional_float(row: Row, index: int, source: str, name: str) -> float | None:
    value = value_at(row, index)
    if value is None:
        return None
    if is_number(value):
        return float(value)
    raise TraceFormatError(f"{source}: {name} must be a number or null, got {value!r}")


def optional_str(row: Row, index: int, source: str, name: str) -> str | None:
    value = value_at(row, index)
    if value is None or isinstance(value, str):
        return value
    raise TraceFormatError(f"{source}: {name} must be text or null, got {value!r}")


def coordinate(row: Row, index: int, source: str, name: str, limit: float) -> float:
    value = optional_float(row, index, source, name)
    if value is None or not -limit <= value <= limit:
        raise TraceFormatError(
            f"{source}: {name} must be a number from {-limit:g} to {limit:g}, got {row[index]!r}"
        )
    return value


def is_number(value: object) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool)
