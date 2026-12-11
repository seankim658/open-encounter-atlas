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
from atlas_records.completions import save_completion_record
from atlas_records.manifests import save_manifest
from atlas_schemas.clips import CLIP_COLUMNS, clips_key
from atlas_schemas.completion import CompletionRecord, release_identity
from atlas_schemas.config import RaConfig
from atlas_schemas.manifest import ReleaseAsset, SourceManifest, SourceStatus
from atlas_schemas.provenance import Provenance
from atlas_schemas.raw_advisories import ADVISORY_FILE_NAME, raw_advisory_key
from atlas_storage.store import ObjectStore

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


def real_advisory_file() -> bytes:
    """Return the real advisory messages of seven aircraft on DATE, as fixtures/README.md lists."""
    return (FIXTURES / "acas-2026-11-29.json.gz").read_bytes()


def ok_manifest(size: int = 3_300_000_000) -> SourceManifest:
    tag = "v2026.11.29-planes-readsb-prod-0"
    return SourceManifest(
        date=DATE,
        status=SourceStatus.OK,
        fetched_at=dt.datetime(2026, 11, 30, 6, 0, tzinfo=dt.UTC),
        allowed_instances=("readsb-prod-0", "readsb-staging-0"),
        config_sha256="0" * 64,
        pipeline_version="0.1.0",
        repository="adsblol/globe_history_2026",
        release_tag=tag,
        instance="readsb-prod-0",
        assets=(ReleaseAsset(name=f"{tag}.tar", size=size, sha256=None),),
    )


def save_extraction(
    store: ObjectStore,
    advisory: bytes,
    points: Sequence[Mapping[str, object]],
    scratch: Path,
) -> SourceManifest:
    """Store DATE's manifest and what extraction keeps for it, and return the manifest."""
    manifest = ok_manifest()
    save_manifest(store, manifest)
    store.put(raw_advisory_key(DATE, ADVISORY_FILE_NAME), advisory)
    clip_file = scratch / "extracted-clips.parquet"
    write_clip_file(clip_file, points)
    store.put(clips_key(DATE), clip_file.read_bytes())
    release = release_identity(manifest)
    assert release is not None
    record = CompletionRecord(
        stage="extract",
        date=DATE,
        completed_at=dt.datetime(2026, 11, 30, 6, 30, tzinfo=dt.UTC),
        release=release,
        config_sha256="c" * 64,
        pipeline_version="0.1.0",
    )
    save_completion_record(store, record)
    return manifest
