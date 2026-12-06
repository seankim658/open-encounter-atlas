"""Open the pipeline's storage from settings in the environment.

ATLAS_STORAGE_URL names the private store and ATLAS_PUBLIC_STORAGE_URL the
public one, each as s3://BUCKET or file:PATH. ATLAS_S3_ENDPOINT_URL names an
S3-compatible service such as Cloudflare R2, and is left empty for AWS. S3
credentials come from boto3's usual sources, such as AWS_ACCESS_KEY_ID.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

import boto3
from botocore.config import Config

from atlas_storage.local import LocalStore
from atlas_storage.routing import SplitStore
from atlas_storage.s3 import S3Store
from atlas_storage.store import ObjectStore, StorageError

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

PRIVATE_URL = "ATLAS_STORAGE_URL"
PUBLIC_URL = "ATLAS_PUBLIC_STORAGE_URL"
ENDPOINT_URL = "ATLAS_S3_ENDPOINT_URL"
BUCKET_NAME = re.compile(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")


class StorageSettingsError(StorageError, ValueError):
    """The storage settings in the environment are missing or break a rule."""


@dataclass(frozen=True)
class FileLocation:
    path: Path


@dataclass(frozen=True)
class S3Location:
    bucket: str


Location = FileLocation | S3Location


@dataclass(frozen=True)
class StorageSettings:
    private: Location
    public: Location
    s3_endpoint_url: str | None


def parse_location(variable: str, value: str) -> Location:
    """Read a store URL, naming VARIABLE in any error. A relative file path is taken from here."""
    url = urlsplit(value)
    if url.query or url.fragment:
        raise StorageSettingsError(f"{variable} must not hold a query or fragment, got {value!r}")
    if url.scheme == "file" and url.path and url.netloc in ("", "localhost"):
        return FileLocation(Path(unquote(url.path)).resolve())
    if url.scheme == "s3" and url.path in ("", "/"):
        if not BUCKET_NAME.match(url.netloc):
            raise StorageSettingsError(
                f"{variable} names {url.netloc!r}, which is not a bucket name"
            )
        return S3Location(url.netloc)
    raise StorageSettingsError(
        f"{variable} must be s3://BUCKET or file:PATH with nothing else, got {value!r}"
    )


def separation_problem(private: Location, public: Location) -> str | None:
    """Say why the public store would share space with the private one, if it would."""
    if same_bucket(private, public):
        return f"{PRIVATE_URL} and {PUBLIC_URL} must name different buckets"
    if nested_folders(private, public):
        return f"{PRIVATE_URL} and {PUBLIC_URL} must name folders where neither holds the other"
    return None


def same_bucket(first: Location, second: Location) -> bool:
    if not (isinstance(first, S3Location) and isinstance(second, S3Location)):
        return False
    return first.bucket == second.bucket


def nested_folders(first: Location, second: Location) -> bool:
    if not (isinstance(first, FileLocation) and isinstance(second, FileLocation)):
        return False
    return first.path.is_relative_to(second.path) or second.path.is_relative_to(first.path)


def endpoint_problem(endpoint: str) -> str | None:
    url = urlsplit(endpoint)
    if url.scheme in ("http", "https") and url.netloc:
        return None
    return f"{ENDPOINT_URL} must be an http or https URL, got {endpoint!r}"


def settings_from_environment(environment: Mapping[str, str]) -> StorageSettings:
    """Read the storage settings, reporting every problem at once."""
    problems = [
        f"{name} is not set" for name in (PRIVATE_URL, PUBLIC_URL) if not environment.get(name)
    ]
    endpoint = environment.get(ENDPOINT_URL) or None
    if endpoint is not None and (problem := endpoint_problem(endpoint)):
        problems.append(problem)
    if problems:
        raise StorageSettingsError("; ".join(problems))
    private = parse_location(PRIVATE_URL, environment[PRIVATE_URL])
    public = parse_location(PUBLIC_URL, environment[PUBLIC_URL])
    if problem := separation_problem(private, public):
        raise StorageSettingsError(problem)
    return StorageSettings(private=private, public=public, s3_endpoint_url=endpoint)


def make_s3_client(endpoint_url: str | None) -> S3Client:
    # Checksums are sent only when an operation needs one, since some
    # S3-compatible services have refused the checksums boto3 adds by default.
    config = Config(
        request_checksum_calculation="when_required",
        response_checksum_validation="when_required",
    )
    return boto3.client("s3", endpoint_url=endpoint_url, config=config)


def open_storage(settings: StorageSettings) -> SplitStore:
    """Build the store every stage uses, with published keys kept apart."""
    client: S3Client | None = None

    def build(location: Location) -> ObjectStore:
        nonlocal client
        if isinstance(location, FileLocation):
            return LocalStore(location.path)
        if client is None:
            client = make_s3_client(settings.s3_endpoint_url)
        return S3Store(client, location.bucket)

    return SplitStore(private=build(settings.private), public=build(settings.public))
