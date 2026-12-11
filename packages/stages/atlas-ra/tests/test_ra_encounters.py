from __future__ import annotations

from ra_event_kit import DATE, events_of, raw_message

from atlas_ra.encounters import pair_events

WINDOW = 120.0
CHARLOTTE_ENCOUNTER = "2026-11-29:a71aa5:a8c6e8:01:58:34.2"


def pairs(*messages: dict[str, object]) -> dict[str, str]:
    return pair_events(events_of(list(messages)), DATE, WINDOW)


def test_events_reporting_each_other_share_an_encounter() -> None:
    paired = pairs(
        raw_message("a71aa5", 7114.2, threat="a8c6e8"),
        raw_message("a8c6e8", 7114.5, threat="a71aa5"),
    )
    assert paired == {
        "2026-11-29:a71aa5:01:58:34.2": CHARLOTTE_ENCOUNTER,
        "2026-11-29:a8c6e8:01:58:34.5": CHARLOTTE_ENCOUNTER,
    }


def test_key_takes_the_earlier_event_time_and_sorted_addresses() -> None:
    paired = pairs(
        raw_message("a8c6e8", 7114.2, threat="a71aa5"),
        raw_message("a71aa5", 7114.5, threat="a8c6e8"),
    )
    assert set(paired.values()) == {CHARLOTTE_ENCOUNTER}


def test_one_event_reporting_the_other_is_enough() -> None:
    paired = pairs(raw_message("a71aa5", 10, threat="a8c6e8"), raw_message("a8c6e8", 20))
    assert len(paired) == 2


def test_events_reporting_neither_aircraft_are_not_paired() -> None:
    paired = pairs(raw_message("a71aa5", 10, threat="c0ffee"), raw_message("a8c6e8", 20))
    assert paired == {}


def test_events_up_to_the_window_apart_pair() -> None:
    paired = pairs(raw_message("a71aa5", 10, threat="a8c6e8"), raw_message("a8c6e8", 130))
    assert len(paired) == 2


def test_events_further_apart_than_the_window_do_not_pair() -> None:
    paired = pairs(raw_message("a71aa5", 10, threat="a8c6e8"), raw_message("a8c6e8", 131))
    assert paired == {}


def test_gap_is_measured_from_the_end_of_the_earlier_event() -> None:
    paired = pairs(
        raw_message("a71aa5", 10, threat="a8c6e8"),
        raw_message("a71aa5", 50, threat="a8c6e8"),
        raw_message("a8c6e8", 170),
    )
    assert len(paired) == 2


def test_an_event_joins_one_encounter_preferring_the_one_reporting_it_back() -> None:
    paired = pairs(
        raw_message("a8dd88", 10, threat="a26b80"),
        raw_message("a8dd88", 11, threat="a81efc"),
        raw_message("a26b80", 10.5),
        raw_message("a81efc", 40, threat="a8dd88"),
    )
    assert set(paired) == {"2026-11-29:a8dd88:00:00:10.0", "2026-11-29:a81efc:00:00:40.0"}
    assert set(paired.values()) == {"2026-11-29:a81efc:a8dd88:00:00:10.0"}


def test_an_event_joins_the_encounter_closest_in_time() -> None:
    paired = pairs(
        raw_message("a8c6e8", 100),
        raw_message("a71aa5", 10, threat="a8c6e8"),
        raw_message("a71aa5", 160, threat="a8c6e8"),
    )
    assert set(paired) == {"2026-11-29:a8c6e8:00:01:40.0", "2026-11-29:a71aa5:00:02:40.0"}


def test_pairing_does_not_depend_on_event_order() -> None:
    messages = [
        raw_message("a8dd88", 10, threat="a26b80"),
        raw_message("a26b80", 20, threat="a8dd88"),
        raw_message("a81efc", 15, threat="a8dd88"),
    ]
    events = events_of(messages)
    assert pair_events(events, DATE, WINDOW) == pair_events(events[::-1], DATE, WINDOW)


def test_equally_close_pairs_take_the_earliest() -> None:
    paired = pairs(
        raw_message("a8c6e8", 100),
        raw_message("a71aa5", 10, threat="a8c6e8"),
        raw_message("a71aa5", 190, threat="a8c6e8"),
    )
    assert set(paired) == {"2026-11-29:a8c6e8:00:01:40.0", "2026-11-29:a71aa5:00:00:10.0"}
