"""Pure ICE fuel-price resolution, grid CO2 normalization, and savings summary math."""
from __future__ import annotations

from typing import Any

from . import safe_float as _safe_float

LITERS_PER_US_GALLON = 3.785411784


def default_fuel_price_per_liter(currency_code: str, is_imperial: bool = False) -> float:
    """Return a sensible regional default fuel price in main currency per liter."""
    code = str(currency_code or "EUR").strip().upper()
    if code == "USD":
        return round(3.40 / LITERS_PER_US_GALLON, 3)
    if code == "GBP":
        return 1.45
    if code == "CAD":
        return 1.55
    if code == "CHF":
        return 1.80
    if code == "AUD":
        return 1.85
    if is_imperial and code != "EUR":
        return round(3.40 / LITERS_PER_US_GALLON, 3)
    return 1.75


def fuel_price_to_display(price_per_liter: float, is_imperial: bool) -> float:
    """Convert internal currency/L fuel price to currency/gal (imperial) or currency/L (metric)."""
    val = float(price_per_liter)
    return round(val * LITERS_PER_US_GALLON, 2) if is_imperial else round(val, 2)


def fuel_price_from_display(display_price: float, is_imperial: bool) -> float:
    """Convert entered currency/gal (imperial) or currency/L (metric) back to internal currency/L."""
    val = float(display_price)
    return round(val / LITERS_PER_US_GALLON, 3) if is_imperial else round(val, 3)


def _normalize_country_code(raw: Any, iso3_to_iso2: dict[str, str] | None = None) -> str:
    code = str(raw or "").strip().upper()
    if len(code) == 3 and iso3_to_iso2 and code in iso3_to_iso2:
        return iso3_to_iso2[code]
    if len(code) == 2 and code.isalpha():
        return code
    return ""


def resolve_fuel_country(
    charge: dict[str, Any] | None = None,
    *,
    configured_country: str = "",
    ha_country: str = "",
    iso3_to_iso2: dict[str, str] | None = None,
) -> str:
    """Resolve two-letter country code from charge override, config, HA setting, or DE fallback."""
    if isinstance(charge, dict):
        cc = _normalize_country_code(charge.get("fuelCountry"), iso3_to_iso2)
        if cc:
            return cc
    cfg = str(configured_country or "").strip().upper()
    if len(cfg) == 2 and cfg.isalpha():
        return cfg
    ha_cc = _normalize_country_code(ha_country, iso3_to_iso2)
    if ha_cc:
        return ha_cc
    return "DE"


def parse_sensor_fuel_price_per_liter(
    state_val: Any,
    unit_str: str = "",
    *,
    liters_per_us_gallon: float = 3.785411784,
) -> float | None:
    """Parse an HA fuel price sensor value into main currency per liter."""
    val = _safe_float(state_val)
    if val is None or val <= 0.0:
        return None
    unit = str(unit_str or "").strip().lower()
    if any(tok in unit for tok in ("ct", "cent", "pence", "øre", "rappen")) or val > 25.0:
        val = val / 100.0
    if "gal" in unit:
        val = val / liters_per_us_gallon
    if 0.2 <= val <= 10.0:
        return round(val, 3)
    return None


def parse_sensor_grid_co2_g_kwh(state_val: Any, unit_str: str = "") -> float | None:
    """Parse a grid CO2 intensity sensor value into g CO2/kWh."""
    val = _safe_float(state_val)
    if val is None or val < 0.0:
        return None
    unit = str(unit_str or "").strip().lower()
    if "kg" in unit and val <= 5.0:
        val = val * 1000.0
    if 0.0 <= val <= 2000.0:
        return round(val, 1)
    return None


def resolve_grid_co2_g_kwh(
    country: str,
    *,
    sensor_val: float | None = None,
    is_today: bool = True,
    country_grid_co2_map: dict[str, float],
    default_grid_co2: float = 320.0,
) -> tuple[float, str]:
    """Resolve grid CO2 intensity (g/kWh) from live sensor, country mix, or fallback."""
    if is_today and sensor_val is not None:
        return (sensor_val, "sensor")
    cc = str(country or "").strip().upper()
    if cc in country_grid_co2_map:
        return (float(country_grid_co2_map[cc]), "country_mix")
    return (float(default_grid_co2), "fallback")


def extract_board_fuel_price(
    board: dict[str, Any] | None,
    fuel_type: str,
    country: str,
) -> float | None:
    """Read a valid live-board fuel price (0.3..6.0 EUR/L) for the given fuel type and country."""
    if not isinstance(board, dict):
        return None
    bucket = board.get(fuel_type)
    if not isinstance(bucket, dict):
        return None
    val = _safe_float(bucket.get(country.upper()))
    if val is not None and 0.3 <= val <= 6.0:
        return round(val, 3)
    return None


def lookup_history_price_for_date(
    hist_entry: dict[str, Any] | None,
    fuel_type: str,
    target_date: str,
) -> float | None:
    """Look up the closest weekly historical fuel price <= target_date."""
    if not isinstance(hist_entry, dict):
        return None
    labels = hist_entry.get("labels")
    arr = hist_entry.get("diesel" if fuel_type == "diesel" else "petrol")
    if not isinstance(labels, list) or not isinstance(arr, list) or not labels or not arr:
        return None
    n = min(len(labels), len(arr))
    if not target_date:
        for idx in range(n - 1, -1, -1):
            v = _safe_float(arr[idx])
            if v is not None and v > 0.2:
                return round(v, 3)
        return None

    best_val: float | None = None
    for idx in range(n):
        v = _safe_float(arr[idx])
        if v is None or v <= 0.2:
            continue
        if str(labels[idx]) <= target_date:
            best_val = v
        else:
            if best_val is None:
                best_val = v
            break
    return round(best_val, 3) if best_val is not None else None


def resolve_cached_fuel_price_per_liter(
    cache: dict[str, Any] | None,
    *,
    country: str,
    fuel_type: str,
    currency_code: str,
    fallback_price: float,
    today_iso: str,
    date_iso: str = "",
    sensor_val: float | None = None,
) -> tuple[float, str]:
    """Synchronously resolve best fuel price per liter from sensor, cached EU board/history, or fallback."""
    is_today = not date_iso or date_iso >= today_iso
    if is_today and sensor_val is not None:
        return (sensor_val, "sensor")

    cc = str(country or "").strip().upper()
    if currency_code == "EUR" and isinstance(cache, dict):
        board = cache.get("board_now")
        if is_today:
            live_p = extract_board_fuel_price(board, fuel_type, cc)
            if live_p is not None:
                return (live_p, "fuel_prices_eu_live")
        hist_map = cache.get("history")
        if isinstance(hist_map, dict):
            hv = lookup_history_price_for_date(hist_map.get(cc), fuel_type, date_iso or today_iso)
            if hv is not None and 0.3 <= hv <= 6.0:
                return (hv, "fuel_prices_eu_history")
        if not is_today:
            live_p = extract_board_fuel_price(board, fuel_type, cc)
            if live_p is not None:
                return (live_p, "fuel_prices_eu_live")

    return (round(float(fallback_price or 1.75), 3), "fallback")


def compute_ice_comparison_summary(
    charges: list[dict[str, Any]],
    *,
    enabled: bool,
    show_co2: bool,
    show_energy_equivalent: bool,
    fuel_type: str,
    consumption_l_100km: float,
    country: str,
    current_price_per_liter: float,
    current_price_source: str,
    current_grid_co2_g_kwh: float,
    current_grid_co2_source: str,
    liters_per_us_gallon: float = 3.785411784,
) -> dict[str, Any]:
    """Aggregate ICE fuel cost and CO2 comparison totals across recorded charges."""
    total_liters = 0.0
    total_equiv_km = 0.0
    total_ice_cost = 0.0
    total_ev_cost = 0.0
    total_ice_co2 = 0.0
    total_ev_co2 = 0.0
    total_co2_saved = 0.0

    for ch in charges:
        liters = float(ch.get("fuelSavedLiters") or 0.0)
        if liters <= 0.0:
            continue
        ice_c = float(ch.get("iceCost") or 0.0)
        ev_c = float(ch.get("effectiveCost") if ch.get("effectiveCost") is not None else ch.get("cost") or 0.0)
        eq_km = float(ch.get("equivKm") or 0.0)
        total_liters += liters
        total_equiv_km += eq_km
        total_ice_cost += ice_c
        total_ev_cost += ev_c
        total_ice_co2 += float(ch.get("iceCo2Kg") or 0.0)
        total_ev_co2 += float(ch.get("evCo2Kg") or 0.0)
        total_co2_saved += float(ch.get("co2SavedKg") or 0.0)

    total_savings = round(total_ice_cost - total_ev_cost, 2)
    return {
        "enabled": enabled,
        "show_co2": show_co2,
        "show_energy_equivalent": show_energy_equivalent,
        "fuel_type": fuel_type,
        "consumption_l_100km": round(consumption_l_100km, 1),
        "country": country,
        "current_price_per_liter": current_price_per_liter,
        "current_price_source": current_price_source,
        "current_grid_co2_g_kwh": round(current_grid_co2_g_kwh, 1),
        "current_grid_co2_source": current_grid_co2_source,
        "total_liters_saved": round(total_liters, 1),
        "total_gallons_saved": round(total_liters / liters_per_us_gallon, 1),
        "total_equiv_km": round(total_equiv_km, 1),
        "total_ice_cost": round(total_ice_cost, 2),
        "total_ev_cost": round(total_ev_cost, 2),
        "total_savings": total_savings,
        "total_ice_co2_kg": round(total_ice_co2, 1),
        "total_ev_co2_kg": round(total_ev_co2, 1),
        "total_co2_saved_kg": round(total_co2_saved, 1),
    }
