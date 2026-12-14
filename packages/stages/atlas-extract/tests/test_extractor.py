from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import duckdb
import pytest
from extract_release_kit import (
    ADVISORY_CSV,
    CRJ_KEY,
    DATE,
    ERJ_KEY,
    TAG,
    FakeRelease,
    advisory_file,
    ok_manifest,
    release_tar,
)

from atlas_extract.extractor import (
    Clipped,
    DateExtractor,
    ExtractContext,
    ExtractError,
    ExtractSummary,
)
from atlas_extract.release import ReleaseMismatchError
from atlas_extract.traces import AircraftRecord
from atlas_records.completions import dates_to_build, load_completion_record
from atlas_records.manifests import save_manifest
from atlas_schemas.config import AdvisoryConfig
from atlas_schemas.manifest import SourceManifest, SourceStatus
from atlas_storage.local import LocalStore

CONTEXT = ExtractContext(
    advisory=AdvisoryConfig(event_gap_seconds=60, clip_seconds=300, nearby_nm=5, nearby_ft=2000),
    config_sha256="c" * 64,
    pipeline_version="0.1.0+abc1234",
    memory_limit_mb=200,
)
COMPLETED_AT = dt.datetime(2026, 12, 10, 6, 30, tzinfo=dt.UTC)


def extract(store: LocalStore, release: FakeRelease, tmp_path: Path) -> ExtractSummary:
    scratch = tmp_path / "scratch"
    scratch.mkdir(exist_ok=True)
    return DateExtractor(store, release, CONTEXT).extract(DATE, scratch, COMPLETED_AT)


def clip_rows(store: LocalStore, tmp_path: Path) -> list[tuple[str, list[str]]]:
    path = tmp_path / "clips.parquet"
    path.write_bytes(store.get("clips/2026-11-29.parquet"))
    return duckdb.read_parquet(str(path)).project("address, event_keys").fetchall()


def aircraft_rows(store: LocalStore, tmp_path: Path) -> list[tuple[object, ...]]:
    path = tmp_path / "aircraft.parquet"
    path.write_bytes(store.get("aircraft/2026-11-29.parquet"))
    return (
        duckdb.read_parquet(str(path))
        .project("address, registration, aircraft_type, owner_operator, year_built, database_flags")
        .fetchall()
    )


def test_date_stores_its_advisory_files_clips_and_record(
    store: LocalStore, release: FakeRelease, tmp_path: Path
) -> None:
    summary = extract(store, release, tmp_path)

    assert store.get("raw/acas/2026-11-29/acas.json.gz") == advisory_file()
    assert store.get("raw/acas/2026-11-29/acas.csv.gz") == ADVISORY_CSV
    rows = clip_rows(store, tmp_path)
    assert {address for address, _ in rows} == {"a71aa5", "a8c6e8"}
    assert {key for _, keys in rows for key in keys} == {CRJ_KEY, ERJ_KEY}
    record = load_completion_record(store, "extract", DATE)
    assert record is not None
    assert record.release.release_tag == TAG
    assert (record.config_sha256, record.pipeline_version) == ("c" * 64, "0.1.0+abc1234")
    assert record.completed_at == COMPLETED_AT
    assert dates_to_build(store, "extract", dt.date(2026, 11, 30)) == []
    assert summary.events == 3
    assert summary.events_without_points == 1
    assert summary.passes == 1
    assert summary.points == len(rows)


def test_date_stores_the_record_of_each_clipped_aircraft(
    store: LocalStore, release: FakeRelease, tmp_path: Path
) -> None:
    extract(store, release, tmp_path)
    assert aircraft_rows(store, tmp_path) == [
        ("a71aa5", "N557NN", "CRJ9", "AMERICAN AIRLINES INC", 2014, []),
        ("a8c6e8", "N665BC", "E145", "AMERICAN AIRLINES INC", 2004, []),
    ]


def test_clipped_aircraft_with_two_records_fails() -> None:
    record = AircraftRecord("a71aa5", "N557NN", "CRJ9", None, None, None, None)
    clipped = Clipped()
    clipped.add(record, [])
    with pytest.raises(ExtractError, match="a71aa5 has clip points in two trace files"):
        clipped.add(record, [])


def test_clips_keep_the_state_each_point_reports(
    store: LocalStore, release: FakeRelease, tmp_path: Path
) -> None:
    extract(store, release, tmp_path)
    path = tmp_path / "clips.parquet"
    path.write_bytes(store.get("clips/2026-11-29.parquet"))
    reported = (
        duckdb.read_parquet(str(path))
        .filter("address = 'a71aa5' AND squawk IS NOT NULL")
        .order("time")
        .project("squawk, category, selected_altitude_ft")
        .fetchall()
    )
    assert {(squawk, category) for squawk, category, _ in reported} == {("2155", "A3")}
    assert changes([altitude for *_, altitude in reported]) == [7008, 4992, 4000]


def changes(values: list[object]) -> list[object]:
    """Return VALUES with each run of equal values cut to its first."""
    kept: list[object] = []
    for value in values:
        if not kept or kept[-1] != value:
            kept.append(value)
    return kept


def test_release_with_traces_first_is_read_twice_for_the_same_clips(
    store: LocalStore, release: FakeRelease, tmp_path: Path
) -> None:
    extract(store, release, tmp_path)
    expected = clip_rows(store, tmp_path)

    reordered = FakeRelease(release_tar(traces_first=True))
    save_manifest(store, ok_manifest(reordered.assets()))
    summary = extract(store, reordered, tmp_path)

    assert summary.passes == 2
    assert reordered.opened == list(reordered.parts) * 2
    assert clip_rows(store, tmp_path) == expected
    assert [row[0] for row in aircraft_rows(store, tmp_path)] == ["a71aa5", "a8c6e8"]


def test_part_that_differs_fails_the_date_storing_nothing(
    store: LocalStore, release: FakeRelease, tmp_path: Path
) -> None:
    last = list(release.parts)[-1]
    release.parts[last] = release.parts[last][:-1] + b"\x01"
    with pytest.raises(ReleaseMismatchError, match=last):
        extract(store, release, tmp_path)
    assert store.list_keys("raw/") == []
    assert store.list_keys("clips/") == []
    assert store.list_keys("aircraft/") == []
    assert store.list_keys("runs/") == []


def test_release_without_advisory_file_fails_the_date(store: LocalStore, tmp_path: Path) -> None:
    empty = FakeRelease(b"\x00" * 10_240)
    save_manifest(store, ok_manifest(empty.assets()))
    with pytest.raises(ExtractError, match=re.escape(f"{TAG} holds no acas/acas.json.gz")):
        extract(store, empty, tmp_path)
    assert store.list_keys("runs/") == []


@pytest.mark.parametrize("status", [SourceStatus.MISSING, None])
def test_date_without_an_ok_manifest_fails(
    tmp_path: Path, release: FakeRelease, status: SourceStatus | None
) -> None:
    store = LocalStore(tmp_path / "private")
    if status is not None:
        unusable = {"status": status, "repository": None, "release_tag": None, "instance": None}
        fields = ok_manifest(release.assets()).model_dump() | unusable | {"assets": ()}
        save_manifest(store, SourceManifest(**fields))
    expected = "missing" if status else "no manifest"
    message = f"2026-11-29 has no ok source manifest to extract from ({expected})"
    with pytest.raises(ExtractError, match=re.escape(message)):
        extract(store, release, tmp_path)
