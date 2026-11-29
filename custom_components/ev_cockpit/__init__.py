"""EV Cockpit integration for Home Assistant."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, FRONTEND_JS_FILENAME, FRONTEND_JS_URL, PLATFORMS, VERSION
from .coordinator import EvCockpitManager
from .websocket_api import async_register_websocket_commands

_LOGGER = logging.getLogger(__name__)

SERVICE_IMPORT_JSON = "import_json"
SERVICE_IMPORT_SCHEMA = vol.Schema(
    {
        vol.Optional("entry_id"): str,
        vol.Optional("trips_path"): str,
        vol.Optional("charges_path"): str,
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

    add_extra_js_url(hass, f"{FRONTEND_JS_URL}?v={VERSION}")
    domain_data["frontend_registered"] = True
    _LOGGER.info("EV Cockpit frontend registered at %s?v=%s", FRONTEND_JS_URL, VERSION)


async def _async_register_services(hass: HomeAssistant) -> None:
    """Register optional helper services (e.g. one-time JSON migration)."""
    if hass.services.has_service(DOMAIN, SERVICE_IMPORT_JSON):
        return

    def _read_json_list(path_str: str) -> list[dict[str, Any]]:
        p = Path(path_str)
        if not p.is_absolute():
            p = Path(hass.config.path(path_str))
        if not p.exists():
            raise FileNotFoundError(f"Datei nicht gefunden: {p}")
        data = json.loads(p.read_text(encoding="utf-8"))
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

        if trips_path:
            rows = await hass.async_add_executor_job(_read_json_list, trips_path)
            for row in rows:
                await mgr.storage.async_add_trip(row)
            _LOGGER.info("Imported %d trips into EV Cockpit (%s)", len(rows), mgr.vehicle_name)

        if charges_path:
            rows = await hass.async_add_executor_job(_read_json_list, charges_path)
            for row in rows:
                await mgr.storage.async_add_charge(row)
            _LOGGER.info("Imported %d charges into EV Cockpit (%s)", len(rows), mgr.vehicle_name)

        mgr.notify_listeners()

    hass.services.async_register(
        DOMAIN, SERVICE_IMPORT_JSON, handle_import, schema=SERVICE_IMPORT_SCHEMA
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Initialize global EV Cockpit components (WebSocket API, frontend, services)."""
    hass.data.setdefault(DOMAIN, {}).setdefault("managers", {})
    async_register_websocket_commands(hass)
    await _async_register_frontend(hass)
    await _async_register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up an EV Cockpit vehicle entry."""
    hass.data.setdefault(DOMAIN, {}).setdefault("managers", {})
    async_register_websocket_commands(hass)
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
