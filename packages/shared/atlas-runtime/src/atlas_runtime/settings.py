"""Read the settings every stage runs under from the environment.

ATLAS_BATCH_LOCK_FILE names the lock file the deployment's stages take, so
they never run beside each other, and leaving it empty takes no lock.
ATLAS_SCRATCH_DIR is where stages keep scratch files, under the system's
temporary folder by default.
ATLAS_HEALTHCHECK_<STAGE>_URL is a stage's Healthchecks.io ping URL, such as
ATLAS_HEALTHCHECK_FETCH_URL, and leaving it empty sends no pings.
ATLAS_CONFIG_FILE names the detection config, config/detection.toml by
default. A relative path is taken from the directory the stage runs in.
"""

from __future__ import annotations

import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from atlas_runtime.errors import RuntimeSetupError

LOCK_FILE = "ATLAS_BATCH_LOCK_FILE"
SCRATCH_DIR = "ATLAS_SCRATCH_DIR"
CONFIG_FILE = "ATLAS_CONFIG_FILE"
DEFAULT_CONFIG_FILE = Path("config/detection.toml")


@dataclass(frozen=True)
class RuntimeSettings:
    lock_file: Path | None
    scratch_root: Path
    healthcheck_url: str | None
    config_file: Path


def healthcheck_variable(stage: str) -> str:
    return f"ATLAS_HEALTHCHECK_{stage.upper().replace('-', '_')}_URL"


def runtime_settings(stage: str, environment: Mapping[str, str]) -> RuntimeSettings:
    lock = environment.get(LOCK_FILE) or None
    scratch = environment.get(SCRATCH_DIR) or None
    config = environment.get(CONFIG_FILE) or None
    return RuntimeSettings(
        lock_file=Path(lock).resolve() if lock else None,
        scratch_root=Path(scratch).resolve() if scratch else default_scratch_root(),
        healthcheck_url=healthcheck_url(stage, environment),
        config_file=Path(config or DEFAULT_CONFIG_FILE).resolve(),
    )


def healthcheck_url(stage: str, environment: Mapping[str, str]) -> str | None:
    variable = healthcheck_variable(stage)
    url = environment.get(variable) or None
    if url is None:
        return None
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise RuntimeSetupError(f"{variable} must be an http or https URL, got {url!r}")
    return url


def default_scratch_root() -> Path:
    return Path(tempfile.gettempdir()) / "atlas-scratch"
