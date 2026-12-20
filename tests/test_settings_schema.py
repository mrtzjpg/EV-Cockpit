"""Isolated unit tests for pure settings schema validation and sanitization."""
from __future__ import annotations

import math

from logic.settings_schema import build_settings_values, sanitize_settings_patch


def test_whitelist_drops_unknown_and_malicious_keys() -> None:
    patch = sanitize_settings_patch(
        {
            "sensors": {"soc_entity": "sensor.fake"},
            "__proto__": {"polluted": True},
            "arbitrary_key": 123,
            "climate_lead_minutes": 25,
        },
        current={},
    )
    assert patch == {"climate_lead_minutes": 25}


def test_numeric_clamping_and_nan_rejection() -> None:
    patch = sanitize_settings_patch(
        {
            "climate_lead_minutes": 999,
            "dc_poll_interval": 1,
            "battery_capacity_kwh": math.nan,
            "avg_price_per_kwh": "not-a-number",
            "score_calibration_factor": 2.5,
            "winter_tire_penalty_pct": -3,
        },
        current={},
    )
    assert patch["climate_lead_minutes"] == 90
    assert patch["dc_poll_interval"] == 15
    assert "battery_capacity_kwh" not in patch
    assert "avg_price_per_kwh" not in patch
    assert patch["score_calibration_factor"] == 1.15
    assert patch["winter_tire_penalty_pct"] == 0.0


def test_imperial_fuel_price_roundtrip() -> None:
    patch = sanitize_settings_patch(
        {"ice_fuel_price_fallback": 3.40},
        current={},
        is_imperial=True,
        currency_code="USD",
    )
    stored_per_liter = patch["ice_fuel_price_fallback"]
    assert 0.89 <= stored_per_liter <= 0.91

    displayed = build_settings_values(
        patch,
        is_imperial=True,
        currency_code="USD",
    )
    assert abs(displayed["ice_fuel_price_fallback"] - 3.40) <= 0.02


def test_vehicle_profile_autofill_respects_explicit_overrides() -> None:
    def _lookup(pid: str):
        if pid == "test_ev":
            return {
                "ref_urban": 13.5,
                "ref_rural": 15.2,
                "ref_motorway_130": 21.0,
                "has_heat_pump": False,
                "usable_kwh": 64.0,
                "weight_kg": 1850,
                "dc_avg_10_80_kw": 120.0,
            }
        return None

    patch = sanitize_settings_patch(
        {"vehicle_profile_id": "test_ev", "ref_urban_kwh_100": 14.9},
        current={"vehicle_profile_id": "custom"},
        profile_lookup=_lookup,
    )
    assert patch["vehicle_profile_id"] == "test_ev"
    assert patch["ref_urban_kwh_100"] == 14.9
    assert patch["ref_rural_kwh_100"] == 15.2
    assert patch["ref_motorway_kwh_100"] == 21.0
    assert patch["vehicle_has_heat_pump"] is False
    assert patch["battery_capacity_kwh"] == 64.0
    assert patch["vehicle_weight_kg"] == 1850.0
    assert patch["dc_base_avg_kw"] == 120.0


def test_time_normalization_and_mqtt_topic_slashes() -> None:
    patch = sanitize_settings_patch(
        {
            "evening_prompt_time": "21:15",
            "friend_mqtt_topic": "///my/ev/topic///",
            "ice_country_code": "deu",
            "ice_fuel_type": "DIESEL",
        },
        current={"evening_prompt_time": "20:00:00"},
    )
    assert patch["evening_prompt_time"] == "21:15:00"
    assert patch["friend_mqtt_topic"] == "my/ev/topic"
    assert patch["ice_country_code"] == "DE"
    assert patch["ice_fuel_type"] == "diesel"

    invalid_time = sanitize_settings_patch(
        {"evening_prompt_time": "99:99", "friend_mqtt_topic": "///"},
        current={"evening_prompt_time": "19:45:00", "friend_mqtt_topic": "ev_cockpit/friends"},
    )
    assert invalid_time["evening_prompt_time"] == "19:45:00"
    assert invalid_time["friend_mqtt_topic"] == "ev_cockpit/friends"


def test_build_settings_values_fahrenheit_default() -> None:
    vals = build_settings_values({}, is_imperial=True, currency_code="USD", is_fahrenheit=True, fallback_vehicle_name="My EV")
    assert vals["frost_temp_threshold"] == 37.0
    assert vals["name"] == "My EV"
    assert vals["ice_fuel_price_fallback"] == 3.4
