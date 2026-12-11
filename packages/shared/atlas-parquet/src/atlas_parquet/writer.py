"""Write rows to a zstd-compressed Parquet file with DuckDB, on a small shared host.

Rows pass to DuckDB through a JSON-lines scratch file. Handing DuckDB the
same rows as Python lists took about four times the memory. One thread and
row groups of ROW_GROUP_ROWS rows keep DuckDB's own buffers small for the
same reason.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

import duckdb

ROW_GROUP_ROWS = 20_000

Columns = Sequence[tuple[str, str]]
"""Each column's name and DuckDB type, in file order."""


def connect(memory_limit_mb: int, spill_dir: Path) -> duckdb.DuckDBPyConnection:
    """Open an in-memory DuckDB on one thread that spills to SPILL_DIR past MEMORY_LIMIT_MB."""
    return duckdb.connect(
        ":memory:",
        config={
            "memory_limit": f"{memory_limit_mb}MB",
            "temp_directory": str(spill_dir),
            "threads": 1,
        },
    )


def write_rows(
    connection: duckdb.DuckDBPyConnection,
    rows: Iterable[Mapping[str, object]],
    columns: Columns,
    path: Path,
) -> None:
    """Write ROWS to PATH in their given order, a file with no rows when ROWS is empty.

    Each row maps column names to JSON values. A column a row leaves out is null.
    """
    staged = path.with_name(path.name + ".jsonl")
    try:
        with staged.open("w", encoding="utf-8") as lines:
            for row in rows:
                lines.write(json.dumps(row) + "\n")
        relation = connection.read_json(
            str(staged), columns=dict(columns), format="newline_delimited"
        )
        relation.write_parquet(str(path), compression="zstd", row_group_size=ROW_GROUP_ROWS)
    finally:
        staged.unlink(missing_ok=True)
