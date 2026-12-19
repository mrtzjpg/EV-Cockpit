"""Low-battery climate guard, climate session tracking, and standby session mixin."""
from __future__ import annotations

import asyncio
import logging
from typing import Any


from homeassistant.core import Event, callback
from homeassistant.util import dt as dt_util

from ..const import (
    SENSOR_CLIMATE,
    SENSOR_DEFROST_FRONT,
    SENSOR_DEFROST_REAR,
    SENSOR_SEAT_LEFT,
    SENSOR_SEAT_RIGHT,
    SENSOR_SOC,
)
from ..logic.climate_guard import (
    select_active_entities_to_turn_off,
)
from ..logic.climate_scheduler import (
    compute_climate_soc_settlement,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class ClimateSessionMixin:
    """Low-battery climate guard, climate session tracking, and standby session mixin."""

    async def _enforce_low_battery_climate_guard(self) -> None:
        changed = False
        had_ev_cockpit_climate = bool(
            self.storage.settings.get("camping_mode") or self.storage.settings.get("climate_timer_active")
        )
        if self.storage.settings.get("camping_mode"):
            await self.async_set_camping_mode(False)
            changed = True
        if self.storage.settings.get("climate_timer_active"):
            await self.storage.async_set_setting("climate_timer_active", False)
            changed = True

        climate_states: dict[str, str] = {}
        for key in (SENSOR_CLIMATE, SENSOR_DEFROST_FRONT, SENSOR_DEFROST_REAR):
            eid = self.sensors.get(key)
            if eid:
                st = self.hass.states.get(eid)
                climate_states[eid] = str(st.state if st else "")

        seat_states: dict[str, str] = {}
        for key in (SENSOR_SEAT_LEFT, SENSOR_SEAT_RIGHT):
            eid = self.sensors.get(key)
            if eid and eid.startswith(("select.", "input_select.")):
                st = self.hass.states.get(eid)
                seat_states[eid] = str(st.state if st else "")

        climate_to_off, seats_to_off = select_active_entities_to_turn_off(
            climate_states,
            seat_states,
            include_vehicle_controls=self.low_battery_climate_guard or had_ev_cockpit_climate,
        )
        for eid in climate_to_off:
            await self._control_entity(eid, False)
        for eid in seats_to_off:
            try:
                await self.hass.services.async_call(
                    eid.split(".", 1)[0], "select_option", {"entity_id": eid, "option": "off"}, blocking=False
                )
            except Exception:
                pass
        if changed:
            self.notify_listeners()

    @callback
    def _handle_climate_service_call(self, event: Event) -> None:
        """Detect manual HA/UI start or stop commands targeting the vehicle's climate entity."""
        clim_eid = self.sensors.get(SENSOR_CLIMATE)
        if not clim_eid:
            return
        data = event.data or {}
        svc_data = data.get("service_data") or {}
        raw_targets = svc_data.get("entity_id")
        targets = (
            [str(x) for x in raw_targets]
            if isinstance(raw_targets, (list, tuple, set))
            else ([str(raw_targets)] if raw_targets else [])
        )
        if clim_eid not in targets:
            return

        service = str(data.get("service") or "").strip().lower()
        if service in ("turn_off",):
            self._climate_cmd_started_ts = 0.0
            if float(self.storage.settings.get("climate_run_until_ts") or 0.0) > 0.0:
                self.hass.async_create_task(self.storage.async_set_setting("climate_run_until_ts", 0.0))
                self._climate_runtime_last_cmd_ts = 0.0
            return
        if service == "set_hvac_mode":
            mode = str(svc_data.get("hvac_mode") or "").strip().lower()
            if mode == "off":
                self._climate_cmd_started_ts = 0.0
                if float(self.storage.settings.get("climate_run_until_ts") or 0.0) > 0.0:
                    self.hass.async_create_task(self.storage.async_set_setting("climate_run_until_ts", 0.0))
                    self._climate_runtime_last_cmd_ts = 0.0
            elif mode:
                self._on_climate_command_started()
            return
        if service in ("turn_on", "press"):
            self._on_climate_command_started()
        elif service == "toggle":
            if self.is_climate_active():
                self._climate_cmd_started_ts = 0.0
            else:
                self._on_climate_command_started()

    def _on_climate_command_started(self) -> None:
        """Immediately anchor a climate session and send live notify when climate start is triggered."""
        now_ts = dt_util.now().timestamp()
        self._climate_cmd_started_ts = now_ts
        self._cancel_task(self._climate_close_task)
        self._climate_close_task = None
        if self._active_climate is None:
            self._start_climate_session(command_started=True)
        else:
            self._active_climate["command_started"] = True
            self._update_active_climate_flags()
        if self.live_climate_notify and self.notify_service:
            self.hass.async_create_task(
                self._async_update_live_climate_notification(force=not self._live_climate_notify_active)
            )
        # Re-check after command grace expires in case cloud switch stays off or bounces
        self._climate_close_task = self.hass.async_create_task(self._delayed_finish_climate(180))

    def _on_climate_change(self) -> None:
        active = self.is_climate_active()
        if active:
            self._cancel_task(self._climate_close_task)
            self._climate_close_task = None
            if self._active_climate is None:
                self._start_climate_session()
            else:
                self._update_active_climate_flags()
            if self.live_climate_notify and self.notify_service:
                self.hass.async_create_task(
                    self._async_update_live_climate_notification(force=not self._live_climate_notify_active)
                )
        else:
            if self._active_climate is not None:
                now_ts = dt_util.now().timestamp()
                age_s = now_ts - float(self._active_climate.get("start_ts") or now_ts)
                debounce_s = 180 if (self._active_climate.get("command_started") or age_s < 180.0) else 60
                self._cancel_task(self._climate_close_task)
                self._climate_close_task = self.hass.async_create_task(self._delayed_finish_climate(debounce_s))
            elif not self.storage.settings.get("camping_mode") and self._live_climate_notify_active:
                self.hass.async_create_task(self._async_clear_live_climate_notification())

    def _start_climate_session(self, command_started: bool = False) -> None:
        # Avoid starting stationary preconditioning tracking if a trip is already moving
        if self._active_trip is not None:
            trip_start_km = _safe_float(self._active_trip.get("start_km"))
            cur_odo = self.get_odometer_km()
            if trip_start_km is not None and cur_odo is not None and (cur_odo - trip_start_km) >= 0.3:
                return
        now = dt_util.now()
        raw_soc = self.get_sensor_float(SENSOR_SOC)
        odo_km = self.get_odometer_km()
        self._active_climate = {
            "start_ts": now.timestamp(),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M"),
            "start_soc": raw_soc,
            "min_soc": raw_soc,
            "last_stationary_soc": raw_soc,
            "start_odo": odo_km,
            "was_charging": self.is_charging(),
            "plugged": self.is_plugged(),
            "command_started": bool(command_started),
            "defrost_used": self._is_comfort_entity_active(SENSOR_DEFROST_FRONT) or self._is_comfort_entity_active(SENSOR_DEFROST_REAR),
            "seats_used": self._is_comfort_entity_active(SENSOR_SEAT_LEFT) or self._is_comfort_entity_active(SENSOR_SEAT_RIGHT),
        }

    def _update_active_climate_flags(self) -> None:
        if self._active_climate is None:
            return
        if self._is_comfort_entity_active(SENSOR_DEFROST_FRONT) or self._is_comfort_entity_active(SENSOR_DEFROST_REAR):
            self._active_climate["defrost_used"] = True
        if self._is_comfort_entity_active(SENSOR_SEAT_LEFT) or self._is_comfort_entity_active(SENSOR_SEAT_RIGHT):
            self._active_climate["seats_used"] = True
        if self.is_charging():
            self._active_climate["was_charging"] = True
        if self.is_plugged():
            self._active_climate["plugged"] = True

    def _update_active_climate_soc(self, raw_soc: float | None) -> None:
        if self._active_climate is None or raw_soc is None:
            return
        if self._active_climate.get("start_soc") is None:
            self._active_climate["start_soc"] = raw_soc
            self._active_climate["min_soc"] = raw_soc
            self._active_climate["last_stationary_soc"] = raw_soc
            return
        start_soc = float(self._active_climate["start_soc"])
        if raw_soc > start_soc + 0.5 or self.is_charging():
            self._active_climate["was_charging"] = True
        cur_min = _safe_float(self._active_climate.get("min_soc"))
        if cur_min is None or raw_soc < cur_min:
            self._active_climate["min_soc"] = raw_soc
        # Update last_stationary_soc only while vehicle hasn't moved
        c_start_odo = _safe_float(self._active_climate.get("start_odo"))
        cur_odo = self.get_odometer_km()
        if c_start_odo is None or cur_odo is None or (cur_odo - c_start_odo) < 0.3:
            self._active_climate["last_stationary_soc"] = raw_soc

    async def _delayed_finish_climate(self, wait_seconds: int) -> None:
        try:
            await asyncio.sleep(wait_seconds)
        except asyncio.CancelledError:
            return
        if self.is_climate_active():
            return
        await self._finish_climate_session(use_stationary_soc=False)

    async def _finish_climate_session(self, use_stationary_soc: bool = False) -> None:
        sess = self._active_climate
        self._active_climate = None
        if self.storage.settings.get("active_climate") is not None:
            self.storage.settings["active_climate"] = None
            await self.storage.async_save()
        if not sess:
            return

        now_ts = dt_util.now().timestamp()
        start_ts = float(sess.get("start_ts") or now_ts)
        dur_s = max(0.0, now_ts - start_ts)
        dur_min = max(1, round(dur_s / 60.0))

        start_soc = _safe_float(sess.get("start_soc"))
        cur_soc = self.get_sensor_float(SENSOR_SOC)
        stat_soc = _safe_float(sess.get("last_stationary_soc"))
        min_soc = _safe_float(sess.get("min_soc"))
        end_soc = stat_soc if (use_stationary_soc and stat_soc is not None) else (cur_soc if cur_soc is not None else stat_soc)

        was_charging = bool(sess.get("was_charging") or self.is_charging())
        if start_soc is not None and end_soc is not None and end_soc > start_soc + 0.5:
            was_charging = True

        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        soc_drop = 0.0
        if not was_charging and start_soc is not None:
            ref_end = end_soc if end_soc is not None else start_soc
            if not use_stationary_soc and min_soc is not None and min_soc < ref_end:
                ref_end = min_soc
            soc_drop = max(0.0, start_soc - ref_end)

        # Ignore tiny accidental toggles (< 60s without any battery drop) unless explicitly commanded
        cmd_started = bool(sess.get("command_started"))
        if dur_s < 60.0 and soc_drop < 0.1 and not cmd_started:
            return

        estimated = False
        grid_powered = bool(was_charging)
        if was_charging:
            kwh = 0.0
            soc_drop = 0.0
        elif soc_drop >= 0.1:
            kwh = round((soc_drop / 100.0) * cap, 2)
            max_plaus_kwh = max(cap * 0.02, (dur_min / 60.0) * 10.0)
            if kwh > max_plaus_kwh and dur_min >= 5:
                kwh = round(max_plaus_kwh, 2)
                soc_drop = round((kwh / cap) * 100.0, 1)
                estimated = True
        elif dur_min >= 2 or cmd_started:
            eff_min = max(2, dur_min) if cmd_started else dur_min
            est_kw = 2.4 + (0.8 if sess.get("defrost_used") else 0.0) + (0.3 if sess.get("seats_used") else 0.0)
            est_kwh = min(cap * 0.009, (eff_min / 60.0) * est_kw)
            kwh = round(est_kwh, 2)
            soc_drop = round((est_kwh / cap) * 100.0, 1)
            estimated = True
        else:
            return

        end_dt = dt_util.as_local(dt_util.utc_from_timestamp(now_ts))
        record: dict[str, Any] = {
            "id": str(int(start_ts * 1000)),
            "date": str(sess.get("date") or end_dt.strftime("%Y-%m-%d")),
            "time": str(sess.get("time") or ""),
            "endTime": end_dt.strftime("%H:%M"),
            "ts": int(start_ts * 1000),
            "endTs": int(now_ts * 1000),
            "duration": dur_min,
            "socStart": round(start_soc, 1) if start_soc is not None else None,
            "socEnd": round(end_soc, 1) if end_soc is not None else None,
            "socDrop": round(soc_drop, 1),
            "kwh": round(kwh, 2),
            "estimated": estimated,
            "gridPowered": grid_powered,
            "defrostUsed": bool(sess.get("defrost_used")),
            "seatsUsed": bool(sess.get("seats_used")),
        }
        if self._active_standby is not None and not grid_powered:
            self._active_standby["climate_soc_drop"] = round(
                float(self._active_standby.get("climate_soc_drop") or 0.0) + float(record.get("socDrop") or 0.0), 2
            )
            self._active_standby["climate_kwh"] = round(
                float(self._active_standby.get("climate_kwh") or 0.0) + float(record.get("kwh") or 0.0), 2
            )
        self._climate_cmd_started_ts = 0.0
        await self.storage.async_add_climate_session(record)
        if not self.storage.settings.get("camping_mode") and self._live_climate_notify_active:
            await self._async_clear_live_climate_notification()
        self.notify_listeners()

    def _try_settle_recent_climate_end_soc(self, raw_soc: float | None) -> None:
        """Apply delayed post-climate cloud SoC drops to the just-finished climate session instead of standby."""
        if raw_soc is None or self._active_climate is not None or self._active_trip is not None or self.is_ignition_on() or self.is_charging():
            return
        if not self.storage.climate_sessions:
            return
        now_ts = dt_util.now().timestamp()
        latest_c = max(self.storage.climate_sessions, key=lambda cs: int(cs.get("endTs") or cs.get("ts") or 0))
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        settled = compute_climate_soc_settlement(latest_c, float(raw_soc), cap, now_ts)
        if not settled:
            return
        upd_fields, extra_drop, extra_kwh = settled
        latest_c.update(upd_fields)
        if self._active_standby is not None and extra_drop > 0.0:
            self._active_standby["climate_soc_drop"] = round(
                float(self._active_standby.get("climate_soc_drop") or 0.0) + extra_drop, 2
            )
            self._active_standby["climate_kwh"] = round(
                float(self._active_standby.get("climate_kwh") or 0.0) + extra_kwh, 2
            )
            self.storage.settings["active_standby"] = dict(self._active_standby)
        self.hass.async_create_task(self.storage.async_save())
        self.notify_listeners()

    def _build_climate_stats_payload(self) -> dict[str, Any]:
        sessions = self.storage.climate_sessions
        total_kwh = round(sum(float(s.get("kwh") or 0.0) for s in sessions), 2)
        total_soc_pct = round(sum(float(s.get("socDrop") or 0.0) for s in sessions), 1)
        total_dur_min = sum(int(s.get("duration") or 0) for s in sessions)
        last_session = dict(sessions[0]) if sessions else None

        active_payload: dict[str, Any] | None = None
        if self._active_climate is not None and self.is_climate_active():
            sess = self._active_climate
            now_ts = dt_util.now().timestamp()
            start_ts = float(sess.get("start_ts") or now_ts)
            elapsed_min = max(1, round((now_ts - start_ts) / 60.0))
            start_soc = _safe_float(sess.get("start_soc"))
            cur_soc = self.get_sensor_float(SENSOR_SOC)
            min_soc = _safe_float(sess.get("min_soc"))
            was_charging = bool(sess.get("was_charging") or self.is_charging())
            cap = max(10.0, float(self.battery_capacity_kwh or 77.0))

            live_drop = 0.0
            if not was_charging and start_soc is not None and cur_soc is not None:
                ref_end = min(cur_soc, min_soc) if min_soc is not None else cur_soc
                live_drop = max(0.0, start_soc - ref_end)

            live_est = False
            if was_charging:
                live_kwh = 0.0
                live_drop = 0.0
            elif live_drop >= 0.1:
                live_kwh = round((live_drop / 100.0) * cap, 2)
            else:
                est_kw = 2.4 + (0.8 if sess.get("defrost_used") else 0.0) + (0.3 if sess.get("seats_used") else 0.0)
                live_kwh = round(min(cap * 0.009, (elapsed_min / 60.0) * est_kw), 2)
                live_drop = round((live_kwh / cap) * 100.0, 1)
                live_est = True

            active_payload = {
                "start_ts": int(start_ts * 1000),
                "time": str(sess.get("time") or ""),
                "duration": elapsed_min,
                "socStart": round(start_soc, 1) if start_soc is not None else None,
                "socCurrent": round(cur_soc, 1) if cur_soc is not None else None,
                "socDrop": round(live_drop, 1),
                "kwh": live_kwh,
                "estimated": live_est,
                "gridPowered": was_charging,
            }

        now_ts = dt_util.now().timestamp()
        veh_rem = self.get_climate_remaining_min()
        run_until = float(self.storage.settings.get("climate_run_until_ts") or 0.0)
        if run_until > 0.0 and run_until <= now_ts:
            run_until = 0.0
        camp_active = bool(self.storage.settings.get("camping_mode"))
        camp_end = float(self.storage.settings.get("camping_end_ts") or 0.0)
        if not camp_active or camp_end <= now_ts:
            camp_end = 0.0
        eff_rem: float | None = None
        if run_until > now_ts:
            eff_rem = round((run_until - now_ts) / 60.0, 1)
        elif veh_rem is not None:
            eff_rem = round(veh_rem, 1)
        run_until_hhmm = dt_util.as_local(dt_util.utc_from_timestamp(run_until)).strftime("%H:%M") if run_until > now_ts else ""
        camp_end_hhmm = dt_util.as_local(dt_util.utc_from_timestamp(camp_end)).strftime("%H:%M") if camp_end > now_ts else ""

        return {
            "total_kwh": total_kwh,
            "total_soc_pct": total_soc_pct,
            "total_sessions": len(sessions),
            "total_duration_min": total_dur_min,
            "last_session": last_session,
            "active_session": active_payload,
            "runtime": {
                "active": bool(self.is_climate_active()),
                "vehicle_remaining_min": round(veh_rem, 1) if veh_rem is not None else None,
                "run_until_ts": int(run_until * 1000) if run_until > now_ts else 0,
                "run_until_hhmm": run_until_hhmm,
                "effective_remaining_min": eff_rem,
                "has_status_sensor": bool(self.sensors.get("climate_status_entity")),
                "has_remaining_sensor": bool(self.sensors.get("climate_remaining_entity")),
                "camping_active": camp_active,
                "camping_duration_hours": float(self.storage.settings.get("camping_duration_hours", 0) or 0),
                "camping_end_ts": int(camp_end * 1000) if camp_end > now_ts else 0,
                "camping_end_hhmm": camp_end_hhmm,
                "camping_remaining_min": round((camp_end - now_ts) / 60.0, 1) if camp_end > now_ts else None,
                "camping_restarts": int(getattr(self, "_camping_restarts", 0) or 0),
            },
        }

    def _infer_last_park_start(self) -> tuple[float, float | None] | None:
        """Infer true parking start timestamp from the latest finished trip or charge if car hasn't moved since."""
        now_ts = dt_util.now().timestamp()
        cur_odo = self.get_odometer_km()
        cur_soc = self.get_sensor_float(SENSOR_SOC)
        candidates: list[tuple[float, float | None]] = []

        if self.storage.trips:
            latest_trip = max(self.storage.trips, key=lambda t: self._trip_end_ts_sec(t))
            t_end = self._trip_end_ts_sec(latest_trip)
            if 0.0 < (now_ts - t_end) <= 30 * 86400:
                t_end_km = _safe_float(latest_trip.get("endKm"))
                odo_ok = (cur_odo is None or t_end_km is None or abs(cur_odo - t_end_km) <= 1.0)
                if odo_ok:
                    t_soc = _safe_float(latest_trip.get("socEndRaw"))
                    if t_soc is None:
                        t_soc = _safe_float(latest_trip.get("socEnd"))
                    if t_soc is not None and cur_soc is not None and abs(t_soc - cur_soc) > 5.0:
                        t_soc = cur_soc
                    candidates.append((t_end, round(t_soc, 1) if t_soc is not None else cur_soc))

        if self.storage.charges:
            latest_chg = max(self.storage.charges, key=lambda c: self._charge_end_ts_ms(c))
            c_end = self._charge_end_ts_ms(latest_chg) / 1000.0
            if 0.0 < (now_ts - c_end) <= 30 * 86400:
                c_odo = _safe_float(latest_chg.get("odometer"))
                odo_ok = (cur_odo is None or c_odo is None or c_odo <= 0 or abs(cur_odo - c_odo) <= 1.0)
                if odo_ok:
                    c_soc = _safe_float(latest_chg.get("socEnd"))
                    if c_soc is not None and cur_soc is not None and abs(c_soc - cur_soc) > 5.0:
                        c_soc = cur_soc
                    candidates.append((c_end, round(c_soc, 1) if c_soc is not None else cur_soc))

        if not candidates:
            return None
        # Pick the most recent finished event (trip end or charge end)
        candidates.sort(key=lambda x: x[0], reverse=True)
        return candidates[0]

    def _start_standby_session(self, from_startup: bool = False) -> None:
        if self.is_charging() or self.is_ignition_on() or self._active_trip is not None:
            return
        now = dt_util.now()
        raw_soc = self.get_sensor_float(SENSOR_SOC)
        if raw_soc is None:
            return
        odo_km = self.get_odometer_km()
        start_ts = now.timestamp()
        start_soc = raw_soc
        if from_startup:
            inferred = self._infer_last_park_start()
            if inferred is not None:
                start_ts = inferred[0]
                if inferred[1] is not None:
                    start_soc = inferred[1]
        start_dt = dt_util.as_local(dt_util.utc_from_timestamp(start_ts))
        self._active_standby = {
            "start_ts": start_ts,
            "date": start_dt.strftime("%Y-%m-%d"),
            "time": start_dt.strftime("%H:%M"),
            "start_soc": start_soc,
            "last_soc": raw_soc,
            "last_soc_ts": now.timestamp(),
            "start_odo": odo_km,
            "climate_soc_drop": 0.0,
            "climate_kwh": 0.0,
        }
        self.storage.settings["active_standby"] = dict(self._active_standby)

    def _update_active_standby_soc(self, raw_soc: float | None) -> None:
        if raw_soc is None:
            return
        if self._active_standby is None:
            if not self.is_charging() and not self.is_ignition_on() and self._active_trip is None:
                self._start_standby_session()
            return
        if self.is_charging() or self.is_ignition_on() or self._active_trip is not None:
            return
        prev_soc = _safe_float(self._active_standby.get("last_soc"))
        now_ts = dt_util.now().timestamp()
        if prev_soc is not None and (raw_soc - prev_soc) >= 2.0:
            # Unflagged charging rise -> close old standby & start fresh
            self.hass.async_create_task(self._finish_standby_session(end_soc_override=prev_soc, restart_after=True))
            return
        self._active_standby["last_soc"] = raw_soc
        self._active_standby["last_soc_ts"] = now_ts

    async def _finish_standby_session(
        self,
        end_soc_override: float | None = None,
        restart_after: bool = False,
    ) -> None:
        sess = self._active_standby
        self._active_standby = None
        if self.storage.settings.get("active_standby") is not None:
            self.storage.settings["active_standby"] = None
            await self.storage.async_save()
        if sess:
            now_ts = dt_util.now().timestamp()
            start_ts = float(sess.get("start_ts") or now_ts)
            dur_s = max(0.0, now_ts - start_ts)
            dur_h = dur_s / 3600.0
            start_soc = _safe_float(sess.get("start_soc"))
            end_soc = (
                end_soc_override
                if end_soc_override is not None
                else (_safe_float(sess.get("last_soc")) if sess.get("last_soc") is not None else self.get_sensor_float(SENSOR_SOC))
            )
            if start_soc is not None and end_soc is not None and dur_h <= 30 * 24:
                cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
                total_drop = max(0.0, start_soc - end_soc)
                clim_drop = float(sess.get("climate_soc_drop") or 0.0)
                clim_kwh = float(sess.get("climate_kwh") or 0.0)
                pure_drop = max(0.0, total_drop - clim_drop)
                pure_kwh = round((pure_drop / 100.0) * cap, 2)
                pct_day_chk = (pure_drop / dur_h) * 24.0 if dur_h >= 0.5 else 0.0
                if (dur_h >= 2.0 or (dur_h >= 0.5 and pure_drop >= 0.5)) and pure_kwh <= max(cap * 0.015, dur_h * 0.35) and not (pure_drop > 1.0 and pct_day_chk > 4.5):
                    end_dt = dt_util.as_local(dt_util.utc_from_timestamp(now_ts))
                    pct_day = round((pure_drop / dur_h) * 24.0, 2) if dur_h >= 0.5 else 0.0
                    kwh_day = round((pure_kwh / dur_h) * 24.0, 2) if dur_h >= 0.5 else 0.0
                    record = {
                        "id": f"sb_{int(start_ts * 1000)}",
                        "date": str(sess.get("date") or end_dt.strftime("%Y-%m-%d")),
                        "time": str(sess.get("time") or ""),
                        "endTime": end_dt.strftime("%H:%M"),
                        "ts": int(start_ts * 1000),
                        "endTs": int(now_ts * 1000),
                        "durationMin": max(1, round(dur_s / 60.0)),
                        "durationHours": round(dur_h, 2),
                        "socStart": round(start_soc, 1),
                        "socEnd": round(end_soc, 1),
                        "totalSocDrop": round(total_drop, 1),
                        "climateSocDrop": round(clim_drop, 1),
                        "climateKwh": round(clim_kwh, 2),
                        "socDrop": round(pure_drop, 1),
                        "kwh": pure_kwh,
                        "pctPerDay": pct_day,
                        "kwhPerDay": kwh_day,
                    }
                    await self.storage.async_add_standby_session(record)
                    self.notify_listeners()
        if restart_after:
            self._start_standby_session()

    def _build_standby_stats_payload(self) -> dict[str, Any]:
        sessions = self.storage.standby_sessions
        clim_sessions = self.storage.climate_sessions
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))

        total_kwh = sum(float(s.get("kwh") or 0.0) for s in sessions)
        total_soc_pct = sum(float(s.get("socDrop") or 0.0) for s in sessions)
        total_hours = sum(float(s.get("durationHours") or 0.0) for s in sessions)
        clim_total_kwh = sum(float(c.get("kwh") or 0.0) for c in clim_sessions)
        clim_total_soc = sum(float(c.get("socDrop") or 0.0) for c in clim_sessions)

        active_park: dict[str, Any] | None = None
        live_pure_kwh = 0.0
        live_pure_drop = 0.0
        live_hours = 0.0
        if self._active_standby is not None and not self.is_charging() and not self.is_ignition_on():
            sess = self._active_standby
            now_ts = dt_util.now().timestamp()
            start_ts = float(sess.get("start_ts") or now_ts)
            dur_s = max(0.0, now_ts - start_ts)
            live_hours = dur_s / 3600.0
            start_soc = _safe_float(sess.get("start_soc"))
            cur_soc = self.get_sensor_float(SENSOR_SOC)
            clim_drop = float(sess.get("climate_soc_drop") or 0.0)
            clim_kwh = float(sess.get("climate_kwh") or 0.0)
            if self._active_climate is not None and self.is_climate_active():
                c_live = self._build_climate_stats_payload().get("active_session")
                if c_live and not c_live.get("gridPowered"):
                    clim_drop += float(c_live.get("socDrop") or 0.0)
                    clim_kwh += float(c_live.get("kwh") or 0.0)
            total_live_drop = max(0.0, start_soc - cur_soc) if (start_soc is not None and cur_soc is not None) else 0.0
            live_pure_drop = max(0.0, total_live_drop - clim_drop)
            live_pure_kwh = round((live_pure_drop / 100.0) * cap, 2)
            active_park = {
                "start_ts": int(start_ts * 1000),
                "time": str(sess.get("time") or ""),
                "durationMin": max(1, round(dur_s / 60.0)),
                "durationHours": round(live_hours, 2),
                "socStart": round(start_soc, 1) if start_soc is not None else None,
                "socCurrent": round(cur_soc, 1) if cur_soc is not None else None,
                "totalSocDrop": round(total_live_drop, 1),
                "climateSocDrop": round(clim_drop, 1),
                "climateKwh": round(clim_kwh, 2),
                "socDrop": round(live_pure_drop, 1),
                "kwh": live_pure_kwh,
            }

        eff_hours = total_hours + (live_hours if live_hours >= 1.0 else 0.0)
        eff_kwh = total_kwh + (live_pure_kwh if live_hours >= 1.0 else 0.0)
        eff_soc = total_soc_pct + (live_pure_drop if live_hours >= 1.0 else 0.0)

        avg_pct_per_day = round((eff_soc / eff_hours) * 24.0, 2) if eff_hours >= 2.0 else 0.0
        avg_kwh_per_day = round((eff_kwh / eff_hours) * 24.0, 2) if eff_hours >= 2.0 else 0.0

        last_drain = next((dict(s) for s in sessions if float(s.get("socDrop") or 0.0) >= 0.1), None)
        last_any = last_drain or (dict(sessions[0]) if sessions else None)

        return {
            "total_kwh": round(eff_kwh, 2),
            "total_soc_pct": round(eff_soc, 1),
            "total_parked_hours": round(eff_hours, 1),
            "total_sessions": len(sessions),
            "avg_pct_per_day": avg_pct_per_day,
            "avg_kwh_per_day": avg_kwh_per_day,
            "climate_total_kwh": round(clim_total_kwh, 2),
            "climate_total_soc_pct": round(clim_total_soc, 1),
            "parked_total_kwh": round(eff_kwh + clim_total_kwh, 2),
            "parked_total_soc_pct": round(eff_soc + clim_total_soc, 1),
            "last_session": last_any,
            "active_park": active_park,
        }
