"""Read and write each date's stored source manifest."""

from __future__ import annotations

import datetime as dt

from atlas_schemas.manifest import SourceManifest, parse_source_manifest, source_manifest_key
from atlas_storage.store import ObjectNotFoundError, ObjectStore


def load_manifest(store: ObjectStore, date: dt.date) -> SourceManifest | None:
    """Return the manifest stored for DATE, or None when none is stored."""
    key = source_manifest_key(date)
    try:
        raw = store.get(key)
    except ObjectNotFoundError:
        return None
    return parse_source_manifest(raw, key)


def save_manifest(store: ObjectStore, manifest: SourceManifest) -> None:
    store.put(source_manifest_key(manifest.date), manifest.to_json())
