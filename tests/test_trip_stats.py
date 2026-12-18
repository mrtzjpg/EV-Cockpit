"""Unit tests for period efficiency scoring, discharge blocks, and period comparisons."""
from __future__ import annotations

from logic.trip_stats import (
    build_period_comparison,
    compute_period_efficiency_score,
    trip_block_soc_endpoints,
    trips_are_discharge_contiguous,
)


def test_discharge_contiguity_guards() -> None:
    base_ts = 1_700_000_000_000
    t1 = {"ts": base_ts, "duration": 20, "km": 10.0, "startKm": 1000.0, "endKm": 1010.0, "socEndRaw": 70}
    t2 = {"ts": base_ts + 3_600_000, "duration": 15, "km": 8.0, "startKm": 1010.5, "socStartRaw": 70}
    assert trips_are_discharge_contiguous(t1, t2) is True

    # Unlogged charging between trips (SoC jumped +10%) breaks contiguity
    assert trips_are_discharge_contiguous(t1, {**t2, "socStartRaw": 80}) is False
    # Odometer gap > 2.5 km breaks contiguity
    assert trips_are_discharge_contiguous(t1, {**t2, "startKm": 1020.0}) is False
    # Missing timestamps return False cleanly
    assert trips_are_discharge_contiguous({}, {}) is False
    assert trip_block_soc_endpoints({"socStartRaw": 81, "socEndRaw": 75}) == (81.0, 75.0)


def test_period_score_collecting_and_discharge_blocks() -> None:
    empty = compute_period_efficiency_score(
        [], [], [], battery_capacity_kwh=77.0, ref_urban=14.0, ref_rural=16.5, ref_motorway=22.0,
    )
    assert empty["score"] is None
    assert empty["method"] == "collecting"

    t0 = 1_700_000_000_000
    short_trips = [
        {
            "ts": t0 + i * 7_200_000,
            "date": "2026-11-10",
            "km": 8.0,
            "duration": 15,
            "startKm": 5000.0 + i * 8.0,
            "endKm": 5008.0 + i * 8.0,
            "socStartRaw": 80 - i * 2,
            "socEndRaw": 78 - i * 2,
            "roadClassBreakdown": {"urban": 5.0, "rural": 3.0, "motorway": 0.0},
            "scoreConfidence": "low",
            "scoreDetails": {
                "confidence": "low",
                "confidenceReason": "too_short_no_obd",
                "actualAdjCons": 18.0,
                "expectedCons": 16.5,
            },
        }
        for i in range(4)  # 4 * 8 km = 32 km, total SoC drop 80 -> 72 = 8% -> 6.16 kWh -> 19.25 kWh/100km
    ]
    res = compute_period_efficiency_score(
        short_trips, [], [],
        battery_capacity_kwh=77.0, ref_urban=14.0, ref_rural=16.5, ref_motorway=22.0,
        date_prefix="2026-11", elapsed_days=10.0,
    )
    assert res["method"] == "quality_with_blocks"
    assert res["block_count"] == 1
    assert res["block_short_trips"] == 4
    assert res["score"] is not None and 1 <= res["score"] <= 100


def test_period_comparison_less_driving_reward() -> None:
    cur_p = {"score": 82, "elapsed_days": 10.0, "km_per_day": 20.0, "actual_cons": 17.0}
    prev_p = {"score": 78, "elapsed_days": 10.0, "km_per_day": 30.0, "total_km_all": 300.0, "actual_cons": 18.0}
    comp = build_period_comparison(
        cur_p, prev_p, prev_label_de="Vormonat", prev_label_en="Prev month",
        avg_cons_ref=17.5, price_per_kwh=0.35,
    )
    assert comp is not None
    assert comp["score_delta"] == 4
    assert comp["less_driving"] is True
    assert comp["saved_km"] == 100.0
    assert build_period_comparison(cur_p, None, prev_label_de="", prev_label_en="", avg_cons_ref=17.5, price_per_kwh=0.35) is None
