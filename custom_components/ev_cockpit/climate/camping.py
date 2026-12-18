"""Entity control helper and Camping Mode background loop mixin."""
from __future__ import annotations

import asyncio
import logging
from typing import Any



from ..const import (
    SENSOR_CLIMATE,
    SENSOR_SOC,
)


_LOGGER = logging.getLogger(__name__)


class CampingMixin:
    """Entity control helper and Camping Mode background loop mixin."""

    # ------------------------------------------------------------------
    # Entity control helper
    # ------------------------------------------------------------------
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
    # Camping Mode background loop
    # ------------------------------------------------------------------
    async def async_set_camping_mode(self, enabled: bool) -> None:
        if not self.capabilities.get("camping_mode"):
            return
        await self.storage.async_set_setting("camping_mode", enabled)
        self._cancel_task(self._camping_task)
        self._camping_task = None

        if enabled:
            self._start_camping_loop()
            if self.live_climate_notify and self.notify_service:
                await self._async_update_live_climate_notification(force=True)
        else:
            await self._control_entity(self.sensors.get(SENSOR_CLIMATE, ""), False)
            if self._live_climate_notify_active:
                await self._async_clear_live_climate_notification()
        self.notify_listeners()

    def _start_camping_loop(self) -> None:
        self._cancel_task(self._camping_task)
        self._camping_task = self.hass.async_create_task(self._camping_loop())

    async def _camping_loop(self) -> None:
        climate_eid = self.sensors.get(SENSOR_CLIMATE, "")
        soc_eid = self.sensors.get(SENSOR_SOC, "")
        if not climate_eid:
            return

        try:
            while self.storage.settings.get("camping_mode"):
                soc = self.get_sensor_float(SENSOR_SOC)
                min_soc = float(self.storage.settings.get("camping_min_soc", 20))
                if soc is not None and soc <= min_soc:
                    await self._control_entity(climate_eid, False)
                    await self.storage.async_set_setting("camping_mode", False)
                    await self._async_clear_live_climate_notification()
                    if self.live_climate_notify and self.notify_service:
                        lang = self._lang_code()
                        g_title = {
                            "de": f"{self.vehicle_name} · Camping-Modus gestoppt",
                            "en": f"{self.vehicle_name} · Camping Mode Stopped",
                            "fr": f"{self.vehicle_name} · Mode Camping arrêté",
                            "es": f"{self.vehicle_name} · Modo Camping detenido",
                            "pt": f"{self.vehicle_name} · Modo Camping parado",
                        }[lang]
                        g_msg = {
                            "de": f"Akku-Schutzgrenze erreicht ({int(round(soc))} % ≤ {int(round(min_soc))} %) – Klimatisierung automatisch ausgeschaltet.",
                            "en": f"Battery guard reached ({int(round(soc))}% ≤ {int(round(min_soc))}%) – climate turned off automatically.",
                            "fr": f"Seuil batterie atteint ({int(round(soc))} % ≤ {int(round(min_soc))} %) – climatisation arrêtée.",
                            "es": f"Límite de batería alcanzado ({int(round(soc))} % ≤ {int(round(min_soc))} %) – clima apagado.",
                            "pt": f"Limite da bateria atingido ({int(round(soc))} % ≤ {int(round(min_soc))} %) – climatização desligada.",
                        }[lang]
                        g_data: dict[str, Any] = {
                            "tag": f"ev_cockpit_camp_guard_{self.entry.entry_id[:8]}",
                            "notification_icon": "mdi:battery-alert",
                        }
                        await self._async_send_notify(g_title, g_msg, g_data, sheet="climate")
                    self.notify_listeners()
                    return

                await self._control_entity(climate_eid, True)
                if self.live_climate_notify and self.notify_service:
                    await self._async_update_live_climate_notification(force=False)
                interval_min = max(5, int(self.storage.settings.get("camping_interval", 15)))
                await asyncio.sleep(interval_min * 60)

                targets = [eid for eid in (soc_eid, climate_eid) if eid]
                if targets:
                    try:
                        await self.hass.services.async_call(
                            "homeassistant", "update_entity", {"entity_id": targets}, blocking=False
                        )
                    except Exception:
                        pass
        except asyncio.CancelledError:
            return
