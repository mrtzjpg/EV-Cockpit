export const ClimateControlsMixin = (Base) => class extends Base {

  _getClimateRuntimeInfo() {
    const rt = this._integrationEntry?.climate_stats?.runtime || null;
    if (rt && typeof rt === "object") return rt;
    return null;
  }

  _setClimateTab(tab) {
    const root = this.shadowRoot;
    if (!root) return;
    this._climateTab = tab === "plan" ? "plan" : "control";
    root.querySelectorAll("#climate-tabs .seg-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.climtab === this._climateTab);
    });
    const pCtrl = root.getElementById("climate-pane-control");
    const pPlan = root.getElementById("climate-pane-plan");
    if (pCtrl) pCtrl.classList.toggle("hidden", this._climateTab !== "control");
    if (pPlan) pPlan.classList.toggle("hidden", this._climateTab !== "plan");
    const sheet = root.getElementById("sheet-climate");
    if (sheet && typeof this._syncSlidePills === "function") {
      this._syncSlidePills(sheet);
    }
  }

  _renderClimateRuntimeAndCamping() {
    const root = this.shadowRoot;
    if (!root) return;
    const rt = this._getClimateRuntimeInfo();
    const climateId = this._eff("climate_entity");
    const climateStatusId = this._eff("climate_status_entity");
    const climateTempId = this._eff("climate_temp_entity");
    const climateTimerSwId = this._eff("climate_timer_switch");
    const climateTimerTimeId = this._eff("climate_timer_time");
    const campModeId = this._eff("camp_mode_entity");
    const climateOn = this._isClimateActive();
    const campOn = this._isActive(campModeId);
    const climateTimerOn = this._isActive(climateTimerSwId);
    const climateTemp = this._getClimateTemperature();
    const hasTemp = Boolean(climateTempId) || (Boolean(climateId) && climateId.startsWith("climate."));
    const hasPlan = Boolean(climateTimerSwId || climateTimerTimeId || campModeId);
    const hasBackend = Boolean(this._integrationEntry?.entry_id && typeof this._hass?.callWS === "function");

    const effRem = rt && Number.isFinite(Number(rt.effective_remaining_min)) && Number(rt.effective_remaining_min) > 0
      ? Math.max(1, Math.round(Number(rt.effective_remaining_min)))
      : null;
    const runUntilHhmm = rt?.run_until_hhmm || "";
    const hasRunTarget = Boolean(rt?.run_until_ts && Number(rt.run_until_ts) > Date.now());
    const smartAuto = Boolean(rt?.has_status_sensor || rt?.has_remaining_sensor || climateStatusId || this._eff("climate_remaining_entity"));

    // Tabs visibility & active status indicator dot
    const tabsEl = root.getElementById("climate-tabs");
    if (tabsEl) tabsEl.classList.toggle("hidden", !hasPlan);
    const activeTab = hasPlan && this._climateTab === "plan" ? "plan" : "control";
    this._climateTab = activeTab;
    root.querySelectorAll("#climate-tabs .seg-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.climtab === activeTab);
    });
    const pCtrl = root.getElementById("climate-pane-control");
    const pPlan = root.getElementById("climate-pane-plan");
    if (pCtrl) pCtrl.classList.toggle("hidden", activeTab !== "control");
    if (pPlan) pPlan.classList.toggle("hidden", activeTab !== "plan");
    const planDot = root.getElementById("sh-clim-plan-dot");
    if (planDot) {
      planDot.classList.toggle("hidden", !(campOn || climateTimerOn));
      planDot.classList.toggle("is-camp", campOn);
    }

    // Enrich Hero climate tile subtitle & sheet header with live remaining / target time
    const remParts = [];
    if (effRem !== null) remParts.push(this._t("clim_left_short", { m: effRem }));
    if (runUntilHhmm) remParts.push(this._t("clim_until_short", { t: runUntilHhmm }));
    const remBadge = runUntilHhmm
      ? this._t("clim_until_short", { t: runUntilHhmm })
      : effRem !== null
      ? this._t("clim_left_short", { m: effRem })
      : "";
    if (climateOn && !campOn && remBadge) {
      const climateSub = root.getElementById("climate-sub");
      if (climateSub) {
        climateSub.textContent = climateTemp != null ? `${this._fmtTemp(climateTemp)} · ${remBadge}` : remBadge;
      }
      const shStatus = root.getElementById("sh-climate-status");
      if (shStatus) {
        shStatus.textContent =
          climateTemp != null
            ? `${this._t("climate_active_target", { temp: this._fmtTemp(climateTemp) })} · ${remBadge}`
            : `${this._t("climate_running")} · ${remBadge}`;
      }
    }

    // Unified Hero card state & banners
    const showRt = Boolean((climateId || climateStatusId) && hasBackend && !campOn);
    const heroCard = root.getElementById("sh-clim-hero-card");
    if (heroCard) {
      heroCard.classList.toggle("hidden", !(climateId || hasTemp || showRt || campOn));
      heroCard.classList.toggle("is-climate-active", climateOn && !campOn);
    }

    const campBanner = root.getElementById("sh-clim-camp-banner");
    if (campBanner) {
      campBanner.classList.toggle("hidden", !campOn);
      const cbText = root.getElementById("sh-clim-camp-banner-text");
      if (cbText && campOn) {
        cbText.textContent = rt?.camping_end_hhmm
          ? `${this._t("clim_camp_banner")} · ${this._t("clim_until_short", { t: rt.camping_end_hhmm })}`
          : this._t("clim_camp_banner");
      }
    }

    const liveBanner = root.getElementById("sh-clim-live-banner");
    if (liveBanner) {
      const showLive = Boolean(climateOn && !campOn);
      liveBanner.classList.toggle("hidden", !showLive);
      if (showLive) {
        const liveText = root.getElementById("sh-clim-live-text");
        if (liveText) {
          liveText.textContent = remParts.length
            ? `${this._t("clim_live_running")} · ${remParts.join(" · ")}`
            : this._t("clim_live_running");
        }
        const extRow = root.getElementById("sh-clim-extend-row");
        if (extRow) extRow.classList.toggle("hidden", !hasBackend);
        const clearBtn = root.getElementById("sh-clim-until-clear");
        if (clearBtn) clearBtn.classList.toggle("hidden", !hasRunTarget);
      }
    }

    // Contextual runtime / target-time controls
    const rtCard = root.getElementById("sh-climate-runtime-card");
    if (rtCard) {
      rtCard.classList.toggle("hidden", !showRt);
      if (showRt) {
        const offWrap = root.getElementById("sh-clim-rt-off-wrap");
        if (offWrap) offWrap.classList.toggle("hidden", climateOn);
        const untilToggle = root.getElementById("sh-clim-until-toggle");
        if (untilToggle) untilToggle.classList.toggle("active", Boolean(this._climUntilPickerOpen || hasRunTarget));
        const untilRow = root.getElementById("sh-clim-until-row");
        if (untilRow) untilRow.classList.toggle("hidden", !(climateOn || hasRunTarget || this._climUntilPickerOpen));
        const untilInp = root.getElementById("sh-clim-until-input");
        if (untilInp && root.activeElement !== untilInp) {
          untilInp.value = runUntilHhmm || "";
        }
        root.querySelectorAll("#sh-clim-dur-chips .chip-btn").forEach((btn) => {
          const d = Number(btn.dataset.climDur);
          btn.classList.toggle("active", Boolean(hasRunTarget && effRem !== null && Math.abs(effRem - d) <= 2));
        });
      }
    }

    // Camping Mode duration & smart status line
    const campDurWrap = root.getElementById("sh-camp-duration-wrap");
    const campDurId = this._eff("camp_duration_entity");
    const campDurNum = this._getNumber(campDurId, rt ? Number(rt.camping_duration_hours || 0) : 0);
    const curDurH = Number.isFinite(campDurNum) ? Math.max(0, Math.round(campDurNum)) : 0;
    if (campDurWrap) {
      const showCampDur = Boolean(campModeId && (campDurId || hasBackend));
      campDurWrap.classList.toggle("hidden", !showCampDur);
      if (showCampDur) {
        const valEl = root.getElementById("sh-camp-dur-val");
        if (valEl) {
          valEl.textContent =
            campOn && rt?.camping_end_hhmm
              ? `${curDurH} h (${this._t("clim_until_short", { t: rt.camping_end_hhmm })})`
              : curDurH > 0
              ? `${curDurH} h`
              : this._t("camp_dur_unlimited");
        }
        root.querySelectorAll("#sh-camp-dur-chips .chip-btn").forEach((btn) => {
          btn.classList.toggle("active", Number(btn.dataset.campDur) === curDurH);
        });
      }
    }

    if (campOn) {
      const campSub = root.getElementById("sh-camp-sub");
      if (campSub) {
        const bits = [smartAuto ? this._t("camp_auto_smart") : this._t("camp_active_auto")];
        if (rt?.camping_end_hhmm) bits.push(this._t("clim_until_short", { t: rt.camping_end_hhmm }));
        const minSoc = this._getNumber(this._eff("camp_min_soc_entity"), null);
        if (minSoc != null) bits.push(this._t("camp_stop_below", { s: Math.round(minSoc) }));
        campSub.textContent = bits.join(" · ");
      }
    }

    // Collapsible restart/fallback interval
    const ivLbl = root.getElementById("sh-camp-interval-lbl");
    if (ivLbl) {
      ivLbl.textContent = smartAuto ? this._t("clim_smart_fallback_lbl") : this._t("restart_interval");
    }
    const ivDetails = root.getElementById("sh-camp-interval-details");
    if (ivDetails && !ivDetails.dataset.userToggled) {
      ivDetails.dataset.autoSyncing = "1";
      ivDetails.open = !smartAuto;
      delete ivDetails.dataset.autoSyncing;
    }

    const sheet = root.getElementById("sheet-climate");
    if (sheet?.open && typeof this._syncSlidePills === "function") {
      this._syncSlidePills(sheet);
    }
  }

  async _setClimateRuntime(payload) {
    const entryId = this._integrationEntry?.entry_id;
    if (!entryId || !this._hass?.callWS) return;
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/set_climate_runtime",
        entry_id: entryId,
        ...payload,
      });
      if (res?.climate_stats && this._integrationEntry) {
        this._integrationEntry.climate_stats = res.climate_stats;
      }
      this._updateValues();
    } catch (err) {
      console.warn("EV Cockpit set_climate_runtime failed:", err);
    }
  }

  async _setCampingDuration(hours) {
    const campDurId = this._eff("camp_duration_entity");
    if (campDurId) {
      this._setNumberEntity(campDurId, hours);
    }
    const entryId = this._integrationEntry?.entry_id;
    if (!entryId || !this._hass?.callWS) return;
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/set_camping_duration",
        entry_id: entryId,
        duration_hours: hours,
      });
      if (res?.climate_stats && this._integrationEntry) {
        this._integrationEntry.climate_stats = res.climate_stats;
      }
      this._updateValues();
    } catch (err) {
      console.warn("EV Cockpit set_camping_duration failed:", err);
    }
  }
};
