"""Hand-written advisory messages and clip files for advisory stage tests."""

from __future__ import annotations

import datetime as dt
import gzip
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import duckdb

from atlas_advisory.events import AdvisoryEvent, group_events
from atlas_advisory.messages import parse_advisory_file
from atlas_schemas.clips import CLIP_COLUMNS
from atlas_schemas.config import RaConfig
from atlas_schemas.provenance import Provenance

FIXTURES = Path(__file__).parent / "fixtures"
DATE = dt.date(2026, 11, 29)
MIDNIGHT = 1795910400.0
GAP_SECONDS = 60.0
RA_SETTINGS = RaConfig(
    pair_window_seconds=120,
    cpa_step_seconds=1,
    cpa_max_gap_seconds=30,
    rate_offset_seconds=15,
    rate_tolerance_seconds=5,
)
PROVENANCE = Provenance(
    date=DATE,
    repository="adsblol/globe_history_2026",
    release_tag="v2026.11.29-planes-readsb-prod-0",
    config_sha256="c" * 64,
    pipeline_version="0.1.0+abc1234",
)
CHARLOTTE = (35.52, -80.99)
CRJ_KEY = "2026-11-29:a71aa5:01:58:34.2"
ERJ_KEY = "2026-11-29:a8c6e8:01:58:34.5"


def raw_message(
    address: str,
    seconds: float,
    *,
    advisory: str = "Climb",
    threat: str | None = None,
    position: tuple[float, float] | None = CHARLOTTE,
    altitude: int | str = 6600,
    **fields: Any,
) -> dict[str, Any]:
    """Return one advisory message as the archive writes it, SECONDS after midnight.

    FIELDS adds or replaces top-level fields, such as `flight` or `t`.
    """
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
    return message | fields


def advisory_file(messages: Sequence[dict[str, Any]]) -> bytes:
    lines = b"".join(json.dumps(message).encode() + b"\n" for message in messages)
    return gzip.compress(lines, mtime=0)


def events_of(messages: Sequence[dict[str, Any]]) -> list[AdvisoryEvent]:
    parsed = parse_advisory_file(advisory_file(messages), "test")
    return group_events(parsed, DATE, GAP_SECONDS)


def write_clip_file(path: Path, points: Sequence[Mapping[str, object]]) -> None:
    """Write a clip file holding POINTS, each giving some columns by name, the rest null."""
    names = ", ".join(f"{name} {kind}" for name, kind in CLIP_COLUMNS)
    with duckdb.connect() as connection:
        connection.execute(f"CREATE TABLE clips ({names})")
        for point in points:
            columns = ", ".join(point)
            places = ", ".join("?" for _ in point)
            connection.execute(
                f"INSERT INTO clips ({columns}) VALUES ({places})",  # noqa: S608
                list(point.values()),
            )
        connection.execute(f"COPY clips TO '{path}' (FORMAT parquet)")


def charlotte_points() -> list[dict[str, object]]:
    """Return the real clip points of the Charlotte encounter, as extraction keeps them."""
    rows = json.loads((FIXTURES / "charlotte_clips.json").read_text())
    names = ("address", "event_keys", "time", "lat", "lon", "baro_altitude_ft", "baro_rate_fpm")
    return [dict(zip(names, row, strict=True)) for row in rows]
