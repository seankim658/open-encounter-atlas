from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path

import pytest

from atlas_fetch.fetcher import DateFetcher, FailedDateError
from atlas_fetch.github import UpstreamAsset, UpstreamRelease
from atlas_fetch.record import FetchContext
from atlas_records.manifests import load_manifest
from atlas_schemas.manifest import ManifestError, SourceStatus, source_manifest_key
from atlas_storage.local import LocalStore

RECORDINGS = Path(__file__).parent / "recordings"
REPOSITORY = "adsblol/globe_history_2026"
DATE = dt.date(2026, 11, 29)
FIRST_LOOK = dt.datetime(2026, 11, 30, 6, 0, tzinfo=dt.UTC)
SECOND_LOOK = dt.datetime(2026, 12, 1, 6, 0, tzinfo=dt.UTC)
CONTEXT = FetchContext(("readsb-prod-0", "readsb-staging-0"), "c" * 64, "0.1.0")
PROD_TAG = "v2026.11.29-planes-readsb-prod-0"
STAGING_TAG = "v2026.11.29-planes-readsb-staging-0"


def recorded(name: str) -> UpstreamRelease:
    body = json.loads((RECORDINGS / f"{name}.json").read_text())["body"]
    return UpstreamRelease.model_validate(body)


class FakeSource:
    def __init__(self) -> None:
        self.releases: dict[tuple[str, str], UpstreamRelease] = {}

    def publish(self, release: UpstreamRelease) -> None:
        self.releases[(REPOSITORY, release.tag_name)] = release

    def release_by_tag(self, repository: str, tag: str) -> UpstreamRelease | None:
        return self.releases.get((repository, tag))


@pytest.fixture
def store(tmp_path: Path) -> LocalStore:
    return LocalStore(tmp_path)


@pytest.fixture
def source() -> FakeSource:
    return FakeSource()


def test_first_fetch_stores_the_manifest(store: LocalStore, source: FakeSource) -> None:
    source.publish(recorded("release-2026-11-29-prod-0"))
    source.publish(recorded("release-2026-11-29-staging-0"))

    outcome = DateFetcher(source, store, CONTEXT).fetch(DATE, FIRST_LOOK)

    assert (outcome.written, outcome.newly_ok) == (True, True)
    assert load_manifest(store, DATE) == outcome.manifest
    assert outcome.manifest.release_tag == PROD_TAG


def test_unchanged_release_leaves_the_stored_manifest_alone(
    store: LocalStore, source: FakeSource
) -> None:
    source.publish(recorded("release-2026-11-29-prod-0"))
    fetcher = DateFetcher(source, store, CONTEXT)
    first = fetcher.fetch(DATE, FIRST_LOOK)

    again = fetcher.fetch(DATE, SECOND_LOOK)

    assert (again.written, again.newly_ok) == (False, False)
    assert again.manifest == first.manifest
    assert load_manifest(store, DATE) == first.manifest


def test_forced_fetch_rewrites_an_unchanged_manifest(store: LocalStore, source: FakeSource) -> None:
    source.publish(recorded("release-2026-11-29-prod-0"))
    fetcher = DateFetcher(source, store, CONTEXT)
    fetcher.fetch(DATE, FIRST_LOOK)

    forced = fetcher.fetch(DATE, SECOND_LOOK, force=True)

    assert (forced.written, forced.newly_ok) == (True, False)
    stored = load_manifest(store, DATE)
    assert stored is not None
    assert stored.fetched_at == SECOND_LOOK


def test_missing_date_becomes_ok_when_its_release_arrives(
    store: LocalStore, source: FakeSource
) -> None:
    fetcher = DateFetcher(source, store, CONTEXT)
    missing = fetcher.fetch(DATE, FIRST_LOOK)
    assert (missing.manifest.status, missing.written, missing.newly_ok) == (
        SourceStatus.MISSING,
        True,
        False,
    )

    source.publish(recorded("release-2026-11-29-staging-0"))
    arrived = fetcher.fetch(DATE, SECOND_LOOK)

    assert (arrived.manifest.release_tag, arrived.newly_ok) == (STAGING_TAG, True)


def test_failed_date_is_stored_and_raised(store: LocalStore, source: FakeSource) -> None:
    source.publish(recorded("release-2026-06-06-staging-0"))
    date = dt.date(2026, 6, 6)

    with pytest.raises(FailedDateError, match=r"2026-06-06 has no usable release: v2026\.06\.06"):
        DateFetcher(source, store, CONTEXT).fetch(date, FIRST_LOOK)

    stored = load_manifest(store, date)
    assert stored is not None
    assert stored.status is SourceStatus.FAILED


def test_passed_over_releases_are_logged(
    store: LocalStore, source: FakeSource, caplog: pytest.LogCaptureFixture
) -> None:
    source.publish(recorded("release-2026-11-29-prod-0"))
    source.publish(
        UpstreamRelease(
            tag_name=STAGING_TAG,
            assets=(UpstreamAsset(name=f"{STAGING_TAG}.tar.aa", size=5, state="starter"),),
        )
    )
    with caplog.at_level(logging.INFO, logger="atlas_fetch"):
        DateFetcher(source, store, CONTEXT).fetch(DATE, FIRST_LOOK)
    assert f"2026-11-29 passed over {STAGING_TAG}, which is still uploading" in caplog.text
    assert "2026-11-29 recorded as ok, since no manifest is stored" in caplog.text


def test_unreadable_stored_manifest_fails_the_date(store: LocalStore, source: FakeSource) -> None:
    store.put(source_manifest_key(DATE), b"{not json")
    with pytest.raises(ManifestError, match=r"sources/2026-11-29\.json"):
        DateFetcher(source, store, CONTEXT).fetch(DATE, FIRST_LOOK)
