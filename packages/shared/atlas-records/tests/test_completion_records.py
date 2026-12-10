from __future__ import annotations

import datetime as dt
import logging
from pathlib import Path

import pytest

from atlas_records.completions import (
    dates_to_build,
    load_completion_record,
    save_completion_record,
)
from atlas_records.manifests import save_manifest
from atlas_schemas.completion import CompletionRecord, release_identity
from atlas_schemas.manifest import ReleaseAsset, SourceManifest, SourceStatus
from atlas_storage.local import LocalStore

TODAY = dt.date(2026, 12, 10)
STAGE = "extract"
AT = dt.datetime(2026, 12, 10, 6, 0, tzinfo=dt.UTC)


def days_ago(days: int) -> dt.date:
    return TODAY - dt.timedelta(days=days)


def manifest(
    date: dt.date, status: SourceStatus = SourceStatus.OK, size: int = 100
) -> SourceManifest:
    tag = f"v{date:%Y.%m.%d}-planes-readsb-prod-0"
    common = {
        "date": date,
        "status": status,
        "fetched_at": AT,
        "allowed_instances": ("readsb-prod-0", "readsb-staging-0"),
        "config_sha256": "0" * 64,
        "pipeline_version": "0.1.0",
    }
    if status is not SourceStatus.OK:
        return SourceManifest(**common)
    return SourceManifest(
        **common,
        repository="adsblol/globe_history_2026",
        release_tag=tag,
        instance="readsb-prod-0",
        assets=(ReleaseAsset(name=f"{tag}.tar", size=size, sha256=None),),
    )


def record_for(
    built_from: SourceManifest, stage: str = STAGE, completed_at: dt.datetime = AT
) -> CompletionRecord:
    release = release_identity(built_from)
    assert release is not None
    return CompletionRecord(
        stage=stage,
        date=built_from.date,
        completed_at=completed_at,
        release=release,
        config_sha256="1" * 64,
        pipeline_version="0.1.0+abc1234",
    )


@pytest.fixture
def store(tmp_path: Path) -> LocalStore:
    return LocalStore(tmp_path)


def test_saved_record_loads_back(store: LocalStore) -> None:
    record = record_for(manifest(days_ago(1)))
    save_completion_record(store, record)
    assert load_completion_record(store, STAGE, days_ago(1)) == record
    assert store.exists("runs/extract/2026-12-09.json")


def test_date_without_a_record_loads_as_none(store: LocalStore) -> None:
    assert load_completion_record(store, STAGE, days_ago(1)) is None


def test_ok_dates_without_current_outputs_are_built_newest_first(store: LocalStore) -> None:
    for days in (1, 2, 3, 4):
        save_manifest(store, manifest(days_ago(days)))
    save_completion_record(store, record_for(manifest(days_ago(2))))
    save_completion_record(store, record_for(manifest(days_ago(3), size=99)))
    assert dates_to_build(store, STAGE, TODAY) == [days_ago(1), days_ago(3), days_ago(4)]


def test_dates_without_an_ok_manifest_are_not_built(store: LocalStore) -> None:
    save_manifest(store, manifest(days_ago(1), SourceStatus.MISSING))
    save_manifest(store, manifest(days_ago(3)))
    assert dates_to_build(store, STAGE, TODAY) == [days_ago(3)]


def test_only_the_30_dates_before_today_are_looked_at(store: LocalStore) -> None:
    for days in (0, 30, 31):
        save_manifest(store, manifest(days_ago(days)))
    assert dates_to_build(store, STAGE, TODAY) == [days_ago(30)]


def test_records_of_another_stage_do_not_count(store: LocalStore) -> None:
    save_manifest(store, manifest(days_ago(1)))
    other = record_for(manifest(days_ago(1))).model_copy(update={"stage": "ra"})
    save_completion_record(store, other)
    assert dates_to_build(store, STAGE, TODAY) == [days_ago(1)]


def test_unreadable_record_is_logged_and_its_date_built(
    store: LocalStore, caplog: pytest.LogCaptureFixture
) -> None:
    save_manifest(store, manifest(days_ago(1)))
    store.put("runs/extract/2026-12-09.json", b"not json")
    with caplog.at_level(logging.WARNING):
        assert dates_to_build(store, STAGE, TODAY) == [days_ago(1)]
    assert "2026-12-09 will be built again because its record cannot be read" in caplog.text


LATER = AT + dt.timedelta(minutes=30)


def test_later_stage_waits_for_the_earlier_stage_to_build_a_date(store: LocalStore) -> None:
    for days in (1, 2, 3):
        save_manifest(store, manifest(days_ago(days)))
    save_completion_record(store, record_for(manifest(days_ago(2))))
    save_completion_record(store, record_for(manifest(days_ago(3), size=99)))
    assert dates_to_build(store, "ra", TODAY, after=STAGE) == [days_ago(2)]


def test_later_stage_built_after_the_earlier_one_is_current(store: LocalStore) -> None:
    built = manifest(days_ago(1))
    save_manifest(store, built)
    save_completion_record(store, record_for(built))
    save_completion_record(store, record_for(built, "ra", LATER))
    assert dates_to_build(store, "ra", TODAY, after=STAGE) == []


def test_later_stage_builds_again_when_the_earlier_one_rebuilt_the_date(
    store: LocalStore,
) -> None:
    built = manifest(days_ago(1))
    save_manifest(store, built)
    save_completion_record(store, record_for(built, "ra", AT))
    save_completion_record(store, record_for(built, STAGE, LATER))
    assert dates_to_build(store, "ra", TODAY, after=STAGE) == [days_ago(1)]


def test_later_stage_builds_again_when_its_own_release_is_outdated(store: LocalStore) -> None:
    built = manifest(days_ago(1))
    save_manifest(store, built)
    save_completion_record(store, record_for(built))
    save_completion_record(store, record_for(manifest(days_ago(1), size=99), "ra", LATER))
    assert dates_to_build(store, "ra", TODAY, after=STAGE) == [days_ago(1)]


def test_unreadable_earlier_record_is_logged_and_its_date_waits(
    store: LocalStore, caplog: pytest.LogCaptureFixture
) -> None:
    save_manifest(store, manifest(days_ago(1)))
    store.put("runs/extract/2026-12-09.json", b"not json")
    with caplog.at_level(logging.WARNING):
        assert dates_to_build(store, "ra", TODAY, after=STAGE) == []
    assert "2026-12-09 waits for extract, whose record cannot be read" in caplog.text
