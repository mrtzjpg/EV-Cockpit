export const DomEvents2Mixin = (Base) => class extends Base {
  _bindBatteryAndChargeEvents(root) {
  root.querySelectorAll("#sh-bat-rm-reserve-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      const val = Number(btn.dataset.reserve);
      if (!Number.isFinite(val)) return;
      this._rangeReserveSoc = val;
      try { localStorage.setItem("ev_hero_range_reserve_v1", String(val)); } catch {}
      this._loadAndRenderRangeMap(false);
    });
  });
  root.querySelectorAll("#sh-bat-rm-soc-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = btn.dataset.socmode === "full" ? "full" : "current";
      this._rangeSocMode = mode;
      this._loadAndRenderRangeMap(false);
    });
  });
  const batRmRefBtn = root.getElementById("sh-bat-rm-refresh-btn");
  if (batRmRefBtn) {
    batRmRefBtn.addEventListener("click", () => {
      this._loadAndRenderRangeMap(true);
    });
  }

  root.querySelectorAll("#bat-tabs .seg-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._batteryTab = btn.dataset.battab;
      this._renderBatterySheet();
    });
  });
  const cycToggleBtn = root.getElementById("sh-cycles-edit-toggle");
  if (cycToggleBtn) {
    cycToggleBtn.addEventListener("click", () => {
      this._cyclesEditOpen = !this._cyclesEditOpen;
      this._renderBatterySheet();
    });
  }
  const cycSaveBtn = root.getElementById("sh-cycles-save");
  const cycInpEl = root.getElementById("sh-cycles-input");
  if (cycSaveBtn && cycInpEl) {
    const doSaveCycles = async () => {
      const ok = await this._saveCycleBaseline(cycInpEl.value);
      if (ok) {
        cycInpEl.value = "";
        this._cyclesEditOpen = false;
        this._renderBatterySheet();
        cycSaveBtn.textContent = this._t("cycles_saved");
        setTimeout(() => {
          cycSaveBtn.textContent = this._t("cycles_save");
        }, 1400);
      }
    };
    cycSaveBtn.addEventListener("click", doSaveCycles);
    cycInpEl.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        doSaveCycles();
      }
    });
  }
  root.querySelectorAll("#sh-soc-range-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._socRange = btn.dataset.range;
      this._activeSocIdx = null;
      this._renderBatterySheet();
    });
  });
  const limitSlider = root.getElementById("sh-limit-slider");
  limitSlider.addEventListener("input", () => {
    const snapped = this._snapLimit(limitSlider.value);
    limitSlider.value = String(snapped);
    root.getElementById("sh-limit-val").textContent = `${snapped} %`;
    this._paintLimitSlider(limitSlider, snapped);
    root.querySelectorAll("#sh-limit-chips .chip-btn").forEach((btn) => {
      btn.classList.toggle("active", snapped === Number(btn.dataset.limit));
    });
  });
  limitSlider.addEventListener("change", () => {
    const snapped = this._snapLimit(limitSlider.value);
    this._localChargeLimit = snapped;
    try { localStorage.setItem("ev_hero_local_limit_v1", String(snapped)); } catch {}
    const limitId = this._eff("charge_limit_entity");
    if (limitId && (limitId.startsWith("number.") || limitId.startsWith("input_number."))) {
      this._setNumberEntity(limitId, snapped);
    } else {
      this._updateValues();
    }
  });
  root.querySelectorAll("#sh-limit-chips .chip-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const val = this._snapLimit(btn.dataset.limit);
      this._localChargeLimit = val;
      try { localStorage.setItem("ev_hero_local_limit_v1", String(val)); } catch {}
      limitSlider.value = String(val);
      root.getElementById("sh-limit-val").textContent = `${val} %`;
      this._paintLimitSlider(limitSlider, val);
      const limitId = this._eff("charge_limit_entity");
      if (limitId && (limitId.startsWith("number.") || limitId.startsWith("input_number."))) {
        this._setNumberEntity(limitId, val);
      } else {
        this._updateValues();
      }
    });
  });
  root.getElementById("sh-ha-limit-sw").addEventListener("click", () => {
    this._toggleEntity(this._eff("ha_charge_limit_switch"));
  });
  root.getElementById("sh-bat-more").addEventListener("click", () => {
    const d = root.getElementById("sheet-battery");
    if (d) { d._skipHistoryBack = true; if (d.open) d.close(); }
    this._openMoreInfo(this._eff("soc_entity"));
  });

  root.querySelectorAll("#charge-tabs .seg-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._chargeTab = btn.dataset.tab;
      this._renderChargeSheet();
    });
  });
  root.querySelectorAll("#sh-cstats-period-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._chargeStatsPeriodMode = btn.dataset.cperiod;
      this._activeChargeStatsBarIdx = null;
      this._renderChargeStatsPane();
    });
  });
  const csPrev = root.getElementById("sh-cstats-period-prev");
  const csNext = root.getElementById("sh-cstats-period-next");
  if (csPrev && csNext) {
    csPrev.addEventListener("click", () => {
      const list = this._chargeStatsPeriodMode === "month" ? this._getChargeAvailableMonths() : this._getChargeAvailableYears();
      const cur = this._chargeStatsPeriodMode === "month" ? this._chargeStatsMonth : this._chargeStatsYear;
      const idx = list.indexOf(cur);
      if (idx >= 0 && idx < list.length - 1) {
        if (this._chargeStatsPeriodMode === "month") this._chargeStatsMonth = list[idx + 1];
        else this._chargeStatsYear = list[idx + 1];
        this._activeChargeStatsBarIdx = null;
        this._renderChargeStatsPane();
      }
    });
    csNext.addEventListener("click", () => {
      const list = this._chargeStatsPeriodMode === "month" ? this._getChargeAvailableMonths() : this._getChargeAvailableYears();
      const cur = this._chargeStatsPeriodMode === "month" ? this._chargeStatsMonth : this._chargeStatsYear;
      const idx = list.indexOf(cur);
      if (idx > 0) {
        if (this._chargeStatsPeriodMode === "month") this._chargeStatsMonth = list[idx - 1];
        else this._chargeStatsYear = list[idx - 1];
        this._activeChargeStatsBarIdx = null;
        this._renderChargeStatsPane();
      }
    });
  }
  root.querySelectorAll("#charge-view-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._chargeView = btn.dataset.view;
      if (this._chargeView === "calendar" && this._chargeMergeMode) {
        this._chargeMergeMode = false;
        this._chargeMergeSelectedIds.clear();
      }
      this._renderChargeSheet();
    });
  });
  const chargeMergeBtn = root.getElementById("charge-merge-toggle");
  if (chargeMergeBtn) {
    chargeMergeBtn.addEventListener("click", () => {
      this._chargeMergeMode = !this._chargeMergeMode;
      this._chargeMergeSelectedIds.clear();
      this._chargeMergeError = "";
      if (this._chargeMergeMode) this._chargeView = "list";
      this._renderChargeSheet();
    });
  }
  const chargeMergeCancel = root.getElementById("charge-merge-cancel");
  if (chargeMergeCancel) {
    chargeMergeCancel.addEventListener("click", () => {
      this._chargeMergeMode = false;
      this._chargeMergeSelectedIds.clear();
      this._chargeMergeError = "";
      this._renderChargeSheet();
    });
  }
  const chargeMergeConfirm = root.getElementById("charge-merge-confirm");
  if (chargeMergeConfirm) {
    chargeMergeConfirm.addEventListener("click", () => this._submitMergeCharges());
  }
  const ccUnmergeBtn = root.getElementById("cc-unmerge-btn");
  if (ccUnmergeBtn) {
    ccUnmergeBtn.addEventListener("click", () => this._submitUnmergeSelectedCharge());
  }
  root.getElementById("cal-prev").addEventListener("click", () => {
    this._calMonth = new Date(this._calMonth.getFullYear(), this._calMonth.getMonth() - 1, 1);
    this._renderChargeCalendar();
  });
  root.getElementById("cal-next").addEventListener("click", () => {
    this._calMonth = new Date(this._calMonth.getFullYear(), this._calMonth.getMonth() + 1, 1);
    this._renderChargeCalendar();
  });
  root.getElementById("sh-charge-toggle").addEventListener("click", () => {
    this._resumeOrStartCharging();
  });
  root.getElementById("sh-charge-timer-sw").addEventListener("click", () => {
    this._toggleEntity(this._eff("charge_timer_switch"));
  });
  root.getElementById("sh-charge-timer-input").addEventListener("change", (e) => {
    this._setTimeEntity(this._eff("charge_timer_time"), e.target.value);
  });
  root.querySelectorAll("[data-cp-repeat]").forEach((btn) => {
    btn.addEventListener("click", () => this._updateChargePlanner({ charge_plan_repeat: btn.dataset.cpRepeat }));
  });
  root.querySelectorAll("[data-cp-pause]").forEach((btn) => {
    btn.addEventListener("click", () => this._updateChargePlanner({ charge_plan_pause_mode: btn.dataset.cpPause }));
  });
  root.querySelectorAll("[data-cp-minsoc]").forEach((btn) => {
    btn.addEventListener("click", () => this._updateChargePlanner({ charge_plan_min_soc: Number(btn.dataset.cpMinsoc) }));
  });
  root.querySelectorAll("[data-cp-alert]").forEach((btn) => {
    btn.addEventListener("click", () => this._updateChargePlanner({ charge_plan_pre_full_alert_min: Number(btn.dataset.cpAlert) }));
  });
  const cpRedBtn = root.getElementById("sh-cp-red-btn");
  if (cpRedBtn) {
    cpRedBtn.addEventListener("click", () => this._toggleReducedAcManual());
  }
  const cpClimSyncBtn = root.getElementById("sh-cp-climate-sync-btn");
  if (cpClimSyncBtn) {
    cpClimSyncBtn.addEventListener("click", () => {
      const cur = Boolean(this._integrationEntry?.settings?.charge_plan_sync_climate);
      this._updateChargePlanner({ charge_plan_sync_climate: !cur });
    });
  }
  const cpAutoRedBtn = root.getElementById("sh-cp-auto-red-btn");
  if (cpAutoRedBtn) {
    cpAutoRedBtn.addEventListener("click", () => {
      const cur = Boolean(this._integrationEntry?.settings?.charge_plan_auto_reduce_ac);
      this._updateChargePlanner({ charge_plan_auto_reduce_ac: !cur });
    });
  }
  const ccAddrBtn = root.getElementById("cc-addr-btn");
  if (ccAddrBtn) {
    ccAddrBtn.addEventListener("click", () => {
      const c = this._selectedCharge;
      if (!c) return;
      this._openMapTarget(c.lat, c.lon, c.stationAddress || c.location, c.location || c.stationAddress);
    });
  }
  const cpLogCopy = root.getElementById("sh-cp-log-copy");
  if (cpLogCopy) {
    cpLogCopy.addEventListener("click", () => this._copyChargePlannerLog(cpLogCopy));
  }
  const cpLogClear = root.getElementById("sh-cp-log-clear");
  if (cpLogClear) {
    cpLogClear.addEventListener("click", () => this._clearChargePlannerLog());
  }
  root.getElementById("sh-live-tapering-btn").addEventListener("click", () => {
    this._dcTaperingEnabled = !this._dcTaperingEnabled;
    this._updateValues();
    this._renderLiveChargeSection();
  });

  const ccTitleEditBtn = root.getElementById("cc-title-edit-btn");
  const ccTitleEditBox = root.getElementById("cc-title-edit-box");
  const ccTitleInp = root.getElementById("cc-title-input");
  const ccAddrInp = root.getElementById("cc-addr-input");
  const ccTitleSave = root.getElementById("cc-title-save");
  const ccAddrResolve = root.getElementById("cc-addr-resolve");
  const ccTitleCancel = root.getElementById("cc-title-cancel");
  if (ccTitleEditBtn && ccTitleEditBox && ccTitleInp) {
    ccTitleEditBtn.addEventListener("click", () => {
      if (!this._selectedCharge) return;
      const opening = ccTitleEditBox.classList.contains("hidden");
      ccTitleEditBox.classList.toggle("hidden", !opening);
      if (opening) {
        const initCpo = String(this._selectedCharge.cpo || "").trim();
        const initAddr = String(
          this._selectedCharge.stationAddress ||
            (!initCpo && !this._selectedCharge.isHome ? this._selectedCharge.location || "" : "")
        ).trim();
        ccTitleInp.value = initCpo;
        if (ccAddrInp) ccAddrInp.value = initAddr;
        const focusTarget = initCpo && !initAddr && ccAddrInp ? ccAddrInp : ccTitleInp;
        focusTarget.focus();
        focusTarget.select();
      }
    });
    const runResolveAddr = () => {
      if (!this._selectedCharge) return;
      const cpoVal = ccTitleInp.value.trim();
      const addrVal = ccAddrInp ? ccAddrInp.value.trim() : "";
      if (ccAddrResolve) ccAddrResolve.disabled = true;
      this._saveChargeMeta(
        this._selectedCharge,
        { cpo: cpoVal, stationAddress: addrVal, autoResolveAddress: true },
        () => {
          if (ccAddrResolve) ccAddrResolve.disabled = false;
          ccTitleEditBox.classList.add("hidden");
        }
      );
    };
    const commitCcTitle = () => {
      if (!this._selectedCharge) return;
      const oldAddr = String(this._selectedCharge.stationAddress || "").trim();
      const newCpo = String(ccTitleInp.value || "").trim();
      const newAddr = ccAddrInp ? String(ccAddrInp.value || "").trim() : oldAddr;
      const addrChanged = newAddr !== oldAddr;
      const shouldResolve = !newCpo || addrChanged;
      this._saveChargeMeta(
        this._selectedCharge,
        { cpo: newCpo, stationAddress: newAddr, autoResolveAddress: shouldResolve },
        () => ccTitleEditBox.classList.add("hidden")
      );
    };
    if (ccTitleSave) ccTitleSave.addEventListener("click", commitCcTitle);
    if (ccAddrResolve) ccAddrResolve.addEventListener("click", runResolveAddr);
    if (ccTitleCancel) ccTitleCancel.addEventListener("click", () => ccTitleEditBox.classList.add("hidden"));
    [ccTitleInp, ccAddrInp].filter(Boolean).forEach((inp) => {
      inp.addEventListener("keydown", (e) => {
        if (e.key === "Enter") { e.preventDefault(); commitCcTitle(); }
        else if (e.key === "Escape") { e.preventDefault(); ccTitleEditBox.classList.add("hidden"); }
      });
    });
  }

  const ccGreenBtn = root.getElementById("cc-green-toggle");
  if (ccGreenBtn) {
    ccGreenBtn.addEventListener("click", () => {
      if (!this._selectedCharge) return;
      this._saveChargeMeta(this._selectedCharge, { greenPower: !this._selectedCharge.greenPower });
    });
  }

  const ccTagAddBtn = root.getElementById("cc-tag-add-btn");
  const ccTagInput = root.getElementById("cc-tag-input");
  if (ccTagAddBtn && ccTagInput) {
    const doAddChargeTag = () => {
      const val = String(ccTagInput.value || "").trim();
      if (!val) return;
      ccTagInput.value = "";
      this._addTagToSelectedCharge(val);
    };
    ccTagAddBtn.addEventListener("click", doAddChargeTag);
    ccTagInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); doAddChargeTag(); }
    });
  }

  // Tag Color Wheel Dialog Events
  const cwDlg = root.getElementById("sheet-tag-color");
  const cwCanvas = root.getElementById("cw-canvas");
  if (cwCanvas) {
    let cwDragging = false;
    const pickFromEvent = (e) => {
      const rect = cwCanvas.getBoundingClientRect();
      if (!rect.width) return;
      const x = ((e.clientX - rect.left) / rect.width) * cwCanvas.width;
      const y = ((e.clientY - rect.top) / rect.height) * cwCanvas.height;
      const r = cwCanvas.width / 2;
      const dx = x - r;
      const dy = y - r;
      let angle = (Math.atan2(dy, dx) * 180) / Math.PI;
      if (angle < 0) angle += 360;
      const sat = Math.min(1, Math.sqrt(dx * dx + dy * dy) / (r - 2));
      this._cwHsv.h = angle;
      this._cwHsv.s = sat;
      this._drawTagColorWheel();
      this._updateTagColorWheelPreview();
    };
    cwCanvas.addEventListener("pointerdown", (e) => {
      cwDragging = true;
      try { cwCanvas.setPointerCapture(e.pointerId); } catch {}
      pickFromEvent(e);
    });
    cwCanvas.addEventListener("pointermove", (e) => {
      if (!cwDragging) return;
      pickFromEvent(e);
    });
    const stopCw = (e) => {
      cwDragging = false;
      try { cwCanvas.releasePointerCapture(e.pointerId); } catch {}
    };
    cwCanvas.addEventListener("pointerup", stopCw);
    cwCanvas.addEventListener("pointercancel", stopCw);
  }
  const cwValSlider = root.getElementById("cw-val-slider");
  if (cwValSlider) {
    cwValSlider.addEventListener("input", () => {
      this._cwHsv.v = Math.max(0.2, Math.min(1, Number(cwValSlider.value) / 100));
      this._drawTagColorWheel();
      this._updateTagColorWheelPreview();
    });
  }
  const cwHexInp = root.getElementById("cw-hex-input");
  if (cwHexInp) {
    cwHexInp.addEventListener("input", () => {
      let v = String(cwHexInp.value || "").trim();
      if (!v.startsWith("#")) v = `#${v}`;
      if (/^#[0-9a-fA-F]{6}$/.test(v)) {
        const rgb = this._hexToRgb(v);
        this._cwHsv = this._rgbToHsv(rgb.r, rgb.g, rgb.b);
        if (cwValSlider) cwValSlider.value = String(Math.round(this._cwHsv.v * 100));
        this._drawTagColorWheel();
        this._updateTagColorWheelPreview();
      }
    });
  }
  root.querySelectorAll("[data-cw-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rgb = this._hexToRgb(btn.dataset.cwPreset);
      this._cwHsv = this._rgbToHsv(rgb.r, rgb.g, rgb.b);
      if (cwValSlider) cwValSlider.value = String(Math.round(this._cwHsv.v * 100));
      this._drawTagColorWheel();
      this._updateTagColorWheelPreview();
    });
  });
  const cwResetBtn = root.getElementById("cw-reset-btn");
  if (cwResetBtn) {
    cwResetBtn.addEventListener("click", () => {
      if (this._colorWheelTag) this._saveTagColor(this._colorWheelTag, "");
      if (cwDlg) cwDlg.close();
    });
  }
  const cwSaveBtn = root.getElementById("cw-save-btn");
  if (cwSaveBtn) {
    cwSaveBtn.addEventListener("click", () => {
      const rgb = this._hsvToRgb(this._cwHsv.h, this._cwHsv.s, this._cwHsv.v);
      const hex = this._rgbToHex(rgb.r, rgb.g, rgb.b);
      if (this._colorWheelTag) this._saveTagColor(this._colorWheelTag, hex);
      if (cwDlg) cwDlg.close();
    });
  }

  }
};
