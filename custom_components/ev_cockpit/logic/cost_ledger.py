"""Pure cost ledger, dynamic tariff slot parsing, and subscription allocation logic."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from . import safe_float as _safe_float


def _default_parse_iso_dt(raw: Any) -> datetime | None:
    if isinstance(raw, datetime):
        return raw
    s = str(raw or "").strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def _parse_abo_amount(abo: dict[str, Any]) -> float:
    raw = abo.get("amount") if abo.get("amount") is not None else abo.get("monthly")
    val = _safe_float(raw)
    return val if (val is not None and val > 0.0) else 0.0


def _match_by_provider_tokens(
    candidates: list[dict[str, Any]],
    kw_tokens: list[str],
) -> list[dict[str, Any]]:
    if not kw_tokens:
        return []
    return [
        c
        for c in candidates
        if any(
            k in f"{c.get('cpo') or ''} {c.get('location') or ''}".lower()
            for k in kw_tokens
        )
    ]


def _allocate_proportional_by_kwh(
    alloc: dict[str, float],
    charges: list[dict[str, Any]],
    amount: float,
) -> None:
    tot_kwh = sum(float(c.get("kwh") or 0.0) for c in charges)
    if tot_kwh <= 0.0:
        return
    for c in charges:
        cid = str(c.get("id") or c.get("ts") or "")
        alloc[cid] = alloc.get(cid, 0.0) + amount * (float(c.get("kwh") or 0.0) / tot_kwh)


def _sum_extra_costs(obj: dict[str, Any]) -> float:
    extra_list = obj.get("extraCosts") if isinstance(obj.get("extraCosts"), list) else []
    total = sum(max(0.0, float(x.get("amount") or 0.0)) for x in extra_list if isinstance(x, dict))
    return round(total, 2)


def normalize_tariff_unit(raw_val: float, unit_str: str) -> float:
    """Convert subunit (ct/cent/pence/ore/rappen) or MWh prices into main currency per kWh."""
    u = str(unit_str or "").strip().lower().replace(" ", "")
    if "mwh" in u:
        return raw_val / 1000.0
    subunit_tokens = ("ct", "cent", "pence", "øre", "ore", "öre", "rappen", "rp/", "rp", "grosz", "gr/")
    if any(tok in u for tok in subunit_tokens) or u.startswith(("c/", "p/")):
        return raw_val / 100.0
    return raw_val


def avg_window_price(
    slots: list[tuple[datetime, datetime, float]],
    cand: datetime,
    dur_sec: float,
) -> float | None:
    """Compute time-weighted average price over [cand, cand + dur_sec] if >= 75% covered."""
    if not slots or dur_sec <= 0.0:
        return None
    win_end = cand + timedelta(seconds=dur_sec)
    covered_s = 0.0
    weighted_p = 0.0
    for s_dt, e_dt, price in slots:
        ov_s = max(cand, s_dt)
        ov_e = min(win_end, e_dt)
        if ov_e > ov_s:
            sec = (ov_e - ov_s).total_seconds()
            covered_s += sec
            weighted_p += sec * price
    if covered_s >= dur_sec * 0.75:
        return weighted_p / covered_s
    return None


def find_cheapest_window_in_slots(
    slots: list[tuple[datetime, datetime, float]],
    local_now: datetime,
    dep_dt: datetime,
    dur_sec: float,
    *,
    fallback_price: float = 0.0,
) -> tuple[datetime, float] | None:
    """Find cheapest contiguous charging window [start, start+dur_sec] before departure."""
    if dur_sec <= 60.0 or dep_dt <= local_now or not slots:
        return None

    latest_start = dep_dt - timedelta(seconds=dur_sec)
    if latest_start <= local_now:
        cur_p = avg_window_price(slots, local_now, dur_sec)
        return (local_now, round(cur_p if cur_p is not None else fallback_price, 4))

    candidates: list[datetime] = [local_now]
    for s_dt, _, _ in slots:
        if local_now < s_dt <= latest_start:
            candidates.append(s_dt)
    candidates.append(latest_start)

    best_start: datetime | None = None
    best_avg_price = float("inf")
    for cand in candidates:
        avg_p = avg_window_price(slots, cand, dur_sec)
        if avg_p is not None and avg_p < best_avg_price - 1e-6:
            best_avg_price = avg_p
            best_start = cand

    if best_start is None:
        return None
    return (best_start, round(best_avg_price, 4))


def accumulate_active_charge_cost_slice(
    sess: dict[str, Any],
    *,
    now_ts: float,
    is_home: bool,
    cur_kw: float,
    cur_price: float | None,
) -> None:
    """Integrate time-weighted energy and cost slice for an active charging session."""
    last_ts = float(sess.get("last_cost_ts") or now_ts)
    last_kw = float(sess.get("last_cost_kw") or 0.0)
    last_price = _safe_float(sess.get("last_tariff_price"))

    dt_s = now_ts - last_ts
    if 0.0 < dt_s <= 3600.0 and is_home and last_price is not None and last_kw > 0.1:
        d_kwh = last_kw * (dt_s / 3600.0)
        sess["kwh_acc"] = float(sess.get("kwh_acc") or 0.0) + d_kwh
        sess["cost_acc"] = float(sess.get("cost_acc") or 0.0) + (d_kwh * last_price)

    sess["last_cost_ts"] = now_ts
    sess["last_cost_kw"] = cur_kw if cur_kw > 0.1 else last_kw
    if cur_price is not None:
        sess["last_tariff_price"] = cur_price
        samples: list[float] = sess.setdefault("price_samples", [])
        if not samples or abs(samples[-1] - cur_price) > 0.0001:
            samples.append(cur_price)


def parse_tariff_forecast_slots(
    attrs: dict[str, Any],
    *,
    surcharge: float = 0.0,
    local_today: datetime | None = None,
    parse_iso_dt: Callable[[Any], datetime | None] | None = None,
) -> list[tuple[datetime, datetime, float]]:
    """Parse upcoming price slots from common HA dynamic tariff entity attributes."""
    if not isinstance(attrs, dict):
        return []
    unit = str(attrs.get("unit_of_measurement") or "")
    dt_parser = parse_iso_dt or _default_parse_iso_dt
    raw_slots: list[tuple[datetime, datetime, float]] = []

    price_keys = (
        "total",
        "value",
        "price",
        "price_per_kwh",
        "value_inc_vat",
        "marketprice",
        "spot_price",
        "cost",
        "rate",
        "per_kwh",
    )
    start_keys = ("start", "startsAt", "start_time", "valid_from", "from", "datetime", "time", "timestamp")
    end_keys = ("end", "endsAt", "end_time", "valid_to", "to")

    def _parse_entry(item: Any) -> tuple[datetime, datetime, float] | None:
        if not isinstance(item, dict):
            return None
        p_raw = None
        for pk in price_keys:
            if pk in item:
                p_raw = _safe_float(item.get(pk))
                if p_raw is not None:
                    break
        if p_raw is None:
            return None
        s_dt = None
        for sk in start_keys:
            if item.get(sk):
                s_dt = dt_parser(item.get(sk))
                if s_dt is not None:
                    break
        if s_dt is None:
            return None
        e_dt = None
        for ek in end_keys:
            if item.get(ek):
                e_dt = dt_parser(item.get(ek))
                if e_dt is not None:
                    break
        if e_dt is None or e_dt <= s_dt:
            e_dt = s_dt + timedelta(hours=1)
        norm_p = normalize_tariff_unit(p_raw, unit) + surcharge
        return (s_dt, e_dt, round(norm_p, 4))

    for key in ("raw_today", "raw_tomorrow", "data", "prices", "rates", "forecast", "price_info"):
        val = attrs.get(key)
        if isinstance(val, list):
            for item in val:
                parsed = _parse_entry(item)
                if parsed is not None:
                    raw_slots.append(parsed)

    if not raw_slots:
        base_today = local_today or datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        for day_offset, key in ((0, "today"), (1, "tomorrow")):
            val = attrs.get(key)
            if not isinstance(val, list) or not val:
                continue
            if isinstance(val[0], dict):
                for item in val:
                    parsed = _parse_entry(item)
                    if parsed is not None:
                        raw_slots.append(parsed)
            else:
                nums = [_safe_float(x) for x in val]
                if all(x is not None for x in nums) and len(nums) in (24, 48, 96):
                    slot_min = int(1440 / len(nums))
                    day_start = base_today + timedelta(days=day_offset)
                    for idx, num in enumerate(nums):
                        if num is None:
                            continue
                        s_dt = day_start + timedelta(minutes=idx * slot_min)
                        e_dt = s_dt + timedelta(minutes=slot_min)
                        norm_p = normalize_tariff_unit(num, unit) + surcharge
                        raw_slots.append((s_dt, e_dt, round(norm_p, 4)))

    if not raw_slots:
        return []

    by_start: dict[float, tuple[datetime, datetime, float]] = {}
    for slot in raw_slots:
        by_start[slot[0].timestamp()] = slot
    return [by_start[k] for k in sorted(by_start.keys())]


def add_months_iso_str(iso_date: str, months: int) -> str:
    """Shift an ISO date string (YYYY-MM-DD) by whole calendar months, clamping to month end."""
    try:
        y, m, d = [int(x) for x in iso_date[:10].split("-")]
        total_m = (y * 12 + (m - 1)) + months
        ny = total_m // 12
        nm = (total_m % 12) + 1
        next_m = datetime(ny + 1, 1, 1) if nm == 12 else datetime(ny, nm + 1, 1)
        max_d = (next_m - timedelta(days=1)).day
        return f"{ny:04d}-{nm:02d}-{min(d, max_d):02d}"
    except Exception:
        return iso_date


def compute_active_monthly_abo_cost(
    abos: list[dict[str, Any]] | None,
    *,
    fallback_monthly_abo: float = 0.0,
    today_iso: str,
    target_ym: str | None = None,
) -> float:
    """Compute recurring or month-specific subscription cost from persisted abos."""
    if not isinstance(abos, list) or not abos:
        return max(0.0, round(float(fallback_monthly_abo or 0.0), 2))
    total = 0.0
    for abo in abos:
        if not isinstance(abo, dict):
            continue
        amount = _parse_abo_amount(abo)
        if amount <= 0.0:
            continue
        btype = str(abo.get("billingType") or "recurring").lower()
        start_d = str(abo.get("startDate") or "")[:10]
        if len(start_d) != 10:
            continue
        end_d = str(abo.get("endDate") or "")[:10]
        if target_ym:
            if btype == "once":
                if start_d <= today_iso and start_d.startswith(target_ym):
                    total += amount
            else:
                if start_d > today_iso:
                    continue
                eff_end = end_d if (len(end_d) == 10 and end_d < today_iso) else today_iso
                cur = start_d
                guard = 0
                while cur <= eff_end and guard < 600:
                    guard += 1
                    if cur.startswith(target_ym):
                        total += amount
                    cur = add_months_iso_str(cur, 1)
        else:
            if btype != "recurring" or start_d > today_iso:
                continue
            if len(end_d) == 10 and end_d < today_iso:
                continue
            total += amount
    return round(total, 2)


def build_charge_effective_tags_map(charges: list[dict[str, Any]]) -> dict[str, set[str]]:
    """Return explicitly assigned lowercase tags per charge."""
    out: dict[str, set[str]] = {}
    for ch in charges:
        cid = str(ch.get("id") or ch.get("ts") or "")
        out[cid] = {
            str(x or "").strip().lower()
            for x in (ch.get("tags") or [])
            if str(x or "").strip()
        }
    return out


def compute_charge_abo_allocations(
    abos: list[dict[str, Any]] | None,
    charges: list[dict[str, Any]],
    *,
    today_iso: str,
) -> dict[str, float]:
    """Allocate one-time and recurring subscriptions to matching charges by tag, provider, or active window."""
    alloc: dict[str, float] = {}
    if not isinstance(abos, list) or not abos or not charges:
        return alloc

    charge_tags_map = build_charge_effective_tags_map(charges)
    ignored_tokens = (
        "pass", "passport", "abo", "urlaub", "monat",
        "monatlich", "einmalig", "tarif", "lade", "karte",
    )

    for abo in abos:
        if not isinstance(abo, dict):
            continue
        amount = _parse_abo_amount(abo)
        if amount <= 0.0:
            continue
        btype = str(abo.get("billingType") or "recurring").lower()
        start_d = str(abo.get("startDate") or "")[:10]
        if len(start_d) != 10:
            continue
        end_d = str(abo.get("endDate") or "")[:10]
        abo_tags = {
            str(x or "").strip().lower()
            for x in (abo.get("tags") or [])
            if str(x or "").strip()
        }
        abo_name = str(abo.get("name") or "").strip().lower()
        kw_tokens = [
            tok
            for tok in abo_name.replace("-", " ").replace("/", " ").split()
            if len(tok) >= 4 and tok not in ignored_tokens
        ]

        def _match_by_tag(pool: list[dict[str, Any]], tags: set[str] = abo_tags) -> list[dict[str, Any]]:
            if not tags:
                return []
            return [
                c
                for c in pool
                if charge_tags_map.get(str(c.get("id") or c.get("ts") or ""), set()) & tags
            ]

        if btype == "once":
            assigned_cid = str(abo.get("assignedChargeId") or "").strip()
            if assigned_cid:
                direct_match = next(
                    (c for c in charges if str(c.get("id") or c.get("ts") or "") == assigned_cid),
                    None,
                )
                if direct_match is not None:
                    alloc[assigned_cid] = alloc.get(assigned_cid, 0.0) + amount
                    continue
            win_end = end_d if len(end_d) == 10 else add_months_iso_str(start_d, 1)
            in_win = [
                c
                for c in charges
                if start_d <= str(c.get("date") or "")[:10] <= win_end and float(c.get("kwh") or 0) > 0
            ]
            targets = _match_by_tag(in_win)
            if not targets and abo_tags:
                all_with_kwh = [c for c in charges if float(c.get("kwh") or 0) > 0]
                targets = _match_by_tag(all_with_kwh)
            if not targets:
                if not in_win:
                    continue
                targets = _match_by_provider_tokens(in_win, kw_tokens)
                if not targets:
                    dc_win = [c for c in in_win if str(c.get("type") or "").upper() == "DC"]
                    targets = dc_win if dc_win else in_win
            _allocate_proportional_by_kwh(alloc, targets, amount)
        else:
            eff_end = min(end_d, today_iso) if len(end_d) == 10 else today_iso
            cur_start = start_d
            guard = 0
            while cur_start <= eff_end and guard < 120:
                guard += 1
                next_start = add_months_iso_str(cur_start, 1)
                in_period = [
                    c
                    for c in charges
                    if cur_start <= str(c.get("date") or "")[:10] < next_start and float(c.get("kwh") or 0) > 0
                ]
                if in_period:
                    targets = _match_by_tag(in_period) or _match_by_provider_tokens(in_period, kw_tokens) or in_period
                    _allocate_proportional_by_kwh(alloc, targets, amount)
                cur_start = next_start

    return alloc


def resolve_effective_price_per_kwh(
    charges: list[dict[str, Any]],
    *,
    trip: dict[str, Any] | None = None,
    current_battery_price: float = 0.0,
    fallback_price: float = 0.35,
) -> float:
    """Return best electricity price per kWh for savings calculations (trip ledger -> battery -> charges -> fallback)."""
    if isinstance(trip, dict):
        bp = _safe_float(trip.get("batteryPricePerKwh"))
        if bp is not None and 0.05 <= bp <= 2.5:
            return float(bp)
    if current_battery_price and 0.05 <= current_battery_price <= 2.5:
        return float(current_battery_price)
    tot_kwh = sum(float(c.get("kwh") or 0.0) for c in charges)
    tot_cost = sum(float(c.get("cost") or 0.0) for c in charges)
    if tot_kwh > 1.0 and tot_cost > 0.0:
        return round(tot_cost / tot_kwh, 4)
    return max(0.05, float(fallback_price or 0.35))


def replay_virtual_battery_cost_ledger(
    charges: list[dict[str, Any]],
    trips: list[dict[str, Any]],
    *,
    abos: list[dict[str, Any]] | None,
    battery_capacity_kwh: float,
    fallback_price: float,
    learned_cons_kwh_100: float,
    avg_cons_kwh_100: float,
    today_iso: str,
    ice_consumption_l_100km: float,
    ice_fuel_type: str,
    home_green_electricity: bool,
    co2_kg_per_liter: float,
    country_grid_co2_map: dict[str, float],
    resolve_fuel_country: Callable[[dict[str, Any]], str],
    get_cached_fuel_price: Callable[[str, str], tuple[float, str]],
    get_grid_co2: Callable[[str, bool], tuple[float, str]],
) -> float:
    """Replay charges & trips chronologically to compute moving-average battery price, ICE/CO2 & trip costs."""
    cap = max(20.0, float(battery_capacity_kwh or 77.0))
    fb_price = max(0.05, float(fallback_price or 0.35))
    learned_cons = max(8.0, float(learned_cons_kwh_100 or 18.0))
    ev_cons_ref = max(6.0, float(avg_cons_kwh_100 or learned_cons))

    abo_alloc = compute_charge_abo_allocations(abos, charges, today_iso=today_iso)

    events: list[tuple[float, int, str, dict[str, Any]]] = []
    for c in charges:
        ts_ms = float(c.get("ts") or 0)
        if ts_ms > 0:
            events.append((ts_ms, 0, "charge", c))

    for t in trips:
        legs = t.get("legs")
        if isinstance(legs, list) and len(legs) >= 2:
            for leg in legs:
                if isinstance(leg, dict):
                    ts_ms = float(leg.get("ts") or t.get("ts") or 0)
                    events.append((ts_ms, 1, "leg", leg))
        else:
            ts_ms = float(t.get("ts") or 0)
            events.append((ts_ms, 1, "trip", t))

    events.sort(key=lambda x: (x[0], x[1]))

    bat_kwh = cap * 0.5
    bat_price = fb_price
    bat_abo_price = 0.0

    for _, _, kind, obj in events:
        if kind == "charge":
            cid = str(obj.get("id") or obj.get("ts") or "")
            billed_kwh = max(0.0, float(obj.get("kwh") or 0.0))
            base_cost = max(0.0, float(obj.get("cost") or 0.0))
            abo_add = max(0.0, float(abo_alloc.get(cid, 0.0)))
            eff_cost = base_cost + abo_add

            s0 = _safe_float(obj.get("socStart"))
            s1 = _safe_float(obj.get("socEnd"))
            stored_net = _safe_float(obj.get("netKwh"))
            if s0 is not None and s1 is not None and s1 > s0:
                net_added = ((s1 - s0) / 100.0) * cap
                bat_kwh = max(0.0, (s0 / 100.0) * cap)
            elif stored_net is not None and stored_net > 0.1:
                net_added = stored_net
            else:
                net_added = billed_kwh * 0.92

            if net_added > 0.1 and eff_cost > 0.0:
                total_e = bat_kwh + net_added
                bat_price = (bat_kwh * bat_price + eff_cost) / total_e
                bat_abo_price = (bat_kwh * bat_abo_price + abo_add) / total_e
                bat_kwh = min(cap, total_e)
            obj["aboCostShare"] = round(abo_add, 2)
            obj["effectiveCost"] = round(eff_cost, 2)

            equiv_km = (net_added / (ev_cons_ref / 100.0)) if net_added > 0.05 else 0.0
            fuel_liters = (equiv_km / 100.0) * ice_consumption_l_100km
            ch_cc = resolve_fuel_country(obj)
            ch_date = str(obj.get("date") or "")[:10]
            stored_fp = _safe_float(obj.get("fuelPricePerLiter"))
            if stored_fp is None or str(obj.get("fuelType") or "") != ice_fuel_type:
                fp_val, fp_src = get_cached_fuel_price(ch_cc, ch_date)
                obj["fuelCountry"] = ch_cc
                obj["fuelType"] = ice_fuel_type
                obj["fuelPricePerLiter"] = fp_val
                obj["fuelPriceSource"] = fp_src
                stored_fp = fp_val
            ice_cost = round(fuel_liters * stored_fp, 2)
            obj["equivKm"] = round(equiv_km, 1)
            obj["fuelSavedLiters"] = round(fuel_liters, 2)
            obj["iceCost"] = ice_cost
            obj["fuelSavings"] = round(ice_cost - eff_cost, 2)

            if not obj.get("greenPowerManual"):
                obj["greenPower"] = bool(home_green_electricity and obj.get("isHome"))
            is_green_charge = bool(obj.get("greenPower"))

            stored_co2_g = _safe_float(obj.get("gridCo2GKwh"))
            stored_co2_src = str(obj.get("gridCo2Source") or "")
            if stored_co2_g is None or (stored_co2_src != "sensor" and ch_cc in country_grid_co2_map):
                g_val, g_src = get_grid_co2(ch_cc, False)
                obj["gridCo2GKwh"] = g_val
                obj["gridCo2Source"] = g_src
                stored_co2_g = g_val

            ice_co2_kg = round(fuel_liters * co2_kg_per_liter, 2)
            if is_green_charge:
                ev_co2_kg = 0.0
            else:
                ev_grid_kwh = (
                    max(0.0, float(obj["gridKwh"]))
                    if _safe_float(obj.get("gridKwh")) is not None
                    else billed_kwh
                )
                ev_co2_kg = round((ev_grid_kwh * stored_co2_g) / 1000.0, 2)
            obj["iceCo2Kg"] = ice_co2_kg
            obj["evCo2Kg"] = ev_co2_kg
            obj["co2SavedKg"] = round(ice_co2_kg - ev_co2_kg, 2)
        else:
            km = max(0.0, float(obj.get("km") or 0.0))
            kwh = max(0.0, float(obj.get("kwh") or 0.0))
            if kwh <= 0.0 and km > 0.0:
                cons = float(obj.get("consumption") or learned_cons)
                kwh = (km * cons) / 100.0

            s0 = _safe_float(obj.get("socStart"))
            if s0 is not None:
                actual_start_kwh = (s0 / 100.0) * cap
                if actual_start_kwh > bat_kwh + 3.0:
                    missing_kwh = actual_start_kwh - bat_kwh
                    bat_price = (bat_kwh * bat_price + missing_kwh * fb_price) / actual_start_kwh
                    bat_abo_price = (bat_kwh * bat_abo_price) / actual_start_kwh
                bat_kwh = actual_start_kwh

            energy_cost = round(kwh * bat_price, 2)
            abo_share = round(kwh * bat_abo_price, 2)
            extra_total = _sum_extra_costs(obj)

            obj["batteryPricePerKwh"] = round(bat_price, 4)
            obj["energyCost"] = energy_cost
            obj["aboCostShare"] = abo_share
            obj["extraCostsTotal"] = extra_total
            obj["tripCost"] = round(energy_cost + extra_total, 2)

            bat_kwh = max(0.0, bat_kwh - kwh)

    for t in trips:
        legs = t.get("legs")
        if isinstance(legs, list) and len(legs) >= 2:
            e_cost = round(sum(float(lg.get("energyCost") or 0.0) for lg in legs if isinstance(lg, dict)), 2)
            a_share = round(sum(float(lg.get("aboCostShare") or 0.0) for lg in legs if isinstance(lg, dict)), 2)
            tot_kwh = sum(max(0.0, float(lg.get("kwh") or 0.0)) for lg in legs if isinstance(lg, dict))
            extra_total = _sum_extra_costs(t)
            t["energyCost"] = e_cost
            t["aboCostShare"] = a_share
            t["extraCostsTotal"] = extra_total
            t["tripCost"] = round(e_cost + extra_total, 2)
            t["batteryPricePerKwh"] = round(e_cost / tot_kwh, 4) if tot_kwh > 0.05 else round(bat_price, 4)

    return round(bat_price, 4)
