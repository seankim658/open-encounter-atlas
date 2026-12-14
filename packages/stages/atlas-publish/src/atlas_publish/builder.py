"""Build one date's published files into staging, from the advisory stage's outputs.

A date is published only while its advisory events are current and were
built after its latest extraction, so the event, message, clip and aircraft
files published together describe the same events. Every detection config their
rows or the date's entry name is staged beside them, so a reader can look
up the settings behind any row. The files and configs are stored, then the
date's entry naming them, then the completion record, so a date whose
files are stored but whose record is not still counts as unbuilt.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import resource
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import duckdb

from atlas_parquet.footer import footer_bytes
from atlas_parquet.writer import connect
from atlas_publish.aircraft_file import check_published_aircraft, write_published_aircraft
from atlas_publish.clip_file import ClipFileFacts, check_published_clips, write_published_clips
from atlas_publish.message_file import check_messages
from atlas_records.completions import current_record, save_completion_record
from atlas_records.configs import load_stored_config
from atlas_records.manifests import load_manifest
from atlas_schemas.aircraft import aircraft_key
from atlas_schemas.clips import clips_key
from atlas_schemas.completion import CompletionRecord, ReleaseIdentity, release_identity
from atlas_schemas.manifest import SourceStatus
from atlas_schemas.publish_index import DateEntry, PublishedFile, date_entry_key
from atlas_schemas.published import FileKind, Layer, config_path, published_path, staging_key
from atlas_schemas.ra_events import ra_events_key
from atlas_schemas.ra_messages import ra_messages_key
from atlas_storage.store import ObjectNotFoundError, ObjectStore

STAGE = "publish"
UPSTREAM = "ra"
EXTRACTION = "extract"


class BuildError(Exception):
    """A date cannot be published from what its manifest and earlier stages hold."""


@dataclass(frozen=True)
class PublishContext:
    """What every date of a run is published with."""

    clip_row_group_rows: int
    config_sha256: str
    pipeline_version: str
    memory_limit_mb: int


@dataclass(frozen=True)
class StagedRows:
    """The rows of a date's staged files."""

    events: int
    messages: int
    clips: ClipFileFacts
    aircraft: int


@dataclass(frozen=True)
class PublishSummary:
    rows: StagedRows
    seconds: float

    def describe(self, date: dt.date) -> str:
        rows = self.rows
        return (
            f"publish {date}: {rows.events} events, {rows.messages} messages, "
            f"{rows.clips.rows} clip rows in {rows.clips.row_groups} row groups and "
            f"{rows.aircraft} aircraft staged, "
            f"{self.seconds:.0f} s, process peak memory {peak_memory_mb():.0f} MB"
        )


class DateBuilder:
    """Build dates' published files into staging in the private store."""

    def __init__(self, store: ObjectStore, context: PublishContext) -> None:
        self._store = store
        self._context = context

    def build(self, date: dt.date, scratch: Path, completed_at: dt.datetime) -> PublishSummary:
        started = time.monotonic()
        release = self._release_for(date)
        files, rows = self._stage_files(date, scratch)
        self._store_entry(date, release, files)
        self._store_record(date, release, completed_at)
        return PublishSummary(rows, time.monotonic() - started)

    def _stage_files(
        self, date: dt.date, scratch: Path
    ) -> tuple[tuple[PublishedFile, ...], StagedRows]:
        """Check the earlier stages' files for DATE and stage them, with the published clips
        and aircraft."""
        event_file = self._fetch(ra_events_key(date), scratch / "ra_events.parquet")
        message_file = self._fetch(ra_messages_key(date), scratch / "ra_messages.parquet")
        clip_file = self._fetch(clips_key(date), scratch / "clips.parquet")
        aircraft_file = self._fetch(aircraft_key(date), scratch / "aircraft.parquet")
        published_clips = scratch / "published-clips.parquet"
        published_aircraft = scratch / "published-aircraft.parquet"
        limit = self._context.clip_row_group_rows
        with connect(self._context.memory_limit_mb, scratch / "spill") as connection:
            events = count_rows(connection, event_file)
            messages = check_messages(connection, event_file, message_file)
            write_published_clips(connection, (clip_file, event_file), published_clips, limit)
            clips = check_published_clips(connection, published_clips, limit)
            sources = (aircraft_file, published_clips)
            write_published_aircraft(connection, sources, published_aircraft)
            aircraft = check_published_aircraft(connection, published_aircraft, published_clips)
            published = [event_file, message_file, published_clips, published_aircraft]
            named = config_digests(connection, published)
        self._stage_configs(named | {self._context.config_sha256})
        files = (
            self._stage(FileKind.EVENTS, date, event_file, events),
            self._stage(FileKind.MESSAGES, date, message_file, messages),
            self._stage(FileKind.CLIPS, date, published_clips, clips.rows),
            self._stage(FileKind.AIRCRAFT, date, published_aircraft, aircraft),
        )
        return files, StagedRows(events, messages, clips, aircraft)

    def _release_for(self, date: dt.date) -> ReleaseIdentity:
        manifest = load_manifest(self._store, date)
        release = release_identity(manifest) if manifest else None
        if manifest is None or release is None:
            status = manifest.status.value if manifest else "no manifest"
            raise BuildError(f"{date} has no ok source manifest to publish from ({status})")
        events = current_record(self._store, UPSTREAM, manifest)
        if events is None:
            raise BuildError(
                f"{date} has no advisory events of {release.release_tag}, "
                "the release its manifest names"
            )
        extraction = current_record(self._store, EXTRACTION, manifest)
        if extraction is None or events.completed_at < extraction.completed_at:
            raise BuildError(
                f"{date} must have its advisory events built after its latest extraction, "
                "so its events and clips describe the same events"
            )
        return release

    def _fetch(self, key: str, path: Path) -> Path:
        try:
            path.write_bytes(self._store.get(key))
        except ObjectNotFoundError as error:
            raise BuildError(f"the private store holds no {key}") from error
        return path

    def _stage_configs(self, digests: set[str]) -> None:
        """Stage each config of DIGESTS, failing on the first the private store lacks."""
        for sha256 in sorted(digests):
            raw = load_stored_config(self._store, sha256)
            if raw is None:
                raise BuildError(
                    f"the private store holds no detection config with SHA-256 {sha256}, "
                    "which the date's files name, so it cannot be published beside them"
                )
            self._store.put(staging_key(config_path(sha256)), raw)

    def _stage(self, kind: FileKind, date: dt.date, path: Path, rows: int) -> PublishedFile:
        published = published_path(Layer.RA, kind, date)
        data = path.read_bytes()
        self._store.put(staging_key(published), data)
        sha256 = hashlib.sha256(data).hexdigest()
        return PublishedFile(
            kind=kind,
            path=published,
            rows=rows,
            bytes=len(data),
            sha256=sha256,
            footer_bytes=footer_bytes(data),
        )

    def _store_entry(
        self, date: dt.date, release: ReleaseIdentity, files: tuple[PublishedFile, ...]
    ) -> None:
        entry = DateEntry(
            date=date,
            layer=Layer.RA,
            source_status=SourceStatus.OK,
            source_repository=release.repository,
            source_release=release.release_tag,
            config_sha256=self._context.config_sha256,
            pipeline_version=self._context.pipeline_version,
            files=files,
        )
        self._store.put(date_entry_key(Layer.RA, date), entry.to_json())

    def _store_record(
        self, date: dt.date, release: ReleaseIdentity, completed_at: dt.datetime
    ) -> None:
        record = CompletionRecord(
            stage=STAGE,
            date=date,
            completed_at=completed_at,
            release=release,
            config_sha256=self._context.config_sha256,
            pipeline_version=self._context.pipeline_version,
        )
        save_completion_record(self._store, record)


def count_rows(connection: duckdb.DuckDBPyConnection, path: Path) -> int:
    row = connection.execute("SELECT count(*) FROM read_parquet(?)", [str(path)]).fetchone()
    return int(row[0]) if row else 0


def config_digests(connection: duckdb.DuckDBPyConnection, paths: list[Path]) -> set[str]:
    """Return every config SHA-256 the rows of the Parquet files at PATHS name."""
    found = connection.execute(
        "SELECT DISTINCT config_sha256 FROM read_parquet(?) WHERE config_sha256 IS NOT NULL",
        [[str(path) for path in paths]],
    ).fetchall()
    return {row[0] for row in found}


def peak_memory_mb() -> float:
    """Return the most memory the process has held so far, not only during one date."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return (peak if sys.platform == "darwin" else peak * 1024) / 1_000_000
