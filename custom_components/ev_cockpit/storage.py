"""Persistent JSON storage for EV Cockpit trips, charging sessions, and helper settings."""
from __future__ import annotations

import secrets
from typing import Any
import uuid

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_VERSION
from .logic.charging_math import compute_measured_loss_pct

MAX_TRIPS = 2000
MAX_CHARGES = 1000
MAX_V2X_SESSIONS = 1000
MAX_CLIMATE_SESSIONS = 500
MAX_STANDBY_SESSIONS = 500

DEFAULT_SETTINGS: dict[str, Any] = {
    "camping_mode": False,
    "camping_interval": 15,
    "camping_min_soc": 20,
    "camping_duration_hours": 0,
    "camping_end_ts": 0.0,
    "climate_run_until_ts": 0.0,
    "climate_timer_active": False,
    "climate_timer_time": "06:30:00",
    "climate_timer_temp": 21.0,
    "climate_timer_defrost": False,
    "climate_timer_seat": "off",
    "evening_prompt_enabled": False,
    "evening_prompt_time": "20:30:00",
    "abrp_enabled": False,
    "charge_timer_active": False,
    "charge_timer_time": "07:00:00",
    "charge_plan_min_soc": 0,
    "charge_plan_repeat": "once",
    "charge_plan_pause_mode": "auto",
    "charge_plan_public_idle_limit_h": 4.0,
    "charge_plan_pre_full_alert_min": 15,
    "charge_plan_ac_efficiency": 0.90,
    "charge_plan_auto_reduce_ac": False,
    "charge_plan_sync_climate": False,
    "charge_planner_log": [],
    "ha_charge_limit_active": False,
    "ha_charge_limit": 80,
    "last_charge_kw": 11.0,
    "last_ac_charge_kw": 11.0,
    "abos": [],
    "cycle_baseline": 0.0,
    "cycle_baseline_energy_kwh": 0.0,
    "cycle_baseline_updated_at": "",
    "cons_baseline_km": 0.0,
    "cons_baseline_kwh_100": 0.0,
    "cons_baseline_ref_km": 0.0,
    "cons_baseline_ref_kwh": 0.0,
    "cons_baseline_updated_at": "",
    "cons_baseline_cal_factor": 1.0,
    "sub_soc_est": None,
    "sub_soc_last_raw": None,
    "sub_soc_last_soc_ts": 0.0,
    "sub_soc_last_km": None,
    "sub_soc_last_km_ts": 0.0,
    "sub_soc_has_native_decimals": False,
    "last_parked_soc_raw": None,
    "last_parked_soc_sub": None,
    "last_parked_odo": None,
    "last_parked_ts": 0.0,
    "sub_odo_km": None,
    "sub_odo_last_raw": None,
    "sub_odo_has_native_decimals": False,
    "migrated_version": "",
    "data_schema_version": 0,
    "calc_engine_version": 0,
    "trip_naming_version": 0,
    "charge_naming_version": 0,
    "last_battery_capacity_kwh": 0.0,
    "geo_cache": {},
    "cpo_cache": {},
    "tag_colors": {},
    "active_trip": None,
    "active_charge": None,
    "active_climate": None,
    "active_standby": None,
    "runtime_timers": {},
    "cfg_synced_abrp_enabled": None,
    "cfg_synced_evening_enabled": None,
    "cfg_synced_evening_time": None,
    "last_charge_log_key": "",
    "fuel_price_cache": {},
    "dc_base_avg_kw": None,
    "here_usage": {"ym": "", "count": 0},
    "range_map_cache": {},
    "winter_tires": False,
    "tire_change_log": [],
    "weather_gps_cache": {},
    "weather_hist_cache": {},
    "friend_sender_id": "",
    "friend_webhook_id": "",
    "friends": [],
    "friend_last_sync_at": "",
}


class EvCockpitStorage:
    """Manages persistent JSON storage under .storage/ev_cockpit.<entry_id>."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass,
            STORAGE_VERSION,
            f"{DOMAIN}.{entry_id}",
        )
        self.data: dict[str, Any] = {
            "charges": [],
            "trips": [],
            "v2x_sessions": [],
            "climate_sessions": [],
            "standby_sessions": [],
            "settings": dict(DEFAULT_SETTINGS),
        }

    async def async_load(self) -> dict[str, Any]:
        """Load data from disk or initialize empty structure and persist it."""
        stored = await self._store.async_load()
        if isinstance(stored, dict):
            self.data["charges"] = list(stored.get("charges", []))
            self.data["trips"] = list(stored.get("trips", []))
            self.data["v2x_sessions"] = list(stored.get("v2x_sessions", []))
            self.data["climate_sessions"] = list(stored.get("climate_sessions", []))
            self.data["standby_sessions"] = list(stored.get("standby_sessions", []))
            merged_settings = dict(DEFAULT_SETTINGS)
            if isinstance(stored.get("settings"), dict):
                merged_settings.update(stored["settings"])
            self.data["settings"] = merged_settings
        else:
            await self.async_save()
        return self.data

    async def async_save(self) -> None:
        """Persist current data to disk."""
        await self._store.async_save(self.data)

    @property
    def charges(self) -> list[dict[str, Any]]:
        return self.data["charges"]

    @property
    def trips(self) -> list[dict[str, Any]]:
        return self.data["trips"]

    @property
    def v2x_sessions(self) -> list[dict[str, Any]]:
        return self.data["v2x_sessions"]

    @property
    def climate_sessions(self) -> list[dict[str, Any]]:
        return self.data["climate_sessions"]

    @property
    def standby_sessions(self) -> list[dict[str, Any]]:
        return self.data["standby_sessions"]

    @property
    def settings(self) -> dict[str, Any]:
        return self.data["settings"]

    async def async_set_setting(self, key: str, value: Any) -> None:
        self.data["settings"][key] = value
        await self.async_save()

    async def async_add_charge(self, charge: dict[str, Any]) -> None:
        cid = str(charge.get("id") or charge.get("ts") or "")
        if cid:
            self.data["charges"] = [c for c in self.data["charges"] if str(c.get("id") or "") != cid]
        self.data["charges"].insert(0, charge)
        self.data["charges"].sort(key=lambda c: c.get("ts", 0), reverse=True)
        self.data["charges"] = self.data["charges"][:MAX_CHARGES]
        await self.async_save()

    async def async_add_trip(self, trip: dict[str, Any]) -> None:
        tid = str(trip.get("id") or trip.get("ts") or "")
        if tid:
            self.data["trips"] = [t for t in self.data["trips"] if str(t.get("id") or "") != tid]
        self.data["trips"].insert(0, trip)
        self.data["trips"].sort(key=lambda t: t.get("ts", 0), reverse=True)
        self.data["trips"] = self.data["trips"][:MAX_TRIPS]
        await self.async_save()

    async def async_update_charge(
        self,
        charge_id: str,
        cost: float | None = None,
        gross_kwh: float | None = None,
        location: str | None = None,
        green_power: bool | None = None,
        tags: list[str] | None = None,
        excluded_tags: list[str] | None = None,
    ) -> bool:
        for item in self.data["charges"]:
            if str(item.get("id") or item.get("ts") or "") == str(charge_id):
                if gross_kwh is not None:
                    clean_gross = round(float(gross_kwh), 2)
                    if clean_gross > 0.0:
                        if item.get("netKwh") is None and item.get("kwh") is not None:
                            item["netKwh"] = round(float(item.get("kwh") or 0.0), 2)
                        item["kwh"] = clean_gross
                        item["grossKwhManual"] = True
                        item["kwhEstimatedLoss"] = False
                        loss_pct = compute_measured_loss_pct(
                            clean_gross, float(item.get("netKwh") or 0.0)
                        )
                        if loss_pct is not None:
                            item["chargingLossPct"] = loss_pct
                        else:
                            item.pop("chargingLossPct", None)
                if cost is not None:
                    item["cost"] = round(float(cost), 2)
                    item["costManual"] = True
                if location is not None:
                    clean_loc = str(location).strip()[:120]
                    if clean_loc:
                        item["location"] = clean_loc
                        item["locationManual"] = True
                if green_power is not None:
                    item["greenPower"] = bool(green_power)
                    item["greenPowerManual"] = True
                if tags is not None:
                    clean_tags: list[str] = []
                    seen: set[str] = set()
                    for raw_t in tags:
                        t_str = str(raw_t or "").strip()[:48]
                        if t_str and t_str.lower() not in seen:
                            seen.add(t_str.lower())
                            clean_tags.append(t_str)
                    item["tags"] = clean_tags
                if excluded_tags is not None:
                    clean_ex: list[str] = []
                    seen_ex: set[str] = set()
                    for raw_ex in excluded_tags:
                        ex_str = str(raw_ex or "").strip()[:48]
                        if ex_str and ex_str.lower() not in seen_ex:
                            seen_ex.add(ex_str.lower())
                            clean_ex.append(ex_str)
                    item["excludedTags"] = clean_ex
                await self.async_save()
                return True
        return False


    async def async_update_charge_by_match(
        self,
        date: str,
        time: str,
        kwh: float,
        cost: float,
    ) -> bool:
        for item in self.data["charges"]:
            if (
                str(item.get("date") or "") == str(date)
                and str(item.get("time") or "") == str(time)
                and abs(float(item.get("kwh") or 0.0) - float(kwh)) < 0.25
            ):
                item["cost"] = round(float(cost), 2)
                item["costManual"] = True
                await self.async_save()
                return True
        return False


    def total_charged_kwh(self) -> float:
        return round(sum(float(c.get("kwh") or 0.0) for c in self.data.get("charges", [])), 3)

    def total_trip_energy_totals(self) -> tuple[float, float]:
        e_km = 0.0
        e_kwh = 0.0
        for t in self.data.get("trips", []):
            km = float(t.get("km") or 0.0)
            kwh = float(t.get("kwh") or 0.0)
            if km > 0.0 and kwh > 0.0:
                e_km += km
                e_kwh += kwh
        return round(e_km, 3), round(e_kwh, 3)

    async def async_set_consumption_baseline(
        self,
        km: float,
        kwh_per_100km: float,
        current_trip_km: float | None = None,
        current_trip_kwh: float | None = None,
    ) -> dict[str, Any]:
        from datetime import datetime, timezone
        clean_km = max(0.0, round(float(km), 2))
        clean_cons = max(0.0, round(float(kwh_per_100km), 3))
        if clean_km <= 0.0 or clean_cons <= 0.0:
            self.data["settings"]["cons_baseline_km"] = 0.0
            self.data["settings"]["cons_baseline_kwh_100"] = 0.0
            self.data["settings"]["cons_baseline_ref_km"] = 0.0
            self.data["settings"]["cons_baseline_ref_kwh"] = 0.0
            self.data["settings"]["cons_baseline_cal_factor"] = 1.0
            self.data["settings"]["cons_baseline_updated_at"] = ""
            await self.async_save()
            return {
                "km": 0.0,
                "kwh_100": 0.0,
                "ref_km": 0.0,
                "ref_kwh": 0.0,
                "cal_factor": 1.0,
                "updated_at": "",
            }

        cur_km, cur_kwh = self.total_trip_energy_totals()
        ref_km = float(current_trip_km) if current_trip_km is not None else cur_km
        ref_kwh = float(current_trip_kwh) if current_trip_kwh is not None else cur_kwh

        # Derive global calibration factor from matching recent recorded trips vs onboard computer
        win_km = 0.0
        win_kwh = 0.0
        for t in self.data.get("trips", []):
            t_km = float(t.get("km") or 0.0)
            t_kwh = float(t.get("kwh") or 0.0)
            if t_km > 0.0 and t_kwh > 0.0:
                win_km += t_km
                win_kwh += t_kwh
                if win_km >= clean_km * 0.95:
                    break
        cal_factor = 1.0
        if win_km >= 30.0 and win_kwh > 0.5:
            meas_cons = (win_kwh / win_km) * 100.0
            if 6.0 <= meas_cons <= 55.0:
                cal_factor = round(max(0.85, min(1.15, clean_cons / meas_cons)), 4)

        now_iso = datetime.now(timezone.utc).isoformat()
        self.data["settings"]["cons_baseline_km"] = clean_km
        self.data["settings"]["cons_baseline_kwh_100"] = clean_cons
        self.data["settings"]["cons_baseline_ref_km"] = round(max(0.0, ref_km), 3)
        self.data["settings"]["cons_baseline_ref_kwh"] = round(max(0.0, ref_kwh), 3)
        self.data["settings"]["cons_baseline_cal_factor"] = cal_factor
        self.data["settings"]["cons_baseline_updated_at"] = now_iso
        await self.async_save()
        return {
            "km": clean_km,
            "kwh_100": clean_cons,
            "ref_km": self.data["settings"]["cons_baseline_ref_km"],
            "ref_kwh": self.data["settings"]["cons_baseline_ref_kwh"],
            "cal_factor": cal_factor,
            "updated_at": now_iso,
        }

    async def async_set_cycle_baseline(self, cycles: float, current_charged_kwh: float | None = None) -> dict[str, Any]:
        from datetime import datetime, timezone
        clean_cycles = max(0.0, round(float(cycles), 2))
        ref_kwh = float(current_charged_kwh) if current_charged_kwh is not None else self.total_charged_kwh()
        now_iso = datetime.now(timezone.utc).isoformat()
        self.data["settings"]["cycle_baseline"] = clean_cycles
        self.data["settings"]["cycle_baseline_energy_kwh"] = round(max(0.0, ref_kwh), 3)
        self.data["settings"]["cycle_baseline_updated_at"] = now_iso
        await self.async_save()
        return {
            "cycle_baseline": clean_cycles,
            "cycle_baseline_energy_kwh": self.data["settings"]["cycle_baseline_energy_kwh"],
            "cycle_baseline_updated_at": now_iso,
        }

    async def async_add_v2x_session(self, session: dict[str, Any]) -> None:
        sid = str(session.get("id") or session.get("ts") or "")
        if sid:
            self.data["v2x_sessions"] = [
                s for s in self.data["v2x_sessions"] if str(s.get("id") or s.get("ts") or "") != sid
            ]
        self.data["v2x_sessions"].insert(0, session)
        self.data["v2x_sessions"].sort(key=lambda s: s.get("ts", 0), reverse=True)
        self.data["v2x_sessions"] = self.data["v2x_sessions"][:MAX_V2X_SESSIONS]
        await self.async_save()

    async def async_add_climate_session(self, session: dict[str, Any]) -> None:
        sid = str(session.get("id") or session.get("ts") or "")
        if sid:
            self.data["climate_sessions"] = [
                s for s in self.data["climate_sessions"] if str(s.get("id") or s.get("ts") or "") != sid
            ]
        self.data["climate_sessions"].insert(0, session)
        self.data["climate_sessions"].sort(key=lambda s: s.get("ts", 0), reverse=True)
        self.data["climate_sessions"] = self.data["climate_sessions"][:MAX_CLIMATE_SESSIONS]
        await self.async_save()

    async def async_add_standby_session(self, session: dict[str, Any]) -> None:
        sid = str(session.get("id") or session.get("ts") or "")
        if sid:
            self.data["standby_sessions"] = [
                s for s in self.data["standby_sessions"] if str(s.get("id") or s.get("ts") or "") != sid
            ]
        self.data["standby_sessions"].insert(0, session)
        self.data["standby_sessions"].sort(key=lambda s: s.get("ts", 0), reverse=True)
        self.data["standby_sessions"] = self.data["standby_sessions"][:MAX_STANDBY_SESSIONS]
        await self.async_save()


    async def async_merge_trips(
        self,
        trip_ids: list[str],
        merged_record: dict[str, Any],
    ) -> bool:
        """Replace multiple sequential trip legs with one consolidated long-distance trip."""
        id_set = {str(x) for x in trip_ids if str(x)}
        if len(id_set) < 2:
            return False
        remaining = [
            t for t in self.data["trips"]
            if str(t.get("id") or t.get("ts") or "") not in id_set
        ]
        if len(remaining) == len(self.data["trips"]):
            return False
        self.data["trips"] = [merged_record] + remaining
        self.data["trips"].sort(key=lambda t: t.get("ts", 0), reverse=True)
        self.data["trips"] = self.data["trips"][:MAX_TRIPS]
        await self.async_save()
        return True

    async def async_unmerge_trip(
        self,
        trip_id: str,
        restored_legs: list[dict[str, Any]],
    ) -> bool:
        """Split a merged long-distance trip back into its individual legs."""
        tid = str(trip_id)
        if not tid or len(restored_legs) < 2:
            return False
        before = len(self.data["trips"])
        remaining = [
            t for t in self.data["trips"]
            if str(t.get("id") or t.get("ts") or "") != tid
        ]
        if len(remaining) == before:
            return False
        self.data["trips"] = list(restored_legs) + remaining
        self.data["trips"].sort(key=lambda t: t.get("ts", 0), reverse=True)
        self.data["trips"] = self.data["trips"][:MAX_TRIPS]
        await self.async_save()
        return True

    async def async_merge_charges(
        self,
        charge_ids: list[str],
        merged_record: dict[str, Any],
        remove_indices: list[int] | None = None,
    ) -> bool:
        """Replace multiple charging sessions with one consolidated charging session."""
        if remove_indices is not None:
            idx_set = {int(i) for i in remove_indices if 0 <= int(i) < len(self.data["charges"])}
            remaining = [
                c for i, c in enumerate(self.data["charges"])
                if i not in idx_set
            ]
        else:
            id_set = {str(x) for x in charge_ids if str(x)}
            if len(id_set) < 2:
                return False
            remaining = [
                c for c in self.data["charges"]
                if str(c.get("id") or c.get("ts") or "") not in id_set
            ]
            if len(remaining) == len(self.data["charges"]):
                return False
        self.data["charges"] = [merged_record] + remaining
        self.data["charges"].sort(key=lambda c: c.get("ts", 0), reverse=True)
        self.data["charges"] = self.data["charges"][:MAX_CHARGES]
        await self.async_save()
        return True

    async def async_unmerge_charge(
        self,
        charge_id: str,
        restored_sessions: list[dict[str, Any]],
    ) -> bool:
        """Split a merged charging session back into its original individual sessions."""
        cid = str(charge_id)
        if not cid or len(restored_sessions) < 2:
            return False
        before = len(self.data["charges"])
        remaining = [
            c for c in self.data["charges"]
            if str(c.get("id") or c.get("ts") or "") != cid
        ]
        if len(remaining) == before:
            return False
        self.data["charges"] = list(restored_sessions) + remaining
        self.data["charges"].sort(key=lambda c: c.get("ts", 0), reverse=True)
        self.data["charges"] = self.data["charges"][:MAX_CHARGES]
        await self.async_save()
        return True


    async def async_update_trip_meta(
        self,
        trip_id: str,
        tags: list[str] | None = None,
        extra_costs: list[dict[str, Any]] | None = None,
        excluded_tags: list[str] | None = None,
        from_name: str | None = None,
        to_name: str | None = None,
        winter_tires: bool | None = None,
        soc_start: float | None = None,
        soc_end: float | None = None,
    ) -> dict[str, Any] | None:
        """Update tags, custom route names, and extra fixed costs on a stored trip."""
        tid = str(trip_id)
        for item in self.data["trips"]:
            if str(item.get("id") or item.get("ts") or "") == tid:
                if from_name is not None:
                    item["from"] = str(from_name).strip()[:100]
                    item["nameManual"] = True
                if to_name is not None:
                    clean_to = str(to_name).strip()[:100]
                    if clean_to:
                        item["to"] = clean_to
                        item["nameManual"] = True
                if tags is not None:
                    clean_tags: list[str] = []
                    seen: set[str] = set()
                    for raw_t in tags:
                        t_str = str(raw_t or "").strip()[:48]
                        if t_str and t_str.lower() not in seen:
                            seen.add(t_str.lower())
                            clean_tags.append(t_str)
                    item["tags"] = clean_tags
                if excluded_tags is not None:
                    clean_ex: list[str] = []
                    seen_ex: set[str] = set()
                    for raw_ex in excluded_tags:
                        ex_str = str(raw_ex or "").strip()[:48]
                        if ex_str and ex_str.lower() not in seen_ex:
                            seen_ex.add(ex_str.lower())
                            clean_ex.append(ex_str)
                    item["excludedTags"] = clean_ex
                if extra_costs is not None:
                    clean_ec: list[dict[str, Any]] = []
                    for idx, raw_ec in enumerate(extra_costs):
                        if not isinstance(raw_ec, dict):
                            continue
                        lbl = str(raw_ec.get("label") or "").strip()[:60]
                        try:
                            amt = round(max(0.0, float(raw_ec.get("amount") or 0.0)), 2)
                        except (TypeError, ValueError):
                            amt = 0.0
                        if not lbl and amt <= 0.0:
                            continue
                        clean_ec.append({
                            "id": str(raw_ec.get("id") or f"ec_{idx}_{int(amt * 100)}"),
                            "label": lbl or "Zusatzkosten",
                            "amount": amt,
                        })
                    item["extraCosts"] = clean_ec
                    item["extraCostsTotal"] = round(sum(x["amount"] for x in clean_ec), 2)
                if winter_tires is not None:
                    wt_val = bool(winter_tires)
                    item["winterTires"] = wt_val
                    if isinstance(item.get("legs"), list):
                        for lg in item["legs"]:
                            if isinstance(lg, dict):
                                lg["winterTires"] = wt_val
                if soc_start is not None:
                    val_s0 = round(max(0.0, min(100.0, float(soc_start))), 1)
                    item["socStart"] = val_s0
                    item["socStartRaw"] = val_s0
                    item["socManual"] = True
                if soc_end is not None:
                    val_s1 = round(max(0.0, min(100.0, float(soc_end))), 1)
                    item["socEnd"] = val_s1
                    item["socEndRaw"] = val_s1
                    item["socManual"] = True
                await self.async_save()
                return item
        return None

    async def async_delete_item(self, kind: str, item_id: str) -> bool:
        bucket = (
            "charges" if kind == "charge"
            else "trips" if kind == "trip"
            else "v2x_sessions" if kind == "v2x"
            else "climate_sessions" if kind == "climate"
            else "standby_sessions" if kind == "standby"
            else None
        )
        if not bucket:
            return False
        before = len(self.data[bucket])
        self.data[bucket] = [
            x for x in self.data[bucket] if str(x.get("id") or x.get("ts") or "") != str(item_id)
        ]
        if len(self.data[bucket]) != before:
            await self.async_save()
            return True
        return False

    def ensure_friend_identity(self) -> tuple[str, str, bool]:
        """Ensure stable anonymous sender ID and incoming webhook ID exist for P2P friends sync."""
        settings = self.data.setdefault("settings", dict(DEFAULT_SETTINGS))
        dirty = False
        sid = str(settings.get("friend_sender_id") or "").strip()
        if not sid:
            sid = uuid.uuid4().hex[:16]
            settings["friend_sender_id"] = sid
            dirty = True
        wid = str(settings.get("friend_webhook_id") or "").strip()
        if not wid:
            wid = f"ev_cockpit_friend_{secrets.token_hex(12)}"
            settings["friend_webhook_id"] = wid
            dirty = True
        if not isinstance(settings.get("friends"), list):
            settings["friends"] = []
            dirty = True
        return sid, wid, dirty

    def get_friends(self) -> list[dict[str, Any]]:
        """Return persisted peer comparison packets."""
        raw = self.settings.get("friends")
        if not isinstance(raw, list):
            return []
        return [dict(item) for item in raw if isinstance(item, dict)]

    async def async_upsert_friend(self, packet: dict[str, Any]) -> list[dict[str, Any]]:
        """Insert or update a sanitized friend packet and persist."""
        settings = self.data.setdefault("settings", dict(DEFAULT_SETTINGS))
        sid = str(packet.get("sender_id") or "").strip()
        if not sid:
            return self.get_friends()
        existing = [dict(x) for x in (settings.get("friends") or []) if isinstance(x, dict)]
        filtered = [x for x in existing if str(x.get("sender_id") or "").strip() != sid]
        filtered.append(dict(packet))
        filtered.sort(
            key=lambda x: (
                int(x.get("month_score") if x.get("month_score") is not None else (x.get("score_30d") or 0)),
                float(x.get("month_km") or 0.0),
            ),
            reverse=True,
        )
        settings["friends"] = filtered[:25]
        await self.async_save()
        return self.get_friends()

    async def async_delete_friend(self, sender_id: str) -> bool:
        """Delete a friend packet by sender_id and persist."""
        settings = self.data.setdefault("settings", dict(DEFAULT_SETTINGS))
        target = str(sender_id or "").strip()
        if not target:
            return False
        existing = [dict(x) for x in (settings.get("friends") or []) if isinstance(x, dict)]
        remaining = [x for x in existing if str(x.get("sender_id") or "").strip() != target]
        if len(remaining) == len(existing):
            return False
        settings["friends"] = remaining
        await self.async_save()
        return True

    async def async_append_charge_planner_log(
        self,
        entry: dict[str, Any],
        max_entries: int = 250,
        save: bool = True,
    ) -> None:
        """Append a diagnostic entry to the overnight charge planner log."""
        settings = self.data.setdefault("settings", dict(DEFAULT_SETTINGS))
        log = settings.get("charge_planner_log")
        if not isinstance(log, list):
            log = []
        log.append(dict(entry))
        if len(log) > max_entries:
            log = log[-max_entries:]
        settings["charge_planner_log"] = log
        if save:
            await self.async_save()

    async def async_clear_charge_planner_log(self) -> None:
        """Clear persisted charge planner diagnostic log."""
        settings = self.data.setdefault("settings", dict(DEFAULT_SETTINGS))
        settings["charge_planner_log"] = []
        await self.async_save()
