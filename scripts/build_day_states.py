# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "shapely==2.2.0", "pyshp==3.1.14", "pyproj==3.8.0"]
# ///
"""Build the state lines the site's date page draws on its map of the day.

The lines are the borders between the contiguous states, taken from the
same Natural Earth states file as the region boundary, so they meet its
edge where it follows the land. Those states take in the Great Lakes, so
their borders run on through the lakes. A border that stops at the sea is
drawn on in a straight line to the region's edge, so it does not end short
of the coast the map draws 12 nautical miles out, and two ends of one
border on either side of a bay are joined. These lines are for drawing only.

The District of Columbia is drawn as part of Maryland, since a city on a
map of the country is too small to show its own lines.

Run it with uv, which installs its dependencies apart from the project's:
uv run scripts/build_day_states.py STATES.shp COUNTRIES.shp \\
    config/region/us48-12nm.geojson site/src/lib/day/states.json
"""

from __future__ import annotations

import argparse
import json
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy
import shapefile
import shapely
from pyproj import Transformer
from shapely import line_merge, make_valid, set_precision, unary_union
from shapely.geometry import LineString, MultiLineString, Point, shape
from shapely.geometry.base import BaseGeometry

LEFT_OUT_STATES = ("AK", "HI")
DRAWN_WITH = {"DC": "MD"}
NEIGHBOURS = ("CAN", "MEX")
CONUS_ALBERS = "EPSG:5070"
LON_LAT = "EPSG:4326"
GRID_DEGREES = 0.00001
"""Coordinates are snapped to five decimal places, so shared borders line up exactly."""
NEIGHBOUR_NEAR_METRES = 1_000
"""A border ending this close to Canada or Mexico ends at the international border."""
DIRECTION_METRES = 5_000
"""A border's last stretch this long sets the way it is drawn on."""
EXTEND_METRES = 2 * 12 * 1852
"""The furthest a border is drawn on to the region's edge, twice the region's margin."""
JOIN_METRES = 60_000
"""The widest bay across which two ends of one border are joined."""
SIMPLIFY_METRES = 2_500
"""About half a pixel on a map of the contiguous states a page wide."""
DECIMALS = 2

type Lines = list[LineString]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("states", type=Path, help="Natural Earth's 1:10m states, as a shapefile")
    parser.add_argument("countries", type=Path, help="Natural Earth's 1:10m countries")
    parser.add_argument("region", type=Path, help="the region boundary, as GeoJSON")
    parser.add_argument("output", type=Path, help="where to write the lines, as JSON")
    args = parser.parse_args()
    lines = build(args.states, args.countries, args.region)
    document = {"lines": [rounded(line) for line in lines]}
    args.output.write_text(json.dumps(document, separators=(",", ":")) + "\n")
    points = sum(len(line) for line in document["lines"])
    print(f"wrote {len(lines)} lines, {points} points, to {args.output}")


def build(states_file: Path, countries_file: Path, region_file: Path) -> Lines:
    """Return the state lines in longitude and latitude, clipped to the region."""
    states = {name: to_albers(shape) for name, shape in read_states(states_file).items()}
    neighbours = to_albers(read_neighbours(countries_file))
    region = to_albers(read_region(region_file))
    land = unary_union(list(states.values()))
    borders = shared_borders(states)
    joined = join_across_water(borders)
    drawn = [extend_ends(line, joined, land, region, neighbours) for line in joined]
    clipped = [part for line in drawn for part in line_parts(line.intersection(region))]
    return [from_albers(line.simplify(SIMPLIFY_METRES)) for line in clipped]


def read_states(path: Path) -> dict[str, BaseGeometry]:
    """Return each contiguous state's shape by postal code, the District of Columbia in Maryland."""
    found: dict[str, list[BaseGeometry]] = {}
    for item in shapefile.Reader(str(path)).iterShapeRecords():
        record = item.record
        if record["adm0_a3"] != "USA" or record["postal"] in LEFT_OUT_STATES:
            continue
        name = DRAWN_WITH.get(record["postal"], record["postal"])
        found.setdefault(name, []).append(snapped(shape(item.shape.__geo_interface__)))
    if not found:
        raise SystemExit(f"build_day_states: {path} holds no contiguous state")
    return {name: unary_union(shapes) for name, shapes in found.items()}


def read_neighbours(path: Path) -> BaseGeometry:
    reader = shapefile.Reader(str(path))
    shapes = [
        snapped(shape(item.shape.__geo_interface__))
        for item in reader.iterShapeRecords()
        if item.record["ADM0_A3"] in NEIGHBOURS
    ]
    if not shapes:
        raise SystemExit(f"build_day_states: {path} holds neither Canada nor Mexico")
    return unary_union(shapes)


def read_region(path: Path) -> BaseGeometry:
    feature = json.loads(path.read_text())
    return make_valid(shape(feature["geometry"]))


def snapped(geometry: BaseGeometry) -> BaseGeometry:
    """Return GEOMETRY's area snapped to the grid, without the stray lines repair can leave."""
    repaired = set_precision(make_valid(geometry), GRID_DEGREES)
    areas = [part for part in shapely.get_parts(repaired) if part.geom_type == "Polygon"]
    return unary_union(areas)


def shared_borders(states: dict[str, BaseGeometry]) -> list[tuple[str, LineString]]:
    """Return the border of each pair of neighbouring states, keyed by the pair."""
    borders = []
    for (first, a), (second, b) in combinations(sorted(states.items()), 2):
        if not a.intersects(b):
            continue
        for part in line_parts(line_merge(unary_union(line_parts(a.boundary & b.boundary)))):
            borders.append((f"{first}-{second}", part))
    return borders


def line_parts(geometry: BaseGeometry | list[BaseGeometry]) -> Lines:
    """Return the lines in GEOMETRY, leaving out any point where shapes only touch."""
    if isinstance(geometry, list):
        return [part for each in geometry for part in line_parts(each)]
    if isinstance(geometry, LineString):
        return [geometry] if geometry.length > 0 else []
    if isinstance(geometry, MultiLineString) or hasattr(geometry, "geoms"):
        return [part for each in geometry.geoms for part in line_parts(each)]
    return []


def join_across_water(borders: list[tuple[str, LineString]]) -> Lines:
    """Join each pair of a border's loose ends that lie less than the widest bay apart."""
    by_pair: dict[str, Lines] = {}
    for pair, line in borders:
        by_pair.setdefault(pair, []).append(line)
    joined: Lines = []
    for lines in by_pair.values():
        joined.extend(join_nearest(lines))
    return joined


def join_nearest(lines: Lines) -> Lines:
    """Join the two nearest ends of LINES, one border's pieces, until none lie close enough."""
    pieces = list(lines)
    while (nearest := nearest_ends(pieces)) is not None:
        gap, first, second = nearest
        if gap.length > JOIN_METRES:
            break
        merged = line_merge(unary_union([pieces[first], gap, pieces[second]]))
        pieces = [p for i, p in enumerate(pieces) if i not in (first, second)]
        pieces.extend(line_parts(merged))
    return pieces


def nearest_ends(pieces: Lines) -> tuple[LineString, int, int] | None:
    """Return the shortest line between ends of two PIECES and which two, or None for one piece."""
    best: tuple[LineString, int, int] | None = None
    for first, second in combinations(range(len(pieces)), 2):
        for start in ends(pieces[first]):
            for end in ends(pieces[second]):
                gap = LineString([start, end])
                if best is None or gap.length < best[0].length:
                    best = (gap, first, second)
    return best


def ends(line: LineString) -> tuple[Point, Point]:
    return Point(line.coords[0]), Point(line.coords[-1])


def extend_ends(
    line: LineString, borders: Lines, land: BaseGeometry, region: BaseGeometry, neighbours: Any
) -> LineString:
    """Draw LINE on to the region's edge from each end that stops at the sea."""
    coords = list(line.coords)
    others = unary_union([border for border in borders if border is not line])
    for at_start in (True, False):
        end = Point(coords[0] if at_start else coords[-1])
        if end.distance(others) < 1 or end.distance(neighbours) < NEIGHBOUR_NEAR_METRES:
            continue
        reach = reach_to_edge(LineString(coords), at_start, land, region)
        if reach is not None:
            coords = [reach, *coords] if at_start else [*coords, reach]
    return LineString(coords)


def reach_to_edge(
    line: LineString, at_start: bool, land: BaseGeometry, region: BaseGeometry
) -> tuple[float, float] | None:
    """Return where LINE, drawn straight on from one end, meets the region's edge across water."""
    end = Point(line.coords[0] if at_start else line.coords[-1])
    behind = line.interpolate(DIRECTION_METRES if at_start else line.length - DIRECTION_METRES)
    step = numpy.subtract(end.coords[0], behind.coords[0])
    length = float(numpy.hypot(*step))
    if length == 0:
        return None
    far = numpy.add(end.coords[0], step / length * EXTEND_METRES)
    ray = LineString([end.coords[0], tuple(far)])
    edge = nearest_crossing(ray, region.boundary, end)
    if edge is None:
        return None
    crossing = nearest_crossing(ray, land.boundary, end, past_metres=1)
    if crossing is not None and crossing.distance(end) < edge.distance(end):
        return None
    return (edge.x, edge.y)


def nearest_crossing(
    ray: LineString, boundary: BaseGeometry, origin: Point, past_metres: float = 0
) -> Point | None:
    """Return where RAY first crosses BOUNDARY, further than PAST_METRES from ORIGIN."""
    hits = ray.intersection(boundary)
    points = [Point(xy) for part in shapely.get_parts(hits) for xy in part.coords]
    ahead = [point for point in points if point.distance(origin) > past_metres]
    return min(ahead, key=origin.distance, default=None)


def to_albers(geometry: BaseGeometry) -> BaseGeometry:
    return reproject(geometry, LON_LAT, CONUS_ALBERS)


def from_albers(geometry: BaseGeometry) -> BaseGeometry:
    return reproject(geometry, CONUS_ALBERS, LON_LAT)


def reproject(geometry: BaseGeometry, source: str, target: str) -> BaseGeometry:
    transformer = Transformer.from_crs(source, target, always_xy=True)

    def move(points: Any) -> Any:
        xs, ys = transformer.transform(points[:, 0], points[:, 1])
        return numpy.column_stack([xs, ys])

    return shapely.transform(geometry, move)


def rounded(line: LineString) -> list[list[float]]:
    return [[round(lon, DECIMALS), round(lat, DECIMALS)] for lon, lat in line.coords]


if __name__ == "__main__":
    main()
