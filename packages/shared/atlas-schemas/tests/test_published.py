from __future__ import annotations

import datetime as dt

from atlas_schemas.clips import CLIP_COLUMNS
from atlas_schemas.published import (
    INDEX_PATH,
    PUBLISHED_RA_CLIP_COLUMNS,
    FileKind,
    Layer,
    public_key,
    published_path,
    staging_key,
)

DATE = dt.date(2026, 11, 29)


def test_a_dates_files_have_one_path_per_layer_and_kind() -> None:
    assert published_path(Layer.RA, FileKind.EVENTS, DATE) == "ra/events/2026-11-29.parquet"
    assert published_path(Layer.RA, FileKind.CLIPS, DATE) == "ra/clips/2026-11-29.parquet"


def test_staging_and_public_keys_share_the_path() -> None:
    path = published_path(Layer.RA, FileKind.CLIPS, DATE)
    assert staging_key(path) == "staging/ra/clips/2026-11-29.parquet"
    assert public_key(path) == "public/ra/clips/2026-11-29.parquet"
    assert public_key(INDEX_PATH) == "public/index.json"


def test_published_clips_name_one_event_key_per_row() -> None:
    names = [name for name, _ in PUBLISHED_RA_CLIP_COLUMNS]
    assert "event_keys" not in names
    assert dict(PUBLISHED_RA_CLIP_COLUMNS)["event_key"] == "VARCHAR"


def test_published_clips_give_time_as_a_utc_timestamp() -> None:
    columns = dict(PUBLISHED_RA_CLIP_COLUMNS)
    assert "time" not in columns
    assert columns["time_utc"] == "TIMESTAMPTZ"


def test_published_clips_keep_every_other_clip_column_in_order() -> None:
    renamed = {"event_key", "time_utc"}
    published = [column for column in PUBLISHED_RA_CLIP_COLUMNS if column[0] not in renamed]
    private = [column for column in CLIP_COLUMNS if column[0] not in {"event_keys", "time"}]
    assert published == private
    names = [name for name, _ in PUBLISHED_RA_CLIP_COLUMNS]
    assert names[:4] == ["date", "address", "event_key", "time_utc"]
