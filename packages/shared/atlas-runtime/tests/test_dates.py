from __future__ import annotations

import argparse
import datetime as dt

import pytest

from atlas_runtime.dates import add_date_arguments, dates_from


def parse(*arguments: str) -> list[dt.date]:
    parser = argparse.ArgumentParser(prog="atlas-test", exit_on_error=False)
    add_date_arguments(parser)
    return dates_from(parser.parse_args(list(arguments)))


def test_single_date() -> None:
    assert parse("2026-11-29") == [dt.date(2026, 11, 29)]


def test_range_is_inclusive_and_crosses_months() -> None:
    assert parse("2026-11-29..2026-12-02") == [
        dt.date(2026, 11, 29),
        dt.date(2026, 11, 30),
        dt.date(2026, 12, 1),
        dt.date(2026, 12, 2),
    ]


def test_one_day_range() -> None:
    assert parse("2026-11-29..2026-11-29") == [dt.date(2026, 11, 29)]


def test_dates_and_ranges_merge_once_each_in_order() -> None:
    assert parse("2026-12-01", "2026-11-29..2026-11-30", "2026-11-30") == [
        dt.date(2026, 11, 29),
        dt.date(2026, 11, 30),
        dt.date(2026, 12, 1),
    ]


@pytest.mark.parametrize(
    ("argument", "expected"),
    [
        ("20261129", "a date must be written YYYY-MM-DD, got '20261129'"),
        ("2026-11-31", "'2026-11-31' is not a real date"),
        ("2026-12-02..2026-11-29", "range '2026-12-02..2026-11-29' ends before it starts"),
        ("2026-11-29..", "a date must be written YYYY-MM-DD, got ''"),
        ("yesterday", "a date must be written YYYY-MM-DD, got 'yesterday'"),
    ],
)
def test_bad_date_is_refused_with_its_text(argument: str, expected: str) -> None:
    with pytest.raises(argparse.ArgumentError, match=expected.replace(".", r"\.")):
        parse(argument)


def test_at_least_one_date_is_required(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        parse()
    assert raised.value.code == 2
    assert "the following arguments are required: DATE" in capsys.readouterr().err
