from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

import pytest
from review_sample import (
    CHECKLIST_COLUMNS,
    Event,
    ReviewSampleError,
    draw,
    read_events,
    replay_address,
    write_checklist,
)

FIXTURES = Path(__file__).parents[2] / "site" / "fixtures" / "published"


def event(date: dt.date, number: int) -> Event:
    return Event(
        date=date,
        event_key=f"{date.isoformat()}:a{number:05x}:01:00:{number % 60:02d}.0",
        callsign=None,
        aircraft_type=None,
        advisories=("Climb",),
        threat_addresses=(),
        encounter_key=None,
        cpa_horizontal_nm=None,
        cpa_vertical_ft=None,
    )


def dates(count: int, events_each: int) -> dict[dt.date, list[Event]]:
    first = dt.date(2026, 12, 1)
    return {
        first + dt.timedelta(days=offset): [
            event(first + dt.timedelta(days=offset), number) for number in range(events_each)
        ]
        for offset in range(count)
    }


def test_draw_spreads_events_over_every_date_when_there_are_enough() -> None:
    drawn = draw(dates(16, 20), count=50, min_dates=14, seed=1)

    assert len(drawn) == 50
    assert len({item.event_key for item in drawn}) == 50
    assert len({item.date for item in drawn}) == 16


def test_draw_gives_the_same_events_for_the_same_seed() -> None:
    by_date = dates(16, 20)

    assert draw(by_date, 50, 14, seed=7) == draw(by_date, 50, 14, seed=7)
    assert draw(by_date, 50, 14, seed=7) != draw(by_date, 50, 14, seed=8)


def test_draw_takes_more_from_busy_dates_when_quiet_ones_run_out() -> None:
    by_date = dates(14, 1)
    first = dt.date(2026, 11, 1)
    by_date[first] = [event(first, number) for number in range(60)]

    drawn = draw(by_date, 50, 14, seed=1)

    assert sum(item.date == first for item in drawn) == 36


def test_draw_with_too_few_dates_names_the_rule() -> None:
    with pytest.raises(ReviewSampleError, match="at least 14 dates, but staging has 13"):
        draw(dates(13, 20), 50, 14, seed=1)


def test_draw_with_too_few_events_names_the_count() -> None:
    with pytest.raises(ReviewSampleError, match="needs 50 events, but staging has 42"):
        draw(dates(14, 3), 50, 14, seed=1)


def test_replay_address_follows_the_sites_date_address_time_path() -> None:
    address = replay_address("2026-11-29:a71aa5:01:58:34.2", "http://localhost:5173/")

    assert address == "http://localhost:5173/2026-11-29/a71aa5/01:58:34.2"


def test_read_events_reads_every_built_date_of_a_staging_copy() -> None:
    by_date = read_events(FIXTURES)
    keys = [item.event_key for item in by_date[dt.date(2026, 11, 29)]]

    assert "2026-11-29:a71aa5:01:58:34.2" in keys


def test_read_events_without_an_index_names_the_file_it_needs(tmp_path: Path) -> None:
    with pytest.raises(ReviewSampleError, match=r"must hold index\.json"):
        read_events(tmp_path)


def test_write_checklist_leaves_verdicts_empty_and_never_replaces_a_file(tmp_path: Path) -> None:
    output = tmp_path / "review" / "checklist.csv"
    events = draw(dates(14, 4), 50, 14, seed=1)

    write_checklist(output, events, "http://localhost:5173")
    with output.open(newline="") as file:
        rows = list(csv.DictReader(file))

    assert tuple(rows[0]) == CHECKLIST_COLUMNS
    assert len(rows) == 50
    assert all(row["plausible"] == "" and row["notes"] == "" for row in rows)
    with pytest.raises(ReviewSampleError, match="may hold verdicts"):
        write_checklist(output, events, "http://localhost:5173")
