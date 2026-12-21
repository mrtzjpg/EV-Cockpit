"""Unit tests for Smart Charge Planner, AC power advisor, and overnight max-2-pause logic."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from logic.charging_planner import (
    build_smart_charge_plan,
    compute_next_departure_dt,
    resolve_effective_planner_target_soc,
    sanitize_runtime_timers,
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


def test_continuous_exposes_no_pause_reason_when_gap_too_small() -> None:
    tz = timezone(timedelta(hours=1))
    kw = _base_plan_kwargs()
    # User's live scenario: net vehicle BMS power (4.1 kW), 51% -> 80% = 22.33 kWh (~5h 27m -> 04:58)
    kw["local_now"] = datetime(2026, 12, 20, 23, 31, tzinfo=tz)
    kw["dep_dt"] = datetime(2026, 12, 21, 6, 0, tzinfo=tz)
    kw["soc"] = 51.0
    kw["target_soc"] = 80.0
    kw["battery_capacity_kwh"] = 77.0
    kw["ref_kw"] = 4.1
    kw["ref_kw_is_gross"] = False
    kw["raw_min_soc"] = 40
    kw["pause_dep_key"] = "2026-12-21 06:00"
    plan_net = build_smart_charge_plan(**kw)
    assert plan_net["phase"] == "paused_waiting"
    assert plan_net["endTime"] == "05:48"
    assert plan_net["idleGapMin"] >= 45

    # Tighter window with net power: 22:00 -> 06:00, 40% -> 80% (30.8 / 4.2 = 7h 20m -> 05:20, gap = 28m < 45m)
    kw["local_now"] = datetime(2026, 12, 20, 22, 0, tzinfo=tz)
    kw["soc"] = 40.0
    kw["ref_kw"] = 4.2
    plan = build_smart_charge_plan(**kw)
    assert plan["phase"] == "continuous"
    assert plan["noPauseReason"] == "gap_too_small"
    assert plan["endTime"] == "05:20"
    assert plan["idleGapMin"] < 45
    assert plan["minPauseGapMin"] == 45

    # Home wallbox gross meter still applies AC loss factor (< 1.0)
    kw["ref_kw_is_gross"] = True
    plan_gross = build_smart_charge_plan(**kw)
    assert plan_gross["durMin"] > plan["durMin"]

    kw["ref_kw_is_gross"] = False
    kw["pause_mode"] = "off"
    assert build_smart_charge_plan(**kw)["noPauseReason"] == "mode_continuous"

    kw["pause_mode"] = "auto"
    kw["pause_count"] = 2
    assert build_smart_charge_plan(**kw)["noPauseReason"] == "max_pauses_reached"


def test_sanitize_runtime_timers_persists_active_and_drops_expired() -> None:
    now_ts = 1_800_000_000.0
    active = sanitize_runtime_timers(
        {
            "planner_pause_dep_key": "2026-12-21 06:00",
            "planner_pause_count": 1,
            "planner_active_pause_until_ts": now_ts + 1800.0,
            "planner_active_pause_ref_kw": 4.2,
            "last_climate_timer_key": "2026-12-21 05:45",
            "unlocked_since_ts": now_ts - 120.0,
            "unlocked_alert_sent": True,
        },
        now_ts,
    )
    assert active["planner_pause_count"] == 1
    assert active["planner_active_pause_until_ts"] == now_ts + 1800.0
    assert active["planner_active_pause_ref_kw"] == 4.2
    assert active["last_climate_timer_key"] == "2026-12-21 05:45"
    assert active["unlocked_since_ts"] == now_ts - 120.0
    assert active["unlocked_alert_sent"] is True

    expired = sanitize_runtime_timers(
        {
            "planner_pause_count": 5,
            "planner_active_pause_until_ts": now_ts - 10.0,
            "planner_active_pause_ref_kw": 4.2,
            "smart_charge_paused_for_ts": now_ts - 5.0,
            "unlocked_since_ts": now_ts - 90_000.0,
            "unlocked_alert_sent": True,
        },
        now_ts,
    )
    assert expired["planner_pause_count"] == 2
    assert expired["planner_active_pause_until_ts"] == 0.0
    assert expired["planner_active_pause_ref_kw"] == 0.0
    assert expired["smart_charge_paused_for_ts"] == 0.0
    assert expired["unlocked_since_ts"] is None
    assert expired["unlocked_alert_sent"] is False
