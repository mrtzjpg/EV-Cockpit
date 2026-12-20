"""Pure EV Wrapped calculation engine, official country benchmarks, quizzes & Variante B schedule."""
from __future__ import annotations

import hashlib
from collections import Counter
from datetime import datetime
from typing import Any

from . import safe_float
from .trip_stats import compute_period_efficiency_score
from .wrapped_explorer import compute_explorer_summary

EARTH_CIRCUMFERENCE_KM = 40075.0
EVEREST_M = 8849.0
TREE_CO2_KG_PER_YEAR = 12.5
EV_CLASS_FALLBACK_KWH_100 = 19.5
AVG_AC_SHARE_PCT = 78.0

# Official annual passenger-car mileage, household electricity & ICE fleet CO2 benchmarks
COUNTRY_BENCHMARKS: dict[str, dict[str, Any]] = {
    "DE": {"annual_km": 12300.0, "km_source": "KBA", "household_kwh": 3000.0, "hh_source": "Destatis", "ice_g_co2_km": 150.0},
    "AT": {"annual_km": 13200.0, "km_source": "Statistik Austria", "household_kwh": 3600.0, "hh_source": "E-Control", "ice_g_co2_km": 148.0},
    "CH": {"annual_km": 13400.0, "km_source": "BFS", "household_kwh": 3500.0, "hh_source": "BFE", "ice_g_co2_km": 145.0},
    "FR": {"annual_km": 12200.0, "km_source": "SDES", "household_kwh": 3700.0, "hh_source": "RTE", "ice_g_co2_km": 142.0},
    "ES": {"annual_km": 12100.0, "km_source": "DGT", "household_kwh": 3300.0, "hh_source": "REE", "ice_g_co2_km": 146.0},
    "PT": {"annual_km": 11900.0, "km_source": "Eurostat", "household_kwh": 3200.0, "hh_source": "DGEG", "ice_g_co2_km": 144.0},
    "GB": {"annual_km": 11100.0, "km_source": "UK DfT", "household_kwh": 2700.0, "hh_source": "Ofgem", "ice_g_co2_km": 155.0},
    "US": {"annual_km": 21700.0, "km_source": "FHWA", "household_kwh": 10500.0, "hh_source": "EIA", "ice_g_co2_km": 230.0},
    "EU": {"annual_km": 11800.0, "km_source": "Eurostat", "household_kwh": 3200.0, "hh_source": "Eurostat", "ice_g_co2_km": 148.0},
}

_KM_TO_MI = 0.621371192


def get_country_benchmark(country_code: str | None) -> tuple[str, dict[str, Any]]:
    cc = str(country_code or "EU").strip().upper()[:2]
    if cc in COUNTRY_BENCHMARKS:
        return cc, COUNTRY_BENCHMARKS[cc]
    return "EU", COUNTRY_BENCHMARKS["EU"]


def _row_date_str(row: dict[str, Any]) -> str:
    raw = str(row.get("date") or "").strip()
    if len(raw) >= 10 and raw[4] == "-" and raw[7] == "-":
        return raw[:10]
    ts = safe_float(row.get("ts") or row.get("start_ts"))
    if ts is not None and ts > 0:
        sec = ts / 1000.0 if ts > 1e12 else ts
        try:
            return datetime.fromtimestamp(sec).strftime("%Y-%m-%d")
        except (OSError, OverflowError, ValueError):
            return ""
    return ""


def _effective_trips(trips: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return standalone and consolidated parent trips without double-counting merged legs."""
    out: list[dict[str, Any]] = []
    for t in trips or []:
        if not isinstance(t, dict):
            continue
        if t.get("hidden") or t.get("merged_into"):
            continue
        km = safe_float(t.get("km")) or 0.0
        if km <= 0.05:
            continue
        out.append(t)
    return out


def _prev_month(year: int, month: int) -> str:
    if month <= 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{month - 1:02d}"


def evaluate_wrapped_schedule(
    now_dt: datetime,
    trips: list[dict[str, Any]],
    charges: list[dict[str, Any]],
    notified_keys: list[str] | tuple[str, ...] = (),
) -> dict[str, Any]:
    """Evaluate Variante B banner & push schedule (Dec 15 preview, Jan 1 final, monthly days 1-5)."""
    eff = _effective_trips(trips)
    notified = {str(k) for k in (notified_keys or ())}

    def _stats_for_prefix(prefix: str) -> tuple[int, float]:
        cnt = 0
        km_sum = 0.0
        for t in eff:
            if _row_date_str(t).startswith(prefix):
                cnt += 1
                km_sum += safe_float(t.get("km")) or 0.0
        return cnt, km_sum

    y = now_dt.year
    m = now_dt.month
    d = now_dt.day
    hr = now_dt.hour
    banner: dict[str, Any] | None = None
    push: dict[str, Any] | None = None

    if m == 12 and d >= 15:
        cnt, km_sum = _stats_for_prefix(f"{y:04d}-")
        if cnt >= 3 or km_sum >= 50.0:
            key = f"year_preview:{y:04d}"
            banner = {"key": key, "mode": "year", "period": f"{y:04d}", "is_preview": True}
            if hr >= 9 and key not in notified:
                push = dict(banner)
    elif m == 1:
        cnt, km_sum = _stats_for_prefix(f"{y - 1:04d}-")
        if cnt >= 3 or km_sum >= 50.0:
            key = f"year_final:{y - 1:04d}"
            banner = {"key": key, "mode": "year", "period": f"{y - 1:04d}", "is_preview": False}
            if hr >= 9 and key not in notified:
                push = dict(banner)

    if banner is None and 1 <= d <= 5:
        prev_ym = _prev_month(y, m)
        cnt, km_sum = _stats_for_prefix(prev_ym)
        if cnt >= 2 or km_sum >= 20.0:
            key = f"month:{prev_ym}"
            banner = {"key": key, "mode": "month", "period": prev_ym, "is_preview": False}
            if 1 <= d <= 3 and hr >= 9 and key not in notified:
                push = dict(banner)

    return {"banner": banner, "push": push}


def _classify_personality(
    road_mix: dict[str, Any],
    avg_score: float | None,
    dc_pct: float,
    solar_pct: float | None,
    climate_count: int,
    camping_hours: float,
    explorer: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if solar_pct is not None and solar_pct >= 35.0:
        return {"id": "solar_hunter", "metric_val": round(solar_pct)}
    if dc_pct >= 35.0:
        return {"id": "fast_charger", "metric_val": round(dc_pct)}
    if explorer:
        c_cnt = int(explorer.get("countries_count") or 0)
        vac_cnt = int((explorer.get("vacations") or {}).get("count") or 0)
        long_cnt = int((explorer.get("long_trips") or {}).get("count") or 0)
        if c_cnt >= 3 or (vac_cnt >= 2 and long_cnt >= 4):
            return {
                "id": "roadtrip_explorer",
                "metric_val": c_cnt if c_cnt >= 2 else long_cnt,
                "metric_kind": "countries" if c_cnt >= 2 else "long_trips",
            }
    if (climate_count >= 12 or camping_hours >= 2.0):
        return {"id": "comfort_captain", "metric_val": int(climate_count)}
    if float(road_mix.get("motorway_pct") or 0.0) >= 40.0 and (avg_score or 0.0) >= 65.0:
        return {"id": "highway_glider", "metric_val": round(float(road_mix.get("motorway_pct") or 0.0))}
    if float(road_mix.get("urban_pct") or 0.0) >= 45.0:
        return {"id": "city_regen", "metric_val": round(float(road_mix.get("urban_pct") or 0.0))}
    return {"id": "balanced_ev", "metric_val": round(avg_score or 0.0)}


def _deterministic_shuffle_options(correct: dict[str, Any], distractors: list[dict[str, Any]], seed: str) -> tuple[list[dict[str, Any]], int]:
    """Place correct option at a deterministic index based on seed (no random flicker)."""
    opts = [correct, *distractors[:2]]
    h = int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8], 16)
    pos = h % len(opts)
    ordered = opts[1:1 + pos] + [correct] + opts[1 + pos:]
    return ordered, pos


def _fmt_dist_short(km: float, is_imperial: bool) -> str:
    if is_imperial:
        return f"{round(km * _KM_TO_MI):,} mi".replace(",", " ")
    return f"{round(km):,} km".replace(",", " ")


def _build_quizzes(
    period: str,
    total_km: float,
    best_month: dict[str, Any] | None,
    monthly_km: list[float],
    cpo_counter: Counter[str],
    peak_kw: float,
    is_imperial: bool,
) -> list[dict[str, Any]]:
    quizzes: list[dict[str, Any]] = []
    if total_km >= 50.0:
        corr = {"label": _fmt_dist_short(total_km, is_imperial), "value": round(total_km)}
        d1 = {"label": _fmt_dist_short(max(20.0, total_km * 0.68), is_imperial), "value": round(total_km * 0.68)}
        d2 = {"label": _fmt_dist_short(total_km * 1.38, is_imperial), "value": round(total_km * 1.38)}
        opts, idx = _deterministic_shuffle_options(corr, [d1, d2], f"dist:{period}:{round(total_km)}")
        quizzes.append({"id": "distance", "correct_idx": idx, "options": opts})

    active_months = [(i, km) for i, km in enumerate(monthly_km) if km > 0.0]
    if best_month is not None and len(active_months) >= 3:
        best_i = int(best_month["month_idx"])
        others = [i for i, _ in sorted(active_months, key=lambda x: x[1], reverse=True) if i != best_i]
        corr = {"month_idx": best_i, "label": str(best_i + 1), "value": best_i}
        distr = [{"month_idx": i, "label": str(i + 1), "value": i} for i in others[:2]]
        opts, idx = _deterministic_shuffle_options(corr, distr, f"month:{period}:{best_i}")
        quizzes.append({"id": "top_month", "correct_idx": idx, "options": opts})

    top_cpos = [name for name, _ in cpo_counter.most_common(3)]
    if len(top_cpos) >= 3:
        corr = {"label": top_cpos[0], "value": top_cpos[0]}
        distr = [{"label": n, "value": n} for n in top_cpos[1:3]]
        opts, idx = _deterministic_shuffle_options(corr, distr, f"cpo:{period}:{top_cpos[0]}")
        quizzes.append({"id": "top_cpo", "correct_idx": idx, "options": opts})
    elif peak_kw >= 20.0:
        corr = {"label": f"{round(peak_kw)} kW", "value": round(peak_kw)}
        d1 = {"label": f"{round(max(11.0, peak_kw * 0.72))} kW", "value": round(peak_kw * 0.72)}
        d2 = {"label": f"{round(peak_kw * 1.28)} kW", "value": round(peak_kw * 1.28)}
        opts, idx = _deterministic_shuffle_options(corr, [d1, d2], f"peak:{period}:{round(peak_kw)}")
        quizzes.append({"id": "peak_kw", "correct_idx": idx, "options": opts})

    return quizzes


def _first_num(obj: dict[str, Any], *keys: str) -> float | None:
    for k in keys:
        if k in obj and obj.get(k) is not None and obj.get(k) != "":
            val = safe_float(obj.get(k))
            if val is not None:
                return val
    return None


def _trip_brief(t: dict[str, Any] | None) -> dict[str, Any] | None:
    if not t:
        return None
    km = _first_num(t, "km") or 0.0
    kwh = _first_num(t, "kwh") or 0.0
    cons = _first_num(t, "elevAdjustedCons", "adj_cons_kwh_100", "consumption")
    if cons is None and km > 0.1 and kwh > 0.0:
        cons = kwh / km * 100.0
    temp_c = _first_num(t, "ambientTempC", "temp_c")
    sc = _first_num(t, "score", "efficiencyScore", "eff_score")
    return {
        "date": _row_date_str(t),
        "from": str(t.get("from") or "").strip()[:36],
        "to": str(t.get("to") or "").strip()[:36],
        "km": round(km, 1),
        "cons_kwh_100": round(cons, 1) if cons is not None else None,
        "temp_c": round(temp_c, 1) if temp_c is not None else None,
        "score": round(sc) if sc is not None else None,
    }


def _cpo_label(ch: dict[str, Any]) -> str:
    for k in ("cpo", "cpoName", "operator", "location", "name"):
        val = str(ch.get(k) or "").strip()
        if val and val.lower() not in ("home", "zuhause", "domicile", "casa", "ac ladevorgang", "ac charge", "dc charge"):
            return val[:32]
    return ""


def _calc_totals(t_list: list[dict[str, Any]]) -> dict[str, Any]:
    km = sum(_first_num(t, "km") or 0.0 for t in t_list)
    drive_min = sum(_first_num(t, "duration", "durationMin") or 0.0 for t in t_list)
    kwh = sum(_first_num(t, "kwh") or 0.0 for t in t_list)
    ascent_m = sum(_first_num(t, "elevGainM", "elev_gain_m", "ascent_m") or 0.0 for t in t_list)
    scores = [s for t in t_list if (s := _first_num(t, "score", "efficiencyScore", "eff_score")) is not None]
    avg_cons = (kwh / km * 100.0) if km >= 1.0 and kwh > 0.0 else None
    avg_score = (sum(float(s) for s in scores) / len(scores)) if scores else None
    return {
        "km": round(km, 1),
        "trips": len(t_list),
        "drive_min": round(drive_min),
        "kwh_driven": round(kwh, 1),
        "avg_cons_kwh_100": round(avg_cons, 1) if avg_cons is not None else None,
        "avg_score": round(avg_score) if avg_score is not None else None,
        "ascent_m": round(ascent_m),
    }


def build_wrapped_summary(
    trips: list[dict[str, Any]],
    charges: list[dict[str, Any]],
    climate_sessions: list[dict[str, Any]] | None = None,
    *,
    mode: str = "year",
    period: str = "",
    now_dt: datetime | None = None,
    country_code: str = "DE",
    is_imperial: bool = False,
    currency_symbol: str = "€",
    vehicle_name: str = "",
    profile_avg_cons: float | None = None,
    friends_peers: list[dict[str, Any]] | None = None,
    battery_capacity_kwh: float = 77.0,
    ref_urban: float = 15.5,
    ref_rural: float = 16.5,
    ref_motorway: float = 21.5,
    home_lat: float | None = None,
    home_lon: float | None = None,
    geo_cache: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Compute a complete, deterministic Yearly or Monthly EV Wrapped summary."""
    now = now_dt or datetime.now()
    norm_mode = "month" if str(mode).lower() == "month" else "year"
    eff_trips = _effective_trips(trips)
    clean_charges = [c for c in (charges or []) if isinstance(c, dict) and not c.get("merged_into")]
    clean_climate = [c for c in (climate_sessions or []) if isinstance(c, dict)]

    years = sorted({d[:4] for r in (*eff_trips, *clean_charges) if len(d := _row_date_str(r)) >= 4}, reverse=True)
    months = sorted({d[:7] for r in (*eff_trips, *clean_charges) if len(d := _row_date_str(r)) >= 7}, reverse=True)
    if not years:
        years = [f"{now.year:04d}"]
    if not months:
        months = [f"{now.year:04d}-{now.month:02d}"]

    sel_period = str(period or "").strip()
    if norm_mode == "year":
        if len(sel_period) != 4 or not sel_period.isdigit():
            sel_period = years[0]
        prev_period = f"{int(sel_period) - 1:04d}"
        is_preview = sel_period == f"{now.year:04d}"
    else:
        if len(sel_period) != 7 or sel_period[4] != "-":
            sel_period = months[0]
        py, pm = int(sel_period[:4]), int(sel_period[5:7])
        prev_period = _prev_month(py, pm)
        is_preview = sel_period == f"{now.year:04d}-{now.month:02d}"

    p_trips = [t for t in eff_trips if _row_date_str(t).startswith(sel_period)]
    prev_trips = [t for t in eff_trips if _row_date_str(t).startswith(prev_period)]
    p_charges = [c for c in clean_charges if _row_date_str(c).startswith(sel_period)]
    p_climate = [c for c in clean_climate if _row_date_str(c).startswith(sel_period)]

    totals = _calc_totals(p_trips)
    prev_totals = _calc_totals(prev_trips)
    now_ts_ms = int(now.timestamp() * 1000)
    eff_cur = compute_period_efficiency_score(
        trips,
        clean_charges,
        clean_climate,
        battery_capacity_kwh=battery_capacity_kwh,
        ref_urban=ref_urban,
        ref_rural=ref_rural,
        ref_motorway=ref_motorway,
        days=None,
        date_prefix=sel_period,
        now_ts_ms=now_ts_ms,
    )
    if eff_cur.get("score") is not None:
        totals["avg_score"] = int(eff_cur["score"])
    eff_prev = compute_period_efficiency_score(
        trips,
        clean_charges,
        clean_climate,
        battery_capacity_kwh=battery_capacity_kwh,
        ref_urban=ref_urban,
        ref_rural=ref_rural,
        ref_motorway=ref_motorway,
        days=None,
        date_prefix=prev_period,
        now_ts_ms=now_ts_ms,
    )
    if eff_prev.get("score") is not None:
        prev_totals["avg_score"] = int(eff_prev["score"])
    totals["delta_km_pct"] = (
        round((totals["km"] - prev_totals["km"]) / prev_totals["km"] * 100.0)
        if prev_totals["km"] >= 5.0
        else None
    )
    totals["delta_cons"] = (
        round(totals["avg_cons_kwh_100"] - prev_totals["avg_cons_kwh_100"], 1)
        if totals["avg_cons_kwh_100"] is not None and prev_totals["avg_cons_kwh_100"] is not None
        else None
    )

    # Monthly km distribution (for yearly chart & quiz)
    monthly_km = [0.0] * 12
    monthly_cnt = [0] * 12
    for t in p_trips:
        ds = _row_date_str(t)
        if len(ds) >= 7:
            mi = int(ds[5:7]) - 1
            if 0 <= mi < 12:
                monthly_km[mi] += safe_float(t.get("km")) or 0.0
                monthly_cnt[mi] += 1
    monthly_km = [round(x, 1) for x in monthly_km]
    best_month = None
    if any(x > 0 for x in monthly_km):
        bi = max(range(12), key=lambda i: monthly_km[i])
        best_month = {"month_idx": bi, "km": monthly_km[bi], "trips": monthly_cnt[bi]}

    # Road mix
    u_km = r_km = m_km = 0.0
    for t in p_trips:
        rm = t.get("roadClassBreakdown") or t.get("road_mix") or t.get("road_km") or {}
        if isinstance(rm, dict):
            u_km += _first_num(rm, "urban", "urban_km") or 0.0
            r_km += _first_num(rm, "rural", "rural_km") or 0.0
            m_km += _first_num(rm, "motorway", "motorway_km") or 0.0
    rm_tot = u_km + r_km + m_km
    road_mix = {
        "urban_pct": round(u_km / rm_tot * 100.0) if rm_tot > 0 else 0,
        "rural_pct": round(r_km / rm_tot * 100.0) if rm_tot > 0 else 0,
        "motorway_pct": round(m_km / rm_tot * 100.0) if rm_tot > 0 else 0,
    }
    if rm_tot > 0:
        road_mix["best_road"] = max(
            (("urban", u_km), ("rural", r_km), ("motorway", m_km)),
            key=lambda x: x[1],
        )[0]
    else:
        road_mix["best_road"] = ""

    # Records (efficiency, longest, temperatures, summer vs winter — incl. legs for consolidated parents)
    temp_sources: list[dict[str, Any]] = []
    for t in p_trips:
        if _first_num(t, "ambientTempC", "temp_c") is not None:
            temp_sources.append(t)
        elif isinstance(t.get("legs"), list):
            for lg in t["legs"]:
                if isinstance(lg, dict) and _first_num(lg, "ambientTempC", "temp_c") is not None:
                    temp_sources.append(lg)

    eff_candidates = [t for t in p_trips if (_first_num(t, "km") or 0.0) >= 5.0 and (_first_num(t, "kwh") or 0.0) > 0.2]
    best_eff = min(eff_candidates, key=lambda t: (_first_num(t, "kwh") or 0.0) / max(1.0, _first_num(t, "km") or 1.0), default=None)
    longest = max(p_trips, key=lambda t: _first_num(t, "km") or 0.0, default=None)
    coldest = min(temp_sources, key=lambda t: float(_first_num(t, "ambientTempC", "temp_c") or 0.0), default=None)
    warmest = max(temp_sources, key=lambda t: float(_first_num(t, "ambientTempC", "temp_c") or 0.0), default=None)
    sum_t = [t for t in temp_sources if float(_first_num(t, "ambientTempC", "temp_c") or 0.0) >= 15.0 and (_first_num(t, "kwh") or 0.0) > 0.0]
    win_t = [t for t in temp_sources if float(_first_num(t, "ambientTempC", "temp_c") or 0.0) <= 5.0 and (_first_num(t, "kwh") or 0.0) > 0.0]
    sum_km = sum(_first_num(t, "km") or 0.0 for t in sum_t)
    win_km = sum(_first_num(t, "km") or 0.0 for t in win_t)
    summer_cons = round(sum(_first_num(t, "kwh") or 0.0 for t in sum_t) / sum_km * 100.0, 1) if sum_km >= 10.0 else None
    winter_cons = round(sum(_first_num(t, "kwh") or 0.0 for t in win_t) / win_km * 100.0, 1) if win_km >= 10.0 else None

    # Charging & CPO ranking (reads real ledger camelCase keys + snake_case fallbacks)
    ch_kwh = sum(_first_num(c, "kwh") or 0.0 for c in p_charges)
    ch_cost = sum(_first_num(c, "effectiveCost", "cost") or 0.0 for c in p_charges)
    ac_cnt = sum(1 for c in p_charges if str(c.get("type") or "").upper() != "DC")
    dc_cnt = len(p_charges) - ac_cnt
    ac_kwh = sum(_first_num(c, "kwh") or 0.0 for c in p_charges if str(c.get("type") or "").upper() != "DC")
    ac_pct = round(ac_kwh / ch_kwh * 100.0) if ch_kwh > 0 else (round(ac_cnt / len(p_charges) * 100.0) if p_charges else 0)
    dc_pct = (100 - ac_pct) if p_charges else 0
    peak_kw = max((_first_num(c, "peakKw", "kw_peak", "avgKw", "kw_avg", "power_kw") or 0.0 for c in p_charges), default=0.0)
    solar_vals = [sv for c in p_charges if (sv := _first_num(c, "solarPct", "solar_pct")) is not None]
    solar_pct = round(sum(float(v) for v in solar_vals) / len(solar_vals)) if solar_vals else None
    ice_savings = sum(_first_num(c, "fuelSavings", "ice_savings", "fuel_cost_savings") or 0.0 for c in p_charges)
    ice_fuel_l = sum(_first_num(c, "fuelSavedLiters", "ice_fuel_l", "fuel_saved_l") or 0.0 for c in p_charges)
    co2_saved_kg = sum(_first_num(c, "co2SavedKg", "co2_saved_kg") or 0.0 for c in p_charges)

    cpo_counter: Counter[str] = Counter()
    cpo_kwh: Counter[str] = Counter()
    for c in p_charges:
        lbl = _cpo_label(c)
        if lbl:
            cpo_counter[lbl] += 1
            cpo_kwh[lbl] += _first_num(c, "kwh") or 0.0
    top_cpo = None
    if cpo_counter:
        cn, cc_n = cpo_counter.most_common(1)[0]
        top_cpo = {"name": cn, "count": cc_n, "kwh": round(cpo_kwh[cn], 1)}

    # Climate & camping comfort
    clim_kwh = sum(_first_num(c, "kwh") or 0.0 for c in p_climate)
    camp_min = sum(
        _first_num(c, "duration", "duration_min") or 0.0
        for c in p_climate
        if c.get("camping") or c.get("isCamping") or str(c.get("mode") or "").lower() == "camping"
    )
    comfort = {
        "climate_count": len(p_climate),
        "climate_kwh": round(clim_kwh, 1),
        "camping_hours": round(camp_min / 60.0, 1),
    }

    # Top destinations
    dest_cnt: Counter[str] = Counter()
    dest_km: Counter[str] = Counter()
    for t in p_trips:
        to_lbl = str(t.get("to") or "").strip()
        if to_lbl and not to_lbl.lower().startswith(("fahrt (", "trip (")):
            dest_cnt[to_lbl[:32]] += 1
            dest_km[to_lbl[:32]] += safe_float(t.get("km")) or 0.0
    top_destinations = [{"name": n, "count": c, "km": round(dest_km[n], 1)} for n, c in dest_cnt.most_common(3)]

    # Official country benchmarks
    cc_norm, bench = get_country_benchmark(country_code)
    day_factor = (min(365, max(1, now.timetuple().tm_yday)) / 365.0) if (norm_mode == "year" and is_preview) else (1.0 if norm_mode == "year" else 1.0 / 12.0)
    expected_period_km = bench["annual_km"] * day_factor
    pct_vs_country_km = round((totals["km"] - expected_period_km) / expected_period_km * 100.0) if expected_period_km > 0 and totals["km"] > 0 else None
    if (
        eff_cur.get("actual_cons") is not None
        and eff_cur.get("expected_cons") is not None
        and float(eff_cur["expected_cons"]) > 1.0
    ):
        class_ref = float(eff_cur["expected_cons"])
        pct_vs_class_cons = round((float(eff_cur["actual_cons"]) - class_ref) / class_ref * 100.0)
        is_weather_adjusted = True
    else:
        class_ref = float(profile_avg_cons) if (profile_avg_cons and 10.0 <= float(profile_avg_cons) <= 35.0) else EV_CLASS_FALLBACK_KWH_100
        pct_vs_class_cons = (
            round((totals["avg_cons_kwh_100"] - class_ref) / class_ref * 100.0)
            if totals["avg_cons_kwh_100"] is not None
            else None
        )
        is_weather_adjusted = False
    if co2_saved_kg <= 0.0 and totals["km"] > 0.0:
        co2_saved_kg = max(0.0, totals["km"] * (bench["ice_g_co2_km"] - 60.0) / 1000.0)

    friends_rank = None
    if friends_peers and totals["avg_score"] is not None:
        scores_all = [totals["avg_score"]] + [
            int(round(float(safe_float(p.get("score") or p.get("avg_score")) or 0.0)))
            for p in friends_peers
            if isinstance(p, dict) and safe_float(p.get("score") or p.get("avg_score")) is not None
        ]
        if len(scores_all) >= 2:
            better = sum(1 for sc in scores_all[1:] if sc > totals["avg_score"])
            friends_rank = {"rank": better + 1, "total": len(scores_all)}

    comparisons = {
        "country_code": cc_norm,
        "benchmark": {
            "annual_km": bench["annual_km"],
            "km_source": bench["km_source"],
            "household_kwh": bench["household_kwh"],
            "hh_source": bench["hh_source"],
            "avg_ac_share_pct": AVG_AC_SHARE_PCT,
        },
        "pct_vs_country_km": pct_vs_country_km,
        "class_ref_cons": round(class_ref, 1),
        "pct_vs_class_cons": pct_vs_class_cons,
        "is_weather_adjusted": is_weather_adjusted,
        "earth_laps": round(totals["km"] / EARTH_CIRCUMFERENCE_KM, 2),
        "everest_climbs": round(totals["ascent_m"] / EVEREST_M, 1),
        "households_equiv": round(ch_kwh / max(1.0, bench["household_kwh"]), 2),
        "trees_equiv": round(co2_saved_kg / TREE_CO2_KG_PER_YEAR, 1),
        "friends_rank": friends_rank,
    }

    explorer = compute_explorer_summary(
        p_trips,
        p_charges,
        home_lat=home_lat,
        home_lon=home_lon,
        home_country=cc_norm,
        geo_cache=geo_cache,
        is_imperial=is_imperial,
    )

    personality = _classify_personality(
        road_mix,
        totals["avg_score"],
        float(dc_pct),
        solar_pct,
        comfort["climate_count"],
        comfort["camping_hours"],
        explorer=explorer,
    )
    quizzes = (
        _build_quizzes(sel_period, totals["km"], best_month, monthly_km, cpo_counter, peak_kw, is_imperial)
        if norm_mode == "year"
        else []
    )

    # Prior-month comparison & Year-to-Date balance for monthly wrapped
    prev_month_compare: dict[str, Any] | None = None
    ytd: dict[str, Any] | None = None
    if norm_mode == "month":
        prev_charges = [c for c in clean_charges if _row_date_str(c).startswith(prev_period)]
        prev_ch_kwh = round(sum(_first_num(c, "kwh") or 0.0 for c in prev_charges), 1)
        prev_ch_cost = round(sum(_first_num(c, "effectiveCost", "cost") or 0.0 for c in prev_charges), 2)
        prev_month_compare = {
            "prev_period": prev_period,
            "has_data": prev_totals["trips"] > 0 or len(prev_charges) > 0,
            "prev_km": prev_totals["km"],
            "delta_km": round(totals["km"] - prev_totals["km"], 1),
            "delta_km_pct": totals["delta_km_pct"],
            "prev_cons": prev_totals["avg_cons_kwh_100"],
            "delta_cons": totals["delta_cons"],
            "prev_score": prev_totals["avg_score"],
            "delta_score": (
                totals["avg_score"] - prev_totals["avg_score"]
                if totals["avg_score"] is not None and prev_totals["avg_score"] is not None
                else None
            ),
            "prev_charged_kwh": prev_ch_kwh,
            "prev_cost": prev_ch_cost,
            "delta_cost": round(ch_cost - prev_ch_cost, 2) if prev_charges else None,
        }
        sel_year = sel_period[:4]
        ytd_trips = [t for t in eff_trips if (ds := _row_date_str(t))[:4] == sel_year and ds[:7] <= sel_period]
        ytd_charges = [c for c in clean_charges if (ds := _row_date_str(c))[:4] == sel_year and ds[:7] <= sel_period]
        ytd_totals = _calc_totals(ytd_trips)
        eff_ytd = compute_period_efficiency_score(
            trips,
            clean_charges,
            clean_climate,
            battery_capacity_kwh=battery_capacity_kwh,
            ref_urban=ref_urban,
            ref_rural=ref_rural,
            ref_motorway=ref_motorway,
            days=None,
            start_date=f"{sel_year}-01-01",
            end_date=f"{sel_period}-31",
            now_ts_ms=now_ts_ms,
        )
        if eff_ytd.get("score") is not None:
            ytd_totals["avg_score"] = int(eff_ytd["score"])
        ytd = {
            "year": sel_year,
            "km": ytd_totals["km"],
            "trips": ytd_totals["trips"],
            "avg_cons_kwh_100": ytd_totals["avg_cons_kwh_100"],
            "avg_score": ytd_totals["avg_score"],
            "charged_kwh": round(sum(_first_num(c, "kwh") or 0.0 for c in ytd_charges), 1),
            "charge_cost": round(sum(_first_num(c, "effectiveCost", "cost") or 0.0 for c in ytd_charges), 2),
            "ice_savings": round(sum(_first_num(c, "fuelSavings", "ice_savings", "fuel_cost_savings") or 0.0 for c in ytd_charges), 2),
            "co2_saved_kg": round(sum(_first_num(c, "co2SavedKg", "co2_saved_kg") or 0.0 for c in ytd_charges), 1),
            "share_of_year_km_pct": round(totals["km"] / ytd_totals["km"] * 100.0) if ytd_totals["km"] > 0 else 0,
        }

    return {
        "mode": norm_mode,
        "period": sel_period,
        "is_preview": is_preview,
        "vehicle_name": vehicle_name,
        "is_imperial": is_imperial,
        "currency_symbol": currency_symbol,
        "available_years": years,
        "available_months": months,
        "totals": totals,
        "prev_month_compare": prev_month_compare,
        "ytd": ytd,
        "monthly_km": monthly_km,
        "best_month": best_month,
        "road_mix": road_mix,
        "records": {
            "best_eff_trip": _trip_brief(best_eff),
            "longest_trip": _trip_brief(longest),
            "coldest_trip": _trip_brief(coldest),
            "warmest_trip": _trip_brief(warmest),
            "summer_cons": summer_cons,
            "winter_cons": winter_cons,
        },
        "charging": {
            "count": len(p_charges),
            "kwh": round(ch_kwh, 1),
            "cost": round(ch_cost, 2),
            "ac_count": ac_cnt,
            "dc_count": dc_cnt,
            "ac_pct": ac_pct,
            "dc_pct": dc_pct,
            "peak_kw": round(peak_kw, 1),
            "solar_pct": solar_pct,
            "top_cpo": top_cpo,
            "ice_savings": round(ice_savings, 2),
            "ice_fuel_l": round(ice_fuel_l, 1),
            "co2_saved_kg": round(co2_saved_kg, 1),
        },
        "comfort": comfort,
        "explorer": explorer,
        "top_destinations": top_destinations,
        "comparisons": comparisons,
        "personality": personality,
        "quizzes": quizzes,
    }
