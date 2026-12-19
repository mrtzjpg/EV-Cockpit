import { fmtNum } from "../helpers/format.js";

export const SvgChartsMixin = (Base) => class extends Base {

  /* ===============================================================
     COMET-EV SVG-GRAPHEN (MINI-SPARKLINE, BAR, SPLINE, LADEKURVE, DONUT)
     =============================================================== */
  _renderMiniSparkline(container, points) {
    if (!container) return;
    if (!points || points.length < 2) {
      container.innerHTML = "";
      return;
    }
    const W = 240;
    const H = 56;
    const padX = 4;
    const padY = 5;
    const plotW = W - padX * 2;
    const plotH = H - padY * 2;

    const coords = points.map((p, i) => ({
      x: padX + (i / (points.length - 1)) * plotW,
      y: padY + plotH - (Math.min(100, Math.max(0, p.value)) / 100) * plotH,
    }));

    let lineD = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
    for (let i = 0; i < coords.length - 1; i++) {
      const p0 = coords[Math.max(0, i - 1)];
      const p1 = coords[i];
      const p2 = coords[i + 1];
      const p3 = coords[Math.min(coords.length - 1, i + 2)];
      const cp1x = p1.x + (p2.x - p0.x) / 6;
      const cp1y = Math.min(padY + plotH, Math.max(padY, p1.y + (p2.y - p0.y) / 6));
      const cp2x = p2.x - (p3.x - p1.x) / 6;
      const cp2y = Math.min(padY + plotH, Math.max(padY, p2.y - (p3.y - p1.y) / 6));
      lineD += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
    }
    const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${(padY + plotH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(padY + plotH).toFixed(1)} Z`;
    const last = coords[coords.length - 1];

    container.innerHTML = `
      <svg class="mini-spark-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
        <defs>
          <linearGradient id="grad-mini-soc" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="0.34" />
            <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.01" />
          </linearGradient>
        </defs>
        <path d="${areaD}" fill="url(#grad-mini-soc)" />
        <path d="${lineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.4" stroke-linecap="round" />
        <circle cx="${last.x.toFixed(1)}" cy="${last.y.toFixed(1)}" r="3.2" fill="var(--ev-accent)" />
      </svg>
    `;
  }

  _renderMiniValueSparkline(container, values, gradId = "grad-mini-cons") {
    if (!container) return;
    const clean = (values || []).filter((v) => Number.isFinite(v));
    if (clean.length < 2) {
      container.innerHTML = "";
      return;
    }
    const W = 120;
    const H = 40;
    const padX = 4;
    const padY = 5;
    const plotW = W - padX * 2;
    const plotH = H - padY * 2;
    const minV = Math.min(...clean);
    const maxV = Math.max(...clean);
    const padSpan = Math.max(1.5, (maxV - minV) * 0.22);
    const lo = minV - padSpan;
    const hi = maxV + padSpan;
    const span = Math.max(1, hi - lo);

    const coords = clean.map((v, i) => ({
      x: padX + (i / (clean.length - 1)) * plotW,
      y: padY + plotH - ((v - lo) / span) * plotH,
    }));

    let lineD = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
    for (let i = 0; i < coords.length - 1; i++) {
      const p0 = coords[Math.max(0, i - 1)];
      const p1 = coords[i];
      const p2 = coords[i + 1];
      const p3 = coords[Math.min(coords.length - 1, i + 2)];
      const cp1x = p1.x + (p2.x - p0.x) / 6;
      const cp1y = Math.min(padY + plotH, Math.max(padY, p1.y + (p2.y - p0.y) / 6));
      const cp2x = p2.x - (p3.x - p1.x) / 6;
      const cp2y = Math.min(padY + plotH, Math.max(padY, p2.y - (p3.y - p1.y) / 6));
      lineD += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
    }
    const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${(padY + plotH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(padY + plotH).toFixed(1)} Z`;
    const last = coords[coords.length - 1];

    container.innerHTML = `
      <svg class="mini-spark-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
        <defs>
          <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="0.34" />
            <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.01" />
          </linearGradient>
        </defs>
        <path d="${areaD}" fill="url(#${gradId})" />
        <path d="${lineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.2" stroke-linecap="round" />
        <circle cx="${last.x.toFixed(1)}" cy="${last.y.toFixed(1)}" r="3" fill="var(--ev-accent)" />
      </svg>
    `;
  }

  _renderMiniWeekBars(container, days) {
    if (!container) return;
    const arr = Array.isArray(days) && days.length ? days.slice(-7) : [];
    if (!arr.length) {
      container.innerHTML = "";
      return;
    }
    const maxVal = Math.max(...arr.map((d) => Number(d.value) || 0), 1);
    let hiIdx = -1;
    for (let i = arr.length - 1; i >= 0; i--) {
      if ((Number(arr[i].value) || 0) > 0) {
        hiIdx = i;
        break;
      }
    }
    const W = 74;
    const H = 34;
    const count = arr.length;
    const gap = 3.5;
    const barW = (W - gap * (count - 1)) / count;
    const maxH = H - 4;

    const rects = arr
      .map((d, i) => {
        const val = Math.max(0, Number(d.value) || 0);
        const x = i * (barW + gap);
        const bh = val > 0 ? Math.max(7, Math.round((val / maxVal) * maxH)) : 4;
        const y = H - bh;
        const isHi = i === hiIdx;
        const fill = val <= 0 ? "var(--ev-track)" : isHi ? "var(--ev-accent)" : "var(--ev-bar-muted)";
        return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="${fill}" />`;
      })
      .join("");

    container.innerHTML = `<svg class="mini-bars-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${rects}</svg>`;
  }

  _renderPeriodConsumptionChart(container, series) {
    if (!container) return;
    const pts = series?.points || [];
    const unit = this._consumptionUnitLabel();
    const digits = this._consumptionDigits();

    if (!pts.length) {
      container.innerHTML = `<div class="empty-note">${this._t("no_cons_period")}</div>`;
      return;
    }

    if (pts.length === 1) {
      const p = pts[0];
      const W = 400;
      const H = 124;
      const padX = 8;
      const topPad = 32;
      const bottomPad = 24;
      const plotW = W - padX * 2;
      const plotH = H - topPad - bottomPad;
      const xSpan = Math.max(0.0001, (series.xMax ?? p.xVal + 1) - (series.xMin ?? p.xVal));
      const xRaw = padX + ((p.xVal - (series.xMin ?? p.xVal)) / xSpan) * plotW;
      const x = Number.isFinite(xRaw) && series.xMax > series.xMin ? Math.max(padX + 16, Math.min(W - padX - 16, xRaw)) : W / 2;
      const y = topPad + plotH * 0.45;
      const dVal = this._convDist(p.km);
      const valText = `${this._fmtProfileDetail(p)} · ${fmtNum(dVal, dVal >= 100 ? 0 : 1)} ${this._distUnit()} · ${fmtNum(p.value, digits)} ${unit}`;
      const pillW = Math.min(W - 8, Math.max(96, valText.length * 6.0 + 18));
      const pillX = Math.min(W - pillW - 4, Math.max(4, x - pillW / 2));

      const ticks =
        Array.isArray(series.xTicks) && series.xTicks.length
          ? series.xTicks.map((tk, idx) => {
              const tx = series.xTicks.length === 1
                ? W / 2
                : padX + ((tk.xVal - (series.xMin ?? tk.xVal)) / xSpan) * plotW;
              const anchor = series.xTicks.length === 1 ? "middle" : idx === 0 ? "start" : idx === series.xTicks.length - 1 ? "end" : "middle";
              return `<text x="${tx.toFixed(1)}" y="${H - 5}" text-anchor="${anchor}" font-size="10" font-weight="600" fill="var(--ev-muted)">${tk.label}</text>`;
            }).join("")
          : `<text x="${x.toFixed(1)}" y="${H - 5}" text-anchor="middle" font-size="10" font-weight="600" fill="var(--ev-muted)">${p.label}</text>`;

      container.innerHTML = `
        <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">
          <line x1="${padX}" y1="${y.toFixed(1)}" x2="${W - padX}" y2="${y.toFixed(1)}" stroke="var(--ev-accent)" stroke-width="1.6" stroke-dasharray="4 4" opacity="0.5" />
          <line x1="${x.toFixed(1)}" y1="25" x2="${x.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}" stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.65" />
          <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="6" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.5"
            style="filter:drop-shadow(0 0 6px color-mix(in srgb, var(--ev-accent) 55%, transparent))" />
          <rect x="${pillX.toFixed(1)}" y="2" width="${pillW.toFixed(1)}" height="22" rx="11" fill="var(--ev-accent)" />
          <text x="${(pillX + pillW / 2).toFixed(1)}" y="16.5" text-anchor="middle" font-size="10" font-weight="700" fill="var(--ev-accent-text)">${valText}</text>
          ${ticks}
        </svg>
      `;
      return;
    }

    this._renderSplineChart(
      container,
      pts,
      unit,
      this._activeConsTrendIdx,
      "grad-cons-trend",
      (ratio) => {
        this._activeConsTrendIdx = ratio;
      },
      null,
      null,
      digits,
      {
        xMin: series.xMin,
        xMax: series.xMax,
        xTicks: series.xTicks,
        showNodes: true,
        snapToPoints: true,
        minSpan: this._effectiveConsumptionUnit().startsWith("wh_") ? 30 : 3,
        showYLabels: true,
        formatPill: (ip) => {
          const nr = ip.nearest || pts[pts.length - 1];
          const dVal = Number.isFinite(nr.km) ? this._convDist(nr.km) : NaN;
          const kmStr = Number.isFinite(dVal) ? `${fmtNum(dVal, dVal >= 100 ? 0 : 1)} ${this._distUnit()}` : "";
          return [this._fmtProfileDetail(nr), kmStr, `${fmtNum(nr.value, digits)} ${unit}`].filter(Boolean).join(" · ");
        },
      }
    );
  }

  _renderBarChart(container, items, unit, activeIdx, onSelect) {
    if (!container) return;
    if (!items.length) {
      container.innerHTML = `<div class="empty-note">${this._t("no_period_data")}</div>`;
      return;
    }

    const maxVal = Math.max(...items.map((i) => i.value), 1);
    const selIdx =
      activeIdx != null && activeIdx >= 0 && activeIdx < items.length
        ? activeIdx
        : items.reduce((best, it, i) => (it.value >= items[best].value ? i : best), 0);

    const W = 400;
    const H = 132;
    const topPad = 32;
    const bottomPad = 24;
    const chartH = H - topPad - bottomPad;
    const count = items.length;
    const sidePad = 6;
    const gap = count > 8 ? 6 : 10;
    const barW = Math.min(44, (W - sidePad * 2 - gap * (count - 1)) / count);
    const totalW = count * barW + (count - 1) * gap;
    const startX = (W - totalW) / 2;

    const barsSvg = items
      .map((it, i) => {
        const x = startX + i * (barW + gap);
        const ratio = it.value / maxVal;
        const bh = Math.max(10, Math.round(ratio * chartH));
        const y = topPad + (chartH - bh);
        const isAct = i === selIdx;
        const cx = x + barW / 2;
        const valText = it.pillText || `${fmtNum(it.value, it.value >= 100 ? 0 : 1)} ${unit}`;
        const pillW = Math.max(54, valText.length * 6.6 + 16);
        const pillX = Math.min(W - pillW - 4, Math.max(4, cx - pillW / 2));

        return `
          <g class="chart-hit" data-idx="${i}" style="cursor:pointer;">
            <rect x="${x - 3}" y="0" width="${barW + 6}" height="${H}" fill="transparent" />
            ${
              isAct
                ? `
              <line x1="${cx}" y1="24" x2="${cx}" y2="${y - 4}" stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.7" />
              <rect x="${pillX}" y="2" width="${pillW}" height="21" rx="10.5" fill="var(--ev-accent)" />
              <text x="${pillX + pillW / 2}" y="16" text-anchor="middle" font-size="10.2" font-weight="700" fill="var(--ev-accent-text)">${valText}</text>
            `
                : ""
            }
            <rect x="${x}" y="${y}" width="${barW}" height="${bh}" rx="7"
              fill="${isAct ? "var(--ev-accent)" : "var(--ev-bar-muted)"}"
              ${isAct ? `style="filter:drop-shadow(0 0 8px color-mix(in srgb, var(--ev-accent) 45%, transparent))"` : ""} />
            <text x="${cx}" y="${H - 6}" text-anchor="middle" font-size="10.5" font-weight="${isAct ? "700" : "500"}"
              fill="${isAct ? "var(--ev-text)" : "var(--ev-muted)"}">${it.label}</text>
          </g>
        `;
      })
      .join("");

    container.innerHTML = `<svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">${barsSvg}</svg>`;
    container.querySelectorAll(".chart-hit").forEach((el) => {
      el.addEventListener("click", () => onSelect(Number(el.dataset.idx)));
    });
  }

  _evalCubicBezierAtX(seg, targetX) {
    const { p1, cp1, cp2, p2 } = seg;
    let lo = 0;
    let hi = 1;
    for (let iter = 0; iter < 12; iter++) {
      const mid = (lo + hi) / 2;
      const mt = 1 - mid;
      const bx =
        mt * mt * mt * p1.x +
        3 * mt * mt * mid * cp1.x +
        3 * mt * mid * mid * cp2.x +
        mid * mid * mid * p2.x;
      if (bx < targetX) lo = mid;
      else hi = mid;
    }
    const t = (lo + hi) / 2;
    const mt = 1 - t;
    const x =
      mt * mt * mt * p1.x +
      3 * mt * mt * t * cp1.x +
      3 * mt * t * t * cp2.x +
      t * t * t * p2.x;
    const y =
      mt * mt * mt * p1.y +
      3 * mt * mt * t * cp1.y +
      3 * mt * t * t * cp2.y +
      t * t * t * p2.y;
    return { t, x, y };
  }
};
