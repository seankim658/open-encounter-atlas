"""The nightly run's command-line options, and the limit on how many dates it builds.

A stage given --nightly chooses its own dates and builds at most --max-dates
of them, newest first. Dates left over wait for the next run, so a backlog
clears over several nights instead of one long one.
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
from collections.abc import Sequence

logger = logging.getLogger(__name__)


def positive_count(text: str) -> int:
    if not text.isdigit() or int(text) == 0:
        raise argparse.ArgumentTypeError(f"must be a whole number above 0, got {text!r}")
    return int(text)


def add_nightly_arguments(
    parser: argparse.ArgumentParser, chooses: str, default_max_dates: int
) -> None:
    """Add --nightly and --max-dates. CHOOSES says which dates a nightly run builds."""
    parser.add_argument(
        "--nightly",
        action="store_true",
        help=f"build {chooses}, newest first, instead of naming dates",
    )
    parser.add_argument(
        "--max-dates",
        type=positive_count,
        default=None,
        metavar="N",
        help=f"with --nightly, build at most N dates (default {default_max_dates})",
    )


def check_nightly_arguments(parser: argparse.ArgumentParser, arguments: argparse.Namespace) -> None:
    """Exit through PARSER unless ARGUMENTS name dates or ask for a nightly run, but not both."""
    if bool(arguments.dates) == arguments.nightly:
        parser.error("name DATE arguments or give --nightly, but not both")
    if arguments.max_dates is not None and not arguments.nightly:
        parser.error("--max-dates applies only with --nightly")


def limit_dates(due: Sequence[dt.date], limit: int) -> list[dt.date]:
    """Return the first LIMIT of DUE, newest first, logging the dates left for a later run."""
    if len(due) > limit:
        waiting = ", ".join(date.isoformat() for date in due[limit:])
        logger.info("%d more dates wait for a later run: %s", len(due) - limit, waiting)
    return list(due[:limit])
