"""Pure weather evaluation, trip wind components, Open-Meteo parsing, and aggregation math."""
from __future__ import annotations

import math
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from . import safe_float
from .trip_math import bearing_deg, classify_precip_factor, haversine_meters

DEFAULT_PRECIP_CONDITIONS = frozenset(
    {
        "rainy",
        "pouring",
        "snowy",
        "snowy-rainy",
        "hail",
        "lightning-rainy",
        "sleet",
        "wet",
    }
)


def _default_parse_iso_dt(val: Any) -> datetime | None:
    if not val:
        return None
    if isinstance(val, datetime):
        return val
    s = str(val).strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def evaluate_weather_for_departure(
    forecast: list[dict[str, Any]],
    tomorrow_departure: datetime,
    lead_minutes: int,
    frost_threshold: float,
    *,
    precip_conditions: frozenset[str] | set[str] | None = None,
    parse_iso_dt: Callable[[Any], datetime | None] | None = None,
) -> tuple[float | None, bool]:
    """Inspect hourly forecast slots around tomorrow's departure window."""
    win_start = tomorrow_departure - timedelta(minutes=lead_minutes + 60)
    win_end = tomorrow_departure + timedelta(minutes=30)
    parser = parse_iso_dt or _default_parse_iso_dt
    conds = precip_conditions if precip_conditions is not None else DEFAULT_PRECIP_CONDITIONS

    matched: list[dict[str, Any]] = []
    for item in forecast or []:
        dt = parser(item.get("datetime"))
        if dt is None:
            continue
        if win_start <= dt <= win_end:
            matched.append(item)

    if not matched and forecast:
        best_item = None
        best_diff = timedelta(hours=4)
        for item in forecast:
            dt = parser(item.get("datetime"))
            if dt is None:
                continue
            diff = abs(dt - tomorrow_departure)
            if diff < best_diff:
                best_diff = diff
                best_item = item
        if best_item:
            matched.append(best_item)

    if not matched:
        return None, False

    temps = [t for t in (safe_float(x.get("temperature")) for x in matched) if t is not None]
    min_temp = round(min(temps), 1) if temps else None

    has_precip = False
    for item in matched:
        precip = safe_float(item.get("precipitation")) or 0.0
        cond = str(item.get("condition") or "").strip().lower()
        if precip > 0.0 or cond in conds:
            has_precip = True
            break

    need_defrost = bool((min_temp is not None and min_temp <= frost_threshold) or has_precip)
    return min_temp, need_defrost


def compute_trip_wind_components(
    track: list[list[float]] | None,
    wind_speed_kmh: float | None,
    wind_dir_deg: float | None,
    road_breakdown: dict[str, Any] | None = None,
) -> tuple[float | None, float | None]:
    """Compute distance-weighted vehicle-height headwind (+head/-tail) and crosswind (km/h)."""
    if wind_speed_kmh is None or wind_dir_deg is None or wind_speed_kmh < 0.5:
        return (
            0.0 if wind_speed_kmh is not None else None,
            0.0 if wind_speed_kmh is not None else None,
        )
    if not isinstance(track, list) or len(track) < 2:
        return (None, None)

    mw_share = 0.0
    if isinstance(road_breakdown, dict):
        u = max(0.0, float(road_breakdown.get("urban") or 0.0))
        r = max(0.0, float(road_breakdown.get("rural") or 0.0))
        m = max(0.0, float(road_breakdown.get("motorway") or 0.0))
        tot = u + r + m
        if tot > 0.1:
            mw_share = m / tot
    height_scale = 0.65 + 0.08 * mw_share
    eff_wind = float(wind_speed_kmh) * height_scale

    head_sum = 0.0
    cross_sum = 0.0
    dist_sum = 0.0
    for i in range(1, len(track)):
        a, b = track[i - 1], track[i]
        if not (isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) >= 2 and len(b) >= 2):
            continue
        la1, lo1 = safe_float(a[0]), safe_float(a[1])
        la2, lo2 = safe_float(b[0]), safe_float(b[1])
        if la1 is None or lo1 is None or la2 is None or lo2 is None:
            continue
        dm = haversine_meters(la1, lo1, la2, lo2)
        if dm < 20.0:
            continue
        brg = bearing_deg(la1, lo1, la2, lo2)
        diff_rad = math.radians(float(wind_dir_deg) - brg)
        head_sum += (eff_wind * math.cos(diff_rad)) * dm
        cross_sum += (eff_wind * abs(math.sin(diff_rad))) * dm
        dist_sum += dm

    if dist_sum < 50.0:
        return (None, None)
    return (round(head_sum / dist_sum, 1), round(cross_sum / dist_sum, 1))


def parse_open_meteo_hourly_payload(data: Any) -> dict[str, dict[str, Any]]:
    """Parse an Open-Meteo hourly JSON response into a dict keyed by 'YYYY-MM-DDTHH:MM'."""
    hr = data.get("hourly") if isinstance(data, dict) else None
    if not isinstance(hr, dict):
        return {}
    times = hr.get("time") or []
    temps = hr.get("temperature_2m") or []
    precs = hr.get("precipitation") or []
    rains = hr.get("rain") or []
    snows = hr.get("snowfall") or []
    codes = hr.get("weather_code") or []
    wspds = hr.get("wind_speed_10m") or []
    wdirs = hr.get("wind_direction_10m") or []
    wgsts = hr.get("wind_gusts_10m") or []

    out: dict[str, dict[str, Any]] = {}
    for idx, t_str in enumerate(times):
        if not isinstance(t_str, str) or len(t_str) < 13:
            continue
        t_val = safe_float(temps[idx]) if idx < len(temps) else None
        if t_val is None:
            continue
        wspd = safe_float(wspds[idx]) if idx < len(wspds) else None
        wdir = safe_float(wdirs[idx]) if idx < len(wdirs) else None
        wgst = safe_float(wgsts[idx]) if idx < len(wgsts) else None
        out[t_str[:16]] = {
            "temp_c": round(t_val, 1),
            "precip_mm": round(max(0.0, safe_float(precs[idx]) or 0.0), 2) if idx < len(precs) else 0.0,
            "rain_mm": round(max(0.0, safe_float(rains[idx]) or 0.0), 2) if idx < len(rains) else 0.0,
            "snow_cm": round(max(0.0, safe_float(snows[idx]) or 0.0), 2) if idx < len(snows) else 0.0,
            "weather_code": int(safe_float(codes[idx]) or 0) if idx < len(codes) else 0,
            "wind_speed_kmh": round(wspd, 1) if wspd is not None else None,
            "wind_dir_deg": round(wdir, 0) if wdir is not None else None,
            "wind_gusts_kmh": round(wgst, 1) if wgst is not None else None,
        }
    return out


def apply_weather_sample_to_trip(
    trip: dict[str, Any],
    sample: dict[str, Any],
    prev_sample: dict[str, Any] | None = None,
    source: str = "open_meteo_history",
) -> bool:
    """Apply an hourly or live weather sample to a trip dict."""
    if not isinstance(sample, dict) or safe_float(sample.get("temp_c")) is None:
        return False
    if str(trip.get("weatherSource") or "") != "vehicle_sensor" or safe_float(trip.get("ambientTempC")) is None:
        trip["ambientTempC"] = round(float(sample["temp_c"]), 1)
        trip["weatherSource"] = source
    precip_mm = round(max(0.0, float(sample.get("precip_mm") or 0.0)), 2)
    rain_mm = round(max(0.0, float(sample.get("rain_mm") or 0.0)), 2)
    snow_cm = round(max(0.0, float(sample.get("snow_cm") or 0.0)), 2)
    prev_p = round(max(0.0, float(prev_sample.get("precip_mm") or 0.0)), 2) if isinstance(prev_sample, dict) else 0.0
    wcode = int(sample.get("weather_code") or 0)

    trip["precipMm"] = precip_mm
    trip["rainMm"] = rain_mm
    trip["snowCm"] = snow_cm
    if prev_p > 0.0:
        trip["prevPrecipMm"] = prev_p
    trip["weatherCode"] = wcode
    trip["isWet"] = bool(precip_mm > 0.1 or rain_mm > 0.1 or snow_cm > 0.02 or prev_p >= 0.4 or wcode >= 51)
    _, p_type = classify_precip_factor(trip)
    trip["precipType"] = p_type

    wspd = safe_float(sample.get("wind_speed_kmh"))
    wdir = safe_float(sample.get("wind_dir_deg"))
    wgst = safe_float(sample.get("wind_gusts_kmh"))
    if wspd is not None:
        trip["windSpeedKmh"] = round(wspd, 1)
    if wdir is not None:
        trip["windDirDeg"] = round(wdir, 0)
    if wgst is not None:
        trip["windGustsKmh"] = round(wgst, 1)

    hw, cw = compute_trip_wind_components(
        trip.get("track"),
        wspd,
        wdir,
        trip.get("roadClassBreakdown"),
    )
    if hw is not None:
        trip["headwindKmh"] = hw
    if cw is not None:
        trip["crosswindKmh"] = cw
    trip["weatherBackfilled"] = True
    return True


def aggregate_leg_weather_onto_parent(parent: dict[str, Any], legs: list[dict[str, Any]]) -> None:
    """Summarize weather metrics from trip legs onto the merged parent trip."""
    valid_legs = [lg for lg in legs if isinstance(lg, dict)]
    temps = [v for lg in valid_legs if (v := safe_float(lg.get("ambientTempC"))) is not None]
    if temps:
        parent["ambientTempC"] = round(sum(temps) / len(temps), 1)
    parent["isWet"] = any(bool(lg.get("isWet")) for lg in valid_legs)
    hws = [
        (float(v), max(0.5, float(lg.get("km") or 1.0)))
        for lg in valid_legs
        if (v := safe_float(lg.get("headwindKmh"))) is not None
    ]
    if hws:
        tot_w = sum(w for _, w in hws)
        parent["headwindKmh"] = round(sum(v * w for v, w in hws) / tot_w, 1)
    wspds = [v for lg in valid_legs if (v := safe_float(lg.get("windSpeedKmh"))) is not None]
    if wspds:
        parent["windSpeedKmh"] = round(sum(wspds) / len(wspds), 1)
    p_rank = {"dry": 0, "damp": 1, "rain": 2, "heavy_rain": 3, "snow": 4, "heavy_snow": 5}
    best_pt = "dry"
    for lg in valid_legs:
        pt = str(lg.get("precipType") or ("rain" if lg.get("isWet") else "dry"))
        if p_rank.get(pt, 0) > p_rank.get(best_pt, 0):
            best_pt = pt
    parent["precipType"] = best_pt
    parent["precipMm"] = round(max((float(lg.get("precipMm") or 0.0) for lg in valid_legs), default=0.0), 2)
    parent["snowCm"] = round(max((float(lg.get("snowCm") or 0.0) for lg in valid_legs), default=0.0), 2)
