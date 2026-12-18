"""Period efficiency score rollups, comparisons, and vehicle stats summary mixin."""
from __future__ import annotations

import calendar
from datetime import datetime, timedelta
import logging
import re
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    KM_PER_MILE,
    SENSOR_V2X_LIMIT,
    SENSOR_SOC,
)
from ..logic.trip_stats import (
    build_period_comparison,
    compute_period_efficiency_score,
    trip_block_soc_endpoints,
    trips_are_discharge_contiguous,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class EfficiencySummaryMixin:
    """Period efficiency score rollups, comparisons, and vehicle stats summary mixin."""

    def _recompute_all_efficiency_scores(self) -> None:
        """Score every stored trip and consolidated long-distance trip (including legs, DC stops, wind/rain & what-if tips)."""
        self._compute_learned_weather_profile()
        v_opt, v_cap = self._compute_optimal_cruise_speed()
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))
        has_native_dec = bool(self.storage.settings.get("sub_soc_has_native_decimals"))
        wt_pct = float(self.winter_tire_penalty_pct)
        for _pass in range(2):
            for t in self.storage.trips:
                legs = t.get("legs")
                if isinstance(legs, list) and len(legs) >= 2:
                    if _pass == 0:
                        self._distribute_parent_elevation_and_roads_to_legs(t)
                    stops = t.get("stops") if isinstance(t.get("stops"), list) else []
                    stop_after_leg = {int(st.get("afterLeg") or 0): st for st in stops if isinstance(st, dict)}
                    tot_ist_kwh = 0.0
                    tot_soll_kwh = 0.0
                    tot_soll_nt_kwh = 0.0
                    tot_km_valid = 0.0
                    style_num = 0.0
                    style_den = 0.0
                    any_dc_stop = any(
                        isinstance(st, dict)
                        and st.get("type") == "charge"
                        and str(st.get("chargeType") or "").upper() == "DC"
                        for st in stops
                    )

                    for l_idx, lg in enumerate(legs):
                        if not isinstance(lg, dict):
                            continue
                        prev_stop = stop_after_leg.get(l_idx)
                        next_stop = stop_after_leg.get(l_idx + 1)
                        apply_cs = (
                            l_idx == 0
                            or (
                                isinstance(prev_stop, dict)
                                and prev_stop.get("type") != "charge"
                                and float(prev_stop.get("duration") or 0.0) > 90.0
                            )
                        )
                        pre_dc = bool(
                            isinstance(next_stop, dict)
                            and next_stop.get("type") == "charge"
                            and str(next_stop.get("chargeType") or "").upper() == "DC"
                        )
                        l_res = self._score_single_trip_or_leg(
                            lg,
                            apply_cold_start=apply_cs,
                            pre_dc_stop=pre_dc,
                            winter_penalty_pct=wt_pct,
                            v_cap=v_cap,
                            v_opt=v_opt,
                        )
                        lg["efficiencyScore"] = l_res["score"]
                        lg["scoreConfidence"] = l_res["confidence"]
                        lg["scoreMode"] = l_res["scoreMode"]
                        lg["scoreExpectedCons"] = l_res["expectedCons"]
                        lg["scoreRatio"] = l_res["ratio"]
                        lg["scoreRatioNoTire"] = l_res["ratioNoTire"]
                        lg["scoreDetails"] = l_res

                        l_km = max(0.0, float(lg.get("km") or 0.0))
                        if l_km > 0.2 and l_res["actualAdjCons"] is not None and l_res["expectedCons"] > 1.0:
                            tot_ist_kwh += (l_res["actualAdjCons"] * l_km) / 100.0
                            tot_soll_kwh += (l_res["expectedCons"] * l_km) / 100.0
                            tot_soll_nt_kwh += (l_res["expectedNoTireCons"] * l_km) / 100.0
                            tot_km_valid += l_km
                        if l_res["styleScore"] is not None and l_km > 0.2:
                            style_num += float(l_res["styleScore"]) * l_km
                            style_den += l_km

                    soc_step_pct = 0.05 if has_native_dec else 0.50
                    soc_unc = round(((soc_step_pct / 100.0) * cap / max(0.5, tot_km_valid or 1.0)) * 100.0, 1)

                    # If merged trip has no charging stop between legs (e.g. 40 km + 4 km pause),
                    # check continuous SoC delta across the combined trip so 1% rounding cancels out cleanly.
                    any_charge_stop = any(isinstance(st, dict) and st.get("type") == "charge" for st in stops)
                    if not any_charge_stop and tot_km_valid >= 10.0:
                        s_first = _safe_float(legs[0].get("socStart"))
                        s_last = _safe_float(legs[-1].get("socEnd"))
                        if s_first is not None and s_last is not None and s_first > s_last:
                            cont_raw_kwh = ((s_first - s_last) / 100.0) * cap
                            elev_delta_tot = _safe_float(t.get("elevDeltaKwh")) or 0.0
                            cont_adj_kwh = cont_raw_kwh - elev_delta_tot
                            cont_c = (cont_adj_kwh / tot_km_valid) * 100.0
                            if 6.0 <= cont_c <= 55.0:
                                tot_ist_kwh = cont_adj_kwh

                    if tot_km_valid >= 1.0 and tot_soll_kwh > 0.1:
                        r_tot = tot_ist_kwh / tot_soll_kwh
                        r_tot_nt = tot_ist_kwh / max(0.1, tot_soll_nt_kwh)
                        eff_s = self._sigmoid_efficiency_score(r_tot)
                        st_s = int(round(style_num / style_den)) if style_den >= 1.0 else None

                        if has_native_dec:
                            conf = "high" if tot_km_valid >= 5.0 else ("medium" if tot_km_valid >= 3.0 else "low")
                            conf_reason = "obd_high" if conf == "high" else ("obd_short" if conf == "medium" else "too_short_obd")
                        else:
                            conf = "high" if tot_km_valid >= 45.0 else ("medium" if tot_km_valid >= 20.0 else "low")
                            conf_reason = "long_trip_high" if conf == "high" else ("medium_distance_no_obd" if conf == "medium" else "too_short_no_obd")

                        if conf in ("high", "medium"):
                            final_s: int | None = (
                                max(1, min(100, int(round(0.70 * eff_s + 0.30 * st_s))))
                                if st_s is not None
                                else eff_s
                            )
                            s_mode = "hybrid" if st_s is not None else "efficiency"

                            # For short legs inside a valid merged trip (e.g. 40 km + 4 km), compute a context-backed
                            # score for the short leg too instead of hiding it as red "-"
                            for lg in legs:
                                if not isinstance(lg, dict):
                                    continue
                                if lg.get("efficiencyScore") is not None:
                                    continue
                                l_det = lg.get("scoreDetails") if isinstance(lg.get("scoreDetails"), dict) else {}
                                l_reason = str(l_det.get("confidenceReason") or "")
                                if l_reason in ("too_short_no_obd", "too_short_obd", "no_soc_drop"):
                                    l_ratio = _safe_float(l_det.get("ratio"))
                                    # Blend short-leg ratio strongly toward the clean merged parent ratio when noisy
                                    if l_ratio is not None and 0.55 <= l_ratio <= 1.65 and l_reason != "no_soc_drop":
                                        l_km_v = max(0.5, float(lg.get("km") or 0.5))
                                        w_leg = min(0.65, l_km_v / 20.0)
                                        eff_r = w_leg * l_ratio + (1.0 - w_leg) * r_tot
                                    else:
                                        eff_r = r_tot
                                    l_eff_s = self._sigmoid_efficiency_score(eff_r)
                                    l_st_s = _safe_float(l_det.get("styleScore"))
                                    l_fin = (
                                        max(1, min(100, int(round(0.70 * l_eff_s + 0.30 * float(l_st_s)))))
                                        if l_st_s is not None
                                        else l_eff_s
                                    )
                                    lg["efficiencyScore"] = l_fin
                                    lg["scoreConfidence"] = "medium"
                                    lg["scoreMode"] = "hybrid" if l_st_s is not None else "efficiency"
                                    l_det["score"] = l_fin
                                    l_det["efficiencyScore"] = l_eff_s
                                    l_det["confidence"] = "medium"
                                    l_det["confidenceReason"] = "merged_parent_context"
                                    l_det["scoreMode"] = lg["scoreMode"]
                        else:
                            final_s = None
                            s_mode = "none"

                        price_kwh = self._get_effective_price_per_kwh(t)
                        what_if = self._simulate_speed_cap_what_if(
                            [lg for lg in legs if isinstance(lg, dict)],
                            cap_kmh=120.0,
                            winter_penalty_pct=wt_pct,
                            v_cap=v_cap,
                            is_long_trip=True,
                            has_dc_stop=any_dc_stop,
                            total_trip_km=tot_km_valid,
                            price_per_kwh=price_kwh,
                        )
                        leg_max_spds = [_safe_float(lg.get("maxSpeedKmh")) for lg in legs if isinstance(lg, dict) and _safe_float(lg.get("maxSpeedKmh")) is not None]
                        suggestions = self._build_trip_suggestions(
                            what_if,
                            final_score=final_s,
                            km=tot_km_valid,
                            kwh=tot_ist_kwh,
                            price_per_kwh=price_kwh,
                            driving_metrics=None,
                            v_cap=v_cap,
                            actual_adj_cons=round((tot_ist_kwh / tot_km_valid) * 100.0, 1),
                            expected_cons=round((tot_soll_kwh / tot_km_valid) * 100.0, 1),
                            max_speed_kmh=max(leg_max_spds) if leg_max_spds else _safe_float(t.get("maxSpeedKmh")),
                            has_temp=any(_safe_float(lg.get("ambientTempC")) is not None for lg in legs if isinstance(lg, dict)),
                        )

                        # Weighted average weather factors across legs
                        w_tf = sum(float((lg.get("scoreDetails") or {}).get("tempFactor") or 1.0) * float(lg.get("km") or 0.0) for lg in legs if isinstance(lg, dict)) / max(0.1, tot_km_valid)
                        w_wf = sum(float((lg.get("scoreDetails") or {}).get("windFactor") or 1.0) * float(lg.get("km") or 0.0) for lg in legs if isinstance(lg, dict)) / max(0.1, tot_km_valid)
                        w_pf = sum(float((lg.get("scoreDetails") or {}).get("precipFactor") or 1.0) * float(lg.get("km") or 0.0) for lg in legs if isinstance(lg, dict)) / max(0.1, tot_km_valid)
                        w_tire = sum(float((lg.get("scoreDetails") or {}).get("tireFactor") or 1.0) * float(lg.get("km") or 0.0) for lg in legs if isinstance(lg, dict)) / max(0.1, tot_km_valid)

                        t["efficiencyScore"] = final_s
                        t["scoreConfidence"] = conf
                        t["scoreMode"] = s_mode
                        t["scoreExpectedCons"] = round((tot_soll_kwh / tot_km_valid) * 100.0, 1)
                        t["scoreRatio"] = round(r_tot, 4)
                        t["scoreRatioNoTire"] = round(r_tot_nt, 4)
                        t["scoreDetails"] = {
                            "score": final_s,
                            "efficiencyScore": eff_s,
                            "styleScore": st_s,
                            "scoreMode": s_mode,
                            "confidence": conf,
                            "confidenceReason": conf_reason,
                            "socUncertaintyKwh100": soc_unc,
                            "hasNativeDecimals": has_native_dec,
                            "expectedCons": t["scoreExpectedCons"],
                            "actualAdjCons": round((tot_ist_kwh / tot_km_valid) * 100.0, 1),
                            "ratio": t["scoreRatio"],
                            "tempFactor": round(w_tf, 3),
                            "windFactor": round(w_wf, 3),
                            "precipFactor": round(w_pf, 3),
                            "precipType": str(t.get("precipType") or "dry"),
                            "tireFactor": round(w_tire, 3),
                            "headwindKmh": _safe_float(t.get("headwindKmh")),
                            "windSpeedKmh": _safe_float(t.get("windSpeedKmh")),
                            "vOptKmh": v_opt,
                            "vCapKmh": v_cap,
                            "legCount": len(legs),
                            "whatIf": what_if,
                            "suggestions": suggestions,
                        }
                    else:
                        t["efficiencyScore"] = None
                        t["scoreConfidence"] = "low"
                        t["scoreMode"] = "none"
                        t["scoreDetails"] = {
                            "score": None,
                            "confidence": "low",
                            "confidenceReason": "implausible_cons",
                            "socUncertaintyKwh100": soc_unc,
                            "hasNativeDecimals": has_native_dec,
                            "legCount": len(legs),
                            "suggestions": [],
                        }
                else:
                    res = self._score_single_trip_or_leg(
                        t,
                        apply_cold_start=True,
                        pre_dc_stop=False,
                        winter_penalty_pct=wt_pct,
                        v_cap=v_cap,
                        v_opt=v_opt,
                    )
                    t["efficiencyScore"] = res["score"]
                    t["scoreConfidence"] = res["confidence"]
                    t["scoreMode"] = res["scoreMode"]
                    t["scoreExpectedCons"] = res["expectedCons"]
                    t["scoreRatio"] = res["ratio"]
                    t["scoreRatioNoTire"] = res["ratioNoTire"]
                    t["scoreDetails"] = res

            if _pass == 0 and self.winter_tire_auto_calibrate:
                wt_info = self._compute_winter_tire_analysis()
                if abs(float(wt_info["effective_pct"]) - wt_pct) >= 0.05:
                    wt_pct = float(wt_info["effective_pct"])
                    continue
            break

    @staticmethod
    def _trip_block_soc_endpoints(trip: dict[str, Any]) -> tuple[float | None, float | None]:
        """Return best raw/repaired start & end SoC (%) for discharge-block energy accounting."""
        return trip_block_soc_endpoints(trip)

    def _trips_are_discharge_contiguous(self, prev_t: dict[str, Any], cur_t: dict[str, Any]) -> bool:
        """Check whether two chronological trips belong to the same uninterrupted discharge block (no charge/unlogged drive)."""
        return trips_are_discharge_contiguous(prev_t, cur_t)

    def _compute_period_efficiency_score(
        self,
        days: int | None = 30,
        *,
        start_date: str | None = None,
        end_date: str | None = None,
        date_prefix: str | None = None,
        elapsed_days: float | None = None,
    ) -> dict[str, Any]:
        """Compute transparent period score combining reliable single trips with Discharge-Block Aggregation for short trips."""
        baseline_override: float | None = None
        if not bool(date_prefix or start_date or end_date) and days is None:
            s_cfg = self.storage.settings or {}
            b_km = float(s_cfg.get("cons_baseline_km") or 0.0)
            b_cons = float(s_cfg.get("cons_baseline_kwh_100") or 0.0)
            if b_km > 0.0 and 6.0 <= b_cons <= 55.0:
                baseline_override = self.compute_avg_consumption_kwh_per_100km(fallback=b_cons)

        return compute_period_efficiency_score(
            self.storage.trips,
            self.storage.charges,
            self.storage.climate_sessions,
            battery_capacity_kwh=float(self.battery_capacity_kwh or 77.0),
            ref_urban=self.ref_urban_kwh_100,
            ref_rural=self.ref_rural_kwh_100,
            ref_motorway=self.ref_motorway_kwh_100,
            days=days,
            start_date=start_date,
            end_date=end_date,
            date_prefix=date_prefix,
            elapsed_days=elapsed_days,
            now_ts_ms=int(dt_util.now().timestamp() * 1000),
            baseline_override_cons=baseline_override,
        )

    @staticmethod
    def _build_period_comparison(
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
        """Build Option-A comparison payload: Score trend + separate km/day mobility delta (rewarding less driving)."""
        return build_period_comparison(
            cur_p,
            prev_p,
            prev_label_de=prev_label_de,
            prev_label_en=prev_label_en,
            avg_cons_ref=avg_cons_ref,
            price_per_kwh=price_per_kwh,
            prefix_de=prefix_de,
            prefix_en=prefix_en,
        )

    def _build_efficiency_summary_payload(self) -> dict[str, Any]:
        v_opt, v_cap = self._compute_optimal_cruise_speed()
        now_local = dt_util.now()
        today_date = now_local.date()
        today_iso = today_date.strftime("%Y-%m-%d")
        cur_ym = today_date.strftime("%Y-%m")
        cur_year = today_date.year

        # Earliest recorded trip date so first-ever startup month/year normalizes km/day fairly
        trip_dates = sorted(
            str(t.get("date") or "")[:10]
            for t in self.storage.trips
            if len(str(t.get("date") or "")) >= 10
        )
        first_trip_iso = trip_dates[0] if trip_dates else today_iso
        try:
            first_trip_date = datetime.strptime(first_trip_iso, "%Y-%m-%d").date()
        except Exception:
            first_trip_date = today_date

        all_days = max(1.0, float((today_date - first_trip_date).days + 1))
        avg_cons_ref = self.compute_avg_consumption_kwh_per_100km(fallback=18.5)
        eff_price = self._get_effective_price_per_kwh()

        # 1. Navigable 7-day rolling windows (offset 0 = last 7 days, 1 = prev 7 days, ..., up to 52 weeks)
        total_weeks_avail = max(1, min(52, int((today_date - first_trip_date).days // 7) + 1))
        raw_weeks: list[dict[str, Any]] = []
        for w_idx in range(total_weeks_avail + 1):
            w_end_d = today_date - timedelta(days=w_idx * 7)
            w_start_d = w_end_d - timedelta(days=6)
            w_start_iso = w_start_d.strftime("%Y-%m-%d")
            w_end_iso = w_end_d.strftime("%Y-%m-%d")
            eff_w_start = max(w_start_d, first_trip_date) if w_start_d < first_trip_date <= w_end_d else w_start_d
            w_days = max(1.0, float((w_end_d - eff_w_start).days + 1)) if w_end_d >= first_trip_date else 7.0
            wp = self._compute_period_efficiency_score(
                None,
                start_date=w_start_iso,
                end_date=w_end_iso,
                elapsed_days=w_days,
            )
            wp["offset"] = w_idx
            wp["start_date"] = w_start_iso
            wp["end_date"] = w_end_iso
            raw_weeks.append(wp)

        weeks_7d: list[dict[str, Any]] = []
        for w_idx in range(total_weeks_avail):
            cur_wp = raw_weeks[w_idx]
            prev_wp = raw_weeks[w_idx + 1] if (w_idx + 1) < len(raw_weeks) else None
            if prev_wp and prev_wp.get("total_trips", 0) > 0:
                cur_wp["comparison"] = self._build_period_comparison(
                    cur_wp, prev_wp,
                    prev_label_de="Vorwoche", prev_label_en="prev. week",
                    avg_cons_ref=avg_cons_ref, price_per_kwh=eff_price,
                )
            else:
                cur_wp["comparison"] = None
            weeks_7d.append(cur_wp)
        p7 = weeks_7d[0]

        # 2. Rolling 30 days & All-Time (All-Time shows recent 30d vs All-Time trend)
        eff_30d_days = min(30.0, all_days)
        p30 = self._compute_period_efficiency_score(30, elapsed_days=eff_30d_days)
        p_all = self._compute_period_efficiency_score(None, elapsed_days=all_days)
        if all_days >= 35.0:
            p_all["comparison"] = self._build_period_comparison(
                p30, p_all,
                prev_label_de="Gesamt", prev_label_en="All time",
                avg_cons_ref=avg_cons_ref, price_per_kwh=eff_price,
                prefix_de="30 Tage: ", prefix_en="30d: ",
            )
        else:
            p_all["comparison"] = None

        # 3. Monthly map (all months with trips + current month) with comparison vs previous calendar month
        months_short_de = ("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez")
        months_short_en = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        avail_months = sorted({d[:7] for d in trip_dates} | {cur_ym})
        by_month: dict[str, dict[str, Any]] = {}
        for ym in avail_months:
            try:
                yy, mm = int(ym[:4]), int(ym[5:7])
                last_dom = calendar.monthrange(yy, mm)[1]
                m_start = datetime(yy, mm, 1).date()
                m_end = today_date if ym == cur_ym else datetime(yy, mm, last_dom).date()
                eff_start = max(m_start, first_trip_date) if m_start < first_trip_date <= m_end else m_start
                m_days = max(1.0, float((m_end - eff_start).days + 1))
            except Exception:
                m_days = 30.0
            by_month[ym] = self._compute_period_efficiency_score(None, date_prefix=ym, elapsed_days=m_days)

        for ym, cur_mp in by_month.items():
            try:
                yy, mm = int(ym[:4]), int(ym[5:7])
                py, pm = (yy - 1, 12) if mm == 1 else (yy, mm - 1)
                prev_ym = f"{py:04d}-{pm:02d}"
                prev_mp = by_month.get(prev_ym)
                if prev_mp and prev_mp.get("total_trips", 0) > 0:
                    lbl_de = f"{months_short_de[pm - 1]} {str(py)[-2:]}"
                    lbl_en = f"{months_short_en[pm - 1]} {str(py)[-2:]}"
                    cur_mp["comparison"] = self._build_period_comparison(
                        cur_mp, prev_mp,
                        prev_label_de=lbl_de, prev_label_en=lbl_en,
                        avg_cons_ref=avg_cons_ref, price_per_kwh=eff_price,
                    )
                else:
                    cur_mp["comparison"] = None
            except Exception:
                cur_mp["comparison"] = None

        # 4. Yearly map (all years with trips + current year) with comparison vs previous calendar year
        avail_years = sorted({d[:4] for d in trip_dates} | {str(cur_year)})
        by_year: dict[str, dict[str, Any]] = {}
        for ys in avail_years:
            try:
                yy = int(ys)
                y_start = datetime(yy, 1, 1).date()
                y_end = today_date if yy == cur_year else datetime(yy, 12, 31).date()
                eff_start = max(y_start, first_trip_date) if y_start < first_trip_date <= y_end else y_start
                y_days = max(1.0, float((y_end - eff_start).days + 1))
            except Exception:
                y_days = 365.0
            by_year[ys] = self._compute_period_efficiency_score(None, date_prefix=ys, elapsed_days=y_days)

        for ys, cur_yp in by_year.items():
            try:
                prev_ys = str(int(ys) - 1)
                prev_yp = by_year.get(prev_ys)
                if prev_yp and prev_yp.get("total_trips", 0) > 0:
                    cur_yp["comparison"] = self._build_period_comparison(
                        cur_yp, prev_yp,
                        prev_label_de=prev_ys, prev_label_en=prev_ys,
                        avg_cons_ref=avg_cons_ref, price_per_kwh=eff_price,
                    )
                else:
                    cur_yp["comparison"] = None
            except Exception:
                cur_yp["comparison"] = None

        wt = self._compute_winter_tire_analysis()
        last_scored = next(
            (t for t in self.storage.trips if t.get("efficiencyScore") is not None),
            None,
        )
        return {
            "score_30d": p30["score"],
            "score_all": p_all["score"],
            "period_7d": p7,
            "weeks_7d": weeks_7d,
            "period_30d": p30,
            "period_all": p_all,
            "by_month": by_month,
            "by_year": by_year,
            "last_trip_score": last_scored.get("efficiencyScore") if last_scored else None,
            "last_trip_confidence": last_scored.get("scoreConfidence") if last_scored else None,
            "v_opt_kmh": v_opt,
            "v_cap_kmh": v_cap,
            "dc_avg_10_80_kw": self._get_effective_dc_avg_10_80_kw(),
            "profile_id": self.vehicle_profile_id,
            "profile_label": self._vehicle_profile["label"] if self._vehicle_profile else "",
            "has_heat_pump": self.vehicle_has_heat_pump,
            "ref_urban": self.ref_urban_kwh_100,
            "ref_rural": self.ref_rural_kwh_100,
            "ref_motorway_130": self.ref_motorway_kwh_100,
            "winter_tires": wt,
            "weather_backfill_running": bool(self._weather_backfill_running),
            "weather_missing_count": self._count_trips_missing_weather(),
        }

    def get_efficiency_score_attributes(self) -> dict[str, Any]:
        eff = self._build_efficiency_summary_payload()
        wt = eff["winter_tires"]
        return {
            "score_30d": eff["score_30d"],
            "score_all_time": eff["score_all"],
            "last_trip_score": eff["last_trip_score"],
            "last_trip_confidence": eff["last_trip_confidence"],
            "optimal_cruise_kmh": eff["v_opt_kmh"],
            "motorway_cap_kmh": eff["v_cap_kmh"],
            "profile": eff["profile_label"] or eff["profile_id"],
            "winter_tires_active": wt["active"],
            "winter_tires_fixed_pct": wt["fixed_pct"],
            "winter_tires_effective_pct": wt["effective_pct"],
            "winter_tires_measured_pct": wt["measured_pct"],
            "winter_tires_status": wt["status"],
            "weather_missing_trips": eff["weather_missing_count"],
            "short_trip_blocks_30d": eff["period_30d"].get("block_count", 0),
            "short_trip_block_trips_30d": eff["period_30d"].get("block_short_trips", 0),
            "short_trip_block_km_30d": eff["period_30d"].get("block_short_km", 0.0),
        }

    async def async_set_winter_tires(
        self,
        enabled: bool,
        since_date: str | None = None,
        until_date: str | None = None,
    ) -> dict[str, Any]:
        """Toggle winter tires (optionally retroactively from since_date [to until_date]) and recompute scores."""
        cur = bool(self.storage.settings.get("winter_tires", False))
        new_val = bool(enabled)
        clean_since = str(since_date or "").strip()[:10]
        clean_until = str(until_date or "").strip()[:10]
        if clean_since and not re.match(r"^\d{4}-\d{2}-\d{2}$", clean_since):
            clean_since = ""
        if clean_until and not re.match(r"^\d{4}-\d{2}-\d{2}$", clean_until):
            clean_until = ""
        if clean_since and clean_until and clean_until < clean_since:
            clean_since, clean_until = clean_until, clean_since

        updated_trips = 0
        now = dt_util.now()
        today_iso = now.strftime("%Y-%m-%d")

        if clean_since:
            for t in self.storage.trips:
                legs = t.get("legs")
                if isinstance(legs, list) and len(legs) >= 2:
                    leg_changed = False
                    for lg in legs:
                        if not isinstance(lg, dict):
                            continue
                        lg_d = str(lg.get("date") or t.get("date") or "")[:10]
                        if lg_d and lg_d >= clean_since and (not clean_until or lg_d <= clean_until):
                            if bool(lg.get("winterTires")) != new_val:
                                lg["winterTires"] = new_val
                                leg_changed = True
                    if leg_changed:
                        t["winterTires"] = any(bool(lg.get("winterTires")) for lg in legs if isinstance(lg, dict))
                        updated_trips += 1
                else:
                    t_d = str(t.get("date") or "")[:10]
                    if t_d and t_d >= clean_since and (not clean_until or t_d <= clean_until):
                        if bool(t.get("winterTires")) != new_val:
                            t["winterTires"] = new_val
                            updated_trips += 1

            if not clean_until or clean_until >= today_iso:
                self.storage.settings["winter_tires"] = new_val

            try:
                swap_dt = datetime.strptime(clean_since, "%Y-%m-%d").replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
            except Exception:
                swap_dt = now
            log = self.storage.settings.setdefault("tire_change_log", [])
            if not isinstance(log, list):
                log = []
                self.storage.settings["tire_change_log"] = log
            log[:] = [ev for ev in log if not (isinstance(ev, dict) and str(ev.get("date") or "") == clean_since)]
            log.append(
                {
                    "ts": int(swap_dt.timestamp()),
                    "date": clean_since,
                    "odo_km": round(float(self.get_odometer_km() or 0.0), 1),
                    "enabled": new_val,
                    "retroactive": True,
                }
            )
            log.sort(key=lambda ev: float(ev.get("ts") or 0.0) if isinstance(ev, dict) else 0.0)
            if len(log) > 30:
                self.storage.settings["tire_change_log"] = log[-30:]
        else:
            self.storage.settings["winter_tires"] = new_val
            if cur != new_val:
                log = self.storage.settings.setdefault("tire_change_log", [])
                if not isinstance(log, list):
                    log = []
                    self.storage.settings["tire_change_log"] = log
                log.append(
                    {
                        "ts": int(now.timestamp()),
                        "date": today_iso,
                        "odo_km": round(float(self.get_odometer_km() or 0.0), 1),
                        "enabled": new_val,
                    }
                )
                if len(log) > 30:
                    self.storage.settings["tire_change_log"] = log[-30:]

        self._recompute_all_efficiency_scores()
        await self.storage.async_save()
        self.notify_listeners()
        return {
            "winter_tires": bool(self.storage.settings.get("winter_tires", False)),
            "updated_trips": updated_trips,
            "since_date": clean_since,
            "until_date": clean_until,
        }

    def compute_stats(self) -> dict[str, Any]:
        charges = self.storage.charges

        avg_cons, avg_cons_estimated = self.compute_avg_consumption_with_meta()

        total_kwh = sum(float(c.get("kwh", 0)) for c in charges)
        total_cost = sum(float(c.get("cost", 0)) for c in charges)
        price_estimated = total_kwh <= 0.0
        avg_price = (total_cost / total_kwh) if total_kwh > 0 else self.avg_price_per_kwh
        cost_100 = avg_cons * avg_price

        now_ym = dt_util.now().strftime("%Y-%m")
        month_cost = sum(float(c.get("cost", 0)) for c in charges if str(c.get("date", "")).startswith(now_ym))
        month_cost += self.compute_active_monthly_abo_cost(now_ym)

        sub_soc_val = self.get_sub_soc()
        soc = sub_soc_val if sub_soc_val is not None else (self.get_sensor_float(SENSOR_SOC) or 0.0)
        live_kw = self.get_charge_power_kw()
        last_kw = float(self.storage.settings.get("last_charge_kw") or 0.0)
        charge_kw_estimated = not (live_kw > 0.5 or last_kw > 0.5)
        ref_kw = max(1.0, live_kw if live_kw > 0.5 else (last_kw or 11.0))

        if live_kw >= 24.0:
            time_to_80 = round(self._estimate_dc_tapering_minutes(soc, 80.0, live_kw))
            time_to_100 = round(self._estimate_dc_tapering_minutes(soc, 100.0, live_kw))
        else:
            time_to_80 = round(max(0.0, (80.0 - soc) / 100.0 * self.battery_capacity_kwh) / ref_kw * 60.0)
            time_to_100 = round(max(0.0, (100.0 - soc) / 100.0 * self.battery_capacity_kwh) / ref_kw * 60.0)

        if self.is_imperial_distance:
            disp_cons = round((100.0 / avg_cons) / KM_PER_MILE, 2) if avg_cons > 0 else 3.6
            disp_cost_100 = round(cost_100 * KM_PER_MILE, 2)
        else:
            disp_cons = round(avg_cons, 1)
            disp_cost_100 = round(cost_100, 2)

        v2x_kw = self.get_v2x_power_kw()
        v2x_min_soc = self.get_sensor_float(SENSOR_V2X_LIMIT)
        if v2x_min_soc is None:
            v2x_min_soc = float(self.storage.settings.get("camping_min_soc") or 20.0)
        avail_kwh = max(0.0, ((soc - v2x_min_soc) / 100.0) * self.battery_capacity_kwh)
        v2x_rem_min = int(round((avail_kwh / v2x_kw) * 60.0)) if (self.is_v2x_discharging() and v2x_kw > 0.05) else 0
        v2x_total_kwh = sum(float(s.get("kwh") or 0.0) for s in self.storage.v2x_sessions)
        grid_p = self.get_home_tariff_price() if self.has_home_tariff_config else None
        ref_grid_p = grid_p if (grid_p is not None and grid_p > 0) else 0.32
        stored_v2x_sav = sum(
            float(s.get("savings"))
            for s in self.storage.v2x_sessions
            if _safe_float(s.get("savings")) is not None
        )
        v2x_savings = round(
            stored_v2x_sav if stored_v2x_sav > 0 else v2x_total_kwh * max(0.0, ref_grid_p - avg_price),
            2,
        )

        sub_odo_km = self.get_sub_odometer_km()
        disp_sub_odo = (
            round(sub_odo_km / KM_PER_MILE, 2)
            if (sub_odo_km is not None and self.is_imperial_distance)
            else (round(sub_odo_km, 2) if sub_odo_km is not None else None)
        )

        ice_summary = self._compute_ice_comparison_summary()
        score_30 = self._compute_period_efficiency_score(30)["score"]

        return {
            "avg_consumption": disp_cons,
            "avg_consumption_estimated": avg_cons_estimated,
            "cost_per_100km": disp_cost_100,
            "charge_kw_estimated": charge_kw_estimated,
            "price_estimated": price_estimated,
            "monthly_cost": round(month_cost, 2),
            "time_to_80": int(time_to_80),
            "time_to_100": int(time_to_100),
            "charge_power": round(live_kw, 1),
            "sub_soc": round(sub_soc_val, 1) if sub_soc_val is not None else None,
            "sub_odometer": disp_sub_odo,
            "home_tariff_price": self.get_home_tariff_price(),
            "battery_cycles": self.compute_battery_cycles(),
            "v2x_power_kw": round(v2x_kw, 2),
            "v2x_energy_kwh": round(v2x_total_kwh, 2),
            "v2x_remaining_minutes": v2x_rem_min,
            "v2x_savings": v2x_savings,
            "fuel_saved": (
                ice_summary["total_gallons_saved"]
                if (self.is_imperial_distance and self.currency_code != "GBP")
                else ice_summary["total_liters_saved"]
            ),
            "fuel_cost_savings": ice_summary["total_savings"],
            "co2_saved": ice_summary["total_co2_saved_kg"],
            "efficiency_score": (
                score_30
                if score_30 is not None
                else self._compute_period_efficiency_score(None)["score"]
            ),
        }
