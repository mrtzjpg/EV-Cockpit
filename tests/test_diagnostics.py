"""Unit tests for pure anonymization & diagnostics bundle logic."""
from __future__ import annotations

import json

from logic.diagnostics import (
    build_anonymized_diagnostics_bundle,
    redact_text,
    sanitize_charge_for_diagnostics,
    sanitize_config_for_diagnostics,
    sanitize_entity_snapshot,
    sanitize_trip_for_diagnostics,
)


def test_redact_text_strips_sensitive_tokens() -> None:
    raw = (
        "Car Quix (WF0SPBEF2SRS37923) at 48.85923, 9.18442 "
        "contact user@example.com via https://ha.example.com:8123/api 192.168.0.170"
    )
    redacted = redact_text(raw, extra_secrets=["Quix"])
    assert "Quix" not in redacted
    assert "WF0SPBEF2SRS37923" not in redacted
    assert "48.85923" not in redacted
    assert "user@example.com" not in redacted
    assert "https://ha.example.com" not in redacted
    assert "192.168.0.170" not in redacted
    assert "<VIN>" in redacted
    assert "<GPS>" in redacted
    assert "<EMAIL>" in redacted
    assert "<URL>" in redacted
    assert "<IP>" in redacted
    assert "<REDACTED>" in redacted


def test_sanitize_config_masks_secrets_and_keeps_safe_fields() -> None:
    cfg = {
        "name": "Ford Capri Moritz",
        "battery_capacity_kwh": 77.0,
        "charge_limit_debounce_sec": 5,
        "here_api_key": "super-secret-here-key",
        "carto_api_key": "",
        "notify_service": "mobile_app_pixel_9",
        "friend_nickname": "MaxM",
        "geo_cache": {"home": [48.85, 9.18]},
        "last_dashboard_url": "/lovelace/car",
        "vehicle_device_id": "00d487eb195d8187d4c566a82557241e",
        "phone_bt_sensors": ["sensor.pixel_10_pro_bluetooth_connection"],
        "phone_tracker_entities": ["device_tracker.pixel_10_pro"],
    }
    clean = sanitize_config_for_diagnostics(cfg)
    assert clean["name"] == "Vehicle"
    assert clean["battery_capacity_kwh"] == 77.0
    assert clean["charge_limit_debounce_sec"] == 5
    assert clean["here_api_key"] == "configured"
    assert clean["carto_api_key"] == "none"
    assert clean["notify_service"] == "configured"
    assert clean["friend_nickname"] == "<REDACTED>"
    assert clean["vehicle_device_id"] == "configured"
    assert clean["phone_bt_sensors"] == "configured (1)"
    assert clean["phone_tracker_entities"] == "configured (1)"
    assert "geo_cache" not in clean
    assert "last_dashboard_url" not in clean
    assert "super-secret-here-key" not in json.dumps(clean)
    assert "mobile_app_pixel_9" not in json.dumps(clean)
    assert "00d487eb195d8187d4c566a82557241e" not in json.dumps(clean)
    assert "pixel_10_pro" not in json.dumps(clean)


def test_sanitize_entity_snapshot_tracker_and_vin() -> None:
    tracker = sanitize_entity_snapshot(
        "device_tracker.fordpass_WF0SPBEF2SRS37923_tracker",
        "Arbeit Tiefgarage",
        {"latitude": 48.86, "longitude": 9.18, "friendly_name": "Moritz Car", "battery_level": 72},
        last_updated="2026-12-22T18:00:00Z",
    )
    assert "WF0SPBEF2SRS37923" not in tracker["entity_id"]
    assert tracker["state"] == "zone_redacted"
    assert "latitude" not in tracker["attributes"]
    assert "longitude" not in tracker["attributes"]
    assert "friendly_name" not in tracker["attributes"]
    assert tracker["attributes"]["battery_level"] == 72

    home_tracker = sanitize_entity_snapshot("device_tracker.my_car", "home", {})
    assert home_tracker["state"] == "home"


def test_sanitize_trip_and_charge_strip_location_and_notes() -> None:
    trip = sanitize_trip_for_diagnostics(
        {
            "ts": 1700000000,
            "dist_km": 15.0,
            "kwh": 2.4,
            "start_lat": 48.85,
            "start_lon": 9.18,
            "end_lat": 48.90,
            "end_lon": 9.21,
            "start_name": "Pflugfelder Strasse 7",
            "end_name": "Sofienstrasse 14",
            "notes": "Private trip",
            "tags": ["family"],
            "route": [[48.85, 9.18], [48.90, 9.21]],
            "eff_score": 92,
        }
    )
    assert trip["dist_km"] == 15.0
    assert trip["eff_score"] == 92
    assert trip["has_gps_start"] is True
    assert trip["has_gps_end"] is True
    serialized_trip = json.dumps(trip)
    for forbidden in ("Pflugfelder", "Sofienstrasse", "Private", "family", "48.85", "route"):
        assert forbidden not in serialized_trip

    charge = sanitize_charge_for_diagnostics(
        {
            "ts": 1700000100,
            "kwh": 24.5,
            "avg_kw": 10.8,
            "location": "EnBW Hypercharger Kornwestheim",
            "stationAddress": "Bahnhofstrasse 1",
            "lat": 48.86,
            "lon": 9.18,
            "notes": "Invoice 123",
            "curve": [{"soc": 30, "kw": 10.8}, {"soc": 50, "kw": 10.9}],
        }
    )
    assert charge["kwh"] == 24.5
    assert charge["curve_points_count"] == 2
    serialized_charge = json.dumps(charge)
    for forbidden in ("EnBW", "Bahnhofstrasse", "Invoice", "48.86"):
        assert forbidden not in serialized_charge


def test_build_anonymized_diagnostics_bundle_end_to_end() -> None:
    bundle = build_anonymized_diagnostics_bundle(
        generated_at="2026-12-22T18:55:00Z",
        environment={"ev_cockpit_version": "0.15.2", "ha_version": "2026.12.0"},
        config={"name": "CapriQuix", "here_api_key": "KEY_XYZ_999", "battery_capacity_kwh": 77},
        capabilities={"charge_control": True},
        sensors={"charge_limit": {"entity_id": "number.ev6_limit", "state": "80", "is_cloud": True}},
        vehicle_status_entities=[],
        runtime={"at_home": True},
        storage_counts={"trips": 1, "charges": 1, "climate_sessions": 0, "planner_log": 1},
        recent_trips=[{"dist_km": 12.3, "start_name": "Secret Home Rd", "start_lat": 48.85, "start_lon": 9.18}],
        recent_charges=[{"kwh": 10.0, "stationAddress": "Secret Charger St"}],
        planner_log=[{"date": "2026-12-22", "time": "19:00:00", "event": "state_change", "detail": "CapriQuix VIN WF0SPBEF2SRS37923"}],
        recent_backend_logs=[{"time": "2026-12-22T19:00:00Z", "level": "WARNING", "logger": "ev", "message": "Call failed at 192.168.0.170"}],
        extra_secrets=["CapriQuix", "KEY_XYZ_999"],
    )
    dump = json.dumps(bundle)
    assert bundle["schema"] == "ev_cockpit_diagnostics_v1"
    for leaked in ("CapriQuix", "KEY_XYZ_999", "Secret Home Rd", "Secret Charger St", "WF0SPBEF2SRS37923", "192.168.0.170", "48.85"):
        assert leaked not in dump


def test_diagnostics_camelcase_keys_and_newest_first() -> None:
    trips = [
        {"ts": 1000 + i, "km": float(i), "consumption": 17.5, "socStart": 80, "socEnd": 70, "effScore": 88, "track": [[48.85, 9.18], [48.86, 9.19]]}
        for i in range(20)
    ]
    bundle = build_anonymized_diagnostics_bundle(
        generated_at="2026-12-22T19:00:00Z",
        environment={},
        config={},
        capabilities={},
        sensors={},
        vehicle_status_entities=[],
        runtime={},
        storage_counts={},
        recent_trips=trips,
        recent_charges=[
            {"ts": 2000, "kwh": 22.0, "netKwh": 19.8, "socStart": 40, "socEnd": 70, "avgKw": 10.5, "peakKw": 11.0, "isHome": True, "pauses": [{"durationMin": 30}]},
        ],
        planner_log=[],
        recent_backend_logs=[],
    )
    assert len(bundle["recent_trips"]) == 15
    assert bundle["recent_trips"][0]["ts"] == 1019
    assert bundle["recent_trips"][0]["km"] == 19.0
    assert bundle["recent_trips"][0]["consumption"] == 17.5
    assert bundle["recent_trips"][0]["socStart"] == 80
    assert bundle["recent_trips"][0]["effScore"] == 88
    assert bundle["recent_trips"][0]["has_gps_start"] is True
    assert bundle["recent_trips"][0]["track_points_count"] == 2
    assert "48.85" not in json.dumps(bundle)
    chg = bundle["recent_charges"][0]
    assert chg["netKwh"] == 19.8
    assert chg["avgKw"] == 10.5
    assert chg["peakKw"] == 11.0
    assert chg["isHome"] is True
    assert chg["pauses_count"] == 1
