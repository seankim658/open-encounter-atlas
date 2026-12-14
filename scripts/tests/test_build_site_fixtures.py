from __future__ import annotations

import itertools
import json
from pathlib import Path

import duckdb
from build_site_fixtures import DEFAULT_OUTPUT, build_site_fixtures


def files_under(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_committed_site_fixtures_match_a_fresh_build(tmp_path: Path) -> None:
    build_site_fixtures(tmp_path)
    for folder in ("published", "row-groups"):
        fresh = files_under(tmp_path / folder)
        committed = files_under(DEFAULT_OUTPUT / folder)
        stale = sorted(
            path
            for path in fresh.keys() | committed.keys()
            if fresh.get(path) != committed.get(path)
        )
        assert stale == [], (
            f"site/fixtures/{folder} differs from a fresh build in {', '.join(stale)}, "
            "so rebuild it with: uv run python scripts/build_site_fixtures.py"
        )


def test_the_build_holds_every_published_kind_of_file(tmp_path: Path) -> None:
    build_site_fixtures(tmp_path)
    names = sorted(files_under(tmp_path / "published"))
    assert [name for name in names if not name.startswith("config/")] == [
        "data-dictionary.md",
        "index.json",
        "ra/aircraft/2026-11-28.parquet",
        "ra/aircraft/2026-11-29.parquet",
        "ra/clips/2026-11-28.parquet",
        "ra/clips/2026-11-29.parquet",
        "ra/events/2026-11-28.parquet",
        "ra/events/2026-11-29.parquet",
        "ra/messages/2026-11-28.parquet",
        "ra/messages/2026-11-29.parquet",
    ]
    assert len([name for name in names if name.startswith("config/")]) == 1


def test_the_index_lists_a_date_of_each_source_status(tmp_path: Path) -> None:
    build_site_fixtures(tmp_path)
    index = json.loads((tmp_path / "published" / "index.json").read_text())
    statuses = [(entry["date"], entry["source_status"]) for entry in index["entries"]]
    assert statuses == [
        ("2026-11-27", "failed"),
        ("2026-11-28", "ok"),
        ("2026-11-29", "ok"),
        ("2026-11-30", "missing"),
    ]


def test_the_quiet_date_publishes_files_without_rows(tmp_path: Path) -> None:
    build_site_fixtures(tmp_path)
    folder = tmp_path / "published" / "ra"
    for kind in ("events", "messages", "clips", "aircraft"):
        path = folder / kind / "2026-11-28.parquet"
        rows = duckdb.execute("SELECT count(*) FROM read_parquet(?)", [str(path)]).fetchall()
        assert rows == [(0,)], f"{path} must hold no rows"


def test_the_row_group_clip_file_spans_events_across_row_groups(tmp_path: Path) -> None:
    build_site_fixtures(tmp_path)
    path = tmp_path / "row-groups" / "ra" / "clips" / "2026-11-29.parquet"
    groups = duckdb.execute(
        "SELECT stats_min, stats_max FROM parquet_metadata(?) "
        "WHERE path_in_schema = 'event_key' ORDER BY row_group_id",
        [str(path)],
    ).fetchall()
    assert len(groups) >= 3
    spanning = [
        later_min
        for (_, earlier_max), (later_min, _) in itertools.pairwise(groups)
        if later_min == earlier_max
    ]
    assert spanning, "some event's rows must continue from one row group into the next"


def test_published_clip_points_are_airborne(tmp_path: Path) -> None:
    build_site_fixtures(tmp_path)
    path = tmp_path / "published" / "ra" / "clips" / "2026-11-29.parquet"
    flags = duckdb.execute("SELECT DISTINCT on_ground FROM read_parquet(?)", [str(path)]).fetchall()
    assert flags == [(False,)]


def test_published_clip_points_keep_the_state_their_traces_report(tmp_path: Path) -> None:
    build_site_fixtures(tmp_path)
    path = tmp_path / "published" / "ra" / "clips" / "2026-11-29.parquet"
    reported = duckdb.execute(
        "SELECT address, count(squawk), count(selected_altitude_ft) FROM read_parquet(?) "
        "GROUP BY address ORDER BY address",
        [str(path)],
    ).fetchall()
    assert [(address, squawks > 0, selected > 0) for address, squawks, selected in reported] == [
        ("a71aa5", True, True),
        ("a8c6e8", True, False),
    ]


def test_published_aircraft_are_those_in_the_published_clips(tmp_path: Path) -> None:
    build_site_fixtures(tmp_path)
    folder = tmp_path / "published" / "ra"
    rows = duckdb.execute(
        "SELECT address, registration, aircraft_type, year_built, database_flags "
        "FROM read_parquet(?) ORDER BY address",
        [str(folder / "aircraft" / "2026-11-29.parquet")],
    ).fetchall()
    assert rows == [
        ("a71aa5", "N557NN", "CRJ9", 2014, []),
        ("a8c6e8", "N665BC", "E145", 2004, []),
    ]
