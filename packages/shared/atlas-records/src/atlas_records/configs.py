"""Keep every detection config a stage runs with, under its SHA-256.

Every output row names the SHA-256 of the config that built it. Keeping
each config's bytes under that digest lets publishing hand readers the
exact settings behind any row, even after the config has changed.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from atlas_schemas.config import LoadedConfig, load_detection_config, stored_config_key
from atlas_storage.store import ObjectNotFoundError, ObjectStore


class StoredConfigError(Exception):
    """A stored config's bytes do not match the SHA-256 it is stored under."""


def keep_detection_config(store: ObjectStore, path: Path) -> LoadedConfig:
    """Load the config at PATH and store its bytes under their SHA-256, once."""
    loaded = load_detection_config(path)
    key = stored_config_key(loaded.sha256)
    if not store.exists(key):
        store.put(key, loaded.raw)
    return loaded


def load_stored_config(store: ObjectStore, sha256: str) -> bytes | None:
    """Return the bytes of the config stored under SHA256, or None when none is."""
    key = stored_config_key(sha256)
    try:
        raw = store.get(key)
    except ObjectNotFoundError:
        return None
    actual = hashlib.sha256(raw).hexdigest()
    if actual != sha256:
        raise StoredConfigError(f"{key} must hold bytes with SHA-256 {sha256}, got {actual}")
    return raw
