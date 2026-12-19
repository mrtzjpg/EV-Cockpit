"""Pure efficiency scoring, 3-zone motorway physics, optimal cruise speed & what-if tips (no HA dependencies)."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from . import safe_float
from .trip_math import (
    classify_precip_factor,
    cold_start_overhead_kwh_100,
    estimate_road_class_breakdown,
    interp_elevation_at_km,
    sigmoid_efficiency_score,
    wind_efficiency_factor,
)


def compute_effective_dc_avg_10_80_kw(
    charges: list[dict[str, Any]],
    *,
    vehicle_dc_avg_kw: float | None = None,
    default_dc_avg_kw: float = 100.0,
) -> float:
    """Return effective 10-80% DC average charging power (learned history -> catalog profile -> config)."""
    dc_avgs: list[float] = []
    for chg in charges:
        if str(chg.get("type") or "").upper() != "DC":
            continue
        kwh = float(chg.get("kwh") or 0.0)
        avg_kw = float(chg.get("avgKw") or 0.0)
        s0 = safe_float(chg.get("socStart"))
        s1 = safe_float(chg.get("socEnd"))
        if kwh >= 15.0 and 30.0 <= avg_kw <= 350.0:
            if s0 is None or s1 is None or (s0 <= 40.0 and s1 >= 65.0):
                dc_avgs.append(avg_kw)
    if len(dc_avgs) >= 2:
        dc_avgs.sort()
        return round(dc_avgs[len(dc_avgs) // 2], 1)
    prof_kw = safe_float(vehicle_dc_avg_kw)
    if prof_kw:
        return float(prof_kw)
    return max(25.0, float(default_dc_avg_kw or 100.0))


def speed_curve_cons_at_v(v_kmh: float, ref_rural: float, ref_motorway: float) -> float:
    """Physics consumption curve c(v) anchored to rural (75 km/h), motorway (130 km/h), and high-speed drag."""
    r_rural = float(ref_rural)
    r_mw130 = max(r_rural + 2.5, float(ref_motorway))
    v = max(30.0, min(210.0, float(v_kmh)))
    if v <= 130.0:
        a_low = max(4.0, (r_mw130 - r_rural) / 1.1275)
        c0_low = max(5.5, r_mw130 - a_low * 1.69)
        return c0_low + a_low * ((v / 100.0) ** 2)
    a_high = max((r_mw130 - r_rural) / 1.1275, 0.48 * r_mw130)
    return r_mw130 + a_high * (((v / 100.0) ** 2) - 1.69)


def compute_optimal_cruise_speed(
    ref_rural: float,
    ref_motorway: float,
    battery_capacity_kwh: float,
    dc_avg_10_80_kw: float,
) -> tuple[int, int]:
    """Compute time-optimal motorway cruise speed v_opt and penalty-free cap v_cap = max(130, v_opt)."""
    dc_kw = max(25.0, float(dc_avg_10_80_kw or 100.0))
    usable_leg_kwh = max(18.0, float(battery_capacity_kwh or 77.0) * 0.70)
    stop_overhead_h = 8.0 / 60.0

    best_v = 110
    best_t = float("inf")
    for v in range(95, 191):
        c = speed_curve_cons_at_v(float(v), ref_rural, ref_motorway)
        tot_h = (100.0 / float(v)) + (c / dc_kw) + (c / usable_leg_kwh) * stop_overhead_h
        if tot_h < best_t:
            best_t = tot_h
            best_v = v
    return (best_v, max(130, best_v))


def interp_learned_temp_factor(
    temp_c: float,
    buckets: dict[str, Any],
    *,
    has_heat_pump: bool = True,
) -> float:
    """Piecewise linear interpolation over learned ambient temperature efficiency buckets."""
    pts: list[tuple[float, float]] = [
        (-4.0, float((buckets.get("freezing") or {}).get("factor") or temp_efficiency_factor(-4.0, has_heat_pump=has_heat_pump, use_learned=False))),
        (4.0, float((buckets.get("cold") or {}).get("factor") or temp_efficiency_factor(4.0, has_heat_pump=has_heat_pump, use_learned=False))),
        (12.0, float((buckets.get("cool") or {}).get("factor") or temp_efficiency_factor(12.0, has_heat_pump=has_heat_pump, use_learned=False))),
        (20.0, float((buckets.get("mild") or {}).get("factor") or 1.0)),
        (29.0, float((buckets.get("hot") or {}).get("factor") or temp_efficiency_factor(29.0, has_heat_pump=has_heat_pump, use_learned=False))),
    ]
    t = float(temp_c)
    if t <= pts[0][0]:
        return max(0.82, min(1.60, pts[0][1] + max(0.0, pts[0][0] - t) * 0.008))
    if t >= pts[-1][0]:
        return max(0.82, min(1.45, pts[-1][1] + max(0.0, t - pts[-1][0]) * 0.003))
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        if x0 <= t <= x1:
            return y0 + ((t - x0) / max(0.1, x1 - x0)) * (y1 - y0)
    return 1.0


def temp_efficiency_factor(
    temp_c: float | None,
    *,
    has_heat_pump: bool = True,
    learned_weather_profile: dict[str, Any] | None = None,
    use_learned: bool = True,
) -> float:
    """Return consumption multiplier for ambient temperature (learned curve when available, else HVAC prior)."""
    if temp_c is None:
        return 1.0
    t = float(temp_c)
    if 15.0 <= t <= 22.0:
        prior = 1.0
    elif t < 15.0:
        rate = 0.0115 if has_heat_pump else 0.0145
        prior = 1.0 + rate * (15.0 - max(-20.0, t))
    else:
        prior = 1.0 + 0.005 * (min(45.0, t) - 22.0)

    if use_learned and isinstance(learned_weather_profile, dict):
        buckets = learned_weather_profile.get("buckets")
        if isinstance(buckets, dict) and learned_weather_profile.get("is_learned"):
            return round(interp_learned_temp_factor(t, buckets, has_heat_pump=has_heat_pump), 3)
    return round(prior, 3)


def infer_trip_motorway_speed(trip: dict[str, Any], mw_share: float) -> float:
    """Determine motorway cruise speed (km/h) from phone kinematics, profile segments, or trip avg speed."""
    dm = trip.get("drivingMetrics") if isinstance(trip.get("drivingMetrics"), dict) else {}
    mw_dm = safe_float(dm.get("motorwayAvgSpeedKmh"))
    if mw_dm is not None and 90.0 <= mw_dm <= 210.0:
        return mw_dm

    prof = trip.get("profile") if isinstance(trip.get("profile"), list) else []
    mw_spd_sum = 0.0
    mw_km_sum = 0.0
    prev_m = 0.0
    for sp in prof:
        if not isinstance(sp, dict):
            continue
        mk = safe_float(sp.get("kmMark"))
        spd = safe_float(sp.get("speedKmh"))
        if mk is not None and mk > prev_m + 0.05:
            dkm = mk - prev_m
            if spd is not None and spd >= 98.0:
                mw_spd_sum += spd * dkm
                mw_km_sum += dkm
            prev_m = mk
    if mw_km_sum >= 1.0:
        return round(mw_spd_sum / mw_km_sum, 1)

    avg_spd = safe_float(trip.get("avgSpeedKmh"))
    if avg_spd is not None and avg_spd >= 95.0 and mw_share >= 0.35:
        return round(min(185.0, avg_spd * 1.08), 1)
    return 130.0


def fit_segment_physics_params(ref_rural: float, ref_motorway: float) -> tuple[float, float]:
    """Fit rolling resistance F_roll_20 (N) and aero factor k_aero_20 (N/(m/s)^2) from 20 C references."""
    r_rural = float(ref_rural)
    r_mw130 = max(r_rural + 2.5, float(ref_motorway))
    eta_drive = 0.88
    p_aux_20_kw = 0.45

    e_trac_75 = max(4.0, r_rural - (p_aux_20_kw * 100.0 / 75.0))
    e_trac_130 = max(e_trac_75 + 2.0, r_mw130 - (p_aux_20_kw * 100.0 / 130.0))
    f_75 = e_trac_75 * eta_drive * 36.0
    f_130 = e_trac_130 * eta_drive * 36.0

    v1 = 75.0 / 3.6
    v2 = 130.0 / 3.6
    k_aero_20 = max(0.18, (f_130 - f_75) / max(1.0, (v2 * v2 - v1 * v1)))
    f_roll_20 = max(120.0, f_75 - k_aero_20 * (v1 * v1))
    return (f_roll_20, k_aero_20)


def estimate_aux_power_watts(temp_c: float | None, *, has_heat_pump: bool = True) -> float:
    """Estimate cabin HVAC + onboard electronics auxiliary draw (W) for segment duration physics."""
    base_w = 450.0
    if temp_c is None or 15.0 <= temp_c <= 22.0:
        return base_w
    if temp_c < 15.0:
        dt = 15.0 - max(-20.0, float(temp_c))
        slope = 80.0 if has_heat_pump else 120.0
        cap_w = 3000.0 if has_heat_pump else 4200.0
        return min(cap_w, base_w + dt * slope)
    return min(2200.0, base_w + (min(45.0, float(temp_c)) - 22.0) * 55.0)


def simulate_speed_cap_what_if(
    items: list[dict[str, Any]],
    *,
    ref_rural: float,
    ref_motorway: float,
    vehicle_weight_kg: float,
    has_heat_pump: bool,
    winter_tire_penalty_pct: float,
    dc_avg_10_80_kw: float,
    price_per_kwh: float,
    cap_kmh: float = 120.0,
    v_cap: int = 130,
    is_long_trip: bool = False,
    has_dc_stop: bool = False,
    total_trip_km: float | None = None,
) -> dict[str, Any] | None:
    """Segment-by-segment what-if simulation: slow only segments > cap_kmh down to cap_kmh."""
    f_roll_20, k_aero_20 = fit_segment_physics_params(ref_rural, ref_motorway)
    mass_kg = max(900.0, min(4000.0, float(vehicle_weight_kg or 1950.0)))
    g_acc, eta_drive, eta_regen = 9.81, 0.88, 0.70
    eff_wt_pct = float(winter_tire_penalty_pct)
    v_cap_ms = max(10.0, float(cap_kmh) / 3.6)

    fast_km = fast_spd_km = saved_kwh = extra_drive_sec = sum_km = 0.0
    seg_count_fast = 0
    used_elevation = False

    def _seg_bat_kwh(
        v_ms: float,
        k_aero: float,
        f_roll: float,
        hw_ms: float,
        d_m: float,
        dh_m: float,
        p_aux_w: float,
    ) -> float:
        v_air = max(0.0, v_ms + hw_ms)
        e_rad_j = (k_aero * v_air * v_air + f_roll) * d_m + mass_kg * g_acc * dh_m
        e_trac_j = (e_rad_j / eta_drive) if e_rad_j >= 0.0 else (e_rad_j * eta_regen)
        return (e_trac_j + p_aux_w * (d_m / v_ms)) / 3_600_000.0

    for it in items:
        if not isinstance(it, dict):
            continue
        it_km = max(0.0, float(it.get("km") or 0.0))
        sum_km += it_km
        prof = it.get("profile") if isinstance(it.get("profile"), list) else []
        elev_prof = it.get("elevationProfile") if isinstance(it.get("elevationProfile"), list) and len(it["elevationProfile"]) >= 2 else None
        temp_c = safe_float(it.get("ambientTempC"))
        rho_fac = max(0.90, min(1.15, 293.15 / (273.15 + max(-30.0, min(50.0, float(temp_c)))))) if temp_c is not None else 1.0

        f_tire = (1.0 + max(0.0, eff_wt_pct) / 100.0) if bool(it.get("winterTires")) else 1.0
        f_precip, _ = classify_precip_factor(it)
        f_roll = f_roll_20 * f_tire * f_precip
        k_aero = k_aero_20 * rho_fac
        hw_ms = max(-20.0, min(25.0, float(safe_float(it.get("headwindKmh")) or 0.0) / 3.6))
        p_aux_w = estimate_aux_power_watts(temp_c, has_heat_pump=has_heat_pump)

        it_fast_segs = 0
        if len(prof) >= 2 and it_km >= 0.5:
            prev_km = 0.0
            for idx, sp in enumerate(prof):
                if not isinstance(sp, dict):
                    continue
                mk = safe_float(sp.get("kmMark"))
                spd = safe_float(sp.get("speedKmh"))
                if idx == 0 and (mk is None or mk <= 0.05):
                    prev_km = max(0.0, float(mk or 0.0))
                    continue
                if mk is None or mk <= prev_km + 0.05:
                    continue
                dkm, km_a, km_b = mk - prev_km, prev_km, mk
                prev_km = mk
                if spd is None or spd <= cap_kmh:
                    continue

                eff_spd = min(200.0, float(spd))
                v_real_ms = eff_spd / 3.6
                d_m = dkm * 1000.0
                dh_m = 0.0
                if elev_prof is not None:
                    alt_a = interp_elevation_at_km(elev_prof, km_a, it_km)
                    alt_b = interp_elevation_at_km(elev_prof, km_b, it_km)
                    if alt_a is not None and alt_b is not None:
                        dh_m = alt_b - alt_a
                        used_elevation = True

                saved_kwh += (
                    _seg_bat_kwh(v_real_ms, k_aero, f_roll, hw_ms, d_m, dh_m, p_aux_w)
                    - _seg_bat_kwh(v_cap_ms, k_aero, f_roll, hw_ms, d_m, dh_m, p_aux_w)
                )
                extra_drive_sec += (d_m / v_cap_ms) - (d_m / v_real_ms)
                fast_km += dkm
                fast_spd_km += eff_spd * dkm
                seg_count_fast += 1
                it_fast_segs += 1

        if it_fast_segs == 0 and abs(cap_kmh - 120.0) < 0.5:
            dm = it.get("drivingMetrics") if isinstance(it.get("drivingMetrics"), dict) else None
            if dm:
                f120_km = safe_float(dm.get("fast120Km")) or 0.0
                f120_spd = safe_float(dm.get("fast120AvgSpeedKmh")) or 0.0
                if f120_km >= 0.8 and f120_spd > 120.5:
                    d_m = f120_km * 1000.0
                    v_real_ms = min(200.0, f120_spd) / 3.6
                    v_air_r = max(0.0, v_real_ms + hw_ms)
                    v_air_c = max(0.0, v_cap_ms + hw_ms)
                    real_sec = safe_float(dm.get("fast120Sec")) or (d_m / v_real_ms)
                    cap_sec = d_m / v_cap_ms
                    delta_aero_j = (k_aero * max(0.0, v_air_r * v_air_r - v_air_c * v_air_c) * d_m) / eta_drive
                    delta_aux_j = p_aux_w * max(0.0, cap_sec - real_sec)
                    saved_kwh += (delta_aero_j - delta_aux_j) / 3_600_000.0
                    extra_drive_sec += max(0.0, cap_sec - real_sec)
                    fast_km += f120_km
                    fast_spd_km += f120_spd * f120_km
                    seg_count_fast += 1

    if fast_km < 0.8 or seg_count_fast == 0:
        return None

    eff_total_km = float(total_trip_km) if total_trip_km is not None else sum_km
    fast_avg_spd = round(fast_spd_km / fast_km, 1)
    eff_price = max(0.05, float(price_per_kwh))
    extra_drive_min = round(extra_drive_sec / 60.0, 1)
    dc_kw = float(dc_avg_10_80_kw or 100.0)
    dc_relevant = bool(is_long_trip or has_dc_stop or eff_total_km >= 100.0 or fast_km >= 35.0)
    dc_charge_saved_min = round((max(0.0, saved_kwh) / max(25.0, dc_kw)) * 60.0, 1)
    net_time_diff_min = round(extra_drive_min - (dc_charge_saved_min if dc_relevant else 0.0), 1)
    time_efficient_fast = bool(
        dc_relevant
        and fast_avg_spd <= float(v_cap) + 3.0
        and net_time_diff_min >= 2.0
        and extra_drive_min > dc_charge_saved_min * 1.30
    )

    return {
        "capKmh": int(round(cap_kmh)),
        "fastKm": round(fast_km, 1),
        "fastAvgSpeedKmh": fast_avg_spd,
        "fastSegments": seg_count_fast,
        "savedKwh": round(saved_kwh, 2),
        "savedCost": round(max(0.0, saved_kwh) * eff_price, 2),
        "pricePerKwh": round(eff_price, 4),
        "extraDriveMin": extra_drive_min,
        "dcChargeSavedMin": dc_charge_saved_min,
        "dcAvgKw": round(dc_kw, 1),
        "dcRelevant": dc_relevant,
        "netTimeDiffMin": net_time_diff_min,
        "timeEfficientFast": time_efficient_fast,
        "usedElevation": used_elevation,
    }


def build_trip_suggestions(
    what_if: dict[str, Any] | None,
    *,
    currency_symbol: str,
    final_score: int | None,
    km: float,
    kwh: float,
    price_per_kwh: float,
    driving_metrics: dict[str, Any] | None = None,
    v_cap: int = 130,
    actual_adj_cons: float | None = None,
    expected_cons: float | None = None,
    max_speed_kmh: float | None = None,
    has_temp: bool = True,
    is_imperial: bool = False,
) -> list[dict[str, Any]]:
    """Build actionable, quantified improvement tips & what-if insights (kWh, cost & travel-time impact)."""
    tips: list[dict[str, Any]] = []
    sym = currency_symbol
    speed_saved_kwh = 0.0
    km_per_mi = 1.609344

    def _en_dist(km_val: float) -> str:
        val = (km_val / km_per_mi) if is_imperial else km_val
        unit = "mi" if is_imperial else "km"
        return f"{val:.0f} {unit}" if val >= 10.0 else f"{val:.1f} {unit}"

    def _en_spd(kmh_val: float) -> str:
        val = (kmh_val / km_per_mi) if is_imperial else kmh_val
        unit = "mph" if is_imperial else "km/h"
        return f"{val:.0f} {unit}"

    def _en_cons(kwh_100: float) -> str:
        if is_imperial:
            return f"{(100.0 / max(0.1, kwh_100)) / km_per_mi:.2f} mi/kWh"
        return f"{kwh_100:.1f} kWh/100 km"

    if isinstance(what_if, dict) and float(what_if.get("fastKm") or 0.0) >= 0.8 and float(what_if.get("savedKwh") or 0.0) >= 0.12:
        cap_v = int(what_if["capKmh"])
        f_km = float(what_if["fastKm"])
        f_spd = float(what_if["fastAvgSpeedKmh"])
        s_kwh = float(what_if["savedKwh"])
        s_cost = float(what_if["savedCost"])
        d_min = float(what_if["extraDriveMin"])
        c_min = float(what_if["dcChargeSavedMin"])
        n_min = float(what_if["netTimeDiffMin"])
        dc_rel = bool(what_if["dcRelevant"])
        speed_saved_kwh = s_kwh

        f_km_str = f"{f_km:.0f}" if f_km >= 10.0 else f"{f_km:.1f}"
        d_min_str = f"{d_min:.0f}" if d_min >= 2.0 else f"{d_min:.1f}"

        if what_if.get("timeEfficientFast"):
            tips.append({
                "kind": "time_balance", "savedKwh": s_kwh, "savedCost": s_cost,
                "extraDriveMin": d_min, "netTimeDiffMin": n_min, "fastKm": f_km,
                "fastAvgSpeedKmh": f_spd, "capKmh": cap_v,
                "titleDe": f"Reisezeit-Balance (Segmente > {cap_v} km/h)",
                "titleEn": f"Travel-time balance (segments > {_en_spd(cap_v)})",
                "detailDe": (
                    f"Auf {f_km_str} km mit Ø {f_spd:.0f} km/h verbrauchtest du ~{s_kwh:.2f} kWh "
                    f"({s_cost:.2f} {sym}) mehr als bei max. {cap_v} km/h – spart inkl. DC-Nachladen "
                    f"aber ~{n_min:.0f} Min netto (Fahrzeit -{d_min_str} Min, Laden +{c_min:.0f} Min)."
                ),
                "detailEn": (
                    f"Over {_en_dist(f_km)} at avg {_en_spd(f_spd)} you used ~{s_kwh:.2f} kWh "
                    f"({s_cost:.2f} {sym}) more than capping at {_en_spd(cap_v)}, but saved "
                    f"~{n_min:.0f} min net incl. DC charging (-{d_min_str} min driving, +{c_min:.0f} min charging)."
                ),
            })
        else:
            dc_note_de = f" (inkl. DC-Ladezeit netto +{max(0.0, n_min):.0f} Min)" if dc_rel and c_min >= 0.8 else ""
            dc_note_en = f" (net +{max(0.0, n_min):.0f} min incl. DC charging)" if dc_rel and c_min >= 0.8 else ""
            over_vopt_de = f" · über Optimal-Tempo {v_cap} km/h" if f_spd > float(v_cap) + 2.0 else ""
            over_vopt_en = f" · above optimal {_en_spd(v_cap)}" if f_spd > float(v_cap) + 2.0 else ""
            tips.append({
                "kind": "speed_cap", "savedKwh": s_kwh, "savedCost": s_cost,
                "extraDriveMin": d_min, "netTimeDiffMin": n_min, "fastKm": f_km,
                "fastAvgSpeedKmh": f_spd, "capKmh": cap_v,
                "titleDe": f"Was-wäre-wenn: Segmente > {cap_v} km/h{over_vopt_de}",
                "titleEn": f"What-if: segments > {_en_spd(cap_v)}{over_vopt_en}",
                "detailDe": (
                    f"{f_km_str} km mit Ø {f_spd:.0f} km/h auf max. {cap_v} km/h gedeckelt: "
                    f"spart ~{s_kwh:.2f} kWh ({s_cost:.2f} {sym}) bei +{d_min_str} Min Fahrzeit{dc_note_de}."
                ),
                "detailEn": (
                    f"Capping {_en_dist(f_km)} (avg {_en_spd(f_spd)}) to {_en_spd(cap_v)} saves "
                    f"~{s_kwh:.2f} kWh ({s_cost:.2f} {sym}) and adds +{d_min_str} min driving{dc_note_en}."
                ),
            })
    elif final_score is not None and max_speed_kmh is not None and max_speed_kmh > 120.5:
        tips.append({
            "kind": "speed_ok", "savedKwh": 0.0, "savedCost": 0.0, "extraDriveMin": 0.0,
            "titleDe": f"Was-wäre-wenn (> 120 km/h): Kurzspitze {max_speed_kmh:.0f} km/h",
            "titleEn": f"What-if (> {_en_spd(120)}): brief peak {_en_spd(max_speed_kmh)}",
            "detailDe": (
                f"Nur kurze Spitze bis {max_speed_kmh:.0f} km/h, aber keine längeren Abschnitte > 120 km/h im Fahrtprofil "
                f"– ein 120-km/h-Limit hätte auf dieser Strecke kaum Energie gespart."
            ),
            "detailEn": (
                f"Only a brief peak of {_en_spd(max_speed_kmh)} with no sustained > {_en_spd(120)} segments "
                f"— a {_en_spd(120)} cap would have saved negligible energy here."
            ),
        })

    if isinstance(driving_metrics, dict) and km >= 10.0 and kwh > 0.5:
        harsh_r = float(driving_metrics.get("harshRatio") or 0.0)
        avg_dv = float(driving_metrics.get("smoothnessAvgDv") or 0.0)
        if harsh_r >= 0.07 or avg_dv >= 6.8:
            save_frac = min(0.08, max(0.03, harsh_r * 0.35 + max(0.0, avg_dv - 5.5) * 0.006))
            est_kwh = round(kwh * save_frac, 2)
            est_cost = round(est_kwh * price_per_kwh, 2)
            if est_kwh >= 0.15:
                tips.append({
                    "kind": "smoothness", "savedKwh": est_kwh, "savedCost": est_cost, "extraDriveMin": 0.0,
                    "titleDe": "Gleichmäßiger beschleunigen & mehr ausrollen",
                    "titleEn": "Smoother acceleration & more coasting",
                    "detailDe": f"Vorausschauenderes Rollen und Rekuperieren spart geschätzt ~{est_kwh:.2f} kWh ({est_cost:.2f} {sym}) – ganz ohne Zeitverlust (+0 Min).",
                    "detailEn": f"Anticipatory coasting/regen could save ~{est_kwh:.2f} kWh ({est_cost:.2f} {sym}) with zero extra travel time (+0 min).",
                })

    if (
        final_score is not None and actual_adj_cons is not None and expected_cons is not None
        and expected_cons > 1.0 and actual_adj_cons > expected_cons * 1.03 and km >= 5.0
    ):
        excess_kwh = round(((actual_adj_cons - expected_cons) * km) / 100.0, 2)
        excess_cost = round(excess_kwh * price_per_kwh, 2)
        diff_pct = int(round(((actual_adj_cons / expected_cons) - 1.0) * 100.0))
        if excess_kwh >= 0.15 and speed_saved_kwh < excess_kwh * 0.65:
            no_temp_de = " (Tipp: Wetterdaten per „Wetter nachladen“ rückwirkend abrufen, falls Temperatur/Wind noch fehlen.)" if not has_temp else ""
            no_temp_en = " (Tip: fetch historical weather to factor in temp, wind & rain.)" if not has_temp else ""
            sprint_de = f"kurze Tempospitzen (bis {max_speed_kmh:.0f} km/h) vermeiden, " if (max_speed_kmh is not None and max_speed_kmh >= 115.0) else ""
            sprint_en = f"avoiding brief high-speed sprints (up to {_en_spd(max_speed_kmh)}), " if (max_speed_kmh is not None and max_speed_kmh >= 115.0) else ""
            tips.append({
                "kind": "consumption_gap", "savedKwh": excess_kwh, "savedCost": excess_cost, "extraDriveMin": 0.0,
                "titleDe": f"Einsparpotenzial: +{diff_pct} % über Soll-Verbrauch",
                "titleEn": f"Savings potential: +{diff_pct}% above expected",
                "detailDe": (
                    f"Mit Soll-Verbrauch ({expected_cons:.1f} kWh/100 km) hättest du ~{excess_kwh:.2f} kWh "
                    f"({excess_cost:.2f} {sym}) gespart – ohne Zeitverlust (+0 Min), z. B. durch "
                    f"{sprint_de}sanfteres Beschleunigen, längeres Ausrollen/Rekuperieren oder moderatere Heizung.{no_temp_de}"
                ),
                "detailEn": (
                    f"Reaching expected consumption ({_en_cons(expected_cons)}) would have saved "
                    f"~{excess_kwh:.2f} kWh ({excess_cost:.2f} {sym}) with +0 min delay, e.g. by "
                    f"{sprint_en}gentler acceleration, longer coasting/regen, or lower HVAC load.{no_temp_en}"
                ),
            })

    if final_score is not None and not any(t.get("kind") in ("speed_cap", "consumption_gap", "smoothness") for t in tips):
        if final_score >= 85:
            tips.append({
                "kind": "great_efficiency", "savedKwh": 0.0, "savedCost": 0.0, "extraDriveMin": 0.0,
                "titleDe": "Sehr effiziente Fahrweise",
                "titleEn": "Very efficient driving",
                "detailDe": "Kaum Einsparpotenzial – alle Segmente lagen im effizienten Bereich (≤ 120 km/h bzw. im Soll).",
                "detailEn": f"Minimal savings left — all segments were driven efficiently (≤ {_en_spd(120)} / on target).",
            })
        elif final_score >= 70 and km >= 10.0 and kwh > 0.5:
            eco_kwh = round(kwh * 0.05, 2)
            eco_cost = round(eco_kwh * price_per_kwh, 2)
            tips.append({
                "kind": "great_efficiency", "savedKwh": eco_kwh, "savedCost": eco_cost, "extraDriveMin": 0.0,
                "titleDe": "Effizient im Soll (≤ 120 km/h)",
                "titleEn": f"On target (≤ {_en_spd(120)})",
                "detailDe": f"Kein Tempo-Einsparpotenzial > 120 km/h. Mit noch ruhigerem Ausrollen/Rekuperieren wären ca. ~{eco_kwh:.2f} kWh ({eco_cost:.2f} {sym}) zusätzlich drin (+0 Min).",
                "detailEn": f"No speed savings above {_en_spd(120)}. Extra-smooth coasting/regen could save another ~{eco_kwh:.2f} kWh ({eco_cost:.2f} {sym}) (+0 min).",
            })

    return tips


def score_single_trip_or_leg(
    trip: dict[str, Any],
    *,
    battery_capacity_kwh: float,
    vehicle_weight_kg: float,
    has_heat_pump: bool,
    ref_urban: float,
    ref_rural: float,
    ref_motorway: float,
    score_calibration_factor: float,
    winter_tire_penalty_pct: float,
    dc_avg_10_80_kw: float,
    price_per_kwh: float,
    currency_symbol: str,
    has_native_decimals: bool = False,
    learned_weather_profile: dict[str, Any] | None = None,
    apply_cold_start: bool = True,
    pre_dc_stop: bool = False,
    v_cap: int | None = None,
    v_opt: int | None = None,
    compute_wind_components: Callable[[Any, float, float, dict[str, float]], tuple[float, float]] | None = None,
    is_imperial: bool = False,
) -> dict[str, Any]:
    """Compute cross-brand 1-100 efficiency score incl. weather, wind, road class & what-if suggestions."""
    km = max(0.0, float(trip.get("km") or 0.0))
    cap = max(10.0, float(battery_capacity_kwh or 77.0))
    raw_cons = safe_float(trip.get("consumption"))
    adj_cons = safe_float(trip.get("elevAdjustedCons"))
    eff_cons = adj_cons if (adj_cons is not None and 5.0 <= adj_cons <= 58.0) else raw_cons

    if v_opt is None or v_cap is None:
        v_opt, v_cap = compute_optimal_cruise_speed(ref_rural, ref_motorway, cap, dc_avg_10_80_kw)

    rc = trip.get("roadClassBreakdown") if isinstance(trip.get("roadClassBreakdown"), dict) else estimate_road_class_breakdown(trip)
    u_km, r_km, m_km = max(0.0, float(rc.get("urban") or 0.0)), max(0.0, float(rc.get("rural") or 0.0)), max(0.0, float(rc.get("motorway") or 0.0))
    rc_tot = u_km + r_km + m_km
    w_u, w_r, w_m = (u_km / rc_tot, r_km / rc_tot, m_km / rc_tot) if rc_tot > 0.05 else (0.35, 0.45, 0.20)

    v_mw = infer_trip_motorway_speed(trip, w_m)
    if v_mw <= 130.0:
        ref_mw, mw_zone = float(ref_motorway), "eco_or_130"
    elif v_mw <= float(v_cap):
        ref_mw, mw_zone = speed_curve_cons_at_v(v_mw, ref_rural, ref_motorway), "optimal_corridor"
    else:
        ref_mw, mw_zone = speed_curve_cons_at_v(float(v_cap), ref_rural, ref_motorway), "above_v_opt"

    e_mix = (w_u * ref_urban) + (w_r * ref_rural) + (w_m * ref_mw)
    temp_c = safe_float(trip.get("ambientTempC"))
    f_temp = temp_efficiency_factor(temp_c, has_heat_pump=has_heat_pump, learned_weather_profile=learned_weather_profile)
    f_precip, precip_type = classify_precip_factor(trip)
    if (
        precip_type in ("rain", "heavy_rain", "damp")
        and isinstance(learned_weather_profile, dict)
        and float(learned_weather_profile.get("wet_weight") or 0.0) > 0.0
    ):
        lw = float(learned_weather_profile.get("wet_factor") or 1.055)
        f_precip = round(max(1.0, min(1.25, 1.0 + (f_precip - 1.0) * (max(0.0, lw - 1.0) / 0.055))), 3)

    hw_kmh, cw_kmh = safe_float(trip.get("headwindKmh")), safe_float(trip.get("crosswindKmh"))
    wspd_kmh, wdir_deg = safe_float(trip.get("windSpeedKmh")), safe_float(trip.get("windDirDeg"))
    if hw_kmh is None and wspd_kmh is not None and wdir_deg is not None and compute_wind_components is not None:
        hw_kmh, cw_kmh = compute_wind_components(trip.get("track"), wspd_kmh, wdir_deg, rc)
    v_rep = safe_float(trip.get("avgSpeedKmh")) or (w_u * 35.0 + w_r * 75.0 + w_m * min(130.0, v_mw))
    f_roll_20, k_aero_20 = fit_segment_physics_params(ref_rural, ref_motorway)
    f_wind = wind_efficiency_factor(hw_kmh, cw_kmh, v_rep, f_roll_20, k_aero_20)

    is_winter_tire = bool(trip.get("winterTires"))
    eff_wt_pct = float(winter_tire_penalty_pct)
    f_tire = (1.0 + max(0.0, eff_wt_pct) / 100.0) if is_winter_tire else 1.0

    cold_start_add = cold_start_overhead_kwh_100(km, temp_c) if apply_cold_start else 0.0
    precond_add = (min(1.2, max(0.0, (8.0 - temp_c) * 0.12)) / km) * 100.0 if (pre_dc_stop and temp_c is not None and temp_c < 8.0 and km >= 5.0) else 0.0

    e_soll_no_tire = (e_mix * f_temp * f_precip * f_wind * score_calibration_factor) + cold_start_add + precond_add
    e_soll = (e_mix * f_temp * f_precip * f_wind * f_tire * score_calibration_factor) + cold_start_add + precond_add

    dm = trip.get("drivingMetrics") if isinstance(trip.get("drivingMetrics"), dict) else None
    style_score = max(1, min(100, int(round(float(dm["styleScore"]))))) if (dm and safe_float(dm.get("styleScore")) is not None) else None

    s0_raw, s1_raw = safe_float(trip.get("socStartRaw")), safe_float(trip.get("socEndRaw"))
    native_dec = bool(
        has_native_decimals
        or (s0_raw is not None and abs(s0_raw - round(s0_raw)) > 0.02)
        or (s1_raw is not None and abs(s1_raw - round(s1_raw)) > 0.02)
    )
    soc_step_pct = 0.05 if native_dec else 0.50
    soc_unc_kwh_100 = round(((soc_step_pct / 100.0) * cap / max(0.5, km)) * 100.0, 1)

    raw_plausible = raw_cons is not None and 6.0 <= raw_cons <= 55.0 and km >= 0.4
    no_soc_drop = not native_dec and s0_raw is not None and s1_raw is not None and s0_raw <= s1_raw and km >= 4.0
    has_elev, has_temp = adj_cons is not None, temp_c is not None
    has_good_road = bool(trip.get("mapMatched") or trip.get("roadSegments") or trip.get("gpsSource") == "phone_hybrid")

    if not raw_plausible:
        confidence, confidence_reason = "low", "implausible_cons"
    elif no_soc_drop:
        confidence, confidence_reason = "low", "no_soc_drop"
    elif native_dec:
        if km >= 5.0 and (has_elev or has_good_road):
            confidence, confidence_reason = "high", "obd_high"
        elif km >= 3.0:
            confidence, confidence_reason = "medium", "obd_short"
        else:
            confidence, confidence_reason = "low", "too_short_obd"
    else:
        if km >= 45.0 and has_elev:
            confidence, confidence_reason = "high", "long_trip_high"
        elif km >= 45.0:
            confidence, confidence_reason = "medium", "missing_elevation"
        elif km >= 20.0:
            confidence, confidence_reason = "medium", "medium_distance_no_obd"
        else:
            confidence, confidence_reason = "low", "too_short_no_obd"

    ratio = ratio_no_tire = None
    eff_score = None
    if eff_cons is not None and e_soll > 1.0 and raw_plausible and not no_soc_drop:
        ratio = round(eff_cons / e_soll, 4)
        ratio_no_tire = round(eff_cons / max(1.0, e_soll_no_tire), 4)
        eff_score = sigmoid_efficiency_score(ratio)

    final_score: int | None = None
    score_mode = "none"
    if confidence in ("high", "medium") and eff_score is not None:
        if style_score is not None:
            final_score = max(1, min(100, int(round(0.70 * eff_score + 0.30 * style_score))))
            score_mode = "hybrid"
        else:
            final_score, score_mode = eff_score, "efficiency"

    what_if = simulate_speed_cap_what_if(
        [trip],
        ref_rural=ref_rural,
        ref_motorway=ref_motorway,
        vehicle_weight_kg=vehicle_weight_kg,
        has_heat_pump=has_heat_pump,
        winter_tire_penalty_pct=eff_wt_pct,
        dc_avg_10_80_kw=dc_avg_10_80_kw,
        price_per_kwh=price_per_kwh,
        cap_kmh=120.0,
        v_cap=v_cap,
        is_long_trip=bool(km >= 100.0 or pre_dc_stop),
        has_dc_stop=pre_dc_stop,
        total_trip_km=km,
    )
    trip_kwh = float(trip.get("kwh") or ((km * (eff_cons or e_soll)) / 100.0))
    suggestions = build_trip_suggestions(
        what_if,
        currency_symbol=currency_symbol,
        final_score=final_score,
        km=km,
        kwh=trip_kwh,
        price_per_kwh=price_per_kwh,
        driving_metrics=dm,
        v_cap=v_cap,
        actual_adj_cons=eff_cons,
        expected_cons=e_soll,
        max_speed_kmh=safe_float(trip.get("maxSpeedKmh")),
        has_temp=has_temp,
        is_imperial=is_imperial,
    )

    return {
        "score": final_score, "efficiencyScore": eff_score, "styleScore": style_score,
        "scoreMode": score_mode, "confidence": confidence, "confidenceReason": confidence_reason,
        "socUncertaintyKwh100": soc_unc_kwh_100, "hasNativeDecimals": native_dec,
        "expectedCons": round(e_soll, 1), "expectedNoTireCons": round(e_soll_no_tire, 1),
        "actualAdjCons": round(eff_cons, 1) if eff_cons is not None else None,
        "ratio": ratio, "ratioNoTire": ratio_no_tire,
        "tempFactor": f_temp, "tireFactor": round(f_tire, 3),
        "wetFactor": round(f_precip, 3), "precipFactor": round(f_precip, 3), "precipType": precip_type,
        "windFactor": round(f_wind, 3), "headwindKmh": hw_kmh, "crosswindKmh": cw_kmh, "windSpeedKmh": wspd_kmh,
        "coldStartAdd": round(cold_start_add, 2), "precondAdd": round(precond_add, 2),
        "motorwaySpeedKmh": round(v_mw, 0), "motorwayZone": mw_zone,
        "vOptKmh": v_opt, "vCapKmh": v_cap, "hasTemp": has_temp, "hasElev": has_elev,
        "whatIf": what_if, "suggestions": suggestions,
    }
