"""What every row of a stage's outputs for a date was built from."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass


@dataclass(frozen=True)
class Provenance:
    date: dt.date
    repository: str
    release_tag: str
    config_sha256: str
    pipeline_version: str

    def columns(self) -> dict[str, str]:
        """Return the provenance columns every output row ends with."""
        return {
            "source_repository": self.repository,
            "source_release": self.release_tag,
            "config_sha256": self.config_sha256,
            "pipeline_version": self.pipeline_version,
        }
