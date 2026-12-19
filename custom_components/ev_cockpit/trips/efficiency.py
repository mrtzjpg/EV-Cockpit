"""Trip physics, efficiency scoring, winter tire analysis, and seasonal weather learning mixin."""
from __future__ import annotations

import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    DEFAULT_AVG_PRICE,
    DEFAULT_VEHICLE_WEIGHT_KG,
    DEFAULT_DC_BASE_AVG_KW,
    SENSOR_SOC,
)
from ..logic.cost_ledger import (
    resolve_effective_price_per_kwh,
)
from ..logic.trip_math import (
    cold_start_overhead_kwh_100,
    sigmoid_efficiency_score,
)
from ..logic.trip_scoring import (
    build_trip_suggestions,
    compute_effective_dc_avg_10_80_kw,
    compute_optimal_cruise_speed,
    estimate_aux_power_watts,
    fit_segment_physics_params,
    infer_trip_motorway_speed,
    interp_learned_temp_factor,
    score_single_trip_or_leg,
    simulate_speed_cap_what_if,
    speed_curve_cons_at_v,
    temp_efficiency_factor,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class TripEfficiencyMixin:
    """Trip physics, efficiency scoring, winter tire analysis, and seasonal weather learning mixin."""

    def _get_effective_dc_avg_10_80_kw(self) -> float:
        """Return effective 10-80% DC average charging power (learned history -> catalog profile -> config)."""
        p_kw = self._vehicle_profile.get("dc_avg_10_80_kw") if self._vehicle_profile else None
        return compute_effective_dc_avg_10_80_kw(
            self.storage.charges,
            vehicle_dc_avg_kw=p_kw,
            default_dc_avg_kw=float(self.dc_base_avg_kw or DEFAULT_DC_BASE_AVG_KW),
        )

    def _speed_curve_cons_at_v(self, v_kmh: float) -> float:
        """Physics consumption curve c(v) anchored to rural (75 km/h), motorway (130 km/h), and quadratic aero drag above 130 km/h."""
        return speed_curve_cons_at_v(v_kmh, self.ref_rural_kwh_100, self.ref_motorway_kwh_100)

    def _compute_optimal_cruise_speed(self) -> tuple[int, int]:
        """Compute vehicle's time-optimal motorway cruise speed v_opt and penalty-free cap v_cap = max(130, v_opt)."""
        return compute_optimal_cruise_speed(
            self.ref_rural_kwh_100,
            self.ref_motorway_kwh_100,
            float(self.battery_capacity_kwh or 77.0),
            self._get_effective_dc_avg_10_80_kw(),
        )

    def _interp_learned_temp_factor(self, temp_c: float, buckets: dict[str, Any]) -> float:
        return interp_learned_temp_factor(temp_c, buckets, has_heat_pump=self.vehicle_has_heat_pump)

    def _temp_efficiency_factor(self, temp_c: float | None, *, use_learned: bool = True) -> float:
        return temp_efficiency_factor(
            temp_c,
            has_heat_pump=self.vehicle_has_heat_pump,
            learned_weather_profile=self._learned_weather_profile,
            use_learned=use_learned,
        )

    @staticmethod
    def _cold_start_overhead_kwh_100(km: float, temp_c: float | None) -> float:
        return cold_start_overhead_kwh_100(km, temp_c)

    @staticmethod
    def _sigmoid_efficiency_score(ratio: float, k: float = 5.5, anchor_score: float = 75.0) -> int:
        return sigmoid_efficiency_score(ratio, k=k, anchor_score=anchor_score)

    def _infer_trip_motorway_speed(self, trip: dict[str, Any], mw_share: float) -> float:
        """Determine motorway cruise speed (km/h) from phone kinematics, profile segments, or trip avg speed."""
        return infer_trip_motorway_speed(trip, mw_share)

    def _get_effective_price_per_kwh(self, trip: dict[str, Any] | None = None) -> float:
        """Return best electricity price per kWh for savings calculations (trip battery ledger -> charges avg -> config)."""
        return resolve_effective_price_per_kwh(
            self.storage.charges,
            trip=trip,
            current_battery_price=self._current_battery_price_eur_kwh,
            fallback_price=self.avg_price_per_kwh or DEFAULT_AVG_PRICE,
        )

    def _fit_segment_physics_params(self) -> tuple[float, float]:
        """Fit rolling resistance force F_roll_20 (N) and aero factor k_aero_20 (N/(m/s)^2) from vehicle 20 C refs."""
        return fit_segment_physics_params(self.ref_rural_kwh_100, self.ref_motorway_kwh_100)

    def _estimate_aux_power_watts(self, temp_c: float | None) -> float:
        """Estimate cabin HVAC + onboard electronics auxiliary draw (W) for segment duration physics."""
        return estimate_aux_power_watts(temp_c, has_heat_pump=self.vehicle_has_heat_pump)

    def _simulate_speed_cap_what_if(
        self,
        items: list[dict[str, Any]],
        *,
        cap_kmh: float = 120.0,
        winter_penalty_pct: float | None = None,
        v_cap: int = 130,
        is_long_trip: bool = False,
        has_dc_stop: bool = False,
        total_trip_km: float | None = None,
        price_per_kwh: float | None = None,
    ) -> dict[str, Any] | None:
        """Segment-by-segment what-if simulation: ONLY segments > cap_kmh are slowed to cap_kmh."""
        eff_price = (
            float(price_per_kwh)
            if (price_per_kwh is not None and price_per_kwh > 0.0)
            else self._get_effective_price_per_kwh(items[0] if items else None)
        )
        eff_wt = float(self.winter_tire_penalty_pct if winter_penalty_pct is None else winter_penalty_pct)
        return simulate_speed_cap_what_if(
            items,
            ref_rural=self.ref_rural_kwh_100,
            ref_motorway=self.ref_motorway_kwh_100,
            vehicle_weight_kg=float(self.vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG),
            has_heat_pump=self.vehicle_has_heat_pump,
            winter_tire_penalty_pct=eff_wt,
            dc_avg_10_80_kw=self._get_effective_dc_avg_10_80_kw(),
            price_per_kwh=eff_price,
            cap_kmh=cap_kmh,
            v_cap=v_cap,
            is_long_trip=is_long_trip,
            has_dc_stop=has_dc_stop,
            total_trip_km=total_trip_km,
        )

    def _build_trip_suggestions(
        self,
        what_if: dict[str, Any] | None,
        *,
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
    ) -> list[dict[str, Any]]:
        """Build actionable, quantified improvement tips & what-if insights (kWh, cost & travel-time impact)."""
        return build_trip_suggestions(
            what_if,
            currency_symbol=self.currency_symbol,
            final_score=final_score,
            km=km,
            kwh=kwh,
            price_per_kwh=price_per_kwh,
            driving_metrics=driving_metrics,
            v_cap=v_cap,
            actual_adj_cons=actual_adj_cons,
            expected_cons=expected_cons,
            max_speed_kmh=max_speed_kmh,
            has_temp=has_temp,
            is_imperial=self.is_imperial_distance,
        )

    def _score_single_trip_or_leg(
        self,
        trip: dict[str, Any],
        *,
        apply_cold_start: bool = True,
        pre_dc_stop: bool = False,
        winter_penalty_pct: float | None = None,
        v_cap: int | None = None,
        v_opt: int | None = None,
    ) -> dict[str, Any]:
        """Compute fair, cross-brand 1-100 efficiency score incl. temp, wind, rain/snow, traffic-light quality & what-if tips."""
        eff_wt = float(self.winter_tire_penalty_pct if winter_penalty_pct is None else winter_penalty_pct)
        return score_single_trip_or_leg(
            trip,
            battery_capacity_kwh=float(self.battery_capacity_kwh or 77.0),
            vehicle_weight_kg=float(self.vehicle_weight_kg or DEFAULT_VEHICLE_WEIGHT_KG),
            has_heat_pump=self.vehicle_has_heat_pump,
            ref_urban=self.ref_urban_kwh_100,
            ref_rural=self.ref_rural_kwh_100,
            ref_motorway=self.ref_motorway_kwh_100,
            score_calibration_factor=float(self.score_calibration_factor),
            winter_tire_penalty_pct=eff_wt,
            dc_avg_10_80_kw=self._get_effective_dc_avg_10_80_kw(),
            price_per_kwh=self._get_effective_price_per_kwh(trip),
            currency_symbol=self.currency_symbol,
            has_native_decimals=bool(self.storage.settings.get("sub_soc_has_native_decimals")),
            learned_weather_profile=self._learned_weather_profile,
            apply_cold_start=apply_cold_start,
            pre_dc_stop=pre_dc_stop,
            v_cap=v_cap,
            v_opt=v_opt,
            compute_wind_components=self._compute_trip_wind_components,
            is_imperial=self.is_imperial_distance,
        )

    def _compute_winter_tire_analysis(self) -> dict[str, Any]:
        """Compare temp-, wind-, rain-, elevation- & road-mix-adjusted consumption before vs. after tire swap."""
        fixed_pct = round(float(self.winter_tire_penalty_pct), 1)
        is_winter_now = bool(self.storage.settings.get("winter_tires", False))
        log = self.storage.settings.get("tire_change_log")
        if not isinstance(log, list):
            log = []

        samples: list[dict[str, Any]] = []
        for t in self.storage.trips:
            items = t.get("legs") if (isinstance(t.get("legs"), list) and len(t["legs"]) >= 2) else [t]
            for it in items:
                if not isinstance(it, dict):
                    continue
                km = float(it.get("km") or 0.0)
                r_nt = _safe_float(it.get("scoreRatioNoTire"))
                ts_ms = int(it.get("ts") or t.get("ts") or 0)
                if km >= 4.0 and r_nt is not None and 0.55 <= r_nt <= 1.70 and ts_ms > 0:
                    samples.append(
                        {
                            "ts": ts_ms / 1000.0,
                            "km": km,
                            "ratio_nt": r_nt,
                            "winter": bool(it.get("winterTires")),
                        }
                    )

        min_km_req = 150.0
        before_km = 0.0
        after_km = 0.0
        win_num = 0.0
        win_den = 0.0
        sum_num = 0.0
        sum_den = 0.0
        last_swap_date = ""
        comparison_scope = "all"

        if log:
            last_ev = log[-1] if isinstance(log[-1], dict) else {}
            swap_ts = float(last_ev.get("ts") or 0.0)
            last_swap_date = str(last_ev.get("date") or "")
            if swap_ts > 0.0:
                win_s = 45.0 * 86400.0
                for sp in samples:
                    dt = sp["ts"] - swap_ts
                    if -win_s <= dt < 0.0:
                        before_km += sp["km"]
                    elif 0.0 <= dt <= win_s:
                        after_km += sp["km"]
                    if -win_s <= dt <= win_s:
                        if sp["winter"]:
                            win_num += sp["ratio_nt"] * sp["km"]
                            win_den += sp["km"]
                        else:
                            sum_num += sp["ratio_nt"] * sp["km"]
                            sum_den += sp["km"]
                comparison_scope = "last_swap_45d"

        if win_den < min_km_req or sum_den < min_km_req:
            all_w_num = sum(s["ratio_nt"] * s["km"] for s in samples if s["winter"])
            all_w_den = sum(s["km"] for s in samples if s["winter"])
            all_s_num = sum(s["ratio_nt"] * s["km"] for s in samples if not s["winter"])
            all_s_den = sum(s["km"] for s in samples if not s["winter"])
            if all_w_den >= min_km_req and all_s_den >= min_km_req:
                win_num, win_den = all_w_num, all_w_den
                sum_num, sum_den = all_s_num, all_s_den
                comparison_scope = "seasonal_all"

        measured_pct: float | None = None
        recommended_pct = fixed_pct
        diff_pct: float | None = None
        status = "collecting"
        effective_pct = fixed_pct

        if win_den >= min_km_req and sum_den >= min_km_req:
            r_win = win_num / win_den
            r_sum = sum_num / sum_den
            if r_sum > 0.1:
                raw_delta = (r_win / r_sum - 1.0) * 100.0
                measured_pct = round(max(-5.0, min(25.0, raw_delta)), 1)
                km_pair = min(win_den, sum_den)
                weight = km_pair / (km_pair + 300.0)
                blended = (1.0 - weight) * fixed_pct + weight * max(0.0, min(16.0, measured_pct))
                recommended_pct = round(max(1.0, min(14.0, blended)), 1)
                diff_pct = round(measured_pct - fixed_pct, 1)
                if abs(diff_pct) <= 1.5:
                    status = "matches"
                elif diff_pct > 1.5:
                    status = "higher"
                else:
                    status = "lower"
                if self.winter_tire_auto_calibrate:
                    effective_pct = recommended_pct

        return {
            "active": is_winter_now,
            "fixed_pct": fixed_pct,
            "effective_pct": round(effective_pct, 1),
            "auto_calibrate": self.winter_tire_auto_calibrate,
            "measured_pct": measured_pct,
            "recommended_pct": recommended_pct,
            "diff_pct": diff_pct,
            "status": status,
            "scope": comparison_scope,
            "winter_km": round(win_den, 1),
            "summer_km": round(sum_den, 1),
            "before_km": round(before_km, 1),
            "after_km": round(after_km, 1),
            "min_km_required": int(min_km_req),
            "last_swap_date": last_swap_date,
        }

    def _compute_learned_weather_profile(self) -> dict[str, Any]:
        """Learn vehicle-specific temperature, wet-road, and seasonal consumption curves from trip history."""
        bucket_specs: tuple[tuple[str, float, float, float], ...] = (
            ("freezing", -4.0, -99.0, 0.0),
            ("cold", 4.0, 0.0, 8.0),
            ("cool", 12.0, 8.0, 16.0),
            ("mild", 20.0, 16.0, 24.0),
            ("hot", 29.0, 24.0, 99.0),
        )
        b_acc: dict[str, dict[str, float]] = {
            name: {"sum": 0.0, "cons_sum": 0.0, "km": 0.0, "trips": 0.0}
            for name, _, _, _ in bucket_specs
        }
        wet_acc = {"sum": 0.0, "km": 0.0, "trips": 0.0}
        dry_acc = {"sum": 0.0, "km": 0.0, "trips": 0.0}
        seasons: dict[str, dict[str, float]] = {
            k: {"kwh": 0.0, "km": 0.0, "trips": 0.0, "temp_sum": 0.0, "temp_km": 0.0}
            for k in ("summer", "transition", "winter")
        }

        now_local = dt_util.as_local(dt_util.now())
        prev_y, prev_m = (now_local.year - 1, 12) if now_local.month == 1 else (now_local.year, now_local.month - 1)
        prev_ym = f"{prev_y:04d}-{prev_m:02d}"
        prev_temp_sum = 0.0
        prev_temp_km = 0.0

        wt_pct = float(self.winter_tire_penalty_pct)
        v_cap = max(130, self._compute_optimal_cruise_speed()[1])

        for t in self.storage.trips:
            items = t.get("legs") if (isinstance(t.get("legs"), list) and len(t["legs"]) >= 2) else [t]
            for it in items:
                if not isinstance(it, dict):
                    continue
                km = float(it.get("km") or 0.0)
                if km < 2.0:
                    continue
                adj_c = _safe_float(it.get("elevAdjustedCons"))
                raw_c = _safe_float(it.get("consumption"))
                actual_cons = adj_c if (adj_c is not None and 6.0 <= adj_c <= 55.0) else raw_c
                if actual_cons is None or not (6.0 <= actual_cons <= 55.0):
                    continue

                d_str = str(it.get("date") or t.get("date") or "")
                temp_c = _safe_float(it.get("ambientTempC"))
                if len(d_str) >= 7:
                    mm = d_str[5:7]
                    s_key = "summer" if mm in ("06", "07", "08") else ("winter" if mm in ("12", "01", "02") else "transition")
                    seasons[s_key]["kwh"] += (actual_cons * km) / 100.0
                    seasons[s_key]["km"] += km
                    seasons[s_key]["trips"] += 1
                    if temp_c is not None:
                        seasons[s_key]["temp_sum"] += temp_c * km
                        seasons[s_key]["temp_km"] += km
                    if d_str.startswith(prev_ym) and temp_c is not None:
                        prev_temp_sum += temp_c * km
                        prev_temp_km += km

                if temp_c is None:
                    continue

                rc = it.get("roadClassBreakdown") if isinstance(it.get("roadClassBreakdown"), dict) else self._estimate_road_class_breakdown(it)
                u_km = max(0.0, float(rc.get("urban") or 0.0))
                r_km = max(0.0, float(rc.get("rural") or 0.0))
                m_km = max(0.0, float(rc.get("motorway") or 0.0))
                rc_tot = u_km + r_km + m_km
                w_u, w_r, w_m = (u_km / rc_tot, r_km / rc_tot, m_km / rc_tot) if rc_tot > 0.05 else (0.35, 0.45, 0.20)
                v_mw = self._infer_trip_motorway_speed(it, w_m)
                ref_mw = float(self.ref_motorway_kwh_100) if v_mw <= 130.0 else self._speed_curve_cons_at_v(min(float(v_cap), v_mw))
                e_mix = (w_u * self.ref_urban_kwh_100) + (w_r * self.ref_rural_kwh_100) + (w_m * ref_mw)

                hw_kmh = _safe_float(it.get("headwindKmh"))
                cw_kmh = _safe_float(it.get("crosswindKmh"))
                wspd_kmh = _safe_float(it.get("windSpeedKmh"))
                wdir_deg = _safe_float(it.get("windDirDeg"))
                if hw_kmh is None and wspd_kmh is not None and wdir_deg is not None:
                    hw_kmh, cw_kmh = self._compute_trip_wind_components(it.get("track"), wspd_kmh, wdir_deg, rc)
                v_rep = _safe_float(it.get("avgSpeedKmh")) or (w_u * 35.0 + w_r * 75.0 + w_m * min(130.0, v_mw))
                f_wind = self._wind_efficiency_factor(hw_kmh, cw_kmh, v_rep)
                f_tire = (1.0 + max(0.0, wt_pct) / 100.0) if bool(it.get("winterTires")) else 1.0
                cold_add = self._cold_start_overhead_kwh_100(km, temp_c)
                base_no_tp = (e_mix * f_wind * f_tire * self.score_calibration_factor) + cold_add
                if base_no_tp <= 1.0:
                    continue

                f_precip_prior, p_type = self._classify_precip_factor(it)
                f_temp_prior = self._temp_efficiency_factor(temp_c, use_learned=False)

                r_temp = actual_cons / (base_no_tp * f_precip_prior)
                if 0.55 <= r_temp <= 2.0:
                    b_key = "hot"
                    for name, _, lo_t, hi_t in bucket_specs:
                        if lo_t <= temp_c < hi_t or (name == "mild" and temp_c == 24.0):
                            b_key = name
                            break
                    b_acc[b_key]["sum"] += r_temp * km
                    b_acc[b_key]["cons_sum"] += actual_cons * km
                    b_acc[b_key]["km"] += km
                    b_acc[b_key]["trips"] += 1

                r_precip = actual_cons / (base_no_tp * f_temp_prior)
                if 0.60 <= r_precip <= 1.85:
                    if p_type in ("rain", "heavy_rain", "damp"):
                        wet_acc["sum"] += r_precip * km
                        wet_acc["km"] += km
                        wet_acc["trips"] += 1
                    elif p_type == "dry":
                        dry_acc["sum"] += r_precip * km
                        dry_acc["km"] += km
                        dry_acc["trips"] += 1

        mild_info = b_acc["mild"]
        mild_anchor = (
            max(0.75, min(1.30, mild_info["sum"] / mild_info["km"]))
            if (mild_info["trips"] >= 4 and mild_info["km"] >= 60.0)
            else 1.0
        )

        buckets_out: dict[str, dict[str, Any]] = {}
        for name, center, _, _ in bucket_specs:
            prior = self._temp_efficiency_factor(center, use_learned=False)
            cnt = int(b_acc[name]["trips"])
            b_km = b_acc[name]["km"]
            if name == "mild":
                w = min(0.85, b_km / (b_km + 220.0)) if (cnt >= 4 and b_km >= 60.0) else 0.0
                factor = 1.0
            elif cnt >= 4 and b_km >= 60.0:
                w = min(0.85, b_km / (b_km + 220.0))
                rel = (b_acc[name]["sum"] / b_km) / mild_anchor
                factor = round(max(0.82, min(1.55, w * rel + (1.0 - w) * prior)), 3)
            else:
                w = 0.0
                factor = prior
            avg_c = round(b_acc[name]["cons_sum"] / b_km, 1) if b_km >= 10.0 else None
            buckets_out[name] = {
                "center_c": center,
                "factor": factor,
                "prior": prior,
                "weight": round(w, 2),
                "km": round(b_km, 0),
                "trips": cnt,
                "avg_cons": avg_c,
            }

        dry_anchor = (
            max(0.75, dry_acc["sum"] / dry_acc["km"])
            if (dry_acc["trips"] >= 4 and dry_acc["km"] >= 60.0)
            else 1.0
        )
        if wet_acc["trips"] >= 4 and wet_acc["km"] >= 50.0:
            wet_w = min(0.80, wet_acc["km"] / (wet_acc["km"] + 180.0))
            wet_rel = (wet_acc["sum"] / wet_acc["km"]) / dry_anchor
            wet_factor = round(max(1.00, min(1.25, wet_w * wet_rel + (1.0 - wet_w) * 1.055)), 3)
        else:
            wet_w = 0.0
            wet_factor = 1.055

        tot_chg_kwh = sum(float(c.get("kwh") or 0.0) for c in self.storage.charges)
        tot_chg_cost = sum(float(c.get("cost") or 0.0) for c in self.storage.charges)
        eff_price = (tot_chg_cost / tot_chg_kwh) if tot_chg_kwh > 0 else float(self.avg_price_per_kwh or 0.35)
        cap = max(10.0, float(self.battery_capacity_kwh or 77.0))

        seasons_out: dict[str, dict[str, Any] | None] = {}
        for s_key in ("summer", "transition", "winter"):
            sd = seasons[s_key]
            if sd["km"] >= 5.0 and sd["kwh"] > 0:
                s_cons = round((sd["kwh"] / sd["km"]) * 100.0, 1)
                seasons_out[s_key] = {
                    "avg_cons": s_cons,
                    "km": round(sd["km"], 0),
                    "trips": int(sd["trips"]),
                    "avg_temp_c": round(sd["temp_sum"] / sd["temp_km"], 1) if sd["temp_km"] > 0 else None,
                    "range_100_km": round((cap / s_cons) * 100.0),
                    "cost_per_100": round(s_cons * eff_price, 2),
                }
            else:
                seasons_out[s_key] = None

        is_learned = any(float(b.get("weight") or 0.0) > 0.0 for b in buckets_out.values()) or wet_w > 0.0

        live_w = self._get_live_weather_conditions()
        cur_temp = _safe_float(live_w.get("temp_c"))
        cur_wet = bool(live_w.get("is_wet"))
        cur_tf = round(self._interp_learned_temp_factor(cur_temp, buckets_out), 3) if cur_temp is not None else 1.0
        cur_wf = wet_factor if cur_wet else 1.0
        is_wt = bool(self.storage.settings.get("winter_tires", False))
        cur_tire_f = (1.0 + max(0.0, wt_pct) / 100.0) if is_wt else 1.0

        mild_avg_c = buckets_out["mild"].get("avg_cons")
        if mild_avg_c is not None and float(buckets_out["mild"].get("km") or 0) >= 60:
            mild_base_cons = float(mild_avg_c)
        else:
            mild_base_cons = round(
                (0.35 * self.ref_urban_kwh_100 + 0.45 * self.ref_rural_kwh_100 + 0.20 * self.ref_motorway_kwh_100)
                * self.score_calibration_factor,
                1,
            )

        est_cons = round(max(6.0, min(55.0, mild_base_cons * cur_tf * cur_wf * cur_tire_f)), 1)
        est_range_100 = round((cap / est_cons) * 100.0)
        live_soc = self.get_sub_soc()
        if live_soc is None:
            live_soc = self.get_sensor_float(SENSOR_SOC)
        est_range_live = (
            round(((max(0.0, float(live_soc)) / 100.0) * cap / est_cons) * 100.0)
            if live_soc is not None
            else None
        )
        prev_avg_temp = round(prev_temp_sum / prev_temp_km, 1) if prev_temp_km > 0 else None
        prev_tf = round(self._interp_learned_temp_factor(prev_avg_temp, buckets_out), 3) if prev_avg_temp is not None else None

        profile = {
            "is_learned": is_learned,
            "mild_base_cons": round(mild_base_cons, 1),
            "wet_factor": wet_factor,
            "wet_weight": round(wet_w, 2),
            "buckets": buckets_out,
            "seasons": seasons_out,
            "prev_month_temp_factor": prev_tf,
            "current": {
                "temp_c": cur_temp,
                "is_wet": cur_wet,
                "source": live_w.get("source", "none"),
                "temp_factor": cur_tf,
                "wet_factor": cur_wf,
                "est_cons_kwh_100": est_cons,
                "est_range_100_km": est_range_100,
                "est_range_live_km": est_range_live,
                "delta_vs_mild_pct": round(((cur_tf * cur_wf * cur_tire_f) - 1.0) * 100.0),
            },
        }
        self._learned_weather_profile = profile
        return profile
