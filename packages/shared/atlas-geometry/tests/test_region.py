from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from atlas_geometry.region import RegionError, load_region, parse_region

REPOSITORY_REGION = Path(__file__).parents[4] / "config" / "region" / "us48-12nm.geojson"
SQUARE: list[list[object]] = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]
HOLE: list[list[object]] = [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]
ISLAND: list[list[object]] = [[20, 20], [21, 20], [21, 21], [20, 21], [20, 20]]


def geojson(geometry: dict[str, object], feature: bool = True) -> bytes:
    document = {"type": "Feature", "properties": {}, "geometry": geometry} if feature else geometry
    return json.dumps(document).encode()


def region_of(*polygons: list[list[list[object]]]) -> bytes:
    return geojson({"type": "MultiPolygon", "coordinates": list(polygons)})


def test_position_inside_a_polygon_is_inside() -> None:
    region = parse_region(region_of([SQUARE]), "test")
    assert region.contains(lat=5, lon=2)


def test_position_outside_every_polygon_is_outside() -> None:
    region = parse_region(region_of([SQUARE], [ISLAND]), "test")
    assert not region.contains(lat=15, lon=15)
    assert not region.contains(lat=5, lon=-1)


def test_position_in_a_hole_is_outside() -> None:
    region = parse_region(region_of([SQUARE, HOLE]), "test")
    assert not region.contains(lat=5, lon=5)
    assert region.contains(lat=5, lon=3)


def test_position_in_any_polygon_is_inside() -> None:
    region = parse_region(region_of([SQUARE], [ISLAND]), "test")
    assert region.contains(lat=20.5, lon=20.5)


def test_position_inside_a_concave_ring_is_told_apart_from_its_notch() -> None:
    notched: list[list[object]] = [[0, 0], [10, 0], [10, 10], [5, 5], [0, 10], [0, 0]]
    region = parse_region(region_of([notched]), "test")
    assert region.contains(lat=2, lon=5)
    assert not region.contains(lat=8, lon=5)


def test_bare_polygon_geometry_is_read() -> None:
    raw = geojson({"type": "Polygon", "coordinates": [SQUARE]}, feature=False)
    assert parse_region(raw, "test").contains(lat=5, lon=5)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (b"{", "test is not JSON"),
        (b"[]", "test must hold a GeoJSON Feature or geometry"),
        (
            geojson({"type": "Point", "coordinates": [0, 0]}),
            "must be a Polygon or MultiPolygon, got 'Point'",
        ),
        (
            region_of([[[0, 0], [1, 0], [0, 0]]]),
            "polygon 1 ring 1 must be a list of at least 4 points",
        ),
        (
            region_of([[[0, 0], [1, 0], [1, 1], [0, 1]]]),
            "polygon 1 ring 1 must end at the point it starts",
        ),
        (
            region_of([[[0, 0], [1, "x"], [1, 1], [0, 0]]]),
            "a point must be \\[longitude, latitude\\], got \\[1, 'x'\\]",
        ),
        (region_of([[[0, 0], [200, 0], [1, 1], [0, 0]]]), "point \\[200, 0\\] lies outside"),
        (region_of([]), "polygon 1 must be a list of rings, the outer ring first"),
    ],
)
def test_malformed_boundary_names_the_rule(raw: bytes, message: str) -> None:
    with pytest.raises(RegionError, match=message):
        parse_region(raw, "test")


def test_region_without_polygons_holds_nothing() -> None:
    raw = geojson({"type": "MultiPolygon", "coordinates": []})
    assert not parse_region(raw, "test").contains(lat=0, lon=0)


def test_file_with_the_expected_digest_is_loaded(tmp_path: Path) -> None:
    path = tmp_path / "region.geojson"
    path.write_bytes(region_of([SQUARE]))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert load_region(path, digest).contains(lat=5, lon=5)


def test_file_with_another_digest_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "region.geojson"
    path.write_bytes(region_of([SQUARE]))
    with pytest.raises(
        RegionError, match=f"has SHA-256 [0-9a-f]{{64}}, but the config names {'0' * 64}"
    ):
        load_region(path, "0" * 64)


def test_missing_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(RegionError, match="cannot read the region boundary"):
        load_region(tmp_path / "absent.geojson", "0" * 64)


@pytest.mark.parametrize(
    ("place", "lat", "lon", "inside"),
    [
        ("Charlotte", 35.52, -80.99, True),
        ("the water on the approach to JFK", 40.50, -73.80, True),
        ("6 nm off Los Angeles", 33.90, -118.60, True),
        ("6 nm off Miami", 25.80, -80.00, True),
        ("Lake Michigan", 44.00, -87.00, True),
        ("Key West", 24.55, -81.78, True),
        ("Windsor, Ontario", 42.30, -83.02, False),
        ("Tijuana", 32.52, -117.03, False),
        ("Nassau", 25.05, -77.35, False),
        ("30 nm off New Jersey", 39.50, -73.20, False),
        ("Anchorage", 61.17, -149.99, False),
        ("Honolulu", 21.32, -157.92, False),
        ("Campobello Island, New Brunswick", 44.88, -66.93, False),
    ],
)
def test_repository_region_holds_the_lower_48_and_their_coastal_water(
    place: str, lat: float, lon: float, inside: bool
) -> None:
    digest = hashlib.sha256(REPOSITORY_REGION.read_bytes()).hexdigest()
    assert load_region(REPOSITORY_REGION, digest).contains(lat, lon) is inside, place
