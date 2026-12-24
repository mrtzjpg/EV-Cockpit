"""WebSocket summary/full payload serialization and admin diagnostics mixin."""
from __future__ import annotations

import logging
from typing import Any


from homeassistant.util import dt as dt_util

from .const import (
    SENSOR_LOCK,
    SENSOR_POWER,
    SENSOR_SOC,
    CALC_ENGINE_VERSION,
    CHARGE_NAMING_VERSION,
    TRIP_NAMING_VERSION,
    VERSION,
)
from .discovery import discover_vehicle_status_entities
from .logic.charge_insights import build_charge_insights_payload
from .logic.charging_math import (
    compute_measured_loss_pct,
)
from .logic.vehicle_status import build_vehicle_status_payload
from .logic.wrapped import evaluate_wrapped_schedule

from .util import _safe_float

_LOGGER = logging.getLogger(__name__)


class PayloadMixin:
    """WebSocket summary/full payload serialization and admin diagnostics mixin."""

    # ------------------------------------------------------------------
    # Payload for WebSocket API -> ev-hero-card.js
    # ------------------------------------------------------------------
    def _compute_measured_charge_loss_stats(self) -> dict[str, Any]:
        """Aggregate measured AC/DC charging losses from metered or manually corrected sessions."""
        ac_losses: list[float] = []
        dc_losses: list[float] = []
        for ch in self.storage.charges:
            if not isinstance(ch, dict) or ch.get("kwhEstimatedLoss"):
                continue
            loss_v = _safe_float(ch.get("chargingLossPct"))
            if loss_v is None:
                g = _safe_float(ch.get("kwh")) or 0.0
                n = _safe_float(ch.get("netKwh")) or 0.0
                if g > 0.2 and n > 0.2 and g > n and (ch.get("energySource") in ("evcc", "wallbox") or ch.get("grossKwhManual")):
                    loss_v = compute_measured_loss_pct(g, n)
            if loss_v is not None and 0.0 <= loss_v <= 30.0:
                if str(ch.get("type") or "").upper() == "DC":
                    dc_losses.append(loss_v)
                else:
                    ac_losses.append(loss_v)
        return {
            "ac_avg_pct": round(sum(ac_losses) / len(ac_losses), 1) if ac_losses else None,
            "ac_samples": len(ac_losses),
            "dc_avg_pct": round(sum(dc_losses) / len(dc_losses), 1) if dc_losses else None,
            "dc_samples": len(dc_losses),
        }

    def to_summary_payload(self) -> dict[str, Any]:
        helpers = dict(self.helper_entities)
        if not self.sensors.get(SENSOR_POWER) and helpers.get("cockpit_power_entity"):
            helpers["power_entity"] = helpers["cockpit_power_entity"]
        stats_snap = self.compute_stats()
        return {
            "entry_id": self.entry.entry_id,
            "version": VERSION,
            "sw_version": VERSION,
            "title": self.vehicle_name,
            "vehicle_device_id": self.vehicle_device_id,
            "cockpit_device_id": self.cockpit_device_id,
            "capabilities": dict(self.capabilities),
            "sensors": dict(self.sensors),
            "helper_entities": helpers,
            "settings": {
                "battery_capacity_kwh": self.battery_capacity_kwh,
                "avg_price_per_kwh": self.avg_price_per_kwh,
                "ac_charging_loss_pct": self.ac_charging_loss_pct,
                "dc_charging_loss_pct": self.dc_charging_loss_pct,
                "low_battery_climate_guard": self.low_battery_climate_guard,
                "low_battery_climate_guard_soc": self.low_battery_climate_guard_soc,
                "monthly_abo_cost": self.compute_active_monthly_abo_cost(),
                "abos": list(self.storage.settings.get("abos") or []),
                "tag_colors": dict(self.storage.settings.get("tag_colors") or {}),
                "dynamic_charge_polling": self.dynamic_charge_polling,
                "dc_poll_interval": self.dc_poll_interval,
                "ac_poll_interval": self.ac_poll_interval,
                "driving_polling": self.driving_polling,
                "driving_poll_interval": self.driving_poll_interval,
                "abrp_enabled": bool(self.storage.settings.get("abrp_enabled", False)),
                "evening_prompt_enabled": bool(self.storage.settings.get("evening_prompt_enabled", False)),
                "home_tariff_entity": self.home_tariff_entity,
                "home_tariff_surcharge": self.home_tariff_surcharge,
                "home_smart_charge_enabled": self.home_smart_charge_enabled,
                "ice_comparison_enabled": self.ice_comparison_enabled,
                "show_co2_savings": self.show_co2_savings,
                "show_energy_equivalent": self.show_energy_equivalent,
                "home_green_electricity": self.home_green_electricity,
                "hybrid_tracking_enabled": bool(self.phone_trackers),
                "sub_odometer_enabled": self.sub_odometer_enabled,
                "osrm_map_matching": self.osrm_map_matching,
                "vehicle_weight_kg": self.vehicle_weight_kg,
                "dc_base_avg_kw": self.dc_base_avg_kw,
                "here_configured": bool(self.here_api_key),
                "here_monthly_limit": self.here_monthly_limit,
                "here_usage": self._get_here_usage_dict(),
                "carto_api_key": self.carto_api_key,
                "live_charge_notify": self.live_charge_notify,
                "live_climate_notify": self.live_climate_notify,
                "charge_complete_notify": self.charge_complete_notify,
                "charge_notify_target_soc": self.charge_notify_target_soc,
                "ac_power_drop_alert": self.ac_power_drop_alert,
                "ac_power_drop_pct": self.ac_power_drop_pct,
                "dc_corridor_alert": self.dc_corridor_alert,
                "dc_corridor_pct": self.dc_corridor_pct,
                "vehicle_profile_id": self.vehicle_profile_id,
                "vehicle_has_heat_pump": self.vehicle_has_heat_pump,
                "ref_urban_kwh_100": self.ref_urban_kwh_100,
                "ref_rural_kwh_100": self.ref_rural_kwh_100,
                "ref_motorway_kwh_100": self.ref_motorway_kwh_100,
                "winter_tires": bool(self.storage.settings.get("winter_tires", False)),
                "winter_tire_penalty_pct": self.winter_tire_penalty_pct,
                "winter_tire_auto_calibrate": self.winter_tire_auto_calibrate,
                "score_calibration_factor": self.score_calibration_factor,
                "charge_plan_min_soc": int(self.storage.settings.get("charge_plan_min_soc", 0) or 0),
                "charge_plan_repeat": str(self.storage.settings.get("charge_plan_repeat", "once") or "once"),
                "charge_plan_pause_mode": str(self.storage.settings.get("charge_plan_pause_mode", "auto") or "auto"),
                "charge_plan_public_idle_limit_h": float(self.storage.settings.get("charge_plan_public_idle_limit_h", 4.0) or 4.0),
                "charge_plan_pre_full_alert_min": int(self.storage.settings.get("charge_plan_pre_full_alert_min", 15) or 0),
                "charge_plan_auto_reduce_ac": bool(self.storage.settings.get("charge_plan_auto_reduce_ac", False)),
                "charge_plan_sync_climate": bool(self.storage.settings.get("charge_plan_sync_climate", False)),
                "charge_timer_active": bool(self.storage.settings.get("charge_timer_active", False)),
                "charge_timer_time": str(self.storage.settings.get("charge_timer_time", "07:00:00") or "07:00:00"),
                "ha_charge_limit_active": bool(self.storage.settings.get("ha_charge_limit_active", False)),
                "ha_charge_limit": int(self.storage.settings.get("ha_charge_limit", 80) or 80),
            },
            "home_tariff_price": self.get_home_tariff_price(),
            "is_at_home": self.is_at_home(),
            "evcc": self._build_evcc_payload(),
            "ice_comparison": self._compute_ice_comparison_summary(),
            "smart_charge_plan": None if self.is_evcc_active_for_vehicle() else self._build_smart_charge_plan(),
            "charge_planner_log": list(reversed(list(self.storage.settings.get("charge_planner_log") or [])[-80:])),
            "sub_soc": self.get_sub_soc(),
            "sub_odo_km": self.get_sub_odometer_km(),
            "consumption_baseline": self.get_consumption_baseline_dict(),
            "climate_stats": self._build_climate_stats_payload(),
            "standby_stats": self._build_standby_stats_payload(),
            "efficiency": self._build_efficiency_summary_payload(),
            "weather_profile": self._learned_weather_profile or self._compute_learned_weather_profile(),
            "friends_sync": self._build_friends_sync_payload(),
            "vehicle_status": self._build_vehicle_status_payload(),
            "charge_limit_sync": self.get_charge_limit_sync_payload(),
            "charge_insights": self._build_charge_insights_payload(),
            "estimates": {
                "avg_consumption_estimated": bool(stats_snap.get("avg_consumption_estimated")),
                "charge_kw_estimated": bool(stats_snap.get("charge_kw_estimated")),
                "price_estimated": bool(stats_snap.get("price_estimated")),
            },
            "charge_loss_stats": self._compute_measured_charge_loss_stats(),
            "system_units": {
                "distance_unit": "mi" if self.is_imperial_distance else "km",
                "temperature_unit": self.temperature_unit,
                "currency": self.currency_code,
                "currency_symbol": self.currency_symbol,
                "language": str(getattr(self.hass.config, "language", "en") or "en"),
            },
        }

    def _build_charge_insights_payload(self) -> dict[str, Any]:
        """Build charge cycles, temp-range curve, battery hygiene & recurring routes payload."""
        try:
            outdoor = self.get_outdoor_temp_c() if hasattr(self, "get_outdoor_temp_c") else None
            wp = self._learned_weather_profile or (
                self._compute_learned_weather_profile() if hasattr(self, "_compute_learned_weather_profile") else None
            )
            return build_charge_insights_payload(
                charges=list(getattr(self.storage, "charges", []) or []),
                trips=list(getattr(self.storage, "trips", []) or []),
                climate_sessions=list(getattr(self.storage, "climate_sessions", []) or []),
                current_soc=self.get_sensor_float(SENSOR_SOC) if hasattr(self, "get_sensor_float") else None,
                battery_capacity_kwh=float(getattr(self, "battery_capacity_kwh", 77.0) or 77.0),
                weather_profile=wp,
                ref_urban=float(getattr(self, "ref_urban_kwh_100", 15.0) or 15.0),
                ref_rural=float(getattr(self, "ref_rural_kwh_100", 17.0) or 17.0),
                ref_motorway=float(getattr(self, "ref_motorway_kwh_100", 22.0) or 22.0),
                outdoor_temp_c=outdoor,
                winter_tire_penalty_pct=float(getattr(self, "winter_tire_penalty_pct", 6.0) or 6.0),
                now_ts=dt_util.utcnow().timestamp(),
            )
        except Exception as err:
            _LOGGER.debug("EV Cockpit (%s): charge_insights failed: %s", self.vehicle_name, err)
            return {}

    def _build_vehicle_status_payload(self) -> dict[str, Any]:
        cached = getattr(self, "_vehicle_status_entities", None)
        now_ts = dt_util.utcnow().timestamp()
        scan_ts = float(getattr(self, "_vehicle_status_scan_ts", 0.0) or 0.0)
        if cached is None or (not cached and now_ts - scan_ts >= 30.0):
            try:
                cached = discover_vehicle_status_entities(self.hass, self.vehicle_device_id)
            except Exception:
                cached = []
            self._vehicle_status_entities = cached
            self._vehicle_status_scan_ts = now_ts
        rows: list[dict[str, Any]] = []
        for meta in cached or []:
            eid = meta.get("entity_id") or ""
            st = self.hass.states.get(eid) if eid else None
            if st is None:
                continue
            rows.append({
                **meta,
                "state": st.state,
                "attributes": dict(st.attributes or {}),
            })
        is_locked: bool | None = None
        lock_eid = self.sensors.get(SENSOR_LOCK)
        if lock_eid:
            lst = self.hass.states.get(lock_eid)
            if lst is not None:
                ls = str(lst.state or "").strip().lower()
                if ls in ("locked", "off", "true", "closed"):
                    is_locked = True
                elif ls in ("unlocked", "on", "false", "open"):
                    is_locked = False
        is_raining = False
        try:
            wx = self._get_live_weather_conditions() if hasattr(self, "_get_live_weather_conditions") else {}
            is_raining = bool((wx or {}).get("is_wet"))
        except Exception:
            is_raining = False
        return build_vehicle_status_payload(rows, is_locked=is_locked, is_raining=is_raining)

    def _build_active_charge_payload(self) -> dict[str, Any] | None:
        is_evcc_paused = bool(
            self._active_charge
            and self._active_charge.get("via_evcc")
            and self._active_charge.get("paused_since_ts") is not None
            and self.is_evcc_active_for_vehicle()
        )
        is_wb_paused = bool(
            self._active_charge
            and self._active_charge.get("via_wallbox")
            and self._active_charge.get("paused_since_ts") is not None
            and self.is_home_wallbox_connected()
        )
        if not self._active_charge or (not self.is_charging() and not is_evcc_paused and not is_wb_paused):
            return None
        sess = self._active_charge
        soc = self.get_live_charging_soc()
        kw = self.get_charge_power_kw()
        start_soc = sess.get("start_soc")
        cur_soc = round(soc) if soc is not None else start_soc

        kw_count = int(sess.get("kw_count") or 0)
        kw_sum = float(sess.get("kw_sum") or 0.0)
        kw_peak = float(sess.get("kw_peak") or 0.0)
        legacy_kws = [float(x) for x in (sess.get("kws") or []) if float(x) > 0.3]
        if kw_count > 0:
            avg_kw = round(kw_sum / kw_count, 1)
            peak_kw = round(max(kw_peak, kw if kw > 0.3 else 0.0, avg_kw), 1)
        elif legacy_kws:
            avg_kw = round(sum(legacy_kws) / len(legacy_kws), 1)
            peak_kw = round(max(legacy_kws + ([kw] if kw > 0.3 else [])), 1)
        else:
            avg_kw = round(kw, 1) if kw > 0.3 else 0.0
            peak_kw = avg_kw

        added_kwh = 0.0
        if start_soc is not None and cur_soc is not None and cur_soc >= start_soc:
            added_kwh = round(((cur_soc - start_soc) / 100.0) * self.battery_capacity_kwh, 2)
        chg_out = max(
            float(sess.get("charger_energy_kwh") or 0.0),
            float(self.get_charger_energy_output_kwh() or 0.0),
        )
        if chg_out >= 0.5 and (added_kwh <= 0.0 or chg_out >= added_kwh * 0.85):
            added_kwh = round(chg_out, 2)
        if sess.get("via_evcc"):
            evcc_skwh = self.get_evcc_session_energy_kwh() or _safe_float(sess.get("evcc_session_kwh"))
            if evcc_skwh is not None and evcc_skwh >= 0.1:
                added_kwh = round(evcc_skwh, 2)
        elif sess.get("via_wallbox"):
            wb_skwh = self.get_home_wallbox_session_energy_kwh() or _safe_float(sess.get("wb_session_kwh"))
            if wb_skwh is not None and wb_skwh >= 0.1:
                added_kwh = round(wb_skwh, 2)

        est_end_dt = self.get_charging_estimated_end_dt()
        est_end_ts = int(est_end_dt.timestamp() * 1000) if est_end_dt is not None else None
        est_rem_min = (
            max(0, round((est_end_dt - dt_util.as_local(dt_util.now())).total_seconds() / 60.0))
            if est_end_dt is not None
            else None
        )
        is_home = bool(sess.get("is_home"))
        live_price = self.get_home_tariff_price() if (is_home and self.has_home_tariff_config) else None
        live_cost: float | None = None
        if is_home and self.has_home_tariff_config:
            kwh_acc = float(sess.get("kwh_acc") or 0.0)
            cost_acc = float(sess.get("cost_acc") or 0.0)
            wb_start = _safe_float(sess.get("wb_energy_start"))
            wb_now = self.get_home_wallbox_energy_kwh()
            wb_kwh = (
                (wb_now - wb_start)
                if (wb_start is not None and wb_now is not None and wb_now >= wb_start)
                else None
            )
            eff_kwh = wb_kwh if (wb_kwh is not None and wb_kwh > 0.05) else (added_kwh if added_kwh > 0 else kwh_acc)
            if kwh_acc >= 0.05:
                live_cost = round(eff_kwh * (cost_acc / kwh_acc), 2)
            elif live_price is not None and eff_kwh > 0:
                live_cost = round(eff_kwh * live_price, 2)
            else:
                live_cost = round(cost_acc, 2)

        return {
            "start_ts": int(float(sess.get("start_ts", 0)) * 1000),
            "date": str(sess.get("date", "")),
            "time": str(sess.get("time", "")),
            "socStart": start_soc,
            "socCurrent": cur_soc,
            "currentKw": round(kw, 1),
            "peakKw": peak_kw,
            "avgKw": avg_kw,
            "addedKwh": added_kwh,
            "type": "DC" if max(peak_kw, kw) >= 24.0 else "AC",
            "curve": list(sess.get("curve") or []),
            "isHome": is_home,
            "livePricePerKwh": live_price,
            "liveCost": live_cost,
            "tariffSource": "dynamic_home" if (is_home and live_price is not None) else "fallback",
            "estimatedEndTime": est_end_dt.isoformat() if est_end_dt is not None else None,
            "estimatedEndTs": est_end_ts,
            "estimatedRemainingMin": est_rem_min,
            "viaEvcc": bool(sess.get("via_evcc")),
            "viaWallbox": bool(sess.get("via_wallbox")),
            "evccPaused": is_evcc_paused or is_wb_paused,
            "solarPct": self.get_evcc_solar_pct() if sess.get("via_evcc") else self.get_home_solar_share_pct(),
            "pauses": list(sess.get("pauses") or []),
        }

    def to_full_payload(self) -> dict[str, Any]:
        payload = self.to_summary_payload()
        payload["charges"] = self.storage.charges
        payload["trips"] = self.storage.trips
        payload["active_charge"] = self._build_active_charge_payload()
        payload["v2x_sessions"] = self.storage.v2x_sessions
        payload["climate_sessions"] = self.storage.climate_sessions
        payload["standby_sessions"] = self.storage.standby_sessions
        payload["v2x_active"] = self.is_v2x_discharging()
        payload["v2x_power_kw"] = self.get_v2x_power_kw()
        payload["battery_cycles"] = self.compute_battery_cycles()
        payload["cycle_baseline"] = float(self.storage.settings.get("cycle_baseline") or 0.0)
        payload["sub_soc"] = self.get_sub_soc()
        payload["sub_odo_km"] = self.get_sub_odometer_km()
        payload["consumption_baseline"] = self.get_consumption_baseline_dict()
        payload["geo_refresh_running"] = bool(self._geo_running)
        payload["battery_price_eur_kwh"] = round(float(self._current_battery_price_eur_kwh or self.avg_price_per_kwh), 4)
        payload["wrapped_banner"] = evaluate_wrapped_schedule(
            dt_util.as_local(dt_util.now()),
            self.storage.trips,
            self.storage.charges,
        ).get("banner")
        return payload

    async def async_admin_clear_caches(self) -> dict[str, int]:
        """Clear persisted CPO, reverse-geocoding, and range-map caches (admin action)."""
        cpo_cleared = len(self.storage.settings.get("cpo_cache") or {})
        geo_cleared = len(self.storage.settings.get("geo_cache") or {})
        rm_raw = self.storage.settings.get("range_map_cache")
        range_cleared = len(rm_raw.get("items") or {}) if isinstance(rm_raw, dict) else 0
        self.storage.settings["cpo_cache"] = {}
        self.storage.settings["geo_cache"] = {}
        self.storage.settings["range_map_cache"] = {}
        await self.storage.async_save()
        self.notify_listeners()
        return {
            "cpo_cleared": cpo_cleared,
            "geo_cleared": geo_cleared,
            "range_cleared": range_cleared,
        }

    def build_admin_diagnostics(self) -> dict[str, Any]:
        """Return a compact, VIN-free diagnostic snapshot for the Admin card."""
        s = self.storage.settings
        wp = self._learned_weather_profile or self._compute_learned_weather_profile()
        rm_raw = s.get("range_map_cache")
        range_count = len(rm_raw.get("items") or {}) if isinstance(rm_raw, dict) else 0
        recent_charges = [
            {
                "id": str(ch.get("id") or ch.get("ts") or ""),
                "date": str(ch.get("date") or ""),
                "time": str(ch.get("time") or ""),
                "type": str(ch.get("type") or "AC"),
                "kwh": round(float(ch.get("kwh") or 0.0), 1),
                "location": str(ch.get("location") or ""),
                "cpo": str(ch.get("cpo") or ""),
                "stationAddress": str(ch.get("stationAddress") or ""),
                "lat": _safe_float(ch.get("lat")),
                "lon": _safe_float(ch.get("lon")),
                "isHome": bool(ch.get("isHome")),
                "locationManual": bool(ch.get("locationManual")),
                "energySource": str(ch.get("energySource") or ""),
            }
            for ch in self.storage.charges[:12]
            if isinstance(ch, dict)
        ]
        return {
            "entry_id": self.entry.entry_id,
            "vehicle_name": self.vehicle_name,
            "code_versions": {
                "version": VERSION,
                "calc_engine": CALC_ENGINE_VERSION,
                "trip_naming": TRIP_NAMING_VERSION,
                "charge_naming": CHARGE_NAMING_VERSION,
            },
            "stored_versions": {
                "migrated_version": str(s.get("migrated_version") or ""),
                "calc_engine": int(s.get("calc_engine_version") or 0),
                "trip_naming": int(s.get("trip_naming_version") or 0),
                "charge_naming": int(s.get("charge_naming_version") or 0),
            },
            "counts": {
                "trips": len(self.storage.trips),
                "charges": len(self.storage.charges),
                "cpo_cache": len(s.get("cpo_cache") or {}),
                "geo_cache": len(s.get("geo_cache") or {}),
                "range_cache": range_count,
                "planner_log": len(s.get("charge_planner_log") or []),
            },
            "geo_refresh_running": bool(self._geo_running),
            "weather_profile_summary": {
                "is_learned": bool((wp or {}).get("is_learned")),
                "mild_base_cons": (wp or {}).get("mild_base_cons"),
                "wet_factor": (wp or {}).get("wet_factor"),
                "current": (wp or {}).get("current"),
            },
            "recent_charges": recent_charges,
        }
