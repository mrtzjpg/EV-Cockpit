"""EV Cockpit integration for Home Assistant."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api as ha_ws
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.typing import ConfigType

from .const import (
    DOMAIN,
    FRONTEND_ADMIN_JS_FILENAME,
    FRONTEND_ADMIN_JS_URL,
    FRONTEND_CACHE_BUST,
    FRONTEND_JS_FILENAME,
    FRONTEND_JS_URL,
    FRONTEND_VENDOR_URL,
    PLATFORMS,
)
from .coordinator import EvCockpitManager
from .diagnostics import install_log_ring_handler
from .logic.import_paths import resolve_allowed_import_path
from .websocket_api import async_register_websocket_commands
from .ws_wrapped import ws_get_diagnostics

_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_IMPORT_JSON = "import_json"
SERVICE_IMPORT_SCHEMA = vol.Schema(
    {
        vol.Optional("entry_id"): str,
        vol.Optional("trips_path"): str,
        vol.Optional("charges_path"): str,
    }
)

SERVICE_RECALCULATE = "recalculate_history"
SERVICE_RECALCULATE_SCHEMA = vol.Schema(
    {
        vol.Optional("entry_id"): str,
        vol.Optional("days", default=10): vol.All(vol.Coerce(int), vol.Range(min=1, max=365)),
        vol.Optional("force", default=True): bool,
    }
)

SERVICE_REFRESH_NAMES = "refresh_trip_names"
SERVICE_REFRESH_NAMES_SCHEMA = vol.Schema(
    {
        vol.Optional("entry_id"): str,
        vol.Optional("force", default=True): bool,
    }
)

SERVICE_WINTER_TIRES_RETRO = "set_winter_tires_retroactive"
SERVICE_WINTER_TIRES_RETRO_SCHEMA = vol.Schema(
    {
        vol.Optional("entry_id"): str,
        vol.Required("enabled", default=True): bool,
        vol.Required("since_date"): str,
        vol.Optional("until_date", default=""): str,
    }
)

SERVICE_BACKFILL_WEATHER = "backfill_trip_weather"
SERVICE_BACKFILL_WEATHER_SCHEMA = vol.Schema(
    {
        vol.Optional("entry_id"): str,
        vol.Optional("force", default=False): bool,
    }
)


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Serve and auto-register the bundled ev-hero-card.js Lovelace resource."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("frontend_registered"):
        return

    js_path = Path(__file__).parent / "frontend" / FRONTEND_JS_FILENAME
    if not js_path.exists():
        _LOGGER.warning("EV Cockpit frontend file missing: %s", js_path)
        return

    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(FRONTEND_JS_URL, str(js_path), cache_headers=False)]
        )
    except Exception:
        # Fallback for older HA versions
        hass.http.register_static_path(FRONTEND_JS_URL, str(js_path), cache_headers=False)

    add_extra_js_url(hass, f"{FRONTEND_JS_URL}?v={FRONTEND_CACHE_BUST}")

    admin_js_path = Path(__file__).parent / "frontend" / FRONTEND_ADMIN_JS_FILENAME
    if admin_js_path.exists():
        try:
            await hass.http.async_register_static_paths(
                [StaticPathConfig(FRONTEND_ADMIN_JS_URL, str(admin_js_path), cache_headers=False)]
            )
        except Exception:
            hass.http.register_static_path(FRONTEND_ADMIN_JS_URL, str(admin_js_path), cache_headers=False)
        add_extra_js_url(hass, f"{FRONTEND_ADMIN_JS_URL}?v={FRONTEND_CACHE_BUST}")

    vendor_path = Path(__file__).parent / "frontend" / "vendor"
    if vendor_path.exists():
        try:
            await hass.http.async_register_static_paths(
                [StaticPathConfig(FRONTEND_VENDOR_URL, str(vendor_path), cache_headers=True)]
            )
        except Exception:
            hass.http.register_static_path(FRONTEND_VENDOR_URL, str(vendor_path), cache_headers=True)

    domain_data["frontend_registered"] = True
    _LOGGER.info("EV Cockpit frontend registered at %s?v=%s", FRONTEND_JS_URL, FRONTEND_CACHE_BUST)


async def _async_register_services(hass: HomeAssistant) -> None:
    """Register optional helper services (e.g. one-time JSON migration)."""
    if hass.services.has_service(DOMAIN, SERVICE_IMPORT_JSON):
        return

    def _read_json_list(path_str: str) -> list[dict[str, Any]]:
        found, status = resolve_allowed_import_path(
            path_str,
            hass.config.config_dir,
            hass.config.is_allowed_path,
        )
        if status == "empty":
            return []
        if status == "disallowed":
            raise HomeAssistantError("Path is not allowed by Home Assistant configuration.")
        if found is None:
            raise HomeAssistantError("JSON file not found in allowed paths.")
        try:
            data = json.loads(found.read_text(encoding="utf-8"))
        except Exception as err:
            _LOGGER.warning("EV Cockpit import_json: failed parsing JSON file %s: %s", found, err)
            raise HomeAssistantError("Failed to parse JSON file.") from err
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            for key in ("trips", "charges", "sessions", "fahrten", "data", "items"):
                if isinstance(data.get(key), list):
                    return [x for x in data[key] if isinstance(x, dict)]
        return []

    async def handle_import(call: ServiceCall) -> None:
        managers: dict[str, EvCockpitManager] = hass.data.get(DOMAIN, {}).get("managers", {})
        if not managers:
            return
        entry_id = call.data.get("entry_id")
        mgr = managers.get(entry_id) if entry_id else next(iter(managers.values()))
        if not mgr:
            _LOGGER.warning("EV Cockpit import_json: entry_id %s not found", entry_id)
            return

        trips_path = call.data.get("trips_path")
        charges_path = call.data.get("charges_path")
        imported_trips = 0
        imported_charges = 0

        if trips_path:
            rows = await hass.async_add_executor_job(_read_json_list, trips_path)
            if not rows:
                raise HomeAssistantError("Trips JSON contained no trip objects.")
            for row in rows:
                item = dict(row)
                if not item.get("id") and item.get("ts"):
                    item["id"] = str(item["ts"])
                await mgr.storage.async_add_trip(item)
                imported_trips += 1
            _LOGGER.info("Imported %d trips into EV Cockpit (%s) [total in store: %d]", imported_trips, mgr.vehicle_name, len(mgr.storage.trips))

        if charges_path:
            rows = await hass.async_add_executor_job(_read_json_list, charges_path)
            if not rows:
                raise HomeAssistantError("Charges JSON contained no charge objects.")
            for row in rows:
                item = dict(row)
                if not item.get("id") and item.get("ts"):
                    item["id"] = str(item["ts"])
                if item.get("cost") is not None:
                    item["costManual"] = True
                await mgr.storage.async_add_charge(item)
                imported_charges += 1
            _LOGGER.info("Imported %d charges into EV Cockpit (%s) [total in store: %d]", imported_charges, mgr.vehicle_name, len(mgr.storage.charges))

        await mgr.storage.async_save()
        mgr.notify_listeners()
        _LOGGER.info(
            "EV Cockpit import_json complete (%s): +%d trips (%d total), +%d charges (%d total)",
            mgr.vehicle_name,
            imported_trips,
            len(mgr.storage.trips),
            imported_charges,
            len(mgr.storage.charges),
        )

    async def handle_recalculate(call: ServiceCall) -> None:
        managers: dict[str, EvCockpitManager] = hass.data.get(DOMAIN, {}).get("managers", {})
        if not managers:
            return
        entry_id = call.data.get("entry_id")
        days = int(call.data.get("days", 10))
        force = bool(call.data.get("force", True))
        targets = [managers[entry_id]] if (entry_id and entry_id in managers) else list(managers.values())
        for mgr in targets:
            res = await mgr.async_run_migrations(force=force, history_days=days)
            _LOGGER.info("EV Cockpit recalculate_history (%s): %s", mgr.vehicle_name, res)

    async_register_admin_service(
        hass, DOMAIN, SERVICE_IMPORT_JSON, handle_import, schema=SERVICE_IMPORT_SCHEMA
    )
    if not hass.services.has_service(DOMAIN, SERVICE_RECALCULATE):
        async_register_admin_service(
            hass, DOMAIN, SERVICE_RECALCULATE, handle_recalculate, schema=SERVICE_RECALCULATE_SCHEMA
        )

    async def handle_refresh_names(call: ServiceCall) -> None:
        managers: dict[str, EvCockpitManager] = hass.data.get(DOMAIN, {}).get("managers", {})
        if not managers:
            return
        entry_id = call.data.get("entry_id")
        force = bool(call.data.get("force", True))
        targets = [managers[entry_id]] if (entry_id and entry_id in managers) else list(managers.values())
        for mgr in targets:
            mgr.schedule_trip_name_refresh(force=force)

    if not hass.services.has_service(DOMAIN, SERVICE_REFRESH_NAMES):
        async_register_admin_service(
            hass, DOMAIN, SERVICE_REFRESH_NAMES, handle_refresh_names, schema=SERVICE_REFRESH_NAMES_SCHEMA
        )

    async def handle_winter_tires_retro(call: ServiceCall) -> None:
        managers: dict[str, EvCockpitManager] = hass.data.get(DOMAIN, {}).get("managers", {})
        if not managers:
            return
        entry_id = call.data.get("entry_id")
        enabled = bool(call.data.get("enabled", True))
        since_date = str(call.data.get("since_date") or "").strip()[:10]
        until_date = str(call.data.get("until_date") or "").strip()[:10]
        targets = [managers[entry_id]] if (entry_id and entry_id in managers) else list(managers.values())
        for mgr in targets:
            res = await mgr.async_set_winter_tires(enabled, since_date=since_date, until_date=until_date or None)
            _LOGGER.info("EV Cockpit set_winter_tires_retroactive (%s): %s", mgr.vehicle_name, res)

    if not hass.services.has_service(DOMAIN, SERVICE_WINTER_TIRES_RETRO):
        async_register_admin_service(
            hass, DOMAIN, SERVICE_WINTER_TIRES_RETRO, handle_winter_tires_retro, schema=SERVICE_WINTER_TIRES_RETRO_SCHEMA
        )

    async def handle_backfill_weather(call: ServiceCall) -> None:
        managers: dict[str, EvCockpitManager] = hass.data.get(DOMAIN, {}).get("managers", {})
        if not managers:
            return
        entry_id = call.data.get("entry_id")
        force = bool(call.data.get("force", False))
        targets = [managers[entry_id]] if (entry_id and entry_id in managers) else list(managers.values())
        for mgr in targets:
            res = await mgr.async_backfill_trip_weather(force=force)
            _LOGGER.info("EV Cockpit backfill_trip_weather (%s): %s", mgr.vehicle_name, res)

    if not hass.services.has_service(DOMAIN, SERVICE_BACKFILL_WEATHER):
        async_register_admin_service(
            hass, DOMAIN, SERVICE_BACKFILL_WEATHER, handle_backfill_weather, schema=SERVICE_BACKFILL_WEATHER_SCHEMA
        )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Initialize global EV Cockpit components (WebSocket API, frontend, services)."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    domain_data.setdefault("managers", {})
    install_log_ring_handler()
    async_register_websocket_commands(hass)
    if not domain_data.get("diag_ws_registered"):
        ha_ws.async_register_command(hass, ws_get_diagnostics)
        domain_data["diag_ws_registered"] = True
    await _async_register_frontend(hass)
    await _async_register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up an EV Cockpit vehicle entry."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    domain_data.setdefault("managers", {})
    install_log_ring_handler()
    async_register_websocket_commands(hass)
    if not domain_data.get("diag_ws_registered"):
        ha_ws.async_register_command(hass, ws_get_diagnostics)
        domain_data["diag_ws_registered"] = True
    await _async_register_frontend(hass)
    await _async_register_services(hass)

    mgr = EvCockpitManager(hass, entry)
    await mgr.async_start()
    hass.data[DOMAIN]["managers"][entry.entry_id] = mgr

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an EV Cockpit vehicle entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    mgr: EvCockpitManager | None = hass.data.get(DOMAIN, {}).get("managers", {}).pop(entry.entry_id, None)
    if mgr:
        await mgr.async_stop()
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload entry when options / sensor mappings are updated."""
    await hass.config_entries.async_reload(entry.entry_id)
