"""Unit tests for pure EV Wrapped engine, Variante B schedule, benchmarks & quizzes."""
from __future__ import annotations

from datetime import datetime

from logic.wrapped import build_wrapped_summary, evaluate_wrapped_schedule


def _sample_data():
    trips = [
        {
            "date": "2026-01-10",
            "km": 120.0,
            "kwh": 26.4,
            "duration": 80,
            "eff_score": 74,
            "elev_gain_m": 450,
            "temp_c": -1.5,
            "from": "Stuttgart",
            "to": "Ulm",
            "road_mix": {"urban": 15.0, "rural": 25.0, "motorway": 80.0},
        },
        {
            "date": "2026-07-15",
            "km": 420.0,
            "kwh": 75.6,
            "duration": 250,
            "eff_score": 86,
            "elev_gain_m": 1200,
            "temp_c": 26.0,
            "from": "Stuttgart",
            "to": "Munich",
            "road_mix": {"urban": 20.0, "rural": 40.0, "motorway": 360.0},
        },
        {
            "date": "2026-10-03",
            "km": 60.0,
            "kwh": 9.6,
            "duration": 55,
            "eff_score": 91,
            "elev_gain_m": 180,
            "temp_c": 16.5,
            "from": "Stuttgart",
            "to": "Munich",
            "road_mix": {"urban": 35.0, "rural": 25.0, "motorway": 0.0},
        },
        # Merged leg should be ignored
        {
            "date": "2026-10-03",
            "km": 200.0,
            "kwh": 40.0,
            "merged_into": "parent_1",
        },
        # Previous year baseline
        {
            "date": "2025-12-20",
            "km": 100.0,
            "kwh": 22.0,
            "duration": 70,
            "eff_score": 70,
        },
    ]
    charges = [
        {"date": "2026-01-10", "kwh": 45.0, "cost": 18.0, "type": "DC", "kw_peak": 135.0, "cpo": "IONITY", "ice_savings": 12.0, "ice_fuel_l": 8.0, "co2_saved_kg": 18.0},
        {"date": "2026-07-15", "kwh": 52.0, "cost": 22.0, "type": "DC", "kw_peak": 152.0, "cpo": "IONITY", "ice_savings": 15.0, "ice_fuel_l": 10.0, "co2_saved_kg": 22.0},
        {"date": "2026-09-01", "kwh": 30.0, "cost": 9.0, "type": "AC", "kw_peak": 11.0, "cpo": "EnBW", "ice_savings": 8.0, "ice_fuel_l": 5.5, "co2_saved_kg": 12.0},
        {"date": "2026-10-03", "kwh": 20.0, "cost": 7.0, "type": "AC", "kw_peak": 11.0, "cpo": "Tesla", "ice_savings": 5.0, "ice_fuel_l": 3.5, "co2_saved_kg": 9.0},
    ]
    climate = [{"date": "2026-01-10", "kwh": 1.4, "duration_min": 30, "camping": False}]
    return trips, charges, climate


def test_variante_b_schedule_windows_and_dedupe() -> None:
    trips, charges, _ = _sample_data()
    # Dec 14 -> no preview yet
    r1 = evaluate_wrapped_schedule(datetime(2026, 12, 14, 10, 0), trips, charges)
    assert r1["banner"] is None and r1["push"] is None

    # Dec 15 08:00 -> banner visible, push waits until 09:00
    r2 = evaluate_wrapped_schedule(datetime(2026, 12, 15, 8, 0), trips, charges)
    assert r2["banner"]["key"] == "year_preview:2026"
    assert r2["banner"]["is_preview"] is True
    assert r2["push"] is None

    # Dec 15 09:30 -> banner + push
    r3 = evaluate_wrapped_schedule(datetime(2026, 12, 15, 9, 30), trips, charges)
    assert r3["push"]["key"] == "year_preview:2026"

    # Already notified -> push suppressed, banner stays
    r4 = evaluate_wrapped_schedule(datetime(2026, 12, 16, 10, 0), trips, charges, notified_keys=["year_preview:2026"])
    assert r4["banner"]["key"] == "year_preview:2026"
    assert r4["push"] is None

    # Jan 1 10:00 -> final yearly wrapped for 2026
    r5 = evaluate_wrapped_schedule(datetime(2027, 1, 1, 10, 0), trips, charges)
    assert r5["banner"]["key"] == "year_final:2026"
    assert r5["banner"]["is_preview"] is False
    assert r5["push"]["key"] == "year_final:2026"

    # Feb 1 10:00 -> monthly banner & push for Jan (if enough trips)
    jan_trips = [
        {"date": "2027-01-05", "km": 30.0},
        {"date": "2027-01-12", "km": 25.0},
    ]
    r6 = evaluate_wrapped_schedule(datetime(2027, 2, 1, 10, 0), jan_trips, [])
    assert r6["banner"]["key"] == "month:2027-01"
    assert r6["push"]["key"] == "month:2027-01"


def test_yearly_wrapped_summary_benchmarks_quizzes_and_friends() -> None:
    trips, charges, climate = _sample_data()
    res = build_wrapped_summary(
        trips,
        charges,
        climate,
        mode="year",
        period="2026",
        now_dt=datetime(2026, 12, 20, 12, 0),
        country_code="DE",
        profile_avg_cons=20.0,
        friends_peers=[{"score": 92}, {"score": 70}],
        vehicle_name="Test EV",
    )
    assert res["totals"]["trips"] == 3
    assert res["totals"]["km"] == 600.0
    assert res["best_month"]["month_idx"] == 6  # July
    assert res["charging"]["top_cpo"]["name"] == "IONITY"
    assert res["charging"]["peak_kw"] == 152.0
    assert res["comparisons"]["benchmark"]["km_source"] == "KBA"
    assert res["comparisons"]["friends_rank"] == {"rank": 2, "total": 3}
    assert res["personality"]["id"] == "fast_charger"
    assert len(res["quizzes"]) == 3
    assert [q["id"] for q in res["quizzes"]] == ["distance", "top_month", "top_cpo"]
    assert res["top_destinations"][0]["name"] == "Munich"
    assert res["comfort"]["climate_count"] == 1


def test_monthly_wrapped_summary_has_no_quizzes_and_empty_safe() -> None:
    trips, charges, _ = _sample_data()
    m_res = build_wrapped_summary(
        trips,
        charges,
        [],
        mode="month",
        period="2026-07",
        now_dt=datetime(2026, 12, 20, 12, 0),
        country_code="US",
        is_imperial=True,
        currency_symbol="$",
    )
    assert m_res["mode"] == "month"
    assert m_res["quizzes"] == []
    assert m_res["totals"]["km"] == 420.0
    assert m_res["comparisons"]["benchmark"]["km_source"] == "FHWA"

    empty = build_wrapped_summary([], [], [], mode="year", now_dt=datetime(2026, 12, 20))
    assert empty["totals"]["km"] == 0.0
    assert empty["quizzes"] == []


def test_wrapped_reads_real_camelcase_storage_fields() -> None:
    trips = [
        {
            "date": "2026-01-15",
            "km": 80.0,
            "kwh": 18.4,
            "duration": 55,
            "score": 82,
            "elevGainM": 210,
            "ambientTempC": 0.5,
            "elevAdjustedCons": 21.8,
            "roadClassBreakdown": {"urban": 20.0, "rural": 35.0, "motorway": 25.0},
            "to": "Stuttgart",
        },
        {
            "date": "2026-07-20",
            "km": 100.0,
            "kwh": 16.0,
            "duration": 65,
            "score": 94,
            "elevGainM": 320,
            "ambientTempC": 28.0,
            "elevAdjustedCons": 15.2,
            "roadClassBreakdown": {"urban": 10.0, "rural": 30.0, "motorway": 60.0},
            "to": "Freiburg",
        },
    ]
    charges = [
        {
            "date": "2026-01-15",
            "kwh": 40.0,
            "cost": 14.0,
            "effectiveCost": 16.5,
            "type": "DC",
            "peakKw": 145.0,
            "solarPct": 40.0,
            "fuelSavings": 11.2,
            "fuelSavedLiters": 15.4,
            "co2SavedKg": 24.5,
            "location": "IONITY Merklingen",
        }
    ]
    climate = [{"date": "2026-01-15", "kwh": 1.2, "duration": 120, "mode": "camping"}]
    res = build_wrapped_summary(trips, charges, climate, mode="year", period="2026", now_dt=datetime(2026, 12, 20))
    assert res["totals"]["avg_score"] == 88
    assert res["totals"]["ascent_m"] == 530
    assert res["road_mix"]["motorway_pct"] == 47
    assert res["records"]["coldest_trip"]["temp_c"] == 0.5
    assert res["records"]["warmest_trip"]["temp_c"] == 28.0
    assert res["records"]["winter_cons"] == 23.0
    assert res["records"]["summer_cons"] == 16.0
    assert res["charging"]["cost"] == 16.5
    assert res["charging"]["peak_kw"] == 145.0
    assert res["charging"]["ice_savings"] == 11.2
    assert res["charging"]["ice_fuel_l"] == 15.4
    assert res["charging"]["co2_saved_kg"] == 24.5
    assert res["charging"]["solar_pct"] == 40
    assert res["comfort"]["camping_hours"] == 2.0


def test_monthly_wrapped_prev_month_compare_and_ytd() -> None:
    trips = [
        {"date": "2026-01-10", "km": 100.0, "kwh": 20.0, "score": 78},
        {"date": "2026-06-15", "km": 200.0, "kwh": 38.0, "score": 80},
        {"date": "2026-07-10", "km": 300.0, "kwh": 54.0, "score": 86},
        # Future month relative to July -> MUST be excluded from YTD!
        {"date": "2026-10-05", "km": 500.0, "kwh": 90.0, "score": 90},
    ]
    charges = [
        {"date": "2026-01-10", "kwh": 20.0, "cost": 8.0, "fuelSavings": 5.0, "co2SavedKg": 8.0},
        {"date": "2026-06-15", "kwh": 40.0, "cost": 16.0, "fuelSavings": 10.0, "co2SavedKg": 16.0},
        {"date": "2026-07-10", "kwh": 60.0, "cost": 22.0, "fuelSavings": 15.0, "co2SavedKg": 24.0},
        {"date": "2026-10-05", "kwh": 90.0, "cost": 35.0, "fuelSavings": 25.0, "co2SavedKg": 40.0},
    ]
    res = build_wrapped_summary(trips, charges, [], mode="month", period="2026-07", now_dt=datetime(2026, 12, 20))
    cmp_m = res["prev_month_compare"]
    assert cmp_m["prev_period"] == "2026-06"
    assert cmp_m["has_data"] is True
    assert cmp_m["delta_km"] == 100.0
    assert cmp_m["delta_km_pct"] == 50
    assert cmp_m["delta_cons"] == -1.0
    assert cmp_m["delta_score"] == 6
    assert cmp_m["delta_cost"] == 6.0

    ytd = res["ytd"]
    assert ytd["year"] == "2026"
    assert ytd["km"] == 600.0
    assert ytd["charged_kwh"] == 120.0
    assert ytd["ice_savings"] == 30.0
    assert ytd["share_of_year_km_pct"] == 50


def test_wrapped_uses_period_efficiency_score_for_parity() -> None:
    from logic.trip_stats import compute_period_efficiency_score

    trips = [
        {
            "date": "2026-10-10",
            "km": 120.0,
            "kwh": 24.0,
            "score": 84,
            "scoreConfidence": "high",
            "scoreDetails": {
                "confidence": "high",
                "actualAdjCons": 20.0,
                "expectedCons": 21.4,
            },
        },
        {
            "date": "2026-11-12",
            "km": 90.0,
            "kwh": 18.0,
            "score": 80,
            "scoreConfidence": "high",
            "scoreDetails": {
                "confidence": "high",
                "actualAdjCons": 20.0,
                "expectedCons": 21.4,
            },
        },
        # Unreliable noisy short trips with low raw score (should be excluded by period score)
        {
            "date": "2026-12-01",
            "km": 1.2,
            "kwh": 0.8,
            "score": 30,
            "scoreConfidence": "low",
            "scoreDetails": {
                "confidence": "low",
                "confidenceReason": "noisy_spike",
                "actualAdjCons": 60.0,
                "expectedCons": 21.0,
            },
        },
        {
            "date": "2026-12-02",
            "km": 1.5,
            "kwh": 0.9,
            "score": 35,
            "scoreConfidence": "low",
            "scoreDetails": {
                "confidence": "low",
                "confidenceReason": "noisy_spike",
                "actualAdjCons": 58.0,
                "expectedCons": 21.0,
            },
        },
    ]
    now = datetime(2026, 12, 20, 12, 0)
    expected = compute_period_efficiency_score(
        trips,
        [],
        [],
        battery_capacity_kwh=77.0,
        ref_urban=15.5,
        ref_rural=16.5,
        ref_motorway=21.5,
        days=None,
        date_prefix="2026",
        now_ts_ms=int(now.timestamp() * 1000),
    )
    res = build_wrapped_summary(
        trips,
        [],
        [],
        mode="year",
        period="2026",
        now_dt=now,
        battery_capacity_kwh=77.0,
        ref_urban=15.5,
        ref_rural=16.5,
        ref_motorway=21.5,
    )
    raw_mean = round((84 + 80 + 30 + 35) / 4)
    assert expected["score"] is not None
    assert expected["score"] != raw_mean
    assert res["totals"]["avg_score"] == int(expected["score"])
    assert res["comparisons"]["is_weather_adjusted"] is True
    assert res["comparisons"]["class_ref_cons"] == expected["expected_cons"]


def test_explorer_cities_countries_states_and_long_trips() -> None:
    from logic.wrapped_explorer import compute_explorer_summary

    home = (48.7758, 9.1829)  # Stuttgart
    innsbruck = (47.2692, 11.4041)
    bolzano = (46.4983, 11.3548)
    trips = [
        {
            "date": "2026-06-10",
            "km": 220.0,
            "from": "Stuttgart",
            "to": "Innsbruck",
            "startCity": "Stuttgart",
            "endCity": "Innsbruck",
            "startCountry": "DE",
            "endCountry": "AT",
            "startState": "Baden-Württemberg",
            "endState": "Tirol",
            "track": [list(home), list(innsbruck)],
            "stops": [{"type": "charge", "lat": 47.4, "lon": 11.1, "location": "Garmisch"}],
        },
        {
            "date": "2026-06-12",
            "km": 125.0,
            "from": "Innsbruck",
            "to": "Bozen",
            "startCity": "Innsbruck",
            "endCity": "Bozen",
            "startCountry": "AT",
            "endCountry": "IT",
            "startState": "Tirol",
            "endState": "Südtirol",
            "track": [list(innsbruck), list(bolzano)],
        },
        {
            "date": "2026-07-01",
            "km": 12.0,
            "from": "Schillerstraße 12",
            "to": "Hauptstraße 4",
        },
    ]
    exp = compute_explorer_summary(trips, [], home_lat=home[0], home_lon=home[1], home_country="DE")
    # Street addresses must NOT inflate city count
    assert exp["cities_count"] == 4  # Stuttgart, Innsbruck, Garmisch, Bozen
    assert exp["countries"] == ["AT", "DE", "IT"]
    assert exp["countries_count"] == 3
    assert "Tirol" in exp["states"]
    assert exp["long_trips"]["count"] == 2
    assert exp["long_trips"]["total_km"] == 345.0
    assert exp["long_trips"]["share_of_km_pct"] == 97
    assert exp["long_trips"]["longest_roadtrip"]["charge_stops"] == 1
    assert exp["farthest_from_home"]["place"] == "Bozen"
    assert exp["farthest_from_home"]["km"] > 280.0


def test_vacation_detection_overnight_vs_daytrip() -> None:
    from logic.wrapped_explorer import detect_vacations

    home = (48.7758, 9.1829)  # Stuttgart
    munich = (48.1351, 11.5820)  # ~190 km away
    near = (48.88, 9.20)  # ~12 km away
    trips = [
        # 1) Multi-day vacation (3 nights, outbound + sightseeing + return)
        {"date": "2026-05-01", "km": 220.0, "from": "Stuttgart", "to": "München", "endCity": "München", "endCountry": "DE", "track": [list(home), list(munich)]},
        {"date": "2026-05-02", "km": 35.0, "from": "München", "to": "Starnberg", "endCity": "Starnberg", "endCountry": "DE", "track": [list(munich), [47.997, 11.34]]},
        {"date": "2026-05-04", "km": 218.0, "from": "München", "to": "Stuttgart", "endCity": "Stuttgart", "endCountry": "DE", "track": [list(munich), list(home)]},
        # 2) Same-day round-trip (nights == 0 -> NOT a vacation)
        {"date": "2026-06-10", "km": 210.0, "from": "Stuttgart", "to": "München", "track": [list(home), list(munich)]},
        {"date": "2026-06-10", "km": 210.0, "from": "München", "to": "Stuttgart", "track": [list(munich), list(home)]},
        # 3) Nearby overnight stay (~12 km away -> NOT a vacation)
        {"date": "2026-07-01", "km": 14.0, "from": "Stuttgart", "to": "Ludwigsburg", "track": [list(home), list(near)]},
        {"date": "2026-07-03", "km": 14.0, "from": "Ludwigsburg", "to": "Stuttgart", "track": [list(near), list(home)]},
    ]
    res = detect_vacations(trips, home_lat=home[0], home_lon=home[1], home_country="DE")
    assert res["count"] == 1
    assert res["total_nights"] == 3
    assert res["longest"]["destination"] in ("München", "Starnberg")
    assert res["longest"]["total_km"] == 473.0
    assert res["longest"]["trips_count"] == 3

    # No-GPS fallback test
    no_gps_trips = [
        {"date": "2026-08-10", "km": 260.0, "from": "Stuttgart", "to": "Freiburg", "endCountry": "DE"},
        {"date": "2026-08-12", "km": 255.0, "from": "Freiburg", "to": "Stuttgart", "endCountry": "DE"},
    ]
    res_fb = detect_vacations(no_gps_trips, home_country="DE")
    assert res_fb["count"] == 1
    assert res_fb["total_nights"] == 2
    assert res_fb["longest"]["destination"] == "Freiburg"


def test_apply_geo_preserves_manual_name_but_adds_country_state() -> None:
    from logic.naming_math import apply_geo_to_trip_dict, geo_cache_key

    trip = {
        "from": "Oma",
        "to": "Ferienhaus",
        "nameManual": True,
        "track": [[48.7758, 9.1829], [46.4983, 11.3548]],
    }
    cache = {
        geo_cache_key(48.7758, 9.1829): {"city": "Stuttgart", "district": "Mitte", "address": "Königstr. 1", "country_code": "DE", "state": "Baden-Württemberg"},
        geo_cache_key(46.4983, 11.3548): {"city": "Bozen", "district": "Zentrum", "address": "Via Roma 5", "country_code": "IT", "state": "Südtirol"},
    }
    changed = apply_geo_to_trip_dict(trip, cache, force=True, include_manual=False)
    assert changed is True
    assert trip["from"] == "Oma"
    assert trip["to"] == "Ferienhaus"
    assert trip["startCity"] == "Stuttgart"
    assert trip["startCountry"] == "DE"
    assert trip["startState"] == "Baden-Württemberg"
    assert trip["endCity"] == "Bozen"
    assert trip["endCountry"] == "IT"
    assert trip["endState"] == "Südtirol"




