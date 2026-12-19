import { fmtNum } from "../helpers/format.js";

export const TripDetailSheetMixin = (Base) => class extends Base {
  /* ===============================================================
     HÖHENPROFIL (OPEN-METEO) & HÖHENBEREINIGTER VERBRAUCH
     =============================================================== */
  _getVehicleWeightKg() {
    const w = Number(this._integrationEntry?.settings?.vehicle_weight_kg);
    return Number.isFinite(w) && w >= 900 && w <= 4000 ? w : 2100;
  }

  _getDcBaseAvgKw() {
    const localV = Number(this._localDcBaseKw);
    const beV = Number(this._integrationEntry?.settings?.dc_base_avg_kw);
    if (Number.isFinite(beV) && beV >= 20 && beV <= 400) return Math.round(beV * 10) / 10;
    if (Number.isFinite(localV) && localV >= 20 && localV <= 400) return Math.round(localV * 10) / 10;
    return 95;
  }

  async _saveDcBaseAvgKw(rawVal) {
    const val = parseFloat(String(rawVal ?? "").replace(",", "."));
    if (!Number.isFinite(val) || val < 20 || val > 400) return false;
    const clean = Math.round(val * 10) / 10;
    this._localDcBaseKw = clean;
    try {
      localStorage.setItem("ev_hero_dc_base_kw_v1", String(clean));
    } catch {}
    if (this._integrationEntry?.settings) {
      this._integrationEntry.settings.dc_base_avg_kw = clean;
    }
    if (this._hass && typeof this._hass.callWS === "function") {
      try {
        await this._hass.callWS({
          type: "ev_cockpit/set_dc_base_speed",
          entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
          dc_base_avg_kw: clean,
        });
      } catch (err) {
        console.warn("[ev-hero-card] set_dc_base_speed failed:", err);
      }
    }
    this._renderOpenSheets();
    return true;
  }

  _computeElevationMetricsLocal(elevSamples, totalKm, actualCons) {
    if (!Array.isArray(elevSamples) || elevSamples.length < 2) return null;
    const alts = elevSamples.map((p) => Number(p.m));
    let gainM = 0;
    let lossM = 0;
    let refAlt = alts[0];
    const hyst = 2.5;
    for (let i = 1; i < alts.length; i++) {
      const diff = alts[i] - refAlt;
      if (diff >= hyst) {
        gainM += diff;
        refAlt = alts[i];
      } else if (diff <= -hyst) {
        lossM += -diff;
        refAlt = alts[i];
      }
    }
    const tailDiff = alts[alts.length - 1] - refAlt;
    if (tailDiff > 0) gainM += tailDiff;
    else if (tailDiff < 0) lossM += -tailDiff;

    const netM = alts[alts.length - 1] - alts[0];
    const massKg = this._getVehicleWeightKg();
    const eUp = (massKg * 9.81 * gainM) / (3600000 * 0.88);
    const eDown = (massKg * 9.81 * lossM * 0.70) / 3600000;
    const deltaKwh = Math.round((eUp - eDown) * 100) / 100;
    const deltaKwh100 = totalKm >= 0.4 ? Math.round(((deltaKwh / totalKm) * 100) * 10) / 10 : 0;
    const adjCons =
      Number.isFinite(actualCons) && actualCons > 0 && totalKm >= 0.4
        ? Math.round(Math.max(6, Math.min(55, actualCons - deltaKwh100)) * 10) / 10
        : null;

    return {
      elevationProfile: elevSamples.map((p) => ({ km: Math.round(p.km * 100) / 100, m: Math.round(p.m * 10) / 10 })),
      elevGainM: Math.round(gainM),
      elevLossM: Math.round(lossM),
      elevNetM: Math.round(netM),
      elevMinM: Math.round(Math.min(...alts)),
      elevMaxM: Math.round(Math.max(...alts)),
      elevDeltaKwh: deltaKwh,
      elevDeltaKwh100: deltaKwh100,
      elevAdjustedCons: adjCons,
    };
  }

  async _ensureTripElevationLoaded(trip, routedCoords = null, roadSegments = null) {
    if (!trip) return;
    const hasElev = Array.isArray(trip.elevationProfile) && trip.elevationProfile.length >= 2;
    const needRoadSync =
      Array.isArray(roadSegments) &&
      roadSegments.length > 0 &&
      !(Array.isArray(trip.roadSegments) && trip.roadSegments.length > 0);
    if (hasElev && !needRoadSync) return;

    const tid = String(trip.id || trip.ts || "");
    const fetchKey = `${tid || `${trip.date}_${trip.time}_${trip.km}`}_${needRoadSync ? "r" : "e"}`;
    if (this._elevFetchInFlight.has(fetchKey)) return;

    const srcTrack =
      Array.isArray(routedCoords) && routedCoords.length >= 2
        ? routedCoords
        : Array.isArray(trip.track) && trip.track.length >= 2
        ? trip.track
        : null;
    if (!srcTrack && !needRoadSync) return;

    const cacheKey = `${tid || `${trip.date}_${trip.time}_${trip.km}`}_${srcTrack ? srcTrack.length : 0}`;
    const cached = !needRoadSync ? this._elevCache?.[cacheKey] : null;
    if (cached && Array.isArray(cached.elevationProfile) && cached.elevationProfile.length >= 2) {
      Object.assign(trip, cached);
      if (this._selectedTrip === trip) this._renderTripElevation(trip);
      return;
    }

    this._elevFetchInFlight.add(fetchKey);
    try {
      if (tid && this._tripsSource === "integration" && this._hass && typeof this._hass.callWS === "function") {
        const wsPayload = {
          type: "ev_cockpit/fetch_trip_elevation",
          entry_id: String(this._integrationEntry?.entry_id || this._config.entry_id || ""),
          trip_id: tid,
        };
        if (srcTrack) {
          wsPayload.track = srcTrack.length > 60 ? this._downsampleWaypoints(srcTrack, 40, 80) : srcTrack;
        }
        if (needRoadSync) {
          wsPayload.road_segments = roadSegments;
        }
        const res = await this._hass.callWS(wsPayload);
        if (res?.updated && this._integrationEntry) {
          if (res.efficiency) this._integrationEntry.efficiency = res.efficiency;
          if (Array.isArray(res.trips)) {
            this._integrationTrips = res.trips.map((r) => this._normalizeTrip(r)).sort((a, b) => (b.ts || 0) - (a.ts || 0));
            this._rebuildMergedData();
            if (this._selectedTripParent && Number.isInteger(this._selectedLegIndex)) {
              const pid = String(this._selectedTripParent.id || this._selectedTripParent.ts || "");
              const freshP = this._trips.find((x) => String(x.id || x.ts || "") === pid);
              if (freshP && Array.isArray(freshP.legs) && freshP.legs[this._selectedLegIndex]) {
                this._selectedTripParent = freshP;
                this._selectedTrip = freshP.legs[this._selectedLegIndex];
              }
            } else {
              const freshT = this._trips.find((x) => String(x.id || x.ts || "") === tid);
              if (freshT && this._selectedTrip === trip) {
                this._selectedTrip = freshT;
              }
            }
          }
          this._updateValues();
          this._renderOpenSheets();
          return;
        }
      }
    } catch {}
    if (hasElev) {
      this._elevFetchInFlight.delete(fetchKey);
      return;
    }

    // 2. Fallback: Direct Open-Meteo Elevation fetch in browser (also works standalone/demo)
    try {
      const cumM = [0];
      for (let i = 1; i < srcTrack.length; i++) {
        cumM.push(cumM[cumM.length - 1] + this._haversineMeters(srcTrack[i - 1], srcTrack[i]));
      }
      const totalM = cumM[cumM.length - 1];
      if (totalM < 80) return;
      const effKm = Number(trip.km) > 0.2 ? Number(trip.km) : totalM / 1000;
      const nPts = Math.max(8, minVal(36, Math.round(effKm * 1.4) + 4));
      const coords = [];
      let segI = 0;
      for (let k = 0; k < nPts; k++) {
        const frac = k / (nPts - 1);
        const targetM = frac * totalM;
        while (segI < cumM.length - 2 && cumM[segI + 1] < targetM) segI++;
        const segLen = Math.max(0.001, cumM[segI + 1] - cumM[segI]);
        const t = Math.max(0, Math.min(1, (targetM - cumM[segI]) / segLen));
        const la = srcTrack[segI][0] + t * (srcTrack[segI + 1][0] - srcTrack[segI][0]);
        const lo = srcTrack[segI][1] + t * (srcTrack[segI + 1][1] - srcTrack[segI][1]);
        coords.push({ la: Math.round(la * 1e5) / 1e5, lo: Math.round(lo * 1e5) / 1e5, km: frac * effKm });
      }
      const latStr = coords.map((c) => c.la.toFixed(5)).join(",");
      const lonStr = coords.map((c) => c.lo.toFixed(5)).join(",");
      const resp = await fetch(`https://api.open-meteo.com/v1/elevation?latitude=${latStr}&longitude=${lonStr}`);
      if (!resp.ok) return;
      const data = await resp.json();
      const elevs = Array.isArray(data?.elevation) ? data.elevation : [];
      if (elevs.length !== coords.length) return;
      const samples = [];
      for (let i = 0; i < coords.length; i++) {
        const mVal = Number(elevs[i]);
        if (Number.isFinite(mVal) && mVal >= -500 && mVal <= 6000) {
          samples.push({ km: coords[i].km, m: mVal });
        }
      }
      const metrics = this._computeElevationMetricsLocal(samples, effKm, Number(trip.consumption) || null);
      if (metrics) {
        Object.assign(trip, metrics);
        this._elevCache[cacheKey] = metrics;
        this._saveLocalCache("ev_hero_elev_cache_v1", this._elevCache, 100);
        if (this._selectedTrip === trip) this._renderTripElevation(trip);
      }
    } catch {} finally {
      this._elevFetchInFlight.delete(fetchKey);
    }

    function minVal(a, b) {
      return a < b ? a : b;
    }
  }

  _renderTripElevation(t) {
    this._renderTripCombinedChart(t);
  }

  _renderTripCombinedChart(t) {
    const root = this.shadowRoot;
    if (!root || !t) return;
    const profCard = root.getElementById("td-profile-card");
    const chartEl = root.getElementById("td-profile-chart");
    const titleEl = root.getElementById("td-profile-title");
    const spanEl = root.getElementById("td-profile-soc-span");
    const elevWrap = root.getElementById("td-elev-wrap");
    const elevChartEl = root.getElementById("td-elev-chart");
    const statsEl = root.getElementById("td-elev-stats");
    const adjEl = root.getElementById("td-elev-adj");
    if (!profCard || !chartEl) return;

    const dUnit = this._distUnit();
    const sUnit = this._speedUnit();
    const cUnit = this._consumptionUnitLabel();
    const cDigits = this._consumptionDigits();
    const isImp = this._isImperialDist();
    const altUnit = isImp ? "ft" : "m";
    const convAlt = (m) => (isImp ? Math.round(m * 3.28084) : Math.round(m));

    const rawProf = Array.isArray(t.profile) ? t.profile : [];
    const hasCons = rawProf.length >= 2 && this._config.sub_soc_estimation !== false;
    const ep = Array.isArray(t.elevationProfile) ? t.elevationProfile : [];
    const hasElev = ep.length >= 2;

    if (elevChartEl) elevChartEl.innerHTML = "";
    this._syncElevMarker = null;

    if (!hasCons && !hasElev) {
      this._syncConsMarker = null;
      profCard.classList.add("hidden");
      if (elevWrap) elevWrap.classList.add("hidden");
      return;
    }

    profCard.classList.remove("hidden");

    // Title & SoC span
    if (titleEl) {
      titleEl.textContent =
        hasCons && hasElev
          ? `${this._t("trip_profile_title", { u: cUnit })} & ${this._t("elev_profile_title")}`
          : hasCons
          ? this._t("trip_profile_title", { u: cUnit })
          : this._t("elev_profile_title");
    }

    let dispSocStart = t.socStart;
    let dispSocEnd = t.socEnd;
    if (hasCons) {
      const pFirstSoc = rawProf[0]?.socSub;
      const pLastSoc = rawProf[rawProf.length - 1]?.socSub;
      if (Number.isFinite(pFirstSoc) && (dispSocStart == null || (!t.subSocApplied && Math.abs(pFirstSoc - dispSocStart) <= 1.5))) {
        dispSocStart = pFirstSoc;
      }
      if (Number.isFinite(pLastSoc) && (dispSocEnd == null || (!t.subSocApplied && Math.abs(pLastSoc - dispSocEnd) <= 1.5))) {
        dispSocEnd = pLastSoc;
      }
    }
    if (spanEl) {
      spanEl.textContent =
        dispSocStart != null && dispSocEnd != null
          ? this._t("battery_span", { s0: fmtNum(dispSocStart, 1), s1: fmtNum(dispSocEnd, 1) })
          : "";
    }

    // Compact elevation summary footer (no second chart!)
    if (elevWrap) {
      if (hasElev) {
        elevWrap.classList.remove("hidden");
        const gainDisp = convAlt(Number(t.elevGainM) || 0);
        const lossDisp = convAlt(Number(t.elevLossM) || 0);
        const netDisp = convAlt(Number(t.elevNetM) || 0);
        const netSign = netDisp > 0 ? "+" : "";
        if (statsEl) {
          statsEl.innerHTML = `${this._ico("mdi:arrow-top-right", "tone-accent")}+${fmtNum(gainDisp, 0)} ${altUnit} · ${this._ico("mdi:arrow-bottom-right", "tone-climate")}−${fmtNum(lossDisp, 0)} ${altUnit} (Δ ${netSign}${fmtNum(netDisp, 0)} ${altUnit})`;
        }
        if (adjEl) {
          const delta100 = Number(t.elevDeltaKwh100);
          const adjCons = Number(t.elevAdjustedCons);
          if (Number.isFinite(adjCons) && adjCons > 0 && Number.isFinite(delta100) && Math.abs(delta100) >= 0.2) {
            const sign = delta100 > 0 ? "+" : "−";
            const dValDisp = this._fmtConsumptionVal(Math.abs(delta100));
            const deltaTxt =
              this._effectiveConsumptionUnit() === "mi_kwh"
                ? `${delta100 > 0 ? this._t("uphill_lbl") : this._t("downhill_lbl")}`
                : `${sign}${dValDisp} ${cUnit}`;
            adjEl.textContent = this._t("elev_adjusted_line", {
              adj: `${this._fmtConsumptionVal(adjCons)} ${cUnit}`,
              delta: deltaTxt,
            });
            adjEl.classList.remove("hidden");
          } else {
            adjEl.classList.add("hidden");
          }
        }
      } else {
        elevWrap.classList.add("hidden");
      }
    }

    // Shared X-axis spanning 0 -> totalTripKm
    const totalTripKm = Math.max(
      Number(t.km) || 0,
      hasCons ? Math.max(...rawProf.map((p) => Number(p.kmMark) || 0)) : 0,
      hasElev ? Number(ep[ep.length - 1]?.km) || 0 : 0,
      0.5
    );
    const totalDispDist = Math.round(this._convDist(totalTripKm) * 10) / 10;

    const W = 400;
    const H = 148;
    const padX = 4;
    const topPad = 32;
    const bottomPad = 22;
    const plotW = W - padX * 2;
    const plotH = H - topPad - bottomPad;
    const xOfKm = (km) => padX + (Math.max(0, Math.min(totalTripKm, km)) / totalTripKm) * plotW;

    // 1. Background layer: Elevation silhouette (sky-blue)
    let elevAreaD = "";
    let elevLineD = "";
    let elevCoords = [];
    let elevMinLbl = "";
    let elevMaxLbl = "";
    if (hasElev) {
      const alts = ep.map((p) => Number(p.m));
      const rawMin = Math.min(...alts);
      const rawMax = Math.max(...alts);
      const spanM = Math.max(20, rawMax - rawMin);
      const minA = rawMin - spanM * 0.14;
      const maxA = rawMax + spanM * 0.22;
      const epMaxKm = Math.max(Number(ep[ep.length - 1]?.km) || 0, 0.1);
      const kmScale = totalTripKm / epMaxKm;
      elevCoords = ep.map((p) => {
        const km = Math.max(0, Math.min(totalTripKm, (Number(p.km) || 0) * kmScale));
        return {
          x: xOfKm(km),
          y: topPad + plotH - ((Number(p.m) - minA) / Math.max(1, maxA - minA)) * plotH,
          km,
          m: Number(p.m) || 0,
        };
      });
      elevLineD = `M ${elevCoords[0].x.toFixed(1)} ${elevCoords[0].y.toFixed(1)}`;
      for (let i = 1; i < elevCoords.length; i++) {
        const prev = elevCoords[i - 1];
        const cur = elevCoords[i];
        const midX = ((prev.x + cur.x) / 2).toFixed(1);
        elevLineD += ` Q ${prev.x.toFixed(1)} ${prev.y.toFixed(1)}, ${midX} ${((prev.y + cur.y) / 2).toFixed(1)}`;
      }
      const elLast = elevCoords[elevCoords.length - 1];
      elevLineD += ` L ${elLast.x.toFixed(1)} ${elLast.y.toFixed(1)}`;
      elevAreaD = `${elevLineD} L ${elLast.x.toFixed(1)} ${(topPad + plotH).toFixed(1)} L ${elevCoords[0].x.toFixed(1)} ${(topPad + plotH).toFixed(1)} Z`;
      elevMaxLbl = `${fmtNum(convAlt(rawMax), 0)} ${altUnit}`;
      elevMinLbl = `${fmtNum(convAlt(rawMin), 0)} ${altUnit}`;
    }

    // 2. Foreground layer: Consumption spline (accent)
    let consCoords = [];
    let consSegs = [];
    let consLineD = "";
    let consAreaD = "";
    let minV = 0;
    let maxV = 30;
    let spanV = 30;
    if (hasCons) {
      const pow = Math.pow(10, cDigits);
      const pts = rawProf.map((p, i) => {
        const kmVal =
          Number.isFinite(p.kmMark) && p.kmMark >= 0
            ? p.kmMark
            : Math.round((((i + 1) / rawProf.length) * totalTripKm) * 10) / 10;
        return {
          km: kmVal,
          socSub: Number.isFinite(p.socSub) ? p.socSub : null,
          speedKmh: Number.isFinite(p.speedKmh) ? p.speedKmh : null,
          ts: Number.isFinite(p.ts) ? p.ts : null,
          value: Number.isFinite(this._convConsumption(p.consKwh100))
            ? Math.round(this._convConsumption(p.consKwh100) * pow) / pow
            : 0,
        };
      });
      const maxPKm = pts.length ? pts[pts.length - 1].km : 0;
      if (pts.length >= 2 && maxPKm > 0.2 && maxPKm < totalTripKm - 0.3) {
        const sc = totalTripKm / maxPKm;
        for (const pt of pts) pt.km = Math.round(pt.km * sc * 10) / 10;
        pts[pts.length - 1].km = totalTripKm;
        if (dispSocEnd != null) pts[pts.length - 1].socSub = Math.round(dispSocEnd * 10) / 10;
      }
      if (pts.length >= 2 && pts[0].km > 0.1) {
        pts.unshift({
          km: 0,
          socSub: Number.isFinite(dispSocStart) ? dispSocStart : pts[0].socSub,
          speedKmh: pts[0].speedKmh,
          ts: Number.isFinite(t.ts) && t.ts > 0 ? t.ts : null,
          value: pts[0].value,
        });
      }
      const vals = pts.map((p) => p.value);
      const rawMinV = Math.min(...vals);
      const rawMaxV = Math.max(...vals);
      const rawSpanV = Math.max(3, rawMaxV - rawMinV);
      minV = rawMinV - rawSpanV * 0.14;
      maxV = rawMaxV + rawSpanV * 0.16;
      spanV = Math.max(1, maxV - minV);
      consCoords = pts.map((p) => ({
        ...p,
        x: xOfKm(p.km),
        y: topPad + plotH - ((p.value - minV) / spanV) * plotH,
      }));
      consLineD = `M ${consCoords[0].x.toFixed(1)} ${consCoords[0].y.toFixed(1)}`;
      for (let i = 0; i < consCoords.length - 1; i++) {
        const p0 = consCoords[Math.max(0, i - 1)];
        const p1 = consCoords[i];
        const p2 = consCoords[i + 1];
        const p3 = consCoords[Math.min(consCoords.length - 1, i + 2)];
        const cp1x = Math.min(p2.x, Math.max(p1.x, p1.x + (p2.x - p0.x) / 6));
        const cp1y = Math.min(topPad + plotH, Math.max(topPad, p1.y + (p2.y - p0.y) / 6));
        const cp2x = Math.min(p2.x, Math.max(p1.x, p2.x - (p3.x - p1.x) / 6));
        const cp2y = Math.min(topPad + plotH, Math.max(topPad, p2.y - (p3.y - p1.y) / 6));
        consLineD += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
        consSegs.push({ p1, cp1: { x: cp1x, y: cp1y }, cp2: { x: cp2x, y: cp2y }, p2 });
      }
      consAreaD = `${consLineD} L ${consCoords[consCoords.length - 1].x.toFixed(1)} ${(topPad + plotH).toFixed(1)} L ${consCoords[0].x.toFixed(1)} ${(topPad + plotH).toFixed(1)} Z`;
    }
    const zeroY = hasCons && minV < 0 && maxV > 0 ? topPad + plotH - ((0 - minV) / spanV) * plotH : null;
    const consMaxLbl = hasCons && consCoords.length ? fmtNum(Math.max(...consCoords.map((c) => c.value)), cDigits) : "";
    const consMinLbl = hasCons && consCoords.length ? fmtNum(Math.min(...consCoords.map((c) => c.value)), cDigits) : "";

    const midDisp = Math.round((totalDispDist / 2) * 10) / 10;
    chartEl.innerHTML = `
      <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" style="touch-action:none;user-select:none;-webkit-user-select:none;">
        <defs>
          <linearGradient id="grad-trip-prof-comb" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="${hasElev ? "0.22" : "0.34"}" />
            <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.01" />
          </linearGradient>
          <linearGradient id="grad-elev-comb" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#38bdf8" stop-opacity="${hasCons ? "0.26" : "0.34"}" />
            <stop offset="100%" stop-color="#38bdf8" stop-opacity="0.03" />
          </linearGradient>
        </defs>
        ${
          hasElev
            ? `<path d="${elevAreaD}" fill="url(#grad-elev-comb)" />
               <path d="${elevLineD}" fill="none" stroke="#38bdf8" stroke-width="${hasCons ? "1.6" : "2.4"}" stroke-linecap="round" opacity="${hasCons ? "0.78" : "0.95"}" />
               <text x="${W - padX}" y="${topPad + 8}" text-anchor="end" font-size="8.5" font-weight="700" fill="#38bdf8" opacity="0.88">${elevMaxLbl}</text>
               <text x="${W - padX}" y="${topPad + plotH - 3}" text-anchor="end" font-size="8.5" font-weight="600" fill="#38bdf8" opacity="0.70">${elevMinLbl}</text>`
            : ""
        }
        ${
          zeroY !== null
            ? `<line x1="${padX}" y1="${zeroY.toFixed(1)}" x2="${W - padX}" y2="${zeroY.toFixed(1)}" stroke="var(--ev-muted)" stroke-width="1" stroke-dasharray="3 3" opacity="0.45" />`
            : ""
        }
        ${
          hasCons
            ? `<path d="${consAreaD}" fill="url(#grad-trip-prof-comb)" />
               <path d="${consLineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.6" stroke-linecap="round"
                 style="filter:drop-shadow(0 0 5px color-mix(in srgb, var(--ev-accent) 42%, transparent))" />
               <text x="${padX}" y="${topPad + 8}" text-anchor="start" font-size="8.5" font-weight="700" fill="var(--ev-accent-fg)" opacity="0.88">${consMaxLbl}</text>
               <text x="${padX}" y="${topPad + plotH - 3}" text-anchor="start" font-size="8.5" font-weight="600" fill="var(--ev-accent-fg)" opacity="0.72">${consMinLbl}</text>`
            : ""
        }
        <line class="cb-line" x1="${padX}" y1="24" x2="${padX}" y2="${(topPad + plotH).toFixed(1)}"
          stroke="${hasCons ? "var(--ev-accent)" : "#38bdf8"}" stroke-width="1.3" stroke-dasharray="3 3" opacity="0.65" />
        ${
          hasElev
            ? `<circle class="cb-el-dot" cx="${padX}" cy="${(topPad + plotH).toFixed(1)}" r="4.2" fill="#38bdf8" stroke="var(--ev-tile-bg)" stroke-width="2" />`
            : ""
        }
        ${
          hasCons
            ? `<circle class="cb-co-dot" cx="${padX}" cy="${(topPad + plotH).toFixed(1)}" r="5.2" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.2" />`
            : ""
        }
        <rect class="cb-pill" x="4" y="2" width="120" height="21" rx="10.5" fill="${hasCons ? "var(--ev-accent)" : "#0ea5e9"}" />
        <text class="cb-text" x="64" y="16" text-anchor="middle" font-size="9.6" font-weight="700" fill="${hasCons ? "var(--ev-accent-text)" : "#ffffff"}"></text>
        <text x="${padX}" y="${H - 5}" text-anchor="start" font-size="10" font-weight="600" fill="var(--ev-muted)">0 ${dUnit}</text>
        <text x="${W / 2}" y="${H - 5}" text-anchor="middle" font-size="10" font-weight="600" fill="var(--ev-muted)">${fmtNum(midDisp, midDisp >= 10 ? 0 : 1)} ${dUnit}</text>
        <text x="${W - padX}" y="${H - 5}" text-anchor="end" font-size="10" font-weight="600" fill="var(--ev-muted)">${fmtNum(totalDispDist, totalDispDist >= 10 ? 0 : 1)} ${dUnit}</text>
        <rect class="cb-zone" x="0" y="0" width="${W}" height="${H}" fill="transparent" style="cursor:ew-resize;touch-action:none;" />
      </svg>
    `;

    const svg = chartEl.querySelector("svg");
    const lineEl = svg.querySelector(".cb-line");
    const coDotEl = svg.querySelector(".cb-co-dot");
    const elDotEl = svg.querySelector(".cb-el-dot");
    const pillEl = svg.querySelector(".cb-pill");
    const textEl = svg.querySelector(".cb-text");
    const zoneEl = svg.querySelector(".cb-zone");

    const updateAtRatio = (rawRatio, emit = false) => {
      const r = Math.max(0, Math.min(1, Number(rawRatio) || 0));
      const kmPos = r * totalTripKm;
      const targetX = padX + r * plotW;

      let xDraw = targetX;
      const parts = [`${fmtNum(this._convDist(kmPos), 1)} ${dUnit}`];

      if (hasCons && consSegs.length) {
        const clampedX = Math.max(consCoords[0].x, Math.min(consCoords[consCoords.length - 1].x, targetX));
        let seg = consSegs[consSegs.length - 1];
        for (let i = 0; i < consSegs.length; i++) {
          if (clampedX <= consSegs[i].p2.x || i === consSegs.length - 1) {
            seg = consSegs[i];
            break;
          }
        }
        const bez = this._evalCubicBezierAtX(seg, clampedX);
        xDraw = bez.x;
        const tB = bez.t;
        const a = seg.p1;
        const b = seg.p2;
        const lerp = (v0, v1) => (Number.isFinite(v0) && Number.isFinite(v1) ? v0 + tB * (v1 - v0) : null);
        const spd = lerp(a.speedKmh, b.speedKmh);
        const socS = lerp(a.socSub, b.socSub);
        const curveVal = minV + ((topPad + plotH - bez.y) / plotH) * spanV;

        if (coDotEl) {
          coDotEl.setAttribute("cx", bez.x.toFixed(1));
          coDotEl.setAttribute("cy", bez.y.toFixed(1));
        }
        if (Number.isFinite(spd) && spd > 0) parts.push(`~${Math.round(this._convDist(spd))} ${sUnit}`);
        if (Number.isFinite(socS) && !hasElev) parts.push(`${fmtNum(socS, 1)}%`);
        parts.push(`${fmtNum(curveVal, cDigits)} ${cUnit}`);
      }

      if (hasElev && elevCoords.length >= 2) {
        let idx = 0;
        while (idx < elevCoords.length - 2 && elevCoords[idx + 1].km < kmPos) idx++;
        const a = elevCoords[idx];
        const b = elevCoords[Math.min(elevCoords.length - 1, idx + 1)];
        const f = b.km > a.km ? Math.max(0, Math.min(1, (kmPos - a.km) / (b.km - a.km))) : 0;
        const ex = a.x + f * (b.x - a.x);
        const ey = a.y + f * (b.y - a.y);
        const mVal = a.m + f * (b.m - a.m);
        if (!hasCons) xDraw = ex;
        if (elDotEl) {
          elDotEl.setAttribute("cx", xDraw.toFixed(1));
          elDotEl.setAttribute("cy", ey.toFixed(1));
        }
        parts.push(`${fmtNum(convAlt(mVal), 0)} ${altUnit}`);
      }

      const pillTxt = parts.join(" · ");
      const pw = Math.min(W - 8, Math.max(78, pillTxt.length * 5.7 + 16));
      const px = Math.min(W - pw - 4, Math.max(4, xDraw - pw / 2));

      lineEl.setAttribute("x1", xDraw.toFixed(1));
      lineEl.setAttribute("x2", xDraw.toFixed(1));
      pillEl.setAttribute("x", px.toFixed(1));
      pillEl.setAttribute("width", pw.toFixed(1));
      textEl.setAttribute("x", (px + pw / 2).toFixed(1));
      textEl.textContent = pillTxt;

      if (emit) this._syncTripScrub(r, "cons");
    };

    this._syncConsMarker = (ratio) => updateAtRatio(ratio, false);
    const initR = typeof this._activeTripProfIdx === "number" && this._activeTripProfIdx >= 0 && this._activeTripProfIdx <= 1
      ? this._activeTripProfIdx
      : 1;
    updateAtRatio(initR, false);

    const clientToRatio = (clientX) => {
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return 1;
      const svgX = ((clientX - rect.left) / rect.width) * W;
      return Math.max(0, Math.min(1, (svgX - padX) / plotW));
    };
    let dragging = false;
    zoneEl.addEventListener("pointerdown", (e) => {
      dragging = true;
      try { zoneEl.setPointerCapture(e.pointerId); } catch {}
      updateAtRatio(clientToRatio(e.clientX), true);
    });
    zoneEl.addEventListener("pointermove", (e) => {
      if (!dragging && e.pointerType !== "mouse") return;
      if (dragging || e.buttons === 1) updateAtRatio(clientToRatio(e.clientX), true);
    });
    const stopD = (e) => {
      if (!dragging) return;
      dragging = false;
      try { zoneEl.releasePointerCapture(e.pointerId); } catch {}
    };
    zoneEl.addEventListener("pointerup", stopD);
    zoneEl.addEventListener("pointercancel", stopD);
  }

  _renderTripRoadStrip(t) {
    const root = this.shadowRoot;
    if (!root || !t) return;
    const profCard = root.getElementById("td-profile-card");
    const stripWrap = root.getElementById("td-road-strip-wrap");
    const stripEl = root.getElementById("td-road-strip");
    const kmLineEl = root.getElementById("td-road-km-line");
    if (!stripWrap || !stripEl || !kmLineEl) return;

    const prof = Array.isArray(t.profile) ? t.profile : [];
    const totalTripKm = Math.max(
      Number(t.km) || 0,
      ...prof.map((p) => Number(p.kmMark) || 0),
      0.1
    );
    const tl = this._computeTripRoadTimeline(t, totalTripKm);
    const colorsMap = { urban: "#10b981", rural: "#3b82f6", motorway: "#f59e0b" };
    const cats = [
      { key: "urban", label: this._t("road_urban"), km: tl.urban, color: colorsMap.urban },
      { key: "rural", label: this._t("road_rural"), km: tl.rural, color: colorsMap.rural },
      { key: "motorway", label: this._t("road_motorway"), km: tl.motorway, color: colorsMap.motorway },
    ];

    // Exact same X-axis coordinate system as _renderTripCombinedChart (W=400, padX=6, plotW=388)
    const W = 400;
    const H = 10;
    const padX = 6;
    const plotW = W - padX * 2;
    const segs = tl.segments.length ? tl.segments : [{ cat: "urban", dKm: totalTripKm }];
    const segTotal = Math.max(0.001, segs.reduce((s, x) => s + x.dKm, 0));
    let curX = padX;
    const rects = [];
    for (let i = 0; i < segs.length; i++) {
      const s = segs[i];
      const w = i === segs.length - 1 ? Math.max(0, padX + plotW - curX) : (s.dKm / segTotal) * plotW;
      const col = colorsMap[s.cat] || colorsMap.urban;
      rects.push(`<rect x="${curX.toFixed(2)}" y="1" width="${(w + 0.35).toFixed(2)}" height="8" fill="${col}" />`);
      curX += w;
    }

    stripEl.innerHTML = `
      <svg class="td-road-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
        <defs>
          <clipPath id="td-road-clip">
            <rect x="${padX}" y="1" width="${plotW}" height="8" rx="4" ry="4" />
          </clipPath>
        </defs>
        <rect x="${padX}" y="1" width="${plotW}" height="8" rx="4" ry="4" fill="var(--ev-tile-border)" />
        <g clip-path="url(#td-road-clip)">
          ${rects.join("")}
        </g>
      </svg>
    `;

    kmLineEl.innerHTML = cats
      .map((c) => {
        const kmStr = this._fmtDist(c.km, c.km === 0 ? 0 : 1);
        return `<span class="td-road-km-item"><span class="td-road-dot" style="background:${c.color};"></span>${c.label}: ${kmStr}</span>`;
      })
      .join("");

    stripWrap.classList.remove("hidden");
    if (profCard) profCard.classList.remove("hidden");
  }
};
