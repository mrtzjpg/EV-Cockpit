export const DomHtml1Mixin = (Base) => class extends Base {
  _domHtmlPart1({ layoutClass, posClass, accent, fontStack }) {
    return `
        <div class="ev-root" id="ev-root" part="root">
          <div class="card ${layoutClass} ${posClass}" id="ev-card-frame" part="card">
            <div class="wr-hero-banner hidden" id="wrapped-hero-banner">
              <button type="button" class="wr-hero-banner-main" id="wrapped-hero-open">
                <ha-icon icon="mdi:creation"></ha-icon>
                <span id="wrapped-hero-text"></span>
              </button>
              <button type="button" class="wr-hero-dismiss" id="wrapped-hero-dismiss" aria-label="Close">
                <ha-icon icon="mdi:close"></ha-icon>
              </button>
            </div>
            <div class="wr-hero-banner is-wn hidden" id="whats-new-banner">
              <button type="button" class="wr-hero-banner-main" id="whats-new-open">
                <ha-icon icon="mdi:bullhorn-variant-outline"></ha-icon>
                <span id="whats-new-text"></span>
              </button>
              <button type="button" class="wr-hero-dismiss" id="whats-new-dismiss" aria-label="Close">
                <ha-icon icon="mdi:close"></ha-icon>
              </button>
            </div>
            <div class="tiles-grid" id="tiles-grid" part="grid">
              <!-- KACHEL: HERO -->
              <div class="tile-slot" id="slot-hero" data-tile="hero" data-size="4x2" part="tile-hero">
                <button class="hero-only-btn clickable" id="hero-only-btn" type="button" title="Fahrzeug & Akku öffnen" data-i18n-title="aria_open_hero">
                  <span class="icon-badge"><ha-icon id="hero-only-icon" icon="mdi:car-electric"></ha-icon></span>
                </button>
                <div class="tile-hero-inner">
                  <div class="hero-top">
                    <div>
                      <div class="car-title" id="title"></div>
                      <div class="car-subtitle" id="subtitle"></div>
                    </div>
                    <div class="hero-top-actions">
                      <button class="settings-badge clickable hidden" id="settings-btn" type="button" title="Einstellungen" data-i18n-title="set_sheet_title" aria-label="Einstellungen" data-i18n-aria="set_sheet_title">
                        <ha-icon icon="mdi:cog-outline"></ha-icon>
                      </button>
                      <div class="hero-status-rail hidden" id="hero-status-rail"></div>
                      <button class="lock-badge clickable hidden" id="lock-badge" type="button" title="Verriegelungsstatus" aria-label="Verriegelungsstatus">
                        <ha-icon id="lock-badge-icon" icon="mdi:lock"></ha-icon>
                      </button>
                      <button class="status-pill pill-idle clickable" id="status-pill" part="status-pill" type="button" title="Tippen zum Aktualisieren" data-i18n-title="aria_refresh">
                        <ha-icon id="pill-icon" icon="mdi:refresh"></ha-icon>
                        <span id="pill-text" data-i18n="refresh">Aktualisieren</span>
                      </button>
                    </div>
                  </div>

                  <div class="odo-center-wrap hidden" id="odo-above">
                    <button class="odo-pill clickable" id="odo-above-btn" part="odo-pill" type="button" title="Fahrtenbuch öffnen" data-i18n-title="aria_open_trips">
                      <ha-icon icon="mdi:speedometer"></ha-icon>
                      <span class="odo-val">– km</span>
                    </button>
                  </div>

                  <div class="car-stage" id="car-stage" part="car-stage">
                    <div class="car-aura"></div>
                    <button class="car-btn" id="car-btn" type="button" title="Akku & Reichweite öffnen" data-i18n-title="aria_open_battery">
                      <img class="hero-car" id="car-img" alt="Fahrzeug" data-i18n-alt="alt_vehicle" />
                    </button>
                  </div>
                </div>
              </div>

              <!-- KACHEL: AKKU -->
              <div class="tile-slot" id="slot-battery" data-tile="battery" data-size="2x2" part="tile-battery">
                <button class="tile-battery clickable" id="tile-battery" type="button" title="Akku, Verbrauch & Ladelimit" data-i18n-title="aria_open_battery">
                  <span class="tile-only-icon" id="bat-only-badge"><ha-icon id="bat-only-icon" icon="mdi:battery-charging"></ha-icon></span>
                  <div class="bat-comet-body">
                    <div class="bat-metrics-col">
                      <div>
                        <div class="bat-metric-lbl" data-i18n="battery_lbl">Akku</div>
                        <div class="soc-big"><b id="soc-val">–</b><span>%</span></div>
                      </div>
                      <div id="range-inline-wrap">
                        <div class="bat-metric-lbl" data-i18n="range_lbl">Reichweite</div>
                        <div class="range-inline"><b id="range-val">–</b><span id="range-unit">km</span></div>
                      </div>
                    </div>

                    <!-- Große Sparkline rechts neben den Werten, links weich ausblendend -->
                    <div class="mini-spark-col" id="mini-soc-sparkline"></div>
                  </div>

                  <div class="bar-wrap" id="bar-wrap">
                    <div class="bar-track">
                      <div class="bar-fill" id="bar-fill"></div>
                      <div class="bar-mark-80" id="bar-mark-80"></div>
                    </div>
                  </div>

                  <div class="battery-foot">
                    <span id="foot-left" data-i18n="ready">Fahrbereit</span>
                    <b id="foot-right"></b>
                  </div>
                </button>
              </div>

              <!-- KACHEL: VERBRAUCH -->
              <div class="tile-slot" id="slot-consumption" data-tile="consumption" data-size="2x1" part="tile-consumption">
                <button class="kpi-tile clickable" id="tile-consumption" type="button" title="Verbrauch & Kosten öffnen" data-i18n-title="aria_open_cons">
                  <div class="kpi-head">
                    <div class="tile-label-wrap">
                      <span class="icon-badge"><ha-icon icon="mdi:chart-areaspline"></ha-icon></span>
                      <span data-i18n="tile_consumption">Verbrauch</span>
                    </div>
                    <span class="kpi-pill-tag hidden" id="kpi-cons-trend"></span>
                  </div>
                  <div class="kpi-body">
                    <div class="kpi-metrics">
                      <div class="kpi-value"><span id="kpi-cons-val">–</span><span class="kpi-unit" id="kpi-cons-unit">kWh/100 km</span></div>
                      <div class="kpi-sub" id="kpi-cost-sub">– € / 100 km</div>
                    </div>
                    <div class="kpi-viz kpi-spark-viz" id="mini-cons-sparkline"></div>
                  </div>
                </button>
              </div>

              <!-- KACHEL: FAHRTENBUCH -->
              <div class="tile-slot" id="slot-trips" data-tile="trips" data-size="2x1" part="tile-trips">
                <button class="kpi-tile clickable" id="tile-trips" type="button" title="Fahrtenbuch öffnen" data-i18n-title="aria_open_trips">
                  <div class="kpi-head">
                    <div class="tile-label-wrap">
                      <span class="icon-badge"><ha-icon icon="mdi:road-variant"></ha-icon></span>
                      <span data-i18n="tile_trips">Fahrtenbuch</span>
                    </div>
                    <span class="kpi-pill-tag hidden" id="kpi-trips-badge"></span>
                  </div>
                  <div class="kpi-body">
                    <div class="kpi-metrics">
                      <div class="kpi-value"><span id="kpi-week-val">–</span><span class="kpi-unit" id="kpi-week-unit">km</span></div>
                      <div class="kpi-sub" id="kpi-trips-sub" data-i18n="last_7_days">Letzte 7 Tage</div>
                    </div>
                    <div class="kpi-viz kpi-bars-viz" id="mini-trips-bars"></div>
                  </div>
                </button>
              </div>

              <!-- KACHEL: KLIMA -->
              <div class="tile-slot" id="slot-climate" data-tile="climate" data-size="2x1" part="tile-climate">
                <button class="action-btn clickable" id="btn-climate" type="button">
                  <div class="action-left">
                    <span class="icon-badge"><ha-icon class="climate-fan" icon="mdi:fan"></ha-icon></span>
                    <div class="action-text">
                      <span class="action-title" data-i18n="tile_climate">Klima</span>
                      <span class="action-sub" id="climate-sub" data-i18n="ctl_short">Steuern</span>
                    </div>
                  </div>
                  <ha-icon class="action-chevron" icon="mdi:chevron-right"></ha-icon>
                </button>
              </div>

              <!-- KACHEL: LADEN -->
              <div class="tile-slot" id="slot-charge" data-tile="charge" data-size="2x1" part="tile-charge">
                <button class="action-btn clickable" id="btn-charge" type="button">
                  <div class="action-left">
                    <span class="icon-badge"><ha-icon icon="mdi:calendar-clock"></ha-icon></span>
                    <div class="action-text">
                      <span class="action-title" data-i18n="tile_charge">Laden</span>
                      <span class="action-sub" id="charge-sub" data-i18n="plan_history">Planen & Verlauf</span>
                    </div>
                  </div>
                  <ha-icon class="action-chevron" icon="mdi:chevron-right"></ha-icon>
                </button>
              </div>

              <!-- KACHEL: STANDORT -->
              <div class="tile-slot" id="slot-location" data-tile="location" data-size="4x1" part="tile-location">
                <button class="loc-card clickable" id="loc-btn" type="button">
                  <svg class="loc-map-bg" id="loc-map-bg" viewBox="0 0 200 80" preserveAspectRatio="none" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M10 15 L75 30 L140 10 L195 25"/>
                    <path d="M0 55 L60 45 L125 65 L200 50"/>
                    <path d="M55 0 L75 30 L60 80"/>
                    <path d="M135 0 L125 65 L150 80"/>
                    <circle cx="125" cy="40" r="14" stroke-dasharray="3 3"/>
                  </svg>
                  <div class="loc-real-map hidden" id="loc-real-map" aria-hidden="true">
                    <div class="loc-real-mask">
                      <div class="loc-real-tiles" id="loc-real-tiles"></div>
                    </div>
                    <span class="loc-map-pin" id="loc-map-pin"></span>
                  </div>
                  <div class="loc-left">
                    <span class="icon-badge"><ha-icon icon="mdi:map-marker-outline"></ha-icon></span>
                    <div class="loc-text-col">
                      <span class="loc-kicker" data-i18n="tile_location">Standort</span>
                      <span class="loc-name" id="loc-text" data-i18n="loc_unknown">Standort unbekannt</span>
                    </div>
                  </div>
                  <div class="route-pill">
                    <span data-i18n="route">Route</span>
                    <ha-icon icon="mdi:navigation-variant-outline"></ha-icon>
                  </div>
                </button>
              </div>
                        <button type="button" class="ev-card-ver-badge" id="ev-card-ver-badge" title="Was ist neu?" data-i18n-title="wn_ver_tip">v0.15.1</button>
          </div>
          </div>

          <!-- ==================== SHEET 1: AKKU, REICHWEITE & LIMIT ==================== -->
          <dialog class="ev-sheet" id="sheet-battery">
            <div class="sheet-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:battery-charging"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="tile_battery">Akku &amp; Reichweite</div>
                    <div class="sheet-sub" id="sh-bat-status" data-i18n="ready">Fahrbereit</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-battery" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>

              <div class="seg-tabs hidden" id="bat-tabs">
                <button class="seg-tab active" data-battab="battery" type="button" data-i18n="tab_battery">Akku</button>
                <button class="seg-tab" data-battab="v2x" id="bat-tab-v2x" type="button" data-i18n="tab_v2x">V2L / V2X</button>
              </div>

              <div class="sheet-pane" id="bat-pane-main">
                <div class="sheet-kpi-grid">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="battery_lbl">Akku</span>
                    <span class="sheet-mini-val" id="sh-bat-soc">– %</span>
                    <span class="sheet-mini-sub" id="sh-bat-kwh">~0 kWh</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="range_lbl">Reichweite</span>
                    <span class="sheet-mini-val" id="sh-bat-range">– km</span>
                    <span class="sheet-mini-sub" id="sh-bat-100">~– km (100%)</span>
                  </div>
                </div>

                <div class="sheet-card">
                  <div class="sheet-row">
                    <span class="sheet-kicker" data-i18n="soc_history">Akkustand-Verlauf</span>
                    <div class="mini-toggle" id="sh-soc-range-toggle">
                      <button class="mini-pill active" data-range="24h" type="button" data-i18n="range_24h">24 Std.</button>
                      <button class="mini-pill" data-range="10d" type="button" data-i18n="range_10d">10 Tage</button>
                    </div>
                  </div>
                  <div id="sh-soc-chart"></div>
                </div>

                <div class="sheet-card hidden" id="sh-bat-since-charge-card"></div>

                <!-- Symmetrisches 2×2 Bento-Raster (vier 1×1 Kacheln ohne Leerraum) -->
                <div class="st-usage-bento" id="sh-bat-bento">
                  <button type="button" class="st-bento-tile st-bento-btn clickable" id="sh-bat-range-open-btn">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" id="sh-bat-range-tile-kicker" data-i18n="range_map_title">Reichweitenkarte</span>
                      <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:15px;"></ha-icon>
                    </div>
                    <div class="st-bento-main-row" id="sh-bat-range-tile-main">
                      <span class="sheet-mini-val">–</span>
                    </div>
                    <span class="sheet-mini-sub" id="sh-bat-range-tile-sub" data-i18n="range_map_sub">Karte &amp; Real-Reichweite</span>
                  </button>

                  <button type="button" class="st-bento-tile st-bento-btn clickable" id="sh-standby-open-btn">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" data-i18n="standby_pure_lbl">Standverbrauch</span>
                      <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:15px;"></ha-icon>
                    </div>
                    <span class="sheet-mini-val" id="sh-sb-tile-val">0,0 kWh</span>
                    <span class="sheet-mini-sub" id="sh-sb-tile-sub">Ø 0,0 %/Tag</span>
                  </button>

                  <button type="button" class="st-bento-tile st-bento-btn clickable" id="sh-cycles-open-btn">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" id="sh-cycles-tile-kicker" data-i18n="cycles_short">Akkuzyklen</span>
                      <ha-icon class="row-chev" icon="mdi:chevron-right" style="--mdc-icon-size:15px;"></ha-icon>
                    </div>
                    <span class="sheet-mini-val" id="sh-cycles-val">0,0</span>
                    <span class="sheet-mini-sub" id="sh-cycles-tile-sub">Basis 0,0</span>
                  </button>

                  <button type="button" class="st-bento-tile st-bento-btn clickable" id="sh-bat-more">
                    <div class="sheet-row" style="gap:4px;width:100%;">
                      <span class="sheet-kicker" data-i18n="ha_history_short">HA-Verlauf</span>
                      <ha-icon class="row-chev" icon="mdi:chart-line" style="--mdc-icon-size:15px;"></ha-icon>
                    </div>
                    <span class="sheet-mini-val" style="font-size:13.5px;line-height:1.25;">Sensor-Details</span>
                    <span class="sheet-mini-sub" data-i18n="open_ha_history">Home-Assistant-Verlauf öffnen</span>
                  </button>
                </div>
              </div>

              <div class="sheet-pane hidden" id="bat-pane-v2x">
                <div class="sheet-kpi-grid cols-3">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="v2x_power">V2L / V2X Leistung</span>
                    <span class="sheet-mini-val" id="sh-v2x-kw">0,0 kW</span>
                    <span class="sheet-mini-sub" id="sh-v2x-status-sub" data-i18n="ready_inactive">Bereit / Inaktiv</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="v2x_discharged">Entladen (Gesamt)</span>
                    <span class="sheet-mini-val" id="sh-v2x-kwh">0,0 kWh</span>
                    <span class="sheet-mini-sub" id="sh-v2x-sessions-sub">0 Sessions</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="v2x_savings">Ersparnis</span>
                    <span class="sheet-mini-val" id="sh-v2x-savings">0,00 €</span>
                    <span class="sheet-mini-sub" id="sh-v2x-rem-sub" data-i18n="remaining_dash">Restzeit –</span>
                  </div>
                </div>

                <div class="sheet-card">
                  <div class="sheet-row">
                    <span class="sheet-kicker" data-i18n="v2x_history">V2L / V2X Historie</span>
                  </div>
                  <div class="hist-list" id="sh-v2x-list"></div>
                </div>
              </div>


            </div>
          </dialog>

          <!-- POPUP 1A: REICHWEITENKARTE & REAL-REICHWEITE -->
          <dialog class="ev-sheet is-popup" id="popup-bat-range">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:map-marker-distance"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="range_map_title">Reichweitenkarte</div>
                    <div class="sheet-sub" id="sh-bat-rm-basis-note" data-i18n="rm_osrm_note">OSRM + Tempo &amp; Höhenprofil</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-bat-range" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="bat-rm-wrap hidden" id="sh-bat-rm-wrap">
                <div class="range-ctrl-row">
                  <div class="mini-toggle" id="sh-bat-rm-soc-toggle">
                    <button class="mini-pill active" data-socmode="current" type="button" data-i18n="cur_short">Aktuell</button>
                    <button class="mini-pill" data-socmode="full" type="button" data-i18n="full_100">100 % Voll</button>
                  </div>
                  <div style="display:flex;align-items:center;gap:5px;">
                    <div class="mini-toggle" id="sh-bat-rm-reserve-toggle">
                      <button class="mini-pill" data-reserve="0" type="button">0 %</button>
                      <button class="mini-pill active" data-reserve="10" type="button">10 %</button>
                      <button class="mini-pill" data-reserve="20" type="button">20 %</button>
                    </div>
                    <button class="range-refresh-btn clickable" id="sh-bat-rm-refresh-btn" type="button" title="Neu berechnen" data-i18n-title="recalculate" aria-label="Neu berechnen" data-i18n-aria="recalculate">
                      <ha-icon icon="mdi:refresh"></ha-icon>
                    </button>
                  </div>
                </div>
                <div class="trip-map-box range-map-box is-compact" id="bat-range-map"></div>
                <div class="range-legend-row">
                  <span class="range-leg-item"><span class="range-leg-swatch rt"></span><span data-i18n="range_map_round_trip">Hin &amp; Zurück</span></span>
                  <span class="range-leg-item"><span class="range-leg-swatch ow"></span><span data-i18n="range_map_one_way">Einfache Strecke</span></span>
                </div>
                <div class="bat-rm-kpis">
                  <div class="bat-rm-kpi">
                    <span class="sheet-kicker" data-i18n="range_map_round_trip">Hin &amp; Zurück</span>
                    <b id="sh-bat-rm-rt-km">–</b>
                    <span class="sheet-sub" id="sh-bat-rm-rt-sub" style="font-size:10px;">–</span>
                  </div>
                  <div class="bat-rm-kpi">
                    <span class="sheet-kicker" data-i18n="range_map_one_way">Einfache Strecke</span>
                    <b id="sh-bat-rm-ow-km">–</b>
                    <span class="sheet-sub" id="sh-bat-rm-ow-sub" style="font-size:10px;">–</span>
                  </div>
                </div>
                <div class="range-provider-pill" id="sh-bat-rm-provider-note" style="margin-top:6px;"><ha-icon class="ev-ico-inline tone-muted" icon="mdi:map-outline"></ha-icon data-i18n="rm_osrm_note">OSRM + Tempo &amp; Höhenprofil</div>
              </div>
              <div class="bat-range-forecasts" id="sh-bat-range-forecasts" style="border-top:none;padding-top:0;">
                <div class="sheet-kicker" data-i18n="cstats_range_title">Real-Reichweite pro Ladung</div>
                <div id="sh-bat-range-body" style="margin-top:6px;"></div>
              </div>
              <div class="bat-temp-range hidden" id="sh-bat-temp-range-card"></div>
            </div>
          </dialog>

          <!-- POPUP 1B: STANDVERBRAUCH & KLIMATISIERUNG -->
          <dialog class="ev-sheet is-popup" id="popup-bat-standby">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:parking"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="standby_card_title">Standverbrauch &amp; Klimatisierung</div>
                    <div class="sheet-sub" id="sh-sb-total-foot" data-i18n="standby_total_zero">Gesamt im Stand: 0,0 kWh (0 % Akku)</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-bat-standby" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div id="sh-standby-card">
                <div class="standby-live-bar hidden" id="sh-sb-live"></div>
                <div class="clim-usage-grid">
                  <div class="clim-usage-box">
                    <span class="sheet-kicker" data-i18n="standby_pure_lbl">Standverbrauch</span>
                    <span class="clim-usage-val" id="sh-sb-pure-kwh">0,0 kWh</span>
                    <span class="clim-usage-pct" style="color:var(--ev-accent-fg);" id="sh-sb-pure-rate">Ø 0,0 %/Tag</span>
                    <span class="clim-usage-sub" id="sh-sb-pure-sub" data-i18n="standby_too_little">Noch zu wenig Standzeit</span>
                  </div>
                  <div class="clim-usage-box">
                    <span class="sheet-kicker" data-i18n="standby_climate_lbl">Klimatisierung</span>
                    <span class="clim-usage-val" id="sh-sb-clim-kwh">0,0 kWh</span>
                    <span class="clim-usage-pct" id="sh-sb-clim-pct" data-i18n="zero_bat_pct">0 % Akku</span>
                    <span class="clim-usage-sub" id="sh-sb-clim-sub" data-i18n="zero_sessions">0 Vorgänge</span>
                  </div>
                </div>
              </div>
            </div>
          </dialog>

          <!-- POPUP 1C: AKKUZYKLEN -->
          <dialog class="ev-sheet is-popup" id="popup-bat-cycles">
            <div class="sheet-box">
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:battery-sync-outline"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="cycles_title">Akkuzyklen (Fortlaufend)</div>
                    <div class="sheet-sub" id="sh-cycles-formula-sub">Basis 0,0 + geladene kWh / 77 kWh</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-popup-bat-cycles" type="button" aria-label="Schließen" data-i18n-aria="close">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>
              <div class="sheet-card" id="sh-cycles-card">
                <div class="sheet-row">
                  <span class="sheet-kicker" data-i18n="cycles_unit">Zyklen</span>
                  <div style="display:flex;align-items:center;gap:8px;">
                    <div class="limit-val" id="sh-cycles-val-popup">0,0</div>
                    <button type="button" class="title-edit-btn" id="sh-cycles-edit-toggle" aria-label="Basis setzen" data-i18n-aria="cycles_save" title="Zyklen-Basis anpassen" data-i18n-title="cycles_base_adjust">
                      <ha-icon icon="mdi:pencil-outline" style="--mdc-icon-size:15px;"></ha-icon>
                    </button>
                  </div>
                </div>
                <div class="cost-edit-row hidden" id="sh-cycles-edit-row">
                  <div class="cost-input-wrap">
                    <input type="number" class="ev-num-input" id="sh-cycles-input" min="0" max="10000" step="0.1" inputmode="decimal" placeholder="0,0" style="padding-right:58px;" />
                    <span class="cost-unit" data-i18n="cycles_unit">Zyklen</span>
                  </div>
                  <button type="button" class="cost-save-btn clickable" id="sh-cycles-save" data-i18n="cycles_save">Basis setzen</button>
                </div>
              </div>
              <div class="sheet-card hidden" id="sh-bat-hygiene-card"></div>
            </div>
          </dialog>
`;
  }
};
