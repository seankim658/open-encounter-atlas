"""Write and check a date's published clip file.

A point that serves several events appears once for each of them, so a
reader filtering on one event key finds every point of that event in one
sorted run. Only points of events the advisory stage kept are published,
since the private clip file also serves events it left out.

Times are published as UTC timestamps. Rows are sorted by event key,
address and time, and split into row groups of at most a configured size,
each recording its smallest and largest event key. A reader fetches the
file's footer, then only the row groups whose key range holds the event it
wants.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb

from atlas_schemas.published import PUBLISHED_RA_CLIP_COLUMNS


class ClipFileError(Exception):
    """A published clip file breaks a rule its readers rely on."""


@dataclass(frozen=True)
class ClipFileFacts:
    rows: int
    row_groups: int


PUBLISHED_SOURCES = {
    "event_key": "served.event_key",
    "time_utc": "to_timestamp(clips.time)",
}
"""The expression each published clip column comes from, where it is not the same column."""


def sql_string(path: Path) -> str:
    """Quote PATH as an SQL string literal, for statements that take no parameters."""
    return "'" + str(path).replace("'", "''") + "'"


def published_clip_query(clip_file: Path, event_file: Path) -> str:
    """Return the query selecting CLIP_FILE's published rows.

    COPY takes no parameters, so the paths are quoted into the text, and
    every other name in it is one of the published clip columns.
    """
    columns = []
    for name, kind in PUBLISHED_RA_CLIP_COLUMNS:
        columns.append(f"CAST({PUBLISHED_SOURCES.get(name, f'clips.{name}')} AS {kind}) AS {name}")
    return (
        f"SELECT {', '.join(columns)} "  # noqa: S608
        f"FROM read_parquet({sql_string(clip_file)}) AS clips, "
        "unnest(clips.event_keys) AS served(event_key) "
        f"WHERE served.event_key IN (SELECT event_key FROM read_parquet({sql_string(event_file)})) "
        "ORDER BY event_key, address, time_utc"
    )


def write_published_clips(
    connection: duckdb.DuckDBPyConnection,
    sources: tuple[Path, Path],
    path: Path,
    row_group_rows: int,
) -> None:
    """Write the published clip file of SOURCES, a private clip file and its event file, to PATH."""
    clip_file, event_file = sources
    query = published_clip_query(clip_file, event_file)
    connection.execute(
        f"COPY ({query}) TO {sql_string(path)} "
        f"(FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE {row_group_rows})"
    )


def check_published_clips(
    connection: duckdb.DuckDBPyConnection, path: Path, row_group_rows: int
) -> ClipFileFacts:
    """Fail unless PATH's row groups are small enough, carry key ranges and are in key order."""
    groups = connection.execute(
        "SELECT row_group_num_rows, stats_min, stats_max FROM parquet_metadata(?) "
        "WHERE path_in_schema = 'event_key' ORDER BY row_group_id",
        [str(path)],
    ).fetchall()
    previous_max: str | None = None
    for index, (rows, smallest, largest) in enumerate(groups):
        check_group(index, (rows, smallest, largest), row_group_rows)
        if previous_max is not None and smallest < previous_max:
            raise ClipFileError(
                f"row group {index} must start at or after the key the one before it ends "
                f"with, {previous_max!r}, but starts at {smallest!r}"
            )
        previous_max = largest
    return ClipFileFacts(sum(group[0] for group in groups), len(groups))


def check_group(index: int, group: tuple[int, str | None, str | None], row_group_rows: int) -> None:
    rows, smallest, largest = group
    if rows > row_group_rows:
        raise ClipFileError(
            f"row group {index} must hold at most {row_group_rows} rows, but holds {rows}"
        )
    if smallest is None or largest is None:
        raise ClipFileError(f"row group {index} must record its smallest and largest event key")
