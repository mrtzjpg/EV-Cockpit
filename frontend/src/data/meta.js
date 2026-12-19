import { fmtNum } from "../helpers/format.js";

export const MetaMixin = (Base) => class extends Base {

  _chargeCostKey(c) {
    return `${c?.date || ""}|${c?.time || ""}|${Number(c?.kwh || 0).toFixed(1)}|${c?.type || ""}`;
  }

  _saveChargeCost(charge, rawVal) {
    if (!charge) return false;
    const val = parseFloat(String(rawVal).replace(",", "."));
    if (!Number.isFinite(val) || val < 0) return false;
    const rounded = Math.round(val * 100) / 100;
    charge.cost = rounded;
    charge.costManual = true;
    const key = this._chargeCostKey(charge);
    this._chargeCostOverrides[key] = rounded;
    this._saveLocalCache("ev_hero_charge_costs_v1", this._chargeCostOverrides, 500);
    if (this._hass && typeof this._hass.callWS === "function") {
      this._hass
        .callWS({
          type: "ev_cockpit/update_charge_cost",
          entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
          charge_id: String(charge.id || charge.ts || ""),
          charge_key: key,
          date: charge.date,
          time: charge.time,
          kwh: charge.kwh,
          cost: rounded,
        })
        .then((res) => {
          if (res?.updated) {
            delete this._chargeCostOverrides[key];
            this._saveLocalCache("ev_hero_charge_costs_v1", this._chargeCostOverrides, 500);
          }
        })
        .catch((err) => {
          console.warn("[ev-hero-card] update_charge_cost failed:", err);
        });
    }
    this._updateValues();
    this._renderOpenSheets();
    return true;
  }

  _formatChargeLossNote(grossKwh, netKwh, isEstimated = false) {
    const isDe = this._lang() === "de";
    if (!Number.isFinite(netKwh) || netKwh <= 0.2) {
      return isDe
        ? "Optional: Ablesewert der Ladesäule / Wallbox eintragen"
        : "Optional: enter meter reading from charger / wallbox";
    }
    const lossPct =
      Number.isFinite(grossKwh) && grossKwh >= netKwh && grossKwh > 0.2
        ? Math.round(((grossKwh - netKwh) / grossKwh) * 1000) / 10
        : 0;
    const lossTxt = lossPct > 0.05
      ? `${isEstimated ? "~" : ""}${fmtNum(lossPct, 1)} % ${isDe ? "Ladeverlust" : "loss"}`
      : (isDe ? "0 % Verlust" : "0% loss");
    return `${isDe ? "Netto im Akku" : "Net battery"}: ${fmtNum(netKwh, 1)} kWh · ${lossTxt}`;
  }

  _saveChargeGrossKwh(charge, rawVal) {
    if (!charge) return false;
    const val = parseFloat(String(rawVal).replace(",", "."));
    if (!Number.isFinite(val) || val <= 0.1 || val > 250) return false;
    const rounded = Math.round(val * 100) / 100;
    if (!Number.isFinite(charge.netKwh) && Number.isFinite(charge.kwh)) {
      charge.netKwh = Math.round(charge.kwh * 100) / 100;
    }
    charge.kwh = Math.round(rounded * 10) / 10;
    charge.grossKwhManual = true;
    charge.kwhEstimatedLoss = false;
    if (charge.netKwh > 0.2 && rounded >= charge.netKwh) {
      charge.chargingLossPct = Math.round(((rounded - charge.netKwh) / rounded) * 1000) / 10;
    } else {
      charge.chargingLossPct = null;
    }
    if (this._hass && typeof this._hass.callWS === "function" && (charge.id || charge.ts)) {
      this._hass
        .callWS({
          type: "ev_cockpit/update_charge",
          entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
          charge_id: String(charge.id || charge.ts || ""),
          gross_kwh: rounded,
        })
        .then((res) => {
          if (res?.updated && Array.isArray(res.charges) && this._integrationEntry) {
            this._integrationCharges = res.charges
              .map((r) => this._normalizeCharge(r))
              .sort((a, b) => (b.ts || 0) - (a.ts || 0));
            this._rebuildMergedData();
            const cid = String(charge.id || charge.ts || "");
            const fresh = this._charges.find((x) => String(x.id || x.ts || "") === cid);
            if (fresh && this._selectedCharge) this._selectedCharge = fresh;
            this._updateValues();
            this._renderOpenSheets();
          }
        })
        .catch((err) => {
          console.warn("[ev-hero-card] update_charge gross_kwh failed:", err);
        });
    }
    this._updateValues();
    this._renderOpenSheets();
    return true;
  }

  _saveChargeMeta(
    charge,
    { cpo = null, location = null, stationAddress = null, autoResolveAddress = false, greenPower = null, tags = null, excludedTags = null } = {},
    onDone = null
  ) {
    if (!charge) return false;
    const ck = this._chargeCostKey(charge);
    const prevMeta = (this._chargeMetaOverrides?.[ck] && typeof this._chargeMetaOverrides[ck] === "object")
      ? { ...this._chargeMetaOverrides[ck] }
      : {};
    const payload = {
      type: "ev_cockpit/update_charge",
      entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
      charge_id: String(charge.id || charge.ts || ""),
    };

    if (cpo !== null) {
      const cleanCpo = String(cpo || "").trim().slice(0, 80);
      charge.cpo = cleanCpo;
      payload.cpo = cleanCpo;
    }
    if (location !== null && !autoResolveAddress) {
      const cleanLoc = String(location || "").trim().slice(0, 120);
      if (!cleanLoc) return false;
      charge.location = cleanLoc;
      charge.locationManual = true;
      prevMeta.location = cleanLoc;
      payload.location = cleanLoc;
    }
    if (stationAddress !== null) {
      const cleanAddr = String(stationAddress || "").trim().slice(0, 160);
      charge.stationAddress = cleanAddr;
      prevMeta.stationAddress = cleanAddr;
      payload.station_address = cleanAddr;
      payload.auto_resolve_address = Boolean(autoResolveAddress);
      if (autoResolveAddress) {
        charge.locationManual = false;
        delete prevMeta.location;
      }
    } else if (autoResolveAddress) {
      payload.auto_resolve_address = true;
      charge.locationManual = false;
      delete prevMeta.location;
    }
    if (greenPower !== null) {
      charge.greenPower = Boolean(greenPower);
      charge.greenPowerManual = true;
      prevMeta.greenPower = Boolean(greenPower);
      payload.green_power = Boolean(greenPower);
    }
    if (tags !== null) {
      charge.tags = [...tags];
      prevMeta.tags = [...tags];
      payload.tags = [...tags];
    }
    if (excludedTags !== null) {
      charge.excludedTags = [...excludedTags];
      prevMeta.excludedTags = [...excludedTags];
      payload.excluded_tags = [...excludedTags];
    }

    this._chargeMetaOverrides[ck] = prevMeta;
    this._saveLocalCache("ev_hero_charge_meta_v1", this._chargeMetaOverrides, 500);
    this._applyBracketTagPropagation();

    if (this._hass && typeof this._hass.callWS === "function" && payload.charge_id) {
      this._hass
        .callWS(payload)
        .then((res) => {
          if (res?.updated && Array.isArray(res.charges) && this._integrationEntry) {
            delete this._chargeMetaOverrides[ck];
            this._saveLocalCache("ev_hero_charge_meta_v1", this._chargeMetaOverrides, 500);
            this._integrationCharges = res.charges
              .map((r) => this._normalizeCharge(r))
              .sort((a, b) => (b.ts || 0) - (a.ts || 0));
            if (Array.isArray(res.trips)) {
              this._integrationTrips = res.trips
                .map((r) => this._normalizeTrip(r))
                .sort((a, b) => (b.ts || 0) - (a.ts || 0));
            }
            this._rebuildMergedData();
            const cid = String(charge.id || charge.ts || "");
            const fresh = this._charges.find((x) => String(x.id || x.ts || "") === cid);
            if (fresh && this._selectedCharge) this._selectedCharge = fresh;
            this._updateValues();
            this._renderOpenSheets();
          }
          if (typeof onDone === "function") onDone(Boolean(res?.updated));
        })
        .catch((err) => {
          console.warn("[ev-hero-card] update_charge failed:", err);
          if (typeof onDone === "function") onDone(false);
        });
    } else if (typeof onDone === "function") {
      onDone(true);
    }
    this._updateValues();
    this._renderOpenSheets();
    return true;
  }

  _getChargeEffectiveTags(ch) {
    if (!ch) return [];
    if (Array.isArray(ch.effectiveTags)) return ch.effectiveTags;
    return Array.isArray(ch.tags) ? ch.tags : [];
  }

  _addTagToSelectedCharge(tagStr) {
    const c = this._selectedCharge;
    const clean = String(tagStr || "").replace(/^#+/, "").trim();
    if (!c || !clean) return;
    const low = clean.toLowerCase();
    const cur = Array.isArray(c.tags) ? [...c.tags] : [];
    if (!cur.some((x) => x.toLowerCase() === low)) cur.push(clean);
    const ex = Array.isArray(c.excludedTags) ? c.excludedTags.filter((x) => x.toLowerCase() !== low) : [];
    this._saveChargeMeta(c, { tags: cur, excludedTags: ex });
  }

  _removeTagFromSelectedCharge(tagStr) {
    const c = this._selectedCharge;
    if (!c) return;
    const low = String(tagStr || "").trim().toLowerCase();
    const next = (Array.isArray(c.tags) ? c.tags : []).filter((x) => x.toLowerCase() !== low);
    const wasAuto = Array.isArray(c.autoTags) && c.autoTags.some((x) => x.toLowerCase() === low);
    const ex = Array.isArray(c.excludedTags) ? [...c.excludedTags] : [];
    if (wasAuto && !ex.some((x) => x.toLowerCase() === low)) {
      ex.push(tagStr);
    }
    this._saveChargeMeta(c, { tags: next, excludedTags: ex });
  }

  _renderChargeMetaCard(c) {
    const root = this.shadowRoot;
    const card = root.getElementById("cc-meta-card");
    if (!card || !c) return;
    card.classList.remove("hidden");

    const tagsEl = root.getElementById("cc-tags-list");
    const expTags = Array.isArray(c.tags) ? c.tags : [];
    const autoTags = Array.isArray(c.autoTags)
      ? c.autoTags.filter((tg) => !expTags.some((e) => e.toLowerCase() === tg.toLowerCase()))
      : [];
    const curTags = this._getChargeEffectiveTags(c);
    const chipsHtml = [
      ...expTags.map((tg) => `<span class="tag-chip"${this._tagStyleAttr(tg)}>${this._tagDotHtml(tg)}#${this._escXml(tg)}<button type="button" data-rm-ctag="${this._escXml(tg)}">×</button></span>`),
      ...autoTags.map((tg) => `<span class="tag-chip suggest"${this._tagStyleAttr(tg, false, true)} title="${this._escXml(this._t("abo_auto_period"))}">${this._tagDotHtml(tg)}#${this._escXml(tg)} · auto<button type="button" data-rm-ctag="${this._escXml(tg)}">×</button></span>`),
    ];
    tagsEl.innerHTML = chipsHtml.length
      ? chipsHtml.join("")
      : `<span class="sheet-sub" style="font-size:11px;">${this._escXml(this._t("abo_no_tags"))}</span>`;
    tagsEl.querySelectorAll("[data-rm-ctag]").forEach((btn) => {
      btn.addEventListener("click", () => this._removeTagFromSelectedCharge(btn.dataset.rmCtag));
    });
    tagsEl.querySelectorAll("[data-tag-color-pick]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        this._openTagColorWheel(btn.dataset.tagColorPick);
      });
    });

    const sugEl = root.getElementById("cc-tags-suggest");
    const smartSugs = this._getSmartChargeTagSuggestions(c);
    if (sugEl) {
      sugEl.classList.toggle("hidden", !smartSugs.length);
      sugEl.innerHTML = smartSugs
        .map((s) => {
          const cls = s.isNew ? "tag-chip suggest smart-new" : "tag-chip suggest";
          const prefix = s.isNew ? `${this._ico("mdi:star-four-points", "tone-accent")}+ ` : s.score >= 85 ? `${this._ico("mdi:star-outline", "tone-accent")}+ ` : "+ ";
          const dot = s.isNew ? "" : this._tagDotHtml(s.tag, false);
          return `<button type="button" class="${cls}"${s.isNew ? "" : this._tagStyleAttr(s.tag, false, true)} data-add-ctag="${this._escXml(s.tag)}" title="${this._escXml(s.reason)}">${dot}${prefix}${this._escXml(s.tag)}</button>`;
        })
        .join("");
      sugEl.querySelectorAll("[data-add-ctag]").forEach((btn) => {
        btn.addEventListener("click", () => this._addTagToSelectedCharge(btn.dataset.addCtag));
      });
    }
  }

  _saveTripNames(trip, rawFrom, rawTo, rawSocStart = "", rawSocEnd = "") {
    if (!trip) return false;
    const cleanFrom = String(rawFrom ?? "").trim().slice(0, 100);
    const cleanTo = String(rawTo ?? "").trim().slice(0, 100);
    if (!cleanFrom && !cleanTo) return false;
    const effTo = cleanTo || cleanFrom;
    const effFrom = cleanTo ? cleanFrom : "";

    const parsedS0 = rawSocStart !== "" && rawSocStart != null ? parseFloat(String(rawSocStart).replace(",", ".")) : NaN;
    const parsedS1 = rawSocEnd !== "" && rawSocEnd != null ? parseFloat(String(rawSocEnd).replace(",", ".")) : NaN;
    const socStartChanged = Number.isFinite(parsedS0) && parsedS0 >= 0 && parsedS0 <= 100 && Math.abs(parsedS0 - Number(trip.socStart ?? -999)) >= 0.05;
    const socEndChanged = Number.isFinite(parsedS1) && parsedS1 >= 0 && parsedS1 <= 100 && Math.abs(parsedS1 - Number(trip.socEnd ?? -999)) >= 0.05;

    trip.from = effFrom;
    trip.to = effTo;
    trip.nameManual = true;
    trip._hasExplicitFrom = true;
    trip._hasExplicitTo = true;
    if (socStartChanged) trip.socStart = Math.round(parsedS0 * 10) / 10;
    if (socEndChanged) trip.socEnd = Math.round(parsedS1 * 10) / 10;

    const tk = `${trip.date || ""}|${trip.time || ""}|${Number(trip.km || 0).toFixed(1)}`;
    this._tripNameOverrides[tk] = { from: effFrom, to: effTo };
    this._saveLocalCache("ev_hero_trip_names_v1", this._tripNameOverrides, 500);

    const tid = String(trip.id || trip.ts || "");
    if (this._hass && typeof this._hass.callWS === "function" && tid) {
      const wsPayload = {
        type: "ev_cockpit/update_trip_meta",
        entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
        trip_id: tid,
        from_name: effFrom,
        to_name: effTo,
      };
      if (socStartChanged) wsPayload.soc_start = Math.round(parsedS0 * 10) / 10;
      if (socEndChanged) wsPayload.soc_end = Math.round(parsedS1 * 10) / 10;
      this._hass
        .callWS(wsPayload)
        .then((res) => {
          if (res?.updated && Array.isArray(res.trips) && this._integrationEntry) {
            delete this._tripNameOverrides[tk];
            this._saveLocalCache("ev_hero_trip_names_v1", this._tripNameOverrides, 500);
            if (res.efficiency) this._integrationEntry.efficiency = res.efficiency;
            this._integrationTrips = res.trips
              .map((r) => this._normalizeTrip(r))
              .sort((a, b) => (b.ts || 0) - (a.ts || 0));
            this._rebuildMergedData();
            const fresh = this._trips.find((x) => String(x.id || x.ts || "") === tid);
            if (fresh && this._selectedTrip) this._selectedTrip = fresh;
            this._updateValues();
            this._renderOpenSheets();
          }
        })
        .catch((err) => {
          console.warn("[ev-hero-card] update_trip_meta (names/soc) failed:", err);
        });
    }
    this._updateValues();
    this._renderOpenSheets();
    return true;
  }

  _snapLimit(val) {
    const n = Number(val);
    if (!Number.isFinite(n)) return 80;
    return Math.min(100, Math.max(20, Math.round(n / 5) * 5));
  }

  _paintLimitSlider(slider, val) {
    if (!slider) return;
    const min = Number(slider.min) || 20;
    const max = Number(slider.max) || 100;
    const pct = Math.max(0, Math.min(100, ((val - min) / Math.max(1, max - min)) * 100));
    slider.style.background = `linear-gradient(to right, var(--ev-accent) 0%, var(--ev-accent) ${pct}%, var(--ev-track-light) ${pct}%, var(--ev-track-light) 100%)`;
  }

  _getTileCapabilities(hasLocObj = true) {
    const c = this._config;
    if (this._integrationCaps) {
      const ic = this._integrationCaps;
      return {
        hero: true,
        battery: Boolean(ic.battery || c.soc_entity),
        consumption: Boolean(ic.consumption || c.consumption_entity || c.cost_per_100km_entity || (c.odometer_entity && c.soc_entity)),
        trips: Boolean(ic.trips || c.odometer_entity || c.trips_json_url || this._integrationTrips.length > 0),
        climate: Boolean(
          ic.climate ||
          c.climate_entity ||
          c.climate_temp_entity ||
          c.defrost_front_entity ||
          c.defrost_rear_entity ||
          c.seat_left_entity ||
          c.seat_right_entity ||
          c.camp_mode_entity
        ),
        charge: Boolean(
          ic.charge ||
          c.charging_entity ||
          c.power_entity ||
          c.plug_entity ||
          c.charge_switch_entity ||
          c.charge_limit_entity ||
          c.charges_json_url
        ),
        location: Boolean((ic.location || c.location_entity) && hasLocObj),
      };
    }

    // Standalone-Modus (ohne EV-Cockpit-Integration): erst filtern, sobald ein Gerät/Sensor konfiguriert wurde
    const hasAnyConfigured = Boolean(
      c.device_id ||
      c.soc_entity ||
      c.odometer_entity ||
      c.climate_entity ||
      c.charging_entity ||
      c.location_entity
    );
    if (!hasAnyConfigured) {
      return { hero: true, battery: true, consumption: true, trips: true, climate: true, charge: true, location: hasLocObj };
    }

    const socId = this._eff("soc_entity");
    const odoId = this._eff("odometer_entity");
    const climId = this._eff("climate_entity");
    const hasClim = Boolean(
      climId ||
      this._eff("climate_temp_entity") ||
      this._eff("defrost_front_entity") ||
      this._eff("defrost_rear_entity") ||
      this._eff("seat_left_entity") ||
      this._eff("seat_right_entity") ||
      this._eff("camp_mode_entity") ||
      this._config.climate_extra_entity
    );
    const hasChg = Boolean(
      this._eff("charging_entity") ||
      this._eff("power_entity") ||
      this._eff("plug_entity") ||
      this._eff("charge_switch_entity") ||
      this._eff("charge_limit_entity") ||
      c.charges_json_url ||
      socId
    );

    return {
      hero: true,
      battery: Boolean(socId),
      consumption: Boolean((odoId && socId) || c.consumption_entity || c.cost_per_100km_entity),
      trips: Boolean(odoId || c.trips_json_url),
      climate: hasClim,
      charge: hasChg,
      location: Boolean(this._eff("location_entity") && hasLocObj),
    };
  }
};
