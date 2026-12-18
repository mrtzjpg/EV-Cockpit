"""Unit tests for Smart Charge Planner, AC power advisor, and overnight max-2-pause logic."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from logic.charging_planner import (
    build_smart_charge_plan,
    compute_next_departure_dt,
    resolve_effective_planner_target_soc,
    select_ac_charge_ref_kw,
)


def _base_plan_kwargs() -> dict:
    tz = timezone(timedelta(hours=1))
    now = datetime(2026, 12, 14, 21, 0, tzinfo=tz)
    dep = datetime(2026, 12, 15, 7, 0, tzinfo=tz)
    return {
        "local_now": now,
        "dep_dt": dep,
        "soc": 40.0,
        "target_soc": 80.0,
        "battery_capacity_kwh": 77.0,
        "at_home": False,
        "plugged": True,
        "charging": True,
        "has_plug_telemetry": True,
        "timer_on": True,
        "smart_on": False,
        "ac_efficiency": 0.90,
        "pause_mode": "auto",
        "manual_override": False,
        "climate_control_supported": True,
        "sync_climate": True,
        "climate_lead_minutes": 15,
        "idle_limit_h": 4.0,
        "ref_kw": 11.0,
        "pause_dep_key": "2026-12-15 07:00",
        "pause_count": 0,
        "active_pause_until_ts": 0.0,
        "resume_soc": None,
        "resume_ts": 0.0,
        "phase1_done_for_dep": "",
        "raw_min_soc": 55,
        "cur_price": None,
        "tariff_slots": [],
        "reduced_ac_supported": True,
        "reduced_ac_active": False,
        "pause_supported": True,
        "ts_to_local_dt": lambda ts_s: datetime.fromtimestamp(ts_s, tz=tz),
    }


def test_public_charger_advises_55kw_and_phase1_reserve() -> None:
    plan = build_smart_charge_plan(**_base_plan_kwargs())
    assert plan["recommendedKw"] == 5.5
    assert plan["powerReason"] in ("public_stretch", "public_stretch_partial")
    assert plan["phase"] == "phase1_reserve"
    assert plan["phase1StopSoc"] == 55
    assert plan["climateSyncActive"] is True
    assert plan["climateStartTime"] == "06:45"


def test_second_pause_targets_halfway_remaining_soc_and_stops_at_max_2() -> None:
    kw = _base_plan_kwargs()
    kw["soc"] = 56.0
    kw["pause_count"] = 1
    kw["resume_soc"] = 55.0
    kw["resume_ts"] = kw["local_now"].timestamp() - 400.0
    plan_mid = build_smart_charge_plan(**kw)
    # Halfway between 55 and 80 = 67.5 -> 68
    assert plan_mid["nextPauseSoc"] == 68
    assert plan_mid["phase"] == "phase2_charging"

    kw["soc"] = 68.0
    plan_ready = build_smart_charge_plan(**kw)
    assert plan_ready["phase"] == "paused_waiting"

    # At pause_count >= 2, no further pauses are scheduled
    kw["pause_count"] = 2
    plan_final = build_smart_charge_plan(**kw)
    assert plan_final["phase"] == "phase2_charging"


def test_planner_edge_cases_done_waiting_plug_and_target_resolution() -> None:
    assert resolve_effective_planner_target_soc(ha_limit_active=True, ha_limit=85.0, vehicle_limit=80.0) == 85.0
    assert resolve_effective_planner_target_soc(ha_limit_active=False, ha_limit=None, vehicle_limit=None) == 80.0

    kw = _base_plan_kwargs()
    kw["soc"] = 80.0
    assert build_smart_charge_plan(**kw)["phase"] == "done"

    kw["soc"] = 30.0
    kw["plugged"] = False
    kw["charging"] = False
    assert build_smart_charge_plan(**kw)["phase"] == "waiting_plug"

    assert select_ac_charge_ref_kw(
        now_ts=1000.0, pause_until_ts=2000.0, pause_ref_kw=5.5, is_charging=False,
        wb_kw=None, live_kw=0.0, ac_kw_samples=[], reduced_ac_active=None, saved_ac_kw=None, saved_any_kw=None,
    ) == 5.5

    tz = timezone(timedelta(hours=1))
    fri_evening = datetime(2026, 12, 11, 22, 0, tzinfo=tz)  # Friday
    sat_morning = datetime(2026, 12, 11, 7, 0, tzinfo=tz)
    nxt = compute_next_departure_dt(
        fri_evening, sat_morning, last_charge_timer_day="", is_charging=False,
        timer_active=True, soc=40.0, target_soc=80.0, repeat_mode="weekdays",
    )
    assert nxt is not None and nxt.weekday() == 0  # Rolled forward to Monday
