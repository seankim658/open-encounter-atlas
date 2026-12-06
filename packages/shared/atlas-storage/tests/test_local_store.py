from __future__ import annotations

import stat
from pathlib import Path

import pytest

from atlas_storage.local import LocalStore
from atlas_storage.store import StorageError


def test_object_is_a_readable_file_at_its_key(tmp_path: Path) -> None:
    LocalStore(tmp_path).put("sources/2026-11-29.json", b"x")
    path = tmp_path / "sources" / "2026-11-29.json"
    assert path.read_bytes() == b"x"
    assert stat.S_IMODE(path.stat().st_mode) == 0o644


def test_put_leaves_no_temporary_file(tmp_path: Path) -> None:
    store = LocalStore(tmp_path)
    store.put("a/b", b"first")
    store.put("a/b", b"second")
    assert sorted(path.name for path in (tmp_path / "a").iterdir()) == ["b"]


def test_failed_put_names_the_key_and_leaves_no_temporary_file(tmp_path: Path) -> None:
    store = LocalStore(tmp_path)
    store.put("a/b/c", b"x")
    with pytest.raises(StorageError, match="cannot write a/b to "):
        store.put("a/b", b"y")
    assert sorted(path.name for path in (tmp_path / "a").iterdir()) == ["b"]


def test_listing_skips_hidden_files(tmp_path: Path) -> None:
    store = LocalStore(tmp_path)
    store.put("sources/2026-11-29.json", b"x")
    (tmp_path / "sources" / ".2026-11-30.json.abc.tmp").write_bytes(b"left by a crash")
    assert store.list_keys("") == ["sources/2026-11-29.json"]


def test_missing_root_lists_nothing(tmp_path: Path) -> None:
    assert LocalStore(tmp_path / "absent").list_keys("") == []
