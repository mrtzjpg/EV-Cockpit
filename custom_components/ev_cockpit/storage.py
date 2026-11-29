"""Persistent JSON storage for EV Cockpit trips, charging sessions, and helper settings."""
from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_VERSION

MAX_TRIPS = 2000
MAX_CHARGES = 1000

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
    "abos": [],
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
            "settings": dict(DEFAULT_SETTINGS),
        }

    async def async_load(self) -> dict[str, Any]:
        """Load data from disk or initialize empty structure and persist it."""
        stored = await self._store.async_load()
        if isinstance(stored, dict):
            self.data["charges"] = list(stored.get("charges", []))
            self.data["trips"] = list(stored.get("trips", []))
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

    async def async_delete_item(self, kind: str, item_id: str) -> bool:
        bucket = "charges" if kind == "charge" else "trips" if kind == "trip" else None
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
