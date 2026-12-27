"""Home zone, wallbox meter, dynamic home tariff, and smart-charge window mixin."""
from __future__ import annotations

from datetime import datetime
import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    CONF_HOME_SMART_CHARGE,
    CONF_HOME_SOLAR_SHARE_ENTITY,
    CONF_HOME_TARIFF_ENTITY,
    CONF_HOME_TARIFF_SURCHARGE,
    CONF_HOME_WALLBOX_CONNECTED_ENTITY,
    CONF_HOME_WALLBOX_DEVICE_ID,
    CONF_HOME_WALLBOX_ENERGY_ENTITY,
    CONF_HOME_WALLBOX_POWER_ENTITY,
    CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY,
    CONF_HOME_WALLBOX_STATUS_ENTITY,
    CONF_HOME_WALLBOX_TRUST_PLUG,
    CONF_HOME_ZONE_ENTITY,
    DEFAULT_HOME_SMART_CHARGE,
    DEFAULT_HOME_TARIFF_ENTITY,
    DEFAULT_HOME_TARIFF_SURCHARGE,
    DEFAULT_HOME_WALLBOX_TRUST_PLUG,
    DEFAULT_HOME_ZONE_ENTITY,
    SENSOR_LOCATION,
)
from ..discovery import discover_wallbox_entities
from ..logic.wallbox import parse_wallbox_charging_state, parse_wallbox_connected_state
from ..logic.cost_ledger import (
    accumulate_active_charge_cost_slice,
    avg_window_price,
    find_cheapest_window_in_slots,
    normalize_tariff_unit,
    parse_tariff_forecast_slots,
)
from ..logic.trip_math import (
    estimate_road_class_breakdown,
    haversine_meters,
)

from ..util import _parse_iso_to_dt, _safe_float

_LOGGER = logging.getLogger(__name__)


class HomeTariffMixin:
    """Home zone, wallbox meter, dynamic home tariff, and smart-charge window mixin."""

    # ------------------------------------------------------------------
    # Universal Dynamic Home Tariff, Wallbox Meter & Smart Charge Window
    # ------------------------------------------------------------------
    @staticmethod
    def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        return haversine_meters(lat1, lon1, lat2, lon2)

    @staticmethod
    def _estimate_road_class_breakdown(trip: dict[str, Any]) -> dict[str, float]:
        """Classify trip distance (km) into urban, rural, and motorway."""
        return estimate_road_class_breakdown(trip)

    @staticmethod
    def _normalize_tariff_unit(raw_val: float, unit_str: str) -> float:
        return normalize_tariff_unit(raw_val, unit_str)

    def get_home_tariff_price(self) -> float | None:
        """Return effective home electricity price in main currency/kWh (supports negative prices)."""
        if not self.home_tariff_entity:
            return None
        st = self.hass.states.get(self.home_tariff_entity)
        if not st:
            return None
        raw = _safe_float(st.state)
        if raw is None or abs(raw) > 1000.0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "")
        price = self._normalize_tariff_unit(raw, unit) + self.home_tariff_surcharge
        return round(price, 4)

    def get_home_wallbox_power_kw(self) -> float | None:
        """Return live wallbox power in kW if a wallbox power sensor is configured."""
        if not self.home_wallbox_power_entity:
            return None
        st = self.hass.states.get(self.home_wallbox_power_entity)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kw = (val / 1000.0) if unit in ("w", "watt", "watts") else val
        return round(max(0.0, kw), 2)

    def get_home_wallbox_energy_kwh(self) -> float | None:
        """Return wallbox energy meter reading in kWh if configured."""
        if not self.home_wallbox_energy_entity:
            return None
        st = self.hass.states.get(self.home_wallbox_energy_entity)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None or val < 0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kwh = (val / 1000.0) if unit in ("wh", "watt_hour", "watt_hours") else val
        return round(kwh, 3)

    def _home_location_label(self, via_evcc: bool = False) -> str:
        lang = str(getattr(self.hass.config, "language", "en") or "en").lower().split("-")[0]
        return {
            "de": "Zuhause",
            "fr": "Domicile",
            "es": "Casa",
            "pt": "Casa",
        }.get(lang, "Home")

    def _is_coords_near_home(self, lat: float | None, lon: float | None) -> bool:
        if lat is None or lon is None:
            return False
        zone_eid = self.home_zone_entity or DEFAULT_HOME_ZONE_ENTITY
        zone_st = self.hass.states.get(zone_eid) if zone_eid else None
        z_lat = _safe_float(zone_st.attributes.get("latitude")) if zone_st else None
        z_lon = _safe_float(zone_st.attributes.get("longitude")) if zone_st else None
        z_rad = _safe_float(zone_st.attributes.get("radius")) if zone_st else None
        if z_lat is None or z_lon is None:
            z_lat = _safe_float(getattr(self.hass.config, "latitude", None))
            z_lon = _safe_float(getattr(self.hass.config, "longitude", None))
        if z_lat is None or z_lon is None:
            return False
        radius_m = min(80.0, max(45.0, float(z_rad or 60.0)))
        return self._haversine_meters(float(lat), float(lon), float(z_lat), float(z_lon)) <= radius_m

    def _init_home_wallbox(self, merged: dict[str, Any]) -> None:
        """Load dynamic tariff and read-only wallbox config with optional device auto-discovery."""
        self.home_tariff_entity: str = str(merged.get(CONF_HOME_TARIFF_ENTITY) or DEFAULT_HOME_TARIFF_ENTITY).strip()
        self.home_tariff_surcharge: float = float(merged.get(CONF_HOME_TARIFF_SURCHARGE, DEFAULT_HOME_TARIFF_SURCHARGE) or 0.0)
        self.home_zone_entity: str = str(merged.get(CONF_HOME_ZONE_ENTITY) or DEFAULT_HOME_ZONE_ENTITY).strip() or DEFAULT_HOME_ZONE_ENTITY
        self.home_smart_charge_enabled: bool = bool(merged.get(CONF_HOME_SMART_CHARGE, DEFAULT_HOME_SMART_CHARGE))
        self.home_wallbox_device_id: str = str(merged.get(CONF_HOME_WALLBOX_DEVICE_ID) or "").strip()
        disc = discover_wallbox_entities(self.hass, self.home_wallbox_device_id) if self.home_wallbox_device_id else {}
        self.home_wallbox_power_entity: str = str(merged.get(CONF_HOME_WALLBOX_POWER_ENTITY) or disc.get(CONF_HOME_WALLBOX_POWER_ENTITY) or "").strip()
        self.home_wallbox_energy_entity: str = str(merged.get(CONF_HOME_WALLBOX_ENERGY_ENTITY) or disc.get(CONF_HOME_WALLBOX_ENERGY_ENTITY) or "").strip()
        self.home_wallbox_session_energy_entity: str = str(merged.get(CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY) or disc.get(CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY) or "").strip()
        self.home_wallbox_status_entity: str = str(merged.get(CONF_HOME_WALLBOX_STATUS_ENTITY) or disc.get(CONF_HOME_WALLBOX_STATUS_ENTITY) or "").strip()
        self.home_wallbox_connected_entity: str = str(merged.get(CONF_HOME_WALLBOX_CONNECTED_ENTITY) or disc.get(CONF_HOME_WALLBOX_CONNECTED_ENTITY) or "").strip()
        self.home_wallbox_trust_plug: bool = bool(merged.get(CONF_HOME_WALLBOX_TRUST_PLUG, DEFAULT_HOME_WALLBOX_TRUST_PLUG))
        self.home_solar_share_entity: str = str(merged.get(CONF_HOME_SOLAR_SHARE_ENTITY) or disc.get(CONF_HOME_SOLAR_SHARE_ENTITY) or "").strip()

    def _watched_home_wallbox_entities(self) -> tuple[str, ...]:
        return (
            self.home_tariff_entity,
            self.home_wallbox_power_entity,
            self.home_wallbox_energy_entity,
            self.home_wallbox_session_energy_entity,
            self.home_wallbox_status_entity,
            self.home_wallbox_connected_entity,
            self.home_solar_share_entity,
        )

    def _is_vehicle_away_from_home(self) -> bool:
        """Return True if ignition is on or fresh vehicle GPS clearly shows > 150 m away from home."""
        if self.is_ignition_on():
            return True
        if self.home_wallbox_trust_plug:
            return False
        gps_lu = self.get_gps_last_updated_ts()
        if gps_lu is not None and (dt_util.now().timestamp() - gps_lu) > 1800.0:
            return False
        pt = self.get_gps_coords()
        if not pt:
            return False
        zone_eid = self.home_zone_entity or DEFAULT_HOME_ZONE_ENTITY
        zone_st = self.hass.states.get(zone_eid) if zone_eid else None
        z_lat = _safe_float(zone_st.attributes.get("latitude")) if zone_st else None
        z_lon = _safe_float(zone_st.attributes.get("longitude")) if zone_st else None
        if z_lat is None or z_lon is None:
            z_lat = _safe_float(getattr(self.hass.config, "latitude", None))
            z_lon = _safe_float(getattr(self.hass.config, "longitude", None))
        if z_lat is None or z_lon is None:
            return False
        return self._haversine_meters(pt[0], pt[1], float(z_lat), float(z_lon)) > 150.0

    def get_home_wallbox_session_energy_kwh(self) -> float | None:
        """Return session energy delivered by the wallbox in kWh if configured."""
        if not self.home_wallbox_session_energy_entity:
            return None
        st = self.hass.states.get(self.home_wallbox_session_energy_entity)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None or val < 0:
            return None
        unit = str(st.attributes.get("unit_of_measurement") or "").strip().lower()
        kwh = (val / 1000.0) if unit in ("wh", "watt_hour", "watt_hours") else val
        return round(kwh, 3)

    def get_home_solar_share_pct(self) -> float | None:
        """Return solar/PV share percentage (0–100) from optional generic home solar entity."""
        if not self.home_solar_share_entity:
            return None
        st = self.hass.states.get(self.home_solar_share_entity)
        if not st:
            return None
        val = _safe_float(st.state)
        if val is None:
            return None
        return round(max(0.0, min(100.0, val)), 1)

    def is_home_wallbox_charging(self) -> bool:
        """Return True if a configured home wallbox is actively charging this vehicle."""
        if not (self.home_wallbox_power_entity or self.home_wallbox_status_entity):
            return False
        if self._is_vehicle_away_from_home():
            return False
        wb_kw = self.get_home_wallbox_power_kw()
        if wb_kw is not None and wb_kw > 0.5:
            return True
        if self.home_wallbox_status_entity:
            st = self.hass.states.get(self.home_wallbox_status_entity)
            if st and parse_wallbox_charging_state(st.state) is True:
                return True
        return False

    def is_home_wallbox_connected(self) -> bool:
        """Return True if a configured home wallbox reports the car is connected."""
        if not (self.home_wallbox_connected_entity or self.home_wallbox_status_entity or self.home_wallbox_power_entity):
            return False
        if self._is_vehicle_away_from_home():
            return False
        if self.is_home_wallbox_charging():
            return True
        if self.home_wallbox_connected_entity:
            st = self.hass.states.get(self.home_wallbox_connected_entity)
            if st and parse_wallbox_connected_state(st.state) is True:
                return True
        if self.home_wallbox_status_entity:
            st = self.hass.states.get(self.home_wallbox_status_entity)
            if st and parse_wallbox_connected_state(st.state) is True:
                return True
        return False

    def is_at_home(self, active_session: dict[str, Any] | None = None) -> bool:
        """Car- & wallbox-agnostic home detection (EVCC, wallbox, HA zone, GPS radius)."""
        # 0. Connected EVCC loadpoint or home wallbox matching this vehicle proves home charging
        if self.is_evcc_active_for_vehicle() or self.is_home_wallbox_connected():
            return True

        # 1. Active wallbox power sensor proves home charging even in garages without GPS
        wb_kw = self.get_home_wallbox_power_kw()
        if wb_kw is not None and wb_kw > 0.25:
            return True

        # 2. Active wallbox energy counter increased during current session
        if active_session is not None:
            wb_start = _safe_float(active_session.get("wb_energy_start"))
            wb_now = self.get_home_wallbox_energy_kwh()
            if wb_start is not None and wb_now is not None and (wb_now - wb_start) >= 0.05:
                return True

        # 3. Vehicle location entity (zone state name OR GPS distance to configured home zone)
        loc_eid = self.sensors.get(SENSOR_LOCATION)
        zone_eid = self.home_zone_entity or DEFAULT_HOME_ZONE_ENTITY
        zone_st = self.hass.states.get(zone_eid) if zone_eid else None

        if loc_eid:
            loc_st = self.hass.states.get(loc_eid)
            if loc_st:
                pt = self.get_gps_coords()
                if pt:
                    z_lat = _safe_float(zone_st.attributes.get("latitude")) if zone_st else None
                    z_lon = _safe_float(zone_st.attributes.get("longitude")) if zone_st else None
                    z_rad = _safe_float(zone_st.attributes.get("radius")) if zone_st else None
                    if z_lat is None or z_lon is None:
                        z_lat = _safe_float(getattr(self.hass.config, "latitude", None))
                        z_lon = _safe_float(getattr(self.hass.config, "longitude", None))
                    if z_lat is not None and z_lon is not None:
                        radius_m = min(80.0, max(45.0, float(z_rad or 60.0)))
                        return self._haversine_meters(pt[0], pt[1], z_lat, z_lon) <= radius_m
                st_low = str(loc_st.state or "").strip().lower()
                accepted_names = {"home", "zuhause"}
                if zone_eid and "." in zone_eid:
                    accepted_names.add(zone_eid.split(".", 1)[1].strip().lower())
                if zone_st:
                    fn = str(zone_st.attributes.get("friendly_name") or "").strip().lower()
                    if fn:
                        accepted_names.add(fn)
                if st_low in accepted_names:
                    return True
            return False

        # 4. Fallback for cars WITHOUT GPS/location sensor and WITHOUT wallbox sensor:
        #    if user explicitly configured a home tariff sensor, apply it to AC charging (<24 kW)
        if self.has_home_tariff_config and not self.home_wallbox_power_entity and not self.home_wallbox_energy_entity:
            return not self.is_dc_charging_now()
        return False

    def _effective_active_charge_kw(self, is_home: bool) -> float:
        if is_home:
            if self.is_evcc_active_for_vehicle():
                evcc_kw = self.get_evcc_power_kw()
                if evcc_kw is not None and evcc_kw > 0.1:
                    return evcc_kw
            wb_kw = self.get_home_wallbox_power_kw()
            if wb_kw is not None and wb_kw > 0.1:
                return wb_kw
        return self.get_charge_power_kw()

    def _accumulate_active_charge_cost(self, now_ts: float | None = None) -> None:
        """Integrate time-weighted energy & cost slice for the currently active charge session."""
        sess = self._active_charge
        if not sess:
            return
        ts = now_ts if now_ts is not None else dt_util.now().timestamp()

        if not sess.get("is_home") and self.is_at_home(sess):
            sess["is_home"] = True
        is_home = bool(sess.get("is_home"))
        accumulate_active_charge_cost_slice(
            sess,
            now_ts=ts,
            is_home=is_home,
            cur_kw=self._effective_active_charge_kw(is_home),
            cur_price=self.get_home_tariff_price() if is_home else None,
        )

    def extract_tariff_forecast_slots(self) -> list[tuple[datetime, datetime, float]]:
        """Parse upcoming price slots from any common HA dynamic tariff integration."""
        if not self.home_tariff_entity:
            return []
        st = self.hass.states.get(self.home_tariff_entity)
        if not st or not isinstance(st.attributes, dict):
            return []
        local_today = dt_util.as_local(dt_util.now()).replace(hour=0, minute=0, second=0, microsecond=0)
        return parse_tariff_forecast_slots(
            st.attributes,
            surcharge=self.home_tariff_surcharge,
            local_today=local_today,
            parse_iso_dt=_parse_iso_to_dt,
        )

    @staticmethod
    def _avg_window_price(
        slots: list[tuple[datetime, datetime, float]],
        cand: datetime,
        dur_sec: float,
    ) -> float | None:
        return avg_window_price(slots, cand, dur_sec)

    def find_cheapest_charge_start(
        self,
        local_now: datetime,
        dep_dt: datetime,
        dur_sec: float,
    ) -> tuple[datetime, float] | None:
        slots = self.extract_tariff_forecast_slots()
        return find_cheapest_window_in_slots(
            slots,
            local_now,
            dep_dt,
            dur_sec,
            fallback_price=(self.get_home_tariff_price() or 0.0),
        )
