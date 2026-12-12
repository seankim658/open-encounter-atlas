"""Write the advisory messages of a date's kept events to a Parquet file.

Rows follow the events' order, and each event's messages keep their time
order, so one event's messages sit together.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path

import duckdb

from atlas_advisory.events import AdvisoryEvent
from atlas_advisory.messages import AdvisoryMessage
from atlas_parquet.writer import write_rows
from atlas_ra.results import utc_text
from atlas_schemas.provenance import Provenance
from atlas_schemas.ra_messages import RA_MESSAGE_COLUMNS


def write_message_file(
    connection: duckdb.DuckDBPyConnection,
    events: Sequence[AdvisoryEvent],
    provenance: Provenance,
    path: Path,
) -> None:
    """Write the messages of EVENTS to PATH, a file with no rows when EVENTS is empty."""
    write_rows(connection, message_rows(events, provenance), RA_MESSAGE_COLUMNS, path)


def message_rows(
    events: Sequence[AdvisoryEvent], provenance: Provenance
) -> Iterator[dict[str, object]]:
    for event in events:
        for message in event.messages:
            yield message_row(event.key, message, provenance)


def message_row(
    event_key: str, message: AdvisoryMessage, provenance: Provenance
) -> dict[str, object]:
    """Return MESSAGE's row, with an empty complement stored as null."""
    return {
        "date": provenance.date.isoformat(),
        "event_key": event_key,
        "address": message.address,
        "time_utc": utc_text(message.time),
        "advisory": message.advisory,
        "advisory_complement": message.complement or None,
        "threat_identity_type": message.threat_identity,
        "threat_address": message.threat,
        "lat": message.lat,
        "lon": message.lon,
        "altitude_ft": message.altitude_ft,
        "on_ground": message.on_ground,
        **provenance.columns(),
    }
