import { KM_PER_MILE } from "../constants.js";
import { fmtNum, formatDeDate } from "../helpers/format.js";

export const TripScoreSheetMixin = (Base) => class extends Base {

  _scoreColorHex(score) {
    const s = Number(score);
    if (!Number.isFinite(s)) return "var(--ev-muted)";
    if (s >= 80) return "#34E887";
    if (s >= 65) return "#38bdf8";
    if (s >= 45) return "#f59e0b";
    return "#ef4444";
  }

  _scoreBadgeHtml(score, conf = "") {
    if (conf === "low" || !Number.isFinite(Number(score))) {
      if (conf === "low") {
        const isDe = this._lang() === "de";
        const tip = isDe ? "Datenlage zu ungenau für Einzel-Score" : "Insufficient data quality for single-trip score";
        return `<span class="eff-mini-badge" style="color:var(--ev-muted);border-color:color-mix(in srgb, #ef4444 45%, transparent);background:color-mix(in srgb, #ef4444 10%, transparent);" title="${tip}"><span class="eff-traffic-dot red"></span>–</span>`;
      }
      return "";
    }
    const s = Math.max(1, Math.min(100, Math.round(Number(score))));
    const col = this._scoreColorHex(s);
    const dotCls = conf === "high" ? "green" : conf === "medium" ? "yellow" : "";
    const dotHtml = dotCls ? `<span class="eff-traffic-dot ${dotCls}"></span>` : "";
    const approx = conf === "medium" ? "~" : "";
    return `<span class="eff-mini-badge" style="color:${col};border-color:color-mix(in srgb, ${col} 42%, transparent);background:color-mix(in srgb, ${col} 12%, transparent);" title="Effizienz-Score ${s}/100">${dotHtml}${approx}${s}</span>`;
  }

  async _toggleWinterTiresFromUi() {
    const cur = Boolean(this._integrationEntry?.settings?.winter_tires);
    const next = !cur;
    if (this._hass && typeof this._hass.callWS === "function" && this._integrationEntry?.entry_id) {
      try {
        const res = await this._hass.callWS({
          type: "ev_cockpit/set_winter_tires",
          entry_id: this._integrationEntry.entry_id,
          enabled: next,
        });
        if (res?.saved && this._integrationEntry) {
          if (this._integrationEntry.settings) this._integrationEntry.settings.winter_tires = Boolean(res.winter_tires);
          if (res.efficiency) this._integrationEntry.efficiency = res.efficiency;
          if (Array.isArray(res.trips)) {
            this._integrationTrips = res.trips.map((r) => this._normalizeTrip(r)).sort((a, b) => (b.ts || 0) - (a.ts || 0));
            this._rebuildMergedData();
            if (this._selectedTrip) {
              const sid = String(this._selectedTrip.id || this._selectedTrip.ts || "");
              const fresh = this._trips.find((x) => String(x.id || x.ts || "") === sid);
              if (fresh) this._selectedTrip = fresh;
            }
          }
          this._updateValues();
          this._renderOpenSheets();
          return;
        }
      } catch (err) {
        console.warn("[ev-hero-card] set_winter_tires failed:", err);
      }
    }
    const swId = this._eff("winter_tires_switch");
    if (swId) this._toggleEntity(swId);
  }

  async _applyRetroactiveWinterTiresFromUi() {
    const root = this.shadowRoot;
    const isDe = this._lang() === "de";
    const modeSel = root?.getElementById("st-winter-retro-mode");
    const sinceInp = root?.getElementById("st-winter-retro-since");
    const untilInp = root?.getElementById("st-winter-retro-until");
    const sinceDate = String(sinceInp?.value || "").trim();
    const untilDate = String(untilInp?.value || "").trim();
    const enabled = (modeSel?.value || "winter") === "winter";
    if (!sinceDate) {
      this._winterRetroFeedback = isDe ? "Bitte zuerst ein Startdatum wählen." : "Please pick a start date first.";
      this._renderStatsEfficiencyCard();
      return;
    }
    if (!this._hass || typeof this._hass.callWS !== "function" || !this._integrationEntry?.entry_id) {
      this._winterRetroFeedback = isDe ? "Nur mit EV-Cockpit-Integration verfügbar." : "Requires EV Cockpit integration.";
      this._renderStatsEfficiencyCard();
      return;
    }
    let res = null;
    try {
      res = await this._hass.callWS({
        type: "ev_cockpit/set_winter_tires",
        entry_id: this._integrationEntry.entry_id,
        enabled,
        since_date: sinceDate,
        until_date: untilDate,
      });
    } catch (err) {
      console.warn("[ev-hero-card] retroactive set_winter_tires WS failed:", err);
      this._winterRetroFeedback = isDe ? "Speichern fehlgeschlagen." : "Update failed.";
      this._renderStatsEfficiencyCard();
      return;
    }
    if (res?.saved && this._integrationEntry) {
      if (this._integrationEntry.settings) this._integrationEntry.settings.winter_tires = Boolean(res.winter_tires);
      if (res.efficiency) this._integrationEntry.efficiency = res.efficiency;
      if (Array.isArray(res.trips)) {
        this._integrationTrips = res.trips.map((r) => this._normalizeTrip(r)).sort((a, b) => (b.ts || 0) - (a.ts || 0));
        this._rebuildMergedData();
        if (this._selectedTrip) {
          const sid = String(this._selectedTrip.id || this._selectedTrip.ts || "");
          const fresh = this._trips.find((x) => String(x.id || x.ts || "") === sid);
          if (fresh) this._selectedTrip = fresh;
        }
      }
      const cnt = Number(res.updated_trips || 0);
      const lbl = enabled ? (isDe ? "Winterreifen" : "Winter tires") : (isDe ? "Sommerreifen" : "Summer tires");
      const rangeStr = untilDate ? `${formatDeDate(sinceDate)} – ${formatDeDate(untilDate)}` : `${isDe ? "ab" : "since"} ${formatDeDate(sinceDate)}`;
      this._winterRetroFeedback = isDe
        ? `✓ ${cnt} Fahrt(en) ${rangeStr} auf ${lbl} umgestellt & neu berechnet`
        : `✓ Updated ${cnt} trip(s) (${rangeStr}) to ${lbl} & recalculated`;
      try {
        this._updateValues();
        this._renderOpenSheets();
      } catch (uiErr) {
        console.warn("[ev-hero-card] UI refresh after winter tire save:", uiErr);
        this._renderStatsEfficiencyCard();
      }
    }
  }

  async _triggerWeatherBackfillFromUi(force = false) {
    if (this._weatherBackfillBusy) return;
    const isDe = this._lang() === "de";
    if (!this._hass || typeof this._hass.callWS !== "function" || !this._integrationEntry?.entry_id) return;
    this._weatherBackfillBusy = true;
    this._weatherBackfillFeedback = isDe ? "Lade historische Wetterdaten (Temp, Wind, Regen)…" : "Fetching historical weather (temp, wind, rain)…";
    this._renderStatsEfficiencyCard();
    let res = null;
    try {
      res = await this._hass.callWS({
        type: "ev_cockpit/backfill_weather",
        entry_id: this._integrationEntry.entry_id,
        force: Boolean(force),
      });
    } catch (err) {
      console.warn("[ev-hero-card] backfill_weather failed:", err);
      this._weatherBackfillBusy = false;
      this._weatherBackfillFeedback = isDe ? "Wetterabruf fehlgeschlagen (Open-Meteo nicht erreichbar?)." : "Weather backfill failed.";
      this._renderStatsEfficiencyCard();
      return;
    }
    this._weatherBackfillBusy = false;
    if (res?.done && this._integrationEntry) {
      if (res.efficiency) this._integrationEntry.efficiency = res.efficiency;
      if (Array.isArray(res.trips)) {
        this._integrationTrips = res.trips.map((r) => this._normalizeTrip(r)).sort((a, b) => (b.ts || 0) - (a.ts || 0));
        this._rebuildMergedData();
        if (this._selectedTrip) {
          const sid = String(this._selectedTrip.id || this._selectedTrip.ts || "");
          const fresh = this._trips.find((x) => String(x.id || x.ts || "") === sid);
          if (fresh) this._selectedTrip = fresh;
        }
      }
      const upd = Number(res.updated || 0);
      this._weatherBackfillFeedback = upd > 0
        ? (isDe ? `✓ Wetter (Temp, Wind, Regen/Schnee) für ${upd} Fahrt(en) nachgeladen & Scores aktualisiert` : `✓ Backfilled weather for ${upd} trip(s) & updated scores`)
        : (isDe ? "✓ Alle Fahrten haben bereits aktuelle Wetterdaten." : "✓ All trips already have weather data.");
      try {
        this._updateValues();
        this._renderOpenSheets();
      } catch (uiErr) {
        console.warn("[ev-hero-card] UI refresh after weather backfill:", uiErr);
        this._renderStatsEfficiencyCard();
      }
    }
  }

  async _toggleSingleTripWinterTires(trip) {
    if (!trip || !this._hass || typeof this._hass.callWS !== "function" || !this._integrationEntry?.entry_id) return;
    const tid = String(trip.id || trip.ts || "");
    if (!tid) return;
    const nextVal = !Boolean(trip.winterTires);
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/update_trip_meta",
        entry_id: this._integrationEntry.entry_id,
        trip_id: tid,
        winter_tires: nextVal,
      });
      if (res?.updated && this._integrationEntry) {
        if (res.efficiency) this._integrationEntry.efficiency = res.efficiency;
        if (Array.isArray(res.trips)) {
          this._integrationTrips = res.trips.map((r) => this._normalizeTrip(r)).sort((a, b) => (b.ts || 0) - (a.ts || 0));
          this._rebuildMergedData();
          const fresh = this._trips.find((x) => String(x.id || x.ts || "") === tid);
          if (fresh) this._selectedTrip = fresh;
        }
        this._updateValues();
        this._renderOpenSheets();
      }
    } catch (err) {
      console.warn("[ev-hero-card] toggle trip winter_tires failed:", err);
    }
  }

  _formatLowConfidenceReason(t, det, isDe) {
    const reason = String(det?.confidenceReason || "");
    const distStr = this._fmtDist(Number(t?.km || 0), 1);
    const unc = Number.isFinite(Number(det?.socUncertaintyKwh100)) ? fmtNum(Number(det.socUncertaintyKwh100), 1) : null;
    const cUnit = this._consumptionUnitLabel();
    if (reason === "too_short_no_obd") {
      return isDe
        ? `Zu kurz für Einzel-Score: ${distStr} bei 1-%-SoC-Auflösung (${unc ? `±${unc} ${cUnit} Unschärfe, ` : ""}Gelb ab 20 km, Grün ab 45 km). Fließt gebündelt im Entlade-Block in den Gesamt-Score ein.`
        : `Too short for single score: ${distStr} with 1% SoC steps (${unc ? `±${unc} ${cUnit} noise, ` : ""}Yellow ≥ ${this._fmtDist(20, 0)}, Green ≥ ${this._fmtDist(45, 0)}). Bundled into a discharge block for the overall score.`;
    }
    if (reason === "no_soc_drop") {
      return isDe
        ? `Kein 1-%-SoC-Sprung während dieser Kurzfahrt erfasst. Fließt gebündelt mit benachbarten Fahrten im Entlade-Block in den Gesamt-Score ein.`
        : `No 1% SoC drop recorded during this short trip. Bundled with adjacent trips into a discharge block for the overall score.`;
    }
    if (reason === "too_short_obd") {
      return isDe
        ? `Strecke (${distStr}) zu kurz für einen Einzel-Score – fließt gebündelt im Entlade-Block in den Gesamt-Score ein.`
        : `Trip (${distStr}) too short for a single score — bundled into a discharge block for the overall score.`;
    }
    return isDe
      ? `Datenlage für diese Fahrt zu ungenau (unplausible oder fehlende Verbrauchs-/SoC-Werte).`
      : `Data quality too poor for this trip (missing or implausible SoC/consumption values).`;
  }

  _buildTripWeatherPills(t, det, isDe) {
    const out = [];
    if (Number.isFinite(t.ambientTempC)) {
      const dispT = this._isFahrenheit() ? (t.ambientTempC * 9) / 5 + 32 : t.ambientTempC;
      const srcTag = t.weatherSource === "vehicle_sensor" ? (isDe ? "Auto" : "Car") : "GPS";
      const tf = Number(det?.tempFactor);
      const tPct = Number.isFinite(tf) && Math.abs(tf - 1) >= 0.015 ? ` (${tf > 1 ? "+" : ""}${Math.round((tf - 1) * 100)} %)` : "";
      out.push(`<span class="eff-ctx-pill">${this._ico("mdi:thermometer", "tone-climate")}${this._fmtTemp(dispT)} · ${srcTag}${tPct}</span>`);
    }

    // Graduated rain / snow / damp surface pill
    const pType = String(det?.precipType || t.precipType || (t.isWet ? "rain" : "dry"));
    const pf = Number(det?.precipFactor ?? det?.wetFactor);
    const pPct = Number.isFinite(pf) && pf > 1.005 ? ` (+${Math.round((pf - 1) * 100)} %)` : "";
    if (pType === "heavy_snow") {
      out.push(`<span class="eff-ctx-pill">${this._ico("mdi:weather-snowy-heavy", "tone-climate")}${isDe ? `Starker Schnee${pPct}` : `Heavy snow${pPct}`}</span>`);
    } else if (pType === "snow") {
      out.push(`<span class="eff-ctx-pill">${this._ico("mdi:weather-snowy", "tone-climate")}${isDe ? `Schnee${pPct}` : `Snow${pPct}`}</span>`);
    } else if (pType === "heavy_rain") {
      out.push(`<span class="eff-ctx-pill">${this._ico("mdi:weather-pouring", "tone-climate")}${isDe ? `Starkregen${pPct}` : `Heavy rain${pPct}`}</span>`);
    } else if (pType === "rain") {
      out.push(`<span class="eff-ctx-pill">${this._ico("mdi:weather-rainy", "tone-climate")}${isDe ? `Regen${pPct}` : `Rain${pPct}`}</span>`);
    } else if (pType === "damp" || t.isWet) {
      out.push(`<span class="eff-ctx-pill">${this._ico("mdi:water-outline", "tone-climate")}${isDe ? `Feucht${pPct}` : `Damp${pPct}`}</span>`);
    }

    // Directional wind pill (Headwind / Tailwind / Crosswind)
    const hw = Number.isFinite(Number(det?.headwindKmh)) ? Number(det.headwindKmh) : (Number.isFinite(t.headwindKmh) ? t.headwindKmh : null);
    const cw = Number.isFinite(Number(det?.crosswindKmh)) ? Number(det.crosswindKmh) : (Number.isFinite(t.crosswindKmh) ? t.crosswindKmh : null);
    const wspd = Number.isFinite(Number(det?.windSpeedKmh)) ? Number(det.windSpeedKmh) : (Number.isFinite(t.windSpeedKmh) ? t.windSpeedKmh : null);
    const wf = Number(det?.windFactor);
    const wPct = Number.isFinite(wf) && Math.abs(wf - 1) >= 0.01 ? ` (${wf > 1 ? "+" : ""}${Math.round((wf - 1) * 100)} %)` : "";
    const sUnit = this._speedUnit();
    const convSpd = (v) => Math.round(this._isImperialDist() ? v / KM_PER_MILE : v);

    if (hw !== null && Math.abs(hw) >= 4) {
      const lbl = hw > 0 ? (isDe ? "Gegenwind" : "Headwind") : (isDe ? "Rückenwind" : "Tailwind");
      const sign = hw > 0 ? "+" : "-";
      out.push(`<span class="eff-ctx-pill">${this._ico("mdi:weather-windy", "tone-climate")}${sign}${convSpd(Math.abs(hw))} ${sUnit} ${lbl}${wPct}</span>`);
    } else if (cw !== null && cw >= 10) {
      out.push(`<span class="eff-ctx-pill">${this._ico("mdi:weather-windy", "tone-climate")}${convSpd(cw)} ${sUnit} ${isDe ? "Seitenwind" : "Crosswind"}${wPct}</span>`);
    } else if (wspd !== null && wspd >= 12) {
      out.push(`<span class="eff-ctx-pill">${this._ico("mdi:weather-windy", "tone-climate")}${isDe ? "Wind" : "Wind"} ${convSpd(wspd)} ${sUnit}${wPct}</span>`);
    }
    return out;
  }

  _syncTdBentoLayout() {
    const root = this.shadowRoot;
    const row = root.getElementById("td-bento-row");
    const sTile = root.getElementById("td-score-tile");
    const mTile = root.getElementById("td-meta-open-btn");
    if (!row || !sTile || !mTile) return;
    const sVis = !sTile.classList.contains("hidden");
    const mVis = !mTile.classList.contains("hidden");
    row.classList.toggle("hidden", !sVis && !mVis);
    sTile.classList.toggle("st-bento-span2", sVis && !mVis);
    mTile.classList.toggle("st-bento-span2", mVis && !sVis);
  }

  _renderTripScoreCard(t) {
    const root = this.shadowRoot;
    const card = root.getElementById("td-score-card");
    const sTile = root.getElementById("td-score-tile");
    const sKicker = root.getElementById("td-score-tile-kicker");
    const sPill = root.getElementById("td-score-tile-pill");
    const sSub = root.getElementById("td-score-tile-sub");
    const sTeaser = root.getElementById("td-score-savings-teaser");
    if (!card && !sTile) return;
    const sc = Number.isFinite(t?.efficiencyScore) ? Math.round(t.efficiencyScore) : null;
    const det = t?.scoreDetails || {};
    const cUnit = this._consumptionUnitLabel();
    if (sc === null && t?.scoreConfidence !== "low") {
      if (card) card.classList.add("hidden");
      if (sTile) sTile.classList.add("hidden");
      this._syncTdBentoLayout();
      return;
    }
    if (card) card.classList.remove("hidden");
    if (sTile) sTile.classList.remove("hidden");

    const ringEl = root.getElementById("td-score-ring");
    const titleEl = root.getElementById("td-score-title");
    const subEl = root.getElementById("td-score-sub");
    const pillsEl = root.getElementById("td-score-pills");
    const tipsEl = root.getElementById("td-score-tips");
    const isDe = this._lang() === "de";
    const canEditTripWt = Boolean(this._hass && typeof this._hass.callWS === "function" && this._integrationEntry?.entry_id && (t?.id || t?.ts));

    const buildTirePill = () => {
      const cls = canEditTripWt ? "eff-ctx-pill clickable" : "eff-ctx-pill";
      const tip = canEditTripWt
        ? (isDe ? "Antippen zum rückwirkenden Umschalten (Sommer/Winter)" : "Tap to toggle Summer/Winter for this trip")
        : "";
      const txt = t.winterTires
        ? `${this._ico("mdi:snowflake", "tone-climate")}${isDe ? "Winterreifen" : "Winter tires"}`
        : `${this._ico("mdi:white-balance-sunny", "tone-warn")}${isDe ? "Sommerreifen" : "Summer tires"}`;
      return `<span class="${cls}" ${canEditTripWt ? 'data-toggle-trip-winter="1"' : ""} title="${tip}">${txt}</span>`;
    };

    const renderTipsHtml = () => {
      if (!tipsEl) return;
      let tips = Array.isArray(det.suggestions) ? [...det.suggestions] : [];
      if (!tips.length && sc !== null && t?.scoreConfidence !== "low") {
        const actCVal = Number.isFinite(det.actualAdjCons) ? det.actualAdjCons : t.consumption;
        const expCVal = Number.isFinite(det.expectedCons) ? det.expectedCons : t.scoreExpectedCons;
        const tKm = Number(t.km) || 0;
        const pKwh = Number(t.batteryPricePerKwh) || this._getFallbackPricePerKwh();
        if (Number.isFinite(t.maxSpeedKmh) && t.maxSpeedKmh > 120.5) {
          tips.push({
            kind: "speed_ok",
            titleDe: `Was-wäre-wenn (> 120 km/h): Kurzspitze ${Math.round(t.maxSpeedKmh)} km/h`,
            titleEn: `What-if (> ${this._isImperialDist() ? "75 mph" : "120 km/h"}): brief peak ${Math.round(this._convDist(t.maxSpeedKmh))} ${this._speedUnit()}`,
            detailDe: `Nur kurze Spitze bis ${Math.round(t.maxSpeedKmh)} km/h, aber keine längeren Abschnitte > 120 km/h im Profil – ein 120-km/h-Limit hätte kaum Energie gespart.`,
            detailEn: `Only a brief peak of ${Math.round(this._convDist(t.maxSpeedKmh))} ${this._speedUnit()} with no sustained > ${this._isImperialDist() ? "75 mph" : "120 km/h"} segments — capping at ${this._isImperialDist() ? "75 mph" : "120 km/h"} would have saved negligible energy.`,
          });
        }
        if (Number.isFinite(actCVal) && Number.isFinite(expCVal) && expCVal > 1 && actCVal > expCVal * 1.03 && tKm >= 5) {
          const exKwh = Math.round((((actCVal - expCVal) * tKm) / 100) * 100) / 100;
          const exCost = this._fmtMoney(exKwh * pKwh, 2);
          const dPct = Math.round(((actCVal / expCVal) - 1) * 100);
          if (exKwh >= 0.15) {
            tips.push({
              kind: "consumption_gap",
              titleDe: `Einsparpotenzial: +${dPct} % über Soll-Verbrauch`,
              titleEn: `Savings potential: +${dPct}% above expected`,
              detailDe: `Mit Soll-Verbrauch (${this._fmtConsumptionVal(expCVal)} ${cUnit}) hättest du ~${fmtNum(exKwh, 2)} kWh (${exCost}) gespart – ohne Zeitverlust (+0 Min), z. B. durch sanfteres Beschleunigen, längeres Ausrollen/Rekuperieren oder moderatere Heizung.`,
              detailEn: `Reaching expected consumption (${this._fmtConsumptionVal(expCVal)} ${cUnit}) would have saved ~${fmtNum(exKwh, 2)} kWh (${exCost}) with +0 min delay via smoother acceleration, coasting/regen, or lower HVAC load.`,
            });
          }
        } else if (sc >= 75) {
          tips.push({
            kind: "great_efficiency",
            titleDe: sc >= 85 ? "Sehr effiziente Fahrweise" : "Effizient im Soll (≤ 120 km/h)",
            titleEn: sc >= 85 ? "Very efficient driving" : `On target (≤ ${this._isImperialDist() ? "75 mph" : "120 km/h"})`,
            detailDe: "Kaum Einsparpotenzial – alle Abschnitte lagen im effizienten Bereich.",
            detailEn: "Minimal savings left — all segments were driven efficiently.",
          });
        }
      }
      if (!tips.length) {
        tipsEl.innerHTML = "";
        tipsEl.classList.add("hidden");
        return;
      }
      tipsEl.classList.remove("hidden");
      tipsEl.innerHTML = tips
        .map((tip) => {
          const kind = String(tip.kind || "speed_cap");
          const ico =
            kind === "time_balance"
              ? this._ico("mdi:lightning-bolt", "tone-accent")
              : kind === "smoothness"
              ? this._ico("mdi:waves", "tone-climate")
              : kind === "great_efficiency"
              ? this._ico("mdi:check-circle-outline", "tone-accent")
              : kind === "speed_ok"
              ? this._ico("mdi:highway", "tone-muted")
              : kind === "consumption_gap"
              ? this._ico("mdi:trending-down", "tone-warn")
              : this._ico("mdi:lightbulb-outline", "tone-warn");
          const title = this._localizeMetricText(isDe ? (tip.titleDe || tip.titleEn || "") : (tip.titleEn || tip.titleDe || ""));
          const detail = this._localizeMetricText(isDe ? (tip.detailDe || tip.detailEn || "") : (tip.detailEn || tip.detailDe || ""));
          return `
            <div class="eff-tip-item kind-${kind}">
              <div class="eff-tip-title">${ico} ${title}</div>
              <div class="eff-tip-body">${detail}</div>
            </div>
          `;
        })
        .join("");
      return tips;
    };

    const updateCompactScoreTile = (isLow, tipsList = []) => {
      if (!sTile) return;
      if (sKicker) sKicker.textContent = isDe ? "Effizienz" : "Efficiency";
      if (isLow) {
        if (sPill) {
          sPill.classList.remove("hidden");
          sPill.style.color = "#ef4444";
          sPill.textContent = isDe ? "Block" : "Block";
        }
        if (sSub) sSub.textContent = isDe ? "Kein Einzel-Score" : "No single score";
        if (sTeaser) {
          sTeaser.classList.remove("is-warn");
          sTeaser.classList.add("is-muted");
          const rsn = String(det?.confidenceReason || "");
          sTeaser.innerHTML =
            rsn === "too_short_no_obd" || rsn === "no_soc_drop" || rsn === "too_short_obd"
              ? `${this._ico("mdi:package-variant-closed", "tone-muted")}${isDe ? "Fließt im Entlade-Block ein" : "Counted via discharge block"}`
              : `${this._ico("mdi:information-outline", "tone-muted")}${isDe ? "Details &amp; Wetter ansehen" : "View details &amp; weather"}`;
        }
        this._syncTdBentoLayout();
        return;
      }
      const colTile = this._scoreColorHex(sc);
      if (sPill) {
        sPill.classList.remove("hidden");
        sPill.style.color = colTile;
        sPill.textContent = `${sc} / 100`;
      }
      const actT = Number.isFinite(det.actualAdjCons) ? det.actualAdjCons : t.consumption;
      const expT = Number.isFinite(det.expectedCons) ? det.expectedCons : t.scoreExpectedCons;
      if (sSub) {
        if (Number.isFinite(actT) && Number.isFinite(expT) && expT > 0) {
          sSub.textContent = isDe
            ? `${this._fmtConsumptionVal(actT)} vs. Soll ${this._fmtConsumptionVal(expT)}`
            : `${this._fmtConsumptionVal(actT)} vs. Exp. ${this._fmtConsumptionVal(expT)}`;
        } else {
          sSub.textContent = isDe ? "Score-Details & Wetter" : "Score details & weather";
        }
      }
      if (sTeaser) {
        sTeaser.classList.remove("is-warn", "is-muted");
        const pKwhT = Number(t.batteryPricePerKwh) || this._getFallbackPricePerKwh();
        const tKmT = Number(t.km) || 0;
        const speedTip = (tipsList || []).find((x) => x.kind === "speed_cap" || x.kind === "time_balance");
        const gapTip = (tipsList || []).find((x) => x.kind === "consumption_gap");
        const okTip = (tipsList || []).find((x) => x.kind === "great_efficiency");
        const rawSpeedTxt = speedTip ? this._localizeMetricText(isDe ? (speedTip.detailDe || speedTip.titleDe || "") : (speedTip.detailEn || speedTip.titleEn || "")) : "";
        const kwhMatch = rawSpeedTxt.match(/(-?\d+[.,]\d+)\s*kWh/i);
        const eurMatch = rawSpeedTxt.match(/\(([^)]*[€$£][^)]*)\)/);

        if (speedTip && kwhMatch) {
          const kStr = kwhMatch[1].replace("-", "");
          const mPart = eurMatch ? ` (${eurMatch[1]})` : "";
          sTeaser.classList.add("is-warn");
          sTeaser.innerHTML = `${this._ico("mdi:lightbulb-outline", "tone-warn")}-${this._escXml(kStr)} kWh${this._escXml(mPart)} ${isDe ? "bei ≤ 120" : "at ≤ 120"}`;
        } else if (Number.isFinite(actT) && Number.isFinite(expT) && expT > 1 && actT > expT * 1.03 && tKmT >= 5) {
          const exK = Math.round((((actT - expT) * tKmT) / 100) * 100) / 100;
          if (exK >= 0.15) {
            sTeaser.classList.add("is-warn");
            sTeaser.innerHTML = `${this._ico("mdi:trending-down", "tone-warn")}~${fmtNum(exK, 1)} kWh (${this._escXml(this._fmtMoney(exK * pKwhT, 2))}) ${isDe ? "sparbar" : "savable"}`;
          } else {
            sTeaser.innerHTML = `${this._ico("mdi:check-circle-outline", "tone-accent")}${isDe ? "Effizient · kaum Potenzial" : "Efficient · minimal left"}`;
          }
        } else if (gapTip) {
          sTeaser.classList.add("is-warn");
          sTeaser.innerHTML = `${this._ico("mdi:trending-down", "tone-warn")}${isDe ? "Einsparpotenzial anzeigen" : "View savings potential"}`;
        } else if (okTip || sc >= 80) {
          sTeaser.innerHTML = `${this._ico("mdi:check-circle-outline", "tone-accent")}${isDe ? "Sehr effizient (im Soll)" : "Very efficient (on target)"}`;
        } else {
          sTeaser.classList.add("is-muted");
          sTeaser.innerHTML = `${this._ico("mdi:information-outline", "tone-muted")}${isDe ? "Tipps &amp; Wetter öffnen" : "View tips &amp; weather"}`;
        }
      }
      this._syncTdBentoLayout();
    };

    if (sc === null || t?.scoreConfidence === "low") {
      if (ringEl) {
        ringEl.textContent = "–";
        ringEl.style.borderColor = "color-mix(in srgb, #ef4444 55%, var(--ev-border))";
        ringEl.style.color = "var(--ev-muted)";
      }
      if (titleEl) {
        titleEl.innerHTML = `<span class="eff-traffic-dot red"></span>${isDe ? "Datenlage zu ungenau · Kein Einzel-Score" : "Low data quality · Score hidden"}`;
      }
      if (subEl) subEl.textContent = this._formatLowConfidenceReason(t, det, isDe);
      if (pillsEl) {
        const lowPills = [...this._buildTripWeatherPills(t, det, isDe), buildTirePill()];
        pillsEl.innerHTML = lowPills.join("");
        pillsEl.querySelectorAll("[data-toggle-trip-winter]").forEach((el) => {
          el.addEventListener("click", (e) => {
            e.stopPropagation();
            this._toggleSingleTripWinterTires(t);
          });
        });
      }
      const lowTips = renderTipsHtml() || [];
      updateCompactScoreTile(true, lowTips);
      return;
    }

    const col = this._scoreColorHex(sc);
    if (ringEl) {
      ringEl.textContent = String(sc);
      ringEl.style.borderColor = col;
      ringEl.style.color = col;
    }

    const dotCls = t.scoreConfidence === "high" ? "green" : "yellow";
    const unc = Number.isFinite(Number(det.socUncertaintyKwh100)) ? fmtNum(Number(det.socUncertaintyKwh100), 1) : null;
    const isMergedCtx = String(det.confidenceReason || "") === "merged_parent_context";
    const confLbl =
      t.scoreConfidence === "high"
        ? (isDe ? "Hohe Datenqualität" : "High data quality")
        : isMergedCtx
        ? (isDe ? "Verbundene Fahrt · Etappen-Score" : "Merged trip · leg score")
        : (isDe ? `Mittlere Datenqualität${unc ? ` (±${unc} ${cUnit})` : ""}` : `Medium data quality${unc ? ` (±${unc} ${cUnit})` : ""}`);
    const modeLbl =
      t.scoreMode === "hybrid"
        ? (isDe ? "Hybrid (Verbrauch + Fahrstil)" : "Hybrid (Energy + Style)")
        : (isDe ? "Effizienz" : "Efficiency");

    if (titleEl) titleEl.innerHTML = `<span class="eff-traffic-dot ${dotCls}"></span>${modeLbl} · ${confLbl}`;

    const actC = Number.isFinite(det.actualAdjCons) ? det.actualAdjCons : t.consumption;
    const expC = Number.isFinite(det.expectedCons) ? det.expectedCons : t.scoreExpectedCons;
    if (subEl) {
      if (Number.isFinite(actC) && Number.isFinite(expC) && expC > 0) {
        const diffPct = Math.round(((actC / expC) - 1) * 100);
        const sign = diffPct > 0 ? `+${diffPct}%` : `${diffPct}%`;
        subEl.textContent = isDe
          ? `Ist ${this._fmtConsumptionVal(actC)} vs. Soll ${this._fmtConsumptionVal(expC)} ${cUnit} (${sign})`
          : `Actual ${this._fmtConsumptionVal(actC)} vs. Expected ${this._fmtConsumptionVal(expC)} ${cUnit} (${sign})`;
      } else {
        subEl.textContent = "";
      }
    }

    const pillsHtml = [...this._buildTripWeatherPills(t, det, isDe), buildTirePill()];
    if (det.motorwayZone === "optimal_corridor" && det.vCapKmh) {
      pillsHtml.push(`<span class="eff-ctx-pill">${this._ico("mdi:highway", "tone-muted")}${isDe ? `Reisetempo ≤ ${det.vCapKmh} km/h (straffrei)` : this._t("cruise_no_penalty", { v: `${Math.round(this._convDist(Number(det.vCapKmh)))} ${this._speedUnit()}` })}</span>`);
    } else if (det.motorwayZone === "above_v_opt" && det.vCapKmh) {
      pillsHtml.push(`<span class="eff-ctx-pill">${this._ico("mdi:lightning-bolt", "tone-warn")}${isDe ? `> Ideal-Tempo (${det.vCapKmh} km/h)` : this._t("above_opt_speed", { v: `${Math.round(this._convDist(Number(det.vCapKmh)))} ${this._speedUnit()}` })}</span>`);
    }
    if (Number.isFinite(det.styleScore)) {
      pillsHtml.push(`<span class="eff-ctx-pill">${this._ico("mdi:target", "tone-accent")}${isDe ? `Fahrstil ${det.styleScore}/100` : `Style ${det.styleScore}/100`}</span>`);
    }
    if (pillsEl) {
      pillsEl.innerHTML = pillsHtml.join("");
      pillsEl.querySelectorAll("[data-toggle-trip-winter]").forEach((el) => {
        el.addEventListener("click", (e) => {
          e.stopPropagation();
          this._toggleSingleTripWinterTires(t);
        });
      });
    }
    const hiTips = renderTipsHtml() || [];
    updateCompactScoreTile(false, hiTips);
  }

  _renderSpeedAndOptimalCard() {
    const root = this.shadowRoot;
    const card = root?.getElementById("st-speed-opt-card");
    const expBtn = root?.getElementById("st-opt-expand-btn");
    if (!card && !expBtn) return;
    const isDe = this._lang() === "de";
    const cUnit = this._consumptionUnitLabel();
    const sUnit = this._speedUnit();
    const cap = this._getCapacityKwh();
    const eff = this._integrationEntry?.efficiency || {};

    // 1. Physics baseline curve anchored to vehicle profile (20 °C real-world references)
    const rRural = Number.isFinite(Number(eff.ref_rural)) ? Number(eff.ref_rural) : 16.5;
    const rMw130 = Math.max(rRural + 2.5, Number.isFinite(Number(eff.ref_motorway_130)) ? Number(eff.ref_motorway_130) : 22.9);
    const isWinterNow = Boolean(eff.winter_tires?.active ?? this._integrationEntry?.settings?.winter_tires);
    const wtPct = Number(eff.winter_tires?.effective_pct ?? 6);
    const wtScale = isWinterNow ? 1 + Math.max(0, wtPct) / 100 : 1.0;

    const physicsCons = (vKmh) => {
      const v = Math.max(30, Math.min(200, Number(vKmh)));
      let base;
      if (v <= 130) {
        const aLow = Math.max(4.0, (rMw130 - rRural) / 1.1275);
        const c0Low = Math.max(5.5, rMw130 - aLow * 1.69);
        base = c0Low + aLow * Math.pow(v / 100, 2);
      } else {
        const aHigh = Math.max((rMw130 - rRural) / 1.1275, 0.48 * rMw130);
        base = rMw130 + aHigh * (Math.pow(v / 100, 2) - 1.69);
      }
      return base * wtScale;
    };

    // 2. Collect real observed highway/rural speed-consumption samples from stored trips
    const samples = [];
    let phoneCnt = 0;
    let carCnt = 0;
    let maxObsSpd = 0;
    for (const t of this._trips || []) {
      const km = Number(t.km) || 0;
      const cons = Number.isFinite(t.elevAdjustedCons) ? t.elevAdjustedCons : Number(t.consumption);
      if (km < 8 || !Number.isFinite(cons) || cons < 7 || cons > 50) continue;
      const isPhone = t.gpsSource === "phone_hybrid";
      const spd = Number(t.drivingMetrics?.motorwayAvgSpeedKmh || t.avgSpeedKmh || 0);
      if (spd >= 55 && spd <= 185) {
        if (isPhone) phoneCnt += 1;
        else carCnt += 1;
        if (spd > maxObsSpd) maxObsSpd = spd;
        samples.push({ spd, cons, w: Math.min(80, km) * (isPhone ? 1.5 : 0.7) });
      }
    }

    // Compute gentle empirical calibration offset around physics curve (clamped to +/-15%)
    let calScale = 1.0;
    if (samples.length >= 3) {
      let ratioNum = 0;
      let ratioDen = 0;
      for (const sp of samples) {
        const pred = physicsCons(sp.spd);
        if (pred > 5) {
          const r = Math.max(0.75, Math.min(1.30, sp.cons / pred));
          ratioNum += r * sp.w;
          ratioDen += sp.w;
        }
      }
      if (ratioDen > 0) {
        const empRatio = ratioNum / ratioDen;
        const blendW = ratioDen / (ratioDen + 120);
        calScale = Math.max(0.85, Math.min(1.18, 1.0 + blendW * (empRatio - 1.0)));
      }
    }

    const consAtSpeed = (vKmh) => Math.round(physicsCons(vKmh) * calScale * 10) / 10;

    // 3. Quality pill
    const qualEl = root.getElementById("st-speed-quality");
    if (qualEl) {
      qualEl.classList.remove("good", "warn", "low");
      if (phoneCnt >= 5) {
        qualEl.classList.add("good");
        qualEl.textContent = this._t("opt_quality_phone", { n: phoneCnt });
      } else if (phoneCnt + carCnt >= 4 && maxObsSpd >= 90) {
        qualEl.classList.add("warn");
        qualEl.textContent = this._t("opt_quality_mixed", {
          p: phoneCnt,
          c: carCnt,
          v: Math.round(this._isImperialDist() ? maxObsSpd / KM_PER_MILE : maxObsSpd),
          u: sUnit,
        });
      } else {
        qualEl.classList.add("low");
        qualEl.textContent = this._t("opt_quality_low");
      }
    }

    // 4. Speed-Consumption Curve SVG (60 .. 180 km/h)
    const curveEl = root.getElementById("st-speed-curve-chart");
    if (curveEl) {
      const speeds = [60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180];
      const cDigits = this._consumptionDigits();
      const pow = Math.pow(10, cDigits);
      const pts = speeds.map((v) => {
        const rawC = consAtSpeed(v);
        const dispV = Math.round(this._isImperialDist() ? v / KM_PER_MILE : v);
        return {
          xVal: v,
          label: `${dispV}`,
          detail: `${dispV} ${sUnit}`,
          rawCons: rawC,
          value: Math.round(this._convConsumption(rawC) * pow) / pow,
        };
      });
      this._renderSplineChart(
        curveEl,
        pts,
        cUnit,
        this._activeSpeedCurvePos ?? 0.58,
        "grad-speed-curve",
        (pos) => {
          this._activeSpeedCurvePos = pos;
        },
        null,
        null,
        cDigits,
        {
          xMin: 60,
          xMax: 180,
          xTicks: [60, 90, 120, 150, 180].map((v) => ({
            xVal: v,
            label: `${Math.round(this._isImperialDist() ? v / KM_PER_MILE : v)} ${sUnit}`,
          })),
          showNodes: true,
          snapToPoints: true,
          minSpan: this._effectiveConsumptionUnit().startsWith("wh_") ? 30 : 3,
          showYLabels: true,
          formatPill: (ip) => {
            const nr = ip.nearest || pts[Math.floor(pts.length / 2)];
            return `${this._localizeMetricText(nr.detail)} · ${fmtNum(nr.value, cDigits)} ${cUnit}`;
          },
        }
      );
    }

    // 5. DC Charging Speed (Learned median vs Base editable input)
    const dcSessions = (this._charges || [])
      .filter((c) => String(c.type || "").toUpperCase() === "DC" && Number(c.kwh) >= 12 && Number(c.avgKw) >= 25 && Number(c.avgKw) <= 350)
      .map((c) => Number(c.avgKw))
      .sort((a, b) => a - b);
    const hasLearnedDc = dcSessions.length >= 2;
    const learnedDcKw = hasLearnedDc ? Math.round(dcSessions[Math.floor(dcSessions.length / 2)] * 10) / 10 : null;
    const baseDcKw = this._getDcBaseAvgKw();
    const effDcKw = this._optDcSource === "learned" && hasLearnedDc ? learnedDcKw : baseDcKw;

    const dcSrcWrap = root.getElementById("st-opt-dc-src");
    const dcBtnLrn = root.getElementById("st-opt-dc-btn-learned");
    const dcBtnBase = root.getElementById("st-opt-dc-btn-base");
    const dcHintEl = root.getElementById("st-opt-dc-hint");
    const dcInpEl = root.getElementById("st-opt-dc-base-input");

    if (dcSrcWrap) dcSrcWrap.classList.toggle("hidden", !hasLearnedDc);
    if (dcBtnLrn) dcBtnLrn.classList.toggle("active", this._optDcSource === "learned" && hasLearnedDc);
    if (dcBtnBase) dcBtnBase.classList.toggle("active", this._optDcSource !== "learned" || !hasLearnedDc);
    if (dcInpEl && document.activeElement !== dcInpEl) {
      dcInpEl.value = String(Math.round(baseDcKw));
    }
    if (dcHintEl) {
      dcHintEl.textContent = hasLearnedDc
        ? (isDe
            ? `Gelernt: Ø ${fmtNum(learnedDcKw, 0)} kW (${dcSessions.length} DC-Ladungen) · Aktiv: ${fmtNum(effDcKw, 0)} kW`
            : `Learned: avg ${fmtNum(learnedDcKw, 0)} kW (${dcSessions.length} DC sessions) · Active: ${fmtNum(effDcKw, 0)} kW`)
        : (isDe
            ? `10–80 % Schnitt für Simulation: ${fmtNum(effDcKw, 0)} kW`
            : `10–80% avg used for simulation: ${fmtNum(effDcKw, 0)} kW`);
    }

    // 6. Long-distance discrete-stop simulation (100% start SoC, 10% reserve, 10->80% stops, 8 min stop overhead)
    const distKm = Number(this._optTripDistKm) || 500;
    root.querySelectorAll("#st-opt-dist-toggle .mini-pill").forEach((btn) => {
      btn.classList.toggle("active", Number(btn.dataset.optDist) === distKm); btn.textContent = this._fmtDist(Number(btn.dataset.optDist), 0);
    });
    if (typeof this._syncSlidePills === "function") {
      this._syncSlidePills(root.getElementById("popup-speed-opt"));
    }

    const startUsableKwh = cap * 0.90; // 100% -> 10% arrival reserve
    const legUsableKwh = Math.max(15, cap * 0.70); // 10% -> 80% per DC stop
    const stopOverheadMin = 8.0;
    const sum = this._computeStatsSummary();
    const pricePerKwh = sum.avgPrice || this._getFallbackPricePerKwh();

    const simSpeeds = [100, 110, 120, 130, 140, 150, 160];
    const rows = simSpeeds.map((v) => {
      const c100 = consAtSpeed(v);
      const totalKwh = (distKm * c100) / 100;
      const needChargeKwh = Math.max(0, totalKwh - startUsableKwh);
      const stops = needChargeKwh > 0.5 ? Math.ceil(needChargeKwh / legUsableKwh) : 0;
      const driveMin = (distKm / v) * 60;
      const chargeMin = stops > 0 ? (needChargeKwh / Math.max(20, effDcKw)) * 60 + stops * stopOverheadMin : 0;
      const totalMin = driveMin + chargeMin;
      return { v, c100, totalKwh, stops, driveMin, chargeMin, totalMin };
    });

    const fastest = rows.reduce((best, r) => (r.totalMin < best.totalMin ? r : best), rows[0]);
    // Eco pick: slowest speed <= fastest.v within +15% travel time (or <= +22 min) that maximizes kWh saved, preferring 110-120 km/h
    const ecoCandidates = rows.filter((r) => r.v < fastest.v && (r.totalMin - fastest.totalMin) <= Math.max(18, fastest.totalMin * 0.12));
    const ecoPick = ecoCandidates.length
      ? ecoCandidates.reduce((best, r) => (r.totalKwh < best.totalKwh ? r : best), ecoCandidates[0])
      : rows.find((r) => r.v === 110) || rows[0];

    const fmtStops = (n) =>
      n === 0
        ? this._t("opt_stops_none")
        : n === 1
        ? this._t("opt_stops_one")
        : this._t("opt_stops_many", { n });

    const fastEl = root.getElementById("st-opt-fastest");
    if (fastEl) {
      const dispV = Math.round(this._isImperialDist() ? fastest.v / KM_PER_MILE : fastest.v);
      fastEl.innerHTML = `
        <span class="sheet-kicker">${this._t("opt_speed_fastest")}</span>
        <span class="sheet-mini-val" style="color:var(--ev-accent-fg);">${dispV} ${sUnit} · ${this._formatDuration(Math.round(fastest.totalMin))}</span>
        <span class="sheet-mini-sub">${fmtStops(fastest.stops)} · ${this._fmtConsumptionVal(fastest.c100)} ${cUnit}</span>
      `;
    }

    const ecoEl = root.getElementById("st-opt-eco");
    if (ecoEl) {
      const dispEcoV = Math.round(this._isImperialDist() ? ecoPick.v / KM_PER_MILE : ecoPick.v);
      const saveKwh = Math.max(0, fastest.totalKwh - ecoPick.totalKwh);
      const saveMoney = this._fmtMoney(saveKwh * pricePerKwh, 2);
      const plusMin = Math.max(0, Math.round(ecoPick.totalMin - fastest.totalMin));
      ecoEl.innerHTML = `
        <span class="sheet-kicker">${this._t("opt_speed_eco")}</span>
        <span class="sheet-mini-val">${dispEcoV} ${sUnit} · +${plusMin} Min</span>
        <span class="sheet-mini-sub">${isDe ? `Spart ~${fmtNum(saveKwh, 1)} kWh (${saveMoney})` : `Saves ~${fmtNum(saveKwh, 1)} kWh (${saveMoney})`} · ${fmtStops(ecoPick.stops)}</span>
      `;
    }

    const barsEl = root.getElementById("st-opt-bars");
    if (barsEl) {
      const maxMin = Math.max(...rows.map((r) => r.totalMin), 1);
      barsEl.innerHTML = rows
        .map((r) => {
          const isBest = r.v === fastest.v;
          const dPct = Math.max(4, (r.driveMin / maxMin) * 100);
          const cPct = Math.max(0, (r.chargeMin / maxMin) * 100);
          const dispV = Math.round(this._isImperialDist() ? r.v / KM_PER_MILE : r.v);
          const stopTxt = r.stops === 0 ? "0×" : `${r.stops}×${this._ico("mdi:lightning-bolt", "tone-accent")}`;
          return `
            <div class="opt-bar-row ${isBest ? "is-best" : ""}">
              <span class="opt-bar-spd">${dispV}</span>
              <div class="opt-bar-track">
                <div class="opt-bar-drive" style="width:${dPct.toFixed(1)}%;"></div>
                ${cPct > 0.2 ? `<div class="opt-bar-chg" style="width:${cPct.toFixed(1)}%;"></div>` : ""}
              </div>
              <span class="opt-bar-time">${this._formatDuration(Math.round(r.totalMin))}</span>
              <span class="opt-bar-stops">${stopTxt}</span>
            </div>
          `;
        })
        .join("");
    }

    const dFastV = Math.round(this._isImperialDist() ? fastest.v / KM_PER_MILE : fastest.v);
    const dEcoV = Math.round(this._isImperialDist() ? ecoPick.v / KM_PER_MILE : ecoPick.v);
    const saveKwh = Math.max(0, fastest.totalKwh - ecoPick.totalKwh);
    const plusMin = Math.max(0, Math.round(ecoPick.totalMin - fastest.totalMin));
    const dSimDisp = this._fmtDist(distKm, 0);

    const tileKicker = root.getElementById("st-opt-tile-kicker");
    if (tileKicker) tileKicker.textContent = isDe ? `Langstrecke · ${dSimDisp}` : `Long-Trip · ${dSimDisp}`;

    const compMain = root.getElementById("st-opt-compact-main");
    if (compMain) {
      compMain.innerHTML = `<span class="sheet-mini-val" style="color:var(--ev-accent-fg);">${this._ico("mdi:lightning-bolt", "tone-accent")}${dFastV} <span class="kpi-unit">${sUnit}</span></span><span class="sheet-mini-sub" style="font-weight:700;">${this._formatDuration(Math.round(fastest.totalMin))}</span>`;
    }
    const compEco = root.getElementById("st-opt-compact-eco");
    if (compEco) {
      compEco.innerHTML = `${this._ico("mdi:leaf", "tone-accent")}Eco ${dEcoV} ${this._escXml(sUnit)} · +${plusMin} ${isDe ? "Min" : "min"}`;
    }
    const compSub = root.getElementById("st-opt-compact-sub");
    if (compSub) {
      compSub.textContent = isDe
        ? `spart ~${fmtNum(saveKwh, 1)} kWh`
        : `saves ~${fmtNum(saveKwh, 1)} kWh`;
    }
  }
};
