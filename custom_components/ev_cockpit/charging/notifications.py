"""Live charging notifications, unlocked-vehicle alerts, and AC/DC power alerts mixin."""
from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any


from homeassistant.util import dt as dt_util

from ..const import (
    CONF_EVCC_LIMIT_SOC_ENTITY,
    DEFAULT_DC_BASE_AVG_KW,
    DEFAULT_CHARGE_NOTIFY_TARGET_SOC,
    SENSOR_CHARGE_LIMIT,
    SENSOR_LOCK,
)
from ..logic.charging_session import (
    compute_dc_expected_corridor_kw,
    estimate_charge_remaining_minutes,
    format_duration_i18n,
    resolve_active_charge_target_soc,
    resolve_effective_charge_kw_for_monitor,
)
from ..logic.notifications_math import (
    attach_notification_navigation,
    evaluate_unlocked_alert_state,
    is_valid_dashboard_path,
)

from ..util import _safe_float

_LOGGER = logging.getLogger(__name__)


class ChargeNotificationMixin:
    """Live charging notifications, unlocked-vehicle alerts, and AC/DC power alerts mixin."""

    # ------------------------------------------------------------------
    # Live Charging Notification, Dynamic 80->100% ETA & AC/DC Power Alerts
    # ------------------------------------------------------------------
    def _lang_code(self) -> str:
        code = str(getattr(self.hass.config, "language", "en") or "en").lower().split("-")[0]
        return code if code in ("de", "en", "fr", "es", "pt") else "en"

    @staticmethod
    def _format_duration_i18n(minutes: float, lang: str = "de") -> str:
        return format_duration_i18n(minutes, lang=lang)

    def _get_active_charge_target_soc(self, soc: float | None) -> tuple[int, bool]:
        """Determine active charging target SoC; automatically switches to 100% once SoC reaches/passes target."""
        return resolve_active_charge_target_soc(
            soc=soc,
            evcc_limit=self._evcc_float(CONF_EVCC_LIMIT_SOC_ENTITY) if self.is_evcc_active_for_vehicle() else None,
            vehicle_limit=self.get_sensor_float(SENSOR_CHARGE_LIMIT) if self.sensors.get(SENSOR_CHARGE_LIMIT) else None,
            ha_limit_active=bool(self.storage.settings.get("ha_charge_limit_active")),
            ha_limit=_safe_float(self.storage.settings.get("ha_charge_limit")),
            default_target_soc=int(self.charge_notify_target_soc or DEFAULT_CHARGE_NOTIFY_TARGET_SOC),
        )

    def _get_effective_charge_kw_for_monitor(
        self,
        session: dict[str, Any],
        soc: float | None,
        live_kw: float,
        now_ts: float,
    ) -> float:
        """Return live charging power in kW, falling back to wallbox/EVCC or SoC-step-derived AC rate."""
        is_home = bool(session.get("is_home"))
        return resolve_effective_charge_kw_for_monitor(
            live_kw=live_kw,
            is_home=is_home,
            home_effective_kw=self._effective_active_charge_kw(True) if is_home else 0.0,
            soc_derived_kw=_safe_float(session.get("soc_derived_kw")),
            last_ac_kw=_safe_float(self.storage.settings.get("last_ac_charge_kw")),
            is_dc=self.is_dc_charging_now(),
        )

    def _estimate_charge_remaining_minutes(
        self,
        soc: float | None,
        target_soc: float,
        eff_kw: float,
        is_dc: bool,
    ) -> float | None:
        """Estimate realistic remaining charging minutes to target_soc (tapering-aware for DC)."""
        veh_rem: float | None = None
        if soc is not None and soc < target_soc - 0.05 and not (is_dc and eff_kw >= 15.0) and eff_kw <= 0.5:
            veh_end = self.get_charging_estimated_end_dt()
            if veh_end is not None:
                veh_rem = (veh_end - dt_util.as_local(dt_util.now())).total_seconds() / 60.0
        return estimate_charge_remaining_minutes(
            soc=soc,
            target_soc=target_soc,
            eff_kw=eff_kw,
            is_dc=is_dc,
            battery_capacity_kwh=float(self.battery_capacity_kwh or 77.0),
            dc_tapering_fn=self._estimate_dc_tapering_minutes,
            vehicle_est_rem_min=veh_rem,
        )

    def _get_dc_expected_corridor_kw(
        self,
        soc: float,
        session: dict[str, Any],
    ) -> tuple[float | None, float | None, str]:
        """Compute expected DC power (kW) & lower corridor threshold at given SoC from learned DC history."""
        p_curve = (
            [(float(s), float(kw)) for s, kw in self._vehicle_profile["dc_curve"]]
            if (self._vehicle_profile and self._vehicle_profile.get("dc_curve"))
            else None
        )
        return compute_dc_expected_corridor_kw(
            soc,
            self.storage.charges,
            session_peak_kw=float(session.get("kw_peak") or 0.0),
            vehicle_dc_curve=p_curve,
            dc_base_avg_kw=float(self.dc_base_avg_kw or DEFAULT_DC_BASE_AVG_KW),
            dc_corridor_pct=float(self.dc_corridor_pct),
        )

    async def async_set_last_dashboard_url(self, path: str) -> bool:
        """Persist valid Lovelace dashboard path so push notifications deep-link directly."""
        clean = str(path or "").strip()
        if not is_valid_dashboard_path(clean):
            return False
        if self.storage.settings.get("last_dashboard_url") == clean:
            return False
        await self.storage.async_set_setting("last_dashboard_url", clean)
        return True

    def _schedule_unlocked_alert_check(self) -> None:
        if not (self.unlocked_alert and self.notify_service and self.sensors.get(SENSOR_LOCK)):
            return
        self.hass.async_create_task(self._async_check_unlocked_vehicle_alert())

    async def _async_check_unlocked_vehicle_alert(self) -> None:
        lock_eid = self.sensors.get(SENSOR_LOCK, "")
        res = evaluate_unlocked_alert_state(
            enabled=bool(self.unlocked_alert and self.notify_service),
            has_lock_sensor=bool(lock_eid),
            lock_status=self.get_lock_status(),
            ignition_on=self.is_ignition_on(),
            active_trip=self._active_trip is not None,
            now_ts=dt_util.now().timestamp(),
            unlocked_since_ts=self._unlocked_since_ts,
            alert_sent=self._unlocked_alert_sent,
            delay_minutes=self.unlocked_alert_minutes,
        )
        self._unlocked_since_ts = res["unlocked_since_ts"]
        self._unlocked_alert_sent = bool(res["alert_sent"])

        tag = f"ev_cockpit_unlocked_{self.entry.entry_id[:8]}"
        if res["should_clear"]:
            await self._async_send_notify("", "clear_notification", {"tag": tag})
            return
        if not res["should_send"]:
            return

        lang = self._lang_code()
        mins = self.unlocked_alert_minutes
        title = {
            "de": f"{self.vehicle_name} · Nicht abgeschlossen",
            "en": f"{self.vehicle_name} · Vehicle Unlocked",
            "fr": f"{self.vehicle_name} · Véhicule non verrouillé",
            "es": f"{self.vehicle_name} · Vehículo abierto",
            "pt": f"{self.vehicle_name} · Veículo destrancado",
        }[lang]
        msg = {
            "de": f"Das Auto ist seit {mins} Min. bei ausgeschalteter Zündung noch aufgeschlossen.",
            "en": f"Vehicle has been unlocked for {mins} min with ignition off.",
            "fr": f"Le véhicule est déverrouillé depuis {mins} min avec le contact coupé.",
            "es": f"El vehículo lleva {mins} min desbloqueado con el contacto apagado.",
            "pt": f"O veículo está destrancado há {mins} min com a ignição desligada.",
        }[lang]
        lock_btn = {
            "de": "Jetzt abschließen",
            "en": "Lock now",
            "fr": "Verrouiller",
            "es": "Bloquear ahora",
            "pt": "Trancar agora",
        }[lang]
        notify_data: dict[str, Any] = {
            "tag": tag,
            "notification_icon": "mdi:lock-open-alert",
            "importance": "high",
            "channel": "ev_cockpit_security_alerts",
        }
        if lock_eid.startswith("lock."):
            notify_data["actions"] = [{"action": self._action_lock_vehicle, "title": lock_btn}]
        await self._async_send_notify(title, msg, notify_data)

    async def _async_send_notify(
        self,
        title: str,
        message: str,
        data: dict[str, Any] | None = None,
        *,
        sheet: str | None = None,
        tab: str | None = None,
    ) -> bool:
        if not self.notify_service:
            return False
        svc_name = self.notify_service.strip()
        if svc_name.startswith("notify."):
            svc_name = svc_name.split(".", 1)[1]
        if not svc_name:
            return False

        is_clear = message == "clear_notification"
        final_data = attach_notification_navigation(
            data,
            configured_url=self.notification_url,
            learned_dashboard_url=str(self.storage.settings.get("last_dashboard_url") or ""),
            sheet=sheet,
            tab=tab,
            vehicle_id=self.entry.entry_id[:8],
            is_clear=is_clear,
        )
        payload: dict[str, Any] = {"message": message}
        if title:
            payload["title"] = title
        if final_data:
            payload["data"] = final_data
        try:
            await self.hass.services.async_call("notify", svc_name, payload, blocking=False)
            return True
        except Exception as err:
            _LOGGER.warning("EV Cockpit (%s): notify.%s failed: %s", self.vehicle_name, svc_name, err)
            return False

    async def _async_clear_live_charge_notification(self) -> None:
        if not self.notify_service:
            self._live_charge_notify_active = False
            self._last_live_notify_sig = None
            self._last_live_notify_soc = None
            return
        if not self._live_charge_notify_active:
            return
        tag = f"ev_cockpit_live_charge_{self.entry.entry_id[:8]}"
        await self._async_send_notify("", "clear_notification", {"tag": tag})
        self._live_charge_notify_active = False
        self._last_live_notify_sig = None
        self._last_live_notify_soc = None

    async def _async_update_live_charge_notification(self, force: bool = False) -> None:
        """Send or silently update the live charging progress notification on the Companion App."""
        if not self.live_charge_notify or not self.notify_service:
            return
        sess = self._active_charge
        if sess is None or not self.is_charging():
            return

        now = dt_util.now()
        now_ts = now.timestamp()
        soc = self.get_live_charging_soc()
        if soc is None:
            return

        live_kw = self.get_charge_power_kw()
        eff_kw = self._get_effective_charge_kw_for_monitor(sess, soc, live_kw, now_ts)
        is_dc = self.is_dc_charging_now() if (live_kw > 0.5 or self.get_charging_type_hint()) else (eff_kw >= 24.0)
        ctype = "DC" if is_dc else "AC"

        display_kw = eff_kw
        if not is_dc and eff_kw > 0.5:
            samples: list[float] = sess.setdefault("live_ac_kw_samples", [])
            if samples:
                prev_avg = sum(samples) / len(samples)
                if abs(eff_kw - prev_avg) > 2.5:
                    samples.clear()
            samples.append(eff_kw)
            if len(samples) > 10:
                del samples[:-10]
            display_kw = round(sum(samples) / len(samples), 2)

        target_soc, is_full_target = self._get_active_charge_target_soc(soc)
        rem_min = self._estimate_charge_remaining_minutes(soc, float(target_soc), display_kw, is_dc)
        soc_int = int(round(soc))

        # Calculate added kWh so far
        start_soc = _safe_float(sess.get("start_soc"))
        added_kwh = max(
            float(sess.get("charger_energy_kwh") or 0.0),
            float(sess.get("evcc_session_kwh") or 0.0),
            max(0.0, ((soc - start_soc) / 100.0) * self.battery_capacity_kwh) if start_soc is not None else 0.0,
        )

        # Hard minimum interval prevents 3-second polling / 0.1 kW jitter from hitting the HA push limit
        elapsed = now_ts - self._last_live_notify_ts
        soc_changed = (self._last_live_notify_soc is None) or (soc_int != self._last_live_notify_soc)
        if not force and self._live_charge_notify_active:
            hard_min_s = (45.0 if soc_changed else 90.0) if is_dc else (120.0 if soc_changed else 300.0)
            if elapsed < hard_min_s:
                return

        kw_bucket = round(display_kw / (5.0 if is_dc else 1.0))
        eta_bucket = int(round(rem_min / (3.0 if is_dc else 5.0))) if rem_min is not None else -1
        sig = (soc_int, target_soc, kw_bucket, eta_bucket, ctype)
        keepalive_s = 180.0 if is_dc else 900.0
        if (
            not force
            and self._live_charge_notify_active
            and self._last_live_notify_sig == sig
            and elapsed < keepalive_s
        ):
            return

        lang = self._lang_code()
        kw_str = f"{display_kw:.1f}".replace(".", ",") if lang in ("de", "fr", "es", "pt") else f"{display_kw:.1f}"
        kwh_str = f"{added_kwh:.1f}".replace(".", ",") if lang in ("de", "fr", "es", "pt") else f"{added_kwh:.1f}"

        eta_part = ""
        eta_ts: int | None = None
        if rem_min is not None and rem_min >= 1.0:
            eta_dt = dt_util.as_local(now) + timedelta(minutes=rem_min)
            eta_ts = int(eta_dt.timestamp())
            eta_hhmm = eta_dt.strftime("%H:%M")
            dur_str = self._format_duration_i18n(rem_min, lang)
            if is_full_target:
                eta_part = {
                    "de": f"Voll (100 %) um {eta_hhmm} Uhr (voll in {dur_str})",
                    "en": f"Full (100%) at {eta_hhmm} (full in {dur_str})",
                    "fr": f"Plein (100 %) à {eta_hhmm} (dans {dur_str})",
                    "es": f"Lleno (100 %) a las {eta_hhmm} (en {dur_str})",
                    "pt": f"Cheio (100 %) às {eta_hhmm} (em {dur_str})",
                }[lang]
            else:
                eta_part = {
                    "de": f"{target_soc} % um {eta_hhmm} Uhr (noch {dur_str})",
                    "en": f"{target_soc}% at {eta_hhmm} ({dur_str} left)",
                    "fr": f"{target_soc} % à {eta_hhmm} (reste {dur_str})",
                    "es": f"{target_soc} % a las {eta_hhmm} (quedan {dur_str})",
                    "pt": f"{target_soc} % às {eta_hhmm} (faltam {dur_str})",
                }[lang]
        elif soc_int >= 100:
            eta_part = {
                "de": "Vollständig geladen (100 %)",
                "en": "Fully charged (100%)",
                "fr": "Charge complète (100 %)",
                "es": "Carga completa (100 %)",
                "pt": "Carga completa (100 %)",
            }[lang]

        title = {
            "de": f"{self.vehicle_name} · Lädt ({ctype} {kw_str} kW)" if display_kw > 0.5 else f"{self.vehicle_name} · Lädt ({ctype})",
            "en": f"{self.vehicle_name} · Charging ({ctype} {kw_str} kW)" if display_kw > 0.5 else f"{self.vehicle_name} · Charging ({ctype})",
            "fr": f"{self.vehicle_name} · En charge ({ctype} {kw_str} kW)" if display_kw > 0.5 else f"{self.vehicle_name} · En charge ({ctype})",
            "es": f"{self.vehicle_name} · Cargando ({ctype} {kw_str} kW)" if display_kw > 0.5 else f"{self.vehicle_name} · Cargando ({ctype})",
            "pt": f"{self.vehicle_name} · A carregar ({ctype} {kw_str} kW)" if display_kw > 0.5 else f"{self.vehicle_name} · A carregar ({ctype})",
        }[lang]

        parts = [f"{soc_int} %"]
        if added_kwh >= 0.3:
            parts.append(f"+{kwh_str} kWh")
        if eta_part:
            parts.append(eta_part)
        message = " · ".join(parts)

        is_first = not self._live_charge_notify_active
        tag = f"ev_cockpit_live_charge_{self.entry.entry_id[:8]}"
        notify_data: dict[str, Any] = {
            "tag": tag,
            "live_update": True,
            "sticky": True,
            "persistent": True,
            "alert_once": True,
            "importance": "default" if is_first else "low",
            "notification_icon": "mdi:ev-station",
            "progress": max(0, min(100, soc_int)),
            "progress_max": 100,
            "critical_text": f"{soc_int}%",
            "channel": "ev_cockpit_live_charge",
        }
        if target_soc < 100:
            notify_data["progress_points"] = [{"position": target_soc, "color": "#34E887"}]
        if eta_ts is not None:
            notify_data["chronometer"] = True
            notify_data["when"] = eta_ts
            notify_data["when_relative"] = True

        # Claim timestamp before awaiting HA service call so bursty state refreshes don't double-fire
        prev_live_ts = self._last_live_notify_ts
        self._last_live_notify_ts = now_ts
        if await self._async_send_notify(title, message, notify_data, sheet="charge", tab="plan"):
            self._live_charge_notify_active = True
            self._last_live_notify_sig = sig
            self._last_live_notify_soc = soc_int
        else:
            self._last_live_notify_ts = prev_live_ts

    def _build_power_alert_eta_suffix(
        self,
        now: datetime,
        soc: float,
        new_kw: float,
        ref_kw: float,
        is_dc: bool,
        lang: str,
    ) -> str:
        """Format updated finish time, remaining duration & delay (+XX min) respecting dynamic 80->100% target."""
        target_soc, is_full_target = self._get_active_charge_target_soc(soc)
        new_rem = self._estimate_charge_remaining_minutes(soc, float(target_soc), new_kw, is_dc)
        old_rem = self._estimate_charge_remaining_minutes(soc, float(target_soc), ref_kw, is_dc)
        if new_rem is None or new_rem < 1.0:
            return ""
        eta_dt = dt_util.as_local(now) + timedelta(minutes=new_rem)
        eta_hhmm = eta_dt.strftime("%H:%M")
        dur_str = self._format_duration_i18n(new_rem, lang)
        delay_m = int(round(new_rem - old_rem)) if (old_rem is not None and new_rem > old_rem + 1.5) else 0
        delay_part = f", +{self._format_duration_i18n(delay_m, lang)}" if delay_m >= 2 else ""

        if is_full_target:
            return {
                "de": f"Voll (100 %) jetzt um {eta_hhmm} Uhr (voll in {dur_str}{delay_part})",
                "en": f"Full (100%) now at {eta_hhmm} (full in {dur_str}{delay_part})",
                "fr": f"Plein (100 %) maintenant à {eta_hhmm} (dans {dur_str}{delay_part})",
                "es": f"Lleno (100 %) ahora a las {eta_hhmm} (en {dur_str}{delay_part})",
                "pt": f"Cheio (100 %) agora às {eta_hhmm} (em {dur_str}{delay_part})",
            }[lang]
        return {
            "de": f"{target_soc} % jetzt um {eta_hhmm} Uhr (noch {dur_str}{delay_part})",
            "en": f"{target_soc}% now at {eta_hhmm} ({dur_str} left{delay_part})",
            "fr": f"{target_soc} % maintenant à {eta_hhmm} (reste {dur_str}{delay_part})",
            "es": f"{target_soc} % ahora a las {eta_hhmm} (quedan {dur_str}{delay_part})",
            "pt": f"{target_soc} % agora às {eta_hhmm} (faltam {dur_str}{delay_part})",
        }[lang]

    async def _async_send_charge_alert(self, title: str, message: str, high_priority: bool = True) -> None:
        if not self.notify_service:
            return
        tag = f"ev_cockpit_charge_alert_{self.entry.entry_id[:8]}"
        notify_data: dict[str, Any] = {
            "tag": tag,
            "notification_icon": "mdi:ev-station",
            "importance": "high" if high_priority else "default",
            "channel": "ev_cockpit_charge_alerts",
        }
        await self._async_send_notify(title, message, notify_data, sheet="charge", tab="plan")

    def _evaluate_charge_power_alerts(
        self,
        now_ts: float,
        soc: float | None,
        live_kw: float,
        is_dc: bool,
    ) -> None:
        """Detect AC load-sharing power drops and DC charging-curve corridor deviations with hysteresis."""
        sess = self._active_charge
        if sess is None or soc is None or not self.notify_service:
            return
        if not (self.ac_power_drop_alert or self.dc_corridor_alert):
            return

        # Track SoC-step-derived AC power whenever SoC increases (covers vehicles without frequent kW sensor updates)
        last_step_soc = _safe_float(sess.get("last_step_soc"))
        last_step_ts = _safe_float(sess.get("last_step_ts"))
        soc_step_updated = False
        if last_step_soc is None:
            sess["last_step_soc"] = soc
            sess["last_step_ts"] = now_ts
        elif soc >= last_step_soc + 0.8:
            dt_s = now_ts - float(last_step_ts or now_ts)
            if dt_s >= 30.0:
                ds = soc - last_step_soc
                est_kw = ((ds / 100.0) * self.battery_capacity_kwh) / (dt_s / 3600.0)
                if 0.8 <= est_kw <= 350.0:
                    sess["soc_derived_kw"] = round(est_kw, 2)
                    soc_step_updated = True
            sess["last_step_soc"] = soc
            sess["last_step_ts"] = now_ts

        eff_kw = self._get_effective_charge_kw_for_monitor(sess, soc, live_kw, now_ts)
        if eff_kw < 0.8:
            return

        elapsed_s = now_ts - float(sess.get("start_ts") or now_ts)
        lang = self._lang_code()
        now_dt = dt_util.as_local(dt_util.utc_from_timestamp(now_ts))

        def _fmt_kw(val: float, dec: int = 1) -> str:
            s = f"{val:.{dec}f}"
            return s.replace(".", ",") if lang in ("de", "fr", "es", "pt") else s

        # --- 1. AC Load-Sharing / Power Drop Alert ---
        if not is_dc and self.ac_power_drop_alert:
            # Automatically mute during EVCC solar charging or high-SoC balancing (>= 88%)
            if sess.get("via_evcc") or soc >= 88.0:
                sess["ac_drop_confirm"] = 0
                return

            # Learn stable AC baseline after initial ramp-up
            ac_samples: list[float] = sess.setdefault("ac_init_samples", [])
            baseline = _safe_float(sess.get("ac_baseline_kw"))
            if baseline is None:
                if eff_kw >= 2.5 and (live_kw > 0.5 or soc_step_updated):
                    ac_samples.append(eff_kw)
                    if len(ac_samples) > 8:
                        ac_samples.pop(0)
                if len(ac_samples) >= 2 and (elapsed_s >= 120.0 or len(ac_samples) >= 3):
                    s_sorted = sorted(ac_samples)
                    baseline = round(s_sorted[len(s_sorted) // 2], 2)
                    sess["ac_baseline_kw"] = baseline
                return

            # Raise baseline gently if power initially ramped higher
            if eff_kw > baseline * 1.12 and not sess.get("ac_drop_alerted"):
                baseline = round((baseline + eff_kw) / 2.0, 2)
                sess["ac_baseline_kw"] = baseline

            drop_frac = (baseline - eff_kw) / max(0.1, baseline)
            thresh_frac = max(0.10, min(0.60, float(self.ac_power_drop_pct) / 100.0))

            if drop_frac >= thresh_frac:
                if not sess.get("ac_drop_alerted"):
                    first_low_ts = _safe_float(sess.get("ac_drop_first_ts"))
                    if first_low_ts is None:
                        sess["ac_drop_first_ts"] = now_ts
                        sess["ac_drop_confirm"] = 1
                    else:
                        sess["ac_drop_confirm"] = int(sess.get("ac_drop_confirm") or 0) + 1
                    confirmed = (
                        (int(sess.get("ac_drop_confirm") or 0) >= 2 and (now_ts - float(sess["ac_drop_first_ts"])) >= 60.0)
                        or (soc_step_updated and drop_frac >= thresh_frac)
                    )
                    if confirmed:
                        sess["ac_drop_alerted"] = True
                        sess["ac_alert_kw"] = eff_kw
                        drop_pct = int(round(drop_frac * 100.0))
                        eta_txt = self._build_power_alert_eta_suffix(now_dt, soc, eff_kw, baseline, False, lang)
                        title = {
                            "de": f"{self.vehicle_name} · AC-Ladeleistung gefallen",
                            "en": f"{self.vehicle_name} · AC Charging Power Dropped",
                            "fr": f"{self.vehicle_name} · Puissance AC en baisse",
                            "es": f"{self.vehicle_name} · Potencia AC reducida",
                            "pt": f"{self.vehicle_name} · Potência AC reduzida",
                        }[lang]
                        body = {
                            "de": f"{_fmt_kw(eff_kw)} kW statt {_fmt_kw(baseline)} kW (−{drop_pct} %) bei {round(soc)} %",
                            "en": f"{_fmt_kw(eff_kw)} kW instead of {_fmt_kw(baseline)} kW (−{drop_pct}%) at {round(soc)}%",
                            "fr": f"{_fmt_kw(eff_kw)} kW au lieu de {_fmt_kw(baseline)} kW (−{drop_pct} %) à {round(soc)} %",
                            "es": f"{_fmt_kw(eff_kw)} kW en vez de {_fmt_kw(baseline)} kW (−{drop_pct} %) al {round(soc)} %",
                            "pt": f"{_fmt_kw(eff_kw)} kW em vez de {_fmt_kw(baseline)} kW (−{drop_pct} %) a {round(soc)} %",
                        }[lang]
                        msg = f"{body} · {eta_txt}" if eta_txt else body
                        self.hass.async_create_task(self._async_send_charge_alert(title, msg, high_priority=True))
            else:
                sess["ac_drop_first_ts"] = None
                sess["ac_drop_confirm"] = 0
                # Recovery hysteresis: notify once if power clearly recovered toward baseline
                if sess.get("ac_drop_alerted") and eff_kw >= baseline * (1.0 - thresh_frac * 0.45):
                    sess["ac_drop_alerted"] = False
                    eta_txt = self._build_power_alert_eta_suffix(
                        now_dt, soc, eff_kw, float(sess.get("ac_alert_kw") or eff_kw), False, lang
                    )
                    title = {
                        "de": f"{self.vehicle_name} · AC-Ladeleistung wieder normal",
                        "en": f"{self.vehicle_name} · AC Charging Power Restored",
                        "fr": f"{self.vehicle_name} · Puissance AC rétablie",
                        "es": f"{self.vehicle_name} · Potencia AC restablecida",
                        "pt": f"{self.vehicle_name} · Potência AC restabelecida",
                    }[lang]
                    body = {
                        "de": f"Wieder {_fmt_kw(eff_kw)} kW bei {round(soc)} %",
                        "en": f"Back to {_fmt_kw(eff_kw)} kW at {round(soc)}%",
                        "fr": f"Retour à {_fmt_kw(eff_kw)} kW à {round(soc)} %",
                        "es": f"De nuevo {_fmt_kw(eff_kw)} kW al {round(soc)} %",
                        "pt": f"Novamente {_fmt_kw(eff_kw)} kW a {round(soc)} %",
                    }[lang]
                    msg = f"{body} · {eta_txt}" if eta_txt else body
                    self.hass.async_create_task(self._async_send_charge_alert(title, msg, high_priority=False))
            return

        # --- 2. DC Charging Curve Corridor & HPC Load-Sharing Alert ---
        if is_dc and self.dc_corridor_alert:
            if elapsed_s < 90.0 or soc < 5.0 or soc > 85.0:
                return
            expected_kw, lower_kw, _ = self._get_dc_expected_corridor_kw(soc, sess)
            if expected_kw is None or lower_kw is None or expected_kw < 25.0:
                return

            # Also check sudden HPC load-sharing cliff drop (> 25% sharper than expected tapering)
            prev_dc = sess.get("dc_prev_sample")
            sudden_drop = False
            if isinstance(prev_dc, list) and len(prev_dc) == 3:
                p_ts, p_soc, p_kw = float(prev_dc[0]), float(prev_dc[1]), float(prev_dc[2])
                if 15.0 <= (now_ts - p_ts) <= 180.0 and p_kw >= 40.0:
                    prev_exp, _, _ = self._get_dc_expected_corridor_kw(p_soc, sess)
                    exp_ratio = (expected_kw / prev_exp) if (prev_exp and prev_exp > 10.0) else 1.0
                    adj_prev_kw = p_kw * min(1.0, exp_ratio)
                    if adj_prev_kw > 30.0 and ((adj_prev_kw - eff_kw) / adj_prev_kw) >= 0.25:
                        sudden_drop = True
            sess["dc_prev_sample"] = [now_ts, soc, eff_kw]

            below_corridor = eff_kw < lower_kw
            if below_corridor or sudden_drop:
                if not sess.get("dc_corridor_alerted"):
                    first_dc_ts = _safe_float(sess.get("dc_drop_first_ts"))
                    if first_dc_ts is None:
                        sess["dc_drop_first_ts"] = now_ts
                        sess["dc_drop_confirm"] = 1
                    else:
                        sess["dc_drop_confirm"] = int(sess.get("dc_drop_confirm") or 0) + 1
                    confirmed = (
                        int(sess.get("dc_drop_confirm") or 0) >= 2
                        and (now_ts - float(sess["dc_drop_first_ts"])) >= 45.0
                    )
                    if confirmed:
                        sess["dc_corridor_alerted"] = True
                        ref_kw = max(expected_kw, eff_kw + 1.0)
                        drop_pct = max(1, int(round(((ref_kw - eff_kw) / ref_kw) * 100.0)))
                        eta_txt = self._build_power_alert_eta_suffix(now_dt, soc, eff_kw, ref_kw, True, lang)
                        title = {
                            "de": f"{self.vehicle_name} · DC-Ladekurve unter Erwartung",
                            "en": f"{self.vehicle_name} · DC Power Below Curve",
                            "fr": f"{self.vehicle_name} · Puissance DC sous la courbe",
                            "es": f"{self.vehicle_name} · Potencia DC bajo la curva",
                            "pt": f"{self.vehicle_name} · Potência DC abaixo da curva",
                        }[lang]
                        body = {
                            "de": f"{_fmt_kw(eff_kw, 0)} kW statt ~{_fmt_kw(ref_kw, 0)} kW (−{drop_pct} %) bei {round(soc)} %",
                            "en": f"{_fmt_kw(eff_kw, 0)} kW instead of ~{_fmt_kw(ref_kw, 0)} kW (−{drop_pct}%) at {round(soc)}%",
                            "fr": f"{_fmt_kw(eff_kw, 0)} kW au lieu de ~{_fmt_kw(ref_kw, 0)} kW (−{drop_pct} %) à {round(soc)} %",
                            "es": f"{_fmt_kw(eff_kw, 0)} kW en vez de ~{_fmt_kw(ref_kw, 0)} kW (−{drop_pct} %) al {round(soc)} %",
                            "pt": f"{_fmt_kw(eff_kw, 0)} kW em vez de ~{_fmt_kw(ref_kw, 0)} kW (−{drop_pct} %) a {round(soc)} %",
                        }[lang]
                        msg = f"{body} · {eta_txt}" if eta_txt else body
                        self.hass.async_create_task(self._async_send_charge_alert(title, msg, high_priority=True))
            else:
                sess["dc_drop_first_ts"] = None
                sess["dc_drop_confirm"] = 0
                tol_frac = max(0.10, min(0.50, float(self.dc_corridor_pct) / 100.0))
                if sess.get("dc_corridor_alerted") and eff_kw >= expected_kw * (1.0 - tol_frac * 0.45):
                    sess["dc_corridor_alerted"] = False

    async def _async_send_charge_complete_notification(self, record: dict[str, Any]) -> None:
        if not self.charge_complete_notify or not self.notify_service:
            return
        lang = self._lang_code()
        dec_sep = "," if lang in ("de", "fr", "es", "pt") else "."
        kwh_s = f"{float(record.get('kwh') or 0.0):.1f}".replace(".", dec_sep)
        cost_s = f"{float(record.get('cost') or 0.0):.2f}".replace(".", dec_sep)
        sym = self.currency_symbol
        dur_s = self._format_duration_i18n(float(record.get("duration") or 1.0), lang)
        s0 = record.get("socStart")
        s1 = record.get("socEnd")
        soc_span = f"{s0} % → {s1} %" if (s0 is not None and s1 is not None) else (f"{s1} %" if s1 is not None else "")
        loc = str(record.get("location") or "").strip()

        title = {
            "de": f"{self.vehicle_name} · Ladevorgang beendet",
            "en": f"{self.vehicle_name} · Charging Complete",
            "fr": f"{self.vehicle_name} · Recharge terminée",
            "es": f"{self.vehicle_name} · Carga finalizada",
            "pt": f"{self.vehicle_name} · Carregamento concluído",
        }[lang]
        parts = [p for p in (soc_span, f"+{kwh_s} kWh", f"{cost_s} {sym}", dur_s, loc) if p]
        tag = f"ev_cockpit_charge_done_{self.entry.entry_id[:8]}"
        notify_data: dict[str, Any] = {
            "tag": tag,
            "notification_icon": "mdi:battery-check",
            "channel": "ev_cockpit_charge_alerts",
        }
        await self._async_send_notify(title, " · ".join(parts), notify_data, sheet="charge", tab="history")
