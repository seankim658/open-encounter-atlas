from __future__ import annotations

from ra_event_kit import events_of, raw_message

from atlas_ra.selection import Exclusion, exclusion, select_events


def everywhere(lat: float, lon: float) -> bool:
    return True


def nowhere(lat: float, lon: float) -> bool:
    return False


def test_airborne_event_with_a_position_in_the_region_is_kept() -> None:
    (event,) = events_of([raw_message("a71aa5", 10), raw_message("a71aa5", 11)])
    assert exclusion(event, everywhere) is None


def test_event_of_only_clear_of_conflict_is_left_out() -> None:
    (event,) = events_of([raw_message("ab879f", 10, advisory="Clear of Conflict")])
    assert exclusion(event, everywhere) is Exclusion.CLEAR_OF_CONFLICT_ONLY


def test_event_ending_in_clear_of_conflict_is_kept() -> None:
    messages = [raw_message("a71aa5", 10), raw_message("a71aa5", 20, advisory="Clear of Conflict")]
    (event,) = events_of(messages)
    assert exclusion(event, everywhere) is None


def test_event_with_every_message_on_the_ground_is_left_out() -> None:
    messages = [
        raw_message("a8dd88", 10, altitude="ground"),
        raw_message("a8dd88", 20, altitude="ground"),
    ]
    (event,) = events_of(messages)
    assert exclusion(event, everywhere) is Exclusion.ON_GROUND


def test_event_with_one_airborne_message_is_kept() -> None:
    messages = [raw_message("a8dd88", 10, altitude="ground"), raw_message("a8dd88", 20)]
    (event,) = events_of(messages)
    assert exclusion(event, everywhere) is None


def test_event_whose_first_message_has_no_position_is_left_out() -> None:
    messages = [raw_message("738a48", 10, position=None), raw_message("738a48", 20)]
    (event,) = events_of(messages)
    assert exclusion(event, everywhere) is Exclusion.NO_POSITION


def test_event_outside_the_region_is_left_out() -> None:
    (event,) = events_of([raw_message("a71aa5", 10)])
    assert exclusion(event, nowhere) is Exclusion.OUTSIDE_REGION


def test_region_is_asked_about_the_first_message_position() -> None:
    asked: list[tuple[float, float]] = []

    def recording(lat: float, lon: float) -> bool:
        asked.append((lat, lon))
        return True

    messages = [raw_message("a71aa5", 10, position=(35.0, -80.0)), raw_message("a71aa5", 11)]
    (event,) = events_of(messages)
    exclusion(event, recording)
    assert asked == [(35.0, -80.0)]


def test_only_the_first_reason_that_applies_is_counted() -> None:
    messages = [
        raw_message("74f74c", 10, advisory="Clear of Conflict", altitude="ground", position=None)
    ]
    (event,) = events_of(messages)
    assert exclusion(event, nowhere) is Exclusion.CLEAR_OF_CONFLICT_ONLY


def test_selection_keeps_order_and_counts_each_reason() -> None:
    events = events_of(
        [
            raw_message("a71aa5", 10),
            raw_message("ab879f", 20, advisory="Clear of Conflict"),
            raw_message("a8c6e8", 30),
            raw_message("738a48", 40, position=None),
            raw_message("738a48", 200, position=None),
        ]
    )
    selection = select_events(events, everywhere)
    assert [event.address for event in selection.kept] == ["a71aa5", "a8c6e8"]
    assert selection.left_out == {
        Exclusion.CLEAR_OF_CONFLICT_ONLY: 1,
        Exclusion.NO_POSITION: 2,
    }
