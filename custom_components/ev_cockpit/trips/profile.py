"""Sub-SoC runtime wrapper, charge-log entry parser, and trip profile builder mixin."""
from __future__ import annotations

import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    DEFAULT_VEHICLE_WEIGHT_KG,
    ISO3_TO_ISO2,
    SENSOR_CHARGE_LOG,
    SENSOR_SOC,
)
from ..logic.charging_math import (
    estimate_dc_tapering_minutes,
)
from ..logic.charging_session import (
    parse_charge_log_entry,
)
from ..logic.sub_soc import (
    compute_avg_consumption_with_meta,
    compute_catalog_fallback_consumption,
    compute_consumption_cal_factor,
    compute_learned_consumption,
    init_sub_soc_state,
    resolve_sub_soc,
    update_sub_soc_from_odometer,
    update_sub_soc_from_soc,
)
from ..logic.trip_math import (
    interp_elevation_at_km,
    speed_consumption_factor,
)
from ..logic.trip_profile import (
    build_trip_profile_from_nodes,
    extract_nodes_from_stored_profile,
)

from ..util import _parse_iso_to_dt

_LOGGER = logging.getLogger(__name__)


class TripProfileMixin:
    """Sub-SoC runtime wrapper, charge-log entry parser, and trip profile builder mixin."""

    # ------------------------------------------------------------------
    # FordPass / Vehicle Charge Log Parser (energytransferlogentry)
    # ------------------------------------------------------------------
    def extract_charge_log_entry(self) -> dict[str, Any] | None:
        log_eid = self.sensors.get(SENSOR_CHARGE_LOG)
        if not log_eid:
            return None
        st = self.hass.states.get(log_eid)
        if not st:
            return None
        return parse_charge_log_entry(
            st.state,
            st.attributes or {},
            avg_price_per_kwh=self.avg_price_per_kwh,
            odometer_km=self.get_odometer_km(),
            now_dt=dt_util.now(),
            parse_iso_dt=_parse_iso_to_dt,
            extract_cpo_name=self._extract_cpo_name,
            iso3_to_iso2=ISO3_TO_ISO2,
            lang=str(getattr(self.hass.config, "language", "de") or "de"),
        )

    # ------------------------------------------------------------------
    # Aggregated metrics for native HA sensors
    # ------------------------------------------------------------------
    def _estimate_dc_tapering_minutes(self, soc: float, target_soc: float, current_kw: float) -> float:
        p_curve = self._vehicle_profile.get("dc_curve") if self._vehicle_profile else None
        return estimate_dc_tapering_minutes(
            soc,
            target_soc,
            current_kw,
            self.battery_capacity_kwh,
            self.storage.charges,
            vehicle_dc_curve=p_curve,
        )

    # ------------------------------------------------------------------
    # Persistent Backend Sub-SoC Estimator (continuous across trips)
    # ------------------------------------------------------------------
    def get_consumption_cal_factor(self) -> float:
        """Return global consumption calibration factor derived from onboard computer baseline (1.0 = uncalibrated)."""
        e_km, e_kwh = self.storage.total_trip_energy_totals()
        return compute_consumption_cal_factor(self.storage.settings or {}, e_km, e_kwh)

    def get_consumption_baseline_dict(self) -> dict[str, Any]:
        s = self.storage.settings or {}
        return {
            "km": float(s.get("cons_baseline_km") or 0.0),
            "kwh_100": float(s.get("cons_baseline_kwh_100") or 0.0),
            "ref_km": float(s.get("cons_baseline_ref_km") or 0.0),
            "ref_kwh": float(s.get("cons_baseline_ref_kwh") or 0.0),
            "cal_factor": self.get_consumption_cal_factor(),
            "updated_at": str(s.get("cons_baseline_updated_at") or ""),
        }

    def get_catalog_fallback_consumption(self) -> float:
        """Return weighted mixed reference consumption from the active vehicle catalog profile (or 17.2)."""
        return compute_catalog_fallback_consumption(
            self.ref_urban_kwh_100,
            self.ref_rural_kwh_100,
            self.ref_motorway_kwh_100,
            has_profile=bool(self._vehicle_profile),
        )

    def compute_avg_consumption_with_meta(self) -> tuple[float, bool]:
        """Compute average consumption (kWh/100km) and whether it falls back to an estimate."""
        e_km, e_kwh = self.storage.total_trip_energy_totals()
        return compute_avg_consumption_with_meta(
            self.storage.settings or {},
            e_km,
            e_kwh,
            self.get_catalog_fallback_consumption(),
        )

    def compute_avg_consumption_kwh_per_100km(self, fallback: float | None = None) -> float:
        """Compute continuous average consumption (kWh/100km), applying global calibration + measured trips."""
        val, is_est = self.compute_avg_consumption_with_meta()
        if is_est and fallback is not None:
            return fallback
        return val

    def _get_learned_consumption_kwh_per_100km(self) -> float:
        return compute_learned_consumption(
            self.storage.settings or {},
            self.storage.trips,
            lambda fb: self.compute_avg_consumption_kwh_per_100km(fallback=fb),
        )

    def _init_sub_soc(self) -> bool:
        """Initialize or resync persistent Sub-SoC state from live sensors."""
        return init_sub_soc_state(
            self.storage.settings,
            self.get_sensor_float(SENSOR_SOC),
            self.get_odometer_km(),
            dt_util.now().timestamp(),
        )

    def get_sub_soc(self) -> float | None:
        """Return current fractional SoC (native decimal or persistent Sub-SoC estimate)."""
        return resolve_sub_soc(
            self.storage.settings,
            self.get_sensor_float(SENSOR_SOC),
            dt_util.now().timestamp(),
        )

    def _update_sub_soc_from_soc(self, raw_soc: float | None, now_ts: float | None = None) -> bool:
        """Calibrate persistent Sub-SoC estimate on raw SoC sensor updates. Returns True if persisted state should save."""
        ts = now_ts if now_ts is not None else dt_util.now().timestamp()
        return update_sub_soc_from_soc(
            self.storage.settings,
            raw_soc,
            ts,
            cur_km=self.get_odometer_km(),
        )

    def _update_sub_soc_from_odometer(self, odo_km: float | None, now_ts: float | None = None) -> None:
        """Advance persistent Sub-SoC estimate on odometer increases (avoiding double deduction)."""
        ts = now_ts if now_ts is not None else dt_util.now().timestamp()
        range_km = self.get_range_km() if hasattr(self, "get_range_km") else None
        update_sub_soc_from_odometer(
            self.storage.settings,
            odo_km,
            ts,
            battery_capacity_kwh=float(self.battery_capacity_kwh or 77.0),
            learned_cons_kwh_100=self._get_learned_consumption_kwh_per_100km(),
            range_km=range_km,
            init_fn=self._init_sub_soc,
        )

    def _record_active_trip_node(self, now_ts: float | None = None) -> None:
        """Append (ts, km, sub_soc) and compact raw telemetry [ts, km, raw_soc] to active trip."""
        if self._active_trip is None:
            return
        km = self.get_odometer_km()
        soc = self.get_sub_soc()
        raw_soc = self.get_sensor_float(SENSOR_SOC)
        if km is None:
            return
        ts = now_ts if now_ts is not None else dt_util.now().timestamp()

        if raw_soc is not None:
            raw_nodes: list[list[float]] = self._active_trip.setdefault("raw_nodes", [])
            pt_raw = [int(round(ts)), round(float(km), 3), round(float(raw_soc), 2)]
            if not raw_nodes or pt_raw[1] > raw_nodes[-1][1] + 0.05 or abs(pt_raw[2] - raw_nodes[-1][2]) >= 0.05:
                if len(raw_nodes) < 180:
                    raw_nodes.append(pt_raw)

        if soc is None:
            return
        nodes: list[dict[str, float]] = self._active_trip.setdefault("nodes", [])
        if not nodes:
            nodes.append({"ts": ts, "km": round(km, 3), "soc": round(soc, 2)})
            return
        last = nodes[-1]
        if km > last["km"] + 0.05:
            nodes.append({"ts": ts, "km": round(km, 3), "soc": round(soc, 2)})
        elif abs(km - last["km"]) <= 0.05 and abs(soc - last["soc"]) >= 0.05:
            last["soc"] = round(soc, 2)
            last["ts"] = ts

    @staticmethod
    def _speed_consumption_factor(speed_kmh: float) -> float:
        return speed_consumption_factor(speed_kmh)

    @staticmethod
    def _interp_elevation_at_km(
        elev_profile: list[dict[str, Any]],
        km_pos: float,
        total_km: float,
    ) -> float | None:
        return interp_elevation_at_km(elev_profile, km_pos, total_km)

    def _build_trip_profile_from_nodes(
        self,
        nodes: list[dict[str, float]],
        start_ts: float,
        start_km: float,
        start_soc: float | None,
        total_km: float | None = None,
        end_ts: float | None = None,
        end_soc: float | None = None,
        trip_cons: float | None = None,
        elevation_profile: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Build a high-resolution, elevation-coupled, energy-conserving consumption profile (incl. regen)."""
        return build_trip_profile_from_nodes(
            nodes,
            start_ts,
            start_km,
            start_soc,
            battery_capacity_kwh=float(self.battery_capacity_kwh or 77.0),
            vehicle_weight_kg=float(self.vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG),
            has_native_decimals=bool(self.storage.settings.get("sub_soc_has_native_decimals")),
            learned_cons_kwh_100=self._get_learned_consumption_kwh_per_100km(),
            total_km=total_km,
            end_ts=end_ts,
            end_soc=end_soc,
            trip_cons=trip_cons,
            elevation_profile=elevation_profile,
            format_hhmm=lambda ts_s: dt_util.as_local(dt_util.utc_from_timestamp(ts_s)).strftime("%H:%M"),
            is_imperial=self.is_imperial_distance,
        )

    def _recompute_trip_profile_with_elevation(self, trip: dict[str, Any]) -> bool:
        """Upgrade a stored trip's consumption profile using its elevationProfile (via rawNodes or existing profile)."""
        elev_prof = trip.get("elevationProfile")
        if not isinstance(elev_prof, list) or len(elev_prof) < 2:
            return False
        km = float(trip.get("km") or 0.0)
        if km < 0.5:
            return False
        learned_cons = self._get_learned_consumption_kwh_per_100km()

        if isinstance(trip.get("rawNodes"), list) and len(trip["rawNodes"]) >= 2:
            if self._recalculate_trip_from_raw_nodes(trip, learned_cons):
                return True

        extracted = extract_nodes_from_stored_profile(
            trip,
            battery_capacity_kwh=float(self.battery_capacity_kwh or 77.0),
            learned_cons_kwh_100=learned_cons,
        )
        if extracted is None:
            return False
        nodes, start_ts, start_km, s0, end_ts, s1 = extracted
        new_prof = self._build_trip_profile_from_nodes(
            nodes,
            start_ts,
            start_km,
            s0,
            total_km=km,
            end_ts=end_ts,
            end_soc=s1,
            trip_cons=float(trip.get("consumption") or learned_cons),
            elevation_profile=elev_prof,
        )
        if len(new_prof) >= 2:
            trip["profile"] = new_prof
            return True
        return False
