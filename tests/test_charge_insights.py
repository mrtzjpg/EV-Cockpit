"""Unit tests for pure charge cycles, temp-range curves, battery hygiene & recurring routes."""
from __future__ import annotations

from logic.charge_insights import (
    compute_battery_hygiene,
    compute_charge_cycles,
    compute_recurring_routes,
    compute_temperature_range_curve,
)


def test_compute_charge_cycles_ongoing_and_history() -> None:
    base = 1_790_000_000_000  # ms
    charges = [
        {"id": "c1", "ts": base, "endTs": base + 3_600_000, "date": "2026-12-01", "time": "10:00", "type": "AC", "kwh": 35.0, "socStart": 30, "socEnd": 80},
        {"id": "c_tiny", "ts": base + 10_000_000, "endTs": base + 10_600_000, "type": "AC", "kwh": 0.5, "socStart": 79, "socEnd": 79},
        {"id": "c2", "ts": base + 86_400_000, "endTs": base + 90_000_000, "date": "2026-12-02", "time": "10:00", "type": "DC", "kwh": 42.0, "socStart": 25, "socEnd": 80},
    ]
    trips = [
        {"ts": base + 7_200_000, "km": 120.0, "kwh": 21.6, "duration": 90.0, "ambientTempC": 4.0},
        {"ts": base + 14_400_000, "km": 100.0, "kwh": 19.0, "duration": 120.0, "ambientTempC": 6.0},
        {"ts": base + 95_000_000, "km": 55.0, "kwh": 9.35, "avgSpeedKmh": 55.0, "ambientTempC": 10.0},
    ]
    clim = [{"ts": base + 8_000_000, "kwh": 1.2, "gridPowered": False}]

    res = compute_charge_cycles(
        charges,
        trips,
        clim,
        current_soc=65.0,
        battery_capacity_kwh=77.0,
        now_ts=base + 180_000_000,
    )
    slc = res["since_last_charge"]
    assert slc["has_data"] is True
    assert slc["charge_id"] == "c2"
    assert slc["km"] == 55.0
    assert slc["trips_count"] == 1
    assert slc["soc_start"] == 80.0
    assert slc["soc_current"] == 65.0
    assert slc["real_cons_kwh_100"] == 17.0
    assert slc["avg_speed_kmh"] == 55.0
    assert slc["est_full_range_km"] == 453

    assert len(res["history"]) == 1
    h0 = res["history"][0]
    assert h0["charge_id"] == "c1"
    assert h0["km"] == 220.0
    assert h0["climate_kwh"] == 1.2
    assert h0["avg_speed_kmh"] == 62.9
    assert res["by_charge_id"]["c1"]["km"] == 220.0
    assert res["by_charge_id"]["c1"]["avg_speed_kmh"] == 62.9
    assert res["by_charge_id"]["c2"]["km"] == 55.0
    assert res["by_charge_id"]["c2"]["avg_speed_kmh"] == 55.0
    assert "c_tiny" not in res["by_charge_id"]


def test_compute_temperature_range_curve() -> None:
    trips = [
        {"km": 60.0, "consumption": 24.0, "ambientTempC": -3.0, "roadClassBreakdown": {"urban": 5, "rural": 10, "motorway": 45}},
        {"km": 50.0, "consumption": 22.0, "ambientTempC": 3.0, "roadClassBreakdown": {"urban": 5, "rural": 40, "motorway": 5}},
        {"km": 40.0, "consumption": 21.0, "ambientTempC": 4.0},
        {"km": 60.0, "consumption": 16.0, "ambientTempC": 19.0, "roadClassBreakdown": {"urban": 50, "rural": 10, "motorway": 0}},
        {"km": 50.0, "consumption": 15.5, "ambientTempC": 21.0},
    ]
    res = compute_temperature_range_curve(
        trips,
        battery_capacity_kwh=77.0,
        ref_urban=14.5,
        ref_rural=16.5,
        ref_motorway=22.9,
        outdoor_temp_c=2.5,
    )
    assert res["is_learned"] is True
    assert res["current_temp_band"] == "cold"
    assert res["current_temp_cons_kwh_100"] is not None
    assert res["winter_vs_summer_pct"] > 0
    assert res["learned_road_cons"]["urban"] == 16.0
    assert res["learned_road_cons"]["rural"] == 22.0
    assert res["learned_road_cons"]["motorway"] == 24.0


def test_compute_battery_hygiene_dwell_and_gap_filter() -> None:
    t0 = 1_790_000_000.0
    charges = [
        {"ts": t0, "endTs": t0 + 3600, "type": "AC", "kwh": 30.0, "socStart": 30, "socEnd": 70},
        {"ts": t0 + 86400, "endTs": t0 + 86400 + 1800, "type": "DC", "kwh": 10.0, "socStart": 70, "socEnd": 95},
    ]
    # Huge >14d gap should be ignored
    trips = [
        {"ts": t0 + 86400 + 3600, "duration": 20, "socStart": 95, "socEnd": 85},
        {"ts": t0 + 86400 * 30, "duration": 20, "socStart": 85, "socEnd": 75},
    ]
    res = compute_battery_hygiene(charges, trips, current_soc=75.0, now_ts=t0 + 86400 * 31)
    assert res["has_data"] is True
    assert res["optimal_pct"] > 0
    assert res["charges_over_90"] == 1
    assert res["ac_share_pct"] == 75
    assert res["dc_share_pct"] == 25
    assert 20 <= res["hygiene_score"] <= 100


def test_compute_recurring_routes_gps_and_seasons() -> None:
    trips = [
        {"km": 15.0, "consumption": 15.2, "duration": 22, "ambientTempC": 20.0, "date": "2026-07-01", "from": "Home", "to": "Office", "startLat": 48.8500, "startLon": 9.1800, "endLat": 48.9000, "endLon": 9.2100},
        {"km": 15.1, "consumption": 16.0, "duration": 24, "ambientTempC": 18.0, "date": "2026-07-10", "from": "Home", "to": "Office", "startLat": 48.8505, "startLon": 9.1802, "endLat": 48.9003, "endLon": 9.2101},
        {"km": 14.9, "consumption": 20.4, "duration": 26, "ambientTempC": 2.0, "date": "2026-12-05", "from": "Home", "to": "Office", "startLat": 48.8502, "startLon": 9.1804, "endLat": 48.9001, "endLon": 9.2099},
        # Isolated trip (<3) should not appear
        {"km": 12.0, "consumption": 18.0, "duration": 18, "ambientTempC": 10.0, "date": "2026-10-01", "from": "Home", "to": "Mall", "startLat": 48.8500, "startLon": 9.1800, "endLat": 48.9500, "endLon": 9.3500},
    ]
    routes = compute_recurring_routes(trips)
    assert len(routes) == 1
    r = routes[0]
    assert r["label"] == "Home → Office"
    assert r["count"] == 3
    assert r["summer_cons"] == 15.6
    assert r["winter_cons"] == 20.4
    assert r["season_delta_pct"] == 31


def test_compute_charge_cycles_merges_short_gap_and_minor_topups() -> None:
    base = 1_796_100_000_000  # ms (Dec 2026)
    charges = [
        # Three fragmented charges on 01.12. separated by 3 km and 33 km (< 40 km, <= 36 h)
        {"id": "a1", "ts": base, "endTs": base + 1_800_000, "date": "2026-12-01", "time": "09:00", "type": "AC", "kwh": 12.0, "socStart": 50, "socEnd": 65},
        {"id": "a2", "ts": base + 10_800_000, "endTs": base + 12_600_000, "date": "2026-12-01", "time": "12:00", "type": "AC", "kwh": 10.0, "socStart": 63, "socEnd": 76},
        {"id": "a3", "ts": base + 25_200_000, "endTs": base + 27_000_000, "date": "2026-12-01", "time": "16:00", "type": "DC", "kwh": 15.0, "socStart": 66, "socEnd": 85},
        # Next real cycle on 06.12. after 107 km -> new episode
        {"id": "b1", "ts": base + 5 * 86_400_000, "endTs": base + 5 * 86_400_000 + 3_600_000, "date": "2026-12-06", "time": "10:00", "type": "AC", "kwh": 30.0, "socStart": 40, "socEnd": 79},
        # Minor 5 kWh top-up 2 days later after 60 km -> merged into b1 episode without splitting
        {"id": "b2_minor", "ts": base + 7 * 86_400_000, "endTs": base + 7 * 86_400_000 + 1_800_000, "date": "2026-12-08", "time": "14:00", "type": "AC", "kwh": 5.0, "socStart": 58, "socEnd": 65},
        # Next major cycle on 12.12.
        {"id": "c1", "ts": base + 11 * 86_400_000, "endTs": base + 11 * 86_400_000 + 3_600_000, "date": "2026-12-12", "time": "10:00", "type": "AC", "kwh": 40.0, "socStart": 30, "socEnd": 82},
    ]
    trips = [
        {"ts": base + 5_400_000, "km": 3.0, "kwh": 0.64, "duration": 6.0, "ambientTempC": 4.0},
        {"ts": base + 18_000_000, "km": 33.0, "kwh": 5.94, "duration": 36.0, "ambientTempC": 4.0},
        {"ts": base + 2 * 86_400_000, "km": 107.0, "kwh": 24.93, "duration": 78.0, "ambientTempC": 3.0},
        {"ts": base + 6 * 86_400_000, "km": 60.0, "kwh": 12.0, "avgSpeedKmh": 60.0, "ambientTempC": 5.0},
        {"ts": base + 9 * 86_400_000, "km": 50.0, "kwh": 10.5, "duration": 60.0, "ambientTempC": 4.0},
    ]
    res = compute_charge_cycles(
        charges,
        trips,
        current_soc=80.0,
        battery_capacity_kwh=77.0,
        now_ts=base + 12 * 86_400_000,
    )
    hist = res["history"]
    assert len(hist) == 2

    # Sorted newest first: b1+b2_minor episode, then a1+a2+a3 episode
    ep_b = hist[0]
    assert ep_b["charge_id"] == "b2_minor"
    assert ep_b["charge_count"] == 2
    assert ep_b["km"] == 110.0
    assert ep_b["avg_speed_kmh"] == 55.0
    assert ep_b["charged_kwh"] == 35.0

    ep_a = hist[1]
    assert ep_a["charge_id"] == "a3"
    assert ep_a["charge_count"] == 3
    assert ep_a["charge_type"] == "DC"
    assert ep_a["km"] == 143.0
    assert ep_a["avg_speed_kmh"] == 71.5
    assert ep_a["charged_kwh"] == 37.0
    assert ep_a["date"] == "2026-12-01"

    assert res["by_charge_id"]["a3"]["km"] == 143.0
    assert "a1" not in res["by_charge_id"]
    assert "a2" not in res["by_charge_id"]
    assert res["by_charge_id"]["b2_minor"]["km"] == 110.0
    assert "b1" not in res["by_charge_id"]
    assert res["since_last_charge"]["charge_id"] == "c1"
    assert res["since_last_charge"]["charge_count"] == 1
