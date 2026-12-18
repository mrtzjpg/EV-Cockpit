"""Unit tests for pure weather evaluation, wind components, and Open-Meteo parsing."""
from __future__ import annotations

from datetime import UTC, datetime

from logic.weather_math import (
    aggregate_leg_weather_onto_parent,
    apply_weather_sample_to_trip,
    compute_trip_wind_components,
    evaluate_weather_for_departure,
    parse_open_meteo_hourly_payload,
)


def test_evaluate_weather_for_departure() -> None:
    dep = datetime(2026, 12, 15, 7, 30, tzinfo=UTC)
    forecast = [
        {"datetime": "2026-12-15T06:00:00Z", "temperature": 2.5, "precipitation": 0.0, "condition": "cloudy"},
        {"datetime": "2026-12-15T07:00:00Z", "temperature": -1.2, "precipitation": 0.4, "condition": "snowy"},
    ]
    min_t, need_defrost = evaluate_weather_for_departure(forecast, dep, lead_minutes=15, frost_threshold=2.0)
    assert min_t == -1.2
    assert need_defrost is True

    assert evaluate_weather_for_departure([], dep, lead_minutes=15, frost_threshold=2.0) == (None, False)


def test_compute_trip_wind_components() -> None:
    track_north = [[48.80, 9.10], [48.85, 9.10], [48.90, 9.10]]
    # Wind blowing from North (0 deg) against Northbound travel -> positive headwind
    hw, cw = compute_trip_wind_components(
        track_north,
        wind_speed_kmh=20.0,
        wind_dir_deg=0.0,
        road_breakdown={"urban": 0.0, "rural": 0.0, "motorway": 10.0},
    )
    assert hw is not None and hw > 14.0
    assert cw == 0.0
    assert compute_trip_wind_components(track_north, 0.2, 0.0) == (0.0, 0.0)
    assert compute_trip_wind_components([[48.80, 9.10]], 20.0, 0.0) == (None, None)


def test_parse_open_meteo_apply_and_aggregate() -> None:
    payload = {
        "hourly": {
            "time": ["2026-12-14T10:00", "2026-12-14T11:00"],
            "temperature_2m": [3.2, None],
            "precipitation": [0.6, 0.0],
            "rain": [0.6, 0.0],
            "snowfall": [0.0, 0.0],
            "weather_code": [61, 3],
            "wind_speed_10m": [18.4, 10.0],
            "wind_direction_10m": [270.0, 180.0],
            "wind_gusts_kmh": [],
        }
    }
    parsed = parse_open_meteo_hourly_payload(payload)
    assert len(parsed) == 1
    assert parsed["2026-12-14T10:00"]["temp_c"] == 3.2
    assert parse_open_meteo_hourly_payload({}) == {}

    trip: dict = {"track": [[48.80, 9.10], [48.85, 9.10]]}
    assert apply_weather_sample_to_trip(trip, parsed["2026-12-14T10:00"]) is True
    assert trip["isWet"] is True
    assert trip["ambientTempC"] == 3.2
    assert apply_weather_sample_to_trip({}, {}) is False

    parent: dict = {}
    aggregate_leg_weather_onto_parent(
        parent,
        [
            {"ambientTempC": 2.0, "isWet": True, "headwindKmh": 10.0, "km": 20.0, "windSpeedKmh": 15.0, "precipType": "rain", "precipMm": 1.2, "snowCm": 0.0},
            {"ambientTempC": 6.0, "isWet": False, "headwindKmh": 0.0, "km": 20.0, "windSpeedKmh": 5.0, "precipType": "dry", "precipMm": 0.0, "snowCm": 0.0},
        ],
    )
    assert parent["ambientTempC"] == 4.0
    assert parent["isWet"] is True
    assert parent["precipType"] == "rain"
