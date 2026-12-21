import { fmtNum } from "../helpers/format.js";

export const ChargePlannerSheetMixin = (Base) => class extends Base {

  _formatEvccModeLabel(rawMode) {
    const m = String(rawMode || "").trim().toLowerCase();
    if (m === "off") return this._t("evcc_mode_off");
    if (m === "pv" || m === "solar") return this._t("evcc_mode_pv");
    if (m === "minpv" || m === "min+pv" || m === "min+solar") return this._t("evcc_mode_minpv");
    if (m === "smart") return this._t("evcc_mode_smart");
    if (m === "now" || m === "fast") return this._t("evcc_mode_now");
    return String(rawMode || "");
  }

  _updateChargePlanner(patch) {
    if (!this._hass || typeof this._hass.callWS !== "function" || !this._integrationEntry) return;
    const eid = this._integrationEntry.entry_id || this._config?.entry_id || "";
    this._hass
      .callWS({ type: "ev_cockpit/update_charge_planner", entry_id: eid, ...patch })
      .then((res) => {
        if (res && typeof res === "object") {
          this._integrationEntry = res;
          this._renderChargePlannerDetails();
        }
      })
      .catch((err) => console.warn("[ev-hero-card] update_charge_planner failed:", err));
  }

  _toggleReducedAcManual() {
    if (!this._hass || typeof this._hass.callWS !== "function" || !this._integrationEntry) return;
    const eid = this._integrationEntry.entry_id || this._config?.entry_id || "";
    const cur = Boolean(this._integrationEntry?.smart_charge_plan?.reducedAcActive);
    this._hass
      .callWS({ type: "ev_cockpit/toggle_reduced_ac", entry_id: eid, enabled: !cur })
      .then(() => this._loadIntegrationData(true))
      .catch((err) => console.warn("[ev-hero-card] toggle_reduced_ac failed:", err));
  }

  _clearChargePlannerLog() {
    if (!this._hass || typeof this._hass.callWS !== "function" || !this._integrationEntry) return;
    const eid = this._integrationEntry.entry_id || this._config?.entry_id || "";
    this._hass
      .callWS({ type: "ev_cockpit/clear_charge_planner_log", entry_id: eid })
      .then(() => {
        if (this._integrationEntry) this._integrationEntry.charge_planner_log = [];
        this._renderChargePlannerDetails();
      })
      .catch((err) => console.warn("[ev-hero-card] clear_charge_planner_log failed:", err));
  }

  _copyChargePlannerLog(btn) {
    const log = Array.isArray(this._integrationEntry?.charge_planner_log)
      ? this._integrationEntry.charge_planner_log
      : [];
    const text = log
      .map((r) => `${r.date || ""} ${r.time || ""} | ${r.event || ""} [${r.phase || ""}] | SoC=${r.soc ?? "-"}% kW=${r.kw ?? "-"} chg=${r.charging} plug=${r.plugged} | ${r.detail || ""}`)
      .join("\n");
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(text || "No events logged.").catch(() => {});
    }
    if (btn) {
      const orig = btn.textContent;
      btn.textContent = this._t("cp_log_copied");
      setTimeout(() => { btn.textContent = orig; }, 1600);
    }
  }

  _resumeOrStartCharging() {
    const isChg = this._isCharging();
    const pauseId = this._eff("charge_pause_entity");
    const startId = this._eff("charge_switch_entity");
    if (isChg) {
      if (pauseId) this._toggleEntity(pauseId);
      else if (startId) this._toggleEntity(startId);
      return;
    }
    if (this._hass && typeof this._hass.callWS === "function" && this._integrationEntry) {
      const eid = this._integrationEntry.entry_id || this._config?.entry_id || "";
      this._hass
        .callWS({ type: "ev_cockpit/resume_charging", entry_id: eid })
        .then((res) => {
          if (res && typeof res === "object") {
            this._integrationEntry = res;
            this._updateValues();
          }
        })
        .catch(() => {
          if (startId) this._controlStartEntity(startId);
          else if (pauseId) this._toggleEntity(pauseId);
        });
      return;
    }
    if (startId) this._controlStartEntity(startId);
    else if (pauseId) this._toggleEntity(pauseId);
  }

  _controlStartEntity(entityId) {
    if (!entityId) return;
    const domain = entityId.split(".")[0];
    if (domain === "button") this._callService("button", "press", { entity_id: entityId });
    else if (domain === "script") this._callService("script", "turn_on", { entity_id: entityId });
    else if (domain === "switch" || domain === "input_boolean") this._callService(domain, "turn_on", { entity_id: entityId });
    else this._toggleEntity(entityId);
  }

  _renderChargePlannerDetails() {
    const root = this.shadowRoot;
    if (!root) return;
    try {
      const entry = this._integrationEntry;
      const st = entry?.settings || {};
      const plan = entry?.smart_charge_plan || null;
      const smartOn = Boolean(st.home_smart_charge_enabled);
      const homeP = entry?.home_tariff_price;
      const hasBackend = Boolean(entry && !entry.evcc?.active_for_vehicle);

      const timerSubEl = root.getElementById("sh-charge-timer-sub");
      if (timerSubEl) {
        if (smartOn && plan && plan.startTime && plan.endTime && plan.avgPrice != null) {
          const savTxt =
            Number(plan.estSavings) > 0.05
              ? this._t("smart_window_sav", { amt: this._fmtMoney(Number(plan.estSavings), 2) })
              : "";
          timerSubEl.textContent = this._t("smart_window_plan", {
            s: plan.startTime,
            e: plan.endTime,
            rate: this._fmtSubUnitPrice(Number(plan.avgPrice), 1),
            sav: savTxt,
          });
        } else if (smartOn && homeP != null && Number.isFinite(Number(homeP))) {
          timerSubEl.textContent = this._t("smart_tariff_window", {
            rate: this._fmtSubUnitPrice(Number(homeP), 1),
          });
        } else {
          timerSubEl.textContent = this._t("charge_before_dep");
        }
      }

      // Prominent top status banner ("Was macht das Auto/die Logik gerade?")
      const bannerEl = root.getElementById("sh-cp-status-banner");
      const bannerIco = root.getElementById("sh-cp-status-ico");
      const bannerTxt = root.getElementById("sh-cp-status-txt");
      if (bannerEl && bannerTxt) {
        const isChg = this._isCharging();
        const isPlugged = this._isPlugged();
        const timerActive = Boolean(st.charge_timer_active || this._isActive(this._eff("charge_timer_switch")));
        if (hasBackend && plan && timerActive) {
          const ph = String(plan.phase || "continuous");
          const pCount = Number(plan.pauseCount || 0);
          const pMax = Number(plan.maxPauses || 2);
          const climNote = plan.climateSyncActive && plan.climateStartTime ? ` · ${this._t("cp_climate_at", { t: plan.climateStartTime })}` : "";
          const redNote = plan.reducedAcActive ? ` · ${this._t("cp_reduced_active")}` : "";
          const noPauseNote =
            plan.noPauseReason === "gap_too_small"
              ? this._t("cp_no_pause_gap", { gap: plan.idleGapMin ?? 0, min: plan.minPauseGapMin ?? 45 })
              : plan.noPauseReason === "mode_continuous"
              ? this._t("cp_no_pause_mode")
              : plan.noPauseReason === "max_pauses_reached"
              ? this._t("cp_no_pause_max")
              : "";
          let txt = "";
          let isWarn = false;
          if (plan.retryFailed) {
            txt = this._t("cp_restart_failed");
            isWarn = true;
          } else if (ph === "waiting_plug") {
            txt = this._t("cp_plug_in_hint");
            isWarn = true;
          } else if (ph === "done") {
            txt = `${this._t("cp_target_reached", { soc: plan.targetSoc ?? 80 })}${climNote}`;
          } else if (plan.manualOverride) {
            txt = `${this._t("cp_manual_resumed", { soc: plan.targetSoc ?? 80, end: plan.endTime || "--:--" })}${climNote}`;
          } else if (ph === "phase1_reserve") {
            txt = plan.startTime && plan.endTime
              ? this._t("cp_phase1_reserve_next", {
                  soc: plan.phase1StopSoc ?? 40,
                  end: plan.phase1EndTime || "--:--",
                  start: plan.startTime,
                  fin: plan.endTime,
                })
              : this._t("cp_phase1_reserve", { soc: plan.phase1StopSoc ?? 40, end: plan.phase1EndTime || "--:--" });
          } else if (ph === "paused_waiting") {
            const pLbl = pCount > 0 ? ` (${pCount}/${pMax})` : "";
            txt = `${this._t("cp_paused_until", { pl: pLbl, start: plan.startTime || "--:--", end: plan.endTime || "--:--" })}${climNote}`;
          } else if (Number(plan.lateMin || 0) >= 15) {
            txt = this._t("cp_late_charging", { kw: plan.refKw, late: plan.lateMin, soc: plan.reachableSocAtDep ?? plan.targetSoc, dep: plan.depTime });
            isWarn = true;
          } else if (ph === "phase2_charging") {
            const nextP = pCount > 0 && plan.nextPauseSoc ? this._t("cp_next_pause_note", { c: pCount, m: pMax, soc: plan.nextPauseSoc }) : noPauseNote;
            txt = `${this._t("cp_charging_to", { soc: plan.targetSoc ?? 80, end: plan.endTime || "--:--" })}${nextP}${redNote}${climNote}`;
          } else {
            txt = `${this._t("cp_charging_cont", { soc: plan.targetSoc ?? 80, end: plan.endTime || "--:--" })}${noPauseNote}${redNote}${climNote}`;
          }
          bannerTxt.textContent = txt;
          bannerEl.classList.toggle("is-warn", isWarn);
          bannerEl.classList.toggle("is-active", ph !== "paused_waiting" && ph !== "waiting_plug" && !isWarn);
          if (bannerIco) {
            bannerIco.setAttribute("icon", isWarn ? "mdi:alert-outline" : ph === "paused_waiting" ? "mdi:pause-circle-outline" : "mdi:clock-check-outline");
          }
          bannerEl.classList.remove("hidden");
        } else if (isChg || isPlugged) {
          bannerEl.classList.toggle("is-warn", false);
          bannerEl.classList.toggle("is-active", isChg);
          bannerTxt.textContent = isChg
            ? this._t("charging_active")
            : st.ha_charge_limit_active
            ? this._t("cp_paused_limit", { soc: st.ha_charge_limit ?? 80 })
            : this._t("cp_cable_ready");
          if (bannerIco) bannerIco.setAttribute("icon", isChg ? "mdi:lightning-bolt" : "mdi:ev-plug-type2");
          bannerEl.classList.remove("hidden");
        } else {
          bannerEl.classList.add("hidden");
        }
      }

      const quickRow = root.getElementById("sh-cp-quick-row");
      const recPill = root.getElementById("sh-cp-rec-pill");
      const redBtn = root.getElementById("sh-cp-red-btn");
      const climSyncBtn = root.getElementById("sh-cp-climate-sync-btn");
      const hasClimateCap = Boolean(this._eff("climate_entity"));
      const hasRed = Boolean(plan?.reducedAcSupported || this._eff("charge_reduced_entity"));

      if (quickRow) {
        const showRec = Boolean(hasBackend && plan);
        if (recPill) {
          recPill.classList.toggle("hidden", !showRec);
          if (showRec) {
            const rKw = Number(plan.recommendedKw || 11);
            recPill.textContent = rKw === 5.5 ? this._t("cp_rec_55") : rKw === 22 ? this._t("cp_rec_22") : "11 kW optimal";
          }
        }
        if (redBtn) {
          redBtn.classList.toggle("hidden", !hasRed);
          const redOn = Boolean(plan?.reducedAcActive);
          redBtn.classList.toggle("active", redOn);
          redBtn.textContent = redOn ? this._t("cp_reduced_active") : "5.5 kW";
        }
        if (climSyncBtn) {
          climSyncBtn.classList.toggle("hidden", !(entry && hasClimateCap));
          const climSyncOn = Boolean(st.charge_plan_sync_climate);
          climSyncBtn.classList.toggle("active", climSyncOn);
          climSyncBtn.textContent = plan?.climateStartTime ? this._t("cp_climate_at", { t: plan.climateStartTime }) : this._t("cp_precond_btn");
        }
        quickRow.classList.toggle("hidden", !(showRec || hasRed || (entry && hasClimateCap)));
      }

      const advCard = root.getElementById("sh-cp-advanced");
      const advSummary = root.getElementById("sh-cp-adv-summary");
      const ctrlEl = root.getElementById("sh-cp-controls");
      const logCard = root.getElementById("sh-planner-log-details");
      const tiersEl = root.getElementById("sh-cp-tiers");
      const recNote = root.getElementById("sh-cp-rec-note");
      const warnBadge = root.getElementById("sh-cp-warn-badge");
      const warnTxt = root.getElementById("sh-cp-warn-txt");
      const autoRedBtn = root.getElementById("sh-cp-auto-red-btn");
      const autoRedRow = root.getElementById("sh-cp-auto-red-row");

      if (advCard) advCard.classList.toggle("hidden", !entry);
      if (ctrlEl) {
        ctrlEl.classList.toggle("hidden", !entry);
        const rep = String(st.charge_plan_repeat || "once");
        const pauseMode = String(st.charge_plan_pause_mode || "auto");
        const minSoc = Number(st.charge_plan_min_soc || 0);
        const alertMin = Number(st.charge_plan_pre_full_alert_min || 0);
        root.querySelectorAll("[data-cp-repeat]").forEach((b) => b.classList.toggle("active", b.dataset.cpRepeat === rep));
        root.querySelectorAll("[data-cp-pause]").forEach((b) => b.classList.toggle("active", b.dataset.cpPause === pauseMode));
        root.querySelectorAll("[data-cp-minsoc]").forEach((b) => b.classList.toggle("active", Number(b.dataset.cpMinsoc) === minSoc));
        root.querySelectorAll("[data-cp-alert]").forEach((b) => b.classList.toggle("active", Number(b.dataset.cpAlert) === alertMin));
        if (advSummary) {
          const repLbl = rep === "weekdays" ? this._t("cp_rep_weekdays") : rep === "daily" ? this._t("cp_rep_daily") : this._t("cp_rep_once");
          const pLbl = pauseMode === "off" ? this._t("cp_mode_continuous") : pauseMode === "public_stay" ? this._t("cp_mode_public") : this._t("cp_mode_rest");
          const rLbl = minSoc > 0 ? ` · Reserve ${minSoc}%` : "";
          advSummary.textContent = `${repLbl} · ${pLbl}${rLbl}`;
        }
      }
      if (autoRedRow) autoRedRow.classList.toggle("hidden", !hasRed);
      if (autoRedBtn) autoRedBtn.classList.toggle("active", Boolean(st.charge_plan_auto_reduce_ac));

      if (tiersEl) {
        const showTiers = Boolean(hasBackend && plan && plan.tierDurationsMin);
        tiersEl.classList.toggle("hidden", !showTiers);
        if (showTiers) {
          const recKw = Number(plan.recommendedKw || 11);
          const td = plan.tierDurationsMin;
          const tiers = [
            { kw: 5.5, lbl: "5,5 kW", min: td.kw55 },
            { kw: 11, lbl: "11 kW", min: td.kw11 },
            { kw: 22, lbl: "22 kW", min: td.kw22 },
          ];
          tiersEl.innerHTML = tiers
            .map(
              (t) => `<div class="cp-tier ${Math.abs(recKw - t.kw) < 0.6 ? "is-rec" : ""}">
                <span class="cp-tier-kw">${this._escXml(t.lbl)}</span>
                <span class="cp-tier-dur">${t.min > 0 ? this._escXml(this._formatDuration(t.min)) : "0 Min"}</span>
              </div>`
            )
            .join("");
        }
      }

      if (recNote) {
        const showRecNote = Boolean(hasBackend && plan);
        recNote.classList.toggle("hidden", !showRecNote);
        if (showRecNote) {
          const rKeyMap = {
            public_stretch: "cp_rec_public_stretch",
            public_stretch_partial: "cp_rec_public_partial",
            public_optimal: "cp_rec_public_opt",
            time_tight: "cp_rec_time_tight",
            home_tariff: "cp_rec_home_tariff",
            home_efficiency: "cp_rec_home_eff",
          };
          const rKey = rKeyMap[plan.powerReason] || "cp_rec_home_eff";
          let txt = this._t(rKey, { maxSoc: plan.maxReachableSocAt11 ?? 80 });
          if (plan.stretchTargetSoc) {
            txt += ` · ${this._t("cp_stretch_tip", { step: Number(plan.stretchTargetSoc) - Number(plan.targetSoc || 80), target: plan.stretchTargetSoc })}`;
          }
          recNote.textContent = txt;
        }
      }

      if (warnBadge && warnTxt) {
        const isLate = Boolean(hasBackend && plan && Number(plan.lateMin || 0) >= 15);
        const showWarn = Boolean(hasBackend && plan && (plan.idleFeeWarning || plan.retryFailed || isLate));
        warnBadge.classList.toggle("hidden", !showWarn);
        if (plan?.retryFailed) {
          warnTxt.textContent = this._t("cp_restart_failed_short");
        } else if (isLate) {
          warnTxt.textContent = this._t("cp_delay_note", { late: plan.lateMin, soc: plan.reachableSocAtDep ?? plan.targetSoc ?? 80, dep: plan.depTime || "--:--", end: plan.endTime || "--:--" });
        } else if (plan?.idleFeeWarning) {
          warnTxt.textContent = this._t("cp_idle_fee_warn", { h: st.charge_plan_public_idle_limit_h ?? 4 });
        }
      }

      if (logCard) {
        const log = Array.isArray(entry?.charge_planner_log) ? entry.charge_planner_log : [];
        logCard.classList.toggle("hidden", !entry);
        const titleEl = root.getElementById("sh-cp-log-title");
        const countEl = root.getElementById("sh-cp-log-count");
        const listEl = root.getElementById("sh-cp-log-list");
        if (titleEl) titleEl.textContent = this._t("cp_log_title");
        if (countEl) countEl.textContent = String(log.length);
        if (listEl) {
          if (!log.length) {
            listEl.innerHTML = `<div class="sheet-sub">${this._escXml(this._t("cp_log_empty"))}</div>`;
          } else {
            listEl.innerHTML = log
              .slice(0, 50)
              .map(
                (r) => `<div class="cp-log-row">
                  <div class="cp-log-top">
                    <span>${this._escXml(r.time || "")} · ${this._escXml(r.event || "")} (${this._escXml(r.phase || "")})</span>
                    <span>${r.soc != null ? this._escXml(String(r.soc)) + " %" : "–"} · ${this._escXml(String(r.kw ?? 0))} kW</span>
                  </div>
                  <div class="cp-log-detail">${this._escXml(r.detail || "")}</div>
                </div>`
              )
              .join("");
          }
        }
      }
    } catch (err) {
      console.warn("EV Cockpit: charge planner render failed:", err);
    }
  }

  _renderEvccCard() {
    const root = this.shadowRoot;
    const card = root?.getElementById("sh-evcc-card");
    if (!card) return;
    const evcc = this._integrationEntry?.evcc;
    if (!evcc || !evcc.configured) {
      card.classList.add("hidden");
      return;
    }
    card.classList.remove("hidden");

    // Read freshest live states directly from hass when entity IDs are known
    const modeEntity = evcc.mode_entity || "";
    const modeObj = modeEntity ? this._getStateObj(modeEntity) : null;
    const curMode = modeObj ? String(modeObj.state || "") : String(evcc.mode || "");
    const modeOpts =
      Array.isArray(modeObj?.attributes?.options) && modeObj.attributes.options.length
        ? modeObj.attributes.options.map(String)
        : Array.isArray(evcc.mode_options)
        ? evcc.mode_options
        : [];

    const badgeEl = root.getElementById("sh-evcc-badge");
    if (badgeEl) {
      const parts = [];
      if (evcc.paused) parts.push(`${this._ico("mdi:pause-circle-outline", "tone-warn")}${this._escXml(this._t("evcc_pv_pause"))}`);
      else if (evcc.charging) parts.push(this._escXml(this._t("charging_short")));
      else if (evcc.connected) parts.push(this._escXml(this._t("plugged")));
      if (evcc.plan_active) parts.push(this._escXml(this._t("evcc_plan_active")));
      if (evcc.solar_pct != null && Number.isFinite(Number(evcc.solar_pct)) && Number(evcc.session_kwh) > 0.05) {
        parts.push(`${this._ico("mdi:white-balance-sunny", "tone-warn")}${Math.round(Number(evcc.solar_pct))} %`);
      }
      badgeEl.innerHTML = parts.length ? parts.join(" · ") : this._escXml(this._formatEvccModeLabel(curMode) || "EVCC");
    }

    const modeRow = root.getElementById("sh-evcc-modes");
    if (modeRow) {
      if (modeOpts.length && modeEntity) {
        modeRow.classList.remove("hidden");
        modeRow.innerHTML = modeOpts
          .map(
            (opt) =>
              `<button type="button" class="evcc-mode-btn ${opt.toLowerCase() === curMode.toLowerCase() ? "active" : ""}" data-evcc-mode="${this._escXml(opt)}">${this._escXml(this._formatEvccModeLabel(opt))}</button>`
          )
          .join("");
        modeRow.querySelectorAll(".evcc-mode-btn").forEach((btn) => {
          btn.addEventListener("click", () => {
            const targetOpt = btn.dataset.evccMode;
            if (!targetOpt || !modeEntity) return;
            this._callService("select", "select_option", { entity_id: modeEntity, option: targetOpt });
            setTimeout(() => this._loadIntegrationData(true), 700);
          });
        });
      } else {
        modeRow.classList.add("hidden");
      }
    }

    // Live Solar Share bar
    const solarWrap = root.getElementById("sh-evcc-solar-wrap");
    const solPct = evcc.solar_pct != null && Number.isFinite(Number(evcc.solar_pct)) ? Number(evcc.solar_pct) : null;
    const sesKwh = evcc.session_kwh != null && Number.isFinite(Number(evcc.session_kwh)) ? Number(evcc.session_kwh) : 0;
    if (solarWrap) {
      if (solPct !== null && (evcc.connected || sesKwh > 0.05)) {
        solarWrap.classList.remove("hidden");
        const solKwh = sesKwh * (solPct / 100);
        const gridKwh = Math.max(0, sesKwh - solKwh);
        root.getElementById("sh-evcc-solar-fill").style.width = `${Math.max(0, Math.min(100, solPct))}%`;
        const splitText =
          sesKwh > 0.05
            ? this._t("evcc_solar_split", { sol: fmtNum(solKwh, 1), grid: fmtNum(gridKwh, 1) })
            : this._t("evcc_solar_share", { pct: Math.round(solPct) });
        const costPart =
          evcc.session_cost != null && Number.isFinite(Number(evcc.session_cost)) && sesKwh > 0.05
            ? ` · ${this._fmtMoney(Number(evcc.session_cost), 2)}`
            : "";
        root.getElementById("sh-evcc-solar-text").textContent = `${splitText}${costPart}`;
      } else {
        solarWrap.classList.add("hidden");
      }
    }

    // Optional EVCC Target SoC & Phases row
    const metaRow = root.getElementById("sh-evcc-meta-row");
    if (metaRow) {
      const metaParts = [];
      const limEntity = evcc.limit_soc_entity || "";
      const limVal = limEntity ? this._getNumber(limEntity, evcc.limit_soc) : evcc.limit_soc;
      if (limVal != null && Number.isFinite(Number(limVal))) {
        metaParts.push(`${this._t("evcc_limit_lbl")}: <b>${Math.round(Number(limVal))} %</b>`);
      }
      const phEntity = evcc.phases_entity || "";
      const phObj = phEntity ? this._getStateObj(phEntity) : null;
      const phCur = phObj ? String(phObj.state || "") : String(evcc.phases || "");
      if (phCur && !["unknown", "unavailable", "none"].includes(phCur.toLowerCase())) {
        metaParts.push(`${this._escXml(this._t("evcc_phases_lbl"))}: <b>${this._escXml(phCur)}</b>`);
      }
      if (evcc.active_for_vehicle) {
        metaParts.push(this._t("evcc_controls_home"));
      }
      if (metaParts.length) {
        metaRow.classList.remove("hidden");
        metaRow.innerHTML = metaParts.join(" · ");
      } else {
        metaRow.classList.add("hidden");
      }
    }
  }

  _renderChargeSheet() {
    const root = this.shadowRoot;
    const isPlan = this._chargeTab === "plan";
    const isStats = this._chargeTab === "stats";
    const isHist = !isPlan && !isStats;

    root.querySelectorAll("#charge-tabs .seg-tab").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === this._chargeTab);
    });
    root.getElementById("charge-pane-plan").classList.toggle("hidden", !isPlan);
    const statsPane = root.getElementById("charge-pane-stats");
    if (statsPane) statsPane.classList.toggle("hidden", !isStats);
    root.getElementById("charge-pane-history").classList.toggle("hidden", !isHist);
    if (isStats) {
      this._renderChargeStatsPane();
      return;
    }
    if (isPlan) {
      this._renderChargePlannerDetails();
      this._renderEvccCard();
      this._renderLiveChargeSection();
      return;
    }

    const badge = root.getElementById("charge-source-badge");
    if (this._chargesSource === "integration") {
      badge.textContent = this._t("src_charges_int");
      badge.classList.remove("hidden");
    } else if (this._chargesSource === "json") {
      badge.textContent = this._t("src_charges_json");
      badge.classList.remove("hidden");
    } else if (this._chargesSource === "ha_history") {
      badge.textContent = this._t("src_charges_ha");
      badge.classList.remove("hidden");
    } else if (this._chargesSource === "demo") {
      badge.textContent = this._t("src_charges_demo");
      badge.classList.remove("hidden");
    } else {
      badge.classList.add("hidden");
    }

    const hasIntegrationBackend = Boolean(this._integrationEntry || this._config.entry_id);
    const canMergeCharges =
      (this._chargesSource === "integration" || (hasIntegrationBackend && this._chargesSource === "ha_history")) &&
      this._charges.length >= 2;
    const cmToggle = root.getElementById("charge-merge-toggle");
    const cmBar = root.getElementById("charge-merge-bar");
    const cmConfirm = root.getElementById("charge-merge-confirm");
    const cmConfirmLbl = root.getElementById("charge-merge-confirm-lbl");
    const cmErrEl = root.getElementById("charge-merge-error");
    if (!canMergeCharges && this._chargeMergeMode) {
      this._chargeMergeMode = false;
      this._chargeMergeSelectedIds.clear();
      this._chargeMergeError = "";
    }
    if (cmToggle) {
      cmToggle.classList.toggle("hidden", !canMergeCharges);
      cmToggle.classList.toggle("active", this._chargeMergeMode);
    }
    if (cmBar) cmBar.classList.toggle("hidden", !this._chargeMergeMode);
    if (cmErrEl) {
      cmErrEl.textContent = this._chargeMergeError || "";
      cmErrEl.classList.toggle("hidden", !this._chargeMergeError);
    }
    const cmSelCount = this._chargeMergeSelectedIds.size;
    if (cmConfirm) cmConfirm.disabled = cmSelCount < 2;
    if (cmConfirmLbl) cmConfirmLbl.textContent = this._t("charge_merge_confirm_btn", { n: Math.max(2, cmSelCount) });

    root.querySelectorAll("#charge-view-toggle .mini-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === this._chargeView);
    });
    const showCal = this._chargeView === "calendar" && !this._chargeMergeMode;
    root.getElementById("charge-cal-wrap").classList.toggle("hidden", !showCal);
    root.getElementById("charge-list-wrap").classList.toggle("hidden", showCal);

    if (showCal) {
      this._renderChargeCalendar();
    } else {
      this._renderChargeList(root.getElementById("charge-list-items"), this._charges);
    }
    this._onSheetRenderedMotion("sheet-charge", `${this._chargeTab}|${this._chargeView}|${this._chargeStatsPeriodMode}|${this._chargeStatsMonth}|${this._chargeStatsYear}`);
  }
};
