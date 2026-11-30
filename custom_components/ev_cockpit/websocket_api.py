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
    websocket_api.async_register_command(hass, ws_set_cycle_baseline)
    websocket_api.async_register_command(hass, ws_set_consumption_baseline)
    websocket_api.async_register_command(hass, ws_log_v2x_session)
    websocket_api.async_register_command(hass, ws_merge_trips)
    websocket_api.async_register_command(hass, ws_unmerge_trip)
    websocket_api.async_register_command(hass, ws_refresh_trip_names)
    websocket_api.async_register_command(hass, ws_update_trip_meta)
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
        vol.Optional("charge_id", default=""): str,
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
    ok = False
    charge_id = str(msg.get("charge_id") or "").strip()
    if charge_id:
        ok = await mgr.storage.async_update_charge(
            charge_id=charge_id,
            cost=float(msg["cost"]),
        )
    if not ok:
        ok = await mgr.storage.async_update_charge_by_match(
            date=msg["date"],
            time=msg.get("time", ""),
            kwh=float(msg["kwh"]),
            cost=float(msg["cost"]),
        )
    if ok:
        await mgr.async_recompute_cost_ledger()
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
    mgr.monthly_abo_cost = mgr.compute_active_monthly_abo_cost()
    await mgr.async_recompute_cost_ledger()
    connection.send_result(msg["id"], {"saved": True, "abos": mgr.storage.settings.get("abos", []), "trips": mgr.storage.trips})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/delete_item",
        vol.Required("entry_id"): str,
        vol.Required("kind"): vol.In(["charge", "trip", "v2x"]),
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


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/set_cycle_baseline",
        vol.Optional("entry_id", default=""): str,
        vol.Required("cycles"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_set_cycle_baseline(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    info = await mgr.storage.async_set_cycle_baseline(
        cycles=float(msg["cycles"]),
        current_charged_kwh=mgr.storage.total_charged_kwh(),
    )
    mgr.notify_listeners()
    connection.send_result(msg["id"], {"updated": True, **info, "battery_cycles": mgr.compute_battery_cycles()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/log_v2x_session",
        vol.Optional("entry_id", default=""): str,
        vol.Required("session"): dict,
    }
)
@websocket_api.async_response
async def ws_log_v2x_session(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    await mgr.storage.async_add_v2x_session(dict(msg["session"]))
    mgr.notify_listeners()
    connection.send_result(msg["id"], {"saved": True, "v2x_sessions": mgr.storage.v2x_sessions})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/set_consumption_baseline",
        vol.Optional("entry_id", default=""): str,
        vol.Required("km"): vol.Coerce(float),
        vol.Required("kwh_per_100km"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_set_consumption_baseline(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    cur_km, cur_kwh = mgr.storage.total_trip_energy_totals()
    info = await mgr.storage.async_set_consumption_baseline(
        km=float(msg["km"]),
        kwh_per_100km=float(msg["kwh_per_100km"]),
        current_trip_km=cur_km,
        current_trip_kwh=cur_kwh,
    )
    mgr.notify_listeners()
    connection.send_result(
        msg["id"],
        {
            "updated": True,
            "consumption_baseline": info,
            "avg_consumption_kwh_100": mgr.compute_avg_consumption_kwh_per_100km(),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/merge_trips",
        vol.Optional("entry_id", default=""): str,
        vol.Required("trip_ids"): [str],
    }
)
@websocket_api.async_response
async def ws_merge_trips(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    merged = await mgr.async_merge_trips_by_ids(list(msg["trip_ids"]))
    if not merged:
        connection.send_error(msg["id"], "invalid_merge", "Trips could not be merged")
        return
    connection.send_result(msg["id"], {"merged": True, "trip": merged, "trips": mgr.storage.trips})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/unmerge_trip",
        vol.Optional("entry_id", default=""): str,
        vol.Required("trip_id"): str,
    }
)
@websocket_api.async_response
async def ws_unmerge_trip(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    ok = await mgr.async_unmerge_trip_by_id(str(msg["trip_id"]))
    if not ok:
        connection.send_error(msg["id"], "invalid_unmerge", "Trip could not be split")
        return
    connection.send_result(msg["id"], {"unmerged": True, "trips": mgr.storage.trips})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/refresh_trip_names",
        vol.Optional("entry_id", default=""): str,
        vol.Optional("force", default=True): bool,
    }
)
@websocket_api.async_response
async def ws_refresh_trip_names(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    force = bool(msg.get("force", True))
    cache = mgr._get_geo_cache()
    changed_now = 0
    for t in mgr.storage.trips:
        if mgr._apply_geo_to_trip_dict(t, cache, force=force):
            changed_now += 1
    if changed_now:
        await mgr.storage.async_save()
        mgr.notify_listeners()
    started = mgr.schedule_trip_name_refresh(force=force)
    connection.send_result(
        msg["id"],
        {
            "started": started,
            "running": bool(mgr._geo_running or started),
            "updated_cached": changed_now,
            "trips": mgr.storage.trips,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/update_trip_meta",
        vol.Optional("entry_id", default=""): str,
        vol.Required("trip_id"): str,
        vol.Optional("tags"): [str],
        vol.Optional("excluded_tags"): [str],
        vol.Optional("extra_costs"): list,
    }
)
@websocket_api.async_response
async def ws_update_trip_meta(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    updated = await mgr.storage.async_update_trip_meta(
        trip_id=str(msg["trip_id"]),
        tags=msg.get("tags"),
        extra_costs=msg.get("extra_costs"),
        excluded_tags=msg.get("excluded_tags"),
    )
    if not updated:
        connection.send_error(msg["id"], "not_found", "Trip not found")
        return
    await mgr.async_recompute_cost_ledger()
    connection.send_result(msg["id"], {"updated": True, "trip": updated, "trips": mgr.storage.trips})
