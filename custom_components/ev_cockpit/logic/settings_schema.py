"""Pure validation schema and sanitizer for EV Cockpit in-card Settings."""
from __future__ import annotations

import math
import re
from collections.abc import Callable
from typing import Any

from .ice_math import (
    default_fuel_price_per_liter,
    fuel_price_from_display,
    fuel_price_to_display,
)

_TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?$")

EDITABLE_SETTINGS: dict[str, dict[str, Any]] = {
    # --- vehicle ---
    "name": {"cat": "vehicle", "type": "str", "max_len": 64, "default": "", "non_empty_fallback": True},
    "battery_capacity_kwh": {"cat": "vehicle", "type": "float", "min": 10.0, "max": 250.0, "default": 77.0, "round": 1},
    "avg_price_per_kwh": {"cat": "vehicle", "type": "float", "min": 0.0, "max": 2.0, "default": 0.49, "round": 3},
    "ac_charging_loss_pct": {"cat": "vehicle", "type": "float", "min": 0.0, "max": 30.0, "default": 10.0, "round": 1},
    "dc_charging_loss_pct": {"cat": "vehicle", "type": "float", "min": 0.0, "max": 20.0, "default": 5.0, "round": 1},
    "monthly_abo_cost": {"cat": "vehicle", "type": "float", "min": 0.0, "max": 200.0, "default": 0.0, "round": 2},
    "dynamic_charge_polling": {"cat": "vehicle", "type": "bool", "default": True},
    "dc_poll_interval": {"cat": "vehicle", "type": "int", "min": 15, "max": 120, "default": 30},
    "ac_poll_interval": {"cat": "vehicle", "type": "int", "min": 60, "max": 900, "default": 300},
    "driving_polling": {"cat": "vehicle", "type": "bool", "default": True},
    "driving_poll_interval": {"cat": "vehicle", "type": "int", "min": 60, "max": 900, "default": 300},
    "active_drive_refresh": {"cat": "vehicle", "type": "bool", "default": False},
    "active_drive_refresh_min_interval": {"cat": "vehicle", "type": "int", "min": 90, "max": 600, "default": 180},
    # --- climate ---
    "climate_lead_minutes": {"cat": "climate", "type": "int", "min": 5, "max": 90, "default": 30},
    "evening_prompt_enabled": {"cat": "climate", "type": "bool", "default": False},
    "evening_prompt_time": {"cat": "climate", "type": "time", "default": "20:30:00"},
    "frost_temp_threshold": {"cat": "climate", "type": "float", "min": -10.0, "max": 59.0, "default": 3.0, "round": 1},
    "low_battery_climate_guard": {"cat": "climate", "type": "bool", "default": False},
    "low_battery_climate_guard_soc": {"cat": "climate", "type": "int", "min": 5, "max": 25, "default": 11},
    # --- alerts ---
    "notify_service": {"cat": "alerts", "type": "str", "max_len": 120, "default": ""},
    "notification_url": {"cat": "alerts", "type": "str", "max_len": 200, "default": ""},
    "live_charge_notify": {"cat": "alerts", "type": "bool", "default": False},
    "live_climate_notify": {"cat": "alerts", "type": "bool", "default": False},
    "charge_complete_notify": {"cat": "alerts", "type": "bool", "default": False},
    "charge_notify_target_soc": {"cat": "alerts", "type": "int", "min": 50, "max": 100, "default": 80},
    "ac_power_drop_alert": {"cat": "alerts", "type": "bool", "default": False},
    "ac_power_drop_pct": {"cat": "alerts", "type": "int", "min": 10, "max": 60, "default": 25},
    "dc_corridor_alert": {"cat": "alerts", "type": "bool", "default": False},
    "dc_corridor_pct": {"cat": "alerts", "type": "int", "min": 10, "max": 50, "default": 20},
    "unlocked_alert": {"cat": "alerts", "type": "bool", "default": True},
    "unlocked_alert_minutes": {"cat": "alerts", "type": "int", "min": 1, "max": 60, "default": 5},
    "window_rain_alert": {"cat": "alerts", "type": "bool", "default": True},
    "wrapped_notify": {"cat": "alerts", "type": "bool", "default": True},
    "charge_limit_debounce_sec": {"cat": "vehicle", "type": "int", "min": 0, "max": 15, "default": 5},
    # --- costs ---
    "home_tariff_surcharge": {"cat": "costs", "type": "float", "min": -1.0, "max": 2.0, "default": 0.0, "round": 3},
    "home_smart_charge_enabled": {"cat": "costs", "type": "bool", "default": False},
    "ice_comparison_enabled": {"cat": "costs", "type": "bool", "default": True},
    "ice_fuel_type": {"cat": "costs", "type": "choice", "choices": ("petrol", "diesel"), "default": "petrol"},
    "ice_consumption_l_100km": {"cat": "costs", "type": "float", "min": 3.0, "max": 25.0, "default": 7.5, "round": 1},
    "ice_fuel_price_fallback": {"cat": "costs", "type": "fuel_price", "default": 1.75},
    "ice_country_code": {"cat": "costs", "type": "str", "max_len": 2, "default": "", "upper": True},
    "show_co2_savings": {"cat": "costs", "type": "bool", "default": True},
    "show_energy_equivalent": {"cat": "costs", "type": "bool", "default": True},
    "home_green_electricity": {"cat": "costs", "type": "bool", "default": False},
    # --- maps_eff ---
    "carto_api_key": {"cat": "maps_eff", "type": "str", "max_len": 200, "default": "", "secret": True},
    "here_api_key": {"cat": "maps_eff", "type": "str", "max_len": 200, "default": "", "secret": True},
    "here_monthly_limit": {"cat": "maps_eff", "type": "int", "min": 100, "max": 2500, "default": 2000},
    "vehicle_bt_match": {"cat": "maps_eff", "type": "str", "max_len": 80, "default": ""},
    "sub_odometer_enabled": {"cat": "maps_eff", "type": "bool", "default": True},
    "osrm_map_matching": {"cat": "maps_eff", "type": "bool", "default": True},
    "vehicle_weight_kg": {"cat": "maps_eff", "type": "float", "min": 900.0, "max": 4000.0, "default": 2100.0, "round": 0},
    "dc_base_avg_kw": {"cat": "maps_eff", "type": "float", "min": 25.0, "max": 350.0, "default": 95.0, "round": 1},
    "vehicle_profile_id": {"cat": "maps_eff", "type": "str", "max_len": 64, "default": "custom", "lower": True},
    "vehicle_has_heat_pump": {"cat": "maps_eff", "type": "bool", "default": True},
    "ref_urban_kwh_100": {"cat": "maps_eff", "type": "float", "min": 9.0, "max": 30.0, "default": 14.7, "round": 1},
    "ref_rural_kwh_100": {"cat": "maps_eff", "type": "float", "min": 10.0, "max": 32.0, "default": 16.7, "round": 1},
    "ref_motorway_kwh_100": {"cat": "maps_eff", "type": "float", "min": 14.0, "max": 40.0, "default": 23.1, "round": 1},
    "winter_tire_penalty_pct": {"cat": "maps_eff", "type": "float", "min": 0.0, "max": 15.0, "default": 6.0, "round": 1},
    "winter_tire_auto_calibrate": {"cat": "maps_eff", "type": "bool", "default": False},
    "score_calibration_factor": {"cat": "maps_eff", "type": "float", "min": 0.85, "max": 1.15, "default": 1.0, "round": 2},
    # --- integrations ---
    "abrp_enabled": {"cat": "integrations", "type": "bool", "default": False},
    "abrp_token": {"cat": "integrations", "type": "str", "max_len": 200, "default": "", "secret": True},
    "abrp_api_key": {
        "cat": "integrations",
        "type": "str",
        "max_len": 200,
        "default": "32b2162f-9599-4647-8139-66e9f9528370",
    },
    "abrp_interval": {"cat": "integrations", "type": "int", "min": 30, "max": 900, "default": 300},
    "friends_enabled": {"cat": "integrations", "type": "bool", "default": False},
    "friend_nickname": {"cat": "integrations", "type": "str", "max_len": 32, "default": ""},
    "friend_vehicle_label": {"cat": "integrations", "type": "str", "max_len": 48, "default": ""},
    "friend_share_secret": {"cat": "integrations", "type": "str", "max_len": 120, "default": "", "secret": True},
    "friend_webhook_urls": {"cat": "integrations", "type": "str", "max_len": 1500, "default": ""},
    "friend_mqtt_enabled": {"cat": "integrations", "type": "bool", "default": False},
    "friend_mqtt_topic": {
        "cat": "integrations",
        "type": "str",
        "max_len": 120,
        "default": "ev_cockpit/friends",
        "strip_slashes": True,
        "non_empty_fallback": True,
    },
}


def _parse_finite_float(val: Any) -> float | None:
    if isinstance(val, bool) or val is None or val == "":
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _normalize_time(val: Any, fallback: str) -> str:
    raw = str(val or "").strip()
    m = _TIME_RE.match(raw)
    if not m:
        return fallback
    hh = int(m.group(1))
    mm = int(m.group(2))
    ss = int(m.group(3)) if m.group(3) is not None else 0
    return f"{hh:02d}:{mm:02d}:{ss:02d}"


def _coerce_bool(val: Any) -> bool | None:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)) and val in (0, 1):
        return bool(val)
    if isinstance(val, str):
        low = val.strip().lower()
        if low in ("true", "1", "yes", "on"):
            return True
        if low in ("false", "0", "no", "off"):
            return False
    return None


def _sanitize_str(val: Any, spec: dict[str, Any], fallback: str) -> str:
    text = str("" if val is None else val).strip()
    if spec.get("strip_slashes"):
        text = text.strip("/")
    if spec.get("upper"):
        text = text.upper()
    if spec.get("lower"):
        text = text.lower()
    text = text[: int(spec.get("max_len", 200))]
    if not text and spec.get("non_empty_fallback"):
        return fallback
    return text


def build_settings_values(
    merged: dict[str, Any],
    *,
    is_imperial: bool = False,
    currency_code: str = "EUR",
    is_fahrenheit: bool = False,
    fallback_vehicle_name: str = "",
) -> dict[str, Any]:
    """Return a clean, display-ready dictionary of all whitelisted settings."""
    out: dict[str, Any] = {}
    for key, spec in EDITABLE_SETTINGS.items():
        raw = merged.get(key)
        typ = spec["type"]
        default = spec["default"]

        if key == "frost_temp_threshold" and raw in (None, "") and is_fahrenheit:
            out[key] = 37.0
            continue

        if typ == "bool":
            parsed = _coerce_bool(raw)
            out[key] = default if parsed is None else parsed
        elif typ == "int":
            num = _parse_finite_float(raw)
            if num is None:
                out[key] = int(default)
            else:
                out[key] = int(max(spec["min"], min(spec["max"], round(num))))
        elif typ == "float":
            num = _parse_finite_float(raw)
            if num is None:
                val = float(default)
            else:
                val = max(float(spec["min"]), min(float(spec["max"]), num))
            rnd = spec.get("round")
            out[key] = round(val, int(rnd)) if rnd is not None else val
        elif typ == "fuel_price":
            num = _parse_finite_float(raw)
            per_liter = num if num is not None else default_fuel_price_per_liter(currency_code, is_imperial)
            out[key] = fuel_price_to_display(per_liter, is_imperial)
        elif typ == "time":
            out[key] = _normalize_time(raw, str(default))
        elif typ == "choice":
            s = str(raw or default).strip().lower()
            out[key] = s if s in spec["choices"] else default
        else:
            fb = fallback_vehicle_name if key == "name" else str(default)
            out[key] = _sanitize_str(raw, spec, fb)
    return out


def sanitize_settings_patch(
    raw_updates: dict[str, Any],
    *,
    current: dict[str, Any],
    is_imperial: bool = False,
    currency_code: str = "EUR",
    profile_lookup: Callable[[str], dict[str, Any] | None] | None = None,
) -> dict[str, Any]:
    """Validate and clamp a partial settings update against EDITABLE_SETTINGS."""
    if not isinstance(raw_updates, dict):
        return {}

    clean: dict[str, Any] = {}
    for key, raw in raw_updates.items():
        spec = EDITABLE_SETTINGS.get(key)
        if spec is None:
            continue
        typ = spec["type"]
        default = spec["default"]

        if typ == "bool":
            parsed = _coerce_bool(raw)
            if parsed is not None:
                clean[key] = parsed
        elif typ == "int":
            num = _parse_finite_float(raw)
            if num is not None:
                clean[key] = int(max(spec["min"], min(spec["max"], round(num))))
        elif typ == "float":
            num = _parse_finite_float(raw)
            if num is not None:
                val = max(float(spec["min"]), min(float(spec["max"]), num))
                rnd = spec.get("round")
                clean[key] = round(val, int(rnd)) if rnd is not None else val
        elif typ == "fuel_price":
            num = _parse_finite_float(raw)
            if num is not None:
                fb_min, fb_max = (1.0, 20.0) if is_imperial else (0.3, 6.0)
                clamped = max(fb_min, min(fb_max, num))
                clean[key] = fuel_price_from_display(clamped, is_imperial)
        elif typ == "time":
            prev_time = _normalize_time(current.get(key), str(default))
            clean[key] = _normalize_time(raw, prev_time)
        elif typ == "choice":
            s = str(raw or "").strip().lower()
            if s in spec["choices"]:
                clean[key] = s
        else:
            fb = str(current.get(key) or default)
            clean[key] = _sanitize_str(raw, spec, fb)

    # Auto-fill vehicle catalog specs when profile ID changes (unless caller explicitly overrode them)
    if "vehicle_profile_id" in clean and profile_lookup is not None:
        new_pid = str(clean["vehicle_profile_id"] or "").strip().lower()
        prev_pid = str(current.get("vehicle_profile_id") or "custom").strip().lower()
        if new_pid and new_pid != prev_pid:
            prof = profile_lookup(new_pid)
            if isinstance(prof, dict):
                autofill_map = {
                    "ref_urban_kwh_100": ("ref_urban", float),
                    "ref_rural_kwh_100": ("ref_rural", float),
                    "ref_motorway_kwh_100": ("ref_motorway_130", float),
                    "vehicle_has_heat_pump": ("has_heat_pump", bool),
                    "battery_capacity_kwh": ("usable_kwh", float),
                    "vehicle_weight_kg": ("weight_kg", float),
                    "dc_base_avg_kw": ("dc_avg_10_80_kw", float),
                }
                for target_key, (src_key, caster) in autofill_map.items():
                    if target_key not in clean and src_key in prof and prof[src_key] is not None:
                        clean[target_key] = caster(prof[src_key])

    return clean
