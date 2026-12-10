"""Read and write each stage's completion record, and find the dates a stage must build.

A stage after fetch builds a date when the date's source manifest is ok and
the stage has no record naming the release that manifest names now. That
covers a date never built, one whose build stopped before its record was
written, and one fetch has since moved to another release.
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
from atlas_schemas.manifest import SourceStatus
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


def dates_to_build(store: ObjectStore, stage: str, today: dt.date) -> list[dt.date]:
    """List, newest first, the 30 dates before TODAY that STAGE must build.

    A record that cannot be read is logged and its date built again, since
    the build replaces it.
    """
    dates = []
    for days_back in range(1, REBUILD_DAYS + 1):
        date = today - dt.timedelta(days=days_back)
        if needs_build(store, stage, date):
            dates.append(date)
    return dates


def needs_build(store: ObjectStore, stage: str, date: dt.date) -> bool:
    manifest = load_manifest(store, date)
    if manifest is None or manifest.status is not SourceStatus.OK:
        return False
    try:
        record = load_completion_record(store, stage, date)
    except CompletionRecordError as error:
        logger.warning("%s will be built again because its record cannot be read: %s", date, error)
        return True
    return not outputs_are_current(record, manifest)
