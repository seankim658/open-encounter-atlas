from __future__ import annotations

from collections.abc import Callable, Iterator

import boto3
import pytest
from moto import mock_aws
from mypy_boto3_s3 import S3Client

from atlas_storage.s3 import S3Store
from atlas_storage.store import ServingHeaders, StorageError


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[S3Client]:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket="atlas-test")
        yield s3


def test_listing_follows_every_page(client: S3Client) -> None:
    store = S3Store(client, "atlas-test")
    for number in range(1001):
        store.put(f"points/2026-11-29/part-{number:04d}.parquet", b"")
    keys = store.list_keys("points/")
    assert len(keys) == 1001
    assert keys[-1] == "points/2026-11-29/part-1000.parquet"


def test_object_is_stored_at_its_key(client: S3Client) -> None:
    S3Store(client, "atlas-test").put("sources/2026-11-29.json", b"x")
    body = client.get_object(Bucket="atlas-test", Key="sources/2026-11-29.json")["Body"]
    assert body.read() == b"x"


def test_headers_given_with_a_put_are_kept_with_the_object(client: S3Client) -> None:
    headers = ServingHeaders("application/json", "public, max-age=300")
    S3Store(client, "atlas-test").put("index.json", b"{}", headers)
    stored = client.head_object(Bucket="atlas-test", Key="index.json")
    assert (stored["ContentType"], stored["CacheControl"]) == (
        "application/json",
        "public, max-age=300",
    )


@pytest.mark.parametrize(
    "operation",
    ["get", "put", "exists", "list_keys", "delete"],
)
def test_failure_names_the_operation_key_and_bucket(client: S3Client, operation: str) -> None:
    store = S3Store(client, "absent-bucket")
    calls: dict[str, Callable[[], object]] = {
        "get": lambda: store.get("k"),
        "put": lambda: store.put("k", b"x"),
        "exists": lambda: store.exists("k"),
        "list_keys": lambda: store.list_keys("k"),
        "delete": lambda: store.delete("k"),
    }
    with pytest.raises(StorageError, match="'k' in bucket absent-bucket failed"):
        calls[operation]()
