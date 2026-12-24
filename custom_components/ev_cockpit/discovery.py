"""Auto-discovery of vehicle sensors and capability calculation for EV Cockpit."""
from __future__ import annotations

import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import (
    SENSOR_CHARGE_LIMIT,
    SENSOR_CHARGE_LOG,
    SENSOR_CHARGE_PAUSE,
    SENSOR_CHARGE_REDUCED,
    SENSOR_CHARGE_SWITCH,
    SENSOR_CHARGING,
    SENSOR_CLIMATE,
    SENSOR_CLIMATE_STATUS,
    SENSOR_CLIMATE_REMAINING,
    SENSOR_CLIMATE_TEMP,
    SENSOR_DEFROST_FRONT,
    SENSOR_DEFROST_REAR,
    SENSOR_IGNITION,
    SENSOR_IMAGE,
    SENSOR_KEYS,
    SENSOR_LOCATION,
    SENSOR_LOCK,
    SENSOR_META,
    SENSOR_ODOMETER,
    SENSOR_PLUG,
    SENSOR_POWER,
    SENSOR_RANGE,
    SENSOR_REFRESH,
    SENSOR_REMOTE_REFRESH,
    SENSOR_SEAT_LEFT,
    SENSOR_SEAT_RIGHT,
    SENSOR_V2X_STATUS,
    SENSOR_V2X_POWER,
    SENSOR_V2X_ENERGY,
    SENSOR_V2X_LIMIT,
    SENSOR_BATTERY_CYCLES,
    SENSOR_OUTDOOR_TEMP,
    SENSOR_SOC,
)
from .logic.climate_control import score_climate_remaining_candidate
from .logic.wallbox import score_wallbox_entity
from .logic.climate_scheduler import score_climate_status_candidate
from .logic.vehicle_status import classify_status_entity


def _pick_best(candidates: list[dict[str, Any]], scorer) -> str:
    best_id = ""
    best_score = 0
    for item in candidates:
        score = scorer(item)
        if score > best_score:
            best_score = score
            best_id = item["id"]
    return best_id


def charging_entity_has_power_attr(hass: HomeAssistant | None, entity_id: str) -> bool:
    """Return True if the charging status sensor exposes power directly as an attribute."""
    if not hass or not entity_id:
        return False
    st = hass.states.get(entity_id)
    if not st:
        return False
    attrs = st.attributes or {}
    return any(
        k in attrs
        for k in ("chargePowerKw", "charging_power", "charge_power", "chargePower", "chargingPowerKw")
    )


def discover_vehicle_entities(hass: HomeAssistant, device_id: str) -> dict[str, str]:
    """Scan all enabled entities of a Home Assistant device and match EV sensor roles."""
    if not device_id:
        return {}

    ent_reg = er.async_get(hass)
    entries = er.async_entries_for_device(ent_reg, device_id, include_disabled_entities=False)

    items: list[dict[str, Any]] = []
    for entry in entries:
        if entry.hidden_by is not None:
            continue
        eid = entry.entity_id
        domain = eid.split(".", 1)[0]
        state_obj = hass.states.get(eid)
        attrs = dict(state_obj.attributes) if state_obj else {}
        friendly = attrs.get("friendly_name") or entry.name or entry.original_name or ""
        text = f"{eid} {friendly}".lower()
        items.append(
            {
                "id": eid,
                "domain": domain,
                "text": text,
                "dc": str(attrs.get("device_class") or entry.device_class or entry.original_device_class or "").lower(),
                "unit": str(attrs.get("unit_of_measurement") or entry.unit_of_measurement or "").lower(),
                "attrs": attrs,
            }
        )

    sensors = [i for i in items if i["domain"] == "sensor"]
    sensors_and_bin = [i for i in items if i["domain"] in ("sensor", "binary_sensor")]

    found: dict[str, str] = {}

    def _score_soc(i: dict[str, Any]) -> int:
        if re.search(r"(12v|aux|key|fob|limit|target|soh|health|temp|volt|pressure|tire|reifen)", i["text"]):
            return 0
        s = 0
        if i["dc"] == "battery":
            s += 5
        if i["unit"] == "%":
            s += 3
        if re.search(r"(^|[_\s])(soc|elvsoc|hv_battery|battery_level|state_of_charge|akkustand|ladezustand)", i["text"]):
            s += 8
        elif re.search(r"(soc|battery|akku)", i["text"]):
            s += 4
        return s

    def _score_range(i: dict[str, Any]) -> int:
        if re.search(r"(odometer|mileage|total|trip|fuel|gas|petrol|diesel|oil|service|adblue|charging|plug|energytransfer)", i["text"]):
            return 0
        s = 0
        if i["dc"] == "distance":
            s += 3
        if i["unit"] in ("km", "mi"):
            s += 3
        if re.search(r"(elverange|electric_range|ev_range|battery_range|reichweite|_elveh$)", i["id"].lower() + " " + i["text"]):
            s += 8
        elif re.search(r"(range|autonomy)", i["text"]):
            s += 5
        return s

    def _score_odometer(i: dict[str, Any]) -> int:
        if re.search(r"(range|trip|service|next|oil|remaining|rest)", i["text"]):
            return 0
        s = 0
        if i["dc"] == "distance":
            s += 3
        if i["unit"] in ("km", "mi"):
            s += 3
        if re.search(r"(odometer|kilometerstand|km_stand|mileage)", i["text"]):
            s += 9
        return s

    def _score_ignition(i: dict[str, Any]) -> int:
        if re.search(r"(remote|button|switch|key_fob|battery|12v)", i["text"]) and not re.search(
            r"(ignition|zuendung|zündung)", i["text"]
        ):
            return 0
        s = 0
        if re.search(r"(ignition_?status|ignition_?state|ignition|zuendung|zündung)", i["text"]):
            s += 10
        if i["domain"] == "binary_sensor" and re.search(r"(driving|moving|engine|motor)", i["text"]):
            s += 6
        return s

    def _score_charging(i: dict[str, Any]) -> int:
        if re.search(
            r"(power|rate|limit|time|duration|dauer|plug|cable|port|flap|door|cost|energy|kwh|volt|amp|current|temp|schedule|timer|logentry)",
            i["text"],
        ):
            return 0
        s = 0
        if "chargingStatus" in i["attrs"]:
            s += 10
        if i["dc"] == "battery_charging":
            s += 8
        if re.search(r"(elvehcharging|charging_status|charging_state|charge_state|ladestatus)", i["text"]):
            s += 8
        elif re.search(r"(charging|laden)", i["text"]):
            s += 3
        return s

    def _score_plug(i: dict[str, Any]) -> int:
        if re.search(r"(power|limit|lock|door|flap|time|temp|logentry)", i["text"]):
            return 0
        s = 0
        if i["dc"] == "plug":
            s += 8
        if re.search(r"(elvehplug|plug_status|plug_state|charger_connected|cable_connected|stecker|ladekabel)", i["text"]):
            s += 9
        elif re.search(r"(plug|cable)", i["text"]):
            s += 4
        return s

    def _score_power(i: dict[str, Any]) -> int:
        if re.search(r"(max|limit|energy|kwh|total|consumption|verbrauch|12v|logentry)", i["text"]):
            return 0
        s = 0
        if i["dc"] == "power":
            s += 5
        if i["unit"] in ("kw", "w"):
            s += 4
        if re.search(r"(charge_power|charging_power|charger_power|ladeleistung)", i["text"]):
            s += 9
        elif re.search(r"(power|leistung)", i["text"]) and i["unit"] in ("kw", "w"):
            s += 4
        return s

    def _score_charge_log(i: dict[str, Any]) -> int:
        attrs = i["attrs"]
        s = 0
        if any(k in attrs for k in ("energyConsumed", "energyTransferDuration", "chargerType")):
            s += 12
        if re.search(r"(energytransferlog|energy_transfer_log|charge_?log|last_?charg|letzter_?ladevorgang)", i["text"]):
            s += 10
        return s

    def _score_climate(i: dict[str, Any]) -> int:
        if re.search(r"(timer|schedule|temp|seat|sitz|wheel|lenkrad|defrost|window|fenster)", i["text"]):
            return 0
        if i["domain"] == "climate":
            return 12
        if i["domain"] in ("switch", "button"):
            eid_low = i["id"].lower()
            if eid_low.endswith("_ignition") or re.search(r"(remote[_\s]?start|fernstart)", i["text"]):
                return 9
            if re.search(r"(climate|hvac|precondition|klima|standklima|ac_)", i["text"]):
                return 7
        return 0

    def _score_climate_status(i: dict[str, Any]) -> int:
        return score_climate_status_candidate(i["domain"], i["text"])

    def _score_climate_remaining(i: dict[str, Any]) -> int:
        return score_climate_remaining_candidate(i["domain"], i["text"], i["unit"])

    def _score_climate_temp(i: dict[str, Any]) -> int:
        if i["domain"] != "number":
            return 0
        if re.search(r"(outside|ambient|battery|akku|aussen|außen)", i["text"]):
            return 0
        if re.search(r"(rcctemperature|target_?temp|climate_?temp|climatisation_?temp|zieltemp)", i["text"]):
            return 10
        if i["dc"] == "temperature" or i["unit"] in ("°c", "°f"):
            return 5
        return 0

    def _score_defrost_front(i: dict[str, Any]) -> int:
        if i["domain"] not in ("switch", "button"):
            return 0
        if re.search(r"(rear|heck|back|timer)", i["text"]):
            return 0
        if re.search(r"(rccdefrostfront|defrost_?front|front_?defrost|frontscheibe|windshield)", i["text"]):
            return 10
        return 0

    def _score_defrost_rear(i: dict[str, Any]) -> int:
        if i["domain"] not in ("switch", "button"):
            return 0
        if re.search(r"(front|windshield|timer)", i["text"]):
            return 0
        if re.search(r"(rccdefrostrear|defrost_?rear|rear_?defrost|heckscheibe|rear_?window)", i["text"]):
            return 10
        return 0

    def _score_seat_left(i: dict[str, Any]) -> int:
        if i["domain"] not in ("select", "switch", "number", "button"):
            return 0
        if re.search(r"(rear|hinten|back|timer|right|rechts|passenger|beifahrer)", i["text"]):
            return 0
        s = 0
        if re.search(
            r"(rccseatfrontleft|seat_?front_?left|front_?left_?seat|seat_?left|left_?seat|driver_?seat|fahrersitz|sitz.*links)",
            i["text"],
        ):
            s += 10
        if i["domain"] in ("select", "switch"):
            s += 2
        return s

    def _score_seat_right(i: dict[str, Any]) -> int:
        if i["domain"] not in ("select", "switch", "number", "button"):
            return 0
        if re.search(r"(rear|hinten|back|timer|left|links|driver|fahrer)", i["text"]):
            return 0
        s = 0
        if re.search(
            r"(rccseatfrontright|seat_?front_?right|front_?right_?seat|seat_?right|right_?seat|passenger_?seat|beifahrersitz|sitz.*rechts)",
            i["text"],
        ):
            s += 10
        if i["domain"] in ("select", "switch"):
            s += 2
        return s

    def _score_charge_limit(i: dict[str, Any]) -> int:
        if i["domain"] not in ("number", "sensor"):
            return 0
        if re.search(r"(current|amp|volt|power|kw|temp|seat|sitz|defrost|logentry)", i["text"]):
            return 0
        if not re.search(r"(charge_?limit|charging_?limit|target_?soc|ladelimit|max_?soc|soc_?limit)", i["text"]):
            return 0
        return 13 if i["domain"] == "number" else 9

    def _score_charge_switch(i: dict[str, Any]) -> int:
        if i["domain"] not in ("switch", "button"):
            return 0
        if re.search(r"(limit|door|flap|port|lock|schedule|timer|cable|plug|cancel|pause|stop)", i["text"]):
            return 0
        if re.search(r"(evstart|start_?charg|charging|charge|laden)", i["text"]):
            return 8 if i["domain"] == "switch" else 6
        return 0

    def _score_charge_pause(i: dict[str, Any]) -> int:
        if i["domain"] not in ("button", "switch"):
            return 0
        if re.search(r"(evpause|charge_?pause|pause_?charg|stop_?charg|lade.*pause|lade.*stop)", i["text"]):
            return 10
        return 0

    def _score_charge_reduced(i: dict[str, Any]) -> int:
        if i["domain"] not in ("switch", "select", "number"):
            return 0
        if re.search(r"(climate|klima|seat|sitz|defrost|lock|verriegel|target_?soc|limit_?soc|charge_?limit|ladelimit|dc|v2l|v2x|schedule|timer|logentry)", i["text"]):
            return 0
        if re.search(r"(reduced.*?(ac|charg|current)|reduziert.*?(lade|strom)|low_?current|ac_?current|charge_?current|charging_?current|ladestrom|max_?current)", i["text"]):
            return 11 if i["domain"] == "switch" else 9
        return 0


    def _score_v2x_status(i: dict[str, Any]) -> int:
        if re.search(r"(power|kw|energy|kwh|limit|time)", i["text"]):
            return 0
        if re.search(r"(v2l|v2h|v2g|v2x|discharge|discharging|entlad)", i["text"]):
            return 10 if i["domain"] in ("binary_sensor", "sensor") else 6
        return 0

    def _score_v2x_power(i: dict[str, Any]) -> int:
        if re.search(r"(energy|kwh|limit|status|time)", i["text"]):
            return 0
        if re.search(r"(v2l|v2h|v2g|v2x|discharge).*?(power|kw|watt)|entladeleistung", i["text"]):
            return 11
        return 0

    def _score_v2x_energy(i: dict[str, Any]) -> int:
        if re.search(r"(power|kw|limit|status)", i["text"]):
            return 0
        if re.search(r"(v2l|v2h|v2g|v2x|discharge).*?(energy|kwh)|entladeenergie", i["text"]):
            return 11
        return 0

    def _score_v2x_limit(i: dict[str, Any]) -> int:
        if re.search(r"(power|kw|energy|kwh)", i["text"]):
            return 0
        if re.search(r"(v2l|v2h|v2g|v2x|discharge).*?(limit|min|soc|cutoff)", i["text"]):
            return 11
        return 0

    def _score_lock(i: dict[str, Any]) -> int:
        if i["domain"] not in ("lock", "binary_sensor", "sensor"):
            return 0
        if re.search(r"(child|kind|charge|cable|plug|port|flap|trunk|boot|frunk|hood|bonnet|window|fenster|sunroof|roof|steer|wheel|glove)", i["text"]):
            return 0
        if i["domain"] == "lock":
            return 14
        s = 0
        if i["dc"] == "lock":
            s += 9
        if re.search(r"(door_?lock|central_?lock|vehicle_?lock|verriegel|abgeschlossen|schloss|locked)", i["text"]):
            s += 9
        return s

    def _score_outdoor_temp(i: dict[str, Any]) -> int:
        if any(b in i["text"] for b in ("battery", "akku", "cabin", "interior", "innen", "target", "ziel", "coolant", "motor", "oil", "tyre", "tire", "reifen")):
            return 0
        if any(k in i["text"] for k in ("outside_temp", "outdoor_temp", "ambient_temp", "exterior_temp", "aussentemp", "außentemp")):
            return 12
        if i["dc"] == "temperature" and any(k in i["text"] for k in ("outside", "outdoor", "ambient", "exterior", "aussen", "außen")):
            return 8
        return 0

    def _score_battery_cycles(i: dict[str, Any]) -> int:
        if i["domain"] != "sensor":
            return 0
        if re.search(r"(cycle|zyklen|charge_count|ladezyklen)", i["text"]):
            return 10
        return 0

    def _score_refresh_local(i: dict[str, Any]) -> int:
        if i["domain"] not in ("button", "script"):
            return 0
        txt = i["text"]
        if not re.search(r"(refresh|update|poll|sync|aktualisier)", txt):
            return 0
        if re.search(r"(local|lokal|cloud)", txt):
            return 25
        if re.search(r"(remote|force|wake|vehicle|fahrzeug)", txt):
            return 5
        return 15

    def _score_refresh_remote(i: dict[str, Any]) -> int:
        if i["domain"] not in ("button", "script"):
            return 0
        txt = i["text"]
        if re.search(r"(remote.*sync|remote.*refresh|force.*refresh|force.*update|wake.*sync|vehicle.*refresh)", txt):
            return 30
        if re.search(r"(remote|force|wake)", txt) and re.search(r"(refresh|update|poll|sync|aktualisier)", txt):
            return 25
        return 0

    candidates_map = {
        SENSOR_SOC: (sensors, _score_soc),
        SENSOR_RANGE: (sensors, _score_range),
        SENSOR_ODOMETER: (sensors, _score_odometer),
        SENSOR_IGNITION: (sensors_and_bin, _score_ignition),
        SENSOR_LOCATION: (items, lambda i: 10 if i["domain"] == "device_tracker" else 0),
        SENSOR_CHARGING: (sensors_and_bin, _score_charging),
        SENSOR_PLUG: (sensors_and_bin, _score_plug),
        SENSOR_POWER: (sensors, _score_power),
        SENSOR_CHARGE_LOG: (sensors, _score_charge_log),
        SENSOR_CHARGE_LIMIT: (items, _score_charge_limit),
        SENSOR_CHARGE_SWITCH: (items, _score_charge_switch),
        SENSOR_CHARGE_PAUSE: (items, _score_charge_pause),
        SENSOR_CHARGE_REDUCED: (items, _score_charge_reduced),
        SENSOR_CLIMATE: (items, _score_climate),
        SENSOR_CLIMATE_STATUS: (sensors_and_bin, _score_climate_status),
        SENSOR_CLIMATE_REMAINING: (sensors, _score_climate_remaining),
        SENSOR_CLIMATE_TEMP: (items, _score_climate_temp),
        SENSOR_DEFROST_FRONT: (items, _score_defrost_front),
        SENSOR_DEFROST_REAR: (items, _score_defrost_rear),
        SENSOR_SEAT_LEFT: (items, _score_seat_left),
        SENSOR_SEAT_RIGHT: (items, _score_seat_right),
        SENSOR_LOCK: (items, _score_lock),
        SENSOR_REFRESH: (items, _score_refresh_local),
        SENSOR_REMOTE_REFRESH: (items, _score_refresh_remote),
        SENSOR_IMAGE: (
            items,
            lambda i: 10 if i["domain"] == "image" else (6 if i["domain"] == "camera" else 0),
        ),
        SENSOR_V2X_STATUS: (sensors_and_bin, _score_v2x_status),
        SENSOR_V2X_POWER: (sensors, _score_v2x_power),
        SENSOR_V2X_ENERGY: (sensors, _score_v2x_energy),
        SENSOR_V2X_LIMIT: (items, _score_v2x_limit),
        SENSOR_BATTERY_CYCLES: (sensors, _score_battery_cycles),
        SENSOR_OUTDOOR_TEMP: (sensors, _score_outdoor_temp),
    }

    for key, (pool, scorer) in candidates_map.items():
        matched = _pick_best(pool, scorer)
        if matched:
            found[key] = matched

    if found.get(SENSOR_REMOTE_REFRESH) and found.get(SENSOR_REMOTE_REFRESH) == found.get(SENSOR_REFRESH):
        del found[SENSOR_REMOTE_REFRESH]

    return found


def discover_evcc_loadpoint_entities(hass: HomeAssistant, device_id: str) -> dict[str, str]:
    """Auto-discover ha-evcc (evcc_intg) loadpoint entities on a selected EVCC loadpoint device."""
    if not device_id or not hass:
        return {}

    ent_reg = er.async_get(hass)
    if ent_reg is None:
        return {}
    entries = er.async_entries_for_device(ent_reg, device_id, include_disabled_entities=False)

    items: list[dict[str, Any]] = []
    for entry in entries:
        if entry.hidden_by is not None:
            continue
        eid = entry.entity_id
        domain = eid.split(".", 1)[0]
        state_obj = hass.states.get(eid)
        attrs = dict(state_obj.attributes) if state_obj else {}
        friendly = attrs.get("friendly_name") or entry.name or entry.original_name or ""
        text = f"{eid} {friendly}".lower()
        items.append(
            {
                "id": eid,
                "domain": domain,
                "text": text,
                "dc": str(attrs.get("device_class") or entry.device_class or entry.original_device_class or "").lower(),
                "unit": str(attrs.get("unit_of_measurement") or entry.unit_of_measurement or "").lower(),
                "attrs": attrs,
            }
        )

    if not items:
        return {}

    sensors = [i for i in items if i["domain"] == "sensor"]
    bins_and_sensors = [i for i in items if i["domain"] in ("binary_sensor", "sensor")]

    def _s_mode(i: dict[str, Any]) -> int:
        if i["domain"] != "select":
            return 0
        if re.search(r"(phase|vehicle|limit|plan|smart_cost|battery)", i["text"]):
            return 0
        if re.search(r"(_mode$|mode|lademodus)", i["text"]):
            return 12
        return 0

    def _s_connected(i: dict[str, Any]) -> int:
        if re.search(r"(duration|time|energy|power|vehicle|limit)", i["text"]):
            return 0
        if re.search(r"(connected|verbunden|angesteckt)", i["text"]):
            return 12 if i["domain"] == "binary_sensor" else 8
        return 0

    def _s_charging(i: dict[str, Any]) -> int:
        if re.search(r"(mode|power|energy|current|duration|remaining|limit|plan|price|cost|solar|total|phase)", i["text"]):
            return 0
        if re.search(r"(_charging$|charging|ladend|lädt)", i["text"]):
            return 12 if i["domain"] == "binary_sensor" else 8
        return 0

    def _s_power(i: dict[str, Any]) -> int:
        if re.search(r"(max|min|limit|energy|kwh|total|remaining|solar|grid|home|battery|pv)", i["text"]):
            return 0
        s = 0
        if re.search(r"(charge_?power|ladeleistung)", i["text"]):
            s += 10
        elif re.search(r"(power|leistung)", i["text"]):
            s += 5
        if i["dc"] == "power" or i["unit"] in ("w", "kw"):
            s += 3
        return s

    def _s_session_energy(i: dict[str, Any]) -> int:
        if re.search(r"(total|import|remaining|limit|cost|price|solar|percent)", i["text"]):
            return 0
        if re.search(r"(charged_?energy|session_?energy|geladene_?energie)", i["text"]):
            return 12
        return 0

    def _s_total_energy(i: dict[str, Any]) -> int:
        if re.search(r"(session|remaining|limit|cost|price|solar)", i["text"]):
            return 0
        if re.search(r"(charge_?total_?import|total_?import|total_?energy|gesamt)", i["text"]):
            return 11
        return 0

    def _s_solar_pct(i: dict[str, Any]) -> int:
        if re.search(r"(session_?solar_?percentage|solar_?percentage|solar_?share|pv_?anteil|green_?share)", i["text"]):
            return 12
        if re.search(r"(solar|pv)", i["text"]) and i["unit"] == "%":
            return 8
        return 0

    def _s_session_price(i: dict[str, Any]) -> int:
        if re.search(r"(per_?kwh|limit|smart_?cost|forecast|co2)", i["text"]):
            return 0
        if re.search(r"(session_?price|session_?cost|ladekosten)", i["text"]):
            return 12
        return 0

    def _s_session_price_kwh(i: dict[str, Any]) -> int:
        if re.search(r"(limit|smart_?cost|forecast|co2)", i["text"]):
            return 0
        if re.search(r"(session_?price_?per_?kwh|price_?per_?kwh|effective_?price)", i["text"]):
            return 12
        return 0

    def _s_limit_soc(i: dict[str, Any]) -> int:
        if i["domain"] not in ("number", "select", "sensor"):
            return 0
        if re.search(r"(min_?soc|effective_?min|priority|buffer|battery)", i["text"]):
            return 0
        if re.search(r"(limit_?soc|effective_?limit_?soc|target_?soc|ladelimit)", i["text"]):
            return 12 if i["domain"] in ("number", "select") else 8
        return 0

    def _s_vehicle_name(i: dict[str, Any]) -> int:
        if i["domain"] not in ("select", "sensor"):
            return 0
        if re.search(r"(soc|range|odometer|limit|plan|detection|status|min|max|capacity)", i["text"]):
            return 0
        if re.search(r"(vehicle_?name|fahrzeug)", i["text"]):
            return 12 if i["domain"] == "select" else 9
        return 0

    def _s_phases(i: dict[str, Any]) -> int:
        if i["domain"] not in ("select", "number", "sensor"):
            return 0
        if re.search(r"(active|enabled|current)", i["text"]):
            return 0
        if re.search(r"(phases_?configured|configured_?phases|phasen)", i["text"]):
            return 12 if i["domain"] in ("select", "number") else 7
        return 0

    def _s_plan_active(i: dict[str, Any]) -> int:
        if re.search(r"(time|soc|energy|projected|overdue)", i["text"]):
            return 0
        if re.search(r"(plan_?active|ladeplan_?aktiv)", i["text"]):
            return 12 if i["domain"] == "binary_sensor" else 8
        return 0

    def _s_rem_dur(i: dict[str, Any]) -> int:
        if re.search(r"(energy|kwh|soc)", i["text"]):
            return 0
        if re.search(r"(charge_?remaining_?duration|remaining_?duration|restzeit)", i["text"]):
            return 12
        return 0

    evcc_map = {
        "evcc_mode_entity": (items, _s_mode),
        "evcc_connected_entity": (bins_and_sensors, _s_connected),
        "evcc_charging_entity": (bins_and_sensors, _s_charging),
        "evcc_power_entity": (sensors, _s_power),
        "evcc_session_energy_entity": (sensors, _s_session_energy),
        "evcc_total_energy_entity": (sensors, _s_total_energy),
        "evcc_solar_pct_entity": (sensors, _s_solar_pct),
        "evcc_session_price_entity": (sensors, _s_session_price),
        "evcc_session_price_per_kwh_entity": (sensors, _s_session_price_kwh),
        "evcc_limit_soc_entity": (items, _s_limit_soc),
        "evcc_vehicle_name_entity": (items, _s_vehicle_name),
        "evcc_phases_entity": (items, _s_phases),
        "evcc_plan_active_entity": (bins_and_sensors, _s_plan_active),
        "evcc_remaining_duration_entity": (sensors, _s_rem_dur),
    }

    found_evcc: dict[str, str] = {}
    for key, (pool, scorer) in evcc_map.items():
        matched = _pick_best(pool, scorer)
        if matched:
            found_evcc[key] = matched
    return found_evcc


def compute_capabilities(sensors: dict[str, str], hass: HomeAssistant | None = None) -> dict[str, bool]:
    """Derive active UI & backend capabilities strictly from configured sensors."""
    has = lambda k: bool(sensors.get(k))
    clim_id = sensors.get(SENSOR_CLIMATE, "")
    chg_id = sensors.get(SENSOR_CHARGING, "")
    chg_sw = sensors.get(SENSOR_CHARGE_SWITCH, "")

    has_power_attr = charging_entity_has_power_attr(hass, chg_id)
    has_charge_pause = has(SENSOR_CHARGE_PAUSE) or (has(SENSOR_CHARGE_SWITCH) and not chg_sw.startswith("button."))
    has_climate_any = any(
        has(k)
        for k in (
            SENSOR_CLIMATE,
            SENSOR_CLIMATE_STATUS,
            SENSOR_CLIMATE_TEMP,
            SENSOR_DEFROST_FRONT,
            SENSOR_DEFROST_REAR,
            SENSOR_SEAT_LEFT,
            SENSOR_SEAT_RIGHT,
        )
    )
    has_charge_any = any(
        has(k)
        for k in (
            SENSOR_CHARGING,
            SENSOR_POWER,
            SENSOR_CHARGE_LOG,
            SENSOR_PLUG,
            SENSOR_CHARGE_LIMIT,
            SENSOR_CHARGE_SWITCH,
            SENSOR_CHARGE_PAUSE,
            SENSOR_CHARGE_REDUCED,
            SENSOR_SOC,
        )
    )

    return {
        "hero": True,
        "battery": has(SENSOR_SOC),
        "range": has(SENSOR_RANGE),
        "trips": has(SENSOR_ODOMETER),
        "consumption": has(SENSOR_ODOMETER) and has(SENSOR_SOC),
        "climate": has_climate_any,
        "climate_control": has(SENSOR_CLIMATE),
        "climate_status": has(SENSOR_CLIMATE_STATUS),
        "climate_remaining": has(SENSOR_CLIMATE_REMAINING),
        "climate_temp": has(SENSOR_CLIMATE_TEMP) or clim_id.startswith("climate."),
        "defrost_front": has(SENSOR_DEFROST_FRONT),
        "defrost_rear": has(SENSOR_DEFROST_REAR),
        "seat_left": has(SENSOR_SEAT_LEFT),
        "seat_right": has(SENSOR_SEAT_RIGHT),
        "camping_mode": has(SENSOR_CLIMATE),
        "charge": has_charge_any,
        "charge_power": has(SENSOR_POWER) or has_power_attr,
        "charge_log": has(SENSOR_CHARGE_LOG),
        "charge_control": has(SENSOR_CHARGE_SWITCH) or has(SENSOR_CHARGE_PAUSE),
        "charge_pause": has_charge_pause,
        "charge_reduced": has(SENSOR_CHARGE_REDUCED),
        "charge_limit": has(SENSOR_CHARGE_LIMIT),
        "ha_charge_limit": has_charge_pause and has(SENSOR_SOC),
        "location": has(SENSOR_LOCATION),
        "lock": has(SENSOR_LOCK),
        "refresh": has(SENSOR_REFRESH) or has(SENSOR_SOC) or has(SENSOR_ODOMETER),
        "v2x": any(has(k) for k in (SENSOR_V2X_STATUS, SENSOR_V2X_POWER, SENSOR_V2X_ENERGY, SENSOR_V2X_LIMIT)),
        "battery_cycles": has(SENSOR_SOC) or has(SENSOR_BATTERY_CYCLES),
    }


def build_discovery_summary(
    detected: dict[str, str],
    lang: str = "en",
    hass: HomeAssistant | None = None,
) -> tuple[str, str, str]:
    """Create markdown bullet lists for detected, auto-provided (virtual), and missing sensors."""
    code = (lang or "en").lower().split("-")[0]
    if code not in ("de", "en", "fr", "es", "pt"):
        code = "en"
    lbl_key = "label_de" if code == "de" else "label_en"
    eff_key = "effect_de" if code == "de" else "effect_en"

    strings = {
        "de": {
            "power": "• Ladeleistung: automatisch aus Attribut `chargePowerKw` von `{cid}` (kW-Sensor wird erstellt)",
            "limit": "• HA-Ladelimit: automatisch von EV Cockpit bereitgestellt (pausiert über `{src}`)",
            "camp": "• Camping-Modus & Klima-Timer: nativ von EV Cockpit verwaltet (inkl. 11-%-Akku-Schutz)",
            "poll": "• AC/DC-Ladekurven-Intervall: automatisch dynamisch (DC 30 s / AC 5 Min)",
            "no_det": "Keine Sensoren automatisch erkannt.",
            "no_auto": "Keine zusätzlichen virtuellen Funktionen.",
            "no_miss": "Keine fehlenden Sensoren!",
        },
        "en": {
            "power": "• Charging Power: extracted from `chargePowerKw` attribute of `{cid}`",
            "limit": "• HA Charge Limit: auto-provided by EV Cockpit (pauses via `{src}`)",
            "camp": "• Camping Mode & Climate Timer: managed natively by EV Cockpit (incl. 11% battery cutoff)",
            "poll": "• AC/DC Polling Interval: dynamic (DC 30s / AC 5m)",
            "no_det": "No sensors auto-detected.",
            "no_auto": "None.",
            "no_miss": "No missing sensors!",
        },
        "fr": {
            "power": "• Puissance de charge : extraite automatiquement de `chargePowerKw` sur `{cid}`",
            "limit": "• Limite de charge HA : fournie par EV Cockpit (pause via `{src}`)",
            "camp": "• Mode Camping & Minuterie climatisation : gérés nativement par EV Cockpit",
            "poll": "• Intervalle AC/DC : dynamique (DC 30 s / AC 5 min)",
            "no_det": "Aucun capteur détecté automatiquement.",
            "no_auto": "Aucune fonction virtuelle supplémentaire.",
            "no_miss": "Aucun capteur manquant !",
        },
        "es": {
            "power": "• Potencia de carga: extraída automáticamente de `chargePowerKw` en `{cid}`",
            "limit": "• Límite de carga HA: proporcionado por EV Cockpit (pausa mediante `{src}`)",
            "camp": "• Modo Camping y Temporizador de clima: gestionados nativamente por EV Cockpit",
            "poll": "• Intervalo AC/DC: dinámico (DC 30 s / AC 5 min)",
            "no_det": "No se detectaron sensores automáticamente.",
            "no_auto": "Ninguna.",
            "no_miss": "¡No faltan sensores!",
        },
        "pt": {
            "power": "• Potência de carregamento: extraída automaticamente de `chargePowerKw` em `{cid}`",
            "limit": "• Limite de carregamento HA: fornecido pelo EV Cockpit (pausa via `{src}`)",
            "camp": "• Modo Camping e Temporizador de climatização: geridos nativamente pelo EV Cockpit",
            "poll": "• Intervalo AC/DC: dinâmico (DC 30 s / AC 5 min)",
            "no_det": "Nenhum sensor detetado automaticamente.",
            "no_auto": "Nenhuma função virtual adicional.",
            "no_miss": "Não faltam sensores!",
        },
    }[code]

    caps = compute_capabilities(detected, hass=hass)
    chg_id = detected.get(SENSOR_CHARGING, "")
    has_power_attr = charging_entity_has_power_attr(hass, chg_id)

    found_lines: list[str] = []
    auto_lines: list[str] = []
    missing_lines: list[str] = []

    for key in SENSOR_KEYS:
        meta = SENSOR_META[key]
        label = meta[lbl_key]
        effect = meta[eff_key]
        eid = detected.get(key)

        if eid:
            found_lines.append(f"• {label}: `{eid}`")
            continue

        if key == SENSOR_POWER and has_power_attr:
            auto_lines.append(strings["power"].format(cid=chg_id))
            continue

        if key == SENSOR_CHARGE_LIMIT and caps.get("ha_charge_limit"):
            pause_src = detected.get(SENSOR_CHARGE_PAUSE) or detected.get(SENSOR_CHARGE_SWITCH)
            auto_lines.append(strings["limit"].format(src=pause_src))
            continue

        if key == SENSOR_CLIMATE_STATUS and detected.get(SENSOR_CLIMATE, "").startswith("climate."):
            continue

        if key == SENSOR_CLIMATE_REMAINING:
            continue

        missing_lines.append(f"• {label} ({effect})")

    if caps.get("camping_mode"):
        auto_lines.append(strings["camp"])
    if detected.get(SENSOR_CHARGING):
        auto_lines.append(strings["poll"])

    detected_str = "\n".join(found_lines) if found_lines else strings["no_det"]
    auto_str = "\n".join(auto_lines) if auto_lines else strings["no_auto"]
    missing_str = "\n".join(missing_lines) if missing_lines else strings["no_miss"]
    return detected_str, auto_str, missing_str


def discover_vehicle_status_entities(hass: HomeAssistant, device_id: str | None) -> list[dict[str, str]]:
    """Auto-discover brand-agnostic doors, windows, sunroof, tires, washer fluid & DTC entities on a vehicle device."""
    if not device_id:
        return []
    ent_reg = er.async_get(hass)
    entries = er.async_entries_for_device(ent_reg, device_id, include_disabled_entities=False)
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for ent in entries:
        if ent.platform == "ev_cockpit" or ent.disabled_by is not None:
            continue
        eid = ent.entity_id
        if eid in seen:
            continue
        dom = ent.domain or (eid.split(".", 1)[0] if "." in eid else "")
        if dom not in ("binary_sensor", "sensor"):
            continue
        st = hass.states.get(eid)
        dc = str((st.attributes.get("device_class") if st else None) or ent.device_class or ent.original_device_class or "")
        unit = str((st.attributes.get("unit_of_measurement") if st else None) or ent.unit_of_measurement or "")
        name = str((st.attributes.get("friendly_name") if st else None) or ent.name or ent.original_name or eid)
        cls = classify_status_entity(eid, name=name, domain=dom, device_class=dc, unit=unit)
        if cls is None:
            continue
        group, slot = cls
        seen.add(eid)
        out.append({"entity_id": eid, "group": group, "slot": slot, "name": name[:64]})
    return out


def discover_wallbox_entities(hass: HomeAssistant, device_id: str | None) -> dict[str, str]:
    """Auto-discover read-only wallbox entities (go-e & generic brands) from a selected HA device."""
    if not device_id:
        return {}
    ent_reg = er.async_get(hass)
    items: list[dict[str, Any]] = []
    for entry in er.async_entries_for_device(ent_reg, device_id):
        if entry.disabled_by is not None or entry.platform == "ev_cockpit":
            continue
        eid = entry.entity_id
        domain = eid.split(".", 1)[0] if "." in eid else ""
        if domain not in ("sensor", "binary_sensor"):
            continue
        state_obj = hass.states.get(eid)
        attrs = dict(state_obj.attributes) if state_obj else {}
        friendly = attrs.get("friendly_name") or entry.name or entry.original_name or ""
        items.append(
            {
                "id": eid,
                "domain": domain,
                "text": f"{eid} {friendly}".lower(),
                "dc": str(attrs.get("device_class") or entry.device_class or entry.original_device_class or "").lower(),
                "unit": str(attrs.get("unit_of_measurement") or entry.unit_of_measurement or "").lower(),
            }
        )
    if not items:
        return {}
    roles = (
        "home_wallbox_status_entity",
        "home_wallbox_connected_entity",
        "home_wallbox_power_entity",
        "home_wallbox_session_energy_entity",
        "home_wallbox_energy_entity",
        "home_solar_share_entity",
    )
    found: dict[str, str] = {}
    for role in roles:
        matched = _pick_best(items, lambda it, r=role: score_wallbox_entity(r, it))
        if matched:
            found[role] = matched
    return found
