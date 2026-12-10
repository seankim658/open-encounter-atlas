from __future__ import annotations

import re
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
    assert settings.memory_limit_mb == 400


def test_config_file_defaults_to_the_repository_config_under_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    settings = runtime_settings("fetch", {"ATLAS_CONFIG_FILE": ""})
    assert settings.config_file == tmp_path / "config" / "detection.toml"


def test_config_file_is_read_from_the_environment(tmp_path: Path) -> None:
    settings = runtime_settings("fetch", {"ATLAS_CONFIG_FILE": f"{tmp_path}/tuned.toml"})
    assert settings.config_file == tmp_path / "tuned.toml"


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


def test_memory_limit_is_read_from_the_environment() -> None:
    assert runtime_settings("extract", {"ATLAS_MEMORY_LIMIT_MB": "350"}).memory_limit_mb == 350
    assert runtime_settings("extract", {"ATLAS_MEMORY_LIMIT_MB": ""}).memory_limit_mb == 400


@pytest.mark.parametrize("text", ["0", "-5", "400MB", "1.5"])
def test_memory_limit_must_be_a_whole_number_above_zero(text: str) -> None:
    expected = f"ATLAS_MEMORY_LIMIT_MB must be a whole number of megabytes above 0, got {text!r}"
    with pytest.raises(RuntimeSetupError, match=re.escape(expected)):
        runtime_settings("extract", {"ATLAS_MEMORY_LIMIT_MB": text})
