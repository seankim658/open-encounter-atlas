"""Build the published files the site's tests read, with the pipeline's own code.

Four dates cover each way a date can read. 2026-11-29 is extracted from a
small release made of the repository's recorded advisory messages and the
Charlotte encounter's two real trace files. 2026-11-28 is extracted from a
release whose advisory file is empty, so it publishes no events.
2026-11-27 failed and 2026-11-30 is missing, so they have source manifests
and no release. The advisory stage and publish then run as a nightly run
would, and the release is copied into `published/`. The site's tests read
exactly the files the pipeline writes, under the published layout.

That date's clip file is small enough for one row group, so `row-groups/`
holds a clip file in several, written by publish's own clip writer at the
smallest row group size it allows. Its points are the extracted Charlotte
points copied under several event keys, so some events span two row groups.

Provenance and run times are fixed, so the same code and fixtures always give
the same files. A test fails when the committed files differ from a fresh
build, so rerun this after any change to the published files.

uv run python scripts/build_site_fixtures.py [FIXTURES_DIR]
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import io
import shutil
import tarfile
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import duckdb

from atlas_extract.extractor import DateExtractor, ExtractContext
from atlas_geometry.region import load_region
from atlas_parquet.writer import connect, write_rows
from atlas_publish.builder import DateBuilder as PublishBuilder
from atlas_publish.builder import PublishContext
from atlas_publish.clip_file import check_published_clips, write_published_clips
from atlas_publish.release import Finisher
from atlas_ra.builder import DateBuilder as RaBuilder
from atlas_ra.builder import RaContext
from atlas_records.configs import keep_detection_config
from atlas_records.manifests import save_manifest
from atlas_schemas.clips import CLIP_COLUMNS, clips_key
from atlas_schemas.completion import ReleaseIdentity
from atlas_schemas.config import ROW_GROUP_STEP, LoadedConfig
from atlas_schemas.manifest import ReleaseAsset, SourceManifest, SourceStatus
from atlas_schemas.published import FileKind, Layer, published_path
from atlas_storage.local import LocalStore
from atlas_storage.routing import SplitStore
from atlas_storage.store import ObjectStore

ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = ROOT / "config" / "detection.toml"
ADVISORY_FILE = (
    ROOT / "packages" / "stages" / "atlas-ra" / "tests" / "fixtures" / "acas-2026-11-29.json.gz"
)
TRACE_FIXTURES = ROOT / "packages" / "stages" / "atlas-extract" / "tests" / "fixtures"
TRACED_AIRCRAFT = ("a71aa5", "a8c6e8")
DEFAULT_OUTPUT = ROOT / "site" / "fixtures"
DATE = dt.date(2026, 11, 29)
"""The date with events, the Charlotte encounter's date."""
QUIET_DATE = dt.date(2026, 11, 28)
"""A date whose release holds no advisory messages, so it publishes no events."""
FAILED_DATE = dt.date(2026, 11, 27)
MISSING_DATE = dt.date(2026, 11, 30)
PIPELINE_VERSION = "0.0.0+fixture"
REPOSITORY = "adsblol/globe_history_2026"
INSTANCE = "readsb-prod-0"
ALLOWED_INSTANCES = ("readsb-prod-0", "readsb-staging-0")
FETCHED = dt.datetime(2026, 12, 1, 6, 0, tzinfo=dt.UTC)
EXTRACTED = dt.datetime(2026, 12, 1, 6, 15, tzinfo=dt.UTC)
BUILT = dt.datetime(2026, 12, 1, 6, 16, tzinfo=dt.UTC)
PUBLISHED = dt.datetime(2026, 12, 1, 6, 17, tzinfo=dt.UTC)
ROW_GROUP_COPIES = 4
"""How many times the row-group clip file holds the Charlotte points, each under its own keys."""


def build_site_fixtures(output: Path) -> None:
    """Replace the published and row-group fixtures under OUTPUT with fresh builds."""
    build_published(output / "published")
    build_row_groups(output / "row-groups")


def build_published(output: Path) -> None:
    """Replace OUTPUT with the fixture dates' public files, released as a nightly run would."""
    if output.exists():
        shutil.rmtree(output)
    with tempfile.TemporaryDirectory() as work:
        scratch = Path(work)
        private = LocalStore(scratch / "private")
        store = SplitStore(private, LocalStore(output))
        loaded = keep_detection_config(private, CONFIG_FILE)
        save_manifest(private, failed_manifest(FAILED_DATE))
        save_manifest(private, missing_manifest(MISSING_DATE))
        for release in (quiet_release(), recorded_release()):
            date_scratch = scratch / release.date.isoformat()
            extract(private, loaded, release, date_scratch)
            ra = RaBuilder(private, ra_context(loaded))
            ra.build(release.date, fresh(date_scratch / "ra"), BUILT)
            publish = PublishBuilder(private, publish_context(loaded))
            publish.build(release.date, fresh(date_scratch / "publish"), PUBLISHED)
        Finisher(store, frozenset({Layer.RA})).finish(PUBLISHED)


def build_row_groups(output: Path) -> None:
    """Replace OUTPUT with a published clip file of several row groups, under its published path."""
    if output.exists():
        shutil.rmtree(output)
    path = output / published_path(Layer.RA, FileKind.CLIPS, DATE)
    path.parent.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as work:
        scratch = Path(work)
        private = LocalStore(scratch / "private")
        extract(private, keep_detection_config(private, CONFIG_FILE), recorded_release(), scratch)
        clip_file = scratch / "clips.parquet"
        event_file = scratch / "events.parquet"
        with connect(400, scratch / "spill") as connection:
            rows = copied_clip_rows(
                extracted_clip_rows(connection, private, scratch), ROW_GROUP_COPIES
            )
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


def extracted_clip_rows(
    connection: duckdb.DuckDBPyConnection, store: ObjectStore, scratch: Path
) -> list[dict[str, object]]:
    """Return the rows of the clip file extraction stored in STORE, as JSON values."""
    path = scratch / "extracted-clips.parquet"
    path.write_bytes(store.get(clips_key(DATE)))
    relation = connection.read_parquet(str(path))
    rows = [dict(zip(relation.columns, values, strict=True)) for values in relation.fetchall()]
    return [row | {"date": DATE.isoformat()} for row in rows]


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


def extract(
    store: ObjectStore, loaded: LoadedConfig, release: MemoryRelease, scratch: Path
) -> None:
    """Extract RELEASE's date from it into STORE, as a nightly run would."""
    save_manifest(store, ok_manifest(release))
    context = ExtractContext(
        advisory=loaded.config.advisory,
        config_sha256=loaded.sha256,
        pipeline_version=PIPELINE_VERSION,
        memory_limit_mb=400,
    )
    extractor = DateExtractor(store, release, context)
    extractor.extract(release.date, fresh(scratch / "extract"), EXTRACTED)


def recorded_release() -> MemoryRelease:
    """Return the release of the recorded advisory messages and trace files, in a nightly order."""
    members = [("./acas/acas.json.gz", ADVISORY_FILE.read_bytes())]
    for address in TRACED_AIRCRAFT:
        name = f"trace_full_{address}.json"
        members.append((f"./traces/{address[-2:]}/{name}", (TRACE_FIXTURES / name).read_bytes()))
    return MemoryRelease(DATE, tar_of(members))


def quiet_release() -> MemoryRelease:
    """Return a release whose advisory file holds no messages."""
    empty = gzip.compress(b"", mtime=0)
    return MemoryRelease(QUIET_DATE, tar_of([("./acas/acas.json.gz", empty)]))


def tar_of(members: list[tuple[str, bytes]]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


@dataclass(frozen=True)
class MemoryRelease:
    """Serve one date's release from memory, as extraction streams parts from upstream."""

    date: dt.date
    data: bytes

    @property
    def tag(self) -> str:
        return release_tag(self.date)

    @property
    def asset(self) -> ReleaseAsset:
        return ReleaseAsset(
            name=f"{self.tag}.tar",
            size=len(self.data),
            sha256=hashlib.sha256(self.data).hexdigest(),
        )

    @contextmanager
    def open_part(self, release: ReleaseIdentity, asset: ReleaseAsset) -> Iterator[Iterator[bytes]]:
        if asset != self.asset:
            raise ValueError(f"the release of {self.date} has no part {asset.name}")
        yield iter([self.data])


def release_tag(date: dt.date) -> str:
    return f"v{date:%Y.%m.%d}-planes-readsb-prod-0"


def ok_manifest(release: MemoryRelease) -> SourceManifest:
    return SourceManifest(
        date=release.date,
        status=SourceStatus.OK,
        fetched_at=FETCHED,
        allowed_instances=ALLOWED_INSTANCES,
        config_sha256="0" * 64,
        pipeline_version=PIPELINE_VERSION,
        repository=REPOSITORY,
        release_tag=release.tag,
        instance=INSTANCE,
        assets=(release.asset,),
    )


def failed_manifest(date: dt.date) -> SourceManifest:
    """Return a manifest of DATE failed as fetch records a release it cannot use."""
    tag = release_tag(date)
    return SourceManifest(
        date=date,
        status=SourceStatus.FAILED,
        fetched_at=FETCHED,
        allowed_instances=ALLOWED_INSTANCES,
        config_sha256="0" * 64,
        pipeline_version=PIPELINE_VERSION,
        repository=REPOSITORY,
        release_tag=tag,
        error=f"{REPOSITORY} release {tag} holds both a whole .tar and split .tar.aa parts",
    )


def missing_manifest(date: dt.date) -> SourceManifest:
    return SourceManifest(
        date=date,
        status=SourceStatus.MISSING,
        fetched_at=FETCHED,
        allowed_instances=ALLOWED_INSTANCES,
        config_sha256="0" * 64,
        pipeline_version=PIPELINE_VERSION,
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
    print(f"site fixtures written to {output}")


if __name__ == "__main__":
    main()
