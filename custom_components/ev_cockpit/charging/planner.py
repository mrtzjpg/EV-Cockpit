"""Smart Charge Planner, reduced AC power control, overnight pauses, and V2X mixin."""
from __future__ import annotations

from datetime import datetime
import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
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
from ..logic.charging_planner import (
    build_smart_charge_plan,
    compute_next_departure_dt,
    resolve_effective_planner_target_soc,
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
            f"Reduzierter AC-Strom ({eid}) -> {'5,5 kW (EIN)' if enable else 'Normal (AUS)'} [{reason}] (ok={ok})",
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
        self._log_charge_planner_event("planner_reset", "idle", f"Planer neu initialisiert ({reason})")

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

        self._log_charge_planner_event(
            "manual_resume",
            "continuous",
            f"Laden manuell fortgesetzt (SoC {round(soc or 0)} %)",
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
        soc = self.get_sensor_float(SENSOR_SOC)
        if soc is None:
            return None
        dep_dt = self._compute_next_departure_dt(local_now)
        if not dep_dt:
            return None

        at_home = self.is_at_home()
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
            pause_mode=str(self.storage.settings.get("charge_plan_pause_mode", "auto") or "auto"),
            manual_override=bool(self._planner_manual_override_dep and self._planner_manual_override_dep == dep_dt.strftime("%Y-%m-%d %H:%M")),
            climate_control_supported=bool(self.capabilities.get("climate_control")),
            sync_climate=bool(self.storage.settings.get("charge_plan_sync_climate")),
            climate_lead_minutes=self.climate_lead_minutes,
            idle_limit_h=float(self.storage.settings.get("charge_plan_public_idle_limit_h", 4.0) or 4.0),
            ref_kw=self._get_ac_charge_ref_kw(local_now.timestamp()),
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
