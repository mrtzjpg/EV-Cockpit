"""Pure trip consumption profile reconstruction & elevation refinement (no Home Assistant dependencies)."""
from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from . import safe_float
from .trip_math import interp_elevation_at_km, speed_consumption_factor


def _default_hhmm(ts_sec: float) -> str:
    return datetime.fromtimestamp(ts_sec, tz=UTC).astimezone().strftime("%H:%M")


def _refine_nodes_with_elevation(
    real_anchors: list[dict[str, float]],
    base_km: float,
    span_km: float,
    target_end_km: float,
) -> list[dict[str, float]]:
    """Expand sparse real measurement nodes onto a finer elevation-aligned grid while preserving anchors."""
    target_segs = max(8, min(24, int(round(span_km / max(0.8, span_km / 22.0)))))
    grid_kms: set[float] = {base_km, target_end_km}
    for step_i in range(1, target_segs):
        grid_kms.add(base_km + (step_i / float(target_segs)) * span_km)
    for anc in real_anchors[1:-1]:
        grid_kms.add(anc["km"])

    sorted_kms = sorted(grid_kms)
    anchor_km_set = {round(a["km"], 3) for a in real_anchors}
    compact_kms: list[float] = [sorted_kms[0]]
    min_gap = max(0.35, span_km / 28.0)

    for qk in sorted_kms[1:-1]:
        is_anc = round(qk, 3) in anchor_km_set
        if is_anc or (qk - compact_kms[-1]) >= min_gap:
            if (qk - compact_kms[-1]) < 0.20 and is_anc and len(compact_kms) > 1 and round(compact_kms[-1], 3) not in anchor_km_set:
                compact_kms[-1] = qk
            elif (qk - compact_kms[-1]) >= 0.12:
                compact_kms.append(qk)

    if (target_end_km - compact_kms[-1]) < 0.15 and len(compact_kms) > 1:
        compact_kms[-1] = target_end_km
    else:
        compact_kms.append(target_end_km)

    refined: list[dict[str, float]] = []
    m_idx = 0
    for q_km in compact_kms:
        while m_idx < len(real_anchors) - 2 and real_anchors[m_idx + 1]["km"] < q_km - 1e-6:
            m_idx += 1
        a_n = real_anchors[m_idx]
        b_n = real_anchors[min(len(real_anchors) - 1, m_idx + 1)]
        seg_l = max(1e-6, b_n["km"] - a_n["km"])
        t_f = max(0.0, min(1.0, (q_km - a_n["km"]) / seg_l))
        refined.append(
            {
                "ts": a_n["ts"] + t_f * (b_n["ts"] - a_n["ts"]),
                "km": q_km,
                "soc": a_n["soc"] + t_f * (b_n["soc"] - a_n["soc"]),
                "synthetic": 1.0,
                "anchor_idx": float(m_idx),
            }
        )
    return refined


def _compute_segment_elevation_deltas(
    merged: list[dict[str, float]],
    elevation_profile: list[dict[str, Any]],
    base_km: float,
    span_km: float,
    mass_kg: float,
) -> tuple[list[float], float]:
    """Compute per-segment elevation consumption deltas (kWh/100km) and total elevation energy (kWh)."""
    deltas: list[float] = []
    tot_elev_kwh = 0.0
    for k in range(1, len(merged)):
        km_a = merged[k - 1]["km"] - base_km
        km_b = merged[k]["km"] - base_km
        dkm = max(0.15, km_b - km_a)
        alt_a = interp_elevation_at_km(elevation_profile, km_a, span_km)
        alt_b = interp_elevation_at_km(elevation_profile, km_b, span_km)
        if alt_a is not None and alt_b is not None:
            dh = alt_b - alt_a
            if dh >= 0.0:
                e_seg_kwh = (mass_kg * 9.81 * dh) / (3_600_000.0 * 0.88)
            else:
                e_seg_kwh = -(mass_kg * 9.81 * (-dh) * 0.70) / 3_600_000.0
            tot_elev_kwh += e_seg_kwh
            deltas.append(max(-32.0, min(42.0, (e_seg_kwh / dkm) * 100.0)))
        else:
            deltas.append(0.0)
    return (deltas, tot_elev_kwh)


def build_trip_profile_from_nodes(
    nodes: list[dict[str, float]],
    start_ts: float,
    start_km: float,
    start_soc: float | None,
    *,
    battery_capacity_kwh: float,
    vehicle_weight_kg: float,
    has_native_decimals: bool,
    learned_cons_kwh_100: float,
    total_km: float | None = None,
    end_ts: float | None = None,
    end_soc: float | None = None,
    trip_cons: float | None = None,
    elevation_profile: list[dict[str, Any]] | None = None,
    format_hhmm: Callable[[float], str] | None = None,
    is_imperial: bool = False,
) -> list[dict[str, Any]]:
    """Build a high-resolution, elevation-coupled, energy-conserving consumption profile (incl. regen)."""
    has_elev = isinstance(elevation_profile, list) and len(elevation_profile) >= 2
    if (len(nodes) < 2 if has_elev else len(nodes) < 3) or start_soc is None:
        return []

    cap = max(10.0, float(battery_capacity_kwh or 77.0))
    mass_kg = max(900.0, min(4000.0, float(vehicle_weight_kg or 1950.0)))
    base_km = float(start_km) if start_km is not None else float(nodes[0]["km"])
    span_km = max(float(total_km or 0.0), float(nodes[-1]["km"]) - base_km)
    if span_km < 0.5:
        return []

    eff_end_ts = float(end_ts) if (end_ts is not None and end_ts > start_ts) else float(nodes[-1]["ts"])
    eff_end_soc = float(end_soc) if end_soc is not None else float(nodes[-1]["soc"])
    if eff_end_soc > start_soc:
        eff_end_soc = start_soc

    cleaned: list[dict[str, float]] = [{"ts": float(start_ts), "km": base_km, "soc": float(start_soc)}]
    for n in nodes[1:]:
        nk = float(n["km"])
        nt = float(n["ts"])
        ns = float(n["soc"])
        if nk <= cleaned[-1]["km"] + 0.05:
            continue
        if total_km and nk > base_km + float(total_km) + 0.25:
            continue
        cleaned.append({"ts": max(cleaned[-1]["ts"] + 5.0, nt), "km": nk, "soc": ns})

    target_end_km = base_km + span_km
    if cleaned[-1]["km"] < target_end_km - 0.15:
        cleaned.append({"ts": max(eff_end_ts, cleaned[-1]["ts"] + 20.0), "km": target_end_km, "soc": eff_end_soc})
    else:
        cleaned[-1]["km"] = target_end_km
        cleaned[-1]["soc"] = eff_end_soc
        if eff_end_ts > cleaned[-1]["ts"]:
            cleaned[-1]["ts"] = eff_end_ts

    min_seg_km = max(0.5, span_km / 26.0)
    merged: list[dict[str, float]] = [cleaned[0]]
    for cand in cleaned[1:-1]:
        if (cand["km"] - merged[-1]["km"]) >= min_seg_km and (cand["ts"] - merged[-1]["ts"]) >= 25.0:
            if (target_end_km - cand["km"]) >= min_seg_km * 0.50:
                merged.append(cand)
    merged.append(cleaned[-1])

    real_anchors: list[dict[str, float]] = [dict(n) for n in merged]
    was_refined = False
    if has_elev and span_km >= 1.5 and len(merged) < 14:
        merged = _refine_nodes_with_elevation(real_anchors, base_km, span_km, target_end_km)
        was_refined = True

    if len(merged) < 3:
        if len(cleaned) >= 3:
            mid_n = cleaned[len(cleaned) // 2]
            if cleaned[0]["km"] + 0.15 < mid_n["km"] < cleaned[-1]["km"] - 0.15:
                merged = [cleaned[0], mid_n, cleaned[-1]]
        if len(merged) < 3:
            return []

    dur_h = max(0.02, (merged[-1]["ts"] - merged[0]["ts"]) / 3600.0)
    trip_avg_spd = min(160.0, max(12.0, span_km / dur_h))

    eff_trip_cons = float(trip_cons or 0.0)
    if not (6.0 <= eff_trip_cons <= 55.0):
        if start_soc > eff_end_soc:
            cand_c = (((start_soc - eff_end_soc) / 100.0) * cap / span_km) * 100.0
            eff_trip_cons = cand_c if (6.0 <= cand_c <= 55.0) else learned_cons_kwh_100
        else:
            eff_trip_cons = learned_cons_kwh_100

    seg_elev_deltas: list[float] = []
    tot_elev_kwh = 0.0
    if has_elev and elevation_profile is not None:
        seg_elev_deltas, tot_elev_kwh = _compute_segment_elevation_deltas(
            merged, elevation_profile, base_km, span_km, mass_kg
        )
    trip_elev_avg_cons = ((tot_elev_kwh / max(0.25, span_km)) * 100.0) if has_elev else 0.0
    flat_trip_cons = max(7.0, eff_trip_cons - trip_elev_avg_cons)

    raw_segs: list[dict[str, Any]] = []
    for k in range(1, len(merged)):
        a = merged[k - 1]
        b = merged[k]
        dkm = b["km"] - a["km"]
        if dkm <= 0.05:
            continue
        dt_h = max(0.006, (b["ts"] - a["ts"]) / 3600.0)
        raw_spd = dkm / dt_h
        min_spd = max(12.0, trip_avg_spd * (0.55 if k == len(merged) - 1 else 0.35))
        max_spd = min(180.0, max(95.0, trip_avg_spd * 1.75))
        spd = min(max_spd, max(min_spd, raw_spd))

        elev_d = seg_elev_deltas[k - 1] if (has_elev and k - 1 < len(seg_elev_deltas)) else 0.0
        phys_prior = max(-14.0, min(62.0, flat_trip_cons * speed_consumption_factor(spd) + elev_d))

        is_synth = bool(b.get("synthetic"))
        obs_cons = (((a["soc"] - b["soc"]) / 100.0) * cap / dkm) * 100.0
        if has_elev:
            lo_obs = max(-14.0, phys_prior - 14.0)
            hi_obs = min(62.0, max(45.0, phys_prior + 18.0))
        else:
            lo_obs = max(-6.0, eff_trip_cons * 0.35)
            hi_obs = min(56.0, max(45.0, eff_trip_cons * 1.75))
        obs_clamped = max(lo_obs, min(hi_obs, obs_cons))

        if is_synth:
            alpha = 0.0 if not has_native_decimals else min(0.25, dkm / (dkm + 6.0))
        elif has_native_decimals:
            alpha = min(0.85, dkm / (dkm + 1.8))
        elif has_elev:
            alpha = min(0.42, dkm / (dkm + 12.0))
        else:
            alpha = min(0.60, dkm / (dkm + 10.0))

        seg_mid_km = (a["km"] + b["km"]) * 0.5
        seg_anc_idx = -1
        if was_refined and len(real_anchors) >= 3:
            for ai in range(len(real_anchors) - 1):
                if real_anchors[ai]["km"] - 1e-4 <= seg_mid_km <= real_anchors[ai + 1]["km"] + 1e-4:
                    seg_anc_idx = ai
                    break

        raw_segs.append(
            {
                "ts": b["ts"],
                "dkm": dkm,
                "km_mark": b["km"] - base_km,
                "spd": spd,
                "cons": (1.0 - alpha) * phys_prior + alpha * obs_clamped,
                "anchor_idx": seg_anc_idx,
            }
        )

    if len(raw_segs) < 2:
        return []

    if was_refined and len(real_anchors) >= 3:
        for ai in range(len(real_anchors) - 1):
            grp = [s for s in raw_segs if s.get("anchor_idx") == ai]
            anc_a = real_anchors[ai]
            anc_b = real_anchors[ai + 1]
            int_km = anc_b["km"] - anc_a["km"]
            if not grp or int_km < 1.5:
                continue
            grp_d = sum(s["dkm"] for s in grp)
            if grp_d <= 0.1:
                continue
            phys_int_mean = sum(s["cons"] * s["dkm"] for s in grp) / grp_d
            ds_int = anc_a["soc"] - anc_b["soc"]
            obs_int_cons = ((ds_int / 100.0) * cap / int_km) * 100.0
            lo_int = max(-14.0, phys_int_mean - 14.0)
            hi_int = min(62.0, max(45.0, phys_int_mean + 18.0))
            obs_int_clamped = max(lo_int, min(hi_int, obs_int_cons))
            if has_native_decimals:
                alpha_int = min(0.85, int_km / (int_km + 2.0))
            else:
                max_a = 0.78 if abs(ds_int) >= 2.0 else 0.62
                alpha_int = min(max_a, int_km / (int_km + 6.0))
            delta_int = alpha_int * (obs_int_clamped - phys_int_mean)
            for s in grp:
                s["cons"] = max(-14.0, min(62.0, s["cons"] + delta_int))

    tot_d = sum(s["dkm"] for s in raw_segs)
    w_mean = sum(s["cons"] * s["dkm"] for s in raw_segs) / max(0.1, tot_d)
    shift = eff_trip_cons - w_mean
    c_lo = -14.0 if has_elev else max(-6.0, eff_trip_cons * 0.30)
    c_hi = min(65.0, max(48.0, eff_trip_cons * 2.2))
    for s in raw_segs:
        s["cons"] = max(c_lo, min(c_hi, s["cons"] + shift))

    if len(raw_segs) >= 3:
        sm_vals = [
            0.15 * raw_segs[max(0, idx - 1)]["cons"]
            + 0.70 * s["cons"]
            + 0.15 * raw_segs[min(len(raw_segs) - 1, idx + 1)]["cons"]
            for idx, s in enumerate(raw_segs)
        ]
        for s, v in zip(raw_segs, sm_vals, strict=True):
            s["cons"] = v
        w_mean2 = sum(s["cons"] * s["dkm"] for s in raw_segs) / max(0.1, tot_d)
        shift2 = eff_trip_cons - w_mean2
        for s in raw_segs:
            s["cons"] = max(c_lo, min(c_hi, s["cons"] + shift2))

    fmt = format_hhmm or _default_hhmm
    total_energy_w = sum(s["cons"] * s["dkm"] for s in raw_segs)
    total_ds = max(0.0, float(start_soc) - eff_end_soc)
    cur_soc = float(start_soc)
    profile: list[dict[str, Any]] = []
    for idx, s in enumerate(raw_segs):
        if total_energy_w > 0.0 and total_ds > 0.0:
            cur_soc -= total_ds * ((s["cons"] * s["dkm"]) / total_energy_w)
        if idx == len(raw_segs) - 1:
            cur_soc = eff_end_soc
        km_m = round(span_km if idx == len(raw_segs) - 1 else s["km_mark"], 1)
        d_val = (km_m / 1.609344) if is_imperial else km_m
        d_unit = "mi" if is_imperial else "km"
        spd_val = (s["spd"] / 1.609344) if is_imperial else s["spd"]
        spd_unit = "mph" if is_imperial else "km/h"
        profile.append(
            {
                "label": f"{d_val:.0f} {d_unit}" if d_val >= 10 else f"{d_val:.1f} {d_unit}",
                "detail": f"{fmt(s['ts'])} · ~{round(spd_val)} {spd_unit}",
                "ts": int(s["ts"] * 1000),
                "kmMark": km_m,
                "socSub": round(cur_soc, 1),
                "speedKmh": round(s["spd"]),
                "consKwh100": round(s["cons"], 1),
            }
        )

    profile.insert(
        0,
        {
            "label": "0 mi" if is_imperial else "0 km",
            "detail": f"{fmt(start_ts)} · Start",
            "ts": int(start_ts * 1000),
            "kmMark": 0.0,
            "socSub": round(float(start_soc), 1),
            "speedKmh": profile[0]["speedKmh"],
            "consKwh100": profile[0]["consKwh100"],
        },
    )
    return profile


def extract_nodes_from_stored_profile(
    trip: dict[str, Any],
    *,
    battery_capacity_kwh: float,
    learned_cons_kwh_100: float,
) -> tuple[list[dict[str, float]], float, float, float, float, float] | None:
    """Reconstruct synthetic telemetry nodes from an existing stored trip profile for elevation re-computation."""
    km = float(trip.get("km") or 0.0)
    start_ts = float(trip.get("ts") or 0) / 1000.0
    if km < 0.5 or start_ts <= 0.0:
        return None

    dur_min = max(1.0, float(trip.get("driveDuration") or trip.get("duration") or max(2.0, km * 1.2)))
    end_ts = start_ts + dur_min * 60.0
    s0 = safe_float(trip.get("socStart"))
    s1 = safe_float(trip.get("socEnd"))
    if s0 is None:
        s0 = 50.0
    if s1 is None:
        cap = max(10.0, float(battery_capacity_kwh or 77.0))
        kwh = float(trip.get("kwh") or ((km * float(trip.get("consumption") or learned_cons_kwh_100)) / 100.0))
        s1 = max(0.0, s0 - (kwh / cap) * 100.0)

    start_km = safe_float(trip.get("startKm")) or 0.0
    old_prof = trip.get("profile") if isinstance(trip.get("profile"), list) else []
    nodes: list[dict[str, float]] = [{"ts": start_ts, "km": start_km, "soc": s0}]
    if len(old_prof) >= 2:
        for sp in old_prof[1:]:
            if not isinstance(sp, dict):
                continue
            mk = safe_float(sp.get("kmMark"))
            if mk is None or mk <= 0.05:
                continue
            sp_ts = (safe_float(sp.get("ts")) or 0.0) / 1000.0
            if sp_ts <= nodes[-1]["ts"]:
                sp_ts = start_ts + (min(km, mk) / max(0.1, km)) * (end_ts - start_ts)
            sp_soc = safe_float(sp.get("socSub"))
            if sp_soc is None:
                sp_soc = s0 - (min(km, mk) / max(0.1, km)) * max(0.0, s0 - s1)
            nodes.append({"ts": sp_ts, "km": start_km + mk, "soc": sp_soc})
    if len(nodes) < 2 or nodes[-1]["km"] < start_km + km - 0.15:
        nodes.append({"ts": end_ts, "km": start_km + km, "soc": s1})
    return (nodes, start_ts, start_km, s0, end_ts, s1)
