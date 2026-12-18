"""Pure notification deep-link URL builder & 5-minute unlocked-vehicle alert state machine (no HA dependencies)."""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_SYSTEM_PREFIXES = (
    "/config",
    "/developer-tools",
    "/hacs",
    "/profile",
    "/media-browser",
    "/history",
    "/logbook",
    "/energy",
)

_LOCK_TRUE_STATES = {"on", "true", "1"}
_BINARY_UNLOCK_RE = re.compile(r"(unlock|open|offen|entriegel)")
_SENSOR_UNLOCK_RE = re.compile(r"(unlock|open|offen|entriegel|false)")
_SENSOR_LOCK_RE = re.compile(r"(lock|verriegel|abgeschlossen|closed|geschlossen|true)")


def parse_lock_status(
    entity_id: str,
    state_val: Any,
    attributes: dict[str, Any] | None = None,
) -> str | None:
    """Normalize lock/binary_sensor/sensor vehicle lock states into 'locked', 'unlocked', or None."""
    if not entity_id:
        return None
    raw = str(state_val if state_val is not None else "").strip().lower()
    if not raw or raw in ("unknown", "unavailable", "none"):
        return None

    attrs = attributes if isinstance(attributes, dict) else {}
    domain = entity_id.split(".", 1)[0].strip().lower()

    if domain == "lock":
        if raw == "locked":
            return "locked"
        if raw in ("unlocked", "open", "jammed"):
            return "unlocked"
        return None

    if domain == "binary_sensor":
        dc = str(attrs.get("device_class") or "").strip().lower()
        name_txt = f"{entity_id} {attrs.get('friendly_name') or ''}".lower()
        is_on = raw in _LOCK_TRUE_STATES
        if dc == "lock" or _BINARY_UNLOCK_RE.search(name_txt):
            return "unlocked" if is_on else "locked"
        return "locked" if is_on else "unlocked"

    attr_blob = str(
        attrs.get("doorLockStatus")
        if attrs.get("doorLockStatus") is not None
        else (
            attrs.get("lockStatus")
            if attrs.get("lockStatus") is not None
            else (attrs.get("locked") if attrs.get("locked") is not None else raw)
        )
    ).strip().lower()
    combined = f"{raw} {attr_blob}"
    if _SENSOR_UNLOCK_RE.search(combined):
        return "unlocked"
    if _SENSOR_LOCK_RE.search(combined):
        return "locked"
    return None


def evaluate_unlocked_alert_state(
    *,
    enabled: bool,
    has_lock_sensor: bool,
    lock_status: str | None,
    ignition_on: bool,
    active_trip: bool,
    now_ts: float,
    unlocked_since_ts: float | None,
    alert_sent: bool,
    delay_minutes: int = 5,
) -> dict[str, Any]:
    """Evaluate 5-minute parked unlocked-vehicle alert state machine."""
    if (not enabled) or (not has_lock_sensor) or ignition_on or active_trip or lock_status == "locked":
        return {
            "unlocked_since_ts": None,
            "should_send": False,
            "should_clear": bool(alert_sent),
            "alert_sent": False,
        }

    if lock_status is None:
        return {
            "unlocked_since_ts": unlocked_since_ts,
            "should_send": False,
            "should_clear": False,
            "alert_sent": bool(alert_sent),
        }

    # lock_status == "unlocked" while ignition is off & no active trip
    since = float(unlocked_since_ts) if unlocked_since_ts is not None else float(now_ts)
    delay_sec = max(1, int(delay_minutes)) * 60.0
    if not alert_sent and (float(now_ts) - since) >= delay_sec:
        return {
            "unlocked_since_ts": since,
            "should_send": True,
            "should_clear": False,
            "alert_sent": True,
        }

    return {
        "unlocked_since_ts": since,
        "should_send": False,
        "should_clear": False,
        "alert_sent": bool(alert_sent),
    }


def is_valid_dashboard_path(path: str) -> bool:
    """Return True if path is a relative Lovelace dashboard path suitable for deep-linking."""
    p = str(path or "").strip()
    if not p.startswith("/") or len(p) <= 1:
        return False
    low = p.split("?", 1)[0].split("#", 1)[0].lower()
    return not any(low == pref or low.startswith(f"{pref}/") for pref in _SYSTEM_PREFIXES)


def normalize_notification_base_url(
    configured_url: str,
    learned_dashboard_url: str = "",
) -> str:
    """Resolve effective target dashboard URL from explicit config or learned frontend dashboard path."""
    cfg = str(configured_url or "").strip()
    if cfg:
        chosen = cfg
    else:
        learned = str(learned_dashboard_url or "").strip()
        chosen = learned if is_valid_dashboard_path(learned) else "/"

    low = chosen.lower()
    if low.startswith(("/", "http://", "https://", "app://")):
        return chosen
    return f"/{chosen}"


def build_notification_target_url(
    base_url: str,
    *,
    sheet: str | None = None,
    tab: str | None = None,
    vehicle_id: str | None = None,
) -> str:
    """Attach EV Cockpit deep-link query params (`ev_sheet`, `ev_tab`, `ev_vehicle`) preserving #fragments."""
    clean_base = str(base_url or "").strip() or "/"
    if not sheet and not tab:
        return clean_base

    parsed = urlsplit(clean_base)
    params = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k not in ("ev_sheet", "ev_tab", "ev_vehicle")
    ]
    if sheet:
        params.append(("ev_sheet", str(sheet).strip()))
    if tab:
        params.append(("ev_tab", str(tab).strip()))
    if vehicle_id:
        params.append(("ev_vehicle", str(vehicle_id).strip()))

    new_query = urlencode(params)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", new_query, parsed.fragment))


def attach_notification_navigation(
    data: dict[str, Any] | None,
    *,
    configured_url: str,
    learned_dashboard_url: str = "",
    sheet: str | None = None,
    tab: str | None = None,
    vehicle_id: str | None = None,
    is_clear: bool = False,
) -> dict[str, Any]:
    """Attach Companion App `url` (iOS) and `clickAction` (Android) unless clearing or explicitly set."""
    out = dict(data) if isinstance(data, dict) else {}
    if is_clear:
        return out

    base = normalize_notification_base_url(configured_url, learned_dashboard_url)
    target_url = build_notification_target_url(base, sheet=sheet, tab=tab, vehicle_id=vehicle_id)
    if not out.get("url"):
        out["url"] = target_url
    if not out.get("clickAction"):
        out["clickAction"] = target_url
    return out
