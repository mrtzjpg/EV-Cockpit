import { buildDemoData, buildSyntheticCurve } from "../helpers/demo.js";
import { fmtNum, toIsoDate } from "../helpers/format.js";

export const NormalizeMixin = (Base) => class extends Base {

  /* ===============================================================
     EXTERNE JSONS & 10-TAGE HA-HISTORIE
     =============================================================== */
  _normalizeCharge(row) {
    const rawDate = row.date || row.datum || row.start || row.start_time || row.timestamp || row.zeit || "";
    let date = "";
    let time = row.time || row.uhrzeit || "";
    const rawTsNum = Number(row.ts);
    let ts = Number.isFinite(rawTsNum) && rawTsNum > 0 ? rawTsNum : 0;
    if (typeof rawDate === "string") {
      const dm = rawDate.match(/(\d{4}-\d{2}-\d{2})/);
      if (dm) date = dm[1];
      else {
        const de = rawDate.match(/(\d{2})\.(\d{2})\.(\d{4})/);
        if (de) date = `${de[3]}-${de[2]}-${de[1]}`;
      }
      const tm = rawDate.match(/(\d{2}:\d{2})/);
      if (!time && tm) time = tm[1];
      if (!ts && (rawDate.includes("T") || rawDate.includes(":"))) {
        ts = Date.parse(rawDate) || 0;
      }
    }
    if (!ts && date) ts = Date.parse(`${date}T${time || "12:00"}:00`) || 0;

    const kwh = parseFloat(row.kwh ?? row.energy ?? row.geladen ?? row.loaded_kwh ?? row.menge ?? row.energie ?? 0) || 0;
    const fallbackPrice = this._getFallbackPricePerKwh();
    const rawCost = parseFloat(row.cost ?? row.kosten ?? row.preis ?? row.eur ?? row.total_cost);
    const cost = Number.isFinite(rawCost) ? rawCost : kwh * fallbackPrice;
    const duration = parseFloat(row.duration ?? row.dauer ?? row.minutes ?? row.dauer_min ?? 0) || 0;

    const socStartRaw = parseFloat(row.soc_start ?? row.start_soc ?? row.socStart);
    const socEndRaw = parseFloat(row.soc_end ?? row.end_soc ?? row.socEnd);
    const socStart = Number.isFinite(socStartRaw) ? Math.round(socStartRaw) : null;
    const socEnd = Number.isFinite(socEndRaw) ? Math.round(socEndRaw) : null;

    const rawCurve = row.curve || row.ladekurve || row.points || row.power_curve || row.data_points;
    let curve = [];
    let curveEstimated = false;
    if (Array.isArray(rawCurve)) {
      for (const p of rawCurve) {
        const s = parseFloat(p?.soc ?? p?.percent ?? p?.x);
        const k = parseFloat(p?.kw ?? p?.power ?? p?.y);
        if (Number.isFinite(s) && Number.isFinite(k)) {
          curve.push({ soc: Math.round(s), kw: Math.round(k * 10) / 10 });
        }
      }
      curve.sort((a, b) => a.soc - b.soc);
    }

    let avgKw = parseFloat(row.avg_kw ?? row.avgKw ?? row.durchschnitt_kw ?? row.schnitt_kw);
    if (!Number.isFinite(avgKw) && kwh > 0 && duration > 0) avgKw = kwh / (duration / 60);
    let peakKw = parseFloat(row.peak_kw ?? row.peakKw ?? row.max_kw ?? row.maxKw ?? row.spitze_kw ?? row.leistung);
    if (!Number.isFinite(peakKw) && curve.length) peakKw = Math.max(...curve.map((p) => p.kw));
    if (!Number.isFinite(avgKw) && curve.length) avgKw = curve.reduce((s, p) => s + p.kw, 0) / curve.length;

    const rawType = String(row.type || row.art || row.typ || row.mode || row.ac_dc || "").toUpperCase();
    const type = rawType.includes("DC") || rawType.includes("FAST") || rawType.includes("HPC") || (peakKw || avgKw || 0) >= 24 ? "DC" : "AC";

    if (!Number.isFinite(avgKw)) avgKw = type === "DC" ? 75 : 10.8;
    if (!Number.isFinite(peakKw)) peakKw = type === "DC" ? avgKw * 1.35 : Math.max(avgKw, 11.0);
    peakKw = Math.max(peakKw, avgKw);

    if (curve.length < 2) {
      curve = buildSyntheticCurve(socStart, socEnd, avgKw, peakKw, type);
      curveEstimated = true;
    }

    const location = row.location || row.ort || row.cpo || row.anbieter || row.station || row.tarif || "Ladestation";
    const avgTariffRaw = parseFloat(row.avgTariff ?? row.avg_tariff);
    const rawId = row.id ?? (ts > 0 ? String(ts) : "");
    return {
      id: String(rawId || ""),
      date: date || toIsoDate(new Date()),
      time: time || "",
      ts,
      kwh: Math.round(kwh * 10) / 10,
      netKwh: Number.isFinite(parseFloat(row.netKwh)) ? Math.round(parseFloat(row.netKwh) * 100) / 100 : null,
      chargingLossPct: Number.isFinite(parseFloat(row.chargingLossPct)) ? Math.round(parseFloat(row.chargingLossPct) * 10) / 10 : null,
      kwhEstimatedLoss: Boolean(row.kwhEstimatedLoss),
      grossKwhManual: Boolean(row.grossKwhManual),
      cost: Math.round(cost * 100) / 100,
      costManual: Boolean(row.costManual),
      type,
      location: String(location),
      duration: Math.round(duration),
      socStart,
      socEnd,
      peakKw: Math.round(peakKw * 10) / 10,
      avgKw: Math.round(avgKw * 10) / 10,
      curve,
      curveEstimated,
      isHome: Boolean(row.isHome),
      tariffSource: String(row.tariffSource || ""),
      energySource: String(row.energySource || ""),
      avgTariff: Number.isFinite(avgTariffRaw) ? avgTariffRaw : null,
      endTs: Number.isFinite(Number(row.endTs)) ? Number(row.endTs) : 0,
      chargeLogMerged: Boolean(row.chargeLogMerged),
      solarPct: Number.isFinite(parseFloat(row.solarPct)) ? Math.round(parseFloat(row.solarPct) * 10) / 10 : null,
      solarKwh: Number.isFinite(parseFloat(row.solarKwh)) ? Math.round(parseFloat(row.solarKwh) * 100) / 100 : null,
      gridKwh: Number.isFinite(parseFloat(row.gridKwh)) ? Math.round(parseFloat(row.gridKwh) * 100) / 100 : null,
      fuelCountry: String(row.fuelCountry || ""),
      fuelType: String(row.fuelType || ""),
      fuelPricePerLiter: Number.isFinite(parseFloat(row.fuelPricePerLiter)) ? parseFloat(row.fuelPricePerLiter) : null,
      fuelPriceSource: String(row.fuelPriceSource || ""),
      equivKm: Number.isFinite(parseFloat(row.equivKm)) ? parseFloat(row.equivKm) : null,
      fuelSavedLiters: Number.isFinite(parseFloat(row.fuelSavedLiters)) ? parseFloat(row.fuelSavedLiters) : null,
      iceCost: Number.isFinite(parseFloat(row.iceCost)) ? parseFloat(row.iceCost) : null,
      fuelSavings: Number.isFinite(parseFloat(row.fuelSavings)) ? parseFloat(row.fuelSavings) : null,
      effectiveCost: Number.isFinite(parseFloat(row.effectiveCost)) ? parseFloat(row.effectiveCost) : null,
      cpo: String(row.cpo || ""),
      stationAddress: String(row.stationAddress || ""),
      tags: Array.isArray(row.tags) ? row.tags.map((x) => String(x || "").trim()).filter(Boolean) : [],
      autoTags: [],
      excludedTags: Array.isArray(row.excludedTags) ? row.excludedTags.map((x) => String(x || "").trim()).filter(Boolean) : [],
      effectiveTags: Array.isArray(row.tags) ? row.tags.map((x) => String(x || "").trim()).filter(Boolean) : [],
      locationManual: Boolean(row.locationManual),
      greenPower: Boolean(row.greenPower),
      greenPowerManual: Boolean(row.greenPowerManual),
      gridCo2GKwh: Number.isFinite(parseFloat(row.gridCo2GKwh)) ? parseFloat(row.gridCo2GKwh) : null,
      gridCo2Source: String(row.gridCo2Source || ""),
      iceCo2Kg: Number.isFinite(parseFloat(row.iceCo2Kg)) ? parseFloat(row.iceCo2Kg) : null,
      evCo2Kg: Number.isFinite(parseFloat(row.evCo2Kg)) ? parseFloat(row.evCo2Kg) : null,
      co2SavedKg: Number.isFinite(parseFloat(row.co2SavedKg)) ? parseFloat(row.co2SavedKg) : null,
      mergedCharge: Boolean(row.mergedCharge || (Array.isArray(row.subSessions) && row.subSessions.length >= 2)),
      subSessions: Array.isArray(row.subSessions) ? row.subSessions : [],
      pauses: Array.isArray(row.pauses)
        ? row.pauses
            .filter((p) => p && Number.isFinite(Number(p.soc)) && Number(p.durationMin) >= 1)
            .map((p) => ({
              soc: Math.round(Number(p.soc)),
              durationMin: Math.round(Number(p.durationMin)),
              startTime: String(p.startTime || ""),
              endTime: String(p.endTime || ""),
              startTs: Number(p.startTs) || 0,
              endTs: Number(p.endTs) || 0,
            }))
            .sort((a, b) => a.soc - b.soc)
        : [],
    };
  }

  _normalizeTrip(row) {
    const rawDate = row.date || row.datum || row.start || row.start_time || row.timestamp || row.zeit || "";
    let date = "";
    let time = row.time || row.uhrzeit || "";
    const rawTsNum = Number(row.ts);
    let ts = Number.isFinite(rawTsNum) && rawTsNum > 0 ? rawTsNum : 0;
    if (typeof rawDate === "string") {
      const dm = rawDate.match(/(\d{4}-\d{2}-\d{2})/);
      if (dm) date = dm[1];
      else {
        const de = rawDate.match(/(\d{2})\.(\d{2})\.(\d{4})/);
        if (de) date = `${de[3]}-${de[2]}-${de[1]}`;
      }
      const tm = rawDate.match(/(\d{2}:\d{2})/);
      if (!time && tm) time = tm[1];
      if (!ts && (rawDate.includes("T") || rawDate.includes(":"))) {
        ts = Date.parse(rawDate) || 0;
      }
    }
    if (!ts && date) ts = Date.parse(`${date}T${time || "12:00"}:00`) || 0;

    const km = parseFloat(row.km ?? row.distance ?? row.strecke ?? row.distanz ?? 0) || 0;
    let kwh = parseFloat(row.kwh ?? row.energy ?? row.verbrauch_kwh ?? row.energie);
    let consumption = parseFloat(row.consumption ?? row.verbrauch ?? row.kwh_100km ?? row.avg_consumption);
    if (!Number.isFinite(consumption) && Number.isFinite(kwh) && km > 0) consumption = (kwh / km) * 100;
    if (!Number.isFinite(kwh) && Number.isFinite(consumption) && km > 0) kwh = (consumption * km) / 100;
    const duration = parseFloat(row.duration ?? row.dauer ?? row.minutes ?? row.dauer_min ?? 0) || 0;

    const rawFrom = row.from ?? row.start_ort ?? row.start_location ?? "";
    const rawTo = row.to ?? row.ziel ?? row.end_ort ?? row.location ?? row.ort ?? "";
    const from = String(rawFrom || "");
    const to = String(rawTo || `Fahrt (${fmtNum(km, 1)} km)`);

    let track = [];
    if (Array.isArray(row.track) || Array.isArray(row.route) || Array.isArray(row.gps)) {
      const rawT = row.track || row.route || row.gps;
      for (const pt of rawT) {
        if (Array.isArray(pt) && pt.length >= 2) {
          const la = parseFloat(pt[0]);
          const lo = parseFloat(pt[1]);
          if (Number.isFinite(la) && Number.isFinite(lo)) track.push([la, lo]);
        } else if (pt && typeof pt === "object") {
          const la = parseFloat(pt.lat ?? pt.latitude);
          const lo = parseFloat(pt.lon ?? pt.lng ?? pt.longitude);
          if (Number.isFinite(la) && Number.isFinite(lo)) track.push([la, lo]);
        }
      }
    } else if (row.start_lat != null && row.start_lon != null && row.end_lat != null && row.end_lon != null) {
      track = [
        [parseFloat(row.start_lat), parseFloat(row.start_lon)],
        [parseFloat(row.end_lat), parseFloat(row.end_lon)],
      ];
    }

    const socStartRaw = parseFloat(row.socStart ?? row.soc_start ?? row.start_soc);
    const socEndRaw = parseFloat(row.socEnd ?? row.soc_end ?? row.end_soc);
    const socStart = Number.isFinite(socStartRaw) ? Math.round(socStartRaw * 10) / 10 : null;
    const socEnd = Number.isFinite(socEndRaw) ? Math.round(socEndRaw * 10) / 10 : null;

    let profile = [];
    const rawProf = row.profile || row.verbrauchsverlauf || row.segments;
    if (Array.isArray(rawProf)) {
      for (const sp of rawProf) {
        const consVal = parseFloat(sp?.consKwh100 ?? sp?.consumption ?? sp?.cons ?? sp?.value);
        if (!Number.isFinite(consVal)) continue;
        profile.push({
          label: String(sp.label || ""),
          detail: String(sp.detail || ""),
          kmMark: parseFloat(sp.kmMark ?? sp.km ?? 0) || 0,
          socSub: parseFloat(sp.socSub ?? sp.soc ?? 0) || 0,
          speedKmh: parseFloat(sp.speedKmh ?? sp.speed ?? 0) || 0,
          consKwh100: Math.round(consVal * 10) / 10,
        });
      }
    }

    const rawId = row.id ?? (ts > 0 ? String(ts) : "");
    const driveDurRaw = parseFloat(row.driveDuration ?? row.drive_duration);
    const chargeDurRaw = parseFloat(row.chargeDuration ?? row.charge_duration);
    const pauseDurRaw = parseFloat(row.pauseDuration ?? row.pause_duration);
    const totalDurRaw = parseFloat(row.totalDuration ?? row.total_duration);
    const driveDuration = Number.isFinite(driveDurRaw) && driveDurRaw > 0 ? Math.round(driveDurRaw) : Math.round(duration);
    const chargeDuration = Number.isFinite(chargeDurRaw) && chargeDurRaw >= 0 ? Math.round(chargeDurRaw) : 0;
    const pauseDuration = Number.isFinite(pauseDurRaw) && pauseDurRaw >= 0 ? Math.round(pauseDurRaw) : 0;
    const totalDuration = Number.isFinite(totalDurRaw) && totalDurRaw > 0
      ? Math.round(totalDurRaw)
      : Math.max(driveDuration + chargeDuration + pauseDuration, Math.round(duration));
    const legs = Array.isArray(row.legs) ? row.legs.map((lg) => this._normalizeTrip(lg)) : [];
    const stops = Array.isArray(row.stops) ? row.stops.map((st) => ({ ...st })) : [];

    const trip = {
      id: String(rawId || ""),
      date: date || toIsoDate(new Date()),
      time: time || "",
      ts,
      km: Math.round(km * 10) / 10,
      kwh: Number.isFinite(kwh) ? Math.round(kwh * 100) / 100 : 0,
      consumption: Number.isFinite(consumption) ? Math.round(consumption * 10) / 10 : 0,
      duration: driveDuration,
      driveDuration,
      chargeDuration,
      pauseDuration,
      totalDuration,
      mergedTrip: Boolean(row.mergedTrip || legs.length >= 2),
      autoMerged: Boolean(row.autoMerged),
      legs,
      stops,
      tags: Array.isArray(row.tags) ? row.tags.map((x) => String(x || "").trim()).filter(Boolean) : [],
      autoTags: Array.isArray(row.autoTags) ? row.autoTags.map((x) => String(x || "").trim()).filter(Boolean) : [],
      excludedTags: Array.isArray(row.excludedTags) ? row.excludedTags.map((x) => String(x || "").trim()).filter(Boolean) : [],
      effectiveTags: Array.isArray(row.effectiveTags)
        ? row.effectiveTags.map((x) => String(x || "").trim()).filter(Boolean)
        : Array.isArray(row.tags)
        ? row.tags.map((x) => String(x || "").trim()).filter(Boolean)
        : [],
      extraCosts: Array.isArray(row.extraCosts)
        ? row.extraCosts
            .filter((x) => x && typeof x === "object")
            .map((x, idx) => ({
              id: String(x.id || `ec_${idx}`),
              label: String(x.label || (this._t ? this._t("extra_cost_default") : "Extra cost")).trim(),
              amount: Math.max(0, Math.round((parseFloat(x.amount) || 0) * 100) / 100),
            }))
        : [],
      extraCostsTotal: Number.isFinite(parseFloat(row.extraCostsTotal))
        ? Math.round(parseFloat(row.extraCostsTotal) * 100) / 100
        : 0,
      batteryPricePerKwh: Number.isFinite(parseFloat(row.batteryPricePerKwh))
        ? parseFloat(row.batteryPricePerKwh)
        : null,
      energyCost: Number.isFinite(parseFloat(row.energyCost))
        ? Math.round(parseFloat(row.energyCost) * 100) / 100
        : null,
      aboCostShare: Number.isFinite(parseFloat(row.aboCostShare))
        ? Math.round(parseFloat(row.aboCostShare) * 100) / 100
        : 0,
      tripCost: Number.isFinite(parseFloat(row.tripCost))
        ? Math.round(parseFloat(row.tripCost) * 100) / 100
        : null,
      avgSpeedKmh: Number.isFinite(parseFloat(row.avgSpeedKmh ?? row.avg_speed_kmh))
        ? Math.round(parseFloat(row.avgSpeedKmh ?? row.avg_speed_kmh) * 10) / 10
        : duration > 0 && km > 0
        ? Math.round((km / (duration / 60)) * 10) / 10
        : null,
      maxSpeedKmh: Number.isFinite(parseFloat(row.maxSpeedKmh ?? row.max_speed_kmh))
        ? Math.round(parseFloat(row.maxSpeedKmh ?? row.max_speed_kmh) * 10) / 10
        : null,
      gpsSource: String(row.gpsSource || ""),
      distanceSource: String(row.distanceSource || ""),
      bridgedGaps: Number(row.bridgedGaps) || 0,
      mapMatched: Boolean(row.mapMatched),
      roadSegments: Array.isArray(row.roadSegments) ? row.roadSegments : [],
      elevationProfile: Array.isArray(row.elevationProfile)
        ? row.elevationProfile
            .filter((p) => p && Number.isFinite(Number(p.m)))
            .map((p) => ({ km: Number(p.km) || 0, m: Number(p.m) }))
        : [],
      elevGainM: Number.isFinite(Number(row.elevGainM)) ? Number(row.elevGainM) : null,
      elevLossM: Number.isFinite(Number(row.elevLossM)) ? Number(row.elevLossM) : null,
      elevNetM: Number.isFinite(Number(row.elevNetM)) ? Number(row.elevNetM) : null,
      elevMinM: Number.isFinite(Number(row.elevMinM)) ? Number(row.elevMinM) : null,
      elevMaxM: Number.isFinite(Number(row.elevMaxM)) ? Number(row.elevMaxM) : null,
      elevDeltaKwh: Number.isFinite(Number(row.elevDeltaKwh)) ? Number(row.elevDeltaKwh) : null,
      elevDeltaKwh100: Number.isFinite(Number(row.elevDeltaKwh100)) ? Number(row.elevDeltaKwh100) : null,
      elevAdjustedCons: Number.isFinite(Number(row.elevAdjustedCons)) ? Number(row.elevAdjustedCons) : null,
      socStart,
      socEnd,
      profile,
      from,
      to,
      track,
      subSocApplied: Boolean(row.subSocApplied || (profile.length >= 2 && socStart != null && socEnd != null && (Math.abs(socStart - Math.round(socStart)) > 0.01 || Math.abs(socEnd - Math.round(socEnd)) > 0.01))),
      dataVersion: String(row.dataVersion || ""),
      efficiencyScore: Number.isFinite(Number(row.efficiencyScore)) ? Math.round(Number(row.efficiencyScore)) : null,
      scoreConfidence: String(row.scoreConfidence || ""),
      scoreMode: String(row.scoreMode || ""),
      scoreExpectedCons: Number.isFinite(Number(row.scoreExpectedCons)) ? Number(row.scoreExpectedCons) : null,
      scoreRatio: Number.isFinite(Number(row.scoreRatio)) ? Number(row.scoreRatio) : null,
      scoreDetails: row.scoreDetails && typeof row.scoreDetails === "object" ? { ...row.scoreDetails } : null,
      ambientTempC: Number.isFinite(Number(row.ambientTempC)) ? Number(row.ambientTempC) : null,
      isWet: Boolean(row.isWet),
      precipMm: Number.isFinite(Number(row.precipMm)) ? Number(row.precipMm) : 0,
      rainMm: Number.isFinite(Number(row.rainMm)) ? Number(row.rainMm) : 0,
      snowCm: Number.isFinite(Number(row.snowCm)) ? Number(row.snowCm) : 0,
      precipType: String(row.precipType || ""),
      weatherCode: Number.isFinite(Number(row.weatherCode)) ? Number(row.weatherCode) : 0,
      windSpeedKmh: Number.isFinite(Number(row.windSpeedKmh)) ? Number(row.windSpeedKmh) : null,
      windDirDeg: Number.isFinite(Number(row.windDirDeg)) ? Number(row.windDirDeg) : null,
      windGustsKmh: Number.isFinite(Number(row.windGustsKmh)) ? Number(row.windGustsKmh) : null,
      headwindKmh: Number.isFinite(Number(row.headwindKmh)) ? Number(row.headwindKmh) : null,
      crosswindKmh: Number.isFinite(Number(row.crosswindKmh)) ? Number(row.crosswindKmh) : null,
      weatherSource: String(row.weatherSource || ""),
      winterTires: Boolean(row.winterTires),
      drivingMetrics: row.drivingMetrics && typeof row.drivingMetrics === "object" ? { ...row.drivingMetrics } : null,
      nameManual: Boolean(row.nameManual),
      _hasExplicitFrom: Boolean(row.nameManual) || !this._isPlaceholderPlaceName(rawFrom),
      _hasExplicitTo: Boolean(row.nameManual) || !this._isPlaceholderPlaceName(rawTo),
    };

    this._applyTripLocationNames(trip);
    return trip;
  }

  async _fetchJsonArray(url) {
    const sep = url.includes("?") ? "&" : "?";
    const resp = await fetch(`${url}${sep}_t=${Date.now()}`, { cache: "no-store" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const json = await resp.json();
    if (Array.isArray(json)) return json;
    for (const k of ["charges", "sessions", "trips", "fahrten", "data", "items", "entries"]) {
      if (Array.isArray(json?.[k])) return json[k];
    }
    return [];
  }

  async _loadExternalJson(force = false) {
    if (!force && Date.now() - this._jsonLoadedAt < 60000) return;
    this._jsonLoadedAt = Date.now();

    if (this._config.charges_json_url) {
      try {
        const rows = await this._fetchJsonArray(this._config.charges_json_url);
        this._jsonCharges = rows
          .map((r) => this._normalizeCharge(r))
          .sort((a, b) => (b.ts || 0) - (a.ts || 0));
      } catch {
        this._jsonCharges = [];
      }
    } else {
      this._jsonCharges = [];
    }

    if (this._config.trips_json_url) {
      try {
        const rows = await this._fetchJsonArray(this._config.trips_json_url);
        this._jsonTrips = rows
          .map((r) => this._normalizeTrip(r))
          .sort((a, b) => (b.ts || 0) - (a.ts || 0));
      } catch {
        this._jsonTrips = [];
      }
    } else {
      this._jsonTrips = [];
    }

    this._rebuildMergedData();
    this._updateValues();
    this._renderOpenSheets();
    this._resolveTripAddressesAsync();
  }

  _rebuildMergedData() {
    const demo = buildDemoData();
    const useDemo = this._config.show_demo_fallback !== false;

    // 1. Ladevorgänge: EV-Cockpit-Integration (Store) > JSON-Langzeitdaten > HA-Historie
    const baseCharges = this._integrationCharges.length
      ? this._integrationCharges
      : this._jsonCharges;
    const baseChargesSource = this._integrationCharges.length ? "integration" : "json";

    if (baseCharges.length) {
      const mergedCharges = [...baseCharges];
      for (const hc of this._haCharges) {
        const hTs = hc.ts || 0;
        const isDup = mergedCharges.some((jc) => {
          const jStart = jc.ts || 0;
          const jEnd = Math.max(jStart, jc.endTs || (jStart + Math.max(1, jc.duration || 0) * 60000));
          if (hTs >= jStart - 30 * 60000 && hTs <= jEnd + 30 * 60000) return true;
          if (Math.abs(jStart - hTs) <= 120 * 60000) return true;
          if (Array.isArray(jc.subSessions)) {
            return jc.subSessions.some((sub) => Math.abs((Number(sub?.ts) || 0) - hTs) <= 30 * 60000);
          }
          return false;
        });
        if (!isDup) mergedCharges.push(hc);
      }
      mergedCharges.sort((a, b) => (b.ts || 0) - (a.ts || 0));
      this._charges = mergedCharges;
      this._chargesSource = baseChargesSource;
    } else if (false) {
      const mergedCharges = [...this._jsonCharges];
      for (const hc of this._haCharges) {
        const isDup = mergedCharges.some((jc) => Math.abs((jc.ts || 0) - (hc.ts || 0)) <= 120 * 60000);
        if (!isDup) mergedCharges.push(hc);
      }
      mergedCharges.sort((a, b) => (b.ts || 0) - (a.ts || 0));
      this._charges = mergedCharges;
      this._chargesSource = "json";
    } else if (this._haCharges.length) {
      this._charges = this._haCharges;
      this._chargesSource = "ha_history";
    } else if (useDemo) {
      this._charges = demo.charges;
      this._chargesSource = "demo";
    } else {
      this._charges = [];
      this._chargesSource = "empty";
    }
    this._charges.forEach((c, idx) => {
      c._idx = idx;
      const ck = this._chargeCostKey(c);
      if (this._chargesSource !== "integration" || !c.costManual) {
        if (Object.prototype.hasOwnProperty.call(this._chargeCostOverrides, ck)) {
          c.cost = this._chargeCostOverrides[ck];
          c.costManual = true;
        }
      }
      const metaOv = this._chargeMetaOverrides?.[ck];
      if (metaOv && typeof metaOv === "object") {
        if (metaOv.location && this._chargesSource !== "integration") {
          c.location = metaOv.location;
          c.locationManual = true;
        }
        if (typeof metaOv.greenPower === "boolean" && (this._chargesSource !== "integration" || !c.greenPowerManual)) {
          c.greenPower = metaOv.greenPower;
          c.greenPowerManual = true;
        }
        if (Array.isArray(metaOv.tags) && this._chargesSource !== "integration") {
          c.tags = metaOv.tags;
        }
        if (Array.isArray(metaOv.excludedTags) && this._chargesSource !== "integration") {
          c.excludedTags = metaOv.excludedTags;
        }
      }
    });

    // 2. Fahrten: EV-Cockpit-Integration (Store) > JSON-Langzeitdaten > HA-Historie
    const baseTrips = this._integrationTrips.length ? this._integrationTrips : this._jsonTrips;
    const baseTripsSource = this._integrationTrips.length ? "integration" : "json";

    if (baseTrips.length) {
      const hasHaSeries = this._haOdoPts.length >= 2 && this._haSocPts.length >= 2;
      const cap = Number(this._config.battery_capacity_kwh) || 77;
      const knownConsVals = [...baseTrips, ...this._haTrips]
        .filter((t) => t.consumption >= 8 && t.consumption <= 45 && t.km >= 5)
        .map((t) => t.consumption);
      const learnedCons = knownConsVals.length
        ? knownConsVals.reduce((a, b) => a + b, 0) / knownConsVals.length
        : 17.5;

      const usedHaTripIdx = new Set();
      const mergedTrips = baseTrips.map((jt) => {
        const copy = { ...jt };
        // Wenn diese gespeicherte Fahrt im 10-Tage-HA-Fenster liegt -> exakt die zeitlich nächste, passende HA-Fahrt zuordnen
        if (hasHaSeries && copy.ts > 0 && this._config.sub_soc_estimation !== false) {
          const haMinTs = this._haOdoPts[0].ts - 3600000;
          const haMaxTs = this._haOdoPts[this._haOdoPts.length - 1].ts + 3600000;
          if (copy.ts >= haMinTs && copy.ts <= haMaxTs) {
            const durMs = Math.max(2, copy.duration || Math.round(copy.km * 1.2)) * 60000;
            const jStart = copy.ts;
            const jEnd = jStart + durMs;
            const kmTol = Math.max(1.5, copy.km * 0.25);

            let bestIdx = -1;
            let bestScore = Infinity;
            for (let hi = 0; hi < this._haTrips.length; hi++) {
              if (usedHaTripIdx.has(hi)) continue;
              const ht = this._haTrips[hi];
              const hStart = ht.ts || 0;
              const hEnd = hStart + Math.max(2, ht.duration || Math.round(ht.km * 1.2)) * 60000;
              const kmDiff = Math.abs((ht.km || 0) - copy.km);
              if (kmDiff > kmTol) continue;

              const startDiff = Math.abs(hStart - jStart);
              const endDiff = Math.abs(hEnd - jStart); // Fallback falls JSON Endzeit statt Startzeit speichert
              const overlapMs = Math.max(0, Math.min(hEnd, jEnd) - Math.max(hStart, jStart));
              const minDurMs = Math.max(60000, Math.min(hEnd - hStart, durMs));
              const hasTimeMatch =
                startDiff <= 12 * 60000 ||
                overlapMs >= minDurMs * 0.4 ||
                (baseTripsSource === "json" && endDiff <= 10 * 60000);
              if (!hasTimeMatch) continue;

              // Plausibilitätscheck gegen SoC (verhindert Zuordnung der Hin-/Rückfahrt)
              if (Number.isFinite(copy.socStart) && Number.isFinite(ht.socStart)) {
                if (Math.abs(ht.socStart - copy.socStart) > 2.0) continue;
              }
              if (Number.isFinite(copy.socEnd) && Number.isFinite(ht.socEnd)) {
                if (Math.abs(ht.socEnd - copy.socEnd) > 2.0) continue;
              }

              const timeMetric = Math.min(startDiff, baseTripsSource === "json" ? endDiff : startDiff);
              const score = timeMetric + kmDiff * 45000;
              if (score < bestScore) {
                bestScore = score;
                bestIdx = hi;
              }
            }

            const isLegacyIntTrip =
              !copy.subSocApplied &&
              (!copy.profile || !copy.profile.length) &&
              (copy.socStart == null || Math.abs(copy.socStart - Math.round(copy.socStart)) < 0.01) &&
              (copy.socEnd == null || Math.abs(copy.socEnd - Math.round(copy.socEnd)) < 0.01);

            const endMatch = bestIdx >= 0 ? this._haTrips[bestIdx] : null;
            if (endMatch) {
              usedHaTripIdx.add(bestIdx);
              if (!copy.profile?.length && endMatch.profile?.length) copy.profile = endMatch.profile;
              if (endMatch.socStart != null && (copy.socStart == null || (isLegacyIntTrip && Math.abs(endMatch.socStart - copy.socStart) <= 1.5))) {
                copy.socStart = endMatch.socStart;
              }
              if (endMatch.socEnd != null && (copy.socEnd == null || (isLegacyIntTrip && Math.abs(endMatch.socEnd - copy.socEnd) <= 1.5))) {
                copy.socEnd = endMatch.socEnd;
              }
              if (endMatch.consumption > 0 && (!copy.consumption || copy.consumption <= 0 || isLegacyIntTrip)) {
                copy.consumption = endMatch.consumption;
                copy.kwh = endMatch.kwh;
              }
              if (isLegacyIntTrip) copy.subSocApplied = true;
            } else if (!copy.profile?.length) {
              const prof = this._buildTripProfile(
                this._haOdoPts,
                this._haSocPts,
                copy.ts,
                copy.ts + durMs,
                copy.km,
                copy.consumption || learnedCons,
                null,
                null,
                isLegacyIntTrip ? null : (Number.isFinite(copy.socStart) ? copy.socStart : null)
              );
              if (prof.length >= 2) {
                copy.profile = prof;
                if (isLegacyIntTrip) {
                  const pFirst = prof[0]?.socSub;
                  const pLast = prof[prof.length - 1]?.socSub;
                  if (Number.isFinite(pFirst) && (copy.socStart == null || Math.abs(pFirst - copy.socStart) <= 1.5)) {
                    copy.socStart = Math.round(pFirst * 10) / 10;
                  }
                  if (Number.isFinite(pLast) && (copy.socEnd == null || Math.abs(pLast - copy.socEnd) <= 1.5)) {
                    copy.socEnd = Math.round(pLast * 10) / 10;
                  }
                  if (Number.isFinite(copy.socStart) && Number.isFinite(copy.socEnd) && copy.socStart > copy.socEnd && copy.km > 0) {
                    const updKwh = ((copy.socStart - copy.socEnd) / 100) * cap;
                    const updCons = (updKwh / copy.km) * 100;
                    if (updCons >= 6 && updCons <= 55) {
                      copy.kwh = Math.round(updKwh * 100) / 100;
                      copy.consumption = Math.round(updCons * 10) / 10;
                    }
                  }
                  copy.subSocApplied = true;
                }
              }
            }
          }
        }
        // Kurze vergangene Fahrten ohne 1%-Sprung: realistischen Verbrauch statt 0 ansetzen
        if ((!copy.consumption || copy.consumption <= 0) && copy.km > 0 && this._config.sub_soc_estimation !== false) {
          copy.consumption = Math.round(learnedCons * 10) / 10;
          copy.kwh = Math.round(((copy.km * copy.consumption) / 100) * 100) / 100;
        }
        return copy;
      });

      // Alle noch nicht zugeordneten HA-Fahrten (inkl. vergangener Tage im 10-Tage-Fenster) sauber ergänzen
      for (let hi = 0; hi < this._haTrips.length; hi++) {
        if (usedHaTripIdx.has(hi)) continue;
        const ht = this._haTrips[hi];
        const hStart = ht.ts || 0;
        const hEnd = hStart + Math.max(2, ht.duration || 0) * 60000;
        const hS = Number(ht.startKm);
        const hE = Number(ht.endKm);
        const isDupOrOverlap = mergedTrips.some((jt) => {
          const jS = Number(jt.startKm);
          const jE = Number(jt.endKm);
          if (Number.isFinite(hS) && Number.isFinite(hE) && hE > hS + 0.05 && Number.isFinite(jS) && Number.isFinite(jE) && jE > jS + 0.05) {
            if (hE <= jS + 0.35 || jE <= hS + 0.35) return false;
            const overlapKm = Math.min(hE, jE) - Math.max(hS, jS);
            const minSpanKm = Math.max(0.1, Math.min(hE - hS, jE - jS));
            return overlapKm >= Math.max(0.5, minSpanKm * 0.4);
          }
          const jStart = jt.ts || 0;
          const jEnd = jStart + Math.max(2, jt.duration || 0) * 60000;
          const startClose = Math.abs(hStart - jStart) <= 10 * 60000;
          const kmClose = Math.abs((ht.km || 0) - (jt.km || 0)) <= Math.max(1.5, (jt.km || 0) * 0.25);
          if (startClose && kmClose) return true;
          return hStart <= jEnd + 2 * 60000 && hEnd >= jStart - 2 * 60000;
        });
        if (!isDupOrOverlap) mergedTrips.push(ht);
      }
      mergedTrips.sort((a, b) => (b.ts || 0) - (a.ts || 0));
      this._trips = mergedTrips;
      this._tripsSource = baseTripsSource;
    } else if (this._haTrips.length) {
      this._trips = this._haTrips;
      this._tripsSource = "ha_history";
    } else if (useDemo) {
      this._trips = demo.trips;
      this._tripsSource = "demo";
    } else {
      this._trips = [];
      this._tripsSource = "empty";
    }
    this._applyBracketTagPropagation();
    this._trips.forEach((t, idx) => {
      t._idx = idx;
      const tk = `${t.date || ""}|${t.time || ""}|${Number(t.km || 0).toFixed(1)}`;
      const nameOv = this._tripNameOverrides?.[tk];
      if (nameOv && typeof nameOv === "object" && (this._tripsSource !== "integration" || !t.nameManual)) {
        if (typeof nameOv.from === "string") t.from = nameOv.from;
        if (typeof nameOv.to === "string" && nameOv.to) t.to = nameOv.to;
        t.nameManual = true;
      }
    });
  }

  _applyBracketTagPropagation() {
    // Only explicitly assigned tags apply — no automatic tag assignment to trips or charges
    const normalizeExplicit = (arr) => {
      for (const obj of arr || []) {
        const expList = Array.isArray(obj.tags) ? obj.tags : [];
        obj.autoTags = [];
        const seen = new Set();
        const eff = [];
        for (const tg of expList) {
          const clean = String(tg || "").trim();
          const low = clean.toLowerCase();
          if (clean && !seen.has(low)) {
            seen.add(low);
            eff.push(clean);
          }
        }
        obj.effectiveTags = eff;
      }
    };
    normalizeExplicit(this._trips);
    normalizeExplicit(this._charges);
  }
};
