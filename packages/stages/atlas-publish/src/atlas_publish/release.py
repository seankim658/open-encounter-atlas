"""Write the staging index and data dictionary, and copy released layers to the public store.

The staging index lists every staged date, and every date whose source is
missing or failed, so a maintainer can review it before any release. The
data dictionary is staged beside it on every run, from the copy that ships
with the code, and copied with any released layer. A
released layer's dates are copied to the public store whenever their
staged entry differs from the one the public index lists, with every
staged detection config the public store lacks. The public index is
written last, so it never names a file that is not there yet. Until a
layer is released, nothing is written to the public store.

Each public file is served with its content type and a cache lifetime.
The index, the dictionary and the daily files can change on any run, so
readers keep them for minutes and then check their ETag again. A config never changes
under its SHA-256, so readers keep it for good.
"""

from __future__ import annotations

import datetime as dt
import hashlib
from collections.abc import Iterable
from dataclasses import dataclass

from atlas_records.manifests import load_manifest
from atlas_schemas.dictionary import data_dictionary
from atlas_schemas.manifest import SourceStatus
from atlas_schemas.publish_index import (
    DateEntry,
    PublishedFile,
    PublishIndex,
    make_index,
    parse_date_entry,
    parse_index,
)
from atlas_schemas.published import (
    CONFIG_FOLDER,
    DATA_DICTIONARY_PATH,
    INDEX_PATH,
    Layer,
    public_key,
    staging_key,
)
from atlas_storage.store import ObjectNotFoundError, ObjectStore, ServingHeaders

ENTRY_FOLDER = "publish/"
SOURCE_FOLDER = "sources/"
CHANGING = "public, max-age=300"
IMMUTABLE = "public, max-age=31536000, immutable"
SERVING_HEADERS = {
    ".json": ServingHeaders("application/json; charset=utf-8", CHANGING),
    ".md": ServingHeaders("text/markdown; charset=utf-8", CHANGING),
    ".parquet": ServingHeaders("application/vnd.apache.parquet", CHANGING),
    ".toml": ServingHeaders("text/plain; charset=utf-8", IMMUTABLE),
}
"""The headers each kind of public file is served with, by file name suffix."""


class ReleaseSettingsError(Exception):
    """The layers to release are named wrongly."""


class ReleaseError(Exception):
    """A staged file does not match the entry that names it, so it is not released."""


@dataclass(frozen=True)
class FinishSummary:
    staged: int
    gaps: int
    released: tuple[Layer, ...]
    copied: int

    def describe(self) -> str:
        index = f"publish index: {self.staged} dates staged, {self.gaps} without source data"
        if not self.released:
            return f"{index}, no layer released so the public store is untouched"
        layers = ", ".join(self.released)
        return f"{index}, released {layers}, {self.copied} dates copied to the public store"


def released_layers(setting: str) -> frozenset[Layer]:
    """Return the layers SETTING names, separated by commas, refusing any unknown name."""
    layers = set()
    for name in setting.split(","):
        if not name.strip():
            continue
        try:
            layers.add(Layer(name.strip()))
        except ValueError:
            known = ", ".join(layer.value for layer in Layer)
            raise ReleaseSettingsError(
                f"ATLAS_PUBLISH_RELEASED_LAYERS must name layers from {known}, got {name.strip()!r}"
            ) from None
    return frozenset(layers)


class Finisher:
    """Rebuild the staging index and release the released layers, after a run's dates."""

    def __init__(self, store: ObjectStore, released: frozenset[Layer]) -> None:
        self._store = store
        self._released = released

    def finish(self, now: dt.datetime) -> FinishSummary:
        staged = self._staged_entries()
        gaps = self._gap_entries({(entry.date, entry.layer) for entry in staged})
        entries = staged + gaps
        self._store.put(staging_key(DATA_DICTIONARY_PATH), data_dictionary())
        self._store.put(staging_key(INDEX_PATH), make_index(entries, now).to_json())
        copied = 0
        if self._released:
            copied = self._release(staged, [e for e in entries if e.layer in self._released], now)
        return FinishSummary(len(staged), len(gaps), tuple(sorted(self._released)), copied)

    def _staged_entries(self) -> list[DateEntry]:
        keys = self._store.list_keys(ENTRY_FOLDER)
        return [parse_date_entry(self._store.get(key), key) for key in keys]

    def _gap_entries(self, staged: set[tuple[dt.date, Layer]]) -> list[DateEntry]:
        gaps = []
        for date in stored_manifest_dates(self._store.list_keys(SOURCE_FOLDER)):
            manifest = load_manifest(self._store, date)
            if manifest is None or manifest.status is SourceStatus.OK:
                continue
            for layer in Layer:
                if (date, layer) not in staged:
                    gaps.append(DateEntry(date=date, layer=layer, source_status=manifest.status))
        return gaps

    def _release(
        self, staged: list[DateEntry], public_entries: list[DateEntry], now: dt.datetime
    ) -> int:
        changed = self._changed(staged)
        self._copy_configs()
        dictionary = self._store.get(staging_key(DATA_DICTIONARY_PATH))
        headers = serving_headers(DATA_DICTIONARY_PATH)
        self._store.put(public_key(DATA_DICTIONARY_PATH), dictionary, headers)
        for entry in changed:
            for published in entry.files:
                self._copy(published)
        index = make_index(public_entries, now).to_json()
        self._store.put(public_key(INDEX_PATH), index, serving_headers(INDEX_PATH))
        return len(changed)

    def _changed(self, staged: list[DateEntry]) -> list[DateEntry]:
        """Return the released layers' staged entries the public index does not list as they are."""
        listed = {(entry.date, entry.layer): entry for entry in self._public_index().entries}
        return [
            entry
            for entry in staged
            if entry.layer in self._released and listed.get((entry.date, entry.layer)) != entry
        ]

    def _copy(self, published: PublishedFile) -> None:
        data = self._store.get(staging_key(published.path))
        actual = hashlib.sha256(data).hexdigest()
        if actual != published.sha256:
            raise ReleaseError(
                f"staged {published.path} must match the SHA-256 its entry names, "
                f"{published.sha256}, got {actual}"
            )
        self._store.put(public_key(published.path), data, serving_headers(published.path))

    def _copy_configs(self) -> None:
        """Copy each staged config the public store lacks, checking it against its name."""
        public = set(self._store.list_keys(public_key(CONFIG_FOLDER)))
        for key in self._store.list_keys(staging_key(CONFIG_FOLDER)):
            path = key.removeprefix(staging_key(""))
            if public_key(path) in public:
                continue
            data = self._store.get(key)
            named = path.removeprefix(CONFIG_FOLDER).removesuffix(".toml")
            actual = hashlib.sha256(data).hexdigest()
            if actual != named:
                raise ReleaseError(
                    f"staged {path} must hold bytes with SHA-256 {named}, got {actual}"
                )
            self._store.put(public_key(path), data, serving_headers(path))

    def _public_index(self) -> PublishIndex:
        key = public_key(INDEX_PATH)
        try:
            return parse_index(self._store.get(key), key)
        except ObjectNotFoundError:
            return PublishIndex(generated_at=dt.datetime.min.replace(tzinfo=dt.UTC), entries=())


def serving_headers(path: str) -> ServingHeaders:
    """Return the headers the public file at PATH is served with, chosen by its suffix."""
    for suffix, headers in SERVING_HEADERS.items():
        if path.endswith(suffix):
            return headers
    known = ", ".join(SERVING_HEADERS)
    raise ReleaseError(f"public file {path} must end in one of {known} to be served")


def stored_manifest_dates(keys: Iterable[str]) -> list[dt.date]:
    """Return the dates of the manifest KEYS, skipping any key that names no date."""
    dates = []
    for key in keys:
        name = key.removeprefix(SOURCE_FOLDER).removesuffix(".json")
        try:
            dates.append(dt.date.fromisoformat(name))
        except ValueError:
            continue
    return dates
