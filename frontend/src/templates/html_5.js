export const DomHtml5Mixin = (Base) => class extends Base {
  _domHtmlPart5() {
    return `
          <!-- SHEET: ADMIN EINSTELLUNGEN -->
          <dialog class="ev-sheet" id="sheet-settings">
            <div class="sheet-box set-sheet-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:cog-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" id="set-title" data-i18n="set_sheet_title">Einstellungen</div>
                    <div class="sheet-sub" id="set-sub" data-i18n="set_sheet_sub">Admin · Fahrzeug &amp; Integration</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-settings" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>

              <div class="set-search-wrap">
                <ha-icon icon="mdi:magnify" class="set-search-ico"></ha-icon>
                <input type="search" class="set-search-inp" id="set-search-input" data-i18n-ph="set_search_ph" placeholder="Einstellung suchen…" autocomplete="off" />
                <button type="button" class="set-search-clear hidden" id="set-search-clear" aria-label="Clear">
                  <ha-icon icon="mdi:close-circle"></ha-icon>
                </button>
              </div>

              <div class="set-toast hidden" id="set-toast"></div>
              <div class="set-state-box hidden" id="set-loading">
                <ha-icon icon="mdi:loading" class="set-spin"></ha-icon>
                <span data-i18n="set_loading">Einstellungen werden geladen…</span>
              </div>
              <div class="set-state-box is-err hidden" id="set-error-box">
                <ha-icon icon="mdi:alert-circle-outline"></ha-icon>
                <span id="set-error-text"></span>
              </div>

              <div id="set-home-view">
                <div class="set-cat-grid" id="set-cat-grid"></div>
                <div class="set-ha-footer">
                  <div class="set-ha-note" data-i18n="set_ha_note">Entitäts-Auswahl (Wallbox, EVCC, Wetter, GPS) liegt in der HA-Integration.</div>
                  <button type="button" class="set-ha-link clickable" id="set-open-ha-btn">
                    <ha-icon icon="mdi:open-in-new"></ha-icon>
                    <span data-i18n="set_open_ha">Sensoren &amp; Entitäten in HA öffnen</span>
                  </button>
                  <button type="button" class="set-ha-link clickable" id="set-whats-new-btn">
                    <ha-icon icon="mdi:bullhorn-variant-outline"></ha-icon>
                    <span data-i18n="wn_title">Was ist neu?</span>
                  </button>
                </div>
                <div class="set-diag-box">
                  <div class="set-diag-head">
                    <ha-icon icon="mdi:file-document-outline"></ha-icon>
                    <span data-i18n="set_diag_title">Diagnose-Export</span>
                  </div>
                  <div class="set-ha-note" data-i18n="set_diag_note">Anonymisiert · ohne Standort, Adressen, VIN oder API-Keys.</div>
                  <div class="set-diag-actions">
                    <button type="button" class="set-ha-link clickable" id="set-diag-download-btn">
                      <ha-icon icon="mdi:download"></ha-icon>
                      <span data-i18n="set_diag_download">JSON herunterladen</span>
                    </button>
                    <button type="button" class="set-ha-link clickable" id="set-diag-copy-btn">
                      <ha-icon icon="mdi:content-copy"></ha-icon>
                      <span data-i18n="set_diag_copy">Kopieren</span>
                    </button>
                  </div>
                </div>
              </div>

              <div id="set-detail-view" class="hidden">
                <button type="button" class="set-back-bar clickable" id="set-back-btn">
                  <ha-icon icon="mdi:chevron-left"></ha-icon>
                  <span data-i18n="set_back">Alle Bereiche</span>
                  <span class="set-back-cur" id="set-active-cat-lbl"></span>
                </button>
                <div class="set-profile-note hidden" id="set-profile-note">
                  <ha-icon icon="mdi:information-outline"></ha-icon>
                  <span data-i18n="set_profile_autofill">Profilwechsel übernimmt Kapazität, Gewicht, DC-kW &amp; Referenzen.</span>
                </div>
                <div class="set-fields-list" id="set-fields-list"></div>
                <div class="set-sensor-box hidden" id="set-sensors-card">
                  <div class="set-sensor-top">
                    <div class="set-sensor-info">
                      <span class="icon-badge"><ha-icon icon="mdi:radar"></ha-icon></span>
                      <div>
                        <div class="set-field-lbl" data-i18n="set_sensors_title">Fahrzeug-Sensoren</div>
                        <div class="set-field-desc" id="set-sensors-count">–</div>
                      </div>
                    </div>
                    <button type="button" class="subtle-toggle-btn clickable" id="set-rescan-btn">
                      <ha-icon icon="mdi:magnify-scan"></ha-icon>
                      <span data-i18n="set_rescan_btn">Neu erkennen</span>
                    </button>
                  </div>
                  <div class="set-field-desc hidden" id="set-rescan-result" style="margin-top:6px;"></div>
                  <div class="set-webhook-row hidden" id="set-webhook-wrap">
                    <span class="set-field-desc" data-i18n="set_webhook_lbl">Eingehender Webhook-Pfad</span>
                    <code class="set-webhook-code" id="set-webhook-code"></code>
                  </div>
                </div>
              </div>

              <div id="set-search-view" class="hidden">
                <div class="set-fields-list" id="set-search-results"></div>
                <div class="set-state-box hidden" id="set-search-empty">
                  <ha-icon icon="mdi:magnify-close"></ha-icon>
                  <span data-i18n="set_search_empty">Keine passende Einstellung gefunden.</span>
                </div>
              </div>

              <div class="set-save-bar hidden" id="set-save-bar">
                <span class="set-dirty-pill" id="set-dirty-count"></span>
                <div class="set-save-actions">
                  <button type="button" class="set-btn-ghost clickable" id="set-discard-btn" data-i18n="set_discard">Verwerfen</button>
                  <button type="button" class="set-btn-save clickable" id="set-save-btn">
                    <ha-icon icon="mdi:content-save-outline"></ha-icon>
                    <span id="set-save-lbl" data-i18n="set_save">Speichern</span>
                  </button>
                </div>
              </div>
            </div>
          </dialog>

          <!-- SHEET: EV WRAPPED (FULLSCREEN INSTAGRAM/SPOTIFY STORY DECK) -->
          <dialog class="ev-sheet wr-story-dialog" id="sheet-wrapped">
            <div class="wr-story-shell" id="wr-story-shell" data-wr-theme="emerald">
              <div class="wr-bg-orb orb-a"></div>
              <div class="wr-bg-orb orb-b"></div>
              <div class="wr-story-hud">
                <div class="wr-progress" id="wr-progress"></div>
                <div class="wr-hud-row">
                  <div class="wr-hud-brand">
                    <span class="wr-hud-badge"><ha-icon icon="mdi:creation"></ha-icon></span>
                    <div class="wr-hud-meta">
                      <span class="wr-hud-title" data-i18n="wr_title">EV Wrapped</span>
                      <span class="wr-hud-sub" id="wr-sub">EV Cockpit</span>
                    </div>
                  </div>
                  <div class="wr-hud-actions">
                    <div class="wr-mode-toggle" id="wr-mode-toggle">
                      <button type="button" class="mini-pill active" data-wrmode="year" data-i18n="wr_mode_year">Jahr</button>
                      <button type="button" class="mini-pill" data-wrmode="month" data-i18n="wr_mode_month">Monat</button>
                    </div>
                    <select class="wr-period-sel" id="wr-period-sel" aria-label="Period"></select>
                    <button class="wr-close-btn" id="close-wrapped" type="button" aria-label="Schließen" data-i18n-aria="close">
                      <ha-icon icon="mdi:close"></ha-icon>
                    </button>
                  </div>
                </div>
              </div>
              <div class="wr-stage" id="wr-stage">
                <div id="wr-slide-content"></div>
              </div>
              <div class="wr-nav">
                <button type="button" class="wr-nav-btn clickable" id="wr-prev-btn">
                  <ha-icon icon="mdi:chevron-left"></ha-icon>
                  <span data-i18n="wr_prev">Zurück</span>
                </button>
                <span class="wr-counter" id="wr-counter">– / –</span>
                <button type="button" class="wr-nav-btn is-primary clickable" id="wr-next-btn">
                  <span id="wr-next-lbl" data-i18n="wr_next">Weiter</span>
                  <ha-icon icon="mdi:chevron-right"></ha-icon>
                </button>
              </div>
            </div>
          </dialog>

          <!-- POPUP: WHAT'S NEW (UPDATE CHANGELOG) -->
          <dialog class="ev-sheet is-popup" id="popup-whats-new">
            <div class="sheet-box wn-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:bullhorn-variant-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" id="wn-title" data-i18n="wn_title">Was ist neu?</div>
                    <div class="sheet-sub" id="wn-sub">EV Cockpit</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-whats-new" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="wn-list" id="wn-list"></div>
              <div class="wn-actions hidden" id="wn-actions"></div>
              <div class="wn-footer">
                <a class="wn-gh-link" id="wn-github-link" href="https://github.com/mrtzjpg/EV-Cockpit/releases" target="_blank" rel="noopener noreferrer">
                  <ha-icon icon="mdi:open-in-new"></ha-icon>
                  <span data-i18n="wn_github">Alle Release-Notes</span>
                </a>
                <button type="button" class="wn-ok-btn clickable" id="wn-ok-btn" data-i18n="wn_ok">Verstanden</button>
              </div>
            </div>
          </dialog>

          <!-- POPUP: VEHICLE STATUS & TOP-DOWN EV DIAGRAM -->
          <dialog class="ev-sheet is-popup" id="popup-vehicle-status">
            <div class="sheet-box vs-popup-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:car-info"></ha-icon></span>
                  <div>
                    <div class="sheet-title" id="vs-popup-title">Fahrzeugstatus &amp; Warnungen</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-vehicle-status" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="vs-popup-body" id="vs-popup-body"></div>
            </div>
          </dialog>
        </div>`;
  }
};
