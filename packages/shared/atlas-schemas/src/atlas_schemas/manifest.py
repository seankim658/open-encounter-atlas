"""The source manifest, fetch's record of which adsb.lol release serves a date.

Later stages read the release from upstream using only what the manifest
names, so the manifest is the boundary between fetch and the rest of the
pipeline.
"""

from __future__ import annotations

import datetime as dt
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

from atlas_schemas.errors import SchemaError, describe_validation_error

Sha256Hex = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
RepositoryName = Annotated[str, Field(pattern=r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")]


class ManifestError(SchemaError):
    """A source manifest cannot be parsed or breaks a rule."""


class SourceStatus(StrEnum):
    OK = "ok"
    MISSING = "missing"
    FAILED = "failed"


class ReleaseAsset(BaseModel):
    """One file of a release, as GitHub reports it."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    size: int = Field(ge=0)
    sha256: Sha256Hex | None


class SourceManifest(BaseModel):
    """What fetch found for one UTC date.

    An ok manifest names the chosen release, the repository that holds it
    and its assets. A missing one names none, since no allowed instance
    published a usable release. A failed one says why in error, and names
    the release when fetch had chosen one. The same tag can sit in two
    repositories with different bytes, so a release is named by its
    repository and tag together.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    date: dt.date
    status: SourceStatus
    fetched_at: AwareDatetime
    allowed_instances: tuple[str, ...] = Field(min_length=1)
    config_sha256: Sha256Hex
    pipeline_version: str = Field(min_length=1)
    repository: RepositoryName | None = None
    release_tag: str | None = None
    instance: str | None = None
    assets: tuple[ReleaseAsset, ...] = ()
    error: str | None = None

    @model_validator(mode="after")
    def _check_fields_match_status(self) -> Self:
        problems = status_problems(self) + asset_problems(self.assets)
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def to_json(self) -> bytes:
        return self.model_dump_json(indent=2).encode("utf-8") + b"\n"


def status_problems(manifest: SourceManifest) -> list[str]:
    """List the fields that do not fit the manifest's status."""
    if manifest.status is SourceStatus.OK:
        return ok_problems(manifest)
    if manifest.status is SourceStatus.MISSING:
        named = manifest.repository, manifest.release_tag, manifest.instance, manifest.error
        if any(value is not None for value in named) or manifest.assets:
            return ["a missing manifest names no release, assets or error"]
        return []
    return failed_problems(manifest)


def failed_problems(manifest: SourceManifest) -> list[str]:
    problems = [] if manifest.error else ["a failed manifest says why in error"]
    if (manifest.repository is None) != (manifest.release_tag is None):
        problems.append("a failed manifest names its repository and release_tag together")
    return problems


def ok_problems(manifest: SourceManifest) -> list[str]:
    problems = []
    named = manifest.repository, manifest.release_tag, manifest.instance
    if any(value is None for value in named):
        problems.append("an ok manifest names its repository, release_tag and instance")
    if not manifest.assets:
        problems.append("an ok manifest lists at least one asset")
    if manifest.instance is not None and manifest.instance not in manifest.allowed_instances:
        problems.append(f"instance {manifest.instance} is not in allowed_instances")
    if manifest.error is not None:
        problems.append("an ok manifest has no error")
    return problems


def asset_problems(assets: tuple[ReleaseAsset, ...]) -> list[str]:
    names = [asset.name for asset in assets]
    return [
        f"asset {name} is listed more than once"
        for name in sorted(set(names))
        if names.count(name) > 1
    ]


def parse_source_manifest(raw: bytes, source: str) -> SourceManifest:
    """Validate manifest JSON bytes, naming SOURCE in any error."""
    try:
        return SourceManifest.model_validate_json(raw)
    except ValidationError as error:
        raise ManifestError(describe_validation_error(source, error)) from error


def source_manifest_key(date: dt.date) -> str:
    """Name the storage key that holds the manifest for DATE."""
    return f"sources/{date.isoformat()}.json"
