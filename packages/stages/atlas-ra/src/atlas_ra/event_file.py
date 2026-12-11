"""Write a date's advisory events to a Parquet file, one row per kept event.

Rows keep the order of the events, by start time and then address, and
every row names the release, config and code it came from.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import duckdb

from atlas_parquet.writer import write_rows
from atlas_ra.results import EventResult, event_row
from atlas_schemas.provenance import Provenance
from atlas_schemas.ra_events import RA_EVENT_COLUMNS


def write_event_file(
    connection: duckdb.DuckDBPyConnection,
    results: Sequence[EventResult],
    provenance: Provenance,
    path: Path,
) -> None:
    """Write RESULTS to PATH, a file with no rows when RESULTS is empty."""
    rows = (event_row(result, provenance) for result in results)
    write_rows(connection, rows, RA_EVENT_COLUMNS, path)
