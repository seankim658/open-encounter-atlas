"""Test whether positions lie inside a region read from a GeoJSON boundary file.

The file holds one Feature, or a bare geometry, whose geometry is a Polygon
or a MultiPolygon in longitude and latitude. A position is inside when it
lies inside some polygon's outer ring and inside none of its holes. The
file must match the SHA-256 the caller expects, so the region a run uses is
always the one its config names.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

Ring = tuple[tuple[float, float], ...]
"""A closed ring of (longitude, latitude) points, the last equal to the first."""

SMALLEST_RING = 4


class RegionError(Exception):
    """A region boundary file cannot be read or breaks a rule."""


@dataclass(frozen=True)
class Area:
    """One polygon of a region, with the box that bounds its outer ring."""

    outer: Ring
    holes: tuple[Ring, ...]
    west: float
    south: float
    east: float
    north: float

    @classmethod
    def from_rings(cls, outer: Ring, holes: tuple[Ring, ...]) -> Area:
        lons = [lon for lon, _ in outer]
        lats = [lat for _, lat in outer]
        return cls(outer, holes, min(lons), min(lats), max(lons), max(lats))

    def contains(self, lon: float, lat: float) -> bool:
        if not (self.west <= lon <= self.east and self.south <= lat <= self.north):
            return False
        if not ring_contains(self.outer, lon, lat):
            return False
        return not any(ring_contains(hole, lon, lat) for hole in self.holes)


class Region:
    """The area positions are tested against."""

    def __init__(self, areas: tuple[Area, ...]) -> None:
        self._areas = areas

    def contains(self, lat: float, lon: float) -> bool:
        return any(area.contains(lon, lat) for area in self._areas)


def ring_contains(ring: Ring, lon: float, lat: float) -> bool:
    """Say whether a ray east from the position crosses RING an odd number of times."""
    inside = False
    previous_lon, previous_lat = ring[-1]
    for ring_lon, ring_lat in ring:
        if (ring_lat > lat) != (previous_lat > lat):
            share = (lat - ring_lat) / (previous_lat - ring_lat)
            if lon < ring_lon + share * (previous_lon - ring_lon):
                inside = not inside
        previous_lon, previous_lat = ring_lon, ring_lat
    return inside


def load_region(path: Path, sha256: str) -> Region:
    """Read the region at PATH, refusing a file whose SHA-256 is not SHA256."""
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise RegionError(f"cannot read the region boundary {path}: {error.strerror}") from error
    found = hashlib.sha256(raw).hexdigest()
    if found != sha256:
        raise RegionError(
            f"the region boundary {path} has SHA-256 {found}, but the config names {sha256}"
        )
    return parse_region(raw, str(path))


def parse_region(raw: bytes, source: str) -> Region:
    """Read a GeoJSON boundary, naming SOURCE in any error."""
    try:
        document = json.loads(raw)
    except ValueError as error:
        raise RegionError(f"{source} is not JSON: {error}") from error
    geometry = document.get("geometry") if is_feature(document) else document
    if not isinstance(geometry, dict):
        raise RegionError(f"{source} must hold a GeoJSON Feature or geometry")
    kind, coordinates = geometry.get("type"), geometry.get("coordinates")
    if kind == "Polygon":
        polygons = [coordinates]
    elif kind == "MultiPolygon" and isinstance(coordinates, list):
        polygons = coordinates
    else:
        raise RegionError(f"{source}: the geometry must be a Polygon or MultiPolygon, got {kind!r}")
    return Region(
        tuple(to_area(polygon, f"{source} polygon {n}") for n, polygon in enumerate(polygons, 1))
    )


def is_feature(document: object) -> bool:
    return isinstance(document, dict) and document.get("type") == "Feature"


def to_area(polygon: object, source: str) -> Area:
    if not isinstance(polygon, list) or not polygon:
        raise RegionError(f"{source} must be a list of rings, the outer ring first")
    rings = [to_ring(ring, f"{source} ring {n}") for n, ring in enumerate(polygon, 1)]
    return Area.from_rings(rings[0], tuple(rings[1:]))


def to_ring(ring: object, source: str) -> Ring:
    if not isinstance(ring, list) or len(ring) < SMALLEST_RING:
        raise RegionError(f"{source} must be a list of at least {SMALLEST_RING} points")
    points = tuple(to_point(point, source) for point in ring)
    if points[0] != points[-1]:
        raise RegionError(f"{source} must end at the point it starts, {points[0]}")
    return points


def to_point(point: object, source: str) -> tuple[float, float]:
    if (
        not isinstance(point, list)
        or len(point) != 2
        or not all(
            isinstance(value, (int, float)) and not isinstance(value, bool) for value in point
        )
    ):
        raise RegionError(f"{source}: a point must be [longitude, latitude], got {point!r}")
    lon, lat = float(point[0]), float(point[1])
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise RegionError(f"{source}: point {point!r} lies outside longitude and latitude limits")
    return lon, lat
