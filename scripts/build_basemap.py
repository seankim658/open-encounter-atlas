# /// script
# requires-python = ">=3.12"
# dependencies = ["boto3==1.44.19"]
# ///
"""Build the site's basemap, OpenStreetMap vector tiles cut to the region, and upload it.

The tiles are cut from a dated Protomaps daily build with the pmtiles tool,
using the region boundary the detection config names. Protomaps keeps each
daily build for about a week, so the record written beside the tiles names
the build they came from.

Each build gets a file name of its own, and basemap/basemap.json in the
public store names the current one. A reader never mixes byte ranges of two
builds, and the record goes up last, so it never names a file that is not
there yet.

Run it with uv, which installs its dependencies apart from the project's.
The pmtiles tool must be on PATH. Upload reads the public store from
ATLAS_PUBLIC_STORAGE_URL, as s3://BUCKET or file:PATH, with
ATLAS_S3_ENDPOINT_URL and the AWS_ keys for a bucket.

uv run scripts/build_basemap.py build 20261210 OUTPUT_DIR
uv run --env-file .env scripts/build_basemap.py upload OUTPUT_DIR
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import boto3

REPOSITORY = Path(__file__).resolve().parents[1]
CONFIG_FILE = REPOSITORY / "config" / "detection.toml"
SOURCE_URL = "https://build.protomaps.com/{build}.pmtiles"
RECORD_NAME = "basemap.json"
STORE_FOLDER = "basemap/"
DEFAULT_MAX_ZOOM = 13
HIGHEST_ZOOM = 15
"""The deepest zoom Protomaps builds hold."""
ATTRIBUTION = "Protomaps © OpenStreetMap contributors"
TILES_CACHE = "public, max-age=31536000, immutable"
RECORD_CACHE = "public, max-age=300"

Runner = Callable[[Sequence[str]], str]
"""Run a command and return its standard output, raising CalledProcessError on failure."""


@dataclass(frozen=True)
class Region:
    path: Path
    sha256: str


@dataclass(frozen=True)
class BuildRequest:
    build: str
    max_zoom: int
    output_dir: Path


def run_command(command: Sequence[str]) -> str:
    completed = subprocess.run(command, check=True, capture_output=True, text=True)  # noqa: S603
    return completed.stdout


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def configured_region(config_file: Path) -> Region:
    """Return the region boundary CONFIG_FILE names, refusing one that differs from its digest."""
    region = tomllib.loads(config_file.read_text(encoding="utf-8"))["region"]
    path = config_file.parent / region["boundary_file"]
    actual = file_sha256(path)
    if actual != region["boundary_sha256"]:
        raise SystemExit(
            f"build_basemap: {path} must match the SHA-256 {config_file} names, "
            f"{region['boundary_sha256']}, got {actual}"
        )
    return Region(path, actual)


def check_build(build: str) -> str:
    """Return BUILD, a Protomaps build name such as 20261210, or refuse it."""
    try:
        dt.datetime.strptime(build, "%Y%m%d")
    except ValueError:
        raise SystemExit(
            f"build_basemap: a build must be a date as YYYYMMDD, got {build!r}"
        ) from None
    return build


def check_max_zoom(max_zoom: int) -> int:
    if not 0 <= max_zoom <= HIGHEST_ZOOM:
        raise SystemExit(f"build_basemap: max zoom must be 0 to {HIGHEST_ZOOM}, got {max_zoom}")
    return max_zoom


def tiles_name(build: str, max_zoom: int) -> str:
    return f"us48-z{max_zoom}-{build}.pmtiles"


def extract_command(request: BuildRequest, region: Region) -> list[str]:
    return [
        "pmtiles",
        "extract",
        SOURCE_URL.format(build=request.build),
        str(request.output_dir / tiles_name(request.build, request.max_zoom)),
        f"--region={region.path}",
        f"--maxzoom={request.max_zoom}",
    ]


def build(request: BuildRequest, region: Region, run: Runner) -> dict[str, Any]:
    """Cut the tiles REQUEST names and write their record beside them, returning the record."""
    request.output_dir.mkdir(parents=True, exist_ok=True)
    version = run(["pmtiles", "version"]).strip()
    run(extract_command(request, region))
    tiles = request.output_dir / tiles_name(request.build, request.max_zoom)
    record = {
        "tiles": tiles.name,
        "source": SOURCE_URL.format(build=request.build),
        "max_zoom": request.max_zoom,
        "region_file": region.path.relative_to(REPOSITORY).as_posix(),
        "region_sha256": region.sha256,
        "pmtiles_version": version,
        "sha256": file_sha256(tiles),
        "bytes": tiles.stat().st_size,
        "attribution": ATTRIBUTION,
        "licence": "ODbL 1.0",
    }
    (request.output_dir / RECORD_NAME).write_text(json.dumps(record, indent=2) + "\n")
    return record


class Destination(Protocol):
    """Where upload puts files, a bucket or a local folder standing in for one."""

    def put(self, source: Path, key: str, content_type: str, cache_control: str) -> None: ...


class BucketDestination:
    def __init__(self, bucket: str, client: Any) -> None:
        self._bucket = bucket
        self._client = client

    def put(self, source: Path, key: str, content_type: str, cache_control: str) -> None:
        extra = {"ContentType": content_type, "CacheControl": cache_control}
        self._client.upload_file(str(source), self._bucket, key, ExtraArgs=extra)


class FolderDestination:
    def __init__(self, root: Path) -> None:
        self._root = root

    def put(self, source: Path, key: str, content_type: str, cache_control: str) -> None:
        target = self._root / key
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def destination_from(environment: Mapping[str, str]) -> Destination:
    """Open the public store ATLAS_PUBLIC_STORAGE_URL names."""
    url = environment.get("ATLAS_PUBLIC_STORAGE_URL", "")
    bucket = url.removeprefix("s3://").rstrip("/")
    if url.startswith("s3://") and bucket and "/" not in bucket:
        endpoint = environment.get("ATLAS_S3_ENDPOINT_URL") or None
        return BucketDestination(bucket, boto3.client("s3", endpoint_url=endpoint))
    if url.startswith("file:") and url.removeprefix("file:"):
        return FolderDestination(Path(url.removeprefix("file:")))
    raise SystemExit(
        f"build_basemap: ATLAS_PUBLIC_STORAGE_URL must be s3://BUCKET or file:PATH, got {url!r}"
    )


def upload(output_dir: Path, destination: Destination) -> dict[str, Any]:
    """Upload the tiles OUTPUT_DIR's record names, then the record, returning the record."""
    record: dict[str, Any] = json.loads((output_dir / RECORD_NAME).read_text())
    tiles = output_dir / record["tiles"]
    actual = file_sha256(tiles)
    if actual != record["sha256"]:
        raise SystemExit(
            f"build_basemap: {tiles} must match the SHA-256 its record names, "
            f"{record['sha256']}, got {actual}"
        )
    destination.put(tiles, STORE_FOLDER + tiles.name, "application/octet-stream", TILES_CACHE)
    destination.put(
        output_dir / RECORD_NAME, STORE_FOLDER + RECORD_NAME, "application/json", RECORD_CACHE
    )
    return record


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build and upload the site's basemap.")
    commands = parser.add_subparsers(dest="command", required=True)
    build_parser = commands.add_parser("build", help="cut the region's tiles from a daily build")
    build_parser.add_argument("build", help="the Protomaps build to cut from, as YYYYMMDD")
    build_parser.add_argument("output_dir", type=Path, help="where to write the tiles and record")
    build_parser.add_argument("--max-zoom", type=int, default=DEFAULT_MAX_ZOOM)
    upload_parser = commands.add_parser("upload", help="upload a build to the public store")
    upload_parser.add_argument("output_dir", type=Path, help="a folder build wrote")
    return parser.parse_args(argv)


def run_build(arguments: argparse.Namespace) -> None:
    request = BuildRequest(
        check_build(arguments.build), check_max_zoom(arguments.max_zoom), arguments.output_dir
    )
    try:
        record = build(request, configured_region(CONFIG_FILE), run_command)
    except FileNotFoundError as error:
        raise SystemExit(f"build_basemap: the pmtiles tool must be on PATH ({error})") from error
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"build_basemap: {' '.join(error.cmd)} failed: {error.stderr}") from error
    print(f"built {record['tiles']}, {record['bytes']:,} bytes, SHA-256 {record['sha256']}")


def main(argv: Sequence[str] | None = None) -> None:
    arguments = parse_arguments(argv)
    if arguments.command == "build":
        run_build(arguments)
        return
    record = upload(arguments.output_dir, destination_from(os.environ))
    print(f"uploaded {STORE_FOLDER}{record['tiles']} and {STORE_FOLDER}{RECORD_NAME}")


if __name__ == "__main__":
    main()
