"""Fixtures for extraction tests, built on extract_release_kit."""

from __future__ import annotations

from pathlib import Path

import pytest
from extract_release_kit import FakeRelease, ok_manifest, release_tar

from atlas_records.manifests import save_manifest
from atlas_storage.local import LocalStore


@pytest.fixture
def release() -> FakeRelease:
    return FakeRelease(release_tar())


@pytest.fixture
def store(tmp_path: Path, release: FakeRelease) -> LocalStore:
    """Return a private store holding an ok manifest for DATE that names RELEASE."""
    private = LocalStore(tmp_path / "private")
    save_manifest(private, ok_manifest(release.assets()))
    return private
