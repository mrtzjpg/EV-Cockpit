"""Unit tests for charging losses, DC tapering ETA, CPO matching, and pause extraction."""
from __future__ import annotations

from logic.charging_math import (
    apply_charging_loss,
    compute_measured_loss_pct,
    cpo_matches,
    estimate_dc_tapering_minutes,
    extract_charge_pauses,
    interp_curve_points,
    is_charge_dc,
    is_osm_element_dc,
    merge_charge_curves,
)


def test_apply_charging_loss_ac_and_dc() -> None:
    assert apply_charging_loss(20.0, "AC", 10.0, 5.0) == (22.0, 10.0)
    assert apply_charging_loss(40.0, "DC", 10.0, 5.0) == (42.0, 5.0)
    assert apply_charging_loss(20.0, "AC", 0.0, 0.0) == (20.0, 0.0)
    # Upper clamping safety
    assert apply_charging_loss(10.0, "AC", 50.0, 5.0) == (13.0, 30.0)


def test_compute_measured_loss_pct() -> None:
    assert compute_measured_loss_pct(22.0, 19.8) == 10.0
    assert compute_measured_loss_pct(20.0, 20.0) == 0.0
    assert compute_measured_loss_pct(18.0, 20.0) is None
    assert compute_measured_loss_pct(0.1, 0.1) is None


def test_dc_classification_and_cpo_matching() -> None:
    assert is_charge_dc({"type": "DC", "peakKw": 11.0}) is True
    assert is_charge_dc({"type": "AC", "peakKw": 75.0}) is True
    assert is_charge_dc({"type": "AC", "peakKw": 11.0}) is False

    assert cpo_matches("IONITY GmbH", "Ionity") is True
    assert cpo_matches("EnBW mobility+", "EnBW") is True
    assert cpo_matches("Stadtwerke Ditzingen", "IONITY") is False

    assert is_osm_element_dc({"socket:type2_combo": "4"}) is True
    assert is_osm_element_dc({"output": "150 kW"}) is True
    assert is_osm_element_dc({"socket:type2": "2", "output": "11 kW"}) is False


def test_estimate_dc_tapering_minutes() -> None:
    mins = estimate_dc_tapering_minutes(
        soc=20.0,
        target_soc=80.0,
        current_kw=120.0,
        battery_capacity_kwh=77.0,
        charges=[],
    )
    assert 20.0 <= mins <= 50.0
    assert estimate_dc_tapering_minutes(80.0, 80.0, 120.0, 77.0, []) == 0.0


def test_merge_curves_and_extract_pauses() -> None:
    parts = [
        {
            "ts": 1_700_000_000_000,
            "endTs": 1_700_000_600_000,
            "socEnd": 40,
            "curve": [{"soc": 20, "kw": 11.0}, {"soc": 40, "kw": 10.5}],
        },
        {
            "ts": 1_700_001_500_000,
            "endTs": 1_700_002_100_000,
            "socStart": 40,
            "curve": [{"soc": 40, "kw": 11.1}, {"soc": 60, "kw": 11.0}],
        },
    ]
    merged = merge_charge_curves(parts)
    assert merged == [
        {"soc": 20, "kw": 11.0},
        {"soc": 40, "kw": 10.8},
        {"soc": 60, "kw": 11.0},
    ]

    pauses = extract_charge_pauses(parts, format_hhmm=lambda _ms: "01:00")
    assert len(pauses) == 1
    assert pauses[0]["soc"] == 40
    assert pauses[0]["durationMin"] == 15


def test_interp_curve_points_edges() -> None:
    assert interp_curve_points([], 50.0) == 0.0
    pts = [(10.0, 100.0), (50.0, 60.0)]
    assert interp_curve_points(pts, 0.0) == 100.0
    assert interp_curve_points(pts, 30.0) == 80.0
    assert interp_curve_points(pts, 90.0) == 60.0
