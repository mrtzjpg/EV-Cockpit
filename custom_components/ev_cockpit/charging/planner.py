"""Smart Charge Planner, reduced AC power control, overnight pauses, and V2X mixin."""
from __future__ import annotations

import asyncio
from datetime import datetime
import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    CONF_CHARGE_LIMIT_DEBOUNCE_SEC,
    DEFAULT_CHARGE_LIMIT_DEBOUNCE_SEC,
    SENSOR_CHARGE_LIMIT,
    SENSOR_CHARGE_PAUSE,
    SENSOR_CHARGE_REDUCED,
    SENSOR_CHARGE_SWITCH,
    SENSOR_CHARGING,
    SENSOR_PLUG,
    SENSOR_V2X_STATUS,
    SENSOR_V2X_POWER,
    SENSOR_BATTERY_CYCLES,
    SENSOR_SOC,
)
from ..logic.charge_limit_sync import (
    CHARGE_LIMIT_MAX_ATTEMPTS,
    evaluate_charge_limit_request,
    is_cloud_charge_limit_entity,
    next_charge_limit_retry_delay,
)
from ..logic.charging_planner import (
    build_smart_charge_plan,
    compute_next_departure_dt,
    resolve_effective_planner_target_soc,
    sanitize_runtime_timers,
    select_ac_charge_ref_kw,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class ChargePlannerMixin:
    """Smart Charge Planner, reduced AC power control, overnight pauses, and V2X mixin."""

    def _has_plug_telemetry(self) -> bool:
        if self.sensors.get(SENSOR_PLUG):
            return True
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st and isinstance(st.attributes, dict):
                return any(k in st.attributes for k in ("plugStatus", "plug_status"))
        return False

    def is_reduced_ac_active(self) -> bool | None:
        """Return whether the vehicle/charger reduced AC current mode is active."""
        eid = self.sensors.get(SENSOR_CHARGE_REDUCED)
        if not eid:
            return None
        st = self.hass.states.get(eid)
        if not st or st.state in ("unknown", "unavailable", "none", "None", ""):
            return None
        raw = str(st.state).strip().lower()
        domain = eid.split(".", 1)[0]
        if domain == "switch":
            return raw in ("on", "true", "1", "yes", "enabled")
        if domain == "number":
            val = _safe_float(raw)
            if val is None:
                return None
            unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
            if "kw" in unit:
                return val <= 6.5
            return val <= 10.0
        if domain == "select":
            return any(tok in raw for tok in ("reduced", "reduziert", "low", "5.5", "5,5", "8a", "8 a"))
        return None

    async def async_set_reduced_ac(self, enable: bool, reason: str = "manual") -> bool:
        """Enable or disable reduced AC charging current (approx. 5.5 kW)."""
        eid = self.sensors.get(SENSOR_CHARGE_REDUCED)
        if not eid:
            return False
        st = self.hass.states.get(eid)
        domain = eid.split(".", 1)[0]
        ok = False
        try:
            if domain == "switch":
                await self.hass.services.async_call(
                    "switch", "turn_on" if enable else "turn_off", {"entity_id": eid}, blocking=False
                )
                ok = True
            elif domain == "number" and st:
                unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
                min_v = float(st.attributes.get("min") or 6.0)
                max_v = float(st.attributes.get("max") or (11.0 if "kw" in unit else 16.0))
                target_v = (
                    max(min_v, min(max_v, 5.5 if "kw" in unit else 8.0))
                    if enable
                    else min(max_v, 11.0 if "kw" in unit else 16.0)
                )
                await self.hass.services.async_call(
                    "number", "set_value", {"entity_id": eid, "value": target_v}, blocking=False
                )
                ok = True
            elif domain == "select" and st:
                opts = list(st.attributes.get("options") or [])
                wanted = ("reduced", "reduziert", "low", "5", "8") if enable else ("max", "maximum", "normal", "full", "hoch", "16", "11")
                pick = next((o for o in opts if any(tok in str(o).lower() for tok in wanted)), None)
                if pick is not None:
                    await self.hass.services.async_call(
                        "select", "select_option", {"entity_id": eid, "option": pick}, blocking=False
                    )
                    ok = True
        except Exception as err:
            _LOGGER.warning("EV Cockpit (%s): setting reduced AC (%s) failed: %s", self.vehicle_name, eid, err)
            ok = False

        self._planner_pre_full_notified_session_ts = 0.0
        self._planner_ac_kw_samples.clear()
        self._log_charge_planner_event(
            "reduced_ac_set",
            "reduced" if enable else "normal",
            (
                f"Reduzierter AC-Strom ({eid}) -> {'5,5 kW (EIN)' if enable else 'Normal (AUS)'} [{reason}] (ok={ok})"
                if self._is_de_lang()
                else f"Reduced AC current ({eid}) -> {'5.5 kW (ON)' if enable else 'Normal (OFF)'} [{reason}] (ok={ok})"
            ),
        )
        self.notify_listeners()
        return ok

    def _log_charge_planner_event(
        self,
        event: str,
        phase: str,
        detail: str,
        *,
        now_dt: datetime | None = None,
        save: bool = True,
    ) -> None:
        """Persist and mirror a structured charge planner event for post-run inspection."""
        local_now = dt_util.as_local(now_dt or dt_util.now())
        soc = self.get_sensor_float(SENSOR_SOC)
        kw = self.get_charge_power_kw()
        chg = self.is_charging()
        plug = self.is_plugged()
        at_home = self.is_at_home()
        red_ac = self.is_reduced_ac_active()
        target_soc = self._get_effective_planner_target_soc()
        tariff = self.get_home_tariff_price() if at_home else None

        entry = {
            "ts": round(local_now.timestamp(), 1),
            "time": local_now.strftime("%H:%M:%S"),
            "date": local_now.strftime("%Y-%m-%d"),
            "event": event,
            "phase": phase,
            "detail": detail,
            "soc": round(soc, 1) if soc is not None else None,
            "kw": round(kw, 2),
            "charging": chg,
            "plugged": plug,
            "atHome": at_home,
            "reducedAc": red_ac,
            "targetSoc": round(target_soc),
            "tariff": round(tariff, 4) if tariff is not None else None,
        }
        _LOGGER.info(
            "EV Cockpit (%s) [CHARGE-PLANNER] %s [%s]: %s | SoC=%s%% kW=%.2f chg=%s plug=%s home=%s redAC=%s",
            self.vehicle_name,
            event,
            phase,
            detail,
            entry["soc"],
            kw,
            chg,
            plug,
            at_home,
            red_ac,
        )
        self.hass.async_create_task(
            self.storage.async_append_charge_planner_log(entry, max_entries=250, save=save)
        )

    def _build_runtime_timers_snapshot(self) -> dict[str, Any]:
        unlocked_since = getattr(self, "_unlocked_since_ts", None)
        return {
            "planner_pause_dep_key": str(getattr(self, "_planner_pause_dep_key", "") or ""),
            "planner_phase1_done_for_dep": str(getattr(self, "_planner_phase1_done_for_dep", "") or ""),
            "planner_manual_override_dep": str(getattr(self, "_planner_manual_override_dep", "") or ""),
            "planner_underpower_notified_dep": str(getattr(self, "_planner_underpower_notified_dep", "") or ""),
            "last_charge_timer_day": str(getattr(self, "_last_charge_timer_day", "") or ""),
            "last_climate_timer_key": str(getattr(self, "_last_climate_timer_key", "") or ""),
            "last_evening_prompt_day": str(getattr(self, "_last_evening_prompt_day", "") or ""),
            "planner_pause_count": max(0, min(2, int(getattr(self, "_planner_pause_count", 0) or 0))),
            "planner_active_pause_until_ts": round(float(getattr(self, "_planner_active_pause_until_ts", 0.0) or 0.0), 1),
            "planner_active_pause_ref_kw": round(float(getattr(self, "_planner_active_pause_ref_kw", 0.0) or 0.0), 2),
            "planner_resume_soc": getattr(self, "_planner_resume_soc", None),
            "planner_resume_ts": round(float(getattr(self, "_planner_resume_ts", 0.0) or 0.0), 1),
            "smart_charge_paused_for_ts": round(float(getattr(self, "_smart_charge_paused_for_ts", 0.0) or 0.0), 1),
            "last_window_rain_alert_ts": round(float(getattr(self, "_last_window_rain_alert_ts", 0.0) or 0.0), 1),
            "planner_pre_full_notified_session_ts": round(float(getattr(self, "_planner_pre_full_notified_session_ts", 0.0) or 0.0), 1),
            "unlocked_since_ts": round(float(unlocked_since), 1) if unlocked_since is not None else None,
            "unlocked_alert_sent": bool(getattr(self, "_unlocked_alert_sent", False)),
        }

    def _sync_runtime_timers_to_storage(self) -> bool:
        snap = self._build_runtime_timers_snapshot()
        if self.storage.settings.get("runtime_timers") != snap:
            self.storage.settings["runtime_timers"] = snap
            return True
        return False

    def _persist_runtime_timers_async(self) -> None:
        if self._sync_runtime_timers_to_storage():
            self.hass.async_create_task(self.storage.async_save())

    def _restore_runtime_timers_from_storage(self, now_ts: float) -> bool:
        raw = self.storage.settings.get("runtime_timers")
        cleaned = sanitize_runtime_timers(raw, now_ts)
        self._planner_pause_dep_key = cleaned["planner_pause_dep_key"]
        self._planner_phase1_done_for_dep = cleaned["planner_phase1_done_for_dep"]
        self._planner_manual_override_dep = cleaned["planner_manual_override_dep"]
        self._planner_underpower_notified_dep = cleaned["planner_underpower_notified_dep"]
        self._last_charge_timer_day = cleaned["last_charge_timer_day"]
        self._last_climate_timer_key = cleaned["last_climate_timer_key"]
        self._last_evening_prompt_day = cleaned["last_evening_prompt_day"]
        self._planner_pause_count = cleaned["planner_pause_count"]
        self._planner_active_pause_until_ts = cleaned["planner_active_pause_until_ts"]
        self._planner_active_pause_ref_kw = cleaned["planner_active_pause_ref_kw"]
        self._planner_resume_soc = cleaned["planner_resume_soc"]
        self._planner_resume_ts = cleaned["planner_resume_ts"]
        self._smart_charge_paused_for_ts = cleaned["smart_charge_paused_for_ts"]
        self._last_window_rain_alert_ts = cleaned["last_window_rain_alert_ts"]
        self._planner_pre_full_notified_session_ts = cleaned["planner_pre_full_notified_session_ts"]
        self._unlocked_since_ts = cleaned["unlocked_since_ts"]
        self._unlocked_alert_sent = cleaned["unlocked_alert_sent"]
        if isinstance(raw, dict) and raw != cleaned:
            self.storage.settings["runtime_timers"] = cleaned
            return True
        return False

    def reset_charge_planner_runtime(self, reason: str = "user_update") -> None:
        """Reset daily lockouts and retry watchdogs when the user changes timer or plan settings."""
        self._last_charge_timer_day = ""
        self._smart_charge_paused_for_ts = 0.0
        self._planner_retry_state = None
        self._planner_last_pause_cmd_ts = 0.0
        self._planner_waiting_plug_logged = False
        self._planner_phase1_done_for_dep = ""
        self._planner_last_obs_sig = None
        self._planner_ac_kw_samples = []
        self._planner_pause_dep_key = ""
        self._planner_pause_count = 0
        self._planner_active_pause_until_ts = 0.0
        self._planner_active_pause_ref_kw = 0.0
        self._planner_resume_soc = None
        self._planner_resume_ts = 0.0
        self._planner_underpower_streak = 0
        self._planner_underpower_notified_dep = ""
        self._planner_manual_override_dep = ""
        self._persist_runtime_timers_async()
        self._log_charge_planner_event(
            "planner_reset",
            "idle",
            (
                f"Planer neu initialisiert ({reason})"
                if self._is_de_lang()
                else f"Planner re-initialized ({reason})"
            ),
        )

    async def async_manual_resume_charging(self) -> dict[str, Any]:
        """Manually resume/start charging from the card even if paused by timer or HA limit."""
        local_now = dt_util.as_local(dt_util.now())
        dep_dt = self._compute_next_departure_dt(local_now)
        dep_key = dep_dt.strftime("%Y-%m-%d %H:%M") if dep_dt else ""
        self._planner_active_pause_until_ts = 0.0
        self._planner_active_pause_ref_kw = 0.0
        self._smart_charge_paused_for_ts = 0.0
        self._planner_retry_state = None
        if dep_key:
            self._planner_manual_override_dep = dep_key

        soc = self.get_sensor_float(SENSOR_SOC)
        if (
            self.storage.settings.get("ha_charge_limit_active")
            and soc is not None
            and soc >= float(self.storage.settings.get("ha_charge_limit", 80)) - 0.5
        ):
            self.storage.settings["ha_charge_limit_active"] = False
            self._ha_limit_triggered_in_session = False
            await self.storage.async_save()

        chg_sw = self.sensors.get(SENSOR_CHARGE_SWITCH)
        pause_eid = self.sensors.get(SENSOR_CHARGE_PAUSE)
        if chg_sw:
            await self._control_entity(chg_sw, True)
        elif pause_eid:
            domain = pause_eid.split(".", 1)[0]
            if domain in ("switch", "input_boolean"):
                await self._control_entity(pause_eid, False)
            else:
                await self._control_entity(pause_eid, True)

        self._persist_runtime_timers_async()
        self._log_charge_planner_event(
            "manual_resume",
            "continuous",
            (
                f"Laden manuell fortgesetzt (SoC {round(soc or 0)} %)"
                if self._is_de_lang()
                else f"Charging manually resumed (SoC {round(soc or 0)}%)"
            ),
            now_dt=local_now,
        )
        self.notify_listeners()
        return self.to_full_payload()

    def _get_effective_planner_target_soc(self) -> float:
        """Determine active charge planner target SoC from HA Limit or native vehicle limit."""
        return resolve_effective_planner_target_soc(
            ha_limit_active=bool(self.storage.settings.get("ha_charge_limit_active")),
            ha_limit=_safe_float(self.storage.settings.get("ha_charge_limit")),
            vehicle_limit=self.get_sensor_float(SENSOR_CHARGE_LIMIT) if self.sensors.get(SENSOR_CHARGE_LIMIT) else None,
        )

    def _compute_next_departure_dt(self, local_now: datetime) -> datetime | None:
        """Resolve next target departure timestamp respecting weekday repeat rules and 60m grace period."""
        t_str = str(self.storage.settings.get("charge_timer_time", "07:00:00"))
        dep_today = self._parse_today_time(local_now, t_str)
        return compute_next_departure_dt(
            local_now,
            dep_today,
            last_charge_timer_day=self._last_charge_timer_day,
            is_charging=self.is_charging(),
            timer_active=bool(self.storage.settings.get("charge_timer_active", False)),
            soc=self.get_sensor_float(SENSOR_SOC),
            target_soc=self._get_effective_planner_target_soc(),
            repeat_mode=str(self.storage.settings.get("charge_plan_repeat", "once") or "once"),
        )

    def _get_ac_charge_ref_kw(self, now_ts: float | None = None) -> float:
        """Return smoothed AC charging power in kW and hold the active pause reference while paused."""
        ts_now = now_ts if now_ts is not None else dt_util.now().timestamp()
        return select_ac_charge_ref_kw(
            now_ts=ts_now,
            pause_until_ts=self._planner_active_pause_until_ts,
            pause_ref_kw=self._planner_active_pause_ref_kw,
            is_charging=self.is_charging(),
            wb_kw=self.get_home_wallbox_power_kw(),
            live_kw=self.get_charge_power_kw(),
            ac_kw_samples=self._planner_ac_kw_samples,
            reduced_ac_active=self.is_reduced_ac_active(),
            saved_ac_kw=_safe_float(self.storage.settings.get("last_ac_charge_kw")),
            saved_any_kw=_safe_float(self.storage.settings.get("last_charge_kw")),
        )

    def _build_smart_charge_plan(self, now_dt: datetime | None = None) -> dict[str, Any] | None:
        """Compute Two-Phase schedule (max 2 pauses), AC power advice (5.5/11/22 kW) & tariff window."""
        timer_on = bool(self.storage.settings.get("charge_timer_active", False))
        smart_on = bool(self.home_smart_charge_enabled and self.has_home_tariff_config)
        plugged = self.is_plugged()
        charging = self.is_charging()
        if not (timer_on or smart_on or plugged or charging):
            return None

        local_now = dt_util.as_local(now_dt or dt_util.now())
        live_soc = self.get_live_charging_soc() if charging else None
        soc = live_soc if live_soc is not None else self.get_sensor_float(SENSOR_SOC)
        if soc is None:
            return None
        dep_dt = self._compute_next_departure_dt(local_now)
        if not dep_dt:
            return None

        at_home = self.is_at_home()
        wb_kw = self.get_home_wallbox_power_kw() if at_home else None
        ref_kw_is_gross = bool(
            at_home
            and (
                (wb_kw is not None and 1.2 <= wb_kw <= 22.5)
                or (not charging and bool(self.home_wallbox_power_entity))
            )
        )
        return build_smart_charge_plan(
            local_now=local_now,
            dep_dt=dep_dt,
            soc=soc,
            target_soc=self._get_effective_planner_target_soc(),
            battery_capacity_kwh=float(self.battery_capacity_kwh or 77.0),
            at_home=at_home,
            plugged=plugged,
            charging=charging,
            has_plug_telemetry=self._has_plug_telemetry(),
            timer_on=timer_on,
            smart_on=smart_on,
            ac_efficiency=float(self.storage.settings.get("charge_plan_ac_efficiency", 0.90) or 0.90),
            pause_mode="auto",
            manual_override=bool(self._planner_manual_override_dep and self._planner_manual_override_dep == dep_dt.strftime("%Y-%m-%d %H:%M")),
            climate_control_supported=bool(self.capabilities.get("climate_control")),
            sync_climate=bool(self.storage.settings.get("charge_plan_sync_climate")),
            climate_lead_minutes=self.climate_lead_minutes,
            idle_limit_h=float(self.storage.settings.get("charge_plan_public_idle_limit_h", 4.0) or 4.0),
            ref_kw=self._get_ac_charge_ref_kw(local_now.timestamp()),
            ref_kw_is_gross=ref_kw_is_gross,
            pause_dep_key=self._planner_pause_dep_key,
            pause_count=self._planner_pause_count,
            active_pause_until_ts=self._planner_active_pause_until_ts,
            resume_soc=self._planner_resume_soc,
            resume_ts=self._planner_resume_ts,
            phase1_done_for_dep=self._planner_phase1_done_for_dep,
            raw_min_soc=int(self.storage.settings.get("charge_plan_min_soc", 0) or 0),
            cur_price=self.get_home_tariff_price() if at_home else None,
            tariff_slots=self.extract_tariff_forecast_slots() if (at_home and smart_on) else [],
            reduced_ac_supported=bool(self.capabilities.get("charge_reduced")),
            reduced_ac_active=self.is_reduced_ac_active(),
            pause_supported=bool(self.capabilities.get("charge_pause")),
            retry_attempt=int(self._planner_retry_state.get("attempt", 0)) if self._planner_retry_state else 0,
            retry_failed=bool(self._planner_retry_state.get("failed")) if self._planner_retry_state else False,
            ts_to_local_dt=lambda ts_s: dt_util.as_local(dt_util.utc_from_timestamp(ts_s)),
        )

    def get_v2x_power_kw(self) -> float:
        v2x_p_id = self.sensors.get(SENSOR_V2X_POWER)
        if v2x_p_id:
            val = self.get_sensor_float(SENSOR_V2X_POWER)
            if val is not None:
                st = self.hass.states.get(v2x_p_id)
                unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower() if st else ""
                kw = abs(val / 1000.0 if unit in ("w", "watt") else val)
                return round(kw, 2)
        pwr = self.get_charge_power_kw()
        if pwr < -0.05 and not self.is_ignition_on():
            return round(abs(pwr), 2)
        return 0.0

    def is_v2x_discharging(self) -> bool:
        if self.is_ignition_on():
            return False
        v2x_kw = self.get_v2x_power_kw()
        if v2x_kw > 0.05:
            return True
        st_id = self.sensors.get(SENSOR_V2X_STATUS)
        if st_id:
            st = self.hass.states.get(st_id)
            if st and str(st.state or "").strip().lower() in ("on", "true", "active", "discharging", "v2l", "v2h", "v2g", "1"):
                return True
        return False

    def compute_battery_cycles(self) -> float:
        direct_id = self.sensors.get(SENSOR_BATTERY_CYCLES)
        if direct_id:
            direct_val = self.get_sensor_float(SENSOR_BATTERY_CYCLES)
            if direct_val is not None and direct_val >= 0:
                return round(direct_val, 1)
        settings = self.storage.settings or {}
        baseline = float(settings.get("cycle_baseline") or 0.0)
        ref_kwh = float(settings.get("cycle_baseline_energy_kwh") or 0.0)
        cur_kwh = self.storage.total_charged_kwh()
        delta_kwh = max(0.0, cur_kwh - ref_kwh)
        cap = max(1.0, float(self.battery_capacity_kwh or 77.0))
        return round(baseline + (delta_kwh / cap), 1)

    def _cl_sync_state(self) -> dict[str, Any]:
        st = getattr(self, "_cl_sync_info", None)
        if not isinstance(st, dict):
            st = {
                "state": "idle",
                "target": None,
                "send_at_ts": 0.0,
                "attempt": 0,
                "max_attempts": CHARGE_LIMIT_MAX_ATTEMPTS,
                "updated_ts": 0.0,
            }
            self._cl_sync_info = st
        return st

    def get_charge_limit_sync_payload(self) -> dict[str, Any]:
        limit_eid = self.sensors.get(SENSOR_CHARGE_LIMIT) or ""
        entry = getattr(self, "entry", None)
        merged = {**(entry.data if entry else {}), **(entry.options if entry else {})}
        deb = max(0, min(15, int(merged.get(CONF_CHARGE_LIMIT_DEBOUNCE_SEC, DEFAULT_CHARGE_LIMIT_DEBOUNCE_SEC))))
        is_cloud = is_cloud_charge_limit_entity(limit_eid)
        st = self._cl_sync_state()
        return {
            "is_cloud": is_cloud,
            "entity_id": limit_eid,
            "debounce_sec": deb if is_cloud else 0,
            "state": str(st.get("state") or "idle"),
            "target": st.get("target"),
            "send_at_ts": float(st.get("send_at_ts") or 0.0),
            "attempt": int(st.get("attempt") or 0),
            "max_attempts": int(st.get("max_attempts") or CHARGE_LIMIT_MAX_ATTEMPTS),
            "updated_ts": float(st.get("updated_ts") or 0.0),
        }

    async def async_request_charge_limit(
        self,
        target: float | None,
        *,
        immediate: bool = False,
        cancel: bool = False,
    ) -> dict[str, Any]:
        limit_eid = self.sensors.get(SENSOR_CHARGE_LIMIT) or ""
        if not limit_eid:
            return self.get_charge_limit_sync_payload()
        cur_val = self.get_sensor_float(SENSOR_CHARGE_LIMIT)
        entry = getattr(self, "entry", None)
        merged = {**(entry.data if entry else {}), **(entry.options if entry else {})}
        deb = max(0, min(15, int(merged.get(CONF_CHARGE_LIMIT_DEBOUNCE_SEC, DEFAULT_CHARGE_LIMIT_DEBOUNCE_SEC))))
        is_cloud = is_cloud_charge_limit_entity(limit_eid)
        decision = evaluate_charge_limit_request(
            target,
            cur_val,
            deb,
            is_cloud=is_cloud,
            immediate=immediate,
            cancel=cancel,
        )
        old_task = getattr(self, "_cl_sync_task", None)
        if old_task is not None and not old_task.done():
            old_task.cancel()
        self._cl_sync_task = None
        st = self._cl_sync_state()
        now_ts = dt_util.now().timestamp()

        if decision["action"] == "cancel":
            st.update({
                "state": "idle",
                "target": None,
                "send_at_ts": 0.0,
                "attempt": 0,
                "max_attempts": CHARGE_LIMIT_MAX_ATTEMPTS,
                "updated_ts": now_ts,
            })
            self.notify_listeners()
            return self.get_charge_limit_sync_payload()

        tgt = round(float(target or 0.0))
        if decision["action"] == "schedule":
            delay = int(decision["delay_sec"])
            st.update({
                "state": "pending",
                "target": tgt,
                "send_at_ts": now_ts + delay,
                "attempt": 0,
                "max_attempts": CHARGE_LIMIT_MAX_ATTEMPTS,
                "updated_ts": now_ts,
            })
            self.notify_listeners()
            self._cl_sync_task = self.hass.async_create_task(self._async_delayed_charge_limit_send(limit_eid, tgt, delay))
            return self.get_charge_limit_sync_payload()

        st.update({
            "state": "sending",
            "target": tgt,
            "send_at_ts": 0.0,
            "attempt": 1,
            "max_attempts": CHARGE_LIMIT_MAX_ATTEMPTS,
            "updated_ts": now_ts,
        })
        self.notify_listeners()
        self._cl_sync_task = self.hass.async_create_task(self._async_execute_charge_limit_send(limit_eid, tgt))
        return self.get_charge_limit_sync_payload()

    async def _async_delayed_charge_limit_send(self, limit_eid: str, target: int, delay_sec: int) -> None:
        try:
            await asyncio.sleep(delay_sec)
        except asyncio.CancelledError:
            return
        await self._async_execute_charge_limit_send(limit_eid, target)

    async def _async_execute_charge_limit_send(self, limit_eid: str, target: int) -> None:
        st = self._cl_sync_state()
        confirmed = False
        last_attempt = 1
        try:
            for attempt in range(1, CHARGE_LIMIT_MAX_ATTEMPTS + 1):
                last_attempt = attempt
                st.update({
                    "state": "sending",
                    "target": target,
                    "send_at_ts": 0.0,
                    "attempt": attempt,
                    "max_attempts": CHARGE_LIMIT_MAX_ATTEMPTS,
                    "updated_ts": dt_util.now().timestamp(),
                })
                self.notify_listeners()
                call_ok = False
                try:
                    await self.hass.services.async_call(
                        "number",
                        "set_value",
                        {"entity_id": limit_eid, "value": target},
                        blocking=True,
                    )
                    call_ok = True
                except asyncio.CancelledError:
                    raise
                except Exception as err:
                    _LOGGER.warning(
                        "EV Cockpit (%s): charge limit send attempt %s/%s failed: %s",
                        self.vehicle_name,
                        attempt,
                        CHARGE_LIMIT_MAX_ATTEMPTS,
                        err,
                    )

                if call_ok:
                    for step in range(18):
                        await asyncio.sleep(2)
                        if step in (5, 11):
                            try:
                                await self.hass.services.async_call(
                                    "homeassistant",
                                    "update_entity",
                                    {"entity_id": limit_eid},
                                    blocking=False,
                                )
                            except Exception:
                                pass
                        cur = self.get_sensor_float(SENSOR_CHARGE_LIMIT)
                        if cur is not None and abs(cur - target) < 0.5:
                            confirmed = True
                            break
                    if confirmed:
                        break

                retry_delay = next_charge_limit_retry_delay(attempt)
                if retry_delay is not None:
                    _LOGGER.info(
                        "EV Cockpit (%s): retrying charge limit %s%% in %ss (attempt %s/%s)",
                        self.vehicle_name,
                        target,
                        retry_delay,
                        attempt + 1,
                        CHARGE_LIMIT_MAX_ATTEMPTS,
                    )
                    st.update({
                        "state": "retrying",
                        "target": target,
                        "send_at_ts": dt_util.now().timestamp() + retry_delay,
                        "attempt": attempt + 1,
                        "max_attempts": CHARGE_LIMIT_MAX_ATTEMPTS,
                        "updated_ts": dt_util.now().timestamp(),
                    })
                    self.notify_listeners()
                    await asyncio.sleep(retry_delay)

            st.update({
                "state": "confirmed" if confirmed else "timeout",
                "target": target,
                "send_at_ts": 0.0,
                "attempt": last_attempt,
                "max_attempts": CHARGE_LIMIT_MAX_ATTEMPTS,
                "updated_ts": dt_util.now().timestamp(),
            })
            self.notify_listeners()

            if not confirmed and self.notify_service:
                lang = self._lang_code() if hasattr(self, "_lang_code") else ("de" if self._is_de_lang() else "en")
                msgs = {
                    "de": f"Ladelimit ({target} %) konnte nach {CHARGE_LIMIT_MAX_ATTEMPTS} Versuchen nicht ans Fahrzeug gesendet werden – bitte erneut versuchen.",
                    "en": f"Charge limit ({target}%) could not be applied after {CHARGE_LIMIT_MAX_ATTEMPTS} attempts – please retry.",
                    "fr": f"La limite de charge ({target} %) n'a pas pu être appliquée après {CHARGE_LIMIT_MAX_ATTEMPTS} tentatives – veuillez réessayer.",
                    "es": f"No se pudo aplicar el límite de carga ({target} %) tras {CHARGE_LIMIT_MAX_ATTEMPTS} intentos – inténtalo de nuevo.",
                    "pt": f"Não foi possível aplicar o limite de carga ({target} %) após {CHARGE_LIMIT_MAX_ATTEMPTS} tentativas – tente novamente.",
                }
                await self._async_send_notify(
                    f"EV Cockpit: {self.vehicle_name}",
                    msgs.get(lang, msgs["en"]),
                    sheet="charge",
                    tab="plan",
                )

            await asyncio.sleep(6 if confirmed else 12)
            if st.get("state") in ("confirmed", "timeout"):
                st.update({
                    "state": "idle",
                    "target": None,
                    "send_at_ts": 0.0,
                    "attempt": 0,
                    "max_attempts": CHARGE_LIMIT_MAX_ATTEMPTS,
                    "updated_ts": dt_util.now().timestamp(),
                })
                self.notify_listeners()
        except asyncio.CancelledError:
            return
