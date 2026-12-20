"""Pure EV Wrapped Explorer, Long-Distance & Vacation Detection logic (0 HA imports)."""
from __future__ import annotations

import re
from collections import Counter
from datetime import date
from typing import Any

from . import safe_float
from .naming_math import geo_cache_key, is_placeholder_place
from .trip_math import haversine_meters

LONG_TRIP_KM_METRIC = 100.0
LONG_TRIP_KM_IMPERIAL = 96.56064  # 60 miles
HOME_RADIUS_KM = 25.0
VACATION_MIN_AWAY_KM = 75.0
VACATION_MIN_TRIP_KM = 100.0
VACATION_MAX_NIGHTS = 45

_STREET_RE = re.compile(
    r"(?:\b\d+[a-z]?\b|\bstr\.|\bstraße\b|\bstrasse\b|\bweg\b|\ballee\b|\bplatz\b|\bring\b|\bgasse\b|\broad\b|\bstreet\b|\bave\.?\b|\bblvd\.?\b|\bdrive\b|\blane\b)",
    re.IGNORECASE,
)


def _row_date_str(row: dict[str, Any]) -> str:
    raw = str(row.get("date") or row.get("ts") or row.get("startTime") or "").strip()
    if len(raw) >= 10 and raw[4] == "-" and raw[7] == "-":
        return raw[:10]
    return ""


def _parse_iso_date(s: str) -> date | None:
    if len(s) != 10:
        return None
    try:
        return date(int(s[:4]), int(s[5:7]), int(s[8:10]))
    except ValueError:
        return None


def _row_ts_ms(row: dict[str, Any]) -> int:
    for k in ("ts_ms", "startTs", "ts", "startTimeMs"):
        v = row.get(k)
        if isinstance(v, (int, float)):
            return int(v)
    return 0


def _trip_endpoints(trip: dict[str, Any]) -> tuple[tuple[float, float] | None, tuple[float, float] | None]:
    trk = trip.get("track") if isinstance(trip.get("track"), list) else []
    pts: list[tuple[float, float]] = []
    for pt in trk:
        if isinstance(pt, (list, tuple)) and len(pt) >= 2:
            la, lo = safe_float(pt[0]), safe_float(pt[1])
            if la is not None and lo is not None:
                pts.append((la, lo))
    if not pts:
        return None, None
    return pts[0], pts[-1]


def _clean_city_label(raw: Any) -> str:
    s = str(raw or "").strip()
    if not s or is_placeholder_place(s):
        return ""
    if "," in s:
        s = s.split(",")[-1].strip()
    s = re.sub(r"^\d{4,5}\s+", "", s).strip()
    if not s or _STREET_RE.search(s):
        return ""
    if s.lower() in ("home", "zuhause", "domicile", "casa"):
        return ""
    return s[:36]


def _geo_lookup(lat: float | None, lon: float | None, geo_cache: dict[str, dict[str, str]] | None) -> dict[str, str] | None:
    if not geo_cache or lat is None or lon is None:
        return None
    hit = geo_cache.get(geo_cache_key(lat, lon))
    return hit if isinstance(hit, dict) else None


def _dist_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    return haversine_meters(lat1, lon1, lat2, lon2) / 1000.0


def _infer_home_coords(
    trips: list[dict[str, Any]],
    home_lat: float | None,
    home_lon: float | None,
) -> tuple[float | None, float | None]:
    if home_lat is not None and home_lon is not None:
        return home_lat, home_lon
    cluster: Counter[tuple[float, float]] = Counter()
    sums: dict[tuple[float, float], list[float]] = {}
    for t in trips:
        sp, ep = _trip_endpoints(t)
        for pt in (sp, ep):
            if pt is None:
                continue
            key = (round(pt[0] / 0.05) * 0.05, round(pt[1] / 0.05) * 0.05)
            cluster[key] += 1
            acc = sums.setdefault(key, [0.0, 0.0, 0.0])
            acc[0] += pt[0]
            acc[1] += pt[1]
            acc[2] += 1.0
    if not cluster:
        return None, None
    best_key, best_cnt = cluster.most_common(1)[0]
    if best_cnt < 2:
        return None, None
    s = sums[best_key]
    return s[0] / s[2], s[1] / s[2]


def _resolve_point_meta(
    trip: dict[str, Any],
    side: str,
    pt: tuple[float, float] | None,
    geo_cache: dict[str, dict[str, str]] | None,
) -> tuple[str, str, str]:
    """Return (city, country_code, state) for 'start' or 'end' of a trip."""
    city = str(trip.get(f"{side}City") or "").strip()
    cc = str(trip.get(f"{side}Country") or "").strip().upper()[:2]
    state = str(trip.get(f"{side}State") or "").strip()
    if pt is not None:
        g = _geo_lookup(pt[0], pt[1], geo_cache)
        if g:
            if not city:
                city = str(g.get("city") or "").strip()
            if not cc:
                cc = str(g.get("country_code") or "").strip().upper()[:2]
            if not state:
                state = str(g.get("state") or "").strip()
    if not city:
        raw_lbl = trip.get("from") if side == "start" else trip.get("to")
        city = _clean_city_label(raw_lbl)
    return city[:36], cc, state[:40]


def _detect_vacations_no_gps(
    ordered: list[dict[str, Any]],
    *,
    home_country: str,
    long_threshold_km: float,
) -> list[dict[str, Any]]:
    vacations: list[dict[str, Any]] = []
    active: dict[str, Any] | None = None
    for t in ordered:
        ds = _row_date_str(t)
        dt = _parse_iso_date(ds)
        if dt is None:
            continue
        km = safe_float(t.get("km")) or 0.0
        frm = _clean_city_label(t.get("startCity") or t.get("from"))
        to = _clean_city_label(t.get("endCity") or t.get("to"))
        cc = str(t.get("endCountry") or "").strip().upper()[:2]
        if active is None:
            if km >= long_threshold_km and frm and to and frm.lower() != to.lower():
                active = {
                    "origin": frm.lower(),
                    "start_date": ds,
                    "start_dt": dt,
                    "destination": to,
                    "country_code": cc,
                    "total_km": km,
                    "max_km": km,
                    "trips_count": 1,
                }
        else:
            active["total_km"] += km
            active["trips_count"] += 1
            if km > active["max_km"] and to and to.lower() != active["origin"]:
                active["max_km"] = km
                active["destination"] = to
                if cc:
                    active["country_code"] = cc
            if to and to.lower() == active["origin"] and km >= long_threshold_km * 0.75:
                nights = (dt - active["start_dt"]).days
                if 1 <= nights <= VACATION_MAX_NIGHTS:
                    dest_cc = active["country_code"]
                    vacations.append({
                        "destination": active["destination"],
                        "country_code": dest_cc,
                        "start_date": active["start_date"],
                        "end_date": ds,
                        "nights": nights,
                        "total_km": round(active["total_km"], 1),
                        "max_dist_km": round(active["max_km"], 1),
                        "trips_count": active["trips_count"],
                        "is_abroad": bool(dest_cc and home_country and dest_cc != home_country),
                    })
                active = None
            elif (dt - active["start_dt"]).days > VACATION_MAX_NIGHTS:
                active = None
    return vacations


def detect_vacations(
    trips: list[dict[str, Any]],
    *,
    home_lat: float | None = None,
    home_lon: float | None = None,
    home_country: str = "",
    geo_cache: dict[str, dict[str, str]] | None = None,
    long_threshold_km: float = LONG_TRIP_KM_METRIC,
) -> dict[str, Any]:
    """Detect overnight vacations/getaways (away >= 1 night + long distance)."""
    ordered = sorted(
        [t for t in trips if isinstance(t, dict) and _parse_iso_date(_row_date_str(t)) is not None],
        key=lambda t: (_row_date_str(t), _row_ts_ms(t)),
    )
    h_lat, h_lon = _infer_home_coords(ordered, home_lat, home_lon)
    h_cc = str(home_country or "").strip().upper()[:2]

    vacations: list[dict[str, Any]] = []
    if h_lat is None or h_lon is None:
        vacations = _detect_vacations_no_gps(ordered, home_country=h_cc, long_threshold_km=long_threshold_km)
    else:
        has_any_gps = any(_trip_endpoints(t)[1] is not None for t in ordered)
        if not has_any_gps:
            vacations = _detect_vacations_no_gps(ordered, home_country=h_cc, long_threshold_km=long_threshold_km)
        else:
            active: dict[str, Any] | None = None
            for t in ordered:
                ds = _row_date_str(t)
                dt = _parse_iso_date(ds)
                if dt is None:
                    continue
                km = safe_float(t.get("km")) or 0.0
                sp, ep = _trip_endpoints(t)
                if ep is None:
                    if active is not None:
                        active["total_km"] += km
                        active["trips_count"] += 1
                    continue
                d_end = _dist_km(h_lat, h_lon, ep[0], ep[1])
                d_start = _dist_km(h_lat, h_lon, sp[0], sp[1]) if sp is not None else d_end
                e_city, e_cc, _ = _resolve_point_meta(t, "end", ep, geo_cache)

                if active is None:
                    if d_end > HOME_RADIUS_KM or (km >= long_threshold_km and d_start <= HOME_RADIUS_KM):
                        active = {
                            "start_date": ds,
                            "start_dt": dt,
                            "destination": e_city,
                            "country_code": e_cc,
                            "max_dist_km": max(d_end, d_start),
                            "max_leg_km": km,
                            "total_km": km,
                            "trips_count": 1,
                        }
                else:
                    active["total_km"] += km
                    active["trips_count"] += 1
                    if km > active["max_leg_km"]:
                        active["max_leg_km"] = km
                    if d_end > active["max_dist_km"]:
                        active["max_dist_km"] = d_end
                        if e_city:
                            active["destination"] = e_city
                        if e_cc:
                            active["country_code"] = e_cc
                    if d_end <= HOME_RADIUS_KM:
                        nights = (dt - active["start_dt"]).days
                        qualifies = (
                            1 <= nights <= VACATION_MAX_NIGHTS
                            and (
                                active["max_dist_km"] >= VACATION_MIN_AWAY_KM
                                or active["max_leg_km"] >= VACATION_MIN_TRIP_KM
                                or (active["total_km"] >= 200.0 and active["max_dist_km"] >= 55.0)
                            )
                        )
                        if qualifies:
                            dest_cc = active["country_code"]
                            vacations.append({
                                "destination": active["destination"] or "–",
                                "country_code": dest_cc,
                                "start_date": active["start_date"],
                                "end_date": ds,
                                "nights": nights,
                                "total_km": round(active["total_km"], 1),
                                "max_dist_km": round(active["max_dist_km"], 1),
                                "trips_count": active["trips_count"],
                                "is_abroad": bool(dest_cc and h_cc and dest_cc != h_cc),
                            })
                        active = None
                    elif (dt - active["start_dt"]).days > VACATION_MAX_NIGHTS:
                        active = None

    longest = max(vacations, key=lambda v: (v["nights"], v["total_km"])) if vacations else None
    return {
        "count": len(vacations),
        "total_nights": sum(int(v["nights"]) for v in vacations),
        "total_km": round(sum(float(v["total_km"]) for v in vacations), 1),
        "longest": longest,
        "items": vacations[:5],
    }


def compute_explorer_summary(
    trips: list[dict[str, Any]],
    charges: list[dict[str, Any]] | None = None,
    *,
    home_lat: float | None = None,
    home_lon: float | None = None,
    home_country: str = "",
    geo_cache: dict[str, dict[str, str]] | None = None,
    is_imperial: bool = False,
) -> dict[str, Any]:
    """Compute visited cities, countries, states, long-distance trips, farthest point & vacations."""
    long_thr = LONG_TRIP_KM_IMPERIAL if is_imperial else LONG_TRIP_KM_METRIC
    h_lat, h_lon = _infer_home_coords(trips, home_lat, home_lon)

    cities_display: dict[str, str] = {}
    city_counts: Counter[str] = Counter()
    start_city_counts: Counter[str] = Counter()
    countries_set: set[str] = set()
    states_display: dict[str, str] = {}

    def _add_city(raw_city: str, *, is_start: bool = False) -> None:
        c = _clean_city_label(raw_city)
        if not c:
            return
        k = c.lower()
        cities_display.setdefault(k, c)
        city_counts[k] += 1
        if is_start:
            start_city_counts[k] += 1

    def _add_meta(cc: str, st: str) -> None:
        cc_u = str(cc or "").strip().upper()[:2]
        if len(cc_u) == 2 and cc_u.isalpha():
            countries_set.add(cc_u)
        st_s = str(st or "").strip()
        if st_s:
            states_display.setdefault(st_s.lower(), st_s[:40])

    farthest: dict[str, Any] | None = None

    def _check_farthest(pt: tuple[float, float] | None, place: str, cc: str, ds: str) -> None:
        nonlocal farthest
        if pt is None or h_lat is None or h_lon is None:
            return
        d_km = _dist_km(h_lat, h_lon, pt[0], pt[1])
        if d_km < 15.0:
            return
        if farthest is None or d_km > farthest["km"]:
            farthest = {"km": round(d_km, 1), "place": place[:36], "country_code": cc, "date": ds}

    long_trips: list[dict[str, Any]] = []
    total_km_all = 0.0

    for t in trips:
        if not isinstance(t, dict):
            continue
        ds = _row_date_str(t)
        km = safe_float(t.get("km")) or 0.0
        total_km_all += km
        if km >= long_thr:
            long_trips.append(t)

        sp, ep = _trip_endpoints(t)
        s_city, s_cc, s_state = _resolve_point_meta(t, "start", sp, geo_cache)
        e_city, e_cc, e_state = _resolve_point_meta(t, "end", ep, geo_cache)
        _add_city(s_city, is_start=True)
        _add_city(e_city, is_start=False)
        _add_meta(s_cc, s_state)
        _add_meta(e_cc, e_state)
        _check_farthest(sp, s_city or _clean_city_label(t.get("from")), s_cc, ds)
        _check_farthest(ep, e_city or _clean_city_label(t.get("to")), e_cc, ds)

        for lg in (t.get("legs") or []):
            if not isinstance(lg, dict):
                continue
            lsp, lep = _trip_endpoints(lg)
            lc_s, lcc_s, lst_s = _resolve_point_meta(lg, "start", lsp, geo_cache)
            lc_e, lcc_e, lst_e = _resolve_point_meta(lg, "end", lep, geo_cache)
            _add_city(lc_s)
            _add_city(lc_e)
            _add_meta(lcc_s, lst_s)
            _add_meta(lcc_e, lst_e)
            _check_farthest(lep, lc_e, lcc_e, _row_date_str(lg) or ds)

        for st in (t.get("stops") or []):
            if not isinstance(st, dict):
                continue
            sla, slo = safe_float(st.get("lat")), safe_float(st.get("lon"))
            sg = _geo_lookup(sla, slo, geo_cache)
            scity = str((sg or {}).get("city") or "").strip() or _clean_city_label(st.get("location"))
            scc = str((sg or {}).get("country_code") or "").strip().upper()[:2]
            sst = str((sg or {}).get("state") or "").strip()
            _add_city(scity)
            _add_meta(scc, sst)
            if sla is not None and slo is not None:
                _check_farthest((sla, slo), scity, scc, ds)

    for ch in (charges or []):
        if not isinstance(ch, dict):
            continue
        cla, clo = safe_float(ch.get("lat")), safe_float(ch.get("lon"))
        cg = _geo_lookup(cla, clo, geo_cache)
        if cg:
            ccity = str(cg.get("city") or "").strip()
            ccc = str(cg.get("country_code") or "").strip().upper()[:2]
            cst = str(cg.get("state") or "").strip()
            _add_city(ccity)
            _add_meta(ccc, cst)
            if cla is not None and clo is not None:
                _check_farthest((cla, clo), ccity, ccc, _row_date_str(ch))

    home_geo = _geo_lookup(h_lat, h_lon, geo_cache)
    home_city_key = str((home_geo or {}).get("city") or "").strip().lower()
    if not home_city_key and start_city_counts:
        home_city_key = start_city_counts.most_common(1)[0][0]

    top_cities = [
        {"name": cities_display[k], "count": c}
        for k, c in city_counts.most_common(10)
        if k != home_city_key
    ][:5]

    long_km_sum = round(sum(safe_float(t.get("km")) or 0.0 for t in long_trips), 1)
    longest_rt = None
    if long_trips:
        lt = max(long_trips, key=lambda x: safe_float(x.get("km")) or 0.0)
        stops = lt.get("stops") if isinstance(lt.get("stops"), list) else []
        ch_stops = sum(1 for st in stops if isinstance(st, dict) and st.get("type") == "charge")
        longest_rt = {
            "km": round(safe_float(lt.get("km")) or 0.0, 1),
            "from": str(lt.get("from") or "").strip()[:36],
            "to": str(lt.get("to") or "").strip()[:36],
            "charge_stops": ch_stops,
            "date": _row_date_str(lt),
        }

    vacations = detect_vacations(
        trips,
        home_lat=h_lat,
        home_lon=h_lon,
        home_country=home_country,
        geo_cache=geo_cache,
        long_threshold_km=long_thr,
    )

    countries_sorted = sorted(countries_set)
    states_sorted = sorted(states_display.values())
    return {
        "cities_count": len(cities_display),
        "top_cities": top_cities,
        "countries_count": len(countries_sorted),
        "countries": countries_sorted,
        "states_count": len(states_sorted),
        "states": states_sorted[:6],
        "long_trips": {
            "count": len(long_trips),
            "total_km": long_km_sum,
            "share_of_km_pct": round(long_km_sum / total_km_all * 100.0) if total_km_all > 0 else 0,
            "threshold_km": round(long_thr),
            "longest_roadtrip": longest_rt,
        },
        "farthest_from_home": farthest,
        "vacations": vacations,
    }
