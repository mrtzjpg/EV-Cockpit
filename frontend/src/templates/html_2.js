export const DomHtml2Mixin = (Base) => class extends Base {
  _domHtmlPart2() {
    return `          <!-- ==================== SHEET 2: LADEN (PLANUNG & HISTORIE) ==================== -->
          <dialog class="ev-sheet" id="sheet-charge">
            <div class="sheet-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:ev-station"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="charge_sheet_title">Laden & Verlauf</div>
                    <div class="sheet-sub" id="sh-charge-status" data-i18n="ex_ready">Bereit</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-charge" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>

              <div class="seg-tabs" id="charge-tabs">
                <button class="seg-tab active" id="charge-tab-plan-btn" data-tab="plan" type="button" data-i18n="tab_planned_charge">Aktiv / Plan</button>
                <button class="seg-tab" data-tab="history" type="button" data-i18n="tab_charge_history">Verlauf</button>
                <button class="seg-tab" data-tab="stats" type="button" data-i18n="tab_charge_stats">Analyse</button>
              </div>

              <div class="sheet-pane" id="charge-pane-plan">
                <div class="sheet-kpi-grid" id="sh-charge-kpi-grid">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="charge_power">Ladeleistung</span>
                    <span class="sheet-mini-val" id="sh-charge-kw">0,0 kW</span>
                    <span class="sheet-mini-sub" id="sh-charge-eta" data-i18n="not_active">Nicht aktiv</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" id="sh-charge-right-kicker" data-i18n="target_limit_lbl">Ziel / Limit</span>
                    <span class="sheet-mini-val" id="sh-charge-limit-read">80 %</span>
                    <span class="sheet-mini-sub" id="sh-charge-soc-read" data-i18n="cur_soc_dash">Aktuell – %</span>
                  </div>
                  <div class="sheet-mini-kpi hidden" id="sh-kpi-added">
                    <span class="sheet-kicker" data-i18n="added_energy_lbl">Nachgeladen</span>
                    <span class="sheet-mini-val" id="sh-live-added-km">+0 km</span>
                    <span class="sheet-mini-sub" id="sh-live-added-kwh">+0,0 kWh</span>
                  </div>
                  <div class="sheet-mini-kpi hidden" id="sh-kpi-rate">
                    <span class="sheet-kicker" data-i18n="charge_rate_lbl">Laderate</span>
                    <span class="sheet-mini-val" id="sh-live-km-rate">0 km/h</span>
                    <span class="sheet-mini-sub" id="sh-live-km-min">0,0 km/Min</span>
                  </div>
                </div>

                <div class="cp-status-banner hidden" id="sh-cp-status-banner">
                  <ha-icon id="sh-cp-status-ico" icon="mdi:clock-check-outline"></ha-icon>
                  <span id="sh-cp-status-txt" data-i18n="ex_ready">Bereit</span>
                </div>

                <div class="sheet-card hidden" id="sh-live-curve-card">
                  <div class="sheet-row">
                    <span class="live-head-left">
                      <span class="live-dot"></span>
                      <span class="sheet-kicker" data-i18n="live_curve_title">Aktuelle Ladekurve</span>
                    </span>
                    <button type="button" class="tapering-pill clickable hidden" id="sh-live-tapering-btn" title="DC-Tapering-Korrektur für Restzeit ein-/ausschalten" data-i18n-title="tapering_toggle_aria">
                      <ha-icon icon="mdi:chart-bell-curve"></ha-icon>
                      <span id="sh-live-tapering-lbl">Tapering</span>
                    </button>
                  </div>
                  <div class="sheet-sub" id="sh-live-curve-meta" style="font-weight:700;margin-top:-6px;">DC</div>
                  <div id="sh-live-curve-chart"></div>
                  <div class="live-basis-note" id="sh-live-cons-basis"></div>
                </div>

                <div class="sheet-card" id="sh-limit-card">
                  <div class="sheet-row">
                    <div>
                      <div class="sheet-kicker" id="sh-limit-title" data-i18n="charge_limit_title">Ladelimit</div>
                      <div class="sheet-sub" id="sh-limit-sub" data-i18n="limit_sub_edit">Maximaler Ziel-Ladestand (5-%-Schritte)</div>
                    </div>
                    <div style="display:flex;align-items:center;gap:10px;">
                      <button class="switch-pill hidden" id="sh-ha-limit-sw" type="button" aria-label="HA-Ladelimit aktiv" data-i18n-aria="ha_charge_limit_active"></button>
                      <div class="limit-val" id="sh-limit-val">80 %</div>
                    </div>
                  </div>
                  <input type="range" class="ev-slider" id="sh-limit-slider" min="20" max="100" step="5" value="80" />
                  <div class="slider-scale">
                    <span>20 %</span><span>40 %</span><span>60 %</span><span>80 %</span><span>100 %</span>
                  </div>
                  <div class="chip-row" id="sh-limit-chips">
                    <button class="chip-btn clickable" data-limit="60" type="button">60 %</button>
                    <button class="chip-btn clickable" data-limit="80" type="button">80 %</button>
                    <button class="chip-btn clickable" data-limit="90" type="button">90 %</button>
                    <button class="chip-btn clickable" data-limit="100" type="button">100 %</button>
                  </div>
                  <div class="cl-sync-bar hidden" id="sh-limit-sync-bar"></div>
                </div>
                <div class="sheet-hint hidden" id="sh-limit-hint" data-i18n-html="limit_hint_html">
                  <span data-i18n-html="charge_limit_missing_html">Hinterlege unter <b>Laden, Limit & Timer</b> eine <b>Ladelimit-Entität</b>, um das generelle Limit hier per Slider anzupassen.</span>
                </div>

                <div class="sheet-card hidden" id="sh-evcc-card">
                  <div class="sheet-row">
                    <span class="sheet-kicker" data-i18n="evcc_title">EVCC Ladepunkt</span>
                    <span class="evcc-badge-pill" id="sh-evcc-badge">EVCC</span>
                  </div>
                  <div class="evcc-mode-row hidden" id="sh-evcc-modes"></div>
                  <div class="hidden" id="sh-evcc-solar-wrap">
                    <div class="evcc-solar-bar"><div class="evcc-solar-fill" id="sh-evcc-solar-fill"></div></div>
                    <div class="evcc-solar-text" id="sh-evcc-solar-text"></div>
                  </div>
                  <div class="evcc-meta-line hidden" id="sh-evcc-meta-row"></div>
                </div>

                <div class="sheet-card hidden" id="sh-charge-timer-card">
                  <div class="sheet-row">
                    <div>
                      <div class="sheet-kicker" data-i18n="scheduled_departure">Geplante Abfahrtszeit</div>
                      <div class="sheet-sub" id="sh-charge-timer-sub" data-i18n="charge_before_dep">Rechtzeitig vor Abfahrt laden</div>
                    </div>
                    <button class="switch-pill hidden" id="sh-charge-timer-sw" type="button" aria-label="Lade-Timer"></button>
                  </div>
                  <div class="sheet-row hidden" id="sh-charge-timer-time-row">
                    <span style="font-size:13px;font-weight:600;" data-i18n="departure">Abfahrt</span>
                    <input type="time" class="ev-time" id="sh-charge-timer-input" />
                  </div>
                  <div class="cp-quick-row hidden" id="sh-cp-quick-row">
                    <span class="cp-rec-pill hidden" id="sh-cp-rec-pill">11 kW</span>
                    <button class="split-pill clickable hidden" id="sh-cp-red-btn" type="button">5,5 kW</button>
                    <button class="split-pill clickable hidden" id="sh-cp-climate-sync-btn" type="button" data-i18n="cp_precond_btn">Vorklimatisieren</button>
                  </div>
                  <div class="cp-phase-badge is-warn hidden" id="sh-cp-warn-badge">
                    <ha-icon icon="mdi:alert-outline"></ha-icon>
                    <span id="sh-cp-warn-txt"></span>
                  </div>
                  <details class="cp-adv-details hidden" id="sh-cp-advanced">
                    <summary class="cp-adv-summary">
                      <span>Erweiterte Optionen</span>
                      <span class="cp-adv-meta" id="sh-cp-adv-summary" data-i18n="cp_default_summary">Einmal · Ruhe-Pause</span>
                    </summary>
                    <div class="cp-divider">
                      <div class="cp-tier-grid hidden" id="sh-cp-tiers"></div>
                      <div class="sheet-sub hidden" id="sh-cp-rec-note"></div>
                      <div id="sh-cp-controls" class="cp-ctrl-stack">
                        <div class="cp-ctrl-row">
                          <span class="cp-ctrl-lbl">Wiederholung</span>
                          <div class="tag-split-pills" id="sh-cp-repeat-pills">
                            <button class="split-pill clickable" data-cp-repeat="once" type="button" data-i18n="cp_rep_once">Einmal</button>
                            <button class="split-pill clickable" data-cp-repeat="weekdays" type="button" data-i18n="cp_rep_weekdays">Mo–Fr</button>
                            <button class="split-pill clickable" data-cp-repeat="daily" type="button" data-i18n="cp_rep_daily">Täglich</button>
                          </div>
                        </div>
                        <div class="cp-ctrl-row">
                          <span class="cp-ctrl-lbl">Lade-Strategie</span>
                          <div class="tag-split-pills" id="sh-cp-pause-pills">
                            <button class="split-pill clickable" data-cp-pause="off" type="button" data-i18n="cp_mode_continuous">Durchgehend</button>
                            <button class="split-pill clickable" data-cp-pause="auto" type="button" data-i18n="cp_mode_rest">Ruhe-Pause</button>
                            <button class="split-pill clickable" data-cp-pause="public_stay" type="button" data-i18n="cp_mode_public">Öffentl. Säule</button>
                          </div>
                        </div>
                        <div class="cp-ctrl-help" data-i18n="cp_mode_hint">Ruhe-Pause lädt erst kurz vor Abfahrt fertig (schont Akku / günstiger Tarif); Öffentl. Säule dehnt die Ladedauer gegen Blockiergebühren.</div>
                        <div class="cp-ctrl-row">
                          <span class="cp-ctrl-lbl">Sofort-Reserve</span>
                          <div class="tag-split-pills" id="sh-cp-minsoc-pills">
                            <button class="split-pill clickable" data-cp-minsoc="0" type="button" data-i18n="off">Aus</button>
                            <button class="split-pill clickable" data-cp-minsoc="30" type="button">30 %</button>
                            <button class="split-pill clickable" data-cp-minsoc="40" type="button">40 %</button>
                            <button class="split-pill clickable" data-cp-minsoc="50" type="button">50 %</button>
                            <button class="split-pill clickable" data-cp-minsoc="60" type="button">60 %</button>
                          </div>
                        </div>
                        <div class="cp-ctrl-help" data-i18n="cp_reserve_hint">Lädt sofort bis zum gewählten Stand und pausiert erst danach bis vor Abfahrt.</div>
                        <div class="cp-ctrl-row">
                          <span class="cp-ctrl-lbl" data-i18n="cp_move_car_alert">Umpark-Warnung</span>
                          <div class="tag-split-pills" id="sh-cp-alert-pills">
                            <button class="split-pill clickable" data-cp-alert="0" type="button" data-i18n="off">Aus</button>
                            <button class="split-pill clickable" data-cp-alert="15" type="button">15 Min.</button>
                          </div>
                        </div>
                        <div class="cp-ctrl-row hidden" id="sh-cp-auto-red-row">
                          <span class="cp-ctrl-lbl" data-i18n="cp_auto_55">5,5 kW automatisch</span>
                          <button class="split-pill clickable" id="sh-cp-auto-red-btn" type="button">Auto</button>
                        </div>
                      </div>
                      <details class="cp-sub-log hidden" id="sh-planner-log-details">
                        <summary class="cp-log-summary">
                          <span style="display:inline-flex;align-items:center;gap:6px;--mdc-icon-size:16px;">
                            <ha-icon icon="mdi:clipboard-text-clock-outline"></ha-icon>
                            <span id="sh-cp-log-title" data-i18n="cp_log_title">Nacht- &amp; Planer-Protokoll</span>
                          </span>
                          <span class="eff-trend-pill" id="sh-cp-log-count">0</span>
                        </summary>
                        <div class="cp-log-list" id="sh-cp-log-list"></div>
                        <div class="cp-log-actions">
                          <button class="split-pill clickable" id="sh-cp-log-copy" type="button" data-i18n="cp_log_copy">Log kopieren</button>
                          <button class="split-pill clickable" id="sh-cp-log-clear" type="button">Leeren</button>
                        </div>
                      </details>
                    </div>
                  </details>
                </div>

                <button class="sheet-cta clickable hidden" id="sh-charge-toggle" type="button">
                  <ha-icon icon="mdi:lightning-bolt"></ha-icon>
                  <span id="sh-charge-toggle-text" data-i18n="start_charge">Ladevorgang starten</span>
                </button>

                <div class="sheet-hint hidden" id="sh-charge-plan-hint" data-i18n-html="charge_plan_hint_html">
                  <span data-i18n-html="cp_missing_html">Hinterlege unter <b>Laden, Limit & Timer</b> deinen <b>Abfahrts-Timer</b> oder <b>Lade-Schalter</b>, um geplantes Laden hier zu steuern.</span>
                </div>
              </div>

              <div class="sheet-pane hidden" id="charge-pane-stats">
                <div class="sheet-card">
                  <div class="sheet-row">
                    <span class="sheet-kicker" data-i18n="evaluation">Auswertung</span>
                    <div class="mini-toggle" id="sh-cstats-period-toggle">
                      <button class="mini-pill active" data-cperiod="month" type="button" data-i18n="period_month">Monatlich</button>
                      <button class="mini-pill" data-cperiod="year" type="button" data-i18n="period_year">Jährlich</button>
                      <button class="mini-pill" data-cperiod="all" type="button" data-i18n="period_all">Absolut</button>
                    </div>
                  </div>
                  <div class="cal-head" id="sh-cstats-period-nav">
                    <button class="cal-nav" id="sh-cstats-period-prev" type="button" aria-label="Vorheriger Zeitraum" data-i18n-aria="prev_period">
                      <ha-icon icon="mdi:chevron-left"></ha-icon>
                    </button>
                    <div class="cal-month-title" id="sh-cstats-period-label">Dezember 2026</div>
                    <button class="cal-nav" id="sh-cstats-period-next" type="button" aria-label="Nächster Zeitraum" data-i18n-aria="next_period">
                      <ha-icon icon="mdi:chevron-right"></ha-icon>
                    </button>
                  </div>
                  <div id="sh-cstats-bars"></div>
                </div>

                <div class="sheet-kpi-grid">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="charged_energy">Geladene Energie</span>
                    <span class="sheet-mini-val" id="sh-cs-kwh">– kWh</span>
                    <span class="sheet-mini-sub" id="sh-cs-kwh-sub">–</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="cstats_sessions_lbl">Ladevorgänge</span>
                    <span class="sheet-mini-val" id="sh-cs-count">–</span>
                    <span class="sheet-mini-sub" id="sh-cs-count-sub">–</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="cstats_duration_lbl">Ladedauer</span>
                    <span class="sheet-mini-val" id="sh-cs-dur">–</span>
                    <span class="sheet-mini-sub" id="sh-cs-dur-sub">–</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="cstats_power_hub_lbl">Leistung &amp; Hub</span>
                    <span class="sheet-mini-val" id="sh-cs-kw">–</span>
                    <span class="sheet-mini-sub" id="sh-cs-kw-sub">–</span>
                  </div>
                </div>

                <button type="button" class="st-compact-bar clickable" id="sh-cstats-acdc-open-btn">
                  <div style="min-width:0;flex:1;">
                    <div class="sheet-kicker" data-i18n="cstats_acdc_title">AC vs. DC Aufteilung</div>
                    <div class="sheet-sub" id="sh-cstats-acdc-compact-sub" style="font-weight:700;color:var(--ev-text);margin-top:2px;">–</div>
                  </div>
                  <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:17px;"></ha-icon>
                </button>
              </div>

              <div class="sheet-pane hidden" id="charge-pane-history">
                <div class="source-banner hidden" id="charge-source-badge"></div>

                <div class="sheet-row" style="gap:6px;flex-wrap:wrap;">
                  <span class="sheet-kicker" data-i18n="view_lbl">Ansicht</span>
                  <div style="display:flex;align-items:center;gap:6px;margin-left:auto;">
                    <button class="merge-toggle-btn hidden" id="charge-merge-toggle" type="button">
                      <ha-icon icon="mdi:source-merge" style="--mdc-icon-size:14px;"></ha-icon>
                      <span data-i18n="charge_merge_btn">Ladungen verbinden</span>
                    </button>
                    <div class="mini-toggle" id="charge-view-toggle">
                      <button class="mini-pill active" data-view="calendar" type="button">
                        <ha-icon icon="mdi:calendar-month"></ha-icon><span data-i18n="calendar">Kalender</span>
                      </button>
                      <button class="mini-pill" data-view="list" type="button">
                        <ha-icon icon="mdi:format-list-bulleted"></ha-icon><span data-i18n="list">Liste</span>
                      </button>
                    </div>
                  </div>
                </div>

                <div class="merge-toolbar hidden" id="charge-merge-bar">
                  <div class="sheet-sub" style="font-size:11.5px;color:var(--ev-text);" data-i18n="charge_merge_hint">
                    Wähle 2 oder mehr Ladevorgänge aus, um sie zu einem Ladevorgang inkl. Ladekurve &amp; Pausen zusammenzulegen.
                  </div>
                  <div class="sheet-sub hidden" id="charge-merge-error" style="font-size:11.5px;color:#f59e0b;font-weight:700;"></div>
                  <div class="merge-toolbar-row">
                    <button class="merge-toggle-btn" id="charge-merge-cancel" type="button" data-i18n="merge_cancel_btn">Abbrechen</button>
                    <button class="merge-confirm-btn" id="charge-merge-confirm" type="button" disabled>
                      <ha-icon icon="mdi:check" style="--mdc-icon-size:15px;"></ha-icon>
                      <span id="charge-merge-confirm-lbl" data-i18n="merge_2_charges">2 Ladungen verbinden</span>
                    </button>
                  </div>
                </div>

                <div class="sheet-card" id="charge-cal-wrap">
                  <div class="cal-head">
                    <button class="cal-nav" id="cal-prev" type="button"><ha-icon icon="mdi:chevron-left"></ha-icon></button>
                    <div class="cal-month-title" id="cal-month-label">November 2026</div>
                    <button class="cal-nav" id="cal-next" type="button"><ha-icon icon="mdi:chevron-right"></ha-icon></button>
                  </div>
                  <div class="cal-grid" id="cal-grid"></div>
                  <div class="hist-list" id="cal-day-detail"></div>
                </div>

                <div class="hist-list hidden" id="charge-list-wrap">
                  <div class="hist-list" id="charge-list-items"></div>
                </div>
              </div>
            </div>
          </dialog>

          <!-- ==================== SHEET 2B: LADEKURVE DETAIL ==================== -->
          <dialog class="ev-sheet" id="sheet-charge-curve">
            <div class="sheet-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap" style="min-width:0;flex:1;">
                  <span class="sheet-badge"><ha-icon icon="mdi:lightning-bolt"></ha-icon></span>
                  <div style="min-width:0;flex:1;">
                    <div class="title-edit-row">
                      <div class="sheet-title" id="cc-title" style="white-space:normal;line-height:1.22;overflow-wrap:break-word;" data-i18n="charge_curve">Ladekurve</div>
                      <button class="title-edit-btn" id="cc-title-edit-btn" type="button" aria-label="Namen bearbeiten" data-i18n-aria="edit_name_title">
                        <ha-icon icon="mdi:pencil-outline" style="--mdc-icon-size:14px;"></ha-icon>
                      </button>
                    </div>
                    <button type="button" class="cc-addr-link hidden" id="cc-addr-btn">
                      <ha-icon icon="mdi:map-marker-outline"></ha-icon>
                      <span id="cc-addr-txt"></span>
                    </button>
                    <div class="sheet-sub" id="cc-sub">Details</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-charge-curve" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>

              <div class="title-edit-box stacked hidden" id="cc-title-edit-box">
                <span class="cc-edit-lbl">CPO / Betreiber</span>
                <input type="text" id="cc-title-input" placeholder="CPO / Betreiber (z. B. IONITY, EnBW)" />
                <span class="cc-edit-lbl" style="margin-top:2px;" data-i18n="cc_addr_lbl">Adresse / Ort</span>
                <input type="text" id="cc-addr-input" placeholder="Adresse oder Ort" data-i18n-ph="cc_addr_ph" />
                <div class="title-edit-actions">
                  <button type="button" class="cost-save-btn clickable" id="cc-title-save" style="padding:7px 12px;" data-i18n="save" data-i18n="save_btn">Speichern</button>
                  <button type="button" class="mini-pill" id="cc-addr-resolve" style="padding:7px 10px;display:inline-flex;align-items:center;gap:4px;">
                    <ha-icon icon="mdi:map-search-outline" style="--mdc-icon-size:14px;"></ha-icon>
                    <span>Suchen &amp; Zuordnen</span>
                  </button>
                  <button type="button" class="mini-pill" id="cc-title-cancel" style="padding:7px 10px;margin-left:auto;">✕</button>
                </div>
              </div>

              <div class="sheet-kpi-grid cols-3">
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="peak">Peak</span>
                  <span class="sheet-mini-val" id="cc-peak">– kW</span>
                  <span class="sheet-mini-sub" data-i18n="peak_sub">Spitze</span>
                </div>
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="avg_short">Schnitt</span>
                  <span class="sheet-mini-val" id="cc-avg">– kW</span>
                  <span class="sheet-mini-sub" data-i18n="avg_sub">Durchschnitt</span>
                </div>
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="charged">Geladen</span>
                  <span class="sheet-mini-val" id="cc-kwh">– kWh</span>
                  <span class="sheet-mini-sub" id="cc-kwh-sub" data-i18n="energy">Energie</span>
                </div>
              </div>

              <div class="sheet-card">
                <div class="sheet-row">
                  <span class="sheet-kicker" data-i18n="charge_power_axis">Ladeleistung (kW / %)</span>
                  <span class="sheet-sub" id="cc-soc-range" style="font-weight:700;" data-i18n="start_end_lbl">Start–Ende</span>
                </div>
                <div id="cc-chart"></div>
                <div class="sheet-sub" id="cc-meta" style="text-align:center;font-weight:600;"></div>
                <div class="tag-chip-row hidden" id="cc-tags-preview" style="justify-content:center;margin-top:6px;"></div>
                <div class="ice-charge-note hidden" id="cc-ice-note"></div>
              </div>

              <div class="td-action-row">
                <button type="button" class="subtle-toggle-btn clickable" id="cc-edit-toggle" style="justify-content:center;">
                  <ha-icon icon="mdi:tune-variant" style="--mdc-icon-size:15px;"></ha-icon>
                  <span data-i18n="cc_edit_toggle_lbl">Kosten, Ökostrom &amp; Tags</span>
                </button>
                <button class="sheet-cta clickable hidden" id="cc-unmerge-btn" type="button" style="padding:8px 10px;">
                  <ha-icon icon="mdi:source-branch"></ha-icon>
                  <span data-i18n="charge_unmerge_btn">Aufteilen</span>
                </button>
              </div>
              <div class="sheet-sub" id="cc-source-note" style="text-align:center;"></div>
            </div>
          </dialog>

          <!-- POPUP 2B-EDIT: LADEVORGANG BEARBEITEN (KOSTEN, ÖKOSTROM, TAGS) -->
          <dialog class="ev-sheet is-popup" id="popup-charge-edit">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:tune-variant"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="enter_charge_cost">Ladevorgang bearbeiten</div>
                    <div class="sheet-sub" id="cc-cost-rate" style="font-weight:700;color:var(--ev-accent-fg);">– ct/kWh</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-charge-edit" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="sheet-card">
                <div class="sheet-kicker" data-i18n="enter_charge_cost">Ladekosten eintragen</div>
                <div class="cost-edit-row">
                  <div class="cost-input-wrap">
                    <input type="number" class="ev-num-input" id="cc-cost-input" min="0" step="0.01" inputmode="decimal" placeholder="0,00" />
                    <span class="cost-unit" data-currency-sym>€</span>
                  </div>
                  <button type="button" class="cost-save-btn clickable" id="cc-cost-save" data-i18n="save" data-i18n="save_btn">Speichern</button>
                </div>
                <div class="green-toggle-row" style="margin-top:8px;">
                  <button type="button" class="green-toggle-btn hidden" id="cc-green-toggle" data-i18n-html="green_power_toggle"><ha-icon class="ev-ico-inline tone-accent" icon="mdi:sprout"></ha-icon>100 % Ökostrom (0 g CO₂)</button>
                </div>
              </div>
              <div class="sheet-card">
                <div class="sheet-kicker" id="cc-kwh-edit-lbl" data-i18n="gross_energy_lbl">Geladene Energie (Brutto / Säule)</div>
                <div class="cost-edit-row">
                  <div class="cost-input-wrap">
                    <input type="number" class="ev-num-input" id="cc-kwh-input" min="0.5" max="250" step="0.1" inputmode="decimal" placeholder="0,0" />
                    <span class="cost-unit">kWh</span>
                  </div>
                  <button type="button" class="cost-save-btn clickable" id="cc-kwh-save" data-i18n="save" data-i18n="save_btn">Speichern</button>
                </div>
                <div class="sheet-sub" id="cc-kwh-loss-preview" style="margin-top:6px;font-size:11px;">–</div>
              </div>
              <div class="sheet-card hidden" id="cc-meta-card">
                <div class="sheet-kicker" data-i18n="tags_color_lbl">Tags (Farbpunkt antippen für Color Wheel)</div>
                <div class="tag-chip-row" id="cc-tags-list"></div>
                <div class="tag-chip-row hidden" id="cc-tags-suggest"></div>
                <div class="meta-input-row">
                  <input type="text" id="cc-tag-input" placeholder="Tag hinzufügen" data-i18n-ph="tag_add_ph" />
                  <button type="button" class="meta-add-btn" id="cc-tag-add-btn">+ Tag</button>
                </div>
              </div>
            </div>
          </dialog>

          <!-- POPUP 2C: AC VS. DC AUFTEILUNG -->
          <dialog class="ev-sheet is-popup" id="popup-charge-acdc">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:ev-plug-ccs2"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="cstats_acdc_title">AC vs. DC Aufteilung</div>
                    <div class="sheet-sub" id="sh-cstats-acdc-popup-sub" data-i18n="cc_footer_note">Energie, Dauer &amp; Ladeleistung</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-charge-acdc" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div id="sh-cstats-acdc-donut"></div>
              <div id="sh-cstats-acdc-details" style="margin-top:4px;"></div>
            </div>
          </dialog>
`;
  }
};
