"""Guided Config Flow & Menu-based Options Flow for EV Cockpit."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr, selector

from .const import (
    CONF_AC_POLL_INTERVAL,
    CONF_AVG_PRICE,
    CONF_BATTERY_CAPACITY,
    CONF_DC_POLL_INTERVAL,
    CONF_DRIVING_POLL_INTERVAL,
    CONF_DRIVING_POLLING,
    CONF_DYNAMIC_POLLING,
    CONF_MONTHLY_ABO,
    CONF_SENSORS,
    CONF_VEHICLE_DEVICE_ID,
    CONF_VEHICLE_NAME,
    DEFAULT_AC_POLL_INTERVAL,
    DEFAULT_AVG_PRICE,
    DEFAULT_BATTERY_CAPACITY,
    DEFAULT_DC_POLL_INTERVAL,
    DEFAULT_DRIVING_POLL_INTERVAL,
    DEFAULT_DRIVING_POLLING,
    DEFAULT_DYNAMIC_POLLING,
    DEFAULT_MONTHLY_ABO,
    DOMAIN,
    SENSOR_KEYS,
    get_currency_symbol,
)
from .discovery import build_discovery_summary, discover_vehicle_entities

from .config_schemas import (
    CONF_SETUP_ABRP_WEATHER,
    CONF_SETUP_CHARGE_ALERTS,
    CONF_SETUP_EFFICIENCY,
    CONF_SETUP_HOME_CHARGING,
    CONF_SETUP_ICE_CO2,
    CONF_SETUP_MAPS_GPS,
    _build_abrp_weather_schema,
    _build_charge_alerts_schema,
    _build_efficiency_schema,
    _build_home_charging_schema,
    _build_ice_co2_schema,
    _build_maps_gps_schema,
    _build_sensor_schema,
    _default_extras,
    _extract_abrp_weather,
    _extract_charge_alerts,
    _extract_efficiency,
    _extract_home_charging,
    _extract_ice_co2,
    _extract_maps_gps,
    _extract_sensors,
)
from .options_flow import EvCockpitOptionsFlow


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
            is_imp = str(self.hass.config.units.length_unit or "").strip().lower() in ("mi", "mile", "miles")
            self._extras_data.update(_extract_ice_co2(user_input, is_imperial=is_imp, currency_code=str(self.hass.config.currency or "EUR")))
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


