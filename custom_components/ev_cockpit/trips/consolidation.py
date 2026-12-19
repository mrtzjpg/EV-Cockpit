"""Automatic charge-stop and manual multi-trip/charge consolidation mixin."""
from __future__ import annotations

from datetime import datetime
import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    DEFAULT_VEHICLE_WEIGHT_KG,
    CALC_ENGINE_VERSION,
    VERSION,
)
from ..logic.trip_consolidation import (
    build_consolidated_charge,
    build_consolidated_trip,
    charge_id_str,
    find_charges_in_window,
    should_auto_merge_trip_pair,
    trip_end_ts_sec,
    trip_id_str,
)

from ..util import _parse_iso_to_dt, _safe_float

_LOGGER = logging.getLogger(__name__)


class TripConsolidationMixin:
    """Automatic charge-stop and manual multi-trip/charge consolidation mixin."""

    # ------------------------------------------------------------------
    # Long-Distance Trip Consolidation (Auto on Charge Stop & Manual Merge)
    # ------------------------------------------------------------------
    @staticmethod
    def _trip_id_str(trip: dict[str, Any]) -> str:
        return trip_id_str(trip)

    @staticmethod
    def _trip_end_ts_sec(trip: dict[str, Any]) -> float:
        return trip_end_ts_sec(trip)

    def _find_charges_in_window(
        self,
        win_start_s: float,
        win_end_s: float,
        ref_pt: list[float] | None = None,
    ) -> list[dict[str, Any]]:
        return find_charges_in_window(self.storage.charges, win_start_s, win_end_s)

    def _build_consolidated_trip(
        self,
        raw_trips: list[dict[str, Any]],
        auto_merged: bool = False,
    ) -> dict[str, Any] | None:
        return build_consolidated_trip(
            raw_trips,
            self.storage.charges,
            auto_merged=auto_merged,
            vehicle_weight_kg=float(self.vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG),
            calc_engine_version=CALC_ENGINE_VERSION,
            data_version=VERSION,
            format_hhmm=lambda ts_s: datetime.fromtimestamp(ts_s, tz=dt_util.DEFAULT_TIME_ZONE).strftime("%H:%M"),
            compute_elevation_metrics=self._compute_elevation_metrics,
            aggregate_leg_weather=self._aggregate_leg_weather_onto_parent,
            lang=str(getattr(self.hass.config, "language", "de") or "de"),
            is_imperial=self.is_imperial_distance,
        )

    def _should_auto_merge_pair(self, prev_trip: dict[str, Any], next_trip: dict[str, Any]) -> bool:
        """Option A: Automatically link two sequential legs when a charging session took place during the stop."""
        return should_auto_merge_trip_pair(prev_trip, next_trip, self.storage.charges)

    async def _try_auto_merge_with_previous_trip(self, new_trip: dict[str, Any]) -> bool:
        ordered = sorted(self.storage.trips, key=lambda x: float(x.get("ts") or 0))
        new_id = self._trip_id_str(new_trip)
        idx = next((i for i, t in enumerate(ordered) if self._trip_id_str(t) == new_id), -1)
        if idx <= 0:
            return False
        prev_trip = ordered[idx - 1]
        if not self._should_auto_merge_pair(prev_trip, new_trip):
            return False
        merged = self._build_consolidated_trip([prev_trip, new_trip], auto_merged=True)
        if not merged:
            return False
        return await self.storage.async_merge_trips(
            [self._trip_id_str(prev_trip), new_id],
            merged,
        )

    async def _auto_merge_stored_charge_trips(self) -> int:
        merged_count = 0
        changed = True
        while changed:
            changed = False
            ordered = sorted(self.storage.trips, key=lambda x: float(x.get("ts") or 0))
            for i in range(len(ordered) - 1):
                if self._should_auto_merge_pair(ordered[i], ordered[i + 1]):
                    merged = self._build_consolidated_trip([ordered[i], ordered[i + 1]], auto_merged=True)
                    if merged:
                        ok = await self.storage.async_merge_trips(
                            [self._trip_id_str(ordered[i]), self._trip_id_str(ordered[i + 1])],
                            merged,
                        )
                        if ok:
                            merged_count += 1
                            changed = True
                            break
        return merged_count

    async def async_merge_trips_by_ids(self, trip_ids: list[str]) -> dict[str, Any] | None:
        id_set = {str(x) for x in trip_ids if str(x)}
        selected = [t for t in self.storage.trips if self._trip_id_str(t) in id_set]
        if len(selected) < 2:
            return None
        merged = self._build_consolidated_trip(selected, auto_merged=False)
        if not merged:
            return None
        ok = await self.storage.async_merge_trips([self._trip_id_str(t) for t in selected], merged)
        if not ok:
            return None
        await self.async_recompute_cost_ledger()
        self.schedule_trip_name_refresh(force=False)
        return merged

    async def async_unmerge_trip_by_id(self, trip_id: str) -> bool:
        tid = str(trip_id)
        target = next((t for t in self.storage.trips if self._trip_id_str(t) == tid), None)
        if not target or not isinstance(target.get("legs"), list) or len(target["legs"]) < 2:
            return False
        restored: list[dict[str, Any]] = []
        for leg in target["legs"]:
            leg_copy = dict(leg)
            leg_copy["noAutoMerge"] = True
            leg_copy["roadClassBreakdown"] = self._estimate_road_class_breakdown(leg_copy)
            restored.append(leg_copy)
        ok = await self.storage.async_unmerge_trip(tid, restored)
        if ok:
            await self.async_recompute_cost_ledger()
        return ok

    @staticmethod
    def _charge_id_str(charge: dict[str, Any]) -> str:
        return charge_id_str(charge)

    def _build_consolidated_charge(self, raw_charges: list[dict[str, Any]]) -> dict[str, Any] | None:
        """Merge multiple charging sessions into one combined session with continuous curve & pause markers."""
        return build_consolidated_charge(
            raw_charges,
            calc_engine_version=CALC_ENGINE_VERSION,
            data_version=VERSION,
            parse_iso_ts_ms=lambda s: int(dt.timestamp() * 1000) if (dt := _parse_iso_to_dt(s)) else 0,
            is_placeholder_place=self._is_placeholder_place,
            format_hhmm=lambda ts_ms: dt_util.as_local(dt_util.utc_from_timestamp(ts_ms / 1000.0)).strftime("%H:%M"),
        )

    async def async_merge_charges_by_ids(
        self,
        charge_ids: list[str],
        fallback_charges: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        stored = self.storage.charges
        used_indices: set[int] = set()
        selected: list[dict[str, Any]] = []

        def _find_stored_idx_by_id(cid: str) -> int | None:
            if not cid:
                return None
            for idx, c in enumerate(stored):
                if idx in used_indices:
                    continue
                if (
                    self._charge_id_str(c) == cid
                    or str(c.get("id") or "") == cid
                    or (c.get("ts") is not None and str(int(c["ts"])) == cid)
                ):
                    return idx
            return None

        def _find_stored_idx_by_meta(fb: dict[str, Any]) -> int | None:
            fb_date = str(fb.get("date") or "")[:10]
            fb_time = str(fb.get("time") or "")[:5]
            fb_kwh = _safe_float(fb.get("kwh"))
            fb_ts = _safe_float(fb.get("ts"))
            for idx, c in enumerate(stored):
                if idx in used_indices:
                    continue
                if fb_ts and c.get("ts") and abs(float(c["ts"]) - fb_ts) <= 90_000:
                    if fb_kwh is None or abs(float(c.get("kwh") or 0.0) - fb_kwh) < 0.35:
                        return idx
                if fb_date and str(c.get("date") or "")[:10] == fb_date:
                    c_time = str(c.get("time") or "")[:5]
                    if (not fb_time or not c_time or c_time == fb_time) and fb_kwh is not None:
                        if abs(float(c.get("kwh") or 0.0) - fb_kwh) < 0.35:
                            return idx
            return None

        # 1. Match requested IDs against persisted charges
        matched_cid_set: set[str] = set()
        for raw_cid in charge_ids:
            cid = str(raw_cid or "").strip()
            if not cid:
                continue
            hit = _find_stored_idx_by_id(cid)
            if hit is not None:
                used_indices.add(hit)
                selected.append(stored[hit])
                matched_cid_set.add(cid)

        # 2. Match remaining selections via fallback metadata (legacy IDs / timestamps / HA-history sessions)
        if isinstance(fallback_charges, list):
            for fb in fallback_charges:
                if not isinstance(fb, dict):
                    continue
                fb_cid = str(fb.get("id") or fb.get("ts") or "").strip()
                if fb_cid and fb_cid in matched_cid_set:
                    continue
                hit = _find_stored_idx_by_id(fb_cid) if fb_cid else None
                if hit is None:
                    hit = _find_stored_idx_by_meta(fb)
                if hit is not None:
                    used_indices.add(hit)
                    selected.append(stored[hit])
                    if fb_cid:
                        matched_cid_set.add(fb_cid)
                else:
                    # Include HA-history-only charge so user can merge and persist it into storage
                    clean_fb = dict(fb)
                    if not clean_fb.get("ts") and clean_fb.get("date"):
                        dt_fb = _parse_iso_to_dt(f"{clean_fb['date']}T{clean_fb.get('time') or '12:00'}:00")
                        if dt_fb:
                            clean_fb["ts"] = int(dt_fb.timestamp() * 1000)
                    if not clean_fb.get("id") and clean_fb.get("ts"):
                        clean_fb["id"] = str(int(clean_fb["ts"]))
                    if float(clean_fb.get("kwh") or 0.0) > 0.0 or clean_fb.get("ts"):
                        selected.append(clean_fb)
                        if fb_cid:
                            matched_cid_set.add(fb_cid)

        if len(selected) < 2:
            return None
        merged = self._build_consolidated_charge(selected)
        if not merged:
            return None
        ok = await self.storage.async_merge_charges(
            [self._charge_id_str(c) for c in selected],
            merged,
            remove_indices=sorted(used_indices),
        )
        if not ok:
            return None
        await self.async_recompute_cost_ledger()
        return merged

    async def async_unmerge_charge_by_id(self, charge_id: str) -> bool:
        cid = str(charge_id)
        target = next((c for c in self.storage.charges if self._charge_id_str(c) == cid), None)
        if not target or not isinstance(target.get("subSessions"), list) or len(target["subSessions"]) < 2:
            return False
        restored = [dict(sub) for sub in target["subSessions"] if isinstance(sub, dict)]
        if len(restored) < 2:
            return False
        ok = await self.storage.async_unmerge_charge(cid, restored)
        if ok:
            await self.async_recompute_cost_ledger()
        return ok
