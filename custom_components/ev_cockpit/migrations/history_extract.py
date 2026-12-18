"""Recorder history extraction for backfill trips, climate, and standby sessions."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    CHARGING_STATES,
    CLIMATE_ACTIVE_STATES,
    CLIMATE_OFF_STATES,
    IGNITION_OFF_STATES,
    IGNITION_ON_STATES,
    SENSOR_CHARGING,
    SENSOR_CLIMATE,
    SENSOR_IGNITION,
    SENSOR_LOCATION,
    SENSOR_ODOMETER,
    SENSOR_SOC,
    CALC_ENGINE_VERSION,
    VERSION,
)


_LOGGER = logging.getLogger(__name__)


class HistoryExtractMixin:
    """Recorder history extraction for backfill trips, climate, and standby sessions."""

    async def _async_startup_migration(self) -> None:
        try:
            await asyncio.sleep(2.0)
            try:
                res = await self.async_run_migrations(force=False, history_days=10)
                _LOGGER.info("EV Cockpit retroactive migration (%s): %s", self.vehicle_name, res)
            except asyncio.CancelledError:
                raise
            except Exception:
                _LOGGER.exception("EV Cockpit startup migration failed for %s", self.vehicle_name)
            if self._needs_naming_refresh():
                self.schedule_trip_name_refresh(force=False, startup_delay_sec=2.0)
        except asyncio.CancelledError:
            return

    async def _fetch_recorder_states_window(
        self,
        entity_ids: list[str],
        start_dt: Any,
        end_dt: Any,
    ) -> dict[str, list[Any]]:
        """Fetch raw state history for specific entities over [start_dt, end_dt] from HA Recorder."""
        clean_eids = [eid for eid in dict.fromkeys(entity_ids) if eid]
        if not clean_eids:
            return {}
        try:
            from homeassistant.components.recorder import get_instance
            from homeassistant.components.recorder.history import get_significant_states
        except Exception:
            return {}

        def _query() -> dict[str, list[Any]]:
            try:
                return get_significant_states(
                    self.hass,
                    start_dt,
                    end_dt,
                    clean_eids,
                    include_start_time_state=True,
                    significant_changes_only=False,
                    minimal_response=False,
                    no_attributes=False,
                )
            except TypeError:
                return get_significant_states(self.hass, start_dt, end_dt, clean_eids)

        try:
            rec = get_instance(self.hass)
            if rec is not None and hasattr(rec, "async_add_executor_job"):
                return await rec.async_add_executor_job(_query)
            return await self.hass.async_add_executor_job(_query)
        except Exception:
            _LOGGER.debug("Recorder history query skipped/failed for %s", self.vehicle_name, exc_info=True)
            return {}

    async def _fetch_recorder_history(self, days: int = 10) -> dict[str, list[Any]]:
        """Fetch recent state history from HA Recorder (gracefully returns empty dict if unavailable)."""
        entity_ids = [
            eid
            for eid in (
                self.sensors.get(SENSOR_SOC),
                self.sensors.get(SENSOR_ODOMETER),
                self.sensors.get(SENSOR_IGNITION),
                self.sensors.get(SENSOR_LOCATION),
                self.sensors.get(SENSOR_CLIMATE),
                self.sensors.get(SENSOR_CHARGING),
            )
            if eid
        ]
        end_dt = dt_util.utcnow()
        start_dt = end_dt - timedelta(days=max(1, int(days)))
        return await self._fetch_recorder_states_window(entity_ids, start_dt, end_dt)

    def _build_historical_sub_soc_series(
        self,
        odo_pts: list[dict[str, float]],
        soc_pts: list[dict[str, float]],
        fallback_cons: float = 17.5,
    ) -> list[dict[str, float]]:
        """Build a continuous fractional Sub-SoC timeline across historical ODO & SOC points."""
        if not soc_pts:
            return []
        has_native_dec = any(abs(p["val"] - round(p["val"])) > 0.02 for p in soc_pts)
        if has_native_dec:
            return [{"ts": p["ts"], "val": round(p["val"], 2), "real_soc": p["val"]} for p in sorted(soc_pts, key=lambda x: x["ts"])]

        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        base_cons = max(6.0, min(50.0, float(fallback_cons or 17.5)))
        base_pct_per_km = ((base_cons / 100.0) / cap) * 100.0

        events: list[dict[str, Any]] = []
        for p in soc_pts:
            events.append({"kind": "soc", "ts": p["ts"], "val": p["val"]})
        for p in odo_pts:
            events.append({"kind": "km", "ts": p["ts"], "val": p["val"]})
        events.sort(key=lambda e: (e["ts"], 0 if e["kind"] == "soc" else 1))

        est: float | None = None
        last_int_soc: float | None = None
        last_soc_ts: float = -1.0
        last_km: float | None = None
        last_km_ts: float = -1.0
        series: list[dict[str, float]] = []

        for ev in events:
            if ev["kind"] == "soc":
                v = max(0.0, min(100.0, float(ev["val"])))
                if est is None:
                    est = 100.0 if v >= 100.0 else (0.0 if v <= 0.0 else min(100.0, v + 0.5))
                elif last_int_soc is not None and v > last_int_soc + 0.5:
                    est = 100.0 if v >= 100.0 else (v + 0.10 if v - last_int_soc <= 1.2 else min(100.0, v + 0.50))
                elif last_int_soc is not None and v < last_int_soc - 0.5:
                    if v <= 0.0:
                        est = 0.0
                    elif last_int_soc - v <= 1.2:
                        if est > v + 0.98:
                            est = v + 0.92
                        elif est < v:
                            est = v + 0.15
                        else:
                            est = 0.70 * est + 0.30 * (v + 0.88)
                    elif est > v + 0.98 or est < v:
                        est = min(100.0, v + 0.50)
                else:
                    if v >= 100.0:
                        est = 100.0
                    elif v <= 0.0:
                        est = 0.0
                    elif est > v + 0.98:
                        est = v + 0.95
                    elif est < v:
                        est = v

                last_int_soc = v
                last_soc_ts = ev["ts"]
                series.append({"ts": ev["ts"], "val": round(est, 3), "real_soc": v})
            else:
                km_v = float(ev["val"])
                if last_km is not None and km_v > last_km and est is not None:
                    dkm = km_v - last_km
                    if 0.0 < dkm <= 500.0:
                        total_dt = max(1.0, ev["ts"] - last_km_ts) if last_km_ts > 0 else 60.0
                        eff_frac = 1.0
                        if last_soc_ts > last_km_ts > 0:
                            if total_dt <= 45.0 * 60.0:
                                eff_frac = max(0.0, min(1.0, (ev["ts"] - last_soc_ts) / total_dt))
                            elif ev["ts"] - last_soc_ts <= 15.0 * 60.0:
                                est_drive_s = max(120.0, dkm * 1.15 * 60.0)
                                eff_frac = max(0.0, min(1.0, (ev["ts"] - last_soc_ts) / est_drive_s))
                        eff_dkm = dkm * eff_frac
                        dt_h = total_dt / 3600.0
                        speed = (dkm / dt_h) if (0.002 < dt_h < 2.0) else 50.0
                        factor = 1.18 if speed > 105.0 else (1.08 if speed > 85.0 else (1.10 if speed < 22.0 else 1.0))
                        est = max(0.0, est - eff_dkm * base_pct_per_km * factor)
                        if last_int_soc is not None:
                            est = max(max(0.0, last_int_soc - 0.15), est)
                        series.append({"ts": ev["ts"], "val": round(est, 3), "km": km_v})
                last_km = km_v
                last_km_ts = ev["ts"]
        return series

    @staticmethod
    def _lookup_sub_soc(series: list[dict[str, float]], target_ts: float, mode: str = "end") -> float | None:
        if not series:
            return None
        limit = target_ts if mode == "before" else target_ts + 120.0
        best: float | None = None
        for p in series:
            if p["ts"] <= limit:
                best = p["val"]
            else:
                break
        return round(best, 2) if best is not None else None

    def _build_nodes_for_window(
        self,
        odo_pts: list[dict[str, float]],
        sub_series: list[dict[str, float]],
        start_ts: float,
        end_ts: float,
        km_start: float | None = None,
        soc_start: float | None = None,
        total_km: float | None = None,
        soc_end: float | None = None,
    ) -> list[dict[str, float]]:
        if not odo_pts:
            return []
        # Find the TRUE pre-trip odometer reading (last point at or before start_ts + 15s)
        pre_pt: dict[str, float] | None = None
        for p in odo_pts:
            if p["ts"] <= start_ts + 15.0:
                pre_pt = p
            else:
                break

        win_odo = [p for p in odo_pts if start_ts - 60.0 <= p["ts"] <= end_ts + 180.0]
        if not win_odo and pre_pt is None:
            return []

        if km_start is not None:
            base_km = float(km_start)
        elif pre_pt is not None:
            base_km = float(pre_pt["val"])
        elif win_odo and total_km and (win_odo[-1]["val"] - win_odo[0]["val"]) < float(total_km) * 0.90:
            base_km = max(0.0, float(win_odo[-1]["val"]) - float(total_km))
        elif win_odo:
            base_km = float(win_odo[0]["val"])
        else:
            return []

        s0 = soc_start if soc_start is not None else self._lookup_sub_soc(sub_series, start_ts, "before")
        if s0 is None:
            return []

        max_allowed_km = (base_km + float(total_km) + 0.25) if (total_km and float(total_km) > 0) else float("inf")
        nodes: list[dict[str, float]] = [{"ts": start_ts, "km": base_km, "soc": float(s0)}]
        for p in win_odo:
            if p["ts"] < start_ts:
                continue
            if p["val"] <= nodes[-1]["km"] + 0.05 or p["val"] > max_allowed_km:
                continue
            sp = self._lookup_sub_soc(sub_series, p["ts"], "end")
            nodes.append({"ts": p["ts"], "km": p["val"], "soc": sp if sp is not None else nodes[-1]["soc"]})

        s1 = soc_end if soc_end is not None else self._lookup_sub_soc(sub_series, end_ts, "end")
        if total_km and float(total_km) > 0:
            target_end_km = base_km + float(total_km)
            if nodes[-1]["km"] < target_end_km - 0.15:
                nodes.append({"ts": max(end_ts, nodes[-1]["ts"] + 30.0), "km": target_end_km, "soc": float(s1) if s1 is not None else nodes[-1]["soc"]})
            elif s1 is not None:
                nodes[-1]["soc"] = float(s1)
        elif s1 is not None:
            nodes[-1]["soc"] = float(s1)
        return nodes

    def _extract_history_trips_for_backfill(
        self,
        odo_pts: list[dict[str, float]],
        loc_pts: list[dict[str, Any]],
        ign_pts: list[dict[str, Any]],
        sub_series: list[dict[str, float]],
        learned_cons: float,
    ) -> list[dict[str, Any]]:
        if len(odo_pts) < 2:
            return []
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        raw_trips: list[dict[str, Any]] = []

        def _build_track(t_start: float, t_end: float) -> list[list[float]]:
            track: list[list[float]] = []
            start_loc = None
            end_loc = None
            for lp in loc_pts:
                if lp["ts"] <= t_start + 45.0:
                    start_loc = lp
                if t_end - 120.0 <= lp["ts"] <= t_end + 240.0:
                    if end_loc is None or abs(lp["ts"] - t_end) < abs(end_loc["ts"] - t_end):
                        end_loc = lp
            def _push(lp: dict[str, Any] | None) -> None:
                if not lp or lp.get("lat") is None or lp.get("lon") is None:
                    return
                if not track or abs(track[-1][0] - lp["lat"]) > 0.0001 or abs(track[-1][1] - lp["lon"]) > 0.0001:
                    track.append([lp["lat"], lp["lon"]])
            _push(start_loc)
            for lp in loc_pts:
                if t_start < lp["ts"] < t_end - 30.0:
                    _push(lp)
            _push(end_loc)
            return track[:250]

        def _collect_odo_fallback(pts_slice: list[dict[str, float]]) -> None:
            if len(pts_slice) < 2:
                return
            base_idx = 0
            cur_pts: list[dict[str, float]] = []

            def _push_seg(base_pt: dict[str, float], pts: list[dict[str, float]]) -> None:
                if not pts:
                    return
                km = round(pts[-1]["val"] - base_pt["val"], 1)
                if km < 0.8:
                    return
                t_first = pts[0]["ts"]
                t_end = pts[-1]["ts"]
                lead_s = min(25.0 * 60.0, max(120.0, (pts[0]["val"] - base_pt["val"]) * 1.15 * 60.0))
                t_start = max(base_pt["ts"], t_first - lead_s)
                dur_min = max(2, round((t_end - t_start) / 60.0))
                raw_trips.append(
                    {
                        "t_start": t_start,
                        "t_end": t_end,
                        "km_start": base_pt["val"],
                        "km": km,
                        "dur_min": dur_min,
                        "track": _build_track(t_start, t_end),
                    }
                )

            for i in range(1, len(pts_slice)):
                p = pts_slice[i]
                prev = pts_slice[i - 1]
                if p["val"] <= prev["val"]:
                    if not cur_pts:
                        base_idx = i
                    continue
                cur_pts.append(p)
                next_mv = None
                for j in range(i + 1, len(pts_slice)):
                    if pts_slice[j]["val"] > p["val"]:
                        next_mv = pts_slice[j]
                        break
                gap_min = ((next_mv["ts"] - p["ts"]) / 60.0) if next_mv else 9999.0
                if gap_min > 20.0:
                    _push_seg(pts_slice[base_idx], cur_pts)
                    base_idx = i
                    cur_pts = []
            if cur_pts:
                _push_seg(pts_slice[base_idx], cur_pts)

        # Parse ignition sessions if present
        sessions: list[tuple[float, float]] = []
        if ign_pts:
            cur_on: float | None = None
            for p in sorted(ign_pts, key=lambda x: x["ts"]):
                st = str(p.get("state") or "").strip().lower()
                if not st or st in ("unknown", "unavailable", "none"):
                    continue
                if st in IGNITION_ON_STATES:
                    if cur_on is None:
                        if sessions and p["ts"] - sessions[-1][1] < 20.0:
                            cur_on = sessions.pop()[0]
                        else:
                            cur_on = p["ts"]
                elif st in IGNITION_OFF_STATES:
                    if cur_on is not None:
                        if p["ts"] > cur_on:
                            sessions.append((cur_on, p["ts"]))
                        cur_on = None

        if sessions:
            ign_cov = min(p["ts"] for p in ign_pts)
            pre_odo = [p for p in odo_pts if p["ts"] < ign_cov - 300.0]
            if len(pre_odo) >= 2:
                _collect_odo_fallback(pre_odo)
            for idx, (t_on, t_off) in enumerate(sessions):
                next_on = sessions[idx + 1][0] if idx + 1 < len(sessions) else float("inf")
                end_limit = min(t_off + 180.0, next_on - 10.0)
                base_pt = None
                for op in odo_pts:
                    if op["ts"] <= t_on + 15.0:
                        base_pt = op
                    else:
                        break
                if base_pt is None:
                    base_pt = next((op for op in odo_pts if t_on <= op["ts"] <= end_limit), None)
                if base_pt is None:
                    continue
                move_pts = [op for op in odo_pts if base_pt["ts"] < op["ts"] <= end_limit and op["val"] > base_pt["val"]]
                if not move_pts:
                    continue
                km = round(move_pts[-1]["val"] - base_pt["val"], 1)
                if km < 0.8:
                    continue
                t_soc_end = min(max(t_off, move_pts[-1]["ts"]), end_limit)
                raw_trips.append(
                    {
                        "t_start": t_on,
                        "t_end": t_soc_end,
                        "km_start": base_pt["val"],
                        "km": km,
                        "dur_min": max(1, round((t_off - t_on) / 60.0)),
                        "track": _build_track(t_on, t_soc_end),
                    }
                )
        else:
            _collect_odo_fallback(odo_pts)

        out: list[dict[str, Any]] = []
        for rt in raw_trips:
            s0 = self._lookup_sub_soc(sub_series, rt["t_start"], "before")
            s1 = self._lookup_sub_soc(sub_series, rt["t_end"], "end")
            kwh = 0.0
            cons = 0.0
            if s0 is not None and s1 is not None and s0 > s1:
                cand_kwh = ((s0 - s1) / 100.0) * cap
                raw_cons = (cand_kwh / rt["km"]) * 100.0
                if 6.0 <= raw_cons <= 55.0:
                    kwh = round(cand_kwh, 2)
                    cons = round(raw_cons, 1)
            if cons <= 0.0:
                cons = round(learned_cons, 1)
                kwh = round((rt["km"] * cons) / 100.0, 2)
            nodes = self._build_nodes_for_window(
                odo_pts, sub_series, rt["t_start"], rt["t_end"], rt["km_start"], s0, total_km=rt["km"], soc_end=s1
            )
            profile = self._build_trip_profile_from_nodes(
                nodes, rt["t_start"], rt["km_start"], s0,
                total_km=rt["km"], end_ts=rt["t_end"], end_soc=s1, trip_cons=cons,
            )
            start_dt = dt_util.as_local(dt_util.utc_from_timestamp(rt["t_start"]))
            avg_spd = round((rt["km"] / (rt["dur_min"] / 60.0)), 1) if rt["dur_min"] > 0 else 0.0
            rec: dict[str, Any] = {
                "id": str(int(rt["t_start"] * 1000)),
                "date": start_dt.strftime("%Y-%m-%d"),
                "time": start_dt.strftime("%H:%M"),
                "ts": int(rt["t_start"] * 1000),
                "km": rt["km"],
                "startKm": round(float(rt["km_start"]), 2),
                "endKm": round(float(rt["km_start"]) + float(rt["km"]), 2),
                "kwh": kwh,
                "consumption": cons,
                "duration": rt["dur_min"],
                "avgSpeedKmh": avg_spd,
                "socStart": round(s0, 1) if s0 is not None else None,
                "socEnd": round(s1, 1) if s1 is not None else None,
                "from": "",
                "to": f"Fahrt ({rt['km']:.1f} km)",
                "track": rt["track"],
                "subSocApplied": True,
                "calcVersion": CALC_ENGINE_VERSION,
                "dataVersion": VERSION,
            }
            if len(profile) >= 2:
                rec["profile"] = profile
            out.append(rec)
        return out

    def _extract_climate_sessions_from_history(
        self,
        clim_pts: list[dict[str, Any]],
        soc_pts: list[dict[str, float]],
        odo_pts: list[dict[str, float]],
        chg_pts: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Extract stationary preconditioning sessions and battery consumption from HA Recorder history."""
        if not clim_pts or not soc_pts:
            return []
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))

        # Build ON -> OFF intervals (merging tiny <= 60s off glitches, e.g. Camping Mode restarts)
        intervals: list[tuple[float, float]] = []
        cur_on: float | None = None
        for p in sorted(clim_pts, key=lambda x: x["ts"]):
            st = str(p.get("state") or "").strip().lower()
            if not st or st in ("unknown", "unavailable"):
                continue
            if st in CLIMATE_ACTIVE_STATES:
                if cur_on is None:
                    if intervals and (p["ts"] - intervals[-1][1]) <= 60.0:
                        cur_on = intervals.pop()[0]
                    else:
                        cur_on = p["ts"]
            elif st in CLIMATE_OFF_STATES:
                if cur_on is not None:
                    if p["ts"] > cur_on:
                        intervals.append((cur_on, p["ts"]))
                    cur_on = None

        out: list[dict[str, Any]] = []
        for t_on, t_off in intervals:
            dur_s = t_off - t_on
            if dur_s < 60.0 or dur_s > 12 * 3600.0:
                continue

            # Check if the car drove during this interval -> clip end time before odometer moved
            eff_end = t_off
            odo_start: float | None = None
            for op in odo_pts:
                if op["ts"] <= t_on + 30.0:
                    odo_start = op["val"]
                elif op["ts"] <= t_off + 30.0:
                    if odo_start is not None and (op["val"] - odo_start) >= 0.3:
                        eff_end = min(eff_end, op["ts"] - 5.0)
                        break
            if eff_end - t_on < 60.0:
                continue

            # Check if car was charging during this interval
            was_charging = False
            last_chg_state = ""
            for cp in chg_pts:
                if cp["ts"] <= t_on:
                    last_chg_state = str(cp.get("state") or "").strip().lower()
                elif cp["ts"] <= eff_end:
                    if str(cp.get("state") or "").strip().lower() in CHARGING_STATES:
                        was_charging = True
                        break
            if last_chg_state in CHARGING_STATES:
                was_charging = True

            # Start SoC (last reading <= t_on + 30s) and End SoC (reading at eff_end + 90s settle window)
            s_start: float | None = None
            for sp in soc_pts:
                if sp["ts"] <= t_on + 30.0:
                    s_start = sp["val"]
                else:
                    break
            if s_start is None:
                continue

            s_end: float | None = None
            s_min: float = s_start
            for sp in soc_pts:
                if sp["ts"] <= eff_end + 90.0:
                    s_end = sp["val"]
                    if t_on <= sp["ts"] <= eff_end + 90.0 and sp["val"] < s_min:
                        s_min = sp["val"]
                else:
                    break
            if s_end is None:
                s_end = s_start

            dur_min = max(1, round((eff_end - t_on) / 60.0))
            if s_end > s_start + 0.5:
                was_charging = True

            soc_drop = 0.0 if was_charging else max(0.0, s_start - min(s_end, s_min))
            estimated = False
            grid_powered = bool(was_charging)
            if was_charging:
                kwh = 0.0
                soc_drop = 0.0
            elif soc_drop >= 0.1:
                kwh = round((soc_drop / 100.0) * cap, 2)
                # Guard against bogus wake-up jumps (> 14 kW average over > 5 min)
                max_plaus_kwh = max(cap * 0.02, (dur_min / 60.0) * 10.0)
                if kwh > max_plaus_kwh and dur_min >= 5:
                    kwh = round(max_plaus_kwh, 2)
                    soc_drop = round((kwh / cap) * 100.0, 1)
                    estimated = True
            elif dur_min >= 2:
                est_kwh = min(cap * 0.009, (dur_min / 60.0) * 2.5)
                kwh = round(est_kwh, 2)
                soc_drop = round((est_kwh / cap) * 100.0, 1)
                estimated = True
            else:
                continue

            start_dt = dt_util.as_local(dt_util.utc_from_timestamp(t_on))
            end_dt = dt_util.as_local(dt_util.utc_from_timestamp(eff_end))
            out.append(
                {
                    "id": str(int(t_on * 1000)),
                    "date": start_dt.strftime("%Y-%m-%d"),
                    "time": start_dt.strftime("%H:%M"),
                    "endTime": end_dt.strftime("%H:%M"),
                    "ts": int(t_on * 1000),
                    "endTs": int(eff_end * 1000),
                    "duration": dur_min,
                    "socStart": round(s_start, 1),
                    "socEnd": round(s_end, 1),
                    "socDrop": round(soc_drop, 1),
                    "kwh": round(kwh, 2),
                    "estimated": estimated,
                    "gridPowered": grid_powered,
                }
            )
        return out

    def _extract_standby_sessions_from_history(
        self,
        soc_pts: list[dict[str, float]],
        odo_pts: list[dict[str, float]],
        chg_pts: list[dict[str, Any]],
        clim_sessions: list[dict[str, Any]],
        ign_pts: list[dict[str, Any]] | None = None,
        trips: list[dict[str, Any]] | None = None,
        charges: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Extract strictly stationary idle/standby drain periods (excluding trips, ignition, charging & settle delays)."""
        if len(soc_pts) < 2:
            return []
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))

        # 1. Build merged busy intervals [start, end] where vehicle was driving, charging, or settling afterwards
        raw_busy: list[tuple[float, float]] = []

        # a) Stored trips (incl. 10-min post-drive SoC settle buffer so delayed trip SoC updates never leak into standby!)
        for tr in (trips or []):
            t_s = float(tr.get("ts") or 0) / 1000.0
            if t_s <= 0:
                continue
            t_e = self._trip_end_ts_sec(tr)
            raw_busy.append((t_s - 120.0, t_e + 600.0))

        # b) Stored charges (incl. 5-min post-charge buffer)
        for ch in (charges or []):
            c_s = float(ch.get("ts") or 0) / 1000.0
            if c_s <= 0:
                continue
            c_e = self._charge_end_ts_ms(ch) / 1000.0
            raw_busy.append((c_s - 120.0, c_e + 300.0))

        # c) Ignition ON -> OFF intervals from Recorder
        ign_on: float | None = None
        for ip in sorted((ign_pts or []), key=lambda x: x["ts"]):
            st_l = str(ip.get("state") or "").strip().lower()
            if st_l in IGNITION_ON_STATES:
                if ign_on is None:
                    ign_on = float(ip["ts"])
            elif st_l in IGNITION_OFF_STATES and ign_on is not None:
                raw_busy.append((ign_on - 60.0, float(ip["ts"]) + 600.0))
                ign_on = None
        if ign_on is not None:
            raw_busy.append((ign_on - 60.0, float(soc_pts[-1]["ts"]) + 600.0))

        # d) Charging state ON -> OFF intervals from Recorder
        chg_on: float | None = None
        for cp in sorted((chg_pts or []), key=lambda x: x["ts"]):
            st_l = str(cp.get("state") or "").strip().lower()
            if st_l in CHARGING_STATES:
                if chg_on is None:
                    chg_on = float(cp["ts"])
            elif chg_on is not None:
                raw_busy.append((chg_on - 60.0, float(cp["ts"]) + 300.0))
                chg_on = None
        if chg_on is not None:
            raw_busy.append((chg_on - 60.0, float(soc_pts[-1]["ts"]) + 300.0))

        # e) Odometer movement clusters (catch any short/unrecorded drives)
        sorted_odo = sorted((odo_pts or []), key=lambda x: x["ts"])
        for i in range(1, len(sorted_odo)):
            if (sorted_odo[i]["val"] - sorted_odo[i - 1]["val"]) >= 0.3:
                # Car moved between sorted_odo[i-1] and sorted_odo[i]
                t_a = max(sorted_odo[i - 1]["ts"], sorted_odo[i]["ts"] - 1800.0)
                raw_busy.append((t_a - 120.0, sorted_odo[i]["ts"] + 600.0))

        raw_busy.sort(key=lambda x: x[0])
        busy: list[tuple[float, float]] = []
        for s_b, e_b in raw_busy:
            if not busy or s_b > busy[-1][1]:
                busy.append((s_b, e_b))
            else:
                busy[-1] = (busy[-1][0], max(busy[-1][1], e_b))

        # 2. Split timeline into strictly stationary park windows between busy intervals
        t_min = float(soc_pts[0]["ts"])
        t_max = float(soc_pts[-1]["ts"])
        park_windows: list[tuple[float, float]] = []
        cur = t_min
        for s_b, e_b in busy:
            if e_b <= t_min or s_b >= t_max:
                continue
            if s_b > cur + 1800.0:
                park_windows.append((cur, min(s_b, t_max)))
            cur = max(cur, e_b)
        if t_max > cur + 1800.0:
            park_windows.append((cur, t_max))

        # Helper: verify odometer didn't move during [w_start, w_end]
        def _odo_moved_in_window(w_s: float, w_e: float) -> bool:
            first_v: float | None = None
            last_v: float | None = None
            for op in sorted_odo:
                if op["ts"] <= w_s + 60.0:
                    first_v = op["val"]
                if op["ts"] <= w_e + 60.0:
                    last_v = op["val"]
                else:
                    break
            return first_v is not None and last_v is not None and (last_v - first_v) >= 0.3

        sorted_soc = sorted(soc_pts, key=lambda x: x["ts"])
        out: list[dict[str, Any]] = []

        for w_s, w_e in park_windows:
            dur_s = w_e - w_s
            dur_h = dur_s / 3600.0
            if dur_h < 2.0 or dur_h > 30 * 24:
                continue
            if _odo_moved_in_window(w_s, w_e):
                continue

            # Find settled start SoC (first reading inside window, or last reading just before window)
            win_socs = [p for p in sorted_soc if w_s <= p["ts"] <= w_e]
            pre_soc = None
            for p in sorted_soc:
                if p["ts"] <= w_s:
                    pre_soc = p
                else:
                    break

            start_soc = float(win_socs[0]["val"]) if win_socs else (float(pre_soc["val"]) if pre_soc else None)
            end_soc = float(win_socs[-1]["val"]) if win_socs else start_soc
            if start_soc is None or end_soc is None:
                continue

            # Ignore unflagged charging rises inside window
            if any((float(win_socs[k]["val"]) - float(win_socs[k - 1]["val"])) >= 2.0 for k in range(1, len(win_socs))):
                continue

            total_drop = max(0.0, start_soc - end_soc)

            # Subtract any non-grid-powered climate sessions overlapping [w_s, w_e]
            clim_drop = 0.0
            clim_kwh = 0.0
            for cs in clim_sessions:
                if cs.get("gridPowered"):
                    continue
                c_start = float(cs.get("ts") or 0) / 1000.0
                c_end = float(cs.get("endTs") or (c_start * 1000.0 + float(cs.get("duration") or 1) * 60000.0)) / 1000.0
                if c_start >= w_s - 180.0 and c_end <= w_e + 180.0:
                    clim_drop += float(cs.get("socDrop") or 0.0)
                    clim_kwh += float(cs.get("kwh") or 0.0)

            pure_drop = max(0.0, total_drop - clim_drop)
            pure_kwh = round((pure_drop / 100.0) * cap, 2)
            pct_day = round((pure_drop / dur_h) * 24.0, 2)
            kwh_day = round((pure_kwh / dur_h) * 24.0, 2)

            # Strict physical plausibility cap for pure parked standby drain (without climate):
            # max ~0.35 kW average AND max 4.5 %/day (prevents missed trips or sensor glitches from inflating standby)
            if pure_kwh > max(cap * 0.015, dur_h * 0.35) or (pure_drop > 1.0 and pct_day > 4.5):
                continue

            start_dt = dt_util.as_local(dt_util.utc_from_timestamp(w_s))
            end_dt = dt_util.as_local(dt_util.utc_from_timestamp(w_e))
            out.append(
                {
                    "id": f"sb_{int(w_s * 1000)}",
                    "date": start_dt.strftime("%Y-%m-%d"),
                    "time": start_dt.strftime("%H:%M"),
                    "endTime": end_dt.strftime("%H:%M"),
                    "ts": int(w_s * 1000),
                    "endTs": int(w_e * 1000),
                    "durationMin": max(1, round(dur_s / 60.0)),
                    "durationHours": round(dur_h, 2),
                    "socStart": round(start_soc, 1),
                    "socEnd": round(end_soc, 1),
                    "totalSocDrop": round(total_drop, 1),
                    "climateSocDrop": round(clim_drop, 1),
                    "climateKwh": round(clim_kwh, 2),
                    "socDrop": round(pure_drop, 1),
                    "kwh": pure_kwh,
                    "pctPerDay": pct_day,
                    "kwhPerDay": kwh_day,
                }
            )

        return out
