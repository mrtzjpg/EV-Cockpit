"""Guided Config Flow & Menu-based Options Flow for EV Cockpit."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, selector

from .const import (
    CONF_ABRP_API_KEY,
    CONF_ABRP_ENABLED,
    CONF_ABRP_INTERVAL,
    CONF_ABRP_TOKEN,
    CONF_AC_POLL_INTERVAL,
    CONF_AVG_PRICE,
    CONF_BATTERY_CAPACITY,
    CONF_CARTO_API_KEY,
    CONF_CLIMATE_LEAD_MINUTES,
    CONF_DC_BASE_AVG_KW,
    CONF_DC_POLL_INTERVAL,
    CONF_DRIVING_POLL_INTERVAL,
    CONF_DRIVING_POLLING,
    CONF_DYNAMIC_POLLING,
    CONF_EVCC_DEVICE_ID,
    CONF_EVCC_LIMIT_SOC_ENTITY,
    CONF_EVCC_MODE_ENTITY,
    CONF_EVCC_SESSION_ENERGY_ENTITY,
    CONF_EVCC_SESSION_PRICE_ENTITY,
    CONF_EVCC_SOLAR_PCT_ENTITY,
    CONF_EVCC_VEHICLE_MATCH,
    CONF_EVCC_VEHICLE_NAME_ENTITY,
    CONF_EVENING_PROMPT_ENABLED,
    CONF_EVENING_PROMPT_TIME,
    CONF_FROST_THRESHOLD,
    CONF_HERE_API_KEY,
    CONF_HERE_MONTHLY_LIMIT,
    CONF_FRIENDS_ENABLED,
    CONF_FRIEND_NICKNAME,
    CONF_FRIEND_VEHICLE_LABEL,
    CONF_FRIEND_SHARE_SECRET,
    CONF_FRIEND_WEBHOOK_URLS,
    CONF_FRIEND_MQTT_ENABLED,
    CONF_FRIEND_MQTT_TOPIC,
    CONF_HOME_GREEN_ELECTRICITY,
    CONF_HOME_SMART_CHARGE,
    CONF_HOME_TARIFF_ENTITY,
    CONF_HOME_TARIFF_SURCHARGE,
    CONF_HOME_WALLBOX_ENERGY_ENTITY,
    CONF_HOME_WALLBOX_POWER_ENTITY,
    CONF_HOME_ZONE_ENTITY,
    CONF_ICE_CO2_INTENSITY_ENTITY,
    CONF_ICE_COMPARISON_ENABLED,
    CONF_ICE_CONSUMPTION,
    CONF_ICE_COUNTRY_CODE,
    CONF_ICE_FUEL_PRICE_ENTITY,
    CONF_ICE_FUEL_PRICE_FALLBACK,
    CONF_ICE_FUEL_TYPE,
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
    CONF_OSRM_MAP_MATCHING,
    CONF_PHONE_BT_SENSORS,
    CONF_PHONE_TRACKERS,
    CONF_SENSORS,
    CONF_SHOW_CO2_SAVINGS,
    CONF_SHOW_ENERGY_EQUIVALENT,
    CONF_SUB_ODOMETER_ENABLED,
    CONF_VEHICLE_BT_MATCH,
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
    CONF_VEHICLE_WEIGHT_KG,
    CONF_WEATHER_ENTITY,
    DEFAULT_ABRP_API_KEY,
    DEFAULT_ABRP_ENABLED,
    DEFAULT_ABRP_INTERVAL,
    DEFAULT_AC_POLL_INTERVAL,
    DEFAULT_AVG_PRICE,
    DEFAULT_BATTERY_CAPACITY,
    DEFAULT_CARTO_API_KEY,
    DEFAULT_CLIMATE_LEAD_MINUTES,
    DEFAULT_DC_BASE_AVG_KW,
    DEFAULT_DC_POLL_INTERVAL,
    DEFAULT_DRIVING_POLL_INTERVAL,
    DEFAULT_DRIVING_POLLING,
    DEFAULT_DYNAMIC_POLLING,
    DEFAULT_EVCC_DEVICE_ID,
    DEFAULT_EVCC_VEHICLE_MATCH,
    DEFAULT_EVENING_PROMPT_ENABLED,
    DEFAULT_EVENING_PROMPT_TIME,
    DEFAULT_FROST_THRESHOLD,
    DEFAULT_HERE_API_KEY,
    DEFAULT_HERE_MONTHLY_LIMIT,
    DEFAULT_FRIENDS_ENABLED,
    DEFAULT_FRIEND_MQTT_ENABLED,
    DEFAULT_FRIEND_MQTT_TOPIC,
    DEFAULT_HOME_GREEN_ELECTRICITY,
    DEFAULT_HOME_SMART_CHARGE,
    DEFAULT_HOME_TARIFF_ENTITY,
    DEFAULT_HOME_TARIFF_SURCHARGE,
    DEFAULT_HOME_WALLBOX_ENERGY_ENTITY,
    DEFAULT_HOME_WALLBOX_POWER_ENTITY,
    DEFAULT_HOME_ZONE_ENTITY,
    DEFAULT_ICE_CO2_INTENSITY_ENTITY,
    DEFAULT_ICE_COMPARISON_ENABLED,
    DEFAULT_ICE_CONSUMPTION,
    DEFAULT_ICE_COUNTRY_CODE,
    DEFAULT_ICE_FUEL_PRICE_ENTITY,
    DEFAULT_ICE_FUEL_PRICE_FALLBACK,
    DEFAULT_ICE_FUEL_TYPE,
    DEFAULT_MONTHLY_ABO,
    DEFAULT_AC_POWER_DROP_ALERT,
    DEFAULT_AC_POWER_DROP_PCT,
    DEFAULT_CHARGE_COMPLETE_NOTIFY,
    DEFAULT_CHARGE_NOTIFY_TARGET_SOC,
    DEFAULT_DC_CORRIDOR_ALERT,
    DEFAULT_DC_CORRIDOR_PCT,
    DEFAULT_LIVE_CHARGE_NOTIFY,
    DEFAULT_LIVE_CLIMATE_NOTIFY,
    DEFAULT_NOTIFICATION_URL,
    DEFAULT_OSRM_MAP_MATCHING,
    DEFAULT_SHOW_CO2_SAVINGS,
    DEFAULT_SHOW_ENERGY_EQUIVALENT,
    DEFAULT_SUB_ODOMETER_ENABLED,
    DEFAULT_VEHICLE_BT_MATCH,
    DEFAULT_REF_MOTORWAY_KWH_100,
    DEFAULT_REF_RURAL_KWH_100,
    DEFAULT_REF_URBAN_KWH_100,
    DEFAULT_SCORE_CALIBRATION,
    DEFAULT_VEHICLE_HAS_HEAT_PUMP,
    DEFAULT_VEHICLE_PROFILE,
    DEFAULT_VEHICLE_WEIGHT_KG,
    DEFAULT_WINTER_TIRE_AUTO_CAL,
    DEFAULT_WINTER_TIRE_PENALTY_PCT,
    DOMAIN,
    SENSOR_KEYS,
    SENSOR_META,
    get_currency_symbol,
)
from .discovery import build_discovery_summary, discover_vehicle_entities
from .ev_catalog import get_catalog_select_options, get_profile, suggest_profile_id

CONF_SETUP_MAPS_GPS = "setup_maps_gps"
CONF_SETUP_HOME_CHARGING = "setup_home_charging"
CONF_SETUP_ICE_CO2 = "setup_ice_co2"
CONF_SETUP_ABRP_WEATHER = "setup_abrp_weather"
CONF_SETUP_CHARGE_ALERTS = "setup_charge_alerts"
CONF_SETUP_EFFICIENCY = "setup_efficiency"


def _default_extras() -> dict[str, Any]:
    """Return sensible defaults for all optional modules so quick-setup works immediately."""
    return {
        CONF_ABRP_ENABLED: DEFAULT_ABRP_ENABLED,
        CONF_ABRP_TOKEN: "",
        CONF_ABRP_API_KEY: DEFAULT_ABRP_API_KEY,
        CONF_ABRP_INTERVAL: DEFAULT_ABRP_INTERVAL,
        CONF_EVENING_PROMPT_ENABLED: DEFAULT_EVENING_PROMPT_ENABLED,
        CONF_WEATHER_ENTITY: "",
        CONF_NOTIFY_SERVICE: "",
        CONF_EVENING_PROMPT_TIME: DEFAULT_EVENING_PROMPT_TIME,
        CONF_FROST_THRESHOLD: DEFAULT_FROST_THRESHOLD,
        CONF_CLIMATE_LEAD_MINUTES: DEFAULT_CLIMATE_LEAD_MINUTES,
        CONF_NOTIFICATION_URL: DEFAULT_NOTIFICATION_URL,
        CONF_LIVE_CHARGE_NOTIFY: DEFAULT_LIVE_CHARGE_NOTIFY,
        CONF_LIVE_CLIMATE_NOTIFY: DEFAULT_LIVE_CLIMATE_NOTIFY,
        CONF_CHARGE_COMPLETE_NOTIFY: DEFAULT_CHARGE_COMPLETE_NOTIFY,
        CONF_CHARGE_NOTIFY_TARGET_SOC: DEFAULT_CHARGE_NOTIFY_TARGET_SOC,
        CONF_AC_POWER_DROP_ALERT: DEFAULT_AC_POWER_DROP_ALERT,
        CONF_AC_POWER_DROP_PCT: DEFAULT_AC_POWER_DROP_PCT,
        CONF_DC_CORRIDOR_ALERT: DEFAULT_DC_CORRIDOR_ALERT,
        CONF_DC_CORRIDOR_PCT: DEFAULT_DC_CORRIDOR_PCT,
        CONF_VEHICLE_PROFILE: DEFAULT_VEHICLE_PROFILE,
        CONF_VEHICLE_HAS_HEAT_PUMP: DEFAULT_VEHICLE_HAS_HEAT_PUMP,
        CONF_REF_URBAN_KWH_100: DEFAULT_REF_URBAN_KWH_100,
        CONF_REF_RURAL_KWH_100: DEFAULT_REF_RURAL_KWH_100,
        CONF_REF_MOTORWAY_KWH_100: DEFAULT_REF_MOTORWAY_KWH_100,
        CONF_WINTER_TIRE_PENALTY_PCT: DEFAULT_WINTER_TIRE_PENALTY_PCT,
        CONF_WINTER_TIRE_AUTO_CAL: DEFAULT_WINTER_TIRE_AUTO_CAL,
        CONF_SCORE_CALIBRATION: DEFAULT_SCORE_CALIBRATION,
        CONF_HOME_TARIFF_ENTITY: DEFAULT_HOME_TARIFF_ENTITY,
        CONF_HOME_TARIFF_SURCHARGE: DEFAULT_HOME_TARIFF_SURCHARGE,
        CONF_HOME_WALLBOX_POWER_ENTITY: DEFAULT_HOME_WALLBOX_POWER_ENTITY,
        CONF_HOME_WALLBOX_ENERGY_ENTITY: DEFAULT_HOME_WALLBOX_ENERGY_ENTITY,
        CONF_HOME_ZONE_ENTITY: DEFAULT_HOME_ZONE_ENTITY,
        CONF_HOME_SMART_CHARGE: DEFAULT_HOME_SMART_CHARGE,
        CONF_EVCC_DEVICE_ID: DEFAULT_EVCC_DEVICE_ID,
        CONF_EVCC_VEHICLE_MATCH: DEFAULT_EVCC_VEHICLE_MATCH,
        CONF_EVCC_MODE_ENTITY: "",
        CONF_EVCC_SOLAR_PCT_ENTITY: "",
        CONF_EVCC_SESSION_ENERGY_ENTITY: "",
        CONF_EVCC_SESSION_PRICE_ENTITY: "",
        CONF_EVCC_LIMIT_SOC_ENTITY: "",
        CONF_EVCC_VEHICLE_NAME_ENTITY: "",
        CONF_ICE_COMPARISON_ENABLED: DEFAULT_ICE_COMPARISON_ENABLED,
        CONF_SHOW_CO2_SAVINGS: DEFAULT_SHOW_CO2_SAVINGS,
        CONF_SHOW_ENERGY_EQUIVALENT: DEFAULT_SHOW_ENERGY_EQUIVALENT,
        CONF_ICE_FUEL_TYPE: DEFAULT_ICE_FUEL_TYPE,
        CONF_ICE_CONSUMPTION: DEFAULT_ICE_CONSUMPTION,
        CONF_ICE_FUEL_PRICE_ENTITY: DEFAULT_ICE_FUEL_PRICE_ENTITY,
        CONF_ICE_FUEL_PRICE_FALLBACK: DEFAULT_ICE_FUEL_PRICE_FALLBACK,
        CONF_ICE_COUNTRY_CODE: DEFAULT_ICE_COUNTRY_CODE,
        CONF_ICE_CO2_INTENSITY_ENTITY: DEFAULT_ICE_CO2_INTENSITY_ENTITY,
        CONF_HOME_GREEN_ELECTRICITY: DEFAULT_HOME_GREEN_ELECTRICITY,
        CONF_PHONE_TRACKERS: [],
        CONF_PHONE_BT_SENSORS: [],
        CONF_VEHICLE_BT_MATCH: DEFAULT_VEHICLE_BT_MATCH,
        CONF_SUB_ODOMETER_ENABLED: DEFAULT_SUB_ODOMETER_ENABLED,
        CONF_OSRM_MAP_MATCHING: DEFAULT_OSRM_MAP_MATCHING,
        CONF_VEHICLE_WEIGHT_KG: DEFAULT_VEHICLE_WEIGHT_KG,
        CONF_DC_BASE_AVG_KW: DEFAULT_DC_BASE_AVG_KW,
        CONF_HERE_API_KEY: DEFAULT_HERE_API_KEY,
        CONF_HERE_MONTHLY_LIMIT: DEFAULT_HERE_MONTHLY_LIMIT,
        CONF_CARTO_API_KEY: DEFAULT_CARTO_API_KEY,
    }


def _opt_suggested(current: dict[str, Any], key: str, fallback: Any = None) -> dict[str, Any]:
    val = current.get(key)
    if val is None or val == "" or val == []:
        val = fallback
    if val is not None and val != "" and val != []:
        return {"description": {"suggested_value": val}}
    return {}


def _build_sensor_schema(current_sensors: dict[str, str]) -> vol.Schema:
    fields: dict[Any, Any] = {}
    for key in SENSOR_KEYS:
        meta = SENSOR_META[key]
        cur = current_sensors.get(key)
        opt_kwargs: dict[str, Any] = {"description": {"suggested_value": cur}} if cur else {}
        fields[vol.Optional(key, **opt_kwargs)] = selector.EntitySelector(
            selector.EntitySelectorConfig(domain=meta["domains"])
        )
    return vol.Schema(fields)


def _extract_sensors(user_input: dict[str, Any]) -> dict[str, str]:
    return {
        key: str(user_input[key]).strip()
        for key in SENSOR_KEYS
        if user_input.get(key)
    }


def _get_notify_services(hass: HomeAssistant) -> list[str]:
    services = hass.services.async_services().get("notify", {})
    return sorted(f"notify.{svc}" for svc in services.keys() if svc != "send_message")


def _build_maps_gps_schema(current: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_CARTO_API_KEY,
                default=str(current.get(CONF_CARTO_API_KEY) or DEFAULT_CARTO_API_KEY),
            ): selector.TextSelector(),
            vol.Optional(
                CONF_HERE_API_KEY,
                default=str(current.get(CONF_HERE_API_KEY) or DEFAULT_HERE_API_KEY),
            ): selector.TextSelector(),
            vol.Optional(
                CONF_HERE_MONTHLY_LIMIT,
                default=int(current.get(CONF_HERE_MONTHLY_LIMIT, DEFAULT_HERE_MONTHLY_LIMIT)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=100, max=2500, step=50, mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(CONF_PHONE_TRACKERS, **_opt_suggested(current, CONF_PHONE_TRACKERS)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["device_tracker"], multiple=True)
            ),
            vol.Optional(CONF_PHONE_BT_SENSORS, **_opt_suggested(current, CONF_PHONE_BT_SENSORS)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"], multiple=True)
            ),
            vol.Optional(
                CONF_VEHICLE_BT_MATCH,
                default=str(current.get(CONF_VEHICLE_BT_MATCH) or DEFAULT_VEHICLE_BT_MATCH),
            ): selector.TextSelector(),
            vol.Optional(
                CONF_SUB_ODOMETER_ENABLED,
                default=bool(current.get(CONF_SUB_ODOMETER_ENABLED, DEFAULT_SUB_ODOMETER_ENABLED)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_OSRM_MAP_MATCHING,
                default=bool(current.get(CONF_OSRM_MAP_MATCHING, DEFAULT_OSRM_MAP_MATCHING)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_VEHICLE_WEIGHT_KG,
                default=float(current.get(CONF_VEHICLE_WEIGHT_KG, DEFAULT_VEHICLE_WEIGHT_KG)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=900, max=4000, step=50, unit_of_measurement="kg", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_DC_BASE_AVG_KW,
                default=float(current.get(CONF_DC_BASE_AVG_KW, DEFAULT_DC_BASE_AVG_KW)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=25, max=350, step=5, unit_of_measurement="kW", mode=selector.NumberSelectorMode.BOX)
            ),
        }
    )


def _extract_maps_gps(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_CARTO_API_KEY: str(user_input.get(CONF_CARTO_API_KEY) or DEFAULT_CARTO_API_KEY).strip(),
        CONF_HERE_API_KEY: str(user_input.get(CONF_HERE_API_KEY) or DEFAULT_HERE_API_KEY).strip(),
        CONF_HERE_MONTHLY_LIMIT: max(
            100,
            min(2500, int(user_input.get(CONF_HERE_MONTHLY_LIMIT, DEFAULT_HERE_MONTHLY_LIMIT) or DEFAULT_HERE_MONTHLY_LIMIT)),
        ),
        CONF_PHONE_TRACKERS: [
            str(x).strip() for x in (user_input.get(CONF_PHONE_TRACKERS) or []) if str(x or "").strip()
        ],
        CONF_PHONE_BT_SENSORS: [
            str(x).strip() for x in (user_input.get(CONF_PHONE_BT_SENSORS) or []) if str(x or "").strip()
        ],
        CONF_VEHICLE_BT_MATCH: str(user_input.get(CONF_VEHICLE_BT_MATCH) or DEFAULT_VEHICLE_BT_MATCH).strip(),
        CONF_SUB_ODOMETER_ENABLED: bool(user_input.get(CONF_SUB_ODOMETER_ENABLED, DEFAULT_SUB_ODOMETER_ENABLED)),
        CONF_OSRM_MAP_MATCHING: bool(user_input.get(CONF_OSRM_MAP_MATCHING, DEFAULT_OSRM_MAP_MATCHING)),
        CONF_VEHICLE_WEIGHT_KG: float(user_input.get(CONF_VEHICLE_WEIGHT_KG, DEFAULT_VEHICLE_WEIGHT_KG) or DEFAULT_VEHICLE_WEIGHT_KG),
        CONF_DC_BASE_AVG_KW: float(user_input.get(CONF_DC_BASE_AVG_KW, DEFAULT_DC_BASE_AVG_KW) or DEFAULT_DC_BASE_AVG_KW),
    }


def _build_home_charging_schema(hass: HomeAssistant, current: dict[str, Any]) -> vol.Schema:
    cur_sym = get_currency_symbol(hass.config.currency)
    return vol.Schema(
        {
            vol.Optional(CONF_HOME_TARIFF_ENTITY, **_opt_suggested(current, CONF_HOME_TARIFF_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor", "input_number", "number"])
            ),
            vol.Optional(
                CONF_HOME_TARIFF_SURCHARGE,
                default=float(current.get(CONF_HOME_TARIFF_SURCHARGE, DEFAULT_HOME_TARIFF_SURCHARGE)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=-1.0,
                    max=2.0,
                    step=0.001,
                    unit_of_measurement=f"{cur_sym}/kWh",
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Optional(CONF_HOME_WALLBOX_POWER_ENTITY, **_opt_suggested(current, CONF_HOME_WALLBOX_POWER_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"])
            ),
            vol.Optional(CONF_HOME_WALLBOX_ENERGY_ENTITY, **_opt_suggested(current, CONF_HOME_WALLBOX_ENERGY_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"])
            ),
            vol.Optional(
                CONF_HOME_ZONE_ENTITY,
                **_opt_suggested(current, CONF_HOME_ZONE_ENTITY, DEFAULT_HOME_ZONE_ENTITY),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["zone"])
            ),
            vol.Optional(
                CONF_HOME_SMART_CHARGE,
                default=bool(current.get(CONF_HOME_SMART_CHARGE, DEFAULT_HOME_SMART_CHARGE)),
            ): selector.BooleanSelector(),
            vol.Optional(CONF_EVCC_DEVICE_ID, **_opt_suggested(current, CONF_EVCC_DEVICE_ID)): selector.DeviceSelector(),
            vol.Optional(
                CONF_EVCC_VEHICLE_MATCH,
                default=str(current.get(CONF_EVCC_VEHICLE_MATCH) or DEFAULT_EVCC_VEHICLE_MATCH),
            ): selector.TextSelector(),
            vol.Optional(CONF_EVCC_MODE_ENTITY, **_opt_suggested(current, CONF_EVCC_MODE_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["select"])
            ),
            vol.Optional(CONF_EVCC_SOLAR_PCT_ENTITY, **_opt_suggested(current, CONF_EVCC_SOLAR_PCT_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"])
            ),
            vol.Optional(CONF_EVCC_SESSION_ENERGY_ENTITY, **_opt_suggested(current, CONF_EVCC_SESSION_ENERGY_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"])
            ),
            vol.Optional(CONF_EVCC_SESSION_PRICE_ENTITY, **_opt_suggested(current, CONF_EVCC_SESSION_PRICE_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"])
            ),
            vol.Optional(CONF_EVCC_LIMIT_SOC_ENTITY, **_opt_suggested(current, CONF_EVCC_LIMIT_SOC_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["number", "select", "sensor"])
            ),
            vol.Optional(CONF_EVCC_VEHICLE_NAME_ENTITY, **_opt_suggested(current, CONF_EVCC_VEHICLE_NAME_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["select", "sensor"])
            ),
        }
    )


def _extract_home_charging(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_HOME_TARIFF_ENTITY: str(user_input.get(CONF_HOME_TARIFF_ENTITY) or DEFAULT_HOME_TARIFF_ENTITY).strip(),
        CONF_HOME_TARIFF_SURCHARGE: float(user_input.get(CONF_HOME_TARIFF_SURCHARGE, DEFAULT_HOME_TARIFF_SURCHARGE) or 0.0),
        CONF_HOME_WALLBOX_POWER_ENTITY: str(user_input.get(CONF_HOME_WALLBOX_POWER_ENTITY) or DEFAULT_HOME_WALLBOX_POWER_ENTITY).strip(),
        CONF_HOME_WALLBOX_ENERGY_ENTITY: str(user_input.get(CONF_HOME_WALLBOX_ENERGY_ENTITY) or DEFAULT_HOME_WALLBOX_ENERGY_ENTITY).strip(),
        CONF_HOME_ZONE_ENTITY: str(user_input.get(CONF_HOME_ZONE_ENTITY) or DEFAULT_HOME_ZONE_ENTITY).strip() or DEFAULT_HOME_ZONE_ENTITY,
        CONF_HOME_SMART_CHARGE: bool(user_input.get(CONF_HOME_SMART_CHARGE, DEFAULT_HOME_SMART_CHARGE)),
        CONF_EVCC_DEVICE_ID: str(user_input.get(CONF_EVCC_DEVICE_ID) or DEFAULT_EVCC_DEVICE_ID).strip(),
        CONF_EVCC_VEHICLE_MATCH: str(user_input.get(CONF_EVCC_VEHICLE_MATCH) or DEFAULT_EVCC_VEHICLE_MATCH).strip(),
        CONF_EVCC_MODE_ENTITY: str(user_input.get(CONF_EVCC_MODE_ENTITY) or "").strip(),
        CONF_EVCC_SOLAR_PCT_ENTITY: str(user_input.get(CONF_EVCC_SOLAR_PCT_ENTITY) or "").strip(),
        CONF_EVCC_SESSION_ENERGY_ENTITY: str(user_input.get(CONF_EVCC_SESSION_ENERGY_ENTITY) or "").strip(),
        CONF_EVCC_SESSION_PRICE_ENTITY: str(user_input.get(CONF_EVCC_SESSION_PRICE_ENTITY) or "").strip(),
        CONF_EVCC_LIMIT_SOC_ENTITY: str(user_input.get(CONF_EVCC_LIMIT_SOC_ENTITY) or "").strip(),
        CONF_EVCC_VEHICLE_NAME_ENTITY: str(user_input.get(CONF_EVCC_VEHICLE_NAME_ENTITY) or "").strip(),
    }


def _build_ice_co2_schema(hass: HomeAssistant, current: dict[str, Any]) -> vol.Schema:
    cur_sym = get_currency_symbol(hass.config.currency)
    return vol.Schema(
        {
            vol.Optional(
                CONF_ICE_COMPARISON_ENABLED,
                default=bool(current.get(CONF_ICE_COMPARISON_ENABLED, DEFAULT_ICE_COMPARISON_ENABLED)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_ICE_FUEL_TYPE,
                default=str(current.get(CONF_ICE_FUEL_TYPE) or DEFAULT_ICE_FUEL_TYPE),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=["petrol", "diesel"],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                    translation_key="ice_fuel_type",
                )
            ),
            vol.Optional(
                CONF_ICE_CONSUMPTION,
                default=float(current.get(CONF_ICE_CONSUMPTION, DEFAULT_ICE_CONSUMPTION)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=3.0, max=25.0, step=0.1, unit_of_measurement="L/100km", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(CONF_ICE_FUEL_PRICE_ENTITY, **_opt_suggested(current, CONF_ICE_FUEL_PRICE_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor", "input_number", "number"])
            ),
            vol.Optional(
                CONF_ICE_FUEL_PRICE_FALLBACK,
                default=float(current.get(CONF_ICE_FUEL_PRICE_FALLBACK, DEFAULT_ICE_FUEL_PRICE_FALLBACK)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0.3, max=6.0, step=0.01, unit_of_measurement=f"{cur_sym}/L", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_ICE_COUNTRY_CODE,
                default=str(current.get(CONF_ICE_COUNTRY_CODE) or DEFAULT_ICE_COUNTRY_CODE),
            ): selector.TextSelector(),
            vol.Optional(
                CONF_SHOW_CO2_SAVINGS,
                default=bool(current.get(CONF_SHOW_CO2_SAVINGS, DEFAULT_SHOW_CO2_SAVINGS)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_SHOW_ENERGY_EQUIVALENT,
                default=bool(current.get(CONF_SHOW_ENERGY_EQUIVALENT, DEFAULT_SHOW_ENERGY_EQUIVALENT)),
            ): selector.BooleanSelector(),
            vol.Optional(CONF_ICE_CO2_INTENSITY_ENTITY, **_opt_suggested(current, CONF_ICE_CO2_INTENSITY_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor", "input_number", "number"])
            ),
            vol.Optional(
                CONF_HOME_GREEN_ELECTRICITY,
                default=bool(current.get(CONF_HOME_GREEN_ELECTRICITY, DEFAULT_HOME_GREEN_ELECTRICITY)),
            ): selector.BooleanSelector(),
        }
    )


def _extract_ice_co2(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_ICE_COMPARISON_ENABLED: bool(user_input.get(CONF_ICE_COMPARISON_ENABLED, DEFAULT_ICE_COMPARISON_ENABLED)),
        CONF_SHOW_CO2_SAVINGS: bool(user_input.get(CONF_SHOW_CO2_SAVINGS, DEFAULT_SHOW_CO2_SAVINGS)),
        CONF_SHOW_ENERGY_EQUIVALENT: bool(user_input.get(CONF_SHOW_ENERGY_EQUIVALENT, DEFAULT_SHOW_ENERGY_EQUIVALENT)),
        CONF_ICE_FUEL_TYPE: str(user_input.get(CONF_ICE_FUEL_TYPE) or DEFAULT_ICE_FUEL_TYPE).strip().lower(),
        CONF_ICE_CONSUMPTION: float(user_input.get(CONF_ICE_CONSUMPTION, DEFAULT_ICE_CONSUMPTION)),
        CONF_ICE_FUEL_PRICE_ENTITY: str(user_input.get(CONF_ICE_FUEL_PRICE_ENTITY) or DEFAULT_ICE_FUEL_PRICE_ENTITY).strip(),
        CONF_ICE_FUEL_PRICE_FALLBACK: float(user_input.get(CONF_ICE_FUEL_PRICE_FALLBACK, DEFAULT_ICE_FUEL_PRICE_FALLBACK)),
        CONF_ICE_COUNTRY_CODE: str(user_input.get(CONF_ICE_COUNTRY_CODE) or DEFAULT_ICE_COUNTRY_CODE).strip().upper()[:2],
        CONF_ICE_CO2_INTENSITY_ENTITY: str(user_input.get(CONF_ICE_CO2_INTENSITY_ENTITY) or DEFAULT_ICE_CO2_INTENSITY_ENTITY).strip(),
        CONF_HOME_GREEN_ELECTRICITY: bool(user_input.get(CONF_HOME_GREEN_ELECTRICITY, DEFAULT_HOME_GREEN_ELECTRICITY)),
    }


def _build_abrp_weather_schema(hass: HomeAssistant, current: dict[str, Any]) -> vol.Schema:
    notify_opts = _get_notify_services(hass)
    cur_notify = str(current.get(CONF_NOTIFY_SERVICE) or "").strip()
    if cur_notify and cur_notify not in notify_opts:
        notify_opts.append(cur_notify)

    notify_selector = (
        selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=notify_opts,
                mode=selector.SelectSelectorMode.DROPDOWN,
                custom_value=True,
            )
        )
        if notify_opts
        else selector.TextSelector()
    )

    is_f = str(hass.config.units.temperature_unit or "°C").endswith("F")
    return vol.Schema(
        {
            vol.Optional(
                CONF_ABRP_ENABLED,
                default=bool(current.get(CONF_ABRP_ENABLED, DEFAULT_ABRP_ENABLED)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_ABRP_TOKEN,
                default=str(current.get(CONF_ABRP_TOKEN) or ""),
            ): selector.TextSelector(),
            vol.Optional(
                CONF_ABRP_API_KEY,
                default=str(current.get(CONF_ABRP_API_KEY) or DEFAULT_ABRP_API_KEY),
            ): selector.TextSelector(),
            vol.Optional(
                CONF_ABRP_INTERVAL,
                default=int(current.get(CONF_ABRP_INTERVAL, DEFAULT_ABRP_INTERVAL)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=30, max=900, step=30, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_EVENING_PROMPT_ENABLED,
                default=bool(current.get(CONF_EVENING_PROMPT_ENABLED, DEFAULT_EVENING_PROMPT_ENABLED)),
            ): selector.BooleanSelector(),
            vol.Optional(CONF_WEATHER_ENTITY, **_opt_suggested(current, CONF_WEATHER_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["weather"])
            ),
            vol.Optional(CONF_NOTIFY_SERVICE, **_opt_suggested(current, CONF_NOTIFY_SERVICE)): notify_selector,
            vol.Optional(
                CONF_EVENING_PROMPT_TIME,
                default=str(current.get(CONF_EVENING_PROMPT_TIME) or DEFAULT_EVENING_PROMPT_TIME),
            ): selector.TimeSelector(),
            vol.Optional(
                CONF_FROST_THRESHOLD,
                default=float(current.get(CONF_FROST_THRESHOLD, 37.0 if is_f else DEFAULT_FROST_THRESHOLD)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=14 if is_f else -10,
                    max=59 if is_f else 15,
                    step=1 if is_f else 0.5,
                    unit_of_measurement=str(hass.config.units.temperature_unit or "°C"),
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Optional(
                CONF_CLIMATE_LEAD_MINUTES,
                default=int(current.get(CONF_CLIMATE_LEAD_MINUTES, DEFAULT_CLIMATE_LEAD_MINUTES)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=90, step=5, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_NOTIFICATION_URL,
                default=str(current.get(CONF_NOTIFICATION_URL) or DEFAULT_NOTIFICATION_URL),
            ): selector.TextSelector(),
        }
    )


def _extract_abrp_weather(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_ABRP_ENABLED: bool(user_input.get(CONF_ABRP_ENABLED, DEFAULT_ABRP_ENABLED)),
        CONF_ABRP_TOKEN: str(user_input.get(CONF_ABRP_TOKEN) or "").strip(),
        CONF_ABRP_API_KEY: str(user_input.get(CONF_ABRP_API_KEY) or DEFAULT_ABRP_API_KEY).strip() or DEFAULT_ABRP_API_KEY,
        CONF_ABRP_INTERVAL: int(user_input.get(CONF_ABRP_INTERVAL, DEFAULT_ABRP_INTERVAL)),
        CONF_EVENING_PROMPT_ENABLED: bool(user_input.get(CONF_EVENING_PROMPT_ENABLED, DEFAULT_EVENING_PROMPT_ENABLED)),
        CONF_WEATHER_ENTITY: str(user_input.get(CONF_WEATHER_ENTITY) or "").strip(),
        CONF_NOTIFY_SERVICE: str(user_input.get(CONF_NOTIFY_SERVICE) or "").strip(),
        CONF_EVENING_PROMPT_TIME: str(user_input.get(CONF_EVENING_PROMPT_TIME) or DEFAULT_EVENING_PROMPT_TIME),
        CONF_FROST_THRESHOLD: float(user_input.get(CONF_FROST_THRESHOLD, DEFAULT_FROST_THRESHOLD)),
        CONF_CLIMATE_LEAD_MINUTES: int(user_input.get(CONF_CLIMATE_LEAD_MINUTES, DEFAULT_CLIMATE_LEAD_MINUTES)),
        CONF_NOTIFICATION_URL: str(user_input.get(CONF_NOTIFICATION_URL) or DEFAULT_NOTIFICATION_URL).strip(),
    }


def _build_charge_alerts_schema(hass: HomeAssistant, current: dict[str, Any]) -> vol.Schema:
    notify_opts = _get_notify_services(hass)
    cur_notify = str(current.get(CONF_NOTIFY_SERVICE) or "").strip()
    if cur_notify and cur_notify not in notify_opts:
        notify_opts.append(cur_notify)

    notify_selector = (
        selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=notify_opts,
                mode=selector.SelectSelectorMode.DROPDOWN,
                custom_value=True,
            )
        )
        if notify_opts
        else selector.TextSelector()
    )

    return vol.Schema(
        {
            vol.Optional(CONF_NOTIFY_SERVICE, **_opt_suggested(current, CONF_NOTIFY_SERVICE)): notify_selector,
            vol.Optional(
                CONF_NOTIFICATION_URL,
                default=str(current.get(CONF_NOTIFICATION_URL) or DEFAULT_NOTIFICATION_URL),
            ): selector.TextSelector(),
            vol.Optional(
                CONF_LIVE_CHARGE_NOTIFY,
                default=bool(current.get(CONF_LIVE_CHARGE_NOTIFY, DEFAULT_LIVE_CHARGE_NOTIFY)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_LIVE_CLIMATE_NOTIFY,
                default=bool(current.get(CONF_LIVE_CLIMATE_NOTIFY, DEFAULT_LIVE_CLIMATE_NOTIFY)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_CHARGE_COMPLETE_NOTIFY,
                default=bool(current.get(CONF_CHARGE_COMPLETE_NOTIFY, DEFAULT_CHARGE_COMPLETE_NOTIFY)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_CHARGE_NOTIFY_TARGET_SOC,
                default=int(current.get(CONF_CHARGE_NOTIFY_TARGET_SOC, DEFAULT_CHARGE_NOTIFY_TARGET_SOC)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=50, max=100, step=5, unit_of_measurement="%", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_AC_POWER_DROP_ALERT,
                default=bool(current.get(CONF_AC_POWER_DROP_ALERT, DEFAULT_AC_POWER_DROP_ALERT)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_AC_POWER_DROP_PCT,
                default=int(current.get(CONF_AC_POWER_DROP_PCT, DEFAULT_AC_POWER_DROP_PCT)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=10, max=60, step=5, unit_of_measurement="%", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_DC_CORRIDOR_ALERT,
                default=bool(current.get(CONF_DC_CORRIDOR_ALERT, DEFAULT_DC_CORRIDOR_ALERT)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_DC_CORRIDOR_PCT,
                default=int(current.get(CONF_DC_CORRIDOR_PCT, DEFAULT_DC_CORRIDOR_PCT)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=10, max=50, step=5, unit_of_measurement="%", mode=selector.NumberSelectorMode.BOX)
            ),
        }
    )


def _extract_charge_alerts(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_NOTIFY_SERVICE: str(user_input.get(CONF_NOTIFY_SERVICE) or "").strip(),
        CONF_NOTIFICATION_URL: str(user_input.get(CONF_NOTIFICATION_URL) or DEFAULT_NOTIFICATION_URL).strip(),
        CONF_LIVE_CHARGE_NOTIFY: bool(user_input.get(CONF_LIVE_CHARGE_NOTIFY, DEFAULT_LIVE_CHARGE_NOTIFY)),
        CONF_LIVE_CLIMATE_NOTIFY: bool(user_input.get(CONF_LIVE_CLIMATE_NOTIFY, DEFAULT_LIVE_CLIMATE_NOTIFY)),
        CONF_CHARGE_COMPLETE_NOTIFY: bool(user_input.get(CONF_CHARGE_COMPLETE_NOTIFY, DEFAULT_CHARGE_COMPLETE_NOTIFY)),
        CONF_CHARGE_NOTIFY_TARGET_SOC: max(
            50,
            min(100, int(user_input.get(CONF_CHARGE_NOTIFY_TARGET_SOC, DEFAULT_CHARGE_NOTIFY_TARGET_SOC) or DEFAULT_CHARGE_NOTIFY_TARGET_SOC)),
        ),
        CONF_AC_POWER_DROP_ALERT: bool(user_input.get(CONF_AC_POWER_DROP_ALERT, DEFAULT_AC_POWER_DROP_ALERT)),
        CONF_AC_POWER_DROP_PCT: max(
            10,
            min(60, int(user_input.get(CONF_AC_POWER_DROP_PCT, DEFAULT_AC_POWER_DROP_PCT) or DEFAULT_AC_POWER_DROP_PCT)),
        ),
        CONF_DC_CORRIDOR_ALERT: bool(user_input.get(CONF_DC_CORRIDOR_ALERT, DEFAULT_DC_CORRIDOR_ALERT)),
        CONF_DC_CORRIDOR_PCT: max(
            10,
            min(50, int(user_input.get(CONF_DC_CORRIDOR_PCT, DEFAULT_DC_CORRIDOR_PCT) or DEFAULT_DC_CORRIDOR_PCT)),
        ),
    }


def _build_efficiency_schema(hass: HomeAssistant, current: dict[str, Any], vehicle_name: str = "") -> vol.Schema:
    lang = str(getattr(hass.config, "language", "de") or "de").lower().split("-")[0]
    cur_pid = str(current.get(CONF_VEHICLE_PROFILE) or "").strip().lower()
    if not cur_pid:
        cur_pid = suggest_profile_id(vehicle_name)
    prof = get_profile(cur_pid)
    opts = get_catalog_select_options(lang)

    eff_cur = dict(current)
    if prof:
        cu = current.get(CONF_REF_URBAN_KWH_100)
        cr = current.get(CONF_REF_RURAL_KWH_100)
        cm = current.get(CONF_REF_MOTORWAY_KWH_100)
        if (
            cu is not None and cr is not None and cm is not None
            and abs(float(cu) - float(prof.get("legacy_ref_urban", -1))) < 0.05
            and abs(float(cr) - float(prof.get("legacy_ref_rural", -1))) < 0.05
            and abs(float(cm) - float(prof.get("legacy_ref_motorway_130", -1))) < 0.05
        ):
            eff_cur[CONF_REF_URBAN_KWH_100] = prof["ref_urban"]
            eff_cur[CONF_REF_RURAL_KWH_100] = prof["ref_rural"]
            eff_cur[CONF_REF_MOTORWAY_KWH_100] = prof["ref_motorway_130"]

    return vol.Schema(
        {
            vol.Optional(CONF_VEHICLE_PROFILE, default=cur_pid or DEFAULT_VEHICLE_PROFILE): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=opts,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_VEHICLE_HAS_HEAT_PUMP,
                default=bool(
                    current.get(
                        CONF_VEHICLE_HAS_HEAT_PUMP,
                        prof["has_heat_pump"] if prof else DEFAULT_VEHICLE_HAS_HEAT_PUMP,
                    )
                ),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_REF_URBAN_KWH_100,
                default=float(
                    eff_cur.get(
                        CONF_REF_URBAN_KWH_100,
                        prof["ref_urban"] if prof else DEFAULT_REF_URBAN_KWH_100,
                    )
                ),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=9.0, max=30.0, step=0.1, unit_of_measurement="kWh/100km", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_REF_RURAL_KWH_100,
                default=float(
                    eff_cur.get(
                        CONF_REF_RURAL_KWH_100,
                        prof["ref_rural"] if prof else DEFAULT_REF_RURAL_KWH_100,
                    )
                ),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=10.0, max=32.0, step=0.1, unit_of_measurement="kWh/100km", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_REF_MOTORWAY_KWH_100,
                default=float(
                    eff_cur.get(
                        CONF_REF_MOTORWAY_KWH_100,
                        prof["ref_motorway_130"] if prof else DEFAULT_REF_MOTORWAY_KWH_100,
                    )
                ),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=14.0, max=40.0, step=0.1, unit_of_measurement="kWh/100km", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_WINTER_TIRE_PENALTY_PCT,
                default=float(current.get(CONF_WINTER_TIRE_PENALTY_PCT, DEFAULT_WINTER_TIRE_PENALTY_PCT)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0.0, max=15.0, step=0.5, unit_of_measurement="%", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_WINTER_TIRE_AUTO_CAL,
                default=bool(current.get(CONF_WINTER_TIRE_AUTO_CAL, DEFAULT_WINTER_TIRE_AUTO_CAL)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_SCORE_CALIBRATION,
                default=float(current.get(CONF_SCORE_CALIBRATION, DEFAULT_SCORE_CALIBRATION)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0.85, max=1.15, step=0.01, mode=selector.NumberSelectorMode.BOX)
            ),
        }
    )


def _extract_efficiency(user_input: dict[str, Any], prev_merged: dict[str, Any]) -> dict[str, Any]:
    pid = str(user_input.get(CONF_VEHICLE_PROFILE) or DEFAULT_VEHICLE_PROFILE).strip().lower()
    prev_pid = str(prev_merged.get(CONF_VEHICLE_PROFILE) or DEFAULT_VEHICLE_PROFILE).strip().lower()
    prof = get_profile(pid)

    # Auto-apply catalog specs when user picks a new catalog profile
    profile_changed = bool(prof and pid != prev_pid)
    if profile_changed and prof is not None:
        ref_u = prof["ref_urban"]
        ref_r = prof["ref_rural"]
        ref_m = prof["ref_motorway_130"]
        hp = prof["has_heat_pump"]
    else:
        ref_u = max(9.0, min(30.0, float(user_input.get(CONF_REF_URBAN_KWH_100, DEFAULT_REF_URBAN_KWH_100) or DEFAULT_REF_URBAN_KWH_100)))
        ref_r = max(10.0, min(32.0, float(user_input.get(CONF_REF_RURAL_KWH_100, DEFAULT_REF_RURAL_KWH_100) or DEFAULT_REF_RURAL_KWH_100)))
        ref_m = max(14.0, min(40.0, float(user_input.get(CONF_REF_MOTORWAY_KWH_100, DEFAULT_REF_MOTORWAY_KWH_100) or DEFAULT_REF_MOTORWAY_KWH_100)))
        hp = bool(user_input.get(CONF_VEHICLE_HAS_HEAT_PUMP, DEFAULT_VEHICLE_HAS_HEAT_PUMP))

    out: dict[str, Any] = {
        CONF_VEHICLE_PROFILE: pid,
        CONF_VEHICLE_HAS_HEAT_PUMP: hp,
        CONF_REF_URBAN_KWH_100: round(ref_u, 1),
        CONF_REF_RURAL_KWH_100: round(ref_r, 1),
        CONF_REF_MOTORWAY_KWH_100: round(ref_m, 1),
        CONF_WINTER_TIRE_PENALTY_PCT: max(
            0.0,
            min(15.0, float(user_input.get(CONF_WINTER_TIRE_PENALTY_PCT, DEFAULT_WINTER_TIRE_PENALTY_PCT) or 0.0)),
        ),
        CONF_WINTER_TIRE_AUTO_CAL: bool(user_input.get(CONF_WINTER_TIRE_AUTO_CAL, DEFAULT_WINTER_TIRE_AUTO_CAL)),
        CONF_SCORE_CALIBRATION: max(
            0.85,
            min(1.15, float(user_input.get(CONF_SCORE_CALIBRATION, DEFAULT_SCORE_CALIBRATION) or DEFAULT_SCORE_CALIBRATION)),
        ),
    }
    if profile_changed and prof is not None:
        out[CONF_BATTERY_CAPACITY] = prof["usable_kwh"]
        out[CONF_VEHICLE_WEIGHT_KG] = prof["weight_kg"]
        out[CONF_DC_BASE_AVG_KW] = prof["dc_avg_10_80_kw"]
    return out


class EvCockpitConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Guided Quick-Start Config Flow: 1) Vehicle, 2) Sensors, 3) Optional Modules."""

    VERSION = 1

    def __init__(self) -> None:
        self._base_data: dict[str, Any] = {}
        self._detected_sensors: dict[str, str] = {}
        self._chosen_sensors: dict[str, str] = {}
        self._extras_data: dict[str, Any] = _default_extras()
        self._pending_steps: list[str] = []

    async def _next_optional_step(self) -> config_entries.ConfigFlowResult:
        if self._pending_steps:
            nxt = self._pending_steps.pop(0)
            if nxt == "maps_gps":
                return await self.async_step_maps_gps()
            if nxt == "home_charging":
                return await self.async_step_home_charging()
            if nxt == "ice_co2":
                return await self.async_step_ice_co2()
            if nxt == "abrp_weather":
                return await self.async_step_abrp_weather()
            if nxt == "charge_alerts":
                return await self.async_step_charge_alerts()
            if nxt == "efficiency_profile":
                return await self.async_step_efficiency_profile()
        entry_data = {
            **self._base_data,
            **self._extras_data,
            CONF_SENSORS: self._chosen_sensors,
        }
        return self.async_create_entry(
            title=self._base_data[CONF_VEHICLE_NAME],
            data=entry_data,
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            device_id = user_input[CONF_VEHICLE_DEVICE_ID]
            await self.async_set_unique_id(f"vehicle_{device_id}")
            self._abort_if_unique_id_configured()

            dev_reg = dr.async_get(self.hass)
            device = dev_reg.async_get(device_id)
            default_name = (device.name_by_user or device.name) if device else "Mein E-Auto"
            name = (user_input.get(CONF_VEHICLE_NAME) or "").strip() or default_name

            self._base_data = {
                CONF_VEHICLE_DEVICE_ID: device_id,
                CONF_VEHICLE_NAME: name,
                CONF_BATTERY_CAPACITY: float(user_input.get(CONF_BATTERY_CAPACITY, DEFAULT_BATTERY_CAPACITY)),
                CONF_AVG_PRICE: float(user_input.get(CONF_AVG_PRICE, DEFAULT_AVG_PRICE)),
                CONF_MONTHLY_ABO: DEFAULT_MONTHLY_ABO,
                CONF_DYNAMIC_POLLING: DEFAULT_DYNAMIC_POLLING,
                CONF_DC_POLL_INTERVAL: DEFAULT_DC_POLL_INTERVAL,
                CONF_AC_POLL_INTERVAL: DEFAULT_AC_POLL_INTERVAL,
                CONF_DRIVING_POLLING: DEFAULT_DRIVING_POLLING,
                CONF_DRIVING_POLL_INTERVAL: DEFAULT_DRIVING_POLL_INTERVAL,
            }
            self._detected_sensors = discover_vehicle_entities(self.hass, device_id)
            return await self.async_step_sensors()

        cur_sym = get_currency_symbol(self.hass.config.currency)
        schema = vol.Schema(
            {
                vol.Required(CONF_VEHICLE_DEVICE_ID): selector.DeviceSelector(),
                vol.Optional(CONF_VEHICLE_NAME, default=""): selector.TextSelector(),
                vol.Optional(
                    CONF_BATTERY_CAPACITY, default=DEFAULT_BATTERY_CAPACITY
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=10, max=250, step=0.5, unit_of_measurement="kWh", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_AVG_PRICE, default=DEFAULT_AVG_PRICE
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=2, step=0.01, unit_of_measurement=f"{cur_sym}/kWh", mode=selector.NumberSelectorMode.BOX)
                ),
            }
        )

        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._chosen_sensors = _extract_sensors(user_input)
            return await self.async_step_features()

        lang = (self.hass.config.language or "de").lower()
        detected_str, auto_str, missing_str = build_discovery_summary(
            self._detected_sensors, lang=lang, hass=self.hass
        )

        return self.async_show_form(
            step_id="sensors",
            data_schema=_build_sensor_schema(self._detected_sensors),
            description_placeholders={
                "vehicle_name": self._base_data.get(CONF_VEHICLE_NAME, "Vehicle"),
                "detected_count": str(len(self._detected_sensors)),
                "total_count": str(len(SENSOR_KEYS)),
                "detected_summary": detected_str,
                "auto_summary": auto_str,
                "missing_summary": missing_str,
                "rescan_banner": "",
            },
        )

    async def async_step_features(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            queue: list[str] = []
            if user_input.get(CONF_SETUP_MAPS_GPS):
                queue.append("maps_gps")
            if user_input.get(CONF_SETUP_HOME_CHARGING):
                queue.append("home_charging")
            if user_input.get(CONF_SETUP_ICE_CO2):
                queue.append("ice_co2")
            if user_input.get(CONF_SETUP_ABRP_WEATHER):
                queue.append("abrp_weather")
            if user_input.get(CONF_SETUP_CHARGE_ALERTS):
                queue.append("charge_alerts")
            if user_input.get(CONF_SETUP_EFFICIENCY):
                queue.append("efficiency_profile")
            self._pending_steps = queue
            return await self._next_optional_step()

        schema = vol.Schema(
            {
                vol.Optional(CONF_SETUP_MAPS_GPS, default=False): selector.BooleanSelector(),
                vol.Optional(CONF_SETUP_HOME_CHARGING, default=False): selector.BooleanSelector(),
                vol.Optional(CONF_SETUP_ICE_CO2, default=False): selector.BooleanSelector(),
                vol.Optional(CONF_SETUP_ABRP_WEATHER, default=False): selector.BooleanSelector(),
                vol.Optional(CONF_SETUP_CHARGE_ALERTS, default=False): selector.BooleanSelector(),
                vol.Optional(CONF_SETUP_EFFICIENCY, default=False): selector.BooleanSelector(),
            }
        )
        return self.async_show_form(
            step_id="features",
            data_schema=schema,
            description_placeholders={
                "vehicle_name": self._base_data.get(CONF_VEHICLE_NAME, "Vehicle"),
            },
        )

    async def async_step_maps_gps(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._extras_data.update(_extract_maps_gps(user_input))
            return await self._next_optional_step()
        return self.async_show_form(
            step_id="maps_gps",
            data_schema=_build_maps_gps_schema(self._extras_data),
            description_placeholders={
                "vehicle_name": self._base_data.get(CONF_VEHICLE_NAME, "Vehicle"),
                "carto_url": "https://carto.com/basemaps/apikey/",
                "here_url": "https://platform.here.com",
            },
        )

    async def async_step_home_charging(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._extras_data.update(_extract_home_charging(user_input))
            return await self._next_optional_step()
        return self.async_show_form(
            step_id="home_charging",
            data_schema=_build_home_charging_schema(self.hass, self._extras_data),
            description_placeholders={
                "vehicle_name": self._base_data.get(CONF_VEHICLE_NAME, "Vehicle"),
            },
        )

    async def async_step_ice_co2(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._extras_data.update(_extract_ice_co2(user_input))
            return await self._next_optional_step()
        return self.async_show_form(
            step_id="ice_co2",
            data_schema=_build_ice_co2_schema(self.hass, self._extras_data),
            description_placeholders={
                "vehicle_name": self._base_data.get(CONF_VEHICLE_NAME, "Vehicle"),
            },
        )

    async def async_step_abrp_weather(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._extras_data.update(_extract_abrp_weather(user_input))
            return await self._next_optional_step()
        return self.async_show_form(
            step_id="abrp_weather",
            data_schema=_build_abrp_weather_schema(self.hass, self._extras_data),
            description_placeholders={
                "vehicle_name": self._base_data.get(CONF_VEHICLE_NAME, "Vehicle"),
            },
        )

    async def async_step_charge_alerts(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._extras_data.update(_extract_charge_alerts(user_input))
            return await self._next_optional_step()
        return self.async_show_form(
            step_id="charge_alerts",
            data_schema=_build_charge_alerts_schema(self.hass, self._extras_data),
            description_placeholders={
                "vehicle_name": self._base_data.get(CONF_VEHICLE_NAME, "Vehicle"),
            },
        )

    async def async_step_efficiency_profile(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        vname = self._base_data.get(CONF_VEHICLE_NAME, "Vehicle")
        if user_input is not None:
            upd = _extract_efficiency(user_input, self._extras_data)
            if CONF_BATTERY_CAPACITY in upd:
                self._base_data[CONF_BATTERY_CAPACITY] = upd.pop(CONF_BATTERY_CAPACITY)
            self._extras_data.update(upd)
            return await self._next_optional_step()
        return self.async_show_form(
            step_id="efficiency_profile",
            data_schema=_build_efficiency_schema(self.hass, self._extras_data, vname),
            description_placeholders={"vehicle_name": vname},
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return EvCockpitOptionsFlow()


class EvCockpitOptionsFlow(config_entries.OptionsFlow):
    """Clean Menu-based Options Flow: jump straight to any category without scrolling 40 fields."""

    def __init__(self) -> None:
        self._rescan_sensors: dict[str, str] | None = None
        self._rescan_banner: str = ""

    def _merged(self) -> dict[str, Any]:
        return {**self.config_entry.data, **self.config_entry.options}

    def _save_partial(self, updates: dict[str, Any]) -> config_entries.ConfigFlowResult:
        merged = {**self._merged(), **updates}
        return self.async_create_entry(title="", data=merged)

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        self._rescan_sensors = None
        self._rescan_banner = ""
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "vehicle",
                "sensors",
                "rescan_sensors",
                "maps_gps",
                "home_charging",
                "ice_co2",
                "abrp_weather",
                "charge_alerts",
                "efficiency_profile",
                "friends_community",
            ],
            description_placeholders={
                "vehicle_name": self._merged().get(CONF_VEHICLE_NAME, self.config_entry.title),
            },
        )

    async def async_step_vehicle(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        if user_input is not None:
            return self._save_partial(
                {
                    CONF_VEHICLE_NAME: (user_input.get(CONF_VEHICLE_NAME) or "").strip()
                    or merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
                    CONF_BATTERY_CAPACITY: float(user_input.get(CONF_BATTERY_CAPACITY, DEFAULT_BATTERY_CAPACITY)),
                    CONF_AVG_PRICE: float(user_input.get(CONF_AVG_PRICE, DEFAULT_AVG_PRICE)),
                    CONF_MONTHLY_ABO: float(user_input.get(CONF_MONTHLY_ABO, DEFAULT_MONTHLY_ABO)),
                    CONF_DYNAMIC_POLLING: bool(user_input.get(CONF_DYNAMIC_POLLING, DEFAULT_DYNAMIC_POLLING)),
                    CONF_DC_POLL_INTERVAL: int(user_input.get(CONF_DC_POLL_INTERVAL, DEFAULT_DC_POLL_INTERVAL)),
                    CONF_AC_POLL_INTERVAL: int(user_input.get(CONF_AC_POLL_INTERVAL, DEFAULT_AC_POLL_INTERVAL)),
                    CONF_DRIVING_POLLING: bool(user_input.get(CONF_DRIVING_POLLING, DEFAULT_DRIVING_POLLING)),
                    CONF_DRIVING_POLL_INTERVAL: int(user_input.get(CONF_DRIVING_POLL_INTERVAL, DEFAULT_DRIVING_POLL_INTERVAL)),
                }
            )

        cur_sym = get_currency_symbol(self.hass.config.currency)
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_VEHICLE_NAME,
                    default=merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
                ): selector.TextSelector(),
                vol.Optional(
                    CONF_BATTERY_CAPACITY,
                    default=merged.get(CONF_BATTERY_CAPACITY, DEFAULT_BATTERY_CAPACITY),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=10, max=250, step=0.5, unit_of_measurement="kWh", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_AVG_PRICE,
                    default=merged.get(CONF_AVG_PRICE, DEFAULT_AVG_PRICE),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=2, step=0.01, unit_of_measurement=f"{cur_sym}/kWh", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_MONTHLY_ABO,
                    default=merged.get(CONF_MONTHLY_ABO, DEFAULT_MONTHLY_ABO),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=200, step=0.5, unit_of_measurement=f"{cur_sym}/mo", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_DYNAMIC_POLLING,
                    default=merged.get(CONF_DYNAMIC_POLLING, DEFAULT_DYNAMIC_POLLING),
                ): selector.BooleanSelector(),
                vol.Optional(
                    CONF_DC_POLL_INTERVAL,
                    default=merged.get(CONF_DC_POLL_INTERVAL, DEFAULT_DC_POLL_INTERVAL),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=15, max=120, step=5, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_AC_POLL_INTERVAL,
                    default=merged.get(CONF_AC_POLL_INTERVAL, DEFAULT_AC_POLL_INTERVAL),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=60, max=900, step=30, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_DRIVING_POLLING,
                    default=merged.get(CONF_DRIVING_POLLING, DEFAULT_DRIVING_POLLING),
                ): selector.BooleanSelector(),
                vol.Optional(
                    CONF_DRIVING_POLL_INTERVAL,
                    default=merged.get(CONF_DRIVING_POLL_INTERVAL, DEFAULT_DRIVING_POLL_INTERVAL),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=60, max=900, step=30, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
                ),
            }
        )
        return self.async_show_form(
            step_id="vehicle",
            data_schema=schema,
            description_placeholders={
                "vehicle_name": merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
            },
        )

    async def async_step_rescan_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        device_id = merged.get(CONF_VEHICLE_DEVICE_ID, "")
        old_sensors = dict(merged.get(CONF_SENSORS) or {})
        detected = discover_vehicle_entities(self.hass, device_id) if device_id else {}

        new_map = dict(old_sensors)
        added_cnt = 0
        for k, v in detected.items():
            if not v:
                continue
            if not new_map.get(k):
                new_map[k] = v
                added_cnt += 1
            elif new_map[k] != v:
                st = self.hass.states.get(new_map[k])
                if st is None or str(st.state or "").lower() in ("unavailable", "unknown"):
                    new_map[k] = v
                    added_cnt += 1

        self._rescan_sensors = new_map
        lang = (self.hass.config.language or "de").lower().split("-")[0]
        if lang == "de":
            self._rescan_banner = (
                f"**Neu-Erkennung abgeschlossen:** {len(detected)} Sensoren am Fahrzeug gefunden"
                + (f" (**{added_cnt} neu ergänzt**)." if added_cnt else " (alle bereits zugeordnet).")
                + " Klicke unten auf **Absenden**, um zu speichern.\n\n"
            )
        elif lang == "fr":
            self._rescan_banner = (
                f"**Détection terminée :** {len(detected)} capteurs trouvés"
                + (f" (**{added_cnt} nouveaux ajoutés**)." if added_cnt else " (déjà tous assignés).")
                + "\n\n"
            )
        elif lang == "es":
            self._rescan_banner = (
                f"**Detección completada:** {len(detected)} sensores encontrados"
                + (f" (**{added_cnt} nuevos añadidos**)." if added_cnt else " (todos ya asignados).")
                + "\n\n"
            )
        elif lang == "pt":
            self._rescan_banner = (
                f"**Deteção concluída:** {len(detected)} sensores encontrados"
                + (f" (**{added_cnt} novos adicionados**)." if added_cnt else " (todos já associados).")
                + "\n\n"
            )
        else:
            self._rescan_banner = (
                f"**Re-scan complete:** {len(detected)} vehicle sensors detected"
                + (f" (**{added_cnt} newly added**)." if added_cnt else " (all already mapped).")
                + " Click **Submit** below to save.\n\n"
            )
        return await self.async_step_sensors()

    async def async_step_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        if user_input is not None:
            chosen = _extract_sensors(user_input)
            self._rescan_sensors = None
            self._rescan_banner = ""
            return self._save_partial({CONF_SENSORS: chosen})

        current_sensors = (
            dict(self._rescan_sensors)
            if self._rescan_sensors is not None
            else dict(merged.get(CONF_SENSORS) or {})
        )
        lang = (self.hass.config.language or "de").lower()
        detected_str, auto_str, missing_str = build_discovery_summary(
            current_sensors, lang=lang, hass=self.hass
        )
        return self.async_show_form(
            step_id="sensors",
            data_schema=_build_sensor_schema(current_sensors),
            description_placeholders={
                "vehicle_name": merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
                "detected_count": str(len(current_sensors)),
                "total_count": str(len(SENSOR_KEYS)),
                "detected_summary": detected_str,
                "auto_summary": auto_str,
                "missing_summary": missing_str,
                "rescan_banner": self._rescan_banner,
            },
        )

    async def async_step_maps_gps(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        if user_input is not None:
            return self._save_partial(_extract_maps_gps(user_input))
        return self.async_show_form(
            step_id="maps_gps",
            data_schema=_build_maps_gps_schema(merged),
            description_placeholders={
                "vehicle_name": merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
                "carto_url": "https://carto.com/basemaps/apikey/",
                "here_url": "https://platform.here.com",
            },
        )

    async def async_step_home_charging(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        if user_input is not None:
            return self._save_partial(_extract_home_charging(user_input))
        return self.async_show_form(
            step_id="home_charging",
            data_schema=_build_home_charging_schema(self.hass, merged),
            description_placeholders={
                "vehicle_name": merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
            },
        )

    async def async_step_ice_co2(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        if user_input is not None:
            return self._save_partial(_extract_ice_co2(user_input))
        return self.async_show_form(
            step_id="ice_co2",
            data_schema=_build_ice_co2_schema(self.hass, merged),
            description_placeholders={
                "vehicle_name": merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
            },
        )

    async def async_step_abrp_weather(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        if user_input is not None:
            return self._save_partial(_extract_abrp_weather(user_input))
        return self.async_show_form(
            step_id="abrp_weather",
            data_schema=_build_abrp_weather_schema(self.hass, merged),
            description_placeholders={
                "vehicle_name": merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
            },
        )

    async def async_step_charge_alerts(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        if user_input is not None:
            return self._save_partial(_extract_charge_alerts(user_input))
        return self.async_show_form(
            step_id="charge_alerts",
            data_schema=_build_charge_alerts_schema(self.hass, merged),
            description_placeholders={
                "vehicle_name": merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
            },
        )

    async def async_step_efficiency_profile(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        vname = merged.get(CONF_VEHICLE_NAME, self.config_entry.title)
        if user_input is not None:
            return self._save_partial(_extract_efficiency(user_input, merged))
        return self.async_show_form(
            step_id="efficiency_profile",
            data_schema=_build_efficiency_schema(self.hass, merged, vname),
            description_placeholders={"vehicle_name": vname},
        )

    async def async_step_friends_community(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        vname = merged.get(CONF_VEHICLE_NAME, self.config_entry.title)
        if user_input is not None:
            return self._save_partial(
                {
                    CONF_FRIENDS_ENABLED: bool(user_input.get(CONF_FRIENDS_ENABLED, DEFAULT_FRIENDS_ENABLED)),
                    CONF_FRIEND_NICKNAME: str(user_input.get(CONF_FRIEND_NICKNAME) or "").strip()[:32],
                    CONF_FRIEND_VEHICLE_LABEL: str(user_input.get(CONF_FRIEND_VEHICLE_LABEL) or "").strip()[:48],
                    CONF_FRIEND_SHARE_SECRET: str(user_input.get(CONF_FRIEND_SHARE_SECRET) or "").strip()[:120],
                    CONF_FRIEND_WEBHOOK_URLS: str(user_input.get(CONF_FRIEND_WEBHOOK_URLS) or "").strip(),
                    CONF_FRIEND_MQTT_ENABLED: bool(
                        user_input.get(CONF_FRIEND_MQTT_ENABLED, DEFAULT_FRIEND_MQTT_ENABLED)
                    ),
                    CONF_FRIEND_MQTT_TOPIC: (
                        str(user_input.get(CONF_FRIEND_MQTT_TOPIC) or DEFAULT_FRIEND_MQTT_TOPIC).strip().strip("/")
                        or DEFAULT_FRIEND_MQTT_TOPIC
                    ),
                }
            )

        mgr = self.hass.data.get(DOMAIN, {}).get("managers", {}).get(self.config_entry.entry_id)
        webhook_path = "/api/webhook/<ev_cockpit_friend_...>"
        if mgr is not None:
            _, wid, _ = mgr.storage.ensure_friend_identity()
            if wid:
                webhook_path = f"/api/webhook/{wid}"

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_FRIENDS_ENABLED,
                    default=bool(merged.get(CONF_FRIENDS_ENABLED, DEFAULT_FRIENDS_ENABLED)),
                ): selector.BooleanSelector(),
                vol.Optional(
                    CONF_FRIEND_NICKNAME,
                    default=str(merged.get(CONF_FRIEND_NICKNAME) or ""),
                ): selector.TextSelector(),
                vol.Optional(
                    CONF_FRIEND_VEHICLE_LABEL,
                    default=str(merged.get(CONF_FRIEND_VEHICLE_LABEL) or ""),
                ): selector.TextSelector(),
                vol.Optional(
                    CONF_FRIEND_SHARE_SECRET,
                    default=str(merged.get(CONF_FRIEND_SHARE_SECRET) or ""),
                ): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
                vol.Optional(
                    CONF_FRIEND_WEBHOOK_URLS,
                    default=str(merged.get(CONF_FRIEND_WEBHOOK_URLS) or ""),
                ): selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
                vol.Optional(
                    CONF_FRIEND_MQTT_ENABLED,
                    default=bool(merged.get(CONF_FRIEND_MQTT_ENABLED, DEFAULT_FRIEND_MQTT_ENABLED)),
                ): selector.BooleanSelector(),
                vol.Optional(
                    CONF_FRIEND_MQTT_TOPIC,
                    default=str(merged.get(CONF_FRIEND_MQTT_TOPIC) or DEFAULT_FRIEND_MQTT_TOPIC),
                ): selector.TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="friends_community",
            data_schema=schema,
            description_placeholders={
                "vehicle_name": vname,
                "webhook_path": webhook_path,
            },
        )
