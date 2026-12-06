from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from atlas_runtime.errors import RuntimeSetupError
from atlas_runtime.settings import runtime_settings


def test_empty_environment_takes_no_lock_and_sends_no_pings() -> None:
    settings = runtime_settings("fetch", {})
    assert settings.lock_file is None
    assert settings.healthcheck_url is None
    assert settings.scratch_root == Path(tempfile.gettempdir()) / "atlas-scratch"


def test_empty_values_mean_unset() -> None:
    settings = runtime_settings(
        "fetch",
        {"ATLAS_BATCH_LOCK_FILE": "", "ATLAS_SCRATCH_DIR": "", "ATLAS_HEALTHCHECK_FETCH_URL": ""},
    )
    assert (settings.lock_file, settings.healthcheck_url) == (None, None)


def test_each_stage_reads_its_own_healthcheck_url() -> None:
    environment = {
        "ATLAS_HEALTHCHECK_FETCH_URL": "https://hc-ping.com/fetch-check",
        "ATLAS_HEALTHCHECK_EXTRACT_URL": "https://hc-ping.com/extract-check",
    }
    assert (
        runtime_settings("fetch", environment).healthcheck_url == "https://hc-ping.com/fetch-check"
    )
    assert runtime_settings("extract", environment).healthcheck_url == (
        "https://hc-ping.com/extract-check"
    )


def test_paths_are_read_from_the_environment(tmp_path: Path) -> None:
    settings = runtime_settings(
        "fetch",
        {"ATLAS_BATCH_LOCK_FILE": f"{tmp_path}/batch.lock", "ATLAS_SCRATCH_DIR": f"{tmp_path}/s"},
    )
    assert settings.lock_file == tmp_path / "batch.lock"
    assert settings.scratch_root == tmp_path / "s"


def test_bad_healthcheck_url_names_the_variable() -> None:
    with pytest.raises(
        RuntimeSetupError, match="ATLAS_HEALTHCHECK_FETCH_URL must be an http or https URL"
    ):
        runtime_settings("fetch", {"ATLAS_HEALTHCHECK_FETCH_URL": "hc-ping.com/abc"})
