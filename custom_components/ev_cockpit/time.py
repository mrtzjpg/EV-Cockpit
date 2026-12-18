"""Time entities for EV Cockpit (Climate, Charge & Evening Prompt times)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import EvCockpitManager


@dataclass(frozen=True)
class EvTimeDesc:
    key: str
    setting_key: str
    role_key: str
    icon: str
    default_time: str
    cap_keys: tuple[str, ...]
    check_attr: str = ""


TIME_DESCRIPTIONS: tuple[EvTimeDesc, ...] = (
    EvTimeDesc(
        key="climate_departure_time",
        setting_key="climate_timer_time",
        role_key="climate_timer_time",
        icon="mdi:clock-outline",
        default_time="06:30:00",
        cap_keys=("climate_control",),
    ),
    EvTimeDesc(
        key="evening_prompt_time",
        setting_key="evening_prompt_time",
        role_key="evening_prompt_time",
        icon="mdi:bell-ring-outline",
        default_time="20:30:00",
        cap_keys=("climate_control",),
        check_attr="has_evening_prompt_config",
    ),
    EvTimeDesc(
        key="charge_departure_time",
        setting_key="charge_timer_time",
        role_key="charge_timer_time",
        icon="mdi:clock-check-outline",
        default_time="07:00:00",
        cap_keys=("charge_control",),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    mgr: EvCockpitManager = hass.data[DOMAIN]["managers"][entry.entry_id]
    entities = []
    for desc in TIME_DESCRIPTIONS:
        if not all(mgr.capabilities.get(ck) for ck in desc.cap_keys):
            continue
        if desc.check_attr and not getattr(mgr, desc.check_attr, False):
            continue
        entities.append(EvCockpitTime(mgr, desc))
    async_add_entities(entities)


class EvCockpitTime(TimeEntity):
    """Time entity persisted in EV Cockpit storage."""

    _attr_has_entity_name = True

    def __init__(self, manager: EvCockpitManager, desc: EvTimeDesc) -> None:
        self._mgr = manager
        self._desc = desc
        self._attr_unique_id = f"{manager.entry.entry_id}_{desc.key}"
        self._attr_translation_key = desc.key
        self._attr_icon = desc.icon
        self._attr_device_info = manager.device_info

    @property
    def native_value(self) -> time:
        raw = str(self._mgr.storage.settings.get(self._desc.setting_key, self._desc.default_time))
        parts = raw.split(":")
        try:
            return time(int(parts[0]), int(parts[1]), int(parts[2]) if len(parts) > 2 else 0)
        except (ValueError, IndexError):
            return time(7, 0, 0)

    async def async_added_to_hass(self) -> None:
        self._mgr.register_helper_entity(self._desc.role_key, self.entity_id)
        self.async_on_remove(self._mgr.add_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    async def async_set_value(self, value: time) -> None:
        await self._mgr.storage.async_set_setting(self._desc.setting_key, value.strftime("%H:%M:%S"))
        if self._desc.key == "charge_departure_time":
            self._mgr.reset_charge_planner_runtime("departure_time_changed")
        elif self._desc.key == "climate_departure_time":
            self._mgr.reset_climate_timer_runtime()
        self._mgr.notify_listeners()
