"""Vehicle state event dispatcher for ignition, odometer, and location changes."""
from __future__ import annotations

import logging


from homeassistant.core import Event, callback
from homeassistant.util import dt as dt_util

from ..const import (
    CLIMATE_ACTIVE_STATES,
    CLIMATE_OFF_STATES,
    IGNITION_OFF_STATES,
    IGNITION_ON_STATES,
    SENSOR_CHARGE_LOG,
    SENSOR_CHARGING,
    SENSOR_CLIMATE,
    SENSOR_CLIMATE_STATUS,
    SENSOR_CLIMATE_REMAINING,
    SENSOR_DEFROST_FRONT,
    SENSOR_DEFROST_REAR,
    SENSOR_IGNITION,
    SENSOR_LOCATION,
    SENSOR_LOCK,
    SENSOR_ODOMETER,
    SENSOR_POWER,
    SENSOR_SEAT_LEFT,
    SENSOR_SEAT_RIGHT,
    SENSOR_SOC,
)
from ..logic.climate_guard import (
    should_trigger_low_battery_guard,
)
from ..logic.climate_scheduler import is_climate_state_active

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class TripEventsMixin:
    """Vehicle state event dispatcher for ignition, odometer, and location changes."""

    # ------------------------------------------------------------------
    # Event handling: Trips, Charging Sessions, Charge Log, ABRP & Safety
    # ------------------------------------------------------------------
    @callback
    def _handle_vehicle_event(self, event: Event) -> None:
        entity_id = event.data.get("entity_id")
        new_state = event.data.get("new_state")
        if not entity_id or new_state is None:
            return

        if entity_id == self.sensors.get(SENSOR_IGNITION):
            self._on_ignition_change(str(new_state.state).strip().lower())
            self._schedule_unlocked_alert_check()
        elif entity_id == self.sensors.get(SENSOR_LOCK):
            self._schedule_unlocked_alert_check()
            if (
                self._active_trip is not None
                and self._active_trip.get("odometer_only")
                and self.get_lock_status() == "locked"
            ):
                self._cancel_task(self._trip_close_task)
                self._trip_close_task = self.hass.async_create_task(self._delayed_finish_trip(45))
        elif entity_id == self.sensors.get(SENSOR_ODOMETER):
            self._on_odometer_change(_safe_float(new_state.state))
        elif entity_id == self.sensors.get(SENSOR_LOCATION):
            self._on_location_change()
        elif entity_id in self.phone_trackers:
            self._on_phone_location_change(entity_id)
        elif entity_id in self.phone_bt_sensors:
            self._on_phone_bt_change(entity_id)
        elif entity_id in (
            self.home_tariff_entity,
            self.home_wallbox_power_entity,
            self.home_wallbox_energy_entity,
        ) and entity_id:
            if self._active_charge is not None:
                self._accumulate_active_charge_cost()
        elif self.has_evcc_config and entity_id in self.evcc_entities.values():
            self._on_charge_or_soc_change()
        elif entity_id in (
            self.sensors.get(SENSOR_CLIMATE),
            self.sensors.get(SENSOR_CLIMATE_STATUS),
            self.sensors.get(SENSOR_CLIMATE_REMAINING),
        ) and entity_id:
            if entity_id == self.sensors.get(SENSOR_CLIMATE_STATUS):
                old_st = event.data.get("old_state")
                new_low = str(new_state.state or "").strip().lower()
                if (
                    old_st is not None
                    and is_climate_state_active(old_st.state, dict(old_st.attributes or {}), CLIMATE_ACTIVE_STATES)
                    and new_low in CLIMATE_OFF_STATES
                ):
                    self._climate_cmd_started_ts = 0.0
            self._on_climate_change()
            if self.storage.settings.get("camping_mode") or float(self.storage.settings.get("climate_run_until_ts") or 0.0) > 0.0:
                self.hass.async_create_task(self.async_on_climate_control_event())
        elif entity_id in (
            self.sensors.get(SENSOR_DEFROST_FRONT),
            self.sensors.get(SENSOR_DEFROST_REAR),
            self.sensors.get(SENSOR_SEAT_LEFT),
            self.sensors.get(SENSOR_SEAT_RIGHT),
        ) and entity_id:
            self._update_active_climate_flags()
        elif entity_id == self.sensors.get(SENSOR_CHARGE_LOG):
            self.hass.async_create_task(self._on_charge_log_update())
        elif entity_id in (self.sensors.get(SENSOR_CHARGING), self.sensors.get(SENSOR_POWER), self.sensors.get(SENSOR_SOC)):
            if (
                entity_id == self.sensors.get(SENSOR_CHARGING)
                and self._active_trip is not None
                and self._active_trip.get("odometer_only")
                and (self.is_charging() or self.is_plugged())
            ):
                self._cancel_task(self._trip_close_task)
                self._trip_close_task = self.hass.async_create_task(self._delayed_finish_trip(45))
            if entity_id == self.sensors.get(SENSOR_SOC):
                soc = _safe_float(new_state.state)
                if self._update_sub_soc_from_soc(soc):
                    self.hass.async_create_task(self.storage.async_save())
                self._record_soc_sample_and_parked_snapshot(soc)
                self._record_active_trip_node()
                self._update_active_climate_soc(soc)
                self._try_settle_recent_climate_end_soc(soc)
                self._update_active_standby_soc(soc)
                self._try_settle_recent_trip_end_soc(soc)
            elif entity_id == self.sensors.get(SENSOR_CHARGING):
                if self._active_climate is not None and self.is_charging():
                    self._active_climate["was_charging"] = True
            self._on_charge_or_soc_change()
            if entity_id == self.sensors.get(SENSOR_SOC):
                soc = _safe_float(new_state.state)
                if should_trigger_low_battery_guard(
                    soc,
                    guard_enabled=self.low_battery_climate_guard,
                    threshold_soc=float(self.low_battery_climate_guard_soc),
                    camping_mode_active=bool(self.storage.settings.get("camping_mode")),
                    climate_timer_active=bool(self.storage.settings.get("climate_timer_active")),
                ):
                    self.hass.async_create_task(self._enforce_low_battery_climate_guard())
                elif self.storage.settings.get("camping_mode") or float(self.storage.settings.get("climate_run_until_ts") or 0.0) > 0.0:
                    self.hass.async_create_task(self.async_on_climate_control_event())
                if self.has_abrp_config and self.storage.settings.get("abrp_enabled"):
                    self.hass.async_create_task(self.async_send_abrp_telemetry(force=False))

        self.notify_listeners()

    def _on_ignition_change(self, state_low: str) -> None:
        if state_low in IGNITION_ON_STATES:
            self._cancel_task(self._trip_close_task)
            self._trip_close_task = None
            if self._active_trip is None:
                self._start_trip()
            if self.storage.settings.get("camping_mode") or float(self.storage.settings.get("climate_run_until_ts") or 0.0) > 0.0:
                self.hass.async_create_task(self.async_handle_ignition_started_climate_modes())
        elif state_low in IGNITION_OFF_STATES and self._active_trip is not None:
            self._cancel_task(self._trip_close_task)
            self._trip_close_task = self.hass.async_create_task(self._delayed_finish_trip(30))

    def _on_odometer_change(self, odo_val: float | None) -> None:
        odo_km = self.get_odometer_km()
        if odo_km is None or odo_km <= 0:
            if odo_val is None or odo_val <= 0:
                return
            odo_km = odo_val
        if not self.sensors.get(SENSOR_IGNITION):
            if self._last_odo_val is not None and odo_km > self._last_odo_val:
                now_ts = dt_util.now().timestamp()
                if self._active_trip is None:
                    self._start_trip(start_km_override=self._last_odo_val, odometer_only=True)
                else:
                    self._active_trip["odo_update_count"] = int(self._active_trip.get("odo_update_count") or 1) + 1
                    self._active_trip["last_movement_ts"] = now_ts
                self._cancel_task(self._trip_close_task)
                self._trip_close_task = self.hass.async_create_task(self._delayed_finish_trip(20 * 60))
        if self._active_climate is not None:
            c_start_odo = _safe_float(self._active_climate.get("start_odo"))
            if c_start_odo is not None and (odo_km - c_start_odo) >= 0.3:
                self._cancel_task(self._climate_close_task)
                self._climate_close_task = None
                self.hass.async_create_task(self._finish_climate_session(use_stationary_soc=True))
                if self.storage.settings.get("camping_mode") or float(self.storage.settings.get("climate_run_until_ts") or 0.0) > 0.0:
                    self.hass.async_create_task(self.async_handle_ignition_started_climate_modes())
        if self._active_standby is not None:
            sb_start_odo = _safe_float(self._active_standby.get("start_odo"))
            if sb_start_odo is not None and (odo_km - sb_start_odo) >= 0.3:
                self.hass.async_create_task(self._finish_standby_session())
        self._sync_sub_odo_with_raw(odo_km)
        self._update_sub_soc_from_odometer(odo_km)
        self._record_active_trip_node()
        self._last_odo_val = odo_km

    def _on_location_change(self) -> None:
        if self._active_trip is None:
            self._update_parked_gps_snapshot()
            return
        pt = self.get_gps_coords()
        if not pt:
            return
        track: list[list[float]] = self._active_trip["track"]
        if not track or abs(track[-1][0] - pt[0]) > 0.0001 or abs(track[-1][1] - pt[1]) > 0.0001:
            track.append(pt)
