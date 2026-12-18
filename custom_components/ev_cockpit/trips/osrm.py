"""Sub-odometer calibration, OSRM gap bridging, and map-matching mixin."""
from __future__ import annotations

import asyncio
import logging
from typing import Any


from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import (
    VERSION,
)
from ..logic.elevation_math import (
    classify_osrm_step,
    smooth_compact_road_segs,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class OsrmTrackingMixin:
    """Sub-odometer calibration, OSRM gap bridging, and map-matching mixin."""

    # ------------------------------------------------------------------
    # Sub-Odometer Calibration (~100-250 m accuracy, zero long-term drift)
    # & Hybrid Smartphone GPS Tracking (with automatic fallback to Car GPS)
    # ------------------------------------------------------------------
    def _init_sub_odo(self) -> bool:
        """Initialize persistent Sub-Odometer from vehicle odometer sensor."""
        raw_km = self.get_odometer_km()
        if raw_km is None or raw_km <= 0.0:
            return False
        s = self.storage.settings
        dirty = False

        has_dec = abs(raw_km - round(raw_km)) > 0.02
        if has_dec and not s.get("sub_odo_has_native_decimals"):
            s["sub_odo_has_native_decimals"] = True
            dirty = True

        est = _safe_float(s.get("sub_odo_km"))
        if s.get("sub_odo_has_native_decimals"):
            new_est = round(float(raw_km), 3)
            if est is None or abs(est - new_est) > 0.01:
                s["sub_odo_km"] = new_est
                s["sub_odo_last_raw"] = new_est
                dirty = True
            return dirty

        if est is None or est < raw_km - 0.1 or est > raw_km + 1.1:
            s["sub_odo_km"] = round(float(raw_km) + 0.5, 3)
            s["sub_odo_last_raw"] = round(float(raw_km), 3)
            dirty = True
        elif s.get("sub_odo_last_raw") is None:
            s["sub_odo_last_raw"] = round(float(raw_km), 3)
            dirty = True
        return dirty

    def _sync_sub_odo_with_raw(self, raw_km: float | None) -> None:
        """Keep persistent Sub-Odometer anchored within the integer floor interval [K, K + 0.99]."""
        if raw_km is None or raw_km <= 0.0:
            return
        s = self.storage.settings
        if abs(raw_km - round(raw_km)) > 0.02:
            s["sub_odo_has_native_decimals"] = True
        if s.get("sub_odo_has_native_decimals"):
            s["sub_odo_km"] = round(float(raw_km), 3)
            s["sub_odo_last_raw"] = round(float(raw_km), 3)
            return

        prev_raw = _safe_float(s.get("sub_odo_last_raw"))
        est = _safe_float(s.get("sub_odo_km"))
        if est is None:
            s["sub_odo_km"] = round(float(raw_km) + 0.5, 3)
        elif prev_raw is not None and raw_km > prev_raw + 0.5:
            # Just crossed an integer km threshold: if we haven't already exceeded it via GPS, anchor at K + 0.05
            if est < raw_km:
                s["sub_odo_km"] = round(float(raw_km) + 0.05, 3)
            elif est > raw_km + 0.99:
                s["sub_odo_km"] = round(float(raw_km) + 0.95, 3)
        else:
            if est < raw_km:
                s["sub_odo_km"] = round(float(raw_km) + 0.05, 3)
            elif est > raw_km + 0.99:
                s["sub_odo_km"] = round(float(raw_km) + 0.95, 3)
        s["sub_odo_last_raw"] = round(float(raw_km), 3)

    def get_sub_odometer_km(self) -> float | None:
        """Return calibrated fractional odometer in km (native decimals or persistent Sub-Odometer)."""
        raw_km = self.get_odometer_km()
        s = self.storage.settings
        if not self.sub_odometer_enabled:
            return round(raw_km, 2) if raw_km is not None else None
        if raw_km is None:
            est_only = _safe_float(s.get("sub_odo_km"))
            return round(est_only, 2) if est_only is not None else None
        if abs(raw_km - round(raw_km)) > 0.02 or s.get("sub_odo_has_native_decimals"):
            s["sub_odo_has_native_decimals"] = True
            s["sub_odo_km"] = round(float(raw_km), 3)
            return round(float(raw_km), 2)

        est = _safe_float(s.get("sub_odo_km"))
        if est is None or est < raw_km - 0.5 or est > raw_km + 1.5:
            est = float(raw_km) + 0.5
            s["sub_odo_km"] = round(est, 3)
            s["sub_odo_last_raw"] = round(float(raw_km), 3)

        # If actively driving with live phone GPS, add live phone distance since last integer anchor
        if self._active_trip is not None and self._active_trip.get("phone_gps_km", 0.0) > 0.05:
            start_sub = _safe_float(self._active_trip.get("start_sub_km"))
            if start_sub is not None:
                live_proj = start_sub + float(self._active_trip["phone_gps_km"])
                if raw_km - 0.15 <= live_proj <= raw_km + 1.15:
                    est = max(float(raw_km), min(float(raw_km) + 0.99, live_proj))

        est = max(float(raw_km), min(float(raw_km) + 0.99, est))
        return round(est, 2)

    @staticmethod
    def _calibrate_trip_distance_with_odometer(
        start_raw_km: float,
        end_raw_km: float,
        start_sub_km: float | None,
        candidate_dist_km: float | None,
        has_native_decimals: bool = False,
    ) -> tuple[float, float, str]:
        """Reconcile a high-precision GPS or OSRM distance against the vehicle's integer odometer without drift.

        Returns (calibrated_dist_km, new_end_sub_km, distance_source).
        """
        raw_delta = max(0.0, float(end_raw_km) - float(start_raw_km))
        if has_native_decimals:
            return (round(raw_delta, 2), round(float(end_raw_km), 3), "odometer_exact")

        s_sub = (
            float(start_sub_km)
            if (start_sub_km is not None and float(start_raw_km) - 0.1 <= float(start_sub_km) <= float(start_raw_km) + 1.05)
            else float(start_raw_km) + 0.5
        )
        s_sub = max(float(start_raw_km), min(float(start_raw_km) + 0.99, s_sub))

        if candidate_dist_km is not None and float(candidate_dist_km) > 0.05:
            cand = float(candidate_dist_km)
            proj_end = s_sub + cand
            # Hard plausibility window: integer floor odometer K_end covers [K_end, K_end + 0.99].
            # Allow +/- 0.25 km tolerance for GPS/map variance before clamping into [K_end, K_end + 0.99].
            if float(end_raw_km) - 0.25 <= proj_end <= float(end_raw_km) + 1.24:
                end_sub = max(float(end_raw_km), min(float(end_raw_km) + 0.99, proj_end))
                cal_dist = max(0.0, end_sub - s_sub)
                # Keep raw candidate precision if inside interval; otherwise use clamped delta
                return (round(cal_dist, 1), round(end_sub, 3), "calibrated")

        # Fallback: candidate diverged too far (e.g. round trip without waypoints, GPS loss, or major detour)
        if raw_delta > 0.0:
            end_sub = max(float(end_raw_km), min(float(end_raw_km) + 0.99, s_sub + raw_delta))
            return (round(raw_delta, 1), round(end_sub, 3), "odometer_fallback")
        return (0.0, round(s_sub, 3), "odometer_fallback")

    async def _async_osrm_best_distance_km(
        self,
        track: list[list[float]],
        target_odo_delta_km: float | None = None,
    ) -> float | None:
        """Query free OSRM routing (alternatives=3) to estimate road distance within ~100-250 m when no phone GPS ran."""
        if not isinstance(track, list) or len(track) < 2:
            return None
        # Downsample cleanly to <= 18 waypoints for OSRM URL length
        pts: list[list[float]] = [track[0]]
        for p in track[1:-1]:
            if self._haversine_meters(pts[-1][0], pts[-1][1], p[0], p[1]) >= 150.0:
                pts.append(p)
        if self._haversine_meters(pts[-1][0], pts[-1][1], track[-1][0], track[-1][1]) >= 25.0 or len(pts) == 1:
            pts.append(track[-1])
        else:
            pts[-1] = track[-1]
        if len(pts) > 18:
            step = (len(pts) - 1) / 17.0
            pts = [pts[round(i * step)] for i in range(18)]

        # Guard against start == end with only 2 points (round trip without intermediate waypoints)
        if len(pts) == 2 and self._haversine_meters(pts[0][0], pts[0][1], pts[1][0], pts[1][1]) < 80.0:
            return None

        coord_str = ";".join(f"{p[1]:.5f},{p[0]:.5f}" for p in pts)
        alts = "3" if len(pts) <= 4 else "false"
        url = f"https://router.project-osrm.org/route/v1/driving/{coord_str}?overview=false&alternatives={alts}"
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=8) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): OSRM distance lookup skipped: %s", self.vehicle_name, err)
            return None

        routes = data.get("routes") if isinstance(data, dict) else None
        if not isinstance(routes, list) or not routes:
            return None

        dists = [
            float(r["distance"]) / 1000.0
            for r in routes
            if isinstance(r, dict) and _safe_float(r.get("distance")) is not None and float(r["distance"]) > 50.0
        ]
        if not dists:
            return None
        if target_odo_delta_km is not None and target_odo_delta_km >= 0.0 and len(dists) > 1:
            # Pick the alternative route closest to the vehicle's actual integer odometer jump
            # (naturally resolves typical shortcuts & detours!)
            best = min(dists, key=lambda d: abs(d - (target_odo_delta_km + 0.0)))
            return round(best, 3)
        return round(dists[0], 3)

    async def _async_osrm_segment_route(
        self,
        p_start: list[float],
        p_end: list[float],
    ) -> tuple[list[list[float]], float] | None:
        """Fetch OSRM road geometry & distance (km) for a single GPS gap [p_start -> p_end]."""
        coord_str = f"{p_start[1]:.5f},{p_start[0]:.5f};{p_end[1]:.5f},{p_end[0]:.5f}"
        url = (
            f"https://router.project-osrm.org/route/v1/driving/{coord_str}"
            "?overview=simplified&geometries=geojson"
        )
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=8) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): OSRM gap bridge failed: %s", self.vehicle_name, err)
            return None

        routes = data.get("routes") if isinstance(data, dict) else None
        if not isinstance(routes, list) or not routes:
            return None
        r0 = routes[0]
        dist_m = _safe_float(r0.get("distance"))
        coords = (r0.get("geometry") or {}).get("coordinates") if isinstance(r0.get("geometry"), dict) else None
        if dist_m is None or not isinstance(coords, list) or len(coords) < 2:
            return None
        latlngs = [[round(float(lo_la[1]), 5), round(float(lo_la[0]), 5)] for lo_la in coords if len(lo_la) >= 2]
        if len(latlngs) < 2:
            return None
        return (latlngs, round(float(dist_m) / 1000.0, 4))

    async def _async_bridge_track_gaps_osrm(
        self,
        points: list[list[float]],
        gap_threshold_m: float = 800.0,
        max_gaps: int = 8,
    ) -> tuple[list[list[float]], float, int]:
        """Selectively close GPS transmission/tunnel gaps via OSRM while preserving all recorded GPS segments.

        Returns (bridged_points, extra_distance_km, bridged_gap_count).
        """
        if not isinstance(points, list) or len(points) < 2:
            return (list(points or []), 0.0, 0)

        # Identify gaps exceeding gap_threshold_m (or adaptive 4x median if > 600 m for dense tracks)
        step_dists = [
            self._haversine_meters(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1])
            for i in range(len(points) - 1)
        ]
        sorted_steps = sorted(step_dists)
        median_step = sorted_steps[len(sorted_steps) // 2] if sorted_steps else 0.0
        eff_thresh = gap_threshold_m
        if median_step > 0.0 and median_step < 150.0:
            eff_thresh = min(gap_threshold_m, max(600.0, median_step * 5.0))

        gap_indices = [
            i for i, d in enumerate(step_dists)
            if d >= eff_thresh and d <= 80000.0
        ]
        if not gap_indices or len(gap_indices) > max_gaps:
            return (list(points), 0.0, 0)

        gap_set = set(gap_indices)
        out: list[list[float]] = [points[0]]
        extra_km = 0.0
        bridged_count = 0

        for i in range(len(points) - 1):
            a = points[i]
            b = points[i + 1]
            if i in gap_set:
                direct_km = step_dists[i] / 1000.0
                routed = await self._async_osrm_segment_route(a, b)
                if routed is not None:
                    seg_pts, osrm_km = routed
                    # Sanity check: reject absurd OSRM detours (> 3x direct line + 2 km)
                    if osrm_km >= direct_km * 0.85 and osrm_km <= max(direct_km * 3.0 + 2.0, direct_km + 5.0):
                        for sp in seg_pts[1:-1]:
                            out.append(sp)
                        extra_km += max(0.0, osrm_km - direct_km)
                        bridged_count += 1
            out.append(b)

        return (out, round(extra_km, 4), bridged_count)

    @staticmethod
    def _classify_osrm_step(step: dict[str, Any]) -> str:
        """Classify an OSRM route/match step into 'm' (motorway), 'r' (rural), or 'u' (urban)."""
        return classify_osrm_step(step)

    @staticmethod
    def _smooth_compact_road_segs(raw_segs: list[list[Any]]) -> list[list[Any]]:
        """Merge adjacent road-class segments and remove tiny <250 m interior glitches."""
        return smooth_compact_road_segs(raw_segs)

    async def _async_osrm_match_chunk(
        self,
        samples: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        """Call OSRM /match/v1/driving/ on a single chunk (<= 85 GPS samples with timestamps & radiuses)."""
        if len(samples) < 2:
            return None
        coord_str = ";".join(f"{float(s['lon']):.5f},{float(s['lat']):.5f}" for s in samples)
        radii: list[str] = []
        ts_vals: list[int] = []
        prev_t = 0
        for s in samples:
            raw_acc = _safe_float(s.get("acc"))
            rad = int(round(max(15.0, min(50.0, raw_acc if raw_acc is not None else 25.0))))
            radii.append(str(rad))
            t_int = int(round(float(s.get("ts") or 0)))
            if t_int <= prev_t:
                t_int = prev_t + 1
            prev_t = t_int
            ts_vals.append(t_int)

        params = (
            f"overview=full&geometries=geojson&steps=true&gaps=ignore&tidy=true"
            f"&radiuses={';'.join(radii)}&timestamps={';'.join(str(t) for t in ts_vals)}"
        )
        url = f"https://router.project-osrm.org/match/v1/driving/{coord_str}?{params}"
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
            _LOGGER.debug("EV Cockpit (%s): OSRM match chunk failed: %s", self.vehicle_name, err)
            return None

        if not isinstance(data, dict) or data.get("code") != "Ok":
            return None
        matchings = data.get("matchings")
        if not isinstance(matchings, list) or not matchings:
            return None

        coords_out: list[list[float]] = []
        dist_m_total = 0.0
        raw_road_segs: list[list[Any]] = []
        for m in matchings:
            if not isinstance(m, dict):
                continue
            dist_m_total += float(m.get("distance") or 0.0)
            geom = m.get("geometry") if isinstance(m.get("geometry"), dict) else {}
            g_coords = geom.get("coordinates") if isinstance(geom.get("coordinates"), list) else []
            for lo_la in g_coords:
                if isinstance(lo_la, (list, tuple)) and len(lo_la) >= 2:
                    pt = [round(float(lo_la[1]), 5), round(float(lo_la[0]), 5)]
                    if not coords_out or abs(coords_out[-1][0] - pt[0]) > 0.00003 or abs(coords_out[-1][1] - pt[1]) > 0.00003:
                        coords_out.append(pt)
            for leg in (m.get("legs") or []):
                if not isinstance(leg, dict):
                    continue
                for step in (leg.get("steps") or []):
                    if not isinstance(step, dict):
                        continue
                    sd = float(step.get("distance") or 0.0)
                    if sd >= 1.0:
                        raw_road_segs.append([self._classify_osrm_step(step), sd / 1000.0])

        if len(coords_out) < 2 or dist_m_total <= 20.0:
            return None
        return {
            "coords": coords_out,
            "distance_km": dist_m_total / 1000.0,
            "road_segs": raw_road_segs,
        }

    async def _async_map_match_track_osrm(
        self,
        samples: list[dict[str, Any]],
        raw_dist_km: float,
        raw_odo_delta_km: float,
    ) -> dict[str, Any] | None:
        """Snap a recorded GPS sample list onto real roads via chunked OSRM /match/v1/driving/ with plausibility checks."""
        if not self.osrm_map_matching or not isinstance(samples, list) or len(samples) < 4:
            return None

        # Pre-decimate samples closer than 15 m (keeping first & last) to minimize chunks & jitter
        filtered: list[dict[str, Any]] = [samples[0]]
        for s in samples[1:-1]:
            prev = filtered[-1]
            if self._haversine_meters(float(prev["lat"]), float(prev["lon"]), float(s["lat"]), float(s["lon"])) >= 15.0:
                filtered.append(s)
        last_s = samples[-1]
        if self._haversine_meters(float(filtered[-1]["lat"]), float(filtered[-1]["lon"]), float(last_s["lat"]), float(last_s["lon"])) >= 5.0 or len(filtered) == 1:
            filtered.append(last_s)
        else:
            filtered[-1] = last_s

        if len(filtered) < 3:
            return None

        # Split into overlapping chunks (<= 75 points each, overlap 4 points; max 6 chunks to stay polite)
        chunk_size = 75
        overlap = 4
        if len(filtered) > (chunk_size - overlap) * 6 + overlap:
            # Evenly downsample to fit within 6 chunks (~430 samples)
            target_n = (chunk_size - overlap) * 6 + overlap
            step = (len(filtered) - 1) / float(target_n - 1)
            filtered = [filtered[round(i * step)] for i in range(target_n)]

        chunks: list[list[dict[str, Any]]] = []
        idx = 0
        while idx < len(filtered):
            end = min(len(filtered), idx + chunk_size)
            chunk = filtered[idx:end]
            if len(chunk) >= 2:
                chunks.append(chunk)
            if end >= len(filtered):
                break
            idx = max(idx + 1, end - overlap)

        stitched_coords: list[list[float]] = []
        all_road_segs: list[list[Any]] = []
        total_matched_km = 0.0

        for ci, chunk in enumerate(chunks):
            if ci > 0:
                await asyncio.sleep(0.30)
            res = await self._async_osrm_match_chunk(chunk)
            if not res:
                return None

            c_coords: list[list[float]] = res["coords"]
            c_dist_km = float(res["distance_km"])

            # Compute raw chord length of this chunk for per-chunk sanity check
            chunk_raw_km = sum(
                self._haversine_meters(
                    float(chunk[k]["lat"]), float(chunk[k]["lon"]),
                    float(chunk[k + 1]["lat"]), float(chunk[k + 1]["lon"]),
                )
                for k in range(len(chunk) - 1)
            ) / 1000.0
            if chunk_raw_km > 0.2 and (c_dist_km > chunk_raw_km * 1.85 + 1.5 or c_dist_km < chunk_raw_km * 0.55):
                return None

            if ci == 0:
                stitched_coords.extend(c_coords)
                total_matched_km += c_dist_km
                all_road_segs.extend(res["road_segs"])
            else:
                # Trim overlapping prefix in c_coords nearest to last stitched coordinate
                anchor = stitched_coords[-1]
                best_j = 0
                best_d = float("inf")
                search_lim = min(len(c_coords), 40)
                for j in range(search_lim):
                    d = self._haversine_meters(anchor[0], anchor[1], c_coords[j][0], c_coords[j][1])
                    if d < best_d:
                        best_d = d
                        best_j = j
                # Subtract approximate overlap distance from chunk total
                ov_km = sum(
                    self._haversine_meters(c_coords[k][0], c_coords[k][1], c_coords[k + 1][0], c_coords[k + 1][1])
                    for k in range(best_j)
                ) / 1000.0
                for pt in c_coords[best_j + 1 :]:
                    if not stitched_coords or abs(stitched_coords[-1][0] - pt[0]) > 0.00003 or abs(stitched_coords[-1][1] - pt[1]) > 0.00003:
                        stitched_coords.append(pt)
                total_matched_km += max(0.0, c_dist_km - ov_km)
                all_road_segs.extend(res["road_segs"])

        if len(stitched_coords) < 2 or total_matched_km <= 0.15:
            return None

        # Global plausibility check against raw GPS distance and vehicle odometer
        ref_km = raw_odo_delta_km if raw_odo_delta_km >= 1.0 else raw_dist_km
        if ref_km >= 0.8:
            if abs(total_matched_km - ref_km) > max(1.5, ref_km * 0.22):
                return None

        smooth_segs = self._smooth_compact_road_segs(all_road_segs)
        u_km = sum(k for c, k in smooth_segs if c == "u")
        r_km = sum(k for c, k in smooth_segs if c == "r")
        m_km = sum(k for c, k in smooth_segs if c == "m")
        seg_tot = u_km + r_km + m_km
        breakdown = None
        if seg_tot > 0.1:
            scale = total_matched_km / seg_tot
            breakdown = {
                "urban": round(u_km * scale, 2),
                "rural": round(r_km * scale, 2),
                "motorway": round(m_km * scale, 2),
            }

        return {
            "track": stitched_coords,
            "distance_km": round(total_matched_km, 4),
            "road_segments": smooth_segs,
            "road_breakdown": breakdown,
        }
