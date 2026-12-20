"""Retroactive trip energy and SoC continuity repair mixin."""
from __future__ import annotations

import logging
from typing import Any



from ..const import (
    CALC_ENGINE_VERSION,
    CHARGE_NAMING_VERSION,
    DATA_SCHEMA_VERSION,
    TRIP_NAMING_VERSION,
    VERSION,
)

from ..logic.sub_soc import estimate_edge_to_edge_consumption
from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class TripRepairMixin:
    """Retroactive trip energy and SoC continuity repair mixin."""

    # ------------------------------------------------------------------
    # Automatic Retroactive Update & History Migration Engine
    # ------------------------------------------------------------------
    def _needs_naming_refresh(self) -> bool:
        s = self.storage.settings
        if int(s.get("trip_naming_version") or 0) < TRIP_NAMING_VERSION:
            return True
        if int(s.get("charge_naming_version") or 0) < CHARGE_NAMING_VERSION:
            return True
        if self._has_unnamed_trips():
            return True
        return any(
            not c.get("locationManual") and self._is_placeholder_place(c.get("location"))
            for c in self.storage.charges
        )

    def _needs_migration(self) -> bool:
        s = self.storage.settings
        if str(s.get("migrated_version") or "") != VERSION:
            return True
        if int(s.get("data_schema_version") or 0) < DATA_SCHEMA_VERSION:
            return True
        if int(s.get("calc_engine_version") or 0) < CALC_ENGINE_VERSION:
            return True
        last_cap = _safe_float(s.get("last_battery_capacity_kwh")) or 0.0
        if last_cap > 0 and abs(last_cap - float(self.battery_capacity_kwh or 77.0)) > 0.05:
            return True
        for t in self.storage.trips:
            if (
                not t.get("subSocApplied")
                or not t.get("dataVersion")
                or int(t.get("calcVersion") or 0) < CALC_ENGINE_VERSION
            ):
                return True
        for ch in self.storage.charges:
            if int(ch.get("calcVersion") or 0) < CALC_ENGINE_VERSION or not ch.get("dataVersion"):
                return True
        return False

    def _recalculate_single_trip_energy_from_soc(self, trip: dict[str, Any]) -> bool:
        """Recalculate kWh, consumption, elevAdjustedCons, and profile for one trip from its socStart/socEnd."""
        km = float(trip.get("km") or 0.0)
        s0 = _safe_float(trip.get("socStart"))
        s1 = _safe_float(trip.get("socEnd"))
        if km < 0.4 or s0 is None or s1 is None or s0 <= s1:
            return False
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        cand_kwh = ((s0 - s1) / 100.0) * cap
        raw_cons = (cand_kwh / km) * 100.0
        if not (5.5 <= raw_cons <= 60.0):
            return False
        trip["kwh"] = round(cand_kwh, 2)
        trip["consumption"] = round(raw_cons, 1)
        elev_d100 = _safe_float(trip.get("elevDeltaKwh100"))
        if elev_d100 is not None:
            trip["elevAdjustedCons"] = round(max(6.0, min(55.0, trip["consumption"] - elev_d100)), 1)
        # Re-anchor profile to new socStart/socEnd and consumption
        start_ts = float(trip.get("ts") or 0) / 1000.0
        dur_min = max(1.0, float(trip.get("driveDuration") or trip.get("duration") or max(2.0, km * 1.2)))
        end_ts = start_ts + dur_min * 60.0
        start_km = _safe_float(trip.get("startKm")) or 0.0
        old_prof = trip.get("profile") if isinstance(trip.get("profile"), list) else []
        nodes: list[dict[str, float]] = [{"ts": start_ts, "km": start_km, "soc": s0}]
        if len(old_prof) >= 2:
            for sp in old_prof[1:]:
                if not isinstance(sp, dict):
                    continue
                mk = _safe_float(sp.get("kmMark"))
                if mk is None or mk <= 0.05 or mk >= km - 0.10:
                    continue
                sp_ts = (_safe_float(sp.get("ts")) or 0.0) / 1000.0
                if sp_ts <= nodes[-1]["ts"] or sp_ts >= end_ts:
                    sp_ts = start_ts + (min(km, mk) / max(0.1, km)) * (end_ts - start_ts)
                sp_soc = s0 - (min(km, mk) / max(0.1, km)) * (s0 - s1)
                nodes.append({"ts": sp_ts, "km": start_km + mk, "soc": round(sp_soc, 2)})
        nodes.append({"ts": max(end_ts, nodes[-1]["ts"] + 30.0), "km": start_km + km, "soc": s1})
        if start_ts > 0:
            new_prof = self._build_trip_profile_from_nodes(
                nodes,
                start_ts,
                start_km,
                s0,
                total_km=km,
                end_ts=end_ts,
                end_soc=s1,
                trip_cons=trip["consumption"],
                elevation_profile=trip.get("elevationProfile") if isinstance(trip.get("elevationProfile"), list) else None,
            )
            if len(new_prof) >= 2:
                trip["profile"] = new_prof
        return True

    def _recalculate_trip_from_raw_nodes(
        self,
        trip: dict[str, Any],
        learned_cons: float,
    ) -> bool:
        """Replay the current Sub-SoC & consumption calculation engine over persisted rawNodes (safe against truncated starts)."""
        if trip.get("socManual") or trip.get("socStartRepaired"):
            return self._recalculate_single_trip_energy_from_soc(trip)
        raw_nodes = trip.get("rawNodes")
        if not isinstance(raw_nodes, list) or len(raw_nodes) < 2:
            return False
        odo_pts: list[dict[str, float]] = []
        soc_pts: list[dict[str, float]] = []
        for item in raw_nodes:
            if isinstance(item, (list, tuple)) and len(item) >= 3:
                ts_v = _safe_float(item[0])
                km_v = _safe_float(item[1])
                sc_v = _safe_float(item[2])
            elif isinstance(item, dict):
                ts_v = _safe_float(item.get("ts"))
                km_v = _safe_float(item.get("km"))
                sc_v = _safe_float(item.get("soc"))
            else:
                continue
            if ts_v is not None and km_v is not None and km_v > 0:
                odo_pts.append({"ts": ts_v, "val": km_v})
            if ts_v is not None and sc_v is not None:
                soc_pts.append({"ts": ts_v, "val": sc_v})
        if len(odo_pts) < 2 or len(soc_pts) < 2:
            return False
        odo_pts.sort(key=lambda x: x["ts"])
        soc_pts.sort(key=lambda x: x["ts"])

        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        km = float(trip.get("km") or 0.0)
        if km < 0.5:
            km = round(max(0.0, odo_pts[-1]["val"] - odo_pts[0]["val"]), 1)
        if km < 0.5:
            return False

        trip_start_s = float(trip.get("ts") or 0) / 1000.0
        dur_min = max(1.0, float(trip.get("driveDuration") or trip.get("duration") or max(2.0, km * 1.2)))
        trip_end_s = (trip_start_s + dur_min * 60.0) if trip_start_s > 0 else odo_pts[-1]["ts"]
        start_km_stored = _safe_float(trip.get("startKm"))

        # Guard against truncated rawNodes (e.g. old Recorder migration that omitted the pre-ignition start anchor!)
        raw_span_km = max(0.0, odo_pts[-1]["val"] - odo_pts[0]["val"])
        starts_late = bool(
            (trip_start_s > 0 and (odo_pts[0]["ts"] - trip_start_s) > 120.0)
            or (start_km_stored is not None and (odo_pts[0]["val"] - start_km_stored) > 1.5)
            or (km >= 5.0 and raw_span_km < km * 0.85)
        )
        if starts_late:
            anchor_ts = trip_start_s if trip_start_s > 0 else (odo_pts[0]["ts"] - 60.0)
            anchor_km = start_km_stored if start_km_stored is not None else max(0.0, odo_pts[-1]["val"] - km)
            cand_s0s = [
                v for v in (
                    _safe_float(trip.get("socStartRaw")),
                    _safe_float(trip.get("socStart")),
                    soc_pts[0]["val"],
                )
                if v is not None
            ]
            anchor_soc = max(cand_s0s) if cand_s0s else soc_pts[0]["val"]
            if anchor_ts < odo_pts[0]["ts"] - 5.0:
                odo_pts.insert(0, {"ts": anchor_ts, "val": anchor_km})
            if anchor_ts < soc_pts[0]["ts"] - 5.0:
                soc_pts.insert(0, {"ts": anchor_ts, "val": anchor_soc})

        sub_series = self._build_historical_sub_soc_series(odo_pts, soc_pts, learned_cons)
        if len(sub_series) < 2:
            return False

        t_start_s = trip_start_s if (trip_start_s > 0 and trip_start_s <= odo_pts[0]["ts"] + 120.0) else odo_pts[0]["ts"]
        t_end_s = max(trip_end_s, odo_pts[-1]["ts"])
        s0 = self._lookup_sub_soc(sub_series, max(t_start_s, odo_pts[0]["ts"]), "before")
        s1 = self._lookup_sub_soc(sub_series, t_end_s, "end")
        if s0 is None or s1 is None:
            return False

        # Never pull socStart downward if a higher stored socStartRaw was captured before ignition ON
        prev_s0_raw = _safe_float(trip.get("socStartRaw"))
        if prev_s0_raw is not None and prev_s0_raw > s0 + 0.4:
            s0 = prev_s0_raw

        trip["socStart"] = round(s0, 1)
        trip["socEnd"] = round(s1, 1)
        if s0 > s1:
            cand_kwh = ((s0 - s1) / 100.0) * cap
            raw_cons = (cand_kwh / km) * 100.0
            if 6.0 <= raw_cons <= 55.0:
                trip["kwh"] = round(cand_kwh, 2)
                trip["consumption"] = round(raw_cons, 1)
            else:
                trip["consumption"] = round(learned_cons, 1)
                trip["kwh"] = round((km * trip["consumption"]) / 100.0, 2)
        else:
            trip["consumption"] = round(learned_cons, 1)
            trip["kwh"] = round((km * trip["consumption"]) / 100.0, 2)

        if not self.storage.settings.get("sub_soc_has_native_decimals"):
            e2e = estimate_edge_to_edge_consumption(raw_nodes, km, cap)
            if e2e is not None:
                trip["consumption"], trip["kwh"] = e2e

        elev_d100 = _safe_float(trip.get("elevDeltaKwh100"))
        if elev_d100 is not None and float(trip.get("consumption") or 0.0) > 0.0:
            trip["elevAdjustedCons"] = round(max(6.0, min(55.0, float(trip["consumption"]) - elev_d100)), 1)

        base_km_use = start_km_stored if start_km_stored is not None else odo_pts[0]["val"]
        nodes = self._build_nodes_for_window(
            odo_pts, sub_series, t_start_s, t_end_s, base_km_use, s0, total_km=km, soc_end=s1
        )
        prof = self._build_trip_profile_from_nodes(
            nodes, t_start_s, base_km_use, s0,
            total_km=km, end_ts=t_end_s, end_soc=s1, trip_cons=float(trip.get("consumption") or 0.0),
            elevation_profile=trip.get("elevationProfile") if isinstance(trip.get("elevationProfile"), list) else None,
        )
        if len(prof) >= 2:
            trip["profile"] = prof
        trip["subSocApplied"] = True
        return True

    def _repair_stored_trip_soc_continuity(self) -> int:
        """Repair trips whose socStart missed the pre-ignition parked SoC by checking continuity with the previous trip/charge.

        Only triggers when NO charge occurred in between, odometer (or GPS) confirms no unrecorded driving,
        park duration is reasonable (<= 72 h), stationary climate drain is subtracted, and the resulting
        consumption is physically plausible and clearly fixes an artificially low/truncated start SoC.
        """
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        events: list[tuple[float, int, str, dict[str, Any]]] = []
        for ch in self.storage.charges:
            c_ts = float(ch.get("ts") or 0) / 1000.0
            if c_ts > 0:
                events.append((c_ts, 0, "charge", ch))
        for t in self.storage.trips:
            legs = t.get("legs")
            if isinstance(legs, list) and len(legs) >= 2:
                for lg in legs:
                    if isinstance(lg, dict) and float(lg.get("ts") or 0) > 0:
                        events.append((float(lg["ts"]) / 1000.0, 1, "leg", lg))
            else:
                t_ts = float(t.get("ts") or 0) / 1000.0
                if t_ts > 0:
                    events.append((t_ts, 1, "trip", t))
        events.sort(key=lambda x: (x[0], x[1]))

        repaired = 0
        prev_end_ts: float | None = None
        prev_end_soc: float | None = None
        prev_end_km: float | None = None
        prev_end_pt: list[float] | None = None

        for ev_ts, _, kind, obj in events:
            if kind == "charge":
                c_end_s = self._charge_end_ts_ms(obj) / 1000.0
                s_end = _safe_float(obj.get("socEnd"))
                if s_end is not None:
                    prev_end_ts = max(ev_ts, c_end_s)
                    prev_end_soc = s_end
                    c_odo = _safe_float(obj.get("odometer"))
                    prev_end_km = c_odo if (c_odo is not None and c_odo > 0) else None
                    if _safe_float(obj.get("lat")) is not None and _safe_float(obj.get("lon")) is not None:
                        prev_end_pt = [float(obj["lat"]), float(obj["lon"])]
                continue

            km = max(0.0, float(obj.get("km") or 0.0))
            t_start_s = ev_ts
            t_end_s = self._trip_end_ts_sec(obj)
            s0 = _safe_float(obj.get("socStart"))
            s1 = _safe_float(obj.get("socEnd"))
            t_start_km = _safe_float(obj.get("startKm"))
            t_end_km = _safe_float(obj.get("endKm"))
            trk = obj.get("track") if isinstance(obj.get("track"), list) else []
            t_start_pt = trk[0] if (len(trk) >= 1 and isinstance(trk[0], (list, tuple)) and len(trk[0]) >= 2) else None
            t_end_pt = trk[-1] if (len(trk) >= 2 and isinstance(trk[-1], (list, tuple)) and len(trk[-1]) >= 2) else t_start_pt

            if (
                prev_end_ts is not None
                and prev_end_soc is not None
                and s0 is not None
                and s1 is not None
                and km >= 4.0
                and not obj.get("socManual")
                and not obj.get("consumptionManual")
            ):
                gap_h = (t_start_s - prev_end_ts) / 3600.0
                if -0.1 <= gap_h <= 336.0:
                    # Verify no unrecorded driving occurred between previous event and this trip
                    odo_ok = (
                        t_start_km is not None
                        and prev_end_km is not None
                        and abs(t_start_km - prev_end_km) <= 2.5
                    )
                    gps_ok = (
                        t_start_pt is not None
                        and prev_end_pt is not None
                        and self._haversine_meters(
                            float(prev_end_pt[0]), float(prev_end_pt[1]),
                            float(t_start_pt[0]), float(t_start_pt[1]),
                        ) <= 800.0
                    )
                    if odo_ok or ((t_start_km is None or prev_end_km is None) and gps_ok):
                        # Subtract any stationary non-grid climate sessions inside [prev_end_ts, t_start_s]
                        clim_drop = 0.0
                        for cs in self.storage.climate_sessions:
                            if cs.get("gridPowered"):
                                continue
                            c_s = float(cs.get("ts") or 0) / 1000.0
                            if prev_end_ts - 120.0 <= c_s <= t_start_s + 60.0:
                                clim_drop += max(0.0, float(cs.get("socDrop") or 0.0))

                        expected_s0 = max(s1, round(prev_end_soc - clim_drop, 1))
                        drop_gap = expected_s0 - s0
                        # Realistic EV standby drain (~0.35%/day, capped at 0.9%) instead of 2%/day
                        allowed_standby = min(0.9, max(0.0, gap_h) * 0.015)

                        # Check if rawNodes missed trip start or consumption is suspiciously low
                        rn = obj.get("rawNodes") if isinstance(obj.get("rawNodes"), list) else []
                        rn_late = bool(
                            len(rn) >= 2
                            and isinstance(rn[0], (list, tuple))
                            and len(rn[0]) >= 3
                            and (
                                (float(rn[0][0]) - t_start_s) > 120.0
                                or (t_start_km is not None and (float(rn[0][1]) - t_start_km) > 1.5)
                            )
                        )
                        cur_cons = float(obj.get("consumption") or 0.0)
                        cand_kwh = ((expected_s0 - s1) / 100.0) * cap
                        new_cons = (cand_kwh / km) * 100.0 if km > 0 else 0.0

                        if (
                            drop_gap >= max(0.8, allowed_standby)
                            and expected_s0 > s1
                            and 8.5 <= new_cons <= 42.0
                            and (cur_cons < 15.8 or rn_late or drop_gap >= 1.5)
                        ):
                            if "socStartOrig" not in obj:
                                obj["socStartOrig"] = s0
                            obj["socStart"] = expected_s0
                            obj["socStartRaw"] = round(expected_s0)
                            obj["socStartRepaired"] = True
                            self._recalculate_single_trip_energy_from_soc(obj)
                            s0 = expected_s0
                            repaired += 1

            # Update previous-event anchor for the next chronological trip
            if s1 is not None:
                prev_end_ts = t_end_s
                prev_end_soc = s1
                if t_end_km is not None and t_end_km > 0:
                    prev_end_km = t_end_km
                elif t_start_km is not None and km > 0:
                    prev_end_km = round(t_start_km + km, 2)
                if t_end_pt is not None:
                    prev_end_pt = [float(t_end_pt[0]), float(t_end_pt[1])]

        # Propagate repaired legs back onto parent merged trips
        if repaired > 0:
            for t in self.storage.trips:
                legs = t.get("legs")
                if isinstance(legs, list) and len(legs) >= 2:
                    t["socStart"] = legs[0].get("socStart")
                    t["socEnd"] = legs[-1].get("socEnd")
                    tot_kwh = round(sum(max(0.0, float(lg.get("kwh") or 0.0)) for lg in legs if isinstance(lg, dict)), 2)
                    tot_km = max(0.1, float(t.get("km") or 0.0))
                    if tot_kwh > 0:
                        t["kwh"] = tot_kwh
                        t["consumption"] = round((tot_kwh / tot_km) * 100.0, 1)
                        ed100 = _safe_float(t.get("elevDeltaKwh100"))
                        if ed100 is not None:
                            t["elevAdjustedCons"] = round(max(6.0, min(55.0, t["consumption"] - ed100)), 1)
        return repaired
