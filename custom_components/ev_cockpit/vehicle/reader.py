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
    SENSOR_CLIMATE_STATUS,
    SENSOR_CLIMATE_REMAINING,
    SENSOR_IGNITION,
    SENSOR_LOCATION,
    SENSOR_LOCK,
    SENSOR_ODOMETER,
    SENSOR_PLUG,
    SENSOR_POWER,
    SENSOR_RANGE,
    SENSOR_SOC,
)
from ..logic.climate_control import parse_remaining_minutes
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

    def get_range_km(self) -> float | None:
        """Return vehicle-reported remaining range converted to km."""
        eid = self.sensors.get(SENSOR_RANGE)
        if not eid:
            return None
        st = self.hass.states.get(eid)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None or val <= 0.0:
            return None
        unit = str(st.attributes.get("unit_of_measurement", "")).strip().lower()
        if unit in ("mi", "mile", "miles"):
            return val * KM_PER_MILE
        if unit == "m" and val > 5000.0:
            return val / 1000.0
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
        if self.is_home_wallbox_charging() or self.is_home_wallbox_connected():
            wb_kw = self.get_home_wallbox_power_kw()
            if wb_kw is not None and wb_kw > 0.05:
                return wb_kw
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
        if self.is_home_wallbox_charging():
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
        if self.is_evcc_active_for_vehicle() or self.is_home_wallbox_connected():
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

    def auto_fill_discovered_sensors(self) -> list[str]:
        """Auto-fill newly introduced optional sensors (climate status & remaining time) without reconfiguration."""
        if not self.vehicle_device_id:
            return []
        missing_keys = [k for k in (SENSOR_CLIMATE_STATUS, SENSOR_CLIMATE_REMAINING) if not self.sensors.get(k)]
        if not missing_keys:
            return []
        from ..discovery import compute_capabilities, discover_vehicle_entities

        detected = discover_vehicle_entities(self.hass, self.vehicle_device_id)
        added: list[str] = []
        for key in missing_keys:
            cand = detected.get(key)
            if not cand or cand == self.sensors.get(SENSOR_CLIMATE):
                continue
            self.sensors[key] = cand
            added.append(key)
            _LOGGER.info("EV Cockpit (%s): auto-discovered %s -> %s", self.vehicle_name, key, cand)
        if added:
            self.capabilities = compute_capabilities(self.sensors, hass=self.hass)
            self.capabilities["home_tariff"] = bool(self.home_tariff_entity)
            self.capabilities["evcc"] = bool(self.evcc_entities)
            self.capabilities["ice_comparison"] = bool(self.ice_comparison_enabled and self.capabilities.get("charge"))
            self.capabilities["co2_savings"] = bool(
                self.ice_comparison_enabled and self.show_co2_savings and self.capabilities.get("charge")
            )
        return added

    def get_climate_remaining_min(self) -> float | None:
        """Return vehicle-reported remaining climate/remote-start runtime in minutes, if available."""
        now_ts = dt_util.now().timestamp()
        for key in (SENSOR_CLIMATE_REMAINING, SENSOR_CLIMATE_STATUS, SENSOR_CLIMATE):
            eid = self.sensors.get(key)
            if not eid:
                continue
            st = self.hass.states.get(eid)
            if not st:
                continue
            attrs = dict(st.attributes or {})
            unit = str(attrs.get("unit_of_measurement") or "")
            val = (
                parse_remaining_minutes(st.state, unit=unit, attrs=attrs, now_ts=now_ts)
                if key == SENSOR_CLIMATE_REMAINING
                else parse_remaining_minutes(None, unit=unit, attrs=attrs, now_ts=now_ts)
            )
            if val is not None:
                return val
        return None

    def is_climate_active(self) -> bool:
        status_eid = self.sensors.get(SENSOR_CLIMATE_STATUS)
        if status_eid:
            st_status = self.hass.states.get(status_eid)
            if st_status and is_climate_state_active(
                st_status.state, dict(st_status.attributes or {}), CLIMATE_ACTIVE_STATES
            ):
                return True
        clim_eid = self.sensors.get(SENSOR_CLIMATE)
        if clim_eid:
            st = self.hass.states.get(clim_eid)
            if st and is_climate_state_active(st.state, dict(st.attributes or {}), CLIMATE_ACTIVE_STATES):
                return True
        if (
            (clim_eid or status_eid)
            and self._climate_cmd_started_ts > 0
            and (dt_util.now().timestamp() - self._climate_cmd_started_ts) <= 150.0
        ):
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

    def get_gps_last_updated_ts(self) -> float | None:
        loc_eid = self.sensors.get(SENSOR_LOCATION)
        if not loc_eid:
            return None
        st = self.hass.states.get(loc_eid)
        lu = getattr(st, "last_updated", None) if st else None
        return lu.timestamp() if isinstance(lu, datetime) else None
