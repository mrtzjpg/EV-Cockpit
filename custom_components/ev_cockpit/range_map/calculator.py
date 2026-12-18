"""OSRM and HERE v8 EV reachable range isoline calculator mixin."""
from __future__ import annotations

import asyncio
import logging
from typing import Any


from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ..const import (
    DEFAULT_VEHICLE_WEIGHT_KG,
    HERE_ISOLINE_URL,
    OPEN_METEO_ELEVATION_URL,
    SENSOR_SOC,
    VERSION,
)
from ..logic.range_math import (
    compute_polygon_radius_stats,
    decode_here_flexpolyline,
    dest_point,
    smooth_closed_polygon,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class RangeMapMixin:
    """OSRM and HERE v8 EV reachable range isoline calculator mixin."""

    # ------------------------------------------------------------------
    # Spiegelei EV Range Map (OSRM + Speed/Elevation Physics & Optional HERE v8 + Cost Cap)
    # ------------------------------------------------------------------
    def _get_here_usage_dict(self) -> dict[str, Any]:
        ym = dt_util.now().strftime("%Y-%m")
        raw = self.storage.settings.get("here_usage")
        if not isinstance(raw, dict) or str(raw.get("ym") or "") != ym:
            return {"ym": ym, "count": 0}
        return {"ym": ym, "count": max(0, int(raw.get("count") or 0))}

    def _increment_here_usage(self) -> dict[str, Any]:
        cur = self._get_here_usage_dict()
        cur["count"] = int(cur["count"]) + 1
        self.storage.settings["here_usage"] = cur
        return cur

    @staticmethod
    def _dest_point(lat: float, lon: float, bearing_deg: float, dist_km: float) -> tuple[float, float]:
        return dest_point(lat, lon, bearing_deg, dist_km)

    @staticmethod
    def _smooth_closed_polygon(pts: list[list[float]], iterations: int = 1) -> list[list[float]]:
        return smooth_closed_polygon(pts, iterations=iterations)

    @staticmethod
    def _decode_here_flexpolyline(encoded: str) -> list[list[float]]:
        """Decode a HERE Flexible Polyline string into [[lat, lon], ...] coordinates."""
        return decode_here_flexpolyline(encoded)

    def _compute_polygon_radius_stats(
        self,
        lat: float,
        lon: float,
        poly: list[list[float]],
        detour_factor: float = 1.24,
    ) -> dict[str, float]:
        return compute_polygon_radius_stats(lat, lon, poly, detour_factor=detour_factor)

    async def _async_fetch_here_range_polygons(
        self,
        lat: float,
        lon: float,
        usable_kwh: float,
        avg_cons: float,
    ) -> tuple[list[list[float]] | None, list[list[float]] | None, str]:
        """Request consumption-based One-Way & Round-Trip EV isolines from HERE Routing API v8 (1 request)."""
        if not self.here_api_key:
            return (None, None, "no_key")

        usage = self._get_here_usage_dict()
        if int(usage.get("count") or 0) >= self.here_monthly_limit:
            return (None, None, "monthly_cap")

        # Scale HERE empirical freeFlowSpeedTable (Wh/m = kWh/100km / 100) to this vehicle's real avg_cons.
        # NOTE: HERE v8 expects ev[auxiliaryConsumption] in Wh/s (NOT kW! 1.0 Wh/s == 3.6 kW!).
        # Since avg_cons already includes normal HVAC/base auxiliary draw, use a modest Wh/s aux term.
        scale = max(0.55, min(2.2, float(avg_cons) / 18.5))
        base_table = [
            (10, 0.138), (30, 0.130), (50, 0.128), (70, 0.142),
            (90, 0.165), (110, 0.192), (130, 0.228), (150, 0.275), (170, 0.330),
        ]
        ff_str = ",".join(f"{spd},{val * scale:.3f}" for spd, val in base_table)

        mass_kg = max(900.0, min(4000.0, float(self.vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG)))
        ascent_wh_m = round((mass_kg * 9.81) / (3600.0 * 0.88), 2)
        descent_wh_m = round((mass_kg * 9.81 * 0.70) / 3600.0, 2)
        # Wh/s: 0.14 Wh/s ≈ 0.50 kW base electronics; 0.35 Wh/s ≈ 1.26 kW when climate is active
        aux_wh_s = 0.35 if self.is_climate_active() else 0.14

        full_wh = max(500, int(round(usable_kwh * 1000.0)))
        half_wh = max(250, int(round(full_wh * 0.50)))

        params = {
            "origin": f"{lat:.5f},{lon:.5f}",
            "transportMode": "car",
            "range[type]": "consumption",
            "range[values]": f"{half_wh},{full_wh}",
            "ev[freeFlowSpeedTable]": ff_str,
            "ev[ascent]": str(ascent_wh_m),
            "ev[descent]": str(descent_wh_m),
            "ev[auxiliaryConsumption]": f"{aux_wh_s:.2f}",
            "shape[maxPoints]": "120",
            "apiKey": self.here_api_key,
        }
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }

        try:
            session = async_get_clientsession(self.hass)
            async with session.get(HERE_ISOLINE_URL, params=params, headers=headers, timeout=16) as resp:
                # Always count attempted HERE API requests when response received (except network offline)
                if resp.status == 429:
                    return (None, None, "here_rate_limit")
                if resp.status in (401, 403):
                    return (None, None, "here_auth_error")
                if resp.status != 200:
                    _LOGGER.warning("EV Cockpit (%s): HERE Isoline HTTP %s", self.vehicle_name, resp.status)
                    return (None, None, f"here_http_{resp.status}")
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): HERE Isoline request failed: %s", self.vehicle_name, err)
            return (None, None, "here_network_error")

        # Count successful billable transaction toward monthly cost-guard cap
        self._increment_here_usage()

        isolines = data.get("isolines") if isinstance(data, dict) else None
        if not isinstance(isolines, list) or not isolines:
            return (None, None, "here_empty")

        parsed: list[tuple[int, list[list[float]]]] = []
        for iso in isolines:
            if not isinstance(iso, dict):
                continue
            r_val = int((iso.get("range") or {}).get("value") or 0)
            polys = iso.get("polygons") or []
            best_poly: list[list[float]] = []
            for p in polys:
                outer = p.get("outer") if isinstance(p, dict) else ""
                if outer:
                    coords = self._decode_here_flexpolyline(str(outer))
                    if len(coords) > len(best_poly):
                        best_poly = coords
            if len(best_poly) >= 4:
                if best_poly[0] != best_poly[-1]:
                    best_poly.append(best_poly[0])
                parsed.append((r_val, best_poly))

        if not parsed:
            return (None, None, "here_decode_empty")

        parsed.sort(key=lambda x: x[0])
        round_trip_poly = parsed[0][1]
        one_way_poly = parsed[-1][1]
        return (one_way_poly, round_trip_poly, "")

    async def _async_fetch_osrm_range_polygons(
        self,
        lat: float,
        lon: float,
        usable_kwh: float,
        avg_cons: float,
    ) -> tuple[list[list[float]], list[list[float]], bool]:
        """Compute realistic Spiegelei EV range polygons via 1 OSRM /table + 1 Open-Meteo Elevation batch."""
        n_rays = 20
        base_cons = max(8.0, min(45.0, float(avg_cons or 18.0)))
        ideal_road_km = (usable_kwh / base_cons) * 100.0
        # Probe targets at ~78% of ideal road distance (converted to straight-line ~0.76 road detour)
        probe_air_km = max(4.0, min(420.0, ideal_road_km * 0.62))

        bearings = [i * (360.0 / n_rays) for i in range(n_rays)]
        probes = [self._dest_point(lat, lon, b, probe_air_km) for b in bearings]
        mids = [self._dest_point(lat, lon, b, probe_air_km * 0.5) for b in bearings]

        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }

        # 1. OSRM /table/v1/driving (1 single request: source=0 -> all 20 destinations)
        all_coords = [(lat, lon)] + probes
        coord_str = ";".join(f"{lo:.5f},{la:.5f}" for la, lo in all_coords)
        dest_idx = ";".join(str(i) for i in range(1, n_rays + 1))
        osrm_url = (
            f"https://router.project-osrm.org/table/v1/driving/{coord_str}"
            f"?sources=0&destinations={dest_idx}&annotations=distance,duration"
        )

        # 2. Open-Meteo Elevation batch (origin + 20 midpoints + 20 probe points = 41 points in 1 request)
        elev_pts = [(lat, lon)] + mids + probes
        elev_url = (
            f"{OPEN_METEO_ELEVATION_URL}"
            f"?latitude={','.join(f'{la:.4f}' for la, _ in elev_pts)}"
            f"&longitude={','.join(f'{lo:.4f}' for _, lo in elev_pts)}"
        )

        osrm_dists: list[float | None] = [None] * n_rays
        osrm_durs: list[float | None] = [None] * n_rays
        elevations: list[float | None] = []
        elevation_applied = False

        async def _get_osrm() -> None:
            try:
                session = async_get_clientsession(self.hass)
                async with session.get(osrm_url, headers=headers, timeout=12) as resp:
                    if resp.status != 200:
                        return
                    data = await resp.json()
                d_row = (data.get("distances") or [[]])[0]
                t_row = (data.get("durations") or [[]])[0]
                for i in range(min(n_rays, len(d_row), len(t_row))):
                    osrm_dists[i] = _safe_float(d_row[i])
                    osrm_durs[i] = _safe_float(t_row[i])
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): OSRM range table skipped: %s", self.vehicle_name, err)

        async def _get_elev() -> None:
            nonlocal elevations, elevation_applied
            try:
                session = async_get_clientsession(self.hass)
                async with session.get(elev_url, headers=headers, timeout=10) as resp:
                    if resp.status != 200:
                        return
                    data = await resp.json()
                raw_e = data.get("elevation")
                if isinstance(raw_e, list) and len(raw_e) == len(elev_pts):
                    elevations = [_safe_float(x) for x in raw_e]
                    if elevations[0] is not None:
                        elevation_applied = True
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): Range map elevation fetch skipped: %s", self.vehicle_name, err)

        await asyncio.gather(_get_osrm(), _get_elev())

        mass_kg = max(900.0, min(4000.0, float(self.vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG)))
        g_acc = 9.81
        eta_up = 0.88
        eta_down = 0.70

        alt0 = elevations[0] if (elevation_applied and elevations and elevations[0] is not None) else None

        one_way_raw: list[list[float]] = []
        round_trip_raw: list[list[float]] = []

        for i in range(n_rays):
            d_m = osrm_dists[i]
            t_s = osrm_durs[i]

            if d_m is not None and t_s is not None and d_m > 500.0 and t_s > 30.0:
                road_km = d_m / 1000.0
                detour = max(1.04, min(2.15, road_km / max(0.5, probe_air_km)))
                avg_spd = max(25.0, min(145.0, road_km / (t_s / 3600.0)))
            else:
                detour = 1.28
                avg_spd = 72.0
                road_km = probe_air_km * detour

            # Speed-dependent consumption (normalized around typical 65 km/h mixed baseline)
            spd_ratio = self._speed_consumption_factor(avg_spd) / self._speed_consumption_factor(68.0)
            ray_cons_flat = base_cons * max(0.84, min(1.42, spd_ratio))

            # Elevation physics along the ray (origin -> mid -> probe)
            e_out_kwh = 0.0
            e_back_kwh = 0.0
            if alt0 is not None and len(elevations) == 1 + 2 * n_rays:
                alt_mid = elevations[1 + i]
                alt_end = elevations[1 + n_rays + i]
                if alt_mid is not None and alt_end is not None:
                    # Outbound segments: alt0 -> alt_mid -> alt_end
                    for da in (alt_mid - alt0, alt_end - alt_mid):
                        if da > 0:
                            e_out_kwh += (mass_kg * g_acc * da) / (3_600_000.0 * eta_up)
                        else:
                            e_out_kwh -= (mass_kg * g_acc * (-da) * eta_down) / 3_600_000.0
                    # Return segments: alt_end -> alt_mid -> alt0
                    for da in (alt_mid - alt_end, alt0 - alt_mid):
                        if da > 0:
                            e_back_kwh += (mass_kg * g_acc * da) / (3_600_000.0 * eta_up)
                        else:
                            e_back_kwh -= (mass_kg * g_acc * (-da) * eta_down) / 3_600_000.0

            # Effective kWh/km along this direction
            out_kwh_per_km = max(0.06, (ray_cons_flat / 100.0) + (e_out_kwh / max(1.0, road_km)))
            rt_kwh_per_km = max(
                0.08,
                (ray_cons_flat / 100.0) + ((e_out_kwh + e_back_kwh) / max(2.0, 2.0 * road_km)),
            )

            one_way_road_km = usable_kwh / out_kwh_per_km
            round_trip_road_km = (usable_kwh * 0.5) / rt_kwh_per_km

            ow_air_km = max(1.0, min(650.0, one_way_road_km / detour))
            rt_air_km = max(0.5, min(ow_air_km * 0.92, round_trip_road_km / detour))

            ow_la, ow_lo = self._dest_point(lat, lon, bearings[i], ow_air_km)
            rt_la, rt_lo = self._dest_point(lat, lon, bearings[i], rt_air_km)
            one_way_raw.append([ow_la, ow_lo])
            round_trip_raw.append([rt_la, rt_lo])

        one_way_poly = self._smooth_closed_polygon(one_way_raw, iterations=1)
        round_trip_poly = self._smooth_closed_polygon(round_trip_raw, iterations=1)
        return (one_way_poly, round_trip_poly, elevation_applied)

    async def async_get_range_map(
        self,
        reserve_soc: int = 10,
        soc_mode: str = "current",
        force: bool = False,
    ) -> dict[str, Any]:
        """Return cached or freshly computed Spiegelei EV range map (OSRM default, HERE v8 with cost guard)."""
        reserve = max(0, min(50, int(reserve_soc)))
        mode = "full" if str(soc_mode or "").strip().lower() == "full" else "current"
        coords = self.get_gps_coords()
        live_soc = self.get_sub_soc()
        if live_soc is None:
            live_soc = self.get_sensor_float(SENSOR_SOC)
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        avg_cons = self.compute_avg_consumption_kwh_per_100km(fallback=18.0)
        wp = self._learned_weather_profile or self._compute_learned_weather_profile()
        wp_cur = wp.get("current") if isinstance(wp, dict) else {}
        wp_est = _safe_float((wp_cur or {}).get("est_cons_kwh_100"))
        if wp.get("is_learned") and wp_est is not None and 6.0 <= wp_est <= 55.0:
            avg_cons = round(0.70 * wp_est + 0.30 * avg_cons, 1)
        usage = self._get_here_usage_dict()

        base_meta = {
            "here_configured": bool(self.here_api_key),
            "here_usage": usage,
            "here_monthly_limit": self.here_monthly_limit,
            "reserve_soc": reserve,
            "soc_mode": mode,
            "cons_kwh_100": round(avg_cons, 1),
        }

        if not coords:
            return {"ok": False, "error": "no_gps", **base_meta}
        lat, lon = float(coords[0]), float(coords[1])

        eff_soc = 100.0 if mode == "full" else live_soc
        if eff_soc is None:
            return {"ok": False, "error": "no_soc", "center": [lat, lon], **base_meta}

        usable_soc = max(0.0, float(eff_soc) - float(reserve))
        usable_kwh = round((usable_soc / 100.0) * cap, 2)
        if usable_kwh < 0.5:
            return {
                "ok": True,
                "low_soc": True,
                "center": [lat, lon],
                "soc": round(float(eff_soc), 1),
                "usable_kwh": usable_kwh,
                "provider": "here" if (self.here_api_key and usage["count"] < self.here_monthly_limit) else "osrm",
                "one_way": [],
                "round_trip": [],
                "one_way_stats": {"min_km": 0.0, "avg_km": 0.0, "max_km": 0.0, "road_min_km": 0.0, "road_avg_km": 0.0, "road_max_km": 0.0},
                "round_trip_stats": {"min_km": 0.0, "avg_km": 0.0, "max_km": 0.0, "road_min_km": 0.0, "road_avg_km": 0.0, "road_max_km": 0.0},
                "cached": False,
                **base_meta,
            }

        want_provider = "here" if (self.here_api_key and usage["count"] < self.here_monthly_limit) else "osrm"
        now_ts = dt_util.utcnow().timestamp()
        cache_key = f"{mode}_{reserve}"

        # Versioned multi-slot cache (v=2 invalidates old pre-v0.8.7 buggy HERE polygons automatically)
        raw_root = self.storage.settings.get("range_map_cache")
        if not isinstance(raw_root, dict) or int(raw_root.get("v") or 0) < 2 or not isinstance(raw_root.get("items"), dict):
            raw_root = {"v": 2, "items": {}}
            self.storage.settings["range_map_cache"] = raw_root
        cache = raw_root["items"].get(cache_key)

        max_age_s = 24 * 3600.0 if mode == "full" else 6 * 3600.0
        if not force and isinstance(cache, dict) and cache.get("one_way") and cache.get("round_trip"):
            c_lat = _safe_float(cache.get("lat"))
            c_lon = _safe_float(cache.get("lon"))
            c_soc = _safe_float(cache.get("soc"))
            c_res = int(cache.get("reserve_soc", -1))
            c_ts = float(cache.get("ts") or 0.0)
            c_prov = str(cache.get("provider") or "")
            if (
                c_lat is not None
                and c_lon is not None
                and c_soc is not None
                and c_res == reserve
                and c_prov == want_provider
                and (now_ts - c_ts) < max_age_s
                and abs(float(eff_soc) - c_soc) < 2.0
                and self._haversine_meters(lat, lon, c_lat, c_lon) <= 1000.0
            ):
                return {
                    "ok": True,
                    "center": [lat, lon],
                    "soc": round(float(eff_soc), 1),
                    "usable_kwh": usable_kwh,
                    "provider": c_prov,
                    "fallback_reason": str(cache.get("fallback_reason") or ""),
                    "elevation_applied": bool(cache.get("elevation_applied", True)),
                    "one_way": cache["one_way"],
                    "round_trip": cache["round_trip"],
                    "one_way_stats": cache.get("one_way_stats") or self._compute_polygon_radius_stats(lat, lon, cache["one_way"]),
                    "round_trip_stats": cache.get("round_trip_stats") or self._compute_polygon_radius_stats(lat, lon, cache["round_trip"]),
                    "cached": True,
                    "computed_at": int(c_ts * 1000),
                    **base_meta,
                }

        provider = "osrm"
        fallback_reason = ""
        elevation_applied = True
        one_way: list[list[float]] | None = None
        round_trip: list[list[float]] | None = None

        if self.here_api_key:
            ow_h, rt_h, err_h = await self._async_fetch_here_range_polygons(lat, lon, usable_kwh, avg_cons)
            if ow_h and rt_h:
                one_way = ow_h
                round_trip = rt_h
                provider = "here"
                elevation_applied = True
            else:
                fallback_reason = err_h

        if not one_way or not round_trip:
            ow_o, rt_o, elev_ok = await self._async_fetch_osrm_range_polygons(lat, lon, usable_kwh, avg_cons)
            one_way = ow_o
            round_trip = rt_o
            provider = "osrm"
            elevation_applied = elev_ok

        ow_stats = self._compute_polygon_radius_stats(lat, lon, one_way, detour_factor=1.24)
        rt_stats = self._compute_polygon_radius_stats(lat, lon, round_trip, detour_factor=1.24)

        raw_root["items"][cache_key] = {
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "soc": round(float(eff_soc), 1),
            "reserve_soc": reserve,
            "soc_mode": mode,
            "provider": provider,
            "fallback_reason": fallback_reason,
            "elevation_applied": elevation_applied,
            "one_way": one_way,
            "round_trip": round_trip,
            "one_way_stats": ow_stats,
            "round_trip_stats": rt_stats,
            "ts": now_ts,
        }
        # Keep cache compact (max 6 slots: current/full x 0/10/20%)
        if len(raw_root["items"]) > 6:
            oldest_k = min(raw_root["items"].keys(), key=lambda k: float(raw_root["items"][k].get("ts") or 0.0))
            raw_root["items"].pop(oldest_k, None)
        self.storage.settings["range_map_cache"] = raw_root
        await self.storage.async_save()
        self.notify_listeners()

        return {
            "ok": True,
            "center": [lat, lon],
            "soc": round(float(eff_soc), 1),
            "usable_kwh": usable_kwh,
            "provider": provider,
            "fallback_reason": fallback_reason,
            "elevation_applied": elevation_applied,
            "one_way": one_way,
            "round_trip": round_trip,
            "one_way_stats": ow_stats,
            "round_trip_stats": rt_stats,
            "cached": False,
            "computed_at": int(now_ts * 1000),
            "here_configured": bool(self.here_api_key),
            "here_usage": self._get_here_usage_dict(),
            "here_monthly_limit": self.here_monthly_limit,
            "reserve_soc": reserve,
            "soc_mode": mode,
            "cons_kwh_100": round(avg_cons, 1),
        }
