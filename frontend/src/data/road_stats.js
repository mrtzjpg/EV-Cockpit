import { KM_PER_MILE } from "../constants.js";
import { discoverDeviceEntities } from "../helpers/discovery.js";
import { fmtNum } from "../helpers/format.js";

export const RoadStatsMixin = (Base) => class extends Base {

  _computeTripRoadTimeline(trip, totalKmOverride = null) {
    const empty = { segments: [], urban: 0, rural: 0, motorway: 0, totalKm: 0, source: "none", note: "" };
    if (!trip) return empty;
    const km = Math.max(0, Number(totalKmOverride ?? trip.km) || 0);
    if (km <= 0) return empty;

    const codeToKey = { u: "urban", r: "rural", m: "motorway" };
    const buildResult = (rawList, source, note = "") => {
      const merged = [];
      for (const item of rawList) {
        const cat = codeToKey[item.cat] || item.cat;
        const dKm = Number(item.dKm) || 0;
        if (!cat || dKm <= 0.001) continue;
        if (merged.length && merged[merged.length - 1].cat === cat) {
          merged[merged.length - 1].dKm += dKm;
        } else {
          merged.push({ cat, dKm });
        }
      }
      const sumD = merged.reduce((s, x) => s + x.dKm, 0);
      if (sumD <= 0.001) return { ...empty, totalKm: km, note };
      const scale = km / sumD;
      const segs = merged.map((x) => ({ cat: x.cat, dKm: x.dKm * scale }));

      let uRaw = 0;
      let rRaw = 0;
      let mRaw = 0;
      for (const s of segs) {
        if (s.cat === "urban") uRaw += s.dKm;
        else if (s.cat === "rural") rRaw += s.dKm;
        else if (s.cat === "motorway") mRaw += s.dKm;
      }
      let u = Math.round(uRaw * 10) / 10;
      let r = Math.round(rRaw * 10) / 10;
      let m = Math.round(mRaw * 10) / 10;
      // Keep rounded category sum aligned with rounded trip km
      const targetRounded = Math.round(km * 10) / 10;
      const diff = Math.round((targetRounded - (u + r + m)) * 10) / 10;
      if (Math.abs(diff) >= 0.1 && Math.abs(diff) <= 0.3) {
        if (r >= u && r >= m && r + diff >= 0) r = Math.round((r + diff) * 10) / 10;
        else if (u >= m && u + diff >= 0) u = Math.round((u + diff) * 10) / 10;
        else if (m + diff >= 0) m = Math.round((m + diff) * 10) / 10;
      }
      return { segments: segs, urban: u, rural: r, motorway: m, totalKm: km, source, note };
    };

    // 1. Best precision: Street-level OSRM steps (persisted from Map-Matching OR cached with map route)
    const osrmSegs =
      (Array.isArray(trip.roadSegments) && trip.roadSegments.length ? trip.roadSegments : null) ||
      this._getCachedOsrmRoadSegments(trip);
    if (osrmSegs && osrmSegs.length) {
      return buildResult(
        osrmSegs.map(([c, d]) => ({ cat: c, dKm: d })),
        "osrm",
        ""
      );
    }

    const track = Array.isArray(trip.track) ? trip.track : [];
    if (km < 5) {
      if (track.length >= 2) {
        const [lat1, lon1] = track[0];
        const [lat2, lon2] = track[track.length - 1];
        const dEndKm = this._haversineMeters([lat1, lon1], [lat2, lon2]) / 1000;
        if (dEndKm <= 3.5) {
          return buildResult([{ cat: "urban", dKm: km }], "short", this._t("road_short_urban_note", { d: this._fmtDist(5, 0) }));
        }
      } else {
        return buildResult([{ cat: "urban", dKm: km }], "short", this._t("road_short_urban_note", { d: this._fmtDist(5, 0) }));
      }
    }

    // 2. Recorded speed profile intervals along the trip (scaled cleanly to 0 -> km)
    const prof = Array.isArray(trip.profile) ? trip.profile : [];
    const profSegs = [];
    if (prof.length >= 2) {
      let prevM = 0;
      for (const pr of prof) {
        const mk = Number(pr.kmMark);
        const spd = Number(pr.speedKmh);
        if (!Number.isFinite(mk) || mk <= prevM + 0.05) continue;
        const dKm = mk - prevM;
        const effSpd = Number.isFinite(spd) && spd > 0 ? spd : 45;
        const cat = effSpd >= 98 ? "motorway" : effSpd >= 55 ? "rural" : "urban";
        profSegs.push({ cat, dKm });
        prevM = mk;
      }
    }
    if (profSegs.length >= 2) {
      return buildResult(profSegs, "profile", "");
    }

    // 3. Stored backend breakdown (with realistic start/end urban layout when mixed)
    if (trip.roadClassBreakdown && typeof trip.roadClassBreakdown === "object") {
      const u = Math.max(0, Number(trip.roadClassBreakdown.urban) || 0);
      const r = Math.max(0, Number(trip.roadClassBreakdown.rural) || 0);
      const m = Math.max(0, Number(trip.roadClassBreakdown.motorway) || 0);
      const tot = u + r + m;
      if (tot > 0.05) {
        const segs = [];
        if (u > 0.05 && (r > 0.05 || m > 0.05)) {
          segs.push({ cat: "urban", dKm: u * 0.5 });
          if (r > 0.05 && m > 0.05) {
            segs.push({ cat: "rural", dKm: r * 0.5 });
            segs.push({ cat: "motorway", dKm: m });
            segs.push({ cat: "rural", dKm: r * 0.5 });
          } else {
            if (r > 0.05) segs.push({ cat: "rural", dKm: r });
            if (m > 0.05) segs.push({ cat: "motorway", dKm: m });
          }
          segs.push({ cat: "urban", dKm: u * 0.5 });
        } else {
          if (u > 0.05) segs.push({ cat: "urban", dKm: u });
          if (r > 0.05) segs.push({ cat: "rural", dKm: r });
          if (m > 0.05) segs.push({ cat: "motorway", dKm: m });
        }
        const note = km < 5 && r < 0.05 && m < 0.05 ? this._t("road_short_urban_note", { d: this._fmtDist(5, 0) }) : "";
        return buildResult(segs, "stored", note);
      }
    }

    // 4. Fallback from average trip speed (with realistic urban start/end approach for >= 8 km trips)
    const avgSpd =
      Number.isFinite(trip.avgSpeedKmh) && trip.avgSpeedKmh > 0
        ? trip.avgSpeedKmh
        : trip.duration > 0
        ? km / (trip.duration / 60)
        : 50;
    const note = track.length < 2 && km >= 5 ? this._t("road_no_track_note") : "";
    if (km >= 8 && avgSpd >= 55) {
      const urbanEnds = Math.min(3.2, Math.max(1.2, km * 0.10));
      const rem = Math.max(0, km - urbanEnds);
      if (avgSpd >= 90) {
        const mShare = Math.min(0.78, Math.max(0.35, (avgSpd - 68) / 55));
        const mPart = rem * mShare;
        const rPart = rem - mPart;
        return buildResult(
          [
            { cat: "urban", dKm: urbanEnds * 0.5 },
            { cat: "rural", dKm: rPart * 0.5 },
            { cat: "motorway", dKm: mPart },
            { cat: "rural", dKm: rPart * 0.5 },
            { cat: "urban", dKm: urbanEnds * 0.5 },
          ],
          "estimate",
          note
        );
      }
      return buildResult(
        [
          { cat: "urban", dKm: urbanEnds * 0.5 },
          { cat: "rural", dKm: rem },
          { cat: "urban", dKm: urbanEnds * 0.5 },
        ],
        "estimate",
        note
      );
    }
    const cat = avgSpd >= 98 ? "motorway" : avgSpd >= 55 ? "rural" : "urban";
    return buildResult([{ cat, dKm: km }], "estimate", note);
  }

  _computeTripRoadBreakdown(trip) {
    const tl = this._computeTripRoadTimeline(trip);
    return {
      urban: tl.urban,
      rural: tl.rural,
      motorway: tl.motorway,
      note: tl.note,
    };
  }
  _computePeriodRoadStats(trips, fallbackConsKwh100 = 18.0) {
    const buckets = {
      urban: { km: 0, kwh: 0 },
      rural: { km: 0, kwh: 0 },
      motorway: { km: 0, kwh: 0 },
    };

    const spdFactor = (spd) => {
      const v = Math.max(15, Math.min(160, spd || 50));
      if (v < 45) return 0.96;
      if (v < 90) return 0.92;
      return 1.18;
    };

    for (const t of trips || []) {
      const km = Math.max(0, Number(t.km) || 0);
      if (km <= 0) continue;
      const bd = this._computeTripRoadBreakdown(t);
      const bSum = bd.urban + bd.rural + bd.motorway;
      const uKm = bSum > 0.05 ? bd.urban * (km / bSum) : km;
      const rKm = bSum > 0.05 ? bd.rural * (km / bSum) : 0;
      const mKm = bSum > 0.05 ? bd.motorway * (km / bSum) : 0;

      buckets.urban.km += uKm;
      buckets.rural.km += rKm;
      buckets.motorway.km += mKm;

      const baseCons =
        Number(t.consumption) > 6 && Number(t.consumption) < 55
          ? Number(t.consumption)
          : Number(t.kwh) > 0
          ? (Number(t.kwh) / km) * 100
          : fallbackConsKwh100;

      // Weight category consumption realistically around the trip's actual consumption
      const wU = 0.96;
      const wR = 0.92;
      const wM = 1.20;
      const denom = uKm * wU + rKm * wR + mKm * wM;
      const unitCons = denom > 0.01 ? (baseCons * km) / denom : baseCons;

      buckets.urban.kwh += (uKm * unitCons * wU) / 100;
      buckets.rural.kwh += (rKm * unitCons * wR) / 100;
      buckets.motorway.kwh += (mKm * unitCons * wM) / 100;
    }

    const totKm = buckets.urban.km + buckets.rural.km + buckets.motorway.km;
    const buildItem = (key, label) => {
      const b = buckets[key];
      const sharePct = totKm > 0.05 ? Math.round((b.km / totKm) * 1000) / 10 : 0;
      const consKwh100 = b.km >= 0.2 && b.kwh > 0 ? b.kwh / (b.km / 100) : null;
      return {
        key,
        label,
        km: Math.round(b.km * 10) / 10,
        sharePct,
        consKwh100,
      };
    };

    return {
      totKm,
      items: [
        buildItem("urban", this._t("road_urban")),
        buildItem("rural", this._t("road_rural")),
        buildItem("motorway", this._t("road_motorway")),
      ],
    };
  }

  _parseConsumptionToKwh100(displayVal, unitOverride = null) {
    const v = parseFloat(String(displayVal ?? "").replace(",", "."));
    if (!Number.isFinite(v) || v <= 0) return NaN;
    const u = unitOverride || this._effectiveConsumptionUnit();
    if (u === "wh_km") return v / 10;
    if (u === "wh_mi") return (v / 10) / KM_PER_MILE;
    if (u === "mi_kwh") return 100 / (v * KM_PER_MILE);
    return v;
  }

  _parseDistToKm(displayVal) {
    const v = parseFloat(String(displayVal ?? "").replace(",", "."));
    if (!Number.isFinite(v) || v <= 0) return NaN;
    return this._isImperialDist() ? v * KM_PER_MILE : v;
  }

  _getConsumptionBaselineInfo() {
    const be = this._integrationEntry?.consumption_baseline;
    let bKm = Number(be?.km) || 0;
    let bCons = Number(be?.kwh_100) || 0;
    let refKm = Number(be?.ref_km) || 0;
    let refKwh = Number(be?.ref_kwh) || 0;
    let calFactor = Number(be?.cal_factor);

    if (!(bKm > 0 && bCons > 0) && this._localConsBaseline) {
      const lKm = Number(this._localConsBaseline.km) || 0;
      const lCons = Number(this._localConsBaseline.kwh_100) || 0;
      if (lKm > 0 && lCons > 0 && !this._integrationEntry) {
        bKm = lKm;
        bCons = lCons;
        refKm = Number(this._localConsBaseline.ref_km) || 0;
        refKwh = Number(this._localConsBaseline.ref_kwh) || 0;
        calFactor = Number(this._localConsBaseline.cal_factor);
      }
    }

    const tripsWithE = (this._trips || []).filter((t) => t.kwh > 0 && t.km > 0);
    const curKm = tripsWithE.reduce((s, t) => s + t.km, 0);
    const curKwh = tripsWithE.reduce((s, t) => s + t.kwh, 0);
    const active = bKm > 0 && bCons >= 6 && bCons <= 55;

    if (!active) {
      calFactor = 1.0;
    } else if (!Number.isFinite(calFactor) || calFactor < 0.85 || calFactor > 1.15 || Math.abs(calFactor - 1.0) < 1e-4) {
      if (refKm >= 30 && refKwh > 0.5) {
        const meas = (refKwh / refKm) * 100;
        if (meas >= 6 && meas <= 55) calFactor = Math.max(0.85, Math.min(1.15, bCons / meas));
        else calFactor = 1.0;
      } else if (curKm >= 30 && curKwh > 0.5) {
        const meas = (curKwh / curKm) * 100;
        if (meas >= 6 && meas <= 55) calFactor = Math.max(0.85, Math.min(1.15, bCons / meas));
        else calFactor = 1.0;
      } else {
        calFactor = 1.0;
      }
    }

    const preKm = active ? Math.max(0, bKm - refKm) : 0;
    const preKwh = active ? (preKm * bCons) / 100 : 0;
    const deltaKm = active ? Math.max(0, curKm - refKm) : 0;
    const deltaKwh = active ? Math.max(0, curKwh - refKwh) * calFactor : 0;
    const combinedKm = active ? preKm + curKm : curKm;
    const combinedKwh = active ? preKwh + curKwh * calFactor : curKwh;
    const combinedCons =
      active && combinedKm > 0 && combinedKwh > 0 ? (combinedKwh / combinedKm) * 100 : null;

    return {
      active,
      km: bKm,
      kwh_100: bCons,
      ref_km: refKm,
      ref_kwh: refKwh,
      calFactor: Math.round(calFactor * 10000) / 10000,
      preKm,
      deltaKm,
      deltaKwh,
      combinedKm,
      combinedKwh,
      combinedCons,
    };
  }

  async _saveConsumptionBaseline(rawDist, rawCons, isReset = false) {
    let cleanKm = 0;
    let cleanCons = 0;
    if (!isReset) {
      const kmVal = this._parseDistToKm(rawDist);
      const consVal = this._parseConsumptionToKwh100(rawCons);
      if (!Number.isFinite(kmVal) || kmVal <= 0 || !Number.isFinite(consVal) || consVal < 6 || consVal > 55) {
        return false;
      }
      cleanKm = Math.round(kmVal * 100) / 100;
      cleanCons = Math.round(consVal * 1000) / 1000;
    }

    const tripsWithE = (this._trips || []).filter((t) => t.kwh > 0 && t.km > 0);
    const curKm = Math.round(tripsWithE.reduce((s, t) => s + t.km, 0) * 1000) / 1000;
    const curKwh = Math.round(tripsWithE.reduce((s, t) => s + t.kwh, 0) * 1000) / 1000;

    const localObj = isReset
      ? { km: 0, kwh_100: 0, ref_km: 0, ref_kwh: 0 }
      : { km: cleanKm, kwh_100: cleanCons, ref_km: curKm, ref_kwh: curKwh };
    this._localConsBaseline = localObj;
    this._saveLocalCache("ev_hero_cons_base_v1", localObj, 20);

    if (this._integrationEntry) {
      this._integrationEntry.consumption_baseline = { ...localObj, updated_at: isReset ? "" : new Date().toISOString() };
    }

    if (this._hass && typeof this._hass.callWS === "function") {
      try {
        const res = await this._hass.callWS({
          type: "ev_cockpit/set_consumption_baseline",
          entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
          km: cleanKm,
          kwh_per_100km: cleanCons,
        });
        if (this._integrationEntry && res?.consumption_baseline) {
          this._integrationEntry.consumption_baseline = res.consumption_baseline;
        }
      } catch {}
    }
    this._updateValues();
    this._renderOpenSheets();
    return true;
  }

  _fmtConsumptionVal(kwhPer100) {
    const v = this._convConsumption(kwhPer100);
    return fmtNum(v, this._consumptionDigits());
  }

  _consumptionUnitLabel() {
    const u = this._effectiveConsumptionUnit();
    if (u === "wh_km") return "Wh/km";
    if (u === "wh_mi") return "Wh/mi";
    if (u === "mi_kwh") return "mi/kWh";
    return "kWh/100 km";
  }

  _isIceComparisonEnabled() {
    if (this._config.show_ice_comparison === false) return false;
    if (this._integrationEntry?.settings?.ice_comparison_enabled === false) return false;
    if (this._integrationEntry?.ice_comparison?.enabled === false) return false;
    return true;
  }

  _isCo2SavingsEnabled() {
    if (!this._isIceComparisonEnabled()) return false;
    if (this._config.show_co2_savings === false) return false;
    if (this._integrationEntry?.settings?.show_co2_savings === false) return false;
    if (this._integrationEntry?.ice_comparison?.show_co2 === false) return false;
    return true;
  }

  _isEnergyEquivalentEnabled() {
    if (this._config.show_energy_equivalent === false) return false;
    if (this._integrationEntry?.settings?.show_energy_equivalent === false) return false;
    if (this._integrationEntry?.ice_comparison?.show_energy_equivalent === false) return false;
    return true;
  }

  _fmtCo2Mass(kg) {
    if (!Number.isFinite(kg)) return "– kg";
    const absKg = Math.abs(kg);
    if (absKg >= 1000) return `${fmtNum(absKg / 1000, 2)} t`;
    if (absKg >= 100) return `${fmtNum(absKg, 0)} kg`;
    return `${fmtNum(absKg, 1)} kg`;
  }

  _useUsGallons() {
    return this._isImperialDist() && this._currency().code !== "GBP";
  }

  _fuelVolUnit() {
    return this._useUsGallons() ? "gal" : "L";
  }

  _fmtFuelVol(liters, digits = 1) {
    if (!Number.isFinite(liters)) return `– ${this._fuelVolUnit()}`;
    const v = this._useUsGallons() ? liters / 3.785411784 : liters;
    return `${fmtNum(v, v >= 100 ? 0 : digits)} ${this._fuelVolUnit()}`;
  }

  _fmtFuelPrice(pricePerLiter) {
    if (!Number.isFinite(pricePerLiter)) return "–";
    const v = this._useUsGallons() ? pricePerLiter * 3.785411784 : pricePerLiter;
    return this._fmtMoney(v, 2);
  }

  _fmtEnergyEquivalent(kwhPer100, shortMode = false) {
    if (!Number.isFinite(kwhPer100) || kwhPer100 <= 0) return "";
    const iceType = String(this._integrationEntry?.ice_comparison?.fuel_type || "petrol").toLowerCase();
    if (this._isImperialDist()) {
      // US EPA MPGe (33.705 kWh per US gallon gasoline) / UK imperial gallon (38.64 kWh)
      const kwhPerGal = this._currency().code === "GBP" ? 38.64 : 33.705;
      const mpge = Math.round((kwhPerGal / kwhPer100) * (100 / KM_PER_MILE));
      return shortMode
        ? this._t("cons_equiv_short_mpge", { val: fmtNum(mpge, 0) })
        : this._t("cons_equiv_mpge", { val: fmtNum(mpge, 0) });
    }
    const kwhPerLiter = iceType === "diesel" ? 9.8 : 8.5;
    const lPer100 = kwhPer100 / kwhPerLiter;
    if (shortMode) {
      return this._t("cons_equiv_short", { val: fmtNum(lPer100, 1) });
    }
    return this._t(iceType === "diesel" ? "cons_equiv_diesel" : "cons_equiv_petrol", {
      val: fmtNum(lPer100, 1),
    });
  }

  _fmtIcePriceSource(src) {
    if (src === "sensor") return this._t("ice_src_sensor");
    if (src === "fuel_prices_eu_live") return this._t("ice_src_live");
    if (src === "fuel_prices_eu_history") return this._t("ice_src_hist");
    return this._t("ice_src_fallback");
  }

  _computeChargeIceComparison(charge) {
    if (!charge || !(Number(charge.kwh) > 0)) return null;
    const iceMeta = this._integrationEntry?.ice_comparison || {};
    const fuelType = String(charge.fuelType || iceMeta.fuel_type || "petrol").toLowerCase();
    const iceCons = Number(iceMeta.consumption_l_100km) || 7.5;
    const cc = String(charge.fuelCountry || iceMeta.country || "DE");
    const pricePerL = Number.isFinite(charge.fuelPricePerLiter)
      ? charge.fuelPricePerLiter
      : Number(iceMeta.current_price_per_liter) || 1.75;
    const src = String(charge.fuelPriceSource || iceMeta.current_price_source || "fallback");

    let liters = charge.fuelSavedLiters;
    let equivKm = charge.equivKm;
    let iceCost = charge.iceCost;
    let savings = charge.fuelSavings;
    const evCost = Number.isFinite(charge.effectiveCost) ? charge.effectiveCost : Number(charge.cost) || 0;

    if (!Number.isFinite(liters) || liters <= 0) {
      const cap = this._getCapacityKwh();
      const netKwh =
        charge.socStart != null && charge.socEnd != null && charge.socEnd > charge.socStart
          ? ((charge.socEnd - charge.socStart) / 100) * cap
          : Number(charge.kwh) * 0.92;
      const evCons = Math.max(6, this._computeStatsSummary().avgCons || 17.5);
      equivKm = (netKwh / (evCons / 100));
      liters = (equivKm / 100) * iceCons;
      iceCost = liters * pricePerL;
      savings = iceCost - evCost;
    }

    const gridCo2G = Number.isFinite(charge.gridCo2GKwh)
      ? charge.gridCo2GKwh
      : Number(iceMeta.current_grid_co2_g_kwh) || 344;
    const co2PerL = fuelType === "diesel" ? 2.65 : 2.37;
    const iceCo2Kg = Number.isFinite(charge.iceCo2Kg) ? charge.iceCo2Kg : (Number(liters) || 0) * co2PerL;
    const isGreen = Boolean(charge.greenPower);
    const evGridKwh = Number.isFinite(charge.gridKwh) ? charge.gridKwh : Number(charge.kwh) || 0;
    const evCo2Kg = isGreen
      ? 0
      : Number.isFinite(charge.evCo2Kg)
      ? charge.evCo2Kg
      : (evGridKwh * gridCo2G) / 1000;
    const co2SavedKg = isGreen
      ? iceCo2Kg
      : Number.isFinite(charge.co2SavedKg)
      ? charge.co2SavedKg
      : iceCo2Kg - evCo2Kg;

    return {
      fuelType,
      iceCons,
      cc,
      pricePerL,
      src,
      gridCo2G,
      equivKm: Number(equivKm) || 0,
      liters: Number(liters) || 0,
      iceCost: Number(iceCost) || 0,
      evCost,
      savings: Number(savings) || 0,
      iceCo2Kg: Number(iceCo2Kg) || 0,
      evCo2Kg: Number(evCo2Kg) || 0,
      co2SavedKg: Number(co2SavedKg) || 0,
    };
  }

  _getOdoKm() {
    const eid = this._eff("odometer_entity");
    const val = this._getNumber(eid, null);
    if (val === null) return null;
    const unit = String(this._getStateObj(eid)?.attributes?.unit_of_measurement || "").trim().toLowerCase();
    if (unit === "mi" || unit === "mile" || unit === "miles") return val * KM_PER_MILE;
    return val;
  }

  _getRangeDisplay() {
    const eid = this._eff("range_entity");
    const val = this._getNumber(eid, null);
    if (val === null) return { value: null, unit: this._distUnit() };
    const rawUnit = String(this._getStateObj(eid)?.attributes?.unit_of_measurement || "").trim().toLowerCase();
    const srcImp = rawUnit === "mi" || rawUnit === "mile" || rawUnit === "miles";
    const dstImp = this._isImperialDist();
    let dispVal = val;
    if (srcImp && !dstImp) dispVal = val * KM_PER_MILE;
    else if (!srcImp && dstImp) dispVal = val / KM_PER_MILE;
    return { value: dispVal, unit: this._distUnit() };
  }

  /* ===============================================================
     GERÄTE-AUTO-ERKENNUNG
     =============================================================== */
  _refreshDiscovery() {
    const deviceId = this._config.device_id;
    if (!deviceId || !this._hass?.entities) {
      this._discovered = {};
      this._discoveredKey = "";
      return;
    }
    const cacheKey = `${deviceId}:${Object.keys(this._hass.entities).length}`;
    if (this._discoveredKey === cacheKey) return;
    this._discoveredKey = cacheKey;
    this._discovered = discoverDeviceEntities(this._hass, deviceId);
  }

  _eff(key) {
    if (this._config[key]) return this._config[key];
    if (this._integrationEntry) {
      return this._integrationEntities?.[key] || "";
    }
    return this._discovered?.[key] || "";
  }

  _getCapacityKwh() {
    const iVal = Number(this._integrationEntry?.settings?.battery_capacity_kwh);
    if (Number.isFinite(iVal) && iVal > 0 && (this._config.battery_capacity_kwh == null || this._config.battery_capacity_kwh === 77)) {
      return iVal;
    }
    return Number(this._config.battery_capacity_kwh) || (Number.isFinite(iVal) && iVal > 0 ? iVal : 77);
  }

  _getFallbackPricePerKwh() {
    const iVal = Number(this._integrationEntry?.settings?.avg_price_per_kwh);
    if (Number.isFinite(iVal) && iVal > 0 && (this._config.avg_price_per_kwh == null || this._config.avg_price_per_kwh === 0.49)) {
      return iVal;
    }
    return Number(this._config.avg_price_per_kwh) || (Number.isFinite(iVal) && iVal > 0 ? iVal : 0.49);
  }
};
