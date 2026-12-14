"""Extract one date: keep its advisory files, the track points clipped around its events,
and the record of each aircraft those points belong to.

The release is read in one pass when its advisory files come before its
traces. When any trace comes first, the events are not yet known as it
passes, so a second pass reads every trace again.

Nothing is stored until the release has been read to the end and every part
has matched its manifest. The completion record is stored last, so a date
whose outputs are only partly stored still counts as unbuilt.
"""

from __future__ import annotations

import datetime as dt
import logging
import resource
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from atlas_advisory.events import group_events
from atlas_advisory.messages import parse_advisory_file
from atlas_extract.aircraft_file import write_aircraft_file
from atlas_extract.clip_file import write_clip_file
from atlas_extract.clips import ClipPlan, ClipPoint, clip_track
from atlas_extract.release import PartSource, ReleaseFile, open_release
from atlas_extract.traces import AircraftRecord, parse_trace_file
from atlas_parquet.writer import connect
from atlas_records.completions import save_completion_record
from atlas_records.manifests import load_manifest
from atlas_schemas.aircraft import aircraft_key
from atlas_schemas.clips import clips_key
from atlas_schemas.completion import CompletionRecord, ReleaseIdentity, release_identity
from atlas_schemas.config import AdvisoryConfig
from atlas_schemas.provenance import Provenance
from atlas_schemas.raw_advisories import raw_advisory_key
from atlas_storage.store import ObjectStore

logger = logging.getLogger(__name__)

STAGE = "extract"
ADVISORY_FOLDER = "acas"
ADVISORY_FILE = "acas/acas.json.gz"
TRACE_FOLDER = "traces"


class ExtractError(Exception):
    """A date cannot be extracted from what its manifest and release hold."""


@dataclass(frozen=True)
class ExtractContext:
    """What every date of a run is extracted with."""

    advisory: AdvisoryConfig
    config_sha256: str
    pipeline_version: str
    memory_limit_mb: int


@dataclass
class ExtractSummary:
    """What a date's extraction found and kept, for the run's log."""

    messages: int = 0
    events: int = 0
    unsearched_events: int = 0
    tracks: int = 0
    clipped_tracks: int = 0
    points: int = 0
    events_without_points: int = 0
    largest_trace_bytes: int = 0
    passes: int = 1
    seconds: float = 0.0

    def describe(self, date: dt.date) -> str:
        return (
            f"extract {date}: {self.messages} advisory messages in {self.events} events, "
            f"{self.points} points kept from {self.clipped_tracks} of {self.tracks} tracks, "
            f"{self.events_without_points} events without points, "
            f"{self.unsearched_events} events with no position to search near, "
            f"{self.passes} passes, largest trace {self.largest_trace_bytes:,} bytes, "
            f"{self.seconds:.0f} s, peak memory {peak_memory_mb():.0f} MB"
        )


@dataclass
class Clipped:
    """The points clipped from a release's traces, and the record of each aircraft clipped."""

    points: list[ClipPoint] = field(default_factory=list)
    aircraft: dict[str, AircraftRecord] = field(default_factory=dict)

    def add(self, record: AircraftRecord, points: list[ClipPoint]) -> None:
        """Keep POINTS, the clip points of RECORD's aircraft, failing when it was clipped before."""
        if record.address in self.aircraft:
            raise ExtractError(
                f"{record.address} has clip points in two trace files, so it would have two records"
            )
        self.aircraft[record.address] = record
        self.points += points


@dataclass
class DateRead:
    """What one date's reading of its release has gathered so far."""

    advisory_files: dict[str, bytes] = field(default_factory=dict)
    plan: ClipPlan | None = None
    clipped: Clipped = field(default_factory=Clipped)
    trace_before_events: bool = False


class DateExtractor:
    """Extract dates from their releases into the private store."""

    def __init__(self, store: ObjectStore, source: PartSource, context: ExtractContext) -> None:
        self._store = store
        self._source = source
        self._context = context

    def extract(self, date: dt.date, scratch: Path, completed_at: dt.datetime) -> ExtractSummary:
        started = time.monotonic()
        release = self._release_for(date)
        summary = ExtractSummary()
        read, plan = self._read_release(date, release, summary)
        if read.trace_before_events:
            summary.passes = 2
            read.clipped = self._clip_again(release, plan, summary)
        self._store_outputs(date, release, read, scratch)
        summary.points = len(read.clipped.points)
        served = {key for point in read.clipped.points for key in point.event_keys}
        summary.events_without_points = summary.events - len(served)
        self._store_record(date, release, completed_at)
        summary.seconds = time.monotonic() - started
        return summary

    def _release_for(self, date: dt.date) -> ReleaseIdentity:
        manifest = load_manifest(self._store, date)
        release = release_identity(manifest) if manifest else None
        if release is None:
            status = manifest.status.value if manifest else "no manifest"
            raise ExtractError(f"{date} has no ok source manifest to extract from ({status})")
        return release

    def _read_release(
        self, date: dt.date, release: ReleaseIdentity, summary: ExtractSummary
    ) -> tuple[DateRead, ClipPlan]:
        read = DateRead()
        with open_release(release, self._source) as files:
            for file in files:
                path = archive_path(file.name)
                if in_folder(path, ADVISORY_FOLDER):
                    self._take_advisory_file(date, path, file, read, summary)
                elif in_folder(path, TRACE_FOLDER):
                    if read.plan is None:
                        read.trace_before_events = True
                    elif not read.trace_before_events:
                        self._clip(file, read.plan, read.clipped, summary)
        if read.plan is None:
            raise ExtractError(f"{release.release_tag} holds no {ADVISORY_FILE}")
        return read, read.plan

    def _take_advisory_file(
        self,
        date: dt.date,
        path: PurePosixPath,
        file: ReleaseFile,
        read: DateRead,
        summary: ExtractSummary,
    ) -> None:
        raw = file.contents.read()
        read.advisory_files[path.name] = raw
        if str(path) != ADVISORY_FILE:
            return
        messages = parse_advisory_file(raw, file.name)
        events = group_events(messages, date, self._context.advisory.event_gap_seconds)
        read.plan = ClipPlan(events, self._context.advisory)
        summary.messages, summary.events = len(messages), len(events)
        summary.unsearched_events = len(read.plan.unsearched)

    def _clip_again(
        self, release: ReleaseIdentity, plan: ClipPlan, summary: ExtractSummary
    ) -> Clipped:
        logger.info(
            "%s has traces before its advisory files, so it is read again", release.release_tag
        )
        summary.tracks = summary.clipped_tracks = summary.largest_trace_bytes = 0
        clipped = Clipped()
        with open_release(release, self._source) as files:
            for file in files_in(files, TRACE_FOLDER):
                self._clip(file, plan, clipped, summary)
        return clipped

    def _clip(
        self, file: ReleaseFile, plan: ClipPlan, clipped: Clipped, summary: ExtractSummary
    ) -> None:
        """Add FILE's clip points and its aircraft's record to CLIPPED, when it has any points."""
        raw = file.contents.read()
        track = parse_trace_file(raw, file.name)
        points = clip_track(track, plan.windows_for(track))
        summary.tracks += 1
        summary.largest_trace_bytes = max(summary.largest_trace_bytes, len(raw))
        if points:
            summary.clipped_tracks += 1
            clipped.add(track.record(), points)

    def _store_outputs(
        self, date: dt.date, release: ReleaseIdentity, read: DateRead, scratch: Path
    ) -> None:
        for name, raw in sorted(read.advisory_files.items()):
            self._store.put(raw_advisory_key(date, name), raw)
        provenance = Provenance(
            date, release.repository, release.release_tag,
            self._context.config_sha256, self._context.pipeline_version,
        )  # fmt: skip
        clip_path = scratch / "clips.parquet"
        aircraft_path = scratch / "aircraft.parquet"
        with connect(self._context.memory_limit_mb, scratch / "spill") as connection:
            write_clip_file(connection, read.clipped.points, provenance, clip_path)
            write_aircraft_file(
                connection, read.clipped.aircraft.values(), provenance, aircraft_path
            )
        self._store.put(clips_key(date), clip_path.read_bytes())
        self._store.put(aircraft_key(date), aircraft_path.read_bytes())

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


def archive_path(name: str) -> PurePosixPath:
    """Return NAME without the leading './' or '/' a tar may give it."""
    return PurePosixPath(*[part for part in PurePosixPath(name).parts if part not in ("/", ".")])


def peak_memory_mb() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return (peak if sys.platform == "darwin" else peak * 1024) / 1_000_000


def files_in(files: Iterator[ReleaseFile], folder: str) -> Iterator[ReleaseFile]:
    """Yield the FILES whose path starts with FOLDER."""
    return (file for file in files if in_folder(archive_path(file.name), folder))


def in_folder(path: PurePosixPath, folder: str) -> bool:
    return path.parts[:1] == (folder,)
