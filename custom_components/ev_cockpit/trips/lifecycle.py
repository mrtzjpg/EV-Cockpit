"""Trip recording lifecycle, pre-ignition SoC resolution, and trip completion mixin."""
from __future__ import annotations

import asyncio
from datetime import datetime
import logging
import math
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    CONF_ACTIVE_DRIVE_REFRESH,
    CONF_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL,
    DEFAULT_ACTIVE_DRIVE_REFRESH,
    DEFAULT_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL,
    SENSOR_IGNITION,
    SENSOR_LOCATION,
    SENSOR_ODOMETER,
    SENSOR_RANGE,
    SENSOR_REFRESH,
    SENSOR_REMOTE_REFRESH,
    SENSOR_SOC,
    CALC_ENGINE_VERSION,
    VERSION,
)
from ..logic.late_trip import (
    estimate_late_trip_duration_sec,
    is_car_gps_fresh_for_trip,
    should_anchor_phone_endpoint,
    validate_phone_track_against_car,
    validate_recorder_phone_trace,
)
from ..logic.range_telemetry import (
    blend_effective_consumption,
    estimate_live_drive_consumption_kwh_100,
    estimate_range_implied_cons_kwh_100,
    evaluate_edge_seeking_refresh,
    project_live_drive_km,
)
from ..logic.sub_soc import estimate_edge_to_edge_consumption
from ..util import _parse_iso_to_dt, _safe_float

_LOGGER = logging.getLogger(__name__)


class TripLifecycleMixin:
    """Trip recording lifecycle, pre-ignition SoC resolution, and trip completion mixin."""

    def _update_parked_gps_snapshot(self, pt: list[float] | None = None) -> None:
        """Persist the latest stationary vehicle GPS coordinates before driving starts."""
        if self.is_ignition_on() or self._active_trip is not None:
            return
        cur_pt = pt if pt is not None else self.get_gps_coords()
        if not cur_pt or len(cur_pt) < 2:
            return
        s = self.storage.settings
        odo_km = self.get_odometer_km()
        prev_p_odo = _safe_float(s.get("last_parked_odo"))
        odo_jumped = prev_p_odo is not None and odo_km is not None and (odo_km - prev_p_odo) >= 0.5
        if not odo_jumped:
            s["last_parked_gps"] = [round(float(cur_pt[0]), 5), round(float(cur_pt[1]), 5)]
            s["last_parked_gps_ts"] = dt_util.now().timestamp()

    def _record_soc_sample_and_parked_snapshot(self, raw_soc: float | None) -> None:
        """Keep a short ring buffer of recent SoC updates and a persistent pre-ignition parked SoC snapshot."""
        if raw_soc is None:
            return
        now_ts = dt_util.now().timestamp()
        sub_soc = self.get_sub_soc()
        eff_sub = float(sub_soc) if sub_soc is not None else float(raw_soc)
        self._recent_soc_samples.append((now_ts, float(raw_soc), eff_sub))
        if len(self._recent_soc_samples) > 15:
            self._recent_soc_samples = self._recent_soc_samples[-15:]

        # Persist parked snapshot only while vehicle is genuinely stationary (ignition OFF, no active trip)
        if not self.is_ignition_on() and self._active_trip is None:
            odo_km = self.get_odometer_km()
            s = self.storage.settings
            prev_p_odo = _safe_float(s.get("last_parked_odo"))
            # Guard against a cloud poll where odometer already jumped BEFORE ignition flipped ON
            odo_jumped = prev_p_odo is not None and odo_km is not None and (odo_km - prev_p_odo) >= 0.5
            if not odo_jumped or self.is_charging():
                s["last_parked_soc_raw"] = round(float(raw_soc), 2)
                s["last_parked_soc_sub"] = round(eff_sub, 2)
                if odo_km is not None and odo_km > 0:
                    s["last_parked_odo"] = round(float(odo_km), 2)
                s["last_parked_ts"] = now_ts
                cur_pt = self.get_gps_coords()
                if cur_pt and len(cur_pt) >= 2:
                    s["last_parked_gps"] = [round(float(cur_pt[0]), 5), round(float(cur_pt[1]), 5)]
                    s["last_parked_gps_ts"] = now_ts

    def _resolve_pre_ignition_start_soc(self, start_km: float, now_ts: float) -> tuple[float | None, float | None]:
        """Resolve accurate trip-start SoC prioritizing last parked SoC before ignition ON, with previous trip end fallback."""
        live_raw = self.get_sensor_float(SENSOR_SOC)
        live_sub = self.get_sub_soc()
        if live_sub is None:
            live_sub = live_raw

        # 1. Check recent SoC ring buffer for a value strictly BEFORE the current cloud poll burst (> 15s ago)
        s = self.storage.settings
        pre_sub = live_sub
        pre_raw = live_raw

        p_raw = _safe_float(s.get("last_parked_soc_raw"))
        p_sub = _safe_float(s.get("last_parked_soc_sub"))
        p_odo = _safe_float(s.get("last_parked_odo"))
        p_ts = float(s.get("last_parked_ts") or 0.0)

        # If a poll burst updated SoC downward right as ignition flipped ON, prefer the pre-burst reading
        if live_raw is not None:
            for s_ts, s_raw, s_sub in reversed(self._recent_soc_samples):
                if (now_ts - s_ts) >= 15.0 and (now_ts - s_ts) <= 3600.0:
                    if s_raw > live_raw + 0.4:
                        pre_raw = s_raw
                        pre_sub = s_sub
                    break

        if (
            p_raw is not None
            and p_sub is not None
            and p_ts > 0
            and (now_ts - p_ts) <= 72 * 3600.0
            and (p_odo is None or abs(float(start_km) - p_odo) <= 1.5)
        ):
            if pre_raw is None or p_raw > pre_raw + 0.4:
                pre_raw = p_raw
                pre_sub = p_sub

        # 2. Fallback: check previous stored trip/charge socEnd when odometer didn't move and no charging occurred
        prev_soc_cand: float | None = None
        prev_ts_cand: float = 0.0
        prev_end_km_cand: float | None = None

        if self.storage.trips:
            latest_t = max(self.storage.trips, key=lambda t: self._trip_end_ts_sec(t))
            lt_end = self._trip_end_ts_sec(latest_t)
            lt_soc = _safe_float(latest_t.get("socEnd"))
            lt_km = _safe_float(latest_t.get("endKm"))
            if lt_soc is not None and 0.0 <= (now_ts - lt_end) <= 72 * 3600.0:
                prev_soc_cand = lt_soc
                prev_ts_cand = lt_end
                prev_end_km_cand = lt_km

        if self.storage.charges:
            latest_c = max(self.storage.charges, key=lambda c: self._charge_end_ts_ms(c))
            lc_end = self._charge_end_ts_ms(latest_c) / 1000.0
            lc_soc = _safe_float(latest_c.get("socEnd"))
            if lc_soc is not None and lc_end > prev_ts_cand and 0.0 <= (now_ts - lc_end) <= 72 * 3600.0:
                prev_soc_cand = lc_soc
                prev_ts_cand = lc_end
                lc_odo = _safe_float(latest_c.get("odometer"))
                prev_end_km_cand = lc_odo if (lc_odo is not None and lc_odo > 0) else None

        if prev_soc_cand is not None and prev_ts_cand > 0:
            odo_continuous = prev_end_km_cand is None or abs(float(start_km) - prev_end_km_cand) <= 2.0
            if odo_continuous:
                clim_drop = sum(
                    max(0.0, float(cs.get("socDrop") or 0.0))
                    for cs in self.storage.climate_sessions
                    if not cs.get("gridPowered") and (prev_ts_cand - 120.0) <= (float(cs.get("ts") or 0) / 1000.0) <= now_ts
                )
                gap_h = max(0.0, (now_ts - prev_ts_cand) / 3600.0)
                allowed_sb = max(0.8, min(1.0, gap_h * 0.015))
                expected_prev = max(0.0, round(prev_soc_cand - clim_drop, 2))
                if pre_sub is None or (expected_prev - pre_sub) >= allowed_sb:
                    pre_sub = expected_prev
                    pre_raw = round(expected_prev)

        return (
            round(float(pre_sub), 2) if pre_sub is not None else None,
            round(float(pre_raw), 2) if pre_raw is not None else None,
        )

    def _try_settle_recent_trip_end_soc(self, raw_soc: float | None) -> None:
        """Capture delayed post-park FordPass/cloud SoC updates (up to 15 min after parking) onto the just-finished trip."""
        if raw_soc is None or self._active_trip is not None or self.is_ignition_on() or self.is_charging():
            return
        if self._active_climate is not None and self.is_climate_active():
            return
        if not self.storage.trips:
            return
        now_ts = dt_util.now().timestamp()
        latest_t = max(self.storage.trips, key=lambda t: self._trip_end_ts_sec(t))
        if latest_t.get("socManual") or (isinstance(latest_t.get("legs"), list) and len(latest_t["legs"]) >= 2):
            return
        t_end_s = self._trip_end_ts_sec(latest_t)
        age_s = now_ts - t_end_s
        if not (0.0 <= age_s <= 15.0 * 60.0):
            return

        # Verify car hasn't moved since trip ended
        cur_odo = self.get_odometer_km()
        t_end_km = _safe_float(latest_t.get("endKm"))
        if cur_odo is not None and t_end_km is not None and abs(cur_odo - t_end_km) > 0.5:
            return

        cur_s0 = _safe_float(latest_t.get("socStart"))
        cur_s1 = _safe_float(latest_t.get("socEnd"))
        km = float(latest_t.get("km") or 0.0)
        if cur_s0 is None or cur_s1 is None or km < 0.8:
            return

        new_sub = self.get_sub_soc()
        eff_s1 = float(new_sub) if new_sub is not None else float(raw_soc)
        if eff_s1 < cur_s1 - 0.35 and cur_s0 > eff_s1:
            cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
            new_cons = (((cur_s0 - eff_s1) / 100.0) * cap / km) * 100.0
            if 6.0 <= new_cons <= 48.0:
                latest_t["socEnd"] = round(eff_s1, 1)
                latest_t["socEndRaw"] = round(float(raw_soc), 2)
                self._recalculate_single_trip_energy_from_soc(latest_t)
                rn = latest_t.setdefault("rawNodes", [])
                if isinstance(rn, list) and len(rn) < 180 and cur_odo is not None:
                    rn.append([int(round(now_ts)), round(float(cur_odo), 3), round(float(raw_soc), 2)])
                self._recompute_cost_ledger()
                self.hass.async_create_task(self.storage.async_save())

    def _start_trip(self, start_km_override: float | None = None, odometer_only: bool = False) -> None:
        if self._active_standby is not None:
            self.hass.async_create_task(self._finish_standby_session())
        now = dt_util.now()
        start_km = start_km_override if start_km_override is not None else self.get_odometer_km()
        if start_km is None:
            return
        self._sync_sub_odo_with_raw(start_km)
        start_sub_km = self.get_sub_odometer_km()
        if start_sub_km is None:
            start_sub_km = start_km
        now_ts = now.timestamp()
        start_sub_soc, start_soc_raw = self._resolve_pre_ignition_start_soc(start_km, now_ts)
        pt = self.get_gps_coords()
        init_track: list[list[float]] = []
        if odometer_only:
            p_gps = self.storage.settings.get("last_parked_gps")
            p_gps_ts = float(self.storage.settings.get("last_parked_gps_ts") or 0.0)
            if (
                isinstance(p_gps, list)
                and len(p_gps) >= 2
                and (now_ts - p_gps_ts) <= 72 * 3600.0
                and (not pt or self._haversine_meters(float(p_gps[0]), float(p_gps[1]), pt[0], pt[1]) > 120.0)
            ):
                init_track.append([round(float(p_gps[0]), 5), round(float(p_gps[1]), 5)])
        if pt:
            init_track.append(pt)

        phone_tracker, phone_mode = self._detect_active_phone_tracker(init_track[0] if init_track else pt)
        phone_init_pt = None
        phone_init_sample = None
        if phone_tracker:
            p_sample = self._get_tracker_gps_sample(phone_tracker, max_accuracy_m=100.0)
            if p_sample:
                phone_init_pt = [round(p_sample["lat"], 5), round(p_sample["lon"], 5)]
                phone_init_sample = {"lat": phone_init_pt[0], "lon": phone_init_pt[1], "ts": int(round(now_ts)), "acc": p_sample.get("acc")}

        init_nodes = (
            [{"ts": now_ts, "km": round(float(start_sub_km), 3), "soc": round(float(start_sub_soc), 2)}]
            if start_sub_soc is not None
            else []
        )
        init_raw_nodes = (
            [[int(round(now_ts)), round(float(start_km), 3), round(float(start_soc_raw), 2)]]
            if start_soc_raw is not None
            else []
        )
        self._active_trip = {
            "start_ts": now_ts,
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M"),
            "start_km": start_km,
            "start_sub_km": start_sub_km,
            "start_soc": start_sub_soc,
            "start_soc_raw": start_soc_raw,
            "nodes": init_nodes,
            "raw_nodes": init_raw_nodes,
            "track": init_track,
            "car_gps_start_updated_ts": self.get_gps_last_updated_ts(),
            "odometer_only": bool(odometer_only),
            "odo_update_count": 1,
            "last_movement_ts": now_ts,
            "arrival_report_ts": now_ts,
            "phone_tracker": phone_tracker,
            "phone_match_mode": phone_mode,
            "phone_track": [phone_init_pt] if phone_init_pt else [],
            "phone_samples": [phone_init_sample] if phone_init_sample else [],
            "phone_last_pt": phone_init_pt,
            "phone_last_ts": now.timestamp() if phone_init_pt else None,
            "phone_gps_km": 0.0,
            "phone_last_node_km": 0.0,
            "phone_max_speed_kmh": 0.0,
            "phone_road_km": {"urban": 0.0, "rural": 0.0, "motorway": 0.0},
        }
        # Snapshot car-location weather asynchronously at trip start (for accurate start temperature)
        self._active_trip["winter_tires"] = bool(self.storage.settings.get("winter_tires", False))
        init_car_t = self.get_vehicle_outdoor_temp_c()
        if init_car_t is not None:
            self._active_trip["start_weather"] = {"temp_c": init_car_t, "is_wet": False, "source": "vehicle_sensor"}
        self.hass.async_create_task(self._async_capture_trip_start_weather(float(self._active_trip["start_ts"]), pt))
        if self.driving_polling:
            self._start_drive_polling_loop()

    @property
    def active_drive_refresh(self) -> bool:
        """Whether opt-in edge-seeking active vehicle refresh during driving is enabled."""
        merged = {**(self.entry.data or {}), **(self.entry.options or {})}
        return bool(merged.get(CONF_ACTIVE_DRIVE_REFRESH, DEFAULT_ACTIVE_DRIVE_REFRESH))

    @property
    def active_drive_refresh_min_interval(self) -> int:
        """Minimum cooldown in seconds between active vehicle refreshes while driving."""
        merged = {**(self.entry.data or {}), **(self.entry.options or {})}
        try:
            raw = int(merged.get(CONF_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL, DEFAULT_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL))
        except (TypeError, ValueError):
            raw = DEFAULT_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL
        return max(90, min(600, raw))

    async def _delayed_finish_trip(self, wait_seconds: int) -> None:
        try:
            await asyncio.sleep(wait_seconds)
        except asyncio.CancelledError:
            return
        end_refresh_eid = self.sensors.get(SENSOR_REMOTE_REFRESH) or self.sensors.get(SENSOR_REFRESH)
        if self.driving_polling and self.active_drive_refresh and end_refresh_eid and not self.is_ignition_on():
            try:
                await self._control_entity(end_refresh_eid, True)
                await asyncio.sleep(20)
                targets = [e for e in (self.sensors.get(SENSOR_ODOMETER), self.sensors.get(SENSOR_SOC), self.sensors.get(SENSOR_RANGE)) if e]
                if targets:
                    await self.hass.services.async_call("homeassistant", "update_entity", {"entity_id": targets}, blocking=False)
                await asyncio.sleep(2)
            except asyncio.CancelledError:
                return
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): final trip refresh failed: %s", self.vehicle_name, err)
        await self._finish_trip()

    def _start_drive_polling_loop(self) -> None:
        self._cancel_task(self._drive_poll_task)
        self._drive_poll_task = self.hass.async_create_task(self._drive_polling_loop())

    async def _drive_polling_loop(self) -> None:
        targets = list(
            dict.fromkeys(
                eid
                for eid in (
                    self.sensors.get(SENSOR_LOCATION),
                    self.sensors.get(SENSOR_ODOMETER),
                    self.sensors.get(SENSOR_SOC),
                    self.sensors.get(SENSOR_RANGE),
                    self.sensors.get(SENSOR_IGNITION),
                )
                if eid
            )
        )
        if not targets:
            return

        local_eid = self.sensors.get(SENSOR_REFRESH)
        remote_eid = self.sensors.get(SENSOR_REMOTE_REFRESH)
        has_two_tier = bool(local_eid and remote_eid and local_eid != remote_eid)
        active_eid = remote_eid if has_two_tier else local_eid
        last_update_ts = dt_util.now().timestamp()
        last_refresh_ts = 0.0
        last_refresh_km: float | None = None
        last_refresh_soc_raw: float | None = None
        refresh_hour: list[float] = getattr(self, "_drive_refresh_ts_hour", [])
        self._drive_refresh_ts_hour = refresh_hour

        try:
            while self._active_trip is not None or self.is_ignition_on():
                sleep_s = min(int(self.driving_poll_interval), 30) if (self.active_drive_refresh and active_eid) else int(self.driving_poll_interval)
                await asyncio.sleep(max(15, sleep_s))
                if self._active_trip is None and not self.is_ignition_on():
                    break
                now_ts = dt_util.now().timestamp()
                did_active_refresh = False

                if self.active_drive_refresh and active_eid:
                    refresh_hour[:] = [ts for ts in refresh_hour if (now_ts - ts) <= 3600.0]
                    s = self.storage.settings
                    raw_km = self.get_odometer_km()
                    trip_ref = self._active_trip if isinstance(self._active_trip, dict) else {}
                    cur_km = project_live_drive_km(
                        raw_km,
                        _safe_float(trip_ref.get("start_sub_km")),
                        _safe_float(trip_ref.get("phone_gps_km")),
                    )
                    cur_sub_soc = self.get_sub_soc()
                    cur_range = self.get_range_km() if hasattr(self, "get_range_km") else None
                    last_raw = _safe_float(s.get("sub_soc_last_raw"))
                    last_soc_km = _safe_float(s.get("sub_soc_last_km_at_soc"))
                    cap_kwh = float(self.battery_capacity_kwh or 77.0)
                    range_imp = estimate_range_implied_cons_kwh_100(last_raw, cur_range, cap_kwh)
                    base_eff = blend_effective_consumption(self._get_learned_consumption_kwh_per_100km(), range_imp)
                    spd_ts = _safe_float(trip_ref.get("phone_last_speed_ts"))
                    live_spd = _safe_float(trip_ref.get("phone_last_speed_kmh")) if (spd_ts and (now_ts - spd_ts) <= 90.0) else None
                    live_wx = self._get_live_weather_conditions() if hasattr(self, "_get_live_weather_conditions") else {}
                    ambient_c = _safe_float(live_wx.get("temp_c")) if isinstance(live_wx, dict) else None
                    start_km_trip = _safe_float(trip_ref.get("start_km"))
                    trip_elapsed_km = (
                        max(0.0, cur_km - start_km_trip)
                        if (cur_km is not None and start_km_trip is not None)
                        else _safe_float(trip_ref.get("phone_gps_km"))
                    )
                    eff_cons = estimate_live_drive_consumption_kwh_100(
                        base_eff,
                        speed_kmh=live_spd,
                        ambient_temp_c=ambient_c,
                        trip_elapsed_km=trip_elapsed_km,
                    )
                    proj_sub_soc = cur_sub_soc
                    if cur_sub_soc is not None and cur_km is not None and raw_km is not None and cur_km > raw_km + 0.15:
                        proj_sub_soc = max(0.0, cur_sub_soc - ((cur_km - raw_km) * eff_cons / max(10.0, cap_kwh)))
                    should_ref, reason = evaluate_edge_seeking_refresh(
                        now_ts=now_ts,
                        current_km=cur_km,
                        last_soc_raw=last_raw,
                        current_sub_soc=proj_sub_soc,
                        last_soc_km=last_soc_km,
                        last_refresh_ts=last_refresh_ts,
                        last_refresh_km=last_refresh_km,
                        last_refresh_soc_raw=last_refresh_soc_raw,
                        refresh_timestamps_hour=refresh_hour,
                        has_native_decimals=bool(s.get("sub_soc_has_native_decimals")),
                        estimated_cons_kwh_100=eff_cons,
                        battery_capacity_kwh=cap_kwh,
                        min_refresh_interval_s=float(self.active_drive_refresh_min_interval),
                        max_refreshes_per_hour=(12 if has_two_tier else 14),
                        last_soc_change_ts=_safe_float(s.get("sub_soc_last_soc_ts")),
                        stale_cloud_fallback_s=(max(300.0, float(self.active_drive_refresh_min_interval) * 1.5) if has_two_tier else None),
                    )
                    if should_ref:
                        try:
                            _LOGGER.debug(
                                "EV Cockpit (%s): %s refresh (%s, cons=%.1f, spd=%s, temp=%s)",
                                self.vehicle_name,
                                "remote" if has_two_tier else "edge-seeking",
                                reason,
                                eff_cons,
                                live_spd,
                                ambient_c,
                            )
                            await self._control_entity(active_eid, True)
                            last_refresh_ts = now_ts
                            last_refresh_km = cur_km
                            last_refresh_soc_raw = last_raw
                            refresh_hour.append(now_ts)
                            did_active_refresh = True
                            await asyncio.sleep(22)
                            await self.hass.services.async_call("homeassistant", "update_entity", {"entity_id": targets}, blocking=False)
                            last_update_ts = dt_util.now().timestamp()
                        except asyncio.CancelledError:
                            return
                        except Exception as err:
                            _LOGGER.debug("EV Cockpit (%s): edge-seeking refresh failed: %s", self.vehicle_name, err)

                if not did_active_refresh and (now_ts - last_update_ts) >= max(30, int(self.driving_poll_interval) - 2):
                    try:
                        if has_two_tier and local_eid:
                            await self._control_entity(local_eid, True)
                            await asyncio.sleep(3)
                        await self.hass.services.async_call(
                            "homeassistant",
                            "update_entity",
                            {"entity_id": targets},
                            blocking=False,
                        )
                        last_update_ts = dt_util.now().timestamp()
                    except Exception:
                        pass
                self._on_location_change()
        except asyncio.CancelledError:
            return

    async def _async_recover_late_trip_trace(
        self,
        trip: dict[str, Any],
        odo_delta_km: float,
        arrival_ts: float,
    ) -> tuple[list[float] | None, list[float] | None, dict[str, Any] | None]:
        """Look back up to 25 min in HA Recorder to recover delayed trip endpoints and phone trace."""
        loc_eid = self.sensors.get(SENSOR_LOCATION, "")
        phone_eids = list(dict.fromkeys(
            eid for eid in (trip.get("phone_tracker"), *(self.phone_trackers or ())) if eid
        ))
        query_eids = [eid for eid in (loc_eid, *phone_eids) if eid]
        if not query_eids:
            return (None, None, None)

        end_dt = dt_util.utc_from_timestamp(arrival_ts + 120.0)
        start_dt = dt_util.utc_from_timestamp(arrival_ts - 25.0 * 60.0)
        states_map = await self._fetch_recorder_states_window(query_eids, start_dt, end_dt)

        def _extract_gps_pts(eid: str) -> list[dict[str, Any]]:
            out: list[dict[str, Any]] = []
            for st in states_map.get(eid, []) or []:
                attrs = dict(st.get("attributes") or {}) if isinstance(st, dict) else dict(getattr(st, "attributes", None) or {})
                lat = _safe_float(attrs.get("latitude"))
                lon = _safe_float(attrs.get("longitude"))
                if lat is None or lon is None:
                    continue
                dt_obj = getattr(st, "last_changed", None) or getattr(st, "last_updated", None)
                ts_val: float | None = dt_obj.timestamp() if isinstance(dt_obj, datetime) else None
                if ts_val is None and isinstance(st, dict):
                    raw_t = st.get("ts")
                    ts_val = float(raw_t) if raw_t is not None else None
                    if ts_val is None:
                        p_dt = _parse_iso_to_dt(st.get("last_changed") or st.get("last_updated"))
                        ts_val = p_dt.timestamp() if p_dt else None
                if ts_val is None:
                    continue
                out.append({"lat": lat, "lon": lon, "ts": ts_val, "acc": _safe_float(attrs.get("gps_accuracy"))})
            out.sort(key=lambda x: x["ts"])
            return out

        car_track = list(trip.get("track") or [])
        car_start_pt = car_track[0] if car_track else None
        car_end_pt = car_track[-1] if car_track else None
        if loc_eid:
            loc_hist = _extract_gps_pts(loc_eid)
            if loc_hist:
                if car_start_pt is None:
                    car_start_pt = [round(loc_hist[0]["lat"], 5), round(loc_hist[0]["lon"], 5)]
                car_end_pt = [round(loc_hist[-1]["lat"], 5), round(loc_hist[-1]["lon"], 5)]

        best_phone: dict[str, Any] | None = None
        for peid in phone_eids:
            p_samples = _extract_gps_pts(peid)
            cand = validate_recorder_phone_trace(
                p_samples,
                vehicle_start_pt=car_start_pt,
                vehicle_end_pt=car_end_pt,
                odo_delta_km=odo_delta_km,
                arrival_ts=arrival_ts,
                lookback_sec=1500.0,
            )
            if cand and (best_phone is None or len(cand["track"]) > len(best_phone["track"])):
                best_phone = cand

        return (car_start_pt, car_end_pt, best_phone)

    async def _finish_trip(self) -> None:
        self._cancel_task(self._drive_poll_task)
        self._drive_poll_task = None
        trip = self._active_trip
        self._active_trip = None
        if self.storage.settings.get("active_trip") is not None:
            self.storage.settings["active_trip"] = None
            await self.storage.async_save()
        if not trip:
            return

        end_km = self.get_odometer_km()
        if end_km is None:
            return
        start_raw_km = float(trip["start_km"])
        raw_odo_delta = max(0.0, float(end_km) - start_raw_km)

        now_ts = dt_util.now().timestamp()
        is_odo_only = bool(trip.get("odometer_only"))
        odo_updates = int(trip.get("odo_update_count") or 1)
        eff_start_ts = float(trip["start_ts"])
        eff_end_ts = float(trip.get("last_movement_ts") or now_ts) if is_odo_only else now_ts
        duration_estimated = False

        # Finalize vehicle GPS track
        pt = self.get_gps_coords()
        car_track: list[list[float]] = list(trip.get("track") or [])
        if pt and (not car_track or abs(car_track[-1][0] - pt[0]) > 0.0001 or abs(car_track[-1][1] - pt[1]) > 0.0001):
            car_track.append(pt)

        # Evaluate Hybrid Smartphone GPS track (OSRM Map-Matching -> fallback selective gap bridging)
        phone_track: list[list[float]] = list(trip.get("phone_track") or [])
        phone_samples: list[dict[str, Any]] = list(trip.get("phone_samples") or [])
        phone_gps_km = float(trip.get("phone_gps_km") or 0.0)
        phone_tracker_used = str(trip.get("phone_tracker") or "")

        if is_odo_only and odo_updates == 1 and raw_odo_delta >= 0.4:
            arrival_ts = float(trip.get("arrival_report_ts") or eff_start_ts)
            rec_start_pt, rec_end_pt, rec_phone = await self._async_recover_late_trip_trace(
                trip, raw_odo_delta, arrival_ts
            )
            if rec_start_pt and (not car_track or self._haversine_meters(car_track[0][0], car_track[0][1], rec_start_pt[0], rec_start_pt[1]) > 120.0):
                car_track.insert(0, rec_start_pt)
            if rec_end_pt and (not car_track or self._haversine_meters(car_track[-1][0], car_track[-1][1], rec_end_pt[0], rec_end_pt[1]) > 120.0):
                car_track.append(rec_end_pt)
            if rec_phone:
                phone_track = rec_phone["track"]
                phone_gps_km = float(rec_phone["distance_km"])
                phone_tracker_used = phone_tracker_used or "recorder_phone"
                eff_start_ts = float(rec_phone["start_ts"])
                eff_end_ts = float(rec_phone["end_ts"])
            else:
                prev_end_s = max(
                    [0.0]
                    + [self._trip_end_ts_sec(t) for t in self.storage.trips]
                    + [self._charge_end_ts_ms(c) / 1000.0 for c in self.storage.charges]
                )
                max_gap = max(120.0, arrival_ts - prev_end_s) if prev_end_s > 0 else None
                est_s = estimate_late_trip_duration_sec(raw_odo_delta, max_gap_sec=max_gap)
                eff_end_ts = arrival_ts
                eff_start_ts = arrival_ts - est_s
                duration_estimated = True
        bridged_gaps = 0
        map_matched = False
        matched_road_segs: list[list[Any]] = []
        matched_road_breakdown: dict[str, float] | None = None
        phone_valid = False
        car_gps_end_ts = self.get_gps_last_updated_ts()
        car_end_fresh = is_car_gps_fresh_for_trip(
            car_gps_end_ts, eff_start_ts, car_track[0] if car_track else None, pt, raw_odo_delta
        )
        car_start_ts_val = _safe_float(trip.get("car_gps_start_updated_ts"))
        last_parked_ts = float(self.storage.settings.get("last_parked_gps_ts") or 0.0)
        car_start_fresh = bool(
            car_track
            and (car_start_ts_val is None or (eff_start_ts - car_start_ts_val) <= 3600.0)
            and (car_start_ts_val is None or car_start_ts_val >= last_parked_ts - 60.0)
        )
        if phone_tracker_used and len(phone_track) >= 4 and phone_gps_km >= 0.35:
            # Anchor missing start/end ONLY when vehicle GPS is fresh AND genuinely closes an odometer gap
            if car_track:
                start_gap_m = self._haversine_meters(car_track[0][0], car_track[0][1], phone_track[0][0], phone_track[0][1])
                if should_anchor_phone_endpoint(phone_gps_km, raw_odo_delta, start_gap_m, car_pt_is_fresh=car_start_fresh):
                    phone_track.insert(0, car_track[0])
                    if phone_samples:
                        phone_samples.insert(0, {"lat": car_track[0][0], "lon": car_track[0][1], "ts": int(round(float(trip["start_ts"]))), "acc": 35.0})
                    phone_gps_km += start_gap_m / 1000.0
                end_gap_m_pre = self._haversine_meters(car_track[-1][0], car_track[-1][1], phone_track[-1][0], phone_track[-1][1])
                if should_anchor_phone_endpoint(phone_gps_km, raw_odo_delta, end_gap_m_pre, car_pt_is_fresh=car_end_fresh):
                    phone_track.append(car_track[-1])
                    if phone_samples:
                        phone_samples.append({"lat": car_track[-1][0], "lon": car_track[-1][1], "ts": int(round(dt_util.now().timestamp())), "acc": 35.0})
                    phone_gps_km += end_gap_m_pre / 1000.0

            # Primary: OSRM HMM Map Matching snaps GPS waypoints onto real roads & extracts exact OSM road classes
            match_res = None
            if self.osrm_map_matching and len(phone_samples) >= 4:
                match_res = await self._async_map_match_track_osrm(phone_samples, phone_gps_km, raw_odo_delta)

            if match_res:
                cand_track = match_res["track"]
                repaired_phone_km = float(match_res["distance_km"])
                gap_cnt = 0
                is_matched_cand = True
            else:
                # Fallback: selectively bridge ONLY transmission/tunnel gaps (> 800 m) via OSRM
                cand_track, extra_gap_km, gap_cnt = await self._async_bridge_track_gaps_osrm(
                    phone_track, gap_threshold_m=800.0, max_gaps=8
                )
                repaired_phone_km = phone_gps_km + extra_gap_km
                is_matched_cand = False

            # Verify phone didn't stay home (never reject valid phone tracks due to stale underground-garage car GPS)
            phone_valid = validate_phone_track_against_car(
                repaired_phone_km,
                raw_odo_delta,
                cand_track[-1] if cand_track else None,
                pt,
                car_end_is_fresh=car_end_fresh,
            )

            if phone_valid:
                phone_track = cand_track
                phone_gps_km = round(repaired_phone_km, 4)
                bridged_gaps = gap_cnt
                map_matched = is_matched_cand
                if is_matched_cand and match_res:
                    matched_road_segs = match_res.get("road_segments") or []
                    matched_road_breakdown = match_res.get("road_breakdown")

        # Choose final track & distance candidate (Hybrid Phone GPS -> Fallback Car GPS + OSRM)
        gps_source = "vehicle_gps"
        dist_source = "odometer"
        candidate_dist_km: float | None = None
        if phone_valid:
            final_track = self._simplify_track_dp(phone_track, max_points=300, max_segment_m=950.0)
            gps_source = "phone_hybrid"
            candidate_dist_km = phone_gps_km
            dist_source = "phone_gps_matched" if map_matched else ("phone_gps_bridged" if bridged_gaps > 0 else "phone_gps")
            if final_track:
                self.storage.settings["last_parked_gps"] = [round(float(final_track[-1][0]), 5), round(float(final_track[-1][1]), 5)]
                self.storage.settings["last_parked_gps_ts"] = now_ts
        else:
            # Even for dense Car GPS tracks (e.g. external OBD2/Freematics tracker), selectively bridge isolated gaps
            if len(car_track) >= 10:
                bridged_car_track, _, car_gap_cnt = await self._async_bridge_track_gaps_osrm(
                    car_track, gap_threshold_m=1200.0, max_gaps=6
                )
                if car_gap_cnt > 0:
                    car_track = bridged_car_track
                    bridged_gaps = car_gap_cnt
            final_track = self._simplify_track_dp(car_track, max_points=280, max_segment_m=950.0)
            if self.sub_odometer_enabled and len(final_track) >= 2:
                osrm_km = await self._async_osrm_best_distance_km(final_track, target_odo_delta_km=raw_odo_delta)
                if osrm_km is not None:
                    candidate_dist_km = osrm_km
                    dist_source = "osrm"

        # Calibrate distance with Sub-Odometer (~100-250 m accuracy, zero long-term drift)
        has_native_odo_dec = bool(self.storage.settings.get("sub_odo_has_native_decimals")) or abs(end_km - round(end_km)) > 0.02
        start_sub_km = _safe_float(trip.get("start_sub_km"))
        if self.sub_odometer_enabled:
            dist, end_sub_km, cal_mode = self._calibrate_trip_distance_with_odometer(
                start_raw_km,
                float(end_km),
                start_sub_km,
                candidate_dist_km,
                has_native_decimals=has_native_odo_dec,
            )
            if cal_mode == "odometer_fallback":
                dist_source = "odometer"
            elif cal_mode == "odometer_exact":
                dist_source = "odometer_exact"
            self.storage.settings["sub_odo_km"] = end_sub_km
            self.storage.settings["sub_odo_last_raw"] = round(float(end_km), 3)
        else:
            dist = round(raw_odo_delta, 1)
            end_sub_km = round(float(end_km), 3)
            dist_source = "odometer"

        if dist < 0.4:
            return

        eff_start_km = round(float(start_sub_km if (self.sub_odometer_enabled and start_sub_km is not None) else start_raw_km), 2)
        eff_end_km = round(float(end_sub_km if self.sub_odometer_enabled else end_km), 2)

        now_ts = dt_util.now().timestamp()
        self._update_sub_soc_from_odometer(eff_end_km, now_ts)
        raw_end_soc = self.get_sensor_float(SENSOR_SOC)
        if raw_end_soc is not None:
            self._update_sub_soc_from_soc(raw_end_soc, now_ts)

        end_soc = self.get_sub_soc()
        if end_soc is None:
            end_soc = raw_end_soc
        start_soc = trip.get("start_soc")
        learned_cons = self._get_learned_consumption_kwh_per_100km()

        used_kwh = 0.0
        consumption = 0.0
        if start_soc is not None and end_soc is not None and start_soc > end_soc:
            cand_kwh = (start_soc - end_soc) / 100.0 * self.battery_capacity_kwh
            raw_cons = (cand_kwh / dist) * 100.0
            if 6.0 <= raw_cons <= 55.0:
                used_kwh = round(cand_kwh, 2)
                consumption = round(raw_cons, 1)

        if consumption <= 0.0 and dist >= 0.4:
            consumption = round(learned_cons, 1)
            used_kwh = round((dist * consumption) / 100.0, 2)

        nodes: list[dict[str, float]] = list(trip.get("nodes") or [])
        if end_soc is not None:
            if not nodes or eff_end_km > nodes[-1]["km"] + 0.05:
                nodes.append({"ts": now_ts, "km": round(float(eff_end_km), 3), "soc": round(float(end_soc), 2)})
            else:
                nodes[-1]["soc"] = round(float(end_soc), 2)
                nodes[-1]["ts"] = now_ts

        raw_nodes: list[list[float]] = list(trip.get("raw_nodes") or [])
        if raw_end_soc is not None:
            end_raw_pt = [int(round(now_ts)), round(float(end_km), 3), round(float(raw_end_soc), 2)]
            if not raw_nodes or end_raw_pt[1] > raw_nodes[-1][1] + 0.05 or abs(end_raw_pt[2] - raw_nodes[-1][2]) >= 0.05:
                if len(raw_nodes) < 180:
                    raw_nodes.append(end_raw_pt)

        if not self.storage.settings.get("sub_soc_has_native_decimals"):
            e2e = estimate_edge_to_edge_consumption(raw_nodes, dist, float(self.battery_capacity_kwh or 77.0))
            if e2e is not None:
                consumption, used_kwh = e2e

        dur_min = max(1, round((eff_end_ts - eff_start_ts) / 60.0))
        avg_spd_kmh = round(dist / (dur_min / 60.0), 1) if dur_min > 0 else None

        elev_data = (
            await self._async_fetch_elevation_profile(final_track, dist, consumption, avg_speed_kmh=avg_spd_kmh)
            if len(final_track) >= 2
            else None
        )
        start_dt = dt_util.as_local(dt_util.utc_from_timestamp(eff_start_ts))
        profile = self._build_trip_profile_from_nodes(
            nodes,
            eff_start_ts,
            float(eff_start_km),
            float(start_soc) if start_soc is not None else None,
            total_km=dist,
            end_ts=eff_end_ts,
            end_soc=float(end_soc) if end_soc is not None else None,
            trip_cons=consumption,
            elevation_profile=elev_data.get("elevationProfile") if isinstance(elev_data, dict) else None,
        )

        record: dict[str, Any] = {
            "id": str(int(eff_start_ts * 1000)),
            "date": start_dt.strftime("%Y-%m-%d"),
            "time": start_dt.strftime("%H:%M"),
            "ts": int(eff_start_ts * 1000),
            "km": dist,
            "startKm": eff_start_km,
            "endKm": eff_end_km,
            "kwh": used_kwh,
            "consumption": consumption,
            "duration": dur_min,
            "durationEstimated": duration_estimated,
            "socStart": round(start_soc, 1) if start_soc is not None else None,
            "socEnd": round(end_soc, 1) if end_soc is not None else None,
            "socStartRaw": round(float(trip["start_soc_raw"]), 2) if trip.get("start_soc_raw") is not None else None,
            "socEndRaw": round(float(raw_end_soc), 2) if raw_end_soc is not None else None,
            "from": "",
            "to": f"Fahrt ({dist:.1f} km)",
            "track": final_track,
            "gpsSource": gps_source,
            "distanceSource": dist_source,
            "bridgedGaps": bridged_gaps,
            "mapMatched": map_matched,
            "subSocApplied": True,
            "calcVersion": CALC_ENGINE_VERSION,
            "dataVersion": VERSION,
        }
        if avg_spd_kmh is not None and 1.0 <= avg_spd_kmh <= 250.0:
            record["avgSpeedKmh"] = avg_spd_kmh
        if phone_valid:
            max_spd = float(trip.get("phone_max_speed_kmh") or 0.0)
            if 5.0 <= max_spd <= 250.0:
                record["maxSpeedKmh"] = round(max_spd, 1)
            if matched_road_segs:
                record["roadSegments"] = matched_road_segs
            if matched_road_breakdown:
                mb_tot = sum(float(v or 0.0) for v in matched_road_breakdown.values())
                if mb_tot > 0.1:
                    sc_mb = dist / mb_tot
                    record["roadClassBreakdown"] = {
                        "urban": round(float(matched_road_breakdown.get("urban") or 0.0) * sc_mb, 2),
                        "rural": round(float(matched_road_breakdown.get("rural") or 0.0) * sc_mb, 2),
                        "motorway": round(float(matched_road_breakdown.get("motorway") or 0.0) * sc_mb, 2),
                    }
            if "roadClassBreakdown" not in record:
                rc_raw = trip.get("phone_road_km") or {}
                rc_tot = float(rc_raw.get("urban") or 0.0) + float(rc_raw.get("rural") or 0.0) + float(rc_raw.get("motorway") or 0.0)
                if rc_tot > 0.1:
                    sc_rc = dist / rc_tot
                    record["roadClassBreakdown"] = {
                        "urban": round(float(rc_raw.get("urban") or 0.0) * sc_rc, 2),
                        "rural": round(float(rc_raw.get("rural") or 0.0) * sc_rc, 2),
                        "motorway": round(float(rc_raw.get("motorway") or 0.0) * sc_rc, 2),
                    }
        if "roadClassBreakdown" not in record:
            record["roadClassBreakdown"] = self._estimate_road_class_breakdown(record)
        if len(raw_nodes) >= 2:
            record["rawNodes"] = raw_nodes[:180]
        if len(profile) >= 2:
            record["profile"] = profile
        if elev_data:
            record.update(elev_data)

        # Resolve car-location weather (temp, wind, rain, snow averaged across start & end GPS)
        start_w = trip.get("start_weather") if isinstance(trip.get("start_weather"), dict) else None
        end_pt = final_track[-1] if final_track else pt
        end_w = await self._async_resolve_car_location_weather(end_pt)
        w_list = [w for w in (start_w, end_w) if isinstance(w, dict) and _safe_float(w.get("temp_c")) is not None]
        if w_list:
            avg_temp = round(sum(float(w["temp_c"]) for w in w_list) / len(w_list), 1)
            max_prec = round(max((float(w.get("precip_mm") or 0.0) for w in w_list), default=0.0), 2)
            max_rain = round(max((float(w.get("rain_mm") or 0.0) for w in w_list), default=0.0), 2)
            max_snow = round(max((float(w.get("snow_cm") or 0.0) for w in w_list), default=0.0), 2)
            wspds = [float(w["wind_speed_kmh"]) for w in w_list if _safe_float(w.get("wind_speed_kmh")) is not None]
            wdirs = [float(w["wind_dir_deg"]) for w in w_list if _safe_float(w.get("wind_dir_deg")) is not None]
            wgsts = [float(w["wind_gusts_kmh"]) for w in w_list if _safe_float(w.get("wind_gusts_kmh")) is not None]
            wcode = max((int(w.get("weather_code") or 0) for w in w_list), default=0)
            avg_wdir = None
            if wdirs:
                sx = sum(math.cos(math.radians(d)) for d in wdirs)
                sy = sum(math.sin(math.radians(d)) for d in wdirs)
                avg_wdir = round((math.degrees(math.atan2(sy, sx)) + 360.0) % 360.0, 0)
            combined_sample = {
                "temp_c": avg_temp,
                "precip_mm": max_prec,
                "rain_mm": max_rain,
                "snow_cm": max_snow,
                "weather_code": wcode,
                "wind_speed_kmh": round(sum(wspds) / len(wspds), 1) if wspds else None,
                "wind_dir_deg": avg_wdir,
                "wind_gusts_kmh": round(max(wgsts), 1) if wgsts else None,
            }
            src_w = str((start_w or {}).get("source") or (end_w or {}).get("source") or "open_meteo_gps")
            self._apply_weather_sample_to_trip(record, combined_sample, None, source=src_w)
            if any(bool(w.get("is_wet")) for w in w_list):
                record["isWet"] = True
        record["winterTires"] = bool(
            trip.get("winter_tires")
            if trip.get("winter_tires") is not None
            else self.storage.settings.get("winter_tires", False)
        )

        # Summarize online smartphone driving-style kinematics (if recorded)
        if phone_valid:
            acc_n = int(trip.get("kin_accel_n") or 0)
            flow_n = int(trip.get("kin_flow_n") or 0)
            mw_km_k = float(trip.get("kin_mw_km") or 0.0)
            mw_spd_k = (float(trip.get("kin_mw_spd_km") or 0.0) / mw_km_k) if mw_km_k >= 0.8 else None
            if acc_n >= 6 or flow_n >= 6 or mw_spd_k is not None:
                harsh_cnt = int(trip.get("kin_harsh_acc") or 0) + int(trip.get("kin_harsh_brk") or 0)
                harsh_ratio = (harsh_cnt / float(max(1, acc_n))) if acc_n >= 6 else 0.0
                avg_dv = (float(trip.get("kin_flow_dv") or 0.0) / float(flow_n)) if flow_n >= 6 else 4.0
                _, v_cap_now = self._compute_optimal_cruise_speed()
                # Style score (1-100): smooth speed + gentle regen/accel + motorway <= v_cap
                pen_smooth = min(30.0, max(0.0, (avg_dv - 3.5) * 3.0))
                pen_harsh = min(35.0, harsh_ratio * 220.0)
                pen_mw = (
                    min(35.0, max(0.0, (mw_spd_k - float(v_cap_now)) * 1.4))
                    if (mw_spd_k is not None and mw_spd_k > float(v_cap_now))
                    else 0.0
                )
                st_score = max(1, min(100, int(round(100.0 - pen_smooth - pen_harsh - pen_mw))))
                dm_out: dict[str, Any] = {
                    "harshRatio": round(harsh_ratio, 3),
                    "smoothnessAvgDv": round(avg_dv, 1),
                    "styleScore": st_score,
                }
                if mw_spd_k is not None:
                    dm_out["motorwayAvgSpeedKmh"] = round(mw_spd_k, 1)
                f120_km = float(trip.get("kin_fast120_km") or 0.0)
                if f120_km >= 0.4:
                    dm_out["fast120Km"] = round(f120_km, 2)
                    dm_out["fast120AvgSpeedKmh"] = round(float(trip.get("kin_fast120_spd_km") or 0.0) / f120_km, 1)
                    dm_out["fast120V2Avg"] = round(float(trip.get("kin_fast120_v2_km") or 0.0) / f120_km, 1)
                    dm_out["fast120Sec"] = round(float(trip.get("kin_fast120_sec") or 0.0), 1)
                record["drivingMetrics"] = dm_out

        await self.storage.async_add_trip(record)
        await self._try_auto_merge_with_previous_trip(record)
        await self.async_recompute_cost_ledger()
        self.schedule_trip_name_refresh(force=False)
        if self.friends_enabled:
            self.hass.async_create_task(self.async_publish_friend_stats(force=False))
        if not self.is_ignition_on() and not self.is_charging():
            self._start_standby_session()
