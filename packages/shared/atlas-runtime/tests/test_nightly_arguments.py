from __future__ import annotations

import argparse
import datetime as dt
import logging

import pytest

from atlas_runtime.dates import add_date_arguments
from atlas_runtime.nightly import add_nightly_arguments, check_nightly_arguments, limit_dates

DAYS = [dt.date(2026, 12, day) for day in (9, 8, 7)]


def parsed(*argv: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="atlas-test")
    add_date_arguments(parser, required=False)
    add_nightly_arguments(parser, "the dates due", 6)
    arguments = parser.parse_args(list(argv))
    check_nightly_arguments(parser, arguments)
    return arguments


def test_nightly_run_takes_a_limit() -> None:
    arguments = parsed("--nightly", "--max-dates", "3")
    assert (arguments.nightly, arguments.max_dates) == (True, 3)


def test_named_dates_need_no_nightly_options() -> None:
    assert parsed("2026-12-09").max_dates is None


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["--nightly", "2026-11-29"],
        ["2026-11-29", "--max-dates", "2"],
        ["--nightly", "--max-dates", "0"],
        ["--nightly", "--max-dates", "two"],
    ],
)
def test_bad_arguments_exit_with_status_2(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        parsed(*argv)
    assert raised.value.code == 2


def test_dates_past_the_limit_are_logged_and_left(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        assert limit_dates(DAYS, 1) == DAYS[:1]
    assert "2 more dates wait for a later run: 2026-12-08, 2026-12-07" in caplog.text


def test_dates_within_the_limit_are_all_kept(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        assert limit_dates(DAYS, 3) == DAYS
    assert "wait for a later run" not in caplog.text
