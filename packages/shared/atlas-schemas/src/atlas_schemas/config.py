"""Load the detection config, the one file every threshold, window and radius comes from.

Every output records the SHA-256 of the config file's exact bytes, so any edit
to the file, even to a comment, marks the outputs built after it.
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from atlas_schemas.errors import SchemaError, describe_validation_error
from atlas_schemas.manifest import Sha256Hex

INSTANCE_NAME = re.compile(r"^readsb-[a-z0-9]+-[0-9]+$")
REQUIRED_INSTANCES = ("readsb-prod-0", "readsb-staging-0")
ROW_GROUP_STEP = 2048
"""DuckDB rounds a Parquet row group's size up to a multiple of this many rows."""


class ConfigError(SchemaError):
    """The detection config cannot be read or breaks a rule."""


class SourceConfig(BaseModel):
    """Which adsb.lol releases fetch may choose from."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    allowed_instances: tuple[str, ...]

    @field_validator("allowed_instances")
    @classmethod
    def _check_instances(cls, instances: tuple[str, ...]) -> tuple[str, ...]:
        problems = instance_problems(instances)
        if problems:
            raise ValueError("; ".join(problems))
        return instances


class AdvisoryConfig(BaseModel):
    """How advisory messages are grouped into events, and which tracks are clipped around them."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    event_gap_seconds: float = Field(gt=0)
    clip_seconds: float = Field(gt=0)
    nearby_nm: float = Field(gt=0)
    nearby_ft: float = Field(gt=0)


class RaConfig(BaseModel):
    """How advisory events are paired, and their closest approach and vertical rates measured."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    pair_window_seconds: float = Field(ge=0)
    cpa_step_seconds: float = Field(gt=0)
    cpa_max_gap_seconds: float = Field(gt=0)
    rate_offset_seconds: float = Field(gt=0)
    rate_tolerance_seconds: float = Field(ge=0)


class RegionConfig(BaseModel):
    """The boundary file of the region events must fall in, and its SHA-256.

    BOUNDARY_FILE is taken from the folder that holds the detection config,
    so the config and its region move together.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    boundary_file: str = Field(min_length=1)
    boundary_sha256: Sha256Hex

    def boundary_path(self, config_file: Path) -> Path:
        return config_file.parent / self.boundary_file


class PublishConfig(BaseModel):
    """How published files are laid out, so a reader can fetch one event's rows alone.

    CLIP_ROW_GROUP_ROWS is the most rows a published clip file's row group
    holds. It must be a multiple of ROW_GROUP_STEP, since DuckDB would round
    any other size up and the limit would not hold.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    clip_row_group_rows: int = Field(gt=0)

    @field_validator("clip_row_group_rows")
    @classmethod
    def _check_row_group_rows(cls, rows: int) -> int:
        if rows % ROW_GROUP_STEP:
            raise ValueError(f"must be a multiple of {ROW_GROUP_STEP}, got {rows}")
        return rows


class DetectionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source: SourceConfig
    advisory: AdvisoryConfig
    ra: RaConfig
    region: RegionConfig
    publish: PublishConfig


@dataclass(frozen=True)
class LoadedConfig:
    """A validated detection config with the bytes it was read from and their SHA-256."""

    config: DetectionConfig
    sha256: str
    raw: bytes


def instance_problems(instances: tuple[str, ...]) -> list[str]:
    """List every way the allowed instances break the source rules."""
    problems = [
        f"{name!r} is not an instance name like readsb-prod-0"
        for name in instances
        if not INSTANCE_NAME.match(name)
    ]
    problems += [
        f"{name} is MLAT-only, and MLAT-only releases hold no advisory messages"
        for name in instances
        if "mlatonly" in name
    ]
    problems += [
        f"{name} is listed more than once"
        for name in sorted(set(instances))
        if instances.count(name) > 1
    ]
    problems += [f"{name} must be allowed" for name in REQUIRED_INSTANCES if name not in instances]
    return problems


def parse_detection_config(raw: bytes, source: str) -> LoadedConfig:
    """Validate config file bytes, naming SOURCE in any error."""
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"{source} is not valid UTF-8 TOML: {error}") from error
    try:
        config = DetectionConfig.model_validate(data)
    except ValidationError as error:
        raise ConfigError(describe_validation_error(source, error)) from error
    return LoadedConfig(config=config, sha256=hashlib.sha256(raw).hexdigest(), raw=raw)


def stored_config_key(sha256: str) -> str:
    """Return the private key of the detection config whose bytes have SHA256."""
    return f"configs/{sha256}.toml"


def load_detection_config(path: Path) -> LoadedConfig:
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise ConfigError(f"cannot read the detection config {path}: {error.strerror}") from error
    return parse_detection_config(raw, source=str(path))
