"""Pure trip geometry, road classification, physics factors, scoring, and naming helpers."""
from __future__ import annotations

import math
from typing import Any

from . import safe_float


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in meters between two WGS84 coordinates."""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial compass bearing in degrees [0, 360) from (lat1, lon1) to (lat2, lon2)."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def speed_consumption_factor(speed_kmh: float) -> float:
    """Relative aerodynamic + city stop-and-go consumption curve normalized around 1.0."""
    v = max(10.0, min(180.0, float(speed_kmh)))
    if v < 30.0:
        return 1.04 + (30.0 - v) * 0.004
    if v <= 75.0:
        return 0.92 + abs(v - 60.0) * 0.002
    if v <= 100.0:
        return 0.95 + (v - 75.0) * 0.0048
    return 1.07 + (v - 100.0) * 0.0075


def interp_elevation_at_km(
    elev_profile: list[dict[str, Any]],
    km_pos: float,
    total_km: float,
) -> float | None:
    """Linearly interpolate elevation (meters) at km_pos along a stored elevationProfile."""
    if not elev_profile or len(elev_profile) < 2:
        return None
    ep_max = max(float(elev_profile[-1].get("km") or 0.0), 0.1)
    scale = float(total_km) / ep_max if total_km > 0.1 else 1.0
    target = max(0.0, min(float(total_km), float(km_pos)))
    prev_km = float(elev_profile[0].get("km") or 0.0) * scale
    prev_m = safe_float(elev_profile[0].get("m"))
    if prev_m is None:
        return None
    if target <= prev_km:
        return prev_m
    for p in elev_profile[1:]:
        cur_km = float(p.get("km") or 0.0) * scale
        cur_m = safe_float(p.get("m"))
        if cur_m is None:
            continue
        if target <= cur_km:
            seg = max(1e-6, cur_km - prev_km)
            f = max(0.0, min(1.0, (target - prev_km) / seg))
            return prev_m + f * (cur_m - prev_m)
        prev_km = cur_km
        prev_m = cur_m
    return prev_m


def estimate_road_class_breakdown(trip: dict[str, Any]) -> dict[str, float]:
    """Classify trip distance (km) into urban (<55 km/h), rural (55-97 km/h), and motorway (>=98 km/h)."""
    km = max(0.0, float(trip.get("km") or 0.0))
    if km <= 0.0:
        return {"urban": 0.0, "rural": 0.0, "motorway": 0.0}

    raw_rsegs = trip.get("roadSegments")
    if isinstance(raw_rsegs, list) and len(raw_rsegs) >= 1:
        su = sr = sm = 0.0
        for seg in raw_rsegs:
            if isinstance(seg, (list, tuple)) and len(seg) >= 2:
                c_code = str(seg[0] or "").lower()
                d_v = max(0.0, float(safe_float(seg[1]) or 0.0))
                if c_code in ("u", "urban"):
                    su += d_v
                elif c_code in ("r", "rural"):
                    sr += d_v
                elif c_code in ("m", "motorway"):
                    sm += d_v
        stot = su + sr + sm
        if stot > 0.1:
            sc_s = km / stot
            return {
                "urban": round(su * sc_s, 2),
                "rural": round(sr * sc_s, 2),
                "motorway": round(sm * sc_s, 2),
            }

    track = trip.get("track") if isinstance(trip.get("track"), list) else []
    pts = [
        p for p in track
        if isinstance(p, (list, tuple)) and len(p) >= 2 and safe_float(p[0]) is not None and safe_float(p[1]) is not None
    ]

    if km < 5.0:
        if len(pts) >= 2:
            d_ends_km = haversine_meters(
                float(pts[0][0]), float(pts[0][1]), float(pts[-1][0]), float(pts[-1][1])
            ) / 1000.0
            if d_ends_km <= 3.5:
                return {"urban": round(km, 2), "rural": 0.0, "motorway": 0.0}
        else:
            return {"urban": round(km, 2), "rural": 0.0, "motorway": 0.0}

    prof = trip.get("profile") if isinstance(trip.get("profile"), list) else []
    prof_segs: list[tuple[float, float]] = []
    prev_m = 0.0
    for item in prof:
        if not isinstance(item, dict):
            continue
        m = safe_float(item.get("kmMark"))
        spd = safe_float(item.get("speedKmh"))
        if m is not None and m > prev_m + 0.05 and spd is not None and spd > 0:
            prof_segs.append((m - prev_m, spd))
            prev_m = m

    u_km = 0.0
    r_km = 0.0
    m_km = 0.0

    def _add_seg(seg_km: float, spd_kmh: float) -> None:
        nonlocal u_km, r_km, m_km
        if seg_km <= 0.0:
            return
        if spd_kmh >= 98.0:
            m_km += seg_km
        elif spd_kmh >= 55.0:
            r_km += seg_km
        else:
            u_km += seg_km

    dur_h = max(0.05, float(trip.get("duration") or 0.0) / 60.0)
    avg_spd = safe_float(trip.get("avgSpeedKmh")) or (km / dur_h)

    if prof_segs and (len(pts) <= 3 or len(prof_segs) >= len(pts) - 1):
        p_tot = sum(x[0] for x in prof_segs)
        sc = (km / p_tot) if p_tot > 0.1 else 1.0
        for p_dkm, p_spd in prof_segs:
            _add_seg(p_dkm * sc, p_spd)
    elif len(pts) >= 4:
        seg_dists: list[float] = []
        tot_track_m = 0.0
        for i in range(1, len(pts)):
            dm = haversine_meters(
                float(pts[i - 1][0]), float(pts[i - 1][1]), float(pts[i][0]), float(pts[i][1])
            )
            seg_dists.append(dm)
            tot_track_m += dm

        if tot_track_m > 100.0:
            scale = km / (tot_track_m / 1000.0)
            p_tot = sum(x[0] for x in prof_segs) if prof_segs else 0.0
            p_scale = (km / p_tot) if p_tot > 0.1 else 1.0
            cum_s_km = 0.0
            for dm in seg_dists:
                s_km = (dm / 1000.0) * scale
                if s_km <= 0.0:
                    continue
                spd = avg_spd
                if prof_segs:
                    mid_k = cum_s_km + s_km * 0.5
                    acc_k = 0.0
                    for p_dkm, p_spd in prof_segs:
                        w_dkm = p_dkm * p_scale
                        if acc_k <= mid_k <= acc_k + w_dkm:
                            spd = p_spd
                            break
                        acc_k += w_dkm
                _add_seg(s_km, spd)
                cum_s_km += s_km
        else:
            _add_seg(km, avg_spd)
    else:
        if km >= 8.0 and avg_spd >= 55.0:
            urban_ends = min(4.0, max(1.2, km * 0.08))
            rem = max(0.0, km - urban_ends)
            if avg_spd >= 90.0:
                m_share = min(0.88, max(0.45, (avg_spd - 62.0) / 48.0))
                m_km = rem * m_share
                r_km = rem - m_km
                u_km = urban_ends
            elif km >= 45.0 and avg_spd >= 72.0:
                m_share = min(0.82, max(0.45, 0.45 + (avg_spd - 72.0) * 0.020 + min(0.15, (km - 45.0) / 600.0)))
                m_km = rem * m_share
                r_km = rem - m_km
                u_km = urban_ends
            else:
                u_km = urban_ends
                r_km = rem
        else:
            _add_seg(km, avg_spd)

    tot = u_km + r_km + m_km
    if tot > 0.0 and abs(tot - km) > 0.02:
        f = km / tot
        u_km *= f
        r_km *= f
        m_km *= f

    return {
        "urban": round(u_km, 2),
        "rural": round(r_km, 2),
        "motorway": round(m_km, 2),
    }


def classify_precip_factor(trip: dict[str, Any]) -> tuple[float, str]:
    """Return graduated rolling/water-displacement resistance factor & surface type from rain/snow/wetness."""
    snow_cm = max(0.0, safe_float(trip.get("snowCm")) or 0.0)
    precip_mm = max(0.0, safe_float(trip.get("precipMm")) or 0.0)
    rain_mm = max(0.0, safe_float(trip.get("rainMm")) or precip_mm)
    prev_precip_mm = max(0.0, safe_float(trip.get("prevPrecipMm")) or 0.0)
    wcode = int(safe_float(trip.get("weatherCode")) or 0)
    temp_c = safe_float(trip.get("ambientTempC"))
    is_wet = bool(trip.get("isWet"))

    snow_codes = {71, 73, 75, 77, 85, 86}
    heavy_rain_codes = {63, 65, 67, 81, 82, 95, 96, 99}
    rain_codes = {51, 53, 55, 56, 57, 61, 66, 80}

    if snow_cm >= 0.8 or wcode in (75, 86):
        return (1.12, "heavy_snow")
    if snow_cm >= 0.05 or wcode in snow_codes or (is_wet and temp_c is not None and temp_c <= 0.5 and precip_mm >= 0.3):
        return (1.09, "snow")
    if rain_mm >= 2.5 or precip_mm >= 2.5 or wcode in heavy_rain_codes:
        return (1.06, "heavy_rain")
    if rain_mm >= 0.2 or precip_mm >= 0.2 or wcode in rain_codes:
        return (1.04, "rain")
    if prev_precip_mm >= 0.3 or is_wet:
        return (1.025 if prev_precip_mm >= 0.3 and not is_wet else 1.04, "damp")
    return (1.0, "dry")


def wind_efficiency_factor(
    headwind_kmh: float | None,
    crosswind_kmh: float | None,
    v_rep_kmh: float,
    f_roll_20: float,
    k_aero_20: float,
) -> float:
    """Compute physics-based aerodynamic energy multiplier from headwind/tailwind & crosswind."""
    if headwind_kmh is None and crosswind_kmh is None:
        return 1.0
    hw = float(headwind_kmh or 0.0)
    cw = max(0.0, float(crosswind_kmh or 0.0))
    if abs(hw) < 1.5 and cw < 8.0:
        return 1.0

    v_ms = max(10.0, min(50.0, float(v_rep_kmh) / 3.6))
    hw_ms = max(-22.0, min(28.0, hw / 3.6))
    cw_ms = min(28.0, cw / 3.6)

    v_air = max(0.0, v_ms + hw_ms)
    yaw_pen = min(0.10, 0.0014 * (cw_ms * cw_ms))
    base_f = f_roll_20 + k_aero_20 * (v_ms * v_ms)
    wind_f = f_roll_20 + k_aero_20 * (v_air * v_air) * (1.0 + yaw_pen)
    if base_f <= 1.0:
        return 1.0
    ratio = wind_f / base_f
    return round(max(0.84, min(1.32, ratio)), 3)


def cold_start_overhead_kwh_100(km: float, temp_c: float | None) -> float:
    """Compute cabin/battery cold-start warmup overhead in kWh/100km."""
    if temp_c is None or temp_c >= 12.0 or km <= 0.5:
        return 0.0
    warmup_kwh = min(1.2, max(0.0, (12.0 - float(temp_c)) * 0.045))
    return (warmup_kwh / float(km)) * 100.0


def sigmoid_efficiency_score(ratio: float, k: float = 5.5, anchor_score: float = 75.0) -> int:
    """Map actual/expected consumption ratio into bounded 1..100 efficiency score."""
    r0 = 1.0 + math.log((100.0 - anchor_score) / anchor_score) / (-k)
    val = 100.0 / (1.0 + math.exp(k * (float(ratio) - r0)))
    return max(1, min(100, int(round(val))))


def format_trip_pair_names(
    s_geo: dict[str, str] | None,
    e_geo: dict[str, str] | None,
) -> tuple[str, str]:
    """Return (from_name, to_name): street addresses within same city, else city/district."""
    s_city = str((s_geo or {}).get("city") or "").strip()
    e_city = str((e_geo or {}).get("city") or "").strip()
    s_dist = str((s_geo or {}).get("district") or "").strip()
    e_dist = str((e_geo or {}).get("district") or "").strip()
    s_addr = str((s_geo or {}).get("address") or "").strip()
    e_addr = str((e_geo or {}).get("address") or "").strip()

    def _city_or_district(city: str, dist: str, addr: str) -> str:
        if city and dist:
            cl, dl = city.lower(), dist.lower()
            if cl == dl:
                return city
            if cl in dl:
                return dist
            return f"{city}-{dist}"
        return city or dist or addr

    same_city = bool(s_city and e_city and s_city.lower() == e_city.lower())
    if same_city:
        return (s_addr or s_dist or s_city, e_addr or e_dist or e_city)
    return (_city_or_district(s_city, s_dist, s_addr), _city_or_district(e_city, e_dist, e_addr))
