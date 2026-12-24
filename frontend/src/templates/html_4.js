export const DomHtml4Mixin = (Base) => class extends Base {
  _domHtmlPart4() {
    return `          <!-- ==================== SHEET 3B: FAHRT-DETAIL & ROUTEN-KARTE ==================== -->
          <dialog class="ev-sheet" id="sheet-trip-detail">
            <div class="sheet-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap" style="min-width:0;flex:1;">
                  <span class="sheet-badge"><ha-icon icon="mdi:map-marker-path"></ha-icon></span>
                  <div style="min-width:0;flex:1;">
                    <div class="title-edit-row">
                      <div class="sheet-title" id="td-title" style="white-space:normal;line-height:1.22;overflow-wrap:break-word;" data-i18n="trip_single_title">Fahrt</div>
                      <button class="title-edit-btn" id="td-title-edit-btn" type="button" aria-label="Namen bearbeiten" data-i18n-aria="edit_name_title">
                        <ha-icon icon="mdi:pencil-outline" style="--mdc-icon-size:14px;"></ha-icon>
                      </button>
                    </div>
                    <div class="sheet-sub" id="td-sub">Details</div>
                  </div>
                </div>
                <div class="sheet-header-actions">
                  <button class="sheet-close" id="td-share-btn" type="button" aria-label="Share" title="Share Card">
                    <ha-icon icon="mdi:share-variant-outline"></ha-icon>
                  </button>
                  <button class="sheet-close" id="close-trip-detail" type="button" aria-label="Schließen" data-i18n-aria="close">
                    <ha-icon icon="mdi:close"></ha-icon>
                  </button>
                </div>
              </div>

              <button type="button" class="td-leg-back-bar clickable hidden" id="td-leg-back-bar">
                <ha-icon icon="mdi:arrow-left" style="--mdc-icon-size:16px;flex-shrink:0;"></ha-icon>
                <span id="td-leg-back-lbl" data-i18n="back_to_long_trip">Zurück zur Langstrecke</span>
              </button>

              <div class="title-edit-box hidden" id="td-title-edit-box" style="flex-wrap:wrap;">
                <input type="text" id="td-from-input" data-i18n-ph="from_ph" placeholder="Start (z. B. Zuhause)" style="flex:1 1 120px;" />
                <input type="text" id="td-to-input" data-i18n-ph="to_ph" placeholder="Ziel (z. B. Ditzingen)" style="flex:1 1 120px;" />
                <div style="display:flex;align-items:center;gap:6px;flex:1 1 100%;">
                  <input type="number" id="td-soc-start-input" min="0" max="100" step="0.5" inputmode="decimal" placeholder="Start-SoC %" data-i18n-ph="td_soc_start_ph" style="flex:1;min-width:85px;" />
                  <span style="font-size:11px;color:var(--ev-muted);font-weight:700;">→</span>
                  <input type="number" id="td-soc-end-input" min="0" max="100" step="0.5" inputmode="decimal" placeholder="Ende-SoC %" data-i18n-ph="td_soc_end_ph" style="flex:1;min-width:85px;" />
                  <button type="button" class="cost-save-btn clickable" id="td-title-save" style="padding:7px 12px;" data-i18n="save">Speichern</button>
                  <button type="button" class="mini-pill" id="td-title-cancel" style="padding:7px 10px;">✕</button>
                </div>
              </div>

              <div class="sheet-kpi-grid cols-4">
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="trip_route_lbl">Strecke</span>
                  <span class="sheet-mini-val" id="td-km">– km</span>
                  <span class="sheet-mini-sub" data-i18n="trip_dist_sub">Distanz</span>
                </div>
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="tile_consumption">Verbrauch</span>
                  <span class="sheet-mini-val" id="td-cons">–</span>
                  <span class="sheet-mini-sub" id="td-cons-unit">kWh/100 km</span>
                  <span class="cons-equiv-gag hidden" id="td-cons-equiv"></span>
                </div>
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="trip_avg_speed_lbl">Ø Tempo</span>
                  <span class="sheet-mini-val" id="td-avg-speed">– km/h</span>
                  <span class="sheet-mini-sub" id="td-avg-speed-sub" data-i18n="trip_avg_speed_sub">Durchschnitt</span>
                </div>
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="trip_cost_lbl">Kosten</span>
                  <span class="sheet-mini-val" id="td-cost">– €</span>
                  <span class="sheet-mini-sub" id="td-cost-sub" data-i18n="estimated">Geschätzt</span>
                </div>
              </div>

              <!-- Kompaktes 1×1 Bento-Paar: Effizienz-Score (+ Einsparpotenzial) & Tags/Zusatzkosten (Details per Pop-up) -->
              <div class="st-usage-bento hidden" id="td-bento-row">
                <button type="button" class="st-bento-tile st-bento-btn clickable hidden" id="td-score-tile">
                  <div class="sheet-row" style="gap:4px;width:100%;">
                    <span class="sheet-kicker" id="td-score-tile-kicker">Effizienz</span>
                    <span class="st-mini-score-pill hidden" id="td-score-tile-pill">–</span>
                    <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:15px;"></ha-icon>
                  </div>
                  <span class="sheet-mini-sub" id="td-score-tile-sub" style="font-weight:700;color:var(--ev-text);margin-top:1px;">–</span>
                  <span class="td-savings-teaser is-muted" id="td-score-savings-teaser">–</span>
                </button>

                <button type="button" class="st-bento-tile st-bento-btn clickable hidden" id="td-meta-open-btn">
                  <div class="sheet-row" style="gap:4px;width:100%;">
                    <span class="sheet-kicker" id="td-meta-tile-kicker" data-i18n="tags_costs_lbl">Tags &amp; Kosten</span>
                    <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:15px;"></ha-icon>
                  </div>
                  <span class="sheet-mini-val" id="td-meta-tile-val" style="font-size:13px;line-height:1.25;">+ Tag</span>
                  <span class="sheet-mini-sub" id="td-meta-tile-sub" style="margin-top:auto;">Zusatzkosten &amp; Tags</span>
                </button>
              </div>

              <div class="sheet-card hidden" id="td-longtrip-card">
                <div class="sheet-row">
                  <span class="sheet-kicker" id="td-longtrip-kicker" data-i18n="long_trip_overview">Langstrecken-Übersicht</span>
                  <span class="lt-badge" id="td-longtrip-badge"></span>
                </div>
                <div class="sheet-kpi-grid cols-4" style="margin-top:4px;">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="lt_total_time">Reisezeit</span>
                    <span class="sheet-mini-val" id="td-lt-total">–</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="lt_drive_time">Fahrzeit</span>
                    <span class="sheet-mini-val" id="td-lt-drive">–</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="lt_charge_time">Ladezeit</span>
                    <span class="sheet-mini-val" id="td-lt-charge">–</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="lt_pause_time">Pausenzeit</span>
                    <span class="sheet-mini-val" id="td-lt-pause">–</span>
                  </div>
                </div>
                <div class="sheet-kicker" style="margin-top:8px;" data-i18n="lt_stops_title">Etappen, Ladestopps &amp; Pausen</div>
                <div class="lt-timeline" id="td-lt-timeline"></div>
              </div>

              <div class="sheet-card hidden" id="td-profile-card">
                <div class="sheet-row">
                  <span class="sheet-kicker" id="td-profile-title" data-i18n="trip_profile_title">Verbrauchsverlauf der Fahrt</span>
                  <span class="sheet-sub" id="td-profile-soc-span"></span>
                </div>
                <div id="td-profile-chart"></div>
                <div class="td-road-strip-wrap hidden" id="td-road-strip-wrap">
                  <div class="td-road-strip" id="td-road-strip"></div>
                  <div class="td-road-km-line" id="td-road-km-line"></div>
                </div>
                <div class="td-elev-wrap hidden" id="td-elev-wrap">
                  <div class="sheet-row" style="gap:6px;flex-wrap:wrap;align-items:center;">
                    <span class="sheet-sub" style="display:inline-flex;align-items:center;gap:4px;font-size:10.5px;font-weight:700;color:#38bdf8;"><ha-icon icon="mdi:elevation-rise" style="--mdc-icon-size:14px;"></ha-icon><span data-i18n="elev_profile_title">Höhenprofil</span></span>
                    <span class="sheet-sub" id="td-elev-stats" style="font-size:10.5px;font-variant-numeric:tabular-nums;"></span>
                  </div>
                  <div id="td-elev-chart" class="hidden"></div>
                  <div class="td-elev-adj hidden" id="td-elev-adj"></div>
                </div>
              </div>

              <div class="trip-map-box" id="td-map"></div>
              <div class="sheet-sub" id="td-route-note" style="text-align:center;"></div>

              <div class="td-action-row">
                <button class="sheet-cta primary clickable hidden" id="td-open-nav" type="button">
                  <ha-icon icon="mdi:navigation-variant-outline"></ha-icon>
                  <span data-i18n="open_route_maps">Route öffnen</span>
                </button>
                <button class="sheet-cta clickable hidden" id="td-unmerge-btn" type="button">
                  <ha-icon icon="mdi:source-branch"></ha-icon>
                  <span data-i18n="unmerge_btn">Aufteilen</span>
                </button>
              </div>
            </div>
          </dialog>

          <!-- POPUP 3B-SCORE: FAHRT-EFFIZIENZ, WETTER & EINSPARTIPPS -->
          <dialog class="ev-sheet is-popup" id="popup-trip-score">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <div class="eff-score-ring" id="td-score-ring" style="width:42px;height:42px;font-size:15px;">–</div>
                  <div style="min-width:0;flex:1;">
                    <div class="sheet-title" id="td-score-title" style="font-size:14px;">Effizienz-Score</div>
                    <div class="sheet-sub" id="td-score-sub">–</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-trip-score" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div id="td-score-card">
                <div class="eff-ctx-row" id="td-score-pills"></div>
                <div class="eff-tips-list hidden" id="td-score-tips" style="margin-top:8px;"></div>
              </div>
            </div>
          </dialog>

          <!-- POPUP 3B-META: FAHRT-TAGS & ZUSATZKOSTEN -->
          <dialog class="ev-sheet is-popup" id="popup-trip-meta">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:tag-multiple-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="tags_and_extra_costs">Tags &amp; Zusatzkosten</div>
                    <div class="sheet-sub" data-i18n="extra_costs_sub">Zuordnung &amp; Maut / Parken / Fähre</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-trip-meta" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="sheet-card hidden" id="td-meta-card">
                <div class="sheet-row" style="gap:6px;flex-wrap:wrap;">
                  <span class="sheet-kicker" data-i18n="edit_short">Bearbeiten</span>
                  <div class="detail-edit-bar">
                    <button type="button" class="subtle-toggle-btn" id="td-tag-edit-toggle">+ Tag</button>
                    <button type="button" class="subtle-toggle-btn" id="td-ec-edit-toggle" data-i18n="add_extra_cost_btn">+ Zusatzkosten</button>
                  </div>
                </div>
                <div class="tag-chip-row" id="td-tags-list"></div>
                <div class="hidden" id="td-tag-editor-wrap" style="margin-top:6px;">
                  <div class="tag-chip-row hidden" id="td-tags-suggest"></div>
                  <div class="meta-input-row">
                    <input type="text" id="td-tag-input" placeholder="Tag hinzufügen" data-i18n-ph="tag_add_ph" />
                    <button type="button" class="meta-add-btn" id="td-tag-add-btn">+ Tag</button>
                  </div>
                </div>
                <div class="ec-list hidden" id="td-ec-list"></div>
                <div class="hidden" id="td-ec-editor-wrap" style="margin-top:6px;">
                  <div class="meta-input-row">
                    <input type="text" id="td-ec-label" placeholder="z. B. Maut / Fähre" data-i18n-ph="extra_cost_ph" />
                    <input type="number" class="amt" id="td-ec-amount" min="0" step="0.01" inputmode="decimal" placeholder="0.00" />
                    <button type="button" class="meta-add-btn" id="td-ec-add-btn">+</button>
                  </div>
                </div>
              </div>
            </div>
          </dialog>

          <!-- ==================== SHEET 4: KLIMA ==================== -->
          <dialog class="ev-sheet" id="sheet-climate">
            <div class="sheet-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge climate-accent" id="sh-climate-badge">
                    <ha-icon icon="mdi:fan"></ha-icon>
                  </span>
                  <div>
                    <div class="sheet-title" data-i18n="climate_title">Klimatisierung</div>
                    <div class="sheet-sub" id="sh-climate-status" data-i18n="ex_ready">Bereit</div>
                  </div>
                </div>
                <div class="sheet-header-actions">
                  <button class="sheet-head-ico-btn hidden" id="sh-climate-more" type="button" title="Home-Assistant-Details öffnen" data-i18n-title="ha_details_open" aria-label="Home-Assistant-Details öffnen" data-i18n-aria="ha_details_open">
                    <ha-icon icon="mdi:chart-line"></ha-icon>
                  </button>
                  <button class="sheet-close" id="close-climate" type="button" aria-label="Schließen" data-i18n-aria="close">
                    <ha-icon icon="mdi:close"></ha-icon>
                  </button>
                </div>
              </div>

              <div class="seg-tabs hidden" id="climate-tabs">
                <button class="seg-tab active" data-climtab="control" type="button" data-i18n="clim_tab_now">Sofort</button>
                <button class="seg-tab" data-climtab="plan" type="button">
                  <span data-i18n="clim_tab_plan">Timer &amp; Camping</span>
                  <span class="clim-tab-dot hidden" id="sh-clim-plan-dot"></span>
                </button>
              </div>

              <div class="sheet-pane" id="climate-pane-control">
                <div class="sheet-card clim-hero-card" id="sh-clim-hero-card">
                  <button class="clim-camp-banner clickable hidden" id="sh-clim-camp-banner" type="button">
                    <span class="clim-camp-banner-left">
                      <ha-icon icon="mdi:tent"></ha-icon>
                      <span id="sh-clim-camp-banner-text" data-i18n="clim_camp_banner">Camping-Modus aktiv</span>
                    </span>
                    <span class="clim-camp-banner-act">
                      <span data-i18n="clim_manage">Verwalten</span>
                      <ha-icon icon="mdi:chevron-right"></ha-icon>
                    </span>
                  </button>

                  <div class="clim-live-banner hidden" id="sh-clim-live-banner">
                    <span class="clim-live-main">
                      <ha-icon icon="mdi:fan"></ha-icon>
                      <span id="sh-clim-live-text" data-i18n="clim_live_running">Läuft</span>
                    </span>
                    <span class="clim-live-actions hidden" id="sh-clim-extend-row">
                      <button class="clim-ext-btn clickable" id="sh-clim-extend-15" type="button">+15m</button>
                      <button class="clim-ext-btn clickable" id="sh-clim-extend-30" type="button">+30m</button>
                      <button class="clim-clear-btn clickable hidden" id="sh-clim-until-clear" type="button" aria-label="Aus" data-i18n-aria="clim_rt_clear" title="Aus" data-i18n-title="clim_rt_clear">
                        <ha-icon icon="mdi:close"></ha-icon>
                      </button>
                    </span>
                  </div>

                  <div class="clim-temp-section hidden" id="sh-temp-card">
                    <div class="temp-stepper">
                      <button class="step-btn clickable" id="sh-temp-minus" type="button" aria-label="Kälter" data-i18n-aria="cooler_aria">
                        <ha-icon icon="mdi:minus"></ha-icon>
                      </button>
                      <div class="temp-display" id="sh-temp-val">21,0 °C</div>
                      <button class="step-btn clickable" id="sh-temp-plus" type="button" aria-label="Wärmer" data-i18n-aria="warmer_aria">
                        <ha-icon icon="mdi:plus"></ha-icon>
                      </button>
                    </div>
                    <div class="chip-row" id="sh-temp-chips">
                      <button class="chip-btn clickable" data-temp="19" type="button">19 °C</button>
                      <button class="chip-btn clickable" data-temp="21" type="button">21 °C</button>
                      <button class="chip-btn clickable" data-temp="22" type="button">22 °C</button>
                      <button class="chip-btn clickable" data-temp="24" type="button">24 °C</button>
                    </div>
                  </div>

                  <button class="sheet-cta clickable hidden" id="sh-climate-toggle" type="button">
                    <ha-icon icon="mdi:power"></ha-icon>
                    <span id="sh-climate-toggle-text" data-i18n="climate_start">Klimatisierung starten</span>
                  </button>

                  <div class="clim-rt-section hidden" id="sh-climate-runtime-card">
                    <div id="sh-clim-rt-off-wrap">
                      <div class="sheet-row" style="margin-bottom:7px;">
                        <span class="sheet-kicker" data-i18n="clim_start_for">Start mit Laufzeit</span>
                        <button class="clim-until-toggle clickable" id="sh-clim-until-toggle" type="button">
                          <ha-icon icon="mdi:clock-outline"></ha-icon>
                          <span data-i18n="clim_until_btn">Bis Uhrzeit</span>
                        </button>
                      </div>
                      <div class="chip-row" id="sh-clim-dur-chips">
                        <button class="chip-btn clickable" data-clim-dur="15" type="button">15m</button>
                        <button class="chip-btn clickable" data-clim-dur="30" type="button">30m</button>
                        <button class="chip-btn clickable" data-clim-dur="45" type="button">45m</button>
                        <button class="chip-btn clickable" data-clim-dur="60" type="button">60m</button>
                      </div>
                    </div>
                    <div class="sheet-row hidden" id="sh-clim-until-row" style="gap:8px;">
                      <span style="font-size:12.5px;font-weight:600;" data-i18n="clim_until_lbl">Bis Uhrzeit</span>
                      <input type="time" class="ev-time" id="sh-clim-until-input" />
                    </div>
                  </div>
                </div>

                <div class="sheet-card hidden" id="sh-comfort-card">
                  <div class="sheet-kicker" data-i18n="windows_seats">Scheiben &amp; Sitze</div>
                  <div class="comfort-grid">
                    <button class="comfort-btn clickable hidden" id="sh-defrost-front-btn" type="button">
                      <span class="comfort-ico"><ha-icon icon="mdi:car-defrost-front"></ha-icon></span>
                      <span class="comfort-info">
                        <span class="comfort-lbl" data-i18n="front_defrost">Frontscheibe</span>
                        <span class="comfort-sub" id="sh-defrost-front-sub" data-i18n="off">Aus</span>
                      </span>
                    </button>

                    <button class="comfort-btn clickable hidden" id="sh-defrost-rear-btn" type="button">
                      <span class="comfort-ico"><ha-icon icon="mdi:car-defrost-rear"></ha-icon></span>
                      <span class="comfort-info">
                        <span class="comfort-lbl" data-i18n="rear_defrost">Heckscheibe</span>
                        <span class="comfort-sub" id="sh-defrost-rear-sub" data-i18n="off">Aus</span>
                      </span>
                    </button>

                    <button class="comfort-btn clickable hidden" id="sh-seat-left-btn" type="button">
                      <span class="comfort-ico"><ha-icon icon="mdi:car-seat-heater"></ha-icon></span>
                      <span class="comfort-info">
                        <span class="comfort-lbl" data-i18n="seat_left">Sitz links</span>
                        <span class="comfort-sub" id="sh-seat-left-sub" data-i18n="off">Aus</span>
                        <span class="comfort-bars" id="sh-seat-left-bars">
                          <span class="comfort-bar"></span>
                          <span class="comfort-bar"></span>
                          <span class="comfort-bar"></span>
                        </span>
                      </span>
                    </button>

                    <button class="comfort-btn clickable hidden" id="sh-seat-right-btn" type="button">
                      <span class="comfort-ico"><ha-icon icon="mdi:car-seat-heater"></ha-icon></span>
                      <span class="comfort-info">
                        <span class="comfort-lbl" data-i18n="seat_right">Sitz rechts</span>
                        <span class="comfort-sub" id="sh-seat-right-sub" data-i18n="off">Aus</span>
                        <span class="comfort-bars" id="sh-seat-right-bars">
                          <span class="comfort-bar"></span>
                          <span class="comfort-bar"></span>
                          <span class="comfort-bar"></span>
                        </span>
                      </span>
                    </button>
                  </div>
                </div>

                <button type="button" class="st-compact-bar clim-usage-bar clickable hidden" id="sh-climate-usage-card">
                  <span class="clim-usage-left">
                    <ha-icon icon="mdi:snowflake-thermometer" class="ev-ico-inline tone-climate"></ha-icon>
                    <span class="sheet-kicker" id="sh-clim-tile-kicker" data-i18n="climate_cons_short">Klima-Verbrauch</span>
                  </span>
                  <span class="clim-usage-right">
                    <span class="clim-usage-bar-val" id="sh-clim-tile-val">0,0 kWh</span>
                    <span class="sheet-mini-sub" id="sh-clim-tile-sub" data-i18n="zero_sessions">0 Vorgänge</span>
                    <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:15px;"></ha-icon>
                  </span>
                </button>

                <div class="sheet-hint hidden" id="sh-climate-hint" data-i18n-html="climate_hint_html">
                  <span data-i18n-html="climate_missing_html">Noch keine Klima-Entität gefunden. Wähle oben dein <b>Fahrzeug-Gerät</b> oder unter <b>Klima &amp; Timer</b> eine Entität aus.</span>
                </div>
              </div>

              <div class="sheet-pane hidden" id="climate-pane-plan">
                <div class="sheet-card hidden" id="sh-climate-timer-card">
                  <div class="sheet-row">
                    <div style="display:flex;align-items:center;gap:10px;min-width:0;">
                      <span class="icon-badge climate-accent"><ha-icon icon="mdi:clock-outline"></ha-icon></span>
                      <div style="min-width:0;">
                        <div style="font-size:13.5px;font-weight:700;" data-i18n="dep_timer">Abfahrts-Timer</div>
                        <div class="sheet-sub" data-i18n="auto_precond">Automatisch vorklimatisieren</div>
                      </div>
                    </div>
                    <button class="switch-pill hidden" id="sh-climate-timer-sw" type="button" aria-label="Timer"></button>
                  </div>
                  <div class="sheet-row hidden" id="sh-climate-timer-time-row">
                    <span style="font-size:13px;font-weight:600;" data-i18n="time_lbl">Uhrzeit</span>
                    <input type="time" class="ev-time" id="sh-climate-timer-input" />
                  </div>
                </div>

                <div class="sheet-card hidden" id="sh-camp-card">
                  <div class="sheet-row">
                    <div style="display:flex;align-items:center;gap:10px;min-width:0;">
                      <span class="icon-badge" id="sh-camp-badge"><ha-icon icon="mdi:tent"></ha-icon></span>
                      <div style="min-width:0;">
                        <div style="font-size:13.5px;font-weight:700;" data-i18n="camp_mode">Camping-Modus</div>
                        <div class="sheet-sub" id="sh-camp-sub" data-i18n="camp_restart_sub">Startet Klima automatisch neu</div>
                      </div>
                    </div>
                    <button class="switch-pill" id="sh-camp-sw" type="button" aria-label="Camping-Modus" data-i18n-aria="camp_mode_lbl"></button>
                  </div>

                  <div class="camp-warn hidden" id="sh-camp-low-warn" data-i18n="camp_low_warn">
                    Akkustand liegt unter der Schutzgrenze – automatischer Neustart pausiert.
                  </div>

                  <div class="camp-sub-section hidden" id="sh-camp-duration-wrap">
                    <div class="sheet-row">
                      <span class="sheet-kicker" data-i18n="camp_dur_title">Maximaldauer</span>
                      <span style="font-size:12.5px;font-weight:700;" id="sh-camp-dur-val" data-i18n="camp_dur_unlimited">Unbegrenzt</span>
                    </div>
                    <div class="chip-row cols-6" id="sh-camp-dur-chips">
                      <button class="chip-btn clickable" data-camp-dur="0" type="button" data-i18n="camp_dur_off_chip">∞</button>
                      <button class="chip-btn clickable" data-camp-dur="2" type="button">2 h</button>
                      <button class="chip-btn clickable" data-camp-dur="4" type="button">4 h</button>
                      <button class="chip-btn clickable" data-camp-dur="6" type="button">6 h</button>
                      <button class="chip-btn clickable" data-camp-dur="8" type="button">8 h</button>
                      <button class="chip-btn clickable" data-camp-dur="12" type="button">12 h</button>
                    </div>
                  </div>

                  <div class="camp-sub-section hidden" id="sh-camp-soc-wrap">
                    <div class="sheet-row">
                      <span class="sheet-kicker" data-i18n="battery_guard">Akku-Schutz (Auto-Stopp)</span>
                      <span style="font-size:12.5px;font-weight:700;" id="sh-camp-soc-val">20 %</span>
                    </div>
                    <div class="chip-row" id="sh-camp-soc-chips">
                      <button class="chip-btn clickable" data-minsoc="15" type="button">15 %</button>
                      <button class="chip-btn clickable" data-minsoc="20" type="button">20 %</button>
                      <button class="chip-btn clickable" data-minsoc="25" type="button">25 %</button>
                      <button class="chip-btn clickable" data-minsoc="30" type="button">30 %</button>
                    </div>
                  </div>

                  <div class="camp-sub-section hidden" id="sh-camp-interval-wrap">
                    <details class="clim-fallback-details" id="sh-camp-interval-details">
                      <summary class="clim-fallback-summary" id="sh-camp-interval-summary">
                        <span class="sheet-kicker" id="sh-camp-interval-lbl" data-i18n="restart_interval">Neustart-Intervall</span>
                        <span class="clim-fallback-right">
                          <span id="sh-camp-interval-val">15 Min</span>
                          <ha-icon icon="mdi:chevron-down" class="clim-fallback-chev"></ha-icon>
                        </span>
                      </summary>
                      <div class="chip-row" id="sh-camp-interval-chips" style="margin-top:8px;">
                        <button class="chip-btn clickable" data-interval="10" type="button">10 Min</button>
                        <button class="chip-btn clickable" data-interval="15" type="button">15 Min</button>
                        <button class="chip-btn clickable" data-interval="20" type="button">20 Min</button>
                        <button class="chip-btn clickable" data-interval="25" type="button">25 Min</button>
                      </div>
                    </details>
                  </div>

                  <div class="clim-ignition-note">
                    <ha-icon icon="mdi:car-key"></ha-icon>
                    <span data-i18n="clim_ignition_note">Stoppt automatisch beim Starten der Zündung.</span>
                  </div>
                </div>

                <div class="sheet-hint hidden" id="sh-camp-setup-hint" data-i18n-html="camp_setup_hint_html">
                  <span data-i18n-html="camp_missing_html"><b>Camping-Modus:</b> Hinterlege unter <b>Klima &amp; Timer</b> deinen <b>Camping-Modus Schalter</b> (<code>input_boolean</code> + HA-Automation), damit die Klimatisierung dauerhaft neu gestartet wird.</span>
                </div>
              </div>

            </div>
          </dialog>

          <!-- POPUP 4A: KLIMA-AKKUVERBRAUCH -->
          <dialog class="ev-sheet is-popup" id="popup-climate-usage">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge climate-accent"><ha-icon icon="mdi:snowflake-thermometer"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="clim_usage_title">Akkuverbrauch (Klimatisierung)</div>
                    <div class="sheet-sub" id="sh-clim-popup-sub" data-i18n="clim_usage_sub">Vorklimatisierung &amp; Standverbrauch</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-climate-usage" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="clim-usage-live hidden" id="sh-clim-usage-live"></div>
              <div class="clim-usage-grid">
                <div class="clim-usage-box">
                  <span class="sheet-kicker" data-i18n="clim_usage_total">Gesamt</span>
                  <span class="clim-usage-val" id="sh-clim-total-kwh">0,0 kWh</span>
                  <span class="clim-usage-pct" id="sh-clim-total-pct" data-i18n="zero_bat_pct">0 % Akku</span>
                  <span class="clim-usage-sub" id="sh-clim-total-sub" data-i18n="zero_sessions">0 Vorgänge</span>
                </div>
                <div class="clim-usage-box">
                  <span class="sheet-kicker" data-i18n="clim_usage_last">Letzte</span>
                  <span class="clim-usage-val" id="sh-clim-last-kwh">–</span>
                  <span class="clim-usage-pct" id="sh-clim-last-pct"></span>
                  <span class="clim-usage-sub" id="sh-clim-last-sub" data-i18n="not_recorded_yet">Noch nicht erfasst</span>
                </div>
              </div>
              <div class="standby-foot-row hidden" id="sh-clim-standby-row">
                <span data-i18n="standby_row_lbl">Standverbrauch (ohne Klima)</span>
                <b id="sh-clim-standby-val">0,0 kWh</b>
              </div>
            </div>
          </dialog>

          <!-- ==================== SHEET 5: TAG COLOR WHEEL ==================== -->
          <dialog class="ev-sheet" id="sheet-tag-color">
            <div class="sheet-box" style="max-width:390px;">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:palette-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="tag_color_choose">Tag-Farbe wählen</div>
                    <div class="sheet-sub" id="cw-tag-name">#Tag</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-tag-color" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="sheet-card">
                <div class="cw-wrap">
                  <canvas class="cw-canvas" id="cw-canvas" width="216" height="216"></canvas>
                  <div class="cw-slider-row">
                    <span class="sheet-sub" style="font-size:11px;font-weight:700;">Helligkeit</span>
                    <input type="range" id="cw-val-slider" min="20" max="100" value="91" />
                  </div>
                  <div class="cw-preview-row">
                    <span class="tag-pill active" id="cw-preview-chip">#Tag</span>
                    <span class="tag-chip" id="cw-preview-soft">#Tag</span>
                  </div>
                  <div class="cw-presets" id="cw-presets">
                    ${["#34e887", "#38bdf8", "#6366f1", "#a855f7", "#ec4899", "#ef4444", "#f97316", "#f59e0b", "#eab308", "#14b8a6"]
                      .map((col) => `<button type="button" class="cw-swatch" data-cw-preset="${col}" style="background:${col};"></button>`)
                      .join("")}
                  </div>
                  <div class="cw-hex-row">
                    <input type="text" id="cw-hex-input" maxlength="7" placeholder="#34E887" />
                    <button type="button" class="mini-pill" id="cw-reset-btn" style="padding:8px 10px;">Standard</button>
                    <button type="button" class="cost-save-btn clickable" id="cw-save-btn" style="padding:8px 12px;" data-i18n="save_btn">Speichern</button>
                  </div>
                </div>
              </div>
            </div>
          </dialog>

          <!-- ==================== POPUP 6: SHARE-CARD (PNG / SVG + 500m PRIVACY BLUR) ==================== -->
          <dialog class="ev-sheet is-popup" id="popup-share-card">
            <div class="sheet-box" style="max-width:460px;">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:share-variant-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="share_card_title">Share-Card erstellen</div>
                    <div class="sheet-sub" data-i18n="share_card_sub">Als PNG oder SVG herunterladen · 100 % lokal</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-share-card" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="share-ctrl-row">
                <div class="mini-toggle" id="share-aspect-toggle">
                  <button class="mini-pill active" data-aspect="4:5" type="button">4:5</button>
                  <button class="mini-pill" data-aspect="1:1" type="button">1:1</button>
                </div>
                <div class="mini-toggle" id="share-theme-toggle">
                  <button class="mini-pill active" data-sthe="dark" type="button">Dark</button>
                  <button class="mini-pill" data-sthe="light" type="button">Light</button>
                </div>
                <button type="button" class="share-toggle-chip active" id="share-privacy-btn">
                  <ha-icon icon="mdi:shield-lock-outline"></ha-icon>
                  <span data-i18n="share_privacy_blur">Privacy-Blur (500 m Start/Ziel)</span>
                </button>
                <button type="button" class="share-toggle-chip active" id="share-cost-btn">
                  <ha-icon icon="mdi:cash"></ha-icon>
                  <span data-i18n="share_show_cost">Kosten anzeigen</span>
                </button>
              </div>
              <div class="share-preview-frame" id="share-card-preview"></div>
              <div class="share-action-row">
                <button type="button" class="share-action-btn primary" id="share-dl-png-btn">
                  <ha-icon icon="mdi:image-outline"></ha-icon>
                  <span data-i18n="share_download_png">PNG speichern</span>
                </button>
                <button type="button" class="share-action-btn" id="share-dl-svg-btn">
                  <ha-icon icon="mdi:svg"></ha-icon>
                  <span data-i18n="share_download_svg">SVG speichern</span>
                </button>
                <button type="button" class="share-action-btn hidden" id="share-native-btn">
                  <ha-icon icon="mdi:export-variant"></ha-icon>
                  <span data-i18n="share_native">Teilen</span>
                </button>
              </div>
            </div>
          </dialog>

          <!-- ==================== POPUP 7: CROWD-SOURCED CATALOG PROFILE EXPORT ==================== -->
          <dialog class="ev-sheet is-popup" id="popup-catalog-export">
            <div class="sheet-box" style="max-width:480px;">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:database-export-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="cat_exp_title">Open-EV-Katalog Export</div>
                    <div class="sheet-sub" data-i18n="cat_exp_sub">Anonymisierte 20-°C-Referenzen &amp; 10–80-%-DC-Kurve</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-catalog-export" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="cat-exp-pills" id="cat-exp-pills"></div>
              <div class="sheet-card">
                <label class="sheet-kicker" for="cat-exp-model-inp" data-i18n="cat_exp_model_lbl">Modell &amp; Variante (für den Katalog)</label>
                <input type="text" class="ev-text-input" id="cat-exp-model-inp" style="margin-top:4px;font-size:12.5px;" />
              </div>
              <div class="cat-exp-curve-box" id="cat-exp-curve-box"></div>
              <pre class="cat-exp-pre" id="cat-exp-json-pre"></pre>
              <div class="share-action-row">
                <button type="button" class="share-action-btn primary" id="cat-exp-copy-btn">
                  <ha-icon icon="mdi:content-copy"></ha-icon>
                  <span id="cat-exp-copy-lbl" data-i18n="cat_exp_copy">JSON kopieren</span>
                </button>
                <button type="button" class="share-action-btn" id="cat-exp-dl-btn">
                  <ha-icon icon="mdi:download-outline"></ha-icon>
                  <span data-i18n="cat_exp_download">JSON laden</span>
                </button>
                <a class="share-action-btn" id="cat-exp-gh-link" target="_blank" rel="noopener noreferrer">
                  <ha-icon icon="mdi:github"></ha-icon>
                  <span data-i18n="cat_exp_github">Auf GitHub einreichen</span>
                </a>
              </div>
            </div>
          </dialog>

          <!-- ==================== POPUP 8: FRIENDS COMPARISON (WEBHOOK / MQTT / JSON) ==================== -->
          <dialog class="ev-sheet is-popup" id="popup-friends">
            <div class="sheet-box" style="max-width:480px;">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:account-group-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="friends_title">Freunde-Vergleich</div>
                    <div class="sheet-sub" data-i18n="friends_sub">Peer-to-Peer via Webhook / MQTT · ohne GPS</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-friends" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="fr-list" id="fr-popup-list"></div>
              <div class="sheet-card" id="fr-sync-controls-card">
                <div class="sheet-row">
                  <span class="sheet-kicker" data-i18n="friends_webhook_lbl">Dein eingehender Webhook-Pfad</span>
                  <span class="fr-src-badge" id="fr-mqtt-pill">MQTT</span>
                </div>
                <div class="fr-webhook-box" style="margin-top:6px;">
                  <span class="fr-webhook-code" id="fr-webhook-path">/api/webhook/...</span>
                  <button type="button" class="subtle-toggle-btn clickable" id="fr-copy-webhook-btn" style="padding:4px 8px;">
                    <ha-icon icon="mdi:content-copy" style="--mdc-icon-size:13px;"></ha-icon>
                  </button>
                </div>
                <div class="share-action-row" style="margin-top:8px;">
                  <button type="button" class="share-action-btn primary" id="fr-sync-now-btn">
                    <ha-icon icon="mdi:sync"></ha-icon>
                    <span id="fr-sync-now-lbl" data-i18n="friends_sync_now">Synchronisieren</span>
                  </button>
                  <button type="button" class="share-action-btn" id="fr-copy-self-btn">
                    <ha-icon icon="mdi:code-json"></ha-icon>
                    <span id="fr-copy-self-lbl" data-i18n="friends_copy_mine">Mein Statistik-JSON kopieren</span>
                  </button>
                </div>
              </div>
              <div class="sheet-card">
                <textarea class="fr-import-area" id="fr-import-textarea" data-i18n-ph="friends_import_ph" placeholder="Freund-Statistik-JSON hier einfügen…"></textarea>
                <div class="share-action-row" style="margin-top:8px;">
                  <button type="button" class="share-action-btn" id="fr-import-btn">
                    <ha-icon icon="mdi:account-plus-outline"></ha-icon>
                    <span data-i18n="friends_import_btn">Freund hinzufügen</span>
                  </button>
                  <button type="button" class="share-action-btn" id="fr-open-catalog-btn">
                    <ha-icon icon="mdi:database-export-outline"></ha-icon>
                    <span data-i18n="cat_exp_btn">Fahrzeugprofil exportieren</span>
                  </button>
                </div>
              </div>
            </div>
          </dialog>`;
  }
};
