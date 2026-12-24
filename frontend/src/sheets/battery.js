import { fmtNum, formatDeDate, toDDMM, toHHMM } from "../helpers/format.js";

export const BatterySheetMixin = (Base) => class extends Base {

  /* ===============================================================
     SHEET RENDERERS
     =============================================================== */
  _renderOpenSheets() {
    const verBadgeEl = this.shadowRoot?.getElementById("ev-card-ver-badge");
    if (verBadgeEl) {
      const repVer = this._integrationEntry?.version || this._integrationEntry?.sw_version || "v0.12.2";
      verBadgeEl.textContent = String(repVer).startsWith("v") ? String(repVer) : `v${repVer}`;
    }

    if (!this._built) return;
    const root = this.shadowRoot;
    if (root.getElementById("sheet-battery")?.open) {
      this._renderBatterySheet();
    }
    if (root.getElementById("sheet-charge")?.open) {
      this._renderChargeSheet();
      if (typeof this._renderChargeLimitSyncBar === "function") this._renderChargeLimitSyncBar();
    }
    if (root.getElementById("sheet-charge-curve")?.open) this._renderChargeCurveSheet();
    if (root.getElementById("sheet-trip-detail")?.open) this._renderTripDetailSheet();
    if (root.getElementById("sheet-stats")?.open) this._renderStatsSheet();
    if (root.getElementById("popup-friends")?.open) this._renderFriendsPopup();
  }

  _getFallbackSoc24h(soc) {
    const now = Date.now();
    const hoursAgo = (h) => toHHMM(now - h * 3600 * 1000);
    return [20, 16, 12, 8, 4, 0].map((h) => ({
      label: hoursAgo(h),
      detail: `${this._t("time_oclock", { t: hoursAgo(h) })} (${this._t("no_change")})`,
      value: soc,
    }));
  }

  _getFallbackSoc10d(soc) {
    const now = Date.now();
    const daysAgo = (d) => toDDMM(now - d * 86400 * 1000);
    return [10, 8, 6, 4, 2, 0].map((d) => ({
      label: daysAgo(d),
      detail: `${daysAgo(d)} (${this._t("no_change")})`,
      value: soc,
    }));
  }

  _getLiveDisplaySoc(allowChargingInt = true) {
    const socId = this._eff("soc_entity");
    const rawSocFloat = this._getNumber(socId, null);
    if (!socId || rawSocFloat === null) return null;
    const isCharging = this._isCharging();
    if (this._config.sub_soc_estimation === false || (allowChargingInt && isCharging)) {
      return Math.min(100, Math.max(0, Math.round(rawSocFloat)));
    }
    const backendSubEntity = this._eff("sub_soc_entity");
    const backendSubSensor = backendSubEntity ? this._getNumber(backendSubEntity, null) : null;
    const backendSubPayload =
      this._integrationEntry?.sub_soc != null && Number.isFinite(Number(this._integrationEntry.sub_soc))
        ? Number(this._integrationEntry.sub_soc)
        : null;
    const backendSub = backendSubSensor !== null ? backendSubSensor : backendSubPayload;
    if (backendSub !== null && Math.abs(backendSub - rawSocFloat) <= 1.5) {
      return Math.round(backendSub * 10) / 10;
    }
    const odoNow = this._getOdoKm();
    if (odoNow !== null && odoNow > 0 && this._haOdoPts.length >= 2 && this._haSocPts.length >= 2) {
      const avgConsEst = this._computeStatsSummary().avgCons || 17.5;
      const liveSub = this._computeSubSocAtTs(this._haOdoPts, this._haSocPts, Date.now(), avgConsEst, "end");
      if (liveSub !== null) return Math.round(liveSub * 10) / 10;
    }
    return Math.round(rawSocFloat * 10) / 10;
  }

  _getBatteryCyclesInfo() {
    const cap = Math.max(1, this._getCapacityKwh());
    const directSensorId = this._integrationEntry?.sensors?.battery_cycles_entity || "";
    const directSensorVal = directSensorId ? this._getNumber(directSensorId, null) : null;
    if (directSensorVal !== null && directSensorVal >= 0) {
      return {
        cycles: Math.round(directSensorVal * 10) / 10,
        baseline: Math.round(directSensorVal * 10) / 10,
        isDirect: true,
        cap,
      };
    }
    const helperCyclesId = this._eff("battery_cycles_entity");
    const helperCyclesVal = helperCyclesId ? this._getNumber(helperCyclesId, null) : null;
    const payloadCycles = this._integrationEntry?.battery_cycles;
    const payloadBaseline = this._integrationEntry?.cycle_baseline;

    if (helperCyclesVal !== null && helperCyclesVal >= 0) {
      return {
        cycles: Math.round(helperCyclesVal * 10) / 10,
        baseline: Number.isFinite(Number(payloadBaseline)) ? Number(payloadBaseline) : 0,
        isDirect: false,
        cap,
      };
    }
    if (payloadCycles != null && Number.isFinite(Number(payloadCycles))) {
      return {
        cycles: Math.round(Number(payloadCycles) * 10) / 10,
        baseline: Number.isFinite(Number(payloadBaseline)) ? Number(payloadBaseline) : 0,
        isDirect: false,
        cap,
      };
    }
    const localBase = Number(this._localCycleState?.baseline) || 0;
    const localRefKwh = Number(this._localCycleState?.refKwh) || 0;
    const totalCharged = (this._charges || []).reduce((s, c) => s + (Number(c.kwh) || 0), 0);
    const delta = Math.max(0, totalCharged - localRefKwh);
    return {
      cycles: Math.round((localBase + delta / cap) * 10) / 10,
      baseline: localBase,
      isDirect: false,
      cap,
    };
  }

  async _saveCycleBaseline(rawVal) {
    const parsed = parseFloat(String(rawVal ?? "").replace(",", "."));
    if (!Number.isFinite(parsed) || parsed < 0) return false;
    const clean = Math.round(parsed * 100) / 100;
    const totalCharged = (this._charges || []).reduce((s, c) => s + (Number(c.kwh) || 0), 0);
    this._localCycleState = { baseline: clean, refKwh: Math.round(totalCharged * 1000) / 1000 };
    this._saveLocalCache("ev_hero_cycles_v1", this._localCycleState, 20);

    if (this._integrationEntry) {
      this._integrationEntry.cycle_baseline = clean;
      this._integrationEntry.battery_cycles = Math.round(clean * 10) / 10;
    }

    if (this._hass && typeof this._hass.callWS === "function") {
      try {
        const res = await this._hass.callWS({
          type: "ev_cockpit/set_cycle_baseline",
          entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
          cycles: clean,
        });
        if (this._integrationEntry && res && Number.isFinite(Number(res.battery_cycles))) {
          this._integrationEntry.battery_cycles = Number(res.battery_cycles);
          this._integrationEntry.cycle_baseline = Number(res.cycle_baseline ?? clean);
        }
      } catch {}
    }
    this._updateValues();
    this._renderBatterySheet();
    return true;
  }

  _getV2xInfo() {
    const caps = this._integrationCaps || {};
    const sessions = Array.isArray(this._integrationEntry?.v2x_sessions)
      ? this._integrationEntry.v2x_sessions
      : [];
    const hasV2x = Boolean(caps.v2x || sessions.length > 0);
    const pwrSensorVal = this._getNumber(this._eff("v2x_power_entity"), null);
    const powerKw =
      pwrSensorVal !== null
        ? Math.max(0, Math.round(Math.abs(pwrSensorVal) * 100) / 100)
        : Math.max(0, Number(this._integrationEntry?.v2x_power_kw) || 0);
    const active = Boolean(this._integrationEntry?.v2x_active || powerKw > 0.05);
    const energySensorVal = this._getNumber(this._eff("v2x_energy_entity"), null);
    const sessionsKwh = sessions.reduce((s, x) => s + (Number(x.kwh) || 0), 0);
    const totalKwh = energySensorVal !== null ? energySensorVal : sessionsKwh;
    const savingsSensorVal = this._getNumber(this._eff("v2x_savings_entity"), null);
    const sum = this._computeStatsSummary();
    const totalSavings =
      savingsSensorVal !== null
        ? savingsSensorVal
        : Math.round(totalKwh * Math.max(0, 0.32 - (sum.avgPrice || 0.32)) * 100) / 100;
    const remSensorVal = this._getNumber(this._eff("v2x_remaining_minutes_entity"), null);
    const remMins = remSensorVal !== null && remSensorVal > 0 ? Math.round(remSensorVal) : 0;
    return { hasV2x, active, powerKw, totalKwh, totalSavings, remMins, sessions };
  }

  _getLockState(entityId) {
    if (!entityId) return null;
    const obj = this._getStateObj(entityId);
    if (!obj) return null;
    const raw = String(obj.state ?? "").trim().toLowerCase();
    if (!raw || raw === "unknown" || raw === "unavailable" || raw === "none") return null;

    const domain = entityId.split(".")[0];
    if (domain === "lock") {
      if (raw === "locked") return { status: "locked", icon: "mdi:lock", label: this._t("lock_locked") };
      if (raw === "unlocked" || raw === "open") return { status: "unlocked", icon: "mdi:lock-open-variant", label: this._t("lock_unlocked") };
      if (raw === "locking") return { status: "locking", icon: "mdi:lock-clock", label: this._t("lock_locking") };
      if (raw === "unlocking") return { status: "unlocking", icon: "mdi:lock-open-alert", label: this._t("lock_unlocking") };
      if (raw === "jammed") return { status: "unlocked", icon: "mdi:lock-alert", label: this._t("lock_jammed") };
      return null;
    }

    if (domain === "binary_sensor") {
      const dc = String(obj.attributes?.device_class || "").toLowerCase();
      const nameTxt = `${entityId} ${obj.attributes?.friendly_name || ""}`.toLowerCase();
      // HA standard for device_class: lock -> "off" = locked, "on" = unlocked
      if (dc === "lock" || /(unlock|open|offen|entriegel)/.test(nameTxt)) {
        const isUnlocked = raw === "on" || raw === "true" || raw === "1";
        return isUnlocked
          ? { status: "unlocked", icon: "mdi:lock-open-variant", label: this._t("lock_unlocked") }
          : { status: "locked", icon: "mdi:lock", label: this._t("lock_locked") };
      }
      const isLocked = raw === "on" || raw === "true" || raw === "1";
      return isLocked
        ? { status: "locked", icon: "mdi:lock", label: this._t("lock_locked") }
        : { status: "unlocked", icon: "mdi:lock-open-variant", label: this._t("lock_unlocked") };
    }

    // sensor.* (e.g. FordPass doorLockStatus)
    const attrBlob = String(
      obj.attributes?.doorLockStatus ?? obj.attributes?.lockStatus ?? obj.attributes?.locked ?? raw
    )
      .trim()
      .toLowerCase();
    const checkStr = `${raw} ${attrBlob}`;
    if (/(unlock|open|offen|entriegel|false)/.test(checkStr)) {
      return { status: "unlocked", icon: "mdi:lock-open-variant", label: this._t("lock_unlocked") };
    }
    if (/(lock|verriegel|abgeschlossen|closed|geschlossen|true)/.test(checkStr)) {
      return { status: "locked", icon: "mdi:lock", label: this._t("lock_locked") };
    }
    return null;
  }

  _renderBatterySheet() {
    const root = this.shadowRoot;
    const useSubSoc = this._config.sub_soc_estimation !== false;
    const liveSoc = this._getLiveDisplaySoc(false);
    const soc = liveSoc !== null ? liveSoc : Math.min(100, Math.max(0, Math.round(this._getNumber(this._eff("soc_entity"), 23))));
    const is10d = this._socRange === "10d";
    const v2x = this._getV2xInfo();

    const batTabsEl = root.getElementById("bat-tabs");
    if (batTabsEl) {
      batTabsEl.classList.toggle("hidden", !v2x.hasV2x);
      if (!v2x.hasV2x) this._batteryTab = "battery";
      batTabsEl.querySelectorAll(".seg-tab").forEach((b) => {
        b.classList.toggle("active", b.dataset.battab === this._batteryTab);
      });
    }
    const paneMain = root.getElementById("bat-pane-main");
    const paneV2x = root.getElementById("bat-pane-v2x");
    if (paneMain) paneMain.classList.toggle("hidden", this._batteryTab !== "battery");
    if (paneV2x) paneV2x.classList.toggle("hidden", this._batteryTab !== "v2x");

    // Render Standby Drain & Climate Card
    const sbCard = root.getElementById("sh-standby-card");
    const sbStats = this._integrationEntry?.standby_stats || null;
    const clStatsBat = this._integrationEntry?.climate_stats || null;
    const showSbCard = Boolean(this._integrationEntry || sbStats || clStatsBat);
    if (sbCard) {
      sbCard.classList.toggle("hidden", !showSbCard);
      if (showSbCard) {
        const avgPrice = this._computeStatsSummary().avgPrice || this._getFallbackPricePerKwh();
        const sbKwh = Number(sbStats?.total_kwh) || 0;
        const sbPct = Number(sbStats?.total_soc_pct) || 0;
        const sbHours = Number(sbStats?.total_parked_hours) || 0;
        const sbPctDay = Number(sbStats?.avg_pct_per_day) || 0;

        const clActive = clStatsBat?.active_session || null;
        const clLiveKwh = clActive && !clActive.gridPowered ? Number(clActive.kwh) || 0 : 0;
        const clLiveSoc = clActive && !clActive.gridPowered ? Number(clActive.socDrop) || 0 : 0;
        const clKwh = (Number(clStatsBat?.total_kwh ?? sbStats?.climate_total_kwh) || 0) + clLiveKwh;
        const clPct = (Number(clStatsBat?.total_soc_pct ?? sbStats?.climate_total_soc_pct) || 0) + clLiveSoc;
        const clCnt = (Number(clStatsBat?.total_sessions) || 0) + (clActive ? 1 : 0);

        const livePark = sbStats?.active_park || null;
        const sbLiveEl = root.getElementById("sh-sb-live");
        if (sbLiveEl) {
          if (livePark && Number(livePark.durationMin) >= 15) {
            const durStr = this._formatDuration(Number(livePark.durationMin));
            const pKwh = Number(livePark.kwh) || 0;
            const pDrop = Number(livePark.socDrop) || 0;
            if (pDrop >= 0.1) {
              const valStr = `-${fmtNum(pKwh, 1)} kWh (-${fmtNum(pDrop, 1)} %)`;
              sbLiveEl.innerHTML = `${this._ico("mdi:parking", "tone-muted")}${this._escXml(this._t("standby_live_park", { dur: durStr, val: valStr }))}`;
            } else {
              sbLiveEl.innerHTML = `${this._ico("mdi:parking", "tone-muted")}${this._escXml(this._t("standby_live_zero", { dur: durStr }))}`;
            }
            sbLiveEl.classList.remove("hidden");
          } else {
            sbLiveEl.classList.add("hidden");
          }
        }

        root.getElementById("sh-sb-pure-kwh").textContent = `${fmtNum(sbKwh, 1)} kWh`;
        root.getElementById("sh-sb-pure-rate").textContent =
          sbHours >= 2
            ? this._t("standby_per_day", { pct: fmtNum(sbPctDay, 1) })
            : this._t("standby_none");
        const sbCostStr = sbKwh > 0.05 ? ` · ~${this._fmtMoney(sbKwh * avgPrice, 2)}` : "";
        const sbSubParts = [];
        if (sbPct > 0.05) sbSubParts.push(this._t("clim_usage_bat_pct", { pct: fmtNum(sbPct, 1) }));
        if (sbHours >= 1) sbSubParts.push(this._t("standby_parked_h", { h: fmtNum(sbHours, sbHours >= 100 ? 0 : 1) }));
        root.getElementById("sh-sb-pure-sub").textContent = sbSubParts.length
          ? `${sbSubParts.join(" · ")}${sbCostStr}`
          : this._t("standby_none");

        root.getElementById("sh-sb-clim-kwh").textContent = `${fmtNum(clKwh, 1)} kWh`;
        root.getElementById("sh-sb-clim-pct").textContent = this._t("clim_usage_bat_pct", {
          pct: fmtNum(clPct, clPct >= 100 ? 0 : 1),
        });
        const clCntLbl =
          clCnt === 1 ? this._t("clim_usage_sess_one") : this._t("clim_usage_sess_many", { n: clCnt });
        const clCostStr = clKwh > 0.05 ? ` · ~${this._fmtMoney(clKwh * avgPrice, 2)}` : "";
        root.getElementById("sh-sb-clim-sub").textContent = `${clCntLbl}${clCostStr}`;

        const totParkedKwh = sbKwh + clKwh;
        const totParkedPct = sbPct + clPct;
        const totCostPart = totParkedKwh > 0.05 ? ` · ~${this._fmtMoney(totParkedKwh * avgPrice, 2)}` : "";
        root.getElementById("sh-sb-total-foot").textContent = this._t("standby_total_foot", {
          kwh: fmtNum(totParkedKwh, 1),
          pct: fmtNum(totParkedPct, totParkedPct >= 100 ? 0 : 1),
          cost: totCostPart,
        });
        const sbTileVal = root.getElementById("sh-sb-tile-val");
        const sbTileSub = root.getElementById("sh-sb-tile-sub");
        if (sbTileVal) sbTileVal.textContent = `${fmtNum(totParkedKwh, 1)} kWh`;
        if (sbTileSub) {
          sbTileSub.textContent = sbHours >= 2
            ? this._t("standby_per_day", { pct: fmtNum(sbPctDay, 1) })
            : this._t("bat_pct_short", { pct: fmtNum(totParkedPct, 1) });
        }
      }
    }
    const sbOpenBtn = root.getElementById("sh-standby-open-btn");
    if (sbOpenBtn) sbOpenBtn.classList.toggle("hidden", !showSbCard);
    const batRangeBtn = root.getElementById("sh-bat-range-open-btn");
    if (batRangeBtn) batRangeBtn.classList.toggle("st-bento-span2", !showSbCard);

    const rMainEl = root.getElementById("sh-bat-range-tile-main");
    const rSubEl = root.getElementById("sh-bat-range-tile-sub");
    const isDeBat = this._lang() === "de";
    const rtKmTxt = root.getElementById("sh-bat-rm-rt-km")?.textContent || "–";
    const owKmTxt = root.getElementById("sh-bat-rm-ow-km")?.textContent || "–";
    if (rMainEl) {
      if (rtKmTxt !== "–" || owKmTxt !== "–") {
        rMainEl.innerHTML = `<span class="sheet-mini-val" style="font-size:14.5px;">⇄ ${rtKmTxt}</span><span class="sheet-mini-sub" style="font-weight:700;">· → ${owKmTxt}</span>`;
      } else {
        rMainEl.innerHTML = `<span class="sheet-mini-val" style="font-size:14px;">${isDeBat ? "Reichweite &amp; Karte" : "Range &amp; Map"}</span>`;
      }
    }
    if (rSubEl) {
      rSubEl.textContent = isDeBat
        ? "Karte, Reserve & Real-Reichweite pro Ladung"
        : "Map, reserve & real-world range per charge";
    }

    // Render Cycles Card
    const cycInfo = this._getBatteryCyclesInfo();
    const cycValEl = root.getElementById("sh-cycles-val");
    const cycValPopEl = root.getElementById("sh-cycles-val-popup");
    const cycSubEl = root.getElementById("sh-cycles-formula-sub");
    const cycTileSub = root.getElementById("sh-cycles-tile-sub");
    const cycEditRow = root.getElementById("sh-cycles-edit-row");
    const cycInp = root.getElementById("sh-cycles-input");
    if (cycValEl) cycValEl.textContent = fmtNum(cycInfo.cycles, 1);
    if (cycValPopEl) cycValPopEl.textContent = fmtNum(cycInfo.cycles, 1);
    if (cycTileSub) {
      cycTileSub.textContent = cycInfo.isDirect
        ? (isDeBat ? "Fahrzeugsensor" : "Vehicle sensor")
        : (isDeBat ? `Basis ${fmtNum(cycInfo.baseline, 1)}` : `Base ${fmtNum(cycInfo.baseline, 1)}`);
    }
    if (cycSubEl) {
      cycSubEl.textContent = cycInfo.isDirect
        ? this._t("cycles_direct")
        : this._t("cycles_formula", { b: fmtNum(cycInfo.baseline, 1), cap: fmtNum(cycInfo.cap, 0) });
    }
    const cycToggleBtn = root.getElementById("sh-cycles-edit-toggle");
    if (cycToggleBtn) {
      cycToggleBtn.classList.toggle("hidden", cycInfo.isDirect);
      cycToggleBtn.classList.toggle("active", !cycInfo.isDirect && this._cyclesEditOpen);
    }
    if (cycEditRow) cycEditRow.classList.toggle("hidden", cycInfo.isDirect || !this._cyclesEditOpen);
    if (cycInp && root.activeElement !== cycInp && !cycInp.value) {
      cycInp.placeholder = fmtNum(cycInfo.cycles, 1);
    }

    // Render V2L / V2X Tab
    if (v2x.hasV2x && this._batteryTab === "v2x") {
      const kwEl = root.getElementById("sh-v2x-kw");
      const stEl = root.getElementById("sh-v2x-status-sub");
      const kwhEl = root.getElementById("sh-v2x-kwh");
      const cntEl = root.getElementById("sh-v2x-sessions-sub");
      const savEl = root.getElementById("sh-v2x-savings");
      const remEl = root.getElementById("sh-v2x-rem-sub");
      const listEl = root.getElementById("sh-v2x-list");

      if (kwEl) kwEl.textContent = `${fmtNum(v2x.powerKw, 1)} kW`;
      if (stEl) stEl.textContent = v2x.active ? this._t("v2x_active") : this._t("v2x_idle");
      if (kwhEl) kwhEl.textContent = `${fmtNum(v2x.totalKwh, 1)} kWh`;
      if (cntEl) cntEl.textContent = this._t("v2x_sessions_cnt", { n: v2x.sessions.length });
      if (savEl) savEl.textContent = this._fmtMoney(v2x.totalSavings, 2);
      if (remEl) {
        remEl.textContent =
          v2x.active && v2x.remMins > 0
            ? this._t("v2x_rem_time", { t: this._formatDuration(v2x.remMins) })
            : this._t("v2x_rem_none");
      }
      if (listEl) {
        if (!v2x.sessions.length) {
          listEl.innerHTML = `<div class="empty-note">${this._t("v2x_empty")}</div>`;
        } else {
          listEl.innerHTML = v2x.sessions
            .map((s) => {
              const sKwh = Number(s.kwh) || 0;
              const sKw = Number(s.peakKw ?? s.peak_power_kw ?? s.kw) || 0;
              const sSav = Number(s.savings ?? s.net_savings);
              const note = String(s.note || s.location || s.mode || "V2L / V2X").trim();
              return `
                <div class="abo-row">
                  <div class="abo-main">
                    <div class="abo-title-line"><span class="abo-dot once"></span><span class="abo-name">${this._escXml(note)}</span></div>
                    <div class="abo-sub">${formatDeDate(s.date)}${s.time ? ` · ${s.time}` : ""}${sKw > 0 ? ` · Peak ${fmtNum(sKw, 1)} kW` : ""}</div>
                  </div>
                  <div class="abo-right">
                    <div class="abo-amount-col">
                      <b class="abo-price">-${fmtNum(sKwh, 1)} kWh</b>
                      ${Number.isFinite(sSav) ? `<span class="abo-rate">+${this._fmtMoney(sSav, 2)}</span>` : ""}
                    </div>
                  </div>
                </div>`;
            })
            .join("");
        }
      }
      return;
    }

    root.querySelectorAll("#sh-soc-range-toggle .mini-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.range === this._socRange);
    });

    const rawPts = is10d ? this._socHistory10d : this._socHistory24h;
    const pts = (
      rawPts.length >= 2
        ? rawPts.map((p) => ({ ...p }))
        : is10d
        ? this._getFallbackSoc10d(soc)
        : this._getFallbackSoc24h(soc)
    );
    if (pts.length >= 2 && liveSoc !== null) {
      pts[pts.length - 1].value = useSubSoc ? liveSoc : Math.round(liveSoc);
    }

    const chartDigits = useSubSoc ? 1 : 0;
    this._renderSplineChart(
      root.getElementById("sh-soc-chart"),
      pts, "%", this._activeSocIdx, "grad-soc-curve",
      (ratio) => {
        this._activeSocIdx = ratio;
      },
      null, null, chartDigits,
      {
        tsFormat: is10d ? "date_time" : "time",
        adaptiveBounds: { hardMin: 0, hardMax: 100, fullRangeThreshold: 55, minSpan: 12, step: 5 },
        showYLabels: true,
        yLabelFormat: (v) => `${Math.round(v)} %`,
      }
    );

    this._renderBatteryRealRangeCard();
    this._renderSinceLastChargeCard?.();
    this._renderTempRangeCurve?.();
    this._renderBatteryHygiene?.();
    this._onSheetRenderedMotion("sheet-battery", `${this._batteryTab}|${this._socRange}`);
  }

  _renderBatteryRealRangeCard() {
    const root = this.shadowRoot;
    const rangeBox = root?.getElementById("sh-bat-range-body");
    if (!rangeBox) return;

    const cap = this._getCapacityKwh();
    const allValidTrips = (this._trips || []).filter(
      (t) => Number(t.km) >= 1 && Number(t.kwh) > 0 && Number(t.consumption) >= 6 && Number(t.consumption) <= 55
    );
    const calcGroup = (subset) => {
      if (!subset.length) return null;
      const km = subset.reduce((s, t) => s + Number(t.km), 0);
      const kwh = subset.reduce((s, t) => s + Number(t.kwh), 0);
      if (km < 1 || kwh <= 0) return null;
      const cons = (kwh / km) * 100;
      const fullKm = (cap / cons) * 100;
      return {
        tripsCount: subset.length,
        km: Math.round(km),
        cons,
        fullKm,
        km80: fullKm * 0.8,
        km1080: fullKm * 0.7,
      };
    };

    const rangeOverall = calcGroup(allValidTrips);
    const rangeDaily = calcGroup(allValidTrips.filter((t) => !this._isLongDistanceTrip(t)));
    const rangeLong = calcGroup(allValidTrips.filter((t) => this._isLongDistanceTrip(t)));

    const dUnit = this._distUnit();
    const cUnit = this._consumptionUnitLabel();
    const fmtR = (kmVal) => `${fmtNum(this._convDist(kmVal), 0)} ${dUnit}`;

    if (!rangeOverall) {
      rangeBox.innerHTML = `<div class="empty-note">${this._t("no_cons_period")}</div>`;
      return;
    }

    const renderBox = (title, icon, grp, accentBorder = false) => {
      if (!grp) {
        return `
          <div class="cstats-range-col">
            <div class="cstats-range-head"><ha-icon icon="${icon}" style="--mdc-icon-size:15px;"></ha-icon><span>${title}</span></div>
            <div class="sheet-sub" style="font-size:11px;margin-top:6px;">${this._escXml(this._t("too_few_trips"))}</div>
          </div>`;
      }
      return `
        <div class="cstats-range-col ${accentBorder ? "is-long" : ""}">
          <div class="cstats-range-head"><ha-icon icon="${icon}" style="--mdc-icon-size:15px;"></ha-icon><span>${title}</span></div>
          <div class="cstats-range-main">${fmtR(grp.fullKm)} <span class="cstats-range-tag">100 %</span></div>
          <div class="cstats-range-line"><span>80 % Limit</span><b>${fmtR(grp.km80)}</b></div>
          <div class="cstats-range-line"><span>${this._escXml(this._t("range_hub_10_80"))}</span><b>${fmtR(grp.km1080)}</b></div>
          <div class="sheet-sub" style="font-size:10.5px;margin-top:4px;">${this._avgMark()} ${this._fmtConsumptionVal(grp.cons)} ${cUnit} · ${this._escXml(this._t("trips_count_lbl", { n: grp.tripsCount }))}</div>
        </div>`;
    };

    let deltaHtml = "";
    if (rangeDaily && rangeLong) {
      const diffFull = rangeLong.fullKm - rangeDaily.fullKm;
      const diff80 = rangeLong.km80 - rangeDaily.km80;
      const diffPct = Math.round((diffFull / Math.max(1, rangeDaily.fullKm)) * 100);
      const sign = diffFull >= 0 ? "+" : "−";
      const cls = diffFull >= 0 ? "is-pos" : "is-neg";
      const explain =
        diffFull < 0
          ? this._t("long_range_drop_note")
          : this._t("long_range_rise_note");
      deltaHtml = `
        <div class="cstats-range-delta ${cls}">
          <div style="font-weight:700;font-size:12px;">
            ${this._escXml(this._t("cstats_range_delta_line", { df: `${sign}${fmtR(Math.abs(diffFull))}`, dp: `${sign}${Math.abs(diffPct)}`, d80: `${sign}${fmtR(Math.abs(diff80))}` }))}
          </div>
          <div class="sheet-sub" style="font-size:11px;margin-top:2px;">${explain}</div>
        </div>`;
    }

    rangeBox.innerHTML = `
      <div class="cstats-range-overall">
        <div><span class="sheet-sub" style="font-size:11px;">${this._t("cstats_range_full")} (${fmtNum(cap, 0)} kWh)</span><b>${fmtR(rangeOverall.fullKm)}</b></div>
        <div><span class="sheet-sub" style="font-size:11px;">${this._t("cstats_range_80")}</span><b>${fmtR(rangeOverall.km80)}</b></div>
        <div><span class="sheet-sub" style="font-size:11px;">${this._t("cstats_range_1080")}</span><b>${fmtR(rangeOverall.km1080)}</b></div>
      </div>
      <div class="cstats-range-grid">
        ${renderBox(this._t("cstats_range_daily"), "mdi:city-variant-outline", rangeDaily, false)}
        ${renderBox(this._t("cstats_range_long", { d: this._fmtDist(80, 0) }), "mdi:highway", rangeLong, true)}
      </div>
      ${deltaHtml}
    `;
  }
};
