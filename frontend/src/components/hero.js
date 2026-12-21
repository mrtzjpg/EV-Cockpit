import { fmtNum, formatDeDate, toHHMM, toIsoDate } from "../helpers/format.js";
import { computeGridPlacement, normalizeTilesConfig } from "../helpers/tiles.js";
import { setCurrentLocale } from "../locale.js";

export const HeroComponentMixin = (Base) => class extends Base {

  _applyTileLayout(hasLocObj = true) {
    const root = this.shadowRoot;
    const grid = root?.getElementById("tiles-grid");
    const frame = root?.getElementById("ev-card-frame");
    if (!grid || !frame) return;

    const tiles = normalizeTilesConfig(this._config);
    const layoutMode = this._config.layout || "auto";
    const carPos = this._config.car_position || "left";

    frame.classList.remove("layout-auto", "layout-vertical", "layout-horizontal", "car-left", "car-right", "car-inline", "no-hero");
    frame.classList.add(`layout-${layoutMode}`, `car-${carPos}`);

    const heroTile = tiles.find((t) => t.id === "hero");
    if (!heroTile || !heroTile.visible) {
      frame.classList.add("no-hero");
    }

    const caps = this._getTileCapabilities(hasLocObj);
    const effectiveNonHero = [];
    for (const t of tiles) {
      const slot = root.getElementById(`slot-${t.id}`);
      if (!slot) continue;
      slot.dataset.size = t.size;
      const supported = caps[t.id] !== false;
      const isEffVisible = supported && t.visible;
      slot.classList.toggle("tile-user-hidden", !isEffVisible);
      grid.appendChild(slot);
      if (t.id !== "hero" && isEffVisible) {
        effectiveNonHero.push({ ...t, visible: true });
      }
    }

    const { rowCount } = computeGridPlacement(effectiveNonHero, 4);
    grid.style.setProperty("--ev-hero-rows", String(Math.max(1, rowCount)));
  }

  _syncLocaleAndStaticLabels() {
    const lang = this._lang();
    const cur = this._currency();
    const dUnit = this._distUnit();
    const isImp = this._isImperialDist();
    const isF = this._isFahrenheit();
    const loc = this._locale();
    setCurrentLocale(loc);

    const localeKey = `${lang}|${dUnit}|${isF ? "F" : "C"}|${cur.code}`;
    if (this._lastLocaleKey === localeKey) return;
    const prevDist = this._lastLocaleKey ? this._lastLocaleKey.split("|")[1] : "";
    this._lastLocaleKey = localeKey;

    // If distance system switched (km <-> mi) and user hasn't forced an explicit unit in config, reset consumption unit to match!
    if (prevDist && prevDist !== dUnit && (this._config.consumption_unit || "auto") === "auto") {
      this._consumptionUnit = "auto";
      this._userPickedConsumptionUnit = false;
    }

    const root = this.shadowRoot;
    if (!root) return;

    root.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = this._t(el.dataset.i18n);
    });
    root.querySelectorAll("[data-i18n-html]").forEach((el) => {
      el.innerHTML = this._t(el.dataset.i18nHtml);
    });
    root.querySelectorAll("[data-i18n-ph]").forEach((el) => {
      el.placeholder = this._t(el.dataset.i18nPh);
    });
    root.querySelectorAll("[data-i18n-title]").forEach((el) => {
      el.title = this._t(el.dataset.i18nTitle);
    });
    root.querySelectorAll("[data-i18n-aria]").forEach((el) => {
      el.setAttribute("aria-label", this._t(el.dataset.i18nAria));
    });
    root.querySelectorAll("[data-i18n-alt]").forEach((el) => {
      el.alt = this._t(el.dataset.i18nAlt);
    });
    root.querySelectorAll("[data-opt-dist]").forEach((btn) => {
      const km = Number(btn.dataset.optDist);
      if (Number.isFinite(km) && km > 0) btn.textContent = this._fmtDist(km, 0);
    });
    const catExpSub = root.querySelector('[data-i18n="cat_exp_sub"]');
    if (catExpSub) catExpSub.textContent = this._t("cat_exp_sub", { temp: this._fmtTempC(20) });
    root.querySelectorAll("[data-currency-sym]").forEach((el) => {
      el.textContent = cur.sym;
    });

    const weekUnitEl = root.getElementById("kpi-week-unit");
    if (weekUnitEl) weekUnitEl.textContent = dUnit;

    const weekHintEl = root.getElementById("st-week-tap-hint");
    if (weekHintEl) weekHintEl.textContent = this._t("tap_day_hint", { u: dUnit });

    const cost100Kicker = root.getElementById("st-cost-100-kicker");
    if (cost100Kicker) cost100Kicker.textContent = this._t("cost_per_100", { u: dUnit });

    // Update climate preset temperature chips (°C vs °F)
    const tempChips = root.querySelectorAll("#sh-temp-chips .chip-btn");
    const presets = isF ? [66, 70, 72, 75] : [19, 21, 22, 24];
    const tUnit = this._tempUnit();
    tempChips.forEach((btn, i) => {
      if (presets[i] != null) {
        btn.dataset.temp = String(presets[i]);
        btn.textContent = `${presets[i]} ${tUnit}`;
      }
    });

    // Update camping interval chips label (Min / min)
    const minU = this._t("min_unit");
    root.querySelectorAll("#sh-camp-interval-chips .chip-btn").forEach((btn) => {
      btn.textContent = `${btn.dataset.interval} ${minU}`;
    });
  }

  _updateValues() {
    if (!this._built) return;
    this._refreshDiscovery();
    this._syncThemeClass();
    this._syncLocaleAndStaticLabels();

    const c = this._config;
    const root = this.shadowRoot;
    const sum = this._computeStatsSummary();

    const socId = this._eff("soc_entity");
    const rangeId = this._eff("range_entity");
    const odoId = this._eff("odometer_entity");
    const locId = this._eff("location_entity");
    const climateId = this._eff("climate_entity");
    const climateStatusId = this._eff("climate_status_entity");
    const climateTempId = this._eff("climate_temp_entity");
    const climateTimerSwId = this._eff("climate_timer_switch");
    const climateTimerTimeId = this._eff("climate_timer_time");
    const defrostFrontId = this._eff("defrost_front_entity") || this._config.climate_extra_entity || "";
    const defrostRearId = this._eff("defrost_rear_entity");
    const seatLeftId = this._eff("seat_left_entity");
    const seatRightId = this._eff("seat_right_entity");
    const campModeId = this._eff("camp_mode_entity");
    const campIntervalId = this._eff("camp_interval_entity");
    const campMinSocId = this._eff("camp_min_soc_entity");
    const limitId = this._eff("charge_limit_entity");
    const chargeSwId = this._eff("charge_switch_entity");
    const chargeTimerSwId = this._eff("charge_timer_switch");
    const chargeTimerTimeId = this._eff("charge_timer_time");

    root.getElementById("title").textContent = this._resolveTitle();
    const subEl = root.getElementById("subtitle");
    if (c.subtitle) {
      subEl.textContent = c.subtitle;
      subEl.classList.remove("hidden");
    } else {
      subEl.classList.add("hidden");
    }

    const socNum = this._getNumber(socId, 0);
    const soc = Math.min(100, Math.max(0, Math.round(socNum)));
    const cap = this._getCapacityKwh();
    const storedKwh = Math.round((soc / 100) * cap);
    const isCharging = this._isCharging();
    const isPlugged = this._isPlugged();
    const kwNum = this._getPowerKw();
    const kwStr = fmtNum(kwNum, 1);
    const limitNum = this._getNumber(limitId, null);
    const dUnit = this._distUnit();

    const rangeInfo = this._getRangeDisplay();
    const rangeNum = rangeInfo.value;
    const rangeUnit = rangeInfo.unit;

    const setBtn = root.getElementById("settings-btn");
    if (setBtn) {
      const canAdmin = Boolean(this._hass?.user?.is_admin && this._integrationEntry?.entry_id);
      setBtn.classList.toggle("hidden", !canAdmin);
    }
    if (typeof this._syncWrappedBanner === "function") this._syncWrappedBanner();
    if (typeof this._syncWhatsNewBanner === "function") this._syncWhatsNewBanner();
    const lockState = this._getLockState(this._eff("lock_entity"));
    const railShown = typeof this._renderHeroStatusRail === "function" ? Boolean(this._renderHeroStatusRail(lockState)) : false;

    const lockBadge = root.getElementById("lock-badge");
    const lockBadgeIcon = root.getElementById("lock-badge-icon");
    if (lockBadge && lockBadgeIcon) {
      if (lockState && !railShown) {
        lockBadge.classList.remove("hidden", "is-locked", "is-unlocked");
        lockBadge.classList.add(lockState.status === "unlocked" ? "is-unlocked" : "is-locked");
        lockBadgeIcon.setAttribute("icon", lockState.icon);
        lockBadge.title = lockState.label;
        lockBadge.setAttribute("aria-label", lockState.label);
      } else {
        lockBadge.classList.add("hidden");
      }
    }

    const pill = root.getElementById("status-pill");
    const pillIcon = root.getElementById("pill-icon");
    const pillText = root.getElementById("pill-text");
    if (c.show_status_pill !== false) {
      pill.classList.remove("hidden", "pill-idle", "pill-plugged", "pill-charging");
      if (isCharging) {
        pill.classList.add("pill-charging");
        pillIcon.setAttribute("icon", "mdi:lightning-bolt");
        pillText.textContent = kwNum > 0 ? `${kwStr} kW` : "";
        pill.title = kwNum > 0 ? this._t("charging_kw", { kw: kwStr }) : this._t("charging_short");
      } else if (isPlugged) {
        pill.classList.add("pill-plugged");
        pillIcon.setAttribute("icon", "mdi:refresh");
        const tsShort = toHHMM(Date.parse(this._getStateObj(socId)?.last_updated || "") || Date.now());
        pillText.textContent = tsShort;
        pill.title = this._t("plugged_short", { t: tsShort });
      } else {
        pill.classList.add("pill-idle");
        pillIcon.setAttribute("icon", "mdi:refresh");
        pillText.textContent = this._formatLastUpdated(true);
        pill.title = this._formatLastUpdated(false);
      }
      pillText.classList.toggle("hidden", !pillText.textContent);
    } else {
      pill.classList.add("hidden");
    }

    const rawOdoKm = this._getOdoKm();
    const subOdoVal =
      this._integrationEntry?.sub_odo_km != null && Number.isFinite(Number(this._integrationEntry.sub_odo_km))
        ? Number(this._integrationEntry.sub_odo_km)
        : null;
    const useSubOdo =
      subOdoVal !== null &&
      this._integrationEntry?.settings?.sub_odometer_enabled !== false &&
      (rawOdoKm === null || Math.abs(subOdoVal - rawOdoKm) <= 1.2);
    const odoKm = useSubOdo ? subOdoVal : rawOdoKm;
    const odoFormatted = odoKm !== null ? this._fmtDist(odoKm, useSubOdo ? 1 : 0) : null;
    const showOdoAbove = Boolean(odoFormatted) && (c.odometer_position || "above_car") !== "hidden";
    root.getElementById("odo-above").classList.toggle("hidden", !showOdoAbove);
    root.querySelectorAll(".odo-val").forEach((el) => (el.textContent = odoFormatted || `– ${dUnit}`));

    root.getElementById("car-stage").classList.toggle("is-charging", isCharging);
    root.getElementById("hero-only-btn").classList.toggle("is-charging", isCharging);
    root.getElementById("tile-battery").classList.toggle("is-charging", isCharging);
    const targetImg = this._resolveCarImage(isCharging, isPlugged);
    const carImg = root.getElementById("car-img");
    if (this._currentImgSrc !== targetImg) {
      this._currentImgSrc = targetImg;
      carImg.src = targetImg;
    }

    const rawSocFloat = this._getNumber(socId, null);
    const odoNow = this._getNumber(odoId, null);
    let displaySocText = "–";
    if (socId && rawSocFloat !== null) {
      if (this._config.sub_soc_estimation !== false && !isCharging) {
        const backendSubEntity = this._eff("sub_soc_entity");
        const backendSubSensor = backendSubEntity ? this._getNumber(backendSubEntity, null) : null;
        const backendSubPayload =
          this._integrationEntry?.sub_soc != null && Number.isFinite(Number(this._integrationEntry.sub_soc))
            ? Number(this._integrationEntry.sub_soc)
            : null;
        const backendSub = backendSubSensor !== null ? backendSubSensor : backendSubPayload;

        if (backendSub !== null && Math.abs(backendSub - rawSocFloat) <= 1.5) {
          displaySocText = fmtNum(backendSub, 1);
        } else if (odoNow !== null && odoNow > 0 && this._haOdoPts.length >= 2 && this._haSocPts.length >= 2) {
          const avgConsEst = this._computeStatsSummary().avgCons || 17.5;
          const liveSub = this._computeSubSocAtTs(this._haOdoPts, this._haSocPts, Date.now(), avgConsEst, "end");
          displaySocText = liveSub != null ? fmtNum(liveSub, 1) : String(soc);
        } else {
          displaySocText = String(soc);
        }
      } else {
        displaySocText = String(soc);
      }
    }
    root.getElementById("soc-val").textContent = displaySocText;
    const showRange = c.show_range !== false && Boolean(rangeId) && rangeNum !== null;
    root.getElementById("range-inline-wrap").classList.toggle("hidden", !showRange);
    if (showRange) {
      root.getElementById("range-val").textContent = Math.round(rangeNum);
      root.getElementById("range-unit").textContent = rangeUnit;
    }

    const sparkPts =
      this._socHistory24h.length >= 2 ? this._socHistory24h : this._getFallbackSoc24h(soc);
    this._renderMiniSparkline(root.getElementById("mini-soc-sparkline"), sparkPts);

    this._updateLiveChargeTracker(isCharging, soc, kwNum);
    const liveChg = isCharging ? this._getActiveChargeData() : null;

    const target = liveChg ? liveChg.target : limitNum !== null && limitNum > soc ? Math.round(limitNum) : soc < 80 ? 80 : 100;
    const timeEntity = target === 80 ? c.time_to_80_entity : target === 100 ? c.time_to_100_entity : null;
    let mins = liveChg ? liveChg.minsRemaining : this._getNumber(timeEntity, null);
    if (mins === null && isCharging && kwNum > 0.5) {
      const kwhNeeded = Math.max(0, ((target - soc) / 100) * cap);
      mins = (kwhNeeded / kwNum) * 60;
    }

    const footLeft = root.getElementById("foot-left");
    const footRight = root.getElementById("foot-right");
    if (isCharging) {
      footLeft.textContent = mins !== null ? `${this._formatDuration(mins)} → ${target}%` : this._t("charging_active");
      footRight.textContent = `${kwStr} kW`;
    } else if (isPlugged) {
      footLeft.textContent = this._t("plugged");
      footRight.textContent = limitNum !== null ? this._t("limit_short", { v: Math.round(limitNum) }) : `~${storedKwh} kWh`;
    } else {
      const v2xFoot = this._getV2xInfo();
      if (v2xFoot.active && v2xFoot.powerKw > 0.05) {
        footLeft.textContent = this._t("v2x_tile_active");
        footRight.textContent = `-${fmtNum(v2xFoot.powerKw, 1)} kW`;
      } else {
        footLeft.textContent = limitNum !== null ? this._t("limit_short", { v: Math.round(limitNum) }) : this._t("ready");
        footRight.textContent = `~${storedKwh} kWh`;
      }
    }

    const lowColor = !isCharging && soc <= 20 ? "#ef4444" : !isCharging && soc <= 30 ? "#f59e0b" : null;
    const batStep = Math.max(10, Math.min(100, Math.round(soc / 10) * 10));
    const batIconName = isCharging
      ? batStep >= 100
        ? "mdi:battery-charging-100"
        : `mdi:battery-charging-${batStep}`
      : batStep >= 100
      ? "mdi:battery"
      : `mdi:battery-${batStep}`;
    const batOnlyIcon = root.getElementById("bat-only-icon");
    if (batOnlyIcon) {
      batOnlyIcon.setAttribute("icon", batIconName);
      batOnlyIcon.style.color = lowColor || "";
    }
    const fill = root.getElementById("bar-fill");
    fill.style.width = `${soc}%`;
    fill.style.background = lowColor || "var(--ev-accent)";
    fill.classList.toggle("shimmer", isCharging);
    root.getElementById("bar-mark-80").classList.toggle("hidden", c.show_80_mark === false);

    const mMo = this._getConsumptionTileMetrics(sum);
    root.getElementById("kpi-cons-val").textContent = `${mMo.isEstimated ? "~" : ""}${this._fmtConsumptionVal(mMo.cons)}`;
    root.getElementById("kpi-cons-unit").textContent = this._consumptionUnitLabel();
    const costSubEl = root.getElementById("kpi-cost-sub");
    const priceIsEst = Boolean(this._integrationEntry?.estimates?.price_estimated);
    const costTilde = mMo.isEstimated || priceIsEst ? "~" : "";
    costSubEl.textContent = mMo.isEstimated
      ? `${this._t("estimated")} · ~${this._fmtMoney(mMo.costPer100Disp, 2)}/100 ${dUnit}`
      : `${this._t("cons_month_short", { m: mMo.monthShort })} · ${costTilde}${this._fmtMoney(mMo.costPer100Disp, 2)}/100 ${dUnit}`;
    costSubEl.title = mMo.isEstimated
      ? this._t("estimated")
      : mMo.blended
      ? `${mMo.monthShort}: ${fmtNum(this._convDist(mMo.curKm), 0)} ${dUnit} (${mMo.curWeightPct} % + ${100 - mMo.curWeightPct} % ${mMo.usedPrevMonth ? "Vormonat" : "Basis"})`
      : `${mMo.monthShort}: ${fmtNum(this._convDist(mMo.curKm), 0)} ${dUnit}`;

    // Dynamische Verbrauch-Sparkline (letzte 8 Fahrten) + Trend-Pill vs. Monatsdurchschnitt
    const consTrips = this._trips
      .filter((t) => Number(t.consumption) >= 6 && Number(t.consumption) <= 55)
      .slice(0, 8)
      .reverse();
    const consVals = consTrips.map((t) => this._convConsumption(Number(t.consumption)));
    const avgDisp = this._convConsumption(mMo.cons);
    this._renderMiniValueSparkline(
      root.getElementById("mini-cons-sparkline"),
      consVals.length >= 2 ? consVals : [avgDisp, avgDisp],
      "grad-mini-cons"
    );
    const consTrendEl = root.getElementById("kpi-cons-trend");
    if (mMo.isEstimated && consVals.length === 0) {
      consTrendEl.textContent = this._t("estimated");
      consTrendEl.classList.remove("hidden", "is-high");
      consTrendEl.classList.add("is-neutral");
    } else if (consVals.length >= 1) {
      const latestKwh100 = Number(consTrips[consTrips.length - 1].consumption);
      const latestDisp = consVals[consVals.length - 1];
      const diffDisp = latestDisp - avgDisp;
      const diffKwh100 = latestKwh100 - mMo.cons;
      const dDigits = this._consumptionDigits();
      const higherBetter = this._isHigherBetterConsumption();
      const isWorse = higherBetter ? diffDisp < 0 : diffKwh100 > 0;
      consTrendEl.classList.remove("hidden", "is-high", "is-neutral");
      if (Math.abs(diffKwh100) < 0.4) {
        consTrendEl.textContent = `≈ ${this._avgMark()}`;
        consTrendEl.classList.add("is-neutral");
      } else if (diffDisp > 0) {
        consTrendEl.innerHTML = `<ha-icon class="ev-ico-inline" icon="mdi:trending-up"></ha-icon>+${fmtNum(Math.abs(diffDisp), dDigits)}`;
        if (isWorse) consTrendEl.classList.add("is-high");
      } else {
        consTrendEl.innerHTML = `<ha-icon class="ev-ico-inline" icon="mdi:trending-down"></ha-icon>-${fmtNum(Math.abs(diffDisp), dDigits)}`;
        if (isWorse) consTrendEl.classList.add("is-high");
      }
    } else {
      consTrendEl.classList.add("hidden");
    }

    root.getElementById("kpi-week-val").textContent = fmtNum(this._convDist(sum.weekKm), 0);
    const lastTrip = this._trips[0];
    root.getElementById("kpi-trips-sub").textContent = lastTrip
      ? this._t("last_trip_short", { dist: this._fmtDist(lastTrip.km, 0) })
      : this._t("last_7_days");

    const miniDays = this._odoDaily.length
      ? this._odoDaily
      : Array.from({ length: 7 }, (_, i) => {
          const d = new Date();
          d.setDate(d.getDate() - (6 - i));
          const iso = toIsoDate(d);
          const km = this._trips.filter((t) => t.date === iso).reduce((s, t) => s + t.km, 0);
          return { date: iso, value: km };
        });
    this._renderMiniWeekBars(root.getElementById("mini-trips-bars"), miniDays);

    const cutoff7d = toIsoDate(new Date(Date.now() - 6 * 86400 * 1000));
    const weekTripCount = this._trips.filter((t) => t.date && t.date >= cutoff7d).length;
    const tripsBadgeEl = root.getElementById("kpi-trips-badge");
    if (weekTripCount > 0) {
      const longLbl = `${weekTripCount} ${weekTripCount === 1 ? this._t("trip_one") : this._t("trip_many")}`;
      tripsBadgeEl.innerHTML = `<span class="pill-long">${longLbl}</span><span class="pill-short">${weekTripCount}×</span>`;
      tripsBadgeEl.classList.remove("hidden", "is-neutral");
    } else {
      tripsBadgeEl.classList.add("hidden");
    }

    const climateObj = this._getStateObj(climateId);
    const climateOn = this._isClimateActive();
    const climateTemp = this._getClimateTemperature();
    const climateTimerOn = this._isActive(climateTimerSwId);
    const campOn = this._isActive(campModeId);
    const campIntervalNum = this._getNumber(campIntervalId, null);
    const campMinSocNum = this._getNumber(campMinSocId, null);
    const chargeTimerOn = this._isActive(chargeTimerSwId);

    const btnClimate = root.getElementById("btn-climate");
    const climateSub = root.getElementById("climate-sub");
    btnClimate.classList.toggle("is-climate-on", climateOn && !campOn);
    btnClimate.classList.toggle("is-camp-on", campOn);
    if (campOn) {
      climateSub.innerHTML =
        climateTemp != null
          ? `<ha-icon class="camp-sub-ico" icon="mdi:tent"></ha-icon><span>${this._fmtTemp(climateTemp)}</span>`
          : `<ha-icon class="camp-sub-ico" icon="mdi:tent"></ha-icon><span>${this._t("active")}</span>`;
    } else if (climateOn) {
      climateSub.textContent = climateTemp != null ? this._t("active_temp", { temp: this._fmtTemp(climateTemp) }) : this._t("active");
    } else if (climateTimerOn && climateTimerTimeId) {
      climateSub.textContent = this._t("timer_time", { t: this._extractTimeHHMM(climateTimerTimeId) });
    } else if (climateObj) {
      const domain = climateId.split(".")[0];
      climateSub.textContent = domain === "button" || domain === "script" ? this._t("start") : this._t("off");
    } else {
      climateSub.textContent = this._t("control");
    }

    const btnCharge = root.getElementById("btn-charge");
    const chargeSub = root.getElementById("charge-sub");
    btnCharge.classList.toggle("is-charge-on", isCharging || chargeTimerOn);
    if (isCharging) {
      chargeSub.textContent = this._t("charging_kw", { kw: kwStr });
    } else if (chargeTimerOn && chargeTimerTimeId) {
      chargeSub.textContent = this._t("planned_time", { t: this._extractTimeHHMM(chargeTimerTimeId) });
    } else if (this._charges.length > 0) {
      chargeSub.textContent = this._t("sessions_planner", { n: this._charges.length });
    } else {
      chargeSub.textContent = this._t("plan_history");
    }

    const locObj = this._getStateObj(locId);
    if (locObj) {
      const zone = this._formatZoneName(locObj.state);
      const lat = parseFloat(locObj.attributes?.latitude);
      const lon = parseFloat(locObj.attributes?.longitude);

      let locText = this._t("loc_unknown");
      if (zone) {
        locText = zone;
      } else if (Number.isFinite(lat) && Number.isFinite(lon)) {
        const key = this._geoKey(lat, lon);
        const geo = this._geoCache[key];
        if (geo) {
          locText =
            geo.streetFull && geo.city && geo.streetFull !== geo.city
              ? `${geo.streetFull}, ${geo.city}`
              : geo.streetFull || geo.city || this._t("away");
        } else {
          locText = `${lat.toFixed(4)}, ${lon.toFixed(4)}`;
          if (this._pendingCurrentGeo !== key) {
            this._pendingCurrentGeo = key;
            this._fetchGeoAddress(lat, lon)
              .then(() => {
                this._pendingCurrentGeo = "";
                this._updateValues();
              })
              .catch(() => {
                this._pendingCurrentGeo = "";
              });
          }
        }
      }
      root.getElementById("loc-text").textContent = locText;
      if (typeof this._updateLocationMiniMap === "function") this._updateLocationMiniMap(lat, lon);
    } else if (typeof this._updateLocationMiniMap === "function") {
      this._updateLocationMiniMap(NaN, NaN);
    }

    this._applyTileLayout(Boolean(locObj));

    const isIgnOn = this._isIgnitionOn();
    root.getElementById("sh-bat-status").textContent = isCharging
      ? this._t("charging_active_kw", { kw: kwStr })
      : isPlugged
      ? this._t("cable_paused")
      : isIgnOn
      ? this._t("driving_ign")
      : this._t("ready");
    const modalSocVal = this._getLiveDisplaySoc(true);
    const modalSocText =
      socId && modalSocVal !== null
        ? this._config.sub_soc_estimation !== false && !isCharging
          ? `${fmtNum(modalSocVal, 1)} %`
          : `${Math.round(modalSocVal)} %`
        : "– %";
    const modalStoredKwh =
      modalSocVal !== null
        ? fmtNum((modalSocVal / 100) * cap, this._config.sub_soc_estimation !== false && !isCharging ? 1 : 0)
        : String(storedKwh);
    root.getElementById("sh-bat-soc").textContent = modalSocText;
    root.getElementById("sh-bat-kwh").textContent = `~${modalStoredKwh} / ${cap} kWh`;
    root.getElementById("sh-bat-range").textContent = rangeNum !== null ? `${Math.round(rangeNum)} ${rangeUnit}` : `– ${dUnit}`;
    const effSocFor100 = modalSocVal !== null && modalSocVal >= 5 ? modalSocVal : soc;
    const est100 = rangeNum !== null && effSocFor100 >= 5 ? Math.round((rangeNum / effSocFor100) * 100) : null;
    root.getElementById("sh-bat-100").textContent = est100 ? `~${est100} ${rangeUnit} (100%)` : this._t("projection");
    const batConsEl = root.getElementById("sh-bat-cons");
    if (batConsEl) batConsEl.textContent = this._fmtConsumptionVal(sum.avgCons);
    const batConsU = root.getElementById("sh-bat-cons-unit");
    if (batConsU) batConsU.textContent = this._consumptionUnitLabel();

    const haLimitSwId = this._eff("ha_charge_limit_switch");
    const haLimitOn = this._isActive(haLimitSwId);
    const limitCard = root.getElementById("sh-limit-card");
    const isEditableLimit = Boolean(limitId && (limitId.startsWith("number.") || limitId.startsWith("input_number.")));
    const effLimit = this._snapLimit(limitNum !== null ? limitNum : this._localChargeLimit);

    limitCard.classList.remove("hidden");
    root.getElementById("sh-limit-hint").classList.add("hidden");
    const haSwEl = root.getElementById("sh-ha-limit-sw");
    haSwEl.classList.toggle("hidden", !haLimitSwId);
    haSwEl.classList.toggle("on", haLimitOn);
    root.getElementById("sh-limit-title").textContent = haLimitSwId ? this._t("ha_charge_limit") : this._t("charge_limit");
    root.getElementById("sh-limit-sub").textContent = haLimitSwId
      ? haLimitOn
        ? this._t("ha_limit_on")
        : this._t("ha_limit_off")
      : isEditableLimit
      ? this._t("limit_sub_edit")
      : this._t("limit_sub_local");

    const slider = root.getElementById("sh-limit-slider");
    slider.min = "20";
    slider.max = "100";
    slider.step = "5";
    slider.classList.remove("hidden");
    root.getElementById("sh-limit-chips").classList.remove("hidden");
    if (root.activeElement !== slider) {
      slider.value = String(effLimit);
      root.getElementById("sh-limit-val").textContent = `${effLimit} %`;
    }
    this._paintLimitSlider(slider, Number(slider.value));
    root.querySelectorAll("#sh-limit-chips .chip-btn").forEach((btn) => {
      btn.classList.toggle("active", effLimit === Number(btn.dataset.limit));
    });

    const planTabBtn = root.getElementById("charge-tab-plan-btn");
    if (planTabBtn) {
      planTabBtn.textContent = isCharging ? this._t("tab_active_charge") : this._t("tab_planned_charge");
    }

    root.getElementById("sh-charge-status").textContent = isCharging
      ? this._t("charging_active_kw", { kw: kwStr })
      : chargeTimerOn && chargeTimerTimeId
      ? this._t("planned_for", { t: this._t("time_oclock", { t: this._extractTimeHHMM(chargeTimerTimeId) }) })
      : isPlugged
      ? this._t("plugged_paused")
      : this._t("no_charge_active");

    root.getElementById("sh-charge-kw").textContent = `${kwStr} kW`;
    if (liveChg) {
      root.getElementById("sh-charge-eta").textContent = `Max ${fmtNum(liveChg.peakKw, 1)} · ${this._avgMark()} ${fmtNum(liveChg.avgKw, 1)} kW`;
      root.getElementById("sh-charge-right-kicker").textContent = this._t("expected_end");
      root.getElementById("sh-charge-limit-read").textContent = liveChg.etaTimeStr;
      const tapTag = liveChg.etaIncludesPause ? ` (${this._t("eta_incl_pause")})` : liveChg.taperingApplied ? " (Tapering)" : "";
      root.getElementById("sh-charge-soc-read").textContent =
        liveChg.minsRemaining !== null && liveChg.socCurrent < liveChg.target
          ? this._t("remaining_eta", { dur: this._formatDuration(liveChg.minsRemaining), tap: tapTag, s0: liveChg.socCurrent, s1: liveChg.target })
          : this._t("soc_target", { s0: liveChg.socCurrent, s1: liveChg.target });
    } else {
      const plan = this._integrationEntry?.smart_charge_plan || null;
      root.getElementById("sh-charge-eta").textContent = isPlugged ? this._t("cable_connected") : this._t("not_plugged");
      if (chargeTimerOn && plan?.phase === "paused_waiting" && plan.endTime) {
        root.getElementById("sh-charge-right-kicker").textContent = this._t("expected_end");
        root.getElementById("sh-charge-limit-read").textContent = this._t("time_oclock", { t: plan.endTime });
        root.getElementById("sh-charge-soc-read").textContent = this._t("eta_paused_sub", { start: plan.startTime || "--:--", s0: soc, s1: plan.targetSoc ?? effLimit });
      } else {
        root.getElementById("sh-charge-right-kicker").textContent = this._t("target_limit");
        root.getElementById("sh-charge-limit-read").textContent = `${effLimit} %`;
        root.getElementById("sh-charge-soc-read").textContent = socId ? this._t("current_soc", { v: soc }) : this._t("soc_unknown");
      }
    }
    if (root.getElementById("sheet-charge")?.open && this._chargeTab === "plan") {
      this._renderLiveChargeSection();
    }

    const hasChargeTimer = Boolean(chargeTimerSwId || chargeTimerTimeId);
    root.getElementById("sh-charge-timer-card").classList.toggle("hidden", !hasChargeTimer);
    if (hasChargeTimer) {
      const sw = root.getElementById("sh-charge-timer-sw");
      sw.classList.toggle("hidden", !chargeTimerSwId);
      sw.classList.toggle("on", chargeTimerOn);
      root.getElementById("sh-charge-timer-time-row").classList.toggle("hidden", !chargeTimerTimeId);
      if (chargeTimerTimeId) {
        const inp = root.getElementById("sh-charge-timer-input");
        if (root.activeElement !== inp) inp.value = this._extractTimeHHMM(chargeTimerTimeId);
      }
    }
    this._renderChargePlannerDetails();

    const chargePauseId = this._eff("charge_pause_entity");
    const shChargeToggle = root.getElementById("sh-charge-toggle");
    if (chargeSwId || chargePauseId) {
      const domain = (chargeSwId || chargePauseId).split(".")[0];
      const planPhase = this._integrationEntry?.smart_charge_plan?.phase;
      const limitStopped = Boolean(this._integrationEntry?.settings?.ha_charge_limit_active && Number(soc) >= Number(effLimit));
      const isPausedResume = !isCharging && (planPhase === "paused_waiting" || limitStopped);
      const swOn = isCharging;
      shChargeToggle.classList.remove("hidden");
      shChargeToggle.classList.toggle("primary", !swOn);
      if (isCharging && (chargePauseId || (chargeSwId && domain !== "button" && domain !== "script"))) {
        root.getElementById("sh-charge-toggle-text").textContent = this._t("pause_charge");
      } else if (isPausedResume && chargeSwId) {
        root.getElementById("sh-charge-toggle-text").textContent = this._t("resume_charge");
      } else if (domain === "button" || domain === "script") {
        root.getElementById("sh-charge-toggle-text").textContent = chargeSwId ? this._t("start_charge") : this._t("pause_charge");
      } else {
        root.getElementById("sh-charge-toggle-text").textContent = swOn ? this._t("pause_charge") : this._t("start_charge");
      }
    } else {
      shChargeToggle.classList.add("hidden");
    }

    root.getElementById("sh-charge-plan-hint").classList.toggle("hidden", Boolean(hasChargeTimer || chargeSwId || this._integrationEntry?.evcc?.configured));

    root.getElementById("sh-climate-badge").classList.toggle("is-climate-on", climateOn || campOn);
    root.getElementById("sh-climate-status").textContent = campOn
      ? climateTemp != null
        ? this._t("camp_active_target", { temp: this._fmtTemp(climateTemp) })
        : this._t("camp_active")
      : climateOn
      ? climateTemp != null
        ? this._t("climate_active_target", { temp: this._fmtTemp(climateTemp) })
        : this._t("climate_running")
      : this._t("climate_off");

    const shClimateToggle = root.getElementById("sh-climate-toggle");
    if (climateId) {
      const domain = climateId.split(".")[0];
      shClimateToggle.classList.remove("hidden");
      shClimateToggle.classList.toggle("climate-on", climateOn);
      root.getElementById("sh-climate-toggle-text").textContent =
        domain === "button" || domain === "script"
          ? this._t("precond_start")
          : climateOn
          ? this._t("climate_stop")
          : this._t("climate_start");
    } else {
      shClimateToggle.classList.add("hidden");
    }

    const climUsageCard = root.getElementById("sh-climate-usage-card");
    const climStats = this._integrationEntry?.climate_stats || null;
    const showClimUsage = Boolean((climateId || climateStatusId) && (this._integrationEntry || climStats));
    if (climUsageCard) {
      climUsageCard.classList.toggle("hidden", !showClimUsage);
      if (showClimUsage) {
        const avgPrice = this._computeStatsSummary().avgPrice || this._getFallbackPricePerKwh();
        const activeSess = climStats?.active_session || null;
        const lastSess = climStats?.last_session || null;
        const liveKwh = activeSess && !activeSess.gridPowered ? Number(activeSess.kwh) || 0 : 0;
        const liveSoc = activeSess && !activeSess.gridPowered ? Number(activeSess.socDrop) || 0 : 0;
        const totKwh = (Number(climStats?.total_kwh) || 0) + liveKwh;
        const totSoc = (Number(climStats?.total_soc_pct) || 0) + liveSoc;
        const totCnt = (Number(climStats?.total_sessions) || 0) + (activeSess ? 1 : 0);

        const liveEl = root.getElementById("sh-clim-usage-live");
        if (liveEl) {
          if (activeSess) {
            const durStr = this._formatDuration(Math.max(1, Number(activeSess.duration) || 1));
            if (activeSess.gridPowered) {
              liveEl.innerHTML = `${this._ico("mdi:lightning-bolt", "tone-accent")}${this._escXml(this._t("clim_usage_live_grid", { dur: durStr }))}`;
            } else {
              const tilde = activeSess.estimated ? "~" : "";
              const valStr = `${tilde}${fmtNum(liveKwh, 1)} kWh (${tilde}${fmtNum(liveSoc, 1)} %)`;
              liveEl.innerHTML = `${this._ico("mdi:snowflake", "tone-climate")}${this._escXml(this._t("clim_usage_live", { dur: durStr, val: valStr }))}`;
            }
            liveEl.classList.remove("hidden");
          } else {
            liveEl.classList.add("hidden");
          }
        }

        root.getElementById("sh-clim-total-kwh").textContent = `${fmtNum(totKwh, 1)} kWh`;
        root.getElementById("sh-clim-total-pct").textContent = this._t("clim_usage_bat_pct", {
          pct: fmtNum(totSoc, totSoc >= 100 ? 0 : 1),
        });
        const sessLbl =
          totCnt === 1
            ? this._t("clim_usage_sess_one")
            : this._t("clim_usage_sess_many", { n: totCnt });
        const costPart = totKwh > 0.05 ? ` · ~${this._fmtMoney(totKwh * avgPrice, 2)}` : "";
        root.getElementById("sh-clim-total-sub").textContent = `${sessLbl}${costPart}`;

        const lastKwhEl = root.getElementById("sh-clim-last-kwh");
        const lastPctEl = root.getElementById("sh-clim-last-pct");
        const lastSubEl = root.getElementById("sh-clim-last-sub");
        if (lastSess) {
          if (lastSess.gridPowered) {
            lastKwhEl.textContent = `0,0 kWh`;
            lastPctEl.innerHTML = `${this._ico("mdi:lightning-bolt", "tone-accent")}${this._escXml(this._t("clim_usage_grid"))}`;
          } else {
            const tilde = lastSess.estimated ? "~" : "";
            const lKwh = Number(lastSess.kwh) || 0;
            const lSoc = Number(lastSess.socDrop) || 0;
            lastKwhEl.textContent = `${tilde}${fmtNum(lKwh, 1)} kWh`;
            lastPctEl.textContent = `${tilde}${this._t("clim_usage_bat_pct", { pct: fmtNum(lSoc, 1) })}`;
          }
          const dPart = lastSess.date ? formatDeDate(lastSess.date) : "";
          const tPart = lastSess.time ? (lastSess.endTime ? `${lastSess.time}–${lastSess.endTime}` : lastSess.time) : "";
          const durPart = Number(lastSess.duration) > 0 ? this._formatDuration(Number(lastSess.duration)) : "";
          lastSubEl.textContent = [dPart, tPart, durPart].filter(Boolean).join(" · ");
        } else {
          lastKwhEl.textContent = "–";
          lastPctEl.textContent = "";
          lastSubEl.textContent = this._t("clim_usage_none");
        }

        const sbRowEl = root.getElementById("sh-clim-standby-row");
        const sbValEl = root.getElementById("sh-clim-standby-val");
        const sbStatsClim = this._integrationEntry?.standby_stats || null;
        if (sbRowEl && sbValEl) {
          if (sbStatsClim) {
            const sKwh = Number(sbStatsClim.total_kwh) || 0;
            const sPctDay = Number(sbStatsClim.avg_pct_per_day) || 0;
            const sHours = Number(sbStatsClim.total_parked_hours) || 0;
            sbValEl.textContent =
              sHours >= 2
                ? `${this._t("standby_per_day", { pct: fmtNum(sPctDay, 1) })} · ${fmtNum(sKwh, 1)} kWh`
                : `${fmtNum(sKwh, 1)} kWh`;
            sbRowEl.classList.remove("hidden");
          } else {
            sbRowEl.classList.add("hidden");
          }
        }

        const cTileVal = root.getElementById("sh-clim-tile-val");
        const cTileSub = root.getElementById("sh-clim-tile-sub");
        if (cTileVal) cTileVal.textContent = `${fmtNum(totKwh, 1)} kWh`;
        if (cTileSub) {
          cTileSub.textContent = `${sessLbl}${costPart}`;
        }
      }
    }

    const hasTemp = Boolean(climateTempId) || (Boolean(climateId) && climateId.startsWith("climate."));
    root.getElementById("sh-temp-card").classList.toggle("hidden", !hasTemp);
    if (hasTemp) {
      const tVal = climateTemp ?? (this._isFahrenheit() ? 70 : 21);
      root.getElementById("sh-temp-val").textContent = this._fmtTemp(tVal);
      root.querySelectorAll("#sh-temp-chips .chip-btn").forEach((btn) => {
        btn.classList.toggle("active-climate", Math.abs(Number(btn.dataset.temp) - tVal) < (this._isFahrenheit() ? 0.6 : 0.25));
      });
    }

    const hasClimateTimer = Boolean(climateTimerSwId || climateTimerTimeId);
    root.getElementById("sh-climate-timer-card").classList.toggle("hidden", !hasClimateTimer);
    if (hasClimateTimer) {
      const sw = root.getElementById("sh-climate-timer-sw");
      sw.classList.toggle("hidden", !climateTimerSwId);
      sw.classList.toggle("on-climate", climateTimerOn);
      root.getElementById("sh-climate-timer-time-row").classList.toggle("hidden", !climateTimerTimeId);
      if (climateTimerTimeId) {
        const inp = root.getElementById("sh-climate-timer-input");
        if (root.activeElement !== inp) inp.value = this._extractTimeHHMM(climateTimerTimeId);
      }
    }

    const hasComfort = Boolean(defrostFrontId || defrostRearId || seatLeftId || seatRightId);
    root.getElementById("sh-comfort-card").classList.toggle("hidden", !hasComfort);

    const updateDefrostBtn = (btnId, subId, entityId) => {
      const btn = root.getElementById(btnId);
      const has = Boolean(entityId);
      btn.classList.toggle("hidden", !has);
      if (!has) return;
      const on = this._isActive(entityId);
      const domain = entityId.split(".")[0];
      btn.classList.toggle("is-heat-on", on);
      root.getElementById(subId).textContent =
        domain === "button" || domain === "script" ? this._t("trigger") : on ? this._t("on") : this._t("off");
    };

    const updateSeatBtn = (btnId, subId, barsId, entityId) => {
      const btn = root.getElementById(btnId);
      const has = Boolean(entityId);
      btn.classList.toggle("hidden", !has);
      if (!has) return;
      const st = this._getSeatState(entityId);
      btn.classList.toggle("is-heat-on", st.active && st.mode === "heat");
      btn.classList.toggle("is-cool-on", st.active && st.mode === "cool");
      root.getElementById(subId).textContent = st.label;
      const barsWrap = root.getElementById(barsId);
      barsWrap.classList.toggle("hidden", st.maxLevel <= 1);
      barsWrap.querySelectorAll(".comfort-bar").forEach((bar, idx) => {
        bar.classList.toggle("lit", st.active && idx < st.level);
      });
    };

    updateDefrostBtn("sh-defrost-front-btn", "sh-defrost-front-sub", defrostFrontId);
    updateDefrostBtn("sh-defrost-rear-btn", "sh-defrost-rear-sub", defrostRearId);
    updateSeatBtn("sh-seat-left-btn", "sh-seat-left-sub", "sh-seat-left-bars", seatLeftId);
    updateSeatBtn("sh-seat-right-btn", "sh-seat-right-sub", "sh-seat-right-bars", seatRightId);

    const hasCampMode = Boolean(campModeId);
    const campCard = root.getElementById("sh-camp-card");
    campCard.classList.toggle("hidden", !hasCampMode);
    root.getElementById("sh-camp-setup-hint").classList.toggle("hidden", hasCampMode || Boolean(this._integrationEntry));
    if (hasCampMode) {
      campCard.classList.toggle("is-camp-active", campOn);
      root.getElementById("sh-camp-sw").classList.toggle("on", campOn);
      const parts = [];
      if (campIntervalNum != null) parts.push(this._t("camp_every", { m: Math.round(campIntervalNum) }));
      if (campMinSocNum != null) parts.push(this._t("camp_stop_below", { s: Math.round(campMinSocNum) }));
      root.getElementById("sh-camp-sub").textContent = campOn
        ? parts.length
          ? this._t("camp_active_parts", { p: parts.join(" · ") })
          : this._t("camp_active_auto")
        : parts.length
        ? this._t("camp_off_parts", { p: parts.join(" · ") })
        : this._t("camp_sub_regular");

      const isLowSocCamp = Boolean(socId && campMinSocNum != null && soc <= campMinSocNum);
      root.getElementById("sh-camp-low-warn").classList.toggle("hidden", !(campOn && isLowSocCamp));

      const hasCampInterval = Boolean(campIntervalId);
      root.getElementById("sh-camp-interval-wrap").classList.toggle("hidden", !hasCampInterval);
      if (hasCampInterval) {
        const iv = campIntervalNum != null ? Math.round(campIntervalNum) : 15;
        root.getElementById("sh-camp-interval-val").textContent = `${iv} ${this._t("min_unit")}`;
        root.querySelectorAll("#sh-camp-interval-chips .chip-btn").forEach((btn) => {
          btn.classList.toggle("active", iv === Number(btn.dataset.interval));
        });
      }

      const hasCampSoc = Boolean(campMinSocId);
      root.getElementById("sh-camp-soc-wrap").classList.toggle("hidden", !hasCampSoc);
      if (hasCampSoc) {
        const ms = campMinSocNum != null ? Math.round(campMinSocNum) : 20;
        root.getElementById("sh-camp-soc-val").textContent = `${ms} %`;
        root.querySelectorAll("#sh-camp-soc-chips .chip-btn").forEach((btn) => {
          btn.classList.toggle("active", ms === Number(btn.dataset.minsoc));
        });
      }
    }

    const hasAnyClimate = Boolean(climateId || hasTemp || hasClimateTimer || hasComfort || hasCampMode);
    root.getElementById("sh-climate-hint").classList.toggle("hidden", hasAnyClimate);
    root.getElementById("sh-climate-more").classList.toggle("hidden", !climateId);
    if (typeof this._renderClimateRuntimeAndCamping === "function") this._renderClimateRuntimeAndCamping();
  }
};
