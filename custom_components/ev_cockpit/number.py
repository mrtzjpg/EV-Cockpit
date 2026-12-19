"""Number entities for EV Cockpit (Camping interval, Min SoC, HA Charge Limit, Climate Timer Temp)."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import EvCockpitManager


@dataclass(frozen=True)
class EvNumberDesc:
    key: str
    setting_key: str
    role_key: str
    icon: str
    min_val: float
    max_val: float
    step: float
    unit: str
    cap_keys: tuple[str, ...]
    only_if_missing_vehicle_limit: bool = False


NUMBER_DESCRIPTIONS: tuple[EvNumberDesc, ...] = (
    EvNumberDesc(
        key="camping_interval",
        setting_key="camping_interval",
        role_key="camp_interval_entity",
        icon="mdi:timer-refresh-outline",
        min_val=10,
        max_val=30,
        step=5,
        unit=UnitOfTime.MINUTES,
        cap_keys=("camping_mode",),
    ),
    EvNumberDesc(
        key="camping_min_soc",
        setting_key="camping_min_soc",
        role_key="camp_min_soc_entity",
        icon="mdi:battery-alert",
        min_val=10,
        max_val=50,
        step=5,
        unit="%",
        cap_keys=("camping_mode", "battery"),
    ),
    EvNumberDesc(
        key="camping_duration",
        setting_key="camping_duration_hours",
        role_key="camp_duration_entity",
        icon="mdi:timer-sand",
        min_val=0,
        max_val=24,
        step=1,
        unit=UnitOfTime.HOURS,
        cap_keys=("camping_mode",),
    ),
    EvNumberDesc(
        key="climate_timer_temp",
        setting_key="climate_timer_temp",
        role_key="climate_timer_temp",
        icon="mdi:thermometer",
        min_val=16.0,
        max_val=28.0,
        step=0.5,
        unit="°C",
        cap_keys=("climate_control", "climate_temp"),
    ),
    EvNumberDesc(
        key="ha_charge_limit",
        setting_key="ha_charge_limit",
        role_key="charge_limit_entity",
        icon="mdi:battery-charging-80",
        min_val=20,
        max_val=100,
        step=5,
        unit="%",
        cap_keys=("ha_charge_limit",),
        only_if_missing_vehicle_limit=True,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    mgr: EvCockpitManager = hass.data[DOMAIN]["managers"][entry.entry_id]
    entities = []
    for desc in NUMBER_DESCRIPTIONS:
        if not all(mgr.capabilities.get(ck) for ck in desc.cap_keys):
            continue
        entities.append(EvCockpitNumber(mgr, desc))
    async_add_entities(entities)


class EvCockpitNumber(NumberEntity):
    """Numeric setting entity persisted in EV Cockpit storage."""

    _attr_has_entity_name = True
    _attr_mode = NumberMode.SLIDER

    def __init__(self, manager: EvCockpitManager, desc: EvNumberDesc) -> None:
        self._mgr = manager
        self._desc = desc
        self._attr_unique_id = f"{manager.entry.entry_id}_{desc.key}"
        self._attr_translation_key = desc.key
        self._attr_icon = desc.icon
        self._attr_device_info = manager.device_info

        if desc.key == "climate_timer_temp" and manager.is_fahrenheit:
            self._attr_native_min_value = 60.0
            self._attr_native_max_value = 82.0
            self._attr_native_step = 1.0
            self._attr_native_unit_of_measurement = "°F"
        else:
            self._attr_native_min_value = desc.min_val
            self._attr_native_max_value = desc.max_val
            self._attr_native_step = desc.step
            self._attr_native_unit_of_measurement = desc.unit

    @property
    def native_value(self) -> float:
        raw = float(self._mgr.storage.settings.get(self._desc.setting_key, self._desc.min_val))
        if self._desc.key == "climate_timer_temp" and self._mgr.is_fahrenheit:
            # Stored internally in °C if <= 40, convert to °F for display
            if raw <= 40.0:
                return round(raw * 9.0 / 5.0 + 32.0)
        return raw

    async def async_added_to_hass(self) -> None:
        if not (self._desc.only_if_missing_vehicle_limit and self._mgr.capabilities.get("charge_limit")):
            self._mgr.register_helper_entity(self._desc.role_key, self.entity_id)
        self.async_on_remove(self._mgr.add_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    async def async_set_native_value(self, value: float) -> None:
        val_to_store = round(value, 1)
        if self._desc.key == "climate_timer_temp" and self._mgr.is_fahrenheit:
            # Store internally in °C
            val_to_store = round((value - 32.0) * 5.0 / 9.0, 1)
        if self._desc.key == "camping_duration":
            await self._mgr.async_sync_camping_duration(val_to_store)
            return
        await self._mgr.storage.async_set_setting(self._desc.setting_key, val_to_store)
        self._mgr.notify_listeners()
