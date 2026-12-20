"""Hybrid smartphone Bluetooth and GPS tracker fallback mixin."""
from __future__ import annotations

from datetime import datetime
import logging
import re
from typing import Any


from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util


from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class PhoneTrackingMixin:
    """Hybrid smartphone Bluetooth and GPS tracker fallback mixin."""

    def _bt_sensor_matches_vehicle(self, bt_eid: str) -> bool:
        """Return True if a smartphone's HA Companion Bluetooth sensor reports an active connection to this vehicle."""
        st = self.hass.states.get(bt_eid)
        if not st:
            return False
        attrs = st.attributes or {}
        blobs: list[str] = []
        for k in ("connected_paired_devices", "connected_not_paired_devices", "connected_devices"):
            val = attrs.get(k)
            if isinstance(val, list):
                blobs.extend(str(x) for x in val if x)
            elif isinstance(val, str) and val.strip():
                blobs.append(val)
        if not blobs:
            return False
        haystack = " ".join(blobs).lower()

        if self.vehicle_bt_match:
            tokens = [t.strip().lower() for t in re.split(r"[,;|]+", self.vehicle_bt_match) if t.strip()]
            return any(tok in haystack for tok in tokens)

        # Auto-derive match tokens from vehicle_name (e.g. "Ford Capri" -> "ford", "capri")
        auto_tokens = [tok for tok in re.split(r"[\s\-_/]+", self.vehicle_name.lower()) if len(tok) >= 3]
        if auto_tokens and any(tok in haystack for tok in auto_tokens):
            return True
        return False

    def _map_bt_sensor_to_phone_tracker(self, bt_eid: str) -> str:
        """Find the phone device_tracker belonging to a given Bluetooth sensor (via HA device registry or slug match)."""
        if not self.phone_trackers:
            return ""
        if len(self.phone_trackers) == 1:
            return self.phone_trackers[0]
        try:
            ent_reg = er.async_get(self.hass)
            bt_entry = ent_reg.async_get(bt_eid) if ent_reg else None
            if bt_entry and bt_entry.device_id:
                for pt_eid in self.phone_trackers:
                    pt_entry = ent_reg.async_get(pt_eid)
                    if pt_entry and pt_entry.device_id == bt_entry.device_id:
                        return pt_eid
        except Exception:
            pass
        # Slug prefix fallback (e.g. sensor.pixel_10_pro_bluetooth_connection -> device_tracker.pixel_10_pro)
        bt_slug = bt_eid.split(".", 1)[-1].lower()
        for pt_eid in self.phone_trackers:
            pt_slug = pt_eid.split(".", 1)[-1].lower()
            if pt_slug and (pt_slug in bt_slug or bt_slug.startswith(pt_slug)):
                return pt_eid
        return self.phone_trackers[0]

    def _get_tracker_gps_sample(self, entity_id: str, max_accuracy_m: float = 65.0) -> dict[str, Any] | None:
        st = self.hass.states.get(entity_id)
        if not st:
            return None
        attrs = st.attributes or {}
        lat = _safe_float(attrs.get("latitude"))
        lon = _safe_float(attrs.get("longitude"))
        if lat is None or lon is None:
            return None
        acc = _safe_float(attrs.get("gps_accuracy"))
        if acc is not None and acc > max_accuracy_m:
            return None
        raw_spd = _safe_float(attrs.get("speed"))
        # HA Companion App device_tracker speed is in m/s -> convert to km/h
        spd_kmh: float | None = None
        if raw_spd is not None and 0.0 <= raw_spd <= 70.0:
            spd_kmh = round(raw_spd * 3.6, 1)
        lu = getattr(st, "last_updated", None)
        ts_s = lu.timestamp() if isinstance(lu, datetime) else dt_util.now().timestamp()
        return {
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "acc": acc,
            "speed_kmh": spd_kmh,
            "ts": ts_s,
        }

    def _detect_active_phone_tracker(self, car_pt: list[float] | None = None) -> tuple[str, str]:
        """Select which configured smartphone is currently driving this car, or ('', '') for Car-GPS fallback."""
        if not self.phone_trackers:
            return ("", "")

        # 1. Highest confidence: Bluetooth / Android Auto sensor explicitly connected to this car
        for bt_eid in self.phone_bt_sensors:
            if self._bt_sensor_matches_vehicle(bt_eid):
                mapped = self._map_bt_sensor_to_phone_tracker(bt_eid)
                if mapped:
                    return (mapped, "bluetooth")

        # 2. Proximity fallback (<= 250 m from car's starting GPS, updated within last 20 min)
        ref_pt = car_pt or self.get_gps_coords()
        if ref_pt:
            now_ts = dt_util.now().timestamp()
            best_eid = ""
            best_dist = 250.0
            for pt_eid in self.phone_trackers:
                sample = self._get_tracker_gps_sample(pt_eid, max_accuracy_m=100.0)
                if not sample:
                    continue
                if (now_ts - float(sample["ts"])) > 20 * 60.0:
                    continue
                d_m = self._haversine_meters(ref_pt[0], ref_pt[1], sample["lat"], sample["lon"])
                if d_m <= best_dist:
                    best_dist = d_m
                    best_eid = pt_eid
            if best_eid:
                return (best_eid, "proximity")

        return ("", "")

    def _on_phone_bt_change(self, bt_eid: str) -> None:
        """Bind or unbind hybrid smartphone tracking dynamically when phone Bluetooth connects during an active trip."""
        if self._active_trip is None:
            return
        if self._bt_sensor_matches_vehicle(bt_eid):
            mapped = self._map_bt_sensor_to_phone_tracker(bt_eid)
            if mapped and self._active_trip.get("phone_tracker") != mapped:
                self._active_trip["phone_tracker"] = mapped
                self._active_trip["phone_match_mode"] = "bluetooth"
                self._on_phone_location_change(mapped)

    def _on_phone_location_change(self, tracker_eid: str) -> None:
        """Record high-frequency smartphone GPS waypoints, instantaneous speeds, distance & road-class buckets."""
        trip = self._active_trip
        if trip is None:
            return

        bound = str(trip.get("phone_tracker") or "")
        if not bound:
            # Late binding if BT connected slightly after ignition ON
            detected, mode = self._detect_active_phone_tracker()
            if detected == tracker_eid and mode == "bluetooth":
                trip["phone_tracker"] = detected
                trip["phone_match_mode"] = mode
                bound = detected
            else:
                return
        if bound != tracker_eid:
            return

        sample = self._get_tracker_gps_sample(tracker_eid, max_accuracy_m=65.0)
        if not sample:
            return

        now_ts = dt_util.now().timestamp()
        lat = float(sample["lat"])
        lon = float(sample["lon"])
        pt = [round(lat, 5), round(lon, 5)]

        phone_track: list[list[float]] = trip.setdefault("phone_track", [])
        phone_samples: list[dict[str, Any]] = trip.setdefault("phone_samples", [])
        last_pt = trip.get("phone_last_pt")
        last_ts = _safe_float(trip.get("phone_last_ts"))
        sample_rec = {"lat": pt[0], "lon": pt[1], "ts": int(round(now_ts)), "acc": sample.get("acc")}

        if last_pt is None:
            phone_track.append(pt)
            phone_samples.append(sample_rec)
            trip["phone_last_pt"] = pt
            trip["phone_last_ts"] = now_ts
            return

        d_m = self._haversine_meters(float(last_pt[0]), float(last_pt[1]), lat, lon)
        if d_m < 8.0:
            # Ignore tiny GPS jitter while stopped at traffic lights
            trip["phone_last_ts"] = now_ts
            return

        dt_s = max(1.0, now_ts - float(last_ts)) if last_ts is not None else 5.0
        calc_spd = (d_m / 1000.0) / (dt_s / 3600.0)
        if calc_spd > 235.0:
            # Reject impossible GPS teleport spikes
            return

        spd_kmh = sample["speed_kmh"] if (sample["speed_kmh"] is not None and sample["speed_kmh"] > 1.0) else calc_spd
        spd_kmh = max(0.0, min(230.0, float(spd_kmh)))
        d_km = d_m / 1000.0

        phone_track.append(pt)
        if len(phone_samples) < 1200:
            phone_samples.append(sample_rec)
        trip["phone_last_pt"] = pt
        trip["phone_last_ts"] = now_ts
        trip["phone_last_speed_kmh"] = round(spd_kmh, 1)
        trip["phone_last_speed_ts"] = now_ts
        trip["phone_gps_km"] = round(float(trip.get("phone_gps_km") or 0.0) + d_km, 4)

        if spd_kmh > float(trip.get("phone_max_speed_kmh") or 0.0) and d_m >= 15.0:
            trip["phone_max_speed_kmh"] = round(spd_kmh, 1)

        rc: dict[str, float] = trip.setdefault("phone_road_km", {"urban": 0.0, "rural": 0.0, "motorway": 0.0})
        if spd_kmh >= 98.0:
            rc["motorway"] = round(float(rc.get("motorway") or 0.0) + d_km, 4)
            trip["kin_mw_km"] = round(float(trip.get("kin_mw_km") or 0.0) + d_km, 4)
            trip["kin_mw_spd_km"] = round(float(trip.get("kin_mw_spd_km") or 0.0) + (spd_kmh * d_km), 3)
            if spd_kmh > 120.0:
                eff_fast_spd = min(200.0, spd_kmh)
                trip["kin_fast120_km"] = round(float(trip.get("kin_fast120_km") or 0.0) + d_km, 4)
                trip["kin_fast120_spd_km"] = round(float(trip.get("kin_fast120_spd_km") or 0.0) + (eff_fast_spd * d_km), 3)
                trip["kin_fast120_v2_km"] = round(float(trip.get("kin_fast120_v2_km") or 0.0) + ((eff_fast_spd / 3.6) ** 2 * d_km), 3)
                trip["kin_fast120_sec"] = round(float(trip.get("kin_fast120_sec") or 0.0) + (d_m / max(1.0, eff_fast_spd / 3.6)), 2)
        elif spd_kmh >= 55.0:
            rc["rural"] = round(float(rc.get("rural") or 0.0) + d_km, 4)
        else:
            rc["urban"] = round(float(rc.get("urban") or 0.0) + d_km, 4)

        # Online driving-style kinematics (smoothness + harsh acceleration/braking events)
        prev_kin_spd = _safe_float(trip.get("kin_prev_spd"))
        prev_kin_ts = _safe_float(trip.get("kin_prev_ts"))
        if prev_kin_spd is not None and prev_kin_ts is not None:
            dt_kin = now_ts - prev_kin_ts
            if 1.0 <= dt_kin <= 15.0:
                dv_ms = (spd_kmh - prev_kin_spd) / 3.6
                accel = dv_ms / dt_kin
                trip["kin_accel_n"] = int(trip.get("kin_accel_n") or 0) + 1
                if accel > 2.2:
                    trip["kin_harsh_acc"] = int(trip.get("kin_harsh_acc") or 0) + 1
                elif accel < -2.2:
                    trip["kin_harsh_brk"] = int(trip.get("kin_harsh_brk") or 0) + 1
                if spd_kmh >= 45.0 and prev_kin_spd >= 45.0:
                    trip["kin_flow_n"] = int(trip.get("kin_flow_n") or 0) + 1
                    trip["kin_flow_dv"] = round(float(trip.get("kin_flow_dv") or 0.0) + abs(spd_kmh - prev_kin_spd), 2)
        trip["kin_prev_spd"] = round(spd_kmh, 1)
        trip["kin_prev_ts"] = now_ts

        # Feed fine-grained GPS progress into Sub-SoC & trip profile nodes every ~400 m
        last_node_km = float(trip.get("phone_last_node_km") or 0.0)
        cur_gps_km = float(trip["phone_gps_km"])
        if cur_gps_km - last_node_km >= 0.40:
            trip["phone_last_node_km"] = cur_gps_km
            start_sub_km = _safe_float(trip.get("start_sub_km")) or float(trip.get("start_km") or 0.0)
            virt_km = round(start_sub_km + cur_gps_km, 3)
            self._update_sub_soc_from_odometer(virt_km, now_ts)
            cur_soc = self.get_sub_soc()
            if cur_soc is not None:
                nodes: list[dict[str, float]] = trip.setdefault("nodes", [])
                if not nodes or virt_km > nodes[-1]["km"] + 0.15:
                    nodes.append({"ts": now_ts, "km": virt_km, "soc": round(cur_soc, 2)})
