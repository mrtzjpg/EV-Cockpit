"""Unit tests for efficiency scoring, speed physics, what-if tips, and confidence rules."""
from __future__ import annotations

from logic.trip_scoring import (
    compute_effective_dc_avg_10_80_kw,
    compute_optimal_cruise_speed,
    score_single_trip_or_leg,
    simulate_speed_cap_what_if,
    temp_efficiency_factor,
)


def test_optimal_cruise_speed_and_dc_avg() -> None:
    dc_kw = compute_effective_dc_avg_10_80_kw(
        [
            {"type": "DC", "kwh": 42.0, "avgKw": 115.0, "socStart": 15, "socEnd": 78},
            {"type": "DC", "kwh": 38.0, "avgKw": 125.0, "socStart": 20, "socEnd": 75},
        ]
    )
    assert dc_kw == 125.0
    v_opt, v_cap = compute_optimal_cruise_speed(16.0, 22.5, 77.0, dc_kw)
    assert 105 <= v_opt <= 185
    assert v_cap == max(130, v_opt)


def test_temp_factor_bounds_and_learned_profile() -> None:
    assert temp_efficiency_factor(None) == 1.0
    assert temp_efficiency_factor(20.0) == 1.0
    assert temp_efficiency_factor(-5.0, has_heat_pump=False) > temp_efficiency_factor(-5.0, has_heat_pump=True)

    learned = {
        "is_learned": True,
        "buckets": {
            "freezing": {"factor": 1.32},
            "cold": {"factor": 1.18},
            "cool": {"factor": 1.08},
            "mild": {"factor": 1.0},
            "hot": {"factor": 1.05},
        },
    }
    assert temp_efficiency_factor(4.0, learned_weather_profile=learned) == 1.18


def test_score_edge_cases_and_what_if_speed_cap() -> None:
    # Implausible / zero consumption yields confidence="low", score=None
    zero_res = score_single_trip_or_leg(
        {"km": 0.0, "consumption": 0.0},
        battery_capacity_kwh=77.0, vehicle_weight_kg=2000.0, has_heat_pump=True,
        ref_urban=14.0, ref_rural=16.5, ref_motorway=22.0, score_calibration_factor=1.0,
        winter_tire_penalty_pct=6.0, dc_avg_10_80_kw=120.0, price_per_kwh=0.35, currency_symbol="EUR",
    )
    assert zero_res["score"] is None
    assert zero_res["confidenceReason"] == "implausible_cons"

    # Integer SoC without drop >= 4km -> no_soc_drop guard
    no_drop = score_single_trip_or_leg(
        {"km": 8.0, "consumption": 15.0, "socStartRaw": 70, "socEndRaw": 70},
        battery_capacity_kwh=77.0, vehicle_weight_kg=2000.0, has_heat_pump=True,
        ref_urban=14.0, ref_rural=16.5, ref_motorway=22.0, score_calibration_factor=1.0,
        winter_tire_penalty_pct=6.0, dc_avg_10_80_kw=120.0, price_per_kwh=0.35, currency_symbol="EUR",
    )
    assert no_drop["score"] is None
    assert no_drop["confidenceReason"] == "no_soc_drop"

    # Fast highway trip with segments > 120 km/h produces positive speed-cap savings & suggestion
    fast_trip = {
        "km": 80.0, "kwh": 22.4, "consumption": 28.0, "elevAdjustedCons": 28.0,
        "ambientTempC": 18.0, "socStartRaw": 80.0, "socEndRaw": 50.9,
        "maxSpeedKmh": 155.0, "avgSpeedKmh": 122.0,
        "roadClassBreakdown": {"urban": 4.0, "rural": 6.0, "motorway": 70.0},
        "profile": [
            {"kmMark": 0.0, "speedKmh": 45},
            {"kmMark": 10.0, "speedKmh": 90},
            {"kmMark": 75.0, "speedKmh": 150},
            {"kmMark": 80.0, "speedKmh": 50},
        ],
    }
    scored = score_single_trip_or_leg(
        fast_trip,
        battery_capacity_kwh=77.0, vehicle_weight_kg=2000.0, has_heat_pump=True,
        ref_urban=14.0, ref_rural=16.5, ref_motorway=22.0, score_calibration_factor=1.0,
        winter_tire_penalty_pct=6.0, dc_avg_10_80_kw=120.0, price_per_kwh=0.40, currency_symbol="EUR",
        has_native_decimals=True,
    )
    assert scored["confidence"] == "high"
    assert scored["score"] is not None and 1 <= scored["score"] < 80
    assert scored["whatIf"] is not None
    assert scored["whatIf"]["savedKwh"] > 0.5
    assert any(s["kind"] in ("speed_cap", "time_balance") for s in scored["suggestions"])

    # Segment simulation with no >120 km/h segments returns None
    slow_what_if = simulate_speed_cap_what_if(
        [{"km": 20.0, "profile": [{"kmMark": 0.0, "speedKmh": 30}, {"kmMark": 20.0, "speedKmh": 100}]}],
        ref_rural=16.5, ref_motorway=22.0, vehicle_weight_kg=2000.0, has_heat_pump=True,
        winter_tire_penalty_pct=0.0, dc_avg_10_80_kw=120.0, price_per_kwh=0.35,
    )
    assert slow_what_if is None
