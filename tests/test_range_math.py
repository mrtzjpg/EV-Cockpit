"""Unit tests for pure range-map geometry, Chaikin smoothing, and HERE flexpolyline decoding."""
from __future__ import annotations

from logic.range_math import (
    compute_polygon_radius_stats,
    decode_here_flexpolyline,
    dest_point,
    smooth_closed_polygon,
)


def test_dest_point_and_radius_stats() -> None:
    p_north = dest_point(48.80, 9.10, 0.0, 100.0)
    assert p_north[0] > 49.6
    assert abs(p_north[1] - 9.10) < 0.01

    poly = [list(dest_point(48.80, 9.10, b, 50.0)) for b in range(0, 360, 45)]
    stats = compute_polygon_radius_stats(48.80, 9.10, poly, detour_factor=1.2)
    assert 49.5 <= stats["avg_km"] <= 50.5
    assert 59.0 <= stats["road_avg_km"] <= 61.0

    empty = compute_polygon_radius_stats(48.80, 9.10, [])
    assert empty["avg_km"] == 0.0


def test_smooth_closed_polygon() -> None:
    square = [[0.0, 0.0], [0.0, 1.0], [1.0, 1.0], [1.0, 0.0], [0.0, 0.0]]
    smoothed = smooth_closed_polygon(square, iterations=1)
    assert len(smoothed) == 9  # 4 edges * 2 + closing point
    assert smoothed[0] == smoothed[-1]
    assert smooth_closed_polygon([[0.0, 0.0]], iterations=1) == [[0.0, 0.0]]


def test_decode_here_flexpolyline() -> None:
    # Encoded precision=5, 2D polyline: [(50.10228, 8.69821), (50.10201, 8.69567)]
    encoded = "BFoz5xJ67i1B1B7PzIhaxL7Y"
    coords = decode_here_flexpolyline(encoded)
    assert len(coords) >= 2
    assert abs(coords[0][0] - 50.10228) < 0.01
    assert abs(coords[0][1] - 8.69821) < 0.01
    assert decode_here_flexpolyline("") == []
    assert decode_here_flexpolyline("!!!") == []
