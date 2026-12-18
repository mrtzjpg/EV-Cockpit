"""Async EU fuel-price client, cache, and historical backfill for ICE comparison."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ..const import (
    FUEL_PRICES_EU_BOARD_URL,
    FUEL_PRICES_EU_HISTORY_URL,
    VERSION,
)
from ..logic import safe_float as _safe_float
from ..logic.ice_math import extract_board_fuel_price, lookup_history_price_for_date

_LOGGER = logging.getLogger(__name__)


def _build_headers() -> dict[str, str]:
    return {
        "Accept": "application/json",
        "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
    }


async def async_fetch_fuel_board_now(
    hass: HomeAssistant,
    cache: dict[str, Any],
    *,
    vehicle_name: str = "",
) -> dict[str, Any] | None:
    """Fetch and cache the current EU fuel-price board (6h TTL)."""
    now_ts = dt_util.utcnow().timestamp()
    cached = cache.get("board_now")
    if isinstance(cached, dict) and (now_ts - float(cached.get("fetched_ts") or 0.0)) < 6 * 3600.0:
        return cached
    try:
        session = async_get_clientsession(hass)
        async with session.get(FUEL_PRICES_EU_BOARD_URL, headers=_build_headers(), timeout=10) as resp:
            if resp.status != 200:
                return cached if isinstance(cached, dict) else None
            data = await resp.json()
    except Exception as err:
        _LOGGER.debug("EV Cockpit (%s): fuel-prices.eu board_now fetch failed: %s", vehicle_name, err)
        return cached if isinstance(cached, dict) else None

    if isinstance(data, dict) and (isinstance(data.get("petrol"), dict) or isinstance(data.get("diesel"), dict)):
        entry = {
            "fetched_ts": now_ts,
            "petrol": data.get("petrol") if isinstance(data.get("petrol"), dict) else {},
            "diesel": data.get("diesel") if isinstance(data.get("diesel"), dict) else {},
        }
        cache["board_now"] = entry
        return entry
    return cached if isinstance(cached, dict) else None


async def async_fetch_fuel_country_history(
    hass: HomeAssistant,
    cache: dict[str, Any],
    cc: str,
    *,
    vehicle_name: str = "",
) -> dict[str, Any] | None:
    """Fetch and cache 5-year weekly historical EU fuel prices per country (7d TTL)."""
    country = str(cc or "").strip().upper()[:2]
    if not country:
        return None
    hist_map = cache.setdefault("history", {})
    if not isinstance(hist_map, dict):
        hist_map = {}
        cache["history"] = hist_map
    now_ts = dt_util.utcnow().timestamp()
    cached = hist_map.get(country)
    if isinstance(cached, dict) and (now_ts - float(cached.get("fetched_ts") or 0.0)) < 7 * 86400.0:
        return cached

    url = f"{FUEL_PRICES_EU_HISTORY_URL}?cc={country}"
    try:
        session = async_get_clientsession(hass)
        async with session.get(url, headers=_build_headers(), timeout=12) as resp:
            if resp.status != 200:
                return cached if isinstance(cached, dict) else None
            data = await resp.json()
    except Exception as err:
        _LOGGER.debug("EV Cockpit (%s): fuel-prices.eu history (%s) failed: %s", vehicle_name, country, err)
        return cached if isinstance(cached, dict) else None

    if not isinstance(data, dict):
        return cached if isinstance(cached, dict) else None
    labels = data.get("labels") if isinstance(data.get("labels"), list) else []
    petrol_arr = data.get("petrol") or data.get("euro95") or data.get("e5") or []
    diesel_arr = data.get("diesel") or []
    if not labels or (not isinstance(petrol_arr, list) and not isinstance(diesel_arr, list)):
        return cached if isinstance(cached, dict) else None

    entry = {
        "fetched_ts": now_ts,
        "labels": [str(x)[:10] for x in labels[-260:]],
        "petrol": [
            (_safe_float(x) if x is not None else None)
            for x in (petrol_arr[-260:] if isinstance(petrol_arr, list) else [])
        ],
        "diesel": [
            (_safe_float(x) if x is not None else None)
            for x in (diesel_arr[-260:] if isinstance(diesel_arr, list) else [])
        ],
    }
    hist_map[country] = entry
    return entry


async def async_resolve_fuel_price_for_charge(
    hass: HomeAssistant,
    cache: dict[str, Any],
    charge: dict[str, Any],
    *,
    country: str,
    fuel_type: str,
    currency_code: str,
    fallback_price: float,
    today_iso: str,
    sensor_val: float | None = None,
    vehicle_name: str = "",
) -> tuple[float, str, str]:
    """Fetch and resolve the fuel price for a charging session's country and date."""
    date_iso = str(charge.get("date") or "")[:10]
    is_today = not date_iso or date_iso >= today_iso

    if is_today and sensor_val is not None:
        return (sensor_val, "sensor", country)

    if currency_code == "EUR":
        if is_today:
            board = await async_fetch_fuel_board_now(hass, cache, vehicle_name=vehicle_name)
            live_p = extract_board_fuel_price(board, fuel_type, country)
            if live_p is not None:
                return (live_p, "fuel_prices_eu_live", country)
        hist = await async_fetch_fuel_country_history(hass, cache, country, vehicle_name=vehicle_name)
        hv = lookup_history_price_for_date(hist, fuel_type, date_iso or today_iso)
        if hv is not None and 0.3 <= hv <= 6.0:
            return (hv, "fuel_prices_eu_history", country)
        if not is_today:
            board = await async_fetch_fuel_board_now(hass, cache, vehicle_name=vehicle_name)
            live_p = extract_board_fuel_price(board, fuel_type, country)
            if live_p is not None:
                return (live_p, "fuel_prices_eu_live", country)

    return (round(fallback_price, 3), "fallback", country)


async def async_backfill_fuel_prices(
    hass: HomeAssistant,
    cache: dict[str, Any],
    charges: list[dict[str, Any]],
    *,
    resolve_country: Callable[[dict[str, Any] | None], str],
    resolve_charge_price: Callable[[dict[str, Any]], Any],
    fuel_type: str,
    currency_code: str,
    vehicle_name: str = "",
) -> bool:
    """Warm today's country fuel price and backfill missing historical charge fuel prices."""
    await asyncio.sleep(3.0)
    home_cc = resolve_country(None)
    if currency_code == "EUR":
        await async_fetch_fuel_board_now(hass, cache, vehicle_name=vehicle_name)
        await async_fetch_fuel_country_history(hass, cache, home_cc, vehicle_name=vehicle_name)

    changed = False
    for ch in charges:
        need_fill = (
            _safe_float(ch.get("fuelPricePerLiter")) is None
            or str(ch.get("fuelType") or "") != fuel_type
            or (str(ch.get("fuelPriceSource") or "") == "fallback" and currency_code == "EUR")
        )
        if not need_fill:
            continue
        price_l, src, cc = await resolve_charge_price(ch)
        ch["fuelCountry"] = cc
        ch["fuelType"] = fuel_type
        ch["fuelPricePerLiter"] = price_l
        ch["fuelPriceSource"] = src
        changed = True
    return changed
