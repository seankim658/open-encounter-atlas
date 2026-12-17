# /// script
# requires-python = ">=3.12"
# dependencies = ["openpyxl==3.1.5"]
# ///
"""Build the airports the site's date page marks on its map of the day.

The airports are the FAA's large hubs inside the region, read from the
FAA's passenger boardings spreadsheet for one calendar year, which marks
each airport's hub size. Their positions come from the FAA's airport data
(NASR), as the APT_BASE.csv file of one 28-day cycle. Both are public
reference data. The airports are listed busiest first.

Run it with uv, which installs its dependencies apart from the project's:
uv run scripts/build_day_airports.py BOARDINGS.xlsx APT_BASE.csv \\
    config/region/us48-12nm.geojson site/src/lib/day/airports.json
"""

from __future__ import annotations

import argparse
import csv
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

LARGE_HUB = "L"
AIRPORT_SITE = "A"
DECIMALS = 3
"""About a hundred metres, far under a pixel on the map."""

type Point = tuple[float, float]
type Ring = list[Point]


class AirportsError(ValueError):
    """An input file does not hold what the airports are built from."""


@dataclass(frozen=True)
class Hub:
    code: str
    name: str


@dataclass(frozen=True)
class Airport:
    code: str
    name: str
    lon: float
    lat: float


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("boardings", type=Path, help="the FAA's passenger boardings, as .xlsx")
    parser.add_argument("airports", type=Path, help="the FAA's APT_BASE.csv")
    parser.add_argument("region", type=Path, help="the region boundary, as GeoJSON")
    parser.add_argument("output", type=Path, help="where to write the airports, as JSON")
    args = parser.parse_args()
    hubs = large_hubs(read_sheet(args.boardings))
    with args.airports.open(encoding="utf-8", newline="") as file:
        found = positions(csv.DictReader(file), hubs)
    rings = region_rings(json.loads(args.region.read_text()))
    airports = [airport for airport in found if inside(rings, (airport.lon, airport.lat))]
    args.output.write_text(json.dumps(document(airports), separators=(",", ":")) + "\n")
    print(f"wrote {len(airports)} of {len(hubs)} large hubs, those in the region, to {args.output}")


def read_sheet(path: Path) -> list[Sequence[object]]:
    """Return the rows of the first sheet of the workbook at PATH."""
    # Imported here, as uv installs it only when the script runs, so the tests need not.
    import openpyxl

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    return [tuple(row) for row in workbook.worksheets[0].iter_rows(values_only=True)]


def large_hubs(rows: Iterable[Sequence[object]]) -> list[Hub]:
    """Return the large hubs ROWS list, in their order, after the header naming Locid and Hub."""
    columns: dict[str, int] | None = None
    hubs: list[Hub] = []
    for row in rows:
        cells = ["" if cell is None else str(cell).strip() for cell in row]
        if columns is None:
            if "Locid" in cells and "Hub" in cells:
                columns = {name: cells.index(name) for name in ("Locid", "Hub", "Airport Name")}
            continue
        if len(cells) > columns["Hub"] and cells[columns["Hub"]] == LARGE_HUB:
            hubs.append(Hub(cells[columns["Locid"]], cells[columns["Airport Name"]]))
    if columns is None:
        raise AirportsError("the boardings sheet must have a header row naming Locid and Hub")
    if not hubs:
        raise AirportsError(f"the boardings sheet must mark some airport with Hub {LARGE_HUB}")
    return hubs


def positions(rows: Iterable[Mapping[str, str]], hubs: Sequence[Hub]) -> list[Airport]:
    """Return each of HUBS placed where APT_BASE ROWS put the airport with its code."""
    wanted = {hub.code for hub in hubs}
    placed: dict[str, Point] = {}
    for row in rows:
        code = row["ARPT_ID"]
        if code in wanted and row["SITE_TYPE_CODE"] == AIRPORT_SITE:
            placed[code] = (float(row["LONG_DECIMAL"]), float(row["LAT_DECIMAL"]))
    missing = sorted(wanted - placed.keys())
    if missing:
        raise AirportsError(f"APT_BASE.csv must list every large hub, but lacks {missing}")
    return [Airport(hub.code, hub.name, *placed[hub.code]) for hub in hubs]


def region_rings(feature: object) -> list[Ring]:
    """Return every ring of the region FEATURE's polygons, outer rings and holes alike."""
    geometry = feature.get("geometry") if isinstance(feature, dict) else None
    if not isinstance(geometry, dict) or geometry.get("type") not in ("Polygon", "MultiPolygon"):
        raise AirportsError("the region must be a GeoJSON feature with a polygon geometry")
    coordinates = geometry["coordinates"]
    polygons = [coordinates] if geometry["type"] == "Polygon" else coordinates
    return [
        [(float(lon), float(lat)) for lon, lat in ring] for polygon in polygons for ring in polygon
    ]


def inside(rings: Sequence[Ring], point: Point) -> bool:
    """Whether POINT lies inside RINGS, counting a hole's ring as crossing back out."""
    x, y = point
    crossings = 0
    for ring in rings:
        for (x1, y1), (x2, y2) in pairwise(ring):
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                crossings += 1
    return crossings % 2 == 1


def document(airports: Sequence[Airport]) -> dict[str, list[dict[str, object]]]:
    return {
        "airports": [
            {
                "code": airport.code,
                "name": airport.name,
                "lon": round(airport.lon, DECIMALS),
                "lat": round(airport.lat, DECIMALS),
            }
            for airport in airports
        ]
    }


if __name__ == "__main__":
    main()
