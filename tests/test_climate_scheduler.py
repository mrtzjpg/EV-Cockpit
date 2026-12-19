"""Unit tests for climate state detection, departure scheduling, and delayed SoC settlement."""
from __future__ import annotations

from datetime import UTC, datetime

from logic.climate_scheduler import (
    compute_climate_soc_settlement,
    compute_overlapping_climate_drain,
    evaluate_climate_timer_trigger,
    extract_climate_sessions_from_history_points,
    is_climate_state_active,
    merge_extracted_climate_sessions,
    score_climate_status_candidate,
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


def _fmt_utc(ts: float) -> tuple[str, str]:
    dt = datetime.fromtimestamp(ts, tz=UTC)
    return (dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M"))


def test_history_extract_delayed_post_climate_soc_drop() -> None:
    t0 = 1_700_000_000.0
    clim_pts = [{"ts": t0, "state": "on"}, {"ts": t0 + 600, "state": "off"}]
    # SoC drop 70 -> 68 arrives 6 min AFTER climate turned off
    soc_pts = [
        {"ts": t0 - 60, "val": 70.0},
        {"ts": t0 + 600, "val": 70.0},
        {"ts": t0 + 960, "val": 68.0},
    ]
    res = extract_climate_sessions_from_history_points(
        clim_pts, soc_pts, [], [], battery_capacity_kwh=77.0, format_local_dt=_fmt_utc
    )
    assert len(res) == 1
    assert res[0]["socDrop"] == 2.0
    assert res[0]["kwh"] == 1.54
    assert res[0]["estimated"] is False


def test_history_extract_momentary_fordpass_pulse_with_soc_drop() -> None:
    t0 = 1_700_000_000.0
    clim_pts = [{"ts": t0, "state": "on"}, {"ts": t0 + 12, "state": "off"}]
    soc_pts = [
        {"ts": t0 - 60, "val": 70.0},
        {"ts": t0 + 600, "val": 68.0},
    ]
    res = extract_climate_sessions_from_history_points(
        clim_pts, soc_pts, [], [], battery_capacity_kwh=77.0, format_local_dt=_fmt_utc
    )
    assert len(res) == 1
    assert res[0]["socDrop"] == 2.0
    assert res[0]["kwh"] == 1.54
    assert res[0]["estimated"] is False


def test_history_extract_momentary_pulse_without_drop_ignored() -> None:
    t0 = 1_700_000_000.0
    clim_pts = [{"ts": t0, "state": "on"}, {"ts": t0 + 12, "state": "off"}]
    soc_pts = [{"ts": t0 - 60, "val": 70.0}, {"ts": t0 + 600, "val": 70.0}]
    res = extract_climate_sessions_from_history_points(
        clim_pts, soc_pts, [], [], battery_capacity_kwh=77.0, format_local_dt=_fmt_utc
    )
    assert res == []


def test_history_extract_settle_clamped_before_driving() -> None:
    t0 = 1_700_000_000.0
    clim_pts = [{"ts": t0, "state": "on"}, {"ts": t0 + 600, "state": "off"}]
    # Car drives 2 min after climate ends; odometer moves +10 km and SoC drops 4% during drive
    odo_pts = [{"ts": t0 - 60, "val": 1000.0}, {"ts": t0 + 720, "val": 1010.0}]
    soc_pts = [
        {"ts": t0 - 60, "val": 70.0},
        {"ts": t0 + 600, "val": 69.0},
        {"ts": t0 + 730, "val": 65.0},
    ]
    res = extract_climate_sessions_from_history_points(
        clim_pts, soc_pts, odo_pts, [], battery_capacity_kwh=77.0, format_local_dt=_fmt_utc
    )
    assert len(res) == 1
    assert res[0]["socDrop"] == 1.0
    assert res[0]["kwh"] == 0.77


def test_compute_overlapping_climate_drain() -> None:
    sessions = [
        {"ts": 1_700_001_000_000, "endTs": 1_700_001_600_000, "socDrop": 2.0, "kwh": 1.54, "gridPowered": False},
        {"ts": 1_700_002_000_000, "endTs": 1_700_002_600_000, "socDrop": 1.0, "kwh": 0.77, "gridPowered": True},
        {"ts": 1_700_003_000_000, "endTs": 1_700_003_600_000, "socDrop": 1.0, "kwh": 0.77, "gridPowered": False},
    ]
    drop, kwh = compute_overlapping_climate_drain(sessions, 1_700_000_500.0, 1_700_004_000.0)
    assert drop == 3.0
    assert kwh == 2.31


def test_score_climate_status_candidate_cross_brand() -> None:
    assert score_climate_status_candidate("sensor", "sensor.fordpass_wf0spbef2srs37923_remotestartstatus rc: fernstart") >= 12
    assert score_climate_status_candidate("sensor", "sensor.enyaq_climatisation_state") >= 12
    assert score_climate_status_candidate("binary_sensor", "binary_sensor.ioniq5_air_conditioner") >= 10
    assert score_climate_status_candidate("switch", "switch.fordpass_wf0spbef2srs37923_ignition rc: start") == 0
    assert score_climate_status_candidate("sensor", "sensor.fordpass_wf0spbef2srs37923_ignitionstatus") == 0
    assert score_climate_status_candidate("sensor", "sensor.fordpass_wf0spbef2srs37923_remotestartcountdown") == 0
    assert score_climate_status_candidate("sensor", "sensor.car_climate_temp") == 0


def test_history_extract_fordpass_two_remote_start_runs_deducted_from_standby() -> None:
    d1_start = 1_797_485_726.0
    d2_start = 1_797_571_229.0
    clim_pts = [
        {"ts": d1_start, "state": "Active"},
        {"ts": d1_start + 1797.0, "state": "Inactive"},
        {"ts": d2_start, "state": "Active"},
        {"ts": d2_start + 1795.0, "state": "Inactive"},
    ]
    # Cloud SoC drops 1% ~20 min after each 30-min Active->Inactive run while still parked
    soc_pts = [
        {"ts": d1_start - 3600.0, "val": 70.0},
        {"ts": d1_start + 3000.0, "val": 69.0},
        {"ts": d2_start + 3000.0, "val": 68.0},
    ]
    res = extract_climate_sessions_from_history_points(
        clim_pts, soc_pts, [], [], battery_capacity_kwh=77.0, format_local_dt=_fmt_utc
    )
    assert len(res) == 2
    assert all(r["estimated"] is False for r in res)
    drop, kwh = compute_overlapping_climate_drain(res, d1_start - 3600.0, d2_start + 7200.0)
    assert drop == 2.0
    assert kwh == 1.54


def test_merge_extracted_climate_sessions_prefers_primary_and_keeps_distinct() -> None:
    primary = [{"ts": 1_700_001_000_000, "socDrop": 1.5, "kwh": 1.16, "estimated": False}]
    secondary = [
        {"ts": 1_700_001_120_000, "socDrop": 0.5, "kwh": 0.39, "estimated": True},
        {"ts": 1_700_010_000_000, "socDrop": 1.0, "kwh": 0.77, "estimated": False},
    ]
    merged = merge_extracted_climate_sessions(primary, secondary)
    assert len(merged) == 2
    assert [m["ts"] for m in merged] == [1_700_010_000_000, 1_700_001_000_000]
    assert merged[1]["socDrop"] == 1.5
