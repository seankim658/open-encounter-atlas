from __future__ import annotations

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
    build_site_fixtures(tmp_path / "published")
    fresh = files_under(tmp_path / "published")
    committed = files_under(DEFAULT_OUTPUT)
    stale = sorted(
        path for path in fresh.keys() | committed.keys() if fresh.get(path) != committed.get(path)
    )
    assert stale == [], (
        f"site/fixtures/published differs from a fresh build in {', '.join(stale)}, "
        "so rebuild it with: uv run python scripts/build_site_fixtures.py"
    )


def test_the_build_holds_every_published_kind_of_file(tmp_path: Path) -> None:
    build_site_fixtures(tmp_path / "published")
    names = sorted(files_under(tmp_path / "published"))
    assert [name for name in names if not name.startswith("config/")] == [
        "data-dictionary.md",
        "index.json",
        "ra/clips/2026-11-29.parquet",
        "ra/events/2026-11-29.parquet",
        "ra/messages/2026-11-29.parquet",
    ]
    assert len([name for name in names if name.startswith("config/")]) == 1


def test_published_clip_points_are_airborne(tmp_path: Path) -> None:
    build_site_fixtures(tmp_path / "published")
    path = tmp_path / "published" / "ra" / "clips" / "2026-11-29.parquet"
    flags = duckdb.execute("SELECT DISTINCT on_ground FROM read_parquet(?)", [str(path)]).fetchall()
    assert flags == [(False,)]
