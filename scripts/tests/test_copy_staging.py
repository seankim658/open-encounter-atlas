from __future__ import annotations

import json
from pathlib import Path

import pytest
from build_site_fixtures import DEFAULT_OUTPUT as SITE_FIXTURES
from copy_staging import StagingCopyError, copy_staging

from atlas_storage.local import LocalStore

PUBLISHED = SITE_FIXTURES / "published"
EVENTS = "ra/events/2026-11-29.parquet"


def staged_store(root: Path) -> LocalStore:
    """Return a private store whose staging holds the site's published fixtures."""
    store = LocalStore(root)
    for path in sorted(PUBLISHED.rglob("*")):
        if path.is_file():
            store.put("staging/" + path.relative_to(PUBLISHED).as_posix(), path.read_bytes())
    return store


def files_under(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_copies_every_staged_file_in_the_published_layout(tmp_path: Path) -> None:
    store = staged_store(tmp_path / "private")

    report = copy_staging(store, tmp_path / "copy")

    assert files_under(tmp_path / "copy") == files_under(PUBLISHED)
    assert report.reused == 0
    assert report.downloaded == len(files_under(PUBLISHED))


def test_reuses_files_that_still_match_the_index(tmp_path: Path) -> None:
    store = staged_store(tmp_path / "private")
    copy_staging(store, tmp_path / "copy")

    report = copy_staging(store, tmp_path / "copy")

    assert report.reused == 8
    assert files_under(tmp_path / "copy") == files_under(PUBLISHED)


def test_removes_files_no_longer_staged(tmp_path: Path) -> None:
    store = staged_store(tmp_path / "private")
    store.put("staging/ra/events/2026-11-26.parquet", b"left over")
    copy_staging(store, tmp_path / "copy")
    store.delete("staging/ra/events/2026-11-26.parquet")

    copy_staging(store, tmp_path / "copy")

    assert not (tmp_path / "copy" / "ra" / "events" / "2026-11-26.parquet").exists()


def restage_index(store: LocalStore, events_sha256: str) -> None:
    """Restage the index as a rebuild writes it before the events file it names."""
    index = json.loads((PUBLISHED / "index.json").read_text())
    for entry in index["entries"]:
        for file in entry["files"]:
            if file["path"] == EVENTS:
                file["sha256"] = events_sha256
    store.put("staging/index.json", json.dumps(index).encode())


def test_fails_when_a_staged_file_differs_from_the_staged_index(tmp_path: Path) -> None:
    store = staged_store(tmp_path / "private")
    restage_index(store, "0" * 64)

    with pytest.raises(StagingCopyError, match=f"{EVENTS} must have the size and SHA-256"):
        copy_staging(store, tmp_path / "copy")

    assert not (tmp_path / "copy").exists()
    assert not (tmp_path / "copy.partial").exists()


def test_keeps_the_earlier_copy_when_a_copy_fails(tmp_path: Path) -> None:
    store = staged_store(tmp_path / "private")
    copy_staging(store, tmp_path / "copy")
    restage_index(store, "0" * 64)

    with pytest.raises(StagingCopyError, match="staging probably changed during the copy"):
        copy_staging(store, tmp_path / "copy")

    assert files_under(tmp_path / "copy") == files_under(PUBLISHED)


def test_reuses_a_file_matching_the_index_even_while_staging_rebuilds_it(tmp_path: Path) -> None:
    store = staged_store(tmp_path / "private")
    copy_staging(store, tmp_path / "copy")
    store.put("staging/" + EVENTS, b"rebuilt, but the index is not yet")

    copy_staging(store, tmp_path / "copy")

    assert files_under(tmp_path / "copy") == files_under(PUBLISHED)


def test_refuses_to_replace_a_folder_that_is_not_a_copy(tmp_path: Path) -> None:
    store = staged_store(tmp_path / "private")
    (tmp_path / "copy").mkdir()
    (tmp_path / "copy" / "notes.txt").write_text("mine")

    with pytest.raises(StagingCopyError, match="must be empty or an earlier staging copy"):
        copy_staging(store, tmp_path / "copy")

    assert (tmp_path / "copy" / "notes.txt").read_text() == "mine"


def test_refuses_staging_without_an_index(tmp_path: Path) -> None:
    store = LocalStore(tmp_path / "private")
    store.put("staging/" + EVENTS, (PUBLISHED / EVENTS).read_bytes())

    with pytest.raises(StagingCopyError, match=r"staging must hold index\.json"):
        copy_staging(store, tmp_path / "copy")


def test_the_copy_holds_the_index_it_was_checked_against(tmp_path: Path) -> None:
    store = staged_store(tmp_path / "private")

    copy_staging(store, tmp_path / "copy")

    index = json.loads((tmp_path / "copy" / "index.json").read_text())
    assert index == json.loads((PUBLISHED / "index.json").read_text())
