"""Runtime manager for EV Cockpit: trips, charges, AC/DC polling, ABRP sync, Camping Mode & Weather Preconditioning."""
from __future__ import annotations

import asyncio
import calendar
from collections.abc import Callable
from datetime import datetime, timedelta
import json
import logging
import math
import re
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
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
    CONF_AC_POWER_DROP_ALERT,
    CONF_AC_POWER_DROP_PCT,
    CONF_CHARGE_COMPLETE_NOTIFY,
    CONF_CHARGE_NOTIFY_TARGET_SOC,
    CONF_DC_CORRIDOR_ALERT,
    CONF_DC_CORRIDOR_PCT,
    CONF_LIVE_CHARGE_NOTIFY,
    CONF_LIVE_CLIMATE_NOTIFY,
    CONF_NOTIFICATION_URL,
    CONF_NOTIFY_SERVICE,
    CONF_SENSORS,
    CONF_VEHICLE_DEVICE_ID,
    CONF_REF_MOTORWAY_KWH_100,
    CONF_REF_RURAL_KWH_100,
    CONF_REF_URBAN_KWH_100,
    CONF_SCORE_CALIBRATION,
    CONF_VEHICLE_HAS_HEAT_PUMP,
    CONF_VEHICLE_NAME,
    CONF_VEHICLE_PROFILE,
    CONF_WINTER_TIRE_AUTO_CAL,
    CONF_WINTER_TIRE_PENALTY_PCT,
    CONF_HOME_SMART_CHARGE,
    CONF_HOME_TARIFF_ENTITY,
    CONF_HOME_TARIFF_SURCHARGE,
    CONF_HOME_WALLBOX_ENERGY_ENTITY,
    CONF_HOME_WALLBOX_POWER_ENTITY,
    CONF_HOME_ZONE_ENTITY,
    CONF_EVCC_DEVICE_ID,
    CONF_EVCC_VEHICLE_MATCH,
    CONF_EVCC_MODE_ENTITY,
    CONF_EVCC_SOLAR_PCT_ENTITY,
    CONF_EVCC_SESSION_ENERGY_ENTITY,
    CONF_EVCC_SESSION_PRICE_ENTITY,
    CONF_EVCC_LIMIT_SOC_ENTITY,
    CONF_EVCC_VEHICLE_NAME_ENTITY,
    CONF_ICE_COMPARISON_ENABLED,
    CONF_SHOW_CO2_SAVINGS,
    CONF_SHOW_ENERGY_EQUIVALENT,
    CONF_ICE_FUEL_TYPE,
    CONF_ICE_CONSUMPTION,
    CONF_ICE_FUEL_PRICE_ENTITY,
    CONF_ICE_FUEL_PRICE_FALLBACK,
    CONF_ICE_COUNTRY_CODE,
    CONF_ICE_CO2_INTENSITY_ENTITY,
    CONF_HOME_GREEN_ELECTRICITY,
    CONF_PHONE_TRACKERS,
    CONF_PHONE_BT_SENSORS,
    CONF_VEHICLE_BT_MATCH,
    CONF_SUB_ODOMETER_ENABLED,
    CONF_OSRM_MAP_MATCHING,
    CONF_VEHICLE_WEIGHT_KG,
    CONF_DC_BASE_AVG_KW,
    CONF_HERE_API_KEY,
    CONF_HERE_MONTHLY_LIMIT,
    CONF_CARTO_API_KEY,
    CONF_WEATHER_ENTITY,
    CONF_FRIENDS_ENABLED,
    CONF_FRIEND_NICKNAME,
    CONF_FRIEND_VEHICLE_LABEL,
    CONF_FRIEND_SHARE_SECRET,
    CONF_FRIEND_WEBHOOK_URLS,
    CONF_FRIEND_MQTT_ENABLED,
    CONF_FRIEND_MQTT_TOPIC,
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
    DEFAULT_EVCC_DEVICE_ID,
    DEFAULT_EVCC_VEHICLE_MATCH,
    CO2_KG_PER_LITER_DIESEL,
    CO2_KG_PER_LITER_PETROL,
    COUNTRY_GRID_CO2_G_KWH,
    DEFAULT_GRID_CO2_G_KWH,
    DEFAULT_ICE_COMPARISON_ENABLED,
    DEFAULT_SHOW_CO2_SAVINGS,
    DEFAULT_SHOW_ENERGY_EQUIVALENT,
    DEFAULT_ICE_FUEL_TYPE,
    DEFAULT_ICE_CONSUMPTION,
    DEFAULT_ICE_FUEL_PRICE_ENTITY,
    DEFAULT_ICE_FUEL_PRICE_FALLBACK,
    DEFAULT_ICE_COUNTRY_CODE,
    DEFAULT_ICE_CO2_INTENSITY_ENTITY,
    DEFAULT_HOME_GREEN_ELECTRICITY,
    DEFAULT_VEHICLE_BT_MATCH,
    DEFAULT_SUB_ODOMETER_ENABLED,
    DEFAULT_OSRM_MAP_MATCHING,
    DEFAULT_VEHICLE_WEIGHT_KG,
    DEFAULT_DC_BASE_AVG_KW,
    DEFAULT_HERE_API_KEY,
    DEFAULT_HERE_MONTHLY_LIMIT,
    DEFAULT_CARTO_API_KEY,
    DEFAULT_FRIENDS_ENABLED,
    DEFAULT_FRIEND_MQTT_ENABLED,
    DEFAULT_FRIEND_MQTT_TOPIC,
    HERE_ISOLINE_URL,
    DEFAULT_REF_MOTORWAY_KWH_100,
    DEFAULT_REF_RURAL_KWH_100,
    DEFAULT_REF_URBAN_KWH_100,
    DEFAULT_SCORE_CALIBRATION,
    DEFAULT_VEHICLE_HAS_HEAT_PUMP,
    DEFAULT_VEHICLE_PROFILE,
    DEFAULT_WINTER_TIRE_AUTO_CAL,
    DEFAULT_WINTER_TIRE_PENALTY_PCT,
    OPEN_METEO_ELEVATION_URL,
    OPEN_METEO_ARCHIVE_URL,
    OPEN_METEO_WEATHER_URL,
    DEFAULT_AC_POWER_DROP_ALERT,
    DEFAULT_AC_POWER_DROP_PCT,
    DEFAULT_CHARGE_COMPLETE_NOTIFY,
    DEFAULT_CHARGE_NOTIFY_TARGET_SOC,
    DEFAULT_DC_CORRIDOR_ALERT,
    DEFAULT_DC_CORRIDOR_PCT,
    DEFAULT_LIVE_CHARGE_NOTIFY,
    DEFAULT_LIVE_CLIMATE_NOTIFY,
    DEFAULT_NOTIFICATION_URL,
    DOMAIN,
    FUEL_PRICES_EU_BOARD_URL,
    FUEL_PRICES_EU_HISTORY_URL,
    ISO3_TO_ISO2,
    KM_PER_MILE,
    LITERS_PER_US_GALLON,
    get_currency_symbol,
    CLIMATE_ACTIVE_STATES,
    CLIMATE_OFF_STATES,
    IGNITION_OFF_STATES,
    IGNITION_ON_STATES,
    PLUGGED_STATES,
    PRECIP_CONDITIONS,
    SENSOR_CHARGE_LIMIT,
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
    SENSOR_OUTDOOR_TEMP,
    SENSOR_SOC,
    CALC_ENGINE_VERSION,
    DATA_SCHEMA_VERSION,
    VERSION,
)
from .discovery import compute_capabilities, discover_evcc_loadpoint_entities
from .ev_catalog import DEFAULT_DC_SHAPE, get_profile, suggest_profile_id
from .storage import EvCockpitStorage
from .trip_history import odometer_lead_seconds, recover_route, separate_odometer_ranges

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

        # Optional Live Charging Notification & AC/DC Power Deviation Alerts
        self.live_charge_notify: bool = bool(merged.get(CONF_LIVE_CHARGE_NOTIFY, DEFAULT_LIVE_CHARGE_NOTIFY))
        self.live_climate_notify: bool = bool(merged.get(CONF_LIVE_CLIMATE_NOTIFY, DEFAULT_LIVE_CLIMATE_NOTIFY))
        self.charge_complete_notify: bool = bool(merged.get(CONF_CHARGE_COMPLETE_NOTIFY, DEFAULT_CHARGE_COMPLETE_NOTIFY))
        self.charge_notify_target_soc: int = max(
            50,
            min(100, int(merged.get(CONF_CHARGE_NOTIFY_TARGET_SOC, DEFAULT_CHARGE_NOTIFY_TARGET_SOC) or DEFAULT_CHARGE_NOTIFY_TARGET_SOC)),
        )
        self.ac_power_drop_alert: bool = bool(merged.get(CONF_AC_POWER_DROP_ALERT, DEFAULT_AC_POWER_DROP_ALERT))
        self.ac_power_drop_pct: int = max(
            10,
            min(60, int(merged.get(CONF_AC_POWER_DROP_PCT, DEFAULT_AC_POWER_DROP_PCT) or DEFAULT_AC_POWER_DROP_PCT)),
        )
        self.dc_corridor_alert: bool = bool(merged.get(CONF_DC_CORRIDOR_ALERT, DEFAULT_DC_CORRIDOR_ALERT))
        self.dc_corridor_pct: int = max(
            10,
            min(50, int(merged.get(CONF_DC_CORRIDOR_PCT, DEFAULT_DC_CORRIDOR_PCT) or DEFAULT_DC_CORRIDOR_PCT)),
        )

        raw_sensors = merged.get(CONF_SENSORS) or {}
        # Optional Universal Dynamic Home Tariff & Wallbox Meter config
        self.home_tariff_entity: str = str(merged.get(CONF_HOME_TARIFF_ENTITY) or DEFAULT_HOME_TARIFF_ENTITY).strip()
        self.home_tariff_surcharge: float = float(merged.get(CONF_HOME_TARIFF_SURCHARGE, DEFAULT_HOME_TARIFF_SURCHARGE) or 0.0)
        self.home_wallbox_power_entity: str = str(merged.get(CONF_HOME_WALLBOX_POWER_ENTITY) or DEFAULT_HOME_WALLBOX_POWER_ENTITY).strip()
        self.home_wallbox_energy_entity: str = str(merged.get(CONF_HOME_WALLBOX_ENERGY_ENTITY) or DEFAULT_HOME_WALLBOX_ENERGY_ENTITY).strip()
        self.home_zone_entity: str = str(merged.get(CONF_HOME_ZONE_ENTITY) or DEFAULT_HOME_ZONE_ENTITY).strip() or DEFAULT_HOME_ZONE_ENTITY
        self.home_smart_charge_enabled: bool = bool(merged.get(CONF_HOME_SMART_CHARGE, DEFAULT_HOME_SMART_CHARGE))

        # Optional EVCC (ha-evcc) Loadpoint config & auto-discovery
        self.evcc_device_id: str = str(merged.get(CONF_EVCC_DEVICE_ID) or DEFAULT_EVCC_DEVICE_ID).strip()
        self.evcc_vehicle_match: str = str(merged.get(CONF_EVCC_VEHICLE_MATCH) or DEFAULT_EVCC_VEHICLE_MATCH).strip()
        self.evcc_entities: dict[str, str] = (
            discover_evcc_loadpoint_entities(hass, self.evcc_device_id) if self.evcc_device_id else {}
        )
        for _ek in (
            CONF_EVCC_MODE_ENTITY,
            CONF_EVCC_SOLAR_PCT_ENTITY,
            CONF_EVCC_SESSION_ENERGY_ENTITY,
            CONF_EVCC_SESSION_PRICE_ENTITY,
            CONF_EVCC_LIMIT_SOC_ENTITY,
            CONF_EVCC_VEHICLE_NAME_ENTITY,
        ):
            _v = str(merged.get(_ek) or "").strip()
            if _v:
                self.evcc_entities[_ek] = _v

        # Optional ICE (Petrol / Diesel) & CO2 Comparison config
        self.ice_comparison_enabled: bool = bool(merged.get(CONF_ICE_COMPARISON_ENABLED, DEFAULT_ICE_COMPARISON_ENABLED))
        self.show_co2_savings: bool = bool(merged.get(CONF_SHOW_CO2_SAVINGS, DEFAULT_SHOW_CO2_SAVINGS))
        self.show_energy_equivalent: bool = bool(merged.get(CONF_SHOW_ENERGY_EQUIVALENT, DEFAULT_SHOW_ENERGY_EQUIVALENT))
        raw_ft = str(merged.get(CONF_ICE_FUEL_TYPE) or DEFAULT_ICE_FUEL_TYPE).strip().lower()
        self.ice_fuel_type: str = "diesel" if raw_ft == "diesel" else "petrol"
        self.ice_consumption_l_100km: float = max(3.0, min(25.0, float(merged.get(CONF_ICE_CONSUMPTION, DEFAULT_ICE_CONSUMPTION) or DEFAULT_ICE_CONSUMPTION)))
        self.ice_fuel_price_entity: str = str(merged.get(CONF_ICE_FUEL_PRICE_ENTITY) or DEFAULT_ICE_FUEL_PRICE_ENTITY).strip()
        self.ice_fuel_price_fallback: float = max(0.3, float(merged.get(CONF_ICE_FUEL_PRICE_FALLBACK, DEFAULT_ICE_FUEL_PRICE_FALLBACK) or DEFAULT_ICE_FUEL_PRICE_FALLBACK))
        self.ice_country_code: str = str(merged.get(CONF_ICE_COUNTRY_CODE) or DEFAULT_ICE_COUNTRY_CODE).strip().upper()[:2]
        self.ice_co2_intensity_entity: str = str(merged.get(CONF_ICE_CO2_INTENSITY_ENTITY) or DEFAULT_ICE_CO2_INTENSITY_ENTITY).strip()
        self.home_green_electricity: bool = bool(merged.get(CONF_HOME_GREEN_ELECTRICITY, DEFAULT_HOME_GREEN_ELECTRICITY))

        # Optional Hybrid Smartphone GPS Tracking & Sub-Odometer Calibration
        raw_pt = merged.get(CONF_PHONE_TRACKERS) or []
        self.phone_trackers: list[str] = [str(x).strip() for x in raw_pt if str(x or "").strip()] if isinstance(raw_pt, list) else []
        raw_bt = merged.get(CONF_PHONE_BT_SENSORS) or []
        self.phone_bt_sensors: list[str] = [str(x).strip() for x in raw_bt if str(x or "").strip()] if isinstance(raw_bt, list) else []
        self.vehicle_bt_match: str = str(merged.get(CONF_VEHICLE_BT_MATCH) or DEFAULT_VEHICLE_BT_MATCH).strip()
        self.sub_odometer_enabled: bool = bool(merged.get(CONF_SUB_ODOMETER_ENABLED, DEFAULT_SUB_ODOMETER_ENABLED))
        self.osrm_map_matching: bool = bool(merged.get(CONF_OSRM_MAP_MATCHING, DEFAULT_OSRM_MAP_MATCHING))
        self.vehicle_weight_kg: float = max(900.0, min(4000.0, float(merged.get(CONF_VEHICLE_WEIGHT_KG, DEFAULT_VEHICLE_WEIGHT_KG) or DEFAULT_VEHICLE_WEIGHT_KG)))
        self.dc_base_avg_kw: float = max(20.0, min(400.0, float(merged.get(CONF_DC_BASE_AVG_KW, DEFAULT_DC_BASE_AVG_KW) or DEFAULT_DC_BASE_AVG_KW)))
        self.here_api_key: str = str(merged.get(CONF_HERE_API_KEY) or DEFAULT_HERE_API_KEY).strip()
        self.here_monthly_limit: int = max(100, min(2500, int(merged.get(CONF_HERE_MONTHLY_LIMIT, DEFAULT_HERE_MONTHLY_LIMIT) or DEFAULT_HERE_MONTHLY_LIMIT)))
        self.carto_api_key: str = str(merged.get(CONF_CARTO_API_KEY) or DEFAULT_CARTO_API_KEY).strip()

        # Optional Vehicle Profile, 1-100 Efficiency Score & Winter Tire Calibration config
        raw_pid = str(merged.get(CONF_VEHICLE_PROFILE) or "").strip().lower()
        if not raw_pid:
            raw_pid = suggest_profile_id(self.vehicle_name)
        self.vehicle_profile_id: str = raw_pid or DEFAULT_VEHICLE_PROFILE
        self._vehicle_profile: dict[str, Any] | None = get_profile(self.vehicle_profile_id)
        prof_ref = self._vehicle_profile
        self.vehicle_has_heat_pump: bool = bool(
            merged.get(
                CONF_VEHICLE_HAS_HEAT_PUMP,
                prof_ref["has_heat_pump"] if prof_ref else DEFAULT_VEHICLE_HAS_HEAT_PUMP,
            )
        )
        self.ref_urban_kwh_100: float = max(
            9.0,
            min(
                30.0,
                float(
                    merged.get(
                        CONF_REF_URBAN_KWH_100,
                        prof_ref["ref_urban"] if prof_ref else DEFAULT_REF_URBAN_KWH_100,
                    )
                    or DEFAULT_REF_URBAN_KWH_100
                ),
            ),
        )
        self.ref_rural_kwh_100: float = max(
            10.0,
            min(
                32.0,
                float(
                    merged.get(
                        CONF_REF_RURAL_KWH_100,
                        prof_ref["ref_rural"] if prof_ref else DEFAULT_REF_RURAL_KWH_100,
                    )
                    or DEFAULT_REF_RURAL_KWH_100
                ),
            ),
        )
        self.ref_motorway_kwh_100: float = max(
            14.0,
            min(
                40.0,
                float(
                    merged.get(
                        CONF_REF_MOTORWAY_KWH_100,
                        prof_ref["ref_motorway_130"] if prof_ref else DEFAULT_REF_MOTORWAY_KWH_100,
                    )
                    or DEFAULT_REF_MOTORWAY_KWH_100
                ),
            ),
        )
        # Seamless v0.10.0 upgrade: if saved config still holds the exact legacy v0.9.0 norm-near
        # catalog defaults for the chosen profile, transparently upgrade to the new real-world 20 °C values
        # without overwriting user-customized reference numbers.
        if (
            prof_ref
            and abs(self.ref_urban_kwh_100 - float(prof_ref.get("legacy_ref_urban", -1.0))) < 0.05
            and abs(self.ref_rural_kwh_100 - float(prof_ref.get("legacy_ref_rural", -1.0))) < 0.05
            and abs(self.ref_motorway_kwh_100 - float(prof_ref.get("legacy_ref_motorway_130", -1.0))) < 0.05
        ):
            self.ref_urban_kwh_100 = float(prof_ref["ref_urban"])
            self.ref_rural_kwh_100 = float(prof_ref["ref_rural"])
            self.ref_motorway_kwh_100 = float(prof_ref["ref_motorway_130"])
        self.winter_tire_penalty_pct: float = max(
            0.0,
            min(
                15.0,
                float(merged.get(CONF_WINTER_TIRE_PENALTY_PCT, DEFAULT_WINTER_TIRE_PENALTY_PCT) or 0.0),
            ),
        )
        self.winter_tire_auto_calibrate: bool = bool(
            merged.get(CONF_WINTER_TIRE_AUTO_CAL, DEFAULT_WINTER_TIRE_AUTO_CAL)
        )
        self.score_calibration_factor: float = max(
            0.85,
            min(
                1.15,
                float(merged.get(CONF_SCORE_CALIBRATION, DEFAULT_SCORE_CALIBRATION) or DEFAULT_SCORE_CALIBRATION),
            ),
        )

        # Optional zero-server P2P Friends Comparison (Webhook / MQTT)
        self.friends_enabled: bool = bool(merged.get(CONF_FRIENDS_ENABLED, DEFAULT_FRIENDS_ENABLED))
        self.friend_nickname: str = str(merged.get(CONF_FRIEND_NICKNAME) or "").strip()[:32]
        self.friend_vehicle_label: str = str(merged.get(CONF_FRIEND_VEHICLE_LABEL) or "").strip()[:48]
        self.friend_share_secret: str = str(merged.get(CONF_FRIEND_SHARE_SECRET) or "").strip()[:120]
        raw_urls = str(merged.get(CONF_FRIEND_WEBHOOK_URLS) or "")
        self.friend_webhook_urls: list[str] = [
            u.strip()
            for u in re.split(r"[\r\n,;]+", raw_urls)
            if u.strip().lower().startswith(("http://", "https://"))
        ][:20]
        self.friend_mqtt_enabled: bool = bool(
            merged.get(CONF_FRIEND_MQTT_ENABLED, DEFAULT_FRIEND_MQTT_ENABLED)
        )
        raw_mqtt_topic = str(merged.get(CONF_FRIEND_MQTT_TOPIC) or DEFAULT_FRIEND_MQTT_TOPIC).strip().strip("/")
        self.friend_mqtt_topic: str = raw_mqtt_topic or DEFAULT_FRIEND_MQTT_TOPIC
        self._friend_webhook_registered_id: str | None = None
        self._friend_mqtt_unsub: Any = None
        self._friend_last_push_ts: float = 0.0

        self.sensors: dict[str, str] = {k: v for k, v in raw_sensors.items() if isinstance(v, str) and v}
        self.capabilities: dict[str, bool] = compute_capabilities(self.sensors, hass=hass)
        self.capabilities["home_tariff"] = bool(self.home_tariff_entity)
        self.capabilities["evcc"] = bool(self.evcc_entities)
        self.capabilities["ice_comparison"] = bool(self.ice_comparison_enabled and self.capabilities.get("charge"))
        self.capabilities["co2_savings"] = bool(self.ice_comparison_enabled and self.show_co2_savings and self.capabilities.get("charge"))

        # Unique mobile notification action IDs per vehicle
        short_id = entry.entry_id[:8].upper()
        self._action_preheat_yes = f"EV_COCKPIT_PREHEAT_YES_{short_id}"
        self._action_preheat_no = f"EV_COCKPIT_PREHEAT_NO_{short_id}"
        self._action_stop_climate = f"EV_COCKPIT_STOP_CLIMATE_{short_id}"
        self._action_stop_camp = f"EV_COCKPIT_STOP_CAMP_{short_id}"

        self.helper_entities: dict[str, str] = {}
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[Callable[[], None]] = []

        # Live tracking state
        self._active_trip: dict[str, Any] | None = None
        self._trip_close_task: asyncio.Task | None = None
        self._drive_poll_task: asyncio.Task | None = None
        self._active_charge: dict[str, Any] | None = None
        self._charge_poll_task: asyncio.Task | None = None
        self._active_climate: dict[str, Any] | None = None
        self._climate_close_task: asyncio.Task | None = None
        self._active_standby: dict[str, Any] | None = None
        self._camping_task: asyncio.Task | None = None
        self._migration_task: asyncio.Task | None = None
        self._geo_task: asyncio.Task | None = None
        self._geo_running: bool = False
        self._fuel_task: asyncio.Task | None = None
        self._weather_backfill_task: asyncio.Task | None = None
        self._weather_backfill_running: bool = False
        self._current_battery_price_eur_kwh: float = 0.0
        self._last_climate_timer_day: str = ""
        self._last_evening_prompt_day: str = ""
        self._last_charge_timer_day: str = ""
        self._last_odo_val: float | None = None
        self._recent_soc_samples: list[tuple[float, float, float]] = []
        self._last_charge_log_key: str = ""
        self._ha_limit_triggered_in_session: bool = False
        self._last_abrp_sent_ts: float = 0.0
        self._smart_charge_paused_for_ts: float = 0.0
        self._live_charge_notify_active: bool = False
        self._last_live_notify_ts: float = 0.0
        self._last_live_notify_sig: tuple[Any, ...] | None = None
        self._live_climate_notify_active: bool = False
        self._last_live_climate_notify_ts: float = 0.0
        self._last_live_climate_notify_sig: tuple[Any, ...] | None = None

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
    def has_evcc_config(self) -> bool:
        return bool(self.evcc_entities)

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

    async def async_rescan_sensors(self) -> dict[str, Any]:
        """Re-run auto-discovery on the vehicle (and EVCC) device and persist newly found sensors."""
        from .discovery import discover_vehicle_entities

        old_sensors = dict(self.sensors)
        detected = (
            discover_vehicle_entities(self.hass, self.vehicle_device_id)
            if self.vehicle_device_id
            else {}
        )
        merged_sensors = dict(old_sensors)
        added: list[str] = []
        updated: list[str] = []

        for key, new_eid in detected.items():
            if not new_eid:
                continue
            old_eid = old_sensors.get(key)
            if not old_eid:
                merged_sensors[key] = new_eid
                added.append(key)
            elif old_eid != new_eid:
                existing_st = self.hass.states.get(old_eid)
                if existing_st is None or str(existing_st.state or "").lower() in ("unavailable", "unknown"):
                    merged_sensors[key] = new_eid
                    updated.append(key)

        evcc_changed = False
        if self.evcc_device_id:
            new_evcc = discover_evcc_loadpoint_entities(self.hass, self.evcc_device_id)
            for ek, ev in new_evcc.items():
                if ev and self.evcc_entities.get(ek) != ev:
                    self.evcc_entities[ek] = ev
                    evcc_changed = True

        changed = bool(added or updated)
        self.sensors = {k: v for k, v in merged_sensors.items() if isinstance(v, str) and v}
        self.capabilities = compute_capabilities(self.sensors, hass=self.hass)
        self.capabilities["home_tariff"] = bool(self.home_tariff_entity)
        self.capabilities["evcc"] = bool(self.evcc_entities)
        self.capabilities["ice_comparison"] = bool(
            self.ice_comparison_enabled and self.capabilities.get("charge")
        )
        self.capabilities["co2_savings"] = bool(
            self.ice_comparison_enabled and self.show_co2_savings and self.capabilities.get("charge")
        )
        summary_snapshot = self.to_summary_payload()

        if changed:
            merged_opts = {
                **self.entry.data,
                **self.entry.options,
                CONF_SENSORS: dict(self.sensors),
            }
            self.hass.config_entries.async_update_entry(self.entry, options=merged_opts)
        elif evcc_changed:
            self.notify_listeners()

        return {
            "changed": changed or evcc_changed,
            "added": added,
            "updated": updated,
            "detected_count": len(detected),
            "total_active": len(self.sensors),
            "entry": summary_snapshot,
        }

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
        init_dirty = self._init_sub_soc()
        if self._init_sub_odo():
            init_dirty = True
        _, _, friend_id_dirty = self.storage.ensure_friend_identity()
        if friend_id_dirty:
            init_dirty = True
        if init_dirty:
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

        # Restore runtime override for baseline 10-80% DC speed if user adjusted it in the card UI
        saved_dc_base = _safe_float(self.storage.settings.get("dc_base_avg_kw"))
        if saved_dc_base is not None and 20.0 <= saved_dc_base <= 400.0:
            self.dc_base_avg_kw = round(saved_dc_base, 1)

        # Recompute active monthly subscription cost from persisted abos so sensors survive restarts
        self.monthly_abo_cost = self.compute_active_monthly_abo_cost()

        # Restore last processed charge log key & reconcile any unprocessed vehicle charge log
        self._last_charge_log_key = str(self.storage.settings.get("last_charge_log_key") or "")
        init_log = self.extract_charge_log_entry()
        if init_log:
            init_key = str(init_log.get("_log_key") or "")
            if init_key and init_key != self._last_charge_log_key:
                await self._reconcile_charge_log_entry(init_log)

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
                self.sensors.get(SENSOR_CLIMATE),
                self.sensors.get(SENSOR_DEFROST_FRONT),
                self.sensors.get(SENSOR_DEFROST_REAR),
                self.sensors.get(SENSOR_SEAT_LEFT),
                self.sensors.get(SENSOR_SEAT_RIGHT),
                self.home_tariff_entity,
                self.home_wallbox_power_entity,
                self.home_wallbox_energy_entity,
                *self.evcc_entities.values(),
                *self.phone_trackers,
                *self.phone_bt_sensors,
            )
            if eid
        ]
        watched = list(dict.fromkeys(watched))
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

        if self.is_climate_active() and self._active_climate is None:
            self._start_climate_session()

        if self._active_standby is None and not self.is_charging() and not self.is_ignition_on() and self._active_trip is None:
            self._start_standby_session(from_startup=True)
        elif self._active_standby is not None and not self.is_charging() and not self.is_ignition_on() and self._active_trip is None:
            inferred = self._infer_last_park_start()
            if inferred is not None and inferred[0] < float(self._active_standby.get("start_ts") or 0.0) - 600.0:
                inf_ts, inf_soc = inferred
                inf_dt = dt_util.as_local(dt_util.utc_from_timestamp(inf_ts))
                self._active_standby["start_ts"] = inf_ts
                self._active_standby["date"] = inf_dt.strftime("%Y-%m-%d")
                self._active_standby["time"] = inf_dt.strftime("%H:%M")
                if inf_soc is not None:
                    self._active_standby["start_soc"] = inf_soc
                self.storage.settings["active_standby"] = dict(self._active_standby)

        if self.capabilities.get("camping_mode") and self.storage.settings.get("camping_mode"):
            self._start_camping_loop()
        if self.live_climate_notify and self.notify_service and (
            self.storage.settings.get("camping_mode") or self.is_climate_active()
        ):
            self.hass.async_create_task(self._async_update_live_climate_notification(force=True))

        self._recompute_cost_ledger()
        if self.ice_comparison_enabled:
            self._fuel_task = self.hass.async_create_task(self._async_backfill_fuel_prices())
        if self._count_trips_missing_weather() > 0:
            self._weather_backfill_task = self.hass.async_create_task(self._async_startup_weather_backfill())
        if self._needs_migration():
            self._migration_task = self.hass.async_create_task(self._async_startup_migration())
        elif (
            int(self.storage.settings.get("trip_naming_version") or 0) < 2
            or self._has_unnamed_trips()
            or any(
                not c.get("locationManual") and self._is_placeholder_place(c.get("location"))
                for c in self.storage.charges
            )
        ):
            self.schedule_trip_name_refresh(force=False)

        if self.friends_enabled:
            await self._async_setup_friends_sync()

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

        saved_climate = self.storage.settings.get("active_climate")
        if isinstance(saved_climate, dict) and _safe_float(saved_climate.get("start_ts")) is not None:
            age_s = now_ts - float(saved_climate["start_ts"])
            if 0.0 <= age_s <= 12 * 3600:
                self._active_climate = dict(saved_climate)
                if not self.is_climate_active():
                    self.storage.settings["active_climate"] = None
                    dirty = True
                    await self._finish_climate_session()
                    _LOGGER.info("EV Cockpit (%s): finalized climate session that ended during restart", self.vehicle_name)
                else:
                    _LOGGER.info("EV Cockpit (%s): restored ongoing climate session after restart", self.vehicle_name)
            else:
                self.storage.settings["active_climate"] = None
                dirty = True

        saved_standby = self.storage.settings.get("active_standby")
        if isinstance(saved_standby, dict) and _safe_float(saved_standby.get("start_ts")) is not None:
            age_s = now_ts - float(saved_standby["start_ts"])
            if 0.0 <= age_s <= 30 * 86400:
                self._active_standby = dict(saved_standby)
                if self.is_charging() or self.is_ignition_on():
                    self.storage.settings["active_standby"] = None
                    dirty = True
                    await self._finish_standby_session()
            else:
                self.storage.settings["active_standby"] = None
                dirty = True

        if dirty:
            await self.storage.async_save()

    def _sync_active_sessions_to_storage(self) -> bool:
        """Mirror current in-memory active sessions into storage.settings."""
        cur_trip = dict(self._active_trip) if isinstance(self._active_trip, dict) else None
        cur_charge = dict(self._active_charge) if isinstance(self._active_charge, dict) else None
        cur_climate = dict(self._active_climate) if isinstance(self._active_climate, dict) else None
        cur_standby = dict(self._active_standby) if isinstance(self._active_standby, dict) else None
        changed = (
            self.storage.settings.get("active_trip") != cur_trip
            or self.storage.settings.get("active_charge") != cur_charge
            or self.storage.settings.get("active_climate") != cur_climate
            or self.storage.settings.get("active_standby") != cur_standby
        )
        if changed:
            self.storage.settings["active_trip"] = cur_trip
            self.storage.settings["active_charge"] = cur_charge
            self.storage.settings["active_climate"] = cur_climate
            self.storage.settings["active_standby"] = cur_standby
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
        await self._async_teardown_friends_sync()
        self._cancel_task(self._camping_task)
        self._cancel_task(self._migration_task)
        self._cancel_task(self._geo_task)
        self._geo_task = None
        self._cancel_task(self._fuel_task)
        self._fuel_task = None
        self._cancel_task(self._weather_backfill_task)
        self._weather_backfill_task = None
        self._weather_backfill_running = False
        self._geo_running = False
        self._camping_task = None
        self._cancel_task(self._trip_close_task)
        self._trip_close_task = None
        self._cancel_task(self._drive_poll_task)
        self._drive_poll_task = None
        self._cancel_task(self._charge_poll_task)
        self._charge_poll_task = None
        self._cancel_task(self._climate_close_task)
        self._climate_close_task = None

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
        if self.is_evcc_active_for_vehicle():
            evcc_kw = self.get_evcc_power_kw()
            if evcc_kw is not None and evcc_kw > 0.05:
                return evcc_kw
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
        if self.is_evcc_active_for_vehicle() and self.is_evcc_charging():
            return True
        return self.get_charge_power_kw() > 0.5

    def get_live_charging_soc(self) -> float | None:
        """Return freshest SoC during active charging (checks charging_entity stateOfCharge attribute first)."""
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st:
                for attr_name in ("stateOfCharge", "state_of_charge", "soc"):
                    val = _safe_float(st.attributes.get(attr_name))
                    if val is not None and 0.0 <= val <= 100.0:
                        return val
        return self.get_sensor_float(SENSOR_SOC)

    def get_charger_energy_output_kwh(self) -> float | None:
        """Return live energy delivered in current session if exposed by charging_entity."""
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if not chg_eid:
            return None
        st = self.hass.states.get(chg_eid)
        if not st:
            return None
        for attr_name in ("chargerEnergyOutput", "charger_energy_output", "energyAdded", "energy_added"):
            val = _safe_float(st.attributes.get(attr_name))
            if val is not None and val >= 0.0:
                return round(val / 1000.0 if val > 500.0 else val, 2)
        return None

    def get_charging_estimated_end_dt(self) -> datetime | None:
        """Return vehicle-reported estimated charging completion time if available and in the future."""
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if not chg_eid:
            return None
        st = self.hass.states.get(chg_eid)
        if not st:
            return None
        for attr_name in ("estimatedEndTime", "estimated_end_time", "chargeEndTime", "charge_end_time"):
            raw = st.attributes.get(attr_name)
            dt_end = _parse_iso_to_dt(raw)
            if dt_end is not None:
                now_local = dt_util.as_local(dt_util.now())
                diff_s = (dt_end - now_local).total_seconds()
                if -60.0 <= diff_s <= 72 * 3600.0:
                    return dt_end
        return None

    def is_plugged(self) -> bool:
        if self.is_charging():
            return True
        plug_eid = self.sensors.get(SENSOR_PLUG)
        if plug_eid:
            st = self.hass.states.get(plug_eid)
            if st and str(st.state).strip().lower() in PLUGGED_STATES:
                return True
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st:
                for attr_name in ("plugStatus", "plug_status"):
                    raw = st.attributes.get(attr_name)
                    if raw is not None and str(raw).strip().lower() in PLUGGED_STATES:
                        return True
        if self.is_evcc_active_for_vehicle():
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

    def is_climate_active(self) -> bool:
        clim_eid = self.sensors.get(SENSOR_CLIMATE)
        if not clim_eid:
            return False
        st = self.hass.states.get(clim_eid)
        return bool(st and str(st.state).strip().lower() in CLIMATE_ACTIVE_STATES)

    def _is_comfort_entity_active(self, sensor_key: str) -> bool:
        eid = self.sensors.get(sensor_key)
        if not eid:
            return False
        st = self.hass.states.get(eid)
        if not st:
            return False
        low = str(st.state or "").strip().lower()
        return low not in ("", "off", "none", "false", "0", "aus", "unknown", "unavailable", "inactive")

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
        elif action == self._action_stop_camp:
            self.hass.async_create_task(self.async_set_camping_mode(False))
        elif action == self._action_stop_climate:
            self.hass.async_create_task(self._async_stop_climate_from_notify())

    async def _async_stop_climate_from_notify(self) -> None:
        clim_eid = self.sensors.get(SENSOR_CLIMATE, "")
        if clim_eid:
            await self._control_entity(clim_eid, False)
        await self._async_clear_live_climate_notification()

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

        plug_in_dt = _parse_iso_to_dt(plug_obj.get("plugInTime")) or begin_dt
        end_dt = _parse_iso_to_dt(dur_obj.get("end") or plug_obj.get("plugOutTime") or attrs.get("timeStamp"))
        plug_out_dt = _parse_iso_to_dt(plug_obj.get("plugOutTime")) or end_dt

        total_sec = _safe_float(dur_obj.get("totalTime")) or _safe_float(plug_obj.get("totalPluggedInTime")) or 0.0
        if total_sec <= 0.0 and end_dt is not None and end_dt > begin_dt:
            total_sec = (end_dt - begin_dt).total_seconds()
        dur_min = max(1, round(total_sec / 60.0)) if total_sec > 0 else 0

        if end_dt is None:
            end_dt = begin_dt + timedelta(minutes=max(1, dur_min))
        if plug_out_dt is None or plug_out_dt < end_dt:
            plug_out_dt = end_dt

        end_ts_ms = int(end_dt.timestamp() * 1000)
        win_start_ms = min(start_ts_ms, int(plug_in_dt.timestamp() * 1000))
        win_end_ms = max(end_ts_ms, int(plug_out_dt.timestamp() * 1000))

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

        addr_tmp = loc_obj.get("address") if isinstance(loc_obj.get("address"), dict) else {}
        a1_tmp = str(addr_tmp.get("address1") or "").strip()
        city_tmp = str(addr_tmp.get("city") or "").strip()
        station_addr = f"{a1_tmp}, {city_tmp}" if (a1_tmp and city_tmp) else (city_tmp or a1_tmp)
        raw_loc_name = str(loc_obj.get("name") or "").strip()
        detected_cpo = self._extract_cpo_name(raw_loc_name) or self._extract_cpo_name(station_addr)
        loc_name = detected_cpo or station_addr or raw_loc_name
        if not loc_name:
            loc_name = "DC Schnellladung" if ctype == "DC" else "AC Ladevorgang"

        addr_obj = loc_obj.get("address") if isinstance(loc_obj.get("address"), dict) else {}
        raw_cc = str(addr_obj.get("country") or "").strip().upper()
        loc_cc = ISO3_TO_ISO2.get(raw_cc, raw_cc[:2] if len(raw_cc) == 2 else "")
        loc_lat = _safe_float(loc_obj.get("latitude"))
        loc_lon = _safe_float(loc_obj.get("longitude"))
        log_key = str(dur_obj.get("begin") or plug_obj.get("plugInTime") or attrs.get("timeStamp") or start_ts_ms)
        rec: dict[str, Any] = {
            "_log_key": log_key,
            "_win_start_ms": win_start_ms,
            "_win_end_ms": win_end_ms,
            "id": str(start_ts_ms),
            "date": begin_dt.strftime("%Y-%m-%d"),
            "time": begin_dt.strftime("%H:%M"),
            "ts": start_ts_ms,
            "endTs": end_ts_ms,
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
            "chargeLogMerged": True,
        }
        if detected_cpo:
            rec["cpo"] = detected_cpo
        if station_addr:
            rec["stationAddress"] = station_addr
        if loc_cc:
            rec["fuelCountry"] = loc_cc
        if loc_lat is not None and loc_lon is not None:
            rec["lat"] = round(loc_lat, 5)
            rec["lon"] = round(loc_lon, 5)
        return rec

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
        elif self._vehicle_profile and self._vehicle_profile.get("dc_curve"):
            p_curve = self._vehicle_profile["dc_curve"]
            p_pk = max(1.0, max(kw for _, kw in p_curve))
            learned_pts = [(float(s), min(1.0, max(0.08, float(kw) / p_pk))) for s, kw in p_curve]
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
    def get_consumption_cal_factor(self) -> float:
        """Return global consumption calibration factor derived from onboard computer baseline (1.0 = uncalibrated)."""
        s = self.storage.settings or {}
        b_km = float(s.get("cons_baseline_km") or 0.0)
        b_cons = float(s.get("cons_baseline_kwh_100") or 0.0)
        if not (b_km > 0.0 and 6.0 <= b_cons <= 55.0):
            return 1.0
        stored_f = _safe_float(s.get("cons_baseline_cal_factor"))
        if stored_f is not None and 0.85 <= stored_f <= 1.15 and abs(stored_f - 1.0) > 1e-4:
            return round(stored_f, 4)
        # Retroactively compute factor for users who saved a baseline before v0.11.1
        ref_km = float(s.get("cons_baseline_ref_km") or 0.0)
        ref_kwh = float(s.get("cons_baseline_ref_kwh") or 0.0)
        if ref_km >= 30.0 and ref_kwh > 0.5:
            meas = (ref_kwh / ref_km) * 100.0
            if 6.0 <= meas <= 55.0:
                return round(max(0.85, min(1.15, b_cons / meas)), 4)
        e_km, e_kwh = self.storage.total_trip_energy_totals()
        if e_km >= 30.0 and e_kwh > 0.5:
            meas = (e_kwh / e_km) * 100.0
            if 6.0 <= meas <= 55.0:
                return round(max(0.85, min(1.15, b_cons / meas)), 4)
        return 1.0

    def get_consumption_baseline_dict(self) -> dict[str, Any]:
        s = self.storage.settings or {}
        return {
            "km": float(s.get("cons_baseline_km") or 0.0),
            "kwh_100": float(s.get("cons_baseline_kwh_100") or 0.0),
            "ref_km": float(s.get("cons_baseline_ref_km") or 0.0),
            "ref_kwh": float(s.get("cons_baseline_ref_kwh") or 0.0),
            "cal_factor": self.get_consumption_cal_factor(),
            "updated_at": str(s.get("cons_baseline_updated_at") or ""),
        }

    def compute_avg_consumption_kwh_per_100km(self, fallback: float = 17.2) -> float:
        """Compute continuous average consumption (kWh/100km), applying global calibration + measured trips."""
        e_km, e_kwh = self.storage.total_trip_energy_totals()
        s = self.storage.settings or {}
        b_km = float(s.get("cons_baseline_km") or 0.0)
        b_cons = float(s.get("cons_baseline_kwh_100") or 0.0)
        cal_f = self.get_consumption_cal_factor()

        if b_km > 0.0 and 6.0 <= b_cons <= 55.0:
            ref_km = float(s.get("cons_baseline_ref_km") or 0.0)
            pre_km = max(0.0, b_km - ref_km)
            pre_kwh = (pre_km * b_cons) / 100.0
            meas_kwh_cal = e_kwh * cal_f
            tot_km = pre_km + e_km
            tot_kwh = pre_kwh + meas_kwh_cal
            if tot_km > 0.0 and tot_kwh > 0.0:
                val = (tot_kwh / tot_km) * 100.0
                if 6.0 <= val <= 55.0:
                    return round(val, 2)

        if e_km >= 5.0 and e_kwh > 0.0:
            val = ((e_kwh * cal_f) / e_km) * 100.0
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
            # Same integer SoC confirmed again while parked: NEVER increase est (only clamp ceiling/floor)
            if raw_soc >= 100.0:
                est = 100.0
            elif raw_soc <= 0.0:
                est = 0.0
            else:
                if est > raw_soc + 0.98:
                    est = raw_soc + 0.95
                elif est < raw_soc:
                    est = raw_soc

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

    @staticmethod
    def _interp_elevation_at_km(
        elev_profile: list[dict[str, Any]],
        km_pos: float,
        total_km: float,
    ) -> float | None:
        """Linearly interpolate elevation (meters) at km_pos along a stored elevationProfile."""
        if not elev_profile or len(elev_profile) < 2:
            return None
        ep_max = max(float(elev_profile[-1].get("km") or 0.0), 0.1)
        scale = float(total_km) / ep_max if total_km > 0.1 else 1.0
        target = max(0.0, min(float(total_km), float(km_pos)))
        prev_km = float(elev_profile[0].get("km") or 0.0) * scale
        prev_m = _safe_float(elev_profile[0].get("m"))
        if prev_m is None:
            return None
        if target <= prev_km:
            return prev_m
        for p in elev_profile[1:]:
            cur_km = float(p.get("km") or 0.0) * scale
            cur_m = _safe_float(p.get("m"))
            if cur_m is None:
                continue
            if target <= cur_km:
                seg = max(1e-6, cur_km - prev_km)
                f = max(0.0, min(1.0, (target - prev_km) / seg))
                return prev_m + f * (cur_m - prev_m)
            prev_km = cur_km
            prev_m = cur_m
        return prev_m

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
        elevation_profile: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Build a high-resolution, elevation-coupled, energy-conserving consumption profile (incl. regen)."""
        has_elev = isinstance(elevation_profile, list) and len(elevation_profile) >= 2
        if (len(nodes) < 2 if has_elev else len(nodes) < 3) or start_soc is None:
            return []

        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        mass_kg = max(900.0, min(4000.0, float(self.vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG)))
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
            cleaned.append({"ts": max(cleaned[-1]["ts"] + 5.0, nt), "km": nk, "soc": ns})

        target_end_km = base_km + span_km
        if cleaned[-1]["km"] < target_end_km - 0.15:
            cleaned.append({"ts": max(eff_end_ts, cleaned[-1]["ts"] + 20.0), "km": target_end_km, "soc": eff_end_soc})
        else:
            cleaned[-1]["km"] = target_end_km
            cleaned[-1]["soc"] = eff_end_soc
            if eff_end_ts > cleaned[-1]["ts"]:
                cleaned[-1]["ts"] = eff_end_ts

        # Finer segment resolution (~0.5 km min, up to ~26 segments) so hills & speed changes stay sharp
        min_seg_km = max(0.5, span_km / 26.0)
        merged: list[dict[str, float]] = [cleaned[0]]
        for idx in range(1, len(cleaned) - 1):
            cand = cleaned[idx]
            if (cand["km"] - merged[-1]["km"]) >= min_seg_km and (cand["ts"] - merged[-1]["ts"]) >= 25.0:
                if (target_end_km - cand["km"]) >= min_seg_km * 0.50:
                    merged.append(cand)
        merged.append(cleaned[-1])

        # Preserve real vehicle measurement nodes as section anchors before any elevation refinement
        real_anchors: list[dict[str, float]] = [dict(n) for n in merged]
        was_refined = False

        # When elevationProfile is available and vehicle polls were sparse, refine onto an elevation-aligned grid
        # (up to 24 segments) while keeping every real vehicle SoC measurement as a hard section anchor!
        if has_elev and span_km >= 1.5 and len(merged) < 14:
            target_segs = max(8, min(24, int(round(span_km / max(0.8, span_km / 22.0)))))
            # Build refined grid including exact real anchor positions so every sub-segment maps cleanly to one anchor interval
            grid_kms: set[float] = {base_km, target_end_km}
            for step_i in range(1, target_segs):
                grid_kms.add(base_km + (step_i / float(target_segs)) * span_km)
            for anc in real_anchors[1:-1]:
                grid_kms.add(anc["km"])
            sorted_kms = sorted(grid_kms)
            # Collapse grid points closer than 0.25 km (preserving real anchor boundaries)
            anchor_km_set = {round(a["km"], 3) for a in real_anchors}
            compact_kms: list[float] = [sorted_kms[0]]
            for qk in sorted_kms[1:-1]:
                is_anc = round(qk, 3) in anchor_km_set
                if is_anc or (qk - compact_kms[-1]) >= max(0.35, span_km / 28.0):
                    if (qk - compact_kms[-1]) < 0.20 and is_anc and len(compact_kms) > 1 and round(compact_kms[-1], 3) not in anchor_km_set:
                        compact_kms[-1] = qk
                    elif (qk - compact_kms[-1]) >= 0.12:
                        compact_kms.append(qk)
            if (target_end_km - compact_kms[-1]) < 0.15 and len(compact_kms) > 1:
                compact_kms[-1] = target_end_km
            else:
                compact_kms.append(target_end_km)

            refined: list[dict[str, float]] = []
            m_idx = 0
            for q_km in compact_kms:
                while m_idx < len(real_anchors) - 2 and real_anchors[m_idx + 1]["km"] < q_km - 1e-6:
                    m_idx += 1
                a_n = real_anchors[m_idx]
                b_n = real_anchors[min(len(real_anchors) - 1, m_idx + 1)]
                seg_l = max(1e-6, b_n["km"] - a_n["km"])
                t_f = max(0.0, min(1.0, (q_km - a_n["km"]) / seg_l))
                refined.append(
                    {
                        "ts": a_n["ts"] + t_f * (b_n["ts"] - a_n["ts"]),
                        "km": q_km,
                        "soc": a_n["soc"] + t_f * (b_n["soc"] - a_n["soc"]),
                        "synthetic": 1.0,
                        "anchor_idx": float(m_idx),
                    }
                )
            merged = refined
            was_refined = True

        if len(merged) < 3:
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

        # Precompute per-segment physical elevation energy delta (kWh/100km) when elevationProfile is available
        seg_elev_deltas: list[float] = []
        tot_elev_kwh = 0.0
        if has_elev and elevation_profile is not None:
            for k in range(1, len(merged)):
                km_a = merged[k - 1]["km"] - base_km
                km_b = merged[k]["km"] - base_km
                dkm = max(0.15, km_b - km_a)
                alt_a = self._interp_elevation_at_km(elevation_profile, km_a, span_km)
                alt_b = self._interp_elevation_at_km(elevation_profile, km_b, span_km)
                if alt_a is not None and alt_b is not None:
                    dh = alt_b - alt_a
                    if dh >= 0.0:
                        e_seg_kwh = (mass_kg * 9.81 * dh) / (3_600_000.0 * 0.88)
                    else:
                        e_seg_kwh = -(mass_kg * 9.81 * (-dh) * 0.70) / 3_600_000.0
                    tot_elev_kwh += e_seg_kwh
                    d_c = max(-32.0, min(42.0, (e_seg_kwh / dkm) * 100.0))
                    seg_elev_deltas.append(d_c)
                else:
                    seg_elev_deltas.append(0.0)
        trip_elev_avg_cons = ((tot_elev_kwh / max(0.25, span_km)) * 100.0) if has_elev else 0.0
        flat_trip_cons = max(7.0, eff_trip_cons - trip_elev_avg_cons)

        raw_segs: list[dict[str, Any]] = []
        for k in range(1, len(merged)):
            a = merged[k - 1]
            b = merged[k]
            dkm = b["km"] - a["km"]
            if dkm <= 0.05:
                continue
            dt_h = max(0.006, (b["ts"] - a["ts"]) / 3600.0)
            raw_spd = dkm / dt_h
            # Protect final/sparse segments against post-parking poll delay distorting speed
            min_spd = max(12.0, trip_avg_spd * (0.55 if k == len(merged) - 1 else 0.35))
            max_spd = min(180.0, max(95.0, trip_avg_spd * 1.75))
            spd = min(max_spd, max(min_spd, raw_spd))

            elev_d = seg_elev_deltas[k - 1] if (has_elev and k - 1 < len(seg_elev_deltas)) else 0.0
            phys_prior = max(-14.0, min(62.0, flat_trip_cons * self._speed_consumption_factor(spd) + elev_d))

            is_synth = bool(b.get("synthetic"))
            ds_obs = a["soc"] - b["soc"]  # Allow slight negative (regen) when SoC rises on steep descent
            obs_cons = ((ds_obs / 100.0) * cap / dkm) * 100.0
            if has_elev:
                lo_obs = max(-14.0, phys_prior - 14.0)
                hi_obs = min(62.0, max(45.0, phys_prior + 18.0))
            else:
                lo_obs = max(-6.0, eff_trip_cons * 0.35)
                hi_obs = min(56.0, max(45.0, eff_trip_cons * 1.75))
            obs_clamped = max(lo_obs, min(hi_obs, obs_cons))

            if is_synth:
                alpha = 0.0 if not has_native_dec else min(0.25, dkm / (dkm + 6.0))
            elif has_native_dec:
                alpha = min(0.85, dkm / (dkm + 1.8))
            elif has_elev:
                # Coarse integer SoC shouldn't wash out real hill/descent elevation physics on short segments
                alpha = min(0.42, dkm / (dkm + 12.0))
            else:
                alpha = min(0.60, dkm / (dkm + 10.0))

            blended_cons = (1.0 - alpha) * phys_prior + alpha * obs_clamped

            seg_mid_km = (a["km"] + b["km"]) * 0.5
            seg_anc_idx = -1
            if was_refined and len(real_anchors) >= 3:
                for ai in range(len(real_anchors) - 1):
                    if real_anchors[ai]["km"] - 1e-4 <= seg_mid_km <= real_anchors[ai + 1]["km"] + 1e-4:
                        seg_anc_idx = ai
                        break

            raw_segs.append(
                {
                    "ts": b["ts"],
                    "dkm": dkm,
                    "km_mark": b["km"] - base_km,
                    "spd": spd,
                    "cons": blended_cons,
                    "anchor_idx": seg_anc_idx,
                }
            )

        if len(raw_segs) < 2:
            return []

        # Section-anchored SoC calibration (v0.8.9):
        # Between every pair of real vehicle SoC measurements (e.g. ~10 min FordPass updates), preserve the
        # fine elevation & speed curve shape while anchoring each interval's mean consumption to the real SoC drop!
        if was_refined and len(real_anchors) >= 3:
            for ai in range(len(real_anchors) - 1):
                grp = [s for s in raw_segs if s.get("anchor_idx") == ai]
                if not grp:
                    continue
                anc_a = real_anchors[ai]
                anc_b = real_anchors[ai + 1]
                int_km = anc_b["km"] - anc_a["km"]
                if int_km < 1.5:
                    continue
                grp_d = sum(s["dkm"] for s in grp)
                if grp_d <= 0.1:
                    continue
                phys_int_mean = sum(s["cons"] * s["dkm"] for s in grp) / grp_d
                ds_int = anc_a["soc"] - anc_b["soc"]
                obs_int_cons = ((ds_int / 100.0) * cap / int_km) * 100.0
                lo_int = max(-14.0, phys_int_mean - 14.0)
                hi_int = min(62.0, max(45.0, phys_int_mean + 18.0))
                obs_int_clamped = max(lo_int, min(hi_int, obs_int_cons))
                if has_native_dec:
                    alpha_int = min(0.85, int_km / (int_km + 2.0))
                else:
                    max_a = 0.78 if abs(ds_int) >= 2.0 else 0.62
                    alpha_int = min(max_a, int_km / (int_km + 6.0))
                delta_int = alpha_int * (obs_int_clamped - phys_int_mean)
                for s in grp:
                    s["cons"] = max(-14.0, min(62.0, s["cons"] + delta_int))

        # Energy-conservation normalization via additive offset (preserves uphill/downhill & regen amplitude!)
        tot_d = sum(s["dkm"] for s in raw_segs)
        w_mean = sum(s["cons"] * s["dkm"] for s in raw_segs) / max(0.1, tot_d)
        shift = eff_trip_cons - w_mean
        c_lo = -14.0 if has_elev else max(-6.0, eff_trip_cons * 0.30)
        c_hi = min(65.0, max(48.0, eff_trip_cons * 2.2))
        for s in raw_segs:
            s["cons"] = max(c_lo, min(c_hi, s["cons"] + shift))

        # Light 3-point smoothing (0.15 / 0.70 / 0.15) to reduce jitter without flattening climbs/descents
        if len(raw_segs) >= 3:
            sm_vals = []
            for idx, s in enumerate(raw_segs):
                p_c = raw_segs[max(0, idx - 1)]["cons"]
                n_c = raw_segs[min(len(raw_segs) - 1, idx + 1)]["cons"]
                sm_vals.append(0.15 * p_c + 0.70 * s["cons"] + 0.15 * n_c)
            for s, v in zip(raw_segs, sm_vals):
                s["cons"] = v
            w_mean2 = sum(s["cons"] * s["dkm"] for s in raw_segs) / max(0.1, tot_d)
            shift2 = eff_trip_cons - w_mean2
            for s in raw_segs:
                s["cons"] = max(c_lo, min(c_hi, s["cons"] + shift2))

        # Reconstruct socSub from exact conserved segment energies (0 km = start_soc, end = eff_end_soc)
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

    def _recompute_trip_profile_with_elevation(self, trip: dict[str, Any]) -> bool:
        """Upgrade a stored trip's consumption profile using its elevationProfile (via rawNodes or existing profile)."""
        elev_prof = trip.get("elevationProfile")
        if not isinstance(elev_prof, list) or len(elev_prof) < 2:
            return False
        km = float(trip.get("km") or 0.0)
        if km < 0.5:
            return False
        learned_cons = self._get_learned_consumption_kwh_per_100km()

        if isinstance(trip.get("rawNodes"), list) and len(trip["rawNodes"]) >= 2:
            if self._recalculate_trip_from_raw_nodes(trip, learned_cons):
                return True

        start_ts = float(trip.get("ts") or 0) / 1000.0
        if start_ts <= 0.0:
            return False
        dur_min = max(1.0, float(trip.get("driveDuration") or trip.get("duration") or max(2.0, km * 1.2)))
        end_ts = start_ts + dur_min * 60.0
        s0 = _safe_float(trip.get("socStart"))
        s1 = _safe_float(trip.get("socEnd"))
        if s0 is None:
            s0 = 50.0
        if s1 is None:
            cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
            kwh = float(trip.get("kwh") or ((km * float(trip.get("consumption") or learned_cons)) / 100.0))
            s1 = max(0.0, s0 - (kwh / cap) * 100.0)

        start_km = _safe_float(trip.get("startKm")) or 0.0
        old_prof = trip.get("profile") if isinstance(trip.get("profile"), list) else []
        nodes: list[dict[str, float]] = [{"ts": start_ts, "km": start_km, "soc": s0}]
        if len(old_prof) >= 2:
            for sp in old_prof[1:]:
                if not isinstance(sp, dict):
                    continue
                mk = _safe_float(sp.get("kmMark"))
                if mk is None or mk <= 0.05:
                    continue
                sp_ts = (_safe_float(sp.get("ts")) or 0.0) / 1000.0
                if sp_ts <= nodes[-1]["ts"]:
                    sp_ts = start_ts + (min(km, mk) / max(0.1, km)) * (end_ts - start_ts)
                sp_soc = _safe_float(sp.get("socSub"))
                if sp_soc is None:
                    sp_soc = s0 - (min(km, mk) / max(0.1, km)) * max(0.0, s0 - s1)
                nodes.append({"ts": sp_ts, "km": start_km + mk, "soc": sp_soc})
        if len(nodes) < 2 or nodes[-1]["km"] < start_km + km - 0.15:
            nodes.append({"ts": end_ts, "km": start_km + km, "soc": s1})

        new_prof = self._build_trip_profile_from_nodes(
            nodes,
            start_ts,
            start_km,
            s0,
            total_km=km,
            end_ts=end_ts,
            end_soc=s1,
            trip_cons=float(trip.get("consumption") or learned_cons),
            elevation_profile=elev_prof,
        )
        if len(new_prof) >= 2:
            trip["profile"] = new_prof
            return True
        return False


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

    def _recalculate_single_trip_energy_from_soc(self, trip: dict[str, Any]) -> bool:
        """Recalculate kWh, consumption, elevAdjustedCons, and profile for one trip from its socStart/socEnd."""
        km = float(trip.get("km") or 0.0)
        s0 = _safe_float(trip.get("socStart"))
        s1 = _safe_float(trip.get("socEnd"))
        if km < 0.4 or s0 is None or s1 is None or s0 <= s1:
            return False
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        cand_kwh = ((s0 - s1) / 100.0) * cap
        raw_cons = (cand_kwh / km) * 100.0
        if not (5.5 <= raw_cons <= 60.0):
            return False
        trip["kwh"] = round(cand_kwh, 2)
        trip["consumption"] = round(raw_cons, 1)
        elev_d100 = _safe_float(trip.get("elevDeltaKwh100"))
        if elev_d100 is not None:
            trip["elevAdjustedCons"] = round(max(6.0, min(55.0, trip["consumption"] - elev_d100)), 1)
        # Re-anchor profile to new socStart/socEnd and consumption
        start_ts = float(trip.get("ts") or 0) / 1000.0
        dur_min = max(1.0, float(trip.get("driveDuration") or trip.get("duration") or max(2.0, km * 1.2)))
        end_ts = start_ts + dur_min * 60.0
        start_km = _safe_float(trip.get("startKm")) or 0.0
        old_prof = trip.get("profile") if isinstance(trip.get("profile"), list) else []
        nodes: list[dict[str, float]] = [{"ts": start_ts, "km": start_km, "soc": s0}]
        if len(old_prof) >= 2:
            for sp in old_prof[1:]:
                if not isinstance(sp, dict):
                    continue
                mk = _safe_float(sp.get("kmMark"))
                if mk is None or mk <= 0.05 or mk >= km - 0.10:
                    continue
                sp_ts = (_safe_float(sp.get("ts")) or 0.0) / 1000.0
                if sp_ts <= nodes[-1]["ts"] or sp_ts >= end_ts:
                    sp_ts = start_ts + (min(km, mk) / max(0.1, km)) * (end_ts - start_ts)
                sp_soc = s0 - (min(km, mk) / max(0.1, km)) * (s0 - s1)
                nodes.append({"ts": sp_ts, "km": start_km + mk, "soc": round(sp_soc, 2)})
        nodes.append({"ts": max(end_ts, nodes[-1]["ts"] + 30.0), "km": start_km + km, "soc": s1})
        if start_ts > 0:
            new_prof = self._build_trip_profile_from_nodes(
                nodes,
                start_ts,
                start_km,
                s0,
                total_km=km,
                end_ts=end_ts,
                end_soc=s1,
                trip_cons=trip["consumption"],
                elevation_profile=trip.get("elevationProfile") if isinstance(trip.get("elevationProfile"), list) else None,
            )
            if len(new_prof) >= 2:
                trip["profile"] = new_prof
        return True

    def _recalculate_trip_from_raw_nodes(
        self,
        trip: dict[str, Any],
        learned_cons: float,
    ) -> bool:
        """Replay the current Sub-SoC & consumption calculation engine over persisted rawNodes (safe against truncated starts)."""
        if trip.get("socManual") or trip.get("socStartRepaired"):
            return self._recalculate_single_trip_energy_from_soc(trip)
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

        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        km = float(trip.get("km") or 0.0)
        if km < 0.5:
            km = round(max(0.0, odo_pts[-1]["val"] - odo_pts[0]["val"]), 1)
        if km < 0.5:
            return False

        trip_start_s = float(trip.get("ts") or 0) / 1000.0
        dur_min = max(1.0, float(trip.get("driveDuration") or trip.get("duration") or max(2.0, km * 1.2)))
        trip_end_s = (trip_start_s + dur_min * 60.0) if trip_start_s > 0 else odo_pts[-1]["ts"]
        start_km_stored = _safe_float(trip.get("startKm"))

        # Guard against truncated rawNodes (e.g. old Recorder migration that omitted the pre-ignition start anchor!)
        raw_span_km = max(0.0, odo_pts[-1]["val"] - odo_pts[0]["val"])
        starts_late = bool(
            (trip_start_s > 0 and (odo_pts[0]["ts"] - trip_start_s) > 120.0)
            or (start_km_stored is not None and (odo_pts[0]["val"] - start_km_stored) > 1.5)
            or (km >= 5.0 and raw_span_km < km * 0.85)
        )
        if starts_late:
            anchor_ts = trip_start_s if trip_start_s > 0 else (odo_pts[0]["ts"] - 60.0)
            anchor_km = start_km_stored if start_km_stored is not None else max(0.0, odo_pts[-1]["val"] - km)
            cand_s0s = [
                v for v in (
                    _safe_float(trip.get("socStartRaw")),
                    _safe_float(trip.get("socStart")),
                    soc_pts[0]["val"],
                )
                if v is not None
            ]
            anchor_soc = max(cand_s0s) if cand_s0s else soc_pts[0]["val"]
            if anchor_ts < odo_pts[0]["ts"] - 5.0:
                odo_pts.insert(0, {"ts": anchor_ts, "val": anchor_km})
            if anchor_ts < soc_pts[0]["ts"] - 5.0:
                soc_pts.insert(0, {"ts": anchor_ts, "val": anchor_soc})

        sub_series = self._build_historical_sub_soc_series(odo_pts, soc_pts, learned_cons)
        if len(sub_series) < 2:
            return False

        t_start_s = trip_start_s if (trip_start_s > 0 and trip_start_s <= odo_pts[0]["ts"] + 120.0) else odo_pts[0]["ts"]
        t_end_s = max(trip_end_s, odo_pts[-1]["ts"])
        s0 = self._lookup_sub_soc(sub_series, max(t_start_s, odo_pts[0]["ts"]), "before")
        s1 = self._lookup_sub_soc(sub_series, t_end_s, "end")
        if s0 is None or s1 is None:
            return False

        # Never pull socStart downward if a higher stored socStartRaw was captured before ignition ON
        prev_s0_raw = _safe_float(trip.get("socStartRaw"))
        if prev_s0_raw is not None and prev_s0_raw > s0 + 0.4:
            s0 = prev_s0_raw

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

        elev_d100 = _safe_float(trip.get("elevDeltaKwh100"))
        if elev_d100 is not None and float(trip.get("consumption") or 0.0) > 0.0:
            trip["elevAdjustedCons"] = round(max(6.0, min(55.0, float(trip["consumption"]) - elev_d100)), 1)

        base_km_use = start_km_stored if start_km_stored is not None else odo_pts[0]["val"]
        nodes = self._build_nodes_for_window(
            odo_pts, sub_series, t_start_s, t_end_s, base_km_use, s0, total_km=km, soc_end=s1
        )
        prof = self._build_trip_profile_from_nodes(
            nodes, t_start_s, base_km_use, s0,
            total_km=km, end_ts=t_end_s, end_soc=s1, trip_cons=float(trip.get("consumption") or 0.0),
            elevation_profile=trip.get("elevationProfile") if isinstance(trip.get("elevationProfile"), list) else None,
        )
        if len(prof) >= 2:
            trip["profile"] = prof
        trip["subSocApplied"] = True
        return True

    def _repair_stored_trip_soc_continuity(self) -> int:
        """Repair trips whose socStart missed the pre-ignition parked SoC by checking continuity with the previous trip/charge.

        Only triggers when NO charge occurred in between, odometer (or GPS) confirms no unrecorded driving,
        park duration is reasonable (<= 72 h), stationary climate drain is subtracted, and the resulting
        consumption is physically plausible and clearly fixes an artificially low/truncated start SoC.
        """
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        events: list[tuple[float, int, str, dict[str, Any]]] = []
        for ch in self.storage.charges:
            c_ts = float(ch.get("ts") or 0) / 1000.0
            if c_ts > 0:
                events.append((c_ts, 0, "charge", ch))
        for t in self.storage.trips:
            legs = t.get("legs")
            if isinstance(legs, list) and len(legs) >= 2:
                for lg in legs:
                    if isinstance(lg, dict) and float(lg.get("ts") or 0) > 0:
                        events.append((float(lg["ts"]) / 1000.0, 1, "leg", lg))
            else:
                t_ts = float(t.get("ts") or 0) / 1000.0
                if t_ts > 0:
                    events.append((t_ts, 1, "trip", t))
        events.sort(key=lambda x: (x[0], x[1]))

        repaired = 0
        prev_end_ts: float | None = None
        prev_end_soc: float | None = None
        prev_end_km: float | None = None
        prev_end_pt: list[float] | None = None

        for ev_ts, _, kind, obj in events:
            if kind == "charge":
                c_end_s = self._charge_end_ts_ms(obj) / 1000.0
                s_end = _safe_float(obj.get("socEnd"))
                if s_end is not None:
                    prev_end_ts = max(ev_ts, c_end_s)
                    prev_end_soc = s_end
                    c_odo = _safe_float(obj.get("odometer"))
                    prev_end_km = c_odo if (c_odo is not None and c_odo > 0) else None
                    if _safe_float(obj.get("lat")) is not None and _safe_float(obj.get("lon")) is not None:
                        prev_end_pt = [float(obj["lat"]), float(obj["lon"])]
                continue

            km = max(0.0, float(obj.get("km") or 0.0))
            t_start_s = ev_ts
            t_end_s = self._trip_end_ts_sec(obj)
            s0 = _safe_float(obj.get("socStart"))
            s1 = _safe_float(obj.get("socEnd"))
            t_start_km = _safe_float(obj.get("startKm"))
            t_end_km = _safe_float(obj.get("endKm"))
            trk = obj.get("track") if isinstance(obj.get("track"), list) else []
            t_start_pt = trk[0] if (len(trk) >= 1 and isinstance(trk[0], (list, tuple)) and len(trk[0]) >= 2) else None
            t_end_pt = trk[-1] if (len(trk) >= 2 and isinstance(trk[-1], (list, tuple)) and len(trk[-1]) >= 2) else t_start_pt

            if (
                prev_end_ts is not None
                and prev_end_soc is not None
                and s0 is not None
                and s1 is not None
                and km >= 4.0
                and not obj.get("socManual")
                and not obj.get("consumptionManual")
            ):
                gap_h = (t_start_s - prev_end_ts) / 3600.0
                if -0.1 <= gap_h <= 336.0:
                    # Verify no unrecorded driving occurred between previous event and this trip
                    odo_ok = (
                        t_start_km is not None
                        and prev_end_km is not None
                        and abs(t_start_km - prev_end_km) <= 2.5
                    )
                    gps_ok = (
                        t_start_pt is not None
                        and prev_end_pt is not None
                        and self._haversine_meters(
                            float(prev_end_pt[0]), float(prev_end_pt[1]),
                            float(t_start_pt[0]), float(t_start_pt[1]),
                        ) <= 800.0
                    )
                    if odo_ok or ((t_start_km is None or prev_end_km is None) and gps_ok):
                        # Subtract any stationary non-grid climate sessions inside [prev_end_ts, t_start_s]
                        clim_drop = 0.0
                        for cs in self.storage.climate_sessions:
                            if cs.get("gridPowered"):
                                continue
                            c_s = float(cs.get("ts") or 0) / 1000.0
                            if prev_end_ts - 120.0 <= c_s <= t_start_s + 60.0:
                                clim_drop += max(0.0, float(cs.get("socDrop") or 0.0))

                        expected_s0 = max(s1, round(prev_end_soc - clim_drop, 1))
                        drop_gap = expected_s0 - s0
                        # Realistic EV standby drain (~0.35%/day, capped at 0.9%) instead of 2%/day
                        allowed_standby = min(0.9, max(0.0, gap_h) * 0.015)

                        # Check if rawNodes missed trip start or consumption is suspiciously low
                        rn = obj.get("rawNodes") if isinstance(obj.get("rawNodes"), list) else []
                        rn_late = bool(
                            len(rn) >= 2
                            and isinstance(rn[0], (list, tuple))
                            and len(rn[0]) >= 3
                            and (
                                (float(rn[0][0]) - t_start_s) > 120.0
                                or (t_start_km is not None and (float(rn[0][1]) - t_start_km) > 1.5)
                            )
                        )
                        cur_cons = float(obj.get("consumption") or 0.0)
                        cand_kwh = ((expected_s0 - s1) / 100.0) * cap
                        new_cons = (cand_kwh / km) * 100.0 if km > 0 else 0.0

                        if (
                            drop_gap >= max(0.8, allowed_standby)
                            and expected_s0 > s1
                            and 8.5 <= new_cons <= 42.0
                            and (cur_cons < 15.8 or rn_late or drop_gap >= 1.5)
                        ):
                            if "socStartOrig" not in obj:
                                obj["socStartOrig"] = s0
                            obj["socStart"] = expected_s0
                            obj["socStartRaw"] = round(expected_s0)
                            obj["socStartRepaired"] = True
                            self._recalculate_single_trip_energy_from_soc(obj)
                            s0 = expected_s0
                            repaired += 1

            # Update previous-event anchor for the next chronological trip
            if s1 is not None:
                prev_end_ts = t_end_s
                prev_end_soc = s1
                if t_end_km is not None and t_end_km > 0:
                    prev_end_km = t_end_km
                elif t_start_km is not None and km > 0:
                    prev_end_km = round(t_start_km + km, 2)
                if t_end_pt is not None:
                    prev_end_pt = [float(t_end_pt[0]), float(t_end_pt[1])]

        # Propagate repaired legs back onto parent merged trips
        if repaired > 0:
            for t in self.storage.trips:
                legs = t.get("legs")
                if isinstance(legs, list) and len(legs) >= 2:
                    t["socStart"] = legs[0].get("socStart")
                    t["socEnd"] = legs[-1].get("socEnd")
                    tot_kwh = round(sum(max(0.0, float(lg.get("kwh") or 0.0)) for lg in legs if isinstance(lg, dict)), 2)
                    tot_km = max(0.1, float(t.get("km") or 0.0))
                    if tot_kwh > 0:
                        t["kwh"] = tot_kwh
                        t["consumption"] = round((tot_kwh / tot_km) * 100.0, 1)
                        ed100 = _safe_float(t.get("elevDeltaKwh100"))
                        if ed100 is not None:
                            t["elevAdjustedCons"] = round(max(6.0, min(55.0, t["consumption"] - ed100)), 1)
        return repaired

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
                self.sensors.get(SENSOR_CLIMATE),
                self.sensors.get(SENSOR_CHARGING),
            )
            if eid
        ]
        end_dt = dt_util.utcnow()
        start_dt = end_dt - timedelta(days=max(1, int(days)))
        return await self._recorder_window(entity_ids, start_dt, end_dt)

    async def _recorder_window(
        self, entity_ids: list[str], start_dt: datetime, end_dt: datetime
    ) -> dict[str, list[Any]]:
        if not entity_ids:
            return {}
        try:
            from homeassistant.components.recorder import get_instance
            from homeassistant.components.recorder.history import get_significant_states
        except Exception:
            return {}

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
                        est = v + 0.95
                    elif est < v:
                        est = v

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
                lead_s = odometer_lead_seconds(pts[0]["val"] - base_pt["val"])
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

    def _extract_climate_sessions_from_history(
        self,
        clim_pts: list[dict[str, Any]],
        soc_pts: list[dict[str, float]],
        odo_pts: list[dict[str, float]],
        chg_pts: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Extract stationary preconditioning sessions and battery consumption from HA Recorder history."""
        if not clim_pts or not soc_pts:
            return []
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))

        # Build ON -> OFF intervals (merging tiny <= 60s off glitches, e.g. Camping Mode restarts)
        intervals: list[tuple[float, float]] = []
        cur_on: float | None = None
        for p in sorted(clim_pts, key=lambda x: x["ts"]):
            st = str(p.get("state") or "").strip().lower()
            if not st or st in ("unknown", "unavailable"):
                continue
            if st in CLIMATE_ACTIVE_STATES:
                if cur_on is None:
                    if intervals and (p["ts"] - intervals[-1][1]) <= 60.0:
                        cur_on = intervals.pop()[0]
                    else:
                        cur_on = p["ts"]
            elif st in CLIMATE_OFF_STATES:
                if cur_on is not None:
                    if p["ts"] > cur_on:
                        intervals.append((cur_on, p["ts"]))
                    cur_on = None

        out: list[dict[str, Any]] = []
        for t_on, t_off in intervals:
            dur_s = t_off - t_on
            if dur_s < 60.0 or dur_s > 12 * 3600.0:
                continue

            # Check if the car drove during this interval -> clip end time before odometer moved
            eff_end = t_off
            odo_start: float | None = None
            for op in odo_pts:
                if op["ts"] <= t_on + 30.0:
                    odo_start = op["val"]
                elif op["ts"] <= t_off + 30.0:
                    if odo_start is not None and (op["val"] - odo_start) >= 0.3:
                        eff_end = min(eff_end, op["ts"] - 5.0)
                        break
            if eff_end - t_on < 60.0:
                continue

            # Check if car was charging during this interval
            was_charging = False
            last_chg_state = ""
            for cp in chg_pts:
                if cp["ts"] <= t_on:
                    last_chg_state = str(cp.get("state") or "").strip().lower()
                elif cp["ts"] <= eff_end:
                    if str(cp.get("state") or "").strip().lower() in CHARGING_STATES:
                        was_charging = True
                        break
            if last_chg_state in CHARGING_STATES:
                was_charging = True

            # Start SoC (last reading <= t_on + 30s) and End SoC (reading at eff_end + 90s settle window)
            s_start: float | None = None
            for sp in soc_pts:
                if sp["ts"] <= t_on + 30.0:
                    s_start = sp["val"]
                else:
                    break
            if s_start is None:
                continue

            s_end: float | None = None
            s_min: float = s_start
            for sp in soc_pts:
                if sp["ts"] <= eff_end + 90.0:
                    s_end = sp["val"]
                    if t_on <= sp["ts"] <= eff_end + 90.0 and sp["val"] < s_min:
                        s_min = sp["val"]
                else:
                    break
            if s_end is None:
                s_end = s_start

            dur_min = max(1, round((eff_end - t_on) / 60.0))
            if s_end > s_start + 0.5:
                was_charging = True

            soc_drop = 0.0 if was_charging else max(0.0, s_start - min(s_end, s_min))
            estimated = False
            grid_powered = bool(was_charging)
            if was_charging:
                kwh = 0.0
                soc_drop = 0.0
            elif soc_drop >= 0.1:
                kwh = round((soc_drop / 100.0) * cap, 2)
                # Guard against bogus wake-up jumps (> 14 kW average over > 5 min)
                max_plaus_kwh = max(cap * 0.02, (dur_min / 60.0) * 10.0)
                if kwh > max_plaus_kwh and dur_min >= 5:
                    kwh = round(max_plaus_kwh, 2)
                    soc_drop = round((kwh / cap) * 100.0, 1)
                    estimated = True
            elif dur_min >= 2:
                est_kwh = min(cap * 0.009, (dur_min / 60.0) * 2.5)
                kwh = round(est_kwh, 2)
                soc_drop = round((est_kwh / cap) * 100.0, 1)
                estimated = True
            else:
                continue

            start_dt = dt_util.as_local(dt_util.utc_from_timestamp(t_on))
            end_dt = dt_util.as_local(dt_util.utc_from_timestamp(eff_end))
            out.append(
                {
                    "id": str(int(t_on * 1000)),
                    "date": start_dt.strftime("%Y-%m-%d"),
                    "time": start_dt.strftime("%H:%M"),
                    "endTime": end_dt.strftime("%H:%M"),
                    "ts": int(t_on * 1000),
                    "endTs": int(eff_end * 1000),
                    "duration": dur_min,
                    "socStart": round(s_start, 1),
                    "socEnd": round(s_end, 1),
                    "socDrop": round(soc_drop, 1),
                    "kwh": round(kwh, 2),
                    "estimated": estimated,
                    "gridPowered": grid_powered,
                }
            )
        return out

    def _extract_standby_sessions_from_history(
        self,
        soc_pts: list[dict[str, float]],
        odo_pts: list[dict[str, float]],
        chg_pts: list[dict[str, Any]],
        clim_sessions: list[dict[str, Any]],
        ign_pts: list[dict[str, Any]] | None = None,
        trips: list[dict[str, Any]] | None = None,
        charges: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Extract strictly stationary idle/standby drain periods (excluding trips, ignition, charging & settle delays)."""
        if len(soc_pts) < 2:
            return []
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))

        # 1. Build merged busy intervals [start, end] where vehicle was driving, charging, or settling afterwards
        raw_busy: list[tuple[float, float]] = []

        # a) Stored trips (incl. 10-min post-drive SoC settle buffer so delayed trip SoC updates never leak into standby!)
        for tr in (trips or []):
            t_s = float(tr.get("ts") or 0) / 1000.0
            if t_s <= 0:
                continue
            t_e = self._trip_end_ts_sec(tr)
            raw_busy.append((t_s - 120.0, t_e + 600.0))

        # b) Stored charges (incl. 5-min post-charge buffer)
        for ch in (charges or []):
            c_s = float(ch.get("ts") or 0) / 1000.0
            if c_s <= 0:
                continue
            c_e = self._charge_end_ts_ms(ch) / 1000.0
            raw_busy.append((c_s - 120.0, c_e + 300.0))

        # c) Ignition ON -> OFF intervals from Recorder
        ign_on: float | None = None
        for ip in sorted((ign_pts or []), key=lambda x: x["ts"]):
            st_l = str(ip.get("state") or "").strip().lower()
            if st_l in IGNITION_ON_STATES:
                if ign_on is None:
                    ign_on = float(ip["ts"])
            elif st_l in IGNITION_OFF_STATES and ign_on is not None:
                raw_busy.append((ign_on - 60.0, float(ip["ts"]) + 600.0))
                ign_on = None
        if ign_on is not None:
            raw_busy.append((ign_on - 60.0, float(soc_pts[-1]["ts"]) + 600.0))

        # d) Charging state ON -> OFF intervals from Recorder
        chg_on: float | None = None
        for cp in sorted((chg_pts or []), key=lambda x: x["ts"]):
            st_l = str(cp.get("state") or "").strip().lower()
            if st_l in CHARGING_STATES:
                if chg_on is None:
                    chg_on = float(cp["ts"])
            elif chg_on is not None:
                raw_busy.append((chg_on - 60.0, float(cp["ts"]) + 300.0))
                chg_on = None
        if chg_on is not None:
            raw_busy.append((chg_on - 60.0, float(soc_pts[-1]["ts"]) + 300.0))

        # e) Odometer movement clusters (catch any short/unrecorded drives)
        sorted_odo = sorted((odo_pts or []), key=lambda x: x["ts"])
        for i in range(1, len(sorted_odo)):
            if (sorted_odo[i]["val"] - sorted_odo[i - 1]["val"]) >= 0.3:
                # Car moved between sorted_odo[i-1] and sorted_odo[i]
                t_a = max(sorted_odo[i - 1]["ts"], sorted_odo[i]["ts"] - 1800.0)
                raw_busy.append((t_a - 120.0, sorted_odo[i]["ts"] + 600.0))

        raw_busy.sort(key=lambda x: x[0])
        busy: list[tuple[float, float]] = []
        for s_b, e_b in raw_busy:
            if not busy or s_b > busy[-1][1]:
                busy.append((s_b, e_b))
            else:
                busy[-1] = (busy[-1][0], max(busy[-1][1], e_b))

        # 2. Split timeline into strictly stationary park windows between busy intervals
        t_min = float(soc_pts[0]["ts"])
        t_max = float(soc_pts[-1]["ts"])
        park_windows: list[tuple[float, float]] = []
        cur = t_min
        for s_b, e_b in busy:
            if e_b <= t_min or s_b >= t_max:
                continue
            if s_b > cur + 1800.0:
                park_windows.append((cur, min(s_b, t_max)))
            cur = max(cur, e_b)
        if t_max > cur + 1800.0:
            park_windows.append((cur, t_max))

        # Helper: verify odometer didn't move during [w_start, w_end]
        def _odo_moved_in_window(w_s: float, w_e: float) -> bool:
            first_v: float | None = None
            last_v: float | None = None
            for op in sorted_odo:
                if op["ts"] <= w_s + 60.0:
                    first_v = op["val"]
                if op["ts"] <= w_e + 60.0:
                    last_v = op["val"]
                else:
                    break
            return first_v is not None and last_v is not None and (last_v - first_v) >= 0.3

        sorted_soc = sorted(soc_pts, key=lambda x: x["ts"])
        out: list[dict[str, Any]] = []

        for w_s, w_e in park_windows:
            dur_s = w_e - w_s
            dur_h = dur_s / 3600.0
            if dur_h < 2.0 or dur_h > 30 * 24:
                continue
            if _odo_moved_in_window(w_s, w_e):
                continue

            # Find settled start SoC (first reading inside window, or last reading just before window)
            win_socs = [p for p in sorted_soc if w_s <= p["ts"] <= w_e]
            pre_soc = None
            for p in sorted_soc:
                if p["ts"] <= w_s:
                    pre_soc = p
                else:
                    break

            start_soc = float(win_socs[0]["val"]) if win_socs else (float(pre_soc["val"]) if pre_soc else None)
            end_soc = float(win_socs[-1]["val"]) if win_socs else start_soc
            if start_soc is None or end_soc is None:
                continue

            # Ignore unflagged charging rises inside window
            if any((float(win_socs[k]["val"]) - float(win_socs[k - 1]["val"])) >= 2.0 for k in range(1, len(win_socs))):
                continue

            total_drop = max(0.0, start_soc - end_soc)

            # Subtract any non-grid-powered climate sessions overlapping [w_s, w_e]
            clim_drop = 0.0
            clim_kwh = 0.0
            for cs in clim_sessions:
                if cs.get("gridPowered"):
                    continue
                c_start = float(cs.get("ts") or 0) / 1000.0
                c_end = float(cs.get("endTs") or (c_start * 1000.0 + float(cs.get("duration") or 1) * 60000.0)) / 1000.0
                if c_start >= w_s - 180.0 and c_end <= w_e + 180.0:
                    clim_drop += float(cs.get("socDrop") or 0.0)
                    clim_kwh += float(cs.get("kwh") or 0.0)

            pure_drop = max(0.0, total_drop - clim_drop)
            pure_kwh = round((pure_drop / 100.0) * cap, 2)
            pct_day = round((pure_drop / dur_h) * 24.0, 2)
            kwh_day = round((pure_kwh / dur_h) * 24.0, 2)

            # Strict physical plausibility cap for pure parked standby drain (without climate):
            # max ~0.35 kW average AND max 4.5 %/day (prevents missed trips or sensor glitches from inflating standby)
            if pure_kwh > max(cap * 0.015, dur_h * 0.35) or (pure_drop > 1.0 and pct_day > 4.5):
                continue

            start_dt = dt_util.as_local(dt_util.utc_from_timestamp(w_s))
            end_dt = dt_util.as_local(dt_util.utc_from_timestamp(w_e))
            out.append(
                {
                    "id": f"sb_{int(w_s * 1000)}",
                    "date": start_dt.strftime("%Y-%m-%d"),
                    "time": start_dt.strftime("%H:%M"),
                    "endTime": end_dt.strftime("%H:%M"),
                    "ts": int(w_s * 1000),
                    "endTs": int(w_e * 1000),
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
            )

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
                if s0 is not None and old_s0 is not None:
                    # Allow upward correction up to 4.5% when old_s0 missed pre-ignition parked SoC
                    if (s0 - old_s0) > 4.5 or (old_s0 - s0) > 2.0:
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
                        elevation_profile=t.get("elevationProfile") if isinstance(t.get("elevationProfile"), list) else None,
                    )
                    if len(prof) >= 2:
                        t["profile"] = prof
                    if nodes:
                        t["startKm"] = round(float(nodes[0]["km"]), 2)
                        t["endKm"] = round(float(nodes[-1]["km"]), 2)

                    # Persist compact rawNodes from Recorder (ALWAYS starting with true pre-ignition parked SoC & odo!)
                    win_raw: list[list[float]] = []
                    pre_soc_val = None
                    for sp in soc_pts:
                        if sp["ts"] <= t_start_s:
                            pre_soc_val = sp["val"]
                        else:
                            break
                    pre_odo_val = nodes[0]["km"] if nodes else _safe_float(t.get("startKm"))
                    if pre_soc_val is not None and pre_odo_val is not None and pre_odo_val > 0:
                        win_raw.append([int(round(t_start_s)), round(float(pre_odo_val), 3), round(float(pre_soc_val), 2)])
                        t["socStartRaw"] = round(float(pre_soc_val), 2)
                    for op in odo_pts:
                        if t_start_s < op["ts"] <= t_end_s + 240.0:
                            raw_s_val = None
                            for sp in soc_pts:
                                if sp["ts"] <= op["ts"]:
                                    raw_s_val = sp["val"]
                                else:
                                    break
                            if raw_s_val is not None:
                                if not win_raw or op["val"] > win_raw[-1][1] + 0.05 or abs(raw_s_val - win_raw[-1][2]) >= 0.05:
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

            if (
                not upgraded_from_recorder
                and needs_calc_refresh
                and km >= 0.5
                and isinstance(t.get("elevationProfile"), list)
                and len(t["elevationProfile"]) >= 2
                and not (isinstance(t.get("rawNodes"), list) and len(t["rawNodes"]) >= 2)
            ):
                if self._recompute_trip_profile_with_elevation(t):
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
                        if separate_odometer_ranges(ht, jt):
                            continue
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

        # 5. Sync persistent live Sub-SoC estimate from the latest historical point (never bump upward while parked)
        if sub_series:
            latest = sub_series[-1]
            raw_now = self.get_sensor_float(SENSOR_SOC)
            if raw_now is None or abs(latest["val"] - raw_now) <= 1.5:
                prev_est = _safe_float(self.storage.settings.get("sub_soc_est"))
                prev_raw_s = _safe_float(self.storage.settings.get("sub_soc_last_raw"))
                cand_val = round(latest["val"], 3)
                if (
                    not self.is_charging()
                    and raw_now is not None
                    and prev_est is not None
                    and prev_raw_s is not None
                    and abs(raw_now - prev_raw_s) < 0.5
                    and raw_now <= prev_est <= raw_now + 0.99
                ):
                    cand_val = min(prev_est, cand_val)
                self.storage.settings["sub_soc_est"] = round(cand_val, 3)
                if raw_now is not None:
                    self.storage.settings["sub_soc_last_raw"] = raw_now
                self.storage.settings["sub_soc_last_soc_ts"] = latest["ts"]

        # 5b. Backfill recent stationary climate/preconditioning sessions from Recorder history
        clim_eid = self.sensors.get(SENSOR_CLIMATE, "")
        chg_eid_hist = self.sensors.get(SENSOR_CHARGING, "")
        backfilled_climate = 0
        if clim_eid and soc_pts:
            clim_pts: list[dict[str, Any]] = []
            for st in states_map.get(clim_eid, []) or []:
                ts = _state_ts(st)
                s_val = _state_val(st).strip()
                if ts is not None and s_val:
                    clim_pts.append({"ts": ts, "state": s_val})
            clim_pts.sort(key=lambda x: x["ts"])
            chg_pts: list[dict[str, Any]] = []
            for st in states_map.get(chg_eid_hist, []) or []:
                ts = _state_ts(st)
                s_val = _state_val(st).strip()
                if ts is not None and s_val:
                    chg_pts.append({"ts": ts, "state": s_val})
            chg_pts.sort(key=lambda x: x["ts"])

            hist_clim = self._extract_climate_sessions_from_history(clim_pts, soc_pts, odo_pts, chg_pts)
            for hc in hist_clim:
                h_ts = int(hc.get("ts") or 0)
                dup = any(abs(int(ex.get("ts") or 0) - h_ts) <= 5 * 60000 for ex in self.storage.climate_sessions)
                if not dup:
                    self.storage.data["climate_sessions"].append(hc)
                    backfilled_climate += 1
            if backfilled_climate > 0:
                self.storage.data["climate_sessions"].sort(key=lambda x: x.get("ts", 0), reverse=True)
                self.storage.data["climate_sessions"] = self.storage.data["climate_sessions"][:500]

        # 5c. Rebuild/backfill stationary idle/standby drain sessions cleanly (excluding trips, ignition, charging & climate)
        backfilled_standby = 0
        if calc_engine_upgraded or force:
            # Drop previously overcounted standby sessions (from < v0.8.7 where trips leaked into parked intervals)
            self.storage.data["standby_sessions"] = []
            # Also drop outdated range_map_cache (< v2 HERE calibration)
            rm_cache = self.storage.settings.get("range_map_cache")
            if not isinstance(rm_cache, dict) or int(rm_cache.get("v") or 0) < 2:
                self.storage.settings["range_map_cache"] = {}
        if len(soc_pts) >= 2:
            chg_pts_sb: list[dict[str, Any]] = []
            for st in states_map.get(chg_eid_hist, []) or []:
                ts = _state_ts(st)
                s_val = _state_val(st).strip()
                if ts is not None and s_val:
                    chg_pts_sb.append({"ts": ts, "state": s_val})
            chg_pts_sb.sort(key=lambda x: x["ts"])

            hist_sb = self._extract_standby_sessions_from_history(
                soc_pts,
                odo_pts,
                chg_pts_sb,
                self.storage.climate_sessions,
                ign_pts=ign_pts,
                trips=self.storage.trips,
                charges=self.storage.charges,
            )
            for hsb in hist_sb:
                h_ts = int(hsb.get("ts") or 0)
                dup = any(abs(int(ex.get("ts") or 0) - h_ts) <= 30 * 60000 for ex in self.storage.standby_sessions)
                if not dup:
                    self.storage.data["standby_sessions"].append(hsb)
                    backfilled_standby += 1
            if backfilled_standby > 0 or calc_engine_upgraded or force:
                self.storage.data["standby_sessions"].sort(key=lambda x: x.get("ts", 0), reverse=True)
                self.storage.data["standby_sessions"] = self.storage.data["standby_sessions"][:500]
            # Re-anchor active_standby start time if car has been parked since before HA restart
            if self._active_standby is not None and not self.is_charging() and not self.is_ignition_on() and self._active_trip is None:
                inferred = self._infer_last_park_start()
                if inferred is not None and inferred[0] < float(self._active_standby.get("start_ts") or 0.0) - 600.0:
                    inf_ts, inf_soc = inferred
                    inf_dt = dt_util.as_local(dt_util.utc_from_timestamp(inf_ts))
                    self._active_standby["start_ts"] = inf_ts
                    self._active_standby["date"] = inf_dt.strftime("%Y-%m-%d")
                    self._active_standby["time"] = inf_dt.strftime("%H:%M")
                    if inf_soc is not None:
                        self._active_standby["start_soc"] = inf_soc
                    self.storage.settings["active_standby"] = dict(self._active_standby)

        # 5d. Repair any stored trips whose start SoC missed the pre-ignition parked value
        repaired_soc_trips = self._repair_stored_trip_soc_continuity()
        if repaired_soc_trips:
            upgraded_trips += repaired_soc_trips
            _LOGGER.info("EV Cockpit (%s): repaired start-SoC continuity on %d stored trip(s)", self.vehicle_name, repaired_soc_trips)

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

        # 0. Use persisted street-level OSRM roadSegments whenever available
        raw_rsegs = trip.get("roadSegments")
        if isinstance(raw_rsegs, list) and len(raw_rsegs) >= 1:
            su = sr = sm = 0.0
            for seg in raw_rsegs:
                if isinstance(seg, (list, tuple)) and len(seg) >= 2:
                    c_code = str(seg[0] or "").lower()
                    d_v = max(0.0, float(_safe_float(seg[1]) or 0.0))
                    if c_code in ("u", "urban"):
                        su += d_v
                    elif c_code in ("r", "rural"):
                        sr += d_v
                    elif c_code in ("m", "motorway"):
                        sm += d_v
            stot = su + sr + sm
            if stot > 0.1:
                sc_s = km / stot
                return {
                    "urban": round(su * sc_s, 2),
                    "rural": round(sr * sc_s, 2),
                    "motorway": round(sm * sc_s, 2),
                }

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
            # No detailed profile or multi-point track: realistic start/end urban + long-distance motorway model
            if km >= 8.0 and avg_spd >= 55.0:
                urban_ends = min(4.0, max(1.2, km * 0.08))
                rem = max(0.0, km - urban_ends)
                if avg_spd >= 90.0:
                    m_share = min(0.88, max(0.45, (avg_spd - 62.0) / 48.0))
                    m_km = rem * m_share
                    r_km = rem - m_km
                    u_km = urban_ends
                elif km >= 45.0 and avg_spd >= 72.0:
                    # Long-distance trips (e.g. 189 km @ 84 km/h avg incl. city exit/traffic) are predominantly motorway
                    m_share = min(0.82, max(0.45, 0.45 + (avg_spd - 72.0) * 0.020 + min(0.15, (km - 45.0) / 600.0)))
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

    def _home_location_label(self, via_evcc: bool = False) -> str:
        lang = str(getattr(self.hass.config, "language", "en") or "en").lower().split("-")[0]
        return {
            "de": "Zuhause",
            "fr": "Domicile",
            "es": "Casa",
            "pt": "Casa",
        }.get(lang, "Home")

    def _is_coords_near_home(self, lat: float | None, lon: float | None) -> bool:
        if lat is None or lon is None:
            return False
        zone_eid = self.home_zone_entity or DEFAULT_HOME_ZONE_ENTITY
        zone_st = self.hass.states.get(zone_eid) if zone_eid else None
        z_lat = _safe_float(zone_st.attributes.get("latitude")) if zone_st else None
        z_lon = _safe_float(zone_st.attributes.get("longitude")) if zone_st else None
        z_rad = _safe_float(zone_st.attributes.get("radius")) if zone_st else None
        if z_lat is None or z_lon is None:
            z_lat = _safe_float(getattr(self.hass.config, "latitude", None))
            z_lon = _safe_float(getattr(self.hass.config, "longitude", None))
        if z_lat is None or z_lon is None:
            return False
        radius_m = max(200.0, float(z_rad or 100.0) * 1.5)
        return self._haversine_meters(float(lat), float(lon), float(z_lat), float(z_lon)) <= radius_m

    # ------------------------------------------------------------------
    # EVCC (ha-evcc) Loadpoint helpers
    # ------------------------------------------------------------------
    def _evcc_state(self, key: str):
        eid = self.evcc_entities.get(key)
        return self.hass.states.get(eid) if eid else None

    def _evcc_float(self, key: str) -> float | None:
        st = self._evcc_state(key)
        return _safe_float(st.state) if st else None

    def get_evcc_vehicle_name(self) -> str:
        st = self._evcc_state(CONF_EVCC_VEHICLE_NAME_ENTITY)
        if not st:
            return ""
        val = str(st.state or "").strip()
        return "" if val.lower() in ("unknown", "unavailable", "none", "") else val

    def is_evcc_vehicle_match(self) -> bool:
        """Return True if the EVCC loadpoint currently belongs to this vehicle (guards multi-EV households)."""
        if not self.has_evcc_config:
            return False
        cur_veh = self.get_evcc_vehicle_name()
        if self.evcc_vehicle_match:
            if not cur_veh:
                return False
            m_low = self.evcc_vehicle_match.lower()
            v_low = cur_veh.lower()
            return m_low == v_low or m_low in v_low or v_low in m_low
        # No explicit vehicle filter set: ensure this car isn't clearly far away from home via GPS
        loc_eid = self.sensors.get(SENSOR_LOCATION)
        if loc_eid:
            pt = self.get_gps_coords()
            zone_eid = self.home_zone_entity or DEFAULT_HOME_ZONE_ENTITY
            zone_st = self.hass.states.get(zone_eid) if zone_eid else None
            z_lat = _safe_float(zone_st.attributes.get("latitude")) if zone_st else _safe_float(getattr(self.hass.config, "latitude", None))
            z_lon = _safe_float(zone_st.attributes.get("longitude")) if zone_st else _safe_float(getattr(self.hass.config, "longitude", None))
            z_rad = _safe_float(zone_st.attributes.get("radius")) if zone_st else 150.0
            if pt and z_lat is not None and z_lon is not None:
                if self._haversine_meters(pt[0], pt[1], z_lat, z_lon) > max(350.0, float(z_rad or 150.0) * 2.0):
                    return False
        return True

    def is_evcc_connected(self) -> bool:
        if not self.has_evcc_config:
            return False
        st = self._evcc_state("evcc_connected_entity")
        if st:
            return str(st.state or "").strip().lower() in ("on", "true", "1", "connected", "yes")
        # Fallback if only power/session energy entities were manually mapped
        pwr = self.get_evcc_power_kw()
        if pwr is not None and pwr > 0.25:
            return True
        return False

    def is_evcc_charging(self) -> bool:
        if not self.has_evcc_config:
            return False
        st = self._evcc_state("evcc_charging_entity")
        if st:
            return str(st.state or "").strip().lower() in ("on", "true", "1", "charging", "active")
        pwr = self.get_evcc_power_kw()
        return pwr is not None and pwr > 0.25

    def is_evcc_active_for_vehicle(self) -> bool:
        return self.has_evcc_config and self.is_evcc_connected() and self.is_evcc_vehicle_match()

    def get_evcc_power_kw(self) -> float | None:
        st = self._evcc_state("evcc_power_entity")
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kw = (val / 1000.0) if (unit in ("w", "watt", "watts") or (not unit and val > 50.0)) else val
        return round(max(0.0, kw), 2)

    def get_evcc_session_energy_kwh(self) -> float | None:
        st = self._evcc_state(CONF_EVCC_SESSION_ENERGY_ENTITY)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None or val < 0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kwh = (val / 1000.0) if unit in ("wh", "watt_hour", "watt_hours") else val
        return round(kwh, 2)

    def get_evcc_total_energy_kwh(self) -> float | None:
        st = self._evcc_state("evcc_total_energy_entity")
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None or val < 0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kwh = (val / 1000.0) if unit in ("wh", "watt_hour", "watt_hours") else val
        return round(kwh, 3)

    def get_evcc_solar_pct(self) -> float | None:
        val = self._evcc_float(CONF_EVCC_SOLAR_PCT_ENTITY)
        if val is None:
            return None
        return round(max(0.0, min(100.0, val)), 1)

    def get_evcc_session_price(self) -> float | None:
        val = self._evcc_float(CONF_EVCC_SESSION_PRICE_ENTITY)
        if val is None:
            return None
        return round(max(0.0, val), 2)

    def get_evcc_session_price_per_kwh(self) -> float | None:
        st = self._evcc_state("evcc_session_price_per_kwh_entity")
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "")
        return round(self._normalize_tariff_unit(val, unit), 4)

    def _build_evcc_payload(self) -> dict[str, Any] | None:
        if not self.has_evcc_config:
            return None
        mode_st = self._evcc_state(CONF_EVCC_MODE_ENTITY)
        mode_val = str(mode_st.state or "").strip() if mode_st else ""
        if mode_val.lower() in ("unknown", "unavailable", "none"):
            mode_val = ""
        raw_mode_opts = mode_st.attributes.get("options") if mode_st and isinstance(mode_st.attributes, dict) else None
        mode_opts = [str(o) for o in raw_mode_opts] if isinstance(raw_mode_opts, list) else []

        lim_st = self._evcc_state(CONF_EVCC_LIMIT_SOC_ENTITY)
        lim_val = _safe_float(lim_st.state) if lim_st else None

        ph_st = self._evcc_state("evcc_phases_entity")
        ph_val = str(ph_st.state or "").strip() if ph_st else ""
        if ph_val.lower() in ("unknown", "unavailable", "none"):
            ph_val = ""
        raw_ph_opts = ph_st.attributes.get("options") if ph_st and isinstance(ph_st.attributes, dict) else None
        ph_opts = [str(o) for o in raw_ph_opts] if isinstance(raw_ph_opts, list) else []

        plan_st = self._evcc_state("evcc_plan_active_entity")
        plan_active = bool(plan_st and str(plan_st.state or "").strip().lower() in ("on", "true", "1", "active"))

        connected = self.is_evcc_connected()
        veh_match = self.is_evcc_vehicle_match()
        paused = bool(
            self._active_charge
            and self._active_charge.get("via_evcc")
            and self._active_charge.get("paused_since_ts") is not None
        )

        return {
            "configured": True,
            "connected": connected,
            "charging": self.is_evcc_charging(),
            "paused": paused,
            "vehicle_match": veh_match,
            "active_for_vehicle": connected and veh_match,
            "mode": mode_val,
            "mode_options": mode_opts,
            "mode_entity": self.evcc_entities.get(CONF_EVCC_MODE_ENTITY, ""),
            "limit_soc": round(lim_val) if lim_val is not None else None,
            "limit_soc_entity": self.evcc_entities.get(CONF_EVCC_LIMIT_SOC_ENTITY, ""),
            "phases": ph_val,
            "phases_options": ph_opts,
            "phases_entity": self.evcc_entities.get("evcc_phases_entity", ""),
            "solar_pct": self.get_evcc_solar_pct(),
            "session_kwh": self.get_evcc_session_energy_kwh(),
            "session_cost": self.get_evcc_session_price(),
            "session_price_per_kwh": self.get_evcc_session_price_per_kwh(),
            "power_kw": self.get_evcc_power_kw(),
            "plan_active": plan_active,
            "vehicle_name": self.get_evcc_vehicle_name(),
        }

    def is_at_home(self, active_session: dict[str, Any] | None = None) -> bool:
        """Car- & wallbox-agnostic home detection (wallbox power/energy, HA zone, GPS radius)."""
        # 0. Connected EVCC loadpoint matching this vehicle proves home charging
        if self.is_evcc_active_for_vehicle():
            return True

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
            if self.is_evcc_active_for_vehicle():
                evcc_kw = self.get_evcc_power_kw()
                if evcc_kw is not None and evcc_kw > 0.1:
                    return evcc_kw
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

    # ------------------------------------------------------------------
    # Per-Charge ICE (Petrol / Diesel) Fuel Price & Savings Engine
    # ------------------------------------------------------------------
    def _resolve_fuel_country(self, charge: dict[str, Any] | None = None) -> str:
        if isinstance(charge, dict):
            raw_c = str(charge.get("fuelCountry") or "").strip().upper()
            if len(raw_c) == 3 and raw_c in ISO3_TO_ISO2:
                return ISO3_TO_ISO2[raw_c]
            if len(raw_c) == 2 and raw_c.isalpha():
                return raw_c
        if self.ice_country_code and len(self.ice_country_code) == 2:
            return self.ice_country_code
        ha_cc = str(getattr(self.hass.config, "country", "") or "").strip().upper()
        if len(ha_cc) == 3 and ha_cc in ISO3_TO_ISO2:
            return ISO3_TO_ISO2[ha_cc]
        if len(ha_cc) == 2 and ha_cc.isalpha():
            return ha_cc
        return "DE"

    def _get_fuel_price_cache(self) -> dict[str, Any]:
        raw = self.storage.settings.get("fuel_price_cache")
        if not isinstance(raw, dict):
            raw = {}
            self.storage.settings["fuel_price_cache"] = raw
        return raw

    def get_sensor_fuel_price_per_liter(self) -> float | None:
        if not self.ice_fuel_price_entity:
            return None
        st = self.hass.states.get(self.ice_fuel_price_entity)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None or val <= 0.0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        if any(tok in unit for tok in ("ct", "cent", "pence", "øre", "rappen")) or val > 25.0:
            val = val / 100.0
        if "gal" in unit:
            val = val / LITERS_PER_US_GALLON
        if 0.2 <= val <= 10.0:
            return round(val, 3)
        return None

    def get_sensor_grid_co2_g_kwh(self) -> float | None:
        if not self.ice_co2_intensity_entity:
            return None
        st = self.hass.states.get(self.ice_co2_intensity_entity)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None or val < 0.0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        if "kg" in unit and val <= 5.0:
            val = val * 1000.0
        if 0.0 <= val <= 2000.0:
            return round(val, 1)
        return None

    def get_grid_co2_g_kwh(self, cc: str | None = None, is_today: bool = True) -> tuple[float, str]:
        """Resolve electricity grid CO2 intensity (g CO2/kWh) from optional HA sensor or country electricity mix."""
        if is_today:
            s_val = self.get_sensor_grid_co2_g_kwh()
            if s_val is not None:
                return (s_val, "sensor")
        country = (cc or self._resolve_fuel_country()).upper()
        if country in COUNTRY_GRID_CO2_G_KWH:
            return (float(COUNTRY_GRID_CO2_G_KWH[country]), "country_mix")
        return (float(DEFAULT_GRID_CO2_G_KWH), "fallback")

    async def _async_fetch_fuel_board_now(self) -> dict[str, Any] | None:
        cache = self._get_fuel_price_cache()
        now_ts = dt_util.utcnow().timestamp()
        cached = cache.get("board_now")
        if isinstance(cached, dict) and (now_ts - float(cached.get("fetched_ts") or 0.0)) < 6 * 3600.0:
            return cached
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(FUEL_PRICES_EU_BOARD_URL, headers=headers, timeout=10) as resp:
                if resp.status != 200:
                    return cached if isinstance(cached, dict) else None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): fuel-prices.eu board_now fetch failed: %s", self.vehicle_name, err)
            return cached if isinstance(cached, dict) else None

        if isinstance(data, dict) and (isinstance(data.get("petrol"), dict) or isinstance(data.get("diesel"), dict)):
            entry = {
                "fetched_ts": now_ts,
                "petrol": data.get("petrol") if isinstance(data.get("petrol"), dict) else {},
                "diesel": data.get("diesel") if isinstance(data.get("diesel"), dict) else {},
            }
            cache["board_now"] = entry
            return entry
        return cached if isinstance(cached, dict) else None

    async def _async_fetch_fuel_country_history(self, cc: str) -> dict[str, Any] | None:
        cc = str(cc or "").strip().upper()[:2]
        if not cc:
            return None
        cache = self._get_fuel_price_cache()
        hist_map = cache.setdefault("history", {})
        if not isinstance(hist_map, dict):
            hist_map = {}
            cache["history"] = hist_map
        now_ts = dt_util.utcnow().timestamp()
        cached = hist_map.get(cc)
        if isinstance(cached, dict) and (now_ts - float(cached.get("fetched_ts") or 0.0)) < 7 * 86400.0:
            return cached

        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        url = f"{FUEL_PRICES_EU_HISTORY_URL}?cc={cc}"
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=12) as resp:
                if resp.status != 200:
                    return cached if isinstance(cached, dict) else None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): fuel-prices.eu history (%s) failed: %s", self.vehicle_name, cc, err)
            return cached if isinstance(cached, dict) else None

        if not isinstance(data, dict):
            return cached if isinstance(cached, dict) else None
        labels = data.get("labels") if isinstance(data.get("labels"), list) else []
        petrol_arr = data.get("petrol") or data.get("euro95") or data.get("e5") or []
        diesel_arr = data.get("diesel") or []
        if not labels or (not isinstance(petrol_arr, list) and not isinstance(diesel_arr, list)):
            return cached if isinstance(cached, dict) else None

        # Keep compact recent 5-year weekly map (labels + petrol + diesel)
        entry = {
            "fetched_ts": now_ts,
            "labels": [str(x)[:10] for x in labels[-260:]],
            "petrol": [(_safe_float(x) if x is not None else None) for x in (petrol_arr[-260:] if isinstance(petrol_arr, list) else [])],
            "diesel": [(_safe_float(x) if x is not None else None) for x in (diesel_arr[-260:] if isinstance(diesel_arr, list) else [])],
        }
        hist_map[cc] = entry
        return entry

    @staticmethod
    def _lookup_history_price_for_date(hist_entry: dict[str, Any] | None, fuel_type: str, target_date: str) -> float | None:
        if not isinstance(hist_entry, dict):
            return None
        labels = hist_entry.get("labels")
        arr = hist_entry.get("diesel" if fuel_type == "diesel" else "petrol")
        if not isinstance(labels, list) or not isinstance(arr, list) or not labels or not arr:
            return None
        n = min(len(labels), len(arr))
        if not target_date:
            for idx in range(n - 1, -1, -1):
                v = _safe_float(arr[idx])
                if v is not None and v > 0.2:
                    return round(v, 3)
            return None

        best_val: float | None = None
        for idx in range(n):
            v = _safe_float(arr[idx])
            if v is None or v <= 0.2:
                continue
            if str(labels[idx]) <= target_date:
                best_val = v
            else:
                if best_val is None:
                    best_val = v
                break
        return round(best_val, 3) if best_val is not None else None

    def get_cached_fuel_price_per_liter(self, cc: str | None = None, date_iso: str = "") -> tuple[float, str]:
        """Synchronously resolve best available fuel price per liter from sensor, cache, or fallback."""
        today_iso = dt_util.now().strftime("%Y-%m-%d")
        is_today = not date_iso or date_iso >= today_iso
        if is_today:
            s_val = self.get_sensor_fuel_price_per_liter()
            if s_val is not None:
                return (s_val, "sensor")

        country = (cc or self._resolve_fuel_country()).upper()
        cache = self._get_fuel_price_cache()
        if self.currency_code == "EUR":
            if is_today:
                board = cache.get("board_now")
                if isinstance(board, dict):
                    bucket = board.get(self.ice_fuel_type)
                    if isinstance(bucket, dict):
                        v = _safe_float(bucket.get(country))
                        if v is not None and 0.3 <= v <= 6.0:
                            return (round(v, 3), "fuel_prices_eu_live")
            hist_map = cache.get("history")
            if isinstance(hist_map, dict):
                hv = self._lookup_history_price_for_date(hist_map.get(country), self.ice_fuel_type, date_iso or today_iso)
                if hv is not None and 0.3 <= hv <= 6.0:
                    return (hv, "fuel_prices_eu_history")
            if not is_today:
                # Fallback to live board if history missing for that country
                board = cache.get("board_now")
                if isinstance(board, dict):
                    bucket = board.get(self.ice_fuel_type)
                    if isinstance(bucket, dict):
                        v = _safe_float(bucket.get(country))
                        if v is not None and 0.3 <= v <= 6.0:
                            return (round(v, 3), "fuel_prices_eu_live")

        return (round(self.ice_fuel_price_fallback, 3), "fallback")

    async def async_resolve_fuel_price_for_charge(self, charge: dict[str, Any]) -> tuple[float, str, str]:
        """Fetch & attach the fuel price for a charging session's country and date."""
        cc = self._resolve_fuel_country(charge)
        date_iso = str(charge.get("date") or "")[:10]
        today_iso = dt_util.now().strftime("%Y-%m-%d")
        is_today = not date_iso or date_iso >= today_iso

        if is_today:
            s_val = self.get_sensor_fuel_price_per_liter()
            if s_val is not None:
                return (s_val, "sensor", cc)

        if self.currency_code == "EUR":
            if is_today:
                board = await self._async_fetch_fuel_board_now()
                if isinstance(board, dict):
                    bucket = board.get(self.ice_fuel_type)
                    if isinstance(bucket, dict):
                        v = _safe_float(bucket.get(cc))
                        if v is not None and 0.3 <= v <= 6.0:
                            return (round(v, 3), "fuel_prices_eu_live", cc)
            hist = await self._async_fetch_fuel_country_history(cc)
            hv = self._lookup_history_price_for_date(hist, self.ice_fuel_type, date_iso or today_iso)
            if hv is not None and 0.3 <= hv <= 6.0:
                return (hv, "fuel_prices_eu_history", cc)
            if not is_today:
                board = await self._async_fetch_fuel_board_now()
                if isinstance(board, dict):
                    bucket = board.get(self.ice_fuel_type)
                    if isinstance(bucket, dict):
                        v = _safe_float(bucket.get(cc))
                        if v is not None and 0.3 <= v <= 6.0:
                            return (round(v, 3), "fuel_prices_eu_live", cc)

        return (round(self.ice_fuel_price_fallback, 3), "fallback", cc)

    async def _async_backfill_fuel_prices(self) -> None:
        """Warm today's country fuel price and backfill historical charge fuel prices in background."""
        try:
            await asyncio.sleep(3.0)
            home_cc = self._resolve_fuel_country()
            if self.currency_code == "EUR":
                await self._async_fetch_fuel_board_now()
                await self._async_fetch_fuel_country_history(home_cc)

            changed = False
            for ch in self.storage.charges:
                need_fill = (
                    _safe_float(ch.get("fuelPricePerLiter")) is None
                    or str(ch.get("fuelType") or "") != self.ice_fuel_type
                    or (str(ch.get("fuelPriceSource") or "") == "fallback" and self.currency_code == "EUR")
                )
                if not need_fill:
                    continue
                price_l, src, cc = await self.async_resolve_fuel_price_for_charge(ch)
                ch["fuelCountry"] = cc
                ch["fuelType"] = self.ice_fuel_type
                ch["fuelPricePerLiter"] = price_l
                ch["fuelPriceSource"] = src
                changed = True

            if changed:
                await self.async_recompute_cost_ledger()
            else:
                await self.storage.async_save()
                self.notify_listeners()
        except asyncio.CancelledError:
            return
        except Exception:
            _LOGGER.debug("EV Cockpit (%s): background fuel price backfill skipped", self.vehicle_name, exc_info=True)

    def _compute_ice_comparison_summary(self) -> dict[str, Any]:
        total_liters = 0.0
        total_equiv_km = 0.0
        total_ice_cost = 0.0
        total_ev_cost = 0.0
        total_ice_co2 = 0.0
        total_ev_co2 = 0.0
        total_co2_saved = 0.0
        for ch in self.storage.charges:
            liters = float(ch.get("fuelSavedLiters") or 0.0)
            ice_c = float(ch.get("iceCost") or 0.0)
            ev_c = float(ch.get("effectiveCost") if ch.get("effectiveCost") is not None else ch.get("cost") or 0.0)
            eq_km = float(ch.get("equivKm") or 0.0)
            if liters > 0.0:
                total_liters += liters
                total_equiv_km += eq_km
                total_ice_cost += ice_c
                total_ev_cost += ev_c
                total_ice_co2 += float(ch.get("iceCo2Kg") or 0.0)
                total_ev_co2 += float(ch.get("evCo2Kg") or 0.0)
                total_co2_saved += float(ch.get("co2SavedKg") or 0.0)

        cc = self._resolve_fuel_country()
        cur_price, cur_src = self.get_cached_fuel_price_per_liter(cc)
        cur_grid_co2, cur_grid_co2_src = self.get_grid_co2_g_kwh(cc, is_today=True)
        total_savings = round(total_ice_cost - total_ev_cost, 2)
        return {
            "enabled": self.ice_comparison_enabled,
            "show_co2": self.show_co2_savings,
            "show_energy_equivalent": self.show_energy_equivalent,
            "fuel_type": self.ice_fuel_type,
            "consumption_l_100km": round(self.ice_consumption_l_100km, 1),
            "country": cc,
            "current_price_per_liter": cur_price,
            "current_price_source": cur_src,
            "current_grid_co2_g_kwh": round(cur_grid_co2, 1),
            "current_grid_co2_source": cur_grid_co2_src,
            "total_liters_saved": round(total_liters, 1),
            "total_gallons_saved": round(total_liters / LITERS_PER_US_GALLON, 1),
            "total_equiv_km": round(total_equiv_km, 1),
            "total_ice_cost": round(total_ice_cost, 2),
            "total_ev_cost": round(total_ev_cost, 2),
            "total_savings": total_savings,
            "total_ice_co2_kg": round(total_ice_co2, 1),
            "total_ev_co2_kg": round(total_ev_co2, 1),
            "total_co2_saved_kg": round(total_co2_saved, 1),
        }

    # ------------------------------------------------------------------
    # Car-Location Weather, 3-Zone Motorway Physics, 1-100 Efficiency Score
    # & Winter-Tire Before/After Verification Engine (v0.9.0)
    # ------------------------------------------------------------------
    def get_vehicle_outdoor_temp_c(self) -> float | None:
        """Read outdoor temperature directly from the vehicle's own sensor (converted to °C)."""
        eid = self.sensors.get(SENSOR_OUTDOOR_TEMP)
        if not eid:
            return None
        st = self.hass.states.get(eid)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().upper()
        if unit.endswith("F"):
            val = (val - 32.0) * 5.0 / 9.0
        if -50.0 <= val <= 65.0:
            return round(val, 1)
        return None

    def _get_fallback_weather_entity_snapshot(self) -> dict[str, Any] | None:
        if not self.weather_entity:
            return None
        st = self.hass.states.get(self.weather_entity)
        if not st:
            return None
        temp = _safe_float(st.attributes.get("temperature"))
        if temp is None:
            return None
        t_unit = str(st.attributes.get("temperature_unit") or self.temperature_unit or "°C").upper()
        if t_unit.endswith("F"):
            temp = (temp - 32.0) * 5.0 / 9.0
        cond = str(st.state or "").strip().lower()
        return {
            "temp_c": round(temp, 1),
            "is_wet": cond in PRECIP_CONDITIONS,
            "source": "weather_entity",
        }

    async def async_fetch_gps_weather(self, lat: float, lon: float) -> dict[str, Any] | None:
        """Fetch live ambient temp (°C), rain/snow, and wind (speed/dir/gusts) at GPS via free Open-Meteo."""
        cache = self.storage.settings.setdefault("weather_gps_cache", {})
        if not isinstance(cache, dict):
            cache = {}
            self.storage.settings["weather_gps_cache"] = cache

        g_lat = round(float(lat) * 20.0) / 20.0
        g_lon = round(float(lon) * 20.0) / 20.0
        ckey = f"{g_lat:.2f},{g_lon:.2f}"
        now_ts = dt_util.utcnow().timestamp()
        cached = cache.get(ckey)
        if (
            isinstance(cached, dict)
            and (now_ts - float(cached.get("ts") or 0.0)) < 900.0
            and _safe_float(cached.get("temp_c")) is not None
            and "wind_speed_kmh" in cached
        ):
            return {
                "temp_c": float(cached["temp_c"]),
                "is_wet": bool(cached.get("is_wet")),
                "precip_mm": float(cached.get("precip_mm") or 0.0),
                "rain_mm": float(cached.get("rain_mm") or 0.0),
                "snow_cm": float(cached.get("snow_cm") or 0.0),
                "weather_code": int(cached.get("weather_code") or 0),
                "wind_speed_kmh": _safe_float(cached.get("wind_speed_kmh")),
                "wind_dir_deg": _safe_float(cached.get("wind_dir_deg")),
                "wind_gusts_kmh": _safe_float(cached.get("wind_gusts_kmh")),
                "source": "open_meteo_gps",
            }

        url = (
            f"{OPEN_METEO_WEATHER_URL}"
            f"?latitude={lat:.4f}&longitude={lon:.4f}"
            "&current=temperature_2m,precipitation,rain,snowfall,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m"
            "&wind_speed_unit=kmh"
        )
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=8) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): Open-Meteo GPS weather fetch failed: %s", self.vehicle_name, err)
            return None

        cur = data.get("current") if isinstance(data, dict) else None
        if not isinstance(cur, dict):
            return None
        temp_c = _safe_float(cur.get("temperature_2m"))
        if temp_c is None or not (-55.0 <= temp_c <= 65.0):
            return None
        precip = max(0.0, _safe_float(cur.get("precipitation")) or 0.0)
        rain = max(0.0, _safe_float(cur.get("rain")) or 0.0)
        snow = max(0.0, _safe_float(cur.get("snowfall")) or 0.0)
        wcode = int(_safe_float(cur.get("weather_code")) or 0)
        wspd = _safe_float(cur.get("wind_speed_10m"))
        wdir = _safe_float(cur.get("wind_direction_10m"))
        wgst = _safe_float(cur.get("wind_gusts_10m"))
        is_wet = bool(precip > 0.1 or rain > 0.1 or snow > 0.02 or wcode >= 51)

        entry = {
            "ts": now_ts,
            "temp_c": round(temp_c, 1),
            "is_wet": is_wet,
            "precip_mm": round(precip, 2),
            "rain_mm": round(rain, 2),
            "snow_cm": round(snow, 2),
            "weather_code": wcode,
            "wind_speed_kmh": round(wspd, 1) if wspd is not None else None,
            "wind_dir_deg": round(wdir, 0) if wdir is not None else None,
            "wind_gusts_kmh": round(wgst, 1) if wgst is not None else None,
        }
        cache[ckey] = entry
        if len(cache) > 120:
            for old_k in list(cache.keys())[: len(cache) - 120]:
                cache.pop(old_k, None)
        return {**entry, "source": "open_meteo_gps"}

    async def _async_resolve_car_location_weather(self, pt: list[float] | None) -> dict[str, Any] | None:
        """Resolve weather at the vehicle's actual position: 1) Vehicle sensor + Open-Meteo wind/precip, 2) Open-Meteo, 3) HA weather entity."""
        car_t = self.get_vehicle_outdoor_temp_c()
        gps_w = (
            await self.async_fetch_gps_weather(float(pt[0]), float(pt[1]))
            if (isinstance(pt, (list, tuple)) and len(pt) >= 2)
            else None
        )
        if car_t is not None:
            out = dict(gps_w) if isinstance(gps_w, dict) else {}
            out["temp_c"] = car_t
            if "is_wet" not in out:
                out["is_wet"] = bool((self._get_fallback_weather_entity_snapshot() or {}).get("is_wet"))
            out["source"] = "vehicle_sensor"
            return out
        if gps_w is not None:
            return gps_w
        return self._get_fallback_weather_entity_snapshot()

    async def _async_capture_trip_start_weather(self, trip_start_ts: float, pt: list[float] | None) -> None:
        w = await self._async_resolve_car_location_weather(pt)
        if not w or self._active_trip is None:
            return
        if abs(float(self._active_trip.get("start_ts") or 0.0) - trip_start_ts) < 2.0:
            self._active_trip["start_weather"] = w

    @staticmethod
    def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Initial compass bearing in degrees [0, 360) from (lat1, lon1) to (lat2, lon2)."""
        p1 = math.radians(lat1)
        p2 = math.radians(lat2)
        dl = math.radians(lon2 - lon1)
        y = math.sin(dl) * math.cos(p2)
        x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
        return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0

    def _compute_trip_wind_components(
        self,
        track: list[list[float]] | None,
        wind_speed_kmh: float | None,
        wind_dir_deg: float | None,
        road_breakdown: dict[str, Any] | None = None,
    ) -> tuple[float | None, float | None]:
        """Compute distance-weighted vehicle-height headwind (+head / -tail) & crosswind (km/h) along GPS track.

        Meteorological wind_direction_10m indicates where the wind blows FROM (0° = North wind blowing South).
        When car heading == wind_dir_deg, cos(0°) = +1.0 -> full headwind.
        Scales 10 m anemometer wind down to ~1.5 m vehicle height (0.65 urban/rural, 0.72 open motorway).
        """
        if wind_speed_kmh is None or wind_dir_deg is None or wind_speed_kmh < 0.5:
            return (0.0 if wind_speed_kmh is not None else None, 0.0 if wind_speed_kmh is not None else None)
        if not isinstance(track, list) or len(track) < 2:
            return (None, None)

        mw_share = 0.0
        if isinstance(road_breakdown, dict):
            u = max(0.0, float(road_breakdown.get("urban") or 0.0))
            r = max(0.0, float(road_breakdown.get("rural") or 0.0))
            m = max(0.0, float(road_breakdown.get("motorway") or 0.0))
            tot = u + r + m
            if tot > 0.1:
                mw_share = m / tot
        height_scale = 0.65 + 0.08 * mw_share
        eff_wind = float(wind_speed_kmh) * height_scale

        head_sum = 0.0
        cross_sum = 0.0
        dist_sum = 0.0
        for i in range(1, len(track)):
            a, b = track[i - 1], track[i]
            if not (isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) >= 2 and len(b) >= 2):
                continue
            la1, lo1 = _safe_float(a[0]), _safe_float(a[1])
            la2, lo2 = _safe_float(b[0]), _safe_float(b[1])
            if la1 is None or lo1 is None or la2 is None or lo2 is None:
                continue
            dm = self._haversine_meters(la1, lo1, la2, lo2)
            if dm < 20.0:
                continue
            brg = self._bearing_deg(la1, lo1, la2, lo2)
            diff_rad = math.radians(float(wind_dir_deg) - brg)
            head_sum += (eff_wind * math.cos(diff_rad)) * dm
            cross_sum += (eff_wind * abs(math.sin(diff_rad))) * dm
            dist_sum += dm

        if dist_sum < 50.0:
            return (None, None)
        return (round(head_sum / dist_sum, 1), round(cross_sum / dist_sum, 1))

    @staticmethod
    def _classify_precip_factor(trip: dict[str, Any]) -> tuple[float, str]:
        """Return graduated rolling/water-displacement resistance factor & surface type from rain/snow/wetness."""
        snow_cm = max(0.0, _safe_float(trip.get("snowCm")) or 0.0)
        precip_mm = max(0.0, _safe_float(trip.get("precipMm")) or 0.0)
        rain_mm = max(0.0, _safe_float(trip.get("rainMm")) or precip_mm)
        prev_precip_mm = max(0.0, _safe_float(trip.get("prevPrecipMm")) or 0.0)
        wcode = int(_safe_float(trip.get("weatherCode")) or 0)
        temp_c = _safe_float(trip.get("ambientTempC"))
        is_wet = bool(trip.get("isWet"))

        snow_codes = {71, 73, 75, 77, 85, 86}
        heavy_rain_codes = {63, 65, 67, 81, 82, 95, 96, 99}
        rain_codes = {51, 53, 55, 56, 57, 61, 66, 80}

        if snow_cm >= 0.8 or wcode in (75, 86):
            return (1.12, "heavy_snow")
        if snow_cm >= 0.05 or wcode in snow_codes or (is_wet and temp_c is not None and temp_c <= 0.5 and precip_mm >= 0.3):
            return (1.09, "snow")
        if rain_mm >= 2.5 or precip_mm >= 2.5 or wcode in heavy_rain_codes:
            return (1.06, "heavy_rain")
        if rain_mm >= 0.2 or precip_mm >= 0.2 or wcode in rain_codes:
            return (1.04, "rain")
        if prev_precip_mm >= 0.3 or is_wet:
            return (1.025 if prev_precip_mm >= 0.3 and not is_wet else 1.04, "damp")
        return (1.0, "dry")

    def _wind_efficiency_factor(
        self,
        headwind_kmh: float | None,
        crosswind_kmh: float | None,
        v_rep_kmh: float,
    ) -> float:
        """Compute physics-based aerodynamic energy multiplier from headwind/tailwind & crosswind."""
        if headwind_kmh is None and crosswind_kmh is None:
            return 1.0
        hw = float(headwind_kmh or 0.0)
        cw = max(0.0, float(crosswind_kmh or 0.0))
        if abs(hw) < 1.5 and cw < 8.0:
            return 1.0

        f_roll_20, k_aero_20 = self._fit_segment_physics_params()
        v_ms = max(10.0, min(50.0, float(v_rep_kmh) / 3.6))
        hw_ms = max(-22.0, min(28.0, hw / 3.6))
        cw_ms = min(28.0, cw / 3.6)

        v_air = max(0.0, v_ms + hw_ms)
        yaw_pen = min(0.10, 0.0014 * (cw_ms * cw_ms))
        base_f = f_roll_20 + k_aero_20 * (v_ms * v_ms)
        wind_f = f_roll_20 + k_aero_20 * (v_air * v_air) * (1.0 + yaw_pen)
        if base_f <= 1.0:
            return 1.0
        ratio = wind_f / base_f
        return round(max(0.84, min(1.32, ratio)), 3)

    def _trip_needs_weather_backfill(self, trip: dict[str, Any], force: bool = False) -> bool:
        if not isinstance(trip, dict):
            return False
        km = float(trip.get("km") or 0.0)
        ts_ms = int(trip.get("ts") or 0)
        if km < 0.4 or ts_ms <= 0:
            return False
        if force:
            return True
        if _safe_float(trip.get("ambientTempC")) is None:
            return True
        if _safe_float(trip.get("windSpeedKmh")) is None:
            return True
        return False

    def _count_trips_missing_weather(self) -> int:
        cnt = 0
        for t in self.storage.trips:
            legs = t.get("legs")
            if isinstance(legs, list) and len(legs) >= 2:
                if any(self._trip_needs_weather_backfill(lg) for lg in legs if isinstance(lg, dict)):
                    cnt += 1
            elif self._trip_needs_weather_backfill(t):
                cnt += 1
        return cnt

    def _get_trip_weather_coords(self, trip: dict[str, Any]) -> tuple[float, float] | None:
        track = trip.get("track") if isinstance(trip.get("track"), list) else []
        pts = [
            p for p in track
            if isinstance(p, (list, tuple)) and len(p) >= 2 and _safe_float(p[0]) is not None and _safe_float(p[1]) is not None
        ]
        if pts:
            mid = pts[len(pts) // 2]
            return (float(mid[0]), float(mid[1]))
        h_lat = _safe_float(getattr(self.hass.config, "latitude", None))
        h_lon = _safe_float(getattr(self.hass.config, "longitude", None))
        if h_lat is not None and h_lon is not None:
            return (float(h_lat), float(h_lon))
        return None

    async def _async_fetch_open_meteo_hourly(
        self,
        lat: float,
        lon: float,
        start_date: str,
        end_date: str,
    ) -> dict[str, dict[str, Any]]:
        """Fetch hourly temp, rain, snow, weather_code & wind (UTC) for [start_date, end_date] via Open-Meteo Archive + Forecast."""
        now_utc = dt_util.utcnow()
        today_str = now_utc.strftime("%Y-%m-%d")
        cutoff_str = (now_utc - timedelta(days=5)).strftime("%Y-%m-%d")
        eff_end = min(end_date, today_str)
        if start_date > eff_end:
            return {}

        hourly_fields = "temperature_2m,precipitation,rain,snowfall,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m"
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }

        merged: dict[str, dict[str, Any]] = {}

        async def _query(base_url: str, d_from: str, d_to: str) -> None:
            if d_from > d_to:
                return
            url = (
                f"{base_url}?latitude={lat:.4f}&longitude={lon:.4f}"
                f"&start_date={d_from}&end_date={d_to}"
                f"&hourly={hourly_fields}&wind_speed_unit=kmh&timezone=UTC"
            )
            try:
                session = async_get_clientsession(self.hass)
                async with session.get(url, headers=headers, timeout=14) as resp:
                    if resp.status != 200:
                        return
                    data = await resp.json()
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): Open-Meteo hourly fetch (%s %s..%s) failed: %s", self.vehicle_name, base_url, d_from, d_to, err)
                return

            hr = data.get("hourly") if isinstance(data, dict) else None
            if not isinstance(hr, dict):
                return
            times = hr.get("time") or []
            temps = hr.get("temperature_2m") or []
            precs = hr.get("precipitation") or []
            rains = hr.get("rain") or []
            snows = hr.get("snowfall") or []
            codes = hr.get("weather_code") or []
            wspds = hr.get("wind_speed_10m") or []
            wdirs = hr.get("wind_direction_10m") or []
            wgsts = hr.get("wind_gusts_10m") or []

            for idx, t_str in enumerate(times):
                if not isinstance(t_str, str) or len(t_str) < 13:
                    continue
                t_val = _safe_float(temps[idx]) if idx < len(temps) else None
                if t_val is None:
                    continue
                merged[t_str[:16]] = {
                    "temp_c": round(t_val, 1),
                    "precip_mm": round(max(0.0, _safe_float(precs[idx]) or 0.0), 2) if idx < len(precs) else 0.0,
                    "rain_mm": round(max(0.0, _safe_float(rains[idx]) or 0.0), 2) if idx < len(rains) else 0.0,
                    "snow_cm": round(max(0.0, _safe_float(snows[idx]) or 0.0), 2) if idx < len(snows) else 0.0,
                    "weather_code": int(_safe_float(codes[idx]) or 0) if idx < len(codes) else 0,
                    "wind_speed_kmh": round(_safe_float(wspds[idx]), 1) if (idx < len(wspds) and _safe_float(wspds[idx]) is not None) else None,
                    "wind_dir_deg": round(_safe_float(wdirs[idx]), 0) if (idx < len(wdirs) and _safe_float(wdirs[idx]) is not None) else None,
                    "wind_gusts_kmh": round(_safe_float(wgsts[idx]), 1) if (idx < len(wgsts) and _safe_float(wgsts[idx]) is not None) else None,
                }

        # Older slice -> Archive API; Recent 5-day slice -> Forecast API (up to 92 days supported)
        if start_date <= cutoff_str:
            await _query(OPEN_METEO_ARCHIVE_URL, start_date, min(eff_end, cutoff_str))
        if eff_end > cutoff_str:
            recent_start = max(start_date, (now_utc - timedelta(days=5)).strftime("%Y-%m-%d"))
            await _query(OPEN_METEO_WEATHER_URL, recent_start, eff_end)
        # Fallback: if archive returned gaps for recent 90 days, fill via forecast endpoint
        min_fc = (now_utc - timedelta(days=90)).strftime("%Y-%m-%d")
        if not merged and eff_end >= min_fc:
            await _query(OPEN_METEO_WEATHER_URL, max(start_date, min_fc), eff_end)
        return merged

    def _apply_weather_sample_to_trip(
        self,
        trip: dict[str, Any],
        sample: dict[str, Any],
        prev_sample: dict[str, Any] | None = None,
        source: str = "open_meteo_history",
    ) -> bool:
        """Apply an hourly/live weather sample (temp, rain, snow, wind & directional headwind) to a trip dict."""
        if not isinstance(sample, dict) or _safe_float(sample.get("temp_c")) is None:
            return False
        # Preserve native vehicle sensor temperature if already recorded; still fill wind/rain/snow!
        if str(trip.get("weatherSource") or "") != "vehicle_sensor" or _safe_float(trip.get("ambientTempC")) is None:
            trip["ambientTempC"] = round(float(sample["temp_c"]), 1)
            trip["weatherSource"] = source
        precip_mm = round(max(0.0, float(sample.get("precip_mm") or 0.0)), 2)
        rain_mm = round(max(0.0, float(sample.get("rain_mm") or 0.0)), 2)
        snow_cm = round(max(0.0, float(sample.get("snow_cm") or 0.0)), 2)
        prev_p = round(max(0.0, float(prev_sample.get("precip_mm") or 0.0)), 2) if isinstance(prev_sample, dict) else 0.0
        wcode = int(sample.get("weather_code") or 0)

        trip["precipMm"] = precip_mm
        trip["rainMm"] = rain_mm
        trip["snowCm"] = snow_cm
        if prev_p > 0.0:
            trip["prevPrecipMm"] = prev_p
        trip["weatherCode"] = wcode
        trip["isWet"] = bool(precip_mm > 0.1 or rain_mm > 0.1 or snow_cm > 0.02 or prev_p >= 0.4 or wcode >= 51)
        _, p_type = self._classify_precip_factor(trip)
        trip["precipType"] = p_type

        wspd = _safe_float(sample.get("wind_speed_kmh"))
        wdir = _safe_float(sample.get("wind_dir_deg"))
        wgst = _safe_float(sample.get("wind_gusts_kmh"))
        if wspd is not None:
            trip["windSpeedKmh"] = round(wspd, 1)
        if wdir is not None:
            trip["windDirDeg"] = round(wdir, 0)
        if wgst is not None:
            trip["windGustsKmh"] = round(wgst, 1)

        hw, cw = self._compute_trip_wind_components(
            trip.get("track"),
            wspd,
            wdir,
            trip.get("roadClassBreakdown"),
        )
        if hw is not None:
            trip["headwindKmh"] = hw
        if cw is not None:
            trip["crosswindKmh"] = cw
        trip["weatherBackfilled"] = True
        return True

    async def async_backfill_trip_weather(self, force: bool = False) -> dict[str, Any]:
        """Retroactively fetch hourly Open-Meteo weather (temp, wind, rain, snow) for stored trips grouped by ~10km grid."""
        if self._weather_backfill_running:
            return {"updated": 0, "skipped": True, "reason": "already_running"}
        self._weather_backfill_running = True
        updated = 0
        checked = 0
        try:
            # Collect all flat trip/leg references needing weather
            targets: list[tuple[dict[str, Any], float, float, float]] = []
            for t in self.storage.trips:
                legs = t.get("legs")
                items = [lg for lg in legs if isinstance(lg, dict)] if (isinstance(legs, list) and len(legs) >= 2) else [t]
                for it in items:
                    if not self._trip_needs_weather_backfill(it, force=force):
                        continue
                    coords = self._get_trip_weather_coords(it) or self._get_trip_weather_coords(t)
                    ts_s = float(it.get("ts") or t.get("ts") or 0) / 1000.0
                    dur_s = max(60.0, float(it.get("duration") or 10.0) * 60.0)
                    if coords and ts_s > 0:
                        targets.append((it, coords[0], coords[1], ts_s + dur_s * 0.5))

            checked = len(targets)
            if not targets:
                return {"updated": 0, "checked": 0}

            # Group by ~10 km grid cell (0.1° lat/lon) + split into <= 30-day date chunks to minimize API calls
            groups: dict[tuple[float, float], list[tuple[dict[str, Any], float]]] = {}
            for it, lat, lon, mid_ts in targets:
                gk = (round(lat * 10.0) / 10.0, round(lon * 10.0) / 10.0)
                groups.setdefault(gk, []).append((it, mid_ts))

            req_count = 0
            for (g_lat, g_lon), items_g in groups.items():
                items_g.sort(key=lambda x: x[1])
                chunks: list[list[tuple[dict[str, Any], float]]] = []
                cur_chunk: list[tuple[dict[str, Any], float]] = []
                chunk_start_ts = 0.0
                for pair in items_g:
                    if not cur_chunk or (pair[1] - chunk_start_ts) > 28 * 86400.0:
                        cur_chunk = [pair]
                        chunk_start_ts = pair[1]
                        chunks.append(cur_chunk)
                    else:
                        cur_chunk.append(pair)

                for chunk in chunks:
                    if req_count >= 25:
                        break
                    min_dt = dt_util.utc_from_timestamp(chunk[0][1] - 3600.0)
                    max_dt = dt_util.utc_from_timestamp(chunk[-1][1] + 3600.0)
                    d_from = min_dt.strftime("%Y-%m-%d")
                    d_to = max_dt.strftime("%Y-%m-%d")
                    hourly = await self._async_fetch_open_meteo_hourly(g_lat, g_lon, d_from, d_to)
                    req_count += 1
                    if hourly:
                        for it, mid_ts in chunk:
                            h_dt = dt_util.utc_from_timestamp(mid_ts)
                            # Round to nearest UTC hour
                            if h_dt.minute >= 30:
                                h_dt = h_dt + timedelta(hours=1)
                            h_dt = h_dt.replace(minute=0, second=0, microsecond=0)
                            h_key = h_dt.strftime("%Y-%m-%dT%H:00")
                            prev_key = (h_dt - timedelta(hours=1)).strftime("%Y-%m-%dT%H:00")
                            samp = hourly.get(h_key) or hourly.get(prev_key)
                            if samp and self._apply_weather_sample_to_trip(it, samp, hourly.get(prev_key)):
                                updated += 1
                    await asyncio.sleep(0.25)

            # Propagate leg weather summary to parent merged trips
            if updated > 0:
                for t in self.storage.trips:
                    legs = t.get("legs")
                    if isinstance(legs, list) and len(legs) >= 2:
                        self._aggregate_leg_weather_onto_parent(t, legs)
                self._recompute_all_efficiency_scores()
                await self.storage.async_save()
                self.notify_listeners()

            return {"updated": updated, "checked": checked, "remaining": self._count_trips_missing_weather()}
        finally:
            self._weather_backfill_running = False

    def _aggregate_leg_weather_onto_parent(self, parent: dict[str, Any], legs: list[dict[str, Any]]) -> None:
        valid_legs = [lg for lg in legs if isinstance(lg, dict)]
        temps = [_safe_float(lg.get("ambientTempC")) for lg in valid_legs if _safe_float(lg.get("ambientTempC")) is not None]
        if temps:
            parent["ambientTempC"] = round(sum(temps) / len(temps), 1)
        parent["isWet"] = any(bool(lg.get("isWet")) for lg in valid_legs)
        hws = [(float(lg.get("headwindKmh")), max(0.5, float(lg.get("km") or 1.0))) for lg in valid_legs if _safe_float(lg.get("headwindKmh")) is not None]
        if hws:
            tot_w = sum(w for _, w in hws)
            parent["headwindKmh"] = round(sum(v * w for v, w in hws) / tot_w, 1)
        wspds = [_safe_float(lg.get("windSpeedKmh")) for lg in valid_legs if _safe_float(lg.get("windSpeedKmh")) is not None]
        if wspds:
            parent["windSpeedKmh"] = round(sum(wspds) / len(wspds), 1)
        p_rank = {"dry": 0, "damp": 1, "rain": 2, "heavy_rain": 3, "snow": 4, "heavy_snow": 5}
        best_pt = "dry"
        for lg in valid_legs:
            pt = str(lg.get("precipType") or ("rain" if lg.get("isWet") else "dry"))
            if p_rank.get(pt, 0) > p_rank.get(best_pt, 0):
                best_pt = pt
        parent["precipType"] = best_pt
        parent["precipMm"] = round(max((float(lg.get("precipMm") or 0.0) for lg in valid_legs), default=0.0), 2)
        parent["snowCm"] = round(max((float(lg.get("snowCm") or 0.0) for lg in valid_legs), default=0.0), 2)

    async def _async_startup_weather_backfill(self) -> None:
        try:
            await asyncio.sleep(4.5)
            res = await self.async_backfill_trip_weather(force=False)
            if res.get("updated"):
                _LOGGER.info("EV Cockpit (%s): backfilled historical weather for %d trips", self.vehicle_name, res["updated"])
        except asyncio.CancelledError:
            return
        except Exception:
            _LOGGER.debug("EV Cockpit (%s): startup weather backfill skipped", self.vehicle_name, exc_info=True)

    def _get_effective_dc_avg_10_80_kw(self) -> float:
        """Return effective 10-80% DC average charging power (learned history -> catalog profile -> config)."""
        dc_avgs: list[float] = []
        for chg in self.storage.charges:
            if str(chg.get("type") or "").upper() != "DC":
                continue
            kwh = float(chg.get("kwh") or 0.0)
            avg_kw = float(chg.get("avgKw") or 0.0)
            s0 = _safe_float(chg.get("socStart"))
            s1 = _safe_float(chg.get("socEnd"))
            if kwh >= 15.0 and 30.0 <= avg_kw <= 350.0:
                if s0 is None or s1 is None or (s0 <= 40.0 and s1 >= 65.0):
                    dc_avgs.append(avg_kw)
        if len(dc_avgs) >= 2:
            dc_avgs.sort()
            return round(dc_avgs[len(dc_avgs) // 2], 1)
        if self._vehicle_profile and _safe_float(self._vehicle_profile.get("dc_avg_10_80_kw")):
            return float(self._vehicle_profile["dc_avg_10_80_kw"])
        return max(25.0, float(self.dc_base_avg_kw or DEFAULT_DC_BASE_AVG_KW))

    def _speed_curve_cons_at_v(self, v_kmh: float) -> float:
        """Physics consumption curve c(v) anchored to rural (75 km/h), motorway (130 km/h), and quadratic aero drag above 130 km/h."""
        r_rural = float(self.ref_rural_kwh_100)
        r_mw130 = max(r_rural + 2.5, float(self.ref_motorway_kwh_100))
        v = max(30.0, min(210.0, float(v_kmh)))
        if v <= 130.0:
            a_low = max(4.0, (r_mw130 - r_rural) / 1.1275)
            c0_low = max(5.5, r_mw130 - a_low * 1.69)
            return c0_low + a_low * ((v / 100.0) ** 2)
        a_high = max((r_mw130 - r_rural) / 1.1275, 0.48 * r_mw130)
        return r_mw130 + a_high * (((v / 100.0) ** 2) - 1.69)

    def _compute_optimal_cruise_speed(self) -> tuple[int, int]:
        """Compute vehicle's time-optimal motorway cruise speed v_opt and penalty-free cap v_cap = max(130, v_opt)."""
        dc_kw = self._get_effective_dc_avg_10_80_kw()
        usable_leg_kwh = max(18.0, float(self.battery_capacity_kwh or 77.0) * 0.70)
        stop_overhead_h = 8.0 / 60.0

        best_v = 110
        best_t = float("inf")
        for v in range(95, 191):
            c = self._speed_curve_cons_at_v(float(v))
            drive_h = 100.0 / float(v)
            charge_h = (c / dc_kw) + (c / usable_leg_kwh) * stop_overhead_h
            tot_h = drive_h + charge_h
            if tot_h < best_t:
                best_t = tot_h
                best_v = v
        return (best_v, max(130, best_v))

    def _temp_efficiency_factor(self, temp_c: float | None) -> float:
        if temp_c is None:
            return 1.0
        if 15.0 <= temp_c <= 22.0:
            return 1.0
        if temp_c < 15.0:
            dt = 15.0 - max(-20.0, float(temp_c))
            rate = 0.0115 if self.vehicle_has_heat_pump else 0.0145
            return round(1.0 + rate * dt, 3)
        dt = min(45.0, float(temp_c)) - 22.0
        return round(1.0 + 0.005 * dt, 3)

    @staticmethod
    def _cold_start_overhead_kwh_100(km: float, temp_c: float | None) -> float:
        if temp_c is None or temp_c >= 12.0 or km <= 0.5:
            return 0.0
        warmup_kwh = min(1.2, max(0.0, (12.0 - float(temp_c)) * 0.045))
        return (warmup_kwh / float(km)) * 100.0

    @staticmethod
    def _sigmoid_efficiency_score(ratio: float, k: float = 5.5, anchor_score: float = 75.0) -> int:
        r0 = 1.0 + math.log((100.0 - anchor_score) / anchor_score) / (-k)
        val = 100.0 / (1.0 + math.exp(k * (float(ratio) - r0)))
        return max(1, min(100, int(round(val))))

    def _infer_trip_motorway_speed(self, trip: dict[str, Any], mw_share: float) -> float:
        """Determine motorway cruise speed (km/h) from phone kinematics, profile segments, or trip avg speed."""
        dm = trip.get("drivingMetrics") if isinstance(trip.get("drivingMetrics"), dict) else {}
        mw_dm = _safe_float(dm.get("motorwayAvgSpeedKmh"))
        if mw_dm is not None and 90.0 <= mw_dm <= 210.0:
            return mw_dm

        prof = trip.get("profile") if isinstance(trip.get("profile"), list) else []
        mw_spd_sum = 0.0
        mw_km_sum = 0.0
        prev_m = 0.0
        for sp in prof:
            if not isinstance(sp, dict):
                continue
            mk = _safe_float(sp.get("kmMark"))
            spd = _safe_float(sp.get("speedKmh"))
            if mk is not None and mk > prev_m + 0.05:
                dkm = mk - prev_m
                if spd is not None and spd >= 98.0:
                    mw_spd_sum += spd * dkm
                    mw_km_sum += dkm
                prev_m = mk
        if mw_km_sum >= 1.0:
            return round(mw_spd_sum / mw_km_sum, 1)

        avg_spd = _safe_float(trip.get("avgSpeedKmh"))
        if avg_spd is not None and avg_spd >= 95.0 and mw_share >= 0.35:
            return round(min(185.0, avg_spd * 1.08), 1)
        return 130.0

    def _get_effective_price_per_kwh(self, trip: dict[str, Any] | None = None) -> float:
        """Return best electricity price per kWh for savings calculations (trip battery ledger -> charges avg -> config)."""
        if isinstance(trip, dict):
            bp = _safe_float(trip.get("batteryPricePerKwh"))
            if bp is not None and 0.05 <= bp <= 2.5:
                return float(bp)
        if self._current_battery_price_eur_kwh and 0.05 <= self._current_battery_price_eur_kwh <= 2.5:
            return float(self._current_battery_price_eur_kwh)
        tot_kwh = sum(float(c.get("kwh") or 0.0) for c in self.storage.charges)
        tot_cost = sum(float(c.get("cost") or 0.0) for c in self.storage.charges)
        if tot_kwh > 1.0 and tot_cost > 0.0:
            return round(tot_cost / tot_kwh, 4)
        return max(0.05, float(self.avg_price_per_kwh or DEFAULT_AVG_PRICE))

    def _fit_segment_physics_params(self) -> tuple[float, float]:
        """Fit rolling resistance force F_roll_20 (N) and aero factor k_aero_20 (N/(m/s)^2) from vehicle 20 °C refs."""
        r_rural = float(self.ref_rural_kwh_100)
        r_mw130 = max(r_rural + 2.5, float(self.ref_motorway_kwh_100))
        eta_drive = 0.88
        p_aux_20_kw = 0.45

        e_trac_75 = max(4.0, r_rural - (p_aux_20_kw * 100.0 / 75.0))
        e_trac_130 = max(e_trac_75 + 2.0, r_mw130 - (p_aux_20_kw * 100.0 / 130.0))
        f_75 = e_trac_75 * eta_drive * 36.0
        f_130 = e_trac_130 * eta_drive * 36.0

        v1 = 75.0 / 3.6
        v2 = 130.0 / 3.6
        k_aero_20 = max(0.18, (f_130 - f_75) / max(1.0, (v2 * v2 - v1 * v1)))
        f_roll_20 = max(120.0, f_75 - k_aero_20 * (v1 * v1))
        return (f_roll_20, k_aero_20)

    def _estimate_aux_power_watts(self, temp_c: float | None) -> float:
        """Estimate cabin HVAC + onboard electronics auxiliary draw (W) for segment duration physics."""
        base_w = 450.0
        if temp_c is None or 15.0 <= temp_c <= 22.0:
            return base_w
        if temp_c < 15.0:
            dt = 15.0 - max(-20.0, float(temp_c))
            slope = 80.0 if self.vehicle_has_heat_pump else 120.0
            cap_w = 3000.0 if self.vehicle_has_heat_pump else 4200.0
            return min(cap_w, base_w + dt * slope)
        dt = min(45.0, float(temp_c)) - 22.0
        return min(2200.0, base_w + dt * 55.0)

    def _simulate_speed_cap_what_if(
        self,
        items: list[dict[str, Any]],
        *,
        cap_kmh: float = 120.0,
        winter_penalty_pct: float | None = None,
        v_cap: int = 130,
        is_long_trip: bool = False,
        has_dc_stop: bool = False,
        total_trip_km: float | None = None,
        price_per_kwh: float | None = None,
    ) -> dict[str, Any] | None:
        """Segment-by-segment what-if simulation: ONLY segments > cap_kmh are slowed to cap_kmh.

        Includes per-segment elevation (drive 0.88 vs regen 0.70), headwind/tailwind, air density,
        graduated rain/snow & winter tire rolling resistance, HVAC auxiliary power, and DC charge time.
        """
        f_roll_20, k_aero_20 = self._fit_segment_physics_params()
        mass_kg = max(900.0, min(4000.0, float(self.vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG)))
        g_acc = 9.81
        eta_drive = 0.88
        eta_regen = 0.70
        eff_wt_pct = float(self.winter_tire_penalty_pct if winter_penalty_pct is None else winter_penalty_pct)
        v_cap_ms = max(10.0, float(cap_kmh) / 3.6)

        fast_km = 0.0
        fast_spd_km = 0.0
        saved_kwh = 0.0
        extra_drive_sec = 0.0
        seg_count_fast = 0
        used_elevation = False
        sum_km = 0.0

        for it in items:
            if not isinstance(it, dict):
                continue
            it_km = max(0.0, float(it.get("km") or 0.0))
            sum_km += it_km
            prof = it.get("profile") if isinstance(it.get("profile"), list) else []
            elev_prof = it.get("elevationProfile") if isinstance(it.get("elevationProfile"), list) and len(it["elevationProfile"]) >= 2 else None
            temp_c = _safe_float(it.get("ambientTempC"))
            rho_fac = 1.0
            if temp_c is not None:
                rho_fac = max(0.90, min(1.15, 293.15 / (273.15 + max(-30.0, min(50.0, float(temp_c))))))

            f_tire = (1.0 + max(0.0, eff_wt_pct) / 100.0) if bool(it.get("winterTires")) else 1.0
            f_precip, _ = self._classify_precip_factor(it)
            f_roll = f_roll_20 * f_tire * f_precip
            k_aero = k_aero_20 * rho_fac
            hw_ms = max(-20.0, min(25.0, float(_safe_float(it.get("headwindKmh")) or 0.0) / 3.6))
            p_aux_w = self._estimate_aux_power_watts(temp_c)

            it_fast_segs = 0
            if len(prof) >= 2 and it_km >= 0.5:
                prev_km = 0.0
                for idx, sp in enumerate(prof):
                    if not isinstance(sp, dict):
                        continue
                    mk = _safe_float(sp.get("kmMark"))
                    spd = _safe_float(sp.get("speedKmh"))
                    if idx == 0 and (mk is None or mk <= 0.05):
                        prev_km = max(0.0, float(mk or 0.0))
                        continue
                    if mk is None or mk <= prev_km + 0.05:
                        continue
                    dkm = mk - prev_km
                    km_a = prev_km
                    km_b = mk
                    prev_km = mk

                    if spd is None or spd <= cap_kmh:
                        continue

                    eff_spd = min(200.0, float(spd))
                    v_real_ms = eff_spd / 3.6
                    d_m = dkm * 1000.0

                    dh_m = 0.0
                    if elev_prof is not None:
                        alt_a = self._interp_elevation_at_km(elev_prof, km_a, it_km)
                        alt_b = self._interp_elevation_at_km(elev_prof, km_b, it_km)
                        if alt_a is not None and alt_b is not None:
                            dh_m = alt_b - alt_a
                            used_elevation = True

                    def _seg_bat_kwh(v_ms: float) -> float:
                        v_air = max(0.0, v_ms + hw_ms)
                        e_rad_j = (k_aero * v_air * v_air + f_roll) * d_m + mass_kg * g_acc * dh_m
                        if e_rad_j >= 0.0:
                            e_trac_j = e_rad_j / eta_drive
                        else:
                            e_trac_j = e_rad_j * eta_regen
                        e_aux_j = p_aux_w * (d_m / v_ms)
                        return (e_trac_j + e_aux_j) / 3_600_000.0

                    e_real = _seg_bat_kwh(v_real_ms)
                    e_cap = _seg_bat_kwh(v_cap_ms)
                    saved_kwh += (e_real - e_cap)
                    extra_drive_sec += (d_m / v_cap_ms) - (d_m / v_real_ms)
                    fast_km += dkm
                    fast_spd_km += eff_spd * dkm
                    seg_count_fast += 1
                    it_fast_segs += 1

            if it_fast_segs == 0 and abs(cap_kmh - 120.0) < 0.5:
                dm = it.get("drivingMetrics") if isinstance(it.get("drivingMetrics"), dict) else None
                if dm:
                    f120_km = _safe_float(dm.get("fast120Km")) or 0.0
                    f120_spd = _safe_float(dm.get("fast120AvgSpeedKmh")) or 0.0
                    if f120_km >= 0.8 and f120_spd > 120.5:
                        d_m = f120_km * 1000.0
                        v_real_ms = min(200.0, f120_spd) / 3.6
                        v_air_r = max(0.0, v_real_ms + hw_ms)
                        v_air_c = max(0.0, v_cap_ms + hw_ms)
                        real_sec = _safe_float(dm.get("fast120Sec")) or (d_m / v_real_ms)
                        cap_sec = d_m / v_cap_ms
                        delta_aero_j = (k_aero * max(0.0, v_air_r * v_air_r - v_air_c * v_air_c) * d_m) / eta_drive
                        delta_aux_j = p_aux_w * max(0.0, cap_sec - real_sec)
                        saved_kwh += (delta_aero_j - delta_aux_j) / 3_600_000.0
                        extra_drive_sec += max(0.0, cap_sec - real_sec)
                        fast_km += f120_km
                        fast_spd_km += f120_spd * f120_km
                        seg_count_fast += 1

        if fast_km < 0.8 or seg_count_fast == 0:
            return None

        eff_total_km = float(total_trip_km) if total_trip_km is not None else sum_km
        fast_avg_spd = round(fast_spd_km / fast_km, 1)
        eff_price = float(price_per_kwh) if (price_per_kwh is not None and price_per_kwh > 0.0) else self._get_effective_price_per_kwh(items[0] if items else None)
        saved_kwh_r = round(saved_kwh, 2)
        saved_cost_r = round(max(0.0, saved_kwh) * eff_price, 2)
        extra_drive_min = round(extra_drive_sec / 60.0, 1)

        dc_kw = self._get_effective_dc_avg_10_80_kw()
        dc_relevant = bool(is_long_trip or has_dc_stop or eff_total_km >= 100.0 or fast_km >= 35.0)
        dc_charge_saved_min = round((max(0.0, saved_kwh) / max(25.0, dc_kw)) * 60.0, 1)
        net_time_diff_min = round(extra_drive_min - (dc_charge_saved_min if dc_relevant else 0.0), 1)

        time_efficient_fast = bool(
            dc_relevant
            and fast_avg_spd <= float(v_cap) + 3.0
            and net_time_diff_min >= 2.0
            and extra_drive_min > dc_charge_saved_min * 1.30
        )

        return {
            "capKmh": int(round(cap_kmh)),
            "fastKm": round(fast_km, 1),
            "fastAvgSpeedKmh": fast_avg_spd,
            "fastSegments": seg_count_fast,
            "savedKwh": saved_kwh_r,
            "savedCost": saved_cost_r,
            "pricePerKwh": round(eff_price, 4),
            "extraDriveMin": extra_drive_min,
            "dcChargeSavedMin": dc_charge_saved_min,
            "dcAvgKw": round(dc_kw, 1),
            "dcRelevant": dc_relevant,
            "netTimeDiffMin": net_time_diff_min,
            "timeEfficientFast": time_efficient_fast,
            "usedElevation": used_elevation,
        }

    def _build_trip_suggestions(
        self,
        what_if: dict[str, Any] | None,
        *,
        final_score: int | None,
        km: float,
        kwh: float,
        price_per_kwh: float,
        driving_metrics: dict[str, Any] | None = None,
        v_cap: int = 130,
        actual_adj_cons: float | None = None,
        expected_cons: float | None = None,
        max_speed_kmh: float | None = None,
        has_temp: bool = True,
    ) -> list[dict[str, Any]]:
        """Build actionable, quantified improvement tips & what-if insights (kWh, cost & travel-time impact)."""
        tips: list[dict[str, Any]] = []
        sym = self.currency_symbol
        speed_saved_kwh = 0.0

        if isinstance(what_if, dict) and float(what_if.get("fastKm") or 0.0) >= 0.8 and float(what_if.get("savedKwh") or 0.0) >= 0.12:
            cap_v = int(what_if["capKmh"])
            f_km = float(what_if["fastKm"])
            f_spd = float(what_if["fastAvgSpeedKmh"])
            s_kwh = float(what_if["savedKwh"])
            s_cost = float(what_if["savedCost"])
            d_min = float(what_if["extraDriveMin"])
            c_min = float(what_if["dcChargeSavedMin"])
            n_min = float(what_if["netTimeDiffMin"])
            dc_rel = bool(what_if["dcRelevant"])
            speed_saved_kwh = s_kwh

            f_km_str = f"{f_km:.0f}" if f_km >= 10.0 else f"{f_km:.1f}"
            d_min_str = f"{d_min:.0f}" if d_min >= 2.0 else f"{d_min:.1f}"

            if what_if.get("timeEfficientFast"):
                tips.append(
                    {
                        "kind": "time_balance",
                        "savedKwh": s_kwh,
                        "savedCost": s_cost,
                        "extraDriveMin": d_min,
                        "netTimeDiffMin": n_min,
                        "fastKm": f_km,
                        "fastAvgSpeedKmh": f_spd,
                        "capKmh": cap_v,
                        "titleDe": f"Reisezeit-Balance (Segmente > {cap_v} km/h)",
                        "titleEn": f"Travel-time balance (segments > {cap_v} km/h)",
                        "detailDe": (
                            f"Auf {f_km_str} km mit Ø {f_spd:.0f} km/h verbrauchtest du ~{s_kwh:.2f} kWh "
                            f"({s_cost:.2f} {sym}) mehr als bei max. {cap_v} km/h – spart inkl. DC-Nachladen "
                            f"aber ~{n_min:.0f} Min netto (Fahrzeit -{d_min_str} Min, Laden +{c_min:.0f} Min)."
                        ),
                        "detailEn": (
                            f"Over {f_km_str} km at avg {f_spd:.0f} km/h you used ~{s_kwh:.2f} kWh "
                            f"({s_cost:.2f} {sym}) more than capping at {cap_v} km/h, but saved "
                            f"~{n_min:.0f} min net incl. DC charging (-{d_min_str} min driving, +{c_min:.0f} min charging)."
                        ),
                    }
                )
            else:
                dc_note_de = (
                    f" (inkl. DC-Ladezeit netto +{max(0.0, n_min):.0f} Min)"
                    if dc_rel and c_min >= 0.8
                    else ""
                )
                dc_note_en = (
                    f" (net +{max(0.0, n_min):.0f} min incl. DC charging)"
                    if dc_rel and c_min >= 0.8
                    else ""
                )
                over_vopt_de = f" · über Optimal-Tempo {v_cap} km/h" if f_spd > float(v_cap) + 2.0 else ""
                over_vopt_en = f" · above optimal {v_cap} km/h" if f_spd > float(v_cap) + 2.0 else ""
                tips.append(
                    {
                        "kind": "speed_cap",
                        "savedKwh": s_kwh,
                        "savedCost": s_cost,
                        "extraDriveMin": d_min,
                        "netTimeDiffMin": n_min,
                        "fastKm": f_km,
                        "fastAvgSpeedKmh": f_spd,
                        "capKmh": cap_v,
                        "titleDe": f"Was-wäre-wenn: Segmente > {cap_v} km/h{over_vopt_de}",
                        "titleEn": f"What-if: segments > {cap_v} km/h{over_vopt_en}",
                        "detailDe": (
                            f"{f_km_str} km mit Ø {f_spd:.0f} km/h auf max. {cap_v} km/h gedeckelt: "
                            f"spart ~{s_kwh:.2f} kWh ({s_cost:.2f} {sym}) bei +{d_min_str} Min Fahrzeit{dc_note_de}."
                        ),
                        "detailEn": (
                            f"Capping {f_km_str} km (avg {f_spd:.0f} km/h) to {cap_v} km/h saves "
                            f"~{s_kwh:.2f} kWh ({s_cost:.2f} {sym}) and adds +{d_min_str} min driving{dc_note_en}."
                        ),
                    }
                )
        elif final_score is not None and max_speed_kmh is not None and max_speed_kmh > 120.5:
            tips.append(
                {
                    "kind": "speed_ok",
                    "savedKwh": 0.0,
                    "savedCost": 0.0,
                    "extraDriveMin": 0.0,
                    "titleDe": f"Was-wäre-wenn (> 120 km/h): Kurzspitze {max_speed_kmh:.0f} km/h",
                    "titleEn": f"What-if (> 120 km/h): brief peak {max_speed_kmh:.0f} km/h",
                    "detailDe": (
                        f"Nur kurze Spitze bis {max_speed_kmh:.0f} km/h, aber keine längeren Abschnitte > 120 km/h im Fahrtprofil "
                        f"– ein 120-km/h-Limit hätte auf dieser Strecke kaum Energie gespart."
                    ),
                    "detailEn": (
                        f"Only a brief peak of {max_speed_kmh:.0f} km/h with no sustained > 120 km/h segments "
                        f"— a 120 km/h cap would have saved negligible energy here."
                    ),
                }
            )

        if isinstance(driving_metrics, dict) and km >= 10.0 and kwh > 0.5:
            harsh_r = float(driving_metrics.get("harshRatio") or 0.0)
            avg_dv = float(driving_metrics.get("smoothnessAvgDv") or 0.0)
            if harsh_r >= 0.07 or avg_dv >= 6.8:
                save_frac = min(0.08, max(0.03, harsh_r * 0.35 + max(0.0, avg_dv - 5.5) * 0.006))
                est_kwh = round(kwh * save_frac, 2)
                est_cost = round(est_kwh * price_per_kwh, 2)
                if est_kwh >= 0.15:
                    tips.append(
                        {
                            "kind": "smoothness",
                            "savedKwh": est_kwh,
                            "savedCost": est_cost,
                            "extraDriveMin": 0.0,
                            "titleDe": "Gleichmäßiger beschleunigen & mehr ausrollen",
                            "titleEn": "Smoother acceleration & more coasting",
                            "detailDe": (
                                f"Vorausschauenderes Rollen und Rekuperieren spart geschätzt ~{est_kwh:.2f} kWh "
                                f"({est_cost:.2f} {sym}) – ganz ohne Zeitverlust (+0 Min)."
                            ),
                            "detailEn": (
                                f"Anticipatory coasting/regen could save ~{est_kwh:.2f} kWh "
                                f"({est_cost:.2f} {sym}) with zero extra travel time (+0 min)."
                            ),
                        }
                    )

        if (
            final_score is not None
            and actual_adj_cons is not None
            and expected_cons is not None
            and expected_cons > 1.0
            and actual_adj_cons > expected_cons * 1.03
            and km >= 5.0
        ):
            excess_kwh = round(((actual_adj_cons - expected_cons) * km) / 100.0, 2)
            excess_cost = round(excess_kwh * price_per_kwh, 2)
            diff_pct = int(round(((actual_adj_cons / expected_cons) - 1.0) * 100.0))
            if excess_kwh >= 0.15 and speed_saved_kwh < excess_kwh * 0.65:
                no_temp_de = (
                    " (Tipp: Wetterdaten per „Wetter nachladen“ rückwirkend abrufen, falls Temperatur/Wind noch fehlen.)"
                    if not has_temp
                    else ""
                )
                no_temp_en = (
                    " (Tip: fetch historical weather to factor in temp, wind & rain.)"
                    if not has_temp
                    else ""
                )
                sprint_de = (
                    f"kurze Tempospitzen (bis {max_speed_kmh:.0f} km/h) vermeiden, "
                    if (max_speed_kmh is not None and max_speed_kmh >= 115.0)
                    else ""
                )
                sprint_en = (
                    f"avoiding brief high-speed sprints (up to {max_speed_kmh:.0f} km/h), "
                    if (max_speed_kmh is not None and max_speed_kmh >= 115.0)
                    else ""
                )
                tips.append(
                    {
                        "kind": "consumption_gap",
                        "savedKwh": excess_kwh,
                        "savedCost": excess_cost,
                        "extraDriveMin": 0.0,
                        "titleDe": f"Einsparpotenzial: +{diff_pct} % über Soll-Verbrauch",
                        "titleEn": f"Savings potential: +{diff_pct}% above expected",
                        "detailDe": (
                            f"Mit Soll-Verbrauch ({expected_cons:.1f} kWh/100 km) hättest du ~{excess_kwh:.2f} kWh "
                            f"({excess_cost:.2f} {sym}) gespart – ohne Zeitverlust (+0 Min), z. B. durch "
                            f"{sprint_de}sanfteres Beschleunigen, längeres Ausrollen/Rekuperieren oder moderatere Heizung.{no_temp_de}"
                        ),
                        "detailEn": (
                            f"Reaching expected consumption ({expected_cons:.1f} kWh/100 km) would have saved "
                            f"~{excess_kwh:.2f} kWh ({excess_cost:.2f} {sym}) with +0 min delay, e.g. by "
                            f"{sprint_en}gentler acceleration, longer coasting/regen, or lower HVAC load.{no_temp_en}"
                        ),
                    }
                )

        if final_score is not None and not any(t.get("kind") in ("speed_cap", "consumption_gap", "smoothness") for t in tips):
            if final_score >= 85:
                tips.append(
                    {
                        "kind": "great_efficiency",
                        "savedKwh": 0.0,
                        "savedCost": 0.0,
                        "extraDriveMin": 0.0,
                        "titleDe": "Sehr effiziente Fahrweise",
                        "titleEn": "Very efficient driving",
                        "detailDe": "Kaum Einsparpotenzial – alle Segmente lagen im effizienten Bereich (≤ 120 km/h bzw. im Soll).",
                        "detailEn": "Minimal savings left — all segments were driven efficiently (≤ 120 km/h / on target).",
                    }
                )
            elif final_score >= 70 and km >= 10.0 and kwh > 0.5:
                eco_kwh = round(kwh * 0.05, 2)
                eco_cost = round(eco_kwh * price_per_kwh, 2)
                tips.append(
                    {
                        "kind": "great_efficiency",
                        "savedKwh": eco_kwh,
                        "savedCost": eco_cost,
                        "extraDriveMin": 0.0,
                        "titleDe": "Effizient im Soll (≤ 120 km/h)",
                        "titleEn": "On target (≤ 120 km/h)",
                        "detailDe": (
                            f"Kein Tempo-Einsparpotenzial > 120 km/h. Mit noch ruhigerem Ausrollen/Rekuperieren "
                            f"wären ca. ~{eco_kwh:.2f} kWh ({eco_cost:.2f} {sym}) zusätzlich drin (+0 Min)."
                        ),
                        "detailEn": (
                            f"No speed savings above 120 km/h. Extra-smooth coasting/regen could save "
                            f"another ~{eco_kwh:.2f} kWh ({eco_cost:.2f} {sym}) (+0 min)."
                        ),
                    }
                )

        return tips

    def _score_single_trip_or_leg(
        self,
        trip: dict[str, Any],
        *,
        apply_cold_start: bool = True,
        pre_dc_stop: bool = False,
        winter_penalty_pct: float | None = None,
        v_cap: int | None = None,
        v_opt: int | None = None,
    ) -> dict[str, Any]:
        """Compute fair, cross-brand 1-100 efficiency score incl. temp, wind, rain/snow, traffic-light quality & what-if tips."""
        km = max(0.0, float(trip.get("km") or 0.0))
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        raw_cons = _safe_float(trip.get("consumption"))
        adj_cons = _safe_float(trip.get("elevAdjustedCons"))
        eff_cons = adj_cons if (adj_cons is not None and 5.0 <= adj_cons <= 58.0) else raw_cons

        if v_opt is None or v_cap is None:
            v_opt, v_cap = self._compute_optimal_cruise_speed()

        rc = trip.get("roadClassBreakdown") if isinstance(trip.get("roadClassBreakdown"), dict) else self._estimate_road_class_breakdown(trip)
        u_km = max(0.0, float(rc.get("urban") or 0.0))
        r_km = max(0.0, float(rc.get("rural") or 0.0))
        m_km = max(0.0, float(rc.get("motorway") or 0.0))
        rc_tot = u_km + r_km + m_km
        if rc_tot > 0.05:
            w_u, w_r, w_m = u_km / rc_tot, r_km / rc_tot, m_km / rc_tot
        else:
            w_u, w_r, w_m = 0.35, 0.45, 0.20

        v_mw = self._infer_trip_motorway_speed(trip, w_m)
        if v_mw <= 130.0:
            ref_mw = float(self.ref_motorway_kwh_100)
            mw_zone = "eco_or_130"
        elif v_mw <= float(v_cap):
            ref_mw = self._speed_curve_cons_at_v(v_mw)
            mw_zone = "optimal_corridor"
        else:
            ref_mw = self._speed_curve_cons_at_v(float(v_cap))
            mw_zone = "above_v_opt"

        e_mix = (w_u * self.ref_urban_kwh_100) + (w_r * self.ref_rural_kwh_100) + (w_m * ref_mw)

        # Full weather physics: Temperature + Rain/Snow surface + Directional Wind (Headwind/Tailwind/Crosswind)
        temp_c = _safe_float(trip.get("ambientTempC"))
        f_temp = self._temp_efficiency_factor(temp_c)
        f_precip, precip_type = self._classify_precip_factor(trip)

        hw_kmh = _safe_float(trip.get("headwindKmh"))
        cw_kmh = _safe_float(trip.get("crosswindKmh"))
        wspd_kmh = _safe_float(trip.get("windSpeedKmh"))
        wdir_deg = _safe_float(trip.get("windDirDeg"))
        if hw_kmh is None and wspd_kmh is not None and wdir_deg is not None:
            hw_kmh, cw_kmh = self._compute_trip_wind_components(trip.get("track"), wspd_kmh, wdir_deg, rc)
        v_rep = _safe_float(trip.get("avgSpeedKmh")) or (w_u * 35.0 + w_r * 75.0 + w_m * min(130.0, v_mw))
        f_wind = self._wind_efficiency_factor(hw_kmh, cw_kmh, v_rep)

        is_winter_tire = bool(trip.get("winterTires"))
        eff_wt_pct = float(self.winter_tire_penalty_pct if winter_penalty_pct is None else winter_penalty_pct)
        f_tire = (1.0 + max(0.0, eff_wt_pct) / 100.0) if is_winter_tire else 1.0

        cold_start_add = self._cold_start_overhead_kwh_100(km, temp_c) if apply_cold_start else 0.0
        precond_add = 0.0
        if pre_dc_stop and temp_c is not None and temp_c < 8.0 and km >= 5.0:
            precond_kwh = min(1.2, max(0.0, (8.0 - temp_c) * 0.12))
            precond_add = (precond_kwh / km) * 100.0

        e_soll_no_tire = (e_mix * f_temp * f_precip * f_wind * self.score_calibration_factor) + cold_start_add + precond_add
        e_soll = (e_mix * f_temp * f_precip * f_wind * f_tire * self.score_calibration_factor) + cold_start_add + precond_add

        dm = trip.get("drivingMetrics") if isinstance(trip.get("drivingMetrics"), dict) else None
        style_score: int | None = None
        if dm and _safe_float(dm.get("styleScore")) is not None:
            style_score = max(1, min(100, int(round(float(dm["styleScore"])))))

        has_native_dec = bool(self.storage.settings.get("sub_soc_has_native_decimals"))
        s0_raw = _safe_float(trip.get("socStartRaw"))
        s1_raw = _safe_float(trip.get("socEndRaw"))
        if s0_raw is not None and abs(s0_raw - round(s0_raw)) > 0.02:
            has_native_dec = True
        if s1_raw is not None and abs(s1_raw - round(s1_raw)) > 0.02:
            has_native_dec = True

        soc_step_pct = 0.05 if has_native_dec else 0.50
        soc_unc_kwh_100 = round(((soc_step_pct / 100.0) * cap / max(0.5, km)) * 100.0, 1)

        raw_plausible = raw_cons is not None and 6.0 <= raw_cons <= 55.0 and km >= 0.4
        no_soc_drop = (
            not has_native_dec
            and s0_raw is not None
            and s1_raw is not None
            and s0_raw <= s1_raw
            and km >= 4.0
        )
        has_elev = adj_cons is not None
        has_temp = temp_c is not None
        has_good_road = bool(trip.get("mapMatched") or trip.get("roadSegments") or trip.get("gpsSource") == "phone_hybrid")

        confidence_reason = "ok"
        if not raw_plausible:
            confidence = "low"
            confidence_reason = "implausible_cons"
        elif no_soc_drop:
            confidence = "low"
            confidence_reason = "no_soc_drop"
        elif has_native_dec:
            if km >= 5.0 and (has_elev or has_good_road):
                confidence = "high"
                confidence_reason = "obd_high"
            elif km >= 3.0:
                confidence = "medium"
                confidence_reason = "obd_short"
            else:
                confidence = "low"
                confidence_reason = "too_short_obd"
        else:
            if km >= 45.0 and has_elev and (has_temp or has_good_road):
                confidence = "high"
                confidence_reason = "long_trip_high"
            elif km >= 45.0:
                confidence = "high" if has_elev else "medium"
                confidence_reason = "long_trip_high" if has_elev else "missing_elevation"
            elif km >= 20.0:
                confidence = "medium"
                confidence_reason = "medium_distance_no_obd"
            else:
                confidence = "low"
                confidence_reason = "too_short_no_obd"

        ratio: float | None = None
        ratio_no_tire: float | None = None
        eff_score: int | None = None
        if eff_cons is not None and e_soll > 1.0 and raw_plausible and not no_soc_drop:
            ratio = round(eff_cons / e_soll, 4)
            ratio_no_tire = round(eff_cons / max(1.0, e_soll_no_tire), 4)
            eff_score = self._sigmoid_efficiency_score(ratio)

        final_score: int | None = None
        score_mode = "none"
        if confidence in ("high", "medium") and eff_score is not None:
            if style_score is not None:
                final_score = max(1, min(100, int(round(0.70 * eff_score + 0.30 * style_score))))
                score_mode = "hybrid"
            else:
                final_score = eff_score
                score_mode = "efficiency"

        price_kwh = self._get_effective_price_per_kwh(trip)
        what_if = self._simulate_speed_cap_what_if(
            [trip],
            cap_kmh=120.0,
            winter_penalty_pct=eff_wt_pct,
            v_cap=v_cap,
            is_long_trip=bool(km >= 100.0 or pre_dc_stop),
            has_dc_stop=pre_dc_stop,
            total_trip_km=km,
            price_per_kwh=price_kwh,
        )
        trip_kwh = float(trip.get("kwh") or ((km * (eff_cons or e_soll)) / 100.0))
        suggestions = self._build_trip_suggestions(
            what_if,
            final_score=final_score,
            km=km,
            kwh=trip_kwh,
            price_per_kwh=price_kwh,
            driving_metrics=dm,
            v_cap=v_cap,
            actual_adj_cons=eff_cons,
            expected_cons=e_soll,
            max_speed_kmh=_safe_float(trip.get("maxSpeedKmh")),
            has_temp=has_temp,
        )

        return {
            "score": final_score,
            "efficiencyScore": eff_score,
            "styleScore": style_score,
            "scoreMode": score_mode,
            "confidence": confidence,
            "confidenceReason": confidence_reason,
            "socUncertaintyKwh100": soc_unc_kwh_100,
            "hasNativeDecimals": has_native_dec,
            "expectedCons": round(e_soll, 1),
            "expectedNoTireCons": round(e_soll_no_tire, 1),
            "actualAdjCons": round(eff_cons, 1) if eff_cons is not None else None,
            "ratio": ratio,
            "ratioNoTire": ratio_no_tire,
            "tempFactor": f_temp,
            "tireFactor": round(f_tire, 3),
            "wetFactor": round(f_precip, 3),
            "precipFactor": round(f_precip, 3),
            "precipType": precip_type,
            "windFactor": round(f_wind, 3),
            "headwindKmh": hw_kmh,
            "crosswindKmh": cw_kmh,
            "windSpeedKmh": wspd_kmh,
            "coldStartAdd": round(cold_start_add, 2),
            "precondAdd": round(precond_add, 2),
            "motorwaySpeedKmh": round(v_mw, 0),
            "motorwayZone": mw_zone,
            "vOptKmh": v_opt,
            "vCapKmh": v_cap,
            "hasTemp": has_temp,
            "hasElev": has_elev,
            "whatIf": what_if,
            "suggestions": suggestions,
        }

    def _compute_winter_tire_analysis(self) -> dict[str, Any]:
        """Compare temp-, wind-, rain-, elevation- & road-mix-adjusted consumption before vs. after tire swap."""
        fixed_pct = round(float(self.winter_tire_penalty_pct), 1)
        is_winter_now = bool(self.storage.settings.get("winter_tires", False))
        log = self.storage.settings.get("tire_change_log")
        if not isinstance(log, list):
            log = []

        samples: list[dict[str, Any]] = []
        for t in self.storage.trips:
            items = t.get("legs") if (isinstance(t.get("legs"), list) and len(t["legs"]) >= 2) else [t]
            for it in items:
                if not isinstance(it, dict):
                    continue
                km = float(it.get("km") or 0.0)
                r_nt = _safe_float(it.get("scoreRatioNoTire"))
                ts_ms = int(it.get("ts") or t.get("ts") or 0)
                if km >= 4.0 and r_nt is not None and 0.55 <= r_nt <= 1.70 and ts_ms > 0:
                    samples.append(
                        {
                            "ts": ts_ms / 1000.0,
                            "km": km,
                            "ratio_nt": r_nt,
                            "winter": bool(it.get("winterTires")),
                        }
                    )

        min_km_req = 150.0
        before_km = 0.0
        after_km = 0.0
        win_num = 0.0
        win_den = 0.0
        sum_num = 0.0
        sum_den = 0.0
        last_swap_date = ""
        comparison_scope = "all"

        if log:
            last_ev = log[-1] if isinstance(log[-1], dict) else {}
            swap_ts = float(last_ev.get("ts") or 0.0)
            last_swap_date = str(last_ev.get("date") or "")
            if swap_ts > 0.0:
                win_s = 45.0 * 86400.0
                for sp in samples:
                    dt = sp["ts"] - swap_ts
                    if -win_s <= dt < 0.0:
                        before_km += sp["km"]
                    elif 0.0 <= dt <= win_s:
                        after_km += sp["km"]
                    if -win_s <= dt <= win_s:
                        if sp["winter"]:
                            win_num += sp["ratio_nt"] * sp["km"]
                            win_den += sp["km"]
                        else:
                            sum_num += sp["ratio_nt"] * sp["km"]
                            sum_den += sp["km"]
                comparison_scope = "last_swap_45d"

        if win_den < min_km_req or sum_den < min_km_req:
            all_w_num = sum(s["ratio_nt"] * s["km"] for s in samples if s["winter"])
            all_w_den = sum(s["km"] for s in samples if s["winter"])
            all_s_num = sum(s["ratio_nt"] * s["km"] for s in samples if not s["winter"])
            all_s_den = sum(s["km"] for s in samples if not s["winter"])
            if all_w_den >= min_km_req and all_s_den >= min_km_req:
                win_num, win_den = all_w_num, all_w_den
                sum_num, sum_den = all_s_num, all_s_den
                comparison_scope = "seasonal_all"

        measured_pct: float | None = None
        recommended_pct = fixed_pct
        diff_pct: float | None = None
        status = "collecting"
        effective_pct = fixed_pct

        if win_den >= min_km_req and sum_den >= min_km_req:
            r_win = win_num / win_den
            r_sum = sum_num / sum_den
            if r_sum > 0.1:
                raw_delta = (r_win / r_sum - 1.0) * 100.0
                measured_pct = round(max(-5.0, min(25.0, raw_delta)), 1)
                km_pair = min(win_den, sum_den)
                weight = km_pair / (km_pair + 300.0)
                blended = (1.0 - weight) * fixed_pct + weight * max(0.0, min(16.0, measured_pct))
                recommended_pct = round(max(1.0, min(14.0, blended)), 1)
                diff_pct = round(measured_pct - fixed_pct, 1)
                if abs(diff_pct) <= 1.5:
                    status = "matches"
                elif diff_pct > 1.5:
                    status = "higher"
                else:
                    status = "lower"
                if self.winter_tire_auto_calibrate:
                    effective_pct = recommended_pct

        return {
            "active": is_winter_now,
            "fixed_pct": fixed_pct,
            "effective_pct": round(effective_pct, 1),
            "auto_calibrate": self.winter_tire_auto_calibrate,
            "measured_pct": measured_pct,
            "recommended_pct": recommended_pct,
            "diff_pct": diff_pct,
            "status": status,
            "scope": comparison_scope,
            "winter_km": round(win_den, 1),
            "summer_km": round(sum_den, 1),
            "before_km": round(before_km, 1),
            "after_km": round(after_km, 1),
            "min_km_required": int(min_km_req),
            "last_swap_date": last_swap_date,
        }

    def _recompute_all_efficiency_scores(self) -> None:
        """Score every stored trip and consolidated long-distance trip (including legs, DC stops, wind/rain & what-if tips)."""
        v_opt, v_cap = self._compute_optimal_cruise_speed()
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        has_native_dec = bool(self.storage.settings.get("sub_soc_has_native_decimals"))
        wt_pct = float(self.winter_tire_penalty_pct)
        for _pass in range(2):
            for t in self.storage.trips:
                legs = t.get("legs")
                if isinstance(legs, list) and len(legs) >= 2:
                    if _pass == 0:
                        self._distribute_parent_elevation_and_roads_to_legs(t)
                    stops = t.get("stops") if isinstance(t.get("stops"), list) else []
                    stop_after_leg = {int(st.get("afterLeg") or 0): st for st in stops if isinstance(st, dict)}
                    tot_ist_kwh = 0.0
                    tot_soll_kwh = 0.0
                    tot_soll_nt_kwh = 0.0
                    tot_km_valid = 0.0
                    style_num = 0.0
                    style_den = 0.0
                    any_dc_stop = any(
                        isinstance(st, dict)
                        and st.get("type") == "charge"
                        and str(st.get("chargeType") or "").upper() == "DC"
                        for st in stops
                    )

                    for l_idx, lg in enumerate(legs):
                        if not isinstance(lg, dict):
                            continue
                        prev_stop = stop_after_leg.get(l_idx)
                        next_stop = stop_after_leg.get(l_idx + 1)
                        apply_cs = (
                            l_idx == 0
                            or (
                                isinstance(prev_stop, dict)
                                and prev_stop.get("type") != "charge"
                                and float(prev_stop.get("duration") or 0.0) > 90.0
                            )
                        )
                        pre_dc = bool(
                            isinstance(next_stop, dict)
                            and next_stop.get("type") == "charge"
                            and str(next_stop.get("chargeType") or "").upper() == "DC"
                        )
                        l_res = self._score_single_trip_or_leg(
                            lg,
                            apply_cold_start=apply_cs,
                            pre_dc_stop=pre_dc,
                            winter_penalty_pct=wt_pct,
                            v_cap=v_cap,
                            v_opt=v_opt,
                        )
                        lg["efficiencyScore"] = l_res["score"]
                        lg["scoreConfidence"] = l_res["confidence"]
                        lg["scoreMode"] = l_res["scoreMode"]
                        lg["scoreExpectedCons"] = l_res["expectedCons"]
                        lg["scoreRatio"] = l_res["ratio"]
                        lg["scoreRatioNoTire"] = l_res["ratioNoTire"]
                        lg["scoreDetails"] = l_res

                        l_km = max(0.0, float(lg.get("km") or 0.0))
                        if l_km > 0.2 and l_res["actualAdjCons"] is not None and l_res["expectedCons"] > 1.0:
                            tot_ist_kwh += (l_res["actualAdjCons"] * l_km) / 100.0
                            tot_soll_kwh += (l_res["expectedCons"] * l_km) / 100.0
                            tot_soll_nt_kwh += (l_res["expectedNoTireCons"] * l_km) / 100.0
                            tot_km_valid += l_km
                        if l_res["styleScore"] is not None and l_km > 0.2:
                            style_num += float(l_res["styleScore"]) * l_km
                            style_den += l_km

                    soc_step_pct = 0.05 if has_native_dec else 0.50
                    soc_unc = round(((soc_step_pct / 100.0) * cap / max(0.5, tot_km_valid or 1.0)) * 100.0, 1)

                    # If merged trip has no charging stop between legs (e.g. 40 km + 4 km pause),
                    # check continuous SoC delta across the combined trip so 1% rounding cancels out cleanly.
                    any_charge_stop = any(isinstance(st, dict) and st.get("type") == "charge" for st in stops)
                    if not any_charge_stop and tot_km_valid >= 10.0:
                        s_first = _safe_float(legs[0].get("socStart"))
                        s_last = _safe_float(legs[-1].get("socEnd"))
                        if s_first is not None and s_last is not None and s_first > s_last:
                            cont_raw_kwh = ((s_first - s_last) / 100.0) * cap
                            elev_delta_tot = _safe_float(t.get("elevDeltaKwh")) or 0.0
                            cont_adj_kwh = cont_raw_kwh - elev_delta_tot
                            cont_c = (cont_adj_kwh / tot_km_valid) * 100.0
                            if 6.0 <= cont_c <= 55.0:
                                tot_ist_kwh = cont_adj_kwh

                    if tot_km_valid >= 1.0 and tot_soll_kwh > 0.1:
                        r_tot = tot_ist_kwh / tot_soll_kwh
                        r_tot_nt = tot_ist_kwh / max(0.1, tot_soll_nt_kwh)
                        eff_s = self._sigmoid_efficiency_score(r_tot)
                        st_s = int(round(style_num / style_den)) if style_den >= 1.0 else None

                        if has_native_dec:
                            conf = "high" if tot_km_valid >= 5.0 else ("medium" if tot_km_valid >= 3.0 else "low")
                            conf_reason = "obd_high" if conf == "high" else ("obd_short" if conf == "medium" else "too_short_obd")
                        else:
                            conf = "high" if tot_km_valid >= 45.0 else ("medium" if tot_km_valid >= 20.0 else "low")
                            conf_reason = "long_trip_high" if conf == "high" else ("medium_distance_no_obd" if conf == "medium" else "too_short_no_obd")

                        if conf in ("high", "medium"):
                            final_s: int | None = (
                                max(1, min(100, int(round(0.70 * eff_s + 0.30 * st_s))))
                                if st_s is not None
                                else eff_s
                            )
                            s_mode = "hybrid" if st_s is not None else "efficiency"

                            # For short legs inside a valid merged trip (e.g. 40 km + 4 km), compute a context-backed
                            # score for the short leg too instead of hiding it as red "-"
                            for lg in legs:
                                if not isinstance(lg, dict):
                                    continue
                                if lg.get("efficiencyScore") is not None:
                                    continue
                                l_det = lg.get("scoreDetails") if isinstance(lg.get("scoreDetails"), dict) else {}
                                l_reason = str(l_det.get("confidenceReason") or "")
                                if l_reason in ("too_short_no_obd", "too_short_obd", "no_soc_drop"):
                                    l_ratio = _safe_float(l_det.get("ratio"))
                                    # Blend short-leg ratio strongly toward the clean merged parent ratio when noisy
                                    if l_ratio is not None and 0.55 <= l_ratio <= 1.65 and l_reason != "no_soc_drop":
                                        l_km_v = max(0.5, float(lg.get("km") or 0.5))
                                        w_leg = min(0.65, l_km_v / 20.0)
                                        eff_r = w_leg * l_ratio + (1.0 - w_leg) * r_tot
                                    else:
                                        eff_r = r_tot
                                    l_eff_s = self._sigmoid_efficiency_score(eff_r)
                                    l_st_s = _safe_float(l_det.get("styleScore"))
                                    l_fin = (
                                        max(1, min(100, int(round(0.70 * l_eff_s + 0.30 * float(l_st_s)))))
                                        if l_st_s is not None
                                        else l_eff_s
                                    )
                                    lg["efficiencyScore"] = l_fin
                                    lg["scoreConfidence"] = "medium"
                                    lg["scoreMode"] = "hybrid" if l_st_s is not None else "efficiency"
                                    l_det["score"] = l_fin
                                    l_det["efficiencyScore"] = l_eff_s
                                    l_det["confidence"] = "medium"
                                    l_det["confidenceReason"] = "merged_parent_context"
                                    l_det["scoreMode"] = lg["scoreMode"]
                        else:
                            final_s = None
                            s_mode = "none"

                        price_kwh = self._get_effective_price_per_kwh(t)
                        what_if = self._simulate_speed_cap_what_if(
                            [lg for lg in legs if isinstance(lg, dict)],
                            cap_kmh=120.0,
                            winter_penalty_pct=wt_pct,
                            v_cap=v_cap,
                            is_long_trip=True,
                            has_dc_stop=any_dc_stop,
                            total_trip_km=tot_km_valid,
                            price_per_kwh=price_kwh,
                        )
                        leg_max_spds = [_safe_float(lg.get("maxSpeedKmh")) for lg in legs if isinstance(lg, dict) and _safe_float(lg.get("maxSpeedKmh")) is not None]
                        suggestions = self._build_trip_suggestions(
                            what_if,
                            final_score=final_s,
                            km=tot_km_valid,
                            kwh=tot_ist_kwh,
                            price_per_kwh=price_kwh,
                            driving_metrics=None,
                            v_cap=v_cap,
                            actual_adj_cons=round((tot_ist_kwh / tot_km_valid) * 100.0, 1),
                            expected_cons=round((tot_soll_kwh / tot_km_valid) * 100.0, 1),
                            max_speed_kmh=max(leg_max_spds) if leg_max_spds else _safe_float(t.get("maxSpeedKmh")),
                            has_temp=any(_safe_float(lg.get("ambientTempC")) is not None for lg in legs if isinstance(lg, dict)),
                        )

                        # Weighted average weather factors across legs
                        w_tf = sum(float((lg.get("scoreDetails") or {}).get("tempFactor") or 1.0) * float(lg.get("km") or 0.0) for lg in legs if isinstance(lg, dict)) / max(0.1, tot_km_valid)
                        w_wf = sum(float((lg.get("scoreDetails") or {}).get("windFactor") or 1.0) * float(lg.get("km") or 0.0) for lg in legs if isinstance(lg, dict)) / max(0.1, tot_km_valid)
                        w_pf = sum(float((lg.get("scoreDetails") or {}).get("precipFactor") or 1.0) * float(lg.get("km") or 0.0) for lg in legs if isinstance(lg, dict)) / max(0.1, tot_km_valid)
                        w_tire = sum(float((lg.get("scoreDetails") or {}).get("tireFactor") or 1.0) * float(lg.get("km") or 0.0) for lg in legs if isinstance(lg, dict)) / max(0.1, tot_km_valid)

                        t["efficiencyScore"] = final_s
                        t["scoreConfidence"] = conf
                        t["scoreMode"] = s_mode
                        t["scoreExpectedCons"] = round((tot_soll_kwh / tot_km_valid) * 100.0, 1)
                        t["scoreRatio"] = round(r_tot, 4)
                        t["scoreRatioNoTire"] = round(r_tot_nt, 4)
                        t["scoreDetails"] = {
                            "score": final_s,
                            "efficiencyScore": eff_s,
                            "styleScore": st_s,
                            "scoreMode": s_mode,
                            "confidence": conf,
                            "confidenceReason": conf_reason,
                            "socUncertaintyKwh100": soc_unc,
                            "hasNativeDecimals": has_native_dec,
                            "expectedCons": t["scoreExpectedCons"],
                            "actualAdjCons": round((tot_ist_kwh / tot_km_valid) * 100.0, 1),
                            "ratio": t["scoreRatio"],
                            "tempFactor": round(w_tf, 3),
                            "windFactor": round(w_wf, 3),
                            "precipFactor": round(w_pf, 3),
                            "precipType": str(t.get("precipType") or "dry"),
                            "tireFactor": round(w_tire, 3),
                            "headwindKmh": _safe_float(t.get("headwindKmh")),
                            "windSpeedKmh": _safe_float(t.get("windSpeedKmh")),
                            "vOptKmh": v_opt,
                            "vCapKmh": v_cap,
                            "legCount": len(legs),
                            "whatIf": what_if,
                            "suggestions": suggestions,
                        }
                    else:
                        t["efficiencyScore"] = None
                        t["scoreConfidence"] = "low"
                        t["scoreMode"] = "none"
                        t["scoreDetails"] = {
                            "score": None,
                            "confidence": "low",
                            "confidenceReason": "implausible_cons",
                            "socUncertaintyKwh100": soc_unc,
                            "hasNativeDecimals": has_native_dec,
                            "legCount": len(legs),
                            "suggestions": [],
                        }
                else:
                    res = self._score_single_trip_or_leg(
                        t,
                        apply_cold_start=True,
                        pre_dc_stop=False,
                        winter_penalty_pct=wt_pct,
                        v_cap=v_cap,
                        v_opt=v_opt,
                    )
                    t["efficiencyScore"] = res["score"]
                    t["scoreConfidence"] = res["confidence"]
                    t["scoreMode"] = res["scoreMode"]
                    t["scoreExpectedCons"] = res["expectedCons"]
                    t["scoreRatio"] = res["ratio"]
                    t["scoreRatioNoTire"] = res["ratioNoTire"]
                    t["scoreDetails"] = res

            if _pass == 0 and self.winter_tire_auto_calibrate:
                wt_info = self._compute_winter_tire_analysis()
                if abs(float(wt_info["effective_pct"]) - wt_pct) >= 0.05:
                    wt_pct = float(wt_info["effective_pct"])
                    continue
            break

    @staticmethod
    def _trip_block_soc_endpoints(trip: dict[str, Any]) -> tuple[float | None, float | None]:
        """Return best raw/repaired start & end SoC (%) for discharge-block energy accounting."""
        legs = trip.get("legs")
        if isinstance(legs, list) and len(legs) >= 2:
            first_leg = legs[0] if isinstance(legs[0], dict) else {}
            last_leg = legs[-1] if isinstance(legs[-1], dict) else {}
            s0 = _safe_float(trip.get("socStart")) if (trip.get("socManual") or trip.get("socStartRepaired")) else (
                _safe_float(first_leg.get("socStartRaw"))
                if _safe_float(first_leg.get("socStartRaw")) is not None
                else _safe_float(trip.get("socStart") if trip.get("socStart") is not None else first_leg.get("socStart"))
            )
            s1 = _safe_float(trip.get("socEnd")) if trip.get("socManual") else (
                _safe_float(last_leg.get("socEndRaw"))
                if _safe_float(last_leg.get("socEndRaw")) is not None
                else _safe_float(trip.get("socEnd") if trip.get("socEnd") is not None else last_leg.get("socEnd"))
            )
            return (s0, s1)

        if trip.get("socManual") or trip.get("socStartRepaired"):
            s0 = _safe_float(trip.get("socStart"))
        else:
            s0 = _safe_float(trip.get("socStartRaw"))
            if s0 is None:
                s0 = _safe_float(trip.get("socStart"))
        if trip.get("socManual"):
            s1 = _safe_float(trip.get("socEnd"))
        else:
            s1 = _safe_float(trip.get("socEndRaw"))
            if s1 is None:
                s1 = _safe_float(trip.get("socEnd"))
        return (s0, s1)

    def _trips_are_discharge_contiguous(self, prev_t: dict[str, Any], cur_t: dict[str, Any]) -> bool:
        """Check whether two chronological trips belong to the same uninterrupted discharge block (no charge/unlogged drive)."""
        prev_end_s = self._trip_end_ts_sec(prev_t)
        cur_start_s = float(cur_t.get("ts") or 0) / 1000.0
        if prev_end_s <= 0 or cur_start_s <= 0:
            return False
        gap_h = (cur_start_s - prev_end_s) / 3600.0
        if not (-0.15 <= gap_h <= 120.0):
            return False

        # Reject unlogged charging between trips (SoC rose noticeably)
        _, p_s1 = self._trip_block_soc_endpoints(prev_t)
        c_s0, _ = self._trip_block_soc_endpoints(cur_t)
        if p_s1 is not None and c_s0 is not None and (c_s0 - p_s1) > 1.5:
            return False

        # Odometer continuity (preferred)
        p_end_km = _safe_float(prev_t.get("endKm"))
        if p_end_km is None:
            p_skm = _safe_float(prev_t.get("startKm"))
            if p_skm is not None:
                p_end_km = p_skm + max(0.0, float(prev_t.get("km") or 0.0))
        c_start_km = _safe_float(cur_t.get("startKm"))
        if p_end_km is not None and c_start_km is not None:
            return abs(c_start_km - p_end_km) <= 2.5

        # GPS continuity fallback
        p_trk = prev_t.get("track") if isinstance(prev_t.get("track"), list) else []
        c_trk = cur_t.get("track") if isinstance(cur_t.get("track"), list) else []
        if len(p_trk) >= 1 and len(c_trk) >= 1:
            p_end = p_trk[-1]
            c_start = c_trk[0]
            if (
                isinstance(p_end, (list, tuple)) and len(p_end) >= 2
                and isinstance(c_start, (list, tuple)) and len(c_start) >= 2
            ):
                la1, lo1 = _safe_float(p_end[0]), _safe_float(p_end[1])
                la2, lo2 = _safe_float(c_start[0]), _safe_float(c_start[1])
                if None not in (la1, lo1, la2, lo2):
                    return self._haversine_meters(la1, lo1, la2, lo2) <= 1200.0

        # Tight SoC + short-gap fallback when neither odometer nor GPS is stored
        return bool(gap_h <= 24.0 and p_s1 is not None and c_s0 is not None and abs(c_s0 - p_s1) <= 1.2)

    def _compute_period_efficiency_score(
        self,
        days: int | None = 30,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
        date_prefix: str | None = None,
        elapsed_days: float | None = None,
    ) -> dict[str, Any]:
        """Compute transparent period score combining reliable single trips with Discharge-Block Aggregation for short trips.

        Supports rolling lookback (`days`), calendar prefixes (`date_prefix` = 'YYYY-MM' or 'YYYY'),
        or explicit inclusive ISO date ranges (`start_date`, `end_date`), plus normalized `km_per_day`.
        """
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        use_date_filter = bool(date_prefix or start_date or end_date)
        cutoff_ts_ms = 0
        if not use_date_filter and days is not None and days > 0:
            cutoff_ts_ms = int((dt_util.now() - timedelta(days=days)).timestamp() * 1000)

        def _date_in_scope(date_str: str, ts_ms: int) -> bool:
            d = str(date_str or "")[:10]
            if date_prefix:
                return d.startswith(date_prefix)
            if start_date or end_date:
                if len(d) < 10:
                    return False
                if start_date and d < start_date:
                    return False
                if end_date and d > end_date:
                    return False
                return True
            if cutoff_ts_ms and ts_ms < cutoff_ts_ms:
                return False
            return True

        prim_ist_kwh = 0.0
        prim_soll_kwh = 0.0
        prim_km = 0.0

        val_trips = 0
        val_km = 0.0

        block_count = 0
        block_short_trips = 0
        block_short_km = 0.0
        block_total_km = 0.0

        excluded_low_trips = 0
        excluded_low_km = 0.0
        defective_trips = 0

        abs_ist_kwh = 0.0
        abs_soll_kwh = 0.0
        abs_km = 0.0
        abs_trips = 0

        total_km_all = 0.0
        style_num = 0.0
        style_den = 0.0

        tf_num = 0.0
        wf_num = 0.0
        pf_num = 0.0
        trf_num = 0.0
        fac_km = 0.0
        temp_num = 0.0
        temp_km = 0.0
        weather_covered = 0
        total_trips_in_period = 0

        rc_buckets: dict[str, dict[str, float]] = {
            "urban": {"km": 0.0, "ist_kwh": 0.0, "soll_kwh": 0.0},
            "rural": {"km": 0.0, "ist_kwh": 0.0, "soll_kwh": 0.0},
            "motorway": {"km": 0.0, "ist_kwh": 0.0, "soll_kwh": 0.0},
        }

        ref_u = float(self.ref_urban_kwh_100)
        ref_r = float(self.ref_rural_kwh_100)
        ref_m = float(self.ref_motorway_kwh_100)

        def _accumulate_trip_factors_and_rc(t_obj: dict[str, Any], trip_ist_kwh: float, trip_soll_kwh: float, weight_km: float) -> None:
            nonlocal tf_num, wf_num, pf_num, trf_num, fac_km, temp_num, temp_km
            t_km = max(0.0, float(t_obj.get("km") or 0.0))
            if t_km <= 0.05 or weight_km <= 0.0:
                return
            det = t_obj.get("scoreDetails") if isinstance(t_obj.get("scoreDetails"), dict) else {}
            tf_num += float(det.get("tempFactor") or 1.0) * weight_km
            wf_num += float(det.get("windFactor") or 1.0) * weight_km
            pf_num += float(det.get("precipFactor") or det.get("wetFactor") or 1.0) * weight_km
            trf_num += float(det.get("tireFactor") or 1.0) * weight_km
            fac_km += weight_km
            t_c = _safe_float(t_obj.get("ambientTempC"))
            if t_c is not None:
                temp_num += t_c * weight_km
                temp_km += weight_km

            rc = t_obj.get("roadClassBreakdown") if isinstance(t_obj.get("roadClassBreakdown"), dict) else self._estimate_road_class_breakdown(t_obj)
            u_k = max(0.0, float(rc.get("urban") or 0.0))
            r_k = max(0.0, float(rc.get("rural") or 0.0))
            m_k = max(0.0, float(rc.get("motorway") or 0.0))
            rc_sum = u_k + r_k + m_k
            if rc_sum > 0.05:
                sc_rc = t_km / rc_sum
                u_k *= sc_rc
                r_k *= sc_rc
                m_k *= sc_rc
            else:
                u_k, r_k, m_k = t_km * 0.35, t_km * 0.45, t_km * 0.20

            e_base = u_k * ref_u + r_k * ref_r + m_k * ref_m
            if e_base > 0.01:
                for rkey, rkm, rref in (("urban", u_k, ref_u), ("rural", r_k, ref_r), ("motorway", m_k, ref_m)):
                    if rkm > 0.01:
                        frac = (rkm * rref) / e_base
                        rc_buckets[rkey]["km"] += rkm
                        rc_buckets[rkey]["ist_kwh"] += trip_ist_kwh * frac
                        rc_buckets[rkey]["soll_kwh"] += trip_soll_kwh * frac

        def _classify_trip(t_obj: dict[str, Any]) -> dict[str, Any]:
            t_km = max(0.0, float(t_obj.get("km") or 0.0))
            det = t_obj.get("scoreDetails") if isinstance(t_obj.get("scoreDetails"), dict) else {}
            conf = str(t_obj.get("scoreConfidence") or det.get("confidence") or "low")
            reason = str(det.get("confidenceReason") or "")
            act_c = _safe_float(det.get("actualAdjCons"))
            exp_c = _safe_float(det.get("expectedCons"))
            has_expected = exp_c is not None and exp_c > 1.0
            has_valid_energy = act_c is not None and has_expected and 6.0 <= act_c <= 55.0
            is_reliable = conf in ("high", "medium") and has_valid_energy
            is_clean_short = (
                (not is_reliable)
                and has_expected
                and reason in ("too_short_no_obd", "no_soc_drop", "too_short_obd")
            )
            legs = t_obj.get("legs")
            stops = t_obj.get("stops") if isinstance(t_obj.get("stops"), list) else []
            has_internal_charge = bool(
                isinstance(legs, list)
                and len(legs) >= 2
                and any(isinstance(st, dict) and st.get("type") == "charge" for st in stops)
            )
            return {
                "trip": t_obj,
                "km": t_km,
                "det": det,
                "conf": conf,
                "reason": reason,
                "act_c": act_c,
                "exp_c": exp_c,
                "has_expected": has_expected,
                "has_valid_energy": has_valid_energy,
                "is_reliable": is_reliable,
                "is_clean_short": is_clean_short,
                "has_internal_charge": has_internal_charge,
                "soll_kwh": ((exp_c * t_km) / 100.0) if (exp_c is not None and exp_c > 1.0) else 0.0,
            }

        def _commit_single_reliable(info: dict[str, Any]) -> None:
            nonlocal prim_ist_kwh, prim_soll_kwh, prim_km, val_trips, val_km, style_num, style_den
            t_obj = info["trip"]
            t_km = info["km"]
            ist_k = (float(info["act_c"]) * t_km) / 100.0
            soll_k = info["soll_kwh"]
            prim_ist_kwh += ist_k
            prim_soll_kwh += soll_k
            prim_km += t_km
            val_trips += 1
            val_km += t_km
            st_s = _safe_float(info["det"].get("styleScore"))
            if st_s is not None:
                style_num += st_s * t_km
                style_den += t_km
            _accumulate_trip_factors_and_rc(t_obj, ist_k, soll_k, t_km)

        def _flush_chain(chain: list[dict[str, Any]]) -> None:
            nonlocal prim_ist_kwh, prim_soll_kwh, prim_km, val_trips, val_km
            nonlocal block_count, block_short_trips, block_short_km, block_total_km
            nonlocal excluded_low_trips, excluded_low_km, style_num, style_den
            if not chain:
                return

            has_short = any(it["is_clean_short"] for it in chain)
            if not has_short:
                for it in chain:
                    _commit_single_reliable(it)
                return

            first_t = chain[0]["trip"]
            last_t = chain[-1]["trip"]
            s0, _ = self._trip_block_soc_endpoints(first_t)
            _, s1 = self._trip_block_soc_endpoints(last_t)
            c_km = sum(it["km"] for it in chain)
            c_soll_kwh = sum(it["soll_kwh"] for it in chain)

            block_ok = False
            c_ist_kwh = 0.0
            if s0 is not None and s1 is not None and c_soll_kwh > 0.1 and c_km > 0.5:
                soc_drop = s0 - s1
                if soc_drop >= 2.0 and (c_km >= 20.0 or (c_km >= 14.0 and soc_drop >= 3.0)):
                    t1_start_s = float(first_t.get("ts") or 0) / 1000.0
                    tn_end_s = self._trip_end_ts_sec(last_t)
                    clim_kwh = sum(
                        max(0.0, float(cs.get("kwh") or 0.0))
                        for cs in self.storage.climate_sessions
                        if not cs.get("gridPowered")
                        and (t1_start_s - 60.0) <= (float(cs.get("ts") or 0) / 1000.0) <= (tn_end_s + 60.0)
                    )
                    elev_kwh = sum(float(_safe_float(it["trip"].get("elevDeltaKwh")) or 0.0) for it in chain)
                    raw_block_kwh = (soc_drop / 100.0) * cap
                    c_ist_kwh = raw_block_kwh - clim_kwh - elev_kwh
                    c_cons = (c_ist_kwh / c_km) * 100.0
                    if 6.0 <= c_cons <= 55.0:
                        block_ok = True

            if block_ok:
                prim_ist_kwh += c_ist_kwh
                prim_soll_kwh += c_soll_kwh
                prim_km += c_km
                block_count += 1
                block_total_km += c_km
                for it in chain:
                    t_km = it["km"]
                    if it["is_reliable"]:
                        val_trips += 1
                        val_km += t_km
                    else:
                        block_short_trips += 1
                        block_short_km += t_km
                    st_s = _safe_float(it["det"].get("styleScore"))
                    if st_s is not None:
                        style_num += st_s * t_km
                        style_den += t_km
                    trip_ist_alloc = c_ist_kwh * (it["soll_kwh"] / c_soll_kwh)
                    _accumulate_trip_factors_and_rc(it["trip"], trip_ist_alloc, it["soll_kwh"], t_km)
            else:
                for it in chain:
                    if it["is_reliable"]:
                        _commit_single_reliable(it)
                    else:
                        excluded_low_trips += 1
                        excluded_low_km += it["km"]

        # Chronological timeline (charges + trips) within period
        events: list[tuple[float, int, str, dict[str, Any]]] = []
        for ch in self.storage.charges:
            c_ts_ms = int(ch.get("ts") or 0)
            c_end_ms = int(self._charge_end_ts_ms(ch))
            c_date = str(ch.get("date") or "")[:10]
            if c_ts_ms > 0 and (_date_in_scope(c_date, c_ts_ms) or _date_in_scope(c_date, c_end_ms)):
                events.append((c_ts_ms / 1000.0, 0, "charge", ch))

        for t in self.storage.trips:
            t_ts_ms = int(t.get("ts") or 0)
            t_date = str(t.get("date") or "")[:10]
            if not _date_in_scope(t_date, t_ts_ms):
                continue
            t_km = max(0.0, float(t.get("km") or 0.0))
            if t_km < 0.4:
                continue
            events.append((t_ts_ms / 1000.0, 1, "trip", t))

        events.sort(key=lambda x: (x[0], x[1]))

        cur_chain: list[dict[str, Any]] = []
        for _, _, kind, obj in events:
            if kind == "charge":
                _flush_chain(cur_chain)
                cur_chain = []
                continue

            total_trips_in_period += 1
            t_km_obj = max(0.0, float(obj.get("km") or 0.0))
            total_km_all += t_km_obj
            if _safe_float(obj.get("ambientTempC")) is not None and _safe_float(obj.get("windSpeedKmh")) is not None:
                weather_covered += 1

            info = _classify_trip(obj)

            if info["has_valid_energy"] and info["reason"] not in ("implausible_cons", "no_soc_drop"):
                abs_ist_kwh += (float(info["act_c"]) * info["km"]) / 100.0
                abs_soll_kwh += info["soll_kwh"]
                abs_km += info["km"]
                abs_trips += 1

            if (not info["is_reliable"] and not info["is_clean_short"]) or info["has_internal_charge"]:
                _flush_chain(cur_chain)
                cur_chain = []
                if info["is_reliable"]:
                    _commit_single_reliable(info)
                else:
                    excluded_low_trips += 1
                    excluded_low_km += info["km"]
                    if not info["is_clean_short"]:
                        defective_trips += 1
                continue

            if cur_chain and not self._trips_are_discharge_contiguous(cur_chain[-1]["trip"], obj):
                _flush_chain(cur_chain)
                cur_chain = []
            cur_chain.append(info)

        _flush_chain(cur_chain)

        # Build per-road-class breakdown payload
        rc_tot_km = sum(b["km"] for b in rc_buckets.values())
        road_classes_out: dict[str, dict[str, Any]] = {}
        for rkey, b in rc_buckets.items():
            b_km = b["km"]
            if b_km >= 1.0 and b["soll_kwh"] > 0.05:
                b_act = round((b["ist_kwh"] / b_km) * 100.0, 1)
                b_exp = round((b["soll_kwh"] / b_km) * 100.0, 1)
                b_ratio = b["ist_kwh"] / b["soll_kwh"]
                b_score = self._sigmoid_efficiency_score(b_ratio)
            else:
                b_act, b_exp, b_score = None, None, None
            road_classes_out[rkey] = {
                "km": round(b_km, 1),
                "share_pct": round((b_km / rc_tot_km) * 100.0, 1) if rc_tot_km > 0.1 else 0.0,
                "actual_cons": b_act,
                "expected_cons": b_exp,
                "score": b_score,
            }

        eff_days = float(elapsed_days) if (elapsed_days is not None and elapsed_days > 0) else (float(days) if (days is not None and days > 0) else 30.0)
        eff_days = max(1.0, eff_days)
        km_per_day = round(total_km_all / eff_days, 1)

        use_quality = prim_km >= 20.0 and prim_soll_kwh > 0.1
        use_abs = (not use_quality) and abs_km >= 25.0 and abs_soll_kwh > 0.1

        abs_actual_c = round((abs_ist_kwh / abs_km) * 100.0, 1) if abs_km >= 1.0 else None
        abs_expected_c = round((abs_soll_kwh / abs_km) * 100.0, 1) if abs_km >= 1.0 else None
        abs_score = self._sigmoid_efficiency_score(abs_ist_kwh / abs_soll_kwh) if (abs_km >= 15.0 and abs_soll_kwh > 0.1) else None

        if not use_date_filter and days is None:
            s_cfg = self.storage.settings or {}
            b_km = float(s_cfg.get("cons_baseline_km") or 0.0)
            b_cons = float(s_cfg.get("cons_baseline_kwh_100") or 0.0)
            if b_km > 0.0 and 6.0 <= b_cons <= 55.0:
                abs_actual_c = round(self.compute_avg_consumption_kwh_per_100km(fallback=abs_actual_c or b_cons), 1)

        common_meta = {
            "valid_trips": val_trips,
            "valid_km": round(val_km, 1),
            "block_count": block_count,
            "block_short_trips": block_short_trips,
            "block_short_km": round(block_short_km, 1),
            "block_total_km": round(block_total_km, 1),
            "excluded_low_trips": excluded_low_trips,
            "excluded_low_km": round(excluded_low_km, 1),
            "defective_trips": defective_trips,
            "total_trips": total_trips_in_period,
            "total_km_all": round(total_km_all, 1),
            "elapsed_days": round(eff_days, 1),
            "km_per_day": km_per_day,
            "abs_actual_cons": abs_actual_c,
            "abs_expected_cons": abs_expected_c,
            "abs_score": abs_score,
            "abs_km": round(abs_km, 1),
            "avg_temp_c": round(temp_num / temp_km, 1) if temp_km > 0.1 else None,
            "avg_temp_factor": round(tf_num / fac_km, 3) if fac_km > 0.1 else 1.0,
            "avg_wind_factor": round(wf_num / fac_km, 3) if fac_km > 0.1 else 1.0,
            "avg_precip_factor": round(pf_num / fac_km, 3) if fac_km > 0.1 else 1.0,
            "avg_tire_factor": round(trf_num / fac_km, 3) if fac_km > 0.1 else 1.0,
            "weather_covered_trips": weather_covered,
            "road_classes": road_classes_out,
        }

        if not use_quality and not use_abs:
            return {
                "score": None,
                "efficiency_score": None,
                "style_score": None,
                "method": "collecting",
                "km": round(prim_km if prim_km > 0 else abs_km, 1),
                "trips": val_trips + block_short_trips,
                "actual_cons": None,
                "expected_cons": None,
                "ratio": None,
                **common_meta,
            }

        if use_quality:
            use_ist = prim_ist_kwh
            use_soll = prim_soll_kwh
            use_km = prim_km
            method = "quality_with_blocks" if block_short_trips > 0 else "quality_filtered"
            use_trips = val_trips + block_short_trips
        else:
            use_ist = abs_ist_kwh
            use_soll = abs_soll_kwh
            use_km = abs_km
            method = "absolute_balance"
            use_trips = abs_trips

        ratio = use_ist / use_soll
        eff_s = self._sigmoid_efficiency_score(ratio)
        st_s = int(round(style_num / style_den)) if style_den >= 20.0 else None
        final_s = max(1, min(100, int(round(0.70 * eff_s + 0.30 * st_s)))) if st_s is not None else eff_s
        return {
            "score": final_s,
            "efficiency_score": eff_s,
            "style_score": st_s,
            "method": method,
            "km": round(use_km, 1),
            "trips": use_trips,
            "actual_cons": round((use_ist / use_km) * 100.0, 1),
            "expected_cons": round((use_soll / use_km) * 100.0, 1),
            "ratio": round(ratio, 3),
            **common_meta,
        }

    @staticmethod
    def _build_period_comparison(
        cur_p: dict[str, Any],
        prev_p: dict[str, Any] | None,
        *,
        prev_label_de: str,
        prev_label_en: str,
        avg_cons_ref: float,
        price_per_kwh: float,
        prefix_de: str = "",
        prefix_en: str = "",
    ) -> dict[str, Any] | None:
        """Build Option-A comparison payload: Score trend + separate km/day mobility delta (rewarding less driving)."""
        if not isinstance(prev_p, dict):
            return None

        cur_sc = cur_p.get("score")
        prev_sc = prev_p.get("score")
        score_delta = (int(cur_sc) - int(prev_sc)) if (cur_sc is not None and prev_sc is not None) else None

        cur_days = float(cur_p.get("elapsed_days") or 0.0)
        prev_days = float(prev_p.get("elapsed_days") or 0.0)
        cur_kpd = float(cur_p.get("km_per_day") or 0.0)
        prev_kpd = float(prev_p.get("km_per_day") or 0.0)
        prev_tot_km = float(prev_p.get("total_km_all") or 0.0)

        kpd_delta_pct: float | None = None
        saved_km = 0.0
        saved_kwh = 0.0
        saved_cost = 0.0
        less_driving = False
        more_driving = False

        if cur_days >= 3.0 and prev_days >= 3.0 and prev_tot_km >= 10.0 and prev_kpd >= 1.0:
            raw_pct = ((cur_kpd - prev_kpd) / prev_kpd) * 100.0
            kpd_delta_pct = round(max(-100.0, min(500.0, raw_pct)), 0)
            if cur_kpd < prev_kpd:
                saved_km = round((prev_kpd - cur_kpd) * cur_days, 1)
                eff_c = float(cur_p.get("actual_cons") or prev_p.get("actual_cons") or avg_cons_ref or 18.0)
                saved_kwh = round((saved_km * eff_c) / 100.0, 1)
                saved_cost = round(saved_kwh * price_per_kwh, 2)
                if kpd_delta_pct <= -5.0 and saved_km >= 5.0:
                    less_driving = True
            elif kpd_delta_pct >= 5.0:
                more_driving = True

        if score_delta is None and kpd_delta_pct is None:
            return None

        return {
            "prev_label_de": prev_label_de,
            "prev_label_en": prev_label_en,
            "prefix_de": prefix_de,
            "prefix_en": prefix_en,
            "prev_score": int(prev_sc) if prev_sc is not None else None,
            "score_delta": score_delta,
            "cur_km_per_day": round(cur_kpd, 1),
            "prev_km_per_day": round(prev_kpd, 1),
            "km_per_day_delta_pct": int(round(kpd_delta_pct)) if kpd_delta_pct is not None else None,
            "saved_km": saved_km,
            "saved_kwh": saved_kwh,
            "saved_cost": saved_cost,
            "less_driving": less_driving,
            "more_driving": more_driving,
        }

    def _build_efficiency_summary_payload(self) -> dict[str, Any]:
        v_opt, v_cap = self._compute_optimal_cruise_speed()
        now_local = dt_util.now()
        today_date = now_local.date()
        today_iso = today_date.strftime("%Y-%m-%d")
        cur_ym = today_date.strftime("%Y-%m")
        cur_year = today_date.year

        # Earliest recorded trip date so first-ever startup month/year normalizes km/day fairly
        trip_dates = sorted(
            str(t.get("date") or "")[:10]
            for t in self.storage.trips
            if len(str(t.get("date") or "")) >= 10
        )
        first_trip_iso = trip_dates[0] if trip_dates else today_iso
        try:
            first_trip_date = datetime.strptime(first_trip_iso, "%Y-%m-%d").date()
        except Exception:
            first_trip_date = today_date

        all_days = max(1.0, float((today_date - first_trip_date).days + 1))
        avg_cons_ref = self.compute_avg_consumption_kwh_per_100km(fallback=18.5)
        eff_price = self._get_effective_price_per_kwh()

        # 1. Navigable 7-day rolling windows (offset 0 = last 7 days, 1 = prev 7 days, ..., up to 52 weeks)
        total_weeks_avail = max(1, min(52, int((today_date - first_trip_date).days // 7) + 1))
        raw_weeks: list[dict[str, Any]] = []
        for w_idx in range(total_weeks_avail + 1):
            w_end_d = today_date - timedelta(days=w_idx * 7)
            w_start_d = w_end_d - timedelta(days=6)
            w_start_iso = w_start_d.strftime("%Y-%m-%d")
            w_end_iso = w_end_d.strftime("%Y-%m-%d")
            eff_w_start = max(w_start_d, first_trip_date) if w_start_d < first_trip_date <= w_end_d else w_start_d
            w_days = max(1.0, float((w_end_d - eff_w_start).days + 1)) if w_end_d >= first_trip_date else 7.0
            wp = self._compute_period_efficiency_score(
                None,
                start_date=w_start_iso,
                end_date=w_end_iso,
                elapsed_days=w_days,
            )
            wp["offset"] = w_idx
            wp["start_date"] = w_start_iso
            wp["end_date"] = w_end_iso
            raw_weeks.append(wp)

        weeks_7d: list[dict[str, Any]] = []
        for w_idx in range(total_weeks_avail):
            cur_wp = raw_weeks[w_idx]
            prev_wp = raw_weeks[w_idx + 1] if (w_idx + 1) < len(raw_weeks) else None
            if prev_wp and prev_wp.get("total_trips", 0) > 0:
                cur_wp["comparison"] = self._build_period_comparison(
                    cur_wp, prev_wp,
                    prev_label_de="Vorwoche", prev_label_en="prev. week",
                    avg_cons_ref=avg_cons_ref, price_per_kwh=eff_price,
                )
            else:
                cur_wp["comparison"] = None
            weeks_7d.append(cur_wp)
        p7 = weeks_7d[0]

        # 2. Rolling 30 days & All-Time (All-Time shows recent 30d vs All-Time trend)
        eff_30d_days = min(30.0, all_days)
        p30 = self._compute_period_efficiency_score(30, elapsed_days=eff_30d_days)
        p_all = self._compute_period_efficiency_score(None, elapsed_days=all_days)
        if all_days >= 35.0:
            p_all["comparison"] = self._build_period_comparison(
                p30, p_all,
                prev_label_de="Gesamt", prev_label_en="All time",
                avg_cons_ref=avg_cons_ref, price_per_kwh=eff_price,
                prefix_de="30 Tage: ", prefix_en="30d: ",
            )
        else:
            p_all["comparison"] = None

        # 3. Monthly map (all months with trips + current month) with comparison vs previous calendar month
        months_short_de = ("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez")
        months_short_en = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        avail_months = sorted({d[:7] for d in trip_dates} | {cur_ym})
        by_month: dict[str, dict[str, Any]] = {}
        for ym in avail_months:
            try:
                yy, mm = int(ym[:4]), int(ym[5:7])
                last_dom = calendar.monthrange(yy, mm)[1]
                m_start = datetime(yy, mm, 1).date()
                m_end = today_date if ym == cur_ym else datetime(yy, mm, last_dom).date()
                eff_start = max(m_start, first_trip_date) if m_start < first_trip_date <= m_end else m_start
                m_days = max(1.0, float((m_end - eff_start).days + 1))
            except Exception:
                m_days = 30.0
            by_month[ym] = self._compute_period_efficiency_score(None, date_prefix=ym, elapsed_days=m_days)

        for ym, cur_mp in by_month.items():
            try:
                yy, mm = int(ym[:4]), int(ym[5:7])
                py, pm = (yy - 1, 12) if mm == 1 else (yy, mm - 1)
                prev_ym = f"{py:04d}-{pm:02d}"
                prev_mp = by_month.get(prev_ym)
                if prev_mp and prev_mp.get("total_trips", 0) > 0:
                    lbl_de = f"{months_short_de[pm - 1]} {str(py)[-2:]}"
                    lbl_en = f"{months_short_en[pm - 1]} {str(py)[-2:]}"
                    cur_mp["comparison"] = self._build_period_comparison(
                        cur_mp, prev_mp,
                        prev_label_de=lbl_de, prev_label_en=lbl_en,
                        avg_cons_ref=avg_cons_ref, price_per_kwh=eff_price,
                    )
                else:
                    cur_mp["comparison"] = None
            except Exception:
                cur_mp["comparison"] = None

        # 4. Yearly map (all years with trips + current year) with comparison vs previous calendar year
        avail_years = sorted({d[:4] for d in trip_dates} | {str(cur_year)})
        by_year: dict[str, dict[str, Any]] = {}
        for ys in avail_years:
            try:
                yy = int(ys)
                y_start = datetime(yy, 1, 1).date()
                y_end = today_date if yy == cur_year else datetime(yy, 12, 31).date()
                eff_start = max(y_start, first_trip_date) if y_start < first_trip_date <= y_end else y_start
                y_days = max(1.0, float((y_end - eff_start).days + 1))
            except Exception:
                y_days = 365.0
            by_year[ys] = self._compute_period_efficiency_score(None, date_prefix=ys, elapsed_days=y_days)

        for ys, cur_yp in by_year.items():
            try:
                prev_ys = str(int(ys) - 1)
                prev_yp = by_year.get(prev_ys)
                if prev_yp and prev_yp.get("total_trips", 0) > 0:
                    cur_yp["comparison"] = self._build_period_comparison(
                        cur_yp, prev_yp,
                        prev_label_de=prev_ys, prev_label_en=prev_ys,
                        avg_cons_ref=avg_cons_ref, price_per_kwh=eff_price,
                    )
                else:
                    cur_yp["comparison"] = None
            except Exception:
                cur_yp["comparison"] = None

        wt = self._compute_winter_tire_analysis()
        last_scored = next(
            (t for t in self.storage.trips if t.get("efficiencyScore") is not None),
            None,
        )
        return {
            "score_30d": p30["score"],
            "score_all": p_all["score"],
            "period_7d": p7,
            "weeks_7d": weeks_7d,
            "period_30d": p30,
            "period_all": p_all,
            "by_month": by_month,
            "by_year": by_year,
            "last_trip_score": last_scored.get("efficiencyScore") if last_scored else None,
            "last_trip_confidence": last_scored.get("scoreConfidence") if last_scored else None,
            "v_opt_kmh": v_opt,
            "v_cap_kmh": v_cap,
            "dc_avg_10_80_kw": self._get_effective_dc_avg_10_80_kw(),
            "profile_id": self.vehicle_profile_id,
            "profile_label": self._vehicle_profile["label"] if self._vehicle_profile else "",
            "has_heat_pump": self.vehicle_has_heat_pump,
            "ref_urban": self.ref_urban_kwh_100,
            "ref_rural": self.ref_rural_kwh_100,
            "ref_motorway_130": self.ref_motorway_kwh_100,
            "winter_tires": wt,
            "weather_backfill_running": bool(self._weather_backfill_running),
            "weather_missing_count": self._count_trips_missing_weather(),
        }

    def get_efficiency_score_attributes(self) -> dict[str, Any]:
        eff = self._build_efficiency_summary_payload()
        wt = eff["winter_tires"]
        return {
            "score_30d": eff["score_30d"],
            "score_all_time": eff["score_all"],
            "last_trip_score": eff["last_trip_score"],
            "last_trip_confidence": eff["last_trip_confidence"],
            "optimal_cruise_kmh": eff["v_opt_kmh"],
            "motorway_cap_kmh": eff["v_cap_kmh"],
            "profile": eff["profile_label"] or eff["profile_id"],
            "winter_tires_active": wt["active"],
            "winter_tires_fixed_pct": wt["fixed_pct"],
            "winter_tires_effective_pct": wt["effective_pct"],
            "winter_tires_measured_pct": wt["measured_pct"],
            "winter_tires_status": wt["status"],
            "weather_missing_trips": eff["weather_missing_count"],
            "short_trip_blocks_30d": eff["period_30d"].get("block_count", 0),
            "short_trip_block_trips_30d": eff["period_30d"].get("block_short_trips", 0),
            "short_trip_block_km_30d": eff["period_30d"].get("block_short_km", 0.0),
        }

    async def async_set_winter_tires(
        self,
        enabled: bool,
        since_date: str | None = None,
        until_date: str | None = None,
    ) -> dict[str, Any]:
        """Toggle winter tires (optionally retroactively from since_date [to until_date]) and recompute scores."""
        cur = bool(self.storage.settings.get("winter_tires", False))
        new_val = bool(enabled)
        clean_since = str(since_date or "").strip()[:10]
        clean_until = str(until_date or "").strip()[:10]
        if clean_since and not re.match(r"^\d{4}-\d{2}-\d{2}$", clean_since):
            clean_since = ""
        if clean_until and not re.match(r"^\d{4}-\d{2}-\d{2}$", clean_until):
            clean_until = ""
        if clean_since and clean_until and clean_until < clean_since:
            clean_since, clean_until = clean_until, clean_since

        updated_trips = 0
        now = dt_util.now()
        today_iso = now.strftime("%Y-%m-%d")

        if clean_since:
            for t in self.storage.trips:
                legs = t.get("legs")
                if isinstance(legs, list) and len(legs) >= 2:
                    leg_changed = False
                    for lg in legs:
                        if not isinstance(lg, dict):
                            continue
                        lg_d = str(lg.get("date") or t.get("date") or "")[:10]
                        if lg_d and lg_d >= clean_since and (not clean_until or lg_d <= clean_until):
                            if bool(lg.get("winterTires")) != new_val:
                                lg["winterTires"] = new_val
                                leg_changed = True
                    if leg_changed:
                        t["winterTires"] = any(bool(lg.get("winterTires")) for lg in legs if isinstance(lg, dict))
                        updated_trips += 1
                else:
                    t_d = str(t.get("date") or "")[:10]
                    if t_d and t_d >= clean_since and (not clean_until or t_d <= clean_until):
                        if bool(t.get("winterTires")) != new_val:
                            t["winterTires"] = new_val
                            updated_trips += 1

            if not clean_until or clean_until >= today_iso:
                self.storage.settings["winter_tires"] = new_val

            try:
                swap_dt = datetime.strptime(clean_since, "%Y-%m-%d").replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
            except Exception:
                swap_dt = now
            log = self.storage.settings.setdefault("tire_change_log", [])
            if not isinstance(log, list):
                log = []
                self.storage.settings["tire_change_log"] = log
            log[:] = [ev for ev in log if not (isinstance(ev, dict) and str(ev.get("date") or "") == clean_since)]
            log.append(
                {
                    "ts": int(swap_dt.timestamp()),
                    "date": clean_since,
                    "odo_km": round(float(self.get_odometer_km() or 0.0), 1),
                    "enabled": new_val,
                    "retroactive": True,
                }
            )
            log.sort(key=lambda ev: float(ev.get("ts") or 0.0) if isinstance(ev, dict) else 0.0)
            if len(log) > 30:
                self.storage.settings["tire_change_log"] = log[-30:]
        else:
            self.storage.settings["winter_tires"] = new_val
            if cur != new_val:
                log = self.storage.settings.setdefault("tire_change_log", [])
                if not isinstance(log, list):
                    log = []
                    self.storage.settings["tire_change_log"] = log
                log.append(
                    {
                        "ts": int(now.timestamp()),
                        "date": today_iso,
                        "odo_km": round(float(self.get_odometer_km() or 0.0), 1),
                        "enabled": new_val,
                    }
                )
                if len(log) > 30:
                    self.storage.settings["tire_change_log"] = log[-30:]

        self._recompute_all_efficiency_scores()
        await self.storage.async_save()
        self.notify_listeners()
        return {
            "winter_tires": bool(self.storage.settings.get("winter_tires", False)),
            "updated_trips": updated_trips,
            "since_date": clean_since,
            "until_date": clean_until,
        }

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

        sub_odo_km = self.get_sub_odometer_km()
        disp_sub_odo = (
            round(sub_odo_km / KM_PER_MILE, 2)
            if (sub_odo_km is not None and self.is_imperial_distance)
            else (round(sub_odo_km, 2) if sub_odo_km is not None else None)
        )

        return {
            "avg_consumption": disp_cons,
            "cost_per_100km": disp_cost_100,
            "monthly_cost": round(month_cost, 2),
            "time_to_80": int(time_to_80),
            "time_to_100": int(time_to_100),
            "charge_power": round(live_kw, 1),
            "sub_soc": round(sub_soc_val, 1) if sub_soc_val is not None else None,
            "sub_odometer": disp_sub_odo,
            "home_tariff_price": self.get_home_tariff_price(),
            "battery_cycles": self.compute_battery_cycles(),
            "v2x_power_kw": round(v2x_kw, 2),
            "v2x_energy_kwh": round(v2x_total_kwh, 2),
            "v2x_remaining_minutes": v2x_rem_min,
            "v2x_savings": v2x_savings,
            "fuel_saved": (
                self._compute_ice_comparison_summary()["total_gallons_saved"]
                if (self.is_imperial_distance and self.currency_code != "GBP")
                else self._compute_ice_comparison_summary()["total_liters_saved"]
            ),
            "fuel_cost_savings": self._compute_ice_comparison_summary()["total_savings"],
            "co2_saved": self._compute_ice_comparison_summary()["total_co2_saved_kg"],
            "efficiency_score": (
                self._compute_period_efficiency_score(30)["score"]
                if self._compute_period_efficiency_score(30)["score"] is not None
                else self._compute_period_efficiency_score(None)["score"]
            ),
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
        elif entity_id in self.phone_trackers:
            self._on_phone_location_change(entity_id)
        elif entity_id in self.phone_bt_sensors:
            self._on_phone_bt_change(entity_id)
        elif entity_id in (
            self.home_tariff_entity,
            self.home_wallbox_power_entity,
            self.home_wallbox_energy_entity,
        ) and entity_id:
            if self._active_charge is not None:
                self._accumulate_active_charge_cost()
        elif self.has_evcc_config and entity_id in self.evcc_entities.values():
            self._on_charge_or_soc_change()
        elif entity_id == self.sensors.get(SENSOR_CLIMATE):
            self._on_climate_change()
        elif entity_id in (
            self.sensors.get(SENSOR_DEFROST_FRONT),
            self.sensors.get(SENSOR_DEFROST_REAR),
            self.sensors.get(SENSOR_SEAT_LEFT),
            self.sensors.get(SENSOR_SEAT_RIGHT),
        ) and entity_id:
            self._update_active_climate_flags()
        elif entity_id == self.sensors.get(SENSOR_CHARGE_LOG):
            self.hass.async_create_task(self._on_charge_log_update())
        elif entity_id in (self.sensors.get(SENSOR_CHARGING), self.sensors.get(SENSOR_POWER), self.sensors.get(SENSOR_SOC)):
            if entity_id == self.sensors.get(SENSOR_SOC):
                soc = _safe_float(new_state.state)
                if self._update_sub_soc_from_soc(soc):
                    self.hass.async_create_task(self.storage.async_save())
                self._record_soc_sample_and_parked_snapshot(soc)
                self._record_active_trip_node()
                self._update_active_climate_soc(soc)
                self._update_active_standby_soc(soc)
                self._try_settle_recent_trip_end_soc(soc)
            elif entity_id == self.sensors.get(SENSOR_CHARGING):
                if self._active_climate is not None and self.is_charging():
                    self._active_climate["was_charging"] = True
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
                self._cancel_task(self._climate_close_task)
                self._climate_close_task = self.hass.async_create_task(self._delayed_finish_climate(45))
            if not self.storage.settings.get("camping_mode") and self._live_climate_notify_active:
                self.hass.async_create_task(self._async_clear_live_climate_notification())

    def _start_climate_session(self) -> None:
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

        # Ignore tiny accidental toggles (< 60s without any battery drop)
        if dur_s < 60.0 and soc_drop < 0.1:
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
        elif dur_min >= 2:
            est_kw = 2.4 + (0.8 if sess.get("defrost_used") else 0.0) + (0.3 if sess.get("seats_used") else 0.0)
            est_kwh = min(cap * 0.009, (dur_min / 60.0) * est_kw)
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
        await self.storage.async_add_climate_session(record)
        if not self.storage.settings.get("camping_mode") and self._live_climate_notify_active:
            await self._async_clear_live_climate_notification()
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

        return {
            "total_kwh": total_kwh,
            "total_soc_pct": total_soc_pct,
            "total_sessions": len(sessions),
            "total_duration_min": total_dur_min,
            "last_session": last_session,
            "active_session": active_payload,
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
                    if self._active_trip is not None:
                        self._active_trip["single_odo_km"] = odo_km
                else:
                    self._active_trip.pop("single_odo_km", None)
                self._cancel_task(self._trip_close_task)
                self._trip_close_task = self.hass.async_create_task(self._delayed_finish_trip(20 * 60))
        if self._active_climate is not None:
            c_start_odo = _safe_float(self._active_climate.get("start_odo"))
            if c_start_odo is not None and (odo_km - c_start_odo) >= 0.3:
                self._cancel_task(self._climate_close_task)
                self._climate_close_task = None
                self.hass.async_create_task(self._finish_climate_session(use_stationary_soc=True))
        if self._active_standby is not None:
            sb_start_odo = _safe_float(self._active_standby.get("start_odo"))
            if sb_start_odo is not None and (odo_km - sb_start_odo) >= 0.3:
                self.hass.async_create_task(self._finish_standby_session())
        self._sync_sub_odo_with_raw(odo_km)
        self._update_sub_soc_from_odometer(odo_km)
        self._record_active_trip_node()
        self._last_odo_val = odo_km

    # ------------------------------------------------------------------
    # Sub-Odometer Calibration (~100-250 m accuracy, zero long-term drift)
    # & Hybrid Smartphone GPS Tracking (with automatic fallback to Car GPS)
    # ------------------------------------------------------------------
    def _init_sub_odo(self) -> bool:
        """Initialize persistent Sub-Odometer from vehicle odometer sensor."""
        raw_km = self.get_odometer_km()
        if raw_km is None or raw_km <= 0.0:
            return False
        s = self.storage.settings
        dirty = False

        has_dec = abs(raw_km - round(raw_km)) > 0.02
        if has_dec and not s.get("sub_odo_has_native_decimals"):
            s["sub_odo_has_native_decimals"] = True
            dirty = True

        est = _safe_float(s.get("sub_odo_km"))
        if s.get("sub_odo_has_native_decimals"):
            new_est = round(float(raw_km), 3)
            if est is None or abs(est - new_est) > 0.01:
                s["sub_odo_km"] = new_est
                s["sub_odo_last_raw"] = new_est
                dirty = True
            return dirty

        if est is None or est < raw_km - 0.1 or est > raw_km + 1.1:
            s["sub_odo_km"] = round(float(raw_km) + 0.5, 3)
            s["sub_odo_last_raw"] = round(float(raw_km), 3)
            dirty = True
        elif s.get("sub_odo_last_raw") is None:
            s["sub_odo_last_raw"] = round(float(raw_km), 3)
            dirty = True
        return dirty

    def _sync_sub_odo_with_raw(self, raw_km: float | None) -> None:
        """Keep persistent Sub-Odometer anchored within the integer floor interval [K, K + 0.99]."""
        if raw_km is None or raw_km <= 0.0:
            return
        s = self.storage.settings
        if abs(raw_km - round(raw_km)) > 0.02:
            s["sub_odo_has_native_decimals"] = True
        if s.get("sub_odo_has_native_decimals"):
            s["sub_odo_km"] = round(float(raw_km), 3)
            s["sub_odo_last_raw"] = round(float(raw_km), 3)
            return

        prev_raw = _safe_float(s.get("sub_odo_last_raw"))
        est = _safe_float(s.get("sub_odo_km"))
        if est is None:
            s["sub_odo_km"] = round(float(raw_km) + 0.5, 3)
        elif prev_raw is not None and raw_km > prev_raw + 0.5:
            # Just crossed an integer km threshold: if we haven't already exceeded it via GPS, anchor at K + 0.05
            if est < raw_km:
                s["sub_odo_km"] = round(float(raw_km) + 0.05, 3)
            elif est > raw_km + 0.99:
                s["sub_odo_km"] = round(float(raw_km) + 0.95, 3)
        else:
            if est < raw_km:
                s["sub_odo_km"] = round(float(raw_km) + 0.05, 3)
            elif est > raw_km + 0.99:
                s["sub_odo_km"] = round(float(raw_km) + 0.95, 3)
        s["sub_odo_last_raw"] = round(float(raw_km), 3)

    def get_sub_odometer_km(self) -> float | None:
        """Return calibrated fractional odometer in km (native decimals or persistent Sub-Odometer)."""
        raw_km = self.get_odometer_km()
        s = self.storage.settings
        if not self.sub_odometer_enabled:
            return round(raw_km, 2) if raw_km is not None else None
        if raw_km is None:
            est_only = _safe_float(s.get("sub_odo_km"))
            return round(est_only, 2) if est_only is not None else None
        if abs(raw_km - round(raw_km)) > 0.02 or s.get("sub_odo_has_native_decimals"):
            s["sub_odo_has_native_decimals"] = True
            s["sub_odo_km"] = round(float(raw_km), 3)
            return round(float(raw_km), 2)

        est = _safe_float(s.get("sub_odo_km"))
        if est is None or est < raw_km - 0.5 or est > raw_km + 1.5:
            est = float(raw_km) + 0.5
            s["sub_odo_km"] = round(est, 3)
            s["sub_odo_last_raw"] = round(float(raw_km), 3)

        # If actively driving with live phone GPS, add live phone distance since last integer anchor
        if self._active_trip is not None and self._active_trip.get("phone_gps_km", 0.0) > 0.05:
            start_sub = _safe_float(self._active_trip.get("start_sub_km"))
            if start_sub is not None:
                live_proj = start_sub + float(self._active_trip["phone_gps_km"])
                if raw_km - 0.15 <= live_proj <= raw_km + 1.15:
                    est = max(float(raw_km), min(float(raw_km) + 0.99, live_proj))

        est = max(float(raw_km), min(float(raw_km) + 0.99, est))
        return round(est, 2)

    @staticmethod
    def _calibrate_trip_distance_with_odometer(
        start_raw_km: float,
        end_raw_km: float,
        start_sub_km: float | None,
        candidate_dist_km: float | None,
        has_native_decimals: bool = False,
    ) -> tuple[float, float, str]:
        """Reconcile a high-precision GPS or OSRM distance against the vehicle's integer odometer without drift.

        Returns (calibrated_dist_km, new_end_sub_km, distance_source).
        """
        raw_delta = max(0.0, float(end_raw_km) - float(start_raw_km))
        if has_native_decimals:
            return (round(raw_delta, 2), round(float(end_raw_km), 3), "odometer_exact")

        s_sub = (
            float(start_sub_km)
            if (start_sub_km is not None and float(start_raw_km) - 0.1 <= float(start_sub_km) <= float(start_raw_km) + 1.05)
            else float(start_raw_km) + 0.5
        )
        s_sub = max(float(start_raw_km), min(float(start_raw_km) + 0.99, s_sub))

        if candidate_dist_km is not None and float(candidate_dist_km) > 0.05:
            cand = float(candidate_dist_km)
            proj_end = s_sub + cand
            # Hard plausibility window: integer floor odometer K_end covers [K_end, K_end + 0.99].
            # Allow +/- 0.25 km tolerance for GPS/map variance before clamping into [K_end, K_end + 0.99].
            if float(end_raw_km) - 0.25 <= proj_end <= float(end_raw_km) + 1.24:
                end_sub = max(float(end_raw_km), min(float(end_raw_km) + 0.99, proj_end))
                cal_dist = max(0.0, end_sub - s_sub)
                # Keep raw candidate precision if inside interval; otherwise use clamped delta
                return (round(cal_dist, 1), round(end_sub, 3), "calibrated")

        # Fallback: candidate diverged too far (e.g. round trip without waypoints, GPS loss, or major detour)
        if raw_delta > 0.0:
            end_sub = max(float(end_raw_km), min(float(end_raw_km) + 0.99, s_sub + raw_delta))
            return (round(raw_delta, 1), round(end_sub, 3), "odometer_fallback")
        return (0.0, round(s_sub, 3), "odometer_fallback")

    async def _async_osrm_best_distance_km(
        self,
        track: list[list[float]],
        target_odo_delta_km: float | None = None,
    ) -> float | None:
        """Query free OSRM routing (alternatives=3) to estimate road distance within ~100-250 m when no phone GPS ran."""
        if not isinstance(track, list) or len(track) < 2:
            return None
        # Downsample cleanly to <= 18 waypoints for OSRM URL length
        pts: list[list[float]] = [track[0]]
        for p in track[1:-1]:
            if self._haversine_meters(pts[-1][0], pts[-1][1], p[0], p[1]) >= 150.0:
                pts.append(p)
        if self._haversine_meters(pts[-1][0], pts[-1][1], track[-1][0], track[-1][1]) >= 25.0 or len(pts) == 1:
            pts.append(track[-1])
        else:
            pts[-1] = track[-1]
        if len(pts) > 18:
            step = (len(pts) - 1) / 17.0
            pts = [pts[round(i * step)] for i in range(18)]

        # Guard against start == end with only 2 points (round trip without intermediate waypoints)
        if len(pts) == 2 and self._haversine_meters(pts[0][0], pts[0][1], pts[1][0], pts[1][1]) < 80.0:
            return None

        coord_str = ";".join(f"{p[1]:.5f},{p[0]:.5f}" for p in pts)
        alts = "3" if len(pts) <= 4 else "false"
        url = f"https://router.project-osrm.org/route/v1/driving/{coord_str}?overview=false&alternatives={alts}"
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=8) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): OSRM distance lookup skipped: %s", self.vehicle_name, err)
            return None

        routes = data.get("routes") if isinstance(data, dict) else None
        if not isinstance(routes, list) or not routes:
            return None

        dists = [
            float(r["distance"]) / 1000.0
            for r in routes
            if isinstance(r, dict) and _safe_float(r.get("distance")) is not None and float(r["distance"]) > 50.0
        ]
        if not dists:
            return None
        if target_odo_delta_km is not None and target_odo_delta_km >= 0.0 and len(dists) > 1:
            # Pick the alternative route closest to the vehicle's actual integer odometer jump
            # (naturally resolves typical shortcuts & detours!)
            best = min(dists, key=lambda d: abs(d - (target_odo_delta_km + 0.0)))
            return round(best, 3)
        return round(dists[0], 3)

    async def _async_osrm_segment_route(
        self,
        p_start: list[float],
        p_end: list[float],
    ) -> tuple[list[list[float]], float] | None:
        """Fetch OSRM road geometry & distance (km) for a single GPS gap [p_start -> p_end]."""
        coord_str = f"{p_start[1]:.5f},{p_start[0]:.5f};{p_end[1]:.5f},{p_end[0]:.5f}"
        url = (
            f"https://router.project-osrm.org/route/v1/driving/{coord_str}"
            "?overview=simplified&geometries=geojson"
        )
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=8) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): OSRM gap bridge failed: %s", self.vehicle_name, err)
            return None

        routes = data.get("routes") if isinstance(data, dict) else None
        if not isinstance(routes, list) or not routes:
            return None
        r0 = routes[0]
        dist_m = _safe_float(r0.get("distance"))
        coords = (r0.get("geometry") or {}).get("coordinates") if isinstance(r0.get("geometry"), dict) else None
        if dist_m is None or not isinstance(coords, list) or len(coords) < 2:
            return None
        latlngs = [[round(float(lo_la[1]), 5), round(float(lo_la[0]), 5)] for lo_la in coords if len(lo_la) >= 2]
        if len(latlngs) < 2:
            return None
        return (latlngs, round(float(dist_m) / 1000.0, 4))

    async def _async_bridge_track_gaps_osrm(
        self,
        points: list[list[float]],
        gap_threshold_m: float = 800.0,
        max_gaps: int = 8,
    ) -> tuple[list[list[float]], float, int]:
        """Selectively close GPS transmission/tunnel gaps via OSRM while preserving all recorded GPS segments.

        Returns (bridged_points, extra_distance_km, bridged_gap_count).
        """
        if not isinstance(points, list) or len(points) < 2:
            return (list(points or []), 0.0, 0)

        # Identify gaps exceeding gap_threshold_m (or adaptive 4x median if > 600 m for dense tracks)
        step_dists = [
            self._haversine_meters(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1])
            for i in range(len(points) - 1)
        ]
        sorted_steps = sorted(step_dists)
        median_step = sorted_steps[len(sorted_steps) // 2] if sorted_steps else 0.0
        eff_thresh = gap_threshold_m
        if median_step > 0.0 and median_step < 150.0:
            eff_thresh = min(gap_threshold_m, max(600.0, median_step * 5.0))

        gap_indices = [
            i for i, d in enumerate(step_dists)
            if d >= eff_thresh and d <= 80000.0
        ]
        if not gap_indices or len(gap_indices) > max_gaps:
            return (list(points), 0.0, 0)

        gap_set = set(gap_indices)
        out: list[list[float]] = [points[0]]
        extra_km = 0.0
        bridged_count = 0

        for i in range(len(points) - 1):
            a = points[i]
            b = points[i + 1]
            if i in gap_set:
                direct_km = step_dists[i] / 1000.0
                routed = await self._async_osrm_segment_route(a, b)
                if routed is not None:
                    seg_pts, osrm_km = routed
                    # Sanity check: reject absurd OSRM detours (> 3x direct line + 2 km)
                    if osrm_km >= direct_km * 0.85 and osrm_km <= max(direct_km * 3.0 + 2.0, direct_km + 5.0):
                        for sp in seg_pts[1:-1]:
                            out.append(sp)
                        extra_km += max(0.0, osrm_km - direct_km)
                        bridged_count += 1
            out.append(b)

        return (out, round(extra_km, 4), bridged_count)

    @staticmethod
    def _classify_osrm_step(step: dict[str, Any]) -> str:
        """Classify an OSRM route/match step into 'm' (motorway), 'r' (rural), or 'u' (urban)."""
        dist_m = float(step.get("distance") or 0.0)
        dur_s = float(step.get("duration") or 0.0)
        spd_kmh = ((dist_m / 1000.0) / (dur_s / 3600.0)) if dur_s > 0.0 else 0.0
        ref = str(step.get("ref") or "").strip()
        intersections = step.get("intersections") if isinstance(step.get("intersections"), list) else []
        has_motorway_class = any(
            isinstance(inter, dict)
            and isinstance(inter.get("classes"), list)
            and "motorway" in inter["classes"]
            for inter in intersections
        )
        is_motorway_ref = bool(re.search(r"(?:^|[\s;,/])A\s*\d+", ref, flags=re.IGNORECASE))
        is_highway_ref = bool(re.search(r"(?:^|[\s;,/])[BLK]\s*\d+", ref, flags=re.IGNORECASE))
        if (has_motorway_class and (spd_kmh >= 72.0 or dist_m >= 450.0)) or (is_motorway_ref and spd_kmh >= 65.0) or (spd_kmh >= 96.0 and dist_m >= 400.0):
            return "m"
        if spd_kmh >= 55.0 or (is_highway_ref and spd_kmh >= 48.0 and dist_m >= 450.0):
            return "r"
        return "u"

    @staticmethod
    def _smooth_compact_road_segs(raw_segs: list[list[Any]]) -> list[list[Any]]:
        """Merge adjacent road-class segments and remove tiny <250 m interior glitches."""
        if not raw_segs:
            return []

        def _merge(arr: list[list[Any]]) -> list[list[Any]]:
            out: list[list[Any]] = []
            for cat, km in arr:
                kf = float(km or 0.0)
                if kf <= 0.005:
                    continue
                if out and out[-1][0] == cat:
                    out[-1][1] += kf
                else:
                    out.append([cat, kf])
            return out

        segs = _merge(raw_segs)
        for _ in range(2):
            if len(segs) < 3:
                break
            nxt: list[list[Any]] = []
            for i, (cat, km) in enumerate(segs):
                if 0 < i < len(segs) - 1 and km < 0.25 and segs[i - 1][0] == segs[i + 1][0]:
                    if nxt:
                        nxt[-1][1] += km
                    else:
                        nxt.append([segs[i + 1][0], km])
                else:
                    nxt.append([cat, km])
            segs = _merge(nxt)
        if len(segs) >= 2 and segs[0][1] < 0.08:
            segs[1][1] += segs[0][1]
            segs.pop(0)
        if len(segs) >= 2 and segs[-1][1] < 0.08:
            segs[-2][1] += segs[-1][1]
            segs.pop()
        return [[c, round(float(k), 3)] for c, k in _merge(segs)]

    async def _async_osrm_match_chunk(
        self,
        samples: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        """Call OSRM /match/v1/driving/ on a single chunk (<= 85 GPS samples with timestamps & radiuses)."""
        if len(samples) < 2:
            return None
        coord_str = ";".join(f"{float(s['lon']):.5f},{float(s['lat']):.5f}" for s in samples)
        radii: list[str] = []
        ts_vals: list[int] = []
        prev_t = 0
        for s in samples:
            raw_acc = _safe_float(s.get("acc"))
            rad = int(round(max(15.0, min(50.0, raw_acc if raw_acc is not None else 25.0))))
            radii.append(str(rad))
            t_int = int(round(float(s.get("ts") or 0)))
            if t_int <= prev_t:
                t_int = prev_t + 1
            prev_t = t_int
            ts_vals.append(t_int)

        params = (
            f"overview=full&geometries=geojson&steps=true&gaps=ignore&tidy=true"
            f"&radiuses={';'.join(radii)}&timestamps={';'.join(str(t) for t in ts_vals)}"
        )
        url = f"https://router.project-osrm.org/match/v1/driving/{coord_str}?{params}"
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=10) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): OSRM match chunk failed: %s", self.vehicle_name, err)
            return None

        if not isinstance(data, dict) or data.get("code") != "Ok":
            return None
        matchings = data.get("matchings")
        if not isinstance(matchings, list) or not matchings:
            return None

        coords_out: list[list[float]] = []
        dist_m_total = 0.0
        raw_road_segs: list[list[Any]] = []
        for m in matchings:
            if not isinstance(m, dict):
                continue
            dist_m_total += float(m.get("distance") or 0.0)
            geom = m.get("geometry") if isinstance(m.get("geometry"), dict) else {}
            g_coords = geom.get("coordinates") if isinstance(geom.get("coordinates"), list) else []
            for lo_la in g_coords:
                if isinstance(lo_la, (list, tuple)) and len(lo_la) >= 2:
                    pt = [round(float(lo_la[1]), 5), round(float(lo_la[0]), 5)]
                    if not coords_out or abs(coords_out[-1][0] - pt[0]) > 0.00003 or abs(coords_out[-1][1] - pt[1]) > 0.00003:
                        coords_out.append(pt)
            for leg in (m.get("legs") or []):
                if not isinstance(leg, dict):
                    continue
                for step in (leg.get("steps") or []):
                    if not isinstance(step, dict):
                        continue
                    sd = float(step.get("distance") or 0.0)
                    if sd >= 1.0:
                        raw_road_segs.append([self._classify_osrm_step(step), sd / 1000.0])

        if len(coords_out) < 2 or dist_m_total <= 20.0:
            return None
        return {
            "coords": coords_out,
            "distance_km": dist_m_total / 1000.0,
            "road_segs": raw_road_segs,
        }

    async def _async_map_match_track_osrm(
        self,
        samples: list[dict[str, Any]],
        raw_dist_km: float,
        raw_odo_delta_km: float,
    ) -> dict[str, Any] | None:
        """Snap a recorded GPS sample list onto real roads via chunked OSRM /match/v1/driving/ with plausibility checks."""
        if not self.osrm_map_matching or not isinstance(samples, list) or len(samples) < 4:
            return None

        # Pre-decimate samples closer than 15 m (keeping first & last) to minimize chunks & jitter
        filtered: list[dict[str, Any]] = [samples[0]]
        for s in samples[1:-1]:
            prev = filtered[-1]
            if self._haversine_meters(float(prev["lat"]), float(prev["lon"]), float(s["lat"]), float(s["lon"])) >= 15.0:
                filtered.append(s)
        last_s = samples[-1]
        if self._haversine_meters(float(filtered[-1]["lat"]), float(filtered[-1]["lon"]), float(last_s["lat"]), float(last_s["lon"])) >= 5.0 or len(filtered) == 1:
            filtered.append(last_s)
        else:
            filtered[-1] = last_s

        if len(filtered) < 3:
            return None

        # Split into overlapping chunks (<= 75 points each, overlap 4 points; max 6 chunks to stay polite)
        chunk_size = 75
        overlap = 4
        if len(filtered) > (chunk_size - overlap) * 6 + overlap:
            # Evenly downsample to fit within 6 chunks (~430 samples)
            target_n = (chunk_size - overlap) * 6 + overlap
            step = (len(filtered) - 1) / float(target_n - 1)
            filtered = [filtered[round(i * step)] for i in range(target_n)]

        chunks: list[list[dict[str, Any]]] = []
        idx = 0
        while idx < len(filtered):
            end = min(len(filtered), idx + chunk_size)
            chunk = filtered[idx:end]
            if len(chunk) >= 2:
                chunks.append(chunk)
            if end >= len(filtered):
                break
            idx = max(idx + 1, end - overlap)

        stitched_coords: list[list[float]] = []
        all_road_segs: list[list[Any]] = []
        total_matched_km = 0.0

        for ci, chunk in enumerate(chunks):
            if ci > 0:
                await asyncio.sleep(0.30)
            res = await self._async_osrm_match_chunk(chunk)
            if not res:
                return None

            c_coords: list[list[float]] = res["coords"]
            c_dist_km = float(res["distance_km"])

            # Compute raw chord length of this chunk for per-chunk sanity check
            chunk_raw_km = sum(
                self._haversine_meters(
                    float(chunk[k]["lat"]), float(chunk[k]["lon"]),
                    float(chunk[k + 1]["lat"]), float(chunk[k + 1]["lon"]),
                )
                for k in range(len(chunk) - 1)
            ) / 1000.0
            if chunk_raw_km > 0.2 and (c_dist_km > chunk_raw_km * 1.85 + 1.5 or c_dist_km < chunk_raw_km * 0.55):
                return None

            if ci == 0:
                stitched_coords.extend(c_coords)
                total_matched_km += c_dist_km
                all_road_segs.extend(res["road_segs"])
            else:
                # Trim overlapping prefix in c_coords nearest to last stitched coordinate
                anchor = stitched_coords[-1]
                best_j = 0
                best_d = float("inf")
                search_lim = min(len(c_coords), 40)
                for j in range(search_lim):
                    d = self._haversine_meters(anchor[0], anchor[1], c_coords[j][0], c_coords[j][1])
                    if d < best_d:
                        best_d = d
                        best_j = j
                # Subtract approximate overlap distance from chunk total
                ov_km = sum(
                    self._haversine_meters(c_coords[k][0], c_coords[k][1], c_coords[k + 1][0], c_coords[k + 1][1])
                    for k in range(best_j)
                ) / 1000.0
                for pt in c_coords[best_j + 1 :]:
                    if not stitched_coords or abs(stitched_coords[-1][0] - pt[0]) > 0.00003 or abs(stitched_coords[-1][1] - pt[1]) > 0.00003:
                        stitched_coords.append(pt)
                total_matched_km += max(0.0, c_dist_km - ov_km)
                all_road_segs.extend(res["road_segs"])

        if len(stitched_coords) < 2 or total_matched_km <= 0.15:
            return None

        # Global plausibility check against raw GPS distance and vehicle odometer
        ref_km = raw_odo_delta_km if raw_odo_delta_km >= 1.0 else raw_dist_km
        if ref_km >= 0.8:
            if abs(total_matched_km - ref_km) > max(1.5, ref_km * 0.22):
                return None

        smooth_segs = self._smooth_compact_road_segs(all_road_segs)
        u_km = sum(k for c, k in smooth_segs if c == "u")
        r_km = sum(k for c, k in smooth_segs if c == "r")
        m_km = sum(k for c, k in smooth_segs if c == "m")
        seg_tot = u_km + r_km + m_km
        breakdown = None
        if seg_tot > 0.1:
            scale = total_matched_km / seg_tot
            breakdown = {
                "urban": round(u_km * scale, 2),
                "rural": round(r_km * scale, 2),
                "motorway": round(m_km * scale, 2),
            }

        return {
            "track": stitched_coords,
            "distance_km": round(total_matched_km, 4),
            "road_segments": smooth_segs,
            "road_breakdown": breakdown,
        }

    # ------------------------------------------------------------------
    # Elevation Profile (Open-Meteo Elevation API) & Elevation-Adjusted Consumption
    # ------------------------------------------------------------------
    @staticmethod
    def _compute_elevation_metrics(
        elev_samples: list[dict[str, float]],
        total_km: float,
        actual_cons_kwh_100: float | None,
        vehicle_weight_kg: float = DEFAULT_VEHICLE_WEIGHT_KG,
    ) -> dict[str, Any] | None:
        """Compute +hm / -hm with 2.5 m DEM jitter hysteresis and physics-based elevation-adjusted consumption."""
        if not elev_samples or len(elev_samples) < 2:
            return None
        alts = [float(p["m"]) for p in elev_samples]
        gain_m = 0.0
        loss_m = 0.0
        ref_alt = alts[0]
        hysteresis_m = 2.5
        for alt in alts[1:]:
            diff = alt - ref_alt
            if diff >= hysteresis_m:
                gain_m += diff
                ref_alt = alt
            elif diff <= -hysteresis_m:
                loss_m += -diff
                ref_alt = alt
        # Account for remaining net difference at trip end
        tail_diff = alts[-1] - ref_alt
        if tail_diff > 0.0:
            gain_m += tail_diff
        elif tail_diff < 0.0:
            loss_m += -tail_diff

        net_m = alts[-1] - alts[0]
        mass_kg = max(900.0, min(4000.0, float(vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG)))
        g_acc = 9.81
        eta_drive = 0.88
        eta_regen = 0.70

        e_up_kwh = (mass_kg * g_acc * gain_m) / (3_600_000.0 * eta_drive)
        e_down_kwh = (mass_kg * g_acc * loss_m * eta_regen) / 3_600_000.0
        delta_kwh = round(e_up_kwh - e_down_kwh, 2)

        delta_kwh_100 = round((delta_kwh / total_km) * 100.0, 1) if total_km >= 0.4 else 0.0
        adj_cons: float | None = None
        if actual_cons_kwh_100 is not None and actual_cons_kwh_100 > 0.0 and total_km >= 0.4:
            cand = float(actual_cons_kwh_100) - delta_kwh_100
            adj_cons = round(max(6.0, min(55.0, cand)), 1)

        out: dict[str, Any] = {
            "elevationProfile": [{"km": round(float(p["km"]), 2), "m": round(float(p["m"]), 1)} for p in elev_samples],
            "elevGainM": round(gain_m),
            "elevLossM": round(loss_m),
            "elevNetM": round(net_m),
            "elevMinM": round(min(alts)),
            "elevMaxM": round(max(alts)),
            "elevDeltaKwh": delta_kwh,
            "elevDeltaKwh100": delta_kwh_100,
        }
        if adj_cons is not None:
            out["elevAdjustedCons"] = adj_cons
        return out

    async def _async_fetch_elevation_profile(
        self,
        track: list[list[float]],
        total_km: float,
        actual_cons_kwh_100: float | None = None,
    ) -> dict[str, Any] | None:
        """Query free Open-Meteo Elevation API along a GPS track (<= 36 evenly spaced points)."""
        if not isinstance(track, list) or len(track) < 2:
            return None

        # Compute cumulative haversine distances along the track
        cum_m: list[float] = [0.0]
        for i in range(1, len(track)):
            d = self._haversine_meters(float(track[i - 1][0]), float(track[i - 1][1]), float(track[i][0]), float(track[i][1]))
            cum_m.append(cum_m[-1] + d)
        track_total_m = cum_m[-1]
        if track_total_m < 80.0:
            return None

        # Interpolate <= 36 evenly spaced sample coordinates along the polyline
        n_pts = max(8, min(36, int(round(max(total_km, track_total_m / 1000.0) * 1.4)) + 4))
        sample_coords: list[tuple[float, float, float]] = []  # (lat, lon, km_mark)
        eff_total_km = total_km if total_km > 0.2 else (track_total_m / 1000.0)
        seg_i = 0
        for k in range(n_pts):
            frac = k / float(n_pts - 1)
            target_m = frac * track_total_m
            while seg_i < len(cum_m) - 2 and cum_m[seg_i + 1] < target_m:
                seg_i += 1
            seg_len = max(0.001, cum_m[seg_i + 1] - cum_m[seg_i])
            t = max(0.0, min(1.0, (target_m - cum_m[seg_i]) / seg_len))
            la = float(track[seg_i][0]) + t * (float(track[seg_i + 1][0]) - float(track[seg_i][0]))
            lo = float(track[seg_i][1]) + t * (float(track[seg_i + 1][1]) - float(track[seg_i][1]))
            sample_coords.append((round(la, 5), round(lo, 5), round(frac * eff_total_km, 2)))

        lat_str = ",".join(f"{c[0]:.5f}" for c in sample_coords)
        lon_str = ",".join(f"{c[1]:.5f}" for c in sample_coords)
        url = f"{OPEN_METEO_ELEVATION_URL}?latitude={lat_str}&longitude={lon_str}"
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=10) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): Open-Meteo elevation fetch failed: %s", self.vehicle_name, err)
            return None

        elevs = data.get("elevation") if isinstance(data, dict) else None
        if not isinstance(elevs, list) or len(elevs) != len(sample_coords):
            return None

        elev_samples: list[dict[str, float]] = []
        for (_, _, km_m), raw_e in zip(sample_coords, elevs):
            ev = _safe_float(raw_e)
            if ev is not None and -500.0 <= ev <= 6000.0:
                elev_samples.append({"km": km_m, "m": ev})

        return self._compute_elevation_metrics(
            elev_samples,
            eff_total_km,
            actual_cons_kwh_100,
            vehicle_weight_kg=self.vehicle_weight_kg,
        )

    def _distribute_parent_elevation_and_roads_to_legs(self, trip: dict[str, Any]) -> bool:
        """Slice a merged trip's elevationProfile & OSRM roadSegments cleanly down onto its individual legs."""
        legs = trip.get("legs")
        if not isinstance(legs, list) or len(legs) < 2:
            return False
        changed = False
        tot_leg_km = sum(max(0.0, float(lg.get("km") or 0.0)) for lg in legs if isinstance(lg, dict))
        if tot_leg_km <= 0.2:
            return False

        # 1. Distribute elevationProfile onto legs that lack elevAdjustedCons
        ep = trip.get("elevationProfile")
        if isinstance(ep, list) and len(ep) >= 2:
            cum_km = 0.0
            for lg in legs:
                if not isinstance(lg, dict):
                    continue
                lg_km = max(0.0, float(lg.get("km") or 0.0))
                if lg_km < 0.3:
                    cum_km += lg_km
                    continue
                if _safe_float(lg.get("elevAdjustedCons")) is None or not (isinstance(lg.get("elevationProfile"), list) and len(lg["elevationProfile"]) >= 2):
                    n_pts = max(6, min(24, int(round(lg_km * 0.4)) + 6))
                    lg_ep: list[dict[str, float]] = []
                    for i in range(n_pts):
                        local_km = (i / float(n_pts - 1)) * lg_km
                        alt = self._interp_elevation_at_km(ep, cum_km + local_km, tot_leg_km)
                        if alt is not None:
                            lg_ep.append({"km": round(local_km, 2), "m": round(alt, 1)})
                    if len(lg_ep) >= 2:
                        lg_cons = _safe_float(lg.get("consumption"))
                        lg_elev = self._compute_elevation_metrics(
                            lg_ep, lg_km, lg_cons, vehicle_weight_kg=self.vehicle_weight_kg
                        )
                        if lg_elev:
                            lg.update(lg_elev)
                            changed = True
                cum_km += lg_km

        # 2. Distribute street-level OSRM roadSegments onto legs
        rsegs = trip.get("roadSegments")
        if isinstance(rsegs, list) and len(rsegs) >= 1:
            clean_segs: list[tuple[str, float]] = []
            for seg in rsegs:
                if isinstance(seg, (list, tuple)) and len(seg) >= 2:
                    c_code = str(seg[0] or "").lower()
                    d_v = max(0.0, float(_safe_float(seg[1]) or 0.0))
                    if c_code in ("u", "r", "m") and d_v > 0.005:
                        clean_segs.append((c_code, d_v))
            seg_tot = sum(d for _, d in clean_segs)
            if seg_tot > 0.1:
                scale = tot_leg_km / seg_tot
                scaled_segs = [(c, d * scale) for c, d in clean_segs]
                s_idx = 0
                s_rem = scaled_segs[0][1] if scaled_segs else 0.0
                for lg in legs:
                    if not isinstance(lg, dict):
                        continue
                    lg_km = max(0.0, float(lg.get("km") or 0.0))
                    if lg_km <= 0.05:
                        continue
                    lg_segs: list[list[Any]] = []
                    need = lg_km
                    while need > 1e-4 and s_idx < len(scaled_segs):
                        cat = scaled_segs[s_idx][0]
                        take = min(need, s_rem)
                        if take > 0.005:
                            if lg_segs and lg_segs[-1][0] == cat:
                                lg_segs[-1][1] = round(float(lg_segs[-1][1]) + take, 3)
                            else:
                                lg_segs.append([cat, round(take, 3)])
                        need -= take
                        s_rem -= take
                        if s_rem <= 1e-4:
                            s_idx += 1
                            s_rem = scaled_segs[s_idx][1] if s_idx < len(scaled_segs) else 0.0
                    if lg_segs and not (isinstance(lg.get("roadSegments"), list) and len(lg["roadSegments"]) >= 1):
                        lg["roadSegments"] = lg_segs
                        su = sum(float(k) for c, k in lg_segs if c == "u")
                        sr = sum(float(k) for c, k in lg_segs if c == "r")
                        sm = sum(float(k) for c, k in lg_segs if c == "m")
                        lg["roadClassBreakdown"] = {
                            "urban": round(su, 2),
                            "rural": round(sr, 2),
                            "motorway": round(sm, 2),
                        }
                        changed = True
        return changed

    async def async_enrich_trip_elevation(
        self,
        trip_id: str,
        fallback_track: list[Any] | None = None,
        road_segments: list[Any] | None = None,
    ) -> dict[str, Any] | None:
        """Fetch and persist elevation profile + OSRM roadSegments for a stored trip (or leg) and recompute scores."""
        tid = str(trip_id or "").strip()
        if not tid:
            return None
        target = next((t for t in self.storage.trips if self._trip_id_str(t) == tid), None)
        parent_trip: dict[str, Any] | None = None
        if not target:
            for t in self.storage.trips:
                legs = t.get("legs")
                if isinstance(legs, list):
                    for lg in legs:
                        if isinstance(lg, dict) and self._trip_id_str(lg) == tid:
                            target = lg
                            parent_trip = t
                            break
                if target:
                    break
        if not target:
            return None

        changed = False
        km = float(target.get("km") or 0.0)

        # 1. Persist OSRM street-level roadSegments if provided by the frontend route calculation
        if isinstance(road_segments, list) and len(road_segments) >= 1 and km >= 0.3:
            clean_rs: list[list[Any]] = []
            su = sr = sm = 0.0
            for seg in road_segments:
                if isinstance(seg, (list, tuple)) and len(seg) >= 2:
                    c_code = str(seg[0] or "").strip().lower()[:1]
                    d_v = max(0.0, float(_safe_float(seg[1]) or 0.0))
                    if c_code in ("u", "r", "m") and d_v > 0.005:
                        clean_rs.append([c_code, round(d_v, 3)])
                        if c_code == "u":
                            su += d_v
                        elif c_code == "r":
                            sr += d_v
                        elif c_code == "m":
                            sm += d_v
            stot = su + sr + sm
            if stot > 0.1 and clean_rs:
                sc_r = km / stot
                new_bd = {
                    "urban": round(su * sc_r, 2),
                    "rural": round(sr * sc_r, 2),
                    "motorway": round(sm * sc_r, 2),
                }
                if target.get("roadClassBreakdown") != new_bd or not target.get("roadSegments"):
                    target["roadSegments"] = clean_rs
                    target["roadClassBreakdown"] = new_bd
                    changed = True

        # 2. Fetch Open-Meteo elevation profile if not yet present
        has_ep = isinstance(target.get("elevationProfile"), list) and len(target["elevationProfile"]) >= 2
        if not has_ep:
            src_track = fallback_track if (isinstance(fallback_track, list) and len(fallback_track) >= 2) else target.get("track")
            if isinstance(src_track, list) and len(src_track) >= 2:
                clean_track: list[list[float]] = []
                for p in src_track:
                    if isinstance(p, (list, tuple)) and len(p) >= 2:
                        la, lo = _safe_float(p[0]), _safe_float(p[1])
                        if la is not None and lo is not None:
                            clean_track.append([la, lo])
                if len(clean_track) >= 2:
                    cons = _safe_float(target.get("consumption"))
                    elev_data = await self._async_fetch_elevation_profile(clean_track, km, cons)
                    if elev_data:
                        target.update(elev_data)
                        self._recompute_trip_profile_with_elevation(target)
                        changed = True

        # 3. Always propagate parent elevation & roadSegments down to individual legs of a merged trip
        if isinstance(target.get("legs"), list) and len(target["legs"]) >= 2:
            if self._distribute_parent_elevation_and_roads_to_legs(target):
                changed = True

        if not changed and not has_ep:
            return None

        if changed:
            self._recompute_all_efficiency_scores()
            await self.storage.async_save()
            self.notify_listeners()
        return parent_trip or target

    @staticmethod
    def _simplify_track_dp(
        points: list[list[float]],
        max_points: int = 280,
        max_segment_m: float = 950.0,
    ) -> list[list[float]]:
        """Douglas-Peucker polyline simplification keeping curves, turns & max segment spacing within max_points."""
        if not points or len(points) <= max_points:
            return list(points)

        def _perp_dist_deg(pt: list[float], a: list[float], b: list[float]) -> float:
            dx = b[0] - a[0]
            dy = b[1] - a[1]
            if abs(dx) < 1e-12 and abs(dy) < 1e-12:
                return math.hypot(pt[0] - a[0], pt[1] - a[1])
            t = max(0.0, min(1.0, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / (dx * dx + dy * dy)))
            proj_x = a[0] + t * dx
            proj_y = a[1] + t * dy
            return math.hypot(pt[0] - proj_x, pt[1] - proj_y)

        def _dp(pts: list[list[float]], eps: float, seg_cap_m: float) -> list[list[float]]:
            if len(pts) <= 2:
                return list(pts)
            stack: list[tuple[int, int]] = [(0, len(pts) - 1)]
            keep = [False] * len(pts)
            keep[0] = True
            keep[-1] = True
            while stack:
                s_i, e_i = stack.pop()
                if e_i <= s_i + 1:
                    continue
                max_d = -1.0
                max_idx = -1
                a = pts[s_i]
                b = pts[e_i]
                for i in range(s_i + 1, e_i):
                    d = _perp_dist_deg(pts[i], a, b)
                    if d > max_d:
                        max_d = d
                        max_idx = i
                if max_d > eps and max_idx > s_i:
                    keep[max_idx] = True
                    stack.append((s_i, max_idx))
                    stack.append((max_idx, e_i))
                elif seg_cap_m > 0.0:
                    # Keep straight highway stretches from collapsing into artificial >1.5 km gaps
                    chord_m = EvCockpitManager._haversine_meters(a[0], a[1], b[0], b[1])
                    if chord_m > seg_cap_m:
                        mid_idx = (s_i + e_i) // 2
                        if s_i < mid_idx < e_i:
                            keep[mid_idx] = True
                            stack.append((s_i, mid_idx))
                            stack.append((mid_idx, e_i))
            return [pts[i] for i, k in enumerate(keep) if k]

        # Adaptive tolerance: start around ~11 m (0.0001 deg) and widen gently until <= max_points
        eps = 0.0001
        seg_cap = max_segment_m
        simplified = _dp(points, eps, seg_cap)
        for step_i in range(8):
            if len(simplified) <= max_points:
                return simplified
            eps *= 1.65
            if step_i >= 4:
                seg_cap = 0.0
            simplified = _dp(points, eps, seg_cap)

        if len(simplified) > max_points:
            step = (len(simplified) - 1) / float(max_points - 1)
            return [simplified[round(i * step)] for i in range(max_points)]
        return simplified

    def _bt_sensor_matches_vehicle(self, bt_eid: str) -> bool:
        """Return True if a smartphone's HA Companion Bluetooth sensor reports an active connection to this vehicle."""
        st = self.hass.states.get(bt_eid)
        if not st:
            return False
        attrs = st.attributes or {}
        blobs: list[str] = []
        for k in ("connected_paired_devices", "connected_not_paired_devices", "connected_devices"):
            val = attrs.get(k)
            if isinstance(val, list):
                blobs.extend(str(x) for x in val if x)
            elif isinstance(val, str) and val.strip():
                blobs.append(val)
        if not blobs:
            return False
        haystack = " ".join(blobs).lower()

        if self.vehicle_bt_match:
            tokens = [t.strip().lower() for t in re.split(r"[,;|]+", self.vehicle_bt_match) if t.strip()]
            return any(tok in haystack for tok in tokens)

        # Auto-derive match tokens from vehicle_name (e.g. "Ford Capri" -> "ford", "capri")
        auto_tokens = [tok for tok in re.split(r"[\s\-_/]+", self.vehicle_name.lower()) if len(tok) >= 3]
        if auto_tokens and any(tok in haystack for tok in auto_tokens):
            return True
        return False

    def _map_bt_sensor_to_phone_tracker(self, bt_eid: str) -> str:
        """Find the phone device_tracker belonging to a given Bluetooth sensor (via HA device registry or slug match)."""
        if not self.phone_trackers:
            return ""
        if len(self.phone_trackers) == 1:
            return self.phone_trackers[0]
        try:
            ent_reg = er.async_get(self.hass)
            bt_entry = ent_reg.async_get(bt_eid) if ent_reg else None
            if bt_entry and bt_entry.device_id:
                for pt_eid in self.phone_trackers:
                    pt_entry = ent_reg.async_get(pt_eid)
                    if pt_entry and pt_entry.device_id == bt_entry.device_id:
                        return pt_eid
        except Exception:
            pass
        # Slug prefix fallback (e.g. sensor.pixel_10_pro_bluetooth_connection -> device_tracker.pixel_10_pro)
        bt_slug = bt_eid.split(".", 1)[-1].lower()
        for pt_eid in self.phone_trackers:
            pt_slug = pt_eid.split(".", 1)[-1].lower()
            if pt_slug and (pt_slug in bt_slug or bt_slug.startswith(pt_slug)):
                return pt_eid
        return self.phone_trackers[0]

    def _get_tracker_gps_sample(self, entity_id: str, max_accuracy_m: float = 65.0) -> dict[str, Any] | None:
        st = self.hass.states.get(entity_id)
        if not st:
            return None
        attrs = st.attributes or {}
        lat = _safe_float(attrs.get("latitude"))
        lon = _safe_float(attrs.get("longitude"))
        if lat is None or lon is None:
            return None
        acc = _safe_float(attrs.get("gps_accuracy"))
        if acc is not None and acc > max_accuracy_m:
            return None
        raw_spd = _safe_float(attrs.get("speed"))
        # HA Companion App device_tracker speed is in m/s -> convert to km/h
        spd_kmh: float | None = None
        if raw_spd is not None and 0.0 <= raw_spd <= 70.0:
            spd_kmh = round(raw_spd * 3.6, 1)
        lu = getattr(st, "last_updated", None)
        ts_s = lu.timestamp() if isinstance(lu, datetime) else dt_util.now().timestamp()
        return {
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "acc": acc,
            "speed_kmh": spd_kmh,
            "ts": ts_s,
        }

    def _detect_active_phone_tracker(self, car_pt: list[float] | None = None) -> tuple[str, str]:
        """Select which configured smartphone is currently driving this car, or ('', '') for Car-GPS fallback."""
        if not self.phone_trackers:
            return ("", "")

        # 1. Highest confidence: Bluetooth / Android Auto sensor explicitly connected to this car
        for bt_eid in self.phone_bt_sensors:
            if self._bt_sensor_matches_vehicle(bt_eid):
                mapped = self._map_bt_sensor_to_phone_tracker(bt_eid)
                if mapped:
                    return (mapped, "bluetooth")

        # 2. Proximity fallback (<= 250 m from car's starting GPS, updated within last 20 min)
        ref_pt = car_pt or self.get_gps_coords()
        if ref_pt:
            now_ts = dt_util.now().timestamp()
            best_eid = ""
            best_dist = 250.0
            for pt_eid in self.phone_trackers:
                sample = self._get_tracker_gps_sample(pt_eid, max_accuracy_m=100.0)
                if not sample:
                    continue
                if (now_ts - float(sample["ts"])) > 20 * 60.0:
                    continue
                d_m = self._haversine_meters(ref_pt[0], ref_pt[1], sample["lat"], sample["lon"])
                if d_m <= best_dist:
                    best_dist = d_m
                    best_eid = pt_eid
            if best_eid:
                return (best_eid, "proximity")

        return ("", "")

    def _on_phone_bt_change(self, bt_eid: str) -> None:
        """Bind or unbind hybrid smartphone tracking dynamically when phone Bluetooth connects during an active trip."""
        if self._active_trip is None:
            return
        if self._bt_sensor_matches_vehicle(bt_eid):
            mapped = self._map_bt_sensor_to_phone_tracker(bt_eid)
            if mapped and self._active_trip.get("phone_tracker") != mapped:
                self._active_trip["phone_tracker"] = mapped
                self._active_trip["phone_match_mode"] = "bluetooth"
                self._on_phone_location_change(mapped)

    def _on_phone_location_change(self, tracker_eid: str) -> None:
        """Record high-frequency smartphone GPS waypoints, instantaneous speeds, distance & road-class buckets."""
        trip = self._active_trip
        if trip is None:
            return

        bound = str(trip.get("phone_tracker") or "")
        if not bound:
            # Late binding if BT connected slightly after ignition ON
            detected, mode = self._detect_active_phone_tracker()
            if detected == tracker_eid and mode == "bluetooth":
                trip["phone_tracker"] = detected
                trip["phone_match_mode"] = mode
                bound = detected
            else:
                return
        if bound != tracker_eid:
            return

        sample = self._get_tracker_gps_sample(tracker_eid, max_accuracy_m=65.0)
        if not sample:
            return

        now_ts = dt_util.now().timestamp()
        lat = float(sample["lat"])
        lon = float(sample["lon"])
        pt = [round(lat, 5), round(lon, 5)]

        phone_track: list[list[float]] = trip.setdefault("phone_track", [])
        phone_samples: list[dict[str, Any]] = trip.setdefault("phone_samples", [])
        last_pt = trip.get("phone_last_pt")
        last_ts = _safe_float(trip.get("phone_last_ts"))
        sample_rec = {"lat": pt[0], "lon": pt[1], "ts": int(round(now_ts)), "acc": sample.get("acc")}

        if last_pt is None:
            phone_track.append(pt)
            phone_samples.append(sample_rec)
            trip["phone_last_pt"] = pt
            trip["phone_last_ts"] = now_ts
            return

        d_m = self._haversine_meters(float(last_pt[0]), float(last_pt[1]), lat, lon)
        if d_m < 8.0:
            # Ignore tiny GPS jitter while stopped at traffic lights
            trip["phone_last_ts"] = now_ts
            return

        dt_s = max(1.0, now_ts - float(last_ts)) if last_ts is not None else 5.0
        calc_spd = (d_m / 1000.0) / (dt_s / 3600.0)
        if calc_spd > 235.0:
            # Reject impossible GPS teleport spikes
            return

        spd_kmh = sample["speed_kmh"] if (sample["speed_kmh"] is not None and sample["speed_kmh"] > 1.0) else calc_spd
        spd_kmh = max(0.0, min(230.0, float(spd_kmh)))
        d_km = d_m / 1000.0

        phone_track.append(pt)
        if len(phone_samples) < 1200:
            phone_samples.append(sample_rec)
        trip["phone_last_pt"] = pt
        trip["phone_last_ts"] = now_ts
        trip["phone_gps_km"] = round(float(trip.get("phone_gps_km") or 0.0) + d_km, 4)

        if spd_kmh > float(trip.get("phone_max_speed_kmh") or 0.0) and d_m >= 15.0:
            trip["phone_max_speed_kmh"] = round(spd_kmh, 1)

        rc: dict[str, float] = trip.setdefault("phone_road_km", {"urban": 0.0, "rural": 0.0, "motorway": 0.0})
        if spd_kmh >= 98.0:
            rc["motorway"] = round(float(rc.get("motorway") or 0.0) + d_km, 4)
            trip["kin_mw_km"] = round(float(trip.get("kin_mw_km") or 0.0) + d_km, 4)
            trip["kin_mw_spd_km"] = round(float(trip.get("kin_mw_spd_km") or 0.0) + (spd_kmh * d_km), 3)
            if spd_kmh > 120.0:
                eff_fast_spd = min(200.0, spd_kmh)
                trip["kin_fast120_km"] = round(float(trip.get("kin_fast120_km") or 0.0) + d_km, 4)
                trip["kin_fast120_spd_km"] = round(float(trip.get("kin_fast120_spd_km") or 0.0) + (eff_fast_spd * d_km), 3)
                trip["kin_fast120_v2_km"] = round(float(trip.get("kin_fast120_v2_km") or 0.0) + ((eff_fast_spd / 3.6) ** 2 * d_km), 3)
                trip["kin_fast120_sec"] = round(float(trip.get("kin_fast120_sec") or 0.0) + (d_m / max(1.0, eff_fast_spd / 3.6)), 2)
        elif spd_kmh >= 55.0:
            rc["rural"] = round(float(rc.get("rural") or 0.0) + d_km, 4)
        else:
            rc["urban"] = round(float(rc.get("urban") or 0.0) + d_km, 4)

        # Online driving-style kinematics (smoothness + harsh acceleration/braking events)
        prev_kin_spd = _safe_float(trip.get("kin_prev_spd"))
        prev_kin_ts = _safe_float(trip.get("kin_prev_ts"))
        if prev_kin_spd is not None and prev_kin_ts is not None:
            dt_kin = now_ts - prev_kin_ts
            if 1.0 <= dt_kin <= 15.0:
                dv_ms = (spd_kmh - prev_kin_spd) / 3.6
                accel = dv_ms / dt_kin
                trip["kin_accel_n"] = int(trip.get("kin_accel_n") or 0) + 1
                if accel > 2.2:
                    trip["kin_harsh_acc"] = int(trip.get("kin_harsh_acc") or 0) + 1
                elif accel < -2.2:
                    trip["kin_harsh_brk"] = int(trip.get("kin_harsh_brk") or 0) + 1
                if spd_kmh >= 45.0 and prev_kin_spd >= 45.0:
                    trip["kin_flow_n"] = int(trip.get("kin_flow_n") or 0) + 1
                    trip["kin_flow_dv"] = round(float(trip.get("kin_flow_dv") or 0.0) + abs(spd_kmh - prev_kin_spd), 2)
        trip["kin_prev_spd"] = round(spd_kmh, 1)
        trip["kin_prev_ts"] = now_ts

        # Feed fine-grained GPS progress into Sub-SoC & trip profile nodes every ~400 m
        last_node_km = float(trip.get("phone_last_node_km") or 0.0)
        cur_gps_km = float(trip["phone_gps_km"])
        if cur_gps_km - last_node_km >= 0.40:
            trip["phone_last_node_km"] = cur_gps_km
            start_sub_km = _safe_float(trip.get("start_sub_km")) or float(trip.get("start_km") or 0.0)
            virt_km = round(start_sub_km + cur_gps_km, 3)
            self._update_sub_soc_from_odometer(virt_km, now_ts)
            cur_soc = self.get_sub_soc()
            if cur_soc is not None:
                nodes: list[dict[str, float]] = trip.setdefault("nodes", [])
                if not nodes or virt_km > nodes[-1]["km"] + 0.15:
                    nodes.append({"ts": now_ts, "km": virt_km, "soc": round(cur_soc, 2)})

    def _on_location_change(self) -> None:
        if self._active_trip is None:
            return
        pt = self.get_gps_coords()
        if not pt:
            return
        track: list[list[float]] = self._active_trip["track"]
        if not track or abs(track[-1][0] - pt[0]) > 0.0001 or abs(track[-1][1] - pt[1]) > 0.0001:
            track.append(pt)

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

    def _start_trip(self, start_km_override: float | None = None) -> None:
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
        start_sub_soc, start_soc_raw = self._resolve_pre_ignition_start_soc(start_km, now.timestamp())
        pt = self.get_gps_coords()
        phone_tracker, phone_mode = self._detect_active_phone_tracker(pt)
        phone_init_pt = None
        phone_init_sample = None
        if phone_tracker:
            p_sample = self._get_tracker_gps_sample(phone_tracker, max_accuracy_m=100.0)
            if p_sample:
                phone_init_pt = [round(p_sample["lat"], 5), round(p_sample["lon"], 5)]
                phone_init_sample = {"lat": phone_init_pt[0], "lon": phone_init_pt[1], "ts": int(round(now.timestamp())), "acc": p_sample.get("acc")}

        init_nodes = (
            [{"ts": now.timestamp(), "km": round(float(start_sub_km), 3), "soc": round(float(start_sub_soc), 2)}]
            if start_sub_soc is not None
            else []
        )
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
            "start_sub_km": start_sub_km,
            "start_soc": start_sub_soc,
            "start_soc_raw": start_soc_raw,
            "nodes": init_nodes,
            "raw_nodes": init_raw_nodes,
            "track": [pt] if pt else [],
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

    async def _recover_single_update(
        self, trip: dict[str, Any], car_track: list[list[float]], km: float
    ) -> None:
        """Treat a lone odometer jump as arrival, excluding the inactivity timeout."""
        arrival = float(trip["start_ts"])
        start = arrival - odometer_lead_seconds(km)
        loc = self.sensors.get(SENSOR_LOCATION)
        if loc and car_track:
            phone = trip.get("phone_tracker")
            ids = [loc]
            if phone and phone != loc and phone in self.phone_trackers:
                ids.append(phone)
            end_dt = dt_util.utc_from_timestamp(arrival)
            history = await self._recorder_window(ids, end_dt - timedelta(minutes=25), end_dt)
            endpoints, samples = recover_route(
                history.get(loc) or [], (history.get(phone) or []) if len(ids) == 2 else [],
                car_track[-1], arrival, km, self._haversine_meters,
            )
            if endpoints:
                car_track[:] = endpoints
            if samples:
                start = samples[0]["ts"]
                track = [[p["lat"], p["lon"]] for p in samples]
                trip["phone_samples"] = samples
                trip["phone_track"] = track
                trip["phone_gps_km"] = sum(
                    self._haversine_meters(*a, *b) for a, b in zip(track, track[1:])
                ) / 1000

        local = dt_util.as_local(dt_util.utc_from_timestamp(start))
        trip.update(start_ts=start, date=local.strftime("%Y-%m-%d"), time=local.strftime("%H:%M"))
        # Only move the parked anchor. With missing initial SoC the first node
        # can already be the destination. Exclude samples from the idle wait.
        if trip.get("nodes") and trip["nodes"][0]["km"] < trip["single_odo_km"]:
            trip["nodes"][0]["ts"] = start
        if trip.get("raw_nodes"):
            raw = [p for p in trip["raw_nodes"] if p[0] <= round(arrival)]
            if raw and raw[0][1] < trip["single_odo_km"]:
                raw[0][0] = int(round(start))
            trip["raw_nodes"] = raw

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

        # Finalize vehicle GPS track
        pt = self.get_gps_coords()
        car_track: list[list[float]] = list(trip.get("track") or [])
        if pt and (not car_track or abs(car_track[-1][0] - pt[0]) > 0.0001 or abs(car_track[-1][1] - pt[1]) > 0.0001):
            car_track.append(pt)

        arrival_ts = None
        if (
            trip.get("single_odo_km") == end_km and raw_odo_delta >= 0.4
            and len(car_track) <= 2 and float(trip.get("phone_gps_km") or 0) < 0.35
        ):
            arrival_ts = float(trip["start_ts"])
            await self._recover_single_update(trip, car_track, raw_odo_delta)

        # Evaluate Hybrid Smartphone GPS track (OSRM Map-Matching -> fallback selective gap bridging)
        phone_track: list[list[float]] = list(trip.get("phone_track") or [])
        phone_samples: list[dict[str, Any]] = list(trip.get("phone_samples") or [])
        phone_gps_km = float(trip.get("phone_gps_km") or 0.0)
        phone_tracker_used = str(trip.get("phone_tracker") or "")
        bridged_gaps = 0
        map_matched = False
        matched_road_segs: list[list[Any]] = []
        matched_road_breakdown: dict[str, float] | None = None
        phone_valid = False
        if phone_tracker_used and len(phone_track) >= 4 and phone_gps_km >= 0.35:
            # If BT connected late or dropped shortly before parking, anchor missing start/end to Car GPS
            if car_track:
                start_gap_m = self._haversine_meters(car_track[0][0], car_track[0][1], phone_track[0][0], phone_track[0][1])
                if 200.0 <= start_gap_m <= 15000.0:
                    phone_track.insert(0, car_track[0])
                    if phone_samples:
                        phone_samples.insert(0, {"lat": car_track[0][0], "lon": car_track[0][1], "ts": int(round(float(trip["start_ts"]))), "acc": 35.0})
                    phone_gps_km += start_gap_m / 1000.0
                end_gap_m_pre = self._haversine_meters(car_track[-1][0], car_track[-1][1], phone_track[-1][0], phone_track[-1][1])
                if 200.0 <= end_gap_m_pre <= 15000.0 and end_gap_m_pre <= max(1500.0, raw_odo_delta * 250.0):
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

            # Verify phone didn't stay home while someone else drove the car (or vice-versa)
            if raw_odo_delta <= 1.0:
                phone_valid = repaired_phone_km <= 2.2
            else:
                phone_valid = abs(repaired_phone_km - raw_odo_delta) <= max(1.35, raw_odo_delta * 0.18)
                if phone_valid and pt and len(cand_track) >= 2:
                    end_gap_m = self._haversine_meters(pt[0], pt[1], cand_track[-1][0], cand_track[-1][1])
                    if end_gap_m > 1200.0:
                        phone_valid = False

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

        end_ts = arrival_ts if arrival_ts is not None else now_ts
        nodes: list[dict[str, float]] = list(trip.get("nodes") or [])
        if end_soc is not None:
            if not nodes or eff_end_km > nodes[-1]["km"] + 0.05:
                nodes.append({"ts": end_ts, "km": round(float(eff_end_km), 3), "soc": round(float(end_soc), 2)})
            else:
                nodes[-1]["soc"] = round(float(end_soc), 2)
                nodes[-1]["ts"] = end_ts

        elev_data = (
            await self._async_fetch_elevation_profile(final_track, dist, consumption)
            if len(final_track) >= 2
            else None
        )
        profile = self._build_trip_profile_from_nodes(
            nodes,
            float(trip["start_ts"]),
            float(eff_start_km),
            float(start_soc) if start_soc is not None else None,
            total_km=dist,
            end_ts=end_ts,
            end_soc=float(end_soc) if end_soc is not None else None,
            trip_cons=consumption,
            elevation_profile=elev_data.get("elevationProfile") if isinstance(elev_data, dict) else None,
        )

        dur_min = max(1, round((end_ts - float(trip["start_ts"])) / 60.0))
        avg_spd_kmh = round(dist / (dur_min / 60.0), 1) if dur_min > 0 else None

        raw_nodes: list[list[float]] = list(trip.get("raw_nodes") or [])
        if raw_end_soc is not None:
            end_raw_pt = [int(round(end_ts)), round(float(end_km), 3), round(float(raw_end_soc), 2)]
            if not raw_nodes or end_raw_pt[1] > raw_nodes[-1][1] + 0.05 or abs(end_raw_pt[2] - raw_nodes[-1][2]) >= 0.05:
                if len(raw_nodes) < 180:
                    raw_nodes.append(end_raw_pt)

        record: dict[str, Any] = {
            "id": str(int(trip["start_ts"] * 1000)),
            "date": trip["date"],
            "time": trip["time"],
            "ts": int(trip["start_ts"] * 1000),
            "km": dist,
            "startKm": eff_start_km,
            "endKm": eff_end_km,
            "kwh": used_kwh,
            "consumption": consumption,
            "duration": dur_min,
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
        if arrival_ts is not None:
            record["durationEstimated"] = True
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
        merged_rec["mapMatched"] = all(bool(lg.get("mapMatched")) for lg in flat_legs)
        # Combine leg elevation profiles if present
        merged_elev_pts: list[dict[str, float]] = []
        elev_cum = 0.0
        for lg in flat_legs:
            lg_km = max(0.0, float(lg.get("km") or 0.0))
            lg_ep = lg.get("elevationProfile") if isinstance(lg.get("elevationProfile"), list) else []
            for ep_i, ep in enumerate(lg_ep):
                if isinstance(ep, dict) and _safe_float(ep.get("m")) is not None:
                    ek = float(ep.get("km") or 0.0)
                    if ep_i == 0 and ek <= 0.05 and merged_elev_pts:
                        continue
                    merged_elev_pts.append({"km": round(elev_cum + ek, 2), "m": float(ep["m"])})
            elev_cum += lg_km
        if len(merged_elev_pts) >= 2:
            if len(merged_elev_pts) > 48:
                step = (len(merged_elev_pts) - 1) / 47.0
                merged_elev_pts = [merged_elev_pts[round(i * step)] for i in range(48)]
            comb_elev = self._compute_elevation_metrics(
                merged_elev_pts, total_km, cons, vehicle_weight_kg=self.vehicle_weight_kg
            )
            if comb_elev:
                merged_rec.update(comb_elev)
        self._aggregate_leg_weather_onto_parent(merged_rec, flat_legs)
        merged_rec["winterTires"] = any(bool(lg.get("winterTires")) for lg in flat_legs)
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

    @staticmethod
    def _charge_id_str(charge: dict[str, Any]) -> str:
        return str(charge.get("id") or charge.get("ts") or "")

    def _build_consolidated_charge(self, raw_charges: list[dict[str, Any]]) -> dict[str, Any] | None:
        """Merge multiple charging sessions into one combined session with continuous curve & pause markers."""
        flat_parts: list[dict[str, Any]] = []
        for item in sorted(raw_charges, key=lambda x: float(x.get("ts") or 0)):
            if isinstance(item.get("subSessions"), list) and len(item["subSessions"]) >= 2:
                for sub in item["subSessions"]:
                    if isinstance(sub, dict):
                        flat_parts.append(dict(sub))
            else:
                copy_part = {k: v for k, v in item.items() if k not in ("subSessions", "mergedCharge")}
                flat_parts.append(copy_part)

        flat_parts.sort(key=lambda x: float(x.get("ts") or 0))
        if len(flat_parts) < 2:
            return None

        first = flat_parts[0]
        last = flat_parts[-1]
        start_ts_ms = int(first.get("ts") or 0)
        if start_ts_ms <= 0 and first.get("date"):
            dt_f = _parse_iso_to_dt(f"{first['date']}T{first.get('time') or '12:00'}:00")
            if dt_f:
                start_ts_ms = int(dt_f.timestamp() * 1000)
                first["ts"] = start_ts_ms
        end_ts_ms = max(self._charge_end_ts_ms(p) for p in flat_parts)

        total_kwh = round(sum(max(0.0, float(p.get("kwh") or 0.0)) for p in flat_parts), 2)
        total_cost = round(sum(max(0.0, float(p.get("cost") or 0.0)) for p in flat_parts), 2)
        total_dur_min = sum(max(1, int(round(float(p.get("duration") or 0.0)))) for p in flat_parts)
        cost_manual = any(bool(p.get("costManual")) for p in flat_parts)

        merged_curve = self._merge_charge_curves(flat_parts)
        pauses = self._extract_charge_pauses(flat_parts)

        curve_peak = max((float(pt.get("kw") or 0.0) for pt in merged_curve), default=0.0)
        part_peak = max((float(p.get("peakKw") or 0.0) for p in flat_parts), default=0.0)
        avg_kw = round(total_kwh / (total_dur_min / 60.0), 1) if (total_kwh > 0.0 and total_dur_min > 0) else 0.0
        if avg_kw <= 0.0:
            w_num = sum(float(p.get("avgKw") or 0.0) * max(0.1, float(p.get("kwh") or 0.0)) for p in flat_parts)
            w_den = sum(max(0.1, float(p.get("kwh") or 0.0)) for p in flat_parts if float(p.get("avgKw") or 0.0) > 0.0)
            avg_kw = round(w_num / w_den, 1) if w_den > 0.0 else 0.0
        peak_kw = round(max(curve_peak, part_peak, avg_kw), 1)

        ctype = "DC" if (any(str(p.get("type") or "").upper() == "DC" for p in flat_parts) or peak_kw >= 24.0) else "AC"

        soc_start = next((p.get("socStart") for p in flat_parts if p.get("socStart") is not None), None)
        soc_end = next((p.get("socEnd") for p in reversed(flat_parts) if p.get("socEnd") is not None), None)
        is_home = all(bool(p.get("isHome")) for p in flat_parts) or (
            ctype == "AC" and any(bool(p.get("isHome")) for p in flat_parts)
        )

        manual_loc = next((p for p in flat_parts if p.get("locationManual") and str(p.get("location") or "").strip()), None)
        cpo = next((str(p.get("cpo") or "").strip() for p in flat_parts if str(p.get("cpo") or "").strip()), "")
        station_addr = next((str(p.get("stationAddress") or "").strip() for p in flat_parts if str(p.get("stationAddress") or "").strip()), "")
        if manual_loc:
            location = str(manual_loc["location"]).strip()
        else:
            named = next(
                (str(p.get("location") or "").strip() for p in flat_parts if not self._is_placeholder_place(p.get("location"))),
                "",
            )
            location = named or cpo or str(first.get("location") or ("DC Schnellladung" if ctype == "DC" else "AC Ladevorgang"))

        merged_tags: list[str] = []
        seen_tags: set[str] = set()
        for src in raw_charges:
            for tg in (src.get("tags") or []):
                tg_s = str(tg or "").strip()
                if tg_s and tg_s.lower() not in seen_tags:
                    seen_tags.add(tg_s.lower())
                    merged_tags.append(tg_s)

        # Energy / tariff source
        if any(p.get("energySource") == "evcc" for p in flat_parts):
            energy_source = "evcc"
        elif any(p.get("energySource") == "wallbox" for p in flat_parts):
            energy_source = "wallbox"
        else:
            energy_source = str(first.get("energySource") or "vehicle")

        if cost_manual:
            tariff_source = "manual"
        elif any(p.get("tariffSource") == "evcc" for p in flat_parts):
            tariff_source = "evcc"
        elif any(p.get("tariffSource") == "dynamic_home" for p in flat_parts):
            tariff_source = "dynamic_home"
        else:
            tariff_source = str(first.get("tariffSource") or "fallback")

        avg_tariff = round(total_cost / total_kwh, 4) if total_kwh > 0.05 else None
        odo = max((int(p.get("odometer") or 0) for p in flat_parts), default=0)

        merged_id = f"mc_{start_ts_ms}_{int(last.get('ts') or end_ts_ms)}"
        rec: dict[str, Any] = {
            "id": merged_id,
            "date": str(first.get("date") or ""),
            "time": str(first.get("time") or ""),
            "ts": start_ts_ms,
            "endTs": end_ts_ms,
            "kwh": round(total_kwh, 2 if energy_source in ("wallbox", "evcc") else 1),
            "cost": total_cost,
            "costManual": cost_manual,
            "type": ctype,
            "location": location,
            "duration": total_dur_min,
            "socStart": soc_start,
            "socEnd": soc_end,
            "peakKw": peak_kw,
            "avgKw": avg_kw,
            "curve": merged_curve,
            "odometer": odo,
            "isHome": is_home and ctype == "AC",
            "tariffSource": tariff_source,
            "energySource": energy_source,
            "tags": merged_tags,
            "mergedCharge": True,
            "subSessions": flat_parts,
            "calcVersion": CALC_ENGINE_VERSION,
            "dataVersion": VERSION,
        }
        if avg_tariff is not None:
            rec["avgTariff"] = avg_tariff
        if pauses:
            rec["pauses"] = pauses
        if manual_loc:
            rec["locationManual"] = True
        if cpo:
            rec["cpo"] = cpo
        if station_addr:
            rec["stationAddress"] = station_addr
        lat_m = next((p.get("lat") for p in flat_parts if p.get("lat") is not None), None)
        lon_m = next((p.get("lon") for p in flat_parts if p.get("lon") is not None), None)
        if lat_m is not None and lon_m is not None:
            rec["lat"] = lat_m
            rec["lon"] = lon_m
        cc_m = next((p.get("fuelCountry") for p in flat_parts if p.get("fuelCountry")), None)
        if cc_m:
            rec["fuelCountry"] = cc_m
        if any(p.get("greenPowerManual") for p in flat_parts):
            rec["greenPower"] = all(bool(p.get("greenPower")) for p in flat_parts)
            rec["greenPowerManual"] = True
        solar_parts = [p for p in flat_parts if _safe_float(p.get("solarPct")) is not None]
        if solar_parts and total_kwh > 0.0:
            sol_kwh_sum = sum(
                float(p["solarKwh"]) if _safe_float(p.get("solarKwh")) is not None
                else float(p.get("kwh") or 0.0) * (float(p["solarPct"]) / 100.0)
                for p in solar_parts
            )
            sol_pct = round(max(0.0, min(100.0, (sol_kwh_sum / total_kwh) * 100.0)), 1)
            rec["solarPct"] = sol_pct
            rec["solarKwh"] = round(total_kwh * (sol_pct / 100.0), 2)
            rec["gridKwh"] = round(max(0.0, total_kwh - rec["solarKwh"]), 2)
        return rec

    async def async_merge_charges_by_ids(
        self,
        charge_ids: list[str],
        fallback_charges: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        stored = self.storage.charges
        used_indices: set[int] = set()
        selected: list[dict[str, Any]] = []

        def _find_stored_idx_by_id(cid: str) -> int | None:
            if not cid:
                return None
            for idx, c in enumerate(stored):
                if idx in used_indices:
                    continue
                if (
                    self._charge_id_str(c) == cid
                    or str(c.get("id") or "") == cid
                    or (c.get("ts") is not None and str(int(c["ts"])) == cid)
                ):
                    return idx
            return None

        def _find_stored_idx_by_meta(fb: dict[str, Any]) -> int | None:
            fb_date = str(fb.get("date") or "")[:10]
            fb_time = str(fb.get("time") or "")[:5]
            fb_kwh = _safe_float(fb.get("kwh"))
            fb_ts = _safe_float(fb.get("ts"))
            for idx, c in enumerate(stored):
                if idx in used_indices:
                    continue
                if fb_ts and c.get("ts") and abs(float(c["ts"]) - fb_ts) <= 90_000:
                    if fb_kwh is None or abs(float(c.get("kwh") or 0.0) - fb_kwh) < 0.35:
                        return idx
                if fb_date and str(c.get("date") or "")[:10] == fb_date:
                    c_time = str(c.get("time") or "")[:5]
                    if (not fb_time or not c_time or c_time == fb_time) and fb_kwh is not None:
                        if abs(float(c.get("kwh") or 0.0) - fb_kwh) < 0.35:
                            return idx
            return None

        # 1. Match requested IDs against persisted charges
        matched_cid_set: set[str] = set()
        for raw_cid in charge_ids:
            cid = str(raw_cid or "").strip()
            if not cid:
                continue
            hit = _find_stored_idx_by_id(cid)
            if hit is not None:
                used_indices.add(hit)
                selected.append(stored[hit])
                matched_cid_set.add(cid)

        # 2. Match remaining selections via fallback metadata (legacy IDs / timestamps / HA-history sessions)
        if isinstance(fallback_charges, list):
            for fb in fallback_charges:
                if not isinstance(fb, dict):
                    continue
                fb_cid = str(fb.get("id") or fb.get("ts") or "").strip()
                if fb_cid and fb_cid in matched_cid_set:
                    continue
                hit = _find_stored_idx_by_id(fb_cid) if fb_cid else None
                if hit is None:
                    hit = _find_stored_idx_by_meta(fb)
                if hit is not None:
                    used_indices.add(hit)
                    selected.append(stored[hit])
                    if fb_cid:
                        matched_cid_set.add(fb_cid)
                else:
                    # Include HA-history-only charge so user can merge and persist it into storage
                    clean_fb = dict(fb)
                    if not clean_fb.get("ts") and clean_fb.get("date"):
                        dt_fb = _parse_iso_to_dt(f"{clean_fb['date']}T{clean_fb.get('time') or '12:00'}:00")
                        if dt_fb:
                            clean_fb["ts"] = int(dt_fb.timestamp() * 1000)
                    if not clean_fb.get("id") and clean_fb.get("ts"):
                        clean_fb["id"] = str(int(clean_fb["ts"]))
                    if float(clean_fb.get("kwh") or 0.0) > 0.0 or clean_fb.get("ts"):
                        selected.append(clean_fb)
                        if fb_cid:
                            matched_cid_set.add(fb_cid)

        if len(selected) < 2:
            return None
        merged = self._build_consolidated_charge(selected)
        if not merged:
            return None
        ok = await self.storage.async_merge_charges(
            [self._charge_id_str(c) for c in selected],
            merged,
            remove_indices=sorted(used_indices),
        )
        if not ok:
            return None
        await self.async_recompute_cost_ledger()
        return merged

    async def async_unmerge_charge_by_id(self, charge_id: str) -> bool:
        cid = str(charge_id)
        target = next((c for c in self.storage.charges if self._charge_id_str(c) == cid), None)
        if not target or not isinstance(target.get("subSessions"), list) or len(target["subSessions"]) < 2:
            return False
        restored = [dict(sub) for sub in target["subSessions"] if isinstance(sub, dict)]
        if len(restored) < 2:
            return False
        ok = await self.storage.async_unmerge_charge(cid, restored)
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

    def _build_charge_effective_tags_map(self) -> dict[str, set[str]]:
        """Return explicitly assigned lowercase tags per charge (no automatic tag inheritance)."""
        out: dict[str, set[str]] = {}
        for ch in self.storage.charges:
            cid = str(ch.get("id") or ch.get("ts") or "")
            out[cid] = {
                str(x or "").strip().lower()
                for x in (ch.get("tags") or [])
                if str(x or "").strip()
            }
        return out

    def _compute_charge_abo_allocations(self) -> dict[str, float]:
        """Allocate one-time and recurring charging subscriptions to matching charges by tag, provider, or active window."""
        alloc: dict[str, float] = {}
        abos = self.storage.settings.get("abos")
        if not isinstance(abos, list) or not abos:
            return alloc
        charges = self.storage.charges
        if not charges:
            return alloc

        today_iso = dt_util.now().strftime("%Y-%m-%d")
        charge_tags_map = self._build_charge_effective_tags_map()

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
            abo_tags = {
                str(x or "").strip().lower()
                for x in (abo.get("tags") or [])
                if str(x or "").strip()
            }
            abo_name = str(abo.get("name") or "").strip().lower()
            kw_tokens = [
                tok for tok in abo_name.replace("-", " ").replace("/", " ").split()
                if len(tok) >= 4 and tok not in ("pass", "passport", "abo", "urlaub", "monat", "monatlich", "einmalig", "tarif", "lade", "karte")
            ]

            def _match_by_tag(pool: list[dict[str, Any]]) -> list[dict[str, Any]]:
                if not abo_tags:
                    return []
                return [
                    c for c in pool
                    if charge_tags_map.get(str(c.get("id") or c.get("ts") or ""), set()) & abo_tags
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
                targets = _match_by_tag(in_win)
                if not targets and abo_tags:
                    all_with_kwh = [c for c in charges if float(c.get("kwh") or 0) > 0]
                    targets = _match_by_tag(all_with_kwh)
                if not targets:
                    if not in_win:
                        continue
                    if kw_tokens:
                        targets = [
                            c for c in in_win
                            if any(k in f"{c.get('cpo') or ''} {c.get('location') or ''}".lower() for k in kw_tokens)
                        ]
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
                        targets = _match_by_tag(in_period)
                        if not targets and kw_tokens:
                            targets = [
                                c for c in in_period
                                if any(k in f"{c.get('cpo') or ''} {c.get('location') or ''}".lower() for k in kw_tokens)
                            ]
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

                # Treat each charge like the comparison ICE car's refueling stop at that country/day's fuel price
                ev_cons_ref = max(6.0, float(self.compute_avg_consumption_kwh_per_100km(fallback=learned_cons)))
                equiv_km = (net_added / (ev_cons_ref / 100.0)) if net_added > 0.05 else 0.0
                fuel_liters = (equiv_km / 100.0) * self.ice_consumption_l_100km
                ch_cc = self._resolve_fuel_country(obj)
                ch_date = str(obj.get("date") or "")[:10]
                stored_fp = _safe_float(obj.get("fuelPricePerLiter"))
                if stored_fp is None or str(obj.get("fuelType") or "") != self.ice_fuel_type:
                    fp_val, fp_src = self.get_cached_fuel_price_per_liter(ch_cc, ch_date)
                    obj["fuelCountry"] = ch_cc
                    obj["fuelType"] = self.ice_fuel_type
                    obj["fuelPricePerLiter"] = fp_val
                    obj["fuelPriceSource"] = fp_src
                    stored_fp = fp_val
                ice_cost = round(fuel_liters * stored_fp, 2)
                obj["equivKm"] = round(equiv_km, 1)
                obj["fuelSavedLiters"] = round(fuel_liters, 2)
                obj["iceCost"] = ice_cost
                obj["fuelSavings"] = round(ice_cost - eff_cost, 2)

                # CO2 calculation based on country electricity mix (PV solar kWh & greenPower charges = 0 g/kWh)
                if not obj.get("greenPowerManual"):
                    obj["greenPower"] = bool(self.home_green_electricity and obj.get("isHome"))
                is_green_charge = bool(obj.get("greenPower"))

                stored_co2_g = _safe_float(obj.get("gridCo2GKwh"))
                stored_co2_src = str(obj.get("gridCo2Source") or "")
                if stored_co2_g is None or (stored_co2_src != "sensor" and ch_cc in COUNTRY_GRID_CO2_G_KWH):
                    g_val, g_src = self.get_grid_co2_g_kwh(ch_cc, is_today=False)
                    obj["gridCo2GKwh"] = g_val
                    obj["gridCo2Source"] = g_src
                    stored_co2_g = g_val

                co2_factor_l = CO2_KG_PER_LITER_DIESEL if self.ice_fuel_type == "diesel" else CO2_KG_PER_LITER_PETROL
                ice_co2_kg = round(fuel_liters * co2_factor_l, 2)
                if is_green_charge:
                    ev_co2_kg = 0.0
                else:
                    ev_grid_kwh = (
                        max(0.0, float(obj["gridKwh"]))
                        if _safe_float(obj.get("gridKwh")) is not None
                        else billed_kwh
                    )
                    ev_co2_kg = round((ev_grid_kwh * stored_co2_g) / 1000.0, 2)
                obj["iceCo2Kg"] = ice_co2_kg
                obj["evCo2Kg"] = ev_co2_kg
                obj["co2SavedKg"] = round(ice_co2_kg - ev_co2_kg, 2)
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
        self._recompute_all_efficiency_scores()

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
        if low in ("unterwegs", "away", "unknown", "unavailable", "not_home", "en route", "en camino", "zuhause (wallbox)", "zuhause (evcc)", "home (wallbox)", "home (evcc)"):
            return True
        if low.startswith(("fahrt (", "langstrecke (", "trip (", "trajet (", "viaje (", "dc schnellladung", "ac ladevorgang", "ladestation", "dc fast charge", "ac charging", "charging station")):
            return True
        return False

    @staticmethod
    def _extract_cpo_name(raw_text: Any, allow_generic_operator: bool = False) -> str:
        """Extract & normalize a clean CPO (Charge Point Operator) brand name from station text or OSM operator/brand."""
        txt = str(raw_text or "").strip()
        if not txt:
            return ""
        low = txt.lower()
        cpo_rules: tuple[tuple[tuple[str, ...], str], ...] = (
            (("ionity",), "IONITY"),
            (("enbw", "hypernetz", "mobility+"), "EnBW"),
            (("aral pulse", "aral"), "Aral pulse"),
            (("ewe go", "ewe-go", "ewego"), "EWE Go"),
            (("tesla", "supercharger"), "Tesla Supercharger"),
            (("fastned",), "Fastned"),
            (("allego",), "Allego"),
            (("shell recharge", "shell"), "Shell Recharge"),
            (("vattenfall", "incharge"), "Vattenfall"),
            (("e.on", "eon drive", "edri"), "E.ON Drive"),
            (("pfalzwerke",), "Pfalzwerke"),
            (("citywatt",), "Citywatt"),
            (("maingau", "einfachstromladen"), "Maingau"),
            (("aldi süd", "aldi sued", "aldi nord", "aldi"), "Aldi"),
            (("lidl",), "Lidl"),
            (("kaufland",), "Kaufland"),
            (("totalenergies", "total energies"), "TotalEnergies"),
            (("comfort charge",), "Comfort Charge"),
            (("lichtblick",), "LichtBlick"),
            (("teag", "thüringer energie"), "TEAG"),
            (("swlb", "stadtwerke ludwigsburg"), "SWLB"),
            (("deer",), "deer"),
            (("mvv",), "MVV"),
            (("rheinenergie",), "RheinEnergie"),
            (("stadtwerke münchen", "swm"), "SWM"),
            (("hamburger energiewerke", "stromnetz hamburg"), "Hamburg Energie"),
            (("edeka",), "Edeka"),
            (("rewe",), "REWE"),
            (("ikea",), "IKEA"),
            (("porsche charging",), "Porsche Charging"),
            (("audi charging",), "Audi charging hub"),
            (("mercedes-benz", "mercedes me charge"), "Mercedes-Benz Charging"),
            (("bp pulse",), "bp pulse"),
            (("circle k",), "Circle K"),
            (("electra",), "Electra"),
            (("atlante",), "Atlante"),
            (("be charge", "plenitude"), "Plenitude"),
            (("enel x", "ewiva"), "Ewiva"),
            (("iberdrola",), "Iberdrola"),
            (("endesa", "zunder"), "Zunder"),
            (("virta",), "Virta"),
            (("chargepoint",), "ChargePoint"),
            (("mennekes",), "Mennekes"),
            (("compleo",), "Compleo"),
            (("wallbe",), "Wallbe"),
            (("mer germany", "mer "), "Mer"),
        )
        for tokens, canonical in cpo_rules:
            if any(tok in low for tok in tokens):
                return canonical

        if allow_generic_operator:
            clean = re.sub(
                r"\b(GmbH|AG|SE|KG|Co\.?\s*KG|B\.?V\.?|S\.?A\.?|S\.?r\.?l\.?|Ltd\.?|Inc\.?|Deutschland|Germany|e\.?V\.?)\b",
                "",
                txt,
                flags=re.IGNORECASE,
            )
            clean = re.sub(r"\s{2,}", " ", clean).strip(" ,;-")
            if 2 <= len(clean) <= 45 and not re.match(r"^\d", clean):
                return clean
        return ""

    def _get_cpo_cache(self) -> dict[str, Any]:
        raw = self.storage.settings.get("cpo_cache")
        if not isinstance(raw, dict):
            raw = {}
            self.storage.settings["cpo_cache"] = raw
        return raw

    async def _lookup_cpo_overpass(self, lat: float, lon: float) -> str:
        """Query OpenStreetMap Overpass API (free, keyless) for nearby charging_station brand/operator."""
        cache = self._get_cpo_cache()
        key = self._geo_cache_key(lat, lon)
        now_ts = dt_util.utcnow().timestamp()
        cached = cache.get(key)
        if isinstance(cached, dict):
            c_val = str(cached.get("cpo") or "")
            c_ts = float(cached.get("ts") or 0.0)
            if c_val or (now_ts - c_ts) < 7 * 86400.0:
                return c_val

        query = (
            f'[out:json][timeout:8];'
            f'(node(around:160,{lat:.6f},{lon:.6f})["amenity"="charging_station"];'
            f'way(around:160,{lat:.6f},{lon:.6f})["amenity"="charging_station"];);'
            f'out tags 5;'
        )
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        found_cpo = ""
        try:
            session = async_get_clientsession(self.hass)
            async with session.post(
                "https://overpass-api.de/api/interpreter",
                data={"data": query},
                headers=headers,
                timeout=10,
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    elements = data.get("elements") if isinstance(data, dict) else []
                    best_el = None
                    best_dist = float("inf")
                    for el in elements or []:
                        if not isinstance(el, dict):
                            continue
                        tags = el.get("tags") if isinstance(el.get("tags"), dict) else {}
                        if not any(tags.get(k) for k in ("brand", "operator", "network", "name")):
                            continue
                        e_lat = _safe_float(el.get("lat"))
                        e_lon = _safe_float(el.get("lon"))
                        dist = self._haversine_meters(lat, lon, e_lat, e_lon) if (e_lat is not None and e_lon is not None) else 100.0
                        if dist < best_dist:
                            best_dist = dist
                            best_el = tags
                    if best_el:
                        for tag_k in ("brand", "operator", "network", "name"):
                            cand = str(best_el.get(tag_k) or "").strip()
                            if cand:
                                found_cpo = self._extract_cpo_name(cand, allow_generic_operator=(tag_k in ("brand", "operator", "network")))
                                if found_cpo:
                                    break
                else:
                    return ""
        except Exception as err:
            _LOGGER.debug("EV Cockpit Overpass CPO lookup failed for %s: %s", key, err)
            return ""

        cache[key] = {"cpo": found_cpo, "ts": now_ts}
        if len(cache) > 500:
            for old_k in list(cache.keys())[: len(cache) - 500]:
                cache.pop(old_k, None)
        return found_cpo

    async def _async_resolve_charge_location(self, charge: dict[str, Any]) -> bool:
        """Name a charging session by: 1) Zuhause near home, 2) CPO if public charger, 3) Street address if no CPO (e.g. external wallbox)."""
        if charge.get("locationManual"):
            return False

        old_loc = str(charge.get("location") or "").strip()
        old_cpo = str(charge.get("cpo") or "").strip()
        la = _safe_float(charge.get("lat"))
        lo = _safe_float(charge.get("lon"))

        # 1. Near home / at home -> "Zuhause" (localized)
        if charge.get("isHome") or self._is_coords_near_home(la, lo):
            home_lbl = self._home_location_label()
            changed = (
                not charge.get("isHome")
                or old_loc != home_lbl
                or old_cpo != ""
            )
            charge["isHome"] = True
            charge["cpo"] = ""
            charge["location"] = home_lbl
            return changed

        # 2. Check existing text / stationAddress for a known CPO
        raw_station_addr = str(charge.get("stationAddress") or "").strip()
        cpo = (
            self._extract_cpo_name(old_cpo)
            or self._extract_cpo_name(old_loc)
            or self._extract_cpo_name(raw_station_addr)
        )

        # 3. Query Overpass API by GPS if no CPO matched yet
        if not cpo and la is not None and lo is not None:
            cpo = await self._lookup_cpo_overpass(la, lo)

        if cpo:
            if old_loc and not self._is_placeholder_place(old_loc) and old_loc.lower() != cpo.lower() and not raw_station_addr:
                charge["stationAddress"] = old_loc
            changed = (old_loc != cpo or old_cpo != cpo)
            charge["cpo"] = cpo
            charge["location"] = cpo
            return changed

        # 4. No CPO found (e.g. wallbox at friends/work/hotel) -> reverse-geocoded street address
        addr_lbl = raw_station_addr
        if not addr_lbl and la is not None and lo is not None:
            geo = await self._reverse_geocode_nominatim(la, lo)
            if geo:
                g_addr = str(geo.get("address") or "").strip()
                g_city = str(geo.get("city") or "").strip()
                if g_addr and g_city and g_city.lower() not in g_addr.lower():
                    addr_lbl = f"{g_addr}, {g_city}"
                else:
                    addr_lbl = g_addr or g_city
                if addr_lbl:
                    charge["stationAddress"] = addr_lbl

        if addr_lbl:
            changed = (old_loc != addr_lbl or old_cpo != "")
            charge["cpo"] = ""
            charge["location"] = addr_lbl
            return changed

        return False

    def _has_unnamed_trips(self) -> bool:
        for t in self.storage.trips:
            trk = t.get("track")
            if isinstance(trk, list) and len(trk) >= 2 and not t.get("nameManual"):
                if not t.get("geoNamedV2") or self._is_placeholder_place(t.get("from")) or self._is_placeholder_place(t.get("to")):
                    return True
            for leg in (t.get("legs") or []):
                ltrk = leg.get("track") if isinstance(leg, dict) else None
                if isinstance(ltrk, list) and len(ltrk) >= 2 and not leg.get("nameManual"):
                    if not leg.get("geoNamedV2") or self._is_placeholder_place(leg.get("from")) or self._is_placeholder_place(leg.get("to")):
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
        if isinstance(cached, dict) and "district" in cached and (cached.get("city") or cached.get("address")):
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
            or addr.get("county")
            or addr.get("city_district")
            or addr.get("suburb")
            or ""
        ).strip()

        district = str(
            addr.get("suburb")
            or addr.get("city_district")
            or addr.get("quarter")
            or addr.get("borough")
            or addr.get("neighbourhood")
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
        address_full = f"{street} {house}".strip() if street else (district or city)

        res = {"city": city, "district": district, "address": address_full}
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
        s_dist = str((s_geo or {}).get("district") or "").strip()
        e_dist = str((e_geo or {}).get("district") or "").strip()
        s_addr = str((s_geo or {}).get("address") or "").strip()
        e_addr = str((e_geo or {}).get("address") or "").strip()

        def _city_or_district(city: str, dist: str, addr: str) -> str:
            if city and dist:
                cl, dl = city.lower(), dist.lower()
                if cl == dl:
                    return city
                if cl in dl:
                    return dist
                return f"{city}-{dist}"
            return city or dist or addr

        same_city = bool(s_city and e_city and s_city.lower() == e_city.lower())
        if same_city:
            return (s_addr or s_dist or s_city, e_addr or e_dist or e_city)
        return (_city_or_district(s_city, s_dist, s_addr), _city_or_district(e_city, e_dist, e_addr))

    def _apply_geo_to_trip_dict(
        self,
        trip: dict[str, Any],
        cache: dict[str, dict[str, str]],
        force: bool = True,
    ) -> bool:
        if trip.get("nameManual"):
            return False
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
                    s_ok = isinstance(s_geo, dict) and "district" in s_geo
                    e_ok = isinstance(e_geo, dict) and "district" in e_geo
                    if s_ok and e_ok:
                        new_from, new_to = self._format_trip_pair_names(s_geo, e_geo)
                        can_update = force or not trip.get("geoNamedV2")
                        if new_from and (can_update or self._is_placeholder_place(trip.get("from"))):
                            if trip.get("from") != new_from:
                                trip["from"] = new_from
                                changed = True
                        if new_to and (can_update or self._is_placeholder_place(trip.get("to"))):
                            if trip.get("to") != new_to:
                                trip["to"] = new_to
                                changed = True
                        if not trip.get("geoNamedV2"):
                            trip["geoNamedV2"] = True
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
                if isinstance(c_hit, dict) and "district" in c_hit and (c_hit.get("city") or c_hit.get("address")):
                    return
                seen_keys.add(k)
                needed_coords.append((la, lo))

            def _scan_trip(tr: dict[str, Any]) -> None:
                needs_this = (not tr.get("nameManual")) and (
                    force
                    or not tr.get("geoNamedV2")
                    or self._is_placeholder_place(tr.get("from"))
                    or self._is_placeholder_place(tr.get("to"))
                )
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

            # Also resolve charging session locations (Zuhause -> CPO -> Address)
            for ch in self.storage.charges:
                if await self._async_resolve_charge_location(ch):
                    updated += 1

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

            dirty_naming_ver = int(self.storage.settings.get("trip_naming_version") or 0) < 2
            if dirty_naming_ver:
                self.storage.settings["trip_naming_version"] = 2
            if dirty_since_save > 0 or fetched > 0 or dirty_naming_ver:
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
    def _update_active_evcc_snapshot(self) -> None:
        """Capture latest EVCC session energy, solar percentage, and cost on active session."""
        sess = self._active_charge
        if not sess or not self.is_evcc_active_for_vehicle():
            return
        sess["via_evcc"] = True
        sess["is_home"] = True
        e_kwh = self.get_evcc_session_energy_kwh()
        if e_kwh is not None and e_kwh > float(sess.get("evcc_session_kwh") or 0.0):
            sess["evcc_session_kwh"] = e_kwh
        sol = self.get_evcc_solar_pct()
        if sol is not None:
            sess["evcc_solar_pct"] = sol
        price = self.get_evcc_session_price()
        if price is not None and price >= 0.0:
            sess["evcc_session_cost"] = price
        ppk = self.get_evcc_session_price_per_kwh()
        if ppk is not None:
            sess["evcc_price_per_kwh"] = ppk

    # ------------------------------------------------------------------
    # Live Charging Notification, Dynamic 80->100% ETA & AC/DC Power Alerts
    # ------------------------------------------------------------------
    def _lang_code(self) -> str:
        code = str(getattr(self.hass.config, "language", "en") or "en").lower().split("-")[0]
        return code if code in ("de", "en", "fr", "es", "pt") else "en"

    @staticmethod
    def _format_duration_i18n(minutes: float, lang: str = "de") -> str:
        total_m = max(1, int(round(minutes)))
        h, m = divmod(total_m, 60)
        if lang == "de":
            if h > 0 and m > 0:
                return f"{h} Std. {m} Min"
            if h > 0:
                return f"{h} Std."
            return f"{m} Min"
        if h > 0 and m > 0:
            return f"{h}h {m}m"
        if h > 0:
            return f"{h}h"
        return f"{m} min"

    def _get_active_charge_target_soc(self, soc: float | None) -> tuple[int, bool]:
        """Determine active charging target SoC; automatically switches to 100% once SoC reaches/passes target."""
        base_target: int | None = None

        # 1. EVCC loadpoint limit if actively charging via EVCC
        if self.is_evcc_active_for_vehicle():
            evcc_lim = self._evcc_float(CONF_EVCC_LIMIT_SOC_ENTITY)
            if evcc_lim is not None and 20.0 <= evcc_lim <= 100.0:
                base_target = int(round(evcc_lim))

        # 2. Native vehicle charge limit sensor/number
        if base_target is None and self.sensors.get(SENSOR_CHARGE_LIMIT):
            veh_lim = self.get_sensor_float(SENSOR_CHARGE_LIMIT)
            if veh_lim is not None and 20.0 <= veh_lim <= 100.0:
                base_target = int(round(veh_lim))

        # 3. Active HA-managed charge limit
        if base_target is None and self.storage.settings.get("ha_charge_limit_active"):
            ha_lim = _safe_float(self.storage.settings.get("ha_charge_limit"))
            if ha_lim is not None and 20.0 <= ha_lim <= 100.0:
                base_target = int(round(ha_lim))

        # 4. Configured default target (e.g. 80%)
        if base_target is None:
            base_target = int(self.charge_notify_target_soc or DEFAULT_CHARGE_NOTIFY_TARGET_SOC)

        base_target = max(50, min(100, base_target))

        # Dynamic switch: if charging continues at or above base_target (e.g. >= 80%), switch target to 100%
        if soc is not None and base_target < 100 and soc >= float(base_target) - 0.1:
            return (100, True)
        return (base_target, base_target >= 100)

    def _get_effective_charge_kw_for_monitor(
        self,
        session: dict[str, Any],
        soc: float | None,
        live_kw: float,
        now_ts: float,
    ) -> float:
        """Return live charging power in kW, falling back to wallbox/EVCC or SoC-step-derived AC rate."""
        if live_kw > 0.5:
            return round(live_kw, 2)
        if session.get("is_home"):
            eff = self._effective_active_charge_kw(True)
            if eff > 0.5:
                return round(eff, 2)
        soc_kw = _safe_float(session.get("soc_derived_kw"))
        if soc_kw is not None and 0.5 <= soc_kw <= 350.0:
            return round(soc_kw, 2)
        last_ac = _safe_float(self.storage.settings.get("last_ac_charge_kw"))
        if last_ac is not None and 1.2 <= last_ac <= 22.5 and not self.is_dc_charging_now():
            return round(last_ac, 2)
        return 0.0

    def _estimate_charge_remaining_minutes(
        self,
        soc: float | None,
        target_soc: float,
        eff_kw: float,
        is_dc: bool,
    ) -> float | None:
        """Estimate realistic remaining charging minutes to target_soc (tapering-aware for DC)."""
        if soc is None:
            return None
        if soc >= target_soc - 0.05:
            return 0.0

        if is_dc and eff_kw >= 15.0:
            return max(1.0, self._estimate_dc_tapering_minutes(soc, target_soc, eff_kw))

        if eff_kw > 0.5:
            rem_kwh = max(0.0, ((target_soc - soc) / 100.0) * self.battery_capacity_kwh)
            mins = (rem_kwh / eff_kw) * 60.0
            # Gentle AC balancing buffer above 95% when charging to 100%
            if not is_dc and target_soc >= 99.5 and soc < 100.0:
                top_pct = max(0.0, 100.0 - max(95.0, soc))
                mins += top_pct * 1.2
            return max(1.0, mins)

        veh_end = self.get_charging_estimated_end_dt()
        if veh_end is not None:
            now_local = dt_util.as_local(dt_util.now())
            diff_m = (veh_end - now_local).total_seconds() / 60.0
            if diff_m >= 0.0:
                return max(1.0, diff_m)
        return None

    def _get_dc_expected_corridor_kw(
        self,
        soc: float,
        session: dict[str, Any],
    ) -> tuple[float | None, float | None, str]:
        """Compute expected DC power (kW) & lower corridor threshold at given SoC from learned DC history."""
        default_pts = [
            (0.0, 1.00), (30.0, 1.00), (35.0, 0.96), (45.0, 0.86),
            (55.0, 0.72), (65.0, 0.58), (75.0, 0.48), (80.0, 0.42),
            (85.0, 0.34), (90.0, 0.25), (95.0, 0.16), (100.0, 0.10),
        ]

        def _interp(pts: list[tuple[float, float]], s: float) -> float:
            if s <= pts[0][0]:
                return pts[0][1]
            if s >= pts[-1][0]:
                return pts[-1][1]
            for idx in range(len(pts) - 1):
                s0, v0 = pts[idx]
                s1, v1 = pts[idx + 1]
                if s0 <= s <= s1:
                    f = (s - s0) / max(0.01, s1 - s0)
                    return v0 + f * (v1 - v0)
            return pts[-1][1]

        abs_buckets: dict[int, list[float]] = {}
        hist_peaks: list[float] = []
        for chg in self.storage.charges:
            if str(chg.get("type", "")).upper() != "DC":
                continue
            curve = chg.get("curve") or []
            if len(curve) < 3:
                continue
            pk_vals = [float(p.get("kw") or 0.0) for p in curve if _safe_float(p.get("kw")) is not None]
            pk = max(pk_vals + [float(chg.get("peakKw") or 0.0)])
            if pk < 24.0:
                continue
            hist_peaks.append(pk)
            for pt in curve:
                ps = _safe_float(pt.get("soc"))
                pk_pt = _safe_float(pt.get("kw"))
                if ps is None or pk_pt is None or pk_pt < 5.0:
                    continue
                b = int(round(ps / 5.0) * 5)
                abs_buckets.setdefault(b, []).append(pk_pt)

        expected_kw: float | None = None
        source = "reference"
        if len(abs_buckets) >= 3:
            pts_abs: list[tuple[float, float]] = []
            for b in sorted(abs_buckets.keys()):
                vals = sorted(abs_buckets[b])
                med = vals[len(vals) // 2]
                pts_abs.append((float(b), med))
            if pts_abs[0][0] <= soc <= pts_abs[-1][0]:
                expected_kw = _interp(pts_abs, soc)
                source = "learned"

        if expected_kw is None and self._vehicle_profile and self._vehicle_profile.get("dc_curve"):
            p_curve = [(float(s), float(kw)) for s, kw in self._vehicle_profile["dc_curve"]]
            if p_curve:
                expected_kw = _interp(p_curve, soc)
                source = "catalog"

        if expected_kw is None:
            ref_peak = max(
                float(session.get("kw_peak") or 0.0),
                (sorted(hist_peaks)[len(hist_peaks) // 2] if hist_peaks else 0.0),
                float(self.dc_base_avg_kw or DEFAULT_DC_BASE_AVG_KW) / 0.72,
            )
            if ref_peak < 35.0:
                return (None, None, "none")
            expected_kw = ref_peak * _interp(default_pts, soc)
            source = "reference"

        tol_frac = max(0.10, min(0.50, float(self.dc_corridor_pct) / 100.0))
        lower_kw = max(12.0, expected_kw * (1.0 - tol_frac))
        return (round(expected_kw, 1), round(lower_kw, 1), source)

    async def _async_send_notify(
        self,
        title: str,
        message: str,
        data: dict[str, Any] | None = None,
    ) -> bool:
        if not self.notify_service:
            return False
        svc_name = self.notify_service.strip()
        if svc_name.startswith("notify."):
            svc_name = svc_name.split(".", 1)[1]
        if not svc_name:
            return False
        payload: dict[str, Any] = {"message": message}
        if title:
            payload["title"] = title
        if data:
            payload["data"] = data
        try:
            await self.hass.services.async_call("notify", svc_name, payload, blocking=False)
            return True
        except Exception as err:
            _LOGGER.warning("EV Cockpit (%s): notify.%s failed: %s", self.vehicle_name, svc_name, err)
            return False

    async def _async_clear_live_charge_notification(self) -> None:
        if not self.notify_service:
            self._live_charge_notify_active = False
            self._last_live_notify_sig = None
            return
        if not self._live_charge_notify_active:
            return
        tag = f"ev_cockpit_live_charge_{self.entry.entry_id[:8]}"
        await self._async_send_notify("", "clear_notification", {"tag": tag})
        self._live_charge_notify_active = False
        self._last_live_notify_sig = None

    async def _async_update_live_charge_notification(self, force: bool = False) -> None:
        """Send or silently update the live charging progress notification on the Companion App."""
        if not self.live_charge_notify or not self.notify_service:
            return
        sess = self._active_charge
        if sess is None or not self.is_charging():
            return

        now = dt_util.now()
        now_ts = now.timestamp()
        soc = self.get_live_charging_soc()
        if soc is None:
            return

        live_kw = self.get_charge_power_kw()
        eff_kw = self._get_effective_charge_kw_for_monitor(sess, soc, live_kw, now_ts)
        is_dc = self.is_dc_charging_now() if (live_kw > 0.5 or self.get_charging_type_hint()) else (eff_kw >= 24.0)
        ctype = "DC" if is_dc else "AC"

        target_soc, is_full_target = self._get_active_charge_target_soc(soc)
        rem_min = self._estimate_charge_remaining_minutes(soc, float(target_soc), eff_kw, is_dc)
        soc_int = int(round(soc))

        # Calculate added kWh so far
        start_soc = _safe_float(sess.get("start_soc"))
        added_kwh = max(
            float(sess.get("charger_energy_kwh") or 0.0),
            float(sess.get("evcc_session_kwh") or 0.0),
            max(0.0, ((soc - start_soc) / 100.0) * self.battery_capacity_kwh) if start_soc is not None else 0.0,
        )

        # Deduplicate / throttle silent updates so we don't spam Companion App on jitter
        kw_bucket = round(eff_kw / (5.0 if is_dc else 1.0))
        eta_bucket = int(round(rem_min / 2.0)) if rem_min is not None else -1
        sig = (soc_int, target_soc, kw_bucket, eta_bucket, ctype)
        if (
            not force
            and self._live_charge_notify_active
            and self._last_live_notify_sig == sig
            and (now_ts - self._last_live_notify_ts) < 180.0
        ):
            return

        lang = self._lang_code()
        kw_str = f"{eff_kw:.1f}".replace(".", ",") if lang in ("de", "fr", "es", "pt") else f"{eff_kw:.1f}"
        kwh_str = f"{added_kwh:.1f}".replace(".", ",") if lang in ("de", "fr", "es", "pt") else f"{added_kwh:.1f}"

        eta_part = ""
        eta_ts: int | None = None
        if rem_min is not None and rem_min >= 1.0:
            eta_dt = dt_util.as_local(now) + timedelta(minutes=rem_min)
            eta_ts = int(eta_dt.timestamp())
            eta_hhmm = eta_dt.strftime("%H:%M")
            dur_str = self._format_duration_i18n(rem_min, lang)
            if is_full_target:
                eta_part = {
                    "de": f"Voll (100 %) um {eta_hhmm} Uhr (voll in {dur_str})",
                    "en": f"Full (100%) at {eta_hhmm} (full in {dur_str})",
                    "fr": f"Plein (100 %) à {eta_hhmm} (dans {dur_str})",
                    "es": f"Lleno (100 %) a las {eta_hhmm} (en {dur_str})",
                    "pt": f"Cheio (100 %) às {eta_hhmm} (em {dur_str})",
                }[lang]
            else:
                eta_part = {
                    "de": f"{target_soc} % um {eta_hhmm} Uhr (noch {dur_str})",
                    "en": f"{target_soc}% at {eta_hhmm} ({dur_str} left)",
                    "fr": f"{target_soc} % à {eta_hhmm} (reste {dur_str})",
                    "es": f"{target_soc} % a las {eta_hhmm} (quedan {dur_str})",
                    "pt": f"{target_soc} % às {eta_hhmm} (faltam {dur_str})",
                }[lang]
        elif soc_int >= 100:
            eta_part = {
                "de": "Vollständig geladen (100 %)",
                "en": "Fully charged (100%)",
                "fr": "Charge complète (100 %)",
                "es": "Carga completa (100 %)",
                "pt": "Carga completa (100 %)",
            }[lang]

        title = {
            "de": f"{self.vehicle_name} · Lädt ({ctype} {kw_str} kW)" if eff_kw > 0.5 else f"{self.vehicle_name} · Lädt ({ctype})",
            "en": f"{self.vehicle_name} · Charging ({ctype} {kw_str} kW)" if eff_kw > 0.5 else f"{self.vehicle_name} · Charging ({ctype})",
            "fr": f"{self.vehicle_name} · En charge ({ctype} {kw_str} kW)" if eff_kw > 0.5 else f"{self.vehicle_name} · En charge ({ctype})",
            "es": f"{self.vehicle_name} · Cargando ({ctype} {kw_str} kW)" if eff_kw > 0.5 else f"{self.vehicle_name} · Cargando ({ctype})",
            "pt": f"{self.vehicle_name} · A carregar ({ctype} {kw_str} kW)" if eff_kw > 0.5 else f"{self.vehicle_name} · A carregar ({ctype})",
        }[lang]

        parts = [f"{soc_int} %"]
        if added_kwh >= 0.3:
            parts.append(f"+{kwh_str} kWh")
        if eta_part:
            parts.append(eta_part)
        message = " · ".join(parts)

        is_first = not self._live_charge_notify_active
        tag = f"ev_cockpit_live_charge_{self.entry.entry_id[:8]}"
        notify_data: dict[str, Any] = {
            "tag": tag,
            "live_update": True,
            "sticky": True,
            "persistent": True,
            "alert_once": True,
            "importance": "default" if is_first else "low",
            "notification_icon": "mdi:ev-station",
            "progress": max(0, min(100, soc_int)),
            "progress_max": 100,
            "critical_text": f"{soc_int}%",
            "channel": "ev_cockpit_live_charge",
        }
        if target_soc < 100:
            notify_data["progress_points"] = [{"position": target_soc, "color": "#34E887"}]
        if eta_ts is not None:
            notify_data["chronometer"] = True
            notify_data["when"] = eta_ts
            notify_data["when_relative"] = True
        if self.notification_url:
            notify_data["url"] = self.notification_url
            notify_data["clickAction"] = self.notification_url

        if await self._async_send_notify(title, message, notify_data):
            self._live_charge_notify_active = True
            self._last_live_notify_ts = now_ts
            self._last_live_notify_sig = sig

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
                and self._last_live_climate_notify_sig == sig
                and (now_ts - self._last_live_climate_notify_ts) < 180.0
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
            parts.append({
                "de": f"Neustart alle {interval_min} Min · Schutz < {min_soc} %",
                "en": f"Restart every {interval_min} min · Guard < {min_soc}%",
                "fr": f"Relance toutes les {interval_min} min · Seuil < {min_soc} %",
                "es": f"Reinicio cada {interval_min} min · Límite < {min_soc} %",
                "pt": f"Reinício a cada {interval_min} min · Proteção < {min_soc} %",
            }[lang])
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
            if self.notification_url:
                notify_data["url"] = self.notification_url
                notify_data["clickAction"] = self.notification_url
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
                and self._last_live_climate_notify_sig == sig
                and (now_ts - self._last_live_climate_notify_ts) < 180.0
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
            if self.notification_url:
                notify_data["url"] = self.notification_url
                notify_data["clickAction"] = self.notification_url

        if await self._async_send_notify(title, message, notify_data):
            self._live_climate_notify_active = True
            self._last_live_climate_notify_ts = now_ts
            self._last_live_climate_notify_sig = sig

    def _build_power_alert_eta_suffix(
        self,
        now: datetime,
        soc: float,
        new_kw: float,
        ref_kw: float,
        is_dc: bool,
        lang: str,
    ) -> str:
        """Format updated finish time, remaining duration & delay (+XX min) respecting dynamic 80->100% target."""
        target_soc, is_full_target = self._get_active_charge_target_soc(soc)
        new_rem = self._estimate_charge_remaining_minutes(soc, float(target_soc), new_kw, is_dc)
        old_rem = self._estimate_charge_remaining_minutes(soc, float(target_soc), ref_kw, is_dc)
        if new_rem is None or new_rem < 1.0:
            return ""
        eta_dt = dt_util.as_local(now) + timedelta(minutes=new_rem)
        eta_hhmm = eta_dt.strftime("%H:%M")
        dur_str = self._format_duration_i18n(new_rem, lang)
        delay_m = int(round(new_rem - old_rem)) if (old_rem is not None and new_rem > old_rem + 1.5) else 0
        delay_part = f", +{self._format_duration_i18n(delay_m, lang)}" if delay_m >= 2 else ""

        if is_full_target:
            return {
                "de": f"Voll (100 %) jetzt um {eta_hhmm} Uhr (voll in {dur_str}{delay_part})",
                "en": f"Full (100%) now at {eta_hhmm} (full in {dur_str}{delay_part})",
                "fr": f"Plein (100 %) maintenant à {eta_hhmm} (dans {dur_str}{delay_part})",
                "es": f"Lleno (100 %) ahora a las {eta_hhmm} (en {dur_str}{delay_part})",
                "pt": f"Cheio (100 %) agora às {eta_hhmm} (em {dur_str}{delay_part})",
            }[lang]
        return {
            "de": f"{target_soc} % jetzt um {eta_hhmm} Uhr (noch {dur_str}{delay_part})",
            "en": f"{target_soc}% now at {eta_hhmm} ({dur_str} left{delay_part})",
            "fr": f"{target_soc} % maintenant à {eta_hhmm} (reste {dur_str}{delay_part})",
            "es": f"{target_soc} % ahora a las {eta_hhmm} (quedan {dur_str}{delay_part})",
            "pt": f"{target_soc} % agora às {eta_hhmm} (faltam {dur_str}{delay_part})",
        }[lang]

    async def _async_send_charge_alert(self, title: str, message: str, high_priority: bool = True) -> None:
        if not self.notify_service:
            return
        tag = f"ev_cockpit_charge_alert_{self.entry.entry_id[:8]}"
        notify_data: dict[str, Any] = {
            "tag": tag,
            "notification_icon": "mdi:ev-station",
            "importance": "high" if high_priority else "default",
            "channel": "ev_cockpit_charge_alerts",
        }
        if self.notification_url:
            notify_data["url"] = self.notification_url
            notify_data["clickAction"] = self.notification_url
        await self._async_send_notify(title, message, notify_data)

    def _evaluate_charge_power_alerts(
        self,
        now_ts: float,
        soc: float | None,
        live_kw: float,
        is_dc: bool,
    ) -> None:
        """Detect AC load-sharing power drops and DC charging-curve corridor deviations with hysteresis."""
        sess = self._active_charge
        if sess is None or soc is None or not self.notify_service:
            return
        if not (self.ac_power_drop_alert or self.dc_corridor_alert):
            return

        # Track SoC-step-derived AC power whenever SoC increases (covers vehicles without frequent kW sensor updates)
        last_step_soc = _safe_float(sess.get("last_step_soc"))
        last_step_ts = _safe_float(sess.get("last_step_ts"))
        soc_step_updated = False
        if last_step_soc is None:
            sess["last_step_soc"] = soc
            sess["last_step_ts"] = now_ts
        elif soc >= last_step_soc + 0.8:
            dt_s = now_ts - float(last_step_ts or now_ts)
            if dt_s >= 30.0:
                ds = soc - last_step_soc
                est_kw = ((ds / 100.0) * self.battery_capacity_kwh) / (dt_s / 3600.0)
                if 0.8 <= est_kw <= 350.0:
                    sess["soc_derived_kw"] = round(est_kw, 2)
                    soc_step_updated = True
            sess["last_step_soc"] = soc
            sess["last_step_ts"] = now_ts

        eff_kw = self._get_effective_charge_kw_for_monitor(sess, soc, live_kw, now_ts)
        if eff_kw < 0.8:
            return

        elapsed_s = now_ts - float(sess.get("start_ts") or now_ts)
        lang = self._lang_code()
        now_dt = dt_util.as_local(dt_util.utc_from_timestamp(now_ts))

        def _fmt_kw(val: float, dec: int = 1) -> str:
            s = f"{val:.{dec}f}"
            return s.replace(".", ",") if lang in ("de", "fr", "es", "pt") else s

        # --- 1. AC Load-Sharing / Power Drop Alert ---
        if not is_dc and self.ac_power_drop_alert:
            # Automatically mute during EVCC solar charging or high-SoC balancing (>= 88%)
            if sess.get("via_evcc") or soc >= 88.0:
                sess["ac_drop_confirm"] = 0
                return

            # Learn stable AC baseline after initial ramp-up
            ac_samples: list[float] = sess.setdefault("ac_init_samples", [])
            baseline = _safe_float(sess.get("ac_baseline_kw"))
            if baseline is None:
                if eff_kw >= 2.5 and (live_kw > 0.5 or soc_step_updated):
                    ac_samples.append(eff_kw)
                    if len(ac_samples) > 8:
                        ac_samples.pop(0)
                if len(ac_samples) >= 2 and (elapsed_s >= 120.0 or len(ac_samples) >= 3):
                    s_sorted = sorted(ac_samples)
                    baseline = round(s_sorted[len(s_sorted) // 2], 2)
                    sess["ac_baseline_kw"] = baseline
                return

            # Raise baseline gently if power initially ramped higher
            if eff_kw > baseline * 1.12 and not sess.get("ac_drop_alerted"):
                baseline = round((baseline + eff_kw) / 2.0, 2)
                sess["ac_baseline_kw"] = baseline

            drop_frac = (baseline - eff_kw) / max(0.1, baseline)
            thresh_frac = max(0.10, min(0.60, float(self.ac_power_drop_pct) / 100.0))

            if drop_frac >= thresh_frac:
                if not sess.get("ac_drop_alerted"):
                    first_low_ts = _safe_float(sess.get("ac_drop_first_ts"))
                    if first_low_ts is None:
                        sess["ac_drop_first_ts"] = now_ts
                        sess["ac_drop_confirm"] = 1
                    else:
                        sess["ac_drop_confirm"] = int(sess.get("ac_drop_confirm") or 0) + 1
                    confirmed = (
                        (int(sess.get("ac_drop_confirm") or 0) >= 2 and (now_ts - float(sess["ac_drop_first_ts"])) >= 60.0)
                        or (soc_step_updated and drop_frac >= thresh_frac)
                    )
                    if confirmed:
                        sess["ac_drop_alerted"] = True
                        sess["ac_alert_kw"] = eff_kw
                        drop_pct = int(round(drop_frac * 100.0))
                        eta_txt = self._build_power_alert_eta_suffix(now_dt, soc, eff_kw, baseline, False, lang)
                        title = {
                            "de": f"{self.vehicle_name} · AC-Ladeleistung gefallen",
                            "en": f"{self.vehicle_name} · AC Charging Power Dropped",
                            "fr": f"{self.vehicle_name} · Puissance AC en baisse",
                            "es": f"{self.vehicle_name} · Potencia AC reducida",
                            "pt": f"{self.vehicle_name} · Potência AC reduzida",
                        }[lang]
                        body = {
                            "de": f"{_fmt_kw(eff_kw)} kW statt {_fmt_kw(baseline)} kW (−{drop_pct} %) bei {round(soc)} %",
                            "en": f"{_fmt_kw(eff_kw)} kW instead of {_fmt_kw(baseline)} kW (−{drop_pct}%) at {round(soc)}%",
                            "fr": f"{_fmt_kw(eff_kw)} kW au lieu de {_fmt_kw(baseline)} kW (−{drop_pct} %) à {round(soc)} %",
                            "es": f"{_fmt_kw(eff_kw)} kW en vez de {_fmt_kw(baseline)} kW (−{drop_pct} %) al {round(soc)} %",
                            "pt": f"{_fmt_kw(eff_kw)} kW em vez de {_fmt_kw(baseline)} kW (−{drop_pct} %) a {round(soc)} %",
                        }[lang]
                        msg = f"{body} · {eta_txt}" if eta_txt else body
                        self.hass.async_create_task(self._async_send_charge_alert(title, msg, high_priority=True))
            else:
                sess["ac_drop_first_ts"] = None
                sess["ac_drop_confirm"] = 0
                # Recovery hysteresis: notify once if power clearly recovered toward baseline
                if sess.get("ac_drop_alerted") and eff_kw >= baseline * (1.0 - thresh_frac * 0.45):
                    sess["ac_drop_alerted"] = False
                    eta_txt = self._build_power_alert_eta_suffix(
                        now_dt, soc, eff_kw, float(sess.get("ac_alert_kw") or eff_kw), False, lang
                    )
                    title = {
                        "de": f"{self.vehicle_name} · AC-Ladeleistung wieder normal",
                        "en": f"{self.vehicle_name} · AC Charging Power Restored",
                        "fr": f"{self.vehicle_name} · Puissance AC rétablie",
                        "es": f"{self.vehicle_name} · Potencia AC restablecida",
                        "pt": f"{self.vehicle_name} · Potência AC restabelecida",
                    }[lang]
                    body = {
                        "de": f"Wieder {_fmt_kw(eff_kw)} kW bei {round(soc)} %",
                        "en": f"Back to {_fmt_kw(eff_kw)} kW at {round(soc)}%",
                        "fr": f"Retour à {_fmt_kw(eff_kw)} kW à {round(soc)} %",
                        "es": f"De nuevo {_fmt_kw(eff_kw)} kW al {round(soc)} %",
                        "pt": f"Novamente {_fmt_kw(eff_kw)} kW a {round(soc)} %",
                    }[lang]
                    msg = f"{body} · {eta_txt}" if eta_txt else body
                    self.hass.async_create_task(self._async_send_charge_alert(title, msg, high_priority=False))
            return

        # --- 2. DC Charging Curve Corridor & HPC Load-Sharing Alert ---
        if is_dc and self.dc_corridor_alert:
            if elapsed_s < 90.0 or soc < 5.0 or soc > 85.0:
                return
            expected_kw, lower_kw, _ = self._get_dc_expected_corridor_kw(soc, sess)
            if expected_kw is None or lower_kw is None or expected_kw < 25.0:
                return

            # Also check sudden HPC load-sharing cliff drop (> 25% sharper than expected tapering)
            prev_dc = sess.get("dc_prev_sample")
            sudden_drop = False
            if isinstance(prev_dc, list) and len(prev_dc) == 3:
                p_ts, p_soc, p_kw = float(prev_dc[0]), float(prev_dc[1]), float(prev_dc[2])
                if 15.0 <= (now_ts - p_ts) <= 180.0 and p_kw >= 40.0:
                    prev_exp, _, _ = self._get_dc_expected_corridor_kw(p_soc, sess)
                    exp_ratio = (expected_kw / prev_exp) if (prev_exp and prev_exp > 10.0) else 1.0
                    adj_prev_kw = p_kw * min(1.0, exp_ratio)
                    if adj_prev_kw > 30.0 and ((adj_prev_kw - eff_kw) / adj_prev_kw) >= 0.25:
                        sudden_drop = True
            sess["dc_prev_sample"] = [now_ts, soc, eff_kw]

            below_corridor = eff_kw < lower_kw
            if below_corridor or sudden_drop:
                if not sess.get("dc_corridor_alerted"):
                    first_dc_ts = _safe_float(sess.get("dc_drop_first_ts"))
                    if first_dc_ts is None:
                        sess["dc_drop_first_ts"] = now_ts
                        sess["dc_drop_confirm"] = 1
                    else:
                        sess["dc_drop_confirm"] = int(sess.get("dc_drop_confirm") or 0) + 1
                    confirmed = (
                        int(sess.get("dc_drop_confirm") or 0) >= 2
                        and (now_ts - float(sess["dc_drop_first_ts"])) >= 45.0
                    )
                    if confirmed:
                        sess["dc_corridor_alerted"] = True
                        ref_kw = max(expected_kw, eff_kw + 1.0)
                        drop_pct = max(1, int(round(((ref_kw - eff_kw) / ref_kw) * 100.0)))
                        eta_txt = self._build_power_alert_eta_suffix(now_dt, soc, eff_kw, ref_kw, True, lang)
                        title = {
                            "de": f"{self.vehicle_name} · DC-Ladekurve unter Erwartung",
                            "en": f"{self.vehicle_name} · DC Power Below Curve",
                            "fr": f"{self.vehicle_name} · Puissance DC sous la courbe",
                            "es": f"{self.vehicle_name} · Potencia DC bajo la curva",
                            "pt": f"{self.vehicle_name} · Potência DC abaixo da curva",
                        }[lang]
                        body = {
                            "de": f"{_fmt_kw(eff_kw, 0)} kW statt ~{_fmt_kw(ref_kw, 0)} kW (−{drop_pct} %) bei {round(soc)} %",
                            "en": f"{_fmt_kw(eff_kw, 0)} kW instead of ~{_fmt_kw(ref_kw, 0)} kW (−{drop_pct}%) at {round(soc)}%",
                            "fr": f"{_fmt_kw(eff_kw, 0)} kW au lieu de ~{_fmt_kw(ref_kw, 0)} kW (−{drop_pct} %) à {round(soc)} %",
                            "es": f"{_fmt_kw(eff_kw, 0)} kW en vez de ~{_fmt_kw(ref_kw, 0)} kW (−{drop_pct} %) al {round(soc)} %",
                            "pt": f"{_fmt_kw(eff_kw, 0)} kW em vez de ~{_fmt_kw(ref_kw, 0)} kW (−{drop_pct} %) a {round(soc)} %",
                        }[lang]
                        msg = f"{body} · {eta_txt}" if eta_txt else body
                        self.hass.async_create_task(self._async_send_charge_alert(title, msg, high_priority=True))
            else:
                sess["dc_drop_first_ts"] = None
                sess["dc_drop_confirm"] = 0
                tol_frac = max(0.10, min(0.50, float(self.dc_corridor_pct) / 100.0))
                if sess.get("dc_corridor_alerted") and eff_kw >= expected_kw * (1.0 - tol_frac * 0.45):
                    sess["dc_corridor_alerted"] = False

    async def _async_send_charge_complete_notification(self, record: dict[str, Any]) -> None:
        if not self.charge_complete_notify or not self.notify_service:
            return
        lang = self._lang_code()
        dec_sep = "," if lang in ("de", "fr", "es", "pt") else "."
        kwh_s = f"{float(record.get('kwh') or 0.0):.1f}".replace(".", dec_sep)
        cost_s = f"{float(record.get('cost') or 0.0):.2f}".replace(".", dec_sep)
        sym = self.currency_symbol
        dur_s = self._format_duration_i18n(float(record.get("duration") or 1.0), lang)
        s0 = record.get("socStart")
        s1 = record.get("socEnd")
        soc_span = f"{s0} % → {s1} %" if (s0 is not None and s1 is not None) else (f"{s1} %" if s1 is not None else "")
        loc = str(record.get("location") or "").strip()

        title = {
            "de": f"{self.vehicle_name} · Ladevorgang beendet",
            "en": f"{self.vehicle_name} · Charging Complete",
            "fr": f"{self.vehicle_name} · Recharge terminée",
            "es": f"{self.vehicle_name} · Carga finalizada",
            "pt": f"{self.vehicle_name} · Carregamento concluído",
        }[lang]
        parts = [p for p in (soc_span, f"+{kwh_s} kWh", f"{cost_s} {sym}", dur_s, loc) if p]
        tag = f"ev_cockpit_charge_done_{self.entry.entry_id[:8]}"
        notify_data: dict[str, Any] = {
            "tag": tag,
            "notification_icon": "mdi:battery-check",
            "channel": "ev_cockpit_charge_alerts",
        }
        if self.notification_url:
            notify_data["url"] = self.notification_url
            notify_data["clickAction"] = self.notification_url
        await self._async_send_notify(title, " · ".join(parts), notify_data)

    def _on_charge_or_soc_change(self) -> None:
        charging = self.is_charging()
        soc = self.get_live_charging_soc() if charging else self.get_sensor_float(SENSOR_SOC)
        kw = self.get_charge_power_kw()
        evcc_here = self.is_evcc_active_for_vehicle()

        if kw > 0.5:
            self.storage.settings["last_charge_kw"] = round(kw, 1)
            if kw < 24.0:
                self.storage.settings["last_ac_charge_kw"] = round(kw, 1)

        if charging:
            now = dt_util.now()
            now_ts = now.timestamp()
            if self._active_standby is not None:
                self.hass.async_create_task(self._finish_standby_session())
            if self._active_charge is None:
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
                    "pauses": [],
                    "paused_since_ts": None,
                    "paused_soc": None,
                    "kw_sum": 0.0,
                    "kw_count": 0,
                    "kw_peak": 0.0,
                    "charger_energy_kwh": self.get_charger_energy_output_kwh() or 0.0,
                    "is_home": is_home_now,
                    "via_evcc": evcc_here,
                    "evcc_total_start": self.get_evcc_total_energy_kwh() if evcc_here else None,
                    "evcc_session_kwh": 0.0,
                    "evcc_solar_pct": self.get_evcc_solar_pct() if evcc_here else None,
                    "evcc_session_cost": None,
                    "evcc_price_per_kwh": None,
                    "wb_energy_start": self.get_home_wallbox_energy_kwh(),
                    "last_cost_ts": now_ts,
                    "last_cost_kw": init_kw,
                    "last_tariff_price": init_price,
                    "kwh_acc": 0.0,
                    "cost_acc": 0.0,
                    "price_samples": [init_price] if init_price is not None else [],
                }
                if self.dynamic_charge_polling and not evcc_here:
                    self._start_charge_polling_loop()
            else:
                # Resuming from an EVCC PV cloud pause -> record pause marker on the continuous curve
                p_since = _safe_float(self._active_charge.get("paused_since_ts"))
                if p_since is not None:
                    gap_min = round((now_ts - p_since) / 60.0)
                    if gap_min >= 2:
                        p_soc = self._active_charge.get("paused_soc")
                        if p_soc is None and soc is not None:
                            p_soc = round(soc)
                        if p_soc is not None:
                            s_dt = dt_util.as_local(dt_util.utc_from_timestamp(p_since))
                            self._active_charge.setdefault("pauses", []).append(
                                {
                                    "soc": int(round(float(p_soc))),
                                    "durationMin": int(gap_min),
                                    "startTime": s_dt.strftime("%H:%M"),
                                    "endTime": now.strftime("%H:%M"),
                                    "startTs": int(p_since * 1000),
                                    "endTs": int(now_ts * 1000),
                                }
                            )
                    self._active_charge["paused_since_ts"] = None
                    self._active_charge["paused_soc"] = None
                    self._active_charge["last_cost_ts"] = now_ts
                self._accumulate_active_charge_cost(now_ts)

            self._update_active_evcc_snapshot()

            chg_out = self.get_charger_energy_output_kwh()
            if chg_out is not None and chg_out > float(self._active_charge.get("charger_energy_kwh") or 0.0):
                self._active_charge["charger_energy_kwh"] = chg_out

            if soc is not None:
                s_int = round(soc)
                if self._active_charge.get("start_soc") is None:
                    self._active_charge["start_soc"] = s_int
                if kw > 0.3:
                    curve: list[dict[str, Any]] = self._active_charge["curve"]
                    self._active_charge["kw_sum"] = round(float(self._active_charge.get("kw_sum") or 0.0) + kw, 3)
                    self._active_charge["kw_count"] = int(self._active_charge.get("kw_count") or 0) + 1
                    if kw > float(self._active_charge.get("kw_peak") or 0.0):
                        self._active_charge["kw_peak"] = round(kw, 1)
                    if curve and curve[-1]["soc"] == s_int:
                        curve[-1]["kw"] = round((curve[-1]["kw"] + kw) / 2.0, 1)
                    else:
                        curve.append({"soc": s_int, "kw": round(kw, 1)})

            # Evaluate AC load-sharing / DC corridor alerts & update live charging notification
            if self._active_charge is not None and soc is not None:
                is_dc_live = self.is_dc_charging_now() if (kw > 0.5 or self.get_charging_type_hint()) else False
                self._evaluate_charge_power_alerts(now_ts, soc, kw, is_dc_live)
                if self.live_charge_notify and self.notify_service:
                    is_fresh = not self._live_charge_notify_active
                    self.hass.async_create_task(self._async_update_live_charge_notification(force=is_fresh))

            # Respect EVCC as home charge controller (avoid fighting EVCC with HA Charge Limit pause)
            if (
                not evcc_here
                and self.capabilities.get("ha_charge_limit")
                and self.storage.settings.get("ha_charge_limit_active")
                and not self._ha_limit_triggered_in_session
                and soc is not None
                and soc >= float(self.storage.settings.get("ha_charge_limit", 80))
            ):
                self._ha_limit_triggered_in_session = True
                self.hass.async_create_task(self._pause_charging())
        elif self._active_charge is not None:
            self._accumulate_active_charge_cost()
            self._update_active_evcc_snapshot()

            # Keep EVCC PV session open (paused) while still connected at the EVCC loadpoint & not driving
            if self._active_charge.get("via_evcc") and evcc_here and not self.is_ignition_on():
                if self._active_charge.get("paused_since_ts") is None:
                    self._active_charge["paused_since_ts"] = dt_util.now().timestamp()
                    self._active_charge["paused_soc"] = round(soc) if soc is not None else None
                    self._active_charge["last_cost_kw"] = 0.0
                return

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
        now_ts = dt_util.now().timestamp()
        end_soc = self.get_live_charging_soc()
        start_soc = session.get("start_soc")
        end_soc_int = round(end_soc) if end_soc is not None else start_soc
        dur_min = max(1, round((now_ts - float(session["start_ts"])) / 60.0))

        d_soc = (end_soc_int - start_soc) if (start_soc is not None and end_soc_int is not None) else 0
        kw_count = int(session.get("kw_count") or 0)
        kw_sum = float(session.get("kw_sum") or 0.0)
        kw_peak = float(session.get("kw_peak") or 0.0)
        legacy_kws: list[float] = session.get("kws", [])
        if kw_count > 0:
            avg_kw = round(kw_sum / kw_count, 1)
            peak_kw = round(max(kw_peak, avg_kw), 1)
        elif legacy_kws:
            avg_kw = round(sum(legacy_kws) / len(legacy_kws), 1)
            peak_kw = round(max(legacy_kws), 1)
        else:
            avg_kw = 0.0
            peak_kw = 0.0

        kwh = round(max(0.0, d_soc / 100.0 * self.battery_capacity_kwh), 1)
        charger_out = max(
            float(session.get("charger_energy_kwh") or 0.0),
            float(self.get_charger_energy_output_kwh() or 0.0),
        )
        if charger_out >= 0.5 and charger_out <= (self.battery_capacity_kwh * 1.45):
            if kwh <= 0 or charger_out >= kwh * 0.85:
                kwh = round(charger_out, 1)
        if kwh <= 0 and avg_kw > 0 and dur_min >= 2:
            kwh = round(avg_kw * (dur_min / 60.0), 1)
        await self._async_clear_live_charge_notification()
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

        via_evcc = bool(session.get("via_evcc"))
        is_home = bool(via_evcc or session.get("is_home") or (ctype == "AC" and self.is_at_home(session)))
        energy_source = "vehicle"

        # Prefer exact EVCC session energy / total meter when charged via EVCC
        if via_evcc and ctype == "AC":
            evcc_kwh = _safe_float(session.get("evcc_session_kwh"))
            if evcc_kwh is not None and 0.5 <= evcc_kwh <= (self.battery_capacity_kwh * 1.45):
                kwh = round(evcc_kwh, 2)
                energy_source = "evcc"
            else:
                evcc_t0 = _safe_float(session.get("evcc_total_start"))
                evcc_t1 = self.get_evcc_total_energy_kwh()
                if evcc_t0 is not None and evcc_t1 is not None and evcc_t1 > evcc_t0:
                    evcc_delta = evcc_t1 - evcc_t0
                    if 0.5 <= evcc_delta <= (self.battery_capacity_kwh * 1.45):
                        kwh = round(evcc_delta, 2)
                        energy_source = "evcc"

        # Prefer exact wallbox gross energy meter when charging at home without EVCC session meter
        if energy_source != "evcc" and is_home and ctype == "AC":
            wb_start = _safe_float(session.get("wb_energy_start"))
            wb_end = self.get_home_wallbox_energy_kwh()
            if wb_end is not None:
                wb_delta = (wb_end - wb_start) if (wb_start is not None and wb_end >= wb_start) else wb_end
                if 0.5 <= wb_delta <= (self.battery_capacity_kwh * 1.45):
                    kwh = round(wb_delta, 2)
                    energy_source = "wallbox"

        solar_pct = _safe_float(session.get("evcc_solar_pct")) if via_evcc else None
        solar_kwh = round(kwh * (solar_pct / 100.0), 2) if (solar_pct is not None and kwh > 0) else None
        grid_kwh = round(max(0.0, kwh - solar_kwh), 2) if solar_kwh is not None else None

        tariff_source = "fallback"
        avg_tariff: float | None = None
        evcc_cost = _safe_float(session.get("evcc_session_cost")) if via_evcc else None
        evcc_ppk = _safe_float(session.get("evcc_price_per_kwh")) if via_evcc else None

        if via_evcc and ctype == "AC" and (evcc_cost is not None or evcc_ppk is not None):
            if evcc_cost is not None:
                cost = round(max(0.0, evcc_cost), 2)
                avg_tariff = round(cost / kwh, 4) if kwh > 0.05 else (evcc_ppk or 0.0)
            else:
                assert evcc_ppk is not None
                avg_tariff = round(evcc_ppk, 4)
                cost = round(kwh * avg_tariff, 2)
            tariff_source = "evcc"
        elif is_home and ctype == "AC" and self.has_home_tariff_config:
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
                if grid_kwh is not None:
                    cost = round(grid_kwh * avg_tariff, 2)
                    avg_tariff = round(cost / kwh, 4) if kwh > 0.05 else avg_tariff
                else:
                    cost = round(kwh * avg_tariff, 2)
                tariff_source = "evcc" if via_evcc else "dynamic_home"
            else:
                cost = round((grid_kwh if grid_kwh is not None else kwh) * self.avg_price_per_kwh, 2)
        else:
            cost = round((grid_kwh if grid_kwh is not None else kwh) * self.avg_price_per_kwh, 2)

        gps_now = self.get_gps_coords()
        if gps_now and self._is_coords_near_home(gps_now[0], gps_now[1]):
            is_home = True

        default_loc = (
            self._home_location_label(via_evcc=via_evcc)
            if (is_home and ctype == "AC")
            else ("DC Schnellladung" if ctype == "DC" else "AC Ladevorgang")
        )

        # Exclude prolonged PV pause times from pure charging duration if pauses were recorded
        pauses_list = list(session.get("pauses") or [])
        total_pause_min = sum(int(p.get("durationMin") or 0) for p in pauses_list if isinstance(p, dict))
        eff_dur_min = max(1, dur_min - total_pause_min) if total_pause_min < dur_min else dur_min

        record: dict[str, Any] = {
            "id": str(int(session["start_ts"] * 1000)),
            "date": session["date"],
            "time": session["time"],
            "ts": int(session["start_ts"] * 1000),
            "endTs": int(now_ts * 1000),
            "kwh": kwh,
            "cost": cost,
            "type": ctype,
            "location": default_loc,
            "duration": eff_dur_min,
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
        if pauses_list:
            record["pauses"] = pauses_list
        if solar_pct is not None:
            record["solarPct"] = solar_pct
            record["solarKwh"] = solar_kwh
            record["gridKwh"] = grid_kwh
        if gps_now:
            record["lat"] = gps_now[0]
            record["lon"] = gps_now[1]
        await self._async_resolve_charge_location(record)
        if self.ice_comparison_enabled:
            fp_val, fp_src, fp_cc = await self.async_resolve_fuel_price_for_charge(record)
            record["fuelCountry"] = fp_cc
            record["fuelType"] = self.ice_fuel_type
            record["fuelPricePerLiter"] = fp_val
            record["fuelPriceSource"] = fp_src
            g_val, g_src = self.get_grid_co2_g_kwh(fp_cc, is_today=True)
            record["gridCo2GKwh"] = g_val
            record["gridCo2Source"] = g_src
        await self.storage.async_add_charge(record)
        await self.async_recompute_cost_ledger()
        await self._async_send_charge_complete_notification(record)
        if not self.is_charging() and not self.is_ignition_on():
            self._start_standby_session()

    @staticmethod
    def _charge_end_ts_ms(ch: dict[str, Any]) -> int:
        end_ts = int(ch.get("endTs") or 0)
        start_ts = int(ch.get("ts") or 0)
        if end_ts > start_ts:
            return end_ts
        dur_min = max(1.0, float(ch.get("duration") or 1.0))
        return int(start_ts + dur_min * 60000)

    @staticmethod
    def _merge_charge_curves(parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Merge SoC->kW charging curves across multiple sub-sessions into one continuous curve."""
        buckets: dict[int, list[float]] = {}
        for part in parts:
            for pt in (part.get("curve") or []):
                if not isinstance(pt, dict):
                    continue
                s = _safe_float(pt.get("soc"))
                k = _safe_float(pt.get("kw"))
                if s is None or k is None or k <= 0.1:
                    continue
                buckets.setdefault(round(s), []).append(k)
        return [
            {"soc": s, "kw": round(sum(vals) / len(vals), 1)}
            for s, vals in sorted(buckets.items())
        ]

    @classmethod
    def _extract_charge_pauses(cls, ordered_parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Extract pause markers (SoC + duration) between interrupted charging sub-sessions."""
        pauses: list[dict[str, Any]] = []
        seen_keys: set[tuple[int, int]] = set()

        # Preserve any pauses already stored on sub-sessions
        for part in ordered_parts:
            for ex_p in (part.get("pauses") or []):
                if not isinstance(ex_p, dict):
                    continue
                p_soc = _safe_float(ex_p.get("soc"))
                p_dur = _safe_float(ex_p.get("durationMin"))
                if p_soc is None or p_dur is None or p_dur < 1:
                    continue
                key = (round(p_soc), round(p_dur))
                if key not in seen_keys:
                    seen_keys.add(key)
                    pauses.append(dict(ex_p))

        for idx in range(len(ordered_parts) - 1):
            a = ordered_parts[idx]
            b = ordered_parts[idx + 1]
            a_end_ms = cls._charge_end_ts_ms(a)
            b_start_ms = int(b.get("ts") or 0)
            if b_start_ms <= a_end_ms:
                continue
            gap_min = round((b_start_ms - a_end_ms) / 60000.0)
            if gap_min < 2:
                continue

            soc_a = _safe_float(a.get("socEnd"))
            soc_b = _safe_float(b.get("socStart"))
            if soc_a is None and isinstance(a.get("curve"), list) and a["curve"]:
                soc_a = _safe_float(a["curve"][-1].get("soc"))
            if soc_b is None and isinstance(b.get("curve"), list) and b["curve"]:
                soc_b = _safe_float(b["curve"][0].get("soc"))
            if soc_a is not None and soc_b is not None:
                pause_soc = round((soc_a + soc_b) / 2.0)
            elif soc_a is not None:
                pause_soc = round(soc_a)
            elif soc_b is not None:
                pause_soc = round(soc_b)
            else:
                continue

            key = (pause_soc, int(gap_min))
            if key in seen_keys:
                continue
            seen_keys.add(key)
            s_dt = dt_util.as_local(dt_util.utc_from_timestamp(a_end_ms / 1000.0))
            e_dt = dt_util.as_local(dt_util.utc_from_timestamp(b_start_ms / 1000.0))
            pauses.append(
                {
                    "soc": pause_soc,
                    "durationMin": int(gap_min),
                    "startTime": s_dt.strftime("%H:%M"),
                    "endTime": e_dt.strftime("%H:%M"),
                    "startTs": a_end_ms,
                    "endTs": b_start_ms,
                }
            )

        pauses.sort(key=lambda x: (int(x.get("soc") or 0), int(x.get("startTs") or 0)))
        return pauses

    async def _reconcile_charge_log_entry(self, raw_entry: dict[str, Any]) -> bool:
        """Reconcile vehicle charge log against all overlapping stored charges, merging interruptions with pause markers."""
        entry = dict(raw_entry)
        log_key = str(entry.pop("_log_key", ""))
        win_start_ms = int(entry.pop("_win_start_ms", entry.get("ts") or 0))
        win_end_ms = int(entry.pop("_win_end_ms", self._charge_end_ts_ms(entry)))
        if not log_key or log_key == self._last_charge_log_key:
            return False

        self._last_charge_log_key = log_key
        self.storage.settings["last_charge_log_key"] = log_key

        pad_ms = 10 * 60 * 1000
        lo_ms = win_start_ms - pad_ms
        hi_ms = win_end_ms + pad_ms

        matched: list[dict[str, Any]] = []
        remaining: list[dict[str, Any]] = []
        for existing in self.storage.charges:
            ex_start = int(existing.get("ts") or 0)
            ex_end = self._charge_end_ts_ms(existing)
            overlaps = ex_start <= hi_ms and ex_end >= lo_ms
            if overlaps:
                matched.append(existing)
            else:
                remaining.append(existing)

        if matched:
            matched.sort(key=lambda x: int(x.get("ts") or 0))
            merged_curve = self._merge_charge_curves(matched)
            pauses = self._extract_charge_pauses(matched)

            is_home = any(bool(m.get("isHome")) for m in matched)
            meter_parts = [m for m in matched if m.get("energySource") in ("evcc", "wallbox")]
            if meter_parts:
                kwh = round(sum(float(m.get("kwh") or 0.0) for m in meter_parts), 2)
                energy_source = "evcc" if any(m.get("energySource") == "evcc" for m in meter_parts) else "wallbox"
            else:
                kwh = float(entry["kwh"])
                energy_source = "charge_log"

            curve_peak = max((float(p.get("kw") or 0.0) for p in merged_curve), default=0.0)
            sub_peak = max((float(m.get("peakKw") or 0.0) for m in matched), default=0.0)
            avg_kw = float(entry.get("avgKw") or 0.0)
            if avg_kw <= 0.0:
                tot_d = sum(max(1.0, float(m.get("duration") or 0.0)) for m in matched)
                avg_kw = round(kwh / (tot_d / 60.0), 1) if tot_d > 0 else 0.0
            peak_kw = round(max(curve_peak, sub_peak, float(entry.get("peakKw") or 0.0), avg_kw), 1)

            ctype = str(entry.get("type") or "AC").upper()
            if peak_kw >= 24.0:
                ctype = "DC"

            # Prefer exact address from vehicle charge log (unless generic or home wallbox label)
            generic_locs = {"", "DC Schnellladung", "AC Ladevorgang", "Ladestation"}
            log_loc = str(entry.get("location") or "").strip()
            existing_loc = next(
                (str(m.get("location") or "").strip() for m in matched if str(m.get("location") or "").strip() not in generic_locs),
                "",
            )
            lat_merged = entry.get("lat") if entry.get("lat") is not None else next((m.get("lat") for m in matched if m.get("lat") is not None), None)
            lon_merged = entry.get("lon") if entry.get("lon") is not None else next((m.get("lon") for m in matched if m.get("lon") is not None), None)
            if self._is_coords_near_home(_safe_float(lat_merged), _safe_float(lon_merged)):
                is_home = True

            manual_loc_part = next((m for m in matched if m.get("locationManual") and str(m.get("location") or "").strip()), None)
            if manual_loc_part:
                location = str(manual_loc_part["location"]).strip()
            elif is_home and ctype == "AC":
                location = self._home_location_label()
            elif entry.get("cpo"):
                location = str(entry["cpo"]).strip()
            elif log_loc not in generic_locs:
                location = log_loc
            elif existing_loc:
                location = existing_loc
            else:
                location = "DC Schnellladung" if ctype == "DC" else "AC Ladevorgang"

            manual_parts = [m for m in matched if m.get("costManual")]
            dyn_parts = [
                m for m in matched
                if m.get("tariffSource") in ("evcc", "dynamic_home") and _safe_float(m.get("avgTariff")) is not None
            ]
            cost_manual = False
            tariff_source = "fallback"
            avg_tariff: float | None = None

            if manual_parts:
                cost_manual = True
                cost = round(sum(float(m.get("cost") or 0.0) for m in manual_parts), 2)
                tariff_source = str(manual_parts[0].get("tariffSource") or "manual")
            elif dyn_parts:
                w_kwh = sum(max(0.1, float(m.get("kwh") or 0.0)) for m in dyn_parts)
                w_cost = sum(max(0.1, float(m.get("kwh") or 0.0)) * float(m["avgTariff"]) for m in dyn_parts)
                avg_tariff = round(w_cost / w_kwh, 4) if w_kwh > 0 else float(dyn_parts[0]["avgTariff"])
                cost = round(kwh * avg_tariff, 2)
                tariff_source = "evcc" if any(m.get("tariffSource") == "evcc" for m in dyn_parts) else "dynamic_home"
            else:
                cost = round(kwh * self.avg_price_per_kwh, 2)

            soc_start = entry.get("socStart") if entry.get("socStart") is not None else matched[0].get("socStart")
            soc_end = entry.get("socEnd") if entry.get("socEnd") is not None else matched[-1].get("socEnd")
            dur_min = int(entry.get("duration") or 0) or sum(max(1, int(m.get("duration") or 0)) for m in matched)
            odo = max([int(m.get("odometer") or 0) for m in matched] + [int(entry.get("odometer") or 0)])

            consolidated: dict[str, Any] = {
                "id": str(entry.get("id") or entry.get("ts") or matched[0].get("id")),
                "date": entry.get("date") or matched[0].get("date") or "",
                "time": entry.get("time") or matched[0].get("time") or "",
                "ts": int(entry.get("ts") or matched[0].get("ts") or 0),
                "endTs": int(entry.get("endTs") or self._charge_end_ts_ms(matched[-1])),
                "kwh": round(kwh, 2 if energy_source == "wallbox" else 1),
                "cost": cost,
                "costManual": cost_manual,
                "type": ctype,
                "location": location,
                "duration": dur_min,
                "socStart": soc_start,
                "socEnd": soc_end,
                "peakKw": peak_kw,
                "avgKw": round(avg_kw, 1),
                "curve": merged_curve,
                "odometer": odo,
                "isHome": is_home and ctype == "AC",
                "tariffSource": tariff_source,
                "energySource": energy_source,
                "chargeLogMerged": True,
                "calcVersion": CALC_ENGINE_VERSION,
                "dataVersion": VERSION,
            }
            if avg_tariff is not None:
                consolidated["avgTariff"] = avg_tariff
            solar_parts = [m for m in matched if _safe_float(m.get("solarPct")) is not None]
            if solar_parts and kwh > 0:
                sol_kwh_sum = sum(
                    float(m.get("solarKwh")) if _safe_float(m.get("solarKwh")) is not None
                    else float(m.get("kwh") or 0.0) * (float(m["solarPct"]) / 100.0)
                    for m in solar_parts
                )
                sol_pct_merged = round(max(0.0, min(100.0, (sol_kwh_sum / max(0.1, kwh)) * 100.0)), 1)
                consolidated["solarPct"] = sol_pct_merged
                consolidated["solarKwh"] = round(kwh * (sol_pct_merged / 100.0), 2)
                consolidated["gridKwh"] = round(max(0.0, kwh - consolidated["solarKwh"]), 2)
            if pauses:
                consolidated["pauses"] = pauses
            if entry.get("fuelCountry"):
                consolidated["fuelCountry"] = entry["fuelCountry"]
            if lat_merged is not None and lon_merged is not None:
                consolidated["lat"] = lat_merged
                consolidated["lon"] = lon_merged
            if manual_loc_part:
                consolidated["locationManual"] = True
            if entry.get("cpo"):
                consolidated["cpo"] = entry["cpo"]
            if entry.get("stationAddress"):
                consolidated["stationAddress"] = entry["stationAddress"]
            for m in matched:
                if isinstance(m.get("tags"), list) and m["tags"]:
                    consolidated["tags"] = list(dict.fromkeys([*(consolidated.get("tags") or []), *m["tags"]]))
                if isinstance(m.get("excludedTags"), list) and m["excludedTags"]:
                    consolidated["excludedTags"] = list(dict.fromkeys([*(consolidated.get("excludedTags") or []), *m["excludedTags"]]))
                if m.get("greenPowerManual"):
                    consolidated["greenPower"] = bool(m.get("greenPower"))
                    consolidated["greenPowerManual"] = True
            await self._async_resolve_charge_location(consolidated)
            if self.ice_comparison_enabled:
                fp_val, fp_src, fp_cc = await self.async_resolve_fuel_price_for_charge(consolidated)
                consolidated["fuelCountry"] = fp_cc
                consolidated["fuelType"] = self.ice_fuel_type
                consolidated["fuelPricePerLiter"] = fp_val
                consolidated["fuelPriceSource"] = fp_src
                is_td = str(consolidated.get("date") or "")[:10] >= dt_util.now().strftime("%Y-%m-%d")
                g_val, g_src = self.get_grid_co2_g_kwh(fp_cc, is_today=is_td)
                consolidated["gridCo2GKwh"] = g_val
                consolidated["gridCo2Source"] = g_src

            self.storage.data["charges"] = [consolidated] + remaining
            self.storage.data["charges"].sort(key=lambda c: c.get("ts", 0), reverse=True)
            self.storage.data["charges"] = self.storage.data["charges"][:1000]
            await self.async_recompute_cost_ledger()
            _LOGGER.info(
                "EV Cockpit (%s): merged %d charge record(s) with vehicle charge log (%s, %.1f kWh, %d pause(s))",
                self.vehicle_name,
                len(matched),
                location,
                consolidated["kwh"],
                len(pauses),
            )
            return True

        # Standalone charge log entry without live session: apply dynamic home tariff & resolve CPO/address/Zuhause
        is_home_standalone = bool(
            (entry.get("type") == "AC" and self.is_at_home())
            or self._is_coords_near_home(_safe_float(entry.get("lat")), _safe_float(entry.get("lon")))
        )
        if is_home_standalone:
            entry["isHome"] = True
            entry["cpo"] = ""
            entry["location"] = self._home_location_label()
            if entry.get("type") == "AC" and self.has_home_tariff_config:
                home_p = self.get_home_tariff_price()
                if home_p is not None:
                    entry["cost"] = round(float(entry["kwh"]) * home_p, 2)
                    entry["avgTariff"] = home_p
                    entry["tariffSource"] = "dynamic_home"
        await self._async_resolve_charge_location(entry)
        if self.ice_comparison_enabled:
            fp_val, fp_src, fp_cc = await self.async_resolve_fuel_price_for_charge(entry)
            entry["fuelCountry"] = fp_cc
            entry["fuelType"] = self.ice_fuel_type
            entry["fuelPricePerLiter"] = fp_val
            entry["fuelPriceSource"] = fp_src
            is_td = str(entry.get("date") or "")[:10] >= dt_util.now().strftime("%Y-%m-%d")
            g_val, g_src = self.get_grid_co2_g_kwh(fp_cc, is_today=is_td)
            entry["gridCo2GKwh"] = g_val
            entry["gridCo2Source"] = g_src
        await self.storage.async_add_charge(entry)
        await self.async_recompute_cost_ledger()
        return True

    async def _on_charge_log_update(self) -> None:
        entry = self.extract_charge_log_entry()
        if not entry:
            return
        await self._reconcile_charge_log_entry(entry)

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
                        if self.notification_url:
                            g_data["url"] = self.notification_url
                            g_data["clickAction"] = self.notification_url
                        await self._async_send_notify(g_title, g_msg, g_data)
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
            live_soc_m = self.get_live_charging_soc()
            live_kw_m = self.get_charge_power_kw()
            is_dc_m = self.is_dc_charging_now() if (live_kw_m > 0.5 or self.get_charging_type_hint()) else False
            self._evaluate_charge_power_alerts(now.timestamp(), live_soc_m, live_kw_m, is_dc_m)
            if self.live_charge_notify and self.notify_service:
                await self._async_update_live_charge_notification(force=False)
            self.notify_listeners()
        if self.live_climate_notify and self.notify_service:
            if self.storage.settings.get("camping_mode") or self.is_climate_active():
                await self._async_update_live_climate_notification(force=False)
            elif self._live_climate_notify_active:
                await self._async_clear_live_climate_notification()
        if (self._active_charge is not None or self._active_trip is not None or self._active_climate is not None or self._active_standby is not None) and (local_now.minute % 2 == 0):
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

        # 3. Charge departure timer (skipped while EVCC is actively controlling the vehicle at home)
        if (
            self.capabilities.get("charge_control")
            and self.storage.settings.get("charge_timer_active")
            and not self.is_evcc_active_for_vehicle()
        ):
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
    # Spiegelei EV Range Map (OSRM + Speed/Elevation Physics & Optional HERE v8 + Cost Cap)
    # ------------------------------------------------------------------
    def _get_here_usage_dict(self) -> dict[str, Any]:
        ym = dt_util.now().strftime("%Y-%m")
        raw = self.storage.settings.get("here_usage")
        if not isinstance(raw, dict) or str(raw.get("ym") or "") != ym:
            return {"ym": ym, "count": 0}
        return {"ym": ym, "count": max(0, int(raw.get("count") or 0))}

    def _increment_here_usage(self) -> dict[str, Any]:
        cur = self._get_here_usage_dict()
        cur["count"] = int(cur["count"]) + 1
        self.storage.settings["here_usage"] = cur
        return cur

    @staticmethod
    def _dest_point(lat: float, lon: float, bearing_deg: float, dist_km: float) -> tuple[float, float]:
        r_km = 6371.0
        ang = max(0.0, float(dist_km)) / r_km
        brng = math.radians(float(bearing_deg))
        p1 = math.radians(float(lat))
        l1 = math.radians(float(lon))
        sin_p1, cos_p1 = math.sin(p1), math.cos(p1)
        sin_ang, cos_ang = math.sin(ang), math.cos(ang)
        p2 = math.asin(max(-1.0, min(1.0, sin_p1 * cos_ang + cos_p1 * sin_ang * math.cos(brng))))
        l2 = l1 + math.atan2(math.sin(brng) * sin_ang * cos_p1, cos_ang - sin_p1 * math.sin(p2))
        return (round(math.degrees(p2), 5), round(((math.degrees(l2) + 540.0) % 360.0) - 180.0, 5))

    @staticmethod
    def _smooth_closed_polygon(pts: list[list[float]], iterations: int = 1) -> list[list[float]]:
        if not pts or len(pts) < 4:
            return pts
        ring = list(pts)
        if ring[0] == ring[-1]:
            ring = ring[:-1]
        for _ in range(max(1, iterations)):
            n = len(ring)
            nxt: list[list[float]] = []
            for i in range(n):
                p0 = ring[i]
                p1 = ring[(i + 1) % n]
                nxt.append([round(0.75 * p0[0] + 0.25 * p1[0], 5), round(0.75 * p0[1] + 0.25 * p1[1], 5)])
                nxt.append([round(0.25 * p0[0] + 0.75 * p1[0], 5), round(0.25 * p0[1] + 0.75 * p1[1], 5)])
            ring = nxt
        if ring:
            ring.append(ring[0])
        return ring

    @staticmethod
    def _decode_here_flexpolyline(encoded: str) -> list[list[float]]:
        """Decode a HERE Flexible Polyline string into [[lat, lon], ...] coordinates."""
        if not encoded or not isinstance(encoded, str):
            return []
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
        dec_map = {ch: idx for idx, ch in enumerate(alphabet)}

        vals: list[int] = []
        shift = 0
        res = 0
        for ch in encoded:
            v = dec_map.get(ch)
            if v is None:
                return []
            res |= (v & 0x1F) << shift
            if (v & 0x20) == 0:
                vals.append(res)
                res = 0
                shift = 0
            else:
                shift += 5

        if len(vals) < 2 or vals[0] != 1:
            return []
        header = vals[1]
        precision = header & 0x0F
        third_dim = (header >> 4) & 0x07
        factor = float(10 ** precision)

        def _to_signed(u: int) -> int:
            return -(u + 1) // 2 if (u & 1) else (u // 2)

        coords: list[list[float]] = []
        lat_i = 0
        lon_i = 0
        idx = 2
        step = 3 if third_dim != 0 else 2
        n = len(vals)
        while idx + 1 < n:
            lat_i += _to_signed(vals[idx])
            lon_i += _to_signed(vals[idx + 1])
            coords.append([round(lat_i / factor, 5), round(lon_i / factor, 5)])
            idx += step
        return coords

    def _compute_polygon_radius_stats(
        self,
        lat: float,
        lon: float,
        poly: list[list[float]],
        detour_factor: float = 1.24,
    ) -> dict[str, float]:
        if not poly:
            return {"min_km": 0.0, "avg_km": 0.0, "max_km": 0.0, "road_min_km": 0.0, "road_avg_km": 0.0, "road_max_km": 0.0}
        dists = [self._haversine_meters(lat, lon, p[0], p[1]) / 1000.0 for p in poly if len(p) >= 2]
        if not dists:
            return {"min_km": 0.0, "avg_km": 0.0, "max_km": 0.0, "road_min_km": 0.0, "road_avg_km": 0.0, "road_max_km": 0.0}
        min_d = min(dists)
        avg_d = sum(dists) / len(dists)
        max_d = max(dists)
        f = max(1.05, min(1.5, float(detour_factor or 1.24)))
        return {
            "min_km": round(min_d, 1),
            "avg_km": round(avg_d, 1),
            "max_km": round(max_d, 1),
            "road_min_km": round(min_d * f, 1),
            "road_avg_km": round(avg_d * f, 1),
            "road_max_km": round(max_d * f, 1),
        }

    async def _async_fetch_here_range_polygons(
        self,
        lat: float,
        lon: float,
        usable_kwh: float,
        avg_cons: float,
    ) -> tuple[list[list[float]] | None, list[list[float]] | None, str]:
        """Request consumption-based One-Way & Round-Trip EV isolines from HERE Routing API v8 (1 request)."""
        if not self.here_api_key:
            return (None, None, "no_key")

        usage = self._get_here_usage_dict()
        if int(usage.get("count") or 0) >= self.here_monthly_limit:
            return (None, None, "monthly_cap")

        # Scale HERE empirical freeFlowSpeedTable (Wh/m = kWh/100km / 100) to this vehicle's real avg_cons.
        # NOTE: HERE v8 expects ev[auxiliaryConsumption] in Wh/s (NOT kW! 1.0 Wh/s == 3.6 kW!).
        # Since avg_cons already includes normal HVAC/base auxiliary draw, use a modest Wh/s aux term.
        scale = max(0.55, min(2.2, float(avg_cons) / 18.5))
        base_table = [
            (10, 0.138), (30, 0.130), (50, 0.128), (70, 0.142),
            (90, 0.165), (110, 0.192), (130, 0.228), (150, 0.275), (170, 0.330),
        ]
        ff_str = ",".join(f"{spd},{val * scale:.3f}" for spd, val in base_table)

        mass_kg = max(900.0, min(4000.0, float(self.vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG)))
        ascent_wh_m = round((mass_kg * 9.81) / (3600.0 * 0.88), 2)
        descent_wh_m = round((mass_kg * 9.81 * 0.70) / 3600.0, 2)
        # Wh/s: 0.14 Wh/s ≈ 0.50 kW base electronics; 0.35 Wh/s ≈ 1.26 kW when climate is active
        aux_wh_s = 0.35 if self.is_climate_active() else 0.14

        full_wh = max(500, int(round(usable_kwh * 1000.0)))
        half_wh = max(250, int(round(full_wh * 0.50)))

        params = {
            "origin": f"{lat:.5f},{lon:.5f}",
            "transportMode": "car",
            "range[type]": "consumption",
            "range[values]": f"{half_wh},{full_wh}",
            "ev[freeFlowSpeedTable]": ff_str,
            "ev[ascent]": str(ascent_wh_m),
            "ev[descent]": str(descent_wh_m),
            "ev[auxiliaryConsumption]": f"{aux_wh_s:.2f}",
            "shape[maxPoints]": "120",
            "apiKey": self.here_api_key,
        }
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }

        try:
            session = async_get_clientsession(self.hass)
            async with session.get(HERE_ISOLINE_URL, params=params, headers=headers, timeout=16) as resp:
                # Always count attempted HERE API requests when response received (except network offline)
                if resp.status == 429:
                    return (None, None, "here_rate_limit")
                if resp.status in (401, 403):
                    return (None, None, "here_auth_error")
                if resp.status != 200:
                    _LOGGER.warning("EV Cockpit (%s): HERE Isoline HTTP %s", self.vehicle_name, resp.status)
                    return (None, None, f"here_http_{resp.status}")
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): HERE Isoline request failed: %s", self.vehicle_name, err)
            return (None, None, "here_network_error")

        # Count successful billable transaction toward monthly cost-guard cap
        self._increment_here_usage()

        isolines = data.get("isolines") if isinstance(data, dict) else None
        if not isinstance(isolines, list) or not isolines:
            return (None, None, "here_empty")

        parsed: list[tuple[int, list[list[float]]]] = []
        for iso in isolines:
            if not isinstance(iso, dict):
                continue
            r_val = int((iso.get("range") or {}).get("value") or 0)
            polys = iso.get("polygons") or []
            best_poly: list[list[float]] = []
            for p in polys:
                outer = p.get("outer") if isinstance(p, dict) else ""
                if outer:
                    coords = self._decode_here_flexpolyline(str(outer))
                    if len(coords) > len(best_poly):
                        best_poly = coords
            if len(best_poly) >= 4:
                if best_poly[0] != best_poly[-1]:
                    best_poly.append(best_poly[0])
                parsed.append((r_val, best_poly))

        if not parsed:
            return (None, None, "here_decode_empty")

        parsed.sort(key=lambda x: x[0])
        round_trip_poly = parsed[0][1]
        one_way_poly = parsed[-1][1]
        return (one_way_poly, round_trip_poly, "")

    async def _async_fetch_osrm_range_polygons(
        self,
        lat: float,
        lon: float,
        usable_kwh: float,
        avg_cons: float,
    ) -> tuple[list[list[float]], list[list[float]], bool]:
        """Compute realistic Spiegelei EV range polygons via 1 OSRM /table + 1 Open-Meteo Elevation batch."""
        n_rays = 20
        base_cons = max(8.0, min(45.0, float(avg_cons or 18.0)))
        ideal_road_km = (usable_kwh / base_cons) * 100.0
        # Probe targets at ~78% of ideal road distance (converted to straight-line ~0.76 road detour)
        probe_air_km = max(4.0, min(420.0, ideal_road_km * 0.62))

        bearings = [i * (360.0 / n_rays) for i in range(n_rays)]
        probes = [self._dest_point(lat, lon, b, probe_air_km) for b in bearings]
        mids = [self._dest_point(lat, lon, b, probe_air_km * 0.5) for b in bearings]

        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }

        # 1. OSRM /table/v1/driving (1 single request: source=0 -> all 20 destinations)
        all_coords = [(lat, lon)] + probes
        coord_str = ";".join(f"{lo:.5f},{la:.5f}" for la, lo in all_coords)
        dest_idx = ";".join(str(i) for i in range(1, n_rays + 1))
        osrm_url = (
            f"https://router.project-osrm.org/table/v1/driving/{coord_str}"
            f"?sources=0&destinations={dest_idx}&annotations=distance,duration"
        )

        # 2. Open-Meteo Elevation batch (origin + 20 midpoints + 20 probe points = 41 points in 1 request)
        elev_pts = [(lat, lon)] + mids + probes
        elev_url = (
            f"{OPEN_METEO_ELEVATION_URL}"
            f"?latitude={','.join(f'{la:.4f}' for la, _ in elev_pts)}"
            f"&longitude={','.join(f'{lo:.4f}' for _, lo in elev_pts)}"
        )

        osrm_dists: list[float | None] = [None] * n_rays
        osrm_durs: list[float | None] = [None] * n_rays
        elevations: list[float | None] = []
        elevation_applied = False

        async def _get_osrm() -> None:
            try:
                session = async_get_clientsession(self.hass)
                async with session.get(osrm_url, headers=headers, timeout=12) as resp:
                    if resp.status != 200:
                        return
                    data = await resp.json()
                d_row = (data.get("distances") or [[]])[0]
                t_row = (data.get("durations") or [[]])[0]
                for i in range(min(n_rays, len(d_row), len(t_row))):
                    osrm_dists[i] = _safe_float(d_row[i])
                    osrm_durs[i] = _safe_float(t_row[i])
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): OSRM range table skipped: %s", self.vehicle_name, err)

        async def _get_elev() -> None:
            nonlocal elevations, elevation_applied
            try:
                session = async_get_clientsession(self.hass)
                async with session.get(elev_url, headers=headers, timeout=10) as resp:
                    if resp.status != 200:
                        return
                    data = await resp.json()
                raw_e = data.get("elevation")
                if isinstance(raw_e, list) and len(raw_e) == len(elev_pts):
                    elevations = [_safe_float(x) for x in raw_e]
                    if elevations[0] is not None:
                        elevation_applied = True
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): Range map elevation fetch skipped: %s", self.vehicle_name, err)

        await asyncio.gather(_get_osrm(), _get_elev())

        mass_kg = max(900.0, min(4000.0, float(self.vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG)))
        g_acc = 9.81
        eta_up = 0.88
        eta_down = 0.70

        alt0 = elevations[0] if (elevation_applied and elevations and elevations[0] is not None) else None

        one_way_raw: list[list[float]] = []
        round_trip_raw: list[list[float]] = []

        for i in range(n_rays):
            d_m = osrm_dists[i]
            t_s = osrm_durs[i]

            if d_m is not None and t_s is not None and d_m > 500.0 and t_s > 30.0:
                road_km = d_m / 1000.0
                detour = max(1.04, min(2.15, road_km / max(0.5, probe_air_km)))
                avg_spd = max(25.0, min(145.0, road_km / (t_s / 3600.0)))
            else:
                detour = 1.28
                avg_spd = 72.0
                road_km = probe_air_km * detour

            # Speed-dependent consumption (normalized around typical 65 km/h mixed baseline)
            spd_ratio = self._speed_consumption_factor(avg_spd) / self._speed_consumption_factor(68.0)
            ray_cons_flat = base_cons * max(0.84, min(1.42, spd_ratio))

            # Elevation physics along the ray (origin -> mid -> probe)
            e_out_kwh = 0.0
            e_back_kwh = 0.0
            if alt0 is not None and len(elevations) == 1 + 2 * n_rays:
                alt_mid = elevations[1 + i]
                alt_end = elevations[1 + n_rays + i]
                if alt_mid is not None and alt_end is not None:
                    # Outbound segments: alt0 -> alt_mid -> alt_end
                    for da in (alt_mid - alt0, alt_end - alt_mid):
                        if da > 0:
                            e_out_kwh += (mass_kg * g_acc * da) / (3_600_000.0 * eta_up)
                        else:
                            e_out_kwh -= (mass_kg * g_acc * (-da) * eta_down) / 3_600_000.0
                    # Return segments: alt_end -> alt_mid -> alt0
                    for da in (alt_mid - alt_end, alt0 - alt_mid):
                        if da > 0:
                            e_back_kwh += (mass_kg * g_acc * da) / (3_600_000.0 * eta_up)
                        else:
                            e_back_kwh -= (mass_kg * g_acc * (-da) * eta_down) / 3_600_000.0

            # Effective kWh/km along this direction
            out_kwh_per_km = max(0.06, (ray_cons_flat / 100.0) + (e_out_kwh / max(1.0, road_km)))
            rt_kwh_per_km = max(
                0.08,
                (ray_cons_flat / 100.0) + ((e_out_kwh + e_back_kwh) / max(2.0, 2.0 * road_km)),
            )

            one_way_road_km = usable_kwh / out_kwh_per_km
            round_trip_road_km = (usable_kwh * 0.5) / rt_kwh_per_km

            ow_air_km = max(1.0, min(650.0, one_way_road_km / detour))
            rt_air_km = max(0.5, min(ow_air_km * 0.92, round_trip_road_km / detour))

            ow_la, ow_lo = self._dest_point(lat, lon, bearings[i], ow_air_km)
            rt_la, rt_lo = self._dest_point(lat, lon, bearings[i], rt_air_km)
            one_way_raw.append([ow_la, ow_lo])
            round_trip_raw.append([rt_la, rt_lo])

        one_way_poly = self._smooth_closed_polygon(one_way_raw, iterations=1)
        round_trip_poly = self._smooth_closed_polygon(round_trip_raw, iterations=1)
        return (one_way_poly, round_trip_poly, elevation_applied)

    async def async_get_range_map(
        self,
        reserve_soc: int = 10,
        soc_mode: str = "current",
        force: bool = False,
    ) -> dict[str, Any]:
        """Return cached or freshly computed Spiegelei EV range map (OSRM default, HERE v8 with cost guard)."""
        reserve = max(0, min(50, int(reserve_soc)))
        mode = "full" if str(soc_mode or "").strip().lower() == "full" else "current"
        coords = self.get_gps_coords()
        live_soc = self.get_sub_soc()
        if live_soc is None:
            live_soc = self.get_sensor_float(SENSOR_SOC)
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        avg_cons = self.compute_avg_consumption_kwh_per_100km(fallback=18.0)
        usage = self._get_here_usage_dict()

        base_meta = {
            "here_configured": bool(self.here_api_key),
            "here_usage": usage,
            "here_monthly_limit": self.here_monthly_limit,
            "reserve_soc": reserve,
            "soc_mode": mode,
            "cons_kwh_100": round(avg_cons, 1),
        }

        if not coords:
            return {"ok": False, "error": "no_gps", **base_meta}
        lat, lon = float(coords[0]), float(coords[1])

        eff_soc = 100.0 if mode == "full" else live_soc
        if eff_soc is None:
            return {"ok": False, "error": "no_soc", "center": [lat, lon], **base_meta}

        usable_soc = max(0.0, float(eff_soc) - float(reserve))
        usable_kwh = round((usable_soc / 100.0) * cap, 2)
        if usable_kwh < 0.5:
            return {
                "ok": True,
                "low_soc": True,
                "center": [lat, lon],
                "soc": round(float(eff_soc), 1),
                "usable_kwh": usable_kwh,
                "provider": "here" if (self.here_api_key and usage["count"] < self.here_monthly_limit) else "osrm",
                "one_way": [],
                "round_trip": [],
                "one_way_stats": {"min_km": 0.0, "avg_km": 0.0, "max_km": 0.0, "road_min_km": 0.0, "road_avg_km": 0.0, "road_max_km": 0.0},
                "round_trip_stats": {"min_km": 0.0, "avg_km": 0.0, "max_km": 0.0, "road_min_km": 0.0, "road_avg_km": 0.0, "road_max_km": 0.0},
                "cached": False,
                **base_meta,
            }

        want_provider = "here" if (self.here_api_key and usage["count"] < self.here_monthly_limit) else "osrm"
        now_ts = dt_util.utcnow().timestamp()
        cache_key = f"{mode}_{reserve}"

        # Versioned multi-slot cache (v=2 invalidates old pre-v0.8.7 buggy HERE polygons automatically)
        raw_root = self.storage.settings.get("range_map_cache")
        if not isinstance(raw_root, dict) or int(raw_root.get("v") or 0) < 2 or not isinstance(raw_root.get("items"), dict):
            raw_root = {"v": 2, "items": {}}
            self.storage.settings["range_map_cache"] = raw_root
        cache = raw_root["items"].get(cache_key)

        max_age_s = 24 * 3600.0 if mode == "full" else 6 * 3600.0
        if not force and isinstance(cache, dict) and cache.get("one_way") and cache.get("round_trip"):
            c_lat = _safe_float(cache.get("lat"))
            c_lon = _safe_float(cache.get("lon"))
            c_soc = _safe_float(cache.get("soc"))
            c_res = int(cache.get("reserve_soc", -1))
            c_ts = float(cache.get("ts") or 0.0)
            c_prov = str(cache.get("provider") or "")
            if (
                c_lat is not None
                and c_lon is not None
                and c_soc is not None
                and c_res == reserve
                and c_prov == want_provider
                and (now_ts - c_ts) < max_age_s
                and abs(float(eff_soc) - c_soc) < 2.0
                and self._haversine_meters(lat, lon, c_lat, c_lon) <= 1000.0
            ):
                return {
                    "ok": True,
                    "center": [lat, lon],
                    "soc": round(float(eff_soc), 1),
                    "usable_kwh": usable_kwh,
                    "provider": c_prov,
                    "fallback_reason": str(cache.get("fallback_reason") or ""),
                    "elevation_applied": bool(cache.get("elevation_applied", True)),
                    "one_way": cache["one_way"],
                    "round_trip": cache["round_trip"],
                    "one_way_stats": cache.get("one_way_stats") or self._compute_polygon_radius_stats(lat, lon, cache["one_way"]),
                    "round_trip_stats": cache.get("round_trip_stats") or self._compute_polygon_radius_stats(lat, lon, cache["round_trip"]),
                    "cached": True,
                    "computed_at": int(c_ts * 1000),
                    **base_meta,
                }

        provider = "osrm"
        fallback_reason = ""
        elevation_applied = True
        one_way: list[list[float]] | None = None
        round_trip: list[list[float]] | None = None

        if self.here_api_key:
            ow_h, rt_h, err_h = await self._async_fetch_here_range_polygons(lat, lon, usable_kwh, avg_cons)
            if ow_h and rt_h:
                one_way = ow_h
                round_trip = rt_h
                provider = "here"
                elevation_applied = True
            else:
                fallback_reason = err_h

        if not one_way or not round_trip:
            ow_o, rt_o, elev_ok = await self._async_fetch_osrm_range_polygons(lat, lon, usable_kwh, avg_cons)
            one_way = ow_o
            round_trip = rt_o
            provider = "osrm"
            elevation_applied = elev_ok

        ow_stats = self._compute_polygon_radius_stats(lat, lon, one_way, detour_factor=1.24)
        rt_stats = self._compute_polygon_radius_stats(lat, lon, round_trip, detour_factor=1.24)

        raw_root["items"][cache_key] = {
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "soc": round(float(eff_soc), 1),
            "reserve_soc": reserve,
            "soc_mode": mode,
            "provider": provider,
            "fallback_reason": fallback_reason,
            "elevation_applied": elevation_applied,
            "one_way": one_way,
            "round_trip": round_trip,
            "one_way_stats": ow_stats,
            "round_trip_stats": rt_stats,
            "ts": now_ts,
        }
        # Keep cache compact (max 6 slots: current/full x 0/10/20%)
        if len(raw_root["items"]) > 6:
            oldest_k = min(raw_root["items"].keys(), key=lambda k: float(raw_root["items"][k].get("ts") or 0.0))
            raw_root["items"].pop(oldest_k, None)
        self.storage.settings["range_map_cache"] = raw_root
        await self.storage.async_save()
        self.notify_listeners()

        return {
            "ok": True,
            "center": [lat, lon],
            "soc": round(float(eff_soc), 1),
            "usable_kwh": usable_kwh,
            "provider": provider,
            "fallback_reason": fallback_reason,
            "elevation_applied": elevation_applied,
            "one_way": one_way,
            "round_trip": round_trip,
            "one_way_stats": ow_stats,
            "round_trip_stats": rt_stats,
            "cached": False,
            "computed_at": int(now_ts * 1000),
            "here_configured": bool(self.here_api_key),
            "here_usage": self._get_here_usage_dict(),
            "here_monthly_limit": self.here_monthly_limit,
            "reserve_soc": reserve,
            "soc_mode": mode,
            "cons_kwh_100": round(avg_cons, 1),
        }

    # ------------------------------------------------------------------
    # Community & Zero-Server Features: Catalog Export & Friends Sync
    # ------------------------------------------------------------------
    def build_anonymized_catalog_profile(self) -> dict[str, Any]:
        """Build a strictly anonymized JSON profile (20 C refs & 10-80% DC curve) for ev_catalog.py."""
        prof = self._vehicle_profile or {}
        ref_u = float(self.ref_urban_kwh_100)
        ref_r = float(self.ref_rural_kwh_100)
        ref_m = float(self.ref_motorway_kwh_100)

        rc_20c_kwh: dict[str, float] = {"urban": 0.0, "rural": 0.0, "motorway": 0.0}
        rc_km: dict[str, float] = {"urban": 0.0, "rural": 0.0, "motorway": 0.0}
        valid_trips = 0
        valid_km = 0.0

        for t in self.storage.trips:
            if not isinstance(t, dict) or t.get("defective"):
                continue
            t_km = _safe_float(t.get("km"))
            if t_km is None or t_km < 3.0:
                continue
            det = t.get("scoreDetails") if isinstance(t.get("scoreDetails"), dict) else {}
            conf = str(t.get("scoreConfidence") or det.get("confidence") or "")
            if conf not in ("high", "medium") and t_km < 8.0:
                continue
            act_c = _safe_float(det.get("actualAdjCons"))
            if act_c is None:
                act_c = _safe_float(t.get("consumption"))
            if act_c is None or not (7.0 <= act_c <= 55.0):
                continue

            tf = float(det.get("tempFactor") or 1.0)
            wf = float(det.get("windFactor") or 1.0)
            pf = float(det.get("precipFactor") or det.get("wetFactor") or 1.0)
            trf = float(det.get("tireFactor") or 1.0)
            env_factor = max(0.85, min(1.65, tf * wf * pf * trf))
            norm_ist_kwh = ((act_c / env_factor) / 100.0) * t_km

            rc = t.get("roadClassBreakdown") if isinstance(t.get("roadClassBreakdown"), dict) else self._estimate_road_class_breakdown(t)
            u_k = max(0.0, float(rc.get("urban") or 0.0))
            r_k = max(0.0, float(rc.get("rural") or 0.0))
            m_k = max(0.0, float(rc.get("motorway") or 0.0))
            rc_sum = u_k + r_k + m_k
            if rc_sum <= 0.05:
                continue
            sc_rc = t_km / rc_sum
            u_k *= sc_rc
            r_k *= sc_rc
            m_k *= sc_rc

            e_base = u_k * ref_u + r_k * ref_r + m_k * ref_m
            if e_base <= 0.01:
                continue
            for rkey, rkm, rref in (("urban", u_k, ref_u), ("rural", r_k, ref_r), ("motorway", m_k, ref_m)):
                if rkm > 0.2:
                    frac = (rkm * rref) / e_base
                    rc_20c_kwh[rkey] += norm_ist_kwh * frac
                    rc_km[rkey] += rkm

            valid_trips += 1
            valid_km += t_km

        min_class_km = 15.0
        meas_u = round((rc_20c_kwh["urban"] / rc_km["urban"]) * 100.0, 1) if rc_km["urban"] >= min_class_km else None
        meas_r = round((rc_20c_kwh["rural"] / rc_km["rural"]) * 100.0, 1) if rc_km["rural"] >= min_class_km else None
        meas_m = round((rc_20c_kwh["motorway"] / rc_km["motorway"]) * 100.0, 1) if rc_km["motorway"] >= min_class_km else None

        out_u = meas_u if (meas_u is not None and 8.0 <= meas_u <= 32.0) else round(ref_u, 1)
        out_r = meas_r if (meas_r is not None and 9.0 <= meas_r <= 34.0) else round(ref_r, 1)
        out_m = meas_m if (meas_m is not None and 12.0 <= meas_m <= 42.0) else round(ref_m, 1)

        # Learned 5%-SoC DC charging curve from recorded DC sessions (peak >= 24 kW)
        dc_buckets: dict[int, list[float]] = {}
        dc_peaks: list[float] = []
        dc_sessions = 0
        for chg in self.storage.charges:
            if not isinstance(chg, dict) or str(chg.get("type") or "").upper() != "DC":
                continue
            curve = chg.get("curve") or []
            if len(curve) < 3:
                continue
            pk = max([float(p.get("kw") or 0.0) for p in curve if isinstance(p, dict)] + [float(chg.get("peakKw") or 0.0)])
            if pk < 24.0:
                continue
            dc_sessions += 1
            dc_peaks.append(pk)
            for pt in curve:
                if not isinstance(pt, dict):
                    continue
                ps = _safe_float(pt.get("soc"))
                pk_pt = _safe_float(pt.get("kw"))
                if ps is None or pk_pt is None or pk_pt < 3.0:
                    continue
                bucket = int(round(ps / 5.0) * 5)
                if 5 <= bucket <= 95:
                    dc_buckets.setdefault(bucket, []).append(pk_pt)

        curve_5pct: list[list[Any]] = []
        dc_source = "profile_fallback"
        if dc_sessions >= 1 and len(dc_buckets) >= 3:
            dc_source = "measured"
            dc_peak_kw = round(max(dc_peaks), 1)
            for b in range(10, 100, 5):
                vals = sorted(dc_buckets.get(b) or [])
                if vals:
                    mid = vals[len(vals) // 2]
                    avg_b = round(sum(vals) / len(vals), 1)
                    curve_5pct.append([b, round((mid + avg_b) / 2.0, 1)])
            in_win = [kw for s, kw in curve_5pct if 10 <= s <= 80]
            dc_avg_10_80 = round(sum(in_win) / len(in_win), 1) if in_win else round(float(self.dc_base_avg_kw or 95.0), 1)
        else:
            dc_peak_kw = round(float(prof.get("dc_peak_kw") or max(45.0, float(self.dc_base_avg_kw or 95.0) * 1.28)), 1)
            dc_avg_10_80 = round(float(prof.get("dc_avg_10_80_kw") or self.dc_base_avg_kw or 95.0), 1)
            raw_curve = prof.get("dc_curve") or [(s, round(dc_peak_kw * frac, 1)) for s, frac in DEFAULT_DC_SHAPE]
            curve_5pct = [[int(round(float(s))), round(float(kw), 1)] for s, kw in raw_curve if 10 <= float(s) <= 95]

        make = str(prof.get("make") or "").strip()
        model = str(prof.get("model") or self.friend_vehicle_label or self.vehicle_name or "Custom EV").strip()[:48]
        variant = str(prof.get("variant") or f"{round(self.battery_capacity_kwh, 1)} kWh").strip()[:48]
        pid_slug = str(self.vehicle_profile_id or "custom_ev").strip()
        if pid_slug == "custom":
            pid_slug = re.sub(r"[^a-z0-9]+", "_", f"{make}_{model}".lower()).strip("_") or "custom_ev"

        label = str(prof.get("label") or f"{make} {model} ({variant})".strip()).strip()
        tuple_preview = (
            f'("{pid_slug}", "{make or "Make"}", "{model}", "{variant}", '
            f'{round(self.battery_capacity_kwh, 1)}, {int(round(self.vehicle_weight_kg))}, '
            f'{bool(self.vehicle_has_heat_pump)}, 11.0, {dc_peak_kw}, {dc_avg_10_80}, '
            f'{out_u}, {out_r}, {out_m})'
        )

        return {
            "schema_version": 1,
            "ev_cockpit_version": VERSION,
            "anonymized": True,
            "profile_id": pid_slug,
            "vehicle_label": label[:80],
            "usable_kwh": round(float(self.battery_capacity_kwh), 1),
            "weight_kg": int(round(float(self.vehicle_weight_kg))),
            "has_heat_pump": bool(self.vehicle_has_heat_pump),
            "ref_20c_kwh_100": {
                "urban": out_u,
                "rural": out_r,
                "motorway_130": out_m,
                "sources": {
                    "urban": "measured" if meas_u is not None else "configured",
                    "rural": "measured" if meas_r is not None else "configured",
                    "motorway_130": "measured" if meas_m is not None else "configured",
                },
                "sample_trips": valid_trips,
                "sample_km": round(valid_km, 0),
            },
            "dc_charging": {
                "source": dc_source,
                "dc_peak_kw": dc_peak_kw,
                "dc_avg_10_80_kw": dc_avg_10_80,
                "sample_dc_sessions": dc_sessions,
                "curve_5pct": curve_5pct,
            },
            "catalog_tuple_preview": tuple_preview,
        }

    def build_friend_stats_packet(self) -> dict[str, Any]:
        """Build a tiny, privacy-safe summary packet for peer-to-peer Friends Comparison (zero GPS/trips)."""
        sender_id, _, _ = self.storage.ensure_friend_identity()
        eff = self._build_efficiency_summary_payload()
        ym = dt_util.as_local(dt_util.now()).strftime("%Y-%m")
        cur_m = (eff.get("by_month") or {}).get(ym) or eff.get("period_30d") or {}
        comp = cur_m.get("comparison") if isinstance(cur_m.get("comparison"), dict) else {}

        def _int_or_none(v: Any) -> int | None:
            fv = _safe_float(v)
            return int(round(fv)) if fv is not None else None

        def _round_or_none(v: Any, nd: int = 1) -> float | None:
            fv = _safe_float(v)
            return round(fv, nd) if fv is not None else None

        nickname = (self.friend_nickname or self.vehicle_name or "EV Driver").strip()[:32]
        vehicle = (
            self.friend_vehicle_label
            or (self._vehicle_profile or {}).get("label")
            or self.vehicle_name
            or "EV"
        ).strip()[:48]

        return {
            "schema": 1,
            "sender_id": sender_id,
            "nickname": nickname,
            "vehicle": vehicle,
            "month": ym,
            "month_score": _int_or_none(cur_m.get("score")),
            "score_30d": _int_or_none(eff.get("score_30d")),
            "avg_cons_kwh_100": _round_or_none(cur_m.get("actual_cons"), 1),
            "km_per_day": _round_or_none(cur_m.get("km_per_day"), 1),
            "km_per_day_delta_pct": _int_or_none(comp.get("km_per_day_delta_pct")),
            "month_km": _round_or_none(cur_m.get("total_km_all") or cur_m.get("km"), 0),
            "updated_at": dt_util.utcnow().isoformat(),
        }

    def _sanitize_friend_packet(self, raw: Any, source: str = "webhook") -> dict[str, Any] | None:
        """Strictly validate and allowlist-filter an incoming peer packet."""
        if not isinstance(raw, dict):
            return None
        own_id, _, _ = self.storage.ensure_friend_identity()
        sid = str(raw.get("sender_id") or "").strip()[:48]
        nick = str(raw.get("nickname") or "").strip()[:32]
        if not sid or not nick or sid == own_id:
            return None

        veh = str(raw.get("vehicle") or "EV").strip()[:48]
        month = str(raw.get("month") or dt_util.as_local(dt_util.now()).strftime("%Y-%m")).strip()[:7]

        def _clamp_int(key: str, lo: int, hi: int) -> int | None:
            v = _safe_float(raw.get(key))
            if v is None:
                return None
            return max(lo, min(hi, int(round(v))))

        def _clamp_float(key: str, lo: float, hi: float, nd: int = 1) -> float | None:
            v = _safe_float(raw.get(key))
            if v is None:
                return None
            return round(max(lo, min(hi, v)), nd)

        updated_at = str(raw.get("updated_at") or dt_util.utcnow().isoformat()).strip()[:40]
        return {
            "schema": 1,
            "sender_id": sid,
            "nickname": nick,
            "vehicle": veh,
            "month": month,
            "month_score": _clamp_int("month_score", 1, 100),
            "score_30d": _clamp_int("score_30d", 1, 100),
            "avg_cons_kwh_100": _clamp_float("avg_cons_kwh_100", 5.0, 60.0, 1),
            "km_per_day": _clamp_float("km_per_day", 0.0, 2000.0, 1),
            "km_per_day_delta_pct": _clamp_int("km_per_day_delta_pct", -100, 500),
            "month_km": _clamp_float("month_km", 0.0, 50000.0, 0),
            "updated_at": updated_at,
            "source": str(source or "webhook")[:16],
        }

    async def _async_setup_friends_sync(self) -> None:
        """Register local webhook endpoint and optional MQTT subscription for P2P friends sync."""
        _, webhook_id, _ = self.storage.ensure_friend_identity()
        if webhook_id and self._friend_webhook_registered_id != webhook_id:
            try:
                from homeassistant.components import webhook as ha_webhook

                try:
                    ha_webhook.async_unregister(self.hass, webhook_id)
                except Exception:
                    pass
                ha_webhook.async_register(
                    self.hass,
                    DOMAIN,
                    f"EV Cockpit Friends ({self.vehicle_name})",
                    webhook_id,
                    self._async_handle_friend_webhook,
                    allowed_methods=["POST"],
                )
                self._friend_webhook_registered_id = webhook_id
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): webhook registration skipped (%s)", self.vehicle_name, err)

        if self.friend_mqtt_enabled and self.friend_mqtt_topic and self._friend_mqtt_unsub is None:
            try:
                from homeassistant.components import mqtt as ha_mqtt

                if "mqtt" in self.hass.config.components:
                    sub_topic = f"{self.friend_mqtt_topic}/+"

                    @callback
                    def _on_mqtt_message(msg: Any) -> None:
                        try:
                            payload_str = msg.payload if isinstance(msg.payload, str) else msg.payload.decode("utf-8")
                            data = json.loads(payload_str)
                        except Exception:
                            return
                        pkt = self._sanitize_friend_packet(data, source="mqtt")
                        if pkt is None:
                            return

                        async def _store() -> None:
                            await self.storage.async_upsert_friend(pkt)
                            self.notify_listeners()

                        self.hass.async_create_task(_store())

                    self._friend_mqtt_unsub = await ha_mqtt.async_subscribe(self.hass, sub_topic, _on_mqtt_message)
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): MQTT friends subscribe skipped (%s)", self.vehicle_name, err)

    async def _async_teardown_friends_sync(self) -> None:
        """Unregister friends webhook and MQTT listener cleanly on unload/reload."""
        if self._friend_webhook_registered_id:
            try:
                from homeassistant.components import webhook as ha_webhook

                ha_webhook.async_unregister(self.hass, self._friend_webhook_registered_id)
            except Exception:
                pass
            self._friend_webhook_registered_id = None
        if self._friend_mqtt_unsub is not None:
            try:
                self._friend_mqtt_unsub()
            except Exception:
                pass
            self._friend_mqtt_unsub = None

    async def _async_handle_friend_webhook(self, hass: HomeAssistant, webhook_id: str, request: Any) -> Any:
        """Handle incoming P2P friend stats POST on /api/webhook/<friend_webhook_id>."""
        from aiohttp import web

        try:
            body = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "invalid_json"}, status=400)

        if not isinstance(body, dict):
            return web.json_response({"ok": False, "error": "invalid_payload"}, status=400)

        if self.friend_share_secret:
            hdr_sec = str(request.headers.get("X-EV-Cockpit-Secret") or "").strip()
            body_sec = str(body.get("secret") or "").strip()
            if hdr_sec != self.friend_share_secret and body_sec != self.friend_share_secret:
                return web.json_response({"ok": False, "error": "forbidden"}, status=403)

        pkt = self._sanitize_friend_packet(body, source="webhook")
        if pkt is None:
            return web.json_response({"ok": False, "error": "invalid_packet"}, status=400)

        await self.storage.async_upsert_friend(pkt)
        self.notify_listeners()
        return web.json_response({"ok": True, "received": pkt["sender_id"]})

    async def async_publish_friend_stats(self, force: bool = False) -> dict[str, Any]:
        """Push tiny anonymized summary stats to configured friend webhooks and/or MQTT topic."""
        now_ts = dt_util.now().timestamp()
        if not force and (now_ts - self._friend_last_push_ts) < 120.0:
            return {"ok": True, "throttled": True, "packet": self.build_friend_stats_packet()}
        self._friend_last_push_ts = now_ts

        packet = self.build_friend_stats_packet()
        sent = 0
        failed = 0
        mqtt_published = False

        if self.friend_webhook_urls:
            session = async_get_clientsession(self.hass)
            headers: dict[str, str] = {"Content-Type": "application/json"}
            if self.friend_share_secret:
                headers["X-EV-Cockpit-Secret"] = self.friend_share_secret
            timeout = aiohttp.ClientTimeout(total=8)
            for url in self.friend_webhook_urls:
                try:
                    async with session.post(url, json=packet, headers=headers, timeout=timeout) as resp:
                        if 200 <= resp.status < 300:
                            sent += 1
                        else:
                            failed += 1
                            _LOGGER.debug("EV Cockpit friend webhook %s returned HTTP %s", url, resp.status)
                except Exception as err:
                    failed += 1
                    _LOGGER.debug("EV Cockpit friend webhook %s failed: %s", url, err)

        if self.friend_mqtt_enabled and self.friend_mqtt_topic:
            try:
                from homeassistant.components import mqtt as ha_mqtt

                if "mqtt" in self.hass.config.components:
                    pub_topic = f"{self.friend_mqtt_topic}/{packet['sender_id']}"
                    await ha_mqtt.async_publish(self.hass, pub_topic, json.dumps(packet), qos=0, retain=True)
                    mqtt_published = True
            except Exception as err:
                _LOGGER.debug("EV Cockpit friend MQTT publish failed: %s", err)

        self.storage.settings["friend_last_sync_at"] = dt_util.utcnow().isoformat()
        await self.storage.async_save()
        self.notify_listeners()
        return {
            "ok": True,
            "webhooks_sent": sent,
            "webhooks_failed": failed,
            "mqtt_published": mqtt_published,
            "packet": packet,
        }

    async def async_import_friend_packet(self, raw: Any) -> dict[str, Any]:
        """Import a manually shared friend JSON packet (zero-config peer exchange)."""
        pkt = self._sanitize_friend_packet(raw, source="manual")
        if pkt is None:
            return {"ok": False, "error": "invalid_packet", "friends_sync": self._build_friends_sync_payload()}
        await self.storage.async_upsert_friend(pkt)
        self.notify_listeners()
        return {"ok": True, "friend": pkt, "friends_sync": self._build_friends_sync_payload()}

    async def async_delete_friend(self, sender_id: str) -> dict[str, Any]:
        """Remove a friend entry by sender_id."""
        removed = await self.storage.async_delete_friend(sender_id)
        if removed:
            self.notify_listeners()
        return {"ok": removed, "friends_sync": self._build_friends_sync_payload()}

    def _build_friends_sync_payload(self) -> dict[str, Any]:
        sender_id, webhook_id, _ = self.storage.ensure_friend_identity()
        return {
            "enabled": bool(self.friends_enabled),
            "sender_id": sender_id,
            "webhook_id": webhook_id,
            "webhook_path": f"/api/webhook/{webhook_id}" if webhook_id else "",
            "webhook_targets_count": len(self.friend_webhook_urls),
            "mqtt_enabled": bool(self.friend_mqtt_enabled),
            "mqtt_topic": self.friend_mqtt_topic,
            "last_sync_at": str(self.storage.settings.get("friend_last_sync_at") or ""),
            "self_packet": self.build_friend_stats_packet(),
            "friends": self.storage.get_friends(),
        }

    # ------------------------------------------------------------------
    # Payload for WebSocket API -> ev-hero-card.js
    # ------------------------------------------------------------------
    def to_summary_payload(self) -> dict[str, Any]:
        helpers = dict(self.helper_entities)
        if not self.sensors.get(SENSOR_POWER) and helpers.get("cockpit_power_entity"):
            helpers["power_entity"] = helpers["cockpit_power_entity"]
        return {
            "entry_id": self.entry.entry_id,
            "version": VERSION,
            "sw_version": VERSION,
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
                "tag_colors": dict(self.storage.settings.get("tag_colors") or {}),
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
                "ice_comparison_enabled": self.ice_comparison_enabled,
                "show_co2_savings": self.show_co2_savings,
                "show_energy_equivalent": self.show_energy_equivalent,
                "home_green_electricity": self.home_green_electricity,
                "hybrid_tracking_enabled": bool(self.phone_trackers),
                "sub_odometer_enabled": self.sub_odometer_enabled,
                "osrm_map_matching": self.osrm_map_matching,
                "vehicle_weight_kg": self.vehicle_weight_kg,
                "dc_base_avg_kw": self.dc_base_avg_kw,
                "here_configured": bool(self.here_api_key),
                "here_monthly_limit": self.here_monthly_limit,
                "here_usage": self._get_here_usage_dict(),
                "carto_api_key": self.carto_api_key,
                "live_charge_notify": self.live_charge_notify,
                "live_climate_notify": self.live_climate_notify,
                "charge_complete_notify": self.charge_complete_notify,
                "charge_notify_target_soc": self.charge_notify_target_soc,
                "ac_power_drop_alert": self.ac_power_drop_alert,
                "ac_power_drop_pct": self.ac_power_drop_pct,
                "dc_corridor_alert": self.dc_corridor_alert,
                "dc_corridor_pct": self.dc_corridor_pct,
                "vehicle_profile_id": self.vehicle_profile_id,
                "vehicle_has_heat_pump": self.vehicle_has_heat_pump,
                "ref_urban_kwh_100": self.ref_urban_kwh_100,
                "ref_rural_kwh_100": self.ref_rural_kwh_100,
                "ref_motorway_kwh_100": self.ref_motorway_kwh_100,
                "winter_tires": bool(self.storage.settings.get("winter_tires", False)),
                "winter_tire_penalty_pct": self.winter_tire_penalty_pct,
                "winter_tire_auto_calibrate": self.winter_tire_auto_calibrate,
                "score_calibration_factor": self.score_calibration_factor,
            },
            "home_tariff_price": self.get_home_tariff_price(),
            "is_at_home": self.is_at_home(),
            "evcc": self._build_evcc_payload(),
            "ice_comparison": self._compute_ice_comparison_summary(),
            "smart_charge_plan": None if self.is_evcc_active_for_vehicle() else self._build_smart_charge_plan(),
            "sub_soc": self.get_sub_soc(),
            "sub_odo_km": self.get_sub_odometer_km(),
            "consumption_baseline": self.get_consumption_baseline_dict(),
            "climate_stats": self._build_climate_stats_payload(),
            "standby_stats": self._build_standby_stats_payload(),
            "efficiency": self._build_efficiency_summary_payload(),
            "friends_sync": self._build_friends_sync_payload(),
            "system_units": {
                "distance_unit": "mi" if self.is_imperial_distance else "km",
                "temperature_unit": self.temperature_unit,
                "currency": self.currency_code,
                "currency_symbol": self.currency_symbol,
                "language": str(getattr(self.hass.config, "language", "en") or "en"),
            },
        }

    def _build_active_charge_payload(self) -> dict[str, Any] | None:
        is_evcc_paused = bool(
            self._active_charge
            and self._active_charge.get("via_evcc")
            and self._active_charge.get("paused_since_ts") is not None
            and self.is_evcc_active_for_vehicle()
        )
        if not self._active_charge or (not self.is_charging() and not is_evcc_paused):
            return None
        sess = self._active_charge
        soc = self.get_live_charging_soc()
        kw = self.get_charge_power_kw()
        start_soc = sess.get("start_soc")
        cur_soc = round(soc) if soc is not None else start_soc

        kw_count = int(sess.get("kw_count") or 0)
        kw_sum = float(sess.get("kw_sum") or 0.0)
        kw_peak = float(sess.get("kw_peak") or 0.0)
        legacy_kws = [float(x) for x in (sess.get("kws") or []) if float(x) > 0.3]
        if kw_count > 0:
            avg_kw = round(kw_sum / kw_count, 1)
            peak_kw = round(max(kw_peak, kw if kw > 0.3 else 0.0, avg_kw), 1)
        elif legacy_kws:
            avg_kw = round(sum(legacy_kws) / len(legacy_kws), 1)
            peak_kw = round(max(legacy_kws + ([kw] if kw > 0.3 else [])), 1)
        else:
            avg_kw = round(kw, 1) if kw > 0.3 else 0.0
            peak_kw = avg_kw

        added_kwh = 0.0
        if start_soc is not None and cur_soc is not None and cur_soc >= start_soc:
            added_kwh = round(((cur_soc - start_soc) / 100.0) * self.battery_capacity_kwh, 2)
        chg_out = max(
            float(sess.get("charger_energy_kwh") or 0.0),
            float(self.get_charger_energy_output_kwh() or 0.0),
        )
        if chg_out >= 0.5 and (added_kwh <= 0.0 or chg_out >= added_kwh * 0.85):
            added_kwh = round(chg_out, 2)
        if sess.get("via_evcc"):
            evcc_skwh = self.get_evcc_session_energy_kwh() or _safe_float(sess.get("evcc_session_kwh"))
            if evcc_skwh is not None and evcc_skwh >= 0.1:
                added_kwh = round(evcc_skwh, 2)

        est_end_dt = self.get_charging_estimated_end_dt()
        est_end_ts = int(est_end_dt.timestamp() * 1000) if est_end_dt is not None else None
        est_rem_min = (
            max(0, round((est_end_dt - dt_util.as_local(dt_util.now())).total_seconds() / 60.0))
            if est_end_dt is not None
            else None
        )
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
            "estimatedEndTime": est_end_dt.isoformat() if est_end_dt is not None else None,
            "estimatedEndTs": est_end_ts,
            "estimatedRemainingMin": est_rem_min,
            "viaEvcc": bool(sess.get("via_evcc")),
            "evccPaused": is_evcc_paused,
            "solarPct": self.get_evcc_solar_pct() if sess.get("via_evcc") else None,
            "pauses": list(sess.get("pauses") or []),
        }

    def to_full_payload(self) -> dict[str, Any]:
        payload = self.to_summary_payload()
        payload["charges"] = self.storage.charges
        payload["trips"] = self.storage.trips
        payload["active_charge"] = self._build_active_charge_payload()
        payload["v2x_sessions"] = self.storage.v2x_sessions
        payload["climate_sessions"] = self.storage.climate_sessions
        payload["standby_sessions"] = self.storage.standby_sessions
        payload["v2x_active"] = self.is_v2x_discharging()
        payload["v2x_power_kw"] = self.get_v2x_power_kw()
        payload["battery_cycles"] = self.compute_battery_cycles()
        payload["cycle_baseline"] = float(self.storage.settings.get("cycle_baseline") or 0.0)
        payload["sub_soc"] = self.get_sub_soc()
        payload["sub_odo_km"] = self.get_sub_odometer_km()
        payload["consumption_baseline"] = self.get_consumption_baseline_dict()
        payload["geo_refresh_running"] = bool(self._geo_running)
        payload["battery_price_eur_kwh"] = round(float(self._current_battery_price_eur_kwh or self.avg_price_per_kwh), 4)
        return payload
