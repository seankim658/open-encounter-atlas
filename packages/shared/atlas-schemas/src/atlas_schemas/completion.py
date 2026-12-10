"""The completion record a stage writes last for a date, naming what its outputs rest on.

A stage writes the record only after every output for the date is stored,
so a record shows the outputs are complete. Fetch can later switch a date to
another release, and the record lets a run tell outputs built from the
release the manifest names now from outputs built from an earlier one.
"""

from __future__ import annotations

import datetime as dt
import re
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
from atlas_schemas.manifest import (
    ReleaseAsset,
    RepositoryName,
    Sha256Hex,
    SourceManifest,
    SourceStatus,
    asset_problems,
)

STAGE_NAME_PATTERN = r"^[a-z][a-z0-9-]*$"
StageName = Annotated[str, Field(pattern=STAGE_NAME_PATTERN)]


class CompletionRecordError(SchemaError):
    """A completion record cannot be parsed or breaks a rule."""


class ReleaseIdentity(BaseModel):
    """The release a date's outputs were built from, as its source manifest names it.

    Two identities are equal only when the repository, the tag and every
    asset's name, size and digest match, so a release replaced upstream
    under the same tag counts as a different release.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    repository: RepositoryName
    release_tag: str = Field(min_length=1)
    assets: tuple[ReleaseAsset, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_assets(self) -> Self:
        problems = asset_problems(self.assets)
        if problems:
            raise ValueError("; ".join(problems))
        return self


class CompletionRecord(BaseModel):
    """What one stage built for one date, and from which release, config and code."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    stage: StageName
    date: dt.date
    completed_at: AwareDatetime
    release: ReleaseIdentity
    config_sha256: Sha256Hex
    pipeline_version: str = Field(min_length=1)

    def to_json(self) -> bytes:
        return self.model_dump_json(indent=2).encode("utf-8") + b"\n"


def release_identity(manifest: SourceManifest) -> ReleaseIdentity | None:
    """Return the release MANIFEST names, or None when its status is not ok."""
    repository, tag = manifest.repository, manifest.release_tag
    if manifest.status is not SourceStatus.OK or repository is None or tag is None:
        return None
    return ReleaseIdentity(repository=repository, release_tag=tag, assets=manifest.assets)


def outputs_are_current(record: CompletionRecord | None, manifest: SourceManifest | None) -> bool:
    """Say whether RECORD's outputs rest on the release MANIFEST names now.

    Outputs with no record, or for a date whose manifest is missing or not
    ok, are never current.
    """
    if record is None or manifest is None or record.date != manifest.date:
        return False
    return record.release == release_identity(manifest)


def parse_completion_record(raw: bytes, source: str) -> CompletionRecord:
    """Validate completion record JSON bytes, naming SOURCE in any error."""
    try:
        return CompletionRecord.model_validate_json(raw)
    except ValidationError as error:
        raise CompletionRecordError(describe_validation_error(source, error)) from error


def completion_record_key(stage: str, date: dt.date) -> str:
    """Name the storage key that holds STAGE's completion record for DATE."""
    if not re.match(STAGE_NAME_PATTERN, stage):
        raise CompletionRecordError(
            f"stage name {stage!r} must be lower-case letters, digits and '-'"
        )
    return f"runs/{stage}/{date.isoformat()}.json"
