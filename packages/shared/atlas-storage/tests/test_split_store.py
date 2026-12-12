from __future__ import annotations

from pathlib import Path

import pytest

from atlas_storage.local import LocalStore
from atlas_storage.routing import SplitStore
from atlas_storage.store import ServingHeaders


class HeaderRecorder(LocalStore):
    """A local store that remembers the headers each put was given."""

    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.headers: dict[str, ServingHeaders | None] = {}

    def put(self, key: str, data: bytes, headers: ServingHeaders | None = None) -> None:
        self.headers[key] = headers
        super().put(key, data, headers)


@pytest.fixture
def stores(tmp_path: Path) -> tuple[SplitStore, LocalStore, LocalStore]:
    private = LocalStore(tmp_path / "private")
    public = LocalStore(tmp_path / "public")
    return SplitStore(private, public), private, public


def test_published_key_lands_in_the_public_store_without_its_prefix(
    stores: tuple[SplitStore, LocalStore, LocalStore],
) -> None:
    split, private, public = stores
    split.put("public/ra/events/2026-11-29.parquet", b"published")
    assert public.get("ra/events/2026-11-29.parquet") == b"published"
    assert private.list_keys("") == []
    assert split.get("public/ra/events/2026-11-29.parquet") == b"published"


def test_private_key_never_reaches_the_public_store(
    stores: tuple[SplitStore, LocalStore, LocalStore],
) -> None:
    split, private, public = stores
    for key in ["sources/2026-11-29.json", "publication/notes", "public"]:
        split.put(key, b"private")
    assert public.list_keys("") == []
    assert private.list_keys("") == ["public", "publication/notes", "sources/2026-11-29.json"]


def test_listing_merges_both_stores_under_full_keys(
    stores: tuple[SplitStore, LocalStore, LocalStore],
) -> None:
    split, _, _ = stores
    for key in [
        "points/2026-11-29/part-0.parquet",
        "public/ra/events/2026-11-29.parquet",
        "public/index.json",
        "sources/2026-11-29.json",
    ]:
        split.put(key, b"x")
    assert split.list_keys("p") == [
        "points/2026-11-29/part-0.parquet",
        "public/index.json",
        "public/ra/events/2026-11-29.parquet",
    ]
    assert split.list_keys("public/ra/") == ["public/ra/events/2026-11-29.parquet"]
    assert split.list_keys("sources/") == ["sources/2026-11-29.json"]
    assert len(split.list_keys("")) == 4


def test_headers_reach_the_store_a_key_is_routed_to(tmp_path: Path) -> None:
    public = HeaderRecorder(tmp_path / "public")
    split = SplitStore(LocalStore(tmp_path / "private"), public)
    headers = ServingHeaders("application/json", "public, max-age=300")
    split.put("public/index.json", b"{}", headers)
    assert public.headers == {"index.json": headers}
