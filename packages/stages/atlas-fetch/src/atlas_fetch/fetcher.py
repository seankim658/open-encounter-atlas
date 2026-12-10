"""Fetch one date, writing its manifest when what is upstream calls for it."""

from __future__ import annotations

import datetime as dt
import logging
from dataclasses import dataclass

from atlas_fetch.lookup import ReleaseSource, find_candidates
from atlas_fetch.record import FetchContext, build_manifest, replacement_reason
from atlas_fetch.selection import Selection, select_release
from atlas_records.manifests import load_manifest, save_manifest
from atlas_schemas.manifest import SourceManifest, SourceStatus
from atlas_storage.store import ObjectStore

logger = logging.getLogger(__name__)


class FailedDateError(Exception):
    """No release can serve a date, and its manifest, now stored, says why."""


@dataclass(frozen=True)
class FetchOutcome:
    """The manifest a date has after fetching, and what changed."""

    manifest: SourceManifest
    written: bool
    newly_ok: bool


class DateFetcher:
    def __init__(self, source: ReleaseSource, store: ObjectStore, context: FetchContext) -> None:
        self._source = source
        self._store = store
        self._context = context

    def fetch(self, date: dt.date, fetched_at: dt.datetime, *, force: bool = False) -> FetchOutcome:
        """Look DATE up upstream and store its manifest when the stored one gives way.

        FORCE writes the new manifest even when the stored one would stay.
        A date that fails is stored as failed and then raised as
        FailedDateError, so the run reports it.
        """
        candidates = find_candidates(self._source, date, self._context.allowed_instances)
        selection = select_release(candidates)
        log_passed_over(date, selection)
        fresh = build_manifest(date, selection, self._context, fetched_at)
        stored = load_manifest(self._store, date)
        reason = (
            "a new manifest was forced" if force else replacement_reason(stored, fresh, candidates)
        )
        if stored is not None and reason is None:
            logger.info("%s keeps its manifest naming %s", date, stored.release_tag)
            return FetchOutcome(stored, written=False, newly_ok=False)
        save_manifest(self._store, fresh)
        logger.info("%s recorded as %s, since %s", date, fresh.status, reason)
        if fresh.status is SourceStatus.FAILED:
            raise FailedDateError(f"{date} has no usable release: {fresh.error}")
        was_ok = stored is not None and stored.status is SourceStatus.OK
        return FetchOutcome(fresh, written=True, newly_ok=is_ok(fresh) and not was_ok)


def is_ok(manifest: SourceManifest) -> bool:
    return manifest.status is SourceStatus.OK


def log_passed_over(date: dt.date, selection: Selection) -> None:
    for passed in selection.passed_over:
        logger.info("%s passed over %s, which %s", date, passed.tag, passed.reason)
