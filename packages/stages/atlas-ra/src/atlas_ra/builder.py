"""Build one date's advisory events and their messages from what extraction kept for it.

A date is built only from extraction's outputs for the release its source
manifest names now, so events never rest on clips of a release fetch has
since replaced. The event and message files are stored before the
completion record, so a date whose files are stored but whose record is not
still counts as unbuilt.
"""

from __future__ import annotations

import datetime as dt
import resource
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from atlas_advisory.events import AdvisoryEvent
from atlas_parquet.writer import connect
from atlas_ra.approach import ApproachFinder
from atlas_ra.clip_tracks import ClipPoints
from atlas_ra.encounters import pair_events
from atlas_ra.event_file import write_event_file
from atlas_ra.inputs import check_event_keys, clip_event_keys, fetch_clip_file, load_events
from atlas_ra.invariants import check_results
from atlas_ra.message_file import write_message_file
from atlas_ra.results import EventResult
from atlas_ra.selection import Exclusion, RegionTest, select_events
from atlas_ra.vertical_rates import RateReader
from atlas_records.completions import current_record, save_completion_record
from atlas_records.manifests import load_manifest
from atlas_schemas.completion import CompletionRecord, ReleaseIdentity, release_identity
from atlas_schemas.config import AdvisoryConfig, RaConfig
from atlas_schemas.provenance import Provenance
from atlas_schemas.ra_events import ra_events_key
from atlas_schemas.ra_messages import ra_messages_key
from atlas_storage.store import ObjectStore

STAGE = "ra"
UPSTREAM = "extract"


class BuildError(Exception):
    """A date cannot be built from what its manifest and extraction hold."""


@dataclass(frozen=True)
class RaContext:
    """What every date of a run is built with."""

    advisory: AdvisoryConfig
    ra: RaConfig
    in_region: RegionTest
    config_sha256: str
    pipeline_version: str
    memory_limit_mb: int


@dataclass
class RaSummary:
    """What a date's build found and kept, for the run's log."""

    events: int = 0
    kept: int = 0
    messages: int = 0
    left_out: Counter[Exclusion] = field(default_factory=Counter)
    paired: int = 0
    with_threat: int = 0
    with_approach: int = 0
    with_both_rates: int = 0
    seconds: float = 0.0

    def describe(self, date: dt.date) -> str:
        left_out = ", ".join(f"{self.left_out[reason]} {reason}" for reason in Exclusion)
        return (
            f"ra {date}: {self.kept} of {self.events} events kept ({left_out} left out), "
            f"{self.messages} advisory messages, "
            f"{self.paired} paired into encounters, "
            f"{self.with_approach} of {self.with_threat} with a threat have a closest approach, "
            f"{self.with_both_rates} with both vertical rates, "
            f"{self.seconds:.0f} s, process peak memory {peak_memory_mb():.0f} MB"
        )


class DateBuilder:
    """Build dates' advisory events into the private store."""

    def __init__(self, store: ObjectStore, context: RaContext) -> None:
        self._store = store
        self._context = context
        self._finder = ApproachFinder(context.ra)
        self._rates = RateReader(context.ra)

    def build(self, date: dt.date, scratch: Path, completed_at: dt.datetime) -> RaSummary:
        started = time.monotonic()
        release = self._release_for(date)
        events = load_events(self._store, date, self._context.advisory.event_gap_seconds)
        selection = select_events(events, self._context.in_region)
        provenance = self._provenance(date, release)
        results = self._store_files(provenance, events, selection.kept, scratch)
        self._store_record(date, release, completed_at)
        summary = RaSummary(len(events), len(selection.kept), left_out=selection.left_out)
        count_results(summary, results)
        summary.seconds = time.monotonic() - started
        return summary

    def _store_files(
        self,
        provenance: Provenance,
        events: list[AdvisoryEvent],
        kept: tuple[AdvisoryEvent, ...],
        scratch: Path,
    ) -> list[EventResult]:
        """Store the date's event and message files for KEPT, checked against every event."""
        date = provenance.date
        clip_file = fetch_clip_file(self._store, date, scratch)
        event_file = scratch / "ra_events.parquet"
        message_file = scratch / "ra_messages.parquet"
        with connect(self._context.memory_limit_mb, scratch / "spill") as connection:
            check_event_keys(events, clip_event_keys(connection, clip_file))
            results = self._results(date, kept, ClipPoints(connection, clip_file))
            check_results(results)
            write_event_file(connection, results, provenance, event_file)
            write_message_file(connection, kept, provenance, message_file)
        self._store.put(ra_events_key(date), event_file.read_bytes())
        self._store.put(ra_messages_key(date), message_file.read_bytes())
        return results

    def _release_for(self, date: dt.date) -> ReleaseIdentity:
        manifest = load_manifest(self._store, date)
        release = release_identity(manifest) if manifest else None
        if manifest is None or release is None:
            status = manifest.status.value if manifest else "no manifest"
            raise BuildError(f"{date} has no ok source manifest to build from ({status})")
        if current_record(self._store, UPSTREAM, manifest) is None:
            raise BuildError(
                f"{date} has no extraction of {release.release_tag}, the release its manifest names"
            )
        return release

    def _results(
        self, date: dt.date, kept: tuple[AdvisoryEvent, ...], points: ClipPoints
    ) -> list[EventResult]:
        encounters = pair_events(kept, date, self._context.ra.pair_window_seconds)
        results = []
        for event in kept:
            approach = self._finder.for_event(event, points.tracks_for(event.key))
            rates = self._rates.for_event(event, points.rates_for(event.key, event.address))
            results.append(EventResult(event, encounters.get(event.key), approach, rates))
        return results

    def _provenance(self, date: dt.date, release: ReleaseIdentity) -> Provenance:
        return Provenance(
            date, release.repository, release.release_tag,
            self._context.config_sha256, self._context.pipeline_version,
        )  # fmt: skip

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


def count_results(summary: RaSummary, results: list[EventResult]) -> None:
    for result in results:
        summary.messages += len(result.event.messages)
        summary.paired += result.encounter_key is not None
        summary.with_threat += bool(result.event.threats)
        summary.with_approach += result.approach is not None
        rates = result.rates
        summary.with_both_rates += rates.start_fpm is not None and rates.later_fpm is not None


def peak_memory_mb() -> float:
    """Return the most memory the process has held so far, not only during one date."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return (peak if sys.platform == "darwin" else peak * 1024) / 1_000_000
