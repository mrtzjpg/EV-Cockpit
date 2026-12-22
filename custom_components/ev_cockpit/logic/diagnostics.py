"""Pure anonymization & diagnostics bundle builder for EV Cockpit (0 HA imports)."""
from __future__ import annotations

import re
from typing import Any

_VIN_RE = re.compile(r"(?<![A-Za-z0-9])(?=[A-HJ-NPR-Z0-9]*[A-Z])(?=[A-HJ-NPR-Z0-9]*[0-9])[A-HJ-NPR-Z0-9]{17}(?![A-Za-z0-9])", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_URL_RE = re.compile(r"https?://[^\s'\"<>]+", re.IGNORECASE)
_IPV4_RE = re.compile(r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)")
_GPS_PAIR_RE = re.compile(r"-?\d{1,2}\.\d{4,}\s*,\s*-?\d{1,3}\.\d{4,}")

_CONFIG_PRESENCE_KEYS = frozenset(
    {
        "carto_api_key",
        "here_api_key",
        "abrp_token",
        "abrp_api_key",
        "friend_share_secret",
        "friend_webhook_urls",
        "friend_mqtt_topic",
        "notify_service",
        "notification_url",
        "vehicle_bt_match",
        "custom_car_image",
        "vehicle_device_id",
        "evcc_loadpoint_device_id",
        "phone_bt_sensors",
        "phone_tracker_entities",
    }
)
_CONFIG_REDACT_VALUE_KEYS = frozenset(
    {
        "friend_nickname",
        "friend_vehicle_label",
    }
)
_CONFIG_DROP_KEYS = frozenset(
    {
        "geo_cache",
        "last_dashboard_url",
    }
)

_SAFE_ENTITY_ATTRS = (
    "unit_of_measurement",
    "device_class",
    "state_class",
    "min",
    "max",
    "step",
    "mode",
    "hvac_modes",
    "hvac_action",
    "current_temperature",
    "temperature",
    "supported_features",
    "plugStatus",
    "plug_status",
    "chargingStatus",
    "charging_status",
    "battery_level",
    "icon",
)
_SAFE_TRACKER_STATES = frozenset({"home", "not_home", "away", "unknown", "unavailable", "none"})

_SAFE_TRIP_KEYS = (
    "ts",
    "date",
    "time",
    "duration",
    "durationEstimated",
    "duration_min",
    "km",
    "dist_km",
    "kwh",
    "consumption",
    "kwh_100km",
    "socStart",
    "socEnd",
    "socStartRaw",
    "socEndRaw",
    "soc_start",
    "soc_end",
    "avgSpeedKmh",
    "maxSpeedKmh",
    "avg_speed_kmh",
    "tempC",
    "temp_c",
    "elevGainM",
    "elevLossM",
    "elev_gain_m",
    "elev_loss_m",
    "effScore",
    "effExpected",
    "effBlockId",
    "eff_score",
    "eff_expected_kwh_100km",
    "eff_actual_kwh_100km",
    "eff_block_id",
    "cost",
    "winterTires",
    "winter_tires",
    "subSocApplied",
    "sub_soc_used",
    "gpsSource",
    "gps_source",
    "distanceSource",
    "mapMatched",
    "bridgedGaps",
    "route_source",
    "calcVersion",
    "dataVersion",
)
_SAFE_CHARGE_KEYS = (
    "ts",
    "endTs",
    "date",
    "time",
    "duration",
    "duration_min",
    "kwh",
    "netKwh",
    "kwhEstimatedLoss",
    "kwh_grid",
    "socStart",
    "socEnd",
    "soc_start",
    "soc_end",
    "avgKw",
    "peakKw",
    "avg_kw",
    "max_kw",
    "type",
    "isHome",
    "is_home",
    "cost",
    "avgTariff",
    "price_per_kwh",
    "tariffSource",
    "tariff_source",
    "energySource",
    "chargingLossPct",
    "loss_pct",
    "solarPct",
    "solarKwh",
    "gridKwh",
    "fuelCountry",
    "fuelType",
    "fuelPriceSource",
    "calcVersion",
    "dataVersion",
)
_SAFE_PLANNER_LOG_KEYS = (
    "date",
    "time",
    "event",
    "phase",
    "soc",
    "kw",
    "charging",
    "plugged",
    "atHome",
    "reducedAc",
    "targetSoc",
    "tariff",
)


def redact_text(text: str | None, extra_secrets: list[str] | None = None) -> str:
    """Redact VINs, GPS pairs, URLs, emails, IPs, and caller-provided secrets from text."""
    out = str(text or "")
    if not out:
        return ""
    if extra_secrets:
        cleaned = sorted(
            {str(s).strip() for s in extra_secrets if s and len(str(s).strip()) >= 3},
            key=len,
            reverse=True,
        )
        for sec in cleaned:
            out = re.sub(re.escape(sec), "<REDACTED>", out, flags=re.IGNORECASE)
    out = _URL_RE.sub("<URL>", out)
    out = _EMAIL_RE.sub("<EMAIL>", out)
    out = _VIN_RE.sub("<VIN>", out)
    out = _GPS_PAIR_RE.sub("<GPS>", out)
    out = _IPV4_RE.sub("<IP>", out)
    return out


def sanitize_config_for_diagnostics(merged_cfg: dict[str, Any] | None) -> dict[str, Any]:
    """Return config options with secrets, names, URLs, and personal fields removed or masked."""
    if not isinstance(merged_cfg, dict):
        return {}
    out: dict[str, Any] = {}
    for key, val in merged_cfg.items():
        k = str(key)
        if k in _CONFIG_DROP_KEYS:
            continue
        if k == "name":
            out[k] = "Vehicle"
        elif k in _CONFIG_PRESENCE_KEYS:
            if isinstance(val, (list, tuple)):
                out[k] = f"configured ({len(val)})" if val else "none"
            else:
                out[k] = "configured" if str(val or "").strip() else "none"
        elif k in _CONFIG_REDACT_VALUE_KEYS:
            out[k] = "<REDACTED>" if str(val or "").strip() else ""
        elif isinstance(val, (bool, int, float)) or val is None:
            out[k] = val
        elif isinstance(val, str):
            # Sensor entity_ids are useful for debugging, with VIN/URL/secret patterns scrubbed.
            out[k] = redact_text(val)
        elif isinstance(val, list):
            out[k] = [redact_text(v) if isinstance(v, str) else v for v in val[:20] if isinstance(v, (str, int, float, bool))]
    return out


def sanitize_entity_snapshot(
    entity_id: str,
    state: str | None,
    attributes: dict[str, Any] | None,
    *,
    last_updated: str | None = None,
    extra_secrets: list[str] | None = None,
) -> dict[str, Any]:
    """Build an anonymized snapshot of a Home Assistant entity state and safe attributes."""
    eid = str(entity_id or "").strip()
    is_tracker = eid.lower().startswith("device_tracker.")
    raw_state = str(state) if state is not None else None
    if is_tracker and raw_state is not None:
        norm = raw_state.strip().lower()
        safe_state = norm if norm in _SAFE_TRACKER_STATES else "zone_redacted"
    else:
        safe_state = redact_text(raw_state, extra_secrets) if raw_state is not None else None

    safe_attrs: dict[str, Any] = {}
    if isinstance(attributes, dict):
        for attr in _SAFE_ENTITY_ATTRS:
            if attr in attributes and attributes[attr] is not None:
                val = attributes[attr]
                if isinstance(val, str):
                    safe_attrs[attr] = redact_text(val, extra_secrets)
                elif isinstance(val, (bool, int, float)):
                    safe_attrs[attr] = val
                elif isinstance(val, (list, tuple)):
                    safe_attrs[attr] = [
                        redact_text(x, extra_secrets) if isinstance(x, str) else x
                        for x in list(val)[:16]
                        if isinstance(x, (str, int, float, bool))
                    ]
    return {
        "entity_id": redact_text(eid, extra_secrets),
        "state": safe_state,
        "last_updated": str(last_updated or ""),
        "attributes": safe_attrs,
    }


def sanitize_trip_for_diagnostics(trip: dict[str, Any] | None) -> dict[str, Any]:
    """Keep only anonymous numeric/categorical trip metrics without coordinates or addresses."""
    if not isinstance(trip, dict):
        return {}
    out: dict[str, Any] = {k: trip[k] for k in _SAFE_TRIP_KEYS if k in trip}
    track = trip.get("track")
    track_len = len(track) if isinstance(track, list) else 0
    has_start_coords = (trip.get("start_lat") is not None and trip.get("start_lon") is not None) or (
        trip.get("startLat") is not None and trip.get("startLon") is not None
    )
    has_end_coords = (trip.get("end_lat") is not None and trip.get("end_lon") is not None) or (
        trip.get("endLat") is not None and trip.get("endLon") is not None
    )
    out["has_gps_start"] = bool(has_start_coords or track_len > 0)
    out["has_gps_end"] = bool(has_end_coords or track_len > 0)
    out["track_points_count"] = track_len
    return out


def sanitize_charge_for_diagnostics(charge: dict[str, Any] | None) -> dict[str, Any]:
    """Keep only anonymous numeric/categorical charge metrics without location or notes."""
    if not isinstance(charge, dict):
        return {}
    out: dict[str, Any] = {k: charge[k] for k in _SAFE_CHARGE_KEYS if k in charge}
    curve = charge.get("curve") or charge.get("power_curve")
    pauses = charge.get("pauses")
    out["curve_points_count"] = len(curve) if isinstance(curve, list) else 0
    out["pauses_count"] = len(pauses) if isinstance(pauses, list) else 0
    return out


def sanitize_planner_log_entry(
    entry: dict[str, Any] | None,
    *,
    extra_secrets: list[str] | None = None,
) -> dict[str, Any]:
    """Keep structured charge planner log entry with redacted detail text."""
    if not isinstance(entry, dict):
        return {}
    out: dict[str, Any] = {k: entry[k] for k in _SAFE_PLANNER_LOG_KEYS if k in entry}
    out["detail"] = redact_text(str(entry.get("detail") or ""), extra_secrets)
    return out


def build_anonymized_diagnostics_bundle(
    *,
    generated_at: str,
    environment: dict[str, Any],
    config: dict[str, Any],
    capabilities: dict[str, Any],
    sensors: dict[str, Any],
    vehicle_status_entities: list[dict[str, Any]],
    runtime: dict[str, Any],
    storage_counts: dict[str, int],
    recent_trips: list[dict[str, Any]],
    recent_charges: list[dict[str, Any]],
    planner_log: list[dict[str, Any]],
    recent_backend_logs: list[dict[str, Any]],
    extra_secrets: list[str] | None = None,
) -> dict[str, Any]:
    """Assemble the final anonymized EV Cockpit diagnostics payload."""
    clean_backend_logs = [
        {
            "time": str(rec.get("time") or ""),
            "level": str(rec.get("level") or ""),
            "logger": str(rec.get("logger") or ""),
            "message": redact_text(str(rec.get("message") or ""), extra_secrets),
        }
        for rec in recent_backend_logs[-80:]
        if isinstance(rec, dict)
    ]
    def _sort_newest(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        def _ts_key(rec: dict[str, Any]) -> float:
            raw = rec.get("ts")
            try:
                return float(raw or 0.0)
            except (TypeError, ValueError):
                return 0.0

        valid = [r for r in items if isinstance(r, dict)]
        return sorted(valid, key=_ts_key, reverse=True)[:15]

    return {
        "schema": "ev_cockpit_diagnostics_v1",
        "privacy_notice": (
            "Anonymized export: locations, GPS coordinates, addresses, routes, "
            "VINs, vehicle names, emails, URLs, IP addresses, and API keys are removed."
        ),
        "generated_at": generated_at,
        "environment": environment,
        "config": sanitize_config_for_diagnostics(config),
        "capabilities": dict(capabilities or {}),
        "sensors": dict(sensors or {}),
        "vehicle_status_entities": list(vehicle_status_entities or []),
        "runtime": dict(runtime or {}),
        "storage_counts": dict(storage_counts or {}),
        "recent_trips": [sanitize_trip_for_diagnostics(t) for t in _sort_newest(recent_trips)],
        "recent_charges": [sanitize_charge_for_diagnostics(c) for c in _sort_newest(recent_charges)],
        "planner_log": [sanitize_planner_log_entry(e, extra_secrets=extra_secrets) for e in planner_log[-50:]],
        "recent_backend_logs": clean_backend_logs,
    }
