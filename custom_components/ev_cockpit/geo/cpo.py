"""Charge Point Operator lookup via Overpass, BNetzA registry, and local charge history."""
from __future__ import annotations

import logging
import math
import re
from typing import Any


from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ..const import (
    VERSION,
)
from ..logic.charging_math import (
    cpo_matches,
    is_charge_dc,
    is_osm_element_dc,
)
from ..logic.naming_math import (
    extract_cpo_name,
    geo_cache_key,
    is_placeholder_place,
    normalize_arcgis_query_url,
)

from ..util import _parse_iso_to_dt, _safe_float

_LOGGER = logging.getLogger(__name__)


class CpoLookupMixin:
    """Charge Point Operator lookup via Overpass, BNetzA registry, and local charge history."""

    # ------------------------------------------------------------------
    # Persistent Reverse Geocoding & Structured Trip Naming
    # Pattern: Start-Stadt -> Ziel-Stadt, or (same city) Start-Adresse -> Ziel-Adresse
    # ------------------------------------------------------------------
    @staticmethod
    def _geo_cache_key(lat: float, lon: float) -> str:
        return geo_cache_key(lat, lon)

    @staticmethod
    def _is_placeholder_place(val: Any) -> bool:
        return is_placeholder_place(val)

    @staticmethod
    def _extract_cpo_name(raw_text: Any, allow_generic_operator: bool = False) -> str:
        """Extract & normalize a clean CPO (Charge Point Operator) brand name from station text or OSM operator/brand."""
        return extract_cpo_name(raw_text, allow_generic_operator=allow_generic_operator)

    def _get_cpo_cache(self) -> dict[str, Any]:
        raw = self.storage.settings.get("cpo_cache")
        if not isinstance(raw, dict):
            raw = {}
            self.storage.settings["cpo_cache"] = raw
        return raw

    @staticmethod
    def _normalize_arcgis_query_url(raw_url: str) -> list[str]:
        return normalize_arcgis_query_url(raw_url)

    async def _async_get_bnetza_query_urls(self) -> list[str]:
        """Discover live Bundesnetzagentur Ladesäulenregister ArcGIS query URLs (cached 24h) + known fallbacks."""
        now_ts = dt_util.utcnow().timestamp()
        if self._bnetza_query_urls and (now_ts - self._bnetza_urls_ts) < 24 * 3600.0:
            return list(self._bnetza_query_urls)

        discovered: list[str] = []
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        try:
            session = async_get_clientsession(self.hass)
            item_url = "https://www.arcgis.com/sharing/rest/content/items/bc3c97f73d6b4be4921be8560fbc325a?f=json"
            async with session.get(item_url, headers=headers, timeout=8) as resp:
                if resp.status == 200:
                    meta = await resp.json(content_type=None)
                    if isinstance(meta, dict):
                        direct = str(meta.get("url") or "").strip()
                        discovered.extend(self._normalize_arcgis_query_url(direct))
                        if not discovered or str(meta.get("type") or "").lower() == "web map":
                            data_url = "https://www.arcgis.com/sharing/rest/content/items/bc3c97f73d6b4be4921be8560fbc325a/data?f=json"
                            async with session.get(data_url, headers=headers, timeout=8) as dresp:
                                if dresp.status == 200:
                                    wdata = await dresp.json(content_type=None)
                                    if isinstance(wdata, dict):
                                        for lyr in (wdata.get("operationalLayers") or []):
                                            if isinstance(lyr, dict) and lyr.get("url"):
                                                discovered.extend(self._normalize_arcgis_query_url(str(lyr["url"])))
        except Exception as err:
            _LOGGER.debug("EV Cockpit BNetzA metadata discovery skipped: %s", err)

        fallbacks = [
            "https://services2.arcgis.com/jUpNdisbWqRpMo35/arcgis/rest/services/Ladesaeulenregister_BNetzA/FeatureServer/0/query",
            "https://services6.arcgis.com/6jU7RmJig2Wwo1b0/arcgis/rest/services/Ladesaeulenregister/FeatureServer/7/query",
            "https://services6.arcgis.com/6jU7RmJig2Wwo1b0/arcgis/rest/services/Ladesaeulenregister/FeatureServer/0/query",
        ]
        merged: list[str] = []
        for u in [*discovered, *fallbacks]:
            if u and u not in merged:
                merged.append(u)
        self._bnetza_query_urls = merged
        self._bnetza_urls_ts = now_ts
        return list(merged)

    @staticmethod
    def _is_charge_dc(charge: dict[str, Any]) -> bool:
        return is_charge_dc(charge)

    @staticmethod
    def _cpo_matches(candidate: str, target: str) -> bool:
        return cpo_matches(candidate, target)

    async def _lookup_cpo_bnetza(
        self, lat: float, lon: float, radius_m: float, prefer_dc: bool = False
    ) -> tuple[str, bool]:
        """Fallback lookup via official Bundesnetzagentur Ladesäulenregister (Germany, free & keyless)."""
        if not (47.2 <= lat <= 55.1 and 5.8 <= lon <= 15.1):
            return ("", True)

        rad_m = max(40.0, min(250.0, float(radius_m)))
        d_lat = rad_m / 111320.0
        d_lon = rad_m / (111320.0 * max(0.2, math.cos(math.radians(lat))))
        bbox = f"{lon - d_lon:.6f},{lat - d_lat:.6f},{lon + d_lon:.6f},{lat + d_lat:.6f}"
        params = {
            "where": "1=1",
            "geometry": bbox,
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4326",
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": "*",
            "outSR": "4326",
            "resultRecordCount": "15",
            "f": "json",
        }
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        endpoints = await self._async_get_bnetza_query_urls()
        session = async_get_clientsession(self.hass)
        for ep in endpoints:
            try:
                async with session.get(ep, params=params, headers=headers, timeout=10) as resp:
                    if resp.status != 200:
                        _LOGGER.debug("EV Cockpit BNetzA endpoint HTTP %s: %s", resp.status, ep)
                        continue
                    data = await resp.json(content_type=None)
                    if not isinstance(data, dict) or data.get("error") or not isinstance(data.get("features"), list):
                        _LOGGER.debug("EV Cockpit BNetzA endpoint error payload (%s): %s", ep, (data or {}).get("error"))
                        continue
                    best_op = ""
                    best_eff_dist = float("inf")
                    best_dist = float("inf")
                    for feat in data["features"]:
                        if not isinstance(feat, dict):
                            continue
                        attrs = feat.get("attributes") if isinstance(feat.get("attributes"), dict) else {}
                        geom = feat.get("geometry") if isinstance(feat.get("geometry"), dict) else {}
                        lower_attrs = {str(k).lower(): v for k, v in attrs.items()}
                        f_lat = _safe_float(geom.get("y"))
                        f_lon = _safe_float(geom.get("x"))
                        if f_lat is None or f_lon is None:
                            f_lat = _safe_float(lower_attrs.get("breitengrad") or lower_attrs.get("lat"))
                            f_lon = _safe_float(lower_attrs.get("laengengrad") or lower_attrs.get("längengrad") or lower_attrs.get("lon"))
                        dist = self._haversine_meters(lat, lon, f_lat, f_lon) if (f_lat is not None and f_lon is not None) else rad_m
                        if dist > rad_m:
                            continue
                        raw_op = ""
                        for op_k in ("betreiber", "operator_companyname", "anzeigename", "operator"):
                            cand = str(lower_attrs.get(op_k) or "").strip()
                            if cand and cand.lower() not in ("null", "none"):
                                raw_op = cand
                                break
                        if not raw_op:
                            continue
                        parsed = self._extract_cpo_name(raw_op, allow_generic_operator=True)
                        if not parsed:
                            continue
                        art_txt = str(lower_attrs.get("art_der_ladeeinrichtung") or lower_attrs.get("ladeeinrichtung_art") or "").lower()
                        kw_val = _safe_float(
                            lower_attrs.get("nennleistung_ladeeinrichtung")
                            or lower_attrs.get("anschlussleistung")
                            or lower_attrs.get("p1")
                        ) or 0.0
                        is_fast = ("schnell" in art_txt or "dc" in art_txt or kw_val >= 45.0)
                        eff_dist = dist - (45.0 if (prefer_dc and is_fast) else 0.0)
                        if eff_dist < best_eff_dist:
                            best_eff_dist = eff_dist
                            best_dist = dist
                            best_op = parsed
                    if best_op:
                        _LOGGER.info("EV Cockpit BNetzA matched CPO '%s' at %.4f,%.4f (%.0fm)", best_op, lat, lon, best_dist)
                    else:
                        _LOGGER.debug("EV Cockpit BNetzA returned %d feature(s) with no match inside %.0fm at %.4f,%.4f", len(data["features"]), rad_m, lat, lon)
                    return (best_op, True)
            except Exception as err:
                _LOGGER.debug("EV Cockpit BNetzA CPO lookup failed (%s): %s", ep, err)
        return ("", False)

    @staticmethod
    def _is_osm_element_dc(tags: dict[str, Any]) -> bool:
        return is_osm_element_dc(tags)

    async def _lookup_cpo_overpass(
        self, lat: float, lon: float, radius_m: float = 120.0, prefer_dc: bool = False
    ) -> str:
        """Query OpenStreetMap Overpass API + Bundesnetzagentur fallback for nearby charging_station operator."""
        self._last_cpo_lookup_failed = False
        cache = self._get_cpo_cache()
        rad_int = max(40, min(250, int(round(radius_m))))
        key = f"{self._geo_cache_key(lat, lon)}:{rad_int}:{'dc' if prefer_dc else 'ac'}"
        now_ts = dt_util.utcnow().timestamp()
        cached = cache.get(key)
        if isinstance(cached, dict):
            c_val = str(cached.get("cpo") or "")
            c_ts = float(cached.get("ts") or 0.0)
            if c_val or (now_ts - c_ts) < 7 * 86400.0:
                return c_val

        query = (
            f'[out:json][timeout:8];'
            f'(node(around:{rad_int},{lat:.6f},{lon:.6f})["amenity"="charging_station"];'
            f'way(around:{rad_int},{lat:.6f},{lon:.6f})["amenity"="charging_station"];);'
            f'out center tags 12;'
        )
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        found_cpo = ""
        endpoints = (
            "https://overpass-api.de/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter",
        )
        session = async_get_clientsession(self.hass)
        last_err: str = ""
        got_ok_response = False

        for ep in endpoints:
            try:
                async with session.post(
                    ep,
                    data={"data": query},
                    headers=headers,
                    timeout=10,
                ) as resp:
                    if resp.status == 200:
                        got_ok_response = True
                        data = await resp.json()
                        elements = data.get("elements") if isinstance(data, dict) else []
                        best_el = None
                        best_eff_dist = float("inf")
                        for el in elements or []:
                            if not isinstance(el, dict):
                                continue
                            tags = el.get("tags") if isinstance(el.get("tags"), dict) else {}
                            if not any(tags.get(k) for k in ("brand", "operator", "network", "name")):
                                continue
                            center_obj = el.get("center") if isinstance(el.get("center"), dict) else {}
                            e_lat = _safe_float(el.get("lat") if el.get("lat") is not None else center_obj.get("lat"))
                            e_lon = _safe_float(el.get("lon") if el.get("lon") is not None else center_obj.get("lon"))
                            dist = self._haversine_meters(lat, lon, e_lat, e_lon) if (e_lat is not None and e_lon is not None) else 45.0
                            if dist > float(rad_int):
                                continue
                            eff_dist = dist - (45.0 if (prefer_dc and self._is_osm_element_dc(tags)) else 0.0)
                            if eff_dist < best_eff_dist:
                                best_eff_dist = eff_dist
                                best_el = tags
                        if best_el:
                            for tag_k in ("brand", "operator", "network", "name"):
                                cand = str(best_el.get(tag_k) or "").strip()
                                if cand:
                                    found_cpo = self._extract_cpo_name(cand, allow_generic_operator=(tag_k in ("brand", "operator", "network")))
                                    if found_cpo:
                                        break
                        break
                    last_err = f"HTTP {resp.status}"
            except Exception as err:
                last_err = str(err)

        bnetza_ok = False
        if not found_cpo:
            found_cpo, bnetza_ok = await self._lookup_cpo_bnetza(lat, lon, float(rad_int), prefer_dc=prefer_dc)

        if not got_ok_response and not bnetza_ok:
            self._last_cpo_lookup_failed = True
            _LOGGER.warning("EV Cockpit Overpass & BNetzA CPO lookup failed for %s: %s", key, last_err or "unknown error")
            return ""

        cache[key] = {"cpo": found_cpo, "ts": now_ts}
        if len(cache) > 500:
            for old_k in list(cache.keys())[: len(cache) - 500]:
                cache.pop(old_k, None)
        return found_cpo

    def _lookup_known_local_cpo(
        self,
        charge: dict[str, Any],
        la: float | None,
        lo: float | None,
        addr_hint: str,
    ) -> str:
        """Propagate an already-known CPO from sibling charges when address CPO is unique or GPS is close."""
        norm_addr = re.sub(r"\s+", " ", str(addr_hint or "").strip().lower())
        cur_id = str(charge.get("id") or charge.get("ts") or "")
        cur_is_dc = self._is_charge_dc(charge)
        cur_has_type = bool(charge.get("type") or _safe_float(charge.get("peakKw")))

        addr_cpos: set[str] = set()
        all_addr_cpos: set[str] = set()
        gps_candidates: list[tuple[float, str, bool, bool]] = []

        for other in self.storage.charges:
            if not isinstance(other, dict) or other is charge:
                continue
            o_id = str(other.get("id") or other.get("ts") or "")
            if cur_id and o_id == cur_id:
                continue
            if other.get("isHome"):
                continue
            o_cpo = (
                self._extract_cpo_name(other.get("cpo"), allow_generic_operator=True)
                or self._extract_cpo_name(other.get("location"))
            )
            if not o_cpo:
                continue

            o_is_dc = self._is_charge_dc(other)
            o_has_type = bool(other.get("type") or _safe_float(other.get("peakKw")))
            type_compatible = (not cur_has_type) or (not o_has_type) or (cur_is_dc == o_is_dc)

            o_addr = re.sub(r"\s+", " ", str(other.get("stationAddress") or "").strip().lower())
            o_loc = re.sub(r"\s+", " ", str(other.get("location") or "").strip().lower())
            if len(norm_addr) >= 5 and (norm_addr == o_addr or norm_addr == o_loc):
                all_addr_cpos.add(o_cpo)
                if type_compatible:
                    addr_cpos.add(o_cpo)

            if la is not None and lo is not None:
                o_la = _safe_float(other.get("lat"))
                o_lo = _safe_float(other.get("lon"))
                if o_la is not None and o_lo is not None:
                    d_m = self._haversine_meters(la, lo, o_la, o_lo)
                    gps_candidates.append((d_m, o_cpo, type_compatible, o_is_dc))

        if len(addr_cpos) == 1 and len(all_addr_cpos) == 1:
            return next(iter(addr_cpos))

        # Multi-CPO address -> require tight GPS proximity & matching AC/DC class
        max_gps_m = 25.0 if len(all_addr_cpos) > 1 else 65.0
        best_cpo = ""
        best_dist = float("inf")
        for d_m, o_cpo, type_compatible, _ in gps_candidates:
            if not type_compatible:
                continue
            if d_m <= max_gps_m and d_m < best_dist:
                best_dist = d_m
                best_cpo = o_cpo
        return best_cpo

    async def _lookup_cpo_station_near(
        self,
        lat: float,
        lon: float,
        target_cpo: str,
        radius_m: float = 1500.0,
        prefer_dc: bool = False,
    ) -> dict[str, Any] | None:
        """Find the nearest charging station matching target_cpo near (lat, lon) via Overpass + BNetzA."""
        tgt = str(target_cpo or "").strip()
        if not tgt:
            return None
        rad_int = max(150, min(5000, int(round(radius_m))))
        headers = {
            "Accept": "application/json",
            "User-Agent": f"HomeAssistant-EV-Cockpit/{VERSION} (https://github.com/mrtzjpg/EV-Cockpit)",
        }
        session = async_get_clientsession(self.hass)

        query = (
            f'[out:json][timeout:10];'
            f'(node(around:{rad_int},{lat:.6f},{lon:.6f})["amenity"="charging_station"];'
            f'way(around:{rad_int},{lat:.6f},{lon:.6f})["amenity"="charging_station"];);'
            f'out center tags 30;'
        )
        best_match: dict[str, Any] | None = None
        best_eff = float("inf")

        for ep in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
            try:
                async with session.post(ep, data={"data": query}, headers=headers, timeout=12) as resp:
                    if resp.status != 200:
                        continue
                    data = await resp.json()
                    for el in (data.get("elements") if isinstance(data, dict) else []) or []:
                        if not isinstance(el, dict):
                            continue
                        tags = el.get("tags") if isinstance(el.get("tags"), dict) else {}
                        matched_cpo = ""
                        for tag_k in ("brand", "operator", "network", "name"):
                            raw_t = str(tags.get(tag_k) or "").strip()
                            if not raw_t:
                                continue
                            parsed_t = self._extract_cpo_name(raw_t, allow_generic_operator=(tag_k in ("brand", "operator", "network")))
                            if self._cpo_matches(parsed_t or raw_t, tgt):
                                matched_cpo = parsed_t or tgt
                                break
                        if not matched_cpo:
                            continue
                        center_obj = el.get("center") if isinstance(el.get("center"), dict) else {}
                        e_lat = _safe_float(el.get("lat") if el.get("lat") is not None else center_obj.get("lat"))
                        e_lon = _safe_float(el.get("lon") if el.get("lon") is not None else center_obj.get("lon"))
                        if e_lat is None or e_lon is None:
                            continue
                        dist = self._haversine_meters(lat, lon, e_lat, e_lon)
                        if dist > float(rad_int):
                            continue
                        eff = dist - (60.0 if (prefer_dc and self._is_osm_element_dc(tags)) else 0.0)
                        if eff < best_eff:
                            best_eff = eff
                            street = str(tags.get("addr:street") or "").strip()
                            house = str(tags.get("addr:housenumber") or "").strip()
                            city = str(tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village") or "").strip()
                            st_part = f"{street} {house}".strip() if street else ""
                            addr_str = f"{st_part}, {city}" if (st_part and city) else (st_part or city)
                            best_match = {
                                "lat": round(e_lat, 5),
                                "lon": round(e_lon, 5),
                                "cpo": matched_cpo,
                                "address": addr_str,
                                "city": city,
                            }
                    break
            except Exception as err:
                _LOGGER.debug("EV Cockpit Overpass CPO-station search failed (%s): %s", ep, err)

        if best_match:
            return best_match

        if 47.2 <= lat <= 55.1 and 5.8 <= lon <= 15.1:
            rad_m = float(rad_int)
            d_lat = rad_m / 111320.0
            d_lon = rad_m / (111320.0 * max(0.2, math.cos(math.radians(lat))))
            bbox = f"{lon - d_lon:.6f},{lat - d_lat:.6f},{lon + d_lon:.6f},{lat + d_lat:.6f}"
            params = {
                "where": "1=1",
                "geometry": bbox,
                "geometryType": "esriGeometryEnvelope",
                "inSR": "4326",
                "spatialRel": "esriSpatialRelIntersects",
                "outFields": "*",
                "outSR": "4326",
                "resultRecordCount": "50",
                "f": "json",
            }
            for ep in await self._async_get_bnetza_query_urls():
                try:
                    async with session.get(ep, params=params, headers=headers, timeout=12) as resp:
                        if resp.status != 200:
                            continue
                        data = await resp.json(content_type=None)
                        if not isinstance(data, dict) or data.get("error") or not isinstance(data.get("features"), list):
                            continue
                        for feat in data["features"]:
                            if not isinstance(feat, dict):
                                continue
                            attrs = feat.get("attributes") if isinstance(feat.get("attributes"), dict) else {}
                            geom = feat.get("geometry") if isinstance(feat.get("geometry"), dict) else {}
                            la_attrs = {str(k).lower(): v for k, v in attrs.items()}
                            raw_op = ""
                            for op_k in ("betreiber", "operator_companyname", "anzeigename", "operator"):
                                cand = str(la_attrs.get(op_k) or "").strip()
                                if cand and cand.lower() not in ("null", "none"):
                                    raw_op = cand
                                    break
                            if not raw_op:
                                continue
                            parsed_op = self._extract_cpo_name(raw_op, allow_generic_operator=True)
                            if not self._cpo_matches(parsed_op or raw_op, tgt):
                                continue
                            f_lat = _safe_float(geom.get("y")) or _safe_float(la_attrs.get("breitengrad") or la_attrs.get("lat"))
                            f_lon = _safe_float(geom.get("x")) or _safe_float(la_attrs.get("laengengrad") or la_attrs.get("längengrad") or la_attrs.get("lon"))
                            if f_lat is None or f_lon is None:
                                continue
                            dist = self._haversine_meters(lat, lon, f_lat, f_lon)
                            if dist > rad_m:
                                continue
                            art_txt = str(la_attrs.get("art_der_ladeeinrichtung") or la_attrs.get("ladeeinrichtung_art") or "").lower()
                            kw_val = _safe_float(la_attrs.get("nennleistung_ladeeinrichtung") or la_attrs.get("anschlussleistung")) or 0.0
                            is_fast = ("schnell" in art_txt or "dc" in art_txt or kw_val >= 45.0)
                            eff = dist - (60.0 if (prefer_dc and is_fast) else 0.0)
                            if eff < best_eff:
                                best_eff = eff
                                street = str(la_attrs.get("strasse") or la_attrs.get("straße") or "").strip()
                                house = str(la_attrs.get("hausnummer") or "").strip()
                                city = str(la_attrs.get("ort") or "").strip()
                                st_part = f"{street} {house}".strip() if street else ""
                                addr_str = f"{st_part}, {city}" if (st_part and city) else (st_part or city)
                                best_match = {
                                    "lat": round(f_lat, 5),
                                    "lon": round(f_lon, 5),
                                    "cpo": parsed_op or tgt,
                                    "address": addr_str,
                                    "city": city,
                                }
                        break
                except Exception as err:
                    _LOGGER.debug("EV Cockpit BNetzA CPO-station search failed (%s): %s", ep, err)
        return best_match

    def _infer_charge_coords_from_trips(self, charge: dict[str, Any]) -> tuple[float, float] | None:
        """Recover GPS coordinates for a charge from the closest trip ending before or starting after it."""
        ts_ms = int(charge.get("ts") or 0)
        if ts_ms <= 0 and charge.get("date"):
            dt_parsed = _parse_iso_to_dt(f"{charge['date']}T{charge.get('time') or '12:00'}:00")
            if dt_parsed:
                ts_ms = int(dt_parsed.timestamp() * 1000)
        if ts_ms <= 0:
            return None
        dur_min = max(1.0, float(charge.get("duration") or 1.0))
        end_ms = int(charge.get("endTs") or 0)
        if end_ms <= ts_ms:
            end_ms = int(ts_ms + dur_min * 60000)

        best_coords: tuple[float, float] | None = None
        best_gap_ms = float("inf")

        for tr in self.storage.trips:
            trk = tr.get("track")
            if not isinstance(trk, list) or len(trk) < 2:
                continue
            t_start_ms = int(tr.get("ts") or 0)
            if t_start_ms <= 0:
                continue
            t_dur_min = max(1, int(tr.get("duration") or 0))
            t_end_ms = int(tr.get("endTs") or 0)
            if t_end_ms <= t_start_ms:
                t_end_ms = t_start_ms + t_dur_min * 60000

            # Trip ending in [-30 min, +12 h] before charge started -> destination of trip = charge location
            delta_before = ts_ms - t_end_ms
            if -30 * 60000 <= delta_before <= 12 * 3600000:
                pt = trk[-1]
                if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                    p_lat = _safe_float(pt[0])
                    p_lon = _safe_float(pt[1])
                    if p_lat is not None and p_lon is not None and abs(delta_before) < best_gap_ms:
                        best_gap_ms = abs(delta_before)
                        best_coords = (round(p_lat, 5), round(p_lon, 5))

            # Trip starting in [-30 min, +24 h] after charge ended -> origin of next trip = charge location
            delta_after = t_start_ms - end_ms
            if -30 * 60000 <= delta_after <= 24 * 3600000:
                pt = trk[0]
                if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                    p_lat = _safe_float(pt[0])
                    p_lon = _safe_float(pt[1])
                    if p_lat is not None and p_lon is not None and abs(delta_after) < best_gap_ms:
                        best_gap_ms = abs(delta_after)
                        best_coords = (round(p_lat, 5), round(p_lon, 5))

        return best_coords
