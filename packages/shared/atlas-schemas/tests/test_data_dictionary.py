"""The data dictionary must describe every published column and index field the code writes."""

from __future__ import annotations

import re

import pytest
from pydantic import BaseModel

from atlas_schemas.dictionary import data_dictionary
from atlas_schemas.publish_index import (
    ATTRIBUTION,
    LICENCE,
    NOTICE,
    DateEntry,
    PublishedFile,
    PublishIndex,
)
from atlas_schemas.published import (
    CONFIG_FOLDER,
    DATA_DICTIONARY_PATH,
    INDEX_PATH,
    PUBLISHED_RA_AIRCRAFT_COLUMNS,
    PUBLISHED_RA_CLIP_COLUMNS,
    FileKind,
)
from atlas_schemas.ra_events import RA_EVENT_COLUMNS
from atlas_schemas.ra_messages import RA_MESSAGE_COLUMNS

READABLE_TYPES = {
    "BOOLEAN": "boolean",
    "DATE": "date",
    "DOUBLE": "double",
    "INTEGER": "int32",
    "TIMESTAMPTZ": "timestamp, UTC",
    "VARCHAR": "string",
    "VARCHAR[]": "list of string",
}
PROVENANCE = ("source_repository", "source_release", "config_sha256", "pipeline_version")
PUBLISHED_FILES = {
    FileKind.EVENTS: RA_EVENT_COLUMNS,
    FileKind.MESSAGES: RA_MESSAGE_COLUMNS,
    FileKind.CLIPS: PUBLISHED_RA_CLIP_COLUMNS,
    FileKind.AIRCRAFT: PUBLISHED_RA_AIRCRAFT_COLUMNS,
}
ROW = re.compile(r"^\|\s*`([a-z0-9_]+)`\s*\|\s*([^|]+?)\s*\|")


def section(heading_part: str) -> str:
    """Return the text of the one level-two section whose heading holds HEADING_PART."""
    text = data_dictionary().decode("utf-8")
    sections = re.split(r"^## ", text, flags=re.MULTILINE)
    found = [part for part in sections if heading_part in part.splitlines()[0]]
    assert len(found) == 1, f"the dictionary must have one section headed with {heading_part}"
    return found[0]


def tables(text: str) -> list[list[tuple[str, str]]]:
    """Return each table in TEXT as its rows' first two cells, the first unquoted."""
    found: list[list[tuple[str, str]]] = []
    current: list[tuple[str, str]] | None = None
    for line in text.splitlines():
        match = ROW.match(line)
        if match:
            if current is None:
                current = []
                found.append(current)
            current.append((match.group(1), match.group(2)))
        elif not line.startswith("|"):
            current = None
    return found


@pytest.mark.parametrize("kind", list(FileKind))
def test_each_published_file_lists_its_columns_and_types_in_order(kind: FileKind) -> None:
    *_, columns = tables(section(f"`ra/{kind}/{{date}}.parquet`"))
    expected = [(name, READABLE_TYPES[kind_]) for name, kind_ in PUBLISHED_FILES[kind]]
    assert columns == expected


def test_provenance_columns_are_described_with_their_types() -> None:
    [columns] = tables(section("Conventions"))
    assert [name for name, _ in columns] == list(PROVENANCE)
    assert {kind for _, kind in columns} == {"string"}


@pytest.mark.parametrize("model", [PublishIndex, DateEntry, PublishedFile])
def test_every_index_field_is_described_in_order(model: type[BaseModel]) -> None:
    fields = [[name for name, _ in table] for table in tables(section(f"`{INDEX_PATH}`"))]
    assert list(model.model_fields) in fields


def test_every_published_path_is_listed() -> None:
    paths = [name for name, _ in tables_of_paths(section("Files"))]
    expected = [INDEX_PATH, DATA_DICTIONARY_PATH, f"{CONFIG_FOLDER}{{sha256}}.toml"]
    expected += [f"ra/{kind}/{{date}}.parquet" for kind in FileKind]
    assert paths == expected


def tables_of_paths(text: str) -> list[tuple[str, str]]:
    return re.findall(r"^\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|", text, flags=re.MULTILINE)


def test_the_licence_attribution_and_notice_match_the_index() -> None:
    text = data_dictionary().decode("utf-8")
    assert NOTICE in text
    assert LICENCE in text
    assert ATTRIBUTION in text
