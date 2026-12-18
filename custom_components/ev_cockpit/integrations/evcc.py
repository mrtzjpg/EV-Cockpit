"""EVCC loadpoint sensor reader and payload mixin."""
from __future__ import annotations

import logging
from typing import Any



from ..const import (
    CONF_EVCC_MODE_ENTITY,
    CONF_EVCC_SOLAR_PCT_ENTITY,
    CONF_EVCC_SESSION_ENERGY_ENTITY,
    CONF_EVCC_SESSION_PRICE_ENTITY,
    CONF_EVCC_LIMIT_SOC_ENTITY,
    CONF_EVCC_VEHICLE_NAME_ENTITY,
    DEFAULT_HOME_ZONE_ENTITY,
    SENSOR_LOCATION,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class EvccMixin:
    """EVCC loadpoint sensor reader and payload mixin."""

    # ------------------------------------------------------------------
    # EVCC (ha-evcc) Loadpoint helpers
    # ------------------------------------------------------------------
    def _evcc_state(self, key: str):
        eid = self.evcc_entities.get(key)
        return self.hass.states.get(eid) if eid else None

    def _evcc_float(self, key: str) -> float | None:
        st = self._evcc_state(key)
        return _safe_float(st.state) if st else None

    def get_evcc_vehicle_name(self) -> str:
        st = self._evcc_state(CONF_EVCC_VEHICLE_NAME_ENTITY)
        if not st:
            return ""
        val = str(st.state or "").strip()
        return "" if val.lower() in ("unknown", "unavailable", "none", "") else val

    def is_evcc_vehicle_match(self) -> bool:
        """Return True if the EVCC loadpoint currently belongs to this vehicle (guards multi-EV households)."""
        if not self.has_evcc_config:
            return False
        cur_veh = self.get_evcc_vehicle_name()
        if self.evcc_vehicle_match:
            if not cur_veh:
                return False
            m_low = self.evcc_vehicle_match.lower()
            v_low = cur_veh.lower()
            return m_low == v_low or m_low in v_low or v_low in m_low
        # No explicit vehicle filter set: ensure this car isn't clearly far away from home via GPS
        loc_eid = self.sensors.get(SENSOR_LOCATION)
        if loc_eid:
            pt = self.get_gps_coords()
            zone_eid = self.home_zone_entity or DEFAULT_HOME_ZONE_ENTITY
            zone_st = self.hass.states.get(zone_eid) if zone_eid else None
            z_lat = _safe_float(zone_st.attributes.get("latitude")) if zone_st else _safe_float(getattr(self.hass.config, "latitude", None))
            z_lon = _safe_float(zone_st.attributes.get("longitude")) if zone_st else _safe_float(getattr(self.hass.config, "longitude", None))
            z_rad = _safe_float(zone_st.attributes.get("radius")) if zone_st else 150.0
            if pt and z_lat is not None and z_lon is not None:
                if self._haversine_meters(pt[0], pt[1], z_lat, z_lon) > max(350.0, float(z_rad or 150.0) * 2.0):
                    return False
        return True

    def is_evcc_connected(self) -> bool:
        if not self.has_evcc_config:
            return False
        st = self._evcc_state("evcc_connected_entity")
        if st:
            return str(st.state or "").strip().lower() in ("on", "true", "1", "connected", "yes")
        # Fallback if only power/session energy entities were manually mapped
        pwr = self.get_evcc_power_kw()
        if pwr is not None and pwr > 0.25:
            return True
        return False

    def is_evcc_charging(self) -> bool:
        if not self.has_evcc_config:
            return False
        st = self._evcc_state("evcc_charging_entity")
        if st:
            return str(st.state or "").strip().lower() in ("on", "true", "1", "charging", "active")
        pwr = self.get_evcc_power_kw()
        return pwr is not None and pwr > 0.25

    def is_evcc_active_for_vehicle(self) -> bool:
        return self.has_evcc_config and self.is_evcc_connected() and self.is_evcc_vehicle_match()

    def get_evcc_power_kw(self) -> float | None:
        st = self._evcc_state("evcc_power_entity")
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kw = (val / 1000.0) if (unit in ("w", "watt", "watts") or (not unit and val > 50.0)) else val
        return round(max(0.0, kw), 2)

    def get_evcc_session_energy_kwh(self) -> float | None:
        st = self._evcc_state(CONF_EVCC_SESSION_ENERGY_ENTITY)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None or val < 0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kwh = (val / 1000.0) if unit in ("wh", "watt_hour", "watt_hours") else val
        return round(kwh, 2)

    def get_evcc_total_energy_kwh(self) -> float | None:
        st = self._evcc_state("evcc_total_energy_entity")
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None or val < 0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kwh = (val / 1000.0) if unit in ("wh", "watt_hour", "watt_hours") else val
        return round(kwh, 3)

    def get_evcc_solar_pct(self) -> float | None:
        val = self._evcc_float(CONF_EVCC_SOLAR_PCT_ENTITY)
        if val is None:
            return None
        return round(max(0.0, min(100.0, val)), 1)

    def get_evcc_session_price(self) -> float | None:
        val = self._evcc_float(CONF_EVCC_SESSION_PRICE_ENTITY)
        if val is None:
            return None
        return round(max(0.0, val), 2)

    def get_evcc_session_price_per_kwh(self) -> float | None:
        st = self._evcc_state("evcc_session_price_per_kwh_entity")
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "")
        return round(self._normalize_tariff_unit(val, unit), 4)

    def _build_evcc_payload(self) -> dict[str, Any] | None:
        if not self.has_evcc_config:
            return None
        mode_st = self._evcc_state(CONF_EVCC_MODE_ENTITY)
        mode_val = str(mode_st.state or "").strip() if mode_st else ""
        if mode_val.lower() in ("unknown", "unavailable", "none"):
            mode_val = ""
        raw_mode_opts = mode_st.attributes.get("options") if mode_st and isinstance(mode_st.attributes, dict) else None
        mode_opts = [str(o) for o in raw_mode_opts] if isinstance(raw_mode_opts, list) else []

        lim_st = self._evcc_state(CONF_EVCC_LIMIT_SOC_ENTITY)
        lim_val = _safe_float(lim_st.state) if lim_st else None

        ph_st = self._evcc_state("evcc_phases_entity")
        ph_val = str(ph_st.state or "").strip() if ph_st else ""
        if ph_val.lower() in ("unknown", "unavailable", "none"):
            ph_val = ""
        raw_ph_opts = ph_st.attributes.get("options") if ph_st and isinstance(ph_st.attributes, dict) else None
        ph_opts = [str(o) for o in raw_ph_opts] if isinstance(raw_ph_opts, list) else []

        plan_st = self._evcc_state("evcc_plan_active_entity")
        plan_active = bool(plan_st and str(plan_st.state or "").strip().lower() in ("on", "true", "1", "active"))

        connected = self.is_evcc_connected()
        veh_match = self.is_evcc_vehicle_match()
        paused = bool(
            self._active_charge
            and self._active_charge.get("via_evcc")
            and self._active_charge.get("paused_since_ts") is not None
        )

        return {
            "configured": True,
            "connected": connected,
            "charging": self.is_evcc_charging(),
            "paused": paused,
            "vehicle_match": veh_match,
            "active_for_vehicle": connected and veh_match,
            "mode": mode_val,
            "mode_options": mode_opts,
            "mode_entity": self.evcc_entities.get(CONF_EVCC_MODE_ENTITY, ""),
            "limit_soc": round(lim_val) if lim_val is not None else None,
            "limit_soc_entity": self.evcc_entities.get(CONF_EVCC_LIMIT_SOC_ENTITY, ""),
            "phases": ph_val,
            "phases_options": ph_opts,
            "phases_entity": self.evcc_entities.get("evcc_phases_entity", ""),
            "solar_pct": self.get_evcc_solar_pct(),
            "session_kwh": self.get_evcc_session_energy_kwh(),
            "session_cost": self.get_evcc_session_price(),
            "session_price_per_kwh": self.get_evcc_session_price_per_kwh(),
            "power_kw": self.get_evcc_power_kw(),
            "plan_active": plan_active,
            "vehicle_name": self.get_evcc_vehicle_name(),
        }
