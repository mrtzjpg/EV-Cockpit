"""Runtime manager for EV Cockpit: trips, charges, AC/DC polling, ABRP sync, Camping Mode & Weather Preconditioning."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import (
    ABRP_TELEMETRY_URL,
    CHARGING_STATES,
    CONF_ABRP_API_KEY,
    CONF_ABRP_ENABLED,
    CONF_ABRP_INTERVAL,
    CONF_ABRP_TOKEN,
    CONF_AC_POLL_INTERVAL,
    CONF_AVG_PRICE,
    CONF_BATTERY_CAPACITY,
    CONF_CLIMATE_LEAD_MINUTES,
    CONF_DC_POLL_INTERVAL,
    CONF_DRIVING_POLL_INTERVAL,
    CONF_DRIVING_POLLING,
    CONF_DYNAMIC_POLLING,
    CONF_EVENING_PROMPT_ENABLED,
    CONF_EVENING_PROMPT_TIME,
    CONF_FROST_THRESHOLD,
    CONF_MONTHLY_ABO,
    CONF_NOTIFICATION_URL,
    CONF_NOTIFY_SERVICE,
    CONF_SENSORS,
    CONF_VEHICLE_DEVICE_ID,
    CONF_VEHICLE_NAME,
    CONF_WEATHER_ENTITY,
    DEFAULT_ABRP_API_KEY,
    DEFAULT_ABRP_ENABLED,
    DEFAULT_ABRP_INTERVAL,
    DEFAULT_AC_POLL_INTERVAL,
    DEFAULT_AVG_PRICE,
    DEFAULT_BATTERY_CAPACITY,
    DEFAULT_CLIMATE_LEAD_MINUTES,
    DEFAULT_DC_POLL_INTERVAL,
    DEFAULT_DRIVING_POLL_INTERVAL,
    DEFAULT_DRIVING_POLLING,
    DEFAULT_DYNAMIC_POLLING,
    DEFAULT_EVENING_PROMPT_ENABLED,
    DEFAULT_EVENING_PROMPT_TIME,
    DEFAULT_FROST_THRESHOLD,
    DEFAULT_MONTHLY_ABO,
    DEFAULT_NOTIFICATION_URL,
    DOMAIN,
    KM_PER_MILE,
    get_currency_symbol,
    IGNITION_OFF_STATES,
    IGNITION_ON_STATES,
    PLUGGED_STATES,
    PRECIP_CONDITIONS,
    SENSOR_CHARGE_LOG,
    SENSOR_CHARGE_PAUSE,
    SENSOR_CHARGE_SWITCH,
    SENSOR_CHARGING,
    SENSOR_CLIMATE,
    SENSOR_CLIMATE_TEMP,
    SENSOR_DEFROST_FRONT,
    SENSOR_DEFROST_REAR,
    SENSOR_IGNITION,
    SENSOR_LOCATION,
    SENSOR_ODOMETER,
    SENSOR_PLUG,
    SENSOR_POWER,
    SENSOR_SEAT_LEFT,
    SENSOR_SEAT_RIGHT,
    SENSOR_SOC,
    VERSION,
)
from .discovery import compute_capabilities
from .storage import EvCockpitStorage

_LOGGER = logging.getLogger(__name__)


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        f = float(val)
        return f if f == f else None
    except (TypeError, ValueError):
        return None


def _parse_iso_to_dt(val: Any) -> datetime | None:
    if not val:
        return None
    try:
        dt = dt_util.parse_datetime(str(val))
        return dt_util.as_local(dt) if dt else None
    except Exception:
        return None


def evaluate_weather_for_departure(
    forecast: list[dict[str, Any]],
    tomorrow_departure: datetime,
    lead_minutes: int,
    frost_threshold: float,
) -> tuple[float | None, bool]:
    """Inspect hourly forecast slots around tomorrow's departure window (any user-chosen time)."""
    win_start = tomorrow_departure - timedelta(minutes=lead_minutes + 60)
    win_end = tomorrow_departure + timedelta(minutes=30)

    matched: list[dict[str, Any]] = []
    for item in forecast or []:
        dt = _parse_iso_to_dt(item.get("datetime"))
        if dt is None:
            continue
        if win_start <= dt <= win_end:
            matched.append(item)

    # Fallback: closest slot to tomorrow's departure if hourly boundaries differ
    if not matched and forecast:
        best_item = None
        best_diff = timedelta(hours=4)
        for item in forecast:
            dt = _parse_iso_to_dt(item.get("datetime"))
            if dt is None:
                continue
            diff = abs(dt - tomorrow_departure)
            if diff < best_diff:
                best_diff = diff
                best_item = item
        if best_item:
            matched.append(best_item)

    if not matched:
        return None, False

    temps = [t for t in (_safe_float(x.get("temperature")) for x in matched) if t is not None]
    min_temp = round(min(temps), 1) if temps else None

    has_precip = False
    for item in matched:
        precip = _safe_float(item.get("precipitation")) or 0.0
        cond = str(item.get("condition") or "").strip().lower()
        if precip > 0.0 or cond in PRECIP_CONDITIONS:
            has_precip = True
            break

    need_defrost = bool((min_temp is not None and min_temp <= frost_threshold) or has_precip)
    return min_temp, need_defrost


class EvCockpitManager:
    """Manages state tracking, recording, adaptive AC/DC polling, ABRP sync, Camping Mode & Weather Preconditioning."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.storage = EvCockpitStorage(hass, entry.entry_id)

        merged = {**entry.data, **entry.options}
        self.vehicle_device_id: str = merged.get(CONF_VEHICLE_DEVICE_ID, "")
        self.vehicle_name: str = merged.get(CONF_VEHICLE_NAME) or entry.title or "EV Cockpit"
        self.battery_capacity_kwh: float = float(merged.get(CONF_BATTERY_CAPACITY, DEFAULT_BATTERY_CAPACITY))
        self.avg_price_per_kwh: float = float(merged.get(CONF_AVG_PRICE, DEFAULT_AVG_PRICE))
        self.monthly_abo_cost: float = float(merged.get(CONF_MONTHLY_ABO, DEFAULT_MONTHLY_ABO))

        self.dynamic_charge_polling: bool = bool(merged.get(CONF_DYNAMIC_POLLING, DEFAULT_DYNAMIC_POLLING))
        self.dc_poll_interval: int = max(15, int(merged.get(CONF_DC_POLL_INTERVAL, DEFAULT_DC_POLL_INTERVAL)))
        self.ac_poll_interval: int = max(60, int(merged.get(CONF_AC_POLL_INTERVAL, DEFAULT_AC_POLL_INTERVAL)))
        self.driving_polling: bool = bool(merged.get(CONF_DRIVING_POLLING, DEFAULT_DRIVING_POLLING))
        self.driving_poll_interval: int = max(60, int(merged.get(CONF_DRIVING_POLL_INTERVAL, DEFAULT_DRIVING_POLL_INTERVAL)))

        # Optional ABRP config
        self._cfg_abrp_enabled: bool = bool(merged.get(CONF_ABRP_ENABLED, DEFAULT_ABRP_ENABLED))
        self.abrp_token: str = str(merged.get(CONF_ABRP_TOKEN) or "").strip()
        self.abrp_api_key: str = str(merged.get(CONF_ABRP_API_KEY) or DEFAULT_ABRP_API_KEY).strip() or DEFAULT_ABRP_API_KEY
        self.abrp_interval: int = max(30, int(merged.get(CONF_ABRP_INTERVAL, DEFAULT_ABRP_INTERVAL)))

        # Optional Evening Weather Check & Morning Preconditioning config
        self._cfg_evening_enabled: bool = bool(merged.get(CONF_EVENING_PROMPT_ENABLED, DEFAULT_EVENING_PROMPT_ENABLED))
        self._cfg_evening_time: str = str(merged.get(CONF_EVENING_PROMPT_TIME) or DEFAULT_EVENING_PROMPT_TIME)
        self.weather_entity: str = str(merged.get(CONF_WEATHER_ENTITY) or "").strip()
        self.notify_service: str = str(merged.get(CONF_NOTIFY_SERVICE) or "").strip()
        self.frost_threshold: float = float(merged.get(CONF_FROST_THRESHOLD, DEFAULT_FROST_THRESHOLD))
        self.climate_lead_minutes: int = max(5, min(90, int(merged.get(CONF_CLIMATE_LEAD_MINUTES, DEFAULT_CLIMATE_LEAD_MINUTES))))
        self.notification_url: str = str(merged.get(CONF_NOTIFICATION_URL) or DEFAULT_NOTIFICATION_URL).strip()

        raw_sensors = merged.get(CONF_SENSORS) or {}
        self.sensors: dict[str, str] = {k: v for k, v in raw_sensors.items() if isinstance(v, str) and v}
        self.capabilities: dict[str, bool] = compute_capabilities(self.sensors, hass=hass)

        # Unique mobile notification action IDs per vehicle
        short_id = entry.entry_id[:8].upper()
        self._action_preheat_yes = f"EV_COCKPIT_PREHEAT_YES_{short_id}"
        self._action_preheat_no = f"EV_COCKPIT_PREHEAT_NO_{short_id}"

        self.helper_entities: dict[str, str] = {}
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[Callable[[], None]] = []

        # Live tracking state
        self._active_trip: dict[str, Any] | None = None
        self._trip_close_task: asyncio.Task | None = None
        self._drive_poll_task: asyncio.Task | None = None
        self._active_charge: dict[str, Any] | None = None
        self._charge_poll_task: asyncio.Task | None = None
        self._camping_task: asyncio.Task | None = None
        self._last_climate_timer_day: str = ""
        self._last_evening_prompt_day: str = ""
        self._last_charge_timer_day: str = ""
        self._last_odo_val: float | None = None
        self._last_charge_log_key: str = ""
        self._ha_limit_triggered_in_session: bool = False
        self._last_abrp_sent_ts: float = 0.0

    @property
    def has_abrp_config(self) -> bool:
        return bool(self.abrp_token)

    @property
    def has_evening_prompt_config(self) -> bool:
        return bool(self.weather_entity and self.notify_service)

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.entry.entry_id)},
            name=f"{self.vehicle_name} (EV Cockpit)",
            manufacturer="EV Cockpit",
            model="Virtual EV Controller",
            sw_version=VERSION,
        )

    @property
    def cockpit_device_id(self) -> str:
        dev_reg = dr.async_get(self.hass)
        dev = dev_reg.async_get_device(identifiers={(DOMAIN, self.entry.entry_id)})
        return dev.id if dev else ""

    def register_helper_entity(self, role_key: str, entity_id: str) -> None:
        self.helper_entities[role_key] = entity_id

    def add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)

        def _remove() -> None:
            if cb in self._listeners:
                self._listeners.remove(cb)

        return _remove

    def notify_listeners(self) -> None:
        for cb in list(self._listeners):
            try:
                cb()
            except Exception:
                _LOGGER.exception("Error notifying EV Cockpit listener")

    async def async_start(self) -> None:
        """Load storage, sync config toggles, and bind all listeners & background tasks."""
        await self.storage.async_load()
        self._last_odo_val = self.get_odometer_km()

        # Sync config/options values for ABRP & Evening Prompt into persistent settings
        dirty = False
        if self.has_abrp_config and self.storage.settings.get("abrp_enabled") != self._cfg_abrp_enabled:
            self.storage.settings["abrp_enabled"] = self._cfg_abrp_enabled
            dirty = True
        if self.has_evening_prompt_config:
            if self.storage.settings.get("evening_prompt_enabled") != self._cfg_evening_enabled:
                self.storage.settings["evening_prompt_enabled"] = self._cfg_evening_enabled
                dirty = True
            if self._cfg_evening_time and self.storage.settings.get("evening_prompt_time") != self._cfg_evening_time:
                self.storage.settings["evening_prompt_time"] = self._cfg_evening_time
                dirty = True
        if dirty:
            await self.storage.async_save()

        # Import initial charge log entry if storage is still empty
        init_log = self.extract_charge_log_entry()
        if init_log:
            self._last_charge_log_key = str(init_log.get("_log_key", ""))
            if not self.storage.charges and init_log.get("kwh", 0) >= 1.0:
                clean = {k: v for k, v in init_log.items() if not k.startswith("_")}
                await self.storage.async_add_charge(clean)

        watched = [
            eid
            for eid in (
                self.sensors.get(SENSOR_SOC),
                self.sensors.get(SENSOR_ODOMETER),
                self.sensors.get(SENSOR_IGNITION),
                self.sensors.get(SENSOR_CHARGING),
                self.sensors.get(SENSOR_PLUG),
                self.sensors.get(SENSOR_POWER),
                self.sensors.get(SENSOR_CHARGE_LOG),
                self.sensors.get(SENSOR_LOCATION),
            )
            if eid
        ]
        if watched:
            self._unsubs.append(
                async_track_state_change_event(self.hass, watched, self._handle_vehicle_event)
            )

        self._unsubs.append(
            async_track_time_interval(self.hass, self._handle_minute_tick, timedelta(minutes=1))
        )

        # Optional ABRP periodic telemetry timer
        if self.has_abrp_config:
            self._unsubs.append(
                async_track_time_interval(
                    self.hass,
                    self._handle_abrp_tick,
                    timedelta(seconds=self.abrp_interval),
                )
            )

        # Listen for mobile notification responses (Yes/No on evening preconditioning prompt)
        if self.capabilities.get("climate_control"):
            self._unsubs.append(
                self.hass.bus.async_listen(
                    "mobile_app_notification_action",
                    self._handle_notification_action,
                )
            )

        if self.is_charging():
            self._on_charge_or_soc_change()

        if self.is_ignition_on():
            self._start_trip()

        if self.capabilities.get("camping_mode") and self.storage.settings.get("camping_mode"):
            self._start_camping_loop()

    async def async_stop(self) -> None:
        """Clean up all listeners and background tasks."""
        for unsub in self._unsubs:
            try:
                unsub()
            except Exception:
                pass
        self._unsubs.clear()
        self._cancel_task(self._camping_task)
        self._camping_task = None
        self._cancel_task(self._trip_close_task)
        self._trip_close_task = None
        self._cancel_task(self._drive_poll_task)
        self._drive_poll_task = None
        self._cancel_task(self._charge_poll_task)
        self._charge_poll_task = None

    @staticmethod
    def _cancel_task(task: asyncio.Task | None) -> None:
        if task and not task.done():
            task.cancel()

    # ------------------------------------------------------------------
    # Live vehicle reading helpers
    # ------------------------------------------------------------------
    @property
    def is_imperial_distance(self) -> bool:
        unit = str(getattr(self.hass.config.units, "length_unit", "km") or "km").strip().lower()
        return unit in ("mi", "mile", "miles")

    @property
    def temperature_unit(self) -> str:
        return str(getattr(self.hass.config.units, "temperature_unit", "°C") or "°C")

    @property
    def is_fahrenheit(self) -> bool:
        return self.temperature_unit.endswith("F")

    @property
    def currency_code(self) -> str:
        return str(getattr(self.hass.config, "currency", "EUR") or "EUR").strip().upper()

    @property
    def currency_symbol(self) -> str:
        return get_currency_symbol(self.currency_code)

    def get_sensor_float(self, sensor_key: str) -> float | None:
        eid = self.sensors.get(sensor_key)
        if not eid:
            return None
        st = self.hass.states.get(eid)
        return _safe_float(st.state) if st else None

    def get_odometer_km(self) -> float | None:
        eid = self.sensors.get(SENSOR_ODOMETER)
        if not eid:
            return None
        st = self.hass.states.get(eid)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement", "")).strip().lower()
        if unit in ("mi", "mile", "miles"):
            return val * KM_PER_MILE
        return val

    def get_charge_power_kw(self) -> float:
        power_eid = self.sensors.get(SENSOR_POWER)
        if power_eid:
            st = self.hass.states.get(power_eid)
            if st:
                val = _safe_float(st.state)
                if val is not None:
                    unit = str(st.attributes.get("unit_of_measurement", "")).strip().lower()
                    return round(val / 1000.0 if unit in ("w", "watt") else val, 2)
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st:
                for attr_name in ("chargePowerKw", "charging_power", "charge_power", "chargePower", "chargingPowerKw"):
                    val = _safe_float(st.attributes.get(attr_name))
                    if val is not None:
                        return round(val / 1000.0 if val > 500 else val, 2)
        return 0.0

    def get_charging_type_hint(self) -> str:
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st:
                raw = st.attributes.get("chargingType") or st.attributes.get("chargerType") or st.attributes.get("charging_type")
                if raw:
                    return str(raw).strip().upper()
        return ""

    def is_charging(self) -> bool:
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st:
                for raw in (
                    st.state,
                    st.attributes.get("chargingStatus"),
                    st.attributes.get("charging_status"),
                ):
                    if raw is not None and str(raw).strip().lower() in CHARGING_STATES:
                        return True
        return self.get_charge_power_kw() > 0.5

    def is_plugged(self) -> bool:
        if self.is_charging():
            return True
        plug_eid = self.sensors.get(SENSOR_PLUG)
        if plug_eid:
            st = self.hass.states.get(plug_eid)
            if st and str(st.state).strip().lower() in PLUGGED_STATES:
                return True
        return False

    def is_dc_charging_now(self) -> bool:
        kw = self.get_charge_power_kw()
        ctype = self.get_charging_type_hint()
        if any(tok in ctype for tok in ("DC", "FAST", "HPC", "CCS", "SUPER")):
            return True
        if "AC" in ctype and kw > 0.5 and kw <= 22.5:
            return False
        return kw > 22.0 or kw <= 0.1

    def is_ignition_on(self) -> bool:
        ign_eid = self.sensors.get(SENSOR_IGNITION)
        if not ign_eid:
            return False
        st = self.hass.states.get(ign_eid)
        return bool(st and str(st.state).strip().lower() in IGNITION_ON_STATES)

    def get_gps_coords(self) -> list[float] | None:
        loc_eid = self.sensors.get(SENSOR_LOCATION)
        if not loc_eid:
            return None
        st = self.hass.states.get(loc_eid)
        if not st:
            return None
        lat = _safe_float(st.attributes.get("latitude"))
        lon = _safe_float(st.attributes.get("longitude"))
        if lat is not None and lon is not None:
            return [round(lat, 5), round(lon, 5)]
        return None

    # ------------------------------------------------------------------
    # Optional ABRP Telemetry Sync
    # ------------------------------------------------------------------
    def build_abrp_tlm_payload(self) -> dict[str, Any] | None:
        soc = self.get_sensor_float(SENSOR_SOC)
        if soc is None:
            return None

        tlm: dict[str, Any] = {
            "utc": int(dt_util.utcnow().timestamp()),
            "soc": round(soc, 1),
            "is_charging": 1 if self.is_charging() else 0,
        }

        kw = self.get_charge_power_kw()
        if kw > 0.1:
            tlm["power"] = -round(kw, 2)  # ABRP convention: negative = charging
            tlm["is_dcfc"] = 1 if self.is_dc_charging_now() else 0

        coords = self.get_gps_coords()
        if coords:
            tlm["lat"] = coords[0]
            tlm["lon"] = coords[1]

        odo = self.get_odometer_km()
        if odo is not None and odo > 0:
            tlm["odometer"] = round(odo, 1)

        ign_eid = self.sensors.get(SENSOR_IGNITION)
        if ign_eid:
            st = self.hass.states.get(ign_eid)
            if st:
                low = str(st.state).strip().lower()
                if low in IGNITION_OFF_STATES:
                    tlm["is_parked"] = 1
                elif low in IGNITION_ON_STATES:
                    tlm["is_parked"] = 0

        return tlm

    async def _handle_abrp_tick(self, now: datetime) -> None:
        await self.async_send_abrp_telemetry(force=False)

    async def async_send_abrp_telemetry(self, force: bool = False) -> bool:
        """Send live vehicle telemetry to A Better Routeplanner (optional)."""
        if not self.has_abrp_config:
            return False
        if not self.storage.settings.get("abrp_enabled", False):
            return False

        now_ts = dt_util.utcnow().timestamp()
        if not force and (now_ts - self._last_abrp_sent_ts) < 15.0:
            return False

        tlm = self.build_abrp_tlm_payload()
        if not tlm:
            return False

        self._last_abrp_sent_ts = now_ts
        params = {"token": self.abrp_token, "api_key": self.abrp_api_key}
        try:
            session = async_get_clientsession(self.hass)
            async with session.post(
                ABRP_TELEMETRY_URL,
                params=params,
                json={"tlm": tlm},
                timeout=10,
            ) as resp:
                if resp.status >= 400:
                    _LOGGER.warning("EV Cockpit (%s): ABRP telemetry HTTP %s", self.vehicle_name, resp.status)
                    return False
                return True
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): ABRP telemetry error: %s", self.vehicle_name, err)
            return False

    # ------------------------------------------------------------------
    # Optional Evening Weather Check & Flexible Morning Preconditioning
    # ------------------------------------------------------------------
    async def async_run_evening_weather_check(self) -> None:
        """Fetch tomorrow's weather around the user's configured departure time and send actionable prompt."""
        if not self.capabilities.get("climate_control") or not self.has_evening_prompt_config:
            return

        soc = self.get_sensor_float(SENSOR_SOC)
        if soc is not None and soc < 11.0:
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
        if lang_code not in ("de", "en", "fr", "es"):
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
        if self.notification_url:
            notify_data["url"] = self.notification_url
            notify_data["clickAction"] = self.notification_url

        svc_name = self.notify_service
        if svc_name.startswith("notify."):
            svc_name = svc_name.split(".", 1)[1]

        try:
            await self.hass.services.async_call(
                "notify",
                svc_name,
                {
                    "title": n_txt["title"],
                    "message": msg,
                    "data": notify_data,
                },
                blocking=False,
            )
        except Exception as err:
            _LOGGER.warning("EV Cockpit (%s): Failed sending evening prompt via notify.%s: %s", self.vehicle_name, svc_name, err)

    @callback
    def _handle_notification_action(self, event: Event) -> None:
        action = str((event.data or {}).get("action") or "")
        if action == self._action_preheat_yes:
            self.hass.async_create_task(self._apply_evening_prompt_response(True))
        elif action == self._action_preheat_no:
            self.hass.async_create_task(self._apply_evening_prompt_response(False))

    async def _apply_evening_prompt_response(self, activate: bool) -> None:
        if activate:
            soc = self.get_sensor_float(SENSOR_SOC)
            if soc is not None and soc < 11.0:
                return
            await self.storage.async_set_setting("climate_timer_active", True)
        else:
            await self.storage.async_set_setting("climate_timer_active", False)
        self.notify_listeners()

    async def _trigger_morning_climate(self) -> None:
        """Apply climate timer presets (temp, seats, defrost) and start vehicle climate."""
        # 1. Target temperature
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
                        blocking=False,
                    )
                except Exception:
                    pass
            elif clim_eid.startswith("climate."):
                try:
                    await self.hass.services.async_call(
                        "climate",
                        "set_temperature",
                        {"entity_id": clim_eid, "temperature": target_temp},
                        blocking=False,
                    )
                except Exception:
                    pass

        # 2. Seat heaters
        seat_opt = str(self.storage.settings.get("climate_timer_seat") or "off")
        for key in (SENSOR_SEAT_LEFT, SENSOR_SEAT_RIGHT):
            eid = self.sensors.get(key)
            if not eid:
                continue
            domain = eid.split(".", 1)[0]
            try:
                if domain in ("select", "input_select"):
                    await self.hass.services.async_call(
                        domain, "select_option", {"entity_id": eid, "option": seat_opt}, blocking=False
                    )
                elif domain in ("switch", "input_boolean"):
                    turn_on = seat_opt.lower() not in ("off", "none", "0", "aus", "")
                    await self._control_entity(eid, turn_on)
            except Exception:
                pass

        # 3. Defrost front/rear
        need_defrost = bool(self.storage.settings.get("climate_timer_defrost", False))
        for key in (SENSOR_DEFROST_FRONT, SENSOR_DEFROST_REAR):
            eid = self.sensors.get(key)
            if eid:
                await self._control_entity(eid, need_defrost)

        # 4. Start climate
        if clim_eid:
            await self._control_entity(clim_eid, True)

        await self.storage.async_set_setting("climate_timer_active", False)
        self.notify_listeners()

    # ------------------------------------------------------------------
    # FordPass / Vehicle Charge Log Parser (energytransferlogentry)
    # ------------------------------------------------------------------
    def extract_charge_log_entry(self) -> dict[str, Any] | None:
        log_eid = self.sensors.get(SENSOR_CHARGE_LOG)
        if not log_eid:
            return None
        st = self.hass.states.get(log_eid)
        if not st:
            return None
        attrs = st.attributes or {}

        kwh = _safe_float(attrs.get("energyConsumed")) or _safe_float(st.state) or 0.0
        if kwh < 0.5:
            return None

        dur_obj = attrs.get("energyTransferDuration") if isinstance(attrs.get("energyTransferDuration"), dict) else {}
        plug_obj = attrs.get("plugDetails") if isinstance(attrs.get("plugDetails"), dict) else {}
        soc_obj = attrs.get("stateOfCharge") if isinstance(attrs.get("stateOfCharge"), dict) else {}
        pwr_obj = attrs.get("power") if isinstance(attrs.get("power"), dict) else {}
        loc_obj = attrs.get("location") if isinstance(attrs.get("location"), dict) else {}

        begin_dt = _parse_iso_to_dt(dur_obj.get("begin") or plug_obj.get("plugInTime") or attrs.get("timeStamp"))
        if begin_dt is None:
            begin_dt = dt_util.now()
        start_ts_ms = int(begin_dt.timestamp() * 1000)

        total_sec = _safe_float(dur_obj.get("totalTime")) or _safe_float(plug_obj.get("totalPluggedInTime")) or 0.0
        dur_min = max(1, round(total_sec / 60.0)) if total_sec > 0 else 0

        raw_avg = _safe_float(pwr_obj.get("average")) or _safe_float(pwr_obj.get("weightedAverage")) or 0.0
        raw_max = _safe_float(pwr_obj.get("max")) or 0.0
        avg_kw = round(raw_avg / 1000.0 if raw_avg > 500 else raw_avg, 1)
        peak_kw = round(raw_max / 1000.0 if raw_max > 500 else raw_max, 1)
        if avg_kw <= 0 and dur_min > 0:
            avg_kw = round(kwh / (dur_min / 60.0), 1)
        if peak_kw < avg_kw:
            peak_kw = avg_kw

        raw_ctype = str(attrs.get("chargerType") or "").upper()
        ctype = "DC" if (any(tok in raw_ctype for tok in ("DC", "FAST", "HPC")) or avg_kw >= 22.0 or peak_kw >= 24.0) else "AC"

        soc_start = _safe_float(soc_obj.get("firstSOC"))
        soc_end = _safe_float(soc_obj.get("lastSOC"))

        loc_name = str(loc_obj.get("name") or "").strip()
        if not loc_name:
            addr = loc_obj.get("address") if isinstance(loc_obj.get("address"), dict) else {}
            a1 = str(addr.get("address1") or "").strip()
            city = str(addr.get("city") or "").strip()
            if a1 and city:
                loc_name = f"{a1}, {city}"
            elif city or a1:
                loc_name = city or a1
        if not loc_name:
            loc_name = "DC Schnellladung" if ctype == "DC" else "AC Ladevorgang"

        log_key = str(dur_obj.get("begin") or attrs.get("timeStamp") or start_ts_ms)
        return {
            "_log_key": log_key,
            "id": str(start_ts_ms),
            "date": begin_dt.strftime("%Y-%m-%d"),
            "time": begin_dt.strftime("%H:%M"),
            "ts": start_ts_ms,
            "kwh": round(kwh, 1),
            "cost": round(kwh * self.avg_price_per_kwh, 2),
            "type": ctype,
            "location": loc_name,
            "duration": dur_min,
            "socStart": round(soc_start) if soc_start is not None else None,
            "socEnd": round(soc_end) if soc_end is not None else None,
            "peakKw": peak_kw,
            "avgKw": avg_kw,
            "curve": [],
            "odometer": round(self.get_odometer_km() or 0),
        }

    # ------------------------------------------------------------------
    # Aggregated metrics for native HA sensors
    # ------------------------------------------------------------------
    def _estimate_dc_tapering_minutes(self, soc: float, target_soc: float, current_kw: float) -> float:
        if target_soc <= soc or current_kw <= 0.5:
            return 0.0
        # Default EV DC tapering reference ratios relative to peak power
        default_pts = [
            (0.0, 1.00), (30.0, 1.00), (35.0, 0.96), (45.0, 0.86),
            (55.0, 0.72), (65.0, 0.58), (75.0, 0.48), (80.0, 0.42),
            (85.0, 0.34), (90.0, 0.25), (95.0, 0.16), (100.0, 0.10),
        ]

        def interp(pts: list[tuple[float, float]], s: float) -> float:
            if s <= pts[0][0]:
                return pts[0][1]
            if s >= pts[-1][0]:
                return pts[-1][1]
            for i in range(len(pts) - 1):
                s0, v0 = pts[i]
                s1, v1 = pts[i + 1]
                if s0 <= s <= s1:
                    frac = (s - s0) / max(0.01, s1 - s0)
                    return v0 + frac * (v1 - v0)
            return pts[-1][1]

        # Learn normalized ratio profile from historical DC charging curves
        buckets: dict[int, list[float]] = {}
        for chg in self.storage.charges:
            if str(chg.get("type", "")).upper() != "DC":
                continue
            curve = chg.get("curve") or []
            if len(curve) < 3:
                continue
            peak = max([float(p.get("kw", 0) or 0) for p in curve] + [float(chg.get("peakKw", 0) or 0)])
            if peak < 24.0:
                continue
            for pt in curve:
                ps = _safe_float(pt.get("soc"))
                pk = _safe_float(pt.get("kw"))
                if ps is None or pk is None or pk <= 0.5:
                    continue
                b = int(round(ps / 5.0) * 5)
                buckets.setdefault(b, []).append(min(1.0, max(0.08, pk / peak)))

        learned_pts: list[tuple[float, float]] = []
        if len(buckets) >= 3:
            for b in range(0, 105, 5):
                vals = buckets.get(b)
                if vals:
                    learned_pts.append((float(b), sum(vals) / len(vals)))
                else:
                    learned_pts.append((float(b), interp(default_pts, float(b))))
            # Ensure monotonic non-increasing tapering above 30 % SoC
            for i in range(1, len(learned_pts)):
                if learned_pts[i][0] > 30.0 and learned_pts[i][1] > learned_pts[i - 1][1]:
                    learned_pts[i] = (learned_pts[i][0], learned_pts[i - 1][1])
        else:
            learned_pts = default_pts

        ref_at_cur = max(0.10, interp(learned_pts, soc))
        scale = current_kw / ref_at_cur
        total_min = 0.0
        s_cur = float(soc)
        step = 1.0
        while s_cur < target_soc:
            s_next = min(target_soc, s_cur + step)
            s_mid = (s_cur + s_next) / 2.0
            est_kw = interp(learned_pts, s_mid) * scale
            est_kw = min(current_kw, max(8.0, current_kw * 0.08, est_kw))
            kwh_step = ((s_next - s_cur) / 100.0) * self.battery_capacity_kwh
            total_min += (kwh_step / est_kw) * 60.0
            s_cur = s_next
        return total_min

    def compute_stats(self) -> dict[str, float]:
        trips = self.storage.trips
        charges = self.storage.charges

        e_km = sum(float(t.get("km", 0)) for t in trips if float(t.get("kwh", 0)) > 0 and float(t.get("km", 0)) > 0)
        e_kwh = sum(float(t.get("kwh", 0)) for t in trips if float(t.get("kwh", 0)) > 0 and float(t.get("km", 0)) > 0)
        avg_cons = (e_kwh / e_km * 100.0) if e_km >= 5 and e_kwh > 0 else 17.2
        if not (6.0 <= avg_cons <= 50.0):
            avg_cons = 17.2

        total_kwh = sum(float(c.get("kwh", 0)) for c in charges)
        total_cost = sum(float(c.get("cost", 0)) for c in charges)
        avg_price = (total_cost / total_kwh) if total_kwh > 0 else self.avg_price_per_kwh
        cost_100 = avg_cons * avg_price

        now_ym = dt_util.now().strftime("%Y-%m")
        month_cost = sum(float(c.get("cost", 0)) for c in charges if str(c.get("date", "")).startswith(now_ym))
        month_cost += self.monthly_abo_cost

        soc = self.get_sensor_float(SENSOR_SOC) or 0.0
        live_kw = self.get_charge_power_kw()
        ref_kw = live_kw if live_kw > 0.5 else float(self.storage.settings.get("last_charge_kw", 11.0) or 11.0)
        ref_kw = max(1.0, ref_kw)

        if live_kw >= 24.0:
            time_to_80 = round(self._estimate_dc_tapering_minutes(soc, 80.0, live_kw))
            time_to_100 = round(self._estimate_dc_tapering_minutes(soc, 100.0, live_kw))
        else:
            time_to_80 = round(max(0.0, (80.0 - soc) / 100.0 * self.battery_capacity_kwh) / ref_kw * 60.0)
            time_to_100 = round(max(0.0, (100.0 - soc) / 100.0 * self.battery_capacity_kwh) / ref_kw * 60.0)

        if self.is_imperial_distance:
            # Convert kWh/100km -> mi/kWh and cost/100km -> cost/100mi
            disp_cons = round((100.0 / avg_cons) / KM_PER_MILE, 2) if avg_cons > 0 else 3.6
            disp_cost_100 = round(cost_100 * KM_PER_MILE, 2)
        else:
            disp_cons = round(avg_cons, 1)
            disp_cost_100 = round(cost_100, 2)

        return {
            "avg_consumption": disp_cons,
            "cost_per_100km": disp_cost_100,
            "monthly_cost": round(month_cost, 2),
            "time_to_80": int(time_to_80),
            "time_to_100": int(time_to_100),
            "charge_power": round(live_kw, 1),
        }

    # ------------------------------------------------------------------
    # Event handling: Trips, Charging Sessions, Charge Log, ABRP & Safety
    # ------------------------------------------------------------------
    @callback
    def _handle_vehicle_event(self, event: Event) -> None:
        entity_id = event.data.get("entity_id")
        new_state = event.data.get("new_state")
        if not entity_id or new_state is None:
            return

        if entity_id == self.sensors.get(SENSOR_IGNITION):
            self._on_ignition_change(str(new_state.state).strip().lower())
        elif entity_id == self.sensors.get(SENSOR_ODOMETER):
            self._on_odometer_change(_safe_float(new_state.state))
        elif entity_id == self.sensors.get(SENSOR_LOCATION):
            self._on_location_change()
        elif entity_id == self.sensors.get(SENSOR_CHARGE_LOG):
            self.hass.async_create_task(self._on_charge_log_update())
        elif entity_id in (self.sensors.get(SENSOR_CHARGING), self.sensors.get(SENSOR_POWER), self.sensors.get(SENSOR_SOC)):
            self._on_charge_or_soc_change()
            if entity_id == self.sensors.get(SENSOR_SOC):
                soc = _safe_float(new_state.state)
                if soc is not None and soc < 11.0:
                    self.hass.async_create_task(self._enforce_low_battery_climate_guard())
                if self.has_abrp_config and self.storage.settings.get("abrp_enabled"):
                    self.hass.async_create_task(self.async_send_abrp_telemetry(force=False))

        self.notify_listeners()

    async def _enforce_low_battery_climate_guard(self) -> None:
        changed = False
        if self.storage.settings.get("camping_mode"):
            await self.async_set_camping_mode(False)
            changed = True
        if self.storage.settings.get("climate_timer_active"):
            await self.storage.async_set_setting("climate_timer_active", False)
            changed = True
        for key in (SENSOR_CLIMATE, SENSOR_DEFROST_FRONT, SENSOR_DEFROST_REAR):
            eid = self.sensors.get(key)
            if eid:
                await self._control_entity(eid, False)
        for key in (SENSOR_SEAT_LEFT, SENSOR_SEAT_RIGHT):
            eid = self.sensors.get(key)
            if eid and eid.startswith(("select.", "input_select.")):
                try:
                    await self.hass.services.async_call(
                        eid.split(".", 1)[0], "select_option", {"entity_id": eid, "option": "off"}, blocking=False
                    )
                except Exception:
                    pass
        if changed:
            self.notify_listeners()

    def _on_ignition_change(self, state_low: str) -> None:
        if state_low in IGNITION_ON_STATES:
            self._cancel_task(self._trip_close_task)
            self._trip_close_task = None
            if self._active_trip is None:
                self._start_trip()
        elif state_low in IGNITION_OFF_STATES and self._active_trip is not None:
            self._cancel_task(self._trip_close_task)
            self._trip_close_task = self.hass.async_create_task(self._delayed_finish_trip(30))

    def _on_odometer_change(self, odo_val: float | None) -> None:
        if odo_val is None or odo_val <= 0:
            return
        if not self.sensors.get(SENSOR_IGNITION):
            if self._last_odo_val is not None and odo_val > self._last_odo_val:
                if self._active_trip is None:
                    self._start_trip(start_km_override=self._last_odo_val)
                self._cancel_task(self._trip_close_task)
                self._trip_close_task = self.hass.async_create_task(self._delayed_finish_trip(20 * 60))
        self._last_odo_val = odo_val

    def _on_location_change(self) -> None:
        if self._active_trip is None:
            return
        pt = self.get_gps_coords()
        if not pt:
            return
        track: list[list[float]] = self._active_trip["track"]
        if not track or abs(track[-1][0] - pt[0]) > 0.0001 or abs(track[-1][1] - pt[1]) > 0.0001:
            track.append(pt)

    def _start_trip(self, start_km_override: float | None = None) -> None:
        now = dt_util.now()
        start_km = start_km_override if start_km_override is not None else self.get_odometer_km()
        if start_km is None:
            return
        pt = self.get_gps_coords()
        self._active_trip = {
            "start_ts": now.timestamp(),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M"),
            "start_km": start_km,
            "start_soc": self.get_sensor_float(SENSOR_SOC),
            "track": [pt] if pt else [],
        }
        if self.driving_polling:
            self._start_drive_polling_loop()

    async def _delayed_finish_trip(self, wait_seconds: int) -> None:
        try:
            await asyncio.sleep(wait_seconds)
        except asyncio.CancelledError:
            return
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
                    self.sensors.get(SENSOR_IGNITION),
                )
                if eid
            )
        )
        if not targets:
            return

        try:
            while self._active_trip is not None or self.is_ignition_on():
                await asyncio.sleep(self.driving_poll_interval)
                if self._active_trip is None and not self.is_ignition_on():
                    break
                try:
                    await self.hass.services.async_call(
                        "homeassistant",
                        "update_entity",
                        {"entity_id": targets},
                        blocking=False,
                    )
                except Exception:
                    pass
                self._on_location_change()
        except asyncio.CancelledError:
            return

    async def _finish_trip(self) -> None:
        self._cancel_task(self._drive_poll_task)
        self._drive_poll_task = None
        trip = self._active_trip
        self._active_trip = None
        if not trip:
            return

        end_km = self.get_odometer_km()
        if end_km is None:
            return
        dist = round(max(0.0, end_km - float(trip["start_km"])), 1)
        if dist < 0.5:
            return

        end_soc = self.get_sensor_float(SENSOR_SOC)
        start_soc = trip.get("start_soc")
        used_kwh = 0.0
        consumption = 0.0
        if start_soc is not None and end_soc is not None and start_soc > end_soc:
            used_kwh = round((start_soc - end_soc) / 100.0 * self.battery_capacity_kwh, 2)
            raw_cons = used_kwh / dist * 100.0
            if 6.0 <= raw_cons <= 55.0:
                consumption = round(raw_cons, 1)

        pt = self.get_gps_coords()
        track: list[list[float]] = trip["track"]
        if pt and (not track or abs(track[-1][0] - pt[0]) > 0.0001 or abs(track[-1][1] - pt[1]) > 0.0001):
            track.append(pt)

        now_ts = dt_util.now().timestamp()
        dur_min = max(1, round((now_ts - float(trip["start_ts"])) / 60.0))

        record = {
            "id": str(int(trip["start_ts"] * 1000)),
            "date": trip["date"],
            "time": trip["time"],
            "ts": int(trip["start_ts"] * 1000),
            "km": dist,
            "kwh": used_kwh,
            "consumption": consumption,
            "duration": dur_min,
            "socStart": round(start_soc, 1) if start_soc is not None else None,
            "socEnd": round(end_soc, 1) if end_soc is not None else None,
            "from": "",
            "to": f"Fahrt ({dist:.1f} km)",
            "track": track[:250],
        }
        await self.storage.async_add_trip(record)
        self.notify_listeners()

    # ------------------------------------------------------------------
    # Live Charging Session + Adaptive AC/DC Polling + Charge Log Merge
    # ------------------------------------------------------------------
    def _on_charge_or_soc_change(self) -> None:
        charging = self.is_charging()
        soc = self.get_sensor_float(SENSOR_SOC)
        kw = self.get_charge_power_kw()

        if kw > 0.5:
            self.storage.settings["last_charge_kw"] = round(kw, 1)

        if charging:
            if self._active_charge is None:
                now = dt_util.now()
                self._ha_limit_triggered_in_session = False
                self._active_charge = {
                    "start_ts": now.timestamp(),
                    "date": now.strftime("%Y-%m-%d"),
                    "time": now.strftime("%H:%M"),
                    "start_soc": round(soc) if soc is not None else None,
                    "curve": [],
                    "kws": [],
                }
                if self.dynamic_charge_polling:
                    self._start_charge_polling_loop()

            if soc is not None:
                s_int = round(soc)
                if self._active_charge.get("start_soc") is None:
                    self._active_charge["start_soc"] = s_int
                if kw > 0.3:
                    curve: list[dict[str, Any]] = self._active_charge["curve"]
                    self._active_charge["kws"].append(kw)
                    if curve and curve[-1]["soc"] == s_int:
                        curve[-1]["kw"] = round((curve[-1]["kw"] + kw) / 2.0, 1)
                    else:
                        curve.append({"soc": s_int, "kw": round(kw, 1)})

            if (
                self.capabilities.get("ha_charge_limit")
                and self.storage.settings.get("ha_charge_limit_active")
                and not self._ha_limit_triggered_in_session
                and soc is not None
                and soc >= float(self.storage.settings.get("ha_charge_limit", 80))
            ):
                self._ha_limit_triggered_in_session = True
                self.hass.async_create_task(self._pause_charging())
        elif self._active_charge is not None:
            session = self._active_charge
            self._active_charge = None
            self._ha_limit_triggered_in_session = False
            self._cancel_task(self._charge_poll_task)
            self._charge_poll_task = None
            self.hass.async_create_task(self._finish_charge(session))

    async def _pause_charging(self) -> None:
        pause_eid = self.sensors.get(SENSOR_CHARGE_PAUSE)
        if pause_eid:
            await self._control_entity(pause_eid, True)
            return
        chg_sw = self.sensors.get(SENSOR_CHARGE_SWITCH)
        if chg_sw and not chg_sw.startswith("button."):
            await self._control_entity(chg_sw, False)

    def _start_charge_polling_loop(self) -> None:
        self._cancel_task(self._charge_poll_task)
        self._charge_poll_task = self.hass.async_create_task(self._charge_polling_loop())

    async def _charge_polling_loop(self) -> None:
        targets = list(
            dict.fromkeys(
                eid
                for eid in (
                    self.sensors.get(SENSOR_CHARGING),
                    self.sensors.get(SENSOR_SOC),
                    self.sensors.get(SENSOR_POWER),
                )
                if eid
            )
        )
        if not targets:
            return

        try:
            while self.is_charging():
                interval = self.dc_poll_interval if self.is_dc_charging_now() else self.ac_poll_interval
                await asyncio.sleep(interval)
                if not self.is_charging():
                    break
                try:
                    await self.hass.services.async_call(
                        "homeassistant",
                        "update_entity",
                        {"entity_id": targets},
                        blocking=False,
                    )
                except Exception:
                    pass
        except asyncio.CancelledError:
            return

    async def _finish_charge(self, session: dict[str, Any]) -> None:
        end_soc = self.get_sensor_float(SENSOR_SOC)
        start_soc = session.get("start_soc")
        end_soc_int = round(end_soc) if end_soc is not None else start_soc
        dur_min = max(1, round((dt_util.now().timestamp() - float(session["start_ts"])) / 60.0))

        d_soc = (end_soc_int - start_soc) if (start_soc is not None and end_soc_int is not None) else 0
        kws: list[float] = session.get("kws", [])
        avg_kw = round(sum(kws) / len(kws), 1) if kws else 0.0
        peak_kw = round(max(kws), 1) if kws else avg_kw

        kwh = round(max(0.0, d_soc / 100.0 * self.battery_capacity_kwh), 1)
        if kwh <= 0 and avg_kw > 0 and dur_min >= 2:
            kwh = round(avg_kw * (dur_min / 60.0), 1)
        if kwh < 1.0 and d_soc < 2:
            return

        if avg_kw <= 0 and dur_min > 0:
            avg_kw = round(kwh / (dur_min / 60.0), 1)
        if peak_kw <= 0:
            peak_kw = avg_kw

        ctype_hint = self.get_charging_type_hint()
        ctype = "DC" if ("DC" in ctype_hint or peak_kw >= 24.0 or avg_kw >= 22.0) else "AC"
        cost = round(kwh * self.avg_price_per_kwh, 2)

        record = {
            "id": str(int(session["start_ts"] * 1000)),
            "date": session["date"],
            "time": session["time"],
            "ts": int(session["start_ts"] * 1000),
            "kwh": kwh,
            "cost": cost,
            "type": ctype,
            "location": "DC Schnellladung" if ctype == "DC" else "AC Ladevorgang",
            "duration": dur_min,
            "socStart": start_soc,
            "socEnd": end_soc_int,
            "peakKw": peak_kw,
            "avgKw": avg_kw,
            "curve": session.get("curve", []),
            "odometer": round(self.get_odometer_km() or 0),
        }
        await self.storage.async_add_charge(record)
        self.notify_listeners()

    async def _on_charge_log_update(self) -> None:
        entry = self.extract_charge_log_entry()
        if not entry:
            return
        log_key = str(entry.pop("_log_key", ""))
        if not log_key or log_key == self._last_charge_log_key:
            return
        self._last_charge_log_key = log_key

        entry_ts = int(entry.get("ts") or 0)
        for existing in self.storage.charges:
            if abs(int(existing.get("ts") or 0) - entry_ts) <= 90 * 60 * 1000:
                existing["kwh"] = entry["kwh"]
                existing["type"] = entry["type"]
                if entry.get("location") and entry["location"] not in ("DC Schnellladung", "AC Ladevorgang"):
                    existing["location"] = entry["location"]
                if entry.get("duration", 0) > 0:
                    existing["duration"] = entry["duration"]
                if entry.get("socStart") is not None:
                    existing["socStart"] = entry["socStart"]
                if entry.get("socEnd") is not None:
                    existing["socEnd"] = entry["socEnd"]
                if entry.get("avgKw", 0) > 0:
                    existing["avgKw"] = entry["avgKw"]
                if entry.get("peakKw", 0) > float(existing.get("peakKw", 0)):
                    existing["peakKw"] = entry["peakKw"]
                if not existing.get("cost"):
                    existing["cost"] = entry["cost"]
                await self.storage.async_save()
                self.notify_listeners()
                return

        await self.storage.async_add_charge(entry)
        self.notify_listeners()

    # ------------------------------------------------------------------
    # Entity control helper
    # ------------------------------------------------------------------
    async def _control_entity(self, entity_id: str, turn_on: bool) -> None:
        if not entity_id:
            return
        domain = entity_id.split(".", 1)[0]
        try:
            if domain == "climate":
                await self.hass.services.async_call(
                    "climate", "turn_on" if turn_on else "turn_off", {"entity_id": entity_id}, blocking=False
                )
            elif domain in ("switch", "input_boolean"):
                await self.hass.services.async_call(
                    domain, "turn_on" if turn_on else "turn_off", {"entity_id": entity_id}, blocking=False
                )
            elif domain == "button" and turn_on:
                await self.hass.services.async_call("button", "press", {"entity_id": entity_id}, blocking=False)
            elif domain == "script" and turn_on:
                await self.hass.services.async_call("script", "turn_on", {"entity_id": entity_id}, blocking=False)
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
        else:
            await self._control_entity(self.sensors.get(SENSOR_CLIMATE, ""), False)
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
                    self.notify_listeners()
                    return

                await self._control_entity(climate_eid, True)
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

    # ------------------------------------------------------------------
    # 1-minute scheduler for Evening Weather Prompt, Morning Climate & Charge Timers
    # ------------------------------------------------------------------
    async def _handle_minute_tick(self, now: datetime) -> None:
        local_now = dt_util.as_local(now)
        today_str = local_now.strftime("%Y-%m-%d")
        soc = self.get_sensor_float(SENSOR_SOC)

        # 1. Evening weather check prompt (at user's configured evening_prompt_time)
        if (
            self.capabilities.get("climate_control")
            and self.has_evening_prompt_config
            and self.storage.settings.get("evening_prompt_enabled")
            and self._last_evening_prompt_day != today_str
        ):
            prompt_str = str(self.storage.settings.get("evening_prompt_time", DEFAULT_EVENING_PROMPT_TIME))
            prompt_dt = self._parse_today_time(local_now, prompt_str)
            if prompt_dt and prompt_dt <= local_now < (prompt_dt + timedelta(minutes=2)):
                self._last_evening_prompt_day = today_str
                await self.async_run_evening_weather_check()

        # 2. Morning climate departure timer (starts climate_lead_minutes before user's climate_timer_time)
        if self.capabilities.get("climate_control") and self.storage.settings.get("climate_timer_active"):
            if self._last_climate_timer_day != today_str and (soc is None or soc > 11.0):
                t_str = str(self.storage.settings.get("climate_timer_time", "06:30:00"))
                dep_dt = self._parse_today_time(local_now, t_str)
                if dep_dt and (dep_dt - timedelta(minutes=self.climate_lead_minutes)) <= local_now < dep_dt:
                    self._last_climate_timer_day = today_str
                    await self._trigger_morning_climate()

        # 3. Charge departure timer
        if self.capabilities.get("charge_control") and self.storage.settings.get("charge_timer_active"):
            if self._last_charge_timer_day != today_str and soc is not None:
                target_soc = float(self.storage.settings.get("ha_charge_limit", 80))
                if soc < target_soc:
                    t_str = str(self.storage.settings.get("charge_timer_time", "07:00:00"))
                    dep_dt = self._parse_today_time(local_now, t_str)
                    if dep_dt:
                        ref_kw = max(1.0, float(self.storage.settings.get("last_charge_kw", 11.0) or 11.0))
                        kwh_needed = max(0.0, (target_soc - soc) / 100.0 * self.battery_capacity_kwh)
                        dur_sec = (kwh_needed / ref_kw) * 3600.0
                        if (dep_dt - timedelta(seconds=dur_sec)) <= local_now < dep_dt:
                            self._last_charge_timer_day = today_str
                            await self._control_entity(self.sensors.get(SENSOR_CHARGE_SWITCH, ""), True)
                            await self.storage.async_set_setting("charge_timer_active", False)
                            self.notify_listeners()

    @staticmethod
    def _parse_today_time(local_now: datetime, hhmmss: str) -> datetime | None:
        parts = hhmmss.split(":")
        if len(parts) < 2:
            return None
        try:
            hour = int(parts[0])
            minute = int(parts[1])
            return local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        except ValueError:
            return None

    # ------------------------------------------------------------------
    # Payload for WebSocket API -> ev-hero-card.js
    # ------------------------------------------------------------------
    def to_summary_payload(self) -> dict[str, Any]:
        helpers = dict(self.helper_entities)
        if not self.sensors.get(SENSOR_POWER) and helpers.get("cockpit_power_entity"):
            helpers["power_entity"] = helpers["cockpit_power_entity"]
        return {
            "entry_id": self.entry.entry_id,
            "title": self.vehicle_name,
            "vehicle_device_id": self.vehicle_device_id,
            "cockpit_device_id": self.cockpit_device_id,
            "capabilities": dict(self.capabilities),
            "sensors": dict(self.sensors),
            "helper_entities": helpers,
            "settings": {
                "battery_capacity_kwh": self.battery_capacity_kwh,
                "avg_price_per_kwh": self.avg_price_per_kwh,
                "monthly_abo_cost": self.monthly_abo_cost,
                "abos": list(self.storage.settings.get("abos") or []),
                "dynamic_charge_polling": self.dynamic_charge_polling,
                "dc_poll_interval": self.dc_poll_interval,
                "ac_poll_interval": self.ac_poll_interval,
                "driving_polling": self.driving_polling,
                "driving_poll_interval": self.driving_poll_interval,
                "abrp_enabled": bool(self.storage.settings.get("abrp_enabled", False)),
                "evening_prompt_enabled": bool(self.storage.settings.get("evening_prompt_enabled", False)),
            },
            "system_units": {
                "distance_unit": "mi" if self.is_imperial_distance else "km",
                "temperature_unit": self.temperature_unit,
                "currency": self.currency_code,
                "currency_symbol": self.currency_symbol,
                "language": str(getattr(self.hass.config, "language", "en") or "en"),
            },
        }

    def _build_active_charge_payload(self) -> dict[str, Any] | None:
        if not self._active_charge or not self.is_charging():
            return None
        sess = self._active_charge
        soc = self.get_sensor_float(SENSOR_SOC)
        kw = self.get_charge_power_kw()
        start_soc = sess.get("start_soc")
        cur_soc = round(soc) if soc is not None else start_soc
        kws = [float(x) for x in (sess.get("kws") or []) if float(x) > 0.3]
        if kw > 0.3 and not kws:
            kws.append(kw)
        peak_kw = round(max(kws + ([kw] if kw > 0.3 else [])), 1) if (kws or kw > 0.3) else 0.0
        avg_kw = round(sum(kws) / len(kws), 1) if kws else round(kw, 1)
        added_kwh = 0.0
        if start_soc is not None and cur_soc is not None and cur_soc >= start_soc:
            added_kwh = round(((cur_soc - start_soc) / 100.0) * self.battery_capacity_kwh, 2)
        return {
            "start_ts": int(float(sess.get("start_ts", 0)) * 1000),
            "date": str(sess.get("date", "")),
            "time": str(sess.get("time", "")),
            "socStart": start_soc,
            "socCurrent": cur_soc,
            "currentKw": round(kw, 1),
            "peakKw": peak_kw,
            "avgKw": avg_kw,
            "addedKwh": added_kwh,
            "type": "DC" if max(peak_kw, kw) >= 24.0 else "AC",
            "curve": list(sess.get("curve") or []),
        }

    def to_full_payload(self) -> dict[str, Any]:
        payload = self.to_summary_payload()
        payload["charges"] = self.storage.charges
        payload["trips"] = self.storage.trips
        payload["active_charge"] = self._build_active_charge_payload()
        return payload
