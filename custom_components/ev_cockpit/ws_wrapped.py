"""WebSocket command for EV Wrapped yearly & monthly review summaries."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ICE_COUNTRY_CODE,
    CONF_REF_RURAL_KWH_100,
    DOMAIN,
    get_currency_symbol,
)
from .diagnostics import async_build_diagnostics_payload
from .logic.wrapped import build_wrapped_summary


def _resolve_mgr(hass: HomeAssistant, entry_id: str | None) -> Any:
    managers = hass.data.get(DOMAIN, {}).get("managers", {})
    if entry_id and entry_id in managers:
        return managers[entry_id]
    if len(managers) == 1:
        return next(iter(managers.values()))
    return None


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/get_wrapped",
        vol.Optional("entry_id", default=""): str,
        vol.Optional("mode", default="year"): vol.In(["year", "month"]),
        vol.Optional("period", default=""): str,
    }
)
@websocket_api.async_response
async def ws_get_wrapped(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Compute and return EV Wrapped yearly or monthly summary payload."""
    mgr = _resolve_mgr(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "EV Cockpit entry not found")
        return

    entry = getattr(mgr, "entry", None)
    merged = {**(entry.data if entry else {}), **(entry.options if entry else {})}
    len_unit = str(getattr(hass.config.units, "length_unit", "") or "").strip().lower()
    is_imperial = len_unit in ("mi", "mile", "miles")
    currency_symbol = get_currency_symbol(getattr(hass.config, "currency", "EUR"))
    country_code = str(
        merged.get(CONF_ICE_COUNTRY_CODE) or getattr(hass.config, "country", "DE") or "DE"
    ).strip().upper()[:2]

    prof = getattr(mgr, "_vehicle_profile", None) or {}
    profile_avg = prof.get("ref_rural") or merged.get(CONF_REF_RURAL_KWH_100)

    friends_peers: list[dict[str, Any]] = []
    try:
        fs = mgr._build_friends_sync_payload() if hasattr(mgr, "_build_friends_sync_payload") else {}
        if isinstance(fs, dict) and isinstance(fs.get("peers"), list):
            friends_peers = fs["peers"]
    except Exception:
        friends_peers = []

    home_lat: float | None = None
    home_lon: float | None = None
    try:
        z_home = hass.states.get("zone.home")
        if z_home is not None:
            hl = z_home.attributes.get("latitude")
            ho = z_home.attributes.get("longitude")
            if hl is not None and ho is not None:
                home_lat, home_lon = float(hl), float(ho)
    except (TypeError, ValueError):
        home_lat = home_lon = None
    if home_lat is None or home_lon is None:
        cfg_lat = getattr(hass.config, "latitude", None)
        cfg_lon = getattr(hass.config, "longitude", None)
        if cfg_lat is not None and cfg_lon is not None:
            try:
                home_lat, home_lon = float(cfg_lat), float(cfg_lon)
            except (TypeError, ValueError):
                home_lat = home_lon = None
    geo_cache = (
        mgr.storage.settings.get("geo_cache")
        if isinstance(getattr(mgr.storage, "settings", None), dict)
        else None
    )

    summary = build_wrapped_summary(
        mgr.storage.trips,
        mgr.storage.charges,
        getattr(mgr.storage, "climate_sessions", []),
        mode=str(msg.get("mode") or "year"),
        period=str(msg.get("period") or ""),
        now_dt=dt_util.as_local(dt_util.now()),
        country_code=country_code,
        is_imperial=is_imperial,
        currency_symbol=currency_symbol,
        vehicle_name=str(mgr.vehicle_name or ""),
        profile_avg_cons=float(profile_avg) if profile_avg is not None else None,
        friends_peers=friends_peers,
        battery_capacity_kwh=float(getattr(mgr, "battery_capacity_kwh", 77.0) or 77.0),
        ref_urban=float(getattr(mgr, "ref_urban_kwh_100", 15.5) or 15.5),
        ref_rural=float(getattr(mgr, "ref_rural_kwh_100", 16.5) or 16.5),
        ref_motorway=float(getattr(mgr, "ref_motorway_kwh_100", 21.5) or 21.5),
        home_lat=home_lat,
        home_lon=home_lon,
        geo_cache=geo_cache if isinstance(geo_cache, dict) else None,
    )
    connection.send_result(msg["id"], {"ok": True, "wrapped": summary})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/set_charge_limit",
        vol.Optional("entry_id", default=""): str,
        vol.Optional("value"): vol.Coerce(float),
        vol.Optional("immediate", default=False): bool,
        vol.Optional("cancel", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_set_charge_limit(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Schedule, cancel, or immediately flush a cloud vehicle charge-limit update."""
    mgr = _resolve_mgr(hass, msg.get("entry_id"))
    if not mgr:
        connection.send_error(msg["id"], "not_found", "EV Cockpit entry not found")
        return
    sync = await mgr.async_request_charge_limit(
        msg.get("value"),
        immediate=bool(msg.get("immediate")),
        cancel=bool(msg.get("cancel")),
    )
    connection.send_result(msg["id"], {"ok": True, "charge_limit_sync": sync})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "ev_cockpit/get_diagnostics",
        vol.Optional("entry_id", default=""): str,
    }
)
@websocket_api.async_response
async def ws_get_diagnostics(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return anonymized diagnostics payload for admin download/copy in the card."""
    mgr = _resolve_mgr(hass, msg.get("entry_id"))
    if not mgr or getattr(mgr, "entry", None) is None:
        connection.send_error(msg["id"], "not_found", "EV Cockpit entry not found")
        return
    diag = await async_build_diagnostics_payload(hass, mgr.entry)
    connection.send_result(msg["id"], {"ok": True, "diagnostics": diag})
