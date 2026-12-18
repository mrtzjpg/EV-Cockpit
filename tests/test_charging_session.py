"""Unit tests for charge log parsing, target SoC auto-switch, ETA & DC corridor logic."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from logic.charging_session import (
    compute_dc_expected_corridor_kw,
    estimate_charge_remaining_minutes,
    format_duration_i18n,
    parse_charge_log_entry,
    resolve_active_charge_target_soc,
    resolve_effective_charge_kw_for_monitor,
)


def _parse_iso(val):
    if not val:
        return None
    return datetime.fromisoformat(str(val).replace("Z", "+00:00"))


def test_parse_charge_log_entry_normal_and_zero_aborted() -> None:
    now = datetime(2026, 12, 14, 15, 0, tzinfo=timezone(timedelta(hours=1)))
    # Aborted / <0.5 kWh session returns None
    assert parse_charge_log_entry(
        0.2, {}, avg_price_per_kwh=0.39, odometer_km=14000.0, now_dt=now,
        parse_iso_dt=_parse_iso, extract_cpo_name=lambda _s: "", iso3_to_iso2={"DEU": "DE"},
    ) is None

    attrs = {
        "energyConsumed": 34.5,
        "chargerType": "DC",
        "energyTransferDuration": {
            "begin": "2026-12-14T14:00:00+01:00",
            "end": "2026-12-14T14:25:00+01:00",
            "totalTime": 1500,
        },
        "stateOfCharge": {"firstSOC": 20, "lastSOC": 65},
        "power": {"average": 82800, "max": 141000},
        "location": {
            "name": "IONITY Merklingen",
            "latitude": 48.51,
            "longitude": 9.75,
            "address": {"address1": "Nellinger Str. 1", "city": "Merklingen", "country": "DEU"},
        },
    }
    rec = parse_charge_log_entry(
        "completed", attrs, avg_price_per_kwh=0.50, odometer_km=14200.0, now_dt=now,
        parse_iso_dt=_parse_iso,
        extract_cpo_name=lambda s: "IONITY" if "IONITY" in s else "",
        iso3_to_iso2={"DEU": "DE"},
    )
    assert rec is not None
    assert rec["type"] == "DC"
    assert rec["kwh"] == 34.5
    assert rec["cost"] == 17.25
    assert rec["peakKw"] == 141.0
    assert rec["avgKw"] == 82.8
    assert rec["cpo"] == "IONITY"
    assert rec["fuelCountry"] == "DE"
    assert rec["stationAddress"] == "Nellinger Str. 1, Merklingen"


def test_target_soc_autoswitch_and_eta_edge_cases() -> None:
    assert resolve_active_charge_target_soc(
        soc=72.0, evcc_limit=None, vehicle_limit=80.0, ha_limit_active=False, ha_limit=None,
    ) == (80, False)
    # Charging past target limit auto-switches display target to 100%
    assert resolve_active_charge_target_soc(
        soc=81.0, evcc_limit=None, vehicle_limit=80.0, ha_limit_active=False, ha_limit=None,
    ) == (100, True)

    assert resolve_effective_charge_kw_for_monitor(
        live_kw=0.0, is_home=True, home_effective_kw=10.8, soc_derived_kw=None, last_ac_kw=11.0, is_dc=False,
    ) == 10.8
    assert resolve_effective_charge_kw_for_monitor(
        live_kw=0.0, is_home=False, home_effective_kw=0.0, soc_derived_kw=None, last_ac_kw=11.0, is_dc=True,
    ) == 0.0

    assert estimate_charge_remaining_minutes(
        soc=None, target_soc=80.0, eff_kw=11.0, is_dc=False, battery_capacity_kwh=77.0,
    ) is None
    assert estimate_charge_remaining_minutes(
        soc=85.0, target_soc=80.0, eff_kw=11.0, is_dc=False, battery_capacity_kwh=77.0,
    ) == 0.0
    assert format_duration_i18n(75.0, "de") == "1 Std. 15 Min"
    assert format_duration_i18n(45.0, "en") == "45 min"


def test_dc_expected_corridor_kw() -> None:
    # Low default ref peak < 35 kW -> ("none")
    assert compute_dc_expected_corridor_kw(50.0, [], dc_base_avg_kw=15.0) == (None, None, "none")

    exp_kw, low_kw, src = compute_dc_expected_corridor_kw(
        40.0,
        [],
        vehicle_dc_curve=[(10.0, 140.0), (40.0, 130.0), (80.0, 65.0)],
        dc_corridor_pct=30.0,
    )
    assert src == "catalog"
    assert exp_kw == 130.0
    assert low_kw == 91.0
