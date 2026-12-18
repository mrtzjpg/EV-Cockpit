import { IGNITION_OFF_STATES, IGNITION_ON_STATES, KM_PER_MILE } from "../constants.js";
import { fmtNum, parseHistoryTs, toDDMM, toHHMM, toIsoDate } from "../helpers/format.js";

export const HistoryTripsMixin = (Base) => class extends Base {

  _parseIgnitionSessions(ignPts, odoPts = []) {
    if (!Array.isArray(ignPts) || !ignPts.length) return [];
    const sorted = [...ignPts].sort((a, b) => a.ts - b.ts);
    const sessions = [];
    let curOn = null;

    for (const p of sorted) {
      const s = String(p.state ?? "").trim().toLowerCase();
      if (!s || s === "unknown" || s === "unavailable" || s === "none") continue;

      if (IGNITION_ON_STATES.has(s)) {
        if (curOn === null) {
          // Kurze Aus-Wackler (< 20 Sek.) wieder mit vorheriger Sitzung verschmelzen
          if (sessions.length && p.ts - sessions[sessions.length - 1].tOff < 20000) {
            curOn = sessions.pop().tOn;
          } else {
            curOn = p.ts;
          }
        }
      } else if (IGNITION_OFF_STATES.has(s)) {
        if (curOn !== null) {
          if (p.ts > curOn) {
            sessions.push({ tOn: curOn, tOff: p.ts });
          }
          curOn = null;
        }
      }
    }

    // Falls ein Off-Event verpasst wurde (Zündung bleibt > 45 Min ohne Kilometerbewegung offen)
    if (curOn !== null) {
      const movedAfter = (odoPts || []).filter((op) => op.ts >= curOn);
      const lastMoveTs = movedAfter.length ? movedAfter[movedAfter.length - 1].ts : curOn;
      if (Date.now() - lastMoveTs > 45 * 60000 && lastMoveTs > curOn) {
        sessions.push({ tOn: curOn, tOff: lastMoveTs + 60000 });
      }
    }

    return sessions;
  }

  _extractTripsFromHistory(odoPts, socPts, locPts = [], ignPts = []) {
    const cap = Number(this._config.battery_capacity_kwh) || 77;
    const trips = [];
    if (!odoPts || odoPts.length < 2) return trips;

    const rawTrips = [];
    const buildTrack = (startLoc, endLoc, tStart, tEnd) => {
      const track = [];
      const pushUnique = (lat, lon) => {
        if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
        const prev = track[track.length - 1];
        if (!prev || Math.abs(prev[0] - lat) > 0.0001 || Math.abs(prev[1] - lon) > 0.0001) {
          track.push([lat, lon]);
        }
      };
      if (startLoc) pushUnique(startLoc.lat, startLoc.lon);
      for (const lp of locPts) {
        if (lp.ts > tStart && lp.ts < tEnd - 30000) pushUnique(lp.lat, lp.lon);
      }
      if (endLoc) pushUnique(endLoc.lat, endLoc.lon);
      return track;
    };

    const collectOdoFallbackRange = (ptsSlice) => {
      if (!ptsSlice || ptsSlice.length < 2) return;
      let baseIdx = 0;
      let curPoints = [];

      const pushSegment = (basePt, pts) => {
        if (!basePt || !pts.length) return;
        const kmStart = basePt.val;
        const kmEnd = pts[pts.length - 1].val;
        const km = Math.round((kmEnd - kmStart) * 10) / 10;
        if (km < 0.8) return;

        const tFirstMove = pts[0].ts;
        const tEnd = pts[pts.length - 1].ts;
        const firstDkm = pts[0].val - kmStart;
        const estLeadMs = Math.min(25 * 60000, Math.max(2 * 60000, firstDkm * 1.15 * 60000));
        const tEstStart = Math.max(basePt.ts, tFirstMove - estLeadMs);
        const durMin = Math.max(2, Math.round((tEnd - tEstStart) / 60000));

        let startLoc = null;
        for (const lp of locPts) {
          if (lp.ts <= tFirstMove - 60000) startLoc = lp;
          else break;
        }
        const endLoc = this._nearestLoc(locPts, tEnd, 10 * 60000);

        rawTrips.push({
          basePt,
          pts: [...pts],
          kmStart,
          km,
          tFirstMove,
          tEstStart,
          tEnd,
          socEndQueryTs: tEnd,
          durMin,
          startLoc,
          endLoc,
          track: buildTrack(startLoc, endLoc, tEstStart, tEnd),
          fromIgnition: false,
        });
      };

      for (let i = 1; i < ptsSlice.length; i++) {
        const p = ptsSlice[i];
        const prev = ptsSlice[i - 1];
        if (p.val <= prev.val) {
          if (!curPoints.length) baseIdx = i;
          continue;
        }
        curPoints.push(p);
        let nextMoving = null;
        for (let j = i + 1; j < ptsSlice.length; j++) {
          if (ptsSlice[j].val > p.val) {
            nextMoving = ptsSlice[j];
            break;
          }
        }
        const nextGapMin = nextMoving ? (nextMoving.ts - p.ts) / 60000 : 9999;
        if (nextGapMin > 20) {
          pushSegment(ptsSlice[baseIdx], curPoints);
          baseIdx = i;
          curPoints = [];
        }
      }
      if (curPoints.length) pushSegment(ptsSlice[baseIdx], curPoints);
    };

    // 1. Primär: Fahrten exakt anhand von Zündung On -> Off trennen (falls Zündungs-Historie vorliegt)
    const ignSessions = this._parseIgnitionSessions(ignPts, odoPts);
    if (ignSessions.length > 0) {
      const ignCoverageStart = ignPts.reduce((mn, p) => Math.min(mn, p.ts), Infinity);

      // Ältere Kilometerdaten vor Beginn der Zündungs-Aufzeichnung per Fallback mitnehmen
      const preIgnOdo = odoPts.filter((p) => p.ts < ignCoverageStart - 5 * 60000);
      if (preIgnOdo.length >= 2) {
        collectOdoFallbackRange(preIgnOdo);
      }

      for (let idx = 0; idx < ignSessions.length; idx++) {
        const sess = ignSessions[idx];
        const tOn = sess.tOn;
        const tOff = sess.tOff;
        const nextOnTs = idx + 1 < ignSessions.length ? ignSessions[idx + 1].tOn : Infinity;

        // 3-Minuten-Toleranz nach Zündung Aus für verspätetes Abschluss-Paket (nie in nächste Fahrt hinein)
        const endLimit = Math.min(tOff + 180000, nextOnTs - 10000);

        // Park-Kilometerstand exakt vor/bei Zündung Ein
        let basePt = null;
        for (const op of odoPts) {
          if (op.ts <= tOn + 15000) basePt = op;
          else break;
        }
        if (!basePt) {
          basePt = odoPts.find((op) => op.ts >= tOn && op.ts <= endLimit) || null;
        }
        if (!basePt) continue;

        const movePts = odoPts.filter(
          (op) => op.ts > basePt.ts && op.ts <= endLimit && op.val > basePt.val
        );
        if (!movePts.length) continue;

        const kmStart = basePt.val;
        const kmEnd = movePts[movePts.length - 1].val;
        const km = Math.round((kmEnd - kmStart) * 10) / 10;
        if (km < 0.8) continue;

        const durMin = Math.max(1, Math.round((tOff - tOn) / 60000));

        // Start-GPS = letzter geparkter GPS-Punkt bis kurz nach Zündung Ein
        let startLoc = null;
        for (const lp of locPts) {
          if (lp.ts <= tOn + 45000) startLoc = lp;
          else break;
        }

        // Ziel-GPS = nächster GPS-Punkt rund um Zündung Aus (bis zum Abschluss-Fenster)
        let endLoc = null;
        let bestEndDiff = Infinity;
        for (const lp of locPts) {
          if (lp.ts < tOff - 120000 || lp.ts > Math.min(tOff + 240000, nextOnTs - 5000)) continue;
          const diff = Math.abs(lp.ts - tOff);
          if (diff < bestEndDiff) {
            bestEndDiff = diff;
            endLoc = lp;
          }
        }
        if (!endLoc) {
          endLoc = this._nearestLoc(locPts, tOff, 10 * 60000);
        }

        const socEndQueryTs = Math.min(Math.max(tOff, movePts[movePts.length - 1].ts), endLimit);

        rawTrips.push({
          basePt,
          pts: movePts,
          kmStart,
          km,
          tFirstMove: movePts[0].ts,
          tEstStart: tOn,
          tEnd: tOff,
          socEndQueryTs,
          durMin,
          startLoc,
          endLoc,
          track: buildTrack(startLoc, endLoc, tOn, socEndQueryTs),
          fromIgnition: true,
        });
      }
    } else {
      // Fallback: kein Zündungssensor konfiguriert/verfügbar -> 20-Min-Kilometerpause
      collectOdoFallbackRange(odoPts);
    }

    // 2. Basis-Verbrauch aus allen längeren Fahrten mit echtem SoC-Abfall ableiten
    const configCons = this._getNumber(this._config.consumption_entity, null);
    let learnedCons = configCons || 17.5;
    const reliable = [];
    const prelimSeries = this._buildSubSocSeries(odoPts, socPts, learnedCons);

    for (const rt of rawTrips) {
      if (rt.km < 5) continue;
      const socQueryTs = rt.fromIgnition
        ? rt.tEstStart
        : rt.tFirstMove - rt.basePt.ts > 30 * 60000
        ? Math.min(rt.tEstStart, rt.tFirstMove - 600000)
        : rt.tEstStart;
      const s0 = this._computeSubSocAtTs(odoPts, socPts, socQueryTs, learnedCons, "before", prelimSeries);
      const s1 = this._computeSubSocAtTs(odoPts, socPts, rt.socEndQueryTs || rt.tEnd, learnedCons, "end", prelimSeries);
      if (s0 != null && s1 != null && s0 > s1 + 1.2) {
        const cVal = ((((s0 - s1) / 100) * cap) / rt.km) * 100;
        if (cVal >= 8 && cVal <= 42) reliable.push(cVal);
      }
    }
    if (reliable.length && !configCons) {
      learnedCons = reliable.reduce((a, b) => a + b, 0) / reliable.length;
    }

    // 3. Kontinuierliche Sub-Prozent-SoC-Reihe mit gelerntem Verbrauch erzeugen
    const subSeries = this._buildSubSocSeries(odoPts, socPts, learnedCons);

    for (const rt of rawTrips) {
      const socQueryTs = rt.fromIgnition
        ? rt.tEstStart
        : rt.tFirstMove - rt.basePt.ts > 30 * 60000
        ? Math.min(rt.tEstStart, rt.tFirstMove - 600000)
        : rt.tEstStart;
      const socStart = this._computeSubSocAtTs(odoPts, socPts, socQueryTs, learnedCons, "before", subSeries);
      const socEnd = this._computeSubSocAtTs(odoPts, socPts, rt.socEndQueryTs || rt.tEnd, learnedCons, "end", subSeries);

      let kwh = 0;
      let consumption = 0;
      if (socStart != null && socEnd != null && socStart > socEnd) {
        kwh = Math.round(((socStart - socEnd) / 100) * cap * 100) / 100;
        const rawCons = (kwh / rt.km) * 100;
        if (rawCons >= 6 && rawCons <= 50) {
          consumption = Math.round(rawCons * 10) / 10;
        }
      }
      if (consumption === 0 && this._config.sub_soc_estimation !== false) {
        consumption = Math.round(learnedCons * 10) / 10;
        kwh = Math.round(((rt.km * consumption) / 100) * 100) / 100;
      }

      const profile = this._buildTripProfile(
        odoPts,
        socPts,
        rt.tEstStart,
        rt.socEndQueryTs || rt.tEnd,
        rt.km,
        consumption || learnedCons,
        subSeries,
        rt.kmStart,
        socStart
      );

      const startDt = new Date(rt.tEstStart);
      const trip = {
        date: toIsoDate(startDt),
        time: toHHMM(startDt),
        ts: rt.tEstStart,
        km: rt.km,
        kwh,
        consumption,
        duration: rt.durMin,
        socStart: socStart != null ? Math.round(socStart * 10) / 10 : null,
        socEnd: socEnd != null ? Math.round(socEnd * 10) / 10 : null,
        profile,
        from: "",
        to: `Fahrt (${fmtNum(rt.km, 1)} km)`,
        track: rt.track,
        _startLoc: rt.startLoc,
        _endLoc: rt.endLoc,
      };

      this._applyTripLocationNames(trip);
      trips.push(trip);
    }

    return trips.sort((a, b) => (b.ts || 0) - (a.ts || 0));
  }

  async _fetchHistorySeries(entityIds, startIso, endIso) {
    const seriesById = new Map();
    if (!entityIds.length) return seriesById;

    const parseRecord = (item) => {
      const rawState = item?.state ?? item?.s;
      const val = parseFloat(rawState);
      if (!Number.isFinite(val)) return null;
      const ts = parseHistoryTs(item);
      if (!Number.isFinite(ts)) return null;
      return { ts, val };
    };

    // Versuch 1: Klassische HA REST History API (ohne minimal_response, damit Startzustand + Timestamps vollständig sind)
    let restOk = false;
    if (typeof this._hass.callApi === "function") {
      try {
        const url = `history/period/${encodeURIComponent(startIso)}?end_time=${encodeURIComponent(
          endIso
        )}&filter_entity_id=${encodeURIComponent(entityIds.join(","))}&no_attributes`;
        const res = await this._hass.callApi("GET", url);
        if (Array.isArray(res)) {
          for (const arr of res) {
            if (!Array.isArray(arr) || !arr.length) continue;
            const eid = arr[0]?.entity_id;
            if (!eid) continue;
            const pts = [];
            for (const item of arr) {
              const parsed = parseRecord(item);
              if (parsed) pts.push(parsed);
            }
            if (pts.length) {
              pts.sort((a, b) => a.ts - b.ts);
              seriesById.set(eid, pts);
              restOk = true;
            }
          }
        }
      } catch {}
    }

    // Versuch 2: Fallback über HA WebSocket `recorder/history_during_period` (falls REST-Endpunkt deaktiviert/geblockt ist)
    if (!restOk && typeof this._hass.callWS === "function") {
      try {
        const wsRes = await this._hass.callWS({
          type: "recorder/history_during_period",
          start_time: startIso,
          end_time: endIso,
          entity_ids: entityIds,
          minimal_response: false,
          no_attributes: true,
          significant_changes_only: false,
        });
        if (wsRes && typeof wsRes === "object") {
          for (const [eid, arr] of Object.entries(wsRes)) {
            if (!Array.isArray(arr)) continue;
            const pts = [];
            for (const item of arr) {
              const parsed = parseRecord(item);
              if (parsed) pts.push(parsed);
            }
            if (pts.length) {
              pts.sort((a, b) => a.ts - b.ts);
              seriesById.set(eid, pts);
            }
          }
        }
      } catch {}
    }

    return seriesById;
  }

  async _fetchRawHistorySeries(entityId, startIso, endIso) {
    if (!entityId) return [];
    const parseRaw = (item) => {
      const rawState = item?.state ?? item?.s;
      if (rawState == null) return null;
      const s = String(rawState).trim();
      if (!s) return null;
      const ts = parseHistoryTs(item);
      if (!Number.isFinite(ts)) return null;
      return { ts, state: s };
    };

    const pts = [];
    let restOk = false;
    if (typeof this._hass.callApi === "function") {
      try {
        const url = `history/period/${encodeURIComponent(startIso)}?end_time=${encodeURIComponent(
          endIso
        )}&filter_entity_id=${encodeURIComponent(entityId)}&no_attributes`;
        const res = await this._hass.callApi("GET", url);
        const arr = Array.isArray(res?.[0]) ? res[0] : [];
        for (const item of arr) {
          const parsed = parseRaw(item);
          if (parsed) pts.push(parsed);
        }
        if (pts.length) restOk = true;
      } catch {}
    }

    if (!restOk && typeof this._hass.callWS === "function") {
      try {
        const wsRes = await this._hass.callWS({
          type: "recorder/history_during_period",
          start_time: startIso,
          end_time: endIso,
          entity_ids: [entityId],
          minimal_response: false,
          no_attributes: true,
          significant_changes_only: false,
        });
        const arr = Array.isArray(wsRes?.[entityId]) ? wsRes[entityId] : [];
        for (const item of arr) {
          const parsed = parseRaw(item);
          if (parsed) pts.push(parsed);
        }
      } catch {}
    }

    pts.sort((a, b) => a.ts - b.ts);
    return pts;
  }

  async _loadHaHistory(force = false) {
    if (!this._hass) return;
    if (this._loadingHistory) return;

    this._refreshDiscovery();
    const socId = this._eff("soc_entity");
    const odoId = this._eff("odometer_entity");
    const powerId = this._eff("power_entity");
    const locId = this._eff("location_entity");
    const ignId = this._eff("ignition_entity");
    const subSocId = this._eff("sub_soc_entity");
    const ids = [socId, subSocId, odoId, powerId].filter(Boolean);
    const curKey = [socId, subSocId, odoId, powerId, ignId].join("|");

    if (!ids.length) return;
    if (!force && this._historyEntityKey === curKey && Date.now() - this._historyLoadedAt < 300000) return;

    this._loadingHistory = true;
    try {
      const nowTs = Date.now();
      const start10dTs = nowTs - 10 * 86400 * 1000;
      const start10dIso = new Date(start10dTs).toISOString();
      const endIso = new Date(nowTs).toISOString();

      const [seriesById, locRes, ignPtsRaw] = await Promise.all([
        this._fetchHistorySeries(ids, start10dIso, endIso),
        locId && typeof this._hass.callApi === "function"
          ? this._hass
              .callApi(
                "GET",
                `history/period/${encodeURIComponent(start10dIso)}?end_time=${encodeURIComponent(
                  endIso
                )}&filter_entity_id=${encodeURIComponent(locId)}`
              )
              .catch(() => [])
          : Promise.resolve([]),
        ignId ? this._fetchRawHistorySeries(ignId, start10dIso, endIso) : Promise.resolve([]),
      ]);

      const ignPts = [...(ignPtsRaw || [])];
      if (ignId) {
        const ignObj = this._getStateObj(ignId);
        const liveIgnState = String(ignObj?.state ?? "").trim();
        if (liveIgnState && !["unknown", "unavailable", "none"].includes(liveIgnState.toLowerCase())) {
          const ignChangedTs = Date.parse(ignObj?.last_changed || "") || nowTs;
          if (!ignPts.length || ignPts[ignPts.length - 1].ts < ignChangedTs) {
            ignPts.push({ ts: ignChangedTs, state: liveIgnState });
          }
        }
      }
      ignPts.sort((a, b) => a.ts - b.ts);

      const locPts = [];
      const rawLocArr = Array.isArray(locRes?.[0]) ? locRes[0] : [];
      for (const item of rawLocArr) {
        const ts = parseHistoryTs(item);
        if (!Number.isFinite(ts)) continue;
        const lat = parseFloat(item.attributes?.latitude);
        const lon = parseFloat(item.attributes?.longitude);
        locPts.push({
          ts,
          state: item.state,
          lat: Number.isFinite(lat) ? lat : null,
          lon: Number.isFinite(lon) ? lon : null,
        });
      }
      locPts.sort((a, b) => a.ts - b.ts);

      const socPts = [...(seriesById.get(socId) || [])];
      const liveSoc = this._getNumber(socId, null);
      if (liveSoc !== null) {
        const socObj = this._getStateObj(socId);
        const lastChangedTs = Date.parse(socObj?.last_changed || "") || nowTs;
        if (!socPts.length || socPts[socPts.length - 1].ts < lastChangedTs) {
          socPts.push({ ts: lastChangedTs, val: liveSoc });
        }
        socPts.push({ ts: nowTs, val: liveSoc });
      }
      socPts.sort((a, b) => a.ts - b.ts);

      const odoRawUnit = String(this._getStateObj(odoId)?.attributes?.unit_of_measurement || "").trim().toLowerCase();
      const odoFactor = odoRawUnit === "mi" || odoRawUnit === "mile" || odoRawUnit === "miles" ? KM_PER_MILE : 1;
      const odoPts = [...(seriesById.get(odoId) || [])]
        .filter((p) => p.val > 0)
        .map((p) => ({ ts: p.ts, val: p.val * odoFactor }));
      const liveOdo = this._getOdoKm();
      if (liveOdo !== null && liveOdo > 0) {
        odoPts.push({ ts: nowTs, val: liveOdo });
      }
      odoPts.sort((a, b) => a.ts - b.ts);

      const powerUnit = String(this._getStateObj(powerId)?.attributes?.unit_of_measurement || "").trim().toLowerCase();
      const powerFactor = powerUnit === "w" || powerUnit === "watt" ? 0.001 : 1;
      const powerPts = (seriesById.get(powerId) || []).map((p) => ({ ts: p.ts, val: p.val * powerFactor }));

      // 1A. 24h & 10-Tage SoC-Verlauf (bevorzugt Sub-SoC mit Nachkommastelle, falls aktiv)
      const cutoff24 = nowTs - 24 * 3600 * 1000;
      const useSubSocHist = this._config.sub_soc_estimation !== false;
      let socTimelineSrc = socPts;
      if (useSubSocHist && socPts.length >= 2) {
        const subSocHistPts = subSocId ? [...(seriesById.get(subSocId) || [])] : [];
        const hasSubSpan =
          subSocHistPts.length >= 2 &&
          subSocHistPts[0].ts <= cutoff24 + 2 * 3600 * 1000;
        if (hasSubSpan) {
          const liveSubNow = this._getNumber(subSocId, null);
          if (liveSubNow !== null) {
            subSocHistPts.push({ ts: nowTs, val: liveSubNow });
          }
          subSocHistPts.sort((a, b) => a.ts - b.ts);
          socTimelineSrc = subSocHistPts;
        } else if (odoPts.length >= 2) {
          const avgConsHist = this._computeStatsSummary().avgCons || 17.5;
          const builtSub = this._buildSubSocSeries(odoPts, socPts, avgConsHist);
          if (builtSub.length >= 2) {
            const liveBackendSub = this._getLiveDisplaySoc(false);
            if (liveBackendSub !== null) {
              builtSub.push({ ts: nowTs, val: liveBackendSub });
            }
            socTimelineSrc = builtSub;
          }
        }
      }
      const socSampleDigits = useSubSocHist ? 1 : 0;
      if (socTimelineSrc.length >= 2) {
        this._socHistory24h = this._sampleTimeline(
          socTimelineSrc,
          cutoff24,
          nowTs,
          13,
          (t) => toHHMM(t),
          (t) => this._t("time_oclock", { t: toHHMM(t) }),
          socSampleDigits
        );
        // 1B. 10-Tage SoC-Verlauf (exakte 10-Tage-Zeitachse bis heute)
        this._socHistory10d = this._sampleTimeline(
          socTimelineSrc,
          start10dTs,
          nowTs,
          15,
          (t) => toDDMM(t),
          (t) => `${toDDMM(t)} · ${toHHMM(t)}`,
          socSampleDigits
        );
      }

      // 2. 7-Tage-Kilometer
      if (odoPts.length >= 2) {
        const byDay = new Map();
        for (const p of odoPts) {
          const key = toIsoDate(p.ts);
          const cur = byDay.get(key) || { min: p.val, max: p.val };
          cur.min = Math.min(cur.min, p.val);
          cur.max = Math.max(cur.max, p.val);
          byDay.set(key, cur);
        }
        const days = [];
        let prevMax = null;
        for (let i = 9; i >= 7; i--) {
          const d = new Date();
          d.setDate(d.getDate() - i);
          const rec = byDay.get(toIsoDate(d));
          if (rec) prevMax = rec.max;
        }
        for (let i = 6; i >= 0; i--) {
          const d = new Date();
          d.setDate(d.getDate() - i);
          const key = toIsoDate(d);
          const weekday = this._daysShort()[(d.getDay() + 6) % 7];
          const rec = byDay.get(key);
          let km = 0;
          if (rec) {
            const base = prevMax !== null ? Math.min(prevMax, rec.min) : rec.min;
            km = Math.max(0, Math.round((rec.max - base) * 10) / 10);
            prevMax = rec.max;
          }
          days.push({ date: key, label: weekday, value: km });
        }
        if (days.some((d) => d.value > 0)) {
          this._odoDaily = days;
        }
      }

      // 3. 10-Tage Ladevorgänge & Fahrten
      this._haOdoPts = odoPts;
      this._haSocPts = socPts;
      this._haPowerPts = powerPts;
      this._haIgnPts = ignPts;
      this._haCharges = this._extractChargesFromHistory(socPts, powerPts);
      this._haTrips = this._extractTripsFromHistory(odoPts, socPts, locPts, ignPts);
      this._historyLoadedAt = Date.now();
      this._historyEntityKey = curKey;
      this._rebuildMergedData();
      this._resolveTripAddressesAsync();
    } catch {} finally {
      this._loadingHistory = false;
      this._updateValues();
      this._renderOpenSheets();
    }
  }
};
