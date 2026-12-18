"""Calculated EV Cockpit sensors (created dynamically based on vehicle capabilities)."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy, UnitOfLength, UnitOfPower, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import EvCockpitManager


@dataclass(frozen=True)
class EvSensorDesc:
    key: str
    role_key: str
    icon: str
    unit: str
    cap_key: str
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None


SENSOR_DESCRIPTIONS: tuple[EvSensorDesc, ...] = (
    EvSensorDesc(
        key="avg_consumption",
        role_key="consumption_entity",
        icon="mdi:chart-areaspline",
        unit="kWh/100km",
        cap_key="consumption",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    EvSensorDesc(
        key="cost_per_100km",
        role_key="cost_per_100km_entity",
        icon="mdi:cash",
        unit="€/100km",
        cap_key="charge",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    EvSensorDesc(
        key="monthly_cost",
        role_key="monthly_cost_entity",
        icon="mdi:cash-multiple",
        unit="€",
        cap_key="charge",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    EvSensorDesc(
        key="time_to_80",
        role_key="time_to_80_entity",
        icon="mdi:battery-charging-80",
        unit=UnitOfTime.MINUTES,
        cap_key="battery",
        device_class=SensorDeviceClass.DURATION,
    ),
    EvSensorDesc(
        key="time_to_100",
        role_key="time_to_100_entity",
        icon="mdi:battery-charging-100",
        unit=UnitOfTime.MINUTES,
        cap_key="battery",
        device_class=SensorDeviceClass.DURATION,
    ),
    EvSensorDesc(
        key="charge_power",
        role_key="cockpit_power_entity",
        icon="mdi:ev-station",
        unit=UnitOfPower.KILO_WATT,
        cap_key="charge",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    EvSensorDesc(
        key="sub_soc",
        role_key="sub_soc_entity",
        icon="mdi:battery-high",
        unit="%",
        cap_key="battery",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    EvSensorDesc(
        key="sub_odometer",
        role_key="sub_odometer_entity",
        icon="mdi:counter",
        unit=UnitOfLength.KILOMETERS,
        cap_key="trips",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    EvSensorDesc(
        key="home_tariff_price",
        role_key="home_tariff_price_entity",
        icon="mdi:flash-outline",
        unit="€/kWh",
        cap_key="home_tariff",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    EvSensorDesc(
        key="battery_cycles",
        role_key="battery_cycles_entity",
        icon="mdi:battery-sync",
        unit="cycles",
        cap_key="battery_cycles",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    EvSensorDesc(
        key="v2x_power_kw",
        role_key="v2x_power_entity",
        icon="mdi:transmission-tower-export",
        unit=UnitOfPower.KILO_WATT,
        cap_key="v2x",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    EvSensorDesc(
        key="v2x_energy_kwh",
        role_key="v2x_energy_entity",
        icon="mdi:lightning-bolt-outline",
        unit=UnitOfEnergy.KILO_WATT_HOUR,
        cap_key="v2x",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    EvSensorDesc(
        key="v2x_remaining_minutes",
        role_key="v2x_remaining_minutes_entity",
        icon="mdi:timer-sand",
        unit=UnitOfTime.MINUTES,
        cap_key="v2x",
        device_class=SensorDeviceClass.DURATION,
    ),
    EvSensorDesc(
        key="v2x_savings",
        role_key="v2x_savings_entity",
        icon="mdi:piggy-bank-outline",
        unit="€",
        cap_key="v2x",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    EvSensorDesc(
        key="fuel_saved",
        role_key="fuel_saved_entity",
        icon="mdi:gas-station-off-outline",
        unit="L",
        cap_key="ice_comparison",
        state_class=SensorStateClass.TOTAL,
    ),
    EvSensorDesc(
        key="fuel_cost_savings",
        role_key="fuel_cost_savings_entity",
        icon="mdi:cash-plus",
        unit="€",
        cap_key="ice_comparison",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    EvSensorDesc(
        key="co2_saved",
        role_key="co2_saved_entity",
        icon="mdi:molecule-co2",
        unit="kg",
        cap_key="co2_savings",
        state_class=SensorStateClass.TOTAL,
    ),
    EvSensorDesc(
        key="efficiency_score",
        role_key="efficiency_score_entity",
        icon="mdi:leaf-circle-outline",
        unit="pts",
        cap_key="trips",
        state_class=SensorStateClass.MEASUREMENT,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    mgr: EvCockpitManager = hass.data[DOMAIN]["managers"][entry.entry_id]
    entities = [
        EvCockpitSensor(mgr, desc)
        for desc in SENSOR_DESCRIPTIONS
        if mgr.capabilities.get(desc.cap_key)
    ]
    async_add_entities(entities)


class EvCockpitSensor(SensorEntity):
    """Calculated EV Cockpit metric sensor."""

    _attr_has_entity_name = True

    def __init__(self, manager: EvCockpitManager, desc: EvSensorDesc) -> None:
        self._mgr = manager
        self._desc = desc
        self._attr_unique_id = f"{manager.entry.entry_id}_{desc.key}"
        self._attr_icon = desc.icon
        self._attr_device_class = desc.device_class
        self._attr_state_class = desc.state_class
        self._attr_device_info = manager.device_info

        is_imp = manager.is_imperial_distance
        sym = manager.currency_symbol

        if desc.key == "cost_per_100km":
            self._attr_translation_key = "cost_per_100mi" if is_imp else "cost_per_100km"
            self._attr_native_unit_of_measurement = f"{sym}/100mi" if is_imp else f"{sym}/100km"
            if manager.currency_code == "EUR":
                self._attr_icon = "mdi:currency-eur"
            elif manager.currency_code == "USD":
                self._attr_icon = "mdi:currency-usd"
            elif manager.currency_code == "GBP":
                self._attr_icon = "mdi:currency-gbp"
        elif desc.key == "avg_consumption":
            self._attr_translation_key = desc.key
            self._attr_native_unit_of_measurement = "mi/kWh" if is_imp else "kWh/100km"
        elif desc.key == "home_tariff_price":
            self._attr_translation_key = desc.key
            self._attr_native_unit_of_measurement = f"{sym}/kWh"
        elif desc.key in ("monthly_cost", "v2x_savings", "fuel_cost_savings"):
            self._attr_translation_key = desc.key
            self._attr_native_unit_of_measurement = sym
        elif desc.key == "sub_odometer":
            self._attr_translation_key = desc.key
            self._attr_native_unit_of_measurement = UnitOfLength.MILES if is_imp else UnitOfLength.KILOMETERS
        elif desc.key == "fuel_saved":
            self._attr_translation_key = desc.key
            self._attr_native_unit_of_measurement = "gal" if (is_imp and manager.currency_code != "GBP") else "L"
        else:
            self._attr_translation_key = desc.key
            self._attr_native_unit_of_measurement = desc.unit

    async def async_added_to_hass(self) -> None:
        self._mgr.register_helper_entity(self._desc.role_key, self.entity_id)
        self.async_on_remove(self._mgr.add_listener(self._handle_update))
        self._handle_update()

    @callback
    def _handle_update(self) -> None:
        stats = self._mgr.compute_stats()
        self._attr_native_value = stats.get(self._desc.key)
        if self._desc.key == "efficiency_score":
            self._attr_extra_state_attributes = self._mgr.get_efficiency_score_attributes()
        elif self._desc.key == "avg_consumption":
            self._attr_extra_state_attributes = {
                "estimated": bool(stats.get("avg_consumption_estimated"))
            }
        elif self._desc.key == "cost_per_100km":
            self._attr_extra_state_attributes = {
                "estimated": bool(
                    stats.get("avg_consumption_estimated") or stats.get("price_estimated")
                )
            }
        elif self._desc.key in ("time_to_80", "time_to_100"):
            self._attr_extra_state_attributes = {
                "estimated": bool(stats.get("charge_kw_estimated"))
            }
        self.async_write_ha_state()
