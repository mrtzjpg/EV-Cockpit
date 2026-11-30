"""Config Flow & Options Flow for EV Cockpit (Vehicle, Sensors, Optional ABRP & Evening Weather Check)."""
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
    CONF_RESCAN_SENSORS,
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
    get_currency_symbol,
    SENSOR_KEYS,
    SENSOR_META,
)
from .discovery import build_discovery_summary, discover_vehicle_entities


def _build_sensor_schema(current_sensors: dict[str, str]) -> vol.Schema:
    fields: dict[Any, Any] = {}
    for key in SENSOR_KEYS:
        meta = SENSOR_META[key]
        cur = current_sensors.get(key)
        opt_kwargs: dict[str, Any] = {}
        if cur:
            opt_kwargs["description"] = {"suggested_value": cur}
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
    out = sorted(f"notify.{svc}" for svc in services.keys() if svc != "send_message")
    return out


def _build_extras_schema(hass: HomeAssistant, current: dict[str, Any]) -> vol.Schema:
    notify_opts = _get_notify_services(hass)
    cur_notify = str(current.get(CONF_NOTIFY_SERVICE) or "").strip()
    if cur_notify and cur_notify not in notify_opts:
        notify_opts.append(cur_notify)

    weather_opt: dict[str, Any] = {}
    if current.get(CONF_WEATHER_ENTITY):
        weather_opt["description"] = {"suggested_value": current[CONF_WEATHER_ENTITY]}

    notify_opt: dict[str, Any] = {}
    if cur_notify:
        notify_opt["description"] = {"suggested_value": cur_notify}

    tariff_opt: dict[str, Any] = {}
    if current.get(CONF_HOME_TARIFF_ENTITY):
        tariff_opt["description"] = {"suggested_value": current[CONF_HOME_TARIFF_ENTITY]}

    wb_power_opt: dict[str, Any] = {}
    if current.get(CONF_HOME_WALLBOX_POWER_ENTITY):
        wb_power_opt["description"] = {"suggested_value": current[CONF_HOME_WALLBOX_POWER_ENTITY]}

    wb_energy_opt: dict[str, Any] = {}
    if current.get(CONF_HOME_WALLBOX_ENERGY_ENTITY):
        wb_energy_opt["description"] = {"suggested_value": current[CONF_HOME_WALLBOX_ENERGY_ENTITY]}

    zone_opt: dict[str, Any] = {}
    cur_zone = str(current.get(CONF_HOME_ZONE_ENTITY) or DEFAULT_HOME_ZONE_ENTITY).strip()
    if cur_zone:
        zone_opt["description"] = {"suggested_value": cur_zone}

    cur_sym = get_currency_symbol(hass.config.currency)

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
            # Optional ABRP Telemetry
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
            # Optional Evening Weather Check & Morning Preconditioning
            vol.Optional(
                CONF_EVENING_PROMPT_ENABLED,
                default=bool(current.get(CONF_EVENING_PROMPT_ENABLED, DEFAULT_EVENING_PROMPT_ENABLED)),
            ): selector.BooleanSelector(),
            vol.Optional(CONF_WEATHER_ENTITY, **weather_opt): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["weather"])
            ),
            vol.Optional(CONF_NOTIFY_SERVICE, **notify_opt): notify_selector,
            vol.Optional(
                CONF_EVENING_PROMPT_TIME,
                default=str(current.get(CONF_EVENING_PROMPT_TIME) or DEFAULT_EVENING_PROMPT_TIME),
            ): selector.TimeSelector(),
            vol.Optional(
                CONF_FROST_THRESHOLD,
                default=float(
                    current.get(
                        CONF_FROST_THRESHOLD,
                        37.0 if str(hass.config.units.temperature_unit or "°C").endswith("F") else DEFAULT_FROST_THRESHOLD,
                    )
                ),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=14 if str(hass.config.units.temperature_unit or "°C").endswith("F") else -10,
                    max=59 if str(hass.config.units.temperature_unit or "°C").endswith("F") else 15,
                    step=1 if str(hass.config.units.temperature_unit or "°C").endswith("F") else 0.5,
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
            # Optional Dynamic Home Tariff & Wallbox Meter (universal)
            vol.Optional(CONF_HOME_TARIFF_ENTITY, **tariff_opt): selector.EntitySelector(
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
            vol.Optional(CONF_HOME_WALLBOX_POWER_ENTITY, **wb_power_opt): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"])
            ),
            vol.Optional(CONF_HOME_WALLBOX_ENERGY_ENTITY, **wb_energy_opt): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor"])
            ),
            vol.Optional(CONF_HOME_ZONE_ENTITY, **zone_opt): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["zone"])
            ),
            vol.Optional(
                CONF_HOME_SMART_CHARGE,
                default=bool(current.get(CONF_HOME_SMART_CHARGE, DEFAULT_HOME_SMART_CHARGE)),
            ): selector.BooleanSelector(),
        }
    )


def _extract_extras(user_input: dict[str, Any]) -> dict[str, Any]:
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
        CONF_HOME_TARIFF_ENTITY: str(user_input.get(CONF_HOME_TARIFF_ENTITY) or DEFAULT_HOME_TARIFF_ENTITY).strip(),
        CONF_HOME_TARIFF_SURCHARGE: float(user_input.get(CONF_HOME_TARIFF_SURCHARGE, DEFAULT_HOME_TARIFF_SURCHARGE) or 0.0),
        CONF_HOME_WALLBOX_POWER_ENTITY: str(user_input.get(CONF_HOME_WALLBOX_POWER_ENTITY) or DEFAULT_HOME_WALLBOX_POWER_ENTITY).strip(),
        CONF_HOME_WALLBOX_ENERGY_ENTITY: str(user_input.get(CONF_HOME_WALLBOX_ENERGY_ENTITY) or DEFAULT_HOME_WALLBOX_ENERGY_ENTITY).strip(),
        CONF_HOME_ZONE_ENTITY: str(user_input.get(CONF_HOME_ZONE_ENTITY) or DEFAULT_HOME_ZONE_ENTITY).strip() or DEFAULT_HOME_ZONE_ENTITY,
        CONF_HOME_SMART_CHARGE: bool(user_input.get(CONF_HOME_SMART_CHARGE, DEFAULT_HOME_SMART_CHARGE)),
    }


class EvCockpitConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Three-step Config Flow: 1) Vehicle, 2) Sensors, 3) Optional ABRP & Evening Weather Check."""

    VERSION = 1

    def __init__(self) -> None:
        self._base_data: dict[str, Any] = {}
        self._detected_sensors: dict[str, str] = {}
        self._chosen_sensors: dict[str, str] = {}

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
                CONF_MONTHLY_ABO: float(user_input.get(CONF_MONTHLY_ABO, DEFAULT_MONTHLY_ABO)),
                CONF_DYNAMIC_POLLING: bool(user_input.get(CONF_DYNAMIC_POLLING, DEFAULT_DYNAMIC_POLLING)),
                CONF_DC_POLL_INTERVAL: int(user_input.get(CONF_DC_POLL_INTERVAL, DEFAULT_DC_POLL_INTERVAL)),
                CONF_AC_POLL_INTERVAL: int(user_input.get(CONF_AC_POLL_INTERVAL, DEFAULT_AC_POLL_INTERVAL)),
                CONF_DRIVING_POLLING: bool(user_input.get(CONF_DRIVING_POLLING, DEFAULT_DRIVING_POLLING)),
                CONF_DRIVING_POLL_INTERVAL: int(user_input.get(CONF_DRIVING_POLL_INTERVAL, DEFAULT_DRIVING_POLL_INTERVAL)),
            }
            self._detected_sensors = discover_vehicle_entities(self.hass, device_id)
            return await self.async_step_sensors()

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
                    selector.NumberSelectorConfig(min=0, max=2, step=0.01, unit_of_measurement=f"{get_currency_symbol(self.hass.config.currency)}/kWh", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_MONTHLY_ABO, default=DEFAULT_MONTHLY_ABO
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=200, step=0.5, unit_of_measurement=f"{get_currency_symbol(self.hass.config.currency)}/mo", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(CONF_DYNAMIC_POLLING, default=DEFAULT_DYNAMIC_POLLING): selector.BooleanSelector(),
                vol.Optional(
                    CONF_DC_POLL_INTERVAL, default=DEFAULT_DC_POLL_INTERVAL
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=15, max=120, step=5, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_AC_POLL_INTERVAL, default=DEFAULT_AC_POLL_INTERVAL
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=60, max=900, step=30, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(CONF_DRIVING_POLLING, default=DEFAULT_DRIVING_POLLING): selector.BooleanSelector(),
                vol.Optional(
                    CONF_DRIVING_POLL_INTERVAL, default=DEFAULT_DRIVING_POLL_INTERVAL
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=60, max=900, step=30, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
                ),
            }
        )

        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._chosen_sensors = _extract_sensors(user_input)
            return await self.async_step_extras()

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
            },
        )

    async def async_step_extras(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            extras = _extract_extras(user_input)
            entry_data = {
                **self._base_data,
                **extras,
                CONF_SENSORS: self._chosen_sensors,
            }
            return self.async_create_entry(
                title=self._base_data[CONF_VEHICLE_NAME],
                data=entry_data,
            )

        return self.async_show_form(
            step_id="extras",
            data_schema=_build_extras_schema(self.hass, {}),
            description_placeholders={
                "vehicle_name": self._base_data.get(CONF_VEHICLE_NAME, "Vehicle"),
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return EvCockpitOptionsFlow()


class EvCockpitOptionsFlow(config_entries.OptionsFlow):
    """Options Flow: 1) Vehicle & Polling, 2) Sensors, 3) Optional ABRP & Evening Weather Check."""

    def __init__(self) -> None:
        self._pending_base: dict[str, Any] = {}
        self._current_sensors: dict[str, str] = {}
        self._chosen_sensors: dict[str, str] = {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            rescan = bool(user_input.get(CONF_RESCAN_SENSORS, False))
            self._pending_base = {
                CONF_VEHICLE_DEVICE_ID: merged.get(CONF_VEHICLE_DEVICE_ID, ""),
                CONF_VEHICLE_NAME: (user_input.get(CONF_VEHICLE_NAME) or "").strip() or merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
                CONF_BATTERY_CAPACITY: float(user_input.get(CONF_BATTERY_CAPACITY, DEFAULT_BATTERY_CAPACITY)),
                CONF_AVG_PRICE: float(user_input.get(CONF_AVG_PRICE, DEFAULT_AVG_PRICE)),
                CONF_MONTHLY_ABO: float(user_input.get(CONF_MONTHLY_ABO, DEFAULT_MONTHLY_ABO)),
                CONF_DYNAMIC_POLLING: bool(user_input.get(CONF_DYNAMIC_POLLING, DEFAULT_DYNAMIC_POLLING)),
                CONF_DC_POLL_INTERVAL: int(user_input.get(CONF_DC_POLL_INTERVAL, DEFAULT_DC_POLL_INTERVAL)),
                CONF_AC_POLL_INTERVAL: int(user_input.get(CONF_AC_POLL_INTERVAL, DEFAULT_AC_POLL_INTERVAL)),
                CONF_DRIVING_POLLING: bool(user_input.get(CONF_DRIVING_POLLING, DEFAULT_DRIVING_POLLING)),
                CONF_DRIVING_POLL_INTERVAL: int(user_input.get(CONF_DRIVING_POLL_INTERVAL, DEFAULT_DRIVING_POLL_INTERVAL)),
            }
            if rescan and merged.get(CONF_VEHICLE_DEVICE_ID):
                self._current_sensors = discover_vehicle_entities(
                    self.hass, merged[CONF_VEHICLE_DEVICE_ID]
                )
            else:
                self._current_sensors = dict(merged.get(CONF_SENSORS) or {})
            return await self.async_step_sensors()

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
                    selector.NumberSelectorConfig(min=0, max=2, step=0.01, unit_of_measurement=f"{get_currency_symbol(self.hass.config.currency)}/kWh", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_MONTHLY_ABO,
                    default=merged.get(CONF_MONTHLY_ABO, DEFAULT_MONTHLY_ABO),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=200, step=0.5, unit_of_measurement=f"{get_currency_symbol(self.hass.config.currency)}/mo", mode=selector.NumberSelectorMode.BOX)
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
                vol.Optional(CONF_RESCAN_SENSORS, default=False): selector.BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

    async def async_step_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._chosen_sensors = _extract_sensors(user_input)
            return await self.async_step_extras()

        lang = (self.hass.config.language or "de").lower()
        detected_str, auto_str, missing_str = build_discovery_summary(
            self._current_sensors, lang=lang, hass=self.hass
        )

        return self.async_show_form(
            step_id="sensors",
            data_schema=_build_sensor_schema(self._current_sensors),
            description_placeholders={
                "vehicle_name": self._pending_base.get(CONF_VEHICLE_NAME, self.config_entry.title),
                "detected_count": str(len(self._current_sensors)),
                "total_count": str(len(SENSOR_KEYS)),
                "detected_summary": detected_str,
                "auto_summary": auto_str,
                "missing_summary": missing_str,
            },
        )

    async def async_step_extras(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            extras = _extract_extras(user_input)
            return self.async_create_entry(
                title="",
                data={
                    **self._pending_base,
                    **extras,
                    CONF_SENSORS: self._chosen_sensors,
                },
            )

        return self.async_show_form(
            step_id="extras",
            data_schema=_build_extras_schema(self.hass, merged),
            description_placeholders={
                "vehicle_name": self._pending_base.get(CONF_VEHICLE_NAME, self.config_entry.title),
            },
        )
