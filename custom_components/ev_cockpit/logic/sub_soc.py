"""Pure Sub-SoC estimation and calibrated average consumption helpers (no Home Assistant dependencies)."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from . import safe_float


def _has_native_decimals(val: float) -> bool:
    return abs(val - round(val)) > 0.02


def _initial_est_for_raw_soc(raw_soc: float) -> float:
    if raw_soc >= 100.0:
        return 100.0
    if raw_soc <= 0.0:
        return 0.0
    return min(100.0, raw_soc + 0.5)


def compute_consumption_cal_factor(
    settings: dict[str, Any],
    total_trip_km: float,
    total_trip_kwh: float,
) -> float:
    """Compute global consumption calibration factor from onboard computer baseline (1.0 = uncalibrated)."""
    b_km = float(settings.get("cons_baseline_km") or 0.0)
    b_cons = float(settings.get("cons_baseline_kwh_100") or 0.0)
    if not (b_km > 0.0 and 6.0 <= b_cons <= 55.0):
        return 1.0

    stored_f = safe_float(settings.get("cons_baseline_cal_factor"))
    if stored_f is not None and 0.85 <= stored_f <= 1.15 and abs(stored_f - 1.0) > 1e-4:
        return round(stored_f, 4)

    ref_km = float(settings.get("cons_baseline_ref_km") or 0.0)
    ref_kwh = float(settings.get("cons_baseline_ref_kwh") or 0.0)
    if ref_km >= 30.0 and ref_kwh > 0.5:
        meas = (ref_kwh / ref_km) * 100.0
        if 6.0 <= meas <= 55.0:
            return round(max(0.85, min(1.15, b_cons / meas)), 4)

    if total_trip_km >= 30.0 and total_trip_kwh > 0.5:
        meas = (total_trip_kwh / total_trip_km) * 100.0
        if 6.0 <= meas <= 55.0:
            return round(max(0.85, min(1.15, b_cons / meas)), 4)

    return 1.0


def compute_catalog_fallback_consumption(
    ref_urban: float,
    ref_rural: float,
    ref_motorway: float,
    has_profile: bool = False,
) -> float:
    """Return weighted mixed reference consumption from vehicle catalog profile (or 17.2 kWh/100km)."""
    if has_profile or (ref_urban > 0 and ref_rural > 0 and ref_motorway > 0):
        mixed = 0.35 * ref_urban + 0.40 * ref_rural + 0.25 * ref_motorway
        if 8.0 <= mixed <= 45.0:
            return round(mixed, 1)
    return 17.2


def compute_avg_consumption_with_meta(
    settings: dict[str, Any],
    total_trip_km: float,
    total_trip_kwh: float,
    catalog_fallback: float,
) -> tuple[float, bool]:
    """Compute calibrated average consumption (kWh/100km) and whether it falls back to catalog estimate."""
    b_km = float(settings.get("cons_baseline_km") or 0.0)
    b_cons = float(settings.get("cons_baseline_kwh_100") or 0.0)
    cal_f = compute_consumption_cal_factor(settings, total_trip_km, total_trip_kwh)

    if b_km > 0.0 and 6.0 <= b_cons <= 55.0:
        ref_km = float(settings.get("cons_baseline_ref_km") or 0.0)
        pre_km = max(0.0, b_km - ref_km)
        pre_kwh = (pre_km * b_cons) / 100.0
        tot_km = pre_km + total_trip_km
        tot_kwh = pre_kwh + total_trip_kwh * cal_f
        if tot_km > 0.0 and tot_kwh > 0.0:
            val = (tot_kwh / tot_km) * 100.0
            if 6.0 <= val <= 55.0:
                return (round(val, 2), False)

    if total_trip_km >= 5.0 and total_trip_kwh > 0.0:
        val = ((total_trip_kwh * cal_f) / total_trip_km) * 100.0
        if 6.0 <= val <= 50.0:
            return (round(val, 2), False)

    return (catalog_fallback, True)


def compute_learned_consumption(
    settings: dict[str, Any],
    trips: list[dict[str, Any]],
    avg_cons_fn: Callable[[float], float],
) -> float:
    """Return learned baseline consumption (kWh/100km) from calibration or plausible recorded trips."""
    b_km = float(settings.get("cons_baseline_km") or 0.0)
    b_cons = float(settings.get("cons_baseline_kwh_100") or 0.0)
    if b_km > 0.0 and 6.0 <= b_cons <= 50.0:
        return avg_cons_fn(b_cons)

    e_km = 0.0
    e_kwh = 0.0
    for t in trips:
        km = float(t.get("km") or 0.0)
        kwh = float(t.get("kwh") or 0.0)
        cons = float(t.get("consumption") or 0.0)
        if km >= 5.0 and kwh > 0.0 and 6.0 <= cons <= 45.0:
            e_km += km
            e_kwh += kwh
    if e_km >= 10.0 and e_kwh > 0.0:
        val = (e_kwh / e_km) * 100.0
        if 7.0 <= val <= 45.0:
            return round(val, 2)
    return 17.5


def init_sub_soc_state(
    settings: dict[str, Any],
    raw_soc: float | None,
    odo_km: float | None,
    now_ts: float,
) -> bool:
    """Initialize or resync persistent Sub-SoC state from live SoC and odometer sensors."""
    if raw_soc is None:
        return False
    dirty = False

    if _has_native_decimals(raw_soc) and not settings.get("sub_soc_has_native_decimals"):
        settings["sub_soc_has_native_decimals"] = True
        dirty = True

    est = safe_float(settings.get("sub_soc_est"))
    if settings.get("sub_soc_has_native_decimals"):
        new_est = round(max(0.0, min(100.0, raw_soc)), 2)
        if est is None or abs(est - new_est) > 0.01:
            settings["sub_soc_est"] = new_est
            dirty = True
    else:
        if est is None or abs(est - raw_soc) > 2.5:
            settings["sub_soc_est"] = round(_initial_est_for_raw_soc(raw_soc), 3)
            settings["sub_soc_last_raw"] = raw_soc
            settings["sub_soc_last_soc_ts"] = now_ts
            dirty = True
        elif settings.get("sub_soc_last_raw") is None:
            settings["sub_soc_last_raw"] = raw_soc
            settings["sub_soc_last_soc_ts"] = now_ts
            dirty = True

    if odo_km is not None and odo_km > 0 and settings.get("sub_soc_last_km") is None:
        settings["sub_soc_last_km"] = round(odo_km, 3)
        settings["sub_soc_last_km_ts"] = now_ts
        dirty = True

    return dirty


def resolve_sub_soc(
    settings: dict[str, Any],
    raw_soc: float | None,
    now_ts: float,
) -> float | None:
    """Return current fractional SoC (native decimal or persistent Sub-SoC estimate)."""
    if raw_soc is None:
        est_only = safe_float(settings.get("sub_soc_est"))
        return round(est_only, 2) if est_only is not None else None

    if _has_native_decimals(raw_soc):
        settings["sub_soc_has_native_decimals"] = True
        settings["sub_soc_est"] = round(max(0.0, min(100.0, raw_soc)), 2)
        return settings["sub_soc_est"]

    if settings.get("sub_soc_has_native_decimals"):
        return round(max(0.0, min(100.0, raw_soc)), 2)

    est = safe_float(settings.get("sub_soc_est"))
    if est is None or abs(est - raw_soc) > 2.5:
        est = _initial_est_for_raw_soc(raw_soc)
        settings["sub_soc_est"] = round(est, 3)
        settings["sub_soc_last_raw"] = raw_soc
        settings["sub_soc_last_soc_ts"] = now_ts

    if raw_soc >= 100.0:
        est = 100.0
    elif raw_soc <= 0.0:
        est = 0.0
    else:
        est = max(0.0, min(100.0, max(raw_soc - 0.15, min(raw_soc + 0.99, est))))
    return round(est, 2)


def update_sub_soc_from_soc(
    settings: dict[str, Any],
    raw_soc: float | None,
    now_ts: float,
) -> bool:
    """Calibrate persistent Sub-SoC estimate on raw SoC updates. Return True if persisted state should save."""
    if raw_soc is None:
        return False
    clamped = max(0.0, min(100.0, float(raw_soc)))

    if _has_native_decimals(clamped):
        settings["sub_soc_has_native_decimals"] = True
    if settings.get("sub_soc_has_native_decimals"):
        prev_est = safe_float(settings.get("sub_soc_est"))
        settings["sub_soc_est"] = round(clamped, 2)
        settings["sub_soc_last_raw"] = clamped
        settings["sub_soc_last_soc_ts"] = now_ts
        return prev_est is None or abs(prev_est - clamped) >= 0.5

    prev_raw = safe_float(settings.get("sub_soc_last_raw"))
    est = safe_float(settings.get("sub_soc_est"))
    raw_changed = prev_raw is None or abs(clamped - prev_raw) >= 0.5

    if est is None:
        est = _initial_est_for_raw_soc(clamped)
    elif prev_raw is not None and clamped > prev_raw + 0.5:
        if clamped >= 100.0:
            est = 100.0
        elif clamped - prev_raw <= 1.2:
            est = clamped + 0.10
        else:
            est = min(100.0, clamped + 0.50)
    elif prev_raw is not None and clamped < prev_raw - 0.5:
        if clamped <= 0.0:
            est = 0.0
        elif prev_raw - clamped <= 1.2:
            if est > clamped + 0.98:
                est = clamped + 0.92
            elif est < clamped:
                est = clamped + 0.15
            else:
                est = 0.70 * est + 0.30 * (clamped + 0.88)
        elif est > clamped + 0.98 or est < clamped:
            est = min(100.0, clamped + 0.50)
    else:
        if clamped >= 100.0:
            est = 100.0
        elif clamped <= 0.0:
            est = 0.0
        elif est > clamped + 0.98:
            est = clamped + 0.95
        elif est < clamped:
            est = clamped

    settings["sub_soc_est"] = round(max(0.0, min(100.0, est)), 3)
    settings["sub_soc_last_raw"] = clamped
    settings["sub_soc_last_soc_ts"] = now_ts
    return raw_changed


def update_sub_soc_from_odometer(
    settings: dict[str, Any],
    odo_km: float | None,
    now_ts: float,
    *,
    battery_capacity_kwh: float,
    learned_cons_kwh_100: float,
    init_fn: Callable[[], bool] | None = None,
) -> None:
    """Advance persistent Sub-SoC estimate on odometer increases while avoiding double deduction."""
    if odo_km is None or odo_km <= 0:
        return

    if settings.get("sub_soc_has_native_decimals"):
        settings["sub_soc_last_km"] = round(odo_km, 3)
        settings["sub_soc_last_km_ts"] = now_ts
        return

    last_km = safe_float(settings.get("sub_soc_last_km"))
    last_km_ts = float(settings.get("sub_soc_last_km_ts") or 0.0)
    last_soc_ts = float(settings.get("sub_soc_last_soc_ts") or 0.0)
    est = safe_float(settings.get("sub_soc_est"))
    last_raw = safe_float(settings.get("sub_soc_last_raw"))

    if est is None and init_fn is not None:
        init_fn()
        est = safe_float(settings.get("sub_soc_est"))
        last_raw = safe_float(settings.get("sub_soc_last_raw"))

    if last_km is not None and odo_km > last_km and est is not None:
        dkm = odo_km - last_km
        if 0.0 < dkm <= 500.0:
            total_dt = max(1.0, now_ts - last_km_ts) if last_km_ts > 0 else 60.0
            eff_frac = 1.0
            if last_soc_ts > last_km_ts > 0:
                if total_dt <= 45.0 * 60.0:
                    eff_frac = max(0.0, min(1.0, (now_ts - last_soc_ts) / total_dt))
                elif now_ts - last_soc_ts <= 15.0 * 60.0:
                    est_drive_s = max(120.0, dkm * 1.15 * 60.0)
                    eff_frac = max(0.0, min(1.0, (now_ts - last_soc_ts) / est_drive_s))

            eff_dkm = dkm * eff_frac
            dt_h = total_dt / 3600.0
            speed = (dkm / dt_h) if (0.002 < dt_h < 2.0) else 50.0
            factor = 1.18 if speed > 105.0 else (1.08 if speed > 85.0 else (1.10 if speed < 22.0 else 1.0))

            cap = max(10.0, float(battery_capacity_kwh or 77.0))
            base_pct_per_km = ((learned_cons_kwh_100 / 100.0) / cap) * 100.0
            new_est = max(0.0, est - eff_dkm * base_pct_per_km * factor)
            if last_raw is not None:
                new_est = max(max(0.0, last_raw - 0.15), new_est)
            settings["sub_soc_est"] = round(new_est, 3)

    settings["sub_soc_last_km"] = round(odo_km, 3)
    settings["sub_soc_last_km_ts"] = now_ts
