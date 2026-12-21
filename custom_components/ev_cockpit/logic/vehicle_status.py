"""Pure brand-agnostic vehicle openings, warnings & rain-guard status logic (0 HA imports)."""
from __future__ import annotations

import re
from typing import Any

from . import safe_float

_SUNROOF_RE = re.compile(r"(sunroof|moonroof|panoramadach|schiebedach|convertible)", re.IGNORECASE)
_WINDOW_RE = re.compile(r"(window|fenster)", re.IGNORECASE)
_HOOD_RE = re.compile(r"(hood|frunk|bonnet|motorhaube|fronthaube)", re.IGNORECASE)
_TRUNK_RE = re.compile(r"(trunk|tailgate|boot|hatch|kofferraum|heckklappe)", re.IGNORECASE)
_DOOR_RE = re.compile(r"(door|tuer|tür)", re.IGNORECASE)
_LOCK_RE = re.compile(r"(lock|verriegel|schloss)", re.IGNORECASE)

_DTC_RE = re.compile(
    r"(dtc|trouble_code|fehlercode|diagnostic.*count|fault.*count|warning_?count|\bwarnmeldungen\b|\bwarnings\b|\bindicators\b|malfunction)",
    re.IGNORECASE,
)
_META_ATTR_KEYS = frozenset({
    "friendly_name", "icon", "unit_of_measurement", "state_class", "device_class", "attribution",
})
_TIRE_RE = re.compile(r"(tire_?pressure|tyre_?pressure|tpms|reifendruck|reifen_?druck|tire_?warn|tire_?alert)", re.IGNORECASE)
_WASHER_RE = re.compile(r"(washer_fluid|wischwasser|waschwasser|windshield_washer)", re.IGNORECASE)
_KEY_BAT_RE = re.compile(r"(key_battery|smart_key|fob_battery|schluessel.*bat|schlüssel.*bat)", re.IGNORECASE)
_BAT_12V_RE = re.compile(r"(12v.*(low|warn|problem|alert)|aux.*battery.*(warn|problem|low))", re.IGNORECASE)
_BAT_12V_SENSOR_RE = re.compile(r"(12v.*bat|aux.*bat|starter.*bat|fordpass.*_battery\b|battery_?(status|health|12v)\b)", re.IGNORECASE)
_HV_BAT_EXCLUDE_RE = re.compile(r"(soc|elveh|el_veh|high_?voltage|\bhv\b|hv_|traction|range|level|charging|charge|temp|capacity|kwh|percent|cycle|power|energy|consum)", re.IGNORECASE)
_NON_OPENING_SENSOR_RE = re.compile(r"(motor|power|energy|temp|heat|defrost|count|unlock|lock)", re.IGNORECASE)
_IGNORE_PROBLEM_RE = re.compile(r"(charg|plug|cable|climate|hvac|ignition|lock|connect|online|cloud)", re.IGNORECASE)

_FL_RE = re.compile(r"(front[_\s-]*left|driver|vorne[_\s-]*links|\bfl\b|\blf\b)", re.IGNORECASE)
_FR_RE = re.compile(r"(front[_\s-]*right|passenger|vorne[_\s-]*rechts|\bfr\b|\brf\b)", re.IGNORECASE)
_RL_RE = re.compile(r"(rear[_\s-]*left|back[_\s-]*left|hinten[_\s-]*links|\brl\b|\blr\b)", re.IGNORECASE)
_RR_RE = re.compile(r"(rear[_\s-]*right|back[_\s-]*right|hinten[_\s-]*rechts|\brr\b)", re.IGNORECASE)

_OPEN_STATES = frozenset({
    "on", "open", "ajar", "unlocked", "problem", "true",
    "partially open", "partially_open", "partial", "vented", "tilted",
    "low", "status_low", "alert", "warning", "flat", "fault", "alarm",
    "fully_open_position", "between_closed_and_open",
})
_CLOSED_STATES = frozenset({
    "off", "closed", "ok", "false", "locked",
    "fully closed", "fully_closed", "fully_closed_position",
    "normal", "status_good", "good", "nominal", "no_alert", "no alert",
})
_UNKNOWN_STATES = frozenset({"", "unknown", "unavailable", "none", "unsupported", "undefined", "n/a", "null"})
_OPENING_SKIP_UNITS = frozenset({"%", "kwh", "wh", "kw", "w", "km", "mi", "°c", "°f", "c", "f"})
_BAT_SKIP_UNITS = frozenset({"%", "kwh", "wh", "kw", "w", "km", "mi"})
_DOOR_ATTR_KEY_RE = re.compile(r"(door|hood|bonnet|frunk|tailgate|trunk|boot|hatch)")
_WIN_ATTR_KEY_RE = re.compile(r"(window|sunroof|moonroof|roof)")
_TIRE_STATUS_KEY_RE = re.compile(r"(status|warn|alert|state)")
_CAMEL_RE = re.compile(r"([a-z])([A-Z])")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

_BADGE_ICONS: dict[str, str] = {
    "tire_pressure": "mdi:car-tire-alert",
    "washer_fluid": "mdi:wiper-wash",
    "dtc_count": "mdi:alert-circle-outline",
    "key_battery": "mdi:key-alert",
    "battery_12v": "mdi:car-battery",
    "problem_other": "mdi:car-wrench",
}
_BADGE_ORDER: dict[str, int] = {
    "tire_pressure": 1,
    "dtc_count": 2,
    "battery_12v": 3,
    "washer_fluid": 4,
    "key_battery": 5,
    "problem_other": 6,
}


def _corner_suffix(txt: str) -> str | None:
    if _FL_RE.search(txt):
        return "fl"
    if _FR_RE.search(txt):
        return "fr"
    if _RL_RE.search(txt):
        return "rl"
    if _RR_RE.search(txt):
        return "rr"
    return None


def _norm_key(key: str) -> str:
    return _NON_ALNUM_RE.sub("_", _CAMEL_RE.sub(r"\1_\2", str(key or "")).lower()).strip("_")


def _unwrap_attr_val(val: Any) -> Any:
    if isinstance(val, dict):
        if "value" in val:
            return val.get("value")
        if "status" in val:
            return val.get("status")
    return val


def classify_status_entity(
    entity_id: str,
    name: str = "",
    domain: str = "",
    device_class: str = "",
    unit: str = "",
) -> tuple[str, str] | None:
    """Classify a vehicle sensor into ('opening'|'warning', slot) or None if unrelated."""
    eid = str(entity_id or "").strip().lower()
    dom = str(domain or (eid.split(".", 1)[0] if "." in eid else "")).strip().lower()
    dc = str(device_class or "").strip().lower()
    u = str(unit or "").strip().lower()
    txt = f"{eid} {str(name or '').lower()}"
    if dom not in ("binary_sensor", "sensor"):
        return None

    if dom == "binary_sensor":
        # Openings first
        if _SUNROOF_RE.search(txt):
            return ("opening", "sunroof")
        if dc == "window" or _WINDOW_RE.search(txt):
            corner = _corner_suffix(txt)
            return ("opening", f"window_{corner}" if corner else "windows_any")
        if _HOOD_RE.search(txt):
            return ("opening", "hood")
        if _TRUNK_RE.search(txt):
            return ("opening", "trunk")
        if (dc == "door" or _DOOR_RE.search(txt)) and not _LOCK_RE.search(txt):
            corner = _corner_suffix(txt)
            return ("opening", f"door_{corner}" if corner else "doors_any")

        # Warnings (specific icons first, then generic DTC / warning counters)
        if _TIRE_RE.search(txt):
            corner = _corner_suffix(txt)
            return ("warning", f"tire_{corner}" if corner else "tire_pressure")
        if _WASHER_RE.search(txt):
            return ("warning", "washer_fluid")
        if _KEY_BAT_RE.search(txt):
            return ("warning", "key_battery")
        if _BAT_12V_RE.search(txt) or (dc == "battery" and "traction" not in txt and "hv" not in txt):
            return ("warning", "battery_12v")
        if _DTC_RE.search(txt):
            return ("warning", "dtc_count")
        if dc == "problem" and not _IGNORE_PROBLEM_RE.search(txt):
            return ("warning", "problem_other")
        return None

    # Composite / status sensors (e.g. ha-fordpass doorstatus, windowposition, tirepressure, 12V battery)
    if u not in _OPENING_SKIP_UNITS:
        if _SUNROOF_RE.search(txt) and not _LOCK_RE.search(txt):
            return ("opening", "sunroof")
        if _WINDOW_RE.search(txt) and not _NON_OPENING_SENSOR_RE.search(txt):
            corner = _corner_suffix(txt)
            return ("opening", f"window_{corner}" if corner else "windows_any")
        if _HOOD_RE.search(txt) and not _LOCK_RE.search(txt):
            return ("opening", "hood")
        if _TRUNK_RE.search(txt) and not _LOCK_RE.search(txt):
            return ("opening", "trunk")
        if _DOOR_RE.search(txt) and not _LOCK_RE.search(txt) and not _NON_OPENING_SENSOR_RE.search(txt):
            corner = _corner_suffix(txt)
            return ("opening", f"door_{corner}" if corner else "doors_any")

    if _TIRE_RE.search(txt):
        corner = _corner_suffix(txt)
        return ("warning", f"tire_{corner}" if corner else "tire_pressure")
    if _WASHER_RE.search(txt):
        return ("warning", "washer_fluid")
    if _KEY_BAT_RE.search(txt):
        return ("warning", "key_battery")
    if _BAT_12V_RE.search(txt) or (
        _BAT_12V_SENSOR_RE.search(txt)
        and not _HV_BAT_EXCLUDE_RE.search(txt)
        and u not in _BAT_SKIP_UNITS
    ):
        return ("warning", "battery_12v")
    if _DTC_RE.search(txt):
        return ("warning", "dtc_count")

    return None


def _eval_opening_state(raw_state: Any) -> bool | None:
    s = str(_unwrap_attr_val(raw_state) or "").strip().lower()
    if s in _UNKNOWN_STATES:
        return None
    if s in _OPEN_STATES:
        return True
    if s in _CLOSED_STATES:
        return False
    if "open" in s or "ajar" in s:
        return True
    if "closed" in s:
        return False
    return None


def _eval_tire_flag(raw_val: Any) -> bool | None:
    s = str(_unwrap_attr_val(raw_val) or "").strip().lower()
    if s in _UNKNOWN_STATES:
        return None
    if s in _CLOSED_STATES:
        return False
    if s in _OPEN_STATES or any(tok in s for tok in ("low", "alert", "warn", "flat", "fault")):
        return True
    return None


def _extract_composite_openings(slot: str, attrs: dict[str, Any]) -> dict[str, bool]:
    out: dict[str, bool] = {}
    if slot not in ("doors_any", "windows_any") or not attrs:
        return out
    for raw_k, raw_v in attrs.items():
        kl = _norm_key(raw_k)
        target: str | None = None
        if slot == "doors_any":
            if not _DOOR_ATTR_KEY_RE.search(kl):
                continue
            if any(t in kl for t in ("hood", "bonnet", "frunk")):
                target = "hood"
            elif any(t in kl for t in ("tailgate", "trunk", "boot", "hatch")):
                target = "trunk"
            elif "rear" in kl and ("left" in kl or "driver" in kl):
                target = "door_rl"
            elif "rear" in kl and ("right" in kl or "passenger" in kl):
                target = "door_rr"
            elif "driver" in kl or ("front" in kl and "left" in kl):
                target = "door_fl"
            elif "passenger" in kl or ("front" in kl and "right" in kl):
                target = "door_fr"
        else:
            if not _WIN_ATTR_KEY_RE.search(kl):
                continue
            if "sunroof" in kl or "moonroof" in kl:
                target = "sunroof"
            elif "rear" in kl and ("left" in kl or "driver" in kl):
                target = "window_rl"
            elif "rear" in kl and ("right" in kl or "passenger" in kl):
                target = "window_rr"
            elif "driver" in kl or ("front" in kl and "left" in kl):
                target = "window_fl"
            elif "passenger" in kl or ("front" in kl and "right" in kl):
                target = "window_fr"
        if not target:
            continue
        opened = _eval_opening_state(raw_v)
        if opened is None:
            continue
        out[target] = bool(out.get(target, False) or opened)
    return out


def _extract_composite_tires(attrs: dict[str, Any]) -> tuple[dict[str, bool], str]:
    wheel_alerts: dict[str, bool] = {}
    if not attrs:
        return wheel_alerts, ""
    for raw_k, raw_v in attrs.items():
        kl = _norm_key(raw_k)
        if not _TIRE_STATUS_KEY_RE.search(kl):
            continue
        wheel: str | None = None
        if "rear" in kl and "left" in kl:
            wheel = "tire_rl"
        elif "rear" in kl and "right" in kl:
            wheel = "tire_rr"
        elif "front" in kl and "left" in kl:
            wheel = "tire_fl"
        elif "front" in kl and "right" in kl:
            wheel = "tire_fr"
        if not wheel:
            continue
        flag = _eval_tire_flag(raw_v)
        if flag is None:
            continue
        wheel_alerts[wheel] = bool(wheel_alerts.get(wheel, False) or flag)
    alerted = [w for w, on in wheel_alerts.items() if on]
    label_map = {"tire_fl": "FL", "tire_fr": "FR", "tire_rl": "RL", "tire_rr": "RR"}
    detail = ", ".join(label_map[w] for w in ("tire_fl", "tire_fr", "tire_rl", "tire_rr") if w in alerted)
    return wheel_alerts, detail


def _eval_warning_state(slot: str, raw_state: Any, attrs: dict[str, Any]) -> tuple[str, int, str]:
    s = str(_unwrap_attr_val(raw_state) or "").strip().lower()
    detail = ""
    for k in ("DTC Text", "dtc_text", "message", "description", "error"):
        val = attrs.get(k)
        if val:
            detail = str(val).strip()[:160]
            break

    if slot == "tire_pressure":
        wheel_alerts, tire_det = _extract_composite_tires(attrs)
        if wheel_alerts:
            cnt = sum(1 for on in wheel_alerts.values() if on)
            if cnt > 0:
                return ("alert", cnt, detail or tire_det)
            return ("ok", 0, detail)

    if slot == "battery_12v":
        num = safe_float(s)
        if num is not None and 0.0 < num <= 20.0:
            v_det = detail or f"{num:.1f} V"
            if num < 11.5:
                return ("alert", 1, v_det)
            if num < 12.0:
                return ("warn", 1, v_det)
            return ("ok", 0, v_det)
        cand = s
        if cand in _UNKNOWN_STATES:
            for k in ("Battery Health", "Battery Status", "battery_health", "battery_status"):
                if attrs.get(k):
                    cand = str(_unwrap_attr_val(attrs.get(k)) or "").strip().lower()
                    break
        if cand in _UNKNOWN_STATES:
            return ("unknown", 0, detail)
        if cand in _CLOSED_STATES:
            return ("ok", 0, detail)
        if any(tok in cand for tok in ("alert", "fault", "critical", "problem")):
            return ("alert", 1, detail)
        if cand in _OPEN_STATES:
            return ("warn", 1, detail)
        return ("unknown", 0, detail)

    if slot.startswith("tire_"):
        unit = str(attrs.get("unit_of_measurement") or "").strip().lower()
        num = safe_float(s)
        if num is not None and unit in ("bar", "psi", "kpa"):
            p_det = detail or f"{num:.1f} {unit}"
            if unit == "bar":
                if num < 1.8:
                    return ("alert", 1, p_det)
                if num < 2.0:
                    return ("warn", 1, p_det)
            elif unit == "psi":
                if num < 26.0:
                    return ("alert", 1, p_det)
                if num < 29.0:
                    return ("warn", 1, p_det)
            else:
                if num < 180.0:
                    return ("alert", 1, p_det)
                if num < 200.0:
                    return ("warn", 1, p_det)
            return ("ok", 0, p_det)

    if s in _UNKNOWN_STATES:
        return ("unknown", 0, detail)

    if slot == "dtc_count":
        num = safe_float(s)
        if num is not None:
            cnt = max(0, int(round(num)))
            if cnt > 0 and not detail and attrs:
                parts: list[str] = []
                for ak, av in attrs.items():
                    if str(ak or "").strip().lower() in _META_ATTR_KEYS:
                        continue
                    uv = _unwrap_attr_val(av)
                    if uv is None or uv is False or uv == 0:
                        continue
                    sv = str(uv).strip()
                    sl = sv.lower()
                    if not sv or sl in _UNKNOWN_STATES or sl in _CLOSED_STATES:
                        continue
                    parts.append(f"{ak}: {sv}")
                    if len(parts) >= 3:
                        break
                if parts:
                    detail = ", ".join(parts)[:160]
            return ("alert" if cnt > 0 else "ok", cnt, detail)
        if s in _OPEN_STATES:
            return ("alert", 1, detail)
        if s in _CLOSED_STATES:
            return ("ok", 0, detail)
        return ("unknown", 0, detail)

    if s in _OPEN_STATES:
        if slot.startswith("tire_") or slot == "problem_other":
            return ("alert", 1, detail)
        return ("warn", 1, detail)
    if s in _CLOSED_STATES:
        return ("ok", 0, detail)
    return ("unknown", 0, detail)


def build_vehicle_status_payload(
    classified_states: list[dict[str, Any]],
    *,
    is_locked: bool | None = None,
    is_raining: bool = False,
) -> dict[str, Any]:
    """Aggregate classified vehicle openings and warnings into a diagram + rail badge payload."""
    diag: dict[str, Any] = {
        "door_fl": False,
        "door_fr": False,
        "door_rl": False,
        "door_rr": False,
        "doors_any": False,
        "hood": False,
        "trunk": False,
        "window_fl": False,
        "window_fr": False,
        "window_rl": False,
        "window_rr": False,
        "windows_any": False,
        "sunroof": False,
        "tire_fl": False,
        "tire_fr": False,
        "tire_rl": False,
        "tire_rr": False,
        "tire_any": False,
        "any_open": False,
        "any_window_open": False,
        "is_locked": is_locked,
        "rain_risk": False,
    }
    items: list[dict[str, Any]] = []
    badge_map: dict[str, dict[str, Any]] = {}
    sev_rank = {"unknown": 0, "ok": 1, "warn": 2, "alert": 3}

    for entry in classified_states or []:
        if not isinstance(entry, dict):
            continue
        eid = str(entry.get("entity_id") or "")
        group = str(entry.get("group") or "")
        slot = str(entry.get("slot") or "")
        name = str(entry.get("name") or eid)[:64]
        state = entry.get("state")
        attrs = entry.get("attributes") if isinstance(entry.get("attributes"), dict) else {}

        if group == "opening":
            sub_openings = _extract_composite_openings(slot, attrs) if slot in ("doors_any", "windows_any") else {}
            if sub_openings:
                opened = any(sub_openings.values())
                for sub_slot, sub_open in sub_openings.items():
                    if sub_open and sub_slot in diag:
                        diag[sub_slot] = True
                        if sub_slot.startswith("window") or sub_slot == "sunroof":
                            diag["any_window_open"] = True
                if opened:
                    diag["any_open"] = True
            else:
                opened = _eval_opening_state(state)
                if opened:
                    diag["any_open"] = True
                    if slot in diag:
                        diag[slot] = True
                    if slot.startswith("window") or slot == "sunroof":
                        diag["any_window_open"] = True
            st_lbl = "unknown" if opened is None else ("warn" if opened else "ok")
            is_win_open = bool(
                opened and (
                    slot.startswith("window")
                    or slot == "sunroof"
                    or any(v and (k.startswith("window") or k == "sunroof") for k, v in sub_openings.items())
                )
            )
            items.append({
                "entity_id": eid,
                "group": "opening",
                "slot": slot,
                "name": name,
                "status": "alert" if (is_win_open and is_raining) else st_lbl,
                "is_open": opened,
                "count": 1 if opened else 0,
                "detail": "",
            })
        elif group == "warning":
            status, count, detail = _eval_warning_state(slot, state, attrs)
            if slot == "tire_pressure":
                wheel_alerts, _ = _extract_composite_tires(attrs)
                specific_hit = False
                for w_slot, w_alert in wheel_alerts.items():
                    if w_alert and w_slot in diag:
                        diag[w_slot] = True
                        specific_hit = True
                if status == "alert" and not specific_hit:
                    diag["tire_any"] = True
            elif slot.startswith("tire_") and status == "alert":
                if slot in diag:
                    diag[slot] = True
            badge_key = "tire_pressure" if slot.startswith("tire_") else slot
            items.append({
                "entity_id": eid,
                "group": "warning",
                "slot": slot,
                "name": name,
                "status": status,
                "is_open": status in ("warn", "alert"),
                "count": count,
                "detail": detail,
            })
            prev = badge_map.get(badge_key)
            if prev is None or sev_rank.get(status, 0) > sev_rank.get(prev["status"], 0):
                badge_map[badge_key] = {
                    "slot": badge_key,
                    "entity_id": eid,
                    "name": name,
                    "icon": _BADGE_ICONS.get(badge_key, "mdi:alert-circle-outline"),
                    "status": status,
                    "count": count,
                    "detail": detail,
                }

    diag["rain_risk"] = bool(diag["any_window_open"] and is_raining)
    rail_badges = sorted(badge_map.values(), key=lambda b: _BADGE_ORDER.get(b["slot"], 99))[:4]

    overall = "unknown"
    if items:
        if diag["rain_risk"] or any(i["status"] == "alert" for i in items):
            overall = "alert"
        elif diag["any_open"] or any(i["status"] == "warn" for i in items):
            overall = "warn"
        elif any(i["status"] == "ok" for i in items):
            overall = "ok"

    return {
        "has_any": bool(items),
        "overall": overall,
        "car_diagram": diag,
        "rail_badges": rail_badges,
        "items": items[:24],
    }


def should_send_window_rain_alert(
    any_window_open: bool,
    is_ignition_on: bool,
    is_wet: bool,
    *,
    last_alert_ts: float,
    now_ts: float,
    cooldown_s: float = 3600.0,
) -> bool:
    """Return True when parked with an open window/sunroof in rain/snow outside cooldown."""
    if not any_window_open or is_ignition_on or not is_wet:
        return False
    return last_alert_ts <= 0.0 or (float(now_ts) - float(last_alert_ts)) >= max(300.0, float(cooldown_s))
