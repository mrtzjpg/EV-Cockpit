"""Pure period efficiency scoring, discharge-block chaining & period comparisons (no HA dependencies)."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from . import safe_float
from .charging_math import charge_end_ts_ms
from .trip_consolidation import trip_end_ts_sec
from .trip_math import estimate_road_class_breakdown, haversine_meters, sigmoid_efficiency_score


def trip_block_soc_endpoints(trip: dict[str, Any]) -> tuple[float | None, float | None]:
    """Return best raw/repaired start & end SoC (%) for discharge-block energy accounting."""
    legs = trip.get("legs")
    if isinstance(legs, list) and len(legs) >= 2:
        first_leg = legs[0] if isinstance(legs[0], dict) else {}
        last_leg = legs[-1] if isinstance(legs[-1], dict) else {}
        s0 = safe_float(trip.get("socStart")) if (trip.get("socManual") or trip.get("socStartRepaired")) else (
            safe_float(first_leg.get("socStartRaw"))
            if safe_float(first_leg.get("socStartRaw")) is not None
            else safe_float(trip.get("socStart") if trip.get("socStart") is not None else first_leg.get("socStart"))
        )
        s1 = safe_float(trip.get("socEnd")) if trip.get("socManual") else (
            safe_float(last_leg.get("socEndRaw"))
            if safe_float(last_leg.get("socEndRaw")) is not None
            else safe_float(trip.get("socEnd") if trip.get("socEnd") is not None else last_leg.get("socEnd"))
        )
        return (s0, s1)

    if trip.get("socManual") or trip.get("socStartRepaired"):
        s0 = safe_float(trip.get("socStart"))
    else:
        s0 = safe_float(trip.get("socStartRaw"))
        if s0 is None:
            s0 = safe_float(trip.get("socStart"))

    if trip.get("socManual"):
        s1 = safe_float(trip.get("socEnd"))
    else:
        s1 = safe_float(trip.get("socEndRaw"))
        if s1 is None:
            s1 = safe_float(trip.get("socEnd"))
    return (s0, s1)


def trips_are_discharge_contiguous(prev_t: dict[str, Any], cur_t: dict[str, Any]) -> bool:
    """Return True when two chronological trips belong to one uninterrupted discharge block."""
    prev_end_s = trip_end_ts_sec(prev_t)
    cur_start_s = float(cur_t.get("ts") or 0) / 1000.0
    if prev_end_s <= 0 or cur_start_s <= 0:
        return False
    gap_h = (cur_start_s - prev_end_s) / 3600.0
    if not (-0.15 <= gap_h <= 120.0):
        return False

    _, p_s1 = trip_block_soc_endpoints(prev_t)
    c_s0, _ = trip_block_soc_endpoints(cur_t)
    if p_s1 is not None and c_s0 is not None and (c_s0 - p_s1) > 1.5:
        return False

    p_end_km = safe_float(prev_t.get("endKm"))
    if p_end_km is None:
        p_skm = safe_float(prev_t.get("startKm"))
        if p_skm is not None:
            p_end_km = p_skm + max(0.0, float(prev_t.get("km") or 0.0))
    c_start_km = safe_float(cur_t.get("startKm"))
    if p_end_km is not None and c_start_km is not None:
        return abs(c_start_km - p_end_km) <= 2.5

    p_trk = prev_t.get("track") if isinstance(prev_t.get("track"), list) else []
    c_trk = cur_t.get("track") if isinstance(cur_t.get("track"), list) else []
    if p_trk and c_trk:
        p_end, c_start = p_trk[-1], c_trk[0]
        if isinstance(p_end, (list, tuple)) and len(p_end) >= 2 and isinstance(c_start, (list, tuple)) and len(c_start) >= 2:
            la1, lo1 = safe_float(p_end[0]), safe_float(p_end[1])
            la2, lo2 = safe_float(c_start[0]), safe_float(c_start[1])
            if None not in (la1, lo1, la2, lo2):
                return haversine_meters(la1, lo1, la2, lo2) <= 1200.0

    return bool(gap_h <= 24.0 and p_s1 is not None and c_s0 is not None and abs(c_s0 - p_s1) <= 1.2)


def compute_period_efficiency_score(
    trips: list[dict[str, Any]],
    charges: list[dict[str, Any]],
    climate_sessions: list[dict[str, Any]],
    *,
    battery_capacity_kwh: float,
    ref_urban: float,
    ref_rural: float,
    ref_motorway: float,
    days: int | None = 30,
    start_date: str | None = None,
    end_date: str | None = None,
    date_prefix: str | None = None,
    elapsed_days: float | None = None,
    now_ts_ms: int | None = None,
    baseline_override_cons: float | None = None,
) -> dict[str, Any]:
    """Compute period efficiency score combining reliable single trips with Discharge-Block Aggregation."""
    cap = max(10.0, float(battery_capacity_kwh or 77.0))
    use_date_filter = bool(date_prefix or start_date or end_date)
    ref_now_ms = int(now_ts_ms if now_ts_ms is not None else datetime.now(UTC).timestamp() * 1000)
    cutoff_ts_ms = (ref_now_ms - int(days) * 86_400_000) if (not use_date_filter and days is not None and days > 0) else 0

    def _date_in_scope(date_str: str, ts_ms: int) -> bool:
        d = str(date_str or "")[:10]
        if date_prefix:
            return d.startswith(date_prefix)
        if start_date or end_date:
            if len(d) < 10:
                return False
            if start_date and d < start_date:
                return False
            if end_date and d > end_date:
                return False
            return True
        return not (cutoff_ts_ms and ts_ms < cutoff_ts_ms)

    prim_ist_kwh = prim_soll_kwh = prim_km = 0.0
    val_trips = block_count = block_short_trips = excluded_low_trips = defective_trips = 0
    val_km = block_short_km = block_total_km = excluded_low_km = 0.0
    abs_ist_kwh = abs_soll_kwh = abs_km = total_km_all = 0.0
    abs_trips = weather_covered = total_trips_in_period = 0
    style_num = style_den = tf_num = wf_num = pf_num = trf_num = fac_km = temp_num = temp_km = 0.0

    rc_buckets: dict[str, dict[str, float]] = {
        "urban": {"km": 0.0, "ist_kwh": 0.0, "soll_kwh": 0.0},
        "rural": {"km": 0.0, "ist_kwh": 0.0, "soll_kwh": 0.0},
        "motorway": {"km": 0.0, "ist_kwh": 0.0, "soll_kwh": 0.0},
    }
    ref_u, ref_r, ref_m = float(ref_urban), float(ref_rural), float(ref_motorway)

    def _accumulate_factors(t_obj: dict[str, Any], trip_ist_kwh: float, trip_soll_kwh: float, weight_km: float) -> None:
        nonlocal tf_num, wf_num, pf_num, trf_num, fac_km, temp_num, temp_km
        t_km = max(0.0, float(t_obj.get("km") or 0.0))
        if t_km <= 0.05 or weight_km <= 0.0:
            return
        det = t_obj.get("scoreDetails") if isinstance(t_obj.get("scoreDetails"), dict) else {}
        tf_num += float(det.get("tempFactor") or 1.0) * weight_km
        wf_num += float(det.get("windFactor") or 1.0) * weight_km
        pf_num += float(det.get("precipFactor") or det.get("wetFactor") or 1.0) * weight_km
        trf_num += float(det.get("tireFactor") or 1.0) * weight_km
        fac_km += weight_km
        t_c = safe_float(t_obj.get("ambientTempC"))
        if t_c is not None:
            temp_num += t_c * weight_km
            temp_km += weight_km

        rc = t_obj.get("roadClassBreakdown") if isinstance(t_obj.get("roadClassBreakdown"), dict) else estimate_road_class_breakdown(t_obj)
        u_k, r_k, m_k = max(0.0, float(rc.get("urban") or 0.0)), max(0.0, float(rc.get("rural") or 0.0)), max(0.0, float(rc.get("motorway") or 0.0))
        rc_sum = u_k + r_k + m_k
        if rc_sum > 0.05:
            sc_rc = t_km / rc_sum
            u_k, r_k, m_k = u_k * sc_rc, r_k * sc_rc, m_k * sc_rc
        else:
            u_k, r_k, m_k = t_km * 0.35, t_km * 0.45, t_km * 0.20

        e_base = u_k * ref_u + r_k * ref_r + m_k * ref_m
        if e_base > 0.01:
            for rkey, rkm, rref in (("urban", u_k, ref_u), ("rural", r_k, ref_r), ("motorway", m_k, ref_m)):
                if rkm > 0.01:
                    frac = (rkm * rref) / e_base
                    rc_buckets[rkey]["km"] += rkm
                    rc_buckets[rkey]["ist_kwh"] += trip_ist_kwh * frac
                    rc_buckets[rkey]["soll_kwh"] += trip_soll_kwh * frac

    def _classify(t_obj: dict[str, Any]) -> dict[str, Any]:
        t_km = max(0.0, float(t_obj.get("km") or 0.0))
        det = t_obj.get("scoreDetails") if isinstance(t_obj.get("scoreDetails"), dict) else {}
        conf = str(t_obj.get("scoreConfidence") or det.get("confidence") or "low")
        reason = str(det.get("confidenceReason") or "")
        act_c = safe_float(det.get("actualAdjCons"))
        exp_c = safe_float(det.get("expectedCons"))
        has_expected = exp_c is not None and exp_c > 1.0
        has_valid_energy = act_c is not None and has_expected and 6.0 <= act_c <= 55.0
        is_reliable = conf in ("high", "medium") and has_valid_energy
        is_clean_short = (not is_reliable) and has_expected and reason in ("too_short_no_obd", "no_soc_drop", "too_short_obd")
        legs = t_obj.get("legs")
        stops = t_obj.get("stops") if isinstance(t_obj.get("stops"), list) else []
        has_internal_charge = bool(
            isinstance(legs, list) and len(legs) >= 2 and any(isinstance(st, dict) and st.get("type") == "charge" for st in stops)
        )
        return {
            "trip": t_obj, "km": t_km, "det": det, "conf": conf, "reason": reason,
            "act_c": act_c, "exp_c": exp_c, "has_expected": has_expected,
            "has_valid_energy": has_valid_energy, "is_reliable": is_reliable,
            "is_clean_short": is_clean_short, "has_internal_charge": has_internal_charge,
            "soll_kwh": ((exp_c * t_km) / 100.0) if has_expected else 0.0,
        }

    def _commit_single(info: dict[str, Any]) -> None:
        nonlocal prim_ist_kwh, prim_soll_kwh, prim_km, val_trips, val_km, style_num, style_den
        t_km = info["km"]
        ist_k = (float(info["act_c"]) * t_km) / 100.0
        prim_ist_kwh += ist_k
        prim_soll_kwh += info["soll_kwh"]
        prim_km += t_km
        val_trips += 1
        val_km += t_km
        st_s = safe_float(info["det"].get("styleScore"))
        if st_s is not None:
            style_num += st_s * t_km
            style_den += t_km
        _accumulate_factors(info["trip"], ist_k, info["soll_kwh"], t_km)

    def _flush_chain(chain: list[dict[str, Any]]) -> None:
        nonlocal prim_ist_kwh, prim_soll_kwh, prim_km, val_trips, val_km
        nonlocal block_count, block_short_trips, block_short_km, block_total_km
        nonlocal excluded_low_trips, excluded_low_km, style_num, style_den
        if not chain:
            return
        if not any(it["is_clean_short"] for it in chain):
            for it in chain:
                _commit_single(it)
            return

        first_t, last_t = chain[0]["trip"], chain[-1]["trip"]
        s0, _ = trip_block_soc_endpoints(first_t)
        _, s1 = trip_block_soc_endpoints(last_t)
        c_km = sum(it["km"] for it in chain)
        c_soll_kwh = sum(it["soll_kwh"] for it in chain)

        block_ok = False
        c_ist_kwh = 0.0
        if s0 is not None and s1 is not None and c_soll_kwh > 0.1 and c_km > 0.5:
            soc_drop = s0 - s1
            if soc_drop >= 2.0 and (c_km >= 20.0 or (c_km >= 14.0 and soc_drop >= 3.0)):
                t1_s = float(first_t.get("ts") or 0) / 1000.0
                tn_s = trip_end_ts_sec(last_t)
                clim_kwh = sum(
                    max(0.0, float(cs.get("kwh") or 0.0))
                    for cs in climate_sessions
                    if not cs.get("gridPowered") and (t1_s - 60.0) <= (float(cs.get("ts") or 0) / 1000.0) <= (tn_s + 60.0)
                )
                elev_kwh = sum(float(safe_float(it["trip"].get("elevDeltaKwh")) or 0.0) for it in chain)
                c_ist_kwh = (soc_drop / 100.0) * cap - clim_kwh - elev_kwh
                if 6.0 <= (c_ist_kwh / c_km) * 100.0 <= 55.0:
                    block_ok = True

        if block_ok:
            prim_ist_kwh += c_ist_kwh
            prim_soll_kwh += c_soll_kwh
            prim_km += c_km
            block_count += 1
            block_total_km += c_km
            for it in chain:
                t_km = it["km"]
                if it["is_reliable"]:
                    val_trips += 1
                    val_km += t_km
                else:
                    block_short_trips += 1
                    block_short_km += t_km
                st_s = safe_float(it["det"].get("styleScore"))
                if st_s is not None:
                    style_num += st_s * t_km
                    style_den += t_km
                _accumulate_factors(it["trip"], c_ist_kwh * (it["soll_kwh"] / c_soll_kwh), it["soll_kwh"], t_km)
        else:
            for it in chain:
                if it["is_reliable"]:
                    _commit_single(it)
                else:
                    excluded_low_trips += 1
                    excluded_low_km += it["km"]

    events: list[tuple[float, int, str, dict[str, Any]]] = []
    for ch in charges:
        c_ts_ms = int(ch.get("ts") or 0)
        c_end_ms = int(charge_end_ts_ms(ch))
        c_date = str(ch.get("date") or "")[:10]
        if c_ts_ms > 0 and (_date_in_scope(c_date, c_ts_ms) or _date_in_scope(c_date, c_end_ms)):
            events.append((c_ts_ms / 1000.0, 0, "charge", ch))

    for t in trips:
        t_ts_ms = int(t.get("ts") or 0)
        if not _date_in_scope(str(t.get("date") or "")[:10], t_ts_ms):
            continue
        if max(0.0, float(t.get("km") or 0.0)) < 0.4:
            continue
        events.append((t_ts_ms / 1000.0, 1, "trip", t))

    events.sort(key=lambda x: (x[0], x[1]))

    cur_chain: list[dict[str, Any]] = []
    for _, _, kind, obj in events:
        if kind == "charge":
            _flush_chain(cur_chain)
            cur_chain = []
            continue

        total_trips_in_period += 1
        total_km_all += max(0.0, float(obj.get("km") or 0.0))
        if safe_float(obj.get("ambientTempC")) is not None and safe_float(obj.get("windSpeedKmh")) is not None:
            weather_covered += 1

        info = _classify(obj)
        if info["has_valid_energy"] and info["reason"] not in ("implausible_cons", "no_soc_drop"):
            abs_ist_kwh += (float(info["act_c"]) * info["km"]) / 100.0
            abs_soll_kwh += info["soll_kwh"]
            abs_km += info["km"]
            abs_trips += 1

        if (not info["is_reliable"] and not info["is_clean_short"]) or info["has_internal_charge"]:
            _flush_chain(cur_chain)
            cur_chain = []
            if info["is_reliable"]:
                _commit_single(info)
            else:
                excluded_low_trips += 1
                excluded_low_km += info["km"]
                if not info["is_clean_short"]:
                    defective_trips += 1
            continue

        if cur_chain and not trips_are_discharge_contiguous(cur_chain[-1]["trip"], obj):
            _flush_chain(cur_chain)
            cur_chain = []
        cur_chain.append(info)

    _flush_chain(cur_chain)

    rc_tot_km = sum(b["km"] for b in rc_buckets.values())
    road_classes_out: dict[str, dict[str, Any]] = {}
    for rkey, b in rc_buckets.items():
        b_km = b["km"]
        if b_km >= 1.0 and b["soll_kwh"] > 0.05:
            b_act = round((b["ist_kwh"] / b_km) * 100.0, 1)
            b_exp = round((b["soll_kwh"] / b_km) * 100.0, 1)
            b_score = sigmoid_efficiency_score(b["ist_kwh"] / b["soll_kwh"])
        else:
            b_act = b_exp = b_score = None
        road_classes_out[rkey] = {
            "km": round(b_km, 1),
            "share_pct": round((b_km / rc_tot_km) * 100.0, 1) if rc_tot_km > 0.1 else 0.0,
            "actual_cons": b_act,
            "expected_cons": b_exp,
            "score": b_score,
        }

    eff_days = max(1.0, float(elapsed_days) if (elapsed_days is not None and elapsed_days > 0) else (float(days) if (days is not None and days > 0) else 30.0))
    use_quality = prim_km >= 20.0 and prim_soll_kwh > 0.1
    use_abs = (not use_quality) and abs_km >= 25.0 and abs_soll_kwh > 0.1

    abs_actual_c = round((abs_ist_kwh / abs_km) * 100.0, 1) if abs_km >= 1.0 else None
    abs_expected_c = round((abs_soll_kwh / abs_km) * 100.0, 1) if abs_km >= 1.0 else None
    abs_score = sigmoid_efficiency_score(abs_ist_kwh / abs_soll_kwh) if (abs_km >= 15.0 and abs_soll_kwh > 0.1) else None
    if baseline_override_cons is not None and 6.0 <= baseline_override_cons <= 55.0:
        abs_actual_c = round(float(baseline_override_cons), 1)

    common_meta = {
        "valid_trips": val_trips, "valid_km": round(val_km, 1),
        "block_count": block_count, "block_short_trips": block_short_trips,
        "block_short_km": round(block_short_km, 1), "block_total_km": round(block_total_km, 1),
        "excluded_low_trips": excluded_low_trips, "excluded_low_km": round(excluded_low_km, 1),
        "defective_trips": defective_trips, "total_trips": total_trips_in_period,
        "total_km_all": round(total_km_all, 1), "elapsed_days": round(eff_days, 1),
        "km_per_day": round(total_km_all / eff_days, 1),
        "abs_actual_cons": abs_actual_c, "abs_expected_cons": abs_expected_c,
        "abs_score": abs_score, "abs_km": round(abs_km, 1),
        "avg_temp_c": round(temp_num / temp_km, 1) if temp_km > 0.1 else None,
        "avg_temp_factor": round(tf_num / fac_km, 3) if fac_km > 0.1 else 1.0,
        "avg_wind_factor": round(wf_num / fac_km, 3) if fac_km > 0.1 else 1.0,
        "avg_precip_factor": round(pf_num / fac_km, 3) if fac_km > 0.1 else 1.0,
        "avg_tire_factor": round(trf_num / fac_km, 3) if fac_km > 0.1 else 1.0,
        "weather_covered_trips": weather_covered, "road_classes": road_classes_out,
    }

    if not use_quality and not use_abs:
        return {
            "score": None, "efficiency_score": None, "style_score": None, "method": "collecting",
            "km": round(prim_km if prim_km > 0 else abs_km, 1), "trips": val_trips + block_short_trips,
            "actual_cons": None, "expected_cons": None, "ratio": None, **common_meta,
        }

    if use_quality:
        use_ist, use_soll, use_km = prim_ist_kwh, prim_soll_kwh, prim_km
        method = "quality_with_blocks" if block_short_trips > 0 else "quality_filtered"
        use_trips = val_trips + block_short_trips
    else:
        use_ist, use_soll, use_km, method, use_trips = abs_ist_kwh, abs_soll_kwh, abs_km, "absolute_balance", abs_trips

    ratio = use_ist / use_soll
    eff_s = sigmoid_efficiency_score(ratio)
    st_s = int(round(style_num / style_den)) if style_den >= 20.0 else None
    final_s = max(1, min(100, int(round(0.70 * eff_s + 0.30 * st_s)))) if st_s is not None else eff_s
    return {
        "score": final_s, "efficiency_score": eff_s, "style_score": st_s,
        "method": method, "km": round(use_km, 1), "trips": use_trips,
        "actual_cons": round((use_ist / use_km) * 100.0, 1),
        "expected_cons": round((use_soll / use_km) * 100.0, 1),
        "ratio": round(ratio, 3), **common_meta,
    }


def build_period_comparison(
    cur_p: dict[str, Any],
    prev_p: dict[str, Any] | None,
    *,
    prev_label_de: str,
    prev_label_en: str,
    avg_cons_ref: float,
    price_per_kwh: float,
    prefix_de: str = "",
    prefix_en: str = "",
) -> dict[str, Any] | None:
    """Build period-over-period comparison payload: Score trend + km/day mobility delta."""
    if not isinstance(prev_p, dict):
        return None

    cur_sc, prev_sc = cur_p.get("score"), prev_p.get("score")
    score_delta = (int(cur_sc) - int(prev_sc)) if (cur_sc is not None and prev_sc is not None) else None

    cur_days, prev_days = float(cur_p.get("elapsed_days") or 0.0), float(prev_p.get("elapsed_days") or 0.0)
    cur_kpd, prev_kpd = float(cur_p.get("km_per_day") or 0.0), float(prev_p.get("km_per_day") or 0.0)
    prev_tot_km = float(prev_p.get("total_km_all") or 0.0)

    kpd_delta_pct: float | None = None
    saved_km = saved_kwh = saved_cost = 0.0
    less_driving = more_driving = False

    if cur_days >= 3.0 and prev_days >= 3.0 and prev_tot_km >= 10.0 and prev_kpd >= 1.0:
        kpd_delta_pct = round(max(-100.0, min(500.0, ((cur_kpd - prev_kpd) / prev_kpd) * 100.0)), 0)
        if cur_kpd < prev_kpd:
            saved_km = round((prev_kpd - cur_kpd) * cur_days, 1)
            eff_c = float(cur_p.get("actual_cons") or prev_p.get("actual_cons") or avg_cons_ref or 18.0)
            saved_kwh = round((saved_km * eff_c) / 100.0, 1)
            saved_cost = round(saved_kwh * price_per_kwh, 2)
            less_driving = bool(kpd_delta_pct <= -5.0 and saved_km >= 5.0)
        elif kpd_delta_pct >= 5.0:
            more_driving = True

    if score_delta is None and kpd_delta_pct is None:
        return None

    return {
        "prev_label_de": prev_label_de, "prev_label_en": prev_label_en,
        "prefix_de": prefix_de, "prefix_en": prefix_en,
        "prev_score": int(prev_sc) if prev_sc is not None else None, "score_delta": score_delta,
        "cur_km_per_day": round(cur_kpd, 1), "prev_km_per_day": round(prev_kpd, 1),
        "km_per_day_delta_pct": int(round(kpd_delta_pct)) if kpd_delta_pct is not None else None,
        "saved_km": saved_km, "saved_kwh": saved_kwh, "saved_cost": saved_cost,
        "less_driving": less_driving, "more_driving": more_driving,
    }
