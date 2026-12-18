"""ABRP (A Better Routeplanner) telemetry payload and sync mixin."""
from __future__ import annotations

from datetime import datetime
import logging
from typing import Any


from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ..const import (
    ABRP_TELEMETRY_URL,
    IGNITION_OFF_STATES,
    IGNITION_ON_STATES,
    SENSOR_IGNITION,
    SENSOR_SOC,
)


_LOGGER = logging.getLogger(__name__)


class AbrpMixin:
    """ABRP (A Better Routeplanner) telemetry payload and sync mixin."""

    # ------------------------------------------------------------------
    # Optional ABRP Telemetry Sync
    # ------------------------------------------------------------------
    def build_abrp_tlm_payload(self) -> dict[str, Any] | None:
        soc = self.get_sensor_float(SENSOR_SOC)
        if soc is None:
            return None

        tlm: dict[str, Any] = {
            "utc": int(dt_util.utcnow().timestamp()),
            "soc": round(soc, 1),
            "is_charging": 1 if self.is_charging() else 0,
        }

        kw = self.get_charge_power_kw()
        if kw > 0.1:
            tlm["power"] = -round(kw, 2)  # ABRP convention: negative = charging
            tlm["is_dcfc"] = 1 if self.is_dc_charging_now() else 0

        coords = self.get_gps_coords()
        if coords:
            tlm["lat"] = coords[0]
            tlm["lon"] = coords[1]

        odo = self.get_odometer_km()
        if odo is not None and odo > 0:
            tlm["odometer"] = round(odo, 1)

        ign_eid = self.sensors.get(SENSOR_IGNITION)
        if ign_eid:
            st = self.hass.states.get(ign_eid)
            if st:
                low = str(st.state).strip().lower()
                if low in IGNITION_OFF_STATES:
                    tlm["is_parked"] = 1
                elif low in IGNITION_ON_STATES:
                    tlm["is_parked"] = 0

        return tlm

    async def _handle_abrp_tick(self, now: datetime) -> None:
        await self.async_send_abrp_telemetry(force=False)

    async def async_send_abrp_telemetry(self, force: bool = False) -> bool:
        """Send live vehicle telemetry to A Better Routeplanner (optional)."""
        if not self.has_abrp_config:
            return False
        if not self.storage.settings.get("abrp_enabled", False):
            return False

        now_ts = dt_util.utcnow().timestamp()
        if not force and (now_ts - self._last_abrp_sent_ts) < 15.0:
            return False

        tlm = self.build_abrp_tlm_payload()
        if not tlm:
            return False

        self._last_abrp_sent_ts = now_ts
        params = {"token": self.abrp_token, "api_key": self.abrp_api_key}
        try:
            session = async_get_clientsession(self.hass)
            async with session.post(
                ABRP_TELEMETRY_URL,
                params=params,
                json={"tlm": tlm},
                timeout=10,
            ) as resp:
                if resp.status >= 400:
                    _LOGGER.warning("EV Cockpit (%s): ABRP telemetry HTTP %s", self.vehicle_name, resp.status)
                    return False
                return True
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): ABRP telemetry error: %s", self.vehicle_name, err)
            return False
