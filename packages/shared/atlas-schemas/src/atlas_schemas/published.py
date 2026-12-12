"""Where publishing writes each date's files, and the columns of a published clip file.

Publishing writes every file to staging in the private store, and copies a
released layer's files to the public store under the same path. The public
store serves each path without the public/ prefix, as
ra/events/2026-11-29.parquet. Publishing writes these keys and the site and
other readers fetch the paths, so both take them from here.
"""

from __future__ import annotations

import datetime as dt
from enum import StrEnum

from atlas_schemas.clips import CLIP_COLUMNS

STAGING_PREFIX = "staging/"
PUBLIC_PREFIX = "public/"
INDEX_PATH = "index.json"
"""The manifest listing every published date and file."""


class Layer(StrEnum):
    """A kind of published data, released to the public store as a whole."""

    RA = "ra"


class FileKind(StrEnum):
    EVENTS = "events"
    MESSAGES = "messages"
    CLIPS = "clips"


def published_path(layer: Layer, kind: FileKind, date: dt.date) -> str:
    """Return the path a date's file has in staging and in the public store."""
    return f"{layer}/{kind}/{date.isoformat()}.parquet"


def staging_key(path: str) -> str:
    return STAGING_PREFIX + path


def public_key(path: str) -> str:
    return PUBLIC_PREFIX + path


def published_clip_columns() -> tuple[tuple[str, str], ...]:
    """Return the clip file's columns with its list of event keys replaced by one key.

    A published clip file holds one row per point for each event the point
    serves, so a reader filtering on one event key finds every point of
    that event in one sorted run.
    """
    columns = []
    for name, kind in CLIP_COLUMNS:
        if name == "event_keys":
            columns.append(("event_key", "VARCHAR"))
        else:
            columns.append((name, kind))
    return tuple(columns)


PUBLISHED_RA_CLIP_COLUMNS = published_clip_columns()
"""Each published advisory clip column's name and DuckDB type. TIME is UNIX seconds."""
