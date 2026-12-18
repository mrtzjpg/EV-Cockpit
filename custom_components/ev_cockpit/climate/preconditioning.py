"""Evening departure weather check and flexible morning preconditioning mixin."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
from typing import Any


from homeassistant.core import Event, callback
from homeassistant.util import dt as dt_util

from ..const import (
    PRECIP_CONDITIONS,
    SENSOR_CLIMATE,
    SENSOR_CLIMATE_TEMP,
    SENSOR_DEFROST_FRONT,
    SENSOR_DEFROST_REAR,
    SENSOR_LOCK,
    SENSOR_SEAT_LEFT,
    SENSOR_SEAT_RIGHT,
    SENSOR_SOC,
)
from ..logic.weather_math import (
    evaluate_weather_for_departure as _eval_weather_dep,
)

from ..util import _parse_iso_to_dt, _safe_float

_LOGGER = logging.getLogger(__name__)


def evaluate_weather_for_departure(
    forecast: list[dict[str, Any]],
    tomorrow_departure: datetime,
    lead_minutes: int,
    frost_threshold: float,
) -> tuple[float | None, bool]:
    """Inspect hourly forecast slots around tomorrow's departure window (any user-chosen time)."""
    return _eval_weather_dep(
        forecast,
        tomorrow_departure,
        lead_minutes,
        frost_threshold,
        precip_conditions=PRECIP_CONDITIONS,
        parse_iso_dt=_parse_iso_to_dt,
    )


class PreconditioningMixin:
    """Evening departure weather check and flexible morning preconditioning mixin."""

    # ------------------------------------------------------------------
    # Optional Evening Weather Check & Flexible Morning Preconditioning
    # ------------------------------------------------------------------
    async def async_run_evening_weather_check(self) -> None:
        """Fetch tomorrow's weather around the user's configured departure time and send actionable prompt."""
        if not self.capabilities.get("climate_control") or not self.has_evening_prompt_config:
            return

        soc = self.get_sensor_float(SENSOR_SOC)
        if soc is not None and soc < float(self.low_battery_climate_guard_soc):
            return

        local_now = dt_util.now()
        dep_time_str = str(self.storage.settings.get("climate_timer_time", "06:30:00"))
        dep_today = self._parse_today_time(local_now, dep_time_str)
        if dep_today is None:
            dep_today = local_now.replace(hour=6, minute=30, second=0, microsecond=0)

        tomorrow_dep = dep_today + timedelta(days=1)
        preheat_dt = tomorrow_dep - timedelta(minutes=self.climate_lead_minutes)
        dep_hhmm = tomorrow_dep.strftime("%H:%M")
        preheat_hhmm = preheat_dt.strftime("%H:%M")

        min_temp: float | None = None
        need_defrost = False
        try:
            resp = await self.hass.services.async_call(
                "weather",
                "get_forecasts",
                {"entity_id": self.weather_entity, "type": "hourly"},
                blocking=True,
                return_response=True,
            )
            forecast_list = (resp or {}).get(self.weather_entity, {}).get("forecast", [])
            min_temp, need_defrost = evaluate_weather_for_departure(
                forecast_list,
                tomorrow_dep,
                self.climate_lead_minutes,
                self.frost_threshold,
            )
        except Exception as err:
            _LOGGER.warning("EV Cockpit (%s): weather.get_forecasts failed: %s", self.vehicle_name, err)

        await self.storage.async_set_setting("climate_timer_defrost", need_defrost)
        self.notify_listeners()

        lang_code = str(getattr(self.hass.config, "language", "en") or "en").lower().split("-")[0]
        if lang_code not in ("de", "en", "fr", "es", "pt"):
            lang_code = "en"
        t_unit = self.temperature_unit
        n_txt = {
            "de": {
                "title": f"{self.vehicle_name} · Vorklimatisierung",
                "temp": f"Min. Temp: {min_temp:.1f} {t_unit}" if min_temp is not None else "Wetterdaten nicht verfügbar",
                "on": "AN",
                "off": "AUS",
                "msg": "Morgen früh ab {pre} vorheizen (Abfahrt {dep})? {temp} · Scheibenheizung: {defrost}",
                "yes": "Ja, {dep} aktivieren",
                "no": "Nein, danke",
            },
            "en": {
                "title": f"{self.vehicle_name} · Preconditioning",
                "temp": f"Min. temp: {min_temp:.1f} {t_unit}" if min_temp is not None else "Weather data unavailable",
                "on": "ON",
                "off": "OFF",
                "msg": "Preheat tomorrow from {pre} (departure {dep})? {temp} · Defrost: {defrost}",
                "yes": "Yes, enable for {dep}",
                "no": "No thanks",
            },
            "fr": {
                "title": f"{self.vehicle_name} · Préconditionnement",
                "temp": f"Temp. min : {min_temp:.1f} {t_unit}" if min_temp is not None else "Données météo indisponibles",
                "on": "ON",
                "off": "OFF",
                "msg": "Préchauffer demain dès {pre} (départ {dep}) ? {temp} · Dégivrage : {defrost}",
                "yes": "Oui, activer pour {dep}",
                "no": "Non merci",
            },
            "es": {
                "title": f"{self.vehicle_name} · Preacondicionamiento",
                "temp": f"Temp. mín: {min_temp:.1f} {t_unit}" if min_temp is not None else "Datos meteorológicos no disponibles",
                "on": "SÍ",
                "off": "NO",
                "msg": "¿Precalentar mañana desde las {pre} (salida {dep})? {temp} · Desempañador: {defrost}",
                "yes": "Sí, activar para {dep}",
                "no": "No, gracias",
            },
            "pt": {
                "title": f"{self.vehicle_name} · Pré-climatização",
                "temp": f"Temp. mín: {min_temp:.1f} {t_unit}" if min_temp is not None else "Dados meteorológicos indisponíveis",
                "on": "SIM",
                "off": "NÃO",
                "msg": "Pré-aquecer amanhã a partir das {pre} (partida {dep})? {temp} · Desembaciador: {defrost}",
                "yes": "Sim, ativar para {dep}",
                "no": "Não, obrigado",
            },
        }[lang_code]

        defrost_part = n_txt["on"] if need_defrost else n_txt["off"]
        msg = n_txt["msg"].format(pre=preheat_hhmm, dep=dep_hhmm, temp=n_txt["temp"], defrost=defrost_part)

        notify_data: dict[str, Any] = {
            "tag": f"ev_cockpit_preheat_{self.entry.entry_id[:8]}",
            "actions": [
                {"action": self._action_preheat_yes, "title": n_txt["yes"].format(dep=dep_hhmm)},
                {"action": self._action_preheat_no, "title": n_txt["no"]},
            ],
        }
        await self._async_send_notify(n_txt["title"], msg, notify_data, sheet="climate")

    @callback
    def _handle_notification_action(self, event: Event) -> None:
        action = str((event.data or {}).get("action") or "")
        if action == self._action_preheat_yes:
            self.hass.async_create_task(self._apply_evening_prompt_response(True))
        elif action == self._action_preheat_no:
            self.hass.async_create_task(self._apply_evening_prompt_response(False))
        elif action == self._action_stop_camp:
            self.hass.async_create_task(self.async_set_camping_mode(False))
        elif action == self._action_stop_climate:
            self.hass.async_create_task(self._async_stop_climate_from_notify())
        elif action == self._action_lock_vehicle:
            self.hass.async_create_task(self._async_lock_vehicle_from_notify())

    async def _async_lock_vehicle_from_notify(self) -> None:
        lock_eid = self.sensors.get(SENSOR_LOCK, "")
        if lock_eid and lock_eid.startswith("lock."):
            try:
                await self.hass.services.async_call("lock", "lock", {"entity_id": lock_eid}, blocking=False)
            except Exception as err:
                _LOGGER.warning("EV Cockpit (%s): Failed locking %s from notify: %s", self.vehicle_name, lock_eid, err)
        self._unlocked_since_ts = None
        if self._unlocked_alert_sent:
            self._unlocked_alert_sent = False
            await self._async_send_notify("", "clear_notification", {"tag": f"ev_cockpit_unlocked_{self.entry.entry_id[:8]}"})

    async def _async_stop_climate_from_notify(self) -> None:
        clim_eid = self.sensors.get(SENSOR_CLIMATE, "")
        if clim_eid:
            await self._control_entity(clim_eid, False)
        await self._async_clear_live_climate_notification()

    async def _apply_evening_prompt_response(self, activate: bool) -> None:
        if activate:
            soc = self.get_sensor_float(SENSOR_SOC)
            if soc is not None and soc < float(self.low_battery_climate_guard_soc):
                return
            await self.storage.async_set_setting("climate_timer_active", True)
        else:
            await self.storage.async_set_setting("climate_timer_active", False)
        self.notify_listeners()

    async def _trigger_morning_climate(self) -> None:
        """Apply climate timer presets (temp, seats, defrost) sequentially and start vehicle climate."""
        _LOGGER.info("EV Cockpit (%s): executing scheduled climate preconditioning", self.vehicle_name)
        target_temp = _safe_float(self.storage.settings.get("climate_timer_temp"))
        temp_eid = self.sensors.get(SENSOR_CLIMATE_TEMP)
        clim_eid = self.sensors.get(SENSOR_CLIMATE, "")
        if target_temp is not None:
            if self.is_fahrenheit and target_temp <= 40.0:
                target_temp = round(target_temp * 9.0 / 5.0 + 32.0, 1)
            if temp_eid and temp_eid.startswith(("number.", "input_number.")):
                try:
                    await self.hass.services.async_call(
                        temp_eid.split(".", 1)[0],
                        "set_value",
                        {"entity_id": temp_eid, "value": target_temp},
                        blocking=True,
                    )
                    await asyncio.sleep(0.3)
                except Exception as err:
                    _LOGGER.warning("EV Cockpit (%s): setting target temp on %s failed: %s", self.vehicle_name, temp_eid, err)
            elif clim_eid.startswith("climate."):
                try:
                    await self.hass.services.async_call(
                        "climate",
                        "set_temperature",
                        {"entity_id": clim_eid, "temperature": target_temp},
                        blocking=True,
                    )
                    await asyncio.sleep(0.3)
                except Exception as err:
                    _LOGGER.warning("EV Cockpit (%s): climate.set_temperature on %s failed: %s", self.vehicle_name, clim_eid, err)

        seat_opt = str(self.storage.settings.get("climate_timer_seat") or "off")
        for key in (SENSOR_SEAT_LEFT, SENSOR_SEAT_RIGHT):
            eid = self.sensors.get(key)
            if not eid:
                continue
            domain = eid.split(".", 1)[0]
            try:
                if domain in ("select", "input_select"):
                    await self.hass.services.async_call(
                        domain, "select_option", {"entity_id": eid, "option": seat_opt}, blocking=True
                    )
                    await asyncio.sleep(0.25)
                elif domain in ("switch", "input_boolean"):
                    turn_on = seat_opt.lower() not in ("off", "none", "0", "aus", "")
                    await self._control_entity(eid, turn_on)
                    await asyncio.sleep(0.25)
            except Exception as err:
                _LOGGER.warning("EV Cockpit (%s): seat control %s failed: %s", self.vehicle_name, eid, err)

        need_defrost = bool(self.storage.settings.get("climate_timer_defrost", False))
        for key in (SENSOR_DEFROST_FRONT, SENSOR_DEFROST_REAR):
            eid = self.sensors.get(key)
            if eid:
                await self._control_entity(eid, need_defrost)
                await asyncio.sleep(0.25)

        if clim_eid:
            await self._control_entity(clim_eid, True)

        await self.storage.async_set_setting("climate_timer_active", False)
        self.notify_listeners()
