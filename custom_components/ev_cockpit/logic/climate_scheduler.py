"""Pure climate state detection, departure timer evaluation, and delayed SoC settlement helpers."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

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
