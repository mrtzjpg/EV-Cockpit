"""Unit tests for long-distance trip and charging session consolidation."""
from __future__ import annotations

from logic.trip_consolidation import (
    build_consolidated_charge,
    build_consolidated_trip,
    should_auto_merge_trip_pair,
)


def test_auto_merge_pair_rules() -> None:
    base_ts = 1_700_000_000_000
    prev_t = {
        "ts": base_ts,
        "km": 120.0,
        "driveDuration": 60,
        "track": [[48.77, 9.18], [48.55, 9.75]],
    }
    next_t = {
        "ts": base_ts + (60 + 25) * 60_000,
        "km": 95.0,
        "driveDuration": 55,
        "track": [[48.55, 9.75], [48.39, 9.99]],
    }
    dc_charge = [{"ts": base_ts + 62 * 60_000, "duration": 20, "type": "DC", "kwh": 32.0}]

    assert should_auto_merge_trip_pair(prev_t, next_t, dc_charge) is True
    assert should_auto_merge_trip_pair(prev_t, next_t, []) is False
    # Round-trip back to origin within <5 km must not auto-merge
    round_trip_next = {**next_t, "track": [[48.55, 9.75], [48.77, 9.18]]}
    assert should_auto_merge_trip_pair(prev_t, round_trip_next, dc_charge) is False
    # Explicit noAutoMerge flag blocks merge
    assert should_auto_merge_trip_pair({**prev_t, "noAutoMerge": True}, next_t, dc_charge) is False


def test_build_consolidated_trip_with_charge_and_pause_stops() -> None:
    base_ts = 1_700_000_000_000
    t1 = {
        "id": "t1", "date": "2026-10-18", "time": "08:00", "ts": base_ts,
        "km": 110.0, "kwh": 22.0, "duration": 60, "socStart": 80, "socEnd": 52,
        "from": "Stuttgart", "to": "IONITY Merklingen", "tags": ["Urlaub"],
        "roadClassBreakdown": {"urban": 5.0, "rural": 15.0, "motorway": 90.0},
    }
    t2 = {
        "id": "t2", "date": "2026-10-18", "time": "09:30", "ts": base_ts + 90 * 60_000,
        "km": 90.0, "kwh": 18.0, "duration": 50, "socStart": 80, "socEnd": 57,
        "from": "IONITY Merklingen", "to": "Muenchen", "tags": ["urlaub", "Autobahn"],
        "roadClassBreakdown": {"urban": 8.0, "rural": 12.0, "motorway": 70.0},
    }
    charges = [{
        "ts": base_ts + 63 * 60_000, "duration": 22, "type": "DC",
        "kwh": 28.0, "cost": 14.0, "peakKw": 145.0, "location": "IONITY Merklingen",
    }]

    assert build_consolidated_trip([t1], charges) is None
    assert build_consolidated_trip([{**t1, "km": 0.0}, {**t2, "km": 0.0}], charges) is None

    merged = build_consolidated_trip([t1, t2], charges, format_hhmm=lambda _: "09:00")
    assert merged is not None
    assert merged["km"] == 200.0
    assert merged["kwh"] == 40.0
    assert merged["consumption"] == 20.0
    assert merged["chargeDuration"] == 22
    assert merged["pauseDuration"] == 8
    assert merged["totalDuration"] == 140
    assert merged["tags"] == ["Urlaub", "Autobahn"]
    assert merged["stops"][0]["type"] == "charge"


def test_build_consolidated_charge_combines_pauses_and_curves() -> None:
    t0 = 1_700_000_000_000
    c1 = {
        "ts": t0, "endTs": t0 + 600_000, "duration": 10, "kwh": 10.0, "cost": 4.0,
        "type": "AC", "socStart": 30, "socEnd": 45, "peakKw": 11.0, "avgKw": 10.0,
        "location": "Stadtwerke Ditzingen", "curve": [{"soc": 30, "kw": 11.0}, {"soc": 45, "kw": 10.5}],
    }
    c2 = {
        "ts": t0 + 1_800_000, "endTs": t0 + 2_400_000, "duration": 10, "kwh": 10.0, "cost": 4.0,
        "type": "AC", "socStart": 45, "socEnd": 60, "peakKw": 11.0, "avgKw": 10.0,
        "location": "Stadtwerke Ditzingen", "curve": [{"soc": 45, "kw": 10.5}, {"soc": 60, "kw": 11.0}],
    }
    assert build_consolidated_charge([c1]) is None
    mc = build_consolidated_charge([c1, c2], format_hhmm=lambda _: "10:00")
    assert mc is not None
    assert mc["kwh"] == 20.0
    assert mc["cost"] == 8.0
    assert len(mc["pauses"]) == 1
    assert mc["pauses"][0]["durationMin"] == 20
