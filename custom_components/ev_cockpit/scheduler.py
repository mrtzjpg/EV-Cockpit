"""One-minute periodic scheduler for evening prompt, morning climate, and charge timers."""
from __future__ import annotations

from datetime import datetime, timedelta
import logging


from homeassistant.util import dt as dt_util

from .const import (
    CONF_WINDOW_RAIN_ALERT,
    CONF_WRAPPED_NOTIFY,
    DEFAULT_EVENING_PROMPT_TIME,
    DEFAULT_WINDOW_RAIN_ALERT,
    DEFAULT_WRAPPED_NOTIFY,
    SENSOR_CHARGE_SWITCH,
    SENSOR_LOCK,
    SENSOR_REFRESH,
    SENSOR_SOC,
)
from .logic.climate_scheduler import evaluate_climate_timer_trigger
from .logic.vehicle_status import should_send_window_rain_alert
from .logic.wrapped import evaluate_wrapped_schedule


_LOGGER = logging.getLogger(__name__)


class SchedulerMixin:
    """One-minute periodic scheduler for evening prompt, morning climate, and charge timers."""

    # ------------------------------------------------------------------
    # 1-minute scheduler for Evening Weather Prompt, Morning Climate & Charge Timers
    # ------------------------------------------------------------------
    def _is_de_lang(self) -> bool:
        return str(getattr(self.hass.config, "language", "de") or "de").strip().lower().startswith("de")

    async def _handle_minute_tick(self, now: datetime) -> None:
        local_now = dt_util.as_local(now)
        today_str = local_now.strftime("%Y-%m-%d")
        soc = self.get_sensor_float(SENSOR_SOC)

        # 0. Minute-precision time-weighted cost integration & periodic checkpointing of active sessions
        if self._active_charge is not None and self.is_charging():
            self._accumulate_active_charge_cost(now.timestamp())
            live_soc_m = self.get_live_charging_soc()
            live_kw_m = self.get_charge_power_kw()
            is_dc_m = self.is_dc_charging_now() if (live_kw_m > 0.5 or self.get_charging_type_hint()) else False
            self._evaluate_charge_power_alerts(now.timestamp(), live_soc_m, live_kw_m, is_dc_m)
            if self.live_charge_notify and self.notify_service:
                await self._async_update_live_charge_notification(force=False)
            self.notify_listeners()
        if self.storage.settings.get("camping_mode") or float(self.storage.settings.get("climate_run_until_ts") or 0.0) > 0.0:
            await self.async_on_climate_control_event()
        if self.live_climate_notify and self.notify_service:
            if self.storage.settings.get("camping_mode") or self.is_climate_active():
                await self._async_update_live_climate_notification(force=False)
            elif self._live_climate_notify_active:
                await self._async_clear_live_climate_notification()
        if (self._active_charge is not None or self._active_trip is not None or self._active_climate is not None or self._active_standby is not None) and (local_now.minute % 2 == 0):
            if self._sync_active_sessions_to_storage():
                await self.storage.async_save()

        # 0b. 5-minute parked unlocked-vehicle alert
        if self.unlocked_alert and self.notify_service and self.sensors.get(SENSOR_LOCK):
            await self._async_check_unlocked_vehicle_alert()

        # 0c. EV Wrapped (Variante B) push notification check (Dec 15 preview, Jan 1 final, monthly 1-3)
        if self.notify_service and local_now.minute % 15 == 0 and local_now.hour >= 9:
            await self._async_check_wrapped_notifications(local_now)

        # 0d. Parked open window / sunroof rain guard
        if self.notify_service:
            await self._async_check_window_rain_alert(local_now)

        # 1. Evening weather check prompt (at user's configured evening_prompt_time)
        if (
            self.capabilities.get("climate_control")
            and self.has_evening_prompt_config
            and self.storage.settings.get("evening_prompt_enabled")
            and self._last_evening_prompt_day != today_str
        ):
            prompt_str = str(self.storage.settings.get("evening_prompt_time", DEFAULT_EVENING_PROMPT_TIME))
            prompt_dt = self._parse_today_time(local_now, prompt_str)
            if prompt_dt and prompt_dt <= local_now < (prompt_dt + timedelta(minutes=2)):
                self._last_evening_prompt_day = today_str
                self._persist_runtime_timers_async()
                await self.async_run_evening_weather_check()

        # 2. Morning climate departure timer (independent climate timer AND coupled with charge planner)
        if self.capabilities.get("climate_control") and (soc is None or soc >= float(self.low_battery_climate_guard_soc)):
            sync_with_charge = bool(
                self.storage.settings.get("charge_plan_sync_climate")
                and self.storage.settings.get("charge_timer_active")
            )
            charge_dep_dt: datetime | None = self._compute_next_departure_dt(local_now) if sync_with_charge else None
            should_clim, clim_src, dep_dt_clim, trig_key = evaluate_climate_timer_trigger(
                now_local=local_now,
                lead_minutes=self.climate_lead_minutes,
                standalone_active=bool(self.storage.settings.get("climate_timer_active")),
                standalone_time_str=str(self.storage.settings.get("climate_timer_time", "06:30:00")),
                charge_sync_dep=charge_dep_dt,
                last_fired_key=self._last_climate_timer_key,
            )
            if should_clim and dep_dt_clim is not None:
                self._last_climate_timer_key = trig_key
                self._persist_runtime_timers_async()
                if clim_src == "charge_sync" and self.is_plugged() and not self.is_charging() and self.capabilities.get("charge_control"):
                    chg_sw = self.sensors.get(SENSOR_CHARGE_SWITCH)
                    if chg_sw and (soc is None or soc < 99.0):
                        await self._control_entity(chg_sw, True)
                        self._log_charge_planner_event(
                            "climate_sync_start",
                            "climate_preheat",
                            (
                                f"Vorklimatisierung gestartet ({dep_dt_clim.strftime('%H:%M')}) – Ladeanschluss für Netzbetrieb freigegeben"
                                if self._is_de_lang()
                                else f"Preconditioning started ({dep_dt_clim.strftime('%H:%M')}) – charger enabled for grid power"
                            ),
                            now_dt=local_now,
                        )
                await self._trigger_morning_climate()

        # 3. Two-Phase Charge Planner, AC Power Advisor, Quiet-Pause & Retry Watchdog
        now_ts = local_now.timestamp()
        if (
            self.capabilities.get("charge_control")
            and self.storage.settings.get("charge_timer_active")
            and not self.is_evcc_active_for_vehicle()
        ):
            plan = self._build_smart_charge_plan(local_now)
            if plan is not None and self._last_charge_timer_day != today_str:
                phase = str(plan.get("phase") or "continuous")
                dep_key = str(plan.get("depKey") or "")

                if self._planner_pause_dep_key and dep_key and self._planner_pause_dep_key != dep_key:
                    self._planner_pause_dep_key = ""
                    self._planner_pause_count = 0
                    self._planner_active_pause_until_ts = 0.0
                    self._planner_active_pause_ref_kw = 0.0
                    self._planner_resume_soc = None
                    self._planner_resume_ts = 0.0
                    self._planner_underpower_streak = 0
                    self._persist_runtime_timers_async()

                if self._planner_active_pause_until_ts > 0:
                    if phase in ("waiting_plug", "done"):
                        self._planner_active_pause_until_ts = 0.0
                        self._planner_active_pause_ref_kw = 0.0
                    elif now_ts >= self._planner_active_pause_until_ts - 60.0:
                        self._planner_active_pause_until_ts = 0.0
                        self._planner_active_pause_ref_kw = 0.0
                        self._planner_resume_soc = soc
                        self._planner_resume_ts = now_ts
                        self._planner_ac_kw_samples.clear()
                        self._persist_runtime_timers_async()
                        self._log_charge_planner_event(
                            "pause_window_end",
                            "phase2_charging",
                            (
                                f"Ruhefenster beendet bei {round(soc or 0)} % (Pause {self._planner_pause_count}/2)"
                                if self._is_de_lang()
                                else f"Rest window ended at {round(soc or 0)}% (pause {self._planner_pause_count}/2)"
                            ),
                            now_dt=local_now,
                        )
                        plan = self._build_smart_charge_plan(local_now) or plan
                        phase = str(plan.get("phase") or "phase2_charging")

                soc_bucket = int(round((soc or 0.0) / 5.0))
                obs_sig = (phase, plan.get("charging"), plan.get("plugged"), plan.get("reducedAcActive"), soc_bucket)

                # Track Phase 1 completion once reached (only when a real reserve target was configured)
                p1_stop = float(plan.get("phase1StopSoc") or 0)
                cfg_min_soc = int(self.storage.settings.get("charge_plan_min_soc", 0) or 0)
                if soc is not None and cfg_min_soc > 0 and p1_stop > 0 and abs(p1_stop - cfg_min_soc) <= 1.0 and soc >= p1_stop - 0.1 and dep_key:
                    if phase in ("paused_waiting", "phase2_charging") and self._planner_phase1_done_for_dep != dep_key:
                        self._planner_phase1_done_for_dep = dep_key
                        self._persist_runtime_timers_async()
                        self._log_charge_planner_event(
                            "phase1_complete",
                            phase,
                            (
                                f"Sofort-Reserve ({round(p1_stop)} %) erreicht – Ruhe-Pause bis {plan.get('startTime')}"
                                if self._is_de_lang()
                                else f"Instant reserve ({round(p1_stop)}%) reached – rest pause until {plan.get('startTime')}"
                            ),
                            now_dt=local_now,
                        )

                # State-change & 15-minute heartbeat logging while scheduled charging is armed
                if self._planner_last_obs_sig != obs_sig:
                    self._planner_last_obs_sig = obs_sig
                    self._planner_last_heartbeat_ts = now_ts
                    self._log_charge_planner_event(
                        "state_change",
                        phase,
                        (
                            f"Statuswechsel (Empf. {plan.get('recommendedKw')} kW · Ziel {plan.get('targetSoc')} % bis {plan.get('depTime')})"
                            if self._is_de_lang()
                            else f"State change (rec. {plan.get('recommendedKw')} kW · target {plan.get('targetSoc')}% by {plan.get('depTime')})"
                        ),
                        now_dt=local_now,
                    )
                elif now_ts - self._planner_last_heartbeat_ts >= 900.0:
                    self._planner_last_heartbeat_ts = now_ts
                    self._log_charge_planner_event(
                        "heartbeat",
                        phase,
                        (
                            f"15-Min-Protokoll (Start {plan.get('startTime')} -> {plan.get('endTime')})"
                            if self._is_de_lang()
                            else f"15-min heartbeat (start {plan.get('startTime')} -> {plan.get('endTime')})"
                        ),
                        now_dt=local_now,
                    )

                if phase == "waiting_plug":
                    self._planner_underpower_streak = 0
                    if not self._planner_waiting_plug_logged:
                        self._planner_waiting_plug_logged = True
                        self._log_charge_planner_event(
                            "waiting_plug",
                            phase,
                            (
                                "Timer aktiv, aber Ladekabel nicht angesteckt – warte auf Verbindung"
                                if self._is_de_lang()
                                else "Timer active, but cable not plugged in – waiting for connection"
                            ),
                            now_dt=local_now,
                        )
                elif phase == "done":
                    self._planner_retry_state = None
                    self._smart_charge_paused_for_ts = 0.0
                    self._planner_active_pause_until_ts = 0.0
                    self._planner_active_pause_ref_kw = 0.0
                    self._planner_underpower_streak = 0
                    self._last_charge_timer_day = today_str
                    self._persist_runtime_timers_async()
                    repeat_mode = str(self.storage.settings.get("charge_plan_repeat", "once") or "once")
                    self._log_charge_planner_event(
                        "target_reached",
                        "done",
                        (
                            f"Ziel-SoC ({plan.get('targetSoc')} %) erreicht (Wiederholung: {repeat_mode})"
                            if self._is_de_lang()
                            else f"Target SoC ({plan.get('targetSoc')}%) reached (repeat: {repeat_mode})"
                        ),
                        now_dt=local_now,
                    )
                    if repeat_mode == "once":
                        await self.storage.async_set_setting("charge_timer_active", False)
                    self.notify_listeners()
                else:
                    self._planner_waiting_plug_logged = False

                    # Optional automatic 5.5 kW switching if vehicle supports SENSOR_CHARGE_REDUCED
                    if (
                        self.storage.settings.get("charge_plan_auto_reduce_ac")
                        and self.capabilities.get("charge_reduced")
                    ):
                        want_reduced = float(plan.get("recommendedKw") or 11.0) <= 6.0
                        cur_reduced = self.is_reduced_ac_active()
                        if cur_reduced is not None and cur_reduced != want_reduced:
                            await self.async_set_reduced_ac(want_reduced, reason=f"plan:{plan.get('powerReason')}")

                    if phase == "paused_waiting":
                        self._planner_retry_state = None
                        self._planner_underpower_streak = 0
                        is_new_pause = self._planner_active_pause_until_ts <= now_ts
                        if self.is_charging() and self.capabilities.get("charge_pause"):
                            if now_ts - self._planner_last_pause_cmd_ts >= 180.0:
                                self._planner_last_pause_cmd_ts = now_ts
                                pause_end_ts = float(plan.get("startTs") or 0) / 1000.0
                                self._smart_charge_paused_for_ts = pause_end_ts
                                if is_new_pause:
                                    same_dep_tick = self._planner_pause_dep_key == dep_key
                                    self._planner_pause_count = min(2, (self._planner_pause_count if same_dep_tick else 0) + 1)
                                    self._planner_pause_dep_key = dep_key
                                    self._planner_active_pause_until_ts = pause_end_ts
                                    self._planner_active_pause_ref_kw = float(plan.get("refKw") or 0.0)
                                    self._planner_resume_soc = None
                                    self._planner_resume_ts = 0.0
                                self._persist_runtime_timers_async()
                                await self._pause_charging()
                                evt_name = "quiet_pause_2_start" if self._planner_pause_count == 2 else "quiet_pause_start"
                                self._log_charge_planner_event(
                                    evt_name,
                                    phase,
                                    (
                                        f"Laden pausiert bis {plan.get('startTime')} (Pause {self._planner_pause_count}/2 · ref {self._planner_active_pause_ref_kw:.1f} kW)"
                                        if self._is_de_lang()
                                        else f"Charging paused until {plan.get('startTime')} (pause {self._planner_pause_count}/2 · ref {self._planner_active_pause_ref_kw:.1f} kW)"
                                    ),
                                    now_dt=local_now,
                                )
                                self.notify_listeners()
                        elif not self.is_charging() and is_new_pause:
                            pause_end_ts = float(plan.get("startTs") or 0) / 1000.0
                            same_dep_tick = self._planner_pause_dep_key == dep_key
                            self._planner_pause_count = min(2, max(1, (self._planner_pause_count if same_dep_tick else 0) + 1))
                            self._planner_pause_dep_key = dep_key
                            self._planner_active_pause_until_ts = pause_end_ts
                            self._planner_active_pause_ref_kw = float(plan.get("refKw") or 0.0)
                            self._planner_resume_soc = None
                            self._planner_resume_ts = 0.0
                            self._persist_runtime_timers_async()
                            evt_name = "quiet_pause_2_start" if self._planner_pause_count == 2 else "quiet_pause_start"
                            self._log_charge_planner_event(
                                evt_name,
                                phase,
                                (
                                    f"Ruhefenster aktiv bis {plan.get('startTime')} (Pause {self._planner_pause_count}/2 · ref {self._planner_active_pause_ref_kw:.1f} kW)"
                                    if self._is_de_lang()
                                    else f"Rest window active until {plan.get('startTime')} (pause {self._planner_pause_count}/2 · ref {self._planner_active_pause_ref_kw:.1f} kW)"
                                ),
                                now_dt=local_now,
                            )
                            self.notify_listeners()
                    else:
                        # Active window: phase1_reserve, phase2_charging, or continuous
                        if self.is_charging():
                            if self._planner_retry_state and not self._planner_retry_state.get("verified"):
                                live_kw = self.get_charge_power_kw()
                                self._log_charge_planner_event(
                                    "resume_verified",
                                    phase,
                                    (
                                        f"Ladevorgang läuft stabil mit {live_kw:.1f} kW"
                                        if self._is_de_lang()
                                        else f"Charging running steadily at {live_kw:.1f} kW"
                                    ),
                                    now_dt=local_now,
                                )
                                self._planner_retry_state = None
                                self.notify_listeners()
                            # Underpower detection (5 consecutive minutes with >= 15 min predicted delay)
                            if (
                                int(plan.get("lateMin") or 0) >= 15
                                and self._active_charge is not None
                                and (now_ts - float(self._active_charge.get("start_ts") or now_ts)) >= 300.0
                            ):
                                self._planner_underpower_streak += 1
                                if (
                                    self._planner_underpower_streak >= 5
                                    and dep_key
                                    and self._planner_underpower_notified_dep != dep_key
                                ):
                                    self._planner_underpower_notified_dep = dep_key
                                    msg = (
                                        (
                                            f"Ladeleistung nur {plan.get('refKw')} kW – Ziel {plan.get('targetSoc')} % erst ca. "
                                            f"{plan.get('endTime')} Uhr (bis {plan.get('depTime')} ca. {plan.get('reachableSocAtDep')} %)."
                                        )
                                        if self._is_de_lang()
                                        else (
                                            f"Charging power only {plan.get('refKw')} kW – target {plan.get('targetSoc')}% approx. "
                                            f"{plan.get('endTime')} (approx. {plan.get('reachableSocAtDep')}% by {plan.get('depTime')})."
                                        )
                                    )
                                    self._log_charge_planner_event("underpower_warning", phase, msg, now_dt=local_now)
                                    await self._async_send_notify(f"EV Cockpit: {self.vehicle_name}", msg, sheet="charge", tab="plan")
                            else:
                                self._planner_underpower_streak = 0
                        else:
                            self._planner_underpower_streak = 0
                            wd = self._planner_retry_state
                            if wd is None or wd.get("phase") != phase:
                                self._smart_charge_paused_for_ts = 0.0
                                self._planner_retry_state = {
                                    "attempt": 1,
                                    "last_cmd_ts": now_ts,
                                    "phase": phase,
                                    "failed": False,
                                    "verified": False,
                                }
                                await self._control_entity(self.sensors.get(SENSOR_CHARGE_SWITCH, ""), True)
                                self._log_charge_planner_event(
                                    f"{phase}_start",
                                    phase,
                                    (
                                        f"Startbefehl gesendet (Versuch 1/3 · Ziel {plan.get('targetSoc')} %)"
                                        if self._is_de_lang()
                                        else f"Start command sent (attempt 1/3 · target {plan.get('targetSoc')}%)"
                                    ),
                                    now_dt=local_now,
                                )
                                self.notify_listeners()
                            elif (not wd.get("failed")) and (now_ts - float(wd.get("last_cmd_ts") or 0.0) >= 180.0):
                                attempt = int(wd.get("attempt") or 1)
                                if attempt < 3:
                                    wd["attempt"] = attempt + 1
                                    wd["last_cmd_ts"] = now_ts
                                    ref_eid = self.sensors.get(SENSOR_REFRESH)
                                    if ref_eid:
                                        await self._control_entity(ref_eid, True)
                                    await self._control_entity(self.sensors.get(SENSOR_CHARGE_SWITCH, ""), True)
                                    self._log_charge_planner_event(
                                        "resume_retry",
                                        phase,
                                        (
                                            f"Laden noch inaktiv – erneuter Startbefehl (Versuch {wd['attempt']}/3)"
                                            if self._is_de_lang()
                                            else f"Charging still inactive – retrying start command (attempt {wd['attempt']}/3)"
                                        ),
                                        now_dt=local_now,
                                    )
                                    self.notify_listeners()
                                else:
                                    wd["failed"] = True
                                    self._log_charge_planner_event(
                                        "resume_failed",
                                        phase,
                                        (
                                            "Laden konnte nach 3 Versuchen nicht gestartet werden (ggf. Ladesäule neu freischalten)"
                                            if self._is_de_lang()
                                            else "Charging could not be started after 3 attempts (re-authorize the charger if needed)"
                                        ),
                                        now_dt=local_now,
                                    )
                                    await self._async_send_notify(
                                        f"EV Cockpit: {self.vehicle_name}",
                                        (
                                            f"Geplantes Laden konnte bei {round(soc or 0)} % nicht gestartet werden (ggf. öffentliche Säule neu freischalten)."
                                            if self._is_de_lang()
                                            else f"Scheduled charging could not start at {round(soc or 0)}% (re-authorize the public charger if needed)."
                                        ),
                                        sheet="charge",
                                        tab="plan",
                                    )
                                    self.notify_listeners()

        # 4. Pre-full alert on public chargers (warns X min before reaching target limit)
        pre_full_min = int(self.storage.settings.get("charge_plan_pre_full_alert_min", 15) or 0)
        if (
            pre_full_min > 0
            and self._active_charge is not None
            and self.is_charging()
            and not self.is_at_home()
            and soc is not None
        ):
            sess_ts = float(self._active_charge.get("start_ts") or self._active_charge.get("ts") or 0.0)
            target_soc_pub = self._get_effective_planner_target_soc()
            live_kw_pub = self.get_charge_power_kw()
            if (
                sess_ts > 0
                and self._planner_pre_full_notified_session_ts != sess_ts
                and soc < target_soc_pub - 0.5
                and live_kw_pub >= 1.2
            ):
                rem_kwh = max(0.0, (target_soc_pub - soc) / 100.0 * self.battery_capacity_kwh)
                rem_min = (rem_kwh / live_kw_pub) * 60.0
                if 2.0 <= rem_min <= float(pre_full_min):
                    self._planner_pre_full_notified_session_ts = sess_ts
                    self._log_charge_planner_event(
                        "pre_full_alert",
                        "public_alert",
                        (
                            f"Öffentliche Säule erreicht ~{round(target_soc_pub)} % in ~{round(rem_min)} Min."
                            if self._is_de_lang()
                            else f"Public charger reaches ~{round(target_soc_pub)}% in ~{round(rem_min)} min."
                        ),
                        now_dt=local_now,
                    )
                    await self._async_send_notify(
                        f"EV Cockpit: {self.vehicle_name}",
                        (
                            f"Ladelimit ({round(target_soc_pub)} %) in ca. {round(rem_min)} Min. erreicht – ggf. umparken oder Limit erhöhen."
                            if self._is_de_lang()
                            else f"Charge limit ({round(target_soc_pub)}%) reached in approx. {round(rem_min)} min – move car or raise limit."
                        ),
                        sheet="charge",
                        tab="plan",
                    )

    async def _async_check_wrapped_notifications(self, local_now: datetime) -> None:
        entry = getattr(self, "entry", None)
        merged = {**(entry.data if entry else {}), **(entry.options if entry else {})}
        if not bool(merged.get(CONF_WRAPPED_NOTIFY, DEFAULT_WRAPPED_NOTIFY)):
            return
        seen = list(self.storage.settings.get("wrapped_notified_keys") or [])
        sched = evaluate_wrapped_schedule(local_now, self.storage.trips, self.storage.charges, notified_keys=seen)
        push = sched.get("push")
        if not push:
            return
        raw_lang = str(getattr(self.hass.config, "language", "en") or "en").strip().lower()[:2]
        lang = raw_lang if raw_lang in ("de", "en", "fr", "es", "pt") else "en"
        p = str(push["period"])
        is_year = push["mode"] == "year"
        is_prev = bool(push.get("is_preview"))
        if is_year and is_prev:
            copy = {
                "de": (f"Dein EV-Jahr {p} (Vorschau)", "Dein persönlicher Jahresrückblick mit Quiz & Vergleichen ist bereit."),
                "en": (f"Your EV Year {p} (Preview)", "Your personal year in review with quizzes & benchmarks is ready."),
                "fr": (f"Votre année EV {p} (Aperçu)", "Votre rétrospective annuelle avec quiz et comparatifs est prête."),
                "es": (f"Tu año EV {p} (Avance)", "Tu resumen anual con quiz y comparativas está listo."),
                "pt": (f"O seu ano EV {p} (Prévia)", "O seu resumo anual com quiz e comparações está pronto."),
            }[lang]
        elif is_year:
            copy = {
                "de": (f"Dein finales EV-Jahr {p}", "Alle Fahrten bis 31.12. sind drin – entdecke dein Jahres-Wrapped!"),
                "en": (f"Your Final EV Year {p}", "Every drive through Dec 31 is included – explore your Wrapped!"),
                "fr": (f"Votre année EV {p} finale", "Tous vos trajets jusqu'au 31/12 sont inclus – découvrez votre bilan !"),
                "es": (f"Tu año EV {p} final", "Todos los viajes hasta el 31/12 están incluidos – ¡mira tu resumen!"),
                "pt": (f"O seu ano EV {p} final", "Todas as viagens até 31/12 incluídas – veja o seu resumo!"),
            }[lang]
        else:
            copy = {
                "de": (f"Dein Monatsrückblick {p}", "Kurz & kompakt: Strecke, Verbrauch, Laden & Highlights in 3 Slides."),
                "en": (f"Your Monthly Recap {p}", "Short & crisp: distance, efficiency, charging & highlights in 3 slides."),
                "fr": (f"Votre bilan du mois {p}", "Compact : distance, conso, recharge et temps forts en 3 slides."),
                "es": (f"Tu resumen mensual {p}", "Compacto: distancia, consumo, carga y destacados en 3 slides."),
                "pt": (f"O seu resumo mensal {p}", "Compacto: distância, consumo, carga e destaques em 3 slides."),
            }[lang]

        tag = f"ev_cockpit_wrapped_{self.entry.entry_id[:8]}"
        sent = await self._async_send_notify(
            copy[0],
            copy[1],
            {"tag": tag, "notification_icon": "mdi:creation"},
            sheet="wrapped",
            tab=f"{push['mode']}:{p}",
        )
        if sent:
            seen.append(str(push["key"]))
            self.storage.settings["wrapped_notified_keys"] = seen[-24:]
            await self.storage.async_save()

    async def _async_check_window_rain_alert(self, local_now: datetime) -> None:
        entry = getattr(self, "entry", None)
        merged = {**(entry.data if entry else {}), **(entry.options if entry else {})}
        if not bool(merged.get(CONF_WINDOW_RAIN_ALERT, DEFAULT_WINDOW_RAIN_ALERT)):
            return
        vs = self._build_vehicle_status_payload() if hasattr(self, "_build_vehicle_status_payload") else {}
        diag = vs.get("car_diagram") or {}
        now_ts = local_now.timestamp()
        last_ts = float(getattr(self, "_last_window_rain_alert_ts", 0.0) or 0.0)
        if not should_send_window_rain_alert(
            bool(diag.get("any_window_open")),
            self.is_ignition_on(),
            bool(diag.get("rain_risk")),
            last_alert_ts=last_ts,
            now_ts=now_ts,
        ):
            return
        raw_lang = str(getattr(self.hass.config, "language", "en") or "en").strip().lower()[:2]
        lang = raw_lang if raw_lang in ("de", "en", "fr", "es", "pt") else "en"
        copy = {
            "de": (f"Regen-Warnung: {self.vehicle_name}", "Ein Fenster oder Schiebedach steht offen, während Regen oder Schnee gemeldet wird!"),
            "en": (f"Rain Alert: {self.vehicle_name}", "A window or sunroof is open while rain or snow is detected!"),
            "fr": (f"Alerte pluie : {self.vehicle_name}", "Une vitre ou le toit ouvrant est ouvert sous la pluie ou la neige !"),
            "es": (f"Alerta de lluvia: {self.vehicle_name}", "Una ventanilla o el techo solar está abierto mientras llueve o nieva."),
            "pt": (f"Alerta de chuva: {self.vehicle_name}", "Uma janela ou teto de abrir está aberto enquanto chove ou neva!"),
        }[lang]
        sent = await self._async_send_notify(
            copy[0],
            copy[1],
            {"tag": f"ev_cockpit_rain_{self.entry.entry_id[:8]}", "notification_icon": "mdi:weather-pouring"},
            sheet="hero",
        )
        if sent:
            self._last_window_rain_alert_ts = now_ts
            self._persist_runtime_timers_async()

    @staticmethod
    def _parse_today_time(local_now: datetime, hhmmss: str) -> datetime | None:
        parts = hhmmss.split(":")
        if len(parts) < 2:
            return None
        try:
            hour = int(parts[0])
            minute = int(parts[1])
            return local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        except ValueError:
            return None
