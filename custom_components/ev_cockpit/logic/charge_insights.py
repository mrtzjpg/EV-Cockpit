"""Pure analytics for charge cycles, temp-range curves, battery hygiene & recurring routes (0 HA imports)."""
from __future__ import annotations

import math
from typing import Any

from . import safe_float

_TEMP_BANDS: tuple[tuple[str, float | None, float | None, float], ...] = (
    ("freezing", None, 0.0, 1.26),
    ("cold", 0.0, 8.0, 1.16),
    ("cool", 8.0, 16.0, 1.07),
    ("mild", 16.0, 24.0, 1.00),
    ("hot", 24.0, None, 1.06),
)

_GENERIC_PLACE_NAMES = frozenset(
    {
        "",
        "unbekannt",
        "unknown",
        "fahrt",
        "trip",
        "none",
        "null",
        "-",
        "–",
    }
)


def _ts_ms(item: dict[str, Any] | None) -> float:
    if not isinstance(item, dict):
        return 0.0
    raw = safe_float(item.get("ts"))
    if raw is None or raw <= 0:
        return 0.0
    return raw * 1000.0 if raw < 1e12 else raw


def _charge_end_ms(charge: dict[str, Any]) -> float:
    start_ms = _ts_ms(charge)
    end_raw = safe_float(charge.get("endTs"))
    if end_raw is not None and end_raw > 0:
        end_ms = end_raw * 1000.0 if end_raw < 1e12 else end_raw
        if end_ms >= start_ms:
            return end_ms
    dur_min = max(0.0, safe_float(charge.get("duration")) or 0.0)
    return start_ms + dur_min * 60_000.0


def _trip_temp_c(trip: dict[str, Any]) -> float | None:
    t = safe_float(trip.get("ambientTempC"))
    if t is None:
        t = safe_float(trip.get("tempC"))
    if t is None or not (-40.0 <= t <= 55.0):
        return None
    return t


def _trip_cons(trip: dict[str, Any]) -> float | None:
    adj = safe_float(trip.get("elevAdjustedCons"))
    if adj is not None and 6.0 <= adj <= 55.0:
        return adj
    raw = safe_float(trip.get("consumption"))
    if raw is not None and 6.0 <= raw <= 55.0:
        return raw
    km = safe_float(trip.get("km")) or 0.0
    kwh = safe_float(trip.get("kwh")) or 0.0
    if km >= 1.0 and kwh > 0.0:
        val = (kwh / km) * 100.0
        if 6.0 <= val <= 55.0:
            return val
    return None


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def _trip_endpoints(trip: dict[str, Any]) -> tuple[tuple[float, float] | None, tuple[float, float] | None]:
    slat = safe_float(trip.get("startLat"))
    slon = safe_float(trip.get("startLon"))
    if slat is None or slon is None:
        slat = safe_float(trip.get("start_lat"))
        slon = safe_float(trip.get("start_lon"))
    elat = safe_float(trip.get("endLat"))
    elon = safe_float(trip.get("endLon"))
    if elat is None or elon is None:
        elat = safe_float(trip.get("end_lat"))
        elon = safe_float(trip.get("end_lon"))
    track = trip.get("track")
    if (slat is None or slon is None) and isinstance(track, list) and len(track) >= 2:
        p0 = track[0]
        if isinstance(p0, (list, tuple)) and len(p0) >= 2:
            slat, slon = safe_float(p0[0]), safe_float(p0[1])
        elif isinstance(p0, dict):
            slat, slon = safe_float(p0.get("lat")), safe_float(p0.get("lon"))
    if (elat is None or elon is None) and isinstance(track, list) and len(track) >= 2:
        p1 = track[-1]
        if isinstance(p1, (list, tuple)) and len(p1) >= 2:
            elat, elon = safe_float(p1[0]), safe_float(p1[1])
        elif isinstance(p1, dict):
            elat, elon = safe_float(p1.get("lat")), safe_float(p1.get("lon"))
    start = (slat, slon) if (slat is not None and slon is not None) else None
    end = (elat, elon) if (elat is not None and elon is not None) else None
    return start, end


def _temp_band_key(temp_c: float) -> str:
    if temp_c < 0.0:
        return "freezing"
    if temp_c < 8.0:
        return "cold"
    if temp_c < 16.0:
        return "cool"
    if temp_c <= 24.0:
        return "mild"
    return "hot"


def _summarize_window_trips(
    trips: list[dict[str, Any]],
    climate_sessions: list[dict[str, Any]],
    start_ms: float,
    end_ms: float | None,
    soc_start: float | None,
    soc_end: float | None,
    battery_capacity_kwh: float,
) -> dict[str, Any]:
    km = 0.0
    kwh_driven = 0.0
    trips_count = 0
    temp_num = 0.0
    temp_den = 0.0
    spd_km = 0.0
    spd_h = 0.0
    for tr in trips:
        tms = _ts_ms(tr)
        if tms <= start_ms:
            continue
        if end_ms is not None and tms > end_ms:
            continue
        dist = max(0.0, safe_float(tr.get("km")) or 0.0)
        ekwh = max(0.0, safe_float(tr.get("kwh")) or 0.0)
        km += dist
        kwh_driven += ekwh
        trips_count += 1
        if dist > 0.0:
            dur_min = max(0.0, safe_float(tr.get("duration")) or 0.0)
            if dur_min >= 1.0:
                dur_h = dur_min / 60.0
                if 5.0 <= (dist / dur_h) <= 200.0:
                    spd_km += dist
                    spd_h += dur_h
            else:
                trip_spd = safe_float(tr.get("avgSpeedKmh"))
                if trip_spd is None:
                    trip_spd = safe_float(tr.get("avg_speed_kmh"))
                if trip_spd is not None and 5.0 <= trip_spd <= 200.0:
                    spd_km += dist
                    spd_h += dist / trip_spd
        tc = _trip_temp_c(tr)
        if tc is not None and dist > 0.0:
            temp_num += tc * dist
            temp_den += dist

    climate_kwh = 0.0
    for cs in climate_sessions:
        if not isinstance(cs, dict) or cs.get("gridPowered"):
            continue
        cms = _ts_ms(cs)
        if cms <= start_ms:
            continue
        if end_ms is not None and cms > end_ms:
            continue
        climate_kwh += max(0.0, safe_float(cs.get("kwh")) or 0.0)

    real_cons: float | None = None
    if km >= 3.0 and kwh_driven > 0.0:
        cand = (kwh_driven / km) * 100.0
        if 6.0 <= cand <= 55.0:
            real_cons = round(cand, 1)

    est_full_range_km: int | None = None
    cap = max(10.0, float(battery_capacity_kwh or 77.0))
    if km >= 10.0 and real_cons is not None and 8.0 <= real_cons <= 45.0:
        est_full_range_km = round(cap / (real_cons / 100.0))

    soc_used: float | None = None
    if soc_start is not None and soc_end is not None:
        soc_used = round(max(0.0, soc_start - soc_end), 1)

    avg_speed_kmh = round(spd_km / spd_h, 1) if (spd_km >= 1.0 and spd_h > 0.0) else None

    return {
        "km": round(km, 1),
        "trips_count": trips_count,
        "kwh_driven": round(kwh_driven, 2),
        "real_cons_kwh_100": real_cons,
        "climate_kwh": round(climate_kwh, 2),
        "avg_temp_c": round(temp_num / temp_den, 1) if temp_den > 0.0 else None,
        "avg_speed_kmh": avg_speed_kmh,
        "soc_used": soc_used,
        "est_full_range_km": est_full_range_km,
    }


def compute_charge_cycles(
    charges: list[dict[str, Any]],
    trips: list[dict[str, Any]],
    climate_sessions: list[dict[str, Any]] | None = None,
    *,
    current_soc: float | None = None,
    battery_capacity_kwh: float = 77.0,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Compute ongoing 'since last charge' cycle and historical charge-to-charge cycles."""
    clim = climate_sessions if isinstance(climate_sessions, list) else []
    real_charges = []
    for c in charges or []:
        if not isinstance(c, dict):
            continue
        ts_val = _ts_ms(c)
        if ts_val <= 0:
            continue
        kwh = safe_float(c.get("kwh")) or 0.0
        s0 = safe_float(c.get("socStart"))
        s1 = safe_float(c.get("socEnd"))
        gain = (s1 - s0) if (s0 is not None and s1 is not None) else 0.0
        if kwh >= 1.5 or gain >= 2.0:
            real_charges.append(c)

    real_charges.sort(key=_ts_ms)
    if not real_charges:
        return {"since_last_charge": {"has_data": False}, "history": [], "by_charge_id": {}}

    cap = max(10.0, float(battery_capacity_kwh or 77.0))
    min_major_kwh = max(8.0, 0.12 * cap)
    min_major_soc = 12.0
    max_merge_gap_ms = 36.0 * 3_600_000.0
    max_merge_trip_km = 40.0

    def _trips_km_between(t_start_ms: float, t_end_ms: float) -> float:
        total = 0.0
        for tr in trips or []:
            tms = _ts_ms(tr)
            if t_start_ms < tms <= t_end_ms:
                total += max(0.0, safe_float(tr.get("km")) or 0.0)
        return total

    episodes: list[dict[str, Any]] = []
    for chg in real_charges:
        c_ts = _ts_ms(chg)
        c_end = _charge_end_ms(chg)
        c_id = str(chg.get("id") or int(c_ts))
        c_kwh = safe_float(chg.get("kwh")) or 0.0
        c_s0 = safe_float(chg.get("socStart"))
        c_s1 = safe_float(chg.get("socEnd"))
        c_gain = (c_s1 - c_s0) if (c_s0 is not None and c_s1 is not None) else 0.0
        c_type = str(chg.get("type") or "AC")
        is_major = (c_kwh >= min_major_kwh) or (c_gain >= min_major_soc)

        merged = False
        if episodes:
            ep = episodes[-1]
            gap_ms = c_ts - ep["end_ms"]
            trip_km_gap = _trips_km_between(ep["end_ms"], c_ts)
            if (gap_ms <= max_merge_gap_ms and trip_km_gap < max_merge_trip_km) or (
                not is_major and ep["has_major"]
            ):
                ep["end_ms"] = max(ep["end_ms"], c_end)
                ep["last_ts_ms"] = c_ts
                ep["date"] = str(chg.get("date") or ep["date"])
                ep["time"] = str(chg.get("time") or ep["time"])
                ep["charge_type"] = "DC" if (ep["charge_type"].upper() == "DC" or c_type.upper() == "DC") else "AC"
                ep["charged_kwh"] += c_kwh
                ep["charge_count"] += 1
                ep["charge_ids"].append(c_id)
                ep["last_charge_id"] = c_id
                if c_s1 is not None:
                    ep["soc_start"] = c_s1
                ep["has_major"] = ep["has_major"] or is_major
                merged = True

        if not merged:
            episodes.append(
                {
                    "first_ts_ms": c_ts,
                    "first_end_ms": c_end,
                    "last_ts_ms": c_ts,
                    "end_ms": c_end,
                    "date": str(chg.get("date") or ""),
                    "time": str(chg.get("time") or ""),
                    "charge_type": c_type,
                    "charged_kwh": c_kwh,
                    "charge_count": 1,
                    "charge_ids": [c_id],
                    "last_charge_id": c_id,
                    "first_soc_start": c_s0,
                    "soc_start": c_s1,
                    "has_major": is_major,
                }
            )

    now_ms = (
        (float(now_ts) * 1000.0)
        if (now_ts is not None and now_ts < 1e12)
        else (float(now_ts) if now_ts else episodes[-1]["end_ms"])
    )
    by_charge_id: dict[str, dict[str, Any]] = {}
    raw_history: list[dict[str, Any]] = []

    for idx, ep in enumerate(episodes):
        cid = ep["last_charge_id"]
        start_ms = ep["first_end_ms"]
        nxt = episodes[idx + 1] if idx + 1 < len(episodes) else None
        end_ms = nxt["first_ts_ms"] if nxt is not None else None
        s_start = ep["soc_start"]
        s_end = nxt["first_soc_start"] if nxt is not None else safe_float(current_soc)
        stats = _summarize_window_trips(trips or [], clim, start_ms, end_ms, s_start, s_end, cap)
        span_ms = (end_ms if end_ms is not None else max(now_ms, start_ms)) - start_ms
        days = round(max(0.0, span_ms / 86_400_000.0), 1)

        if stats["km"] >= 2.0:
            by_charge_id[cid] = {
                "km": stats["km"],
                "trips_count": stats["trips_count"],
                "real_cons_kwh_100": stats["real_cons_kwh_100"],
                "avg_speed_kmh": stats["avg_speed_kmh"],
                "soc_start": round(s_start, 1) if s_start is not None else None,
                "soc_end": round(s_end, 1) if s_end is not None else None,
                "days": days,
                "est_full_range_km": stats["est_full_range_km"],
                "charge_count": ep["charge_count"],
            }

        if nxt is not None and stats["km"] >= 5.0:
            raw_history.append(
                {
                    "charge_id": cid,
                    "charge_ts": int(ep["last_ts_ms"]),
                    "date": ep["date"],
                    "time": ep["time"],
                    "charge_type": ep["charge_type"],
                    "charged_kwh": round(ep["charged_kwh"], 1),
                    "charge_count": ep["charge_count"],
                    "soc_start": round(s_start, 1) if s_start is not None else None,
                    "soc_end": round(s_end, 1) if s_end is not None else None,
                    "days": days,
                    **stats,
                }
            )

    maj_history = [r for r in raw_history if r["km"] >= 20.0]
    history = maj_history if len(maj_history) >= 2 else raw_history

    last_ep = episodes[-1]
    last_cid = last_ep["last_charge_id"]
    last_start_ms = last_ep["first_end_ms"]
    last_end_ms = last_ep["end_ms"]
    last_s_start = last_ep["soc_start"]
    cur_s = safe_float(current_soc)
    cur_stats = _summarize_window_trips(trips or [], clim, last_start_ms, None, last_s_start, cur_s, cap)
    days_since = round(max(0.0, (max(now_ms, last_end_ms) - last_end_ms) / 86_400_000.0), 1)
    since_last = {
        "has_data": True,
        "charge_id": last_cid,
        "charge_ts": int(last_ep["last_ts_ms"]),
        "charge_end_ts": int(last_end_ms),
        "charge_date": last_ep["date"],
        "charge_time": last_ep["time"],
        "charge_type": last_ep["charge_type"],
        "charged_kwh": round(last_ep["charged_kwh"], 1),
        "charge_count": last_ep["charge_count"],
        "soc_start": round(last_s_start, 1) if last_s_start is not None else None,
        "soc_current": round(cur_s, 1) if cur_s is not None else None,
        "days_since": days_since,
        **cur_stats,
    }
    history.sort(key=lambda r: int(r["charge_ts"]), reverse=True)
    return {"since_last_charge": since_last, "history": history[:12], "by_charge_id": by_charge_id}


def compute_temperature_range_curve(
    trips: list[dict[str, Any]],
    weather_profile: dict[str, Any] | None = None,
    *,
    battery_capacity_kwh: float = 77.0,
    ref_urban: float = 15.0,
    ref_rural: float = 17.0,
    ref_motorway: float = 22.0,
    outdoor_temp_c: float | None = None,
    winter_tire_penalty_pct: float = 6.0,
) -> dict[str, Any]:
    """Compute a 5-band temperature-vs-real-range curve blending learned trips with physics priors."""
    cap = max(10.0, float(battery_capacity_kwh or 77.0))
    base_mix = max(10.0, 0.30 * float(ref_urban or 15.0) + 0.45 * float(ref_rural or 17.0) + 0.25 * float(ref_motorway or 22.0))
    buckets: dict[str, dict[str, float]] = {k: {"km": 0.0, "cons_num": 0.0, "trips": 0.0} for k, _, _, _ in _TEMP_BANDS}
    road_acc: dict[str, dict[str, float]] = {r: {"km": 0.0, "cons_num": 0.0} for r in ("urban", "rural", "motorway")}

    for tr in trips or []:
        if not isinstance(tr, dict):
            continue
        km = safe_float(tr.get("km")) or 0.0
        if km < 2.0:
            continue
        cons = _trip_cons(tr)
        if cons is None:
            continue
        tc = _trip_temp_c(tr)
        if tc is not None:
            bk = _temp_band_key(tc)
            buckets[bk]["km"] += km
            buckets[bk]["cons_num"] += cons * km
            buckets[bk]["trips"] += 1.0
        rc = tr.get("roadClassBreakdown")
        if isinstance(rc, dict):
            u, r, m = max(0.0, safe_float(rc.get("urban")) or 0.0), max(0.0, safe_float(rc.get("rural")) or 0.0), max(0.0, safe_float(rc.get("motorway")) or 0.0)
            tot = u + r + m
            if tot > 1.0:
                if u / tot >= 0.65:
                    road_acc["urban"]["km"] += km
                    road_acc["urban"]["cons_num"] += cons * km
                elif r / tot >= 0.65:
                    road_acc["rural"]["km"] += km
                    road_acc["rural"]["cons_num"] += cons * km
                elif m / tot >= 0.60:
                    road_acc["motorway"]["km"] += km
                    road_acc["motorway"]["cons_num"] += cons * km

    wp_buckets = weather_profile.get("buckets") if isinstance(weather_profile, dict) else {}
    bands: list[dict[str, Any]] = []
    any_learned = False
    for key, lo_c, hi_c, prior_mult in _TEMP_BANDS:
        acc = buckets[key]
        km = acc["km"]
        n_trips = int(acc["trips"])
        wt_mult = 1.0 + max(0.0, float(winter_tire_penalty_pct or 0.0)) / 100.0 if key in ("freezing", "cold") else 1.0
        prior_cons = base_mix * prior_mult * wt_mult
        wp_b = wp_buckets.get(key) if isinstance(wp_buckets, dict) else None
        if isinstance(wp_b, dict):
            wp_f = safe_float(wp_b.get("learned_factor")) or safe_float(wp_b.get("factor"))
            if wp_f is not None and 0.7 <= wp_f <= 1.8:
                prior_cons = base_mix * wp_f * wt_mult

        if km >= 35.0 and n_trips >= 2:
            obs_cons = acc["cons_num"] / km
            weight = min(1.0, km / 120.0)
            cons = weight * obs_cons + (1.0 - weight) * prior_cons
            is_learned = True
            any_learned = True
        elif km >= 5.0 and n_trips >= 1:
            obs_cons = acc["cons_num"] / km
            weight = min(0.45, km / 100.0)
            cons = weight * obs_cons + (1.0 - weight) * prior_cons
            is_learned = False
        else:
            cons = prior_cons
            is_learned = False

        cons = max(8.0, min(48.0, cons))
        r100 = round(cap / (cons / 100.0))
        r80_10 = round((cap * 0.70) / (cons / 100.0))
        bands.append(
            {
                "key": key,
                "min_c": lo_c,
                "max_c": hi_c,
                "km": round(km, 1),
                "trips": n_trips,
                "cons_kwh_100": round(cons, 1),
                "range_100_km": r100,
                "range_80_10_km": r80_10,
                "is_learned": is_learned,
            }
        )

    by_key = {b["key"]: b for b in bands}
    winter_cons = by_key["cold"]["cons_kwh_100"]
    mild_cons = by_key["mild"]["cons_kwh_100"]
    winter_vs_summer_pct = round(((winter_cons - mild_cons) / mild_cons) * 100.0) if mild_cons > 0 else 0

    cur_band_key = _temp_band_key(float(outdoor_temp_c)) if outdoor_temp_c is not None else None
    cur_cons = by_key[cur_band_key]["cons_kwh_100"] if cur_band_key else None

    learned_road_cons: dict[str, float | None] = {}
    for r_key, r_acc in road_acc.items():
        learned_road_cons[r_key] = round(r_acc["cons_num"] / r_acc["km"], 1) if r_acc["km"] >= 25.0 else None

    return {
        "is_learned": any_learned,
        "bands": bands,
        "winter_vs_summer_pct": winter_vs_summer_pct,
        "current_temp_c": round(float(outdoor_temp_c), 1) if outdoor_temp_c is not None else None,
        "current_temp_band": cur_band_key,
        "current_temp_cons_kwh_100": cur_cons,
        "learned_road_cons": learned_road_cons,
    }


def compute_battery_hygiene(
    charges: list[dict[str, Any]],
    trips: list[dict[str, Any]],
    *,
    current_soc: float | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Estimate parked SoC dwell distribution (<20%, 20-80%, 80-90%, >90%) and AC/DC mix."""
    events: list[tuple[float, float]] = []
    ac_kwh = 0.0
    dc_kwh = 0.0
    charges_over_90 = 0
    end_socs: list[float] = []
    charges_count = 0

    for c in charges or []:
        if not isinstance(c, dict):
            continue
        ts_s = _ts_ms(c) / 1000.0
        end_s = _charge_end_ms(c) / 1000.0
        s0 = safe_float(c.get("socStart"))
        s1 = safe_float(c.get("socEnd"))
        kwh = max(0.0, safe_float(c.get("kwh")) or 0.0)
        if kwh >= 1.5 or (s0 is not None and s1 is not None and s1 - s0 >= 2.0):
            charges_count += 1
            if str(c.get("type") or "AC").upper() == "DC":
                dc_kwh += kwh
            else:
                ac_kwh += kwh
            if s1 is not None:
                end_socs.append(s1)
                if s1 >= 90.0:
                    charges_over_90 += 1
        if ts_s > 0 and s0 is not None:
            events.append((ts_s, max(0.0, min(100.0, s0))))
        if end_s > 0 and s1 is not None:
            events.append((end_s, max(0.0, min(100.0, s1))))

    for tr in trips or []:
        if not isinstance(tr, dict):
            continue
        ts_s = _ts_ms(tr) / 1000.0
        dur_s = max(0.0, safe_float(tr.get("duration")) or 0.0) * 60.0
        s0 = safe_float(tr.get("socStart"))
        s1 = safe_float(tr.get("socEnd"))
        if ts_s > 0 and s0 is not None:
            events.append((ts_s, max(0.0, min(100.0, s0))))
        if ts_s > 0 and s1 is not None:
            events.append((ts_s + dur_s, max(0.0, min(100.0, s1))))

    if now_ts is not None and current_soc is not None:
        n_s = float(now_ts) / 1000.0 if float(now_ts) > 1e12 else float(now_ts)
        events.append((n_s, max(0.0, min(100.0, float(current_soc)))))

    events.sort(key=lambda e: e[0])
    dwell = {"low": 0.0, "optimal": 0.0, "high": 0.0, "very_high": 0.0}
    for i in range(len(events) - 1):
        t0, soc0 = events[i]
        t1, _ = events[i + 1]
        gap_h = (t1 - t0) / 3600.0
        if gap_h < 0.25 or gap_h > 336.0:
            continue
        if soc0 < 20.0:
            dwell["low"] += gap_h
        elif soc0 <= 80.0:
            dwell["optimal"] += gap_h
        elif soc0 <= 90.0:
            dwell["high"] += gap_h
        else:
            dwell["very_high"] += gap_h

    total_h = sum(dwell.values())
    tot_chg_kwh = ac_kwh + dc_kwh
    ac_share_pct = round((ac_kwh / tot_chg_kwh) * 100.0) if tot_chg_kwh > 0 else 0
    dc_share_pct = 100 - ac_share_pct if tot_chg_kwh > 0 else 0

    if total_h < 1.0:
        return {
            "has_data": False,
            "total_hours": round(total_h, 1),
            "low_pct": 0,
            "optimal_pct": 0,
            "high_pct": 0,
            "very_high_pct": 0,
            "ac_share_pct": ac_share_pct,
            "dc_share_pct": dc_share_pct,
            "charges_count": charges_count,
            "charges_over_90": charges_over_90,
            "avg_end_soc": round(sum(end_socs) / len(end_socs)) if end_socs else None,
            "hygiene_score": None,
            "status": "collecting",
        }

    low_pct = round((dwell["low"] / total_h) * 100.0)
    opt_pct = round((dwell["optimal"] / total_h) * 100.0)
    high_pct = round((dwell["high"] / total_h) * 100.0)
    vh_pct = max(0, 100 - low_pct - opt_pct - high_pct)

    score = 100.0 - vh_pct * 0.75 - low_pct * 0.55 - max(0.0, dc_share_pct - 40.0) * 0.25
    hygiene_score = int(round(max(20.0, min(100.0, score))))
    status = "excellent" if hygiene_score >= 85 else ("good" if hygiene_score >= 65 else "fair")

    return {
        "has_data": True,
        "total_hours": round(total_h, 1),
        "low_pct": low_pct,
        "optimal_pct": opt_pct,
        "high_pct": high_pct,
        "very_high_pct": vh_pct,
        "ac_share_pct": ac_share_pct,
        "dc_share_pct": dc_share_pct,
        "charges_count": charges_count,
        "charges_over_90": charges_over_90,
        "avg_end_soc": round(sum(end_socs) / len(end_socs)) if end_socs else None,
        "hygiene_score": hygiene_score,
        "status": status,
    }


def _clean_place(raw: Any) -> str:
    txt = str(raw or "").strip()
    if not txt:
        return ""
    low = txt.lower()
    if low in _GENERIC_PLACE_NAMES or low.startswith("fahrt (") or low.startswith("trip ("):
        return ""
    return txt


def compute_recurring_routes(trips: list[dict[str, Any]], *, max_routes: int = 5) -> list[dict[str, Any]]:
    """Cluster recurring start->end drives and compare summer vs. winter consumption."""
    clusters: list[dict[str, Any]] = []
    for tr in trips or []:
        if not isinstance(tr, dict):
            continue
        km = safe_float(tr.get("km")) or 0.0
        if km < 3.0:
            continue
        cons = _trip_cons(tr)
        if cons is None:
            continue
        start_pt, end_pt = _trip_endpoints(tr)
        from_lbl = _clean_place(tr.get("from"))
        to_lbl = _clean_place(tr.get("to"))
        if start_pt is None or end_pt is None:
            if not (from_lbl and to_lbl):
                continue

        matched: dict[str, Any] | None = None
        for cl in clusters:
            if start_pt is not None and end_pt is not None and cl["start"] is not None and cl["end"] is not None:
                if (
                    _haversine_m(start_pt[0], start_pt[1], cl["start"][0], cl["start"][1]) <= 650.0
                    and _haversine_m(end_pt[0], end_pt[1], cl["end"][0], cl["end"][1]) <= 650.0
                ):
                    matched = cl
                    break
            elif from_lbl and to_lbl and cl["name_key"] == (from_lbl.lower(), to_lbl.lower()):
                matched = cl
                break

        if matched is None:
            matched = {
                "start": start_pt,
                "end": end_pt,
                "name_key": (from_lbl.lower(), to_lbl.lower()) if (from_lbl and to_lbl) else None,
                "label": f"{from_lbl} → {to_lbl}" if (from_lbl and to_lbl) else "",
                "items": [],
            }
            clusters.append(matched)
        elif not matched["label"] and from_lbl and to_lbl:
            matched["label"] = f"{from_lbl} → {to_lbl}"

        matched["items"].append(
            {
                "km": km,
                "cons": cons,
                "dur": max(0.0, safe_float(tr.get("duration")) or 0.0),
                "temp": _trip_temp_c(tr),
                "date": str(tr.get("date") or ""),
            }
        )

    out: list[dict[str, Any]] = []
    for cl in clusters:
        items = cl["items"]
        if len(items) < 3 or not cl["label"]:
            continue
        tot_km = sum(i["km"] for i in items)
        cons_vals = [i["cons"] for i in items]
        summer = [i["cons"] for i in items if i["temp"] is not None and i["temp"] >= 14.0]
        winter = [i["cons"] for i in items if i["temp"] is not None and i["temp"] < 8.0]
        s_avg = round(sum(summer) / len(summer), 1) if summer else None
        w_avg = round(sum(winter) / len(winter), 1) if winter else None
        delta_pct = round(((w_avg - s_avg) / s_avg) * 100.0) if (s_avg and w_avg and s_avg > 0) else None
        durs = [i["dur"] for i in items if i["dur"] > 0]
        out.append(
            {
                "label": cl["label"],
                "count": len(items),
                "total_km": round(tot_km, 1),
                "avg_km": round(tot_km / len(items), 1),
                "avg_cons": round(sum(i["cons"] * i["km"] for i in items) / max(0.1, tot_km), 1),
                "best_cons": round(min(cons_vals), 1),
                "worst_cons": round(max(cons_vals), 1),
                "avg_duration_min": round(sum(durs) / len(durs)) if durs else None,
                "summer_cons": s_avg,
                "summer_count": len(summer),
                "winter_cons": w_avg,
                "winter_count": len(winter),
                "season_delta_pct": delta_pct,
                "last_date": max((i["date"] for i in items), default=""),
            }
        )

    out.sort(key=lambda r: (r["count"], r["total_km"]), reverse=True)
    for r in out:
        r.pop("total_km", None)
    return out[:max_routes]


def build_charge_insights_payload(
    *,
    charges: list[dict[str, Any]],
    trips: list[dict[str, Any]],
    climate_sessions: list[dict[str, Any]] | None = None,
    current_soc: float | None = None,
    battery_capacity_kwh: float = 77.0,
    weather_profile: dict[str, Any] | None = None,
    ref_urban: float = 15.0,
    ref_rural: float = 17.0,
    ref_motorway: float = 22.0,
    outdoor_temp_c: float | None = None,
    winter_tire_penalty_pct: float = 6.0,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Assemble combined charge cycles, temp-range curve, battery hygiene & recurring routes."""
    cycles = compute_charge_cycles(
        charges,
        trips,
        climate_sessions,
        current_soc=current_soc,
        battery_capacity_kwh=battery_capacity_kwh,
        now_ts=now_ts,
    )
    return {
        "since_last_charge": cycles["since_last_charge"],
        "cycle_history": cycles["history"],
        "by_charge_id": cycles["by_charge_id"],
        "temp_range_curve": compute_temperature_range_curve(
            trips,
            weather_profile,
            battery_capacity_kwh=battery_capacity_kwh,
            ref_urban=ref_urban,
            ref_rural=ref_rural,
            ref_motorway=ref_motorway,
            outdoor_temp_c=outdoor_temp_c,
            winter_tire_penalty_pct=winter_tire_penalty_pct,
        ),
        "battery_hygiene": compute_battery_hygiene(
            charges,
            trips,
            current_soc=current_soc,
            now_ts=now_ts,
        ),
        "recurring_routes": compute_recurring_routes(trips),
    }
