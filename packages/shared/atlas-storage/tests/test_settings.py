from __future__ import annotations

import re
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

from atlas_storage.settings import (
    FileLocation,
    S3Location,
    StorageSettingsError,
    open_storage,
    parse_location,
    settings_from_environment,
)


def test_file_urls_resolve_absolute_and_relative_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert parse_location("V", "file:data/private") == FileLocation(tmp_path / "data/private")
    assert parse_location("V", f"file://{tmp_path}/x") == FileLocation(tmp_path / "x")


def test_s3_url_names_a_bucket() -> None:
    assert parse_location("V", "s3://atlas-private") == S3Location("atlas-private")
    assert parse_location("V", "s3://atlas-private/") == S3Location("atlas-private")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (
            "data/private",
            "V must be s3://BUCKET or file:PATH with nothing else, got 'data/private'",
        ),
        ("s3://atlas/private", "V must be s3://BUCKET or file:PATH with nothing else"),
        ("https://example.com", "V must be s3://BUCKET or file:PATH"),
        ("file://host/data", "V must be s3://BUCKET or file:PATH"),
        ("s3://Atlas_Bucket", "V names 'Atlas_Bucket', which is not a bucket name"),
        ("s3://atlas?x=1", "V must not hold a query or fragment"),
    ],
)
def test_bad_location_is_refused_with_the_variable_and_value(value: str, expected: str) -> None:
    with pytest.raises(StorageSettingsError, match=re.escape(expected)):
        parse_location("V", value)


def test_every_missing_setting_is_reported_at_once() -> None:
    with pytest.raises(StorageSettingsError) as raised:
        settings_from_environment({"ATLAS_S3_ENDPOINT_URL": "r2.example.com"})
    assert str(raised.value) == (
        "ATLAS_STORAGE_URL is not set; ATLAS_PUBLIC_STORAGE_URL is not set; "
        "ATLAS_S3_ENDPOINT_URL must be an http or https URL, got 'r2.example.com'"
    )


@pytest.mark.parametrize(
    ("private", "public"),
    [
        ("s3://atlas-data", "s3://atlas-data"),
        ("file:/srv/atlas", "file:/srv/atlas/public"),
        ("file:/srv/atlas/private", "file:/srv/atlas"),
        ("file:/srv/atlas", "file:/srv/atlas"),
    ],
)
def test_public_store_must_not_share_space_with_the_private_one(private: str, public: str) -> None:
    environment = {"ATLAS_STORAGE_URL": private, "ATLAS_PUBLIC_STORAGE_URL": public}
    with pytest.raises(
        StorageSettingsError, match="ATLAS_STORAGE_URL and ATLAS_PUBLIC_STORAGE_URL"
    ):
        settings_from_environment(environment)


def test_empty_endpoint_means_none() -> None:
    settings = settings_from_environment(
        {
            "ATLAS_STORAGE_URL": "s3://atlas-private",
            "ATLAS_PUBLIC_STORAGE_URL": "s3://atlas-public",
            "ATLAS_S3_ENDPOINT_URL": "",
        }
    )
    assert settings.s3_endpoint_url is None


def test_local_storage_opens_with_public_keys_apart(tmp_path: Path) -> None:
    storage = open_storage(
        settings_from_environment(
            {
                "ATLAS_STORAGE_URL": f"file:{tmp_path}/private",
                "ATLAS_PUBLIC_STORAGE_URL": f"file:{tmp_path}/public",
            }
        )
    )
    storage.put("sources/2026-11-29.json", b"private")
    storage.put("public/index.json", b"published")
    assert (tmp_path / "private/sources/2026-11-29.json").read_bytes() == b"private"
    assert (tmp_path / "public/index.json").read_bytes() == b"published"


def test_s3_storage_opens_with_one_bucket_each(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        for bucket in ("atlas-private", "atlas-public"):
            client.create_bucket(Bucket=bucket)
        storage = open_storage(
            settings_from_environment(
                {
                    "ATLAS_STORAGE_URL": "s3://atlas-private",
                    "ATLAS_PUBLIC_STORAGE_URL": "s3://atlas-public",
                }
            )
        )
        storage.put("public/index.json", b"published")
        storage.put("sources/2026-11-29.json", b"private")
        public = client.list_objects_v2(Bucket="atlas-public")["Contents"]
        private = client.list_objects_v2(Bucket="atlas-private")["Contents"]
        assert [item["Key"] for item in public] == ["index.json"]
        assert [item["Key"] for item in private] == ["sources/2026-11-29.json"]
