"""Entity control helper, smart Camping Mode loop, and timed Climate Runtime mixin."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.util import dt as dt_util

from ..const import (
    SENSOR_CLIMATE,
    SENSOR_CLIMATE_REMAINING,
    SENSOR_CLIMATE_STATUS,
    SENSOR_REFRESH,
    SENSOR_SOC,
)
from ..logic.climate_control import (
    compute_extended_run_until,
    compute_target_time_timestamp,
    evaluate_camping_step,
    evaluate_climate_runtime_step,
)

_LOGGER = logging.getLogger(__name__)


class CampingMixin:
    """Entity control helper, smart Camping Mode loop, and timed Climate Runtime mixin."""

    async def _control_entity(self, entity_id: str, turn_on: bool) -> None:
        if not entity_id:
            return
        domain = entity_id.split(".", 1)[0]
        try:
            if domain == "climate":
                if turn_on:
                    try:
                        await self.hass.services.async_call(
                            "climate", "turn_on", {"entity_id": entity_id}, blocking=True
                        )
                    except Exception:
                        st = self.hass.states.get(entity_id)
                        modes = [str(m) for m in (st.attributes.get("hvac_modes") or [])] if st else []
                        target_mode = next((m for m in ("heat_cool", "auto", "heat", "cool") if m in modes), "heat_cool")
                        await self.hass.services.async_call(
                            "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": target_mode}, blocking=True
                        )
                else:
                    try:
                        await self.hass.services.async_call(
                            "climate", "turn_off", {"entity_id": entity_id}, blocking=True
                        )
                    except Exception:
                        await self.hass.services.async_call(
                            "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": "off"}, blocking=True
                        )
            elif domain in ("switch", "input_boolean"):
                await self.hass.services.async_call(
                    domain, "turn_on" if turn_on else "turn_off", {"entity_id": entity_id}, blocking=True
                )
            elif domain == "button" and turn_on:
                await self.hass.services.async_call("button", "press", {"entity_id": entity_id}, blocking=True)
            elif domain == "script" and turn_on:
                await self.hass.services.async_call("script", "turn_on", {"entity_id": entity_id}, blocking=True)
            if turn_on and entity_id == self.sensors.get(SENSOR_CLIMATE):
                self._on_climate_command_started()
            elif not turn_on and entity_id == self.sensors.get(SENSOR_CLIMATE):
                self._climate_cmd_started_ts = 0.0
        except Exception:
            _LOGGER.exception("Failed controlling %s (turn_on=%s)", entity_id, turn_on)

    # ------------------------------------------------------------------
    # Smart Camping Mode & Timed Climate Runtime
    # ------------------------------------------------------------------
    async def async_set_camping_mode(
        self,
        enabled: bool,
        *,
        turn_off_climate: bool = True,
        reason: str = "manual",
    ) -> None:
        if not self.capabilities.get("camping_mode"):
            return
        self._cancel_task(self._camping_task)
        self._camping_task = None
        if enabled:
            now_ts = dt_util.now().timestamp()
            dur_h = max(0.0, min(24.0, float(self.storage.settings.get("camping_duration_hours", 0) or 0)))
            end_ts = (now_ts + dur_h * 3600.0) if dur_h > 0.0 else 0.0
            self.storage.settings["camping_mode"] = True
            self.storage.settings["camping_end_ts"] = end_ts
            await self.storage.async_save()
            self._camping_last_cmd_ts = 0.0
            self._camping_restarts = 0
            self._start_camping_loop()
            if self.live_climate_notify and self.notify_service:
                await self._async_update_live_climate_notification(force=True)
        else:
            self.storage.settings["camping_mode"] = False
            self.storage.settings["camping_end_ts"] = 0.0
            await self.storage.async_save()
            self._camping_last_cmd_ts = 0.0
            if turn_off_climate:
                await self._control_entity(self.sensors.get(SENSOR_CLIMATE, ""), False)
            if self._live_climate_notify_active and not (reason == "ignition" and self.is_climate_active()):
                await self._async_clear_live_climate_notification()
        self.notify_listeners()

    async def async_sync_camping_duration(self, hours: float) -> None:
        """Persist Camping Mode duration limit (0 = unlimited) and update active deadline."""
        clamped = max(0.0, min(24.0, float(hours or 0.0)))
        self.storage.settings["camping_duration_hours"] = int(round(clamped)) if clamped.is_integer() else round(clamped, 1)
        if self.storage.settings.get("camping_mode"):
            now_ts = dt_util.now().timestamp()
            self.storage.settings["camping_end_ts"] = (now_ts + clamped * 3600.0) if clamped > 0.0 else 0.0
        await self.storage.async_save()
        if self.storage.settings.get("camping_mode") and self.live_climate_notify and self.notify_service:
            await self._async_update_live_climate_notification(force=True)
        self.notify_listeners()

    async def async_set_climate_runtime(
        self,
        *,
        duration_min: int | None = None,
        target_time: str | None = None,
        extend_min: int | None = None,
        clear: bool = False,
    ) -> dict[str, Any]:
        """Set, extend, or clear a timed normal climate preconditioning session."""
        climate_eid = self.sensors.get(SENSOR_CLIMATE, "")
        if clear:
            await self.storage.async_set_setting("climate_run_until_ts", 0.0)
            self._climate_runtime_last_cmd_ts = 0.0
            self.notify_listeners()
            return {"run_until_ts": 0.0}

        now_local = dt_util.as_local(dt_util.now())
        now_ts = now_local.timestamp()
        cur_until = float(self.storage.settings.get("climate_run_until_ts") or 0.0)
        new_until = 0.0

        if extend_min is not None and int(extend_min) > 0:
            new_until = compute_extended_run_until(
                now_ts, cur_until, self.get_climate_remaining_min(), int(extend_min), max_hours=6.0
            )
        elif target_time:
            parsed = compute_target_time_timestamp(str(target_time), now_local, max_hours=12.0)
            if parsed is None:
                return {"error": "invalid_target_time", "run_until_ts": cur_until}
            new_until = parsed
        elif duration_min is not None and int(duration_min) > 0:
            dur = max(15, min(360, int(duration_min)))
            new_until = now_ts + dur * 60.0
        else:
            return {"error": "missing_params", "run_until_ts": cur_until}

        await self.storage.async_set_setting("climate_run_until_ts", new_until)
        if climate_eid and not self.is_climate_active():
            await self._control_entity(climate_eid, True)
            self._climate_runtime_last_cmd_ts = now_ts
        elif extend_min is not None:
            self._climate_runtime_last_cmd_ts = now_ts
        if self.live_climate_notify and self.notify_service:
            await self._async_update_live_climate_notification(force=True)
        self.notify_listeners()
        return {"run_until_ts": new_until}

    async def async_handle_ignition_started_climate_modes(self) -> None:
        """Deactivate Camping Mode and timed climate on ignition ON without shutting off cabin A/C."""
        changed = False
        if self.storage.settings.get("camping_mode"):
            _LOGGER.info("EV Cockpit (%s): ignition started -> deactivating Camping Mode", self.vehicle_name)
            await self.async_set_camping_mode(False, turn_off_climate=False, reason="ignition")
            changed = True
        if float(self.storage.settings.get("climate_run_until_ts") or 0.0) > 0.0:
            _LOGGER.info("EV Cockpit (%s): ignition started -> clearing climate runtime target", self.vehicle_name)
            await self.storage.async_set_setting("climate_run_until_ts", 0.0)
            self._climate_runtime_last_cmd_ts = 0.0
            await self._async_clear_live_climate_notification()
            changed = True
        if changed:
            self.notify_listeners()

    async def _send_camping_stop_notice(self, kind: str, soc: float | None = None, min_soc: float = 20.0) -> None:
        if not (self.live_climate_notify and self.notify_service):
            return
        lang = self._lang_code()
        if kind == "low_soc":
            title = {
                "de": f"{self.vehicle_name} · Camping-Modus gestoppt",
                "en": f"{self.vehicle_name} · Camping Mode Stopped",
                "fr": f"{self.vehicle_name} · Mode Camping arrêté",
                "es": f"{self.vehicle_name} · Modo Camping detenido",
                "pt": f"{self.vehicle_name} · Modo Camping parado",
            }[lang]
            msg = {
                "de": f"Akku-Schutzgrenze erreicht ({int(round(soc or 0))} % ≤ {int(round(min_soc))} %) – Klimatisierung automatisch ausgeschaltet.",
                "en": f"Battery guard reached ({int(round(soc or 0))}% ≤ {int(round(min_soc))}%) – climate turned off automatically.",
                "fr": f"Seuil batterie atteint ({int(round(soc or 0))} % ≤ {int(round(min_soc))} %) – climatisation arrêtée.",
                "es": f"Límite de batería alcanzado ({int(round(soc or 0))} % ≤ {int(round(min_soc))} %) – clima apagado.",
                "pt": f"Limite da bateria atingido ({int(round(soc or 0))} % ≤ {int(round(min_soc))} %) – climatização desligada.",
            }[lang]
            icon = "mdi:battery-alert"
        else:
            title = {
                "de": f"{self.vehicle_name} · Camping-Modus beendet",
                "en": f"{self.vehicle_name} · Camping Mode Finished",
                "fr": f"{self.vehicle_name} · Mode Camping terminé",
                "es": f"{self.vehicle_name} · Modo Camping finalizado",
                "pt": f"{self.vehicle_name} · Modo Camping concluído",
            }[lang]
            msg = {
                "de": "Eingestellte Maximaldauer erreicht – Klimatisierung ausgeschaltet.",
                "en": "Configured maximum duration reached – climate turned off.",
                "fr": "Durée maximale atteinte – climatisation arrêtée.",
                "es": "Duración máxima alcanzada – clima apagado.",
                "pt": "Duração máxima atingida – climatização desligada.",
            }[lang]
            icon = "mdi:timer-check-outline"
        await self._async_send_notify(
            title,
            msg,
            {"tag": f"ev_cockpit_camp_guard_{self.entry.entry_id[:8]}", "notification_icon": icon},
            sheet="climate",
        )

    async def async_on_climate_control_event(self) -> float:
        """Evaluate smart Camping Mode and timed Climate Runtime; returns adaptive sleep seconds."""
        if getattr(self, "_climate_ctl_busy", False):
            return 30.0
        self._climate_ctl_busy = True
        try:
            now_ts = dt_util.now().timestamp()
            climate_eid = self.sensors.get(SENSOR_CLIMATE, "")
            has_status = bool(self.sensors.get(SENSOR_CLIMATE_STATUS))
            clim_active = self.is_climate_active()
            veh_rem = self.get_climate_remaining_min()
            ign_on = self.is_ignition_on()
            fb_min = max(5, int(self.storage.settings.get("camping_interval", 15)))
            next_wait = 60.0

            if self.storage.settings.get("camping_mode") and climate_eid:
                soc = self.get_sensor_float(SENSOR_SOC)
                min_soc = float(self.storage.settings.get("camping_min_soc", 20))
                camp_end = float(self.storage.settings.get("camping_end_ts") or 0.0)
                last_cmd = float(getattr(self, "_camping_last_cmd_ts", 0.0) or 0.0)
                action, next_wait = evaluate_camping_step(
                    now_ts=now_ts,
                    camping_active=True,
                    soc=soc,
                    min_soc=min_soc,
                    camping_end_ts=camp_end,
                    climate_active=clim_active,
                    has_status_sensor=has_status,
                    vehicle_remaining_min=veh_rem,
                    last_start_cmd_ts=last_cmd,
                    fallback_interval_min=fb_min,
                    ignition_on=ign_on,
                )
                if action == "stop_ignition":
                    await self.async_handle_ignition_started_climate_modes()
                    return 0.0
                if action == "stop_low_soc":
                    await self.async_set_camping_mode(False, turn_off_climate=True, reason="low_soc")
                    await self._send_camping_stop_notice("low_soc", soc=soc, min_soc=min_soc)
                    return 0.0
                if action == "stop_duration":
                    await self.async_set_camping_mode(False, turn_off_climate=True, reason="duration")
                    await self._send_camping_stop_notice("duration")
                    return 0.0
                if action == "restart":
                    self._camping_last_cmd_ts = now_ts
                    if last_cmd > 0.0:
                        self._camping_restarts = int(getattr(self, "_camping_restarts", 0) or 0) + 1
                    await self._control_entity(climate_eid, True)
                    if self.live_climate_notify and self.notify_service:
                        await self._async_update_live_climate_notification(force=False)
                    self.notify_listeners()

            run_until = float(self.storage.settings.get("climate_run_until_ts") or 0.0)
            if run_until > 0.0 and climate_eid and not self.storage.settings.get("camping_mode"):
                last_rt = float(getattr(self, "_climate_runtime_last_cmd_ts", 0.0) or 0.0)
                rt_action = evaluate_climate_runtime_step(
                    now_ts=now_ts,
                    run_until_ts=run_until,
                    climate_active=clim_active,
                    has_status_sensor=has_status,
                    vehicle_remaining_min=veh_rem,
                    last_start_cmd_ts=last_rt,
                    fallback_interval_min=fb_min,
                    ignition_on=ign_on,
                )
                if rt_action == "clear_ignition":
                    await self.async_handle_ignition_started_climate_modes()
                elif rt_action == "stop_expired":
                    await self.storage.async_set_setting("climate_run_until_ts", 0.0)
                    self._climate_runtime_last_cmd_ts = 0.0
                    await self._control_entity(climate_eid, False)
                    await self._async_clear_live_climate_notification()
                    self.notify_listeners()
                elif rt_action == "restart":
                    self._climate_runtime_last_cmd_ts = now_ts
                    await self._control_entity(climate_eid, True)
                    if self.live_climate_notify and self.notify_service:
                        await self._async_update_live_climate_notification(force=False)
                    self.notify_listeners()
            return next_wait
        finally:
            self._climate_ctl_busy = False

    def _start_camping_loop(self) -> None:
        self._cancel_task(self._camping_task)
        self._camping_task = self.hass.async_create_task(self._camping_loop())

    async def _camping_loop(self) -> None:
        if not self.sensors.get(SENSOR_CLIMATE):
            return
        try:
            poll_count = 0
            while self.storage.settings.get("camping_mode"):
                wait_s = await self.async_on_climate_control_event()
                if not self.storage.settings.get("camping_mode") or wait_s <= 0.0:
                    return
                await asyncio.sleep(max(5.0, wait_s))
                poll_count += 1
                targets = [
                    eid
                    for eid in (
                        self.sensors.get(SENSOR_SOC),
                        self.sensors.get(SENSOR_CLIMATE),
                        self.sensors.get(SENSOR_CLIMATE_STATUS),
                        self.sensors.get(SENSOR_CLIMATE_REMAINING),
                    )
                    if eid
                ]
                if targets:
                    try:
                        await self.hass.services.async_call(
                            "homeassistant", "update_entity", {"entity_id": targets}, blocking=False
                        )
                    except Exception:
                        pass
                # Gently tap vehicle refresh button every ~5 minutes only when status/remaining sensors are missing
                if (
                    poll_count % 5 == 0
                    and not self.sensors.get(SENSOR_CLIMATE_STATUS)
                    and not self.sensors.get(SENSOR_CLIMATE_REMAINING)
                    and self.sensors.get(SENSOR_REFRESH)
                ):
                    await self._control_entity(self.sensors[SENSOR_REFRESH], True)
        except asyncio.CancelledError:
            return
