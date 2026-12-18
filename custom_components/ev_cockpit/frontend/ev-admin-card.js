(() => {
  const ADMIN_CARD_TAG = "ev-cockpit-admin-card";
  const ADMIN_EDITOR_TAG = "ev-cockpit-admin-card-editor";

  function escHtml(v) {
    return String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  async function copyToClipboard(text) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(text);
      return;
    }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
  }

  class EvCockpitAdminCardEditor extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._entries = [];
      this._hass = null;
      this._loaded = false;
    }

    setConfig(config) {
      this._config = { ...(config || {}) };
      this._render();
    }

    set hass(hass) {
      this._hass = hass;
      if (!this._loaded && hass && typeof hass.callWS === "function") {
        this._loaded = true;
        hass
          .callWS({ type: "ev_cockpit/list_entries" })
          .then((res) => {
            this._entries = Array.isArray(res?.entries) ? res.entries : [];
            this._render();
          })
          .catch(() => {});
      }
    }

    _emit(nextCfg) {
      this._config = nextCfg;
      this.dispatchEvent(
        new CustomEvent("config-changed", {
          detail: { config: nextCfg },
          bubbles: true,
          composed: true,
        })
      );
    }

    _render() {
      const root = this.shadowRoot;
      if (!root) return;
      const curId = String(this._config.entry_id || "");
      const title = String(this._config.title || "");
      const opts = [
        `<option value="">Automatisch (erstes Fahrzeug)</option>`,
        ...this._entries.map(
          (e) =>
            `<option value="${escHtml(e.entry_id)}" ${curId === e.entry_id ? "selected" : ""}>${escHtml(
              e.title || e.entry_id
            )}</option>`
        ),
      ].join("");

      root.innerHTML = `
        <style>
          .wrap { display: flex; flex-direction: column; gap: 12px; padding: 8px 0; font-family: inherit; }
          label { display: flex; flex-direction: column; gap: 5px; font-size: 12px; font-weight: 600; color: var(--secondary-text-color); }
          select, input {
            padding: 8px 10px; border-radius: 8px; border: 1px solid var(--divider-color, rgba(128,128,128,0.35));
            background: var(--card-background-color, transparent); color: var(--primary-text-color); font: inherit; font-size: 13px;
          }
        </style>
        <div class="wrap">
          <label>
            <span>Fahrzeug (Integration-Eintrag)</span>
            <select id="ed-entry">${opts}</select>
          </label>
          <label>
            <span>Kartentitel (optional)</span>
            <input id="ed-title" type="text" placeholder="EV Cockpit Admin & Diagnose" value="${escHtml(title)}" />
          </label>
        </div>
      `;

      const sel = root.getElementById("ed-entry");
      const inp = root.getElementById("ed-title");
      if (sel) {
        sel.addEventListener("change", () => {
          const next = { ...this._config };
          if (sel.value) next.entry_id = sel.value;
          else delete next.entry_id;
          this._emit(next);
        });
      }
      if (inp) {
        inp.addEventListener("change", () => {
          const next = { ...this._config };
          const v = inp.value.trim();
          if (v) next.title = v;
          else delete next.title;
          this._emit(next);
        });
      }
    }
  }

  class EvCockpitAdminCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._entries = [];
      this._diag = null;
      this._loading = false;
      this._busyAction = "";
      this._includeManual = false;
      this._statusMsg = "";
      this._statusTone = "info";
      this._errorMsg = "";
      this._pollTimer = null;
      this._initialLoaded = false;
      this._detailsOpen = false;
    }

    static getConfigElement() {
      return document.createElement(ADMIN_EDITOR_TAG);
    }

    static getStubConfig() {
      return {};
    }

    getCardSize() {
      return 5;
    }

    setConfig(config) {
      this._config = { ...(config || {}) };
      this._initialLoaded = false;
      this._render();
      if (this._hass) this._loadDiagnostics();
    }

    set hass(hass) {
      const hadHass = Boolean(this._hass);
      this._hass = hass;
      if (!hadHass || !this._initialLoaded) {
        this._initialLoaded = true;
        this._loadDiagnostics();
      }
    }

    disconnectedCallback() {
      this._stopPoll();
    }

    _stopPoll() {
      if (this._pollTimer) {
        clearInterval(this._pollTimer);
        this._pollTimer = null;
      }
    }

    _ensurePoll() {
      if (this._pollTimer) return;
      this._pollTimer = setInterval(() => {
        if (!this._diag?.geo_refresh_running) {
          this._stopPoll();
          return;
        }
        this._loadDiagnostics(true);
      }, 3000);
    }

    _resolveEntryId() {
      if (this._config?.entry_id) return String(this._config.entry_id);
      if (this._diag?.entry_id) return String(this._diag.entry_id);
      if (this._entries.length) return String(this._entries[0].entry_id || "");
      return "";
    }

    async _loadDiagnostics(silent = false) {
      if (!this._hass || typeof this._hass.callWS !== "function") return;
      if (!silent) {
        this._loading = true;
        this._render();
      }
      try {
        if (!this._entries.length) {
          const listRes = await this._hass.callWS({ type: "ev_cockpit/list_entries" });
          this._entries = Array.isArray(listRes?.entries) ? listRes.entries : [];
        }
        const entryId = this._resolveEntryId();
        const res = await this._hass.callWS({
          type: "ev_cockpit/admin_action",
          entry_id: entryId,
          action: "diagnostics",
        });
        this._diag = res?.diagnostics || null;
        this._errorMsg = "";
        if (this._diag?.geo_refresh_running) {
          this._ensurePoll();
        } else {
          this._stopPoll();
        }
      } catch (err) {
        this._errorMsg = String(err?.message || err?.code || "Fehler beim Laden der Diagnose-Daten");
      } finally {
        this._loading = false;
        this._render();
      }
    }

    async _runAction(actionKey) {
      if (!this._hass || typeof this._hass.callWS !== "function" || this._busyAction) return;
      const entryId = this._resolveEntryId();
      this._busyAction = actionKey;
      this._statusMsg = "";
      this._errorMsg = "";
      this._render();

      try {
        if (actionKey === "force_names") {
          const res = await this._hass.callWS({
            type: "ev_cockpit/refresh_trip_names",
            entry_id: entryId,
            force: true,
            clear_cpo_cache: true,
            include_manual: Boolean(this._includeManual),
          });
          this._statusTone = "ok";
          this._statusMsg = res?.running
            ? "Neubenennung gestartet (läuft im Hintergrund)..."
            : `Namen aus Cache aktualisiert (${Number(res?.updated_cached || 0)} Fahrten).`;
          await this._loadDiagnostics(true);
          if (res?.running || this._diag?.geo_refresh_running) this._ensurePoll();
        } else if (actionKey === "recalc") {
          const res = await this._hass.callWS({
            type: "ev_cockpit/admin_action",
            entry_id: entryId,
            action: "recalculate_history",
            days: 10,
          });
          this._diag = res?.diagnostics || this._diag;
          const r = res?.result || {};
          this._statusTone = "ok";
          this._statusMsg = `Neuberechnung fertig: ${r.upgraded_trips || 0} Fahrten, ${r.upgraded_charges || 0} Ladungen, +${r.backfilled_trips || 0} aus Verlauf.`;
        } else if (actionKey === "weather") {
          const res = await this._hass.callWS({
            type: "ev_cockpit/backfill_weather",
            entry_id: entryId,
            force: true,
          });
          this._statusTone = "ok";
          this._statusMsg = `Wetter-Backfill abgeschlossen: ${res?.updated || 0} Fahrten aktualisiert.`;
          await this._loadDiagnostics(true);
        } else if (actionKey === "clear_cache") {
          const res = await this._hass.callWS({
            type: "ev_cockpit/admin_action",
            entry_id: entryId,
            action: "clear_caches",
          });
          this._diag = res?.diagnostics || this._diag;
          const r = res?.result || {};
          this._statusTone = "ok";
          this._statusMsg = `Caches geleert: CPO ${r.cpo_cleared || 0}, Geo ${r.geo_cleared || 0}, Reichweitenkarte ${r.range_cleared || 0}.`;
        } else if (actionKey === "copy_planner_log") {
          const dataRes = await this._hass.callWS({
            type: "ev_cockpit/get_data",
            entry_id: entryId,
          });
          const logArr = Array.isArray(dataRes?.charge_planner_log) ? dataRes.charge_planner_log : [];
          await copyToClipboard(JSON.stringify(logArr, null, 2));
          this._statusTone = "ok";
          this._statusMsg = `Ladeplaner-Log kopiert (${logArr.length} Einträge).`;
        } else if (actionKey === "clear_planner_log") {
          await this._hass.callWS({
            type: "ev_cockpit/clear_charge_planner_log",
            entry_id: entryId,
          });
          this._statusTone = "ok";
          this._statusMsg = "Ladeplaner-Log geleert.";
          await this._loadDiagnostics(true);
        } else if (actionKey === "copy_diag") {
          const res = await this._hass.callWS({
            type: "ev_cockpit/admin_action",
            entry_id: entryId,
            action: "diagnostics",
          });
          this._diag = res?.diagnostics || this._diag;
          await copyToClipboard(JSON.stringify(this._diag || {}, null, 2));
          this._statusTone = "ok";
          this._statusMsg = "Diagnose-JSON in Zwischenablage kopiert.";
        }
      } catch (err) {
        this._statusTone = "err";
        this._statusMsg = `Aktion fehlgeschlagen: ${String(err?.message || err?.code || err)}`;
      } finally {
        this._busyAction = "";
        this._render();
      }
    }

    _render() {
      const root = this.shadowRoot;
      if (!root) return;

      const d = this._diag || {};
      const cv = d.code_versions || {};
      const sv = d.stored_versions || {};
      const cnt = d.counts || {};
      const running = Boolean(d.geo_refresh_running);
      const charges = Array.isArray(d.recent_charges) ? d.recent_charges : [];
      const vehTitle = this._config.title || (d.vehicle_name ? `${d.vehicle_name} · Admin` : "EV Cockpit Admin & Diagnose");
      const entryOpts = this._entries.length > 1
        ? `<select class="entry-sel" id="adm-entry-sel">${this._entries
            .map(
              (e) =>
                `<option value="${escHtml(e.entry_id)}" ${
                  this._resolveEntryId() === e.entry_id ? "selected" : ""
                }>${escHtml(e.title || e.entry_id)}</option>`
            )
            .join("")}</select>`
        : "";

      const chargeRows = charges.length
        ? charges
            .map((ch) => {
              const gps = ch.lat != null && ch.lon != null ? `${Number(ch.lat).toFixed(4)}, ${Number(ch.lon).toFixed(4)}` : "–";
              const flags = [ch.isHome ? "Zuhause" : "", ch.locationManual ? "Manuell" : "", ch.energySource || ""]
                .filter(Boolean)
                .join(" · ");
              return `
                <tr>
                  <td>${escHtml(ch.date)}<br><span class="mut">${escHtml(ch.time)} · ${escHtml(ch.type)}</span></td>
                  <td><strong>${escHtml(ch.location || "–")}</strong><br><span class="mut">${escHtml(ch.cpo ? `CPO: ${ch.cpo}` : "kein CPO")}</span></td>
                  <td>${escHtml(ch.stationAddress || "–")}<br><span class="mut">${escHtml(gps)}${flags ? ` · ${escHtml(flags)}` : ""}</span></td>
                </tr>
              `;
            })
            .join("")
        : `<tr><td colspan="3" class="mut">Keine Ladevorgänge vorhanden.</td></tr>`;

      root.innerHTML = `
        <style>
          :host { display: block; }
          ha-card {
            padding: 14px 16px;
            border-radius: var(--ha-card-border-radius, 14px);
            background: var(--card-background-color, var(--ha-card-background, #1c1c1e));
            color: var(--primary-text-color);
          }
          .head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
          .head-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
          .ico-badge {
            width: 34px; height: 34px; border-radius: 10px; flex-shrink: 0;
            display: inline-flex; align-items: center; justify-content: center;
            background: rgba(16, 185, 129, 0.14); color: #10b981;
          }
          .title { font-size: 15px; font-weight: 700; line-height: 1.25; }
          .sub { font-size: 11.5px; color: var(--secondary-text-color); margin-top: 2px; }
          .head-right { display: flex; align-items: center; gap: 6px; }
          .pill {
            display: inline-flex; align-items: center; gap: 5px;
            padding: 3px 9px; border-radius: 999px; font-size: 11px; font-weight: 700;
            background: rgba(16, 185, 129, 0.14); color: #10b981;
          }
          .pill.warn { background: rgba(245, 158, 11, 0.16); color: #f59e0b; }
          .icon-btn {
            border: 1px solid var(--divider-color, rgba(128,128,128,0.28));
            background: transparent; color: var(--primary-text-color);
            border-radius: 9px; width: 32px; height: 32px; cursor: pointer;
            display: inline-flex; align-items: center; justify-content: center;
          }
          .icon-btn:hover { background: rgba(128, 128, 128, 0.12); }
          .entry-sel {
            padding: 4px 8px; border-radius: 8px; font: inherit; font-size: 11.5px;
            background: var(--card-background-color); color: var(--primary-text-color);
            border: 1px solid var(--divider-color, rgba(128,128,128,0.28));
          }
          .meta-row {
            margin-top: 10px; display: flex; flex-wrap: wrap; gap: 6px;
            font-size: 11px; color: var(--secondary-text-color);
          }
          .chip {
            padding: 3px 8px; border-radius: 8px;
            background: rgba(128, 128, 128, 0.10);
            border: 1px solid var(--divider-color, rgba(128,128,128,0.18));
            font-variant-numeric: tabular-nums;
          }
          .opt-row {
            margin-top: 10px; display: flex; align-items: center; gap: 8px;
            font-size: 12px; color: var(--secondary-text-color); cursor: pointer; user-select: none;
          }
          .grid {
            margin-top: 10px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px;
          }
          @media (max-width: 480px) { .grid { grid-template-columns: minmax(0, 1fr); } }
          .act-btn {
            display: inline-flex; align-items: center; justify-content: flex-start; gap: 8px;
            padding: 9px 11px; border-radius: 10px; cursor: pointer;
            border: 1px solid var(--divider-color, rgba(128,128,128,0.28));
            background: rgba(128, 128, 128, 0.08); color: var(--primary-text-color);
            font: inherit; font-size: 12px; font-weight: 600; text-align: left;
            transition: background 0.15s ease, border-color 0.15s ease;
          }
          .act-btn:hover:not(:disabled) {
            background: rgba(16, 185, 129, 0.12);
            border-color: rgba(16, 185, 129, 0.45);
          }
          .act-btn.primary {
            background: rgba(16, 185, 129, 0.16);
            border-color: rgba(16, 185, 129, 0.48);
          }
          .act-btn:disabled { opacity: 0.55; cursor: wait; }
          .act-btn ha-icon { --mdc-icon-size: 17px; color: #10b981; flex-shrink: 0; }
          .log-pair { display: flex; gap: 6px; }
          .log-pair .act-btn:first-child { flex: 1; }
          .log-pair .act-btn.danger-mini { width: 38px; justify-content: center; padding: 9px 0; }
          .log-pair .act-btn.danger-mini ha-icon { color: #ef4444; }
          .status {
            margin-top: 10px; padding: 8px 10px; border-radius: 9px; font-size: 11.5px;
            background: rgba(16, 185, 129, 0.12); color: var(--primary-text-color);
            border: 1px solid rgba(16, 185, 129, 0.35);
          }
          .status.err {
            background: rgba(239, 68, 68, 0.12);
            border-color: rgba(239, 68, 68, 0.4);
          }
          details { margin-top: 12px; }
          summary {
            cursor: pointer; font-size: 12px; font-weight: 600;
            color: var(--secondary-text-color); user-select: none;
          }
          .tbl-wrap { margin-top: 8px; overflow-x: auto; }
          table { width: 100%; border-collapse: collapse; font-size: 11px; }
          th, td {
            text-align: left; padding: 6px 6px; vertical-align: top;
            border-bottom: 1px solid var(--divider-color, rgba(128,128,128,0.2));
          }
          th { color: var(--secondary-text-color); font-weight: 600; }
          .mut { color: var(--secondary-text-color); font-size: 10px; }
        </style>
        <ha-card>
          <div class="head">
            <div class="head-left">
              <span class="ico-badge"><ha-icon icon="mdi:wrench-cog-outline"></ha-icon></span>
              <div>
                <div class="title">${escHtml(vehTitle)}</div>
                <div class="sub">v${escHtml(cv.version || "–")} · Store ${escHtml(sv.migrated_version || "–")}</div>
              </div>
            </div>
            <div class="head-right">
              ${entryOpts}
              ${running ? `<span class="pill warn"><ha-icon icon="mdi:sync" style="--mdc-icon-size:13px;"></ha-icon>Läuft</span>` : `<span class="pill">Bereit</span>`}
              <button class="icon-btn" id="adm-reload" type="button" title="Aktualisieren">
                <ha-icon icon="mdi:refresh" style="--mdc-icon-size:17px;"></ha-icon>
              </button>
            </div>
          </div>

          <div class="meta-row">
            <span class="chip">Calc v${escHtml(sv.calc_engine ?? "–")}/${escHtml(cv.calc_engine ?? "–")}</span>
            <span class="chip">Trips ${escHtml(cnt.trips ?? 0)} (Nam v${escHtml(sv.trip_naming ?? "–")}/${escHtml(cv.trip_naming ?? "–")})</span>
            <span class="chip">Ladungen ${escHtml(cnt.charges ?? 0)} (Nam v${escHtml(sv.charge_naming ?? "–")}/${escHtml(cv.charge_naming ?? "–")})</span>
            <span class="chip">Cache CPO ${escHtml(cnt.cpo_cache ?? 0)} · Geo ${escHtml(cnt.geo_cache ?? 0)}</span>
          </div>

          <label class="opt-row">
            <input type="checkbox" id="adm-include-manual" ${this._includeManual ? "checked" : ""} />
            <span>Auch manuell benannte Orte überschreiben</span>
          </label>

          <div class="grid">
            <button type="button" class="act-btn primary" id="adm-btn-names" ${this._busyAction ? "disabled" : ""}>
              <ha-icon icon="mdi:map-marker-path"></ha-icon>
              <span>${this._busyAction === "force_names" ? "Starte Neubenennung..." : "Alle Namen erzwingen"}</span>
            </button>
            <button type="button" class="act-btn" id="adm-btn-recalc" ${this._busyAction ? "disabled" : ""}>
              <ha-icon icon="mdi:calculator-variant-outline"></ha-icon>
              <span>${this._busyAction === "recalc" ? "Berechne neu..." : "Verbrauch & Scores neu"}</span>
            </button>
            <button type="button" class="act-btn" id="adm-btn-weather" ${this._busyAction ? "disabled" : ""}>
              <ha-icon icon="mdi:weather-partly-rainy"></ha-icon>
              <span>${this._busyAction === "weather" ? "Lade Wetter..." : "Wetter nachladen"}</span>
            </button>
            <button type="button" class="act-btn" id="adm-btn-cache" ${this._busyAction ? "disabled" : ""}>
              <ha-icon icon="mdi:broom"></ha-icon>
              <span>${this._busyAction === "clear_cache" ? "Leere Caches..." : "CPO- & Geo-Cache leeren"}</span>
            </button>
            <div class="log-pair">
              <button type="button" class="act-btn" id="adm-btn-log" ${this._busyAction ? "disabled" : ""}>
                <ha-icon icon="mdi:clipboard-text-outline"></ha-icon>
                <span>Ladeplaner-Log (${escHtml(cnt.planner_log ?? 0)})</span>
              </button>
              <button type="button" class="act-btn danger-mini" id="adm-btn-log-clr" title="Ladeplaner-Log leeren" ${this._busyAction ? "disabled" : ""}>
                <ha-icon icon="mdi:delete-outline"></ha-icon>
              </button>
            </div>
            <button type="button" class="act-btn" id="adm-btn-diag" ${this._busyAction ? "disabled" : ""}>
              <ha-icon icon="mdi:code-json"></ha-icon>
              <span>Diagnose-JSON kopieren</span>
            </button>
          </div>

          ${this._errorMsg ? `<div class="status err">${escHtml(this._errorMsg)}</div>` : ""}
          ${this._statusMsg ? `<div class="status ${this._statusTone === "err" ? "err" : ""}">${escHtml(this._statusMsg)}</div>` : ""}

          <details id="adm-details" ${this._detailsOpen ? "open" : ""}>
            <summary>Letzte ${charges.length} Ladevorgänge (Namen, CPO, Adresse &amp; GPS prüfen)</summary>
            <div class="tbl-wrap">
              <table>
                <thead><tr><th>Zeit</th><th>Name / CPO</th><th>Adresse / GPS</th></tr></thead>
                <tbody>${chargeRows}</tbody>
              </table>
            </div>
          </details>
        </ha-card>
      `;

      const bind = (id, fn) => {
        const el = root.getElementById(id);
        if (el) el.addEventListener("click", fn);
      };
      bind("adm-reload", () => this._loadDiagnostics());
      bind("adm-btn-names", () => this._runAction("force_names"));
      bind("adm-btn-recalc", () => this._runAction("recalc"));
      bind("adm-btn-weather", () => this._runAction("weather"));
      bind("adm-btn-cache", () => this._runAction("clear_cache"));
      bind("adm-btn-log", () => this._runAction("copy_planner_log"));
      bind("adm-btn-log-clr", () => this._runAction("clear_planner_log"));
      bind("adm-btn-diag", () => this._runAction("copy_diag"));

      const manChk = root.getElementById("adm-include-manual");
      if (manChk) {
        manChk.addEventListener("change", () => {
          this._includeManual = Boolean(manChk.checked);
        });
      }
      const detEl = root.getElementById("adm-details");
      if (detEl) {
        detEl.addEventListener("toggle", () => {
          this._detailsOpen = Boolean(detEl.open);
        });
      }
      const entrySel = root.getElementById("adm-entry-sel");
      if (entrySel) {
        entrySel.addEventListener("change", () => {
          this._config = { ...this._config, entry_id: entrySel.value };
          this._loadDiagnostics();
        });
      }
    }
  }

  if (!customElements.get(ADMIN_EDITOR_TAG)) {
    customElements.define(ADMIN_EDITOR_TAG, EvCockpitAdminCardEditor);
  }
  if (!customElements.get(ADMIN_CARD_TAG)) {
    customElements.define(ADMIN_CARD_TAG, EvCockpitAdminCard);
  }

  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === ADMIN_CARD_TAG)) {
    window.customCards.push({
      type: ADMIN_CARD_TAG,
      name: "EV Cockpit Admin & Diagnose",
      description: "Admin-Karte für erzwungene Neubenennung, Neuberechnung, Cache-Reset und Diagnose-Logs.",
      preview: false,
    });
  }
})();
