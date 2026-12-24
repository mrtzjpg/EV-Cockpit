export const DomHtml3Mixin = (Base) => class extends Base {
  _domHtmlPart3() {
    return `          <!-- ==================== SHEET 3: STATISTIK, FAHRTENBUCH & KOSTEN ==================== -->
          <dialog class="ev-sheet" id="sheet-stats">
            <div class="sheet-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:chart-areaspline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="stats_title">Statistik & Kosten</div>
                    <div class="sheet-sub" id="st-header-sub" data-i18n="stats_sub">Verbrauch, Fahrtenbuch & Kosten</div>
                  </div>
                </div>
                <div class="sheet-header-actions">
                  <button class="sheet-close" id="st-wrapped-btn" type="button" aria-label="EV Wrapped" title="EV Wrapped" data-i18n-title="wr_open_btn">
                    <ha-icon icon="mdi:creation"></ha-icon>
                  </button>
                  <button class="sheet-close" id="st-share-btn" type="button" aria-label="Share" title="Share Card">
                    <ha-icon icon="mdi:share-variant-outline"></ha-icon>
                  </button>
                  <button class="sheet-close" id="close-stats" type="button" aria-label="Schließen" data-i18n-aria="close">
                    <ha-icon icon="mdi:close"></ha-icon>
                  </button>
                </div>
              </div>

              <div class="seg-tabs" id="stats-tabs">
                <button class="seg-tab active" data-tab="usage" type="button" data-i18n="tab_usage">Verbrauch</button>
                <button class="seg-tab" data-tab="trips" type="button" data-i18n="tab_trips">Fahrtenbuch</button>
                <button class="seg-tab" data-tab="costs" type="button" data-i18n="tab_costs">Kosten</button>
              </div>

              <div class="source-banner hidden" id="stats-source-badge"></div>

              <!-- TAB 1: VERBRAUCH & STRECKE (7 TAGE / MONAT / JAHR / ABSOLUT) -->
              <div class="sheet-pane" id="stats-pane-usage">
                <div class="sheet-card">
                  <div class="sheet-row" style="gap:6px;justify-content:center;">
                    <div class="mini-toggle" id="st-period-toggle">
                      <button class="mini-pill" data-period="since_charge" type="button" data-i18n="period_since_charge">Ab Laden</button>
                      <button class="mini-pill" data-period="7d" type="button" data-i18n="period_7d">7 Tage</button>
                      <button class="mini-pill active" data-period="month" type="button" data-i18n="period_month">Monatlich</button>
                      <button class="mini-pill" data-period="year" type="button" data-i18n="period_year">Jährlich</button>
                      <button class="mini-pill" data-period="all" type="button" data-i18n="period_all">Absolut</button>
                    </div>
                  </div>
                  <div class="cal-head" id="st-period-nav">
                    <button class="cal-nav" id="st-period-prev" type="button" aria-label="Vorheriger Zeitraum" data-i18n-aria="prev_period">
                      <ha-icon icon="mdi:chevron-left"></ha-icon>
                    </button>
                    <div class="cal-month-title" id="st-period-label">November 2026</div>
                    <button class="cal-nav" id="st-period-next" type="button" aria-label="Nächster Zeitraum" data-i18n-aria="next_period">
                      <ha-icon icon="mdi:chevron-right"></ha-icon>
                    </button>
                  </div>
                  <div class="st-trend-wrap">
                    <div class="sheet-row">
                      <span class="sheet-sub" id="st-cons-trend-title" style="font-weight:700;" data-i18n="tile_consumption">Verbrauch</span>
                      <span class="sheet-sub" id="st-cons-trend-sub">–</span>
                    </div>
                    <div id="st-cons-trend-chart"></div>
                  </div>
                </div>

                <!-- Einheitliches Bento-Raster: Verbrauch+Score, Fahrstrecke+Mobilität, Straßenarten (1×2), Reisetempo (1×1) & Faktoren (1×1) -->
                <div class="st-usage-bento" id="st-usage-bento">
                  <!-- 1. Ø Verbrauch + Effizienz-Score (1×1, klickbar für Score-Details) -->
                  <button type="button" class="st-bento-tile st-bento-btn clickable" id="st-tile-cons" aria-expanded="false">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" data-i18n="avg_cons_lbl">Ø Verbrauch</span>
                      <span class="st-mini-score-pill hidden" id="st-cons-score-badge">–</span>
                    </div>
                    <span class="sheet-mini-val"><span id="st-avg-cons">–</span> <span class="kpi-unit" id="st-avg-cons-unit">kWh/100 km</span></span>
                    <span class="sheet-mini-sub" id="st-cons-sub">– kWh</span>
                    <span class="st-mini-trend hidden" id="st-cons-score-trend"></span>
                    <span class="cons-equiv-gag hidden" id="st-cons-equiv"></span>
                  </button>

                  <!-- 2. Fahrstrecke + Mobilitätstrend (1×1) -->
                  <div class="st-bento-tile" id="st-tile-dist">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" data-i18n="distance_lbl">Fahrstrecke</span>
                      <span class="st-mini-kpd-pill hidden" id="st-dist-kpd-pill"></span>
                    </div>
                    <span class="sheet-mini-val" id="st-period-km">– km</span>
                    <span class="sheet-mini-sub" id="st-period-km-sub" data-i18n="trips_dash">– Fahrten</span>
                    <span class="st-mini-trend hidden" id="st-dist-mobility-sub"></span>
                    <span class="sheet-mini-sub" id="st-period-proj-sub" style="color:var(--ev-accent-fg);font-weight:700;"></span>
                  </div>

                  <!-- 3. Verbrauch & Score nach Straßenart (gleiche Breite wie kleine Kacheln, ~1,5–2× Höhe) -->
                  <div class="st-bento-tile st-bento-roads" id="st-road-class-card">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" id="st-rc-title" data-i18n="road_types_lbl">Straßenarten</span>
                      <span class="sheet-sub" id="st-rc-unit" style="font-size:9.5px;white-space:nowrap;">kWh/100 km</span>
                    </div>
                    <div id="st-road-class-list" style="display:flex;flex-direction:column;gap:8px;flex:1;justify-content:space-around;"></div>
                  </div>

                  <!-- 4. Kompakte Reisetempo-Kachel (1×1, genaue Kurve & Simulation erst per Klick) -->
                  <button type="button" class="st-bento-tile st-bento-btn clickable" id="st-opt-expand-btn" aria-expanded="false">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" id="st-opt-tile-kicker">Reisetempo</span>
                      <ha-icon class="row-chev" id="st-opt-expand-chev" icon="mdi:chevron-down" style="--mdc-icon-size:16px;"></ha-icon>
                    </div>
                    <div class="st-bento-main-row" id="st-opt-compact-main">
                      <span class="sheet-mini-val">–</span>
                    </div>
                    <span class="sheet-mini-sub" id="st-opt-compact-eco">–</span>
                    <span class="sheet-mini-sub" id="st-opt-compact-sub" style="margin-top:auto;">–</span>
                  </button>

                  <!-- 5. Kompakte Score-Faktoren & Reifen-Kachel (1×1, Details/Winterreifen/Wetter per Klick) -->
                  <button type="button" class="st-bento-tile st-bento-btn clickable hidden" id="st-eff-expand-btn" aria-expanded="false">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" id="st-eff-tile-kicker" data-i18n="factors_tires_lbl">Faktoren &amp; Reifen</span>
                      <ha-icon class="row-chev" id="st-eff-expand-chev" icon="mdi:chevron-down" style="--mdc-icon-size:16px;"></ha-icon>
                    </div>
                    <span class="sheet-mini-val" id="st-eff-compact-main" style="font-size:13.5px;line-height:1.2;">–</span>
                    <span class="sheet-mini-sub" id="st-eff-compact-weather">–</span>
                    <span class="sheet-mini-sub" id="st-eff-compact-basis" style="margin-top:auto;">–</span>
                  </button>
                </div>

                <!-- Freunde-Vergleich (auto-hidden wenn unkonfiguriert und keine Freunde vorhanden) -->
                <div class="sheet-card fr-card hidden" id="st-friends-card">
                  <div class="sheet-row">
                    <div style="display:flex;align-items:center;gap:6px;min-width:0;">
                      <ha-icon icon="mdi:account-group-outline" style="--mdc-icon-size:16px;color:var(--ev-accent-fg);"></ha-icon>
                      <span class="sheet-kicker" data-i18n="friends_title">Freunde-Vergleich</span>
                    </div>
                    <button type="button" class="subtle-toggle-btn clickable" id="st-friends-manage-btn" style="padding:4px 8px;font-size:10.5px;">
                      <ha-icon icon="mdi:sync" style="--mdc-icon-size:13px;"></ha-icon>
                      <span id="st-friends-manage-lbl">Sync / Details</span>
                    </button>
                  </div>
                  <div class="fr-list" id="st-friends-summary-list"></div>
                </div>

                <details class="sheet-card ins-rec-details hidden" id="sh-st-recurring-card"></details>

                <!-- Kompakte 2-Spalten-Fussleiste: Kalibrierung & Community -->
                <div class="st-footer-bar-grid">
                  <button type="button" class="st-compact-bar is-slim clickable" id="st-cons-cal-toggle">
                    <div class="st-compact-bar-head">
                      <span class="sheet-kicker" id="st-cons-cal-btn-title">Kalibrierung</span>
                      <ha-icon class="row-chev" icon="mdi:tune" style="--mdc-icon-size:15px;"></ha-icon>
                    </div>
                    <span class="sheet-sub" id="st-cons-cal-sub" style="margin:0;font-size:10.5px;">Abgleichen</span>
                  </button>

                  <button type="button" class="st-compact-bar is-slim clickable" id="st-community-bar">
                    <div class="st-compact-bar-head">
                      <span class="sheet-kicker" id="st-community-bar-title">Community</span>
                      <ha-icon class="row-chev" icon="mdi:share-variant-outline" style="--mdc-icon-size:15px;"></ha-icon>
                    </div>
                    <span class="sheet-sub" id="st-community-bar-sub" style="margin:0;font-size:10.5px;" data-i18n="export_friends_short">Export &amp; Freunde</span>
                  </button>
                </div>
              </div>

              <!-- TAB 2: FAHRTENBUCH (KALENDER & LISTE) -->
              <div class="sheet-pane hidden" id="stats-pane-trips">
                <div class="sheet-row" style="gap:8px;flex-wrap:wrap;">
                  <span class="sheet-kicker" data-i18n="view_lbl">Ansicht</span>
                  <div style="display:flex;align-items:center;gap:6px;margin-left:auto;">
                    <button class="merge-toggle-btn hidden" id="trip-merge-toggle" type="button">
                      <ha-icon icon="mdi:source-merge" style="--mdc-icon-size:14px;"></ha-icon>
                      <span id="trip-merge-toggle-lbl" data-i18n="merge_mode_btn">Fahrten verbinden</span>
                    </button>
                    <div class="mini-toggle" id="trip-view-toggle">
                      <button class="mini-pill active" data-view="calendar" type="button">
                        <ha-icon icon="mdi:calendar-month"></ha-icon><span data-i18n="calendar">Kalender</span>
                      </button>
                      <button class="mini-pill" data-view="list" type="button">
                        <ha-icon icon="mdi:format-list-bulleted"></ha-icon><span data-i18n="list">Liste</span>
                      </button>
                    </div>
                  </div>
                </div>

                <div class="merge-toolbar hidden" id="trip-merge-bar">
                  <div class="sheet-sub" style="font-size:11.5px;color:var(--ev-text);" data-i18n="merge_hint">
                    Wähle 2 oder mehr Fahrten aus, um sie zu einer Langstreckenfahrt inkl. Pausen &amp; Ladestopps zu verbinden.
                  </div>
                  <div class="merge-toolbar-row">
                    <button class="merge-toggle-btn" id="trip-merge-cancel" type="button" data-i18n="merge_cancel_btn">Abbrechen</button>
                    <button class="merge-confirm-btn" id="trip-merge-confirm" type="button" disabled>
                      <ha-icon icon="mdi:check" style="--mdc-icon-size:15px;"></ha-icon>
                      <span id="trip-merge-confirm-lbl" data-i18n="merge_2_trips">2 Fahrten verbinden</span>
                    </button>
                  </div>
                </div>

                <div class="tag-bar hidden" id="trip-tag-filter-bar"></div>

                <button type="button" class="st-compact-bar clickable hidden" id="trip-tag-summary-card">
                  <div style="min-width:0;flex:1;">
                    <div class="sheet-row" style="gap:6px;justify-content:flex-start;">
                      <span class="sheet-kicker" id="tag-sum-title" data-i18n="tag_summary_title">Tag-Auswertung</span>
                      <span class="lt-badge" id="tag-sum-count"></span>
                    </div>
                    <div class="sheet-sub" id="tag-sum-compact-line" style="font-weight:700;color:var(--ev-text);margin-top:2px;">–</div>
                  </div>
                  <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:17px;"></ha-icon>
                </button>

                <div class="sheet-card" id="trip-cal-wrap">
                  <div class="cal-head">
                    <button class="cal-nav" id="trip-cal-prev" type="button"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
                    <div class="cal-month-title" id="trip-cal-month-label">November 2026</div>
                    <button class="cal-nav" id="trip-cal-next" type="button"><ha-icon icon="mdi:chevron-right"></ha-icon></button>
                  </div>
                  <div class="cal-grid" id="trip-cal-grid"></div>
                  <div class="hist-list" id="trip-cal-day-detail"></div>
                </div>

                <div class="hist-list hidden" id="trip-list-wrap">
                  <div class="hist-list" id="st-trips-list"></div>
                </div>
              </div>

              <div class="sheet-pane hidden" id="stats-pane-costs">
                <div class="tag-bar hidden" id="cost-tag-filter-bar"></div>
                <div class="sheet-card hidden" id="cost-tag-summary-card"></div>
                <div class="sheet-kpi-grid">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" id="st-cost-100-kicker">Kosten / 100 km</span>
                    <span class="sheet-mini-val" id="st-cost-100">– €</span>
                    <span class="sheet-mini-sub" id="st-cost-100-sub" data-i18n="effective_lbl">Effektiv</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="avg_elec_price">Ø Strompreis</span>
                    <span class="sheet-mini-val" id="st-cost-kwh">– ct</span>
                    <span class="sheet-mini-sub" id="st-cost-total-kwh">– kWh</span>
                  </div>
                </div>

                <div class="sheet-card">
                  <div class="sheet-kicker" data-i18n="cost_breakdown">Kostenaufteilung</div>
                  <div id="st-cost-donut"></div>
                  <div class="pv-cost-summary hidden" id="st-cost-pv-summary"></div>
                </div>

                <div class="st-usage-bento" id="st-costs-bento">
                  <button type="button" class="st-bento-tile st-bento-btn clickable hidden" id="st-ice-card">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" data-i18n="ice_comp_title">Verbrenner-Vergleich</span>
                      <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:15px;"></ha-icon>
                    </div>
                    <span class="sheet-mini-val" id="st-ice-tile-val">+0,00 €</span>
                    <span class="sheet-mini-sub" id="st-ice-tile-sub">–</span>
                  </button>

                  <button type="button" class="st-bento-tile st-bento-btn clickable" id="st-abo-open-btn">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" data-i18n="subs_passes_title">Lade-Abos &amp; Pässe</span>
                      <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:15px;"></ha-icon>
                    </div>
                    <span class="sheet-mini-val" id="st-abo-tile-val">0,00 €</span>
                    <span class="sheet-mini-sub" id="st-abo-tile-sub" data-i18n="manage_add_lbl">Verwalten &amp; hinzufügen</span>
                  </button>

                  <button type="button" class="st-bento-tile st-bento-btn st-bento-span2 clickable" id="st-open-charge-history-btn">
                    <div class="sheet-row" style="gap:6px;width:100%;">
                      <span class="sheet-kicker" style="display:inline-flex;align-items:center;gap:5px;"><ha-icon icon="mdi:ev-station" style="--mdc-icon-size:14px;color:var(--ev-accent-fg);"></ha-icon><span data-i18n="charge_history_short">Lade-Verlauf</span></span>
                      <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:16px;"></ha-icon>
                    </div>
                    <span class="sheet-mini-sub" data-i18n="open_charges_history_link">Alle Ladevorgänge in Laden → Verlauf bearbeiten</span>
                  </button>
                </div>
              </div>
            </div>
          </dialog>

          <!-- POPUP 3A: REISETEMPO & LANGSTRECKEN-SIMULATION -->
          <dialog class="ev-sheet is-popup" id="popup-speed-opt">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:speedometer"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="speed_curve_title">Tempo-Verbrauch &amp; Optimal-Reisetempo</div>
                    <div class="sheet-sub"><span class="speed-qual-pill low" id="st-speed-quality"></span></div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-speed-opt" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div id="st-speed-opt-card">
                <div id="st-speed-curve-chart"></div>
                <div class="opt-dc-row">
                  <div style="display:flex;flex-direction:column;gap:2px;">
                    <span style="font-size:11.5px;font-weight:700;" data-i18n="opt_dc_base_lbl">Basis-DC (10–80 %)</span>
                    <span class="sheet-sub" id="st-opt-dc-hint" style="font-size:10.5px;"></span>
                  </div>
                  <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                    <div class="mini-toggle hidden" id="st-opt-dc-src">
                      <button type="button" class="mini-pill" id="st-opt-dc-btn-learned" data-i18n="opt_dc_learned">Gelernt</button>
                      <button type="button" class="mini-pill active" id="st-opt-dc-btn-base" data-i18n="opt_dc_base">Basis</button>
                    </div>
                    <div class="cost-input-wrap" style="width:88px;">
                      <input type="number" class="ev-num-input" id="st-opt-dc-base-input" min="20" max="400" step="5" inputmode="decimal" value="95" style="padding:5px 28px 5px 8px;font-size:12px;" />
                      <span class="cost-unit" style="font-size:10.5px;right:7px;">kW</span>
                    </div>
                    <button type="button" class="cost-save-btn clickable" id="st-opt-dc-save" style="padding:5px 9px;font-size:11.5px;">✓</button>
                  </div>
                </div>
                <div class="sheet-row" style="margin-top:8px;gap:6px;flex-wrap:wrap;">
                  <span class="sheet-kicker" style="font-size:10.5px;" data-i18n="opt_long_sim">Langstrecken-Simulation</span>
                  <div class="mini-toggle" id="st-opt-dist-toggle">
                    <button type="button" class="mini-pill" data-opt-dist="300">300 km</button>
                    <button type="button" class="mini-pill active" data-opt-dist="500">500 km</button>
                    <button type="button" class="mini-pill" data-opt-dist="800">800 km</button>
                  </div>
                </div>
                <div class="sheet-kpi-grid" style="margin-top:6px;">
                  <div class="sheet-mini-kpi" id="st-opt-fastest"></div>
                  <div class="sheet-mini-kpi" id="st-opt-eco"></div>
                </div>
                <div class="opt-bars" id="st-opt-bars"></div>
                <div class="sheet-row" style="margin-top:4px;font-size:10.5px;color:var(--ev-muted);justify-content:flex-end;gap:12px;">
                  <span style="display:inline-flex;align-items:center;gap:4px;"><span class="td-road-dot" style="background:var(--ev-accent);"></span><span data-i18n="opt_drive_lbl">Fahrzeit</span></span>
                  <span style="display:inline-flex;align-items:center;gap:4px;"><span class="td-road-dot" style="background:#f59e0b;"></span><span data-i18n="opt_charge_lbl">Ladezeit</span></span>
                </div>
              </div>
            </div>
          </dialog>

          <!-- POPUP 3B: EFFIZIENZ-SCORE DETAILS, WETTER & WINTERREIFEN -->
          <dialog class="ev-sheet is-popup" id="popup-eff-details">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <div class="eff-score-ring" id="st-eff-ring" style="width:42px;height:42px;font-size:15px;">–</div>
                  <div style="min-width:0;flex:1;">
                    <div class="sheet-title" id="st-eff-kicker" style="font-size:14.5px;">Effizienz-Score</div>
                    <div class="sheet-sub" id="st-eff-sub">–</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-eff-details" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div id="st-eff-score-card">
                <div class="eff-trend-row hidden" id="st-eff-trends"></div>
                <div class="eff-breakdown-box hidden" id="st-eff-breakdown"></div>
                <div class="hidden" id="st-season-weather-box" style="margin-top:8px;padding:8px 10px;border-radius:12px;background:var(--ev-tile-bg);border:1px solid var(--ev-tile-border);">
                  <div class="sheet-row" style="margin-bottom:6px;gap:6px;">
                    <span class="sheet-kicker" id="st-sw-title" style="font-size:10.5px;" data-i18n="season_weather_title">Saison &amp; Wetter</span>
                    <span class="sheet-sub" id="st-sw-status" style="font-size:10px;"></span>
                  </div>
                  <div id="st-sw-seasons" style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;"></div>
                  <div class="sheet-sub" id="st-sw-current" style="font-size:10.5px;margin-top:6px;"></div>
                </div>
                <div class="eff-wt-bar">
                  <div class="sheet-sub" id="st-winter-tire-sub" style="font-size:10.5px;flex:1;min-width:140px;">–</div>
                  <div class="eff-wt-actions">
                    <button type="button" class="subtle-toggle-btn clickable" id="st-winter-tire-btn"></button>
                    <button type="button" class="subtle-toggle-btn clickable" id="st-winter-retro-toggle"></button>
                    <button type="button" class="subtle-toggle-btn clickable hidden" id="st-weather-backfill-btn"></button>
                  </div>
                </div>
                <div class="sheet-sub hidden" id="st-weather-backfill-fb" style="font-size:10.5px;margin-top:5px;"></div>
                <div class="eff-wt-retro-box hidden" id="st-winter-retro-panel">
                  <div class="eff-wt-retro-row">
                    <div class="eff-wt-retro-field" style="min-width:120px;">
                      <label class="eff-wt-retro-lbl" for="st-winter-retro-mode" data-i18n="tire_status_lbl">Reifen-Status</label>
                      <select class="ev-num-input" id="st-winter-retro-mode" style="padding:5px 8px;font-size:11.5px;">
                        <option value="winter" data-i18n="winter_tires_lbl">Winterreifen</option>
                        <option value="summer" data-i18n="summer_tires_lbl">Sommerreifen</option>
                      </select>
                    </div>
                    <div class="eff-wt-retro-field">
                      <label class="eff-wt-retro-lbl" for="st-winter-retro-since" data-i18n="from_date_lbl">Ab Datum</label>
                      <input type="date" class="ev-num-input" id="st-winter-retro-since" style="padding:5px 8px;font-size:11.5px;" />
                    </div>
                    <div class="eff-wt-retro-field">
                      <label class="eff-wt-retro-lbl" for="st-winter-retro-until" data-i18n="until_opt_lbl">Bis (optional)</label>
                      <input type="date" class="ev-num-input" id="st-winter-retro-until" style="padding:5px 8px;font-size:11.5px;" />
                    </div>
                  </div>
                  <div class="eff-wt-retro-row" style="justify-content:space-between;">
                    <span class="sheet-sub hidden" id="st-winter-retro-feedback" style="font-size:10.5px;flex:1;"></span>
                    <button type="button" class="subtle-toggle-btn active clickable" id="st-winter-retro-apply" style="margin-left:auto;">
                      <ha-icon icon="mdi:check" style="--mdc-icon-size:14px;"></ha-icon>
                      <span data-i18n="apply_retro_lbl">Rückwirkend anwenden</span>
                    </button>
                  </div>
                </div>
                <div class="eff-wt-bar" style="margin-top:8px;">
                  <span class="sheet-sub" style="font-size:10.5px;flex:1;" data-i18n="cat_exp_sub">Anonymisierte 20-°C-Referenzen &amp; 10–80-%-DC-Kurve</span>
                  <button type="button" class="subtle-toggle-btn clickable" id="st-eff-export-btn">
                    <ha-icon icon="mdi:database-export-outline" style="--mdc-icon-size:14px;"></ha-icon>
                    <span data-i18n="cat_exp_btn">Fahrzeugprofil für Katalog exportieren</span>
                  </button>
                </div>
              </div>
            </div>
          </dialog>

          <!-- POPUP 3C: BORDCOMPUTER-KALIBRIERUNG -->
          <dialog class="ev-sheet is-popup" id="popup-cons-cal">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:tune"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="cons_cal_title">Bordcomputer-Kalibrierung</div>
                    <div class="sheet-sub" id="st-cons-cal-popup-sub" data-i18n="cal_align_sub">Langzeit-Strecke &amp; Ø Verbrauch abgleichen</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-cons-cal" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="cost-edit-row" style="flex-wrap:wrap;">
                <div class="cost-input-wrap" style="min-width:110px;">
                  <input type="number" class="ev-num-input" id="st-cons-cal-dist" min="1" max="1000000" step="1" inputmode="decimal" placeholder="1000" style="padding-right:38px;" />
                  <span class="cost-unit" id="st-cons-cal-dist-unit">km</span>
                </div>
                <div class="cost-input-wrap" style="min-width:130px;">
                  <input type="number" class="ev-num-input" id="st-cons-cal-val" min="0.1" max="1000" step="0.1" inputmode="decimal" placeholder="18,5" style="padding-right:76px;" />
                  <span class="cost-unit" id="st-cons-cal-cons-unit">kWh/100 km</span>
                </div>
                <button type="button" class="cost-save-btn clickable" id="st-cons-cal-save" data-i18n="cons_cal_save">Kalibrieren</button>
                <button type="button" class="mini-pill hidden" id="st-cons-cal-reset" data-i18n="cons_cal_reset">Zurücksetzen</button>
              </div>
            </div>
          </dialog>

          <!-- POPUP 3D: TAG-AUSWERTUNG DETAILS -->
          <dialog class="ev-sheet is-popup" id="popup-tag-summary">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:tag-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" id="tag-sum-popup-title" data-i18n="tag_summary_title">Tag-Auswertung</div>
                    <div class="sheet-sub" id="tag-sum-times">–</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-tag-summary" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="sheet-kpi-grid cols-3">
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="distance_short">Strecke</span>
                  <span class="sheet-mini-val" id="tag-sum-km">–</span>
                  <span class="sheet-mini-sub" id="tag-sum-kwh">– kWh</span>
                </div>
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="avg_cons_lbl">Ø Verbrauch</span>
                  <span class="sheet-mini-val" id="tag-sum-cons">–</span>
                  <span class="sheet-mini-sub" id="tag-sum-cons-u">kWh/100 km</span>
                </div>
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="trip_avg_speed_lbl">Ø Tempo</span>
                  <span class="sheet-mini-val" id="tag-sum-spd">–</span>
                  <span class="sheet-mini-sub" id="tag-sum-drive" data-i18n="drive_time_lbl">Fahrzeit</span>
                </div>
              </div>
              <button type="button" class="sheet-cta primary clickable" id="tag-open-costs-btn" data-i18n="open_costs_split">Kosten &amp; Split öffnen →</button>
            </div>
          </dialog>

          <!-- POPUP 3E: VERBRENNER-VERGLEICH & CO2 -->
          <dialog class="ev-sheet is-popup" id="popup-cost-ice">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:gas-station-off-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="ice_comp_title">Verbrenner-Vergleich</div>
                    <div class="sheet-sub"><span class="ice-ref-pill" id="st-ice-ref-badge">Benzin · 7,5 L/100 km</span></div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-cost-ice" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="sheet-kpi-grid">
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="ice_fuel_saved_lbl">Kraftstoff gespart</span>
                  <span class="sheet-mini-val" id="st-ice-fuel-val">0 L</span>
                  <span class="sheet-mini-sub" id="st-ice-fuel-sub">–</span>
                </div>
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" id="st-ice-money-kicker" data-i18n="savings_vs_fuel">Ersparnis vs. Benzin</span>
                  <span class="sheet-mini-val ice-kpi-val" id="st-ice-money-val">0,00 €</span>
                  <span class="sheet-mini-sub" id="st-ice-money-sub">–</span>
                </div>
              </div>
              <div class="ice-co2-box hidden" id="st-ice-co2-box">
                <span class="ice-co2-val" id="st-ice-co2-val"><ha-icon class="ev-ico-inline tone-accent" icon="mdi:sprout"></ha-icon>0 kg CO₂</span>
                <span class="ice-co2-sub" id="st-ice-co2-sub"></span>
              </div>
              <div class="sheet-sub" id="st-ice-price-note" style="text-align:center;"></div>
            </div>
          </dialog>

          <!-- POPUP 3F: LADE-ABOS & PÄSSE -->
          <dialog class="ev-sheet is-popup" id="popup-cost-abos">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:card-account-details-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="subs_passes_title">Lade-Abos &amp; Pässe</div>
                    <div class="sheet-sub" id="st-abo-total" style="font-weight:700;color:var(--ev-text);">0,00 €</div>
                  </div>
                </div>
                <div style="display:inline-flex;align-items:center;gap:6px;">
                  <button type="button" class="subtle-toggle-btn" id="st-abo-form-toggle" data-i18n="abo_add_toggle">+ Abo hinzufügen</button>
                  <button class="sheet-close" id="close-popup-cost-abos" type="button" aria-label="Schließen" data-i18n-aria="close">
                    <ha-icon icon="mdi:close"></ha-icon>
                  </button>
                </div>
              </div>
              <div class="abo-list" id="st-abo-list"></div>
              <div class="abo-form-box hidden" id="st-abo-form-box">
                <div class="sheet-row">
                  <span class="abo-date-lbl" style="font-weight:700;text-transform:uppercase;letter-spacing:0.04em;" data-i18n="add_new">Neu hinzufügen</span>
                  <div class="mini-toggle" id="st-abo-type-toggle">
                    <button class="mini-pill active" data-abotype="recurring" type="button" data-i18n="monthly">Monatlich</button>
                    <button class="mini-pill" data-abotype="once" type="button" data-i18n="one_time">Einmalig</button>
                  </div>
                </div>
                <div class="abo-add-form">
                  <input type="text" class="ev-text-input" id="st-abo-name-input" placeholder="z. B. IONITY Passport" data-i18n-ph="abo_name_ph" />
                  <div class="cost-input-wrap">
                    <input type="number" class="ev-num-input" id="st-abo-price-input" min="0" step="0.01" inputmode="decimal" placeholder="0,00" />
                    <span class="cost-unit" data-currency-sym>€</span>
                  </div>
                  <button type="button" class="cost-save-btn clickable" id="st-abo-add-btn" data-i18n="add_btn">+ Hinzufügen</button>
                </div>
                <div class="abo-dates-row">
                  <div class="abo-date-field">
                    <span class="abo-date-lbl" id="st-abo-start-lbl" data-i18n="start_day">Starttag</span>
                    <input type="date" class="ev-date" id="st-abo-start-input" />
                  </div>
                  <div class="abo-date-field" id="st-abo-end-wrap">
                    <span class="abo-date-lbl" data-i18n="end_day_opt">Endtag (optional)</span>
                    <input type="date" class="ev-date" id="st-abo-end-input" />
                  </div>
                  <div class="abo-date-field hidden" id="st-abo-once-end-wrap">
                    <span class="abo-date-lbl" data-i18n="runs_1m_until">Läuft 1 Monat bis</span>
                    <div class="abo-once-end" id="st-abo-once-end-val">–</div>
                  </div>
                </div>
                <div class="abo-date-field" style="margin-top:6px;">
                  <span class="abo-date-lbl" data-i18n="abo_tags_lbl">Tags für gezielte Zuordnung (optional)</span>
                  <input type="text" class="ev-text-input" id="st-abo-tags-input" style="margin-top:3px;" placeholder="z. B. Urlaub 26" data-i18n-ph="abo_tags_ph" />
                </div>
                <div class="abo-date-field hidden" id="st-abo-charge-wrap" style="margin-top:6px;">
                  <span class="abo-date-lbl" data-i18n="abo_charge_assign_lbl">Direkt einer bestimmten Ladung zuordnen (optional)</span>
                  <select class="ev-select" id="st-abo-charge-select" style="width:100%;margin-top:3px;padding:6px 8px;border-radius:10px;border:1px solid var(--ev-tile-border);background:var(--ev-bg);color:var(--ev-text);font-size:12px;">
                    <option value="" data-i18n="abo_auto_charge_opt">Automatisch im 1-Monats-Zeitraum (DC / Anbieter)</option>
                  </select>
                </div>
                <div class="abo-preview hidden" id="st-abo-preview"></div>
                <div class="abo-note" data-i18n-html="abo_note_html">
                  <span data-i18n-html="abo_billing_note_html">Jeder Abrechnungszeitraum läuft ab dem Starttag genau 1 Monat. <b>Kündigen</b> beendet zum Ende des laufenden Zeitraums, bisherige Beiträge bleiben erhalten.</span>
                </div>
              </div>
            </div>
          </dialog>
`;
  }
};
