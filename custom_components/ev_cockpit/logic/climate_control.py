"""Pure climate countdown parsing, target-time calculation, and smart Camping/Runtime state machine."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

_REM_REJECT_RE = re.compile(
    r"(temp|seat|sitz|defrost|window|fenster|wheel|lenkrad|charging|laden|charge|"
    r"plug|lock|verriegel|odometer|range|reichweite|trip|speed|power|kw|energy|kwh|"
    r"battery|akku|12v|service|oil|pressure|tire|reifen|schedule|timer_?time|error|fehler)"
)
_REM_STRONG_RE = re.compile(
    r"(remotestart.*countdown|remote_?start.*(?:countdown|remain|left|time|min|duration)|"
    r"fernstart.*(?:countdown|rest|zeit|dauer|min)|"
    r"(?:climatisation|climate|hvac|precondition|standklima).*(?:remain|left|countdown|restzeit))"
)
_REM_TIME_UNIT_SET = frozenset({"min", "mins", "minute", "minutes", "m", "s", "sec", "secs", "second", "seconds", "h", "hr", "hrs", "hour", "hours"})
_REM_ATTR_KEYS: tuple[str, ...] = (
    "remoteStartCountdown",
    "remote_start_countdown",
    "remaining_time",
    "remainingTime",
    "remaining_climatisation_time",
    "climatisationTimeLeft",
    "climate_remaining_time",
    "time_left",
    "countdown",
)
_CLOCK_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})(?::(\d{2}))?\s*$")


def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(",", ".")
    if not s or s.lower() in ("unknown", "unavailable", "none", "off", "inactive", ""):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def score_climate_remaining_candidate(domain: str, text: str, unit: str = "") -> int:
    """Score a read-only sensor as a vehicle climate/remote-start remaining-time sensor."""
    if domain != "sensor":
        return 0
    low = str(text or "").lower()
    if _REM_REJECT_RE.search(low):
        return 0
    if not _REM_STRONG_RE.search(low):
        return 0
    score = 12
    u = str(unit or "").strip().lower()
    if u in _REM_TIME_UNIT_SET or "countdown" in low:
        score += 2
    return score


def _parse_single_remaining(raw: Any, unit: str = "", now_ts: float | None = None) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    s = str(raw).strip()
    if not s or s.lower() in ("unknown", "unavailable", "none", "off", "inactive", "idle"):
        return None
    m_clk = _CLOCK_RE.match(s)
    if m_clk:
        p1, p2, p3 = int(m_clk.group(1)), int(m_clk.group(2)), m_clk.group(3)
        mins = (p1 * 60.0 + p2 + int(p3) / 60.0) if p3 is not None else (p1 + p2 / 60.0)
        return round(max(0.0, min(240.0, mins)), 1)
    # Handle ISO timestamp end values if provided by some integrations
    if now_ts is not None and "T" in s and len(s) >= 16:
        try:
            iso_s = s[:-1] + "+00:00" if s.endswith("Z") else s
            dt = datetime.fromisoformat(iso_s)
            diff_min = (dt.timestamp() - now_ts) / 60.0
            if 0.0 <= diff_min <= 240.0:
                return round(diff_min, 1)
            return 0.0 if diff_min < 0.0 else None
        except ValueError:
            pass
    num = _to_float(raw)
    if num is None or num < 0.0:
        return None
    u = str(unit or "").strip().lower()
    if u in ("s", "sec", "secs", "second", "seconds"):
        mins = num / 60.0
    elif u in ("h", "hr", "hrs", "hour", "hours"):
        mins = num * 60.0
    else:
        mins = num
    return round(max(0.0, min(240.0, mins)), 1)


def parse_remaining_minutes(
    state_val: Any,
    unit: str = "",
    attrs: dict[str, Any] | None = None,
    now_ts: float | None = None,
) -> float | None:
    """Parse remaining climate/remote-start runtime in minutes from state or known vehicle attributes."""
    direct = _parse_single_remaining(state_val, unit=unit, now_ts=now_ts)
    if direct is not None:
        return direct
    if isinstance(attrs, dict):
        for key in _REM_ATTR_KEYS:
            if key in attrs and attrs[key] is not None:
                parsed = _parse_single_remaining(attrs[key], unit=str(attrs.get("unit_of_measurement") or unit), now_ts=now_ts)
                if parsed is not None:
                    return parsed
    return None


def compute_target_time_timestamp(hhmm: str, now_local: datetime, max_hours: float = 12.0) -> float | None:
    """Convert local 'HH:MM' target clock time to the next future epoch timestamp within max_hours."""
    m = re.match(r"^\s*(\d{1,2}):(\d{2})", str(hhmm or ""))
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        return None
    cand = now_local.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if (cand - now_local).total_seconds() <= 60.0:
        cand += timedelta(days=1)
    diff_h = (cand - now_local).total_seconds() / 3600.0
    if diff_h > max_hours:
        return None
    return cand.timestamp()


def compute_extended_run_until(
    now_ts: float,
    current_run_until_ts: float,
    vehicle_remaining_min: float | None,
    add_minutes: int,
    max_hours: float = 6.0,
) -> float:
    """Extend climate runtime from current target, remaining vehicle countdown, or now (capped at max_hours)."""
    if current_run_until_ts > now_ts:
        base_ts = current_run_until_ts
    elif vehicle_remaining_min is not None and vehicle_remaining_min > 0.0:
        base_ts = now_ts + vehicle_remaining_min * 60.0
    else:
        base_ts = now_ts
    extended = base_ts + max(1, int(add_minutes)) * 60.0
    cap_ts = now_ts + max_hours * 3600.0
    return min(extended, cap_ts)


def evaluate_camping_step(
    *,
    now_ts: float,
    camping_active: bool,
    soc: float | None,
    min_soc: float,
    camping_end_ts: float,
    climate_active: bool,
    has_status_sensor: bool,
    vehicle_remaining_min: float | None,
    last_start_cmd_ts: float,
    fallback_interval_min: int,
    ignition_on: bool,
    restart_cooldown_sec: float = 35.0,
    preempt_remaining_min: float = 2.0,
) -> tuple[str, float]:
    """Decide the next Camping Mode action and adaptive sleep seconds."""
    if not camping_active:
        return ("none", 0.0)
    if ignition_on:
        return ("stop_ignition", 0.0)
    if soc is not None and soc <= min_soc:
        return ("stop_low_soc", 0.0)
    if camping_end_ts > 0.0 and now_ts >= camping_end_ts:
        return ("stop_duration", 0.0)

    cooldown_ok = last_start_cmd_ts <= 0.0 or (now_ts - last_start_cmd_ts) >= restart_cooldown_sec
    should_restart = False
    if last_start_cmd_ts <= 0.0:
        should_restart = True
    elif cooldown_ok:
        if vehicle_remaining_min is not None and vehicle_remaining_min <= preempt_remaining_min:
            should_restart = True
        elif has_status_sensor and not climate_active:
            should_restart = True
        elif (
            not has_status_sensor
            and vehicle_remaining_min is None
            and (now_ts - last_start_cmd_ts) >= max(5, int(fallback_interval_min)) * 60.0
        ):
            should_restart = True

    if should_restart:
        return ("restart", 35.0)

    if vehicle_remaining_min is not None:
        sec_to_preempt = max(15.0, (vehicle_remaining_min - preempt_remaining_min) * 60.0)
        wait_s = min(60.0, sec_to_preempt)
    elif has_status_sensor:
        wait_s = 60.0
    else:
        rem_fb = max(15.0, max(5, int(fallback_interval_min)) * 60.0 - max(0.0, now_ts - last_start_cmd_ts))
        wait_s = min(60.0, rem_fb)

    if camping_end_ts > now_ts:
        wait_s = min(wait_s, max(5.0, camping_end_ts - now_ts))
    return ("wait", max(5.0, wait_s))


def evaluate_climate_runtime_step(
    *,
    now_ts: float,
    run_until_ts: float,
    climate_active: bool,
    has_status_sensor: bool,
    vehicle_remaining_min: float | None,
    last_start_cmd_ts: float,
    fallback_interval_min: int,
    ignition_on: bool,
    restart_cooldown_sec: float = 35.0,
    preempt_remaining_min: float = 2.0,
) -> str:
    """Decide the next action for a timed normal climate session."""
    if run_until_ts <= 0.0:
        return "none"
    if ignition_on:
        return "clear_ignition"
    if now_ts >= run_until_ts:
        return "stop_expired"
    if (run_until_ts - now_ts) < 90.0:
        return "keep"
    if last_start_cmd_ts > 0.0 and (now_ts - last_start_cmd_ts) < restart_cooldown_sec:
        return "keep"
    if vehicle_remaining_min is not None and vehicle_remaining_min <= preempt_remaining_min:
        return "restart"
    if has_status_sensor and not climate_active:
        return "restart"
    if (
        not has_status_sensor
        and vehicle_remaining_min is None
        and (now_ts - last_start_cmd_ts) >= max(5, int(fallback_interval_min)) * 60.0
    ):
        return "restart"
    return "keep"
