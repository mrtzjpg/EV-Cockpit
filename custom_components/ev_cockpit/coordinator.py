"""Runtime manager for EV Cockpit: trips, charges, AC/DC polling, ABRP sync, Camping Mode & Weather Preconditioning."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
import logging
import re
from typing import Any


from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ABRP_API_KEY,
    CONF_ABRP_ENABLED,
    CONF_ABRP_INTERVAL,
    CONF_ABRP_TOKEN,
    CONF_AC_CHARGING_LOSS_PCT,
    CONF_AC_POLL_INTERVAL,
    CONF_AVG_PRICE,
    CONF_BATTERY_CAPACITY,
    CONF_CLIMATE_LEAD_MINUTES,
    CONF_DC_CHARGING_LOSS_PCT,
    CONF_DC_POLL_INTERVAL,
    CONF_DRIVING_POLL_INTERVAL,
    CONF_DRIVING_POLLING,
    CONF_DYNAMIC_POLLING,
    CONF_EVENING_PROMPT_ENABLED,
    CONF_EVENING_PROMPT_TIME,
    CONF_FROST_THRESHOLD,
    CONF_LOW_BATTERY_GUARD,
    CONF_LOW_BATTERY_GUARD_SOC,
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
    CONF_UNLOCKED_ALERT,
    CONF_UNLOCKED_ALERT_MINUTES,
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
    DEFAULT_AC_CHARGING_LOSS_PCT,
    DEFAULT_AC_POLL_INTERVAL,
    DEFAULT_AVG_PRICE,
    DEFAULT_BATTERY_CAPACITY,
    DEFAULT_CLIMATE_LEAD_MINUTES,
    DEFAULT_DC_CHARGING_LOSS_PCT,
    DEFAULT_DC_POLL_INTERVAL,
    DEFAULT_DRIVING_POLL_INTERVAL,
    DEFAULT_DRIVING_POLLING,
    DEFAULT_DYNAMIC_POLLING,
    DEFAULT_EVENING_PROMPT_ENABLED,
    DEFAULT_EVENING_PROMPT_TIME,
    DEFAULT_FROST_THRESHOLD,
    DEFAULT_LOW_BATTERY_GUARD,
    DEFAULT_LOW_BATTERY_GUARD_SOC,
    DEFAULT_MONTHLY_ABO,
    DEFAULT_HOME_SMART_CHARGE,
    DEFAULT_HOME_TARIFF_ENTITY,
    DEFAULT_HOME_TARIFF_SURCHARGE,
    DEFAULT_HOME_WALLBOX_ENERGY_ENTITY,
    DEFAULT_HOME_WALLBOX_POWER_ENTITY,
    DEFAULT_HOME_ZONE_ENTITY,
    DEFAULT_EVCC_DEVICE_ID,
    DEFAULT_EVCC_VEHICLE_MATCH,
    DEFAULT_ICE_COMPARISON_ENABLED,
    DEFAULT_SHOW_CO2_SAVINGS,
    DEFAULT_SHOW_ENERGY_EQUIVALENT,
    DEFAULT_ICE_FUEL_TYPE,
    DEFAULT_ICE_CONSUMPTION,
    DEFAULT_ICE_FUEL_PRICE_ENTITY,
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
    DEFAULT_REF_MOTORWAY_KWH_100,
    DEFAULT_REF_RURAL_KWH_100,
    DEFAULT_REF_URBAN_KWH_100,
    DEFAULT_SCORE_CALIBRATION,
    DEFAULT_VEHICLE_HAS_HEAT_PUMP,
    DEFAULT_VEHICLE_PROFILE,
    DEFAULT_WINTER_TIRE_AUTO_CAL,
    DEFAULT_WINTER_TIRE_PENALTY_PCT,
    DEFAULT_AC_POWER_DROP_ALERT,
    DEFAULT_AC_POWER_DROP_PCT,
    DEFAULT_CHARGE_COMPLETE_NOTIFY,
    DEFAULT_CHARGE_NOTIFY_TARGET_SOC,
    DEFAULT_DC_CORRIDOR_ALERT,
    DEFAULT_DC_CORRIDOR_PCT,
    DEFAULT_LIVE_CHARGE_NOTIFY,
    DEFAULT_LIVE_CLIMATE_NOTIFY,
    DEFAULT_NOTIFICATION_URL,
    DEFAULT_UNLOCKED_ALERT,
    DEFAULT_UNLOCKED_ALERT_MINUTES,
    DOMAIN,
    SENSOR_CHARGE_LOG,
    SENSOR_CHARGING,
    SENSOR_CLIMATE,
    SENSOR_CLIMATE_STATUS,
    SENSOR_CLIMATE_REMAINING,
    SENSOR_DEFROST_FRONT,
    SENSOR_DEFROST_REAR,
    SENSOR_IGNITION,
    SENSOR_LOCATION,
    SENSOR_LOCK,
    SENSOR_ODOMETER,
    SENSOR_PLUG,
    SENSOR_POWER,
    SENSOR_SEAT_LEFT,
    SENSOR_SEAT_RIGHT,
    SENSOR_SOC,
    VERSION,
)
from .discovery import compute_capabilities, discover_evcc_loadpoint_entities
from .ev_catalog import get_profile, suggest_profile_id
from .logic.ice_math import default_fuel_price_per_liter
from .storage import EvCockpitStorage
from .util import _safe_float
from .weather.car_weather import CarWeatherMixin
from .trips.efficiency import TripEfficiencyMixin
from .trips.efficiency_summary import EfficiencySummaryMixin
from .trips.osrm import OsrmTrackingMixin
from .trips.elevation import ElevationMixin
from .geo.cpo import CpoLookupMixin
from .geo.naming import GeoNamingMixin
from .range_map.calculator import RangeMapMixin
from .vehicle.reader import VehicleReaderMixin
from .integrations.abrp import AbrpMixin
from .integrations.evcc import EvccMixin
from .climate.preconditioning import (
    PreconditioningMixin,
    evaluate_weather_for_departure as evaluate_weather_for_departure,
)
from .climate.sessions import ClimateSessionMixin
from .climate.notifications import ClimateNotificationMixin
from .climate.camping import CampingMixin
from .trips.profile import TripProfileMixin
from .trips.events import TripEventsMixin
from .trips.phone_tracking import PhoneTrackingMixin
from .trips.lifecycle import TripLifecycleMixin
from .trips.consolidation import TripConsolidationMixin
from .costs.ledger import CostLedgerMixin
from .charging.home_tariff import HomeTariffMixin
from .charging.planner import ChargePlannerMixin
from .charging.notifications import ChargeNotificationMixin
from .charging.session import ChargeSessionMixin
from .migrations.trip_repair import TripRepairMixin
from .migrations.history_extract import HistoryExtractMixin
from .migrations.runner import MigrationRunnerMixin
from .scheduler import SchedulerMixin
from .friends_sync.sync import FriendsSyncMixin
from .payloads import PayloadMixin

_LOGGER = logging.getLogger(__name__)


class EvCockpitManager(
    CarWeatherMixin,
    TripEfficiencyMixin,
    EfficiencySummaryMixin,
    OsrmTrackingMixin,
    ElevationMixin,
    CpoLookupMixin,
    GeoNamingMixin,
    RangeMapMixin,
    VehicleReaderMixin,
    AbrpMixin,
    EvccMixin,
    PreconditioningMixin,
    ClimateSessionMixin,
    ClimateNotificationMixin,
    CampingMixin,
    TripProfileMixin,
    TripEventsMixin,
    PhoneTrackingMixin,
    TripLifecycleMixin,
    TripConsolidationMixin,
    CostLedgerMixin,
    HomeTariffMixin,
    ChargePlannerMixin,
    ChargeNotificationMixin,
    ChargeSessionMixin,
    TripRepairMixin,
    HistoryExtractMixin,
    MigrationRunnerMixin,
    SchedulerMixin,
    FriendsSyncMixin,
    PayloadMixin,
):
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
        raw_ac_loss = merged.get(CONF_AC_CHARGING_LOSS_PCT)
        raw_dc_loss = merged.get(CONF_DC_CHARGING_LOSS_PCT)
        self.ac_charging_loss_pct: float = max(
            0.0,
            min(30.0, float(DEFAULT_AC_CHARGING_LOSS_PCT if raw_ac_loss is None else raw_ac_loss)),
        )
        self.dc_charging_loss_pct: float = max(
            0.0,
            min(20.0, float(DEFAULT_DC_CHARGING_LOSS_PCT if raw_dc_loss is None else raw_dc_loss)),
        )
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
        self.low_battery_climate_guard: bool = bool(merged.get(CONF_LOW_BATTERY_GUARD, DEFAULT_LOW_BATTERY_GUARD))
        self.low_battery_climate_guard_soc: int = max(5, min(25, int(merged.get(CONF_LOW_BATTERY_GUARD_SOC, DEFAULT_LOW_BATTERY_GUARD_SOC) or DEFAULT_LOW_BATTERY_GUARD_SOC)))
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
        self.unlocked_alert: bool = bool(merged.get(CONF_UNLOCKED_ALERT, DEFAULT_UNLOCKED_ALERT))
        self.unlocked_alert_minutes: int = max(
            1,
            min(60, int(merged.get(CONF_UNLOCKED_ALERT_MINUTES, DEFAULT_UNLOCKED_ALERT_MINUTES) or DEFAULT_UNLOCKED_ALERT_MINUTES)),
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
        self.ice_fuel_price_fallback: float = max(0.3, float(merged.get(CONF_ICE_FUEL_PRICE_FALLBACK) or default_fuel_price_per_liter(self.currency_code, self.is_imperial_distance)))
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
        self._action_lock_vehicle = f"EV_COCKPIT_LOCK_{short_id}"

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
        self._last_cpo_lookup_failed: bool = False
        self._fuel_task: asyncio.Task | None = None
        self._weather_backfill_task: asyncio.Task | None = None
        self._weather_backfill_running: bool = False
        self._current_battery_price_eur_kwh: float = 0.0
        self._last_climate_timer_key: str = ""
        self._climate_cmd_started_ts: float = 0.0
        self._last_evening_prompt_day: str = ""
        self._last_charge_timer_day: str = ""
        self._last_odo_val: float | None = None
        self._recent_soc_samples: list[tuple[float, float, float]] = []
        self._last_charge_log_key: str = ""
        self._ha_limit_triggered_in_session: bool = False
        self._last_abrp_sent_ts: float = 0.0
        self._smart_charge_paused_for_ts: float = 0.0
        self._planner_retry_state: dict[str, Any] | None = None
        self._planner_last_pause_cmd_ts: float = 0.0
        self._planner_last_heartbeat_ts: float = 0.0
        self._planner_last_obs_sig: tuple[Any, ...] | None = None
        self._planner_waiting_plug_logged: bool = False
        self._planner_pre_full_notified_session_ts: float = 0.0
        self._planner_phase1_done_for_dep: str = ""
        self._planner_ac_kw_samples: list[float] = []
        self._planner_pause_dep_key: str = ""
        self._planner_pause_count: int = 0
        self._planner_active_pause_until_ts: float = 0.0
        self._planner_active_pause_ref_kw: float = 0.0
        self._planner_resume_soc: float | None = None
        self._planner_resume_ts: float = 0.0
        self._planner_underpower_streak: int = 0
        self._planner_underpower_notified_dep: str = ""
        self._planner_manual_override_dep: str = ""
        self._live_charge_notify_active: bool = False
        self._last_live_notify_ts: float = 0.0
        self._last_live_notify_sig: tuple[Any, ...] | None = None
        self._last_live_notify_soc: int | None = None
        self._live_climate_notify_active: bool = False
        self._last_live_climate_notify_ts: float = 0.0
        self._last_live_climate_notify_sig: tuple[Any, ...] | None = None
        self._unlocked_since_ts: float | None = None
        self._unlocked_alert_sent: bool = False
        self._learned_weather_profile: dict[str, Any] | None = None
        self._bnetza_query_urls: list[str] = []
        self._bnetza_urls_ts: float = 0.0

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

        self.auto_fill_discovered_sensors()
        watched = [
            eid
            for eid in (
                self.sensors.get(SENSOR_SOC),
                self.sensors.get(SENSOR_ODOMETER),
                self.sensors.get(SENSOR_IGNITION),
                self.sensors.get(SENSOR_LOCK),
                self.sensors.get(SENSOR_CHARGING),
                self.sensors.get(SENSOR_PLUG),
                self.sensors.get(SENSOR_POWER),
                self.sensors.get(SENSOR_CHARGE_LOG),
                self.sensors.get(SENSOR_LOCATION),
                self.sensors.get(SENSOR_CLIMATE),
                self.sensors.get(SENSOR_CLIMATE_STATUS),
                self.sensors.get(SENSOR_CLIMATE_REMAINING),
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

        # Listen for mobile notification responses (evening prompt, live climate stop, lock reminder)
        if self.capabilities.get("climate_control") or self.capabilities.get("lock") or self.notify_service:
            self._unsubs.append(
                self.hass.bus.async_listen(
                    "mobile_app_notification_action",
                    self._handle_notification_action,
                )
            )
        if self.sensors.get(SENSOR_CLIMATE):
            self._unsubs.append(
                self.hass.bus.async_listen(
                    "call_service",
                    self._handle_climate_service_call,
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
        elif self._needs_naming_refresh():
            self.schedule_trip_name_refresh(force=False, startup_delay_sec=4.0)

        if self.friends_enabled:
            await self._async_setup_friends_sync()

        self._schedule_unlocked_alert_check()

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

        dirty = self._restore_runtime_timers_from_storage(now_ts) or dirty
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
        return self._sync_runtime_timers_to_storage() or changed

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

    def reset_climate_timer_runtime(self) -> None:
        """Allow re-triggering a climate departure schedule after time or switch updates."""
        self._last_climate_timer_key = ""
        self._persist_runtime_timers_async()

