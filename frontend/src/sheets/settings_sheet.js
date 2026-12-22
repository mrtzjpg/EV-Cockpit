import { copyTextToClipboard, escHtml } from "../helpers/format.js";

const SETTINGS_CATEGORIES = [
  { id: "vehicle", icon: "mdi:car-electric", titleKey: "set_cat_vehicle", subKey: "set_cat_vehicle_sub" },
  { id: "climate", icon: "mdi:fan", titleKey: "set_cat_climate", subKey: "set_cat_climate_sub" },
  { id: "alerts", icon: "mdi:bell-ring-outline", titleKey: "set_cat_alerts", subKey: "set_cat_alerts_sub" },
  { id: "costs", icon: "mdi:ev-station", titleKey: "set_cat_costs", subKey: "set_cat_costs_sub" },
  { id: "maps_eff", icon: "mdi:map-marker-path", titleKey: "set_cat_maps", subKey: "set_cat_maps_sub" },
  { id: "integrations", icon: "mdi:radar", titleKey: "set_cat_sync", subKey: "set_cat_sync_sub" },
];

const SETTINGS_FIELDS = [
  // vehicle
  { key: "name", cat: "vehicle", type: "text", l: "sf_name", d: "sf_name_d" },
  { key: "battery_capacity_kwh", cat: "vehicle", type: "number", l: "sf_cap", d: "sf_cap_d", min: 10, max: 250, step: 0.5, u: "kWh" },
  { key: "avg_price_per_kwh", cat: "vehicle", type: "number", l: "sf_price", d: "sf_price_d", min: 0, max: 2, step: 0.01, u: "cur_kwh" },
  { key: "ac_charging_loss_pct", cat: "vehicle", type: "number", l: "sf_ac_loss", d: "sf_ac_loss_d", min: 0, max: 30, step: 0.5, u: "%" },
  { key: "dc_charging_loss_pct", cat: "vehicle", type: "number", l: "sf_dc_loss", d: "sf_dc_loss_d", min: 0, max: 20, step: 0.5, u: "%" },
  { key: "monthly_abo_cost", cat: "vehicle", type: "number", l: "sf_abo", d: "sf_abo_d", min: 0, max: 200, step: 0.5, u: "cur_mo" },
  { key: "dynamic_charge_polling", cat: "vehicle", type: "toggle", l: "sf_dyn_poll", d: "sf_dyn_poll_d" },
  { key: "dc_poll_interval", cat: "vehicle", type: "number", l: "sf_dc_poll", d: "sf_dc_poll_d", min: 15, max: 120, step: 5, u: "s", indent: true, showWhen: (d) => Boolean(d.dynamic_charge_polling) },
  { key: "ac_poll_interval", cat: "vehicle", type: "number", l: "sf_ac_poll", d: "sf_ac_poll_d", min: 60, max: 900, step: 30, u: "s", indent: true, showWhen: (d) => Boolean(d.dynamic_charge_polling) },
  { key: "_drive_poll_mode", cat: "vehicle", type: "drive_mode", l: "sf_drv_mode", d: "sf_drv_mode_d", keys: ["driving_polling", "active_drive_refresh"] },
  { key: "driving_poll_interval", cat: "vehicle", type: "number", l: "sf_drv_int", d: "sf_drv_int_d", min: 60, max: 900, step: 30, u: "s", indent: true, showWhen: (d) => Boolean(d.driving_polling) },
  { key: "active_drive_refresh_min_interval", cat: "vehicle", type: "number", l: "sf_edge_min", d: "sf_edge_min_d", min: 90, max: 600, step: 30, u: "s", indent: true, showWhen: (d) => Boolean(d.driving_polling && d.active_drive_refresh) },
  { key: "charge_limit_debounce_sec", cat: "vehicle", type: "number", l: "sf_cl_deb", d: "sf_cl_deb_d", min: 0, max: 15, step: 1, u: "s" },
  // climate
  { key: "climate_lead_minutes", cat: "climate", type: "number", l: "sf_clim_lead", d: "sf_clim_lead_d", min: 5, max: 90, step: 5, u: "min" },
  { key: "evening_prompt_enabled", cat: "climate", type: "toggle", l: "sf_eve_en", d: "sf_eve_en_d" },
  { key: "evening_prompt_time", cat: "climate", type: "time", l: "sf_eve_time", d: "sf_eve_time_d", indent: true, showWhen: (d) => Boolean(d.evening_prompt_enabled) },
  { key: "frost_temp_threshold", cat: "climate", type: "number", l: "sf_frost", d: "sf_frost_d", min: -10, max: 59, step: 0.5, u: "temp", indent: true, showWhen: (d) => Boolean(d.evening_prompt_enabled) },
  { key: "low_battery_climate_guard", cat: "climate", type: "toggle", l: "sf_low_guard", d: "sf_low_guard_d" },
  { key: "low_battery_climate_guard_soc", cat: "climate", type: "number", l: "sf_low_soc", d: "sf_low_soc_d", min: 5, max: 25, step: 1, u: "%", indent: true, showWhen: (d) => Boolean(d.low_battery_climate_guard) },
  // alerts
  { key: "notify_service", cat: "alerts", type: "select_notify", l: "sf_notify", d: "sf_notify_d" },
  { key: "notification_url", cat: "alerts", type: "text", l: "sf_nurl", d: "sf_nurl_d" },
  { key: "live_charge_notify", cat: "alerts", type: "toggle", l: "sf_live_chg", d: "sf_live_chg_d" },
  { key: "live_climate_notify", cat: "alerts", type: "toggle", l: "sf_live_clm", d: "sf_live_clm_d" },
  { key: "charge_complete_notify", cat: "alerts", type: "toggle", l: "sf_chg_done", d: "sf_chg_done_d" },
  { key: "charge_notify_target_soc", cat: "alerts", type: "number", l: "sf_chg_tgt", d: "sf_chg_tgt_d", min: 50, max: 100, step: 5, u: "%" },
  { key: "ac_power_drop_alert", cat: "alerts", type: "toggle", l: "sf_ac_drop", d: "sf_ac_drop_d" },
  { key: "ac_power_drop_pct", cat: "alerts", type: "number", l: "sf_ac_drop_p", d: "sf_ac_drop_pd", min: 10, max: 60, step: 5, u: "%", indent: true, showWhen: (d) => Boolean(d.ac_power_drop_alert) },
  { key: "dc_corridor_alert", cat: "alerts", type: "toggle", l: "sf_dc_cor", d: "sf_dc_cor_d" },
  { key: "dc_corridor_pct", cat: "alerts", type: "number", l: "sf_dc_cor_p", d: "sf_dc_cor_pd", min: 10, max: 50, step: 5, u: "%", indent: true, showWhen: (d) => Boolean(d.dc_corridor_alert) },
  { key: "unlocked_alert", cat: "alerts", type: "toggle", l: "sf_unlock", d: "sf_unlock_d" },
  { key: "unlocked_alert_minutes", cat: "alerts", type: "number", l: "sf_unlock_m", d: "sf_unlock_md", min: 1, max: 60, step: 1, u: "min", indent: true, showWhen: (d) => Boolean(d.unlocked_alert) },
  { key: "window_rain_alert", cat: "alerts", type: "toggle", l: "sf_win_rain", d: "sf_win_rain_d" },
  { key: "wrapped_notify", cat: "alerts", type: "toggle", l: "sf_wrap_n", d: "sf_wrap_nd" },
  // costs
  { key: "home_tariff_surcharge", cat: "costs", type: "number", l: "sf_sur", d: "sf_sur_d", min: -1, max: 2, step: 0.001, u: "cur_kwh" },
  { key: "home_smart_charge_enabled", cat: "costs", type: "toggle", l: "sf_smart", d: "sf_smart_d" },
  { key: "ice_comparison_enabled", cat: "costs", type: "toggle", l: "sf_ice_en", d: "sf_ice_en_d" },
  { key: "ice_fuel_type", cat: "costs", type: "select_fuel", l: "sf_ice_ft", d: "sf_ice_ft_d", indent: true, showWhen: (d) => Boolean(d.ice_comparison_enabled) },
  { key: "ice_consumption_l_100km", cat: "costs", type: "number", l: "sf_ice_con", d: "sf_ice_con_d", min: 3, max: 25, step: 0.1, u: "L/100km", indent: true, showWhen: (d) => Boolean(d.ice_comparison_enabled) },
  { key: "ice_fuel_price_fallback", cat: "costs", type: "number", l: "sf_ice_fb", d: "sf_ice_fb_d", min: 0.3, max: 20, step: 0.01, u: "fuel", indent: true, showWhen: (d) => Boolean(d.ice_comparison_enabled) },
  { key: "ice_country_code", cat: "costs", type: "text", l: "sf_ice_cc", d: "sf_ice_cc_d", indent: true, showWhen: (d) => Boolean(d.ice_comparison_enabled) },
  { key: "show_co2_savings", cat: "costs", type: "toggle", l: "sf_co2", d: "sf_co2_d" },
  { key: "show_energy_equivalent", cat: "costs", type: "toggle", l: "sf_eq", d: "sf_eq_d" },
  { key: "home_green_electricity", cat: "costs", type: "toggle", l: "sf_green", d: "sf_green_d" },
  // maps_eff
  { key: "vehicle_profile_id", cat: "maps_eff", type: "select_profile", l: "sf_prof", d: "sf_prof_d" },
  { key: "vehicle_has_heat_pump", cat: "maps_eff", type: "toggle", l: "sf_hp", d: "sf_hp_d" },
  { key: "ref_urban_kwh_100", cat: "maps_eff", type: "number", l: "sf_ref_u", d: "sf_ref_d", min: 9, max: 30, step: 0.1, u: "kWh/100km" },
  { key: "ref_rural_kwh_100", cat: "maps_eff", type: "number", l: "sf_ref_r", d: "sf_ref_d", min: 10, max: 32, step: 0.1, u: "kWh/100km" },
  { key: "ref_motorway_kwh_100", cat: "maps_eff", type: "number", l: "sf_ref_m", d: "sf_ref_d", min: 14, max: 40, step: 0.1, u: "kWh/100km" },
  { key: "winter_tire_penalty_pct", cat: "maps_eff", type: "number", l: "sf_wt_p", d: "sf_wt_pd", min: 0, max: 15, step: 0.5, u: "%" },
  { key: "winter_tire_auto_calibrate", cat: "maps_eff", type: "toggle", l: "sf_wt_auto", d: "sf_wt_autod" },
  { key: "score_calibration_factor", cat: "maps_eff", type: "number", l: "sf_scal", d: "sf_scal_d", min: 0.85, max: 1.15, step: 0.01, u: "×" },
  { key: "carto_api_key", cat: "maps_eff", type: "password", l: "sf_carto", d: "sf_carto_d" },
  { key: "here_api_key", cat: "maps_eff", type: "password", l: "sf_here", d: "sf_here_d" },
  { key: "here_monthly_limit", cat: "maps_eff", type: "number", l: "sf_here_lim", d: "sf_here_lim_d", min: 100, max: 2500, step: 50, u: "/mo" },
  { key: "vehicle_bt_match", cat: "maps_eff", type: "text", l: "sf_bt", d: "sf_bt_d" },
  { key: "sub_odometer_enabled", cat: "maps_eff", type: "toggle", l: "sf_sub_odo", d: "sf_sub_odo_d" },
  { key: "osrm_map_matching", cat: "maps_eff", type: "toggle", l: "sf_osrm", d: "sf_osrm_d" },
  { key: "vehicle_weight_kg", cat: "maps_eff", type: "number", l: "sf_weight", d: "sf_weight_d", min: 900, max: 4000, step: 50, u: "kg" },
  { key: "dc_base_avg_kw", cat: "maps_eff", type: "number", l: "sf_dc_avg", d: "sf_dc_avg_d", min: 25, max: 350, step: 5, u: "kW" },
  // integrations
  { key: "abrp_enabled", cat: "integrations", type: "toggle", l: "sf_abrp_en", d: "sf_abrp_end" },
  { key: "abrp_token", cat: "integrations", type: "password", l: "sf_abrp_tok", d: "sf_abrp_tokd", indent: true, showWhen: (d) => Boolean(d.abrp_enabled) },
  { key: "abrp_api_key", cat: "integrations", type: "text", l: "sf_abrp_key", d: "sf_abrp_keyd", indent: true, showWhen: (d) => Boolean(d.abrp_enabled) },
  { key: "abrp_interval", cat: "integrations", type: "number", l: "sf_abrp_int", d: "sf_abrp_intd", min: 30, max: 900, step: 30, u: "s", indent: true, showWhen: (d) => Boolean(d.abrp_enabled) },
  { key: "friends_enabled", cat: "integrations", type: "toggle", l: "sf_fr_en", d: "sf_fr_end" },
  { key: "friend_nickname", cat: "integrations", type: "text", l: "sf_fr_nick", d: "sf_fr_nickd", indent: true, showWhen: (d) => Boolean(d.friends_enabled) },
  { key: "friend_vehicle_label", cat: "integrations", type: "text", l: "sf_fr_lbl", d: "sf_fr_lbld", indent: true, showWhen: (d) => Boolean(d.friends_enabled) },
  { key: "friend_share_secret", cat: "integrations", type: "password", l: "sf_fr_sec", d: "sf_fr_secd", indent: true, showWhen: (d) => Boolean(d.friends_enabled) },
  { key: "friend_webhook_urls", cat: "integrations", type: "textarea", l: "sf_fr_urls", d: "sf_fr_urlsd", indent: true, showWhen: (d) => Boolean(d.friends_enabled) },
  { key: "friend_mqtt_enabled", cat: "integrations", type: "toggle", l: "sf_fr_mqtt", d: "sf_fr_mqttd", indent: true, showWhen: (d) => Boolean(d.friends_enabled) },
  { key: "friend_mqtt_topic", cat: "integrations", type: "text", l: "sf_fr_top", d: "sf_fr_topd", indent: true, showWhen: (d) => Boolean(d.friends_enabled && d.friend_mqtt_enabled) },
];

export const SettingsSheetMixin = (Base) => class extends Base {
  _bindSettingsEvents(root) {
    const searchInp = root.getElementById("set-search-input");
    const searchClear = root.getElementById("set-search-clear");
    if (searchInp) {
      searchInp.addEventListener("input", () => {
        this._settingsQuery = String(searchInp.value || "");
        if (searchClear) searchClear.classList.toggle("hidden", !this._settingsQuery);
        this._renderSettingsView();
      });
    }
    if (searchClear) {
      searchClear.addEventListener("click", () => {
        this._settingsQuery = "";
        if (searchInp) searchInp.value = "";
        searchClear.classList.add("hidden");
        this._renderSettingsView();
      });
    }
    const backBtn = root.getElementById("set-back-btn");
    if (backBtn) {
      backBtn.addEventListener("click", () => {
        this._settingsActiveCat = null;
        this._renderSettingsView();
      });
    }
    const discardBtn = root.getElementById("set-discard-btn");
    if (discardBtn) {
      discardBtn.addEventListener("click", () => {
        this._settingsDraft = { ...(this._settingsOriginal || {}) };
        this._renderSettingsView();
        this._syncSettingsSaveBar();
      });
    }
    const saveBtn = root.getElementById("set-save-btn");
    if (saveBtn) saveBtn.addEventListener("click", () => this._saveSettingsChanges());

    const openHaBtn = root.getElementById("set-open-ha-btn");
    if (openHaBtn) {
      openHaBtn.addEventListener("click", () => {
        const url = this._settingsMeta?.ha_config_url || "/config/integrations/integration/ev_cockpit";
        const dlg = this.shadowRoot?.getElementById("sheet-settings");
        if (dlg && dlg.open) {
          dlg._skipHistoryBack = true;
          dlg.close();
        }
        history.pushState(null, "", url);
        window.dispatchEvent(new CustomEvent("location-changed", { bubbles: true, composed: true }));
      });
    }
    const rescanBtn = root.getElementById("set-rescan-btn");
    if (rescanBtn) rescanBtn.addEventListener("click", () => this._rescanSensorsFromSettings());
    const diagDlBtn = root.getElementById("set-diag-download-btn");
    if (diagDlBtn) diagDlBtn.addEventListener("click", () => this._exportDiagnosticsFromSettings("download", diagDlBtn));
    const diagCopyBtn = root.getElementById("set-diag-copy-btn");
    if (diagCopyBtn) diagCopyBtn.addEventListener("click", () => this._exportDiagnosticsFromSettings("copy", diagCopyBtn));
  }

  async _openSettingsSheet() {
    const dlg = this.shadowRoot?.getElementById("sheet-settings");
    if (!dlg) return;
    if (!this._hass?.user?.is_admin || !this._integrationEntry?.entry_id) return;

    this._settingsActiveCat = null;
    this._settingsQuery = "";
    const searchInp = this.shadowRoot.getElementById("set-search-input");
    const searchClear = this.shadowRoot.getElementById("set-search-clear");
    if (searchInp) searchInp.value = "";
    if (searchClear) searchClear.classList.add("hidden");
    this._setSettingsToast("", false);
    this._showSheetModal(dlg);

    const loadingEl = this.shadowRoot.getElementById("set-loading");
    const errEl = this.shadowRoot.getElementById("set-error-box");
    const homeEl = this.shadowRoot.getElementById("set-home-view");
    const detailEl = this.shadowRoot.getElementById("set-detail-view");
    const searchEl = this.shadowRoot.getElementById("set-search-view");
    if (loadingEl) loadingEl.classList.remove("hidden");
    if (errEl) errEl.classList.add("hidden");
    if (homeEl) homeEl.classList.add("hidden");
    if (detailEl) detailEl.classList.add("hidden");
    if (searchEl) searchEl.classList.add("hidden");

    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/get_settings",
        entry_id: this._integrationEntry.entry_id,
      });
      this._settingsOriginal = { ...(res?.values || {}) };
      this._settingsDraft = { ...(res?.values || {}) };
      this._settingsMeta = res?.meta || {};
      const subEl = this.shadowRoot.getElementById("set-sub");
      if (subEl && res?.vehicle_name) {
        subEl.textContent = `${this._t("set_sheet_title")} · ${res.vehicle_name}`;
      }
      if (loadingEl) loadingEl.classList.add("hidden");
      this._renderSettingsView();
      this._syncSettingsSaveBar();
    } catch (err) {
      if (loadingEl) loadingEl.classList.add("hidden");
      if (errEl) errEl.classList.remove("hidden");
      const errTxt = this.shadowRoot.getElementById("set-error-text");
      if (errTxt) errTxt.textContent = this._t("set_load_err");
      console.warn("[ev-hero-card] get_settings failed:", err);
    }
  }

  _resolveSettingsUnit(spec) {
    const meta = this._settingsMeta || {};
    const cur = meta.currency_symbol || "€";
    if (spec.u === "cur_kwh") return `${cur}/kWh`;
    if (spec.u === "cur_mo") return `${cur}/mo`;
    if (spec.u === "fuel") return meta.fuel_unit || `${cur}/L`;
    if (spec.u === "temp") return meta.temp_unit || "°C";
    return spec.u || "";
  }

  _getSettingsDiff() {
    const orig = this._settingsOriginal || {};
    const draft = this._settingsDraft || {};
    const diff = {};
    for (const f of SETTINGS_FIELDS) {
      const realKeys = Array.isArray(f.keys) ? f.keys : [f.key];
      for (const k of realKeys) {
        if (String(orig[k] ?? "") !== String(draft[k] ?? "")) diff[k] = draft[k];
      }
    }
    return diff;
  }

  _syncSettingsSaveBar() {
    const bar = this.shadowRoot?.getElementById("set-save-bar");
    const cntEl = this.shadowRoot?.getElementById("set-dirty-count");
    if (!bar) return;
    const keys = Object.keys(this._getSettingsDiff());
    bar.classList.toggle("hidden", keys.length === 0);
    if (cntEl) cntEl.textContent = this._t("set_dirty_n", { n: keys.length });
  }

  _setSettingsToast(text, isErr = false) {
    const el = this.shadowRoot?.getElementById("set-toast");
    if (!el) return;
    if (!text) {
      el.classList.add("hidden");
      el.textContent = "";
      return;
    }
    el.textContent = text;
    el.classList.toggle("is-err", isErr);
    el.classList.remove("hidden");
  }

  _renderSettingsView() {
    const root = this.shadowRoot;
    if (!root || !this._settingsDraft) return;
    const homeEl = root.getElementById("set-home-view");
    const detailEl = root.getElementById("set-detail-view");
    const searchEl = root.getElementById("set-search-view");
    const q = String(this._settingsQuery || "").trim().toLowerCase();

    if (q) {
      if (homeEl) homeEl.classList.add("hidden");
      if (detailEl) detailEl.classList.add("hidden");
      if (searchEl) searchEl.classList.remove("hidden");
      this._renderSettingsSearch(q);
      return;
    }
    if (searchEl) searchEl.classList.add("hidden");

    if (!this._settingsActiveCat) {
      if (detailEl) detailEl.classList.add("hidden");
      if (homeEl) homeEl.classList.remove("hidden");
      this._renderSettingsHome();
      return;
    }

    if (homeEl) homeEl.classList.add("hidden");
    if (detailEl) detailEl.classList.remove("hidden");
    const cat = SETTINGS_CATEGORIES.find((c) => c.id === this._settingsActiveCat) || SETTINGS_CATEGORIES[0];
    const lblEl = root.getElementById("set-active-cat-lbl");
    if (lblEl) lblEl.textContent = this._t(cat.titleKey);
    const profNote = root.getElementById("set-profile-note");
    if (profNote) profNote.classList.toggle("hidden", cat.id !== "maps_eff");

    const fields = SETTINGS_FIELDS.filter((f) => f.cat === cat.id);
    this._renderSettingsFields(fields, root.getElementById("set-fields-list"), false);

    const sensorCard = root.getElementById("set-sensors-card");
    if (sensorCard) {
      const showSens = cat.id === "integrations";
      sensorCard.classList.toggle("hidden", !showSens);
      if (showSens) {
        const meta = this._settingsMeta || {};
        const sc = root.getElementById("set-sensors-count");
        if (sc) sc.textContent = this._t("set_sensors_count", { n: meta.sensor_count ?? 0, t: meta.sensor_total ?? 30 });
        const whWrap = root.getElementById("set-webhook-wrap");
        const whCode = root.getElementById("set-webhook-code");
        if (whWrap && whCode) {
          whWrap.classList.toggle("hidden", !meta.webhook_path);
          whCode.textContent = meta.webhook_path || "";
        }
      }
    }
  }

  _renderSettingsHome() {
    const grid = this.shadowRoot?.getElementById("set-cat-grid");
    if (!grid) return;
    grid.innerHTML = SETTINGS_CATEGORIES.map((c) => {
      const title = escHtml(this._t(c.titleKey));
      const sub = escHtml(this._t(c.subKey));
      return `<button type="button" class="set-cat-card clickable" data-set-cat="${escHtml(c.id)}">
        <span class="icon-badge set-cat-ico"><ha-icon icon="${escHtml(c.icon)}"></ha-icon></span>
        <span class="set-cat-txt">
          <span class="set-cat-title">${title}</span>
          <span class="set-cat-sub">${sub}</span>
        </span>
        <ha-icon class="set-cat-chev" icon="mdi:chevron-right"></ha-icon>
      </button>`;
    }).join("");
    grid.querySelectorAll("[data-set-cat]").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._settingsActiveCat = btn.dataset.setCat;
        this._renderSettingsView();
      });
    });
  }

  _renderSettingsSearch(q) {
    const catMap = Object.fromEntries(SETTINGS_CATEGORIES.map((c) => [c.id, this._t(c.titleKey)]));
    const hits = SETTINGS_FIELDS.filter((f) => {
      const hay = `${this._t(f.l)} ${this._t(f.d)} ${catMap[f.cat] || ""} ${f.key}`.toLowerCase();
      return hay.includes(q);
    });
    const listEl = this.shadowRoot?.getElementById("set-search-results");
    const emptyEl = this.shadowRoot?.getElementById("set-search-empty");
    if (emptyEl) emptyEl.classList.toggle("hidden", hits.length > 0);
    if (listEl) this._renderSettingsFields(hits, listEl, true);
  }

  _renderSettingsFields(fields, container, showCatBadge) {
    if (!container) return;
    const catMap = Object.fromEntries(SETTINGS_CATEGORIES.map((c) => [c.id, this._t(c.titleKey)]));
    const draft = this._settingsDraft || {};
    const meta = this._settingsMeta || {};
    const visible = showCatBadge ? fields : fields.filter((f) => !f.showWhen || f.showWhen(draft));

    container.innerHTML = visible.map((f) => {
      const val = draft[f.key];
      const lbl = escHtml(this._t(f.l));
      const desc = escHtml(this._t(f.d));
      const badge = showCatBadge
        ? `<span class="set-cat-tag">${escHtml(catMap[f.cat] || f.cat)}</span>`
        : "";
      const childCls = !showCatBadge && f.indent ? " is-child" : "";
      const unit = escHtml(this._resolveSettingsUnit(f));

      let ctrl = "";
      if (f.type === "drive_mode") {
        const mode = !draft.driving_polling ? "off" : (draft.active_drive_refresh ? "edge" : "base");
        const opts = [
          ["off", this._t("sf_drv_off")],
          ["base", this._t("sf_drv_base")],
          ["edge", this._t("sf_drv_edge")],
        ];
        ctrl = `<div class="set-seg-row" role="group">${opts.map(([id, text]) =>
          `<button type="button" class="set-seg-btn clickable ${mode === id ? "active" : ""}" data-sf-drvmode="${id}" aria-pressed="${mode === id}">${escHtml(text)}</button>`
        ).join("")}</div>`;
        return `<div class="set-field-row">
          <div class="set-field-meta"><div class="set-field-lbl">${lbl}${badge}</div><div class="set-field-desc">${desc}</div></div>
          ${ctrl}
        </div>`;
      }

      if (f.type === "toggle") {
        const on = Boolean(val);
        ctrl = `<button type="button" class="switch-pill ${on ? "on" : ""}" data-sf-toggle="${escHtml(f.key)}" aria-pressed="${on}"></button>`;
        return `<div class="set-field-row is-inline${childCls}">
          <div class="set-field-meta"><div class="set-field-lbl">${lbl}${badge}</div><div class="set-field-desc">${desc}</div></div>
          ${ctrl}
        </div>`;
      }

      if (f.type === "number") {
        ctrl = `<div class="set-inp-wrap">
          <input type="number" class="set-inp" data-sf-num="${escHtml(f.key)}" value="${escHtml(val ?? "")}" min="${f.min}" max="${f.max}" step="${f.step}" />
          ${unit ? `<span class="set-unit-pill">${unit}</span>` : ""}
        </div>`;
      } else if (f.type === "time") {
        const hhmm = String(val || "20:30").slice(0, 5);
        ctrl = `<input type="time" class="ev-time" data-sf-time="${escHtml(f.key)}" value="${escHtml(hhmm)}" />`;
      } else if (f.type === "password") {
        ctrl = `<div class="set-pw-wrap">
          <input type="password" class="set-inp" data-sf-text="${escHtml(f.key)}" value="${escHtml(val ?? "")}" autocomplete="off" />
          <button type="button" class="set-pw-btn clickable" data-sf-pw="${escHtml(f.key)}" title="${escHtml(this._t("set_toggle_pw"))}">
            <ha-icon icon="mdi:eye-outline"></ha-icon>
          </button>
        </div>`;
      } else if (f.type === "textarea") {
        ctrl = `<textarea class="set-inp set-textarea" data-sf-text="${escHtml(f.key)}" rows="3">${escHtml(val ?? "")}</textarea>`;
      } else if (f.type === "select_notify") {
        const opts = Array.isArray(meta.notify_services) ? meta.notify_services : [];
        const optHtml = [`<option value="">${escHtml(this._t("set_none_opt"))}</option>`]
          .concat(opts.map((o) => `<option value="${escHtml(o)}" ${o === val ? "selected" : ""}>${escHtml(o)}</option>`))
          .join("");
        ctrl = `<select class="set-inp" data-sf-sel="${escHtml(f.key)}">${optHtml}</select>`;
      } else if (f.type === "select_fuel") {
        ctrl = `<select class="set-inp" data-sf-sel="${escHtml(f.key)}">
          <option value="petrol" ${val === "petrol" ? "selected" : ""}>${escHtml(this._t("set_fuel_petrol"))}</option>
          <option value="diesel" ${val === "diesel" ? "selected" : ""}>${escHtml(this._t("set_fuel_diesel"))}</option>
        </select>`;
      } else if (f.type === "select_profile") {
        const opts = Array.isArray(meta.catalog_profiles) ? meta.catalog_profiles : [];
        const optHtml = opts.map((o) => {
          const ov = String(o?.value ?? o);
          const ol = String(o?.label ?? ov);
          return `<option value="${escHtml(ov)}" ${ov === val ? "selected" : ""}>${escHtml(ol)}</option>`;
        }).join("");
        ctrl = `<select class="set-inp" data-sf-sel="${escHtml(f.key)}">${optHtml}</select>`;
      } else {
        ctrl = `<input type="text" class="set-inp" data-sf-text="${escHtml(f.key)}" value="${escHtml(val ?? "")}" />`;
      }

      return `<div class="set-field-row${childCls}">
        <div class="set-field-meta"><div class="set-field-lbl">${lbl}${badge}</div><div class="set-field-desc">${desc}</div></div>
        ${ctrl}
      </div>`;
    }).join("");

    const rerenderKeepScroll = () => {
      const dlg = this.shadowRoot?.getElementById("sheet-settings");
      const top = dlg ? dlg.scrollTop : 0;
      const box = dlg?.querySelector(".sheet-box");
      const btop = box ? box.scrollTop : 0;
      this._renderSettingsView();
      if (dlg) dlg.scrollTop = top;
      if (box) box.scrollTop = btop;
      this._syncSettingsSaveBar();
    };

    container.querySelectorAll("[data-sf-drvmode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const m = btn.dataset.sfDrvmode;
        this._settingsDraft.driving_polling = m !== "off";
        this._settingsDraft.active_drive_refresh = m === "edge";
        rerenderKeepScroll();
      });
    });
    container.querySelectorAll("[data-sf-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const k = btn.dataset.sfToggle;
        const nxt = !this._settingsDraft[k];
        this._settingsDraft[k] = nxt;
        btn.classList.toggle("on", nxt);
        btn.setAttribute("aria-pressed", String(nxt));
        const hasChildren = SETTINGS_FIELDS.some((sf) => sf.showWhen && sf.cat === (SETTINGS_FIELDS.find((x) => x.key === k)?.cat));
        if (!showCatBadge && hasChildren) rerenderKeepScroll();
        else this._syncSettingsSaveBar();
      });
    });
    container.querySelectorAll("[data-sf-num]").forEach((inp) => {
      inp.addEventListener("input", () => {
        const v = inp.value === "" ? "" : Number(inp.value);
        this._settingsDraft[inp.dataset.sfNum] = Number.isFinite(v) ? v : "";
        this._syncSettingsSaveBar();
      });
    });
    container.querySelectorAll("[data-sf-text]").forEach((inp) => {
      inp.addEventListener("input", () => {
        this._settingsDraft[inp.dataset.sfText] = inp.value;
        this._syncSettingsSaveBar();
      });
    });
    container.querySelectorAll("[data-sf-time]").forEach((inp) => {
      inp.addEventListener("input", () => {
        this._settingsDraft[inp.dataset.sfTime] = inp.value ? `${inp.value}:00` : "20:30:00";
        this._syncSettingsSaveBar();
      });
    });
    container.querySelectorAll("[data-sf-sel]").forEach((sel) => {
      sel.addEventListener("change", () => {
        this._settingsDraft[sel.dataset.sfSel] = sel.value;
        this._syncSettingsSaveBar();
      });
    });
    container.querySelectorAll("[data-sf-pw]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const inp = container.querySelector(`[data-sf-text="${btn.dataset.sfPw}"]`);
        const ico = btn.querySelector("ha-icon");
        if (!inp) return;
        const show = inp.type === "password";
        inp.type = show ? "text" : "password";
        if (ico) ico.setAttribute("icon", show ? "mdi:eye-off-outline" : "mdi:eye-outline");
      });
    });
  }

  async _saveSettingsChanges() {
    const diff = this._getSettingsDiff();
    if (Object.keys(diff).length === 0 || !this._integrationEntry?.entry_id) return;
    const btn = this.shadowRoot?.getElementById("set-save-btn");
    const lbl = this.shadowRoot?.getElementById("set-save-lbl");
    if (btn) btn.disabled = true;
    if (lbl) lbl.textContent = this._t("set_saving");
    this._setSettingsToast("", false);

    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/update_settings",
        entry_id: this._integrationEntry.entry_id,
        updates: diff,
      });
      this._settingsOriginal = { ...(res?.values || this._settingsDraft) };
      this._settingsDraft = { ...this._settingsOriginal };
      this._syncSettingsSaveBar();
      this._setSettingsToast(this._t("set_saved_reloading"), false);
      this._renderSettingsView();
      setTimeout(() => {
        this._loadIntegrationData(true);
      }, 1600);
    } catch (err) {
      this._setSettingsToast(this._t("set_save_err"), true);
      console.warn("[ev-hero-card] update_settings failed:", err);
    } finally {
      if (btn) btn.disabled = false;
      if (lbl) lbl.textContent = this._t("set_save");
    }
  }

  async _rescanSensorsFromSettings() {
    if (!this._integrationEntry?.entry_id) return;
    const resEl = this.shadowRoot?.getElementById("set-rescan-result");
    const btn = this.shadowRoot?.getElementById("set-rescan-btn");
    if (btn) btn.disabled = true;
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/rescan_sensors",
        entry_id: this._integrationEntry.entry_id,
      });
      if (resEl) {
        resEl.textContent = this._t("set_rescan_ok", {
          n: res?.detected_count ?? res?.total ?? 0,
          a: res?.added_count ?? res?.added ?? 0,
        });
        resEl.classList.remove("hidden");
      }
      this._loadIntegrationData(true);
    } catch (err) {
      console.warn("[ev-hero-card] rescan_sensors failed:", err);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async _exportDiagnosticsFromSettings(mode, btn) {
    if (!this._hass?.user?.is_admin || !this._integrationEntry?.entry_id) return;
    if (btn) btn.disabled = true;
    this._setSettingsToast("", false);
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/get_diagnostics",
        entry_id: this._integrationEntry.entry_id,
      });
      if (!res?.diagnostics) throw new Error("empty_diagnostics");
      const jsonText = JSON.stringify(res.diagnostics, null, 2);
      if (mode === "download") {
        const day = new Date().toISOString().slice(0, 10);
        const blob = new Blob([jsonText], { type: "application/json;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `ev-cockpit-diagnostics-${day}.json`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 3000);
        this._setSettingsToast(this._t("set_diag_downloaded"), false);
      } else {
        const ok = await copyTextToClipboard(jsonText, btn);
        this._setSettingsToast(this._t(ok ? "set_diag_copied" : "set_diag_err"), !ok);
      }
    } catch (err) {
      this._setSettingsToast(this._t("set_diag_err"), true);
      console.warn("[ev-hero-card] get_diagnostics failed:", err);
    } finally {
      if (btn) btn.disabled = false;
    }
  }
};
