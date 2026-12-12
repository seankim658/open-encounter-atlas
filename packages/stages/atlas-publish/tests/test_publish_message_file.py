from __future__ import annotations

from pathlib import Path

import pytest
from publish_kit import event_key, write_event_file, write_message_file

from atlas_parquet.writer import connect
from atlas_publish.message_file import MessageFileError, check_messages

CRJ = event_key("a71aa5")
ERJ = event_key("a8c6e8", 7114.5)


class Files:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.events = root / "events.parquet"
        self.messages = root / "messages.parquet"

    def write(self, events: list[str], messages: list[str]) -> None:
        write_event_file(self.events, events, self.root)
        write_message_file(self.messages, messages, self.root)

    def check(self) -> int:
        with connect(256, self.root / "spill") as connection:
            return check_messages(connection, self.events, self.messages)


@pytest.fixture
def files(tmp_path: Path) -> Files:
    return Files(tmp_path)


def test_matching_files_return_the_message_count(files: Files) -> None:
    files.write([CRJ, ERJ], [CRJ, CRJ, ERJ])
    assert files.check() == 3


def test_a_message_of_an_unknown_event_is_refused(files: Files) -> None:
    files.write([CRJ], [CRJ, ERJ])
    with pytest.raises(MessageFileError, match=f"message of event {ERJ} must belong"):
        files.check()


def test_an_event_without_messages_is_refused(files: Files) -> None:
    files.write([CRJ, ERJ], [CRJ])
    with pytest.raises(MessageFileError, match=f"event {ERJ} must have at least one message"):
        files.check()


def test_a_date_without_events_or_messages_passes(files: Files) -> None:
    files.write([], [])
    assert files.check() == 0
