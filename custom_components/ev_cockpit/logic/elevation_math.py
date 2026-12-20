"""Pure elevation metrics, OSRM step classification, track simplification, and leg distribution."""
from __future__ import annotations

import math
import re
from typing import Any

from . import safe_float
from .trip_math import haversine_meters, interp_elevation_at_km


def classify_osrm_step(step: dict[str, Any]) -> str:
    """Classify an OSRM route/match step into 'm' (motorway), 'r' (rural), or 'u' (urban)."""
    dist_m = float(step.get("distance") or 0.0)
    dur_s = float(step.get("duration") or 0.0)
    spd_kmh = ((dist_m / 1000.0) / (dur_s / 3600.0)) if dur_s > 0.0 else 0.0
    ref = str(step.get("ref") or "").strip()
    intersections = step.get("intersections") if isinstance(step.get("intersections"), list) else []
    has_motorway_class = any(
        isinstance(inter, dict)
        and isinstance(inter.get("classes"), list)
        and "motorway" in inter["classes"]
        for inter in intersections
    )
    is_motorway_ref = bool(re.search(r"(?:^|[\s;,/])A\s*\d+", ref, flags=re.IGNORECASE))
    is_highway_ref = bool(re.search(r"(?:^|[\s;,/])[BLK]\s*\d+", ref, flags=re.IGNORECASE))
    if (
        (has_motorway_class and (spd_kmh >= 72.0 or dist_m >= 450.0))
        or (is_motorway_ref and spd_kmh >= 65.0)
        or (spd_kmh >= 96.0 and dist_m >= 400.0)
    ):
        return "m"
    if spd_kmh >= 55.0 or (is_highway_ref and spd_kmh >= 48.0 and dist_m >= 450.0):
        return "r"
    return "u"


def smooth_compact_road_segs(raw_segs: list[list[Any]]) -> list[list[Any]]:
    """Merge adjacent road-class segments and remove tiny <250 m interior glitches."""
    if not raw_segs:
        return []

    def _merge(arr: list[list[Any]]) -> list[list[Any]]:
        out: list[list[Any]] = []
        for cat, km in arr:
            kf = float(km or 0.0)
            if kf <= 0.005:
                continue
            if out and out[-1][0] == cat:
                out[-1][1] += kf
            else:
                out.append([cat, kf])
        return out

    segs = _merge(raw_segs)
    for _ in range(2):
        if len(segs) < 3:
            break
        nxt: list[list[Any]] = []
        for i, (cat, km) in enumerate(segs):
            if 0 < i < len(segs) - 1 and km < 0.25 and segs[i - 1][0] == segs[i + 1][0]:
                if nxt:
                    nxt[-1][1] += km
                else:
                    nxt.append([segs[i + 1][0], km])
            else:
                nxt.append([cat, km])
        segs = _merge(nxt)
    if len(segs) >= 2 and segs[0][1] < 0.08:
        segs[1][1] += segs[0][1]
        segs.pop(0)
    if len(segs) >= 2 and segs[-1][1] < 0.08:
        segs[-2][1] += segs[-1][1]
        segs.pop()
    return [[c, round(float(k), 3)] for c, k in _merge(segs)]


def _suppress_tunnel_spikes(elev_samples: list[dict[str, float]]) -> list[dict[str, float]]:
    """Linearly interpolate sharp DEM ridge/valley spikes typical of road tunnels and bridges."""
    n = len(elev_samples)
    if n < 5:
        return [dict(p) for p in elev_samples]
    out = [{"km": float(p["km"]), "m": float(p["m"])} for p in elev_samples]
    i = 0
    while i < n - 2:
        matched_j = None
        for j in range(min(n - 1, i + 8), i + 1, -1):
            dk_km = out[j]["km"] - out[i]["km"]
            if not (0.3 <= dk_km <= 4.5):
                continue
            m_i, m_j = out[i]["m"], out[j]["m"]
            max_bulge = 0.0
            bulge_idx = -1
            for k in range(i + 1, j):
                frac = (out[k]["km"] - out[i]["km"]) / dk_km
                lin_m = m_i + frac * (m_j - m_i)
                dev = abs(out[k]["m"] - lin_m)
                if dev > max_bulge:
                    max_bulge = dev
                    bulge_idx = k
            if max_bulge < 35.0 or bulge_idx <= i:
                continue
            d_in = max(50.0, (out[bulge_idx]["km"] - out[i]["km"]) * 1000.0)
            d_out = max(50.0, (out[j]["km"] - out[bulge_idx]["km"]) * 1000.0)
            slope_in = abs(out[bulge_idx]["m"] - m_i) / d_in
            slope_out = abs(m_j - out[bulge_idx]["m"]) / d_out
            if slope_in > 0.11 and slope_out > 0.11:
                matched_j = j
                break
        if matched_j is not None:
            dk_km = max(1e-6, out[matched_j]["km"] - out[i]["km"])
            m_i, m_j = out[i]["m"], out[matched_j]["m"]
            for k in range(i + 1, matched_j):
                frac = (out[k]["km"] - out[i]["km"]) / dk_km
                out[k]["m"] = m_i + frac * (m_j - m_i)
            i = matched_j
        else:
            i += 1
    return out


def compute_elevation_metrics(
    elev_samples: list[dict[str, float]],
    total_km: float,
    actual_cons_kwh_100: float | None,
    vehicle_weight_kg: float = 1950.0,
    avg_speed_kmh: float | None = None,
) -> dict[str, Any] | None:
    """Compute +hm/-hm with tunnel spike suppression and coasting-vs-regen physics."""
    if not elev_samples or len(elev_samples) < 2:
        return None
    cleaned = _suppress_tunnel_spikes(elev_samples)
    alts = [float(p["m"]) for p in cleaned]
    gain_m = 0.0
    loss_m = 0.0
    ref_alt = alts[0]
    hysteresis_m = 4.0 if len(cleaned) > 6 else 2.5
    for alt in alts[1:]:
        diff = alt - ref_alt
        if diff >= hysteresis_m:
            gain_m += diff
            ref_alt = alt
        elif diff <= -hysteresis_m:
            loss_m += -diff
            ref_alt = alt
    tail_diff = alts[-1] - ref_alt
    if tail_diff > 0.0:
        gain_m += tail_diff
    elif tail_diff < 0.0:
        loss_m += -tail_diff

    net_m = alts[-1] - alts[0]
    mass_kg = max(900.0, min(4000.0, float(vehicle_weight_kg or 1950.0)))
    g_acc, eta_drive, eta_regen = 9.81, 0.88, 0.74
    grade_coast = 0.032 if (avg_speed_kmh is not None and float(avg_speed_kmh) >= 95.0) else 0.025

    e_net_kwh = 0.0
    for idx in range(1, len(cleaned)):
        dh = float(cleaned[idx]["m"]) - float(cleaned[idx - 1]["m"])
        ds_m = max(30.0, (float(cleaned[idx]["km"]) - float(cleaned[idx - 1]["km"])) * 1000.0)
        if dh > 0.0:
            e_net_kwh += (mass_kg * g_acc * dh) / (3_600_000.0 * eta_drive)
        elif dh < 0.0:
            dh_abs = -dh
            dh_coast = min(dh_abs, grade_coast * ds_m)
            dh_regen = max(0.0, dh_abs - dh_coast)
            e_net_kwh -= (mass_kg * g_acc * dh_coast) / (3_600_000.0 * eta_drive)
            e_net_kwh -= (mass_kg * g_acc * dh_regen * eta_regen) / 3_600_000.0
    delta_kwh = round(e_net_kwh, 2)

    delta_kwh_100 = round((delta_kwh / total_km) * 100.0, 1) if total_km >= 0.4 else 0.0
    adj_cons: float | None = None
    if actual_cons_kwh_100 is not None and actual_cons_kwh_100 > 0.0 and total_km >= 0.4:
        cand = float(actual_cons_kwh_100) - delta_kwh_100
        adj_cons = round(max(6.0, min(55.0, cand)), 1)

    out: dict[str, Any] = {
        "elevationProfile": [{"km": round(float(p["km"]), 2), "m": round(float(p["m"]), 1)} for p in cleaned],
        "elevGainM": round(gain_m),
        "elevLossM": round(loss_m),
        "elevNetM": round(net_m),
        "elevMinM": round(min(alts)),
        "elevMaxM": round(max(alts)),
        "elevDeltaKwh": delta_kwh,
        "elevDeltaKwh100": delta_kwh_100,
    }
    if adj_cons is not None:
        out["elevAdjustedCons"] = adj_cons
    return out


def distribute_parent_elevation_and_roads_to_legs(
    trip: dict[str, Any],
    *,
    vehicle_weight_kg: float = 1950.0,
) -> bool:
    """Slice a merged trip's elevationProfile and OSRM roadSegments down onto individual legs."""
    legs = trip.get("legs")
    if not isinstance(legs, list) or len(legs) < 2:
        return False
    changed = False
    tot_leg_km = sum(max(0.0, float(lg.get("km") or 0.0)) for lg in legs if isinstance(lg, dict))
    if tot_leg_km <= 0.2:
        return False

    ep = trip.get("elevationProfile")
    if isinstance(ep, list) and len(ep) >= 2:
        cum_km = 0.0
        for lg in legs:
            if not isinstance(lg, dict):
                continue
            lg_km = max(0.0, float(lg.get("km") or 0.0))
            if lg_km < 0.3:
                cum_km += lg_km
                continue
            has_leg_ep = isinstance(lg.get("elevationProfile"), list) and len(lg["elevationProfile"]) >= 2
            if safe_float(lg.get("elevAdjustedCons")) is None or not has_leg_ep:
                n_pts = max(6, min(24, int(round(lg_km * 0.4)) + 6))
                lg_ep: list[dict[str, float]] = []
                for i in range(n_pts):
                    local_km = (i / float(n_pts - 1)) * lg_km
                    alt = interp_elevation_at_km(ep, cum_km + local_km, tot_leg_km)
                    if alt is not None:
                        lg_ep.append({"km": round(local_km, 2), "m": round(alt, 1)})
                if len(lg_ep) >= 2:
                    lg_cons = safe_float(lg.get("consumption"))
                    lg_elev = compute_elevation_metrics(
                        lg_ep, lg_km, lg_cons, vehicle_weight_kg=vehicle_weight_kg
                    )
                    if lg_elev:
                        lg.update(lg_elev)
                        changed = True
            cum_km += lg_km

    rsegs = trip.get("roadSegments")
    if isinstance(rsegs, list) and len(rsegs) >= 1:
        clean_segs: list[tuple[str, float]] = []
        for seg in rsegs:
            if isinstance(seg, (list, tuple)) and len(seg) >= 2:
                c_code = str(seg[0] or "").lower()
                d_v = max(0.0, float(safe_float(seg[1]) or 0.0))
                if c_code in ("u", "r", "m") and d_v > 0.005:
                    clean_segs.append((c_code, d_v))
        seg_tot = sum(d for _, d in clean_segs)
        if seg_tot > 0.1:
            scale = tot_leg_km / seg_tot
            scaled_segs = [(c, d * scale) for c, d in clean_segs]
            s_idx = 0
            s_rem = scaled_segs[0][1] if scaled_segs else 0.0
            for lg in legs:
                if not isinstance(lg, dict):
                    continue
                lg_km = max(0.0, float(lg.get("km") or 0.0))
                if lg_km <= 0.05:
                    continue
                lg_segs: list[list[Any]] = []
                need = lg_km
                while need > 1e-4 and s_idx < len(scaled_segs):
                    cat = scaled_segs[s_idx][0]
                    take = min(need, s_rem)
                    if take > 0.005:
                        if lg_segs and lg_segs[-1][0] == cat:
                            lg_segs[-1][1] = round(float(lg_segs[-1][1]) + take, 3)
                        else:
                            lg_segs.append([cat, round(take, 3)])
                    need -= take
                    s_rem -= take
                    if s_rem <= 1e-4:
                        s_idx += 1
                        s_rem = scaled_segs[s_idx][1] if s_idx < len(scaled_segs) else 0.0
                if lg_segs and not (isinstance(lg.get("roadSegments"), list) and len(lg["roadSegments"]) >= 1):
                    lg["roadSegments"] = lg_segs
                    su = sum(float(k) for c, k in lg_segs if c == "u")
                    sr = sum(float(k) for c, k in lg_segs if c == "r")
                    sm = sum(float(k) for c, k in lg_segs if c == "m")
                    lg["roadClassBreakdown"] = {
                        "urban": round(su, 2),
                        "rural": round(sr, 2),
                        "motorway": round(sm, 2),
                    }
                    changed = True
    return changed


def simplify_track_dp(
    points: list[list[float]],
    max_points: int = 280,
    max_segment_m: float = 950.0,
) -> list[list[float]]:
    """Douglas-Peucker polyline simplification preserving turns and max segment spacing."""
    if not points or len(points) <= max_points:
        return list(points)

    def _perp_dist_deg(pt: list[float], a: list[float], b: list[float]) -> float:
        dx = b[0] - a[0]
        dy = b[1] - a[1]
        if abs(dx) < 1e-12 and abs(dy) < 1e-12:
            return math.hypot(pt[0] - a[0], pt[1] - a[1])
        t = max(0.0, min(1.0, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / (dx * dx + dy * dy)))
        proj_x = a[0] + t * dx
        proj_y = a[1] + t * dy
        return math.hypot(pt[0] - proj_x, pt[1] - proj_y)

    def _dp(pts: list[list[float]], eps: float, seg_cap_m: float) -> list[list[float]]:
        if len(pts) <= 2:
            return list(pts)
        stack: list[tuple[int, int]] = [(0, len(pts) - 1)]
        keep = [False] * len(pts)
        keep[0] = True
        keep[-1] = True
        while stack:
            s_i, e_i = stack.pop()
            if e_i <= s_i + 1:
                continue
            max_d = -1.0
            max_idx = -1
            a = pts[s_i]
            b = pts[e_i]
            for i in range(s_i + 1, e_i):
                d = _perp_dist_deg(pts[i], a, b)
                if d > max_d:
                    max_d = d
                    max_idx = i
            if max_d > eps and max_idx > s_i:
                keep[max_idx] = True
                stack.append((s_i, max_idx))
                stack.append((max_idx, e_i))
            elif seg_cap_m > 0.0:
                chord_m = haversine_meters(a[0], a[1], b[0], b[1])
                if chord_m > seg_cap_m:
                    mid_idx = (s_i + e_i) // 2
                    if s_i < mid_idx < e_i:
                        keep[mid_idx] = True
                        stack.append((s_i, mid_idx))
                        stack.append((mid_idx, e_i))
        return [pts[i] for i, k in enumerate(keep) if k]

    eps = 0.0001
    seg_cap = max_segment_m
    simplified = _dp(points, eps, seg_cap)
    for step_i in range(8):
        if len(simplified) <= max_points:
            return simplified
        eps *= 1.65
        if step_i >= 4:
            seg_cap = 0.0
        simplified = _dp(points, eps, seg_cap)

    if len(simplified) > max_points:
        step = (len(simplified) - 1) / float(max_points - 1)
        return [simplified[round(i * step)] for i in range(max_points)]
    return simplified
