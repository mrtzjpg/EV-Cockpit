import { escHtml, fmtNum, formatShortDate } from "../helpers/format.js";

const INS_IDX = { de: 0, en: 1, fr: 2, es: 3, pt: 4 };
const INS_TXT = {
  since_title: ["Seit letzter Ladung", "Since last charge", "Depuis la dernière charge", "Desde la última carga", "Desde o último carregamento"],
  since_empty: ["Noch keine Fahrten seit letzter Ladung", "No drives since last charge yet", "Aucun trajet depuis la dernière charge", "Sin viajes desde la última carga", "Sem viagens desde o último carregamento"],
  since_range_est: ["Hochr. 100 %", "Est. 100%", "Est. 100 %", "Est. 100 %", "Est. 100 %"],
  trips_n: ["{n} Fahrten", "{n} drives", "{n} trajets", "{n} viajes", "{n} viagens"],
  days_ago: ["{d} T.", "{d} d", "{d} j", "{d} d", "{d} d"],
  today: ["heute", "today", "aujourd'hui", "hoy", "hoje"],
  avg_speed_lbl: ["Ø Tempo", "Avg speed", "Vitesse moy.", "Vel. media", "Vel. média"],
  past_cycles: ["Vergangene Ladungen ({n})", "Past charges ({n})", "Charges passées ({n})", "Cargas anteriores ({n})", "Cargas anteriores ({n})"],
  climate_short: ["Klima +{k} kWh", "Climate +{k} kWh", "Clim +{k} kWh", "Clima +{k} kWh", "Clima +{k} kWh"],
  cycles_title: ["Reichweite pro Ladung", "Range per charge cycle", "Autonomie par cycle", "Autonomía por ciclo", "Autonomia por ciclo"],
  cycles_sub: ["Echte km & Verbrauch zwischen Ladevorgängen", "Real distance & usage between charges", "Distance & conso réelles entre charges", "Distancia y consumo reales entre cargas", "Distância e consumo reais entre cargas"],
  after_charge: ["Danach: {d} · {c}", "After: {d} · {c}", "Après : {d} · {c}", "Después: {d} · {c}", "Depois: {d} · {c}"],
  temp_title: ["Temperatur-Reichweiten-Kurve", "Temperature vs. range curve", "Courbe température / autonomie", "Curva temperatura / autonomía", "Curva temperatura / autonomia"],
  temp_learned: ["Gelernt", "Learned", "Appris", "Aprendido", "Aprendido"],
  temp_est: ["Schätzung", "Estimate", "Estimation", "Estimación", "Estimativa"],
  temp_delta: ["Kalt vs. Mild: {p} %", "Cold vs. mild: {p}%", "Froid vs doux : {p} %", "Frío vs templado: {p} %", "Frio vs ameno: {p} %"],
  band_freezing: ["< 0 °C", "< 0 °C", "< 0 °C", "< 0 °C", "< 0 °C"],
  band_cold: ["0–8 °C", "0–8 °C", "0–8 °C", "0–8 °C", "0–8 °C"],
  band_cool: ["8–16 °C", "8–16 °C", "8–16 °C", "8–16 °C", "8–16 °C"],
  band_mild: ["16–24 °C", "16–24 °C", "16–24 °C", "16–24 °C", "16–24 °C"],
  band_hot: ["> 24 °C", "> 24 °C", "> 24 °C", "> 24 °C", "> 24 °C"],
  hyg_title: ["Akku-Hygiene (Parkzeit)", "Battery hygiene (parked)", "Hygiène batterie (stationnée)", "Higiene de batería (aparcado)", "Higiene da bateria (parado)"],
  hyg_excellent: ["Sehr gut", "Excellent", "Excellent", "Excelente", "Excelente"],
  hyg_good: ["Gut", "Good", "Bon", "Bueno", "Bom"],
  hyg_fair: ["Beachten", "Watch", "À surveiller", "Atención", "Atenção"],
  hyg_over90: ["> 90 % Ladungen: {n}×", "> 90% charges: {n}×", "Charges > 90 % : {n}×", "Cargas > 90 %: {n}×", "Cargas > 90 %: {n}×"],
  hyg_tile_sub: ["Hygiene {s}/100 · {p} % opt.", "Hygiene {s}/100 · {p}% opt.", "Hygiène {s}/100 · {p} % opt.", "Higiene {s}/100 · {p} % opt.", "Higiene {s}/100 · {p} % opt."],
  rec_title: ["Wiederkehrende Strecken", "Recurring routes", "Trajets récurrents", "Rutas recurrentes", "Percursos recorrentes"],
  rec_sub: ["Sommer vs. Winter", "Summer vs. winter", "Été vs hiver", "Verano vs invierno", "Verão vs inverno"],
  rec_summer: ["Sommer", "Summer", "Été", "Verano", "Verão"],
  rec_winter: ["Winter", "Winter", "Hiver", "Invierno", "Inverno"],
  rec_best: ["Best: {c}", "Best: {c}", "Min : {c}", "Mejor: {c}", "Melhor: {c}"],
  since_chip: ["Ab Laden", "Since Charge", "Depuis charge", "Desde carga", "Desde carga"],
};

function insT(card, key, vars = null) {
  const idx = INS_IDX[card._lang ? card._lang() : "de"] ?? 1;
  let out = INS_TXT[key]?.[idx] ?? INS_TXT[key]?.[1] ?? key;
  if (vars) {
    for (const [k, v] of Object.entries(vars)) out = out.replaceAll(`{${k}}`, String(v ?? ""));
  }
  return out;
}

export const InsightsSheetMixin = (Base) => class extends Base {
  _getChargeInsights() {
    return this._integrationEntry?.charge_insights || null;
  }

  _fmtInsBandLabel(band) {
    if (!band) return "";
    if (this._isFahrenheit && this._isFahrenheit()) {
      const f = (c) => `${Math.round((c * 9) / 5 + 32)} °F`;
      if (band.key === "freezing") return `< ${f(0)}`;
      if (band.key === "cold") return `${f(0)}–${f(8)}`;
      if (band.key === "cool") return `${f(8)}–${f(16)}`;
      if (band.key === "mild") return `${f(16)}–${f(24)}`;
      if (band.key === "hot") return `> ${f(24)}`;
    }
    return insT(this, `band_${band.key}`);
  }

  _fmtInsSpeed(kmh) {
    if (kmh == null || !Number.isFinite(Number(kmh))) return "–";
    return `${Math.round(this._convDist(Number(kmh)))} ${this._speedUnit()}`;
  }

  _fmtInsTemp(tempC) {
    if (tempC == null || !Number.isFinite(Number(tempC))) return "";
    const raw = Number(tempC);
    const val = this._isFahrenheit && this._isFahrenheit() ? (raw * 9) / 5 + 32 : raw;
    return `${Math.round(val)} ${this._tempUnit()}`;
  }

  _renderCycleRowsHtml(rows) {
    if (!Array.isArray(rows) || !rows.length) return "";
    const maxKm = Math.max(20, ...rows.map((r) => Number(r.km) || 0));
    const cUnit = this._consumptionUnitLabel();
    return rows
      .map((r) => {
        const pct = Math.max(8, Math.min(100, Math.round(((Number(r.km) || 0) / maxKm) * 100)));
        const dateLbl = formatShortDate(r.date);
        const rowLbl = Number(r.charge_count) > 1 ? `${dateLbl} · ${r.charge_count}×` : dateLbl;
        const socPart =
          r.soc_start != null && r.soc_end != null
            ? `<span class="ins-cyc-soc">${escHtml(`${Math.round(r.soc_start)}→${Math.round(r.soc_end)}%`)}</span>`
            : "";
        const metaParts = [];
        if (r.real_cons_kwh_100 != null) metaParts.push(`${this._fmtConsumptionVal(r.real_cons_kwh_100)} ${cUnit}`);
        if (r.avg_speed_kmh != null) metaParts.push(this._fmtInsSpeed(r.avg_speed_kmh));
        if (r.avg_temp_c != null) metaParts.push(this._fmtInsTemp(r.avg_temp_c));
        const estPart = r.est_full_range_km != null ? `~${this._fmtDist(r.est_full_range_km, 0)}` : "";
        return `<div class="ins-cyc-row">
          <div class="ins-cyc-top">
            <span class="ins-bar-lbl">${escHtml(rowLbl)}${socPart}</span>
            <span class="ins-bar-val">${escHtml(this._fmtDist(r.km || 0, 0))}</span>
          </div>
          <div class="ins-bar-track"><div class="ins-bar-fill is-learned" style="width:${pct}%;"></div></div>
          <div class="ins-cyc-meta">
            <span>${escHtml(metaParts.join(" · "))}</span>
            <span>${escHtml(estPart)}</span>
          </div>
        </div>`;
      })
      .join("");
  }

  _renderSinceLastChargeCard() {
    const el = this.shadowRoot?.getElementById("sh-bat-since-charge-card");
    if (!el) return;
    const insights = this._getChargeInsights();
    const slc = insights?.since_last_charge;
    if (!slc || !slc.has_data) {
      el.classList.add("hidden");
      return;
    }
    el.classList.remove("hidden");
    const cUnit = this._consumptionUnitLabel();
    const avgMark = this._avgMark();
    const dStr = this._fmtDist(slc.km || 0, slc.km >= 100 ? 0 : 1);
    const consVal = slc.real_cons_kwh_100 != null ? this._fmtConsumptionVal(slc.real_cons_kwh_100) : "–";
    const consHtml = slc.real_cons_kwh_100 != null ? `${escHtml(consVal)}<small> ${escHtml(cUnit)}</small>` : "–";
    const spdStr = this._fmtInsSpeed(slc.avg_speed_kmh);
    const rangeStr = slc.est_full_range_km != null ? `~${this._fmtDist(slc.est_full_range_km, 0)}` : "–";
    const socStr =
      slc.soc_start != null && slc.soc_current != null
        ? `${Math.round(slc.soc_start)}% → ${Math.round(slc.soc_current)}%`
        : "–";
    const daysTxt = slc.days_since >= 0.5 ? insT(this, "days_ago", { d: fmtNum(slc.days_since, 1) }) : insT(this, "today");
    const distSub = `${insT(this, "trips_n", { n: slc.trips_count || 0 })} · ${daysTxt}`;
    const tempPart = slc.avg_temp_c != null ? ` · ${this._fmtInsTemp(slc.avg_temp_c)}` : "";
    const spdSub = `${insT(this, "avg_speed_lbl")}${tempPart}`;

    const hist = Array.isArray(insights?.cycle_history) ? insights.cycle_history : [];
    let histConsNum = 0;
    let histConsDen = 0;
    let histKmSum = 0;
    for (const r of hist) {
      const rKm = Number(r.km) || 0;
      histKmSum += rKm;
      if (r.real_cons_kwh_100 != null && rKm > 0) {
        histConsNum += Number(r.real_cons_kwh_100) * rKm;
        histConsDen += rKm;
      }
    }
    const histAvgCons = histConsDen > 0 ? histConsNum / histConsDen : null;
    const histAvgKm = hist.length > 0 ? histKmSum / hist.length : null;

    let consSub = "–";
    let consSubCls = "";
    if (histAvgCons != null) {
      consSub = `${avgMark} ${this._fmtConsumptionVal(histAvgCons)}`;
      if (slc.real_cons_kwh_100 != null && histAvgCons > 0) {
        const diffPct = ((Number(slc.real_cons_kwh_100) - histAvgCons) / histAvgCons) * 100;
        if (diffPct <= -3) consSubCls = "is-better";
        else if (diffPct >= 3) consSubCls = "is-worse";
      }
    } else if ((Number(slc.climate_kwh) || 0) >= 0.1) {
      consSub = insT(this, "climate_short", { k: fmtNum(slc.climate_kwh, 1) });
    }

    const climFootHtml =
      (Number(slc.climate_kwh) || 0) >= 0.1
        ? `<div class="ins-foot"><span>${escHtml(insT(this, "climate_short", { k: fmtNum(slc.climate_kwh, 1) }))}</span></div>`
        : "";

    const histSumParts = [];
    if (histAvgCons != null) histSumParts.push(`${avgMark} ${this._fmtConsumptionVal(histAvgCons)}`);
    if (histAvgKm != null) histSumParts.push(this._fmtDist(histAvgKm, 0));
    const histHtml = hist.length
      ? `<details class="ins-cyc-hist">
          <summary class="ins-cyc-hist-sum">
            <span class="ins-cyc-hist-l"><ha-icon icon="mdi:history"></ha-icon><span>${escHtml(insT(this, "past_cycles", { n: hist.length }))}</span></span>
            <span class="ins-cyc-hist-r"><span>${escHtml(histSumParts.join(" · "))}</span><ha-icon class="ins-chev" icon="mdi:chevron-down"></ha-icon></span>
          </summary>
          <div class="ins-cyc-list">${this._renderCycleRowsHtml(hist.slice(0, 8))}</div>
        </details>`
      : "";

    el.innerHTML = `
      <div class="ins-head">
        <span class="ins-title"><ha-icon icon="mdi:ev-station"></ha-icon><span>${escHtml(insT(this, "since_title"))}</span></span>
        <span class="ins-badge">${escHtml(socStr)}</span>
      </div>
      ${
        (slc.km || 0) < 0.5
          ? `<div class="sheet-sub" style="margin-top:4px;">${escHtml(insT(this, "since_empty"))}</div>`
          : `<div class="ins-kpis-2x2">
              <div class="ins-kpi"><b>${escHtml(dStr)}</b><span>${escHtml(distSub)}</span></div>
              <div class="ins-kpi"><b>${consHtml}</b><span class="${consSubCls}">${escHtml(consSub)}</span></div>
              <div class="ins-kpi"><b>${escHtml(spdStr)}</b><span>${escHtml(spdSub)}</span></div>
              <div class="ins-kpi"><b>${escHtml(rangeStr)}</b><span>${escHtml(insT(this, "since_range_est"))}</span></div>
            </div>${climFootHtml}`
      }
      ${histHtml}
    `;
  }

  _renderTempRangeCurve() {
    const el = this.shadowRoot?.getElementById("sh-bat-temp-range-card");
    if (!el) return;
    const trc = this._getChargeInsights()?.temp_range_curve;
    if (!trc || !Array.isArray(trc.bands) || !trc.bands.length) {
      el.classList.add("hidden");
      return;
    }
    el.classList.remove("hidden");
    const maxR = Math.max(100, ...trc.bands.map((b) => Number(b.range_100_km) || 0));
    const cUnit = this._consumptionUnitLabel();
    const delta = Number(trc.winter_vs_summer_pct || 0);
    const deltaTxt = `${delta >= 0 ? "+" : ""}${delta}`;
    const rowsHtml = trc.bands
      .map((b) => {
        const pct = Math.max(8, Math.min(100, Math.round(((Number(b.range_100_km) || 0) / maxR) * 100)));
        const isCur = trc.current_temp_band === b.key;
        const srcCls = b.is_learned ? "is-learned" : "is-est";
        return `<div class="ins-bar-row ${isCur ? "is-cur" : ""}">
          <span class="ins-bar-lbl">${escHtml(this._fmtInsBandLabel(b))}</span>
          <div class="ins-bar-track"><div class="ins-bar-fill ${srcCls}" style="width:${pct}%;"></div></div>
          <span class="ins-bar-val">${escHtml(this._fmtDist(b.range_100_km || 0, 0))}</span>
          <span class="ins-bar-sub">${escHtml(this._fmtConsumptionVal(b.cons_kwh_100 || 0))} ${escHtml(cUnit)}</span>
        </div>`;
      })
      .join("");

    el.innerHTML = `
      <div class="ins-head">
        <span class="ins-title"><ha-icon icon="mdi:thermometer-lines"></ha-icon><span>${escHtml(insT(this, "temp_title"))}</span></span>
        <span class="ins-badge ${trc.is_learned ? "is-ok" : ""}">${escHtml(insT(this, trc.is_learned ? "temp_learned" : "temp_est"))}</span>
      </div>
      <div class="ins-bars">${rowsHtml}</div>
      <div class="ins-foot">
        <span>${escHtml(insT(this, "temp_delta", { p: deltaTxt }))}</span>
        <span>${escHtml(trc.current_temp_c != null ? this._fmtInsTemp(trc.current_temp_c) : "")}</span>
      </div>
    `;
  }

  _renderBatteryHygiene() {
    const el = this.shadowRoot?.getElementById("sh-bat-hygiene-card");
    const hyg = this._getChargeInsights()?.battery_hygiene;
    if (!el || !hyg || !hyg.has_data) {
      if (el) el.classList.add("hidden");
      return;
    }
    el.classList.remove("hidden");
    const statusLbl = insT(this, `hyg_${hyg.status || "good"}`);
    const stCls = hyg.status === "excellent" ? "is-ok" : hyg.status === "fair" ? "is-warn" : "";
    el.innerHTML = `
      <div class="ins-head">
        <span class="ins-title"><ha-icon icon="mdi:shield-check-outline"></ha-icon><span>${escHtml(insT(this, "hyg_title"))}</span></span>
        <span class="ins-badge ${stCls}">${escHtml(`${hyg.hygiene_score}/100 · ${statusLbl}`)}</span>
      </div>
      <div class="ins-hyg-bar">
        ${hyg.low_pct > 0 ? `<span class="seg-low" style="width:${hyg.low_pct}%;" title="<20%"></span>` : ""}
        ${hyg.optimal_pct > 0 ? `<span class="seg-opt" style="width:${hyg.optimal_pct}%;" title="20-80%"></span>` : ""}
        ${hyg.high_pct > 0 ? `<span class="seg-high" style="width:${hyg.high_pct}%;" title="80-90%"></span>` : ""}
        ${hyg.very_high_pct > 0 ? `<span class="seg-vhigh" style="width:${hyg.very_high_pct}%;" title=">90%"></span>` : ""}
      </div>
      <div class="ins-hyg-leg">
        <span><i class="dot-low"></i>&lt;20% ${hyg.low_pct}%</span>
        <span><i class="dot-opt"></i>20–80% ${hyg.optimal_pct}%</span>
        <span><i class="dot-high"></i>80–90% ${hyg.high_pct}%</span>
        <span><i class="dot-vhigh"></i>&gt;90% ${hyg.very_high_pct}%</span>
      </div>
      <div class="ins-foot">
        <span>AC ${hyg.ac_share_pct}% · DC ${hyg.dc_share_pct}%</span>
        <span>${escHtml(insT(this, "hyg_over90", { n: hyg.charges_over_90 || 0 }))}</span>
      </div>
    `;

    const cycSub = this.shadowRoot?.getElementById("sh-cycles-tile-sub");
    if (cycSub && hyg.hygiene_score != null) {
      cycSub.textContent = insT(this, "hyg_tile_sub", { s: hyg.hygiene_score, p: hyg.optimal_pct });
    }
  }

  _formatChargeAfterLine(chargeId) {
    const map = this._getChargeInsights()?.by_charge_id;
    const item = map && chargeId ? map[String(chargeId)] : null;
    if (!item || (Number(item.km) || 0) < 2) return "";
    const dStr = this._fmtDist(item.km, item.km >= 100 ? 0 : 1);
    const cStr =
      item.real_cons_kwh_100 != null
        ? `${this._fmtConsumptionVal(item.real_cons_kwh_100)} ${this._consumptionUnitLabel()}`
        : "–";
    return `<div class="ins-after-chip">${escHtml(insT(this, "after_charge", { d: dStr, c: cStr }))}</div>`;
  }

  _renderChargeCyclesAnalysis() {
    const el = this.shadowRoot?.getElementById("sh-cs-cycles-card");
    if (!el) return;
    const list = this._getChargeInsights()?.cycle_history;
    if (!Array.isArray(list) || !list.length) {
      el.classList.add("hidden");
      return;
    }
    el.classList.remove("hidden");
    const top = list.slice(0, 8);
    el.innerHTML = `
      <div class="ins-head">
        <span class="ins-title"><ha-icon icon="mdi:map-marker-distance"></ha-icon><span>${escHtml(insT(this, "cycles_title"))}</span></span>
        <span class="ins-badge">${escHtml(String(top.length))}×</span>
      </div>
      <div class="sheet-sub" style="margin-bottom:6px;">${escHtml(insT(this, "cycles_sub"))}</div>
      <div class="ins-cyc-list">${this._renderCycleRowsHtml(top)}</div>
    `;
  }

  _renderRecurringRoutesCard() {
    const el = this.shadowRoot?.getElementById("sh-st-recurring-card");
    if (!el) return;
    const routes = this._getChargeInsights()?.recurring_routes;
    if (!Array.isArray(routes) || !routes.length) {
      el.classList.add("hidden");
      return;
    }
    el.classList.remove("hidden");
    const cUnit = this._consumptionUnitLabel();
    const rows = routes
      .map((r) => {
        const seasonPart =
          r.summer_cons != null && r.winter_cons != null
            ? `<span class="ins-badge ${r.season_delta_pct > 15 ? "is-warn" : ""}">${escHtml(
                `${insT(this, "rec_summer")} ${this._fmtConsumptionVal(r.summer_cons)} · ${insT(this, "rec_winter")} ${this._fmtConsumptionVal(r.winter_cons)}`
              )}</span>`
            : `<span class="ins-badge">${escHtml(insT(this, "rec_best", { c: `${this._fmtConsumptionVal(r.best_cons)} ${cUnit}` }))}</span>`;
        return `<div class="ins-route-row">
          <div class="ins-route-top">
            <span class="ins-route-lbl">${escHtml(r.label)}</span>
            <b>${escHtml(this._fmtConsumptionVal(r.avg_cons))} ${escHtml(cUnit)}</b>
          </div>
          <div class="ins-route-sub">
            <span>${escHtml(`${r.count}× · ${this._fmtDist(r.avg_km, 1)}`)}</span>
            ${seasonPart}
          </div>
        </div>`;
      })
      .join("");
    el.innerHTML = `
      <summary class="ins-rec-summary">
        <span class="ins-title"><ha-icon icon="mdi:repeat"></ha-icon><span>${escHtml(insT(this, "rec_title"))}</span></span>
        <span class="ins-badge">${escHtml(`${routes.length} · ${insT(this, "rec_sub")}`)}</span>
      </summary>
      <div class="ins-route-list">${rows}</div>
    `;
  }
};
