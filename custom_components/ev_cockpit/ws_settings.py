"""Admin-only WebSocket commands for EV Cockpit in-card Settings."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant

from .const import (
    CONF_EVCC_DEVICE_ID,
    CONF_HOME_SOLAR_SHARE_ENTITY,
    CONF_HOME_TARIFF_ENTITY,
    CONF_HOME_WALLBOX_CONNECTED_ENTITY,
    CONF_HOME_WALLBOX_DEVICE_ID,
    CONF_HOME_WALLBOX_ENERGY_ENTITY,
    CONF_HOME_WALLBOX_POWER_ENTITY,
    CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY,
    CONF_HOME_WALLBOX_STATUS_ENTITY,
    CONF_PHONE_TRACKERS,
    CONF_SENSORS,
    CONF_VEHICLE_NAME,
    CONF_WEATHER_ENTITY,
    DOMAIN,
    SENSOR_KEYS,
    get_currency_symbol,
)
from .ev_catalog import get_catalog_select_options, get_profile
from .logic.settings_schema import build_settings_values, sanitize_settings_patch


def _resolve_mgr(hass: HomeAssistant, entry_id: str | None) -> Any:
    managers = hass.data.get(DOMAIN, {}).get("managers", {})
    if entry_id and entry_id in managers:
        return managers[entry_id]
    if len(managers) == 1:
        return next(iter(managers.values()))
    return None


def _get_unit_ctx(hass: HomeAssistant) -> tuple[bool, str, str, bool, str]:
    len_unit = str(getattr(hass.config.units, "length_unit", "") or "").strip().lower()
    is_imperial = len_unit in ("mi", "mile", "miles")
    currency_code = str(getattr(hass.config, "currency", "EUR") or "EUR").strip().upper()
    currency_symbol = get_currency_symbol(currency_code)
    temp_unit = str(getattr(hass.config.units, "temperature_unit", "°C") or "°C")
    is_fahrenheit = temp_unit.endswith("F")
    return is_imperial, currency_code, currency_symbol, is_fahrenheit, temp_unit


def _get_notify_services(hass: HomeAssistant) -> list[str]:
    services = hass.services.async_services().get("notify", {})
    return sorted(f"notify.{svc}" for svc in services.keys() if svc != "send_message")


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/get_settings",
        vol.Optional("entry_id", default=""): str,
    }
)
@websocket_api.async_response
async def ws_get_settings(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return whitelisted editable settings and UI metadata for admins."""
    mgr = _resolve_mgr(hass, msg.get("entry_id"))
    if not mgr or not getattr(mgr, "entry", None):
        connection.send_error(msg["id"], "not_found", "EV Cockpit entry not found")
        return

    entry = mgr.entry
    merged = {**entry.data, **entry.options}
    is_imperial, currency_code, currency_symbol, is_fahrenheit, temp_unit = _get_unit_ctx(hass)
    lang = str(getattr(hass.config, "language", "en") or "en").lower().split("-")[0]

    values = build_settings_values(
        merged,
        is_imperial=is_imperial,
        currency_code=currency_code,
        is_fahrenheit=is_fahrenheit,
        fallback_vehicle_name=str(entry.title or ""),
    )

    notify_opts = _get_notify_services(hass)
    cur_notify = str(values.get("notify_service") or "").strip()
    if cur_notify and cur_notify not in notify_opts:
        notify_opts.append(cur_notify)

    sensors_map = dict(merged.get(CONF_SENSORS) or {})
    sensor_count = len([v for v in sensors_map.values() if v])

    webhook_path = ""
    try:
        _, wid, _ = mgr.storage.ensure_friend_identity()
        if wid:
            webhook_path = f"/api/webhook/{wid}"
    except Exception:
        webhook_path = ""

    meta = {
        "currency_code": currency_code,
        "currency_symbol": currency_symbol,
        "is_imperial": is_imperial,
        "is_fahrenheit": is_fahrenheit,
        "temp_unit": temp_unit,
        "fuel_unit": f"{currency_symbol}/gal" if is_imperial else f"{currency_symbol}/L",
        "notify_services": notify_opts,
        "catalog_profiles": get_catalog_select_options(lang),
        "sensor_count": sensor_count,
        "sensor_total": len(SENSOR_KEYS),
        "webhook_path": webhook_path,
        "ha_config_url": f"/config/integrations/integration/{DOMAIN}",
        "linked_entities": {
            "home_tariff_entity": str(merged.get(CONF_HOME_TARIFF_ENTITY) or ""),
            "home_wallbox_device_id": str(merged.get(CONF_HOME_WALLBOX_DEVICE_ID) or ""),
            "home_wallbox_power_entity": str(merged.get(CONF_HOME_WALLBOX_POWER_ENTITY) or ""),
            "home_wallbox_energy_entity": str(merged.get(CONF_HOME_WALLBOX_ENERGY_ENTITY) or ""),
            "home_wallbox_session_energy_entity": str(merged.get(CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY) or ""),
            "home_wallbox_status_entity": str(merged.get(CONF_HOME_WALLBOX_STATUS_ENTITY) or ""),
            "home_wallbox_connected_entity": str(merged.get(CONF_HOME_WALLBOX_CONNECTED_ENTITY) or ""),
            "home_solar_share_entity": str(merged.get(CONF_HOME_SOLAR_SHARE_ENTITY) or ""),
            "evcc_loadpoint_device_id": str(merged.get(CONF_EVCC_DEVICE_ID) or ""),
            "weather_entity": str(merged.get(CONF_WEATHER_ENTITY) or ""),
            "phone_tracker_entities": list(merged.get(CONF_PHONE_TRACKERS) or []),
        },
    }

    connection.send_result(
        msg["id"],
        {
            "ok": True,
            "entry_id": entry.entry_id,
            "vehicle_name": str(mgr.vehicle_name or entry.title or ""),
            "values": values,
            "meta": meta,
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/update_settings",
        vol.Optional("entry_id", default=""): str,
        vol.Required("updates"): dict,
    }
)
@websocket_api.async_response
async def ws_update_settings(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Validate and persist partial settings updates into config_entry.options."""
    mgr = _resolve_mgr(hass, msg.get("entry_id"))
    if not mgr or not getattr(mgr, "entry", None):
        connection.send_error(msg["id"], "not_found", "EV Cockpit entry not found")
        return

    entry = mgr.entry
    merged = {**entry.data, **entry.options}
    is_imperial, currency_code, _cur_sym, is_fahrenheit, _temp_unit = _get_unit_ctx(hass)

    clean = sanitize_settings_patch(
        msg["updates"],
        current=merged,
        is_imperial=is_imperial,
        currency_code=currency_code,
        profile_lookup=get_profile,
    )
    if not clean:
        connection.send_result(
            msg["id"],
            {
                "ok": True,
                "updated_keys": [],
                "reloading": False,
                "values": build_settings_values(
                    merged,
                    is_imperial=is_imperial,
                    currency_code=currency_code,
                    is_fahrenheit=is_fahrenheit,
                    fallback_vehicle_name=str(entry.title or ""),
                ),
            },
        )
        return

    new_options = {**merged, **clean}
    new_title = str(clean.get(CONF_VEHICLE_NAME) or entry.title or "").strip() or entry.title
    hass.config_entries.async_update_entry(entry, title=new_title, options=new_options)

    connection.send_result(
        msg["id"],
        {
            "ok": True,
            "updated_keys": list(clean.keys()),
            "reloading": True,
            "values": build_settings_values(
                new_options,
                is_imperial=is_imperial,
                currency_code=currency_code,
                is_fahrenheit=is_fahrenheit,
                fallback_vehicle_name=str(new_title or ""),
            ),
        },
    )
