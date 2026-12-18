"""Pure EV range-map geometry, Chaikin smoothing, HERE flexpolyline decode, and radius stats."""
from __future__ import annotations

import math

from .trip_math import haversine_meters


def dest_point(lat: float, lon: float, bearing_deg: float, dist_km: float) -> tuple[float, float]:
    """Compute spherical destination point given origin, bearing (deg), and distance (km)."""
    r_km = 6371.0
    ang = max(0.0, float(dist_km)) / r_km
    brng = math.radians(float(bearing_deg))
    p1 = math.radians(float(lat))
    l1 = math.radians(float(lon))
    sin_p1, cos_p1 = math.sin(p1), math.cos(p1)
    sin_ang, cos_ang = math.sin(ang), math.cos(ang)
    p2 = math.asin(max(-1.0, min(1.0, sin_p1 * cos_ang + cos_p1 * sin_ang * math.cos(brng))))
    l2 = l1 + math.atan2(math.sin(brng) * sin_ang * cos_p1, cos_ang - sin_p1 * math.sin(p2))
    return (round(math.degrees(p2), 5), round(((math.degrees(l2) + 540.0) % 360.0) - 180.0, 5))


def smooth_closed_polygon(pts: list[list[float]], iterations: int = 1) -> list[list[float]]:
    """Smooth a closed polygon using Chaikin's corner-cutting algorithm."""
    if not pts or len(pts) < 4:
        return pts
    ring = list(pts)
    if ring[0] == ring[-1]:
        ring = ring[:-1]
    for _ in range(max(1, iterations)):
        n = len(ring)
        nxt: list[list[float]] = []
        for i in range(n):
            p0 = ring[i]
            p1 = ring[(i + 1) % n]
            nxt.append([round(0.75 * p0[0] + 0.25 * p1[0], 5), round(0.75 * p0[1] + 0.25 * p1[1], 5)])
            nxt.append([round(0.25 * p0[0] + 0.75 * p1[0], 5), round(0.25 * p0[1] + 0.75 * p1[1], 5)])
        ring = nxt
    if ring:
        ring.append(ring[0])
    return ring


def decode_here_flexpolyline(encoded: str) -> list[list[float]]:
    """Decode a HERE Flexible Polyline string into [[lat, lon], ...] coordinates."""
    if not encoded or not isinstance(encoded, str):
        return []
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    dec_map = {ch: idx for idx, ch in enumerate(alphabet)}

    vals: list[int] = []
    shift = 0
    res = 0
    for ch in encoded:
        v = dec_map.get(ch)
        if v is None:
            return []
        res |= (v & 0x1F) << shift
        if (v & 0x20) == 0:
            vals.append(res)
            res = 0
            shift = 0
        else:
            shift += 5

    if len(vals) < 2 or vals[0] != 1:
        return []
    header = vals[1]
    precision = header & 0x0F
    third_dim = (header >> 4) & 0x07
    factor = float(10**precision)

    def _to_signed(u: int) -> int:
        return -(u + 1) // 2 if (u & 1) else (u // 2)

    coords: list[list[float]] = []
    lat_i = 0
    lon_i = 0
    idx = 2
    step = 3 if third_dim != 0 else 2
    n = len(vals)
    while idx + 1 < n:
        lat_i += _to_signed(vals[idx])
        lon_i += _to_signed(vals[idx + 1])
        coords.append([round(lat_i / factor, 5), round(lon_i / factor, 5)])
        idx += step
    return coords


def compute_polygon_radius_stats(
    lat: float,
    lon: float,
    poly: list[list[float]],
    detour_factor: float = 1.24,
) -> dict[str, float]:
    """Compute min/avg/max straight-line and estimated road radius stats for an isoline polygon."""
    if not poly:
        return {
            "min_km": 0.0,
            "avg_km": 0.0,
            "max_km": 0.0,
            "road_min_km": 0.0,
            "road_avg_km": 0.0,
            "road_max_km": 0.0,
        }
    dists = [haversine_meters(lat, lon, p[0], p[1]) / 1000.0 for p in poly if len(p) >= 2]
    if not dists:
        return {
            "min_km": 0.0,
            "avg_km": 0.0,
            "max_km": 0.0,
            "road_min_km": 0.0,
            "road_avg_km": 0.0,
            "road_max_km": 0.0,
        }
    min_d = min(dists)
    avg_d = sum(dists) / len(dists)
    max_d = max(dists)
    f = max(1.05, min(1.5, float(detour_factor or 1.24)))
    return {
        "min_km": round(min_d, 1),
        "avg_km": round(avg_d, 1),
        "max_km": round(max_d, 1),
        "road_min_km": round(min_d * f, 1),
        "road_avg_km": round(avg_d * f, 1),
        "road_max_km": round(max_d * f, 1),
    }
