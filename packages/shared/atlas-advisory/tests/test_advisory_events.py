from __future__ import annotations

import datetime as dt

from atlas_advisory.events import group_events
from atlas_advisory.messages import AdvisoryMessage

DATE = dt.date(2026, 11, 29)
MIDNIGHT = 1795910400.0


def message(address: str, seconds: float, threat: str | None = None) -> AdvisoryMessage:
    """Build a message SECONDS after midnight, its UTC text matching its time."""
    clock = dt.datetime.fromtimestamp(MIDNIGHT + seconds, dt.UTC)
    utc = clock.strftime("%Y-%m-%d %H:%M:%S.") + str(clock.microsecond // 100_000)
    return AdvisoryMessage(
        address=address,
        time=MIDNIGHT + seconds,
        utc=utc,
        advisory="Climb",
        complement="",
        threat_identity="01" if threat else "10",
        threat=threat,
        callsign=None,
        aircraft_type=None,
        source_type="adsb_icao",
        lat=None,
        lon=None,
        altitude_ft=None,
        on_ground=False,
        baro_rate=None,
    )


def sizes(messages: list[AdvisoryMessage]) -> list[int]:
    return [len(event.messages) for event in group_events(messages, DATE, 60)]


def test_gap_of_exactly_the_limit_stays_in_the_event() -> None:
    assert sizes([message("a71aa5", 100), message("a71aa5", 160)]) == [2]


def test_gap_over_the_limit_starts_a_new_event() -> None:
    assert sizes([message("a71aa5", 100), message("a71aa5", 160.1)]) == [1, 1]


def test_messages_out_of_order_are_grouped_by_time() -> None:
    events = group_events(
        [message("a71aa5", 130), message("a71aa5", 100), message("a71aa5", 300)], DATE, 60
    )
    assert [[m.time - MIDNIGHT for m in event.messages] for event in events] == [[100, 130], [300]]


def test_aircraft_are_grouped_apart() -> None:
    events = group_events([message("a71aa5", 100), message("a8c6e8", 101)], DATE, 60)
    assert [event.address for event in events] == ["a71aa5", "a8c6e8"]


def test_events_are_ordered_by_start_then_address() -> None:
    messages = [message("bbbbbb", 500), message("cccccc", 100), message("aaaaaa", 100)]
    assert [e.address for e in group_events(messages, DATE, 60)] == ["aaaaaa", "cccccc", "bbbbbb"]


def test_change_of_threat_stays_in_one_event_listing_each_threat_once() -> None:
    messages = [
        message("a8dd88", 100, "a81efc"),
        message("a8dd88", 110),
        message("a8dd88", 120, "a26b80"),
        message("a8dd88", 130, "a81efc"),
    ]
    [event] = group_events(messages, DATE, 60)
    assert event.threats == ("a81efc", "a26b80")


def test_key_is_date_address_and_first_utc_time() -> None:
    [event] = group_events([message("a71aa5", 7114.2), message("a71aa5", 7120)], DATE, 60)
    assert event.key == "2026-11-29:a71aa5:01:58:34.2"
    assert (event.start, event.end) == (MIDNIGHT + 7114.2, MIDNIGHT + 7120)


def test_no_messages_make_no_events() -> None:
    assert group_events([], DATE, 60) == []
