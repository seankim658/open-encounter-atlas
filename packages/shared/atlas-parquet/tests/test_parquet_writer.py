from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from atlas_parquet.writer import connect, write_rows

COLUMNS = (("name", "VARCHAR"), ("count", "INTEGER"), ("tags", "VARCHAR[]"))


@pytest.fixture
def connection(tmp_path: Path) -> duckdb.DuckDBPyConnection:
    return connect(400, tmp_path / "spill")


def read(path: Path) -> list[tuple[object, ...]]:
    return duckdb.read_parquet(str(path)).fetchall()


def test_rows_are_written_in_order_with_the_given_types(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = tmp_path / "out.parquet"
    write_rows(connection, [{"name": "b", "count": 2, "tags": ["x"]}, {"name": "a"}], COLUMNS, path)
    assert read(path) == [("b", 2, ["x"]), ("a", None, None)]
    result = duckdb.read_parquet(str(path))
    assert [str(kind) for kind in result.types] == ["VARCHAR", "INTEGER", "VARCHAR[]"]


def test_no_rows_write_a_file_with_the_columns_only(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = tmp_path / "out.parquet"
    write_rows(connection, [], COLUMNS, path)
    assert read(path) == []
    assert duckdb.read_parquet(str(path)).columns == ["name", "count", "tags"]


def test_writing_twice_replaces_the_file(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = tmp_path / "out.parquet"
    write_rows(connection, [{"name": "a"}, {"name": "b"}], COLUMNS, path)
    write_rows(connection, [{"name": "c"}], COLUMNS, path)
    assert read(path) == [("c", None, None)]


def test_path_with_a_quote_is_written(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = tmp_path / "it's" / "out.parquet"
    path.parent.mkdir()
    write_rows(connection, [{"name": "a"}], COLUMNS, path)
    assert read(path) == [("a", None, None)]


def test_staging_file_is_removed(connection: duckdb.DuckDBPyConnection, tmp_path: Path) -> None:
    write_rows(connection, [{"name": "a"}], COLUMNS, tmp_path / "out.parquet")
    assert sorted(path.name for path in tmp_path.iterdir()) == ["out.parquet"]


def test_large_file_is_split_into_row_groups(
    connection: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    path = tmp_path / "out.parquet"
    write_rows(connection, ({"count": index} for index in range(45_000)), COLUMNS, path)
    groups = duckdb.execute(
        "SELECT DISTINCT row_group_id FROM parquet_metadata(?)", [str(path)]
    ).fetchall()
    assert len(groups) == 3


def test_connection_caps_memory_and_spills_to_the_scratch_folder(tmp_path: Path) -> None:
    settings = connect(400, tmp_path / "spill").execute(
        "SELECT current_setting('memory_limit'), current_setting('temp_directory'), "
        "current_setting('threads')"
    )
    assert settings.fetchall() == [("381.4 MiB", str(tmp_path / "spill"), 1)]
