# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Build the outline the site's date page draws its map of the day on.

The outline is the region boundary, simplified until it is small enough to
ship with the site's code. It stays in longitude and latitude, so the site
projects it with the same code it projects each event's position with, and
the two always line up. Rings too small to see at the page's size are left
out.

Run it with uv, or any Python 3.12, as it needs nothing beyond the standard library:
uv run scripts/build_day_outline.py config/region/us48-12nm.geojson site/src/lib/day/outline.json
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

TOLERANCE_DEGREES = 0.04
"""About 4 km, under a pixel on a map of the contiguous US a page wide."""
MIN_RING_SPAN_DEGREES = 0.25
"""A ring spanning less than this both ways, about 25 km, is too small to see on the page."""
DECIMALS = 3

type Point = tuple[float, float]
type Ring = list[Point]


class OutlineError(ValueError):
    """The region file is not a GeoJSON polygon or multipolygon feature."""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("region", type=Path, help="the region boundary, as GeoJSON")
    parser.add_argument("output", type=Path, help="where to write the outline, as JSON")
    args = parser.parse_args()
    outline = build_outline(json.loads(args.region.read_text()))
    args.output.write_text(json.dumps(outline, separators=(",", ":")) + "\n")
    points = sum(len(ring) for ring in outline["rings"])
    print(f"wrote {len(outline['rings'])} rings, {points} points, to {args.output}")


def build_outline(feature: object) -> dict[str, list[list[list[float]]]]:
    """Return FEATURE's rings, simplified, as lists of [longitude, latitude] pairs."""
    rings = []
    for ring in rings_of(feature):
        if span(ring) < MIN_RING_SPAN_DEGREES:
            continue
        simple = simplify(ring, TOLERANCE_DEGREES)
        rings.append([[round(lon, DECIMALS), round(lat, DECIMALS)] for lon, lat in simple])
    return {"rings": rings}


def rings_of(feature: object) -> list[Ring]:
    """Return every ring of FEATURE's polygons, outer rings and holes alike."""
    geometry = feature.get("geometry") if isinstance(feature, dict) else None
    if not isinstance(geometry, dict):
        raise OutlineError("the region file must be a GeoJSON feature with a geometry")
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if kind not in ("Polygon", "MultiPolygon"):
        raise OutlineError(f"the region must be a Polygon or MultiPolygon, got {kind}")
    if not isinstance(coordinates, list):
        raise OutlineError("the region's coordinates must be a list")
    polygons = [coordinates] if kind == "Polygon" else coordinates
    return [
        [(float(lon), float(lat)) for lon, lat in ring] for polygon in polygons for ring in polygon
    ]


def span(ring: Ring) -> float:
    """Return the larger of RING's widths in longitude and in latitude, in degrees."""
    lons = [lon for lon, _ in ring]
    lats = [lat for _, lat in ring]
    return max(max(lons) - min(lons), max(lats) - min(lats))


def simplify(ring: Ring, tolerance: float) -> Ring:
    """Drop the points of RING that lie within TOLERANCE of the line their neighbours keep."""
    if len(ring) < 3:
        return list(ring)
    keep = [False] * len(ring)
    keep[0] = keep[-1] = True
    stack = [(0, len(ring) - 1)]
    while stack:
        first, last = stack.pop()
        farthest, distance = first, 0.0
        for index in range(first + 1, last):
            offset = distance_to_segment(ring[index], ring[first], ring[last])
            if offset > distance:
                farthest, distance = index, offset
        if distance > tolerance:
            keep[farthest] = True
            stack.extend([(first, farthest), (farthest, last)])
    return [point for point, kept in zip(ring, keep, strict=True) if kept]


def distance_to_segment(point: Point, start: Point, end: Point) -> float:
    """Return how far POINT lies from the segment from START to END, in degrees."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = dx * dx + dy * dy
    if length == 0:
        return math.dist(point, start)
    along = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length
    along = min(1.0, max(0.0, along))
    return math.dist(point, (start[0] + along * dx, start[1] + along * dy))


if __name__ == "__main__":
    main()
