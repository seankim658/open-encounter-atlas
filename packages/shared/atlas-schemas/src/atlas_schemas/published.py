"""Where publishing writes each date's files, and the columns of its clip and aircraft files.

Publishing writes every file to staging in the private store, and copies a
released layer's files to the public store under the same path. The public
store serves each path without the public/ prefix, as
ra/events/2026-11-29.parquet. Publishing writes these keys and the site and
other readers fetch the paths, so both take them from here.
"""

from __future__ import annotations

import datetime as dt
from enum import StrEnum

from atlas_schemas.aircraft import AIRCRAFT_COLUMNS
from atlas_schemas.clips import CLIP_COLUMNS

STAGING_PREFIX = "staging/"
PUBLIC_PREFIX = "public/"
INDEX_PATH = "index.json"
"""The manifest listing every published date and file."""
DATA_DICTIONARY_PATH = "data-dictionary.md"
"""The document describing every published file and column."""
CONFIG_FOLDER = "config/"
"""Where the detection configs that published rows name are published."""


class Layer(StrEnum):
    """A kind of published data, released to the public store as a whole."""

    RA = "ra"


class FileKind(StrEnum):
    EVENTS = "events"
    MESSAGES = "messages"
    CLIPS = "clips"
    AIRCRAFT = "aircraft"


def published_path(layer: Layer, kind: FileKind, date: dt.date) -> str:
    """Return the path a date's file has in staging and in the public store."""
    return f"{layer}/{kind}/{date.isoformat()}.parquet"


def config_path(sha256: str) -> str:
    """Return the published path of the detection config whose bytes have SHA256."""
    return f"{CONFIG_FOLDER}{sha256}.toml"


def staging_key(path: str) -> str:
    return STAGING_PREFIX + path


def public_key(path: str) -> str:
    return PUBLIC_PREFIX + path


def published_clip_columns() -> tuple[tuple[str, str], ...]:
    """Return the clip file's columns as published.

    A published clip file holds one row per point for each event the point
    serves, so its list of event keys becomes one key, and a reader filtering
    on that key finds every point of the event in one sorted run. Its UNIX
    time becomes a UTC timestamp, as times are in every other published file.
    """
    renamed = {"event_keys": ("event_key", "VARCHAR"), "time": ("time_utc", "TIMESTAMPTZ")}
    return tuple(renamed.get(name, (name, kind)) for name, kind in CLIP_COLUMNS)


PUBLISHED_RA_CLIP_COLUMNS = published_clip_columns()
"""Each published advisory clip column's name and DuckDB type."""


PUBLISHED_RA_AIRCRAFT_COLUMNS = AIRCRAFT_COLUMNS
"""Each published aircraft column's name and DuckDB type, the same as extraction writes."""
