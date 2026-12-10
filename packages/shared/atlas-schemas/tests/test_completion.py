from __future__ import annotations

import datetime as dt
import json
from typing import Any

import pytest

from atlas_schemas.completion import (
    CompletionRecord,
    CompletionRecordError,
    ReleaseIdentity,
    completion_record_key,
    outputs_are_current,
    parse_completion_record,
    release_identity,
)
from atlas_schemas.manifest import ReleaseAsset, SourceManifest, SourceStatus

DATE = dt.date(2026, 11, 29)
REPOSITORY = "adsblol/globe_history_2026"
TAG = "v2026.11.29-planes-readsb-prod-0"
DIGEST_AA = "60b59ec5fc4cb7f442592bbc1f0ed13ea4240535296b8c795faf216c55dcc79c"
DIGEST_AB = "c63f10afd3230e85b1962366fe4f86f9e48fb94601505e024c2a02752c85d6f5"
ASSETS = (
    ReleaseAsset(name=f"{TAG}.tar.aa", size=2_000_000_000, sha256=DIGEST_AA),
    ReleaseAsset(name=f"{TAG}.tar.ab", size=1_412_696_576, sha256=DIGEST_AB),
)
AT = dt.datetime(2026, 11, 30, 6, 0, tzinfo=dt.UTC)


def manifest(**changes: Any) -> SourceManifest:
    fields: dict[str, Any] = {
        "date": DATE,
        "status": SourceStatus.OK,
        "fetched_at": AT,
        "allowed_instances": ("readsb-prod-0", "readsb-staging-0"),
        "config_sha256": "0" * 64,
        "pipeline_version": "0.1.0",
        "repository": REPOSITORY,
        "release_tag": TAG,
        "instance": "readsb-prod-0",
        "assets": ASSETS,
    }
    return SourceManifest(**(fields | changes))


def record(**changes: Any) -> CompletionRecord:
    fields: dict[str, Any] = {
        "stage": "extract",
        "date": DATE,
        "completed_at": AT,
        "release": ReleaseIdentity(repository=REPOSITORY, release_tag=TAG, assets=ASSETS),
        "config_sha256": "1" * 64,
        "pipeline_version": "0.1.0+71c15e3",
    }
    return CompletionRecord(**(fields | changes))


def refused(document: dict[str, Any]) -> str:
    raw = json.dumps(document).encode()
    with pytest.raises(CompletionRecordError) as raised:
        parse_completion_record(raw, "runs/extract/2026-11-29.json")
    return str(raised.value)


def test_record_round_trips_through_json() -> None:
    written = record()
    assert parse_completion_record(written.to_json(), "again") == written


def test_record_built_from_the_manifests_release_is_current() -> None:
    assert outputs_are_current(record(), manifest())


def test_no_record_is_not_current() -> None:
    assert not outputs_are_current(None, manifest())


def test_no_manifest_is_not_current() -> None:
    assert not outputs_are_current(record(), None)


def test_record_for_another_date_is_not_current() -> None:
    assert not outputs_are_current(record(date=dt.date(2026, 11, 28)), manifest())


@pytest.mark.parametrize(
    "change",
    [
        {"repository": "adsblol/globe_history_2025"},
        {"release_tag": "v2026.11.29-planes-readsb-staging-0", "instance": "readsb-staging-0"},
        {"assets": (ASSETS[0], ASSETS[1].model_copy(update={"sha256": "f" * 64}))},
        {"assets": (ASSETS[0], ASSETS[1].model_copy(update={"size": 1}))},
        {"assets": ASSETS[:1]},
    ],
)
def test_manifest_naming_another_release_makes_outputs_stale(change: dict[str, Any]) -> None:
    assert not outputs_are_current(record(), manifest(**change))


def test_missing_manifest_makes_outputs_stale() -> None:
    missing = manifest(
        status=SourceStatus.MISSING, repository=None, release_tag=None, instance=None, assets=()
    )
    assert release_identity(missing) is None
    assert not outputs_are_current(record(), missing)


def test_failed_manifest_naming_the_same_release_makes_outputs_stale() -> None:
    failed = manifest(status=SourceStatus.FAILED, instance=None, assets=(), error="bad parts")
    assert release_identity(failed) is None
    assert not outputs_are_current(record(), failed)


def test_asset_without_digest_matches_only_a_manifest_without_one() -> None:
    plain = (ASSETS[0].model_copy(update={"sha256": None}), ASSETS[1])
    built = record(release=ReleaseIdentity(repository=REPOSITORY, release_tag=TAG, assets=plain))
    assert outputs_are_current(built, manifest(assets=plain))
    assert not outputs_are_current(built, manifest())


def test_config_change_alone_keeps_outputs_current() -> None:
    assert outputs_are_current(record(config_sha256="2" * 64), manifest())


def test_release_without_assets_is_refused() -> None:
    document = json.loads(record().to_json())
    document["release"]["assets"] = []
    assert "release.assets" in refused(document)


def test_release_with_duplicate_asset_is_refused() -> None:
    document = json.loads(record().to_json())
    document["release"]["assets"] = [document["release"]["assets"][0]] * 2
    assert "is listed more than once" in refused(document)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"stage": "Extract"}, "stage"),
        ({"completed_at": "2026-11-30T06:00:00"}, "completed_at"),
        ({"config_sha256": "abc"}, "config_sha256"),
        ({"pipeline_version": ""}, "pipeline_version"),
        ({"schema_version": 2}, "schema_version"),
        ({"unexpected": 1}, "unexpected"),
    ],
)
def test_field_errors_name_the_source_and_field(change: dict[str, Any], field: str) -> None:
    message = refused(json.loads(record().to_json()) | change)
    assert f"runs/extract/2026-11-29.json: {field}:" in message


def test_record_key_names_stage_and_date() -> None:
    assert completion_record_key("extract", DATE) == "runs/extract/2026-11-29.json"


def test_record_key_refuses_a_bad_stage_name() -> None:
    with pytest.raises(CompletionRecordError, match="'runs/x'"):
        completion_record_key("runs/x", DATE)
