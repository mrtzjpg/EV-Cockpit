import { EDITOR_SENSOR_KEYS, EDITOR_SENSOR_KEY_SET } from "../constants.js";
import { normalizeTilesConfig } from "../helpers/tiles.js";

export const EditorRenderMixin = (Base) => class extends Base {

  _buildEditor() {
    this._lastLocaleKey = "";
    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          color: var(--primary-text-color, #1f2937);
          font-family: var(--paper-font-body1_-_font-family, system-ui, sans-serif);
        }
        .hidden { display: none !important; }

        .ed-tabs {
          display: flex;
          gap: 6px;
          padding: 4px;
          border-radius: 12px;
          background: var(--secondary-background-color, rgba(127,127,127,0.12));
          border: 1px solid var(--divider-color, rgba(127,127,127,0.2));
          margin-bottom: 14px;
        }
        .ed-tab {
          flex: 1;
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 6px;
          padding: 9px 10px;
          border: none;
          border-radius: 9px;
          background: transparent;
          color: var(--secondary-text-color, #6b7280);
          font: inherit;
          font-size: 13px;
          font-weight: 600;
          cursor: pointer;
          transition: background 0.16s ease, color 0.16s ease;
        }
        .ed-tab ha-icon { --mdc-icon-size: 17px; }
        .ed-tab.active {
          background: var(--primary-color, #03a9f4);
          color: var(--text-primary-color, #ffffff);
        }

        .ed-section {
          display: flex;
          flex-direction: column;
          gap: 12px;
        }

        .ed-card {
          background: var(--card-background-color, #ffffff);
          border: 1px solid var(--divider-color, rgba(127,127,127,0.22));
          border-radius: 14px;
          padding: 12px 14px;
          display: flex;
          flex-direction: column;
          gap: 10px;
        }
        .ed-row {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 10px;
          flex-wrap: wrap;
        }
        .ed-lbl {
          font-size: 12.5px;
          font-weight: 600;
          color: var(--primary-text-color);
        }
        .ed-kicker {
          font-size: 11px;
          font-weight: 700;
          text-transform: uppercase;
          letter-spacing: 0.05em;
          color: var(--secondary-text-color, #6b7280);
        }

        .ed-action-btn {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 6px;
          padding: 7px 11px;
          border-radius: 10px;
          border: 1px solid color-mix(in srgb, var(--primary-color, #03a9f4) 45%, transparent);
          background: color-mix(in srgb, var(--primary-color, #03a9f4) 12%, transparent);
          color: var(--primary-color, #03a9f4);
          font: inherit;
          font-size: 12px;
          font-weight: 600;
          cursor: pointer;
          transition: background 0.15s ease, opacity 0.15s ease;
        }
        .ed-action-btn:hover { background: color-mix(in srgb, var(--primary-color, #03a9f4) 20%, transparent); }
        .ed-action-btn:disabled { opacity: 0.55; cursor: wait; }
        .ed-action-btn ha-icon { --mdc-icon-size: 16px; }
        .ed-action-btn.ghost {
          border-color: var(--divider-color, rgba(127,127,127,0.28));
          background: var(--secondary-background-color, rgba(127,127,127,0.08));
          color: var(--primary-text-color);
        }
        @keyframes edSpin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
        .ed-spin { animation: edSpin 0.9s linear infinite; }

        .ed-rescan-status {
          font-size: 11.5px;
          font-weight: 600;
          color: var(--success-color, #16a34a);
          padding: 6px 10px;
          border-radius: 8px;
          background: color-mix(in srgb, var(--success-color, #16a34a) 12%, transparent);
        }
        .ed-rescan-status.is-err {
          color: var(--error-color, #dc2626);
          background: color-mix(in srgb, var(--error-color, #dc2626) 12%, transparent);
        }

        .ed-sensors-list {
          display: flex;
          flex-direction: column;
          gap: 6px;
          padding-top: 6px;
          border-top: 1px solid var(--divider-color, rgba(127,127,127,0.16));
        }
        .ed-sensor-row {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding: 6px 8px;
          border-radius: 9px;
          background: var(--secondary-background-color, rgba(127,127,127,0.08));
        }
        .ed-sensor-main {
          display: flex;
          flex-direction: column;
          gap: 2px;
          min-width: 0;
        }
        .ed-sensor-lbl {
          font-size: 12px;
          font-weight: 600;
          color: var(--primary-text-color);
        }
        .ed-sensor-eid {
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
          font-size: 11px;
          color: var(--secondary-text-color, #6b7280);
          white-space: normal;
          word-break: break-all;
          font-size: 10.5px;
          line-height: 1.2;
        }
        .ed-src-badge {
          font-size: 10.5px;
          font-weight: 700;
          padding: 2px 8px;
          border-radius: 999px;
          flex-shrink: 0;
        }
        .ed-src-badge.is-integration { background: rgba(22, 163, 74, 0.16); color: #16a34a; }
        .ed-src-badge.is-helper { background: rgba(139, 92, 246, 0.16); color: #8b5cf6; }
        .ed-src-badge.is-auto { background: rgba(3, 169, 244, 0.16); color: #0284c7; }
        .ed-src-badge.is-manual { background: rgba(245, 158, 11, 0.18); color: #d97706; }

        .ed-sensor-missing-chips {
          display: flex;
          flex-wrap: wrap;
          gap: 5px;
        }
        .ed-miss-chip {
          font-size: 10.5px;
          padding: 2px 7px;
          border-radius: 999px;
          background: var(--secondary-background-color, rgba(127,127,127,0.12));
          color: var(--secondary-text-color, #6b7280);
        }

        .ed-guide-body {
          display: flex;
          flex-direction: column;
          gap: 8px;
          padding-top: 6px;
          border-top: 1px solid var(--divider-color, rgba(127,127,127,0.16));
        }
        .ed-guide-item {
          display: flex;
          flex-direction: column;
          gap: 3px;
          padding: 8px 10px;
          border-radius: 10px;
          background: var(--secondary-background-color, rgba(127,127,127,0.08));
          font-size: 11.5px;
          line-height: 1.45;
          color: var(--secondary-text-color, #6b7280);
        }
        .ed-guide-item b { color: var(--primary-text-color); }
        .ed-guide-item code {
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
          font-size: 11px;
          padding: 1px 4px;
          border-radius: 4px;
          background: rgba(127,127,127,0.16);
          color: var(--primary-text-color);
        }

        .ed-pill-group {
          display: inline-flex;
          gap: 4px;
          padding: 3px;
          border-radius: 10px;
          background: var(--secondary-background-color, rgba(127,127,127,0.12));
        }
        .ed-pill {
          padding: 5px 10px;
          border: none;
          border-radius: 7px;
          background: transparent;
          color: var(--secondary-text-color, #6b7280);
          font: inherit;
          font-size: 12px;
          font-weight: 600;
          cursor: pointer;
        }
        .ed-pill.sm { padding: 4px 8px; font-size: 11.5px; }
        .ed-pill.active {
          background: var(--primary-color, #03a9f4);
          color: var(--text-primary-color, #ffffff);
        }

        .pv-grid {
          display: grid;
          grid-template-columns: repeat(4, minmax(0, 1fr));
          grid-auto-rows: 34px;
          grid-auto-flow: dense;
          gap: 6px;
          padding: 8px;
          border-radius: 12px;
          background: var(--secondary-background-color, rgba(127,127,127,0.10));
        }
        .pv-grid.is-dock-left {
          grid-template-columns: minmax(0, 3.2fr) repeat(4, minmax(0, 1fr));
        }
        .pv-grid.is-dock-left .pv-hero {
          grid-column: 1;
          grid-row: 1 / span var(--ed-hero-rows, 4);
        }
        .pv-grid.is-dock-left .pv-tile:not(.pv-hero)[data-size="4x1"],
        .pv-grid.is-dock-left .pv-tile:not(.pv-hero)[data-size="4x2"] {
          grid-column: 2 / span 4;
        }
        .pv-grid.is-dock-right {
          grid-template-columns: repeat(4, minmax(0, 1fr)) minmax(0, 3.2fr);
        }
        .pv-grid.is-dock-right .pv-hero {
          grid-column: 5;
          grid-row: 1 / span var(--ed-hero-rows, 4);
        }
        .pv-grid.is-dock-right .pv-tile:not(.pv-hero)[data-size="4x1"],
        .pv-grid.is-dock-right .pv-tile:not(.pv-hero)[data-size="4x2"] {
          grid-column: 1 / span 4;
        }

        .pv-tile {
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 5px;
          min-height: 34px;
          padding: 6px 8px;
          border-radius: 9px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.24));
          background: var(--card-background-color, #ffffff);
          color: var(--primary-text-color);
          font: inherit;
          font-size: 11px;
          font-weight: 600;
          cursor: pointer;
          box-sizing: border-box;
          overflow: hidden;
        }
        .pv-tile ha-icon { --mdc-icon-size: 15px; flex-shrink: 0; color: var(--primary-color, #03a9f4); }
        .pv-tile span { white-space: normal; line-height: 1.12; font-size: 10px; text-align: center; overflow-wrap: break-word; }
        .pv-tile[data-size="1x1"] { grid-column: span 1; grid-row: span 1; padding: 4px; }
        .pv-tile[data-size="1x1"] span { display: none; }
        .pv-tile[data-size="1x1"] ha-icon { --mdc-icon-size: 17px; }
        .pv-tile[data-size="2x1"] { grid-column: span 2; grid-row: span 1; }
        .pv-tile[data-size="2x2"] { grid-column: span 2; grid-row: span 2; }
        .pv-tile[data-size="4x1"] { grid-column: span 4; grid-row: span 1; }
        .pv-tile[data-size="4x2"] { grid-column: span 4; grid-row: span 2; }
        .pv-tile.pv-hero { min-height: 0; }
        .pv-tile.pv-hi {
          border-color: var(--primary-color, #03a9f4);
          box-shadow: 0 0 0 1px var(--primary-color, #03a9f4);
        }

        .tile-list {
          display: flex;
          flex-direction: column;
          gap: 8px;
        }
        .tile-item {
          display: flex;
          flex-direction: column;
          gap: 8px;
          padding: 10px 12px;
          border-radius: 12px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.22));
          background: var(--card-background-color, #ffffff);
          transition: border-color 0.15s ease, opacity 0.15s ease, transform 0.15s ease;
        }
        .tile-item.is-hidden { opacity: 0.55; }
        .tile-item.is-unavailable {
          opacity: 0.42;
          filter: grayscale(1);
          background: var(--secondary-background-color, rgba(127,127,127,0.08));
          border-style: dashed;
        }
        .tile-item.is-unavailable .ti-drag { cursor: not-allowed; }
        .ed-missing-badge {
          font-size: 10.5px;
          font-weight: 600;
          padding: 2px 7px;
          border-radius: 999px;
          background: rgba(127, 127, 127, 0.22);
          color: var(--secondary-text-color, #6b7280);
        }
        .ed-select {
          padding: 6px 10px;
          border-radius: 9px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.28));
          background: var(--secondary-background-color, rgba(127,127,127,0.1));
          color: var(--primary-text-color);
          font: inherit;
          font-size: 12.5px;
          font-weight: 600;
          max-width: 220px;
        }
        .tile-item.is-hi { border-color: var(--primary-color, #03a9f4); }
        .tile-item.is-dragging { opacity: 0.45; }
        .tile-item.is-drag-over {
          border-color: var(--primary-color, #03a9f4);
          box-shadow: 0 -2px 0 0 var(--primary-color, #03a9f4);
        }

        .ti-top {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
        }
        .ti-left {
          display: flex;
          align-items: center;
          gap: 8px;
          min-width: 0;
        }
        .ti-drag {
          display: inline-flex;
          color: var(--secondary-text-color, #6b7280);
          cursor: grab;
        }
        .ti-drag ha-icon { --mdc-icon-size: 18px; }
        .ti-ico {
          width: 28px;
          height: 28px;
          border-radius: 8px;
          display: inline-flex;
          align-items: center;
          justify-content: center;
          background: var(--secondary-background-color, rgba(127,127,127,0.12));
          color: var(--primary-color, #03a9f4);
          flex-shrink: 0;
        }
        .ti-ico ha-icon { --mdc-icon-size: 17px; }
        .ti-name-wrap {
          display: flex;
          align-items: center;
          gap: 6px;
          flex-wrap: wrap;
          min-width: 0;
        }
        .ti-name {
          font-size: 13.5px;
          font-weight: 600;
        }
        .ed-dock-badge {
          font-size: 10.5px;
          font-weight: 600;
          padding: 2px 7px;
          border-radius: 999px;
          background: var(--secondary-background-color, rgba(127,127,127,0.16));
          color: var(--secondary-text-color);
        }

        .ti-moves {
          display: flex;
          align-items: center;
          gap: 4px;
          flex-shrink: 0;
        }
        .ti-icon-btn {
          width: 30px;
          height: 30px;
          border-radius: 8px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.2));
          background: var(--secondary-background-color, rgba(127,127,127,0.08));
          color: var(--primary-text-color);
          display: inline-flex;
          align-items: center;
          justify-content: center;
          cursor: pointer;
        }
        .ti-icon-btn:disabled { opacity: 0.3; cursor: default; }
        .ti-icon-btn.is-vis { color: var(--primary-color, #03a9f4); }
        .ti-icon-btn ha-icon { --mdc-icon-size: 16px; }

        .ti-sizes {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding-top: 6px;
          border-top: 1px solid var(--divider-color, rgba(127,127,127,0.14));
        }
        .ti-size-lbl {
          font-size: 11.5px;
          color: var(--secondary-text-color, #6b7280);
          font-weight: 600;
        }

        .ed-reset-btn {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 6px;
          padding: 8px 12px;
          border-radius: 10px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.24));
          background: transparent;
          color: var(--secondary-text-color);
          font: inherit;
          font-size: 12px;
          font-weight: 600;
          cursor: pointer;
        }
        .ed-reset-btn:hover { color: var(--primary-text-color); }
        .ed-reset-btn ha-icon { --mdc-icon-size: 15px; }
        .ed-hint {
          font-size: 11.5px;
          color: var(--secondary-text-color, #6b7280);
          line-height: 1.4;
        }
        .ed-empty {
          grid-column: 1 / -1;
          text-align: center;
          font-size: 12px;
          color: var(--secondary-text-color);
          padding: 12px;
        }

        .ed-theme-grid {
          display: grid;
          grid-template-columns: repeat(2, minmax(0, 1fr));
          gap: 8px;
        }
        .ed-theme-card {
          display: flex;
          flex-direction: column;
          gap: 4px;
          padding: 10px 11px;
          border-radius: 12px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.24));
          background: var(--secondary-background-color, rgba(127,127,127,0.08));
          cursor: pointer;
          transition: border-color 0.15s ease, background 0.15s ease;
        }
        .ed-theme-card:hover {
          border-color: var(--primary-color, #03a9f4);
        }
        .ed-theme-card.active {
          border-color: var(--primary-color, #03a9f4);
          background: color-mix(in srgb, var(--primary-color, #03a9f4) 12%, transparent);
          box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--primary-color, #03a9f4) 35%, transparent);
        }
        .ed-theme-card-top {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
        }
        .ed-theme-swatches {
          display: inline-flex;
          align-items: center;
          gap: 4px;
        }
        .ed-theme-dot {
          width: 14px;
          height: 14px;
          border-radius: 999px;
          border: 1px solid rgba(127, 127, 127, 0.35);
          box-sizing: border-box;
        }
        .ed-theme-del {
          border: none;
          background: transparent;
          color: var(--secondary-text-color, #6b7280);
          cursor: pointer;
          padding: 2px;
          display: inline-flex;
          align-items: center;
          justify-content: center;
          border-radius: 6px;
        }
        .ed-theme-del:hover { color: var(--error-color, #dc2626); }
        .ed-theme-del ha-icon { --mdc-icon-size: 15px; }
        .ed-theme-name {
          font-size: 12.5px;
          font-weight: 700;
          color: var(--primary-text-color);
          line-height: 1.2;
        }
        .ed-theme-meta {
          font-size: 10.5px;
          color: var(--secondary-text-color, #6b7280);
        }
        .ed-theme-actions {
          display: flex;
          flex-wrap: wrap;
          gap: 6px;
        }
        .ed-theme-import-box {
          display: flex;
          flex-direction: column;
          gap: 8px;
          padding-top: 8px;
          border-top: 1px solid var(--divider-color, rgba(127,127,127,0.18));
        }
        .ed-theme-textarea {
          width: 100%;
          min-height: 88px;
          box-sizing: border-box;
          resize: vertical;
          padding: 8px 10px;
          border-radius: 10px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.28));
          background: var(--card-background-color, #ffffff);
          color: var(--primary-text-color);
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
          font-size: 11px;
        }
        .ed-theme-url-row {
          display: flex;
          align-items: center;
          gap: 6px;
        }
        .ed-theme-url-input {
          flex: 1;
          min-width: 0;
          padding: 7px 9px;
          border-radius: 9px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.28));
          background: var(--card-background-color, #ffffff);
          color: var(--primary-text-color);
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
          font-size: 11.5px;
        }
      </style>

      <div class="ed-tabs" id="ed-tabs">
        <button type="button" class="ed-tab active" data-tab="layout">
          <ha-icon icon="mdi:view-dashboard-edit-outline"></ha-icon>
          <span data-ed-i18n="ed_tab_layout">Kacheln & Layout</span>
        </button>
        <button type="button" class="ed-tab" data-tab="settings">
          <ha-icon icon="mdi:tune"></ha-icon>
          <span data-ed-i18n="ed_tab_settings">Sensoren & Design</span>
        </button>
      </div>

      <div class="ed-section" id="ed-pane-layout">
        <div class="ed-card hidden" id="ed-int-card">
          <div class="ed-row" id="ed-int-select-row">
            <span class="ed-lbl" data-ed-i18n="ed_vehicle">EV-Cockpit Fahrzeug</span>
            <select class="ed-select" id="ed-int-select"></select>
          </div>
          <div class="ed-row">
            <div class="ed-hint" id="ed-int-note" style="flex:1;min-width:140px;"></div>
            <button type="button" class="ed-action-btn hidden" id="ed-rescan-btn"></button>
          </div>
          <div class="ed-rescan-status hidden" id="ed-rescan-status"></div>
        </div>

        <div class="ed-card">
          <div class="ed-row">
            <span class="ed-lbl" data-ed-i18n="ed_orientation">Ausrichtung</span>
            <div class="ed-pill-group" id="ed-layout-pills">
              <button type="button" class="ed-pill" data-val="auto" data-ed-i18n="ed_auto">Auto</button>
              <button type="button" class="ed-pill" data-val="vertical" data-ed-i18n="ed_vertical">Hochkant</button>
              <button type="button" class="ed-pill" data-val="horizontal" data-ed-i18n="ed_horizontal">Quer</button>
            </div>
          </div>
          <div class="ed-row">
            <span class="ed-lbl">Fahrzeugstatus-Symbol</span>
            <div class="ed-pill-group" id="ed-rail-pills">
              <button type="button" class="ed-pill" data-val="always">Immer</button>
              <button type="button" class="ed-pill" data-val="only_active">Warnung</button>
              <button type="button" class="ed-pill" data-val="off">Aus</button>
            </div>
          </div>
          <div class="ed-row" id="ed-carstyle-row">
            <span class="ed-lbl">Fahrzeug-Symbol</span>
            <div class="ed-pill-group" id="ed-carstyle-pills">
              <button type="button" class="ed-pill sm" data-val="suv">SUV (5T)</button>
              <button type="button" class="ed-pill sm" data-val="sedan">Limousine</button>
              <button type="button" class="ed-pill sm" data-val="hatch">Kompakt</button>
              <button type="button" class="ed-pill sm" data-val="coupe">Coupé (2T)</button>
            </div>
          </div>
          <div class="ed-row" id="ed-carpos-row">
            <span class="ed-lbl" data-ed-i18n="ed_car_side">Fahrzeug (Querformat)</span>
            <div class="ed-pill-group" id="ed-carpos-pills">
              <button type="button" class="ed-pill" data-val="left" data-ed-i18n="ed_left">Links</button>
              <button type="button" class="ed-pill" data-val="right" data-ed-i18n="ed_right">Rechts</button>
              <button type="button" class="ed-pill" data-val="inline" data-ed-i18n="ed_inline">Frei im Raster</button>
            </div>
          </div>
        </div>

        <div class="ed-card">
          <div class="ed-row">
            <span class="ed-kicker" data-ed-i18n="ed_grid_preview">Raster-Vorschau</span>
            <span class="ed-hint" data-ed-i18n="ed_tap_highlight">Kachel antippen zum Hervorheben</span>
          </div>
          <div class="pv-grid" id="ed-preview-grid"></div>
        </div>

        <div class="ed-row">
          <span class="ed-kicker" data-ed-i18n="ed_tile_order">Kachel-Reihenfolge & Größe</span>
          <button type="button" class="ed-reset-btn" id="ed-reset-btn">
            <ha-icon icon="mdi:restore"></ha-icon>
            <span data-ed-i18n="ed_reset">Standard</span>
          </button>
        </div>
        <div class="tile-list" id="ed-tile-list"></div>
        <div class="ed-hint" data-ed-i18n-html="ed_hint_html"></div>
      </div>

      <div class="ed-section hidden" id="ed-pane-settings">
        <div class="ed-card" id="ed-sensors-card">
          <div class="ed-row">
            <span class="ed-lbl" id="ed-sensors-title"></span>
            <div style="display:flex;gap:6px;align-items:center;">
              <button type="button" class="ed-action-btn hidden" id="ed-rescan-btn-settings"></button>
              <button type="button" class="ed-action-btn ghost" id="ed-sensors-toggle"></button>
            </div>
          </div>
          <div class="ed-hint" id="ed-sensors-sub"></div>
          <div class="ed-rescan-status hidden" id="ed-rescan-note-settings"></div>
          <div class="ed-sensors-list hidden" id="ed-sensors-list"></div>
        </div>

        <div class="ed-card" id="ed-guide-card">
          <div class="ed-row">
            <span class="ed-lbl" id="ed-guide-title"></span>
            <div style="display:flex;gap:6px;align-items:center;">
              <button type="button" class="ed-action-btn ghost" id="ed-guide-toggle"></button>
            </div>
          </div>
          <div class="ed-hint" id="ed-guide-sub"></div>
          <div class="ed-guide-body hidden" id="ed-guide-body"></div>
          <div class="ed-row" style="justify-content:flex-start;">
            <button type="button" class="ed-action-btn" id="ed-open-int-btn"></button>
          </div>
        </div>

        <div class="ed-card" id="ed-themes-card">
          <div class="ed-row">
            <span class="ed-lbl" id="ed-themes-title"></span>
            <div class="ed-theme-actions">
              <button type="button" class="ed-action-btn" id="ed-theme-import-toggle">
                <ha-icon icon="mdi:import"></ha-icon>
                <span id="ed-theme-import-lbl"></span>
              </button>
              <button type="button" class="ed-action-btn ghost" id="ed-theme-export-btn">
                <ha-icon icon="mdi:export"></ha-icon>
                <span id="ed-theme-export-lbl"></span>
              </button>
              <button type="button" class="ed-action-btn ghost" id="ed-theme-tpl-btn">
                <ha-icon icon="mdi:content-copy"></ha-icon>
                <span id="ed-theme-tpl-lbl"></span>
              </button>
            </div>
          </div>
          <div class="ed-hint" id="ed-themes-sub"></div>
          <div class="ed-theme-grid" id="ed-theme-grid"></div>
          <div class="ed-row hidden" id="ed-theme-active-url-bar">
            <span class="ed-hint" id="ed-theme-active-url-txt" style="flex:1;min-width:120px;"></span>
            <button type="button" class="ed-action-btn ghost" id="ed-theme-clear-url"></button>
          </div>
          <div class="ed-rescan-status hidden" id="ed-theme-status"></div>
          <div class="ed-theme-import-box hidden" id="ed-theme-import-box">
            <div class="ed-theme-actions">
              <input type="file" id="ed-theme-file-input" accept=".json,.css,application/json,text/css" class="hidden" />
              <button type="button" class="ed-action-btn" id="ed-theme-file-btn">
                <ha-icon icon="mdi:file-upload-outline"></ha-icon>
                <span id="ed-theme-file-lbl"></span>
              </button>
            </div>
            <textarea class="ed-theme-textarea" id="ed-theme-paste-input"></textarea>
            <div class="ed-row" style="justify-content:flex-end;">
              <button type="button" class="ed-action-btn" id="ed-theme-paste-apply"></button>
            </div>
            <div class="ed-kicker" id="ed-theme-url-lbl"></div>
            <div class="ed-theme-url-row">
              <input type="text" class="ed-theme-url-input" id="ed-theme-url-input" />
              <button type="button" class="ed-action-btn ghost" id="ed-theme-url-btn"></button>
            </div>
            <div class="ed-hint" id="ed-theme-hint"></div>
          </div>
        </div>

        <ha-form id="ed-ha-form"></ha-form>
      </div>
    `;

    const root = this.shadowRoot;
    root.querySelectorAll("#ed-tabs .ed-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._activeTab = btn.dataset.tab;
        this._syncLayoutControls();
        if (this._activeTab === "settings") this._syncForm();
      });
    });

    root.querySelectorAll("#ed-layout-pills .ed-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._emitConfig({ ...this._config, layout: btn.dataset.val });
        this._syncLayoutControls();
        this._syncForm();
      });
    });
    root.querySelectorAll("#ed-rail-pills .ed-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._emitConfig({ ...this._config, status_rail_mode: btn.dataset.val });
        this._syncLayoutControls();
      });
    });
    root.querySelectorAll("#ed-carstyle-pills .ed-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._emitConfig({ ...this._config, status_rail_car_style: btn.dataset.val });
        this._syncLayoutControls();
      });
    });

    root.querySelectorAll("#ed-carpos-pills .ed-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._emitConfig({ ...this._config, car_position: btn.dataset.val });
        this._syncLayoutControls();
        this._syncForm();
      });
    });

    root.getElementById("ed-reset-btn").addEventListener("click", () => this._resetTiles());
    root.getElementById("ed-rescan-btn").addEventListener("click", () => this._rescanSensors());
    root.getElementById("ed-rescan-btn-settings").addEventListener("click", () => this._rescanSensors());
    root.getElementById("ed-sensors-toggle").addEventListener("click", () => {
      this._sensorsListOpen = !this._sensorsListOpen;
      this._syncForm();
    });
    root.getElementById("ed-guide-toggle").addEventListener("click", () => {
      this._guideOpen = !this._guideOpen;
      this._syncForm();
    });
    root.getElementById("ed-open-int-btn").addEventListener("click", () => this._openIntegrationConfig());
    if (typeof this._bindThemeCardEvents === "function") this._bindThemeCardEvents(root);

    root.getElementById("ed-int-select").addEventListener("change", (e) => {
      const entryId = e.target.value || "";
      const entry = this._entries.find((x) => x.entry_id === entryId);
      const next = {
        ...this._config,
        entry_id: entryId,
      };
      if (entry?.vehicle_device_id) {
        next.device_id = entry.vehicle_device_id;
      }
      this._rescanNote = "";
      this._emitConfig(next);
      this._syncLayoutControls();
      this._syncForm();
    });

    const form = root.getElementById("ed-ha-form");
    form.addEventListener("value-changed", (ev) => {
      const val = ev.detail?.value;
      if (!val || typeof val !== "object") return;
      const resolved = this._getResolvedSensors(false);
      const next = { ...this._config };

      for (const [k, v] of Object.entries(val)) {
        if (EDITOR_SENSOR_KEY_SET.has(k)) {
          const cleanV = String(v || "").trim();
          const autoEid = resolved[k]?.auto_entity_id || "";
          if (!cleanV || cleanV === autoEid) {
            delete next[k];
          } else {
            next[k] = cleanV;
          }
        } else {
          next[k] = v;
        }
      }
      // Also handle sensor fields explicitly cleared via HA's clear button (absent from val)
      for (const k of EDITOR_SENSOR_KEYS) {
        if (this._config[k] && (!Object.prototype.hasOwnProperty.call(val, k) || !val[k])) {
          delete next[k];
        }
      }

      if (this._config.tiles && !val.tiles) {
        next.tiles = this._config.tiles;
      }
      if (next.tiles && (val.show_actions !== this._config.show_actions || val.show_location !== this._config.show_location)) {
        next.tiles = normalizeTilesConfig(next).map((t) => {
          if ((t.id === "climate" || t.id === "charge") && val.show_actions !== this._config.show_actions) {
            return { ...t, visible: val.show_actions !== false };
          }
          if (t.id === "location" && val.show_location !== this._config.show_location) {
            return { ...t, visible: val.show_location !== false };
          }
          return t;
        });
      }
      this._emitConfig(next);
      this._syncLayoutControls();
      this._syncForm();
    });

    this._built = true;
  }
};
