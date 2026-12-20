"""Pure range-assisted Sub-SoC fusion and dynamic edge-seeking refresh logic (no HA imports)."""
from __future__ import annotations

from . import safe_float


def estimate_range_implied_cons_kwh_100(
    soc_pct: float | None,
    range_km: float | None,
    battery_capacity_kwh: float,
) -> float | None:
    """Infer vehicle's own effective consumption (kWh/100 km) from reported SoC and remaining range."""
    soc = safe_float(soc_pct)
    rng = safe_float(range_km)
    cap = safe_float(battery_capacity_kwh)
    if soc is None or rng is None or cap is None:
        return None
    if soc < 8.0 or rng < 15.0 or cap < 10.0:
        return None
    implied = ((soc / 100.0) * cap / rng) * 100.0
    if 8.0 <= implied <= 45.0:
        return round(implied, 2)
    return None


def blend_effective_consumption(
    learned_cons: float,
    range_implied_cons: float | None,
) -> float:
    """Blend learned consumption with range-implied consumption, rejecting implausible GoM outliers."""
    base = max(8.0, min(45.0, float(learned_cons or 17.5)))
    imp = safe_float(range_implied_cons)
    if imp is None or imp < base * 0.65 or imp > base * 1.45:
        return round(base, 2)
    return round(0.55 * base + 0.45 * imp, 2)


def fuse_sub_soc_with_range(
    est_soc: float,
    raw_soc: float,
    prev_range_km: float | None,
    cur_range_km: float | None,
    prev_soc_for_range: float | None,
    dkm: float,
) -> float:
    """Refine fractional Sub-SoC using smooth vehicle-reported range deltas, rejecting HVAC jump spikes."""
    est = max(0.0, min(100.0, float(est_soc)))
    raw = max(0.0, min(100.0, float(raw_soc)))
    p_rng = safe_float(prev_range_km)
    c_rng = safe_float(cur_range_km)
    p_soc = safe_float(prev_soc_for_range)
    if p_rng is None or c_rng is None or p_soc is None or p_soc < 8.0 or p_rng < 15.0 or c_rng < 0.0:
        return round(max(raw, min(raw + 0.99, est)), 3)

    delta_range = p_rng - c_rng
    max_plausible_drop = max(6.0, float(dkm) * 2.2)
    if not (0.0 < delta_range <= max_plausible_drop):
        return round(max(raw, min(raw + 0.99, est)), 3)

    full_range_100 = (p_rng / p_soc) * 100.0
    if full_range_100 <= 20.0:
        return round(max(raw, min(raw + 0.99, est)), 3)

    range_drop_pct = (delta_range / full_range_100) * 100.0
    range_pred_soc = est - range_drop_pct
    blended = 0.65 * est + 0.35 * range_pred_soc
    return round(max(raw, min(raw + 0.99, blended)), 3)


def estimate_live_drive_consumption_kwh_100(
    base_cons_kwh_100: float,
    *,
    speed_kmh: float | None = None,
    ambient_temp_c: float | None = None,
    trip_elapsed_km: float | None = None,
) -> float:
    """Adjust base consumption for live highway speed and cold-start cabin/battery heating."""
    cons = max(8.0, min(45.0, float(base_cons_kwh_100 or 17.5)))
    spd = safe_float(speed_kmh)
    if spd is not None and spd > 80.0:
        excess = min(80.0, spd - 80.0) / 80.0
        speed_mult = 1.0 + 0.48 * (excess ** 1.35)
    else:
        speed_mult = 1.0

    temp_c = safe_float(ambient_temp_c)
    cold_mult = 1.0
    if temp_c is not None and temp_c < 14.0:
        elapsed = max(0.0, float(trip_elapsed_km)) if trip_elapsed_km is not None else 0.0
        if elapsed < 10.0:
            cold_delta = min(24.0, max(0.0, 14.0 - temp_c))
            decay = max(0.0, 1.0 - (elapsed / 10.0))
            cold_mult = 1.0 + min(0.45, (cold_delta / 14.0) * 0.30 * decay)

    return round(max(8.0, min(48.0, cons * speed_mult * cold_mult)), 2)


def evaluate_edge_seeking_refresh(
    *,
    now_ts: float,
    current_km: float | None,
    last_soc_raw: float | None,
    current_sub_soc: float | None,
    last_soc_km: float | None,
    last_refresh_ts: float,
    last_refresh_km: float | None,
    last_refresh_soc_raw: float | None,
    refresh_timestamps_hour: list[float] | tuple[float, ...],
    has_native_decimals: bool,
    estimated_cons_kwh_100: float,
    battery_capacity_kwh: float,
    min_refresh_interval_s: float = 180.0,
    max_refreshes_per_hour: int = 14,
    last_soc_change_ts: float | None = None,
    stale_cloud_fallback_s: float | None = None,
) -> tuple[bool, str]:
    """Decide whether to trigger an active vehicle refresh right after an expected 1% SoC drop."""
    if has_native_decimals:
        return (False, "native_decimals")
    if current_km is None or last_soc_raw is None or current_sub_soc is None or last_soc_km is None:
        return (False, "missing_telemetry")

    min_iv = max(60.0, float(min_refresh_interval_s or 180.0))
    if last_refresh_ts > 0.0 and (now_ts - last_refresh_ts) < min_iv:
        return (False, "cooldown")

    recent_hits = sum(1 for ts in (refresh_timestamps_hour or ()) if (now_ts - float(ts)) <= 3600.0)
    if recent_hits >= max(1, int(max_refreshes_per_hour or 14)):
        return (False, "hourly_cap")

    cap = max(10.0, float(battery_capacity_kwh or 77.0))
    cons = max(8.0, min(48.0, float(estimated_cons_kwh_100 or 17.5)))
    km_per_pct = cap / cons
    dkm_since_soc = max(0.0, float(current_km) - float(last_soc_km))

    if (
        last_refresh_soc_raw is not None
        and abs(float(last_refresh_soc_raw) - float(last_soc_raw)) < 0.25
        and last_refresh_km is not None
        and (float(current_km) - float(last_refresh_km)) < (km_per_pct * 0.40)
    ):
        return (False, "same_soc_backoff")

    if float(current_sub_soc) <= (float(last_soc_raw) + 0.25) or dkm_since_soc >= (km_per_pct * 0.85):
        return (True, "edge_expected")

    if (
        stale_cloud_fallback_s is not None
        and stale_cloud_fallback_s >= 180.0
        and last_soc_change_ts is not None
        and last_soc_change_ts > 0.0
        and dkm_since_soc >= 0.8
        and (now_ts - float(last_soc_change_ts)) >= float(stale_cloud_fallback_s)
    ):
        return (True, "stale_cloud_fallback")

    return (False, "mid_percent")


def project_live_drive_km(
    raw_km: float | None,
    start_sub_km: float | None,
    phone_gps_km: float | None,
) -> float | None:
    """Advance live trip odometer via smartphone Hybrid-GPS during cloud poll silences."""
    raw = safe_float(raw_km)
    start_sub = safe_float(start_sub_km)
    gps_km = safe_float(phone_gps_km)
    gps_proj: float | None = None
    if start_sub is not None and gps_km is not None and 0.0 < gps_km <= 500.0:
        gps_proj = start_sub + gps_km

    if raw is None:
        return round(gps_proj, 2) if gps_proj is not None else None
    if gps_proj is None:
        return round(raw, 2)
    return round(max(raw, gps_proj), 2)

