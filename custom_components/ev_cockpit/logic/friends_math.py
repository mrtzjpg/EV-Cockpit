"""Pure zero-server catalog profile export and P2P friends stats sanitization math."""
from __future__ import annotations

import re
from typing import Any

from . import safe_float
from .trip_math import estimate_road_class_breakdown


def build_anonymized_catalog_profile_data(
    trips: list[dict[str, Any]],
    charges: list[dict[str, Any]],
    *,
    vehicle_profile: dict[str, Any] | None,
    ref_urban_kwh_100: float,
    ref_rural_kwh_100: float,
    ref_motorway_kwh_100: float,
    dc_base_avg_kw: float,
    battery_capacity_kwh: float,
    vehicle_weight_kg: float,
    vehicle_has_heat_pump: bool,
    vehicle_profile_id: str,
    friend_vehicle_label: str,
    vehicle_name: str,
    ev_cockpit_version: str,
    default_dc_shape: list[tuple[int, float]] | tuple[tuple[int, float], ...],
    learned_weather_profile: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build strictly anonymized catalog profile (20 C refs, 10-80% DC curve, learned weather factors)."""
    prof = vehicle_profile or {}
    ref_u = float(ref_urban_kwh_100)
    ref_r = float(ref_rural_kwh_100)
    ref_m = float(ref_motorway_kwh_100)

    rc_20c_kwh: dict[str, float] = {"urban": 0.0, "rural": 0.0, "motorway": 0.0}
    rc_km: dict[str, float] = {"urban": 0.0, "rural": 0.0, "motorway": 0.0}
    valid_trips = 0
    valid_km = 0.0

    for t in trips:
        if not isinstance(t, dict) or t.get("defective"):
            continue
        t_km = safe_float(t.get("km"))
        if t_km is None or t_km < 3.0:
            continue
        det = t.get("scoreDetails") if isinstance(t.get("scoreDetails"), dict) else {}
        conf = str(t.get("scoreConfidence") or det.get("confidence") or "")
        if conf not in ("high", "medium") and t_km < 8.0:
            continue
        act_c = safe_float(det.get("actualAdjCons"))
        if act_c is None:
            act_c = safe_float(t.get("consumption"))
        if act_c is None or not (7.0 <= act_c <= 55.0):
            continue

        tf = float(det.get("tempFactor") or 1.0)
        wf = float(det.get("windFactor") or 1.0)
        pf = float(det.get("precipFactor") or det.get("wetFactor") or 1.0)
        trf = float(det.get("tireFactor") or 1.0)
        env_factor = max(0.85, min(1.65, tf * wf * pf * trf))
        norm_ist_kwh = ((act_c / env_factor) / 100.0) * t_km

        rc = (
            t.get("roadClassBreakdown")
            if isinstance(t.get("roadClassBreakdown"), dict)
            else estimate_road_class_breakdown(t)
        )
        u_k = max(0.0, float(rc.get("urban") or 0.0))
        r_k = max(0.0, float(rc.get("rural") or 0.0))
        m_k = max(0.0, float(rc.get("motorway") or 0.0))
        rc_sum = u_k + r_k + m_k
        if rc_sum <= 0.05:
            continue
        sc_rc = t_km / rc_sum
        u_k *= sc_rc
        r_k *= sc_rc
        m_k *= sc_rc

        e_base = u_k * ref_u + r_k * ref_r + m_k * ref_m
        if e_base <= 0.01:
            continue
        for rkey, rkm, rref in (("urban", u_k, ref_u), ("rural", r_k, ref_r), ("motorway", m_k, ref_m)):
            if rkm > 0.2:
                frac = (rkm * rref) / e_base
                rc_20c_kwh[rkey] += norm_ist_kwh * frac
                rc_km[rkey] += rkm

        valid_trips += 1
        valid_km += t_km

    min_class_km = 15.0
    meas_u = round((rc_20c_kwh["urban"] / rc_km["urban"]) * 100.0, 1) if rc_km["urban"] >= min_class_km else None
    meas_r = round((rc_20c_kwh["rural"] / rc_km["rural"]) * 100.0, 1) if rc_km["rural"] >= min_class_km else None
    meas_m = round((rc_20c_kwh["motorway"] / rc_km["motorway"]) * 100.0, 1) if rc_km["motorway"] >= min_class_km else None

    out_u = meas_u if (meas_u is not None and 8.0 <= meas_u <= 32.0) else round(ref_u, 1)
    out_r = meas_r if (meas_r is not None and 9.0 <= meas_r <= 34.0) else round(ref_r, 1)
    out_m = meas_m if (meas_m is not None and 12.0 <= meas_m <= 42.0) else round(ref_m, 1)

    dc_buckets: dict[int, list[float]] = {}
    dc_peaks: list[float] = []
    dc_sessions = 0
    for chg in charges:
        if not isinstance(chg, dict) or str(chg.get("type") or "").upper() != "DC":
            continue
        curve = chg.get("curve") or []
        if len(curve) < 3:
            continue
        pk = max([float(p.get("kw") or 0.0) for p in curve if isinstance(p, dict)] + [float(chg.get("peakKw") or 0.0)])
        if pk < 24.0:
            continue
        dc_sessions += 1
        dc_peaks.append(pk)
        for pt in curve:
            if not isinstance(pt, dict):
                continue
            ps = safe_float(pt.get("soc"))
            pk_pt = safe_float(pt.get("kw"))
            if ps is None or pk_pt is None or pk_pt < 3.0:
                continue
            bucket = int(round(ps / 5.0) * 5)
            if 5 <= bucket <= 95:
                dc_buckets.setdefault(bucket, []).append(pk_pt)

    curve_5pct: list[list[Any]] = []
    dc_source = "profile_fallback"
    if dc_sessions >= 1 and len(dc_buckets) >= 3:
        dc_source = "measured"
        dc_peak_kw = round(max(dc_peaks), 1)
        for b in range(10, 100, 5):
            vals = sorted(dc_buckets.get(b) or [])
            if vals:
                mid = vals[len(vals) // 2]
                avg_b = round(sum(vals) / len(vals), 1)
                curve_5pct.append([b, round((mid + avg_b) / 2.0, 1)])
        in_win = [kw for s, kw in curve_5pct if 10 <= s <= 80]
        dc_avg_10_80 = round(sum(in_win) / len(in_win), 1) if in_win else round(float(dc_base_avg_kw or 95.0), 1)
    else:
        dc_peak_kw = round(float(prof.get("dc_peak_kw") or max(45.0, float(dc_base_avg_kw or 95.0) * 1.28)), 1)
        dc_avg_10_80 = round(float(prof.get("dc_avg_10_80_kw") or dc_base_avg_kw or 95.0), 1)
        raw_curve = prof.get("dc_curve") or [(s, round(dc_peak_kw * frac, 1)) for s, frac in default_dc_shape]
        curve_5pct = [[int(round(float(s))), round(float(kw), 1)] for s, kw in raw_curve if 10 <= float(s) <= 95]

    make = str(prof.get("make") or "").strip()
    model = str(prof.get("model") or friend_vehicle_label or vehicle_name or "Custom EV").strip()[:48]
    variant = str(prof.get("variant") or f"{round(battery_capacity_kwh, 1)} kWh").strip()[:48]
    pid_slug = str(vehicle_profile_id or "custom_ev").strip()
    if pid_slug == "custom":
        pid_slug = re.sub(r"[^a-z0-9]+", "_", f"{make}_{model}".lower()).strip("_") or "custom_ev"

    label = str(prof.get("label") or f"{make} {model} ({variant})".strip()).strip()
    tuple_preview = (
        f'("{pid_slug}", "{make or "Make"}", "{model}", "{variant}", '
        f'{round(battery_capacity_kwh, 1)}, {int(round(vehicle_weight_kg))}, '
        f'{bool(vehicle_has_heat_pump)}, 11.0, {dc_peak_kw}, {dc_avg_10_80}, '
        f'{out_u}, {out_r}, {out_m})'
    )

    extra_weather: dict[str, Any] = {}
    if isinstance(learned_weather_profile, dict) and learned_weather_profile.get("is_learned"):
        extra_weather["learned_weather_factors"] = {
            "wet_factor": learned_weather_profile.get("wet_factor"),
            "buckets": {
                k: {"factor": b.get("factor"), "sample_km": b.get("km")}
                for k, b in (learned_weather_profile.get("buckets") or {}).items()
            },
        }

    return {
        "schema_version": 1,
        "ev_cockpit_version": ev_cockpit_version,
        "anonymized": True,
        "profile_id": pid_slug,
        "vehicle_label": label[:80],
        "usable_kwh": round(float(battery_capacity_kwh), 1),
        "weight_kg": int(round(float(vehicle_weight_kg))),
        "has_heat_pump": bool(vehicle_has_heat_pump),
        "ref_20c_kwh_100": {
            "urban": out_u,
            "rural": out_r,
            "motorway_130": out_m,
            "sources": {
                "urban": "measured" if meas_u is not None else "configured",
                "rural": "measured" if meas_r is not None else "configured",
                "motorway_130": "measured" if meas_m is not None else "configured",
            },
            "sample_trips": valid_trips,
            "sample_km": round(valid_km, 0),
        },
        "dc_charging": {
            "source": dc_source,
            "dc_peak_kw": dc_peak_kw,
            "dc_avg_10_80_kw": dc_avg_10_80,
            "sample_dc_sessions": dc_sessions,
            "curve_5pct": curve_5pct,
        },
        **extra_weather,
        "catalog_tuple_preview": tuple_preview,
    }


def build_friend_stats_packet_data(
    *,
    sender_id: str,
    efficiency_summary: dict[str, Any],
    ym: str,
    updated_at_iso: str,
    friend_nickname: str,
    friend_vehicle_label: str,
    vehicle_profile_label: str,
    vehicle_name: str,
) -> dict[str, Any]:
    """Build a compact privacy-safe friend stats packet without GPS coordinates, VINs, or trips."""
    cur_m = (efficiency_summary.get("by_month") or {}).get(ym) or efficiency_summary.get("period_30d") or {}
    comp = cur_m.get("comparison") if isinstance(cur_m.get("comparison"), dict) else {}

    def _int_or_none(v: Any) -> int | None:
        fv = safe_float(v)
        return int(round(fv)) if fv is not None else None

    def _round_or_none(v: Any, nd: int = 1) -> float | None:
        fv = safe_float(v)
        return round(fv, nd) if fv is not None else None

    nickname = (friend_nickname or vehicle_name or "EV Driver").strip()[:32]
    vehicle = (friend_vehicle_label or vehicle_profile_label or vehicle_name or "EV").strip()[:48]

    return {
        "schema": 1,
        "sender_id": sender_id,
        "nickname": nickname,
        "vehicle": vehicle,
        "month": ym,
        "month_score": _int_or_none(cur_m.get("score")),
        "score_30d": _int_or_none(efficiency_summary.get("score_30d")),
        "avg_cons_kwh_100": _round_or_none(cur_m.get("actual_cons"), 1),
        "km_per_day": _round_or_none(cur_m.get("km_per_day"), 1),
        "km_per_day_delta_pct": _int_or_none(comp.get("km_per_day_delta_pct")),
        "month_km": _round_or_none(cur_m.get("total_km_all") or cur_m.get("km"), 0),
        "updated_at": updated_at_iso,
    }


def sanitize_friend_packet_data(
    raw: Any,
    *,
    own_sender_id: str,
    default_month: str,
    default_updated_at: str,
    source: str = "webhook",
) -> dict[str, Any] | None:
    """Strictly validate, clamp, and allowlist-filter an incoming peer packet."""
    if not isinstance(raw, dict):
        return None
    sid = str(raw.get("sender_id") or "").strip()[:48]
    nick = str(raw.get("nickname") or "").strip()[:32]
    if not sid or not nick or sid == own_sender_id:
        return None

    veh = str(raw.get("vehicle") or "EV").strip()[:48]
    month = str(raw.get("month") or default_month).strip()[:7]

    def _clamp_int(key: str, lo: int, hi: int) -> int | None:
        v = safe_float(raw.get(key))
        if v is None:
            return None
        return max(lo, min(hi, int(round(v))))

    def _clamp_float(key: str, lo: float, hi: float, nd: int = 1) -> float | None:
        v = safe_float(raw.get(key))
        if v is None:
            return None
        return round(max(lo, min(hi, v)), nd)

    updated_at = str(raw.get("updated_at") or default_updated_at).strip()[:40]
    return {
        "schema": 1,
        "sender_id": sid,
        "nickname": nick,
        "vehicle": veh,
        "month": month,
        "month_score": _clamp_int("month_score", 1, 100),
        "score_30d": _clamp_int("score_30d", 1, 100),
        "avg_cons_kwh_100": _clamp_float("avg_cons_kwh_100", 5.0, 60.0, 1),
        "km_per_day": _clamp_float("km_per_day", 0.0, 2000.0, 1),
        "km_per_day_delta_pct": _clamp_int("km_per_day_delta_pct", -100, 500),
        "month_km": _clamp_float("month_km", 0.0, 50000.0, 0),
        "updated_at": updated_at,
        "source": str(source or "webhook")[:16],
    }
