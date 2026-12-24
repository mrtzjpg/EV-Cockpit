"""Pure wallbox state parsing and entity auto-discovery scoring (0 HA imports)."""
from __future__ import annotations

import re
from typing import Any

_CHARGING_TRUE = frozenset(
    {
        "charging",
        "charge",
        "lade",
        "ladend",
        "lädt",
        "on",
        "true",
        "yes",
        "active",
        "2",
    }
)
_CHARGING_FALSE = frozenset(
    {
        "idle",
        "wait for car",
        "waiting",
        "waiting for car",
        "complete",
        "completed",
        "finished",
        "done",
        "stopped",
        "paused",
        "off",
        "false",
        "no",
        "unavailable",
        "unknown",
        "none",
        "1",
        "3",
        "4",
    }
)
_CONNECTED_TRUE = frozenset(
    {
        "on",
        "true",
        "yes",
        "connected",
        "plugged",
        "plugged_in",
        "plugged in",
        "charging",
        "wait for car",
        "waiting for car",
        "complete",
        "completed",
        "finished",
        "paused",
        "verbunden",
        "angesteckt",
        "2",
        "3",
        "4",
    }
)
_CONNECTED_FALSE = frozenset(
    {
        "off",
        "false",
        "no",
        "idle",
        "disconnected",
        "unplugged",
        "not_connected",
        "not connected",
        "no car",
        "nicht verbunden",
        "getrennt",
        "1",
    }
)


def parse_wallbox_charging_state(raw_state: Any) -> bool | None:
    """Return True if wallbox status indicates active charging, False if inactive, None if unknown."""
    if raw_state is None:
        return None
    if isinstance(raw_state, bool):
        return raw_state
    low = str(raw_state).strip().lower()
    if not low or low in ("unavailable", "unknown", "none"):
        return None
    if low in _CHARGING_TRUE:
        return True
    if low in _CHARGING_FALSE:
        return False
    if "charging" in low or "ladend" in low or "lädt" in low:
        return True
    if any(tok in low for tok in ("idle", "wait for car", "complete", "finished", "disconnected", "unplugged")):
        return False
    return None


def parse_wallbox_connected_state(raw_state: Any) -> bool | None:
    """Return True if wallbox reports a vehicle plugged in, False if disconnected, None if unknown."""
    if raw_state is None:
        return None
    if isinstance(raw_state, bool):
        return raw_state
    low = str(raw_state).strip().lower()
    if not low or low in ("unavailable", "unknown", "none"):
        return None
    if low in _CONNECTED_TRUE:
        return True
    if low in _CONNECTED_FALSE:
        return False
    if any(tok in low for tok in ("wait for car", "charging", "complete", "finished", "connected", "plugged", "verbunden", "angesteckt")):
        if "not connected" in low or "disconnected" in low or "unplugged" in low or "nicht verbunden" in low:
            return False
        return True
    if "idle" in low or "no car" in low:
        return False
    return None


def score_wallbox_entity(role: str, item: dict[str, Any]) -> int:
    """Score a candidate wallbox entity dict ({id, domain, text, dc, unit}) for a given role."""
    eid = str(item.get("id") or "").lower()
    obj_id = eid.split(".", 1)[1] if "." in eid else eid
    domain = str(item.get("domain") or "").lower()
    text = str(item.get("text") or "").lower()
    dc = str(item.get("dc") or "").lower()
    unit = str(item.get("unit") or "").lower()

    if role == "home_wallbox_status_entity":
        if domain not in ("sensor", "binary_sensor"):
            return 0
        if re.search(r"(modelstatus|error|reason|limit|mode|power|energy|current|volt)", obj_id):
            return 0
        if re.search(r"(?:^|_)car_value$", obj_id):
            return 16
        if re.search(r"(?:^|_)(status|state|charging_state|charge_state|wallbox_status|ladestatus)$", obj_id):
            return 12
        if re.search(r"(charging_status|car_state|ev_status|ladestatus|charging)", obj_id) and domain == "sensor":
            return 9
        return 0

    if role == "home_wallbox_connected_entity":
        if domain not in ("binary_sensor", "sensor"):
            return 0
        if re.search(r"(duration|time|energy|power|limit|cost|price|temp)", text):
            return 0
        if re.search(r"(?:^|_)car_0$", obj_id):
            return 16
        if re.search(r"(connected|plugged|cable|car_connected|vehicle_connected|verbunden|angesteckt)", text):
            return 13 if domain == "binary_sensor" else 9
        return 0

    if role == "home_wallbox_power_entity":
        if domain != "sensor":
            return 0
        if re.search(r"(max|min|limit|energy|kwh|total|solar|pv|grid|house|home|phase|voltage|current|reactive|apparent)", obj_id):
            return 0
        if re.search(r"(?:^|_)nrg_11$", obj_id):
            return 16
        score = 0
        if re.search(r"(charge_?power|charging_?power|ladeleistung|active_?power|power_?total|total_?power)", text):
            score += 11
        elif re.search(r"(power|leistung)", text):
            score += 6
        if dc == "power" or unit in ("w", "watt", "watts", "kw", "kilowatt"):
            score += 4
        return score if score >= 8 else 0

    if role == "home_wallbox_session_energy_entity":
        if domain != "sensor":
            return 0
        if re.search(r"(total|eto|lifetime|all_?time|solar|pv|grid|cost|price|limit|remaining|daily|monthly|yearly)", obj_id):
            return 0
        if re.search(r"(?:^|_)wh$", obj_id):
            return 16
        if re.search(r"(session_?energy|charged_?energy|last_?session|energy_?added|geladene_?energie|dwh)", text):
            return 13 if (dc == "energy" or unit in ("wh", "kwh")) else 10
        return 0

    if role == "home_wallbox_energy_entity":
        if domain != "sensor":
            return 0
        if re.search(r"(session|solar|pv|grid|cost|price|limit|remaining|daily|monthly|yearly|last)", obj_id):
            return 0
        if re.search(r"(?:^|_)eto$", obj_id):
            return 16
        if re.search(r"(total_?energy|energy_?total|lifetime_?energy|total_?import|gesamtenergie|meter|zaehler|zähler)", text):
            return 13 if (dc == "energy" or unit in ("wh", "kwh")) else 9
        if dc == "energy" and unit in ("wh", "kwh"):
            return 6
        return 0

    if role == "home_solar_share_entity":
        if domain != "sensor":
            return 0
        if re.search(r"(solar_?share|pv_?share|solar_?pct|solar_?percent|pv_?anteil|green_?share)", text):
            return 14 if unit == "%" else 10
        if re.search(r"(solar|pv)", text) and unit == "%":
            return 8
        return 0

    return 0
