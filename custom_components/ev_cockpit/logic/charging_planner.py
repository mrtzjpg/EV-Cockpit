"""Pure smart charge planner, AC power advisor & overnight max-2-pause math (no HA dependencies)."""
from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from . import safe_float
from .cost_ledger import avg_window_price, find_cheapest_window_in_slots

PAUSE_MIN_GAP_SEC = 2700.0


def _default_ts_to_local(ts_sec: float) -> datetime:
    return datetime.fromtimestamp(ts_sec, tz=UTC).astimezone()


def resolve_effective_planner_target_soc(
    *,
    ha_limit_active: bool,
    ha_limit: float | None,
    vehicle_limit: float | None,
) -> float:
    """Resolve active charge planner target SoC from HA limit or native vehicle limit."""
    if ha_limit_active:
        ha_lim = safe_float(ha_limit)
        if ha_lim is not None and 20.0 <= ha_lim <= 100.0:
            return float(ha_lim)
    veh_lim = safe_float(vehicle_limit)
    if veh_lim is not None and 20.0 <= veh_lim <= 100.0:
        return float(veh_lim)
    fallback = safe_float(ha_limit)
    return float(fallback if fallback is not None and 20.0 <= fallback <= 100.0 else 80.0)


def compute_next_departure_dt(
    local_now: datetime,
    dep_today: datetime | None,
    *,
    last_charge_timer_day: str,
    is_charging: bool,
    timer_active: bool,
    soc: float | None,
    target_soc: float,
    repeat_mode: str = "once",
) -> datetime | None:
    """Resolve next target departure datetime respecting weekday repeat rules and 60-min grace."""
    if dep_today is None:
        return None
    dep_dt = dep_today
    if dep_dt <= local_now:
        overdue_sec = (local_now - dep_dt).total_seconds()
        keep_today = (
            0.0 <= overdue_sec <= 3600.0
            and last_charge_timer_day != local_now.strftime("%Y-%m-%d")
            and (is_charging or timer_active)
            and soc is not None
            and soc < target_soc
        )
        if not keep_today:
            dep_dt = dep_dt + timedelta(days=1)

    if str(repeat_mode or "once") == "weekdays":
        while dep_dt.weekday() >= 5:
            dep_dt = dep_dt + timedelta(days=1)
    return dep_dt


def select_ac_charge_ref_kw(
    *,
    now_ts: float,
    pause_until_ts: float,
    pause_ref_kw: float,
    is_charging: bool,
    wb_kw: float | None,
    live_kw: float,
    ac_kw_samples: list[float],
    reduced_ac_active: bool | None,
    saved_ac_kw: float | None,
    saved_any_kw: float | None,
) -> float:
    """Select smoothed AC charging reference power (kW), holding active pause reference while paused."""
    if pause_until_ts > now_ts and 1.2 <= pause_ref_kw < 24.0:
        return round(pause_ref_kw, 1)

    if is_charging:
        cand_kw: float | None = None
        if wb_kw is not None and 1.2 <= wb_kw <= 22.5:
            cand_kw = float(wb_kw)
        elif 1.2 <= live_kw < 24.0:
            cand_kw = float(live_kw)
        if cand_kw is not None:
            if ac_kw_samples:
                prev_avg = sum(ac_kw_samples) / len(ac_kw_samples)
                if abs(cand_kw - prev_avg) > 2.5:
                    ac_kw_samples.clear()
            ac_kw_samples.append(cand_kw)
            if len(ac_kw_samples) > 8:
                del ac_kw_samples[:-8]
            return round(sum(ac_kw_samples) / len(ac_kw_samples), 1)

    if reduced_ac_active is True:
        return round(live_kw, 1) if (1.2 <= live_kw <= 7.0) else 5.5
    if wb_kw is not None and 1.2 <= wb_kw <= 22.5:
        return round(wb_kw, 1)
    if 1.2 <= live_kw < 24.0:
        return round(live_kw, 1)
    s_ac = safe_float(saved_ac_kw)
    if s_ac is not None and 1.2 <= s_ac <= 22.5:
        return round(s_ac, 1)
    s_any = safe_float(saved_any_kw)
    if s_any is not None and 1.2 <= s_any < 24.0:
        return round(s_any, 1)
    return 11.0


def build_smart_charge_plan(
    *,
    local_now: datetime,
    dep_dt: datetime,
    soc: float,
    target_soc: float,
    battery_capacity_kwh: float,
    at_home: bool,
    plugged: bool,
    charging: bool,
    has_plug_telemetry: bool,
    timer_on: bool,
    smart_on: bool,
    ac_efficiency: float,
    pause_mode: str,
    manual_override: bool,
    climate_control_supported: bool,
    sync_climate: bool,
    climate_lead_minutes: int,
    idle_limit_h: float,
    ref_kw: float,
    ref_kw_is_gross: bool = False,
    pause_dep_key: str,
    pause_count: int,
    active_pause_until_ts: float,
    resume_soc: float | None,
    resume_ts: float,
    phase1_done_for_dep: str,
    raw_min_soc: int,
    cur_price: float | None,
    tariff_slots: list[tuple[datetime, datetime, float]],
    reduced_ac_supported: bool,
    reduced_ac_active: bool | None,
    pause_supported: bool,
    retry_attempt: int = 0,
    retry_failed: bool = False,
    ts_to_local_dt: Callable[[float], datetime] | None = None,
) -> dict[str, Any]:
    """Compute Two-Phase schedule (max 2 pauses), AC power advice (5.5/11/22 kW) & tariff window."""
    now_ts = local_now.timestamp()
    cap_kwh = max(1.0, float(battery_capacity_kwh or 77.0))
    ac_eff = max(0.75, min(1.0, float(ac_efficiency or 0.90)))
    buf_sec = 720.0 + (900.0 if target_soc > 90.0 else 0.0)
    avail_sec = max(60.0, (dep_dt - local_now).total_seconds())
    kwh_needed = max(0.0, (target_soc - soc) / 100.0 * cap_kwh)

    def _dur_for_kw(kw_val: float) -> float:
        if kwh_needed <= 0.05:
            return 0.0
        eff = max(0.75, ac_eff - (0.03 if kw_val <= 6.5 else 0.0))
        return ((kwh_needed / eff) / max(1.2, kw_val)) * 3600.0 + buf_sec

    dur_55, dur_11, dur_22 = _dur_for_kw(5.5), _dur_for_kw(11.0), _dur_for_kw(22.0)
    p_mode = pause_mode if pause_mode in ("off", "auto", "public_stay") else "auto"

    climate_sync = bool(climate_control_supported and sync_climate and timer_on)
    climate_start_dt = (dep_dt - timedelta(minutes=climate_lead_minutes)) if climate_sync else None

    max_reach_11 = min(100.0, soc + ((max(0.0, avail_sec - buf_sec) / 3600.0 * 11.0 * ac_eff) / cap_kwh) * 100.0)
    if soc >= target_soc:
        rec_kw, power_reason = 11.0, "done"
    elif avail_sec < dur_11:
        rec_kw, power_reason = 22.0, "time_tight"
    elif (not at_home) or p_mode == "public_stay":
        if dur_11 < avail_sec - PAUSE_MIN_GAP_SEC and dur_55 <= avail_sec + 900.0:
            rec_kw, power_reason = 5.5, "public_stretch"
        elif dur_11 < avail_sec - PAUSE_MIN_GAP_SEC:
            rec_kw, power_reason = 5.5, "public_stretch_partial"
        else:
            rec_kw, power_reason = 11.0, "public_optimal"
    else:
        rec_kw = 11.0
        power_reason = "home_tariff" if smart_on else "home_efficiency"

    rec_dur_sec = dur_55 if rec_kw == 5.5 else (dur_22 if rec_kw == 22.0 else dur_11)
    idle_fee_warning = (not at_home) and (soc < target_soc) and (rec_dur_sec > float(idle_limit_h or 4.0) * 3600.0)

    eff_ref = max(0.75, ac_eff - (0.03 if ref_kw <= 6.5 else 0.0)) if ref_kw_is_gross else 1.0
    pure_total_sec = ((kwh_needed / eff_ref) / max(1.2, ref_kw)) * 3600.0 if kwh_needed > 0.05 else 0.0
    dur_total = pure_total_sec + buf_sec if kwh_needed > 0.05 else 0.0
    idle_gap_sec = avail_sec - dur_total

    dep_key = dep_dt.strftime("%Y-%m-%d %H:%M")
    same_dep = pause_dep_key == dep_key
    eff_pause_count = pause_count if same_dep else 0
    eff_pause_until = active_pause_until_ts if same_dep else 0.0
    eff_resume_soc = resume_soc if same_dep else None
    eff_resume_ts = resume_ts if same_dep else 0.0
    pause_locked = (
        not manual_override
        and eff_pause_until > (now_ts + 60.0)
        and p_mode != "off"
        and soc < target_soc
        and not (has_plug_telemetry and not plugged and not charging)
    )

    pause2_target_soc: float | None = None
    if not manual_override and eff_pause_count == 1 and not pause_locked and p_mode != "off" and soc < target_soc:
        base_soc = float(eff_resume_soc) if eff_resume_soc is not None else float(soc)
        if (target_soc - base_soc) >= 6.0 and (target_soc - soc) >= 4.0:
            pause2_target_soc = min(target_soc - 3.0, base_soc + (target_soc - base_soc) / 2.0)

    min_soc = max(0, min(int(target_soc) - 5, int(raw_min_soc or 0))) if (int(raw_min_soc or 0) > 0 and target_soc >= 25) else 0
    phase1_stop_soc = soc
    if not manual_override and eff_pause_count == 0 and soc < target_soc and p_mode != "off" and idle_gap_sec > PAUSE_MIN_GAP_SEC:
        if min_soc > 0 and soc < min_soc and phase1_done_for_dep != dep_key:
            phase1_stop_soc = float(min_soc)
        elif p_mode == "public_stay" and min_soc == 0 and (target_soc - soc) >= 15.0 and phase1_done_for_dep != dep_key:
            phase1_stop_soc = float(min(int(target_soc) - 10, max(int(round(soc + 10)), int(round((soc + target_soc) / 2.0)))))

    phase1_kwh = max(0.0, (phase1_stop_soc - soc) / 100.0 * cap_kwh)
    phase1_dur_sec = ((phase1_kwh / eff_ref) / max(1.2, ref_kw)) * 3600.0 if phase1_kwh > 0.15 else 0.0
    phase1_end = local_now + timedelta(seconds=phase1_dur_sec)

    phase2_kwh = max(0.0, (target_soc - phase1_stop_soc) / 100.0 * cap_kwh)
    phase2_pure_sec = ((phase2_kwh / eff_ref) / max(1.2, ref_kw)) * 3600.0 if phase2_kwh > 0.05 else 0.0
    phase2_dur_sec = phase2_pure_sec + buf_sec if phase2_kwh > 0.05 else 0.0

    late_start = max(phase1_end, dep_dt - timedelta(seconds=phase2_dur_sec))
    phase2_start = late_start
    best_avg_price: float | None = None
    est_savings = 0.0

    pause2_ready = (
        eff_pause_count == 1
        and pause2_target_soc is not None
        and soc >= pause2_target_soc - 0.1
        and (now_ts - eff_resume_ts) >= 300.0
        and idle_gap_sec > PAUSE_MIN_GAP_SEC
    )
    allow_pause_plan = (
        not manual_override
        and p_mode != "off"
        and soc < target_soc
        and idle_gap_sec > PAUSE_MIN_GAP_SEC
        and phase2_dur_sec > 60.0
        and ((eff_pause_count == 0) or pause2_ready)
    )

    to_local = ts_to_local_dt or _default_ts_to_local
    if pause_locked:
        phase2_start = to_local(eff_pause_until)
        if at_home and smart_on and tariff_slots:
            locked_avg = avg_window_price(tariff_slots, phase2_start, phase2_dur_sec)
            if locked_avg is not None:
                best_avg_price = round(locked_avg, 4)
                if cur_price is not None:
                    est_savings = round(max(0.0, (cur_price - best_avg_price) * (phase2_kwh / eff_ref)), 2)
    elif allow_pause_plan:
        if at_home and smart_on and tariff_slots:
            best = find_cheapest_window_in_slots(tariff_slots, phase1_end, dep_dt, phase2_dur_sec)
            if best is not None:
                cheap_start, cheap_avg = best
                late_avg = avg_window_price(tariff_slots, late_start, phase2_dur_sec)
                if late_avg is not None and (late_avg - cheap_avg) <= 0.015:
                    phase2_start, best_avg_price = late_start, round(late_avg, 4)
                else:
                    phase2_start, best_avg_price = cheap_start, round(cheap_avg, 4)
                if cur_price is not None and best_avg_price is not None:
                    est_savings = round(max(0.0, (cur_price - best_avg_price) * (phase2_kwh / eff_ref)), 2)
        else:
            phase2_start = late_start
    else:
        phase2_start = local_now

    phase2_end = phase2_start + timedelta(seconds=phase2_pure_sec)

    if soc >= target_soc:
        phase = "done"
    elif has_plug_telemetry and not plugged and not charging:
        phase = "waiting_plug"
    elif manual_override:
        phase = "continuous"
        phase2_start, phase2_end = local_now, local_now + timedelta(seconds=pure_total_sec)
    elif pause_locked:
        phase = "paused_waiting"
    elif eff_pause_count >= 2 or p_mode == "off":
        phase = "phase2_charging" if eff_pause_count >= 1 else "continuous"
        phase2_start, phase2_end = local_now, local_now + timedelta(seconds=pure_total_sec)
    elif eff_pause_count == 1:
        if pause2_ready and phase2_start > (local_now + timedelta(minutes=2)):
            phase = "paused_waiting"
        else:
            phase = "phase2_charging"
            phase2_start, phase2_end = local_now, local_now + timedelta(seconds=pure_total_sec)
    elif idle_gap_sec <= PAUSE_MIN_GAP_SEC:
        phase = "continuous"
        phase2_start, phase2_end = local_now, local_now + timedelta(seconds=pure_total_sec)
    elif soc < phase1_stop_soc - 0.2 and phase1_dur_sec > 60.0:
        phase = "phase1_reserve"
    elif phase2_start > (local_now + timedelta(minutes=2)):
        phase = "paused_waiting"
    else:
        phase = "phase2_charging"

    late_min = max(0, round((phase2_end - dep_dt).total_seconds() / 60.0)) if soc < target_soc else 0
    idle_gap_min = max(0, round(idle_gap_sec / 60.0))
    min_pause_gap_min = round(PAUSE_MIN_GAP_SEC / 60.0)
    if phase in ("done", "waiting_plug", "paused_waiting", "phase1_reserve"):
        no_pause_reason = ""
    elif manual_override:
        no_pause_reason = "manual_override"
    elif p_mode == "off":
        no_pause_reason = "mode_continuous"
    elif eff_pause_count >= 2:
        no_pause_reason = "max_pauses_reached"
    elif idle_gap_sec <= PAUSE_MIN_GAP_SEC:
        no_pause_reason = "gap_too_small"
    else:
        no_pause_reason = ""

    reachable_soc_at_dep = min(
        target_soc,
        soc + ((max(0.0, avail_sec - buf_sec) / 3600.0 * ref_kw * eff_ref) / cap_kwh) * 100.0,
    )
    stretch_target_soc = (
        min(100, int(round(target_soc)) + 10)
        if (not at_home and soc < target_soc and idle_gap_sec > PAUSE_MIN_GAP_SEC and target_soc <= 90.0)
        else None
    )

    return {
        "phase": phase, "depKey": dep_key, "atHome": at_home, "plugged": plugged, "charging": charging,
        "depTime": dep_dt.strftime("%H:%M"), "depTs": int(dep_dt.timestamp() * 1000),
        "startTime": phase2_start.strftime("%H:%M"), "endTime": phase2_end.strftime("%H:%M"),
        "startTs": int(phase2_start.timestamp() * 1000), "endTs": int(phase2_end.timestamp() * 1000),
        "phase1StopSoc": round(phase1_stop_soc),
        "phase1EndTime": phase1_end.strftime("%H:%M") if phase1_dur_sec > 60.0 else None,
        "pauseMinutes": max(0, round((phase2_start - phase1_end).total_seconds() / 60.0)) if phase in ("phase1_reserve", "paused_waiting") else 0,
        "idleGapMin": idle_gap_min,
        "minPauseGapMin": min_pause_gap_min,
        "noPauseReason": no_pause_reason,
        "pauseCount": eff_pause_count, "maxPauses": 2,
        "nextPauseSoc": round(pause2_target_soc) if pause2_target_soc is not None else None,
        "lateMin": late_min, "reachableSocAtDep": round(reachable_soc_at_dep),
        "avgPrice": best_avg_price, "currentPrice": cur_price, "estSavings": est_savings,
        "durMin": max(1, round(pure_total_sec / 60.0)) if pure_total_sec > 0 else 0,
        "phase2DurMin": max(1, round(phase2_pure_sec / 60.0)) if phase2_pure_sec > 0 else 0,
        "kwhNeeded": round(kwh_needed, 1), "refKw": round(ref_kw, 1),
        "recommendedKw": rec_kw, "powerReason": power_reason,
        "tierDurationsMin": {"kw55": round(dur_55 / 60.0), "kw11": round(dur_11 / 60.0), "kw22": round(dur_22 / 60.0)},
        "maxReachableSocAt11": round(max_reach_11), "idleFeeWarning": idle_fee_warning,
        "stretchTargetSoc": stretch_target_soc,
        "reducedAcSupported": reduced_ac_supported, "reducedAcActive": reduced_ac_active,
        "pauseSupported": pause_supported, "targetSoc": round(target_soc),
        "waitingForWindow": phase == "paused_waiting",
        "retryAttempt": retry_attempt, "retryFailed": retry_failed,
        "manualOverride": manual_override, "climateSyncActive": climate_sync,
        "climateStartTime": climate_start_dt.strftime("%H:%M") if climate_start_dt else None,
    }


def sanitize_runtime_timers(raw: Any, now_ts: float) -> dict[str, Any]:
    """Normalize persisted runtime timers/lockouts and expire stale timestamps after restarts."""
    src = raw if isinstance(raw, dict) else {}

    def _str(key: str) -> str:
        val = src.get(key)
        return str(val).strip() if val is not None else ""

    def _flt(key: str) -> float:
        val = safe_float(src.get(key))
        return float(val) if val is not None and val >= 0.0 else 0.0

    def _opt_flt(key: str) -> float | None:
        val = safe_float(src.get(key))
        return float(val) if val is not None else None

    pause_count_raw = safe_float(src.get("planner_pause_count"))
    pause_count = max(0, min(2, int(round(pause_count_raw)))) if pause_count_raw is not None else 0

    pause_until = _flt("planner_active_pause_until_ts")
    pause_ref_kw = _flt("planner_active_pause_ref_kw")
    if pause_until <= now_ts or pause_until > now_ts + 48.0 * 3600.0:
        pause_until = 0.0
        pause_ref_kw = 0.0

    paused_for = _flt("smart_charge_paused_for_ts")
    if paused_for <= now_ts or paused_for > now_ts + 48.0 * 3600.0:
        paused_for = 0.0

    unlocked_since = _opt_flt("unlocked_since_ts")
    unlocked_alert_sent = bool(src.get("unlocked_alert_sent", False))
    if unlocked_since is None or unlocked_since <= 0.0 or (now_ts - unlocked_since) > 86400.0 or unlocked_since > now_ts + 300.0:
        unlocked_since = None
        unlocked_alert_sent = False

    return {
        "planner_pause_dep_key": _str("planner_pause_dep_key"),
        "planner_phase1_done_for_dep": _str("planner_phase1_done_for_dep"),
        "planner_manual_override_dep": _str("planner_manual_override_dep"),
        "planner_underpower_notified_dep": _str("planner_underpower_notified_dep"),
        "last_charge_timer_day": _str("last_charge_timer_day"),
        "last_climate_timer_key": _str("last_climate_timer_key"),
        "last_evening_prompt_day": _str("last_evening_prompt_day"),
        "planner_pause_count": pause_count,
        "planner_active_pause_until_ts": round(pause_until, 1),
        "planner_active_pause_ref_kw": round(pause_ref_kw, 2),
        "planner_resume_soc": _opt_flt("planner_resume_soc"),
        "planner_resume_ts": round(_flt("planner_resume_ts"), 1),
        "smart_charge_paused_for_ts": round(paused_for, 1),
        "last_window_rain_alert_ts": round(_flt("last_window_rain_alert_ts"), 1),
        "planner_pre_full_notified_session_ts": round(_flt("planner_pre_full_notified_session_ts"), 1),
        "unlocked_since_ts": round(unlocked_since, 1) if unlocked_since is not None else None,
        "unlocked_alert_sent": unlocked_alert_sent,
    }
