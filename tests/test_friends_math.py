"""Unit tests for anonymized catalog export and P2P friends stats sanitization."""
from __future__ import annotations

from logic.friends_math import (
    build_anonymized_catalog_profile_data,
    build_friend_stats_packet_data,
    sanitize_friend_packet_data,
)


def test_build_anonymized_catalog_profile_no_pii() -> None:
    trips = [
        {
            "km": 35.0,
            "consumption": 18.0,
            "scoreConfidence": "high",
            "roadClassBreakdown": {"urban": 15.0, "rural": 20.0, "motorway": 0.0},
            "scoreDetails": {"actualAdjCons": 18.0, "tempFactor": 1.0, "windFactor": 1.0, "precipFactor": 1.0, "tireFactor": 1.0},
            "track": [[48.8, 9.1], [48.9, 9.2]],
        }
    ]
    charges = [
        {
            "type": "DC",
            "peakKw": 140.0,
            "curve": [
                {"soc": 10, "kw": 135.0},
                {"soc": 25, "kw": 140.0},
                {"soc": 50, "kw": 115.0},
                {"soc": 80, "kw": 72.0},
            ],
        }
    ]
    prof = build_anonymized_catalog_profile_data(
        trips,
        charges,
        vehicle_profile={"make": "Ford", "model": "Capri", "variant": "ER RWD"},
        ref_urban_kwh_100=14.0,
        ref_rural_kwh_100=16.0,
        ref_motorway_kwh_100=22.0,
        dc_base_avg_kw=110.0,
        battery_capacity_kwh=77.0,
        vehicle_weight_kg=2100.0,
        vehicle_has_heat_pump=True,
        vehicle_profile_id="ford_capri_er_rwd",
        friend_vehicle_label="Ford Capri",
        vehicle_name="Quix",
        ev_cockpit_version="0.13.0",
        default_dc_shape=[(10, 0.9), (50, 0.7), (80, 0.45)],
        learned_weather_profile={"is_learned": False},
    )
    assert prof["anonymized"] is True
    assert prof["dc_charging"]["source"] == "measured"
    serialized = str(prof)
    assert "48.8" not in serialized and "9.1" not in serialized


def test_build_and_sanitize_friend_packet() -> None:
    pkt = build_friend_stats_packet_data(
        sender_id="abc123",
        efficiency_summary={
            "score_30d": 88,
            "by_month": {
                "2026-12": {
                    "score": 91,
                    "actual_cons": 17.4,
                    "km_per_day": 42.3,
                    "km": 550.0,
                    "comparison": {"km_per_day_delta_pct": 12},
                }
            },
        },
        ym="2026-12",
        updated_at_iso="2026-12-14T20:00:00Z",
        friend_nickname="Moritz",
        friend_vehicle_label="Ford Capri",
        vehicle_profile_label="",
        vehicle_name="Capri",
    )
    assert pkt["month_score"] == 91
    assert "track" not in pkt and "lat" not in pkt

    sanitized = sanitize_friend_packet_data(
        {
            **pkt,
            "sender_id": "peer999",
            "month_score": 150,  # clamped to 100
            "gps_secret": [48.8, 9.1],  # stripped
        },
        own_sender_id="abc123",
        default_month="2026-12",
        default_updated_at="2026-12-14T20:00:00Z",
    )
    assert sanitized is not None
    assert sanitized["month_score"] == 100
    assert "gps_secret" not in sanitized

    # Self-echo or malformed packets are rejected
    assert sanitize_friend_packet_data(pkt, own_sender_id="abc123", default_month="2026-12", default_updated_at="x") is None
    assert sanitize_friend_packet_data("invalid", own_sender_id="abc123", default_month="2026-12", default_updated_at="x") is None
