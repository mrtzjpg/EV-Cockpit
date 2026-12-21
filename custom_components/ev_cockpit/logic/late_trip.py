"""Pure trip timing, duplicate detection, and Recorder phone-trace validation for delayed cloud updates."""
from __future__ import annotations

from typing import Any

from .trip_math import haversine_meters


def _valid_odo_bounds(trip: dict[str, Any]) -> tuple[float, float] | None:
    try:
        s_raw = trip.get("startKm")
        e_raw = trip.get("endKm")
        if s_raw is None or e_raw is None:
            return None
        s_km = float(s_raw)
        e_km = float(e_raw)
    except (TypeError, ValueError):
        return None
    if e_km <= s_km + 0.05:
        return None
    return (s_km, e_km)


def trips_are_duplicate_or_overlapping(cand: dict[str, Any], existing: dict[str, Any]) -> bool:
    """Determine whether a candidate trip duplicates an existing trip.

    Uses odometer intervals when both trips carry valid ``startKm`` / ``endKm`` bounds so two
    consecutive short drives only seconds apart are never falsely collapsed into one.
    """
    cand_bounds = _valid_odo_bounds(cand)
    ex_bounds = _valid_odo_bounds(existing)
    if cand_bounds is not None and ex_bounds is not None:
        c_start, c_end = cand_bounds
        e_start, e_end = ex_bounds
        if c_end <= e_start + 0.35 or e_end <= c_start + 0.35:
            return False
        overlap_km = min(c_end, e_end) - max(c_start, e_start)
        min_span_km = max(0.1, min(c_end - c_start, e_end - e_start))
        return overlap_km >= max(0.5, min_span_km * 0.4)

    c_start_ms = int(cand.get("ts") or 0)
    c_end_ms = c_start_ms + max(2, int(cand.get("duration") or 0)) * 60000
    e_start_ms = int(existing.get("ts") or 0)
    e_end_ms = e_start_ms + max(2, int(existing.get("duration") or 0)) * 60000
    c_km = float(cand.get("km") or 0.0)
    e_km = float(existing.get("km") or 0.0)

    start_close = abs(c_start_ms - e_start_ms) <= 10 * 60000
    km_close = abs(c_km - e_km) <= max(1.5, e_km * 0.25)
    if start_close and km_close:
        return True
    return c_start_ms <= e_end_ms + 2 * 60000 and c_end_ms >= e_start_ms - 2 * 60000


def estimate_late_trip_duration_sec(
    dist_km: float,
    max_gap_sec: float | None = None,
    osrm_duration_sec: float | None = None,
) -> float:
    """Estimate realistic drive time (seconds) for a delayed single-jump odometer report."""
    dist = max(0.0, float(dist_km or 0.0))
    if osrm_duration_sec is not None and 60.0 <= float(osrm_duration_sec) <= max(7200.0, dist * 360.0):
        est = float(osrm_duration_sec)
    else:
        est = max(120.0, dist * 1.15 * 60.0)
    if max_gap_sec is not None and float(max_gap_sec) >= 120.0:
        est = min(est, float(max_gap_sec))
    return round(max(120.0, est), 1)


def _trim_stationary_dwell(pts: list[dict[str, float]]) -> list[dict[str, float]]:
    """Trim idle dwell anchors before departure and after arrival, keeping one endpoint anchor each."""
    if len(pts) < 3:
        return pts
    start_idx = 0
    origin = pts[0]
    for i in range(1, len(pts)):
        if haversine_meters(origin["lat"], origin["lon"], pts[i]["lat"], pts[i]["lon"]) > 60.0:
            start_idx = max(0, i - 1)
            break

    end_idx = len(pts) - 1
    dest = pts[-1]
    for i in range(len(pts) - 2, start_idx, -1):
        if haversine_meters(dest["lat"], dest["lon"], pts[i]["lat"], pts[i]["lon"]) > 35.0:
            end_idx = min(len(pts) - 1, i + 1)
            break
    return pts[start_idx : end_idx + 1]


def validate_recorder_phone_trace(
    phone_samples: list[dict[str, Any]],
    vehicle_start_pt: list[float] | None,
    vehicle_end_pt: list[float] | None,
    odo_delta_km: float,
    arrival_ts: float,
    lookback_sec: float = 1500.0,
) -> dict[str, Any] | None:
    """Validate and reconstruct a smartphone GPS trace from HA Recorder history for a delayed trip.

    Returns ``{"start_ts", "end_ts", "track", "distance_km"}`` or ``None`` if trace does not match.
    """
    win_start = float(arrival_ts) - float(lookback_sec)
    win_end = float(arrival_ts) + 120.0

    clean: list[dict[str, float]] = []
    for raw in phone_samples:
        try:
            lat = float(raw["lat"])
            lon = float(raw["lon"])
            ts = float(raw["ts"])
        except (KeyError, TypeError, ValueError):
            continue
        acc = raw.get("acc")
        if acc is not None:
            try:
                if float(acc) > 100.0:
                    continue
            except (TypeError, ValueError):
                pass
        if win_start <= ts <= win_end:
            clean.append({"lat": round(lat, 5), "lon": round(lon, 5), "ts": ts})

    clean.sort(key=lambda x: x["ts"])
    dedup: list[dict[str, float]] = []
    for p in clean:
        if (
            not dedup
            or haversine_meters(dedup[-1]["lat"], dedup[-1]["lon"], p["lat"], p["lon"]) >= 12.0
            or (p["ts"] - dedup[-1]["ts"]) >= 30.0
        ):
            dedup.append(p)

    trimmed = _trim_stationary_dwell(dedup)
    if len(trimmed) < 4:
        return None

    t_start = float(trimmed[0]["ts"])
    t_end = float(trimmed[-1]["ts"])
    if (t_end - t_start) < 60.0:
        return None

    dist_km = 0.0
    for i in range(1, len(trimmed)):
        dist_km += haversine_meters(
            trimmed[i - 1]["lat"],
            trimmed[i - 1]["lon"],
            trimmed[i]["lat"],
            trimmed[i]["lon"],
        ) / 1000.0

    if dist_km < 0.35:
        return None

    odo = max(0.0, float(odo_delta_km or 0.0))
    if odo <= 1.0:
        if dist_km > 2.2:
            return None
    elif abs(dist_km - odo) > max(1.35, odo * 0.22):
        return None

    if vehicle_end_pt and len(vehicle_end_pt) >= 2:
        end_gap_m = haversine_meters(
            float(vehicle_end_pt[0]),
            float(vehicle_end_pt[1]),
            trimmed[-1]["lat"],
            trimmed[-1]["lon"],
        )
        if end_gap_m > 1200.0:
            return None

    if vehicle_start_pt and len(vehicle_start_pt) >= 2:
        start_gap_m = haversine_meters(
            float(vehicle_start_pt[0]),
            float(vehicle_start_pt[1]),
            trimmed[0]["lat"],
            trimmed[0]["lon"],
        )
        if start_gap_m > 1200.0:
            return None

    return {
        "start_ts": round(t_start, 3),
        "end_ts": round(t_end, 3),
        "track": [[p["lat"], p["lon"]] for p in trimmed],
        "distance_km": round(dist_km, 3),
    }


def is_car_gps_fresh_for_trip(
    gps_updated_ts: float | None,
    trip_start_ts: float,
    car_start_pt: list[float] | None,
    car_end_pt: list[float] | None,
    odo_delta_km: float,
) -> bool:
    """Return False when vehicle GPS is stale or frozen at the departure spot after driving."""
    if gps_updated_ts is not None and gps_updated_ts < float(trip_start_ts) - 15.0:
        return False
    if float(odo_delta_km or 0.0) >= 1.0 and car_start_pt and car_end_pt:
        if len(car_start_pt) >= 2 and len(car_end_pt) >= 2:
            if haversine_meters(
                float(car_start_pt[0]),
                float(car_start_pt[1]),
                float(car_end_pt[0]),
                float(car_end_pt[1]),
            ) <= 120.0:
                return False
    return True


def should_anchor_phone_endpoint(
    phone_gps_km: float,
    raw_odo_delta: float,
    gap_m: float,
    *,
    car_pt_is_fresh: bool,
) -> bool:
    """Anchor a missing phone start/end to car GPS only when car GPS is fresh and improves odo fit."""
    if not car_pt_is_fresh:
        return False
    odo = float(raw_odo_delta or 0.0)
    if odo <= 1.0 or not (200.0 <= float(gap_m) <= 15000.0):
        return False
    p_km = float(phone_gps_km or 0.0)
    if p_km >= odo * 0.88:
        return False
    gap_km = float(gap_m) / 1000.0
    return abs((p_km + gap_km) - odo) < abs(p_km - odo) - 0.15


def validate_phone_track_against_car(
    repaired_phone_km: float,
    raw_odo_delta: float,
    phone_end_pt: list[float] | None,
    car_end_pt: list[float] | None,
    *,
    car_end_is_fresh: bool,
) -> bool:
    """Validate phone track distance against odometer and optionally against fresh vehicle end GPS."""
    odo = float(raw_odo_delta or 0.0)
    p_km = float(repaired_phone_km or 0.0)
    if odo <= 1.0:
        return p_km <= 2.2
    if abs(p_km - odo) > max(1.35, odo * 0.18):
        return False
    if car_end_is_fresh and car_end_pt and phone_end_pt and len(car_end_pt) >= 2 and len(phone_end_pt) >= 2:
        if haversine_meters(
            float(car_end_pt[0]),
            float(car_end_pt[1]),
            float(phone_end_pt[0]),
            float(phone_end_pt[1]),
        ) > 1200.0:
            return False
    return True


def trip_needs_phone_track_recovery(trip: dict[str, Any]) -> bool:
    """Return True if a stored trip lacks a plausible route track and can be repaired from phone history."""
    if not isinstance(trip, dict):
        return False
    if str(trip.get("source") or "") in ("google_timeline", "manual_reconstructed"):
        return False
    if str(trip.get("gpsSource") or "") == "phone_hybrid":
        return False
    km = float(trip.get("km") or 0.0)
    if km < 0.8:
        return False
    track = trip.get("track")
    if not isinstance(track, list) or len(track) < 2:
        return True
    track_km = 0.0
    for i in range(1, len(track)):
        p0, p1 = track[i - 1], track[i]
        if isinstance(p0, list) and isinstance(p1, list) and len(p0) >= 2 and len(p1) >= 2:
            track_km += haversine_meters(float(p0[0]), float(p0[1]), float(p1[0]), float(p1[1])) / 1000.0
    return track_km < km * 0.45


def recover_phone_trace_for_trip_window(
    phone_samples: list[dict[str, Any]],
    trip_start_ts: float,
    trip_end_ts: float,
    odo_delta_km: float,
) -> dict[str, Any] | None:
    """Reconstruct a smartphone GPS trace for a stored trip window without trusting stale car GPS."""
    win_start = float(trip_start_ts) - 180.0
    win_end = float(trip_end_ts) + 240.0
    clean: list[dict[str, Any]] = []
    for raw in phone_samples:
        try:
            lat = float(raw["lat"])
            lon = float(raw["lon"])
            ts = float(raw["ts"])
        except (KeyError, TypeError, ValueError):
            continue
        acc = raw.get("acc")
        if acc is not None:
            try:
                if float(acc) > 100.0:
                    continue
            except (TypeError, ValueError):
                pass
        if win_start <= ts <= win_end:
            clean.append({"lat": round(lat, 5), "lon": round(lon, 5), "ts": ts, "acc": acc})

    clean.sort(key=lambda x: x["ts"])
    dedup: list[dict[str, Any]] = []
    for p in clean:
        if (
            not dedup
            or haversine_meters(dedup[-1]["lat"], dedup[-1]["lon"], p["lat"], p["lon"]) >= 12.0
            or (p["ts"] - dedup[-1]["ts"]) >= 30.0
        ):
            dedup.append(p)

    trimmed = _trim_stationary_dwell(dedup)
    if len(trimmed) < 4:
        return None
    t_start = float(trimmed[0]["ts"])
    t_end = float(trimmed[-1]["ts"])
    if (t_end - t_start) < 60.0:
        return None

    dist_km = 0.0
    for i in range(1, len(trimmed)):
        dist_km += haversine_meters(
            trimmed[i - 1]["lat"],
            trimmed[i - 1]["lon"],
            trimmed[i]["lat"],
            trimmed[i]["lon"],
        ) / 1000.0
    if dist_km < 0.35:
        return None

    odo = max(0.0, float(odo_delta_km or 0.0))
    if odo <= 1.0:
        if dist_km > 2.2:
            return None
    elif abs(dist_km - odo) > max(1.5, odo * 0.24):
        return None

    return {
        "start_ts": round(t_start, 3),
        "end_ts": round(t_end, 3),
        "distance_km": round(dist_km, 3),
        "track": [[p["lat"], p["lon"]] for p in trimmed],
        "samples": [
            {"lat": p["lat"], "lon": p["lon"], "ts": int(round(p["ts"])), "acc": p.get("acc")}
            for p in trimmed
        ],
    }
