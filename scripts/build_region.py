# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "shapely==2.2.0", "pyshp==3.1.14", "pyproj==3.8.0"]
# ///
"""Build the region boundary file from Natural Earth's 1:10m states and countries.

The region is the 48 contiguous states and the District of Columbia, widened
by 12 nautical miles so coastal waters count, with the land of Canada and
Mexico cut back out. The widening is done in the Albers equal-area
projection for the contiguous states, whose scale stays within about 1.25%
of true there, so the 12 miles hold to about a fifth of a mile.

Run it with uv, which installs its dependencies apart from the project's:
uv run scripts/build_region.py STATES.shp COUNTRIES.shp OUTPUT.geojson
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy
import shapefile
import shapely
from pyproj import Transformer
from shapely import make_valid, set_precision, unary_union
from shapely.geometry import mapping, shape
from shapely.geometry.base import BaseGeometry

LEFT_OUT_STATES = ("AK", "HI")
NEIGHBOURS = ("CAN", "MEX")
MARGIN_METRES = 12 * 1852
CONUS_ALBERS = "EPSG:5070"
LON_LAT = "EPSG:4326"
SIMPLIFY_DEGREES = 0.001
"""About 110 metres, too little to move the edge of a 12-mile margin."""
GRID_DEGREES = 0.00001
"""Coordinates are kept to five decimal places, about a metre."""


def read_shapes(path: Path, keep: Any) -> list[BaseGeometry]:
    """Return the shapes of PATH whose record KEEP accepts."""
    reader = shapefile.Reader(str(path))
    found = [
        make_valid(shape(item.shape.__geo_interface__))
        for item in reader.iterShapeRecords()
        if keep(item.record)
    ]
    if not found:
        raise SystemExit(f"build_region: {path} holds none of the shapes the region needs")
    return found


def us48(states: Path) -> BaseGeometry:
    def keep(record: Any) -> bool:
        return record["adm0_a3"] == "USA" and record["postal"] not in LEFT_OUT_STATES

    return unary_union(read_shapes(states, keep))


def neighbours(countries: Path) -> BaseGeometry:
    return unary_union(read_shapes(countries, lambda record: record["ADM0_A3"] in NEIGHBOURS))


def widen(land: BaseGeometry) -> BaseGeometry:
    """Widen LAND by the margin, measured in metres on the Albers projection."""
    albers = reproject(land, LON_LAT, CONUS_ALBERS)
    return reproject(albers.buffer(MARGIN_METRES), CONUS_ALBERS, LON_LAT)


def reproject(geometry: BaseGeometry, source: str, target: str) -> BaseGeometry:
    transformer = Transformer.from_crs(source, target, always_xy=True)

    def move(points: Any) -> Any:
        xs, ys = transformer.transform(points[:, 0], points[:, 1])
        return numpy.column_stack([xs, ys])

    return shapely.transform(geometry, move)


def build(states: Path, countries: Path) -> BaseGeometry:
    region = widen(us48(states)).difference(neighbours(countries))
    region = region.simplify(SIMPLIFY_DEGREES, preserve_topology=True)
    return make_valid(set_precision(region, GRID_DEGREES))


def write(region: BaseGeometry, output: Path) -> str:
    """Write REGION to OUTPUT as GeoJSON and return the file's SHA-256."""
    feature = {
        "type": "Feature",
        "properties": {
            "name": "Contiguous United States and DC with 12 nautical miles of coastal water",
            "source": "Natural Earth 1:10m admin-0 countries and admin-1 states, public domain",
            "built_by": "scripts/build_region.py",
        },
        "geometry": mapping(region),
    }
    raw = json.dumps(feature, separators=(",", ":")).encode() + b"\n"
    output.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the region boundary file.")
    parser.add_argument("states", type=Path, help="ne_10m_admin_1_states_provinces.shp")
    parser.add_argument("countries", type=Path, help="ne_10m_admin_0_countries.shp")
    parser.add_argument("output", type=Path, help="where to write the GeoJSON boundary")
    arguments = parser.parse_args()
    region = build(arguments.states, arguments.countries)
    digest = write(region, arguments.output)
    print(f"wrote {arguments.output}, {region.geom_type}, sha256 {digest}")


if __name__ == "__main__":
    main()
