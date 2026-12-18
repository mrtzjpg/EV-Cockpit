"""Unit tests for climate state detection, departure scheduling, and delayed SoC settlement."""
from __future__ import annotations

from datetime import UTC, datetime

from logic.climate_scheduler import (
    compute_climate_soc_settlement,
    evaluate_climate_timer_trigger,
    is_climate_state_active,
)


def test_is_climate_state_active_handles_variants_and_attrs() -> None:
    assert is_climate_state_active("on") is True
    assert is_climate_state_active("preconditioning") is True
    assert is_climate_state_active("heating") is True
    assert is_climate_state_active("off", {"hvac_action": "heating"}) is True
    assert is_climate_state_active("off", {"remoteStartStatus": "1"}) is True
    assert is_climate_state_active("off", {"hvac_action": "idle"}) is False


def test_standalone_timer_not_shadowed_by_charge_sync() -> None:
    now = datetime(2026, 12, 18, 6, 10, tzinfo=UTC)
    # Charge planner sync targets 08:00 (not in 30m window yet), standalone targets 06:30 (in window)
    charge_dep = datetime(2026, 12, 18, 8, 0, tzinfo=UTC)
    trig, src, dep_dt, key = evaluate_climate_timer_trigger(
        now_local=now,
        lead_minutes=30,
        standalone_active=True,
        standalone_time_str="06:30:00",
        charge_sync_dep=charge_dep,
        last_fired_key="",
    )
    assert trig is True
    assert src == "standalone"
    assert dep_dt == datetime(2026, 12, 18, 6, 30, tzinfo=UTC)
    assert key == "standalone:2026-12-18 06:30"


def test_same_day_reschedule_and_midnight_rollover() -> None:
    # Already fired at 06:30, now rescheduled for 17:00 on the same day -> must fire again
    now_afternoon = datetime(2026, 12, 18, 16, 45, tzinfo=UTC)
    trig, src, _, new_key = evaluate_climate_timer_trigger(
        now_local=now_afternoon,
        lead_minutes=30,
        standalone_active=True,
        standalone_time_str="17:00:00",
        charge_sync_dep=None,
        last_fired_key="standalone:2026-12-18 06:30",
    )
    assert trig is True
    assert src == "standalone"
    assert new_key == "standalone:2026-12-18 17:00"

    # Midnight wrap: 23:45 for a 00:15 departure tomorrow
    now_night = datetime(2026, 12, 18, 23, 45, tzinfo=UTC)
    trig_mid, _, dep_mid, mid_key = evaluate_climate_timer_trigger(
        now_local=now_night,
        lead_minutes=30,
        standalone_active=True,
        standalone_time_str="00:15:00",
        charge_sync_dep=None,
        last_fired_key="",
    )
    assert trig_mid is True
    assert dep_mid == datetime(2026, 12, 19, 0, 15, tzinfo=UTC)
    assert mid_key == "standalone:2026-12-19 00:15"


def test_delayed_climate_soc_settlement_deducts_from_standby() -> None:
    end_ts = 1_700_000_600.0
    session = {
        "ts": int((end_ts - 600) * 1000),
        "endTs": int(end_ts * 1000),
        "duration": 10,
        "socStart": 70.0,
        "socEnd": 70.0,
        "socDrop": 0.6,
        "kwh": 0.5,
        "estimated": True,
        "gridPowered": False,
    }
    res = compute_climate_soc_settlement(session, new_soc=68.0, battery_capacity_kwh=77.0, now_ts=end_ts + 240.0)
    assert res is not None
    upd, extra_drop, extra_kwh = res
    assert upd == {"socEnd": 68.0, "socDrop": 2.0, "kwh": 1.54, "estimated": False}
    assert extra_drop == 1.4
    assert extra_kwh == 1.04
