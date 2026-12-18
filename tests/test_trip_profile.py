"""Unit tests for trip profile reconstruction, elevation coupling, and edge cases."""
from __future__ import annotations

from logic.trip_profile import build_trip_profile_from_nodes, extract_nodes_from_stored_profile


def test_build_trip_profile_rejects_short_and_missing_soc() -> None:
    nodes = [{"ts": 1000.0, "km": 100.0, "soc": 80.0}, {"ts": 1060.0, "km": 100.2, "soc": 80.0}]
    assert build_trip_profile_from_nodes(
        nodes, 1000.0, 100.0, None,
        battery_capacity_kwh=77.0, vehicle_weight_kg=2000.0,
        has_native_decimals=False, learned_cons_kwh_100=18.0,
    ) == []
    assert build_trip_profile_from_nodes(
        nodes, 1000.0, 100.0, 80.0,
        battery_capacity_kwh=77.0, vehicle_weight_kg=2000.0,
        has_native_decimals=False, learned_cons_kwh_100=18.0, total_km=0.2,
    ) == []


def test_build_trip_profile_conserves_energy_and_handles_elevation() -> None:
    nodes = [
        {"ts": 1_700_000_000.0, "km": 1000.0, "soc": 80.0},
        {"ts": 1_700_000_900.0, "km": 1020.0, "soc": 75.0},
        {"ts": 1_700_001_800.0, "km": 1040.0, "soc": 70.0},
    ]
    elev = [
        {"km": 0.0, "m": 250.0},
        {"km": 20.0, "m": 550.0},  # uphill climb
        {"km": 40.0, "m": 250.0},  # downhill regen
    ]
    prof = build_trip_profile_from_nodes(
        nodes,
        1_700_000_000.0,
        1000.0,
        80.0,
        total_km=40.0,
        end_ts=1_700_001_800.0,
        end_soc=70.0,
        trip_cons=19.25,
        elevation_profile=elev,
        battery_capacity_kwh=77.0,
        vehicle_weight_kg=2100.0,
        has_native_decimals=True,
        learned_cons_kwh_100=18.0,
        format_hhmm=lambda _: "12:00",
    )
    assert len(prof) >= 8
    assert prof[0]["kmMark"] == 0.0
    assert prof[0]["socSub"] == 80.0
    assert prof[-1]["kmMark"] == 40.0
    assert prof[-1]["socSub"] == 70.0
    # Uphill half should show noticeably higher consumption than downhill regen half
    uphill_max = max(p["consKwh100"] for p in prof if 2.0 <= p["kmMark"] <= 20.0)
    downhill_min = min(p["consKwh100"] for p in prof if 22.0 <= p["kmMark"] <= 38.0)
    assert uphill_max > downhill_min


def test_extract_nodes_from_stored_profile_edge_cases() -> None:
    assert extract_nodes_from_stored_profile({}, battery_capacity_kwh=77.0, learned_cons_kwh_100=18.0) is None
    res = extract_nodes_from_stored_profile(
        {"ts": 1_700_000_000_000, "km": 12.0, "duration": 15, "consumption": 18.0},
        battery_capacity_kwh=77.0,
        learned_cons_kwh_100=18.0,
    )
    assert res is not None
    nodes, _s_ts, _s_km, s0, _e_ts, s1 = res
    assert len(nodes) == 2
    assert s0 == 50.0
    assert s1 < 50.0
