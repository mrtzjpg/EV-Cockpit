import { buildSyntheticCurve } from "../helpers/demo.js";
import { fmtNum, toHHMM, toIsoDate } from "../helpers/format.js";

export const HistoryExtractMixin = (Base) => class extends Base {

  _interpValue(pts, targetTs, maxGapMs = 60 * 60 * 1000) {
    if (!pts || !pts.length) return null;
    let before = null;
    let after = null;
    for (const p of pts) {
      if (p.ts <= targetTs) before = p;
      else {
        after = p;
        break;
      }
    }
    if (before && after && after.ts - before.ts <= maxGapMs * 2) {
      const ratio = (targetTs - before.ts) / Math.max(1, after.ts - before.ts);
      return before.val + ratio * (after.val - before.val);
    }
    if (before && targetTs - before.ts <= maxGapMs) return before.val;
    if (after && after.ts - targetTs <= maxGapMs) return after.val;
    return null;
  }

  // Abtastung über echte Zeitintervalle (damit 24h & 10 Tage auch bei ruhendem Auto exakt die volle Zeitachse abbilden)
  _sampleTimeline(pts, startTs, endTs, count, labelFn, detailFn, digits = 0) {
    if (!pts || !pts.length) return [];
    const sorted = [...pts].sort((a, b) => a.ts - b.ts);
    const effectiveStart = Math.max(startTs, sorted[0].ts);
    const effectiveEnd = Math.max(effectiveStart, endTs);
    const span = effectiveEnd - effectiveStart;
    const pow = Math.pow(10, Math.max(0, digits));
    const out = [];

    for (let i = 0; i < count; i++) {
      const ratio = count === 1 ? 1 : i / (count - 1);
      const t = Math.round(effectiveStart + ratio * span);
      // Step-Hold (letzter bekannter SoC-Wert bis zum Zeitpunkt t, genau wie in Home Assistant)
      let val = sorted[0].val;
      for (let k = 0; k < sorted.length; k++) {
        if (sorted[k].ts <= t) val = sorted[k].val;
        else break;
      }
      out.push({
        ts: t,
        label: labelFn(t),
        detail: detailFn(t),
        value: Math.round(val * pow) / pow,
      });
    }
    return out;
  }

  _extractChargesFromHistory(socPts, powerPts) {
    const cap = Number(this._config.battery_capacity_kwh) || 77;
    const price = this._getFallbackPricePerKwh();
    const charges = [];
    if (socPts.length < 2) return charges;

    let startIdx = -1;
    let endIdx = -1;

    const finishSession = (i0, i1) => {
      if (i0 < 0 || i1 <= i0) return;
      const p0 = socPts[i0];
      const p1 = socPts[i1];
      const dSoc = p1.val - p0.val;
      if (dSoc < 3) return;

      const kwh = Math.round(((dSoc / 100) * cap) * 10) / 10;
      const durMin = Math.max(2, Math.round((p1.ts - p0.ts) / 60000));
      const socStart = Math.round(p0.val);
      const socEnd = Math.round(p1.val);

      const sessPower = powerPts.filter(
        (p) => p.ts >= p0.ts - 120000 && p.ts <= p1.ts + 120000 && p.val > 0.4
      );

      let curve = [];
      let curveEstimated = false;
      let peakKw = 0;
      let avgKw = kwh / (durMin / 60);

      if (sessPower.length >= 2) {
        const buckets = new Map();
        for (const pp of sessPower) {
          const s = this._interpValue(socPts, pp.ts, 20 * 60 * 1000);
          if (s == null) continue;
          const sRound = Math.max(socStart, Math.min(socEnd, Math.round(s)));
          const arr = buckets.get(sRound) || [];
          arr.push(pp.val);
          buckets.set(sRound, arr);
          if (pp.val > peakKw) peakKw = pp.val;
        }
        curve = Array.from(buckets.entries())
          .sort((a, b) => a[0] - b[0])
          .map(([soc, vals]) => ({
            soc,
            kw: Math.round((vals.reduce((sum, v) => sum + v, 0) / vals.length) * 10) / 10,
          }));

        const meanPower = sessPower.reduce((sum, p) => sum + p.val, 0) / sessPower.length;
        if (Number.isFinite(meanPower) && meanPower > 0.5) avgKw = meanPower;
      } else {
        const segPts = [];
        for (let k = i0 + 1; k <= i1; k++) {
          const a = socPts[k - 1];
          const b = socPts[k];
          const dtH = (b.ts - a.ts) / 3600000;
          if (b.val > a.val && dtH >= 1 / 60) {
            const kw = Math.min(280, (((b.val - a.val) / 100) * cap) / dtH);
            if (kw > 0.8) {
              segPts.push({ soc: Math.round((a.val + b.val) / 2), kw: Math.round(kw * 10) / 10 });
              if (kw > peakKw) peakKw = kw;
            }
          }
        }
        if (segPts.length >= 3) {
          curve = segPts;
          curveEstimated = true;
        }
      }

      if (curve.length > 16) {
        const step = (curve.length - 1) / 15;
        curve = Array.from({ length: 16 }, (_, idx) => curve[Math.round(idx * step)]);
      }

      const type = peakKw >= 24 || avgKw >= 22 ? "DC" : "AC";
      if (peakKw <= 0) peakKw = type === "DC" ? avgKw * 1.25 : avgKw;
      peakKw = Math.max(peakKw, avgKw);

      if (curve.length < 2) {
        curve = buildSyntheticCurve(socStart, socEnd, avgKw, peakKw, type);
        curveEstimated = true;
      }

      const startDt = new Date(p0.ts);
      charges.push({
        date: toIsoDate(startDt),
        time: toHHMM(startDt),
        ts: p0.ts,
        endTs: p1.ts,
        kwh,
        cost: Math.round(kwh * price * 100) / 100,
        type,
        location: type === "DC" ? "DC Schnellladung" : "AC Ladevorgang",
        duration: durMin,
        socStart,
        socEnd,
        peakKw: Math.round(peakKw * 10) / 10,
        avgKw: Math.round(avgKw * 10) / 10,
        curve,
        curveEstimated,
      });
    };

    for (let i = 1; i < socPts.length; i++) {
      const prev = socPts[i - 1];
      const cur = socPts[i];
      const dtMin = (cur.ts - prev.ts) / 60000;

      if (cur.val > prev.val) {
        if (startIdx === -1) {
          startIdx = i - 1;
          endIdx = i;
        } else if (dtMin <= 35) {
          endIdx = i;
        } else {
          finishSession(startIdx, endIdx);
          startIdx = i - 1;
          endIdx = i;
        }
      } else if (startIdx !== -1) {
        if (cur.val < socPts[endIdx].val - 1 || dtMin > 35) {
          finishSession(startIdx, endIdx);
          startIdx = -1;
          endIdx = -1;
        }
      }
    }
    if (startIdx !== -1) finishSession(startIdx, endIdx);

    return charges.sort((a, b) => (b.ts || 0) - (a.ts || 0));
  }


  _buildSubSocSeries(odoPts, socPts, fallbackConsKwh100 = 17.5) {
    const cap = Number(this._config.battery_capacity_kwh) || 77;
    const baseCons = Math.max(6, Math.min(50, fallbackConsKwh100 || 17.5));
    const basePctPerKm = ((baseCons / 100) / cap) * 100;

    const events = [];
    for (const p of socPts || []) {
      if (Number.isFinite(p.ts) && Number.isFinite(p.val)) {
        events.push({ kind: "soc", ts: p.ts, val: p.val });
      }
    }
    for (const p of odoPts || []) {
      if (Number.isFinite(p.ts) && Number.isFinite(p.val)) {
        events.push({ kind: "km", ts: p.ts, val: p.val });
      }
    }
    events.sort((a, b) => a.ts - b.ts || (a.kind === "soc" ? -1 : 1));

    let est = null;
    let lastIntSoc = null;
    let lastSocTs = -1;
    let lastKm = null;
    let lastKmTs = null;
    const series = [];

    for (const ev of events) {
      if (ev.kind === "soc") {
        const v = ev.val;
        if (est === null) {
          est = v + 0.5;
        } else if (lastIntSoc !== null && v > lastIntSoc + 1.5) {
          // Ladevorgang erkannt -> auf neuen SoC anheben
          est = v + 0.5;
        } else {
          // Unveränderter Ganzzahl-SoC (z. B. im Stand): NIEMALS künstlich nach oben ziehen!
          if (est > v + 0.98) est = v + 0.95;
          else if (est < v) est = v;
        }
        lastIntSoc = v;
        lastSocTs = ev.ts;
        series.push({ ts: ev.ts, val: Math.round(est * 1000) / 1000, realSoc: v });
      } else {
        const kmV = ev.val;
        if (lastKm !== null && kmV > lastKm && est !== null) {
          const dkm = kmV - lastKm;
          const totalDt = Math.max(1, ev.ts - lastKmTs);
          // Nur die Strecke abziehen, die NACH dem letzten SoC-Update gefahren wurde (kein Doppelabzug!)
          let effFrac = 1.0;
          if (lastSocTs > lastKmTs) {
            if (totalDt <= 45 * 60000) {
              effFrac = Math.max(0, Math.min(1, (ev.ts - lastSocTs) / totalDt));
            } else if (ev.ts - lastSocTs <= 15 * 60000) {
              const estDriveMs = Math.max(2 * 60000, dkm * 1.15 * 60000);
              effFrac = Math.max(0, Math.min(1, (ev.ts - lastSocTs) / estDriveMs));
            }
          }
          const effDkm = dkm * effFrac;
          const dtH = totalDt / 3600000;
          const speed = dtH > 0.002 && dtH < 2.0 ? dkm / dtH : 50;
          let factor = 1.0;
          if (speed > 105) factor = 1.18;
          else if (speed > 85) factor = 1.08;
          else if (speed < 22) factor = 1.1;

          est = Math.max(0, est - effDkm * basePctPerKm * factor);
          series.push({ ts: ev.ts, val: Math.round(est * 1000) / 1000, km: kmV });
        }
        lastKm = kmV;
        lastKmTs = ev.ts;
      }
    }
    return series;
  }

  _computeSubSocAtTs(odoPts, socPts, targetTs, fallbackConsKwh100 = 17.5, mode = "end", prebuiltSeries = null) {
    if (this._config.sub_soc_estimation === false) {
      // Auch im Ganzzahl-Modus den echten letzten Park-SoC vor targetTs mitnehmen (kein 6h-Abbruch)
      const sorted = [...(socPts || [])].sort((a, b) => a.ts - b.ts);
      const limit = mode === "before" ? targetTs : targetTs + 120000;
      let best = null;
      for (const p of sorted) {
        if (p.ts <= limit) best = p.val;
        else break;
      }
      return best;
    }
    const series = prebuiltSeries || this._buildSubSocSeries(odoPts, socPts, fallbackConsKwh100);
    if (!series.length) return null;
    const limit = mode === "before" ? targetTs : targetTs + 120000;
    let best = null;
    for (const p of series) {
      if (p.ts <= limit) best = p.val;
      else break;
    }
    return best !== null ? Math.round(best * 100) / 100 : null;
  }

  _speedConsFactor(vRaw) {
    const v = Math.max(10, Math.min(180, Number(vRaw) || 50));
    if (v < 30) return 1.04 + (30 - v) * 0.004;
    if (v <= 75) return 0.92 + Math.abs(v - 60) * 0.002;
    if (v <= 100) return 0.95 + (v - 75) * 0.0048;
    return 1.07 + (v - 100) * 0.0075;
  }

  _buildTripProfile(odoPts, socPts, startTs, endTs, totalKm, fallbackConsKwh100 = 17.5, prebuiltSeries = null, kmStartOverride = null, socStartOverride = null) {
    const cap = Number(this._config.battery_capacity_kwh) || 77;
    const series = prebuiltSeries || this._buildSubSocSeries(odoPts, socPts, fallbackConsKwh100);
    const allOdo = Array.isArray(odoPts) ? odoPts : [];
    if (!allOdo.length) return [];

    // Echten Start-Kilometerstand vor Fahrtbeginn suchen (verhindert abgeschnittene Graphen bei spätem ersten Odo-Poll)
    let prePt = null;
    for (const p of allOdo) {
      if (p.ts <= startTs + 15000) prePt = p;
      else break;
    }
    const winOdo = allOdo.filter((p) => p.ts >= startTs - 60000 && p.ts <= endTs + 180000);
    if (!winOdo.length && !prePt) return [];

    let kmStart;
    if (kmStartOverride != null) kmStart = kmStartOverride;
    else if (prePt) kmStart = prePt.val;
    else if (winOdo.length && totalKm > 0 && winOdo[winOdo.length - 1].val - winOdo[0].val < totalKm * 0.9) {
      kmStart = Math.max(0, winOdo[winOdo.length - 1].val - totalKm);
    } else {
      kmStart = winOdo[0].val;
    }

    const socStart =
      socStartOverride != null
        ? socStartOverride
        : this._computeSubSocAtTs(odoPts, socPts, startTs, fallbackConsKwh100, "before", series);
    if (socStart == null) return [];
    const socEndRaw = this._computeSubSocAtTs(odoPts, socPts, endTs, fallbackConsKwh100, "end", series);
    const socEnd = socEndRaw != null ? Math.min(socStart, socEndRaw) : socStart;

    const maxAllowedKm = totalKm > 0 ? kmStart + totalKm + 0.25 : Infinity;
    const rawNodes = [{ ts: startTs, km: kmStart, soc: socStart }];
    for (const p of winOdo) {
      if (p.ts < startTs) continue;
      if (p.val <= rawNodes[rawNodes.length - 1].km + 0.05 || p.val > maxAllowedKm) continue;
      const sAtP = this._computeSubSocAtTs(odoPts, socPts, p.ts, fallbackConsKwh100, "end", series);
      rawNodes.push({
        ts: Math.max(rawNodes[rawNodes.length - 1].ts + 10000, p.ts),
        km: p.val,
        soc: sAtP != null ? sAtP : rawNodes[rawNodes.length - 1].soc,
      });
    }

    const spanKm = Math.max(totalKm || 0, rawNodes[rawNodes.length - 1].km - kmStart);
    if (spanKm < 0.5) return [];
    const targetEndKm = kmStart + spanKm;
    if (rawNodes[rawNodes.length - 1].km < targetEndKm - 0.15) {
      rawNodes.push({
        ts: Math.max(endTs, rawNodes[rawNodes.length - 1].ts + 30000),
        km: targetEndKm,
        soc: socEnd,
      });
    } else {
      rawNodes[rawNodes.length - 1].km = targetEndKm;
      rawNodes[rawNodes.length - 1].soc = socEnd;
      if (endTs > rawNodes[rawNodes.length - 1].ts) rawNodes[rawNodes.length - 1].ts = endTs;
    }
    if (rawNodes.length < 3) return [];

    // Winzige Mikro-Segmente zusammenfassen (verhindert Sprünge durch 1-%-Quantisierung)
    const minSegKm = Math.max(0.8, spanKm / 14);
    let nodes = [rawNodes[0]];
    for (let i = 1; i < rawNodes.length - 1; i++) {
      const cand = rawNodes[i];
      if (cand.km - nodes[nodes.length - 1].km >= minSegKm && cand.ts - nodes[nodes.length - 1].ts >= 45000) {
        if (targetEndKm - cand.km >= minSegKm * 0.55) nodes.push(cand);
      }
    }
    nodes.push(rawNodes[rawNodes.length - 1]);
    if (nodes.length < 3) {
      const midN = rawNodes[Math.floor(rawNodes.length / 2)];
      if (midN.km > rawNodes[0].km + 0.15 && midN.km < rawNodes[rawNodes.length - 1].km - 0.15) {
        nodes = [rawNodes[0], midN, rawNodes[rawNodes.length - 1]];
      } else {
        return [];
      }
    }

    const durH = Math.max(0.02, (nodes[nodes.length - 1].ts - nodes[0].ts) / 3600000);
    const tripAvgSpd = Math.min(160, Math.max(12, spanKm / durH));
    let effTripCons = Number(fallbackConsKwh100) || 17.5;
    if (socStart > socEnd) {
      const candC = (((socStart - socEnd) / 100) * cap / spanKm) * 100;
      if (candC >= 6 && candC <= 55) effTripCons = candC;
    }
    const hasNativeDec = (socPts || []).some((p) => Math.abs(p.val - Math.round(p.val)) > 0.02);

    const segs = [];
    for (let k = 1; k < nodes.length; k++) {
      const a = nodes[k - 1];
      const b = nodes[k];
      const dkm = b.km - a.km;
      if (dkm <= 0.05) continue;
      const dtH = Math.max(0.01, (b.ts - a.ts) / 3600000);
      const rawSpd = dkm / dtH;
      const minSpd = Math.max(12, tripAvgSpd * (k === nodes.length - 1 ? 0.55 : 0.4));
      const maxSpd = Math.min(180, Math.max(110, tripAvgSpd * 1.85));
      const spd = Math.min(maxSpd, Math.max(minSpd, rawSpd));

      const physPrior = effTripCons * this._speedConsFactor(spd);
      const dsObs = Math.max(0, a.soc - b.soc);
      const obsCons = (((dsObs / 100) * cap) / dkm) * 100;
      const obsClamped = Math.max(Math.max(7, effTripCons * 0.62), Math.min(Math.min(46, Math.max(42, effTripCons * 1.5)), obsCons));
      const alpha = hasNativeDec ? Math.min(0.9, dkm / (dkm + 1.5)) : Math.min(0.6, dkm / (dkm + 10));
      segs.push({
        ts: b.ts,
        dkm,
        kmMark: b.km - kmStart,
        spd,
        cons: (1 - alpha) * physPrior + alpha * obsClamped,
      });
    }
    if (segs.length < 2) return [];

    // Energieerhaltungs-Normierung: streckengewichteter Schnitt == effTripCons
    const totD = segs.reduce((acc, s) => acc + s.dkm, 0);
    const wMean = segs.reduce((acc, s) => acc + s.cons * s.dkm, 0) / Math.max(0.1, totD);
    if (wMean > 0.1) {
      const sc = effTripCons / wMean;
      const cLo = Math.max(6, effTripCons * 0.58);
      const cHi = Math.min(50, Math.max(42, effTripCons * 1.52));
      for (const s of segs) s.cons = Math.max(cLo, Math.min(cHi, s.cons * sc));
    }
    if (segs.length >= 3) {
      const sm = segs.map((s, idx) => {
        const pC = segs[Math.max(0, idx - 1)].cons;
        const nC = segs[Math.min(segs.length - 1, idx + 1)].cons;
        return (pC + s.cons * 2 + nC) / 4;
      });
      segs.forEach((s, idx) => (s.cons = sm[idx]));
      const wMean2 = segs.reduce((acc, s) => acc + s.cons * s.dkm, 0) / Math.max(0.1, totD);
      if (wMean2 > 0.1) {
        const sc2 = effTripCons / wMean2;
        for (const s of segs) s.cons = Math.max(6, Math.min(50, s.cons * sc2));
      }
    }

    const totEnergyW = segs.reduce((acc, s) => acc + s.cons * s.dkm, 0);
    const totDs = Math.max(0, socStart - socEnd);
    let curSoc = socStart;
    const profile = segs.map((s, idx) => {
      if (totEnergyW > 0 && totDs > 0) curSoc -= totDs * ((s.cons * s.dkm) / totEnergyW);
      if (idx === segs.length - 1) curSoc = socEnd;
      const kmM = Math.round((idx === segs.length - 1 ? spanKm : s.kmMark) * 10) / 10;
      return {
        label: this._fmtDist(kmM, kmM >= 10 ? 0 : 1),
        detail: `${toHHMM(s.ts)} · ~${Math.round(this._convDist(s.spd))} ${this._speedUnit()}`,
        ts: s.ts,
        kmMark: kmM,
        socSub: Math.round(curSoc * 10) / 10,
        speedKmh: Math.round(s.spd),
        consKwh100: Math.round(s.cons * 10) / 10,
      };
    });

    profile.unshift({
      label: `0 ${this._distUnit()}`,
      detail: `${toHHMM(startTs)} · Start`,
      ts: startTs,
      kmMark: 0,
      socSub: Math.round(socStart * 10) / 10,
      speedKmh: profile[0].speedKmh,
      consKwh100: profile[0].consKwh100,
    });
    return profile;
  }
};
