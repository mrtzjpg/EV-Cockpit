import { fmtNum, formatDeDate, toDDMM, toHHMM, toIsoDate } from "../helpers/format.js";

export const ChargeHistorySheetMixin = (Base) => class extends Base {

  _getChargeAvailableMonths() {
    const set = new Set([toIsoDate(new Date()).slice(0, 7)]);
    for (const c of this._charges || []) if (c.date?.length >= 7) set.add(c.date.slice(0, 7));
    return Array.from(set).sort().reverse();
  }

  _getChargeAvailableYears() {
    const set = new Set([String(new Date().getFullYear())]);
    for (const c of this._charges || []) if (c.date?.length >= 4) set.add(c.date.slice(0, 4));
    return Array.from(set).sort().reverse();
  }

  _isLongDistanceTrip(trip) {
    if (!trip) return false;
    if (trip.mergedTrip || (Array.isArray(trip.legs) && trip.legs.length >= 2)) return true;
    const km = Number(trip.km) || 0;
    if (km >= 80) return true;
    if (Array.isArray(trip.stops) && trip.stops.some((s) => s?.type === "charge")) return true;
    if (km >= 35) {
      const bd = this._computeTripRoadBreakdown(trip);
      if (bd.motorway / Math.max(1, km) >= 0.45) return true;
    }
    return false;
  }

  _computeChargeStatsForPeriod() {
    const mode = this._chargeStatsPeriodMode || "month";
    let prefix = "";
    let periodLabel = this._t("period_all_lbl");
    if (mode === "month") {
      prefix = this._chargeStatsMonth;
      periodLabel = this._formatMonthLabel(prefix);
    } else if (mode === "year") {
      prefix = this._chargeStatsYear;
      periodLabel = this._t("calendar_year", { y: prefix });
    }

    const charges = prefix
      ? (this._charges || []).filter((c) => c.date?.startsWith(prefix))
      : (this._charges || []);

    const calcBucket = (list) => {
      const count = list.length;
      const kwh = list.reduce((s, c) => s + (Number(c.kwh) || 0), 0);
      const durMin = list.reduce((s, c) => s + (Number(c.duration) || 0), 0);
      const peakKw = list.reduce((mx, c) => Math.max(mx, Number(c.peakKw) || 0), 0);
      const wKwNum = list.reduce((s, c) => s + (Number(c.avgKw) || 0) * Math.max(0.1, Number(c.kwh) || 0), 0);
      const wKwDen = list.reduce((s, c) => s + ((Number(c.avgKw) || 0) > 0 ? Math.max(0.1, Number(c.kwh) || 0) : 0), 0);
      const avgKw = wKwDen > 0 ? wKwNum / wKwDen : durMin > 0 ? kwh / (durMin / 60) : 0;
      const withSoc = list.filter((c) => c.socStart != null && c.socEnd != null && c.socEnd > c.socStart);
      const avgSocStart = withSoc.length ? withSoc.reduce((s, c) => s + c.socStart, 0) / withSoc.length : null;
      const avgSocEnd = withSoc.length ? withSoc.reduce((s, c) => s + c.socEnd, 0) / withSoc.length : null;
      const avgSocGain = avgSocStart != null && avgSocEnd != null ? avgSocEnd - avgSocStart : null;
      return {
        count,
        kwh: Math.round(kwh * 10) / 10,
        avgKwh: count > 0 ? kwh / count : 0,
        durMin: Math.round(durMin),
        avgDurMin: count > 0 ? Math.round(durMin / count) : 0,
        avgKw: Math.round(avgKw * 10) / 10,
        peakKw: Math.round(peakKw * 10) / 10,
        avgSocStart: avgSocStart != null ? Math.round(avgSocStart) : null,
        avgSocEnd: avgSocEnd != null ? Math.round(avgSocEnd) : null,
        avgSocGain: avgSocGain != null ? Math.round(avgSocGain) : null,
      };
    };

    const total = calcBucket(charges);
    const dc = calcBucket(charges.filter((c) => c.type === "DC"));
    const ac = calcBucket(charges.filter((c) => c.type !== "DC"));

    // Frequency calculation (per week / per month)
    let spanWeeks = 1;
    const now = new Date();
    if (mode === "month" && prefix) {
      const [yy, mm] = prefix.split("-").map(Number);
      const isCur = prefix === toIsoDate(now).slice(0, 7);
      const days = isCur ? Math.max(1, now.getDate()) : new Date(yy, mm, 0).getDate();
      spanWeeks = Math.max(1, days / 7);
    } else if (mode === "year" && prefix) {
      const yy = Number(prefix);
      const isCur = yy === now.getFullYear();
      const startOfY = new Date(yy, 0, 1);
      const days = isCur ? Math.max(7, (now - startOfY) / 86400000) : 365;
      spanWeeks = Math.max(1, days / 7);
    } else if (charges.length >= 2) {
      const tsList = charges.map((c) => Number(c.ts) || Date.parse(`${c.date}T12:00:00`) || 0).filter((x) => x > 0);
      if (tsList.length >= 2) {
        spanWeeks = Math.max(1, (Math.max(...tsList) - Math.min(...tsList)) / (7 * 86400000));
      }
    }
    const perWeek = total.count / spanWeeks;

    // Solar share (pure kWh fact)
    const solarKwh = charges.reduce((s, x) => {
      if (x.solarKwh != null && x.solarKwh > 0) return s + x.solarKwh;
      if (x.solarPct != null && x.solarPct > 0 && x.kwh > 0) return s + (x.kwh * x.solarPct) / 100;
      return s;
    }, 0);

    // Bar chart items for period
    let barItems = [];
    if (mode === "month") {
      barItems = [...charges]
        .sort((a, b) => (a.ts || 0) - (b.ts || 0))
        .slice(-10)
        .map((c) => ({
          label: formatDeDate(c.date).slice(0, 5),
          value: Math.round((Number(c.kwh) || 0) * 10) / 10,
          pillText: `${formatDeDate(c.date).slice(0, 5)} · ${fmtNum(c.kwh, 1)} kWh (${c.type})`,
        }));
    } else if (mode === "year") {
      const mShort = this._months(true);
      const byM = Array.from({ length: 12 }, (_, idx) => ({
        label: mShort[idx],
        value: 0,
        cnt: 0,
      }));
      for (const c of charges) {
        const mIdx = Number(String(c.date || "").slice(5, 7)) - 1;
        if (mIdx >= 0 && mIdx < 12) {
          byM[mIdx].value += Number(c.kwh) || 0;
          byM[mIdx].cnt += 1;
        }
      }
      const nonZero = byM.filter((x) => x.value > 0);
      barItems = (nonZero.length <= 7 ? nonZero : byM).map((x) => ({
        label: x.label,
        value: Math.round(x.value * 10) / 10,
        pillText: `${x.label} · ${fmtNum(x.value, 0)} kWh (${x.cnt}×)`,
      }));
    } else {
      const TERTIALS = this._t("tertials");
      const byT = new Map();
      for (const c of charges) {
        if (!c.date || c.date.length < 7) continue;
        const y = Number(c.date.slice(0, 4));
        const m = Number(c.date.slice(5, 7));
        if (!Number.isFinite(y) || !Number.isFinite(m)) continue;
        const slot = Math.floor((m - 1) / 4);
        const key = y * 3 + slot;
        const cur = byT.get(key) || { label: `${TERTIALS[slot]} ${String(y).slice(-2)}`, value: 0, cnt: 0 };
        cur.value += Number(c.kwh) || 0;
        cur.cnt += 1;
        byT.set(key, cur);
      }
      barItems = Array.from(byT.entries())
        .sort((a, b) => a[0] - b[0])
        .slice(-8)
        .map(([, v]) => ({
          label: v.label,
          value: Math.round(v.value * 10) / 10,
          pillText: `${v.label} · ${fmtNum(v.value, 0)} kWh (${v.cnt}×)`,
        }));
    }

    // Real-world range per charge: Overall vs. Daily (Non-Long-Distance) vs. Long-Distance
    const cap = this._getCapacityKwh();
    const allValidTrips = (this._trips || []).filter((t) => Number(t.km) >= 1 && Number(t.kwh) > 0 && Number(t.consumption) >= 6 && Number(t.consumption) <= 55);
    const periodTrips = prefix ? allValidTrips.filter((t) => t.date?.startsWith(prefix)) : allValidTrips;

    const calcRangeGroup = (subset, fallbackSubset) => {
      const useFallback = subset.length < 2 && fallbackSubset.length >= 1;
      const src = useFallback ? fallbackSubset : subset;
      if (!src.length) return null;
      const km = src.reduce((s, t) => s + Number(t.km), 0);
      const kwh = src.reduce((s, t) => s + Number(t.kwh), 0);
      if (km < 1 || kwh <= 0) return null;
      const cons = (kwh / km) * 100;
      const fullKm = (cap / cons) * 100;
      return {
        tripsCount: src.length,
        km: Math.round(km),
        cons,
        fullKm,
        km80: fullKm * 0.8,
        km1080: fullKm * 0.7,
        usedAllTimeFallback: useFallback && Boolean(prefix),
      };
    };

    const pDaily = periodTrips.filter((t) => !this._isLongDistanceTrip(t));
    const pLong = periodTrips.filter((t) => this._isLongDistanceTrip(t));
    const aDaily = allValidTrips.filter((t) => !this._isLongDistanceTrip(t));
    const aLong = allValidTrips.filter((t) => this._isLongDistanceTrip(t));

    const rangeOverall = calcRangeGroup(periodTrips, allValidTrips);
    const rangeDaily = calcRangeGroup(pDaily, aDaily);
    const rangeLong = calcRangeGroup(pLong, aLong);

    return {
      periodLabel,
      total,
      dc,
      ac,
      perWeek,
      solarKwh: Math.round(solarKwh * 10) / 10,
      barItems,
      cap,
      rangeOverall,
      rangeDaily,
      rangeLong,
    };
  }

  _renderChargeStatsPane() {
    const root = this.shadowRoot;
    if (!root) return;

    root.querySelectorAll("#sh-cstats-period-toggle .mini-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.cperiod === this._chargeStatsPeriodMode);
    });

    const navRow = root.getElementById("sh-cstats-period-nav");
    const prevBtn = root.getElementById("sh-cstats-period-prev");
    const nextBtn = root.getElementById("sh-cstats-period-next");
    const navLbl = root.getElementById("sh-cstats-period-label");

    if (this._chargeStatsPeriodMode === "all") {
      navRow.classList.add("hidden");
    } else {
      navRow.classList.remove("hidden");
      const list = this._chargeStatsPeriodMode === "month" ? this._getChargeAvailableMonths() : this._getChargeAvailableYears();
      const curVal = this._chargeStatsPeriodMode === "month" ? this._chargeStatsMonth : this._chargeStatsYear;
      let idx = list.indexOf(curVal);
      if (idx === -1) {
        idx = 0;
        if (this._chargeStatsPeriodMode === "month") this._chargeStatsMonth = list[0];
        else this._chargeStatsYear = list[0];
      }
      navLbl.textContent =
        this._chargeStatsPeriodMode === "month"
          ? this._formatMonthLabel(list[idx])
          : this._t("calendar_year", { y: list[idx] });
      prevBtn.disabled = idx >= list.length - 1;
      nextBtn.disabled = idx <= 0;
    }

    const cs = this._computeChargeStatsForPeriod();

    this._renderBarChart(
      root.getElementById("sh-cstats-bars"),
      cs.barItems,
      "kWh",
      this._activeChargeStatsBarIdx,
      (idx) => {
        this._activeChargeStatsBarIdx = idx;
        this._renderChargeStatsPane();
      }
    );

    // 4 KPIs (pure charging facts, no costs)
    root.getElementById("sh-cs-kwh").textContent = `${fmtNum(cs.total.kwh, 1)} kWh`;
    root.getElementById("sh-cs-kwh-sub").textContent =
      cs.total.count > 0 ? `${this._avgMark()} ${fmtNum(cs.total.avgKwh, 1)} kWh / ${this._t("abo_charge_fallback").toLowerCase()}` : cs.periodLabel;

    root.getElementById("sh-cs-count").textContent = `${cs.total.count}×`;
    root.getElementById("sh-cs-count-sub").textContent =
      cs.total.count > 0
        ? `${this._avgMark()} ${fmtNum(cs.perWeek, 1)} ${this._t("per_week_dc")} ${cs.dc.count}× · AC ${cs.ac.count}×`
        : this._t("no_charges_lbl");

    root.getElementById("sh-cs-dur").textContent = cs.total.durMin > 0 ? this._formatDuration(cs.total.durMin) : "–";
    root.getElementById("sh-cs-dur-sub").textContent =
      cs.total.count > 0 && cs.total.avgDurMin > 0 ? `${this._avgMark()} ${this._formatDuration(cs.total.avgDurMin)} ${this._t("per_charge_slash")}` : "–";

    root.getElementById("sh-cs-kw").textContent = cs.total.avgKw > 0 ? `${this._avgMark()} ${fmtNum(cs.total.avgKw, 1)} kW` : "–";
    const hubPart =
      cs.total.avgSocGain != null
        ? `${this._avgMark()} +${cs.total.avgSocGain} % (${cs.total.avgSocStart}→${cs.total.avgSocEnd} %)`
        : cs.total.peakKw > 0
        ? `Peak ${fmtNum(cs.total.peakKw, 0)} kW`
        : "–";
    root.getElementById("sh-cs-kw-sub").textContent =
      cs.total.peakKw > 0 && cs.total.avgSocGain != null
        ? `Peak ${fmtNum(cs.total.peakKw, 0)} kW · ${hubPart}`
        : hubPart;

    // AC vs DC Donut + Fact Breakdown
    const dcPct = cs.total.kwh > 0 ? Math.round((cs.dc.kwh / cs.total.kwh) * 100) : 0;
    const acPct = cs.total.kwh > 0 ? 100 - dcPct : 0;
    const acdcSegs = [
      { label: `${this._t("dc_fast_lbl")} (${dcPct} %)`, value: cs.dc.kwh, display: `${fmtNum(cs.dc.kwh, 1)} kWh`, color: "var(--ev-accent)" },
      { label: `${this._t("ac_charge_lbl")} (${acPct} %)`, value: cs.ac.kwh, display: `${fmtNum(cs.ac.kwh, 1)} kWh`, color: "#38bdf8" },
    ];
    this._renderDonutChart(
      root.getElementById("sh-cstats-acdc-donut"),
      acdcSegs,
      `${fmtNum(cs.total.kwh, 0)} kWh`,
      `${cs.total.count}×`
    );

    const acdcCompSub = root.getElementById("sh-cstats-acdc-compact-sub");
    if (acdcCompSub) {
      acdcCompSub.textContent = cs.total.count > 0
        ? `DC ${dcPct} % (${fmtNum(cs.dc.kwh, 0)} kWh) · AC ${acPct} % (${fmtNum(cs.ac.kwh, 0)} kWh)`
        : "–";
    }
    const acdcDetailEl = root.getElementById("sh-cstats-acdc-details");
    if (acdcDetailEl) {
      const fmtFactCol = (title, color, b) => `
        <div class="cstats-fact-col">
          <div class="cstats-split-head">
            <span class="donut-dot" style="background:${color};"></span>
            <b>${title}</b>
            <span style="margin-left:auto;font-size:11px;color:var(--ev-muted);font-weight:700;">${b.count}×</span>
          </div>
          <div class="cstats-range-line"><span>${this._escXml(this._t("duration_lbl"))}</span><b>${b.durMin > 0 ? this._formatDuration(b.durMin) : "–"}</b></div>
          <div class="cstats-range-line"><span>${this._escXml(this._t("avg_per_charge"))}</span><b>${b.avgDurMin > 0 ? this._formatDuration(b.avgDurMin) : "–"}</b></div>
          <div class="cstats-range-line"><span>${this._avgMark()} / Peak</span><b>${b.avgKw > 0 ? `${fmtNum(b.avgKw, 1)}` : "–"}${b.peakKw > 0 ? ` / ${fmtNum(b.peakKw, 0)} kW` : ""}</b></div>
        </div>`;
      const solarLine =
        cs.solarKwh >= 0.5 && cs.total.kwh > 0
          ? `<div class="sheet-sub" style="margin-top:6px;font-weight:700;color:var(--ev-accent-fg);text-align:center;">${this._ico("mdi:white-balance-sunny", "tone-warn")}${this._t("pv_solar_lbl")}: ${fmtNum(cs.solarKwh, 1)} kWh (${Math.min(100, Math.round((cs.solarKwh / cs.total.kwh) * 100))} %)</div>`
          : "";
      acdcDetailEl.innerHTML = `
        <div class="cstats-fact-grid">
          ${fmtFactCol("DC", "var(--ev-accent)", cs.dc)}
          ${fmtFactCol("AC", "#38bdf8", cs.ac)}
        </div>
        ${solarLine}
      `;
    }
    this._renderChargeCyclesAnalysis?.();
  }

  _renderChargeCalendar() {
    const root = this.shadowRoot;
    const y = this._calMonth.getFullYear();
    const m = this._calMonth.getMonth();
    root.getElementById("cal-month-label").textContent = `${this._months(false)[m]} ${y}`;

    const byDate = new Map();
    for (const c of this._charges) {
      const list = byDate.get(c.date) || [];
      list.push(c);
      byDate.set(c.date, list);
    }

    const firstDay = new Date(y, m, 1);
    const startOffset = (firstDay.getDay() + 6) % 7;
    const daysInMonth = new Date(y, m + 1, 0).getDate();
    const todayIso = toIsoDate(new Date());

    let cellsHtml = this._daysShort().map((d) => `<div class="cal-dow">${d}</div>`).join("");
    for (let i = 0; i < startOffset; i++) cellsHtml += `<div class="cal-day empty"></div>`;

    const monthPrefix = `${y}-${String(m + 1).padStart(2, "0")}`;
    if (!this._selectedCalDate || !this._selectedCalDate.startsWith(monthPrefix)) {
      const firstChargeInMonth = this._charges.find((c) => c.date.startsWith(monthPrefix));
      this._selectedCalDate = firstChargeInMonth ? firstChargeInMonth.date : "";
    }

    for (let d = 1; d <= daysInMonth; d++) {
      const iso = `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      const hasCharge = (byDate.get(iso) || []).length > 0;
      const isSel = iso === this._selectedCalDate;
      const isToday = iso === todayIso;
      cellsHtml += `
        <button type="button" class="cal-day ${hasCharge ? "has-charge" : ""} ${isSel ? "selected" : ""} ${isToday ? "today" : ""}" data-date="${iso}">
          <span>${d}</span>
          ${hasCharge ? `<i class="cal-dot"></i>` : ""}
        </button>`;
    }

    const grid = root.getElementById("cal-grid");
    grid.innerHTML = cellsHtml;
    grid.querySelectorAll("button.cal-day").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._selectedCalDate = btn.dataset.date;
        this._renderChargeCalendar();
      });
    });

    const detailBox = root.getElementById("cal-day-detail");
    const dayItems = this._selectedCalDate ? byDate.get(this._selectedCalDate) || [] : [];
    if (dayItems.length) {
      this._renderChargeList(detailBox, dayItems);
    } else {
      detailBox.innerHTML = `<div class="empty-note">${
        this._selectedCalDate
          ? this._t("no_charge_on_day", { d: formatDeDate(this._selectedCalDate) })
          : this._t("tap_day_charge")
      }</div>`;
    }
  }

  _renderChargeList(container, list) {
    if (!container) return;
    if (!list.length) {
      container.innerHTML = `<div class="empty-note">${this._t("no_charges")}</div>`;
      return;
    }
    const inMerge = this._chargeMergeMode;
    container.innerHTML = list
      .map((c) => {
        const cid = String(c.id || c.ts || `idx_${c._idx}`);
        const isSel = inMerge && cid && this._chargeMergeSelectedIds.has(cid);
        const isMerged = Boolean(c.mergedCharge || (Array.isArray(c.subSessions) && c.subSessions.length >= 2));
        const mergedBadge = isMerged
          ? `<span class="lt-badge">${this._t("merged_charge_badge", { n: Array.isArray(c.subSessions) && c.subSessions.length >= 2 ? c.subSessions.length : 2 })}</span>`
          : "";
        const kwLine =
          c.peakKw > 0 || c.avgKw > 0
            ? this._t("peak_avg_line", { p: fmtNum(c.peakKw, 1), a: fmtNum(c.avgKw, 1) })
            : "";
        return `
          <button type="button" class="hist-row charge-row clickable ${isSel ? "merge-sel" : ""}" data-charge-idx="${c._idx}" data-charge-id="${this._escXml(cid)}">
            <div class="hist-left">
              ${inMerge ? `<span class="merge-check">${isSel ? "✓" : ""}</span>` : `<span class="type-badge ${c.type === "DC" ? "dc" : "ac"}">${c.type}</span>`}
              <div class="hist-text">
                <div class="hist-title" style="--item-title-fs:${
                  String(c.location || "").length <= 24 ? 13
                  : String(c.location || "").length <= 34 ? 12
                  : String(c.location || "").length <= 46 ? 11.2
                  : 10.4
                }px;">${this._escXml(this._dispName(c.location))}${mergedBadge}</div>
                ${
                  String(c.stationAddress || "").trim() &&
                  String(c.stationAddress || "").trim().toLowerCase() !== String(c.location || "").trim().toLowerCase()
                    ? `<div class="hist-sub" style="margin-top:1px;opacity:0.86;">${this._escXml(String(c.stationAddress).trim())}</div>`
                    : ""
                }
                <div class="hist-sub">${formatDeDate(c.date)}${this._formatChargeTimeRange(c, false) ? ` · ${this._formatChargeTimeRange(c, false)}` : ""}${
          c.socStart != null && c.socEnd != null ? ` · ${c.socStart}→${c.socEnd}%` : ""
        }${c.duration > 0 ? ` · ${this._formatDuration(c.duration)}` : ""}${
          c.solarPct != null && c.solarPct > 0 ? ` · <span class="pv-inline-pill">${this._ico("mdi:white-balance-sunny", "tone-warn")}${Math.round(c.solarPct)}% PV</span>` : ""
        }</div>
                ${kwLine ? `<div class="hist-kw">${kwLine}</div>` : ""}
                ${this._formatChargeAfterLine?.(cid) || ""}
                ${
                  this._getChargeEffectiveTags(c).length
                    ? `<div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:3px;">${this._getChargeEffectiveTags(c)
                        .map((tg) => `<span class="tag-mini-badge"${this._tagStyleAttr(tg, false, false, "margin-left:0;")}>${this._tagDotHtml(tg, false)}#${this._escXml(tg)}</span>`)
                        .join("")}</div>`
                    : ""
                }
              </div>
            </div>
            <div class="hist-right-wrap">
              <div class="hist-right">
                <div class="hist-val">+${fmtNum(c.kwh, 1)} kWh</div>
                <div class="hist-sub">${this._fmtMoney(c.cost, 2)}</div>
              </div>
              ${inMerge ? "" : `<ha-icon class="row-chev" icon="mdi:chart-line"></ha-icon>`}
            </div>
          </button>`;
      })
      .join("");

    container.querySelectorAll(".charge-row").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (this._chargeMergeMode) {
          const cid = btn.dataset.chargeId || "";
          if (!cid) return;
          this._chargeMergeError = "";
          if (this._chargeMergeSelectedIds.has(cid)) this._chargeMergeSelectedIds.delete(cid);
          else this._chargeMergeSelectedIds.add(cid);
          this._renderChargeSheet();
          return;
        }
        this._openChargeCurve(Number(btn.dataset.chargeIdx));
      });
    });
  }

  async _submitMergeCharges() {
    const keys = Array.from(this._chargeMergeSelectedIds);
    if (keys.length < 2 || !this._hass || typeof this._hass.callWS !== "function") return;
    const entryId = this._integrationEntry?.entry_id || this._config.entry_id || "";
    const keySet = new Set(keys);
    const selectedObjs = (this._charges || []).filter((c) => keySet.has(String(c.id || c.ts || `idx_${c._idx}`)));
    const chargeIds = selectedObjs.map((c) => String(c.id || c.ts || "")).filter(Boolean);
    const fallbackCharges = selectedObjs.map((c) => ({
      id: String(c.id || c.ts || ""),
      date: c.date || "",
      time: c.time || "",
      ts: Number(c.ts) || 0,
      endTs: Number(c.endTs) || 0,
      kwh: Number(c.kwh) || 0,
      cost: Number(c.cost) || 0,
      costManual: Boolean(c.costManual),
      type: c.type || "AC",
      location: c.location || "",
      locationManual: Boolean(c.locationManual),
      duration: Number(c.duration) || 0,
      socStart: c.socStart ?? null,
      socEnd: c.socEnd ?? null,
      peakKw: Number(c.peakKw) || 0,
      avgKw: Number(c.avgKw) || 0,
      curve: Array.isArray(c.curve) ? c.curve : [],
      pauses: Array.isArray(c.pauses) ? c.pauses : [],
      tags: Array.isArray(c.tags) ? c.tags : [],
      isHome: Boolean(c.isHome),
      cpo: c.cpo || "",
      stationAddress: c.stationAddress || "",
      tariffSource: c.tariffSource || "",
      energySource: c.energySource || "",
      avgTariff: c.avgTariff ?? null,
      solarPct: c.solarPct ?? null,
      solarKwh: c.solarKwh ?? null,
      gridKwh: c.gridKwh ?? null,
      greenPower: Boolean(c.greenPower),
      greenPowerManual: Boolean(c.greenPowerManual),
    }));

    this._chargeMergeError = "";
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/merge_charges",
        entry_id: String(entryId),
        charge_ids: chargeIds.length ? chargeIds : keys,
        fallback_charges: fallbackCharges,
      });
      this._chargeMergeMode = false;
      this._chargeMergeSelectedIds.clear();
      this._chargeMergeError = "";
      if (Array.isArray(res?.charges)) {
        this._integrationCharges = res.charges
          .map((r) => this._normalizeCharge(r))
          .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        if (Array.isArray(res?.trips)) {
          this._integrationTrips = res.trips
            .map((r) => this._normalizeTrip(r))
            .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        }
        this._rebuildMergedData();
        this._updateValues();
        this._renderOpenSheets();
      } else {
        await this._loadIntegrationData(true);
      }
    } catch (err) {
      console.warn("[ev-hero-card] merge_charges failed:", err);
      const code = String(err?.code || "");
      if (code === "unknown_command") {
        this._chargeMergeError = this._t("merge_restart_hint");
      } else {
        this._chargeMergeError = `${this._t("merge_failed_lbl")}${err?.message ? `: ${err.message}` : ""}.`;
      }
      this._renderChargeSheet();
    }
  }

  async _submitUnmergeSelectedCharge() {
    const c = this._selectedCharge;
    if (!c || !c.id || !this._hass || typeof this._hass.callWS !== "function") return;
    const entryId = this._integrationEntry?.entry_id || this._config.entry_id || "";
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/unmerge_charge",
        entry_id: String(entryId),
        charge_id: String(c.id),
      });
      const dlg = this.shadowRoot?.getElementById("sheet-charge-curve");
      if (dlg && dlg.open) dlg.close();
      this._selectedCharge = null;
      if (Array.isArray(res?.charges)) {
        this._integrationCharges = res.charges
          .map((r) => this._normalizeCharge(r))
          .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        if (Array.isArray(res?.trips)) {
          this._integrationTrips = res.trips
            .map((r) => this._normalizeTrip(r))
            .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        }
        this._rebuildMergedData();
        this._updateValues();
        this._renderOpenSheets();
      } else {
        await this._loadIntegrationData(true);
      }
    } catch (err) {
      console.warn("[ev-hero-card] unmerge_charge failed:", err);
    }
  }

  _formatChargeTimeRange(c, withOclock = false) {
    if (!c) return "";
    const startTime = c.time || (Number(c.ts) > 0 ? toHHMM(Number(c.ts)) : "");
    const pList = Array.isArray(c.pauses) ? c.pauses : [];
    const pTotMin = pList.reduce((s, p) => s + (Number(p?.durationMin) || 0), 0);

    let endMs = 0;
    if (Number(c.endTs) > Number(c.ts) && Number(c.ts) > 0) {
      endMs = Number(c.endTs);
    } else if (Number(c.ts) > 0 && Number(c.duration) > 0) {
      endMs = Number(c.ts) + (Number(c.duration) + pTotMin) * 60000;
    } else if (c.date && startTime && Number(c.duration) > 0) {
      const baseMs = Date.parse(`${c.date}T${startTime}:00`);
      if (Number.isFinite(baseMs)) {
        endMs = baseMs + (Number(c.duration) + pTotMin) * 60000;
      }
    }

    if (startTime && endMs > 0) {
      const endTime = toHHMM(endMs);
      const endIso = toIsoDate(endMs);
      const endPart = endIso && c.date && endIso !== c.date ? `${toDDMM(endMs)} ${endTime}` : endTime;
      const rangeStr = `${startTime}–${endPart}`;
      return withOclock ? this._t("time_oclock", { t: rangeStr }) : rangeStr;
    }
    if (startTime) {
      return withOclock ? this._t("time_oclock", { t: startTime }) : startTime;
    }
    return "";
  }

  _renderChargeCurveSheet() {
    const root = this.shadowRoot;
    const c = this._selectedCharge;
    if (!c) return;

    root.getElementById("cc-title").textContent = this._dispName(c.location) || this._t("charge_curve");
    const addrBtn = root.getElementById("cc-addr-btn");
    const addrTxtEl = root.getElementById("cc-addr-txt");
    const stAddr = String(c.stationAddress || "").trim();
    const showAddrBtn = Boolean(
      addrBtn &&
      stAddr &&
      stAddr.toLowerCase() !== String(c.location || "").trim().toLowerCase()
    );
    if (addrBtn && addrTxtEl) {
      addrBtn.classList.toggle("hidden", !showAddrBtn);
      if (showAddrBtn) addrTxtEl.textContent = stAddr;
    }
    const timeRangeTxt = this._formatChargeTimeRange(c, true);
    root.getElementById("cc-sub").textContent = `${formatDeDate(c.date)}${timeRangeTxt ? ` · ${timeRangeTxt}` : ""} · ${c.type}`;
    root.getElementById("cc-peak").textContent = `${fmtNum(c.peakKw, 1)} kW`;
    root.getElementById("cc-avg").textContent = `${fmtNum(c.avgKw, 1)} kW`;
    root.getElementById("cc-kwh").textContent = `+${fmtNum(c.kwh, 1)} kWh`;
    const ccKwhSubEl = root.getElementById("cc-kwh-sub");
    if (ccKwhSubEl) {
      const isDeCc = this._lang() === "de";
      if (c.netKwh > 0.2 && c.chargingLossPct != null && c.chargingLossPct > 0.05) {
        const prefixTilde = c.kwhEstimatedLoss ? "~" : "";
        ccKwhSubEl.textContent = isDeCc
          ? `${fmtNum(c.netKwh, 1)} kWh Akku · ${prefixTilde}${fmtNum(c.chargingLossPct, 1)} % Verl.`
          : `${fmtNum(c.netKwh, 1)} kWh net · ${prefixTilde}${fmtNum(c.chargingLossPct, 1)}% loss`;
      } else {
        ccKwhSubEl.textContent = this._t("energy");
      }
    }
    const socSpan = c.socStart != null && c.socEnd != null ? `${c.socStart} % → ${c.socEnd} %` : "SoC n/a";
    const durPart = c.duration > 0 ? ` · ${this._formatDuration(c.duration)}` : "";
    const pList = Array.isArray(c.pauses) ? c.pauses : [];
    const pTotMin = pList.reduce((s, p) => s + (Number(p.durationMin) || 0), 0);
    const pauseMetaPart = pList.length
      ? ` · ${this._ico("mdi:pause-circle-outline", "tone-warn")}${this._escXml(pList.length === 1 ? this._t("charge_pause_one") : this._t("charge_pause_many", { n: pList.length }))} (${this._escXml(this._formatDuration(pTotMin))})`
      : "";
    const solarMetaPart =
      c.solarPct != null && c.solarPct > 0
        ? ` · ${this._ico("mdi:white-balance-sunny", "tone-warn")}${Math.round(c.solarPct)}% PV`
        : "";
    const greenMetaPart = c.greenPower ? `${this._ico("mdi:sprout", "tone-accent")}${this._escXml(this._t("green_power_tag"))}` : "";
    root.getElementById("cc-meta").innerHTML = `${this._escXml(socSpan)}${this._escXml(durPart)}${solarMetaPart}${greenMetaPart}${pauseMetaPart} · ${this._escXml(this._fmtMoney(c.cost, 2))}`;

    const greenBtn = root.getElementById("cc-green-toggle");
    if (greenBtn) {
      const showGreen = this._isIceComparisonEnabled() && this._isCo2SavingsEnabled();
      greenBtn.classList.toggle("hidden", !showGreen);
      greenBtn.classList.toggle("active", Boolean(c.greenPower));
    }
    const ccIceEl = root.getElementById("cc-ice-note");
    if (ccIceEl) {
      const cIce = this._isIceComparisonEnabled() ? this._computeChargeIceComparison(c) : null;
      if (cIce && cIce.liters >= 0.1) {
        const isPos = cIce.savings >= 0;
        const baseTxt = this._t(isPos ? "ice_charge_refuel_saved" : "ice_charge_refuel_extra", {
          cc: cIce.cc,
          price: this._fmtFuelPrice(cIce.pricePerL),
          u: this._fuelVolUnit(),
          vol: this._fmtFuelVol(cIce.liters, 1),
          ice: this._fmtMoney(cIce.iceCost, 2),
          sav: this._fmtMoney(Math.abs(cIce.savings), 2),
        });
        const co2Sign = cIce.co2SavedKg >= 0 ? "+" : "-";
        const co2Part = this._isCo2SavingsEnabled()
          ? this._t("ice_co2_charge_part", { co2: `${co2Sign}${this._fmtCo2Mass(cIce.co2SavedKg)}` })
          : "";
        ccIceEl.textContent = `${baseTxt}${co2Part}`;
        ccIceEl.classList.remove("hidden", "is-pos", "is-neg");
        ccIceEl.classList.add(isPos ? "is-pos" : "is-neg");
      } else {
        ccIceEl.classList.add("hidden");
      }
    }

    const startEndLbl = c.socStart != null && c.socEnd != null ? `${c.socStart} % → ${c.socEnd} %` : this._t("start_end");
    root.getElementById("cc-soc-range").textContent = startEndLbl;

    const costInp = root.getElementById("cc-cost-input");
    if (costInp && root.activeElement !== costInp) {
      costInp.value = Number.isFinite(c.cost) ? c.cost.toFixed(2) : "";
    }
    const kwhInp = root.getElementById("cc-kwh-input");
    const kwhEditLbl = root.getElementById("cc-kwh-edit-lbl");
    if (kwhEditLbl) {
      kwhEditLbl.textContent = this._lang() === "de" ? "Geladene Energie (Brutto / Säule)" : "Charged Energy (Gross / Charger)";
    }
    if (kwhInp && root.activeElement !== kwhInp) {
      kwhInp.value = c.kwh > 0 ? c.kwh.toFixed(1) : "";
    }
    const kwhLossPrev = root.getElementById("cc-kwh-loss-preview");
    if (kwhLossPrev) {
      kwhLossPrev.textContent = this._formatChargeLossNote(c.kwh, c.netKwh, c.kwhEstimatedLoss);
    }
    const rateTag = c.costManual
      ? this._t("manual_tag")
      : c.tariffSource === "evcc"
      ? this._t("evcc_tag")
      : c.tariffSource === "dynamic_home"
      ? this._t("dynamic_tag")
      : "";
    const netRatePart =
      c.netKwh > 0.2 && c.kwh > c.netKwh + 0.1
        ? ` (${this._fmtSubUnitPrice(c.cost / c.netKwh, 1)} ${this._lang() === "de" ? "Akku" : "net"})`
        : "";
    root.getElementById("cc-cost-rate").textContent =
      c.kwh > 0
        ? `${this._fmtSubUnitPrice(c.cost / c.kwh, 1)}/kWh${netRatePart}${rateTag}`
        : `– ${this._currency().sub}/kWh`;

    this._renderChargeCurveChart(
      root.getElementById("cc-chart"),
      c, "session", this._activeCurveIdx,
      (ratio) => {
        this._activeCurveIdx = ratio;
      }
    );

    const baseNote = c.curveEstimated
      ? this._t("curve_est_note")
      : this._t("curve_meas_note");
    if (pList.length) {
      const pDetails = pList
        .map((p) => `${p.soc}% (${this._formatDuration(p.durationMin)}${p.startTime && p.endTime ? `, ${p.startTime}–${p.endTime}` : ""})`)
        .join(" · ");
      root.getElementById("cc-source-note").innerHTML = `${this._escXml(baseNote)} · ${this._ico("mdi:pause-circle-outline", "tone-warn")}${this._escXml(pDetails)}`;
    } else {
      root.getElementById("cc-source-note").textContent = baseNote;
    }
    const ccTagsPrev = root.getElementById("cc-tags-preview");
    if (ccTagsPrev) {
      const curT = this._getChargeEffectiveTags(c);
      ccTagsPrev.classList.toggle("hidden", !curT.length);
      ccTagsPrev.innerHTML = curT
        .map((tg) => `<span class="tag-mini-badge"${this._tagStyleAttr(tg, false, false, "margin-left:0;font-size:11px;padding:2px 8px;")}>${this._tagDotHtml(tg, true)}#${this._escXml(tg)}</span>`)
        .join("");
      ccTagsPrev.querySelectorAll("[data-tag-color-pick]").forEach((btn) => {
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          this._openTagColorWheel(btn.dataset.tagColorPick);
        });
      });
    }
    const ccEditBtn = root.getElementById("cc-edit-toggle");
    if (ccEditBtn) ccEditBtn.classList.remove("active");

    const ccUnmergeBtn = root.getElementById("cc-unmerge-btn");
    if (ccUnmergeBtn) {
      const canSplit = this._chargesSource === "integration" && Array.isArray(c.subSessions) && c.subSessions.length >= 2;
      ccUnmergeBtn.classList.toggle("hidden", !canSplit);
    }
    this._renderChargeMetaCard(c);
  }
};
