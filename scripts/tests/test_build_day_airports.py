from __future__ import annotations

import json
from pathlib import Path

import pytest
from build_day_airports import (
    Airport,
    AirportsError,
    Hub,
    document,
    inside,
    large_hubs,
    positions,
    region_rings,
)

REGION_FILE = Path(__file__).parents[2] / "config" / "region" / "us48-12nm.geojson"
HEADER = ("Rank", "RO", "ST", "Locid", "City", "Airport Name", "S/L", "Hub")


def apt_row(code: str, lon: float, lat: float, site_type: str = "A") -> dict[str, str]:
    return {
        "ARPT_ID": code,
        "SITE_TYPE_CODE": site_type,
        "LONG_DECIMAL": str(lon),
        "LAT_DECIMAL": str(lat),
    }


def test_large_hubs_keeps_only_large_hubs_in_the_sheets_order() -> None:
    rows = [
        ("CY 2025 enplanements",),
        HEADER,
        (1, "SO", "GA", "ATL", "Atlanta", "Hartsfield/Jackson Atlanta International", "P", "L"),
        (31, "GL", "IL", "MDW", "Chicago", "Chicago Midway International", "P", "M"),
        (30, "WP", "HI", "HNL", "Honolulu", "Daniel K Inouye International", "P", "L"),
        (None,),
    ]

    assert large_hubs(rows) == [
        Hub("ATL", "Hartsfield/Jackson Atlanta International"),
        Hub("HNL", "Daniel K Inouye International"),
    ]


def test_large_hubs_without_a_header_names_the_columns_it_needs() -> None:
    with pytest.raises(AirportsError, match="Locid and Hub"):
        large_hubs([("Rank", "Airport")])


def test_large_hubs_without_any_large_hub_raises() -> None:
    with pytest.raises(AirportsError, match="Hub L"):
        large_hubs([HEADER, (1, "SO", "GA", "ATL", "Atlanta", "Atlanta", "P", "M")])


def test_positions_places_each_hub_at_its_airport_not_a_heliport_with_its_code() -> None:
    rows = [apt_row("ATL", -84.0, 33.0, site_type="H"), apt_row("ATL", -84.43, 33.64)]

    assert positions(rows, [Hub("ATL", "Atlanta")]) == [Airport("ATL", "Atlanta", -84.43, 33.64)]


def test_positions_names_the_hubs_it_cannot_find() -> None:
    with pytest.raises(AirportsError, match=r"\['DEN'\]"):
        positions([apt_row("ATL", -84.43, 33.64)], [Hub("ATL", "Atlanta"), Hub("DEN", "Denver")])


def test_inside_counts_a_hole_as_outside() -> None:
    outer = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (0.0, 0.0)]
    hole = [(4.0, 4.0), (6.0, 4.0), (6.0, 6.0), (4.0, 6.0), (4.0, 4.0)]

    assert inside([outer, hole], (2.0, 2.0))
    assert not inside([outer, hole], (5.0, 5.0))
    assert not inside([outer, hole], (12.0, 5.0))


def test_the_region_holds_atlanta_but_not_honolulu() -> None:
    rings = region_rings(json.loads(REGION_FILE.read_text()))

    assert inside(rings, (-84.428, 33.637))
    assert not inside(rings, (-157.920, 21.318))


def test_document_rounds_positions_to_about_a_hundred_metres() -> None:
    airports = [Airport("ATL", "Atlanta", -84.427864, 33.63669961)]

    assert document(airports) == {
        "airports": [{"code": "ATL", "name": "Atlanta", "lon": -84.428, "lat": 33.637}]
    }
