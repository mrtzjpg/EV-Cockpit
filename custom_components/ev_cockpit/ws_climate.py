"""WebSocket commands for EV Cockpit climate runtime and Camping Mode duration."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant

from .const import DOMAIN


def _resolve_mgr(hass: HomeAssistant, entry_id: str | None) -> Any:
    managers = hass.data.get(DOMAIN, {}).get("managers", {})
    if entry_id and entry_id in managers:
        return managers[entry_id]
    if len(managers) == 1:
        return next(iter(managers.values()))
    return None


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/set_climate_runtime",
        vol.Optional("entry_id", default=""): str,
        vol.Optional("duration_min"): vol.Any(None, vol.Coerce(int)),
        vol.Optional("target_time"): vol.Any(None, str),
        vol.Optional("extend_min"): vol.Any(None, vol.Coerce(int)),
        vol.Optional("clear", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_set_climate_runtime(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Set, extend, or clear a timed normal climate preconditioning session."""
    mgr = _resolve_mgr(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "EV Cockpit entry not found")
        return
    res = await mgr.async_set_climate_runtime(
        duration_min=msg.get("duration_min"),
        target_time=msg.get("target_time"),
        extend_min=msg.get("extend_min"),
        clear=bool(msg.get("clear", False)),
    )
    connection.send_result(msg["id"], {"ok": True, **res, "climate_stats": mgr._build_climate_stats_payload()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/set_camping_duration",
        vol.Optional("entry_id", default=""): str,
        vol.Required("duration_hours"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_set_camping_duration(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Set Camping Mode maximum duration in hours (0 = unlimited)."""
    mgr = _resolve_mgr(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "EV Cockpit entry not found")
        return
    await mgr.async_sync_camping_duration(float(msg["duration_hours"]))
    connection.send_result(msg["id"], {"ok": True, "climate_stats": mgr._build_climate_stats_payload()})
