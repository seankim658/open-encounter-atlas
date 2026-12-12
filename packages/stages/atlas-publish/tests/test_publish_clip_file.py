from __future__ import annotations

import datetime as dt
from pathlib import Path

import duckdb
import pytest
from publish_kit import event_key, point, track, write_clip_file, write_event_file

from atlas_parquet.writer import connect
from atlas_publish.clip_file import (
    ClipFileError,
    check_published_clips,
    write_published_clips,
)
from atlas_schemas.published import PUBLISHED_RA_CLIP_COLUMNS

CRJ = event_key("a71aa5")
ERJ = event_key("a8c6e8", 7114.5)
DROPPED = event_key("aaaaaa", 100.0)


class Publisher:
    """Write private clip and event files and publish them, reading the result back."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.clip_file = root / "clips.parquet"
        self.event_file = root / "events.parquet"
        self.output = root / "published.parquet"

    def publish(
        self, keys: list[str], points: list[dict[str, object]], row_group_rows: int = 4096
    ) -> None:
        write_clip_file(self.clip_file, points, self.root)
        write_event_file(self.event_file, keys, self.root)
        with connect(256, self.root / "spill") as connection:
            sources = (self.clip_file, self.event_file)
            write_published_clips(connection, sources, self.output, row_group_rows)

    def rows(self) -> list[tuple[str, str, dt.datetime]]:
        query = "SELECT event_key, address, time_utc FROM read_parquet(?)"
        with duckdb.connect() as connection:
            return [tuple(row) for row in connection.execute(query, [str(self.output)]).fetchall()]

    def check(self, row_group_rows: int) -> tuple[int, int]:
        with connect(256, self.root / "spill") as connection:
            facts = check_published_clips(connection, self.output, row_group_rows)
        return facts.rows, facts.row_groups


@pytest.fixture
def publisher(tmp_path: Path) -> Publisher:
    return Publisher(tmp_path)


def test_a_point_serving_two_events_is_published_once_for_each(publisher: Publisher) -> None:
    publisher.publish([CRJ, ERJ], [point("a71aa5", [CRJ, ERJ], 7114.0)])
    assert [row[0] for row in publisher.rows()] == [CRJ, ERJ]


def test_points_of_events_the_advisory_stage_left_out_are_not_published(
    publisher: Publisher,
) -> None:
    points = [point("a71aa5", [CRJ], 7114.0), point("aaaaaa", [DROPPED], 100.0)]
    publisher.publish([CRJ], points)
    assert [row[0] for row in publisher.rows()] == [CRJ]


def test_rows_are_sorted_by_event_then_address_then_time(publisher: Publisher) -> None:
    points = [
        point("a8c6e8", [CRJ, ERJ], 7116.0),
        point("a71aa5", [CRJ], 7115.0),
        point("a71aa5", [CRJ], 7114.0),
    ]
    publisher.publish([CRJ, ERJ], points)
    rows = publisher.rows()
    assert [row[:2] for row in rows] == [
        (CRJ, "a71aa5"), (CRJ, "a71aa5"), (CRJ, "a8c6e8"), (ERJ, "a8c6e8"),
    ]  # fmt: skip
    assert rows[0][2] < rows[1][2]


def test_columns_are_the_published_clip_columns(publisher: Publisher) -> None:
    publisher.publish([CRJ], [point("a71aa5", [CRJ], 7114.0)])
    query = f"DESCRIBE SELECT * FROM read_parquet('{publisher.output}')"  # noqa: S608
    with duckdb.connect() as connection:
        described = connection.execute(query).fetchall()
    expected = [
        (name, kind.replace("TIMESTAMPTZ", "TIMESTAMP WITH TIME ZONE"))
        for name, kind in PUBLISHED_RA_CLIP_COLUMNS
    ]
    assert [(row[0], row[1]) for row in described] == expected


def test_times_are_published_as_utc_timestamps(publisher: Publisher) -> None:
    publisher.publish([CRJ], [point("a71aa5", [CRJ], 7114.2)])
    [(_, _, time)] = publisher.rows()
    assert time == dt.datetime(2026, 11, 29, 1, 58, 34, 200_000, tzinfo=dt.UTC)


def test_a_day_is_split_into_small_row_groups_in_key_order(publisher: Publisher) -> None:
    keys = [event_key(f"a{index:05x}", 1000.0 + index) for index in range(12)]
    points = [row for key in keys for row in track(key.split(":")[1], [key], 1000)]
    publisher.publish(keys, points, row_group_rows=2048)
    rows, row_groups = publisher.check(2048)
    assert rows == 12_000
    assert row_groups == 6


def test_no_kept_events_publishes_an_empty_file(publisher: Publisher) -> None:
    publisher.publish([], [point("aaaaaa", [DROPPED], 100.0)])
    assert publisher.rows() == []
    assert publisher.check(4096) == (0, 0)


def test_row_group_over_the_limit_is_refused(publisher: Publisher) -> None:
    publisher.publish([CRJ], track("a71aa5", [CRJ], 3000), row_group_rows=4096)
    with pytest.raises(ClipFileError, match="row group 0 must hold at most 2048 rows, but holds"):
        publisher.check(2048)


def test_row_groups_out_of_key_order_are_refused(publisher: Publisher) -> None:
    later, earlier = event_key("bbbbbb", 2000.0), event_key("aaaaaa", 1000.0)
    points = track("bbbbbb", [later], 2048) + track("aaaaaa", [earlier], 2048)
    write_clip_file(publisher.clip_file, points, publisher.root)
    duckdb.sql(
        "COPY (SELECT unnest(event_keys) AS event_key "  # noqa: S608
        f"FROM read_parquet('{publisher.clip_file}')) "
        f"TO '{publisher.output}' (FORMAT parquet, ROW_GROUP_SIZE 2048)"
    )
    with pytest.raises(ClipFileError, match="row group 1 must start at or after"):
        publisher.check(2048)
