from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pytest

from atlas_parquet.footer import ParquetFooterError, footer_bytes


def written(path: Path, rows: int, row_group_rows: int = 100_000) -> bytes:
    numbers = duckdb.sql("SELECT range AS n FROM range($rows)", params={"rows": rows})
    assert numbers is not None
    numbers.write_parquet(str(path), row_group_size=row_group_rows)
    return path.read_bytes()


def test_footer_holds_the_metadata_its_length_and_the_magic(tmp_path: Path) -> None:
    data = written(tmp_path / "numbers.parquet", 1000)
    footer = footer_bytes(data)
    metadata = int.from_bytes(data[-8:-4], "little")
    assert footer == metadata + 8
    assert data[-footer:].endswith(b"PAR1")


def test_footer_grows_with_the_row_groups(tmp_path: Path) -> None:
    one = footer_bytes(written(tmp_path / "one.parquet", 10))
    many = footer_bytes(written(tmp_path / "many.parquet", 10_000, row_group_rows=2048))
    assert many > one


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"", "a Parquet file must end with b'PAR1', but these bytes do not"),
        (b"PAR1\x00\x00\x00\x00PAR0", "a Parquet file must end with b'PAR1'"),
        (
            b"PAR1\xff\x00\x00\x00PAR1",
            "a Parquet file's footer must fit after its leading b'PAR1', "
            "but these 12 bytes give it 263",
        ),
    ],
)
def test_bytes_that_are_not_a_parquet_file_are_refused(data: bytes, expected: str) -> None:
    with pytest.raises(ParquetFooterError, match=re.escape(expected)):
        footer_bytes(data)
