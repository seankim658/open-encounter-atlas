"""Read the settings every stage runs under from the environment.

ATLAS_BATCH_LOCK_FILE names the lock file shared with the host's other batch
jobs, and leaving it empty takes no lock. ATLAS_SCRATCH_DIR is where stages
keep scratch files, under the system's temporary folder by default.
ATLAS_HEALTHCHECK_<STAGE>_URL is a stage's Healthchecks.io ping URL, such as
ATLAS_HEALTHCHECK_FETCH_URL, and leaving it empty sends no pings.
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


@dataclass(frozen=True)
class RuntimeSettings:
    lock_file: Path | None
    scratch_root: Path
    healthcheck_url: str | None


def healthcheck_variable(stage: str) -> str:
    return f"ATLAS_HEALTHCHECK_{stage.upper().replace('-', '_')}_URL"


def runtime_settings(stage: str, environment: Mapping[str, str]) -> RuntimeSettings:
    lock = environment.get(LOCK_FILE) or None
    scratch = environment.get(SCRATCH_DIR) or None
    url_variable = healthcheck_variable(stage)
    url = environment.get(url_variable) or None
    if url is not None:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise RuntimeSetupError(f"{url_variable} must be an http or https URL, got {url!r}")
    return RuntimeSettings(
        lock_file=Path(lock).resolve() if lock else None,
        scratch_root=Path(scratch).resolve() if scratch else default_scratch_root(),
        healthcheck_url=url,
    )


def default_scratch_root() -> Path:
    return Path(tempfile.gettempdir()) / "atlas-scratch"
