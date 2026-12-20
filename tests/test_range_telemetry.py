"""Unit tests for range-assisted Sub-SoC fusion and dynamic edge-seeking refresh."""
from __future__ import annotations

from logic.range_telemetry import (
    blend_effective_consumption,
    estimate_live_drive_consumption_kwh_100,
    estimate_range_implied_cons_kwh_100,
    evaluate_edge_seeking_refresh,
    fuse_sub_soc_with_range,
    project_live_drive_km,
)


def test_range_implied_cons_and_blend() -> None:
    # 50% of 77 kWh = 38.5 kWh / 200 km = 19.25 kWh/100 km
    imp = estimate_range_implied_cons_kwh_100(50.0, 200.0, 77.0)
    assert imp == 19.25
    assert estimate_range_implied_cons_kwh_100(5.0, 20.0, 77.0) is None
    assert estimate_range_implied_cons_kwh_100(50.0, 5.0, 77.0) is None
    assert estimate_range_implied_cons_kwh_100(None, 200.0, 77.0) is None

    # Normal blend between learned 18.0 and range-implied 22.0
    assert blend_effective_consumption(18.0, 22.0) == round(0.55 * 18.0 + 0.45 * 22.0, 2)
    # Outlier HVAC GoM spike rejected
    assert blend_effective_consumption(18.0, 40.0) == 18.0
    assert blend_effective_consumption(18.0, 9.0) == 18.0


def test_fuse_sub_soc_with_range_smooth_vs_hvac_spike() -> None:
    # 50% -> 200 km (400 km full range). Smooth drop of 4 km over 3.5 km drive ~= 1.0% drop
    fused = fuse_sub_soc_with_range(
        est_soc=50.6,
        raw_soc=50.0,
        prev_range_km=200.0,
        cur_range_km=196.0,
        prev_soc_for_range=50.0,
        dkm=3.5,
    )
    assert 50.0 <= fused < 50.6

    # HVAC turned on -> sudden 25 km drop over 1 km drive is rejected
    rejected = fuse_sub_soc_with_range(
        est_soc=50.6,
        raw_soc=50.0,
        prev_range_km=200.0,
        cur_range_km=175.0,
        prev_soc_for_range=50.0,
        dkm=1.0,
    )
    assert rejected == 50.6


def test_evaluate_edge_seeking_refresh_guards_and_trigger() -> None:
    base = dict(
        now_ts=5000.0,
        current_km=1004.5,
        last_soc_raw=50.0,
        current_sub_soc=50.08,
        last_soc_km=1000.0,
        last_refresh_ts=0.0,
        last_refresh_km=None,
        last_refresh_soc_raw=None,
        refresh_timestamps_hour=[],
        has_native_decimals=False,
        estimated_cons_kwh_100=18.0,
        battery_capacity_kwh=77.0,
        min_refresh_interval_s=180.0,
        max_refreshes_per_hour=14,
    )
    # Near expected edge -> trigger
    assert evaluate_edge_seeking_refresh(**base) == (True, "edge_expected")

    # Mid-percent -> skip
    assert evaluate_edge_seeking_refresh(**{**base, "current_km": 1001.5, "current_sub_soc": 50.65}) == (False, "mid_percent")

    # Native decimal SoC -> skip
    assert evaluate_edge_seeking_refresh(**{**base, "has_native_decimals": True}) == (False, "native_decimals")

    # Cooldown active -> skip
    assert evaluate_edge_seeking_refresh(**{**base, "last_refresh_ts": 4900.0}) == (False, "cooldown")

    # Same SoC backoff -> skip until +0.45 * km_per_pct (~1.9 km) driven
    assert evaluate_edge_seeking_refresh(
        **{**base, "last_refresh_ts": 4700.0, "last_refresh_km": 1004.0, "last_refresh_soc_raw": 50.0}
    ) == (False, "same_soc_backoff")

    # Hourly cap reached -> skip
    assert evaluate_edge_seeking_refresh(
        **{**base, "refresh_timestamps_hour": [4000.0 + i * 30.0 for i in range(14)]}
    ) == (False, "hourly_cap")


def test_project_live_drive_km_handles_cloud_silence() -> None:
    # Cloud odometer stuck at 1000 km while smartphone GPS moved 4.8 km since 1000.3
    assert project_live_drive_km(1000.0, 1000.3, 4.8) == 1005.1
    # Raw odometer already ahead of GPS projection
    assert project_live_drive_km(1006.0, 1000.3, 4.8) == 1006.0
    # Missing GPS falls back cleanly to raw odometer
    assert project_live_drive_km(1002.0, None, None) == 1002.0
    # Implausible GPS spike (> 500 km) is ignored
    assert project_live_drive_km(1000.0, 1000.0, 950.0) == 1000.0
    # Missing both
    assert project_live_drive_km(None, None, None) is None


def test_live_drive_consumption_speed_and_cold_start() -> None:
    # 80 km/h warm -> unchanged base consumption
    assert estimate_live_drive_consumption_kwh_100(18.0, speed_kmh=80.0, ambient_temp_c=20.0, trip_elapsed_km=2.0) == 18.0
    # 130 km/h highway -> aerodynamic penalty applied
    hw = estimate_live_drive_consumption_kwh_100(18.0, speed_kmh=130.0, ambient_temp_c=20.0, trip_elapsed_km=15.0)
    assert hw > 22.0
    # 0 C at 1 km into trip -> cold-start surcharge applied; decays by 10 km or 14 C
    cold_early = estimate_live_drive_consumption_kwh_100(18.0, speed_kmh=50.0, ambient_temp_c=0.0, trip_elapsed_km=1.0)
    cold_late = estimate_live_drive_consumption_kwh_100(18.0, speed_kmh=50.0, ambient_temp_c=0.0, trip_elapsed_km=10.5)
    warm_early = estimate_live_drive_consumption_kwh_100(18.0, speed_kmh=50.0, ambient_temp_c=15.0, trip_elapsed_km=1.0)
    assert cold_early > 22.0
    assert cold_late == 18.0
    assert warm_early == 18.0
    # Combined extreme clamps cleanly at <= 48.0
    assert estimate_live_drive_consumption_kwh_100(40.0, speed_kmh=180.0, ambient_temp_c=-15.0, trip_elapsed_km=0.0) == 48.0


def test_edge_seeking_early_trigger_and_stale_cloud_fallback() -> None:
    # 77 kWh / 18 kWh/100 km = 4.28 km per 1%; 0.85x = ~3.64 km -> triggers early edge_expected
    base = dict(
        now_ts=5000.0,
        current_km=1003.7,
        last_soc_raw=50.0,
        current_sub_soc=50.28,
        last_soc_km=1000.0,
        last_refresh_ts=0.0,
        last_refresh_km=None,
        last_refresh_soc_raw=None,
        refresh_timestamps_hour=[],
        has_native_decimals=False,
        estimated_cons_kwh_100=18.0,
        battery_capacity_kwh=77.0,
        min_refresh_interval_s=90.0,
        max_refreshes_per_hour=12,
    )
    assert evaluate_edge_seeking_refresh(**base) == (True, "edge_expected")

    # Early sub_soc threshold (<= raw + 0.25) triggers even before 85% distance
    assert evaluate_edge_seeking_refresh(**{**base, "current_km": 1002.0, "current_sub_soc": 50.22}) == (True, "edge_expected")

    # Mid-percent + stale cloud while moving (>= 0.8 km and >= 300s) -> stale_cloud_fallback
    assert evaluate_edge_seeking_refresh(
        **{
            **base,
            "current_km": 1001.5,
            "current_sub_soc": 50.65,
            "last_soc_change_ts": 4650.0,
            "stale_cloud_fallback_s": 300.0,
        }
    ) == (True, "stale_cloud_fallback")

    # Stationary (< 0.8 km) does NOT trigger stale_cloud_fallback
    assert evaluate_edge_seeking_refresh(
        **{
            **base,
            "current_km": 1000.4,
            "current_sub_soc": 50.85,
            "last_soc_change_ts": 4650.0,
            "stale_cloud_fallback_s": 300.0,
        }
    ) == (False, "mid_percent")

