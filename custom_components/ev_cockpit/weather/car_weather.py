"""Live car-location weather lookup and Open-Meteo historical backfill mixin."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any


from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ..const import (
    OPEN_METEO_ARCHIVE_URL,
    OPEN_METEO_WEATHER_URL,
    PRECIP_CONDITIONS,
    SENSOR_OUTDOOR_TEMP,
    VERSION,
)
from ..logic.trip_math import (
    bearing_deg,
    classify_precip_factor,
    wind_efficiency_factor,
)
from ..logic.weather_math import (
    aggregate_leg_weather_onto_parent,
    apply_weather_sample_to_trip,
    compute_trip_wind_components,
    parse_open_meteo_hourly_payload,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class CarWeatherMixin:
    """Live car-location weather lookup and Open-Meteo historical backfill mixin."""

    # ------------------------------------------------------------------
    # Car-Location Weather, 3-Zone Motorway Physics, 1-100 Efficiency Score
    # & Winter-Tire Before/After Verification Engine (v0.9.0)
    # ------------------------------------------------------------------
    def get_vehicle_outdoor_temp_c(self) -> float | None:
        """Read outdoor temperature directly from the vehicle's own sensor (converted to °C)."""
        eid = self.sensors.get(SENSOR_OUTDOOR_TEMP)
        if not eid:
            return None
        st = self.hass.states.get(eid)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().upper()
        if unit.endswith("F"):
            val = (val - 32.0) * 5.0 / 9.0
        if -50.0 <= val <= 65.0:
            return round(val, 1)
        return None

    def _get_fallback_weather_entity_snapshot(self) -> dict[str, Any] | None:
        if not self.weather_entity:
            return None
        st = self.hass.states.get(self.weather_entity)
        if not st:
            return None
        temp = _safe_float(st.attributes.get("temperature"))
        if temp is None:
            return None
        t_unit = str(st.attributes.get("temperature_unit") or self.temperature_unit or "°C").upper()
        if t_unit.endswith("F"):
            temp = (temp - 32.0) * 5.0 / 9.0
        cond = str(st.state or "").strip().lower()
        return {
            "temp_c": round(temp, 1),
            "is_wet": cond in PRECIP_CONDITIONS,
            "source": "weather_entity",
        }

    def _get_live_weather_conditions(self) -> dict[str, Any]:
        """Resolve current outside temperature (°C) and wet-road hint from vehicle sensor, HA weather, or latest trip."""
        temp_c = self.get_vehicle_outdoor_temp_c()
        snap = self._get_fallback_weather_entity_snapshot()
        is_wet = bool((snap or {}).get("is_wet"))
        source = "vehicle" if temp_c is not None else ""
        if temp_c is None and snap and _safe_float(snap.get("temp_c")) is not None:
            temp_c = float(snap["temp_c"])
            source = "weather_entity"
        if temp_c is None:
            for tr in self.storage.trips[:10]:
                tc = _safe_float(tr.get("ambientTempC"))
                if tc is not None:
                    temp_c = round(tc, 1)
                    source = "recent_trip"
                    if not is_wet and tr is self.storage.trips[0]:
                        _, p_type = self._classify_precip_factor(tr)
                        is_wet = p_type in ("rain", "heavy_rain", "snow", "heavy_snow")
                    break
        return {
            "temp_c": round(float(temp_c), 1) if temp_c is not None else None,
            "is_wet": is_wet,
            "source": source or "none",
        }

    async def async_fetch_gps_weather(self, lat: float, lon: float) -> dict[str, Any] | None:
        """Fetch live ambient temp (°C), rain/snow, and wind (speed/dir/gusts) at GPS via free Open-Meteo."""
        cache = self.storage.settings.setdefault("weather_gps_cache", {})
        if not isinstance(cache, dict):
            cache = {}
            self.storage.settings["weather_gps_cache"] = cache

        g_lat = round(float(lat) * 20.0) / 20.0
        g_lon = round(float(lon) * 20.0) / 20.0
        ckey = f"{g_lat:.2f},{g_lon:.2f}"
        now_ts = dt_util.utcnow().timestamp()
        cached = cache.get(ckey)
        if (
            isinstance(cached, dict)
            and (now_ts - float(cached.get("ts") or 0.0)) < 900.0
            and _safe_float(cached.get("temp_c")) is not None
            and "wind_speed_kmh" in cached
        ):
            return {
                "temp_c": float(cached["temp_c"]),
                "is_wet": bool(cached.get("is_wet")),
                "precip_mm": float(cached.get("precip_mm") or 0.0),
                "rain_mm": float(cached.get("rain_mm") or 0.0),
                "snow_cm": float(cached.get("snow_cm") or 0.0),
                "weather_code": int(cached.get("weather_code") or 0),
                "wind_speed_kmh": _safe_float(cached.get("wind_speed_kmh")),
                "wind_dir_deg": _safe_float(cached.get("wind_dir_deg")),
                "wind_gusts_kmh": _safe_float(cached.get("wind_gusts_kmh")),
                "source": "open_meteo_gps",
            }

        url = (
            f"{OPEN_METEO_WEATHER_URL}"
            f"?latitude={lat:.4f}&longitude={lon:.4f}"
            "&current=temperature_2m,precipitation,rain,snowfall,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m"
            "&wind_speed_unit=kmh"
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
            _LOGGER.debug("EV Cockpit (%s): Open-Meteo GPS weather fetch failed: %s", self.vehicle_name, err)
            return None

        cur = data.get("current") if isinstance(data, dict) else None
        if not isinstance(cur, dict):
            return None
        temp_c = _safe_float(cur.get("temperature_2m"))
        if temp_c is None or not (-55.0 <= temp_c <= 65.0):
            return None
        precip = max(0.0, _safe_float(cur.get("precipitation")) or 0.0)
        rain = max(0.0, _safe_float(cur.get("rain")) or 0.0)
        snow = max(0.0, _safe_float(cur.get("snowfall")) or 0.0)
        wcode = int(_safe_float(cur.get("weather_code")) or 0)
        wspd = _safe_float(cur.get("wind_speed_10m"))
        wdir = _safe_float(cur.get("wind_direction_10m"))
        wgst = _safe_float(cur.get("wind_gusts_10m"))
        is_wet = bool(precip > 0.1 or rain > 0.1 or snow > 0.02 or wcode >= 51)

        entry = {
            "ts": now_ts,
            "temp_c": round(temp_c, 1),
            "is_wet": is_wet,
            "precip_mm": round(precip, 2),
            "rain_mm": round(rain, 2),
            "snow_cm": round(snow, 2),
            "weather_code": wcode,
            "wind_speed_kmh": round(wspd, 1) if wspd is not None else None,
            "wind_dir_deg": round(wdir, 0) if wdir is not None else None,
            "wind_gusts_kmh": round(wgst, 1) if wgst is not None else None,
        }
        cache[ckey] = entry
        if len(cache) > 120:
            for old_k in list(cache.keys())[: len(cache) - 120]:
                cache.pop(old_k, None)
        return {**entry, "source": "open_meteo_gps"}

    async def _async_resolve_car_location_weather(self, pt: list[float] | None) -> dict[str, Any] | None:
        """Resolve weather at the vehicle's actual position: 1) Vehicle sensor + Open-Meteo wind/precip, 2) Open-Meteo, 3) HA weather entity."""
        car_t = self.get_vehicle_outdoor_temp_c()
        gps_w = (
            await self.async_fetch_gps_weather(float(pt[0]), float(pt[1]))
            if (isinstance(pt, (list, tuple)) and len(pt) >= 2)
            else None
        )
        if car_t is not None:
            out = dict(gps_w) if isinstance(gps_w, dict) else {}
            out["temp_c"] = car_t
            if "is_wet" not in out:
                out["is_wet"] = bool((self._get_fallback_weather_entity_snapshot() or {}).get("is_wet"))
            out["source"] = "vehicle_sensor"
            return out
        if gps_w is not None:
            return gps_w
        return self._get_fallback_weather_entity_snapshot()

    async def _async_capture_trip_start_weather(self, trip_start_ts: float, pt: list[float] | None) -> None:
        w = await self._async_resolve_car_location_weather(pt)
        if not w or self._active_trip is None:
            return
        if abs(float(self._active_trip.get("start_ts") or 0.0) - trip_start_ts) < 2.0:
            self._active_trip["start_weather"] = w

    @staticmethod
    def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        return bearing_deg(lat1, lon1, lat2, lon2)

    def _compute_trip_wind_components(
        self,
        track: list[list[float]] | None,
        wind_speed_kmh: float | None,
        wind_dir_deg: float | None,
        road_breakdown: dict[str, Any] | None = None,
    ) -> tuple[float | None, float | None]:
        """Compute distance-weighted vehicle-height headwind (+head / -tail) & crosswind (km/h) along GPS track."""
        return compute_trip_wind_components(track, wind_speed_kmh, wind_dir_deg, road_breakdown)

    @staticmethod
    def _classify_precip_factor(trip: dict[str, Any]) -> tuple[float, str]:
        return classify_precip_factor(trip)

    def _wind_efficiency_factor(
        self,
        headwind_kmh: float | None,
        crosswind_kmh: float | None,
        v_rep_kmh: float,
    ) -> float:
        f_roll_20, k_aero_20 = self._fit_segment_physics_params()
        return wind_efficiency_factor(
            headwind_kmh, crosswind_kmh, v_rep_kmh, f_roll_20, k_aero_20
        )

    def _trip_needs_weather_backfill(self, trip: dict[str, Any], force: bool = False) -> bool:
        if not isinstance(trip, dict):
            return False
        km = float(trip.get("km") or 0.0)
        ts_ms = int(trip.get("ts") or 0)
        if km < 0.4 or ts_ms <= 0:
            return False
        if force:
            return True
        if _safe_float(trip.get("ambientTempC")) is None:
            return True
        if _safe_float(trip.get("windSpeedKmh")) is None:
            return True
        return False

    def _count_trips_missing_weather(self) -> int:
        cnt = 0
        for t in self.storage.trips:
            legs = t.get("legs")
            if isinstance(legs, list) and len(legs) >= 2:
                if any(self._trip_needs_weather_backfill(lg) for lg in legs if isinstance(lg, dict)):
                    cnt += 1
            elif self._trip_needs_weather_backfill(t):
                cnt += 1
        return cnt

    def _get_trip_weather_coords(self, trip: dict[str, Any]) -> tuple[float, float] | None:
        track = trip.get("track") if isinstance(trip.get("track"), list) else []
        pts = [
            p for p in track
            if isinstance(p, (list, tuple)) and len(p) >= 2 and _safe_float(p[0]) is not None and _safe_float(p[1]) is not None
        ]
        if pts:
            mid = pts[len(pts) // 2]
            return (float(mid[0]), float(mid[1]))
        h_lat = _safe_float(getattr(self.hass.config, "latitude", None))
        h_lon = _safe_float(getattr(self.hass.config, "longitude", None))
        if h_lat is not None and h_lon is not None:
            return (float(h_lat), float(h_lon))
        return None

    async def _async_fetch_open_meteo_hourly(
        self,
        lat: float,
        lon: float,
        start_date: str,
        end_date: str,
    ) -> dict[str, dict[str, Any]]:
        """Fetch hourly temp, rain, snow, weather_code & wind (UTC) for [start_date, end_date] via Open-Meteo Archive + Forecast."""
        now_utc = dt_util.utcnow()
        today_str = now_utc.strftime("%Y-%m-%d")
        cutoff_str = (now_utc - timedelta(days=5)).strftime("%Y-%m-%d")
        eff_end = min(end_date, today_str)
        if start_date > eff_end:
            return {}

        hourly_fields = "temperature_2m,precipitation,rain,snowfall,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m"
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }

        merged: dict[str, dict[str, Any]] = {}

        async def _query(base_url: str, d_from: str, d_to: str) -> None:
            if d_from > d_to:
                return
            url = (
                f"{base_url}?latitude={lat:.4f}&longitude={lon:.4f}"
                f"&start_date={d_from}&end_date={d_to}"
                f"&hourly={hourly_fields}&wind_speed_unit=kmh&timezone=UTC"
            )
            try:
                session = async_get_clientsession(self.hass)
                async with session.get(url, headers=headers, timeout=14) as resp:
                    if resp.status != 200:
                        return
                    data = await resp.json()
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): Open-Meteo hourly fetch (%s %s..%s) failed: %s", self.vehicle_name, base_url, d_from, d_to, err)
                return

            merged.update(parse_open_meteo_hourly_payload(data))

        # Older slice -> Archive API; Recent 5-day slice -> Forecast API (up to 92 days supported)
        if start_date <= cutoff_str:
            await _query(OPEN_METEO_ARCHIVE_URL, start_date, min(eff_end, cutoff_str))
        if eff_end > cutoff_str:
            recent_start = max(start_date, (now_utc - timedelta(days=5)).strftime("%Y-%m-%d"))
            await _query(OPEN_METEO_WEATHER_URL, recent_start, eff_end)
        # Fallback: if archive returned gaps for recent 90 days, fill via forecast endpoint
        min_fc = (now_utc - timedelta(days=90)).strftime("%Y-%m-%d")
        if not merged and eff_end >= min_fc:
            await _query(OPEN_METEO_WEATHER_URL, max(start_date, min_fc), eff_end)
        return merged

    def _apply_weather_sample_to_trip(
        self,
        trip: dict[str, Any],
        sample: dict[str, Any],
        prev_sample: dict[str, Any] | None = None,
        source: str = "open_meteo_history",
    ) -> bool:
        """Apply an hourly/live weather sample (temp, rain, snow, wind & directional headwind) to a trip dict."""
        return apply_weather_sample_to_trip(trip, sample, prev_sample=prev_sample, source=source)

    async def async_backfill_trip_weather(self, force: bool = False) -> dict[str, Any]:
        """Retroactively fetch hourly Open-Meteo weather (temp, wind, rain, snow) for stored trips grouped by ~10km grid."""
        if self._weather_backfill_running:
            return {"updated": 0, "skipped": True, "reason": "already_running"}
        self._weather_backfill_running = True
        updated = 0
        checked = 0
        try:
            # Collect all flat trip/leg references needing weather
            targets: list[tuple[dict[str, Any], float, float, float]] = []
            for t in self.storage.trips:
                legs = t.get("legs")
                items = [lg for lg in legs if isinstance(lg, dict)] if (isinstance(legs, list) and len(legs) >= 2) else [t]
                for it in items:
                    if not self._trip_needs_weather_backfill(it, force=force):
                        continue
                    coords = self._get_trip_weather_coords(it) or self._get_trip_weather_coords(t)
                    ts_s = float(it.get("ts") or t.get("ts") or 0) / 1000.0
                    dur_s = max(60.0, float(it.get("duration") or 10.0) * 60.0)
                    if coords and ts_s > 0:
                        targets.append((it, coords[0], coords[1], ts_s + dur_s * 0.5))

            checked = len(targets)
            if not targets:
                return {"updated": 0, "checked": 0}

            # Group by ~10 km grid cell (0.1° lat/lon) + split into <= 30-day date chunks to minimize API calls
            groups: dict[tuple[float, float], list[tuple[dict[str, Any], float]]] = {}
            for it, lat, lon, mid_ts in targets:
                gk = (round(lat * 10.0) / 10.0, round(lon * 10.0) / 10.0)
                groups.setdefault(gk, []).append((it, mid_ts))

            req_count = 0
            for (g_lat, g_lon), items_g in groups.items():
                items_g.sort(key=lambda x: x[1])
                chunks: list[list[tuple[dict[str, Any], float]]] = []
                cur_chunk: list[tuple[dict[str, Any], float]] = []
                chunk_start_ts = 0.0
                for pair in items_g:
                    if not cur_chunk or (pair[1] - chunk_start_ts) > 28 * 86400.0:
                        cur_chunk = [pair]
                        chunk_start_ts = pair[1]
                        chunks.append(cur_chunk)
                    else:
                        cur_chunk.append(pair)

                for chunk in chunks:
                    if req_count >= 25:
                        break
                    min_dt = dt_util.utc_from_timestamp(chunk[0][1] - 3600.0)
                    max_dt = dt_util.utc_from_timestamp(chunk[-1][1] + 3600.0)
                    d_from = min_dt.strftime("%Y-%m-%d")
                    d_to = max_dt.strftime("%Y-%m-%d")
                    hourly = await self._async_fetch_open_meteo_hourly(g_lat, g_lon, d_from, d_to)
                    req_count += 1
                    if hourly:
                        for it, mid_ts in chunk:
                            h_dt = dt_util.utc_from_timestamp(mid_ts)
                            # Round to nearest UTC hour
                            if h_dt.minute >= 30:
                                h_dt = h_dt + timedelta(hours=1)
                            h_dt = h_dt.replace(minute=0, second=0, microsecond=0)
                            h_key = h_dt.strftime("%Y-%m-%dT%H:00")
                            prev_key = (h_dt - timedelta(hours=1)).strftime("%Y-%m-%dT%H:00")
                            samp = hourly.get(h_key) or hourly.get(prev_key)
                            if samp and self._apply_weather_sample_to_trip(it, samp, hourly.get(prev_key)):
                                updated += 1
                    await asyncio.sleep(0.25)

            # Propagate leg weather summary to parent merged trips
            if updated > 0:
                for t in self.storage.trips:
                    legs = t.get("legs")
                    if isinstance(legs, list) and len(legs) >= 2:
                        self._aggregate_leg_weather_onto_parent(t, legs)
                self._recompute_all_efficiency_scores()
                await self.storage.async_save()
                self.notify_listeners()

            return {"updated": updated, "checked": checked, "remaining": self._count_trips_missing_weather()}
        finally:
            self._weather_backfill_running = False

    def _aggregate_leg_weather_onto_parent(self, parent: dict[str, Any], legs: list[dict[str, Any]]) -> None:
        aggregate_leg_weather_onto_parent(parent, legs)

    async def _async_startup_weather_backfill(self) -> None:
        try:
            await asyncio.sleep(4.5)
            res = await self.async_backfill_trip_weather(force=False)
            if res.get("updated"):
                _LOGGER.info("EV Cockpit (%s): backfilled historical weather for %d trips", self.vehicle_name, res["updated"])
        except asyncio.CancelledError:
            return
        except Exception:
            _LOGGER.debug("EV Cockpit (%s): startup weather backfill skipped", self.vehicle_name, exc_info=True)
