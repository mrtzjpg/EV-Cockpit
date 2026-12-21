import { EDITOR_SENSOR_KEYS, EvHeroCardRef } from "../constants.js";
import { discoverDeviceEntities } from "../helpers/discovery.js";
import { escHtml } from "../helpers/format.js";
import { TILE_DEFS, TILE_DEF_MAP, VALID_TILE_SIZES, computeGridPlacement, getDefaultTiles, normalizeTilesConfig } from "../helpers/tiles.js";
import { tr } from "../i18n/index.js";
import { resolveLangCode } from "../locale.js";

export const EditorCoreMixin = (Base) => class extends Base {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._activeTab = "layout"; // layout | settings
    this._dragIdx = null;
    this._highlightId = "";
    this._built = false;
    this._entries = [];
    this._entriesLoaded = false;
    this._discovered = {};
    this._discoveredKey = "";
    this._rescanBusy = false;
    this._rescanNote = "";
    this._rescanNoteOk = true;
    this._sensorsListOpen = false;
    this._guideOpen = false;
    if (typeof this._initThemeEditorState === "function") this._initThemeEditorState();
  }

  connectedCallback() {
    if (this._onThemesChangedEd) {
      window.addEventListener("ev-cockpit-themes-changed", this._onThemesChangedEd);
    }
  }

  disconnectedCallback() {
    if (this._onThemesChangedEd) {
      window.removeEventListener("ev-cockpit-themes-changed", this._onThemesChangedEd);
    }
  }

  setConfig(config) {
    this._config = {
      ...EvHeroCardRef.getStubConfig(),
      ...(config || {}),
    };
    if (!this._built) this._buildEditor();
    this._syncLayoutControls();
    this._syncForm();
  }

  _lang() {
    return resolveLangCode(this._config, this._hass, this._getMatchedEntry());
  }

  _t(key, vars = null) {
    return tr(this._lang(), key, vars);
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._built) this._buildEditor();
    this._syncLayoutControls();
    this._syncForm();
    if (!this._entriesLoaded && typeof hass?.callWS === "function") {
      this._entriesLoaded = true;
      this._loadEntries();
    }
  }

  async _loadEntries() {
    if (!this._hass || typeof this._hass.callWS !== "function") return;
    try {
      const res = await this._hass.callWS({ type: "ev_cockpit/list_entries" });
      this._entries = Array.isArray(res?.entries) ? res.entries : [];
    } catch {
      this._entries = [];
    }
    this._syncLayoutControls();
    this._syncForm();
  }

  _getMatchedEntry() {
    if (!this._entries.length) return null;
    if (this._config.entry_id) {
      return this._entries.find((e) => e.entry_id === this._config.entry_id) || null;
    }
    if (this._config.device_id) {
      return (
        this._entries.find(
          (e) =>
            e.vehicle_device_id === this._config.device_id ||
            e.cockpit_device_id === this._config.device_id
        ) || null
      );
    }
    if (this._entries.length === 1 && !this._config.soc_entity && !this._config.odometer_entity) {
      return this._entries[0];
    }
    return null;
  }

  _refreshEditorDiscovery(force = false) {
    const entry = this._getMatchedEntry();
    const deviceId = this._config.device_id || entry?.vehicle_device_id || "";
    if (!deviceId || !this._hass?.entities) {
      this._discovered = {};
      this._discoveredKey = "";
      return this._discovered;
    }
    const cacheKey = `${deviceId}:${Object.keys(this._hass.entities).length}`;
    if (!force && this._discoveredKey === cacheKey) return this._discovered;
    this._discoveredKey = cacheKey;
    this._discovered = discoverDeviceEntities(this._hass, deviceId);
    return this._discovered;
  }

  _getResolvedSensors(forceDiscovery = false) {
    const entry = this._getMatchedEntry();
    const intSensors = entry?.sensors || {};
    const intHelpers = entry?.helper_entities || {};
    const autoDisc = this._refreshEditorDiscovery(forceDiscovery);
    const map = {};

    for (const key of EDITOR_SENSOR_KEYS) {
      const manualVal = String(this._config?.[key] || "").trim();
      let autoEntityId = "";
      let autoSource = "none";

      if (entry) {
        if (intSensors[key]) {
          autoEntityId = String(intSensors[key]);
          autoSource = "integration";
        } else if (intHelpers[key]) {
          autoEntityId = String(intHelpers[key]);
          autoSource = "helper";
        }
      } else if (autoDisc[key]) {
        autoEntityId = String(autoDisc[key]);
        autoSource = "auto";
      }

      if (manualVal && manualVal !== autoEntityId) {
        map[key] = { entity_id: manualVal, auto_entity_id: autoEntityId, source: "manual" };
      } else if (autoEntityId) {
        map[key] = { entity_id: autoEntityId, auto_entity_id: autoEntityId, source: autoSource };
      } else {
        map[key] = { entity_id: "", auto_entity_id: "", source: "none" };
      }
    }
    return map;
  }

  async _rescanSensors() {
    if (this._rescanBusy) return;
    const entry = this._getMatchedEntry();
    const hasDevice = Boolean(this._config.device_id);
    if (!entry && !hasDevice) return;

    this._rescanBusy = true;
    this._rescanNote = "";
    this._syncLayoutControls();
    this._syncForm();

    try {
      if (entry && typeof this._hass?.callWS === "function") {
        const res = await this._hass.callWS({
          type: "ev_cockpit/rescan_sensors",
          entry_id: entry.entry_id,
        });
        if (res?.entry) {
          const idx = this._entries.findIndex((e) => e.entry_id === res.entry.entry_id);
          if (idx >= 0) this._entries[idx] = res.entry;
          else this._entries.push(res.entry);
        }
        const addedTotal = (res?.added?.length || 0) + (res?.updated?.length || 0);
        const foundTotal = Number(res?.detected_count ?? res?.total_active ?? 0);
        this._rescanNoteOk = true;
        this._rescanNote =
          addedTotal > 0
            ? this._t("ed_rescan_added", { found: foundTotal, n: addedTotal })
            : this._t("ed_rescan_ok", { found: foundTotal });

        // If sensors changed, HA reloads the entry & helper entities -> refresh list after reload settles
        if (res?.changed) {
          setTimeout(() => this._loadEntries(), 1600);
        }
      } else if (hasDevice) {
        const found = this._refreshEditorDiscovery(true);
        const foundCount = Object.values(found).filter(Boolean).length;
        this._rescanNoteOk = true;
        this._rescanNote = this._t("ed_rescan_standalone", { found: foundCount });
        // Re-emit config so the live card preview also refreshes its discovery cache
        this._emitConfig({ ...this._config });
      }
    } catch (err) {
      console.warn("[ev-hero-card-editor] rescan_sensors failed:", err);
      this._rescanNoteOk = false;
      this._rescanNote = this._t("ed_rescan_err");
    } finally {
      this._rescanBusy = false;
      this._syncLayoutControls();
      this._syncForm();
    }
  }

  _openIntegrationConfig() {
    const path = "/config/integrations/integration/ev_cockpit";
    try {
      window.history.pushState(null, "", path);
      window.dispatchEvent(new CustomEvent("location-changed", { bubbles: true, composed: true }));
    } catch {
      window.location.href = path;
    }
  }

  _getEditorTileCaps() {
    const c = this._config;
    const entry = this._getMatchedEntry();
    if (entry?.capabilities) {
      const ic = entry.capabilities;
      return {
        hero: true,
        battery: Boolean(ic.battery || c.soc_entity),
        consumption: Boolean(ic.consumption || c.consumption_entity || c.cost_per_100km_entity || (c.odometer_entity && c.soc_entity)),
        trips: Boolean(ic.trips || c.odometer_entity || c.trips_json_url),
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
          c.charge_pause_entity ||
          c.charge_reduced_entity ||
          c.charge_limit_entity ||
          c.charges_json_url
        ),
        location: Boolean(ic.location || c.location_entity),
      };
    }
    if (c.device_id) {
      const d = this._refreshEditorDiscovery(false);
      const has = (k) => Boolean(c[k] || d[k]);
      return {
        hero: true,
        battery: has("soc_entity"),
        consumption: Boolean((has("odometer_entity") && has("soc_entity")) || c.consumption_entity || c.cost_per_100km_entity),
        trips: Boolean(has("odometer_entity") || c.trips_json_url),
        climate: Boolean(
          has("climate_entity") ||
          has("climate_temp_entity") ||
          has("defrost_front_entity") ||
          has("defrost_rear_entity") ||
          has("seat_left_entity") ||
          has("seat_right_entity") ||
          c.camp_mode_entity
        ),
        charge: Boolean(
          has("charging_entity") ||
          has("power_entity") ||
          has("plug_entity") ||
          has("charge_switch_entity") ||
          has("charge_pause_entity") ||
          has("charge_reduced_entity") ||
          has("charge_limit_entity") ||
          c.charges_json_url ||
          has("soc_entity")
        ),
        location: has("location_entity"),
      };
    }
    if (!c.device_id && (c.soc_entity || c.odometer_entity || c.climate_entity || c.charging_entity || c.location_entity)) {
      return {
        hero: true,
        battery: Boolean(c.soc_entity),
        consumption: Boolean((c.odometer_entity && c.soc_entity) || c.consumption_entity || c.cost_per_100km_entity),
        trips: Boolean(c.odometer_entity || c.trips_json_url),
        climate: Boolean(c.climate_entity || c.climate_temp_entity || c.defrost_front_entity || c.defrost_rear_entity || c.seat_left_entity || c.seat_right_entity || c.camp_mode_entity),
        charge: Boolean(c.charging_entity || c.power_entity || c.plug_entity || c.charge_switch_entity || c.charge_pause_entity || c.charge_reduced_entity || c.charge_limit_entity || c.charges_json_url || c.soc_entity),
        location: Boolean(c.location_entity),
      };
    }
    return { hero: true, battery: true, consumption: true, trips: true, climate: true, charge: true, location: true };
  }

  _emitConfig(nextConfig) {
    this._config = nextConfig;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config: nextConfig },
        bubbles: true,
        composed: true,
      })
    );
  }

  _updateTiles(nextTiles) {
    const climateTile = nextTiles.find((t) => t.id === "climate");
    const chargeTile = nextTiles.find((t) => t.id === "charge");
    const locTile = nextTiles.find((t) => t.id === "location");
    const next = {
      ...this._config,
      tiles: nextTiles.map((t) => ({ id: t.id, size: t.size, visible: t.visible })),
      show_actions: Boolean(climateTile?.visible || chargeTile?.visible),
      show_location: Boolean(locTile?.visible),
    };
    this._emitConfig(next);
    this._syncLayoutControls();
    this._syncForm();
  }

  _moveTile(fromIdx, toIdx) {
    const tiles = normalizeTilesConfig(this._config);
    if (fromIdx === toIdx || fromIdx < 0 || toIdx < 0 || fromIdx >= tiles.length || toIdx >= tiles.length) return;
    const [moved] = tiles.splice(fromIdx, 1);
    tiles.splice(toIdx, 0, moved);
    this._highlightId = moved.id;
    this._updateTiles(tiles);
  }

  _setTileSize(idx, size) {
    const tiles = normalizeTilesConfig(this._config);
    if (!tiles[idx] || !VALID_TILE_SIZES.has(size)) return;
    tiles[idx] = { ...tiles[idx], size };
    this._highlightId = tiles[idx].id;
    this._updateTiles(tiles);
  }

  _toggleTileVisible(idx) {
    const tiles = normalizeTilesConfig(this._config);
    if (!tiles[idx]) return;
    tiles[idx] = { ...tiles[idx], visible: !tiles[idx].visible };
    this._highlightId = tiles[idx].id;
    this._updateTiles(tiles);
  }

  _resetTiles() {
    const next = {
      ...this._config,
      layout: "auto",
      car_position: "left",
      show_actions: true,
      show_location: true,
      tiles: getDefaultTiles({ show_actions: true, show_location: true }),
    };
    this._highlightId = "";
    this._emitConfig(next);
    this._syncLayoutControls();
    this._syncForm();
  }

  _renderSettingsExtras(resolved, schemaCfg) {
    const root = this.shadowRoot;
    if (!root) return;

    // 1. Active Sensors Summary Card
    const sCard = root.getElementById("ed-sensors-card");
    const sTitle = root.getElementById("ed-sensors-title");
    const sSub = root.getElementById("ed-sensors-sub");
    const sToggle = root.getElementById("ed-sensors-toggle");
    const sList = root.getElementById("ed-sensors-list");
    const sRescanBtn = root.getElementById("ed-rescan-btn-settings");
    const sRescanNote = root.getElementById("ed-rescan-note-settings");

    const activeEntries = [];
    const missingEntries = [];
    for (const key of EDITOR_SENSOR_KEYS) {
      const info = resolved[key];
      const lbl = schemaCfg.computeLabel({ name: key });
      if (info?.entity_id) {
        activeEntries.push({ key, lbl, ...info });
      } else {
        missingEntries.push({ key, lbl });
      }
    }

    if (sTitle) {
      sTitle.textContent = this._t("ed_sensors_card_title", {
        active: activeEntries.length,
        total: EDITOR_SENSOR_KEYS.length,
      });
    }
    if (sSub) sSub.textContent = this._t("ed_sensors_card_sub");
    if (sToggle) {
      sToggle.textContent = this._sensorsListOpen ? this._t("ed_hide_list") : this._t("ed_show_list");
    }

    const canRescan = Boolean(this._getMatchedEntry() || this._config.device_id);
    if (sRescanBtn) {
      sRescanBtn.classList.toggle("hidden", !canRescan);
      sRescanBtn.disabled = this._rescanBusy;
      sRescanBtn.innerHTML = `<ha-icon icon="${this._rescanBusy ? "mdi:loading" : "mdi:radar"}" class="${this._rescanBusy ? "ed-spin" : ""}"></ha-icon><span>${this._rescanBusy ? this._t("ed_rescanning") : this._t("ed_rescan")}</span>`;
    }
    if (sRescanNote) {
      sRescanNote.textContent = this._rescanNote || "";
      sRescanNote.classList.toggle("hidden", !this._rescanNote);
      sRescanNote.classList.toggle("is-err", !this._rescanNoteOk);
    }

    if (sList) {
      sList.classList.toggle("hidden", !this._sensorsListOpen);
      if (this._sensorsListOpen) {
        const srcLabel = (src) => {
          if (src === "manual") return this._t("ed_src_manual");
          if (src === "integration") return this._t("ed_src_integration");
          if (src === "helper") return this._t("ed_src_helper");
          if (src === "auto") return this._t("ed_src_auto");
          return this._t("ed_src_none");
        };
        const activeHtml = activeEntries
          .map(
            (item) => `
              <div class="ed-sensor-row">
                <div class="ed-sensor-main">
                  <span class="ed-sensor-lbl">${escHtml(item.lbl)}</span>
                  <code class="ed-sensor-eid">${escHtml(item.entity_id)}</code>
                </div>
                <span class="ed-src-badge is-${escHtml(item.source)}">${escHtml(srcLabel(item.source))}</span>
              </div>`
          )
          .join("");
        const missingHtml = missingEntries.length
          ? `<div class="ed-sensor-missing-wrap">
               <div class="ed-kicker" style="margin:6px 0 4px;">${escHtml(this._t("ed_missing_sensors_lbl"))} (${missingEntries.length})</div>
               <div class="ed-sensor-missing-chips">${missingEntries.map((m) => `<span class="ed-miss-chip">${escHtml(m.lbl)}</span>`).join("")}</div>
             </div>`
          : "";
        sList.innerHTML = activeHtml + missingHtml;
      }
    }
    if (sCard) sCard.classList.remove("hidden");

    // 2. Setup, API Keys & Tokens Guide Card
    const gTitle = root.getElementById("ed-guide-title");
    const gSub = root.getElementById("ed-guide-sub");
    const gToggle = root.getElementById("ed-guide-toggle");
    const gBody = root.getElementById("ed-guide-body");
    const gOpenBtn = root.getElementById("ed-open-int-btn");
    if (gTitle) gTitle.textContent = this._t("ed_guide_title");
    if (gSub) gSub.textContent = this._t("ed_guide_sub");
    if (gToggle) gToggle.textContent = this._guideOpen ? this._t("ed_hide_list") : this._t("ed_show_list");
    if (gBody) {
      gBody.classList.toggle("hidden", !this._guideOpen);
      if (this._guideOpen) {
        gBody.innerHTML = this._t("ed_guide_body_html");
      }
    }
    if (gOpenBtn) {
      gOpenBtn.innerHTML = `<ha-icon icon="mdi:cog-outline"></ha-icon><span>${this._t("ed_open_integration")}</span>`;
    }
    if (typeof this._renderThemeCard === "function") this._renderThemeCard();
  }

  _syncForm() {
    const form = this.shadowRoot?.getElementById("ed-ha-form");
    if (!form) return;
    if (!customElements.get("ha-form") && !this._waitingHaForm) {
      this._waitingHaForm = true;
      customElements.whenDefined("ha-form").then(() => {
        this._waitingHaForm = false;
        this._syncForm();
      });
    }
    const resolved = this._getResolvedSensors(false);
    const schemaCfg = EvHeroCardRef.getFormSchema(this._lang(), resolved);

    // Display auto-detected / integration / helper sensors directly inside the entity fields
    // without writing them as manual overrides unless the user actively changes a field.
    const displayData = { ...this._config };
    for (const key of EDITOR_SENSOR_KEYS) {
      if (!displayData[key] && resolved[key]?.entity_id) {
        displayData[key] = resolved[key].entity_id;
      }
    }

    if (this._hass) form.hass = this._hass;
    form.schema = schemaCfg.schema;
    form.computeLabel = schemaCfg.computeLabel;
    form.computeHelper = schemaCfg.computeHelper;
    form.data = displayData;

    this._renderSettingsExtras(resolved, schemaCfg);
  }

  _syncLayoutControls() {
    if (!this._built) return;
    const root = this.shadowRoot;
    const tiles = normalizeTilesConfig(this._config);
    const layoutMode = this._config.layout || "auto";
    const carPos = this._config.car_position || "left";

    root.querySelectorAll("#ed-tabs .ed-tab").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === this._activeTab);
    });
    root.getElementById("ed-pane-layout").classList.toggle("hidden", this._activeTab !== "layout");
    root.getElementById("ed-pane-settings").classList.toggle("hidden", this._activeTab !== "settings");

    root.querySelectorAll("#ed-layout-pills .ed-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.val === layoutMode);
    });
    const railMode = String(this._config?.status_rail_mode || "always");
    root.querySelectorAll("#ed-rail-pills .ed-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.val === railMode);
    });
    const carStyle = String(this._config?.status_rail_car_style || "suv");
    root.querySelectorAll("#ed-carstyle-pills .ed-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.val === carStyle);
    });
    root.getElementById("ed-carstyle-row")?.classList.toggle("hidden", railMode === "off");
    root.querySelectorAll("#ed-carpos-pills .ed-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.val === carPos);
    });

    const showCarPos = layoutMode !== "vertical";
    root.getElementById("ed-carpos-row").classList.toggle("hidden", !showCarPos);

    // 0. EV-Cockpit-Integrations-Auswahl & Rescan-Button aktualisieren
    const intCard = root.getElementById("ed-int-card");
    const intSelectRow = root.getElementById("ed-int-select-row");
    const intSel = root.getElementById("ed-int-select");
    const intNote = root.getElementById("ed-int-note");
    const rescanBtn = root.getElementById("ed-rescan-btn");
    const rescanStatus = root.getElementById("ed-rescan-status");
    const matchedEntry = this._getMatchedEntry();
    const caps = this._getEditorTileCaps();

    root.querySelectorAll("[data-ed-i18n]").forEach((el) => {
      el.textContent = this._t(el.dataset.edI18n);
    });
    root.querySelectorAll("[data-ed-i18n-html]").forEach((el) => {
      el.innerHTML = this._t(el.dataset.edI18nHtml);
    });

    const canRescan = Boolean(matchedEntry || this._config.device_id);
    if (this._entries.length > 0 || this._config.device_id) {
      intCard.classList.remove("hidden");
      if (this._entries.length > 0) {
        intSelectRow.classList.remove("hidden");
        const curId = this._config.entry_id || matchedEntry?.entry_id || "";
        intSel.innerHTML =
          `<option value="">${this._t("ed_manual")}</option>` +
          this._entries
            .map(
              (e) =>
                `<option value="${escHtml(e.entry_id)}" ${e.entry_id === curId ? "selected" : ""}>${escHtml(e.title)}</option>`
            )
            .join("");
        const missingCount = TILE_DEFS.filter((d) => caps[d.id] === false).length;
        intNote.textContent = matchedEntry
          ? missingCount > 0
            ? this._t("ed_conn_missing", { n: missingCount })
            : this._t("ed_conn_all")
          : this._t("ed_select_vehicle");
      } else {
        intSelectRow.classList.add("hidden");
        intNote.textContent = this._t("ed_standalone_dev");
      }

      if (rescanBtn) {
        rescanBtn.classList.toggle("hidden", !canRescan);
        rescanBtn.disabled = this._rescanBusy;
        rescanBtn.innerHTML = `<ha-icon icon="${this._rescanBusy ? "mdi:loading" : "mdi:radar"}" class="${this._rescanBusy ? "ed-spin" : ""}"></ha-icon><span>${this._rescanBusy ? this._t("ed_rescanning") : this._t("ed_rescan")}</span>`;
      }
      if (rescanStatus) {
        rescanStatus.textContent = this._rescanNote || "";
        rescanStatus.classList.toggle("hidden", !this._rescanNote);
        rescanStatus.classList.toggle("is-err", !this._rescanNoteOk);
      }
    } else {
      intCard.classList.add("hidden");
    }

    const previewEl = root.getElementById("ed-preview-grid");
    const heroTile = tiles.find((t) => t.id === "hero");
    const dockHero = layoutMode === "horizontal" && carPos !== "inline" && heroTile?.visible;

    previewEl.classList.toggle("is-dock-left", dockHero && carPos === "left");
    previewEl.classList.toggle("is-dock-right", dockHero && carPos === "right");

    const visibleTiles = tiles.filter((t) => t.visible && caps[t.id] !== false);
    if (dockHero) {
      const nonHero = visibleTiles.filter((t) => t.id !== "hero");
      const { rowCount } = computeGridPlacement(nonHero, 4);
      previewEl.style.setProperty("--ed-hero-rows", String(Math.max(1, rowCount)));
    } else {
      previewEl.style.removeProperty("--ed-hero-rows");
    }

    previewEl.innerHTML = visibleTiles.length
      ? visibleTiles
          .map((t) => {
            const def = TILE_DEF_MAP[t.id];
            const isHero = t.id === "hero";
            const isHi = t.id === this._highlightId;
            const lbl = def.labelKey ? this._t(def.labelKey) : def.label;
            return `
              <button type="button" class="pv-tile ${isHero ? "pv-hero" : ""} ${isHi ? "pv-hi" : ""}" data-tile="${t.id}" data-size="${t.size}">
                <ha-icon icon="${def.icon}"></ha-icon>
                <span>${lbl}</span>
              </button>`;
          })
          .join("")
      : `<div class="ed-empty">${this._t("ed_all_hidden")}</div>`;

    previewEl.querySelectorAll(".pv-tile").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._highlightId = btn.dataset.tile;
        this._syncLayoutControls();
      });
    });

    const listEl = root.getElementById("ed-tile-list");
    listEl.innerHTML = tiles
      .map((t, idx) => {
        const def = TILE_DEF_MAP[t.id];
        const isHero = t.id === "hero";
        const supported = caps[t.id] !== false;
        const isHi = supported && t.id === this._highlightId;
        const lbl = def.labelKey ? this._t(def.labelKey) : def.label;
        const missHint = def.missingKey ? this._t(def.missingKey) : this._t("ed_no_sensor");
        const dockNote =
          supported && isHero && showCarPos && carPos !== "inline"
            ? `<span class="ed-dock-badge">${this._t("ed_dock_badge", { side: carPos === "left" ? this._t("ed_left") : this._t("ed_right") })}</span>`
            : "";
        const missingBadge = !supported
          ? `<span class="ed-missing-badge">${this._t("ed_missing_badge", { hint: missHint })}</span>`
          : "";

        return `
          <div class="tile-item ${!supported ? "is-unavailable" : !t.visible ? "is-hidden" : ""} ${isHi ? "is-hi" : ""}" data-idx="${idx}" draggable="${supported ? "true" : "false"}">
            <div class="ti-top">
              <div class="ti-left">
                <span class="ti-drag"><ha-icon icon="${supported ? "mdi:drag" : "mdi:cancel"}"></ha-icon></span>
                <span class="ti-ico"><ha-icon icon="${def.icon}"></ha-icon></span>
                <div class="ti-name-wrap">
                  <span class="ti-name">${lbl}</span>
                  ${dockNote}
                  ${missingBadge}
                </div>
              </div>
              <div class="ti-moves">
                <button type="button" class="ti-icon-btn" data-act="up" data-idx="${idx}" ${!supported || idx === 0 ? "disabled" : ""} title="${this._t("ed_up")}">
                  <ha-icon icon="mdi:arrow-up"></ha-icon>
                </button>
                <button type="button" class="ti-icon-btn" data-act="down" data-idx="${idx}" ${!supported || idx === tiles.length - 1 ? "disabled" : ""} title="${this._t("ed_down")}">
                  <ha-icon icon="mdi:arrow-down"></ha-icon>
                </button>
                <button type="button" class="ti-icon-btn ${supported && t.visible ? "is-vis" : ""}" data-act="vis" data-idx="${idx}" ${!supported ? "disabled" : ""} title="${t.visible ? this._t("ed_hide") : this._t("ed_show")}">
                  <ha-icon icon="${supported && t.visible ? "mdi:eye-outline" : "mdi:eye-off-outline"}"></ha-icon>
                </button>
              </div>
            </div>
            <div class="ti-sizes ${!supported ? "hidden" : ""}">
              <span class="ti-size-lbl">${this._t("ed_size_lbl")}</span>
              <div class="ed-pill-group">
                <button type="button" class="ed-pill sm ${t.size === "1x1" ? "active" : ""}" data-act="size" data-idx="${idx}" data-size="1x1" title="${this._t("ed_icon_only")}">1×1</button>
                <button type="button" class="ed-pill sm ${t.size === "2x1" ? "active" : ""}" data-act="size" data-idx="${idx}" data-size="2x1">2×1</button>
                <button type="button" class="ed-pill sm ${t.size === "2x2" ? "active" : ""}" data-act="size" data-idx="${idx}" data-size="2x2">2×2</button>
                <button type="button" class="ed-pill sm ${t.size === "4x1" ? "active" : ""}" data-act="size" data-idx="${idx}" data-size="4x1">4×1</button>
                <button type="button" class="ed-pill sm ${t.size === "4x2" ? "active" : ""}" data-act="size" data-idx="${idx}" data-size="4x2">4×2</button>
              </div>
            </div>
          </div>`;
      })
      .join("");

    listEl.querySelectorAll("button[data-act]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const idx = Number(btn.dataset.idx);
        const act = btn.dataset.act;
        if (act === "up") this._moveTile(idx, idx - 1);
        else if (act === "down") this._moveTile(idx, idx + 1);
        else if (act === "vis") this._toggleTileVisible(idx);
        else if (act === "size") this._setTileSize(idx, btn.dataset.size);
      });
    });

    listEl.querySelectorAll(".tile-item").forEach((row) => {
      row.addEventListener("dragstart", (e) => {
        this._dragIdx = Number(row.dataset.idx);
        row.classList.add("is-dragging");
        if (e.dataTransfer) {
          e.dataTransfer.effectAllowed = "move";
          e.dataTransfer.setData("text/plain", String(this._dragIdx));
        }
      });
      row.addEventListener("dragend", () => {
        this._dragIdx = null;
        listEl.querySelectorAll(".tile-item").forEach((el) => el.classList.remove("is-dragging", "is-drag-over"));
      });
      row.addEventListener("dragover", (e) => {
        e.preventDefault();
        if (e.dataTransfer) e.dataTransfer.dropEffect = "move";
        row.classList.add("is-drag-over");
      });
      row.addEventListener("dragleave", () => {
        row.classList.remove("is-drag-over");
      });
      row.addEventListener("drop", (e) => {
        e.preventDefault();
        row.classList.remove("is-drag-over");
        const fromIdx = this._dragIdx != null ? this._dragIdx : Number(e.dataTransfer?.getData("text/plain"));
        const toIdx = Number(row.dataset.idx);
        if (Number.isFinite(fromIdx) && Number.isFinite(toIdx) && fromIdx !== toIdx) {
          this._moveTile(fromIdx, toIdx);
        }
      });
    });
  }
};
