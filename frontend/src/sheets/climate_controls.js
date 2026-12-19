export const ClimateControlsMixin = (Base) => class extends Base {

  _getClimateRuntimeInfo() {
    const rt = this._integrationEntry?.climate_stats?.runtime || null;
    if (rt && typeof rt === "object") return rt;
    return null;
  }

  _renderClimateRuntimeAndCamping() {
    const root = this.shadowRoot;
    if (!root) return;
    const rt = this._getClimateRuntimeInfo();
    const climateId = this._eff("climate_entity");
    const climateStatusId = this._eff("climate_status_entity");
    const climateOn = this._isClimateActive();
    const campOn = this._isActive(this._eff("camp_mode_entity"));
    const climateTemp = this._getClimateTemperature();
    const hasBackend = Boolean(this._integrationEntry?.entry_id && typeof this._hass?.callWS === "function");

    const effRem = rt && Number.isFinite(Number(rt.effective_remaining_min)) && Number(rt.effective_remaining_min) > 0
      ? Math.max(1, Math.round(Number(rt.effective_remaining_min)))
      : null;
    const runUntilHhmm = rt?.run_until_hhmm || "";
    const hasRunTarget = Boolean(rt?.run_until_ts && Number(rt.run_until_ts) > Date.now());
    const smartAuto = Boolean(rt?.has_status_sensor || rt?.has_remaining_sensor || climateStatusId || this._eff("climate_remaining_entity"));

    // Enrich Hero climate tile subtitle & sheet header with live remaining / target time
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

    // Normal climate runtime / target-time / extend card
    const rtCard = root.getElementById("sh-climate-runtime-card");
    if (rtCard) {
      const showRt = Boolean((climateId || climateStatusId) && hasBackend && !campOn);
      rtCard.classList.toggle("hidden", !showRt);
      if (showRt) {
        const remEl = root.getElementById("sh-clim-rem-val");
        if (remEl) {
          if (hasRunTarget && effRem !== null) {
            remEl.textContent = `${this._t("clim_left_short", { m: effRem })} · ${this._t("clim_until_short", { t: runUntilHhmm })}`;
          } else if (effRem !== null) {
            remEl.textContent = this._t("clim_left_short", { m: effRem });
          } else {
            remEl.textContent = this._t("clim_rt_none");
          }
        }
        const untilInp = root.getElementById("sh-clim-until-input");
        if (untilInp && root.activeElement !== untilInp) {
          untilInp.value = runUntilHhmm || "";
        }
        const clearBtn = root.getElementById("sh-clim-until-clear");
        if (clearBtn) clearBtn.classList.toggle("hidden", !hasRunTarget);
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
      const showCampDur = Boolean(this._eff("camp_mode_entity") && (campDurId || hasBackend));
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

    // Fallback interval hint when smart status/remaining sensors are active
    const ivWrap = root.getElementById("sh-camp-interval-wrap");
    if (ivWrap && smartAuto) {
      const ivKicker = ivWrap.querySelector(".sheet-kicker");
      if (ivKicker) ivKicker.textContent = this._t("camp_fallback_interval");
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
