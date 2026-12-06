from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from atlas_runtime.errors import RuntimeSetupError
from atlas_runtime.scratch import date_scratch

DATE = dt.date(2026, 11, 29)


def test_folder_is_empty_inside_and_gone_after(tmp_path: Path) -> None:
    with date_scratch(tmp_path, "extract", DATE) as folder:
        assert folder == tmp_path / "extract" / "2026-11-29"
        assert list(folder.iterdir()) == []
        (folder / "part.tar").write_bytes(b"x" * 100)
        (folder / "nested").mkdir()
        (folder / "nested" / "points.parquet").write_bytes(b"x")
    assert not folder.exists()


def fail_inside_scratch(root: Path) -> None:
    with date_scratch(root, "fetch", DATE) as folder:
        (folder / "partial").write_bytes(b"x")
        raise RuntimeError("date failed")


def test_folder_is_removed_when_the_date_fails(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="date failed"):
        fail_inside_scratch(tmp_path)
    assert not (tmp_path / "fetch" / "2026-11-29").exists()


def test_leftovers_from_a_killed_run_are_cleared(tmp_path: Path) -> None:
    leftover = tmp_path / "extract" / "2026-11-29"
    leftover.mkdir(parents=True)
    (leftover / "stale.tar").write_bytes(b"old")
    with date_scratch(tmp_path, "extract", DATE) as folder:
        assert list(folder.iterdir()) == []


def test_other_dates_are_left_alone(tmp_path: Path) -> None:
    other = tmp_path / "extract" / "2026-11-28"
    other.mkdir(parents=True)
    with date_scratch(tmp_path, "extract", DATE):
        pass
    assert other.exists()


@pytest.mark.parametrize("stage", ["", "../etc", "Fetch", "a/b"])
def test_stage_name_cannot_escape_the_root(tmp_path: Path, stage: str) -> None:
    with (
        pytest.raises(RuntimeSetupError, match="must be lower-case letters"),
        date_scratch(tmp_path, stage, DATE),
    ):
        pass
