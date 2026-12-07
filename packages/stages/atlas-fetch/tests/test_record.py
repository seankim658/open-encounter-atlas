from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from atlas_fetch.github import UpstreamAsset, UpstreamRelease
from atlas_fetch.lookup import Candidate
from atlas_fetch.record import (
    FetchContext,
    build_manifest,
    manifest_assets,
    replacement_reason,
    sha256_of,
)
from atlas_fetch.selection import select_release
from atlas_schemas.manifest import SourceManifest, SourceStatus

RECORDINGS = Path(__file__).parent / "recordings"
REPOSITORY = "adsblol/globe_history_2026"
DATE = dt.date(2026, 11, 29)
FETCHED_AT = dt.datetime(2026, 11, 30, 6, 0, tzinfo=dt.UTC)
CONTEXT = FetchContext(
    allowed_instances=("readsb-prod-0", "readsb-staging-0"),
    config_sha256="c" * 64,
    pipeline_version="0.1.0+bc80e8d",
)
PROD_TAG = "v2026.11.29-planes-readsb-prod-0"
STAGING_TAG = "v2026.11.29-planes-readsb-staging-0"


def recorded(name: str) -> UpstreamRelease:
    body = json.loads((RECORDINGS / f"{name}.json").read_text())["body"]
    return UpstreamRelease.model_validate(body)


PROD = Candidate("readsb-prod-0", REPOSITORY, recorded("release-2026-11-29-prod-0"))
STAGING = Candidate("readsb-staging-0", REPOSITORY, recorded("release-2026-11-29-staging-0"))


def manifest_for(*candidates: Candidate) -> SourceManifest:
    return build_manifest(DATE, select_release(candidates), CONTEXT, FETCHED_AT)


def with_assets(candidate: Candidate, *assets: UpstreamAsset) -> Candidate:
    release = UpstreamRelease(tag_name=candidate.release.tag_name, assets=assets)
    return Candidate(candidate.instance, candidate.repository, release)


def test_ok_manifest_names_the_release_and_its_digests() -> None:
    manifest = manifest_for(PROD, STAGING)

    assert manifest.status is SourceStatus.OK
    assert (manifest.repository, manifest.release_tag, manifest.instance) == (
        REPOSITORY,
        PROD_TAG,
        "readsb-prod-0",
    )
    assert [(asset.name, asset.size) for asset in manifest.assets] == [
        (f"{PROD_TAG}.tar.aa", 2000000000),
        (f"{PROD_TAG}.tar.ab", 1412696576),
    ]
    assert manifest.assets[0].sha256 == (
        "60b59ec5fc4cb7f442592bbc1f0ed13ea4240535296b8c795faf216c55dcc79c"
    )
    assert (manifest.fetched_at, manifest.error) == (FETCHED_AT, None)
    assert manifest.allowed_instances == CONTEXT.allowed_instances
    assert (manifest.config_sha256, manifest.pipeline_version) == ("c" * 64, "0.1.0+bc80e8d")


def test_missing_manifest_names_no_release() -> None:
    manifest = manifest_for()
    assert manifest.status is SourceStatus.MISSING
    assert (manifest.repository, manifest.release_tag, manifest.assets) == (None, None, ())


def test_failed_manifest_carries_the_reason() -> None:
    mixed = Candidate(
        "readsb-staging-0",
        REPOSITORY,
        recorded("release-2026-06-06-staging-0"),
    )
    manifest = build_manifest(dt.date(2026, 6, 6), select_release([mixed]), CONTEXT, FETCHED_AT)
    assert manifest.status is SourceStatus.FAILED
    assert manifest.error is not None
    assert "both a whole .tar and split parts" in manifest.error


def test_assets_are_listed_in_name_order() -> None:
    shuffled = with_assets(
        PROD,
        UpstreamAsset(name=f"{PROD_TAG}.tar.ab", size=5, state="uploaded"),
        UpstreamAsset(name=f"{PROD_TAG}.tar.aa", size=2000000000, state="uploaded"),
    )
    names = [asset.name for asset in manifest_assets(shuffled.release)]
    assert names == [f"{PROD_TAG}.tar.aa", f"{PROD_TAG}.tar.ab"]


def test_only_sha256_digests_are_kept() -> None:
    assert sha256_of("sha256:" + "a" * 64) == "a" * 64
    assert sha256_of("sha512:" + "a" * 128) is None
    assert sha256_of(None) is None


def test_malformed_sha256_digest_names_the_field() -> None:
    bad = with_assets(
        PROD, UpstreamAsset(name=f"{PROD_TAG}.tar", size=5, state="uploaded", digest="sha256:XYZ")
    )
    with pytest.raises(ValidationError, match="sha256"):
        manifest_assets(bad.release)


def test_first_manifest_is_written() -> None:
    assert replacement_reason(None, manifest_for(PROD), [PROD]) == "no manifest is stored"


def test_missing_manifest_is_always_replaced() -> None:
    stored = manifest_for()
    assert replacement_reason(stored, manifest_for(), []) == "the stored manifest is missing"
    assert replacement_reason(stored, manifest_for(PROD), [PROD]) == (
        "the stored manifest is missing"
    )


def test_unchanged_release_keeps_the_stored_manifest() -> None:
    stored = manifest_for(PROD, STAGING)
    assert replacement_reason(stored, manifest_for(PROD, STAGING), [PROD, STAGING]) is None


def test_changed_allowed_instances_replace_the_manifest() -> None:
    stored = manifest_for(PROD).model_copy(update={"allowed_instances": ("readsb-prod-0",)})
    assert replacement_reason(stored, manifest_for(PROD), [PROD]) == (
        "the allowed instances changed"
    )


def test_larger_release_replaces_the_manifest() -> None:
    stored = manifest_for(STAGING)
    fresh = manifest_for(PROD, STAGING)
    assert replacement_reason(stored, fresh, [PROD, STAGING]) == (
        f"{PROD_TAG} is larger than {STAGING_TAG}"
    )


def test_replaced_file_replaces_the_manifest() -> None:
    stored = manifest_for(PROD)
    reuploaded = with_assets(
        PROD,
        *[
            asset.model_copy(update={"digest": "sha256:" + "e" * 64})
            for asset in PROD.release.assets
        ],
    )
    assert replacement_reason(stored, manifest_for(reuploaded), [reuploaded]) == (
        f"the files of {PROD_TAG} changed upstream"
    )


def test_release_that_starts_uploading_again_gives_way_to_a_missing_manifest() -> None:
    stored = manifest_for(PROD)
    growing = with_assets(
        PROD,
        *PROD.release.assets,
        UpstreamAsset(name=f"{PROD_TAG}.tar.ac", size=10, state="starter"),
    )
    fresh = manifest_for(growing)
    assert fresh.status is SourceStatus.MISSING
    assert replacement_reason(stored, fresh, [growing]) == (
        f"the files of {PROD_TAG} changed upstream"
    )


def test_release_gone_from_upstream_keeps_the_stored_manifest() -> None:
    stored = manifest_for(PROD, STAGING)
    assert replacement_reason(stored, manifest_for(STAGING), [STAGING]) is None
    assert replacement_reason(stored, manifest_for(), []) is None
