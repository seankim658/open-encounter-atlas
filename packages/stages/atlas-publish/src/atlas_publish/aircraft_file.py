"""Write and check a date's published aircraft file.

The published file holds the record of each aircraft with points in the
date's published clip file, and no other, since the private aircraft file
also covers aircraft clipped only for events the advisory stage left out.
Rows are sorted by address.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from atlas_publish.clip_file import sql_string
from atlas_schemas.published import PUBLISHED_RA_AIRCRAFT_COLUMNS


class AircraftFileError(Exception):
    """A published aircraft file does not hold one row for each aircraft its clips hold."""


def published_aircraft_query(aircraft_file: Path, published_clips: Path) -> str:
    """Return the query selecting AIRCRAFT_FILE's rows for the aircraft PUBLISHED_CLIPS holds.

    COPY takes no parameters, so the paths are quoted into the text, and
    every other name in it is one of the published aircraft columns.
    """
    columns = [f"CAST({name} AS {kind}) AS {name}" for name, kind in PUBLISHED_RA_AIRCRAFT_COLUMNS]
    return (
        f"SELECT {', '.join(columns)} "  # noqa: S608
        f"FROM read_parquet({sql_string(aircraft_file)}) "
        f"WHERE address IN (SELECT address FROM read_parquet({sql_string(published_clips)})) "
        "ORDER BY address"
    )


def write_published_aircraft(
    connection: duckdb.DuckDBPyConnection, sources: tuple[Path, Path], path: Path
) -> None:
    """Write the published aircraft file of SOURCES to PATH.

    SOURCES are the private aircraft file and the date's published clip file.
    """
    aircraft_file, published_clips = sources
    query = published_aircraft_query(aircraft_file, published_clips)
    connection.execute(f"COPY ({query}) TO {sql_string(path)} (FORMAT parquet, COMPRESSION zstd)")


def check_published_aircraft(
    connection: duckdb.DuckDBPyConnection, path: Path, published_clips: Path
) -> int:
    """Fail unless PATH has one row for each aircraft PUBLISHED_CLIPS holds. Return its rows."""
    check_one_row_each(connection, path)
    missing = addresses_only_in(connection, published_clips, path)
    if missing:
        raise AircraftFileError(
            f"every aircraft in the clip file must have a row, but {len(missing)} have none, "
            f"such as {missing[0]}"
        )
    extra = addresses_only_in(connection, path, published_clips)
    if extra:
        raise AircraftFileError(
            f"every row must be an aircraft in the clip file, but {len(extra)} are not, "
            f"such as {extra[0]}"
        )
    row = connection.execute("SELECT count(*) FROM read_parquet(?)", [str(path)]).fetchone()
    return int(row[0]) if row else 0


def check_one_row_each(connection: duckdb.DuckDBPyConnection, path: Path) -> None:
    repeated = connection.execute(
        "SELECT address, count(*) FROM read_parquet(?) GROUP BY address HAVING count(*) > 1 "
        "ORDER BY address",
        [str(path)],
    ).fetchall()
    if repeated:
        address, rows = repeated[0]
        raise AircraftFileError(
            f"each aircraft must have one row, but {len(repeated)} have more, "
            f"such as {address} with {rows}"
        )


def addresses_only_in(
    connection: duckdb.DuckDBPyConnection, first: Path, second: Path
) -> list[str]:
    """Return, in order, each address the Parquet file FIRST holds that SECOND does not."""
    rows = connection.execute(
        "SELECT address FROM read_parquet(?) EXCEPT SELECT address FROM read_parquet(?) "
        "ORDER BY address",
        [str(first), str(second)],
    ).fetchall()
    return [str(row[0]) for row in rows]
