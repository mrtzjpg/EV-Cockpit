"""Unit tests for generic read-only wallbox helpers and CUPRA Raval catalog profile."""
from __future__ import annotations

from ev_catalog import get_profile, suggest_profile_id
from logic.wallbox import (
    parse_wallbox_charging_state,
    parse_wallbox_connected_state,
    reconcile_early_lower_soc,
    resolve_charge_end_ts,
    score_wallbox_entity,
)


def test_parse_wallbox_charging_and_connected_states() -> None:
    assert parse_wallbox_charging_state("Charging") is True
    assert parse_wallbox_charging_state("2") is True
    assert parse_wallbox_charging_state("Wait for car") is False
    assert parse_wallbox_charging_state("Idle") is False
    assert parse_wallbox_charging_state("Complete") is False
    assert parse_wallbox_charging_state("unknown") is None

    assert parse_wallbox_connected_state("on") is True
    assert parse_wallbox_connected_state("Wait for car") is True
    assert parse_wallbox_connected_state("Charging") is True
    assert parse_wallbox_connected_state("Complete") is True
    assert parse_wallbox_connected_state("off") is False
    assert parse_wallbox_connected_state("Idle") is False
    assert parse_wallbox_connected_state("not connected") is False
    assert parse_wallbox_connected_state("unavailable") is None


def test_score_wallbox_entity_goe_and_generic() -> None:
    goe_items = [
        {"id": "sensor.goecharger_car_value", "domain": "sensor", "text": "goecharger_car_value status", "dc": "", "unit": ""},
        {"id": "binary_sensor.goecharger_car_0", "domain": "binary_sensor", "text": "goecharger_car_0 car connected", "dc": "plug", "unit": ""},
        {"id": "sensor.goecharger_nrg_11", "domain": "sensor", "text": "goecharger_nrg_11 power total", "dc": "power", "unit": "w"},
        {"id": "sensor.goecharger_wh", "domain": "sensor", "text": "goecharger_wh session energy", "dc": "energy", "unit": "kwh"},
        {"id": "sensor.goecharger_eto", "domain": "sensor", "text": "goecharger_eto total energy", "dc": "energy", "unit": "kwh"},
        {"id": "sensor.goecharger_modelstatus_value", "domain": "sensor", "text": "goecharger_modelstatus_value reason", "dc": "", "unit": ""},
        {"id": "sensor.wallbox_solar_share", "domain": "sensor", "text": "wallbox solar share", "dc": "", "unit": "%"},
    ]

    def best(role: str) -> str | None:
        ranked = [(score_wallbox_entity(role, it), it["id"]) for it in goe_items]
        top_score, top_id = max(ranked, key=lambda pair: pair[0])
        return top_id if top_score > 0 else None

    assert best("home_wallbox_status_entity") == "sensor.goecharger_car_value"
    assert best("home_wallbox_connected_entity") == "binary_sensor.goecharger_car_0"
    assert best("home_wallbox_power_entity") == "sensor.goecharger_nrg_11"
    assert best("home_wallbox_session_energy_entity") == "sensor.goecharger_wh"
    assert best("home_wallbox_energy_entity") == "sensor.goecharger_eto"
    assert best("home_solar_share_entity") == "sensor.wallbox_solar_share"


def test_cupra_raval_52_catalog_profile() -> None:
    prof = get_profile("cupra_raval_52")
    assert prof is not None
    assert prof["usable_kwh"] == 52.0
    assert prof["weight_kg"] == 1628.0
    assert prof["has_heat_pump"] is False
    assert prof["ac_max_kw"] == 11.0
    assert prof["dc_peak_kw"] == 113.0
    assert prof["dc_avg_10_80_kw"] == 91.0

    curve = dict(prof["dc_curve"])
    assert curve[60.0] == 113.0
    assert curve[55.0] == 112.0
    assert curve[70.0] == 108.0
    assert curve[40.0] == 95.0
    in_win = [kw for soc, kw in prof["dc_curve"] if 10.0 <= soc <= 80.0]
    avg_10_80 = sum(in_win) / len(in_win)
    assert 89.0 <= avg_10_80 <= 93.0

    assert suggest_profile_id("CUPRA Raval Endurance") == "cupra_raval_52"


def test_reconcile_early_lower_soc() -> None:
    t0 = 1_798_000_000.0
    sess = {
        "start_ts": t0,
        "start_soc": 44,
        "curve": [{"soc": 44, "kw": 11.0}],
    }
    # Stale 44% corrected to real 40% arriving 19 minutes later
    assert reconcile_early_lower_soc(sess, 40, t0 + 19 * 60) is True
    assert sess["start_soc"] == 40
    assert sess["curve"] == []

    # Higher SoC later does nothing
    sess["curve"].append({"soc": 45, "kw": 11.0})
    assert reconcile_early_lower_soc(sess, 45, t0 + 25 * 60) is False
    assert sess["start_soc"] == 40

    # Drop after sustained climb (> start_soc + 2) is ignored
    sess_climbed = {
        "start_ts": t0,
        "start_soc": 44,
        "curve": [{"soc": 44, "kw": 11.0}, {"soc": 47, "kw": 11.0}, {"soc": 48, "kw": 11.0}, {"soc": 49, "kw": 11.0}],
    }
    assert reconcile_early_lower_soc(sess_climbed, 40, t0 + 10 * 60) is False
    assert sess_climbed["start_soc"] == 44

    # Drop after > 35 min with > 3 curve points is ignored
    sess_late = {
        "start_ts": t0,
        "start_soc": 44,
        "curve": [{"soc": 44, "kw": 3.0}, {"soc": 45, "kw": 3.0}, {"soc": 45, "kw": 3.0}, {"soc": 46, "kw": 3.0}],
    }
    assert reconcile_early_lower_soc(sess_late, 42, t0 + 50 * 60) is False
    assert sess_late["start_soc"] == 44

    # Implausible > 25% drop is ignored
    assert reconcile_early_lower_soc({"start_ts": t0, "start_soc": 50, "curve": []}, 20, t0 + 60) is False


def test_resolve_charge_end_ts_excludes_trailing_idle() -> None:
    t0 = 1_798_000_000.0
    t_done = t0 + 200 * 60
    t_unplug = t_done + 108 * 60
    # 108 min idle between charge complete and unplugging is excluded
    assert resolve_charge_end_ts(t0, t_unplug, t_done) == t_done
    assert round((resolve_charge_end_ts(t0, t_unplug, t_done) - t0) / 60.0) == 200
    # Active charging (no pause marker) keeps now_ts
    assert resolve_charge_end_ts(t0, t_done, None) == t_done
    # Pause timestamp right at start (< 30s) falls back to now_ts
    assert resolve_charge_end_ts(t0, t_done, t0 + 10.0) == t_done
