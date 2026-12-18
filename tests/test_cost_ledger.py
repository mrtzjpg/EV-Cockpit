"""Unit tests for cost ledger, dynamic tariff slots, and subscription allocation."""
from __future__ import annotations

from datetime import datetime, timedelta

from logic.cost_ledger import (
    accumulate_active_charge_cost_slice,
    add_months_iso_str,
    avg_window_price,
    build_charge_effective_tags_map,
    compute_active_monthly_abo_cost,
    compute_charge_abo_allocations,
    find_cheapest_window_in_slots,
    normalize_tariff_unit,
    parse_tariff_forecast_slots,
    replay_virtual_battery_cost_ledger,
    resolve_effective_price_per_kwh,
)


def test_normalize_tariff_unit() -> None:
    assert normalize_tariff_unit(28.5, "ct/kWh") == 0.285
    assert normalize_tariff_unit(0.285, "EUR/kWh") == 0.285
    assert normalize_tariff_unit(285.0, "EUR/MWh") == 0.285
    assert normalize_tariff_unit(18.0, "p/kWh") == 0.18


def test_find_cheapest_window_in_slots() -> None:
    base = datetime(2026, 12, 14, 22, 0, 0)
    slots = [
        (base, base + timedelta(hours=2), 0.38),
        (base + timedelta(hours=2), base + timedelta(hours=5), 0.19),
        (base + timedelta(hours=5), base + timedelta(hours=8), 0.31),
    ]
    assert round(avg_window_price(slots, base + timedelta(hours=2), 2 * 3600) or 0.0, 4) == 0.19
    assert avg_window_price(slots, base + timedelta(hours=7), 3 * 3600) is None

    res = find_cheapest_window_in_slots(
        slots,
        local_now=base,
        dep_dt=base + timedelta(hours=8),
        dur_sec=2 * 3600,
    )
    assert res == (base + timedelta(hours=2), 0.19)
    assert find_cheapest_window_in_slots(slots, base, base + timedelta(hours=8), 30.0) is None


def test_accumulate_active_charge_cost_slice() -> None:
    sess: dict = {
        "last_cost_ts": 1000.0,
        "last_cost_kw": 11.0,
        "last_tariff_price": 0.30,
    }
    # 30 minutes at 11 kW = 5.5 kWh @ 0.30 EUR/kWh = 1.65 EUR
    accumulate_active_charge_cost_slice(
        sess,
        now_ts=2800.0,
        is_home=True,
        cur_kw=11.0,
        cur_price=0.25,
    )
    assert round(sess["kwh_acc"], 4) == 5.5
    assert round(sess["cost_acc"], 4) == 1.65
    assert sess["price_samples"] == [0.25]

    # Public charging (is_home=False) or stale gap (> 3600s) does not integrate home tariff cost
    accumulate_active_charge_cost_slice(
        sess,
        now_ts=10000.0,
        is_home=False,
        cur_kw=150.0,
        cur_price=None,
    )
    assert round(sess["kwh_acc"], 4) == 5.5
    assert round(sess["cost_acc"], 4) == 1.65


def test_parse_tariff_forecast_slots_dicts_and_numeric_lists() -> None:
    attrs_dict = {
        "unit_of_measurement": "ct/kWh",
        "raw_today": [
            {"start": "2026-12-14T22:00:00", "end": "2026-12-14T23:00:00", "value": 24.0},
            {"start": "2026-12-14T22:00:00", "end": "2026-12-14T23:00:00", "value": 25.0},
            {"start": "2026-12-14T23:00:00", "value": 18.0},
        ],
    }
    slots = parse_tariff_forecast_slots(attrs_dict, surcharge=0.02)
    assert len(slots) == 2
    assert slots[0][2] == 0.27
    assert slots[1][2] == 0.20

    attrs_num = {
        "unit_of_measurement": "EUR/kWh",
        "today": [0.20 + i * 0.001 for i in range(24)],
        "tomorrow": [0.15 for _ in range(96)],
    }
    slots_num = parse_tariff_forecast_slots(
        attrs_num,
        surcharge=0.01,
        local_today=datetime(2026, 12, 14, 0, 0, 0),
    )
    assert len(slots_num) == 120
    assert slots_num[0][2] == 0.21
    assert slots_num[-1][2] == 0.16
    assert parse_tariff_forecast_slots({}) == []


def test_add_months_and_active_monthly_abo_cost() -> None:
    assert add_months_iso_str("2026-11-15", 3) == "2027-02-15"
    assert add_months_iso_str("2026-01-31", 1) == "2026-02-28"
    assert add_months_iso_str("2024-01-31", 1) == "2024-02-29"

    assert compute_active_monthly_abo_cost([], fallback_monthly_abo=9.99, today_iso="2026-12-14") == 9.99

    abos = [
        {"name": "IONITY Passport", "amount": 11.99, "billingType": "recurring", "startDate": "2026-10-01"},
        {"name": "Winter Pass", "amount": 5.99, "billingType": "once", "startDate": "2026-12-02"},
        {"name": "Expired Pass", "amount": 17.99, "billingType": "recurring", "startDate": "2026-01-01", "endDate": "2026-06-30"},
    ]
    assert compute_active_monthly_abo_cost(abos, today_iso="2026-12-14") == 11.99
    assert compute_active_monthly_abo_cost(abos, today_iso="2026-12-14", target_ym="2026-12") == 17.98
    assert compute_active_monthly_abo_cost(abos, today_iso="2026-12-14", target_ym="2026-05") == 17.99


def test_compute_charge_abo_allocations() -> None:
    charges = [
        {"id": "c1", "date": "2026-12-01", "type": "DC", "cpo": "IONITY", "location": "IONITY Merklingen", "kwh": 40.0, "tags": ["roadtrip"]},
        {"id": "c2", "date": "2026-12-03", "type": "DC", "cpo": "EnBW", "location": "EnBW Stuttgart", "kwh": 20.0, "tags": []},
        {"id": "c3", "date": "2026-12-05", "type": "AC", "cpo": "Stadtwerke", "location": "Ditzingen", "kwh": 10.0, "tags": ["roadtrip"]},
    ]
    tags_map = build_charge_effective_tags_map(charges)
    assert tags_map["c1"] == {"roadtrip"}
    assert tags_map["c2"] == set()

    abos = [
        # Direct ID assignment
        {"name": "EnBW Boost", "amount": 6.0, "billingType": "once", "startDate": "2026-12-01", "assignedChargeId": "c2"},
        # Tag match splits 10.0 EUR proportionally 40:10 -> 8.0 / 2.0
        {"name": "Roadtrip Pass", "amount": 10.0, "billingType": "once", "startDate": "2026-12-01", "tags": ["roadtrip"]},
        # Recurring provider token match ("ionity") -> all 12.0 EUR goes to c1
        {"name": "IONITY Power", "amount": 12.0, "billingType": "recurring", "startDate": "2026-12-01"},
    ]
    alloc = compute_charge_abo_allocations(abos, charges, today_iso="2026-12-14")
    assert round(alloc["c1"], 4) == 20.0
    assert round(alloc["c2"], 4) == 6.0
    assert round(alloc["c3"], 4) == 2.0
    assert compute_charge_abo_allocations(abos, [], today_iso="2026-12-14") == {}


def test_resolve_effective_price_per_kwh() -> None:
    charges = [{"kwh": 20.0, "cost": 8.0}]
    assert resolve_effective_price_per_kwh(charges, trip={"batteryPricePerKwh": 0.29}) == 0.29
    assert resolve_effective_price_per_kwh(charges, current_battery_price=0.33) == 0.33
    assert resolve_effective_price_per_kwh(charges) == 0.4
    assert resolve_effective_price_per_kwh([], fallback_price=0.35) == 0.35


def test_replay_virtual_battery_cost_ledger() -> None:
    charges = [
        {
            "id": "ch_home",
            "ts": 1_000_000,
            "date": "2026-12-01",
            "type": "AC",
            "isHome": True,
            "kwh": 38.5,
            "netKwh": 38.5,
            "socStart": 30.0,
            "socEnd": 80.0,
            "cost": 11.55,
        },
        {
            "id": "ch_dc",
            "ts": 3_000_000,
            "date": "2026-12-02",
            "type": "DC",
            "isHome": False,
            "kwh": 30.0,
            "cost": 18.0,
            "greenPowerManual": True,
            "greenPower": True,
        },
    ]
    trips = [
        {
            "id": "t_single",
            "ts": 2_000_000,
            "km": 100.0,
            "kwh": 20.0,
            "socStart": 80.0,
            "extraCosts": [{"label": "Parking", "amount": 2.5}],
        },
        {
            "id": "t_merged",
            "ts": 4_000_000,
            "legs": [
                {"ts": 4_000_000, "km": 50.0, "kwh": 10.0},
                {"ts": 4_500_000, "km": 50.0, "kwh": 10.0},
            ],
            "extraCosts": [{"label": "Toll", "amount": 5.0}],
        },
    ]
    abos = [
        {"name": "DC Abo", "amount": 6.0, "billingType": "once", "startDate": "2026-12-01", "assignedChargeId": "ch_dc"}
    ]
    bat_price = replay_virtual_battery_cost_ledger(
        charges,
        trips,
        abos=abos,
        battery_capacity_kwh=77.0,
        fallback_price=0.35,
        learned_cons_kwh_100=18.0,
        avg_cons_kwh_100=20.0,
        today_iso="2026-12-14",
        ice_consumption_l_100km=7.0,
        ice_fuel_type="petrol",
        home_green_electricity=True,
        co2_kg_per_liter=2.37,
        country_grid_co2_map={"DE": 340.0},
        resolve_fuel_country=lambda _c: "DE",
        get_cached_fuel_price=lambda _cc, _d: (1.75, "fuel_prices_eu_live"),
        get_grid_co2=lambda _cc, _today: (340.0, "country_mix"),
    )
    assert 0.05 <= bat_price <= 2.5
    assert charges[0]["greenPower"] is True
    assert charges[0]["evCo2Kg"] == 0.0
    assert charges[1]["aboCostShare"] == 6.0
    assert charges[1]["effectiveCost"] == 24.0
    assert trips[0]["extraCostsTotal"] == 2.5
    assert trips[0]["tripCost"] == round(trips[0]["energyCost"] + 2.5, 2)
    assert trips[1]["extraCostsTotal"] == 5.0
    assert trips[1]["tripCost"] == round(trips[1]["energyCost"] + 5.0, 2)

    # Empty data safely returns fallback price
    empty_price = replay_virtual_battery_cost_ledger(
        [],
        [],
        abos=[],
        battery_capacity_kwh=77.0,
        fallback_price=0.35,
        learned_cons_kwh_100=18.0,
        avg_cons_kwh_100=18.0,
        today_iso="2026-12-14",
        ice_consumption_l_100km=7.0,
        ice_fuel_type="petrol",
        home_green_electricity=False,
        co2_kg_per_liter=2.37,
        country_grid_co2_map={"DE": 340.0},
        resolve_fuel_country=lambda _c: "DE",
        get_cached_fuel_price=lambda _cc, _d: (1.75, "fallback"),
        get_grid_co2=lambda _cc, _today: (340.0, "country_mix"),
    )
    assert empty_price == 0.35
