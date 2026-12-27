"""Active charging session tracking, adaptive AC/DC polling, and charge-log reconciliation mixin."""
from __future__ import annotations

import asyncio
import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    SENSOR_CHARGE_PAUSE,
    SENSOR_CHARGE_SWITCH,
    SENSOR_CHARGING,
    SENSOR_POWER,
    SENSOR_SOC,
    CALC_ENGINE_VERSION,
    VERSION,
)
from ..logic.charging_math import (
    apply_charging_loss,
    charge_end_ts_ms,
    compute_measured_loss_pct,
    extract_charge_pauses,
    merge_charge_curves,
)
from ..logic.wallbox import reconcile_early_lower_soc, resolve_charge_end_ts

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class ChargeSessionMixin:
    """Active charging session tracking, adaptive AC/DC polling, and charge-log reconciliation mixin."""

    # ------------------------------------------------------------------
    # Live Charging Session + Adaptive AC/DC Polling + Charge Log Merge
    # ------------------------------------------------------------------
    def _update_active_evcc_snapshot(self) -> None:
        """Capture latest EVCC session energy, solar percentage, and cost on active session."""
        sess = self._active_charge
        if not sess or not self.is_evcc_active_for_vehicle():
            return
        sess["via_evcc"] = True
        sess["is_home"] = True
        e_kwh = self.get_evcc_session_energy_kwh()
        if e_kwh is not None and e_kwh > float(sess.get("evcc_session_kwh") or 0.0):
            sess["evcc_session_kwh"] = e_kwh
        sol = self.get_evcc_solar_pct()
        if sol is not None:
            sess["evcc_solar_pct"] = sol
        price = self.get_evcc_session_price()
        if price is not None and price >= 0.0:
            sess["evcc_session_cost"] = price
        ppk = self.get_evcc_session_price_per_kwh()
        if ppk is not None:
            sess["evcc_price_per_kwh"] = ppk

    def _update_active_wallbox_snapshot(self) -> None:
        """Capture latest generic wallbox session energy & solar share on active session."""
        sess = self._active_charge
        if not sess or sess.get("via_evcc"):
            return
        if not (self.is_home_wallbox_charging() or self.is_home_wallbox_connected()):
            return
        sess["via_wallbox"] = True
        sess["is_home"] = True
        w_kwh = self.get_home_wallbox_session_energy_kwh()
        if w_kwh is not None and w_kwh > float(sess.get("wb_session_kwh") or 0.0):
            sess["wb_session_kwh"] = w_kwh
        sol = self.get_home_solar_share_pct()
        if sol is not None:
            sess["wb_solar_pct"] = sol

    def _on_charge_or_soc_change(self) -> None:
        charging = self.is_charging()
        soc = self.get_live_charging_soc() if charging else self.get_sensor_float(SENSOR_SOC)
        kw = self.get_charge_power_kw()
        evcc_here = self.is_evcc_active_for_vehicle()
        wb_here = (not evcc_here) and self.is_home_wallbox_connected()

        if kw > 0.5:
            self.storage.settings["last_charge_kw"] = round(kw, 1)
            if kw < 24.0:
                self.storage.settings["last_ac_charge_kw"] = round(kw, 1)

        if charging:
            now = dt_util.now()
            now_ts = now.timestamp()
            if self._active_standby is not None:
                self.hass.async_create_task(self._finish_standby_session())
            if self._active_charge is None:
                self._ha_limit_triggered_in_session = False
                is_home_now = self.is_at_home()
                init_price = self.get_home_tariff_price() if is_home_now else None
                init_kw = self._effective_active_charge_kw(is_home_now)
                self._active_charge = {
                    "start_ts": now_ts,
                    "date": now.strftime("%Y-%m-%d"),
                    "time": now.strftime("%H:%M"),
                    "start_soc": round(soc) if soc is not None else None,
                    "curve": [],
                    "pauses": [],
                    "paused_since_ts": None,
                    "paused_soc": None,
                    "kw_sum": 0.0,
                    "kw_count": 0,
                    "kw_peak": 0.0,
                    "charger_energy_kwh": self.get_charger_energy_output_kwh() or 0.0,
                    "is_home": is_home_now,
                    "via_evcc": evcc_here,
                    "via_wallbox": wb_here,
                    "evcc_total_start": self.get_evcc_total_energy_kwh() if evcc_here else None,
                    "evcc_session_kwh": 0.0,
                    "evcc_solar_pct": self.get_evcc_solar_pct() if evcc_here else None,
                    "evcc_session_cost": None,
                    "evcc_price_per_kwh": None,
                    "wb_energy_start": self.get_home_wallbox_energy_kwh(),
                    "wb_session_kwh": 0.0,
                    "wb_solar_pct": self.get_home_solar_share_pct() if wb_here else None,
                    "last_cost_ts": now_ts,
                    "last_cost_kw": init_kw,
                    "last_tariff_price": init_price,
                    "kwh_acc": 0.0,
                    "cost_acc": 0.0,
                    "price_samples": [init_price] if init_price is not None else [],
                }
                if self.dynamic_charge_polling and not evcc_here and not wb_here:
                    self._start_charge_polling_loop()
            else:
                # Resuming from an EVCC PV cloud pause -> record pause marker on the continuous curve
                p_since = _safe_float(self._active_charge.get("paused_since_ts"))
                if p_since is not None:
                    gap_min = round((now_ts - p_since) / 60.0)
                    if gap_min >= 2:
                        p_soc = self._active_charge.get("paused_soc")
                        if p_soc is None and soc is not None:
                            p_soc = round(soc)
                        if p_soc is not None:
                            s_dt = dt_util.as_local(dt_util.utc_from_timestamp(p_since))
                            self._active_charge.setdefault("pauses", []).append(
                                {
                                    "soc": int(round(float(p_soc))),
                                    "durationMin": int(gap_min),
                                    "startTime": s_dt.strftime("%H:%M"),
                                    "endTime": now.strftime("%H:%M"),
                                    "startTs": int(p_since * 1000),
                                    "endTs": int(now_ts * 1000),
                                }
                            )
                    self._active_charge["paused_since_ts"] = None
                    self._active_charge["paused_soc"] = None
                    self._active_charge["last_cost_ts"] = now_ts
                self._accumulate_active_charge_cost(now_ts)

            self._update_active_evcc_snapshot()
            self._update_active_wallbox_snapshot()

            chg_out = self.get_charger_energy_output_kwh()
            if chg_out is not None and chg_out > float(self._active_charge.get("charger_energy_kwh") or 0.0):
                self._active_charge["charger_energy_kwh"] = chg_out

            if soc is not None:
                s_int = round(soc)
                if self._active_charge.get("start_soc") is None:
                    self._active_charge["start_soc"] = s_int
                else:
                    reconcile_early_lower_soc(self._active_charge, s_int, now_ts)
                if kw > 0.3:
                    curve: list[dict[str, Any]] = self._active_charge["curve"]
                    self._active_charge["kw_sum"] = round(float(self._active_charge.get("kw_sum") or 0.0) + kw, 3)
                    self._active_charge["kw_count"] = int(self._active_charge.get("kw_count") or 0) + 1
                    if kw > float(self._active_charge.get("kw_peak") or 0.0):
                        self._active_charge["kw_peak"] = round(kw, 1)
                    if curve and curve[-1]["soc"] == s_int:
                        curve[-1]["kw"] = round((curve[-1]["kw"] + kw) / 2.0, 1)
                    else:
                        curve.append({"soc": s_int, "kw": round(kw, 1)})

            # Evaluate AC load-sharing / DC corridor alerts & update live charging notification
            if self._active_charge is not None and soc is not None:
                is_dc_live = self.is_dc_charging_now() if (kw > 0.5 or self.get_charging_type_hint()) else False
                self._evaluate_charge_power_alerts(now_ts, soc, kw, is_dc_live)
                if self.live_charge_notify and self.notify_service:
                    is_fresh = not self._live_charge_notify_active
                    self.hass.async_create_task(self._async_update_live_charge_notification(force=is_fresh))

            # Respect EVCC as home charge controller (avoid fighting EVCC with HA Charge Limit pause)
            if (
                not evcc_here
                and self.capabilities.get("ha_charge_limit")
                and self.storage.settings.get("ha_charge_limit_active")
                and not self._ha_limit_triggered_in_session
                and soc is not None
                and soc >= float(self.storage.settings.get("ha_charge_limit", 80))
            ):
                self._ha_limit_triggered_in_session = True
                self.hass.async_create_task(self._pause_charging())
        elif self._active_charge is not None:
            self._accumulate_active_charge_cost()
            self._update_active_evcc_snapshot()
            self._update_active_wallbox_snapshot()

            # Keep EVCC or wallbox session open (paused) while still connected at home & not driving
            keep_open = (
                (self._active_charge.get("via_evcc") and evcc_here)
                or (self._active_charge.get("via_wallbox") and wb_here)
            )
            if keep_open and not self.is_ignition_on():
                if self._active_charge.get("paused_since_ts") is None:
                    self._active_charge["paused_since_ts"] = dt_util.now().timestamp()
                    self._active_charge["paused_soc"] = round(soc) if soc is not None else None
                    self._active_charge["last_cost_kw"] = 0.0
                return

            session = self._active_charge
            self._active_charge = None
            self._ha_limit_triggered_in_session = False
            self._cancel_task(self._charge_poll_task)
            self._charge_poll_task = None
            self.hass.async_create_task(self._finish_charge(session))

    async def _pause_charging(self) -> None:
        pause_eid = self.sensors.get(SENSOR_CHARGE_PAUSE)
        if pause_eid:
            await self._control_entity(pause_eid, True)
            return
        chg_sw = self.sensors.get(SENSOR_CHARGE_SWITCH)
        if chg_sw and not chg_sw.startswith("button."):
            await self._control_entity(chg_sw, False)

    def _start_charge_polling_loop(self) -> None:
        self._cancel_task(self._charge_poll_task)
        self._charge_poll_task = self.hass.async_create_task(self._charge_polling_loop())

    async def _charge_polling_loop(self) -> None:
        targets = list(
            dict.fromkeys(
                eid
                for eid in (
                    self.sensors.get(SENSOR_CHARGING),
                    self.sensors.get(SENSOR_SOC),
                    self.sensors.get(SENSOR_POWER),
                )
                if eid
            )
        )
        if not targets:
            return

        try:
            while self.is_charging():
                interval = self.dc_poll_interval if self.is_dc_charging_now() else self.ac_poll_interval
                await asyncio.sleep(interval)
                if not self.is_charging():
                    break
                try:
                    await self.hass.services.async_call(
                        "homeassistant",
                        "update_entity",
                        {"entity_id": targets},
                        blocking=False,
                    )
                except Exception:
                    pass
        except asyncio.CancelledError:
            return

    async def _finish_charge(self, session: dict[str, Any]) -> None:
        now_ts = dt_util.now().timestamp()
        start_ts = float(session["start_ts"])
        end_ts = resolve_charge_end_ts(start_ts, now_ts, _safe_float(session.get("paused_since_ts")))
        end_soc = self.get_live_charging_soc()
        start_soc = session.get("start_soc")
        end_soc_int = round(end_soc) if end_soc is not None else start_soc
        # Guard against a stale lower SoC read at unplug after charging already reached a higher level
        curve_socs = [
            int(round(float(pt["soc"])))
            for pt in (session.get("curve") or [])
            if isinstance(pt, dict) and _safe_float(pt.get("soc")) is not None
        ]
        paused_soc = _safe_float(session.get("paused_soc"))
        if paused_soc is not None:
            curve_socs.append(int(round(paused_soc)))
        if curve_socs:
            max_seen_soc = max(curve_socs)
            if end_soc_int is None or (max_seen_soc > end_soc_int and max_seen_soc - end_soc_int <= 15):
                end_soc_int = max_seen_soc
        dur_min = max(1, round((end_ts - start_ts) / 60.0))

        d_soc = (end_soc_int - start_soc) if (start_soc is not None and end_soc_int is not None) else 0
        kw_count = int(session.get("kw_count") or 0)
        kw_sum = float(session.get("kw_sum") or 0.0)
        kw_peak = float(session.get("kw_peak") or 0.0)
        legacy_kws: list[float] = session.get("kws", [])
        if kw_count > 0:
            avg_kw = round(kw_sum / kw_count, 1)
            peak_kw = round(max(kw_peak, avg_kw), 1)
        elif legacy_kws:
            avg_kw = round(sum(legacy_kws) / len(legacy_kws), 1)
            peak_kw = round(max(legacy_kws), 1)
        else:
            avg_kw = 0.0
            peak_kw = 0.0

        net_kwh = round(max(0.0, d_soc / 100.0 * self.battery_capacity_kwh), 2)
        kwh = round(net_kwh, 1)
        has_charger_meter = False
        charger_out = max(
            float(session.get("charger_energy_kwh") or 0.0),
            float(self.get_charger_energy_output_kwh() or 0.0),
        )
        if charger_out >= 0.5 and charger_out <= (self.battery_capacity_kwh * 1.45):
            if kwh <= 0 or charger_out >= kwh * 0.85:
                kwh = round(charger_out, 1)
                has_charger_meter = True
        if kwh <= 0 and avg_kw > 0 and dur_min >= 2:
            kwh = round(avg_kw * (dur_min / 60.0), 1)
        await self._async_clear_live_charge_notification()
        if self.storage.settings.get("active_charge") is not None:
            self.storage.settings["active_charge"] = None
            await self.storage.async_save()
        if kwh < 1.0 and d_soc < 2:
            return

        if avg_kw <= 0 and dur_min > 0:
            avg_kw = round(kwh / (dur_min / 60.0), 1)
        if peak_kw <= 0:
            peak_kw = avg_kw

        ctype_hint = self.get_charging_type_hint()
        ctype = "DC" if ("DC" in ctype_hint or peak_kw >= 24.0 or avg_kw >= 22.0) else "AC"

        via_evcc = bool(session.get("via_evcc"))
        is_home = bool(via_evcc or session.get("is_home") or (ctype == "AC" and self.is_at_home(session)))
        energy_source = "vehicle"

        # Prefer exact EVCC session energy / total meter when charged via EVCC
        if via_evcc and ctype == "AC":
            evcc_kwh = _safe_float(session.get("evcc_session_kwh"))
            if evcc_kwh is not None and 0.5 <= evcc_kwh <= (self.battery_capacity_kwh * 1.45):
                kwh = round(evcc_kwh, 2)
                energy_source = "evcc"
            else:
                evcc_t0 = _safe_float(session.get("evcc_total_start"))
                evcc_t1 = self.get_evcc_total_energy_kwh()
                if evcc_t0 is not None and evcc_t1 is not None and evcc_t1 > evcc_t0:
                    evcc_delta = evcc_t1 - evcc_t0
                    if 0.5 <= evcc_delta <= (self.battery_capacity_kwh * 1.45):
                        kwh = round(evcc_delta, 2)
                        energy_source = "evcc"

        # Prefer exact wallbox session energy or total energy meter when charging at home without EVCC
        if energy_source != "evcc" and is_home and ctype == "AC":
            wb_sess = _safe_float(session.get("wb_session_kwh"))
            if wb_sess is not None and 0.5 <= wb_sess <= (self.battery_capacity_kwh * 1.45):
                kwh = round(wb_sess, 2)
                energy_source = "wallbox"
            else:
                wb_start = _safe_float(session.get("wb_energy_start"))
                wb_end = self.get_home_wallbox_energy_kwh()
                if wb_end is not None:
                    wb_delta = (wb_end - wb_start) if (wb_start is not None and wb_end >= wb_start) else wb_end
                    if 0.5 <= wb_delta <= (self.battery_capacity_kwh * 1.45):
                        kwh = round(wb_delta, 2)
                        energy_source = "wallbox"

        charging_loss_pct: float | None = None
        kwh_estimated_loss = False
        if energy_source == "vehicle" and not has_charger_meter and net_kwh > 0.2:
            gross_kwh, applied_loss = apply_charging_loss(
                net_kwh, ctype, self.ac_charging_loss_pct, self.dc_charging_loss_pct
            )
            if applied_loss > 0.0 and gross_kwh > net_kwh:
                kwh = gross_kwh
                charging_loss_pct = applied_loss
                kwh_estimated_loss = True
        else:
            charging_loss_pct = compute_measured_loss_pct(kwh, net_kwh)

        solar_pct = (
            _safe_float(session.get("evcc_solar_pct"))
            if via_evcc
            else (_safe_float(session.get("wb_solar_pct")) if is_home else None)
        )
        solar_kwh = round(kwh * (solar_pct / 100.0), 2) if (solar_pct is not None and kwh > 0) else None
        grid_kwh = round(max(0.0, kwh - solar_kwh), 2) if solar_kwh is not None else None

        tariff_source = "fallback"
        avg_tariff: float | None = None
        evcc_cost = _safe_float(session.get("evcc_session_cost")) if via_evcc else None
        evcc_ppk = _safe_float(session.get("evcc_price_per_kwh")) if via_evcc else None

        if via_evcc and ctype == "AC" and (evcc_cost is not None or evcc_ppk is not None):
            if evcc_cost is not None:
                cost = round(max(0.0, evcc_cost), 2)
                avg_tariff = round(cost / kwh, 4) if kwh > 0.05 else (evcc_ppk or 0.0)
            else:
                assert evcc_ppk is not None
                avg_tariff = round(evcc_ppk, 4)
                cost = round(kwh * avg_tariff, 2)
            tariff_source = "evcc"
        elif is_home and ctype == "AC" and self.has_home_tariff_config:
            kwh_acc = float(session.get("kwh_acc") or 0.0)
            cost_acc = float(session.get("cost_acc") or 0.0)
            if kwh_acc >= 0.05:
                avg_tariff = round(cost_acc / kwh_acc, 4)
            else:
                samples = [float(x) for x in (session.get("price_samples") or []) if _safe_float(x) is not None]
                cur_p = self.get_home_tariff_price()
                if samples:
                    avg_tariff = round(sum(samples) / len(samples), 4)
                elif cur_p is not None:
                    avg_tariff = round(cur_p, 4)

            if avg_tariff is not None:
                if grid_kwh is not None:
                    cost = round(grid_kwh * avg_tariff, 2)
                    avg_tariff = round(cost / kwh, 4) if kwh > 0.05 else avg_tariff
                else:
                    cost = round(kwh * avg_tariff, 2)
                tariff_source = "evcc" if via_evcc else "dynamic_home"
            else:
                cost = round((grid_kwh if grid_kwh is not None else kwh) * self.avg_price_per_kwh, 2)
        else:
            cost = round((grid_kwh if grid_kwh is not None else kwh) * self.avg_price_per_kwh, 2)

        gps_now = self.get_gps_coords()
        if gps_now and self._is_coords_near_home(gps_now[0], gps_now[1]) and (energy_source in ("evcc", "wallbox") or via_evcc):
            is_home = True

        is_de = str(getattr(self.hass.config, "language", "de") or "de").strip().lower().startswith("de")
        generic_charge_label = (
            ("DC Schnellladung" if ctype == "DC" else "AC Ladevorgang")
            if is_de
            else ("DC Fast Charge" if ctype == "DC" else "AC Charge")
        )
        default_loc = (
            self._home_location_label(via_evcc=via_evcc)
            if (is_home and ctype == "AC")
            else generic_charge_label
        )

        # Exclude prolonged PV pause times from pure charging duration if pauses were recorded
        pauses_list = list(session.get("pauses") or [])
        total_pause_min = sum(int(p.get("durationMin") or 0) for p in pauses_list if isinstance(p, dict))
        eff_dur_min = max(1, dur_min - total_pause_min) if total_pause_min < dur_min else dur_min

        record: dict[str, Any] = {
            "id": str(int(session["start_ts"] * 1000)),
            "date": session["date"],
            "time": session["time"],
            "ts": int(start_ts * 1000),
            "endTs": int(end_ts * 1000),
            "kwh": kwh,
            "netKwh": net_kwh,
            "kwhEstimatedLoss": kwh_estimated_loss,
            "cost": cost,
            "type": ctype,
            "location": default_loc,
            "duration": eff_dur_min,
            "socStart": start_soc,
            "socEnd": end_soc_int,
            "peakKw": peak_kw,
            "avgKw": avg_kw,
            "curve": session.get("curve", []),
            "odometer": round(self.get_odometer_km() or 0),
            "isHome": is_home and ctype == "AC",
            "tariffSource": tariff_source,
            "energySource": energy_source,
            "calcVersion": CALC_ENGINE_VERSION,
            "dataVersion": VERSION,
        }
        if avg_tariff is not None:
            record["avgTariff"] = avg_tariff
        if charging_loss_pct is not None:
            record["chargingLossPct"] = charging_loss_pct
        if pauses_list:
            record["pauses"] = pauses_list
        if solar_pct is not None:
            record["solarPct"] = solar_pct
            record["solarKwh"] = solar_kwh
            record["gridKwh"] = grid_kwh
        if gps_now:
            record["lat"] = gps_now[0]
            record["lon"] = gps_now[1]
        await self._async_resolve_charge_location(record)
        if self.ice_comparison_enabled:
            fp_val, fp_src, fp_cc = await self.async_resolve_fuel_price_for_charge(record)
            record["fuelCountry"] = fp_cc
            record["fuelType"] = self.ice_fuel_type
            record["fuelPricePerLiter"] = fp_val
            record["fuelPriceSource"] = fp_src
            g_val, g_src = self.get_grid_co2_g_kwh(fp_cc, is_today=True)
            record["gridCo2GKwh"] = g_val
            record["gridCo2Source"] = g_src
        await self.storage.async_add_charge(record)
        await self.async_recompute_cost_ledger()
        planned_pause = (
            (self._planner_last_pause_cmd_ts > 0 and (now_ts - self._planner_last_pause_cmd_ts) <= 300.0)
            or (self._planner_active_pause_until_ts > now_ts)
        )
        if not planned_pause:
            await self._async_send_charge_complete_notification(record)
        if not self.is_charging() and not self.is_ignition_on():
            self._start_standby_session()

    @staticmethod
    def _charge_end_ts_ms(ch: dict[str, Any]) -> int:
        return charge_end_ts_ms(ch)

    @staticmethod
    def _merge_charge_curves(parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return merge_charge_curves(parts)

    @staticmethod
    def _extract_charge_pauses(ordered_parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return extract_charge_pauses(
            ordered_parts,
            format_hhmm=lambda ms: dt_util.as_local(dt_util.utc_from_timestamp(ms / 1000.0)).strftime("%H:%M"),
        )

    async def _reconcile_charge_log_entry(self, raw_entry: dict[str, Any]) -> bool:
        """Reconcile vehicle charge log against all overlapping stored charges, merging interruptions with pause markers."""
        entry = dict(raw_entry)
        log_key = str(entry.pop("_log_key", ""))
        win_start_ms = int(entry.pop("_win_start_ms", entry.get("ts") or 0))
        win_end_ms = int(entry.pop("_win_end_ms", self._charge_end_ts_ms(entry)))
        if not log_key or log_key == self._last_charge_log_key:
            return False

        self._last_charge_log_key = log_key
        self.storage.settings["last_charge_log_key"] = log_key

        pad_ms = 10 * 60 * 1000
        lo_ms = win_start_ms - pad_ms
        hi_ms = win_end_ms + pad_ms

        matched: list[dict[str, Any]] = []
        remaining: list[dict[str, Any]] = []
        for existing in self.storage.charges:
            ex_start = int(existing.get("ts") or 0)
            ex_end = self._charge_end_ts_ms(existing)
            overlaps = ex_start <= hi_ms and ex_end >= lo_ms
            if overlaps:
                matched.append(existing)
            else:
                remaining.append(existing)

        if matched:
            matched.sort(key=lambda x: int(x.get("ts") or 0))
            merged_curve = self._merge_charge_curves(matched)
            pauses = self._extract_charge_pauses(matched)

            is_home = any(bool(m.get("isHome")) for m in matched)
            meter_parts = [m for m in matched if m.get("energySource") in ("evcc", "wallbox")]
            if meter_parts:
                kwh = round(sum(float(m.get("kwh") or 0.0) for m in meter_parts), 2)
                energy_source = "evcc" if any(m.get("energySource") == "evcc" for m in meter_parts) else "wallbox"
            else:
                kwh = float(entry["kwh"])
                energy_source = "charge_log"

            curve_peak = max((float(p.get("kw") or 0.0) for p in merged_curve), default=0.0)
            sub_peak = max((float(m.get("peakKw") or 0.0) for m in matched), default=0.0)
            avg_kw = float(entry.get("avgKw") or 0.0)
            if avg_kw <= 0.0:
                tot_d = sum(max(1.0, float(m.get("duration") or 0.0)) for m in matched)
                avg_kw = round(kwh / (tot_d / 60.0), 1) if tot_d > 0 else 0.0
            peak_kw = round(max(curve_peak, sub_peak, float(entry.get("peakKw") or 0.0), avg_kw), 1)

            ctype = str(entry.get("type") or "AC").upper()
            if peak_kw >= 24.0:
                ctype = "DC"

            # Prefer exact address from vehicle charge log (unless generic or home wallbox label)
            generic_locs = {"", "DC Schnellladung", "AC Ladevorgang", "DC Fast Charge", "AC Charge", "Ladestation", "Charging station"}
            log_loc = str(entry.get("location") or "").strip()
            existing_loc = next(
                (str(m.get("location") or "").strip() for m in matched if str(m.get("location") or "").strip() not in generic_locs),
                "",
            )
            lat_merged = entry.get("lat") if entry.get("lat") is not None else next((m.get("lat") for m in matched if m.get("lat") is not None), None)
            lon_merged = entry.get("lon") if entry.get("lon") is not None else next((m.get("lon") for m in matched if m.get("lon") is not None), None)
            has_cpo = bool(entry.get("cpo") or any(m.get("cpo") for m in matched))
            if not has_cpo and self._is_coords_near_home(_safe_float(lat_merged), _safe_float(lon_merged)):
                is_home = True

            manual_loc_part = next((m for m in matched if m.get("locationManual") and str(m.get("location") or "").strip()), None)
            if manual_loc_part:
                location = str(manual_loc_part["location"]).strip()
            elif entry.get("cpo"):
                location = str(entry["cpo"]).strip()
            elif is_home and ctype == "AC":
                location = self._home_location_label()
            elif log_loc not in generic_locs:
                location = log_loc
            elif existing_loc:
                location = existing_loc
            else:
                is_de = str(getattr(self.hass.config, "language", "de") or "de").strip().lower().startswith("de")
                location = (
                    ("DC Schnellladung" if ctype == "DC" else "AC Ladevorgang")
                    if is_de
                    else ("DC Fast Charge" if ctype == "DC" else "AC Charge")
                )

            manual_parts = [m for m in matched if m.get("costManual")]
            dyn_parts = [
                m for m in matched
                if m.get("tariffSource") in ("evcc", "dynamic_home") and _safe_float(m.get("avgTariff")) is not None
            ]
            cost_manual = False
            tariff_source = "fallback"
            avg_tariff: float | None = None

            if manual_parts:
                cost_manual = True
                cost = round(sum(float(m.get("cost") or 0.0) for m in manual_parts), 2)
                tariff_source = str(manual_parts[0].get("tariffSource") or "manual")
            elif dyn_parts:
                w_kwh = sum(max(0.1, float(m.get("kwh") or 0.0)) for m in dyn_parts)
                w_cost = sum(max(0.1, float(m.get("kwh") or 0.0)) * float(m["avgTariff"]) for m in dyn_parts)
                avg_tariff = round(w_cost / w_kwh, 4) if w_kwh > 0 else float(dyn_parts[0]["avgTariff"])
                cost = round(kwh * avg_tariff, 2)
                tariff_source = "evcc" if any(m.get("tariffSource") == "evcc" for m in dyn_parts) else "dynamic_home"
            else:
                cost = round(kwh * self.avg_price_per_kwh, 2)

            soc_start = entry.get("socStart") if entry.get("socStart") is not None else matched[0].get("socStart")
            soc_end = entry.get("socEnd") if entry.get("socEnd") is not None else matched[-1].get("socEnd")
            dur_min = int(entry.get("duration") or 0) or sum(max(1, int(m.get("duration") or 0)) for m in matched)
            odo = max([int(m.get("odometer") or 0) for m in matched] + [int(entry.get("odometer") or 0)])

            consolidated: dict[str, Any] = {
                "id": str(entry.get("id") or entry.get("ts") or matched[0].get("id")),
                "date": entry.get("date") or matched[0].get("date") or "",
                "time": entry.get("time") or matched[0].get("time") or "",
                "ts": int(entry.get("ts") or matched[0].get("ts") or 0),
                "endTs": int(entry.get("endTs") or self._charge_end_ts_ms(matched[-1])),
                "kwh": round(kwh, 2 if energy_source == "wallbox" else 1),
                "cost": cost,
                "costManual": cost_manual,
                "type": ctype,
                "location": location,
                "duration": dur_min,
                "socStart": soc_start,
                "socEnd": soc_end,
                "peakKw": peak_kw,
                "avgKw": round(avg_kw, 1),
                "curve": merged_curve,
                "odometer": odo,
                "isHome": is_home and ctype == "AC",
                "tariffSource": tariff_source,
                "energySource": energy_source,
                "chargeLogMerged": True,
                "calcVersion": CALC_ENGINE_VERSION,
                "dataVersion": VERSION,
            }
            if avg_tariff is not None:
                consolidated["avgTariff"] = avg_tariff
            solar_parts = [m for m in matched if _safe_float(m.get("solarPct")) is not None]
            if solar_parts and kwh > 0:
                sol_kwh_sum = sum(
                    float(m.get("solarKwh")) if _safe_float(m.get("solarKwh")) is not None
                    else float(m.get("kwh") or 0.0) * (float(m["solarPct"]) / 100.0)
                    for m in solar_parts
                )
                sol_pct_merged = round(max(0.0, min(100.0, (sol_kwh_sum / max(0.1, kwh)) * 100.0)), 1)
                consolidated["solarPct"] = sol_pct_merged
                consolidated["solarKwh"] = round(kwh * (sol_pct_merged / 100.0), 2)
                consolidated["gridKwh"] = round(max(0.0, kwh - consolidated["solarKwh"]), 2)
            if pauses:
                consolidated["pauses"] = pauses
            if entry.get("fuelCountry"):
                consolidated["fuelCountry"] = entry["fuelCountry"]
            if lat_merged is not None and lon_merged is not None:
                consolidated["lat"] = lat_merged
                consolidated["lon"] = lon_merged
            if manual_loc_part:
                consolidated["locationManual"] = True
            if entry.get("cpo"):
                consolidated["cpo"] = entry["cpo"]
            if entry.get("stationAddress"):
                consolidated["stationAddress"] = entry["stationAddress"]
            for m in matched:
                if isinstance(m.get("tags"), list) and m["tags"]:
                    consolidated["tags"] = list(dict.fromkeys([*(consolidated.get("tags") or []), *m["tags"]]))
                if isinstance(m.get("excludedTags"), list) and m["excludedTags"]:
                    consolidated["excludedTags"] = list(dict.fromkeys([*(consolidated.get("excludedTags") or []), *m["excludedTags"]]))
                if m.get("greenPowerManual"):
                    consolidated["greenPower"] = bool(m.get("greenPower"))
                    consolidated["greenPowerManual"] = True
            await self._async_resolve_charge_location(consolidated)
            if self.ice_comparison_enabled:
                fp_val, fp_src, fp_cc = await self.async_resolve_fuel_price_for_charge(consolidated)
                consolidated["fuelCountry"] = fp_cc
                consolidated["fuelType"] = self.ice_fuel_type
                consolidated["fuelPricePerLiter"] = fp_val
                consolidated["fuelPriceSource"] = fp_src
                is_td = str(consolidated.get("date") or "")[:10] >= dt_util.now().strftime("%Y-%m-%d")
                g_val, g_src = self.get_grid_co2_g_kwh(fp_cc, is_today=is_td)
                consolidated["gridCo2GKwh"] = g_val
                consolidated["gridCo2Source"] = g_src

            self.storage.data["charges"] = [consolidated] + remaining
            self.storage.data["charges"].sort(key=lambda c: c.get("ts", 0), reverse=True)
            self.storage.data["charges"] = self.storage.data["charges"][:1000]
            await self.async_recompute_cost_ledger()
            _LOGGER.info(
                "EV Cockpit (%s): merged %d charge record(s) with vehicle charge log (%s, %.1f kWh, %d pause(s))",
                self.vehicle_name,
                len(matched),
                location,
                consolidated["kwh"],
                len(pauses),
            )
            return True

        # Standalone charge log entry without live session: apply dynamic home tariff & resolve CPO/address/Zuhause
        is_home_standalone = bool(
            (entry.get("type") == "AC" and self.is_at_home())
            or self._is_coords_near_home(_safe_float(entry.get("lat")), _safe_float(entry.get("lon")))
        )
        if is_home_standalone:
            entry["isHome"] = True
            entry["cpo"] = ""
            entry["location"] = self._home_location_label()
            if entry.get("type") == "AC" and self.has_home_tariff_config:
                home_p = self.get_home_tariff_price()
                if home_p is not None:
                    entry["cost"] = round(float(entry["kwh"]) * home_p, 2)
                    entry["avgTariff"] = home_p
                    entry["tariffSource"] = "dynamic_home"
        await self._async_resolve_charge_location(entry)
        if self.ice_comparison_enabled:
            fp_val, fp_src, fp_cc = await self.async_resolve_fuel_price_for_charge(entry)
            entry["fuelCountry"] = fp_cc
            entry["fuelType"] = self.ice_fuel_type
            entry["fuelPricePerLiter"] = fp_val
            entry["fuelPriceSource"] = fp_src
            is_td = str(entry.get("date") or "")[:10] >= dt_util.now().strftime("%Y-%m-%d")
            g_val, g_src = self.get_grid_co2_g_kwh(fp_cc, is_today=is_td)
            entry["gridCo2GKwh"] = g_val
            entry["gridCo2Source"] = g_src
        await self.storage.async_add_charge(entry)
        await self.async_recompute_cost_ledger()
        return True

    async def _on_charge_log_update(self) -> None:
        entry = self.extract_charge_log_entry()
        if not entry:
            return
        await self._reconcile_charge_log_entry(entry)
