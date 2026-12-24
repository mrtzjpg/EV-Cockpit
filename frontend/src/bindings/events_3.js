export const DomEvents3Mixin = (Base) => class extends Base {
  _bindCostStatsTripAndClimateEvents(root) {
  const ccCostInp = root.getElementById("cc-cost-input");
  const ccCostSave = root.getElementById("cc-cost-save");
  const commitChargeCost = () => {
    if (!this._selectedCharge) return;
    if (this._saveChargeCost(this._selectedCharge, ccCostInp.value)) {
      ccCostSave.textContent = this._t("saved_ok");
      setTimeout(() => {
        if (ccCostSave) ccCostSave.textContent = this._t("save");
      }, 1200);
    }
  };
  ccCostInp.addEventListener("input", () => {
    const v = parseFloat(String(ccCostInp.value).replace(",", "."));
    const kwh = this._selectedCharge?.kwh || 0;
    root.getElementById("cc-cost-rate").textContent =
      Number.isFinite(v) && v >= 0 && kwh > 0 ? `${this._fmtSubUnitPrice(v / kwh, 1)}/kWh` : `– ${this._currency().sub}/kWh`;
  });
  ccCostInp.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      commitChargeCost();
    }
  });
  ccCostSave.addEventListener("click", commitChargeCost);

  const ccKwhInp = root.getElementById("cc-kwh-input");
  const ccKwhSave = root.getElementById("cc-kwh-save");
  if (ccKwhInp && ccKwhSave) {
    const commitChargeKwh = () => {
      if (!this._selectedCharge) return;
      if (this._saveChargeGrossKwh(this._selectedCharge, ccKwhInp.value)) {
        ccKwhSave.textContent = this._t("saved_ok");
        setTimeout(() => {
          if (ccKwhSave) ccKwhSave.textContent = this._t("save");
        }, 1200);
      }
    };
    ccKwhInp.addEventListener("input", () => {
      const g = parseFloat(String(ccKwhInp.value).replace(",", "."));
      const net = this._selectedCharge?.netKwh;
      const prevEl = root.getElementById("cc-kwh-loss-preview");
      if (prevEl && Number.isFinite(g) && g > 0.2 && net > 0.2) {
        prevEl.textContent = this._formatChargeLossNote(g, net, false);
      }
    });
    ccKwhInp.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        commitChargeKwh();
      }
    });
    ccKwhSave.addEventListener("click", commitChargeKwh);
  }

  const aboNameInp = root.getElementById("st-abo-name-input");
  const aboPriceInp = root.getElementById("st-abo-price-input");
  const aboStartInp = root.getElementById("st-abo-start-input");
  const aboEndInp = root.getElementById("st-abo-end-input");
  root.querySelectorAll("#st-abo-type-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._aboFormType = btn.dataset.abotype;
      this._renderStatsSheet();
    });
  });
  const aboFormToggleBtn = root.getElementById("st-abo-form-toggle");
  if (aboFormToggleBtn) {
    aboFormToggleBtn.addEventListener("click", () => {
      this._aboFormOpen = !this._aboFormOpen;
      this._renderStatsSheet();
    });
  }

  const openChgHistBtn = root.getElementById("st-open-charge-history-btn");
  if (openChgHistBtn) {
    openChgHistBtn.addEventListener("click", () => {
      const stDlg = root.getElementById("sheet-stats");
      if (stDlg && stDlg.open) {
        stDlg._skipHistoryBack = true;
        stDlg.close();
      }
      this._chargeTab = "history";
      this._chargeView = "list";
      this._openSheet("sheet-charge");
    });
  }
  const tagOpenCostsBtn = root.getElementById("tag-open-costs-btn");
  if (tagOpenCostsBtn) {
    tagOpenCostsBtn.addEventListener("click", () => {
      const tagDlg = root.getElementById("popup-tag-summary");
      if (tagDlg && tagDlg.open) tagDlg.close();
      if (this._selectedTripTag) this._selectedCostTag = this._selectedTripTag;
      this._statsTab = "costs";
      this._renderStatsSheet();
    });
  }
  this._bindPopupTrigger(root, "cc-edit-toggle", "popup-charge-edit", () => this._renderChargeCurveSheet());
  const tdTagToggleBtn = root.getElementById("td-tag-edit-toggle");
  if (tdTagToggleBtn) {
    tdTagToggleBtn.addEventListener("click", () => {
      this._tdTagEditOpen = !this._tdTagEditOpen;
      if (this._selectedTrip) this._renderTripMetaCard(this._selectedTrip);
      if (this._tdTagEditOpen) root.getElementById("td-tag-input")?.focus();
    });
  }
  const tdEcToggleBtn = root.getElementById("td-ec-edit-toggle");
  if (tdEcToggleBtn) {
    tdEcToggleBtn.addEventListener("click", () => {
      this._tdEcEditOpen = !this._tdEcEditOpen;
      if (this._selectedTrip) this._renderTripMetaCard(this._selectedTrip);
      if (this._tdEcEditOpen) root.getElementById("td-ec-label")?.focus();
    });
  }
  const aboTagsInp = root.getElementById("st-abo-tags-input");
  const addAboNow = () => {
    const chgSelEl = root.getElementById("st-abo-charge-select");
    const selChargeId = this._aboFormType === "once" && chgSelEl ? chgSelEl.value : "";
    const rawTags = aboTagsInp ? aboTagsInp.value : "";
    if (this._addAbo(aboNameInp.value, aboPriceInp.value, this._aboFormType, aboStartInp.value, aboEndInp.value, selChargeId, rawTags)) {
      aboNameInp.value = "";
      aboPriceInp.value = "";
      aboEndInp.value = "";
      if (aboTagsInp) aboTagsInp.value = "";
      this._aboFormOpen = false;
      this._renderStatsSheet();
    }
  };
  root.getElementById("st-abo-add-btn").addEventListener("click", addAboNow);
  aboStartInp.addEventListener("input", () => this._updateAboFormPreview());
  aboStartInp.addEventListener("change", () => this._updateAboFormPreview());
  aboEndInp.addEventListener("input", () => this._updateAboFormPreview());
  aboEndInp.addEventListener("change", () => this._updateAboFormPreview());
  aboPriceInp.addEventListener("input", () => this._updateAboFormPreview());
  aboPriceInp.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      addAboNow();
    }
  });

  root.querySelectorAll("#stats-tabs .seg-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._statsTab = btn.dataset.tab;
      this._renderStatsSheet();
    });
  });
  this._bindPopupTrigger(root, "st-cons-cal-toggle", "popup-cons-cal", () => this._renderStatsSheet());
  const wtBtnDom = root.getElementById("st-winter-tire-btn");
  if (wtBtnDom) {
    wtBtnDom.addEventListener("click", () => this._toggleWinterTiresFromUi());
  }
  const wtRetroToggle = root.getElementById("st-winter-retro-toggle");
  if (wtRetroToggle) {
    wtRetroToggle.addEventListener("click", () => {
      this._winterRetroOpen = !this._winterRetroOpen;
      this._winterRetroFeedback = "";
      this._renderStatsEfficiencyCard();
    });
  }
  const wtRetroApply = root.getElementById("st-winter-retro-apply");
  if (wtRetroApply) {
    wtRetroApply.addEventListener("click", () => this._applyRetroactiveWinterTiresFromUi());
  }
  const wbBtnDom = root.getElementById("st-weather-backfill-btn");
  if (wbBtnDom) {
    wbBtnDom.addEventListener("click", () => this._triggerWeatherBackfillFromUi(false));
  }
  root.querySelectorAll("#st-opt-dist-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._optTripDistKm = Number(btn.dataset.optDist) || 500;
      this._renderSpeedAndOptimalCard();
    });
  });
  const optDcBtnBase = root.getElementById("st-opt-dc-btn-base");
  const optDcBtnLrn = root.getElementById("st-opt-dc-btn-learned");
  if (optDcBtnBase) {
    optDcBtnBase.addEventListener("click", () => {
      this._optDcSource = "base";
      this._renderSpeedAndOptimalCard();
    });
  }
  if (optDcBtnLrn) {
    optDcBtnLrn.addEventListener("click", () => {
      this._optDcSource = "learned";
      this._renderSpeedAndOptimalCard();
    });
  }
  this._bindPopupTrigger(root, "st-opt-expand-btn", "popup-speed-opt", () => this._renderSpeedAndOptimalCard());
  this._bindPopupTrigger(root, "st-tile-cons", "popup-eff-details", () => {
    if (this._integrationEntry?.efficiency) this._renderStatsEfficiencyCard();
  });
  this._bindPopupTrigger(root, "st-eff-expand-btn", "popup-eff-details", () => {
    if (this._integrationEntry?.efficiency) this._renderStatsEfficiencyCard();
  });
  const optDcSave = root.getElementById("st-opt-dc-save");
  const optDcInp = root.getElementById("st-opt-dc-base-input");
  if (optDcSave && optDcInp) {
    const doSaveDc = async () => {
      this._optDcSource = "base";
      const ok = await this._saveDcBaseAvgKw(optDcInp.value);
      if (ok) {
        optDcSave.textContent = "OK";
        setTimeout(() => { optDcSave.textContent = "✓"; }, 1100);
      }
    };
    optDcSave.addEventListener("click", doSaveDc);
    optDcInp.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        doSaveDc();
      }
    });
  }
  const calSaveBtn = root.getElementById("st-cons-cal-save");
  const calResetBtn = root.getElementById("st-cons-cal-reset");
  const calDistInpEl = root.getElementById("st-cons-cal-dist");
  const calConsInpEl = root.getElementById("st-cons-cal-val");
  if (calSaveBtn && calDistInpEl && calConsInpEl) {
    const doSaveConsCal = async () => {
      const ok = await this._saveConsumptionBaseline(calDistInpEl.value, calConsInpEl.value, false);
      if (ok) {
        calDistInpEl.value = "";
        calConsInpEl.value = "";
        this._consCalOpen = false;
        this._renderStatsSheet();
        calSaveBtn.textContent = this._t("cons_cal_saved");
        setTimeout(() => {
          calSaveBtn.textContent = this._t("cons_cal_save");
        }, 1400);
      }
    };
    calSaveBtn.addEventListener("click", doSaveConsCal);
    [calDistInpEl, calConsInpEl].forEach((inp) => {
      inp.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          doSaveConsCal();
        }
      });
    });
  }
  if (calResetBtn) {
    calResetBtn.addEventListener("click", async () => {
      await this._saveConsumptionBaseline(0, 0, true);
      if (calDistInpEl) calDistInpEl.value = "";
      if (calConsInpEl) calConsInpEl.value = "";
    });
  }
  root.querySelectorAll("#st-period-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._statsPeriodMode = btn.dataset.period;
      this._activeConsTrendIdx = null;
      this._renderStatsSheet();
    });
  });
  root.getElementById("st-period-prev").addEventListener("click", () => {
    if (this._statsPeriodMode === "7d") {
      const maxOff = this._getMaxWeekOffset();
      if (this._statsWeekOffset < maxOff) this._statsWeekOffset += 1;
      this._activeBarIdx = null;
    } else if (this._statsPeriodMode === "month") {
      const list = this._getAvailableMonths();
      const idx = list.indexOf(this._statsSelectedMonth);
      if (idx >= 0 && idx < list.length - 1) this._statsSelectedMonth = list[idx + 1];
    } else if (this._statsPeriodMode === "year") {
      const list = this._getAvailableYears();
      const idx = list.indexOf(this._statsSelectedYear);
      if (idx >= 0 && idx < list.length - 1) this._statsSelectedYear = list[idx + 1];
    }
    this._activeConsTrendIdx = null;
    this._renderStatsSheet();
  });
  root.getElementById("st-period-next").addEventListener("click", () => {
    if (this._statsPeriodMode === "7d") {
      if (this._statsWeekOffset > 0) this._statsWeekOffset -= 1;
      this._activeBarIdx = null;
    } else if (this._statsPeriodMode === "month") {
      const list = this._getAvailableMonths();
      const idx = list.indexOf(this._statsSelectedMonth);
      if (idx > 0) this._statsSelectedMonth = list[idx - 1];
    } else if (this._statsPeriodMode === "year") {
      const list = this._getAvailableYears();
      const idx = list.indexOf(this._statsSelectedYear);
      if (idx > 0) this._statsSelectedYear = list[idx - 1];
    }
    this._activeConsTrendIdx = null;
    this._renderStatsSheet();
  });

  root.querySelectorAll("#trip-view-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._tripView = btn.dataset.view;
      this._renderStatsSheet();
    });
  });


  const mergeToggleBtn = root.getElementById("trip-merge-toggle");
  if (mergeToggleBtn) {
    mergeToggleBtn.addEventListener("click", () => {
      this._tripMergeMode = !this._tripMergeMode;
      this._tripMergeSelectedIds.clear();
      this._renderStatsSheet();
    });
  }
  const mergeCancelBtn = root.getElementById("trip-merge-cancel");
  if (mergeCancelBtn) {
    mergeCancelBtn.addEventListener("click", () => {
      this._tripMergeMode = false;
      this._tripMergeSelectedIds.clear();
      this._renderStatsSheet();
    });
  }
  const mergeConfirmBtn = root.getElementById("trip-merge-confirm");
  if (mergeConfirmBtn) {
    mergeConfirmBtn.addEventListener("click", () => this._submitMergeTrips());
  }
  const unmergeBtn = root.getElementById("td-unmerge-btn");
  if (unmergeBtn) {
    unmergeBtn.addEventListener("click", () => this._submitUnmergeSelectedTrip());
  }
  const tdTitleEditBtn = root.getElementById("td-title-edit-btn");
  const tdTitleEditBox = root.getElementById("td-title-edit-box");
  const tdFromInp = root.getElementById("td-from-input");
  const tdToInp = root.getElementById("td-to-input");
  const tdSocSInp = root.getElementById("td-soc-start-input");
  const tdSocEInp = root.getElementById("td-soc-end-input");
  const tdTitleSave = root.getElementById("td-title-save");
  const tdTitleCancel = root.getElementById("td-title-cancel");
  if (tdTitleEditBtn && tdTitleEditBox && tdFromInp && tdToInp) {
    tdTitleEditBtn.addEventListener("click", () => {
      if (!this._selectedTrip) return;
      const opening = tdTitleEditBox.classList.contains("hidden");
      tdTitleEditBox.classList.toggle("hidden", !opening);
      if (opening) {
        tdFromInp.value = this._selectedTrip.from || "";
        tdToInp.value = this._selectedTrip.to || "";
        if (tdSocSInp) tdSocSInp.value = Number.isFinite(this._selectedTrip.socStart) ? String(this._selectedTrip.socStart) : "";
        if (tdSocEInp) tdSocEInp.value = Number.isFinite(this._selectedTrip.socEnd) ? String(this._selectedTrip.socEnd) : "";
        tdFromInp.focus();
        tdFromInp.select();
      }
    });
    const commitTdTitle = () => {
      if (!this._selectedTrip) return;
      if (this._saveTripNames(this._selectedTrip, tdFromInp.value, tdToInp.value, tdSocSInp?.value ?? "", tdSocEInp?.value ?? "")) {
        tdTitleEditBox.classList.add("hidden");
      }
    };
    if (tdTitleSave) tdTitleSave.addEventListener("click", commitTdTitle);
    if (tdTitleCancel) tdTitleCancel.addEventListener("click", () => tdTitleEditBox.classList.add("hidden"));
    [tdFromInp, tdToInp, tdSocSInp, tdSocEInp].filter(Boolean).forEach((inp) => {
      inp.addEventListener("keydown", (e) => {
        if (e.key === "Enter") { e.preventDefault(); commitTdTitle(); }
        else if (e.key === "Escape") { e.preventDefault(); tdTitleEditBox.classList.add("hidden"); }
      });
    });
  }

  const tagAddBtn = root.getElementById("td-tag-add-btn");
  const tagInput = root.getElementById("td-tag-input");
  if (tagAddBtn && tagInput) {
    const doAddTag = () => {
      const val = String(tagInput.value || "").trim();
      if (!val) return;
      tagInput.value = "";
      this._addTagToSelectedTrip(val);
    };
    tagAddBtn.addEventListener("click", doAddTag);
    tagInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); doAddTag(); }
    });
  }
  const ecAddBtn = root.getElementById("td-ec-add-btn");
  if (ecAddBtn) {
    ecAddBtn.addEventListener("click", () => {
      const lblEl = root.getElementById("td-ec-label");
      const amtEl = root.getElementById("td-ec-amount");
      const lbl = String(lblEl?.value || "").trim();
      const amt = parseFloat(String(amtEl?.value || "").replace(",", "."));
      if (!Number.isFinite(amt) || amt <= 0) return;
      if (lblEl) lblEl.value = "";
      if (amtEl) amtEl.value = "";
      this._addExtraCostToSelectedTrip(lbl || this._t("extra_cost_default"), amt);
    });
  }
  root.getElementById("trip-cal-prev").addEventListener("click", () => {
    this._tripCalMonth = new Date(this._tripCalMonth.getFullYear(), this._tripCalMonth.getMonth() - 1, 1);
    this._renderTripCalendar();
  });
  root.getElementById("trip-cal-next").addEventListener("click", () => {
    this._tripCalMonth = new Date(this._tripCalMonth.getFullYear(), this._tripCalMonth.getMonth() + 1, 1);
    this._renderTripCalendar();
  });
  root.getElementById("td-open-nav").addEventListener("click", () => this._openTripInMaps());

  root.querySelectorAll("#climate-tabs .seg-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (typeof this._setClimateTab === "function") this._setClimateTab(btn.dataset.climtab);
    });
  });
  const climCampBanner = root.getElementById("sh-clim-camp-banner");
  if (climCampBanner) {
    climCampBanner.addEventListener("click", () => {
      if (typeof this._setClimateTab === "function") this._setClimateTab("plan");
    });
  }
  const climUntilToggle = root.getElementById("sh-clim-until-toggle");
  if (climUntilToggle) {
    climUntilToggle.addEventListener("click", () => {
      this._climUntilPickerOpen = !this._climUntilPickerOpen;
      if (typeof this._renderClimateRuntimeAndCamping === "function") this._renderClimateRuntimeAndCamping();
      if (this._climUntilPickerOpen) root.getElementById("sh-clim-until-input")?.focus();
    });
  }
  const campIvDetails = root.getElementById("sh-camp-interval-details");
  if (campIvDetails) {
    campIvDetails.addEventListener("toggle", () => {
      if (!campIvDetails.dataset.autoSyncing) campIvDetails.dataset.userToggled = "1";
    });
  }
  root.getElementById("sh-climate-toggle").addEventListener("click", () => {
    this._toggleClimate();
  });
  root.getElementById("sh-temp-minus").addEventListener("click", () => {
    const step = this._isFahrenheit() ? 1 : 0.5;
    const defT = this._isFahrenheit() ? 70 : 21;
    this._setClimateTemperature((this._getClimateTemperature() ?? defT) - step);
  });
  root.getElementById("sh-temp-plus").addEventListener("click", () => {
    const step = this._isFahrenheit() ? 1 : 0.5;
    const defT = this._isFahrenheit() ? 70 : 21;
    this._setClimateTemperature((this._getClimateTemperature() ?? defT) + step);
  });
  root.querySelectorAll("#sh-temp-chips .chip-btn").forEach((btn) => {
    btn.addEventListener("click", () => this._setClimateTemperature(Number(btn.dataset.temp)));
  });
  root.getElementById("sh-climate-timer-sw").addEventListener("click", () => {
    this._toggleEntity(this._eff("climate_timer_switch"));
  });
  root.getElementById("sh-climate-timer-input").addEventListener("change", (e) => {
    this._setTimeEntity(this._eff("climate_timer_time"), e.target.value);
  });
  root.getElementById("sh-defrost-front-btn").addEventListener("click", () => {
    this._toggleEntity(this._eff("defrost_front_entity") || this._config.climate_extra_entity);
  });
  root.getElementById("sh-defrost-rear-btn").addEventListener("click", () => {
    this._toggleEntity(this._eff("defrost_rear_entity"));
  });
  root.getElementById("sh-seat-left-btn").addEventListener("click", () => {
    this._cycleSeatEntity(this._eff("seat_left_entity"));
  });
  root.getElementById("sh-seat-right-btn").addEventListener("click", () => {
    this._cycleSeatEntity(this._eff("seat_right_entity"));
  });
  root.getElementById("sh-camp-sw").addEventListener("click", () => {
    this._toggleEntity(this._eff("camp_mode_entity"));
  });
  root.querySelectorAll("#sh-clim-dur-chips .chip-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._setClimateRuntime({ duration_min: Number(btn.dataset.climDur) });
    });
  });
  const climUntilInp = root.getElementById("sh-clim-until-input");
  if (climUntilInp) {
    climUntilInp.addEventListener("change", (e) => {
      if (e.target.value) this._setClimateRuntime({ target_time: e.target.value });
    });
  }
  const climUntilClear = root.getElementById("sh-clim-until-clear");
  if (climUntilClear) {
    climUntilClear.addEventListener("click", () => this._setClimateRuntime({ clear: true }));
  }
  const climExt15 = root.getElementById("sh-clim-extend-15");
  if (climExt15) climExt15.addEventListener("click", () => this._setClimateRuntime({ extend_min: 15 }));
  const climExt30 = root.getElementById("sh-clim-extend-30");
  if (climExt30) climExt30.addEventListener("click", () => this._setClimateRuntime({ extend_min: 30 }));
  root.querySelectorAll("#sh-camp-dur-chips .chip-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._setCampingDuration(Number(btn.dataset.campDur));
    });
  });
  root.querySelectorAll("#sh-camp-interval-chips .chip-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._setNumberEntity(this._eff("camp_interval_entity"), Number(btn.dataset.interval));
    });
  });
  root.querySelectorAll("#sh-camp-soc-chips .chip-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._setNumberEntity(this._eff("camp_min_soc_entity"), Number(btn.dataset.minsoc));
    });
  });
  root.getElementById("sh-climate-more").addEventListener("click", () => {
    const d = root.getElementById("sheet-climate");
    if (d) { d._skipHistoryBack = true; if (d.open) d.close(); }
    this._openMoreInfo(this._eff("climate_entity"));
  });

  }
};
