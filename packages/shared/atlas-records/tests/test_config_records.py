from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from atlas_records.configs import StoredConfigError, keep_detection_config, load_stored_config
from atlas_storage.local import LocalStore

REPOSITORY_CONFIG = Path(__file__).parents[4] / "config" / "detection.toml"


@pytest.fixture
def store(tmp_path: Path) -> LocalStore:
    return LocalStore(tmp_path / "private")


def test_kept_config_is_stored_under_its_sha256(store: LocalStore) -> None:
    loaded = keep_detection_config(store, REPOSITORY_CONFIG)
    raw = REPOSITORY_CONFIG.read_bytes()
    assert loaded.sha256 == hashlib.sha256(raw).hexdigest()
    assert store.get(f"configs/{loaded.sha256}.toml") == raw


def test_a_config_already_stored_is_not_written_again(store: LocalStore) -> None:
    sha256 = hashlib.sha256(REPOSITORY_CONFIG.read_bytes()).hexdigest()
    key = f"configs/{sha256}.toml"
    store.put(key, b"already here")
    keep_detection_config(store, REPOSITORY_CONFIG)
    assert store.get(key) == b"already here"


def test_a_stored_config_loads_back_by_its_sha256(store: LocalStore) -> None:
    loaded = keep_detection_config(store, REPOSITORY_CONFIG)
    assert load_stored_config(store, loaded.sha256) == REPOSITORY_CONFIG.read_bytes()


def test_a_config_never_stored_loads_as_none(store: LocalStore) -> None:
    assert load_stored_config(store, "a" * 64) is None


def test_a_stored_config_whose_bytes_changed_is_refused(store: LocalStore) -> None:
    store.put(f"configs/{'a' * 64}.toml", b"[source]\n")
    with pytest.raises(StoredConfigError, match=f"must hold bytes with SHA-256 {'a' * 64}"):
        load_stored_config(store, "a" * 64)
