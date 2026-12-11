from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

from atlas_schemas.config import ConfigError, load_detection_config, parse_detection_config

REPOSITORY_CONFIG = Path(__file__).parents[4] / "config" / "detection.toml"

VALID = b"""
[source]
allowed_instances = ["readsb-prod-0", "readsb-staging-0"]

[advisory]
event_gap_seconds = 60
clip_seconds = 300
nearby_nm = 5
nearby_ft = 2000

[ra]
pair_window_seconds = 120
cpa_step_seconds = 1
cpa_max_gap_seconds = 30
rate_offset_seconds = 15
rate_tolerance_seconds = 5

[region]
boundary_file = "region/us48-12nm.geojson"
boundary_sha256 = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"

[publish]
clip_row_group_rows = 4096
"""


def test_repository_config_loads() -> None:
    loaded = load_detection_config(REPOSITORY_CONFIG)
    assert loaded.config.source.allowed_instances == ("readsb-prod-0", "readsb-staging-0")
    advisory = loaded.config.advisory
    assert (advisory.event_gap_seconds, advisory.clip_seconds) == (60, 300)
    assert (advisory.nearby_nm, advisory.nearby_ft) == (5, 2000)
    ra = loaded.config.ra
    assert (ra.pair_window_seconds, ra.cpa_step_seconds, ra.cpa_max_gap_seconds) == (120, 1, 30)
    assert (ra.rate_offset_seconds, ra.rate_tolerance_seconds) == (15, 5)
    assert loaded.config.publish.clip_row_group_rows == 4096


def test_repository_config_names_its_region_file_and_digest() -> None:
    region = load_detection_config(REPOSITORY_CONFIG).config.region
    boundary = region.boundary_path(REPOSITORY_CONFIG).read_bytes()
    assert hashlib.sha256(boundary).hexdigest() == region.boundary_sha256


def test_sha256_covers_the_exact_bytes() -> None:
    with_comment = VALID + b"# a comment changes the hash\n"
    assert parse_detection_config(VALID, "a").sha256 == hashlib.sha256(VALID).hexdigest()
    assert parse_detection_config(with_comment, "b").sha256 != hashlib.sha256(VALID).hexdigest()


def test_mlat_only_instance_is_refused() -> None:
    raw = VALID.replace(b'"readsb-staging-0"]', b'"readsb-staging-0", "readsb-mlatonly-0"]')
    with pytest.raises(ConfigError, match="readsb-mlatonly-0 is MLAT-only"):
        parse_detection_config(raw, "detection.toml")


def test_every_instance_problem_is_named_with_the_field() -> None:
    raw = VALID.replace(
        b'["readsb-prod-0", "readsb-staging-0"]', b'["readsb-prod-0", "readsb-prod-0", "prod"]'
    )
    with pytest.raises(ConfigError) as raised:
        parse_detection_config(raw, "detection.toml")
    message = str(raised.value)
    assert message.startswith("detection.toml: source.allowed_instances: Value error, ")
    assert "'prod' is not an instance name like readsb-prod-0" in message
    assert "readsb-prod-0 is listed more than once" in message
    assert "readsb-staging-0 must be allowed" in message
    assert "got ['readsb-prod-0', 'readsb-prod-0', 'prod']" in message


def test_unknown_key_is_refused() -> None:
    with pytest.raises(
        ConfigError, match=re.escape("source.max_gap_s: Extra inputs are not permitted")
    ):
        parse_detection_config(
            VALID.replace(b"[advisory]", b"max_gap_s = 30\n[advisory]"), "detection.toml"
        )


def test_missing_section_is_refused() -> None:
    with pytest.raises(ConfigError, match=re.escape("detection.toml: source: Field required")):
        parse_detection_config(b"", "detection.toml")


@pytest.mark.parametrize(
    "setting",
    [b"event_gap_seconds = 60", b"clip_seconds = 300", b"nearby_nm = 5", b"nearby_ft = 2000"],
)
@pytest.mark.parametrize("value", [b"0", b"-1"])
def test_advisory_settings_must_be_positive(setting: bytes, value: bytes) -> None:
    name = setting.split(b" = ")[0]
    raw = VALID.replace(setting, name + b" = " + value)
    expected = f"advisory.{name.decode()}: Input should be greater than 0"
    with pytest.raises(ConfigError, match=re.escape(expected)):
        parse_detection_config(raw, "detection.toml")


@pytest.mark.parametrize(
    "setting",
    [b"cpa_step_seconds = 1", b"cpa_max_gap_seconds = 30", b"rate_offset_seconds = 15"],
)
@pytest.mark.parametrize("value", [b"0", b"-1"])
def test_ra_settings_must_be_positive(setting: bytes, value: bytes) -> None:
    name = setting.split(b" = ")[0]
    raw = VALID.replace(setting, name + b" = " + value)
    expected = f"ra.{name.decode()}: Input should be greater than 0"
    with pytest.raises(ConfigError, match=re.escape(expected)):
        parse_detection_config(raw, "detection.toml")


def test_pair_window_may_be_zero_but_not_negative() -> None:
    assert (
        parse_detection_config(
            VALID.replace(b"pair_window_seconds = 120", b"pair_window_seconds = 0"), "a"
        ).config.ra.pair_window_seconds
        == 0
    )
    raw = VALID.replace(b"pair_window_seconds = 120", b"pair_window_seconds = -1")
    expected = "ra.pair_window_seconds: Input should be greater than or equal to 0"
    with pytest.raises(ConfigError, match=re.escape(expected)):
        parse_detection_config(raw, "detection.toml")


def test_rate_tolerance_may_be_zero_but_not_negative() -> None:
    zero = VALID.replace(b"rate_tolerance_seconds = 5", b"rate_tolerance_seconds = 0")
    assert parse_detection_config(zero, "a").config.ra.rate_tolerance_seconds == 0
    raw = VALID.replace(b"rate_tolerance_seconds = 5", b"rate_tolerance_seconds = -1")
    expected = "ra.rate_tolerance_seconds: Input should be greater than or equal to 0"
    with pytest.raises(ConfigError, match=re.escape(expected)):
        parse_detection_config(raw, "detection.toml")


def test_region_boundary_is_found_beside_the_config() -> None:
    region = parse_detection_config(VALID, "a").config.region
    assert region.boundary_path(Path("/etc/atlas/detection.toml")) == Path(
        "/etc/atlas/region/us48-12nm.geojson"
    )


def test_region_digest_must_be_sha256_hex() -> None:
    raw = VALID.replace(b'boundary_sha256 = "' + b"a" * 64, b'boundary_sha256 = "' + b"A" * 64)
    with pytest.raises(ConfigError, match=re.escape("region.boundary_sha256: String should match")):
        parse_detection_config(raw, "detection.toml")


def test_missing_region_section_is_refused() -> None:
    raw = VALID.split(b"[region]")[0] + b"[publish]" + VALID.split(b"[publish]")[1]
    with pytest.raises(ConfigError, match=re.escape("detection.toml: region: Field required")):
        parse_detection_config(raw, "detection.toml")


def test_missing_ra_section_is_refused() -> None:
    raw = VALID.split(b"[ra]")[0] + b"[region]" + VALID.split(b"[region]")[1]
    with pytest.raises(ConfigError, match=re.escape("detection.toml: ra: Field required")):
        parse_detection_config(raw, "detection.toml")


def test_missing_advisory_section_is_refused() -> None:
    raw = VALID.split(b"[advisory]")[0] + b"[ra]" + VALID.split(b"[ra]")[1]
    with pytest.raises(ConfigError, match=re.escape("detection.toml: advisory: Field required")):
        parse_detection_config(raw, "detection.toml")


def test_missing_publish_section_is_refused() -> None:
    raw = VALID.split(b"[publish]")[0]
    with pytest.raises(ConfigError, match=re.escape("detection.toml: publish: Field required")):
        parse_detection_config(raw, "detection.toml")


@pytest.mark.parametrize("rows", [2048, 4096, 20480])
def test_clip_row_group_rows_may_be_any_multiple_of_2048(rows: int) -> None:
    raw = VALID.replace(b"clip_row_group_rows = 4096", f"clip_row_group_rows = {rows}".encode())
    assert parse_detection_config(raw, "a").config.publish.clip_row_group_rows == rows


def test_clip_row_group_rows_off_the_2048_step_is_refused() -> None:
    raw = VALID.replace(b"clip_row_group_rows = 4096", b"clip_row_group_rows = 4000")
    expected = "publish.clip_row_group_rows: Value error, must be a multiple of 2048, got 4000"
    with pytest.raises(ConfigError, match=re.escape(expected)):
        parse_detection_config(raw, "detection.toml")


@pytest.mark.parametrize("value", [b"0", b"-2048"])
def test_clip_row_group_rows_must_be_positive(value: bytes) -> None:
    raw = VALID.replace(b"clip_row_group_rows = 4096", b"clip_row_group_rows = " + value)
    expected = "publish.clip_row_group_rows: Input should be greater than 0"
    with pytest.raises(ConfigError, match=re.escape(expected)):
        parse_detection_config(raw, "detection.toml")


def test_invalid_toml_is_refused() -> None:
    with pytest.raises(ConfigError, match=re.escape("detection.toml is not valid UTF-8 TOML")):
        parse_detection_config(b"[source\n", "detection.toml")


def test_unreadable_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="cannot read the detection config"):
        load_detection_config(tmp_path / "absent.toml")
