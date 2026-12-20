import { KM_PER_MILE, getCurrencyMeta } from "../constants.js";
import { fmtNum } from "../helpers/format.js";
import { getLocalizedDaysShort, getLocalizedMonths, tr } from "../i18n/index.js";
import { resolveLangCode, resolveLocale } from "../locale.js";

export const LocaleUnitsMixin = (Base) => class extends Base {

  /* ===============================================================
     I18N, EINHEITEN (km/mi, °C/°F) & WÄHRUNG
     =============================================================== */
  _lang() {
    return resolveLangCode(this._config, this._hass, this._integrationEntry);
  }

  _t(key, vars = null) {
    return tr(this._lang(), key, vars);
  }

  _avgMark() {
    return this._t("avg_mark");
  }

  _currency() {
    const code =
      (this._config.currency || "").trim() ||
      this._hass?.config?.currency ||
      this._integrationEntry?.system_units?.currency ||
      "EUR";
    return getCurrencyMeta(code);
  }

  _locale() {
    return resolveLocale(this._lang(), this._hass, this._currency().code);
  }

  _daysShort() {
    return getLocalizedDaysShort(this._lang());
  }

  _months(short = false) {
    return getLocalizedMonths(this._lang(), short);
  }

  _isImperialDist() {
    const cfg = String(this._config.distance_unit || "auto").trim().toLowerCase();
    if (cfg === "mi" || cfg === "miles" || cfg === "imperial") return true;
    if (cfg === "km" || cfg === "metric") return false;
    const haLen = String(this._hass?.config?.unit_system?.length || "").trim().toLowerCase();
    if (haLen === "mi" || haLen === "mile" || haLen === "miles") return true;
    if (haLen === "km") return false;
    return this._integrationEntry?.system_units?.distance_unit === "mi";
  }

  _distUnit() {
    return this._isImperialDist() ? "mi" : "km";
  }

  _speedUnit() {
    return this._isImperialDist() ? "mph" : "km/h";
  }

  _convDist(km) {
    if (!Number.isFinite(km)) return NaN;
    return this._isImperialDist() ? km / KM_PER_MILE : km;
  }

  _fmtDist(km, digits = 1) {
    return `${fmtNum(this._convDist(km), digits)} ${this._distUnit()}`;
  }

  _isFahrenheit() {
    const cfg = String(this._config.temperature_unit || "auto").trim().toUpperCase();
    if (cfg === "°F" || cfg === "F") return true;
    if (cfg === "°C" || cfg === "C") return false;
    const haTemp = String(this._hass?.config?.unit_system?.temperature || "").trim().toUpperCase();
    if (haTemp.endsWith("F")) return true;
    if (haTemp.endsWith("C")) return false;
    return String(this._integrationEntry?.system_units?.temperature_unit || "").endsWith("F");
  }

  _tempUnit() {
    return this._isFahrenheit() ? "°F" : "°C";
  }

  _fmtTemp(val) {
    if (!Number.isFinite(val)) return `– ${this._tempUnit()}`;
    return `${fmtNum(val, this._isFahrenheit() ? 0 : 1)} ${this._tempUnit()}`;
  }

  _fmtTempC(tempC) {
    if (!Number.isFinite(tempC)) return `– ${this._tempUnit()}`;
    return this._fmtTemp(this._isFahrenheit() ? (tempC * 9) / 5 + 32 : tempC);
  }

  _dispName(raw) {
    const s = String(raw ?? "").trim();
    if (!s) return "";
    const low = s.toLowerCase();
    if (low === "ac ladevorgang" || low === "ac charge") return this._t("generic_ac_charge");
    if (low === "dc schnellladung" || low === "dc fast charge") return this._t("generic_dc_charge");
    if (low === "ladestation" || low === "charging station") return this._t("generic_charge_station");
    const tripM = s.match(/^(?:Fahrt|Trip)\s*\(([\d.,]+)\s*(km|mi)\)$/i);
    if (tripM) {
      const val = parseFloat(tripM[1].replace(",", "."));
      if (Number.isFinite(val)) {
        const km = tripM[2].toLowerCase() === "mi" ? val * KM_PER_MILE : val;
        return this._t("trip_fallback", { dist: this._fmtDist(km, km >= 100 ? 0 : 1) });
      }
    }
    const longM = s.match(/^(?:Langstrecke|Long-distance)\s*\(([\d.,]+)\s*(km|mi)\)$/i);
    if (longM) {
      const val = parseFloat(longM[1].replace(",", "."));
      if (Number.isFinite(val)) {
        const km = longM[2].toLowerCase() === "mi" ? val * KM_PER_MILE : val;
        return this._t("long_trip_fallback", { dist: this._fmtDist(km, km >= 100 ? 0 : 1) });
      }
    }
    return s;
  }

  _localizeMetricText(raw) {
    let s = String(raw ?? "");
    if (!s) return s;
    const isImp = this._isImperialDist();
    const isF = this._isFahrenheit();
    if (isImp) {
      s = s.replace(/([\d.,]+)\s*kWh\s*\/\s*100\s*km/gi, (_, n) => {
        const v = parseFloat(n.replace(",", "."));
        return Number.isFinite(v) && v > 0
          ? `${fmtNum(this._convConsumption(v), this._consumptionDigits())} ${this._consumptionUnitLabel()}`
          : _;
      });
      s = s.replace(/([\d.,]+)\s*km\/h/gi, (_, n) => {
        const v = parseFloat(n.replace(",", "."));
        return Number.isFinite(v) ? `${Math.round(v / KM_PER_MILE)} mph` : _;
      });
      s = s.replace(/([\d.,]+)\s*km(?![a-zA-Z/])/gi, (_, n) => {
        const v = parseFloat(n.replace(",", "."));
        if (!Number.isFinite(v)) return _;
        const mi = v / KM_PER_MILE;
        return `${fmtNum(mi, mi >= 10 ? 0 : 1)} mi`;
      });
    }
    if (isF) {
      s = s.replace(/(-?[\d.,]+)\s*°C/g, (_, n) => {
        const v = parseFloat(n.replace(",", "."));
        return Number.isFinite(v) ? `${Math.round((v * 9) / 5 + 32)} °F` : _;
      });
    }
    return s;
  }

  _fmtProfileLabel(pt) {
    if (pt && Number.isFinite(Number(pt.kmMark))) {
      const km = Number(pt.kmMark);
      if (km <= 0.01) return `0 ${this._distUnit()}`;
      return this._fmtDist(km, this._convDist(km) >= 10 ? 0 : 1);
    }
    return this._localizeMetricText(pt?.label || "");
  }

  _fmtProfileDetail(pt) {
    if (pt?.detail) return this._localizeMetricText(pt.detail);
    return this._fmtProfileLabel(pt);
  }

  _fmtMoney(val, digits = 2) {
    if (!Number.isFinite(val)) return "–";
    const cur = this._currency();
    const numStr = fmtNum(val, digits);
    return cur.after ? `${numStr} ${cur.sym}` : `${cur.sym}${numStr}`;
  }

  _fmtSubUnitPrice(pricePerKwh, digits = 1) {
    if (!Number.isFinite(pricePerKwh)) return "–";
    const cur = this._currency();
    const subVal = cur.code === "JPY" ? pricePerKwh : pricePerKwh * 100;
    return `${fmtNum(subVal, digits)} ${cur.sub}`;
  }

  _effectiveConsumptionUnit() {
    const raw = this._consumptionUnit;
    if (raw && raw !== "auto") return raw;
    return this._isImperialDist() ? "mi_kwh" : "kwh_100km";
  }

  _isHigherBetterConsumption() {
    return this._effectiveConsumptionUnit() === "mi_kwh";
  }

  _consumptionDigits() {
    const u = this._effectiveConsumptionUnit();
    if (u === "wh_km" || u === "wh_mi") return 0;
    if (u === "mi_kwh") return 2;
    return 1;
  }

  _convConsumption(kwhPer100) {
    if (!Number.isFinite(kwhPer100)) return NaN;
    const u = this._effectiveConsumptionUnit();
    if (u === "wh_km") return kwhPer100 * 10;
    if (u === "wh_mi") return kwhPer100 * 10 * KM_PER_MILE;
    if (u === "mi_kwh") return kwhPer100 > 0 ? (100 / kwhPer100) / KM_PER_MILE : NaN;
    return kwhPer100;
  }
};
