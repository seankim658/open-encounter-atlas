"""Build the published files the site's tests read, with the pipeline's own code.

The advisory stage and publish run on the repository's recorded 2026-11-29
advisory messages and the Charlotte encounter's clip points, as a nightly run
would, and the release is copied into `published/`. The site's tests then
read exactly the files the pipeline writes, under the published layout.

That date's clip file is small enough for one row group, so `row-groups/`
holds a clip file in several, written by publish's own clip writer at the
smallest row group size it allows. Its points are the Charlotte points
copied under several event keys, so some events span two row groups.

Provenance and run times are fixed, so the same code and fixtures always give
the same files. A test fails when the committed files differ from a fresh
build, so rerun this after any change to the published files.

uv run python scripts/build_site_fixtures.py [FIXTURES_DIR]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import tempfile
from pathlib import Path

from atlas_geometry.region import load_region
from atlas_parquet.writer import connect, write_rows
from atlas_publish.builder import DateBuilder as PublishBuilder
from atlas_publish.builder import PublishContext
from atlas_publish.clip_file import check_published_clips, write_published_clips
from atlas_publish.release import Finisher
from atlas_ra.builder import DateBuilder as RaBuilder
from atlas_ra.builder import RaContext
from atlas_records.completions import save_completion_record
from atlas_records.configs import keep_detection_config
from atlas_records.manifests import save_manifest
from atlas_schemas.clips import CLIP_COLUMNS, clips_key
from atlas_schemas.completion import CompletionRecord, release_identity
from atlas_schemas.config import ROW_GROUP_STEP, LoadedConfig, load_detection_config
from atlas_schemas.manifest import ReleaseAsset, SourceManifest, SourceStatus
from atlas_schemas.published import FileKind, Layer, published_path
from atlas_schemas.raw_advisories import ADVISORY_FILE_NAME, raw_advisory_key
from atlas_storage.local import LocalStore
from atlas_storage.routing import SplitStore
from atlas_storage.store import ObjectStore

ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = ROOT / "config" / "detection.toml"
FIXTURES = ROOT / "packages" / "stages" / "atlas-ra" / "tests" / "fixtures"
DEFAULT_OUTPUT = ROOT / "site" / "fixtures"
DATE = dt.date(2026, 11, 29)
PIPELINE_VERSION = "0.0.0+fixture"
REPOSITORY = "adsblol/globe_history_2026"
RELEASE_TAG = "v2026.11.29-planes-readsb-prod-0"
FETCHED = dt.datetime(2026, 11, 30, 6, 0, tzinfo=dt.UTC)
EXTRACTED = dt.datetime(2026, 11, 30, 6, 15, tzinfo=dt.UTC)
BUILT = dt.datetime(2026, 11, 30, 6, 16, tzinfo=dt.UTC)
PUBLISHED = dt.datetime(2026, 11, 30, 6, 17, tzinfo=dt.UTC)
CLIP_FIELDS = ("address", "event_keys", "time", "lat", "lon", "baro_altitude_ft", "baro_rate_fpm")
ROW_GROUP_COPIES = 4
"""How many times the row-group clip file holds the Charlotte points, each under its own keys."""


def build_site_fixtures(output: Path) -> None:
    """Replace the published and row-group fixtures under OUTPUT with fresh builds."""
    build_published(output / "published")
    build_row_groups(output / "row-groups")


def build_published(output: Path) -> None:
    """Replace OUTPUT with the recorded date's public files, released as a nightly run would."""
    if output.exists():
        shutil.rmtree(output)
    with tempfile.TemporaryDirectory() as work:
        scratch = Path(work)
        private = LocalStore(scratch / "private")
        store = SplitStore(private, LocalStore(output))
        loaded = keep_detection_config(private, CONFIG_FILE)
        save_extraction(private, loaded, scratch)
        RaBuilder(private, ra_context(loaded)).build(DATE, fresh(scratch / "ra"), BUILT)
        publish = PublishBuilder(private, publish_context(loaded))
        publish.build(DATE, fresh(scratch / "publish"), PUBLISHED)
        Finisher(store, frozenset({Layer.RA})).finish(PUBLISHED)


def build_row_groups(output: Path) -> None:
    """Replace OUTPUT with a published clip file of several row groups, under its published path."""
    if output.exists():
        shutil.rmtree(output)
    path = output / published_path(Layer.RA, FileKind.CLIPS, DATE)
    path.parent.mkdir(parents=True)
    loaded = load_detection_config(CONFIG_FILE)
    rows = copied_clip_rows(clip_rows(loaded.sha256), ROW_GROUP_COPIES)
    with tempfile.TemporaryDirectory() as work:
        scratch = Path(work)
        clip_file = scratch / "clips.parquet"
        event_file = scratch / "events.parquet"
        with connect(400, scratch / "spill") as connection:
            write_rows(connection, rows, CLIP_COLUMNS, clip_file)
            event_keys = sorted({key for row in rows for key in row_event_keys(row)})
            connection.execute(
                "COPY (SELECT unnest(?::VARCHAR[]) AS event_key) TO "
                f"'{event_file}' (FORMAT parquet)",
                [event_keys],
            )
            write_published_clips(connection, (clip_file, event_file), path, ROW_GROUP_STEP)
            facts = check_published_clips(connection, path, ROW_GROUP_STEP)
    if facts.row_groups < 3:
        raise ValueError(f"{path} must hold at least 3 row groups, but holds {facts.row_groups}")


def copied_clip_rows(rows: list[dict[str, object]], copies: int) -> list[dict[str, object]]:
    """Return ROWS repeated COPIES times, each copy serving its own event keys.

    Copy n moves each key's time n hours later, so the keys stay in the
    published form and sort apart from each other.
    """
    copied = []
    for copy in range(copies):
        for row in rows:
            keys = [shifted_event_key(key, copy) for key in row_event_keys(row)]
            copied.append(row | {"event_keys": keys})
    return copied


def shifted_event_key(event_key: str, hours: int) -> str:
    """Return EVENT_KEY with its time HOURS later, so 01:58:34.2 two hours on is 03:58:34.2."""
    date, address, hour, rest = event_key.split(":", 3)
    return f"{date}:{address}:{int(hour) + hours:02d}:{rest}"


def row_event_keys(row: dict[str, object]) -> list[str]:
    keys = row["event_keys"]
    if not isinstance(keys, list) or not all(isinstance(key, str) for key in keys):
        raise TypeError(f"a clip row's event_keys must be a list of text, got {keys!r}")
    return keys


def save_extraction(store: ObjectStore, loaded: LoadedConfig, scratch: Path) -> None:
    """Store the date's manifest, advisory file and clips as extraction leaves them."""
    manifest = source_manifest()
    save_manifest(store, manifest)
    advisory = (FIXTURES / "acas-2026-11-29.json.gz").read_bytes()
    store.put(raw_advisory_key(DATE, ADVISORY_FILE_NAME), advisory)
    clip_file = scratch / "clips.parquet"
    with connect(400, scratch / "spill") as connection:
        write_rows(connection, clip_rows(loaded.sha256), CLIP_COLUMNS, clip_file)
    store.put(clips_key(DATE), clip_file.read_bytes())
    release = release_identity(manifest)
    if release is None:
        raise ValueError(f"the fixture manifest for {DATE} must name a release")
    record = CompletionRecord(
        stage="extract",
        date=DATE,
        completed_at=EXTRACTED,
        release=release,
        config_sha256=loaded.sha256,
        pipeline_version=PIPELINE_VERSION,
    )
    save_completion_record(store, record)


def clip_rows(config_sha256: str) -> list[dict[str, object]]:
    """Return the Charlotte clip points as rows of the clip file extraction writes.

    The recorded points carry no ground flag, which extraction always writes.
    readsb reports an aircraft on the ground in place of its barometric
    altitude, so a point with an altitude is airborne.
    """
    recorded = json.loads((FIXTURES / "charlotte_clips.json").read_text())
    provenance = {
        "date": DATE.isoformat(),
        "source_repository": REPOSITORY,
        "source_release": RELEASE_TAG,
        "config_sha256": config_sha256,
        "pipeline_version": PIPELINE_VERSION,
    }
    rows = []
    for values in recorded:
        row = dict(zip(CLIP_FIELDS, values, strict=True))
        if row["baro_altitude_ft"] is None:
            raise ValueError(
                f"a recorded clip point must have a barometric altitude to be known airborne, "
                f"but {row['address']} at {row['time']} has none"
            )
        rows.append(row | {"on_ground": False} | provenance)
    return rows


def source_manifest() -> SourceManifest:
    return SourceManifest(
        date=DATE,
        status=SourceStatus.OK,
        fetched_at=FETCHED,
        allowed_instances=("readsb-prod-0", "readsb-staging-0"),
        config_sha256="0" * 64,
        pipeline_version=PIPELINE_VERSION,
        repository=REPOSITORY,
        release_tag=RELEASE_TAG,
        instance="readsb-prod-0",
        assets=(ReleaseAsset(name=f"{RELEASE_TAG}.tar", size=3_300_000_000, sha256=None),),
    )


def ra_context(loaded: LoadedConfig) -> RaContext:
    boundary = loaded.config.region
    region = load_region(boundary.boundary_path(CONFIG_FILE), boundary.boundary_sha256)
    return RaContext(
        advisory=loaded.config.advisory,
        ra=loaded.config.ra,
        in_region=region.contains,
        config_sha256=loaded.sha256,
        pipeline_version=PIPELINE_VERSION,
        memory_limit_mb=400,
    )


def publish_context(loaded: LoadedConfig) -> PublishContext:
    return PublishContext(
        clip_row_group_rows=loaded.config.publish.clip_row_group_rows,
        config_sha256=loaded.sha256,
        pipeline_version=PIPELINE_VERSION,
        memory_limit_mb=400,
    )


def fresh(path: Path) -> Path:
    path.mkdir(parents=True)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", nargs="?", type=Path, default=DEFAULT_OUTPUT)
    output = parser.parse_args().output
    build_site_fixtures(output)
    print(f"site fixtures of {DATE} written to {output}")


if __name__ == "__main__":
    main()
