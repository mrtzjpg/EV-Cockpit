"""Guided Config Flow & Menu-based Options Flow for EV Cockpit."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import (
    CONF_AC_CHARGING_LOSS_PCT,
    CONF_AC_POLL_INTERVAL,
    CONF_ACTIVE_DRIVE_REFRESH,
    CONF_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL,
    CONF_AVG_PRICE,
    CONF_BATTERY_CAPACITY,
    CONF_DC_CHARGING_LOSS_PCT,
    CONF_DC_POLL_INTERVAL,
    CONF_DRIVING_POLL_INTERVAL,
    CONF_DRIVING_POLLING,
    CONF_DYNAMIC_POLLING,
    CONF_FRIENDS_ENABLED,
    CONF_FRIEND_NICKNAME,
    CONF_FRIEND_VEHICLE_LABEL,
    CONF_FRIEND_SHARE_SECRET,
    CONF_FRIEND_WEBHOOK_URLS,
    CONF_FRIEND_MQTT_ENABLED,
    CONF_FRIEND_MQTT_TOPIC,
    CONF_MONTHLY_ABO,
    CONF_SENSORS,
    CONF_VEHICLE_DEVICE_ID,
    CONF_VEHICLE_NAME,
    DEFAULT_AC_CHARGING_LOSS_PCT,
    DEFAULT_AC_POLL_INTERVAL,
    DEFAULT_ACTIVE_DRIVE_REFRESH,
    DEFAULT_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL,
    DEFAULT_AVG_PRICE,
    DEFAULT_BATTERY_CAPACITY,
    DEFAULT_DC_CHARGING_LOSS_PCT,
    DEFAULT_DC_POLL_INTERVAL,
    DEFAULT_DRIVING_POLL_INTERVAL,
    DEFAULT_DRIVING_POLLING,
    DEFAULT_DYNAMIC_POLLING,
    DEFAULT_FRIENDS_ENABLED,
    DEFAULT_FRIEND_MQTT_ENABLED,
    DEFAULT_FRIEND_MQTT_TOPIC,
    DEFAULT_MONTHLY_ABO,
    DOMAIN,
    SENSOR_KEYS,
    get_currency_symbol,
)
from .discovery import build_discovery_summary, discover_vehicle_entities

from .config_schemas import (
    _build_climate_alerts_schema,
    _build_efficiency_schema,
    _build_home_charging_schema,
    _build_ice_co2_schema,
    _build_integrations_sync_schema,
    _build_maps_gps_schema,
    _build_sensor_schema,
    _extract_climate_alerts,
    _extract_efficiency,
    _extract_home_charging,
    _extract_ice_co2,
    _extract_maps_gps,
    _extract_sensors,
)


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
                "climate_alerts",
                "home_charging",
                "ice_co2",
                "maps_gps",
                "efficiency_profile",
                "integrations_sync",
                "sensors_menu",
            ],
            description_placeholders={
                "vehicle_name": self._merged().get(CONF_VEHICLE_NAME, self.config_entry.title),
            },
        )

    async def async_step_sensors_menu(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Submenu grouping manual sensor editing and automatic re-detection."""
        return self.async_show_menu(
            step_id="sensors_menu",
            menu_options=["sensors", "rescan_sensors"],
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
                    CONF_AC_CHARGING_LOSS_PCT: float(user_input.get(CONF_AC_CHARGING_LOSS_PCT, DEFAULT_AC_CHARGING_LOSS_PCT)),
                    CONF_DC_CHARGING_LOSS_PCT: float(user_input.get(CONF_DC_CHARGING_LOSS_PCT, DEFAULT_DC_CHARGING_LOSS_PCT)),
                    CONF_MONTHLY_ABO: float(user_input.get(CONF_MONTHLY_ABO, DEFAULT_MONTHLY_ABO)),
                    CONF_DYNAMIC_POLLING: bool(user_input.get(CONF_DYNAMIC_POLLING, DEFAULT_DYNAMIC_POLLING)),
                    CONF_DC_POLL_INTERVAL: int(user_input.get(CONF_DC_POLL_INTERVAL, DEFAULT_DC_POLL_INTERVAL)),
                    CONF_AC_POLL_INTERVAL: int(user_input.get(CONF_AC_POLL_INTERVAL, DEFAULT_AC_POLL_INTERVAL)),
                    CONF_DRIVING_POLLING: bool(user_input.get(CONF_DRIVING_POLLING, DEFAULT_DRIVING_POLLING)),
                    CONF_DRIVING_POLL_INTERVAL: int(user_input.get(CONF_DRIVING_POLL_INTERVAL, DEFAULT_DRIVING_POLL_INTERVAL)),
                    CONF_ACTIVE_DRIVE_REFRESH: bool(user_input.get(CONF_ACTIVE_DRIVE_REFRESH, DEFAULT_ACTIVE_DRIVE_REFRESH)),
                    CONF_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL: int(
                        user_input.get(CONF_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL, DEFAULT_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL)
                    ),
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
                    CONF_AC_CHARGING_LOSS_PCT,
                    default=float(merged.get(CONF_AC_CHARGING_LOSS_PCT, DEFAULT_AC_CHARGING_LOSS_PCT)),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=30, step=0.5, unit_of_measurement="%", mode=selector.NumberSelectorMode.BOX)
                ),
                vol.Optional(
                    CONF_DC_CHARGING_LOSS_PCT,
                    default=float(merged.get(CONF_DC_CHARGING_LOSS_PCT, DEFAULT_DC_CHARGING_LOSS_PCT)),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=20, step=0.5, unit_of_measurement="%", mode=selector.NumberSelectorMode.BOX)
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
                vol.Optional(
                    CONF_ACTIVE_DRIVE_REFRESH,
                    default=bool(merged.get(CONF_ACTIVE_DRIVE_REFRESH, DEFAULT_ACTIVE_DRIVE_REFRESH)),
                ): selector.BooleanSelector(),
                vol.Optional(
                    CONF_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL,
                    default=int(merged.get(CONF_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL, DEFAULT_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL)),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=120, max=600, step=30, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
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
                + (f" (**{added_cnt} neu ergÃ¤nzt**)." if added_cnt else " (alle bereits zugeordnet).")
                + " Klicke unten auf **Absenden**, um zu speichern.\n\n"
            )
        elif lang == "fr":
            self._rescan_banner = (
                f"**DÃ©tection terminÃ©e :** {len(detected)} capteurs trouvÃ©s"
                + (f" (**{added_cnt} nouveaux ajoutÃ©s**)." if added_cnt else " (dÃ©jÃ  tous assignÃ©s).")
                + "\n\n"
            )
        elif lang == "es":
            self._rescan_banner = (
                f"**DetecciÃ³n completada:** {len(detected)} sensores encontrados"
                + (f" (**{added_cnt} nuevos aÃ±adidos**)." if added_cnt else " (todos ya asignados).")
                + "\n\n"
            )
        elif lang == "pt":
            self._rescan_banner = (
                f"**DeteÃ§Ã£o concluÃ­da:** {len(detected)} sensores encontrados"
                + (f" (**{added_cnt} novos adicionados**)." if added_cnt else " (todos jÃ¡ associados).")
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
            is_imp = str(self.hass.config.units.length_unit or "").strip().lower() in ("mi", "mile", "miles")
            return self._save_partial(_extract_ice_co2(user_input, is_imperial=is_imp, currency_code=str(self.hass.config.currency or "EUR")))
        return self.async_show_form(
            step_id="ice_co2",
            data_schema=_build_ice_co2_schema(self.hass, merged),
            description_placeholders={
                "vehicle_name": merged.get(CONF_VEHICLE_NAME, self.config_entry.title),
            },
        )

    async def async_step_climate_alerts(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        if user_input is not None:
            return self._save_partial(_extract_climate_alerts(user_input))
        return self.async_show_form(
            step_id="climate_alerts",
            data_schema=_build_climate_alerts_schema(self.hass, merged),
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

    async def async_step_integrations_sync(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        merged = self._merged()
        vname = merged.get(CONF_VEHICLE_NAME, self.config_entry.title)
        if user_input is not None:
            from .const import (
                CONF_ABRP_API_KEY,
                CONF_ABRP_ENABLED,
                CONF_ABRP_INTERVAL,
                CONF_ABRP_TOKEN,
                DEFAULT_ABRP_API_KEY,
                DEFAULT_ABRP_ENABLED,
                DEFAULT_ABRP_INTERVAL,
            )
            return self._save_partial(
                {
                    CONF_ABRP_ENABLED: bool(user_input.get(CONF_ABRP_ENABLED, DEFAULT_ABRP_ENABLED)),
                    CONF_ABRP_TOKEN: str(user_input.get(CONF_ABRP_TOKEN) or "").strip(),
                    CONF_ABRP_API_KEY: str(user_input.get(CONF_ABRP_API_KEY) or DEFAULT_ABRP_API_KEY).strip()
                    or DEFAULT_ABRP_API_KEY,
                    CONF_ABRP_INTERVAL: int(user_input.get(CONF_ABRP_INTERVAL, DEFAULT_ABRP_INTERVAL)),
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

        abrp_fields = dict(_build_integrations_sync_schema(merged).schema)
        friend_fields = {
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
        return self.async_show_form(
            step_id="integrations_sync",
            data_schema=vol.Schema({**abrp_fields, **friend_fields}),
            description_placeholders={
                "vehicle_name": vname,
                "webhook_path": webhook_path,
            },
        )
