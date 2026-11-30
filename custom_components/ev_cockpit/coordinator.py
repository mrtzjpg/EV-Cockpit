"""Runtime manager for EV Cockpit: trips, charges, AC/DC polling, ABRP sync, Camping Mode & Weather Preconditioning."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
import logging
import math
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
    CONF_HOME_SMART_CHARGE,
    CONF_HOME_TARIFF_ENTITY,
    CONF_HOME_TARIFF_SURCHARGE,
    CONF_HOME_WALLBOX_ENERGY_ENTITY,
    CONF_HOME_WALLBOX_POWER_ENTITY,
    CONF_HOME_ZONE_ENTITY,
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
    DEFAULT_HOME_SMART_CHARGE,
    DEFAULT_HOME_TARIFF_ENTITY,
    DEFAULT_HOME_TARIFF_SURCHARGE,
    DEFAULT_HOME_WALLBOX_ENERGY_ENTITY,
    DEFAULT_HOME_WALLBOX_POWER_ENTITY,
    DEFAULT_HOME_ZONE_ENTITY,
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
    SENSOR_V2X_STATUS,
    SENSOR_V2X_POWER,
    SENSOR_V2X_ENERGY,
    SENSOR_V2X_LIMIT,
    SENSOR_BATTERY_CYCLES,
    SENSOR_SOC,
    CALC_ENGINE_VERSION,
    DATA_SCHEMA_VERSION,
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
        # Optional Universal Dynamic Home Tariff & Wallbox Meter config
        self.home_tariff_entity: str = str(merged.get(CONF_HOME_TARIFF_ENTITY) or DEFAULT_HOME_TARIFF_ENTITY).strip()
        self.home_tariff_surcharge: float = float(merged.get(CONF_HOME_TARIFF_SURCHARGE, DEFAULT_HOME_TARIFF_SURCHARGE) or 0.0)
        self.home_wallbox_power_entity: str = str(merged.get(CONF_HOME_WALLBOX_POWER_ENTITY) or DEFAULT_HOME_WALLBOX_POWER_ENTITY).strip()
        self.home_wallbox_energy_entity: str = str(merged.get(CONF_HOME_WALLBOX_ENERGY_ENTITY) or DEFAULT_HOME_WALLBOX_ENERGY_ENTITY).strip()
        self.home_zone_entity: str = str(merged.get(CONF_HOME_ZONE_ENTITY) or DEFAULT_HOME_ZONE_ENTITY).strip() or DEFAULT_HOME_ZONE_ENTITY
        self.home_smart_charge_enabled: bool = bool(merged.get(CONF_HOME_SMART_CHARGE, DEFAULT_HOME_SMART_CHARGE))

        self.sensors: dict[str, str] = {k: v for k, v in raw_sensors.items() if isinstance(v, str) and v}
        self.capabilities: dict[str, bool] = compute_capabilities(self.sensors, hass=hass)
        self.capabilities["home_tariff"] = bool(self.home_tariff_entity)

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
        self._migration_task: asyncio.Task | None = None
        self._geo_task: asyncio.Task | None = None
        self._geo_running: bool = False
        self._current_battery_price_eur_kwh: float = 0.0
        self._last_climate_timer_day: str = ""
        self._last_evening_prompt_day: str = ""
        self._last_charge_timer_day: str = ""
        self._last_odo_val: float | None = None
        self._last_charge_log_key: str = ""
        self._ha_limit_triggered_in_session: bool = False
        self._last_abrp_sent_ts: float = 0.0
        self._smart_charge_paused_for_ts: float = 0.0

    @property
    def has_abrp_config(self) -> bool:
        return bool(self.abrp_token)

    @property
    def has_evening_prompt_config(self) -> bool:
        return bool(self.weather_entity and self.notify_service)

    @property
    def has_home_tariff_config(self) -> bool:
        return bool(self.home_tariff_entity)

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
        if hasattr(dev_reg, "async_get_device_by_identifier"):
            dev = dev_reg.async_get_device_by_identifier(DOMAIN, self.entry.entry_id)
        else:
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
        if self._init_sub_soc():
            await self.storage.async_save()

        # Sync config/options values for ABRP & Evening Prompt ONLY when they changed in OptionsFlow
        # (never overwrite runtime Switch/Time entity changes on HA restart or integration update)
        dirty = False
        if self.has_abrp_config and self.storage.settings.get("cfg_synced_abrp_enabled") != self._cfg_abrp_enabled:
            self.storage.settings["abrp_enabled"] = self._cfg_abrp_enabled
            self.storage.settings["cfg_synced_abrp_enabled"] = self._cfg_abrp_enabled
            dirty = True
        if self.has_evening_prompt_config:
            if self.storage.settings.get("cfg_synced_evening_enabled") != self._cfg_evening_enabled:
                self.storage.settings["evening_prompt_enabled"] = self._cfg_evening_enabled
                self.storage.settings["cfg_synced_evening_enabled"] = self._cfg_evening_enabled
                dirty = True
            if self._cfg_evening_time and self.storage.settings.get("cfg_synced_evening_time") != self._cfg_evening_time:
                self.storage.settings["evening_prompt_time"] = self._cfg_evening_time
                self.storage.settings["cfg_synced_evening_time"] = self._cfg_evening_time
                dirty = True
        if dirty:
            await self.storage.async_save()

        # Recompute active monthly subscription cost from persisted abos so sensors survive restarts
        self.monthly_abo_cost = self.compute_active_monthly_abo_cost()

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
                self.home_tariff_entity,
                self.home_wallbox_power_entity,
                self.home_wallbox_energy_entity,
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

        # Restore in-progress charging session or trip saved before HA restart/update
        await self._async_restore_active_sessions()

        if self.is_charging():
            self._on_charge_or_soc_change()

        if self.is_ignition_on() and self._active_trip is None:
            self._start_trip()

        if self.capabilities.get("camping_mode") and self.storage.settings.get("camping_mode"):
            self._start_camping_loop()

        self._recompute_cost_ledger()
        if self._needs_migration():
            self._migration_task = self.hass.async_create_task(self._async_startup_migration())
        elif self._has_unnamed_trips():
            self.schedule_trip_name_refresh(force=False)

    async def _async_restore_active_sessions(self) -> None:
        """Restore an active charging session or trip persisted prior to a restart/update."""
        now_ts = dt_util.now().timestamp()
        dirty = False

        saved_charge = self.storage.settings.get("active_charge")
        if isinstance(saved_charge, dict) and _safe_float(saved_charge.get("start_ts")) is not None:
            age_s = now_ts - float(saved_charge["start_ts"])
            if 0.0 <= age_s <= 24 * 3600:
                if self.is_charging():
                    self._active_charge = dict(saved_charge)
                    self._accumulate_active_charge_cost(now_ts)
                    if self.dynamic_charge_polling:
                        self._start_charge_polling_loop()
                    _LOGGER.info("EV Cockpit (%s): restored ongoing charging session after restart", self.vehicle_name)
                else:
                    # Charging finished while HA was restarting -> finalize & persist so data is not lost
                    self.storage.settings["active_charge"] = None
                    dirty = True
                    await self._finish_charge(dict(saved_charge))
                    _LOGGER.info("EV Cockpit (%s): finalized charging session that ended during restart", self.vehicle_name)
            else:
                self.storage.settings["active_charge"] = None
                dirty = True

        saved_trip = self.storage.settings.get("active_trip")
        if isinstance(saved_trip, dict) and _safe_float(saved_trip.get("start_ts")) is not None:
            age_s = now_ts - float(saved_trip["start_ts"])
            if 0.0 <= age_s <= 12 * 3600:
                self._active_trip = dict(saved_trip)
                if self.is_ignition_on():
                    if self.driving_polling:
                        self._start_drive_polling_loop()
                    _LOGGER.info("EV Cockpit (%s): restored ongoing trip after restart", self.vehicle_name)
                else:
                    # Ignition turned off while HA was restarting -> finalize saved trip
                    self.storage.settings["active_trip"] = None
                    dirty = True
                    await self._finish_trip()
                    _LOGGER.info("EV Cockpit (%s): finalized trip that ended during restart", self.vehicle_name)
            else:
                self.storage.settings["active_trip"] = None
                dirty = True

        if dirty:
            await self.storage.async_save()

    def _sync_active_sessions_to_storage(self) -> bool:
        """Mirror current in-memory active_trip / active_charge into storage.settings."""
        cur_trip = dict(self._active_trip) if isinstance(self._active_trip, dict) else None
        cur_charge = dict(self._active_charge) if isinstance(self._active_charge, dict) else None
        changed = (
            self.storage.settings.get("active_trip") != cur_trip
            or self.storage.settings.get("active_charge") != cur_charge
        )
        if changed:
            self.storage.settings["active_trip"] = cur_trip
            self.storage.settings["active_charge"] = cur_charge
        return changed

    async def async_stop(self) -> None:
        """Clean up all listeners and background tasks, persisting active sessions."""
        if self._active_charge is not None:
            try:
                self._accumulate_active_charge_cost()
            except Exception:
                pass
        if self._sync_active_sessions_to_storage():
            try:
                await self.storage.async_save()
            except Exception:
                _LOGGER.debug("EV Cockpit (%s): failed saving active sessions on stop", self.vehicle_name)
        for unsub in self._unsubs:
            try:
                unsub()
            except Exception:
                pass
        self._unsubs.clear()
        self._cancel_task(self._camping_task)
        self._cancel_task(self._migration_task)
        self._cancel_task(self._geo_task)
        self._geo_task = None
        self._geo_running = False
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



    # ------------------------------------------------------------------
    # Persistent Backend Sub-SoC Estimator (continuous across trips)
    # ------------------------------------------------------------------
    def get_consumption_baseline_dict(self) -> dict[str, Any]:
        s = self.storage.settings or {}
        return {
            "km": float(s.get("cons_baseline_km") or 0.0),
            "kwh_100": float(s.get("cons_baseline_kwh_100") or 0.0),
            "ref_km": float(s.get("cons_baseline_ref_km") or 0.0),
            "ref_kwh": float(s.get("cons_baseline_ref_kwh") or 0.0),
            "updated_at": str(s.get("cons_baseline_updated_at") or ""),
        }

    def compute_avg_consumption_kwh_per_100km(self, fallback: float = 17.2) -> float:
        """Compute continuous average consumption (kWh/100km), seamlessly incorporating any onboard computer baseline."""
        e_km, e_kwh = self.storage.total_trip_energy_totals()
        s = self.storage.settings or {}
        b_km = float(s.get("cons_baseline_km") or 0.0)
        b_cons = float(s.get("cons_baseline_kwh_100") or 0.0)

        if b_km > 0.0 and 6.0 <= b_cons <= 55.0:
            ref_km = float(s.get("cons_baseline_ref_km") or 0.0)
            ref_kwh = float(s.get("cons_baseline_ref_kwh") or 0.0)
            delta_km = max(0.0, e_km - ref_km)
            delta_kwh = max(0.0, e_kwh - ref_kwh)
            base_kwh = (b_km * b_cons) / 100.0
            tot_km = b_km + delta_km
            tot_kwh = base_kwh + delta_kwh
            if tot_km > 0.0 and tot_kwh > 0.0:
                val = (tot_kwh / tot_km) * 100.0
                if 6.0 <= val <= 55.0:
                    return round(val, 2)

        if e_km >= 5.0 and e_kwh > 0.0:
            val = (e_kwh / e_km) * 100.0
            if 6.0 <= val <= 50.0:
                return round(val, 2)
        return fallback

    def _get_learned_consumption_kwh_per_100km(self) -> float:
        s = self.storage.settings or {}
        b_km = float(s.get("cons_baseline_km") or 0.0)
        b_cons = float(s.get("cons_baseline_kwh_100") or 0.0)
        if b_km > 0.0 and 6.0 <= b_cons <= 50.0:
            return self.compute_avg_consumption_kwh_per_100km(fallback=b_cons)

        trips = self.storage.trips
        e_km = 0.0
        e_kwh = 0.0
        for t in trips:
            km = float(t.get("km") or 0.0)
            kwh = float(t.get("kwh") or 0.0)
            cons = float(t.get("consumption") or 0.0)
            if km >= 5.0 and kwh > 0.0 and 6.0 <= cons <= 45.0:
                e_km += km
                e_kwh += kwh
        if e_km >= 10.0 and e_kwh > 0.0:
            val = (e_kwh / e_km) * 100.0
            if 7.0 <= val <= 45.0:
                return round(val, 2)
        return 17.5

    def _init_sub_soc(self) -> bool:
        """Initialize or resync persistent Sub-SoC state from live sensors."""
        raw_soc = self.get_sensor_float(SENSOR_SOC)
        if raw_soc is None:
            return False
        now_ts = dt_util.now().timestamp()
        odo_km = self.get_odometer_km()
        s = self.storage.settings
        dirty = False

        has_dec = abs(raw_soc - round(raw_soc)) > 0.02
        if has_dec and not s.get("sub_soc_has_native_decimals"):
            s["sub_soc_has_native_decimals"] = True
            dirty = True

        est = _safe_float(s.get("sub_soc_est"))
        if s.get("sub_soc_has_native_decimals"):
            new_est = round(max(0.0, min(100.0, raw_soc)), 2)
            if est is None or abs(est - new_est) > 0.01:
                s["sub_soc_est"] = new_est
                dirty = True
        else:
            if est is None or abs(est - raw_soc) > 2.5:
                if raw_soc >= 100.0:
                    s["sub_soc_est"] = 100.0
                elif raw_soc <= 0.0:
                    s["sub_soc_est"] = 0.0
                else:
                    s["sub_soc_est"] = round(min(100.0, raw_soc + 0.5), 3)
                s["sub_soc_last_raw"] = raw_soc
                s["sub_soc_last_soc_ts"] = now_ts
                dirty = True
            elif s.get("sub_soc_last_raw") is None:
                s["sub_soc_last_raw"] = raw_soc
                s["sub_soc_last_soc_ts"] = now_ts
                dirty = True

        if odo_km is not None and odo_km > 0 and s.get("sub_soc_last_km") is None:
            s["sub_soc_last_km"] = round(odo_km, 3)
            s["sub_soc_last_km_ts"] = now_ts
            dirty = True

        return dirty

    def get_sub_soc(self) -> float | None:
        """Return current fractional SoC (native decimal or persistent Sub-SoC estimate)."""
        raw_soc = self.get_sensor_float(SENSOR_SOC)
        s = self.storage.settings
        if raw_soc is None:
            est_only = _safe_float(s.get("sub_soc_est"))
            return round(est_only, 2) if est_only is not None else None

        if abs(raw_soc - round(raw_soc)) > 0.02:
            s["sub_soc_has_native_decimals"] = True
            s["sub_soc_est"] = round(max(0.0, min(100.0, raw_soc)), 2)
            return s["sub_soc_est"]

        if s.get("sub_soc_has_native_decimals"):
            return round(max(0.0, min(100.0, raw_soc)), 2)

        est = _safe_float(s.get("sub_soc_est"))
        if est is None or abs(est - raw_soc) > 2.5:
            if raw_soc >= 100.0:
                est = 100.0
            elif raw_soc <= 0.0:
                est = 0.0
            else:
                est = raw_soc + 0.5
            s["sub_soc_est"] = round(est, 3)
            s["sub_soc_last_raw"] = raw_soc
            s["sub_soc_last_soc_ts"] = dt_util.now().timestamp()

        if raw_soc >= 100.0:
            est = 100.0
        elif raw_soc <= 0.0:
            est = 0.0
        else:
            est = max(0.0, min(100.0, max(raw_soc - 0.15, min(raw_soc + 0.99, est))))
        return round(est, 2)

    def _update_sub_soc_from_soc(self, raw_soc: float | None, now_ts: float | None = None) -> bool:
        """Calibrate persistent Sub-SoC estimate on raw SoC sensor updates. Returns True if persisted state should save."""
        if raw_soc is None:
            return False
        ts = now_ts if now_ts is not None else dt_util.now().timestamp()
        s = self.storage.settings
        raw_soc = max(0.0, min(100.0, float(raw_soc)))

        if abs(raw_soc - round(raw_soc)) > 0.02:
            s["sub_soc_has_native_decimals"] = True
        if s.get("sub_soc_has_native_decimals"):
            prev_est = _safe_float(s.get("sub_soc_est"))
            s["sub_soc_est"] = round(raw_soc, 2)
            s["sub_soc_last_raw"] = raw_soc
            s["sub_soc_last_soc_ts"] = ts
            return prev_est is None or abs(prev_est - raw_soc) >= 0.5

        prev_raw = _safe_float(s.get("sub_soc_last_raw"))
        est = _safe_float(s.get("sub_soc_est"))
        raw_changed = prev_raw is None or abs(raw_soc - prev_raw) >= 0.5

        if est is None:
            est = 100.0 if raw_soc >= 100.0 else (0.0 if raw_soc <= 0.0 else min(100.0, raw_soc + 0.5))
        elif prev_raw is not None and raw_soc > prev_raw + 0.5:
            # Charging / SoC increased
            if raw_soc >= 100.0:
                est = 100.0
            elif raw_soc - prev_raw <= 1.2:
                # Just crossed integer threshold upward (e.g. 50 -> 51)
                est = raw_soc + 0.10
            else:
                est = min(100.0, raw_soc + 0.50)
        elif prev_raw is not None and raw_soc < prev_raw - 0.5:
            # Discharging / SoC decreased
            if raw_soc <= 0.0:
                est = 0.0
            elif prev_raw - raw_soc <= 1.2:
                # Just crossed integer threshold downward (e.g. 19 -> 18 means real SoC is just below 19.0)
                if est > raw_soc + 0.98:
                    est = raw_soc + 0.92
                elif est < raw_soc:
                    est = raw_soc + 0.15
                else:
                    est = 0.70 * est + 0.30 * (raw_soc + 0.88)
            else:
                # Multi-percent jump (e.g. after offline period / missed poll)
                if est > raw_soc + 0.98 or est < raw_soc:
                    est = min(100.0, raw_soc + 0.50)
        else:
            # Same integer SoC confirmed again: keep within [raw_soc, raw_soc + 0.98]
            if raw_soc >= 100.0:
                est = 100.0
            elif raw_soc <= 0.0:
                est = 0.0
            else:
                if est > raw_soc + 0.98:
                    est = raw_soc + 0.90
                elif est < raw_soc:
                    est = raw_soc + 0.15

        s["sub_soc_est"] = round(max(0.0, min(100.0, est)), 3)
        s["sub_soc_last_raw"] = raw_soc
        s["sub_soc_last_soc_ts"] = ts
        return raw_changed

    def _update_sub_soc_from_odometer(self, odo_km: float | None, now_ts: float | None = None) -> None:
        """Advance persistent Sub-SoC estimate on odometer increases (avoiding double deduction)."""
        if odo_km is None or odo_km <= 0:
            return
        ts = now_ts if now_ts is not None else dt_util.now().timestamp()
        s = self.storage.settings

        if s.get("sub_soc_has_native_decimals"):
            s["sub_soc_last_km"] = round(odo_km, 3)
            s["sub_soc_last_km_ts"] = ts
            return

        last_km = _safe_float(s.get("sub_soc_last_km"))
        last_km_ts = float(s.get("sub_soc_last_km_ts") or 0.0)
        last_soc_ts = float(s.get("sub_soc_last_soc_ts") or 0.0)
        est = _safe_float(s.get("sub_soc_est"))
        last_raw = _safe_float(s.get("sub_soc_last_raw"))

        if est is None:
            self._init_sub_soc()
            est = _safe_float(s.get("sub_soc_est"))
            last_raw = _safe_float(s.get("sub_soc_last_raw"))

        if last_km is not None and odo_km > last_km and est is not None:
            dkm = odo_km - last_km
            if 0.0 < dkm <= 500.0:
                total_dt = max(1.0, ts - last_km_ts) if last_km_ts > 0 else 60.0
                eff_frac = 1.0
                if last_soc_ts > last_km_ts > 0:
                    if total_dt <= 45.0 * 60.0:
                        eff_frac = max(0.0, min(1.0, (ts - last_soc_ts) / total_dt))
                    elif ts - last_soc_ts <= 15.0 * 60.0:
                        est_drive_s = max(120.0, dkm * 1.15 * 60.0)
                        eff_frac = max(0.0, min(1.0, (ts - last_soc_ts) / est_drive_s))

                eff_dkm = dkm * eff_frac
                dt_h = total_dt / 3600.0
                speed = (dkm / dt_h) if (0.002 < dt_h < 2.0) else 50.0
                factor = 1.0
                if speed > 105.0:
                    factor = 1.18
                elif speed > 85.0:
                    factor = 1.08
                elif speed < 22.0:
                    factor = 1.10

                cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
                base_cons = self._get_learned_consumption_kwh_per_100km()
                base_pct_per_km = ((base_cons / 100.0) / cap) * 100.0

                new_est = max(0.0, est - eff_dkm * base_pct_per_km * factor)
                if last_raw is not None:
                    new_est = max(max(0.0, last_raw - 0.15), new_est)
                s["sub_soc_est"] = round(new_est, 3)

        s["sub_soc_last_km"] = round(odo_km, 3)
        s["sub_soc_last_km_ts"] = ts

    def _record_active_trip_node(self, now_ts: float | None = None) -> None:
        """Append (ts, km, sub_soc) and compact raw telemetry [ts, km, raw_soc] to active trip."""
        if self._active_trip is None:
            return
        km = self.get_odometer_km()
        soc = self.get_sub_soc()
        raw_soc = self.get_sensor_float(SENSOR_SOC)
        if km is None:
            return
        ts = now_ts if now_ts is not None else dt_util.now().timestamp()

        if raw_soc is not None:
            raw_nodes: list[list[float]] = self._active_trip.setdefault("raw_nodes", [])
            pt_raw = [int(round(ts)), round(float(km), 3), round(float(raw_soc), 2)]
            if not raw_nodes or pt_raw[1] > raw_nodes[-1][1] + 0.05 or abs(pt_raw[2] - raw_nodes[-1][2]) >= 0.05:
                if len(raw_nodes) < 180:
                    raw_nodes.append(pt_raw)

        if soc is None:
            return
        nodes: list[dict[str, float]] = self._active_trip.setdefault("nodes", [])
        if not nodes:
            nodes.append({"ts": ts, "km": round(km, 3), "soc": round(soc, 2)})
            return
        last = nodes[-1]
        if km > last["km"] + 0.05:
            nodes.append({"ts": ts, "km": round(km, 3), "soc": round(soc, 2)})
        elif abs(km - last["km"]) <= 0.05 and abs(soc - last["soc"]) >= 0.05:
            last["soc"] = round(soc, 2)
            last["ts"] = ts

    @staticmethod
    def _speed_consumption_factor(speed_kmh: float) -> float:
        """Relative aerodynamic + city stop-and-go consumption curve normalized around 1.0."""
        v = max(10.0, min(180.0, float(speed_kmh)))
        if v < 30.0:
            return 1.04 + (30.0 - v) * 0.004
        if v <= 75.0:
            return 0.92 + abs(v - 60.0) * 0.002
        if v <= 100.0:
            return 0.95 + (v - 75.0) * 0.0048
        return 1.07 + (v - 100.0) * 0.0075

    def _build_trip_profile_from_nodes(
        self,
        nodes: list[dict[str, float]],
        start_ts: float,
        start_km: float,
        start_soc: float | None,
        total_km: float | None = None,
        end_ts: float | None = None,
        end_soc: float | None = None,
        trip_cons: float | None = None,
    ) -> list[dict[str, Any]]:
        """Build a noise-free, energy-conserving, full-span consumption profile from trip nodes."""
        if len(nodes) < 3 or start_soc is None:
            return []

        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        has_native_dec = bool(self.storage.settings.get("sub_soc_has_native_decimals"))
        base_km = float(start_km) if start_km is not None else float(nodes[0]["km"])
        span_km = max(float(total_km or 0.0), float(nodes[-1]["km"]) - base_km)
        if span_km < 0.5:
            return []

        eff_end_ts = float(end_ts) if (end_ts is not None and end_ts > start_ts) else float(nodes[-1]["ts"])
        eff_end_soc = float(end_soc) if end_soc is not None else float(nodes[-1]["soc"])
        if eff_end_soc > start_soc:
            eff_end_soc = start_soc

        # Clean & normalize node list from exact 0 km to exact span_km
        cleaned: list[dict[str, float]] = [{"ts": float(start_ts), "km": base_km, "soc": float(start_soc)}]
        for n in nodes[1:]:
            nk = float(n["km"])
            nt = float(n["ts"])
            ns = float(n["soc"])
            if nk <= cleaned[-1]["km"] + 0.05:
                continue
            if total_km and nk > base_km + float(total_km) + 0.25:
                continue
            cleaned.append({"ts": max(cleaned[-1]["ts"] + 10.0, nt), "km": nk, "soc": ns})

        target_end_km = base_km + span_km
        if cleaned[-1]["km"] < target_end_km - 0.15:
            cleaned.append({"ts": max(eff_end_ts, cleaned[-1]["ts"] + 30.0), "km": target_end_km, "soc": eff_end_soc})
        else:
            cleaned[-1]["km"] = target_end_km
            cleaned[-1]["soc"] = eff_end_soc
            if eff_end_ts > cleaned[-1]["ts"]:
                cleaned[-1]["ts"] = eff_end_ts

        # Coalesce tiny micro-segments (< min_seg_km) so integer SoC quantization doesn't explode
        min_seg_km = max(0.8, span_km / 14.0)
        merged: list[dict[str, float]] = [cleaned[0]]
        for idx in range(1, len(cleaned) - 1):
            cand = cleaned[idx]
            if (cand["km"] - merged[-1]["km"]) >= min_seg_km and (cand["ts"] - merged[-1]["ts"]) >= 45.0:
                if (target_end_km - cand["km"]) >= min_seg_km * 0.55:
                    merged.append(cand)
        merged.append(cleaned[-1])

        if len(merged) < 3:
            # Keep at least one midpoint if we had >=3 raw nodes so curve spans 0 -> mid -> end cleanly
            if len(cleaned) >= 3:
                mid_n = cleaned[len(cleaned) // 2]
                if mid_n["km"] > cleaned[0]["km"] + 0.15 and mid_n["km"] < cleaned[-1]["km"] - 0.15:
                    merged = [cleaned[0], mid_n, cleaned[-1]]
            if len(merged) < 3:
                return []

        dur_h = max(0.02, (merged[-1]["ts"] - merged[0]["ts"]) / 3600.0)
        trip_avg_spd = min(160.0, max(12.0, span_km / dur_h))

        eff_trip_cons = float(trip_cons or 0.0)
        if not (6.0 <= eff_trip_cons <= 55.0):
            if start_soc > eff_end_soc:
                cand_c = (((start_soc - eff_end_soc) / 100.0) * cap / span_km) * 100.0
                eff_trip_cons = cand_c if (6.0 <= cand_c <= 55.0) else self._get_learned_consumption_kwh_per_100km()
            else:
                eff_trip_cons = self._get_learned_consumption_kwh_per_100km()

        raw_segs: list[dict[str, Any]] = []
        for k in range(1, len(merged)):
            a = merged[k - 1]
            b = merged[k]
            dkm = b["km"] - a["km"]
            if dkm <= 0.05:
                continue
            dt_h = max(0.01, (b["ts"] - a["ts"]) / 3600.0)
            raw_spd = dkm / dt_h
            # Protect final/sparse segments against post-parking poll delay distorting speed
            min_spd = max(12.0, trip_avg_spd * (0.55 if k == len(merged) - 1 else 0.40))
            max_spd = min(180.0, max(110.0, trip_avg_spd * 1.85))
            spd = min(max_spd, max(min_spd, raw_spd))

            phys_prior = eff_trip_cons * self._speed_consumption_factor(spd)
            ds_obs = max(0.0, a["soc"] - b["soc"])
            obs_cons = ((ds_obs / 100.0) * cap / dkm) * 100.0
            obs_clamped = max(max(7.0, eff_trip_cons * 0.62), min(min(46.0, max(42.0, eff_trip_cons * 1.50)), obs_cons))

            alpha = min(0.90, dkm / (dkm + 1.5)) if has_native_dec else min(0.60, dkm / (dkm + 10.0))
            blended_cons = (1.0 - alpha) * phys_prior + alpha * obs_clamped

            raw_segs.append(
                {
                    "ts": b["ts"],
                    "dkm": dkm,
                    "km_mark": b["km"] - base_km,
                    "spd": spd,
                    "cons": blended_cons,
                }
            )

        if len(raw_segs) < 2:
            return []

        # Energy-conservation normalization: distance-weighted mean == eff_trip_cons
        tot_d = sum(s["dkm"] for s in raw_segs)
        w_mean = sum(s["cons"] * s["dkm"] for s in raw_segs) / max(0.1, tot_d)
        if w_mean > 0.1:
            scale = eff_trip_cons / w_mean
            c_lo = max(6.0, eff_trip_cons * 0.58)
            c_hi = min(50.0, max(42.0, eff_trip_cons * 1.52))
            for s in raw_segs:
                s["cons"] = max(c_lo, min(c_hi, s["cons"] * scale))

        # Gentle 3-point smoothing + final micro-renormalization
        if len(raw_segs) >= 3:
            sm_vals = []
            for idx, s in enumerate(raw_segs):
                p_c = raw_segs[max(0, idx - 1)]["cons"]
                n_c = raw_segs[min(len(raw_segs) - 1, idx + 1)]["cons"]
                sm_vals.append((p_c + s["cons"] * 2.0 + n_c) / 4.0)
            for s, v in zip(raw_segs, sm_vals):
                s["cons"] = v
            w_mean2 = sum(s["cons"] * s["dkm"] for s in raw_segs) / max(0.1, tot_d)
            if w_mean2 > 0.1:
                sc2 = eff_trip_cons / w_mean2
                for s in raw_segs:
                    s["cons"] = max(6.0, min(50.0, s["cons"] * sc2))

        # Reconstruct monotonic socSub from exact conserved segment energies (0 km = start_soc, end = eff_end_soc)
        total_energy_w = sum(s["cons"] * s["dkm"] for s in raw_segs)
        total_ds = max(0.0, float(start_soc) - eff_end_soc)
        cur_soc = float(start_soc)

        profile: list[dict[str, Any]] = []
        for idx, s in enumerate(raw_segs):
            if total_energy_w > 0.0 and total_ds > 0.0:
                cur_soc -= total_ds * ((s["cons"] * s["dkm"]) / total_energy_w)
            if idx == len(raw_segs) - 1:
                cur_soc = eff_end_soc
            km_m = round(span_km if idx == len(raw_segs) - 1 else s["km_mark"], 1)
            b_dt = dt_util.as_local(dt_util.utc_from_timestamp(s["ts"]))
            profile.append(
                {
                    "label": f"{km_m:.0f} km" if km_m >= 10 else f"{km_m:.1f} km",
                    "detail": f"{b_dt.strftime('%H:%M')} · ~{round(s['spd'])} km/h",
                    "ts": int(s["ts"] * 1000),
                    "kmMark": km_m,
                    "socSub": round(cur_soc, 1),
                    "speedKmh": round(s["spd"]),
                    "consKwh100": round(s["cons"], 1),
                }
            )

        s_dt = dt_util.as_local(dt_util.utc_from_timestamp(start_ts))
        profile.insert(
            0,
            {
                "label": "0 km",
                "detail": f"{s_dt.strftime('%H:%M')} · Start",
                "ts": int(start_ts * 1000),
                "kmMark": 0.0,
                "socSub": round(float(start_soc), 1),
                "speedKmh": profile[0]["speedKmh"],
                "consKwh100": profile[0]["consKwh100"],
            },
        )
        return profile


    # ------------------------------------------------------------------
    # Automatic Retroactive Update & History Migration Engine
    # ------------------------------------------------------------------
    def _needs_migration(self) -> bool:
        s = self.storage.settings
        if str(s.get("migrated_version") or "") != VERSION:
            return True
        if int(s.get("data_schema_version") or 0) < DATA_SCHEMA_VERSION:
            return True
        if int(s.get("calc_engine_version") or 0) < CALC_ENGINE_VERSION:
            return True
        last_cap = _safe_float(s.get("last_battery_capacity_kwh")) or 0.0
        if last_cap > 0 and abs(last_cap - float(self.battery_capacity_kwh or 77.0)) > 0.05:
            return True
        for t in self.storage.trips:
            if (
                not t.get("subSocApplied")
                or not t.get("dataVersion")
                or int(t.get("calcVersion") or 0) < CALC_ENGINE_VERSION
            ):
                return True
        for ch in self.storage.charges:
            if int(ch.get("calcVersion") or 0) < CALC_ENGINE_VERSION or not ch.get("dataVersion"):
                return True
        return False

    def _recalculate_trip_from_raw_nodes(
        self,
        trip: dict[str, Any],
        learned_cons: float,
    ) -> bool:
        """Replay the current Sub-SoC & consumption calculation engine over persisted rawNodes (works beyond 10-day Recorder!)."""
        raw_nodes = trip.get("rawNodes")
        if not isinstance(raw_nodes, list) or len(raw_nodes) < 2:
            return False
        odo_pts: list[dict[str, float]] = []
        soc_pts: list[dict[str, float]] = []
        for item in raw_nodes:
            if isinstance(item, (list, tuple)) and len(item) >= 3:
                ts_v = _safe_float(item[0])
                km_v = _safe_float(item[1])
                sc_v = _safe_float(item[2])
            elif isinstance(item, dict):
                ts_v = _safe_float(item.get("ts"))
                km_v = _safe_float(item.get("km"))
                sc_v = _safe_float(item.get("soc"))
            else:
                continue
            if ts_v is not None and km_v is not None and km_v > 0:
                odo_pts.append({"ts": ts_v, "val": km_v})
            if ts_v is not None and sc_v is not None:
                soc_pts.append({"ts": ts_v, "val": sc_v})
        if len(odo_pts) < 2 or len(soc_pts) < 2:
            return False
        odo_pts.sort(key=lambda x: x["ts"])
        soc_pts.sort(key=lambda x: x["ts"])

        sub_series = self._build_historical_sub_soc_series(odo_pts, soc_pts, learned_cons)
        if len(sub_series) < 2:
            return False

        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        km = float(trip.get("km") or 0.0)
        if km < 0.5:
            km = round(max(0.0, odo_pts[-1]["val"] - odo_pts[0]["val"]), 1)
        if km < 0.5:
            return False

        t_start_s = odo_pts[0]["ts"]
        t_end_s = odo_pts[-1]["ts"]
        s0 = self._lookup_sub_soc(sub_series, t_start_s, "before")
        s1 = self._lookup_sub_soc(sub_series, t_end_s, "end")
        if s0 is None or s1 is None:
            return False

        trip["socStart"] = round(s0, 1)
        trip["socEnd"] = round(s1, 1)
        if s0 > s1:
            cand_kwh = ((s0 - s1) / 100.0) * cap
            raw_cons = (cand_kwh / km) * 100.0
            if 6.0 <= raw_cons <= 55.0:
                trip["kwh"] = round(cand_kwh, 2)
                trip["consumption"] = round(raw_cons, 1)
            else:
                trip["consumption"] = round(learned_cons, 1)
                trip["kwh"] = round((km * trip["consumption"]) / 100.0, 2)
        else:
            trip["consumption"] = round(learned_cons, 1)
            trip["kwh"] = round((km * trip["consumption"]) / 100.0, 2)

        nodes = self._build_nodes_for_window(
            odo_pts, sub_series, t_start_s, t_end_s, odo_pts[0]["val"], s0, total_km=km, soc_end=s1
        )
        prof = self._build_trip_profile_from_nodes(
            nodes, t_start_s, odo_pts[0]["val"], s0,
            total_km=km, end_ts=t_end_s, end_soc=s1, trip_cons=float(trip.get("consumption") or 0.0),
        )
        if len(prof) >= 2:
            trip["profile"] = prof
        trip["subSocApplied"] = True
        return True

    async def _async_startup_migration(self) -> None:
        try:
            await asyncio.sleep(2.0)
            res = await self.async_run_migrations(force=False, history_days=10)
            _LOGGER.info("EV Cockpit retroactive migration (%s): %s", self.vehicle_name, res)
            if self._has_unnamed_trips():
                self.schedule_trip_name_refresh(force=False)
        except asyncio.CancelledError:
            return
        except Exception:
            _LOGGER.exception("EV Cockpit startup migration failed for %s", self.vehicle_name)

    async def _fetch_recorder_history(self, days: int = 10) -> dict[str, list[Any]]:
        """Fetch recent state history from HA Recorder (gracefully returns empty dict if unavailable)."""
        entity_ids = [
            eid
            for eid in (
                self.sensors.get(SENSOR_SOC),
                self.sensors.get(SENSOR_ODOMETER),
                self.sensors.get(SENSOR_IGNITION),
                self.sensors.get(SENSOR_LOCATION),
            )
            if eid
        ]
        if not entity_ids:
            return {}
        try:
            from homeassistant.components.recorder import get_instance
            from homeassistant.components.recorder.history import get_significant_states
        except Exception:
            return {}

        end_dt = dt_util.utcnow()
        start_dt = end_dt - timedelta(days=max(1, int(days)))

        def _query() -> dict[str, list[Any]]:
            try:
                return get_significant_states(
                    self.hass,
                    start_dt,
                    end_dt,
                    entity_ids,
                    include_start_time_state=True,
                    significant_changes_only=False,
                    minimal_response=False,
                    no_attributes=False,
                )
            except TypeError:
                return get_significant_states(self.hass, start_dt, end_dt, entity_ids)

        try:
            rec = get_instance(self.hass)
            if rec is not None and hasattr(rec, "async_add_executor_job"):
                return await rec.async_add_executor_job(_query)
            return await self.hass.async_add_executor_job(_query)
        except Exception:
            _LOGGER.debug("Recorder history query skipped/failed for %s", self.vehicle_name, exc_info=True)
            return {}

    def _build_historical_sub_soc_series(
        self,
        odo_pts: list[dict[str, float]],
        soc_pts: list[dict[str, float]],
        fallback_cons: float = 17.5,
    ) -> list[dict[str, float]]:
        """Build a continuous fractional Sub-SoC timeline across historical ODO & SOC points."""
        if not soc_pts:
            return []
        has_native_dec = any(abs(p["val"] - round(p["val"])) > 0.02 for p in soc_pts)
        if has_native_dec:
            return [{"ts": p["ts"], "val": round(p["val"], 2), "real_soc": p["val"]} for p in sorted(soc_pts, key=lambda x: x["ts"])]

        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        base_cons = max(6.0, min(50.0, float(fallback_cons or 17.5)))
        base_pct_per_km = ((base_cons / 100.0) / cap) * 100.0

        events: list[dict[str, Any]] = []
        for p in soc_pts:
            events.append({"kind": "soc", "ts": p["ts"], "val": p["val"]})
        for p in odo_pts:
            events.append({"kind": "km", "ts": p["ts"], "val": p["val"]})
        events.sort(key=lambda e: (e["ts"], 0 if e["kind"] == "soc" else 1))

        est: float | None = None
        last_int_soc: float | None = None
        last_soc_ts: float = -1.0
        last_km: float | None = None
        last_km_ts: float = -1.0
        series: list[dict[str, float]] = []

        for ev in events:
            if ev["kind"] == "soc":
                v = max(0.0, min(100.0, float(ev["val"])))
                if est is None:
                    est = 100.0 if v >= 100.0 else (0.0 if v <= 0.0 else min(100.0, v + 0.5))
                elif last_int_soc is not None and v > last_int_soc + 0.5:
                    est = 100.0 if v >= 100.0 else (v + 0.10 if v - last_int_soc <= 1.2 else min(100.0, v + 0.50))
                elif last_int_soc is not None and v < last_int_soc - 0.5:
                    if v <= 0.0:
                        est = 0.0
                    elif last_int_soc - v <= 1.2:
                        if est > v + 0.98:
                            est = v + 0.92
                        elif est < v:
                            est = v + 0.15
                        else:
                            est = 0.70 * est + 0.30 * (v + 0.88)
                    elif est > v + 0.98 or est < v:
                        est = min(100.0, v + 0.50)
                else:
                    if v >= 100.0:
                        est = 100.0
                    elif v <= 0.0:
                        est = 0.0
                    elif est > v + 0.98:
                        est = v + 0.90
                    elif est < v:
                        est = v + 0.15

                last_int_soc = v
                last_soc_ts = ev["ts"]
                series.append({"ts": ev["ts"], "val": round(est, 3), "real_soc": v})
            else:
                km_v = float(ev["val"])
                if last_km is not None and km_v > last_km and est is not None:
                    dkm = km_v - last_km
                    if 0.0 < dkm <= 500.0:
                        total_dt = max(1.0, ev["ts"] - last_km_ts) if last_km_ts > 0 else 60.0
                        eff_frac = 1.0
                        if last_soc_ts > last_km_ts > 0:
                            if total_dt <= 45.0 * 60.0:
                                eff_frac = max(0.0, min(1.0, (ev["ts"] - last_soc_ts) / total_dt))
                            elif ev["ts"] - last_soc_ts <= 15.0 * 60.0:
                                est_drive_s = max(120.0, dkm * 1.15 * 60.0)
                                eff_frac = max(0.0, min(1.0, (ev["ts"] - last_soc_ts) / est_drive_s))
                        eff_dkm = dkm * eff_frac
                        dt_h = total_dt / 3600.0
                        speed = (dkm / dt_h) if (0.002 < dt_h < 2.0) else 50.0
                        factor = 1.18 if speed > 105.0 else (1.08 if speed > 85.0 else (1.10 if speed < 22.0 else 1.0))
                        est = max(0.0, est - eff_dkm * base_pct_per_km * factor)
                        if last_int_soc is not None:
                            est = max(max(0.0, last_int_soc - 0.15), est)
                        series.append({"ts": ev["ts"], "val": round(est, 3), "km": km_v})
                last_km = km_v
                last_km_ts = ev["ts"]
        return series

    @staticmethod
    def _lookup_sub_soc(series: list[dict[str, float]], target_ts: float, mode: str = "end") -> float | None:
        if not series:
            return None
        limit = target_ts if mode == "before" else target_ts + 120.0
        best: float | None = None
        for p in series:
            if p["ts"] <= limit:
                best = p["val"]
            else:
                break
        return round(best, 2) if best is not None else None

    def _build_nodes_for_window(
        self,
        odo_pts: list[dict[str, float]],
        sub_series: list[dict[str, float]],
        start_ts: float,
        end_ts: float,
        km_start: float | None = None,
        soc_start: float | None = None,
        total_km: float | None = None,
        soc_end: float | None = None,
    ) -> list[dict[str, float]]:
        if not odo_pts:
            return []
        # Find the TRUE pre-trip odometer reading (last point at or before start_ts + 15s)
        pre_pt: dict[str, float] | None = None
        for p in odo_pts:
            if p["ts"] <= start_ts + 15.0:
                pre_pt = p
            else:
                break

        win_odo = [p for p in odo_pts if start_ts - 60.0 <= p["ts"] <= end_ts + 180.0]
        if not win_odo and pre_pt is None:
            return []

        if km_start is not None:
            base_km = float(km_start)
        elif pre_pt is not None:
            base_km = float(pre_pt["val"])
        elif win_odo and total_km and (win_odo[-1]["val"] - win_odo[0]["val"]) < float(total_km) * 0.90:
            base_km = max(0.0, float(win_odo[-1]["val"]) - float(total_km))
        elif win_odo:
            base_km = float(win_odo[0]["val"])
        else:
            return []

        s0 = soc_start if soc_start is not None else self._lookup_sub_soc(sub_series, start_ts, "before")
        if s0 is None:
            return []

        max_allowed_km = (base_km + float(total_km) + 0.25) if (total_km and float(total_km) > 0) else float("inf")
        nodes: list[dict[str, float]] = [{"ts": start_ts, "km": base_km, "soc": float(s0)}]
        for p in win_odo:
            if p["ts"] < start_ts:
                continue
            if p["val"] <= nodes[-1]["km"] + 0.05 or p["val"] > max_allowed_km:
                continue
            sp = self._lookup_sub_soc(sub_series, p["ts"], "end")
            nodes.append({"ts": p["ts"], "km": p["val"], "soc": sp if sp is not None else nodes[-1]["soc"]})

        s1 = soc_end if soc_end is not None else self._lookup_sub_soc(sub_series, end_ts, "end")
        if total_km and float(total_km) > 0:
            target_end_km = base_km + float(total_km)
            if nodes[-1]["km"] < target_end_km - 0.15:
                nodes.append({"ts": max(end_ts, nodes[-1]["ts"] + 30.0), "km": target_end_km, "soc": float(s1) if s1 is not None else nodes[-1]["soc"]})
            elif s1 is not None:
                nodes[-1]["soc"] = float(s1)
        elif s1 is not None:
            nodes[-1]["soc"] = float(s1)
        return nodes

    def _extract_history_trips_for_backfill(
        self,
        odo_pts: list[dict[str, float]],
        loc_pts: list[dict[str, Any]],
        ign_pts: list[dict[str, Any]],
        sub_series: list[dict[str, float]],
        learned_cons: float,
    ) -> list[dict[str, Any]]:
        if len(odo_pts) < 2:
            return []
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        raw_trips: list[dict[str, Any]] = []

        def _build_track(t_start: float, t_end: float) -> list[list[float]]:
            track: list[list[float]] = []
            start_loc = None
            end_loc = None
            for lp in loc_pts:
                if lp["ts"] <= t_start + 45.0:
                    start_loc = lp
                if t_end - 120.0 <= lp["ts"] <= t_end + 240.0:
                    if end_loc is None or abs(lp["ts"] - t_end) < abs(end_loc["ts"] - t_end):
                        end_loc = lp
            def _push(lp: dict[str, Any] | None) -> None:
                if not lp or lp.get("lat") is None or lp.get("lon") is None:
                    return
                if not track or abs(track[-1][0] - lp["lat"]) > 0.0001 or abs(track[-1][1] - lp["lon"]) > 0.0001:
                    track.append([lp["lat"], lp["lon"]])
            _push(start_loc)
            for lp in loc_pts:
                if t_start < lp["ts"] < t_end - 30.0:
                    _push(lp)
            _push(end_loc)
            return track[:250]

        def _collect_odo_fallback(pts_slice: list[dict[str, float]]) -> None:
            if len(pts_slice) < 2:
                return
            base_idx = 0
            cur_pts: list[dict[str, float]] = []

            def _push_seg(base_pt: dict[str, float], pts: list[dict[str, float]]) -> None:
                if not pts:
                    return
                km = round(pts[-1]["val"] - base_pt["val"], 1)
                if km < 0.8:
                    return
                t_first = pts[0]["ts"]
                t_end = pts[-1]["ts"]
                lead_s = min(25.0 * 60.0, max(120.0, (pts[0]["val"] - base_pt["val"]) * 1.15 * 60.0))
                t_start = max(base_pt["ts"], t_first - lead_s)
                dur_min = max(2, round((t_end - t_start) / 60.0))
                raw_trips.append(
                    {
                        "t_start": t_start,
                        "t_end": t_end,
                        "km_start": base_pt["val"],
                        "km": km,
                        "dur_min": dur_min,
                        "track": _build_track(t_start, t_end),
                    }
                )

            for i in range(1, len(pts_slice)):
                p = pts_slice[i]
                prev = pts_slice[i - 1]
                if p["val"] <= prev["val"]:
                    if not cur_pts:
                        base_idx = i
                    continue
                cur_pts.append(p)
                next_mv = None
                for j in range(i + 1, len(pts_slice)):
                    if pts_slice[j]["val"] > p["val"]:
                        next_mv = pts_slice[j]
                        break
                gap_min = ((next_mv["ts"] - p["ts"]) / 60.0) if next_mv else 9999.0
                if gap_min > 20.0:
                    _push_seg(pts_slice[base_idx], cur_pts)
                    base_idx = i
                    cur_pts = []
            if cur_pts:
                _push_seg(pts_slice[base_idx], cur_pts)

        # Parse ignition sessions if present
        sessions: list[tuple[float, float]] = []
        if ign_pts:
            cur_on: float | None = None
            for p in sorted(ign_pts, key=lambda x: x["ts"]):
                st = str(p.get("state") or "").strip().lower()
                if not st or st in ("unknown", "unavailable", "none"):
                    continue
                if st in IGNITION_ON_STATES:
                    if cur_on is None:
                        if sessions and p["ts"] - sessions[-1][1] < 20.0:
                            cur_on = sessions.pop()[0]
                        else:
                            cur_on = p["ts"]
                elif st in IGNITION_OFF_STATES:
                    if cur_on is not None:
                        if p["ts"] > cur_on:
                            sessions.append((cur_on, p["ts"]))
                        cur_on = None

        if sessions:
            ign_cov = min(p["ts"] for p in ign_pts)
            pre_odo = [p for p in odo_pts if p["ts"] < ign_cov - 300.0]
            if len(pre_odo) >= 2:
                _collect_odo_fallback(pre_odo)
            for idx, (t_on, t_off) in enumerate(sessions):
                next_on = sessions[idx + 1][0] if idx + 1 < len(sessions) else float("inf")
                end_limit = min(t_off + 180.0, next_on - 10.0)
                base_pt = None
                for op in odo_pts:
                    if op["ts"] <= t_on + 15.0:
                        base_pt = op
                    else:
                        break
                if base_pt is None:
                    base_pt = next((op for op in odo_pts if t_on <= op["ts"] <= end_limit), None)
                if base_pt is None:
                    continue
                move_pts = [op for op in odo_pts if base_pt["ts"] < op["ts"] <= end_limit and op["val"] > base_pt["val"]]
                if not move_pts:
                    continue
                km = round(move_pts[-1]["val"] - base_pt["val"], 1)
                if km < 0.8:
                    continue
                t_soc_end = min(max(t_off, move_pts[-1]["ts"]), end_limit)
                raw_trips.append(
                    {
                        "t_start": t_on,
                        "t_end": t_soc_end,
                        "km_start": base_pt["val"],
                        "km": km,
                        "dur_min": max(1, round((t_off - t_on) / 60.0)),
                        "track": _build_track(t_on, t_soc_end),
                    }
                )
        else:
            _collect_odo_fallback(odo_pts)

        out: list[dict[str, Any]] = []
        for rt in raw_trips:
            s0 = self._lookup_sub_soc(sub_series, rt["t_start"], "before")
            s1 = self._lookup_sub_soc(sub_series, rt["t_end"], "end")
            kwh = 0.0
            cons = 0.0
            if s0 is not None and s1 is not None and s0 > s1:
                cand_kwh = ((s0 - s1) / 100.0) * cap
                raw_cons = (cand_kwh / rt["km"]) * 100.0
                if 6.0 <= raw_cons <= 55.0:
                    kwh = round(cand_kwh, 2)
                    cons = round(raw_cons, 1)
            if cons <= 0.0:
                cons = round(learned_cons, 1)
                kwh = round((rt["km"] * cons) / 100.0, 2)
            nodes = self._build_nodes_for_window(
                odo_pts, sub_series, rt["t_start"], rt["t_end"], rt["km_start"], s0, total_km=rt["km"], soc_end=s1
            )
            profile = self._build_trip_profile_from_nodes(
                nodes, rt["t_start"], rt["km_start"], s0,
                total_km=rt["km"], end_ts=rt["t_end"], end_soc=s1, trip_cons=cons,
            )
            start_dt = dt_util.as_local(dt_util.utc_from_timestamp(rt["t_start"]))
            avg_spd = round((rt["km"] / (rt["dur_min"] / 60.0)), 1) if rt["dur_min"] > 0 else 0.0
            rec: dict[str, Any] = {
                "id": str(int(rt["t_start"] * 1000)),
                "date": start_dt.strftime("%Y-%m-%d"),
                "time": start_dt.strftime("%H:%M"),
                "ts": int(rt["t_start"] * 1000),
                "km": rt["km"],
                "startKm": round(float(rt["km_start"]), 2),
                "endKm": round(float(rt["km_start"]) + float(rt["km"]), 2),
                "kwh": kwh,
                "consumption": cons,
                "duration": rt["dur_min"],
                "avgSpeedKmh": avg_spd,
                "socStart": round(s0, 1) if s0 is not None else None,
                "socEnd": round(s1, 1) if s1 is not None else None,
                "from": "",
                "to": f"Fahrt ({rt['km']:.1f} km)",
                "track": rt["track"],
                "subSocApplied": True,
                "calcVersion": CALC_ENGINE_VERSION,
                "dataVersion": VERSION,
            }
            if len(profile) >= 2:
                rec["profile"] = profile
            out.append(rec)
        return out

    async def async_run_migrations(
        self,
        force: bool = False,
        history_days: int = 10,
        recorder_states: dict[str, list[Any]] | None = None,
    ) -> dict[str, Any]:
        """Retroactively upgrade stored trips, charges, and settings across version updates."""
        if not force and not self._needs_migration():
            return {"skipped": True, "upgraded_trips": 0, "backfilled_trips": 0, "upgraded_charges": 0}

        states_map = recorder_states if recorder_states is not None else await self._fetch_recorder_history(history_days)
        soc_eid = self.sensors.get(SENSOR_SOC, "")
        odo_eid = self.sensors.get(SENSOR_ODOMETER, "")
        ign_eid = self.sensors.get(SENSOR_IGNITION, "")
        loc_eid = self.sensors.get(SENSOR_LOCATION, "")

        odo_unit = ""
        if odo_eid:
            st_odo = self.hass.states.get(odo_eid)
            if st_odo:
                odo_unit = str(st_odo.attributes.get("unit_of_measurement", "")).strip().lower()
        odo_factor = KM_PER_MILE if odo_unit in ("mi", "mile", "miles") else 1.0

        def _state_ts(st: Any) -> float | None:
            dt_obj = getattr(st, "last_changed", None) or getattr(st, "last_updated", None)
            if isinstance(dt_obj, datetime):
                return dt_obj.timestamp()
            if isinstance(st, dict):
                raw_ts = st.get("ts")
                if raw_ts is not None:
                    return float(raw_ts)
                parsed = _parse_iso_to_dt(st.get("last_changed") or st.get("last_updated"))
                return parsed.timestamp() if parsed else None
            return None

        def _state_val(st: Any) -> str:
            return str(st.get("state", "")) if isinstance(st, dict) else str(getattr(st, "state", ""))

        def _state_attrs(st: Any) -> dict[str, Any]:
            return dict(st.get("attributes") or {}) if isinstance(st, dict) else dict(getattr(st, "attributes", None) or {})

        soc_pts: list[dict[str, float]] = []
        for st in states_map.get(soc_eid, []) or []:
            val = _safe_float(_state_val(st))
            ts = _state_ts(st)
            if val is not None and ts is not None:
                soc_pts.append({"ts": ts, "val": val})
        soc_pts.sort(key=lambda x: x["ts"])

        odo_pts: list[dict[str, float]] = []
        for st in states_map.get(odo_eid, []) or []:
            val = _safe_float(_state_val(st))
            ts = _state_ts(st)
            if val is not None and val > 0 and ts is not None:
                odo_pts.append({"ts": ts, "val": val * odo_factor})
        odo_pts.sort(key=lambda x: x["ts"])

        ign_pts: list[dict[str, Any]] = []
        for st in states_map.get(ign_eid, []) or []:
            ts = _state_ts(st)
            s_val = _state_val(st).strip()
            if ts is not None and s_val:
                ign_pts.append({"ts": ts, "state": s_val})
        ign_pts.sort(key=lambda x: x["ts"])

        loc_pts: list[dict[str, Any]] = []
        for st in states_map.get(loc_eid, []) or []:
            ts = _state_ts(st)
            attrs = _state_attrs(st)
            lat = _safe_float(attrs.get("latitude"))
            lon = _safe_float(attrs.get("longitude"))
            if ts is not None and lat is not None and lon is not None:
                loc_pts.append({"ts": ts, "lat": lat, "lon": lon})
        loc_pts.sort(key=lambda x: x["ts"])

        learned_cons = self._get_learned_consumption_kwh_per_100km()
        sub_series = self._build_historical_sub_soc_series(odo_pts, soc_pts, learned_cons)
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))

        ha_min_ts = odo_pts[0]["ts"] - 3600.0 if odo_pts else 0.0
        ha_max_ts = odo_pts[-1]["ts"] + 3600.0 if odo_pts else 0.0
        has_ha = len(odo_pts) >= 2 and len(sub_series) >= 2

        upgraded_trips = 0
        backfilled_trips = 0
        upgraded_charges = 0

        last_cap = _safe_float(self.storage.settings.get("last_battery_capacity_kwh")) or 0.0
        capacity_changed = last_cap > 0 and abs(last_cap - cap) > 0.05
        calc_engine_upgraded = int(self.storage.settings.get("calc_engine_version") or 0) < CALC_ENGINE_VERSION

        # 1. Retroactively upgrade ALL stored trips (Recorder window + persisted rawNodes + formula updates)
        for t in self.storage.trips:
            changed = False
            ts_ms = int(t.get("ts") or 0)
            if ts_ms <= 0 and t.get("date"):
                dt_parsed = _parse_iso_to_dt(f"{t['date']}T{t.get('time') or '12:00'}:00")
                if dt_parsed:
                    ts_ms = int(dt_parsed.timestamp() * 1000)
                    t["ts"] = ts_ms
                    changed = True
            if not t.get("id") and ts_ms > 0:
                t["id"] = str(ts_ms)
                changed = True

            km = float(t.get("km") or 0.0)
            dur_min = max(1, int(t.get("duration") or max(2, round(km * 1.2))))
            t_start_s = ts_ms / 1000.0 if ts_ms > 0 else 0.0
            t_end_s = t_start_s + dur_min * 60.0

            is_external_calibrated = (
                str(t.get("source") or "") in ("google_timeline", "manual_reconstructed")
                or (
                    bool(t.get("subSocApplied"))
                    and float(t.get("consumption") or 0.0) > 0.0
                    and float(t.get("kwh") or 0.0) > 0.0
                    and str(t.get("date") or "") < "2026-11-19"
                )
            )
            is_manual_cons = bool(t.get("consumptionManual"))
            needs_calc_refresh = (
                force
                or capacity_changed
                or calc_engine_upgraded
                or int(t.get("calcVersion") or 0) < CALC_ENGINE_VERSION
                or not t.get("subSocApplied")
                or (not t.get("profile") and not is_external_calibrated)
            )

            upgraded_from_recorder = False
            if (
                has_ha
                and not is_manual_cons
                and not is_external_calibrated
                and needs_calc_refresh
                and ha_min_ts <= t_start_s <= ha_max_ts
                and km >= 0.5
            ):
                s0 = self._lookup_sub_soc(sub_series, t_start_s, "before")
                s1 = self._lookup_sub_soc(sub_series, t_end_s, "end")
                old_s0 = _safe_float(t.get("socStart"))
                old_s1 = _safe_float(t.get("socEnd"))

                plausible = True
                if s0 is not None and old_s0 is not None and abs(s0 - old_s0) > 2.0:
                    plausible = False
                if s1 is not None and old_s1 is not None and abs(s1 - old_s1) > 2.0:
                    plausible = False

                if plausible and s0 is not None and s1 is not None:
                    t["socStart"] = round(s0, 1)
                    t["socEnd"] = round(s1, 1)
                    if s0 > s1:
                        cand_kwh = ((s0 - s1) / 100.0) * cap
                        raw_cons = (cand_kwh / km) * 100.0
                        if 6.0 <= raw_cons <= 55.0:
                            t["kwh"] = round(cand_kwh, 2)
                            t["consumption"] = round(raw_cons, 1)
                    km_start_hint = _safe_float(t.get("startKm"))
                    nodes = self._build_nodes_for_window(
                        odo_pts, sub_series, t_start_s, t_end_s, km_start_hint, s0, total_km=km, soc_end=s1
                    )
                    prof = self._build_trip_profile_from_nodes(
                        nodes,
                        t_start_s,
                        nodes[0]["km"] if nodes else 0.0,
                        s0,
                        total_km=km,
                        end_ts=t_end_s,
                        end_soc=s1,
                        trip_cons=float(t.get("consumption") or 0.0),
                    )
                    if len(prof) >= 2:
                        t["profile"] = prof
                    if nodes:
                        t["startKm"] = round(float(nodes[0]["km"]), 2)
                        t["endKm"] = round(float(nodes[-1]["km"]), 2)

                    # Persist compact rawNodes from Recorder so future updates can recalculate even after 10 days!
                    win_raw: list[list[float]] = []
                    for op in odo_pts:
                        if t_start_s - 60.0 <= op["ts"] <= t_end_s + 120.0:
                            raw_s_val = None
                            for sp in soc_pts:
                                if sp["ts"] <= op["ts"] + 60.0:
                                    raw_s_val = sp["val"]
                                else:
                                    break
                            if raw_s_val is not None:
                                win_raw.append([int(round(op["ts"])), round(op["val"], 3), round(raw_s_val, 2)])
                    if len(win_raw) >= 2:
                        t["rawNodes"] = win_raw[:180]
                    t["subSocApplied"] = True
                    upgraded_from_recorder = True
                    changed = True

            # Trips outside Recorder window: retroactively replay persisted rawNodes or recalculate from SoC delta!
            if not upgraded_from_recorder and not is_manual_cons and needs_calc_refresh and km >= 0.5:
                if not is_external_calibrated and isinstance(t.get("rawNodes"), list) and len(t["rawNodes"]) >= 2:
                    if self._recalculate_trip_from_raw_nodes(t, learned_cons):
                        changed = True
                elif not is_external_calibrated:
                    s0_s = _safe_float(t.get("socStart"))
                    s1_s = _safe_float(t.get("socEnd"))
                    if s0_s is not None and s1_s is not None and s0_s > s1_s:
                        cand_kwh = ((s0_s - s1_s) / 100.0) * cap
                        raw_cons = (cand_kwh / km) * 100.0
                        if 6.0 <= raw_cons <= 55.0:
                            new_kwh = round(cand_kwh, 2)
                            new_cons = round(raw_cons, 1)
                            if abs(float(t.get("kwh") or 0.0) - new_kwh) >= 0.01 or abs(float(t.get("consumption") or 0.0) - new_cons) >= 0.1:
                                t["kwh"] = new_kwh
                                t["consumption"] = new_cons
                                changed = True

            # Fallback for any trip still missing valid consumption/energy
            if km >= 0.5 and (float(t.get("consumption") or 0.0) <= 0.0 or float(t.get("kwh") or 0.0) <= 0.0):
                t["consumption"] = round(learned_cons, 1)
                t["kwh"] = round((km * t["consumption"]) / 100.0, 2)
                changed = True

            if km >= 0.5 and dur_min > 0:
                calc_spd = round(km / (dur_min / 60.0), 1)
                if 1.0 <= calc_spd <= 250.0 and float(t.get("avgSpeedKmh") or 0.0) != calc_spd:
                    t["avgSpeedKmh"] = calc_spd
                    changed = True
            if km >= 0.5 and (force or int(t.get("calcVersion") or 0) < CALC_ENGINE_VERSION or not isinstance(t.get("roadClassBreakdown"), dict)):
                rc_bd = self._estimate_road_class_breakdown(t)
                if t.get("roadClassBreakdown") != rc_bd:
                    t["roadClassBreakdown"] = rc_bd
                    changed = True

            if int(t.get("calcVersion") or 0) != CALC_ENGINE_VERSION:
                t["calcVersion"] = CALC_ENGINE_VERSION
                changed = True
            if str(t.get("dataVersion") or "") != VERSION:
                t["dataVersion"] = VERSION
                changed = True

            if changed:
                upgraded_trips += 1

        # 2. Backfill missing trips from Recorder history (with tight dedup so outbound/return aren't merged)
        if has_ha:
            hist_trips = self._extract_history_trips_for_backfill(odo_pts, loc_pts, ign_pts, sub_series, learned_cons)
            for ht in hist_trips:
                h_start = int(ht.get("ts") or 0)
                h_end = h_start + max(2, int(ht.get("duration") or 0)) * 60000
                dup = False
                for jt in self.storage.trips:
                    j_start = int(jt.get("ts") or 0)
                    j_end = j_start + max(2, int(jt.get("duration") or 0)) * 60000
                    start_close = abs(h_start - j_start) <= 10 * 60000
                    km_close = abs(float(ht.get("km") or 0.0) - float(jt.get("km") or 0.0)) <= max(1.5, float(jt.get("km") or 0.0) * 0.25)
                    if (start_close and km_close) or (h_start <= j_end + 2 * 60000 and h_end >= j_start - 2 * 60000):
                        dup = True
                        break
                if not dup:
                    self.storage.data["trips"].append(ht)
                    backfilled_trips += 1
            if backfilled_trips > 0:
                self.storage.data["trips"].sort(key=lambda x: x.get("ts", 0), reverse=True)
                self.storage.data["trips"] = self.storage.data["trips"][:2000]

        # 3. Retroactively recalculate & normalize ALL stored charges (never overwriting costManual)
        for ch in self.storage.charges:
            c_changed = False
            ts_ms = int(ch.get("ts") or 0)
            if ts_ms <= 0 and ch.get("date"):
                dt_parsed = _parse_iso_to_dt(f"{ch['date']}T{ch.get('time') or '12:00'}:00")
                if dt_parsed:
                    ts_ms = int(dt_parsed.timestamp() * 1000)
                    ch["ts"] = ts_ms
                    c_changed = True
            if not ch.get("id") and ts_ms > 0:
                ch["id"] = str(ts_ms)
                c_changed = True

            ch_kwh = float(ch.get("kwh") or 0.0)
            ch_dur = float(ch.get("duration") or 0.0)
            if ch_kwh <= 0.0:
                s0_c = _safe_float(ch.get("socStart"))
                s1_c = _safe_float(ch.get("socEnd"))
                if s0_c is not None and s1_c is not None and s1_c > s0_c:
                    ch_kwh = round(((s1_c - s0_c) / 100.0) * cap, 2)
                    ch["kwh"] = ch_kwh
                    c_changed = True

            if ch_kwh > 0.0 and ch_dur > 0.0 and float(ch.get("avgKw") or 0.0) <= 0.0:
                ch["avgKw"] = round(ch_kwh / (ch_dur / 60.0), 1)
                c_changed = True
            if float(ch.get("peakKw") or 0.0) < float(ch.get("avgKw") or 0.0):
                ch["peakKw"] = ch.get("avgKw")
                c_changed = True

            if not ch.get("costManual") and ch_kwh > 0.0:
                if ch.get("tariffSource") == "dynamic_home" and ch.get("avgTariff") is not None:
                    new_c = round(ch_kwh * float(ch["avgTariff"]), 2)
                    if ch.get("cost") is None or abs(float(ch.get("cost") or 0.0) - new_c) >= 0.01:
                        ch["cost"] = new_c
                        c_changed = True
                elif ch.get("cost") is None:
                    ch["cost"] = round(ch_kwh * self.avg_price_per_kwh, 2)
                    c_changed = True

            if int(ch.get("calcVersion") or 0) != CALC_ENGINE_VERSION:
                ch["calcVersion"] = CALC_ENGINE_VERSION
                c_changed = True
            if str(ch.get("dataVersion") or "") != VERSION:
                ch["dataVersion"] = VERSION
                c_changed = True
            if c_changed:
                upgraded_charges += 1

        # 4. Retroactively recalculate V2X session savings (if not manual)
        upgraded_v2x = 0
        tot_chg_kwh = sum(float(c.get("kwh") or 0.0) for c in self.storage.charges)
        tot_chg_cost = sum(float(c.get("cost") or 0.0) for c in self.storage.charges)
        cur_avg_price = (tot_chg_cost / tot_chg_kwh) if tot_chg_kwh > 0 else self.avg_price_per_kwh
        grid_p = self.get_home_tariff_price() if self.has_home_tariff_config else None
        ref_grid_p = grid_p if (grid_p is not None and grid_p > 0) else 0.32
        for vs in self.storage.v2x_sessions:
            v_changed = False
            v_kwh = float(vs.get("kwh") or 0.0)
            if not vs.get("costManual") and v_kwh > 0.0 and (force or calc_engine_upgraded or int(vs.get("calcVersion") or 0) < CALC_ENGINE_VERSION):
                new_sav = round(v_kwh * max(0.0, ref_grid_p - cur_avg_price), 2)
                if vs.get("savings") != new_sav:
                    vs["savings"] = new_sav
                    v_changed = True
            if int(vs.get("calcVersion") or 0) != CALC_ENGINE_VERSION:
                vs["calcVersion"] = CALC_ENGINE_VERSION
                v_changed = True
            if v_changed:
                upgraded_v2x += 1

        # 5. Sync persistent live Sub-SoC estimate from the latest historical point
        if sub_series:
            latest = sub_series[-1]
            raw_now = self.get_sensor_float(SENSOR_SOC)
            if raw_now is None or abs(latest["val"] - raw_now) <= 1.5:
                self.storage.settings["sub_soc_est"] = round(latest["val"], 3)
                if raw_now is not None:
                    self.storage.settings["sub_soc_last_raw"] = raw_now
                self.storage.settings["sub_soc_last_soc_ts"] = latest["ts"]

        # 6. Auto-consolidate sequential long-distance legs separated by a charging stop (Option A)
        auto_merged_trips = await self._auto_merge_stored_charge_trips()
        if auto_merged_trips:
            upgraded_trips += auto_merged_trips
        self._recompute_cost_ledger()

        self.storage.settings["migrated_version"] = VERSION
        self.storage.settings["data_schema_version"] = DATA_SCHEMA_VERSION
        self.storage.settings["calc_engine_version"] = CALC_ENGINE_VERSION
        self.storage.settings["last_battery_capacity_kwh"] = round(cap, 2)
        await self.storage.async_save()
        self.notify_listeners()

        return {
            "skipped": False,
            "upgraded_trips": upgraded_trips,
            "backfilled_trips": backfilled_trips,
            "upgraded_charges": upgraded_charges,
            "upgraded_v2x": upgraded_v2x,
            "calc_engine_version": CALC_ENGINE_VERSION,
        }


    # ------------------------------------------------------------------
    # Universal Dynamic Home Tariff, Wallbox Meter & Smart Charge Window
    # ------------------------------------------------------------------
    @staticmethod
    def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        r = 6371000.0
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dp = math.radians(lat2 - lat1)
        dl = math.radians(lon2 - lon1)
        a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
        return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))

    @staticmethod
    def _estimate_road_class_breakdown(trip: dict[str, Any]) -> dict[str, float]:
        """Classify trip distance (km) into urban, rural, and motorway.

        Uses a speed-and-flow-oriented classification tuned for EV energy physics:
        - Autobahn (motorway): >= 98 km/h (Autobahn & 4-lane expressways >= 100 km/h)
        - Überland (rural): 55–97 km/h (Landstraßen, Bundesstraßen, & 60–80 km/h urban Schnellstraßen)
        - Innerorts (urban): < 55 km/h (city streets, stop-and-go, Ortsaus-/-einfahrten)
        """
        km = max(0.0, float(trip.get("km") or 0.0))
        if km <= 0.0:
            return {"urban": 0.0, "rural": 0.0, "motorway": 0.0}

        track = trip.get("track") if isinstance(trip.get("track"), list) else []
        pts = [
            p for p in track
            if isinstance(p, (list, tuple)) and len(p) >= 2 and _safe_float(p[0]) is not None and _safe_float(p[1]) is not None
        ]

        # Short trips under 5 km starting & ending in the same town/area (< 3.5 km straight-line)
        # count directly as 100% urban ("Innerorts")
        if km < 5.0:
            if len(pts) >= 2:
                d_ends_km = EvCockpitManager._haversine_meters(
                    float(pts[0][0]), float(pts[0][1]), float(pts[-1][0]), float(pts[-1][1])
                ) / 1000.0
                if d_ends_km <= 3.5:
                    return {"urban": round(km, 2), "rural": 0.0, "motorway": 0.0}
            else:
                return {"urban": round(km, 2), "rural": 0.0, "motorway": 0.0}

        # Build distance-weighted segments from profile speeds (primary when GPS track is sparse)
        prof = trip.get("profile") if isinstance(trip.get("profile"), list) else []
        prof_segs: list[tuple[float, float]] = []
        prev_m = 0.0
        for item in prof:
            if not isinstance(item, dict):
                continue
            m = _safe_float(item.get("kmMark"))
            spd = _safe_float(item.get("speedKmh"))
            if m is not None and m > prev_m + 0.05 and spd is not None and spd > 0:
                prof_segs.append((m - prev_m, spd))
                prev_m = m

        u_km = 0.0
        r_km = 0.0
        m_km = 0.0

        def _add_seg(seg_km: float, spd_kmh: float) -> None:
            nonlocal u_km, r_km, m_km
            if seg_km <= 0.0:
                return
            if spd_kmh >= 98.0:
                m_km += seg_km
            elif spd_kmh >= 55.0:
                r_km += seg_km
            else:
                u_km += seg_km

        dur_h = max(0.05, float(trip.get("duration") or 0.0) / 60.0)
        avg_spd = _safe_float(trip.get("avgSpeedKmh")) or (km / dur_h)

        # If we have a multi-segment profile and only a sparse GPS track (e.g. 2 points start->end),
        # evaluate every profile segment directly instead of collapsing the trip to a single midpoint!
        if prof_segs and (len(pts) <= 3 or len(prof_segs) >= len(pts) - 1):
            p_tot = sum(x[0] for x in prof_segs)
            sc = (km / p_tot) if p_tot > 0.1 else 1.0
            for p_dkm, p_spd in prof_segs:
                _add_seg(p_dkm * sc, p_spd)
        elif len(pts) >= 4:
            seg_dists: list[float] = []
            tot_track_m = 0.0
            for i in range(1, len(pts)):
                dm = EvCockpitManager._haversine_meters(
                    float(pts[i - 1][0]), float(pts[i - 1][1]), float(pts[i][0]), float(pts[i][1])
                )
                seg_dists.append(dm)
                tot_track_m += dm

            if tot_track_m > 100.0:
                scale = km / (tot_track_m / 1000.0)
                p_tot = sum(x[0] for x in prof_segs) if prof_segs else 0.0
                p_scale = (km / p_tot) if p_tot > 0.1 else 1.0
                cum_s_km = 0.0
                for dm in seg_dists:
                    s_km = (dm / 1000.0) * scale
                    if s_km <= 0.0:
                        continue
                    spd = avg_spd
                    if prof_segs:
                        mid_k = cum_s_km + s_km * 0.5
                        acc_k = 0.0
                        for p_dkm, p_spd in prof_segs:
                            w_dkm = p_dkm * p_scale
                            if acc_k <= mid_k <= acc_k + w_dkm:
                                spd = p_spd
                                break
                            acc_k += w_dkm
                    _add_seg(s_km, spd)
                    cum_s_km += s_km
            else:
                _add_seg(km, avg_spd)
        else:
            # No detailed profile or multi-point track: realistic start/end urban approach model
            if km >= 8.0 and avg_spd >= 55.0:
                urban_ends = min(3.2, max(1.2, km * 0.10))
                rem = max(0.0, km - urban_ends)
                if avg_spd >= 90.0:
                    m_share = min(0.78, max(0.35, (avg_spd - 68.0) / 55.0))
                    m_km = rem * m_share
                    r_km = rem - m_km
                    u_km = urban_ends
                else:
                    u_km = urban_ends
                    r_km = rem
            else:
                _add_seg(km, avg_spd)

        tot = u_km + r_km + m_km
        if tot > 0.0 and abs(tot - km) > 0.02:
            f = km / tot
            u_km *= f
            r_km *= f
            m_km *= f

        return {
            "urban": round(u_km, 2),
            "rural": round(r_km, 2),
            "motorway": round(m_km, 2),
        }

    @staticmethod
    def _normalize_tariff_unit(raw_val: float, unit_str: str) -> float:
        """Convert subunit (ct/cent/pence/øre/rappen) or MWh prices into main currency per kWh."""
        u = str(unit_str or "").strip().lower().replace(" ", "")
        if "mwh" in u:
            return raw_val / 1000.0
        subunit_tokens = ("ct", "cent", "pence", "øre", "ore", "öre", "rappen", "rp/", "rp", "grosz", "gr/")
        if any(tok in u for tok in subunit_tokens) or u.startswith(("c/", "p/")):
            return raw_val / 100.0
        return raw_val

    def get_home_tariff_price(self) -> float | None:
        """Return effective home electricity price in main currency/kWh (supports negative prices)."""
        if not self.home_tariff_entity:
            return None
        st = self.hass.states.get(self.home_tariff_entity)
        if not st:
            return None
        raw = _safe_float(st.state)
        if raw is None or abs(raw) > 1000.0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "")
        price = self._normalize_tariff_unit(raw, unit) + self.home_tariff_surcharge
        return round(price, 4)

    def get_home_wallbox_power_kw(self) -> float | None:
        """Return live wallbox power in kW if a wallbox power sensor is configured."""
        if not self.home_wallbox_power_entity:
            return None
        st = self.hass.states.get(self.home_wallbox_power_entity)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kw = (val / 1000.0) if unit in ("w", "watt", "watts") else val
        return round(max(0.0, kw), 2)

    def get_home_wallbox_energy_kwh(self) -> float | None:
        """Return wallbox energy meter reading in kWh if configured."""
        if not self.home_wallbox_energy_entity:
            return None
        st = self.hass.states.get(self.home_wallbox_energy_entity)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None or val < 0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kwh = (val / 1000.0) if unit in ("wh", "watt_hour", "watt_hours") else val
        return round(kwh, 3)

    def _home_location_label(self) -> str:
        lang = str(getattr(self.hass.config, "language", "en") or "en").lower().split("-")[0]
        return {
            "de": "Zuhause (Wallbox)",
            "fr": "Domicile (Wallbox)",
            "es": "Casa (Wallbox)",
        }.get(lang, "Home (Wallbox)")

    def is_at_home(self, active_session: dict[str, Any] | None = None) -> bool:
        """Car- & wallbox-agnostic home detection (wallbox power/energy, HA zone, GPS radius)."""
        # 1. Active wallbox power sensor proves home charging even in garages without GPS
        wb_kw = self.get_home_wallbox_power_kw()
        if wb_kw is not None and wb_kw > 0.25:
            return True

        # 2. Active wallbox energy counter increased during current session
        if active_session is not None:
            wb_start = _safe_float(active_session.get("wb_energy_start"))
            wb_now = self.get_home_wallbox_energy_kwh()
            if wb_start is not None and wb_now is not None and (wb_now - wb_start) >= 0.05:
                return True

        # 3. Vehicle location entity (zone state name OR GPS distance to configured home zone)
        loc_eid = self.sensors.get(SENSOR_LOCATION)
        zone_eid = self.home_zone_entity or DEFAULT_HOME_ZONE_ENTITY
        zone_st = self.hass.states.get(zone_eid) if zone_eid else None

        if loc_eid:
            loc_st = self.hass.states.get(loc_eid)
            if loc_st:
                st_low = str(loc_st.state or "").strip().lower()
                accepted_names = {"home", "zuhause"}
                if zone_eid and "." in zone_eid:
                    accepted_names.add(zone_eid.split(".", 1)[1].strip().lower())
                if zone_st:
                    fn = str(zone_st.attributes.get("friendly_name") or "").strip().lower()
                    if fn:
                        accepted_names.add(fn)
                if st_low in accepted_names:
                    return True

                pt = self.get_gps_coords()
                if pt:
                    z_lat = _safe_float(zone_st.attributes.get("latitude")) if zone_st else None
                    z_lon = _safe_float(zone_st.attributes.get("longitude")) if zone_st else None
                    z_rad = _safe_float(zone_st.attributes.get("radius")) if zone_st else None
                    if z_lat is None or z_lon is None:
                        z_lat = _safe_float(getattr(self.hass.config, "latitude", None))
                        z_lon = _safe_float(getattr(self.hass.config, "longitude", None))
                    if z_lat is not None and z_lon is not None:
                        radius_m = max(150.0, float(z_rad or 100.0))
                        if self._haversine_meters(pt[0], pt[1], z_lat, z_lon) <= radius_m:
                            return True
            return False

        # 4. Fallback for cars WITHOUT GPS/location sensor and WITHOUT wallbox sensor:
        #    if user explicitly configured a home tariff sensor, apply it to AC charging (<24 kW)
        if self.has_home_tariff_config and not self.home_wallbox_power_entity and not self.home_wallbox_energy_entity:
            return not self.is_dc_charging_now()
        return False

    def _effective_active_charge_kw(self, is_home: bool) -> float:
        if is_home:
            wb_kw = self.get_home_wallbox_power_kw()
            if wb_kw is not None and wb_kw > 0.1:
                return wb_kw
        return self.get_charge_power_kw()

    def _accumulate_active_charge_cost(self, now_ts: float | None = None) -> None:
        """Integrate time-weighted energy & cost slice for the currently active charge session."""
        sess = self._active_charge
        if not sess:
            return
        ts = now_ts if now_ts is not None else dt_util.now().timestamp()

        if not sess.get("is_home") and self.is_at_home(sess):
            sess["is_home"] = True
        is_home = bool(sess.get("is_home"))

        last_ts = float(sess.get("last_cost_ts") or ts)
        last_kw = float(sess.get("last_cost_kw") or 0.0)
        last_price = _safe_float(sess.get("last_tariff_price"))

        dt_s = ts - last_ts
        if 0.0 < dt_s <= 3600.0 and is_home and last_price is not None and last_kw > 0.1:
            d_kwh = last_kw * (dt_s / 3600.0)
            sess["kwh_acc"] = float(sess.get("kwh_acc") or 0.0) + d_kwh
            sess["cost_acc"] = float(sess.get("cost_acc") or 0.0) + (d_kwh * last_price)

        cur_kw = self._effective_active_charge_kw(is_home)
        cur_price = self.get_home_tariff_price() if is_home else None
        sess["last_cost_ts"] = ts
        sess["last_cost_kw"] = cur_kw if cur_kw > 0.1 else last_kw
        if cur_price is not None:
            sess["last_tariff_price"] = cur_price
            samples: list[float] = sess.setdefault("price_samples", [])
            if not samples or abs(samples[-1] - cur_price) > 0.0001:
                samples.append(cur_price)

    def extract_tariff_forecast_slots(self) -> list[tuple[datetime, datetime, float]]:
        """Parse upcoming price slots from any common HA dynamic tariff integration."""
        if not self.home_tariff_entity:
            return []
        st = self.hass.states.get(self.home_tariff_entity)
        if not st or not isinstance(st.attributes, dict):
            return []

        attrs = st.attributes
        unit = str(attrs.get("unit_of_measurement") or "")
        raw_slots: list[tuple[datetime, datetime, float]] = []

        def _parse_entry(item: Any) -> tuple[datetime, datetime, float] | None:
            if not isinstance(item, dict):
                return None
            p_raw = None
            for pk in (
                "total", "value", "price", "price_per_kwh", "value_inc_vat",
                "marketprice", "spot_price", "cost", "rate", "per_kwh",
            ):
                if pk in item:
                    p_raw = _safe_float(item.get(pk))
                    if p_raw is not None:
                        break
            if p_raw is None:
                return None
            s_dt = None
            for sk in ("start", "startsAt", "start_time", "valid_from", "from", "datetime", "time", "timestamp"):
                if item.get(sk):
                    s_dt = _parse_iso_to_dt(item.get(sk))
                    if s_dt is not None:
                        break
            if s_dt is None:
                return None
            e_dt = None
            for ek in ("end", "endsAt", "end_time", "valid_to", "to"):
                if item.get(ek):
                    e_dt = _parse_iso_to_dt(item.get(ek))
                    if e_dt is not None:
                        break
            if e_dt is None or e_dt <= s_dt:
                e_dt = s_dt + timedelta(hours=1)
            norm_p = self._normalize_tariff_unit(p_raw, unit) + self.home_tariff_surcharge
            return (s_dt, e_dt, round(norm_p, 4))

        # 1. Dict-list attributes (Nordpool raw_today/raw_tomorrow, EPEX data, Tibber/Octopus prices/rates)
        for key in ("raw_today", "raw_tomorrow", "data", "prices", "rates", "forecast", "price_info"):
            val = attrs.get(key)
            if isinstance(val, list):
                for item in val:
                    parsed = _parse_entry(item)
                    if parsed is not None:
                        raw_slots.append(parsed)

        # 2. Numeric-list attributes ("today" / "tomorrow" as 24 hourly or 96 15-min floats)
        if not raw_slots:
            local_today = dt_util.as_local(dt_util.now()).replace(hour=0, minute=0, second=0, microsecond=0)
            for day_offset, key in ((0, "today"), (1, "tomorrow")):
                val = attrs.get(key)
                if not isinstance(val, list) or not val:
                    continue
                if isinstance(val[0], dict):
                    for item in val:
                        parsed = _parse_entry(item)
                        if parsed is not None:
                            raw_slots.append(parsed)
                else:
                    nums = [_safe_float(x) for x in val]
                    if all(x is not None for x in nums) and len(nums) in (24, 48, 96):
                        slot_min = int(1440 / len(nums))
                        day_start = local_today + timedelta(days=day_offset)
                        for idx, num in enumerate(nums):
                            assert num is not None
                            s_dt = day_start + timedelta(minutes=idx * slot_min)
                            e_dt = s_dt + timedelta(minutes=slot_min)
                            norm_p = self._normalize_tariff_unit(num, unit) + self.home_tariff_surcharge
                            raw_slots.append((s_dt, e_dt, round(norm_p, 4)))

        if not raw_slots:
            return []

        # Deduplicate by start timestamp and sort chronologically
        by_start: dict[float, tuple[datetime, datetime, float]] = {}
        for slot in raw_slots:
            by_start[slot[0].timestamp()] = slot
        return [by_start[k] for k in sorted(by_start.keys())]

    def find_cheapest_charge_start(
        self,
        local_now: datetime,
        dep_dt: datetime,
        dur_sec: float,
    ) -> tuple[datetime, float] | None:
        """Find the cheapest contiguous charging window [start, start+dur_sec] before departure."""
        if dur_sec <= 60.0 or dep_dt <= local_now:
            return None
        slots = self.extract_tariff_forecast_slots()
        if not slots:
            return None

        latest_start = dep_dt - timedelta(seconds=dur_sec)
        if latest_start <= local_now:
            return (local_now, self.get_home_tariff_price() or 0.0)

        # Build candidate start times (now + each slot boundary within [now, latest_start])
        candidates: list[datetime] = [local_now]
        for s_dt, _, _ in slots:
            if local_now < s_dt <= latest_start:
                candidates.append(s_dt)
        candidates.append(latest_start)

        best_start: datetime | None = None
        best_avg_price = float("inf")
        for cand in candidates:
            win_end = cand + timedelta(seconds=dur_sec)
            covered_s = 0.0
            weighted_p = 0.0
            for s_dt, e_dt, price in slots:
                ov_s = max(cand, s_dt)
                ov_e = min(win_end, e_dt)
                if ov_e > ov_s:
                    sec = (ov_e - ov_s).total_seconds()
                    covered_s += sec
                    weighted_p += sec * price
            if covered_s >= dur_sec * 0.75:
                avg_p = weighted_p / covered_s
                if avg_p < best_avg_price - 1e-6:
                    best_avg_price = avg_p
                    best_start = cand

        if best_start is None:
            return None
        return (best_start, round(best_avg_price, 4))

    def _get_ac_charge_ref_kw(self) -> float:
        """Return realistic home AC charging power in kW (never polluted by past DC fast charges)."""
        wb_kw = self.get_home_wallbox_power_kw()
        if wb_kw is not None and 1.2 <= wb_kw <= 22.5:
            return wb_kw
        live_kw = self.get_charge_power_kw()
        if 1.2 <= live_kw < 24.0:
            return live_kw
        saved_ac = _safe_float(self.storage.settings.get("last_ac_charge_kw"))
        if saved_ac is not None and 1.2 <= saved_ac <= 22.5:
            return saved_ac
        saved_any = _safe_float(self.storage.settings.get("last_charge_kw"))
        if saved_any is not None and 1.2 <= saved_any < 24.0:
            return saved_any
        return 11.0

    def _build_smart_charge_plan(self, now_dt: datetime | None = None) -> dict[str, Any] | None:
        """Compute optimal contiguous charging window before departure for UI preview & scheduler."""
        if not (self.home_smart_charge_enabled and self.has_home_tariff_config):
            return None
        local_now = dt_util.as_local(now_dt or dt_util.now())
        soc = self.get_sensor_float(SENSOR_SOC)
        if soc is None:
            return None
        target_soc = float(self.storage.settings.get("ha_charge_limit", 80))
        if soc >= target_soc:
            return None
        t_str = str(self.storage.settings.get("charge_timer_time", "07:00:00"))
        dep_dt = self._parse_today_time(local_now, t_str)
        if not dep_dt:
            return None
        if dep_dt <= local_now:
            dep_dt = dep_dt + timedelta(days=1)

        ref_kw = self._get_ac_charge_ref_kw()
        kwh_needed = max(0.0, (target_soc - soc) / 100.0 * self.battery_capacity_kwh)
        dur_sec = (kwh_needed / ref_kw) * 3600.0
        if dur_sec <= 60.0:
            return None

        best = self.find_cheapest_charge_start(local_now, dep_dt, dur_sec)
        if best is None:
            return None
        best_start, best_avg_price = best
        best_end = best_start + timedelta(seconds=dur_sec)
        cur_price = self.get_home_tariff_price()
        est_savings = (
            round(max(0.0, (cur_price - best_avg_price) * kwh_needed), 2)
            if cur_price is not None
            else 0.0
        )
        return {
            "startTime": best_start.strftime("%H:%M"),
            "endTime": best_end.strftime("%H:%M"),
            "startTs": int(best_start.timestamp() * 1000),
            "endTs": int(best_end.timestamp() * 1000),
            "avgPrice": round(best_avg_price, 4),
            "currentPrice": cur_price,
            "estSavings": est_savings,
            "durMin": max(1, round(dur_sec / 60.0)),
            "kwhNeeded": round(kwh_needed, 1),
            "refKw": round(ref_kw, 1),
            "targetSoc": round(target_soc),
            "waitingForWindow": best_start > (local_now + timedelta(minutes=2)),
        }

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

    def compute_stats(self) -> dict[str, float]:
        trips = self.storage.trips
        charges = self.storage.charges

        avg_cons = self.compute_avg_consumption_kwh_per_100km(fallback=17.2)

        total_kwh = sum(float(c.get("kwh", 0)) for c in charges)
        total_cost = sum(float(c.get("cost", 0)) for c in charges)
        avg_price = (total_cost / total_kwh) if total_kwh > 0 else self.avg_price_per_kwh
        cost_100 = avg_cons * avg_price

        now_ym = dt_util.now().strftime("%Y-%m")
        month_cost = sum(float(c.get("cost", 0)) for c in charges if str(c.get("date", "")).startswith(now_ym))
        month_cost += self.compute_active_monthly_abo_cost(now_ym)

        sub_soc_val = self.get_sub_soc()
        soc = sub_soc_val if sub_soc_val is not None else (self.get_sensor_float(SENSOR_SOC) or 0.0)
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

        v2x_kw = self.get_v2x_power_kw()
        v2x_min_soc = self.get_sensor_float(SENSOR_V2X_LIMIT)
        if v2x_min_soc is None:
            v2x_min_soc = float(self.storage.settings.get("camping_min_soc") or 20.0)
        avail_kwh = max(0.0, ((soc - v2x_min_soc) / 100.0) * self.battery_capacity_kwh)
        v2x_rem_min = int(round((avail_kwh / v2x_kw) * 60.0)) if (self.is_v2x_discharging() and v2x_kw > 0.05) else 0
        v2x_total_kwh = sum(float(s.get("kwh") or 0.0) for s in self.storage.v2x_sessions)
        grid_p = self.get_home_tariff_price() if self.has_home_tariff_config else None
        ref_grid_p = grid_p if (grid_p is not None and grid_p > 0) else 0.32
        stored_v2x_sav = sum(
            float(s.get("savings"))
            for s in self.storage.v2x_sessions
            if _safe_float(s.get("savings")) is not None
        )
        v2x_savings = round(
            stored_v2x_sav if stored_v2x_sav > 0 else v2x_total_kwh * max(0.0, ref_grid_p - avg_price),
            2,
        )

        return {
            "avg_consumption": disp_cons,
            "cost_per_100km": disp_cost_100,
            "monthly_cost": round(month_cost, 2),
            "time_to_80": int(time_to_80),
            "time_to_100": int(time_to_100),
            "charge_power": round(live_kw, 1),
            "sub_soc": round(sub_soc_val, 1) if sub_soc_val is not None else None,
            "home_tariff_price": self.get_home_tariff_price(),
            "battery_cycles": self.compute_battery_cycles(),
            "v2x_power_kw": round(v2x_kw, 2),
            "v2x_energy_kwh": round(v2x_total_kwh, 2),
            "v2x_remaining_minutes": v2x_rem_min,
            "v2x_savings": v2x_savings,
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
        elif entity_id in (
            self.home_tariff_entity,
            self.home_wallbox_power_entity,
            self.home_wallbox_energy_entity,
        ) and entity_id:
            if self._active_charge is not None:
                self._accumulate_active_charge_cost()
        elif entity_id == self.sensors.get(SENSOR_CHARGE_LOG):
            self.hass.async_create_task(self._on_charge_log_update())
        elif entity_id in (self.sensors.get(SENSOR_CHARGING), self.sensors.get(SENSOR_POWER), self.sensors.get(SENSOR_SOC)):
            if entity_id == self.sensors.get(SENSOR_SOC):
                soc = _safe_float(new_state.state)
                if self._update_sub_soc_from_soc(soc):
                    self.hass.async_create_task(self.storage.async_save())
                self._record_active_trip_node()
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
        odo_km = self.get_odometer_km()
        if odo_km is None or odo_km <= 0:
            if odo_val is None or odo_val <= 0:
                return
            odo_km = odo_val
        if not self.sensors.get(SENSOR_IGNITION):
            if self._last_odo_val is not None and odo_km > self._last_odo_val:
                if self._active_trip is None:
                    self._start_trip(start_km_override=self._last_odo_val)
                self._cancel_task(self._trip_close_task)
                self._trip_close_task = self.hass.async_create_task(self._delayed_finish_trip(20 * 60))
        self._update_sub_soc_from_odometer(odo_km)
        self._record_active_trip_node()
        self._last_odo_val = odo_km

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
        start_sub_soc = self.get_sub_soc()
        if start_sub_soc is None:
            start_sub_soc = self.get_sensor_float(SENSOR_SOC)
        pt = self.get_gps_coords()
        init_nodes = (
            [{"ts": now.timestamp(), "km": round(float(start_km), 3), "soc": round(float(start_sub_soc), 2)}]
            if start_sub_soc is not None
            else []
        )
        start_soc_raw = self.get_sensor_float(SENSOR_SOC)
        init_raw_nodes = (
            [[int(round(now.timestamp())), round(float(start_km), 3), round(float(start_soc_raw), 2)]]
            if start_soc_raw is not None
            else []
        )
        self._active_trip = {
            "start_ts": now.timestamp(),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M"),
            "start_km": start_km,
            "start_soc": start_sub_soc,
            "start_soc_raw": start_soc_raw,
            "nodes": init_nodes,
            "raw_nodes": init_raw_nodes,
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
        if self.storage.settings.get("active_trip") is not None:
            self.storage.settings["active_trip"] = None
            await self.storage.async_save()
        if not trip:
            return

        end_km = self.get_odometer_km()
        if end_km is None:
            return
        dist = round(max(0.0, end_km - float(trip["start_km"])), 1)
        if dist < 0.5:
            return

        now_ts = dt_util.now().timestamp()
        self._update_sub_soc_from_odometer(end_km, now_ts)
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

        if consumption <= 0.0 and dist >= 0.5:
            consumption = round(learned_cons, 1)
            used_kwh = round((dist * consumption) / 100.0, 2)

        nodes: list[dict[str, float]] = list(trip.get("nodes") or [])
        if end_soc is not None:
            if not nodes or end_km > nodes[-1]["km"] + 0.05:
                nodes.append({"ts": now_ts, "km": round(float(end_km), 3), "soc": round(float(end_soc), 2)})
            else:
                nodes[-1]["soc"] = round(float(end_soc), 2)
                nodes[-1]["ts"] = now_ts

        profile = self._build_trip_profile_from_nodes(
            nodes,
            float(trip["start_ts"]),
            float(trip["start_km"]),
            float(start_soc) if start_soc is not None else None,
            total_km=dist,
            end_ts=now_ts,
            end_soc=float(end_soc) if end_soc is not None else None,
            trip_cons=consumption,
        )

        pt = self.get_gps_coords()
        track: list[list[float]] = trip["track"]
        if pt and (not track or abs(track[-1][0] - pt[0]) > 0.0001 or abs(track[-1][1] - pt[1]) > 0.0001):
            track.append(pt)

        dur_min = max(1, round((now_ts - float(trip["start_ts"])) / 60.0))

        raw_nodes: list[list[float]] = list(trip.get("raw_nodes") or [])
        if raw_end_soc is not None:
            end_raw_pt = [int(round(now_ts)), round(float(end_km), 3), round(float(raw_end_soc), 2)]
            if not raw_nodes or end_raw_pt[1] > raw_nodes[-1][1] + 0.05 or abs(end_raw_pt[2] - raw_nodes[-1][2]) >= 0.05:
                if len(raw_nodes) < 180:
                    raw_nodes.append(end_raw_pt)

        record: dict[str, Any] = {
            "id": str(int(trip["start_ts"] * 1000)),
            "date": trip["date"],
            "time": trip["time"],
            "ts": int(trip["start_ts"] * 1000),
            "km": dist,
            "startKm": round(float(trip["start_km"]), 2),
            "endKm": round(float(end_km), 2),
            "kwh": used_kwh,
            "consumption": consumption,
            "duration": dur_min,
            "socStart": round(start_soc, 1) if start_soc is not None else None,
            "socEnd": round(end_soc, 1) if end_soc is not None else None,
            "socStartRaw": round(float(trip["start_soc_raw"]), 2) if trip.get("start_soc_raw") is not None else None,
            "socEndRaw": round(float(raw_end_soc), 2) if raw_end_soc is not None else None,
            "from": "",
            "to": f"Fahrt ({dist:.1f} km)",
            "track": track[:250],
            "subSocApplied": True,
            "calcVersion": CALC_ENGINE_VERSION,
            "dataVersion": VERSION,
        }
        if len(raw_nodes) >= 2:
            record["rawNodes"] = raw_nodes[:180]
        if len(profile) >= 2:
            record["profile"] = profile
        record["roadClassBreakdown"] = self._estimate_road_class_breakdown(record)
        await self.storage.async_add_trip(record)
        await self._try_auto_merge_with_previous_trip(record)
        await self.async_recompute_cost_ledger()
        self.schedule_trip_name_refresh(force=False)


    # ------------------------------------------------------------------
    # Long-Distance Trip Consolidation (Auto on Charge Stop & Manual Merge)
    # ------------------------------------------------------------------
    @staticmethod
    def _trip_id_str(trip: dict[str, Any]) -> str:
        return str(trip.get("id") or trip.get("ts") or "")

    @staticmethod
    def _trip_end_ts_sec(trip: dict[str, Any]) -> float:
        start_s = float(trip.get("ts") or 0) / 1000.0
        drive_min = float(trip.get("driveDuration") or trip.get("duration") or 0)
        total_min = float(trip.get("totalDuration") or drive_min or 0)
        return start_s + max(1.0, total_min) * 60.0

    def _find_charges_in_window(
        self,
        win_start_s: float,
        win_end_s: float,
        ref_pt: list[float] | None = None,
    ) -> list[dict[str, Any]]:
        matched: list[dict[str, Any]] = []
        for c in self.storage.charges:
            c_start_s = float(c.get("ts") or 0) / 1000.0
            if c_start_s <= 0:
                continue
            c_dur_min = max(1.0, float(c.get("duration") or 0))
            c_end_s = c_start_s + c_dur_min * 60.0
            if c_end_s >= win_start_s - 10 * 60.0 and c_start_s <= win_end_s + 10 * 60.0:
                matched.append(c)
        matched.sort(key=lambda x: float(x.get("ts") or 0))
        return matched

    def _build_consolidated_trip(
        self,
        raw_trips: list[dict[str, Any]],
        auto_merged: bool = False,
    ) -> dict[str, Any] | None:
        # Flatten if any selected trip was previously merged
        flat_legs: list[dict[str, Any]] = []
        for item in sorted(raw_trips, key=lambda x: float(x.get("ts") or 0)):
            if isinstance(item.get("legs"), list) and len(item["legs"]) >= 2:
                for sub in item["legs"]:
                    flat_legs.append(dict(sub))
            else:
                copy_leg = {k: v for k, v in item.items() if k not in ("legs", "stops", "mergedTrip", "autoMerged")}
                flat_legs.append(copy_leg)

        flat_legs.sort(key=lambda x: float(x.get("ts") or 0))
        if len(flat_legs) < 2:
            return None

        first = flat_legs[0]
        last = flat_legs[-1]
        first_start_s = float(first.get("ts") or 0) / 1000.0
        last_end_s = self._trip_end_ts_sec(last)
        if first_start_s <= 0:
            return None

        total_km = round(sum(max(0.0, float(x.get("km") or 0.0)) for x in flat_legs), 1)
        if total_km <= 0.0:
            return None

        total_kwh = round(sum(max(0.0, float(x.get("kwh") or 0.0)) for x in flat_legs), 2)
        drive_min = max(1, round(sum(max(1.0, float(x.get("driveDuration") or x.get("duration") or 0.0)) for x in flat_legs)))

        stops: list[dict[str, Any]] = []
        charge_min_total = 0
        pause_min_total = 0

        for idx in range(len(flat_legs) - 1):
            leg_a = flat_legs[idx]
            leg_b = flat_legs[idx + 1]
            gap_start_s = self._trip_end_ts_sec(leg_a)
            gap_end_s = float(leg_b.get("ts") or 0) / 1000.0
            gap_min = max(0, round((gap_end_s - gap_start_s) / 60.0))

            trk_a = leg_a.get("track") if isinstance(leg_a.get("track"), list) else []
            trk_b = leg_b.get("track") if isinstance(leg_b.get("track"), list) else []
            stop_pt = trk_a[-1] if trk_a else (trk_b[0] if trk_b else None)
            stop_loc = str(leg_a.get("to") or leg_b.get("from") or "").strip()
            if stop_loc.startswith("Fahrt ("):
                stop_loc = ""

            charges_in_gap = self._find_charges_in_window(gap_start_s, gap_end_s, stop_pt)
            if charges_in_gap:
                c_dur = sum(max(1, round(float(c.get("duration") or 0))) for c in charges_in_gap)
                c_dur = min(gap_min, c_dur) if gap_min > 0 else c_dur
                p_dur = max(0, gap_min - c_dur)
                charge_min_total += c_dur
                pause_min_total += p_dur
                c0 = charges_in_gap[0]
                c_last = charges_in_gap[-1]
                c_kwh = round(sum(float(c.get("kwh") or 0.0) for c in charges_in_gap), 1)
                c_cost = round(sum(float(c.get("cost") or 0.0) for c in charges_in_gap), 2)
                c_peak = max((float(c.get("peakKw") or 0.0) for c in charges_in_gap), default=0.0)
                c_type = "DC" if any(str(c.get("type") or "").upper() == "DC" for c in charges_in_gap) else "AC"
                c_loc_name = str(c0.get("location") or "").strip()
                disp_loc = stop_loc or (c_loc_name if c_loc_name not in ("DC Schnellladung", "AC Ladevorgang", "Ladestation") else "")
                stop_rec: dict[str, Any] = {
                    "type": "charge",
                    "afterLeg": idx + 1,
                    "startTs": int(round(gap_start_s * 1000)),
                    "endTs": int(round(gap_end_s * 1000)),
                    "time": datetime.fromtimestamp(gap_start_s, tz=dt_util.DEFAULT_TIME_ZONE).strftime("%H:%M"),
                    "duration": gap_min,
                    "chargeDuration": c_dur,
                    "pauseDuration": p_dur,
                    "location": disp_loc,
                    "chargeType": c_type,
                    "kwh": c_kwh,
                    "cost": c_cost,
                    "peakKw": round(c_peak, 1),
                    "socStart": c0.get("socStart") if c0.get("socStart") is not None else leg_a.get("socEnd"),
                    "socEnd": c_last.get("socEnd") if c_last.get("socEnd") is not None else leg_b.get("socStart"),
                }
                if stop_pt and len(stop_pt) >= 2:
                    stop_rec["lat"] = stop_pt[0]
                    stop_rec["lon"] = stop_pt[1]
                stops.append(stop_rec)
            else:
                pause_min_total += gap_min
                stop_rec = {
                    "type": "pause",
                    "afterLeg": idx + 1,
                    "startTs": int(round(gap_start_s * 1000)),
                    "endTs": int(round(gap_end_s * 1000)),
                    "time": datetime.fromtimestamp(gap_start_s, tz=dt_util.DEFAULT_TIME_ZONE).strftime("%H:%M"),
                    "duration": gap_min,
                    "chargeDuration": 0,
                    "pauseDuration": gap_min,
                    "location": stop_loc,
                    "socStart": leg_a.get("socEnd"),
                    "socEnd": leg_b.get("socStart"),
                }
                if stop_pt and len(stop_pt) >= 2:
                    stop_rec["lat"] = stop_pt[0]
                    stop_rec["lon"] = stop_pt[1]
                stops.append(stop_rec)

        total_elapsed_min = max(
            drive_min + charge_min_total + pause_min_total,
            round((last_end_s - first_start_s) / 60.0),
        )
        # Reconcile pause_min_total so drive + charge + pause == total_elapsed_min
        pause_min_total = max(0, total_elapsed_min - drive_min - charge_min_total)

        cons = round((total_kwh / total_km) * 100.0, 1) if total_km > 0 and total_kwh > 0 else round(float(first.get("consumption") or 0.0), 1)
        avg_spd = round(total_km / (drive_min / 60.0), 1) if drive_min > 0 else None

        # Merge tracks, profiles & roadClassBreakdown across all legs
        merged_track: list[list[float]] = []
        merged_profile: list[dict[str, Any]] = []
        cum_km = 0.0
        u_sum = 0.0
        r_sum = 0.0
        m_sum = 0.0

        for leg in flat_legs:
            leg_km = max(0.0, float(leg.get("km") or 0.0))
            for pt in (leg.get("track") or []):
                if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                    if not merged_track or abs(merged_track[-1][0] - float(pt[0])) > 0.00005 or abs(merged_track[-1][1] - float(pt[1])) > 0.00005:
                        merged_track.append([float(pt[0]), float(pt[1])])

            leg_prof = leg.get("profile") if isinstance(leg.get("profile"), list) else []
            if leg_prof:
                for p_idx, sp in enumerate(leg_prof):
                    if not isinstance(sp, dict):
                        continue
                    mk = float(sp.get("kmMark") or 0.0)
                    if p_idx == 0 and mk <= 0.05 and merged_profile:
                        continue
                    sp_copy = dict(sp)
                    sp_copy["kmMark"] = round(cum_km + mk, 2)
                    merged_profile.append(sp_copy)

            bd = leg.get("roadClassBreakdown") if isinstance(leg.get("roadClassBreakdown"), dict) else self._estimate_road_class_breakdown(leg)
            u_sum += float(bd.get("urban") or 0.0)
            r_sum += float(bd.get("rural") or 0.0)
            m_sum += float(bd.get("motorway") or 0.0)
            cum_km += leg_km

        from_name = str(first.get("from") or "").strip()
        to_name = str(last.get("to") or "").strip()
        if to_name.startswith("Fahrt ("):
            to_name = f"Langstrecke ({total_km:.1f} km)"

        merged_tags: list[str] = []
        seen_tags: set[str] = set()
        merged_excluded_tags: list[str] = []
        seen_ex_tags: set[str] = set()
        merged_extra_costs: list[dict[str, Any]] = []
        for src_t in raw_trips:
            for tg in (src_t.get("tags") or []):
                tg_s = str(tg or "").strip()
                if tg_s and tg_s.lower() not in seen_tags:
                    seen_tags.add(tg_s.lower())
                    merged_tags.append(tg_s)
            for ex_tg in (src_t.get("excludedTags") or []):
                ex_s = str(ex_tg or "").strip()
                if ex_s and ex_s.lower() not in seen_ex_tags and ex_s.lower() not in seen_tags:
                    seen_ex_tags.add(ex_s.lower())
                    merged_excluded_tags.append(ex_s)
            for ec in (src_t.get("extraCosts") or []):
                if isinstance(ec, dict):
                    merged_extra_costs.append(dict(ec))

        merged_id = f"m_{int(first.get('ts') or 0)}_{int(last.get('ts') or 0)}"
        merged_rec: dict[str, Any] = {
            "id": merged_id,
            "date": first.get("date") or "",
            "time": first.get("time") or "",
            "ts": int(first.get("ts") or 0),
            "km": total_km,
            "startKm": first.get("startKm"),
            "endKm": last.get("endKm"),
            "kwh": total_kwh,
            "consumption": cons,
            "duration": drive_min,
            "driveDuration": drive_min,
            "chargeDuration": charge_min_total,
            "pauseDuration": pause_min_total,
            "totalDuration": total_elapsed_min,
            "socStart": first.get("socStart"),
            "socEnd": last.get("socEnd"),
            "from": from_name,
            "to": to_name,
            "track": merged_track[:320],
            "subSocApplied": any(bool(x.get("subSocApplied")) for x in flat_legs),
            "mergedTrip": True,
            "autoMerged": auto_merged,
            "tags": merged_tags,
            "excludedTags": merged_excluded_tags,
            "extraCosts": merged_extra_costs,
            "extraCostsTotal": round(sum(float(x.get("amount") or 0.0) for x in merged_extra_costs), 2),
            "legs": flat_legs,
            "stops": stops,
            "roadClassBreakdown": {
                "urban": round(u_sum, 2),
                "rural": round(r_sum, 2),
                "motorway": round(m_sum, 2),
            },
            "calcVersion": CALC_ENGINE_VERSION,
            "dataVersion": VERSION,
        }
        if avg_spd is not None and 1.0 <= avg_spd <= 250.0:
            merged_rec["avgSpeedKmh"] = avg_spd
        if len(merged_profile) >= 2:
            merged_rec["profile"] = merged_profile
        return merged_rec

    def _should_auto_merge_pair(self, prev_trip: dict[str, Any], next_trip: dict[str, Any]) -> bool:
        """Option A: Automatically link two sequential legs when a charging session took place during the stop."""
        if prev_trip.get("noAutoMerge") or next_trip.get("noAutoMerge"):
            return False
        prev_km = float(prev_trip.get("km") or 0.0)
        next_km = float(next_trip.get("km") or 0.0)
        if prev_km < 15.0 or next_km < 10.0:
            return False

        gap_start_s = self._trip_end_ts_sec(prev_trip)
        gap_end_s = float(next_trip.get("ts") or 0) / 1000.0
        gap_min = (gap_end_s - gap_start_s) / 60.0
        if gap_min < 2.0 or gap_min > 120.0:
            return False

        # Ensure a charging session occurred in this stop window
        charges = self._find_charges_in_window(gap_start_s, gap_end_s)
        if not charges:
            return False

        # Ensure the car didn't simply return home / back to the original trip origin
        prev_trk = prev_trip.get("track") if isinstance(prev_trip.get("track"), list) else []
        next_trk = next_trip.get("track") if isinstance(next_trip.get("track"), list) else []
        if len(prev_trk) >= 1 and len(next_trk) >= 2:
            origin_pt = prev_trk[0]
            dest_pt = next_trk[-1]
            d_origin_dest_km = self._haversine_meters(
                float(origin_pt[0]), float(origin_pt[1]), float(dest_pt[0]), float(dest_pt[1])
            ) / 1000.0
            if d_origin_dest_km < 5.0:
                return False
        return True

    async def _try_auto_merge_with_previous_trip(self, new_trip: dict[str, Any]) -> bool:
        ordered = sorted(self.storage.trips, key=lambda x: float(x.get("ts") or 0))
        new_id = self._trip_id_str(new_trip)
        idx = next((i for i, t in enumerate(ordered) if self._trip_id_str(t) == new_id), -1)
        if idx <= 0:
            return False
        prev_trip = ordered[idx - 1]
        if not self._should_auto_merge_pair(prev_trip, new_trip):
            return False
        merged = self._build_consolidated_trip([prev_trip, new_trip], auto_merged=True)
        if not merged:
            return False
        return await self.storage.async_merge_trips(
            [self._trip_id_str(prev_trip), new_id],
            merged,
        )

    async def _auto_merge_stored_charge_trips(self) -> int:
        merged_count = 0
        changed = True
        while changed:
            changed = False
            ordered = sorted(self.storage.trips, key=lambda x: float(x.get("ts") or 0))
            for i in range(len(ordered) - 1):
                if self._should_auto_merge_pair(ordered[i], ordered[i + 1]):
                    merged = self._build_consolidated_trip([ordered[i], ordered[i + 1]], auto_merged=True)
                    if merged:
                        ok = await self.storage.async_merge_trips(
                            [self._trip_id_str(ordered[i]), self._trip_id_str(ordered[i + 1])],
                            merged,
                        )
                        if ok:
                            merged_count += 1
                            changed = True
                            break
        return merged_count

    async def async_merge_trips_by_ids(self, trip_ids: list[str]) -> dict[str, Any] | None:
        id_set = {str(x) for x in trip_ids if str(x)}
        selected = [t for t in self.storage.trips if self._trip_id_str(t) in id_set]
        if len(selected) < 2:
            return None
        merged = self._build_consolidated_trip(selected, auto_merged=False)
        if not merged:
            return None
        ok = await self.storage.async_merge_trips([self._trip_id_str(t) for t in selected], merged)
        if not ok:
            return None
        await self.async_recompute_cost_ledger()
        self.schedule_trip_name_refresh(force=False)
        return merged

    async def async_unmerge_trip_by_id(self, trip_id: str) -> bool:
        tid = str(trip_id)
        target = next((t for t in self.storage.trips if self._trip_id_str(t) == tid), None)
        if not target or not isinstance(target.get("legs"), list) or len(target["legs"]) < 2:
            return False
        restored: list[dict[str, Any]] = []
        for leg in target["legs"]:
            leg_copy = dict(leg)
            leg_copy["noAutoMerge"] = True
            leg_copy["roadClassBreakdown"] = self._estimate_road_class_breakdown(leg_copy)
            restored.append(leg_copy)
        ok = await self.storage.async_unmerge_trip(tid, restored)
        if ok:
            await self.async_recompute_cost_ledger()
        return ok



    # ------------------------------------------------------------------
    # Virtual Battery Cost Ledger (Moving-Average kWh Price + Abo Allocation)
    # ------------------------------------------------------------------
    @staticmethod
    def _add_months_iso_str(iso_date: str, months: int) -> str:
        try:
            y, m, d = [int(x) for x in iso_date[:10].split("-")]
            total_m = (y * 12 + (m - 1)) + months
            ny = total_m // 12
            nm = (total_m % 12) + 1
            next_m = datetime(ny + 1, 1, 1) if nm == 12 else datetime(ny, nm + 1, 1)
            max_d = (next_m - timedelta(days=1)).day
            return f"{ny:04d}-{nm:02d}-{min(d, max_d):02d}"
        except Exception:
            return iso_date

    def compute_active_monthly_abo_cost(self, target_ym: str | None = None) -> float:
        """Compute recurring / month-specific subscription cost from persisted abos (survives restarts)."""
        abos = self.storage.settings.get("abos")
        if not isinstance(abos, list) or not abos:
            return max(0.0, round(float(self.monthly_abo_cost or 0.0), 2))
        today_iso = dt_util.now().strftime("%Y-%m-%d")
        total = 0.0
        for abo in abos:
            if not isinstance(abo, dict):
                continue
            try:
                amount = float(abo.get("amount") if abo.get("amount") is not None else abo.get("monthly") or 0.0)
            except (TypeError, ValueError):
                amount = 0.0
            if amount <= 0.0:
                continue
            btype = str(abo.get("billingType") or "recurring").lower()
            start_d = str(abo.get("startDate") or "")[:10]
            if len(start_d) != 10:
                continue
            end_d = str(abo.get("endDate") or "")[:10]
            if target_ym:
                if btype == "once":
                    if start_d <= today_iso and start_d.startswith(target_ym):
                        total += amount
                else:
                    if start_d > today_iso:
                        continue
                    eff_end = end_d if (len(end_d) == 10 and end_d < today_iso) else today_iso
                    cur = start_d
                    guard = 0
                    while cur <= eff_end and guard < 600:
                        guard += 1
                        if cur.startswith(target_ym):
                            total += amount
                        cur = self._add_months_iso_str(cur, 1)
            else:
                # Active monthly run-rate (ongoing recurring subscriptions)
                if btype != "recurring":
                    continue
                if start_d > today_iso:
                    continue
                if len(end_d) == 10 and end_d < today_iso:
                    continue
                total += amount
        return round(total, 2)

    def _compute_charge_abo_allocations(self) -> dict[str, float]:
        """Allocate one-time and recurring charging subscriptions to matching charges in their active window."""
        alloc: dict[str, float] = {}
        abos = self.storage.settings.get("abos")
        if not isinstance(abos, list) or not abos:
            return alloc
        charges = self.storage.charges
        if not charges:
            return alloc

        today_iso = dt_util.now().strftime("%Y-%m-%d")

        for abo in abos:
            if not isinstance(abo, dict):
                continue
            try:
                amount = float(abo.get("amount") if abo.get("amount") is not None else abo.get("monthly") or 0.0)
            except (TypeError, ValueError):
                amount = 0.0
            if amount <= 0.0:
                continue

            btype = str(abo.get("billingType") or "recurring").lower()
            start_d = str(abo.get("startDate") or "")[:10]
            if len(start_d) != 10:
                continue
            end_d = str(abo.get("endDate") or "")[:10]
            abo_name = str(abo.get("name") or "").strip().lower()
            kw_tokens = [
                tok for tok in abo_name.replace("-", " ").replace("/", " ").split()
                if len(tok) >= 4 and tok not in ("pass", "passport", "abo", "urlaub", "monat", "monatlich", "einmalig", "tarif", "lade", "karte")
            ]

            if btype == "once":
                assigned_cid = str(abo.get("assignedChargeId") or "").strip()
                if assigned_cid:
                    direct_match = next(
                        (c for c in charges if str(c.get("id") or c.get("ts") or "") == assigned_cid),
                        None,
                    )
                    if direct_match is not None:
                        alloc[assigned_cid] = alloc.get(assigned_cid, 0.0) + amount
                        continue
                win_end = end_d if len(end_d) == 10 else self._add_months_iso_str(start_d, 1)
                in_win = [c for c in charges if start_d <= str(c.get("date") or "")[:10] <= win_end and float(c.get("kwh") or 0) > 0]
                if not in_win:
                    continue
                targets = []
                if kw_tokens:
                    targets = [c for c in in_win if any(k in str(c.get("location") or "").lower() for k in kw_tokens)]
                if not targets:
                    dc_win = [c for c in in_win if str(c.get("type") or "").upper() == "DC"]
                    targets = dc_win if dc_win else in_win
                tot_kwh = sum(float(c.get("kwh") or 0.0) for c in targets)
                if tot_kwh > 0.0:
                    for c in targets:
                        cid = str(c.get("id") or c.get("ts") or "")
                        alloc[cid] = alloc.get(cid, 0.0) + amount * (float(c.get("kwh") or 0.0) / tot_kwh)
            else:
                eff_end = min(end_d, today_iso) if len(end_d) == 10 else today_iso
                cur_start = start_d
                guard = 0
                while cur_start <= eff_end and guard < 120:
                    guard += 1
                    next_start = self._add_months_iso_str(cur_start, 1)
                    in_period = [
                        c for c in charges
                        if cur_start <= str(c.get("date") or "")[:10] < next_start and float(c.get("kwh") or 0) > 0
                    ]
                    if in_period:
                        targets = []
                        if kw_tokens:
                            targets = [c for c in in_period if any(k in str(c.get("location") or "").lower() for k in kw_tokens)]
                        if not targets:
                            targets = in_period
                        tot_kwh = sum(float(c.get("kwh") or 0.0) for c in targets)
                        if tot_kwh > 0.0:
                            for c in targets:
                                cid = str(c.get("id") or c.get("ts") or "")
                                alloc[cid] = alloc.get(cid, 0.0) + amount * (float(c.get("kwh") or 0.0) / tot_kwh)
                    cur_start = next_start

        return alloc

    def _recompute_cost_ledger(self) -> None:
        """Chronologically replay charges and trips to compute moving-average battery kWh price and exact trip costs."""
        cap = max(20.0, float(self.battery_capacity_kwh or DEFAULT_BATTERY_CAPACITY))
        fallback_price = max(0.05, float(self.avg_price_per_kwh or DEFAULT_AVG_PRICE))
        learned_cons = max(8.0, float(self._get_learned_consumption_kwh_per_100km() or 18.0))

        abo_alloc = self._compute_charge_abo_allocations()

        events: list[tuple[float, int, str, dict[str, Any]]] = []
        for c in self.storage.charges:
            ts_ms = float(c.get("ts") or 0)
            if ts_ms > 0:
                events.append((ts_ms, 0, "charge", c))

        for t in self.storage.trips:
            legs = t.get("legs")
            if isinstance(legs, list) and len(legs) >= 2:
                for leg in legs:
                    if isinstance(leg, dict):
                        ts_ms = float(leg.get("ts") or t.get("ts") or 0)
                        events.append((ts_ms, 1, "leg", leg))
            else:
                ts_ms = float(t.get("ts") or 0)
                events.append((ts_ms, 1, "trip", t))

        events.sort(key=lambda x: (x[0], x[1]))

        bat_kwh = cap * 0.5
        bat_price = fallback_price
        bat_abo_price = 0.0

        for _, _, kind, obj in events:
            if kind == "charge":
                cid = str(obj.get("id") or obj.get("ts") or "")
                billed_kwh = max(0.0, float(obj.get("kwh") or 0.0))
                base_cost = max(0.0, float(obj.get("cost") or 0.0))
                abo_add = max(0.0, float(abo_alloc.get(cid, 0.0)))
                eff_cost = base_cost + abo_add

                s0 = _safe_float(obj.get("socStart"))
                s1 = _safe_float(obj.get("socEnd"))
                if s0 is not None and s1 is not None and s1 > s0:
                    net_added = ((s1 - s0) / 100.0) * cap
                    bat_kwh = max(0.0, (s0 / 100.0) * cap)
                else:
                    net_added = billed_kwh * 0.92

                if net_added > 0.1 and eff_cost > 0.0:
                    total_e = bat_kwh + net_added
                    bat_price = (bat_kwh * bat_price + eff_cost) / total_e
                    bat_abo_price = (bat_kwh * bat_abo_price + abo_add) / total_e
                    bat_kwh = min(cap, total_e)
                obj["aboCostShare"] = round(abo_add, 2)
                obj["effectiveCost"] = round(eff_cost, 2)
            else:
                km = max(0.0, float(obj.get("km") or 0.0))
                kwh = max(0.0, float(obj.get("kwh") or 0.0))
                if kwh <= 0.0 and km > 0.0:
                    cons = float(obj.get("consumption") or learned_cons)
                    kwh = (km * cons) / 100.0

                s0 = _safe_float(obj.get("socStart"))
                if s0 is not None:
                    actual_start_kwh = (s0 / 100.0) * cap
                    if actual_start_kwh > bat_kwh + 3.0:
                        missing_kwh = actual_start_kwh - bat_kwh
                        bat_price = (bat_kwh * bat_price + missing_kwh * fallback_price) / actual_start_kwh
                        bat_abo_price = (bat_kwh * bat_abo_price) / actual_start_kwh
                    bat_kwh = actual_start_kwh

                energy_cost = round(kwh * bat_price, 2)
                abo_share = round(kwh * bat_abo_price, 2)
                extra_list = obj.get("extraCosts") if isinstance(obj.get("extraCosts"), list) else []
                extra_total = round(sum(max(0.0, float(x.get("amount") or 0.0)) for x in extra_list if isinstance(x, dict)), 2)

                obj["batteryPricePerKwh"] = round(bat_price, 4)
                obj["energyCost"] = energy_cost
                obj["aboCostShare"] = abo_share
                obj["extraCostsTotal"] = extra_total
                obj["tripCost"] = round(energy_cost + extra_total, 2)

                bat_kwh = max(0.0, bat_kwh - kwh)

        for t in self.storage.trips:
            legs = t.get("legs")
            if isinstance(legs, list) and len(legs) >= 2:
                e_cost = round(sum(float(lg.get("energyCost") or 0.0) for lg in legs if isinstance(lg, dict)), 2)
                a_share = round(sum(float(lg.get("aboCostShare") or 0.0) for lg in legs if isinstance(lg, dict)), 2)
                tot_kwh = sum(max(0.0, float(lg.get("kwh") or 0.0)) for lg in legs if isinstance(lg, dict))
                extra_list = t.get("extraCosts") if isinstance(t.get("extraCosts"), list) else []
                extra_total = round(sum(max(0.0, float(x.get("amount") or 0.0)) for x in extra_list if isinstance(x, dict)), 2)
                t["energyCost"] = e_cost
                t["aboCostShare"] = a_share
                t["extraCostsTotal"] = extra_total
                t["tripCost"] = round(e_cost + extra_total, 2)
                t["batteryPricePerKwh"] = round(e_cost / tot_kwh, 4) if tot_kwh > 0.05 else round(bat_price, 4)

        self._current_battery_price_eur_kwh = round(bat_price, 4)

    async def async_recompute_cost_ledger(self) -> None:
        self._recompute_cost_ledger()
        await self.storage.async_save()
        self.notify_listeners()

    # ------------------------------------------------------------------
    # Persistent Reverse Geocoding & Structured Trip Naming
    # Pattern: Start-Stadt -> Ziel-Stadt, or (same city) Start-Adresse -> Ziel-Adresse
    # ------------------------------------------------------------------
    @staticmethod
    def _geo_cache_key(lat: float, lon: float) -> str:
        return f"{lat:.4f},{lon:.4f}"

    @staticmethod
    def _is_placeholder_place(val: Any) -> bool:
        s = str(val or "").strip()
        if not s:
            return True
        low = s.lower()
        if low in ("unterwegs", "away", "unknown", "unavailable", "not_home", "en route", "en camino"):
            return True
        if low.startswith(("fahrt (", "langstrecke (", "trip (", "trajet (", "viaje (", "dc schnellladung", "ac ladevorgang", "ladestation")):
            return True
        return False

    def _has_unnamed_trips(self) -> bool:
        for t in self.storage.trips:
            trk = t.get("track")
            if not isinstance(trk, list) or len(trk) < 2:
                continue
            if self._is_placeholder_place(t.get("from")) or self._is_placeholder_place(t.get("to")):
                return True
            for leg in (t.get("legs") or []):
                ltrk = leg.get("track") if isinstance(leg, dict) else None
                if isinstance(ltrk, list) and len(ltrk) >= 2:
                    if self._is_placeholder_place(leg.get("from")) or self._is_placeholder_place(leg.get("to")):
                        return True
        return False

    def _get_geo_cache(self) -> dict[str, dict[str, str]]:
        raw = self.storage.settings.get("geo_cache")
        if not isinstance(raw, dict):
            raw = {}
            self.storage.settings["geo_cache"] = raw
        return raw

    async def _reverse_geocode_nominatim(self, lat: float, lon: float) -> dict[str, str] | None:
        cache = self._get_geo_cache()
        key = self._geo_cache_key(lat, lon)
        cached = cache.get(key)
        if isinstance(cached, dict) and (cached.get("city") or cached.get("address")):
            return cached

        lang = str(getattr(self.hass.config, "language", "de") or "de").split("-")[0].lower()
        url = (
            "https://nominatim.openstreetmap.org/reverse"
            f"?format=jsonv2&lat={lat:.6f}&lon={lon:.6f}&zoom=18&addressdetails=1&accept-language={lang}"
        )
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=12) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit reverse geocode failed for %s: %s", key, err)
            return None

        addr = data.get("address") if isinstance(data, dict) else {}
        if not isinstance(addr, dict):
            addr = {}

        city = str(
            addr.get("city")
            or addr.get("town")
            or addr.get("village")
            or addr.get("municipality")
            or addr.get("hamlet")
            or addr.get("city_district")
            or addr.get("suburb")
            or addr.get("county")
            or ""
        ).strip()

        street = str(
            addr.get("road")
            or addr.get("pedestrian")
            or addr.get("residential")
            or addr.get("living_street")
            or addr.get("footway")
            or addr.get("path")
            or addr.get("square")
            or addr.get("amenity")
            or addr.get("shop")
            or addr.get("neighbourhood")
            or addr.get("suburb")
            or (data.get("name") if isinstance(data, dict) else "")
            or ""
        ).strip()
        house = str(addr.get("house_number") or "").strip()
        address_full = f"{street} {house}".strip() if street else city

        res = {"city": city, "address": address_full}
        if city or address_full:
            cache[key] = res
            if len(cache) > 600:
                for old_k in list(cache.keys())[: len(cache) - 600]:
                    cache.pop(old_k, None)
            return res
        return None

    @staticmethod
    def _format_trip_pair_names(
        s_geo: dict[str, str] | None,
        e_geo: dict[str, str] | None,
    ) -> tuple[str, str]:
        s_city = str((s_geo or {}).get("city") or "").strip()
        e_city = str((e_geo or {}).get("city") or "").strip()
        s_addr = str((s_geo or {}).get("address") or "").strip()
        e_addr = str((e_geo or {}).get("address") or "").strip()

        same_city = bool(s_city and e_city and s_city.lower() == e_city.lower())
        if same_city:
            return (s_addr or s_city, e_addr or e_city)
        return (s_city or s_addr, e_city or e_addr)

    def _apply_geo_to_trip_dict(
        self,
        trip: dict[str, Any],
        cache: dict[str, dict[str, str]],
        force: bool = True,
    ) -> bool:
        changed = False
        trk = trip.get("track") if isinstance(trip.get("track"), list) else []
        if len(trk) >= 2:
            s_pt, e_pt = trk[0], trk[-1]
            if (
                isinstance(s_pt, (list, tuple)) and len(s_pt) >= 2
                and isinstance(e_pt, (list, tuple)) and len(e_pt) >= 2
            ):
                s_lat, s_lon = _safe_float(s_pt[0]), _safe_float(s_pt[1])
                e_lat, e_lon = _safe_float(e_pt[0]), _safe_float(e_pt[1])
                if s_lat is not None and s_lon is not None and e_lat is not None and e_lon is not None:
                    s_geo = cache.get(self._geo_cache_key(s_lat, s_lon))
                    e_geo = cache.get(self._geo_cache_key(e_lat, e_lon))
                    if s_geo or e_geo:
                        new_from, new_to = self._format_trip_pair_names(s_geo, e_geo)
                        if new_from and (force or self._is_placeholder_place(trip.get("from"))):
                            if trip.get("from") != new_from:
                                trip["from"] = new_from
                                changed = True
                        if new_to and (force or self._is_placeholder_place(trip.get("to"))):
                            if trip.get("to") != new_to:
                                trip["to"] = new_to
                                changed = True

        # Also update legs of consolidated long-distance trips
        if isinstance(trip.get("legs"), list):
            for leg in trip["legs"]:
                if isinstance(leg, dict) and self._apply_geo_to_trip_dict(leg, cache, force=force):
                    changed = True

        # Fill empty/generic stop locations while preserving named stations (e.g. IONITY Dietmannsried)
        if isinstance(trip.get("stops"), list):
            for st in trip["stops"]:
                if not isinstance(st, dict):
                    continue
                if not self._is_placeholder_place(st.get("location")):
                    continue
                la = _safe_float(st.get("lat"))
                lo = _safe_float(st.get("lon"))
                if la is None or lo is None:
                    continue
                g = cache.get(self._geo_cache_key(la, lo))
                if g:
                    loc_lbl = str(g.get("city") or g.get("address") or "").strip()
                    if loc_lbl and st.get("location") != loc_lbl:
                        st["location"] = loc_lbl
                        changed = True

        return changed

    def schedule_trip_name_refresh(self, force: bool = False) -> bool:
        """Launch reverse-geocoding trip name refresh in the background without blocking."""
        if self._geo_running and self._geo_task and not self._geo_task.done():
            return False
        self._geo_task = self.hass.async_create_task(self.async_refresh_trip_names(force=force))
        return True

    async def async_refresh_trip_names(self, force: bool = True) -> dict[str, Any]:
        """Resolve GPS start/end points via Nominatim and rename trips cleanly.

        Pattern:
        - Different cities: Start-Stadt -> Ziel-Stadt
        - Same city: Start-Adresse -> Ziel-Adresse
        """
        if self._geo_running:
            return {"running": True, "updated": 0, "fetched": 0}
        self._geo_running = True
        updated = 0
        fetched = 0
        try:
            cache = self._get_geo_cache()
            for t in self.storage.trips:
                if self._apply_geo_to_trip_dict(t, cache, force=force):
                    updated += 1
            if updated:
                await self.storage.async_save()
                self.notify_listeners()

            needed_coords: list[tuple[float, float]] = []
            seen_keys: set[str] = set()

            def _enqueue(lat_raw: Any, lon_raw: Any) -> None:
                la = _safe_float(lat_raw)
                lo = _safe_float(lon_raw)
                if la is None or lo is None:
                    return
                k = self._geo_cache_key(la, lo)
                if k in seen_keys:
                    return
                c_hit = cache.get(k)
                if isinstance(c_hit, dict) and (c_hit.get("city") or c_hit.get("address")):
                    return
                seen_keys.add(k)
                needed_coords.append((la, lo))

            def _scan_trip(tr: dict[str, Any]) -> None:
                needs_this = force or self._is_placeholder_place(tr.get("from")) or self._is_placeholder_place(tr.get("to"))
                trk = tr.get("track") if isinstance(tr.get("track"), list) else []
                if needs_this and len(trk) >= 2:
                    if isinstance(trk[0], (list, tuple)) and len(trk[0]) >= 2:
                        _enqueue(trk[0][0], trk[0][1])
                    if isinstance(trk[-1], (list, tuple)) and len(trk[-1]) >= 2:
                        _enqueue(trk[-1][0], trk[-1][1])
                for lg in (tr.get("legs") or []):
                    if isinstance(lg, dict):
                        _scan_trip(lg)
                for st in (tr.get("stops") or []):
                    if isinstance(st, dict) and self._is_placeholder_place(st.get("location")):
                        _enqueue(st.get("lat"), st.get("lon"))

            for t in self.storage.trips:
                _scan_trip(t)

            dirty_since_save = 0
            for idx, (la, lo) in enumerate(needed_coords):
                res = await self._reverse_geocode_nominatim(la, lo)
                if res:
                    fetched += 1
                    batch_chg = 0
                    for t in self.storage.trips:
                        if self._apply_geo_to_trip_dict(t, cache, force=force):
                            batch_chg += 1
                    if batch_chg:
                        updated += batch_chg
                        dirty_since_save += batch_chg
                    if dirty_since_save >= 4:
                        await self.storage.async_save()
                        self.notify_listeners()
                        dirty_since_save = 0
                if idx < len(needed_coords) - 1:
                    await asyncio.sleep(1.05)

            if dirty_since_save > 0 or fetched > 0:
                await self.storage.async_save()
            self.notify_listeners()
            _LOGGER.info(
                "EV Cockpit trip name refresh (%s): updated=%d, fetched=%d, cache=%d",
                self.vehicle_name,
                updated,
                fetched,
                len(cache),
            )
            return {"running": False, "updated": updated, "fetched": fetched, "pending": 0}
        except asyncio.CancelledError:
            return {"running": False, "updated": updated, "fetched": fetched}
        finally:
            self._geo_running = False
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
            if kw < 24.0:
                self.storage.settings["last_ac_charge_kw"] = round(kw, 1)

        if charging:
            if self._active_charge is None:
                now = dt_util.now()
                now_ts = now.timestamp()
                self._ha_limit_triggered_in_session = False
                is_home_now = self.is_at_home()
                init_price = self.get_home_tariff_price() if is_home_now else None
                init_kw = self._effective_active_charge_kw(is_home_now)
                self._active_charge = {
                    "start_ts": now_ts,
                    "date": now.strftime("%Y-%m-%d"),
                    "time": now.strftime("%H:%M"),
                    "start_soc": round(soc) if soc is not None else None,
                    "curve": [],
                    "kws": [],
                    "is_home": is_home_now,
                    "wb_energy_start": self.get_home_wallbox_energy_kwh(),
                    "last_cost_ts": now_ts,
                    "last_cost_kw": init_kw,
                    "last_tariff_price": init_price,
                    "kwh_acc": 0.0,
                    "cost_acc": 0.0,
                    "price_samples": [init_price] if init_price is not None else [],
                }
                if self.dynamic_charge_polling:
                    self._start_charge_polling_loop()
            else:
                self._accumulate_active_charge_cost()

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
            self._accumulate_active_charge_cost()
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
        if self.storage.settings.get("active_charge") is not None:
            self.storage.settings["active_charge"] = None
            await self.storage.async_save()
        if kwh < 1.0 and d_soc < 2:
            return

        if avg_kw <= 0 and dur_min > 0:
            avg_kw = round(kwh / (dur_min / 60.0), 1)
        if peak_kw <= 0:
            peak_kw = avg_kw

        ctype_hint = self.get_charging_type_hint()
        ctype = "DC" if ("DC" in ctype_hint or peak_kw >= 24.0 or avg_kw >= 22.0) else "AC"

        is_home = bool(session.get("is_home") or (ctype == "AC" and self.is_at_home(session)))
        energy_source = "vehicle"

        # Prefer exact wallbox gross energy meter when charging at home
        if is_home and ctype == "AC":
            wb_start = _safe_float(session.get("wb_energy_start"))
            wb_end = self.get_home_wallbox_energy_kwh()
            if wb_end is not None:
                wb_delta = (wb_end - wb_start) if (wb_start is not None and wb_end >= wb_start) else wb_end
                if 0.5 <= wb_delta <= (self.battery_capacity_kwh * 1.45):
                    kwh = round(wb_delta, 2)
                    energy_source = "wallbox"

        tariff_source = "fallback"
        avg_tariff: float | None = None
        if is_home and ctype == "AC" and self.has_home_tariff_config:
            kwh_acc = float(session.get("kwh_acc") or 0.0)
            cost_acc = float(session.get("cost_acc") or 0.0)
            if kwh_acc >= 0.05:
                avg_tariff = round(cost_acc / kwh_acc, 4)
            else:
                samples = [float(x) for x in (session.get("price_samples") or []) if _safe_float(x) is not None]
                cur_p = self.get_home_tariff_price()
                if samples:
                    avg_tariff = round(sum(samples) / len(samples), 4)
                elif cur_p is not None:
                    avg_tariff = round(cur_p, 4)

            if avg_tariff is not None:
                cost = round(kwh * avg_tariff, 2)
                tariff_source = "dynamic_home"
            else:
                cost = round(kwh * self.avg_price_per_kwh, 2)
        else:
            cost = round(kwh * self.avg_price_per_kwh, 2)

        default_loc = (
            self._home_location_label()
            if (is_home and ctype == "AC")
            else ("DC Schnellladung" if ctype == "DC" else "AC Ladevorgang")
        )

        record: dict[str, Any] = {
            "id": str(int(session["start_ts"] * 1000)),
            "date": session["date"],
            "time": session["time"],
            "ts": int(session["start_ts"] * 1000),
            "kwh": kwh,
            "cost": cost,
            "type": ctype,
            "location": default_loc,
            "duration": dur_min,
            "socStart": start_soc,
            "socEnd": end_soc_int,
            "peakKw": peak_kw,
            "avgKw": avg_kw,
            "curve": session.get("curve", []),
            "odometer": round(self.get_odometer_km() or 0),
            "isHome": is_home and ctype == "AC",
            "tariffSource": tariff_source,
            "energySource": energy_source,
            "calcVersion": CALC_ENGINE_VERSION,
            "dataVersion": VERSION,
        }
        if avg_tariff is not None:
            record["avgTariff"] = avg_tariff
        await self.storage.async_add_charge(record)
        await self.async_recompute_cost_ledger()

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
                # Keep gross wallbox meter kWh if already recorded at home; otherwise take vehicle charge log kWh
                if existing.get("energySource") != "wallbox":
                    existing["kwh"] = entry["kwh"]
                existing["type"] = entry["type"]
                if (
                    entry.get("location")
                    and entry["location"] not in ("DC Schnellladung", "AC Ladevorgang")
                    and not existing.get("isHome")
                ):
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
                if not existing.get("costManual"):
                    if existing.get("tariffSource") == "dynamic_home" and existing.get("avgTariff") is not None:
                        existing["cost"] = round(float(existing["kwh"]) * float(existing["avgTariff"]), 2)
                    elif not existing.get("cost"):
                        existing["cost"] = entry["cost"]
                await self.storage.async_save()
                self.notify_listeners()
                return

        # Standalone charge log entry without live session: apply dynamic home tariff if at home
        if entry.get("type") == "AC" and self.has_home_tariff_config and self.is_at_home():
            home_p = self.get_home_tariff_price()
            if home_p is not None:
                entry["cost"] = round(float(entry["kwh"]) * home_p, 2)
                entry["avgTariff"] = home_p
                entry["tariffSource"] = "dynamic_home"
                entry["isHome"] = True
                if entry.get("location") in ("", "AC Ladevorgang"):
                    entry["location"] = self._home_location_label()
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

        # 0. Minute-precision time-weighted cost integration & periodic checkpointing of active sessions
        if self._active_charge is not None and self.is_charging():
            self._accumulate_active_charge_cost(now.timestamp())
            self.notify_listeners()
        if (self._active_charge is not None or self._active_trip is not None) and (local_now.minute % 2 == 0):
            if self._sync_active_sessions_to_storage():
                await self.storage.async_save()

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

        # 3. Charge departure timer (with smart cheapest-window optimization & auto-pause at home)
        if self.capabilities.get("charge_control") and self.storage.settings.get("charge_timer_active"):
            if self._last_charge_timer_day != today_str and soc is not None:
                target_soc = float(self.storage.settings.get("ha_charge_limit", 80))
                if soc < target_soc:
                    t_str = str(self.storage.settings.get("charge_timer_time", "07:00:00"))
                    dep_dt = self._parse_today_time(local_now, t_str)
                    if dep_dt:
                        if dep_dt <= local_now:
                            dep_dt = dep_dt + timedelta(days=1)
                        ref_kw = self._get_ac_charge_ref_kw()
                        kwh_needed = max(0.0, (target_soc - soc) / 100.0 * self.battery_capacity_kwh)
                        dur_sec = (kwh_needed / ref_kw) * 3600.0
                        latest_start = dep_dt - timedelta(seconds=dur_sec)

                        should_start = latest_start <= local_now < dep_dt
                        best_start: datetime | None = None
                        if self.home_smart_charge_enabled and self.has_home_tariff_config and self.is_at_home():
                            best = self.find_cheapest_charge_start(local_now, dep_dt, dur_sec)
                            if best is not None:
                                best_start, _ = best
                                if best_start <= local_now < dep_dt:
                                    should_start = True

                        # Auto-pause if car is currently charging at home before the cheapest window begins
                        if (
                            not should_start
                            and best_start is not None
                            and best_start > (local_now + timedelta(minutes=2))
                            and self.is_charging()
                            and self.capabilities.get("charge_pause")
                            and abs(self._smart_charge_paused_for_ts - best_start.timestamp()) > 60.0
                        ):
                            self._smart_charge_paused_for_ts = best_start.timestamp()
                            await self._pause_charging()
                            self.notify_listeners()

                        if should_start:
                            self._last_charge_timer_day = today_str
                            self._smart_charge_paused_for_ts = 0.0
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
                "monthly_abo_cost": self.compute_active_monthly_abo_cost(),
                "abos": list(self.storage.settings.get("abos") or []),
                "dynamic_charge_polling": self.dynamic_charge_polling,
                "dc_poll_interval": self.dc_poll_interval,
                "ac_poll_interval": self.ac_poll_interval,
                "driving_polling": self.driving_polling,
                "driving_poll_interval": self.driving_poll_interval,
                "abrp_enabled": bool(self.storage.settings.get("abrp_enabled", False)),
                "evening_prompt_enabled": bool(self.storage.settings.get("evening_prompt_enabled", False)),
                "home_tariff_entity": self.home_tariff_entity,
                "home_tariff_surcharge": self.home_tariff_surcharge,
                "home_smart_charge_enabled": self.home_smart_charge_enabled,
            },
            "home_tariff_price": self.get_home_tariff_price(),
            "is_at_home": self.is_at_home(),
            "smart_charge_plan": self._build_smart_charge_plan(),
            "sub_soc": self.get_sub_soc(),
            "consumption_baseline": self.get_consumption_baseline_dict(),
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
        is_home = bool(sess.get("is_home"))
        live_price = self.get_home_tariff_price() if (is_home and self.has_home_tariff_config) else None
        live_cost: float | None = None
        if is_home and self.has_home_tariff_config:
            kwh_acc = float(sess.get("kwh_acc") or 0.0)
            cost_acc = float(sess.get("cost_acc") or 0.0)
            wb_start = _safe_float(sess.get("wb_energy_start"))
            wb_now = self.get_home_wallbox_energy_kwh()
            wb_kwh = (
                (wb_now - wb_start)
                if (wb_start is not None and wb_now is not None and wb_now >= wb_start)
                else None
            )
            eff_kwh = wb_kwh if (wb_kwh is not None and wb_kwh > 0.05) else (added_kwh if added_kwh > 0 else kwh_acc)
            if kwh_acc >= 0.05:
                live_cost = round(eff_kwh * (cost_acc / kwh_acc), 2)
            elif live_price is not None and eff_kwh > 0:
                live_cost = round(eff_kwh * live_price, 2)
            else:
                live_cost = round(cost_acc, 2)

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
            "isHome": is_home,
            "livePricePerKwh": live_price,
            "liveCost": live_cost,
            "tariffSource": "dynamic_home" if (is_home and live_price is not None) else "fallback",
        }

    def to_full_payload(self) -> dict[str, Any]:
        payload = self.to_summary_payload()
        payload["charges"] = self.storage.charges
        payload["trips"] = self.storage.trips
        payload["active_charge"] = self._build_active_charge_payload()
        payload["v2x_sessions"] = self.storage.v2x_sessions
        payload["v2x_active"] = self.is_v2x_discharging()
        payload["v2x_power_kw"] = self.get_v2x_power_kw()
        payload["battery_cycles"] = self.compute_battery_cycles()
        payload["cycle_baseline"] = float(self.storage.settings.get("cycle_baseline") or 0.0)
        payload["sub_soc"] = self.get_sub_soc()
        payload["consumption_baseline"] = self.get_consumption_baseline_dict()
        payload["geo_refresh_running"] = bool(self._geo_running)
        payload["battery_price_eur_kwh"] = round(float(self._current_battery_price_eur_kwh or self.avg_price_per_kwh), 4)
        return payload
