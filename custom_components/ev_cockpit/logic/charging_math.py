"""Pure charging math: loss modeling, DC tapering ETA, CPO matching, curve merge & pauses."""
from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from . import safe_float


def apply_charging_loss(
    net_kwh: float,
    charge_type: str,
    ac_loss_pct: float,
    dc_loss_pct: float,
) -> tuple[float, float]:
    """Convert battery net kWh to estimated billed gross kWh using configured AC/DC loss percentage."""
    clean_net = max(0.0, float(net_kwh or 0.0))
    if str(charge_type or "").strip().upper() == "DC":
        loss_pct = max(0.0, min(20.0, float(dc_loss_pct)))
    else:
        loss_pct = max(0.0, min(30.0, float(ac_loss_pct)))
    gross_kwh = round(clean_net * (1.0 + loss_pct / 100.0), 2)
    return (gross_kwh, round(loss_pct, 1))


def compute_measured_loss_pct(gross_kwh: float, net_kwh: float) -> float | None:
    """Compute measured charging loss percentage from gross energy vs battery net energy."""
    g = float(gross_kwh or 0.0)
    n = float(net_kwh or 0.0)
    if g <= 0.2 or n <= 0.2 or g < n:
        return None
    return round(((g - n) / g) * 100.0, 1)


def is_charge_dc(charge: dict[str, Any]) -> bool:
    """Return True if a charge session is DC / HPC (>= 24 kW)."""
    if str(charge.get("type") or "").strip().upper() == "DC":
        return True
    if (safe_float(charge.get("peakKw")) or 0.0) >= 24.0:
        return True
    if (safe_float(charge.get("avgKw")) or 0.0) >= 24.0:
        return True
    return False


def cpo_matches(candidate: str, target: str) -> bool:
    """Fuzzy normalized match between a candidate CPO string and a target CPO name."""
    def _norm(raw: str) -> str:
        txt = str(raw or "").strip().lower()
        txt = re.sub(r"\b(gmbh|ag|co\.?\s*kg|se|mbh|charging|ladestation|energienetze|netze)\b", " ", txt)
        txt = re.sub(r"[^a-z0-9äöüß]+", " ", txt)
        return re.sub(r"\s+", " ", txt).strip()

    a = _norm(candidate)
    b = _norm(target)
    if not a or not b:
        return False
    return a == b or a in b or b in a


def is_osm_element_dc(tags: dict[str, Any]) -> bool:
    """Return True if an OSM charging_station element looks like a DC / HPC site."""
    if not isinstance(tags, dict):
        return False
    for sock_k in ("socket:type2_combo", "socket:chademo"):
        val = str(tags.get(sock_k) or "").strip().lower()
        if val and val not in ("no", "0", "false"):
            return True
    for out_k in ("socket:type2_combo:output", "output", "maxpower"):
        raw_o = str(tags.get(out_k) or "").strip()
        m_kw = re.search(r"(\d+(?:[.,]\d+)?)", raw_o)
        if m_kw and float(m_kw.group(1).replace(",", ".")) >= 45.0:
            return True
    comb_brand = f"{tags.get('brand') or ''} {tags.get('operator') or ''} {tags.get('network') or ''} {tags.get('name') or ''}".lower()
    return any(hpc in comb_brand for hpc in ("ionity", "fastned", "tesla supercharger", "supercharger", "alpitronic"))


DEFAULT_DC_TAPERING_POINTS: list[tuple[float, float]] = [
    (0.0, 1.00), (30.0, 1.00), (35.0, 0.96), (45.0, 0.86),
    (55.0, 0.72), (65.0, 0.58), (75.0, 0.48), (80.0, 0.42),
    (85.0, 0.34), (90.0, 0.25), (95.0, 0.16), (100.0, 0.10),
]


def interp_curve_points(pts: list[tuple[float, float]], soc: float) -> float:
    """Piecewise-linear interpolation over sorted (soc, value) curve points."""
    if not pts:
        return 0.0
    if soc <= pts[0][0]:
        return pts[0][1]
    if soc >= pts[-1][0]:
        return pts[-1][1]
    for i in range(len(pts) - 1):
        s0, v0 = pts[i]
        s1, v1 = pts[i + 1]
        if s0 <= soc <= s1:
            frac = (soc - s0) / max(0.01, s1 - s0)
            return v0 + frac * (v1 - v0)
    return pts[-1][1]


def estimate_dc_tapering_minutes(
    soc: float,
    target_soc: float,
    current_kw: float,
    battery_capacity_kwh: float,
    charges: list[dict[str, Any]],
    vehicle_dc_curve: list[tuple[float, float]] | None = None,
) -> float:
    """Estimate remaining DC charge minutes taking into account learned/profile SoC tapering."""
    if target_soc <= soc or current_kw <= 0.5:
        return 0.0

    buckets: dict[int, list[float]] = {}
    for chg in charges:
        if str(chg.get("type", "")).upper() != "DC":
            continue
        curve = chg.get("curve") or []
        if len(curve) < 3:
            continue
        peak = max([float(p.get("kw", 0) or 0) for p in curve] + [float(chg.get("peakKw", 0) or 0)])
        if peak < 24.0:
            continue
        for pt in curve:
            ps = safe_float(pt.get("soc"))
            pk = safe_float(pt.get("kw"))
            if ps is None or pk is None or pk <= 0.5:
                continue
            b = int(round(ps / 5.0) * 5)
            buckets.setdefault(b, []).append(min(1.0, max(0.08, pk / peak)))

    learned_pts: list[tuple[float, float]] = []
    if len(buckets) >= 3:
        for b in range(0, 105, 5):
            vals = buckets.get(b)
            if vals:
                learned_pts.append((float(b), sum(vals) / len(vals)))
            else:
                learned_pts.append((float(b), interp_curve_points(DEFAULT_DC_TAPERING_POINTS, float(b))))
        for i in range(1, len(learned_pts)):
            if learned_pts[i][0] > 30.0 and learned_pts[i][1] > learned_pts[i - 1][1]:
                learned_pts[i] = (learned_pts[i][0], learned_pts[i - 1][1])
    elif vehicle_dc_curve:
        p_pk = max(1.0, max(kw for _, kw in vehicle_dc_curve))
        learned_pts = [(float(s), min(1.0, max(0.08, float(kw) / p_pk))) for s, kw in vehicle_dc_curve]
    else:
        learned_pts = DEFAULT_DC_TAPERING_POINTS

    ref_at_cur = max(0.10, interp_curve_points(learned_pts, soc))
    scale = current_kw / ref_at_cur
    total_min = 0.0
    s_cur = float(soc)
    step = 1.0
    cap = max(1.0, float(battery_capacity_kwh))
    while s_cur < target_soc:
        s_next = min(target_soc, s_cur + step)
        s_mid = (s_cur + s_next) / 2.0
        est_kw = interp_curve_points(learned_pts, s_mid) * scale
        est_kw = min(current_kw, max(8.0, current_kw * 0.08, est_kw))
        kwh_step = ((s_next - s_cur) / 100.0) * cap
        total_min += (kwh_step / est_kw) * 60.0
        s_cur = s_next
    return total_min


def charge_end_ts_ms(ch: dict[str, Any]) -> int:
    """Return effective end timestamp (ms) of a charge session."""
    end_ts = int(ch.get("endTs") or 0)
    start_ts = int(ch.get("ts") or 0)
    if end_ts > start_ts:
        return end_ts
    dur_min = max(1.0, float(ch.get("duration") or 1.0))
    return int(start_ts + dur_min * 60000)


def merge_charge_curves(parts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge SoC->kW charging curves across multiple sub-sessions into one continuous curve."""
    buckets: dict[int, list[float]] = {}
    for part in parts:
        for pt in (part.get("curve") or []):
            if not isinstance(pt, dict):
                continue
            s = safe_float(pt.get("soc"))
            k = safe_float(pt.get("kw"))
            if s is None or k is None or k <= 0.1:
                continue
            buckets.setdefault(round(s), []).append(k)
    return [
        {"soc": s, "kw": round(sum(vals) / len(vals), 1)}
        for s, vals in sorted(buckets.items())
    ]


def _default_local_hhmm(ts_ms: int) -> str:
    return datetime.fromtimestamp(ts_ms / 1000.0, tz=UTC).astimezone().strftime("%H:%M")


def extract_charge_pauses(
    ordered_parts: list[dict[str, Any]],
    *,
    format_hhmm: Callable[[int], str] | None = None,
) -> list[dict[str, Any]]:
    """Extract pause markers (SoC + duration) between interrupted charging sub-sessions."""
    fmt = format_hhmm or _default_local_hhmm
    pauses: list[dict[str, Any]] = []
    seen_keys: set[tuple[int, int]] = set()

    for part in ordered_parts:
        for ex_p in (part.get("pauses") or []):
            if not isinstance(ex_p, dict):
                continue
            p_soc = safe_float(ex_p.get("soc"))
            p_dur = safe_float(ex_p.get("durationMin"))
            if p_soc is None or p_dur is None or p_dur < 1:
                continue
            key = (round(p_soc), round(p_dur))
            if key not in seen_keys:
                seen_keys.add(key)
                pauses.append(dict(ex_p))

    for idx in range(len(ordered_parts) - 1):
        a = ordered_parts[idx]
        b = ordered_parts[idx + 1]
        a_end_ms = charge_end_ts_ms(a)
        b_start_ms = int(b.get("ts") or 0)
        if b_start_ms <= a_end_ms:
            continue
        gap_min = round((b_start_ms - a_end_ms) / 60000.0)
        if gap_min < 2:
            continue

        soc_a = safe_float(a.get("socEnd"))
        soc_b = safe_float(b.get("socStart"))
        if soc_a is None and isinstance(a.get("curve"), list) and a["curve"]:
            soc_a = safe_float(a["curve"][-1].get("soc"))
        if soc_b is None and isinstance(b.get("curve"), list) and b["curve"]:
            soc_b = safe_float(b["curve"][0].get("soc"))
        if soc_a is not None and soc_b is not None:
            pause_soc = round((soc_a + soc_b) / 2.0)
        elif soc_a is not None:
            pause_soc = round(soc_a)
        elif soc_b is not None:
            pause_soc = round(soc_b)
        else:
            continue

        key = (pause_soc, int(gap_min))
        if key in seen_keys:
            continue
        seen_keys.add(key)
        pauses.append(
            {
                "soc": pause_soc,
                "durationMin": int(gap_min),
                "startTime": fmt(a_end_ms),
                "endTime": fmt(b_start_ms),
                "startTs": a_end_ms,
                "endTs": b_start_ms,
            }
        )

    pauses.sort(key=lambda x: (int(x.get("soc") or 0), int(x.get("startTs") or 0)))
    return pauses
