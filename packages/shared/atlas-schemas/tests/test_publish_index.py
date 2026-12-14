from __future__ import annotations

import datetime as dt
import json
import re

import pytest

from atlas_schemas.manifest import SourceStatus
from atlas_schemas.publish_index import (
    DateEntry,
    PublishedFile,
    PublishIndexError,
    date_entry_key,
    make_index,
    parse_date_entry,
    parse_index,
)
from atlas_schemas.published import FileKind, Layer

DATE = dt.date(2026, 11, 29)
NOW = dt.datetime(2026, 11, 30, 7, 0, tzinfo=dt.UTC)


def a_file(kind: FileKind = FileKind.EVENTS) -> PublishedFile:
    path = f"ra/{kind}/2026-11-29.parquet"
    return PublishedFile(
        kind=kind, path=path, rows=227, bytes=40_000, sha256="a" * 64, footer_bytes=6_000
    )


def ok_entry(date: dt.date = DATE) -> DateEntry:
    return DateEntry(
        date=date,
        layer=Layer.RA,
        source_status=SourceStatus.OK,
        source_repository="adsblol/globe_history_2026",
        source_release="v2026.11.29-planes-readsb-prod-0",
        config_sha256="c" * 64,
        pipeline_version="0.1.0+abc1234",
        files=(a_file(), a_file(FileKind.CLIPS)),
    )


def gap_entry(date: dt.date, status: SourceStatus) -> DateEntry:
    return DateEntry(date=date, layer=Layer.RA, source_status=status)


def test_an_entry_reads_back_as_it_was_written() -> None:
    entry = ok_entry()
    assert parse_date_entry(entry.to_json(), "entry") == entry


def test_an_index_carries_the_licence_attribution_and_notice() -> None:
    index = make_index([ok_entry()], NOW)
    assert index.licence == "ODbL 1.0"
    assert index.attribution == "adsb.lol contributors"
    assert "not endorsed by adsb.lol or the FAA" in index.notice
    assert "signals, not incidents" in index.notice


def test_an_index_lists_entries_in_date_order() -> None:
    later = ok_entry(DATE + dt.timedelta(days=1))
    index = make_index([later, gap_entry(DATE, SourceStatus.MISSING)], NOW)
    assert [entry.date for entry in index.entries] == [DATE, later.date]
    assert parse_index(index.to_json(), "index.json") == index


@pytest.mark.parametrize("status", [SourceStatus.MISSING, SourceStatus.FAILED])
def test_a_date_without_source_data_is_listed_with_no_files(status: SourceStatus) -> None:
    assert gap_entry(DATE, status).files == ()


def test_a_missing_date_with_files_is_refused() -> None:
    raw = ok_entry().to_json().replace(b'"source_status": "ok"', b'"source_status": "missing"')
    with pytest.raises(PublishIndexError, match="a missing date names no files"):
        parse_date_entry(raw, "entry")


def test_an_ok_date_without_files_is_refused() -> None:
    entry = ok_entry().model_dump(mode="json") | {"files": []}
    with pytest.raises(PublishIndexError, match="an ok date must name files"):
        parse_date_entry(_json(entry), "entry")


def test_an_ok_date_without_provenance_is_refused() -> None:
    entry = ok_entry().model_dump(mode="json") | {"config_sha256": None}
    with pytest.raises(PublishIndexError, match="an ok date must name config_sha256"):
        parse_date_entry(_json(entry), "entry")


def test_an_index_naming_a_date_twice_is_refused() -> None:
    index = make_index([ok_entry()], NOW).model_dump(mode="json")
    index["entries"] = index["entries"] * 2
    with pytest.raises(
        PublishIndexError, match=re.escape("in date then layer order, each pair once")
    ):
        parse_index(_json(index), "index.json")


def test_a_staged_entry_is_kept_privately_by_layer_and_date() -> None:
    assert date_entry_key(Layer.RA, DATE) == "publish/ra/2026-11-29.json"


def _json(value: object) -> bytes:
    return json.dumps(value).encode()
