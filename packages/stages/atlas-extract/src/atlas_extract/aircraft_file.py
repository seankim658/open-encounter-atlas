"""Write the record of each aircraft a date's clips hold to a Parquet file.

Rows are sorted by address. Every row also names the release, config and
code it came from.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import duckdb

from atlas_extract.traces import AircraftRecord
from atlas_parquet.writer import write_rows
from atlas_schemas.aircraft import AIRCRAFT_COLUMNS
from atlas_schemas.provenance import Provenance


def write_aircraft_file(
    connection: duckdb.DuckDBPyConnection,
    records: Iterable[AircraftRecord],
    provenance: Provenance,
    path: Path,
) -> None:
    """Write RECORDS to PATH, a file with no rows when RECORDS is empty."""
    ordered = sorted(records, key=lambda record: record.address)
    rows = (aircraft_row(record, provenance) for record in ordered)
    write_rows(connection, rows, AIRCRAFT_COLUMNS, path)


def aircraft_row(record: AircraftRecord, provenance: Provenance) -> dict[str, object]:
    flags = record.database_flags
    return {
        "date": provenance.date.isoformat(),
        "address": record.address,
        "registration": record.registration,
        "aircraft_type": record.aircraft_type,
        "type_description": record.type_description,
        "owner_operator": record.owner_operator,
        "year_built": record.year_built,
        "database_flags": None if flags is None else list(flags),
        **provenance.columns(),
    }
