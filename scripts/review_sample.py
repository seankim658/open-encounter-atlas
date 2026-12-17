"""Draw the advisory events a maintainer replays before the layer's first release.

The draw takes events from a local copy of staging, as copy_staging.py
writes it, and spreads them over the staged dates: it shuffles the dates,
then takes one event from each in turn, each at random, until it has
enough. A plain random draw would favour the busiest dates, and the review
is meant to see many dates. The same seed and the same copy always draw the
same events.

It writes a checklist with one row per event, its replay address on a
locally run site, and empty columns for the reviewer's verdict and notes.
It never replaces a checklist that exists, since one may hold verdicts.

uv run python scripts/review_sample.py [--staging DIR] [--seed N] [--output FILE]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import random
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import duckdb

from atlas_schemas.manifest import SourceStatus
from atlas_schemas.publish_index import PublishIndex, parse_index
from atlas_schemas.published import INDEX_PATH, FileKind, Layer, published_path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STAGING = ROOT / "data" / "staging"
DEFAULT_REVIEW_DIR = ROOT / "data" / "review"
DEFAULT_SITE = "http://localhost:5173"
EVENT_COUNT = 50
MIN_DATES = 14
CHECKLIST_COLUMNS = (
    "number",
    "date",
    "event_key",
    "callsign",
    "aircraft_type",
    "advisories",
    "threat",
    "encounter",
    "closest_approach",
    "replay",
    "plausible",
    "notes",
)


class ReviewSampleError(Exception):
    """The staging copy cannot give the review the events it needs."""


@dataclass(frozen=True)
class Event:
    date: dt.date
    event_key: str
    callsign: str | None
    aircraft_type: str | None
    advisories: tuple[str, ...]
    threat_addresses: tuple[str, ...]
    encounter_key: str | None
    cpa_horizontal_nm: float | None
    cpa_vertical_ft: int | None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--staging", type=Path, default=DEFAULT_STAGING, help="a local copy of staging"
    )
    parser.add_argument(
        "--seed", type=int, default=1, help="the draw's seed, recorded in the file name"
    )
    parser.add_argument("--site", default=DEFAULT_SITE, help="the address the site runs at")
    parser.add_argument("--output", type=Path, help="the checklist to write, as CSV")
    args = parser.parse_args()
    output = args.output or DEFAULT_REVIEW_DIR / f"ra-review-seed-{args.seed}.csv"
    try:
        events = draw(read_events(args.staging), EVENT_COUNT, MIN_DATES, args.seed)
        write_checklist(output, events, args.site)
    except ReviewSampleError as error:
        raise SystemExit(f"review_sample: {error}") from error
    dates = len({event.date for event in events})
    print(f"wrote {len(events)} events from {dates} dates to {output}")


def read_events(staging: Path) -> dict[dt.date, list[Event]]:
    """Return the advisory events of every date the staging copy has files for."""
    index_file = staging / INDEX_PATH
    if not index_file.is_file():
        raise ReviewSampleError(f"{staging} must hold {INDEX_PATH}, as copy_staging.py writes it")
    index = parse_index(index_file.read_bytes(), str(index_file))
    by_date: dict[dt.date, list[Event]] = {}
    for date in built_dates(index):
        events = read_date(staging / published_path(Layer.RA, FileKind.EVENTS, date), date)
        if events:
            by_date[date] = events
    return by_date


def built_dates(index: PublishIndex) -> list[dt.date]:
    return [
        entry.date
        for entry in index.entries
        if entry.layer is Layer.RA and entry.source_status is SourceStatus.OK
    ]


def read_date(path: Path, date: dt.date) -> list[Event]:
    """Return the events in one date's events file, in event key order."""
    with duckdb.connect() as connection:
        rows = connection.execute(
            "SELECT event_key, callsign, aircraft_type, advisories, threat_addresses, "
            "encounter_key, cpa_horizontal_nm, cpa_vertical_ft "
            "FROM read_parquet(?) ORDER BY event_key",
            [str(path)],
        ).fetchall()
    return [
        Event(
            date,
            key,
            callsign,
            kind,
            tuple(advisories),
            tuple(threats),
            encounter,
            horizontal,
            vertical,
        )
        for key, callsign, kind, advisories, threats, encounter, horizontal, vertical in rows
    ]


def draw(by_date: dict[dt.date, list[Event]], count: int, min_dates: int, seed: int) -> list[Event]:
    """Return COUNT events spread over the dates, taking one from each date in turn."""
    if len(by_date) < min_dates:
        raise ReviewSampleError(
            f"the review needs events from at least {min_dates} dates, "
            f"but staging has {len(by_date)}"
        )
    total = sum(len(events) for events in by_date.values())
    if total < count:
        raise ReviewSampleError(f"the review needs {count} events, but staging has {total}")
    # The draw only needs to be repeatable, not unpredictable.
    rng = random.Random(seed)  # noqa: S311
    dates = sorted(by_date)
    rng.shuffle(dates)
    pools = {date: rng.sample(by_date[date], len(by_date[date])) for date in dates}
    drawn: list[Event] = []
    while len(drawn) < count:
        for date in dates:
            if pools[date] and len(drawn) < count:
                drawn.append(pools[date].pop())
    return sorted(drawn, key=lambda event: event.event_key)


def write_checklist(output: Path, events: Sequence[Event], site: str) -> None:
    """Write the checklist to OUTPUT, refusing to replace one that exists."""
    if output.exists():
        raise ReviewSampleError(f"{output} exists and may hold verdicts, so name another file")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(CHECKLIST_COLUMNS)
        for number, event in enumerate(events, start=1):
            writer.writerow(checklist_row(number, event, site))


def checklist_row(number: int, event: Event, site: str) -> list[str]:
    return [
        str(number),
        event.date.isoformat(),
        event.event_key,
        event.callsign or "",
        event.aircraft_type or "",
        "; ".join(event.advisories),
        " ".join(event.threat_addresses) or "none named",
        "yes" if event.encounter_key else "no",
        closest_approach(event),
        replay_address(event.event_key, site),
        "",
        "",
    ]


def closest_approach(event: Event) -> str:
    if event.cpa_horizontal_nm is None or event.cpa_vertical_ft is None:
        return "none"
    return f"{event.cpa_horizontal_nm:.2f} nm, {event.cpa_vertical_ft} ft"


def replay_address(event_key: str, site: str) -> str:
    """Return the replay page of the event EVENT_KEY names, as DATE:ADDRESS:TIME."""
    date, address, time = event_key.split(":", 2)
    return f"{site.rstrip('/')}/{date}/{address}/{time}"


if __name__ == "__main__":
    main()
