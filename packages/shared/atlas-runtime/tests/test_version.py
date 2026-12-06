from __future__ import annotations

import importlib.metadata

import pytest

from atlas_runtime.errors import RuntimeSetupError
from atlas_runtime.version import pipeline_version

INSTALLED = importlib.metadata.version("atlas-runtime")
COMMIT = "bc80e8d0c3f1a7e2b9d4c6a8f0e1d2c3b4a59687"


def test_without_a_commit_the_version_is_the_package_version() -> None:
    assert pipeline_version("atlas-runtime", {}) == INSTALLED
    assert pipeline_version("atlas-runtime", {"ATLAS_GIT_COMMIT": ""}) == INSTALLED


def test_a_recorded_commit_is_shortened_after_the_version() -> None:
    environment = {"ATLAS_GIT_COMMIT": COMMIT}
    assert pipeline_version("atlas-runtime", environment) == f"{INSTALLED}+bc80e8d"


def test_a_short_commit_is_kept_whole() -> None:
    environment = {"ATLAS_GIT_COMMIT": "bc80e8d"}
    assert pipeline_version("atlas-runtime", environment) == f"{INSTALLED}+bc80e8d"


@pytest.mark.parametrize("commit", ["bc80e8", "BC80E8D", "main", f"{COMMIT}0"])
def test_a_commit_that_is_not_a_hash_is_refused(commit: str) -> None:
    with pytest.raises(RuntimeSetupError, match="ATLAS_GIT_COMMIT must be 7 to 40 lowercase"):
        pipeline_version("atlas-runtime", {"ATLAS_GIT_COMMIT": commit})


def test_a_package_that_is_not_installed_is_refused() -> None:
    with pytest.raises(RuntimeSetupError, match="atlas-nothing is not installed"):
        pipeline_version("atlas-nothing", {})
