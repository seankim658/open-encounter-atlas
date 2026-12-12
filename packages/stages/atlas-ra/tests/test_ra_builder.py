from __future__ import annotations

import datetime as dt
import gzip
import json
from pathlib import Path
from typing import Any

import duckdb
import pytest
from ra_event_kit import (
    CRJ_KEY,
    DATE,
    ERJ_KEY,
    charlotte_points,
    ok_manifest,
    real_advisory_file,
    save_extraction,
)

from atlas_ra.builder import BuildError, DateBuilder, RaContext
from atlas_ra.inputs import RaInputError
from atlas_ra.selection import Exclusion, RegionTest
from atlas_records.completions import load_completion_record
from atlas_records.manifests import save_manifest
from atlas_schemas.config import load_detection_config
from atlas_storage.local import LocalStore

REPOSITORY_CONFIG = Path(__file__).parents[4] / "config" / "detection.toml"
FINISHED = dt.datetime(2026, 11, 30, 7, 0, tzinfo=dt.UTC)
ENCOUNTER = "2026-11-29:a71aa5:a8c6e8:01:58:34.2"
UNNAMED = "2026-11-29:a2c205:20:19:37.7"


def anywhere(lat: float, lon: float) -> bool:
    return True


def context(in_region: RegionTest = anywhere) -> RaContext:
    loaded = load_detection_config(REPOSITORY_CONFIG)
    return RaContext(
        advisory=loaded.config.advisory,
        ra=loaded.config.ra,
        in_region=in_region,
        config_sha256=loaded.sha256,
        pipeline_version="0.1.0+abc1234",
        memory_limit_mb=400,
    )


@pytest.fixture
def store(tmp_path: Path) -> LocalStore:
    return LocalStore(tmp_path / "private")


@pytest.fixture
def scratch(tmp_path: Path) -> Path:
    path = tmp_path / "scratch"
    path.mkdir()
    return path


@pytest.fixture
def extracted(store: LocalStore, scratch: Path) -> LocalStore:
    save_extraction(store, real_advisory_file(), charlotte_points(), scratch)
    return store


def event_rows(store: LocalStore, scratch: Path) -> dict[str, dict[str, Any]]:
    path = scratch / "read.parquet"
    path.write_bytes(store.get("ra_events/2026-11-29.parquet"))
    relation = duckdb.read_parquet(str(path))
    rows = [dict(zip(relation.columns, row, strict=True)) for row in relation.fetchall()]
    return {row["event_key"]: row for row in rows}


def test_recorded_date_builds_its_kept_events(extracted: LocalStore, scratch: Path) -> None:
    summary = DateBuilder(extracted, context()).build(DATE, scratch, FINISHED)
    rows = event_rows(extracted, scratch)
    assert sorted(rows) == [UNNAMED, CRJ_KEY, ERJ_KEY]
    assert summary.left_out == {Exclusion.CLEAR_OF_CONFLICT_ONLY: 5, Exclusion.ON_GROUND: 2}


def test_charlotte_events_carry_their_encounter_approach_and_rates(
    extracted: LocalStore, scratch: Path
) -> None:
    DateBuilder(extracted, context()).build(DATE, scratch, FINISHED)
    crj = event_rows(extracted, scratch)[CRJ_KEY]
    assert crj["encounter_key"] == ENCOUNTER
    assert (crj["cpa_threat_address"], crj["cpa_method"]) == ("a8c6e8", "interpolated")
    assert (crj["cpa_vertical_ft"], crj["cpa_slant_ft"], crj["cpa_max_gap_s"]) == (213, 3147, 1)
    assert (crj["vertical_rate_start_fpm"], crj["vertical_rate_later_fpm"]) == (-880, -1136)


def test_kept_events_store_every_message_beside_them(extracted: LocalStore, scratch: Path) -> None:
    DateBuilder(extracted, context()).build(DATE, scratch, FINISHED)
    path = scratch / "messages.parquet"
    path.write_bytes(extracted.get("ra_messages/2026-11-29.parquet"))
    counts = dict(
        duckdb.execute(
            "SELECT event_key, count(*) FROM read_parquet(?) GROUP BY event_key", [str(path)]
        ).fetchall()
    )
    events = event_rows(extracted, scratch)
    assert sorted(counts) == sorted(events)
    assert sum(counts.values()) == 109
    [crj_times] = duckdb.execute(
        "SELECT min(time_utc), max(time_utc) FROM read_parquet(?) WHERE event_key = ?",
        [str(path), CRJ_KEY],
    ).fetchall()
    assert crj_times == (events[CRJ_KEY]["start_utc"], events[CRJ_KEY]["end_utc"])


def test_event_naming_no_threat_is_kept_without_one(extracted: LocalStore, scratch: Path) -> None:
    DateBuilder(extracted, context()).build(DATE, scratch, FINISHED)
    unnamed = event_rows(extracted, scratch)[UNNAMED]
    assert (unnamed["threat_addresses"], unnamed["threat_method"]) == ([], None)
    assert unnamed["cpa_method"] is None


def test_summary_describes_the_date(extracted: LocalStore, scratch: Path) -> None:
    summary = DateBuilder(extracted, context()).build(DATE, scratch, FINISHED)
    assert summary.describe(DATE).startswith(
        "ra 2026-11-29: 3 of 10 events kept (5 only clear of conflict, 2 on the ground, "
        "0 no position at the first message, 0 outside the region left out), "
        "109 advisory messages, 2 paired into encounters, "
        "2 of 2 with a threat have a closest approach, "
    )


def test_region_leaves_out_events_beyond_it(extracted: LocalStore, scratch: Path) -> None:
    def north_of_36(lat: float, lon: float) -> bool:
        return lat > 36

    summary = DateBuilder(extracted, context(north_of_36)).build(DATE, scratch, FINISHED)
    assert summary.left_out[Exclusion.OUTSIDE_REGION] == 2
    assert sorted(event_rows(extracted, scratch)) == [UNNAMED]


def test_completion_record_names_the_release_config_and_code(
    extracted: LocalStore, scratch: Path
) -> None:
    built = context()
    DateBuilder(extracted, built).build(DATE, scratch, FINISHED)
    record = load_completion_record(extracted, "ra", DATE)
    assert record is not None
    assert (record.release.release_tag, record.completed_at) == (
        "v2026.11.29-planes-readsb-prod-0",
        FINISHED,
    )
    assert (record.config_sha256, record.pipeline_version) == (built.config_sha256, "0.1.0+abc1234")


def test_date_without_a_manifest_fails(store: LocalStore, scratch: Path) -> None:
    with pytest.raises(BuildError, match=r"2026-11-29 has no ok source manifest .*no manifest"):
        DateBuilder(store, context()).build(DATE, scratch, FINISHED)


def test_date_extracted_from_another_release_fails_and_stores_nothing(
    extracted: LocalStore, scratch: Path
) -> None:
    save_manifest(extracted, ok_manifest(size=3_400_000_000))
    with pytest.raises(
        BuildError, match=r"has no extraction of v2026\.11\.29-planes-readsb-prod-0"
    ):
        DateBuilder(extracted, context()).build(DATE, scratch, FINISHED)
    assert not extracted.exists("ra_events/2026-11-29.parquet")
    assert load_completion_record(extracted, "ra", DATE) is None


def test_clip_serving_an_event_not_grouped_fails_and_stores_nothing(
    store: LocalStore, scratch: Path
) -> None:
    stray = {"address": "a71aa5", "event_keys": ["2026-11-29:a71aa5:01:58:40.0"], "time": 1.0}
    save_extraction(store, real_advisory_file(), [*charlotte_points(), stray], scratch)
    with pytest.raises(RaInputError, match="grouped them with another event gap"):
        DateBuilder(store, context()).build(DATE, scratch, FINISHED)
    assert not store.exists("ra_events/2026-11-29.parquet")
    assert load_completion_record(store, "ra", DATE) is None


def test_building_again_replaces_the_file(extracted: LocalStore, scratch: Path) -> None:
    builder = DateBuilder(extracted, context())
    builder.build(DATE, scratch, FINISHED)
    lines = gzip.decompress(real_advisory_file()).splitlines()
    kept = [line for line in lines if json.loads(line)["hex"] in ("a71aa5", "a8c6e8")]
    extracted.put("raw/acas/2026-11-29/acas.json.gz", gzip.compress(b"\n".join(kept) + b"\n"))
    builder.build(DATE, scratch, FINISHED)
    assert sorted(event_rows(extracted, scratch)) == [CRJ_KEY, ERJ_KEY]
