"""Reverse/forward Nominatim geocoding and structured trip/charge naming mixin."""
from __future__ import annotations

import asyncio
import logging
import re
from typing import Any


from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import (
    CHARGE_NAMING_VERSION,
    TRIP_NAMING_VERSION,
    VERSION,
)
from ..logic.naming_math import (
    apply_geo_to_trip_dict,
)
from ..logic.trip_math import (
    format_trip_pair_names,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class GeoNamingMixin:
    """Reverse/forward Nominatim geocoding and structured trip/charge naming mixin."""

    async def _async_resolve_charge_location(
        self,
        charge: dict[str, Any],
        *,
        recheck_home_gps: bool = False,
        ignore_manual: bool = False,
    ) -> bool:
        """Name a charging session by: 1) Unambiguous home meter, 2) CPO (+ street address), 3) Zuhause only if no CPO & truly at home, 4) Street address fallback."""
        la = _safe_float(charge.get("lat"))
        lo = _safe_float(charge.get("lon"))
        coords_inferred = False
        if la is None or lo is None:
            inferred = self._infer_charge_coords_from_trips(charge)
            if inferred is not None:
                la, lo = inferred
                charge["lat"] = la
                charge["lon"] = lo
                coords_inferred = True

        was_manual = bool(charge.get("locationManual"))
        if was_manual and not ignore_manual:
            if not charge.get("isHome") and not charge.get("stationAddress") and la is not None and lo is not None:
                geo = await self._reverse_geocode_nominatim(la, lo)
                if geo:
                    g_addr = str(geo.get("address") or "").strip()
                    g_city = str(geo.get("city") or "").strip()
                    addr_lbl = f"{g_addr}, {g_city}" if (g_addr and g_city and g_city.lower() not in g_addr.lower()) else (g_addr or g_city)
                    if addr_lbl:
                        charge["stationAddress"] = addr_lbl
                        return True
            return coords_inferred

        old_loc = str(charge.get("location") or "").strip()
        old_cpo = str(charge.get("cpo") or "").strip()
        home_lbl = self._home_location_label()

        # 1. Unambiguous home energy meter proof (EVCC / Home Wallbox) -> always Zuhause
        has_home_meter = (
            charge.get("energySource") in ("evcc", "wallbox")
            or charge.get("tariffSource") == "evcc"
        )
        if has_home_meter:
            changed = not charge.get("isHome") or old_loc != home_lbl or old_cpo != "" or coords_inferred or (ignore_manual and was_manual)
            charge["isHome"] = True
            charge["cpo"] = ""
            charge["location"] = home_lbl
            if ignore_manual:
                charge["locationManual"] = False
            return changed

        # 2. Check for CPO BEFORE falling back to GPS-based "Zuhause" (handles public stations ~150m from home)
        raw_station_addr = str(charge.get("stationAddress") or "").strip()
        cpo = (
            self._extract_cpo_name(old_cpo, allow_generic_operator=True)
            or self._extract_cpo_name(old_loc)
            or self._extract_cpo_name(raw_station_addr)
            or self._lookup_known_local_cpo(charge, la, lo, raw_station_addr or old_loc)
        )

        # 3. Query Overpass API + Bundesnetzagentur fallback by GPS if no CPO matched yet
        if not cpo and la is not None and lo is not None:
            search_rad = 55.0 if self._is_coords_near_home(la, lo) else 140.0
            cpo = await self._lookup_cpo_overpass(la, lo, radius_m=search_rad, prefer_dc=self._is_charge_dc(charge))

        if cpo:
            # Extract location suffix (e.g. "IONITY Merklingen" -> place_hint="Merklingen") without keeping duplicate CPO name as address
            def _cpo_suffix(raw_txt: str) -> str:
                txt_s = str(raw_txt or "").strip()
                if not txt_s:
                    return ""
                m_suf = re.match(rf"^{re.escape(cpo)}(?:\s+|[-–/:]+\s*)(.+)$", txt_s, re.IGNORECASE)
                return m_suf.group(1).strip() if m_suf else ""

            place_hint = _cpo_suffix(old_loc) or _cpo_suffix(raw_station_addr)
            addr_lbl = "" if _cpo_suffix(raw_station_addr) else raw_station_addr
            if not addr_lbl and old_loc and not self._is_placeholder_place(old_loc) and old_loc.lower() != cpo.lower() and old_loc.lower() != home_lbl.lower() and not _cpo_suffix(old_loc):
                addr_lbl = old_loc

            geo_city = ""
            if (not addr_lbl or not place_hint) and la is not None and lo is not None:
                geo = await self._reverse_geocode_nominatim(la, lo)
                if geo:
                    g_addr = str(geo.get("address") or "").strip()
                    geo_city = str(geo.get("city") or "").strip()
                    if not addr_lbl:
                        if g_addr and geo_city and geo_city.lower() not in g_addr.lower():
                            addr_lbl = f"{g_addr}, {geo_city}"
                        else:
                            addr_lbl = g_addr or geo_city

            if not place_hint:
                if geo_city:
                    place_hint = geo_city
                elif addr_lbl and "," in addr_lbl:
                    tail = re.sub(r"^\d{4,5}\s+", "", addr_lbl.split(",")[-1].strip()).strip()
                    if tail and not re.match(r"^\d+$", tail):
                        place_hint = tail

            if place_hint and place_hint.lower() not in cpo.lower():
                display_loc = f"{cpo} {place_hint}"
            else:
                display_loc = cpo

            final_addr = addr_lbl if (addr_lbl and addr_lbl.lower() != display_loc.lower()) else ""
            if final_addr:
                charge["stationAddress"] = final_addr
            else:
                charge.pop("stationAddress", None)
            addr_changed = final_addr != raw_station_addr
            changed = (
                old_loc != display_loc
                or old_cpo != cpo
                or bool(charge.get("isHome"))
                or addr_changed
                or coords_inferred
                or (ignore_manual and was_manual)
            )
            charge["isHome"] = False
            charge["cpo"] = cpo
            charge["location"] = display_loc
            if ignore_manual:
                charge["locationManual"] = False
            return changed

        # 4. No CPO nearby -> true "Zuhause" if close to home zone
        if recheck_home_gps and la is not None and lo is not None:
            is_truly_home = self._is_coords_near_home(la, lo)
        else:
            is_truly_home = bool(charge.get("isHome")) or self._is_coords_near_home(la, lo)
        if is_truly_home:
            changed = not charge.get("isHome") or old_loc != home_lbl or old_cpo != "" or coords_inferred or (ignore_manual and was_manual)
            charge["isHome"] = True
            charge["cpo"] = ""
            charge["location"] = home_lbl
            if ignore_manual:
                charge["locationManual"] = False
            return changed

        # 5. No CPO & not at home (e.g. wallbox at friends/work/hotel) -> reverse-geocoded street address
        addr_lbl = raw_station_addr
        if not addr_lbl and la is not None and lo is not None:
            geo = await self._reverse_geocode_nominatim(la, lo)
            if geo:
                g_addr = str(geo.get("address") or "").strip()
                g_city = str(geo.get("city") or "").strip()
                if g_addr and g_city and g_city.lower() not in g_addr.lower():
                    addr_lbl = f"{g_addr}, {g_city}"
                else:
                    addr_lbl = g_addr or g_city
                if addr_lbl:
                    charge["stationAddress"] = addr_lbl

        if addr_lbl:
            changed = (
                old_loc != addr_lbl
                or old_cpo != ""
                or bool(charge.get("isHome"))
                or addr_lbl != raw_station_addr
                or coords_inferred
                or (ignore_manual and was_manual)
            )
            charge["isHome"] = False
            charge["cpo"] = ""
            charge["location"] = addr_lbl
            if ignore_manual:
                charge["locationManual"] = False
            return changed

        return coords_inferred

    def _has_unnamed_trips(self) -> bool:
        for t in self.storage.trips:
            trk = t.get("track")
            if isinstance(trk, list) and len(trk) >= 2 and not t.get("nameManual"):
                if not t.get("geoNamedV2") or self._is_placeholder_place(t.get("from")) or self._is_placeholder_place(t.get("to")):
                    return True
            for leg in (t.get("legs") or []):
                ltrk = leg.get("track") if isinstance(leg, dict) else None
                if isinstance(ltrk, list) and len(ltrk) >= 2 and not leg.get("nameManual"):
                    if not leg.get("geoNamedV2") or self._is_placeholder_place(leg.get("from")) or self._is_placeholder_place(leg.get("to")):
                        return True
        return False

    def _get_geo_cache(self) -> dict[str, dict[str, str]]:
        raw = self.storage.settings.get("geo_cache")
        if not isinstance(raw, dict):
            raw = {}
            self.storage.settings["geo_cache"] = raw
        return raw

    async def _reverse_geocode_nominatim(self, lat: float, lon: float) -> dict[str, str] | None:
        cache = self._get_geo_cache()
        key = self._geo_cache_key(lat, lon)
        cached = cache.get(key)
        if (
            isinstance(cached, dict)
            and "district" in cached
            and "country_code" in cached
            and (cached.get("city") or cached.get("address"))
        ):
            return cached

        lang = str(getattr(self.hass.config, "language", "de") or "de").split("-")[0].lower()
        url = (
            "https://nominatim.openstreetmap.org/reverse"
            f"?format=jsonv2&lat={lat:.6f}&lon={lon:.6f}&zoom=18&addressdetails=1&accept-language={lang}"
        )
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(url, headers=headers, timeout=12) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit reverse geocode failed for %s: %s", key, err)
            return None

        addr = data.get("address") if isinstance(data, dict) else {}
        if not isinstance(addr, dict):
            addr = {}

        city = str(
            addr.get("city")
            or addr.get("town")
            or addr.get("village")
            or addr.get("municipality")
            or addr.get("hamlet")
            or addr.get("county")
            or addr.get("city_district")
            or addr.get("suburb")
            or ""
        ).strip()

        district = str(
            addr.get("suburb")
            or addr.get("city_district")
            or addr.get("quarter")
            or addr.get("borough")
            or addr.get("neighbourhood")
            or ""
        ).strip()

        street = str(
            addr.get("road")
            or addr.get("pedestrian")
            or addr.get("residential")
            or addr.get("living_street")
            or addr.get("footway")
            or addr.get("path")
            or addr.get("square")
            or addr.get("amenity")
            or addr.get("shop")
            or addr.get("neighbourhood")
            or addr.get("suburb")
            or (data.get("name") if isinstance(data, dict) else "")
            or ""
        ).strip()
        house = str(addr.get("house_number") or "").strip()
        address_full = f"{street} {house}".strip() if street else (district or city)

        country_code = str(addr.get("country_code") or "").strip().upper()[:2]
        state = str(addr.get("state") or addr.get("region") or addr.get("province") or "").strip()
        res = {
            "city": city,
            "district": district,
            "address": address_full,
            "country_code": country_code,
            "state": state,
        }
        if city or address_full:
            cache[key] = res
            if len(cache) > 600:
                for old_k in list(cache.keys())[: len(cache) - 600]:
                    cache.pop(old_k, None)
            return res
        return None

    async def _forward_geocode_nominatim(self, query_text: str) -> dict[str, Any] | None:
        """Forward-geocode a user-entered street address via Nominatim to recover GPS coordinates."""
        q = str(query_text or "").strip()
        if len(q) < 3:
            return None
        lang = str(getattr(self.hass.config, "language", "de") or "de").split("-")[0].lower()
        params = {
            "format": "jsonv2",
            "q": q,
            "limit": "1",
            "addressdetails": "1",
            "accept-language": lang,
        }
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(
                "https://nominatim.openstreetmap.org/search",
                params=params,
                headers=headers,
                timeout=12,
            ) as resp:
                if resp.status != 200:
                    return None
                rows = await resp.json()
        except Exception as err:
            _LOGGER.debug("EV Cockpit forward geocode failed for '%s': %s", q, err)
            return None

        if not isinstance(rows, list) or not rows:
            return None
        first = rows[0] if isinstance(rows[0], dict) else {}
        lat = _safe_float(first.get("lat"))
        lon = _safe_float(first.get("lon"))
        if lat is None or lon is None:
            return None
        addr = first.get("address") if isinstance(first.get("address"), dict) else {}
        city = str(
            addr.get("city")
            or addr.get("town")
            or addr.get("village")
            or addr.get("municipality")
            or addr.get("hamlet")
            or addr.get("county")
            or ""
        ).strip()
        street = str(
            addr.get("road")
            or addr.get("pedestrian")
            or addr.get("residential")
            or addr.get("living_street")
            or addr.get("suburb")
            or ""
        ).strip()
        house = str(addr.get("house_number") or "").strip()
        street_part = f"{street} {house}".strip() if street else ""
        addr_lbl = f"{street_part}, {city}" if (street_part and city and city.lower() not in street_part.lower()) else (street_part or city or q)
        return {
            "lat": round(lat, 5),
            "lon": round(lon, 5),
            "address": addr_lbl,
            "city": city,
        }

    async def async_update_charge_address(
        self,
        charge_id: str,
        station_address: str,
        *,
        auto_resolve: bool = True,
        explicit_cpo: str | None = None,
        explicit_location: str | None = None,
    ) -> bool:
        """Update a charge's CPO and/or stationAddress, with CPO-guided station snap on address edit."""
        cid = str(charge_id or "")
        target = next(
            (ch for ch in self.storage.charges if str(ch.get("id") or ch.get("ts") or "") == cid),
            None,
        )
        if not isinstance(target, dict):
            return False

        clean_addr = str(station_address or "").strip()[:160]
        if explicit_cpo is not None:
            raw_cpo = str(explicit_cpo or "").strip()[:80]
            desired_cpo = (self._extract_cpo_name(raw_cpo, allow_generic_operator=True) or raw_cpo) if raw_cpo else ""
        else:
            desired_cpo = str(target.get("cpo") or "").strip()

        cpo_cache = self._get_cpo_cache()

        def _clear_cpo_cache_near(lt: float, ln: float) -> None:
            g_key = self._geo_cache_key(lt, ln)
            for k_c in [k for k in list(cpo_cache.keys()) if k.startswith(g_key)]:
                cpo_cache.pop(k_c, None)

        def _extract_city_tail(addr_s: str) -> str:
            if not addr_s:
                return ""
            part = addr_s.split(",")[-1].strip() if "," in addr_s else addr_s.strip()
            tail = re.sub(r"^\d{4,5}\s+", "", part).strip()
            return tail if (tail and not re.match(r"^\d+$", tail)) else ""

        if clean_addr:
            geo = await self._forward_geocode_nominatim(clean_addr)
            is_city_only = not any(ch.isdigit() for ch in clean_addr) and "," not in clean_addr
            snap_rad = 3500.0 if is_city_only else 750.0
            snapped: dict[str, Any] | None = None
            if desired_cpo and geo and geo.get("lat") is not None and geo.get("lon") is not None:
                snapped = await self._lookup_cpo_station_near(
                    float(geo["lat"]),
                    float(geo["lon"]),
                    desired_cpo,
                    radius_m=snap_rad,
                    prefer_dc=self._is_charge_dc(target),
                )

            if snapped:
                s_lat = float(snapped["lat"])
                s_lon = float(snapped["lon"])
                target["lat"] = s_lat
                target["lon"] = s_lon
                _clear_cpo_cache_near(s_lat, s_lon)

                rev: dict[str, str] | None = None
                snapped_addr = str(snapped.get("address") or "").strip()
                city_hint = str(snapped.get("city") or "").strip()
                if not snapped_addr or "," not in snapped_addr or not city_hint:
                    rev = await self._reverse_geocode_nominatim(s_lat, s_lon)
                    if rev:
                        g_addr = str(rev.get("address") or "").strip()
                        g_city = str(rev.get("city") or "").strip()
                        if not city_hint and g_city:
                            city_hint = g_city
                        if not snapped_addr or ("," not in snapped_addr and g_addr):
                            snapped_addr = f"{g_addr}, {g_city}" if (g_addr and g_city and g_city.lower() not in g_addr.lower()) else (g_addr or g_city or snapped_addr)

                if not city_hint:
                    city_hint = str((geo or {}).get("city") or "").strip() or _extract_city_tail(snapped_addr or clean_addr)
                final_addr = snapped_addr or str((geo or {}).get("address") or "").strip() or clean_addr
                cpo_final = str(snapped.get("cpo") or desired_cpo).strip()
                display_loc = f"{cpo_final} {city_hint}" if (city_hint and city_hint.lower() not in cpo_final.lower()) else cpo_final
                target["cpo"] = cpo_final
                target["location"] = display_loc
                if final_addr and final_addr.lower() != display_loc.lower():
                    target["stationAddress"] = final_addr
                else:
                    target.pop("stationAddress", None)
                target["isHome"] = False
                target["locationManual"] = False
            else:
                if geo and geo.get("lat") is not None and geo.get("lon") is not None:
                    target["lat"] = geo["lat"]
                    target["lon"] = geo["lon"]
                    _clear_cpo_cache_near(float(geo["lat"]), float(geo["lon"]))
                target["stationAddress"] = (str(geo.get("address") or "").strip() if (geo and is_city_only and not desired_cpo) else clean_addr) or clean_addr

                if desired_cpo:
                    city_hint = str((geo or {}).get("city") or "").strip() or _extract_city_tail(clean_addr)
                    display_loc = f"{desired_cpo} {city_hint}" if (city_hint and city_hint.lower() not in desired_cpo.lower()) else desired_cpo
                    target["cpo"] = desired_cpo
                    target["location"] = display_loc
                    target["isHome"] = False
                    target["locationManual"] = True
                elif auto_resolve:
                    target["locationManual"] = False
                    target["cpo"] = ""
                    target["location"] = clean_addr
                    await self._async_resolve_charge_location(target, recheck_home_gps=True, ignore_manual=True)
                elif explicit_location is not None and str(explicit_location).strip():
                    target["location"] = str(explicit_location).strip()[:120]
                    target["locationManual"] = True
        else:
            if explicit_cpo is not None:
                if desired_cpo:
                    ex_addr = str(target.get("stationAddress") or "").strip()
                    city_hint = _extract_city_tail(ex_addr)
                    if not city_hint:
                        t_la = _safe_float(target.get("lat"))
                        t_lo = _safe_float(target.get("lon"))
                        if t_la is not None and t_lo is not None:
                            rev = await self._reverse_geocode_nominatim(t_la, t_lo)
                            if rev:
                                city_hint = str(rev.get("city") or "").strip()
                                if not ex_addr:
                                    g_addr = str(rev.get("address") or "").strip()
                                    if g_addr and city_hint and city_hint.lower() not in g_addr.lower():
                                        ex_addr = f"{g_addr}, {city_hint}"
                                    else:
                                        ex_addr = g_addr or city_hint
                                    if ex_addr:
                                        target["stationAddress"] = ex_addr
                    target["cpo"] = desired_cpo
                    target["location"] = f"{desired_cpo} {city_hint}" if (city_hint and city_hint.lower() not in desired_cpo.lower()) else desired_cpo
                    target["isHome"] = False
                    target["locationManual"] = True
                else:
                    target["cpo"] = ""
                    target["locationManual"] = False
                    if auto_resolve:
                        await self._async_resolve_charge_location(target, recheck_home_gps=True, ignore_manual=True)
            elif auto_resolve:
                target.pop("stationAddress", None)
                target["locationManual"] = False
                target["cpo"] = ""
                await self._async_resolve_charge_location(target, recheck_home_gps=True, ignore_manual=True)

        await self.storage.async_save()
        await self.async_recompute_cost_ledger()
        self.notify_listeners()
        return True

    @staticmethod
    def _format_trip_pair_names(
        s_geo: dict[str, str] | None,
        e_geo: dict[str, str] | None,
    ) -> tuple[str, str]:
        return format_trip_pair_names(s_geo, e_geo)

    def _apply_geo_to_trip_dict(
        self,
        trip: dict[str, Any],
        cache: dict[str, dict[str, str]],
        force: bool = True,
        include_manual: bool = False,
    ) -> bool:
        return apply_geo_to_trip_dict(trip, cache, force=force, include_manual=include_manual)

    def schedule_trip_name_refresh(
        self,
        force: bool = False,
        startup_delay_sec: float = 0.0,
        clear_cpo_cache: bool = False,
        include_manual: bool = False,
    ) -> bool:
        """Launch reverse-geocoding trip and charge name refresh in the background without blocking."""
        if self._geo_running and self._geo_task and not self._geo_task.done():
            return False
        _LOGGER.info(
            "EV Cockpit (%s): scheduled name refresh (force=%s, delay=%.1fs, clear_cpo=%s, include_manual=%s)",
            self.vehicle_name,
            force,
            startup_delay_sec,
            clear_cpo_cache,
            include_manual,
        )
        self._geo_task = self.hass.async_create_task(
            self.async_refresh_trip_names(
                force=force,
                startup_delay_sec=startup_delay_sec,
                clear_cpo_cache=clear_cpo_cache,
                include_manual=include_manual,
            )
        )
        return True

    async def async_refresh_trip_names(
        self,
        force: bool = True,
        startup_delay_sec: float = 0.0,
        clear_cpo_cache: bool = False,
        include_manual: bool = False,
    ) -> dict[str, Any]:
        """Resolve GPS start/end points via Nominatim and rename trips and charges cleanly.

        Pattern:
        - Different cities: Start-Stadt -> Ziel-Stadt
        - Same city: Start-Adresse -> Ziel-Adresse
        """
        if self._geo_running:
            return {"running": True, "updated": 0, "fetched": 0}
        self._geo_running = True
        updated = 0
        fetched = 0
        charges_updated = 0
        cpo_net_failures = 0
        try:
            if startup_delay_sec > 0.0:
                await asyncio.sleep(startup_delay_sec)
            cur_trip_ver = int(self.storage.settings.get("trip_naming_version") or 0)
            cur_charge_ver = int(self.storage.settings.get("charge_naming_version") or 0)
            trip_naming_upgraded = cur_trip_ver < TRIP_NAMING_VERSION
            charge_naming_upgraded = cur_charge_ver < CHARGE_NAMING_VERSION
            _LOGGER.info(
                "EV Cockpit (%s): starting name refresh (force=%s, clear_cpo=%s, include_manual=%s, trip_ver=%d/%d, charge_ver=%d/%d, trips=%d, charges=%d)",
                self.vehicle_name,
                force,
                clear_cpo_cache,
                include_manual,
                cur_trip_ver,
                TRIP_NAMING_VERSION,
                cur_charge_ver,
                CHARGE_NAMING_VERSION,
                len(self.storage.trips),
                len(self.storage.charges),
            )
            force_trips = force or trip_naming_upgraded
            force_charges = force or charge_naming_upgraded
            if charge_naming_upgraded or clear_cpo_cache:
                self.storage.settings["cpo_cache"] = {}

            cache = self._get_geo_cache()
            for t in self.storage.trips:
                if self._apply_geo_to_trip_dict(t, cache, force=force_trips, include_manual=include_manual):
                    updated += 1
            if updated:
                await self.storage.async_save()
                self.notify_listeners()

            needed_coords: list[tuple[float, float]] = []
            seen_keys: set[str] = set()

            def _enqueue(lat_raw: Any, lon_raw: Any) -> None:
                la = _safe_float(lat_raw)
                lo = _safe_float(lon_raw)
                if la is None or lo is None:
                    return
                k = self._geo_cache_key(la, lo)
                if k in seen_keys:
                    return
                c_hit = cache.get(k)
                if (
                    isinstance(c_hit, dict)
                    and "district" in c_hit
                    and "country_code" in c_hit
                    and (c_hit.get("city") or c_hit.get("address"))
                ):
                    return
                seen_keys.add(k)
                needed_coords.append((la, lo))

            def _scan_trip(tr: dict[str, Any]) -> None:
                needs_this = (include_manual or not tr.get("nameManual")) and (
                    force_trips
                    or not tr.get("geoNamedV2")
                    or self._is_placeholder_place(tr.get("from"))
                    or self._is_placeholder_place(tr.get("to"))
                )
                needs_meta = force_trips or not tr.get("endCountry")
                trk = tr.get("track") if isinstance(tr.get("track"), list) else []
                if (needs_this or needs_meta) and len(trk) >= 2:
                    if isinstance(trk[0], (list, tuple)) and len(trk[0]) >= 2:
                        _enqueue(trk[0][0], trk[0][1])
                    if isinstance(trk[-1], (list, tuple)) and len(trk[-1]) >= 2:
                        _enqueue(trk[-1][0], trk[-1][1])
                for lg in (tr.get("legs") or []):
                    if isinstance(lg, dict):
                        _scan_trip(lg)
                for st in (tr.get("stops") or []):
                    if isinstance(st, dict) and self._is_placeholder_place(st.get("location")):
                        _enqueue(st.get("lat"), st.get("lon"))

            for t in self.storage.trips:
                _scan_trip(t)

            dirty_since_save = 0
            cpo_cache = self._get_cpo_cache()

            # Also resolve charging session locations (Home meter -> Sibling/OSM CPO -> Zuhause -> Address)
            for ch in self.storage.charges:
                should_resolve_charge = force_charges or (
                    (include_manual or not ch.get("locationManual")) and self._is_placeholder_place(ch.get("location"))
                ) or (
                    not ch.get("isHome") and not ch.get("stationAddress")
                )
                if not should_resolve_charge:
                    continue
                prev_cpo_len = len(cpo_cache)
                prev_geo_len = len(cache)
                self._last_cpo_lookup_failed = False
                if await self._async_resolve_charge_location(
                    ch,
                    recheck_home_gps=force_charges,
                    ignore_manual=include_manual,
                ):
                    updated += 1
                    charges_updated += 1
                    dirty_since_save += 1
                    if dirty_since_save >= 4:
                        await self.storage.async_save()
                        self.notify_listeners()
                        dirty_since_save = 0
                if getattr(self, "_last_cpo_lookup_failed", False):
                    cpo_net_failures += 1
                if len(cpo_cache) > prev_cpo_len or len(cache) > prev_geo_len:
                    await asyncio.sleep(1.1)

            if charges_updated > 0:
                self._recompute_cost_ledger()

            for idx, (la, lo) in enumerate(needed_coords):
                res = await self._reverse_geocode_nominatim(la, lo)
                if res:
                    fetched += 1
                    batch_chg = 0
                    for t in self.storage.trips:
                        if self._apply_geo_to_trip_dict(t, cache, force=force_trips, include_manual=include_manual):
                            batch_chg += 1
                    if batch_chg:
                        updated += batch_chg
                        dirty_since_save += batch_chg
                    if dirty_since_save >= 4:
                        await self.storage.async_save()
                        self.notify_listeners()
                        dirty_since_save = 0
                if idx < len(needed_coords) - 1:
                    await asyncio.sleep(1.05)

            dirty_naming_ver = False
            if trip_naming_upgraded:
                self.storage.settings["trip_naming_version"] = TRIP_NAMING_VERSION
                dirty_naming_ver = True
            if charge_naming_upgraded:
                if cpo_net_failures > 0 and charges_updated == 0:
                    _LOGGER.warning(
                        "EV Cockpit (%s): keeping charge_naming_version=%d for automatic retry after %d Overpass/network failure(s)",
                        self.vehicle_name,
                        cur_charge_ver,
                        cpo_net_failures,
                    )
                else:
                    self.storage.settings["charge_naming_version"] = CHARGE_NAMING_VERSION
                    dirty_naming_ver = True
            if dirty_since_save > 0 or fetched > 0 or charges_updated > 0 or dirty_naming_ver:
                await self.storage.async_save()
            self.notify_listeners()
            _LOGGER.info(
                "EV Cockpit trip name refresh (%s): updated=%d (charges_updated=%d, cpo_net_failures=%d), fetched=%d, cache=%d",
                self.vehicle_name,
                updated,
                charges_updated,
                cpo_net_failures,
                fetched,
                len(cache),
            )
            return {
                "running": False,
                "updated": updated,
                "charges_updated": charges_updated,
                "fetched": fetched,
                "pending": 0,
            }
        except asyncio.CancelledError:
            return {"running": False, "updated": updated, "charges_updated": charges_updated, "fetched": fetched}
        except Exception:
            _LOGGER.exception("EV Cockpit name refresh failed for %s", self.vehicle_name)
            return {"running": False, "updated": updated, "charges_updated": charges_updated, "fetched": fetched}
        finally:
            self._geo_running = False
            self.notify_listeners()
