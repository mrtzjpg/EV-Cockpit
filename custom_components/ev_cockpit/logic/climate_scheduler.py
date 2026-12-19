"""Pure climate state detection, departure timer evaluation, and delayed SoC settlement helpers."""
from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

DEFAULT_CLIMATE_OFF_STATES: frozenset[str] = frozenset(
    {"off", "idle", "inactive", "false", "0", "aus", "none"}
)

DEFAULT_CLIMATE_ACTIVE_STATES: frozenset[str] = frozenset(
    {
        "on",
        "heat",
        "cool",
        "heat_cool",
        "auto",
        "fan_only",
        "dry",
        "active",
        "running",
        "true",
        "1",
        "heating",
        "cooling",
        "ventilation",
        "preconditioning",
        "manual",
        "comfort",
        "auxiliary_heating",
        "remote_start",
    }
)

_ACTIVE_HVAC_ACTIONS: frozenset[str] = frozenset(
    {"heating", "cooling", "preheating", "drying", "fan", "defrosting"}
)

_ACTIVE_REMOTE_START_VALUES: frozenset[str] = frozenset(
    {"1", "true", "on", "active", "running", "started"}
)


def is_climate_state_active(
    state: str | None,
    attrs: dict[str, Any] | None = None,
    active_states: set[str] | frozenset[str] | None = None,
) -> bool:
    """Return True when an entity's state or HVAC/remote-start attributes indicate active climate."""
    allowed = active_states if active_states is not None else DEFAULT_CLIMATE_ACTIVE_STATES
    low = str(state or "").strip().lower()
    if low in allowed:
        return True
    if not attrs:
        return False
    hvac_action = str(attrs.get("hvac_action") or "").strip().lower()
    if hvac_action in _ACTIVE_HVAC_ACTIONS:
        return True
    for key in ("remoteStartStatus", "remote_start_status", "climatisationState", "climatisation_state"):
        raw = attrs.get(key)
        if raw is not None and str(raw).strip().lower() in _ACTIVE_REMOTE_START_VALUES:
            return True
    return False


def _parse_hhmm(time_str: str) -> tuple[int, int] | None:
    parts = str(time_str or "").strip().split(":")
    if len(parts) < 2:
        return None
    try:
        hour = int(parts[0])
        minute = int(parts[1])
    except ValueError:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour, minute


def evaluate_climate_timer_trigger(
    now_local: datetime,
    lead_minutes: int,
    standalone_active: bool,
    standalone_time_str: str,
    charge_sync_dep: datetime | None,
    last_fired_key: str,
) -> tuple[bool, str, datetime | None, str]:
    """Evaluate standalone and charge-synced climate departure timers independently.

    Returns ``(should_trigger, source, departure_dt, trigger_key)`` where ``source`` is
    ``"charge_sync"``, ``"standalone"``, or ``""``. Checks today and tomorrow for midnight rollover.
    """
    lead_td = timedelta(minutes=max(5, int(lead_minutes)))

    def _window_matches(dep_dt: datetime) -> bool:
        return (dep_dt - lead_td) <= now_local < dep_dt

    candidates: list[tuple[str, datetime, str]] = []
    if charge_sync_dep is not None and _window_matches(charge_sync_dep):
        k = f"charge_sync:{charge_sync_dep.strftime('%Y-%m-%d %H:%M')}"
        if k != last_fired_key:
            candidates.append(("charge_sync", charge_sync_dep, k))

    if standalone_active:
        hm = _parse_hhmm(standalone_time_str)
        if hm is not None:
            base = now_local.replace(hour=hm[0], minute=hm[1], second=0, microsecond=0)
            for day_off in (0, 1):
                dep_cand = base + timedelta(days=day_off)
                if _window_matches(dep_cand):
                    k = f"standalone:{dep_cand.strftime('%Y-%m-%d %H:%M')}"
                    if k != last_fired_key:
                        candidates.append(("standalone", dep_cand, k))
                        break

    if not candidates:
        return False, "", None, ""

    candidates.sort(key=lambda item: item[1])
    src, dep_dt, key = candidates[0]
    return True, src, dep_dt, key


def compute_climate_soc_settlement(
    session: dict[str, Any],
    new_soc: float,
    battery_capacity_kwh: float,
    now_ts: float,
    settle_window_sec: float = 900.0,
) -> tuple[dict[str, Any], float, float] | None:
    """Apply a delayed post-climate cloud SoC update onto a recently finished climate session.

    Returns ``(updated_fields, extra_soc_drop, extra_kwh)`` to deduct from standby tracking,
    or ``None`` if the session is ineligible or no additional drop occurred.
    """
    if session.get("gridPowered"):
        return None
    end_ts_ms = session.get("endTs") or session.get("ts")
    if end_ts_ms is None:
        return None
    age_s = float(now_ts) - (float(end_ts_ms) / 1000.0)
    if not (0.0 <= age_s <= settle_window_sec):
        return None

    try:
        start_soc = float(session["socStart"])
    except (KeyError, TypeError, ValueError):
        return None

    cur_drop = float(session.get("socDrop") or 0.0)
    cur_kwh = float(session.get("kwh") or 0.0)
    was_est = bool(session.get("estimated"))

    if new_soc >= start_soc:
        return None

    new_drop = round(max(0.0, start_soc - float(new_soc)), 1)
    if not was_est and new_drop <= cur_drop + 0.25:
        return None
    if was_est and new_drop < 0.2:
        return None

    cap = max(10.0, float(battery_capacity_kwh or 77.0))
    dur_min = max(1, int(session.get("duration") or 1))
    new_kwh = round((new_drop / 100.0) * cap, 2)
    max_plaus_kwh = max(cap * 0.03, (dur_min / 60.0) * 10.0)
    if new_kwh > max_plaus_kwh and dur_min >= 5:
        return None

    extra_drop = round(max(0.0, new_drop - cur_drop), 2)
    extra_kwh = round(max(0.0, new_kwh - cur_kwh), 2)
    return (
        {
            "socEnd": round(float(new_soc), 1),
            "socDrop": new_drop,
            "kwh": new_kwh,
            "estimated": False,
        },
        extra_drop,
        extra_kwh,
    )


def compute_overlapping_climate_drain(
    climate_sessions: list[dict[str, Any]],
    window_start_s: float,
    window_end_s: float,
) -> tuple[float, float]:
    """Sum non-grid-powered climate SoC drop (%) and kWh overlapping a parked window."""
    clim_drop = 0.0
    clim_kwh = 0.0
    win_lo = float(window_start_s) - 180.0
    win_hi = float(window_end_s) + 180.0
    for cs in climate_sessions:
        if cs.get("gridPowered"):
            continue
        c_start = float(cs.get("ts") or 0.0) / 1000.0
        if c_start <= 0.0:
            continue
        c_end = float(
            cs.get("endTs") or (c_start * 1000.0 + float(cs.get("duration") or 1) * 60000.0)
        ) / 1000.0
        if c_start >= win_lo and c_end <= win_hi:
            clim_drop += float(cs.get("socDrop") or 0.0)
            clim_kwh += float(cs.get("kwh") or 0.0)
    return (round(clim_drop, 2), round(clim_kwh, 2))


def extract_climate_sessions_from_history_points(
    clim_pts: list[dict[str, Any]],
    soc_pts: list[dict[str, float]],
    odo_pts: list[dict[str, float]],
    chg_pts: list[dict[str, Any]],
    *,
    battery_capacity_kwh: float,
    format_local_dt: Callable[[float], tuple[str, str]],
    ign_pts: list[dict[str, Any]] | None = None,
    active_states: set[str] | frozenset[str] | None = None,
    off_states: set[str] | frozenset[str] | None = None,
    charging_states: set[str] | frozenset[str] | None = None,
    ignition_on_states: set[str] | frozenset[str] | None = None,
) -> list[dict[str, Any]]:
    """Extract stationary climate sessions from Recorder history including delayed cloud SoC drops."""
    if not clim_pts or not soc_pts:
        return []
    cap = max(10.0, float(battery_capacity_kwh or 77.0))
    off_set = off_states if off_states is not None else DEFAULT_CLIMATE_OFF_STATES
    chg_set = charging_states if charging_states is not None else frozenset({"charging", "on", "true", "active", "1"})
    ign_on_set = ignition_on_states if ignition_on_states is not None else frozenset({"on", "run", "running", "driving", "active", "ready", "true", "1"})

    sorted_clim = sorted(clim_pts, key=lambda x: x["ts"])
    sorted_soc = sorted(soc_pts, key=lambda x: x["ts"])
    sorted_odo = sorted(odo_pts, key=lambda x: x["ts"])
    sorted_chg = sorted(chg_pts, key=lambda x: x["ts"])
    sorted_ign = sorted(ign_pts or [], key=lambda x: x["ts"])

    intervals: list[tuple[float, float]] = []
    cur_on: float | None = None
    for p in sorted_clim:
        st = str(p.get("state") or "").strip().lower()
        if not st or st in ("unknown", "unavailable"):
            continue
        is_act = is_climate_state_active(st, p.get("attrs"), active_states)
        if is_act:
            if cur_on is None:
                if intervals and (p["ts"] - intervals[-1][1]) <= 60.0:
                    cur_on = intervals.pop()[0]
                else:
                    cur_on = float(p["ts"])
        elif st in off_set and cur_on is not None:
            if float(p["ts"]) > cur_on:
                intervals.append((cur_on, float(p["ts"])))
            cur_on = None

    last_soc_ts = float(sorted_soc[-1]["ts"])
    if cur_on is not None and (last_soc_ts - cur_on) >= 60.0:
        intervals.append((cur_on, min(cur_on + 900.0, last_soc_ts)))

    out: list[dict[str, Any]] = []
    for idx, (t_on, t_off) in enumerate(intervals):
        dur_s = t_off - t_on
        if dur_s <= 0.0 or dur_s > 12 * 3600.0:
            continue

        is_pulse = dur_s < 60.0
        eff_end = t_off
        moved_during = False
        odo_start: float | None = None
        next_move_ts: float | None = None
        for op in sorted_odo:
            if op["ts"] <= t_on + 30.0:
                odo_start = op["val"]
            elif odo_start is not None and (op["val"] - odo_start) >= 0.3:
                if op["ts"] <= t_off + 30.0:
                    eff_end = min(eff_end, op["ts"] - 5.0)
                    moved_during = True
                next_move_ts = float(op["ts"])
                break

        if not is_pulse and (eff_end - t_on) < 60.0:
            continue
        if is_pulse and moved_during:
            continue

        # Safe settle window: up to 30 min after off (20 min for momentary pulse), strictly before next drive/charge/climate
        settle_limit = (t_on + 1200.0) if is_pulse else (eff_end + 1800.0)
        if next_move_ts is not None:
            settle_limit = min(settle_limit, next_move_ts - 5.0)
        for ip in sorted_ign:
            if ip["ts"] > t_on + 30.0 and str(ip.get("state") or "").strip().lower() in ign_on_set:
                settle_limit = min(settle_limit, float(ip["ts"]) - 5.0)
                break
        if idx + 1 < len(intervals):
            settle_limit = min(settle_limit, intervals[idx + 1][0] - 5.0)

        was_charging = False
        last_chg_state = ""
        for cp in sorted_chg:
            st_c = str(cp.get("state") or "").strip().lower()
            if cp["ts"] <= t_on:
                last_chg_state = st_c
            elif cp["ts"] <= eff_end:
                if st_c in chg_set:
                    was_charging = True
                    break
            elif st_c in chg_set:
                settle_limit = min(settle_limit, float(cp["ts"]) - 5.0)
                break
        if last_chg_state in chg_set:
            was_charging = True

        settle_end = max(eff_end, settle_limit)

        s_start: float | None = None
        for sp in sorted_soc:
            if sp["ts"] <= t_on + 30.0:
                s_start = float(sp["val"])
            else:
                break
        if s_start is None:
            continue

        s_end: float = s_start
        s_min: float = s_start
        s_min_ts: float = eff_end
        for sp in sorted_soc:
            ts_p = float(sp["ts"])
            if ts_p > settle_end:
                break
            val_p = float(sp["val"])
            if ts_p <= eff_end:
                s_end = val_p
            if t_on <= ts_p <= settle_end:
                if val_p < s_min - 1e-6:
                    s_min = val_p
                    s_min_ts = ts_p
                s_end = val_p

        if s_min > s_start and s_end > s_start + 0.5:
            was_charging = True
        elif s_end > s_start + 0.5 and s_min >= s_start - 0.1:
            was_charging = True

        soc_drop = 0.0 if was_charging else max(0.0, s_start - min(s_end, s_min))
        estimated = False
        grid_powered = bool(was_charging)

        if is_pulse:
            if was_charging or soc_drop < 0.5:
                continue
            cand_kwh = round((soc_drop / 100.0) * cap, 2)
            if cand_kwh > max(cap * 0.08, 6.0):
                continue
            kwh = cand_kwh
            eff_end = max(t_on + 300.0, min(s_min_ts, t_on + 1200.0))
            dur_min = max(1, round((eff_end - t_on) / 60.0))
            s_end = s_min
        else:
            dur_min = max(1, round((eff_end - t_on) / 60.0))
            if was_charging:
                kwh = 0.0
                soc_drop = 0.0
            elif soc_drop >= 0.1:
                kwh = round((soc_drop / 100.0) * cap, 2)
                max_plaus_kwh = max(cap * 0.02, (dur_min / 60.0) * 10.0)
                if kwh > max_plaus_kwh and dur_min >= 5:
                    kwh = round(max_plaus_kwh, 2)
                    soc_drop = round((kwh / cap) * 100.0, 1)
                    estimated = True
                else:
                    s_end = min(s_end, s_min)
            elif dur_min >= 2:
                est_kwh = min(cap * 0.009, (dur_min / 60.0) * 2.5)
                kwh = round(est_kwh, 2)
                soc_drop = round((est_kwh / cap) * 100.0, 1)
                estimated = True
            else:
                continue

        date_str, start_hhmm = format_local_dt(t_on)
        _, end_hhmm = format_local_dt(eff_end)
        out.append(
            {
                "id": str(int(t_on * 1000)),
                "date": date_str,
                "time": start_hhmm,
                "endTime": end_hhmm,
                "ts": int(t_on * 1000),
                "endTs": int(eff_end * 1000),
                "duration": dur_min,
                "socStart": round(s_start, 1),
                "socEnd": round(s_end, 1),
                "socDrop": round(soc_drop, 1),
                "kwh": round(kwh, 2),
                "estimated": estimated,
                "gridPowered": grid_powered,
            }
        )
    return out


_CLIMATE_STATUS_REJECT_RE = re.compile(
    r"(temp|timer|schedule|seat|sitz|defrost|window|fenster|wheel|lenkrad|"
    r"duration|countdown|remaining|restzeit|error|fehler|fan_?speed|"
    r"battery|akku|12v|charging|laden|plug|lock|verriegel|odometer|range|"
    r"speed|power|kw|energy|kwh)"
)
_CLIMATE_STATUS_STRONG_RE = re.compile(
    r"(remote_?start_?status|remotestartstatus|remote_?start|fernstart|"
    r"climatisation_?stat|climate_?stat|hvac_?stat|precondition.*stat|"
    r"standklima.*stat|ac_?status|air_?conditioning_?stat)"
)
_CLIMATE_STATUS_WEAK_RE = re.compile(
    r"(climatisation|precondition|standklima|remote_?climate|cabin_?climate|air_?condition)"
)
_CLIMATE_STATUS_BONUS_RE = re.compile(r"(status|state|active|running|fernstart)")


def score_climate_status_candidate(domain: str, text: str) -> int:
    """Score a read-only sensor/binary_sensor as a dedicated vehicle climate status entity."""
    if domain not in ("sensor", "binary_sensor"):
        return 0
    low = str(text or "").lower()
    if _CLIMATE_STATUS_REJECT_RE.search(low):
        return 0
    if _CLIMATE_STATUS_STRONG_RE.search(low):
        score = 12
    elif _CLIMATE_STATUS_WEAK_RE.search(low):
        score = 8
    else:
        return 0
    if domain == "binary_sensor" or _CLIMATE_STATUS_BONUS_RE.search(low):
        score += 2
    return score


def merge_extracted_climate_sessions(
    primary: list[dict[str, Any]],
    secondary: list[dict[str, Any]],
    dedup_window_ms: int = 600_000,
) -> list[dict[str, Any]]:
    """Merge status-sensor (primary) and control-switch (secondary) climate sessions without duplicates."""
    merged = list(primary)
    for sec in secondary:
        sec_ts = int(sec.get("ts") or 0)
        if not any(abs(int(p.get("ts") or 0) - sec_ts) <= dedup_window_ms for p in merged):
            merged.append(sec)
    merged.sort(key=lambda x: int(x.get("ts") or 0), reverse=True)
    return merged
