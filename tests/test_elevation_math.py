"""Unit tests for elevation metrics, OSRM step classification, and track simplification."""
from __future__ import annotations

from logic.elevation_math import (
    classify_osrm_step,
    compute_elevation_metrics,
    distribute_parent_elevation_and_roads_to_legs,
    simplify_track_dp,
    smooth_compact_road_segs,
)


def test_classify_osrm_step_and_smooth_road_segs() -> None:
    assert classify_osrm_step({"distance": 2000, "duration": 60, "ref": "A 81"}) == "m"
    assert classify_osrm_step({"distance": 1000, "duration": 55, "ref": "B 10"}) == "r"
    assert classify_osrm_step({"distance": 300, "duration": 40, "ref": ""}) == "u"

    smoothed = smooth_compact_road_segs([["u", 0.5], ["u", 0.6], ["m", 0.1], ["u", 1.2], ["r", 2.0]])
    assert smoothed == [["u", 2.4], ["r", 2.0]]
    assert smooth_compact_road_segs([]) == []


def test_compute_elevation_metrics() -> None:
    samples = [
        {"km": 0.0, "m": 200.0},
        {"km": 5.0, "m": 201.0},  # within 2.5 m jitter hysteresis
        {"km": 10.0, "m": 320.0},
        {"km": 20.0, "m": 250.0},
    ]
    res = compute_elevation_metrics(samples, total_km=20.0, actual_cons_kwh_100=20.0, vehicle_weight_kg=2000.0)
    assert res is not None
    assert res["elevGainM"] == 120
    assert res["elevLossM"] == 70
    assert res["elevNetM"] == 50
    assert res["elevMinM"] == 200
    assert res["elevMaxM"] == 320
    assert "elevAdjustedCons" in res
    assert compute_elevation_metrics([samples[0]], 1.0, 18.0) is None


def test_distribute_elevation_and_simplify_dp() -> None:
    trip: dict = {
        "elevationProfile": [{"km": 0.0, "m": 200.0}, {"km": 5.0, "m": 260.0}, {"km": 10.0, "m": 240.0}],
        "roadSegments": [["u", 2.0], ["m", 8.0]],
        "legs": [
            {"km": 5.0, "consumption": 18.0},
            {"km": 5.0, "consumption": 21.0},
        ],
    }
    assert distribute_parent_elevation_and_roads_to_legs(trip, vehicle_weight_kg=2000.0) is True
    assert "elevGainM" in trip["legs"][0]
    assert trip["legs"][1]["roadClassBreakdown"]["motorway"] > 0.0

    # Simplify straight line with tiny lateral deviation -> keeps endpoints + straight segments within cap
    pts = [[48.80 + i * 0.001, 9.10] for i in range(50)]
    simplified = simplify_track_dp(pts, max_points=10, max_segment_m=2000.0)
    assert 2 <= len(simplified) <= 10
    assert simplified[0] == pts[0]
    assert simplified[-1] == pts[-1]
    assert simplify_track_dp([], max_points=10) == []


def test_tunnel_spike_suppression_and_coasting_physics() -> None:
    # Sharp Kappelbergtunnel-style ridge (+105 m over 0.6 km up and 0.6 km down) is flattened
    tunnel_prof = [
        {"km": 0.0, "m": 220.0},
        {"km": 1.0, "m": 225.0},
        {"km": 1.6, "m": 330.0},
        {"km": 2.2, "m": 228.0},
        {"km": 3.5, "m": 232.0},
        {"km": 5.0, "m": 230.0},
    ]
    res_t = compute_elevation_metrics(tunnel_prof, total_km=5.0, actual_cons_kwh_100=18.0, vehicle_weight_kg=2000.0)
    assert res_t is not None
    assert res_t["elevMaxM"] < 260
    assert res_t["elevGainM"] < 30

    # Gentle rolling downhill (coasting ~1.5% grade) should yield near-zero net energy penalty
    gentle = [
        {"km": 0.0, "m": 200.0},
        {"km": 5.0, "m": 275.0},
        {"km": 10.0, "m": 200.0},
    ]
    res_g = compute_elevation_metrics(gentle, total_km=10.0, actual_cons_kwh_100=18.0, vehicle_weight_kg=2000.0, avg_speed_kmh=70.0)
    assert res_g is not None
    assert abs(res_g["elevDeltaKwh"]) < 0.05
