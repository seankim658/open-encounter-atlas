from __future__ import annotations

import pytest

from atlas_geometry.distance import distance_nm


def test_one_degree_of_latitude_is_about_sixty_miles() -> None:
    assert distance_nm(35.0, -80.0, 36.0, -80.0) == pytest.approx(60.04, abs=0.01)


def test_same_position_is_zero_apart() -> None:
    assert distance_nm(35.0, -80.0, 35.0, -80.0) == 0
