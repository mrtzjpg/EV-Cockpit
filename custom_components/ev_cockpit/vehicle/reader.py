"""Live vehicle sensor reader and unit helper mixin."""
from __future__ import annotations

from datetime import datetime
import logging


from homeassistant.util import dt as dt_util

from ..const import (
    CHARGING_STATES,
    KM_PER_MILE,
    get_currency_symbol,
    CLIMATE_ACTIVE_STATES,
    IGNITION_ON_STATES,
    PLUGGED_STATES,
    SENSOR_CHARGING,
    SENSOR_CLIMATE,
    SENSOR_IGNITION,
    SENSOR_LOCATION,
    SENSOR_LOCK,
    SENSOR_ODOMETER,
    SENSOR_PLUG,
    SENSOR_POWER,
    SENSOR_SOC,
)
from ..logic.climate_scheduler import is_climate_state_active
from ..logic.notifications_math import (
    parse_lock_status,
)

from ..util import _parse_iso_to_dt, _safe_float

_LOGGER = logging.getLogger(__name__)


class VehicleReaderMixin:
    """Live vehicle sensor reader and unit helper mixin."""

    # ------------------------------------------------------------------
    # Live vehicle reading helpers
    # ------------------------------------------------------------------
    @property
    def is_imperial_distance(self) -> bool:
        unit = str(getattr(self.hass.config.units, "length_unit", "km") or "km").strip().lower()
        return unit in ("mi", "mile", "miles")

    @property
    def temperature_unit(self) -> str:
        return str(getattr(self.hass.config.units, "temperature_unit", "°C") or "°C")

    @property
    def is_fahrenheit(self) -> bool:
        return self.temperature_unit.endswith("F")

    @property
    def currency_code(self) -> str:
        return str(getattr(self.hass.config, "currency", "EUR") or "EUR").strip().upper()

    @property
    def currency_symbol(self) -> str:
        return get_currency_symbol(self.currency_code)

    def get_sensor_float(self, sensor_key: str) -> float | None:
        eid = self.sensors.get(sensor_key)
        if not eid:
            return None
        st = self.hass.states.get(eid)
        return _safe_float(st.state) if st else None

    def get_odometer_km(self) -> float | None:
        eid = self.sensors.get(SENSOR_ODOMETER)
        if not eid:
            return None
        st = self.hass.states.get(eid)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement", "")).strip().lower()
        if unit in ("mi", "mile", "miles"):
            return val * KM_PER_MILE
        return val

    def get_charge_power_kw(self) -> float:
        power_eid = self.sensors.get(SENSOR_POWER)
        if power_eid:
            st = self.hass.states.get(power_eid)
            if st:
                val = _safe_float(st.state)
                if val is not None:
                    unit = str(st.attributes.get("unit_of_measurement", "")).strip().lower()
                    return round(val / 1000.0 if unit in ("w", "watt") else val, 2)
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st:
                for attr_name in ("chargePowerKw", "charging_power", "charge_power", "chargePower", "chargingPowerKw"):
                    val = _safe_float(st.attributes.get(attr_name))
                    if val is not None:
                        return round(val / 1000.0 if val > 500 else val, 2)
        if self.is_evcc_active_for_vehicle():
            evcc_kw = self.get_evcc_power_kw()
            if evcc_kw is not None and evcc_kw > 0.05:
                return evcc_kw
        return 0.0

    def get_charging_type_hint(self) -> str:
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st:
                raw = st.attributes.get("chargingType") or st.attributes.get("chargerType") or st.attributes.get("charging_type")
                if raw:
                    return str(raw).strip().upper()
        return ""

    def is_charging(self) -> bool:
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st:
                for raw in (
                    st.state,
                    st.attributes.get("chargingStatus"),
                    st.attributes.get("charging_status"),
                ):
                    if raw is not None and str(raw).strip().lower() in CHARGING_STATES:
                        return True
        if self.is_evcc_active_for_vehicle() and self.is_evcc_charging():
            return True
        return self.get_charge_power_kw() > 0.5

    def get_live_charging_soc(self) -> float | None:
        """Return freshest SoC during active charging (checks charging_entity stateOfCharge attribute first)."""
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st:
                for attr_name in ("stateOfCharge", "state_of_charge", "soc"):
                    val = _safe_float(st.attributes.get(attr_name))
                    if val is not None and 0.0 <= val <= 100.0:
                        return val
        return self.get_sensor_float(SENSOR_SOC)

    def get_charger_energy_output_kwh(self) -> float | None:
        """Return live energy delivered in current session if exposed by charging_entity."""
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if not chg_eid:
            return None
        st = self.hass.states.get(chg_eid)
        if not st:
            return None
        for attr_name in ("chargerEnergyOutput", "charger_energy_output", "energyAdded", "energy_added"):
            val = _safe_float(st.attributes.get(attr_name))
            if val is not None and val >= 0.0:
                return round(val / 1000.0 if val > 500.0 else val, 2)
        return None

    def get_charging_estimated_end_dt(self) -> datetime | None:
        """Return vehicle-reported estimated charging completion time if available and in the future."""
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if not chg_eid:
            return None
        st = self.hass.states.get(chg_eid)
        if not st:
            return None
        for attr_name in ("estimatedEndTime", "estimated_end_time", "chargeEndTime", "charge_end_time"):
            raw = st.attributes.get(attr_name)
            dt_end = _parse_iso_to_dt(raw)
            if dt_end is not None:
                now_local = dt_util.as_local(dt_util.now())
                diff_s = (dt_end - now_local).total_seconds()
                if -60.0 <= diff_s <= 72 * 3600.0:
                    return dt_end
        return None

    def is_plugged(self) -> bool:
        if self.is_charging():
            return True
        plug_eid = self.sensors.get(SENSOR_PLUG)
        if plug_eid:
            st = self.hass.states.get(plug_eid)
            if st and str(st.state).strip().lower() in PLUGGED_STATES:
                return True
        chg_eid = self.sensors.get(SENSOR_CHARGING)
        if chg_eid:
            st = self.hass.states.get(chg_eid)
            if st:
                for attr_name in ("plugStatus", "plug_status"):
                    raw = st.attributes.get(attr_name)
                    if raw is not None and str(raw).strip().lower() in PLUGGED_STATES:
                        return True
        if self.is_evcc_active_for_vehicle():
            return True
        return False

    def is_dc_charging_now(self) -> bool:
        kw = self.get_charge_power_kw()
        ctype = self.get_charging_type_hint()
        if any(tok in ctype for tok in ("DC", "FAST", "HPC", "CCS", "SUPER")):
            return True
        if "AC" in ctype and kw > 0.5 and kw <= 22.5:
            return False
        return kw > 22.0 or kw <= 0.1

    def is_ignition_on(self) -> bool:
        ign_eid = self.sensors.get(SENSOR_IGNITION)
        if not ign_eid:
            return False
        st = self.hass.states.get(ign_eid)
        return bool(st and str(st.state).strip().lower() in IGNITION_ON_STATES)

    def get_lock_status(self) -> str | None:
        lock_eid = self.sensors.get(SENSOR_LOCK)
        if not lock_eid:
            return None
        st = self.hass.states.get(lock_eid)
        if not st:
            return None
        return parse_lock_status(lock_eid, st.state, st.attributes or {})

    def is_climate_active(self) -> bool:
        clim_eid = self.sensors.get(SENSOR_CLIMATE)
        if not clim_eid:
            return False
        st = self.hass.states.get(clim_eid)
        if st and is_climate_state_active(st.state, dict(st.attributes or {}), CLIMATE_ACTIVE_STATES):
            return True
        if self._climate_cmd_started_ts > 0 and (dt_util.now().timestamp() - self._climate_cmd_started_ts) <= 150.0:
            return True
        return False

    def _is_comfort_entity_active(self, sensor_key: str) -> bool:
        eid = self.sensors.get(sensor_key)
        if not eid:
            return False
        st = self.hass.states.get(eid)
        if not st:
            return False
        low = str(st.state or "").strip().lower()
        return low not in ("", "off", "none", "false", "0", "aus", "unknown", "unavailable", "inactive")

    def get_gps_coords(self) -> list[float] | None:
        loc_eid = self.sensors.get(SENSOR_LOCATION)
        if not loc_eid:
            return None
        st = self.hass.states.get(loc_eid)
        if not st:
            return None
        lat = _safe_float(st.attributes.get("latitude"))
        lon = _safe_float(st.attributes.get("longitude"))
        if lat is not None and lon is not None:
            return [round(lat, 5), round(lon, 5)]
        return None
