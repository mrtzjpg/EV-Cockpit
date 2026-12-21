"""WebSocket API connecting ev-hero-card.js with the EV Cockpit Python backend."""
from __future__ import annotations

import json
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .coordinator import EvCockpitManager
from .ws_climate import ws_set_camping_duration, ws_set_climate_runtime
from .ws_settings import ws_get_settings, ws_update_settings
from .ws_wrapped import ws_get_wrapped, ws_set_charge_limit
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
    websocket_api.async_register_command(hass, ws_merge_charges)
    websocket_api.async_register_command(hass, ws_unmerge_charge)
    websocket_api.async_register_command(hass, ws_refresh_trip_names)
    websocket_api.async_register_command(hass, ws_update_trip_meta)
    websocket_api.async_register_command(hass, ws_set_tag_color)
    websocket_api.async_register_command(hass, ws_fetch_trip_elevation)
    websocket_api.async_register_command(hass, ws_set_dc_base_speed)
    websocket_api.async_register_command(hass, ws_get_range_map)
    websocket_api.async_register_command(hass, ws_rescan_sensors)
    websocket_api.async_register_command(hass, ws_set_winter_tires)
    websocket_api.async_register_command(hass, ws_backfill_weather)
    websocket_api.async_register_command(hass, ws_export_catalog_profile)
    websocket_api.async_register_command(hass, ws_sync_friends)
    websocket_api.async_register_command(hass, ws_import_friend_packet)
    websocket_api.async_register_command(hass, ws_delete_friend)
    websocket_api.async_register_command(hass, ws_update_charge_planner)
    websocket_api.async_register_command(hass, ws_clear_charge_planner_log)
    websocket_api.async_register_command(hass, ws_toggle_reduced_ac)
    websocket_api.async_register_command(hass, ws_resume_charging)
    websocket_api.async_register_command(hass, ws_set_dashboard_url)
    websocket_api.async_register_command(hass, ws_admin_action)
    websocket_api.async_register_command(hass, ws_set_climate_runtime)
    websocket_api.async_register_command(hass, ws_set_camping_duration)
    websocket_api.async_register_command(hass, ws_set_charge_limit)
    websocket_api.async_register_command(hass, ws_get_settings)
    websocket_api.async_register_command(hass, ws_update_settings)
    websocket_api.async_register_command(hass, ws_get_wrapped)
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
        vol.Optional("entry_id", default=""): str,
        vol.Required("charge_id"): str,
        vol.Optional("cost"): vol.Coerce(float),
        vol.Optional("gross_kwh"): vol.Coerce(float),
        vol.Optional("cpo"): str,
        vol.Optional("location"): str,
        vol.Optional("station_address"): str,
        vol.Optional("auto_resolve_address", default=False): bool,
        vol.Optional("green_power"): bool,
        vol.Optional("tags"): [str],
        vol.Optional("excluded_tags"): [str],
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
    ok = False
    has_addr_edit = "station_address" in msg or "cpo" in msg or bool(msg.get("auto_resolve_address"))
    if has_addr_edit:
        ok = await mgr.async_update_charge_address(
            msg["charge_id"],
            str(msg.get("station_address") or ""),
            auto_resolve=bool(msg.get("auto_resolve_address", False)),
            explicit_cpo=msg.get("cpo"),
            explicit_location=msg.get("location"),
        )
    has_meta_fields = any(
        k in msg
        for k in ("cost", "gross_kwh", "green_power", "tags", "excluded_tags")
    ) or (not has_addr_edit and "location" in msg)
    if has_meta_fields:
        ok_meta = await mgr.storage.async_update_charge(
            msg["charge_id"],
            cost=msg.get("cost"),
            gross_kwh=msg.get("gross_kwh"),
            location=None if has_addr_edit else msg.get("location"),
            green_power=msg.get("green_power"),
            tags=msg.get("tags"),
            excluded_tags=msg.get("excluded_tags"),
        )
        ok = ok or ok_meta
        if ok_meta:
            await mgr.async_recompute_cost_ledger()
    connection.send_result(msg["id"], {"updated": ok, "charges": mgr.storage.charges, "trips": mgr.storage.trips})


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
    connection.send_result(msg["id"], {"saved": True, "abos": mgr.storage.settings.get("abos", []), "charges": mgr.storage.charges, "trips": mgr.storage.trips})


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
    mgr._recompute_all_efficiency_scores()
    await mgr.storage.async_save()
    mgr.notify_listeners()
    connection.send_result(
        msg["id"],
        {
            "updated": True,
            "consumption_baseline": info,
            "avg_consumption_kwh_100": mgr.compute_avg_consumption_kwh_per_100km(),
            "efficiency": mgr._build_efficiency_summary_payload(),
            "trips": mgr.storage.trips,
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
        vol.Required("type"): "ev_cockpit/merge_charges",
        vol.Optional("entry_id", default=""): str,
        vol.Required("charge_ids"): [str],
        vol.Optional("fallback_charges"): list,
    }
)
@websocket_api.async_response
async def ws_merge_charges(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    fallback = msg.get("fallback_charges")
    merged = await mgr.async_merge_charges_by_ids(
        list(msg["charge_ids"]),
        fallback_charges=list(fallback) if isinstance(fallback, list) else None,
    )
    if not merged:
        connection.send_error(msg["id"], "invalid_merge", "Charges could not be merged")
        return
    connection.send_result(
        msg["id"],
        {"merged": True, "charge": merged, "charges": mgr.storage.charges, "trips": mgr.storage.trips},
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/unmerge_charge",
        vol.Optional("entry_id", default=""): str,
        vol.Required("charge_id"): str,
    }
)
@websocket_api.async_response
async def ws_unmerge_charge(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    ok = await mgr.async_unmerge_charge_by_id(str(msg["charge_id"]))
    if not ok:
        connection.send_error(msg["id"], "invalid_unmerge", "Charge could not be split")
        return
    connection.send_result(
        msg["id"],
        {"unmerged": True, "charges": mgr.storage.charges, "trips": mgr.storage.trips},
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/refresh_trip_names",
        vol.Optional("entry_id", default=""): str,
        vol.Optional("force", default=True): bool,
        vol.Optional("clear_cpo_cache", default=False): bool,
        vol.Optional("include_manual", default=False): bool,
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
    is_admin = bool(getattr(connection.user, "is_admin", False))
    clear_cpo_cache = bool(msg.get("clear_cpo_cache", False)) and is_admin
    include_manual = bool(msg.get("include_manual", False)) and is_admin
    cache = mgr._get_geo_cache()
    changed_now = 0
    for t in mgr.storage.trips:
        if mgr._apply_geo_to_trip_dict(t, cache, force=force, include_manual=include_manual):
            changed_now += 1
    if changed_now:
        await mgr.storage.async_save()
        mgr.notify_listeners()
    started = mgr.schedule_trip_name_refresh(
        force=force,
        clear_cpo_cache=clear_cpo_cache,
        include_manual=include_manual,
    )
    connection.send_result(
        msg["id"],
        {
            "started": started,
            "running": bool(mgr._geo_running or started),
            "updated_cached": changed_now,
            "trips": mgr.storage.trips,
            "charges": mgr.storage.charges,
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
        vol.Optional("from_name"): str,
        vol.Optional("to_name"): str,
        vol.Optional("winter_tires"): bool,
        vol.Optional("soc_start"): vol.Coerce(float),
        vol.Optional("soc_end"): vol.Coerce(float),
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
        from_name=msg.get("from_name"),
        to_name=msg.get("to_name"),
        winter_tires=msg.get("winter_tires"),
        soc_start=msg.get("soc_start"),
        soc_end=msg.get("soc_end"),
    )
    if not updated:
        connection.send_error(msg["id"], "not_found", "Trip not found")
        return
    if msg.get("soc_start") is not None or msg.get("soc_end") is not None:
        mgr._recalculate_single_trip_energy_from_soc(updated)
    await mgr.async_recompute_cost_ledger()
    connection.send_result(
        msg["id"],
        {
            "updated": True,
            "trip": updated,
            "trips": mgr.storage.trips,
            "efficiency": mgr._build_efficiency_summary_payload(),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/set_tag_color",
        vol.Optional("entry_id", default=""): str,
        vol.Required("tag"): str,
        vol.Required("color"): str,
    }
)
@websocket_api.async_response
async def ws_set_tag_color(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    tag_key = str(msg["tag"] or "").strip().lower()[:48]
    raw_color = str(msg["color"] or "").strip()
    colors = dict(mgr.storage.settings.get("tag_colors") or {})
    if tag_key:
        if raw_color and len(raw_color) == 7 and raw_color.startswith("#"):
            colors[tag_key] = raw_color.lower()
        else:
            colors.pop(tag_key, None)
        await mgr.storage.async_set_setting("tag_colors", colors)
        mgr.notify_listeners()
    connection.send_result(msg["id"], {"saved": True, "tag_colors": colors})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/fetch_trip_elevation",
        vol.Optional("entry_id", default=""): str,
        vol.Required("trip_id"): str,
        vol.Optional("track"): list,
        vol.Optional("road_segments"): list,
    }
)
@websocket_api.async_response
async def ws_fetch_trip_elevation(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    fallback_track = msg.get("track") if isinstance(msg.get("track"), list) else None
    road_segs = msg.get("road_segments") if isinstance(msg.get("road_segments"), list) else None
    trip = await mgr.async_enrich_trip_elevation(
        str(msg["trip_id"]),
        fallback_track=fallback_track,
        road_segments=road_segs,
    )
    if not trip:
        connection.send_error(msg["id"], "elevation_unavailable", "Elevation profile could not be loaded")
        return
    connection.send_result(
        msg["id"],
        {
            "updated": True,
            "trip": trip,
            "trips": mgr.storage.trips,
            "efficiency": mgr._build_efficiency_summary_payload(),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/set_dc_base_speed",
        vol.Optional("entry_id", default=""): str,
        vol.Required("dc_base_avg_kw"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_set_dc_base_speed(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    kw = max(20.0, min(400.0, round(float(msg["dc_base_avg_kw"]), 1)))
    mgr.dc_base_avg_kw = kw
    await mgr.storage.async_set_setting("dc_base_avg_kw", kw)
    mgr.notify_listeners()
    connection.send_result(msg["id"], {"saved": True, "dc_base_avg_kw": kw})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/get_range_map",
        vol.Optional("entry_id", default=""): str,
        vol.Optional("reserve_soc", default=10): vol.All(vol.Coerce(int), vol.Range(min=0, max=50)),
        vol.Optional("soc_mode", default="current"): vol.In(["current", "full"]),
        vol.Optional("force", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_get_range_map(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    result = await mgr.async_get_range_map(
        reserve_soc=int(msg.get("reserve_soc", 10)),
        soc_mode=str(msg.get("soc_mode", "current") or "current"),
        force=bool(msg.get("force", False)),
    )
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/rescan_sensors",
        vol.Optional("entry_id", default=""): str,
    }
)
@websocket_api.async_response
async def ws_rescan_sensors(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    result = await mgr.async_rescan_sensors()
    connection.send_result(msg["id"], result)

@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/set_winter_tires",
        vol.Optional("entry_id", default=""): str,
        vol.Required("enabled"): bool,
        vol.Optional("since_date", default=""): str,
        vol.Optional("until_date", default=""): str,
    }
)
@websocket_api.async_response
async def ws_set_winter_tires(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    since_d = str(msg.get("since_date") or "").strip()[:10] or None
    until_d = str(msg.get("until_date") or "").strip()[:10] or None
    res = await mgr.async_set_winter_tires(
        bool(msg["enabled"]),
        since_date=since_d,
        until_date=until_d,
    )
    connection.send_result(
        msg["id"],
        {
            "saved": True,
            "winter_tires": bool(mgr.storage.settings.get("winter_tires", False)),
            "updated_trips": int(res.get("updated_trips", 0)),
            "since_date": res.get("since_date") or "",
            "until_date": res.get("until_date") or "",
            "efficiency": mgr._build_efficiency_summary_payload(),
            "trips": mgr.storage.trips,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/backfill_weather",
        vol.Optional("entry_id", default=""): str,
        vol.Optional("force", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_backfill_weather(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    res = await mgr.async_backfill_trip_weather(force=bool(msg.get("force", False)))
    connection.send_result(
        msg["id"],
        {
            "done": True,
            **res,
            "efficiency": mgr._build_efficiency_summary_payload(),
            "trips": mgr.storage.trips,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/export_catalog_profile",
        vol.Optional("entry_id", default=""): str,
    }
)
@callback
def ws_export_catalog_profile(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    connection.send_result(msg["id"], mgr.build_anonymized_catalog_profile())


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/sync_friends",
        vol.Optional("entry_id", default=""): str,
    }
)
@websocket_api.async_response
async def ws_sync_friends(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    res = await mgr.async_publish_friend_stats(force=True)
    connection.send_result(
        msg["id"],
        {
            **res,
            "friends_sync": mgr._build_friends_sync_payload(),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/import_friend_packet",
        vol.Optional("entry_id", default=""): str,
        vol.Required("packet"): vol.Any(dict, str),
    }
)
@websocket_api.async_response
async def ws_import_friend_packet(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    raw_pkt = msg.get("packet")
    parsed: Any = raw_pkt
    if isinstance(raw_pkt, str):
        try:
            parsed = json.loads(raw_pkt)
        except Exception:
            connection.send_error(msg["id"], "invalid_json", "Invalid JSON packet")
            return
    res = await mgr.async_import_friend_packet(parsed)
    connection.send_result(msg["id"], res)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/delete_friend",
        vol.Optional("entry_id", default=""): str,
        vol.Required("sender_id"): str,
    }
)
@websocket_api.async_response
async def ws_delete_friend(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    res = await mgr.async_delete_friend(str(msg.get("sender_id") or ""))
    connection.send_result(msg["id"], res)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/update_charge_planner",
        vol.Optional("entry_id", default=""): str,
        vol.Optional("charge_plan_min_soc"): vol.All(vol.Coerce(int), vol.Range(min=0, max=80)),
        vol.Optional("charge_plan_repeat"): vol.In(["once", "weekdays", "daily"]),
        vol.Optional("charge_plan_pause_mode"): vol.In(["off", "auto", "public_stay"]),
        vol.Optional("charge_plan_public_idle_limit_h"): vol.All(vol.Coerce(float), vol.Range(min=1.0, max=24.0)),
        vol.Optional("charge_plan_pre_full_alert_min"): vol.All(vol.Coerce(int), vol.Range(min=0, max=60)),
        vol.Optional("charge_plan_auto_reduce_ac"): bool,
        vol.Optional("charge_plan_sync_climate"): bool,
    }
)
@websocket_api.async_response
async def ws_update_charge_planner(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    for key in (
        "charge_plan_min_soc",
        "charge_plan_repeat",
        "charge_plan_pause_mode",
        "charge_plan_public_idle_limit_h",
        "charge_plan_pre_full_alert_min",
        "charge_plan_auto_reduce_ac",
        "charge_plan_sync_climate",
    ):
        if key in msg:
            mgr.storage.settings[key] = msg[key]
    await mgr.storage.async_save()
    mgr.reset_charge_planner_runtime("planner_settings_updated")
    mgr.notify_listeners()
    connection.send_result(msg["id"], mgr.to_full_payload())


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/clear_charge_planner_log",
        vol.Optional("entry_id", default=""): str,
    }
)
@websocket_api.async_response
async def ws_clear_charge_planner_log(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    await mgr.storage.async_clear_charge_planner_log()
    mgr.notify_listeners()
    connection.send_result(msg["id"], {"ok": True})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/toggle_reduced_ac",
        vol.Optional("entry_id", default=""): str,
        vol.Required("enabled"): bool,
    }
)
@websocket_api.async_response
async def ws_toggle_reduced_ac(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    ok = await mgr.async_set_reduced_ac(bool(msg["enabled"]), reason="manual_card")
    connection.send_result(msg["id"], {"ok": ok, "reduced_ac": mgr.is_reduced_ac_active()})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/resume_charging",
        vol.Optional("entry_id", default=""): str,
    }
)
@websocket_api.async_response
async def ws_resume_charging(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    res = await mgr.async_manual_resume_charging()
    connection.send_result(msg["id"], res)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/set_dashboard_url",
        vol.Optional("entry_id", default=""): str,
        vol.Required("path"): str,
    }
)
@websocket_api.async_response
async def ws_set_dashboard_url(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    saved = await mgr.async_set_last_dashboard_url(str(msg["path"]))
    connection.send_result(msg["id"], {"ok": True, "saved": saved})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/admin_action",
        vol.Optional("entry_id", default=""): str,
        vol.Required("action"): vol.In(["recalculate_history", "clear_caches", "diagnostics"]),
        vol.Optional("days", default=10): vol.All(vol.Coerce(int), vol.Range(min=1, max=90)),
    }
)
@websocket_api.async_response
async def ws_admin_action(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    mgr = _resolve_manager(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "Entry not found")
        return
    action = str(msg["action"])
    if action == "recalculate_history":
        res = await mgr.async_run_migrations(force=True, history_days=int(msg.get("days", 10)))
        connection.send_result(msg["id"], {"ok": True, "action": action, "result": res, "diagnostics": mgr.build_admin_diagnostics()})
        return
    if action == "clear_caches":
        res = await mgr.async_admin_clear_caches()
        connection.send_result(msg["id"], {"ok": True, "action": action, "result": res, "diagnostics": mgr.build_admin_diagnostics()})
        return
    connection.send_result(msg["id"], {"ok": True, "action": action, "diagnostics": mgr.build_admin_diagnostics()})
