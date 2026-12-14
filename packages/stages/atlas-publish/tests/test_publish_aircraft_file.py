from __future__ import annotations

from pathlib import Path

import duckdb
import pytest
from publish_kit import DATE, aircraft, event_key, point, write_clip_file, write_event_file

from atlas_parquet.writer import connect, write_rows
from atlas_publish.aircraft_file import (
    AircraftFileError,
    check_published_aircraft,
    write_published_aircraft,
)
from atlas_publish.clip_file import write_published_clips
from atlas_schemas.aircraft import AIRCRAFT_COLUMNS
from atlas_schemas.published import PUBLISHED_RA_AIRCRAFT_COLUMNS

CRJ = event_key("a71aa5")
DROPPED = event_key("aaaaaa", 100.0)


class Publisher:
    """Write private clip, event and aircraft files, publish them and check the result."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.clips = root / "published-clips.parquet"
        self.aircraft_file = root / "aircraft.parquet"
        self.output = root / "published-aircraft.parquet"

    def publish(self, points: list[dict[str, object]], records: list[dict[str, object]]) -> None:
        """Publish the clips of POINTS for the event CRJ, then the aircraft of RECORDS."""
        write_clip_file(self.root / "clips.parquet", points, self.root)
        write_event_file(self.root / "events.parquet", [CRJ], self.root)
        with connect(256, self.root / "spill") as connection:
            write_rows(connection, records, AIRCRAFT_COLUMNS, self.aircraft_file)
            sources = (self.root / "clips.parquet", self.root / "events.parquet")
            write_published_clips(connection, sources, self.clips, 4096)
            write_published_aircraft(connection, (self.aircraft_file, self.clips), self.output)

    def addresses(self) -> list[str]:
        query = "SELECT address FROM read_parquet(?)"
        with duckdb.connect() as connection:
            return [row[0] for row in connection.execute(query, [str(self.output)]).fetchall()]

    def check(self, path: Path | None = None) -> int:
        with connect(256, self.root / "spill") as connection:
            return check_published_aircraft(connection, path or self.output, self.clips)


@pytest.fixture
def publisher(tmp_path: Path) -> Publisher:
    return Publisher(tmp_path)


def test_file_has_the_published_columns_and_types(publisher: Publisher) -> None:
    publisher.publish([point("a71aa5", [CRJ], 1.0)], [aircraft("a71aa5")])
    relation = duckdb.read_parquet(str(publisher.output))
    columns = [
        (name, str(kind)) for name, kind in zip(relation.columns, relation.types, strict=True)
    ]
    assert columns == list(PUBLISHED_RA_AIRCRAFT_COLUMNS)


def test_each_published_aircraft_keeps_its_record(publisher: Publisher) -> None:
    publisher.publish([point("a71aa5", [CRJ], 1.0)], [aircraft("a71aa5")])
    relation = duckdb.read_parquet(str(publisher.output))
    [row] = [dict(zip(relation.columns, values, strict=True)) for values in relation.fetchall()]
    assert row["date"] == DATE
    assert (row["registration"], row["aircraft_type"], row["database_flags"]) == (
        "NAA5",
        "CRJ9",
        [],
    )


def test_only_aircraft_in_the_published_clips_are_kept(publisher: Publisher) -> None:
    points = [point("a71aa5", [CRJ], 1.0), point("aaaaaa", [DROPPED], 2.0)]
    publisher.publish(points, [aircraft("aaaaaa"), aircraft("a71aa5")])
    assert publisher.addresses() == ["a71aa5"]
    assert publisher.check() == 1


def test_rows_are_sorted_by_address(publisher: Publisher) -> None:
    points = [point("a8c6e8", [CRJ], 1.0), point("a71aa5", [CRJ], 2.0)]
    publisher.publish(points, [aircraft("a8c6e8"), aircraft("a71aa5")])
    assert publisher.addresses() == ["a71aa5", "a8c6e8"]


def test_an_aircraft_with_two_rows_is_refused(publisher: Publisher) -> None:
    publisher.publish([point("a71aa5", [CRJ], 1.0)], [aircraft("a71aa5"), aircraft("a71aa5")])
    with pytest.raises(AircraftFileError, match="1 have more, such as a71aa5 with 2"):
        publisher.check()


def test_a_clipped_aircraft_without_a_row_is_refused(publisher: Publisher) -> None:
    points = [point("a71aa5", [CRJ], 1.0), point("a8c6e8", [CRJ], 2.0)]
    publisher.publish(points, [aircraft("a71aa5")])
    with pytest.raises(AircraftFileError, match="1 have none, such as a8c6e8"):
        publisher.check()


def test_a_row_for_an_aircraft_not_in_the_clips_is_refused(publisher: Publisher) -> None:
    publisher.publish([point("a71aa5", [CRJ], 1.0)], [aircraft("a71aa5")])
    unpublished = publisher.root / "unfiltered.parquet"
    with connect(256, publisher.root / "spill") as connection:
        records = [aircraft("a71aa5"), aircraft("ffffff")]
        write_rows(connection, records, AIRCRAFT_COLUMNS, unpublished)
    with pytest.raises(AircraftFileError, match="1 are not, such as ffffff"):
        publisher.check(unpublished)


def test_a_date_without_clips_publishes_no_aircraft(publisher: Publisher) -> None:
    publisher.publish([], [aircraft("a71aa5")])
    assert publisher.addresses() == []
    assert publisher.check() == 0
