"""Behaviour every object store must share, run against each backend."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

from atlas_storage.local import LocalStore
from atlas_storage.routing import SplitStore
from atlas_storage.s3 import S3Store
from atlas_storage.store import InvalidKeyError, ObjectNotFoundError, ObjectStore, ServingHeaders

BAD_KEYS = [
    "",
    "/a",
    "a/",
    "a//b",
    "../x",
    "a/../b",
    ".hidden",
    "a/.tmp",
    "a b",
    "a\\b",
    "x" * 1025,
]


@pytest.fixture(params=["local", "s3", "split"])
def store(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[ObjectStore]:
    if request.param == "local":
        yield LocalStore(tmp_path / "store")
        return
    if request.param == "split":
        yield SplitStore(LocalStore(tmp_path / "private"), LocalStore(tmp_path / "public"))
        return
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket="atlas-test")
        yield S3Store(client, "atlas-test")


def test_put_then_get_returns_the_bytes(store: ObjectStore) -> None:
    store.put("sources/2026-11-29.json", b'{"status": "ok"}\n')
    assert store.get("sources/2026-11-29.json") == b'{"status": "ok"}\n'


def test_put_with_headers_stores_the_bytes(store: ObjectStore) -> None:
    store.put("public/index.json", b"{}", ServingHeaders("application/json", "no-cache"))
    assert store.get("public/index.json") == b"{}"


def test_put_replaces_the_whole_object(store: ObjectStore) -> None:
    store.put("a/b.bin", b"a much longer first version")
    store.put("a/b.bin", b"short")
    assert store.get("a/b.bin") == b"short"


def test_empty_object_round_trips(store: ObjectStore) -> None:
    store.put("empty", b"")
    assert store.get("empty") == b""


def test_get_of_a_missing_key_names_it(store: ObjectStore) -> None:
    with pytest.raises(
        ObjectNotFoundError, match=re.escape("no object is stored at sources/absent.json")
    ):
        store.get("sources/absent.json")


def test_a_prefix_of_stored_keys_is_not_an_object(store: ObjectStore) -> None:
    store.put("sources/2026-11-29.json", b"x")
    assert not store.exists("sources")
    with pytest.raises(ObjectNotFoundError):
        store.get("sources")


def test_exists_follows_put_and_delete(store: ObjectStore) -> None:
    assert not store.exists("k")
    store.put("k", b"x")
    assert store.exists("k")
    store.delete("k")
    assert not store.exists("k")


def test_delete_of_a_missing_key_is_not_an_error(store: ObjectStore) -> None:
    store.delete("never/stored")


def test_list_keys_filters_by_prefix_and_sorts(store: ObjectStore) -> None:
    for key in [
        "sources/2026-11-30.json",
        "sources/2026-11-29.json",
        "clips/2026-11-29.parquet",
        "sources/2026-12-01.json",
    ]:
        store.put(key, b"x")
    assert store.list_keys("sources/2026-11") == [
        "sources/2026-11-29.json",
        "sources/2026-11-30.json",
    ]
    assert store.list_keys("") == [
        "clips/2026-11-29.parquet",
        "sources/2026-11-29.json",
        "sources/2026-11-30.json",
        "sources/2026-12-01.json",
    ]
    assert store.list_keys("sour") == store.list_keys("sources/")
    assert store.list_keys("points/") == []


@pytest.mark.parametrize("key", BAD_KEYS)
def test_every_operation_refuses_an_invalid_key(store: ObjectStore, key: str) -> None:
    for operation in (store.get, store.exists, store.delete, lambda k: store.put(k, b"x")):
        with pytest.raises(InvalidKeyError):
            operation(key)


@pytest.mark.parametrize("prefix", ["/", "../", "a/../", "a//"])
def test_list_keys_refuses_an_invalid_prefix(store: ObjectStore, prefix: str) -> None:
    with pytest.raises(InvalidKeyError):
        store.list_keys(prefix)
