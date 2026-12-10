"""Read the advisory messages in a release's acas/acas.json.gz file.

Each line is one JSON object, the aircraft's state as readsb knew it when
the advisory arrived, with the decoded advisory under acas_ra. Only the
fields later steps use are read, and each is checked here.
"""

from __future__ import annotations

import gzip
import zlib
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from atlas_schemas.errors import SchemaError, describe_validation_error

ON_GROUND = "ground"
UTC_TIME_START = len("2026-11-29 ")

Address = Annotated[str, Field(pattern=r"^~?[0-9a-f]{6}$")]
ThreatAddress = Annotated[str, Field(pattern=r"^[0-9a-f]{6}$")]


class AdvisoryFormatError(SchemaError):
    """An advisory file cannot be read or a message in it breaks a rule."""


class RawAdvisory(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    utc: str = Field(pattern=r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d$")
    unix_timestamp: float
    advisory: str
    advisory_complement: str
    threat_identity: str = Field(alias="TTI", pattern=r"^[01]{2}$")
    threat_id_hex: ThreatAddress | None = None


class RawMessage(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    address: Address = Field(alias="hex")
    source_type: str = Field(alias="type")
    flight: str | None = None
    aircraft_type: str | None = Field(default=None, alias="t")
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    alt_baro: int | Literal["ground"] | None = None
    baro_rate: int | None = None
    acas_ra: RawAdvisory


@dataclass(frozen=True)
class AdvisoryMessage:
    """One advisory as an aircraft broadcast it, with that aircraft's state at the time.

    TIME is UNIX seconds and UTC the source's own text for the same moment.
    THREAT is the intruder's address, given only when the intruder is a
    Mode S aircraft. Position, altitude and rate are None when the source
    has none, and ALTITUDE_FT is None while the aircraft is on the ground.
    """

    address: str
    time: float
    utc: str
    advisory: str
    complement: str
    threat_identity: str
    threat: str | None
    callsign: str | None
    aircraft_type: str | None
    source_type: str
    lat: float | None
    lon: float | None
    altitude_ft: int | None
    on_ground: bool
    baro_rate: int | None

    @property
    def utc_time(self) -> str:
        """Return the time of day of UTC, such as 01:58:34.2."""
        return self.utc[UTC_TIME_START:]


def parse_advisory_file(raw: bytes, source: str) -> list[AdvisoryMessage]:
    """Read every message of a gzipped advisory file, naming SOURCE and the line in any error."""
    try:
        text = gzip.decompress(raw)
    except (OSError, EOFError, zlib.error) as error:
        raise AdvisoryFormatError(f"{source} is not a gzip file: {error}") from error
    messages = []
    for number, line in enumerate(text.splitlines(), start=1):
        if line.strip():
            messages.append(parse_line(line, f"{source} line {number}"))
    return messages


def parse_line(line: bytes, source: str) -> AdvisoryMessage:
    try:
        raw = RawMessage.model_validate_json(line)
    except ValidationError as error:
        raise AdvisoryFormatError(describe_validation_error(source, error)) from error
    return to_message(raw)


def to_message(raw: RawMessage) -> AdvisoryMessage:
    advisory = raw.acas_ra
    on_ground = raw.alt_baro == ON_GROUND
    return AdvisoryMessage(
        address=raw.address,
        time=advisory.unix_timestamp,
        utc=advisory.utc,
        advisory=advisory.advisory.strip(),
        complement=advisory.advisory_complement.strip(),
        threat_identity=advisory.threat_identity,
        threat=advisory.threat_id_hex,
        callsign=(raw.flight or "").strip() or None,
        aircraft_type=raw.aircraft_type,
        source_type=raw.source_type,
        lat=raw.lat,
        lon=raw.lon,
        altitude_ft=None if on_ground or raw.alt_baro is None else int(raw.alt_baro),
        on_ground=on_ground,
        baro_rate=raw.baro_rate,
    )
