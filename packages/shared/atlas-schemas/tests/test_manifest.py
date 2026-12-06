from __future__ import annotations

import datetime as dt
import json
from typing import Any

import pytest

from atlas_schemas.manifest import (
    ManifestError,
    SourceStatus,
    parse_source_manifest,
    source_manifest_key,
)

DIGEST_AA = "60b59ec5fc4cb7f442592bbc1f0ed13ea4240535296b8c795faf216c55dcc79c"
DIGEST_AB = "c63f10afd3230e85b1962366fe4f86f9e48fb94601505e024c2a02752c85d6f5"


def ok_document() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "date": "2026-11-29",
        "status": "ok",
        "fetched_at": "2026-11-30T04:00:00Z",
        "allowed_instances": ["readsb-prod-0", "readsb-staging-0"],
        "config_sha256": "0" * 64,
        "pipeline_version": "0.1.0",
        "repository": "adsblol/globe_history_2026",
        "release_tag": "v2026.11.29-planes-readsb-prod-0",
        "instance": "readsb-prod-0",
        "assets": [
            {
                "name": "v2026.11.29-planes-readsb-prod-0.tar.aa",
                "size": 2000000000,
                "sha256": DIGEST_AA,
            },
            {
                "name": "v2026.11.29-planes-readsb-prod-0.tar.ab",
                "size": 1412696576,
                "sha256": DIGEST_AB,
            },
        ],
        "error": None,
    }


def parse(document: dict[str, Any]) -> Any:
    return parse_source_manifest(json.dumps(document).encode(), "sources/2026-11-29.json")


def refused(document: dict[str, Any]) -> str:
    with pytest.raises(ManifestError) as raised:
        parse(document)
    return str(raised.value)


def test_ok_manifest_round_trips_through_json() -> None:
    manifest = parse(ok_document())
    assert manifest.status is SourceStatus.OK
    assert sum(asset.size for asset in manifest.assets) == 3412696576
    assert parse_source_manifest(manifest.to_json(), "again") == manifest


def test_missing_manifest_names_no_release() -> None:
    document = ok_document() | {
        "status": "missing",
        "repository": None,
        "release_tag": None,
        "instance": None,
        "assets": [],
    }
    assert parse(document).status is SourceStatus.MISSING
    assert "a missing manifest names no release" in refused(
        document | {"assets": ok_document()["assets"]}
    )
    assert "a missing manifest names no release" in refused(
        document | {"repository": "adsblol/globe_history_2026"}
    )


def test_failed_manifest_needs_a_reason_and_may_name_its_release() -> None:
    document = ok_document() | {"status": "failed", "error": "asset state is starter"}
    assert parse(document).error == "asset state is starter"
    assert "a failed manifest says why in error" in refused(document | {"error": None})


def test_failed_manifest_without_a_chosen_release_names_none() -> None:
    document = ok_document() | {
        "status": "failed",
        "repository": None,
        "release_tag": None,
        "instance": None,
        "assets": [],
        "error": "GitHub answered 500",
    }
    assert parse(document).release_tag is None


def test_failed_manifest_names_its_repository_and_tag_together() -> None:
    document = ok_document() | {"status": "failed", "error": "mixed assets"}
    expected = "a failed manifest names its repository and release_tag together"
    assert expected in refused(document | {"repository": None})
    assert expected in refused(document | {"release_tag": None})


def test_ok_manifest_without_a_repository_is_refused() -> None:
    assert "an ok manifest names its repository, release_tag and instance" in refused(
        ok_document() | {"repository": None}
    )


def test_ok_manifest_breaking_every_rule_lists_every_problem() -> None:
    document = ok_document() | {
        "release_tag": None,
        "instance": "readsb-mlatonly-0",
        "assets": [],
        "error": "oops",
    }
    message = refused(document)
    for problem in [
        "an ok manifest names its repository, release_tag and instance",
        "an ok manifest lists at least one asset",
        "instance readsb-mlatonly-0 is not in allowed_instances",
        "an ok manifest has no error",
    ]:
        assert problem in message


def test_duplicate_asset_is_refused() -> None:
    assets = ok_document()["assets"]
    assert "is listed more than once" in refused(ok_document() | {"assets": [assets[0], assets[0]]})


def test_asset_without_digest_is_allowed() -> None:
    assets = [{**ok_document()["assets"][0], "sha256": None}]
    assert parse(ok_document() | {"assets": assets}).assets[0].sha256 is None


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"fetched_at": "2026-11-30T04:00:00"}, "fetched_at: Input should have timezone info"),
        ({"config_sha256": "ABC"}, "config_sha256: String should match pattern"),
        ({"repository": "globe_history_2026"}, "repository: String should match pattern"),
        ({"schema_version": 2}, "schema_version: Input should be 1"),
        ({"status": "partial"}, "status: Input should be 'ok', 'missing' or 'failed'"),
        ({"surprise": True}, "surprise: Extra inputs are not permitted"),
    ],
)
def test_field_errors_name_the_source_and_field(change: dict[str, Any], expected: str) -> None:
    message = refused(ok_document() | change)
    assert message.startswith("sources/2026-11-29.json: ")
    assert expected in message


def test_negative_asset_size_names_the_asset_field() -> None:
    assets = [{**ok_document()["assets"][0], "size": -1}]
    assert "assets.0.size: Input should be greater than or equal to 0, got -1" in refused(
        ok_document() | {"assets": assets}
    )


def test_malformed_json_is_refused() -> None:
    with pytest.raises(ManifestError, match="Invalid JSON"):
        parse_source_manifest(b"{", "sources/2026-11-29.json")


def test_manifest_key_uses_the_iso_date() -> None:
    assert source_manifest_key(dt.date(2026, 11, 29)) == "sources/2026-11-29.json"
