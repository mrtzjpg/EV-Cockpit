"""Isolated unit tests for Issue #5 backend i18n and imperial unit formatting."""
from __future__ import annotations

from datetime import UTC, datetime

from logic.charging_session import parse_charge_log_entry
from logic.trip_consolidation import build_consolidated_trip
from logic.trip_profile import build_trip_profile_from_nodes
from logic.trip_scoring import build_trip_suggestions


def test_trip_suggestions_imperial_en_units() -> None:
    what_if = {
        "capKmh": 120,
        "fastKm": 32.19,
        "fastAvgSpeedKmh": 135.0,
        "savedKwh": 1.5,
        "savedCost": 0.45,
        "extraDriveMin": 2.0,
        "dcChargeSavedMin": 0.0,
        "netTimeDiffMin": 2.0,
        "dcRelevant": False,
        "timeEfficientFast": False,
    }
    tips = build_trip_suggestions(
        what_if,
        currency_symbol="$",
        final_score=74,
        km=60.0,
        kwh=12.0,
        price_per_kwh=0.30,
        v_cap=130,
        actual_adj_cons=22.0,
        expected_cons=18.0,
        max_speed_kmh=140.0,
        is_imperial=True,
    )
    assert tips
    en_blob = " ".join(f"{t['titleEn']} {t['detailEn']}" for t in tips)
    assert "mph" in en_blob
    assert "mi" in en_blob
    assert "mi/kWh" in en_blob
    assert "km/h" not in en_blob
    assert "kWh/100 km" not in en_blob


def test_trip_profile_imperial_labels_keep_metric_fields() -> None:
    t0 = 1_700_000_000.0
    nodes = [
        {"ts": t0, "km": 100.0, "soc": 80.0},
        {"ts": t0 + 900.0, "km": 116.093, "soc": 76.0},
        {"ts": t0 + 1800.0, "km": 132.187, "soc": 72.0},
    ]
    prof = build_trip_profile_from_nodes(
        nodes,
        t0,
        100.0,
        80.0,
        battery_capacity_kwh=77.0,
        vehicle_weight_kg=1950.0,
        has_native_decimals=True,
        learned_cons_kwh_100=18.0,
        format_hhmm=lambda _ts: "10:00",
        is_imperial=True,
    )
    assert len(prof) == 3
    assert prof[0]["label"] == "0 mi"
    assert prof[-1]["label"].endswith("mi")
    assert "mph" in prof[-1]["detail"]
    assert prof[-1]["kmMark"] > 30.0


def test_charge_log_generic_name_respects_lang() -> None:
    base_kwargs = {
        "avg_price_per_kwh": 0.35,
        "odometer_km": 12000.0,
        "now_dt": datetime(2026, 12, 19, 10, 0, tzinfo=UTC),
        "parse_iso_dt": lambda _v: None,
        "extract_cpo_name": lambda _s: "",
        "iso3_to_iso2": {},
    }
    rec_en = parse_charge_log_entry("15.0", {"chargerType": "AC"}, lang="en", **base_kwargs)
    rec_de = parse_charge_log_entry("15.0", {"chargerType": "AC"}, lang="de", **base_kwargs)
    assert rec_en is not None and rec_en["location"] == "AC Charge"
    assert rec_de is not None and rec_de["location"] == "AC Ladevorgang"


def test_consolidated_trip_generic_title_en_imperial() -> None:
    t0 = 1_700_000_000_000
    legs = [
        {"id": "1", "date": "2026-12-19", "time": "08:00", "ts": t0, "km": 80.467, "kwh": 16.0, "duration": 60, "from": "A", "to": "Fahrt (80.5 km)"},
        {"id": "2", "date": "2026-12-19", "time": "10:00", "ts": t0 + 7_200_000, "km": 80.467, "kwh": 16.0, "duration": 60, "from": "Mid", "to": "Trip (80.5 km)"},
    ]
    merged = build_consolidated_trip(
        legs,
        [],
        format_hhmm=lambda _s: "09:00",
        lang="en",
        is_imperial=True,
    )
    assert merged is not None
    assert merged["to"].startswith("Long-distance (")
    assert merged["to"].endswith("mi)")


def test_translation_step_titles_have_no_placeholders() -> None:
    import json
    from pathlib import Path

    trans_dir = Path(__file__).resolve().parents[1] / "custom_components" / "ev_cockpit" / "translations"
    expected_init = {
        "vehicle",
        "climate_alerts",
        "home_charging",
        "ice_co2",
        "maps_gps",
        "efficiency_profile",
        "integrations_sync",
        "sensors_menu",
    }
    for lang in ("de", "en", "es", "fr", "pt"):
        data = json.loads((trans_dir / f"{lang}.json").read_text(encoding="utf-8"))
        for section in ("config", "options"):
            for step_id, step_cfg in data[section]["step"].items():
                title = str(step_cfg.get("title") or "")
                assert "{" not in title and "}" not in title, f"{lang}.{section}.step.{step_id}.title has placeholder: {title}"
        assert set(data["options"]["step"]["init"]["menu_options"].keys()) == expected_init, lang
        assert set(data["options"]["step"]["sensors_menu"]["menu_options"].keys()) == {"sensors", "rescan_sensors"}, lang

