"""Read one aircraft's day of track points from a release's trace file.

A trace file is gzipped JSON holding the aircraft's address, the start of
the day as a UNIX time, and one row per reported position. A row lists the
seconds since that start, latitude, longitude, altitude in feet or
"ground", ground speed, track, a bit field of flags, vertical rate, an
object of extra detail or null, the position source, geometric altitude,
geometric vertical rate, indicated airspeed and roll angle. Older readsb
versions stop after the position source.

The object of extra detail holds more of the aircraft's reported state. Most
rows have none, and what one holds depends on the aircraft's equipment, so
each value kept from it is null where the row does not report it. A value is
never taken from an earlier row, since the aircraft did not report it again.

The document's other top-level fields are the aircraft's record from
adsb.lol's aircraft database: registration, ICAO type code, maker and
model, owner or operator, year built and a bit field of database flags.
Each is absent when the database has no value for it.

Every row's time is checked when the file is read. The other fields of a
row, and the aircraft's record, are checked only when a clip uses them,
since most of a day's rows and aircraft lie outside every clip.
"""

from __future__ import annotations

import gzip
import json
import re
import zlib
from bisect import bisect_left, bisect_right
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TypeGuard

ON_GROUND = "ground"
SHORTEST_ROW = 10
DETAIL_INDEX = 8
FLAG_RATE_IS_GEOMETRIC = 4
FLAG_ALTITUDE_IS_GEOMETRIC = 8
SQUAWK = re.compile(r"[0-7]{4}")
"""A Mode A code, four octal digits."""
EMITTER_CATEGORY = re.compile(r"[A-D][0-7]")
"""An ADS-B emitter category, a set letter and a number within the set."""
HIGHEST_NAC_P = 15
"""NACp is a four-bit field. ADS-B defines codes 0 to 11 and reserves 12 to 15, which some
aircraft send anyway, so every value the field can hold is kept as reported."""
YEAR = re.compile(r"[0-9]{4}")
DATABASE_FLAGS = (("military", 1), ("interesting", 2), ("pia", 4), ("ladd", 8))
"""Each database flag's name and bit."""
KNOWN_FLAG_BITS = sum(bit for _, bit in DATABASE_FLAGS)

Row = list[object]


class TraceFormatError(Exception):
    """A trace file cannot be read or a row in it breaks a rule."""


@dataclass(frozen=True, slots=True)
class ReportedState:
    """The values a row's object of extra detail reports, each None where it reports none.

    SQUAWK is the Mode A code as its four octal digits. SELECTED_ALTITUDE_FT
    and SELECTED_HEADING_DEG are what the crew set on the autopilot's control
    panel, and ADS-B does not say whether the heading is true or magnetic.
    ALTIMETER_SETTING_HPA is in hectopascals. NAC_P is the Navigation
    Accuracy Category for position.
    """

    squawk: str | None = None
    emergency: str | None = None
    category: str | None = None
    selected_altitude_ft: int | None = None
    selected_heading_deg: float | None = None
    altimeter_setting_hpa: float | None = None
    autopilot_modes: tuple[str, ...] | None = None
    nac_p: int | None = None


NOT_REPORTED = ReportedState()


@dataclass(frozen=True, slots=True)
class AircraftRecord:
    """What adsb.lol's aircraft database says of one aircraft, each None where it says nothing.

    DATABASE_FLAGS names each flag set, in the order of DATABASE_FLAGS, and
    is empty when the database sets none.
    """

    address: str
    registration: str | None
    aircraft_type: str | None
    type_description: str | None
    owner_operator: str | None
    year_built: int | None
    database_flags: tuple[str, ...] | None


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
    reported: ReportedState = NOT_REPORTED


class Track:
    """One aircraft's rows for the day, in time order, read into points on demand.

    HEADER is the trace document without its rows, holding the aircraft's record.
    """

    def __init__(
        self, header: Mapping[str, object], times: list[float], rows: list[Row], source: str
    ) -> None:
        self.address = str(header["icao"]).lower()
        self.times = times
        self._header = header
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

    def record(self) -> AircraftRecord:
        """Read the aircraft's record from the trace document."""
        return to_record(self.address, self._header, self._source)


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
    header = {name: value for name, value in document.items() if name != "trace"}
    return Track(header, row_times(float(start), rows, source), rows, source)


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
        reported=reported_state(row[DETAIL_INDEX], source),
    )


def to_record(address: str, header: Mapping[str, object], source: str) -> AircraftRecord:
    return AircraftRecord(
        address=address,
        registration=text_or_none(header.get("r"), source, "registration"),
        aircraft_type=text_or_none(header.get("t"), source, "aircraft type"),
        type_description=text_or_none(header.get("desc"), source, "type description"),
        owner_operator=text_or_none(header.get("ownOp"), source, "owner or operator"),
        year_built=year_or_none(header.get("year"), source),
        database_flags=flags_or_none(header.get("dbFlags"), source),
    )


def year_or_none(value: object, source: str) -> int | None:
    """Read a year built, which the database gives as four digits of text."""
    if value is None:
        return None
    if isinstance(value, str) and YEAR.fullmatch(value):
        return int(value)
    raise TraceFormatError(f"{source}: year must be four digits of text or null, got {value!r}")


def flags_or_none(value: object, source: str) -> tuple[str, ...] | None:
    """Name each flag VALUE sets, failing on a bit with no known name."""
    flags = whole_or_none(value, source, "dbFlags")
    if flags is None:
        return None
    if flags < 0 or flags & ~KNOWN_FLAG_BITS:
        raise TraceFormatError(
            f"{source}: dbFlags must set only the bits of "
            f"{', '.join(f'{name} ({bit})' for name, bit in DATABASE_FLAGS)}, got {value!r}"
        )
    return tuple(name for name, bit in DATABASE_FLAGS if flags & bit)


def reported_state(detail: object, source: str) -> ReportedState:
    """Read the values kept from DETAIL, a row's object of extra detail or None."""
    if detail is None:
        return NOT_REPORTED
    if not isinstance(detail, dict):
        raise TraceFormatError(f"{source}: detail must be an object or null, got {detail!r}")
    return ReportedState(
        squawk=matching_text(detail.get("squawk"), SQUAWK, source, "squawk"),
        emergency=text_or_none(detail.get("emergency"), source, "emergency"),
        category=matching_text(detail.get("category"), EMITTER_CATEGORY, source, "category"),
        selected_altitude_ft=whole_or_none(
            detail.get("nav_altitude_mcp"), source, "selected altitude"
        ),
        selected_heading_deg=number_or_none(detail.get("nav_heading"), source, "selected heading"),
        altimeter_setting_hpa=number_or_none(detail.get("nav_qnh"), source, "altimeter setting"),
        autopilot_modes=texts_or_none(detail.get("nav_modes"), source, "autopilot modes"),
        nac_p=nac_p_or_none(detail.get("nac_p"), source),
    )


def value_at(row: Row, index: int) -> object:
    """Return ROW[INDEX], or None past the end of a row from an older readsb."""
    return row[index] if index < len(row) else None


def optional_int(row: Row, index: int, source: str, name: str) -> int | None:
    return whole_or_none(value_at(row, index), source, name)


def optional_float(row: Row, index: int, source: str, name: str) -> float | None:
    return number_or_none(value_at(row, index), source, name)


def optional_str(row: Row, index: int, source: str, name: str) -> str | None:
    return text_or_none(value_at(row, index), source, name)


def whole_or_none(value: object, source: str, name: str) -> int | None:
    if value is None:
        return None
    if is_number(value) and float(value).is_integer():
        return int(value)
    raise TraceFormatError(f"{source}: {name} must be a whole number or null, got {value!r}")


def number_or_none(value: object, source: str, name: str) -> float | None:
    if value is None:
        return None
    if is_number(value):
        return float(value)
    raise TraceFormatError(f"{source}: {name} must be a number or null, got {value!r}")


def text_or_none(value: object, source: str, name: str) -> str | None:
    if value is None or isinstance(value, str):
        return value
    raise TraceFormatError(f"{source}: {name} must be text or null, got {value!r}")


def matching_text(value: object, pattern: re.Pattern[str], source: str, name: str) -> str | None:
    """Return VALUE when it is None or text matching PATTERN whole, failing otherwise."""
    if value is None or (isinstance(value, str) and pattern.fullmatch(value)):
        return value
    raise TraceFormatError(
        f"{source}: {name} must be text matching {pattern.pattern} or null, got {value!r}"
    )


def texts_or_none(value: object, source: str, name: str) -> tuple[str, ...] | None:
    if value is None:
        return None
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return tuple(value)
    raise TraceFormatError(f"{source}: {name} must be a list of text or null, got {value!r}")


def nac_p_or_none(value: object, source: str) -> int | None:
    nac_p = whole_or_none(value, source, "NACp")
    if nac_p is not None and not 0 <= nac_p <= HIGHEST_NAC_P:
        raise TraceFormatError(
            f"{source}: NACp must be a whole number from 0 to {HIGHEST_NAC_P} or null, "
            f"got {value!r}"
        )
    return nac_p


def coordinate(row: Row, index: int, source: str, name: str, limit: float) -> float:
    value = optional_float(row, index, source, name)
    if value is None or not -limit <= value <= limit:
        raise TraceFormatError(
            f"{source}: {name} must be a number from {-limit:g} to {limit:g}, got {row[index]!r}"
        )
    return value


def is_number(value: object) -> TypeGuard[int | float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool)
