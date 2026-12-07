from __future__ import annotations

import datetime as dt

from atlas_fetch.nightly import is_recent, nightly_dates
from atlas_schemas.manifest import SourceStatus

TODAY = dt.date(2026, 12, 1)


def days_back(days: int) -> dt.date:
    return TODAY - dt.timedelta(days=days)


def test_without_stored_manifests_the_last_week_is_fetched() -> None:
    assert nightly_dates(TODAY, lambda date: None) == [days_back(n) for n in range(7, 0, -1)]


def test_older_dates_are_retried_for_a_month_while_missing_or_failed() -> None:
    stored = {
        days_back(8): SourceStatus.MISSING,
        days_back(15): SourceStatus.OK,
        days_back(20): SourceStatus.FAILED,
        days_back(30): SourceStatus.MISSING,
        days_back(31): SourceStatus.MISSING,
    }
    dates = nightly_dates(TODAY, stored.get)
    assert dates == [days_back(30), days_back(20), days_back(8)] + [
        days_back(n) for n in range(7, 0, -1)
    ]


def test_recent_week_ends_before_today() -> None:
    assert is_recent(days_back(1), TODAY)
    assert is_recent(days_back(7), TODAY)
    assert not is_recent(days_back(8), TODAY)
    assert not is_recent(TODAY, TODAY)
