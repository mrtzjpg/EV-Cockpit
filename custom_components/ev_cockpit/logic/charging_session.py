"""Pure live charging session parsing, target SoC resolution, ETA & DC corridor logic (no HA dependencies)."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from . import safe_float
from .charging_math import DEFAULT_DC_TAPERING_POINTS, interp_curve_points


def parse_charge_log_entry(
    state_val: Any,
    attrs: dict[str, Any],
    *,
    avg_price_per_kwh: float,
    odometer_km: float | None,
    now_dt: datetime,
    parse_iso_dt: Callable[[Any], datetime | None],
    extract_cpo_name: Callable[[str], str],
    iso3_to_iso2: dict[str, str],
    lang: str = "de",
) -> dict[str, Any] | None:
    """Parse vehicle charge-log sensor state & attributes into a normalized EV Cockpit charge record."""
    if not isinstance(attrs, dict):
        attrs = {}
    kwh = safe_float(attrs.get("energyConsumed")) or safe_float(state_val) or 0.0
    if kwh < 0.5:
        return None

    dur_obj = attrs.get("energyTransferDuration") if isinstance(attrs.get("energyTransferDuration"), dict) else {}
    plug_obj = attrs.get("plugDetails") if isinstance(attrs.get("plugDetails"), dict) else {}
    soc_obj = attrs.get("stateOfCharge") if isinstance(attrs.get("stateOfCharge"), dict) else {}
    pwr_obj = attrs.get("power") if isinstance(attrs.get("power"), dict) else {}
    loc_obj = attrs.get("location") if isinstance(attrs.get("location"), dict) else {}

    begin_dt = parse_iso_dt(dur_obj.get("begin") or plug_obj.get("plugInTime") or attrs.get("timeStamp")) or now_dt
    start_ts_ms = int(begin_dt.timestamp() * 1000)

    plug_in_dt = parse_iso_dt(plug_obj.get("plugInTime")) or begin_dt
    end_dt = parse_iso_dt(dur_obj.get("end") or plug_obj.get("plugOutTime") or attrs.get("timeStamp"))
    plug_out_dt = parse_iso_dt(plug_obj.get("plugOutTime")) or end_dt

    total_sec = safe_float(dur_obj.get("totalTime")) or safe_float(plug_obj.get("totalPluggedInTime")) or 0.0
    if total_sec <= 0.0 and end_dt is not None and end_dt > begin_dt:
        total_sec = (end_dt - begin_dt).total_seconds()
    dur_min = max(1, round(total_sec / 60.0)) if total_sec > 0 else 0

    if end_dt is None:
        end_dt = begin_dt + timedelta(minutes=max(1, dur_min))
    if plug_out_dt is None or plug_out_dt < end_dt:
        plug_out_dt = end_dt

    end_ts_ms = int(end_dt.timestamp() * 1000)
    win_start_ms = min(start_ts_ms, int(plug_in_dt.timestamp() * 1000))
    win_end_ms = max(end_ts_ms, int(plug_out_dt.timestamp() * 1000))

    raw_avg = safe_float(pwr_obj.get("average")) or safe_float(pwr_obj.get("weightedAverage")) or 0.0
    raw_max = safe_float(pwr_obj.get("max")) or 0.0
    avg_kw = round(raw_avg / 1000.0 if raw_avg > 500 else raw_avg, 1)
    peak_kw = round(raw_max / 1000.0 if raw_max > 500 else raw_max, 1)
    if avg_kw <= 0 and dur_min > 0:
        avg_kw = round(kwh / (dur_min / 60.0), 1)
    if peak_kw < avg_kw:
        peak_kw = avg_kw

    raw_ctype = str(attrs.get("chargerType") or "").upper()
    ctype = "DC" if (any(tok in raw_ctype for tok in ("DC", "FAST", "HPC")) or avg_kw >= 22.0 or peak_kw >= 24.0) else "AC"

    soc_start = safe_float(soc_obj.get("firstSOC"))
    soc_end = safe_float(soc_obj.get("lastSOC"))

    addr_obj = loc_obj.get("address") if isinstance(loc_obj.get("address"), dict) else {}
    a1_tmp = str(addr_obj.get("address1") or "").strip()
    city_tmp = str(addr_obj.get("city") or "").strip()
    station_addr = f"{a1_tmp}, {city_tmp}" if (a1_tmp and city_tmp) else (city_tmp or a1_tmp)
    raw_loc_name = str(loc_obj.get("name") or "").strip()
    detected_cpo = extract_cpo_name(raw_loc_name) or extract_cpo_name(station_addr)
    is_de = str(lang or "de").strip().lower().startswith("de")
    generic_loc = ("DC Schnellladung" if ctype == "DC" else "AC Ladevorgang") if is_de else ("DC Fast Charge" if ctype == "DC" else "AC Charge")
    loc_name = detected_cpo or station_addr or raw_loc_name or generic_loc

    raw_cc = str(addr_obj.get("country") or "").strip().upper()
    loc_cc = iso3_to_iso2.get(raw_cc, raw_cc[:2] if len(raw_cc) == 2 else "")
    loc_lat = safe_float(loc_obj.get("latitude"))
    loc_lon = safe_float(loc_obj.get("longitude"))
    log_key = str(dur_obj.get("begin") or plug_obj.get("plugInTime") or attrs.get("timeStamp") or start_ts_ms)

    rec: dict[str, Any] = {
        "_log_key": log_key,
        "_win_start_ms": win_start_ms,
        "_win_end_ms": win_end_ms,
        "id": str(start_ts_ms),
        "date": begin_dt.strftime("%Y-%m-%d"),
        "time": begin_dt.strftime("%H:%M"),
        "ts": start_ts_ms,
        "endTs": end_ts_ms,
        "kwh": round(kwh, 1),
        "cost": round(kwh * avg_price_per_kwh, 2),
        "type": ctype,
        "location": loc_name,
        "duration": dur_min,
        "socStart": round(soc_start) if soc_start is not None else None,
        "socEnd": round(soc_end) if soc_end is not None else None,
        "peakKw": peak_kw,
        "avgKw": avg_kw,
        "curve": [],
        "odometer": round(odometer_km or 0),
        "chargeLogMerged": True,
    }
    if detected_cpo:
        rec["cpo"] = detected_cpo
    if station_addr:
        rec["stationAddress"] = station_addr
    if loc_cc:
        rec["fuelCountry"] = loc_cc
    if loc_lat is not None and loc_lon is not None:
        rec["lat"] = round(loc_lat, 5)
        rec["lon"] = round(loc_lon, 5)
    return rec


def format_duration_i18n(minutes: float, lang: str = "de") -> str:
    """Format a duration in minutes cleanly for German or English notifications."""
    total_m = max(1, int(round(minutes)))
    h, m = divmod(total_m, 60)
    if lang == "de":
        if h > 0 and m > 0:
            return f"{h} Std. {m} Min"
        return f"{h} Std." if h > 0 else f"{m} Min"
    if h > 0 and m > 0:
        return f"{h}h {m}m"
    return f"{h}h" if h > 0 else f"{m} min"


def resolve_active_charge_target_soc(
    *,
    soc: float | None,
    evcc_limit: float | None,
    vehicle_limit: float | None,
    ha_limit_active: bool,
    ha_limit: float | None,
    default_target_soc: int = 80,
) -> tuple[int, bool]:
    """Determine active target SoC and whether charging above target auto-switches goal to 100%."""
    base_target: int | None = None
    for cand in (
        evcc_limit,
        vehicle_limit,
        ha_limit if ha_limit_active else None,
    ):
        val = safe_float(cand)
        if val is not None and 20.0 <= val <= 100.0:
            base_target = int(round(val))
            break

    if base_target is None:
        base_target = int(default_target_soc or 80)
    base_target = max(50, min(100, base_target))

    if soc is not None and base_target < 100 and soc >= float(base_target) - 0.1:
        return (100, True)
    return (base_target, base_target >= 100)


def resolve_effective_charge_kw_for_monitor(
    *,
    live_kw: float,
    is_home: bool,
    home_effective_kw: float,
    soc_derived_kw: float | None,
    last_ac_kw: float | None,
    is_dc: bool,
) -> float:
    """Resolve live charging power in kW with home wallbox, SoC-rate, and saved-AC fallbacks."""
    if live_kw > 0.5:
        return round(live_kw, 2)
    if is_home and home_effective_kw > 0.5:
        return round(home_effective_kw, 2)
    soc_kw = safe_float(soc_derived_kw)
    if soc_kw is not None and 0.5 <= soc_kw <= 350.0:
        return round(soc_kw, 2)
    saved_ac = safe_float(last_ac_kw)
    if saved_ac is not None and 1.2 <= saved_ac <= 22.5 and not is_dc:
        return round(saved_ac, 2)
    return 0.0


def estimate_charge_remaining_minutes(
    *,
    soc: float | None,
    target_soc: float,
    eff_kw: float,
    is_dc: bool,
    battery_capacity_kwh: float,
    dc_tapering_fn: Callable[[float, float, float], float] | None = None,
    vehicle_est_rem_min: float | None = None,
) -> float | None:
    """Estimate realistic remaining charging minutes to target_soc (tapering-aware for DC)."""
    if soc is None:
        return None
    if soc >= target_soc - 0.05:
        return 0.0

    if is_dc and eff_kw >= 15.0 and dc_tapering_fn is not None:
        return max(1.0, dc_tapering_fn(soc, target_soc, eff_kw))

    if eff_kw > 0.5:
        rem_kwh = max(0.0, ((target_soc - soc) / 100.0) * battery_capacity_kwh)
        mins = (rem_kwh / eff_kw) * 60.0
        if not is_dc and target_soc >= 99.5 and soc < 100.0:
            mins += max(0.0, 100.0 - max(95.0, soc)) * 1.2
        return max(1.0, mins)

    if vehicle_est_rem_min is not None and vehicle_est_rem_min >= 0.0:
        return max(1.0, float(vehicle_est_rem_min))
    return None


def compute_dc_expected_corridor_kw(
    soc: float,
    charges: list[dict[str, Any]],
    *,
    session_peak_kw: float = 0.0,
    vehicle_dc_curve: list[tuple[float, float]] | None = None,
    dc_base_avg_kw: float = 100.0,
    dc_corridor_pct: float = 30.0,
) -> tuple[float | None, float | None, str]:
    """Compute expected DC power (kW) & lower alert corridor threshold at SoC from learned/catalog curve."""
    abs_buckets: dict[int, list[float]] = {}
    hist_peaks: list[float] = []
    for chg in charges:
        if str(chg.get("type", "")).upper() != "DC":
            continue
        curve = chg.get("curve") or []
        if len(curve) < 3:
            continue
        pk_vals = [float(p.get("kw") or 0.0) for p in curve if safe_float(p.get("kw")) is not None]
        pk = max(pk_vals + [float(chg.get("peakKw") or 0.0)])
        if pk < 24.0:
            continue
        hist_peaks.append(pk)
        for pt in curve:
            ps = safe_float(pt.get("soc"))
            pk_pt = safe_float(pt.get("kw"))
            if ps is None or pk_pt is None or pk_pt < 5.0:
                continue
            abs_buckets.setdefault(int(round(ps / 5.0) * 5), []).append(pk_pt)

    expected_kw: float | None = None
    source = "reference"
    if len(abs_buckets) >= 3:
        pts_abs = [(float(b), sorted(abs_buckets[b])[len(abs_buckets[b]) // 2]) for b in sorted(abs_buckets)]
        if pts_abs[0][0] <= soc <= pts_abs[-1][0]:
            expected_kw = interp_curve_points(pts_abs, soc)
            source = "learned"

    if expected_kw is None and vehicle_dc_curve:
        p_curve = [(float(s), float(kw)) for s, kw in vehicle_dc_curve]
        if p_curve:
            expected_kw = interp_curve_points(p_curve, soc)
            source = "catalog"

    if expected_kw is None:
        ref_peak = max(
            float(session_peak_kw or 0.0),
            (sorted(hist_peaks)[len(hist_peaks) // 2] if hist_peaks else 0.0),
            float(dc_base_avg_kw or 100.0) / 0.72,
        )
        if ref_peak < 35.0:
            return (None, None, "none")
        expected_kw = ref_peak * interp_curve_points(DEFAULT_DC_TAPERING_POINTS, soc)
        source = "reference"

    tol_frac = max(0.10, min(0.50, float(dc_corridor_pct) / 100.0))
    lower_kw = max(12.0, expected_kw * (1.0 - tol_frac))
    return (round(expected_kw, 1), round(lower_kw, 1), source)
