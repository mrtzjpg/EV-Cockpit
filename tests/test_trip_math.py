"""Unit tests for trip geometry, road classification, physics factors, and naming."""
from __future__ import annotations

from logic.trip_math import (
    cold_start_overhead_kwh_100,
    estimate_road_class_breakdown,
    format_trip_pair_names,
    haversine_meters,
    interp_elevation_at_km,
    sigmoid_efficiency_score,
    speed_consumption_factor,
    wind_efficiency_factor,
)


def test_haversine_and_elevation() -> None:
    dist_m = haversine_meters(48.7758, 9.1829, 48.8261, 9.0672)
    assert 9500.0 <= dist_m <= 10800.0

    prof = [{"km": 0.0, "m": 250}, {"km": 10.0, "m": 450}]
    assert interp_elevation_at_km(prof, 5.0, 10.0) == 350.0
    assert interp_elevation_at_km([], 5.0, 10.0) is None


def test_road_class_breakdown_persisted_and_profile() -> None:
    # Persisted OSRM roadSegments take precedence and scale to exact trip km
    res = estimate_road_class_breakdown({"km": 20.0, "roadSegments": [["u", 2.0], ["r", 8.0], ["m", 10.0]]})
    assert res == {"urban": 2.0, "rural": 8.0, "motorway": 10.0}

    # Short same-town trip defaults cleanly to 100% urban
    short_res = estimate_road_class_breakdown(
        {"km": 3.2, "track": [[48.80, 9.06], [48.81, 9.07]]}
    )
    assert short_res == {"urban": 3.2, "rural": 0.0, "motorway": 0.0}


def test_efficiency_physics_and_scoring() -> None:
    assert speed_consumption_factor(130.0) > speed_consumption_factor(80.0)
    assert cold_start_overhead_kwh_100(5.0, 0.0) > 0.0
    assert cold_start_overhead_kwh_100(5.0, 18.0) == 0.0
    assert wind_efficiency_factor(25.0, 0.0, 120.0, 14.0, 0.009) > 1.0
    assert wind_efficiency_factor(-25.0, 0.0, 120.0, 14.0, 0.009) < 1.0

    # At baseline ratio = 1.0, anchor score should equal 75
    assert sigmoid_efficiency_score(1.0) == 75
    assert sigmoid_efficiency_score(0.8) > 75
    assert sigmoid_efficiency_score(1.3) < 75


def test_format_trip_pair_names() -> None:
    s_same = {"city": "Ditzingen", "district": "Kernstadt", "address": "Am Laien 1"}
    e_same = {"city": "Ditzingen", "district": "Hirschlanden", "address": "Rathausplatz 3"}
    assert format_trip_pair_names(s_same, e_same) == ("Am Laien 1", "Rathausplatz 3")

    s_diff = {"city": "Kornwestheim", "district": "", "address": "Pflugfelderstraße 7"}
    e_diff = {"city": "Stuttgart", "district": "Mitte", "address": "Reinsburgstr. 40"}
    assert format_trip_pair_names(s_diff, e_diff) == ("Kornwestheim", "Stuttgart-Mitte")
