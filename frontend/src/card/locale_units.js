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
