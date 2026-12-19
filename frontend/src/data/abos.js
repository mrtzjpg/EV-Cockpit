import { toIsoDate } from "../helpers/format.js";

export const AbosMixin = (Base) => class extends Base {

  _parseIsoDateParts(iso) {
    if (!iso || typeof iso !== "string") return null;
    const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m) return null;
    return { y: Number(m[1]), m: Number(m[2]), d: Number(m[3]) };
  }

  _daysInMonth(y, m) {
    return new Date(Date.UTC(y, m, 0)).getUTCDate();
  }

  _formatIsoParts(y, m, d) {
    return `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  }

  _addMonthsIso(iso, monthsToAdd) {
    const p = this._parseIsoDateParts(iso);
    if (!p) return "";
    const totalM = p.y * 12 + (p.m - 1) + monthsToAdd;
    const ny = Math.floor(totalM / 12);
    const nm = ((totalM % 12) + 12) % 12 + 1;
    const nd = Math.min(p.d, this._daysInMonth(ny, nm));
    return this._formatIsoParts(ny, nm, nd);
  }

  _addDaysIso(iso, daysToAdd) {
    const p = this._parseIsoDateParts(iso);
    if (!p) return "";
    const dt = new Date(Date.UTC(p.y, p.m - 1, p.d + daysToAdd));
    return this._formatIsoParts(dt.getUTCFullYear(), dt.getUTCMonth() + 1, dt.getUTCDate());
  }

  _normalizeAbo(a, idx = 0) {
    const todayIso = toIsoDate(new Date());
    const rawAmt = Number(a?.amount ?? a?.monthly ?? 0);
    const amount = Number.isFinite(rawAmt) && rawAmt >= 0 ? Math.round(rawAmt * 100) / 100 : 0;
    const billingType = a?.billingType === "once" ? "once" : "recurring";

    let startDate = "";
    if (typeof a?.startDate === "string" && /^\d{4}-\d{2}-\d{2}$/.test(a.startDate)) {
      startDate = a.startDate;
    } else if (typeof a?.startMonth === "string" && /^\d{4}-\d{2}$/.test(a.startMonth)) {
      startDate = `${a.startMonth}-01`;
    } else {
      startDate = todayIso;
    }

    let endDate = null;
    if (billingType === "once") {
      endDate = this._addDaysIso(this._addMonthsIso(startDate, 1), -1);
    } else if (typeof a?.endDate === "string" && /^\d{4}-\d{2}-\d{2}$/.test(a.endDate)) {
      endDate = a.endDate < startDate ? startDate : a.endDate;
    } else if (typeof a?.endMonth === "string" && /^\d{4}-\d{2}$/.test(a.endMonth)) {
      const [ey, em] = a.endMonth.split("-").map(Number);
      const lastDay = this._daysInMonth(ey, em);
      const migratedEnd = this._formatIsoParts(ey, em, lastDay);
      endDate = migratedEnd < startDate ? startDate : migratedEnd;
    }

    return {
      id: String(a?.id || `abo_${idx}`),
      name: String(a?.name || (billingType === "once" ? this._t("abo_type_once") : this._t("abo_type_monthly"))).trim() || this._t("abo_type_monthly"),
      amount,
      monthly: amount, // Abwärtskompatibilität
      billingType,
      startDate,
      endDate,
      assignedChargeId: billingType === "once" && a?.assignedChargeId ? String(a.assignedChargeId) : "",
      tags: Array.isArray(a?.tags) ? a.tags.map((x) => String(x || "").trim()).filter(Boolean) : [],
    };
  }

  _abosStorageKey() {
    const eid = this._integrationEntry?.entry_id || this._config.entry_id || "";
    return eid ? `ev_hero_abos_v1_${eid}` : "ev_hero_abos_v1";
  }

  _readLocalAbos(key) {
    try {
      const raw = localStorage.getItem(key);
      if (raw === null) return null;
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return null;
      return parsed
        .filter((a) => a && Number.isFinite(Number(a.amount ?? a.monthly)) && Number(a.amount ?? a.monthly) >= 0)
        .map((a, idx) => this._normalizeAbo(a, idx));
    } catch {
      return null;
    }
  }

  _syncAbosWithBackend(entry) {
    const intAbos = entry?.settings?.abos;
    if (!Array.isArray(intAbos)) {
      this._abos = null;
      return;
    }
    const key = this._abosStorageKey();
    if (intAbos.length > 0) {
      // Backend .storage is authoritative when present
      this._abos = intAbos.map((a, idx) => this._normalizeAbo(a, idx));
      try {
        localStorage.setItem(key, JSON.stringify(this._abos));
      } catch {}
      return;
    }
    // Backend has no abos yet: migrate legacy browser-only abos once so updates never drop them
    const localEntry = this._readLocalAbos(key);
    const localLegacy = key !== "ev_hero_abos_v1" ? this._readLocalAbos("ev_hero_abos_v1") : null;
    const toMigrate = (localEntry && localEntry.length) ? localEntry : (localLegacy && localLegacy.length ? localLegacy : null);
    if (toMigrate && toMigrate.length && !this._abosMigratedToBackend) {
      this._abosMigratedToBackend = true;
      this._abos = toMigrate;
      this._persistAbos();
      return;
    }
    this._abos = [];
    try {
      localStorage.setItem(key, "[]");
    } catch {}
  }

  _ensureAbosLoaded() {
    if (Array.isArray(this._abos)) return this._abos;
    const intAbos = this._integrationEntry?.settings?.abos;
    if (Array.isArray(intAbos)) {
      if (intAbos.length) {
        this._abos = intAbos.map((a, idx) => this._normalizeAbo(a, idx));
        return this._abos;
      }
      const localScoped = this._readLocalAbos(this._abosStorageKey()) || this._readLocalAbos("ev_hero_abos_v1");
      if (localScoped && localScoped.length) {
        this._abos = localScoped;
        return this._abos;
      }
      this._abos = [];
      return this._abos;
    }
    const localFallback = this._readLocalAbos(this._abosStorageKey()) || this._readLocalAbos("ev_hero_abos_v1");
    if (localFallback !== null) {
      this._abos = localFallback;
      return this._abos;
    }
    const cfgVal = Number(this._config.monthly_abo_cost) || 0;
    const intVal = Number(this._integrationEntry?.settings?.monthly_abo_cost) || 0;
    const initVal = cfgVal > 0 ? cfgVal : intVal;
    this._abos =
      initVal > 0
        ? [this._normalizeAbo({ id: "abo_default", name: this._t("abo_type_monthly"), amount: initVal, billingType: "recurring" }, 0)]
        : [];
    return this._abos;
  }

  _persistAbos() {
    const cleanList = Array.isArray(this._abos) ? this._abos : [];
    try {
      localStorage.setItem(this._abosStorageKey(), JSON.stringify(cleanList));
    } catch {}
    if (this._integrationEntry?.settings) {
      this._integrationEntry.settings.abos = cleanList.map((a) => ({ ...a }));
    }
    if (this._hass && typeof this._hass.callWS === "function") {
      this._hass
        .callWS({
          type: "ev_cockpit/save_abos",
          entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
          abos: cleanList,
          monthly_abo_cost: this._getActiveMonthlyAbo(),
          total_abo_cost: this._getTotalAccruedAboCost(),
        })
        .then((res) => {
          if (res && Array.isArray(res.trips) && this._integrationEntry) {
            this._integrationTrips = res.trips.map((r) => this._normalizeTrip(r)).sort((a, b) => (b.ts || 0) - (a.ts || 0));
            this._rebuildMergedData();
            this._updateValues();
            this._renderOpenSheets();
          }
        })
        .catch((err) => {
          console.warn("[ev-hero-card] save_abos failed:", err);
        });
    }
  }

  _getAboBillingInfo(abo, todayIso = toIsoDate(new Date())) {
    if (!abo || !abo.startDate) {
      return {
        cycles: 0, total: 0, periodStart: "", periodEnd: "", nextRenewal: null,
        isFuture: false, isRunning: false, isCanceled: false, isExpired: false, cycleStarts: [],
      };
    }

    if (abo.billingType === "once") {
      const periodEnd = this._addDaysIso(this._addMonthsIso(abo.startDate, 1), -1);
      const isFuture = abo.startDate > todayIso;
      const cycles = isFuture ? 0 : 1;
      return {
        cycles,
        total: isFuture ? 0 : Math.round(abo.amount * 100) / 100,
        periodStart: abo.startDate,
        periodEnd,
        nextRenewal: null,
        isFuture,
        isRunning: !isFuture && todayIso <= periodEnd,
        isCanceled: false,
        isExpired: todayIso > periodEnd,
        cycleStarts: isFuture ? [] : [abo.startDate],
      };
    }

    const isFuture = abo.startDate > todayIso;
    const isCanceled = Boolean(abo.endDate);
    if (isFuture) {
      const firstEnd = this._addDaysIso(this._addMonthsIso(abo.startDate, 1), -1);
      return {
        cycles: 0,
        total: 0,
        periodStart: abo.startDate,
        periodEnd: abo.endDate && abo.endDate > firstEnd ? abo.endDate : firstEnd,
        nextRenewal: isCanceled ? null : abo.startDate,
        isFuture: true,
        isRunning: false,
        isCanceled,
        isExpired: false,
        cycleStarts: [],
      };
    }

    const cycleStarts = [];
    for (let k = 0; k < 600; k++) {
      const cStart = this._addMonthsIso(abo.startDate, k);
      if (cStart > todayIso) break;
      if (abo.endDate && k > 0 && cStart >= abo.endDate) break;
      cycleStarts.push(cStart);
    }

    const cycles = cycleStarts.length;
    const nextStart = this._addMonthsIso(abo.startDate, cycles);
    const paidUntil = this._addDaysIso(nextStart, -1);
    const isExpired = isCanceled && todayIso > paidUntil;
    const isRunning = !isCanceled || todayIso <= paidUntil;

    return {
      cycles,
      total: Math.round(cycles * abo.amount * 100) / 100,
      periodStart: abo.startDate,
      periodEnd: paidUntil,
      nextRenewal: isCanceled ? null : nextStart,
      isFuture: false,
      isRunning,
      isCanceled,
      isExpired,
      cycleStarts,
    };
  }

  _getAboCostInMonth(abo, ym) {
    if (!abo || !ym) return 0;
    const info = this._getAboBillingInfo(abo);
    let count = 0;
    for (const cs of info.cycleStarts) {
      if (cs.startsWith(ym)) count++;
    }
    return Math.round(count * abo.amount * 100) / 100;
  }

  _getActiveMonthlyAbo(todayIso = toIsoDate(new Date())) {
    const list = this._ensureAbosLoaded();
    const sum = list.reduce((s, a) => {
      if (a.billingType !== "recurring") return s;
      const info = this._getAboBillingInfo(a, todayIso);
      if (info.isCanceled || info.isFuture) return s;
      return s + (Number(a.amount) || 0);
    }, 0);
    return Math.round(sum * 100) / 100;
  }

  _getTotalAccruedAboCost(todayIso = toIsoDate(new Date())) {
    const list = this._ensureAbosLoaded();
    const sum = list.reduce((s, a) => s + this._getAboBillingInfo(a, todayIso).total, 0);
    return Math.round(sum * 100) / 100;
  }

  _getMonthlyAbo(ym = toIsoDate(new Date()).slice(0, 7)) {
    const list = this._ensureAbosLoaded();
    const sum = list.reduce((s, a) => s + this._getAboCostInMonth(a, ym), 0);
    return Math.round(sum * 100) / 100;
  }

  _addAbo(name, amountRaw, billingType = "recurring", startDate = "", endDate = "", assignedChargeId = "", rawTagsStr = "") {
    const val = parseFloat(String(amountRaw).replace(",", "."));
    if (!Number.isFinite(val) || val <= 0) return false;
    const todayIso = toIsoDate(new Date());
    const list = this._ensureAbosLoaded();
    const parsedTags = String(rawTagsStr || "")
      .split(",")
      .map((x) => x.replace(/^#+/, "").trim())
      .filter(Boolean);
    const norm = this._normalizeAbo(
      {
        id: `abo_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
        name: String(name || "").trim() || (billingType === "once" ? this._t("abo_type_once") : this._t("abo_type_monthly")),
        amount: val,
        billingType: billingType === "once" ? "once" : "recurring",
        startDate: startDate || todayIso,
        endDate: billingType === "once" ? null : endDate || null,
        assignedChargeId: billingType === "once" ? String(assignedChargeId || "").trim() : "",
        tags: parsedTags,
      },
      list.length
    );
    list.unshift(norm);
    this._aboDeleteConfirmId = "";
    this._persistAbos();
    this._updateValues();
    this._renderOpenSheets();
    return true;
  }

  _addTagToAbo(aboId, tagStr) {
    const clean = String(tagStr || "").replace(/^#+/, "").trim();
    if (!clean) return;
    const list = this._ensureAbosLoaded();
    const item = list.find((a) => a.id === aboId);
    if (!item) return;
    const cur = Array.isArray(item.tags) ? [...item.tags] : [];
    if (!cur.some((x) => x.toLowerCase() === clean.toLowerCase())) {
      cur.push(clean);
      item.tags = cur;
      this._persistAbos();
      this._updateValues();
      this._renderOpenSheets();
    }
  }

  _removeTagFromAbo(aboId, tagStr) {
    const low = String(tagStr || "").trim().toLowerCase();
    const list = this._ensureAbosLoaded();
    const item = list.find((a) => a.id === aboId);
    if (!item) return;
    item.tags = (Array.isArray(item.tags) ? item.tags : []).filter((x) => x.toLowerCase() !== low);
    this._persistAbos();
    this._updateValues();
    this._renderOpenSheets();
  }
};
