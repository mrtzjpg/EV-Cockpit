import { fmtNum, formatDeDate, toIsoDate } from "../helpers/format.js";

export const StatsEfficiencyMixin = (Base) => class extends Base {

  _renderStatsEfficiencyCard() {
    const root = this.shadowRoot;
    const card = root.getElementById("st-eff-score-card");
    const bentoEl = root.getElementById("st-usage-bento");
    const effTileBtn = root.getElementById("st-eff-expand-btn");
    const consTileBtn = root.getElementById("st-tile-cons");
    const effChev = root.getElementById("st-eff-expand-chev");
    if (!card) return;
    const eff = this._integrationEntry?.efficiency;
    if (!eff) {
      card.classList.add("hidden");
      if (effTileBtn) effTileBtn.classList.add("hidden");
      if (bentoEl) bentoEl.classList.add("no-eff-tile");
      return;
    }
    if (bentoEl) bentoEl.classList.remove("no-eff-tile");
    if (effTileBtn) effTileBtn.classList.remove("hidden");
    const isDe = this._lang() === "de";
    const cUnit = this._consumptionUnitLabel();
    const dUnit = this._distUnit();

    // Sync efficiency score directly with the selected Usage period (7d [navigable] / month / year / all)
    const mode = this._statsPeriodMode || "month";
    const mainP = this._getActiveEfficiencyPeriod();
    let periodLbl = "";
    if (mode === "7d") {
      const b7 = this._getSelected7dBounds();
      periodLbl = b7.offset === 0 ? this._t("last_7_days") : b7.label;
    } else if (mode === "month") {
      const ym = this._statsSelectedMonth || toIsoDate(new Date()).slice(0, 7);
      periodLbl = this._formatMonthLabel(ym);
    } else if (mode === "year") {
      const yStr = this._statsSelectedYear || String(new Date().getFullYear());
      periodLbl = yStr;
    } else {
      periodLbl = isDe ? "Gesamt" : "All time";
    }

    const mainScore = mainP && Number.isFinite(Number(mainP.score)) ? Math.round(Number(mainP.score)) : null;

    const kickerEl = root.getElementById("st-eff-kicker");
    if (kickerEl) {
      kickerEl.textContent = isDe
        ? `Effizienz-Score · ${periodLbl}`
        : `Efficiency Score · ${periodLbl}`;
    }

    const ring = root.getElementById("st-eff-ring");
    if (ring) {
      if (mainScore !== null) {
        const col = this._scoreColorHex(mainScore);
        ring.textContent = String(mainScore);
        ring.style.borderColor = col;
        ring.style.color = col;
      } else {
        ring.textContent = "–";
        ring.style.borderColor = "var(--ev-border)";
        ring.style.color = "var(--ev-muted)";
      }
    }

    const subEl = root.getElementById("st-eff-sub");
    if (subEl) {
      const parts = [];
      if (eff.profile_label) parts.push(eff.profile_label);
      if (mainScore !== null && mainP) {
        parts.push(`${this._fmtDist(mainP.km || 0, 0)}`);
        if (Number.isFinite(mainP.actual_cons) && Number.isFinite(mainP.expected_cons)) {
          parts.push(`${this._fmtConsumptionVal(mainP.actual_cons)} vs. ${this._t("expected_short")} ${this._fmtConsumptionVal(mainP.expected_cons)} ${cUnit}`);
        }
      } else {
        const curKm = Number(mainP?.total_km_all || mainP?.km || 0);
        parts.push(
          isDe
            ? `Sammelt Daten für ${periodLbl} (${this._fmtDist(curKm, 0)} / ab 20 km)`
            : `Collecting data for ${periodLbl} (${this._fmtDist(curKm, 0)} / ≥ ${this._fmtDist(20, 0)})`
        );
      }
      if (eff.v_cap_kmh) {
        parts.push(isDe ? `BAB-Korridor bis ${eff.v_cap_kmh} km/h` : this._t("motorway_cap_lbl", { v: `${Math.round(this._convDist(Number(eff.v_cap_kmh)))} ${this._speedUnit()}` }));
      }
      subEl.textContent = parts.join(" · ");
    }

    // Option A Trend Pills: 1) Pure driving-score delta vs previous period, 2) Separate km/day mobility badge
    const trendEl = root.getElementById("st-eff-trends");
    if (trendEl) {
      const comp = mainP?.comparison || null;
      const pills = [];
      if (comp) {
        const prevLbl = isDe ? (comp.prev_label_de || comp.prev_label_en || "") : (comp.prev_label_en || comp.prev_label_de || "");
        const pfx = isDe ? (comp.prefix_de || "") : (comp.prefix_en || "");
        const sd = comp.score_delta;
        if (Number.isFinite(Number(sd))) {
          const dVal = Math.round(Number(sd));
          const ptsLbl = isDe ? "Pkt" : "pts";
          if (dVal > 0) {
            pills.push(`<span class="eff-trend-pill is-good">${this._escXml(pfx)}<ha-icon class="ev-ico-inline" icon="mdi:trending-up"></ha-icon>+${dVal} ${ptsLbl} vs. ${this._escXml(prevLbl)}</span>`);
          } else if (dVal < 0) {
            pills.push(`<span class="eff-trend-pill is-bad">${this._escXml(pfx)}<ha-icon class="ev-ico-inline" icon="mdi:trending-down"></ha-icon>${dVal} ${ptsLbl} vs. ${this._escXml(prevLbl)}</span>`);
          } else {
            pills.push(`<span class="eff-trend-pill">${this._escXml(pfx)}<ha-icon class="ev-ico-inline" icon="mdi:trending-neutral"></ha-icon>±0 ${ptsLbl} vs. ${this._escXml(prevLbl)}</span>`);
          }
        }

        const kpdPct = comp.km_per_day_delta_pct;
        if (Number.isFinite(Number(kpdPct))) {
          const pInt = Math.round(Number(kpdPct));
          const curKpd = fmtNum(this._convDist(Number(comp.cur_km_per_day || 0)), 0);
          const prevKpd = fmtNum(this._convDist(Number(comp.prev_km_per_day || 0)), 0);
          const dayLbl = isDe ? "Tag" : "day";
          if (comp.less_driving) {
            const sKwh = Number(comp.saved_kwh || 0);
            const sCost = Number(comp.saved_cost || 0);
            const savePart = sKwh >= 1.0
              ? (isDe
                  ? ` · ~${fmtNum(sKwh, 0)} kWh${sCost >= 0.5 ? ` / ${this._fmtMoney(sCost, 2)}` : ""} gespart`
                  : ` · ~${fmtNum(sKwh, 0)} kWh${sCost >= 0.5 ? ` / ${this._fmtMoney(sCost, 2)}` : ""} saved`)
              : "";
            pills.push(
              `<span class="eff-trend-pill is-eco">${this._ico("mdi:leaf", "tone-accent")}${pfx}${pInt} % ${isDe ? "weniger gefahren" : "less driven"} (${curKpd} vs. ${prevKpd} ${dUnit}/${dayLbl}${savePart})</span>`
            );
          } else if (comp.more_driving) {
            pills.push(
              `<span class="eff-trend-pill">${this._ico("mdi:car-outline", "tone-muted")}${pfx}+${pInt} % ${isDe ? "mehr gefahren" : "more driven"} (${curKpd} vs. ${prevKpd} ${dUnit}/${dayLbl})</span>`
            );
          } else {
            pills.push(
              `<span class="eff-trend-pill">${this._ico("mdi:car-outline", "tone-muted")}${pfx}≈ ${isDe ? "gleiche Fahrleistung" : "similar mileage"} (${curKpd} vs. ${prevKpd} ${dUnit}/${dayLbl})</span>`
            );
          }
        }
      }
      if (pills.length) {
        trendEl.classList.remove("hidden");
        trendEl.innerHTML = pills.join("");
      } else {
        trendEl.classList.add("hidden");
        trendEl.innerHTML = "";
      }
    }

    // Transparent breakdown: how the period score was calculated + road-class breakdown + weather factors
    const breakEl = root.getElementById("st-eff-breakdown");
    if (breakEl) {
      if (mainP && mainScore !== null) {
        const vTrips = Number(mainP.valid_trips || 0);
        const vKm = Number(mainP.valid_km || 0);
        const blkCnt = Number(mainP.block_count || 0);
        const blkShortTrips = Number(mainP.block_short_trips || 0);
        const blkShortKm = Number(mainP.block_short_km || 0);
        const exTrips = Number(mainP.excluded_low_trips || 0);
        const defTrips = Number(mainP.defective_trips || 0);
        const absAct = mainP.abs_actual_cons;
        const absExp = mainP.abs_expected_cons;
        const absSc = mainP.abs_score;

        let basisTxt = "";
        if (mainP.method === "quality_with_blocks" || mainP.method === "quality_filtered") {
          const partsB = [];
          if (vTrips > 0) {
            partsB.push(isDe ? `${vTrips} Einzelfahrten (${this._fmtDist(vKm, 0)})` : `${vTrips} single trips (${this._fmtDist(vKm, 0)})`);
          }
          if (blkCnt > 0 && blkShortTrips > 0) {
            const bLbl = blkCnt === 1 ? (isDe ? "Entlade-Block" : "discharge block") : (isDe ? "Entlade-Blöcke" : "discharge blocks");
            partsB.push(
              isDe
                ? `${blkCnt} ${bLbl} (+${blkShortTrips} Kurzfahrten · ${this._fmtDist(blkShortKm, 0)})`
                : `${blkCnt} ${bLbl} (+${blkShortTrips} short trips · ${this._fmtDist(blkShortKm, 0)})`
            );
          }
          let exNote = "";
          if (exTrips > 0) {
            if (defTrips > 0 && defTrips === exTrips) {
              exNote = isDe ? ` · ${defTrips} fehlerhafte ausgeschlossen` : ` · ${defTrips} defective excluded`;
            } else {
              exNote = isDe ? ` · ${exTrips} nicht bündelbar ausgeschlossen` : ` · ${exTrips} unbundled excluded`;
            }
          }
          basisTxt = (isDe ? "Datenbasis: " : "Data basis: ") + partsB.join(" + ") + exNote;
        } else {
          basisTxt = isDe
            ? `Absolutverbrauch-Bilanz über ${this._fmtDist(mainP.abs_km || mainP.km || 0, 0)} (SoC-Rundungen gleichen sich über Gesamtstrecke aus)`
            : `Absolute energy balance over ${this._fmtDist(mainP.abs_km || mainP.km || 0, 0)} (SoC rounding cancels out)`;
        }
        if (Number.isFinite(absAct) && Number.isFinite(absExp)) {
          basisTxt += isDe
            ? ` · Absolut: ${this._fmtConsumptionVal(absAct)} vs. ${this._fmtConsumptionVal(absExp)} ${cUnit}${Number.isFinite(absSc) ? ` (Score ${absSc})` : ""}`
            : ` · Absolute: ${this._fmtConsumptionVal(absAct)} vs. ${this._fmtConsumptionVal(absExp)} ${cUnit}${Number.isFinite(absSc) ? ` (Score ${absSc})` : ""}`;
        }

        const facPills = [];
        if (Number.isFinite(mainP.avg_temp_c)) {
          const dT = this._isFahrenheit() ? (mainP.avg_temp_c * 9) / 5 + 32 : mainP.avg_temp_c;
          const tfPct = Math.round(((Number(mainP.avg_temp_factor || 1) - 1) * 100));
          facPills.push(`${this._ico("mdi:thermometer", "tone-climate")}${this._avgMark()} ${this._fmtTemp(dT)}${tfPct !== 0 ? ` (${tfPct > 0 ? "+" : ""}${tfPct} %)` : ""}`);
        }
        const wfPct = Math.round(((Number(mainP.avg_wind_factor || 1) - 1) * 100));
        if (wfPct !== 0) facPills.push(`${this._ico("mdi:weather-windy", "tone-climate")}Wind (${wfPct > 0 ? "+" : ""}${wfPct} %)`);
        const pfPct = Math.round(((Number(mainP.avg_precip_factor || 1) - 1) * 100));
        if (pfPct > 0) facPills.push(`${this._ico("mdi:weather-rainy", "tone-climate")}${isDe ? "Regen/Schnee" : "Rain/Snow"} (+${pfPct} %)`);
        const trfPct = Math.round(((Number(mainP.avg_tire_factor || 1) - 1) * 100));
        if (trfPct > 0) facPills.push(`${this._ico("mdi:snowflake", "tone-climate")}${isDe ? "Reifen" : "Tires"} (+${trfPct} %)`);
        const wCov = Number(mainP.weather_covered_trips || 0);
        const wTot = Number(mainP.total_trips || 0);
        if (wTot > 0) {
          facPills.push(`${this._ico("mdi:weather-partly-cloudy", "tone-warn")}${isDe ? "Wetter" : "Weather"} ${wCov}/${wTot}`);
        }

        breakEl.classList.remove("hidden");
        breakEl.innerHTML = `
          <div class="eff-basis-note">${basisTxt}</div>
          ${facPills.length ? `<div class="eff-ctx-row" style="margin-top:6px;">${facPills.map((p) => `<span class="eff-ctx-pill">${p}</span>`).join("")}</div>` : ""}
        `;
      } else {
        breakEl.classList.add("hidden");
        breakEl.innerHTML = "";
      }
    }

    // Compact Season & Weather consumption summary inside Effizienz popup
    const swBox = root.getElementById("st-season-weather-box");
    if (swBox) {
      const wp = this._integrationEntry?.weather_profile;
      const seasonsMap = wp?.seasons || {};
      const hasAnySeason = Boolean(seasonsMap.summer || seasonsMap.transition || seasonsMap.winter);
      const curW = wp?.current || {};
      if (wp && (hasAnySeason || curW.temp_c != null)) {
        swBox.classList.remove("hidden");
        const swTitle = root.getElementById("st-sw-title");
        const swStatus = root.getElementById("st-sw-status");
        const swGrid = root.getElementById("st-sw-seasons");
        const swCur = root.getElementById("st-sw-current");
        if (swTitle) swTitle.textContent = isDe ? "Saison & Wetter" : "Season & Weather";
        if (swStatus) swStatus.textContent = wp.is_learned ? (isDe ? "gelernt" : "learned") : "";
        if (swGrid) {
          const defs = [
            ["summer", isDe ? "Sommer" : "Summer"],
            ["transition", isDe ? "Übergang" : "Transition"],
            ["winter", isDe ? "Winter" : "Winter"],
          ];
          swGrid.innerHTML = defs
            .map(([k, lbl]) => {
              const sd = seasonsMap[k];
              const vStr = sd && Number.isFinite(Number(sd.avg_cons)) ? this._fmtConsumptionVal(Number(sd.avg_cons)) : "–";
              const rStr = sd && Number.isFinite(Number(sd.range_100_km)) ? `~${fmtNum(this._convDist(Number(sd.range_100_km)), 0)} ${dUnit}` : "–";
              return `
                <div style="padding:6px 7px;border-radius:10px;background:var(--ev-bg);border:1px solid var(--ev-tile-border);min-width:0;">
                  <div style="font-size:10px;color:var(--ev-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${lbl}</div>
                  <div style="font-size:12px;font-weight:700;margin-top:2px;font-variant-numeric:tabular-nums;">${vStr}</div>
                  <div style="font-size:10px;color:var(--ev-muted);font-variant-numeric:tabular-nums;">${rStr}</div>
                </div>
              `;
            })
            .join("");
        }
        if (swCur) {
          if (curW.est_cons_kwh_100 != null) {
            const tPart =
              curW.temp_c != null
                ? `${this._fmtTemp(this._isFahrenheit() ? (Number(curW.temp_c) * 9) / 5 + 32 : Number(curW.temp_c))}`
                : (isDe ? "Wetter" : "Weather");
            const cPart = `${this._fmtConsumptionVal(Number(curW.est_cons_kwh_100))} ${cUnit}`;
            const rPart = curW.est_range_100_km != null ? ` · ~${fmtNum(this._convDist(Number(curW.est_range_100_km)), 0)} ${dUnit} (100 %)` : "";
            swCur.textContent = `${isDe ? "Aktuell" : "Now"} ${tPart}: ~${cPart}${rPart}`;
            swCur.classList.remove("hidden");
          } else {
            swCur.classList.add("hidden");
          }
        }
      } else {
        swBox.classList.add("hidden");
      }
    }

    // Historical weather backfill button & status
    const wbBtn = root.getElementById("st-weather-backfill-btn");
    const wbFb = root.getElementById("st-weather-backfill-fb");
    const missingW = Number(eff.weather_missing_count || 0);
    if (wbBtn) {
      const showWb = missingW > 0 || this._weatherBackfillBusy;
      wbBtn.classList.toggle("hidden", !showWb);
      wbBtn.disabled = Boolean(this._weatherBackfillBusy || eff.weather_backfill_running);
      wbBtn.innerHTML = `<ha-icon icon="mdi:weather-partly-rainy" style="--mdc-icon-size:13px;"></ha-icon><span>${
        this._weatherBackfillBusy || eff.weather_backfill_running
          ? (isDe ? "Lade Wetter…" : "Loading weather…")
          : (isDe ? `Wetter nachladen (${missingW})` : `Backfill weather (${missingW})`)
      }</span>`;
    }
    if (wbFb) {
      wbFb.textContent = this._weatherBackfillFeedback || "";
      wbFb.classList.toggle("hidden", !this._weatherBackfillFeedback);
    }

    const wt = eff.winter_tires || {};
    const wtBtn = root.getElementById("st-winter-tire-btn");
    const wtSub = root.getElementById("st-winter-tire-sub");
    const wtRetroBtn = root.getElementById("st-winter-retro-toggle");
    const wtRetroPanel = root.getElementById("st-winter-retro-panel");
    const wtRetroFb = root.getElementById("st-winter-retro-feedback");
    const wtSinceInp = root.getElementById("st-winter-retro-since");

    if (wtBtn) {
      wtBtn.classList.toggle("active", Boolean(wt.active));
      wtBtn.innerHTML = `<ha-icon icon="mdi:snowflake-variant" style="--mdc-icon-size:14px;"></ha-icon><span>${
        wt.active
          ? (isDe ? `Winterreifen AN (+${fmtNum(wt.effective_pct ?? 6, 1)} %)` : `Winter Tires ON (+${fmtNum(wt.effective_pct ?? 6, 1)}%)`)
          : (isDe ? "Sommerreifen" : "Summer Tires")
      }</span>`;
    }
    if (wtRetroBtn) {
      wtRetroBtn.classList.toggle("active", Boolean(this._winterRetroOpen));
      wtRetroBtn.innerHTML = `<ha-icon icon="mdi:calendar-edit" style="--mdc-icon-size:13px;"></ha-icon><span>${isDe ? "Rückwirkend" : "Retroactive"}</span>`;
    }
    if (wtRetroPanel) {
      wtRetroPanel.classList.toggle("hidden", !this._winterRetroOpen);
    }
    if (wtSinceInp && !wtSinceInp.value) {
      if (wt.last_swap_date) {
        wtSinceInp.value = wt.last_swap_date;
      } else {
        const d = new Date();
        d.setDate(d.getDate() - 14);
        wtSinceInp.value = toIsoDate(d);
      }
    }
    if (wtRetroFb) {
      wtRetroFb.textContent = this._winterRetroFeedback || "";
      wtRetroFb.classList.toggle("hidden", !this._winterRetroFeedback);
    }
    if (wtSub) {
      if (wt.measured_pct !== null && wt.measured_pct !== undefined) {
        const mSign = wt.measured_pct >= 0 ? `+${fmtNum(wt.measured_pct, 1)} %` : `${fmtNum(wt.measured_pct, 1)} %`;
        const statusTxt =
          wt.status === "matches"
            ? (isDe ? "✓ Basiswert passt" : "✓ Fixed offset matches")
            : wt.status === "higher"
            ? (isDe ? `↑ real höher (Empfehlung +${fmtNum(wt.recommended_pct, 1)} %)` : `↑ higher in practice (rec. +${fmtNum(wt.recommended_pct, 1)}%)`)
            : (isDe ? `↓ real geringer (Empfehlung +${fmtNum(wt.recommended_pct, 1)} %)` : `↓ lower in practice (rec. +${fmtNum(wt.recommended_pct, 1)}%)`);
        wtSub.textContent = isDe
          ? `Reifenwechsel-Abgleich: Fix +${fmtNum(wt.fixed_pct, 1)} % · Gemessen ${mSign} (${statusTxt})`
          : `Tire-swap check: Fixed +${fmtNum(wt.fixed_pct, 1)}% · Measured ${mSign} (${statusTxt})`;
      } else {
        const wKm = Math.round(Number(wt.winter_km || 0));
        const sKm = Math.round(Number(wt.summer_km || 0));
        const req = Number(wt.min_km_required || 150);
        wtSub.textContent = isDe
          ? `Fixwert +${fmtNum(wt.fixed_pct ?? 6, 1)} % · Wechsel-Abgleich ab je ${this._fmtDist(req, 0)} (Sommer ${this._fmtDist(sKm, 0)} / Winter ${this._fmtDist(wKm, 0)})`
          : `Fixed +${fmtNum(wt.fixed_pct ?? 6, 1)}% · ${this._t("tire_swap_check_lbl", { req: this._fmtDist(req, 0), s: this._fmtDist(sKm, 0), w: this._fmtDist(wKm, 0) })}`;
      }
    }

    // Populate compact Tile 5 ("Faktoren & Reifen") inside the Usage Bento Grid
    const effTileKicker = root.getElementById("st-eff-tile-kicker");
    if (effTileKicker) effTileKicker.textContent = isDe ? "Faktoren & Reifen" : "Factors & Tires";
    const effCompMain = root.getElementById("st-eff-compact-main");
    if (effCompMain) {
      effCompMain.innerHTML = wt.active
        ? `${this._ico("mdi:snowflake", "tone-climate")}${isDe ? `Winterreifen (+${fmtNum(wt.effective_pct ?? 6, 0)} %)` : `Winter Tires (+${fmtNum(wt.effective_pct ?? 6, 0)}%)`}`
        : `${this._ico("mdi:white-balance-sunny", "tone-warn")}${isDe ? "Sommerreifen" : "Summer Tires"}`;
    }
    const effCompW = root.getElementById("st-eff-compact-weather");
    if (effCompW) {
      const wBits = [];
      if (mainP && Number.isFinite(mainP.avg_temp_c)) {
        const dT = this._isFahrenheit() ? (mainP.avg_temp_c * 9) / 5 + 32 : mainP.avg_temp_c;
        const tfPct = Math.round(((Number(mainP.avg_temp_factor || 1) - 1) * 100));
        wBits.push(`${this._ico("mdi:thermometer", "tone-climate")}${this._avgMark()} ${this._fmtTemp(dT)}${tfPct !== 0 ? ` (${tfPct > 0 ? "+" : ""}${tfPct} %)` : ""}`);
      }
      if (missingW > 0) {
        wBits.push(`${this._ico("mdi:weather-partly-cloudy", "tone-warn")}${isDe ? `${missingW} offen` : `${missingW} missing`}`);
      }
      effCompW.innerHTML = wBits.length ? wBits.join(" · ") : (isDe ? "Wetter &amp; Korrekturfaktoren" : "Weather &amp; physics factors");
    }
    const effCompB = root.getElementById("st-eff-compact-basis");
    if (effCompB) {
      effCompB.textContent = eff.learned_weather?.active
        ? (isDe ? "Saison-Profil aktiv" : "Seasonal model active")
        : (isDe ? "Details & Wetter" : "Details & weather");
    }
  }

  _renderTripDetailSheet() {
    const root = this.shadowRoot;
    const t = this._selectedTrip;
    if (!t) return;
    const sum = this._computeStatsSummary();
    const estCost = (t.kwh > 0 ? t.kwh : (t.km * sum.avgCons) / 100) * sum.avgPrice;

    const dUnit = this._distUnit();
    const sUnit = this._speedUnit();
    const cUnit = this._consumptionUnitLabel();
    const cDigits = this._consumptionDigits();

    const isLongTrip = Array.isArray(t.legs) && t.legs.length >= 2;
    const driveMin = Number(t.driveDuration || t.duration || 0);
    const chargeMin = Number(t.chargeDuration || 0);
    const pauseMin = Number(t.pauseDuration || 0);
    const totalMin = Number(t.totalDuration || (driveMin + chargeMin + pauseMin));

    root.getElementById("td-title").textContent = t.from ? `${this._dispName(t.from)} → ${this._dispName(t.to)}` : this._dispName(t.to);
    root.getElementById("td-sub").textContent = isLongTrip
      ? `${formatDeDate(t.date)}${t.time ? ` · ${this._t("time_oclock", { t: t.time })}` : ""} · ${this._t("lt_drive_time")} ${this._formatDuration(driveMin)} · ${this._t("lt_total_time")} ${this._formatDuration(totalMin)}`
      : `${formatDeDate(t.date)}${t.time ? ` · ${this._t("time_oclock", { t: t.time })}` : ""}${
          driveMin > 0 ? ` · ${this._formatDuration(driveMin)}` : ""
        }`;

    const ltCard = root.getElementById("td-longtrip-card");
    const unmergeBtnEl = root.getElementById("td-unmerge-btn");
    if (ltCard) {
      ltCard.classList.toggle("hidden", !isLongTrip);
      if (isLongTrip) {
        root.getElementById("td-longtrip-badge").textContent = this._t("long_trip_badge", { n: t.legs.length });
        root.getElementById("td-lt-total").textContent = this._formatDuration(totalMin);
        root.getElementById("td-lt-drive").textContent = this._formatDuration(driveMin);
        root.getElementById("td-lt-charge").textContent = chargeMin > 0 ? this._formatDuration(chargeMin) : "0 Min.";
        root.getElementById("td-lt-pause").textContent = pauseMin > 0 ? this._formatDuration(pauseMin) : "0 Min.";

        const tlEl = root.getElementById("td-lt-timeline");
        const stopsByLeg = new Map();
        for (const st of Array.isArray(t.stops) ? t.stops : []) {
          stopsByLeg.set(Number(st.afterLeg), st);
        }
        const itemsHtml = [];
        t.legs.forEach((leg, li) => {
          const legTitle = leg.from && leg.to ? `${leg.from} → ${leg.to}` : `${this._t("lt_leg_lbl", { n: li + 1 })} (${this._fmtDist(leg.km, 1)})`;
          const legCons = leg.consumption > 0 ? ` · ${this._fmtConsumptionVal(leg.consumption)} ${cUnit}` : "";
          const legSoc = leg.socStart != null && leg.socEnd != null ? ` · ${fmtNum(leg.socStart, 1)}→${fmtNum(leg.socEnd, 1)}%` : "";
          itemsHtml.push(`
            <button type="button" class="lt-item lt-leg-btn clickable" data-leg-idx="${li}">
              <span class="lt-item-ico"><ha-icon icon="mdi:car-electric"></ha-icon></span>
              <div class="lt-item-body">
                <div class="lt-item-title">${this._escXml(this._t("lt_leg_lbl", { n: li + 1 }))}: ${this._escXml(legTitle)}</div>
                <div class="lt-item-sub">${leg.time ? `${leg.time} · ` : ""}${this._fmtDist(leg.km, 1)}${leg.duration > 0 ? ` · ${this._formatDuration(leg.duration)}` : ""}${legCons}${this._scoreBadgeHtml(leg.efficiencyScore, leg.scoreConfidence)}${legSoc}</div>
              </div>
              <ha-icon class="row-chev" icon="mdi:chevron-right"></ha-icon>
            </button>
          `);

          const st = stopsByLeg.get(li + 1);
          if (st) {
            const isChg = st.type === "charge";
            const stTitle = isChg
              ? `${this._t("lt_charge_stop")}${st.chargeType ? ` (${st.chargeType})` : ""}${st.location ? ` · ${st.location}` : ""}`
              : `${this._t("lt_pause_stop")}${st.location ? ` · ${st.location}` : ""}`;
            const subParts = [];
            if (st.time) subParts.push(st.time);
            if (isChg) {
              if (Number(st.chargeDuration) > 0) subParts.push(`${this._t("lt_charge_time")} ${this._formatDuration(st.chargeDuration)}`);
              if (Number(st.pauseDuration) > 0) subParts.push(`${this._t("lt_pause_time")} ${this._formatDuration(st.pauseDuration)}`);
              if (Number(st.kwh) > 0) subParts.push(`+${fmtNum(st.kwh, 1)} kWh`);
              if (Number(st.peakKw) > 0) subParts.push(`max. ${fmtNum(st.peakKw, 0)} kW`);
              if (st.socStart != null && st.socEnd != null) subParts.push(`${Math.round(st.socStart)}→${Math.round(st.socEnd)}%`);
              if (Number(st.cost) > 0) subParts.push(this._fmtMoney(st.cost, 2));
            } else {
              if (Number(st.duration) > 0) subParts.push(this._formatDuration(st.duration));
              if (st.socStart != null && st.socEnd != null && Math.abs(st.socEnd - st.socStart) >= 0.2) {
                subParts.push(`${fmtNum(st.socStart, 1)}→${fmtNum(st.socEnd, 1)}%`);
              }
            }
            itemsHtml.push(`
              <div class="lt-item ${isChg ? "is-charge" : ""}">
                <span class="lt-item-ico"><ha-icon icon="${isChg ? "mdi:ev-station" : "mdi:coffee-outline"}"></ha-icon></span>
                <div class="lt-item-body">
                  <div class="lt-item-title">${this._escXml(stTitle)}</div>
                  <div class="lt-item-sub">${this._escXml(subParts.join(" · "))}</div>
                </div>
              </div>
            `);
          }
        });
        tlEl.innerHTML = itemsHtml.join("");
        tlEl.querySelectorAll("[data-leg-idx]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const idx = Number(btn.dataset.legIdx);
            if (Number.isInteger(idx)) this._openTripLegDetail(t, idx);
          });
        });
      }
    }
    const legBackBar = root.getElementById("td-leg-back-bar");
    const legBackLbl = root.getElementById("td-leg-back-lbl");
    const viewingLeg = Boolean(this._selectedTripParent && Number.isInteger(this._selectedLegIndex));
    if (legBackBar) {
      legBackBar.classList.toggle("hidden", !viewingLeg);
      if (viewingLeg && legBackLbl) {
        const p = this._selectedTripParent;
        const pName = p.from ? `${p.from} → ${p.to}` : p.to;
        const isDe = this._lang() === "de";
        legBackLbl.textContent = isDe
          ? `Zurück zur Langstrecke (${pName})`
          : `Back to long-distance trip (${pName})`;
      }
    }
    if (unmergeBtnEl) {
      unmergeBtnEl.classList.toggle("hidden", !(isLongTrip && this._tripsSource === "integration"));
    }
    this._renderTripScoreCard(t);
    root.getElementById("td-km").textContent = this._fmtDist(t.km, 1);
    const rawAvgSpdKmh =
      Number.isFinite(t.avgSpeedKmh) && t.avgSpeedKmh > 0
        ? t.avgSpeedKmh
        : t.duration > 0 && t.km > 0
        ? t.km / (t.duration / 60)
        : null;
    const tdSpdEl = root.getElementById("td-avg-speed");
    const tdSpdSub = root.getElementById("td-avg-speed-sub");
    if (tdSpdEl) {
      if (rawAvgSpdKmh !== null && rawAvgSpdKmh >= 1 && rawAvgSpdKmh <= 250) {
        const dispSpd = this._convDist(rawAvgSpdKmh);
        tdSpdEl.textContent = `${fmtNum(dispSpd, dispSpd >= 100 ? 0 : 1)} ${sUnit}`;
      } else {
        tdSpdEl.textContent = `– ${sUnit}`;
      }
    }
    if (tdSpdSub) {
      if (Number.isFinite(t.maxSpeedKmh) && t.maxSpeedKmh >= 5) {
        tdSpdSub.textContent = `Max ${fmtNum(this._convDist(t.maxSpeedKmh), 0)} ${sUnit}`;
      } else {
        tdSpdSub.textContent = this._t("trip_avg_speed_sub");
      }
    }
    root.getElementById("td-cons").textContent =
      t.consumption > 0 ? `${this._fmtConsumptionVal(t.consumption)}` : "–";
    root.getElementById("td-cons-unit").textContent = cUnit;
    const tdEquivEl = root.getElementById("td-cons-equiv");
    if (tdEquivEl) {
      const eqShort =
        this._isEnergyEquivalentEnabled() && t.consumption > 0
          ? this._fmtEnergyEquivalent(t.consumption, true)
          : "";
      tdEquivEl.textContent = eqShort;
      tdEquivEl.classList.toggle("hidden", !eqShort);
    }
    const hasLedgerCost = Number.isFinite(t.tripCost) && t.tripCost !== null;
    const dispTripCost = hasLedgerCost ? t.tripCost : estCost;
    root.getElementById("td-cost").textContent = hasLedgerCost
      ? this._fmtMoney(dispTripCost, 2)
      : `~${this._fmtMoney(dispTripCost, 2)}`;
    const tdCostSub = root.getElementById("td-cost-sub");
    if (tdCostSub) {
      if (hasLedgerCost && Number.isFinite(t.batteryPricePerKwh) && t.batteryPricePerKwh > 0) {
        const batP = this._fmtSubUnitPrice(t.batteryPricePerKwh, 1);
        tdCostSub.textContent = t.extraCostsTotal > 0
          ? `${this._avgMark()} ${batP} + ${this._fmtMoney(t.extraCostsTotal, 2)}`
          : this._t("avg_in_battery", { p: batP });
      } else {
        tdCostSub.textContent = this._t("estimated");
      }
    }
    this._renderTripMetaCard(t);

    const hasRoute = Array.isArray(t.track) && t.track.length >= 2;
    root.getElementById("td-open-nav").classList.toggle("hidden", !hasRoute);

    this._renderTripRoadStrip(t);
    this._renderTripCombinedChart(t);
    this._onSheetRenderedMotion("sheet-trip-detail", `${t.id || ""}|${this._selectedLegIndex ?? ""}`);
  }
};
