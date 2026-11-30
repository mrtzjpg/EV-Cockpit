"""Persistent JSON storage for EV Cockpit trips, charging sessions, and helper settings."""
from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_VERSION

MAX_TRIPS = 2000
MAX_CHARGES = 1000
MAX_V2X_SESSIONS = 1000

DEFAULT_SETTINGS: dict[str, Any] = {
    "camping_mode": False,
    "camping_interval": 15,
    "camping_min_soc": 20,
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
    "sub_soc_est": None,
    "sub_soc_last_raw": None,
    "sub_soc_last_soc_ts": 0.0,
    "sub_soc_last_km": None,
    "sub_soc_last_km_ts": 0.0,
    "sub_soc_has_native_decimals": False,
    "migrated_version": "",
    "data_schema_version": 0,
    "calc_engine_version": 0,
    "last_battery_capacity_kwh": 0.0,
    "geo_cache": {},
    "active_trip": None,
    "active_charge": None,
    "cfg_synced_abrp_enabled": None,
    "cfg_synced_evening_enabled": None,
    "cfg_synced_evening_time": None,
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
            "settings": dict(DEFAULT_SETTINGS),
        }

    async def async_load(self) -> dict[str, Any]:
        """Load data from disk or initialize empty structure and persist it."""
        stored = await self._store.async_load()
        if isinstance(stored, dict):
            self.data["charges"] = list(stored.get("charges", []))
            self.data["trips"] = list(stored.get("trips", []))
            self.data["v2x_sessions"] = list(stored.get("v2x_sessions", []))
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
        location: str | None = None,
    ) -> bool:
        for item in self.data["charges"]:
            if str(item.get("id") or item.get("ts") or "") == str(charge_id):
                if cost is not None:
                    item["cost"] = round(float(cost), 2)
                    item["costManual"] = True
                if location is not None:
                    item["location"] = str(location).strip() or item.get("location", "Ladestation")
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
            self.data["settings"]["cons_baseline_updated_at"] = ""
            await self.async_save()
            return {
                "km": 0.0,
                "kwh_100": 0.0,
                "ref_km": 0.0,
                "ref_kwh": 0.0,
                "updated_at": "",
            }

        cur_km, cur_kwh = self.total_trip_energy_totals()
        ref_km = float(current_trip_km) if current_trip_km is not None else cur_km
        ref_kwh = float(current_trip_kwh) if current_trip_kwh is not None else cur_kwh
        now_iso = datetime.now(timezone.utc).isoformat()
        self.data["settings"]["cons_baseline_km"] = clean_km
        self.data["settings"]["cons_baseline_kwh_100"] = clean_cons
        self.data["settings"]["cons_baseline_ref_km"] = round(max(0.0, ref_km), 3)
        self.data["settings"]["cons_baseline_ref_kwh"] = round(max(0.0, ref_kwh), 3)
        self.data["settings"]["cons_baseline_updated_at"] = now_iso
        await self.async_save()
        return {
            "km": clean_km,
            "kwh_100": clean_cons,
            "ref_km": self.data["settings"]["cons_baseline_ref_km"],
            "ref_kwh": self.data["settings"]["cons_baseline_ref_kwh"],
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


    async def async_update_trip_meta(
        self,
        trip_id: str,
        tags: list[str] | None = None,
        extra_costs: list[dict[str, Any]] | None = None,
        excluded_tags: list[str] | None = None,
    ) -> dict[str, Any] | None:
        """Update tags and extra fixed costs (e.g. tolls, ferry) on a stored trip."""
        tid = str(trip_id)
        for item in self.data["trips"]:
            if str(item.get("id") or item.get("ts") or "") == tid:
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
                await self.async_save()
                return item
        return None

    async def async_delete_item(self, kind: str, item_id: str) -> bool:
        bucket = "charges" if kind == "charge" else "trips" if kind == "trip" else "v2x_sessions" if kind == "v2x" else None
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
