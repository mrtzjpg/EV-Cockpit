"""Unit tests for pure ICE fuel-price and CO2 comparison math."""
from __future__ import annotations

from logic.ice_math import (
    compute_ice_comparison_summary,
    default_fuel_price_per_liter,
    extract_board_fuel_price,
    fuel_price_from_display,
    fuel_price_to_display,
    lookup_history_price_for_date,
    parse_sensor_fuel_price_per_liter,
    parse_sensor_grid_co2_g_kwh,
    resolve_cached_fuel_price_per_liter,
    resolve_fuel_country,
    resolve_grid_co2_g_kwh,
)


def test_resolve_fuel_country() -> None:
    iso_map = {"DEU": "DE", "FRA": "FR", "USA": "US"}
    assert resolve_fuel_country({"fuelCountry": "at"}, configured_country="DE") == "AT"
    assert resolve_fuel_country({"fuelCountry": "FRA"}, configured_country="DE", iso3_to_iso2=iso_map) == "FR"
    assert resolve_fuel_country(None, configured_country="CH", ha_country="DEU", iso3_to_iso2=iso_map) == "CH"
    assert resolve_fuel_country(None, configured_country="", ha_country="DEU", iso3_to_iso2=iso_map) == "DE"
    assert resolve_fuel_country(None) == "DE"


def test_parse_sensor_fuel_price_and_grid_co2() -> None:
    assert parse_sensor_fuel_price_per_liter("1.759", "EUR/L") == 1.759
    assert parse_sensor_fuel_price_per_liter("175.9", "ct/L") == 1.759
    assert parse_sensor_fuel_price_per_liter("3.785411784", "USD/gal") == 1.0
    assert parse_sensor_fuel_price_per_liter("unknown", "EUR/L") is None
    assert parse_sensor_fuel_price_per_liter("-1.0", "EUR/L") is None

    assert parse_sensor_grid_co2_g_kwh("320.4", "gCO2eq/kWh") == 320.4
    assert parse_sensor_grid_co2_g_kwh("0.38", "kg/kWh") == 380.0
    assert parse_sensor_grid_co2_g_kwh("2500", "g/kWh") is None


def test_resolve_grid_co2_g_kwh() -> None:
    co2_map = {"DE": 340.0, "FR": 45.0}
    assert resolve_grid_co2_g_kwh("DE", sensor_val=210.0, is_today=True, country_grid_co2_map=co2_map) == (210.0, "sensor")
    assert resolve_grid_co2_g_kwh("FR", sensor_val=210.0, is_today=False, country_grid_co2_map=co2_map) == (45.0, "country_mix")
    assert resolve_grid_co2_g_kwh("ZZ", sensor_val=None, is_today=True, country_grid_co2_map=co2_map, default_grid_co2=320.0) == (320.0, "fallback")


def test_extract_board_and_lookup_history_price() -> None:
    board = {"petrol": {"DE": 1.74, "FR": 1.81}, "diesel": {"DE": 1.65}}
    assert extract_board_fuel_price(board, "petrol", "de") == 1.74
    assert extract_board_fuel_price(board, "petrol", "XX") is None
    assert extract_board_fuel_price({"petrol": {"DE": 99.0}}, "petrol", "DE") is None

    hist = {
        "labels": ["2026-11-01", "2026-11-15", "2026-12-01"],
        "petrol": [1.71, 1.76, 1.73],
        "diesel": [1.60, 1.64, 1.62],
    }
    assert lookup_history_price_for_date(hist, "petrol", "2026-11-20") == 1.76
    assert lookup_history_price_for_date(hist, "diesel", "2026-10-01") == 1.6
    assert lookup_history_price_for_date(hist, "petrol", "") == 1.73
    assert lookup_history_price_for_date(None, "petrol", "2026-12-01") is None


def test_resolve_cached_fuel_price_per_liter_priority() -> None:
    cache = {
        "board_now": {"petrol": {"DE": 1.74}},
        "history": {
            "DE": {
                "labels": ["2026-11-01", "2026-12-01"],
                "petrol": [1.69, 1.72],
            }
        },
    }
    # 1. Today + sensor beats live board
    assert resolve_cached_fuel_price_per_liter(
        cache,
        country="DE",
        fuel_type="petrol",
        currency_code="EUR",
        fallback_price=1.80,
        today_iso="2026-12-14",
        date_iso="2026-12-14",
        sensor_val=1.77,
    ) == (1.77, "sensor")

    # 2. Today + EUR without sensor uses live board
    assert resolve_cached_fuel_price_per_liter(
        cache,
        country="DE",
        fuel_type="petrol",
        currency_code="EUR",
        fallback_price=1.80,
        today_iso="2026-12-14",
        date_iso="2026-12-14",
    ) == (1.74, "fuel_prices_eu_live")

    # 3. Past date + EUR prefers weekly history
    assert resolve_cached_fuel_price_per_liter(
        cache,
        country="DE",
        fuel_type="petrol",
        currency_code="EUR",
        fallback_price=1.80,
        today_iso="2026-12-14",
        date_iso="2026-11-10",
    ) == (1.69, "fuel_prices_eu_history")

    # 4. Non-EUR falls back to configured fallback
    assert resolve_cached_fuel_price_per_liter(
        cache,
        country="US",
        fuel_type="petrol",
        currency_code="USD",
        fallback_price=0.95,
        today_iso="2026-12-14",
    ) == (0.95, "fallback")


def test_compute_ice_comparison_summary() -> None:
    charges = [
        {
            "fuelSavedLiters": 14.0,
            "equivKm": 200.0,
            "iceCost": 24.5,
            "effectiveCost": 11.5,
            "iceCo2Kg": 33.2,
            "evCo2Kg": 0.0,
            "co2SavedKg": 33.2,
        },
        {
            "fuelSavedLiters": 0.0,
            "equivKm": 0.0,
            "iceCost": 5.0,
            "effectiveCost": 1.0,
        },
    ]
    summary = compute_ice_comparison_summary(
        charges,
        enabled=True,
        show_co2=True,
        show_energy_equivalent=True,
        fuel_type="petrol",
        consumption_l_100km=7.0,
        country="DE",
        current_price_per_liter=1.75,
        current_price_source="fuel_prices_eu_live",
        current_grid_co2_g_kwh=340.0,
        current_grid_co2_source="country_mix",
    )
    assert summary["total_liters_saved"] == 14.0
    assert summary["total_ice_cost"] == 24.5
    assert summary["total_ev_cost"] == 11.5
    assert summary["total_savings"] == 13.0
    assert summary["total_co2_saved_kg"] == 33.2

    empty_summary = compute_ice_comparison_summary(
        [],
        enabled=False,
        show_co2=False,
        show_energy_equivalent=False,
        fuel_type="diesel",
        consumption_l_100km=6.2,
        country="DE",
        current_price_per_liter=1.65,
        current_price_source="fallback",
        current_grid_co2_g_kwh=340.0,
        current_grid_co2_source="country_mix",
    )
    assert empty_summary["total_savings"] == 0.0
    assert empty_summary["total_liters_saved"] == 0.0


def test_default_fuel_price_and_unit_round_trip():
    usd_per_l = default_fuel_price_per_liter("USD", is_imperial=True)
    assert abs(fuel_price_to_display(usd_per_l, True) - 3.40) <= 0.01
    assert abs(fuel_price_from_display(3.40, True) - usd_per_l) <= 0.002

    assert default_fuel_price_per_liter("EUR", is_imperial=False) == 1.75
    assert fuel_price_to_display(1.75, False) == 1.75
    assert fuel_price_from_display(1.75, False) == 1.75

    assert default_fuel_price_per_liter("GBP", is_imperial=True) == 1.45
    assert default_fuel_price_per_liter("CAD", is_imperial=False) == 1.55
    assert default_fuel_price_per_liter("CHF", is_imperial=False) == 1.80
    assert default_fuel_price_per_liter("AUD", is_imperial=False) == 1.85
