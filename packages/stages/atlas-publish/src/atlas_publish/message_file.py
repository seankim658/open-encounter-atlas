"""Check that a date's advisory message file matches its event file before both are staged.

Every message must belong to an event in the event file, and every event
must have a message, so a reader joining the two by event key finds no
orphans on either side.
"""

from __future__ import annotations

from pathlib import Path

import duckdb


class MessageFileError(Exception):
    """A message file does not match the event file staged beside it."""


def check_messages(
    connection: duckdb.DuckDBPyConnection, event_file: Path, message_file: Path
) -> int:
    """Return MESSAGE_FILE's row count, failing unless it matches EVENT_FILE by event key."""
    paths = [str(message_file), str(event_file)]
    orphan = connection.execute(
        "SELECT event_key FROM read_parquet(?) "
        "WHERE event_key NOT IN (SELECT event_key FROM read_parquet(?)) LIMIT 1",
        paths,
    ).fetchall()
    if orphan:
        raise MessageFileError(f"message of event {orphan[0][0]} must belong to a staged event")
    silent = connection.execute(
        "SELECT event_key FROM read_parquet(?) "
        "WHERE event_key NOT IN (SELECT event_key FROM read_parquet(?)) LIMIT 1",
        [str(event_file), str(message_file)],
    ).fetchall()
    if silent:
        raise MessageFileError(f"event {silent[0][0]} must have at least one message")
    rows = connection.execute("SELECT count(*) FROM read_parquet(?)", [str(message_file)])
    return int(rows.fetchall()[0][0])
