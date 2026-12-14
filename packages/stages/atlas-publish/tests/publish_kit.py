"""Hand-written advisory events, clips, aircraft and records for publishing tests."""

from __future__ import annotations

import datetime as dt
import hashlib
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from atlas_parquet.writer import connect, write_rows
from atlas_records.completions import save_completion_record
from atlas_records.manifests import save_manifest
from atlas_schemas.aircraft import AIRCRAFT_COLUMNS, aircraft_key
from atlas_schemas.clips import CLIP_COLUMNS, clips_key
from atlas_schemas.completion import CompletionRecord, release_identity
from atlas_schemas.manifest import ReleaseAsset, SourceManifest, SourceStatus
from atlas_schemas.ra_events import RA_EVENT_COLUMNS, ra_events_key
from atlas_schemas.ra_messages import RA_MESSAGE_COLUMNS, ra_messages_key
from atlas_storage.store import ObjectStore

DATE = dt.date(2026, 11, 29)
MIDNIGHT = 1795910400.0
EXTRACTED_AT = dt.datetime(2026, 11, 30, 6, 30, tzinfo=dt.UTC)
EVENTS_BUILT_AT = dt.datetime(2026, 11, 30, 6, 40, tzinfo=dt.UTC)
RELEASE_TAG = "v2026.11.29-planes-readsb-prod-0"
RA_CONFIG = b"# the config the advisory stage ran with\n"
PUBLISH_CONFIG = b"# the config publishing runs with\n"
RA_CONFIG_SHA256 = hashlib.sha256(RA_CONFIG).hexdigest()
PUBLISH_CONFIG_SHA256 = hashlib.sha256(PUBLISH_CONFIG).hexdigest()


def event_key(address: str, seconds: float = 7114.2) -> str:
    clock = dt.datetime.fromtimestamp(MIDNIGHT + seconds, dt.UTC)
    return f"{DATE}:{address}:{clock.strftime('%H:%M:%S')}.{clock.microsecond // 100_000}"


def point(address: str, keys: Sequence[str], seconds: float) -> dict[str, object]:
    """Return one clip point of ADDRESS, SECONDS after midnight, serving the events KEYS."""
    return {
        "date": DATE.isoformat(),
        "address": address,
        "event_keys": list(keys),
        "time": MIDNIGHT + seconds,
        "lat": 35.5,
        "lon": -81.0,
        "baro_altitude_ft": 7000,
        "source_release": RELEASE_TAG,
        "config_sha256": RA_CONFIG_SHA256,
    }


def track(address: str, keys: Sequence[str], count: int) -> list[dict[str, object]]:
    """Return COUNT points of ADDRESS a second apart, serving the events KEYS."""
    return [point(address, keys, 7000.0 + second) for second in range(count)]


def aircraft(address: str) -> dict[str, object]:
    """Return the record of ADDRESS, as extraction keeps it."""
    return {
        "date": DATE.isoformat(),
        "address": address,
        "registration": f"N{address[-3:].upper()}",
        "aircraft_type": "CRJ9",
        "database_flags": [],
        "source_release": RELEASE_TAG,
        "config_sha256": RA_CONFIG_SHA256,
    }


def save_aircraft_file(
    store: ObjectStore, records: Sequence[Mapping[str, object]], scratch: Path
) -> None:
    """Store RECORDS as DATE's aircraft file, as extraction leaves it."""
    path = scratch / "kit-aircraft.parquet"
    with connect(256, scratch / "spill") as connection:
        write_rows(connection, records, AIRCRAFT_COLUMNS, path)
    store.put(aircraft_key(DATE), path.read_bytes())


def write_event_file(path: Path, keys: Iterable[str], scratch: Path) -> None:
    rows = [
        {"date": DATE.isoformat(), "event_key": key, "config_sha256": RA_CONFIG_SHA256}
        for key in keys
    ]
    with connect(256, scratch / "spill") as connection:
        write_rows(connection, rows, RA_EVENT_COLUMNS, path)


def write_message_file(path: Path, keys: Iterable[str], scratch: Path) -> None:
    """Write one message for each event of KEYS."""
    rows = [
        {
            "date": DATE.isoformat(),
            "event_key": key,
            "advisory": "Climb",
            "config_sha256": RA_CONFIG_SHA256,
        }
        for key in keys
    ]
    with connect(256, scratch / "spill") as connection:
        write_rows(connection, rows, RA_MESSAGE_COLUMNS, path)


def write_clip_file(path: Path, points: Sequence[Mapping[str, object]], scratch: Path) -> None:
    with connect(256, scratch / "spill") as connection:
        write_rows(connection, points, CLIP_COLUMNS, path)


def ok_manifest() -> SourceManifest:
    return SourceManifest(
        date=DATE,
        status=SourceStatus.OK,
        fetched_at=dt.datetime(2026, 11, 30, 6, 0, tzinfo=dt.UTC),
        allowed_instances=("readsb-prod-0", "readsb-staging-0"),
        config_sha256="0" * 64,
        pipeline_version="0.1.0",
        repository="adsblol/globe_history_2026",
        release_tag=RELEASE_TAG,
        instance="readsb-prod-0",
        assets=(ReleaseAsset(name=f"{RELEASE_TAG}.tar", size=3_300_000_000, sha256=None),),
    )


def save_record(store: ObjectStore, stage: str, completed_at: dt.datetime) -> None:
    release = release_identity(ok_manifest())
    assert release is not None
    record = CompletionRecord(
        stage=stage,
        date=DATE,
        completed_at=completed_at,
        release=release,
        config_sha256="c" * 64,
        pipeline_version="0.1.0",
    )
    save_completion_record(store, record)


def save_advisory_outputs(
    store: ObjectStore,
    keys: Iterable[str],
    points: Sequence[Mapping[str, object]],
    scratch: Path,
) -> None:
    """Store DATE's manifest, extraction and advisory events as the earlier stages leave them.

    The aircraft file holds a record for each aircraft POINTS hold.
    """
    keys = list(keys)
    scratch.mkdir(parents=True, exist_ok=True)
    save_manifest(store, ok_manifest())
    write_clip_file(scratch / "kit-clips.parquet", points, scratch)
    store.put(clips_key(DATE), (scratch / "kit-clips.parquet").read_bytes())
    addresses = sorted({str(clip_point["address"]) for clip_point in points})
    save_aircraft_file(store, [aircraft(address) for address in addresses], scratch)
    write_event_file(scratch / "kit-events.parquet", keys, scratch)
    store.put(ra_events_key(DATE), (scratch / "kit-events.parquet").read_bytes())
    write_message_file(scratch / "kit-messages.parquet", keys, scratch)
    store.put(ra_messages_key(DATE), (scratch / "kit-messages.parquet").read_bytes())
    store.put(f"configs/{RA_CONFIG_SHA256}.toml", RA_CONFIG)
    store.put(f"configs/{PUBLISH_CONFIG_SHA256}.toml", PUBLISH_CONFIG)
    save_record(store, "extract", EXTRACTED_AT)
    save_record(store, "ra", EVENTS_BUILT_AT)


def save_gap_manifest(store: ObjectStore, date: dt.date, status: SourceStatus) -> None:
    """Store a missing or failed manifest for DATE, as fetch records a date it cannot use."""
    error = "no usable release" if status is SourceStatus.FAILED else None
    manifest = ok_manifest().model_copy(
        update={
            "date": date,
            "status": status,
            "repository": None,
            "release_tag": None,
            "instance": None,
            "assets": (),
            "error": error,
        }
    )
    save_manifest(store, SourceManifest.model_validate(manifest.model_dump()))
