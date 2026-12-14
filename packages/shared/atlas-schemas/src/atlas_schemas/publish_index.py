"""The published index, listing every published date and file, and the record of one staged date.

The index is the public store's entry point. A reader learns from it which
dates exist and which have no source data, and where each file is, with
the row count, digest and provenance to check it by. Each file's footer
length lets a reader fetch exactly the footer of a file it reads in parts. A date whose source
manifest is missing or failed is listed with no files, so a gap is never
read as a quiet day.

Each staged date also keeps its own entry in the private store, so the
index can be rebuilt from small records without reading the data files.
"""

from __future__ import annotations

import datetime as dt
from typing import Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, model_validator

from atlas_schemas.errors import SchemaError, describe_validation_error
from atlas_schemas.manifest import Sha256Hex, SourceStatus
from atlas_schemas.published import DATA_DICTIONARY_PATH, FileKind, Layer

LICENCE = "ODbL 1.0"
ATTRIBUTION = "adsb.lol contributors"
NOTICE = (
    "Unofficial data built from adsb.lol's archive, not endorsed by adsb.lol or the FAA. "
    "It shows safety signals, not incidents."
)


class PublishIndexError(SchemaError):
    """A published index or a staged date's entry cannot be parsed or breaks a rule."""


class PublishedFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: FileKind
    path: str = Field(min_length=1)
    rows: int = Field(ge=0)
    bytes: int = Field(ge=0)
    sha256: Sha256Hex
    footer_bytes: int = Field(gt=0)
    """How many bytes at the end of the file hold its Parquet footer."""


class DateEntry(BaseModel):
    """One layer's files for one date, or the reason a date has none.

    An ok entry names its files and what built them. A missing or failed
    entry names no files, since the date has no source data to build from.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    date: dt.date
    layer: Layer
    source_status: SourceStatus
    source_repository: str | None = None
    source_release: str | None = None
    config_sha256: Sha256Hex | None = None
    pipeline_version: str | None = None
    files: tuple[PublishedFile, ...] = ()

    @model_validator(mode="after")
    def _check_files_match_status(self) -> Self:
        if self.source_status is not SourceStatus.OK:
            if self.files:
                raise ValueError(f"a {self.source_status} date names no files")
            return self
        missing = [name for name in OK_FIELDS if getattr(self, name) is None]
        if missing or not self.files:
            named = ", ".join([*missing, *([] if self.files else ["files"])])
            raise ValueError(f"an ok date must name {named}")
        return self

    def to_json(self) -> bytes:
        return self.model_dump_json(indent=2).encode("utf-8") + b"\n"


OK_FIELDS = ("source_repository", "source_release", "config_sha256", "pipeline_version")


class PublishIndex(BaseModel):
    """Every date of every layer a store holds, in date then layer order."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    generated_at: AwareDatetime
    licence: str = LICENCE
    attribution: str = ATTRIBUTION
    notice: str = NOTICE
    data_dictionary: str = DATA_DICTIONARY_PATH
    entries: tuple[DateEntry, ...]

    @model_validator(mode="after")
    def _check_entries_are_ordered_once(self) -> Self:
        order = [(entry.date, entry.layer) for entry in self.entries]
        if order != sorted(set(order)):
            raise ValueError("entries must be in date then layer order, each pair once")
        return self

    def to_json(self) -> bytes:
        return self.model_dump_json(indent=2).encode("utf-8") + b"\n"


def make_index(entries: list[DateEntry], generated_at: dt.datetime) -> PublishIndex:
    ordered = sorted(entries, key=lambda entry: (entry.date, entry.layer))
    return PublishIndex(generated_at=generated_at, entries=tuple(ordered))


def parse_index(raw: bytes, source: str) -> PublishIndex:
    try:
        return PublishIndex.model_validate_json(raw)
    except ValidationError as error:
        raise PublishIndexError(describe_validation_error(source, error)) from error


def parse_date_entry(raw: bytes, source: str) -> DateEntry:
    try:
        return DateEntry.model_validate_json(raw)
    except ValidationError as error:
        raise PublishIndexError(describe_validation_error(source, error)) from error


def date_entry_key(layer: Layer, date: dt.date) -> str:
    """Return the private key of a staged date's entry."""
    return f"publish/{layer}/{date.isoformat()}.json"
