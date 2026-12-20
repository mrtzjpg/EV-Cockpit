import { fmtNum, toDDMM, toHHMM } from "../helpers/format.js";

export const ChargeCurvesMixin = (Base) => class extends Base {

  _renderSplineChart(
    container,
    points,
    unit,
    activePos,
    gradId,
    onSelect,
    fixedMin = null,
    fixedMax = null,
    digits = 1,
    opts = {}
  ) {
    if (!container) return;
    if (points.length < 2) {
      container.innerHTML = `<div class="empty-note">${this._t("too_few_points")}</div>`;
      return;
    }

    const W = 400;
    const H = 132;
    const padX = 8;
    const topPad = 32;
    const bottomPad = 24;
    const plotW = W - padX * 2;
    const plotH = H - topPad - bottomPad;

    const vals = points.map((p) => p.value);
    const rawMinV = Math.min(...vals);
    const rawMaxV = Math.max(...vals);
    const rawSpanV = rawMaxV - rawMinV;
    let minV;
    let maxV;
    if (fixedMin !== null && fixedMax !== null) {
      minV = fixedMin;
      maxV = fixedMax;
    } else if (opts.adaptiveBounds) {
      const ab = opts.adaptiveBounds;
      const hMin = Number.isFinite(ab.hardMin) ? ab.hardMin : 0;
      const hMax = Number.isFinite(ab.hardMax) ? ab.hardMax : 100;
      const fullThr = Number.isFinite(ab.fullRangeThreshold) ? ab.fullRangeThreshold : 55;
      const minS = Number.isFinite(ab.minSpan) ? ab.minSpan : 12;
      if (rawSpanV >= fullThr) {
        minV = hMin;
        maxV = hMax;
      } else {
        const pad = Math.max(2.5, rawSpanV * 0.22);
        const step = rawSpanV < 8 ? 2 : (ab.step || 5);
        minV = Math.max(hMin, Math.floor((rawMinV - pad) / step) * step);
        maxV = Math.min(hMax, Math.ceil((rawMaxV + pad) / step) * step);
        if (maxV - minV < minS) {
          const need = minS - (maxV - minV);
          minV = Math.max(hMin, Math.floor(minV - need / 2));
          maxV = Math.min(hMax, Math.ceil(minV + minS));
          if (maxV - minV < minS) minV = Math.max(hMin, maxV - minS);
        }
      }
    } else {
      const dynSpan = Math.max(opts.minSpan ?? 3, rawSpanV);
      minV = rawMinV - dynSpan * 0.18;
      if (rawMinV >= 0 && opts.clampZero !== false) minV = Math.max(0, minV);
      maxV = rawMaxV + dynSpan * 0.20;
    }
    const span = Math.max(1, maxV - minV);

    const hasXVal = points.every((p) => Number.isFinite(p.xVal));
    const xMin = hasXVal
      ? Number.isFinite(opts.xMin)
        ? opts.xMin
        : Math.min(...points.map((p) => p.xVal))
      : 0;
    const xMax = hasXVal
      ? Number.isFinite(opts.xMax)
        ? opts.xMax
        : Math.max(...points.map((p) => p.xVal))
      : points.length - 1;
    const xSpan = Math.max(0.0001, xMax - xMin);
    const xOf = (xv) => padX + ((xv - xMin) / xSpan) * plotW;

    const coords = points.map((p, i) => {
      const xv = hasXVal ? p.xVal : i;
      return {
        x: xOf(xv),
        y: topPad + plotH - ((p.value - minV) / span) * plotH,
        xVal: xv,
        ...p,
      };
    });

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
    const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${topPad + plotH} L ${coords[0].x.toFixed(1)} ${topPad + plotH} Z`;

    const ticks =
      Array.isArray(opts.xTicks) && opts.xTicks.length
        ? opts.xTicks.map((tk) => ({ x: xOf(tk.xVal), label: tk.label }))
        : [
            { x: coords[0].x, label: coords[0].label },
            { x: coords[Math.floor(coords.length / 2)].x, label: coords[Math.floor(coords.length / 2)].label },
            { x: coords[coords.length - 1].x, label: coords[coords.length - 1].label },
          ];

    const ticksSvg = ticks
      .map((tk, idx) => {
        const anchor = idx === 0 ? "start" : idx === ticks.length - 1 ? "end" : "middle";
        return `<text x="${tk.x.toFixed(1)}" y="${H - 5}" text-anchor="${anchor}" font-size="10" font-weight="600" fill="var(--ev-muted)">${tk.label}</text>`;
      })
      .join("");

    const fmtYLbl = (v) => (typeof opts.yLabelFormat === "function" ? opts.yLabelFormat(v) : fmtNum(v, digits));
    const yTopVal = opts.adaptiveBounds ? maxV : rawMaxV;
    const yBotVal = opts.adaptiveBounds ? minV : rawMinV;
    const yGuidesSvg = opts.showYLabels
      ? `
        <line x1="${padX}" y1="${topPad}" x2="${W - padX}" y2="${topPad}" stroke="var(--ev-border)" stroke-width="0.9" stroke-dasharray="2 3" opacity="0.55" />
        <line x1="${padX}" y1="${(topPad + plotH).toFixed(1)}" x2="${W - padX}" y2="${(topPad + plotH).toFixed(1)}" stroke="var(--ev-border)" stroke-width="0.9" stroke-dasharray="2 3" opacity="0.55" />
        <text x="${padX}" y="${topPad - 3}" text-anchor="start" font-size="9" font-weight="600" fill="var(--ev-muted)" opacity="0.82">${fmtYLbl(yTopVal)}</text>
        <text x="${padX}" y="${(topPad + plotH - 3).toFixed(1)}" text-anchor="start" font-size="9" font-weight="600" fill="var(--ev-muted)" opacity="0.82">${fmtYLbl(yBotVal)}</text>
      `
      : "";

    container.innerHTML = `
      <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" style="touch-action:none;user-select:none;-webkit-user-select:none;">
        <defs>
          <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="0.34" />
            <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.01" />
          </linearGradient>
        </defs>
        ${yGuidesSvg}
        <path d="${areaD}" fill="url(#${gradId})" />
        <path d="${lineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.8" stroke-linecap="round"
          style="filter:drop-shadow(0 0 6px color-mix(in srgb, var(--ev-accent) 45%, transparent))" />
        ${
          opts.showNodes
            ? coords
                .map(
                  (c) =>
                    `<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="3.1" fill="var(--ev-tile-bg)" stroke="var(--ev-accent)" stroke-width="2" />`
                )
                .join("")
            : ""
        }
        <line class="sc-line" x1="0" y1="25" x2="0" y2="${(topPad + plotH).toFixed(1)}"
          stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.65" />
        <circle class="sc-dot" cx="0" cy="0" r="5.5" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.4" />
        <rect class="sc-pill" x="4" y="2" width="120" height="22" rx="11" fill="var(--ev-accent)" />
        <text class="sc-text" x="64" y="16.5" text-anchor="middle" font-size="10" font-weight="700" fill="var(--ev-accent-text)"></text>
        ${ticksSvg}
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
    const maxDrawX = coords[coords.length - 1].x;

    const updateAtX = (rawX, emit = false) => {
      const targetX = Math.max(minDrawX, Math.min(maxDrawX, rawX));
      let x, y, interp;

      if (opts.snapToPoints) {
        let nearestPt = coords[0];
        let bestDist = Infinity;
        for (const c of coords) {
          const d = Math.abs(c.x - targetX);
          if (d < bestDist) {
            bestDist = d;
            nearestPt = c;
          }
        }
        x = nearestPt.x;
        y = nearestPt.y;
        interp = {
          x,
          y,
          t: 0,
          xVal: nearestPt.xVal,
          value: nearestPt.value,
          kmMark: nearestPt.kmMark ?? null,
          socSub: nearestPt.socSub ?? null,
          speedKmh: nearestPt.speedKmh ?? null,
          ts: nearestPt.ts ?? null,
          nearest: nearestPt,
        };
      } else {
        let seg = segs[segs.length - 1];
        for (let i = 0; i < segs.length; i++) {
          if (targetX <= segs[i].p2.x || i === segs.length - 1) {
            seg = segs[i];
            break;
          }
        }
        const bez = this._evalCubicBezierAtX(seg, targetX);
        const t = bez.t;
        x = bez.x;
        y = bez.y;
        const a = seg.p1;
        const b = seg.p2;
        const lerp = (v0, v1) => (Number.isFinite(v0) && Number.isFinite(v1) ? v0 + t * (v1 - v0) : null);

        // Compute Y-value directly from the smooth curve's y coordinate so dot & displayed value always agree
        const curveVal = minV + ((topPad + plotH - y) / plotH) * span;
        interp = {
          x,
          y,
          t,
          xVal: lerp(a.xVal, b.xVal) ?? a.xVal,
          value: curveVal,
          kmMark: lerp(a.kmMark, b.kmMark),
          socSub: lerp(a.socSub, b.socSub),
          speedKmh: lerp(a.speedKmh, b.speedKmh),
          ts: lerp(a.ts, b.ts),
          nearest: t < 0.5 ? a : b,
        };
      }

      let valText = "";
      if (typeof opts.formatPill === "function") {
        valText = opts.formatPill(interp);
      } else if (Number.isFinite(interp.ts)) {
        const tsLbl = opts.tsFormat === "date_time" ? `${toDDMM(interp.ts)} · ${toHHMM(interp.ts)}` : this._t("time_oclock", { t: toHHMM(interp.ts) });
        valText = `${tsLbl} · ${fmtNum(interp.value, digits)} ${unit}`;
      } else {
        const nr = interp.nearest;
        valText = nr.detail
          ? `${nr.detail} · ${fmtNum(interp.value, digits)} ${unit}`
          : `${fmtNum(interp.value, digits)} ${unit}`;
      }

      const pillW = Math.min(W - 8, Math.max(70, valText.length * 6.0 + 18));
      const pillX = Math.min(W - pillW - 4, Math.max(4, x - pillW / 2));

      lineEl.setAttribute("x1", x.toFixed(1));
      lineEl.setAttribute("x2", x.toFixed(1));
      dotEl.setAttribute("cx", x.toFixed(1));
      dotEl.setAttribute("cy", y.toFixed(1));
      pillEl.setAttribute("x", pillX.toFixed(1));
      pillEl.setAttribute("width", pillW.toFixed(1));
      textEl.setAttribute("x", (pillX + pillW / 2).toFixed(1));
      textEl.textContent = valText;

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

    const setRatio = (ratio) => {
      const r = Math.max(0, Math.min(1, Number(ratio) || 0));
      updateAtX(minDrawX + r * (maxDrawX - minDrawX), false);
    };

    // Initial marker placement (supports both normalized 0..1 ratio and legacy integer index)
    let initX = maxDrawX;
    if (typeof activePos === "number" && Number.isFinite(activePos)) {
      if (activePos >= 0 && activePos <= 1) {
        initX = minDrawX + activePos * (maxDrawX - minDrawX);
      } else if (activePos > 1 && activePos < coords.length) {
        initX = coords[Math.round(activePos)].x;
      }
    }
    updateAtX(initX, false);
    return { setRatio };
  }

  _renderChargeCurveChart(container, charge, axisMode, activePos, onSelect) {
    if (!container || !charge) return;
    const pts = Array.isArray(charge.curve) ? charge.curve : [];
    if (pts.length < 2) {
      container.innerHTML = `<div class="empty-note">${this._t("too_few_charge_pts")}</div>`;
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

    const minSocPt = Math.min(...pts.map((p) => p.soc));
    const maxSocPt = Math.max(...pts.map((p) => p.soc));
    let xMin = 0;
    let xMax = 100;
    if (axisMode === "session") {
      xMin = Number.isFinite(charge.socStart) ? Math.min(charge.socStart, minSocPt) : minSocPt;
      xMax = Number.isFinite(charge.socEnd) ? Math.max(charge.socEnd, maxSocPt) : maxSocPt;
      if (xMax - xMin < 4) {
        xMin = Math.max(0, xMin - 5);
        xMax = Math.min(100, xMax + 5);
      }
    }

    const rawMaxKw = Math.max(...pts.map((p) => p.kw), charge.peakKw || 0, 5);
    const yStep = rawMaxKw <= 15 ? 5 : rawMaxKw <= 60 ? 20 : rawMaxKw <= 160 ? 50 : 100;
    const yMax = Math.ceil((rawMaxKw * 1.12) / yStep) * yStep;

    const xPos = (soc) => padL + ((soc - xMin) / Math.max(1, xMax - xMin)) * plotW;
    const yPos = (kw) => topPad + plotH - (Math.max(0, kw) / yMax) * plotH;

    const coords = pts.map((p) => ({ x: xPos(p.soc), y: yPos(p.kw), soc: p.soc, kw: p.kw }));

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
    const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${(topPad + plotH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(topPad + plotH).toFixed(1)} Z`;

    const yGridSvg = [0, yMax / 2, yMax]
      .map((v) => {
        const y = yPos(v);
        return `
          <line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="var(--ev-border)" stroke-width="1" />
          <text x="${padL - 6}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" font-size="9.5" font-weight="600" fill="var(--ev-muted)">${Math.round(v)}</text>
        `;
      })
      .join("");

    const xTicks =
      axisMode === "full"
        ? [0, 25, 50, 75, 100]
        : [xMin, Math.round((xMin + xMax) / 2), xMax];
    const xGridSvg = xTicks
      .map((s, idx) => {
        const x = xPos(s);
        const anchor = idx === 0 ? "start" : idx === xTicks.length - 1 ? "end" : "middle";
        return `
          <line x1="${x.toFixed(1)}" y1="${topPad}" x2="${x.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}" stroke="var(--ev-border)" stroke-width="1" stroke-dasharray="2 3" opacity="0.6" />
          <text x="${x.toFixed(1)}" y="${H - 8}" text-anchor="${anchor}" font-size="10" font-weight="600" fill="var(--ev-muted)">${s} %</text>
        `;
      })
      .join("");

    const avgY = charge.avgKw > 0 ? yPos(charge.avgKw) : null;
    const avgLineSvg =
      avgY !== null
        ? `<line x1="${padL}" y1="${avgY.toFixed(1)}" x2="${W - padR}" y2="${avgY.toFixed(1)}" stroke="var(--ev-climate)" stroke-width="1.3" stroke-dasharray="4 3" opacity="0.85" />
           <text x="${W - padR - 2}" y="${(avgY - 4).toFixed(1)}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-climate)">${this._avgMark()} ${fmtNum(charge.avgKw, 1)} kW</text>`
        : "";

    const pauses = (Array.isArray(charge.pauses) ? charge.pauses : []).filter(
      (p) => Number.isFinite(p?.soc) && p.soc >= xMin && p.soc <= xMax && Number(p.durationMin) >= 1
    );
    const evalYAtSoc = (socTarget) => {
      const tx = Math.max(coords[0].x, Math.min(coords[coords.length - 1].x, xPos(socTarget)));
      let seg = segs[segs.length - 1];
      for (let i = 0; i < segs.length; i++) {
        if (tx <= segs[i].p2.x || i === segs.length - 1) {
          seg = segs[i];
          break;
        }
      }
      return this._evalCubicBezierAtX(seg, tx).y;
    };
    const pauseMarkersSvg = pauses
      .map((p) => {
        const px = xPos(p.soc);
        const py = evalYAtSoc(p.soc);
        const durTxt = p.durationMin >= 60 ? `${Math.floor(p.durationMin / 60)}h${String(p.durationMin % 60).padStart(2, "0")}` : `${p.durationMin}m`;
        const tagTxt = `P ${durTxt}`;
        const tagW = Math.max(38, tagTxt.length * 5.6 + 10);
        const tagX = Math.min(W - padR - tagW, Math.max(padL, px - tagW / 2));
        return `
          <g class="pause-marker">
            <line x1="${px.toFixed(1)}" y1="${(topPad + 14).toFixed(1)}" x2="${px.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}"
              stroke="#f59e0b" stroke-width="1.5" stroke-dasharray="3 3" opacity="0.88" />
            <rect x="${tagX.toFixed(1)}" y="${(topPad + 1).toFixed(1)}" width="${tagW.toFixed(1)}" height="14" rx="7"
              fill="rgba(245, 158, 11, 0.20)" stroke="#f59e0b" stroke-width="0.9" />
            <text x="${(tagX + tagW / 2).toFixed(1)}" y="${(topPad + 11).toFixed(1)}" text-anchor="middle"
              font-size="8.5" font-weight="700" fill="#f59e0b">${tagTxt}</text>
            <circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="4.2" fill="var(--ev-tile-bg)" stroke="#f59e0b" stroke-width="2" />
          </g>
        `;
      })
      .join("");

    container.innerHTML = `
      <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" style="touch-action:none;user-select:none;-webkit-user-select:none;">
        <defs>
          <linearGradient id="grad-charge-curve" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="0.38" />
            <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.02" />
          </linearGradient>
        </defs>
        <text x="${padL - 6}" y="${topPad - 10}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-muted)">kW</text>
        ${yGridSvg}
        ${xGridSvg}
        <path d="${areaD}" fill="url(#grad-charge-curve)" />
        <path d="${lineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.8" stroke-linecap="round"
          style="filter:drop-shadow(0 0 6px color-mix(in srgb, var(--ev-accent) 45%, transparent))" />
        ${avgLineSvg}
        ${pauseMarkersSvg}
        <line class="sc-line" x1="0" y1="24" x2="0" y2="${(topPad + plotH).toFixed(1)}"
          stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.65" />
        <circle class="sc-dot" cx="0" cy="0" r="5.5" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.4" />
        <rect class="sc-pill" x="${padL}" y="2" width="100" height="21" rx="10.5" fill="var(--ev-accent)" />
        <text class="sc-text" x="${padL + 50}" y="16" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ev-accent-text)"></text>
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
    const maxDrawX = coords[coords.length - 1].x;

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
      const nearPause = pauses.find((p) => Math.abs(p.soc - socVal) <= 2.2);
      const pauseSuffix = nearPause
        ? ` · ${this._formatDuration(nearPause.durationMin)}`
        : "";
      const pillText = `${Math.round(socVal)} % · ${fmtNum(kwVal, 1)} kW${pauseSuffix}`;
      const pillW = Math.max(88, pillText.length * 6.8 + 16);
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
        const ratio = maxDrawX > minDrawX ? (x - minDrawX) / (maxDrawX - minDrawX) : 0;
        onSelect(ratio);
      }
    };

    const clientToSvgX = (clientX) => {
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return minDrawX;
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

    const peakIdx = coords.reduce((best, c, i) => (c.kw > coords[best].kw ? i : best), 0);
    let initX = coords[peakIdx].x;
    if (typeof activePos === "number" && Number.isFinite(activePos)) {
      if (activePos >= 0 && activePos <= 1) {
        initX = minDrawX + activePos * (maxDrawX - minDrawX);
      } else if (activePos > 1 && activePos < coords.length) {
        initX = coords[Math.round(activePos)].x;
      }
    }
    updateAtX(initX, false);
  }
};
