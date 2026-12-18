"""Switches for EV Cockpit (Camping, Climate/Charge Timers, HA Charge Limit, Evening Prompt, ABRP)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import EvCockpitManager


@dataclass(frozen=True)
class EvSwitchDesc:
    key: str
    setting_key: str
    role_key: str
    icon: str
    req_all: tuple[str, ...] = ()
    req_any: tuple[str, ...] = ()
    check_attr: str = ""


SWITCH_DESCRIPTIONS: tuple[EvSwitchDesc, ...] = (
    EvSwitchDesc(
        key="camping_mode",
        setting_key="camping_mode",
        role_key="camp_mode_entity",
        icon="mdi:tent",
        req_all=("camping_mode",),
    ),
    EvSwitchDesc(
        key="climate_timer",
        setting_key="climate_timer_active",
        role_key="climate_timer_switch",
        icon="mdi:alarm",
        req_all=("climate_control",),
    ),
    EvSwitchDesc(
        key="climate_timer_defrost",
        setting_key="climate_timer_defrost",
        role_key="climate_timer_defrost",
        icon="mdi:car-defrost-front",
        req_all=("climate_control",),
        req_any=("defrost_front", "defrost_rear"),
    ),
    EvSwitchDesc(
        key="evening_prompt_enabled",
        setting_key="evening_prompt_enabled",
        role_key="evening_prompt_switch",
        icon="mdi:weather-night-partly-cloudy",
        req_all=("climate_control",),
        check_attr="has_evening_prompt_config",
    ),
    EvSwitchDesc(
        key="charge_timer",
        setting_key="charge_timer_active",
        role_key="charge_timer_switch",
        icon="mdi:alarm-check",
        req_all=("charge_control",),
    ),
    EvSwitchDesc(
        key="ha_charge_limit_active",
        setting_key="ha_charge_limit_active",
        role_key="ha_charge_limit_switch",
        icon="mdi:battery-lock",
        req_all=("ha_charge_limit",),
    ),
    EvSwitchDesc(
        key="abrp_enabled",
        setting_key="abrp_enabled",
        role_key="abrp_switch",
        icon="mdi:navigation-variant-outline",
        req_all=("battery",),
        check_attr="has_abrp_config",
    ),
    EvSwitchDesc(
        key="winter_tires",
        setting_key="winter_tires",
        role_key="winter_tires_switch",
        icon="mdi:snowflake-variant",
        req_any=("trips", "consumption"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    mgr: EvCockpitManager = hass.data[DOMAIN]["managers"][entry.entry_id]
    entities = []
    for desc in SWITCH_DESCRIPTIONS:
        if desc.req_all and not all(mgr.capabilities.get(ck) for ck in desc.req_all):
            continue
        if desc.req_any and not any(mgr.capabilities.get(ck) for ck in desc.req_any):
            continue
        if desc.check_attr and not getattr(mgr, desc.check_attr, False):
            continue
        entities.append(EvCockpitSwitch(mgr, desc))
    async_add_entities(entities)


class EvCockpitSwitch(SwitchEntity):
    """Switch entity backed by EV Cockpit persistent storage."""

    _attr_has_entity_name = True

    def __init__(self, manager: EvCockpitManager, desc: EvSwitchDesc) -> None:
        self._mgr = manager
        self._desc = desc
        self._attr_unique_id = f"{manager.entry.entry_id}_{desc.key}"
        self._attr_translation_key = desc.key
        self._attr_icon = desc.icon
        self._attr_device_info = manager.device_info

    @property
    def is_on(self) -> bool:
        return bool(self._mgr.storage.settings.get(self._desc.setting_key, False))

    async def async_added_to_hass(self) -> None:
        self._mgr.register_helper_entity(self._desc.role_key, self.entity_id)
        self.async_on_remove(self._mgr.add_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        if self._desc.key == "camping_mode":
            await self._mgr.async_set_camping_mode(True)
        elif self._desc.key == "winter_tires":
            await self._mgr.async_set_winter_tires(True)
        else:
            await self._mgr.storage.async_set_setting(self._desc.setting_key, True)
            if self._desc.key == "charge_timer":
                self._mgr.reset_charge_planner_runtime("timer_switch_on")
            elif self._desc.key == "climate_timer":
                self._mgr.reset_climate_timer_runtime()
            elif self._desc.key == "abrp_enabled":
                self._mgr.hass.async_create_task(self._mgr.async_send_abrp_telemetry(force=True))
            self._mgr.notify_listeners()

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self._desc.key == "camping_mode":
            await self._mgr.async_set_camping_mode(False)
        elif self._desc.key == "winter_tires":
            await self._mgr.async_set_winter_tires(False)
        else:
            await self._mgr.storage.async_set_setting(self._desc.setting_key, False)
            self._mgr.notify_listeners()
