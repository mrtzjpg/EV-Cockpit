"""WebSocket API connecting ev-hero-card.js with the EV Cockpit Python backend."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .coordinator import EvCockpitManager


def _get_managers(hass: HomeAssistant) -> dict[str, EvCockpitManager]:
    return hass.data.get(DOMAIN, {}).get("managers", {})


def _resolve_manager(hass: HomeAssistant, entry_id: str | None) -> EvCockpitManager | None:
    managers = _get_managers(hass)
    if entry_id and entry_id in managers:
        return managers[entry_id]
    if len(managers) == 1:
        return next(iter(managers.values()))
    return None


@callback
def async_register_websocket_commands(hass: HomeAssistant) -> None:
    """Register all EV Cockpit WebSocket commands once."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("ws_registered"):
        return
    websocket_api.async_register_command(hass, ws_list_entries)
    websocket_api.async_register_command(hass, ws_get_data)
    websocket_api.async_register_command(hass, ws_update_charge)
    websocket_api.async_register_command(hass, ws_update_charge_cost)
    websocket_api.async_register_command(hass, ws_save_abos)
    websocket_api.async_register_command(hass, ws_delete_item)
    domain_data["ws_registered"] = True


@websocket_api.websocket_command({vol.Required("type"): "ev_cockpit/list_entries"})
@callback
def ws_list_entries(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    managers = _get_managers(hass)
    entries = [mgr.to_summary_payload() for mgr in managers.values()]
    connection.send_result(msg["id"], {"entries": entries})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/get_data",
        vol.Required("entry_id"): str,
    }
)
@callback
def ws_get_data(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _get_managers(hass).get(msg["entry_id"])
    if not mgr:
        connection.send_error(msg["id"], "not_found", f"EV Cockpit entry {msg['entry_id']} not found")
        return
    connection.send_result(msg["id"], mgr.to_full_payload())


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/update_charge",
        vol.Required("entry_id"): str,
        vol.Required("charge_id"): str,
        vol.Optional("cost"): vol.Coerce(float),
        vol.Optional("location"): str,
    }
)
@websocket_api.async_response
async def ws_update_charge(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    ok = await mgr.storage.async_update_charge(
        msg["charge_id"],
        cost=msg.get("cost"),
        location=msg.get("location"),
    )
    if ok:
        mgr.notify_listeners()
    connection.send_result(msg["id"], {"updated": ok, "charges": mgr.storage.charges})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/update_charge_cost",
        vol.Optional("entry_id", default=""): str,
        vol.Optional("charge_key", default=""): str,
        vol.Required("date"): str,
        vol.Optional("time", default=""): str,
        vol.Required("kwh"): vol.Coerce(float),
        vol.Required("cost"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_update_charge_cost(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    ok = await mgr.storage.async_update_charge_by_match(
        date=msg["date"],
        time=msg.get("time", ""),
        kwh=float(msg["kwh"]),
        cost=float(msg["cost"]),
    )
    if ok:
        mgr.notify_listeners()
    connection.send_result(msg["id"], {"updated": ok})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/save_abos",
        vol.Optional("entry_id", default=""): str,
        vol.Required("abos"): list,
        vol.Optional("monthly_abo_cost"): vol.Coerce(float),
        vol.Optional("total_abo_cost"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_save_abos(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    await mgr.storage.async_set_setting("abos", list(msg["abos"]))
    if msg.get("monthly_abo_cost") is not None:
        mgr.monthly_abo_cost = max(0.0, round(float(msg["monthly_abo_cost"]), 2))
    mgr.notify_listeners()
    connection.send_result(msg["id"], {"saved": True, "abos": mgr.storage.settings.get("abos", [])})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/delete_item",
        vol.Required("entry_id"): str,
        vol.Required("kind"): vol.In(["charge", "trip"]),
        vol.Required("item_id"): str,
    }
)
@websocket_api.async_response
async def ws_delete_item(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    ok = await mgr.storage.async_delete_item(msg["kind"], msg["item_id"])
    if ok:
        mgr.notify_listeners()
    connection.send_result(msg["id"], {"deleted": ok})
