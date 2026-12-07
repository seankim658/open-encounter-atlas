"""Read the UTC dates a stage runs for from its command line."""

from __future__ import annotations

import argparse
import datetime as dt
import re

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RANGE_SEPARATOR = ".."


def parse_date(text: str) -> dt.date:
    if not ISO_DATE.match(text):
        raise argparse.ArgumentTypeError(f"a date must be written YYYY-MM-DD, got {text!r}")
    try:
        return dt.date.fromisoformat(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"{text!r} is not a real date: {error}") from error


def parse_date_argument(text: str) -> list[dt.date]:
    """Read one date, or an inclusive range written START..END, as a list of dates."""
    if RANGE_SEPARATOR not in text:
        return [parse_date(text)]
    start_text, _, end_text = text.partition(RANGE_SEPARATOR)
    start, end = parse_date(start_text), parse_date(end_text)
    if end < start:
        raise argparse.ArgumentTypeError(f"range {text!r} ends before it starts")
    return [start + dt.timedelta(days=offset) for offset in range((end - start).days + 1)]


def add_date_arguments(parser: argparse.ArgumentParser, *, required: bool = True) -> None:
    """Add the DATE arguments. A stage that can choose its own dates passes required=False."""
    parser.add_argument(
        "dates",
        nargs="+" if required else "*",
        type=parse_date_argument,
        metavar="DATE",
        help="a UTC date as YYYY-MM-DD, or an inclusive range as START..END",
    )


def dates_from(arguments: argparse.Namespace) -> list[dt.date]:
    """Return every date the arguments name, once each and in order."""
    named: list[list[dt.date]] = arguments.dates
    return sorted({date for dates in named for date in dates})
