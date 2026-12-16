from __future__ import annotations

import json
from pathlib import Path

import pytest
from build_day_outline import OutlineError, build_outline, simplify

REGION_FILE = Path(__file__).parents[2] / "config" / "region" / "us48-12nm.geojson"


def square(size: float, points_per_side: int) -> list[tuple[float, float]]:
    side = [index * size / points_per_side for index in range(points_per_side)]
    ring = (
        [(x, 0.0) for x in side]
        + [(size, y) for y in side]
        + [(size - x, size) for x in side]
        + [(0.0, size - y) for y in side]
    )
    return [*ring, ring[0]]


def test_simplify_keeps_the_corners_of_a_straight_sided_ring() -> None:
    assert simplify(square(10, 20), 0.01) == [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]


def test_simplify_keeps_a_bump_wider_than_the_tolerance() -> None:
    line = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.5), (3.0, 0.0), (4.0, 0.0)]

    assert (2.0, 0.5) in simplify(line, 0.1)
    assert (2.0, 0.5) not in simplify(line, 1.0)


def test_outline_leaves_out_rings_too_small_to_see() -> None:
    feature = {
        "geometry": {
            "type": "MultiPolygon",
            "coordinates": [[square(10, 40)], [[(0, 0), (0.01, 0), (0.01, 0.01), (0, 0)]]],
        }
    }

    rings = build_outline(feature)["rings"]

    assert rings == [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]]


def test_outline_of_the_region_is_small_and_inside_the_region() -> None:
    rings = build_outline(json.loads(REGION_FILE.read_text()))["rings"]
    points = [point for ring in rings for point in ring]

    assert 200 < len(points) < 1500
    assert all(-125.5 < lon < -66 and 24 < lat < 50 for lon, lat in points)


def test_outline_refuses_a_feature_that_is_not_a_polygon() -> None:
    with pytest.raises(OutlineError, match="Polygon or MultiPolygon, got Point"):
        build_outline({"geometry": {"type": "Point", "coordinates": [0, 0]}})
