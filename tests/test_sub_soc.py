"""Unit tests for Sub-SoC estimation, calibration factor, and catalog fallback."""
from __future__ import annotations

from logic.sub_soc import (
    compute_avg_consumption_with_meta,
    compute_catalog_fallback_consumption,
    compute_consumption_cal_factor,
    estimate_edge_to_edge_consumption,
    init_sub_soc_state,
    resolve_sub_soc,
    update_sub_soc_from_odometer,
    update_sub_soc_from_soc,
)


def test_catalog_fallback_and_avg_meta() -> None:
    # No trips and no baseline -> catalog estimate flagged True
    fallback = compute_catalog_fallback_consumption(15.0, 17.0, 22.0, has_profile=True)
    assert fallback == round(0.35 * 15.0 + 0.40 * 17.0 + 0.25 * 22.0, 1)

    val, is_est = compute_avg_consumption_with_meta({}, 0.0, 0.0, fallback)
    assert (val, is_est) == (fallback, True)

    # Zero refs -> safe default 17.2
    assert compute_catalog_fallback_consumption(0.0, 0.0, 0.0, has_profile=False) == 17.2

    # Measured trips override estimate flag
    val_m, is_est_m = compute_avg_consumption_with_meta({}, 200.0, 38.0, 17.2)
    assert (val_m, is_est_m) == (19.0, False)


def test_calibration_factor_clamping_and_fallback() -> None:
    assert compute_consumption_cal_factor({}, 100.0, 18.0) == 1.0
    # Extreme discrepancy clamped to [0.85, 1.15]
    settings = {"cons_baseline_km": 1000.0, "cons_baseline_kwh_100": 25.0}
    assert compute_consumption_cal_factor(settings, 100.0, 15.0) == 1.15


def test_sub_soc_missing_sensor_and_parked_never_bumps_up() -> None:
    settings: dict = {}
    assert init_sub_soc_state(settings, None, None, 1000.0) is False
    assert resolve_sub_soc(settings, None, 1000.0) is None

    assert init_sub_soc_state(settings, 50.0, 10000.0, 1000.0) is True
    assert settings["sub_soc_est"] == 50.5

    # Simulate slight bleed downward while parked on same integer 50%, verify it does not jump up
    settings["sub_soc_est"] = 50.2
    changed = update_sub_soc_from_soc(settings, 50.0, 2000.0)
    assert changed is False
    assert settings["sub_soc_est"] == 50.2


def test_sub_soc_native_decimals_and_odometer_advance() -> None:
    dec_settings: dict = {}
    init_sub_soc_state(dec_settings, 64.4, 5000.0, 1000.0)
    assert dec_settings["sub_soc_has_native_decimals"] is True
    assert resolve_sub_soc(dec_settings, 64.4, 1000.0) == 64.4

    # Integer SoC vehicle advances fractional SoC smoothly on odometer increases
    int_settings: dict = {}
    init_sub_soc_state(int_settings, 70.0, 1000.0, 1000.0)
    update_sub_soc_from_odometer(
        int_settings,
        1012.0,
        1600.0,
        battery_capacity_kwh=77.0,
        learned_cons_kwh_100=18.0,
    )
    assert 69.85 <= int_settings["sub_soc_est"] < 70.5


def test_sub_soc_stale_gap_and_edge_to_edge_consumption() -> None:
    # Fresh edge (dkm=1.2, dt=120s) pulls toward clamped + 0.90
    fresh: dict = {
        "sub_soc_est": 35.1,
        "sub_soc_last_raw": 35.0,
        "sub_soc_last_soc_ts": 1000.0,
        "sub_soc_last_km_at_soc": 100.0,
    }
    update_sub_soc_from_soc(fresh, 34.0, 1120.0, cur_km=101.2)
    assert fresh["sub_soc_est"] > 34.80

    # Stale gap (dkm=6.0, dt=480s) keeps estimate inside valid interval without yanking up to .88
    stale: dict = {
        "sub_soc_est": 34.3,
        "sub_soc_last_raw": 35.0,
        "sub_soc_last_soc_ts": 1000.0,
        "sub_soc_last_km_at_soc": 100.0,
    }
    update_sub_soc_from_soc(stale, 34.0, 1480.0, cur_km=106.0)
    assert stale["sub_soc_est"] == 34.3

    # Range-assisted odometer advance runs cleanly
    rng_s: dict = {}
    init_sub_soc_state(rng_s, 50.0, 1000.0, 1000.0)
    rng_s["sub_soc_last_range_km"] = 190.0
    rng_s["sub_soc_last_range_soc"] = 50.0
    update_sub_soc_from_odometer(
        rng_s,
        1004.0,
        1300.0,
        battery_capacity_kwh=77.0,
        learned_cons_kwh_100=18.0,
        range_km=186.0,
    )
    assert 49.85 <= rng_s["sub_soc_est"] < 50.5

    # Edge-to-edge recovers ~19.3 kWh/100km from sharp 1% transitions spanning 16 km & 4%
    raw_nodes = [
        [1000, 100.0, 40.0],
        [1100, 102.0, 40.0],
        [1180, 103.5, 39.0],
        [1400, 107.0, 38.0],
        [1520, 109.0, 38.0],
        [1640, 111.5, 37.0],
        [1850, 115.0, 36.0],
        [2000, 118.0, 36.0],
        [2110, 119.5, 35.0],
    ]
    e2e = estimate_edge_to_edge_consumption(raw_nodes, total_km=25.0, battery_capacity_kwh=77.0)
    assert e2e is not None
    assert 18.5 <= e2e[0] <= 20.0
    assert 4.6 <= e2e[1] <= 5.0
    assert estimate_edge_to_edge_consumption(raw_nodes[:2], 25.0, 77.0) is None
