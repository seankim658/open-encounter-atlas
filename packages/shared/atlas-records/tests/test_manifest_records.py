from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import pytest

from atlas_records.manifests import load_manifest, save_manifest
from atlas_schemas.manifest import ManifestError, SourceManifest, SourceStatus
from atlas_storage.local import LocalStore

DATE = dt.date(2026, 11, 29)


def missing_manifest() -> SourceManifest:
    return SourceManifest(
        date=DATE,
        status=SourceStatus.MISSING,
        fetched_at=dt.datetime(2026, 11, 30, 6, 0, tzinfo=dt.UTC),
        allowed_instances=("readsb-prod-0", "readsb-staging-0"),
        config_sha256="0" * 64,
        pipeline_version="0.1.0",
    )


def test_saved_manifest_loads_back(tmp_path: Path) -> None:
    store = LocalStore(tmp_path)
    save_manifest(store, missing_manifest())
    assert load_manifest(store, DATE) == missing_manifest()
    assert (tmp_path / "sources" / "2026-11-29.json").exists()


def test_date_without_a_manifest_loads_as_none(tmp_path: Path) -> None:
    assert load_manifest(LocalStore(tmp_path), DATE) is None


def test_unreadable_manifest_names_its_key(tmp_path: Path) -> None:
    store = LocalStore(tmp_path)
    store.put("sources/2026-11-29.json", b"{}")
    with pytest.raises(ManifestError, match=re.escape("sources/2026-11-29.json")):
        load_manifest(store, DATE)
