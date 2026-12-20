import { escHtml, fmtNum, formatDeDate } from "../helpers/format.js";

export const CommunityShareMixin = (Base) => class extends Base {

  /* ===============================================================
     SHARE-CARDS (PNG/SVG + 500m PRIVACY BLUR), CATALOG EXPORT & FRIENDS
     =============================================================== */
  _escXml(s) {
    return escHtml(s);
  }

  _triggerTextDownload(filename, content, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  _sanitizeSharePlaceName(name, privacyOn, fallback) {
    const clean = String(name || "").trim();
    if (!clean) return fallback;
    if (!privacyOn) return clean.slice(0, 36);
    const firstSeg = clean.split(",")[0].trim();
    const looksHomeOrStreet =
      /^(home|zuhause|domicile|casa)$/i.test(firstSeg) ||
      /\d/.test(firstSeg) ||
      /(str\.|straße|strasse|weg|allee|gasse|platz|ring|street|road|ave|lane|rue|calle|rua)/i.test(firstSeg);
    if (looksHomeOrStreet) {
      const cityMatch = clean.split(",").map((x) => x.trim()).filter((x) => x && !/^\d+$/.test(x));
      if (cityMatch.length >= 2) return cityMatch[cityMatch.length - 1].replace(/^\d{4,5}\s*/, "").slice(0, 28) || fallback;
      return fallback;
    }
    return firstSeg.slice(0, 28);
  }

  _trimRoutePrivacyMeters(rawTrack, trimM = 500) {
    if (!Array.isArray(rawTrack) || rawTrack.length < 2) {
      return { points: [], trimmedStart: false, trimmedEnd: false };
    }
    const cumM = [0];
    for (let i = 1; i < rawTrack.length; i++) {
      cumM.push(cumM[i - 1] + this._haversineMeters(rawTrack[i - 1], rawTrack[i]));
    }
    const totalM = cumM[cumM.length - 1];
    if (!Number.isFinite(totalM) || totalM <= trimM * 2.2) {
      return { points: [], trimmedStart: true, trimmedEnd: true, tooShortForMap: true };
    }
    const kept = [];
    for (let i = 0; i < rawTrack.length; i++) {
      if (cumM[i] >= trimM && cumM[i] <= totalM - trimM) {
        kept.push(rawTrack[i]);
      }
    }
    if (kept.length < 2) {
      return { points: [], trimmedStart: true, trimmedEnd: true, tooShortForMap: true };
    }
    return { points: kept, trimmedStart: true, trimmedEnd: true, tooShortForMap: false };
  }

  _openShareCardPopup(mode = "trip") {
    this._shareMode = mode === "period" ? "period" : "trip";
    const dlg = this.shadowRoot?.getElementById("popup-share-card");
    if (!dlg) return;
    this._renderShareCardPopup();
    this._showSheetModal(dlg);
  }

  _renderShareCardPopup() {
    const root = this.shadowRoot;
    if (!root) return;
    const isTrip = this._shareMode === "trip" && Boolean(this._selectedTrip);
    root.querySelectorAll("#share-aspect-toggle .mini-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.aspect === this._shareAspect);
    });
    root.querySelectorAll("#share-theme-toggle .mini-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.sthe === this._shareTheme);
    });
    if (typeof this._syncSlidePills === "function") {
      this._syncSlidePills(root.getElementById("popup-share-card"));
    }
    const privBtn = root.getElementById("share-privacy-btn");
    if (privBtn) {
      privBtn.classList.toggle("hidden", !isTrip);
      privBtn.classList.toggle("active", this._sharePrivacyBlur);
    }
    const costBtn = root.getElementById("share-cost-btn");
    if (costBtn) {
      costBtn.classList.toggle("hidden", !isTrip);
      costBtn.classList.toggle("active", this._shareShowCost);
    }
    const nativeBtn = root.getElementById("share-native-btn");
    if (nativeBtn) {
      const canNative = typeof navigator !== "undefined" && typeof navigator.share === "function";
      nativeBtn.classList.toggle("hidden", !canNative);
    }
    const svg = isTrip ? this._buildTripShareSvg(this._selectedTrip) : this._buildPeriodShareSvg();
    this._shareLastSvg = svg;
    const host = root.getElementById("share-card-preview");
    if (host) host.innerHTML = svg;
  }

  _shareCardPalette() {
    const dark = this._shareTheme !== "light";
    return dark
      ? {
          bg1: "#0a0f18",
          bg2: "#111a2b",
          card: "#151f31",
          border: "rgba(255,255,255,0.10)",
          text: "#f3f7fc",
          muted: "#95a5bd",
          accent: "#34e887",
          cyan: "#38bdf8",
          amber: "#f59e0b",
          track: "rgba(255,255,255,0.08)",
        }
      : {
          bg1: "#eef3f9",
          bg2: "#ffffff",
          card: "#ffffff",
          border: "rgba(15,23,42,0.10)",
          text: "#0f172a",
          muted: "#5b6b82",
          accent: "#0d9f57",
          cyan: "#0284c7",
          amber: "#d97706",
          track: "rgba(15,23,42,0.08)",
        };
  }

  _shareSvgScoreRing(cx, cy, r, score, pal, label) {
    const hasScore = Number.isFinite(Number(score));
    const sc = hasScore ? Math.max(1, Math.min(100, Math.round(Number(score)))) : null;
    const col = sc !== null ? this._scoreColorHex(sc) : pal.muted;
    const circ = 2 * Math.PI * r;
    const dash = sc !== null ? (circ * sc) / 100 : 0;
    return `
      <circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${pal.track}" stroke-width="14" />
      ${sc !== null ? `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${col}" stroke-width="14" stroke-linecap="round" stroke-dasharray="${dash.toFixed(1)} ${circ.toFixed(1)}" transform="rotate(-90 ${cx} ${cy})" />` : ""}
      <text x="${cx}" y="${cy + 12}" text-anchor="middle" font-size="48" font-weight="800" fill="${pal.text}">${sc !== null ? sc : "–"}</text>
      <text x="${cx}" y="${cy + 36}" text-anchor="middle" font-size="17" font-weight="700" fill="${pal.muted}">${this._escXml(label)}</text>
    `;
  }

  _shareSvgRoadBar(x, y, w, h, ratios, pal, cUnit) {
    const parts = [
      { k: "urban", lbl: this._t("road_urban"), col: "#10b981", pct: Number(ratios.urban?.share || 0), cons: ratios.urban?.cons },
      { k: "rural", lbl: this._t("road_rural"), col: "#3b82f6", pct: Number(ratios.rural?.share || 0), cons: ratios.rural?.cons },
      { k: "motorway", lbl: this._t("road_motorway"), col: "#f59e0b", pct: Number(ratios.motorway?.share || 0), cons: ratios.motorway?.cons },
    ];
    let curX = x;
    const rects = parts
      .map((p) => {
        const segW = Math.max(0, (w * p.pct) / 100);
        const out = segW >= 2 ? `<rect x="${curX.toFixed(1)}" y="${y}" width="${segW.toFixed(1)}" height="${h}" rx="4" fill="${p.col}" />` : "";
        curX += segW;
        return out;
      })
      .join("");
    const colW = w / 3;
    const legends = parts
      .map((p, i) => {
        const lx = x + i * colW;
        const consTxt = p.cons != null ? `${this._fmtConsumptionVal(p.cons)} ${cUnit}` : `${fmtNum(p.pct, 0)} %`;
        return `
          <circle cx="${lx + 8}" cy="${y + h + 28}" r="6" fill="${p.col}" />
          <text x="${lx + 22}" y="${y + h + 33}" font-size="20" font-weight="700" fill="${pal.text}">${this._escXml(p.lbl)} (${fmtNum(p.pct, 0)}%)</text>
          <text x="${lx + 22}" y="${y + h + 58}" font-size="18" font-weight="600" fill="${pal.muted}">${this._escXml(consTxt)}</text>
        `;
      })
      .join("");
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${h / 2}" fill="${pal.track}" />${rects}${legends}`;
  }

  _buildTripShareSvg(trip) {
    const W = 1080;
    const H = this._shareAspect === "1:1" ? 1080 : 1350;
    const pal = this._shareCardPalette();
    const pad = 64;
    const sum = this._computeStatsSummary();
    const dUnit = this._distUnit();
    const cUnit = this._consumptionUnitLabel();
    const sUnit = this._speedUnit();

    const vehName = this._integrationEntry?.title || this._resolveTitle() || "EV Cockpit";
    const privOn = Boolean(this._sharePrivacyBlur);
    const fromName = this._sanitizeSharePlaceName(trip.from, privOn, "Start");
    const toName = this._sanitizeSharePlaceName(trip.to, privOn, this._t("share_dest_fallback"));
    const routeTitle = fromName && toName && fromName !== toName ? `${fromName} → ${toName}` : toName || "Trip";

    const isLongTrip = Array.isArray(trip.legs) && trip.legs.length >= 2;
    const durMin = Number(trip.totalDuration || trip.driveDuration || trip.duration || 0);
    const lang = this._lang();
    const legWord = lang === "de" ? "Etappen" : lang === "fr" ? "étapes" : lang === "es" ? "etapas" : lang === "pt" ? "etapas" : "legs";
    const energyWord = lang === "de" ? "Energie" : lang === "fr" ? "Énergie" : lang === "es" ? "Energía" : lang === "pt" ? "Energia" : "Energy";
    const dateLine = `${formatDeDate(trip.date)}${trip.time ? ` · ${trip.time}` : ""}${durMin > 0 ? ` · ${this._formatDuration(durMin)}` : ""}${isLongTrip ? ` · ${trip.legs.length} ${legWord}` : ""}`;

    const consVal = Number(trip.consumption) > 0 ? Number(trip.consumption) : sum.avgCons;
    const rawSpd = Number(trip.avgSpeedKmh) > 0 ? Number(trip.avgSpeedKmh) : durMin > 0 ? (Number(trip.km) || 0) / (durMin / 60) : 0;
    const estCost = (Number(trip.kwh) > 0 ? Number(trip.kwh) : ((Number(trip.km) || 0) * sum.avgCons) / 100) * sum.avgPrice + (Number(trip.extraCostsTotal) || 0);

    const kpis = [
      { k: this._t("trip_route_lbl"), v: this._fmtDist(trip.km, 1) },
      { k: this._t("tile_consumption"), v: `${this._fmtConsumptionVal(consVal)} ${cUnit}` },
      { k: this._t("trip_avg_speed_lbl"), v: rawSpd >= 1 ? `${fmtNum(this._convDist(rawSpd), 0)} ${sUnit}` : `– ${sUnit}` },
      this._shareShowCost
        ? { k: this._t("trip_cost_lbl"), v: this._fmtMoney(estCost, 2) }
        : { k: energyWord, v: `${fmtNum(Number(trip.kwh) || 0, 1)} kWh` },
    ];
    const kpiW = (W - pad * 2 - 48) / 4;
    const kpiSvg = kpis
      .map((kp, i) => {
        const kx = pad + i * (kpiW + 16);
        const vStr = String(kp.v || "");
        const vFont = vStr.length > 13 ? 21 : vStr.length > 10 ? 25 : 30;
        return `
          <rect x="${kx}" y="356" width="${kpiW}" height="122" rx="22" fill="${pal.card}" stroke="${pal.border}" stroke-width="2" />
          <text x="${kx + 20}" y="396" font-size="18" font-weight="700" fill="${pal.muted}">${this._escXml(kp.k)}</text>
          <text x="${kx + 20}" y="446" font-size="${vFont}" font-weight="800" fill="${pal.text}">${this._escXml(vStr)}</text>
        `;
      })
      .join("");

    // Route polyline SVG (with 500m Haversine privacy trim if enabled)
    const rawTrack = Array.isArray(trip.track) ? trip.track : [];
    const trimRes = privOn ? this._trimRoutePrivacyMeters(rawTrack, 500) : { points: rawTrack, trimmedStart: false, trimmedEnd: false, tooShortForMap: rawTrack.length < 2 };
    const mapH = this._shareAspect === "1:1" ? 310 : 470;
    const mapY = 506;
    const mapW = W - pad * 2;
    let mapContent = "";
    if (trimRes.points.length >= 2) {
      const lats = trimRes.points.map((p) => Number(p[0]));
      const lons = trimRes.points.map((p) => Number(p[1]));
      const minLat = Math.min(...lats);
      const maxLat = Math.max(...lats);
      const minLon = Math.min(...lons);
      const maxLon = Math.max(...lons);
      const midLatRad = ((minLat + maxLat) / 2) * (Math.PI / 180);
      const lonScale = Math.cos(midLatRad) || 1;
      const spanLat = Math.max(0.002, maxLat - minLat);
      const spanLon = Math.max(0.002, (maxLon - minLon) * lonScale);
      const innerW = mapW - 96;
      const innerH = mapH - 96;
      const scale = Math.min(innerW / spanLon, innerH / spanLat);
      const drawW = spanLon * scale;
      const drawH = spanLat * scale;
      const offX = pad + (mapW - drawW) / 2;
      const offY = mapY + (mapH - drawH) / 2;
      const ptsStr = trimRes.points
        .map((p) => {
          const px = offX + ((Number(p[1]) - minLon) * lonScale) * scale;
          const py = offY + (maxLat - Number(p[0])) * scale;
          return `${px.toFixed(1)},${py.toFixed(1)}`;
        })
        .join(" ");
      const firstPt = ptsStr.split(" ")[0].split(",");
      const lastPt = ptsStr.split(" ").pop().split(",");
      mapContent = `
        <polyline points="${ptsStr}" fill="none" stroke="${pal.cyan}" stroke-opacity="0.24" stroke-width="18" stroke-linecap="round" stroke-linejoin="round" />
        <polyline points="${ptsStr}" fill="none" stroke="url(#shareGrad)" stroke-width="8" stroke-linecap="round" stroke-linejoin="round" />
        <circle cx="${firstPt[0]}" cy="${firstPt[1]}" r="12" fill="${pal.accent}" stroke="${pal.card}" stroke-width="4" />
        <circle cx="${lastPt[0]}" cy="${lastPt[1]}" r="12" fill="${pal.cyan}" stroke="${pal.card}" stroke-width="4" />
      `;
    } else {
      mapContent = `<text x="${W / 2}" y="${mapY + mapH / 2 + 8}" text-anchor="middle" font-size="24" font-weight="700" fill="${pal.muted}">${this._escXml(privOn ? this._t("share_privacy_badge") : "Route")}</text>`;
    }

    // Optional compact elevation sparkline overlay at bottom of map card
    let elevSvg = "";
    const ep = Array.isArray(trip.elevationProfile) ? trip.elevationProfile : [];
    if (ep.length >= 2) {
      const ms = ep.map((p) => Number(p.m) || 0);
      const minM = Math.min(...ms);
      const maxM = Math.max(...ms);
      const rng = Math.max(10, maxM - minM);
      const ex0 = pad + 28;
      const ew = mapW - 56;
      const ey0 = mapY + mapH - 64;
      const eh = 44;
      const ePts = ep
        .map((p, i) => {
          const px = ex0 + (i / Math.max(1, ep.length - 1)) * ew;
          const py = ey0 + eh - (((Number(p.m) || 0) - minM) / rng) * eh;
          return `${px.toFixed(1)},${py.toFixed(1)}`;
        })
        .join(" ");
      const areaPts = `${ex0},${ey0 + eh} ${ePts} ${ex0 + ew},${ey0 + eh}`;
      const gainM = Math.round(Number(trip.elevGainM) || 0);
      const lossM = Math.round(Number(trip.elevLossM) || 0);
      elevSvg = `
        <polygon points="${areaPts}" fill="${pal.accent}" fill-opacity="0.14" />
        <polyline points="${ePts}" fill="none" stroke="${pal.accent}" stroke-width="3" stroke-opacity="0.7" />
        <text x="${ex0 + ew}" y="${ey0 - 6}" text-anchor="end" font-size="18" font-weight="700" fill="${pal.muted}">+${gainM} m · −${lossM} m</text>
      `;
    }

    const privBadgeSvg = privOn
      ? `<rect x="${pad + 22}" y="${mapY + 20}" width="246" height="38" rx="19" fill="${pal.bg1}" fill-opacity="0.82" stroke="${pal.accent}" stroke-opacity="0.45" />
         <path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4zm0 10.99h7c-.53 4.12-3.28 7.79-7 8.94V12H5V6.3l7-3.11v8.8z" fill="${pal.accent}" transform="translate(${pad + 36}, ${mapY + 27}) scale(0.95)" />
         <text x="${pad + 66}" y="${mapY + 45}" font-size="17" font-weight="700" fill="${pal.accent}">${this._escXml(this._t("share_privacy_badge"))}</text>`
      : "";

    const rcBd = this._computeTripRoadBreakdown(trip);
    const rcTot = Math.max(0.1, (rcBd.urban || 0) + (rcBd.rural || 0) + (rcBd.motorway || 0));
    const roadBarY = mapY + mapH + 30;
    const roadSvg = this._shareSvgRoadBar(
      pad,
      roadBarY,
      W - pad * 2,
      18,
      {
        urban: { share: ((rcBd.urban || 0) / rcTot) * 100, cons: null },
        rural: { share: ((rcBd.rural || 0) / rcTot) * 100, cons: null },
        motorway: { share: ((rcBd.motorway || 0) / rcTot) * 100, cons: null },
      },
      pal,
      cUnit
    );

    const tripScore = trip.efficiencyScore ?? trip.scoreDetails?.score ?? null;

    const titleDisp = routeTitle.length > 35 ? `${routeTitle.slice(0, 34)}…` : routeTitle;
    const titleFont = titleDisp.length > 26 ? 34 : titleDisp.length > 20 ? 40 : 48;

    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif">
      <defs>
        <linearGradient id="shareBg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="${pal.bg1}" />
          <stop offset="100%" stop-color="${pal.bg2}" />
        </linearGradient>
        <linearGradient id="shareGrad" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stop-color="${pal.accent}" />
          <stop offset="100%" stop-color="${pal.cyan}" />
        </linearGradient>
      </defs>
      <rect width="${W}" height="${H}" fill="url(#shareBg)" />
      <text x="${pad}" y="84" font-size="22" font-weight="700" fill="${pal.accent}" letter-spacing="1.5">EV COCKPIT · ${this._escXml(vehName.toUpperCase())}</text>
      <text x="${pad}" y="156" font-size="${titleFont}" font-weight="800" fill="${pal.text}">${this._escXml(titleDisp)}</text>
      <text x="${pad}" y="206" font-size="24" font-weight="600" fill="${pal.muted}">${this._escXml(dateLine)}</text>
      ${this._shareSvgScoreRing(W - pad - 88, 172, 74, tripScore, pal, "SCORE")}
      ${kpiSvg}
      <rect x="${pad}" y="${mapY}" width="${mapW}" height="${mapH}" rx="28" fill="${pal.card}" stroke="${pal.border}" stroke-width="2" />
      ${mapContent}
      ${elevSvg}
      ${privBadgeSvg}
      ${roadSvg}
      <text x="${pad}" y="${H - 42}" font-size="19" font-weight="600" fill="${pal.muted}">EV Cockpit · 100% Local Home Assistant</text>
      <text x="${W - pad}" y="${H - 42}" text-anchor="end" font-size="19" font-weight="700" fill="${pal.muted}">${this._escXml(dUnit)} · ${this._escXml(cUnit)}</text>
    </svg>`;
  }

  _buildPeriodShareSvg() {
    const W = 1080;
    const H = this._shareAspect === "1:1" ? 1080 : 1350;
    const pal = this._shareCardPalette();
    const pad = 64;
    const pStats = this._computePeriodStats();
    const effP = this._getActiveEfficiencyPeriod() || {};
    const cUnit = this._consumptionUnitLabel();
    const dUnit = this._distUnit();
    const vehName = this._integrationEntry?.title || this._resolveTitle() || "EV Cockpit";

    const kpdV = Number(effP.km_per_day) > 0 ? this._convDist(Number(effP.km_per_day)) : 0;
    const langP = this._lang();
    const energyWordP = langP === "de" ? "Energie" : langP === "fr" ? "Énergie" : langP === "es" ? "Energía" : langP === "pt" ? "Energia" : "Energy";
    const kpis = [
      { k: this._t("distance_lbl"), v: this._fmtDist(pStats.km, 0) },
      { k: this._t("avg_cons_lbl"), v: `${this._fmtConsumptionVal(pStats.cons)} ${cUnit}` },
      { k: `${dUnit} / ${langP === "de" ? "Tag" : langP === "fr" ? "j" : "d"}`, v: kpdV > 0 ? `${fmtNum(kpdV, 0)} ${dUnit}` : `${pStats.tripCount}` },
      { k: energyWordP, v: `${fmtNum(pStats.totalKwh, 0)} kWh` },
    ];
    const kpiW = (W - pad * 2 - 48) / 4;
    const kpiSvg = kpis
      .map((kp, i) => {
        const kx = pad + i * (kpiW + 16);
        const vStr = String(kp.v || "");
        const vFont = vStr.length > 13 ? 21 : vStr.length > 10 ? 25 : 30;
        return `
          <rect x="${kx}" y="356" width="${kpiW}" height="122" rx="22" fill="${pal.card}" stroke="${pal.border}" stroke-width="2" />
          <text x="${kx + 20}" y="396" font-size="18" font-weight="700" fill="${pal.muted}">${this._escXml(kp.k)}</text>
          <text x="${kx + 20}" y="446" font-size="${vFont}" font-weight="800" fill="${pal.text}">${this._escXml(vStr)}</text>
        `;
      })
      .join("");

    const trend = this._buildPeriodConsumptionSeries();
    const pts = Array.isArray(trend?.points) ? trend.points : [];
    const chartY = 506;
    const chartH = this._shareAspect === "1:1" ? 310 : 470;
    const chartW = W - pad * 2;
    let chartSvg = "";
    if (pts.length >= 1) {
      const vals = pts.map((p) => Number(p.value) || 0);
      const maxV = Math.max(1, ...vals) * 1.15;
      const innerW = chartW - 80;
      const innerH = chartH - 110;
      const barSlot = innerW / Math.max(1, pts.length);
      const barW = Math.max(8, Math.min(46, barSlot * 0.64));
      chartSvg = pts
        .map((p, i) => {
          const v = Number(p.value) || 0;
          const bh = Math.max(8, (v / maxV) * innerH);
          const bx = pad + 40 + i * barSlot + (barSlot - barW) / 2;
          const by = chartY + chartH - 58 - bh;
          return `<rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="6" fill="url(#shareGrad)" />`;
        })
        .join("");
    } else {
      chartSvg = `<text x="${W / 2}" y="${chartY + chartH / 2}" text-anchor="middle" font-size="24" font-weight="700" fill="${pal.muted}">${this._escXml(pStats.periodLabel)}</text>`;
    }

    const rcMap = effP.road_classes || {};
    const roadBarY = chartY + chartH + 30;
    const roadSvg = this._shareSvgRoadBar(
      pad,
      roadBarY,
      W - pad * 2,
      18,
      {
        urban: { share: rcMap.urban?.share_pct ?? 25, cons: rcMap.urban?.actual_cons ?? null },
        rural: { share: rcMap.rural?.share_pct ?? 35, cons: rcMap.rural?.actual_cons ?? null },
        motorway: { share: rcMap.motorway?.share_pct ?? 40, cons: rcMap.motorway?.actual_cons ?? null },
      },
      pal,
      cUnit
    );

    const tripWord = pStats.tripCount === 1 ? this._t("trip_one") : this._t("trip_many");
    const tempSub = Number.isFinite(Number(effP.avg_temp_c)) ? ` · ${this._avgMark()} ${this._fmtTempC(Number(effP.avg_temp_c))}` : "";

    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif">
      <defs>
        <linearGradient id="shareBg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="${pal.bg1}" />
          <stop offset="100%" stop-color="${pal.bg2}" />
        </linearGradient>
        <linearGradient id="shareGrad" x1="0" y1="1" x2="0" y2="0">
          <stop offset="0%" stop-color="${pal.cyan}" />
          <stop offset="100%" stop-color="${pal.accent}" />
        </linearGradient>
      </defs>
      <rect width="${W}" height="${H}" fill="url(#shareBg)" />
      <text x="${pad}" y="84" font-size="22" font-weight="700" fill="${pal.accent}" letter-spacing="1.5">EV COCKPIT · ${this._escXml(vehName.toUpperCase())}</text>
      <text x="${pad}" y="156" font-size="48" font-weight="800" fill="${pal.text}">${this._escXml(pStats.periodLabel)}</text>
      <text x="${pad}" y="206" font-size="24" font-weight="600" fill="${pal.muted}">${pStats.tripCount} ${this._escXml(tripWord)}${this._escXml(tempSub)}</text>
      ${this._shareSvgScoreRing(W - pad - 88, 172, 74, effP.score ?? null, pal, "SCORE")}
      ${kpiSvg}
      <rect x="${pad}" y="${chartY}" width="${chartW}" height="${chartH}" rx="28" fill="${pal.card}" stroke="${pal.border}" stroke-width="2" />
      <text x="${pad + 32}" y="${chartY + 46}" font-size="21" font-weight="700" fill="${pal.muted}">${this._escXml(trend?.title || this._t("avg_cons_lbl"))} (${this._escXml(cUnit)})</text>
      ${chartSvg}
      ${roadSvg}
      <text x="${pad}" y="${H - 42}" font-size="19" font-weight="600" fill="${pal.muted}">EV Cockpit · 100% Local Home Assistant</text>
      <text x="${W - pad}" y="${H - 42}" text-anchor="end" font-size="19" font-weight="700" fill="${pal.muted}">${this._escXml(dUnit)} · ${this._escXml(cUnit)}</text>
    </svg>`;
  }

  _downloadShareCardSvg() {
    if (!this._shareLastSvg) return;
    const slug = this._shareMode === "trip" && this._selectedTrip ? `trip-${this._selectedTrip.date || "ev"}` : `stats-${this._statsPeriodMode}`;
    this._triggerTextDownload(`ev-cockpit-${slug}.svg`, this._shareLastSvg, "image/svg+xml;charset=utf-8");
  }

  _renderShareCardPngBlob() {
    return new Promise((resolve, reject) => {
      if (!this._shareLastSvg) return reject(new Error("no_svg"));
      const W = 1080;
      const H = this._shareAspect === "1:1" ? 1080 : 1350;
      const svgBlob = new Blob([this._shareLastSvg], { type: "image/svg+xml;charset=utf-8" });
      const url = URL.createObjectURL(svgBlob);
      const img = new Image();
      img.onload = () => {
        try {
          const canvas = document.createElement("canvas");
          canvas.width = W;
          canvas.height = H;
          const ctx = canvas.getContext("2d");
          ctx.drawImage(img, 0, 0, W, H);
          URL.revokeObjectURL(url);
          canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("png_blob_failed"))), "image/png");
        } catch (err) {
          URL.revokeObjectURL(url);
          reject(err);
        }
      };
      img.onerror = (err) => {
        URL.revokeObjectURL(url);
        reject(err);
      };
      img.src = url;
    });
  }

  async _downloadShareCardPng() {
    try {
      const blob = await this._renderShareCardPngBlob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      const slug = this._shareMode === "trip" && this._selectedTrip ? `trip-${this._selectedTrip.date || "ev"}` : `stats-${this._statsPeriodMode}`;
      a.href = url;
      a.download = `ev-cockpit-${slug}.png`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
    } catch (err) {
      console.warn("[ev-hero-card] PNG export failed, falling back to SVG:", err);
      this._downloadShareCardSvg();
    }
  }

  async _nativeShareCardPng() {
    if (!navigator.share) return;
    try {
      const blob = await this._renderShareCardPngBlob();
      const file = new File([blob], "ev-cockpit-share.png", { type: "image/png" });
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        await navigator.share({ title: "EV Cockpit", files: [file] });
      } else {
        await navigator.share({ title: "EV Cockpit", text: "EV Cockpit Stats" });
      }
    } catch {}
  }
};
