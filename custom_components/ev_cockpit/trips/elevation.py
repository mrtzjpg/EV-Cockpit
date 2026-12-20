"""Open-Meteo elevation profile fetching, DP simplification, and leg distribution mixin."""
from __future__ import annotations

import logging
from typing import Any


from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import (
    DEFAULT_VEHICLE_WEIGHT_KG,
    OPEN_METEO_ELEVATION_URL,
    VERSION,
)
from ..logic.elevation_math import (
    compute_elevation_metrics,
    distribute_parent_elevation_and_roads_to_legs,
    simplify_track_dp,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class ElevationMixin:
    """Open-Meteo elevation profile fetching, DP simplification, and leg distribution mixin."""

    # ------------------------------------------------------------------
    # Elevation Profile (Open-Meteo Elevation API) & Elevation-Adjusted Consumption
    # ------------------------------------------------------------------
    @staticmethod
    def _compute_elevation_metrics(
        elev_samples: list[dict[str, float]],
        total_km: float,
        actual_cons_kwh_100: float | None,
        vehicle_weight_kg: float = DEFAULT_VEHICLE_WEIGHT_KG,
        avg_speed_kmh: float | None = None,
    ) -> dict[str, Any] | None:
        """Compute +hm / -hm with tunnel suppression and coasting-vs-regen physics."""
        return compute_elevation_metrics(
            elev_samples,
            total_km,
            actual_cons_kwh_100,
            vehicle_weight_kg=vehicle_weight_kg,
            avg_speed_kmh=avg_speed_kmh,
        )

    async def _async_fetch_elevation_profile(
        self,
        track: list[list[float]],
        total_km: float,
        actual_cons_kwh_100: float | None = None,
        avg_speed_kmh: float | None = None,
    ) -> dict[str, Any] | None:
        """Query free Open-Meteo Elevation API along a GPS track (<= 36 evenly spaced points)."""
        if not isinstance(track, list) or len(track) < 2:
            return None

        # Compute cumulative haversine distances along the track
        cum_m: list[float] = [0.0]
        for i in range(1, len(track)):
            d = self._haversine_meters(float(track[i - 1][0]), float(track[i - 1][1]), float(track[i][0]), float(track[i][1]))
            cum_m.append(cum_m[-1] + d)
        track_total_m = cum_m[-1]
        if track_total_m < 80.0:
            return None

        # Interpolate <= 36 evenly spaced sample coordinates along the polyline
        n_pts = max(8, min(36, int(round(max(total_km, track_total_m / 1000.0) * 1.4)) + 4))
        sample_coords: list[tuple[float, float, float]] = []  # (lat, lon, km_mark)
        eff_total_km = total_km if total_km > 0.2 else (track_total_m / 1000.0)
        seg_i = 0
        for k in range(n_pts):
            frac = k / float(n_pts - 1)
            target_m = frac * track_total_m
            while seg_i < len(cum_m) - 2 and cum_m[seg_i + 1] < target_m:
                seg_i += 1
            seg_len = max(0.001, cum_m[seg_i + 1] - cum_m[seg_i])
            t = max(0.0, min(1.0, (target_m - cum_m[seg_i]) / seg_len))
            la = float(track[seg_i][0]) + t * (float(track[seg_i + 1][0]) - float(track[seg_i][0]))
            lo = float(track[seg_i][1]) + t * (float(track[seg_i + 1][1]) - float(track[seg_i][1]))
            sample_coords.append((round(la, 5), round(lo, 5), round(frac * eff_total_km, 2)))

        lat_str = ",".join(f"{c[0]:.5f}" for c in sample_coords)
        lon_str = ",".join(f"{c[1]:.5f}" for c in sample_coords)
        url = f"{OPEN_METEO_ELEVATION_URL}?latitude={lat_str}&longitude={lon_str}"
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=10) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): Open-Meteo elevation fetch failed: %s", self.vehicle_name, err)
            return None

        elevs = data.get("elevation") if isinstance(data, dict) else None
        if not isinstance(elevs, list) or len(elevs) != len(sample_coords):
            return None

        elev_samples: list[dict[str, float]] = []
        for (_, _, km_m), raw_e in zip(sample_coords, elevs):
            ev = _safe_float(raw_e)
            if ev is not None and -500.0 <= ev <= 6000.0:
                elev_samples.append({"km": km_m, "m": ev})

        return self._compute_elevation_metrics(
            elev_samples,
            eff_total_km,
            actual_cons_kwh_100,
            vehicle_weight_kg=self.vehicle_weight_kg,
            avg_speed_kmh=avg_speed_kmh,
        )

    def _distribute_parent_elevation_and_roads_to_legs(self, trip: dict[str, Any]) -> bool:
        """Slice a merged trip's elevationProfile & OSRM roadSegments cleanly down onto its individual legs."""
        return distribute_parent_elevation_and_roads_to_legs(
            trip,
            vehicle_weight_kg=self.vehicle_weight_kg,
        )

    async def async_enrich_trip_elevation(
        self,
        trip_id: str,
        fallback_track: list[Any] | None = None,
        road_segments: list[Any] | None = None,
    ) -> dict[str, Any] | None:
        """Fetch and persist elevation profile + OSRM roadSegments for a stored trip (or leg) and recompute scores."""
        tid = str(trip_id or "").strip()
        if not tid:
            return None
        target = next((t for t in self.storage.trips if self._trip_id_str(t) == tid), None)
        parent_trip: dict[str, Any] | None = None
        if not target:
            for t in self.storage.trips:
                legs = t.get("legs")
                if isinstance(legs, list):
                    for lg in legs:
                        if isinstance(lg, dict) and self._trip_id_str(lg) == tid:
                            target = lg
                            parent_trip = t
                            break
                if target:
                    break
        if not target:
            return None

        changed = False
        km = float(target.get("km") or 0.0)

        # 1. Persist OSRM street-level roadSegments if provided by the frontend route calculation
        if isinstance(road_segments, list) and len(road_segments) >= 1 and km >= 0.3:
            clean_rs: list[list[Any]] = []
            su = sr = sm = 0.0
            for seg in road_segments:
                if isinstance(seg, (list, tuple)) and len(seg) >= 2:
                    c_code = str(seg[0] or "").strip().lower()[:1]
                    d_v = max(0.0, float(_safe_float(seg[1]) or 0.0))
                    if c_code in ("u", "r", "m") and d_v > 0.005:
                        clean_rs.append([c_code, round(d_v, 3)])
                        if c_code == "u":
                            su += d_v
                        elif c_code == "r":
                            sr += d_v
                        elif c_code == "m":
                            sm += d_v
            stot = su + sr + sm
            if stot > 0.1 and clean_rs:
                sc_r = km / stot
                new_bd = {
                    "urban": round(su * sc_r, 2),
                    "rural": round(sr * sc_r, 2),
                    "motorway": round(sm * sc_r, 2),
                }
                if target.get("roadClassBreakdown") != new_bd or not target.get("roadSegments"):
                    target["roadSegments"] = clean_rs
                    target["roadClassBreakdown"] = new_bd
                    changed = True

        # 2. Fetch Open-Meteo elevation profile if not yet present
        has_ep = isinstance(target.get("elevationProfile"), list) and len(target["elevationProfile"]) >= 2
        if not has_ep:
            src_track = fallback_track if (isinstance(fallback_track, list) and len(fallback_track) >= 2) else target.get("track")
            if isinstance(src_track, list) and len(src_track) >= 2:
                clean_track: list[list[float]] = []
                for p in src_track:
                    if isinstance(p, (list, tuple)) and len(p) >= 2:
                        la, lo = _safe_float(p[0]), _safe_float(p[1])
                        if la is not None and lo is not None:
                            clean_track.append([la, lo])
                if len(clean_track) >= 2:
                    cons = _safe_float(target.get("consumption"))
                    elev_data = await self._async_fetch_elevation_profile(clean_track, km, cons)
                    if elev_data:
                        target.update(elev_data)
                        self._recompute_trip_profile_with_elevation(target)
                        changed = True

        # 3. Always propagate parent elevation & roadSegments down to individual legs of a merged trip
        if isinstance(target.get("legs"), list) and len(target["legs"]) >= 2:
            if self._distribute_parent_elevation_and_roads_to_legs(target):
                changed = True

        if not changed and not has_ep:
            return None

        if changed:
            self._recompute_all_efficiency_scores()
            await self.storage.async_save()
            self.notify_listeners()
        return parent_trip or target

    @staticmethod
    def _simplify_track_dp(
        points: list[list[float]],
        max_points: int = 280,
        max_segment_m: float = 950.0,
    ) -> list[list[float]]:
        """Douglas-Peucker polyline simplification keeping curves, turns & max segment spacing within max_points."""
        return simplify_track_dp(points, max_points=max_points, max_segment_m=max_segment_m)
