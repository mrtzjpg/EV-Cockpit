import { KM_PER_MILE } from "../constants.js";
import { fmtNum, formatDeDate, formatShortDate, toIsoDate } from "../helpers/format.js";
import { tr } from "../i18n/index.js";

export const StatsRenderMixin = (Base) => class extends Base {

  _renderStatsSheet() {
    const root = this.shadowRoot;
    const sum = this._computeStatsSummary();

    root.querySelectorAll("#stats-tabs .seg-tab").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === this._statsTab);
    });
    root.getElementById("stats-pane-usage").classList.toggle("hidden", this._statsTab !== "usage");
    root.getElementById("stats-pane-trips").classList.toggle("hidden", this._statsTab !== "trips");
    root.getElementById("stats-pane-costs").classList.toggle("hidden", this._statsTab !== "costs");

    const badge = root.getElementById("stats-source-badge");
    if (this._tripsSource === "integration" || this._chargesSource === "integration") {
      badge.classList.add("hidden");
    } else if (this._tripsSource === "json" || this._chargesSource === "json") {
      badge.textContent = this._t("src_stats_json");
      badge.classList.remove("hidden");
    } else if (this._tripsSource === "ha_history" || this._chargesSource === "ha_history") {
      badge.textContent = this._t("src_stats_ha");
      badge.classList.remove("hidden");
    } else if (this._tripsSource === "demo" && !this._odoDaily.length) {
      badge.textContent = this._t("src_stats_demo");
      badge.classList.remove("hidden");
    } else {
      badge.classList.add("hidden");
    }

    const dUnit = this._distUnit();
    const daysShort = this._daysShort();

    if (this._statsTab === "usage") {
      // 1. Zeitraum-Umschalter: 7 Tage / Monat / Jahr / Absolut + Navigation
      root.querySelectorAll("#st-period-toggle .mini-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.period === this._statsPeriodMode);
      });

      const navRow = root.getElementById("st-period-nav");
      const prevBtn = root.getElementById("st-period-prev");
      const nextBtn = root.getElementById("st-period-next");
      const navLbl = root.getElementById("st-period-label");

      if (this._statsPeriodMode === "all" || this._statsPeriodMode === "since_charge") {
        navRow.classList.add("hidden");
      } else if (this._statsPeriodMode === "7d") {
        navRow.classList.remove("hidden");
        const b7 = this._getSelected7dBounds();
        this._statsWeekOffset = b7.offset;
        navLbl.textContent = b7.label;
        prevBtn.disabled = b7.offset >= b7.maxOffset;
        nextBtn.disabled = b7.offset <= 0;
      } else {
        navRow.classList.remove("hidden");
        const list = this._statsPeriodMode === "month" ? this._getAvailableMonths() : this._getAvailableYears();
        const curVal = this._statsPeriodMode === "month" ? this._statsSelectedMonth : this._statsSelectedYear;
        let idx = list.indexOf(curVal);
        if (idx === -1) {
          idx = 0;
          if (this._statsPeriodMode === "month") this._statsSelectedMonth = list[0];
          else this._statsSelectedYear = list[0];
        }
        navLbl.textContent =
          this._statsPeriodMode === "month"
            ? this._formatMonthLabel(list[idx])
            : this._t("calendar_year", { y: list[idx] });
        prevBtn.disabled = idx >= list.length - 1;
        nextBtn.disabled = idx <= 0;
      }

      const pStats = this._computePeriodStats();
      const pDispDist = this._convDist(pStats.km);
      const curEffP = this._getActiveEfficiencyPeriod();
      const isDeMini = this._lang() === "de";
      const calInfoSt = this._getConsumptionBaselineInfo();
      const stConsIsEst = pStats.tripCount === 0 && !calInfoSt.active;

      root.getElementById("st-avg-cons").textContent = `${stConsIsEst ? "~" : ""}${this._fmtConsumptionVal(pStats.cons)}`;
      root.getElementById("st-avg-cons-unit").textContent = this._consumptionUnitLabel();
      root.getElementById("st-cons-sub").textContent = stConsIsEst
        ? this._t("estimated")
        : `${fmtNum(pStats.totalKwh, 0)} kWh`;

      const cBadge = root.getElementById("st-cons-score-badge");
      const cTrend = root.getElementById("st-cons-score-trend");
      const dKpdPill = root.getElementById("st-dist-kpd-pill");
      const dMobEl = root.getElementById("st-dist-mobility-sub");
      if (cBadge) {
        const scNum = curEffP && Number.isFinite(Number(curEffP.score)) ? Math.round(Number(curEffP.score)) : null;
        if (scNum !== null) {
          const sCol = this._scoreColorHex(scNum);
          cBadge.classList.remove("hidden");
          cBadge.style.color = sCol;
          cBadge.textContent = `${scNum}`;
        } else {
          cBadge.classList.add("hidden");
        }
      }
      if (dKpdPill) {
        const kpdV = curEffP && Number.isFinite(Number(curEffP.km_per_day)) && Number(curEffP.km_per_day) > 0 ? Number(curEffP.km_per_day) : null;
        if (kpdV !== null) {
          dKpdPill.classList.remove("hidden");
          dKpdPill.textContent = `${fmtNum(this._convDist(kpdV), 0)} ${dUnit}/${isDeMini ? "Tag" : "d"}`;
        } else {
          dKpdPill.classList.add("hidden");
        }
      }
      const compM = curEffP?.comparison || null;
      if (cTrend) {
        if (compM && Number.isFinite(Number(compM.score_delta))) {
          const sd = Math.round(Number(compM.score_delta));
          const prevL = isDeMini ? (compM.prev_label_de || compM.prev_label_en || "") : (compM.prev_label_en || compM.prev_label_de || "");
          const pfx = isDeMini ? (compM.prefix_de || "") : (compM.prefix_en || "");
          const ptsL = isDeMini ? "Pkt" : "pts";
          cTrend.classList.remove("hidden", "is-good", "is-bad");
          if (sd > 0) {
            cTrend.classList.add("is-good");
            cTrend.innerHTML = `${this._escXml(pfx)}<ha-icon class="ev-ico-inline" icon="mdi:trending-up"></ha-icon>+${sd} ${ptsL} vs. ${this._escXml(prevL)}`;
          } else if (sd < 0) {
            cTrend.classList.add("is-bad");
            cTrend.innerHTML = `${this._escXml(pfx)}<ha-icon class="ev-ico-inline" icon="mdi:trending-down"></ha-icon>${sd} ${ptsL} vs. ${this._escXml(prevL)}`;
          } else {
            cTrend.innerHTML = `${this._escXml(pfx)}<ha-icon class="ev-ico-inline" icon="mdi:trending-neutral"></ha-icon>±0 ${ptsL} vs. ${this._escXml(prevL)}`;
          }
        } else {
          cTrend.classList.add("hidden");
        }
      }
      if (dMobEl) {
        if (compM && Number.isFinite(Number(compM.km_per_day_delta_pct))) {
          const kPct = Math.round(Number(compM.km_per_day_delta_pct));
          const prevL = isDeMini ? (compM.prev_label_de || compM.prev_label_en || "") : (compM.prev_label_en || compM.prev_label_de || "");
          const pfx = isDeMini ? (compM.prefix_de || "") : (compM.prefix_en || "");
          const vsTxt = prevL ? ` vs. ${this._escXml(prevL)}` : "";
          dMobEl.classList.remove("hidden", "is-eco");
          if (compM.less_driving) {
            dMobEl.classList.add("is-eco");
            const sKwh = Number(compM.saved_kwh || 0);
            const saveBit = sKwh >= 1.0 ? ` (~${fmtNum(sKwh, 0)} kWh)` : "";
            dMobEl.innerHTML = `${this._ico("mdi:leaf", "tone-accent")}${this._escXml(pfx)}${kPct} % ${isDeMini ? "weniger" : "less"}${this._escXml(saveBit)}`;
          } else if (compM.more_driving) {
            dMobEl.innerHTML = `${this._ico("mdi:car-outline", "tone-muted")}${this._escXml(pfx)}+${kPct} % ${isDeMini ? "mehr" : "more"}${vsTxt}`;
          } else {
            dMobEl.innerHTML = `${this._ico("mdi:car-outline", "tone-muted")}${this._escXml(pfx)}≈ ${isDeMini ? "stabil" : "steady"}${vsTxt}`;
          }
        } else {
          dMobEl.classList.add("hidden");
        }
      }
      const stEquivEl = root.getElementById("st-cons-equiv");
      if (stEquivEl) {
        const eqTxt = this._isEnergyEquivalentEnabled() ? this._fmtEnergyEquivalent(pStats.cons, true) : "";
        stEquivEl.textContent = eqTxt;
        stEquivEl.classList.toggle("hidden", !eqTxt);
      }

      root.getElementById("st-period-km").textContent = `${fmtNum(pDispDist, pDispDist >= 100 ? 0 : 1)} ${dUnit}`;
      const tripWord = pStats.tripCount === 1 ? this._t("trip_one") : this._t("trip_many");
      root.getElementById("st-period-km-sub").textContent = `${pStats.tripCount} ${tripWord}`;
      const projInlineEl = root.getElementById("st-period-proj-sub");
      if (projInlineEl) {
        const showProj = this._statsPeriodMode === "year";
        projInlineEl.classList.toggle("hidden", !showProj);
        if (showProj) {
          projInlineEl.innerHTML = `${this._ico("mdi:trending-up", "tone-accent")}~${this._escXml(this._fmtDist(pStats.projectedYearKm, 0))} / ${this._escXml(String(pStats.selYearNum))}`;
          projInlineEl.title = pStats.projectionSub;
        }
      }

      // 2. Hauptchart: 7-Tage-Balken im 7d-Modus (inkl. Blättern in frühere Wochen), sonst Verbrauchsentwicklung
      if (this._statsPeriodMode === "7d") {
        const b7 = this._getSelected7dBounds();
        const rawDays =
          b7.offset === 0 && this._odoDaily.length
            ? this._odoDaily.map((d) => {
                const dt = new Date(`${d.date}T12:00:00`);
                const lbl = Number.isNaN(dt.getTime()) ? d.label : daysShort[(dt.getDay() + 6) % 7];
                return { ...d, label: lbl };
              })
            : b7.dates.map((iso) => {
                const dt = new Date(`${iso}T12:00:00`);
                const km = this._trips.filter((t) => t.date === iso).reduce((s, t) => s + t.km, 0);
                return { date: iso, label: daysShort[(dt.getDay() + 6) % 7], value: km };
              });
        const barData = rawDays.map((d) => {
          const dayTrips = this._trips.filter((t) => t.date === d.date);
          const withE = dayTrips.filter((t) => t.kwh > 0 && t.km > 0);
          const eKm = withE.reduce((s, t) => s + t.km, 0);
          const eKwh = withE.reduce((s, t) => s + t.kwh, 0);
          const dayCons = eKm >= 3 && eKwh > 0 ? (eKwh / eKm) * 100 : sum.avgCons;
          const dispVal = Math.round(this._convDist(d.value) * 10) / 10;
          const consLabel = d.value > 0 ? ` · ${this._fmtConsumptionVal(dayCons)} ${this._consumptionUnitLabel()}` : "";
          const datePrefix = b7.offset > 0 && d.date ? `${formatShortDate(d.date)} · ` : "";
          return {
            ...d,
            value: dispVal,
            pillText: `${datePrefix}${fmtNum(dispVal, dispVal >= 100 ? 0 : 1)} ${dUnit}${consLabel}`,
          };
        });
        root.getElementById("st-cons-trend-title").textContent = this._t("mileage_7d");
        root.getElementById("st-cons-trend-sub").textContent = dUnit;
        this._renderBarChart(
          root.getElementById("st-cons-trend-chart"),
          barData,
          dUnit,
          this._activeBarIdx,
          (idx) => {
            this._activeBarIdx = idx;
            this._renderStatsSheet();
          }
        );
      } else {
        const trendSeries = this._buildPeriodConsumptionSeries();
        root.getElementById("st-cons-trend-title").textContent = trendSeries.title;
        root.getElementById("st-cons-trend-sub").textContent = trendSeries.sub;
        this._renderPeriodConsumptionChart(root.getElementById("st-cons-trend-chart"), trendSeries);
      }

      // 3b. Effizienz-Score (1-100) & Winterreifen-Abgleich
      this._renderStatsEfficiencyCard();
      this._renderRecurringRoutesCard?.();

      // 4. Bordcomputer-Verbrauchskalibrierung (einheiten- & sprachabhängig)
      const calInfo = this._getConsumptionBaselineInfo();
      const calSubEl = root.getElementById("st-cons-cal-sub");
      const calResetBtn = root.getElementById("st-cons-cal-reset");
      const calDistUnitEl = root.getElementById("st-cons-cal-dist-unit");
      const calConsUnitEl = root.getElementById("st-cons-cal-cons-unit");
      const calDistInp = root.getElementById("st-cons-cal-dist");
      const calConsInp = root.getElementById("st-cons-cal-val");
      const cUnitLbl = this._consumptionUnitLabel();
      const cUnitCode = this._effectiveConsumptionUnit();

      if (calDistUnitEl) calDistUnitEl.textContent = dUnit;
      if (calConsUnitEl) calConsUnitEl.textContent = cUnitLbl;
      if (calConsInp) {
        const cStep = cUnitCode === "wh_km" || cUnitCode === "wh_mi" ? "1" : cUnitCode === "mi_kwh" ? "0.01" : "0.1";
        calConsInp.step = cStep;
        if (root.activeElement !== calConsInp && !calConsInp.value) {
          const phVal = calInfo.active ? calInfo.kwh_100 : sum.avgCons;
          calConsInp.placeholder = this._fmtConsumptionVal(phVal);
        }
      }
      if (calDistInp && root.activeElement !== calDistInp && !calDistInp.value) {
        const phKm = calInfo.active ? calInfo.km : Math.max(100, Math.round(sum.tripKmTotal || 1000));
        calDistInp.placeholder = fmtNum(this._convDist(phKm), 0);
      }
      if (calResetBtn) calResetBtn.classList.toggle("hidden", !calInfo.active);
      const calPopupSub = root.getElementById("st-cons-cal-popup-sub");

      // 4b. Einheitliche Straßenarten-Kachel (Verbrauch + Soll + Score aus einer einzigen konsistenten Datenquelle)
      const rcStatsList = root.getElementById("st-road-class-list");
      const rcTitleEl = root.getElementById("st-rc-title");
      const rcUnitEl = root.getElementById("st-rc-unit");
      if (rcTitleEl) rcTitleEl.textContent = isDeMini ? "Straßenarten" : "Road Types";
      if (rcUnitEl) rcUnitEl.textContent = cUnitLbl;
      if (rcStatsList) {
        let pTrips = this._trips;
        if (this._statsPeriodMode === "since_charge") {
          const cutoff = Number(this._integrationEntry?.charge_insights?.since_last_charge?.charge_end_ts || 0);
          pTrips = cutoff > 0 ? this._trips.filter((tr) => Number(tr.ts || 0) > cutoff) : [];
        } else if (this._statsPeriodMode === "7d") {
          const b7 = this._getSelected7dBounds();
          pTrips = this._trips.filter((tr) => tr.date && tr.date >= b7.startIso && tr.date <= b7.endIso);
        } else if (this._statsPeriodMode === "month") {
          pTrips = this._trips.filter((tr) => tr.date?.startsWith(this._statsSelectedMonth));
        } else if (this._statsPeriodMode === "year") {
          pTrips = this._trips.filter((tr) => tr.date?.startsWith(this._statsSelectedYear));
        }
        const rcFallback = this._computePeriodRoadStats(pTrips, pStats.cons || sum.avgCons);
        const effRcMap = curEffP?.road_classes || {};
        const backendRcKm =
          (Number(effRcMap.urban?.km) || 0) +
          (Number(effRcMap.rural?.km) || 0) +
          (Number(effRcMap.motorway?.km) || 0);
        const useUnifiedBackendRc = backendRcKm >= 1.0;

        const rcDefs = [
          { key: "urban", label: this._t("road_urban"), color: "#10b981" },
          { key: "rural", label: this._t("road_rural"), color: "#3b82f6" },
          { key: "motorway", label: this._t("road_motorway"), color: "#f59e0b" },
        ];

        rcStatsList.innerHTML = rcDefs
          .map((def) => {
            const fb = rcFallback.items.find((x) => x.key === def.key) || { km: 0, sharePct: 0, consKwh100: null };
            const be = effRcMap[def.key] || null;
            const useBe = useUnifiedBackendRc && be;
            const kmVal = useBe ? Number(be.km || 0) : Number(fb.km || 0);
            const shareVal = useBe ? Number(be.share_pct || 0) : Number(fb.sharePct || 0);
            const actVal = useBe
              ? (Number.isFinite(Number(be.actual_cons)) ? Number(be.actual_cons) : null)
              : (fb.consKwh100 !== null ? Number(fb.consKwh100) : null);
            const expVal = be && Number.isFinite(Number(be.expected_cons)) ? Number(be.expected_cons) : null;
            const rScore = be && Number.isFinite(Number(be.score)) ? Math.round(Number(be.score)) : null;
            const rCol = rScore !== null ? this._scoreColorHex(rScore) : "var(--ev-muted)";
            const scoreTag =
              rScore !== null
                ? `<span class="st-rc-score-tag" style="color:${rCol};">${rScore}</span>`
                : `<span class="sheet-sub" style="font-size:10px;">–</span>`;
            const actTxt = actVal !== null ? this._fmtConsumptionVal(actVal) : "–";
            const kmTxt = this._fmtDist(kmVal, kmVal >= 10 || kmVal === 0 ? 0 : 1);
            return `
              <div class="st-rc-row">
                <div class="st-rc-line1">
                  <span style="display:inline-flex;align-items:center;gap:5px;font-weight:700;min-width:0;">
                    <span style="width:7px;height:7px;border-radius:50%;background:${def.color};flex-shrink:0;"></span>
                    <span>${def.label}</span>
                  </span>
                  ${scoreTag}
                </div>
                <div class="st-rc-line2">
                  <span style="font-weight:800;color:var(--ev-text);">${actTxt}</span>
                  <span style="font-size:10px;color:var(--ev-muted);">${fmtNum(shareVal, 0)} % · ${kmTxt}</span>
                </div>
                <div style="height:4px;border-radius:999px;background:var(--ev-tile-border);overflow:hidden;margin-top:2px;">
                  <div style="height:100%;width:${Math.min(100, Math.max(0, shareVal))}%;background:${def.color};border-radius:999px;"></div>
                </div>
              </div>`;
          })
          .join("");
      }

      this._renderSpeedAndOptimalCard();

      const fullCalTxt = calInfo.active
        ? this._t("cons_cal_active", {
            dist: this._fmtDist(calInfo.km, calInfo.km >= 100 ? 0 : 1),
            cons: this._fmtConsumptionVal(calInfo.kwh_100),
            u: cUnitLbl,
            delta: calInfo.deltaKm >= 0.5
              ? this._t("cons_cal_delta", { d: this._fmtDist(calInfo.deltaKm, calInfo.deltaKm >= 100 ? 0 : 1) })
              : "",
          })
        : this._t("cons_cal_hint");
      if (calPopupSub) calPopupSub.textContent = fullCalTxt;
      if (calSubEl) {
        calSubEl.textContent = calInfo.active
          ? (isDeMini ? "Aktiv" : "Active")
          : (isDeMini ? "Abgleichen" : "Calibrate");
      }
      const calBtnTitle = root.getElementById("st-cons-cal-btn-title");
      if (calBtnTitle) calBtnTitle.textContent = isDeMini ? "Kalibrierung" : "Calibration";
      const commTitle = root.getElementById("st-community-bar-title");
      if (commTitle) commTitle.textContent = "Community";
      const commSub = root.getElementById("st-community-bar-sub");
      if (commSub) commSub.textContent = isDeMini ? "Export & Freunde" : "Export & friends";
      this._renderFriendsSummaryCard();
    }

    if (this._statsTab === "trips") {
      const canMerge = this._tripsSource === "integration" && this._trips.length >= 2;
      const mToggle = root.getElementById("trip-merge-toggle");
      const mBar = root.getElementById("trip-merge-bar");
      const mConfirm = root.getElementById("trip-merge-confirm");
      const mConfirmLbl = root.getElementById("trip-merge-confirm-lbl");
      if (!canMerge && this._tripMergeMode) {
        this._tripMergeMode = false;
        this._tripMergeSelectedIds.clear();
      }

      if (mToggle) {
        mToggle.classList.toggle("hidden", !canMerge);
        mToggle.classList.toggle("active", this._tripMergeMode);
      }
      if (mBar) {
        mBar.classList.toggle("hidden", !this._tripMergeMode);
      }
      const selCount = this._tripMergeSelectedIds.size;
      if (mConfirm) mConfirm.disabled = selCount < 2;
      if (mConfirmLbl) mConfirmLbl.textContent = this._t("merge_confirm_btn", { n: Math.max(2, selCount) });

      root.querySelectorAll("#trip-view-toggle .mini-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.view === this._tripView);
      });
      root.getElementById("trip-cal-wrap").classList.toggle("hidden", this._tripView !== "calendar");
      root.getElementById("trip-list-wrap").classList.toggle("hidden", this._tripView !== "list");

      this._renderTripTagBarAndSummary();
      const filteredTrips = this._selectedTripTag
        ? this._trips.filter((tr) => Array.isArray(tr.tags) && this._getTripEffectiveTags(tr).some((tg) => tg.toLowerCase() === this._selectedTripTag.toLowerCase()))
        : this._trips;
      if (this._tripView === "calendar" && !this._selectedTripTag) {
        this._renderTripCalendar();
      } else {
        if (this._selectedTripTag) {
          root.getElementById("trip-cal-wrap").classList.add("hidden");
          root.getElementById("trip-list-wrap").classList.remove("hidden");
        }
        this._renderTripList(root.getElementById("st-trips-list"), filteredTrips);
      }
    }

    if (this._statsTab === "costs") {
      const costTodayIso = toIsoDate(new Date());
      const allTags = this._getAllExistingTags();
      const costTagBar = root.getElementById("cost-tag-filter-bar");
      const costTagSumCard = root.getElementById("cost-tag-summary-card");
      if (this._selectedCostTag && !allTags.some((x) => x.toLowerCase() === this._selectedCostTag.toLowerCase())) {
        this._selectedCostTag = "";
      }
      if (costTagBar) {
        if (!allTags.length) {
          costTagBar.classList.add("hidden");
        } else {
          costTagBar.classList.remove("hidden");
          costTagBar.innerHTML = [
            `<button type="button" class="tag-pill ${!this._selectedCostTag ? "active" : ""}" data-cost-tag-filter="">${this._escXml(this._t("filter_all"))}</button>`,
            ...allTags.map((tg) => {
              const isAct = this._selectedCostTag.toLowerCase() === tg.toLowerCase();
              const eTg = this._escXml(tg);
              return `<span role="button" tabindex="0" class="tag-pill ${isAct ? "active" : ""}"${this._tagStyleAttr(tg, isAct)} data-cost-tag-filter="${eTg}">${this._tagDotHtml(tg, true)}<span>#${eTg}</span></span>`;
            }),
          ].join("");
          costTagBar.querySelectorAll("[data-tag-color-pick]").forEach((btn) => {
            btn.addEventListener("click", (e) => {
              e.stopPropagation();
              this._openTagColorWheel(btn.dataset.tagColorPick);
            });
          });
          costTagBar.querySelectorAll("[data-cost-tag-filter]").forEach((btn) => {
            btn.addEventListener("click", (e) => {
              if (e.target.closest("[data-tag-color-pick]")) return;
              this._selectedCostTag = btn.dataset.costTagFilter || "";
              this._renderStatsSheet();
            });
          });
        }
      }

      const selCostTagLow = this._selectedCostTag ? this._selectedCostTag.toLowerCase() : "";
      const filteredCharges = selCostTagLow
        ? this._charges.filter((c) => this._getChargeEffectiveTags(c).some((x) => x.toLowerCase() === selCostTagLow))
        : this._charges;
      const allAbos = this._ensureAbosLoaded();
      const abos = selCostTagLow
        ? allAbos.filter((a) => Array.isArray(a.tags) && a.tags.some((x) => x.toLowerCase() === selCostTagLow))
        : allAbos;

      const acCost = filteredCharges.filter((c) => c.type === "AC").reduce((s, c) => s + c.cost, 0);
      const dcCost = filteredCharges.filter((c) => c.type === "DC").reduce((s, c) => s + c.cost, 0);
      const aboTotal = selCostTagLow
        ? abos.reduce((s, a) => s + this._getAboBillingInfo(a, costTodayIso).total, 0)
        : sum.abo;
      const totalAll = acCost + dcCost + aboTotal;

      const filtKwh = filteredCharges.reduce((s, c) => s + c.kwh, 0);
      const filtPurePrice = filtKwh > 0 ? (acCost + dcCost) / filtKwh : sum.pureAvgPrice;
      const filtEffPrice = filtKwh > 0 ? totalAll / filtKwh : sum.avgPrice;

      const tagTrips = selCostTagLow
        ? this._trips.filter((t) => this._getTripEffectiveTags(t).some((x) => x.toLowerCase() === selCostTagLow))
        : [];
      const tagTripKm = tagTrips.reduce((s, t) => s + (t.km || 0), 0);
      const tagTripEnergyCost = tagTrips.reduce((s, t) => s + (Number.isFinite(t.energyCost) ? t.energyCost : (t.kwh || 0) * sum.avgPrice), 0);
      const tagExtraCost = tagTrips.reduce((s, t) => s + (t.extraCostsTotal || 0), 0);
      const tagDriveTotal = tagTripEnergyCost + tagExtraCost;
      const tagGrandTotal = totalAll + tagExtraCost;

      const useTagTripCost100 = Boolean(selCostTagLow && tagTrips.length > 0 && tagTripKm > 0.5 && tagDriveTotal > 0);
      const filtCost100 = useTagTripCost100
        ? (tagDriveTotal / tagTripKm) * 100 * (this._isImperialDist() ? KM_PER_MILE : 1)
        : selCostTagLow
        ? sum.avgCons * filtEffPrice * (this._isImperialDist() ? KM_PER_MILE : 1)
        : sum.costPer100Disp;

      if (costTagSumCard) {
        if (!selCostTagLow) {
          costTagSumCard.classList.add("hidden");
        } else {
          costTagSumCard.classList.remove("hidden");
          const costParts = [
            `${this._ico("mdi:lightning-bolt", "tone-accent")}${this._escXml(this._t("tag_cost_charging", { n: filteredCharges.length }))} <b>${this._fmtMoney(acCost + dcCost, 2)}</b>`,
          ];
          if (aboTotal > 0) costParts.push(`${this._ico("mdi:ticket-outline", "tone-muted")}${this._escXml(this._t("tag_cost_passes"))} <b>${this._fmtMoney(aboTotal, 2)}</b>`);
          if (tagTrips.length > 0) costParts.push(`${this._ico("mdi:battery-charging-80", "tone-accent")}${this._escXml(this._t("tag_cost_drive_energy"))} <b>~${this._fmtMoney(tagTripEnergyCost, 2)}</b>`);
          if (tagExtraCost > 0) costParts.push(`${this._ico("mdi:highway", "tone-muted")}${this._escXml(this._t("tag_cost_extra_short"))} <b>${this._fmtMoney(tagExtraCost, 2)}</b>`);
          costTagSumCard.innerHTML = `
            <div class="sheet-row">
              <span class="sheet-kicker" style="display:inline-flex;align-items:center;gap:6px;">${this._tagDotHtml(this._selectedCostTag)}#${this._escXml(this._selectedCostTag)} · ${this._escXml(this._t("costs_and_split"))}</span>
              <b style="font-size:15px;color:var(--ev-accent-fg);">${this._fmtMoney(tagGrandTotal, 2)}</b>
            </div>
            <div class="sheet-sub" style="margin-top:4px;line-height:1.5;">
              ${costParts.join(" · ")}
            </div>
            ${this._buildTagSplitBoxHtml(tagTrips.length > 0 ? tagDriveTotal : tagGrandTotal, tagTrips.length > 0 ? tagGrandTotal : null)}
          `;
          costTagSumCard.querySelectorAll("[data-tag-color-pick]").forEach((btn) => {
            btn.addEventListener("click", (e) => {
              e.stopPropagation();
              this._openTagColorWheel(btn.dataset.tagColorPick);
            });
          });
          this._bindTagSplitControls(costTagSumCard);
        }
      }

      root.getElementById("st-cost-100").textContent = this._fmtMoney(filtCost100, 2);
      root.getElementById("st-cost-100-sub").textContent = useTagTripCost100
        ? this._t(tagExtraCost > 0 ? "tag_cost_real_with_extra" : "tag_cost_real_energy")
        : aboTotal > 0
        ? this._t("effective_incl_abo")
        : this._t("effective");
      root.getElementById("st-cost-kwh").textContent = this._fmtSubUnitPrice(filtEffPrice, 1);
      root.getElementById("st-cost-total-kwh").textContent =
        aboTotal > 0
          ? this._t("pure_price_sub", { p: this._fmtSubUnitPrice(filtPurePrice, 1), kwh: fmtNum(filtKwh, 1) })
          : this._t("charged_kwh_sub", { kwh: fmtNum(filtKwh, 1) });

      const segments = [
        { label: this._t("dc_fast_lbl"), value: dcCost, display: this._fmtMoney(dcCost, 2), color: "var(--ev-accent)" },
        { label: this._t("ac_charge_lbl"), value: acCost, display: this._fmtMoney(acCost, 2), color: "#38bdf8" },
      ];
      if (aboTotal > 0) {
        segments.push({ label: this._t("subs_lbl"), value: aboTotal, display: this._fmtMoney(aboTotal, 2), color: "#f59e0b" });
      }

      this._renderDonutChart(
        root.getElementById("st-cost-donut"),
        segments, this._fmtMoney(totalAll, 0), this._t("total_lbl")
      );
      const solarKwhTot = filteredCharges.reduce((s, x) => {
        if (x.solarKwh != null && x.solarKwh > 0) return s + x.solarKwh;
        if (x.solarPct != null && x.solarPct > 0 && x.kwh > 0) return s + (x.kwh * x.solarPct) / 100;
        return s;
      }, 0);
      const homeKwhTot = filteredCharges.filter((x) => x.isHome || x.solarPct != null).reduce((s, x) => s + (x.kwh || 0), 0);
      const pvSummaryEl = root.getElementById("st-cost-pv-summary");
      if (pvSummaryEl) {
        if (solarKwhTot >= 0.5 && homeKwhTot > 0) {
          const pctHome = Math.min(100, Math.round((solarKwhTot / homeKwhTot) * 100));
          pvSummaryEl.innerHTML = `${this._ico("mdi:white-balance-sunny", "tone-warn")}${this._escXml(this._t("pv_solar_lbl"))}: ${fmtNum(solarKwhTot, 1)} kWh (${pctHome} %)`;
          pvSummaryEl.classList.remove("hidden");
        } else {
          pvSummaryEl.classList.add("hidden");
        }
      }

      // Render Per-Charge ICE & CO2 Comparison Card
      const iceCard = root.getElementById("st-ice-card");
      if (iceCard) {
        if (!this._isIceComparisonEnabled()) {
          iceCard.classList.add("hidden");
        } else {
          const iceMeta = this._integrationEntry?.ice_comparison || {};
          const fuelType = String(iceMeta.fuel_type || "petrol").toLowerCase();
          const fuelLbl = this._t(fuelType === "diesel" ? "ice_fuel_diesel" : "ice_fuel_petrol");
          const iceCons = Number(iceMeta.consumption_l_100km) || 7.5;
          const iceRefStr = this._isImperialDist()
            ? `${fuelLbl} · ${fmtNum((this._currency().code === "GBP" ? 282.48 : 235.21) / iceCons, 0)} MPG`
            : `${fuelLbl} · ${fmtNum(iceCons, 1)} L/100 km`;

          let totLiters = 0;
          let totEquivKm = 0;
          let totIceCost = 0;
          let totEvCost = 0;
          let totIceCo2 = 0;
          let totEvCo2 = 0;
          let totCo2Saved = 0;
          for (const ch of filteredCharges) {
            const ci = this._computeChargeIceComparison(ch);
            if (!ci || ci.liters <= 0) continue;
            totLiters += ci.liters;
            totEquivKm += ci.equivKm;
            totIceCost += ci.iceCost;
            totEvCost += selCostTagLow ? (Number(ch.cost) || 0) : ci.evCost;
            totIceCo2 += ci.iceCo2Kg;
            totEvCo2 += ci.evCo2Kg;
            totCo2Saved += ci.co2SavedKg;
          }
          if (selCostTagLow && totLiters > 0) {
            totEvCost += aboTotal;
          }

          if (totLiters >= 0.2) {
            iceCard.classList.remove("hidden");
            const totSav = totIceCost - totEvCost;
            const isPos = totSav >= 0;
            root.getElementById("st-ice-ref-badge").textContent = iceRefStr;
            root.getElementById("st-ice-fuel-val").textContent = this._fmtFuelVol(totLiters, 1);
            root.getElementById("st-ice-fuel-sub").textContent = this._t("ice_equiv_dist_sub", {
              dist: this._fmtDist(totEquivKm, 0),
            });
            root.getElementById("st-ice-money-kicker").textContent = this._t(
              isPos ? "ice_money_saved_lbl" : "ice_money_extra_lbl",
              { fuel: fuelLbl }
            );
            const moneyEl = root.getElementById("st-ice-money-val");
            moneyEl.textContent = `${isPos ? "+" : "-"}${this._fmtMoney(Math.abs(totSav), 2)}`;
            moneyEl.classList.toggle("is-pos", isPos);
            moneyEl.classList.toggle("is-neg", !isPos);
            root.getElementById("st-ice-money-sub").textContent = this._t("ice_vs_line", {
              ev: this._fmtMoney(totEvCost, 0),
              fuel: fuelLbl,
              ice: this._fmtMoney(totIceCost, 0),
            });

            const curCc = String(iceMeta.country || "DE");
            const co2Box = root.getElementById("st-ice-co2-box");
            if (co2Box) {
              if (this._isCo2SavingsEnabled()) {
                co2Box.classList.remove("hidden", "is-pos", "is-neg");
                const co2Pos = totCo2Saved >= 0;
                co2Box.classList.add(co2Pos ? "is-pos" : "is-neg");
                root.getElementById("st-ice-co2-val").innerHTML = `${this._ico("mdi:sprout", "tone-accent")}${this._escXml(
                  this._t(co2Pos ? "ice_co2_saved_line" : "ice_co2_extra_line", { co2: this._fmtCo2Mass(totCo2Saved) })
                )}`;
                const curGridG = Number(iceMeta.current_grid_co2_g_kwh) || 344;
                root.getElementById("st-ice-co2-sub").textContent = this._t("ice_co2_sub", {
                  ev: this._fmtCo2Mass(totEvCo2),
                  fuel: fuelLbl,
                  ice: this._fmtCo2Mass(totIceCo2),
                  cc: curCc,
                  g: fmtNum(curGridG, 0),
                });
              } else {
                co2Box.classList.add("hidden");
              }
            }

            const curPrice = Number(iceMeta.current_price_per_liter) || 1.75;
            const curSrc = this._fmtIcePriceSource(String(iceMeta.current_price_source || "fallback"));
            root.getElementById("st-ice-price-note").textContent = this._t("ice_price_note", {
              cc: curCc,
              price: this._fmtFuelPrice(curPrice),
              u: this._fuelVolUnit(),
              src: curSrc,
            });

            const iceTileVal = root.getElementById("st-ice-tile-val");
            const iceTileSub = root.getElementById("st-ice-tile-sub");
            if (iceTileVal) {
              iceTileVal.textContent = `${isPos ? "+" : "-"}${this._fmtMoney(Math.abs(totSav), 2)}`;
              iceTileVal.style.color = isPos ? "var(--ev-accent-fg)" : "#f87171";
            }
            if (iceTileSub) {
              const co2Part = this._isCo2SavingsEnabled() ? ` · ${this._ico("mdi:sprout", "tone-accent")}${this._escXml(this._fmtCo2Mass(totCo2Saved))}` : "";
              iceTileSub.innerHTML = `${this._escXml(this._fmtFuelVol(totLiters, 0))} ${this._escXml(fuelLbl)}${co2Part}`;
            }
          } else {
            iceCard.classList.add("hidden");
          }
        }
        const chHistBtn = root.getElementById("st-open-charge-history-btn");
        if (chHistBtn) {
          const iceShown = !iceCard.classList.contains("hidden");
          chHistBtn.classList.toggle("st-bento-span2", iceShown);
        }
      }

      const todayIso = toIsoDate(new Date());
      const isOnceForm = this._aboFormType === "once";
      root.querySelectorAll("#st-abo-type-toggle .mini-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.abotype === this._aboFormType);
      });
      root.getElementById("st-abo-name-input").placeholder = isOnceForm
        ? this._t("sub_ph_once")
        : this._t("sub_ph_rec");
      root.getElementById("st-abo-end-wrap").classList.toggle("hidden", isOnceForm);
      root.getElementById("st-abo-once-end-wrap").classList.toggle("hidden", !isOnceForm);
      const chgWrap = root.getElementById("st-abo-charge-wrap");
      const chgSel = root.getElementById("st-abo-charge-select");
      if (chgWrap) chgWrap.classList.toggle("hidden", !isOnceForm);
      if (chgSel && isOnceForm) {
        const curVal = chgSel.value || "";
        const opts = [
          `<option value="">${this._escXml(this._t("abo_auto_charge_opt"))}</option>`,
          ...(this._charges || []).slice(0, 40).map((c, i) => {
            const cid = String(c.id || c.ts || i);
            const lbl = `${formatDeDate(c.date)}${c.time ? ` ${c.time}` : ""} · ${this._dispName(c.location) || this._t("abo_charge_fallback")} (${c.type}, +${fmtNum(c.kwh, 1)} kWh)`;
            return `<option value="${this._escXml(cid)}">${this._escXml(lbl)}</option>`;
          }),
        ];
        chgSel.innerHTML = opts.join("");
        chgSel.value = curVal;
      }
      const startInp = root.getElementById("st-abo-start-input");
      if (startInp && !startInp.value) startInp.value = todayIso;
      const aboFormBox = root.getElementById("st-abo-form-box");
      const aboFormToggle = root.getElementById("st-abo-form-toggle");
      if (aboFormBox) aboFormBox.classList.toggle("hidden", !this._aboFormOpen);
      if (aboFormToggle) aboFormToggle.classList.toggle("active", this._aboFormOpen);
      this._updateAboFormPreview();

      const aboSumStr = this._t("subs_summary", {
        m: this._fmtMoney(sum.aboActiveMonthly, 2),
        t: this._fmtMoney(aboTotal, 2),
      });
      root.getElementById("st-abo-total").textContent = aboSumStr;
      const aboTileVal = root.getElementById("st-abo-tile-val");
      const aboTileSub = root.getElementById("st-abo-tile-sub");
      if (aboTileVal) aboTileVal.textContent = `${this._fmtMoney(sum.aboActiveMonthly, 2)} / ${this._t("per_month_short")}`;
      if (aboTileSub) {
        aboTileSub.textContent = abos.length
          ? `${abos.length} ${abos.length === 1 ? this._t("pass_one") : this._t("pass_many")} · ${this._fmtMoney(aboTotal, 2)}`
          : this._t("no_subs");
      }
      const aboListEl = root.getElementById("st-abo-list");
      if (!abos.length) {
        aboListEl.innerHTML = `<div class="empty-note" style="padding:6px 4px;">${this._t("no_subs")}</div>`;
      } else {
        aboListEl.innerHTML = abos
          .map((a) => {
            const info = this._getAboBillingInfo(a, todayIso);
            const isOnce = a.billingType === "once";
            const isConfirmDel = this._aboDeleteConfirmId === a.id;

            let badgeHtml = "";
            let dotCls = "";
            let rowEnded = false;
            if (info.isFuture) {
              badgeHtml = `<span class="abo-badge planned">${this._t("sub_planned")}</span>`;
              dotCls = "once";
            } else if (isOnce) {
              badgeHtml = info.isRunning
                ? `<span class="abo-badge once">${this._t("sub_active_1m")}</span>`
                : `<span class="abo-badge once">${this._t("sub_once")}</span>`;
              dotCls = "once";
              rowEnded = info.isExpired;
            } else if (info.isCanceled) {
              badgeHtml = info.isExpired
                ? `<span class="abo-badge ended">${this._t("sub_ended")}</span>`
                : `<span class="abo-badge ended">${this._t("sub_canceled")}</span>`;
              dotCls = "ended";
              rowEnded = true;
            } else {
              badgeHtml = `<span class="abo-badge active">${this._t("sub_active")}</span>`;
            }

            const startLbl = formatDeDate(info.periodStart);
            const endLbl = formatDeDate(info.periodEnd);
            const amtFmt = this._fmtMoney(a.amount, 2);
            let periodLine = "";
            if (info.isFuture) {
              periodLine = this._t("sub_line_future", { s: startLbl, e: endLbl });
            } else if (isOnce) {
              periodLine = this._t("sub_line_once", { s: startLbl, e: endLbl });
            } else if (info.isCanceled) {
              periodLine = info.isExpired
                ? this._t("sub_line_ended", { s: startLbl, e: endLbl, c: info.cycles, a: amtFmt })
                : this._t("sub_line_ending", { s: startLbl, e: endLbl, c: info.cycles, a: amtFmt });
            } else {
              periodLine = this._t("sub_line_active", { s: startLbl, e: endLbl, c: info.cycles, a: amtFmt });
            }

            const eId = this._escXml(a.id);
            let actionBtnHtml = "";
            if (!isOnce) {
              if (!info.isCanceled) {
                actionBtnHtml = `<button type="button" class="abo-act-btn warn clickable" data-abo-cancel="${eId}">${this._escXml(this._t("sub_cancel_btn"))}</button>`;
              } else if (!info.isExpired) {
                actionBtnHtml = `<button type="button" class="abo-act-btn clickable" data-abo-reactivate="${eId}">${this._escXml(this._t("sub_resume_btn"))}</button>`;
              }
            }

            const delBtnHtml = isConfirmDel
              ? `<button type="button" class="abo-del-confirm clickable" data-abo-del-confirm="${eId}">${this._escXml(this._t("sub_delete_q"))}</button>`
              : `<button type="button" class="abo-del-btn clickable" data-abo-del="${eId}">
                  <ha-icon icon="mdi:trash-can-outline"></ha-icon>
                </button>`;

            return `
              <div class="abo-row ${rowEnded ? "is-ended" : ""}">
                <div class="abo-main">
                  <div class="abo-title-line">
                    <span class="abo-dot ${dotCls}"></span>
                    <span class="abo-name">${this._escXml(a.name)}</span>
                    ${badgeHtml}
                  </div>
                  <div class="abo-sub">${this._escXml(periodLine)}</div>
                  <div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:4px;align-items:center;">
                    ${(Array.isArray(a.tags) ? a.tags : [])
                      .map((tg) => {
                        const eTg = this._escXml(tg);
                        return `<span class="tag-chip"${this._tagStyleAttr(tg, false, false, "font-size:10px;padding:1px 6px;")}>${this._tagDotHtml(tg)}#${eTg}<button type="button" data-abo-rm-tag="${eId}::${eTg}">×</button></span>`;
                      })
                      .join("")}
                    <button type="button" class="tag-chip suggest" style="font-size:10px;padding:1px 6px;" data-abo-add-tag="${eId}">+ Tag</button>
                  </div>
                </div>
                <div class="abo-right">
                  <div class="abo-amount-col">
                    <b class="abo-price">${this._fmtMoney(info.total, 2)}</b>
                    ${!isOnce ? `<span class="abo-rate">${this._t("sub_per_mo", { v: amtFmt })}</span>` : ""}
                  </div>
                  <div class="abo-actions">
                    ${actionBtnHtml}
                    ${delBtnHtml}
                  </div>
                </div>
              </div>`;
          })
          .join("");

        aboListEl.querySelectorAll("[data-abo-cancel]").forEach((btn) => {
          btn.addEventListener("click", () => this._cancelAbo(btn.dataset.aboCancel));
        });
        aboListEl.querySelectorAll("[data-abo-reactivate]").forEach((btn) => {
          btn.addEventListener("click", () => this._reactivateAbo(btn.dataset.aboReactivate));
        });
        aboListEl.querySelectorAll("[data-abo-del]").forEach((btn) => {
          btn.addEventListener("click", () => {
            this._aboDeleteConfirmId = btn.dataset.aboDel;
            this._renderStatsSheet();
          });
        });
        aboListEl.querySelectorAll("[data-abo-del-confirm]").forEach((btn) => {
          btn.addEventListener("click", () => this._removeAbo(btn.dataset.aboDelConfirm));
        });
        aboListEl.querySelectorAll("[data-tag-color-pick]").forEach((btn) => {
          btn.addEventListener("click", (e) => {
            e.stopPropagation();
            this._openTagColorWheel(btn.dataset.tagColorPick);
          });
        });
        aboListEl.querySelectorAll("[data-abo-rm-tag]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const [aid, tg] = String(btn.dataset.aboRmTag || "").split("::");
            if (aid && tg) this._removeTagFromAbo(aid, tg);
          });
        });
        aboListEl.querySelectorAll("[data-abo-add-tag]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const aid = btn.dataset.aboAddTag;
            const existing = this._getAllExistingTags();
            const aboObj = abos.find((x) => x.id === aid);
            const curLow = new Set((aboObj?.tags || []).map((x) => x.toLowerCase()));
            const avail = existing.filter((x) => !curLow.has(x.toLowerCase()));
            const hint = avail.length ? ` (${this._t("eg_short")} ${avail.slice(0, 3).join(", ")})` : "";
            const val = window.prompt(this._t("add_tag_for_abo", { name: aboObj?.name || this._t("abo_type_monthly"), hint }), avail[0] || "");
            if (val) this._addTagToAbo(aid, val);
          });
        });
      }

      // Einzelladungen werden gebündelt in "Laden → Verlauf" verwaltet (kein Duplikat im Kosten-Tab)
    }
    this._onSheetRenderedMotion("sheet-stats", `${this._statsTab}|${this._statsPeriodMode}|${this._statsWeekOffset}|${this._statsSelectedMonth}|${this._statsSelectedYear}|${this._tripView}`);
  }
};
