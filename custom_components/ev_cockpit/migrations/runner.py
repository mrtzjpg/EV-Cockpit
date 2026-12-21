"""Retroactive history migration runner mixin."""
from __future__ import annotations

from datetime import datetime
import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    KM_PER_MILE,
    SENSOR_CHARGING,
    SENSOR_CLIMATE,
    SENSOR_CLIMATE_STATUS,
    SENSOR_IGNITION,
    SENSOR_LOCATION,
    SENSOR_ODOMETER,
    SENSOR_SOC,
    CALC_ENGINE_VERSION,
    DATA_SCHEMA_VERSION,
    VERSION,
)

from ..logic.climate_scheduler import (
    compute_overlapping_climate_drain,
    merge_extracted_climate_sessions,
)
from ..logic.late_trip import (
    recover_phone_trace_for_trip_window,
    trip_needs_phone_track_recovery,
    trips_are_duplicate_or_overlapping,
)
from ..util import _parse_iso_to_dt, _safe_float

_LOGGER = logging.getLogger(__name__)


class MigrationRunnerMixin:
    """Retroactive history migration runner mixin."""

    async def async_run_migrations(
        self,
        force: bool = False,
        history_days: int = 10,
        recorder_states: dict[str, list[Any]] | None = None,
    ) -> dict[str, Any]:
        """Retroactively upgrade stored trips, charges, and settings across version updates."""
        if not force and not self._needs_migration():
            return {"skipped": True, "upgraded_trips": 0, "backfilled_trips": 0, "upgraded_charges": 0}

        states_map = recorder_states if recorder_states is not None else await self._fetch_recorder_history(history_days)
        soc_eid = self.sensors.get(SENSOR_SOC, "")
        odo_eid = self.sensors.get(SENSOR_ODOMETER, "")
        ign_eid = self.sensors.get(SENSOR_IGNITION, "")
        loc_eid = self.sensors.get(SENSOR_LOCATION, "")

        odo_unit = ""
        if odo_eid:
            st_odo = self.hass.states.get(odo_eid)
            if st_odo:
                odo_unit = str(st_odo.attributes.get("unit_of_measurement", "")).strip().lower()
        odo_factor = KM_PER_MILE if odo_unit in ("mi", "mile", "miles") else 1.0

        def _state_ts(st: Any) -> float | None:
            dt_obj = getattr(st, "last_changed", None) or getattr(st, "last_updated", None)
            if isinstance(dt_obj, datetime):
                return dt_obj.timestamp()
            if isinstance(st, dict):
                raw_ts = st.get("ts")
                if raw_ts is not None:
                    return float(raw_ts)
                parsed = _parse_iso_to_dt(st.get("last_changed") or st.get("last_updated"))
                return parsed.timestamp() if parsed else None
            return None

        def _state_val(st: Any) -> str:
            return str(st.get("state", "")) if isinstance(st, dict) else str(getattr(st, "state", ""))

        def _state_attrs(st: Any) -> dict[str, Any]:
            return dict(st.get("attributes") or {}) if isinstance(st, dict) else dict(getattr(st, "attributes", None) or {})

        soc_pts: list[dict[str, float]] = []
        for st in states_map.get(soc_eid, []) or []:
            val = _safe_float(_state_val(st))
            ts = _state_ts(st)
            if val is not None and ts is not None:
                soc_pts.append({"ts": ts, "val": val})
        soc_pts.sort(key=lambda x: x["ts"])

        odo_pts: list[dict[str, float]] = []
        for st in states_map.get(odo_eid, []) or []:
            val = _safe_float(_state_val(st))
            ts = _state_ts(st)
            if val is not None and val > 0 and ts is not None:
                odo_pts.append({"ts": ts, "val": val * odo_factor})
        odo_pts.sort(key=lambda x: x["ts"])

        ign_pts: list[dict[str, Any]] = []
        for st in states_map.get(ign_eid, []) or []:
            ts = _state_ts(st)
            s_val = _state_val(st).strip()
            if ts is not None and s_val:
                ign_pts.append({"ts": ts, "state": s_val})
        ign_pts.sort(key=lambda x: x["ts"])

        loc_pts: list[dict[str, Any]] = []
        for st in states_map.get(loc_eid, []) or []:
            ts = _state_ts(st)
            attrs = _state_attrs(st)
            lat = _safe_float(attrs.get("latitude"))
            lon = _safe_float(attrs.get("longitude"))
            if ts is not None and lat is not None and lon is not None:
                loc_pts.append({"ts": ts, "lat": lat, "lon": lon})
        loc_pts.sort(key=lambda x: x["ts"])

        phone_pts_map: dict[str, list[dict[str, Any]]] = {}
        for peid in (self.phone_trackers or ()):
            p_list: list[dict[str, Any]] = []
            for st in states_map.get(peid, []) or []:
                ts = _state_ts(st)
                attrs = _state_attrs(st)
                lat = _safe_float(attrs.get("latitude"))
                lon = _safe_float(attrs.get("longitude"))
                if ts is not None and lat is not None and lon is not None:
                    p_list.append({"ts": ts, "lat": lat, "lon": lon, "acc": _safe_float(attrs.get("gps_accuracy"))})
            if p_list:
                p_list.sort(key=lambda x: x["ts"])
                phone_pts_map[peid] = p_list

        learned_cons = self._get_learned_consumption_kwh_per_100km()
        sub_series = self._build_historical_sub_soc_series(odo_pts, soc_pts, learned_cons)
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))

        ha_min_ts = odo_pts[0]["ts"] - 3600.0 if odo_pts else 0.0
        ha_max_ts = odo_pts[-1]["ts"] + 3600.0 if odo_pts else 0.0
        has_ha = len(odo_pts) >= 2 and len(sub_series) >= 2

        upgraded_trips = 0
        backfilled_trips = 0
        recovered_tracks = 0
        upgraded_charges = 0

        last_cap = _safe_float(self.storage.settings.get("last_battery_capacity_kwh")) or 0.0
        capacity_changed = last_cap > 0 and abs(last_cap - cap) > 0.05
        calc_engine_upgraded = int(self.storage.settings.get("calc_engine_version") or 0) < CALC_ENGINE_VERSION

        # 1. Retroactively upgrade ALL stored trips (Recorder window + persisted rawNodes + formula updates)
        for t in self.storage.trips:
            changed = False
            ts_ms = int(t.get("ts") or 0)
            if ts_ms <= 0 and t.get("date"):
                dt_parsed = _parse_iso_to_dt(f"{t['date']}T{t.get('time') or '12:00'}:00")
                if dt_parsed:
                    ts_ms = int(dt_parsed.timestamp() * 1000)
                    t["ts"] = ts_ms
                    changed = True
            if not t.get("id") and ts_ms > 0:
                t["id"] = str(ts_ms)
                changed = True

            km = float(t.get("km") or 0.0)
            dur_min = max(1, int(t.get("duration") or max(2, round(km * 1.2))))
            t_start_s = ts_ms / 1000.0 if ts_ms > 0 else 0.0
            t_end_s = t_start_s + dur_min * 60.0

            is_external_calibrated = (
                str(t.get("source") or "") in ("google_timeline", "manual_reconstructed")
                or (
                    bool(t.get("subSocApplied"))
                    and float(t.get("consumption") or 0.0) > 0.0
                    and float(t.get("kwh") or 0.0) > 0.0
                    and str(t.get("date") or "") < "2026-11-19"
                )
            )
            is_manual_cons = bool(t.get("consumptionManual"))
            needs_calc_refresh = (
                force
                or capacity_changed
                or calc_engine_upgraded
                or int(t.get("calcVersion") or 0) < CALC_ENGINE_VERSION
                or not t.get("subSocApplied")
                or (not t.get("profile") and not is_external_calibrated)
            )

            upgraded_from_recorder = False
            if (
                has_ha
                and not is_manual_cons
                and not is_external_calibrated
                and needs_calc_refresh
                and ha_min_ts <= t_start_s <= ha_max_ts
                and km >= 0.5
            ):
                s0 = self._lookup_sub_soc(sub_series, t_start_s, "before")
                s1 = self._lookup_sub_soc(sub_series, t_end_s, "end")
                old_s0 = _safe_float(t.get("socStart"))
                old_s1 = _safe_float(t.get("socEnd"))

                plausible = True
                if s0 is not None and old_s0 is not None:
                    # Allow upward correction up to 4.5% when old_s0 missed pre-ignition parked SoC
                    if (s0 - old_s0) > 4.5 or (old_s0 - s0) > 2.0:
                        plausible = False
                if s1 is not None and old_s1 is not None and abs(s1 - old_s1) > 2.0:
                    plausible = False

                if plausible and s0 is not None and s1 is not None:
                    t["socStart"] = round(s0, 1)
                    t["socEnd"] = round(s1, 1)
                    if s0 > s1:
                        cand_kwh = ((s0 - s1) / 100.0) * cap
                        raw_cons = (cand_kwh / km) * 100.0
                        if 6.0 <= raw_cons <= 55.0:
                            t["kwh"] = round(cand_kwh, 2)
                            t["consumption"] = round(raw_cons, 1)
                    km_start_hint = _safe_float(t.get("startKm"))
                    nodes = self._build_nodes_for_window(
                        odo_pts, sub_series, t_start_s, t_end_s, km_start_hint, s0, total_km=km, soc_end=s1
                    )
                    prof = self._build_trip_profile_from_nodes(
                        nodes,
                        t_start_s,
                        nodes[0]["km"] if nodes else 0.0,
                        s0,
                        total_km=km,
                        end_ts=t_end_s,
                        end_soc=s1,
                        trip_cons=float(t.get("consumption") or 0.0),
                        elevation_profile=t.get("elevationProfile") if isinstance(t.get("elevationProfile"), list) else None,
                    )
                    if len(prof) >= 2:
                        t["profile"] = prof
                    if nodes:
                        t["startKm"] = round(float(nodes[0]["km"]), 2)
                        t["endKm"] = round(float(nodes[-1]["km"]), 2)

                    # Persist compact rawNodes from Recorder (ALWAYS starting with true pre-ignition parked SoC & odo!)
                    win_raw: list[list[float]] = []
                    pre_soc_val = None
                    for sp in soc_pts:
                        if sp["ts"] <= t_start_s:
                            pre_soc_val = sp["val"]
                        else:
                            break
                    pre_odo_val = nodes[0]["km"] if nodes else _safe_float(t.get("startKm"))
                    if pre_soc_val is not None and pre_odo_val is not None and pre_odo_val > 0:
                        win_raw.append([int(round(t_start_s)), round(float(pre_odo_val), 3), round(float(pre_soc_val), 2)])
                        t["socStartRaw"] = round(float(pre_soc_val), 2)
                    for op in odo_pts:
                        if t_start_s < op["ts"] <= t_end_s + 240.0:
                            raw_s_val = None
                            for sp in soc_pts:
                                if sp["ts"] <= op["ts"]:
                                    raw_s_val = sp["val"]
                                else:
                                    break
                            if raw_s_val is not None:
                                if not win_raw or op["val"] > win_raw[-1][1] + 0.05 or abs(raw_s_val - win_raw[-1][2]) >= 0.05:
                                    win_raw.append([int(round(op["ts"])), round(op["val"], 3), round(raw_s_val, 2)])
                    if len(win_raw) >= 2:
                        t["rawNodes"] = win_raw[:180]
                    t["subSocApplied"] = True
                    upgraded_from_recorder = True
                    changed = True

            # Trips outside Recorder window: retroactively replay persisted rawNodes or recalculate from SoC delta!
            if not upgraded_from_recorder and not is_manual_cons and needs_calc_refresh and km >= 0.5:
                if not is_external_calibrated and isinstance(t.get("rawNodes"), list) and len(t["rawNodes"]) >= 2:
                    if self._recalculate_trip_from_raw_nodes(t, learned_cons):
                        changed = True
                elif not is_external_calibrated:
                    s0_s = _safe_float(t.get("socStart"))
                    s1_s = _safe_float(t.get("socEnd"))
                    if s0_s is not None and s1_s is not None and s0_s > s1_s:
                        cand_kwh = ((s0_s - s1_s) / 100.0) * cap
                        raw_cons = (cand_kwh / km) * 100.0
                        if 6.0 <= raw_cons <= 55.0:
                            new_kwh = round(cand_kwh, 2)
                            new_cons = round(raw_cons, 1)
                            if abs(float(t.get("kwh") or 0.0) - new_kwh) >= 0.01 or abs(float(t.get("consumption") or 0.0) - new_cons) >= 0.1:
                                t["kwh"] = new_kwh
                                t["consumption"] = new_cons
                                changed = True

            # Fallback for any trip still missing valid consumption/energy
            if km >= 0.5 and (float(t.get("consumption") or 0.0) <= 0.0 or float(t.get("kwh") or 0.0) <= 0.0):
                t["consumption"] = round(learned_cons, 1)
                t["kwh"] = round((km * t["consumption"]) / 100.0, 2)
                changed = True

            if (
                not upgraded_from_recorder
                and needs_calc_refresh
                and km >= 0.5
                and isinstance(t.get("elevationProfile"), list)
                and len(t["elevationProfile"]) >= 2
            ):
                new_elev = self._compute_elevation_metrics(
                    t["elevationProfile"],
                    km,
                    _safe_float(t.get("consumption")),
                    vehicle_weight_kg=self.vehicle_weight_kg,
                    avg_speed_kmh=_safe_float(t.get("avgSpeedKmh")),
                )
                if new_elev:
                    t.update(new_elev)
                    changed = True
                if not (isinstance(t.get("rawNodes"), list) and len(t["rawNodes"]) >= 2):
                    if self._recompute_trip_profile_with_elevation(t):
                        changed = True

            if km >= 0.5 and dur_min > 0:
                calc_spd = round(km / (dur_min / 60.0), 1)
                if 1.0 <= calc_spd <= 250.0 and float(t.get("avgSpeedKmh") or 0.0) != calc_spd:
                    t["avgSpeedKmh"] = calc_spd
                    changed = True
            if km >= 0.5 and (force or int(t.get("calcVersion") or 0) < CALC_ENGINE_VERSION or not isinstance(t.get("roadClassBreakdown"), dict)):
                rc_bd = self._estimate_road_class_breakdown(t)
                if t.get("roadClassBreakdown") != rc_bd:
                    t["roadClassBreakdown"] = rc_bd
                    changed = True

            if (
                phone_pts_map
                and km >= 0.8
                and ha_min_ts <= t_start_s <= ha_max_ts
                and trip_needs_phone_track_recovery(t)
            ):
                best_rec: dict[str, Any] | None = None
                for p_pts in phone_pts_map.values():
                    cand = recover_phone_trace_for_trip_window(p_pts, t_start_s, t_end_s, km)
                    if cand and (best_rec is None or abs(cand["distance_km"] - km) < abs(best_rec["distance_km"] - km)):
                        best_rec = cand
                if best_rec is not None:
                    match_res = None
                    if self.osrm_map_matching and len(best_rec["samples"]) >= 4:
                        match_res = await self._async_map_match_track_osrm(best_rec["samples"], best_rec["distance_km"], km)
                    rec_track = self._simplify_track_dp(
                        match_res["track"] if match_res else best_rec["track"],
                        max_points=300,
                        max_segment_m=950.0,
                    )
                    if len(rec_track) >= 2:
                        t["track"] = rec_track
                        t["gpsSource"] = "phone_hybrid"
                        t["mapMatched"] = bool(match_res)
                        if match_res:
                            if match_res.get("road_segments"):
                                t["roadSegments"] = match_res["road_segments"]
                            rb = match_res.get("road_breakdown")
                            if isinstance(rb, dict):
                                rb_tot = sum(float(v or 0.0) for v in rb.values())
                                if rb_tot > 0.1:
                                    sc_rb = km / rb_tot
                                    t["roadClassBreakdown"] = {
                                        "urban": round(float(rb.get("urban") or 0.0) * sc_rb, 2),
                                        "rural": round(float(rb.get("rural") or 0.0) * sc_rb, 2),
                                        "motorway": round(float(rb.get("motorway") or 0.0) * sc_rb, 2),
                                    }
                        if not t.get("elevationProfile"):
                            elev_rec = await self._async_fetch_elevation_profile(
                                rec_track,
                                km,
                                _safe_float(t.get("consumption")) or learned_cons,
                                avg_speed_kmh=_safe_float(t.get("avgSpeedKmh")),
                            )
                            if elev_rec:
                                t.update(elev_rec)
                        if not t.get("nameManual"):
                            t["from"] = ""
                            t["to"] = f"Fahrt ({km:.1f} km)"
                            t.pop("namingVersion", None)
                        recovered_tracks += 1
                        changed = True

            if int(t.get("calcVersion") or 0) != CALC_ENGINE_VERSION:
                t["calcVersion"] = CALC_ENGINE_VERSION
                changed = True
            if str(t.get("dataVersion") or "") != VERSION:
                t["dataVersion"] = VERSION
                changed = True

            if changed:
                upgraded_trips += 1

        # 2. Backfill missing trips from Recorder history (with tight dedup so outbound/return aren't merged)
        if has_ha:
            hist_trips = self._extract_history_trips_for_backfill(odo_pts, loc_pts, ign_pts, sub_series, learned_cons)
            for ht in hist_trips:
                dup = any(trips_are_duplicate_or_overlapping(ht, jt) for jt in self.storage.trips)
                if not dup:
                    self.storage.data["trips"].append(ht)
                    backfilled_trips += 1
            if backfilled_trips > 0:
                self.storage.data["trips"].sort(key=lambda x: x.get("ts", 0), reverse=True)
                self.storage.data["trips"] = self.storage.data["trips"][:2000]

        # 3. Retroactively recalculate & normalize ALL stored charges (never overwriting costManual)
        for ch in self.storage.charges:
            c_changed = False
            ts_ms = int(ch.get("ts") or 0)
            if ts_ms <= 0 and ch.get("date"):
                dt_parsed = _parse_iso_to_dt(f"{ch['date']}T{ch.get('time') or '12:00'}:00")
                if dt_parsed:
                    ts_ms = int(dt_parsed.timestamp() * 1000)
                    ch["ts"] = ts_ms
                    c_changed = True
            if not ch.get("id") and ts_ms > 0:
                ch["id"] = str(ts_ms)
                c_changed = True

            ch_kwh = float(ch.get("kwh") or 0.0)
            ch_dur = float(ch.get("duration") or 0.0)
            if ch_kwh <= 0.0:
                s0_c = _safe_float(ch.get("socStart"))
                s1_c = _safe_float(ch.get("socEnd"))
                if s0_c is not None and s1_c is not None and s1_c > s0_c:
                    ch_kwh = round(((s1_c - s0_c) / 100.0) * cap, 2)
                    ch["kwh"] = ch_kwh
                    c_changed = True

            if ch_kwh > 0.0 and ch_dur > 0.0 and float(ch.get("avgKw") or 0.0) <= 0.0:
                ch["avgKw"] = round(ch_kwh / (ch_dur / 60.0), 1)
                c_changed = True
            if float(ch.get("peakKw") or 0.0) < float(ch.get("avgKw") or 0.0):
                ch["peakKw"] = ch.get("avgKw")
                c_changed = True

            if not ch.get("costManual") and ch_kwh > 0.0:
                if ch.get("tariffSource") == "dynamic_home" and ch.get("avgTariff") is not None:
                    new_c = round(ch_kwh * float(ch["avgTariff"]), 2)
                    if ch.get("cost") is None or abs(float(ch.get("cost") or 0.0) - new_c) >= 0.01:
                        ch["cost"] = new_c
                        c_changed = True
                elif ch.get("cost") is None:
                    ch["cost"] = round(ch_kwh * self.avg_price_per_kwh, 2)
                    c_changed = True

            if int(ch.get("calcVersion") or 0) != CALC_ENGINE_VERSION:
                ch["calcVersion"] = CALC_ENGINE_VERSION
                c_changed = True
            if str(ch.get("dataVersion") or "") != VERSION:
                ch["dataVersion"] = VERSION
                c_changed = True
            if c_changed:
                upgraded_charges += 1

        # 4. Retroactively recalculate V2X session savings (if not manual)
        upgraded_v2x = 0
        tot_chg_kwh = sum(float(c.get("kwh") or 0.0) for c in self.storage.charges)
        tot_chg_cost = sum(float(c.get("cost") or 0.0) for c in self.storage.charges)
        cur_avg_price = (tot_chg_cost / tot_chg_kwh) if tot_chg_kwh > 0 else self.avg_price_per_kwh
        grid_p = self.get_home_tariff_price() if self.has_home_tariff_config else None
        ref_grid_p = grid_p if (grid_p is not None and grid_p > 0) else 0.32
        for vs in self.storage.v2x_sessions:
            v_changed = False
            v_kwh = float(vs.get("kwh") or 0.0)
            if not vs.get("costManual") and v_kwh > 0.0 and (force or calc_engine_upgraded or int(vs.get("calcVersion") or 0) < CALC_ENGINE_VERSION):
                new_sav = round(v_kwh * max(0.0, ref_grid_p - cur_avg_price), 2)
                if vs.get("savings") != new_sav:
                    vs["savings"] = new_sav
                    v_changed = True
            if int(vs.get("calcVersion") or 0) != CALC_ENGINE_VERSION:
                vs["calcVersion"] = CALC_ENGINE_VERSION
                v_changed = True
            if v_changed:
                upgraded_v2x += 1

        # 5. Sync persistent live Sub-SoC estimate from the latest historical point (never bump upward while parked)
        if sub_series:
            latest = sub_series[-1]
            raw_now = self.get_sensor_float(SENSOR_SOC)
            if raw_now is None or abs(latest["val"] - raw_now) <= 1.5:
                prev_est = _safe_float(self.storage.settings.get("sub_soc_est"))
                prev_raw_s = _safe_float(self.storage.settings.get("sub_soc_last_raw"))
                cand_val = round(latest["val"], 3)
                if (
                    not self.is_charging()
                    and raw_now is not None
                    and prev_est is not None
                    and prev_raw_s is not None
                    and abs(raw_now - prev_raw_s) < 0.5
                    and raw_now <= prev_est <= raw_now + 0.99
                ):
                    cand_val = min(prev_est, cand_val)
                self.storage.settings["sub_soc_est"] = round(cand_val, 3)
                if raw_now is not None:
                    self.storage.settings["sub_soc_last_raw"] = raw_now
                self.storage.settings["sub_soc_last_soc_ts"] = latest["ts"]

        # 5b. Backfill & upgrade recent stationary climate/preconditioning sessions from Recorder history
        clim_status_eid = self.sensors.get(SENSOR_CLIMATE_STATUS, "")
        clim_eid = self.sensors.get(SENSOR_CLIMATE, "")
        chg_eid_hist = self.sensors.get(SENSOR_CHARGING, "")
        backfilled_climate = 0
        upgraded_climate = 0
        if (clim_status_eid or clim_eid) and soc_pts:
            def _collect_clim_pts(eid: str) -> list[dict[str, Any]]:
                pts: list[dict[str, Any]] = []
                if not eid:
                    return pts
                for st in states_map.get(eid, []) or []:
                    ts = _state_ts(st)
                    s_val = _state_val(st).strip()
                    if ts is not None and s_val:
                        pts.append({"ts": ts, "state": s_val, "attrs": _state_attrs(st)})
                pts.sort(key=lambda x: x["ts"])
                return pts

            chg_pts: list[dict[str, Any]] = []
            for st in states_map.get(chg_eid_hist, []) or []:
                ts = _state_ts(st)
                s_val = _state_val(st).strip()
                if ts is not None and s_val:
                    chg_pts.append({"ts": ts, "state": s_val})
            chg_pts.sort(key=lambda x: x["ts"])

            primary_clim = (
                self._extract_climate_sessions_from_history(
                    _collect_clim_pts(clim_status_eid), soc_pts, odo_pts, chg_pts, ign_pts=ign_pts
                )
                if clim_status_eid
                else []
            )
            secondary_clim = (
                self._extract_climate_sessions_from_history(
                    _collect_clim_pts(clim_eid), soc_pts, odo_pts, chg_pts, ign_pts=ign_pts
                )
                if clim_eid and clim_eid != clim_status_eid
                else []
            )
            hist_clim = merge_extracted_climate_sessions(primary_clim, secondary_clim)
            for hc in hist_clim:
                h_ts = int(hc.get("ts") or 0)
                matched_idx = next(
                    (
                        idx
                        for idx, ex in enumerate(self.storage.climate_sessions)
                        if abs(int(ex.get("ts") or 0) - h_ts) <= 5 * 60000
                    ),
                    None,
                )
                if matched_idx is None:
                    self.storage.data["climate_sessions"].append(hc)
                    backfilled_climate += 1
                else:
                    ex = self.storage.data["climate_sessions"][matched_idx]
                    if not hc.get("estimated") and (
                        ex.get("estimated")
                        or float(hc.get("socDrop") or 0.0) > float(ex.get("socDrop") or 0.0) + 0.1
                    ):
                        self.storage.data["climate_sessions"][matched_idx] = hc
                        upgraded_climate += 1
            if backfilled_climate > 0 or upgraded_climate > 0:
                self.storage.data["climate_sessions"].sort(key=lambda x: x.get("ts", 0), reverse=True)
                self.storage.data["climate_sessions"] = self.storage.data["climate_sessions"][:500]

        # 5c. Rebuild/backfill stationary idle/standby drain sessions cleanly (excluding trips, ignition, charging & climate)
        backfilled_standby = 0
        if calc_engine_upgraded or force:
            # Drop previously overcounted standby sessions (from < v0.8.7 where trips leaked into parked intervals)
            self.storage.data["standby_sessions"] = []
            # Also drop outdated range_map_cache (< v2 HERE calibration)
            rm_cache = self.storage.settings.get("range_map_cache")
            if not isinstance(rm_cache, dict) or int(rm_cache.get("v") or 0) < 2:
                self.storage.settings["range_map_cache"] = {}
        if len(soc_pts) >= 2:
            chg_pts_sb: list[dict[str, Any]] = []
            for st in states_map.get(chg_eid_hist, []) or []:
                ts = _state_ts(st)
                s_val = _state_val(st).strip()
                if ts is not None and s_val:
                    chg_pts_sb.append({"ts": ts, "state": s_val})
            chg_pts_sb.sort(key=lambda x: x["ts"])

            hist_sb = self._extract_standby_sessions_from_history(
                soc_pts,
                odo_pts,
                chg_pts_sb,
                self.storage.climate_sessions,
                ign_pts=ign_pts,
                trips=self.storage.trips,
                charges=self.storage.charges,
            )
            for hsb in hist_sb:
                h_ts = int(hsb.get("ts") or 0)
                dup = any(abs(int(ex.get("ts") or 0) - h_ts) <= 30 * 60000 for ex in self.storage.standby_sessions)
                if not dup:
                    self.storage.data["standby_sessions"].append(hsb)
                    backfilled_standby += 1
            if backfilled_standby > 0 or calc_engine_upgraded or force:
                self.storage.data["standby_sessions"].sort(key=lambda x: x.get("ts", 0), reverse=True)
                self.storage.data["standby_sessions"] = self.storage.data["standby_sessions"][:500]
            # Re-anchor active_standby start time if car has been parked since before HA restart
            if self._active_standby is not None and not self.is_charging() and not self.is_ignition_on() and self._active_trip is None:
                inferred = self._infer_last_park_start()
                if inferred is not None and inferred[0] < float(self._active_standby.get("start_ts") or 0.0) - 600.0:
                    inf_ts, inf_soc = inferred
                    inf_dt = dt_util.as_local(dt_util.utc_from_timestamp(inf_ts))
                    self._active_standby["start_ts"] = inf_ts
                    self._active_standby["date"] = inf_dt.strftime("%Y-%m-%d")
                    self._active_standby["time"] = inf_dt.strftime("%H:%M")
                    if inf_soc is not None:
                        self._active_standby["start_soc"] = inf_soc
                c_drop, c_kwh = compute_overlapping_climate_drain(
                    self.storage.climate_sessions,
                    float(self._active_standby.get("start_ts") or 0.0),
                    dt_util.now().timestamp(),
                )
                self._active_standby["climate_soc_drop"] = c_drop
                self._active_standby["climate_kwh"] = c_kwh
                self.storage.settings["active_standby"] = dict(self._active_standby)

        # 5d. Repair any stored trips whose start SoC missed the pre-ignition parked value
        repaired_soc_trips = self._repair_stored_trip_soc_continuity()
        if repaired_soc_trips:
            upgraded_trips += repaired_soc_trips
            _LOGGER.info("EV Cockpit (%s): repaired start-SoC continuity on %d stored trip(s)", self.vehicle_name, repaired_soc_trips)

        # 6. Auto-consolidate sequential long-distance legs separated by a charging stop (Option A)
        auto_merged_trips = await self._auto_merge_stored_charge_trips()
        if auto_merged_trips:
            upgraded_trips += auto_merged_trips
        self._recompute_cost_ledger()

        self.storage.settings["migrated_version"] = VERSION
        self.storage.settings["data_schema_version"] = DATA_SCHEMA_VERSION
        self.storage.settings["calc_engine_version"] = CALC_ENGINE_VERSION
        self.storage.settings["last_battery_capacity_kwh"] = round(cap, 2)
        await self.storage.async_save()
        if recovered_tracks > 0:
            self.schedule_trip_name_refresh(force=False, startup_delay_sec=2.0)
        self.notify_listeners()

        return {
            "skipped": False,
            "upgraded_trips": upgraded_trips,
            "backfilled_trips": backfilled_trips,
            "recovered_tracks": recovered_tracks,
            "upgraded_charges": upgraded_charges,
            "upgraded_v2x": upgraded_v2x,
            "backfilled_climate": backfilled_climate,
            "upgraded_climate": upgraded_climate,
            "backfilled_standby": backfilled_standby,
            "calc_engine_version": CALC_ENGINE_VERSION,
        }
