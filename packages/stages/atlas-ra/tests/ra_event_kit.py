"""Hand-written advisory messages and clip files for advisory stage tests."""

from __future__ import annotations

import datetime as dt
import gzip
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import duckdb

from atlas_advisory.events import AdvisoryEvent, group_events
from atlas_advisory.messages import parse_advisory_file
from atlas_schemas.clips import CLIP_COLUMNS

DATE = dt.date(2026, 11, 29)
MIDNIGHT = 1795910400.0
GAP_SECONDS = 60.0
CHARLOTTE = (35.52, -80.99)


def raw_message(
    address: str,
    seconds: float,
    *,
    advisory: str = "Climb",
    threat: str | None = None,
    position: tuple[float, float] | None = CHARLOTTE,
    altitude: int | str = 6600,
) -> dict[str, Any]:
    """Return one advisory message as the archive writes it, SECONDS after midnight."""
    clock = dt.datetime.fromtimestamp(MIDNIGHT + seconds, dt.UTC)
    acas: dict[str, Any] = {
        "utc": clock.strftime("%Y-%m-%d %H:%M:%S.") + str(clock.microsecond // 100_000),
        "unix_timestamp": MIDNIGHT + seconds,
        "advisory": advisory,
        "advisory_complement": "",
        "TTI": "01" if threat else "00",
    }
    if threat:
        acas["threat_id_hex"] = threat
    message: dict[str, Any] = {"hex": address, "type": "adsb_icao", "alt_baro": altitude}
    if position:
        message["lat"], message["lon"] = position
    message["acas_ra"] = acas
    return message


def advisory_file(messages: Sequence[dict[str, Any]]) -> bytes:
    lines = b"".join(json.dumps(message).encode() + b"\n" for message in messages)
    return gzip.compress(lines, mtime=0)


def events_of(messages: Sequence[dict[str, Any]]) -> list[AdvisoryEvent]:
    parsed = parse_advisory_file(advisory_file(messages), "test")
    return group_events(parsed, DATE, GAP_SECONDS)


def write_clip_file(path: Path, points: Sequence[tuple[str, Sequence[str]]]) -> None:
    """Write a clip file with one point per ADDRESS and EVENT_KEYS pair, its other columns null."""
    columns = ", ".join(f"{name} {kind}" for name, kind in CLIP_COLUMNS)
    with duckdb.connect() as connection:
        connection.execute(f"CREATE TABLE clips ({columns})")
        for second, (address, keys) in enumerate(points):
            connection.execute(
                "INSERT INTO clips (address, event_keys, time) VALUES (?, ?, ?)",
                [address, list(keys), MIDNIGHT + second],
            )
        connection.execute(f"COPY clips TO '{path}' (FORMAT parquet)")
