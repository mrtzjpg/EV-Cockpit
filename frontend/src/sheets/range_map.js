import { CARTO_DARK_TILE_URL, CARTO_LIGHT_TILE_URL, KEYLESS_DEFAULT_TILE_URL } from "../constants.js";
import { fmtNum } from "../helpers/format.js";
import { loadLeaflet } from "../helpers/leaflet.js";
import { buildMiniMapGrid } from "../helpers/mini_map.js";

export const RangeMapSheetMixin = (Base) => class extends Base {

  _getMapTileSpec(isDark) {
    if (this._config.map_tile_url) {
      return {
        isCarto: false,
        url: this._config.map_tile_url,
        opts: { maxZoom: 19, crossOrigin: true, attribution: "&copy; Map data" },
      };
    }
    const cartoKey = String(
      this._config.carto_api_key || this._integrationEntry?.settings?.carto_api_key || ""
    ).trim();
    if (cartoKey) {
      const base = isDark ? CARTO_DARK_TILE_URL : CARTO_LIGHT_TILE_URL;
      return {
        isCarto: true,
        url: `${base}?key=${encodeURIComponent(cartoKey)}`,
        opts: {
          maxZoom: 20,
          subdomains: "abcd",
          crossOrigin: true,
          attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OSM</a> &copy; <a href="https://carto.com/attributions" target="_blank" rel="noopener">CARTO</a>',
        },
      };
    }
    return {
      isCarto: false,
      url: KEYLESS_DEFAULT_TILE_URL,
      opts: {
        maxZoom: 19,
        crossOrigin: true,
        attribution: 'Tiles &copy; <a href="https://www.esri.com/" target="_blank" rel="noopener">Esri</a>',
      },
    };
  }

  _destroyRangeMap() {
    if (this._batRangeMap) {
      try {
        this._batRangeMap.remove();
      } catch {}
      this._batRangeMap = null;
      this._batRangeTileLayer = null;
    }
  }

  _openExternalNavigation() {
    const locId = this._eff("location_entity");
    const locObj = this._getStateObj(locId);
    const lat = locObj?.attributes?.latitude;
    const lon = locObj?.attributes?.longitude;
    if (lat == null || lon == null) {
      this._openMoreInfo(locId);
      return;
    }
    const label = encodeURIComponent(this._resolveTitle());
    let provider = this._config.map_provider || "auto";
    if (provider === "auto") {
      const ua = navigator.userAgent || "";
      if (/Android/i.test(ua)) provider = "geo";
      else if (/iPhone|iPad|iPod/i.test(ua)) provider = "apple";
      else provider = "google";
    }
    if (provider === "geo") {
      window.location.href = `geo:${lat},${lon}?q=${lat},${lon}(${label})`;
    } else if (provider === "apple") {
      window.location.href = `maps://?daddr=${lat},${lon}&q=${label}`;
    } else {
      window.open(`https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`, "_blank", "noopener");
    }
  }

  _openMapTarget(lat, lon, addr, label) {
    let provider = this._config.map_provider || "auto";
    if (provider === "auto") {
      const ua = navigator.userAgent || "";
      if (/Android/i.test(ua)) provider = "geo";
      else if (/iPhone|iPad|iPod/i.test(ua)) provider = "apple";
      else provider = "google";
    }
    const encLabel = encodeURIComponent(String(label || addr || ""));
    const hasCoords = lat != null && lon != null && Number.isFinite(Number(lat)) && Number.isFinite(Number(lon));
    if (hasCoords) {
      const la = Number(lat);
      const lo = Number(lon);
      if (provider === "geo") {
        window.location.href = `geo:${la},${lo}?q=${la},${lo}(${encLabel})`;
      } else if (provider === "apple") {
        window.location.href = `maps://?daddr=${la},${lo}&q=${encLabel}`;
      } else {
        window.open(`https://www.google.com/maps/search/?api=1&query=${la},${lo}`, "_blank", "noopener");
      }
    } else if (addr) {
      const q = encodeURIComponent(String(addr));
      if (provider === "geo") {
        window.location.href = `geo:0,0?q=${q}`;
      } else if (provider === "apple") {
        window.location.href = `maps://?q=${q}`;
      } else {
        window.open(`https://www.google.com/maps/search/?api=1&query=${q}`, "_blank", "noopener");
      }
    }
  }

  _attachSheetSwipeDismiss(dlg) {
    if (!dlg || dlg._evSwipeBound) return;
    const box = dlg.querySelector(".sheet-box");
    if (!box) return;
    dlg._evSwipeBound = true;

    let tracking = false;
    let startX = 0;
    let startY = 0;
    let startT = 0;
    let lastDy = 0;
    let axisLocked = null;

    const isInteractiveChild = (target) =>
      Boolean(target && target.closest && target.closest("input, textarea, select, button.ev-slider, .leaflet-container, .trip-map-box, .range-map-box"));

    box.addEventListener(
      "touchstart",
      (e) => {
        if (!dlg.open || !e.touches || e.touches.length !== 1) return;
        const t = e.touches[0];
        const inHandle = Boolean(e.target?.closest?.(".sheet-handle, .sheet-header"));
        if (!inHandle && (box.scrollTop > 1 || isInteractiveChild(e.target))) return;
        tracking = true;
        axisLocked = null;
        startX = t.clientX;
        startY = t.clientY;
        startT = performance.now();
        lastDy = 0;
      },
      { passive: true }
    );

    box.addEventListener(
      "touchmove",
      (e) => {
        if (!tracking || !e.touches || e.touches.length !== 1) return;
        const t = e.touches[0];
        const dx = t.clientX - startX;
        const dy = t.clientY - startY;
        if (!axisLocked) {
          if (Math.abs(dy) < 8 && Math.abs(dx) < 8) return;
          if (dy > 8 && dy > Math.abs(dx) * 1.25) {
            axisLocked = "y";
          } else {
            tracking = false;
            return;
          }
        }
        if (dy <= 0) {
          lastDy = 0;
          box.style.transform = "";
          box.style.transition = "";
          return;
        }
        lastDy = dy;
        box.style.transition = "none";
        box.style.transform = `translateY(${Math.round(dy)}px)`;
        if (e.cancelable) e.preventDefault();
      },
      { passive: false }
    );

    const finishSwipe = () => {
      if (!tracking) return;
      tracking = false;
      const dt = Math.max(1, performance.now() - startT);
      const vy = lastDy / dt;
      const shouldClose = lastDy > 95 || (lastDy > 35 && vy > 0.65);
      if (shouldClose) {
        box.style.transition = "transform 160ms ease-out";
        box.style.transform = "translateY(100%)";
        setTimeout(() => {
          if (dlg.open) dlg.close();
          box.style.transition = "";
          box.style.transform = "";
        }, 150);
      } else {
        box.style.transition = "transform 180ms cubic-bezier(0.22, 1, 0.36, 1)";
        box.style.transform = "";
        setTimeout(() => {
          box.style.transition = "";
        }, 190);
      }
      lastDy = 0;
    };

    box.addEventListener("touchend", finishSwipe, { passive: true });
    box.addEventListener("touchcancel", finishSwipe, { passive: true });
    dlg.addEventListener("close", () => {
      tracking = false;
      lastDy = 0;
      box.style.transition = "";
      box.style.transform = "";
    });
  }

  _handleLocationClick() {
    this._openExternalNavigation();
  }

  _destPointJs(lat, lon, bearingDeg, distKm) {
    const R = 6371.0;
    const ang = Math.max(0, distKm) / R;
    const br = (bearingDeg * Math.PI) / 180;
    const p1 = (lat * Math.PI) / 180;
    const l1 = (lon * Math.PI) / 180;
    const sinP1 = Math.sin(p1), cosP1 = Math.cos(p1);
    const sinA = Math.sin(ang), cosA = Math.cos(ang);
    const p2 = Math.asin(Math.max(-1, Math.min(1, sinP1 * cosA + cosP1 * sinA * Math.cos(br))));
    const l2 = l1 + Math.atan2(Math.sin(br) * sinA * cosP1, cosA - sinP1 * Math.sin(p2));
    return [Math.round((p2 * 180) / Math.PI * 1e5) / 1e5, Math.round(((((l2 * 180) / Math.PI + 540) % 360) - 180) * 1e5) / 1e5];
  }

  _smoothClosedPolyJs(pts) {
    if (!Array.isArray(pts) || pts.length < 4) return pts || [];
    const n = pts.length;
    const out = [];
    for (let i = 0; i < n; i++) {
      const p0 = pts[i];
      const p1 = pts[(i + 1) % n];
      out.push([Math.round((0.75 * p0[0] + 0.25 * p1[0]) * 1e5) / 1e5, Math.round((0.75 * p0[1] + 0.25 * p1[1]) * 1e5) / 1e5]);
      out.push([Math.round((0.25 * p0[0] + 0.75 * p1[0]) * 1e5) / 1e5, Math.round((0.25 * p0[1] + 0.75 * p1[1]) * 1e5) / 1e5]);
    }
    if (out.length) out.push(out[0]);
    return out;
  }

  async _computeStandaloneOsrmRangeMap(lat, lon, soc, reserveSoc) {
    const cap = this._getCapacityKwh();
    const avgCons = Math.max(8, Math.min(45, this._computeStatsSummary().avgCons || 18));
    const usableSoc = Math.max(0, soc - reserveSoc);
    const usableKwh = Math.round(((usableSoc / 100) * cap) * 100) / 100;
    if (usableKwh < 0.5) {
      return {
        ok: true, low_soc: true, center: [lat, lon], soc, reserve_soc: reserveSoc, usable_kwh: usableKwh,
        provider: "osrm", one_way: [], round_trip: [], cons_kwh_100: Math.round(avgCons * 10) / 10,
        one_way_stats: { min_km: 0, avg_km: 0, max_km: 0 }, round_trip_stats: { min_km: 0, avg_km: 0, max_km: 0 },
        here_configured: false, here_usage: { ym: "", count: 0 }, here_monthly_limit: 2000, cached: false,
      };
    }

    const nRays = 20;
    const idealRoadKm = (usableKwh / avgCons) * 100;
    const probeAirKm = Math.max(4, Math.min(420, idealRoadKm * 0.62));
    const bearings = Array.from({ length: nRays }, (_, i) => i * (360 / nRays));
    const probes = bearings.map((b) => this._destPointJs(lat, lon, b, probeAirKm));
    const mids = bearings.map((b) => this._destPointJs(lat, lon, b, probeAirKm * 0.5));

    const coordStr = [[lat, lon], ...probes].map(([la, lo]) => `${lo.toFixed(5)},${la.toFixed(5)}`).join(";");
    const destIdx = Array.from({ length: nRays }, (_, i) => i + 1).join(";");
    const osrmUrl = `https://router.project-osrm.org/table/v1/driving/${coordStr}?sources=0&destinations=${destIdx}&annotations=distance,duration`;
    const elevPts = [[lat, lon], ...mids, ...probes];
    const elevUrl = `https://api.open-meteo.com/v1/elevation?latitude=${elevPts.map((p) => p[0].toFixed(4)).join(",")}&longitude=${elevPts.map((p) => p[1].toFixed(4)).join(",")}`;

    let dRow = [], tRow = [], elevs = [], elevApplied = false;
    await Promise.all([
      fetch(osrmUrl).then((r) => (r.ok ? r.json() : null)).then((d) => {
        dRow = d?.distances?.[0] || [];
        tRow = d?.durations?.[0] || [];
      }).catch(() => {}),
      fetch(elevUrl).then((r) => (r.ok ? r.json() : null)).then((d) => {
        if (Array.isArray(d?.elevation) && d.elevation.length === elevPts.length && Number.isFinite(d.elevation[0])) {
          elevs = d.elevation;
          elevApplied = true;
        }
      }).catch(() => {}),
    ]);

    const massKg = Number(this._integrationEntry?.settings?.vehicle_weight_kg) || 2100;
    const g = 9.81, etaUp = 0.88, etaDn = 0.70;
    const alt0 = elevApplied ? elevs[0] : null;
    const owRaw = [], rtRaw = [];

    for (let i = 0; i < nRays; i++) {
      const dM = Number(dRow[i]), tS = Number(tRow[i]);
      let roadKm, detour, avgSpd;
      if (Number.isFinite(dM) && Number.isFinite(tS) && dM > 500 && tS > 30) {
        roadKm = dM / 1000;
        detour = Math.max(1.04, Math.min(2.15, roadKm / Math.max(0.5, probeAirKm)));
        avgSpd = Math.max(25, Math.min(145, roadKm / (tS / 3600)));
      } else {
        detour = 1.28;
        avgSpd = 72;
        roadKm = probeAirKm * detour;
      }
      const spdRatio = this._speedConsFactor(avgSpd) / this._speedConsFactor(68);
      const rayConsFlat = avgCons * Math.max(0.84, Math.min(1.42, spdRatio));

      let eOut = 0, eBack = 0;
      if (alt0 !== null) {
        const aMid = elevs[1 + i], aEnd = elevs[1 + nRays + i];
        if (Number.isFinite(aMid) && Number.isFinite(aEnd)) {
          for (const da of [aMid - alt0, aEnd - aMid]) {
            eOut += da > 0 ? (massKg * g * da) / (3600000 * etaUp) : -((massKg * g * -da * etaDn) / 3600000);
          }
          for (const da of [aMid - aEnd, alt0 - aMid]) {
            eBack += da > 0 ? (massKg * g * da) / (3600000 * etaUp) : -((massKg * g * -da * etaDn) / 3600000);
          }
        }
      }
      const outKwhKm = Math.max(0.06, rayConsFlat / 100 + eOut / Math.max(1, roadKm));
      const rtKwhKm = Math.max(0.08, rayConsFlat / 100 + (eOut + eBack) / Math.max(2, 2 * roadKm));
      const owAir = Math.max(1, Math.min(650, (usableKwh / outKwhKm) / detour));
      const rtAir = Math.max(0.5, Math.min(owAir * 0.92, ((usableKwh * 0.5) / rtKwhKm) / detour));
      owRaw.push(this._destPointJs(lat, lon, bearings[i], owAir));
      rtRaw.push(this._destPointJs(lat, lon, bearings[i], rtAir));
    }

    const oneWay = this._smoothClosedPolyJs(owRaw);
    const roundTrip = this._smoothClosedPolyJs(rtRaw);
    const calcStats = (poly) => {
      const ds = poly.map((p) => this._haversineMeters([lat, lon], p) / 1000);
      const mn = Math.min(...ds);
      const av = ds.reduce((a, b) => a + b, 0) / ds.length;
      const mx = Math.max(...ds);
      return {
        min_km: Math.round(mn * 10) / 10,
        avg_km: Math.round(av * 10) / 10,
        max_km: Math.round(mx * 10) / 10,
        road_min_km: Math.round(mn * 1.24 * 10) / 10,
        road_avg_km: Math.round(av * 1.24 * 10) / 10,
        road_max_km: Math.round(mx * 1.24 * 10) / 10,
      };
    };
    return {
      ok: true, center: [lat, lon], soc, reserve_soc: reserveSoc, usable_kwh: usableKwh,
      provider: "osrm", fallback_reason: "", elevation_applied: elevApplied,
      one_way: oneWay, round_trip: roundTrip,
      one_way_stats: calcStats(oneWay), round_trip_stats: calcStats(roundTrip),
      cons_kwh_100: Math.round(avgCons * 10) / 10,
      here_configured: false, here_usage: { ym: "", count: 0 }, here_monthly_limit: 2000, cached: false,
    };
  }

  _syncRangeMapControlsUI() {
    const root = this.shadowRoot;
    if (!root) return;
    const liveSoc = Math.round(this._getLiveDisplaySoc(false) ?? this._getNumber(this._eff("soc_entity"), 50));
    const curLbl = this._t("range_map_soc_cur", { v: liveSoc });
    const fullLbl = this._t("range_map_soc_full");

    root.querySelectorAll("#sh-bat-rm-reserve-toggle .mini-pill").forEach((btn) => {
      btn.classList.toggle("active", Number(btn.dataset.reserve) === this._rangeReserveSoc);
    });
    root.querySelectorAll("#sh-bat-rm-soc-toggle .mini-pill").forEach((btn) => {
      const m = btn.dataset.socmode;
      btn.classList.toggle("active", m === this._rangeSocMode);
      btn.textContent = m === "full" ? fullLbl : curLbl;
    });
    if (typeof this._syncSlidePills === "function") {
      this._syncSlidePills(root.getElementById("popup-bat-range"));
    }
  }

  async _loadAndRenderRangeMap(force = false) {
    const root = this.shadowRoot;
    const mapEl = root?.getElementById("bat-range-map");
    if (!mapEl) return;

    const locId = this._eff("location_entity");
    const locObj = this._getStateObj(locId);
    const lat = parseFloat(locObj?.attributes?.latitude);
    const lon = parseFloat(locObj?.attributes?.longitude);

    this._syncRangeMapControlsUI();

    if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
      this._destroyRangeMap();
      mapEl.innerHTML = `<div class="map-placeholder">${this._t("range_map_no_gps")}</div>`;
      return;
    }

    if (this._rangeMapLoading) return;
    this._rangeMapLoading = true;
    const refBtn = root.getElementById("sh-bat-rm-refresh-btn");
    if (refBtn) refBtn.classList.add("is-spinning");

    if (!this._batRangeMap) {
      mapEl.innerHTML = `<div class="map-placeholder">${this._t("range_map_loading")}</div>`;
    }

    try {
      let data = null;
      if (this._integrationEntry && this._hass && typeof this._hass.callWS === "function") {
        try {
          data = await this._hass.callWS({
            type: "ev_cockpit/get_range_map",
            entry_id: this._integrationEntry.entry_id || this._config.entry_id || "",
            reserve_soc: this._rangeReserveSoc,
            soc_mode: this._rangeSocMode,
            force: Boolean(force),
          });
        } catch (err) {
          console.warn("[ev-hero-card] get_range_map ws failed, using standalone OSRM:", err);
        }
      }
      if (!data || !data.ok) {
        const liveSoc = this._getLiveDisplaySoc(false) ?? this._getNumber(this._eff("soc_entity"), 50);
        const effSoc = this._rangeSocMode === "full" ? 100 : liveSoc;
        data = await this._computeStandaloneOsrmRangeMap(lat, lon, effSoc, this._rangeReserveSoc);
        data.soc_mode = this._rangeSocMode;
      }

      this._rangeMapData = data;
      await this._renderRangeMapVisual(data);
    } catch (err) {
      console.warn("[ev-hero-card] _loadAndRenderRangeMap failed:", err);
      mapEl.innerHTML = `<div class="map-placeholder">${this._t("map_offline")}</div>`;
    } finally {
      this._rangeMapLoading = false;
      if (refBtn) refBtn.classList.remove("is-spinning");
    }
  }

  async _renderRangeMapVisual(data) {
    const root = this.shadowRoot;
    const prefix = "sh-bat-rm";
    const mapEl = root?.getElementById("bat-range-map");
    if (!mapEl || !data) return;

    const rtValEl = root.getElementById(`${prefix}-rt-km`);
    const rtSubEl = root.getElementById(`${prefix}-rt-sub`);
    const owValEl = root.getElementById(`${prefix}-ow-km`);
    const owSubEl = root.getElementById(`${prefix}-ow-sub`);
    const noteEl = root.getElementById(`${prefix}-provider-note`);
    const basisEl = root.getElementById(`${prefix}-basis-note`);

    // Prefer realistic driving road distance (road_avg_km) while showing air radius span below
    const rtAirMin = Number(data.round_trip_stats?.min_km) || 0;
    const rtAirAvg = Number(data.round_trip_stats?.avg_km) || 0;
    const rtAirMax = Number(data.round_trip_stats?.max_km) || 0;
    const owAirMin = Number(data.one_way_stats?.min_km) || 0;
    const owAirAvg = Number(data.one_way_stats?.avg_km) || 0;
    const owAirMax = Number(data.one_way_stats?.max_km) || 0;

    const rtRoadAvg = Number(data.round_trip_stats?.road_avg_km) || (rtAirAvg > 0 ? rtAirAvg * 1.24 : 0);
    const owRoadAvg = Number(data.one_way_stats?.road_avg_km) || (owAirAvg > 0 ? owAirAvg * 1.24 : 0);

    if (rtValEl) rtValEl.textContent = rtRoadAvg > 0 ? `~${this._fmtDist(rtRoadAvg, 0)}` : "–";
    if (rtSubEl) {
      rtSubEl.textContent = rtAirMax > rtAirMin + 1
        ? this._t("range_map_air_sub", { min: this._fmtDist(rtAirMin, 0), max: this._fmtDist(rtAirMax, 0) })
        : this._t("range_map_round_sub");
    }
    if (owValEl) owValEl.textContent = owRoadAvg > 0 ? `~${this._fmtDist(owRoadAvg, 0)}` : "–";
    if (owSubEl) {
      owSubEl.textContent = owAirMax > owAirMin + 1
        ? this._t("range_map_air_sub", { min: this._fmtDist(owAirMin, 0), max: this._fmtDist(owAirMax, 0) })
        : `${fmtNum(Number(data.usable_kwh) || 0, 1)} kWh`;
    }
    if (basisEl) {
      const consStr = `${this._fmtConsumptionVal(Number(data.cons_kwh_100) || 18)} ${this._consumptionUnitLabel()}`;
      const socTag = data.soc_mode === "full" ? "100 % · " : `${fmtNum(Number(data.soc) || 0, 0)} % · `;
      basisEl.textContent = `${socTag}${this._t("range_map_basis", {
        kwh: fmtNum(Number(data.usable_kwh) || 0, 1),
        cons: consStr,
      })}`;
    }
    if (noteEl) {
      const uCnt = Number(data.here_usage?.count) || 0;
      const uLim = Number(data.here_monthly_limit) || 2000;
      const cacheTag = data.cached ? this._t("range_map_cached_tag") : "";
      if (data.provider === "here") {
        noteEl.innerHTML = `${this._ico("mdi:lightning-bolt", "tone-accent")}${this._escXml(this._t("range_map_src_here", { u: uCnt, m: uLim }))}${this._escXml(cacheTag)}`;
      } else if (data.fallback_reason === "monthly_cap") {
        noteEl.innerHTML = `${this._ico("mdi:shield-check-outline", "tone-accent")}${this._escXml(this._t("range_map_cap_hit", { u: uCnt, m: uLim }))}${this._escXml(cacheTag)}`;
      } else if (data.fallback_reason && data.here_configured) {
        noteEl.innerHTML = `${this._ico("mdi:alert-outline", "tone-warn")}${this._escXml(this._t("range_map_fallback_err"))}${this._escXml(cacheTag)}`;
      } else {
        noteEl.innerHTML = `${this._ico("mdi:map-outline", "tone-muted")}${this._escXml(this._t(data.elevation_applied ? "range_map_src_osrm" : "range_map_src_osrm_flat"))}${this._escXml(cacheTag)}`;
      }
    }
    const rMainVis = root.getElementById("sh-bat-range-tile-main");
    if (rMainVis && rtValEl && owValEl) {
      rMainVis.innerHTML = `<span class="sheet-mini-val" style="font-size:14.5px;">⇄ ${rtValEl.textContent}</span><span class="sheet-mini-sub" style="font-weight:700;">· → ${owValEl.textContent}</span>`;
    }

    this._destroyRangeMap();
    if (!Array.isArray(data.center) || data.center.length < 2) {
      mapEl.innerHTML = `<div class="map-placeholder">${this._t("range_map_no_gps")}</div>`;
      return;
    }

    try {
      const L = await loadLeaflet();
      mapEl.innerHTML = "";
      const isDark = this._resolveIsDark();
      const accent = getComputedStyle(root.getElementById("ev-root")).getPropertyValue("--ev-accent").trim() || "#34E887";
      const center = [Number(data.center[0]), Number(data.center[1])];

      const map = L.map(mapEl, { zoomControl: false, attributionControl: true });
      if (map.attributionControl) map.attributionControl.setPrefix(false);
      this._batRangeMap = map;

      const tileSpec = this._getMapTileSpec(isDark);
      mapEl.classList.toggle("is-carto-tile", tileSpec.isCarto);
      this._batRangeTileLayer = L.tileLayer(tileSpec.url, tileSpec.opts).addTo(map);

      const layers = [];
      if (Array.isArray(data.one_way) && data.one_way.length >= 4) {
        const owLayer = L.polygon(data.one_way, {
          color: accent,
          weight: 2.2,
          opacity: isDark ? 0.78 : 0.85,
          dashArray: "6 5",
          fillColor: accent,
          fillOpacity: isDark ? 0.13 : 0.16,
          lineJoin: "round",
        }).addTo(map);
        layers.push(owLayer);
      }

      if (Array.isArray(data.round_trip) && data.round_trip.length >= 4) {
        const rtLayer = L.polygon(data.round_trip, {
          color: accent,
          weight: 2.8,
          opacity: 0.96,
          fillColor: accent,
          fillOpacity: isDark ? 0.28 : 0.30,
          lineJoin: "round",
        }).addTo(map);
        layers.push(rtLayer);
      }

      L.circleMarker(center, {
        radius: 10,
        stroke: false,
        fillColor: accent,
        fillOpacity: 0.30,
        interactive: false,
      }).addTo(map);
      L.circleMarker(center, {
        radius: 6,
        color: isDark ? "#0d1117" : "#ffffff",
        weight: 2.5,
        fillColor: accent,
        fillOpacity: 1,
      }).addTo(map);

      const isCurrentMap = () => this._batRangeMap === map;
      if (layers.length) {
        const grp = L.featureGroup(layers);
        map.fitBounds(grp.getBounds(), { padding: [18, 18], maxZoom: 14 });
        setTimeout(() => {
          if (isCurrentMap()) {
            map.invalidateSize();
            map.fitBounds(grp.getBounds(), { padding: [18, 18], maxZoom: 14 });
          }
        }, 180);
      } else {
        map.setView(center, 13);
        setTimeout(() => {
          if (isCurrentMap()) map.invalidateSize();
        }, 180);
        if (data.low_soc && noteEl) {
          noteEl.innerHTML = `${this._ico("mdi:alert-outline", "tone-warn")}${this._escXml(this._t("range_map_low_soc"))}`;
        }
      }
    } catch {
      mapEl.innerHTML = `<div class="map-placeholder">${this._t("map_offline")}</div>`;
    }
  }

  _resolveIsDark() {
    const mode = this._config.theme_style || "auto";
    if (mode === "dark" || mode === "comet") return true;
    if (mode === "light" || mode === "parkvolt") return false;
    if (mode === "system") return Boolean(this._mediaQuery?.matches);
    if (typeof this._hass?.themes?.darkMode === "boolean") return this._hass.themes.darkMode;
    return Boolean(this._mediaQuery?.matches);
  }

  _syncThemeClass() {
    const rootEl = this.shadowRoot?.getElementById("ev-root");
    if (!rootEl) return;
    const isDark = this._resolveIsDark();
    this.setAttribute("data-theme", isDark ? "dark" : "light");
    rootEl.classList.toggle("is-dark", isDark);
    const spec = this._getMapTileSpec(isDark);
    const tripMapEl = this.shadowRoot?.getElementById("td-map");
    if (tripMapEl) tripMapEl.classList.toggle("is-carto-tile", spec.isCarto);
    if (this._tripTileLayer && typeof this._tripTileLayer.setUrl === "function") {
      this._tripTileLayer.setUrl(spec.url);
    }
    const batRangeMapEl = this.shadowRoot?.getElementById("bat-range-map");
    if (batRangeMapEl) batRangeMapEl.classList.toggle("is-carto-tile", spec.isCarto);
    if (this._batRangeTileLayer && typeof this._batRangeTileLayer.setUrl === "function") {
      this._batRangeTileLayer.setUrl(spec.url);
    }
    if (this._lastLocCoords && Number.isFinite(this._lastLocCoords.lat) && Number.isFinite(this._lastLocCoords.lon)) {
      this._updateLocationMiniMap(this._lastLocCoords.lat, this._lastLocCoords.lon);
    }
  }

  _updateLocationMiniMap(lat, lon) {
    const root = this.shadowRoot;
    if (!root) return;
    const realWrap = root.getElementById("loc-real-map");
    const tilesEl = root.getElementById("loc-real-tiles");
    const fallbackSvg = root.getElementById("loc-map-bg");
    if (!realWrap || !tilesEl) return;

    const ok = Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180;
    if (!ok) {
      this._lastLocCoords = null;
      this._locMiniMapKey = "";
      realWrap.classList.add("hidden");
      if (fallbackSvg) fallbackSvg.classList.remove("hidden");
      return;
    }

    this._lastLocCoords = { lat, lon };
    const isDark = this._resolveIsDark();
    const tileSpec = this._getMapTileSpec(isDark);
    const key = `${tileSpec.url}|${isDark ? 1 : 0}|${lat.toFixed(4)}|${lon.toFixed(4)}`;
    if (this._locMiniMapKey === key && tilesEl.childElementCount === 9) {
      return;
    }
    this._locMiniMapKey = key;

    const retina = Boolean(typeof window !== "undefined" && (window.devicePixelRatio || 1) > 1.25);
    const grid = buildMiniMapGrid(lat, lon, tileSpec, { zoom: 15, retina });
    realWrap.classList.toggle("is-carto-tile", tileSpec.isCarto);
    tilesEl.style.transform = `translate(${-Math.round(grid.anchorX)}px, ${-Math.round(grid.anchorY)}px)`;

    const frag = document.createDocumentFragment();
    for (const t of grid.tiles) {
      const img = document.createElement("img");
      img.alt = "";
      img.loading = "eager";
      img.decoding = "async";
      img.referrerPolicy = "no-referrer";
      img.draggable = false;
      if (t.isCenter) {
        img.onload = () => {
          if (this._locMiniMapKey !== key) return;
          realWrap.classList.remove("hidden");
          if (fallbackSvg) fallbackSvg.classList.add("hidden");
        };
        img.onerror = () => {
          if (this._locMiniMapKey !== key) return;
          realWrap.classList.add("hidden");
          if (fallbackSvg) fallbackSvg.classList.remove("hidden");
        };
      }
      img.src = t.url;
      frag.appendChild(img);
    }
    tilesEl.innerHTML = "";
    tilesEl.appendChild(frag);
  }
};
