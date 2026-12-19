"""Pure long-distance trip & charging session consolidation helpers (no Home Assistant dependencies)."""
from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from . import safe_float
from .charging_math import charge_end_ts_ms, extract_charge_pauses, merge_charge_curves
from .trip_math import estimate_road_class_breakdown, haversine_meters


def _default_hhmm_sec(ts_sec: float) -> str:
    return datetime.fromtimestamp(ts_sec, tz=UTC).astimezone().strftime("%H:%M")


def _dedupe_str_list(
    items: list[dict[str, Any]],
    key: str,
    exclude_lower: set[str] | None = None,
) -> list[str]:
    out: list[str] = []
    seen = set(exclude_lower) if exclude_lower else set()
    for src in items:
        for raw in (src.get(key) or []):
            val = str(raw or "").strip()
            low = val.lower()
            if val and low not in seen:
                seen.add(low)
                out.append(val)
    return out


def trip_id_str(trip: dict[str, Any]) -> str:
    """Return stable string ID of a trip record."""
    return str(trip.get("id") or trip.get("ts") or "")


def charge_id_str(charge: dict[str, Any]) -> str:
    """Return stable string ID of a charge session record."""
    return str(charge.get("id") or charge.get("ts") or "")


def trip_end_ts_sec(trip: dict[str, Any]) -> float:
    """Return effective end timestamp in epoch seconds for a trip."""
    start_s = float(trip.get("ts") or 0) / 1000.0
    drive_min = float(trip.get("driveDuration") or trip.get("duration") or 0)
    total_min = float(trip.get("totalDuration") or drive_min or 0)
    return start_s + max(1.0, total_min) * 60.0


def find_charges_in_window(
    charges: list[dict[str, Any]],
    win_start_s: float,
    win_end_s: float,
) -> list[dict[str, Any]]:
    """Return chronological charge sessions overlapping [win_start_s - 10m, win_end_s + 10m]."""
    matched: list[dict[str, Any]] = []
    for c in charges:
        c_start_s = float(c.get("ts") or 0) / 1000.0
        if c_start_s <= 0:
            continue
        c_dur_min = max(1.0, float(c.get("duration") or 0))
        c_end_s = c_start_s + c_dur_min * 60.0
        if c_end_s >= win_start_s - 600.0 and c_start_s <= win_end_s + 600.0:
            matched.append(c)
    matched.sort(key=lambda x: float(x.get("ts") or 0))
    return matched


def should_auto_merge_trip_pair(
    prev_trip: dict[str, Any],
    next_trip: dict[str, Any],
    charges: list[dict[str, Any]],
) -> bool:
    """Return True when two sequential legs are separated by a 2-120 min charging stop without round-trip return."""
    if prev_trip.get("noAutoMerge") or next_trip.get("noAutoMerge"):
        return False
    if float(prev_trip.get("km") or 0.0) < 15.0 or float(next_trip.get("km") or 0.0) < 10.0:
        return False

    gap_start_s = trip_end_ts_sec(prev_trip)
    gap_end_s = float(next_trip.get("ts") or 0) / 1000.0
    gap_min = (gap_end_s - gap_start_s) / 60.0
    if not (2.0 <= gap_min <= 120.0):
        return False

    if not find_charges_in_window(charges, gap_start_s, gap_end_s):
        return False

    prev_trk = prev_trip.get("track") if isinstance(prev_trip.get("track"), list) else []
    next_trk = next_trip.get("track") if isinstance(next_trip.get("track"), list) else []
    if prev_trk and len(next_trk) >= 2:
        origin_pt, dest_pt = prev_trk[0], next_trk[-1]
        if haversine_meters(float(origin_pt[0]), float(origin_pt[1]), float(dest_pt[0]), float(dest_pt[1])) / 1000.0 < 5.0:
            return False
    return True


def build_consolidated_trip(
    raw_trips: list[dict[str, Any]],
    charges: list[dict[str, Any]],
    *,
    auto_merged: bool = False,
    vehicle_weight_kg: float = 1950.0,
    calc_engine_version: int = 20,
    data_version: str = "",
    format_hhmm: Callable[[float], str] | None = None,
    compute_elevation_metrics: Callable[..., dict[str, Any] | None] | None = None,
    aggregate_leg_weather: Callable[[dict[str, Any], list[dict[str, Any]]], None] | None = None,
    lang: str = "de",
    is_imperial: bool = False,
) -> dict[str, Any] | None:
    """Merge multiple sequential legs into a single long-distance trip with stop/charge timeline."""
    flat_legs: list[dict[str, Any]] = []
    for item in sorted(raw_trips, key=lambda x: float(x.get("ts") or 0)):
        if isinstance(item.get("legs"), list) and len(item["legs"]) >= 2:
            flat_legs.extend(dict(sub) for sub in item["legs"])
        else:
            flat_legs.append({k: v for k, v in item.items() if k not in ("legs", "stops", "mergedTrip", "autoMerged")})

    flat_legs.sort(key=lambda x: float(x.get("ts") or 0))
    if len(flat_legs) < 2:
        return None

    first, last = flat_legs[0], flat_legs[-1]
    first_start_s = float(first.get("ts") or 0) / 1000.0
    last_end_s = trip_end_ts_sec(last)
    if first_start_s <= 0:
        return None

    total_km = round(sum(max(0.0, float(x.get("km") or 0.0)) for x in flat_legs), 1)
    if total_km <= 0.0:
        return None

    total_kwh = round(sum(max(0.0, float(x.get("kwh") or 0.0)) for x in flat_legs), 2)
    drive_min = max(1, round(sum(max(1.0, float(x.get("driveDuration") or x.get("duration") or 0.0)) for x in flat_legs)))
    fmt = format_hhmm or _default_hhmm_sec

    stops: list[dict[str, Any]] = []
    charge_min_total = 0
    pause_min_total = 0

    for idx in range(len(flat_legs) - 1):
        leg_a, leg_b = flat_legs[idx], flat_legs[idx + 1]
        gap_start_s = trip_end_ts_sec(leg_a)
        gap_end_s = float(leg_b.get("ts") or 0) / 1000.0
        gap_min = max(0, round((gap_end_s - gap_start_s) / 60.0))

        trk_a = leg_a.get("track") if isinstance(leg_a.get("track"), list) else []
        trk_b = leg_b.get("track") if isinstance(leg_b.get("track"), list) else []
        stop_pt = trk_a[-1] if trk_a else (trk_b[0] if trk_b else None)
        stop_loc = str(leg_a.get("to") or leg_b.get("from") or "").strip()
        if stop_loc.startswith("Fahrt ("):
            stop_loc = ""

        charges_in_gap = find_charges_in_window(charges, gap_start_s, gap_end_s)
        stop_rec: dict[str, Any] = {
            "afterLeg": idx + 1,
            "startTs": int(round(gap_start_s * 1000)),
            "endTs": int(round(gap_end_s * 1000)),
            "time": fmt(gap_start_s),
            "duration": gap_min,
        }
        if charges_in_gap:
            c_dur = sum(max(1, round(float(c.get("duration") or 0))) for c in charges_in_gap)
            c_dur = min(gap_min, c_dur) if gap_min > 0 else c_dur
            p_dur = max(0, gap_min - c_dur)
            charge_min_total += c_dur
            pause_min_total += p_dur
            c0, c_last = charges_in_gap[0], charges_in_gap[-1]
            c_loc_name = str(c0.get("location") or "").strip()
            disp_loc = stop_loc or (
                c_loc_name
                if c_loc_name not in ("DC Schnellladung", "AC Ladevorgang", "DC Fast Charge", "AC Charge", "Ladestation", "Charging station")
                else ""
            )
            stop_rec.update(
                {
                    "type": "charge",
                    "chargeDuration": c_dur,
                    "pauseDuration": p_dur,
                    "location": disp_loc,
                    "chargeType": "DC" if any(str(c.get("type") or "").upper() == "DC" for c in charges_in_gap) else "AC",
                    "kwh": round(sum(float(c.get("kwh") or 0.0) for c in charges_in_gap), 1),
                    "cost": round(sum(float(c.get("cost") or 0.0) for c in charges_in_gap), 2),
                    "peakKw": round(max((float(c.get("peakKw") or 0.0) for c in charges_in_gap), default=0.0), 1),
                    "socStart": c0.get("socStart") if c0.get("socStart") is not None else leg_a.get("socEnd"),
                    "socEnd": c_last.get("socEnd") if c_last.get("socEnd") is not None else leg_b.get("socStart"),
                }
            )
        else:
            pause_min_total += gap_min
            stop_rec.update(
                {
                    "type": "pause",
                    "chargeDuration": 0,
                    "pauseDuration": gap_min,
                    "location": stop_loc,
                    "socStart": leg_a.get("socEnd"),
                    "socEnd": leg_b.get("socStart"),
                }
            )
        if stop_pt and len(stop_pt) >= 2:
            stop_rec["lat"] = stop_pt[0]
            stop_rec["lon"] = stop_pt[1]
        stops.append(stop_rec)

    total_elapsed_min = max(drive_min + charge_min_total + pause_min_total, round((last_end_s - first_start_s) / 60.0))
    pause_min_total = max(0, total_elapsed_min - drive_min - charge_min_total)

    cons = round((total_kwh / total_km) * 100.0, 1) if total_km > 0 and total_kwh > 0 else round(float(first.get("consumption") or 0.0), 1)
    avg_spd = round(total_km / (drive_min / 60.0), 1) if drive_min > 0 else None

    merged_track: list[list[float]] = []
    merged_profile: list[dict[str, Any]] = []
    cum_km = u_sum = r_sum = m_sum = 0.0

    for leg in flat_legs:
        leg_km = max(0.0, float(leg.get("km") or 0.0))
        for pt in (leg.get("track") or []):
            if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                if not merged_track or abs(merged_track[-1][0] - float(pt[0])) > 0.00005 or abs(merged_track[-1][1] - float(pt[1])) > 0.00005:
                    merged_track.append([float(pt[0]), float(pt[1])])

        leg_prof = leg.get("profile") if isinstance(leg.get("profile"), list) else []
        for p_idx, sp in enumerate(leg_prof):
            if not isinstance(sp, dict):
                continue
            mk = float(sp.get("kmMark") or 0.0)
            if p_idx == 0 and mk <= 0.05 and merged_profile:
                continue
            sp_copy = dict(sp)
            sp_copy["kmMark"] = round(cum_km + mk, 2)
            merged_profile.append(sp_copy)

        bd = leg.get("roadClassBreakdown") if isinstance(leg.get("roadClassBreakdown"), dict) else estimate_road_class_breakdown(leg)
        u_sum += float(bd.get("urban") or 0.0)
        r_sum += float(bd.get("rural") or 0.0)
        m_sum += float(bd.get("motorway") or 0.0)
        cum_km += leg_km

    from_name = str(first.get("from") or "").strip()
    to_name = str(last.get("to") or "").strip()
    if to_name.startswith(("Fahrt (", "Trip (")):
        is_de = str(lang or "de").strip().lower().startswith("de")
        disp_d = (total_km / 1.609344) if is_imperial else total_km
        d_u = "mi" if is_imperial else "km"
        to_name = f"Langstrecke ({disp_d:.1f} {d_u})" if is_de else f"Long-distance ({disp_d:.1f} {d_u})"

    merged_tags = _dedupe_str_list(raw_trips, "tags")
    merged_excluded_tags = _dedupe_str_list(raw_trips, "excludedTags", {t.lower() for t in merged_tags})
    merged_extra_costs = [
        dict(ec)
        for src_t in raw_trips
        for ec in (src_t.get("extraCosts") or [])
        if isinstance(ec, dict)
    ]

    merged_rec: dict[str, Any] = {
        "id": f"m_{int(first.get('ts') or 0)}_{int(last.get('ts') or 0)}",
        "date": first.get("date") or "",
        "time": first.get("time") or "",
        "ts": int(first.get("ts") or 0),
        "km": total_km,
        "startKm": first.get("startKm"),
        "endKm": last.get("endKm"),
        "kwh": total_kwh,
        "consumption": cons,
        "duration": drive_min,
        "driveDuration": drive_min,
        "chargeDuration": charge_min_total,
        "pauseDuration": pause_min_total,
        "totalDuration": total_elapsed_min,
        "socStart": first.get("socStart"),
        "socEnd": last.get("socEnd"),
        "from": from_name,
        "to": to_name,
        "track": merged_track[:320],
        "subSocApplied": any(bool(x.get("subSocApplied")) for x in flat_legs),
        "mergedTrip": True,
        "autoMerged": auto_merged,
        "tags": merged_tags,
        "excludedTags": merged_excluded_tags,
        "extraCosts": merged_extra_costs,
        "extraCostsTotal": round(sum(float(x.get("amount") or 0.0) for x in merged_extra_costs), 2),
        "legs": flat_legs,
        "stops": stops,
        "roadClassBreakdown": {"urban": round(u_sum, 2), "rural": round(r_sum, 2), "motorway": round(m_sum, 2)},
        "calcVersion": calc_engine_version,
        "dataVersion": data_version,
        "mapMatched": all(bool(lg.get("mapMatched")) for lg in flat_legs),
        "winterTires": any(bool(lg.get("winterTires")) for lg in flat_legs),
    }
    if avg_spd is not None and 1.0 <= avg_spd <= 250.0:
        merged_rec["avgSpeedKmh"] = avg_spd
    if len(merged_profile) >= 2:
        merged_rec["profile"] = merged_profile

    merged_elev_pts: list[dict[str, float]] = []
    elev_cum = 0.0
    for lg in flat_legs:
        lg_km = max(0.0, float(lg.get("km") or 0.0))
        lg_ep = lg.get("elevationProfile") if isinstance(lg.get("elevationProfile"), list) else []
        for ep_i, ep in enumerate(lg_ep):
            if isinstance(ep, dict) and safe_float(ep.get("m")) is not None:
                ek = float(ep.get("km") or 0.0)
                if ep_i == 0 and ek <= 0.05 and merged_elev_pts:
                    continue
                merged_elev_pts.append({"km": round(elev_cum + ek, 2), "m": float(ep["m"])})
        elev_cum += lg_km

    if len(merged_elev_pts) >= 2:
        if len(merged_elev_pts) > 48:
            step = (len(merged_elev_pts) - 1) / 47.0
            merged_elev_pts = [merged_elev_pts[round(i * step)] for i in range(48)]
        if compute_elevation_metrics is not None:
            comb_elev = compute_elevation_metrics(merged_elev_pts, total_km, cons, vehicle_weight_kg=vehicle_weight_kg)
            if comb_elev:
                merged_rec.update(comb_elev)

    if aggregate_leg_weather is not None:
        aggregate_leg_weather(merged_rec, flat_legs)
    return merged_rec


def build_consolidated_charge(
    raw_charges: list[dict[str, Any]],
    *,
    calc_engine_version: int = 20,
    data_version: str = "",
    parse_iso_ts_ms: Callable[[str], int] | None = None,
    is_placeholder_place: Callable[[Any], bool] | None = None,
    format_hhmm: Callable[[int], str] | None = None,
) -> dict[str, Any] | None:
    """Merge multiple charging sessions into one combined session with continuous curve & pause markers."""
    flat_parts: list[dict[str, Any]] = []
    for item in sorted(raw_charges, key=lambda x: float(x.get("ts") or 0)):
        if isinstance(item.get("subSessions"), list) and len(item["subSessions"]) >= 2:
            flat_parts.extend(dict(sub) for sub in item["subSessions"] if isinstance(sub, dict))
        else:
            flat_parts.append({k: v for k, v in item.items() if k not in ("subSessions", "mergedCharge")})

    flat_parts.sort(key=lambda x: float(x.get("ts") or 0))
    if len(flat_parts) < 2:
        return None

    first, last = flat_parts[0], flat_parts[-1]
    start_ts_ms = int(first.get("ts") or 0)
    if start_ts_ms <= 0 and first.get("date") and parse_iso_ts_ms is not None:
        parsed_ms = parse_iso_ts_ms(f"{first['date']}T{first.get('time') or '12:00'}:00")
        if parsed_ms > 0:
            start_ts_ms = parsed_ms
            first["ts"] = start_ts_ms
    end_ts_ms = max(charge_end_ts_ms(p) for p in flat_parts)

    total_kwh = round(sum(max(0.0, float(p.get("kwh") or 0.0)) for p in flat_parts), 2)
    total_cost = round(sum(max(0.0, float(p.get("cost") or 0.0)) for p in flat_parts), 2)
    total_dur_min = sum(max(1, int(round(float(p.get("duration") or 0.0)))) for p in flat_parts)
    cost_manual = any(bool(p.get("costManual")) for p in flat_parts)

    merged_curve = merge_charge_curves(flat_parts)
    pauses = extract_charge_pauses(flat_parts, format_hhmm=format_hhmm)

    curve_peak = max((float(pt.get("kw") or 0.0) for pt in merged_curve), default=0.0)
    part_peak = max((float(p.get("peakKw") or 0.0) for p in flat_parts), default=0.0)
    avg_kw = round(total_kwh / (total_dur_min / 60.0), 1) if (total_kwh > 0.0 and total_dur_min > 0) else 0.0
    if avg_kw <= 0.0:
        w_num = sum(float(p.get("avgKw") or 0.0) * max(0.1, float(p.get("kwh") or 0.0)) for p in flat_parts)
        w_den = sum(max(0.1, float(p.get("kwh") or 0.0)) for p in flat_parts if float(p.get("avgKw") or 0.0) > 0.0)
        avg_kw = round(w_num / w_den, 1) if w_den > 0.0 else 0.0
    peak_kw = round(max(curve_peak, part_peak, avg_kw), 1)

    ctype = "DC" if (any(str(p.get("type") or "").upper() == "DC" for p in flat_parts) or peak_kw >= 24.0) else "AC"
    soc_start = next((p.get("socStart") for p in flat_parts if p.get("socStart") is not None), None)
    soc_end = next((p.get("socEnd") for p in reversed(flat_parts) if p.get("socEnd") is not None), None)
    is_home = all(bool(p.get("isHome")) for p in flat_parts) or (ctype == "AC" and any(bool(p.get("isHome")) for p in flat_parts))

    manual_loc = next((p for p in flat_parts if p.get("locationManual") and str(p.get("location") or "").strip()), None)
    cpo = next((str(p.get("cpo") or "").strip() for p in flat_parts if str(p.get("cpo") or "").strip()), "")
    station_addr = next((str(p.get("stationAddress") or "").strip() for p in flat_parts if str(p.get("stationAddress") or "").strip()), "")
    placeholder_fn = is_placeholder_place or (lambda _: False)
    if manual_loc:
        location = str(manual_loc["location"]).strip()
    else:
        named = next((str(p.get("location") or "").strip() for p in flat_parts if not placeholder_fn(p.get("location"))), "")
        location = named or cpo or str(first.get("location") or ("DC Schnellladung" if ctype == "DC" else "AC Ladevorgang"))

    merged_tags = _dedupe_str_list(raw_charges, "tags")
    energy_source = "evcc" if any(p.get("energySource") == "evcc" for p in flat_parts) else (
        "wallbox" if any(p.get("energySource") == "wallbox" for p in flat_parts) else str(first.get("energySource") or "vehicle")
    )
    if cost_manual:
        tariff_source = "manual"
    elif any(p.get("tariffSource") == "evcc" for p in flat_parts):
        tariff_source = "evcc"
    elif any(p.get("tariffSource") == "dynamic_home" for p in flat_parts):
        tariff_source = "dynamic_home"
    else:
        tariff_source = str(first.get("tariffSource") or "fallback")

    avg_tariff = round(total_cost / total_kwh, 4) if total_kwh > 0.05 else None
    odo = max((int(p.get("odometer") or 0) for p in flat_parts), default=0)

    rec: dict[str, Any] = {
        "id": f"mc_{start_ts_ms}_{int(last.get('ts') or end_ts_ms)}",
        "date": str(first.get("date") or ""),
        "time": str(first.get("time") or ""),
        "ts": start_ts_ms,
        "endTs": end_ts_ms,
        "kwh": round(total_kwh, 2 if energy_source in ("wallbox", "evcc") else 1),
        "cost": total_cost,
        "costManual": cost_manual,
        "type": ctype,
        "location": location,
        "duration": total_dur_min,
        "socStart": soc_start,
        "socEnd": soc_end,
        "peakKw": peak_kw,
        "avgKw": avg_kw,
        "curve": merged_curve,
        "odometer": odo,
        "isHome": is_home and ctype == "AC",
        "tariffSource": tariff_source,
        "energySource": energy_source,
        "tags": merged_tags,
        "mergedCharge": True,
        "subSessions": flat_parts,
        "calcVersion": calc_engine_version,
        "dataVersion": data_version,
    }
    if avg_tariff is not None:
        rec["avgTariff"] = avg_tariff
    if pauses:
        rec["pauses"] = pauses
    if manual_loc:
        rec["locationManual"] = True
    if cpo:
        rec["cpo"] = cpo
    if station_addr:
        rec["stationAddress"] = station_addr
    lat_m = next((p.get("lat") for p in flat_parts if p.get("lat") is not None), None)
    lon_m = next((p.get("lon") for p in flat_parts if p.get("lon") is not None), None)
    if lat_m is not None and lon_m is not None:
        rec["lat"] = lat_m
        rec["lon"] = lon_m
    cc_m = next((p.get("fuelCountry") for p in flat_parts if p.get("fuelCountry")), None)
    if cc_m:
        rec["fuelCountry"] = cc_m
    if any(p.get("greenPowerManual") for p in flat_parts):
        rec["greenPower"] = all(bool(p.get("greenPower")) for p in flat_parts)
        rec["greenPowerManual"] = True
    solar_parts = [p for p in flat_parts if safe_float(p.get("solarPct")) is not None]
    if solar_parts and total_kwh > 0.0:
        sol_kwh_sum = sum(
            float(p["solarKwh"]) if safe_float(p.get("solarKwh")) is not None
            else float(p.get("kwh") or 0.0) * (float(p["solarPct"]) / 100.0)
            for p in solar_parts
        )
        sol_pct = round(max(0.0, min(100.0, (sol_kwh_sum / total_kwh) * 100.0)), 1)
        rec["solarPct"] = sol_pct
        rec["solarKwh"] = round(total_kwh * (sol_pct / 100.0), 2)
        rec["gridKwh"] = round(max(0.0, total_kwh - rec["solarKwh"]), 2)
    return rec
