"""Gather what the stage worked out for each kept event, and turn it into a file row.

Distances and rates are rounded to whole feet and feet per minute, and the
longest gap up to a whole second, so a rounded gap never reads as inside a
limit the real gap is over.
"""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Iterable
from dataclasses import dataclass

from atlas_advisory.events import AdvisoryEvent
from atlas_ra.approach import ClosestApproach
from atlas_ra.vertical_rates import VerticalRates
from atlas_schemas.provenance import Provenance

REPORTED = "reported"
INTERPOLATED = "interpolated"


@dataclass(frozen=True)
class EventResult:
    """One kept event with its encounter, closest approach and vertical rates.

    ENCOUNTER_KEY is None when the event pairs with none, and APPROACH when
    no closest approach is known.
    """

    event: AdvisoryEvent
    encounter_key: str | None
    approach: ClosestApproach | None
    rates: VerticalRates


def event_row(result: EventResult, provenance: Provenance) -> dict[str, object]:
    event = result.event
    first = event.messages[0]
    return {
        "date": provenance.date.isoformat(),
        "event_key": event.key,
        "encounter_key": result.encounter_key,
        "address": event.address,
        "callsign": first_given(message.callsign for message in event.messages),
        "aircraft_type": first_given(message.aircraft_type for message in event.messages),
        "start_utc": utc_text(event.start),
        "end_utc": utc_text(event.end),
        "advisories": list(dict.fromkeys(message.advisory for message in event.messages)),
        "threat_addresses": list(event.threats),
        "threat_method": REPORTED if event.threats else None,
        "lat": first.lat,
        "lon": first.lon,
        "altitude_ft": first.altitude_ft,
        **approach_columns(result.approach),
        "vertical_rate_start_fpm": result.rates.start_fpm,
        "vertical_rate_later_fpm": result.rates.later_fpm,
        **provenance.columns(),
    }


def approach_columns(approach: ClosestApproach | None) -> dict[str, object]:
    if approach is None:
        return {"cpa_method": None}
    return {
        "cpa_threat_address": approach.threat,
        "cpa_utc": utc_text(approach.time),
        "cpa_horizontal_nm": approach.horizontal_nm,
        "cpa_vertical_ft": round(approach.vertical_ft),
        "cpa_slant_ft": round(approach.slant_ft),
        "cpa_method": INTERPOLATED,
        "cpa_max_gap_s": math.ceil(approach.max_gap_s),
        "cpa_at_data_edge": approach.at_data_edge,
    }


def first_given(values: Iterable[str | None]) -> str | None:
    return next((value for value in values if value is not None), None)


def utc_text(time: float) -> str:
    return dt.datetime.fromtimestamp(time, dt.UTC).isoformat()
