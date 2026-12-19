"""Live climate preconditioning notification updater mixin."""
from __future__ import annotations

import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    SENSOR_CLIMATE,
    SENSOR_CLIMATE_TEMP,
    SENSOR_DEFROST_FRONT,
    SENSOR_DEFROST_REAR,
    SENSOR_SEAT_LEFT,
    SENSOR_SEAT_RIGHT,
    SENSOR_SOC,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class ClimateNotificationMixin:
    """Live climate preconditioning notification updater mixin."""

    def _get_climate_temps_for_notify(self) -> tuple[float | None, float | None]:
        """Return (target_temp, current_cabin_temp) in the user display unit."""
        target_temp = self.get_sensor_float(SENSOR_CLIMATE_TEMP)
        cabin_temp: float | None = None
        clim_eid = self.sensors.get(SENSOR_CLIMATE, "")
        if clim_eid:
            st = self.hass.states.get(clim_eid)
            if st:
                if target_temp is None:
                    target_temp = _safe_float(st.attributes.get("temperature"))
                cabin_temp = _safe_float(st.attributes.get("current_temperature"))
        return target_temp, cabin_temp

    async def _async_clear_live_climate_notification(self) -> None:
        if not self.notify_service:
            self._live_climate_notify_active = False
            self._last_live_climate_notify_sig = None
            return
        if not self._live_climate_notify_active:
            return
        tag = f"ev_cockpit_live_climate_{self.entry.entry_id[:8]}"
        await self._async_send_notify("", "clear_notification", {"tag": tag})
        self._live_climate_notify_active = False
        self._last_live_climate_notify_sig = None

    async def _async_update_live_climate_notification(self, force: bool = False) -> None:
        """Send or silently update the live Climate / Camping Mode notification on the Companion App."""
        if not self.live_climate_notify or not self.notify_service:
            return
        camp_on = bool(self.capabilities.get("camping_mode") and self.storage.settings.get("camping_mode"))
        clim_on = self.is_climate_active()
        if not camp_on and not clim_on:
            if self._live_climate_notify_active:
                await self._async_clear_live_climate_notification()
            return

        now = dt_util.now()
        now_ts = now.timestamp()
        lang = self._lang_code()
        t_unit = "°F" if self.is_fahrenheit else "°C"
        fmt_t = lambda v: (f"{v:.0f}" if self.is_fahrenheit else (f"{v:.1f}".replace(".", ",") if lang in ("de", "fr", "es", "pt") else f"{v:.1f}")) + f" {t_unit}"
        fmt_d = lambda v: f"{v:.1f}".replace(".", ",") if lang in ("de", "fr", "es", "pt") else f"{v:.1f}"
        target_temp, cabin_temp = self._get_climate_temps_for_notify()
        soc = self.get_sensor_float(SENSOR_SOC)
        soc_int = int(round(soc)) if soc is not None else None

        tag = f"ev_cockpit_live_climate_{self.entry.entry_id[:8]}"
        is_first = not self._live_climate_notify_active
        stop_lbl = {"de": "Stoppen", "en": "Stop", "fr": "Arrêter", "es": "Detener", "pt": "Parar"}[lang]

        if camp_on:
            min_soc = max(5, min(80, int(round(float(self.storage.settings.get("camping_min_soc", 20))))))
            interval_min = max(5, int(self.storage.settings.get("camping_interval", 15)))
            sig = ("camp", soc_int, min_soc, interval_min, round(target_temp, 1) if target_temp is not None else None)
            if (
                not force
                and self._live_climate_notify_active
                and (
                    (now_ts - self._last_live_climate_notify_ts) < 60.0
                    or (self._last_live_climate_notify_sig == sig and (now_ts - self._last_live_climate_notify_ts) < 900.0)
                )
            ):
                return

            t_suffix = f" ({fmt_t(target_temp)})" if target_temp is not None else ""
            title = {
                "de": f"{self.vehicle_name} · Camping-Modus aktiv{t_suffix}",
                "en": f"{self.vehicle_name} · Camping Mode Active{t_suffix}",
                "fr": f"{self.vehicle_name} · Mode Camping actif{t_suffix}",
                "es": f"{self.vehicle_name} · Modo Camping activo{t_suffix}",
                "pt": f"{self.vehicle_name} · Modo Camping ativo{t_suffix}",
            }[lang]
            parts: list[str] = []
            if soc_int is not None:
                parts.append({"de": f"{soc_int} % Akku", "en": f"{soc_int}% battery", "fr": f"{soc_int} % batterie", "es": f"{soc_int} % batería", "pt": f"{soc_int} % bateria"}[lang])
            parts.append(
                {
                    "de": f"Auto-Neustart · Schutz < {min_soc} %",
                    "en": f"Auto-restart · Guard < {min_soc}%",
                    "fr": f"Relance auto · Seuil < {min_soc} %",
                    "es": f"Reinicio auto · Límite < {min_soc} %",
                    "pt": f"Reinício auto · Proteção < {min_soc} %",
                }[lang]
                if (self.sensors.get("climate_status_entity") or self.sensors.get("climate_remaining_entity"))
                else {
                    "de": f"Neustart alle {interval_min} Min · Schutz < {min_soc} %",
                    "en": f"Restart every {interval_min} min · Guard < {min_soc}%",
                    "fr": f"Relance toutes les {interval_min} min · Seuil < {min_soc} %",
                    "es": f"Reinicio cada {interval_min} min · Límite < {min_soc} %",
                    "pt": f"Reinício a cada {interval_min} min · Proteção < {min_soc} %",
                }[lang]
            )
            camp_end_ts = float(self.storage.settings.get("camping_end_ts") or 0.0)
            if camp_end_ts > now_ts:
                end_hhmm = dt_util.as_local(dt_util.utc_from_timestamp(camp_end_ts)).strftime("%H:%M")
                parts.append({"de": f"bis {end_hhmm}", "en": f"until {end_hhmm}", "fr": f"jusqu'à {end_hhmm}", "es": f"hasta {end_hhmm}", "pt": f"até {end_hhmm}"}[lang])
            message = " · ".join(parts)
            notify_data: dict[str, Any] = {
                "tag": tag,
                "live_update": True,
                "sticky": True,
                "persistent": True,
                "alert_once": True,
                "importance": "default" if is_first else "low",
                "notification_icon": "mdi:tent",
                "channel": "ev_cockpit_live_climate",
                "actions": [{"action": self._action_stop_camp, "title": stop_lbl}],
            }
            if soc_int is not None:
                notify_data["progress"] = max(0, min(100, soc_int))
                notify_data["progress_max"] = 100
                notify_data["critical_text"] = f"{soc_int}%"
                notify_data["progress_points"] = [{"position": min_soc, "color": "#f59e0b"}]
        else:
            sess = self._active_climate
            start_ts = float(sess.get("start_ts") or now_ts) if sess else now_ts
            dur_min = max(0, int(round((now_ts - start_ts) / 60.0)))
            grid_powered = bool(self.is_charging() or (sess and sess.get("was_charging")))
            est_kwh = 0.0
            if not grid_powered and sess:
                s0 = _safe_float(sess.get("start_soc"))
                if s0 is not None and soc is not None and s0 > soc:
                    est_kwh = round(((s0 - soc) / 100.0) * self.battery_capacity_kwh, 1)
                elif dur_min >= 1:
                    est_kwh = round((dur_min / 60.0) * 3.0, 1)
            defrost_on = self._is_comfort_entity_active(SENSOR_DEFROST_FRONT) or self._is_comfort_entity_active(SENSOR_DEFROST_REAR)
            seats_on = self._is_comfort_entity_active(SENSOR_SEAT_LEFT) or self._is_comfort_entity_active(SENSOR_SEAT_RIGHT)
            sig = (
                "climate",
                round(target_temp, 1) if target_temp is not None else None,
                int(round(cabin_temp)) if cabin_temp is not None else None,
                int(dur_min // 2),
                grid_powered,
                defrost_on,
                seats_on,
            )
            if (
                not force
                and self._live_climate_notify_active
                and (
                    (now_ts - self._last_live_climate_notify_ts) < 60.0
                    or (self._last_live_climate_notify_sig == sig and (now_ts - self._last_live_climate_notify_ts) < 900.0)
                )
            ):
                return

            title = {
                "de": f"{self.vehicle_name} · Vorklimatisierung läuft",
                "en": f"{self.vehicle_name} · Climate Preconditioning",
                "fr": f"{self.vehicle_name} · Préconditionnement actif",
                "es": f"{self.vehicle_name} · Climatización activa",
                "pt": f"{self.vehicle_name} · Pré-climatização ativa",
            }[lang]
            parts = []
            if target_temp is not None:
                parts.append({"de": f"Ziel {fmt_t(target_temp)}", "en": f"Target {fmt_t(target_temp)}", "fr": f"Cible {fmt_t(target_temp)}", "es": f"Objetivo {fmt_t(target_temp)}", "pt": f"Alvo {fmt_t(target_temp)}"}[lang])
            run_until_ts = float(self.storage.settings.get("climate_run_until_ts") or 0.0)
            veh_rem_min = self.get_climate_remaining_min()
            if run_until_ts > now_ts:
                until_hhmm = dt_util.as_local(dt_util.utc_from_timestamp(run_until_ts)).strftime("%H:%M")
                parts.append({"de": f"bis {until_hhmm}", "en": f"until {until_hhmm}", "fr": f"jusqu'à {until_hhmm}", "es": f"hasta {until_hhmm}", "pt": f"até {until_hhmm}"}[lang])
            elif veh_rem_min is not None and veh_rem_min >= 1.0:
                rm_i = int(round(veh_rem_min))
                parts.append({"de": f"noch {rm_i} Min.", "en": f"{rm_i} min left", "fr": f"{rm_i} min rest.", "es": f"quedan {rm_i} min", "pt": f"faltam {rm_i} min"}[lang])
            if cabin_temp is not None:
                parts.append({"de": f"Innen {fmt_t(cabin_temp)}", "en": f"Cabin {fmt_t(cabin_temp)}", "fr": f"Habitacle {fmt_t(cabin_temp)}", "es": f"Interior {fmt_t(cabin_temp)}", "pt": f"Interior {fmt_t(cabin_temp)}"}[lang])
            if grid_powered:
                parts.append({"de": "Am Stromkabel", "en": "On wallbox/grid", "fr": "Sur secteur", "es": "Con cable", "pt": "Na wallbox/rede"}[lang])
            elif est_kwh >= 0.1:
                parts.append(f"−{fmt_d(est_kwh)} kWh")
            if defrost_on:
                parts.append({"de": "Scheibenheizung", "en": "Defrost", "fr": "Dégivrage", "es": "Desempañador", "pt": "Desembaciador"}[lang])
            if seats_on:
                parts.append({"de": "Sitzheizung", "en": "Seat heating", "fr": "Sièges chauffants", "es": "Asientos", "pt": "Bancos"}[lang])
            if not parts:
                parts.append({"de": "Aktiv", "en": "Active", "fr": "Actif", "es": "Activo", "pt": "Ativo"}[lang])
            message = " · ".join(parts)
            notify_data = {
                "tag": tag,
                "live_update": True,
                "sticky": True,
                "persistent": True,
                "alert_once": True,
                "importance": "default" if is_first else "low",
                "notification_icon": "mdi:fan",
                "channel": "ev_cockpit_live_climate",
                "chronometer": True,
                "when": int(start_ts),
                "when_relative": True,
                "actions": [{"action": self._action_stop_climate, "title": stop_lbl}],
            }
            if target_temp is not None:
                notify_data["critical_text"] = fmt_t(target_temp)

        if await self._async_send_notify(title, message, notify_data, sheet="climate"):
            self._live_climate_notify_active = True
            self._last_live_climate_notify_ts = now_ts
            self._last_live_climate_notify_sig = sig
