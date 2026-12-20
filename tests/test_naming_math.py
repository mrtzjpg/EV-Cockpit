"""Unit tests for pure geocoding cache keys, CPO extraction, and trip naming."""
from __future__ import annotations

from logic.naming_math import (
    apply_geo_to_trip_dict,
    extract_cpo_name,
    geo_cache_key,
    is_placeholder_place,
    normalize_arcgis_query_url,
)


def test_geo_cache_key_and_placeholder() -> None:
    assert geo_cache_key(48.82614, 9.06712) == "48.8261,9.0671"
    assert is_placeholder_place("") is True
    assert is_placeholder_place("Unterwegs") is True
    assert is_placeholder_place("Fahrt (14:00)") is True
    assert is_placeholder_place("IONITY Merklingen") is False


def test_extract_cpo_name_and_arcgis_url() -> None:
    assert extract_cpo_name("IONITY Merklingen") == "IONITY"
    assert extract_cpo_name("EnBW mobility+ Hub") == "EnBW"
    assert extract_cpo_name("Stadtwerke Ditzingen GmbH", allow_generic_operator=True) == "Stadtwerke Ditzingen"
    assert extract_cpo_name("Pflugfelder Strasse 7") == ""

    assert normalize_arcgis_query_url("https://example.org/FeatureServer/0") == ["https://example.org/FeatureServer/0/query"]
    assert normalize_arcgis_query_url("https://example.org/FeatureServer") == [
        "https://example.org/FeatureServer/0/query",
        "https://example.org/FeatureServer/7/query",
    ]
    assert normalize_arcgis_query_url("https://example.org/other") == []


def test_apply_geo_to_trip_dict_same_vs_different_city() -> None:
    cache = {
        "48.8261,9.0671": {"city": "Ditzingen", "district": "Ditzingen", "address": "Am Laien 1"},
        "48.8310,9.0700": {"city": "Ditzingen", "district": "Ditzingen", "address": "Muenchinger Str. 6"},
        "48.7758,9.1829": {"city": "Stuttgart", "district": "Mitte", "address": "Koenigstrasse 1"},
    }
    same_city_trip: dict = {
        "track": [[48.8261, 9.0671], [48.8310, 9.0700]],
        "from": "Unterwegs",
        "to": "Unterwegs",
        "stops": [{"lat": 48.7758, "lon": 9.1829, "location": "Ladestation"}],
    }
    assert apply_geo_to_trip_dict(same_city_trip, cache) is True
    assert same_city_trip["from"] == "Am Laien 1"
    assert same_city_trip["to"] == "Muenchinger Str. 6"
    assert same_city_trip["stops"][0]["location"] == "Stuttgart"

    diff_city_trip: dict = {
        "track": [[48.8261, 9.0671], [48.7758, 9.1829]],
        "from": "Unterwegs",
        "to": "Unterwegs",
    }
    assert apply_geo_to_trip_dict(diff_city_trip, cache) is True
    assert diff_city_trip["from"] == "Ditzingen"
    assert "Stuttgart" in diff_city_trip["to"]

    manual_trip: dict = {"nameManual": True, "track": [[48.8261, 9.0671], [48.7758, 9.1829]], "from": "Custom"}
    assert apply_geo_to_trip_dict(manual_trip, cache, include_manual=False) is True
    assert manual_trip["from"] == "Custom"
    assert "to" not in manual_trip
    assert manual_trip["startCity"] == "Ditzingen"
    assert manual_trip["endCity"] == "Stuttgart"
    assert apply_geo_to_trip_dict(manual_trip, cache, include_manual=False) is False
