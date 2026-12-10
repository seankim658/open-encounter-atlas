"""Read and write each stage's completion record, and find the dates a stage must build.

A stage after fetch builds a date when the date's source manifest is ok and
the stage has no record naming the release that manifest names now. That
covers a date never built, one whose build stopped before its record was
written, and one fetch has since moved to another release.

A stage that reads an earlier stage's outputs also waits until that stage's
outputs for the date are current, and builds the date again whenever that
stage completes it later than the stage itself did.
"""

from __future__ import annotations

import datetime as dt
import logging

from atlas_records.manifests import load_manifest
from atlas_schemas.completion import (
    CompletionRecord,
    CompletionRecordError,
    completion_record_key,
    outputs_are_current,
    parse_completion_record,
)
from atlas_schemas.manifest import SourceManifest, SourceStatus
from atlas_storage.store import ObjectNotFoundError, ObjectStore

logger = logging.getLogger(__name__)

REBUILD_DAYS = 30


def load_completion_record(
    store: ObjectStore, stage: str, date: dt.date
) -> CompletionRecord | None:
    """Return STAGE's record for DATE, or None when none is stored."""
    key = completion_record_key(stage, date)
    try:
        raw = store.get(key)
    except ObjectNotFoundError:
        return None
    return parse_completion_record(raw, key)


def save_completion_record(store: ObjectStore, record: CompletionRecord) -> None:
    store.put(completion_record_key(record.stage, record.date), record.to_json())


def dates_to_build(
    store: ObjectStore, stage: str, today: dt.date, *, after: str | None = None
) -> list[dt.date]:
    """List, newest first, the 30 dates before TODAY that STAGE must build.

    With AFTER, STAGE reads that stage's outputs, so a date waits until they
    are current and is built again once AFTER completes it later than STAGE.
    A record of STAGE that cannot be read is logged and its date built
    again, since the build replaces it.
    """
    dates = []
    for days_back in range(1, REBUILD_DAYS + 1):
        date = today - dt.timedelta(days=days_back)
        if needs_build(store, stage, date, after):
            dates.append(date)
    return dates


def needs_build(store: ObjectStore, stage: str, date: dt.date, after: str | None) -> bool:
    manifest = load_manifest(store, date)
    if manifest is None or manifest.status is not SourceStatus.OK:
        return False
    if after is None:
        return is_stale(store, stage, manifest, None)
    upstream = current_record(store, after, manifest)
    return upstream is not None and is_stale(store, stage, manifest, upstream)


def is_stale(
    store: ObjectStore, stage: str, manifest: SourceManifest, upstream: CompletionRecord | None
) -> bool:
    """Say whether STAGE's outputs for the date are missing, outdated or older than UPSTREAM."""
    try:
        record = load_completion_record(store, stage, manifest.date)
    except CompletionRecordError as error:
        logger.warning(
            "%s will be built again because its record cannot be read: %s", manifest.date, error
        )
        return True
    if record is None or not outputs_are_current(record, manifest):
        return True
    return upstream is not None and record.completed_at < upstream.completed_at


def current_record(
    store: ObjectStore, stage: str, manifest: SourceManifest
) -> CompletionRecord | None:
    """Return STAGE's record for MANIFEST's date when its outputs are current, else None.

    A record that cannot be read counts as not current and is logged, since
    STAGE builds the date again itself.
    """
    try:
        record = load_completion_record(store, stage, manifest.date)
    except CompletionRecordError as error:
        logger.warning(
            "%s waits for %s, whose record cannot be read: %s", manifest.date, stage, error
        )
        return None
    return record if outputs_are_current(record, manifest) else None
