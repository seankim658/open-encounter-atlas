from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

import boto3
import build_basemap
import pytest
from build_basemap import (
    CONFIG_FILE,
    BuildRequest,
    FolderDestination,
    Region,
    build,
    check_build,
    check_max_zoom,
    configured_region,
    destination_from,
    upload,
)
from moto import mock_aws

TILES_BYTES = b"pretend pmtiles archive"


class FakePmtiles:
    """Stand in for the pmtiles tool, writing small tiles wherever extract is told to."""

    def __init__(self) -> None:
        self.commands: list[list[str]] = []

    def __call__(self, command: Sequence[str]) -> str:
        self.commands.append(list(command))
        if command[1] == "extract":
            Path(command[3]).write_bytes(TILES_BYTES)
        return "pmtiles 1.30.0\n"


def a_region() -> Region:
    return configured_region(CONFIG_FILE)


def built(tmp_path: Path) -> Path:
    output = tmp_path / "basemap"
    build(BuildRequest("20261210", 13, output), a_region(), FakePmtiles())
    return output


def test_repository_region_matches_its_configured_digest() -> None:
    region = a_region()
    assert region.path.name == "us48-12nm.geojson"
    assert hashlib.sha256(region.path.read_bytes()).hexdigest() == region.sha256


def test_region_that_does_not_match_its_digest_is_refused(tmp_path: Path) -> None:
    (tmp_path / "region.geojson").write_text("{}")
    config = tmp_path / "detection.toml"
    config.write_text(
        f'[region]\nboundary_file = "region.geojson"\nboundary_sha256 = "{"a" * 64}"\n'
    )
    with pytest.raises(SystemExit, match="must match the SHA-256"):
        configured_region(config)


def test_build_cuts_the_dated_build_to_the_region_and_zoom(tmp_path: Path) -> None:
    pmtiles = FakePmtiles()
    output = tmp_path / "basemap"
    build(BuildRequest("20261210", 13, output), a_region(), pmtiles)
    assert pmtiles.commands[1] == [
        "pmtiles",
        "extract",
        "https://build.protomaps.com/20261210.pmtiles",
        str(output / "us48-z13-20261210.pmtiles"),
        f"--region={a_region().path}",
        "--maxzoom=13",
    ]


def test_build_records_the_source_region_and_tiles_digest(tmp_path: Path) -> None:
    record = json.loads((built(tmp_path) / "basemap.json").read_text())
    assert record["tiles"] == "us48-z13-20261210.pmtiles"
    assert record["source"] == "https://build.protomaps.com/20261210.pmtiles"
    assert record["region_file"] == "config/region/us48-12nm.geojson"
    assert record["region_sha256"] == a_region().sha256
    assert record["sha256"] == hashlib.sha256(TILES_BYTES).hexdigest()
    assert record["bytes"] == len(TILES_BYTES)
    assert record["pmtiles_version"] == "pmtiles 1.30.0"
    assert "OpenStreetMap" in record["attribution"]


@pytest.mark.parametrize("value", ["2026-12-10", "20261310", "latest"])
def test_build_name_must_be_a_date(value: str) -> None:
    with pytest.raises(SystemExit, match=f"YYYYMMDD, got '{value}'"):
        check_build(value)


@pytest.mark.parametrize("value", [-1, 16])
def test_max_zoom_must_be_one_protomaps_holds(value: int) -> None:
    with pytest.raises(SystemExit, match=f"0 to 15, got {value}"):
        check_max_zoom(value)


def test_upload_puts_the_tiles_and_their_record(tmp_path: Path) -> None:
    output = built(tmp_path)
    upload(output, FolderDestination(tmp_path / "public"))
    stored = tmp_path / "public" / "basemap"
    assert (stored / "us48-z13-20261210.pmtiles").read_bytes() == TILES_BYTES
    assert json.loads((stored / "basemap.json").read_text())["tiles"] == "us48-z13-20261210.pmtiles"


def test_upload_refuses_tiles_that_changed_since_the_build(tmp_path: Path) -> None:
    output = built(tmp_path)
    (output / "us48-z13-20261210.pmtiles").write_bytes(b"something else")
    with pytest.raises(SystemExit, match="must match the SHA-256 its record names"):
        upload(output, FolderDestination(tmp_path / "public"))
    assert not (tmp_path / "public").exists()


def test_upload_sends_the_record_last_with_short_caching(tmp_path: Path) -> None:
    output = built(tmp_path)
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket="public-bucket")
        destination = build_basemap.BucketDestination("public-bucket", client)
        upload(output, destination)
        tiles = client.head_object(Bucket="public-bucket", Key="basemap/us48-z13-20261210.pmtiles")
        record = client.head_object(Bucket="public-bucket", Key="basemap/basemap.json")
    assert tiles["CacheControl"] == "public, max-age=31536000, immutable"
    assert record["CacheControl"] == "public, max-age=300"
    assert record["ContentType"] == "application/json"
    assert record["LastModified"] >= tiles["LastModified"]


@pytest.mark.parametrize("url", ["", "s3://", "s3://bucket/folder", "https://example.com", "file:"])
def test_public_store_must_be_a_bucket_or_folder(url: str) -> None:
    with pytest.raises(SystemExit, match="must be s3://BUCKET or file:PATH"):
        destination_from({"ATLAS_PUBLIC_STORAGE_URL": url})


def test_folder_store_is_opened_from_a_file_url(tmp_path: Path) -> None:
    destination = destination_from({"ATLAS_PUBLIC_STORAGE_URL": f"file:{tmp_path}"})
    assert isinstance(destination, FolderDestination)
