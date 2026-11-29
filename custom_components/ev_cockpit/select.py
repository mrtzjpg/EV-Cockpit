"""Select entities for EV Cockpit (Seat heater preset for morning climate timer)."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SENSOR_SEAT_LEFT, SENSOR_SEAT_RIGHT
from .coordinator import EvCockpitManager

DEFAULT_SEAT_OPTIONS = ["off", "heated1", "heated2", "heated3"]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    mgr: EvCockpitManager = hass.data[DOMAIN]["managers"][entry.entry_id]
    if mgr.capabilities.get("climate_control") and (
        mgr.capabilities.get("seat_left") or mgr.capabilities.get("seat_right")
    ):
        async_add_entities([EvCockpitSeatTimerSelect(mgr)])


class EvCockpitSeatTimerSelect(SelectEntity):
    """Seat heater preset applied when the morning climate departure timer triggers."""

    _attr_has_entity_name = True
    _attr_translation_key = "climate_timer_seat"
    _attr_icon = "mdi:car-seat-heater"

    def __init__(self, manager: EvCockpitManager) -> None:
        self._mgr = manager
        self._attr_unique_id = f"{manager.entry.entry_id}_climate_timer_seat"
        self._attr_device_info = manager.device_info

    @property
    def options(self) -> list[str]:
        for key in (SENSOR_SEAT_LEFT, SENSOR_SEAT_RIGHT):
            eid = self._mgr.sensors.get(key)
            if eid:
                st = self._mgr.hass.states.get(eid)
                raw_opts = st.attributes.get("options") if st else None
                if isinstance(raw_opts, list) and raw_opts:
                    return [str(o) for o in raw_opts]
        return list(DEFAULT_SEAT_OPTIONS)

    @property
    def current_option(self) -> str:
        cur = str(self._mgr.storage.settings.get("climate_timer_seat", "off"))
        opts = self.options
        return cur if cur in opts else opts[0]

    async def async_added_to_hass(self) -> None:
        self._mgr.register_helper_entity("climate_timer_seat", self.entity_id)
        self.async_on_remove(self._mgr.add_listener(self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        await self._mgr.storage.async_set_setting("climate_timer_seat", str(option))
        self._mgr.notify_listeners()
