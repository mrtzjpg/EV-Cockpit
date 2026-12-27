"""Guided Config Flow & Menu-based Options Flow for EV Cockpit."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.core import HomeAssistant
from homeassistant.helpers import selector

from .const import (
    CONF_ABRP_API_KEY,
    CONF_ABRP_ENABLED,
    CONF_ABRP_INTERVAL,
    CONF_ABRP_TOKEN,
    CONF_AC_CHARGING_LOSS_PCT,
    CONF_BATTERY_CAPACITY,
    CONF_CARTO_API_KEY,
    CONF_CLIMATE_LEAD_MINUTES,
    CONF_DC_BASE_AVG_KW,
    CONF_DC_CHARGING_LOSS_PCT,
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
    CONF_LOW_BATTERY_GUARD,
    CONF_LOW_BATTERY_GUARD_SOC,
    CONF_HERE_MONTHLY_LIMIT,
    CONF_HOME_GREEN_ELECTRICITY,
    CONF_HOME_SMART_CHARGE,
    CONF_HOME_SOLAR_SHARE_ENTITY,
    CONF_HOME_TARIFF_ENTITY,
    CONF_HOME_TARIFF_SURCHARGE,
    CONF_HOME_WALLBOX_CONNECTED_ENTITY,
    CONF_HOME_WALLBOX_DEVICE_ID,
    CONF_HOME_WALLBOX_ENERGY_ENTITY,
    CONF_HOME_WALLBOX_POWER_ENTITY,
    CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY,
    CONF_HOME_WALLBOX_STATUS_ENTITY,
    CONF_HOME_WALLBOX_TRUST_PLUG,
    CONF_HOME_ZONE_ENTITY,
    CONF_ICE_CO2_INTENSITY_ENTITY,
    CONF_ICE_COMPARISON_ENABLED,
    CONF_ICE_CONSUMPTION,
    CONF_ICE_COUNTRY_CODE,
    CONF_ICE_FUEL_PRICE_ENTITY,
    CONF_ICE_FUEL_PRICE_FALLBACK,
    CONF_ICE_FUEL_TYPE,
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
    CONF_WINDOW_RAIN_ALERT,
    CONF_CHARGE_LIMIT_DEBOUNCE_SEC,
    CONF_WRAPPED_NOTIFY,
    CONF_OSRM_MAP_MATCHING,
    CONF_PHONE_BT_SENSORS,
    CONF_PHONE_TRACKERS,
    CONF_SHOW_CO2_SAVINGS,
    CONF_SHOW_ENERGY_EQUIVALENT,
    CONF_SUB_ODOMETER_ENABLED,
    CONF_VEHICLE_BT_MATCH,
    CONF_REF_MOTORWAY_KWH_100,
    CONF_REF_RURAL_KWH_100,
    CONF_REF_URBAN_KWH_100,
    CONF_SCORE_CALIBRATION,
    CONF_VEHICLE_HAS_HEAT_PUMP,
    CONF_VEHICLE_PROFILE,
    CONF_WINTER_TIRE_AUTO_CAL,
    CONF_WINTER_TIRE_PENALTY_PCT,
    CONF_VEHICLE_WEIGHT_KG,
    CONF_WEATHER_ENTITY,
    DEFAULT_ABRP_API_KEY,
    DEFAULT_ABRP_ENABLED,
    DEFAULT_ABRP_INTERVAL,
    DEFAULT_AC_CHARGING_LOSS_PCT,
    DEFAULT_CARTO_API_KEY,
    DEFAULT_CLIMATE_LEAD_MINUTES,
    DEFAULT_DC_BASE_AVG_KW,
    DEFAULT_DC_CHARGING_LOSS_PCT,
    DEFAULT_EVCC_DEVICE_ID,
    DEFAULT_EVCC_VEHICLE_MATCH,
    DEFAULT_EVENING_PROMPT_ENABLED,
    DEFAULT_EVENING_PROMPT_TIME,
    DEFAULT_FROST_THRESHOLD,
    DEFAULT_LOW_BATTERY_GUARD,
    DEFAULT_LOW_BATTERY_GUARD_SOC,
    DEFAULT_HERE_API_KEY,
    DEFAULT_HERE_MONTHLY_LIMIT,
    DEFAULT_HOME_GREEN_ELECTRICITY,
    DEFAULT_HOME_SMART_CHARGE,
    DEFAULT_HOME_SOLAR_SHARE_ENTITY,
    DEFAULT_HOME_TARIFF_ENTITY,
    DEFAULT_HOME_TARIFF_SURCHARGE,
    DEFAULT_HOME_WALLBOX_CONNECTED_ENTITY,
    DEFAULT_HOME_WALLBOX_DEVICE_ID,
    DEFAULT_HOME_WALLBOX_ENERGY_ENTITY,
    DEFAULT_HOME_WALLBOX_POWER_ENTITY,
    DEFAULT_HOME_WALLBOX_SESSION_ENERGY_ENTITY,
    DEFAULT_HOME_WALLBOX_STATUS_ENTITY,
    DEFAULT_HOME_WALLBOX_TRUST_PLUG,
    DEFAULT_HOME_ZONE_ENTITY,
    DEFAULT_ICE_CO2_INTENSITY_ENTITY,
    DEFAULT_ICE_COMPARISON_ENABLED,
    DEFAULT_ICE_CONSUMPTION,
    DEFAULT_ICE_COUNTRY_CODE,
    DEFAULT_ICE_FUEL_PRICE_ENTITY,
    DEFAULT_ICE_FUEL_TYPE,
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
    DEFAULT_WINDOW_RAIN_ALERT,
    DEFAULT_CHARGE_LIMIT_DEBOUNCE_SEC,
    DEFAULT_WRAPPED_NOTIFY,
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
    SENSOR_KEYS,
    SENSOR_META,
    get_currency_symbol,
)
from .ev_catalog import get_catalog_select_options, get_profile, suggest_profile_id
from .logic.ice_math import (
    default_fuel_price_per_liter,
    fuel_price_from_display,
    fuel_price_to_display,
)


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
        CONF_LOW_BATTERY_GUARD: DEFAULT_LOW_BATTERY_GUARD,
    CONF_LOW_BATTERY_GUARD_SOC: DEFAULT_LOW_BATTERY_GUARD_SOC,
    CONF_AC_CHARGING_LOSS_PCT: DEFAULT_AC_CHARGING_LOSS_PCT,
    CONF_DC_CHARGING_LOSS_PCT: DEFAULT_DC_CHARGING_LOSS_PCT,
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
        CONF_UNLOCKED_ALERT: DEFAULT_UNLOCKED_ALERT,
        CONF_UNLOCKED_ALERT_MINUTES: DEFAULT_UNLOCKED_ALERT_MINUTES,
        CONF_WINDOW_RAIN_ALERT: DEFAULT_WINDOW_RAIN_ALERT,
        CONF_CHARGE_LIMIT_DEBOUNCE_SEC: DEFAULT_CHARGE_LIMIT_DEBOUNCE_SEC,
        CONF_WRAPPED_NOTIFY: DEFAULT_WRAPPED_NOTIFY,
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
        CONF_HOME_WALLBOX_DEVICE_ID: DEFAULT_HOME_WALLBOX_DEVICE_ID,
        CONF_HOME_WALLBOX_POWER_ENTITY: DEFAULT_HOME_WALLBOX_POWER_ENTITY,
        CONF_HOME_WALLBOX_ENERGY_ENTITY: DEFAULT_HOME_WALLBOX_ENERGY_ENTITY,
        CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY: DEFAULT_HOME_WALLBOX_SESSION_ENERGY_ENTITY,
        CONF_HOME_WALLBOX_STATUS_ENTITY: DEFAULT_HOME_WALLBOX_STATUS_ENTITY,
        CONF_HOME_WALLBOX_CONNECTED_ENTITY: DEFAULT_HOME_WALLBOX_CONNECTED_ENTITY,
        CONF_HOME_WALLBOX_TRUST_PLUG: DEFAULT_HOME_WALLBOX_TRUST_PLUG,
        CONF_HOME_SOLAR_SHARE_ENTITY: DEFAULT_HOME_SOLAR_SHARE_ENTITY,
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
            vol.Optional(CONF_HOME_WALLBOX_DEVICE_ID, **_opt_suggested(current, CONF_HOME_WALLBOX_DEVICE_ID)): selector.DeviceSelector(),
            vol.Optional(CONF_HOME_WALLBOX_POWER_ENTITY, **_opt_suggested(current, CONF_HOME_WALLBOX_POWER_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"])
            ),
            vol.Optional(CONF_HOME_WALLBOX_ENERGY_ENTITY, **_opt_suggested(current, CONF_HOME_WALLBOX_ENERGY_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"])
            ),
            vol.Optional(CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY, **_opt_suggested(current, CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"])
            ),
            vol.Optional(CONF_HOME_WALLBOX_STATUS_ENTITY, **_opt_suggested(current, CONF_HOME_WALLBOX_STATUS_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor", "binary_sensor"])
            ),
            vol.Optional(CONF_HOME_WALLBOX_CONNECTED_ENTITY, **_opt_suggested(current, CONF_HOME_WALLBOX_CONNECTED_ENTITY)): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["binary_sensor", "sensor"])
            ),
            vol.Optional(
                CONF_HOME_WALLBOX_TRUST_PLUG,
                default=bool(current.get(CONF_HOME_WALLBOX_TRUST_PLUG, DEFAULT_HOME_WALLBOX_TRUST_PLUG)),
            ): selector.BooleanSelector(),
            vol.Optional(CONF_HOME_SOLAR_SHARE_ENTITY, **_opt_suggested(current, CONF_HOME_SOLAR_SHARE_ENTITY)): selector.EntitySelector(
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
        CONF_HOME_WALLBOX_DEVICE_ID: str(user_input.get(CONF_HOME_WALLBOX_DEVICE_ID) or DEFAULT_HOME_WALLBOX_DEVICE_ID).strip(),
        CONF_HOME_WALLBOX_POWER_ENTITY: str(user_input.get(CONF_HOME_WALLBOX_POWER_ENTITY) or DEFAULT_HOME_WALLBOX_POWER_ENTITY).strip(),
        CONF_HOME_WALLBOX_ENERGY_ENTITY: str(user_input.get(CONF_HOME_WALLBOX_ENERGY_ENTITY) or DEFAULT_HOME_WALLBOX_ENERGY_ENTITY).strip(),
        CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY: str(user_input.get(CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY) or DEFAULT_HOME_WALLBOX_SESSION_ENERGY_ENTITY).strip(),
        CONF_HOME_WALLBOX_STATUS_ENTITY: str(user_input.get(CONF_HOME_WALLBOX_STATUS_ENTITY) or DEFAULT_HOME_WALLBOX_STATUS_ENTITY).strip(),
        CONF_HOME_WALLBOX_CONNECTED_ENTITY: str(user_input.get(CONF_HOME_WALLBOX_CONNECTED_ENTITY) or DEFAULT_HOME_WALLBOX_CONNECTED_ENTITY).strip(),
        CONF_HOME_WALLBOX_TRUST_PLUG: bool(user_input.get(CONF_HOME_WALLBOX_TRUST_PLUG, DEFAULT_HOME_WALLBOX_TRUST_PLUG)),
        CONF_HOME_SOLAR_SHARE_ENTITY: str(user_input.get(CONF_HOME_SOLAR_SHARE_ENTITY) or DEFAULT_HOME_SOLAR_SHARE_ENTITY).strip(),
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
    is_imp = str(hass.config.units.length_unit or "").strip().lower() in ("mi", "mile", "miles")
    raw_fb = current.get(CONF_ICE_FUEL_PRICE_FALLBACK)
    base_per_liter = (
        float(raw_fb)
        if raw_fb not in (None, "")
        else default_fuel_price_per_liter(hass.config.currency, is_imp)
    )
    fb_default = fuel_price_to_display(base_per_liter, is_imp)
    fb_unit = f"{cur_sym}/gal" if is_imp else f"{cur_sym}/L"
    fb_min, fb_max = (1.0, 20.0) if is_imp else (0.3, 6.0)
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
                default=fb_default,
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=fb_min, max=fb_max, step=0.01, unit_of_measurement=fb_unit, mode=selector.NumberSelectorMode.BOX)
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


def _extract_ice_co2(
    user_input: dict[str, Any],
    *,
    is_imperial: bool = False,
    currency_code: str = "EUR",
) -> dict[str, Any]:
    raw_fb = user_input.get(CONF_ICE_FUEL_PRICE_FALLBACK)
    fb_per_liter = (
        fuel_price_from_display(float(raw_fb), is_imperial)
        if raw_fb not in (None, "")
        else default_fuel_price_per_liter(currency_code, is_imperial)
    )
    return {
        CONF_ICE_COMPARISON_ENABLED: bool(user_input.get(CONF_ICE_COMPARISON_ENABLED, DEFAULT_ICE_COMPARISON_ENABLED)),
        CONF_SHOW_CO2_SAVINGS: bool(user_input.get(CONF_SHOW_CO2_SAVINGS, DEFAULT_SHOW_CO2_SAVINGS)),
        CONF_SHOW_ENERGY_EQUIVALENT: bool(user_input.get(CONF_SHOW_ENERGY_EQUIVALENT, DEFAULT_SHOW_ENERGY_EQUIVALENT)),
        CONF_ICE_FUEL_TYPE: str(user_input.get(CONF_ICE_FUEL_TYPE) or DEFAULT_ICE_FUEL_TYPE).strip().lower(),
        CONF_ICE_CONSUMPTION: float(user_input.get(CONF_ICE_CONSUMPTION, DEFAULT_ICE_CONSUMPTION)),
        CONF_ICE_FUEL_PRICE_ENTITY: str(user_input.get(CONF_ICE_FUEL_PRICE_ENTITY) or DEFAULT_ICE_FUEL_PRICE_ENTITY).strip(),
        CONF_ICE_FUEL_PRICE_FALLBACK: fb_per_liter,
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

    is_f = str(hass.config.units.temperature_unit or "Â°C").endswith("F")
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
                    unit_of_measurement=str(hass.config.units.temperature_unit or "Â°C"),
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
                CONF_LOW_BATTERY_GUARD,
                default=bool(current.get(CONF_LOW_BATTERY_GUARD, DEFAULT_LOW_BATTERY_GUARD)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_LOW_BATTERY_GUARD_SOC,
                default=int(current.get(CONF_LOW_BATTERY_GUARD_SOC, DEFAULT_LOW_BATTERY_GUARD_SOC)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=25, step=1, unit_of_measurement="%", mode=selector.NumberSelectorMode.BOX)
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
        CONF_LOW_BATTERY_GUARD: bool(user_input.get(CONF_LOW_BATTERY_GUARD, DEFAULT_LOW_BATTERY_GUARD)),
        CONF_LOW_BATTERY_GUARD_SOC: int(user_input.get(CONF_LOW_BATTERY_GUARD_SOC, DEFAULT_LOW_BATTERY_GUARD_SOC)),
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
            vol.Optional(
                CONF_UNLOCKED_ALERT,
                default=bool(current.get(CONF_UNLOCKED_ALERT, DEFAULT_UNLOCKED_ALERT)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_UNLOCKED_ALERT_MINUTES,
                default=int(current.get(CONF_UNLOCKED_ALERT_MINUTES, DEFAULT_UNLOCKED_ALERT_MINUTES)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=60, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_WINDOW_RAIN_ALERT,
                default=bool(current.get(CONF_WINDOW_RAIN_ALERT, DEFAULT_WINDOW_RAIN_ALERT)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_CHARGE_LIMIT_DEBOUNCE_SEC,
                default=int(current.get(CONF_CHARGE_LIMIT_DEBOUNCE_SEC, DEFAULT_CHARGE_LIMIT_DEBOUNCE_SEC)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=15, step=1, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Optional(
                CONF_WRAPPED_NOTIFY,
                default=bool(current.get(CONF_WRAPPED_NOTIFY, DEFAULT_WRAPPED_NOTIFY)),
            ): selector.BooleanSelector(),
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
        CONF_UNLOCKED_ALERT: bool(user_input.get(CONF_UNLOCKED_ALERT, DEFAULT_UNLOCKED_ALERT)),
        CONF_UNLOCKED_ALERT_MINUTES: max(
            1,
            min(60, int(user_input.get(CONF_UNLOCKED_ALERT_MINUTES, DEFAULT_UNLOCKED_ALERT_MINUTES) or DEFAULT_UNLOCKED_ALERT_MINUTES)),
        ),
        CONF_WINDOW_RAIN_ALERT: bool(user_input.get(CONF_WINDOW_RAIN_ALERT, DEFAULT_WINDOW_RAIN_ALERT)),
        CONF_CHARGE_LIMIT_DEBOUNCE_SEC: max(
            0, min(15, int(user_input.get(CONF_CHARGE_LIMIT_DEBOUNCE_SEC, DEFAULT_CHARGE_LIMIT_DEBOUNCE_SEC)))
        ),
        CONF_WRAPPED_NOTIFY: bool(user_input.get(CONF_WRAPPED_NOTIFY, DEFAULT_WRAPPED_NOTIFY)),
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


def _build_climate_alerts_schema(hass: HomeAssistant, current: dict[str, Any]) -> vol.Schema:
    """Combined Options Flow schema for Climate/Preheating + Notifications/Alerts."""
    clim_fields = dict(_build_abrp_weather_schema(hass, current).schema)
    alert_fields = dict(_build_charge_alerts_schema(hass, current).schema)
    abrp_only = {CONF_ABRP_ENABLED, CONF_ABRP_TOKEN, CONF_ABRP_API_KEY, CONF_ABRP_INTERVAL}
    merged_fields: dict[Any, Any] = {}
    seen: set[str] = set()
    for src in (clim_fields, alert_fields):
        for k, v in src.items():
            name = getattr(k, "schema", str(k))
            if name in abrp_only or name in seen:
                continue
            seen.add(name)
            merged_fields[k] = v
    return vol.Schema(merged_fields)


def _extract_climate_alerts(user_input: dict[str, Any]) -> dict[str, Any]:
    """Extract combined Climate/Preheating + Notifications/Alerts options."""
    out = _extract_charge_alerts(user_input)
    out.update(
        {
            CONF_CLIMATE_LEAD_MINUTES: int(user_input.get(CONF_CLIMATE_LEAD_MINUTES, DEFAULT_CLIMATE_LEAD_MINUTES)),
            CONF_EVENING_PROMPT_ENABLED: bool(user_input.get(CONF_EVENING_PROMPT_ENABLED, DEFAULT_EVENING_PROMPT_ENABLED)),
            CONF_WEATHER_ENTITY: str(user_input.get(CONF_WEATHER_ENTITY) or "").strip(),
            CONF_EVENING_PROMPT_TIME: str(user_input.get(CONF_EVENING_PROMPT_TIME) or DEFAULT_EVENING_PROMPT_TIME),
            CONF_FROST_THRESHOLD: float(user_input.get(CONF_FROST_THRESHOLD, DEFAULT_FROST_THRESHOLD)),
            CONF_LOW_BATTERY_GUARD: bool(user_input.get(CONF_LOW_BATTERY_GUARD, DEFAULT_LOW_BATTERY_GUARD)),
            CONF_LOW_BATTERY_GUARD_SOC: int(user_input.get(CONF_LOW_BATTERY_GUARD_SOC, DEFAULT_LOW_BATTERY_GUARD_SOC)),
        }
    )
    return out


def _build_integrations_sync_schema(current: dict[str, Any]) -> vol.Schema:
    """Combined Options Flow schema for ABRP telemetry + Friends/Community sync."""
    return vol.Schema(
        {
            vol.Optional(
                CONF_ABRP_ENABLED,
                default=bool(current.get(CONF_ABRP_ENABLED, DEFAULT_ABRP_ENABLED)),
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_ABRP_TOKEN,
                default=str(current.get(CONF_ABRP_TOKEN) or ""),
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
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
        }
    )



