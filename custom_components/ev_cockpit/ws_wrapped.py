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
    )
    connection.send_result(msg["id"], {"ok": True, "wrapped": summary})
