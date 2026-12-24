import { toIsoDate } from "../helpers/format.js";
import { getLocalizedMonths } from "../i18n/index.js";

export const DataStatsMixin = (Base) => class extends Base {

  /* ===============================================================
     ZEITRAUM-FILTER & DYNAMISCHE JAHRESKILOMETER-SCHÄTZUNG
     =============================================================== */
  _getAvailableMonths() {
    const set = new Set([toIsoDate(new Date()).slice(0, 7)]);
    for (const t of this._trips) if (t.date?.length >= 7) set.add(t.date.slice(0, 7));
    for (const c of this._charges) if (c.date?.length >= 7) set.add(c.date.slice(0, 7));
    return Array.from(set).sort().reverse();
  }

  _getAvailableYears() {
    const set = new Set([String(new Date().getFullYear())]);
    for (const t of this._trips) if (t.date?.length >= 4) set.add(t.date.slice(0, 4));
    for (const c of this._charges) if (c.date?.length >= 4) set.add(c.date.slice(0, 4));
    return Array.from(set).sort().reverse();
  }

  _formatMonthLabel(ym) {
    if (!ym || ym.length < 7) return ym || "–";
    const y = ym.slice(0, 4);
    const mIdx = Math.max(0, Math.min(11, Number(ym.slice(5, 7)) - 1));
    return `${this._months(false)[mIdx]} ${y}`;
  }

  _getMaxWeekOffset() {
    const now = new Date();
    now.setHours(12, 0, 0, 0);
    let minIso = "";
    for (const t of this._trips || []) {
      if (t.date && (!minIso || t.date < minIso)) minIso = t.date;
    }
    let maxOff = 0;
    if (minIso) {
      const firstDt = new Date(`${minIso}T12:00:00`);
      if (!Number.isNaN(firstDt.getTime())) {
        const diffDays = Math.max(0, Math.floor((now.getTime() - firstDt.getTime()) / 86400000));
        maxOff = Math.floor(diffDays / 7);
      }
    }
    const wArr = this._integrationEntry?.efficiency?.weeks_7d;
    if (Array.isArray(wArr) && wArr.length > 1) {
      maxOff = Math.max(maxOff, wArr.length - 1);
    }
    return Math.min(51, Math.max(0, maxOff));
  }

  _getSelected7dBounds(offsetOverride = null) {
    const maxOff = this._getMaxWeekOffset();
    const off = Math.max(0, Math.min(maxOff, Number(offsetOverride ?? this._statsWeekOffset) || 0));
    const endDt = new Date();
    endDt.setHours(12, 0, 0, 0);
    endDt.setDate(endDt.getDate() - off * 7);
    const dates = [];
    for (let i = 6; i >= 0; i--) {
      const d = new Date(endDt.getTime());
      d.setDate(endDt.getDate() - i);
      dates.push(toIsoDate(d));
    }
    const startDt = new Date(`${dates[0]}T12:00:00`);
    const curLang = this._lang();
    const isDe = curLang === "de";
    const mNames = getLocalizedMonths(curLang, true);
    const fmtD = (dt, withYear = false) =>
      isDe
        ? `${dt.getDate()}. ${mNames[dt.getMonth()]}${withYear ? ` ${String(dt.getFullYear()).slice(-2)}` : ""}`
        : `${mNames[dt.getMonth()]} ${dt.getDate()}${withYear ? ` '${String(dt.getFullYear()).slice(-2)}` : ""}`;
    const showYr = startDt.getFullYear() !== new Date().getFullYear() || endDt.getFullYear() !== new Date().getFullYear();
    const rangeLbl = `${fmtD(startDt, showYr)} – ${fmtD(endDt, showYr)}`;
    return {
      offset: off,
      maxOffset: maxOff,
      startIso: dates[0],
      endIso: dates[6],
      dates,
      label: rangeLbl,
    };
  }

  _getActiveEfficiencyPeriod() {
    const eff = this._integrationEntry?.efficiency || null;
    if (!eff) return null;
    const mode = this._statsPeriodMode || "month";
    if (mode === "since_charge") return null;
    if (mode === "7d") {
      const off = Math.max(0, Number(this._statsWeekOffset) || 0);
      if (Array.isArray(eff.weeks_7d) && eff.weeks_7d[off]) return eff.weeks_7d[off];
      return off === 0 ? (eff.period_7d || null) : null;
    }
    if (mode === "month") {
      const ym = this._statsSelectedMonth || toIsoDate(new Date()).slice(0, 7);
      return eff.by_month?.[ym] || null;
    }
    if (mode === "year") {
      const yStr = this._statsSelectedYear || String(new Date().getFullYear());
      return eff.by_year?.[yStr] || null;
    }
    return eff.period_all || eff.period_30d || null;
  }

  _computePeriodStats() {
    const sum = this._computeStatsSummary();
    const mode = this._statsPeriodMode;
    const now = new Date();
    const curYear = now.getFullYear();

    let prefix = "";
    let periodLabel = this._t("period_all_lbl");
    let bounds7 = null;
    if (mode === "since_charge") {
      const slc = this._integrationEntry?.charge_insights?.since_last_charge;
      const cutoffTs = Number(slc?.charge_end_ts || 0);
      const fSc = cutoffTs > 0 ? this._trips.filter((t) => Number(t.ts || 0) > cutoffTs) : [];
      const scKm = fSc.reduce((s, t) => s + (Number(t.km) || 0), 0);
      const scE = fSc.reduce((s, t) => s + (Number(t.kwh) || 0), 0);
      const scCons = scKm >= 3 && scE > 0 ? (scE / scKm) * 100 : sum.avgCons;
      return {
        periodLabel: this._t("period_since_charge"),
        km: scKm,
        tripCount: fSc.length,
        cons: scCons,
        totalKwh: scE,
        projectedYearKm: 0,
        projectionSub: "",
        selYearNum: curYear,
        isCurrentYear: true,
      };
    } else if (mode === "7d") {
      bounds7 = this._getSelected7dBounds();
      periodLabel = bounds7.offset === 0 ? this._t("last_7_days") : bounds7.label;
    } else if (mode === "month") {
      prefix = this._statsSelectedMonth;
      periodLabel = this._formatMonthLabel(prefix);
    } else if (mode === "year") {
      prefix = this._statsSelectedYear;
      periodLabel = this._t("calendar_year", { y: prefix });
    }

    const fTrips =
      mode === "7d" && bounds7
        ? this._trips.filter((t) => t.date && t.date >= bounds7.startIso && t.date <= bounds7.endIso)
        : prefix
        ? this._trips.filter((t) => t.date?.startsWith(prefix))
        : this._trips;
    const fCharges =
      mode === "7d" && bounds7
        ? this._charges.filter((c) => c.date && c.date >= bounds7.startIso && c.date <= bounds7.endIso)
        : prefix
        ? this._charges.filter((c) => c.date?.startsWith(prefix))
        : this._charges;

    // Fahrstrecke im gewählten Zeitraum (ohne Vorbesitzer-Tachostand einzumischen)
    const calInfo = this._getConsumptionBaselineInfo();
    const calF = calInfo.active ? (calInfo.calFactor || 1.0) : 1.0;

    let km = fTrips.reduce((s, t) => s + t.km, 0);
    if (mode === "7d" && bounds7 && bounds7.offset === 0 && this._odoDaily.length) {
      const odo7 = this._odoDaily.reduce((s, d) => s + (Number(d.value) || 0), 0);
      if (odo7 > km) km = odo7;
    }
    if (mode === "all" && calInfo.active && calInfo.preKm > 0.5) {
      km += calInfo.preKm;
    }

    // Verbrauch im gewählten Zeitraum (globale Bordcomputer-Kalibrierung wirkt auf alle Zeiträume!)
    const tripsWithE = fTrips.filter((t) => t.kwh > 0 && t.km > 0);
    const eKm = tripsWithE.reduce((s, t) => s + t.km, 0);
    const eKwh = tripsWithE.reduce((s, t) => s + t.kwh, 0) * calF;
    const chargedKwh = fCharges.reduce((s, c) => s + c.kwh, 0);

    let cons = sum.avgCons;
    if (mode === "all" && calInfo.active && calInfo.combinedCons !== null) {
      cons = calInfo.combinedCons;
    } else if (eKm >= 5 && eKwh > 0) {
      const raw = (eKwh / eKm) * 100;
      if (raw >= 7 && raw <= 48) cons = raw;
    } else if (km >= 20 && chargedKwh > 0) {
      const raw = (chargedKwh / km) * 100;
      if (raw >= 8 && raw <= 45) cons = raw;
    }

    const totalKwh =
      mode === "all" && calInfo.active
        ? calInfo.combinedKwh
        : eKwh > 0
        ? eKwh
        : (km * cons) / 100;

    // Dynamische Jahreskilometer-Schätzung (nutzt reale eigene Fahrten statt Vorbesitzer-Tachostand)
    const selYearNum = mode === "year" ? Number(this._statsSelectedYear) : curYear;
    const isCurrentYear = selYearNum === curYear;
    const isLeap = (y) => (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
    const totalDaysInYear = isLeap(selYearNum) ? 366 : 365;

    const yearTrips = this._trips.filter((t) => t.date?.startsWith(String(selYearNum)));
    const ytdKm = yearTrips.reduce((s, t) => s + t.km, 0);

    let projectedYearKm = Math.round(ytdKm);
    let projectionSub = this._t("annual_completed", { y: selYearNum });

    if (isCurrentYear && ytdKm > 0) {
      const yearStart = new Date(curYear, 0, 1);
      const elapsedFromJan = Math.max(1, (now.getTime() - yearStart.getTime()) / 86400000);
      const remDays = Math.max(0, totalDaysInYear - elapsedFromJan);

      const prevYearStr = String(curYear - 1);
      const prevTrips = this._trips.filter((t) => t.date?.startsWith(prevYearStr));
      const prevYearKm = prevTrips.reduce((s, t) => s + t.km, 0);

      let prevObservedDays = isLeap(curYear - 1) ? 366 : 365;
      if (prevTrips.length > 0) {
        const earliestPrev = prevTrips.reduce((minD, t) => (t.date < minD ? t.date : minD), prevTrips[0].date);
        const dPrevStart = new Date(`${earliestPrev}T00:00:00`);
        const dPrevEnd = new Date(curYear - 1, 11, 31, 23, 59, 59);
        const spanDays = (dPrevEnd.getTime() - dPrevStart.getTime()) / 86400000;
        if (spanDays >= 14 && spanDays < prevObservedDays) {
          prevObservedDays = spanDays;
        }
      }

      if (prevYearKm > 0 && prevTrips.length >= 2) {
        const rYtd = ytdKm / elapsedFromJan;
        const rPrev = prevYearKm / Math.max(14, prevObservedDays);
        const weightCur = elapsedFromJan / (elapsedFromJan + 60);
        const rRem = weightCur * rYtd + (1 - weightCur) * rPrev;
        projectedYearKm = Math.round(ytdKm + rRem * remDays);
        projectionSub = this._t("annual_prev_year", { y: prevYearStr, pct: Math.round(weightCur * 100) });
      } else {
        const earliestCur = yearTrips.reduce((minD, t) => (t.date < minD ? t.date : minD), yearTrips[0].date);
        const dCurStart = new Date(`${earliestCur}T00:00:00`);
        const obsDays = Math.max(7, (now.getTime() - dCurStart.getTime()) / 86400000);
        const rOwn = ytdKm / obsDays;
        projectedYearKm = Math.round(rOwn * totalDaysInYear);
        projectionSub = this._t("annual_proj_cur", { y: curYear, pm: this._fmtDist(rOwn * 30.4, 0) });
      }
    }

    return {
      periodLabel,
      km,
      tripCount: fTrips.length,
      cons,
      totalKwh,
      projectedYearKm,
      projectionSub,
      selYearNum,
      isCurrentYear,
    };
  }

  _buildPeriodConsumptionSeries() {
    const mode = this._statsPeriodMode;
    const cDigits = this._consumptionDigits();
    const pow = Math.pow(10, cDigits);
    const toDisplay = (c) => Math.round(this._convConsumption(c) * pow) / pow;

    const getTripEnergy = (t) => {
      const km = Number(t?.km) || 0;
      if (km <= 0.1) return null;
      let kwh = Number(t?.kwh) || 0;
      if (kwh <= 0 && Number(t?.consumption) > 0) {
        kwh = (Number(t.consumption) * km) / 100;
      }
      if (kwh <= 0) return null;
      const c = (kwh / km) * 100;
      if (c < 5 || c > 60) return null;
      return { km, kwh };
    };

    const aggregateMap = (map, sortFn) => {
      const entries = Array.from(map.entries()).sort(sortFn);
      const pts = [];
      for (const [, rec] of entries) {
        if (rec.km <= 0.1 || rec.kwh <= 0) continue;
        const cons = (rec.kwh / rec.km) * 100;
        if (cons < 5 || cons > 60) continue;
        pts.push({
          xVal: rec.xVal,
          label: rec.label,
          detail: rec.detail,
          km: Math.round(rec.km * 10) / 10,
          tripsCount: rec.count,
          rawCons: Math.round(cons * 10) / 10,
          value: toDisplay(cons),
        });
      }
      return pts;
    };

    // 0. Ab Laden -> Einzelne Fahrten seit letzter Ladung
    if (mode === "since_charge") {
      const slc = this._integrationEntry?.charge_insights?.since_last_charge;
      const cutoffTs = Number(slc?.charge_end_ts || 0);
      const pts = [];
      const fSc = (cutoffTs > 0 ? this._trips.filter((t) => Number(t.ts || 0) > cutoffTs) : [])
        .slice()
        .sort((a, b) => Number(a.ts || 0) - Number(b.ts || 0));
      fSc.forEach((t, idx) => {
        const en = getTripEnergy(t);
        if (!en) return;
        const cons = (en.kwh / en.km) * 100;
        const dLbl = t.date ? `${t.date.slice(8, 10)}.${t.date.slice(5, 7)}.` : `#${idx + 1}`;
        pts.push({
          xVal: idx + 1,
          label: dLbl,
          detail: `${dLbl} ${t.time || ""}`.trim(),
          km: Math.round(en.km * 10) / 10,
          tripsCount: 1,
          rawCons: Math.round(cons * 10) / 10,
          value: toDisplay(cons),
        });
      });
      return {
        title: this._t("period_since_charge"),
        sub: this._consumptionUnitLabel(),
        xLabels: pts.length ? [pts[0].label, pts[pts.length - 1].label] : [],
        pts,
      };
    }

    // 1. Monatlich -> Tägliche Abstufung
    if (mode === "month") {
      const ym = this._statsSelectedMonth || toIsoDate(new Date()).slice(0, 7);
      const [yStr, mStr] = ym.split("-");
      const year = Number(yStr) || new Date().getFullYear();
      const month = Number(mStr) || new Date().getMonth() + 1;
      const daysInMonth = new Date(year, month, 0).getDate();

      const byDay = new Map();
      for (const t of this._trips) {
        if (!t.date?.startsWith(ym)) continue;
        const en = getTripEnergy(t);
        if (!en) continue;
        const day = Number(t.date.slice(8, 10));
        if (!Number.isFinite(day) || day < 1 || day > daysInMonth) continue;
        const dd = String(day).padStart(2, "0");
        const mm = String(month).padStart(2, "0");
        const cur = byDay.get(day) || {
          xVal: day,
          label: `${dd}.${mm}.`,
          detail: `${dd}.${mm}.${String(year).slice(-2)}`,
          km: 0,
          kwh: 0,
          count: 0,
        };
        cur.km += en.km;
        cur.kwh += en.kwh;
        cur.count += 1;
        byDay.set(day, cur);
      }

      const points = aggregateMap(byDay, (a, b) => a[0] - b[0]);
      const todayIso = toIsoDate(new Date());
      const isCurrentMonth = ym === todayIso.slice(0, 7);
      const lastDataDay = points.length ? points[points.length - 1].xVal : daysInMonth;
      const todayDay = Math.min(daysInMonth, Number(todayIso.slice(8, 10)) || lastDataDay);
      const xMaxDay = isCurrentMonth && points.length >= 2
        ? Math.min(daysInMonth, Math.max(lastDataDay, todayDay, 2))
        : daysInMonth;
      const mmPad = String(month).padStart(2, "0");
      const midDay = Math.max(1, Math.round((1 + xMaxDay) / 2));
      const rawTicks = [
        { xVal: 1, label: `1.${mmPad}.` },
        ...(xMaxDay > 3 && midDay > 1 && midDay < xMaxDay ? [{ xVal: midDay, label: `${midDay}.${mmPad}.` }] : []),
        { xVal: xMaxDay, label: `${xMaxDay}.${mmPad}.` },
      ];
      return {
        title: points.length
          ? `${points.length} ${points.length === 1 ? this._t("driving_day_one") : this._t("driving_day_many")}`
          : this._t("no_driving_days", { p: this._formatMonthLabel(ym) }),
        sub: points.length ? this._consumptionUnitLabel() : "",
        points,
        xMin: 1,
        xMax: xMaxDay,
        xTicks: rawTicks,
      };
    }

    // 2. Jährlich -> Monatliche Abstufung
    if (mode === "year") {
      const yStr = this._statsSelectedYear || String(new Date().getFullYear());
      const byMonth = new Map();
      for (const t of this._trips) {
        if (!t.date?.startsWith(yStr)) continue;
        const en = getTripEnergy(t);
        if (!en) continue;
        const m = Number(t.date.slice(5, 7));
        if (!Number.isFinite(m) || m < 1 || m > 12) continue;
        const cur = byMonth.get(m) || {
          xVal: m,
          label: this._months(true)[m - 1],
          detail: `${this._months(false)[m - 1]} ${yStr}`,
          km: 0,
          kwh: 0,
          count: 0,
        };
        cur.km += en.km;
        cur.kwh += en.kwh;
        cur.count += 1;
        byMonth.set(m, cur);
      }

      const points = aggregateMap(byMonth, (a, b) => a[0] - b[0]);
      const mShort = this._months(true);
      return {
        title: points.length
          ? `${points.length} ${points.length === 1 ? this._t("month_one") : this._t("month_many")}`
          : this._t("no_month_data", { y: yStr }),
        sub: points.length ? this._consumptionUnitLabel() : "",
        points,
        xMin: 1,
        xMax: 12,
        xTicks: [
          { xVal: 1, label: mShort[0] },
          { xVal: 4, label: mShort[3] },
          { xVal: 7, label: mShort[6] },
          { xVal: 10, label: mShort[9] },
          { xVal: 12, label: mShort[11] },
        ],
      };
    }

    // 3. Absolut -> 4-Monate-Abstufung (Tertiale)
    const TERTIAL_LABELS = this._t("tertials");
    const byTertial = new Map();
    for (const t of this._trips) {
      if (!t.date || t.date.length < 7) continue;
      const en = getTripEnergy(t);
      if (!en) continue;
      const y = Number(t.date.slice(0, 4));
      const m = Number(t.date.slice(5, 7));
      if (!Number.isFinite(y) || !Number.isFinite(m) || m < 1 || m > 12) continue;
      const tSlot = Math.floor((m - 1) / 4); // 0, 1, 2
      const tIdx = y * 3 + tSlot;
      const shortY = String(y).slice(-2);
      const lbl = `${TERTIAL_LABELS[tSlot]} ${shortY}`;
      const cur = byTertial.get(tIdx) || {
        xVal: tIdx,
        label: lbl,
        detail: `${TERTIAL_LABELS[tSlot]} ${y}`,
        km: 0,
        kwh: 0,
        count: 0,
      };
      cur.km += en.km;
      cur.kwh += en.kwh;
      cur.count += 1;
      byTertial.set(tIdx, cur);
    }

    const points = aggregateMap(byTertial, (a, b) => a[0] - b[0]);
    if (!points.length) {
      return {
        title: this._t("no_longterm_data"),
        sub: "",
        points: [],
        xMin: 0,
        xMax: 1,
        xTicks: [],
      };
    }

    const xMin = points[0].xVal;
    const xMax = points[points.length - 1].xVal;
    let xTicks = [];
    if (points.length <= 4) {
      xTicks = points.map((p) => ({ xVal: p.xVal, label: p.label }));
    } else {
      const midPt = points[Math.floor(points.length / 2)];
      xTicks = [
        { xVal: points[0].xVal, label: points[0].label },
        { xVal: midPt.xVal, label: midPt.label },
        { xVal: points[points.length - 1].xVal, label: points[points.length - 1].label },
      ];
    }

    return {
      title: `${points.length} ${points.length === 1 ? this._t("period_one") : this._t("period_many")}`,
      sub: this._consumptionUnitLabel(),
      points,
      xMin,
      xMax: xMax > xMin ? xMax : xMin + 1,
      xTicks,
    };
  }
};
