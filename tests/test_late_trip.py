"""Unit tests for Issue #3 delayed cloud trip reconstruction and odometer-aware deduplication."""
from __future__ import annotations

from logic.late_trip import (
    estimate_late_trip_duration_sec,
    trips_are_duplicate_or_overlapping,
    validate_recorder_phone_trace,
)


def test_consecutive_short_trips_not_deduplicated() -> None:
    # 2 km drive followed closely (106s apart) by a 3 km drive must BOTH survive
    t1 = {"ts": 1_700_000_000_000, "duration": 20, "km": 2.0, "startKm": 10000.0, "endKm": 10002.0}
    t2 = {"ts": 1_700_001_306_000, "duration": 5, "km": 3.0, "startKm": 10002.0, "endKm": 10005.0}
    assert trips_are_duplicate_or_overlapping(t2, t1) is False


def test_same_odometer_trip_still_deduplicated() -> None:
    t1 = {"ts": 1_700_000_000_000, "duration": 10, "km": 2.0, "startKm": 10000.0, "endKm": 10002.0}
    t2 = {"ts": 1_700_000_120_000, "duration": 10, "km": 2.1, "startKm": 10000.0, "endKm": 10002.1}
    assert trips_are_duplicate_or_overlapping(t2, t1) is True


def test_missing_odometer_bounds_fallback_dedup() -> None:
    t1 = {"ts": 1_700_000_000_000, "duration": 10, "km": 5.0}
    t2 = {"ts": 1_700_000_180_000, "duration": 8, "km": 4.8}
    assert trips_are_duplicate_or_overlapping(t2, t1) is True


def test_estimate_late_trip_duration_excludes_idle_wait() -> None:
    est = estimate_late_trip_duration_sec(dist_km=4.0, max_gap_sec=600.0)
    assert est == 276.0  # 4 * 1.15 * 60 = 276s (< 1200s wait)

    clamped = estimate_late_trip_duration_sec(dist_km=25.0, max_gap_sec=600.0)
    assert clamped == 600.0


def test_validate_recorder_phone_trace_recovers_route_and_times() -> None:
    base_ts = 1_700_000_000.0
    # ~1.1 km segments northward along lon 9.10
    samples = [
        {"lat": 48.8000, "lon": 9.1000, "ts": base_ts + 0},
        {"lat": 48.8000, "lon": 9.1000, "ts": base_ts + 120},  # stationary pre-drive dwell
        {"lat": 48.8080, "lon": 9.1000, "ts": base_ts + 200},
        {"lat": 48.8160, "lon": 9.1000, "ts": base_ts + 280},
        {"lat": 48.8240, "lon": 9.1000, "ts": base_ts + 360},
        {"lat": 48.8320, "lon": 9.1000, "ts": base_ts + 440},
        {"lat": 48.8320, "lon": 9.1000, "ts": base_ts + 600},  # parked dwell
    ]
    res = validate_recorder_phone_trace(
        samples,
        vehicle_start_pt=[48.8000, 9.1000],
        vehicle_end_pt=[48.8320, 9.1000],
        odo_delta_km=3.56,
        arrival_ts=base_ts + 600,
    )
    assert res is not None
    assert res["start_ts"] == base_ts + 120
    assert res["end_ts"] == base_ts + 440
    assert len(res["track"]) == 5
    assert 3.4 <= res["distance_km"] <= 3.7


def test_validate_recorder_phone_trace_rejects_phone_left_at_home() -> None:
    base_ts = 1_700_000_000.0
    samples = [
        {"lat": 48.8000, "lon": 9.1000, "ts": base_ts + i * 60}
        for i in range(6)
    ]
    res = validate_recorder_phone_trace(
        samples,
        vehicle_start_pt=[48.8000, 9.1000],
        vehicle_end_pt=[48.8320, 9.1000],
        odo_delta_km=3.6,
        arrival_ts=base_ts + 400,
    )
    assert res is None
