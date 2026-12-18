import { tr } from "../i18n/index.js";

export const DataApiMixin = (Base) => class extends Base {

  async _loadIntegrationData(force = false) {
    if (!this._hass || typeof this._hass.callWS !== "function") return;
    if (this._integrationLoading) return;
    const key = `${this._config.entry_id || ""}|${this._config.device_id || ""}`;
    if (!force && this._integrationKey === key && Date.now() - this._integrationLoadedAt < 60000) return;

    this._integrationLoading = true;
    try {
      const res = await this._hass.callWS({ type: "ev_cockpit/list_entries" });
      const entries = Array.isArray(res?.entries) ? res.entries : [];
      let matched = null;
      if (this._config.entry_id) {
        matched = entries.find((e) => String(e.entry_id) === String(this._config.entry_id)) || {
          entry_id: String(this._config.entry_id),
          vehicle_device_id: String(this._config.device_id || ""),
        };
      } else if (this._config.device_id) {
        matched =
          entries.find(
            (e) =>
              e.vehicle_device_id === this._config.device_id ||
              e.cockpit_device_id === this._config.device_id
          ) || null;
      } else if (entries.length === 1 && !this._config.soc_entity && !this._config.odometer_entity) {
        matched = entries[0];
      }

      if (!matched) {
        this._integrationEntry = null;
        this._integrationEntities = {};
        this._integrationCaps = null;
        this._integrationCharges = [];
        this._integrationTrips = [];
        this._integrationActiveCharge = null;
        this._friendsSync = null;
        this._integrationError = "";
      this._integrationLoadedAt = Date.now();
        this._integrationKey = key;
        return;
      }

      const data = await this._hass.callWS({
        type: "ev_cockpit/get_data",
        entry_id: matched.entry_id,
      });

      this._integrationEntry = data || matched;
      this._syncAbosWithBackend(this._integrationEntry);
      if (this._integrationEntry?.settings?.tag_colors && typeof this._integrationEntry.settings.tag_colors === "object") {
        this._tagColors = { ...this._tagColors, ...this._integrationEntry.settings.tag_colors };
        this._saveLocalCache("ev_hero_tag_colors_v1", this._tagColors, 200);
      }
      this._integrationEntities = {
        ...(data?.sensors || {}),
        ...(data?.helper_entities || {}),
      };
      this._integrationCaps = data?.capabilities || matched.capabilities || null;
      this._integrationCharges = (Array.isArray(data?.charges) ? data.charges : [])
        .reduce((acc, r) => {
          try {
            acc.push(this._normalizeCharge(r));
          } catch (e) {
            console.warn("[ev-hero-card] skipped malformed charge row:", e, r);
          }
          return acc;
        }, [])
        .sort((a, b) => (b.ts || 0) - (a.ts || 0));
      this._integrationTrips = (Array.isArray(data?.trips) ? data.trips : [])
        .reduce((acc, r) => {
          try {
            acc.push(this._normalizeTrip(r));
          } catch (e) {
            console.warn("[ev-hero-card] skipped malformed trip row:", e, r);
          }
          return acc;
        }, [])
        .sort((a, b) => (b.ts || 0) - (a.ts || 0));
      this._integrationActiveCharge = data?.active_charge || null;
      this._friendsSync = data?.friends_sync || matched?.friends_sync || null;
      this._integrationError = "";

      this._integrationLoadedAt = Date.now();
      this._integrationKey = key;
      this._rebuildMergedData();
      if (this._selectedTrip) {
        const selId = String(this._selectedTrip.id || this._selectedTrip.ts || "");
        const refreshed = this._trips.find((x) => String(x.id || x.ts || "") === selId);
        if (refreshed) this._selectedTrip = refreshed;
      }
      if (this._selectedCharge) {
        const selCId = String(this._selectedCharge.id || this._selectedCharge.ts || "");
        const refreshedC = this._charges.find((x) => String(x.id || x.ts || "") === selCId);
        if (refreshedC) this._selectedCharge = refreshedC;
      }
      this._nameRefreshActive = Boolean(data?.geo_refresh_running);
      if (!this._nameRefreshActive && this._nameRefreshPollTimer) {
        clearInterval(this._nameRefreshPollTimer);
        this._nameRefreshPollTimer = null;
      } else if (this._nameRefreshActive && !this._nameRefreshPollTimer) {
        this._nameRefreshPollTimer = setInterval(() => {
          if (!this._nameRefreshActive) {
            clearInterval(this._nameRefreshPollTimer);
            this._nameRefreshPollTimer = null;
            return;
          }
          this._loadIntegrationData(true);
        }, 4500);
      }
      this._updateValues();
      this._renderOpenSheets();
      this._resolveTripAddressesAsync();
      this._reportDashboardUrl();
      this._consumeDeepLink();
    } catch (err) {
      this._integrationError = String(err?.message || err || "ws_error");
      console.warn("[ev-hero-card] _loadIntegrationData failed:", err);
      this._integrationLoadedAt = Date.now();
      this._integrationKey = key;
    } finally {
      this._integrationLoading = false;
    }
  }

  /* ===============================================================
     CACHING, GEOCODING (NOMINATIM) & OSRM ROUTING
     =============================================================== */
  _loadLocalCache(key) {
    try {
      return JSON.parse(localStorage.getItem(key) || "{}") || {};
    } catch {
      return {};
    }
  }

  _saveLocalCache(key, obj, maxKeys = 250) {
    try {
      const keys = Object.keys(obj);
      if (keys.length > maxKeys) {
        for (const k of keys.slice(0, keys.length - maxKeys)) delete obj[k];
      }
      localStorage.setItem(key, JSON.stringify(obj));
    } catch {}
  }

  _geoKey(lat, lon) {
    return `${Number(lat).toFixed(4)},${Number(lon).toFixed(4)}`;
  }

  _formatZoneName(state) {
    const s = String(state || "").trim();
    if (!s) return null;
    const low = s.toLowerCase();
    if (low === "home") return this._t("home");
    if (["not_home", "unknown", "unavailable", "away"].includes(low)) return null;
    return s;
  }

  _nearestLoc(locPts, targetTs, maxGapMs = 45 * 60 * 1000) {
    if (!locPts || !locPts.length) return null;
    let best = null;
    let bestDiff = Infinity;
    for (const p of locPts) {
      const diff = Math.abs(p.ts - targetTs);
      if (diff < bestDiff) {
        bestDiff = diff;
        best = p;
      }
    }
    return best && bestDiff <= maxGapMs ? best : null;
  }

  async _fetchGeoAddress(lat, lon) {
    const key = this._geoKey(lat, lon);
    const cached = this._geoCache[key];
    if (cached && "district" in cached && (cached.city || cached.streetFull)) return cached;

    const url = `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${encodeURIComponent(
      lat
    )}&lon=${encodeURIComponent(lon)}&zoom=18&addressdetails=1&accept-language=${encodeURIComponent(this._lang())}`;

    const resp = await fetch(url, { headers: { Accept: "application/json" } });
    if (!resp.ok) return null;
    const data = await resp.json();
    const a = data?.address || {};

    const city = String(a.city || a.town || a.village || a.municipality || a.hamlet || a.county || a.city_district || a.suburb || "").trim();
    const district = String(a.suburb || a.city_district || a.quarter || a.borough || a.neighbourhood || "").trim();
    const street = String(a.road || a.pedestrian || a.residential || a.living_street || a.footway || a.path || a.square || a.amenity || a.shop || a.neighbourhood || a.suburb || data?.name || "").trim();
    const house = String(a.house_number || "").trim();
    const streetFull = street ? (house ? `${street} ${house}` : street) : district || city || this._t("away");

    const result = { city, district, streetFull };
    this._geoCache[key] = result;
    this._saveLocalCache("ev_hero_geo_cache_v1", this._geoCache, 400);
    return result;
  }

  _isPlaceholderPlaceName(val) {
    const s = String(val || "").trim();
    if (!s) return true;
    const low = s.toLowerCase();
    if (["unterwegs", "away", "unknown", "unavailable", "not_home", "en route", "en camino"].includes(low)) return true;
    return (
      low.startsWith("fahrt (") ||
      low.startsWith("langstrecke (") ||
      low.startsWith("trip (") ||
      low.startsWith("trajet (") ||
      low.startsWith("viaje (")
    );
  }

  _applyTripLocationNames(trip) {
    if (!trip) return;
    const sLoc =
      trip._startLoc ||
      (Array.isArray(trip.track) && trip.track.length >= 2
        ? { lat: trip.track[0][0], lon: trip.track[0][1], state: "" }
        : null);
    const eLoc =
      trip._endLoc ||
      (Array.isArray(trip.track) && trip.track.length >= 2
        ? { lat: trip.track[trip.track.length - 1][0], lon: trip.track[trip.track.length - 1][1], state: "" }
        : null);

    if (!trip.nameManual && (sLoc || eLoc)) {
      const sGeo = sLoc?.lat != null && sLoc?.lon != null ? this._geoCache[this._geoKey(sLoc.lat, sLoc.lon)] : null;
      const eGeo = eLoc?.lat != null && eLoc?.lon != null ? this._geoCache[this._geoKey(eLoc.lat, eLoc.lon)] : null;
      const sReady = Boolean(sGeo && "district" in sGeo);
      const eReady = Boolean(eGeo && "district" in eGeo);

      const sCity = (sGeo?.city || "").trim();
      const eCity = (eGeo?.city || "").trim();
      const sameCity = Boolean(sReady && eReady && sCity && eCity && sCity.toLowerCase() === eCity.toLowerCase());

      const formatCityDistrict = (geo) => {
        const c = (geo?.city || "").trim();
        const d = (geo?.district || "").trim();
        if (c && d) {
          const cl = c.toLowerCase();
          const dl = d.toLowerCase();
          if (cl === dl) return c;
          if (cl && dl.includes(cl)) return d;
          return `${c}-${d}`;
        }
        return c || d || geo?.streetFull || "";
      };

      if (sReady && eReady) {
        trip.from = sameCity
          ? sGeo.streetFull || sGeo.district || sGeo.city || trip.from || ""
          : formatCityDistrict(sGeo) || trip.from || "";
        trip.to = sameCity
          ? eGeo.streetFull || eGeo.district || eGeo.city || trip.to || ""
          : formatCityDistrict(eGeo) || trip.to || "";
        trip.geoNamedV2 = true;
      }
    }

    if (Array.isArray(trip.legs)) {
      for (const lg of trip.legs) this._applyTripLocationNames(lg);
    }
  }

  async _resolveTripAddressesAsync() {
    if (this._geocodingActive) return;
    if (this._integrationEntry?.geo_refresh_running) return;

    const pending = [];
    const seen = new Set();

    const allTrips = [];
    for (const tr of [...this._integrationTrips, ...this._haTrips, ...this._jsonTrips]) {
      allTrips.push(tr);
      if (Array.isArray(tr.legs)) {
        for (const lg of tr.legs) allTrips.push(lg);
      }
    }
    for (const trip of allTrips) {
      const hasTrack = Array.isArray(trip.track) && trip.track.length >= 2;
      const needsResolve =
        !trip.nameManual &&
        (this._isPlaceholderPlaceName(trip.from) ||
          this._isPlaceholderPlaceName(trip.to) ||
          (hasTrack && !trip.geoNamedV2));
      if (!needsResolve) continue;
      const sLoc =
        trip._startLoc ||
        (hasTrack ? { lat: trip.track[0][0], lon: trip.track[0][1] } : null);
      const eLoc =
        trip._endLoc ||
        (hasTrack ? { lat: trip.track[trip.track.length - 1][0], lon: trip.track[trip.track.length - 1][1] } : null);

      for (const loc of [sLoc, eLoc]) {
        if (!loc || !Number.isFinite(loc.lat) || !Number.isFinite(loc.lon)) continue;
        const key = this._geoKey(loc.lat, loc.lon);
        const c = this._geoCache[key];
        if ((!c || !("district" in c)) && !seen.has(key)) {
          seen.add(key);
          pending.push({ lat: loc.lat, lon: loc.lon });
        }
      }
    }
    if (!pending.length) return;

    this._geocodingActive = true;
    try {
      for (let i = 0; i < pending.length; i++) {
        await this._fetchGeoAddress(pending[i].lat, pending[i].lon);
        for (const trip of allTrips) this._applyTripLocationNames(trip);
        this._rebuildMergedData();
        if (this._selectedTrip) {
          const selId = String(this._selectedTrip.id || this._selectedTrip.ts || "");
          const refreshed = this._trips.find((x) => String(x.id || x.ts || "") === selId);
          if (refreshed) this._selectedTrip = refreshed;
        }
        this._renderOpenSheets();
        if (i < pending.length - 1) {
          await new Promise((r) => setTimeout(r, 1100));
        }
      }
    } catch {} finally {
      this._geocodingActive = false;
    }
  }

  _haversineMeters(p1, p2) {
    if (!p1 || !p2) return 0;
    const R = 6371000;
    const toRad = (d) => (d * Math.PI) / 180;
    const dLat = toRad(p2[0] - p1[0]);
    const dLon = toRad(p2[1] - p1[1]);
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(toRad(p1[0])) * Math.cos(toRad(p2[0])) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  _downsampleWaypoints(track, maxPts = 22, minStepMeters = 120) {
    if (!Array.isArray(track) || track.length <= 2) return track || [];
    const cleaned = [track[0]];
    for (let i = 1; i < track.length - 1; i++) {
      if (this._haversineMeters(cleaned[cleaned.length - 1], track[i]) >= minStepMeters) {
        cleaned.push(track[i]);
      }
    }
    const last = track[track.length - 1];
    if (this._haversineMeters(cleaned[cleaned.length - 1], last) >= 20 || cleaned.length === 1) {
      cleaned.push(last);
    } else {
      cleaned[cleaned.length - 1] = last;
    }
    if (cleaned.length <= maxPts) return cleaned;
    const sampled = [cleaned[0]];
    const innerCount = maxPts - 2;
    for (let k = 1; k <= innerCount; k++) {
      const idx = Math.round((k / (innerCount + 1)) * (cleaned.length - 1));
      const pt = cleaned[idx];
      if (pt !== sampled[sampled.length - 1]) sampled.push(pt);
    }
    sampled.push(cleaned[cleaned.length - 1]);
    return sampled;
  }

  _getOsrmCacheKey(waypoints) {
    if (!Array.isArray(waypoints) || waypoints.length < 2) return "";
    const pts = this._downsampleWaypoints(waypoints, 22, 120);
    return pts.map(([la, lo]) => `${la.toFixed(4)},${lo.toFixed(4)}`).join(";");
  }

  _classifyOsrmStep(step) {
    const distM = Number(step?.distance) || 0;
    const durS = Number(step?.duration) || 0;
    const spdKmh = durS > 0 ? (distM / 1000) / (durS / 3600) : 0;
    const ref = String(step?.ref || "").trim();
    const intersections = Array.isArray(step?.intersections) ? step.intersections : [];
    let hasMotorwayClass = false;
    for (const inter of intersections) {
      if (Array.isArray(inter?.classes) && inter.classes.includes("motorway")) {
        hasMotorwayClass = true;
        break;
      }
    }
    const isMotorwayRef = /(?:^|[\s;,/])A\s*\d+/i.test(ref);
    const isHighwayRef = /(?:^|[\s;,/])[BLK]\s*\d+/i.test(ref);

    // Hybrid EV-physics + OSM road-class classification:
    // 1. Autobahn: motorway class / A-highway (except tiny low-speed access ramps) OR >= 96 km/h Kraftfahrstraße
    if ((hasMotorwayClass && (spdKmh >= 72 || distM >= 450)) || (isMotorwayRef && spdKmh >= 65) || (spdKmh >= 96 && distM >= 400)) {
      return "m";
    }
    // 2. Überland: steady-flow 55–95 km/h (Landstraßen, Bundesstraßen, & 60–80 km/h urban Schnellstraßen)
    if (spdKmh >= 55 || (isHighwayRef && spdKmh >= 48 && distM >= 450)) {
      return "r";
    }
    // 3. Innerorts: city/residential streets, Ortsaus-/-einfahrten, roundabouts, stop-and-go (< 55 km/h)
    return "u";
  }

  _smoothCompactRoadSegs(rawSegs) {
    if (!Array.isArray(rawSegs) || !rawSegs.length) return [];
    const mergeAdj = (arr) => {
      const out = [];
      for (const [cat, km] of arr) {
        if (!Number.isFinite(km) || km <= 0.005) continue;
        if (out.length && out[out.length - 1][0] === cat) {
          out[out.length - 1][1] += km;
        } else {
          out.push([cat, km]);
        }
      }
      return out;
    };

    let segs = mergeAdj(rawSegs);
    // Remove tiny interior glitches (< 250 m) sandwiched by the same road type,
    // while preserving genuine start/end Innerorts segments down to 120 m!
    for (let pass = 0; pass < 2; pass++) {
      if (segs.length < 3) break;
      const next = [];
      for (let i = 0; i < segs.length; i++) {
        const [cat, km] = segs[i];
        if (i > 0 && i < segs.length - 1 && km < 0.25 && segs[i - 1][0] === segs[i + 1][0]) {
          if (next.length) next[next.length - 1][1] += km;
          else next.push([segs[i + 1][0], km]);
        } else {
          next.push([cat, km]);
        }
      }
      segs = mergeAdj(next);
    }
    // Absorb ultra-tiny noise (< 80 m) at edges only if another segment exists
    if (segs.length >= 2 && segs[0][1] < 0.08) {
      segs[1][1] += segs[0][1];
      segs.shift();
    }
    if (segs.length >= 2 && segs[segs.length - 1][1] < 0.08) {
      segs[segs.length - 2][1] += segs[segs.length - 1][1];
      segs.pop();
    }
    return mergeAdj(segs).map(([c, k]) => [c, Math.round(k * 1000) / 1000]);
  }

  _extractOsrmRoadSegments(route) {
    const legs = Array.isArray(route?.legs) ? route.legs : [];
    const raw = [];
    for (const leg of legs) {
      const steps = Array.isArray(leg?.steps) ? leg.steps : [];
      for (const step of steps) {
        const distM = Number(step?.distance) || 0;
        if (distM < 1) continue;
        raw.push([this._classifyOsrmStep(step), distM / 1000]);
      }
    }
    return this._smoothCompactRoadSegs(raw);
  }

  _getCachedOsrmRoadSegments(trip) {
    if (!trip) return null;
    if (Array.isArray(trip._osrmRoadSegments) && trip._osrmRoadSegments.length) {
      return trip._osrmRoadSegments;
    }
    const rawTrack = Array.isArray(trip.track) ? trip.track : [];
    if (rawTrack.length < 2) return null;
    const cacheKey = this._getOsrmCacheKey(rawTrack);
    const cached = cacheKey ? this._routeCache[cacheKey] : null;
    if (cached && !Array.isArray(cached) && Array.isArray(cached.s) && cached.s.length) {
      trip._osrmRoadSegments = cached.s;
      return cached.s;
    }
    return null;
  }

  async _fetchOsrmRoute(waypoints) {
    if (!waypoints || waypoints.length < 2) return null;
    const pts = this._downsampleWaypoints(waypoints, 22, 120);
    const cacheKey = pts.map(([la, lo]) => `${la.toFixed(4)},${lo.toFixed(4)}`).join(";");
    const cached = this._routeCache[cacheKey];
    if (cached && !Array.isArray(cached) && Array.isArray(cached.c) && cached.c.length >= 2 && Array.isArray(cached.s)) {
      return { coords: cached.c, roadSegments: cached.s };
    }

    const coordStr = pts.map(([la, lo]) => `${lo.toFixed(5)},${la.toFixed(5)}`).join(";");
    const url = `https://router.project-osrm.org/route/v1/driving/${coordStr}?overview=full&geometries=geojson&steps=true&continue_straight=true`;
    const resp = await fetch(url);
    if (!resp.ok) return null;
    const data = await resp.json();
    const route = data?.routes?.[0];
    const coords = route?.geometry?.coordinates;
    if (!Array.isArray(coords) || coords.length < 2) return null;

    const latLngs = coords.map(([lo, la]) => [Math.round(la * 1e5) / 1e5, Math.round(lo * 1e5) / 1e5]);
    const roadSegments = this._extractOsrmRoadSegments(route);
    this._routeCache[cacheKey] = { c: latLngs, s: roadSegments };
    this._saveLocalCache("ev_hero_route_cache_v2", this._routeCache, 80);
    return { coords: latLngs, roadSegments };
  }
};
