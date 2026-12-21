import { ACTIVE_STATES, CHARGING_STATES, DEFAULT_CAR_SVG, IGNITION_ON_STATES, KM_PER_MILE, PLUGGED_STATES } from "../constants.js";
import { toDDMM, toHHMM, toIsoDate } from "../helpers/format.js";

export const CardActionsMixin = (Base) => class extends Base {

  /* ===============================================================
     STATE-HELFER & AKTIONEN
     =============================================================== */
  _getStateObj(entityId) {
    if (!this._hass || !entityId) return null;
    return this._hass.states[entityId] || null;
  }

  _getNumber(entityId, fallback = null) {
    const obj = this._getStateObj(entityId);
    if (!obj) return fallback;
    const val = parseFloat(obj.state);
    return Number.isFinite(val) ? val : fallback;
  }

  _getPowerKw() {
    const powerId = this._eff("power_entity");
    if (powerId) {
      const obj = this._getStateObj(powerId);
      const val = obj ? parseFloat(obj.state) : NaN;
      if (Number.isFinite(val)) {
        const unit = String(obj.attributes?.unit_of_measurement || "").trim().toLowerCase();
        return unit === "w" || unit === "watt" ? val / 1000 : val;
      }
    }
    const chgObj = this._getStateObj(this._eff("charging_entity"));
    const attrKw = parseFloat(chgObj?.attributes?.chargePowerKw ?? chgObj?.attributes?.charging_power);
    return Number.isFinite(attrKw) ? attrKw : 0;
  }

  _isActive(entityId) {
    const obj = this._getStateObj(entityId);
    if (!obj) return false;
    return ACTIVE_STATES.has(String(obj.state ?? "").trim().toLowerCase());
  }

  _isClimateActive() {
    return Boolean(
      this._isActive(this._eff("climate_status_entity")) ||
      this._isActive(this._eff("climate_entity")) ||
      this._integrationEntry?.climate_stats?.active_session
    );
  }

  _toggleClimate() {
    const entityId = this._eff("climate_entity");
    if (!entityId) return;
    const domain = entityId.split(".")[0];
    if (domain === "switch" || domain === "input_boolean" || domain === "climate") {
      this._callService(domain, this._isClimateActive() ? "turn_off" : "turn_on", { entity_id: entityId });
    } else {
      this._toggleEntity(entityId);
    }
  }

  _isCharging() {
    const c = this._config;
    const power = this._getPowerKw();
    const chgObj = this._getStateObj(this._eff("charging_entity"));

    if (chgObj) {
      const candidates = [];
      if (c.charging_attribute) {
        candidates.push(chgObj.attributes?.[c.charging_attribute]);
      } else {
        candidates.push(chgObj.state);
        if (chgObj.attributes?.chargingStatus !== undefined) candidates.push(chgObj.attributes.chargingStatus);
        if (chgObj.attributes?.charging_status !== undefined) candidates.push(chgObj.attributes.charging_status);
      }

      for (const raw of candidates) {
        const val = String(raw ?? "").trim().toLowerCase();
        if (!val) continue;
        if (c.charging_state) {
          if (val === String(c.charging_state).trim().toLowerCase()) return true;
        } else if (CHARGING_STATES.has(val)) {
          return true;
        }
      }
    }
    return power > 0.5;
  }

  _isPlugged() {
    if (this._isCharging()) return true;
    const plugObj = this._getStateObj(this._eff("plug_entity"));
    if (plugObj && PLUGGED_STATES.has(String(plugObj.state ?? "").trim().toLowerCase())) {
      return true;
    }
    const chgObj = this._getStateObj(this._eff("charging_entity"));
    const attrPlug = chgObj?.attributes?.plugStatus ?? chgObj?.attributes?.plug_status;
    if (attrPlug != null && PLUGGED_STATES.has(String(attrPlug).trim().toLowerCase())) {
      return true;
    }
    return false;
  }

  _isIgnitionOn() {
    const ignObj = this._getStateObj(this._eff("ignition_entity"));
    if (!ignObj) return false;
    return IGNITION_ON_STATES.has(String(ignObj.state ?? "").trim().toLowerCase());
  }

  _resolveTitle() {
    if (this._config.name) return this._config.name;
    if (this._integrationEntry?.title) return this._integrationEntry.title;
    const devId = this._config.device_id;
    const dev = devId ? this._hass?.devices?.[devId] : null;
    if (dev) return dev.name_by_user || dev.name || this._t("my_ev");
    return this._t("my_ev");
  }

  _resolveCarImage(isCharging, isPlugged) {
    const c = this._config;
    const imgEntity = this._eff("image_entity");
    const entityPic = imgEntity ? this._getStateObj(imgEntity)?.attributes?.entity_picture || "" : "";
    if (isCharging) return c.image_charging || c.image_normal || entityPic || DEFAULT_CAR_SVG;
    if (isPlugged && c.image_plugged) return c.image_plugged;
    return c.image_normal || entityPic || DEFAULT_CAR_SVG;
  }

  _formatDuration(mins) {
    const m = Math.max(0, Math.round(mins));
    if (m >= 60) return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m`;
    return `${m} ${this._t("min_unit")}`;
  }

  _formatLastUpdated(compact = false) {
    const socObj = this._getStateObj(this._eff("soc_entity"));
    const odoObj = this._getStateObj(this._eff("odometer_entity"));
    const rawTs = socObj?.last_updated || odoObj?.last_updated || "";
    const ts = Date.parse(rawTs);
    if (!Number.isFinite(ts)) return compact ? "" : this._t("refresh");

    const dt = new Date(ts);
    const today = toIsoDate(new Date());
    if (compact) {
      return toIsoDate(dt) === today ? toHHMM(dt) : `${toDDMM(dt)} ${toHHMM(dt)}`;
    }
    if (toIsoDate(dt) === today) {
      return this._t("updated_at", { t: toHHMM(dt) });
    }
    return `${toDDMM(dt)} · ${toHHMM(dt)}`;
  }

  _extractTimeHHMM(entityId) {
    const obj = this._getStateObj(entityId);
    if (!obj) return "07:00";
    const s = String(obj.state || "");
    const m = s.match(/(\d{2}:\d{2})/);
    if (m) return m[1];
    if (obj.attributes?.hour != null && obj.attributes?.minute != null) {
      return `${String(obj.attributes.hour).padStart(2, "0")}:${String(obj.attributes.minute).padStart(2, "0")}`;
    }
    return "07:00";
  }

  _getConsumptionTileMetrics(sum) {
    const now = new Date();
    const yy = now.getFullYear();
    const mm = now.getMonth() + 1;
    const curYm = `${yy}-${String(mm).padStart(2, "0")}`;
    const prevY = mm === 1 ? yy - 1 : yy;
    const prevM = mm === 1 ? 12 : mm - 1;
    const prevYm = `${prevY}-${String(prevM).padStart(2, "0")}`;

    const shortFallback = {
      de: ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"],
      en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
      fr: ["Jan", "Fév", "Mar", "Avr", "Mai", "Jun", "Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"],
      es: ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"],
      pt: ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"],
    };
    const lang = typeof this._lang === "function" ? this._lang() : "de";
    let monthShort = (shortFallback[lang] || shortFallback.en)[mm - 1] || curYm;
    try {
      const fmt = new Intl.DateTimeFormat(lang, { month: "short" }).format(now).replace(/\.$/, "");
      if (fmt) monthShort = fmt.charAt(0).toUpperCase() + fmt.slice(1);
    } catch {}

    const calInfo = this._getConsumptionBaselineInfo();
    const calF = calInfo.active ? (calInfo.calFactor || 1.0) : 1.0;
    const byMonth = this._integrationEntry?.efficiency?.by_month || {};
    const getMonthStats = (ym) => {
      const effM = byMonth[ym];
      const effCons = Number(effM?.actual_cons);
      const effKm = Number(effM?.total_km);
      if (Number.isFinite(effCons) && effCons >= 5 && effCons <= 60 && Number.isFinite(effKm) && effKm > 0) {
        return { cons: effCons, km: effKm };
      }
      const mTrips = (this._trips || []).filter((t) => String(t.date || "").startsWith(ym));
      const withE = mTrips.filter((t) => Number(t.kwh) > 0 && Number(t.km) > 0);
      const eKm = withE.reduce((s, t) => s + Number(t.km), 0);
      const eKwh = withE.reduce((s, t) => s + Number(t.kwh), 0) * calF;
      if (eKm >= 0.5 && eKwh > 0) {
        const c = (eKwh / eKm) * 100;
        if (c >= 5 && c <= 60) return { cons: c, km: eKm };
      }
      return null;
    };

    const cur = getMonthStats(curYm);
    const prev = getMonthStats(prevYm);
    const wp = this._integrationEntry?.weather_profile;
    let prevAdjustedCons = prev ? prev.cons : null;
    if (
      prevAdjustedCons !== null &&
      Number(wp?.current?.temp_factor) > 0 &&
      Number(wp?.prev_month_temp_factor) > 0
    ) {
      const tfRatio = Math.max(0.85, Math.min(1.20, Number(wp.current.temp_factor) / Number(wp.prev_month_temp_factor)));
      prevAdjustedCons = prevAdjustedCons * tfRatio;
    }
    const baseCons = prevAdjustedCons !== null ? prevAdjustedCons : (Number.isFinite(Number(sum.avgCons)) ? Number(sum.avgCons) : null);
    const BLEND_KM = 150;
    const curKm = cur ? cur.km : 0;

    let cons;
    if (cur && baseCons != null) {
      const wCur = Math.min(1, Math.max(0, cur.km / BLEND_KM));
      cons = cur.cons * wCur + baseCons * (1 - wCur);
    } else if (cur) {
      cons = cur.cons;
    } else if (baseCons != null) {
      cons = baseCons;
    } else {
      cons = sum.avgCons;
    }

    const costPer100 = cons * sum.avgPrice;
    const costPer100Disp = this._isImperialDist() ? costPer100 * KM_PER_MILE : costPer100;
    return {
      cons,
      costPer100Disp,
      monthShort,
      curKm,
      blendKm: BLEND_KM,
      curWeightPct: Math.round(Math.min(1, Math.max(0, curKm / BLEND_KM)) * 100),
      blended: Boolean(baseCons != null && curKm < BLEND_KM),
      usedPrevMonth: Boolean(prev),
      isEstimated: Boolean(
        !cur &&
          !prev &&
          !calInfo.active &&
          (this._integrationEntry?.estimates?.avg_consumption_estimated || this._trips.length === 0)
      ),
    };
  }

  _computeStatsSummary() {
    let sensorCons = this._getNumber(this._config.consumption_entity, null);
    if (sensorCons !== null) {
      const u = String(this._getStateObj(this._config.consumption_entity)?.attributes?.unit_of_measurement || "").toLowerCase().replace(/\s+/g, "");
      if (u.includes("wh/km") && !u.includes("kwh")) sensorCons = sensorCons / 10;
      else if (u.includes("wh/mi") && !u.includes("kwh")) sensorCons = (sensorCons / 10) / KM_PER_MILE;
      else if (u.includes("mi/kwh") && sensorCons > 0) sensorCons = 100 / (sensorCons * KM_PER_MILE);
    }

    const sensorCost100 = this._getNumber(this._config.cost_per_100km_entity, null);
    const sensorMonthCost = this._getNumber(this._config.monthly_cost_entity, null);

    const tripKmTotal = this._trips.reduce((s, t) => s + t.km, 0);
    const tripsWithEnergy = this._trips.filter((t) => t.kwh > 0 && t.km > 0);
    const eKm = tripsWithEnergy.reduce((s, t) => s + t.km, 0);
    const eKwh = tripsWithEnergy.reduce((s, t) => s + t.kwh, 0);
    const calInfo = this._getConsumptionBaselineInfo();
    const derivedCons =
      calInfo.active && calInfo.combinedCons !== null
        ? calInfo.combinedCons
        : eKm >= 5 && eKwh > 0
        ? (eKwh / eKm) * 100
        : null;

    const avgCons =
      sensorCons !== null
        ? sensorCons
        : derivedCons !== null && derivedCons >= 6 && derivedCons <= 55
        ? derivedCons
        : 17.2;

    const totalChargedKwh = this._charges.reduce((s, x) => s + x.kwh, 0);
    const totalChargedCost = this._charges.reduce((s, x) => s + x.cost, 0);
    const todayIso = toIsoDate(new Date());
    const nowYm = todayIso.slice(0, 7);
    const aboTotal = this._getTotalAccruedAboCost(todayIso);
    const aboActiveMonthly = this._getActiveMonthlyAbo(todayIso);
    const aboThisMonth = this._getMonthlyAbo(nowYm);

    const pureAvgPrice =
      totalChargedKwh > 0
        ? totalChargedCost / totalChargedKwh
        : this._getFallbackPricePerKwh();
    const avgPrice =
      totalChargedKwh > 0
        ? (totalChargedCost + aboTotal) / totalChargedKwh
        : this._getFallbackPricePerKwh();

    let costPer100 = avgCons * avgPrice;
    if (sensorCost100 !== null) {
      const cu = String(this._getStateObj(this._config.cost_per_100km_entity)?.attributes?.unit_of_measurement || "").toLowerCase();
      costPer100 = cu.includes("mi") ? sensorCost100 / KM_PER_MILE : sensorCost100;
    }
    const costPer100Disp = this._isImperialDist() ? costPer100 * KM_PER_MILE : costPer100;

    const monthCharges = this._charges.filter((x) => x.date.startsWith(nowYm));
    const monthCost =
      sensorMonthCost !== null
        ? sensorMonthCost
        : monthCharges.reduce((s, x) => s + x.cost, 0) + aboThisMonth;

    const weekKm = this._odoDaily.length
      ? this._odoDaily.reduce((s, d) => s + d.value, 0)
      : this._trips.slice(0, 7).reduce((s, t) => s + t.km, 0);

    return {
      avgCons, avgPrice, pureAvgPrice, costPer100, costPer100Disp, monthCost,
      totalChargedKwh, totalChargedCost,
      abo: aboTotal, aboActiveMonthly, aboThisMonth,
      weekKm, tripKmTotal,
    };
  }

  _navigate(path) {
    if (!path) return;
    if (path.startsWith("#")) {
      if (window.location.hash === path) {
        history.replaceState(null, "", `${window.location.pathname}${window.location.search}`);
      }
      window.location.hash = path;
      window.dispatchEvent(new Event("location-changed"));
    } else {
      history.pushState(null, "", path);
      window.dispatchEvent(new Event("location-changed"));
    }
  }

  _openMoreInfo(entityId) {
    if (!entityId) return;
    this.dispatchEvent(
      new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId } })
    );
  }

  _callService(domain, service, data) {
    if (!this._hass || typeof this._hass.callService !== "function") return;
    this._hass.callService(domain, service, data);
  }

  _toggleEntity(entityId) {
    if (!entityId) return;
    const domain = entityId.split(".")[0];
    if (domain === "button") this._callService("button", "press", { entity_id: entityId });
    else if (domain === "script") this._callService("script", "turn_on", { entity_id: entityId });
    else if (domain === "climate") {
      const active = this._isActive(entityId);
      this._callService("climate", active ? "turn_off" : "turn_on", { entity_id: entityId });
    } else if (["switch", "input_boolean", "fan", "light"].includes(domain)) {
      this._callService(domain, "toggle", { entity_id: entityId });
    } else {
      this._openMoreInfo(entityId);
    }
  }

  _getSeatState(entityId) {
    const obj = this._getStateObj(entityId);
    if (!obj) return { active: false, mode: "off", level: 0, maxLevel: 3, label: this._t("off") };
    const domain = entityId.split(".")[0];
    const raw = String(obj.state ?? "").trim();
    const low = raw.toLowerCase();

    if (!low || ["off", "none", "false", "0", "aus", "unknown", "unavailable", "inactive"].includes(low)) {
      const isSwitch = ["switch", "input_boolean", "button", "script"].includes(domain);
      return { active: false, mode: "off", level: 0, maxLevel: isSwitch ? 1 : 3, label: this._t("off") };
    }

    if (["switch", "input_boolean"].includes(domain)) {
      const on = ACTIVE_STATES.has(low);
      return { active: on, mode: on ? "heat" : "off", level: on ? 1 : 0, maxLevel: 1, label: on ? this._t("on") : this._t("off") };
    }

    // Numerische Stufen (z. B. 1, 2, 3) oder Strings wie heated1 / low / medium / high / cooled1
    const isCool = /(cool|vent|kühl|kuehl)/.test(low);
    let level = 0;
    const numMatch = low.match(/(\d+)/);
    if (numMatch) {
      level = Math.max(0, Math.min(3, parseInt(numMatch[1], 10)));
    } else if (/(low|niedrig|min|schwach)/.test(low)) {
      level = 1;
    } else if (/(med|mittel|mid)/.test(low)) {
      level = 2;
    } else if (/(high|hoch|max|stark)/.test(low)) {
      level = 3;
    } else if (ACTIVE_STATES.has(low)) {
      level = 1;
    }

    if (level <= 0) {
      return { active: false, mode: "off", level: 0, maxLevel: 3, label: this._t("off") };
    }
    return {
      active: true,
      mode: isCool ? "cool" : "heat",
      level,
      maxLevel: 3,
      label: isCool ? this._t("seat_cool_lvl", { l: level }) : this._t("seat_heat_lvl", { l: level }),
    };
  }

  _cycleSeatEntity(entityId) {
    if (!entityId) return;
    const obj = this._getStateObj(entityId);
    if (!obj) return;
    const domain = entityId.split(".")[0];

    if (domain === "select" || domain === "input_select") {
      const opts = Array.isArray(obj.attributes?.options) ? obj.attributes.options.map(String) : [];
      if (!opts.length) return this._openMoreInfo(entityId);

      const cur = String(obj.state ?? "");
      const curLow = cur.toLowerCase();
      // Bevorzuge Aus + Heizstufen (falls auch Kühlstufen existieren), sonst alle Optionen der Reihe nach
      const offOpt = opts.find((o) => ["off", "none", "aus", "0"].includes(o.toLowerCase()));
      const heatOpts = opts.filter((o) => /(heat|warm|low|med|high|stufe|level|[1-3]$)/i.test(o) && !/(cool|vent)/i.test(o));
      const cycleList = offOpt && heatOpts.length ? [offOpt, ...heatOpts] : opts;

      const curIdx = cycleList.findIndex((o) => o.toLowerCase() === curLow);
      const nextOpt = cycleList[(curIdx + 1) % cycleList.length];
      this._callService(domain, "select_option", { entity_id: entityId, option: nextOpt });
      return;
    }

    if (domain === "number" || domain === "input_number") {
      const min = Number(obj.attributes?.min ?? 0);
      const max = Number(obj.attributes?.max ?? 3);
      const step = Number(obj.attributes?.step ?? 1) || 1;
      const cur = parseFloat(obj.state);
      const next = !Number.isFinite(cur) || cur >= max ? min : Math.min(max, cur + step);
      this._setNumberEntity(entityId, next);
      return;
    }

    this._toggleEntity(entityId);
  }

  _setNumberEntity(entityId, value) {
    if (!entityId || !Number.isFinite(value)) return;
    const domain = entityId.split(".")[0];
    if (domain === "number" || domain === "input_number") {
      this._callService(domain, "set_value", { entity_id: entityId, value });
    }
  }

  _setTimeEntity(entityId, hhmm) {
    if (!entityId || !hhmm) return;
    const domain = entityId.split(".")[0];
    const timeWithSec = hhmm.length === 5 ? `${hhmm}:00` : hhmm;
    if (domain === "input_datetime") {
      this._callService("input_datetime", "set_datetime", { entity_id: entityId, time: timeWithSec });
    } else if (domain === "time") {
      this._callService("time", "set_value", { entity_id: entityId, time: timeWithSec });
    }
  }

  _entityTempIsF(entityId) {
    const st = this._getStateObj(entityId);
    const u = String(st?.attributes?.unit_of_measurement || st?.attributes?.temperature_unit || "").trim().toUpperCase();
    if (u.endsWith("F")) return true;
    if (u.endsWith("C")) return false;
    const haT = String(this._hass?.config?.unit_system?.temperature || "").trim().toUpperCase();
    return haT.endsWith("F");
  }

  _setClimateTemperature(displayTemp) {
    const climateId = this._eff("climate_entity");
    const tempId = this._eff("climate_temp_entity");
    if (!Number.isFinite(displayTemp)) return;
    const dispF = this._isFahrenheit();
    const clampedDisp = dispF
      ? Math.min(86, Math.max(59, Math.round(displayTemp)))
      : Math.min(30, Math.max(15, Math.round(displayTemp * 2) / 2));

    const targetId = tempId || (climateId && climateId.startsWith("climate.") ? climateId : "");
    if (!targetId) return;
    const entF = this._entityTempIsF(targetId);
    let sendVal = clampedDisp;
    if (dispF && !entF) sendVal = Math.round(((clampedDisp - 32) * 5) / 9 * 2) / 2;
    else if (!dispF && entF) sendVal = Math.round((clampedDisp * 9) / 5 + 32);

    if (tempId) this._setNumberEntity(tempId, sendVal);
    else if (climateId && climateId.startsWith("climate.")) {
      this._callService("climate", "set_temperature", { entity_id: climateId, temperature: sendVal });
    }
  }

  _getClimateTemperature() {
    const climateId = this._eff("climate_entity");
    const tempId = this._eff("climate_temp_entity");
    let raw = null;
    let srcId = "";
    if (tempId) {
      raw = this._getNumber(tempId, null);
      srcId = tempId;
    } else if (climateId && climateId.startsWith("climate.")) {
      const t = parseFloat(this._getStateObj(climateId)?.attributes?.temperature);
      if (Number.isFinite(t)) {
        raw = t;
        srcId = climateId;
      }
    }
    if (raw === null) return null;
    const dispF = this._isFahrenheit();
    const entF = this._entityTempIsF(srcId);
    if (dispF && !entF) return Math.round((raw * 9) / 5 + 32);
    if (!dispF && entF) return Math.round(((raw - 32) * 5) / 9 * 2) / 2;
    return raw;
  }

  _handleRefreshClick() {
    const iconEl = this.shadowRoot?.getElementById("pill-icon");
    if (iconEl) {
      iconEl.classList.remove("is-spinning");
      void iconEl.offsetWidth;
      iconEl.classList.add("is-spinning");
      setTimeout(() => iconEl.classList.remove("is-spinning"), 1200);
    }

    const refreshId = this._eff("refresh_entity");
    if (refreshId) {
      this._toggleEntity(refreshId);
    } else {
      const targets = [
        this._eff("soc_entity"),
        this._eff("range_entity"),
        this._eff("odometer_entity"),
        this._eff("location_entity"),
        this._eff("ignition_entity"),
      ].filter(Boolean);
      if (targets.length) {
        this._callService("homeassistant", "update_entity", { entity_id: targets });
      }
    }
    this._loadIntegrationData(true);
    this._loadHaHistory(true);
    this._loadExternalJson(true);
  }

  _openSheet(id) {
    const dialog = this.shadowRoot.getElementById(id);
    if (!dialog) return;
    this._updateValues();
    if (["sheet-battery", "sheet-charge", "sheet-stats"].includes(id)) {
      this._loadHaHistory(false);
    }
    if (id === "sheet-climate" || id === "sheet-battery") {
      this._loadIntegrationData(true);
    }
    this._showSheetModal(dialog);
    this._renderOpenSheets();
    if (id === "sheet-battery") {
      const hasGps = Boolean(this._eff("location_entity"));
      const batRmWrap = this.shadowRoot.getElementById("sh-bat-rm-wrap");
      if (batRmWrap) batRmWrap.classList.toggle("hidden", !hasGps);
      if (hasGps && !this._rangeMapData) {
        this._loadAndRenderRangeMap(false);
      }
    }
  }

  _openChargeCurve(idx) {
    const charge = this._charges[idx];
    if (!charge) return;
    this._selectedCharge = charge;
    this._activeCurveIdx = null;
    this._activeTripProfIdx = null;
    this._ccEditOpen = false;
    const ccEditBox = this.shadowRoot?.getElementById("cc-title-edit-box");
    if (ccEditBox) ccEditBox.classList.add("hidden");
    this._renderChargeCurveSheet();
    const dlg = this.shadowRoot.getElementById("sheet-charge-curve");
    this._showSheetModal(dlg);
  }

  _openTripDetail(idx) {
    const trip = this._trips[idx];
    if (!trip) return;
    this._selectedTripParent = null;
    this._selectedLegIndex = null;
    this._selectedTrip = trip;
    this._activeTripProfIdx = null;
    this._syncConsMarker = null;
    this._syncElevMarker = null;
    this._syncMapMarker = null;
    this._tdTagEditOpen = false;
    this._tdEcEditOpen = false;
    const tdEditBox = this.shadowRoot?.getElementById("td-title-edit-box");
    if (tdEditBox) tdEditBox.classList.add("hidden");
    this._renderTripDetailSheet();
    const dlg = this.shadowRoot.getElementById("sheet-trip-detail");
    this._showSheetModal(dlg);
    requestAnimationFrame(() => {
      if (this._selectedTrip === trip) this._renderTripMap(trip);
    });
  }

  _openTripLegDetail(parentTrip, legIdx) {
    if (!parentTrip || !Array.isArray(parentTrip.legs)) return;
    const leg = parentTrip.legs[legIdx];
    if (!leg) return;
    this._selectedTripParent = parentTrip;
    this._selectedLegIndex = legIdx;
    this._selectedTrip = leg;
    this._activeTripProfIdx = null;
    this._syncConsMarker = null;
    this._syncElevMarker = null;
    this._syncMapMarker = null;
    this._tdTagEditOpen = false;
    this._tdEcEditOpen = false;
    const tdEditBox = this.shadowRoot?.getElementById("td-title-edit-box");
    if (tdEditBox) tdEditBox.classList.add("hidden");
    this._renderTripDetailSheet();
    const box = this.shadowRoot?.querySelector("#sheet-trip-detail .sheet-box");
    if (box) box.scrollTop = 0;
    requestAnimationFrame(() => {
      if (this._selectedTrip === leg) this._renderTripMap(leg);
    });
  }

  _returnToParentTrip() {
    const parent = this._selectedTripParent;
    if (!parent) return;
    this._selectedTripParent = null;
    this._selectedLegIndex = null;
    this._selectedTrip = parent;
    this._activeTripProfIdx = null;
    this._syncConsMarker = null;
    this._syncElevMarker = null;
    this._syncMapMarker = null;
    this._renderTripDetailSheet();
    const box = this.shadowRoot?.querySelector("#sheet-trip-detail .sheet-box");
    if (box) box.scrollTop = 0;
    requestAnimationFrame(() => {
      if (this._selectedTrip === parent) this._renderTripMap(parent);
    });
  }

  _parseDeepLinkParams() {
    try {
      const searchParams = new URLSearchParams(window.location.search || "");
      let sheet = searchParams.get("ev_sheet") || "";
      let tab = searchParams.get("ev_tab") || "";
      let vehicle = searchParams.get("ev_vehicle") || "";
      if (!sheet && window.location.hash && window.location.hash.includes("ev_sheet=")) {
        const hIdx = window.location.hash.indexOf("?");
        const hQuery = hIdx >= 0 ? window.location.hash.slice(hIdx + 1) : window.location.hash.replace(/^#/, "");
        const hParams = new URLSearchParams(hQuery);
        sheet = hParams.get("ev_sheet") || "";
        tab = hParams.get("ev_tab") || "";
        vehicle = hParams.get("ev_vehicle") || "";
      }
      return sheet ? { sheet: sheet.trim().toLowerCase(), tab: tab.trim().toLowerCase(), vehicle: vehicle.trim().toLowerCase() } : null;
    } catch {
      return null;
    }
  }

  _stripDeepLinkFromLocation() {
    try {
      const u = new URL(window.location.href);
      let changed = false;
      for (const k of ["ev_sheet", "ev_tab", "ev_vehicle"]) {
        if (u.searchParams.has(k)) {
          u.searchParams.delete(k);
          changed = true;
        }
      }
      if (changed) {
        const cleanUrl = `${u.pathname}${u.searchParams.toString() ? "?" + u.searchParams.toString() : ""}${u.hash || ""}`;
        window.history.replaceState(window.history.state, "", cleanUrl);
      }
    } catch {}
  }

  _consumeDeepLink() {
    const parsed = this._parseDeepLinkParams();
    if (parsed) this._pendingDeepLink = parsed;
    const req = this._pendingDeepLink;
    if (!req || !req.sheet || !this._built) return;

    if (req.vehicle) {
      const eid = String(this._integrationEntry?.entry_id || "").toLowerCase();
      if (!eid) return;
      if (!eid.startsWith(req.vehicle)) {
        this._pendingDeepLink = null;
        return;
      }
    }

    this._pendingDeepLink = null;
    this._stripDeepLinkFromLocation();

    if (req.sheet === "charge") {
      this._chargeTab = ["plan", "history", "analysis"].includes(req.tab) ? req.tab : "plan";
      this._openSheet("sheet-charge");
    } else if (req.sheet === "climate") {
      this._openSheet("sheet-climate");
    } else if (req.sheet === "battery") {
      this._openSheet("sheet-battery");
    } else if (req.sheet === "stats") {
      this._openStatsSheet(["usage", "trips", "costs"].includes(req.tab) ? req.tab : "usage");
    } else if (req.sheet === "wrapped" && typeof this._openWrappedSheet === "function") {
      const [wMode, wPeriod] = String(req.tab || "year:").split(":");
      this._openWrappedSheet(wMode === "month" ? "month" : "year", wPeriod || "");
    }
  }

  _reportDashboardUrl() {
    if (!this._hass || typeof this._hass.callWS !== "function") return;
    const eid = this._integrationEntry?.entry_id;
    if (!eid) return;
    const p = String(window.location.pathname || "").trim();
    if (!p || p === "/" || !p.startsWith("/")) return;
    const sysPrefixes = ["/config", "/developer-tools", "/hacs", "/profile", "/media-browser", "/history", "/logbook", "/energy"];
    if (sysPrefixes.some((pref) => p === pref || p.startsWith(`${pref}/`))) return;
    const stored = String(this._integrationEntry?.settings?.last_dashboard_url || "").trim();
    if (p === stored || p === this._lastReportedDashUrl) return;
    this._lastReportedDashUrl = p;
    this._hass.callWS({ type: "ev_cockpit/set_dashboard_url", entry_id: eid, path: p }).catch(() => {});
  }

  _openStatsSheet(tab = "usage") {
    this._statsTab = tab;
    this._openSheet("sheet-stats");
  }

  _handleCarClick() {
    if (this._config.tap_navigation_path) return this._navigate(this._config.tap_navigation_path);
    this._openSheet("sheet-battery");
  }

  _handleBatteryClick() {
    this._openSheet("sheet-battery");
  }

  _handleChargeClick(initialTab = "plan") {
    const c = this._config;
    const mode = c.charge_tap_action || "popup";
    if (mode === "navigate" && c.charge_navigation_path) return this._navigate(c.charge_navigation_path);
    if (mode === "more-info") return this._openMoreInfo(this._eff("charging_entity") || this._eff("soc_entity"));
    this._chargeTab = initialTab;
    this._openSheet("sheet-charge");
  }

  _handleClimateClick() {
    const c = this._config;
    const mode = c.climate_tap_action || "popup";
    const climateId = this._eff("climate_entity");
    if (mode === "navigate" && c.climate_navigation_path) return this._navigate(c.climate_navigation_path);
    if (mode === "toggle" && climateId) return this._toggleEntity(climateId);
    if (mode === "more-info" && climateId) return this._openMoreInfo(climateId);
    this._openSheet("sheet-climate");
  }
};
