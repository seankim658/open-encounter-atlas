"""Choose the dates a nightly run fetches.

Every night looks again at the last week, so a release that finishes late
or a larger one that arrives later still gets picked up. Dates further back
are retried for a month while they have no release, since a release has
arrived as late as 24 days after its date.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

from atlas_schemas.manifest import SourceStatus

RECENT_DAYS = 7
RETRY_DAYS = 30
RETRIED = frozenset({SourceStatus.MISSING, SourceStatus.FAILED})

StatusLookup = Callable[[dt.date], SourceStatus | None]


def nightly_dates(today: dt.date, stored_status: StatusLookup) -> list[dt.date]:
    """List, oldest first, the recent dates before TODAY and the older ones still to retry.

    STORED_STATUS gives the status of a date's stored manifest, or None when
    none is stored. Older dates without a manifest are left to a backfill.
    """
    dates = []
    for days_back in range(RETRY_DAYS, 0, -1):
        date = today - dt.timedelta(days=days_back)
        if days_back <= RECENT_DAYS or stored_status(date) in RETRIED:
            dates.append(date)
    return dates


def is_recent(date: dt.date, today: dt.date) -> bool:
    """Say whether DATE falls in the week before TODAY that every nightly run looks at."""
    return today - dt.timedelta(days=RECENT_DAYS) <= date < today
