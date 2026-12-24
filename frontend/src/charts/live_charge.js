import { fmtNum, toHHMM } from "../helpers/format.js";

export const LiveChargeChartsMixin = (Base) => class extends Base {

  _getLastConsumptionInfo() {
    const sum = this._computeStatsSummary();
    const validTrips = (this._trips || []).filter(
      (t) => Number.isFinite(t?.consumption) && t.consumption >= 6 && t.consumption <= 55
    );
    const preferred = validTrips.find((t) => (Number(t.km) || 0) >= 2) || validTrips[0] || null;
    if (preferred) {
      const routeLbl = preferred.from ? `${preferred.from} → ${preferred.to}` : preferred.to || "";
      return {
        value: preferred.consumption,
        source: "last_trip",
        routeLabel: routeLbl,
        km: preferred.km,
      };
    }
    return {
      value: sum.avgCons > 0 ? sum.avgCons : 17.2,
      source: "avg",
      routeLabel: "",
      km: 0,
    };
  }

  _updateLiveChargeTracker(isCharging, soc, kwNum) {
    if (!isCharging) {
      this._liveChargeSession = null;
      this._activeLiveCurvePos = null;
      return;
    }
    const nowTs = Date.now();
    if (!this._liveChargeSession) {
      this._liveChargeSession = {
        startTs: nowTs,
        startSoc: soc,
        curve: kwNum > 0.3 ? [{ soc, kw: Math.round(kwNum * 10) / 10 }] : [],
        kws: kwNum > 0.3 ? [Math.round(kwNum * 10) / 10] : [],
        lastSampleTs: nowTs,
      };
      return;
    }
    const sess = this._liveChargeSession;
    if (soc < sess.startSoc) {
      sess.startSoc = soc;
    }
    if (kwNum > 0.3) {
      const kwRounded = Math.round(kwNum * 10) / 10;
      const lastKw = sess.kws.length ? sess.kws[sess.kws.length - 1] : null;
      if (lastKw === null || Math.abs(lastKw - kwRounded) >= 0.2 || nowTs - sess.lastSampleTs >= 15000) {
        sess.kws.push(kwRounded);
        if (sess.kws.length > 600) sess.kws.shift();
        sess.lastSampleTs = nowTs;
      }
      const existing = sess.curve.find((p) => p.soc === soc);
      if (existing) {
        existing.kw = kwRounded;
      } else {
        sess.curve.push({ soc, kw: kwRounded });
        sess.curve.sort((a, b) => a.soc - b.soc);
      }
    }
  }

  _extractOngoingChargeFromHaHistory(curSoc, curKw) {
    const socPts = this._haSocPts || [];
    if (socPts.length < 2) return null;
    const nowTs = Date.now();
    let startIdx = socPts.length - 1;
    for (let i = socPts.length - 1; i >= 1; i--) {
      const cur = socPts[i];
      const prev = socPts[i - 1];
      const dtMin = (cur.ts - prev.ts) / 60000;
      if (dtMin > 40) break;
      if (cur.val >= prev.val) {
        startIdx = i - 1;
      } else {
        break;
      }
    }
    const p0 = socPts[startIdx];
    if (!p0 || nowTs - p0.ts > 36 * 3600000) return null;
    const startSoc = Math.min(curSoc, Math.round(p0.val));
    const powerPts = (this._haPowerPts || []).filter((p) => p.ts >= p0.ts - 120000 && p.val > 0.3);
    const buckets = new Map();
    let peakKw = curKw > 0.3 ? curKw : 0;
    for (const pp of powerPts) {
      const s = this._interpValue(socPts, pp.ts, 20 * 60000);
      if (s == null) continue;
      const sInt = Math.max(startSoc, Math.min(curSoc, Math.round(s)));
      const arr = buckets.get(sInt) || [];
      arr.push(pp.val);
      buckets.set(sInt, arr);
      if (pp.val > peakKw) peakKw = pp.val;
    }
    const curve = Array.from(buckets.entries())
      .sort((a, b) => a[0] - b[0])
      .map(([s, vals]) => ({
        soc: s,
        kw: Math.round((vals.reduce((a, b) => a + b, 0) / vals.length) * 10) / 10,
      }));
    const avgKw = powerPts.length
      ? powerPts.reduce((sum, p) => sum + p.val, 0) / powerPts.length
      : curKw;
    return {
      startTs: p0.ts,
      socStart: startSoc,
      peakKw: Math.round(peakKw * 10) / 10,
      avgKw: Math.round(avgKw * 10) / 10,
      curve,
    };
  }

  _buildDcTaperingModel() {
    const defaultPts = [
      [0, 1.0], [30, 1.0], [35, 0.96], [45, 0.86],
      [55, 0.72], [65, 0.58], [75, 0.48], [80, 0.42],
      [85, 0.34], [90, 0.25], [95, 0.16], [100, 0.10],
    ];

    const interpPts = (pts, soc) => {
      if (soc <= pts[0][0]) return pts[0][1];
      if (soc >= pts[pts.length - 1][0]) return pts[pts.length - 1][1];
      for (let i = 0; i < pts.length - 1; i++) {
        const [s0, v0] = pts[i];
        const [s1, v1] = pts[i + 1];
        if (soc >= s0 && soc <= s1) {
          const frac = (soc - s0) / Math.max(0.01, s1 - s0);
          return v0 + frac * (v1 - v0);
        }
      }
      return pts[pts.length - 1][1];
    };

    const allDc = (this._charges || []).filter(
      (c) => c?.type === "DC" && Array.isArray(c.curve) && c.curve.length >= 3
    );
    const measuredDc = allDc.filter((c) => !c.curveEstimated);
    const sourceDc = measuredDc.length >= 1 ? measuredDc : allDc;

    const buckets = new Map();
    for (const chg of sourceDc) {
      const peak = Math.max(
        ...chg.curve.map((p) => Number(p.kw) || 0),
        Number(chg.peakKw) || 0
      );
      if (peak < 24) continue;
      for (const pt of chg.curve) {
        const ps = Number(pt?.soc);
        const pk = Number(pt?.kw);
        if (!Number.isFinite(ps) || !Number.isFinite(pk) || pk <= 0.5) continue;
        const b = Math.max(0, Math.min(100, Math.round(ps / 5) * 5));
        const arr = buckets.get(b) || [];
        arr.push(Math.min(1.0, Math.max(0.08, pk / peak)));
        buckets.set(b, arr);
      }
    }

    let modelPts = defaultPts;
    const usedHistory = buckets.size >= 3 && sourceDc.length >= 1;
    if (usedHistory) {
      modelPts = [];
      for (let b = 0; b <= 100; b += 5) {
        const arr = buckets.get(b);
        if (arr && arr.length) {
          const avgRatio = arr.reduce((a, v) => a + v, 0) / arr.length;
          modelPts.push([b, avgRatio]);
        } else {
          modelPts.push([b, interpPts(defaultPts, b)]);
        }
      }
      // Monoton nicht-steigend ab 30 % SoC glätten
      for (let i = 1; i < modelPts.length; i++) {
        if (modelPts[i][0] > 30 && modelPts[i][1] > modelPts[i - 1][1]) {
          modelPts[i][1] = modelPts[i - 1][1];
        }
      }
    }

    return {
      refRatioAt: (s) => Math.max(0.08, interpPts(modelPts, s)),
      histCount: usedHistory ? sourceDc.length : 0,
      usedHistory,
    };
  }

  _estimateRemainingChargeTime(soc, target, currentKw, avgKw, cap, isDc) {
    const effKw = currentKw > 0.5 ? currentKw : avgKw;
    if (soc >= target) {
      return {
        mins: 0,
        linearMins: 0,
        taperingApplied: false,
        deltaMins: 0,
        forecastCurve: [],
        histCount: 0,
        usedHistory: false,
      };
    }
    if (effKw <= 0.5) {
      return {
        mins: null,
        linearMins: null,
        taperingApplied: false,
        deltaMins: 0,
        forecastCurve: [],
        histCount: 0,
        usedHistory: false,
      };
    }

    const kwhNeeded = ((target - soc) / 100) * cap;
    const linearMins = (kwhNeeded / effKw) * 60;

    if (!isDc || !this._dcTaperingEnabled) {
      return {
        mins: linearMins,
        linearMins,
        taperingApplied: false,
        deltaMins: 0,
        forecastCurve: [],
        histCount: 0,
        usedHistory: false,
      };
    }

    const model = this._buildDcTaperingModel();
    const refAtCur = model.refRatioAt(soc);
    const scale = effKw / refAtCur;
    const minFloorKw = Math.max(8, effKw * 0.08);

    let totalMins = 0;
    const forecastCurve = [{ soc, kw: Math.round(effKw * 10) / 10 }];
    let prevKw = effKw;

    for (let s = soc; s < target; s++) {
      const sMid = s + 0.5;
      let estKw = model.refRatioAt(sMid) * scale;
      estKw = Math.min(prevKw, Math.max(minFloorKw, estKw));
      prevKw = estKw;
      const kwhStep = (1 / 100) * cap;
      totalMins += (kwhStep / estKw) * 60;

      const nextS = s + 1;
      if (nextS === target || (nextS - soc) % 4 === 0) {
        forecastCurve.push({ soc: nextS, kw: Math.round(estKw * 10) / 10 });
      }
    }

    return {
      mins: totalMins,
      linearMins,
      taperingApplied: true,
      deltaMins: Math.max(0, Math.round(totalMins - linearMins)),
      forecastCurve,
      histCount: model.histCount,
      usedHistory: model.usedHistory,
    };
  }

  _getActiveChargeData() {
    if (!this._isCharging()) return null;
    const c = this._config;
    const socId = this._eff("soc_entity");
    const limitId = this._eff("charge_limit_entity");
    const soc = Math.min(100, Math.max(0, Math.round(this._getNumber(socId, 0))));
    const cap = this._getCapacityKwh();
    const kwNum = Math.max(0, this._getPowerKw());
    const limitNum = this._getNumber(limitId, null);
    const effLimit = this._snapLimit(limitNum !== null ? limitNum : this._localChargeLimit);
    const target = limitNum !== null && limitNum > soc ? Math.round(limitNum) : effLimit > soc ? effLimit : soc < 80 ? 80 : 100;

    const intAct = this._integrationActiveCharge;
    const haAct = this._extractOngoingChargeFromHaHistory(soc, kwNum);
    const memAct = this._liveChargeSession;

    let startSoc = soc;
    let startTs = Date.now();
    const pointMap = new Map();
    const peakCandidates = [];
    const avgCandidates = [];

    const absorb = (src) => {
      if (!src) return;
      const s0 = Number(src.socStart ?? src.startSoc ?? src.start_soc);
      if (Number.isFinite(s0) && s0 >= 0 && s0 <= soc) {
        startSoc = Math.min(startSoc, Math.round(s0));
      }
      const ts0 = Number(src.start_ts ?? src.startTs);
      if (Number.isFinite(ts0) && ts0 > 0) {
        startTs = Math.min(startTs, ts0);
      }
      if (Array.isArray(src.curve)) {
        for (const pt of src.curve) {
          const ps = Math.round(Number(pt?.soc));
          const pk = Number(pt?.kw);
          if (Number.isFinite(ps) && Number.isFinite(pk) && pk > 0.2 && ps <= soc) {
            pointMap.set(ps, Math.round(pk * 10) / 10);
            peakCandidates.push(pk);
          }
        }
      }
      if (Number.isFinite(Number(src.peakKw)) && Number(src.peakKw) > 0) peakCandidates.push(Number(src.peakKw));
      if (Number.isFinite(Number(src.avgKw)) && Number(src.avgKw) > 0) avgCandidates.push(Number(src.avgKw));
    };

    absorb(haAct);
    absorb(intAct);
    absorb(memAct);

    if (kwNum > 0.2) {
      pointMap.set(soc, Math.round(kwNum * 10) / 10);
      peakCandidates.push(kwNum);
    }

    const curve = Array.from(pointMap.entries())
      .sort((a, b) => a[0] - b[0])
      .map(([s, k]) => ({ soc: s, kw: k }));
    if (curve.length) {
      startSoc = Math.min(startSoc, curve[0].soc);
    }

    const peakKw = peakCandidates.length ? Math.round(Math.max(...peakCandidates) * 10) / 10 : Math.round(kwNum * 10) / 10;
    let avgKw = kwNum;
    if (curve.length >= 2) {
      avgKw = curve.reduce((s, p) => s + p.kw, 0) / curve.length;
    } else if (avgCandidates.length) {
      avgKw = avgCandidates[0];
    } else if (memAct?.kws?.length) {
      avgKw = memAct.kws.reduce((s, v) => s + v, 0) / memAct.kws.length;
    }
    avgKw = Math.round(avgKw * 10) / 10;

    const addedSoc = Math.max(0, soc - startSoc);
    const socAddedKwh = Math.round(((addedSoc / 100) * cap) * 10) / 10;
    const backendAdded = Number(intAct?.addedKwh);
    const addedKwh =
      Number.isFinite(backendAdded) && backendAdded >= 0.5 && backendAdded >= socAddedKwh * 0.85
        ? Math.round(backendAdded * 10) / 10
        : socAddedKwh;

    const type = Math.max(peakKw, kwNum) >= 24 ? "DC" : "AC";
    const isDc = type === "DC";
    const est = this._estimateRemainingChargeTime(soc, target, kwNum, avgKw, cap, isDc);

    const timeEntity = target === 80 ? c.time_to_80_entity : target === 100 ? c.time_to_100_entity : null;
    const sensorMins = this._getNumber(timeEntity, null);
    let minsRemaining = est.mins;
    if (sensorMins !== null && (!isDc || !this._dcTaperingEnabled)) {
      minsRemaining = sensorMins;
    }

    // Use vehicle-reported estimatedEndTime when available and HA custom charge limit is not overriding target
    const haLimitOn = this._isActive(this._eff("ha_charge_limit_switch"));
    const vehEndTs = Number(intAct?.estimatedEndTs);
    const vehRemMin = Number(intAct?.estimatedRemainingMin);
    const chgAttrEndRaw = this._getStateObj(this._eff("charging_entity"))?.attributes?.estimatedEndTime;
    const directEndTs = chgAttrEndRaw ? Date.parse(chgAttrEndRaw) : NaN;
    const effVehEndTs = Number.isFinite(vehEndTs) && vehEndTs > Date.now() - 60000
      ? vehEndTs
      : Number.isFinite(directEndTs) && directEndTs > Date.now() - 60000
      ? directEndTs
      : NaN;
    let etaFromVehicle = false;
    if (!haLimitOn && Number.isFinite(effVehEndTs) && soc < target) {
      const vMin = Number.isFinite(vehRemMin) && vehRemMin >= 0
        ? vehRemMin
        : Math.max(0, Math.round((effVehEndTs - Date.now()) / 60000));
      if (vMin > 0 && vMin <= 72 * 60) {
        minsRemaining = vMin;
        etaFromVehicle = true;
      }
    }

    let etaDate = etaFromVehicle
      ? new Date(effVehEndTs)
      : minsRemaining !== null && minsRemaining > 0
      ? new Date(Date.now() + minsRemaining * 60000)
      : null;
    const plan = this._integrationEntry?.smart_charge_plan || null;
    const timerActive = Boolean(
      this._integrationEntry?.settings?.charge_timer_active ||
      this._isActive(this._eff("charge_timer_switch"))
    );
    const usePlannedPauseEta = Boolean(
      timerActive &&
      plan &&
      soc < target &&
      Number(plan.pauseMinutes) > 0 &&
      (plan.phase === "paused_waiting" || plan.phase === "phase1_reserve") &&
      Number.isFinite(Number(plan.endTs)) &&
      Number(plan.endTs) > Date.now()
    );
    if (usePlannedPauseEta) {
      etaDate = new Date(Number(plan.endTs));
      minsRemaining = Math.max(0, Math.round((Number(plan.endTs) - Date.now()) / 60000));
    }
    const etaTimeStr =
      soc >= target
        ? this._t("target_reached")
        : etaDate
        ? this._t("time_oclock", { t: toHHMM(etaDate) })
        : "–";

    const consInfo = this._getLastConsumptionInfo();
    const refCons = Math.max(6, consInfo.value);
    const addedKm = Math.round(((addedKwh / refCons) * 100) * 10) / 10;
    const kmPerHour = Math.round((kwNum / refCons) * 100);
    const kmPerMin = Math.round((kmPerHour / 60) * 10) / 10;

    const liveIsHome = Boolean(intAct?.isHome);
    const livePricePerKwh =
      intAct?.livePricePerKwh != null && Number.isFinite(Number(intAct.livePricePerKwh))
        ? Number(intAct.livePricePerKwh)
        : null;
    const liveCost =
      intAct?.liveCost != null && Number.isFinite(Number(intAct.liveCost))
        ? Number(intAct.liveCost)
        : null;

    return {
      startTs,
      startTimeStr: toHHMM(startTs),
      isHome: liveIsHome,
      livePricePerKwh,
      liveCost,
      socStart: startSoc,
      socCurrent: soc,
      target,
      currentKw: Math.round(kwNum * 10) / 10,
      peakKw,
      avgKw,
      addedSoc,
      addedKwh,
      addedKm,
      kmPerHour,
      kmPerMin,
      minsRemaining: minsRemaining !== null ? Math.max(0, Math.round(minsRemaining)) : null,
      linearMins: est.linearMins !== null ? Math.max(0, Math.round(est.linearMins)) : null,
      taperingApplied: est.taperingApplied,
      deltaMins: est.deltaMins,
      forecastCurve: est.forecastCurve,
      taperingHistCount: est.histCount,
      taperingUsedHistory: est.usedHistory,
      etaTimeStr,
      etaIncludesPause: usePlannedPauseEta,
      type,
      consInfo,
      curve,
    };
  }

  _renderLiveChargeCurveChart(container, live, activePos, onSelect) {
    if (!container || !live) return;
    const pts = Array.isArray(live.curve) ? live.curve : [];
    if (!pts.length) {
      container.innerHTML = `<div class="empty-note">${this._t("waiting_live_pts")}</div>`;
      return;
    }

    const W = 400;
    const H = 172;
    const padL = 28;
    const padR = 8;
    const topPad = 32;
    const bottomPad = 26;
    const plotW = W - padL - padR;
    const plotH = H - topPad - bottomPad;

    const xMin = Math.min(live.socStart, pts[0].soc);
    const xMax = Math.max(live.target, live.socCurrent + 2, xMin + 10);
    const rawMaxKw = Math.max(...pts.map((p) => p.kw), live.peakKw || 0, live.currentKw || 0, 5);
    const yStep = rawMaxKw <= 15 ? 5 : rawMaxKw <= 60 ? 20 : rawMaxKw <= 160 ? 50 : 100;
    const yMax = Math.ceil((rawMaxKw * 1.14) / yStep) * yStep;

    const xPos = (s) => padL + ((s - xMin) / Math.max(1, xMax - xMin)) * plotW;
    const yPos = (k) => topPad + plotH - (Math.max(0, k) / yMax) * plotH;

    const coords = pts.map((p) => ({ x: xPos(p.soc), y: yPos(p.kw), soc: p.soc, kw: p.kw }));
    const lastPt = coords[coords.length - 1];

    const yGridSvg = [0, yMax / 2, yMax]
      .map((v) => {
        const y = yPos(v);
        return `
          <line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="var(--ev-border)" stroke-width="1" />
          <text x="${padL - 6}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" font-size="9.5" font-weight="600" fill="var(--ev-muted)">${Math.round(v)}</text>
        `;
      })
      .join("");

    const xTicksRaw = [xMin, Math.round((xMin + xMax) / 2), xMax];
    const xGridSvg = xTicksRaw
      .map((s, idx) => {
        const x = xPos(s);
        const anchor = idx === 0 ? "start" : idx === xTicksRaw.length - 1 ? "end" : "middle";
        return `
          <line x1="${x.toFixed(1)}" y1="${topPad}" x2="${x.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}" stroke="var(--ev-border)" stroke-width="1" stroke-dasharray="2 3" opacity="0.6" />
          <text x="${x.toFixed(1)}" y="${H - 8}" text-anchor="${anchor}" font-size="10" font-weight="600" fill="var(--ev-muted)">${s} %</text>
        `;
      })
      .join("");

    const targetX = xPos(live.target);
    const showTargetLine = live.target > live.socCurrent && live.target <= xMax;
    const targetLineSvg = showTargetLine
      ? `<line x1="${targetX.toFixed(1)}" y1="${topPad}" x2="${targetX.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}"
           stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="4 3" opacity="0.6" />
         <text x="${(targetX - 4).toFixed(1)}" y="${(topPad + 11).toFixed(1)}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-accent-fg)">${this._escXml(this._t("target_soc_short", { v: live.target }))}</text>`
      : "";

    const avgY = live.avgKw > 0 ? yPos(live.avgKw) : null;
    const avgLineSvg =
      avgY !== null
        ? `<line x1="${padL}" y1="${avgY.toFixed(1)}" x2="${W - padR}" y2="${avgY.toFixed(1)}" stroke="var(--ev-climate)" stroke-width="1.3" stroke-dasharray="4 3" opacity="0.85" />
           <text x="${W - padR - 2}" y="${(avgY - 4).toFixed(1)}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-climate)">${this._avgMark()} ${fmtNum(live.avgKw, 1)} kW</text>`
        : "";

    let forecastSvg = "";
    const fcPts = live.taperingApplied && Array.isArray(live.forecastCurve) ? live.forecastCurve : [];
    if (fcPts.length >= 2) {
      const fcCoords = fcPts.map((p) => ({ x: xPos(p.soc), y: yPos(p.kw) }));
      const fcD = fcCoords
        .map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
        .join(" ");
      const fcLast = fcCoords[fcCoords.length - 1];
      forecastSvg = `
        <path d="${fcD}" fill="none" stroke="var(--ev-accent)" stroke-width="2" stroke-dasharray="5 4" stroke-linecap="round" opacity="0.62" />
        <circle cx="${fcLast.x.toFixed(1)}" cy="${fcLast.y.toFixed(1)}" r="3.6" fill="var(--ev-tile-bg)" stroke="var(--ev-accent)" stroke-width="2" opacity="0.85" />
      `;
    }

    if (coords.length === 1) {
      const pillText = `Live · ${lastPt.soc} % · ${fmtNum(lastPt.kw, 1)} kW`;
      const pillW = Math.max(106, pillText.length * 6.4 + 18);
      const pillX = Math.min(W - pillW - 4, Math.max(padL, lastPt.x - pillW / 2));
      container.innerHTML = `
        <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">
          <text x="${padL - 6}" y="${topPad - 10}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-muted)">kW</text>
          ${yGridSvg}
          ${xGridSvg}
          ${targetLineSvg}
          ${forecastSvg}
          <line x1="${lastPt.x.toFixed(1)}" y1="24" x2="${lastPt.x.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}" stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.65" />
          <circle cx="${lastPt.x.toFixed(1)}" cy="${lastPt.y.toFixed(1)}" r="9" fill="var(--ev-accent)" opacity="0.24" />
          <circle cx="${lastPt.x.toFixed(1)}" cy="${lastPt.y.toFixed(1)}" r="5.5" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.4" />
          <rect x="${pillX.toFixed(1)}" y="2" width="${pillW.toFixed(1)}" height="21" rx="10.5" fill="var(--ev-accent)" />
          <text x="${(pillX + pillW / 2).toFixed(1)}" y="16" text-anchor="middle" font-size="10.2" font-weight="700" fill="var(--ev-accent-text)">${pillText}</text>
        </svg>
      `;
      return;
    }

    const segs = [];
    let lineD = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
    for (let i = 0; i < coords.length - 1; i++) {
      const p0 = coords[Math.max(0, i - 1)];
      const p1 = coords[i];
      const p2 = coords[i + 1];
      const p3 = coords[Math.min(coords.length - 1, i + 2)];
      const cp1x = Math.min(p2.x, Math.max(p1.x, p1.x + (p2.x - p0.x) / 6));
      const cp1y = Math.min(topPad + plotH, Math.max(topPad, p1.y + (p2.y - p0.y) / 6));
      const cp2x = Math.min(p2.x, Math.max(p1.x, p2.x - (p3.x - p1.x) / 6));
      const cp2y = Math.min(topPad + plotH, Math.max(topPad, p2.y - (p3.y - p1.y) / 6));
      lineD += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
      segs.push({ p1, cp1: { x: cp1x, y: cp1y }, cp2: { x: cp2x, y: cp2y }, p2 });
    }
    const areaD = `${lineD} L ${lastPt.x.toFixed(1)} ${(topPad + plotH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(topPad + plotH).toFixed(1)} Z`;

    container.innerHTML = `
      <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" style="touch-action:none;user-select:none;-webkit-user-select:none;">
        <defs>
          <linearGradient id="grad-live-charge-curve" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="0.40" />
            <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.02" />
          </linearGradient>
        </defs>
        <text x="${padL - 6}" y="${topPad - 10}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-muted)">kW</text>
        ${yGridSvg}
        ${xGridSvg}
        ${targetLineSvg}
        <path d="${areaD}" fill="url(#grad-live-charge-curve)" />
        <path d="${lineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.8" stroke-linecap="round"
          style="filter:drop-shadow(0 0 6px color-mix(in srgb, var(--ev-accent) 45%, transparent))" />
        ${forecastSvg}
        ${avgLineSvg}
        <circle cx="${lastPt.x.toFixed(1)}" cy="${lastPt.y.toFixed(1)}" r="9.5" fill="var(--ev-accent)" opacity="0.22" />
        <line class="sc-line" x1="0" y1="24" x2="0" y2="${(topPad + plotH).toFixed(1)}"
          stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.65" />
        <circle class="sc-dot" cx="0" cy="0" r="5.5" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.4" />
        <rect class="sc-pill" x="${padL}" y="2" width="110" height="21" rx="10.5" fill="var(--ev-accent)" />
        <text class="sc-text" x="${padL + 55}" y="16" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ev-accent-text)"></text>
        <rect class="sc-zone" x="0" y="0" width="${W}" height="${H}" fill="transparent" style="cursor:ew-resize;touch-action:none;" />
      </svg>
    `;

    const svg = container.querySelector("svg");
    const lineEl = svg.querySelector(".sc-line");
    const dotEl = svg.querySelector(".sc-dot");
    const pillEl = svg.querySelector(".sc-pill");
    const textEl = svg.querySelector(".sc-text");
    const zoneEl = svg.querySelector(".sc-zone");

    const minDrawX = coords[0].x;
    const maxDrawX = lastPt.x;

    const updateAtX = (rawX, emit = false) => {
      const targetX = Math.max(minDrawX, Math.min(maxDrawX, rawX));
      let seg = segs[segs.length - 1];
      for (let i = 0; i < segs.length; i++) {
        if (targetX <= segs[i].p2.x || i === segs.length - 1) {
          seg = segs[i];
          break;
        }
      }
      const { x, y } = this._evalCubicBezierAtX(seg, targetX);
      const socVal = xMin + ((x - padL) / plotW) * Math.max(1, xMax - xMin);
      const kwVal = Math.max(0, ((topPad + plotH - y) / plotH) * yMax);
      const isLiveEnd = Math.abs(x - maxDrawX) < 1.5;
      const pillText = `${isLiveEnd ? "Live · " : ""}${Math.round(socVal)} % · ${fmtNum(kwVal, 1)} kW`;
      const pillW = Math.max(94, pillText.length * 6.5 + 16);
      const pillX = Math.min(W - pillW - 4, Math.max(padL, x - pillW / 2));

      lineEl.setAttribute("x1", x.toFixed(1));
      lineEl.setAttribute("x2", x.toFixed(1));
      dotEl.setAttribute("cx", x.toFixed(1));
      dotEl.setAttribute("cy", y.toFixed(1));
      pillEl.setAttribute("x", pillX.toFixed(1));
      pillEl.setAttribute("width", pillW.toFixed(1));
      textEl.setAttribute("x", (pillX + pillW / 2).toFixed(1));
      textEl.textContent = pillText;

      if (emit && typeof onSelect === "function") {
        const ratio = maxDrawX > minDrawX ? (x - minDrawX) / (maxDrawX - minDrawX) : 1;
        onSelect(ratio);
      }
    };

    const clientToSvgX = (clientX) => {
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return maxDrawX;
      return ((clientX - rect.left) / rect.width) * W;
    };

    let dragging = false;
    zoneEl.addEventListener("pointerdown", (e) => {
      dragging = true;
      if (zoneEl.setPointerCapture) {
        try { zoneEl.setPointerCapture(e.pointerId); } catch {}
      }
      updateAtX(clientToSvgX(e.clientX), true);
    });
    zoneEl.addEventListener("pointermove", (e) => {
      if (!dragging && e.pointerType !== "mouse") return;
      if (dragging || e.buttons === 1) {
        updateAtX(clientToSvgX(e.clientX), true);
      }
    });
    const stopDrag = (e) => {
      if (!dragging) return;
      dragging = false;
      if (zoneEl.releasePointerCapture) {
        try { zoneEl.releasePointerCapture(e.pointerId); } catch {}
      }
    };
    zoneEl.addEventListener("pointerup", stopDrag);
    zoneEl.addEventListener("pointercancel", stopDrag);

    let initX = maxDrawX;
    if (typeof activePos === "number" && Number.isFinite(activePos) && activePos >= 0 && activePos <= 1) {
      initX = minDrawX + activePos * (maxDrawX - minDrawX);
    }
    updateAtX(initX, false);
  }

  _renderLiveChargeSection() {
    const root = this.shadowRoot;
    if (!root) return;
    const live = this._getActiveChargeData();
    const isLive = Boolean(live);

    const kpiGrid = root.getElementById("sh-charge-kpi-grid");
    const kpiAdded = root.getElementById("sh-kpi-added");
    const kpiRate = root.getElementById("sh-kpi-rate");
    const curveCard = root.getElementById("sh-live-curve-card");
    if (kpiGrid) kpiGrid.classList.toggle("cols-4", isLive);
    if (kpiAdded) kpiAdded.classList.toggle("hidden", !isLive);
    if (kpiRate) kpiRate.classList.toggle("hidden", !isLive);
    if (curveCard) curveCard.classList.toggle("hidden", !isLive);
    if (!isLive) return;

    const addedKmEl = root.getElementById("sh-live-added-km");
    const addedKwhEl = root.getElementById("sh-live-added-kwh");
    const kmRateEl = root.getElementById("sh-live-km-rate");
    const kmMinEl = root.getElementById("sh-live-km-min");
    const curveMetaEl = root.getElementById("sh-live-curve-meta");
    const consBasisEl = root.getElementById("sh-live-cons-basis");

    const addedDisp = this._convDist(live.addedKm);
    const rateHrDisp = Math.round(this._convDist(live.kmPerHour));
    const rateMinDisp = this._convDist(live.kmPerMin);
    const dUnit = this._distUnit();
    addedKmEl.textContent = `+${fmtNum(addedDisp, addedDisp >= 10 ? 0 : 1)} ${dUnit}`;
    addedKwhEl.textContent = `+${fmtNum(live.addedKwh, 1)} kWh · ${live.socStart} → ${live.socCurrent} %`;
    kmRateEl.textContent = `${fmtNum(rateHrDisp, 0)} ${dUnit}/h`;
    kmMinEl.textContent = `${fmtNum(rateMinDisp, 1)} ${dUnit}/${this._t("min_unit")}`;
    const baseMeta = this._t("since_peak", { type: live.type, t: live.startTimeStr, kw: fmtNum(live.peakKw, 1) });
    if (live.isHome && live.livePricePerKwh !== null) {
      const dynMeta = this._t("live_home_tariff", {
        rate: this._fmtSubUnitPrice(live.livePricePerKwh, 1),
        cost: this._fmtMoney(live.liveCost ?? 0, 2),
      });
      curveMetaEl.textContent = `${baseMeta} · ${dynMeta}`;
    } else {
      curveMetaEl.textContent = baseMeta;
    }

    const tapBtn = root.getElementById("sh-live-tapering-btn");
    const tapLbl = root.getElementById("sh-live-tapering-lbl");
    if (tapBtn && tapLbl) {
      const showTap = live.type === "DC" && live.socCurrent < live.target;
      tapBtn.classList.toggle("hidden", !showTap);
      tapBtn.classList.toggle("active", Boolean(this._dcTaperingEnabled));
      tapLbl.textContent = this._dcTaperingEnabled
        ? live.deltaMins > 0
          ? this._t("tapering_plus", { m: live.deltaMins })
          : this._t("tapering_on")
        : this._t("tapering_linear");
    }

    const consValStr = `${this._fmtConsumptionVal(live.consInfo.value)} ${this._consumptionUnitLabel()}`;
    const baseText =
      live.consInfo.source === "last_trip"
        ? this._t("cons_basis_trip", { cons: consValStr, route: live.consInfo.routeLabel ? ` (${live.consInfo.routeLabel})` : "" })
        : this._t("cons_basis_avg", { cons: consValStr });
    let tapText = "";
    if (live.type === "DC" && live.socCurrent < live.target) {
      if (live.taperingApplied) {
        const srcTxt = live.taperingUsedHistory
          ? `${live.taperingHistCount} ${live.taperingHistCount === 1 ? this._t("tapering_hist_one") : this._t("tapering_hist_many")}`
          : this._t("tapering_ref");
        const diffTxt = live.deltaMins > 0 ? this._t("tapering_diff_plus", { m: live.deltaMins }) : this._t("active").toLowerCase();
        tapText = this._t("tapering_forecast", { src: srcTxt, diff: diffTxt });
      } else {
        tapText = this._t("tapering_linear_note");
      }
    }
    consBasisEl.textContent = `${baseText}${tapText}`;

    this._renderLiveChargeCurveChart(
      root.getElementById("sh-live-curve-chart"),
      live,
      this._activeLiveCurvePos,
      (ratio) => {
        this._activeLiveCurvePos = ratio;
      }
    );
  }

  _renderDonutChart(container, segments, centerTop, centerSub) {
    if (!container) return;
    const total = segments.reduce((s, x) => s + Math.max(0, x.value), 0);
    const r = 44;
    const circ = 2 * Math.PI * r;
    let offset = 0;

    const arcs =
      total > 0
        ? segments
            .filter((s) => s.value > 0)
            .map((s) => {
              const len = (s.value / total) * circ;
              const dash = `${Math.max(2, len - 3).toFixed(1)} ${circ.toFixed(1)}`;
              const html = `<circle cx="60" cy="60" r="${r}" fill="none" stroke="${s.color}" stroke-width="13"
                stroke-dasharray="${dash}" stroke-dashoffset="${(-offset).toFixed(1)}"
                stroke-linecap="round" transform="rotate(-90 60 60)" />`;
              offset += len;
              return html;
            })
            .join("")
        : "";

    const legend = segments
      .map(
        (s) => `
        <div class="donut-leg-row">
          <span class="donut-dot" style="background:${s.color};"></span>
          <span class="donut-leg-lbl">${s.label}</span>
          <b class="donut-leg-val">${s.display}</b>
        </div>`
      )
      .join("");

    container.innerHTML = `
      <div class="donut-wrap">
        <div class="donut-legend">${legend}</div>
        <svg class="donut-svg" viewBox="0 0 120 120">
          <circle cx="60" cy="60" r="${r}" fill="none" stroke="var(--ev-track)" stroke-width="13" />
          ${arcs}
          <text x="60" y="57" text-anchor="middle" font-size="14" font-weight="700" fill="var(--ev-text)">${centerTop}</text>
          <text x="60" y="72" text-anchor="middle" font-size="9.5" font-weight="600" fill="var(--ev-muted)">${centerSub}</text>
        </svg>
      </div>
    `;
  }
};
