from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path

import pytest
from publish_kit import (
    DATE,
    PUBLISH_CONFIG_SHA256,
    RA_CONFIG_SHA256,
    event_key,
    point,
    save_advisory_outputs,
    save_gap_manifest,
)

from atlas_publish.builder import DateBuilder, PublishContext
from atlas_publish.release import (
    Finisher,
    ReleaseError,
    ReleaseSettingsError,
    released_layers,
    serving_headers,
)
from atlas_schemas.dictionary import data_dictionary
from atlas_schemas.manifest import SourceStatus
from atlas_schemas.publish_index import parse_date_entry, parse_index
from atlas_schemas.published import Layer
from atlas_storage.local import LocalStore
from atlas_storage.routing import SplitStore
from atlas_storage.store import ServingHeaders

CRJ = event_key("a71aa5")
NOW = dt.datetime(2026, 11, 30, 7, 0, tzinfo=dt.UTC)
CONTEXT = PublishContext(
    clip_row_group_rows=4096,
    config_sha256=PUBLISH_CONFIG_SHA256,
    pipeline_version="0.1.0+abc1234",
    memory_limit_mb=256,
)
MISSING_DATE = DATE - dt.timedelta(days=1)
FAILED_DATE = DATE - dt.timedelta(days=2)


class HeaderRecorder(LocalStore):
    """A local store that remembers the headers each put was given."""

    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.headers: dict[str, ServingHeaders | None] = {}

    def put(self, key: str, data: bytes, headers: ServingHeaders | None = None) -> None:
        self.headers[key] = headers
        super().put(key, data, headers)


class Stores:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.private = LocalStore(root / "private")
        self.public = HeaderRecorder(root / "public")
        self.store = SplitStore(self.private, self.public)

    def stage(self) -> None:
        save_advisory_outputs(
            self.store, [CRJ], [point("a71aa5", [CRJ], 7114.0)], self.root / "kit"
        )
        scratch = self.root / "scratch"
        scratch.mkdir(exist_ok=True)
        DateBuilder(self.store, CONTEXT).build(DATE, scratch, NOW)

    def finish(self, released: frozenset[Layer] = frozenset()) -> str:
        return Finisher(self.store, released).finish(NOW).describe()

    def public_keys(self) -> list[str]:
        return self.public.list_keys("")


@pytest.fixture
def stores(tmp_path: Path) -> Stores:
    return Stores(tmp_path)


def test_a_staged_date_records_each_files_rows_size_and_digest(stores: Stores) -> None:
    stores.stage()
    entry = parse_date_entry(stores.private.get("publish/ra/2026-11-29.json"), "entry")
    assert entry.source_release == "v2026.11.29-planes-readsb-prod-0"
    assert entry.config_sha256 == PUBLISH_CONFIG_SHA256
    for published in entry.files:
        data = stores.private.get(f"staging/{published.path}")
        assert published.bytes == len(data)
        assert published.sha256 == hashlib.sha256(data).hexdigest()
        assert published.footer_bytes == int.from_bytes(data[-8:-4], "little") + 8
    assert [(file.path, file.rows) for file in entry.files] == [
        ("ra/events/2026-11-29.parquet", 1),
        ("ra/messages/2026-11-29.parquet", 1),
        ("ra/clips/2026-11-29.parquet", 1),
        ("ra/aircraft/2026-11-29.parquet", 1),
    ]


def test_staging_index_lists_staged_dates_and_dates_without_source_data(stores: Stores) -> None:
    stores.stage()
    save_gap_manifest(stores.store, MISSING_DATE, SourceStatus.MISSING)
    save_gap_manifest(stores.store, FAILED_DATE, SourceStatus.FAILED)
    stores.finish()
    index = parse_index(stores.private.get("staging/index.json"), "index")
    listed = [(entry.date, entry.source_status, len(entry.files)) for entry in index.entries]
    assert listed == [
        (FAILED_DATE, SourceStatus.FAILED, 0),
        (MISSING_DATE, SourceStatus.MISSING, 0),
        (DATE, SourceStatus.OK, 4),
    ]


def test_every_run_stages_the_data_dictionary_the_code_ships(stores: Stores) -> None:
    stores.finish()
    assert stores.private.get("staging/data-dictionary.md") == data_dictionary()
    index = parse_index(stores.private.get("staging/index.json"), "index")
    assert index.data_dictionary == "data-dictionary.md"


def test_an_ok_date_not_yet_staged_is_left_out_of_the_index(stores: Stores) -> None:
    save_advisory_outputs(
        stores.store, [CRJ], [point("a71aa5", [CRJ], 7114.0)], stores.root / "kit"
    )
    stores.finish()
    assert parse_index(stores.private.get("staging/index.json"), "index").entries == ()


def test_nothing_reaches_the_public_store_until_a_layer_is_released(stores: Stores) -> None:
    stores.stage()
    summary = stores.finish()
    assert stores.public_keys() == []
    assert summary.endswith("no layer released so the public store is untouched")


def test_a_released_layer_is_copied_with_its_index(stores: Stores) -> None:
    stores.stage()
    save_gap_manifest(stores.store, MISSING_DATE, SourceStatus.MISSING)
    summary = stores.finish(frozenset({Layer.RA}))
    assert sorted(stores.public_keys()) == [
        f"config/{PUBLISH_CONFIG_SHA256}.toml",
        f"config/{RA_CONFIG_SHA256}.toml",
        "data-dictionary.md",
        "index.json",
        "ra/aircraft/2026-11-29.parquet",
        "ra/clips/2026-11-29.parquet",
        "ra/events/2026-11-29.parquet",
        "ra/messages/2026-11-29.parquet",
    ]
    assert stores.public.get("ra/clips/2026-11-29.parquet") == stores.private.get(
        "staging/ra/clips/2026-11-29.parquet"
    )
    index = parse_index(stores.public.get("index.json"), "index")
    assert [entry.date for entry in index.entries] == [MISSING_DATE, DATE]
    assert summary.endswith("released ra, 1 dates copied to the public store")


def test_an_unchanged_released_date_is_not_copied_again(stores: Stores) -> None:
    stores.stage()
    stores.finish(frozenset({Layer.RA}))
    assert stores.finish(frozenset({Layer.RA})).endswith("0 dates copied to the public store")


def test_a_restaged_date_is_copied_again(stores: Stores) -> None:
    stores.stage()
    stores.finish(frozenset({Layer.RA}))
    stores.stage()
    stores.private.put("publish/ra/2026-11-29.json", _with_new_pipeline(stores))
    assert stores.finish(frozenset({Layer.RA})).endswith("1 dates copied to the public store")


def test_a_staged_file_that_differs_from_its_entry_is_not_released(stores: Stores) -> None:
    stores.stage()
    stores.private.put("staging/ra/clips/2026-11-29.parquet", b"half written")
    with pytest.raises(
        ReleaseError, match=re.escape("staged ra/clips/2026-11-29.parquet must match")
    ):
        stores.finish(frozenset({Layer.RA}))
    assert not stores.public.exists("index.json")


@pytest.mark.parametrize(
    ("setting", "layers"),
    [("", frozenset()), ("ra", frozenset({Layer.RA})), (" ra , ", frozenset({Layer.RA}))],
)
def test_released_layers_are_read_from_a_comma_separated_setting(
    setting: str, layers: frozenset[Layer]
) -> None:
    assert released_layers(setting) == layers


def test_an_unknown_layer_is_refused() -> None:
    expected = "ATLAS_PUBLISH_RELEASED_LAYERS must name layers from ra, got 'approaches'"
    with pytest.raises(ReleaseSettingsError, match=re.escape(expected)):
        released_layers("ra,approaches")


def _with_new_pipeline(stores: Stores) -> bytes:
    entry = parse_date_entry(stores.private.get("publish/ra/2026-11-29.json"), "entry")
    return entry.model_copy(update={"pipeline_version": "0.1.0+def5678"}).to_json()


def test_a_config_already_public_is_not_copied_again(stores: Stores) -> None:
    stores.stage()
    stores.public.put(f"config/{RA_CONFIG_SHA256}.toml", b"already here")
    stores.finish(frozenset({Layer.RA}))
    assert stores.public.get(f"config/{RA_CONFIG_SHA256}.toml") == b"already here"


def test_a_staged_config_that_differs_from_its_name_is_not_released(stores: Stores) -> None:
    stores.stage()
    stores.private.put(f"staging/config/{RA_CONFIG_SHA256}.toml", b"changed")
    with pytest.raises(ReleaseError, match=f"must hold bytes with SHA-256 {RA_CONFIG_SHA256}"):
        stores.finish(frozenset({Layer.RA}))
    public = stores.public_keys()
    assert f"config/{RA_CONFIG_SHA256}.toml" not in public
    assert "index.json" not in public


def test_every_public_file_is_served_with_its_type_and_cache_lifetime(stores: Stores) -> None:
    stores.stage()
    stores.finish(frozenset({Layer.RA}))
    served = {
        key: (headers.content_type, headers.cache_control) if headers else None
        for key, headers in stores.public.headers.items()
    }
    changing = "public, max-age=300"
    assert served == {
        f"config/{PUBLISH_CONFIG_SHA256}.toml": (
            "text/plain; charset=utf-8",
            "public, max-age=31536000, immutable",
        ),
        f"config/{RA_CONFIG_SHA256}.toml": (
            "text/plain; charset=utf-8",
            "public, max-age=31536000, immutable",
        ),
        "ra/events/2026-11-29.parquet": ("application/vnd.apache.parquet", changing),
        "ra/messages/2026-11-29.parquet": ("application/vnd.apache.parquet", changing),
        "ra/clips/2026-11-29.parquet": ("application/vnd.apache.parquet", changing),
        "ra/aircraft/2026-11-29.parquet": ("application/vnd.apache.parquet", changing),
        "data-dictionary.md": ("text/markdown; charset=utf-8", changing),
        "index.json": ("application/json; charset=utf-8", changing),
    }


def test_a_public_file_of_no_known_kind_is_refused() -> None:
    with pytest.raises(ReleaseError, match=re.escape("public file notes.txt must end in one of")):
        serving_headers("notes.txt")
