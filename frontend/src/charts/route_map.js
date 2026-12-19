import { loadLeaflet } from "../helpers/leaflet.js";

export const RouteMapMixin = (Base) => class extends Base {

  /* ===============================================================
     LEAFLET ROUTEN-KARTE (OPENSTREETMAP + OSRM / EXAKTER TRACK)
     =============================================================== */
  _destroyTripMap() {
    if (this._tripMap) {
      try {
        this._tripMap.remove();
      } catch {}
      this._tripMap = null;
    }
    this._tripTileLayer = null;
    this._tripScrubMarker = null;
    this._tripScrubHalo = null;
    this._syncMapMarker = null;
  }

  _syncTripScrub(ratio, source = "") {
    const r = Math.max(0, Math.min(1, Number(ratio) || 0));
    this._activeTripProfIdx = r;
    if (source !== "cons" && typeof this._syncConsMarker === "function") {
      this._syncConsMarker(r);
    }
    if (source !== "elev" && typeof this._syncElevMarker === "function") {
      this._syncElevMarker(r);
    }
    if (source !== "map" && typeof this._syncMapMarker === "function") {
      this._syncMapMarker(r);
    }
  }

  async _renderTripMap(trip) {
    const root = this.shadowRoot;
    const mapEl = root.getElementById("td-map");
    const noteEl = root.getElementById("td-route-note");
    if (!mapEl) return;

    this._destroyTripMap();
    const rawTrack = Array.isArray(trip?.track) ? trip.track : [];
    if (rawTrack.length < 2) {
      mapEl.innerHTML = `<div class="map-placeholder">${this._t("map_no_gps")}</div>`;
      noteEl.textContent = this._t("map_no_gps_hint");
      return;
    }

    mapEl.innerHTML = `<div class="map-placeholder">${this._t("map_loading")}</div>`;

    try {
      const L = await loadLeaflet();
      mapEl.innerHTML = "";

      const isDark = this._resolveIsDark();
      const accent = getComputedStyle(root.getElementById("ev-root")).getPropertyValue("--ev-accent").trim() || "#34E887";

      const map = L.map(mapEl, {
        zoomControl: false,
        attributionControl: true,
      });
      if (map.attributionControl) {
        map.attributionControl.setPrefix(false);
      }
      this._tripMap = map;

      const tileSpec = this._getMapTileSpec(isDark);
      mapEl.classList.toggle("is-carto-tile", tileSpec.isCarto);
      this._tripTileLayer = L.tileLayer(tileSpec.url, tileSpec.opts).addTo(map);

      let lineCoords = rawTrack;
      const bridgedOverlays = [];
      const stepDists = [];
      for (let i = 1; i < rawTrack.length; i++) {
        stepDists.push(this._haversineMeters(rawTrack[i - 1], rawTrack[i]));
      }
      const sortedDists = [...stepDists].sort((a, b) => a - b);
      const medianStep = sortedDists.length ? sortedDists[Math.floor(sortedDists.length / 2)] : Infinity;

      // Dichtes GPS-Tracking (Handy-GPS / externer Tracker): bei Sendelücken (> 1,5 km bzw. > 800 m bei dichtem Takt)
      // nur die jeweilige Lücke selektiv per OSRM schließen statt die komplette Route neu zu berechnen!
      const gapThreshM = medianStep < 220 ? Math.max(800, medianStep * 5) : 1500;
      const gapIndices = [];
      for (let i = 0; i < stepDists.length; i++) {
        if (stepDists[i] >= gapThreshM) gapIndices.push(i);
      }
      const isMapMatched = Boolean(trip?.mapMatched) && rawTrack.length >= 2;
      const isDenseTrack = rawTrack.length >= 10 && medianStep < 600 && gapIndices.length <= 8;
      const isExactTrack = isMapMatched || isDenseTrack;
      const usedWaypoints = !isExactTrack ? this._downsampleWaypoints(rawTrack, 22, 120) : [];

      if (!isExactTrack) {
        const wpCount = usedWaypoints.length;
        noteEl.textContent =
          wpCount > 2
            ? this._t("route_calc_wp", { n: wpCount })
            : this._t("route_calc_direct");
        try {
          const routed = await this._fetchOsrmRoute(usedWaypoints);
          if (routed && Array.isArray(routed.coords) && routed.coords.length >= 2) {
            lineCoords = routed.coords;
            if (Array.isArray(routed.roadSegments) && routed.roadSegments.length) {
              trip._osrmRoadSegments = routed.roadSegments;
              if (this._selectedTrip === trip) {
                this._renderTripRoadStrip(trip);
              }
            }
            noteEl.textContent =
              wpCount > 2
                ? this._t("route_osrm_wp", { n: wpCount })
                : this._t("route_osrm_direct");
          } else {
            noteEl.textContent = this._t("route_direct_fallback");
          }
        } catch {
          noteEl.textContent = this._t("route_direct_fallback");
        }
      } else {
        let frontBridgedCount = 0;
        if (!isMapMatched && gapIndices.length > 0) {
          const gapSet = new Set(gapIndices);
          const stitched = [rawTrack[0]];
          for (let i = 0; i < rawTrack.length - 1; i++) {
            const a = rawTrack[i];
            const b = rawTrack[i + 1];
            if (gapSet.has(i)) {
              try {
                const segRouted = await this._fetchOsrmRoute([a, b]);
                if (segRouted && Array.isArray(segRouted.coords) && segRouted.coords.length >= 2) {
                  for (let k = 1; k < segRouted.coords.length - 1; k++) {
                    stitched.push(segRouted.coords[k]);
                  }
                  bridgedOverlays.push([a, ...segRouted.coords.slice(1, -1), b]);
                  frontBridgedCount += 1;
                }
              } catch {}
            }
            stitched.push(b);
          }
          lineCoords = stitched;
        }
        const totalBridged = Math.max(frontBridgedCount, Number(trip?.bridgedGaps) || 0);
        const srcBadge = trip?.gpsSource === "phone_hybrid" ? `${this._ico("mdi:cellphone", "tone-muted")}${this._escXml(this._t("phone_gps_short"))} · ` : "";
        if (isMapMatched) {
          noteEl.innerHTML = `${srcBadge}${this._escXml(this._t("route_map_matched", { n: rawTrack.length }))}`;
        } else {
          noteEl.innerHTML =
            totalBridged > 0
              ? `${srcBadge}${this._escXml(this._t("route_exact_gps_bridged", { n: rawTrack.length, g: totalBridged }))}`
              : `${srcBadge}${this._escXml(this._t("route_exact_gps", { n: rawTrack.length }))}`;
        }
      }
      // Enrich elevation profile & persist OSRM roadSegments to backend so efficiency scores use real road classes
      if (this._selectedTrip === trip) {
        const osrmSegsToSync = Array.isArray(trip._osrmRoadSegments) && trip._osrmRoadSegments.length ? trip._osrmRoadSegments : null;
        this._ensureTripElevationLoaded(trip, lineCoords, osrmSegsToSync);
      }

      const poly = L.polyline(lineCoords, {
        color: accent,
        weight: 4.5,
        opacity: 0.95,
        lineJoin: "round",
        lineCap: "round",
      }).addTo(map);

      for (const ovCoords of bridgedOverlays) {
        L.polyline(ovCoords, {
          color: isDark ? "#ffffff" : "#151920",
          weight: 2.2,
          opacity: 0.72,
          dashArray: "5 7",
          lineJoin: "round",
          lineCap: "round",
        }).addTo(map);
      }

      if (!isExactTrack && usedWaypoints.length > 2) {
        for (let i = 1; i < usedWaypoints.length - 1; i++) {
          L.circleMarker(usedWaypoints[i], {
            radius: 3.5,
            color: isDark ? "#111316" : "#ffffff",
            weight: 1.5,
            fillColor: accent,
            fillOpacity: 0.9,
          }).addTo(map);
        }
      }

      if (Array.isArray(trip?.stops)) {
        for (const st of trip.stops) {
          if (Number.isFinite(Number(st.lat)) && Number.isFinite(Number(st.lon))) {
            const isChg = st.type === "charge";
            L.circleMarker([Number(st.lat), Number(st.lon)], {
              radius: isChg ? 6.5 : 5,
              color: isDark ? "#111316" : "#ffffff",
              weight: 2,
              fillColor: isChg ? "#f59e0b" : "#3b82f6",
              fillOpacity: 1,
            }).addTo(map);
          }
        }
      }

      const startPt = lineCoords[0];
      const endPt = lineCoords[lineCoords.length - 1];

      L.circleMarker(startPt, {
        radius: 6,
        color: isDark ? "#ffffff" : "#151920",
        weight: 2.5,
        fillColor: isDark ? "#111316" : "#ffffff",
        fillOpacity: 1,
      }).addTo(map);

      L.circleMarker(endPt, {
        radius: 7,
        color: isDark ? "#111316" : "#ffffff",
        weight: 2.5,
        fillColor: accent,
        fillOpacity: 1,
      }).addTo(map);

      // Precompute cumulative distance along the rendered route for real-time 3-way scrub sync
      const cumDistM = [0];
      for (let i = 1; i < lineCoords.length; i++) {
        cumDistM.push(cumDistM[i - 1] + this._haversineMeters(lineCoords[i - 1], lineCoords[i]));
      }
      const totalLineM = cumDistM[cumDistM.length - 1] || 0;

      const interpRouteLatLng = (ratio) => {
        const r = Math.max(0, Math.min(1, Number(ratio) || 0));
        if (totalLineM <= 1 || lineCoords.length < 2) return lineCoords[0];
        const targetM = r * totalLineM;
        let lo = 0;
        let hi = cumDistM.length - 1;
        while (lo < hi - 1) {
          const mid = (lo + hi) >> 1;
          if (cumDistM[mid] <= targetM) lo = mid;
          else hi = mid;
        }
        const segLen = cumDistM[lo + 1] - cumDistM[lo];
        const f = segLen > 0.001 ? Math.max(0, Math.min(1, (targetM - cumDistM[lo]) / segLen)) : 0;
        const a = lineCoords[lo];
        const b = lineCoords[lo + 1];
        return [a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])];
      };

      const updateMapScrubMarker = (ratio) => {
        if (this._tripMap !== map) return;
        const ll = interpRouteLatLng(ratio);
        if (!ll) return;
        if (!this._tripScrubHalo) {
          this._tripScrubHalo = L.circleMarker(ll, {
            radius: 12,
            stroke: false,
            fillColor: "#0ea5e9",
            fillOpacity: 0.30,
            interactive: false,
          }).addTo(map);
        } else {
          this._tripScrubHalo.setLatLng(ll);
        }
        if (!this._tripScrubMarker) {
          this._tripScrubMarker = L.circleMarker(ll, {
            radius: 6.5,
            color: "#ffffff",
            weight: 2.5,
            fillColor: "#0ea5e9",
            fillOpacity: 1,
            interactive: false,
          }).addTo(map);
        } else {
          this._tripScrubMarker.setLatLng(ll);
        }
        this._tripScrubHalo.bringToFront();
        this._tripScrubMarker.bringToFront();
      };

      this._syncMapMarker = updateMapScrubMarker;

      // Allow tapping directly on the route line to move the synced marker across map + both charts
      const snapClickToRatio = (latlng) => {
        if (!latlng || totalLineM <= 1 || lineCoords.length < 2) return null;
        const cLat = latlng.lat;
        const cLon = latlng.lng;
        const cosLat = Math.cos((cLat * Math.PI) / 180);
        let bestDistSq = Infinity;
        let bestAlongM = 0;
        for (let i = 0; i < lineCoords.length - 1; i++) {
          const a = lineCoords[i];
          const b = lineCoords[i + 1];
          const ax = a[1] * cosLat;
          const ay = a[0];
          const bx = b[1] * cosLat;
          const by = b[0];
          const px = cLon * cosLat;
          const py = cLat;
          const dx = bx - ax;
          const dy = by - ay;
          const lenSq = dx * dx + dy * dy;
          const t = lenSq > 1e-12 ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / lenSq)) : 0;
          const projX = ax + t * dx;
          const projY = ay + t * dy;
          const dSq = (px - projX) * (px - projX) + (py - projY) * (py - projY);
          if (dSq < bestDistSq) {
            bestDistSq = dSq;
            bestAlongM = cumDistM[i] + t * (cumDistM[i + 1] - cumDistM[i]);
          }
        }
        return Math.max(0, Math.min(1, bestAlongM / totalLineM));
      };

      poly.on("click", (e) => {
        const r = snapClickToRatio(e?.latlng);
        if (r !== null) this._syncTripScrub(r, "");
      });

      if (typeof this._activeTripProfIdx === "number" && this._activeTripProfIdx >= 0 && this._activeTripProfIdx <= 1) {
        updateMapScrubMarker(this._activeTripProfIdx);
      }

      map.fitBounds(poly.getBounds(), { padding: [26, 26], maxZoom: 15 });
      setTimeout(() => {
        if (this._tripMap === map) {
          map.invalidateSize();
          map.fitBounds(poly.getBounds(), { padding: [26, 26], maxZoom: 15 });
        }
      }, 160);
    } catch {
      mapEl.innerHTML = `<div class="map-placeholder">${this._t("map_offline")}</div>`;
      noteEl.textContent = "";
    }
  }

  _openTripInMaps() {
    const track = this._selectedTrip?.track;
    if (!Array.isArray(track) || track.length < 2) return;
    const [sLat, sLon] = track[0];
    const [eLat, eLon] = track[track.length - 1];
    let provider = this._config.map_provider || "auto";
    if (provider === "auto") {
      const ua = navigator.userAgent || "";
      if (/iPhone|iPad|iPod/i.test(ua)) provider = "apple";
      else provider = "google";
    }

    if (provider === "apple") {
      window.location.href = `maps://?saddr=${sLat},${sLon}&daddr=${eLat},${eLon}&dirflg=d`;
    } else if (provider === "geo") {
      window.location.href = `geo:${eLat},${eLon}?q=${eLat},${eLon}`;
    } else {
      window.open(
        `https://www.google.com/maps/dir/?api=1&origin=${sLat},${sLon}&destination=${eLat},${eLon}&travelmode=driving`,
        "_blank",
        "noopener"
      );
    }
  }
};
