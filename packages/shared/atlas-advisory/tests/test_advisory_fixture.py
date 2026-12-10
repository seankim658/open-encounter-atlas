"""Read real advisory messages from 2026-11-29, as fixtures/README.md describes."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pytest

from atlas_advisory.events import AdvisoryEvent, group_events
from atlas_advisory.messages import parse_advisory_file

FIXTURE = Path(__file__).parent / "fixtures" / "acas-2026-11-29.json.gz"
DATE = dt.date(2026, 11, 29)


@pytest.fixture(scope="module")
def events() -> dict[str, list[AdvisoryEvent]]:
    messages = parse_advisory_file(FIXTURE.read_bytes(), FIXTURE.name)
    assert len(messages) == 122
    by_address: dict[str, list[AdvisoryEvent]] = {}
    for event in group_events(messages, DATE, 60):
        by_address.setdefault(event.address, []).append(event)
    return by_address


def test_charlotte_pair_forms_one_event_each_naming_the_other(
    events: dict[str, list[AdvisoryEvent]],
) -> None:
    [crj] = events["a71aa5"]
    [erj] = events["a8c6e8"]
    assert (crj.key, len(crj.messages), crj.threats) == (
        "2026-11-29:a71aa5:01:58:34.2",
        53,
        ("a8c6e8",),
    )
    assert (erj.key, len(erj.messages), erj.threats) == (
        "2026-11-29:a8c6e8:01:58:34.5",
        50,
        ("a71aa5",),
    )
    assert crj.messages[0].callsign == "JIA5599"
    assert crj.messages[0].aircraft_type == "CRJ9"
    assert crj.messages[0].altitude_ft == 6600
    assert erj.messages[-1].utc_time == "01:59:28.0"


def test_event_without_a_threat_address_lists_none(events: dict[str, list[AdvisoryEvent]]) -> None:
    [event] = events["a2c205"]
    assert len(event.messages) == 6
    assert event.threats == ()
    assert {message.threat_identity for message in event.messages} == {"10"}


def test_gaps_over_a_minute_split_one_aircraft_into_four_events(
    events: dict[str, list[AdvisoryEvent]],
) -> None:
    keys = [event.key.split(":", 2)[2] for event in events["738a48"]]
    assert keys == ["09:29:23.6", "09:31:34.7", "09:35:35.6", "09:37:03.3"]
    assert len(events["738a48"][-1].messages) == 2
    assert all(event.messages[0].lat is None for event in events["738a48"])


def test_change_of_threat_stays_in_one_event(events: dict[str, list[AdvisoryEvent]]) -> None:
    [event] = events["a8dd88"]
    assert len(event.messages) == 6
    assert event.threats == ("a81efc", "a26b80")


def test_clear_of_conflict_and_ground_events_are_still_grouped(
    events: dict[str, list[AdvisoryEvent]],
) -> None:
    [clear] = events["ab879f"]
    [ground] = events["74f74c"]
    assert [message.advisory for message in clear.messages] == ["Clear of Conflict"]
    assert all(message.on_ground for message in ground.messages)
