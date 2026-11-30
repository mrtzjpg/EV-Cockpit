(() => {
  const DEFAULT_CAR_SVG = `data:image/svg+xml;utf8,${encodeURIComponent(`
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 280" fill="none">
      <defs>
        <linearGradient id="body" x1="80" y1="80" x2="560" y2="210" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#6b7280"/>
          <stop offset="50%" stop-color="#4b5563"/>
          <stop offset="100%" stop-color="#1f2937"/>
        </linearGradient>
        <linearGradient id="glass" x1="200" y1="70" x2="430" y2="140" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#93c5fd" stop-opacity="0.45"/>
          <stop offset="100%" stop-color="#1e293b" stop-opacity="0.75"/>
        </linearGradient>
      </defs>
      <ellipse cx="320" cy="236" rx="245" ry="18" fill="#000" fill-opacity="0.28"/>
      <path d="M92 186 C96 156 124 138 175 128 L236 86 C268 68 328 66 392 74 C442 80 478 106 508 130 C544 138 566 156 570 184 L570 206 C570 214 562 220 550 220 L104 220 C94 220 88 212 90 202 Z" fill="url(#body)" stroke="#9ca3af" stroke-opacity="0.35" stroke-width="2"/>
      <path d="M210 126 L252 94 C278 80 330 78 386 84 C422 88 450 106 474 126 Z" fill="url(#glass)"/>
      <rect x="528" y="150" width="32" height="10" rx="5" fill="#e0f2fe"/>
      <rect x="96" y="154" width="22" height="8" rx="4" fill="#ef4444" fill-opacity="0.85"/>
      <circle cx="184" cy="212" r="36" fill="#111827" stroke="#6b7280" stroke-width="5"/>
      <circle cx="184" cy="212" r="16" fill="#374151"/>
      <circle cx="474" cy="212" r="36" fill="#111827" stroke="#6b7280" stroke-width="5"/>
      <circle cx="474" cy="212" r="16" fill="#374151"/>
    </svg>
  `)}`;

  const LEAFLET_CSS_URL = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
  const LEAFLET_JS_URL = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
  const DEFAULT_TILE_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}";

  const CHARGING_STATES = new Set([
    "charging", "fast_charging", "dc_charging", "ac_charging",
    "on", "true", "active", "1",
  ]);

  const PLUGGED_STATES = new Set([
    "connected", "plugged", "plugged in", "plugged_in",
    "on", "true", "1", "ready", "complete", "paused", "notready", "wait",
  ]);

  const ACTIVE_STATES = new Set([
    "on", "heat", "cool", "heat_cool", "auto", "fan_only",
    "dry", "active", "running", "true", "1",
  ]);

  const IGNITION_ON_STATES = new Set([
    "on", "run", "running", "start", "driving", "active",
    "ready", "true", "1", "ignition_on", "ein", "an",
  ]);

  const IGNITION_OFF_STATES = new Set([
    "off", "key_out", "key_in", "accessory", "acc", "parked",
    "inactive", "false", "0", "ignition_off", "aus",
  ]);

  const KM_PER_MILE = 1.609344;
  let CURRENT_LOCALE = "de-DE";

  const CURRENCY_META = {
    EUR: { sym: "€", sub: "ct", after: true },
    USD: { sym: "$", sub: "¢", after: false },
    GBP: { sym: "£", sub: "p", after: false },
    CHF: { sym: "CHF", sub: "Rp", after: true },
    CAD: { sym: "CA$", sub: "¢", after: false },
    AUD: { sym: "A$", sub: "¢", after: false },
    NZD: { sym: "NZ$", sub: "¢", after: false },
    SEK: { sym: "kr", sub: "öre", after: true },
    NOK: { sym: "kr", sub: "øre", after: true },
    DKK: { sym: "kr", sub: "øre", after: true },
    PLN: { sym: "zł", sub: "gr", after: true },
    CZK: { sym: "Kč", sub: "h", after: true },
    JPY: { sym: "¥", sub: "¥", after: false },
  };

  function getCurrencyMeta(code) {
    const c = String(code || "EUR").trim().toUpperCase();
    return CURRENCY_META[c]
      ? { code: c, ...CURRENCY_META[c] }
      : { code: c || "EUR", sym: c || "€", sub: "ct", after: true };
  }

  function resolveLangCode(config, hass, entry) {
    const raw =
      (config?.language && config.language !== "auto" ? config.language : "") ||
      hass?.language ||
      hass?.locale?.language ||
      entry?.system_units?.language ||
      (typeof navigator !== "undefined" ? navigator.language : "") ||
      "en";
    const code = String(raw).toLowerCase().split(/[-_]/)[0];
    return ["de", "en", "fr", "es"].includes(code) ? code : "en";
  }

  function resolveLocale(lang, hass, currencyCode) {
    if (hass?.locale?.language && String(hass.locale.language).includes("-")) return hass.locale.language;
    if (lang === "de") return currencyCode === "CHF" ? "de-CH" : "de-DE";
    if (lang === "fr") return "fr-FR";
    if (lang === "es") return "es-ES";
    return currencyCode === "GBP" ? "en-GB" : "en-US";
  }

  const I18N = {
    de: {
      my_ev: "Mein E-Auto",
      tile_hero: "Fahrzeug & Status",
      tile_battery: "Akku & Reichweite",
      tile_consumption: "Verbrauch",
      tile_trips: "Fahrtenbuch",
      tile_climate: "Klima",
      tile_charge: "Laden",
      tile_location: "Standort",
      miss_battery: "Kein SoC-Sensor",
      miss_consumption: "Kein SoC- / km-Sensor",
      miss_trips: "Kein Kilometerstand",
      miss_climate: "Keine Klima-Entität",
      miss_charge: "Kein Lade-Sensor",
      miss_location: "Kein GPS-Tracker",
      refresh: "Aktualisieren",
      updated_at: "Stand {t}",
      charging_short: "Lädt",
      charging_kw: "Lädt · {kw} kW",
      plugged_short: "Steckt · {t}",
      ready: "Fahrbereit",
      plugged: "Angesteckt",
      charging_active: "Lädt aktiv",
      charging_active_kw: "Lädt aktiv mit {kw} kW",
      cable_paused: "Kabel verbunden (pausiert)",
      driving_ign: "Unterwegs (Zündung an)",
      limit_short: "Limit {v}%",
      battery_lbl: "Akku",
      range_lbl: "Reichweite",
      avg_cons_lbl: "Ø Verbrauch",
      last_7_days: "Letzte 7 Tage",
      last_trip_short: "Letzte: {dist}",
      trip_one: "Fahrt",
      trip_many: "Fahrten",
      control: "Steuern",
      active: "Aktiv",
      active_temp: "Aktiv · {temp}",
      timer_time: "Timer · {t}",
      start: "Starten",
      off: "Aus",
      on: "An",
      trigger: "Auslösen",
      planned_time: "Geplant · {t}",
      sessions_planner: "{n} Vorgänge · Planer",
      plan_history: "Planen & Verlauf",
      route: "Route",
      loc_unknown: "Standort unbekannt",
      home: "Zuhause",
      away: "Unterwegs",
      close: "Schließen",
      projection: "Hochrechnung",
      soc_history: "Akkustand-Verlauf",
      range_24h: "24 Std.",
      range_10d: "10 Tage",
      charge_limit: "Ladelimit",
      ha_charge_limit: "HA-Ladelimit",
      ha_limit_on: "Aktiv · pausiert Laden automatisch",
      ha_limit_off: "Aus · Tippen zum Aktivieren",
      limit_sub_edit: "Maximaler Ziel-Ladestand (5-%-Schritte)",
      limit_sub_local: "Ziel-Ladestand (lokal · keine HA-Entität verknüpft)",
      limit_hint_html: "Hinterlege unter <b>Laden, Limit & Timer</b> eine <b>Ladelimit-Entität</b>, um das generelle Limit hier per Slider anzupassen.",
      open_ha_history: "Home-Assistant-Verlauf öffnen",
      tab_battery: "Akku",
      tab_v2x: "V2L / V2X",
      cycles_title: "Akkuzyklen (Fortlaufend)",
      cycles_formula: "Basis {b} + geladene kWh / {cap} kWh",
      cycles_direct: "Direkt vom Fahrzeug-Sensor",
      cycles_unit: "Zyklen",
      cycles_save: "Basis setzen",
      cycles_saved: "Gespeichert ✓",
      v2x_power: "V2L / V2X Leistung",
      v2x_discharged: "Entladen (Gesamt)",
      v2x_savings: "Ersparnis",
      v2x_active: "Entlädt aktiv",
      v2x_idle: "Bereit / Inaktiv",
      v2x_sessions_cnt: "{n} Sessions",
      v2x_rem_time: "Restzeit {t}",
      v2x_rem_none: "Restzeit –",
      v2x_history: "V2L / V2X Historie",
      v2x_empty: "Noch keine V2L/V2X-Entladevorgänge gespeichert.",
      v2x_tile_active: "V2L aktiv",
      dynamic_tag: " (dynamisch)",
      live_home_tariff: "Zuhause · {rate}/kWh · bisher {cost}",
      smart_tariff_window: "Günstigstes Preisfenster aktiv ({rate}/kWh aktuell)",
      smart_window_plan: "Optimales Fenster: {s}–{e} · Ø {rate}/kWh{sav}",
      smart_window_sav: " (spart ~{amt})",
      cons_cal_title: "Bordcomputer-Kalibrierung",
      cons_cal_hint: "Optional: Langzeit-Strecke & Ø Verbrauch aus dem Auto für höhere Genauigkeit übernehmen",
      cons_cal_active: "Basis: {dist} @ {cons} {u}{delta}",
      cons_cal_delta: " · +{d} seitdem",
      cons_cal_save: "Kalibrieren",
      cons_cal_saved: "Kalibriert ✓",
      cons_cal_reset: "Zurücksetzen",
      open_ha_details: "Home-Assistant-Details öffnen",
      no_change: "keine Änderung",
      time_oclock: "{t} Uhr",
      charge_sheet_title: "Laden & Verlauf",
      tab_active_charge: "Aktive Ladung",
      tab_planned_charge: "Geplantes Laden",
      tab_charge_history: "Ladehistorie",
      charge_power: "Ladeleistung",
      not_active: "Nicht aktiv",
      target_limit: "Ziel / Limit",
      expected_end: "Erwartetes Ende",
      target_reached: "Ziel erreicht",
      current_soc: "Aktuell {v} %",
      soc_unknown: "SoC unbekannt",
      remaining_eta: "Noch {dur}{tap} · {s0}→{s1}%",
      soc_target: "{s0} % · Ziel {s1} %",
      cable_connected: "Kabel verbunden",
      not_plugged: "Nicht angesteckt",
      planned_for: "Geplant für {t}",
      plugged_paused: "Angesteckt (pausiert)",
      no_charge_active: "Kein Ladevorgang aktiv",
      added_energy_lbl: "Nachgeladen",
      charge_rate_lbl: "Laderate",
      live_curve_title: "Aktuelle Ladekurve",
      tapering_on: "Tapering an",
      tapering_plus: "Tapering +{m}m",
      tapering_linear: "Linear",
      since_peak: "{type} · seit {t} · Max {kw} kW",
      cons_basis_trip: "Verbrauch: {cons}{route}",
      cons_basis_avg: "Ø Verbrauch: {cons}",
      tapering_hist_one: "DC-Kurve",
      tapering_hist_many: "DC-Kurven",
      tapering_ref: "Referenzkurve",
      tapering_forecast: " · Prognose: {src} ({diff})",
      tapering_diff_plus: "+{m} Min ggü. linear",
      tapering_linear_note: " · Restzeit: linear (ohne Tapering)",
      scheduled_departure: "Geplante Abfahrtszeit",
      charge_before_dep: "Rechtzeitig vor Abfahrt laden",
      departure: "Abfahrt",
      start_charge: "Ladevorgang starten",
      pause_charge: "Ladevorgang pausieren",
      charge_plan_hint_html: "Hinterlege unter <b>Laden, Limit & Timer</b> deinen <b>Abfahrts-Timer</b> oder <b>Lade-Schalter</b>, um geplantes Laden hier zu steuern.",
      charged_energy: "Geladene Energie",
      calendar: "Kalender",
      list: "Liste",
      src_charges_int: "Gespeichert in EV Cockpit · Vorgang antippen für Ladekurve",
      src_charges_json: "Langzeitdaten aus JSON · Vorgang antippen für Ladekurve",
      src_charges_ha: "Automatisch aus HA-Historie (letzte 10 Tage) · Vorgang antippen für Ladekurve",
      src_charges_demo: "Beispieldaten – noch keine Ladevorgänge in den letzten 10 Tagen erkannt",
      no_charges: "Noch keine Ladevorgänge vorhanden.",
      no_charge_on_day: "Am {d} wurde kein Ladevorgang gespeichert.",
      tap_day_charge: "Tippe auf einen markierten Tag, um die Ladedetails zu sehen.",
      peak_avg_line: "Peak {p} kW · Ø {a} kW",
      dc_fast_charge: "DC Schnellladung",
      ac_charge: "AC Ladevorgang",
      charge_station: "Ladestation",
      charge_curve: "Ladekurve",
      details: "Details",
      peak: "Peak",
      peak_sub: "Spitze",
      avg_short: "Schnitt",
      avg_sub: "Durchschnitt",
      charged: "Geladen",
      energy: "Energie",
      charge_power_axis: "Ladeleistung (kW / %)",
      start_end: "Start–Ende",
      enter_charge_cost: "Ladekosten eintragen",
      save: "Speichern",
      saved_ok: "Gespeichert ✓",
      manual_tag: " · Manuell",
      curve_est_note: "Kurvenverlauf aus Start-/End-SoC und Durchschnittsleistung angenähert (Punkt antippen für Details).",
      curve_meas_note: "Gemessene Ladekurve · Punkt auf der Kurve antippen für exakte Leistung in kW.",
      too_few_points: "Noch zu wenige Datenpunkte für eine Kurve.",
      too_few_charge_pts: "Für diesen Ladevorgang liegen zu wenige Messpunkte vor.",
      waiting_live_pts: "Warte auf erste Ladeleistungs-Messpunkte…",
      no_period_data: "Keine Daten für diesen Zeitraum vorhanden.",
      no_cons_period: "Keine Verbrauchsdaten für diesen Zeitraum vorhanden.",
      stats_title: "Statistik & Kosten",
      stats_sub: "Verbrauch, Fahrtenbuch & Kosten",
      tab_usage: "Verbrauch",
      tab_trips: "Fahrtenbuch",
      tab_costs: "Kosten",
      src_stats_int: "Langzeitdaten aus EV-Cockpit-Integration",
      src_stats_json: "Langzeitdaten aus JSON verknüpft",
      src_stats_ha: "Automatisch aus HA-Historie (letzte 10 Tage)",
      src_stats_demo: "Beispieldaten – noch keine Fahrten in den letzten 10 Tagen erkannt",
      mileage_7d: "Fahrleistung (7 Tage)",
      tap_day_hint: "Tag antippen ({u} & Ø)",
      evaluation: "Auswertung",
      period_month: "Monatlich",
      period_year: "Jährlich",
      period_all: "Absolut",
      period_all_lbl: "Gesamt (Alle Daten)",
      calendar_year: "Kalenderjahr {y}",
      cons_trend: "Verbrauchsentwicklung",
      cons_trend_daily: "Verbrauchsentwicklung (Täglich)",
      cons_trend_monthly: "Verbrauchsentwicklung (Monatlich)",
      cons_trend_4m: "Verbrauchsentwicklung (4 Monate)",
      driving_day_one: "Fahrtag",
      driving_day_many: "Fahrtage",
      month_one: "Monat",
      month_many: "Monate",
      period_one: "Zeitraum",
      period_many: "Zeiträume",
      no_driving_days: "Keine Fahrtage in {p}",
      no_month_data: "Keine Monatsdaten in {y}",
      no_longterm_data: "Keine Langzeitdaten vorhanden",
      periods_4m_sub: "{n} {lbl} (je 4 Monate)",
      distance_lbl: "Fahrstrecke",
      annual_est_title: "Jahreskilometer-Schätzung {y}",
      annual_est_title_mi: "Jahresmeilen-Schätzung {y}",
      annual_completed: "Abgeschlossen ({y})",
      annual_prev_year: "Inkl. Vorjahr {y} ({pct} % aktuell)",
      annual_proj_cur: "Hochrechnung aus {y} ({pm}/Monat)",
      view_lbl: "Ansicht",
      no_trips: "Noch keine Fahrten vorhanden.",
      no_trip_on_day: "Am {d} wurde keine Fahrt gespeichert.",
      tap_day_trip: "Tippe auf einen markierten Tag, um die Fahrten zu sehen.",
      trip_fallback: "Fahrt ({dist})",
      trip_route_lbl: "Strecke",
      trip_dist_sub: "Distanz",
      trip_avg_speed_lbl: "Ø Tempo",
      trip_avg_speed_sub: "Durchschnitt",
      road_breakdown_title: "Straßenarten der Strecke",
      road_stats_title: "Verbrauch & Anteil nach Straßenart",
      road_urban: "Innerorts",
      road_rural: "Überland",
      road_motorway: "Autobahn",
      road_short_urban_note: "Kurzfahrt (< 5 km) im selben Ort → 100 % Innerorts",
      road_no_track_note: "Kein GPS-Track aufgezeichnet",
      road_share_sub: "{pct} % der Strecke · {km}",
      merge_mode_btn: "Fahrten verbinden",
      refresh_names_btn: "Namen neu bestimmen",
      refresh_names_busy: "Bestimme Namen…",
      merge_cancel_btn: "Abbrechen",
      merge_hint: "Wähle 2 oder mehr Fahrten aus, um sie zu einer Langstreckenfahrt inkl. Pausen & Ladestopps zu verbinden.",
      merge_confirm_btn: "{n} Fahrten verbinden",
      unmerge_btn: "In Einzelfahrten aufteilen",
      long_trip_badge: "Langstrecke · {n} Etappen",
      lt_total_time: "Reisezeit",
      lt_drive_time: "Fahrzeit",
      lt_charge_time: "Ladezeit",
      lt_pause_time: "Pausenzeit",
      lt_stops_title: "Etappen, Ladestopps & Pausen",
      lt_leg_lbl: "Etappe {n}",
      lt_charge_stop: "Ladestopp",
      lt_pause_stop: "Pause",
      trip_cost_lbl: "Kosten",
      estimated: "Geschätzt",
      trip_profile_title: "Verbrauchsverlauf ({u})",
      battery_span: "Akku {s0} % → {s1} %",
      open_route_maps: "Route in Karten-App öffnen",
      map_no_gps: "Für diese Fahrt liegen keine Start-/Ziel-GPS-Koordinaten vor.",
      map_no_gps_hint: "Tipp: Stelle sicher, dass dein device_tracker GPS-Koordinaten speichert.",
      map_loading: "Karte & Route werden geladen…",
      map_offline: "Karte konnte nicht geladen werden (offline?).",
      route_calc_wp: "Berechne Straßenroute über {n} GPS-Wegpunkte…",
      route_calc_direct: "Berechne Straßenroute zwischen Start & Ziel…",
      route_osrm_wp: "Straßenroute (OSRM) über {n} GPS-Wegpunkte (inkl. Umfahrungen)",
      route_osrm_direct: "Straßenroute (OSRM) aus Start- & Zielkoordinaten",
      route_direct_fallback: "Direktverbindung (OSRM nicht erreichbar)",
      route_exact_gps: "Exakter GPS-Track ({n} Messpunkte)",
      cost_per_100: "Kosten / 100 {u}",
      effective: "Effektiv",
      effective_incl_abo: "Effektiv (inkl. Abos)",
      avg_elec_price: "Ø Strompreis",
      charged_kwh_sub: "{kwh} kWh geladen",
      pure_price_sub: "{p} rein · {kwh} kWh",
      cost_breakdown: "Kostenaufteilung",
      dc_fast_lbl: "DC Schnellladen",
      ac_charge_lbl: "AC Laden",
      subs_lbl: "Lade-Abos",
      total_lbl: "Gesamt",
      subs_passes_title: "Lade-Abos & Pässe",
      subs_summary: "{m}/Mon. · {t} ges.",
      no_subs: "Noch keine Lade-Abos oder Urlaubs-Pässe eingetragen.",
      add_new: "Neu hinzufügen",
      monthly: "Monatlich",
      one_time: "Einmalig",
      add_btn: "+ Hinzufügen",
      sub_ph_rec: "z. B. IONITY Passport / EnBW",
      sub_ph_once: "z. B. Urlaubs-Pass / IONITY 1 Mon.",
      start_day: "Starttag",
      end_day_opt: "Endtag (optional)",
      runs_1m_until: "Läuft 1 Monat bis",
      abo_note_html: "Jeder Abrechnungszeitraum läuft ab dem Starttag genau 1 Monat. <b>Kündigen</b> beendet zum Ende des laufenden Zeitraums, bisherige Beiträge bleiben erhalten.",
      charges_costs_title: "Ladevorgänge & Kosten",
      tap_to_edit: "Antippen zum Bearbeiten",
      sub_planned: "Geplant",
      sub_active_1m: "Aktiv · 1 Mon.",
      sub_once: "Einmalig",
      sub_ended: "Beendet",
      sub_canceled: "Gekündigt",
      sub_active: "Aktiv",
      sub_cancel_btn: "Kündigen",
      sub_resume_btn: "Fortsetzen",
      sub_delete_q: "Löschen?",
      sub_per_mo: "{v}/Mon.",
      sub_prev_err: "Endtag liegt vor dem Starttag.",
      sub_prev_once: "1 Monat: {s} – {e}{amt}",
      sub_prev_future: "Startet am {s} · 1. Zeitraum bis {e}",
      sub_prev_ended: "Zeitraum {s} – {e} · {m}{amt}",
      sub_prev_running: "Laufend ab {s} · {m} (aktuell bis {e}){amt}",
      sub_prev_so_far: " · bisher {v}",
      sub_line_future: "ab {s} · 1. Zeitraum bis {e}",
      sub_line_once: "{s} – {e} · 1 Monat",
      sub_line_ended: "{s} – {e} · {c} Mon. × {a}",
      sub_line_ending: "{s} – {e} · {c} Mon. × {a} · läuft aus",
      sub_line_active: "seit {s} · {c} Mon. × {a} · bis {e}",
      climate_title: "Klimatisierung",
      climate_start: "Klimatisierung starten",
      climate_stop: "Klimatisierung stoppen",
      precond_start: "Vorklimatisierung starten",
      climate_running: "Klimatisierung läuft",
      climate_off: "Ausgeschaltet",
      climate_active_target: "Aktiv · Ziel {temp}",
      camp_active_target: "Camping-Modus aktiv · Ziel {temp}",
      camp_active: "Camping-Modus aktiv",
      target_temp: "Zieltemperatur",
      dep_timer: "Abfahrts-Timer",
      auto_precond: "Automatisch vorklimatisieren",
      time_lbl: "Uhrzeit",
      windows_seats: "Scheiben & Sitze",
      front_defrost: "Frontscheibe",
      rear_defrost: "Heckscheibe",
      seat_left: "Sitz links",
      seat_right: "Sitz rechts",
      seat_heat_lvl: "Stufe {l}",
      seat_cool_lvl: "Kühl {l}",
      camp_mode: "Camping-Modus",
      camp_sub_default: "Startet Klima automatisch neu",
      camp_sub_regular: "Startet Klima regelmäßig neu",
      camp_every: "alle {m} Min",
      camp_stop_below: "Stopp < {s} %",
      camp_active_parts: "Aktiv · Neustart {p}",
      camp_active_auto: "Aktiv · startet Klima automatisch neu",
      camp_off_parts: "Aus · {p}",
      camp_low_warn: "Akkustand liegt unter der Schutzgrenze – automatischer Neustart pausiert.",
      restart_interval: "Neustart-Intervall",
      battery_guard: "Akku-Schutz (Auto-Stopp)",
      camp_setup_hint_html: "<b>Camping-Modus:</b> Hinterlege unter <b>Klima & Timer</b> deinen <b>Camping-Modus Schalter</b> (<code>input_boolean</code> + HA-Automation), damit die Klimatisierung dauerhaft neu gestartet wird.",
      climate_hint_html: "Noch keine Klima-Entität gefunden. Wähle oben dein <b>Fahrzeug-Gerät</b> oder unter <b>Klima & Timer</b> eine Entität aus.",
      min_unit: "Min",
      ed_tab_layout: "Kacheln & Layout",
      ed_tab_settings: "Sensoren & Design",
      ed_vehicle: "EV-Cockpit Fahrzeug",
      ed_manual: "Manuell / Standalone",
      ed_conn_missing: "Verbunden · {n} nicht unterstützte Funktion(en) ausgegraut & ausgeblendet",
      ed_conn_all: "Verbunden · alle Funktionen unterstützt",
      ed_select_vehicle: "Wähle dein in EV Cockpit eingerichtetes Fahrzeug aus.",
      ed_orientation: "Ausrichtung",
      ed_auto: "Auto",
      ed_vertical: "Hochkant",
      ed_horizontal: "Quer",
      ed_car_side: "Fahrzeug (Querformat)",
      ed_left: "Links",
      ed_right: "Rechts",
      ed_inline: "Frei im Raster",
      ed_grid_preview: "Raster-Vorschau",
      ed_tap_highlight: "Kachel antippen zum Hervorheben",
      ed_tile_order: "Kachel-Reihenfolge & Größe",
      ed_reset: "Standard",
      ed_all_hidden: "Alle Kacheln sind ausgeblendet.",
      ed_dock_badge: "Quer: {side}",
      ed_missing_badge: "{hint} · ausgeblendet",
      ed_no_sensor: "Kein Sensor",
      ed_size_lbl: "Größe:",
      ed_icon_only: "Nur Symbol",
      ed_hint_html: "Tipp: Ziehe Kacheln am Griff oder nutze die Pfeile zum Sortieren. Im 4-Spalten-Raster wählst du zwischen <b>4×2</b>, <b>4×1</b>, <b>2×2</b>, <b>2×1</b> und <b>1×1 (nur Symbol)</b>.",
      ed_up: "Nach oben",
      ed_down: "Nach unten",
      ed_hide: "Ausblenden",
      ed_show: "Einblenden",
      tertials: ["Jan–Apr", "Mai–Aug", "Sep–Dez"],
    },
    en: {
      my_ev: "My EV",
      tile_hero: "Vehicle & Status",
      tile_battery: "Battery & Range",
      tile_consumption: "Consumption",
      tile_trips: "Trip Log",
      tile_climate: "Climate",
      tile_charge: "Charging",
      tile_location: "Location",
      miss_battery: "No SoC sensor",
      miss_consumption: "No SoC / odometer",
      miss_trips: "No odometer",
      miss_climate: "No climate entity",
      miss_charge: "No charging sensor",
      miss_location: "No GPS tracker",
      refresh: "Refresh",
      updated_at: "Updated {t}",
      charging_short: "Charging",
      charging_kw: "Charging · {kw} kW",
      plugged_short: "Plugged · {t}",
      ready: "Ready",
      plugged: "Plugged in",
      charging_active: "Charging",
      charging_active_kw: "Charging at {kw} kW",
      cable_paused: "Cable connected (paused)",
      driving_ign: "Driving (ignition on)",
      limit_short: "Limit {v}%",
      battery_lbl: "Battery",
      range_lbl: "Range",
      avg_cons_lbl: "Avg. Consumption",
      last_7_days: "Last 7 days",
      last_trip_short: "Last: {dist}",
      trip_one: "trip",
      trip_many: "trips",
      control: "Control",
      active: "Active",
      active_temp: "Active · {temp}",
      timer_time: "Timer · {t}",
      start: "Start",
      off: "Off",
      on: "On",
      trigger: "Trigger",
      planned_time: "Scheduled · {t}",
      sessions_planner: "{n} sessions · Planner",
      plan_history: "Schedule & History",
      route: "Route",
      loc_unknown: "Location unknown",
      home: "Home",
      away: "Away",
      close: "Close",
      projection: "Estimate",
      soc_history: "State of Charge History",
      range_24h: "24h",
      range_10d: "10 days",
      charge_limit: "Charge Limit",
      ha_charge_limit: "HA Charge Limit",
      ha_limit_on: "Active · pauses charging automatically",
      ha_limit_off: "Off · tap to enable",
      limit_sub_edit: "Target charge level (5% steps)",
      limit_sub_local: "Target charge level (local · no HA entity linked)",
      limit_hint_html: "Assign a <b>Charge Limit entity</b> under <b>Charging, Limit & Timer</b> to adjust the limit here.",
      open_ha_history: "Open Home Assistant history",
      tab_battery: "Battery",
      tab_v2x: "V2L / V2X",
      cycles_title: "Battery Cycles (Continuous)",
      cycles_formula: "Baseline {b} + charged kWh / {cap} kWh",
      cycles_direct: "Direct from vehicle sensor",
      cycles_unit: "cycles",
      cycles_save: "Set baseline",
      cycles_saved: "Saved ✓",
      v2x_power: "V2L / V2X Power",
      v2x_discharged: "Discharged (Total)",
      v2x_savings: "Savings",
      v2x_active: "Discharging",
      v2x_idle: "Idle / Ready",
      v2x_sessions_cnt: "{n} sessions",
      v2x_rem_time: "Remaining {t}",
      v2x_rem_none: "Remaining –",
      v2x_history: "V2L / V2X History",
      v2x_empty: "No V2L/V2X discharge sessions recorded yet.",
      v2x_tile_active: "V2L active",
      dynamic_tag: " (dynamic)",
      live_home_tariff: "Home · {rate}/kWh · {cost} so far",
      smart_tariff_window: "Cheapest price window active ({rate}/kWh now)",
      smart_window_plan: "Optimal window: {s}–{e} · avg {rate}/kWh{sav}",
      smart_window_sav: " (saves ~{amt})",
      cons_cal_title: "Onboard Computer Calibration",
      cons_cal_hint: "Optional: enter your car's long-term distance & avg consumption for higher accuracy",
      cons_cal_active: "Baseline: {dist} @ {cons} {u}{delta}",
      cons_cal_delta: " · +{d} since",
      cons_cal_save: "Calibrate",
      cons_cal_saved: "Calibrated ✓",
      cons_cal_reset: "Reset",
      open_ha_details: "Open Home Assistant details",
      no_change: "no change",
      time_oclock: "{t}",
      charge_sheet_title: "Charging & History",
      tab_active_charge: "Active Charge",
      tab_planned_charge: "Scheduled",
      tab_charge_history: "History",
      charge_power: "Charging Power",
      not_active: "Not active",
      target_limit: "Target / Limit",
      expected_end: "Estimated Finish",
      target_reached: "Target reached",
      current_soc: "Current {v}%",
      soc_unknown: "SoC unknown",
      remaining_eta: "{dur} left{tap} · {s0}→{s1}%",
      soc_target: "{s0}% · Target {s1}%",
      cable_connected: "Cable connected",
      not_plugged: "Unplugged",
      planned_for: "Scheduled for {t}",
      plugged_paused: "Plugged in (paused)",
      no_charge_active: "Not charging",
      added_energy_lbl: "Added",
      charge_rate_lbl: "Charge Rate",
      live_curve_title: "Live Charging Curve",
      tapering_on: "Tapering on",
      tapering_plus: "Tapering +{m}m",
      tapering_linear: "Linear",
      since_peak: "{type} · since {t} · Peak {kw} kW",
      cons_basis_trip: "Consumption: {cons}{route}",
      cons_basis_avg: "Avg. consumption: {cons}",
      tapering_hist_one: "DC curve",
      tapering_hist_many: "DC curves",
      tapering_ref: "reference curve",
      tapering_forecast: " · Forecast: {src} ({diff})",
      tapering_diff_plus: "+{m} min vs linear",
      tapering_linear_note: " · ETA: linear (no tapering)",
      scheduled_departure: "Scheduled Departure",
      charge_before_dep: "Finish charging before departure",
      departure: "Departure",
      start_charge: "Start Charging",
      pause_charge: "Pause Charging",
      charge_plan_hint_html: "Configure a <b>Departure Timer</b> or <b>Charge Switch</b> under <b>Charging, Limit & Timer</b> to control scheduled charging here.",
      charged_energy: "Charged Energy",
      calendar: "Calendar",
      list: "List",
      src_charges_int: "Stored in EV Cockpit · tap a session for its charging curve",
      src_charges_json: "Long-term JSON data · tap a session for its charging curve",
      src_charges_ha: "Auto-detected from HA history (last 10 days) · tap for curve",
      src_charges_demo: "Sample data – no charging sessions detected in the last 10 days",
      no_charges: "No charging sessions recorded yet.",
      no_charge_on_day: "No charging session recorded on {d}.",
      tap_day_charge: "Tap a highlighted day to view charging details.",
      peak_avg_line: "Peak {p} kW · Avg {a} kW",
      dc_fast_charge: "DC Fast Charge",
      ac_charge: "AC Charging",
      charge_station: "Charging Station",
      charge_curve: "Charging Curve",
      details: "Details",
      peak: "Peak",
      peak_sub: "Maximum",
      avg_short: "Average",
      avg_sub: "Mean",
      charged: "Charged",
      energy: "Energy",
      charge_power_axis: "Charging Power (kW / %)",
      start_end: "Start–End",
      enter_charge_cost: "Enter Charging Cost",
      save: "Save",
      saved_ok: "Saved ✓",
      manual_tag: " · Manual",
      curve_est_note: "Curve estimated from start/end SoC and average power (drag or tap curve for details).",
      curve_meas_note: "Measured charging curve · drag or tap along the curve for exact kW.",
      too_few_points: "Not enough data points for a curve yet.",
      too_few_charge_pts: "Too few data points recorded for this session.",
      waiting_live_pts: "Waiting for live charging power samples…",
      no_period_data: "No data available for this period.",
      no_cons_period: "No consumption data available for this period.",
      stats_title: "Stats & Costs",
      stats_sub: "Consumption, Trip Log & Costs",
      tab_usage: "Usage",
      tab_trips: "Trips",
      tab_costs: "Costs",
      src_stats_int: "Long-term data from EV Cockpit integration",
      src_stats_json: "Linked to long-term JSON data",
      src_stats_ha: "Auto-detected from HA history (last 10 days)",
      src_stats_demo: "Sample data – no trips detected in the last 10 days",
      mileage_7d: "Distance (7 Days)",
      tap_day_hint: "Tap a day ({u} & avg)",
      evaluation: "Period",
      period_month: "Monthly",
      period_year: "Yearly",
      period_all: "All Time",
      period_all_lbl: "All Time",
      calendar_year: "Year {y}",
      cons_trend: "Consumption Trend",
      cons_trend_daily: "Consumption Trend (Daily)",
      cons_trend_monthly: "Consumption Trend (Monthly)",
      cons_trend_4m: "Consumption Trend (4-Month)",
      driving_day_one: "driving day",
      driving_day_many: "driving days",
      month_one: "month",
      month_many: "months",
      period_one: "period",
      period_many: "periods",
      no_driving_days: "No driving days in {p}",
      no_month_data: "No monthly data in {y}",
      no_longterm_data: "No long-term data available",
      periods_4m_sub: "{n} {lbl} (4 months each)",
      distance_lbl: "Distance",
      annual_est_title: "Annual Distance Estimate {y}",
      annual_est_title_mi: "Annual Mileage Estimate {y}",
      annual_completed: "Completed ({y})",
      annual_prev_year: "Incl. prior year {y} ({pct}% current)",
      annual_proj_cur: "Projected from {y} ({pm}/mo)",
      view_lbl: "View",
      no_trips: "No trips recorded yet.",
      no_trip_on_day: "No trips recorded on {d}.",
      tap_day_trip: "Tap a highlighted day to view trips.",
      trip_fallback: "Trip ({dist})",
      trip_route_lbl: "Distance",
      trip_dist_sub: "Trip",
      trip_avg_speed_lbl: "Avg Speed",
      trip_avg_speed_sub: "Average",
      road_breakdown_title: "Road Types on Trip",
      road_stats_title: "Consumption & Share by Road Type",
      road_urban: "Urban",
      road_rural: "Rural",
      road_motorway: "Motorway",
      road_short_urban_note: "Short trip (< 5 km) within same town → 100% urban",
      road_no_track_note: "No GPS track recorded",
      road_share_sub: "{pct}% of trip · {km}",
      merge_mode_btn: "Merge trips",
      refresh_names_btn: "Refresh names",
      refresh_names_busy: "Updating names…",
      merge_cancel_btn: "Cancel",
      merge_hint: "Select 2 or more trips to combine them into one long-distance trip including stops & charging.",
      merge_confirm_btn: "Merge {n} trips",
      unmerge_btn: "Split into individual legs",
      long_trip_badge: "Long-distance · {n} legs",
      lt_total_time: "Total time",
      lt_drive_time: "Driving",
      lt_charge_time: "Charging",
      lt_pause_time: "Breaks",
      lt_stops_title: "Legs, Charging Stops & Breaks",
      lt_leg_lbl: "Leg {n}",
      lt_charge_stop: "Charging stop",
      lt_pause_stop: "Break",
      trip_cost_lbl: "Cost",
      estimated: "Estimated",
      trip_profile_title: "Trip Consumption ({u})",
      battery_span: "Battery {s0}% → {s1}%",
      open_route_maps: "Open Route in Maps",
      map_no_gps: "No start/end GPS coordinates recorded for this trip.",
      map_no_gps_hint: "Tip: Make sure your device_tracker records GPS coordinates.",
      map_loading: "Loading map & route…",
      map_offline: "Map could not be loaded (offline?).",
      route_calc_wp: "Calculating road route via {n} GPS waypoints…",
      route_calc_direct: "Calculating road route between start & destination…",
      route_osrm_wp: "Road route (OSRM) via {n} GPS waypoints",
      route_osrm_direct: "Road route (OSRM) from start & end coordinates",
      route_direct_fallback: "Direct line (OSRM unavailable)",
      route_exact_gps: "Exact GPS track ({n} points)",
      cost_per_100: "Cost / 100 {u}",
      effective: "Effective",
      effective_incl_abo: "Effective (incl. subs)",
      avg_elec_price: "Avg. Electricity Price",
      charged_kwh_sub: "{kwh} kWh charged",
      pure_price_sub: "{p} energy · {kwh} kWh",
      cost_breakdown: "Cost Breakdown",
      dc_fast_lbl: "DC Fast Charging",
      ac_charge_lbl: "AC Charging",
      subs_lbl: "Subscriptions",
      total_lbl: "Total",
      subs_passes_title: "Charging Subscriptions & Passes",
      subs_summary: "{m}/mo · {t} total",
      no_subs: "No charging subscriptions or passes added yet.",
      add_new: "Add new",
      monthly: "Monthly",
      one_time: "One-time",
      add_btn: "+ Add",
      sub_ph_rec: "e.g. IONITY Passport / Tesla",
      sub_ph_once: "e.g. Roadtrip Pass (1 mo)",
      start_day: "Start date",
      end_day_opt: "End date (optional)",
      runs_1m_until: "Valid 1 month until",
      abo_note_html: "Each billing cycle runs for 1 month from the start date. <b>Cancel</b> ends the subscription after the current cycle while keeping past payments.",
      charges_costs_title: "Charging Sessions & Costs",
      tap_to_edit: "Tap to edit",
      sub_planned: "Scheduled",
      sub_active_1m: "Active · 1 mo",
      sub_once: "One-time",
      sub_ended: "Ended",
      sub_canceled: "Canceled",
      sub_active: "Active",
      sub_cancel_btn: "Cancel",
      sub_resume_btn: "Resume",
      sub_delete_q: "Delete?",
      sub_per_mo: "{v}/mo",
      sub_prev_err: "End date is before start date.",
      sub_prev_once: "1 month: {s} – {e}{amt}",
      sub_prev_future: "Starts {s} · 1st cycle until {e}",
      sub_prev_ended: "Period {s} – {e} · {m}{amt}",
      sub_prev_running: "Active since {s} · {m} (paid until {e}){amt}",
      sub_prev_so_far: " · {v} so far",
      sub_line_future: "starts {s} · 1st cycle until {e}",
      sub_line_once: "{s} – {e} · 1 month",
      sub_line_ended: "{s} – {e} · {c} mo × {a}",
      sub_line_ending: "{s} – {e} · {c} mo × {a} · ending",
      sub_line_active: "since {s} · {c} mo × {a} · until {e}",
      climate_title: "Climate Control",
      climate_start: "Start Climate",
      climate_stop: "Stop Climate",
      precond_start: "Start Preconditioning",
      climate_running: "Climate running",
      climate_off: "Off",
      climate_active_target: "Active · Target {temp}",
      camp_active_target: "Camping Mode active · Target {temp}",
      camp_active: "Camping Mode active",
      target_temp: "Target Temperature",
      dep_timer: "Departure Timer",
      auto_precond: "Precondition automatically",
      time_lbl: "Time",
      windows_seats: "Defrost & Seats",
      front_defrost: "Front Defrost",
      rear_defrost: "Rear Defrost",
      seat_left: "Left Seat",
      seat_right: "Right Seat",
      seat_heat_lvl: "Level {l}",
      seat_cool_lvl: "Cool {l}",
      camp_mode: "Camping Mode",
      camp_sub_default: "Restarts climate automatically",
      camp_sub_regular: "Restarts climate periodically",
      camp_every: "every {m} min",
      camp_stop_below: "Stop < {s}%",
      camp_active_parts: "Active · Restart {p}",
      camp_active_auto: "Active · restarts climate automatically",
      camp_off_parts: "Off · {p}",
      camp_low_warn: "Battery is below protection limit – automatic restart paused.",
      restart_interval: "Restart Interval",
      battery_guard: "Battery Guard (Auto-Stop)",
      camp_setup_hint_html: "<b>Camping Mode:</b> Assign a <b>Camping Mode switch</b> under <b>Climate & Timer</b> to automatically restart climate control.",
      climate_hint_html: "No climate entity detected yet. Select your <b>Vehicle Device</b> above or assign an entity under <b>Climate & Timer</b>.",
      min_unit: "min",
      ed_tab_layout: "Tiles & Layout",
      ed_tab_settings: "Sensors & Design",
      ed_vehicle: "EV Cockpit Vehicle",
      ed_manual: "Manual / Standalone",
      ed_conn_missing: "Connected · {n} unsupported feature(s) greyed out & hidden",
      ed_conn_all: "Connected · all features supported",
      ed_select_vehicle: "Select your vehicle configured in EV Cockpit.",
      ed_orientation: "Orientation",
      ed_auto: "Auto",
      ed_vertical: "Vertical",
      ed_horizontal: "Wide",
      ed_car_side: "Vehicle (Wide layout)",
      ed_left: "Left",
      ed_right: "Right",
      ed_inline: "Inline in grid",
      ed_grid_preview: "Grid Preview",
      ed_tap_highlight: "Tap a tile to highlight",
      ed_tile_order: "Tile Order & Size",
      ed_reset: "Reset",
      ed_all_hidden: "All tiles are hidden.",
      ed_dock_badge: "Wide: {side}",
      ed_missing_badge: "{hint} · hidden",
      ed_no_sensor: "No sensor",
      ed_size_lbl: "Size:",
      ed_icon_only: "Icon only",
      ed_hint_html: "Tip: Drag tiles by the handle or use the arrows to reorder. In the 4-column grid choose between <b>4×2</b>, <b>4×1</b>, <b>2×2</b>, <b>2×1</b> and <b>1×1 (icon only)</b>.",
      ed_up: "Move up",
      ed_down: "Move down",
      ed_hide: "Hide",
      ed_show: "Show",
      tertials: ["Jan–Apr", "May–Aug", "Sep–Dec"],
    },
    fr: {
      my_ev: "Mon VE",
      tile_hero: "Véhicule & Statut",
      tile_battery: "Batterie & Autonomie",
      tile_consumption: "Consommation",
      tile_trips: "Trajets",
      tile_climate: "Climatisation",
      tile_charge: "Recharge",
      tile_location: "Position",
      miss_battery: "Aucun capteur SoC",
      miss_consumption: "Aucun capteur SoC / km",
      miss_trips: "Aucun odomètre",
      miss_climate: "Aucune entité climatisation",
      miss_charge: "Aucun capteur de charge",
      miss_location: "Aucun tracker GPS",
      refresh: "Actualiser",
      updated_at: "À jour {t}",
      charging_short: "En charge",
      charging_kw: "Charge · {kw} kW",
      plugged_short: "Branché · {t}",
      ready: "Prêt",
      plugged: "Branché",
      charging_active: "Charge active",
      charging_active_kw: "En charge à {kw} kW",
      cable_paused: "Câble branché (en pause)",
      driving_ign: "En conduite (contact mis)",
      limit_short: "Limite {v}%",
      battery_lbl: "Batterie",
      range_lbl: "Autonomie",
      avg_cons_lbl: "Conso. moyenne",
      last_7_days: "7 derniers jours",
      last_trip_short: "Dernier : {dist}",
      trip_one: "trajet",
      trip_many: "trajets",
      control: "Contrôler",
      active: "Actif",
      active_temp: "Actif · {temp}",
      timer_time: "Minuterie · {t}",
      start: "Démarrer",
      off: "Arrêt",
      on: "Marche",
      trigger: "Activer",
      planned_time: "Prévu · {t}",
      sessions_planner: "{n} charges · Planif.",
      plan_history: "Planifier & Historique",
      route: "Itinéraire",
      loc_unknown: "Position inconnue",
      home: "Domicile",
      away: "En déplacement",
      close: "Fermer",
      projection: "Estimation",
      soc_history: "Historique de batterie",
      range_24h: "24 h",
      range_10d: "10 jours",
      charge_limit: "Limite de charge",
      ha_charge_limit: "Limite de charge HA",
      ha_limit_on: "Active · met la charge en pause auto",
      ha_limit_off: "Désactivée · appuyer pour activer",
      limit_sub_edit: "Niveau cible (paliers de 5 %)",
      limit_sub_local: "Niveau cible (local · aucune entité HA)",
      limit_hint_html: "Associez une <b>entité de limite de charge</b> dans <b>Recharge, Limite & Minuterie</b>.",
      open_ha_history: "Ouvrir l'historique Home Assistant",
      tab_battery: "Batterie",
      tab_v2x: "V2L / V2X",
      cycles_title: "Cycles de batterie (Continu)",
      cycles_formula: "Base {b} + kWh chargés / {cap} kWh",
      cycles_direct: "Directement du capteur véhicule",
      cycles_unit: "cycles",
      cycles_save: "Définir base",
      cycles_saved: "Enregistré ✓",
      v2x_power: "Puissance V2L / V2X",
      v2x_discharged: "Déchargé (Total)",
      v2x_savings: "Économies",
      v2x_active: "Décharge active",
      v2x_idle: "Prêt / Inactif",
      v2x_sessions_cnt: "{n} sessions",
      v2x_rem_time: "Restant {t}",
      v2x_rem_none: "Restant –",
      v2x_history: "Historique V2L / V2X",
      v2x_empty: "Aucune session V2L/V2X enregistrée.",
      v2x_tile_active: "V2L actif",
      dynamic_tag: " (dynamique)",
      live_home_tariff: "Domicile · {rate}/kWh · {cost} jusqu'ici",
      smart_tariff_window: "Fenêtre tarifaire optimale active ({rate}/kWh)",
      smart_window_plan: "Fenêtre optimale : {s}–{e} · moy. {rate}/kWh{sav}",
      smart_window_sav: " (économise ~{amt})",
      cons_cal_title: "Calibration ordinateur de bord",
      cons_cal_hint: "Optionnel : saisissez la distance et conso moyenne du véhicule pour plus de précision",
      cons_cal_active: "Base : {dist} @ {cons} {u}{delta}",
      cons_cal_delta: " · +{d} depuis",
      cons_cal_save: "Calibrer",
      cons_cal_saved: "Calibré ✓",
      cons_cal_reset: "Réinitialiser",
      open_ha_details: "Ouvrir les détails Home Assistant",
      no_change: "inchangé",
      time_oclock: "{t}",
      charge_sheet_title: "Recharge & Historique",
      tab_active_charge: "Charge en cours",
      tab_planned_charge: "Planification",
      tab_charge_history: "Historique",
      charge_power: "Puissance",
      not_active: "Inactive",
      target_limit: "Cible / Limite",
      expected_end: "Fin estimée",
      target_reached: "Cible atteinte",
      current_soc: "Actuel {v} %",
      soc_unknown: "SoC inconnu",
      remaining_eta: "Reste {dur}{tap} · {s0}→{s1}%",
      soc_target: "{s0} % · Cible {s1} %",
      cable_connected: "Câble connecté",
      not_plugged: "Débranché",
      planned_for: "Prévu pour {t}",
      plugged_paused: "Branché (en pause)",
      no_charge_active: "Aucune charge active",
      added_energy_lbl: "Ajouté",
      charge_rate_lbl: "Vitesse",
      live_curve_title: "Courbe de charge en direct",
      tapering_on: "Tapering actif",
      tapering_plus: "Tapering +{m}m",
      tapering_linear: "Linéaire",
      since_peak: "{type} · depuis {t} · Max {kw} kW",
      cons_basis_trip: "Conso : {cons}{route}",
      cons_basis_avg: "Conso moy. : {cons}",
      tapering_hist_one: "courbe DC",
      tapering_hist_many: "courbes DC",
      tapering_ref: "courbe de réf.",
      tapering_forecast: " · Prévision : {src} ({diff})",
      tapering_diff_plus: "+{m} min vs linéaire",
      tapering_linear_note: " · Estimation linéaire",
      scheduled_departure: "Départ programmé",
      charge_before_dep: "Terminer la charge avant le départ",
      departure: "Départ",
      start_charge: "Démarrer la charge",
      pause_charge: "Mettre en pause",
      charge_plan_hint_html: "Configurez une <b>minuterie</b> ou un <b>interrupteur de charge</b> dans les paramètres.",
      charged_energy: "Énergie chargée",
      calendar: "Calendrier",
      list: "Liste",
      src_charges_int: "Enregistré dans EV Cockpit · appuyez pour la courbe",
      src_charges_json: "Données JSON · appuyez pour la courbe",
      src_charges_ha: "Détecté via l'historique HA (10 jours) · appuyez pour la courbe",
      src_charges_demo: "Données d'exemple – aucune charge détectée sur 10 jours",
      no_charges: "Aucune session de charge enregistrée.",
      no_charge_on_day: "Aucune charge enregistrée le {d}.",
      tap_day_charge: "Appuyez sur un jour marqué pour voir les détails.",
      peak_avg_line: "Pic {p} kW · Moy {a} kW",
      dc_fast_charge: "Charge rapide DC",
      ac_charge: "Charge AC",
      charge_station: "Borne de recharge",
      charge_curve: "Courbe de charge",
      details: "Détails",
      peak: "Pic",
      peak_sub: "Maximum",
      avg_short: "Moyenne",
      avg_sub: "Moyenne",
      charged: "Chargé",
      energy: "Énergie",
      charge_power_axis: "Puissance (kW / %)",
      start_end: "Début–Fin",
      enter_charge_cost: "Saisir le coût de charge",
      save: "Enregistrer",
      saved_ok: "Enregistré ✓",
      manual_tag: " · Manuel",
      curve_est_note: "Courbe estimée d'après le SoC et la puissance moyenne.",
      curve_meas_note: "Courbe mesurée · glissez sur la courbe pour les détails.",
      too_few_points: "Pas encore assez de points pour une courbe.",
      too_few_charge_pts: "Trop peu de mesures pour cette session.",
      waiting_live_pts: "En attente des premières mesures de puissance…",
      no_period_data: "Aucune donnée pour cette période.",
      no_cons_period: "Aucune donnée de consommation pour cette période.",
      stats_title: "Stats & Coûts",
      stats_sub: "Consommation, Trajets & Coûts",
      tab_usage: "Conso",
      tab_trips: "Trajets",
      tab_costs: "Coûts",
      src_stats_int: "Données long terme depuis EV Cockpit",
      src_stats_json: "Données JSON liées",
      src_stats_ha: "Détecté via l'historique HA (10 jours)",
      src_stats_demo: "Données d'exemple – aucun trajet détecté sur 10 jours",
      mileage_7d: "Distance (7 jours)",
      tap_day_hint: "Appuyez sur un jour ({u} & moy)",
      evaluation: "Période",
      period_month: "Mensuel",
      period_year: "Annuel",
      period_all: "Total",
      period_all_lbl: "Total (Toutes les données)",
      calendar_year: "Année {y}",
      cons_trend: "Évolution de la consommation",
      cons_trend_daily: "Consommation (Par jour)",
      cons_trend_monthly: "Consommation (Par mois)",
      cons_trend_4m: "Consommation (4 mois)",
      driving_day_one: "jour roulé",
      driving_day_many: "jours roulés",
      month_one: "mois",
      month_many: "mois",
      period_one: "période",
      period_many: "périodes",
      no_driving_days: "Aucun trajet en {p}",
      no_month_data: "Aucune donnée mensuelle en {y}",
      no_longterm_data: "Aucune donnée disponible",
      periods_4m_sub: "{n} {lbl} (4 mois chacune)",
      distance_lbl: "Distance",
      annual_est_title: "Estimation annuelle {y}",
      annual_est_title_mi: "Estimation annuelle {y}",
      annual_completed: "Terminée ({y})",
      annual_prev_year: "Incl. année {y} ({pct} % actuel)",
      annual_proj_cur: "Projection {y} ({pm}/mois)",
      view_lbl: "Vue",
      no_trips: "Aucun trajet enregistré.",
      no_trip_on_day: "Aucun trajet enregistré le {d}.",
      tap_day_trip: "Appuyez sur un jour marqué pour voir les trajets.",
      trip_fallback: "Trajet ({dist})",
      trip_route_lbl: "Distance",
      trip_dist_sub: "Trajet",
      trip_avg_speed_lbl: "Vitesse moy.",
      trip_avg_speed_sub: "Moyenne",
      road_breakdown_title: "Types de routes du trajet",
      road_stats_title: "Conso & part par type de route",
      road_urban: "Urbain",
      road_rural: "Route",
      road_motorway: "Autoroute",
      road_short_urban_note: "Trajet court (< 5 km) dans la même ville → 100 % urbain",
      road_no_track_note: "Aucun tracé GPS enregistré",
      road_share_sub: "{pct} % du trajet · {km}",
      merge_mode_btn: "Fusionner trajets",
      refresh_names_btn: "Actualiser noms",
      refresh_names_busy: "Mise à jour…",
      merge_cancel_btn: "Annuler",
      merge_hint: "Sélectionnez 2 trajets ou plus pour les regrouper en un voyage longue distance.",
      merge_confirm_btn: "Fusionner {n} trajets",
      unmerge_btn: "Séparer en étapes",
      long_trip_badge: "Longue distance · {n} étapes",
      lt_total_time: "Durée totale",
      lt_drive_time: "Conduite",
      lt_charge_time: "Recharge",
      lt_pause_time: "Pauses",
      lt_stops_title: "Étapes, recharges & pauses",
      lt_leg_lbl: "Étape {n}",
      lt_charge_stop: "Arrêt recharge",
      lt_pause_stop: "Pause",
      trip_cost_lbl: "Coût",
      estimated: "Estimé",
      trip_profile_title: "Consommation du trajet ({u})",
      battery_span: "Batterie {s0} % → {s1} %",
      open_route_maps: "Ouvrir l'itinéraire dans Cartes",
      map_no_gps: "Aucune coordonnée GPS enregistrée pour ce trajet.",
      map_no_gps_hint: "Astuce : vérifiez que votre device_tracker enregistre le GPS.",
      map_loading: "Chargement de la carte et de l'itinéraire…",
      map_offline: "Impossible de charger la carte (hors ligne ?).",
      route_calc_wp: "Calcul de l'itinéraire via {n} points GPS…",
      route_calc_direct: "Calcul de l'itinéraire routier…",
      route_osrm_wp: "Itinéraire routier (OSRM) via {n} points GPS",
      route_osrm_direct: "Itinéraire routier (OSRM)",
      route_direct_fallback: "Ligne directe (OSRM indisponible)",
      route_exact_gps: "Trace GPS exacte ({n} points)",
      cost_per_100: "Coût / 100 {u}",
      effective: "Effectif",
      effective_incl_abo: "Effectif (abos inclus)",
      avg_elec_price: "Prix moyen kWh",
      charged_kwh_sub: "{kwh} kWh chargés",
      pure_price_sub: "{p} énergie · {kwh} kWh",
      cost_breakdown: "Répartition des coûts",
      dc_fast_lbl: "Charge rapide DC",
      ac_charge_lbl: "Charge AC",
      subs_lbl: "Abonnements",
      total_lbl: "Total",
      subs_passes_title: "Abonnements & Pass",
      subs_summary: "{m}/mois · {t} tot.",
      no_subs: "Aucun abonnement enregistré.",
      add_new: "Ajouter",
      monthly: "Mensuel",
      one_time: "Ponctuel",
      add_btn: "+ Ajouter",
      sub_ph_rec: "ex. IONITY Passport / Mobilize",
      sub_ph_once: "ex. Pass vacances (1 mois)",
      start_day: "Date de début",
      end_day_opt: "Date de fin (optionnel)",
      runs_1m_until: "Valable 1 mois jusqu'au",
      abo_note_html: "Chaque période dure 1 mois à partir du début. <b>Résilier</b> arrête à la fin du mois en cours en conservant l'historique.",
      charges_costs_title: "Sessions & Coûts",
      tap_to_edit: "Appuyez pour modifier",
      sub_planned: "Planifié",
      sub_active_1m: "Actif · 1 mois",
      sub_once: "Ponctuel",
      sub_ended: "Terminé",
      sub_canceled: "Résilié",
      sub_active: "Actif",
      sub_cancel_btn: "Résilier",
      sub_resume_btn: "Reprendre",
      sub_delete_q: "Supprimer ?",
      sub_per_mo: "{v}/mois",
      sub_prev_err: "La date de fin précède le début.",
      sub_prev_once: "1 mois : {s} – {e}{amt}",
      sub_prev_future: "Débute le {s} · 1re période jusqu'au {e}",
      sub_prev_ended: "Période {s} – {e} · {m}{amt}",
      sub_prev_running: "Actif depuis {s} · {m} (jusqu'au {e}){amt}",
      sub_prev_so_far: " · {v} cumulés",
      sub_line_future: "dès le {s} · jusqu'au {e}",
      sub_line_once: "{s} – {e} · 1 mois",
      sub_line_ended: "{s} – {e} · {c} mois × {a}",
      sub_line_ending: "{s} – {e} · {c} mois × {a} · fin proche",
      sub_line_active: "depuis {s} · {c} mois × {a} · jusqu'au {e}",
      climate_title: "Climatisation",
      climate_start: "Démarrer la climatisation",
      climate_stop: "Arrêter la climatisation",
      precond_start: "Lancer le préconditionnement",
      climate_running: "Climatisation en cours",
      climate_off: "Éteinte",
      climate_active_target: "Active · Cible {temp}",
      camp_active_target: "Mode Camping actif · Cible {temp}",
      camp_active: "Mode Camping actif",
      target_temp: "Température cible",
      dep_timer: "Minuterie de départ",
      auto_precond: "Préconditionner automatiquement",
      time_lbl: "Heure",
      windows_seats: "Dégivrage & Sièges",
      front_defrost: "Pare-brise",
      rear_defrost: "Lunette arrière",
      seat_left: "Siège gauche",
      seat_right: "Siège droit",
      seat_heat_lvl: "Niveau {l}",
      seat_cool_lvl: "Froid {l}",
      camp_mode: "Mode Camping",
      camp_sub_default: "Relance automatiquement la clim",
      camp_sub_regular: "Relance régulièrement la clim",
      camp_every: "toutes les {m} min",
      camp_stop_below: "Arrêt < {s} %",
      camp_active_parts: "Actif · Relance {p}",
      camp_active_auto: "Actif · relance automatique",
      camp_off_parts: "Arrêt · {p}",
      camp_low_warn: "Batterie sous le seuil de protection – relance automatique en pause.",
      restart_interval: "Intervalle de relance",
      battery_guard: "Protection batterie (Arrêt auto)",
      camp_setup_hint_html: "<b>Mode Camping :</b> Associez un interrupteur <b>Mode Camping</b> dans les paramètres.",
      climate_hint_html: "Aucune entité de climatisation détectée. Sélectionnez votre véhicule dans les paramètres.",
      min_unit: "min",
      ed_tab_layout: "Tuiles & Mise en page",
      ed_tab_settings: "Capteurs & Design",
      ed_vehicle: "Véhicule EV Cockpit",
      ed_manual: "Manuel / Autonome",
      ed_conn_missing: "Connecté · {n} fonction(s) non supportée(s) masquée(s)",
      ed_conn_all: "Connecté · toutes les fonctions supportées",
      ed_select_vehicle: "Sélectionnez votre véhicule EV Cockpit.",
      ed_orientation: "Orientation",
      ed_auto: "Auto",
      ed_vertical: "Portrait",
      ed_horizontal: "Large",
      ed_car_side: "Véhicule (mode large)",
      ed_left: "Gauche",
      ed_right: "Droite",
      ed_inline: "Libre dans la grille",
      ed_grid_preview: "Aperçu de la grille",
      ed_tap_highlight: "Touchez une tuile pour la surligner",
      ed_tile_order: "Ordre & Taille des tuiles",
      ed_reset: "Réinitialiser",
      ed_all_hidden: "Toutes les tuiles sont masquées.",
      ed_dock_badge: "Large : {side}",
      ed_missing_badge: "{hint} · masqué",
      ed_no_sensor: "Aucun capteur",
      ed_size_lbl: "Taille :",
      ed_icon_only: "Icône seule",
      ed_hint_html: "Astuce : Glissez les tuiles ou utilisez les flèches. Tailles disponibles : <b>4×2</b>, <b>4×1</b>, <b>2×2</b>, <b>2×1</b> et <b>1×1 (icône)</b>.",
      ed_up: "Monter",
      ed_down: "Descendre",
      ed_hide: "Masquer",
      ed_show: "Afficher",
      tertials: ["Jan–Avr", "Mai–Aoû", "Sep–Déc"],
    },
    es: {
      my_ev: "Mi VE",
      tile_hero: "Vehículo y Estado",
      tile_battery: "Batería y Autonomía",
      tile_consumption: "Consumo",
      tile_trips: "Viajes",
      tile_climate: "Clima",
      tile_charge: "Carga",
      tile_location: "Ubicación",
      miss_battery: "Sin sensor SoC",
      miss_consumption: "Sin SoC / odómetro",
      miss_trips: "Sin odómetro",
      miss_climate: "Sin entidad de clima",
      miss_charge: "Sin sensor de carga",
      miss_location: "Sin rastreador GPS",
      refresh: "Actualizar",
      updated_at: "Actualizado {t}",
      charging_short: "Cargando",
      charging_kw: "Cargando · {kw} kW",
      plugged_short: "Conectado · {t}",
      ready: "Listo",
      plugged: "Conectado",
      charging_active: "Cargando",
      charging_active_kw: "Cargando a {kw} kW",
      cable_paused: "Cable conectado (en pausa)",
      driving_ign: "Conduciendo (contacto activo)",
      limit_short: "Límite {v}%",
      battery_lbl: "Batería",
      range_lbl: "Autonomía",
      avg_cons_lbl: "Consumo medio",
      last_7_days: "Últimos 7 días",
      last_trip_short: "Último: {dist}",
      trip_one: "viaje",
      trip_many: "viajes",
      control: "Controlar",
      active: "Activo",
      active_temp: "Activo · {temp}",
      timer_time: "Timer · {t}",
      start: "Iniciar",
      off: "Apagado",
      on: "Encendido",
      trigger: "Activar",
      planned_time: "Programado · {t}",
      sessions_planner: "{n} cargas · Planif.",
      plan_history: "Programar e Historial",
      route: "Ruta",
      loc_unknown: "Ubicación desconocida",
      home: "Casa",
      away: "En ruta",
      close: "Cerrar",
      projection: "Estimación",
      soc_history: "Historial de batería",
      range_24h: "24 h",
      range_10d: "10 días",
      charge_limit: "Límite de carga",
      ha_charge_limit: "Límite de carga HA",
      ha_limit_on: "Activo · pausa la carga automáticamente",
      ha_limit_off: "Desactivado · toca para activar",
      limit_sub_edit: "Nivel objetivo (pasos de 5 %)",
      limit_sub_local: "Nivel objetivo (local · sin entidad HA)",
      limit_hint_html: "Asigna una <b>entidad de límite de carga</b> en <b>Carga, Límite y Temporizador</b>.",
      open_ha_history: "Abrir historial de Home Assistant",
      tab_battery: "Batería",
      tab_v2x: "V2L / V2X",
      cycles_title: "Ciclos de batería (Continuo)",
      cycles_formula: "Base {b} + kWh cargados / {cap} kWh",
      cycles_direct: "Directo del sensor del vehículo",
      cycles_unit: "ciclos",
      cycles_save: "Fijar base",
      cycles_saved: "Guardado ✓",
      v2x_power: "Potencia V2L / V2X",
      v2x_discharged: "Descargado (Total)",
      v2x_savings: "Ahorro",
      v2x_active: "Descargando",
      v2x_idle: "Listo / Inactivo",
      v2x_sessions_cnt: "{n} sesiones",
      v2x_rem_time: "Restante {t}",
      v2x_rem_none: "Restante –",
      v2x_history: "Historial V2L / V2X",
      v2x_empty: "Aún no hay sesiones V2L/V2X guardadas.",
      v2x_tile_active: "V2L activo",
      dynamic_tag: " (dinámica)",
      live_home_tariff: "Casa · {rate}/kWh · {cost} hasta ahora",
      smart_tariff_window: "Franja más barata activa ({rate}/kWh ahora)",
      smart_window_plan: "Franja óptima: {s}–{e} · media {rate}/kWh{sav}",
      smart_window_sav: " (ahorra ~{amt})",
      cons_cal_title: "Calibración ordenador de a bordo",
      cons_cal_hint: "Opcional: introduce la distancia y consumo medio del coche para mayor precisión",
      cons_cal_active: "Base: {dist} @ {cons} {u}{delta}",
      cons_cal_delta: " · +{d} desde entonces",
      cons_cal_save: "Calibrar",
      cons_cal_saved: "Calibrado ✓",
      cons_cal_reset: "Restablecer",
      open_ha_details: "Abrir detalles de Home Assistant",
      no_change: "sin cambios",
      time_oclock: "{t}",
      charge_sheet_title: "Carga e Historial",
      tab_active_charge: "Carga activa",
      tab_planned_charge: "Programada",
      tab_charge_history: "Historial",
      charge_power: "Potencia de carga",
      not_active: "Inactiva",
      target_limit: "Objetivo / Límite",
      expected_end: "Fin estimado",
      target_reached: "Objetivo alcanzado",
      current_soc: "Actual {v} %",
      soc_unknown: "SoC desconocido",
      remaining_eta: "Quedan {dur}{tap} · {s0}→{s1}%",
      soc_target: "{s0} % · Objetivo {s1} %",
      cable_connected: "Cable conectado",
      not_plugged: "Desconectado",
      planned_for: "Programado para {t}",
      plugged_paused: "Conectado (en pausa)",
      no_charge_active: "Sin carga activa",
      added_energy_lbl: "Añadido",
      charge_rate_lbl: "Velocidad",
      live_curve_title: "Curva de carga en directo",
      tapering_on: "Tapering activo",
      tapering_plus: "Tapering +{m}m",
      tapering_linear: "Lineal",
      since_peak: "{type} · desde {t} · Máx {kw} kW",
      cons_basis_trip: "Consumo: {cons}{route}",
      cons_basis_avg: "Consumo medio: {cons}",
      tapering_hist_one: "curva DC",
      tapering_hist_many: "curvas DC",
      tapering_ref: "curva de ref.",
      tapering_forecast: " · Pronóstico: {src} ({diff})",
      tapering_diff_plus: "+{m} min vs lineal",
      tapering_linear_note: " · Tiempo restante lineal",
      scheduled_departure: "Salida programada",
      charge_before_dep: "Completar carga antes de salir",
      departure: "Salida",
      start_charge: "Iniciar carga",
      pause_charge: "Pausar carga",
      charge_plan_hint_html: "Configura un <b>temporizador</b> o <b>interruptor de carga</b> en los ajustes.",
      charged_energy: "Energía cargada",
      calendar: "Calendario",
      list: "Lista",
      src_charges_int: "Guardado en EV Cockpit · toca una sesión para ver la curva",
      src_charges_json: "Datos JSON · toca una sesión para ver la curva",
      src_charges_ha: "Detectado del historial de HA (10 días) · toca para la curva",
      src_charges_demo: "Datos de ejemplo – sin cargas detectadas en los últimos 10 días",
      no_charges: "Aún no hay sesiones de carga registradas.",
      no_charge_on_day: "No hay cargas registradas el {d}.",
      tap_day_charge: "Toca un día marcado para ver los detalles.",
      peak_avg_line: "Pico {p} kW · Media {a} kW",
      dc_fast_charge: "Carga rápida DC",
      ac_charge: "Carga AC",
      charge_station: "Estación de carga",
      charge_curve: "Curva de carga",
      details: "Detalles",
      peak: "Pico",
      peak_sub: "Máximo",
      avg_short: "Media",
      avg_sub: "Promedio",
      charged: "Cargado",
      energy: "Energía",
      charge_power_axis: "Potencia (kW / %)",
      start_end: "Inicio–Fin",
      enter_charge_cost: "Introducir coste de carga",
      save: "Guardar",
      saved_ok: "Guardado ✓",
      manual_tag: " · Manual",
      curve_est_note: "Curva estimada a partir del SoC y la potencia media.",
      curve_meas_note: "Curva medida · desliza sobre la gráfica para ver kW exactos.",
      too_few_points: "Aún no hay suficientes puntos para la curva.",
      too_few_charge_pts: "Muy pocos puntos registrados para esta sesión.",
      waiting_live_pts: "Esperando primeras muestras de potencia…",
      no_period_data: "No hay datos para este período.",
      no_cons_period: "No hay datos de consumo para este período.",
      stats_title: "Estadísticas y Costes",
      stats_sub: "Consumo, Viajes y Costes",
      tab_usage: "Consumo",
      tab_trips: "Viajes",
      tab_costs: "Costes",
      src_stats_int: "Datos a largo plazo de EV Cockpit",
      src_stats_json: "Conectado a datos JSON",
      src_stats_ha: "Detectado del historial de HA (10 días)",
      src_stats_demo: "Datos de ejemplo – sin viajes detectados en los últimos 10 días",
      mileage_7d: "Distancia (7 días)",
      tap_day_hint: "Toca un día ({u} y media)",
      evaluation: "Período",
      period_month: "Mensual",
      period_year: "Anual",
      period_all: "Total",
      period_all_lbl: "Total (Todos los datos)",
      calendar_year: "Año {y}",
      cons_trend: "Tendencia de consumo",
      cons_trend_daily: "Consumo (Diario)",
      cons_trend_monthly: "Consumo (Mensual)",
      cons_trend_4m: "Consumo (4 meses)",
      driving_day_one: "día",
      driving_day_many: "días",
      month_one: "mes",
      month_many: "meses",
      period_one: "período",
      period_many: "períodos",
      no_driving_days: "Sin días de conducción en {p}",
      no_month_data: "Sin datos mensuales en {y}",
      no_longterm_data: "No hay datos disponibles",
      periods_4m_sub: "{n} {lbl} (4 meses c/u)",
      distance_lbl: "Distancia",
      annual_est_title: "Estimación anual {y}",
      annual_est_title_mi: "Estimación anual {y}",
      annual_completed: "Completado ({y})",
      annual_prev_year: "Incl. año {y} ({pct} % actual)",
      annual_proj_cur: "Proyección {y} ({pm}/mes)",
      view_lbl: "Vista",
      no_trips: "Aún no hay viajes registrados.",
      no_trip_on_day: "No hay viajes registrados el {d}.",
      tap_day_trip: "Toca un día marcado para ver los viajes.",
      trip_fallback: "Viaje ({dist})",
      trip_route_lbl: "Distancia",
      trip_dist_sub: "Viaje",
      trip_avg_speed_lbl: "Velocidad media",
      trip_avg_speed_sub: "Promedio",
      road_breakdown_title: "Tipos de vía del viaje",
      road_stats_title: "Consumo y porcentaje por tipo de vía",
      road_urban: "Urbano",
      road_rural: "Carretera",
      road_motorway: "Autopista",
      road_short_urban_note: "Viaje corto (< 5 km) en la misma localidad → 100 % urbano",
      road_no_track_note: "Sin registro GPS",
      road_share_sub: "{pct}% del viaje · {km}",
      merge_mode_btn: "Unir viajes",
      refresh_names_btn: "Actualizar nombres",
      refresh_names_busy: "Actualizando…",
      merge_cancel_btn: "Cancelar",
      merge_hint: "Selecciona 2 o más viajes para combinarlos en un viaje de larga distancia.",
      merge_confirm_btn: "Unir {n} viajes",
      unmerge_btn: "Dividir en tramos",
      long_trip_badge: "Larga distancia · {n} tramos",
      lt_total_time: "Tiempo total",
      lt_drive_time: "Conducción",
      lt_charge_time: "Carga",
      lt_pause_time: "Pausas",
      lt_stops_title: "Tramos, cargas y pausas",
      lt_leg_lbl: "Tramo {n}",
      lt_charge_stop: "Parada de carga",
      lt_pause_stop: "Pausa",
      trip_cost_lbl: "Coste",
      estimated: "Estimado",
      trip_profile_title: "Consumo del viaje ({u})",
      battery_span: "Batería {s0} % → {s1} %",
      open_route_maps: "Abrir ruta en Mapas",
      map_no_gps: "No hay coordenadas GPS guardadas para este viaje.",
      map_no_gps_hint: "Consejo: asegúrate de que tu device_tracker guarde coordenadas GPS.",
      map_loading: "Cargando mapa y ruta…",
      map_offline: "No se pudo cargar el mapa (¿sin conexión?).",
      route_calc_wp: "Calculando ruta por carretera con {n} puntos GPS…",
      route_calc_direct: "Calculando ruta entre inicio y destino…",
      route_osrm_wp: "Ruta por carretera (OSRM) con {n} puntos GPS",
      route_osrm_direct: "Ruta por carretera (OSRM)",
      route_direct_fallback: "Línea directa (OSRM no disponible)",
      route_exact_gps: "Traza GPS exacta ({n} puntos)",
      cost_per_100: "Coste / 100 {u}",
      effective: "Efectivo",
      effective_incl_abo: "Efectivo (con suscrip.)",
      avg_elec_price: "Precio medio kWh",
      charged_kwh_sub: "{kwh} kWh cargados",
      pure_price_sub: "{p} energía · {kwh} kWh",
      cost_breakdown: "Desglose de costes",
      dc_fast_lbl: "Carga rápida DC",
      ac_charge_lbl: "Carga AC",
      subs_lbl: "Suscripciones",
      total_lbl: "Total",
      subs_passes_title: "Suscripciones y Bonos",
      subs_summary: "{m}/mes · {t} tot.",
      no_subs: "Aún no hay suscripciones registradas.",
      add_new: "Añadir nuevo",
      monthly: "Mensual",
      one_time: "Puntual",
      add_btn: "+ Añadir",
      sub_ph_rec: "ej. IONITY Passport / Tesla",
      sub_ph_once: "ej. Bono viaje (1 mes)",
      start_day: "Fecha inicio",
      end_day_opt: "Fecha fin (opcional)",
      runs_1m_until: "Válido 1 mes hasta",
      abo_note_html: "Cada ciclo dura 1 mes desde la fecha de inicio. <b>Cancelar</b> finaliza al terminar el ciclo actual conservando el historial.",
      charges_costs_title: "Sesiones y Costes",
      tap_to_edit: "Toca para editar",
      sub_planned: "Programada",
      sub_active_1m: "Activa · 1 mes",
      sub_once: "Puntual",
      sub_ended: "Finalizada",
      sub_canceled: "Cancelada",
      sub_active: "Activa",
      sub_cancel_btn: "Cancelar",
      sub_resume_btn: "Reanudar",
      sub_delete_q: "¿Eliminar?",
      sub_per_mo: "{v}/mes",
      sub_prev_err: "La fecha de fin es anterior al inicio.",
      sub_prev_once: "1 mes: {s} – {e}{amt}",
      sub_prev_future: "Inicia el {s} · 1er ciclo hasta {e}",
      sub_prev_ended: "Período {s} – {e} · {m}{amt}",
      sub_prev_running: "Activa desde {s} · {m} (hasta {e}){amt}",
      sub_prev_so_far: " · {v} acumulados",
      sub_line_future: "desde {s} · hasta {e}",
      sub_line_once: "{s} – {e} · 1 mes",
      sub_line_ended: "{s} – {e} · {c} mes(es) × {a}",
      sub_line_ending: "{s} – {e} · {c} mes(es) × {a} · finaliza pronto",
      sub_line_active: "desde {s} · {c} mes(es) × {a} · hasta {e}",
      climate_title: "Climatización",
      climate_start: "Iniciar clima",
      climate_stop: "Detener clima",
      precond_start: "Iniciar preacondicionamiento",
      climate_running: "Climatización activa",
      climate_off: "Apagado",
      climate_active_target: "Activo · Objetivo {temp}",
      camp_active_target: "Modo Camping activo · Objetivo {temp}",
      camp_active: "Modo Camping activo",
      target_temp: "Temperatura objetivo",
      dep_timer: "Temporizador de salida",
      auto_precond: "Preacondicionar automáticamente",
      time_lbl: "Hora",
      windows_seats: "Desempañador y Asientos",
      front_defrost: "Parabrisas",
      rear_defrost: "Luneta trasera",
      seat_left: "Asiento izq.",
      seat_right: "Asiento der.",
      seat_heat_lvl: "Nivel {l}",
      seat_cool_lvl: "Frío {l}",
      camp_mode: "Modo Camping",
      camp_sub_default: "Reinicia el clima automáticamente",
      camp_sub_regular: "Reinicia el clima periódicamente",
      camp_every: "cada {m} min",
      camp_stop_below: "Parar < {s} %",
      camp_active_parts: "Activo · Reinicio {p}",
      camp_active_auto: "Activo · reinicio automático",
      camp_off_parts: "Apagado · {p}",
      camp_low_warn: "Batería por debajo del límite – reinicio automático en pausa.",
      restart_interval: "Intervalo de reinicio",
      battery_guard: "Protección de batería (Auto-Stop)",
      camp_setup_hint_html: "<b>Modo Camping:</b> Asigna un interruptor <b>Modo Camping</b> en los ajustes.",
      climate_hint_html: "Aún no se ha detectado una entidad de clima. Selecciona tu vehículo arriba.",
      min_unit: "min",
      ed_tab_layout: "Tarjetas y Diseño",
      ed_tab_settings: "Sensores y Estilo",
      ed_vehicle: "Vehículo EV Cockpit",
      ed_manual: "Manual / Independiente",
      ed_conn_missing: "Conectado · {n} función(es) no soportada(s) oculta(s)",
      ed_conn_all: "Conectado · todas las funciones soportadas",
      ed_select_vehicle: "Selecciona tu vehículo configurado en EV Cockpit.",
      ed_orientation: "Orientación",
      ed_auto: "Auto",
      ed_vertical: "Vertical",
      ed_horizontal: "Ancho",
      ed_car_side: "Vehículo (modo ancho)",
      ed_left: "Izquierda",
      ed_right: "Derecha",
      ed_inline: "Libre en cuadrícula",
      ed_grid_preview: "Vista previa",
      ed_tap_highlight: "Toca una tarjeta para resaltar",
      ed_tile_order: "Orden y Tamaño",
      ed_reset: "Restablecer",
      ed_all_hidden: "Todas las tarjetas están ocultas.",
      ed_dock_badge: "Ancho: {side}",
      ed_missing_badge: "{hint} · oculto",
      ed_no_sensor: "Sin sensor",
      ed_size_lbl: "Tamaño:",
      ed_icon_only: "Solo icono",
      ed_hint_html: "Consejo: Arrastra las tarjetas o usa las flechas. Tamaños: <b>4×2</b>, <b>4×1</b>, <b>2×2</b>, <b>2×1</b> y <b>1×1 (solo icono)</b>.",
      ed_up: "Subir",
      ed_down: "Bajar",
      ed_hide: "Ocultar",
      ed_show: "Mostrar",
      tertials: ["Ene–Abr", "May–Ago", "Sep–Dic"],
    },
  };

  function tr(lang, key, vars = null) {
    const dict = I18N[lang] || I18N.en;
    let out = dict[key] ?? I18N.en[key] ?? I18N.de[key] ?? key;
    if (vars && typeof out === "string") {
      for (const [k, v] of Object.entries(vars)) {
        out = out.replaceAll(`{${k}}`, String(v ?? ""));
      }
    }
    return out;
  }

  function getLocalizedDaysShort(lang) {
    const map = {
      de: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"],
      en: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
      fr: ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"],
      es: ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"],
    };
    return map[lang] || map.en;
  }

  function getLocalizedMonths(lang, short = false) {
    const full = {
      de: ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"],
      en: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
      fr: ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"],
      es: ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"],
    };
    const abbr = {
      de: ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"],
      en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
      fr: ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Aoû", "Sep", "Oct", "Nov", "Déc"],
      es: ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"],
    };
    const src = short ? abbr : full;
    return src[lang] || src.en;
  }

  const DAYS_SHORT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
  const MONTHS_DE = getLocalizedMonths("de", false);
  const MONTHS_SHORT = getLocalizedMonths("de", true);

  const TILE_DEFS = [
    { id: "hero", labelKey: "tile_hero", label: "Fahrzeug & Status", icon: "mdi:car-electric", defaultSize: "4x2", defaultVisible: true, missingKey: "", missingHint: "" },
    { id: "battery", labelKey: "tile_battery", label: "Akku & Reichweite", icon: "mdi:battery-charging", defaultSize: "2x2", defaultVisible: true, missingKey: "miss_battery", missingHint: "Kein SoC-Sensor" },
    { id: "consumption", labelKey: "tile_consumption", label: "Verbrauch", icon: "mdi:chart-areaspline", defaultSize: "2x1", defaultVisible: true, missingKey: "miss_consumption", missingHint: "Kein SoC- / km-Sensor" },
    { id: "trips", labelKey: "tile_trips", label: "Fahrtenbuch", icon: "mdi:road-variant", defaultSize: "2x1", defaultVisible: true, missingKey: "miss_trips", missingHint: "Kein Kilometerstand" },
    { id: "climate", labelKey: "tile_climate", label: "Klima", icon: "mdi:fan", defaultSize: "2x1", defaultVisible: true, missingKey: "miss_climate", missingHint: "Keine Klima-Entität" },
    { id: "charge", labelKey: "tile_charge", label: "Laden", icon: "mdi:calendar-clock", defaultSize: "2x1", defaultVisible: true, missingKey: "miss_charge", missingHint: "Kein Lade-Sensor" },
    { id: "location", labelKey: "tile_location", label: "Standort", icon: "mdi:map-marker-outline", defaultSize: "4x1", defaultVisible: true, missingKey: "miss_location", missingHint: "Kein GPS-Tracker" },
  ];

  const TILE_DEF_MAP = Object.fromEntries(TILE_DEFS.map((d) => [d.id, d]));
  const VALID_TILE_SIZES = new Set(["1x1", "2x1", "2x2", "4x1", "4x2"]);

  function migrateTileSize(rawSize, tileId) {
    if (VALID_TILE_SIZES.has(rawSize)) return rawSize;
    if (rawSize === "half") return "2x1";
    if (rawSize === "tall") return "2x2";
    if (rawSize === "full") return tileId === "hero" ? "4x2" : "4x1";
    return TILE_DEF_MAP[tileId]?.defaultSize || "2x1";
  }

  function parseTileSpan(size, cols = 4) {
    switch (size) {
      case "4x2": return { cs: Math.min(4, cols), rs: 2 };
      case "4x1": return { cs: Math.min(4, cols), rs: 1 };
      case "2x2": return { cs: Math.min(2, cols), rs: 2 };
      case "2x1": return { cs: Math.min(2, cols), rs: 1 };
      case "1x1": return { cs: 1, rs: 1 };
      default:    return { cs: Math.min(2, cols), rs: 1 };
    }
  }

  function getDefaultTiles(config = {}) {
    const showActions = config?.show_actions !== false;
    const showLocation = config?.show_location !== false;
    return TILE_DEFS.map((d) => ({
      id: d.id,
      size: d.defaultSize,
      visible:
        d.id === "climate" || d.id === "charge"
          ? showActions
          : d.id === "location"
          ? showLocation
          : d.defaultVisible,
    }));
  }

  function normalizeTilesConfig(config = {}) {
    const raw = config?.tiles;
    if (!Array.isArray(raw) || !raw.length) {
      return getDefaultTiles(config);
    }
    const seen = new Set();
    const out = [];
    for (const item of raw) {
      const id = typeof item === "string" ? item : item?.id;
      const def = TILE_DEF_MAP[id];
      if (!def || seen.has(id)) continue;
      seen.add(id);
      const rawSize = typeof item === "object" && item ? item.size : def.defaultSize;
      const size = migrateTileSize(rawSize, id);
      const visible = typeof item === "object" && item ? item.visible !== false : true;
      out.push({ id, size, visible });
    }
    for (const def of TILE_DEFS) {
      if (!seen.has(def.id)) {
        out.push({ id: def.id, size: def.defaultSize, visible: def.defaultVisible });
      }
    }
    return out;
  }

  function computeGridPlacement(tiles, cols = 4) {
    const occupied = [];
    const isFree = (r, c, rs, cs) => {
      for (let rr = r; rr < r + rs; rr++) {
        for (let cc = c; cc < c + cs; cc++) {
          if (occupied[rr]?.[cc]) return false;
        }
      }
      return true;
    };
    const mark = (r, c, rs, cs) => {
      for (let rr = r; rr < r + rs; rr++) {
        if (!occupied[rr]) occupied[rr] = [];
        for (let cc = c; cc < c + cs; cc++) {
          occupied[rr][cc] = true;
        }
      }
    };
    const placements = [];
    let maxRow = 0;
    for (const t of tiles) {
      if (!t.visible) continue;
      const { cs, rs } = parseTileSpan(t.size, cols);
      let placed = false;
      for (let r = 0; !placed; r++) {
        for (let c = 0; c <= cols - cs; c++) {
          if (isFree(r, c, rs, cs)) {
            mark(r, c, rs, cs);
            placements.push({ ...t, row: r + 1, col: c + 1, rowSpan: rs, colSpan: cs });
            if (r + rs > maxRow) maxRow = r + rs;
            placed = true;
            break;
          }
        }
      }
    }
    return { placements, rowCount: Math.max(1, maxRow) };
  }

  let leafletLoadPromise = null;
  function loadLeaflet() {
    if (window.L && typeof window.L.map === "function") {
      return Promise.resolve(window.L);
    }
    if (leafletLoadPromise) return leafletLoadPromise;
    leafletLoadPromise = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = LEAFLET_JS_URL;
      script.async = true;
      script.onload = () => (window.L ? resolve(window.L) : reject(new Error("Leaflet nicht geladen")));
      script.onerror = () => {
        leafletLoadPromise = null;
        reject(new Error("Leaflet CDN Fehler"));
      };
      document.head.appendChild(script);
    });
    return leafletLoadPromise;
  }

  function ensureKodchasanFont() {
    if (document.getElementById("ev-hero-font-kodchasan")) return;
    const link = document.createElement("link");
    link.id = "ev-hero-font-kodchasan";
    link.rel = "stylesheet";
    link.href = "https://fonts.googleapis.com/css2?family=Kodchasan:wght@400;500;600;700&display=swap";
    document.head.appendChild(link);
  }

  function toIsoDate(d) {
    const dt = d instanceof Date ? d : new Date(d);
    if (Number.isNaN(dt.getTime())) return "";
    return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
  }

  function toHHMM(d) {
    const dt = d instanceof Date ? d : new Date(d);
    if (Number.isNaN(dt.getTime())) return "";
    return `${String(dt.getHours()).padStart(2, "0")}:${String(dt.getMinutes()).padStart(2, "0")}`;
  }

  function toDDMM(d) {
    const dt = d instanceof Date ? d : new Date(d);
    if (Number.isNaN(dt.getTime())) return "–";
    return `${String(dt.getDate()).padStart(2, "0")}.${String(dt.getMonth() + 1).padStart(2, "0")}`;
  }

  function formatDeDate(iso, locale = CURRENT_LOCALE) {
    if (!iso) return "–";
    const dt = new Date(iso.length === 10 ? `${iso}T12:00:00` : iso);
    if (Number.isNaN(dt.getTime())) return String(iso);
    return dt.toLocaleDateString(locale || "en-US", { day: "2-digit", month: "2-digit", year: "2-digit" });
  }

  function fmtNum(val, digits = 1, locale = CURRENT_LOCALE) {
    if (!Number.isFinite(val)) return "–";
    return val.toLocaleString(locale || "en-US", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function parseHistoryTs(item) {
    const raw = item?.last_changed ?? item?.last_updated ?? item?.lu ?? item?.lc;
    if (typeof raw === "number") return raw > 1e12 ? raw : raw * 1000;
    if (typeof raw === "string") {
      const n = Number(raw);
      if (Number.isFinite(n)) return n > 1e12 ? n : n * 1000;
      const p = Date.parse(raw);
      if (Number.isFinite(p)) return p;
    }
    return NaN;
  }

  function buildSyntheticCurve(socStart, socEnd, avgKw, peakKw, type) {
    const s0 = Number.isFinite(socStart) ? Math.max(0, Math.min(98, Math.round(socStart))) : 20;
    const s1 = Number.isFinite(socEnd) ? Math.max(s0 + 2, Math.min(100, Math.round(socEnd))) : 80;
    const pKw = Math.max(1, peakKw || avgKw || (type === "DC" ? 120 : 11));
    const aKw = Math.max(1, avgKw || pKw * (type === "DC" ? 0.72 : 0.96));
    const steps = 8;
    const pts = [];

    for (let i = 0; i <= steps; i++) {
      const f = i / steps;
      const soc = Math.round(s0 + f * (s1 - s0));
      let kw = aKw;
      if (type === "DC") {
        if (f < 0.15) kw = pKw * (0.72 + (f / 0.15) * 0.28);
        else if (soc <= 42) kw = pKw;
        else if (soc <= 80) kw = pKw - ((soc - 42) / 38) * (pKw * 0.45);
        else kw = Math.max(18, pKw * 0.55 * (1 - ((soc - 80) / 25) * 0.72));
      } else {
        kw = soc > 94 ? Math.max(2.5, aKw * (1 - (soc - 94) * 0.1)) : aKw;
      }
      pts.push({ soc, kw: Math.round(kw * 10) / 10 });
    }
    return pts;
  }

  function buildDemoData() {
    const now = new Date();
    const dayOffset = (n) => {
      const d = new Date(now);
      d.setDate(d.getDate() - n);
      return toIsoDate(d);
    };
    const tsOffset = (n) => Date.now() - n * 86400 * 1000;

    const charges = [
      {
        date: dayOffset(1), time: "18:20", ts: tsOffset(1), kwh: 38.4, cost: 18.82, type: "DC",
        location: "IONITY Leonberg", duration: 28, socStart: 18, socEnd: 68, peakKw: 134.2, avgKw: 82.3,
        curve: [
          { soc: 18, kw: 112 }, { soc: 24, kw: 134.2 }, { soc: 34, kw: 129.5 },
          { soc: 45, kw: 108.0 }, { soc: 56, kw: 86.4 }, { soc: 64, kw: 71.2 }, { soc: 68, kw: 64.0 },
        ],
        curveEstimated: false,
      },
      {
        date: dayOffset(4), time: "09:15", ts: tsOffset(4), kwh: 26.2, cost: 11.79, type: "AC",
        location: "SWLB Ludwigsburg", duration: 146, socStart: 42, socEnd: 76, peakKw: 11.0, avgKw: 10.8,
        curve: buildSyntheticCurve(42, 76, 10.8, 11.0, "AC"),
        curveEstimated: true,
      },
      {
        date: dayOffset(7), time: "17:40", ts: tsOffset(7), kwh: 44.8, cost: 23.30, type: "DC",
        location: "EWE Go Ditzingen", duration: 34, socStart: 22, socEnd: 80, peakKw: 128.0, avgKw: 79.1,
        curve: buildSyntheticCurve(22, 80, 79.1, 128.0, "DC"),
        curveEstimated: true,
      },
    ];

    const trips = [
      {
        date: dayOffset(0), time: "07:45", ts: tsOffset(0), km: 32.4, kwh: 5.5, consumption: 17.0, duration: 34,
        from: "Zuhause", to: "Ditzingen",
        track: [[48.8973, 9.1916], [48.8266, 9.0672]],
      },
      {
        date: dayOffset(1), time: "17:10", ts: tsOffset(1), km: 33.1, kwh: 5.9, consumption: 17.8, duration: 38,
        from: "Ditzingen", to: "Zuhause",
        track: [[48.8266, 9.0672], [48.8973, 9.1916]],
      },
      {
        date: dayOffset(3), time: "14:20", ts: tsOffset(3), km: 18.5, kwh: 3.0, consumption: 16.2, duration: 24,
        from: "Ludwigsburg", to: "Stuttgart",
        track: [[48.8973, 9.1916], [48.7758, 9.1829]],
      },
    ];

    return { charges, trips };
  }

  class EvHeroCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._config = {};
      this._hass = null;
      this._currentImgSrc = "";
      this._built = false;
      this._discovered = {};
      this._discoveredKey = "";
      this._integrationEntry = null;
      this._integrationEntities = {};
      this._integrationCaps = null;
      this._integrationCharges = [];
      this._integrationTrips = [];
      this._integrationActiveCharge = null;
      this._integrationLoadedAt = 0;
      this._integrationLoading = false;
      this._integrationKey = "";

      // Daten-Quellen & Caches
      this._charges = [];
      this._trips = [];
      this._jsonCharges = [];
      this._jsonTrips = [];
      this._haCharges = [];
      this._haTrips = [];
      this._chargesSource = "demo";
      this._tripsSource = "demo";
      this._jsonLoadedAt = 0;
      this._historyLoadedAt = 0;
      this._historyEntityKey = "";
      this._loadingHistory = false;
      this._socHistory24h = [];
      this._socHistory10d = [];
      this._haOdoPts = [];
      this._haSocPts = [];
      this._haPowerPts = [];
      this._haIgnPts = [];
      this._liveChargeSession = null;
      this._odoDaily = [];

      // Geocoding & Routing Caches
      this._geoCache = this._loadLocalCache("ev_hero_geo_cache_v1");
      this._routeCache = this._loadLocalCache("ev_hero_route_cache_v2");
      this._geocodingActive = false;
      this._pendingCurrentGeo = "";

      // UI-Zustände
      this._socRange = "24h"; // 24h | 10d
      this._batteryTab = "battery"; // battery | v2x
      this._localCycleState = this._loadLocalCache("ev_hero_cycles_v1");
      this._localConsBaseline = this._loadLocalCache("ev_hero_cons_base_v1");
      this._chargeTab = "plan";
      this._chargeView = "calendar";
      this._tripView = "calendar";
      this._statsTab = "usage";

      // Zeitraum-Steuerung unter Verbrauch
      this._statsPeriodMode = "month"; // month | year | all
      this._statsSelectedMonth = toIsoDate(new Date()).slice(0, 7); // YYYY-MM
      this._statsSelectedYear = String(new Date().getFullYear()); // YYYY

      this._calMonth = new Date(new Date().getFullYear(), new Date().getMonth(), 1);
      this._selectedCalDate = "";
      this._tripCalMonth = new Date(new Date().getFullYear(), new Date().getMonth(), 1);
      this._selectedTripCalDate = "";
      this._selectedCharge = null;
      this._selectedTrip = null;
      this._tripMergeMode = false;
      this._tripMergeSelectedIds = new Set();
      this._nameRefreshPollTimer = null;
      this._nameRefreshActive = false;
      this._selectedTripTag = "";
      this._instId = `evh_${Math.random().toString(36).slice(2, 10)}`;
      this._sheetStack = [];
      this._ignoreNextPopstate = 0;
      this._onPopState = (e) => this._handlePopState(e);
      this._tripMap = null;
      this._tripTileLayer = null;
      this._activeCurveIdx = null;
      this._activeLiveCurvePos = null;
      this._dcTaperingEnabled = true;
      this._activeTripProfIdx = null;
      this._consumptionUnit = "auto";
      this._userPickedConsumptionUnit = false;
      this._lastLocaleKey = "";
      this._activeSocIdx = null;
      this._activeBarIdx = null;
      this._activeChargeBarIdx = null;
      this._activeConsTrendIdx = null;
      this._localChargeLimit = (() => {
        try {
          const saved = parseInt(localStorage.getItem("ev_hero_local_limit_v1") || "", 10);
          return Number.isFinite(saved) && saved >= 20 && saved <= 100 ? saved : 80;
        } catch {
          return 80;
        }
      })();
      this._chargeCostOverrides = this._loadLocalCache("ev_hero_charge_costs_v1");
      this._abos = null;
      this._aboFormType = "recurring"; // recurring | once
      this._aboDeleteConfirmId = "";

      this._mediaQuery = window.matchMedia
        ? window.matchMedia("(prefers-color-scheme: dark)")
        : null;
      this._onMediaChange = () => this._syncThemeClass();
    }

    connectedCallback() {
      if (this._mediaQuery?.addEventListener) {
        this._mediaQuery.addEventListener("change", this._onMediaChange);
      } else if (this._mediaQuery?.addListener) {
        this._mediaQuery.addListener(this._onMediaChange);
      }
      window.addEventListener("popstate", this._onPopState, true);
      this._syncThemeClass();
    }

    disconnectedCallback() {
      if (this._mediaQuery?.removeEventListener) {
        this._mediaQuery.removeEventListener("change", this._onMediaChange);
      } else if (this._mediaQuery?.removeListener) {
        this._mediaQuery.removeListener(this._onMediaChange);
      }
      window.removeEventListener("popstate", this._onPopState, true);
      this._sheetStack = [];
      if (this._nameRefreshPollTimer) {
        clearInterval(this._nameRefreshPollTimer);
        this._nameRefreshPollTimer = null;
      }
      this._destroyTripMap();
    }

    _showSheetModal(dlg) {
      if (!dlg || dlg.open) return;
      dlg._closedByPopstate = false;
      dlg._skipHistoryBack = false;
      dlg.showModal();
      if (!this._sheetStack.includes(dlg)) {
        this._sheetStack.push(dlg);
        try {
          const baseState =
            window.history.state && typeof window.history.state === "object"
              ? { ...window.history.state }
              : {};
          window.history.pushState(
            { ...baseState, _evHeroSheet: dlg.id, _evHeroInst: this._instId },
            "",
            window.location.href
          );
        } catch {}
      }
    }

    _handlePopState(e) {
      if (this._ignoreNextPopstate > 0) {
        this._ignoreNextPopstate -= 1;
        if (e && typeof e.stopImmediatePropagation === "function") e.stopImmediatePropagation();
        return;
      }
      // Remove any already-closed dialogs from stack top
      while (this._sheetStack.length && !this._sheetStack[this._sheetStack.length - 1].open) {
        this._sheetStack.pop();
      }
      if (!this._sheetStack.length) return;
      const topDlg = this._sheetStack.pop();
      if (e && typeof e.stopImmediatePropagation === "function") e.stopImmediatePropagation();
      if (topDlg && topDlg.open) {
        topDlg._closedByPopstate = true;
        topDlg.close();
      }
    }

    static getStubConfig() {
      return {
        entry_id: "",
        device_id: "",
        name: "",
        subtitle: "",
        language: "auto",
        distance_unit: "auto",
        temperature_unit: "auto",
        currency: "",
        theme_style: "auto",
        accent_color: "#34E887",
        layout: "auto",
        car_position: "left",
        odometer_position: "above_car",
        map_provider: "auto",
        consumption_unit: "auto",
        sub_soc_estimation: true,
        dc_tapering_correction: true,
        climate_tap_action: "popup",
        charge_tap_action: "popup",
        use_kodchasan: true,
        battery_capacity_kwh: 77,
        avg_price_per_kwh: 0.49,
        monthly_abo_cost: 0,
        show_range: true,
        show_80_mark: true,
        show_actions: true,
        show_location: true,
        show_status_pill: true,
        show_demo_fallback: true,
      };
    }

    static getConfigElement() {
      return document.createElement("ev-hero-card-editor");
    }

    static getFormSchema(lang = "de") {
      const isDe = String(lang || "de").toLowerCase().startsWith("de");
      const LABELS = {
        entry_id: "EV-Cockpit-Integration (Entry-ID, optional)",
        device_id: "Fahrzeug-Gerät (Fallback ohne Integration)",
        name: "Fahrzeugname",
        subtitle: "Untertitel (optional)",
        theme_style: "Farbmodus (Light / Dark)",
        accent_color: "Akzentfarbe",
        layout: "Ausrichtung",
        car_position: "Autoseite (Querformat)",
        odometer_position: "Kilometerstand-Position",
        map_provider: "Karten-App (Standort & Routen)",
        consumption_unit: "Verbrauchseinheit",
        battery_capacity_kwh: "Akkukapazität (kWh)",
        avg_price_per_kwh: "Fallback-Strompreis (€/kWh)",
        monthly_abo_cost: "Lade-Abo Fixkosten (€/Monat)",
        use_kodchasan: "Schriftart Kodchasan",
        show_range: "Reichweite in Akku-Kachel",
        show_80_mark: "80-%-Marke (Balken)",
        show_actions: "Klima- & Laden-Buttons",
        show_location: "Standort anzeigen",
        show_status_pill: "Datenstand- & Aktualisieren-Button",
        sub_soc_estimation: "Nachkommastellen-SoC & Fahrtverlauf",
        dc_tapering_correction: "DC-Tapering-Korrektur (Restzeit)",
        show_demo_fallback: "Beispieldaten anzeigen (falls keine Historie/JSON)",
        soc_entity: "Akkustand (SoC)",
        range_entity: "Reichweite",
        charging_entity: "Ladestatus",
        charging_attribute: "Ladestatus-Attribut",
        plug_entity: "Steckerstatus",
        power_entity: "Ladeleistung (für Live & Ladekurve)",
        odometer_entity: "Kilometerstand",
        ignition_entity: "Zündungsstatus (On/Off für exakte Fahrten)",
        location_entity: "Standort / GPS-Tracker (auch extern z. B. Freematics)",
        refresh_entity: "Fahrzeug-Aktualisieren Button/Script (optional)",
        time_to_80_entity: "Restzeit bis 80 %",
        time_to_100_entity: "Restzeit bis 100 %",
        consumption_entity: "Ø Verbrauch-Sensor (optional)",
        cost_per_100km_entity: "Kosten pro 100 km (€)",
        monthly_cost_entity: "Monatskosten (€)",
        charges_json_url: "Ladehistorie JSON-Pfad (Langzeitdaten)",
        trips_json_url: "Fahrtenbuch JSON-Pfad (Langzeitdaten)",
        charge_tap_action: "Klick-Aktion (Laden-Button)",
        charge_limit_entity: "Generelles Ladelimit (im Akku-Sheet)",
        charge_switch_entity: "Laden Start / Stopp",
        charge_timer_switch: "Geplantes Laden Aktiv-Schalter",
        charge_timer_time: "Abfahrtszeit",
        charge_navigation_path: "Externer Pfad (z. B. #laden)",
        climate_tap_action: "Klick-Aktion (Klima-Button)",
        climate_entity: "Klima-Steuerung",
        climate_temp_entity: "Zieltemperatur-Helfer",
        climate_timer_switch: "Klima-Timer Aktiv-Schalter",
        climate_timer_time: "Klima-Timer Uhrzeit",
        defrost_front_entity: "Frontscheibenheizung",
        defrost_rear_entity: "Heckscheibenheizung",
        seat_left_entity: "Sitzheizung vorne links",
        seat_right_entity: "Sitzheizung vorne rechts",
        camp_mode_entity: "Camping-Modus Schalter (input_boolean / switch)",
        camp_interval_entity: "Camping-Neustart-Intervall (Minuten, optional)",
        camp_min_soc_entity: "Camping-Akku-Schutzgrenze (%, optional)",
        climate_navigation_path: "Externer Pfad (z. B. #klima)",
        image_entity: "HA Bild-Entität",
        image_normal: "Bild-Pfad Normal",
        image_charging: "Bild-Pfad Laden",
        tap_navigation_path: "Klick-Pfad aufs Auto",
        language: "Sprache / Language",
        distance_unit: "Entfernungseinheit (km / mi)",
        temperature_unit: "Temperatureinheit (°C / °F)",
        currency: "Währung (z. B. EUR, USD, GBP, CHF)",
      };
      const LABELS_EN = {
        entry_id: "EV Cockpit Integration (Entry ID, optional)",
        device_id: "Vehicle Device (standalone fallback)",
        name: "Vehicle Name",
        subtitle: "Subtitle (optional)",
        language: "Language",
        distance_unit: "Distance Unit (km / mi)",
        temperature_unit: "Temperature Unit (°C / °F)",
        currency: "Currency (e.g. EUR, USD, GBP, CHF)",
        theme_style: "Theme Mode (Light / Dark)",
        accent_color: "Accent Color",
        layout: "Orientation",
        car_position: "Vehicle Side (Wide layout)",
        odometer_position: "Odometer Position",
        map_provider: "Maps App (Location & Routes)",
        consumption_unit: "Consumption Unit",
        battery_capacity_kwh: "Battery Capacity (kWh)",
        avg_price_per_kwh: "Fallback Electricity Price (per kWh)",
        monthly_abo_cost: "Monthly Charging Subscription",
        use_kodchasan: "Kodchasan Font",
        show_range: "Show Range in Battery Tile",
        show_80_mark: "80% Marker (Progress Bar)",
        show_actions: "Climate & Charging Buttons",
        show_location: "Show Location",
        show_status_pill: "Status & Refresh Button",
        sub_soc_estimation: "Sub-Percent SoC & Trip Curve",
        dc_tapering_correction: "DC Tapering ETA Correction",
        show_demo_fallback: "Show Sample Data (if no history/JSON)",
        soc_entity: "Battery SoC",
        range_entity: "Range",
        charging_entity: "Charging Status",
        charging_attribute: "Charging Status Attribute",
        plug_entity: "Plug Status",
        power_entity: "Charging Power (Live & Curves)",
        odometer_entity: "Odometer",
        ignition_entity: "Ignition State (for exact trips)",
        location_entity: "Location / GPS Tracker",
        refresh_entity: "Vehicle Refresh Button/Script (optional)",
        time_to_80_entity: "Time to 80%",
        time_to_100_entity: "Time to 100%",
        consumption_entity: "Avg. Consumption Sensor (optional)",
        cost_per_100km_entity: "Cost per 100 km / 100 mi",
        monthly_cost_entity: "Monthly Cost",
        charges_json_url: "Charging History JSON URL",
        trips_json_url: "Trip Log JSON URL",
        charge_tap_action: "Tap Action (Charging Tile)",
        charge_limit_entity: "Charge Limit Entity",
        charge_switch_entity: "Charge Start / Stop",
        charge_timer_switch: "Scheduled Charge Switch",
        charge_timer_time: "Departure Time",
        charge_navigation_path: "External Path (e.g. #charging)",
        climate_tap_action: "Tap Action (Climate Tile)",
        climate_entity: "Climate Control",
        climate_temp_entity: "Target Temperature Entity",
        climate_timer_switch: "Climate Timer Switch",
        climate_timer_time: "Climate Timer Time",
        defrost_front_entity: "Front Defrost",
        defrost_rear_entity: "Rear Defrost",
        seat_left_entity: "Front Left Seat Heater",
        seat_right_entity: "Front Right Seat Heater",
        camp_mode_entity: "Camping Mode Switch",
        camp_interval_entity: "Camping Restart Interval (min)",
        camp_min_soc_entity: "Camping Battery Guard (%)",
        climate_navigation_path: "External Path (e.g. #climate)",
        image_entity: "HA Image Entity",
        image_normal: "Image Path (Idle)",
        image_charging: "Image Path (Charging)",
        tap_navigation_path: "Tap Path on Vehicle",
      };

      const HELPERS = {
        device_id: "Wähle dein Auto – Sensoren werden automatisch erkannt und die letzten 10 Tage aus der HA-Historie ausgewertet.",
        location_entity: "Hier kannst du auch einen genaueren externen GPS-Tracker (z. B. Freematics/Traccar) für exakte Routen hinterlegen.",
        refresh_entity: "Optionaler Button/Script deiner Auto-Integration zum aktiven Abrufen frischer Fahrzeugdaten.",
        ignition_entity: "Trennt Fahrten exakt anhand von Zündung Ein/Aus (z. B. FordPass ignitionstatus). Fallback: 20-Min-Pause am Kilometerstand.",
        charges_json_url: "Langzeit-Ladehistorie (>10 Tage), z. B. /local/capri_charges.json. Neue Einträge in der JSON werden automatisch übernommen.",
        trips_json_url: "Langzeit-Fahrtenbuch (>10 Tage), z. B. /local/capri_trips.json. Neue Einträge und Routen werden automatisch übernommen.",
        power_entity: "Empfohlen für exakte Ladekurven (Peak/Schnitt kW) in der 10-Tage-Auswertung.",
        monthly_abo_cost: "z. B. IONITY Passport / Aral-Abo – wird im Kosten-Donut separat ausgewiesen.",
        sub_soc_estimation: "Schätzt den Akkustand mit Nachkommastellen anhand des Verbrauchs und kalibriert bei jedem 1-%-Sprung neu (verbessert auch den Fahrtverlauf).",
        dc_tapering_correction: "Berücksichtigt beim DC-Schnellladen den Leistungsabfall oberhalb ~40–80 % SoC anhand deiner bisherigen DC-Ladekurven für eine realistischere Restzeit.",
        camp_mode_entity: "Schaltet eine HA-Automation (input_boolean), die die Klimatisierung im Intervall automatisch neu startet und unterhalb der Akku-Schutzgrenze stoppt.",
        seat_left_entity: "Unterstützt mehrstufige select/input_select-Entitäten (z. B. off, heated1–3) sowie einfache Schalter. Tippen schaltet die Stufen durch.",
      };

      return {
        schema: [
          { name: "device_id", selector: { device: {} } },
          {
            type: "grid",
            name: "",
            schema: [
              { name: "name", selector: { text: {} } },
              { name: "subtitle", selector: { text: {} } },
              {
                name: "theme_style",
                selector: {
                  select: {
                    mode: "dropdown",
                    options: [
                      { value: "auto", label: "Dynamisch (HA & System)" },
                      { value: "system", label: "Nur System (OS Light/Dark)" },
                      { value: "dark", label: "Immer Dark (Comet)" },
                      { value: "light", label: "Immer Light (ParkVolt)" },
                    ],
                  },
                },
              },
              {
                name: "accent_color",
                selector: {
                  select: {
                    mode: "dropdown",
                    options: [
                      { value: "#34E887", label: "Emerald Mint (#34E887)" },
                      { value: "#A4FF07", label: "ParkVolt Lime (#A4FF07)" },
                      { value: "#00B4FF", label: "Electric Blue (#00B4FF)" },
                    ],
                  },
                },
              },
              {
                name: "language",
                selector: {
                  select: {
                    mode: "dropdown",
                    options: [
                      { value: "auto", label: isDe ? "Automatisch (HA-Sprache)" : "Auto (HA Language)" },
                      { value: "de", label: "Deutsch" },
                      { value: "en", label: "English" },
                      { value: "fr", label: "Français" },
                      { value: "es", label: "Español" },
                    ],
                  },
                },
              },
              {
                name: "distance_unit",
                selector: {
                  select: {
                    mode: "dropdown",
                    options: [
                      { value: "auto", label: isDe ? "Automatisch (HA-Einheit)" : "Auto (HA Unit System)" },
                      { value: "km", label: "Kilometer (km)" },
                      { value: "mi", label: "Miles (mi)" },
                    ],
                  },
                },
              },
              {
                name: "temperature_unit",
                selector: {
                  select: {
                    mode: "dropdown",
                    options: [
                      { value: "auto", label: isDe ? "Automatisch (HA-Einheit)" : "Auto (HA Unit System)" },
                      { value: "°C", label: "Celsius (°C)" },
                      { value: "°F", label: "Fahrenheit (°F)" },
                    ],
                  },
                },
              },
              { name: "currency", selector: { text: {} } },
              {
                name: "consumption_unit",
                selector: {
                  select: {
                    mode: "dropdown",
                    options: [
                      { value: "auto", label: isDe ? "Automatisch (kWh/100 km bzw. mi/kWh)" : "Auto (kWh/100 km or mi/kWh)" },
                      { value: "kwh_100km", label: "kWh / 100 km" },
                      { value: "wh_km", label: "Wh / km" },
                      { value: "mi_kwh", label: "mi / kWh" },
                      { value: "wh_mi", label: "Wh / mi" },
                    ],
                  },
                },
              },
            ],
          },
          {
            type: "expandable",
            flatten: true,
            title: "Statistik, Fahrtenbuch & Kosten",
            icon: "mdi:chart-areaspline",
            expanded: false,
            schema: [
              { name: "charges_json_url", selector: { text: {} } },
              { name: "trips_json_url", selector: { text: {} } },
              { name: "consumption_entity", selector: { entity: { domain: "sensor" } } },
              { name: "cost_per_100km_entity", selector: { entity: { domain: "sensor" } } },
              { name: "monthly_cost_entity", selector: { entity: { domain: "sensor" } } },
              {
                type: "grid",
                name: "",
                schema: [
                  { name: "avg_price_per_kwh", selector: { number: { min: 0, max: 2, step: 0.01, mode: "box" } } },
                  { name: "monthly_abo_cost", selector: { number: { min: 0, max: 200, step: 0.5, mode: "box" } } },
                ],
              },
              { name: "show_demo_fallback", selector: { boolean: {} } },
            ],
          },
          {
            type: "expandable",
            flatten: true,
            title: "Laden, Limit & Timer",
            icon: "mdi:ev-station",
            expanded: false,
            schema: [
              {
                name: "charge_tap_action",
                selector: {
                  select: {
                    mode: "dropdown",
                    options: [
                      { value: "popup", label: "Eingebautes Laden- & Historie-Sheet" },
                      { value: "navigate", label: "Externer Pfad (#laden)" },
                      { value: "more-info", label: "Home-Assistant-Details" },
                    ],
                  },
                },
              },
              { name: "charge_limit_entity", selector: { entity: { domain: ["number", "input_number", "sensor"] } } },
              { name: "charge_switch_entity", selector: { entity: { domain: ["switch", "input_boolean", "button", "script"] } } },
              { name: "charge_timer_switch", selector: { entity: { domain: ["switch", "input_boolean"] } } },
              { name: "charge_timer_time", selector: { entity: { domain: ["input_datetime", "time"] } } },
              { name: "dc_tapering_correction", selector: { boolean: {} } },
              { name: "charge_navigation_path", selector: { text: {} } },
            ],
          },
          {
            type: "expandable",
            flatten: true,
            title: "Klima & Timer",
            icon: "mdi:fan",
            expanded: false,
            schema: [
              {
                name: "climate_tap_action",
                selector: {
                  select: {
                    mode: "dropdown",
                    options: [
                      { value: "popup", label: "Eingebautes Klima-Sheet" },
                      { value: "toggle", label: "Direkt schalten (Toggle / Press)" },
                      { value: "navigate", label: "Externer Pfad (#klima)" },
                      { value: "more-info", label: "Home-Assistant-Details" },
                    ],
                  },
                },
              },
              {
                name: "climate_entity",
                selector: {
                  entity: {
                    domain: ["climate", "switch", "input_boolean", "button", "script", "sensor", "binary_sensor"],
                  },
                },
              },
              { name: "climate_temp_entity", selector: { entity: { domain: ["number", "input_number"] } } },
              { name: "climate_timer_switch", selector: { entity: { domain: ["switch", "input_boolean"] } } },
              { name: "climate_timer_time", selector: { entity: { domain: ["input_datetime", "time"] } } },
              { name: "defrost_front_entity", selector: { entity: { domain: ["switch", "input_boolean", "button", "script"] } } },
              { name: "defrost_rear_entity", selector: { entity: { domain: ["switch", "input_boolean", "button", "script"] } } },
              { name: "seat_left_entity", selector: { entity: { domain: ["select", "input_select", "switch", "input_boolean", "number", "input_number", "button", "script"] } } },
              { name: "seat_right_entity", selector: { entity: { domain: ["select", "input_select", "switch", "input_boolean", "number", "input_number", "button", "script"] } } },
              { name: "camp_mode_entity", selector: { entity: { domain: ["input_boolean", "switch"] } } },
              { name: "camp_interval_entity", selector: { entity: { domain: ["input_number", "number"] } } },
              { name: "camp_min_soc_entity", selector: { entity: { domain: ["input_number", "number"] } } },
              { name: "climate_navigation_path", selector: { text: {} } },
            ],
          },
          {
            type: "expandable",
            flatten: true,
            title: "Sensoren manuell überschreiben",
            icon: "mdi:car-cog",
            expanded: false,
            schema: [
              { name: "soc_entity", selector: { entity: { domain: "sensor" } } },
              { name: "range_entity", selector: { entity: { domain: "sensor" } } },
              { name: "charging_entity", selector: { entity: {} } },
              { name: "charging_attribute", selector: { text: {} } },
              { name: "plug_entity", selector: { entity: {} } },
              { name: "power_entity", selector: { entity: { domain: "sensor" } } },
              { name: "odometer_entity", selector: { entity: { domain: "sensor" } } },
              { name: "ignition_entity", selector: { entity: { domain: ["sensor", "binary_sensor"] } } },
              { name: "location_entity", selector: { entity: { domain: ["device_tracker", "sensor"] } } },
              { name: "refresh_entity", selector: { entity: { domain: ["button", "script"] } } },
              { name: "time_to_80_entity", selector: { entity: { domain: "sensor" } } },
              { name: "time_to_100_entity", selector: { entity: { domain: "sensor" } } },
            ],
          },
          {
            type: "expandable",
            flatten: true,
            title: "Layout, Bilder & Navigation",
            icon: "mdi:palette-outline",
            expanded: false,
            schema: [
              {
                type: "grid",
                name: "",
                schema: [
                  {
                    name: "layout",
                    selector: {
                      select: {
                        mode: "dropdown",
                        options: [
                          { value: "auto", label: "Automatisch (Hoch/Quer)" },
                          { value: "vertical", label: "Immer Hochkant" },
                          { value: "horizontal", label: "Immer Querformat" },
                        ],
                      },
                    },
                  },
                  {
                    name: "car_position",
                    selector: {
                      select: {
                        mode: "dropdown",
                        options: [
                          { value: "left", label: "Auto links (Quer)" },
                          { value: "right", label: "Auto rechts (Quer)" },
                          { value: "inline", label: "Frei im Kachel-Raster" },
                        ],
                      },
                    },
                  },
                  {
                    name: "odometer_position",
                    selector: {
                      select: {
                        mode: "dropdown",
                        options: [
                          { value: "above_car", label: "km-Pill über dem Auto" },
                          { value: "hidden", label: "Ausgeblendet" },
                        ],
                      },
                    },
                  },
                  {
                    name: "map_provider",
                    selector: {
                      select: {
                        mode: "dropdown",
                        options: [
                          { value: "auto", label: "Automatisch (Android geo: / iOS / PC)" },
                          { value: "geo", label: "Immer App-Auswahl (geo:)" },
                          { value: "google", label: "Immer Google Maps" },
                          { value: "apple", label: "Immer Apple Maps" },
                        ],
                      },
                    },
                  },
                  {
                    name: "battery_capacity_kwh",
                    selector: { number: { min: 10, max: 250, step: 0.5, mode: "box" } },
                  },
                ],
              },
              { name: "image_entity", selector: { entity: { domain: ["image", "camera"] } } },
              { name: "image_normal", selector: { text: {} } },
              { name: "image_charging", selector: { text: {} } },
              { name: "tap_navigation_path", selector: { text: {} } },
              {
                type: "grid",
                name: "",
                schema: [
                  { name: "use_kodchasan", selector: { boolean: {} } },
                  { name: "show_range", selector: { boolean: {} } },
                  { name: "show_80_mark", selector: { boolean: {} } },
                  { name: "show_actions", selector: { boolean: {} } },
                  { name: "show_location", selector: { boolean: {} } },
                  { name: "show_status_pill", selector: { boolean: {} } },
                  { name: "sub_soc_estimation", selector: { boolean: {} } },
                ],
              },
            ],
          },
        ],
        computeLabel: (schema) => (isDe ? LABELS[schema.name] : LABELS_EN[schema.name]) || LABELS[schema.name] || schema.title || schema.name,
        computeHelper: (schema) => (isDe ? HELPERS[schema.name] : undefined),
      };
    }

    getCardSize() {
      return 6;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 6, rows: 6, min_rows: 4 };
    }

    setConfig(config) {
      const prevCfg = this._config || {};
      this._config = {
        ...EvHeroCard.getStubConfig(),
        ...config,
      };
      if (!this._userPickedConsumptionUnit) {
        this._consumptionUnit = this._config.consumption_unit || "auto";
      }
      this._dcTaperingEnabled = this._config.dc_tapering_correction !== false;

      const jsonChanged =
        prevCfg.charges_json_url !== this._config.charges_json_url ||
        prevCfg.trips_json_url !== this._config.trips_json_url;
      const histChanged =
        prevCfg.device_id !== this._config.device_id ||
        prevCfg.soc_entity !== this._config.soc_entity ||
        prevCfg.odometer_entity !== this._config.odometer_entity ||
        prevCfg.power_entity !== this._config.power_entity ||
        prevCfg.location_entity !== this._config.location_entity ||
        prevCfg.ignition_entity !== this._config.ignition_entity;

      const entryChanged = prevCfg.entry_id !== this._config.entry_id || prevCfg.device_id !== this._config.device_id;
      if (entryChanged) {
        this._integrationLoadedAt = 0;
        this._integrationKey = "";
        this._integrationEntry = null;
        this._integrationEntities = {};
        this._integrationCaps = null;
        if (this._hass && typeof this._hass.callWS === "function" && !this._integrationLoading) {
          queueMicrotask(() => this._loadIntegrationData(true));
        }
      }
      if (histChanged || entryChanged || !this._discoveredKey) {
        this._discoveredKey = "";
        this._historyLoadedAt = 0;
        this._historyEntityKey = "";
      }
      if (jsonChanged || !this._jsonLoadedAt) {
        this._jsonLoadedAt = 0;
      }
      if (this._config.use_kodchasan !== false) {
        ensureKodchasanFont();
      }
      this._buildDOM();
      this._rebuildMergedData();
      if (jsonChanged || !this._jsonLoadedAt) {
        this._loadExternalJson(true);
      }
      this._updateValues();
    }

    set hass(hass) {
      this._hass = hass;
      if (!this._built) this._buildDOM();
      this._updateValues();
      const intPollMs = this._isCharging() ? 12000 : 60000;
      if (Date.now() - this._integrationLoadedAt > intPollMs && !this._integrationLoading) {
        this._loadIntegrationData(false);
      }
      if (Date.now() - this._jsonLoadedAt > 300000) {
        this._loadExternalJson(false);
      }
      const curHistKey = [
        this._eff("soc_entity"),
        this._eff("odometer_entity"),
        this._eff("power_entity"),
        this._eff("ignition_entity"),
      ].join("|");
      if (curHistKey !== "|||" && (!this._historyLoadedAt || this._historyEntityKey !== curHistKey) && !this._loadingHistory) {
        this._loadHaHistory(true);
      }
    }

    async _loadIntegrationData(force = false) {
      if (!this._hass || typeof this._hass.callWS !== "function") return;
      if (this._integrationLoading) return;
      const key = `${this._config.entry_id || ""}|${this._config.device_id || ""}`;
      if (!force && this._integrationKey === key && Date.now() - this._integrationLoadedAt < 60000) return;

      this._integrationLoading = true;
      try {
        const res = await this._hass.callWS({ type: "ev_cockpit/list_entries" });
        const entries = Array.isArray(res?.entries) ? res.entries : [];
        let matched = null;
        if (this._config.entry_id) {
          matched = entries.find((e) => String(e.entry_id) === String(this._config.entry_id)) || {
            entry_id: String(this._config.entry_id),
            vehicle_device_id: String(this._config.device_id || ""),
          };
        } else if (this._config.device_id) {
          matched =
            entries.find(
              (e) =>
                e.vehicle_device_id === this._config.device_id ||
                e.cockpit_device_id === this._config.device_id
            ) || null;
        } else if (entries.length === 1 && !this._config.soc_entity && !this._config.odometer_entity) {
          matched = entries[0];
        }

        if (!matched) {
          this._integrationEntry = null;
          this._integrationEntities = {};
          this._integrationCaps = null;
          this._integrationCharges = [];
          this._integrationTrips = [];
          this._integrationActiveCharge = null;
          this._integrationError = "";
        this._integrationLoadedAt = Date.now();
          this._integrationKey = key;
          return;
        }

        const data = await this._hass.callWS({
          type: "ev_cockpit/get_data",
          entry_id: matched.entry_id,
        });

        this._integrationEntry = data || matched;
        this._syncAbosWithBackend(this._integrationEntry);
        this._integrationEntities = {
          ...(data?.sensors || {}),
          ...(data?.helper_entities || {}),
        };
        this._integrationCaps = data?.capabilities || matched.capabilities || null;
        this._integrationCharges = (Array.isArray(data?.charges) ? data.charges : [])
          .reduce((acc, r) => {
            try {
              acc.push(this._normalizeCharge(r));
            } catch (e) {
              console.warn("[ev-hero-card] skipped malformed charge row:", e, r);
            }
            return acc;
          }, [])
          .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        this._integrationTrips = (Array.isArray(data?.trips) ? data.trips : [])
          .reduce((acc, r) => {
            try {
              acc.push(this._normalizeTrip(r));
            } catch (e) {
              console.warn("[ev-hero-card] skipped malformed trip row:", e, r);
            }
            return acc;
          }, [])
          .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        this._integrationActiveCharge = data?.active_charge || null;
        this._integrationError = "";

        this._integrationLoadedAt = Date.now();
        this._integrationKey = key;
        this._rebuildMergedData();
        if (this._selectedTrip) {
          const selId = String(this._selectedTrip.id || this._selectedTrip.ts || "");
          const refreshed = this._trips.find((x) => String(x.id || x.ts || "") === selId);
          if (refreshed) this._selectedTrip = refreshed;
        }
        this._nameRefreshActive = Boolean(data?.geo_refresh_running);
        if (!this._nameRefreshActive && this._nameRefreshPollTimer) {
          clearInterval(this._nameRefreshPollTimer);
          this._nameRefreshPollTimer = null;
        }
        this._updateValues();
        this._renderOpenSheets();
        this._resolveTripAddressesAsync();
      } catch (err) {
        this._integrationError = String(err?.message || err || "ws_error");
        console.warn("[ev-hero-card] _loadIntegrationData failed:", err);
        this._integrationLoadedAt = Date.now();
        this._integrationKey = key;
      } finally {
        this._integrationLoading = false;
      }
    }

    /* ===============================================================
       CACHING, GEOCODING (NOMINATIM) & OSRM ROUTING
       =============================================================== */
    _loadLocalCache(key) {
      try {
        return JSON.parse(localStorage.getItem(key) || "{}") || {};
      } catch {
        return {};
      }
    }

    _saveLocalCache(key, obj, maxKeys = 250) {
      try {
        const keys = Object.keys(obj);
        if (keys.length > maxKeys) {
          for (const k of keys.slice(0, keys.length - maxKeys)) delete obj[k];
        }
        localStorage.setItem(key, JSON.stringify(obj));
      } catch {}
    }

    _geoKey(lat, lon) {
      return `${Number(lat).toFixed(4)},${Number(lon).toFixed(4)}`;
    }

    _formatZoneName(state) {
      const s = String(state || "").trim();
      if (!s) return null;
      const low = s.toLowerCase();
      if (low === "home") return this._t("home");
      if (["not_home", "unknown", "unavailable", "away"].includes(low)) return null;
      return s;
    }

    _nearestLoc(locPts, targetTs, maxGapMs = 45 * 60 * 1000) {
      if (!locPts || !locPts.length) return null;
      let best = null;
      let bestDiff = Infinity;
      for (const p of locPts) {
        const diff = Math.abs(p.ts - targetTs);
        if (diff < bestDiff) {
          bestDiff = diff;
          best = p;
        }
      }
      return best && bestDiff <= maxGapMs ? best : null;
    }

    async _fetchGeoAddress(lat, lon) {
      const key = this._geoKey(lat, lon);
      if (this._geoCache[key]) return this._geoCache[key];

      const url = `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${encodeURIComponent(
        lat
      )}&lon=${encodeURIComponent(lon)}&zoom=18&addressdetails=1&accept-language=${encodeURIComponent(this._lang())}`;

      const resp = await fetch(url, { headers: { Accept: "application/json" } });
      if (!resp.ok) return null;
      const data = await resp.json();
      const a = data?.address || {};

      const city = a.city || a.town || a.village || a.municipality || a.hamlet || a.city_district || a.suburb || a.county || "";
      const street = a.road || a.pedestrian || a.residential || a.living_street || a.footway || a.path || a.square || a.amenity || a.shop || a.neighbourhood || a.suburb || data?.name || "";
      const house = a.house_number || "";
      const streetFull = street ? (house ? `${street} ${house}` : street) : city || this._t("away");

      const result = { city, streetFull };
      this._geoCache[key] = result;
      this._saveLocalCache("ev_hero_geo_cache_v1", this._geoCache, 400);
      return result;
    }

    _isPlaceholderPlaceName(val) {
      const s = String(val || "").trim();
      if (!s) return true;
      const low = s.toLowerCase();
      if (["unterwegs", "away", "unknown", "unavailable", "not_home", "en route", "en camino"].includes(low)) return true;
      return (
        low.startsWith("fahrt (") ||
        low.startsWith("langstrecke (") ||
        low.startsWith("trip (") ||
        low.startsWith("trajet (") ||
        low.startsWith("viaje (")
      );
    }

    _applyTripLocationNames(trip) {
      if (!trip) return;
      const sLoc =
        trip._startLoc ||
        (Array.isArray(trip.track) && trip.track.length >= 2
          ? { lat: trip.track[0][0], lon: trip.track[0][1], state: "" }
          : null);
      const eLoc =
        trip._endLoc ||
        (Array.isArray(trip.track) && trip.track.length >= 2
          ? { lat: trip.track[trip.track.length - 1][0], lon: trip.track[trip.track.length - 1][1], state: "" }
          : null);

      if (sLoc || eLoc) {
        const sGeo = sLoc?.lat != null && sLoc?.lon != null ? this._geoCache[this._geoKey(sLoc.lat, sLoc.lon)] : null;
        const eGeo = eLoc?.lat != null && eLoc?.lon != null ? this._geoCache[this._geoKey(eLoc.lat, eLoc.lon)] : null;

        const sCity = (sGeo?.city || "").trim();
        const eCity = (eGeo?.city || "").trim();
        const sameCity = Boolean(sCity && eCity && sCity.toLowerCase() === eCity.toLowerCase());

        const pickLabel = (geo, fallback) => {
          if (!geo) return fallback || "";
          return sameCity
            ? geo.streetFull || geo.city || fallback || ""
            : geo.city || geo.streetFull || fallback || "";
        };

        const hasExplicitFrom = Boolean(trip._hasExplicitFrom) && !this._isPlaceholderPlaceName(trip.from);
        const hasExplicitTo = Boolean(trip._hasExplicitTo) && !this._isPlaceholderPlaceName(trip.to);

        if (sLoc && (sGeo || !hasExplicitFrom)) {
          const nextFrom = pickLabel(sGeo, hasExplicitFrom ? trip.from : "");
          if (nextFrom) trip.from = nextFrom;
          else if (!hasExplicitFrom) trip.from = "";
        }
        if (eLoc && (eGeo || !hasExplicitTo)) {
          const nextTo = pickLabel(eGeo, trip.to);
          if (nextTo) trip.to = nextTo;
        }
      }

      if (Array.isArray(trip.legs)) {
        for (const lg of trip.legs) this._applyTripLocationNames(lg);
      }
    }

    async _resolveTripAddressesAsync() {
      if (this._geocodingActive) return;
      if (this._integrationEntry?.geo_refresh_running) return;

      const pending = [];
      const seen = new Set();

      const allTrips = [];
      for (const tr of [...this._integrationTrips, ...this._haTrips, ...this._jsonTrips]) {
        allTrips.push(tr);
        if (Array.isArray(tr.legs)) {
          for (const lg of tr.legs) allTrips.push(lg);
        }
      }
      for (const trip of allTrips) {
        const needsResolve = this._isPlaceholderPlaceName(trip.from) || this._isPlaceholderPlaceName(trip.to);
        if (!needsResolve) continue;
        const sLoc =
          trip._startLoc ||
          (Array.isArray(trip.track) && trip.track.length >= 2
            ? { lat: trip.track[0][0], lon: trip.track[0][1] }
            : null);
        const eLoc =
          trip._endLoc ||
          (Array.isArray(trip.track) && trip.track.length >= 2
            ? { lat: trip.track[trip.track.length - 1][0], lon: trip.track[trip.track.length - 1][1] }
            : null);

        for (const loc of [sLoc, eLoc]) {
          if (!loc || !Number.isFinite(loc.lat) || !Number.isFinite(loc.lon)) continue;
          const key = this._geoKey(loc.lat, loc.lon);
          if (!this._geoCache[key] && !seen.has(key)) {
            seen.add(key);
            pending.push({ lat: loc.lat, lon: loc.lon });
          }
        }
      }
      if (!pending.length) return;

      this._geocodingActive = true;
      try {
        for (let i = 0; i < pending.length; i++) {
          await this._fetchGeoAddress(pending[i].lat, pending[i].lon);
          for (const trip of allTrips) this._applyTripLocationNames(trip);
          this._rebuildMergedData();
          if (this._selectedTrip) {
            const selId = String(this._selectedTrip.id || this._selectedTrip.ts || "");
            const refreshed = this._trips.find((x) => String(x.id || x.ts || "") === selId);
            if (refreshed) this._selectedTrip = refreshed;
          }
          this._renderOpenSheets();
          if (i < pending.length - 1) {
            await new Promise((r) => setTimeout(r, 1100));
          }
        }
      } catch {} finally {
        this._geocodingActive = false;
      }
    }

    _haversineMeters(p1, p2) {
      if (!p1 || !p2) return 0;
      const R = 6371000;
      const toRad = (d) => (d * Math.PI) / 180;
      const dLat = toRad(p2[0] - p1[0]);
      const dLon = toRad(p2[1] - p1[1]);
      const a =
        Math.sin(dLat / 2) * Math.sin(dLat / 2) +
        Math.cos(toRad(p1[0])) * Math.cos(toRad(p2[0])) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
      return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    }

    _downsampleWaypoints(track, maxPts = 22, minStepMeters = 120) {
      if (!Array.isArray(track) || track.length <= 2) return track || [];
      const cleaned = [track[0]];
      for (let i = 1; i < track.length - 1; i++) {
        if (this._haversineMeters(cleaned[cleaned.length - 1], track[i]) >= minStepMeters) {
          cleaned.push(track[i]);
        }
      }
      const last = track[track.length - 1];
      if (this._haversineMeters(cleaned[cleaned.length - 1], last) >= 20 || cleaned.length === 1) {
        cleaned.push(last);
      } else {
        cleaned[cleaned.length - 1] = last;
      }
      if (cleaned.length <= maxPts) return cleaned;
      const sampled = [cleaned[0]];
      const innerCount = maxPts - 2;
      for (let k = 1; k <= innerCount; k++) {
        const idx = Math.round((k / (innerCount + 1)) * (cleaned.length - 1));
        const pt = cleaned[idx];
        if (pt !== sampled[sampled.length - 1]) sampled.push(pt);
      }
      sampled.push(cleaned[cleaned.length - 1]);
      return sampled;
    }

    _getOsrmCacheKey(waypoints) {
      if (!Array.isArray(waypoints) || waypoints.length < 2) return "";
      const pts = this._downsampleWaypoints(waypoints, 22, 120);
      return pts.map(([la, lo]) => `${la.toFixed(4)},${lo.toFixed(4)}`).join(";");
    }

    _classifyOsrmStep(step) {
      const distM = Number(step?.distance) || 0;
      const durS = Number(step?.duration) || 0;
      const spdKmh = durS > 0 ? (distM / 1000) / (durS / 3600) : 0;
      const ref = String(step?.ref || "").trim();
      const intersections = Array.isArray(step?.intersections) ? step.intersections : [];
      let hasMotorwayClass = false;
      for (const inter of intersections) {
        if (Array.isArray(inter?.classes) && inter.classes.includes("motorway")) {
          hasMotorwayClass = true;
          break;
        }
      }
      const isMotorwayRef = /(?:^|[\s;,/])A\s*\d+/i.test(ref);
      const isHighwayRef = /(?:^|[\s;,/])[BLK]\s*\d+/i.test(ref);

      // Hybrid EV-physics + OSM road-class classification:
      // 1. Autobahn: motorway class / A-highway (except tiny low-speed access ramps) OR >= 96 km/h Kraftfahrstraße
      if ((hasMotorwayClass && (spdKmh >= 72 || distM >= 450)) || (isMotorwayRef && spdKmh >= 65) || (spdKmh >= 96 && distM >= 400)) {
        return "m";
      }
      // 2. Überland: steady-flow 55–95 km/h (Landstraßen, Bundesstraßen, & 60–80 km/h urban Schnellstraßen)
      if (spdKmh >= 55 || (isHighwayRef && spdKmh >= 48 && distM >= 450)) {
        return "r";
      }
      // 3. Innerorts: city/residential streets, Ortsaus-/-einfahrten, roundabouts, stop-and-go (< 55 km/h)
      return "u";
    }

    _smoothCompactRoadSegs(rawSegs) {
      if (!Array.isArray(rawSegs) || !rawSegs.length) return [];
      const mergeAdj = (arr) => {
        const out = [];
        for (const [cat, km] of arr) {
          if (!Number.isFinite(km) || km <= 0.005) continue;
          if (out.length && out[out.length - 1][0] === cat) {
            out[out.length - 1][1] += km;
          } else {
            out.push([cat, km]);
          }
        }
        return out;
      };

      let segs = mergeAdj(rawSegs);
      // Remove tiny interior glitches (< 250 m) sandwiched by the same road type,
      // while preserving genuine start/end Innerorts segments down to 120 m!
      for (let pass = 0; pass < 2; pass++) {
        if (segs.length < 3) break;
        const next = [];
        for (let i = 0; i < segs.length; i++) {
          const [cat, km] = segs[i];
          if (i > 0 && i < segs.length - 1 && km < 0.25 && segs[i - 1][0] === segs[i + 1][0]) {
            if (next.length) next[next.length - 1][1] += km;
            else next.push([segs[i + 1][0], km]);
          } else {
            next.push([cat, km]);
          }
        }
        segs = mergeAdj(next);
      }
      // Absorb ultra-tiny noise (< 80 m) at edges only if another segment exists
      if (segs.length >= 2 && segs[0][1] < 0.08) {
        segs[1][1] += segs[0][1];
        segs.shift();
      }
      if (segs.length >= 2 && segs[segs.length - 1][1] < 0.08) {
        segs[segs.length - 2][1] += segs[segs.length - 1][1];
        segs.pop();
      }
      return mergeAdj(segs).map(([c, k]) => [c, Math.round(k * 1000) / 1000]);
    }

    _extractOsrmRoadSegments(route) {
      const legs = Array.isArray(route?.legs) ? route.legs : [];
      const raw = [];
      for (const leg of legs) {
        const steps = Array.isArray(leg?.steps) ? leg.steps : [];
        for (const step of steps) {
          const distM = Number(step?.distance) || 0;
          if (distM < 1) continue;
          raw.push([this._classifyOsrmStep(step), distM / 1000]);
        }
      }
      return this._smoothCompactRoadSegs(raw);
    }

    _getCachedOsrmRoadSegments(trip) {
      if (!trip) return null;
      if (Array.isArray(trip._osrmRoadSegments) && trip._osrmRoadSegments.length) {
        return trip._osrmRoadSegments;
      }
      const rawTrack = Array.isArray(trip.track) ? trip.track : [];
      if (rawTrack.length < 2) return null;
      const cacheKey = this._getOsrmCacheKey(rawTrack);
      const cached = cacheKey ? this._routeCache[cacheKey] : null;
      if (cached && !Array.isArray(cached) && Array.isArray(cached.s) && cached.s.length) {
        trip._osrmRoadSegments = cached.s;
        return cached.s;
      }
      return null;
    }

    async _fetchOsrmRoute(waypoints) {
      if (!waypoints || waypoints.length < 2) return null;
      const pts = this._downsampleWaypoints(waypoints, 22, 120);
      const cacheKey = pts.map(([la, lo]) => `${la.toFixed(4)},${lo.toFixed(4)}`).join(";");
      const cached = this._routeCache[cacheKey];
      if (cached && !Array.isArray(cached) && Array.isArray(cached.c) && cached.c.length >= 2 && Array.isArray(cached.s)) {
        return { coords: cached.c, roadSegments: cached.s };
      }

      const coordStr = pts.map(([la, lo]) => `${lo.toFixed(5)},${la.toFixed(5)}`).join(";");
      const url = `https://router.project-osrm.org/route/v1/driving/${coordStr}?overview=full&geometries=geojson&steps=true&continue_straight=true`;
      const resp = await fetch(url);
      if (!resp.ok) return null;
      const data = await resp.json();
      const route = data?.routes?.[0];
      const coords = route?.geometry?.coordinates;
      if (!Array.isArray(coords) || coords.length < 2) return null;

      const latLngs = coords.map(([lo, la]) => [Math.round(la * 1e5) / 1e5, Math.round(lo * 1e5) / 1e5]);
      const roadSegments = this._extractOsrmRoadSegments(route);
      this._routeCache[cacheKey] = { c: latLngs, s: roadSegments };
      this._saveLocalCache("ev_hero_route_cache_v2", this._routeCache, 80);
      return { coords: latLngs, roadSegments };
    }

    /* ===============================================================
       I18N, EINHEITEN (km/mi, °C/°F) & WÄHRUNG
       =============================================================== */
    _lang() {
      return resolveLangCode(this._config, this._hass, this._integrationEntry);
    }

    _t(key, vars = null) {
      return tr(this._lang(), key, vars);
    }

    _currency() {
      const code =
        (this._config.currency || "").trim() ||
        this._hass?.config?.currency ||
        this._integrationEntry?.system_units?.currency ||
        "EUR";
      return getCurrencyMeta(code);
    }

    _locale() {
      return resolveLocale(this._lang(), this._hass, this._currency().code);
    }

    _daysShort() {
      return getLocalizedDaysShort(this._lang());
    }

    _months(short = false) {
      return getLocalizedMonths(this._lang(), short);
    }

    _isImperialDist() {
      const cfg = String(this._config.distance_unit || "auto").trim().toLowerCase();
      if (cfg === "mi" || cfg === "miles" || cfg === "imperial") return true;
      if (cfg === "km" || cfg === "metric") return false;
      const haLen = String(this._hass?.config?.unit_system?.length || "").trim().toLowerCase();
      if (haLen === "mi" || haLen === "mile" || haLen === "miles") return true;
      if (haLen === "km") return false;
      return this._integrationEntry?.system_units?.distance_unit === "mi";
    }

    _distUnit() {
      return this._isImperialDist() ? "mi" : "km";
    }

    _speedUnit() {
      return this._isImperialDist() ? "mph" : "km/h";
    }

    _convDist(km) {
      if (!Number.isFinite(km)) return NaN;
      return this._isImperialDist() ? km / KM_PER_MILE : km;
    }

    _fmtDist(km, digits = 1) {
      return `${fmtNum(this._convDist(km), digits)} ${this._distUnit()}`;
    }

    _isFahrenheit() {
      const cfg = String(this._config.temperature_unit || "auto").trim().toUpperCase();
      if (cfg === "°F" || cfg === "F") return true;
      if (cfg === "°C" || cfg === "C") return false;
      const haTemp = String(this._hass?.config?.unit_system?.temperature || "").trim().toUpperCase();
      if (haTemp.endsWith("F")) return true;
      if (haTemp.endsWith("C")) return false;
      return String(this._integrationEntry?.system_units?.temperature_unit || "").endsWith("F");
    }

    _tempUnit() {
      return this._isFahrenheit() ? "°F" : "°C";
    }

    _fmtTemp(val) {
      if (!Number.isFinite(val)) return `– ${this._tempUnit()}`;
      return `${fmtNum(val, this._isFahrenheit() ? 0 : 1)} ${this._tempUnit()}`;
    }

    _fmtMoney(val, digits = 2) {
      if (!Number.isFinite(val)) return "–";
      const cur = this._currency();
      const numStr = fmtNum(val, digits);
      return cur.after ? `${numStr} ${cur.sym}` : `${cur.sym}${numStr}`;
    }

    _fmtSubUnitPrice(pricePerKwh, digits = 1) {
      if (!Number.isFinite(pricePerKwh)) return "–";
      const cur = this._currency();
      const subVal = cur.code === "JPY" ? pricePerKwh : pricePerKwh * 100;
      return `${fmtNum(subVal, digits)} ${cur.sub}`;
    }

    _effectiveConsumptionUnit() {
      const raw = this._consumptionUnit;
      if (raw && raw !== "auto") return raw;
      return this._isImperialDist() ? "mi_kwh" : "kwh_100km";
    }

    _isHigherBetterConsumption() {
      return this._effectiveConsumptionUnit() === "mi_kwh";
    }

    _consumptionDigits() {
      const u = this._effectiveConsumptionUnit();
      if (u === "wh_km" || u === "wh_mi") return 0;
      if (u === "mi_kwh") return 2;
      return 1;
    }

    _convConsumption(kwhPer100) {
      if (!Number.isFinite(kwhPer100) || kwhPer100 <= 0) return NaN;
      const u = this._effectiveConsumptionUnit();
      if (u === "wh_km") return kwhPer100 * 10;
      if (u === "wh_mi") return kwhPer100 * 10 * KM_PER_MILE;
      if (u === "mi_kwh") return (100 / kwhPer100) / KM_PER_MILE;
      return kwhPer100;
    }

    _computeTripRoadTimeline(trip, totalKmOverride = null) {
      const empty = { segments: [], urban: 0, rural: 0, motorway: 0, totalKm: 0, source: "none", note: "" };
      if (!trip) return empty;
      const km = Math.max(0, Number(totalKmOverride ?? trip.km) || 0);
      if (km <= 0) return empty;

      const codeToKey = { u: "urban", r: "rural", m: "motorway" };
      const buildResult = (rawList, source, note = "") => {
        const merged = [];
        for (const item of rawList) {
          const cat = codeToKey[item.cat] || item.cat;
          const dKm = Number(item.dKm) || 0;
          if (!cat || dKm <= 0.001) continue;
          if (merged.length && merged[merged.length - 1].cat === cat) {
            merged[merged.length - 1].dKm += dKm;
          } else {
            merged.push({ cat, dKm });
          }
        }
        const sumD = merged.reduce((s, x) => s + x.dKm, 0);
        if (sumD <= 0.001) return { ...empty, totalKm: km, note };
        const scale = km / sumD;
        const segs = merged.map((x) => ({ cat: x.cat, dKm: x.dKm * scale }));

        let uRaw = 0;
        let rRaw = 0;
        let mRaw = 0;
        for (const s of segs) {
          if (s.cat === "urban") uRaw += s.dKm;
          else if (s.cat === "rural") rRaw += s.dKm;
          else if (s.cat === "motorway") mRaw += s.dKm;
        }
        let u = Math.round(uRaw * 10) / 10;
        let r = Math.round(rRaw * 10) / 10;
        let m = Math.round(mRaw * 10) / 10;
        // Keep rounded category sum aligned with rounded trip km
        const targetRounded = Math.round(km * 10) / 10;
        const diff = Math.round((targetRounded - (u + r + m)) * 10) / 10;
        if (Math.abs(diff) >= 0.1 && Math.abs(diff) <= 0.3) {
          if (r >= u && r >= m && r + diff >= 0) r = Math.round((r + diff) * 10) / 10;
          else if (u >= m && u + diff >= 0) u = Math.round((u + diff) * 10) / 10;
          else if (m + diff >= 0) m = Math.round((m + diff) * 10) / 10;
        }
        return { segments: segs, urban: u, rural: r, motorway: m, totalKm: km, source, note };
      };

      // 1. Best precision: Street-level OSRM steps (cached or fetched with the map route)
      const osrmSegs = this._getCachedOsrmRoadSegments(trip);
      if (osrmSegs && osrmSegs.length) {
        return buildResult(
          osrmSegs.map(([c, d]) => ({ cat: c, dKm: d })),
          "osrm",
          ""
        );
      }

      const track = Array.isArray(trip.track) ? trip.track : [];
      if (km < 5) {
        if (track.length >= 2) {
          const [lat1, lon1] = track[0];
          const [lat2, lon2] = track[track.length - 1];
          const dEndKm = this._haversineMeters([lat1, lon1], [lat2, lon2]) / 1000;
          if (dEndKm <= 3.5) {
            return buildResult([{ cat: "urban", dKm: km }], "short", this._t("road_short_urban_note"));
          }
        } else {
          return buildResult([{ cat: "urban", dKm: km }], "short", this._t("road_short_urban_note"));
        }
      }

      // 2. Recorded speed profile intervals along the trip (scaled cleanly to 0 -> km)
      const prof = Array.isArray(trip.profile) ? trip.profile : [];
      const profSegs = [];
      if (prof.length >= 2) {
        let prevM = 0;
        for (const pr of prof) {
          const mk = Number(pr.kmMark);
          const spd = Number(pr.speedKmh);
          if (!Number.isFinite(mk) || mk <= prevM + 0.05) continue;
          const dKm = mk - prevM;
          const effSpd = Number.isFinite(spd) && spd > 0 ? spd : 45;
          const cat = effSpd >= 98 ? "motorway" : effSpd >= 55 ? "rural" : "urban";
          profSegs.push({ cat, dKm });
          prevM = mk;
        }
      }
      if (profSegs.length >= 2) {
        return buildResult(profSegs, "profile", "");
      }

      // 3. Stored backend breakdown (with realistic start/end urban layout when mixed)
      if (trip.roadClassBreakdown && typeof trip.roadClassBreakdown === "object") {
        const u = Math.max(0, Number(trip.roadClassBreakdown.urban) || 0);
        const r = Math.max(0, Number(trip.roadClassBreakdown.rural) || 0);
        const m = Math.max(0, Number(trip.roadClassBreakdown.motorway) || 0);
        const tot = u + r + m;
        if (tot > 0.05) {
          const segs = [];
          if (u > 0.05 && (r > 0.05 || m > 0.05)) {
            segs.push({ cat: "urban", dKm: u * 0.5 });
            if (r > 0.05 && m > 0.05) {
              segs.push({ cat: "rural", dKm: r * 0.5 });
              segs.push({ cat: "motorway", dKm: m });
              segs.push({ cat: "rural", dKm: r * 0.5 });
            } else {
              if (r > 0.05) segs.push({ cat: "rural", dKm: r });
              if (m > 0.05) segs.push({ cat: "motorway", dKm: m });
            }
            segs.push({ cat: "urban", dKm: u * 0.5 });
          } else {
            if (u > 0.05) segs.push({ cat: "urban", dKm: u });
            if (r > 0.05) segs.push({ cat: "rural", dKm: r });
            if (m > 0.05) segs.push({ cat: "motorway", dKm: m });
          }
          const note = km < 5 && r < 0.05 && m < 0.05 ? this._t("road_short_urban_note") : "";
          return buildResult(segs, "stored", note);
        }
      }

      // 4. Fallback from average trip speed (with realistic urban start/end approach for >= 8 km trips)
      const avgSpd =
        Number.isFinite(trip.avgSpeedKmh) && trip.avgSpeedKmh > 0
          ? trip.avgSpeedKmh
          : trip.duration > 0
          ? km / (trip.duration / 60)
          : 50;
      const note = track.length < 2 && km >= 5 ? this._t("road_no_track_note") : "";
      if (km >= 8 && avgSpd >= 55) {
        const urbanEnds = Math.min(3.2, Math.max(1.2, km * 0.10));
        const rem = Math.max(0, km - urbanEnds);
        if (avgSpd >= 90) {
          const mShare = Math.min(0.78, Math.max(0.35, (avgSpd - 68) / 55));
          const mPart = rem * mShare;
          const rPart = rem - mPart;
          return buildResult(
            [
              { cat: "urban", dKm: urbanEnds * 0.5 },
              { cat: "rural", dKm: rPart * 0.5 },
              { cat: "motorway", dKm: mPart },
              { cat: "rural", dKm: rPart * 0.5 },
              { cat: "urban", dKm: urbanEnds * 0.5 },
            ],
            "estimate",
            note
          );
        }
        return buildResult(
          [
            { cat: "urban", dKm: urbanEnds * 0.5 },
            { cat: "rural", dKm: rem },
            { cat: "urban", dKm: urbanEnds * 0.5 },
          ],
          "estimate",
          note
        );
      }
      const cat = avgSpd >= 98 ? "motorway" : avgSpd >= 55 ? "rural" : "urban";
      return buildResult([{ cat, dKm: km }], "estimate", note);
    }

    _computeTripRoadBreakdown(trip) {
      const tl = this._computeTripRoadTimeline(trip);
      return {
        urban: tl.urban,
        rural: tl.rural,
        motorway: tl.motorway,
        note: tl.note,
      };
    }
    _computePeriodRoadStats(trips, fallbackConsKwh100 = 18.0) {
      const buckets = {
        urban: { km: 0, kwh: 0 },
        rural: { km: 0, kwh: 0 },
        motorway: { km: 0, kwh: 0 },
      };

      const spdFactor = (spd) => {
        const v = Math.max(15, Math.min(160, spd || 50));
        if (v < 45) return 0.96;
        if (v < 90) return 0.92;
        return 1.18;
      };

      for (const t of trips || []) {
        const km = Math.max(0, Number(t.km) || 0);
        if (km <= 0) continue;
        const bd = this._computeTripRoadBreakdown(t);
        const bSum = bd.urban + bd.rural + bd.motorway;
        const uKm = bSum > 0.05 ? bd.urban * (km / bSum) : km;
        const rKm = bSum > 0.05 ? bd.rural * (km / bSum) : 0;
        const mKm = bSum > 0.05 ? bd.motorway * (km / bSum) : 0;

        buckets.urban.km += uKm;
        buckets.rural.km += rKm;
        buckets.motorway.km += mKm;

        const baseCons =
          Number(t.consumption) > 6 && Number(t.consumption) < 55
            ? Number(t.consumption)
            : Number(t.kwh) > 0
            ? (Number(t.kwh) / km) * 100
            : fallbackConsKwh100;

        // Weight category consumption realistically around the trip's actual consumption
        const wU = 0.96;
        const wR = 0.92;
        const wM = 1.20;
        const denom = uKm * wU + rKm * wR + mKm * wM;
        const unitCons = denom > 0.01 ? (baseCons * km) / denom : baseCons;

        buckets.urban.kwh += (uKm * unitCons * wU) / 100;
        buckets.rural.kwh += (rKm * unitCons * wR) / 100;
        buckets.motorway.kwh += (mKm * unitCons * wM) / 100;
      }

      const totKm = buckets.urban.km + buckets.rural.km + buckets.motorway.km;
      const buildItem = (key, label) => {
        const b = buckets[key];
        const sharePct = totKm > 0.05 ? Math.round((b.km / totKm) * 1000) / 10 : 0;
        const consKwh100 = b.km >= 0.2 && b.kwh > 0 ? b.kwh / (b.km / 100) : null;
        return {
          key,
          label,
          km: Math.round(b.km * 10) / 10,
          sharePct,
          consKwh100,
        };
      };

      return {
        totKm,
        items: [
          buildItem("urban", this._t("road_urban")),
          buildItem("rural", this._t("road_rural")),
          buildItem("motorway", this._t("road_motorway")),
        ],
      };
    }

    _parseConsumptionToKwh100(displayVal, unitOverride = null) {
      const v = parseFloat(String(displayVal ?? "").replace(",", "."));
      if (!Number.isFinite(v) || v <= 0) return NaN;
      const u = unitOverride || this._effectiveConsumptionUnit();
      if (u === "wh_km") return v / 10;
      if (u === "wh_mi") return (v / 10) / KM_PER_MILE;
      if (u === "mi_kwh") return 100 / (v * KM_PER_MILE);
      return v;
    }

    _parseDistToKm(displayVal) {
      const v = parseFloat(String(displayVal ?? "").replace(",", "."));
      if (!Number.isFinite(v) || v <= 0) return NaN;
      return this._isImperialDist() ? v * KM_PER_MILE : v;
    }

    _getConsumptionBaselineInfo() {
      const be = this._integrationEntry?.consumption_baseline;
      let bKm = Number(be?.km) || 0;
      let bCons = Number(be?.kwh_100) || 0;
      let refKm = Number(be?.ref_km) || 0;
      let refKwh = Number(be?.ref_kwh) || 0;

      if (!(bKm > 0 && bCons > 0) && this._localConsBaseline) {
        const lKm = Number(this._localConsBaseline.km) || 0;
        const lCons = Number(this._localConsBaseline.kwh_100) || 0;
        if (lKm > 0 && lCons > 0 && !this._integrationEntry) {
          bKm = lKm;
          bCons = lCons;
          refKm = Number(this._localConsBaseline.ref_km) || 0;
          refKwh = Number(this._localConsBaseline.ref_kwh) || 0;
        }
      }

      const tripsWithE = (this._trips || []).filter((t) => t.kwh > 0 && t.km > 0);
      const curKm = tripsWithE.reduce((s, t) => s + t.km, 0);
      const curKwh = tripsWithE.reduce((s, t) => s + t.kwh, 0);
      const active = bKm > 0 && bCons >= 6 && bCons <= 55;
      const deltaKm = active ? Math.max(0, curKm - refKm) : 0;
      const deltaKwh = active ? Math.max(0, curKwh - refKwh) : 0;
      const baseKwh = active ? (bKm * bCons) / 100 : 0;
      const combinedKm = active ? bKm + deltaKm : curKm;
      const combinedKwh = active ? baseKwh + deltaKwh : curKwh;
      const combinedCons =
        active && combinedKm > 0 && combinedKwh > 0 ? (combinedKwh / combinedKm) * 100 : null;

      return {
        active,
        km: bKm,
        kwh_100: bCons,
        ref_km: refKm,
        ref_kwh: refKwh,
        deltaKm,
        deltaKwh,
        combinedKm,
        combinedKwh,
        combinedCons,
      };
    }

    async _saveConsumptionBaseline(rawDist, rawCons, isReset = false) {
      let cleanKm = 0;
      let cleanCons = 0;
      if (!isReset) {
        const kmVal = this._parseDistToKm(rawDist);
        const consVal = this._parseConsumptionToKwh100(rawCons);
        if (!Number.isFinite(kmVal) || kmVal <= 0 || !Number.isFinite(consVal) || consVal < 6 || consVal > 55) {
          return false;
        }
        cleanKm = Math.round(kmVal * 100) / 100;
        cleanCons = Math.round(consVal * 1000) / 1000;
      }

      const tripsWithE = (this._trips || []).filter((t) => t.kwh > 0 && t.km > 0);
      const curKm = Math.round(tripsWithE.reduce((s, t) => s + t.km, 0) * 1000) / 1000;
      const curKwh = Math.round(tripsWithE.reduce((s, t) => s + t.kwh, 0) * 1000) / 1000;

      const localObj = isReset
        ? { km: 0, kwh_100: 0, ref_km: 0, ref_kwh: 0 }
        : { km: cleanKm, kwh_100: cleanCons, ref_km: curKm, ref_kwh: curKwh };
      this._localConsBaseline = localObj;
      this._saveLocalCache("ev_hero_cons_base_v1", localObj, 20);

      if (this._integrationEntry) {
        this._integrationEntry.consumption_baseline = { ...localObj, updated_at: isReset ? "" : new Date().toISOString() };
      }

      if (this._hass && typeof this._hass.callWS === "function") {
        try {
          const res = await this._hass.callWS({
            type: "ev_cockpit/set_consumption_baseline",
            entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
            km: cleanKm,
            kwh_per_100km: cleanCons,
          });
          if (this._integrationEntry && res?.consumption_baseline) {
            this._integrationEntry.consumption_baseline = res.consumption_baseline;
          }
        } catch {}
      }
      this._updateValues();
      this._renderOpenSheets();
      return true;
    }

    _fmtConsumptionVal(kwhPer100) {
      const v = this._convConsumption(kwhPer100);
      return fmtNum(v, this._consumptionDigits());
    }

    _consumptionUnitLabel() {
      const u = this._effectiveConsumptionUnit();
      if (u === "wh_km") return "Wh/km";
      if (u === "wh_mi") return "Wh/mi";
      if (u === "mi_kwh") return "mi/kWh";
      return "kWh/100 km";
    }

    _getOdoKm() {
      const eid = this._eff("odometer_entity");
      const val = this._getNumber(eid, null);
      if (val === null) return null;
      const unit = String(this._getStateObj(eid)?.attributes?.unit_of_measurement || "").trim().toLowerCase();
      if (unit === "mi" || unit === "mile" || unit === "miles") return val * KM_PER_MILE;
      return val;
    }

    _getRangeDisplay() {
      const eid = this._eff("range_entity");
      const val = this._getNumber(eid, null);
      if (val === null) return { value: null, unit: this._distUnit() };
      const rawUnit = String(this._getStateObj(eid)?.attributes?.unit_of_measurement || "").trim().toLowerCase();
      const srcImp = rawUnit === "mi" || rawUnit === "mile" || rawUnit === "miles";
      const dstImp = this._isImperialDist();
      let dispVal = val;
      if (srcImp && !dstImp) dispVal = val * KM_PER_MILE;
      else if (!srcImp && dstImp) dispVal = val / KM_PER_MILE;
      return { value: dispVal, unit: this._distUnit() };
    }

    /* ===============================================================
       GERÄTE-AUTO-ERKENNUNG
       =============================================================== */
    _refreshDiscovery() {
      const deviceId = this._config.device_id;
      if (!deviceId || !this._hass?.entities) {
        this._discovered = {};
        this._discoveredKey = "";
        return;
      }

      const entityEntries = Object.values(this._hass.entities);
      const cacheKey = `${deviceId}:${entityEntries.length}`;
      if (this._discoveredKey === cacheKey) return;
      this._discoveredKey = cacheKey;

      const items = entityEntries
        .filter((e) => e.device_id === deviceId && !e.disabled_by && !e.hidden_by)
        .map((e) => {
          const st = this._hass.states?.[e.entity_id];
          if (!st) return null;
          const domain = e.entity_id.split(".")[0];
          const text = `${e.entity_id} ${st.attributes?.friendly_name || ""}`.toLowerCase();
          return {
            id: e.entity_id,
            domain,
            text,
            dc: String(st.attributes?.device_class || "").toLowerCase(),
            unit: String(st.attributes?.unit_of_measurement || "").toLowerCase(),
            attrs: st.attributes || {},
          };
        })
        .filter(Boolean);

      const pick = (candidates, scorer) => {
        let bestId = "";
        let bestScore = 0;
        for (const item of candidates) {
          const s = scorer(item);
          if (s > bestScore) {
            bestScore = s;
            bestId = item.id;
          }
        }
        return bestId;
      };

      const sensors = items.filter((i) => i.domain === "sensor");
      const sensorsAndBin = items.filter((i) => i.domain === "sensor" || i.domain === "binary_sensor");
      const discovered = {};

      discovered.soc_entity = pick(sensors, (i) => {
        if (/(12v|aux|key|fob|limit|target|soh|health|temp|volt|pressure|tire|reifen)/.test(i.text)) return 0;
        let s = 0;
        if (i.dc === "battery") s += 5;
        if (i.unit === "%") s += 3;
        if (/(^|[_\s])(soc|elvsoc|hv_battery|battery_level|state_of_charge|akkustand|ladezustand)/.test(i.text)) s += 8;
        else if (/(soc|battery|akku)/.test(i.text)) s += 4;
        return s;
      });

      discovered.range_entity = pick(sensors, (i) => {
        if (/(odometer|mileage|total|trip|fuel|gas|petrol|diesel|oil|service|adblue)/.test(i.text)) return 0;
        let s = 0;
        if (i.dc === "distance") s += 3;
        if (i.unit === "km" || i.unit === "mi") s += 3;
        if (/(elverange|electric_range|ev_range|battery_range|reichweite)/.test(i.text)) s += 8;
        else if (/(range|autonomy)/.test(i.text)) s += 5;
        return s;
      });

      discovered.odometer_entity = pick(sensors, (i) => {
        if (/(range|trip|service|next|oil|remaining|rest)/.test(i.text)) return 0;
        let s = 0;
        if (i.dc === "distance") s += 3;
        if (i.unit === "km" || i.unit === "mi") s += 3;
        if (/(odometer|kilometerstand|km_stand|mileage)/.test(i.text)) s += 9;
        return s;
      });

      discovered.ignition_entity = pick(sensorsAndBin, (i) => {
        if (/(remote|button|switch|key_fob|battery|12v)/.test(i.text) && !/(ignition|zuendung|zündung)/.test(i.text)) return 0;
        let s = 0;
        if (/(ignition_?status|ignition_?state|ignition|zuendung|zündung)/.test(i.text)) s += 10;
        if (i.domain === "binary_sensor" && /(driving|moving|engine|motor)/.test(i.text)) s += 6;
        return s;
      });

      discovered.charging_entity = pick(sensorsAndBin, (i) => {
        if (/(power|rate|limit|time|duration|dauer|plug|cable|port|flap|door|cost|energy|kwh|volt|amp|current|temp|schedule|timer)/.test(i.text)) return 0;
        let s = 0;
        if (i.attrs.chargingStatus !== undefined) s += 10;
        if (i.dc === "battery_charging") s += 8;
        if (/(elvehcharging|charging_status|charging_state|charge_state|ladestatus)/.test(i.text)) s += 8;
        else if (/(charging|laden)/.test(i.text)) s += 3;
        return s;
      });

      discovered.plug_entity = pick(sensorsAndBin, (i) => {
        if (/(power|limit|lock|door|flap|time|temp)/.test(i.text)) return 0;
        let s = 0;
        if (i.dc === "plug") s += 8;
        if (/(elvehplug|plug_status|plug_state|charger_connected|cable_connected|stecker|ladekabel)/.test(i.text)) s += 9;
        else if (/(plug|cable)/.test(i.text)) s += 4;
        return s;
      });

      discovered.power_entity = pick(sensors, (i) => {
        if (/(max|limit|energy|kwh|total|consumption|verbrauch|12v)/.test(i.text)) return 0;
        let s = 0;
        if (i.dc === "power") s += 5;
        if (i.unit === "kw" || i.unit === "w") s += 4;
        if (/(charge_power|charging_power|charger_power|ladeleistung)/.test(i.text)) s += 9;
        else if (/(power|leistung)/.test(i.text) && (i.unit === "kw" || i.unit === "w")) s += 4;
        return s;
      });

      discovered.location_entity = pick(items, (i) => (i.domain === "device_tracker" ? 10 : 0));

      discovered.refresh_entity = pick(items, (i) => {
        if (i.domain !== "button") return 0;
        if (/(refresh|update|poll|sync|aktualisier)/.test(i.text)) return 10;
        return 0;
      });

      discovered.climate_entity = pick(items, (i) => {
        if (/(timer|schedule|temp|seat|sitz|wheel|lenkrad|defrost|window|fenster)/.test(i.text)) return 0;
        if (i.domain === "climate") return 12;
        if (["switch", "button"].includes(i.domain)) {
          if (/_ignition$/.test(i.id) || /(remote[\s_]?start|fernstart)/.test(i.text)) return 9;
          if (/(climate|hvac|precondition|klima|standklima|ac_)/.test(i.text)) return 7;
        }
        return 0;
      });

      discovered.charge_pause_entity = pick(items, (i) => {
        if (!["switch", "button"].includes(i.domain)) return 0;
        if (/(evpause|charge_?pause|pause_?charg|stop_?charg|lade.*pause|lade.*stop)/.test(i.text)) return 9;
        return 0;
      });

      discovered.defrost_front_entity = pick(items, (i) => {
        if (!["switch", "button", "input_boolean"].includes(i.domain)) return 0;
        if (/(rear|heck|back|timer)/.test(i.text)) return 0;
        if (/(rccdefrostfront|defrost_?front|front_?defrost|frontscheibe|windshield)/.test(i.text)) return 10;
        return 0;
      });

      discovered.defrost_rear_entity = pick(items, (i) => {
        if (!["switch", "button", "input_boolean"].includes(i.domain)) return 0;
        if (/(front|windshield|timer)/.test(i.text)) return 0;
        if (/(rccdefrostrear|defrost_?rear|rear_?defrost|heckscheibe|rear_?window)/.test(i.text)) return 10;
        return 0;
      });

      discovered.seat_left_entity = pick(items, (i) => {
        if (!["select", "switch", "number", "input_select", "input_boolean", "button"].includes(i.domain)) return 0;
        if (/(rear|hinten|back|timer|right|rechts|passenger|beifahrer)/.test(i.text)) return 0;
        let s = 0;
        if (/(rccseatfrontleft|seat_?front_?left|front_?left_?seat|seat_?left|left_?seat|driver_?seat|fahrersitz|sitz.*links)/.test(i.text)) s += 10;
        if (i.domain === "select" || i.domain === "switch") s += 2;
        return s;
      });

      discovered.seat_right_entity = pick(items, (i) => {
        if (!["select", "switch", "number", "input_select", "input_boolean", "button"].includes(i.domain)) return 0;
        if (/(rear|hinten|back|timer|left|links|driver|fahrer)/.test(i.text)) return 0;
        let s = 0;
        if (/(rccseatfrontright|seat_?front_?right|front_?right_?seat|seat_?right|right_?seat|passenger_?seat|beifahrersitz|sitz.*rechts)/.test(i.text)) s += 10;
        if (i.domain === "select" || i.domain === "switch") s += 2;
        return s;
      });

      discovered.charge_limit_entity = pick(items, (i) => {
        if (!["number", "sensor"].includes(i.domain)) return 0;
        if (/(current|amp|volt|power|kw|temp|seat|sitz|defrost)/.test(i.text)) return 0;
        if (!/(charge_?limit|charging_?limit|target_?soc|ladelimit|max_?soc|soc_?limit)/.test(i.text)) return 0;
        return i.domain === "number" ? 13 : 9;
      });

      discovered.charge_switch_entity = pick(items, (i) => {
        if (!["switch", "button"].includes(i.domain)) return 0;
        if (/(limit|door|flap|port|lock|schedule|timer|cable|plug)/.test(i.text)) return 0;
        if (/(charging|charge|laden)/.test(i.text)) return i.domain === "switch" ? 8 : 5;
        return 0;
      });

      discovered.image_entity = pick(items, (i) => {
        if (i.domain === "image") return 10;
        if (i.domain === "camera") return 6;
        return 0;
      });

      this._discovered = discovered;
    }

    _eff(key) {
      if (this._config[key]) return this._config[key];
      if (this._integrationEntry) {
        return this._integrationEntities?.[key] || "";
      }
      return this._discovered?.[key] || "";
    }

    _getCapacityKwh() {
      const iVal = Number(this._integrationEntry?.settings?.battery_capacity_kwh);
      if (Number.isFinite(iVal) && iVal > 0 && (this._config.battery_capacity_kwh == null || this._config.battery_capacity_kwh === 77)) {
        return iVal;
      }
      return Number(this._config.battery_capacity_kwh) || (Number.isFinite(iVal) && iVal > 0 ? iVal : 77);
    }

    _getFallbackPricePerKwh() {
      const iVal = Number(this._integrationEntry?.settings?.avg_price_per_kwh);
      if (Number.isFinite(iVal) && iVal > 0 && (this._config.avg_price_per_kwh == null || this._config.avg_price_per_kwh === 0.49)) {
        return iVal;
      }
      return Number(this._config.avg_price_per_kwh) || (Number.isFinite(iVal) && iVal > 0 ? iVal : 0.49);
    }

    _parseIsoDateParts(iso) {
      if (!iso || typeof iso !== "string") return null;
      const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})$/);
      if (!m) return null;
      return { y: Number(m[1]), m: Number(m[2]), d: Number(m[3]) };
    }

    _daysInMonth(y, m) {
      return new Date(Date.UTC(y, m, 0)).getUTCDate();
    }

    _formatIsoParts(y, m, d) {
      return `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
    }

    _addMonthsIso(iso, monthsToAdd) {
      const p = this._parseIsoDateParts(iso);
      if (!p) return "";
      const totalM = p.y * 12 + (p.m - 1) + monthsToAdd;
      const ny = Math.floor(totalM / 12);
      const nm = ((totalM % 12) + 12) % 12 + 1;
      const nd = Math.min(p.d, this._daysInMonth(ny, nm));
      return this._formatIsoParts(ny, nm, nd);
    }

    _addDaysIso(iso, daysToAdd) {
      const p = this._parseIsoDateParts(iso);
      if (!p) return "";
      const dt = new Date(Date.UTC(p.y, p.m - 1, p.d + daysToAdd));
      return this._formatIsoParts(dt.getUTCFullYear(), dt.getUTCMonth() + 1, dt.getUTCDate());
    }

    _normalizeAbo(a, idx = 0) {
      const todayIso = toIsoDate(new Date());
      const rawAmt = Number(a?.amount ?? a?.monthly ?? 0);
      const amount = Number.isFinite(rawAmt) && rawAmt >= 0 ? Math.round(rawAmt * 100) / 100 : 0;
      const billingType = a?.billingType === "once" ? "once" : "recurring";

      let startDate = "";
      if (typeof a?.startDate === "string" && /^\d{4}-\d{2}-\d{2}$/.test(a.startDate)) {
        startDate = a.startDate;
      } else if (typeof a?.startMonth === "string" && /^\d{4}-\d{2}$/.test(a.startMonth)) {
        startDate = `${a.startMonth}-01`;
      } else {
        startDate = todayIso;
      }

      let endDate = null;
      if (billingType === "once") {
        endDate = this._addDaysIso(this._addMonthsIso(startDate, 1), -1);
      } else if (typeof a?.endDate === "string" && /^\d{4}-\d{2}-\d{2}$/.test(a.endDate)) {
        endDate = a.endDate < startDate ? startDate : a.endDate;
      } else if (typeof a?.endMonth === "string" && /^\d{4}-\d{2}$/.test(a.endMonth)) {
        const [ey, em] = a.endMonth.split("-").map(Number);
        const lastDay = this._daysInMonth(ey, em);
        const migratedEnd = this._formatIsoParts(ey, em, lastDay);
        endDate = migratedEnd < startDate ? startDate : migratedEnd;
      }

      return {
        id: String(a?.id || `abo_${idx}`),
        name: String(a?.name || (billingType === "once" ? "Einmal-Abo" : "Lade-Abo")).trim() || "Lade-Abo",
        amount,
        monthly: amount, // Abwärtskompatibilität
        billingType,
        startDate,
        endDate,
        assignedChargeId: billingType === "once" && a?.assignedChargeId ? String(a.assignedChargeId) : "",
      };
    }

    _abosStorageKey() {
      const eid = this._integrationEntry?.entry_id || this._config.entry_id || "";
      return eid ? `ev_hero_abos_v1_${eid}` : "ev_hero_abos_v1";
    }

    _readLocalAbos(key) {
      try {
        const raw = localStorage.getItem(key);
        if (raw === null) return null;
        const parsed = JSON.parse(raw);
        if (!Array.isArray(parsed)) return null;
        return parsed
          .filter((a) => a && Number.isFinite(Number(a.amount ?? a.monthly)) && Number(a.amount ?? a.monthly) >= 0)
          .map((a, idx) => this._normalizeAbo(a, idx));
      } catch {
        return null;
      }
    }

    _syncAbosWithBackend(entry) {
      const intAbos = entry?.settings?.abos;
      if (!Array.isArray(intAbos)) {
        this._abos = null;
        return;
      }
      const key = this._abosStorageKey();
      if (intAbos.length > 0) {
        // Backend .storage is authoritative when present
        this._abos = intAbos.map((a, idx) => this._normalizeAbo(a, idx));
        try {
          localStorage.setItem(key, JSON.stringify(this._abos));
        } catch {}
        return;
      }
      // Backend has no abos yet: migrate legacy browser-only abos once so updates never drop them
      const localEntry = this._readLocalAbos(key);
      const localLegacy = key !== "ev_hero_abos_v1" ? this._readLocalAbos("ev_hero_abos_v1") : null;
      const toMigrate = (localEntry && localEntry.length) ? localEntry : (localLegacy && localLegacy.length ? localLegacy : null);
      if (toMigrate && toMigrate.length && !this._abosMigratedToBackend) {
        this._abosMigratedToBackend = true;
        this._abos = toMigrate;
        this._persistAbos();
        return;
      }
      this._abos = [];
      try {
        localStorage.setItem(key, "[]");
      } catch {}
    }

    _ensureAbosLoaded() {
      if (Array.isArray(this._abos)) return this._abos;
      const intAbos = this._integrationEntry?.settings?.abos;
      if (Array.isArray(intAbos)) {
        if (intAbos.length) {
          this._abos = intAbos.map((a, idx) => this._normalizeAbo(a, idx));
          return this._abos;
        }
        const localScoped = this._readLocalAbos(this._abosStorageKey()) || this._readLocalAbos("ev_hero_abos_v1");
        if (localScoped && localScoped.length) {
          this._abos = localScoped;
          return this._abos;
        }
        this._abos = [];
        return this._abos;
      }
      const localFallback = this._readLocalAbos(this._abosStorageKey()) || this._readLocalAbos("ev_hero_abos_v1");
      if (localFallback !== null) {
        this._abos = localFallback;
        return this._abos;
      }
      const cfgVal = Number(this._config.monthly_abo_cost) || 0;
      const intVal = Number(this._integrationEntry?.settings?.monthly_abo_cost) || 0;
      const initVal = cfgVal > 0 ? cfgVal : intVal;
      this._abos =
        initVal > 0
          ? [this._normalizeAbo({ id: "abo_default", name: "Lade-Abo", amount: initVal, billingType: "recurring" }, 0)]
          : [];
      return this._abos;
    }

    _persistAbos() {
      const cleanList = Array.isArray(this._abos) ? this._abos : [];
      try {
        localStorage.setItem(this._abosStorageKey(), JSON.stringify(cleanList));
      } catch {}
      if (this._integrationEntry?.settings) {
        this._integrationEntry.settings.abos = cleanList.map((a) => ({ ...a }));
      }
      if (this._hass && typeof this._hass.callWS === "function") {
        this._hass
          .callWS({
            type: "ev_cockpit/save_abos",
            entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
            abos: cleanList,
            monthly_abo_cost: this._getActiveMonthlyAbo(),
            total_abo_cost: this._getTotalAccruedAboCost(),
          })
          .then((res) => {
            if (res && Array.isArray(res.trips) && this._integrationEntry) {
              this._integrationTrips = res.trips.map((r) => this._normalizeTrip(r)).sort((a, b) => (b.ts || 0) - (a.ts || 0));
              this._rebuildMergedData();
              this._updateValues();
              this._renderOpenSheets();
            }
          })
          .catch((err) => {
            console.warn("[ev-hero-card] save_abos failed:", err);
          });
      }
    }

    _getAboBillingInfo(abo, todayIso = toIsoDate(new Date())) {
      if (!abo || !abo.startDate) {
        return {
          cycles: 0, total: 0, periodStart: "", periodEnd: "", nextRenewal: null,
          isFuture: false, isRunning: false, isCanceled: false, isExpired: false, cycleStarts: [],
        };
      }

      if (abo.billingType === "once") {
        const periodEnd = this._addDaysIso(this._addMonthsIso(abo.startDate, 1), -1);
        const isFuture = abo.startDate > todayIso;
        const cycles = isFuture ? 0 : 1;
        return {
          cycles,
          total: isFuture ? 0 : Math.round(abo.amount * 100) / 100,
          periodStart: abo.startDate,
          periodEnd,
          nextRenewal: null,
          isFuture,
          isRunning: !isFuture && todayIso <= periodEnd,
          isCanceled: false,
          isExpired: todayIso > periodEnd,
          cycleStarts: isFuture ? [] : [abo.startDate],
        };
      }

      const isFuture = abo.startDate > todayIso;
      const isCanceled = Boolean(abo.endDate);
      if (isFuture) {
        const firstEnd = this._addDaysIso(this._addMonthsIso(abo.startDate, 1), -1);
        return {
          cycles: 0,
          total: 0,
          periodStart: abo.startDate,
          periodEnd: abo.endDate && abo.endDate > firstEnd ? abo.endDate : firstEnd,
          nextRenewal: isCanceled ? null : abo.startDate,
          isFuture: true,
          isRunning: false,
          isCanceled,
          isExpired: false,
          cycleStarts: [],
        };
      }

      const cycleStarts = [];
      for (let k = 0; k < 600; k++) {
        const cStart = this._addMonthsIso(abo.startDate, k);
        if (cStart > todayIso) break;
        if (abo.endDate && k > 0 && cStart >= abo.endDate) break;
        cycleStarts.push(cStart);
      }

      const cycles = cycleStarts.length;
      const nextStart = this._addMonthsIso(abo.startDate, cycles);
      const paidUntil = this._addDaysIso(nextStart, -1);
      const isExpired = isCanceled && todayIso > paidUntil;
      const isRunning = !isCanceled || todayIso <= paidUntil;

      return {
        cycles,
        total: Math.round(cycles * abo.amount * 100) / 100,
        periodStart: abo.startDate,
        periodEnd: paidUntil,
        nextRenewal: isCanceled ? null : nextStart,
        isFuture: false,
        isRunning,
        isCanceled,
        isExpired,
        cycleStarts,
      };
    }

    _getAboCostInMonth(abo, ym) {
      if (!abo || !ym) return 0;
      const info = this._getAboBillingInfo(abo);
      let count = 0;
      for (const cs of info.cycleStarts) {
        if (cs.startsWith(ym)) count++;
      }
      return Math.round(count * abo.amount * 100) / 100;
    }

    _getActiveMonthlyAbo(todayIso = toIsoDate(new Date())) {
      const list = this._ensureAbosLoaded();
      const sum = list.reduce((s, a) => {
        if (a.billingType !== "recurring") return s;
        const info = this._getAboBillingInfo(a, todayIso);
        if (info.isCanceled || info.isFuture) return s;
        return s + (Number(a.amount) || 0);
      }, 0);
      return Math.round(sum * 100) / 100;
    }

    _getTotalAccruedAboCost(todayIso = toIsoDate(new Date())) {
      const list = this._ensureAbosLoaded();
      const sum = list.reduce((s, a) => s + this._getAboBillingInfo(a, todayIso).total, 0);
      return Math.round(sum * 100) / 100;
    }

    _getMonthlyAbo(ym = toIsoDate(new Date()).slice(0, 7)) {
      const list = this._ensureAbosLoaded();
      const sum = list.reduce((s, a) => s + this._getAboCostInMonth(a, ym), 0);
      return Math.round(sum * 100) / 100;
    }

    _addAbo(name, amountRaw, billingType = "recurring", startDate = "", endDate = "", assignedChargeId = "") {
      const val = parseFloat(String(amountRaw).replace(",", "."));
      if (!Number.isFinite(val) || val <= 0) return false;
      const todayIso = toIsoDate(new Date());
      const list = this._ensureAbosLoaded();
      const norm = this._normalizeAbo(
        {
          id: `abo_${Date.now()}_${Math.floor(Math.random() * 1000)}`,
          name: String(name || "").trim() || (billingType === "once" ? "Einmal-Abo" : "Lade-Abo"),
          amount: val,
          billingType: billingType === "once" ? "once" : "recurring",
          startDate: startDate || todayIso,
          endDate: billingType === "once" ? null : endDate || null,
          assignedChargeId: billingType === "once" ? String(assignedChargeId || "").trim() : "",
        },
        list.length
      );
      list.unshift(norm);
      this._aboDeleteConfirmId = "";
      this._persistAbos();
      this._updateValues();
      this._renderOpenSheets();
      return true;
    }

    _cancelAbo(id) {
      const list = this._ensureAbosLoaded();
      const item = list.find((a) => a.id === id);
      if (!item || item.billingType === "once") return;
      const todayIso = toIsoDate(new Date());
      const info = this._getAboBillingInfo(item, todayIso);
      // Kündigung beendet das Abo zum Ablauf des aktuell bezahlten 1-Monats-Zeitraums
      item.endDate = info.periodEnd || todayIso;
      this._aboDeleteConfirmId = "";
      this._persistAbos();
      this._updateValues();
      this._renderOpenSheets();
    }

    _reactivateAbo(id) {
      const list = this._ensureAbosLoaded();
      const item = list.find((a) => a.id === id);
      if (!item || item.billingType === "once") return;
      item.endDate = null;
      this._aboDeleteConfirmId = "";
      this._persistAbos();
      this._updateValues();
      this._renderOpenSheets();
    }

    _removeAbo(id) {
      const list = this._ensureAbosLoaded();
      this._abos = list.filter((a) => a.id !== id);
      this._aboDeleteConfirmId = "";
      this._persistAbos();
      this._updateValues();
      this._renderOpenSheets();
    }

    _updateAboFormPreview() {
      const root = this.shadowRoot;
      if (!root) return;
      const startInp = root.getElementById("st-abo-start-input");
      const endInp = root.getElementById("st-abo-end-input");
      const priceInp = root.getElementById("st-abo-price-input");
      const onceEndVal = root.getElementById("st-abo-once-end-val");
      const previewEl = root.getElementById("st-abo-preview");
      if (!startInp || !previewEl) return;

      const todayIso = toIsoDate(new Date());
      const startDate = startInp.value || todayIso;
      const isOnce = this._aboFormType === "once";
      const amt = parseFloat(String(priceInp?.value || "").replace(",", "."));
      const hasAmt = Number.isFinite(amt) && amt > 0;
      const oneMonthEnd = this._addDaysIso(this._addMonthsIso(startDate, 1), -1);

      if (onceEndVal) onceEndVal.textContent = formatDeDate(oneMonthEnd);

      if (isOnce) {
        const amtPart = hasAmt ? ` · ${this._fmtMoney(amt, 2)}` : "";
        previewEl.textContent = this._t("sub_prev_once", { s: formatDeDate(startDate), e: formatDeDate(oneMonthEnd), amt: amtPart });
        previewEl.classList.remove("hidden");
        return;
      }

      const endDate = endInp?.value || "";
      if (endDate && endDate < startDate) {
        previewEl.textContent = this._t("sub_prev_err");
        previewEl.classList.remove("hidden");
        return;
      }

      const simAbo = this._normalizeAbo({
        billingType: "recurring",
        startDate,
        endDate: endDate || null,
        amount: hasAmt ? amt : 0,
      });
      const evalRef = endDate && endDate > todayIso ? endDate : todayIso;
      const info = this._getAboBillingInfo(simAbo, evalRef);
      const monLbl = `${info.cycles} ${info.cycles === 1 ? this._t("month_one") : this._t("month_many")}`;

      if (startDate > todayIso && !endDate) {
        previewEl.textContent = this._t("sub_prev_future", { s: formatDeDate(startDate), e: formatDeDate(oneMonthEnd) });
      } else if (endDate) {
        const amtPart = hasAmt ? ` × ${this._fmtMoney(amt, 2)} = ${this._fmtMoney(info.cycles * amt, 2)}` : "";
        previewEl.textContent = this._t("sub_prev_ended", { s: formatDeDate(info.periodStart), e: formatDeDate(info.periodEnd), m: monLbl, amt: amtPart });
      } else {
        const amtPart = hasAmt ? this._t("sub_prev_so_far", { v: this._fmtMoney(info.cycles * amt, 2) }) : "";
        previewEl.textContent = this._t("sub_prev_running", { s: formatDeDate(startDate), m: monLbl, e: formatDeDate(info.periodEnd), amt: amtPart });
      }
      previewEl.classList.remove("hidden");
    }

    _chargeCostKey(c) {
      return `${c?.date || ""}|${c?.time || ""}|${Number(c?.kwh || 0).toFixed(1)}|${c?.type || ""}`;
    }

    _saveChargeCost(charge, rawVal) {
      if (!charge) return false;
      const val = parseFloat(String(rawVal).replace(",", "."));
      if (!Number.isFinite(val) || val < 0) return false;
      const rounded = Math.round(val * 100) / 100;
      charge.cost = rounded;
      charge.costManual = true;
      const key = this._chargeCostKey(charge);
      this._chargeCostOverrides[key] = rounded;
      this._saveLocalCache("ev_hero_charge_costs_v1", this._chargeCostOverrides, 500);
      if (this._hass && typeof this._hass.callWS === "function") {
        this._hass
          .callWS({
            type: "ev_cockpit/update_charge_cost",
            entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
            charge_id: String(charge.id || charge.ts || ""),
            charge_key: key,
            date: charge.date,
            time: charge.time,
            kwh: charge.kwh,
            cost: rounded,
          })
          .then((res) => {
            if (res?.updated) {
              delete this._chargeCostOverrides[key];
              this._saveLocalCache("ev_hero_charge_costs_v1", this._chargeCostOverrides, 500);
            }
          })
          .catch((err) => {
            console.warn("[ev-hero-card] update_charge_cost failed:", err);
          });
      }
      this._updateValues();
      this._renderOpenSheets();
      return true;
    }

    _snapLimit(val) {
      const n = Number(val);
      if (!Number.isFinite(n)) return 80;
      return Math.min(100, Math.max(20, Math.round(n / 5) * 5));
    }

    _paintLimitSlider(slider, val) {
      if (!slider) return;
      const min = Number(slider.min) || 20;
      const max = Number(slider.max) || 100;
      const pct = Math.max(0, Math.min(100, ((val - min) / Math.max(1, max - min)) * 100));
      slider.style.background = `linear-gradient(to right, var(--ev-accent) 0%, var(--ev-accent) ${pct}%, var(--ev-track-light) ${pct}%, var(--ev-track-light) 100%)`;
    }

    _getTileCapabilities(hasLocObj = true) {
      const c = this._config;
      if (this._integrationCaps) {
        const ic = this._integrationCaps;
        return {
          hero: true,
          battery: Boolean(ic.battery || c.soc_entity),
          consumption: Boolean(ic.consumption || c.consumption_entity || c.cost_per_100km_entity || (c.odometer_entity && c.soc_entity)),
          trips: Boolean(ic.trips || c.odometer_entity || c.trips_json_url || this._integrationTrips.length > 0),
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
            c.charge_limit_entity ||
            c.charges_json_url
          ),
          location: Boolean((ic.location || c.location_entity) && hasLocObj),
        };
      }

      // Standalone-Modus (ohne EV-Cockpit-Integration): erst filtern, sobald ein Gerät/Sensor konfiguriert wurde
      const hasAnyConfigured = Boolean(
        c.device_id ||
        c.soc_entity ||
        c.odometer_entity ||
        c.climate_entity ||
        c.charging_entity ||
        c.location_entity
      );
      if (!hasAnyConfigured) {
        return { hero: true, battery: true, consumption: true, trips: true, climate: true, charge: true, location: hasLocObj };
      }

      const socId = this._eff("soc_entity");
      const odoId = this._eff("odometer_entity");
      const climId = this._eff("climate_entity");
      const hasClim = Boolean(
        climId ||
        this._eff("climate_temp_entity") ||
        this._eff("defrost_front_entity") ||
        this._eff("defrost_rear_entity") ||
        this._eff("seat_left_entity") ||
        this._eff("seat_right_entity") ||
        this._eff("camp_mode_entity") ||
        this._config.climate_extra_entity
      );
      const hasChg = Boolean(
        this._eff("charging_entity") ||
        this._eff("power_entity") ||
        this._eff("plug_entity") ||
        this._eff("charge_switch_entity") ||
        this._eff("charge_limit_entity") ||
        c.charges_json_url ||
        socId
      );

      return {
        hero: true,
        battery: Boolean(socId),
        consumption: Boolean((odoId && socId) || c.consumption_entity || c.cost_per_100km_entity),
        trips: Boolean(odoId || c.trips_json_url),
        climate: hasClim,
        charge: hasChg,
        location: Boolean(this._eff("location_entity") && hasLocObj),
      };
    }

    /* ===============================================================
       EXTERNE JSONS & 10-TAGE HA-HISTORIE
       =============================================================== */
    _normalizeCharge(row) {
      const rawDate = row.date || row.datum || row.start || row.start_time || row.timestamp || row.zeit || "";
      let date = "";
      let time = row.time || row.uhrzeit || "";
      let ts = 0;
      if (typeof rawDate === "string") {
        const dm = rawDate.match(/(\d{4}-\d{2}-\d{2})/);
        if (dm) date = dm[1];
        else {
          const de = rawDate.match(/(\d{2})\.(\d{2})\.(\d{4})/);
          if (de) date = `${de[3]}-${de[2]}-${de[1]}`;
        }
        const tm = rawDate.match(/(\d{2}:\d{2})/);
        if (!time && tm) time = tm[1];
        if (rawDate.includes("T") || rawDate.includes(":")) {
          ts = Date.parse(rawDate) || 0;
        }
      }
      if (!ts && date) ts = Date.parse(`${date}T${time || "12:00"}:00`) || 0;

      const kwh = parseFloat(row.kwh ?? row.energy ?? row.geladen ?? row.loaded_kwh ?? row.menge ?? row.energie ?? 0) || 0;
      const fallbackPrice = this._getFallbackPricePerKwh();
      const rawCost = parseFloat(row.cost ?? row.kosten ?? row.preis ?? row.eur ?? row.total_cost);
      const cost = Number.isFinite(rawCost) ? rawCost : kwh * fallbackPrice;
      const duration = parseFloat(row.duration ?? row.dauer ?? row.minutes ?? row.dauer_min ?? 0) || 0;

      const socStartRaw = parseFloat(row.soc_start ?? row.start_soc ?? row.socStart);
      const socEndRaw = parseFloat(row.soc_end ?? row.end_soc ?? row.socEnd);
      const socStart = Number.isFinite(socStartRaw) ? Math.round(socStartRaw) : null;
      const socEnd = Number.isFinite(socEndRaw) ? Math.round(socEndRaw) : null;

      const rawCurve = row.curve || row.ladekurve || row.points || row.power_curve || row.data_points;
      let curve = [];
      let curveEstimated = false;
      if (Array.isArray(rawCurve)) {
        for (const p of rawCurve) {
          const s = parseFloat(p?.soc ?? p?.percent ?? p?.x);
          const k = parseFloat(p?.kw ?? p?.power ?? p?.y);
          if (Number.isFinite(s) && Number.isFinite(k)) {
            curve.push({ soc: Math.round(s), kw: Math.round(k * 10) / 10 });
          }
        }
        curve.sort((a, b) => a.soc - b.soc);
      }

      let avgKw = parseFloat(row.avg_kw ?? row.avgKw ?? row.durchschnitt_kw ?? row.schnitt_kw);
      if (!Number.isFinite(avgKw) && kwh > 0 && duration > 0) avgKw = kwh / (duration / 60);
      let peakKw = parseFloat(row.peak_kw ?? row.peakKw ?? row.max_kw ?? row.maxKw ?? row.spitze_kw ?? row.leistung);
      if (!Number.isFinite(peakKw) && curve.length) peakKw = Math.max(...curve.map((p) => p.kw));
      if (!Number.isFinite(avgKw) && curve.length) avgKw = curve.reduce((s, p) => s + p.kw, 0) / curve.length;

      const rawType = String(row.type || row.art || row.typ || row.mode || row.ac_dc || "").toUpperCase();
      const type = rawType.includes("DC") || rawType.includes("FAST") || rawType.includes("HPC") || (peakKw || avgKw || 0) >= 24 ? "DC" : "AC";

      if (!Number.isFinite(avgKw)) avgKw = type === "DC" ? 75 : 10.8;
      if (!Number.isFinite(peakKw)) peakKw = type === "DC" ? avgKw * 1.35 : Math.max(avgKw, 11.0);
      peakKw = Math.max(peakKw, avgKw);

      if (curve.length < 2) {
        curve = buildSyntheticCurve(socStart, socEnd, avgKw, peakKw, type);
        curveEstimated = true;
      }

      const location = row.location || row.ort || row.cpo || row.anbieter || row.station || row.tarif || "Ladestation";
      const avgTariffRaw = parseFloat(row.avgTariff ?? row.avg_tariff);
      const rawId = row.id ?? (ts > 0 ? String(ts) : "");
      return {
        id: String(rawId || ""),
        date: date || toIsoDate(new Date()),
        time: time || "",
        ts,
        kwh: Math.round(kwh * 10) / 10,
        cost: Math.round(cost * 100) / 100,
        costManual: Boolean(row.costManual),
        type,
        location: String(location),
        duration: Math.round(duration),
        socStart,
        socEnd,
        peakKw: Math.round(peakKw * 10) / 10,
        avgKw: Math.round(avgKw * 10) / 10,
        curve,
        curveEstimated,
        isHome: Boolean(row.isHome),
        tariffSource: String(row.tariffSource || ""),
        energySource: String(row.energySource || ""),
        avgTariff: Number.isFinite(avgTariffRaw) ? avgTariffRaw : null,
      };
    }

    _normalizeTrip(row) {
      const rawDate = row.date || row.datum || row.start || row.start_time || row.timestamp || row.zeit || "";
      let date = "";
      let time = row.time || row.uhrzeit || "";
      let ts = 0;
      if (typeof rawDate === "string") {
        const dm = rawDate.match(/(\d{4}-\d{2}-\d{2})/);
        if (dm) date = dm[1];
        else {
          const de = rawDate.match(/(\d{2})\.(\d{2})\.(\d{4})/);
          if (de) date = `${de[3]}-${de[2]}-${de[1]}`;
        }
        const tm = rawDate.match(/(\d{2}:\d{2})/);
        if (!time && tm) time = tm[1];
        if (rawDate.includes("T") || rawDate.includes(":")) {
          ts = Date.parse(rawDate) || 0;
        }
      }
      if (!ts && date) ts = Date.parse(`${date}T${time || "12:00"}:00`) || 0;

      const km = parseFloat(row.km ?? row.distance ?? row.strecke ?? row.distanz ?? 0) || 0;
      let kwh = parseFloat(row.kwh ?? row.energy ?? row.verbrauch_kwh ?? row.energie);
      let consumption = parseFloat(row.consumption ?? row.verbrauch ?? row.kwh_100km ?? row.avg_consumption);
      if (!Number.isFinite(consumption) && Number.isFinite(kwh) && km > 0) consumption = (kwh / km) * 100;
      if (!Number.isFinite(kwh) && Number.isFinite(consumption) && km > 0) kwh = (consumption * km) / 100;
      const duration = parseFloat(row.duration ?? row.dauer ?? row.minutes ?? row.dauer_min ?? 0) || 0;

      const rawFrom = row.from ?? row.start_ort ?? row.start_location ?? "";
      const rawTo = row.to ?? row.ziel ?? row.end_ort ?? row.location ?? row.ort ?? "";
      const from = String(rawFrom || "");
      const to = String(rawTo || `Fahrt (${fmtNum(km, 1)} km)`);

      let track = [];
      if (Array.isArray(row.track) || Array.isArray(row.route) || Array.isArray(row.gps)) {
        const rawT = row.track || row.route || row.gps;
        for (const pt of rawT) {
          if (Array.isArray(pt) && pt.length >= 2) {
            const la = parseFloat(pt[0]);
            const lo = parseFloat(pt[1]);
            if (Number.isFinite(la) && Number.isFinite(lo)) track.push([la, lo]);
          } else if (pt && typeof pt === "object") {
            const la = parseFloat(pt.lat ?? pt.latitude);
            const lo = parseFloat(pt.lon ?? pt.lng ?? pt.longitude);
            if (Number.isFinite(la) && Number.isFinite(lo)) track.push([la, lo]);
          }
        }
      } else if (row.start_lat != null && row.start_lon != null && row.end_lat != null && row.end_lon != null) {
        track = [
          [parseFloat(row.start_lat), parseFloat(row.start_lon)],
          [parseFloat(row.end_lat), parseFloat(row.end_lon)],
        ];
      }

      const socStartRaw = parseFloat(row.socStart ?? row.soc_start ?? row.start_soc);
      const socEndRaw = parseFloat(row.socEnd ?? row.soc_end ?? row.end_soc);
      const socStart = Number.isFinite(socStartRaw) ? Math.round(socStartRaw * 10) / 10 : null;
      const socEnd = Number.isFinite(socEndRaw) ? Math.round(socEndRaw * 10) / 10 : null;

      let profile = [];
      const rawProf = row.profile || row.verbrauchsverlauf || row.segments;
      if (Array.isArray(rawProf)) {
        for (const sp of rawProf) {
          const consVal = parseFloat(sp?.consKwh100 ?? sp?.consumption ?? sp?.cons ?? sp?.value);
          if (!Number.isFinite(consVal)) continue;
          profile.push({
            label: String(sp.label || ""),
            detail: String(sp.detail || ""),
            kmMark: parseFloat(sp.kmMark ?? sp.km ?? 0) || 0,
            socSub: parseFloat(sp.socSub ?? sp.soc ?? 0) || 0,
            speedKmh: parseFloat(sp.speedKmh ?? sp.speed ?? 0) || 0,
            consKwh100: Math.round(consVal * 10) / 10,
          });
        }
      }

      const rawId = row.id ?? (ts > 0 ? String(ts) : "");
      const driveDurRaw = parseFloat(row.driveDuration ?? row.drive_duration);
      const chargeDurRaw = parseFloat(row.chargeDuration ?? row.charge_duration);
      const pauseDurRaw = parseFloat(row.pauseDuration ?? row.pause_duration);
      const totalDurRaw = parseFloat(row.totalDuration ?? row.total_duration);
      const driveDuration = Number.isFinite(driveDurRaw) && driveDurRaw > 0 ? Math.round(driveDurRaw) : Math.round(duration);
      const chargeDuration = Number.isFinite(chargeDurRaw) && chargeDurRaw >= 0 ? Math.round(chargeDurRaw) : 0;
      const pauseDuration = Number.isFinite(pauseDurRaw) && pauseDurRaw >= 0 ? Math.round(pauseDurRaw) : 0;
      const totalDuration = Number.isFinite(totalDurRaw) && totalDurRaw > 0
        ? Math.round(totalDurRaw)
        : Math.max(driveDuration + chargeDuration + pauseDuration, Math.round(duration));
      const legs = Array.isArray(row.legs) ? row.legs.map((lg) => this._normalizeTrip(lg)) : [];
      const stops = Array.isArray(row.stops) ? row.stops.map((st) => ({ ...st })) : [];

      const trip = {
        id: String(rawId || ""),
        date: date || toIsoDate(new Date()),
        time: time || "",
        ts,
        km: Math.round(km * 10) / 10,
        kwh: Number.isFinite(kwh) ? Math.round(kwh * 100) / 100 : 0,
        consumption: Number.isFinite(consumption) ? Math.round(consumption * 10) / 10 : 0,
        duration: driveDuration,
        driveDuration,
        chargeDuration,
        pauseDuration,
        totalDuration,
        mergedTrip: Boolean(row.mergedTrip || legs.length >= 2),
        autoMerged: Boolean(row.autoMerged),
        legs,
        stops,
        tags: Array.isArray(row.tags) ? row.tags.map((x) => String(x || "").trim()).filter(Boolean) : [],
        autoTags: Array.isArray(row.autoTags) ? row.autoTags.map((x) => String(x || "").trim()).filter(Boolean) : [],
        excludedTags: Array.isArray(row.excludedTags) ? row.excludedTags.map((x) => String(x || "").trim()).filter(Boolean) : [],
        effectiveTags: Array.isArray(row.effectiveTags)
          ? row.effectiveTags.map((x) => String(x || "").trim()).filter(Boolean)
          : Array.isArray(row.tags)
          ? row.tags.map((x) => String(x || "").trim()).filter(Boolean)
          : [],
        extraCosts: Array.isArray(row.extraCosts)
          ? row.extraCosts
              .filter((x) => x && typeof x === "object")
              .map((x, idx) => ({
                id: String(x.id || `ec_${idx}`),
                label: String(x.label || "Zusatzkosten").trim(),
                amount: Math.max(0, Math.round((parseFloat(x.amount) || 0) * 100) / 100),
              }))
          : [],
        extraCostsTotal: Number.isFinite(parseFloat(row.extraCostsTotal))
          ? Math.round(parseFloat(row.extraCostsTotal) * 100) / 100
          : 0,
        batteryPricePerKwh: Number.isFinite(parseFloat(row.batteryPricePerKwh))
          ? parseFloat(row.batteryPricePerKwh)
          : null,
        energyCost: Number.isFinite(parseFloat(row.energyCost))
          ? Math.round(parseFloat(row.energyCost) * 100) / 100
          : null,
        aboCostShare: Number.isFinite(parseFloat(row.aboCostShare))
          ? Math.round(parseFloat(row.aboCostShare) * 100) / 100
          : 0,
        tripCost: Number.isFinite(parseFloat(row.tripCost))
          ? Math.round(parseFloat(row.tripCost) * 100) / 100
          : null,
        avgSpeedKmh: Number.isFinite(parseFloat(row.avgSpeedKmh ?? row.avg_speed_kmh))
          ? Math.round(parseFloat(row.avgSpeedKmh ?? row.avg_speed_kmh) * 10) / 10
          : duration > 0 && km > 0
          ? Math.round((km / (duration / 60)) * 10) / 10
          : null,
        socStart,
        socEnd,
        profile,
        from,
        to,
        track,
        subSocApplied: Boolean(row.subSocApplied || (profile.length >= 2 && socStart != null && socEnd != null && (Math.abs(socStart - Math.round(socStart)) > 0.01 || Math.abs(socEnd - Math.round(socEnd)) > 0.01))),
        dataVersion: String(row.dataVersion || ""),
        _hasExplicitFrom: !this._isPlaceholderPlaceName(rawFrom),
        _hasExplicitTo: !this._isPlaceholderPlaceName(rawTo),
      };

      this._applyTripLocationNames(trip);
      return trip;
    }

    async _fetchJsonArray(url) {
      const sep = url.includes("?") ? "&" : "?";
      const resp = await fetch(`${url}${sep}_t=${Date.now()}`, { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const json = await resp.json();
      if (Array.isArray(json)) return json;
      for (const k of ["charges", "sessions", "trips", "fahrten", "data", "items", "entries"]) {
        if (Array.isArray(json?.[k])) return json[k];
      }
      return [];
    }

    async _loadExternalJson(force = false) {
      if (!force && Date.now() - this._jsonLoadedAt < 60000) return;
      this._jsonLoadedAt = Date.now();

      if (this._config.charges_json_url) {
        try {
          const rows = await this._fetchJsonArray(this._config.charges_json_url);
          this._jsonCharges = rows
            .map((r) => this._normalizeCharge(r))
            .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        } catch {
          this._jsonCharges = [];
        }
      } else {
        this._jsonCharges = [];
      }

      if (this._config.trips_json_url) {
        try {
          const rows = await this._fetchJsonArray(this._config.trips_json_url);
          this._jsonTrips = rows
            .map((r) => this._normalizeTrip(r))
            .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        } catch {
          this._jsonTrips = [];
        }
      } else {
        this._jsonTrips = [];
      }

      this._rebuildMergedData();
      this._updateValues();
      this._renderOpenSheets();
      this._resolveTripAddressesAsync();
    }

    _rebuildMergedData() {
      const demo = buildDemoData();
      const useDemo = this._config.show_demo_fallback !== false;

      // 1. Ladevorgänge: EV-Cockpit-Integration (Store) > JSON-Langzeitdaten > HA-Historie
      const baseCharges = this._integrationCharges.length
        ? this._integrationCharges
        : this._jsonCharges;
      const baseChargesSource = this._integrationCharges.length ? "integration" : "json";

      if (baseCharges.length) {
        const mergedCharges = [...baseCharges];
        for (const hc of this._haCharges) {
          const isDup = mergedCharges.some((jc) => Math.abs((jc.ts || 0) - (hc.ts || 0)) <= 120 * 60000);
          if (!isDup) mergedCharges.push(hc);
        }
        mergedCharges.sort((a, b) => (b.ts || 0) - (a.ts || 0));
        this._charges = mergedCharges;
        this._chargesSource = baseChargesSource;
      } else if (false) {
        const mergedCharges = [...this._jsonCharges];
        for (const hc of this._haCharges) {
          const isDup = mergedCharges.some((jc) => Math.abs((jc.ts || 0) - (hc.ts || 0)) <= 120 * 60000);
          if (!isDup) mergedCharges.push(hc);
        }
        mergedCharges.sort((a, b) => (b.ts || 0) - (a.ts || 0));
        this._charges = mergedCharges;
        this._chargesSource = "json";
      } else if (this._haCharges.length) {
        this._charges = this._haCharges;
        this._chargesSource = "ha_history";
      } else if (useDemo) {
        this._charges = demo.charges;
        this._chargesSource = "demo";
      } else {
        this._charges = [];
        this._chargesSource = "empty";
      }
      this._charges.forEach((c, idx) => {
        c._idx = idx;
        const ck = this._chargeCostKey(c);
        if (this._chargesSource !== "integration" || !c.costManual) {
          if (Object.prototype.hasOwnProperty.call(this._chargeCostOverrides, ck)) {
            c.cost = this._chargeCostOverrides[ck];
            c.costManual = true;
          }
        }
      });

      // 2. Fahrten: EV-Cockpit-Integration (Store) > JSON-Langzeitdaten > HA-Historie
      const baseTrips = this._integrationTrips.length ? this._integrationTrips : this._jsonTrips;
      const baseTripsSource = this._integrationTrips.length ? "integration" : "json";

      if (baseTrips.length) {
        const hasHaSeries = this._haOdoPts.length >= 2 && this._haSocPts.length >= 2;
        const cap = Number(this._config.battery_capacity_kwh) || 77;
        const knownConsVals = [...baseTrips, ...this._haTrips]
          .filter((t) => t.consumption >= 8 && t.consumption <= 45 && t.km >= 5)
          .map((t) => t.consumption);
        const learnedCons = knownConsVals.length
          ? knownConsVals.reduce((a, b) => a + b, 0) / knownConsVals.length
          : 17.5;

        const usedHaTripIdx = new Set();
        const mergedTrips = baseTrips.map((jt) => {
          const copy = { ...jt };
          // Wenn diese gespeicherte Fahrt im 10-Tage-HA-Fenster liegt -> exakt die zeitlich nächste, passende HA-Fahrt zuordnen
          if (hasHaSeries && copy.ts > 0 && this._config.sub_soc_estimation !== false) {
            const haMinTs = this._haOdoPts[0].ts - 3600000;
            const haMaxTs = this._haOdoPts[this._haOdoPts.length - 1].ts + 3600000;
            if (copy.ts >= haMinTs && copy.ts <= haMaxTs) {
              const durMs = Math.max(2, copy.duration || Math.round(copy.km * 1.2)) * 60000;
              const jStart = copy.ts;
              const jEnd = jStart + durMs;
              const kmTol = Math.max(1.5, copy.km * 0.25);

              let bestIdx = -1;
              let bestScore = Infinity;
              for (let hi = 0; hi < this._haTrips.length; hi++) {
                if (usedHaTripIdx.has(hi)) continue;
                const ht = this._haTrips[hi];
                const hStart = ht.ts || 0;
                const hEnd = hStart + Math.max(2, ht.duration || Math.round(ht.km * 1.2)) * 60000;
                const kmDiff = Math.abs((ht.km || 0) - copy.km);
                if (kmDiff > kmTol) continue;

                const startDiff = Math.abs(hStart - jStart);
                const endDiff = Math.abs(hEnd - jStart); // Fallback falls JSON Endzeit statt Startzeit speichert
                const overlapMs = Math.max(0, Math.min(hEnd, jEnd) - Math.max(hStart, jStart));
                const minDurMs = Math.max(60000, Math.min(hEnd - hStart, durMs));
                const hasTimeMatch =
                  startDiff <= 12 * 60000 ||
                  overlapMs >= minDurMs * 0.4 ||
                  (baseTripsSource === "json" && endDiff <= 10 * 60000);
                if (!hasTimeMatch) continue;

                // Plausibilitätscheck gegen SoC (verhindert Zuordnung der Hin-/Rückfahrt)
                if (Number.isFinite(copy.socStart) && Number.isFinite(ht.socStart)) {
                  if (Math.abs(ht.socStart - copy.socStart) > 2.0) continue;
                }
                if (Number.isFinite(copy.socEnd) && Number.isFinite(ht.socEnd)) {
                  if (Math.abs(ht.socEnd - copy.socEnd) > 2.0) continue;
                }

                const timeMetric = Math.min(startDiff, baseTripsSource === "json" ? endDiff : startDiff);
                const score = timeMetric + kmDiff * 45000;
                if (score < bestScore) {
                  bestScore = score;
                  bestIdx = hi;
                }
              }

              const isLegacyIntTrip =
                !copy.subSocApplied &&
                (!copy.profile || !copy.profile.length) &&
                (copy.socStart == null || Math.abs(copy.socStart - Math.round(copy.socStart)) < 0.01) &&
                (copy.socEnd == null || Math.abs(copy.socEnd - Math.round(copy.socEnd)) < 0.01);

              const endMatch = bestIdx >= 0 ? this._haTrips[bestIdx] : null;
              if (endMatch) {
                usedHaTripIdx.add(bestIdx);
                if (!copy.profile?.length && endMatch.profile?.length) copy.profile = endMatch.profile;
                if (endMatch.socStart != null && (copy.socStart == null || (isLegacyIntTrip && Math.abs(endMatch.socStart - copy.socStart) <= 1.5))) {
                  copy.socStart = endMatch.socStart;
                }
                if (endMatch.socEnd != null && (copy.socEnd == null || (isLegacyIntTrip && Math.abs(endMatch.socEnd - copy.socEnd) <= 1.5))) {
                  copy.socEnd = endMatch.socEnd;
                }
                if (endMatch.consumption > 0 && (!copy.consumption || copy.consumption <= 0 || isLegacyIntTrip)) {
                  copy.consumption = endMatch.consumption;
                  copy.kwh = endMatch.kwh;
                }
                if (isLegacyIntTrip) copy.subSocApplied = true;
              } else if (!copy.profile?.length) {
                const prof = this._buildTripProfile(
                  this._haOdoPts,
                  this._haSocPts,
                  copy.ts,
                  copy.ts + durMs,
                  copy.km,
                  copy.consumption || learnedCons,
                  null,
                  null,
                  isLegacyIntTrip ? null : (Number.isFinite(copy.socStart) ? copy.socStart : null)
                );
                if (prof.length >= 2) {
                  copy.profile = prof;
                  if (isLegacyIntTrip) {
                    const pFirst = prof[0]?.socSub;
                    const pLast = prof[prof.length - 1]?.socSub;
                    if (Number.isFinite(pFirst) && (copy.socStart == null || Math.abs(pFirst - copy.socStart) <= 1.5)) {
                      copy.socStart = Math.round(pFirst * 10) / 10;
                    }
                    if (Number.isFinite(pLast) && (copy.socEnd == null || Math.abs(pLast - copy.socEnd) <= 1.5)) {
                      copy.socEnd = Math.round(pLast * 10) / 10;
                    }
                    if (Number.isFinite(copy.socStart) && Number.isFinite(copy.socEnd) && copy.socStart > copy.socEnd && copy.km > 0) {
                      const updKwh = ((copy.socStart - copy.socEnd) / 100) * cap;
                      const updCons = (updKwh / copy.km) * 100;
                      if (updCons >= 6 && updCons <= 55) {
                        copy.kwh = Math.round(updKwh * 100) / 100;
                        copy.consumption = Math.round(updCons * 10) / 10;
                      }
                    }
                    copy.subSocApplied = true;
                  }
                }
              }
            }
          }
          // Kurze vergangene Fahrten ohne 1%-Sprung: realistischen Verbrauch statt 0 ansetzen
          if ((!copy.consumption || copy.consumption <= 0) && copy.km > 0 && this._config.sub_soc_estimation !== false) {
            copy.consumption = Math.round(learnedCons * 10) / 10;
            copy.kwh = Math.round(((copy.km * copy.consumption) / 100) * 100) / 100;
          }
          return copy;
        });

        // Alle noch nicht zugeordneten HA-Fahrten (inkl. vergangener Tage im 10-Tage-Fenster) sauber ergänzen
        for (let hi = 0; hi < this._haTrips.length; hi++) {
          if (usedHaTripIdx.has(hi)) continue;
          const ht = this._haTrips[hi];
          const hStart = ht.ts || 0;
          const hEnd = hStart + Math.max(2, ht.duration || 0) * 60000;
          const isDupOrOverlap = mergedTrips.some((jt) => {
            const jStart = jt.ts || 0;
            const jEnd = jStart + Math.max(2, jt.duration || 0) * 60000;
            const startClose = Math.abs(hStart - jStart) <= 10 * 60000;
            const kmClose = Math.abs((ht.km || 0) - (jt.km || 0)) <= Math.max(1.5, (jt.km || 0) * 0.25);
            if (startClose && kmClose) return true;
            return hStart <= jEnd + 2 * 60000 && hEnd >= jStart - 2 * 60000;
          });
          if (!isDupOrOverlap) mergedTrips.push(ht);
        }
        mergedTrips.sort((a, b) => (b.ts || 0) - (a.ts || 0));
        this._trips = mergedTrips;
        this._tripsSource = baseTripsSource;
      } else if (this._haTrips.length) {
        this._trips = this._haTrips;
        this._tripsSource = "ha_history";
      } else if (useDemo) {
        this._trips = demo.trips;
        this._tripsSource = "demo";
      } else {
        this._trips = [];
        this._tripsSource = "empty";
      }
      this._applyBracketTagPropagation();
      this._trips.forEach((t, idx) => (t._idx = idx));
    }

    _applyBracketTagPropagation() {
      const trips = Array.isArray(this._trips) ? this._trips : [];
      if (trips.length < 2) {
        for (const tr of trips) {
          tr.autoTags = [];
          tr.effectiveTags = Array.isArray(tr.tags) ? [...tr.tags] : [];
        }
        return;
      }

      const ordered = trips
        .map((tr, origIdx) => ({
          tr,
          origIdx,
          ts: Number(tr.ts) || Date.parse(`${tr.date || ""}T${tr.time || "12:00"}:00`) || 0,
        }))
        .sort((a, b) => a.ts - b.ts || a.origIdx - b.origIdx);

      // Find explicit tag occurrences per lowercase key
      const byTag = new Map();
      for (let i = 0; i < ordered.length; i++) {
        const expList = Array.isArray(ordered[i].tr.tags) ? ordered[i].tr.tags : [];
        for (const tg of expList) {
          const low = tg.toLowerCase();
          const rec = byTag.get(low) || { canonical: tg, indices: [] };
          rec.indices.push(i);
          byTag.set(low, rec);
        }
      }

      const autoByTripIdx = ordered.map(() => []);
      for (const [low, rec] of byTag.entries()) {
        if (rec.indices.length < 2) continue;
        const firstIdx = rec.indices[0];
        const lastIdx = rec.indices[rec.indices.length - 1];
        for (let i = firstIdx + 1; i < lastIdx; i++) {
          const tr = ordered[i].tr;
          const hasExplicit = Array.isArray(tr.tags) && tr.tags.some((x) => x.toLowerCase() === low);
          const isExcluded = Array.isArray(tr.excludedTags) && tr.excludedTags.some((x) => x.toLowerCase() === low);
          if (!hasExplicit && !isExcluded) {
            autoByTripIdx[i].push(rec.canonical);
          }
        }
      }

      for (let i = 0; i < ordered.length; i++) {
        const tr = ordered[i].tr;
        const expList = Array.isArray(tr.tags) ? tr.tags : [];
        const inhList = autoByTripIdx[i];
        tr.autoTags = inhList;
        const seen = new Set();
        const eff = [];
        for (const tg of [...expList, ...inhList]) {
          const low = tg.toLowerCase();
          if (!seen.has(low)) {
            seen.add(low);
            eff.push(tg);
          }
        }
        tr.effectiveTags = eff;
      }
    }

    _interpValue(pts, targetTs, maxGapMs = 60 * 60 * 1000) {
      if (!pts || !pts.length) return null;
      let before = null;
      let after = null;
      for (const p of pts) {
        if (p.ts <= targetTs) before = p;
        else {
          after = p;
          break;
        }
      }
      if (before && after && after.ts - before.ts <= maxGapMs * 2) {
        const ratio = (targetTs - before.ts) / Math.max(1, after.ts - before.ts);
        return before.val + ratio * (after.val - before.val);
      }
      if (before && targetTs - before.ts <= maxGapMs) return before.val;
      if (after && after.ts - targetTs <= maxGapMs) return after.val;
      return null;
    }

    // Abtastung über echte Zeitintervalle (damit 24h & 10 Tage auch bei ruhendem Auto exakt die volle Zeitachse abbilden)
    _sampleTimeline(pts, startTs, endTs, count, labelFn, detailFn, digits = 0) {
      if (!pts || !pts.length) return [];
      const sorted = [...pts].sort((a, b) => a.ts - b.ts);
      const effectiveStart = Math.max(startTs, sorted[0].ts);
      const effectiveEnd = Math.max(effectiveStart, endTs);
      const span = effectiveEnd - effectiveStart;
      const pow = Math.pow(10, Math.max(0, digits));
      const out = [];

      for (let i = 0; i < count; i++) {
        const ratio = count === 1 ? 1 : i / (count - 1);
        const t = Math.round(effectiveStart + ratio * span);
        // Step-Hold (letzter bekannter SoC-Wert bis zum Zeitpunkt t, genau wie in Home Assistant)
        let val = sorted[0].val;
        for (let k = 0; k < sorted.length; k++) {
          if (sorted[k].ts <= t) val = sorted[k].val;
          else break;
        }
        out.push({
          ts: t,
          label: labelFn(t),
          detail: detailFn(t),
          value: Math.round(val * pow) / pow,
        });
      }
      return out;
    }

    _extractChargesFromHistory(socPts, powerPts) {
      const cap = Number(this._config.battery_capacity_kwh) || 77;
      const price = this._getFallbackPricePerKwh();
      const charges = [];
      if (socPts.length < 2) return charges;

      let startIdx = -1;
      let endIdx = -1;

      const finishSession = (i0, i1) => {
        if (i0 < 0 || i1 <= i0) return;
        const p0 = socPts[i0];
        const p1 = socPts[i1];
        const dSoc = p1.val - p0.val;
        if (dSoc < 3) return;

        const kwh = Math.round(((dSoc / 100) * cap) * 10) / 10;
        const durMin = Math.max(2, Math.round((p1.ts - p0.ts) / 60000));
        const socStart = Math.round(p0.val);
        const socEnd = Math.round(p1.val);

        const sessPower = powerPts.filter(
          (p) => p.ts >= p0.ts - 120000 && p.ts <= p1.ts + 120000 && p.val > 0.4
        );

        let curve = [];
        let curveEstimated = false;
        let peakKw = 0;
        let avgKw = kwh / (durMin / 60);

        if (sessPower.length >= 2) {
          const buckets = new Map();
          for (const pp of sessPower) {
            const s = this._interpValue(socPts, pp.ts, 20 * 60 * 1000);
            if (s == null) continue;
            const sRound = Math.max(socStart, Math.min(socEnd, Math.round(s)));
            const arr = buckets.get(sRound) || [];
            arr.push(pp.val);
            buckets.set(sRound, arr);
            if (pp.val > peakKw) peakKw = pp.val;
          }
          curve = Array.from(buckets.entries())
            .sort((a, b) => a[0] - b[0])
            .map(([soc, vals]) => ({
              soc,
              kw: Math.round((vals.reduce((sum, v) => sum + v, 0) / vals.length) * 10) / 10,
            }));

          const meanPower = sessPower.reduce((sum, p) => sum + p.val, 0) / sessPower.length;
          if (Number.isFinite(meanPower) && meanPower > 0.5) avgKw = meanPower;
        } else {
          const segPts = [];
          for (let k = i0 + 1; k <= i1; k++) {
            const a = socPts[k - 1];
            const b = socPts[k];
            const dtH = (b.ts - a.ts) / 3600000;
            if (b.val > a.val && dtH >= 1 / 60) {
              const kw = Math.min(280, (((b.val - a.val) / 100) * cap) / dtH);
              if (kw > 0.8) {
                segPts.push({ soc: Math.round((a.val + b.val) / 2), kw: Math.round(kw * 10) / 10 });
                if (kw > peakKw) peakKw = kw;
              }
            }
          }
          if (segPts.length >= 3) {
            curve = segPts;
            curveEstimated = true;
          }
        }

        if (curve.length > 16) {
          const step = (curve.length - 1) / 15;
          curve = Array.from({ length: 16 }, (_, idx) => curve[Math.round(idx * step)]);
        }

        const type = peakKw >= 24 || avgKw >= 22 ? "DC" : "AC";
        if (peakKw <= 0) peakKw = type === "DC" ? avgKw * 1.25 : avgKw;
        peakKw = Math.max(peakKw, avgKw);

        if (curve.length < 2) {
          curve = buildSyntheticCurve(socStart, socEnd, avgKw, peakKw, type);
          curveEstimated = true;
        }

        const startDt = new Date(p0.ts);
        charges.push({
          date: toIsoDate(startDt),
          time: toHHMM(startDt),
          ts: p0.ts,
          kwh,
          cost: Math.round(kwh * price * 100) / 100,
          type,
          location: type === "DC" ? "DC Schnellladung" : "AC Ladevorgang",
          duration: durMin,
          socStart,
          socEnd,
          peakKw: Math.round(peakKw * 10) / 10,
          avgKw: Math.round(avgKw * 10) / 10,
          curve,
          curveEstimated,
        });
      };

      for (let i = 1; i < socPts.length; i++) {
        const prev = socPts[i - 1];
        const cur = socPts[i];
        const dtMin = (cur.ts - prev.ts) / 60000;

        if (cur.val > prev.val) {
          if (startIdx === -1) {
            startIdx = i - 1;
            endIdx = i;
          } else if (dtMin <= 35) {
            endIdx = i;
          } else {
            finishSession(startIdx, endIdx);
            startIdx = i - 1;
            endIdx = i;
          }
        } else if (startIdx !== -1) {
          if (cur.val < socPts[endIdx].val - 1 || dtMin > 35) {
            finishSession(startIdx, endIdx);
            startIdx = -1;
            endIdx = -1;
          }
        }
      }
      if (startIdx !== -1) finishSession(startIdx, endIdx);

      return charges.sort((a, b) => (b.ts || 0) - (a.ts || 0));
    }


    _buildSubSocSeries(odoPts, socPts, fallbackConsKwh100 = 17.5) {
      const cap = Number(this._config.battery_capacity_kwh) || 77;
      const baseCons = Math.max(6, Math.min(50, fallbackConsKwh100 || 17.5));
      const basePctPerKm = ((baseCons / 100) / cap) * 100;

      const events = [];
      for (const p of socPts || []) {
        if (Number.isFinite(p.ts) && Number.isFinite(p.val)) {
          events.push({ kind: "soc", ts: p.ts, val: p.val });
        }
      }
      for (const p of odoPts || []) {
        if (Number.isFinite(p.ts) && Number.isFinite(p.val)) {
          events.push({ kind: "km", ts: p.ts, val: p.val });
        }
      }
      events.sort((a, b) => a.ts - b.ts || (a.kind === "soc" ? -1 : 1));

      let est = null;
      let lastIntSoc = null;
      let lastSocTs = -1;
      let lastKm = null;
      let lastKmTs = null;
      const series = [];

      for (const ev of events) {
        if (ev.kind === "soc") {
          const v = ev.val;
          if (est === null) {
            est = v + 0.5;
          } else if (lastIntSoc !== null && v > lastIntSoc + 1.5) {
            // Ladevorgang erkannt -> auf neuen SoC anheben
            est = v + 0.5;
          } else {
            // Kalibrierung auf das echte 1-%-Intervall [v, v + 0.95]
            if (est > v + 0.95) est = v + 0.75;
            else if (est < v) est = v + 0.25;
            else est = 0.85 * est + 0.15 * (v + 0.5);
          }
          lastIntSoc = v;
          lastSocTs = ev.ts;
          series.push({ ts: ev.ts, val: Math.round(est * 1000) / 1000, realSoc: v });
        } else {
          const kmV = ev.val;
          if (lastKm !== null && kmV > lastKm && est !== null) {
            const dkm = kmV - lastKm;
            const totalDt = Math.max(1, ev.ts - lastKmTs);
            // Nur die Strecke abziehen, die NACH dem letzten SoC-Update gefahren wurde (kein Doppelabzug!)
            let effFrac = 1.0;
            if (lastSocTs > lastKmTs) {
              if (totalDt <= 45 * 60000) {
                effFrac = Math.max(0, Math.min(1, (ev.ts - lastSocTs) / totalDt));
              } else if (ev.ts - lastSocTs <= 15 * 60000) {
                const estDriveMs = Math.max(2 * 60000, dkm * 1.15 * 60000);
                effFrac = Math.max(0, Math.min(1, (ev.ts - lastSocTs) / estDriveMs));
              }
            }
            const effDkm = dkm * effFrac;
            const dtH = totalDt / 3600000;
            const speed = dtH > 0.002 && dtH < 2.0 ? dkm / dtH : 50;
            let factor = 1.0;
            if (speed > 105) factor = 1.18;
            else if (speed > 85) factor = 1.08;
            else if (speed < 22) factor = 1.1;

            est = Math.max(0, est - effDkm * basePctPerKm * factor);
            series.push({ ts: ev.ts, val: Math.round(est * 1000) / 1000, km: kmV });
          }
          lastKm = kmV;
          lastKmTs = ev.ts;
        }
      }
      return series;
    }

    _computeSubSocAtTs(odoPts, socPts, targetTs, fallbackConsKwh100 = 17.5, mode = "end", prebuiltSeries = null) {
      if (this._config.sub_soc_estimation === false) {
        // Auch im Ganzzahl-Modus den echten letzten Park-SoC vor targetTs mitnehmen (kein 6h-Abbruch)
        const sorted = [...(socPts || [])].sort((a, b) => a.ts - b.ts);
        const limit = mode === "before" ? targetTs : targetTs + 120000;
        let best = null;
        for (const p of sorted) {
          if (p.ts <= limit) best = p.val;
          else break;
        }
        return best;
      }
      const series = prebuiltSeries || this._buildSubSocSeries(odoPts, socPts, fallbackConsKwh100);
      if (!series.length) return null;
      const limit = mode === "before" ? targetTs : targetTs + 120000;
      let best = null;
      for (const p of series) {
        if (p.ts <= limit) best = p.val;
        else break;
      }
      return best !== null ? Math.round(best * 100) / 100 : null;
    }

    _speedConsFactor(vRaw) {
      const v = Math.max(10, Math.min(180, Number(vRaw) || 50));
      if (v < 30) return 1.04 + (30 - v) * 0.004;
      if (v <= 75) return 0.92 + Math.abs(v - 60) * 0.002;
      if (v <= 100) return 0.95 + (v - 75) * 0.0048;
      return 1.07 + (v - 100) * 0.0075;
    }

    _buildTripProfile(odoPts, socPts, startTs, endTs, totalKm, fallbackConsKwh100 = 17.5, prebuiltSeries = null, kmStartOverride = null, socStartOverride = null) {
      const cap = Number(this._config.battery_capacity_kwh) || 77;
      const series = prebuiltSeries || this._buildSubSocSeries(odoPts, socPts, fallbackConsKwh100);
      const allOdo = Array.isArray(odoPts) ? odoPts : [];
      if (!allOdo.length) return [];

      // Echten Start-Kilometerstand vor Fahrtbeginn suchen (verhindert abgeschnittene Graphen bei spätem ersten Odo-Poll)
      let prePt = null;
      for (const p of allOdo) {
        if (p.ts <= startTs + 15000) prePt = p;
        else break;
      }
      const winOdo = allOdo.filter((p) => p.ts >= startTs - 60000 && p.ts <= endTs + 180000);
      if (!winOdo.length && !prePt) return [];

      let kmStart;
      if (kmStartOverride != null) kmStart = kmStartOverride;
      else if (prePt) kmStart = prePt.val;
      else if (winOdo.length && totalKm > 0 && winOdo[winOdo.length - 1].val - winOdo[0].val < totalKm * 0.9) {
        kmStart = Math.max(0, winOdo[winOdo.length - 1].val - totalKm);
      } else {
        kmStart = winOdo[0].val;
      }

      const socStart =
        socStartOverride != null
          ? socStartOverride
          : this._computeSubSocAtTs(odoPts, socPts, startTs, fallbackConsKwh100, "before", series);
      if (socStart == null) return [];
      const socEndRaw = this._computeSubSocAtTs(odoPts, socPts, endTs, fallbackConsKwh100, "end", series);
      const socEnd = socEndRaw != null ? Math.min(socStart, socEndRaw) : socStart;

      const maxAllowedKm = totalKm > 0 ? kmStart + totalKm + 0.25 : Infinity;
      const rawNodes = [{ ts: startTs, km: kmStart, soc: socStart }];
      for (const p of winOdo) {
        if (p.ts < startTs) continue;
        if (p.val <= rawNodes[rawNodes.length - 1].km + 0.05 || p.val > maxAllowedKm) continue;
        const sAtP = this._computeSubSocAtTs(odoPts, socPts, p.ts, fallbackConsKwh100, "end", series);
        rawNodes.push({
          ts: Math.max(rawNodes[rawNodes.length - 1].ts + 10000, p.ts),
          km: p.val,
          soc: sAtP != null ? sAtP : rawNodes[rawNodes.length - 1].soc,
        });
      }

      const spanKm = Math.max(totalKm || 0, rawNodes[rawNodes.length - 1].km - kmStart);
      if (spanKm < 0.5) return [];
      const targetEndKm = kmStart + spanKm;
      if (rawNodes[rawNodes.length - 1].km < targetEndKm - 0.15) {
        rawNodes.push({
          ts: Math.max(endTs, rawNodes[rawNodes.length - 1].ts + 30000),
          km: targetEndKm,
          soc: socEnd,
        });
      } else {
        rawNodes[rawNodes.length - 1].km = targetEndKm;
        rawNodes[rawNodes.length - 1].soc = socEnd;
        if (endTs > rawNodes[rawNodes.length - 1].ts) rawNodes[rawNodes.length - 1].ts = endTs;
      }
      if (rawNodes.length < 3) return [];

      // Winzige Mikro-Segmente zusammenfassen (verhindert Sprünge durch 1-%-Quantisierung)
      const minSegKm = Math.max(0.8, spanKm / 14);
      let nodes = [rawNodes[0]];
      for (let i = 1; i < rawNodes.length - 1; i++) {
        const cand = rawNodes[i];
        if (cand.km - nodes[nodes.length - 1].km >= minSegKm && cand.ts - nodes[nodes.length - 1].ts >= 45000) {
          if (targetEndKm - cand.km >= minSegKm * 0.55) nodes.push(cand);
        }
      }
      nodes.push(rawNodes[rawNodes.length - 1]);
      if (nodes.length < 3) {
        const midN = rawNodes[Math.floor(rawNodes.length / 2)];
        if (midN.km > rawNodes[0].km + 0.15 && midN.km < rawNodes[rawNodes.length - 1].km - 0.15) {
          nodes = [rawNodes[0], midN, rawNodes[rawNodes.length - 1]];
        } else {
          return [];
        }
      }

      const durH = Math.max(0.02, (nodes[nodes.length - 1].ts - nodes[0].ts) / 3600000);
      const tripAvgSpd = Math.min(160, Math.max(12, spanKm / durH));
      let effTripCons = Number(fallbackConsKwh100) || 17.5;
      if (socStart > socEnd) {
        const candC = (((socStart - socEnd) / 100) * cap / spanKm) * 100;
        if (candC >= 6 && candC <= 55) effTripCons = candC;
      }
      const hasNativeDec = (socPts || []).some((p) => Math.abs(p.val - Math.round(p.val)) > 0.02);

      const segs = [];
      for (let k = 1; k < nodes.length; k++) {
        const a = nodes[k - 1];
        const b = nodes[k];
        const dkm = b.km - a.km;
        if (dkm <= 0.05) continue;
        const dtH = Math.max(0.01, (b.ts - a.ts) / 3600000);
        const rawSpd = dkm / dtH;
        const minSpd = Math.max(12, tripAvgSpd * (k === nodes.length - 1 ? 0.55 : 0.4));
        const maxSpd = Math.min(180, Math.max(110, tripAvgSpd * 1.85));
        const spd = Math.min(maxSpd, Math.max(minSpd, rawSpd));

        const physPrior = effTripCons * this._speedConsFactor(spd);
        const dsObs = Math.max(0, a.soc - b.soc);
        const obsCons = (((dsObs / 100) * cap) / dkm) * 100;
        const obsClamped = Math.max(Math.max(7, effTripCons * 0.62), Math.min(Math.min(46, Math.max(42, effTripCons * 1.5)), obsCons));
        const alpha = hasNativeDec ? Math.min(0.9, dkm / (dkm + 1.5)) : Math.min(0.6, dkm / (dkm + 10));
        segs.push({
          ts: b.ts,
          dkm,
          kmMark: b.km - kmStart,
          spd,
          cons: (1 - alpha) * physPrior + alpha * obsClamped,
        });
      }
      if (segs.length < 2) return [];

      // Energieerhaltungs-Normierung: streckengewichteter Schnitt == effTripCons
      const totD = segs.reduce((acc, s) => acc + s.dkm, 0);
      const wMean = segs.reduce((acc, s) => acc + s.cons * s.dkm, 0) / Math.max(0.1, totD);
      if (wMean > 0.1) {
        const sc = effTripCons / wMean;
        const cLo = Math.max(6, effTripCons * 0.58);
        const cHi = Math.min(50, Math.max(42, effTripCons * 1.52));
        for (const s of segs) s.cons = Math.max(cLo, Math.min(cHi, s.cons * sc));
      }
      if (segs.length >= 3) {
        const sm = segs.map((s, idx) => {
          const pC = segs[Math.max(0, idx - 1)].cons;
          const nC = segs[Math.min(segs.length - 1, idx + 1)].cons;
          return (pC + s.cons * 2 + nC) / 4;
        });
        segs.forEach((s, idx) => (s.cons = sm[idx]));
        const wMean2 = segs.reduce((acc, s) => acc + s.cons * s.dkm, 0) / Math.max(0.1, totD);
        if (wMean2 > 0.1) {
          const sc2 = effTripCons / wMean2;
          for (const s of segs) s.cons = Math.max(6, Math.min(50, s.cons * sc2));
        }
      }

      const totEnergyW = segs.reduce((acc, s) => acc + s.cons * s.dkm, 0);
      const totDs = Math.max(0, socStart - socEnd);
      let curSoc = socStart;
      const profile = segs.map((s, idx) => {
        if (totEnergyW > 0 && totDs > 0) curSoc -= totDs * ((s.cons * s.dkm) / totEnergyW);
        if (idx === segs.length - 1) curSoc = socEnd;
        const kmM = Math.round((idx === segs.length - 1 ? spanKm : s.kmMark) * 10) / 10;
        return {
          label: `${fmtNum(kmM, kmM >= 10 ? 0 : 1)} km`,
          detail: `${toHHMM(s.ts)} · ~${Math.round(s.spd)} km/h`,
          ts: s.ts,
          kmMark: kmM,
          socSub: Math.round(curSoc * 10) / 10,
          speedKmh: Math.round(s.spd),
          consKwh100: Math.round(s.cons * 10) / 10,
        };
      });

      profile.unshift({
        label: "0 km",
        detail: `${toHHMM(startTs)} · Start`,
        ts: startTs,
        kmMark: 0,
        socSub: Math.round(socStart * 10) / 10,
        speedKmh: profile[0].speedKmh,
        consKwh100: profile[0].consKwh100,
      });
      return profile;
    }

    _parseIgnitionSessions(ignPts, odoPts = []) {
      if (!Array.isArray(ignPts) || !ignPts.length) return [];
      const sorted = [...ignPts].sort((a, b) => a.ts - b.ts);
      const sessions = [];
      let curOn = null;

      for (const p of sorted) {
        const s = String(p.state ?? "").trim().toLowerCase();
        if (!s || s === "unknown" || s === "unavailable" || s === "none") continue;

        if (IGNITION_ON_STATES.has(s)) {
          if (curOn === null) {
            // Kurze Aus-Wackler (< 20 Sek.) wieder mit vorheriger Sitzung verschmelzen
            if (sessions.length && p.ts - sessions[sessions.length - 1].tOff < 20000) {
              curOn = sessions.pop().tOn;
            } else {
              curOn = p.ts;
            }
          }
        } else if (IGNITION_OFF_STATES.has(s)) {
          if (curOn !== null) {
            if (p.ts > curOn) {
              sessions.push({ tOn: curOn, tOff: p.ts });
            }
            curOn = null;
          }
        }
      }

      // Falls ein Off-Event verpasst wurde (Zündung bleibt > 45 Min ohne Kilometerbewegung offen)
      if (curOn !== null) {
        const movedAfter = (odoPts || []).filter((op) => op.ts >= curOn);
        const lastMoveTs = movedAfter.length ? movedAfter[movedAfter.length - 1].ts : curOn;
        if (Date.now() - lastMoveTs > 45 * 60000 && lastMoveTs > curOn) {
          sessions.push({ tOn: curOn, tOff: lastMoveTs + 60000 });
        }
      }

      return sessions;
    }

    _extractTripsFromHistory(odoPts, socPts, locPts = [], ignPts = []) {
      const cap = Number(this._config.battery_capacity_kwh) || 77;
      const trips = [];
      if (!odoPts || odoPts.length < 2) return trips;

      const rawTrips = [];
      const buildTrack = (startLoc, endLoc, tStart, tEnd) => {
        const track = [];
        const pushUnique = (lat, lon) => {
          if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
          const prev = track[track.length - 1];
          if (!prev || Math.abs(prev[0] - lat) > 0.0001 || Math.abs(prev[1] - lon) > 0.0001) {
            track.push([lat, lon]);
          }
        };
        if (startLoc) pushUnique(startLoc.lat, startLoc.lon);
        for (const lp of locPts) {
          if (lp.ts > tStart && lp.ts < tEnd - 30000) pushUnique(lp.lat, lp.lon);
        }
        if (endLoc) pushUnique(endLoc.lat, endLoc.lon);
        return track;
      };

      const collectOdoFallbackRange = (ptsSlice) => {
        if (!ptsSlice || ptsSlice.length < 2) return;
        let baseIdx = 0;
        let curPoints = [];

        const pushSegment = (basePt, pts) => {
          if (!basePt || !pts.length) return;
          const kmStart = basePt.val;
          const kmEnd = pts[pts.length - 1].val;
          const km = Math.round((kmEnd - kmStart) * 10) / 10;
          if (km < 0.8) return;

          const tFirstMove = pts[0].ts;
          const tEnd = pts[pts.length - 1].ts;
          const firstDkm = pts[0].val - kmStart;
          const estLeadMs = Math.min(25 * 60000, Math.max(2 * 60000, firstDkm * 1.15 * 60000));
          const tEstStart = Math.max(basePt.ts, tFirstMove - estLeadMs);
          const durMin = Math.max(2, Math.round((tEnd - tEstStart) / 60000));

          let startLoc = null;
          for (const lp of locPts) {
            if (lp.ts <= tFirstMove - 60000) startLoc = lp;
            else break;
          }
          const endLoc = this._nearestLoc(locPts, tEnd, 10 * 60000);

          rawTrips.push({
            basePt,
            pts: [...pts],
            kmStart,
            km,
            tFirstMove,
            tEstStart,
            tEnd,
            socEndQueryTs: tEnd,
            durMin,
            startLoc,
            endLoc,
            track: buildTrack(startLoc, endLoc, tEstStart, tEnd),
            fromIgnition: false,
          });
        };

        for (let i = 1; i < ptsSlice.length; i++) {
          const p = ptsSlice[i];
          const prev = ptsSlice[i - 1];
          if (p.val <= prev.val) {
            if (!curPoints.length) baseIdx = i;
            continue;
          }
          curPoints.push(p);
          let nextMoving = null;
          for (let j = i + 1; j < ptsSlice.length; j++) {
            if (ptsSlice[j].val > p.val) {
              nextMoving = ptsSlice[j];
              break;
            }
          }
          const nextGapMin = nextMoving ? (nextMoving.ts - p.ts) / 60000 : 9999;
          if (nextGapMin > 20) {
            pushSegment(ptsSlice[baseIdx], curPoints);
            baseIdx = i;
            curPoints = [];
          }
        }
        if (curPoints.length) pushSegment(ptsSlice[baseIdx], curPoints);
      };

      // 1. Primär: Fahrten exakt anhand von Zündung On -> Off trennen (falls Zündungs-Historie vorliegt)
      const ignSessions = this._parseIgnitionSessions(ignPts, odoPts);
      if (ignSessions.length > 0) {
        const ignCoverageStart = ignPts.reduce((mn, p) => Math.min(mn, p.ts), Infinity);

        // Ältere Kilometerdaten vor Beginn der Zündungs-Aufzeichnung per Fallback mitnehmen
        const preIgnOdo = odoPts.filter((p) => p.ts < ignCoverageStart - 5 * 60000);
        if (preIgnOdo.length >= 2) {
          collectOdoFallbackRange(preIgnOdo);
        }

        for (let idx = 0; idx < ignSessions.length; idx++) {
          const sess = ignSessions[idx];
          const tOn = sess.tOn;
          const tOff = sess.tOff;
          const nextOnTs = idx + 1 < ignSessions.length ? ignSessions[idx + 1].tOn : Infinity;

          // 3-Minuten-Toleranz nach Zündung Aus für verspätetes Abschluss-Paket (nie in nächste Fahrt hinein)
          const endLimit = Math.min(tOff + 180000, nextOnTs - 10000);

          // Park-Kilometerstand exakt vor/bei Zündung Ein
          let basePt = null;
          for (const op of odoPts) {
            if (op.ts <= tOn + 15000) basePt = op;
            else break;
          }
          if (!basePt) {
            basePt = odoPts.find((op) => op.ts >= tOn && op.ts <= endLimit) || null;
          }
          if (!basePt) continue;

          const movePts = odoPts.filter(
            (op) => op.ts > basePt.ts && op.ts <= endLimit && op.val > basePt.val
          );
          if (!movePts.length) continue;

          const kmStart = basePt.val;
          const kmEnd = movePts[movePts.length - 1].val;
          const km = Math.round((kmEnd - kmStart) * 10) / 10;
          if (km < 0.8) continue;

          const durMin = Math.max(1, Math.round((tOff - tOn) / 60000));

          // Start-GPS = letzter geparkter GPS-Punkt bis kurz nach Zündung Ein
          let startLoc = null;
          for (const lp of locPts) {
            if (lp.ts <= tOn + 45000) startLoc = lp;
            else break;
          }

          // Ziel-GPS = nächster GPS-Punkt rund um Zündung Aus (bis zum Abschluss-Fenster)
          let endLoc = null;
          let bestEndDiff = Infinity;
          for (const lp of locPts) {
            if (lp.ts < tOff - 120000 || lp.ts > Math.min(tOff + 240000, nextOnTs - 5000)) continue;
            const diff = Math.abs(lp.ts - tOff);
            if (diff < bestEndDiff) {
              bestEndDiff = diff;
              endLoc = lp;
            }
          }
          if (!endLoc) {
            endLoc = this._nearestLoc(locPts, tOff, 10 * 60000);
          }

          const socEndQueryTs = Math.min(Math.max(tOff, movePts[movePts.length - 1].ts), endLimit);

          rawTrips.push({
            basePt,
            pts: movePts,
            kmStart,
            km,
            tFirstMove: movePts[0].ts,
            tEstStart: tOn,
            tEnd: tOff,
            socEndQueryTs,
            durMin,
            startLoc,
            endLoc,
            track: buildTrack(startLoc, endLoc, tOn, socEndQueryTs),
            fromIgnition: true,
          });
        }
      } else {
        // Fallback: kein Zündungssensor konfiguriert/verfügbar -> 20-Min-Kilometerpause
        collectOdoFallbackRange(odoPts);
      }

      // 2. Basis-Verbrauch aus allen längeren Fahrten mit echtem SoC-Abfall ableiten
      const configCons = this._getNumber(this._config.consumption_entity, null);
      let learnedCons = configCons || 17.5;
      const reliable = [];
      const prelimSeries = this._buildSubSocSeries(odoPts, socPts, learnedCons);

      for (const rt of rawTrips) {
        if (rt.km < 5) continue;
        const socQueryTs = rt.fromIgnition
          ? rt.tEstStart
          : rt.tFirstMove - rt.basePt.ts > 30 * 60000
          ? Math.min(rt.tEstStart, rt.tFirstMove - 600000)
          : rt.tEstStart;
        const s0 = this._computeSubSocAtTs(odoPts, socPts, socQueryTs, learnedCons, "before", prelimSeries);
        const s1 = this._computeSubSocAtTs(odoPts, socPts, rt.socEndQueryTs || rt.tEnd, learnedCons, "end", prelimSeries);
        if (s0 != null && s1 != null && s0 > s1 + 1.2) {
          const cVal = ((((s0 - s1) / 100) * cap) / rt.km) * 100;
          if (cVal >= 8 && cVal <= 42) reliable.push(cVal);
        }
      }
      if (reliable.length && !configCons) {
        learnedCons = reliable.reduce((a, b) => a + b, 0) / reliable.length;
      }

      // 3. Kontinuierliche Sub-Prozent-SoC-Reihe mit gelerntem Verbrauch erzeugen
      const subSeries = this._buildSubSocSeries(odoPts, socPts, learnedCons);

      for (const rt of rawTrips) {
        const socQueryTs = rt.fromIgnition
          ? rt.tEstStart
          : rt.tFirstMove - rt.basePt.ts > 30 * 60000
          ? Math.min(rt.tEstStart, rt.tFirstMove - 600000)
          : rt.tEstStart;
        const socStart = this._computeSubSocAtTs(odoPts, socPts, socQueryTs, learnedCons, "before", subSeries);
        const socEnd = this._computeSubSocAtTs(odoPts, socPts, rt.socEndQueryTs || rt.tEnd, learnedCons, "end", subSeries);

        let kwh = 0;
        let consumption = 0;
        if (socStart != null && socEnd != null && socStart > socEnd) {
          kwh = Math.round(((socStart - socEnd) / 100) * cap * 100) / 100;
          const rawCons = (kwh / rt.km) * 100;
          if (rawCons >= 6 && rawCons <= 50) {
            consumption = Math.round(rawCons * 10) / 10;
          }
        }
        if (consumption === 0 && this._config.sub_soc_estimation !== false) {
          consumption = Math.round(learnedCons * 10) / 10;
          kwh = Math.round(((rt.km * consumption) / 100) * 100) / 100;
        }

        const profile = this._buildTripProfile(
          odoPts,
          socPts,
          rt.tEstStart,
          rt.socEndQueryTs || rt.tEnd,
          rt.km,
          consumption || learnedCons,
          subSeries,
          rt.kmStart,
          socStart
        );

        const startDt = new Date(rt.tEstStart);
        const trip = {
          date: toIsoDate(startDt),
          time: toHHMM(startDt),
          ts: rt.tEstStart,
          km: rt.km,
          kwh,
          consumption,
          duration: rt.durMin,
          socStart: socStart != null ? Math.round(socStart * 10) / 10 : null,
          socEnd: socEnd != null ? Math.round(socEnd * 10) / 10 : null,
          profile,
          from: "",
          to: `Fahrt (${fmtNum(rt.km, 1)} km)`,
          track: rt.track,
          _startLoc: rt.startLoc,
          _endLoc: rt.endLoc,
        };

        this._applyTripLocationNames(trip);
        trips.push(trip);
      }

      return trips.sort((a, b) => (b.ts || 0) - (a.ts || 0));
    }

    async _fetchHistorySeries(entityIds, startIso, endIso) {
      const seriesById = new Map();
      if (!entityIds.length) return seriesById;

      const parseRecord = (item) => {
        const rawState = item?.state ?? item?.s;
        const val = parseFloat(rawState);
        if (!Number.isFinite(val)) return null;
        const ts = parseHistoryTs(item);
        if (!Number.isFinite(ts)) return null;
        return { ts, val };
      };

      // Versuch 1: Klassische HA REST History API (ohne minimal_response, damit Startzustand + Timestamps vollständig sind)
      let restOk = false;
      if (typeof this._hass.callApi === "function") {
        try {
          const url = `history/period/${encodeURIComponent(startIso)}?end_time=${encodeURIComponent(
            endIso
          )}&filter_entity_id=${encodeURIComponent(entityIds.join(","))}&no_attributes`;
          const res = await this._hass.callApi("GET", url);
          if (Array.isArray(res)) {
            for (const arr of res) {
              if (!Array.isArray(arr) || !arr.length) continue;
              const eid = arr[0]?.entity_id;
              if (!eid) continue;
              const pts = [];
              for (const item of arr) {
                const parsed = parseRecord(item);
                if (parsed) pts.push(parsed);
              }
              if (pts.length) {
                pts.sort((a, b) => a.ts - b.ts);
                seriesById.set(eid, pts);
                restOk = true;
              }
            }
          }
        } catch {}
      }

      // Versuch 2: Fallback über HA WebSocket `recorder/history_during_period` (falls REST-Endpunkt deaktiviert/geblockt ist)
      if (!restOk && typeof this._hass.callWS === "function") {
        try {
          const wsRes = await this._hass.callWS({
            type: "recorder/history_during_period",
            start_time: startIso,
            end_time: endIso,
            entity_ids: entityIds,
            minimal_response: false,
            no_attributes: true,
            significant_changes_only: false,
          });
          if (wsRes && typeof wsRes === "object") {
            for (const [eid, arr] of Object.entries(wsRes)) {
              if (!Array.isArray(arr)) continue;
              const pts = [];
              for (const item of arr) {
                const parsed = parseRecord(item);
                if (parsed) pts.push(parsed);
              }
              if (pts.length) {
                pts.sort((a, b) => a.ts - b.ts);
                seriesById.set(eid, pts);
              }
            }
          }
        } catch {}
      }

      return seriesById;
    }

    async _fetchRawHistorySeries(entityId, startIso, endIso) {
      if (!entityId) return [];
      const parseRaw = (item) => {
        const rawState = item?.state ?? item?.s;
        if (rawState == null) return null;
        const s = String(rawState).trim();
        if (!s) return null;
        const ts = parseHistoryTs(item);
        if (!Number.isFinite(ts)) return null;
        return { ts, state: s };
      };

      const pts = [];
      let restOk = false;
      if (typeof this._hass.callApi === "function") {
        try {
          const url = `history/period/${encodeURIComponent(startIso)}?end_time=${encodeURIComponent(
            endIso
          )}&filter_entity_id=${encodeURIComponent(entityId)}&no_attributes`;
          const res = await this._hass.callApi("GET", url);
          const arr = Array.isArray(res?.[0]) ? res[0] : [];
          for (const item of arr) {
            const parsed = parseRaw(item);
            if (parsed) pts.push(parsed);
          }
          if (pts.length) restOk = true;
        } catch {}
      }

      if (!restOk && typeof this._hass.callWS === "function") {
        try {
          const wsRes = await this._hass.callWS({
            type: "recorder/history_during_period",
            start_time: startIso,
            end_time: endIso,
            entity_ids: [entityId],
            minimal_response: false,
            no_attributes: true,
            significant_changes_only: false,
          });
          const arr = Array.isArray(wsRes?.[entityId]) ? wsRes[entityId] : [];
          for (const item of arr) {
            const parsed = parseRaw(item);
            if (parsed) pts.push(parsed);
          }
        } catch {}
      }

      pts.sort((a, b) => a.ts - b.ts);
      return pts;
    }

    async _loadHaHistory(force = false) {
      if (!this._hass) return;
      if (this._loadingHistory) return;

      this._refreshDiscovery();
      const socId = this._eff("soc_entity");
      const odoId = this._eff("odometer_entity");
      const powerId = this._eff("power_entity");
      const locId = this._eff("location_entity");
      const ignId = this._eff("ignition_entity");
      const subSocId = this._eff("sub_soc_entity");
      const ids = [socId, subSocId, odoId, powerId].filter(Boolean);
      const curKey = [socId, subSocId, odoId, powerId, ignId].join("|");

      if (!ids.length) return;
      if (!force && this._historyEntityKey === curKey && Date.now() - this._historyLoadedAt < 300000) return;

      this._loadingHistory = true;
      try {
        const nowTs = Date.now();
        const start10dTs = nowTs - 10 * 86400 * 1000;
        const start10dIso = new Date(start10dTs).toISOString();
        const endIso = new Date(nowTs).toISOString();

        const [seriesById, locRes, ignPtsRaw] = await Promise.all([
          this._fetchHistorySeries(ids, start10dIso, endIso),
          locId && typeof this._hass.callApi === "function"
            ? this._hass
                .callApi(
                  "GET",
                  `history/period/${encodeURIComponent(start10dIso)}?end_time=${encodeURIComponent(
                    endIso
                  )}&filter_entity_id=${encodeURIComponent(locId)}`
                )
                .catch(() => [])
            : Promise.resolve([]),
          ignId ? this._fetchRawHistorySeries(ignId, start10dIso, endIso) : Promise.resolve([]),
        ]);

        const ignPts = [...(ignPtsRaw || [])];
        if (ignId) {
          const ignObj = this._getStateObj(ignId);
          const liveIgnState = String(ignObj?.state ?? "").trim();
          if (liveIgnState && !["unknown", "unavailable", "none"].includes(liveIgnState.toLowerCase())) {
            const ignChangedTs = Date.parse(ignObj?.last_changed || "") || nowTs;
            if (!ignPts.length || ignPts[ignPts.length - 1].ts < ignChangedTs) {
              ignPts.push({ ts: ignChangedTs, state: liveIgnState });
            }
          }
        }
        ignPts.sort((a, b) => a.ts - b.ts);

        const locPts = [];
        const rawLocArr = Array.isArray(locRes?.[0]) ? locRes[0] : [];
        for (const item of rawLocArr) {
          const ts = parseHistoryTs(item);
          if (!Number.isFinite(ts)) continue;
          const lat = parseFloat(item.attributes?.latitude);
          const lon = parseFloat(item.attributes?.longitude);
          locPts.push({
            ts,
            state: item.state,
            lat: Number.isFinite(lat) ? lat : null,
            lon: Number.isFinite(lon) ? lon : null,
          });
        }
        locPts.sort((a, b) => a.ts - b.ts);

        const socPts = [...(seriesById.get(socId) || [])];
        const liveSoc = this._getNumber(socId, null);
        if (liveSoc !== null) {
          const socObj = this._getStateObj(socId);
          const lastChangedTs = Date.parse(socObj?.last_changed || "") || nowTs;
          if (!socPts.length || socPts[socPts.length - 1].ts < lastChangedTs) {
            socPts.push({ ts: lastChangedTs, val: liveSoc });
          }
          socPts.push({ ts: nowTs, val: liveSoc });
        }
        socPts.sort((a, b) => a.ts - b.ts);

        const odoRawUnit = String(this._getStateObj(odoId)?.attributes?.unit_of_measurement || "").trim().toLowerCase();
        const odoFactor = odoRawUnit === "mi" || odoRawUnit === "mile" || odoRawUnit === "miles" ? KM_PER_MILE : 1;
        const odoPts = [...(seriesById.get(odoId) || [])]
          .filter((p) => p.val > 0)
          .map((p) => ({ ts: p.ts, val: p.val * odoFactor }));
        const liveOdo = this._getOdoKm();
        if (liveOdo !== null && liveOdo > 0) {
          odoPts.push({ ts: nowTs, val: liveOdo });
        }
        odoPts.sort((a, b) => a.ts - b.ts);

        const powerUnit = String(this._getStateObj(powerId)?.attributes?.unit_of_measurement || "").trim().toLowerCase();
        const powerFactor = powerUnit === "w" || powerUnit === "watt" ? 0.001 : 1;
        const powerPts = (seriesById.get(powerId) || []).map((p) => ({ ts: p.ts, val: p.val * powerFactor }));

        // 1A. 24h & 10-Tage SoC-Verlauf (bevorzugt Sub-SoC mit Nachkommastelle, falls aktiv)
        const cutoff24 = nowTs - 24 * 3600 * 1000;
        const useSubSocHist = this._config.sub_soc_estimation !== false;
        let socTimelineSrc = socPts;
        if (useSubSocHist && socPts.length >= 2) {
          const subSocHistPts = subSocId ? [...(seriesById.get(subSocId) || [])] : [];
          const hasSubSpan =
            subSocHistPts.length >= 2 &&
            subSocHistPts[0].ts <= cutoff24 + 2 * 3600 * 1000;
          if (hasSubSpan) {
            const liveSubNow = this._getNumber(subSocId, null);
            if (liveSubNow !== null) {
              subSocHistPts.push({ ts: nowTs, val: liveSubNow });
            }
            subSocHistPts.sort((a, b) => a.ts - b.ts);
            socTimelineSrc = subSocHistPts;
          } else if (odoPts.length >= 2) {
            const avgConsHist = this._computeStatsSummary().avgCons || 17.5;
            const builtSub = this._buildSubSocSeries(odoPts, socPts, avgConsHist);
            if (builtSub.length >= 2) {
              const liveBackendSub = this._getLiveDisplaySoc(false);
              if (liveBackendSub !== null) {
                builtSub.push({ ts: nowTs, val: liveBackendSub });
              }
              socTimelineSrc = builtSub;
            }
          }
        }
        const socSampleDigits = useSubSocHist ? 1 : 0;
        if (socTimelineSrc.length >= 2) {
          this._socHistory24h = this._sampleTimeline(
            socTimelineSrc,
            cutoff24,
            nowTs,
            13,
            (t) => toHHMM(t),
            (t) => this._t("time_oclock", { t: toHHMM(t) }),
            socSampleDigits
          );
          // 1B. 10-Tage SoC-Verlauf (exakte 10-Tage-Zeitachse bis heute)
          this._socHistory10d = this._sampleTimeline(
            socTimelineSrc,
            start10dTs,
            nowTs,
            15,
            (t) => toDDMM(t),
            (t) => `${toDDMM(t)} · ${toHHMM(t)}`,
            socSampleDigits
          );
        }

        // 2. 7-Tage-Kilometer
        if (odoPts.length >= 2) {
          const byDay = new Map();
          for (const p of odoPts) {
            const key = toIsoDate(p.ts);
            const cur = byDay.get(key) || { min: p.val, max: p.val };
            cur.min = Math.min(cur.min, p.val);
            cur.max = Math.max(cur.max, p.val);
            byDay.set(key, cur);
          }
          const days = [];
          let prevMax = null;
          for (let i = 9; i >= 7; i--) {
            const d = new Date();
            d.setDate(d.getDate() - i);
            const rec = byDay.get(toIsoDate(d));
            if (rec) prevMax = rec.max;
          }
          for (let i = 6; i >= 0; i--) {
            const d = new Date();
            d.setDate(d.getDate() - i);
            const key = toIsoDate(d);
            const weekday = this._daysShort()[(d.getDay() + 6) % 7];
            const rec = byDay.get(key);
            let km = 0;
            if (rec) {
              const base = prevMax !== null ? Math.min(prevMax, rec.min) : rec.min;
              km = Math.max(0, Math.round((rec.max - base) * 10) / 10);
              prevMax = rec.max;
            }
            days.push({ date: key, label: weekday, value: km });
          }
          if (days.some((d) => d.value > 0)) {
            this._odoDaily = days;
          }
        }

        // 3. 10-Tage Ladevorgänge & Fahrten
        this._haOdoPts = odoPts;
        this._haSocPts = socPts;
        this._haPowerPts = powerPts;
        this._haIgnPts = ignPts;
        this._haCharges = this._extractChargesFromHistory(socPts, powerPts);
        this._haTrips = this._extractTripsFromHistory(odoPts, socPts, locPts, ignPts);
        this._historyLoadedAt = Date.now();
        this._historyEntityKey = curKey;
        this._rebuildMergedData();
        this._resolveTripAddressesAsync();
      } catch {} finally {
        this._loadingHistory = false;
        this._updateValues();
        this._renderOpenSheets();
      }
    }

    /* ===============================================================
       ZEITRAUM-FILTER & DYNAMISCHE JAHRESKILOMETER-SCHÄTZUNG
       =============================================================== */
    _getAvailableMonths() {
      const set = new Set([toIsoDate(new Date()).slice(0, 7)]);
      for (const t of this._trips) if (t.date?.length >= 7) set.add(t.date.slice(0, 7));
      for (const c of this._charges) if (c.date?.length >= 7) set.add(c.date.slice(0, 7));
      return Array.from(set).sort().reverse();
    }

    _getAvailableYears() {
      const set = new Set([String(new Date().getFullYear())]);
      for (const t of this._trips) if (t.date?.length >= 4) set.add(t.date.slice(0, 4));
      for (const c of this._charges) if (c.date?.length >= 4) set.add(c.date.slice(0, 4));
      return Array.from(set).sort().reverse();
    }

    _formatMonthLabel(ym) {
      if (!ym || ym.length < 7) return ym || "–";
      const y = ym.slice(0, 4);
      const mIdx = Math.max(0, Math.min(11, Number(ym.slice(5, 7)) - 1));
      return `${this._months(false)[mIdx]} ${y}`;
    }

    _computePeriodStats() {
      const sum = this._computeStatsSummary();
      const mode = this._statsPeriodMode;
      const now = new Date();
      const curYear = now.getFullYear();

      let prefix = "";
      let periodLabel = this._t("period_all_lbl");
      if (mode === "month") {
        prefix = this._statsSelectedMonth;
        periodLabel = this._formatMonthLabel(prefix);
      } else if (mode === "year") {
        prefix = this._statsSelectedYear;
        periodLabel = this._t("calendar_year", { y: prefix });
      }

      const fTrips = prefix ? this._trips.filter((t) => t.date?.startsWith(prefix)) : this._trips;
      const fCharges = prefix ? this._charges.filter((c) => c.date?.startsWith(prefix)) : this._charges;

      // Fahrstrecke im gewählten Zeitraum
      let km = fTrips.reduce((s, t) => s + t.km, 0);
      const odoTotal = this._getOdoKm();
      if (mode === "all" && odoTotal !== null && odoTotal > km) {
        km = odoTotal;
      }

      // Verbrauch im gewählten Zeitraum (aus Fahrten mit Energie, sonst aus Ladevorgängen / km, sonst Gesamtschnitt)
      const tripsWithE = fTrips.filter((t) => t.kwh > 0 && t.km > 0);
      const eKm = tripsWithE.reduce((s, t) => s + t.km, 0);
      const eKwh = tripsWithE.reduce((s, t) => s + t.kwh, 0);
      const chargedKwh = fCharges.reduce((s, c) => s + c.kwh, 0);

      const calInfo = this._getConsumptionBaselineInfo();
      let cons = sum.avgCons;
      if (mode === "all" && calInfo.active && calInfo.combinedCons !== null) {
        cons = calInfo.combinedCons;
      } else if (eKm >= 5 && eKwh > 0) {
        const raw = (eKwh / eKm) * 100;
        if (raw >= 7 && raw <= 48) cons = raw;
      } else if (km >= 20 && chargedKwh > 0) {
        const raw = (chargedKwh / km) * 100;
        if (raw >= 8 && raw <= 45) cons = raw;
      }

      const totalKwh =
        mode === "all" && calInfo.active
          ? Math.max(calInfo.combinedKwh, (km * cons) / 100)
          : eKwh > 0
          ? eKwh
          : (km * cons) / 100;

      // Dynamische Jahreskilometer-Schätzung (nutzt im neuen Jahr das Vorjahr als Basis!)
      const selYearNum = mode === "year" ? Number(this._statsSelectedYear) : curYear;
      const isCurrentYear = selYearNum === curYear;
      const isLeap = (y) => (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
      const totalDaysInYear = isLeap(selYearNum) ? 366 : 365;

      const yearTrips = this._trips.filter((t) => t.date?.startsWith(String(selYearNum)));
      let ytdKm = yearTrips.reduce((s, t) => s + t.km, 0);
      // Falls im ersten Jahr (2026) der Gesamtkilometerstand (7.521 km) höher ist als die aufgezeichneten Fahrten:
      if (selYearNum === curYear && odoTotal !== null && odoTotal > ytdKm && this._getAvailableYears().length === 1) {
        ytdKm = odoTotal;
      }

      let projectedYearKm = Math.round(ytdKm);
      let projectionSub = this._t("annual_completed", { y: selYearNum });

      if (isCurrentYear) {
        const yearStart = new Date(curYear, 0, 1);
        const elapsedDays = Math.max(1, (now.getTime() - yearStart.getTime()) / 86400000);
        const remDays = Math.max(0, totalDaysInYear - elapsedDays);

        const prevYearStr = String(curYear - 1);
        const prevTrips = this._trips.filter((t) => t.date?.startsWith(prevYearStr));
        const prevYearKm = prevTrips.reduce((s, t) => s + t.km, 0);

        // Beobachtete Tage im Vorjahr bestimmen (mind. 14 Tage, damit ein Teiljahr realistisch skaliert wird)
        let prevObservedDays = isLeap(curYear - 1) ? 366 : 365;
        if (prevTrips.length > 0) {
          const earliestPrev = prevTrips.reduce((minD, t) => (t.date < minD ? t.date : minD), prevTrips[0].date);
          const dPrevStart = new Date(`${earliestPrev}T00:00:00`);
          const dPrevEnd = new Date(curYear - 1, 11, 31, 23, 59, 59);
          const spanDays = (dPrevEnd.getTime() - dPrevStart.getTime()) / 86400000;
          if (spanDays >= 14 && spanDays < prevObservedDays) {
            prevObservedDays = spanDays;
          }
        }

        const rYtd = ytdKm / elapsedDays;
        if (prevYearKm > 0 && prevTrips.length >= 2) {
          // Bayessche Glättung: Anfang des neuen Jahres dominiert das Vorjahr, im Jahresverlauf übernimmt das aktuelle Jahr
          const rPrev = prevYearKm / Math.max(14, prevObservedDays);
          const weightCur = elapsedDays / (elapsedDays + 60);
          const rRem = weightCur * rYtd + (1 - weightCur) * rPrev;
          projectedYearKm = Math.round(ytdKm + rRem * remDays);
          projectionSub = this._t("annual_prev_year", { y: prevYearStr, pct: Math.round(weightCur * 100) });
        } else {
          projectedYearKm = Math.round(ytdKm + rYtd * remDays);
          projectionSub = this._t("annual_proj_cur", { y: curYear, pm: this._fmtDist(rYtd * 30.4, 0) });
        }
      }

      return {
        periodLabel,
        km,
        tripCount: fTrips.length,
        cons,
        totalKwh,
        projectedYearKm,
        projectionSub,
        selYearNum,
        isCurrentYear,
      };
    }

    _buildPeriodConsumptionSeries() {
      const mode = this._statsPeriodMode;
      const cDigits = this._consumptionDigits();
      const pow = Math.pow(10, cDigits);
      const toDisplay = (c) => Math.round(this._convConsumption(c) * pow) / pow;

      const getTripEnergy = (t) => {
        const km = Number(t?.km) || 0;
        if (km <= 0.1) return null;
        let kwh = Number(t?.kwh) || 0;
        if (kwh <= 0 && Number(t?.consumption) > 0) {
          kwh = (Number(t.consumption) * km) / 100;
        }
        if (kwh <= 0) return null;
        const c = (kwh / km) * 100;
        if (c < 5 || c > 60) return null;
        return { km, kwh };
      };

      const aggregateMap = (map, sortFn) => {
        const entries = Array.from(map.entries()).sort(sortFn);
        const pts = [];
        for (const [, rec] of entries) {
          if (rec.km <= 0.1 || rec.kwh <= 0) continue;
          const cons = (rec.kwh / rec.km) * 100;
          if (cons < 5 || cons > 60) continue;
          pts.push({
            xVal: rec.xVal,
            label: rec.label,
            detail: rec.detail,
            km: Math.round(rec.km * 10) / 10,
            tripsCount: rec.count,
            rawCons: Math.round(cons * 10) / 10,
            value: toDisplay(cons),
          });
        }
        return pts;
      };

      // 1. Monatlich -> Tägliche Abstufung
      if (mode === "month") {
        const ym = this._statsSelectedMonth || toIsoDate(new Date()).slice(0, 7);
        const [yStr, mStr] = ym.split("-");
        const year = Number(yStr) || new Date().getFullYear();
        const month = Number(mStr) || new Date().getMonth() + 1;
        const daysInMonth = new Date(year, month, 0).getDate();

        const byDay = new Map();
        for (const t of this._trips) {
          if (!t.date?.startsWith(ym)) continue;
          const en = getTripEnergy(t);
          if (!en) continue;
          const day = Number(t.date.slice(8, 10));
          if (!Number.isFinite(day) || day < 1 || day > daysInMonth) continue;
          const dd = String(day).padStart(2, "0");
          const mm = String(month).padStart(2, "0");
          const cur = byDay.get(day) || {
            xVal: day,
            label: `${dd}.${mm}.`,
            detail: `${dd}.${mm}.${String(year).slice(-2)}`,
            km: 0,
            kwh: 0,
            count: 0,
          };
          cur.km += en.km;
          cur.kwh += en.kwh;
          cur.count += 1;
          byDay.set(day, cur);
        }

        const points = aggregateMap(byDay, (a, b) => a[0] - b[0]);
        const midDay = Math.round(daysInMonth / 2);
        return {
          title: this._t("cons_trend_daily"),
          sub: points.length
            ? `${points.length} ${points.length === 1 ? this._t("driving_day_one") : this._t("driving_day_many")} · ${this._formatMonthLabel(ym)}`
            : this._t("no_driving_days", { p: this._formatMonthLabel(ym) }),
          points,
          xMin: 1,
          xMax: daysInMonth,
          xTicks: [
            { xVal: 1, label: `1.${String(month).padStart(2, "0")}.` },
            { xVal: midDay, label: `${midDay}.${String(month).padStart(2, "0")}.` },
            { xVal: daysInMonth, label: `${daysInMonth}.${String(month).padStart(2, "0")}.` },
          ],
        };
      }

      // 2. Jährlich -> Monatliche Abstufung
      if (mode === "year") {
        const yStr = this._statsSelectedYear || String(new Date().getFullYear());
        const byMonth = new Map();
        for (const t of this._trips) {
          if (!t.date?.startsWith(yStr)) continue;
          const en = getTripEnergy(t);
          if (!en) continue;
          const m = Number(t.date.slice(5, 7));
          if (!Number.isFinite(m) || m < 1 || m > 12) continue;
          const cur = byMonth.get(m) || {
            xVal: m,
            label: this._months(true)[m - 1],
            detail: `${this._months(false)[m - 1]} ${yStr}`,
            km: 0,
            kwh: 0,
            count: 0,
          };
          cur.km += en.km;
          cur.kwh += en.kwh;
          cur.count += 1;
          byMonth.set(m, cur);
        }

        const points = aggregateMap(byMonth, (a, b) => a[0] - b[0]);
        const mShort = this._months(true);
        return {
          title: this._t("cons_trend_monthly"),
          sub: points.length
            ? `${points.length} ${points.length === 1 ? this._t("month_one") : this._t("month_many")} · ${yStr}`
            : this._t("no_month_data", { y: yStr }),
          points,
          xMin: 1,
          xMax: 12,
          xTicks: [
            { xVal: 1, label: mShort[0] },
            { xVal: 4, label: mShort[3] },
            { xVal: 7, label: mShort[6] },
            { xVal: 10, label: mShort[9] },
            { xVal: 12, label: mShort[11] },
          ],
        };
      }

      // 3. Absolut -> 4-Monate-Abstufung (Tertiale)
      const TERTIAL_LABELS = this._t("tertials");
      const byTertial = new Map();
      for (const t of this._trips) {
        if (!t.date || t.date.length < 7) continue;
        const en = getTripEnergy(t);
        if (!en) continue;
        const y = Number(t.date.slice(0, 4));
        const m = Number(t.date.slice(5, 7));
        if (!Number.isFinite(y) || !Number.isFinite(m) || m < 1 || m > 12) continue;
        const tSlot = Math.floor((m - 1) / 4); // 0, 1, 2
        const tIdx = y * 3 + tSlot;
        const shortY = String(y).slice(-2);
        const lbl = `${TERTIAL_LABELS[tSlot]} ${shortY}`;
        const cur = byTertial.get(tIdx) || {
          xVal: tIdx,
          label: lbl,
          detail: `${TERTIAL_LABELS[tSlot]} ${y}`,
          km: 0,
          kwh: 0,
          count: 0,
        };
        cur.km += en.km;
        cur.kwh += en.kwh;
        cur.count += 1;
        byTertial.set(tIdx, cur);
      }

      const points = aggregateMap(byTertial, (a, b) => a[0] - b[0]);
      if (!points.length) {
        return {
          title: this._t("cons_trend_4m"),
          sub: this._t("no_longterm_data"),
          points: [],
          xMin: 0,
          xMax: 1,
          xTicks: [],
        };
      }

      const xMin = points[0].xVal;
      const xMax = points[points.length - 1].xVal;
      let xTicks = [];
      if (points.length <= 4) {
        xTicks = points.map((p) => ({ xVal: p.xVal, label: p.label }));
      } else {
        const midPt = points[Math.floor(points.length / 2)];
        xTicks = [
          { xVal: points[0].xVal, label: points[0].label },
          { xVal: midPt.xVal, label: midPt.label },
          { xVal: points[points.length - 1].xVal, label: points[points.length - 1].label },
        ];
      }

      return {
        title: this._t("cons_trend_4m"),
        sub: this._t("periods_4m_sub", {
          n: points.length,
          lbl: points.length === 1 ? this._t("period_one") : this._t("period_many"),
        }),
        points,
        xMin,
        xMax: xMax > xMin ? xMax : xMin + 1,
        xTicks,
      };
    }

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

        const tileUrl = this._config.map_tile_url || DEFAULT_TILE_URL;
        const tileAttr = this._config.map_tile_url
          ? "&copy; Map data"
          : 'Tiles &copy; <a href="https://www.esri.com/" target="_blank" rel="noopener">Esri</a>';
        this._tripTileLayer = L.tileLayer(tileUrl, {
          maxZoom: 19,
          crossOrigin: true,
          attribution: tileAttr,
        }).addTo(map);

        let lineCoords = rawTrack;
        const stepDists = [];
        for (let i = 1; i < rawTrack.length; i++) {
          stepDists.push(this._haversineMeters(rawTrack[i - 1], rawTrack[i]));
        }
        const sortedDists = [...stepDists].sort((a, b) => a - b);
        const medianStep = sortedDists.length ? sortedDists[Math.floor(sortedDists.length / 2)] : Infinity;
        const maxStep = sortedDists.length ? sortedDists[sortedDists.length - 1] : Infinity;
        // Nur hochfrequente GPS-Tracks (z. B. Freematics / Companion App) direkt zeichnen;
        // spärliche Zwischenpunkte (z. B. FordPass alle paar Minuten) als Wegpunkte an OSRM übergeben!
        const isExactTrack = rawTrack.length >= 15 && medianStep < 450 && maxStep < 1500;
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
          noteEl.textContent = this._t("route_exact_gps", { n: rawTrack.length });
        }

        const poly = L.polyline(lineCoords, {
          color: accent,
          weight: 4.5,
          opacity: 0.95,
          lineJoin: "round",
          lineCap: "round",
        }).addTo(map);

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

    /* ===============================================================
       COMET-EV SVG-GRAPHEN (MINI-SPARKLINE, BAR, SPLINE, LADEKURVE, DONUT)
       =============================================================== */
    _renderMiniSparkline(container, points) {
      if (!container) return;
      if (!points || points.length < 2) {
        container.innerHTML = "";
        return;
      }
      const W = 240;
      const H = 56;
      const padX = 4;
      const padY = 5;
      const plotW = W - padX * 2;
      const plotH = H - padY * 2;

      const coords = points.map((p, i) => ({
        x: padX + (i / (points.length - 1)) * plotW,
        y: padY + plotH - (Math.min(100, Math.max(0, p.value)) / 100) * plotH,
      }));

      let lineD = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
      for (let i = 0; i < coords.length - 1; i++) {
        const p0 = coords[Math.max(0, i - 1)];
        const p1 = coords[i];
        const p2 = coords[i + 1];
        const p3 = coords[Math.min(coords.length - 1, i + 2)];
        const cp1x = p1.x + (p2.x - p0.x) / 6;
        const cp1y = Math.min(padY + plotH, Math.max(padY, p1.y + (p2.y - p0.y) / 6));
        const cp2x = p2.x - (p3.x - p1.x) / 6;
        const cp2y = Math.min(padY + plotH, Math.max(padY, p2.y - (p3.y - p1.y) / 6));
        lineD += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
      }
      const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${(padY + plotH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(padY + plotH).toFixed(1)} Z`;
      const last = coords[coords.length - 1];

      container.innerHTML = `
        <svg class="mini-spark-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
          <defs>
            <linearGradient id="grad-mini-soc" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="0.34" />
              <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.01" />
            </linearGradient>
          </defs>
          <path d="${areaD}" fill="url(#grad-mini-soc)" />
          <path d="${lineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.4" stroke-linecap="round" />
          <circle cx="${last.x.toFixed(1)}" cy="${last.y.toFixed(1)}" r="3.2" fill="var(--ev-accent)" />
        </svg>
      `;
    }

    _renderMiniValueSparkline(container, values, gradId = "grad-mini-cons") {
      if (!container) return;
      const clean = (values || []).filter((v) => Number.isFinite(v));
      if (clean.length < 2) {
        container.innerHTML = "";
        return;
      }
      const W = 120;
      const H = 40;
      const padX = 4;
      const padY = 5;
      const plotW = W - padX * 2;
      const plotH = H - padY * 2;
      const minV = Math.min(...clean);
      const maxV = Math.max(...clean);
      const padSpan = Math.max(1.5, (maxV - minV) * 0.22);
      const lo = minV - padSpan;
      const hi = maxV + padSpan;
      const span = Math.max(1, hi - lo);

      const coords = clean.map((v, i) => ({
        x: padX + (i / (clean.length - 1)) * plotW,
        y: padY + plotH - ((v - lo) / span) * plotH,
      }));

      let lineD = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
      for (let i = 0; i < coords.length - 1; i++) {
        const p0 = coords[Math.max(0, i - 1)];
        const p1 = coords[i];
        const p2 = coords[i + 1];
        const p3 = coords[Math.min(coords.length - 1, i + 2)];
        const cp1x = p1.x + (p2.x - p0.x) / 6;
        const cp1y = Math.min(padY + plotH, Math.max(padY, p1.y + (p2.y - p0.y) / 6));
        const cp2x = p2.x - (p3.x - p1.x) / 6;
        const cp2y = Math.min(padY + plotH, Math.max(padY, p2.y - (p3.y - p1.y) / 6));
        lineD += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
      }
      const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${(padY + plotH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(padY + plotH).toFixed(1)} Z`;
      const last = coords[coords.length - 1];

      container.innerHTML = `
        <svg class="mini-spark-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
          <defs>
            <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="0.34" />
              <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.01" />
            </linearGradient>
          </defs>
          <path d="${areaD}" fill="url(#${gradId})" />
          <path d="${lineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.2" stroke-linecap="round" />
          <circle cx="${last.x.toFixed(1)}" cy="${last.y.toFixed(1)}" r="3" fill="var(--ev-accent)" />
        </svg>
      `;
    }

    _renderMiniWeekBars(container, days) {
      if (!container) return;
      const arr = Array.isArray(days) && days.length ? days.slice(-7) : [];
      if (!arr.length) {
        container.innerHTML = "";
        return;
      }
      const maxVal = Math.max(...arr.map((d) => Number(d.value) || 0), 1);
      let hiIdx = -1;
      for (let i = arr.length - 1; i >= 0; i--) {
        if ((Number(arr[i].value) || 0) > 0) {
          hiIdx = i;
          break;
        }
      }
      const W = 74;
      const H = 34;
      const count = arr.length;
      const gap = 3.5;
      const barW = (W - gap * (count - 1)) / count;
      const maxH = H - 4;

      const rects = arr
        .map((d, i) => {
          const val = Math.max(0, Number(d.value) || 0);
          const x = i * (barW + gap);
          const bh = val > 0 ? Math.max(7, Math.round((val / maxVal) * maxH)) : 4;
          const y = H - bh;
          const isHi = i === hiIdx;
          const fill = val <= 0 ? "var(--ev-track)" : isHi ? "var(--ev-accent)" : "var(--ev-bar-muted)";
          return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="${fill}" />`;
        })
        .join("");

      container.innerHTML = `<svg class="mini-bars-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${rects}</svg>`;
    }

    _renderPeriodConsumptionChart(container, series) {
      if (!container) return;
      const pts = series?.points || [];
      const unit = this._consumptionUnitLabel();
      const digits = this._consumptionDigits();

      if (!pts.length) {
        container.innerHTML = `<div class="empty-note">${this._t("no_cons_period")}</div>`;
        return;
      }

      if (pts.length === 1) {
        const p = pts[0];
        const W = 320;
        const H = 128;
        const padX = 18;
        const topPad = 34;
        const bottomPad = 24;
        const plotW = W - padX * 2;
        const plotH = H - topPad - bottomPad;
        const xSpan = Math.max(0.0001, (series.xMax ?? p.xVal + 1) - (series.xMin ?? p.xVal));
        const xRaw = padX + ((p.xVal - (series.xMin ?? p.xVal)) / xSpan) * plotW;
        const x = Number.isFinite(xRaw) && series.xMax > series.xMin ? Math.max(padX + 16, Math.min(W - padX - 16, xRaw)) : W / 2;
        const y = topPad + plotH * 0.45;
        const dVal = this._convDist(p.km);
        const valText = `${p.detail} · ${fmtNum(dVal, dVal >= 100 ? 0 : 1)} ${this._distUnit()} · ${fmtNum(p.value, digits)} ${unit}`;
        const pillW = Math.min(W - 8, Math.max(96, valText.length * 6.0 + 18));
        const pillX = Math.min(W - pillW - 4, Math.max(4, x - pillW / 2));

        const ticks =
          Array.isArray(series.xTicks) && series.xTicks.length
            ? series.xTicks.map((tk, idx) => {
                const tx = series.xTicks.length === 1
                  ? W / 2
                  : padX + ((tk.xVal - (series.xMin ?? tk.xVal)) / xSpan) * plotW;
                const anchor = series.xTicks.length === 1 ? "middle" : idx === 0 ? "start" : idx === series.xTicks.length - 1 ? "end" : "middle";
                return `<text x="${tx.toFixed(1)}" y="${H - 5}" text-anchor="${anchor}" font-size="10" font-weight="600" fill="var(--ev-muted)">${tk.label}</text>`;
              }).join("")
            : `<text x="${x.toFixed(1)}" y="${H - 5}" text-anchor="middle" font-size="10" font-weight="600" fill="var(--ev-muted)">${p.label}</text>`;

        container.innerHTML = `
          <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">
            <line x1="${padX}" y1="${y.toFixed(1)}" x2="${W - padX}" y2="${y.toFixed(1)}" stroke="var(--ev-accent)" stroke-width="1.6" stroke-dasharray="4 4" opacity="0.5" />
            <line x1="${x.toFixed(1)}" y1="25" x2="${x.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}" stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.65" />
            <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="6" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.5"
              style="filter:drop-shadow(0 0 6px color-mix(in srgb, var(--ev-accent) 55%, transparent))" />
            <rect x="${pillX.toFixed(1)}" y="2" width="${pillW.toFixed(1)}" height="22" rx="11" fill="var(--ev-accent)" />
            <text x="${(pillX + pillW / 2).toFixed(1)}" y="16.5" text-anchor="middle" font-size="10" font-weight="700" fill="var(--ev-accent-text)">${valText}</text>
            ${ticks}
          </svg>
        `;
        return;
      }

      this._renderSplineChart(
        container,
        pts,
        unit,
        this._activeConsTrendIdx,
        "grad-cons-trend",
        (ratio) => {
          this._activeConsTrendIdx = ratio;
        },
        null,
        null,
        digits,
        {
          xMin: series.xMin,
          xMax: series.xMax,
          xTicks: series.xTicks,
          showNodes: true,
          snapToPoints: true,
          formatPill: (ip) => {
            const nr = ip.nearest || pts[pts.length - 1];
            const dVal = Number.isFinite(nr.km) ? this._convDist(nr.km) : NaN;
            const kmStr = Number.isFinite(dVal) ? `${fmtNum(dVal, dVal >= 100 ? 0 : 1)} ${this._distUnit()}` : "";
            return [nr.detail || nr.label, kmStr, `${fmtNum(nr.value, digits)} ${unit}`].filter(Boolean).join(" · ");
          },
        }
      );
    }

    _renderBarChart(container, items, unit, activeIdx, onSelect) {
      if (!container) return;
      if (!items.length) {
        container.innerHTML = `<div class="empty-note">${this._t("no_period_data")}</div>`;
        return;
      }

      const maxVal = Math.max(...items.map((i) => i.value), 1);
      const selIdx =
        activeIdx != null && activeIdx >= 0 && activeIdx < items.length
          ? activeIdx
          : items.reduce((best, it, i) => (it.value >= items[best].value ? i : best), 0);

      const W = 320;
      const H = 136;
      const topPad = 34;
      const bottomPad = 24;
      const chartH = H - topPad - bottomPad;
      const count = items.length;
      const gap = count > 6 ? 8 : 12;
      const barW = Math.min(34, (W - 12 - gap * (count - 1)) / count);
      const totalW = count * barW + (count - 1) * gap;
      const startX = (W - totalW) / 2;

      const barsSvg = items
        .map((it, i) => {
          const x = startX + i * (barW + gap);
          const ratio = it.value / maxVal;
          const bh = Math.max(10, Math.round(ratio * chartH));
          const y = topPad + (chartH - bh);
          const isAct = i === selIdx;
          const cx = x + barW / 2;
          const valText = it.pillText || `${fmtNum(it.value, it.value >= 100 ? 0 : 1)} ${unit}`;
          const pillW = Math.max(54, valText.length * 6.6 + 16);
          const pillX = Math.min(W - pillW - 4, Math.max(4, cx - pillW / 2));

          return `
            <g class="chart-hit" data-idx="${i}" style="cursor:pointer;">
              <rect x="${x - 3}" y="0" width="${barW + 6}" height="${H}" fill="transparent" />
              ${
                isAct
                  ? `
                <line x1="${cx}" y1="24" x2="${cx}" y2="${y - 4}" stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.7" />
                <rect x="${pillX}" y="2" width="${pillW}" height="21" rx="10.5" fill="var(--ev-accent)" />
                <text x="${pillX + pillW / 2}" y="16" text-anchor="middle" font-size="10.2" font-weight="700" fill="var(--ev-accent-text)">${valText}</text>
              `
                  : ""
              }
              <rect x="${x}" y="${y}" width="${barW}" height="${bh}" rx="7"
                fill="${isAct ? "var(--ev-accent)" : "var(--ev-bar-muted)"}"
                ${isAct ? `style="filter:drop-shadow(0 0 8px color-mix(in srgb, var(--ev-accent) 45%, transparent))"` : ""} />
              <text x="${cx}" y="${H - 6}" text-anchor="middle" font-size="10.5" font-weight="${isAct ? "700" : "500"}"
                fill="${isAct ? "var(--ev-text)" : "var(--ev-muted)"}">${it.label}</text>
            </g>
          `;
        })
        .join("");

      container.innerHTML = `<svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">${barsSvg}</svg>`;
      container.querySelectorAll(".chart-hit").forEach((el) => {
        el.addEventListener("click", () => onSelect(Number(el.dataset.idx)));
      });
    }

    _evalCubicBezierAtX(seg, targetX) {
      const { p1, cp1, cp2, p2 } = seg;
      let lo = 0;
      let hi = 1;
      for (let iter = 0; iter < 12; iter++) {
        const mid = (lo + hi) / 2;
        const mt = 1 - mid;
        const bx =
          mt * mt * mt * p1.x +
          3 * mt * mt * mid * cp1.x +
          3 * mt * mid * mid * cp2.x +
          mid * mid * mid * p2.x;
        if (bx < targetX) lo = mid;
        else hi = mid;
      }
      const t = (lo + hi) / 2;
      const mt = 1 - t;
      const x =
        mt * mt * mt * p1.x +
        3 * mt * mt * t * cp1.x +
        3 * mt * t * t * cp2.x +
        t * t * t * p2.x;
      const y =
        mt * mt * mt * p1.y +
        3 * mt * mt * t * cp1.y +
        3 * mt * t * t * cp2.y +
        t * t * t * p2.y;
      return { t, x, y };
    }

    _renderSplineChart(
      container,
      points,
      unit,
      activePos,
      gradId,
      onSelect,
      fixedMin = null,
      fixedMax = null,
      digits = 1,
      opts = {}
    ) {
      if (!container) return;
      if (points.length < 2) {
        container.innerHTML = `<div class="empty-note">${this._t("too_few_points")}</div>`;
        return;
      }

      const W = 320;
      const H = 136;
      const padX = 18;
      const topPad = 34;
      const bottomPad = 24;
      const plotW = W - padX * 2;
      const plotH = H - topPad - bottomPad;

      const vals = points.map((p) => p.value);
      const minV = fixedMin !== null ? fixedMin : Math.min(...vals) * 0.85;
      const maxV = fixedMax !== null ? fixedMax : Math.max(...vals) * 1.12;
      const span = Math.max(1, maxV - minV);

      const hasXVal = points.every((p) => Number.isFinite(p.xVal));
      const xMin = hasXVal
        ? Number.isFinite(opts.xMin)
          ? opts.xMin
          : Math.min(...points.map((p) => p.xVal))
        : 0;
      const xMax = hasXVal
        ? Number.isFinite(opts.xMax)
          ? opts.xMax
          : Math.max(...points.map((p) => p.xVal))
        : points.length - 1;
      const xSpan = Math.max(0.0001, xMax - xMin);
      const xOf = (xv) => padX + ((xv - xMin) / xSpan) * plotW;

      const coords = points.map((p, i) => {
        const xv = hasXVal ? p.xVal : i;
        return {
          x: xOf(xv),
          y: topPad + plotH - ((p.value - minV) / span) * plotH,
          xVal: xv,
          ...p,
        };
      });

      const segs = [];
      let lineD = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
      for (let i = 0; i < coords.length - 1; i++) {
        const p0 = coords[Math.max(0, i - 1)];
        const p1 = coords[i];
        const p2 = coords[i + 1];
        const p3 = coords[Math.min(coords.length - 1, i + 2)];
        const cp1x = Math.min(p2.x, Math.max(p1.x, p1.x + (p2.x - p0.x) / 6));
        const cp1y = Math.min(topPad + plotH, Math.max(topPad, p1.y + (p2.y - p0.y) / 6));
        const cp2x = Math.min(p2.x, Math.max(p1.x, p2.x - (p3.x - p1.x) / 6));
        const cp2y = Math.min(topPad + plotH, Math.max(topPad, p2.y - (p3.y - p1.y) / 6));
        lineD += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
        segs.push({ p1, cp1: { x: cp1x, y: cp1y }, cp2: { x: cp2x, y: cp2y }, p2 });
      }
      const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${topPad + plotH} L ${coords[0].x.toFixed(1)} ${topPad + plotH} Z`;

      const ticks =
        Array.isArray(opts.xTicks) && opts.xTicks.length
          ? opts.xTicks.map((tk) => ({ x: xOf(tk.xVal), label: tk.label }))
          : [
              { x: coords[0].x, label: coords[0].label },
              { x: coords[Math.floor(coords.length / 2)].x, label: coords[Math.floor(coords.length / 2)].label },
              { x: coords[coords.length - 1].x, label: coords[coords.length - 1].label },
            ];

      const ticksSvg = ticks
        .map((tk, idx) => {
          const anchor = idx === 0 ? "start" : idx === ticks.length - 1 ? "end" : "middle";
          return `<text x="${tk.x.toFixed(1)}" y="${H - 5}" text-anchor="${anchor}" font-size="10" font-weight="600" fill="var(--ev-muted)">${tk.label}</text>`;
        })
        .join("");

      container.innerHTML = `
        <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" style="touch-action:none;user-select:none;-webkit-user-select:none;">
          <defs>
            <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="0.34" />
              <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.01" />
            </linearGradient>
          </defs>
          <path d="${areaD}" fill="url(#${gradId})" />
          <path d="${lineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.8" stroke-linecap="round"
            style="filter:drop-shadow(0 0 6px color-mix(in srgb, var(--ev-accent) 45%, transparent))" />
          ${
            opts.showNodes
              ? coords
                  .map(
                    (c) =>
                      `<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="3.1" fill="var(--ev-tile-bg)" stroke="var(--ev-accent)" stroke-width="2" />`
                  )
                  .join("")
              : ""
          }
          <line class="sc-line" x1="0" y1="25" x2="0" y2="${(topPad + plotH).toFixed(1)}"
            stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.65" />
          <circle class="sc-dot" cx="0" cy="0" r="5.5" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.4" />
          <rect class="sc-pill" x="4" y="2" width="120" height="22" rx="11" fill="var(--ev-accent)" />
          <text class="sc-text" x="64" y="16.5" text-anchor="middle" font-size="10" font-weight="700" fill="var(--ev-accent-text)"></text>
          ${ticksSvg}
          <rect class="sc-zone" x="0" y="0" width="${W}" height="${H}" fill="transparent" style="cursor:ew-resize;touch-action:none;" />
        </svg>
      `;

      const svg = container.querySelector("svg");
      const lineEl = svg.querySelector(".sc-line");
      const dotEl = svg.querySelector(".sc-dot");
      const pillEl = svg.querySelector(".sc-pill");
      const textEl = svg.querySelector(".sc-text");
      const zoneEl = svg.querySelector(".sc-zone");

      const minDrawX = coords[0].x;
      const maxDrawX = coords[coords.length - 1].x;

      const updateAtX = (rawX, emit = false) => {
        const targetX = Math.max(minDrawX, Math.min(maxDrawX, rawX));
        let x, y, interp;

        if (opts.snapToPoints) {
          let nearestPt = coords[0];
          let bestDist = Infinity;
          for (const c of coords) {
            const d = Math.abs(c.x - targetX);
            if (d < bestDist) {
              bestDist = d;
              nearestPt = c;
            }
          }
          x = nearestPt.x;
          y = nearestPt.y;
          interp = {
            x,
            y,
            t: 0,
            xVal: nearestPt.xVal,
            value: nearestPt.value,
            kmMark: nearestPt.kmMark ?? null,
            socSub: nearestPt.socSub ?? null,
            speedKmh: nearestPt.speedKmh ?? null,
            ts: nearestPt.ts ?? null,
            nearest: nearestPt,
          };
        } else {
          let seg = segs[segs.length - 1];
          for (let i = 0; i < segs.length; i++) {
            if (targetX <= segs[i].p2.x || i === segs.length - 1) {
              seg = segs[i];
              break;
            }
          }
          const bez = this._evalCubicBezierAtX(seg, targetX);
          const t = bez.t;
          x = bez.x;
          y = bez.y;
          const a = seg.p1;
          const b = seg.p2;
          const lerp = (v0, v1) => (Number.isFinite(v0) && Number.isFinite(v1) ? v0 + t * (v1 - v0) : null);

          // Compute Y-value directly from the smooth curve's y coordinate so dot & displayed value always agree
          const curveVal = minV + ((topPad + plotH - y) / plotH) * span;
          interp = {
            x,
            y,
            t,
            xVal: lerp(a.xVal, b.xVal) ?? a.xVal,
            value: curveVal,
            kmMark: lerp(a.kmMark, b.kmMark),
            socSub: lerp(a.socSub, b.socSub),
            speedKmh: lerp(a.speedKmh, b.speedKmh),
            ts: lerp(a.ts, b.ts),
            nearest: t < 0.5 ? a : b,
          };
        }

        let valText = "";
        if (typeof opts.formatPill === "function") {
          valText = opts.formatPill(interp);
        } else if (Number.isFinite(interp.ts)) {
          const tsLbl = opts.tsFormat === "date_time" ? `${toDDMM(interp.ts)} · ${toHHMM(interp.ts)}` : this._t("time_oclock", { t: toHHMM(interp.ts) });
          valText = `${tsLbl} · ${fmtNum(interp.value, digits)} ${unit}`;
        } else {
          const nr = interp.nearest;
          valText = nr.detail
            ? `${nr.detail} · ${fmtNum(interp.value, digits)} ${unit}`
            : `${fmtNum(interp.value, digits)} ${unit}`;
        }

        const pillW = Math.min(W - 8, Math.max(70, valText.length * 6.0 + 18));
        const pillX = Math.min(W - pillW - 4, Math.max(4, x - pillW / 2));

        lineEl.setAttribute("x1", x.toFixed(1));
        lineEl.setAttribute("x2", x.toFixed(1));
        dotEl.setAttribute("cx", x.toFixed(1));
        dotEl.setAttribute("cy", y.toFixed(1));
        pillEl.setAttribute("x", pillX.toFixed(1));
        pillEl.setAttribute("width", pillW.toFixed(1));
        textEl.setAttribute("x", (pillX + pillW / 2).toFixed(1));
        textEl.textContent = valText;

        if (emit && typeof onSelect === "function") {
          const ratio = maxDrawX > minDrawX ? (x - minDrawX) / (maxDrawX - minDrawX) : 1;
          onSelect(ratio);
        }
      };

      const clientToSvgX = (clientX) => {
        const rect = svg.getBoundingClientRect();
        if (!rect.width) return maxDrawX;
        return ((clientX - rect.left) / rect.width) * W;
      };

      let dragging = false;
      zoneEl.addEventListener("pointerdown", (e) => {
        dragging = true;
        if (zoneEl.setPointerCapture) {
          try { zoneEl.setPointerCapture(e.pointerId); } catch {}
        }
        updateAtX(clientToSvgX(e.clientX), true);
      });
      zoneEl.addEventListener("pointermove", (e) => {
        if (!dragging && e.pointerType !== "mouse") return;
        if (dragging || e.buttons === 1) {
          updateAtX(clientToSvgX(e.clientX), true);
        }
      });
      const stopDrag = (e) => {
        if (!dragging) return;
        dragging = false;
        if (zoneEl.releasePointerCapture) {
          try { zoneEl.releasePointerCapture(e.pointerId); } catch {}
        }
      };
      zoneEl.addEventListener("pointerup", stopDrag);
      zoneEl.addEventListener("pointercancel", stopDrag);

      // Initial marker placement (supports both normalized 0..1 ratio and legacy integer index)
      let initX = maxDrawX;
      if (typeof activePos === "number" && Number.isFinite(activePos)) {
        if (activePos >= 0 && activePos <= 1) {
          initX = minDrawX + activePos * (maxDrawX - minDrawX);
        } else if (activePos > 1 && activePos < coords.length) {
          initX = coords[Math.round(activePos)].x;
        }
      }
      updateAtX(initX, false);
    }

    _renderChargeCurveChart(container, charge, axisMode, activePos, onSelect) {
      if (!container || !charge) return;
      const pts = Array.isArray(charge.curve) ? charge.curve : [];
      if (pts.length < 2) {
        container.innerHTML = `<div class="empty-note">${this._t("too_few_charge_pts")}</div>`;
        return;
      }

      const W = 340;
      const H = 186;
      const padL = 40;
      const padR = 14;
      const topPad = 32;
      const bottomPad = 28;
      const plotW = W - padL - padR;
      const plotH = H - topPad - bottomPad;

      const minSocPt = Math.min(...pts.map((p) => p.soc));
      const maxSocPt = Math.max(...pts.map((p) => p.soc));
      let xMin = 0;
      let xMax = 100;
      if (axisMode === "session") {
        xMin = Number.isFinite(charge.socStart) ? Math.min(charge.socStart, minSocPt) : minSocPt;
        xMax = Number.isFinite(charge.socEnd) ? Math.max(charge.socEnd, maxSocPt) : maxSocPt;
        if (xMax - xMin < 4) {
          xMin = Math.max(0, xMin - 5);
          xMax = Math.min(100, xMax + 5);
        }
      }

      const rawMaxKw = Math.max(...pts.map((p) => p.kw), charge.peakKw || 0, 5);
      const yStep = rawMaxKw <= 15 ? 5 : rawMaxKw <= 60 ? 20 : rawMaxKw <= 160 ? 50 : 100;
      const yMax = Math.ceil((rawMaxKw * 1.12) / yStep) * yStep;

      const xPos = (soc) => padL + ((soc - xMin) / Math.max(1, xMax - xMin)) * plotW;
      const yPos = (kw) => topPad + plotH - (Math.max(0, kw) / yMax) * plotH;

      const coords = pts.map((p) => ({ x: xPos(p.soc), y: yPos(p.kw), soc: p.soc, kw: p.kw }));

      const segs = [];
      let lineD = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
      for (let i = 0; i < coords.length - 1; i++) {
        const p0 = coords[Math.max(0, i - 1)];
        const p1 = coords[i];
        const p2 = coords[i + 1];
        const p3 = coords[Math.min(coords.length - 1, i + 2)];
        const cp1x = Math.min(p2.x, Math.max(p1.x, p1.x + (p2.x - p0.x) / 6));
        const cp1y = Math.min(topPad + plotH, Math.max(topPad, p1.y + (p2.y - p0.y) / 6));
        const cp2x = Math.min(p2.x, Math.max(p1.x, p2.x - (p3.x - p1.x) / 6));
        const cp2y = Math.min(topPad + plotH, Math.max(topPad, p2.y - (p3.y - p1.y) / 6));
        lineD += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
        segs.push({ p1, cp1: { x: cp1x, y: cp1y }, cp2: { x: cp2x, y: cp2y }, p2 });
      }
      const areaD = `${lineD} L ${coords[coords.length - 1].x.toFixed(1)} ${(topPad + plotH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(topPad + plotH).toFixed(1)} Z`;

      const yGridSvg = [0, yMax / 2, yMax]
        .map((v) => {
          const y = yPos(v);
          return `
            <line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="var(--ev-border)" stroke-width="1" />
            <text x="${padL - 6}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" font-size="9.5" font-weight="600" fill="var(--ev-muted)">${Math.round(v)}</text>
          `;
        })
        .join("");

      const xTicks =
        axisMode === "full"
          ? [0, 25, 50, 75, 100]
          : [xMin, Math.round((xMin + xMax) / 2), xMax];
      const xGridSvg = xTicks
        .map((s) => {
          const x = xPos(s);
          return `
            <line x1="${x.toFixed(1)}" y1="${topPad}" x2="${x.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}" stroke="var(--ev-border)" stroke-width="1" stroke-dasharray="2 3" opacity="0.6" />
            <text x="${x.toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="10" font-weight="600" fill="var(--ev-muted)">${s} %</text>
          `;
        })
        .join("");

      const avgY = charge.avgKw > 0 ? yPos(charge.avgKw) : null;
      const avgLineSvg =
        avgY !== null
          ? `<line x1="${padL}" y1="${avgY.toFixed(1)}" x2="${W - padR}" y2="${avgY.toFixed(1)}" stroke="var(--ev-climate)" stroke-width="1.3" stroke-dasharray="4 3" opacity="0.85" />
             <text x="${W - padR - 2}" y="${(avgY - 4).toFixed(1)}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-climate)">Ø ${fmtNum(charge.avgKw, 1)} kW</text>`
          : "";

      container.innerHTML = `
        <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" style="touch-action:none;user-select:none;-webkit-user-select:none;">
          <defs>
            <linearGradient id="grad-charge-curve" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="0.38" />
              <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.02" />
            </linearGradient>
          </defs>
          <text x="${padL - 6}" y="${topPad - 10}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-muted)">kW</text>
          ${yGridSvg}
          ${xGridSvg}
          <path d="${areaD}" fill="url(#grad-charge-curve)" />
          <path d="${lineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.8" stroke-linecap="round"
            style="filter:drop-shadow(0 0 6px color-mix(in srgb, var(--ev-accent) 45%, transparent))" />
          ${avgLineSvg}
          <line class="sc-line" x1="0" y1="24" x2="0" y2="${(topPad + plotH).toFixed(1)}"
            stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.65" />
          <circle class="sc-dot" cx="0" cy="0" r="5.5" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.4" />
          <rect class="sc-pill" x="${padL}" y="2" width="100" height="21" rx="10.5" fill="var(--ev-accent)" />
          <text class="sc-text" x="${padL + 50}" y="16" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ev-accent-text)"></text>
          <rect class="sc-zone" x="0" y="0" width="${W}" height="${H}" fill="transparent" style="cursor:ew-resize;touch-action:none;" />
        </svg>
      `;

      const svg = container.querySelector("svg");
      const lineEl = svg.querySelector(".sc-line");
      const dotEl = svg.querySelector(".sc-dot");
      const pillEl = svg.querySelector(".sc-pill");
      const textEl = svg.querySelector(".sc-text");
      const zoneEl = svg.querySelector(".sc-zone");

      const minDrawX = coords[0].x;
      const maxDrawX = coords[coords.length - 1].x;

      const updateAtX = (rawX, emit = false) => {
        const targetX = Math.max(minDrawX, Math.min(maxDrawX, rawX));
        let seg = segs[segs.length - 1];
        for (let i = 0; i < segs.length; i++) {
          if (targetX <= segs[i].p2.x || i === segs.length - 1) {
            seg = segs[i];
            break;
          }
        }
        const { x, y } = this._evalCubicBezierAtX(seg, targetX);
        const socVal = xMin + ((x - padL) / plotW) * Math.max(1, xMax - xMin);
        const kwVal = Math.max(0, ((topPad + plotH - y) / plotH) * yMax);
        const pillText = `${Math.round(socVal)} % · ${fmtNum(kwVal, 1)} kW`;
        const pillW = Math.max(88, pillText.length * 6.8 + 16);
        const pillX = Math.min(W - pillW - 4, Math.max(padL, x - pillW / 2));

        lineEl.setAttribute("x1", x.toFixed(1));
        lineEl.setAttribute("x2", x.toFixed(1));
        dotEl.setAttribute("cx", x.toFixed(1));
        dotEl.setAttribute("cy", y.toFixed(1));
        pillEl.setAttribute("x", pillX.toFixed(1));
        pillEl.setAttribute("width", pillW.toFixed(1));
        textEl.setAttribute("x", (pillX + pillW / 2).toFixed(1));
        textEl.textContent = pillText;

        if (emit && typeof onSelect === "function") {
          const ratio = maxDrawX > minDrawX ? (x - minDrawX) / (maxDrawX - minDrawX) : 0;
          onSelect(ratio);
        }
      };

      const clientToSvgX = (clientX) => {
        const rect = svg.getBoundingClientRect();
        if (!rect.width) return minDrawX;
        return ((clientX - rect.left) / rect.width) * W;
      };

      let dragging = false;
      zoneEl.addEventListener("pointerdown", (e) => {
        dragging = true;
        if (zoneEl.setPointerCapture) {
          try { zoneEl.setPointerCapture(e.pointerId); } catch {}
        }
        updateAtX(clientToSvgX(e.clientX), true);
      });
      zoneEl.addEventListener("pointermove", (e) => {
        if (!dragging && e.pointerType !== "mouse") return;
        if (dragging || e.buttons === 1) {
          updateAtX(clientToSvgX(e.clientX), true);
        }
      });
      const stopDrag = (e) => {
        if (!dragging) return;
        dragging = false;
        if (zoneEl.releasePointerCapture) {
          try { zoneEl.releasePointerCapture(e.pointerId); } catch {}
        }
      };
      zoneEl.addEventListener("pointerup", stopDrag);
      zoneEl.addEventListener("pointercancel", stopDrag);

      const peakIdx = coords.reduce((best, c, i) => (c.kw > coords[best].kw ? i : best), 0);
      let initX = coords[peakIdx].x;
      if (typeof activePos === "number" && Number.isFinite(activePos)) {
        if (activePos >= 0 && activePos <= 1) {
          initX = minDrawX + activePos * (maxDrawX - minDrawX);
        } else if (activePos > 1 && activePos < coords.length) {
          initX = coords[Math.round(activePos)].x;
        }
      }
      updateAtX(initX, false);
    }

    _getLastConsumptionInfo() {
      const sum = this._computeStatsSummary();
      const validTrips = (this._trips || []).filter(
        (t) => Number.isFinite(t?.consumption) && t.consumption >= 6 && t.consumption <= 55
      );
      const preferred = validTrips.find((t) => (Number(t.km) || 0) >= 2) || validTrips[0] || null;
      if (preferred) {
        const routeLbl = preferred.from ? `${preferred.from} → ${preferred.to}` : preferred.to || "";
        return {
          value: preferred.consumption,
          source: "last_trip",
          routeLabel: routeLbl,
          km: preferred.km,
        };
      }
      return {
        value: sum.avgCons > 0 ? sum.avgCons : 17.2,
        source: "avg",
        routeLabel: "",
        km: 0,
      };
    }

    _updateLiveChargeTracker(isCharging, soc, kwNum) {
      if (!isCharging) {
        this._liveChargeSession = null;
        this._activeLiveCurvePos = null;
        return;
      }
      const nowTs = Date.now();
      if (!this._liveChargeSession) {
        this._liveChargeSession = {
          startTs: nowTs,
          startSoc: soc,
          curve: kwNum > 0.3 ? [{ soc, kw: Math.round(kwNum * 10) / 10 }] : [],
          kws: kwNum > 0.3 ? [Math.round(kwNum * 10) / 10] : [],
          lastSampleTs: nowTs,
        };
        return;
      }
      const sess = this._liveChargeSession;
      if (soc < sess.startSoc) {
        sess.startSoc = soc;
      }
      if (kwNum > 0.3) {
        const kwRounded = Math.round(kwNum * 10) / 10;
        const lastKw = sess.kws.length ? sess.kws[sess.kws.length - 1] : null;
        if (lastKw === null || Math.abs(lastKw - kwRounded) >= 0.2 || nowTs - sess.lastSampleTs >= 15000) {
          sess.kws.push(kwRounded);
          if (sess.kws.length > 600) sess.kws.shift();
          sess.lastSampleTs = nowTs;
        }
        const existing = sess.curve.find((p) => p.soc === soc);
        if (existing) {
          existing.kw = kwRounded;
        } else {
          sess.curve.push({ soc, kw: kwRounded });
          sess.curve.sort((a, b) => a.soc - b.soc);
        }
      }
    }

    _extractOngoingChargeFromHaHistory(curSoc, curKw) {
      const socPts = this._haSocPts || [];
      if (socPts.length < 2) return null;
      const nowTs = Date.now();
      let startIdx = socPts.length - 1;
      for (let i = socPts.length - 1; i >= 1; i--) {
        const cur = socPts[i];
        const prev = socPts[i - 1];
        const dtMin = (cur.ts - prev.ts) / 60000;
        if (dtMin > 40) break;
        if (cur.val >= prev.val) {
          startIdx = i - 1;
        } else {
          break;
        }
      }
      const p0 = socPts[startIdx];
      if (!p0 || nowTs - p0.ts > 36 * 3600000) return null;
      const startSoc = Math.min(curSoc, Math.round(p0.val));
      const powerPts = (this._haPowerPts || []).filter((p) => p.ts >= p0.ts - 120000 && p.val > 0.3);
      const buckets = new Map();
      let peakKw = curKw > 0.3 ? curKw : 0;
      for (const pp of powerPts) {
        const s = this._interpValue(socPts, pp.ts, 20 * 60000);
        if (s == null) continue;
        const sInt = Math.max(startSoc, Math.min(curSoc, Math.round(s)));
        const arr = buckets.get(sInt) || [];
        arr.push(pp.val);
        buckets.set(sInt, arr);
        if (pp.val > peakKw) peakKw = pp.val;
      }
      const curve = Array.from(buckets.entries())
        .sort((a, b) => a[0] - b[0])
        .map(([s, vals]) => ({
          soc: s,
          kw: Math.round((vals.reduce((a, b) => a + b, 0) / vals.length) * 10) / 10,
        }));
      const avgKw = powerPts.length
        ? powerPts.reduce((sum, p) => sum + p.val, 0) / powerPts.length
        : curKw;
      return {
        startTs: p0.ts,
        socStart: startSoc,
        peakKw: Math.round(peakKw * 10) / 10,
        avgKw: Math.round(avgKw * 10) / 10,
        curve,
      };
    }

    _buildDcTaperingModel() {
      const defaultPts = [
        [0, 1.0], [30, 1.0], [35, 0.96], [45, 0.86],
        [55, 0.72], [65, 0.58], [75, 0.48], [80, 0.42],
        [85, 0.34], [90, 0.25], [95, 0.16], [100, 0.10],
      ];

      const interpPts = (pts, soc) => {
        if (soc <= pts[0][0]) return pts[0][1];
        if (soc >= pts[pts.length - 1][0]) return pts[pts.length - 1][1];
        for (let i = 0; i < pts.length - 1; i++) {
          const [s0, v0] = pts[i];
          const [s1, v1] = pts[i + 1];
          if (soc >= s0 && soc <= s1) {
            const frac = (soc - s0) / Math.max(0.01, s1 - s0);
            return v0 + frac * (v1 - v0);
          }
        }
        return pts[pts.length - 1][1];
      };

      const allDc = (this._charges || []).filter(
        (c) => c?.type === "DC" && Array.isArray(c.curve) && c.curve.length >= 3
      );
      const measuredDc = allDc.filter((c) => !c.curveEstimated);
      const sourceDc = measuredDc.length >= 1 ? measuredDc : allDc;

      const buckets = new Map();
      for (const chg of sourceDc) {
        const peak = Math.max(
          ...chg.curve.map((p) => Number(p.kw) || 0),
          Number(chg.peakKw) || 0
        );
        if (peak < 24) continue;
        for (const pt of chg.curve) {
          const ps = Number(pt?.soc);
          const pk = Number(pt?.kw);
          if (!Number.isFinite(ps) || !Number.isFinite(pk) || pk <= 0.5) continue;
          const b = Math.max(0, Math.min(100, Math.round(ps / 5) * 5));
          const arr = buckets.get(b) || [];
          arr.push(Math.min(1.0, Math.max(0.08, pk / peak)));
          buckets.set(b, arr);
        }
      }

      let modelPts = defaultPts;
      const usedHistory = buckets.size >= 3 && sourceDc.length >= 1;
      if (usedHistory) {
        modelPts = [];
        for (let b = 0; b <= 100; b += 5) {
          const arr = buckets.get(b);
          if (arr && arr.length) {
            const avgRatio = arr.reduce((a, v) => a + v, 0) / arr.length;
            modelPts.push([b, avgRatio]);
          } else {
            modelPts.push([b, interpPts(defaultPts, b)]);
          }
        }
        // Monoton nicht-steigend ab 30 % SoC glätten
        for (let i = 1; i < modelPts.length; i++) {
          if (modelPts[i][0] > 30 && modelPts[i][1] > modelPts[i - 1][1]) {
            modelPts[i][1] = modelPts[i - 1][1];
          }
        }
      }

      return {
        refRatioAt: (s) => Math.max(0.08, interpPts(modelPts, s)),
        histCount: usedHistory ? sourceDc.length : 0,
        usedHistory,
      };
    }

    _estimateRemainingChargeTime(soc, target, currentKw, avgKw, cap, isDc) {
      const effKw = currentKw > 0.5 ? currentKw : avgKw;
      if (soc >= target) {
        return {
          mins: 0,
          linearMins: 0,
          taperingApplied: false,
          deltaMins: 0,
          forecastCurve: [],
          histCount: 0,
          usedHistory: false,
        };
      }
      if (effKw <= 0.5) {
        return {
          mins: null,
          linearMins: null,
          taperingApplied: false,
          deltaMins: 0,
          forecastCurve: [],
          histCount: 0,
          usedHistory: false,
        };
      }

      const kwhNeeded = ((target - soc) / 100) * cap;
      const linearMins = (kwhNeeded / effKw) * 60;

      if (!isDc || !this._dcTaperingEnabled) {
        return {
          mins: linearMins,
          linearMins,
          taperingApplied: false,
          deltaMins: 0,
          forecastCurve: [],
          histCount: 0,
          usedHistory: false,
        };
      }

      const model = this._buildDcTaperingModel();
      const refAtCur = model.refRatioAt(soc);
      const scale = effKw / refAtCur;
      const minFloorKw = Math.max(8, effKw * 0.08);

      let totalMins = 0;
      const forecastCurve = [{ soc, kw: Math.round(effKw * 10) / 10 }];
      let prevKw = effKw;

      for (let s = soc; s < target; s++) {
        const sMid = s + 0.5;
        let estKw = model.refRatioAt(sMid) * scale;
        estKw = Math.min(prevKw, Math.max(minFloorKw, estKw));
        prevKw = estKw;
        const kwhStep = (1 / 100) * cap;
        totalMins += (kwhStep / estKw) * 60;

        const nextS = s + 1;
        if (nextS === target || (nextS - soc) % 4 === 0) {
          forecastCurve.push({ soc: nextS, kw: Math.round(estKw * 10) / 10 });
        }
      }

      return {
        mins: totalMins,
        linearMins,
        taperingApplied: true,
        deltaMins: Math.max(0, Math.round(totalMins - linearMins)),
        forecastCurve,
        histCount: model.histCount,
        usedHistory: model.usedHistory,
      };
    }

    _getActiveChargeData() {
      if (!this._isCharging()) return null;
      const c = this._config;
      const socId = this._eff("soc_entity");
      const limitId = this._eff("charge_limit_entity");
      const soc = Math.min(100, Math.max(0, Math.round(this._getNumber(socId, 0))));
      const cap = this._getCapacityKwh();
      const kwNum = Math.max(0, this._getPowerKw());
      const limitNum = this._getNumber(limitId, null);
      const effLimit = this._snapLimit(limitNum !== null ? limitNum : this._localChargeLimit);
      const target = limitNum !== null && limitNum > soc ? Math.round(limitNum) : effLimit > soc ? effLimit : soc < 80 ? 80 : 100;

      const intAct = this._integrationActiveCharge;
      const haAct = this._extractOngoingChargeFromHaHistory(soc, kwNum);
      const memAct = this._liveChargeSession;

      let startSoc = soc;
      let startTs = Date.now();
      const pointMap = new Map();
      const peakCandidates = [];
      const avgCandidates = [];

      const absorb = (src) => {
        if (!src) return;
        const s0 = Number(src.socStart ?? src.startSoc ?? src.start_soc);
        if (Number.isFinite(s0) && s0 >= 0 && s0 <= soc) {
          startSoc = Math.min(startSoc, Math.round(s0));
        }
        const ts0 = Number(src.start_ts ?? src.startTs);
        if (Number.isFinite(ts0) && ts0 > 0) {
          startTs = Math.min(startTs, ts0);
        }
        if (Array.isArray(src.curve)) {
          for (const pt of src.curve) {
            const ps = Math.round(Number(pt?.soc));
            const pk = Number(pt?.kw);
            if (Number.isFinite(ps) && Number.isFinite(pk) && pk > 0.2 && ps <= soc) {
              pointMap.set(ps, Math.round(pk * 10) / 10);
              peakCandidates.push(pk);
            }
          }
        }
        if (Number.isFinite(Number(src.peakKw)) && Number(src.peakKw) > 0) peakCandidates.push(Number(src.peakKw));
        if (Number.isFinite(Number(src.avgKw)) && Number(src.avgKw) > 0) avgCandidates.push(Number(src.avgKw));
      };

      absorb(haAct);
      absorb(intAct);
      absorb(memAct);

      if (kwNum > 0.2) {
        pointMap.set(soc, Math.round(kwNum * 10) / 10);
        peakCandidates.push(kwNum);
      }

      const curve = Array.from(pointMap.entries())
        .sort((a, b) => a[0] - b[0])
        .map(([s, k]) => ({ soc: s, kw: k }));
      if (curve.length) {
        startSoc = Math.min(startSoc, curve[0].soc);
      }

      const peakKw = peakCandidates.length ? Math.round(Math.max(...peakCandidates) * 10) / 10 : Math.round(kwNum * 10) / 10;
      let avgKw = kwNum;
      if (curve.length >= 2) {
        avgKw = curve.reduce((s, p) => s + p.kw, 0) / curve.length;
      } else if (avgCandidates.length) {
        avgKw = avgCandidates[0];
      } else if (memAct?.kws?.length) {
        avgKw = memAct.kws.reduce((s, v) => s + v, 0) / memAct.kws.length;
      }
      avgKw = Math.round(avgKw * 10) / 10;

      const addedSoc = Math.max(0, soc - startSoc);
      const addedKwh = Math.round(((addedSoc / 100) * cap) * 10) / 10;

      const type = Math.max(peakKw, kwNum) >= 24 ? "DC" : "AC";
      const isDc = type === "DC";
      const est = this._estimateRemainingChargeTime(soc, target, kwNum, avgKw, cap, isDc);

      const timeEntity = target === 80 ? c.time_to_80_entity : target === 100 ? c.time_to_100_entity : null;
      const sensorMins = this._getNumber(timeEntity, null);
      let minsRemaining = est.mins;
      if (sensorMins !== null && (!isDc || !this._dcTaperingEnabled)) {
        minsRemaining = sensorMins;
      }

      const etaDate = minsRemaining !== null && minsRemaining > 0 ? new Date(Date.now() + minsRemaining * 60000) : null;
      const etaTimeStr =
        soc >= target
          ? this._t("target_reached")
          : etaDate
          ? this._t("time_oclock", { t: toHHMM(etaDate) })
          : "–";

      const consInfo = this._getLastConsumptionInfo();
      const refCons = Math.max(6, consInfo.value);
      const addedKm = Math.round(((addedKwh / refCons) * 100) * 10) / 10;
      const kmPerHour = Math.round((kwNum / refCons) * 100);
      const kmPerMin = Math.round((kmPerHour / 60) * 10) / 10;

      const liveIsHome = Boolean(intAct?.isHome);
      const livePricePerKwh =
        intAct?.livePricePerKwh != null && Number.isFinite(Number(intAct.livePricePerKwh))
          ? Number(intAct.livePricePerKwh)
          : null;
      const liveCost =
        intAct?.liveCost != null && Number.isFinite(Number(intAct.liveCost))
          ? Number(intAct.liveCost)
          : null;

      return {
        startTs,
        startTimeStr: toHHMM(startTs),
        isHome: liveIsHome,
        livePricePerKwh,
        liveCost,
        socStart: startSoc,
        socCurrent: soc,
        target,
        currentKw: Math.round(kwNum * 10) / 10,
        peakKw,
        avgKw,
        addedSoc,
        addedKwh,
        addedKm,
        kmPerHour,
        kmPerMin,
        minsRemaining: minsRemaining !== null ? Math.max(0, Math.round(minsRemaining)) : null,
        linearMins: est.linearMins !== null ? Math.max(0, Math.round(est.linearMins)) : null,
        taperingApplied: est.taperingApplied,
        deltaMins: est.deltaMins,
        forecastCurve: est.forecastCurve,
        taperingHistCount: est.histCount,
        taperingUsedHistory: est.usedHistory,
        etaTimeStr,
        type,
        consInfo,
        curve,
      };
    }

    _renderLiveChargeCurveChart(container, live, activePos, onSelect) {
      if (!container || !live) return;
      const pts = Array.isArray(live.curve) ? live.curve : [];
      if (!pts.length) {
        container.innerHTML = `<div class="empty-note">${this._t("waiting_live_pts")}</div>`;
        return;
      }

      const W = 340;
      const H = 186;
      const padL = 40;
      const padR = 14;
      const topPad = 32;
      const bottomPad = 28;
      const plotW = W - padL - padR;
      const plotH = H - topPad - bottomPad;

      const xMin = Math.min(live.socStart, pts[0].soc);
      const xMax = Math.max(live.target, live.socCurrent + 2, xMin + 10);
      const rawMaxKw = Math.max(...pts.map((p) => p.kw), live.peakKw || 0, live.currentKw || 0, 5);
      const yStep = rawMaxKw <= 15 ? 5 : rawMaxKw <= 60 ? 20 : rawMaxKw <= 160 ? 50 : 100;
      const yMax = Math.ceil((rawMaxKw * 1.14) / yStep) * yStep;

      const xPos = (s) => padL + ((s - xMin) / Math.max(1, xMax - xMin)) * plotW;
      const yPos = (k) => topPad + plotH - (Math.max(0, k) / yMax) * plotH;

      const coords = pts.map((p) => ({ x: xPos(p.soc), y: yPos(p.kw), soc: p.soc, kw: p.kw }));
      const lastPt = coords[coords.length - 1];

      const yGridSvg = [0, yMax / 2, yMax]
        .map((v) => {
          const y = yPos(v);
          return `
            <line x1="${padL}" y1="${y.toFixed(1)}" x2="${W - padR}" y2="${y.toFixed(1)}" stroke="var(--ev-border)" stroke-width="1" />
            <text x="${padL - 6}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" font-size="9.5" font-weight="600" fill="var(--ev-muted)">${Math.round(v)}</text>
          `;
        })
        .join("");

      const xTicksRaw = [xMin, Math.round((xMin + xMax) / 2), xMax];
      const xGridSvg = xTicksRaw
        .map((s, idx) => {
          const x = xPos(s);
          const anchor = idx === 0 ? "start" : idx === xTicksRaw.length - 1 ? "end" : "middle";
          return `
            <line x1="${x.toFixed(1)}" y1="${topPad}" x2="${x.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}" stroke="var(--ev-border)" stroke-width="1" stroke-dasharray="2 3" opacity="0.6" />
            <text x="${x.toFixed(1)}" y="${H - 8}" text-anchor="${anchor}" font-size="10" font-weight="600" fill="var(--ev-muted)">${s} %</text>
          `;
        })
        .join("");

      const targetX = xPos(live.target);
      const showTargetLine = live.target > live.socCurrent && live.target <= xMax;
      const targetLineSvg = showTargetLine
        ? `<line x1="${targetX.toFixed(1)}" y1="${topPad}" x2="${targetX.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}"
             stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="4 3" opacity="0.6" />
           <text x="${(targetX - 4).toFixed(1)}" y="${(topPad + 11).toFixed(1)}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-accent-fg)">Ziel ${live.target} %</text>`
        : "";

      const avgY = live.avgKw > 0 ? yPos(live.avgKw) : null;
      const avgLineSvg =
        avgY !== null
          ? `<line x1="${padL}" y1="${avgY.toFixed(1)}" x2="${W - padR}" y2="${avgY.toFixed(1)}" stroke="var(--ev-climate)" stroke-width="1.3" stroke-dasharray="4 3" opacity="0.85" />
             <text x="${W - padR - 2}" y="${(avgY - 4).toFixed(1)}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-climate)">Ø ${fmtNum(live.avgKw, 1)} kW</text>`
          : "";

      let forecastSvg = "";
      const fcPts = live.taperingApplied && Array.isArray(live.forecastCurve) ? live.forecastCurve : [];
      if (fcPts.length >= 2) {
        const fcCoords = fcPts.map((p) => ({ x: xPos(p.soc), y: yPos(p.kw) }));
        const fcD = fcCoords
          .map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
          .join(" ");
        const fcLast = fcCoords[fcCoords.length - 1];
        forecastSvg = `
          <path d="${fcD}" fill="none" stroke="var(--ev-accent)" stroke-width="2" stroke-dasharray="5 4" stroke-linecap="round" opacity="0.62" />
          <circle cx="${fcLast.x.toFixed(1)}" cy="${fcLast.y.toFixed(1)}" r="3.6" fill="var(--ev-tile-bg)" stroke="var(--ev-accent)" stroke-width="2" opacity="0.85" />
        `;
      }

      if (coords.length === 1) {
        const pillText = `Live · ${lastPt.soc} % · ${fmtNum(lastPt.kw, 1)} kW`;
        const pillW = Math.max(106, pillText.length * 6.4 + 18);
        const pillX = Math.min(W - pillW - 4, Math.max(padL, lastPt.x - pillW / 2));
        container.innerHTML = `
          <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">
            <text x="${padL - 6}" y="${topPad - 10}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-muted)">kW</text>
            ${yGridSvg}
            ${xGridSvg}
            ${targetLineSvg}
            ${forecastSvg}
            <line x1="${lastPt.x.toFixed(1)}" y1="24" x2="${lastPt.x.toFixed(1)}" y2="${(topPad + plotH).toFixed(1)}" stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.65" />
            <circle cx="${lastPt.x.toFixed(1)}" cy="${lastPt.y.toFixed(1)}" r="9" fill="var(--ev-accent)" opacity="0.24" />
            <circle cx="${lastPt.x.toFixed(1)}" cy="${lastPt.y.toFixed(1)}" r="5.5" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.4" />
            <rect x="${pillX.toFixed(1)}" y="2" width="${pillW.toFixed(1)}" height="21" rx="10.5" fill="var(--ev-accent)" />
            <text x="${(pillX + pillW / 2).toFixed(1)}" y="16" text-anchor="middle" font-size="10.2" font-weight="700" fill="var(--ev-accent-text)">${pillText}</text>
          </svg>
        `;
        return;
      }

      const segs = [];
      let lineD = `M ${coords[0].x.toFixed(1)} ${coords[0].y.toFixed(1)}`;
      for (let i = 0; i < coords.length - 1; i++) {
        const p0 = coords[Math.max(0, i - 1)];
        const p1 = coords[i];
        const p2 = coords[i + 1];
        const p3 = coords[Math.min(coords.length - 1, i + 2)];
        const cp1x = Math.min(p2.x, Math.max(p1.x, p1.x + (p2.x - p0.x) / 6));
        const cp1y = Math.min(topPad + plotH, Math.max(topPad, p1.y + (p2.y - p0.y) / 6));
        const cp2x = Math.min(p2.x, Math.max(p1.x, p2.x - (p3.x - p1.x) / 6));
        const cp2y = Math.min(topPad + plotH, Math.max(topPad, p2.y - (p3.y - p1.y) / 6));
        lineD += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
        segs.push({ p1, cp1: { x: cp1x, y: cp1y }, cp2: { x: cp2x, y: cp2y }, p2 });
      }
      const areaD = `${lineD} L ${lastPt.x.toFixed(1)} ${(topPad + plotH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(topPad + plotH).toFixed(1)} Z`;

      container.innerHTML = `
        <svg class="ev-svg-chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" style="touch-action:none;user-select:none;-webkit-user-select:none;">
          <defs>
            <linearGradient id="grad-live-charge-curve" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="var(--ev-accent)" stop-opacity="0.40" />
              <stop offset="100%" stop-color="var(--ev-accent)" stop-opacity="0.02" />
            </linearGradient>
          </defs>
          <text x="${padL - 6}" y="${topPad - 10}" text-anchor="end" font-size="9" font-weight="700" fill="var(--ev-muted)">kW</text>
          ${yGridSvg}
          ${xGridSvg}
          ${targetLineSvg}
          <path d="${areaD}" fill="url(#grad-live-charge-curve)" />
          <path d="${lineD}" fill="none" stroke="var(--ev-accent)" stroke-width="2.8" stroke-linecap="round"
            style="filter:drop-shadow(0 0 6px color-mix(in srgb, var(--ev-accent) 45%, transparent))" />
          ${forecastSvg}
          ${avgLineSvg}
          <circle cx="${lastPt.x.toFixed(1)}" cy="${lastPt.y.toFixed(1)}" r="9.5" fill="var(--ev-accent)" opacity="0.22" />
          <line class="sc-line" x1="0" y1="24" x2="0" y2="${(topPad + plotH).toFixed(1)}"
            stroke="var(--ev-accent)" stroke-width="1.4" stroke-dasharray="3 3" opacity="0.65" />
          <circle class="sc-dot" cx="0" cy="0" r="5.5" fill="var(--ev-accent)" stroke="var(--ev-tile-bg)" stroke-width="2.4" />
          <rect class="sc-pill" x="${padL}" y="2" width="110" height="21" rx="10.5" fill="var(--ev-accent)" />
          <text class="sc-text" x="${padL + 55}" y="16" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ev-accent-text)"></text>
          <rect class="sc-zone" x="0" y="0" width="${W}" height="${H}" fill="transparent" style="cursor:ew-resize;touch-action:none;" />
        </svg>
      `;

      const svg = container.querySelector("svg");
      const lineEl = svg.querySelector(".sc-line");
      const dotEl = svg.querySelector(".sc-dot");
      const pillEl = svg.querySelector(".sc-pill");
      const textEl = svg.querySelector(".sc-text");
      const zoneEl = svg.querySelector(".sc-zone");

      const minDrawX = coords[0].x;
      const maxDrawX = lastPt.x;

      const updateAtX = (rawX, emit = false) => {
        const targetX = Math.max(minDrawX, Math.min(maxDrawX, rawX));
        let seg = segs[segs.length - 1];
        for (let i = 0; i < segs.length; i++) {
          if (targetX <= segs[i].p2.x || i === segs.length - 1) {
            seg = segs[i];
            break;
          }
        }
        const { x, y } = this._evalCubicBezierAtX(seg, targetX);
        const socVal = xMin + ((x - padL) / plotW) * Math.max(1, xMax - xMin);
        const kwVal = Math.max(0, ((topPad + plotH - y) / plotH) * yMax);
        const isLiveEnd = Math.abs(x - maxDrawX) < 1.5;
        const pillText = `${isLiveEnd ? "Live · " : ""}${Math.round(socVal)} % · ${fmtNum(kwVal, 1)} kW`;
        const pillW = Math.max(94, pillText.length * 6.5 + 16);
        const pillX = Math.min(W - pillW - 4, Math.max(padL, x - pillW / 2));

        lineEl.setAttribute("x1", x.toFixed(1));
        lineEl.setAttribute("x2", x.toFixed(1));
        dotEl.setAttribute("cx", x.toFixed(1));
        dotEl.setAttribute("cy", y.toFixed(1));
        pillEl.setAttribute("x", pillX.toFixed(1));
        pillEl.setAttribute("width", pillW.toFixed(1));
        textEl.setAttribute("x", (pillX + pillW / 2).toFixed(1));
        textEl.textContent = pillText;

        if (emit && typeof onSelect === "function") {
          const ratio = maxDrawX > minDrawX ? (x - minDrawX) / (maxDrawX - minDrawX) : 1;
          onSelect(ratio);
        }
      };

      const clientToSvgX = (clientX) => {
        const rect = svg.getBoundingClientRect();
        if (!rect.width) return maxDrawX;
        return ((clientX - rect.left) / rect.width) * W;
      };

      let dragging = false;
      zoneEl.addEventListener("pointerdown", (e) => {
        dragging = true;
        if (zoneEl.setPointerCapture) {
          try { zoneEl.setPointerCapture(e.pointerId); } catch {}
        }
        updateAtX(clientToSvgX(e.clientX), true);
      });
      zoneEl.addEventListener("pointermove", (e) => {
        if (!dragging && e.pointerType !== "mouse") return;
        if (dragging || e.buttons === 1) {
          updateAtX(clientToSvgX(e.clientX), true);
        }
      });
      const stopDrag = (e) => {
        if (!dragging) return;
        dragging = false;
        if (zoneEl.releasePointerCapture) {
          try { zoneEl.releasePointerCapture(e.pointerId); } catch {}
        }
      };
      zoneEl.addEventListener("pointerup", stopDrag);
      zoneEl.addEventListener("pointercancel", stopDrag);

      let initX = maxDrawX;
      if (typeof activePos === "number" && Number.isFinite(activePos) && activePos >= 0 && activePos <= 1) {
        initX = minDrawX + activePos * (maxDrawX - minDrawX);
      }
      updateAtX(initX, false);
    }

    _renderLiveChargeSection() {
      const root = this.shadowRoot;
      if (!root) return;
      const live = this._getActiveChargeData();
      const isLive = Boolean(live);

      const kmGrid = root.getElementById("sh-live-km-grid");
      const curveCard = root.getElementById("sh-live-curve-card");
      if (kmGrid) kmGrid.classList.toggle("hidden", !isLive);
      if (curveCard) curveCard.classList.toggle("hidden", !isLive);
      if (!isLive) return;

      const addedKmEl = root.getElementById("sh-live-added-km");
      const addedKwhEl = root.getElementById("sh-live-added-kwh");
      const kmRateEl = root.getElementById("sh-live-km-rate");
      const kmMinEl = root.getElementById("sh-live-km-min");
      const curveMetaEl = root.getElementById("sh-live-curve-meta");
      const consBasisEl = root.getElementById("sh-live-cons-basis");

      const addedDisp = this._convDist(live.addedKm);
      const rateHrDisp = Math.round(this._convDist(live.kmPerHour));
      const rateMinDisp = this._convDist(live.kmPerMin);
      const dUnit = this._distUnit();
      addedKmEl.textContent = `+${fmtNum(addedDisp, addedDisp >= 10 ? 0 : 1)} ${dUnit}`;
      addedKwhEl.textContent = `+${fmtNum(live.addedKwh, 1)} kWh · ${live.socStart} → ${live.socCurrent} %`;
      kmRateEl.textContent = `${fmtNum(rateHrDisp, 0)} ${dUnit}/h`;
      kmMinEl.textContent = `${fmtNum(rateMinDisp, 1)} ${dUnit}/${this._t("min_unit")}`;
      const baseMeta = this._t("since_peak", { type: live.type, t: live.startTimeStr, kw: fmtNum(live.peakKw, 1) });
      if (live.isHome && live.livePricePerKwh !== null) {
        const dynMeta = this._t("live_home_tariff", {
          rate: this._fmtSubUnitPrice(live.livePricePerKwh, 1),
          cost: this._fmtMoney(live.liveCost ?? 0, 2),
        });
        curveMetaEl.textContent = `${baseMeta} · ${dynMeta}`;
      } else {
        curveMetaEl.textContent = baseMeta;
      }

      const tapBtn = root.getElementById("sh-live-tapering-btn");
      const tapLbl = root.getElementById("sh-live-tapering-lbl");
      if (tapBtn && tapLbl) {
        const showTap = live.type === "DC" && live.socCurrent < live.target;
        tapBtn.classList.toggle("hidden", !showTap);
        tapBtn.classList.toggle("active", Boolean(this._dcTaperingEnabled));
        tapLbl.textContent = this._dcTaperingEnabled
          ? live.deltaMins > 0
            ? this._t("tapering_plus", { m: live.deltaMins })
            : this._t("tapering_on")
          : this._t("tapering_linear");
      }

      const consValStr = `${this._fmtConsumptionVal(live.consInfo.value)} ${this._consumptionUnitLabel()}`;
      const baseText =
        live.consInfo.source === "last_trip"
          ? this._t("cons_basis_trip", { cons: consValStr, route: live.consInfo.routeLabel ? ` (${live.consInfo.routeLabel})` : "" })
          : this._t("cons_basis_avg", { cons: consValStr });
      let tapText = "";
      if (live.type === "DC" && live.socCurrent < live.target) {
        if (live.taperingApplied) {
          const srcTxt = live.taperingUsedHistory
            ? `${live.taperingHistCount} ${live.taperingHistCount === 1 ? this._t("tapering_hist_one") : this._t("tapering_hist_many")}`
            : this._t("tapering_ref");
          const diffTxt = live.deltaMins > 0 ? this._t("tapering_diff_plus", { m: live.deltaMins }) : this._t("active").toLowerCase();
          tapText = this._t("tapering_forecast", { src: srcTxt, diff: diffTxt });
        } else {
          tapText = this._t("tapering_linear_note");
        }
      }
      consBasisEl.textContent = `${baseText}${tapText}`;

      this._renderLiveChargeCurveChart(
        root.getElementById("sh-live-curve-chart"),
        live,
        this._activeLiveCurvePos,
        (ratio) => {
          this._activeLiveCurvePos = ratio;
        }
      );
    }

    _renderDonutChart(container, segments, centerTop, centerSub) {
      if (!container) return;
      const total = segments.reduce((s, x) => s + Math.max(0, x.value), 0);
      const r = 44;
      const circ = 2 * Math.PI * r;
      let offset = 0;

      const arcs =
        total > 0
          ? segments
              .filter((s) => s.value > 0)
              .map((s) => {
                const len = (s.value / total) * circ;
                const dash = `${Math.max(2, len - 3).toFixed(1)} ${circ.toFixed(1)}`;
                const html = `<circle cx="60" cy="60" r="${r}" fill="none" stroke="${s.color}" stroke-width="13"
                  stroke-dasharray="${dash}" stroke-dashoffset="${(-offset).toFixed(1)}"
                  stroke-linecap="round" transform="rotate(-90 60 60)" />`;
                offset += len;
                return html;
              })
              .join("")
          : "";

      const legend = segments
        .map(
          (s) => `
          <div class="donut-leg-row">
            <span class="donut-dot" style="background:${s.color};"></span>
            <span class="donut-leg-lbl">${s.label}</span>
            <b class="donut-leg-val">${s.display}</b>
          </div>`
        )
        .join("");

      container.innerHTML = `
        <div class="donut-wrap">
          <div class="donut-legend">${legend}</div>
          <svg class="donut-svg" viewBox="0 0 120 120">
            <circle cx="60" cy="60" r="${r}" fill="none" stroke="var(--ev-track)" stroke-width="13" />
            ${arcs}
            <text x="60" y="57" text-anchor="middle" font-size="14" font-weight="700" fill="var(--ev-text)">${centerTop}</text>
            <text x="60" y="72" text-anchor="middle" font-size="9.5" font-weight="600" fill="var(--ev-muted)">${centerSub}</text>
          </svg>
        </div>
      `;
    }

    /* ===============================================================
       STATE-HELFER & AKTIONEN
       =============================================================== */
    _getStateObj(entityId) {
      if (!this._hass || !entityId) return null;
      return this._hass.states[entityId] || null;
    }

    _getNumber(entityId, fallback = null) {
      const obj = this._getStateObj(entityId);
      if (!obj) return fallback;
      const val = parseFloat(obj.state);
      return Number.isFinite(val) ? val : fallback;
    }

    _getPowerKw() {
      const powerId = this._eff("power_entity");
      if (powerId) {
        const obj = this._getStateObj(powerId);
        const val = obj ? parseFloat(obj.state) : NaN;
        if (Number.isFinite(val)) {
          const unit = String(obj.attributes?.unit_of_measurement || "").trim().toLowerCase();
          return unit === "w" || unit === "watt" ? val / 1000 : val;
        }
      }
      const chgObj = this._getStateObj(this._eff("charging_entity"));
      const attrKw = parseFloat(chgObj?.attributes?.chargePowerKw ?? chgObj?.attributes?.charging_power);
      return Number.isFinite(attrKw) ? attrKw : 0;
    }

    _isActive(entityId) {
      const obj = this._getStateObj(entityId);
      if (!obj) return false;
      return ACTIVE_STATES.has(String(obj.state ?? "").trim().toLowerCase());
    }

    _isCharging() {
      const c = this._config;
      const power = this._getPowerKw();
      const chgObj = this._getStateObj(this._eff("charging_entity"));

      if (chgObj) {
        const candidates = [];
        if (c.charging_attribute) {
          candidates.push(chgObj.attributes?.[c.charging_attribute]);
        } else {
          candidates.push(chgObj.state);
          if (chgObj.attributes?.chargingStatus !== undefined) candidates.push(chgObj.attributes.chargingStatus);
          if (chgObj.attributes?.charging_status !== undefined) candidates.push(chgObj.attributes.charging_status);
        }

        for (const raw of candidates) {
          const val = String(raw ?? "").trim().toLowerCase();
          if (!val) continue;
          if (c.charging_state) {
            if (val === String(c.charging_state).trim().toLowerCase()) return true;
          } else if (CHARGING_STATES.has(val)) {
            return true;
          }
        }
      }
      return power > 0.5;
    }

    _isPlugged() {
      if (this._isCharging()) return true;
      const plugObj = this._getStateObj(this._eff("plug_entity"));
      if (!plugObj) return false;
      return PLUGGED_STATES.has(String(plugObj.state ?? "").trim().toLowerCase());
    }

    _isIgnitionOn() {
      const ignObj = this._getStateObj(this._eff("ignition_entity"));
      if (!ignObj) return false;
      return IGNITION_ON_STATES.has(String(ignObj.state ?? "").trim().toLowerCase());
    }

    _resolveTitle() {
      if (this._config.name) return this._config.name;
      if (this._integrationEntry?.title) return this._integrationEntry.title;
      const devId = this._config.device_id;
      const dev = devId ? this._hass?.devices?.[devId] : null;
      if (dev) return dev.name_by_user || dev.name || this._t("my_ev");
      return this._t("my_ev");
    }

    _resolveCarImage(isCharging, isPlugged) {
      const c = this._config;
      const imgEntity = this._eff("image_entity");
      const entityPic = imgEntity ? this._getStateObj(imgEntity)?.attributes?.entity_picture || "" : "";
      if (isCharging) return c.image_charging || c.image_normal || entityPic || DEFAULT_CAR_SVG;
      if (isPlugged && c.image_plugged) return c.image_plugged;
      return c.image_normal || entityPic || DEFAULT_CAR_SVG;
    }

    _formatDuration(mins) {
      const m = Math.max(0, Math.round(mins));
      if (m >= 60) return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m`;
      return `${m} ${this._t("min_unit")}`;
    }

    _formatLastUpdated() {
      const socObj = this._getStateObj(this._eff("soc_entity"));
      const odoObj = this._getStateObj(this._eff("odometer_entity"));
      const rawTs = socObj?.last_updated || odoObj?.last_updated || "";
      const ts = Date.parse(rawTs);
      if (!Number.isFinite(ts)) return this._t("refresh");

      const dt = new Date(ts);
      const today = toIsoDate(new Date());
      if (toIsoDate(dt) === today) {
        return this._t("updated_at", { t: toHHMM(dt) });
      }
      return `${toDDMM(dt)} · ${toHHMM(dt)}`;
    }

    _extractTimeHHMM(entityId) {
      const obj = this._getStateObj(entityId);
      if (!obj) return "07:00";
      const s = String(obj.state || "");
      const m = s.match(/(\d{2}:\d{2})/);
      if (m) return m[1];
      if (obj.attributes?.hour != null && obj.attributes?.minute != null) {
        return `${String(obj.attributes.hour).padStart(2, "0")}:${String(obj.attributes.minute).padStart(2, "0")}`;
      }
      return "07:00";
    }

    _computeStatsSummary() {
      let sensorCons = this._getNumber(this._config.consumption_entity, null);
      if (sensorCons !== null) {
        const u = String(this._getStateObj(this._config.consumption_entity)?.attributes?.unit_of_measurement || "").toLowerCase().replace(/\s+/g, "");
        if (u.includes("wh/km") && !u.includes("kwh")) sensorCons = sensorCons / 10;
        else if (u.includes("wh/mi") && !u.includes("kwh")) sensorCons = (sensorCons / 10) / KM_PER_MILE;
        else if (u.includes("mi/kwh") && sensorCons > 0) sensorCons = 100 / (sensorCons * KM_PER_MILE);
      }

      const sensorCost100 = this._getNumber(this._config.cost_per_100km_entity, null);
      const sensorMonthCost = this._getNumber(this._config.monthly_cost_entity, null);

      const tripKmTotal = this._trips.reduce((s, t) => s + t.km, 0);
      const tripsWithEnergy = this._trips.filter((t) => t.kwh > 0 && t.km > 0);
      const eKm = tripsWithEnergy.reduce((s, t) => s + t.km, 0);
      const eKwh = tripsWithEnergy.reduce((s, t) => s + t.kwh, 0);
      const calInfo = this._getConsumptionBaselineInfo();
      const derivedCons =
        calInfo.active && calInfo.combinedCons !== null
          ? calInfo.combinedCons
          : eKm >= 5 && eKwh > 0
          ? (eKwh / eKm) * 100
          : null;

      const avgCons =
        sensorCons !== null
          ? sensorCons
          : derivedCons !== null && derivedCons >= 6 && derivedCons <= 55
          ? derivedCons
          : 17.2;

      const totalChargedKwh = this._charges.reduce((s, x) => s + x.kwh, 0);
      const totalChargedCost = this._charges.reduce((s, x) => s + x.cost, 0);
      const todayIso = toIsoDate(new Date());
      const nowYm = todayIso.slice(0, 7);
      const aboTotal = this._getTotalAccruedAboCost(todayIso);
      const aboActiveMonthly = this._getActiveMonthlyAbo(todayIso);
      const aboThisMonth = this._getMonthlyAbo(nowYm);

      const pureAvgPrice =
        totalChargedKwh > 0
          ? totalChargedCost / totalChargedKwh
          : this._getFallbackPricePerKwh();
      const avgPrice =
        totalChargedKwh > 0
          ? (totalChargedCost + aboTotal) / totalChargedKwh
          : this._getFallbackPricePerKwh();

      let costPer100 = avgCons * avgPrice;
      if (sensorCost100 !== null) {
        const cu = String(this._getStateObj(this._config.cost_per_100km_entity)?.attributes?.unit_of_measurement || "").toLowerCase();
        costPer100 = cu.includes("mi") ? sensorCost100 / KM_PER_MILE : sensorCost100;
      }
      const costPer100Disp = this._isImperialDist() ? costPer100 * KM_PER_MILE : costPer100;

      const monthCharges = this._charges.filter((x) => x.date.startsWith(nowYm));
      const monthCost =
        sensorMonthCost !== null
          ? sensorMonthCost
          : monthCharges.reduce((s, x) => s + x.cost, 0) + aboThisMonth;

      const weekKm = this._odoDaily.length
        ? this._odoDaily.reduce((s, d) => s + d.value, 0)
        : this._trips.slice(0, 7).reduce((s, t) => s + t.km, 0);

      return {
        avgCons, avgPrice, pureAvgPrice, costPer100, costPer100Disp, monthCost,
        totalChargedKwh, totalChargedCost,
        abo: aboTotal, aboActiveMonthly, aboThisMonth,
        weekKm, tripKmTotal,
      };
    }

    _navigate(path) {
      if (!path) return;
      if (path.startsWith("#")) {
        if (window.location.hash === path) {
          history.replaceState(null, "", `${window.location.pathname}${window.location.search}`);
        }
        window.location.hash = path;
        window.dispatchEvent(new Event("location-changed"));
      } else {
        history.pushState(null, "", path);
        window.dispatchEvent(new Event("location-changed"));
      }
    }

    _openMoreInfo(entityId) {
      if (!entityId) return;
      this.dispatchEvent(
        new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId } })
      );
    }

    _callService(domain, service, data) {
      if (!this._hass || typeof this._hass.callService !== "function") return;
      this._hass.callService(domain, service, data);
    }

    _toggleEntity(entityId) {
      if (!entityId) return;
      const domain = entityId.split(".")[0];
      if (domain === "button") this._callService("button", "press", { entity_id: entityId });
      else if (domain === "script") this._callService("script", "turn_on", { entity_id: entityId });
      else if (domain === "climate") {
        const active = this._isActive(entityId);
        this._callService("climate", active ? "turn_off" : "turn_on", { entity_id: entityId });
      } else if (["switch", "input_boolean", "fan", "light"].includes(domain)) {
        this._callService(domain, "toggle", { entity_id: entityId });
      } else {
        this._openMoreInfo(entityId);
      }
    }

    _getSeatState(entityId) {
      const obj = this._getStateObj(entityId);
      if (!obj) return { active: false, mode: "off", level: 0, maxLevel: 3, label: this._t("off") };
      const domain = entityId.split(".")[0];
      const raw = String(obj.state ?? "").trim();
      const low = raw.toLowerCase();

      if (!low || ["off", "none", "false", "0", "aus", "unknown", "unavailable", "inactive"].includes(low)) {
        const isSwitch = ["switch", "input_boolean", "button", "script"].includes(domain);
        return { active: false, mode: "off", level: 0, maxLevel: isSwitch ? 1 : 3, label: this._t("off") };
      }

      if (["switch", "input_boolean"].includes(domain)) {
        const on = ACTIVE_STATES.has(low);
        return { active: on, mode: on ? "heat" : "off", level: on ? 1 : 0, maxLevel: 1, label: on ? this._t("on") : this._t("off") };
      }

      // Numerische Stufen (z. B. 1, 2, 3) oder Strings wie heated1 / low / medium / high / cooled1
      const isCool = /(cool|vent|kühl|kuehl)/.test(low);
      let level = 0;
      const numMatch = low.match(/(\d+)/);
      if (numMatch) {
        level = Math.max(0, Math.min(3, parseInt(numMatch[1], 10)));
      } else if (/(low|niedrig|min|schwach)/.test(low)) {
        level = 1;
      } else if (/(med|mittel|mid)/.test(low)) {
        level = 2;
      } else if (/(high|hoch|max|stark)/.test(low)) {
        level = 3;
      } else if (ACTIVE_STATES.has(low)) {
        level = 1;
      }

      if (level <= 0) {
        return { active: false, mode: "off", level: 0, maxLevel: 3, label: this._t("off") };
      }
      return {
        active: true,
        mode: isCool ? "cool" : "heat",
        level,
        maxLevel: 3,
        label: isCool ? this._t("seat_cool_lvl", { l: level }) : this._t("seat_heat_lvl", { l: level }),
      };
    }

    _cycleSeatEntity(entityId) {
      if (!entityId) return;
      const obj = this._getStateObj(entityId);
      if (!obj) return;
      const domain = entityId.split(".")[0];

      if (domain === "select" || domain === "input_select") {
        const opts = Array.isArray(obj.attributes?.options) ? obj.attributes.options.map(String) : [];
        if (!opts.length) return this._openMoreInfo(entityId);

        const cur = String(obj.state ?? "");
        const curLow = cur.toLowerCase();
        // Bevorzuge Aus + Heizstufen (falls auch Kühlstufen existieren), sonst alle Optionen der Reihe nach
        const offOpt = opts.find((o) => ["off", "none", "aus", "0"].includes(o.toLowerCase()));
        const heatOpts = opts.filter((o) => /(heat|warm|low|med|high|stufe|level|[1-3]$)/i.test(o) && !/(cool|vent)/i.test(o));
        const cycleList = offOpt && heatOpts.length ? [offOpt, ...heatOpts] : opts;

        const curIdx = cycleList.findIndex((o) => o.toLowerCase() === curLow);
        const nextOpt = cycleList[(curIdx + 1) % cycleList.length];
        this._callService(domain, "select_option", { entity_id: entityId, option: nextOpt });
        return;
      }

      if (domain === "number" || domain === "input_number") {
        const min = Number(obj.attributes?.min ?? 0);
        const max = Number(obj.attributes?.max ?? 3);
        const step = Number(obj.attributes?.step ?? 1) || 1;
        const cur = parseFloat(obj.state);
        const next = !Number.isFinite(cur) || cur >= max ? min : Math.min(max, cur + step);
        this._setNumberEntity(entityId, next);
        return;
      }

      this._toggleEntity(entityId);
    }

    _setNumberEntity(entityId, value) {
      if (!entityId || !Number.isFinite(value)) return;
      const domain = entityId.split(".")[0];
      if (domain === "number" || domain === "input_number") {
        this._callService(domain, "set_value", { entity_id: entityId, value });
      }
    }

    _setTimeEntity(entityId, hhmm) {
      if (!entityId || !hhmm) return;
      const domain = entityId.split(".")[0];
      const timeWithSec = hhmm.length === 5 ? `${hhmm}:00` : hhmm;
      if (domain === "input_datetime") {
        this._callService("input_datetime", "set_datetime", { entity_id: entityId, time: timeWithSec });
      } else if (domain === "time") {
        this._callService("time", "set_value", { entity_id: entityId, time: timeWithSec });
      }
    }

    _entityTempIsF(entityId) {
      const st = this._getStateObj(entityId);
      const u = String(st?.attributes?.unit_of_measurement || st?.attributes?.temperature_unit || "").trim().toUpperCase();
      if (u.endsWith("F")) return true;
      if (u.endsWith("C")) return false;
      const haT = String(this._hass?.config?.unit_system?.temperature || "").trim().toUpperCase();
      return haT.endsWith("F");
    }

    _setClimateTemperature(displayTemp) {
      const climateId = this._eff("climate_entity");
      const tempId = this._eff("climate_temp_entity");
      if (!Number.isFinite(displayTemp)) return;
      const dispF = this._isFahrenheit();
      const clampedDisp = dispF
        ? Math.min(86, Math.max(59, Math.round(displayTemp)))
        : Math.min(30, Math.max(15, Math.round(displayTemp * 2) / 2));

      const targetId = tempId || (climateId && climateId.startsWith("climate.") ? climateId : "");
      if (!targetId) return;
      const entF = this._entityTempIsF(targetId);
      let sendVal = clampedDisp;
      if (dispF && !entF) sendVal = Math.round(((clampedDisp - 32) * 5) / 9 * 2) / 2;
      else if (!dispF && entF) sendVal = Math.round((clampedDisp * 9) / 5 + 32);

      if (tempId) this._setNumberEntity(tempId, sendVal);
      else if (climateId && climateId.startsWith("climate.")) {
        this._callService("climate", "set_temperature", { entity_id: climateId, temperature: sendVal });
      }
    }

    _getClimateTemperature() {
      const climateId = this._eff("climate_entity");
      const tempId = this._eff("climate_temp_entity");
      let raw = null;
      let srcId = "";
      if (tempId) {
        raw = this._getNumber(tempId, null);
        srcId = tempId;
      } else if (climateId && climateId.startsWith("climate.")) {
        const t = parseFloat(this._getStateObj(climateId)?.attributes?.temperature);
        if (Number.isFinite(t)) {
          raw = t;
          srcId = climateId;
        }
      }
      if (raw === null) return null;
      const dispF = this._isFahrenheit();
      const entF = this._entityTempIsF(srcId);
      if (dispF && !entF) return Math.round((raw * 9) / 5 + 32);
      if (!dispF && entF) return Math.round(((raw - 32) * 5) / 9 * 2) / 2;
      return raw;
    }

    _handleRefreshClick() {
      const iconEl = this.shadowRoot?.getElementById("pill-icon");
      if (iconEl) {
        iconEl.classList.remove("is-spinning");
        void iconEl.offsetWidth;
        iconEl.classList.add("is-spinning");
        setTimeout(() => iconEl.classList.remove("is-spinning"), 1200);
      }

      const refreshId = this._eff("refresh_entity");
      if (refreshId) {
        this._toggleEntity(refreshId);
      } else {
        const targets = [
          this._eff("soc_entity"),
          this._eff("range_entity"),
          this._eff("odometer_entity"),
          this._eff("location_entity"),
          this._eff("ignition_entity"),
        ].filter(Boolean);
        if (targets.length) {
          this._callService("homeassistant", "update_entity", { entity_id: targets });
        }
      }
      this._loadIntegrationData(true);
      this._loadHaHistory(true);
      this._loadExternalJson(true);
    }

    _openSheet(id) {
      const dialog = this.shadowRoot.getElementById(id);
      if (!dialog) return;
      this._updateValues();
      if (["sheet-battery", "sheet-charge", "sheet-stats"].includes(id)) {
        this._loadHaHistory(false);
      }
      this._showSheetModal(dialog);
      this._renderOpenSheets();
    }

    _openChargeCurve(idx) {
      const charge = this._charges[idx];
      if (!charge) return;
      this._selectedCharge = charge;
      this._activeCurveIdx = null;
      this._activeTripProfIdx = null;
      this._renderChargeCurveSheet();
      const dlg = this.shadowRoot.getElementById("sheet-charge-curve");
      this._showSheetModal(dlg);
    }

    _openTripDetail(idx) {
      const trip = this._trips[idx];
      if (!trip) return;
      this._selectedTrip = trip;
      this._activeTripProfIdx = null;
      this._renderTripDetailSheet();
      const dlg = this.shadowRoot.getElementById("sheet-trip-detail");
      this._showSheetModal(dlg);
      requestAnimationFrame(() => {
        if (this._selectedTrip === trip) this._renderTripMap(trip);
      });
    }

    _openStatsSheet(tab = "usage") {
      this._statsTab = tab;
      this._openSheet("sheet-stats");
    }

    _handleCarClick() {
      if (this._config.tap_navigation_path) return this._navigate(this._config.tap_navigation_path);
      this._openSheet("sheet-battery");
    }

    _handleBatteryClick() {
      this._openSheet("sheet-battery");
    }

    _handleChargeClick(initialTab = "plan") {
      const c = this._config;
      const mode = c.charge_tap_action || "popup";
      if (mode === "navigate" && c.charge_navigation_path) return this._navigate(c.charge_navigation_path);
      if (mode === "more-info") return this._openMoreInfo(this._eff("charging_entity") || this._eff("soc_entity"));
      this._chargeTab = initialTab;
      this._openSheet("sheet-charge");
    }

    _handleClimateClick() {
      const c = this._config;
      const mode = c.climate_tap_action || "popup";
      const climateId = this._eff("climate_entity");
      if (mode === "navigate" && c.climate_navigation_path) return this._navigate(c.climate_navigation_path);
      if (mode === "toggle" && climateId) return this._toggleEntity(climateId);
      if (mode === "more-info" && climateId) return this._openMoreInfo(climateId);
      this._openSheet("sheet-climate");
    }

    _handleLocationClick() {
      const locId = this._eff("location_entity");
      const locObj = this._getStateObj(locId);
      const lat = locObj?.attributes?.latitude;
      const lon = locObj?.attributes?.longitude;
      if (lat == null || lon == null) {
        this._openMoreInfo(locId);
        return;
      }
      const label = encodeURIComponent(this._resolveTitle());
      let provider = this._config.map_provider || "auto";
      if (provider === "auto") {
        const ua = navigator.userAgent || "";
        if (/Android/i.test(ua)) provider = "geo";
        else if (/iPhone|iPad|iPod/i.test(ua)) provider = "apple";
        else provider = "google";
      }
      if (provider === "geo") {
        window.location.href = `geo:${lat},${lon}?q=${lat},${lon}(${label})`;
      } else if (provider === "apple") {
        window.location.href = `maps://?daddr=${lat},${lon}&q=${label}`;
      } else {
        window.open(`https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`, "_blank", "noopener");
      }
    }

    _resolveIsDark() {
      const mode = this._config.theme_style || "auto";
      if (mode === "dark" || mode === "comet") return true;
      if (mode === "light" || mode === "parkvolt") return false;
      if (mode === "system") return Boolean(this._mediaQuery?.matches);
      if (typeof this._hass?.themes?.darkMode === "boolean") return this._hass.themes.darkMode;
      return Boolean(this._mediaQuery?.matches);
    }

    _syncThemeClass() {
      const rootEl = this.shadowRoot?.getElementById("ev-root");
      if (!rootEl) return;
      const isDark = this._resolveIsDark();
      this.setAttribute("data-theme", isDark ? "dark" : "light");
      rootEl.classList.toggle("is-dark", isDark);

    }

    /* ===============================================================
       SHEET RENDERERS
       =============================================================== */
    _renderOpenSheets() {
      const verBadgeEl = this.shadowRoot?.getElementById("ev-card-ver-badge");
      if (verBadgeEl) {
        const repVer = this._integrationEntry?.version || this._integrationEntry?.sw_version || "v0.5.2";
        verBadgeEl.textContent = String(repVer).startsWith("v") ? String(repVer) : `v${repVer}`;
      }

      if (!this._built) return;
      const root = this.shadowRoot;
      if (root.getElementById("sheet-battery")?.open) this._renderBatterySheet();
      if (root.getElementById("sheet-charge")?.open) this._renderChargeSheet();
      if (root.getElementById("sheet-charge-curve")?.open) this._renderChargeCurveSheet();
      if (root.getElementById("sheet-trip-detail")?.open) this._renderTripDetailSheet();
      if (root.getElementById("sheet-stats")?.open) this._renderStatsSheet();
    }

    _getFallbackSoc24h(soc) {
      const now = Date.now();
      const hoursAgo = (h) => toHHMM(now - h * 3600 * 1000);
      return [20, 16, 12, 8, 4, 0].map((h) => ({
        label: hoursAgo(h),
        detail: `${this._t("time_oclock", { t: hoursAgo(h) })} (${this._t("no_change")})`,
        value: soc,
      }));
    }

    _getFallbackSoc10d(soc) {
      const now = Date.now();
      const daysAgo = (d) => toDDMM(now - d * 86400 * 1000);
      return [10, 8, 6, 4, 2, 0].map((d) => ({
        label: daysAgo(d),
        detail: `${daysAgo(d)} (${this._t("no_change")})`,
        value: soc,
      }));
    }

    _getLiveDisplaySoc(allowChargingInt = true) {
      const socId = this._eff("soc_entity");
      const rawSocFloat = this._getNumber(socId, null);
      if (!socId || rawSocFloat === null) return null;
      const isCharging = this._isCharging();
      if (this._config.sub_soc_estimation === false || (allowChargingInt && isCharging)) {
        return Math.min(100, Math.max(0, Math.round(rawSocFloat)));
      }
      const backendSubEntity = this._eff("sub_soc_entity");
      const backendSubSensor = backendSubEntity ? this._getNumber(backendSubEntity, null) : null;
      const backendSubPayload =
        this._integrationEntry?.sub_soc != null && Number.isFinite(Number(this._integrationEntry.sub_soc))
          ? Number(this._integrationEntry.sub_soc)
          : null;
      const backendSub = backendSubSensor !== null ? backendSubSensor : backendSubPayload;
      if (backendSub !== null && Math.abs(backendSub - rawSocFloat) <= 1.5) {
        return Math.round(backendSub * 10) / 10;
      }
      const odoNow = this._getOdoKm();
      if (odoNow !== null && odoNow > 0 && this._haOdoPts.length >= 2 && this._haSocPts.length >= 2) {
        const avgConsEst = this._computeStatsSummary().avgCons || 17.5;
        const liveSub = this._computeSubSocAtTs(this._haOdoPts, this._haSocPts, Date.now(), avgConsEst, "end");
        if (liveSub !== null) return Math.round(liveSub * 10) / 10;
      }
      return Math.round(rawSocFloat * 10) / 10;
    }

    _getBatteryCyclesInfo() {
      const cap = Math.max(1, this._getCapacityKwh());
      const directSensorId = this._integrationEntry?.sensors?.battery_cycles_entity || "";
      const directSensorVal = directSensorId ? this._getNumber(directSensorId, null) : null;
      if (directSensorVal !== null && directSensorVal >= 0) {
        return {
          cycles: Math.round(directSensorVal * 10) / 10,
          baseline: Math.round(directSensorVal * 10) / 10,
          isDirect: true,
          cap,
        };
      }
      const helperCyclesId = this._eff("battery_cycles_entity");
      const helperCyclesVal = helperCyclesId ? this._getNumber(helperCyclesId, null) : null;
      const payloadCycles = this._integrationEntry?.battery_cycles;
      const payloadBaseline = this._integrationEntry?.cycle_baseline;

      if (helperCyclesVal !== null && helperCyclesVal >= 0) {
        return {
          cycles: Math.round(helperCyclesVal * 10) / 10,
          baseline: Number.isFinite(Number(payloadBaseline)) ? Number(payloadBaseline) : 0,
          isDirect: false,
          cap,
        };
      }
      if (payloadCycles != null && Number.isFinite(Number(payloadCycles))) {
        return {
          cycles: Math.round(Number(payloadCycles) * 10) / 10,
          baseline: Number.isFinite(Number(payloadBaseline)) ? Number(payloadBaseline) : 0,
          isDirect: false,
          cap,
        };
      }
      const localBase = Number(this._localCycleState?.baseline) || 0;
      const localRefKwh = Number(this._localCycleState?.refKwh) || 0;
      const totalCharged = (this._charges || []).reduce((s, c) => s + (Number(c.kwh) || 0), 0);
      const delta = Math.max(0, totalCharged - localRefKwh);
      return {
        cycles: Math.round((localBase + delta / cap) * 10) / 10,
        baseline: localBase,
        isDirect: false,
        cap,
      };
    }

    async _saveCycleBaseline(rawVal) {
      const parsed = parseFloat(String(rawVal ?? "").replace(",", "."));
      if (!Number.isFinite(parsed) || parsed < 0) return false;
      const clean = Math.round(parsed * 100) / 100;
      const totalCharged = (this._charges || []).reduce((s, c) => s + (Number(c.kwh) || 0), 0);
      this._localCycleState = { baseline: clean, refKwh: Math.round(totalCharged * 1000) / 1000 };
      this._saveLocalCache("ev_hero_cycles_v1", this._localCycleState, 20);

      if (this._integrationEntry) {
        this._integrationEntry.cycle_baseline = clean;
        this._integrationEntry.battery_cycles = Math.round(clean * 10) / 10;
      }

      if (this._hass && typeof this._hass.callWS === "function") {
        try {
          const res = await this._hass.callWS({
            type: "ev_cockpit/set_cycle_baseline",
            entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
            cycles: clean,
          });
          if (this._integrationEntry && res && Number.isFinite(Number(res.battery_cycles))) {
            this._integrationEntry.battery_cycles = Number(res.battery_cycles);
            this._integrationEntry.cycle_baseline = Number(res.cycle_baseline ?? clean);
          }
        } catch {}
      }
      this._updateValues();
      this._renderBatterySheet();
      return true;
    }

    _getV2xInfo() {
      const caps = this._integrationCaps || {};
      const sessions = Array.isArray(this._integrationEntry?.v2x_sessions)
        ? this._integrationEntry.v2x_sessions
        : [];
      const hasV2x = Boolean(caps.v2x || sessions.length > 0);
      const pwrSensorVal = this._getNumber(this._eff("v2x_power_entity"), null);
      const powerKw =
        pwrSensorVal !== null
          ? Math.max(0, Math.round(Math.abs(pwrSensorVal) * 100) / 100)
          : Math.max(0, Number(this._integrationEntry?.v2x_power_kw) || 0);
      const active = Boolean(this._integrationEntry?.v2x_active || powerKw > 0.05);
      const energySensorVal = this._getNumber(this._eff("v2x_energy_entity"), null);
      const sessionsKwh = sessions.reduce((s, x) => s + (Number(x.kwh) || 0), 0);
      const totalKwh = energySensorVal !== null ? energySensorVal : sessionsKwh;
      const savingsSensorVal = this._getNumber(this._eff("v2x_savings_entity"), null);
      const sum = this._computeStatsSummary();
      const totalSavings =
        savingsSensorVal !== null
          ? savingsSensorVal
          : Math.round(totalKwh * Math.max(0, 0.32 - (sum.avgPrice || 0.32)) * 100) / 100;
      const remSensorVal = this._getNumber(this._eff("v2x_remaining_minutes_entity"), null);
      const remMins = remSensorVal !== null && remSensorVal > 0 ? Math.round(remSensorVal) : 0;
      return { hasV2x, active, powerKw, totalKwh, totalSavings, remMins, sessions };
    }

    _renderBatterySheet() {
      const root = this.shadowRoot;
      const useSubSoc = this._config.sub_soc_estimation !== false;
      const liveSoc = this._getLiveDisplaySoc(false);
      const soc = liveSoc !== null ? liveSoc : Math.min(100, Math.max(0, Math.round(this._getNumber(this._eff("soc_entity"), 23))));
      const is10d = this._socRange === "10d";
      const v2x = this._getV2xInfo();

      const batTabsEl = root.getElementById("bat-tabs");
      if (batTabsEl) {
        batTabsEl.classList.toggle("hidden", !v2x.hasV2x);
        if (!v2x.hasV2x) this._batteryTab = "battery";
        batTabsEl.querySelectorAll(".seg-tab").forEach((b) => {
          b.classList.toggle("active", b.dataset.battab === this._batteryTab);
        });
      }
      const paneMain = root.getElementById("bat-pane-main");
      const paneV2x = root.getElementById("bat-pane-v2x");
      if (paneMain) paneMain.classList.toggle("hidden", this._batteryTab !== "battery");
      if (paneV2x) paneV2x.classList.toggle("hidden", this._batteryTab !== "v2x");

      // Render Cycles Card
      const cycInfo = this._getBatteryCyclesInfo();
      const cycValEl = root.getElementById("sh-cycles-val");
      const cycSubEl = root.getElementById("sh-cycles-formula-sub");
      const cycEditRow = root.getElementById("sh-cycles-edit-row");
      const cycInp = root.getElementById("sh-cycles-input");
      if (cycValEl) cycValEl.textContent = fmtNum(cycInfo.cycles, 1);
      if (cycSubEl) {
        cycSubEl.textContent = cycInfo.isDirect
          ? this._t("cycles_direct")
          : this._t("cycles_formula", { b: fmtNum(cycInfo.baseline, 1), cap: fmtNum(cycInfo.cap, 0) });
      }
      if (cycEditRow) cycEditRow.classList.toggle("hidden", cycInfo.isDirect);
      if (cycInp && root.activeElement !== cycInp && !cycInp.value) {
        cycInp.placeholder = fmtNum(cycInfo.cycles, 1);
      }

      // Render V2L / V2X Tab
      if (v2x.hasV2x && this._batteryTab === "v2x") {
        const kwEl = root.getElementById("sh-v2x-kw");
        const stEl = root.getElementById("sh-v2x-status-sub");
        const kwhEl = root.getElementById("sh-v2x-kwh");
        const cntEl = root.getElementById("sh-v2x-sessions-sub");
        const savEl = root.getElementById("sh-v2x-savings");
        const remEl = root.getElementById("sh-v2x-rem-sub");
        const listEl = root.getElementById("sh-v2x-list");

        if (kwEl) kwEl.textContent = `${fmtNum(v2x.powerKw, 1)} kW`;
        if (stEl) stEl.textContent = v2x.active ? this._t("v2x_active") : this._t("v2x_idle");
        if (kwhEl) kwhEl.textContent = `${fmtNum(v2x.totalKwh, 1)} kWh`;
        if (cntEl) cntEl.textContent = this._t("v2x_sessions_cnt", { n: v2x.sessions.length });
        if (savEl) savEl.textContent = this._fmtMoney(v2x.totalSavings, 2);
        if (remEl) {
          remEl.textContent =
            v2x.active && v2x.remMins > 0
              ? this._t("v2x_rem_time", { t: this._formatDuration(v2x.remMins) })
              : this._t("v2x_rem_none");
        }
        if (listEl) {
          if (!v2x.sessions.length) {
            listEl.innerHTML = `<div class="empty-note">${this._t("v2x_empty")}</div>`;
          } else {
            listEl.innerHTML = v2x.sessions
              .map((s) => {
                const sKwh = Number(s.kwh) || 0;
                const sKw = Number(s.peakKw ?? s.peak_power_kw ?? s.kw) || 0;
                const sSav = Number(s.savings ?? s.net_savings);
                const note = String(s.note || s.location || s.mode || "V2L / V2X").trim();
                return `
                  <div class="abo-row">
                    <div class="abo-main">
                      <div class="abo-title-line"><span class="abo-dot once"></span><span class="abo-name">${note}</span></div>
                      <div class="abo-sub">${formatDeDate(s.date)}${s.time ? ` · ${s.time}` : ""}${sKw > 0 ? ` · Peak ${fmtNum(sKw, 1)} kW` : ""}</div>
                    </div>
                    <div class="abo-right">
                      <div class="abo-amount-col">
                        <b class="abo-price">-${fmtNum(sKwh, 1)} kWh</b>
                        ${Number.isFinite(sSav) ? `<span class="abo-rate">+${this._fmtMoney(sSav, 2)}</span>` : ""}
                      </div>
                    </div>
                  </div>`;
              })
              .join("");
          }
        }
        return;
      }

      root.querySelectorAll("#sh-soc-range-toggle .mini-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.range === this._socRange);
      });

      const rawPts = is10d ? this._socHistory10d : this._socHistory24h;
      const pts = (
        rawPts.length >= 2
          ? rawPts.map((p) => ({ ...p }))
          : is10d
          ? this._getFallbackSoc10d(soc)
          : this._getFallbackSoc24h(soc)
      );
      if (pts.length >= 2 && liveSoc !== null) {
        pts[pts.length - 1].value = useSubSoc ? liveSoc : Math.round(liveSoc);
      }

      const chartDigits = useSubSoc ? 1 : 0;
      this._renderSplineChart(
        root.getElementById("sh-soc-chart"),
        pts, "%", this._activeSocIdx, "grad-soc-curve",
        (ratio) => {
          this._activeSocIdx = ratio;
        },
        0, 100, chartDigits,
        { tsFormat: is10d ? "date_time" : "time" }
      );
    }

    _renderChargeSheet() {
      const root = this.shadowRoot;
      const isPlan = this._chargeTab === "plan";

      root.querySelectorAll("#charge-tabs .seg-tab").forEach((b) => {
        b.classList.toggle("active", b.dataset.tab === this._chargeTab);
      });
      root.getElementById("charge-pane-plan").classList.toggle("hidden", !isPlan);
      root.getElementById("charge-pane-history").classList.toggle("hidden", isPlan);
      if (isPlan) {
        const timerSubEl = root.getElementById("sh-charge-timer-sub");
        if (timerSubEl) {
          const smartOn = Boolean(this._integrationEntry?.settings?.home_smart_charge_enabled);
          const plan = this._integrationEntry?.smart_charge_plan;
          const homeP = this._integrationEntry?.home_tariff_price;
          if (smartOn && plan && plan.startTime && plan.endTime) {
            const savTxt =
              Number(plan.estSavings) > 0.05
                ? this._t("smart_window_sav", { amt: this._fmtMoney(Number(plan.estSavings), 2) })
                : "";
            timerSubEl.textContent = this._t("smart_window_plan", {
              s: plan.startTime,
              e: plan.endTime,
              rate: this._fmtSubUnitPrice(Number(plan.avgPrice), 1),
              sav: savTxt,
            });
          } else if (smartOn && homeP != null && Number.isFinite(Number(homeP))) {
            timerSubEl.textContent = this._t("smart_tariff_window", {
              rate: this._fmtSubUnitPrice(Number(homeP), 1),
            });
          } else {
            timerSubEl.textContent = this._t("charge_before_dep");
          }
        }
        this._renderLiveChargeSection();
        return;
      }

      const badge = root.getElementById("charge-source-badge");
      if (this._chargesSource === "integration") {
        badge.textContent = this._t("src_charges_int");
        badge.classList.remove("hidden");
      } else if (this._chargesSource === "json") {
        badge.textContent = this._t("src_charges_json");
        badge.classList.remove("hidden");
      } else if (this._chargesSource === "ha_history") {
        badge.textContent = this._t("src_charges_ha");
        badge.classList.remove("hidden");
      } else if (this._chargesSource === "demo") {
        badge.textContent = this._t("src_charges_demo");
        badge.classList.remove("hidden");
      } else {
        badge.classList.add("hidden");
      }

      root.querySelectorAll("#charge-view-toggle .mini-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.view === this._chargeView);
      });
      root.getElementById("charge-cal-wrap").classList.toggle("hidden", this._chargeView !== "calendar");
      root.getElementById("charge-list-wrap").classList.toggle("hidden", this._chargeView !== "list");

      const recent = this._charges.slice(0, 6).reverse();
      const barItems = recent.map((c) => ({ label: formatDeDate(c.date).slice(0, 5), value: c.kwh }));
      this._renderBarChart(
        root.getElementById("sh-charge-bars"),
        barItems, "kWh", this._activeChargeBarIdx,
        (idx) => {
          this._activeChargeBarIdx = idx;
          this._renderChargeSheet();
        }
      );

      if (this._chargeView === "calendar") {
        this._renderChargeCalendar();
      } else {
        this._renderChargeList(root.getElementById("charge-list-items"), this._charges);
      }
    }

    _renderChargeCalendar() {
      const root = this.shadowRoot;
      const y = this._calMonth.getFullYear();
      const m = this._calMonth.getMonth();
      root.getElementById("cal-month-label").textContent = `${this._months(false)[m]} ${y}`;

      const byDate = new Map();
      for (const c of this._charges) {
        const list = byDate.get(c.date) || [];
        list.push(c);
        byDate.set(c.date, list);
      }

      const firstDay = new Date(y, m, 1);
      const startOffset = (firstDay.getDay() + 6) % 7;
      const daysInMonth = new Date(y, m + 1, 0).getDate();
      const todayIso = toIsoDate(new Date());

      let cellsHtml = this._daysShort().map((d) => `<div class="cal-dow">${d}</div>`).join("");
      for (let i = 0; i < startOffset; i++) cellsHtml += `<div class="cal-day empty"></div>`;

      const monthPrefix = `${y}-${String(m + 1).padStart(2, "0")}`;
      if (!this._selectedCalDate || !this._selectedCalDate.startsWith(monthPrefix)) {
        const firstChargeInMonth = this._charges.find((c) => c.date.startsWith(monthPrefix));
        this._selectedCalDate = firstChargeInMonth ? firstChargeInMonth.date : "";
      }

      for (let d = 1; d <= daysInMonth; d++) {
        const iso = `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
        const hasCharge = (byDate.get(iso) || []).length > 0;
        const isSel = iso === this._selectedCalDate;
        const isToday = iso === todayIso;
        cellsHtml += `
          <button type="button" class="cal-day ${hasCharge ? "has-charge" : ""} ${isSel ? "selected" : ""} ${isToday ? "today" : ""}" data-date="${iso}">
            <span>${d}</span>
            ${hasCharge ? `<i class="cal-dot"></i>` : ""}
          </button>`;
      }

      const grid = root.getElementById("cal-grid");
      grid.innerHTML = cellsHtml;
      grid.querySelectorAll("button.cal-day").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._selectedCalDate = btn.dataset.date;
          this._renderChargeCalendar();
        });
      });

      const detailBox = root.getElementById("cal-day-detail");
      const dayItems = this._selectedCalDate ? byDate.get(this._selectedCalDate) || [] : [];
      if (dayItems.length) {
        this._renderChargeList(detailBox, dayItems);
      } else {
        detailBox.innerHTML = `<div class="empty-note">${
          this._selectedCalDate
            ? this._t("no_charge_on_day", { d: formatDeDate(this._selectedCalDate) })
            : this._t("tap_day_charge")
        }</div>`;
      }
    }

    _renderChargeList(container, list) {
      if (!container) return;
      if (!list.length) {
        container.innerHTML = `<div class="empty-note">${this._t("no_charges")}</div>`;
        return;
      }
      container.innerHTML = list
        .map((c) => {
          const kwLine =
            c.peakKw > 0 || c.avgKw > 0
              ? this._t("peak_avg_line", { p: fmtNum(c.peakKw, 1), a: fmtNum(c.avgKw, 1) })
              : "";
          return `
            <button type="button" class="hist-row charge-row clickable" data-charge-idx="${c._idx}">
              <div class="hist-left">
                <span class="type-badge ${c.type === "DC" ? "dc" : "ac"}">${c.type}</span>
                <div class="hist-text">
                  <div class="hist-title" style="--item-title-fs:${
                    String(c.location || "").length <= 24 ? 13
                    : String(c.location || "").length <= 34 ? 12
                    : String(c.location || "").length <= 46 ? 11.2
                    : 10.4
                  }px;">${c.location}</div>
                  <div class="hist-sub">${formatDeDate(c.date)}${c.time ? ` · ${c.time}` : ""}${
            c.socStart != null && c.socEnd != null ? ` · ${c.socStart}→${c.socEnd}%` : ""
          }${c.duration > 0 ? ` · ${this._formatDuration(c.duration)}` : ""}</div>
                  ${kwLine ? `<div class="hist-kw">${kwLine}</div>` : ""}
                </div>
              </div>
              <div class="hist-right-wrap">
                <div class="hist-right">
                  <div class="hist-val">+${fmtNum(c.kwh, 1)} kWh</div>
                  <div class="hist-sub">${this._fmtMoney(c.cost, 2)}</div>
                </div>
                <ha-icon class="row-chev" icon="mdi:chart-line"></ha-icon>
              </div>
            </button>`;
        })
        .join("");

      container.querySelectorAll(".charge-row").forEach((btn) => {
        btn.addEventListener("click", () => this._openChargeCurve(Number(btn.dataset.chargeIdx)));
      });
    }

    _renderChargeCurveSheet() {
      const root = this.shadowRoot;
      const c = this._selectedCharge;
      if (!c) return;

      root.getElementById("cc-title").textContent = c.location || this._t("charge_curve");
      root.getElementById("cc-sub").textContent = `${formatDeDate(c.date)}${c.time ? ` · ${this._t("time_oclock", { t: c.time })}` : ""} · ${c.type}`;
      root.getElementById("cc-peak").textContent = `${fmtNum(c.peakKw, 1)} kW`;
      root.getElementById("cc-avg").textContent = `${fmtNum(c.avgKw, 1)} kW`;
      root.getElementById("cc-kwh").textContent = `+${fmtNum(c.kwh, 1)} kWh`;
      const socSpan = c.socStart != null && c.socEnd != null ? `${c.socStart} % → ${c.socEnd} %` : "SoC n/a";
      const durPart = c.duration > 0 ? ` · ${this._formatDuration(c.duration)}` : "";
      root.getElementById("cc-meta").textContent = `${socSpan}${durPart} · ${this._fmtMoney(c.cost, 2)}`;

      const startEndLbl = c.socStart != null && c.socEnd != null ? `${c.socStart} % → ${c.socEnd} %` : this._t("start_end");
      root.getElementById("cc-soc-range").textContent = startEndLbl;

      const costInp = root.getElementById("cc-cost-input");
      if (costInp && root.activeElement !== costInp) {
        costInp.value = Number.isFinite(c.cost) ? c.cost.toFixed(2) : "";
      }
      const rateTag = c.costManual
        ? this._t("manual_tag")
        : c.tariffSource === "dynamic_home"
        ? this._t("dynamic_tag")
        : "";
      root.getElementById("cc-cost-rate").textContent =
        c.kwh > 0
          ? `${this._fmtSubUnitPrice(c.cost / c.kwh, 1)}/kWh${rateTag}`
          : `– ${this._currency().sub}/kWh`;

      this._renderChargeCurveChart(
        root.getElementById("cc-chart"),
        c, "session", this._activeCurveIdx,
        (ratio) => {
          this._activeCurveIdx = ratio;
        }
      );

      root.getElementById("cc-source-note").textContent = c.curveEstimated
        ? this._t("curve_est_note")
        : this._t("curve_meas_note");
    }

    _renderTripDetailSheet() {
      const root = this.shadowRoot;
      const t = this._selectedTrip;
      if (!t) return;
      const sum = this._computeStatsSummary();
      const estCost = (t.kwh > 0 ? t.kwh : (t.km * sum.avgCons) / 100) * sum.avgPrice;

      const dUnit = this._distUnit();
      const sUnit = this._speedUnit();
      const cUnit = this._consumptionUnitLabel();
      const cDigits = this._consumptionDigits();

      const isLongTrip = Array.isArray(t.legs) && t.legs.length >= 2;
      const driveMin = Number(t.driveDuration || t.duration || 0);
      const chargeMin = Number(t.chargeDuration || 0);
      const pauseMin = Number(t.pauseDuration || 0);
      const totalMin = Number(t.totalDuration || (driveMin + chargeMin + pauseMin));

      root.getElementById("td-title").textContent = t.from ? `${t.from} → ${t.to}` : t.to;
      root.getElementById("td-sub").textContent = isLongTrip
        ? `${formatDeDate(t.date)}${t.time ? ` · ${this._t("time_oclock", { t: t.time })}` : ""} · ${this._t("lt_drive_time")} ${this._formatDuration(driveMin)} · ${this._t("lt_total_time")} ${this._formatDuration(totalMin)}`
        : `${formatDeDate(t.date)}${t.time ? ` · ${this._t("time_oclock", { t: t.time })}` : ""}${
            driveMin > 0 ? ` · ${this._formatDuration(driveMin)}` : ""
          }`;

      const ltCard = root.getElementById("td-longtrip-card");
      const unmergeBtnEl = root.getElementById("td-unmerge-btn");
      if (ltCard) {
        ltCard.classList.toggle("hidden", !isLongTrip);
        if (isLongTrip) {
          root.getElementById("td-longtrip-badge").textContent = this._t("long_trip_badge", { n: t.legs.length });
          root.getElementById("td-lt-total").textContent = this._formatDuration(totalMin);
          root.getElementById("td-lt-drive").textContent = this._formatDuration(driveMin);
          root.getElementById("td-lt-charge").textContent = chargeMin > 0 ? this._formatDuration(chargeMin) : "0 Min.";
          root.getElementById("td-lt-pause").textContent = pauseMin > 0 ? this._formatDuration(pauseMin) : "0 Min.";

          const tlEl = root.getElementById("td-lt-timeline");
          const stopsByLeg = new Map();
          for (const st of Array.isArray(t.stops) ? t.stops : []) {
            stopsByLeg.set(Number(st.afterLeg), st);
          }
          const itemsHtml = [];
          t.legs.forEach((leg, li) => {
            const legTitle = leg.from && leg.to ? `${leg.from} → ${leg.to}` : `${this._t("lt_leg_lbl", { n: li + 1 })} (${this._fmtDist(leg.km, 1)})`;
            const legCons = leg.consumption > 0 ? ` · ${this._fmtConsumptionVal(leg.consumption)} ${cUnit}` : "";
            const legSoc = leg.socStart != null && leg.socEnd != null ? ` · ${fmtNum(leg.socStart, 1)}→${fmtNum(leg.socEnd, 1)}%` : "";
            itemsHtml.push(`
              <div class="lt-item">
                <span class="lt-item-ico"><ha-icon icon="mdi:car-electric"></ha-icon></span>
                <div class="lt-item-body">
                  <div class="lt-item-title">${this._t("lt_leg_lbl", { n: li + 1 })}: ${legTitle}</div>
                  <div class="lt-item-sub">${leg.time ? `${leg.time} · ` : ""}${this._fmtDist(leg.km, 1)}${leg.duration > 0 ? ` · ${this._formatDuration(leg.duration)}` : ""}${legCons}${legSoc}</div>
                </div>
              </div>
            `);

            const st = stopsByLeg.get(li + 1);
            if (st) {
              const isChg = st.type === "charge";
              const stTitle = isChg
                ? `${this._t("lt_charge_stop")}${st.chargeType ? ` (${st.chargeType})` : ""}${st.location ? ` · ${st.location}` : ""}`
                : `${this._t("lt_pause_stop")}${st.location ? ` · ${st.location}` : ""}`;
              const subParts = [];
              if (st.time) subParts.push(st.time);
              if (isChg) {
                if (Number(st.chargeDuration) > 0) subParts.push(`${this._t("lt_charge_time")} ${this._formatDuration(st.chargeDuration)}`);
                if (Number(st.pauseDuration) > 0) subParts.push(`${this._t("lt_pause_time")} ${this._formatDuration(st.pauseDuration)}`);
                if (Number(st.kwh) > 0) subParts.push(`+${fmtNum(st.kwh, 1)} kWh`);
                if (Number(st.peakKw) > 0) subParts.push(`max. ${fmtNum(st.peakKw, 0)} kW`);
                if (st.socStart != null && st.socEnd != null) subParts.push(`${Math.round(st.socStart)}→${Math.round(st.socEnd)}%`);
                if (Number(st.cost) > 0) subParts.push(this._fmtMoney(st.cost, 2));
              } else {
                if (Number(st.duration) > 0) subParts.push(this._formatDuration(st.duration));
                if (st.socStart != null && st.socEnd != null && Math.abs(st.socEnd - st.socStart) >= 0.2) {
                  subParts.push(`${fmtNum(st.socStart, 1)}→${fmtNum(st.socEnd, 1)}%`);
                }
              }
              itemsHtml.push(`
                <div class="lt-item ${isChg ? "is-charge" : ""}">
                  <span class="lt-item-ico"><ha-icon icon="${isChg ? "mdi:ev-station" : "mdi:coffee-outline"}"></ha-icon></span>
                  <div class="lt-item-body">
                    <div class="lt-item-title">${stTitle}</div>
                    <div class="lt-item-sub">${subParts.join(" · ")}</div>
                  </div>
                </div>
              `);
            }
          });
          tlEl.innerHTML = itemsHtml.join("");
        }
      }
      if (unmergeBtnEl) {
        unmergeBtnEl.classList.toggle("hidden", !(isLongTrip && this._tripsSource === "integration"));
      }
      root.getElementById("td-km").textContent = this._fmtDist(t.km, 1);
      const rawAvgSpdKmh =
        Number.isFinite(t.avgSpeedKmh) && t.avgSpeedKmh > 0
          ? t.avgSpeedKmh
          : t.duration > 0 && t.km > 0
          ? t.km / (t.duration / 60)
          : null;
      const tdSpdEl = root.getElementById("td-avg-speed");
      if (tdSpdEl) {
        if (rawAvgSpdKmh !== null && rawAvgSpdKmh >= 1 && rawAvgSpdKmh <= 250) {
          const dispSpd = this._convDist(rawAvgSpdKmh);
          tdSpdEl.textContent = `${fmtNum(dispSpd, dispSpd >= 100 ? 0 : 1)} ${sUnit}`;
        } else {
          tdSpdEl.textContent = `– ${sUnit}`;
        }
      }
      root.getElementById("td-cons").textContent =
        t.consumption > 0 ? `${this._fmtConsumptionVal(t.consumption)}` : "–";
      root.getElementById("td-cons-unit").textContent = cUnit;
      const hasLedgerCost = Number.isFinite(t.tripCost) && t.tripCost !== null;
      const dispTripCost = hasLedgerCost ? t.tripCost : estCost;
      root.getElementById("td-cost").textContent = hasLedgerCost
        ? this._fmtMoney(dispTripCost, 2)
        : `~${this._fmtMoney(dispTripCost, 2)}`;
      const tdCostSub = root.getElementById("td-cost-sub");
      if (tdCostSub) {
        if (hasLedgerCost && Number.isFinite(t.batteryPricePerKwh) && t.batteryPricePerKwh > 0) {
          const batP = this._fmtSubUnitPrice(t.batteryPricePerKwh, 1);
          tdCostSub.textContent = t.extraCostsTotal > 0
            ? `Ø ${batP} + ${this._fmtMoney(t.extraCostsTotal, 2)}`
            : `Ø ${batP} im Akku`;
        } else {
          tdCostSub.textContent = this._t("estimated");
        }
      }
      this._renderTripMetaCard(t);

      const hasRoute = Array.isArray(t.track) && t.track.length >= 2;
      root.getElementById("td-open-nav").classList.toggle("hidden", !hasRoute);

      const profCard = root.getElementById("td-profile-card");
      const prof = Array.isArray(t.profile) ? t.profile : [];
      if (prof.length >= 2 && this._config.sub_soc_estimation !== false) {
        profCard.classList.remove("hidden");
        root.getElementById("td-profile-title").textContent = this._t("trip_profile_title", { u: cUnit });
        let dispSocStart = t.socStart;
        let dispSocEnd = t.socEnd;
        const pFirstSoc = prof[0]?.socSub;
        const pLastSoc = prof[prof.length - 1]?.socSub;
        if (Number.isFinite(pFirstSoc) && (dispSocStart == null || (!t.subSocApplied && Math.abs(pFirstSoc - dispSocStart) <= 1.5))) {
          dispSocStart = pFirstSoc;
        }
        if (Number.isFinite(pLastSoc) && (dispSocEnd == null || (!t.subSocApplied && Math.abs(pLastSoc - dispSocEnd) <= 1.5))) {
          dispSocEnd = pLastSoc;
        }
        const socSpanStr =
          dispSocStart != null && dispSocEnd != null
            ? this._t("battery_span", { s0: fmtNum(dispSocStart, 1), s1: fmtNum(dispSocEnd, 1) })
            : "";
        root.getElementById("td-profile-soc-span").textContent = socSpanStr;

        const totalTripKm = Math.max(
          Number(t.km) || 0,
          ...prof.map((p) => Number(p.kmMark) || 0),
          1
        );
        const totalDispDist = Math.round(this._convDist(totalTripKm) * 10) / 10;
        const pow = Math.pow(10, cDigits);
        const pts = prof.map((p, i) => {
          const kmVal =
            Number.isFinite(p.kmMark) && p.kmMark >= 0
              ? p.kmMark
              : Math.round((((i + 1) / prof.length) * totalTripKm) * 10) / 10;
          const dVal = Math.round(this._convDist(kmVal) * 10) / 10;
          return {
            xVal: dVal,
            label: `${fmtNum(dVal, dVal >= 10 || dVal === 0 ? 0 : 1)} ${dUnit}`,
            detail: p.detail || "",
            kmMark: kmVal,
            socSub: Number.isFinite(p.socSub) ? p.socSub : null,
            speedKmh: Number.isFinite(p.speedKmh) ? p.speedKmh : null,
            ts: Number.isFinite(p.ts) ? p.ts : null,
            value: Math.round(this._convConsumption(p.consKwh100) * pow) / pow,
          };
        });
        const maxProfX = pts.length ? pts[pts.length - 1].xVal : 0;
        if (pts.length >= 2 && maxProfX > 0.2 && maxProfX < totalDispDist - 0.3) {
          const xScale = totalDispDist / maxProfX;
          for (const pt of pts) {
            pt.xVal = Math.round(pt.xVal * xScale * 10) / 10;
            pt.label = `${fmtNum(pt.xVal, pt.xVal >= 10 || pt.xVal === 0 ? 0 : 1)} ${dUnit}`;
          }
          pts[pts.length - 1].xVal = totalDispDist;
          if (dispSocEnd != null) pts[pts.length - 1].socSub = Math.round(dispSocEnd * 10) / 10;
        }
        if (pts.length >= 2 && pts[0].xVal > 0.1) {
          pts.unshift({
            xVal: 0,
            label: `0 ${dUnit}`,
            detail: t.time ? `${t.time} · Start` : "Start",
            kmMark: 0,
            socSub: Number.isFinite(t.socStart) ? t.socStart : pts[0].socSub,
            speedKmh: pts[0].speedKmh,
            ts: Number.isFinite(t.ts) && t.ts > 0 ? t.ts : null,
            value: pts[0].value,
          });
        }
        const midDisp = Math.round((totalDispDist / 2) * 10) / 10;
        const kmTicks = [
          { xVal: 0, label: `0 ${dUnit}` },
          { xVal: midDisp, label: `${fmtNum(midDisp, midDisp >= 10 ? 0 : 1)} ${dUnit}` },
          { xVal: totalDispDist, label: `${fmtNum(totalDispDist, totalDispDist >= 10 ? 0 : 1)} ${dUnit}` },
        ];
        this._renderSplineChart(
          root.getElementById("td-profile-chart"),
          pts,
          cUnit,
          this._activeTripProfIdx,
          "grad-trip-prof",
          (ratio) => {
            this._activeTripProfIdx = ratio;
          },
          null,
          null,
          cDigits,
          {
            xMin: 0,
            xMax: Math.max(0.5, totalDispDist),
            xTicks: kmTicks,
            formatPill: (ip) => {
              const parts = [`${fmtNum(ip.xVal, 1)} ${dUnit}`];
              if (Number.isFinite(ip.ts)) parts.push(toHHMM(ip.ts));
              if (Number.isFinite(ip.speedKmh) && ip.speedKmh > 0) parts.push(`~${Math.round(this._convDist(ip.speedKmh))} ${sUnit}`);
              if (Number.isFinite(ip.socSub)) parts.push(`${fmtNum(ip.socSub, 1)}%`);
              parts.push(`${fmtNum(ip.value, cDigits)} ${cUnit}`);
              return parts.join(" · ");
            },
          }
        );
      } else {
        profCard.classList.add("hidden");
      }

      this._renderTripRoadStrip(t);
    }

    _renderTripRoadStrip(t) {
      const root = this.shadowRoot;
      if (!root || !t) return;
      const profCard = root.getElementById("td-profile-card");
      const stripWrap = root.getElementById("td-road-strip-wrap");
      const stripEl = root.getElementById("td-road-strip");
      const kmLineEl = root.getElementById("td-road-km-line");
      if (!stripWrap || !stripEl || !kmLineEl) return;

      const prof = Array.isArray(t.profile) ? t.profile : [];
      const totalTripKm = Math.max(
        Number(t.km) || 0,
        ...prof.map((p) => Number(p.kmMark) || 0),
        0.1
      );
      const tl = this._computeTripRoadTimeline(t, totalTripKm);
      const colorsMap = { urban: "#10b981", rural: "#3b82f6", motorway: "#f59e0b" };
      const cats = [
        { key: "urban", label: this._t("road_urban"), km: tl.urban, color: colorsMap.urban },
        { key: "rural", label: this._t("road_rural"), km: tl.rural, color: colorsMap.rural },
        { key: "motorway", label: this._t("road_motorway"), km: tl.motorway, color: colorsMap.motorway },
      ];

      // Exact same X-axis coordinate system as _renderSplineChart (W=320, padX=18, plotW=284)
      const W = 320;
      const H = 10;
      const padX = 18;
      const plotW = W - padX * 2;
      const segs = tl.segments.length ? tl.segments : [{ cat: "urban", dKm: totalTripKm }];
      const segTotal = Math.max(0.001, segs.reduce((s, x) => s + x.dKm, 0));
      let curX = padX;
      const rects = [];
      for (let i = 0; i < segs.length; i++) {
        const s = segs[i];
        const w = i === segs.length - 1 ? Math.max(0, padX + plotW - curX) : (s.dKm / segTotal) * plotW;
        const col = colorsMap[s.cat] || colorsMap.urban;
        rects.push(`<rect x="${curX.toFixed(2)}" y="1" width="${(w + 0.35).toFixed(2)}" height="8" fill="${col}" />`);
        curX += w;
      }

      stripEl.innerHTML = `
        <svg class="td-road-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
          <defs>
            <clipPath id="td-road-clip">
              <rect x="${padX}" y="1" width="${plotW}" height="8" rx="4" ry="4" />
            </clipPath>
          </defs>
          <rect x="${padX}" y="1" width="${plotW}" height="8" rx="4" ry="4" fill="var(--ev-tile-border)" />
          <g clip-path="url(#td-road-clip)">
            ${rects.join("")}
          </g>
        </svg>
      `;

      kmLineEl.innerHTML = cats
        .map((c) => {
          const kmStr = this._fmtDist(c.km, c.km === 0 ? 0 : 1);
          return `<span class="td-road-km-item"><span class="td-road-dot" style="background:${c.color};"></span>${c.label}: ${kmStr}</span>`;
        })
        .join("");

      stripWrap.classList.remove("hidden");
      if (profCard) profCard.classList.remove("hidden");
    }
    async _triggerRefreshTripNames() {
      if (!this._hass || typeof this._hass.callWS !== "function") return;
      const entryId = this._integrationEntry?.entry_id || this._config.entry_id || "";
      this._nameRefreshActive = true;
      this._renderOpenSheets();
      try {
        const res = await this._hass.callWS({
          type: "ev_cockpit/refresh_trip_names",
          entry_id: String(entryId),
          force: true,
        });
        if (Array.isArray(res?.trips)) {
          this._integrationTrips = res.trips
            .map((r) => this._normalizeTrip(r))
            .sort((a, b) => (b.ts || 0) - (a.ts || 0));
          this._rebuildMergedData();
          this._updateValues();
        }
        this._nameRefreshActive = Boolean(res?.running);
        this._renderOpenSheets();
        if (this._nameRefreshActive && !this._nameRefreshPollTimer) {
          this._nameRefreshPollTimer = setInterval(() => {
            if (!this._nameRefreshActive) {
              clearInterval(this._nameRefreshPollTimer);
              this._nameRefreshPollTimer = null;
              return;
            }
            this._loadIntegrationData(true);
          }, 4500);
        }
      } catch (err) {
        this._nameRefreshActive = false;
        this._renderOpenSheets();
        console.warn("[ev-hero-card] refresh_trip_names failed:", err);
      }
    }

    _getTripEffectiveTags(tr) {
      if (!tr) return [];
      if (Array.isArray(tr.effectiveTags)) return tr.effectiveTags;
      return Array.isArray(tr.tags) ? tr.tags : [];
    }

    _getAllExistingTags() {
      const seen = new Map();
      for (const tr of this._trips || []) {
        for (const tg of this._getTripEffectiveTags(tr)) {
          const low = tg.toLowerCase();
          if (!seen.has(low)) seen.set(low, tg);
        }
      }
      return Array.from(seen.values());
    }

    async _saveSelectedTripMeta(tags, extraCosts, excludedTags = null) {
      const t = this._selectedTrip;
      if (!t || !t.id || !this._hass || typeof this._hass.callWS !== "function") return;
      const entryId = this._integrationEntry?.entry_id || this._config.entry_id || "";
      const exList = Array.isArray(excludedTags)
        ? excludedTags
        : Array.isArray(t.excludedTags)
        ? t.excludedTags
        : [];
      try {
        const res = await this._hass.callWS({
          type: "ev_cockpit/update_trip_meta",
          entry_id: String(entryId),
          trip_id: String(t.id),
          tags,
          excluded_tags: exList,
          extra_costs: extraCosts,
        });
        if (Array.isArray(res?.trips)) {
          this._integrationTrips = res.trips
            .map((r) => this._normalizeTrip(r))
            .sort((a, b) => (b.ts || 0) - (a.ts || 0));
          this._rebuildMergedData();
          const refreshed = this._trips.find((x) => String(x.id || x.ts || "") === String(t.id));
          if (refreshed) this._selectedTrip = refreshed;
          this._updateValues();
          this._renderOpenSheets();
        }
      } catch (err) {
        console.warn("[ev-hero-card] update_trip_meta failed:", err);
      }
    }

    _addTagToSelectedTrip(tagStr) {
      const t = this._selectedTrip;
      if (!t) return;
      const low = tagStr.toLowerCase();
      const cur = Array.isArray(t.tags) ? [...t.tags] : [];
      if (!cur.some((x) => x.toLowerCase() === low)) cur.push(tagStr);
      if (Array.isArray(t.excludedTags)) {
        t.excludedTags = t.excludedTags.filter((x) => x.toLowerCase() !== low);
      }
      this._saveSelectedTripMeta(cur, Array.isArray(t.extraCosts) ? t.extraCosts : []);
    }

    _removeTagFromSelectedTrip(tagStr) {
      const t = this._selectedTrip;
      if (!t) return;
      const low = tagStr.toLowerCase();
      const next = (Array.isArray(t.tags) ? t.tags : []).filter((x) => x.toLowerCase() !== low);
      const wasAuto = Array.isArray(t.autoTags) && t.autoTags.some((x) => x.toLowerCase() === low);
      if (wasAuto) {
        const ex = Array.isArray(t.excludedTags) ? [...t.excludedTags] : [];
        if (!ex.some((x) => x.toLowerCase() === low)) ex.push(tagStr);
        t.excludedTags = ex;
      }
      this._saveSelectedTripMeta(next, Array.isArray(t.extraCosts) ? t.extraCosts : []);
    }

    _addExtraCostToSelectedTrip(label, amount) {
      const t = this._selectedTrip;
      if (!t) return;
      const cur = Array.isArray(t.extraCosts) ? [...t.extraCosts] : [];
      cur.push({ id: `ec_${Date.now()}`, label, amount: Math.round(amount * 100) / 100 });
      this._saveSelectedTripMeta(Array.isArray(t.tags) ? t.tags : [], cur);
    }

    _removeExtraCostFromSelectedTrip(ecId) {
      const t = this._selectedTrip;
      if (!t) return;
      const next = (Array.isArray(t.extraCosts) ? t.extraCosts : []).filter((x) => String(x.id) !== String(ecId));
      this._saveSelectedTripMeta(Array.isArray(t.tags) ? t.tags : [], next);
    }

    _renderTripMetaCard(t) {
      const root = this.shadowRoot;
      const card = root.getElementById("td-meta-card");
      if (!card) return;
      const canEdit = this._tripsSource === "integration" && Boolean(t?.id);
      card.classList.toggle("hidden", !canEdit);
      if (!canEdit) return;

      const tagsEl = root.getElementById("td-tags-list");
      const expTags = Array.isArray(t.tags) ? t.tags : [];
      const autoTags = Array.isArray(t.autoTags)
        ? t.autoTags.filter((tg) => !expTags.some((e) => e.toLowerCase() === tg.toLowerCase()))
        : [];
      const curTags = this._getTripEffectiveTags(t);
      const chipsHtml = [
        ...expTags.map((tg) => `<span class="tag-chip">#${tg}<button type="button" data-rm-tag="${tg}">×</button></span>`),
        ...autoTags.map((tg) => `<span class="tag-chip suggest" title="Automatisch zwischen Start- und Endfahrt">#${tg} · auto<button type="button" data-rm-tag="${tg}">×</button></span>`),
      ];
      tagsEl.innerHTML = chipsHtml.length
        ? chipsHtml.join("")
        : `<span class="sheet-sub" style="font-size:11px;">Noch keine Tags</span>`;
      tagsEl.querySelectorAll("[data-rm-tag]").forEach((btn) => {
        btn.addEventListener("click", () => this._removeTagFromSelectedTrip(btn.dataset.rmTag));
      });

      const sugEl = root.getElementById("td-tags-suggest");
      const allTags = this._getAllExistingTags().filter((tg) => !curTags.some((c) => c.toLowerCase() === tg.toLowerCase()));
      if (sugEl) {
        sugEl.classList.toggle("hidden", !allTags.length);
        sugEl.innerHTML = allTags.slice(0, 6).map((tg) => `<button type="button" class="tag-chip suggest" data-add-tag="${tg}">+ ${tg}</button>`).join("");
        sugEl.querySelectorAll("[data-add-tag]").forEach((btn) => {
          btn.addEventListener("click", () => this._addTagToSelectedTrip(btn.dataset.addTag));
        });
      }

      const ecEl = root.getElementById("td-ec-list");
      const curEc = Array.isArray(t.extraCosts) ? t.extraCosts : [];
      ecEl.innerHTML = curEc.length
        ? curEc.map((ec) => `<div class="ec-row"><span>${ec.label}</span><span style="display:inline-flex;align-items:center;gap:6px;"><b>${this._fmtMoney(ec.amount, 2)}</b><button type="button" class="ec-del" data-rm-ec="${ec.id}">×</button></span></div>`).join("")
        : `<span class="sheet-sub" style="font-size:11px;">Keine Zusatzkosten eingetragen</span>`;
      ecEl.querySelectorAll("[data-rm-ec]").forEach((btn) => {
        btn.addEventListener("click", () => this._removeExtraCostFromSelectedTrip(btn.dataset.rmEc));
      });
    }

    _renderTripTagBarAndSummary() {
      const root = this.shadowRoot;
      const bar = root.getElementById("trip-tag-filter-bar");
      const sumCard = root.getElementById("trip-tag-summary-card");
      if (!bar || !sumCard) return;

      const allTags = this._getAllExistingTags();
      if (!allTags.length) {
        this._selectedTripTag = "";
        bar.classList.add("hidden");
        sumCard.classList.add("hidden");
        return;
      }
      if (this._selectedTripTag && !allTags.some((x) => x.toLowerCase() === this._selectedTripTag.toLowerCase())) {
        this._selectedTripTag = "";
      }

      bar.classList.remove("hidden");
      bar.innerHTML = [
        `<button type="button" class="tag-pill ${!this._selectedTripTag ? "active" : ""}" data-tag-filter="">Alle</button>`,
        ...allTags.map((tg) => `<button type="button" class="tag-pill ${this._selectedTripTag.toLowerCase() === tg.toLowerCase() ? "active" : ""}" data-tag-filter="${tg}">#${tg}</button>`),
      ].join("");

      bar.querySelectorAll("[data-tag-filter]").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._selectedTripTag = btn.dataset.tagFilter || "";
          this._renderStatsSheet();
        });
      });

      if (!this._selectedTripTag) {
        sumCard.classList.add("hidden");
        return;
      }

      const matched = this._trips.filter((tr) => Array.isArray(tr.tags) && this._getTripEffectiveTags(tr).some((tg) => tg.toLowerCase() === this._selectedTripTag.toLowerCase()));
      sumCard.classList.remove("hidden");

      const sumAll = this._computeStatsSummary();
      let totKm = 0, totKwh = 0, totDrive = 0, totTotal = 0, totChgMin = 0, totPauseMin = 0;
      let totEnergyCost = 0, totExtraCost = 0, totAboShare = 0;
      let chgCount = 0, chgKwh = 0, chgCost = 0;
      let minTs = Infinity, maxTs = 0;

      for (const tr of matched) {
        totKm += Number(tr.km || 0);
        const kwh = Number(tr.kwh || 0) > 0 ? Number(tr.kwh) : (Number(tr.km || 0) * sumAll.avgCons) / 100;
        totKwh += kwh;
        const dMin = Number(tr.driveDuration || tr.duration || 0);
        const cMin = Number(tr.chargeDuration || 0);
        const pMin = Number(tr.pauseDuration || 0);
        totDrive += dMin;
        totChgMin += cMin;
        totPauseMin += pMin;
        totTotal += Number(tr.totalDuration || (dMin + cMin + pMin));
        const eCost = Number.isFinite(tr.energyCost) && tr.energyCost !== null ? tr.energyCost : kwh * sumAll.avgPrice;
        totEnergyCost += eCost;
        totExtraCost += Number(tr.extraCostsTotal || 0);
        totAboShare += Number(tr.aboCostShare || 0);

        if (tr.ts > 0) {
          minTs = Math.min(minTs, tr.ts);
          maxTs = Math.max(maxTs, tr.ts + Math.max(1, Number(tr.totalDuration || dMin)) * 60000);
        }
        for (const st of Array.isArray(tr.stops) ? tr.stops : []) {
          if (st.type === "charge") {
            chgCount += 1;
            chgKwh += Number(st.kwh || 0);
            chgCost += Number(st.cost || 0);
          }
        }
      }

      if (chgCount === 0 && minTs < Infinity && maxTs > minTs) {
        for (const c of this._charges || []) {
          if (c.ts >= minTs - 3600000 && c.ts <= maxTs + 3600000) {
            chgCount += 1;
            chgKwh += Number(c.kwh || 0);
            chgCost += Number(c.cost || 0);
          }
        }
      }

      const avgCons = totKm > 0.1 ? (totKwh / totKm) * 100 : 0;
      const avgSpd = totDrive > 0 ? totKm / (totDrive / 60) : 0;
      const grandCost = totEnergyCost + totExtraCost;
      const costPer100 = totKm > 0.1 ? (grandCost / totKm) * 100 : 0;

      root.getElementById("tag-sum-title").textContent = `Tag: #${this._selectedTripTag}`;
      root.getElementById("tag-sum-count").textContent = `${matched.length} Fahrten`;
      root.getElementById("tag-sum-km").textContent = this._fmtDist(totKm, 1);
      root.getElementById("tag-sum-kwh").textContent = `${fmtNum(totKwh, 1)} kWh`;
      root.getElementById("tag-sum-cons").textContent = avgCons > 0 ? this._fmtConsumptionVal(avgCons) : "–";
      root.getElementById("tag-sum-cons-u").textContent = this._consumptionUnitLabel();
      root.getElementById("tag-sum-spd").textContent = avgSpd > 0 ? `${fmtNum(this._convDist(avgSpd), 1)} ${this._speedUnit()}` : "–";
      root.getElementById("tag-sum-drive").textContent = `Fahrzeit ${this._formatDuration(totDrive)}`;
      root.getElementById("tag-sum-cost").textContent = this._fmtMoney(grandCost, 2);
      root.getElementById("tag-sum-cost-100").textContent = `${this._fmtMoney(costPer100, 2)} / 100 ${this._distUnit()}`;

      root.getElementById("tag-sum-times").textContent =
        `Reisezeit: ${this._formatDuration(totTotal)} · Fahrzeit: ${this._formatDuration(totDrive)} · Ladezeit: ${this._formatDuration(totChgMin)} · Pausen: ${this._formatDuration(totPauseMin)}`;
      root.getElementById("tag-sum-charges").textContent =
        chgCount > 0
          ? `Ladungen: ${chgCount}× · +${fmtNum(chgKwh, 1)} kWh · ${this._fmtMoney(chgCost, 2)}`
          : `Ladungen: keine im Zeitraum`;
      const extraEl = root.getElementById("tag-sum-extras");
      if (extraEl) {
        const parts = [`Strom: ${this._fmtMoney(totEnergyCost, 2)}`];
        if (totAboShare > 0.01) parts.push(`davon Abo-Anteil: ${this._fmtMoney(totAboShare, 2)}`);
        if (totExtraCost > 0.01) parts.push(`Zusatzkosten (Maut/Fähre…): ${this._fmtMoney(totExtraCost, 2)}`);
        extraEl.textContent = parts.join(" · ");
      }
    }

    async _submitMergeTrips() {
      const ids = Array.from(this._tripMergeSelectedIds);
      if (ids.length < 2 || !this._hass || typeof this._hass.callWS !== "function") return;
      const entryId = this._integrationEntry?.entry_id || this._config.entry_id || "";
      try {
        const res = await this._hass.callWS({
          type: "ev_cockpit/merge_trips",
          entry_id: String(entryId),
          trip_ids: ids,
        });
        this._tripMergeMode = false;
        this._tripMergeSelectedIds.clear();
        if (Array.isArray(res?.trips)) {
          this._integrationTrips = res.trips
            .map((r) => this._normalizeTrip(r))
            .sort((a, b) => (b.ts || 0) - (a.ts || 0));
          this._rebuildMergedData();
          this._updateValues();
          this._renderOpenSheets();
          this._resolveTripAddressesAsync();
        } else {
          await this._loadIntegrationData(true);
        }
      } catch (err) {
        console.warn("[ev-hero-card] merge_trips failed:", err);
      }
    }

    async _submitUnmergeSelectedTrip() {
      const t = this._selectedTrip;
      if (!t || !t.id || !this._hass || typeof this._hass.callWS !== "function") return;
      const entryId = this._integrationEntry?.entry_id || this._config.entry_id || "";
      try {
        const res = await this._hass.callWS({
          type: "ev_cockpit/unmerge_trip",
          entry_id: String(entryId),
          trip_id: String(t.id),
        });
        const dlg = this.shadowRoot?.getElementById("sheet-trip-detail");
        if (dlg && dlg.open) dlg.close();
        this._selectedTrip = null;
        if (Array.isArray(res?.trips)) {
          this._integrationTrips = res.trips
            .map((r) => this._normalizeTrip(r))
            .sort((a, b) => (b.ts || 0) - (a.ts || 0));
          this._rebuildMergedData();
          this._updateValues();
          this._renderOpenSheets();
          this._resolveTripAddressesAsync();
        } else {
          await this._loadIntegrationData(true);
        }
      } catch (err) {
        console.warn("[ev-hero-card] unmerge_trip failed:", err);
      }
    }

    _renderTripList(container, list) {
      if (!container) return;
      if (!list.length) {
        container.innerHTML = `<div class="empty-note">${this._t("no_trips")}</div>`;
        return;
      }
      const sum = this._computeStatsSummary();
      const inMerge = this._tripMergeMode;
      container.innerHTML = list
        .map((t) => {
          const estCost = (t.kwh > 0 ? t.kwh : (t.km * sum.avgCons) / 100) * sum.avgPrice;
          const consText =
            t.consumption > 0
              ? `${this._fmtConsumptionVal(t.consumption)} ${this._consumptionUnitLabel()}`
              : `~${this._fmtMoney(estCost, 2)}`;
          const hasRoute = Array.isArray(t.track) && t.track.length >= 2;
          const isMerged = Array.isArray(t.legs) && t.legs.length >= 2;
          const tid = String(t.id || t.ts || "");
          const isSel = inMerge && tid && this._tripMergeSelectedIds.has(tid);
          const legBadge = isMerged
            ? `<span class="lt-badge">${this._t("long_trip_badge", { n: t.legs.length })}</span>`
            : "";
          const effRowTags = this._getTripEffectiveTags(t);
          const tagBadges = effRowTags.length
            ? effRowTags.slice(0, 2).map((tg) => `<span class="tag-mini-badge">#${tg}</span>`).join("")
            : "";
          const durDisp = isMerged && t.totalDuration > t.duration
            ? `${this._formatDuration(t.duration)} / ${this._formatDuration(t.totalDuration)}`
            : t.duration > 0
            ? this._formatDuration(t.duration)
            : "";
          const rawTitleText = t.from ? `${t.from} → ${t.to}` : String(t.to || "");
          const titleLen = rawTitleText.length;
          const titleFsPx = titleLen <= 24 ? 13 : titleLen <= 34 ? 12 : titleLen <= 46 ? 11.2 : 10.4;
          return `
            <button type="button" class="hist-row trip-row clickable ${isSel ? "merge-sel" : ""}" data-trip-idx="${t._idx}" data-trip-id="${tid}">
              <div class="hist-left">
                ${inMerge ? `<span class="merge-check">${isSel ? "✓" : ""}</span>` : `<span class="icon-badge"><ha-icon icon="${isMerged ? "mdi:map-marker-distance" : "mdi:road-variant"}"></ha-icon></span>`}
                <div class="hist-text">
                  <div class="hist-title" style="--trip-title-fs:${titleFsPx}px;">${rawTitleText}${legBadge}${tagBadges}</div>
                  <div class="hist-sub">${formatDeDate(t.date)}${t.time ? ` · ${t.time}` : ""}${
            durDisp ? ` · ${durDisp}` : ""
          }</div>
                </div>
              </div>
              <div class="hist-right-wrap">
                <div class="hist-right">
                  <div class="hist-val">${this._fmtDist(t.km, 1)}</div>
                  <div class="hist-sub">${consText}</div>
                </div>
                ${!inMerge && hasRoute ? `<ha-icon class="row-chev" icon="mdi:map-outline"></ha-icon>` : ""}
              </div>
            </button>`;
        })
        .join("");

      container.querySelectorAll(".trip-row").forEach((btn) => {
        btn.addEventListener("click", () => {
          if (this._tripMergeMode) {
            const tid = btn.dataset.tripId;
            if (!tid) return;
            if (this._tripMergeSelectedIds.has(tid)) this._tripMergeSelectedIds.delete(tid);
            else this._tripMergeSelectedIds.add(tid);
            this._renderStatsSheet();
            return;
          }
          this._openTripDetail(Number(btn.dataset.tripIdx));
        });
      });
    }

    _renderTripCalendar() {
      const root = this.shadowRoot;
      const y = this._tripCalMonth.getFullYear();
      const m = this._tripCalMonth.getMonth();
      root.getElementById("trip-cal-month-label").textContent = `${this._months(false)[m]} ${y}`;

      const byDate = new Map();
      for (const t of this._trips) {
        const list = byDate.get(t.date) || [];
        list.push(t);
        byDate.set(t.date, list);
      }

      const firstDay = new Date(y, m, 1);
      const startOffset = (firstDay.getDay() + 6) % 7;
      const daysInMonth = new Date(y, m + 1, 0).getDate();
      const todayIso = toIsoDate(new Date());

      let cellsHtml = this._daysShort().map((d) => `<div class="cal-dow">${d}</div>`).join("");
      for (let i = 0; i < startOffset; i++) cellsHtml += `<div class="cal-day empty"></div>`;

      const monthPrefix = `${y}-${String(m + 1).padStart(2, "0")}`;
      if (!this._selectedTripCalDate || !this._selectedTripCalDate.startsWith(monthPrefix)) {
        const firstTripInMonth = this._trips.find((t) => t.date.startsWith(monthPrefix));
        this._selectedTripCalDate = firstTripInMonth ? firstTripInMonth.date : "";
      }

      for (let d = 1; d <= daysInMonth; d++) {
        const iso = `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
        const hasTrip = (byDate.get(iso) || []).length > 0;
        const isSel = iso === this._selectedTripCalDate;
        const isToday = iso === todayIso;
        cellsHtml += `
          <button type="button" class="cal-day ${hasTrip ? "has-charge" : ""} ${isSel ? "selected" : ""} ${isToday ? "today" : ""}" data-date="${iso}">
            <span>${d}</span>
            ${hasTrip ? `<i class="cal-dot"></i>` : ""}
          </button>`;
      }

      const grid = root.getElementById("trip-cal-grid");
      grid.innerHTML = cellsHtml;
      grid.querySelectorAll("button.cal-day").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._selectedTripCalDate = btn.dataset.date;
          this._renderTripCalendar();
        });
      });

      const detailBox = root.getElementById("trip-cal-day-detail");
      const dayItems = this._selectedTripCalDate ? byDate.get(this._selectedTripCalDate) || [] : [];
      if (dayItems.length) {
        this._renderTripList(detailBox, dayItems);
      } else {
        detailBox.innerHTML = `<div class="empty-note">${
          this._selectedTripCalDate
            ? this._t("no_trip_on_day", { d: formatDeDate(this._selectedTripCalDate) })
            : this._t("tap_day_trip")
        }</div>`;
      }
    }

    _renderStatsSheet() {
      const root = this.shadowRoot;
      const sum = this._computeStatsSummary();

      root.querySelectorAll("#stats-tabs .seg-tab").forEach((b) => {
        b.classList.toggle("active", b.dataset.tab === this._statsTab);
      });
      root.getElementById("stats-pane-usage").classList.toggle("hidden", this._statsTab !== "usage");
      root.getElementById("stats-pane-trips").classList.toggle("hidden", this._statsTab !== "trips");
      root.getElementById("stats-pane-costs").classList.toggle("hidden", this._statsTab !== "costs");

      const effConsUnit = this._effectiveConsumptionUnit();
      root.querySelectorAll("#st-unit-toggle .mini-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.unit === effConsUnit);
      });

      const badge = root.getElementById("stats-source-badge");
      if (this._tripsSource === "integration" || this._chargesSource === "integration") {
        badge.textContent = this._t("src_stats_int");
        badge.classList.remove("hidden");
      } else if (this._tripsSource === "json" || this._chargesSource === "json") {
        badge.textContent = this._t("src_stats_json");
        badge.classList.remove("hidden");
      } else if (this._tripsSource === "ha_history" || this._chargesSource === "ha_history") {
        badge.textContent = this._t("src_stats_ha");
        badge.classList.remove("hidden");
      } else if (this._tripsSource === "demo" && !this._odoDaily.length) {
        badge.textContent = this._t("src_stats_demo");
        badge.classList.remove("hidden");
      } else {
        badge.classList.add("hidden");
      }

      const dUnit = this._distUnit();
      const daysShort = this._daysShort();

      if (this._statsTab === "usage") {
        // 1. 7-Tage-Fahrleistung inkl. Tagesverbrauch im Tooltip beim Klick
        const rawDays = this._odoDaily.length
          ? this._odoDaily.map((d) => {
              const dt = new Date(`${d.date}T12:00:00`);
              const lbl = Number.isNaN(dt.getTime()) ? d.label : daysShort[(dt.getDay() + 6) % 7];
              return { ...d, label: lbl };
            })
          : Array.from({ length: 7 }, (_, i) => {
              const d = new Date();
              d.setDate(d.getDate() - (6 - i));
              const iso = toIsoDate(d);
              const km = this._trips.filter((t) => t.date === iso).reduce((s, t) => s + t.km, 0);
              return { date: iso, label: daysShort[(d.getDay() + 6) % 7], value: km };
            });

        const barData = rawDays.map((d) => {
          const dayTrips = this._trips.filter((t) => t.date === d.date);
          const withE = dayTrips.filter((t) => t.kwh > 0 && t.km > 0);
          const eKm = withE.reduce((s, t) => s + t.km, 0);
          const eKwh = withE.reduce((s, t) => s + t.kwh, 0);
          const dayCons = eKm >= 3 && eKwh > 0 ? (eKwh / eKm) * 100 : sum.avgCons;
          const dispVal = Math.round(this._convDist(d.value) * 10) / 10;
          const consLabel = d.value > 0 ? ` · ${this._fmtConsumptionVal(dayCons)} ${this._consumptionUnitLabel()}` : "";
          return {
            ...d,
            value: dispVal,
            pillText: `${fmtNum(dispVal, dispVal >= 100 ? 0 : 1)} ${dUnit}${consLabel}`,
          };
        });

        const total7 = barData.reduce((s, x) => s + x.value, 0);
        root.getElementById("st-week-km").textContent = `${fmtNum(total7, 1)} ${dUnit}`;

        this._renderBarChart(
          root.getElementById("st-mileage-bars"),
          barData, dUnit, this._activeBarIdx,
          (idx) => {
            this._activeBarIdx = idx;
            this._renderStatsSheet();
          }
        );

        // 2. Zeitraum-Umschalter: Monatlich / Jährlich / Absolut + Auswahl vergangener Monate/Jahre
        root.querySelectorAll("#st-period-toggle .mini-pill").forEach((b) => {
          b.classList.toggle("active", b.dataset.period === this._statsPeriodMode);
        });

        const navRow = root.getElementById("st-period-nav");
        const prevBtn = root.getElementById("st-period-prev");
        const nextBtn = root.getElementById("st-period-next");
        const navLbl = root.getElementById("st-period-label");

        if (this._statsPeriodMode === "all") {
          navRow.classList.add("hidden");
        } else {
          navRow.classList.remove("hidden");
          const list = this._statsPeriodMode === "month" ? this._getAvailableMonths() : this._getAvailableYears();
          const curVal = this._statsPeriodMode === "month" ? this._statsSelectedMonth : this._statsSelectedYear;
          let idx = list.indexOf(curVal);
          if (idx === -1) {
            idx = 0;
            if (this._statsPeriodMode === "month") this._statsSelectedMonth = list[0];
            else this._statsSelectedYear = list[0];
          }
          navLbl.textContent =
            this._statsPeriodMode === "month"
              ? this._formatMonthLabel(list[idx])
              : this._t("calendar_year", { y: list[idx] });
          prevBtn.disabled = idx >= list.length - 1;
          nextBtn.disabled = idx <= 0;
        }

        const pStats = this._computePeriodStats();
        const pDispDist = this._convDist(pStats.km);
        root.getElementById("st-avg-cons").textContent = this._fmtConsumptionVal(pStats.cons);
        root.getElementById("st-avg-cons-unit").textContent = this._consumptionUnitLabel();
        root.getElementById("st-cons-sub").textContent = `${fmtNum(pStats.totalKwh, 0)} kWh · ${pStats.periodLabel}`;

        root.getElementById("st-period-km").textContent = `${fmtNum(pDispDist, pDispDist >= 100 ? 0 : 1)} ${dUnit}`;
        const tripWord = pStats.tripCount === 1 ? this._t("trip_one") : this._t("trip_many");
        root.getElementById("st-period-km-sub").textContent = `${pStats.tripCount} ${tripWord} · ${pStats.periodLabel}`;

        const trendSeries = this._buildPeriodConsumptionSeries();
        root.getElementById("st-cons-trend-title").textContent = trendSeries.title;
        root.getElementById("st-cons-trend-sub").textContent = trendSeries.sub;
        this._renderPeriodConsumptionChart(root.getElementById("st-cons-trend-chart"), trendSeries);

        // 3. Dynamische Jahreskilometer-/-meilen-Schätzung
        root.getElementById("st-proj-title").textContent = this._t(
          this._isImperialDist() ? "annual_est_title_mi" : "annual_est_title",
          { y: pStats.selYearNum }
        );
        root.getElementById("st-proj-km").textContent = `~${this._fmtDist(pStats.projectedYearKm, 0)}`;
        root.getElementById("st-proj-sub").textContent = pStats.projectionSub;

        // 4. Bordcomputer-Verbrauchskalibrierung (einheiten- & sprachabhängig)
        const calInfo = this._getConsumptionBaselineInfo();
        const calSubEl = root.getElementById("st-cons-cal-sub");
        const calResetBtn = root.getElementById("st-cons-cal-reset");
        const calDistUnitEl = root.getElementById("st-cons-cal-dist-unit");
        const calConsUnitEl = root.getElementById("st-cons-cal-cons-unit");
        const calDistInp = root.getElementById("st-cons-cal-dist");
        const calConsInp = root.getElementById("st-cons-cal-val");
        const cUnitLbl = this._consumptionUnitLabel();
        const cUnitCode = this._effectiveConsumptionUnit();

        if (calDistUnitEl) calDistUnitEl.textContent = dUnit;
        if (calConsUnitEl) calConsUnitEl.textContent = cUnitLbl;
        if (calConsInp) {
          const cStep = cUnitCode === "wh_km" || cUnitCode === "wh_mi" ? "1" : cUnitCode === "mi_kwh" ? "0.01" : "0.1";
          calConsInp.step = cStep;
          if (root.activeElement !== calConsInp && !calConsInp.value) {
            const phVal = calInfo.active ? calInfo.kwh_100 : sum.avgCons;
            calConsInp.placeholder = this._fmtConsumptionVal(phVal);
          }
        }
        if (calDistInp && root.activeElement !== calDistInp && !calDistInp.value) {
          const phKm = calInfo.active ? calInfo.km : Math.max(100, Math.round(sum.tripKmTotal || 1000));
          calDistInp.placeholder = fmtNum(this._convDist(phKm), 0);
        }
        if (calResetBtn) calResetBtn.classList.toggle("hidden", !calInfo.active);
        // 4b. Verbrauch & Streckenanteil nach Straßenart für gewählten Zeitraum (Monatlich / Jährlich / Absolut)
        const rcStatsList = root.getElementById("st-road-class-list");
        if (rcStatsList) {
          const pPrefix =
            this._statsPeriodMode === "month"
              ? this._statsSelectedMonth
              : this._statsPeriodMode === "year"
              ? this._statsSelectedYear
              : "";
          const pTrips = pPrefix ? this._trips.filter((tr) => tr.date?.startsWith(pPrefix)) : this._trips;
          const rcData = this._computePeriodRoadStats(pTrips, pStats.cons || sum.avgCons);
          const colors = { urban: "#10b981", rural: "#3b82f6", motorway: "#f59e0b" };
          rcStatsList.innerHTML = rcData.items
            .map((it) => {
              const consTxt =
                it.consKwh100 !== null
                  ? `${this._fmtConsumptionVal(it.consKwh100)} ${cUnitLbl}`
                  : `– ${cUnitLbl}`;
              const kmTxt = this._fmtDist(it.km, it.km >= 10 || it.km === 0 ? 0 : 1);
              const subTxt = this._t("road_share_sub", { pct: fmtNum(it.sharePct, 0), km: kmTxt });
              return `
                <div style="display:flex;flex-direction:column;gap:4px;">
                  <div class="sheet-row" style="font-size:12.5px;">
                    <span style="display:inline-flex;align-items:center;gap:6px;font-weight:600;">
                      <span style="width:8px;height:8px;border-radius:50%;background:${colors[it.key] || "var(--ev-accent)"};display:inline-block;"></span>
                      ${it.label}
                    </span>
                    <span style="font-variant-numeric:tabular-nums;font-weight:700;">${consTxt}</span>
                  </div>
                  <div class="sheet-sub" style="font-size:11.5px;margin-top:-2px;">${subTxt}</div>
                  <div style="height:5px;border-radius:999px;background:var(--ev-tile-border);overflow:hidden;">
                    <div style="height:100%;width:${Math.min(100, Math.max(0, it.sharePct))}%;background:${colors[it.key] || "var(--ev-accent)"};border-radius:999px;"></div>
                  </div>
                </div>`;
            })
            .join("");
        }

        if (calSubEl) {
          if (calInfo.active) {
            const deltaPart =
              calInfo.deltaKm >= 0.5
                ? this._t("cons_cal_delta", { d: this._fmtDist(calInfo.deltaKm, calInfo.deltaKm >= 100 ? 0 : 1) })
                : "";
            calSubEl.textContent = this._t("cons_cal_active", {
              dist: this._fmtDist(calInfo.km, calInfo.km >= 100 ? 0 : 1),
              cons: this._fmtConsumptionVal(calInfo.kwh_100),
              u: cUnitLbl,
              delta: deltaPart,
            });
          } else {
            calSubEl.textContent = this._t("cons_cal_hint");
          }
        }
      }

      if (this._statsTab === "trips") {
        const canMerge = this._tripsSource === "integration" && this._trips.length >= 2;
        const mToggle = root.getElementById("trip-merge-toggle");
        const mBar = root.getElementById("trip-merge-bar");
        const mConfirm = root.getElementById("trip-merge-confirm");
        const mConfirmLbl = root.getElementById("trip-merge-confirm-lbl");
        if (!canMerge && this._tripMergeMode) {
          this._tripMergeMode = false;
          this._tripMergeSelectedIds.clear();
        }
        const rnBtn = root.getElementById("trip-refresh-names");
        const rnLbl = root.getElementById("trip-refresh-names-lbl");
        const canRefreshNames = this._tripsSource === "integration" && this._trips.length > 0;
        const rnBusy = Boolean(this._nameRefreshActive || this._integrationEntry?.geo_refresh_running);
        if (rnBtn) {
          rnBtn.classList.toggle("hidden", !canRefreshNames);
          rnBtn.classList.toggle("active", rnBusy);
          rnBtn.disabled = rnBusy;
        }
        if (rnLbl) {
          rnLbl.textContent = rnBusy ? this._t("refresh_names_busy") : this._t("refresh_names_btn");
        }
        if (mToggle) {
          mToggle.classList.toggle("hidden", !canMerge);
          mToggle.classList.toggle("active", this._tripMergeMode);
        }
        if (mBar) {
          mBar.classList.toggle("hidden", !this._tripMergeMode);
        }
        const selCount = this._tripMergeSelectedIds.size;
        if (mConfirm) mConfirm.disabled = selCount < 2;
        if (mConfirmLbl) mConfirmLbl.textContent = this._t("merge_confirm_btn", { n: Math.max(2, selCount) });

        root.querySelectorAll("#trip-view-toggle .mini-pill").forEach((b) => {
          b.classList.toggle("active", b.dataset.view === this._tripView);
        });
        root.getElementById("trip-cal-wrap").classList.toggle("hidden", this._tripView !== "calendar");
        root.getElementById("trip-list-wrap").classList.toggle("hidden", this._tripView !== "list");

        this._renderTripTagBarAndSummary();
        const filteredTrips = this._selectedTripTag
          ? this._trips.filter((tr) => Array.isArray(tr.tags) && this._getTripEffectiveTags(tr).some((tg) => tg.toLowerCase() === this._selectedTripTag.toLowerCase()))
          : this._trips;
        if (this._tripView === "calendar" && !this._selectedTripTag) {
          this._renderTripCalendar();
        } else {
          if (this._selectedTripTag) {
            root.getElementById("trip-cal-wrap").classList.add("hidden");
            root.getElementById("trip-list-wrap").classList.remove("hidden");
          }
          this._renderTripList(root.getElementById("st-trips-list"), filteredTrips);
        }
      }

      if (this._statsTab === "costs") {
        const acCost = this._charges.filter((c) => c.type === "AC").reduce((s, c) => s + c.cost, 0);
        const dcCost = this._charges.filter((c) => c.type === "DC").reduce((s, c) => s + c.cost, 0);
        const abos = this._ensureAbosLoaded();
        const aboTotal = sum.abo;
        const totalAll = acCost + dcCost + aboTotal;

        root.getElementById("st-cost-100").textContent = this._fmtMoney(sum.costPer100Disp, 2);
        root.getElementById("st-cost-100-sub").textContent = aboTotal > 0 ? this._t("effective_incl_abo") : this._t("effective");
        root.getElementById("st-cost-kwh").textContent = this._fmtSubUnitPrice(sum.avgPrice, 1);
        root.getElementById("st-cost-total-kwh").textContent =
          aboTotal > 0
            ? this._t("pure_price_sub", { p: this._fmtSubUnitPrice(sum.pureAvgPrice, 1), kwh: fmtNum(sum.totalChargedKwh, 1) })
            : this._t("charged_kwh_sub", { kwh: fmtNum(sum.totalChargedKwh, 1) });

        const segments = [
          { label: this._t("dc_fast_lbl"), value: dcCost, display: this._fmtMoney(dcCost, 2), color: "var(--ev-accent)" },
          { label: this._t("ac_charge_lbl"), value: acCost, display: this._fmtMoney(acCost, 2), color: "#38bdf8" },
        ];
        if (aboTotal > 0) {
          segments.push({ label: this._t("subs_lbl"), value: aboTotal, display: this._fmtMoney(aboTotal, 2), color: "#f59e0b" });
        }

        this._renderDonutChart(
          root.getElementById("st-cost-donut"),
          segments, this._fmtMoney(totalAll, 0), this._t("total_lbl")
        );

        const todayIso = toIsoDate(new Date());
        const isOnceForm = this._aboFormType === "once";
        root.querySelectorAll("#st-abo-type-toggle .mini-pill").forEach((b) => {
          b.classList.toggle("active", b.dataset.abotype === this._aboFormType);
        });
        root.getElementById("st-abo-name-input").placeholder = isOnceForm
          ? this._t("sub_ph_once")
          : this._t("sub_ph_rec");
        root.getElementById("st-abo-end-wrap").classList.toggle("hidden", isOnceForm);
        root.getElementById("st-abo-once-end-wrap").classList.toggle("hidden", !isOnceForm);
        const chgWrap = root.getElementById("st-abo-charge-wrap");
        const chgSel = root.getElementById("st-abo-charge-select");
        if (chgWrap) chgWrap.classList.toggle("hidden", !isOnceForm);
        if (chgSel && isOnceForm) {
          const curVal = chgSel.value || "";
          const opts = [
            `<option value="">Automatisch im 1-Monats-Zeitraum (DC / Anbieter)</option>`,
            ...(this._charges || []).slice(0, 40).map((c, i) => {
              const cid = String(c.id || c.ts || i);
              const lbl = `${formatDeDate(c.date)}${c.time ? ` ${c.time}` : ""} · ${c.location || "Ladung"} (${c.type}, +${fmtNum(c.kwh, 1)} kWh)`;
              return `<option value="${cid}">${lbl}</option>`;
            }),
          ];
          chgSel.innerHTML = opts.join("");
          chgSel.value = curVal;
        }
        const startInp = root.getElementById("st-abo-start-input");
        if (startInp && !startInp.value) startInp.value = todayIso;
        this._updateAboFormPreview();

        root.getElementById("st-abo-total").textContent = this._t("subs_summary", {
          m: this._fmtMoney(sum.aboActiveMonthly, 2),
          t: this._fmtMoney(aboTotal, 2),
        });
        const aboListEl = root.getElementById("st-abo-list");
        if (!abos.length) {
          aboListEl.innerHTML = `<div class="empty-note" style="padding:6px 4px;">${this._t("no_subs")}</div>`;
        } else {
          aboListEl.innerHTML = abos
            .map((a) => {
              const info = this._getAboBillingInfo(a, todayIso);
              const isOnce = a.billingType === "once";
              const isConfirmDel = this._aboDeleteConfirmId === a.id;

              let badgeHtml = "";
              let dotCls = "";
              let rowEnded = false;
              if (info.isFuture) {
                badgeHtml = `<span class="abo-badge planned">${this._t("sub_planned")}</span>`;
                dotCls = "once";
              } else if (isOnce) {
                badgeHtml = info.isRunning
                  ? `<span class="abo-badge once">${this._t("sub_active_1m")}</span>`
                  : `<span class="abo-badge once">${this._t("sub_once")}</span>`;
                dotCls = "once";
                rowEnded = info.isExpired;
              } else if (info.isCanceled) {
                badgeHtml = info.isExpired
                  ? `<span class="abo-badge ended">${this._t("sub_ended")}</span>`
                  : `<span class="abo-badge ended">${this._t("sub_canceled")}</span>`;
                dotCls = "ended";
                rowEnded = true;
              } else {
                badgeHtml = `<span class="abo-badge active">${this._t("sub_active")}</span>`;
              }

              const startLbl = formatDeDate(info.periodStart);
              const endLbl = formatDeDate(info.periodEnd);
              const amtFmt = this._fmtMoney(a.amount, 2);
              let periodLine = "";
              if (info.isFuture) {
                periodLine = this._t("sub_line_future", { s: startLbl, e: endLbl });
              } else if (isOnce) {
                periodLine = this._t("sub_line_once", { s: startLbl, e: endLbl });
              } else if (info.isCanceled) {
                periodLine = info.isExpired
                  ? this._t("sub_line_ended", { s: startLbl, e: endLbl, c: info.cycles, a: amtFmt })
                  : this._t("sub_line_ending", { s: startLbl, e: endLbl, c: info.cycles, a: amtFmt });
              } else {
                periodLine = this._t("sub_line_active", { s: startLbl, e: endLbl, c: info.cycles, a: amtFmt });
              }

              let actionBtnHtml = "";
              if (!isOnce) {
                if (!info.isCanceled) {
                  actionBtnHtml = `<button type="button" class="abo-act-btn warn clickable" data-abo-cancel="${a.id}">${this._t("sub_cancel_btn")}</button>`;
                } else if (!info.isExpired) {
                  actionBtnHtml = `<button type="button" class="abo-act-btn clickable" data-abo-reactivate="${a.id}">${this._t("sub_resume_btn")}</button>`;
                }
              }

              const delBtnHtml = isConfirmDel
                ? `<button type="button" class="abo-del-confirm clickable" data-abo-del-confirm="${a.id}">${this._t("sub_delete_q")}</button>`
                : `<button type="button" class="abo-del-btn clickable" data-abo-del="${a.id}">
                    <ha-icon icon="mdi:trash-can-outline"></ha-icon>
                  </button>`;

              return `
                <div class="abo-row ${rowEnded ? "is-ended" : ""}">
                  <div class="abo-main">
                    <div class="abo-title-line">
                      <span class="abo-dot ${dotCls}"></span>
                      <span class="abo-name">${a.name}</span>
                      ${badgeHtml}
                    </div>
                    <div class="abo-sub">${periodLine}</div>
                  </div>
                  <div class="abo-right">
                    <div class="abo-amount-col">
                      <b class="abo-price">${this._fmtMoney(info.total, 2)}</b>
                      ${!isOnce ? `<span class="abo-rate">${this._t("sub_per_mo", { v: amtFmt })}</span>` : ""}
                    </div>
                    <div class="abo-actions">
                      ${actionBtnHtml}
                      ${delBtnHtml}
                    </div>
                  </div>
                </div>`;
            })
            .join("");

          aboListEl.querySelectorAll("[data-abo-cancel]").forEach((btn) => {
            btn.addEventListener("click", () => this._cancelAbo(btn.dataset.aboCancel));
          });
          aboListEl.querySelectorAll("[data-abo-reactivate]").forEach((btn) => {
            btn.addEventListener("click", () => this._reactivateAbo(btn.dataset.aboReactivate));
          });
          aboListEl.querySelectorAll("[data-abo-del]").forEach((btn) => {
            btn.addEventListener("click", () => {
              this._aboDeleteConfirmId = btn.dataset.aboDel;
              this._renderStatsSheet();
            });
          });
          aboListEl.querySelectorAll("[data-abo-del-confirm]").forEach((btn) => {
            btn.addEventListener("click", () => this._removeAbo(btn.dataset.aboDelConfirm));
          });
        }

        const costListEl = root.getElementById("st-cost-charges-list");
        if (!this._charges.length) {
          costListEl.innerHTML = `<div class="empty-note">${this._t("no_charges")}</div>`;
        } else {
          costListEl.innerHTML = this._charges
            .map((c) => {
              const rate = c.kwh > 0 ? `${this._fmtSubUnitPrice(c.cost / c.kwh, 1)}/kWh` : "";
              return `
                <button type="button" class="hist-row charge-row clickable" data-cost-charge-idx="${c._idx}">
                  <div class="hist-left">
                    <span class="type-badge ${c.type === "DC" ? "dc" : "ac"}">${c.type}</span>
                    <div class="hist-text">
                      <div class="hist-title">${c.location}</div>
                      <div class="hist-sub">${formatDeDate(c.date)}${c.time ? ` · ${c.time}` : ""} · +${fmtNum(c.kwh, 1)} kWh${
                c.costManual ? " · ✓" : ""
              }</div>
                    </div>
                  </div>
                  <div class="hist-right-wrap">
                    <div class="hist-right">
                      <div class="hist-val">${this._fmtMoney(c.cost, 2)}</div>
                      <div class="hist-sub">${rate}</div>
                    </div>
                    <ha-icon class="row-chev" icon="mdi:pencil-outline"></ha-icon>
                  </div>
                </button>`;
            })
            .join("");
          costListEl.querySelectorAll("[data-cost-charge-idx]").forEach((btn) => {
            btn.addEventListener("click", () => this._openChargeCurve(Number(btn.dataset.costChargeIdx)));
          });
        }
      }
    }

    /* ===============================================================
       DOM & STYLES
       =============================================================== */
    _buildDOM() {
      const c = this._config;
      const layoutClass = `layout-${c.layout || "auto"}`;
      const posClass = `car-${c.car_position || "left"}`;
      const accent = c.accent_color || "#34E887";
      const fontStack =
        c.use_kodchasan !== false
          ? `'Kodchasan', system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`
          : `var(--paper-font-body1_-_font-family, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif)`;

      this.shadowRoot.innerHTML = `
        <link rel="stylesheet" href="${LEAFLET_CSS_URL}" />
        <style>
          :host { display: block; container-type: inline-size; font-family: ${fontStack}; }
          button { appearance: none; -webkit-appearance: none; font: inherit; color: inherit; text-align: left; }

          .ev-root {
            --ev-accent: ${accent};
            --ev-accent-text: #0d1210;
            --ev-climate: #0284c7;
            --ev-plugged-fg: #b45309;
            --ev-radius: 28px;
            --ev-tile-radius: 20px;

            --ev-bg: #f6f7f9;
            --ev-sheet-bg: #f6f7f9;
            --ev-tile-bg: #ffffff;
            --ev-tile-hover: #eef1f5;
            --ev-text: #151920;
            --ev-muted: #6b7280;
            --ev-accent-fg: color-mix(in srgb, var(--ev-accent) 62%, #0a140f);
            --ev-accent-soft: color-mix(in srgb, var(--ev-accent) 22%, transparent);
            --ev-bar-muted: color-mix(in srgb, var(--ev-accent) 30%, #d1d5db);
            --ev-border: rgba(17, 24, 39, 0.08);
            --ev-tile-border: rgba(17, 24, 39, 0.07);
            --ev-track: rgba(17, 24, 39, 0.10);
            --ev-track-light: rgba(17, 24, 39, 0.12);
            --ev-shadow: 0 12px 30px rgba(15, 23, 42, 0.08);
            --ev-aura-idle: 0.10;
            --ev-aura-charge: 0.24;
            color-scheme: light;
          }

          :host([data-theme="dark"]) .ev-root,
          .ev-root.is-dark {
            --ev-climate: #38bdf8;
            --ev-plugged-fg: #fbbf24;
            --ev-bg: #111316;
            --ev-sheet-bg: #14171c;
            --ev-tile-bg: #1b1f25;
            --ev-tile-hover: #232831;
            --ev-text: #f5f7fa;
            --ev-muted: #8b93a1;
            --ev-accent-fg: var(--ev-accent);
            --ev-accent-soft: color-mix(in srgb, var(--ev-accent) 16%, transparent);
            --ev-bar-muted: color-mix(in srgb, var(--ev-accent) 26%, #14171c);
            --ev-border: rgba(255, 255, 255, 0.08);
            --ev-tile-border: rgba(255, 255, 255, 0.06);
            --ev-track: rgba(255, 255, 255, 0.10);
            --ev-track-light: rgba(255, 255, 255, 0.12);
            --ev-shadow: 0 16px 38px rgba(0, 0, 0, 0.42);
            --ev-aura-idle: 0.14;
            --ev-aura-charge: 0.32;
            color-scheme: dark;
          }

          .card {
            position: relative;
            border-radius: var(--ev-radius);
            padding: 20px;
            overflow: hidden;
            box-sizing: border-box;
            background: var(--ev-bg);
            color: var(--ev-text);
            border: 1px solid var(--ev-border);
            box-shadow: var(--ev-shadow);
            transition: background 0.25s ease, color 0.25s ease, border-color 0.25s ease;
          }

          .hidden { display: none !important; }
          .clickable { cursor: pointer; transition: background 0.18s ease, transform 0.12s ease, border-color 0.2s ease, box-shadow 0.2s ease; }
          .clickable:active { transform: scale(0.98); }

          .tiles-grid {
            --ev-row-h: 76px;
            --ev-gap: 10px;
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            grid-auto-rows: minmax(var(--ev-row-h), auto);
            grid-auto-flow: dense;
            gap: var(--ev-gap);
            position: relative;
            z-index: 1;
            align-items: stretch;
          }

          .tile-slot {
            min-width: 0;
            display: flex;
            flex-direction: column;
            box-sizing: border-box;
            container-type: inline-size;
            container-name: evtile;
          }
          /* Einheitliche feste Rasterhöhen: 1 Zeile = 76 px, 2 Zeilen = 162 px (orientiert an 2×2 Akku-Kachel) */
          .tile-slot[data-size="1x1"] { grid-column: span 1; grid-row: span 1; height: var(--ev-row-h); }
          .tile-slot[data-size="2x1"] { grid-column: span 2; grid-row: span 1; height: var(--ev-row-h); }
          .tile-slot[data-size="4x1"] { grid-column: span 4; grid-row: span 1; height: var(--ev-row-h); }
          .tile-slot[data-size="2x2"] { grid-column: span 2; grid-row: span 2; height: calc(var(--ev-row-h) * 2 + var(--ev-gap)); }
          .tile-slot[data-size="4x2"] { grid-column: span 4; grid-row: span 2; height: calc(var(--ev-row-h) * 2 + var(--ev-gap)); }
          /* Vollbreite Fahrzeug-Hero darf vertikal natürlich wachsen, da sie alle 4 Spalten belegt */
          .tile-slot[data-tile="hero"][data-size="4x2"] {
            height: auto;
            min-height: calc(var(--ev-row-h) * 2 + var(--ev-gap));
          }
          .tile-slot.tile-user-hidden { display: none !important; }

          .tile-slot > button,
          .tile-slot > .tile-hero-inner {
            height: 100%;
            overflow: hidden;
          }

          .tile-hero-inner {
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            gap: 10px;
            width: 100%;
            box-sizing: border-box;
          }

          /* Symbol-only Helpers (nur sichtbar bei 1x1) */
          .tile-only-icon,
          .hero-only-btn {
            display: none;
          }

          /* ===== 1x1: NUR SYMBOL (alle Kacheln, exakt 76 px hoch) ===== */
          .tile-slot[data-size="1x1"] > button {
            padding: 0;
            align-items: center;
            justify-content: center;
          }
          .tile-slot[data-size="1x1"] .icon-badge,
          .tile-slot[data-size="1x1"] .tile-only-icon {
            width: 40px;
            height: 40px;
            border-radius: 13px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            background: var(--ev-accent-soft);
            color: var(--ev-accent-fg);
          }
          .tile-slot[data-size="1x1"] .icon-badge ha-icon,
          .tile-slot[data-size="1x1"] .tile-only-icon ha-icon {
            --mdc-icon-size: 22px;
          }

          /* Hero 1x1 */
          .tile-slot[data-tile="hero"][data-size="1x1"] .tile-hero-inner { display: none; }
          .tile-slot[data-tile="hero"][data-size="1x1"] .hero-only-btn {
            display: flex;
            width: 100%;
            height: 100%;
            align-items: center;
            justify-content: center;
            border-radius: var(--ev-tile-radius);
            background: var(--ev-tile-bg);
            border: 1px solid var(--ev-tile-border);
            padding: 0;
            box-sizing: border-box;
          }
          .tile-slot[data-tile="hero"][data-size="1x1"] .hero-only-btn:hover { background: var(--ev-tile-hover); }
          .tile-slot[data-tile="hero"][data-size="1x1"] .hero-only-btn.is-charging {
            border-color: color-mix(in srgb, var(--ev-accent) 55%, transparent);
          }
          .tile-slot[data-tile="hero"][data-size="1x1"] .hero-only-btn.is-charging .icon-badge {
            background: var(--ev-accent);
            color: var(--ev-accent-text);
          }

          /* Akku 1x1 */
          .tile-slot[data-tile="battery"][data-size="1x1"] .bat-comet-body,
          .tile-slot[data-tile="battery"][data-size="1x1"] .bar-wrap,
          .tile-slot[data-tile="battery"][data-size="1x1"] .battery-foot { display: none !important; }
          .tile-slot[data-tile="battery"][data-size="1x1"] .tile-only-icon { display: inline-flex; }
          .tile-slot[data-tile="battery"][data-size="1x1"] .tile-battery.is-charging {
            border-color: color-mix(in srgb, var(--ev-accent) 55%, transparent);
          }
          .tile-slot[data-tile="battery"][data-size="1x1"] .tile-battery.is-charging .tile-only-icon {
            background: var(--ev-accent);
            color: var(--ev-accent-text);
          }

          /* Verbrauch & Fahrtenbuch 1x1 */
          .tile-slot[data-tile="consumption"][data-size="1x1"] .tile-label-wrap > span:not(.icon-badge),
          .tile-slot[data-tile="consumption"][data-size="1x1"] .kpi-pill-tag,
          .tile-slot[data-tile="consumption"][data-size="1x1"] .kpi-body,
          .tile-slot[data-tile="trips"][data-size="1x1"] .tile-label-wrap > span:not(.icon-badge),
          .tile-slot[data-tile="trips"][data-size="1x1"] .kpi-pill-tag,
          .tile-slot[data-tile="trips"][data-size="1x1"] .kpi-body { display: none !important; }
          .tile-slot[data-tile="consumption"][data-size="1x1"] .kpi-head,
          .tile-slot[data-tile="trips"][data-size="1x1"] .kpi-head,
          .tile-slot[data-tile="consumption"][data-size="1x1"] .tile-label-wrap,
          .tile-slot[data-tile="trips"][data-size="1x1"] .tile-label-wrap { justify-content: center; gap: 0; width: 100%; }

          /* Klima & Laden 1x1 */
          .tile-slot[data-tile="climate"][data-size="1x1"] .action-text,
          .tile-slot[data-tile="climate"][data-size="1x1"] .action-chevron,
          .tile-slot[data-tile="charge"][data-size="1x1"] .action-text,
          .tile-slot[data-tile="charge"][data-size="1x1"] .action-chevron { display: none; }
          .tile-slot[data-tile="climate"][data-size="1x1"] .action-left,
          .tile-slot[data-tile="charge"][data-size="1x1"] .action-left { justify-content: center; gap: 0; }

          /* Standort 1x1 */
          .tile-slot[data-tile="location"][data-size="1x1"] .loc-map-bg,
          .tile-slot[data-tile="location"][data-size="1x1"] .loc-text-col,
          .tile-slot[data-tile="location"][data-size="1x1"] .route-pill { display: none; }
          .tile-slot[data-tile="location"][data-size="1x1"] .loc-left { justify-content: center; gap: 0; }

          /* ===== GRÖSSEN-ANPASSUNGEN (2x1 = 76 px, 4x1 = 76 px, 2x2 = 162 px, 4x2 = 162 px) ===== */
          /* Hero */
          .tile-slot[data-tile="hero"][data-size="2x2"] .tile-hero-inner { gap: 4px; }
          .tile-slot[data-tile="hero"][data-size="2x2"] .car-stage { min-height: 0; flex: 1; padding: 0; }
          .tile-slot[data-tile="hero"][data-size="2x2"] .hero-car { max-height: 98px; }
          .tile-slot[data-tile="hero"][data-size="2x2"] .car-title { font-size: 16px; }
          .tile-slot[data-tile="hero"][data-size="2x2"] .odo-center-wrap { display: none !important; }

          .tile-slot[data-tile="hero"][data-size="2x1"] .tile-hero-inner {
            flex-direction: row; align-items: center; gap: 8px; padding: 8px 10px;
            border-radius: var(--ev-tile-radius); background: var(--ev-tile-bg);
            border: 1px solid var(--ev-tile-border);
          }
          .tile-slot[data-tile="hero"][data-size="2x1"] .hero-top { flex: 0 1 auto; min-width: 0; flex-direction: column; gap: 2px; }
          .tile-slot[data-tile="hero"][data-size="2x1"] .status-pill,
          .tile-slot[data-tile="hero"][data-size="2x1"] .car-subtitle,
          .tile-slot[data-tile="hero"][data-size="2x1"] .odo-center-wrap { display: none !important; }
          .tile-slot[data-tile="hero"][data-size="2x1"] .car-title { font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .tile-slot[data-tile="hero"][data-size="2x1"] .car-stage { min-height: 0; height: 56px; flex: 1; padding: 0; }
          .tile-slot[data-tile="hero"][data-size="2x1"] .hero-car { max-height: 54px; }

          .tile-slot[data-tile="hero"][data-size="4x1"] .tile-hero-inner {
            flex-direction: row; align-items: center; gap: 12px;
          }
          .tile-slot[data-tile="hero"][data-size="4x1"] .hero-top { flex: 0 0 auto; flex-direction: column; gap: 4px; }
          .tile-slot[data-tile="hero"][data-size="4x1"] .car-subtitle,
          .tile-slot[data-tile="hero"][data-size="4x1"] .odo-center-wrap { display: none !important; }
          .tile-slot[data-tile="hero"][data-size="4x1"] .car-stage { min-height: 0; height: 64px; flex: 1; padding: 0; }
          .tile-slot[data-tile="hero"][data-size="4x1"] .hero-car { max-height: 64px; }

          /* Akku (Ladebalken; 2x1 = kompaktes Querlayout halb so hoch wie 2x2) */
          .tile-slot[data-tile="battery"][data-size="2x1"] .tile-battery {
            padding: 8px 12px;
            gap: 5px;
            justify-content: center;
          }
          .tile-slot[data-tile="battery"][data-size="2x1"] .battery-foot,
          .tile-slot[data-tile="battery"][data-size="2x1"] .mini-spark-col { display: none !important; }
          .tile-slot[data-tile="battery"][data-size="2x1"] .bat-comet-body { gap: 8px; }
          .tile-slot[data-tile="battery"][data-size="2x1"] .bat-metrics-col {
            flex-direction: row;
            align-items: flex-end;
            justify-content: space-between;
            flex: 1;
            gap: 6px;
          }
          .tile-slot[data-tile="battery"][data-size="2x1"] #range-inline-wrap { text-align: right; }
          .tile-slot[data-tile="battery"][data-size="2x1"] .bat-metric-lbl { font-size: 9.5px; }
          .tile-slot[data-tile="battery"][data-size="2x1"] .soc-big { font-size: 19px; margin-top: 1px; }
          .tile-slot[data-tile="battery"][data-size="2x1"] .soc-big span { font-size: 11px; }
          .tile-slot[data-tile="battery"][data-size="2x1"] .range-inline { font-size: 14.5px; margin-top: 1px; }
          .tile-slot[data-tile="battery"][data-size="2x1"] .range-inline span { font-size: 10px; }
          .tile-slot[data-tile="battery"][data-size="2x1"] .bar-wrap { gap: 0; }
          .tile-slot[data-tile="battery"][data-size="2x1"] .bar-track { height: 7px; }

          .tile-slot[data-tile="battery"][data-size="4x1"] .tile-battery { padding: 8px 16px; gap: 5px; justify-content: center; }
          .tile-slot[data-tile="battery"][data-size="4x1"] .battery-foot { display: none !important; }
          .tile-slot[data-tile="battery"][data-size="4x1"] .bat-metrics-col { flex-direction: row; align-items: center; gap: 20px; }
          .tile-slot[data-tile="battery"][data-size="4x1"] .soc-big { font-size: 21px; }
          .tile-slot[data-tile="battery"][data-size="4x1"] .range-inline { font-size: 15px; }
          .tile-slot[data-tile="battery"][data-size="4x1"] .mini-spark-col { height: 42px; }
          .tile-slot[data-tile="battery"][data-size="4x1"] .bar-track { height: 7px; }

          .tile-slot[data-tile="battery"][data-size="4x2"] .tile-battery { padding: 16px 20px; }
          .tile-slot[data-tile="battery"][data-size="4x2"] .soc-big { font-size: 30px; }
          .tile-slot[data-tile="battery"][data-size="4x2"] .range-inline { font-size: 19px; }
          .tile-slot[data-tile="battery"][data-size="4x2"] .mini-spark-col { height: 78px; }

          /* Verbrauch & Fahrtenbuch (2x1 passt exakt in 76 px mit dynamischem Mini-Graph rechts) */
          .tile-slot[data-tile="consumption"][data-size="2x1"] .kpi-tile,
          .tile-slot[data-tile="trips"][data-size="2x1"] .kpi-tile {
            padding: 8px 11px;
            gap: 3px;
            justify-content: space-between;
          }
          .tile-slot[data-tile="consumption"][data-size="2x1"] .tile-label-wrap,
          .tile-slot[data-tile="trips"][data-size="2x1"] .tile-label-wrap {
            font-size: 11px;
            gap: 6px;
          }
          .tile-slot[data-tile="consumption"][data-size="2x1"] .icon-badge,
          .tile-slot[data-tile="trips"][data-size="2x1"] .icon-badge {
            width: 22px;
            height: 22px;
            border-radius: 7px;
          }
          .tile-slot[data-tile="consumption"][data-size="2x1"] .icon-badge ha-icon,
          .tile-slot[data-tile="trips"][data-size="2x1"] .icon-badge ha-icon {
            --mdc-icon-size: 13px;
          }
          .tile-slot[data-tile="consumption"][data-size="2x1"] .kpi-value,
          .tile-slot[data-tile="trips"][data-size="2x1"] .kpi-value {
            font-size: 15.5px;
            line-height: 1.08;
          }
          .tile-slot[data-tile="consumption"][data-size="2x1"] .kpi-sub,
          .tile-slot[data-tile="trips"][data-size="2x1"] .kpi-sub {
            font-size: 10.5px;
            line-height: 1.1;
            margin-top: 1px;
          }
          .tile-slot[data-tile="consumption"][data-size="2x1"] .kpi-viz,
          .tile-slot[data-tile="trips"][data-size="2x1"] .kpi-viz {
            width: 58px;
            height: 30px;
          }

          .tile-slot[data-tile="consumption"][data-size="2x2"] .kpi-tile,
          .tile-slot[data-tile="consumption"][data-size="4x2"] .kpi-tile,
          .tile-slot[data-tile="trips"][data-size="2x2"] .kpi-tile,
          .tile-slot[data-tile="trips"][data-size="4x2"] .kpi-tile { padding: 15px 17px; }
          .tile-slot[data-tile="consumption"][data-size="2x2"] .icon-badge,
          .tile-slot[data-tile="consumption"][data-size="4x2"] .icon-badge,
          .tile-slot[data-tile="trips"][data-size="2x2"] .icon-badge,
          .tile-slot[data-tile="trips"][data-size="4x2"] .icon-badge { width: 32px; height: 32px; border-radius: 10px; }
          .tile-slot[data-tile="consumption"][data-size="2x2"] .kpi-value,
          .tile-slot[data-tile="consumption"][data-size="4x2"] .kpi-value,
          .tile-slot[data-tile="trips"][data-size="2x2"] .kpi-value,
          .tile-slot[data-tile="trips"][data-size="4x2"] .kpi-value { font-size: 23px; }
          .tile-slot[data-tile="consumption"][data-size="2x2"] .kpi-body,
          .tile-slot[data-tile="trips"][data-size="2x2"] .kpi-body {
            flex-direction: column;
            align-items: stretch;
            gap: 8px;
          }
          .tile-slot[data-tile="consumption"][data-size="2x2"] .kpi-viz,
          .tile-slot[data-tile="trips"][data-size="2x2"] .kpi-viz {
            width: 100%;
            height: 44px;
            margin-left: 0;
          }
          .tile-slot[data-tile="consumption"][data-size="4x2"] .kpi-viz,
          .tile-slot[data-tile="trips"][data-size="4x2"] .kpi-viz {
            width: 148px;
            height: 62px;
          }
          .tile-slot[data-tile="consumption"][data-size="4x1"] .kpi-tile,
          .tile-slot[data-tile="trips"][data-size="4x1"] .kpi-tile {
            flex-direction: row; align-items: center; justify-content: space-between; gap: 14px; padding: 10px 16px;
          }
          .tile-slot[data-tile="consumption"][data-size="4x1"] .kpi-head,
          .tile-slot[data-tile="trips"][data-size="4x1"] .kpi-head { width: auto; gap: 8px; }
          .tile-slot[data-tile="consumption"][data-size="4x1"] .kpi-body,
          .tile-slot[data-tile="trips"][data-size="4x1"] .kpi-body { flex: 1; justify-content: flex-end; gap: 16px; }
          .tile-slot[data-tile="consumption"][data-size="4x1"] .kpi-metrics,
          .tile-slot[data-tile="trips"][data-size="4x1"] .kpi-metrics { text-align: right; }
          .tile-slot[data-tile="consumption"][data-size="4x1"] .kpi-viz,
          .tile-slot[data-tile="trips"][data-size="4x1"] .kpi-viz { width: 92px; height: 34px; }

          /* Klima & Laden */
          .tile-slot[data-tile="climate"][data-size="2x2"] .action-btn,
          .tile-slot[data-tile="climate"][data-size="4x2"] .action-btn,
          .tile-slot[data-tile="charge"][data-size="2x2"] .action-btn,
          .tile-slot[data-tile="charge"][data-size="4x2"] .action-btn {
            position: relative; flex-direction: column; align-items: flex-start; justify-content: space-between; padding: 16px;
          }
          .tile-slot[data-tile="climate"][data-size="2x2"] .action-left,
          .tile-slot[data-tile="climate"][data-size="4x2"] .action-left,
          .tile-slot[data-tile="charge"][data-size="2x2"] .action-left,
          .tile-slot[data-tile="charge"][data-size="4x2"] .action-left {
            flex-direction: column; align-items: flex-start; gap: 12px; width: 100%;
          }
          .tile-slot[data-tile="climate"][data-size="2x2"] .icon-badge,
          .tile-slot[data-tile="climate"][data-size="4x2"] .icon-badge,
          .tile-slot[data-tile="charge"][data-size="2x2"] .icon-badge,
          .tile-slot[data-tile="charge"][data-size="4x2"] .icon-badge { width: 38px; height: 38px; border-radius: 12px; }
          .tile-slot[data-tile="climate"][data-size="2x2"] .icon-badge ha-icon,
          .tile-slot[data-tile="climate"][data-size="4x2"] .icon-badge ha-icon,
          .tile-slot[data-tile="charge"][data-size="2x2"] .icon-badge ha-icon,
          .tile-slot[data-tile="charge"][data-size="4x2"] .icon-badge ha-icon { --mdc-icon-size: 20px; }
          .tile-slot[data-tile="climate"][data-size="2x2"] .action-title,
          .tile-slot[data-tile="climate"][data-size="4x2"] .action-title,
          .tile-slot[data-tile="charge"][data-size="2x2"] .action-title,
          .tile-slot[data-tile="charge"][data-size="4x2"] .action-title { font-size: 16px; }
          .tile-slot[data-tile="climate"][data-size="2x2"] .action-chevron,
          .tile-slot[data-tile="climate"][data-size="4x2"] .action-chevron,
          .tile-slot[data-tile="charge"][data-size="2x2"] .action-chevron,
          .tile-slot[data-tile="charge"][data-size="4x2"] .action-chevron { position: absolute; top: 16px; right: 14px; }

          /* Standort */
          .tile-slot[data-tile="location"][data-size="2x1"] .loc-card { padding: 10px 12px; }
          .tile-slot[data-tile="location"][data-size="2x1"] .route-pill { padding: 8px; }
          .tile-slot[data-tile="location"][data-size="2x1"] .route-pill span { display: none; }
          .tile-slot[data-tile="location"][data-size="2x2"] .loc-card {
            flex-direction: column; align-items: stretch; justify-content: space-between; padding: 15px;
          }
          .tile-slot[data-tile="location"][data-size="2x2"] .route-pill { justify-content: center; width: 100%; box-sizing: border-box; }
          .tile-slot[data-tile="location"][data-size="4x2"] .loc-card { padding: 18px 20px; }
          .tile-slot[data-tile="location"][data-size="4x2"] .loc-name { font-size: 16px; }
          .tile-slot[data-tile="location"][data-size="4x2"] .loc-map-bg { width: 58%; opacity: 0.22; }

          .hero-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
          .car-title { font-size: 20px; font-weight: 700; letter-spacing: -0.3px; line-height: 1.15; }
          .car-subtitle { font-size: 12px; font-weight: 500; color: var(--ev-muted); margin-top: 3px; }

          .status-pill {
            display: inline-flex; align-items: center; gap: 5px; padding: 6px 12px;
            border-radius: 999px; font-size: 11.5px; font-weight: 700; letter-spacing: 0.1px;
            flex-shrink: 0; border: 1px solid transparent; font-variant-numeric: tabular-nums;
          }
          .status-pill ha-icon { --mdc-icon-size: 14px; }
          .status-pill ha-icon.is-spinning { animation: spinSlow 0.9s linear infinite; }
          .pill-idle { background: var(--ev-tile-bg); color: var(--ev-muted); border-color: var(--ev-tile-border); }
          .pill-idle:hover { background: var(--ev-tile-hover); color: var(--ev-text); }
          .pill-plugged { background: rgba(245, 158, 11, 0.16); color: var(--ev-plugged-fg); border-color: rgba(245, 158, 11, 0.35); }
          .pill-charging {
            background: var(--ev-accent); color: var(--ev-accent-text);
            box-shadow: 0 0 18px color-mix(in srgb, var(--ev-accent) 45%, transparent);
            animation: pillGlow 2.4s ease-in-out infinite;
          }

          .odo-center-wrap { display: flex; justify-content: center; }
          .odo-pill {
            display: inline-flex; align-items: center; gap: 5px; padding: 4px 11px;
            border-radius: 999px; background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
            color: var(--ev-muted); font-size: 11.5px; font-weight: 600; font-variant-numeric: tabular-nums;
          }
          .odo-pill:hover { background: var(--ev-tile-hover); }
          .odo-pill ha-icon { --mdc-icon-size: 14px; color: var(--ev-accent-fg); }

          .car-stage { position: relative; width: 100%; min-height: 155px; display: flex; justify-content: center; align-items: center; padding: 2px 0; }
          .car-aura {
            position: absolute; width: 78%; height: 78%; border-radius: 50%;
            background: radial-gradient(circle, var(--ev-accent) 0%, transparent 70%);
            opacity: var(--ev-aura-idle); filter: blur(26px); pointer-events: none;
            transition: opacity 0.45s ease, transform 0.45s ease;
          }
          .car-stage.is-charging .car-aura { opacity: var(--ev-aura-charge); transform: scale(1.08); animation: auraBreath 3s ease-in-out infinite; }
          .car-btn { position: relative; z-index: 1; background: transparent; border: none; padding: 0; width: 100%; cursor: pointer; display: flex; justify-content: center; align-items: center; }
          .hero-car {
            width: 100%; max-width: 410px; max-height: 190px; object-fit: contain;
            transition: transform 0.22s ease, filter 0.35s ease;
            filter: drop-shadow(0 12px 18px rgba(0, 0, 0, 0.24));
            user-select: none; -webkit-user-drag: none;
          }
          .car-btn:hover .hero-car { transform: translateY(-2px) scale(1.015); }

          .bento-grid { display: grid; grid-template-columns: 1.18fr 1fr; gap: 10px; }

          .tile-battery {
            position: relative;
            width: 100%; background: var(--ev-tile-bg); color: var(--ev-text);
            border: 1px solid var(--ev-tile-border); border-radius: var(--ev-tile-radius);
            padding: 13px 14px; display: flex; flex-direction: column; justify-content: space-between;
            gap: 8px; min-width: 0; box-sizing: border-box; overflow: hidden;
          }
          .tile-battery:hover { background: var(--ev-tile-hover); }

          .bat-comet-body {
            position: relative;
            z-index: 1;
            display: flex;
            align-items: center;
            gap: 10px;
            width: 100%;
          }

          .bat-metrics-col {
            position: relative;
            z-index: 2;
            display: flex;
            flex-direction: column;
            justify-content: center;
            gap: 7px;
            min-width: 0;
            flex: 0 0 auto;
          }
          .bat-metric-lbl { font-size: 10.5px; font-weight: 600; color: var(--ev-muted); line-height: 1.1; }
          .soc-big { font-size: 24px; font-weight: 700; line-height: 1.05; letter-spacing: -0.6px; font-variant-numeric: tabular-nums; margin-top: 2px; }
          .soc-big span { font-size: 13px; font-weight: 600; opacity: 0.72; margin-left: 2px; }
          .range-inline { font-size: 16px; font-weight: 700; line-height: 1.1; font-variant-numeric: tabular-nums; margin-top: 2px; }
          .range-inline span { font-size: 11px; font-weight: 600; color: var(--ev-muted); margin-left: 2px; }

          .mini-spark-col {
            flex: 1;
            min-width: 64px;
            height: 62px;
            align-self: center;
            margin-left: -14px;
            mask-image: linear-gradient(to right, transparent 0%, rgba(0, 0, 0, 0.18) 26%, rgba(0, 0, 0, 0.85) 54%, #000 72%);
            -webkit-mask-image: linear-gradient(to right, transparent 0%, rgba(0, 0, 0, 0.18) 26%, rgba(0, 0, 0, 0.85) 54%, #000 72%);
          }
          .mini-spark-svg { width: 100%; height: 100%; display: block; overflow: visible; }

          .bar-wrap { position: relative; z-index: 2; width: 100%; display: flex; flex-direction: column; gap: 6px; }
          .bar-track { position: relative; width: 100%; height: 11px; border-radius: 999px; background: var(--ev-track); overflow: hidden; }
          .bar-fill { height: 100%; border-radius: 999px; background: var(--ev-accent); position: relative; transition: width 0.45s cubic-bezier(0.22, 1, 0.36, 1); }
          .bar-fill.shimmer::after {
            content: ""; position: absolute; inset: 0;
            background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.5), transparent);
            animation: chargeShimmer 1.7s linear infinite;
          }
          .bar-mark-80 { position: absolute; top: 0; bottom: 0; left: 80%; width: 2px; background: var(--ev-tile-bg); opacity: 0.85; }

          .battery-foot {
            position: relative; z-index: 2;
            width: 100%; font-size: 11px; color: var(--ev-muted); display: flex;
            justify-content: space-between; align-items: center; gap: 6px;
            padding-top: 5px; border-top: 1px solid var(--ev-tile-border);
          }
          .battery-foot b { color: var(--ev-text); font-weight: 600; white-space: nowrap; }

          .kpi-stack { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
          .kpi-tile {
            width: 100%; flex: 1; background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
            border-radius: var(--ev-tile-radius); padding: 12px 13px; display: flex;
            flex-direction: column; justify-content: space-between; gap: 6px; min-width: 0; box-sizing: border-box;
          }
          .kpi-tile:hover { background: var(--ev-tile-hover); }
          .tile-label-wrap { display: flex; align-items: center; gap: 7px; font-size: 11.5px; font-weight: 600; color: var(--ev-muted); flex: 1 1 auto; min-width: 0; overflow: hidden; }
          .tile-label-wrap > span:not(.icon-badge) { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

          .icon-badge {
            width: 26px; height: 26px; border-radius: 9px; display: inline-flex;
            align-items: center; justify-content: center; background: var(--ev-accent-soft);
            color: var(--ev-accent-fg); flex-shrink: 0;
          }
          .icon-badge ha-icon { --mdc-icon-size: 15px; }

          .kpi-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; width: 100%; min-width: 0; }
          .kpi-pill-tag {
            display: inline-flex; align-items: center; gap: 2px; padding: 2px 6px;
            border-radius: 999px; font-size: 9.5px; font-weight: 700; line-height: 1.25;
            white-space: nowrap; flex-shrink: 0; font-variant-numeric: tabular-nums;
            background: var(--ev-accent-soft); color: var(--ev-accent-fg);
          }
          .kpi-pill-tag .pill-short { display: none; }
          .kpi-pill-tag .pill-long { display: inline; }

          /* Mittelbreit (z. B. 410–460 px Karte): kompakte Pille + dynamische Schriftgröße */
          @container evtile (max-width: 205px) {
            .kpi-head { gap: 4px; }
            .kpi-pill-tag { padding: 2px 5px; font-size: clamp(8.5px, 4.6cqi, 9.5px); }
            .kpi-pill-tag .pill-long { display: none; }
            .kpi-pill-tag .pill-short { display: inline; }
            .kpi-tile { padding-left: 10px !important; padding-right: 10px !important; }
            .tile-label-wrap { gap: 5px !important; font-size: clamp(9.5px, 6.2cqi, 11px) !important; }
            .kpi-body { gap: 4px; }
            .tile-slot[data-size="2x1"] .kpi-value { font-size: clamp(13px, 8.8cqi, 15.5px); }
            .tile-slot[data-size="2x1"] .kpi-viz { width: 44px !important; }
            .kpi-unit { font-size: clamp(8.5px, 5.2cqi, 10px); }
            .kpi-sub { font-size: clamp(9px, 5.8cqi, 10.5px) !important; }
            .action-btn { padding: 10px 10px; gap: 4px; }
            .action-left { gap: 7px; }
            .action-title { font-size: clamp(11.5px, 7.6cqi, 13px); }
            .action-sub { font-size: clamp(9.5px, 6cqi, 11px); }
            .action-chevron { --mdc-icon-size: 15px; }
          }

          /* Schmal (z. B. Handy-Ansicht <= 175 px Kachelbreite): dynamische Pille ganz ausblenden & Schrift stufenlos anpassen */
          @container evtile (max-width: 175px) {
            .kpi-pill-tag { display: none !important; }
            .kpi-tile { padding-left: 9px !important; padding-right: 9px !important; }
            .tile-label-wrap { gap: 5px !important; font-size: clamp(9.5px, 6.6cqi, 11px) !important; }
            .tile-slot[data-size="2x1"] .kpi-value { font-size: clamp(12.5px, 8.8cqi, 14.5px); }
            .tile-slot[data-size="2x1"] .kpi-viz { width: 38px !important; }
            .kpi-unit { font-size: clamp(8px, 5.2cqi, 9.2px); }
            .kpi-sub { font-size: clamp(8.8px, 5.8cqi, 9.8px) !important; }
            .action-btn { padding: 9px 9px; gap: 3px; }
            .action-left { gap: 6px; }
            .action-btn .icon-badge { width: 24px; height: 24px; border-radius: 8px; }
            .action-btn .icon-badge ha-icon { --mdc-icon-size: 14px; }
            .action-title { font-size: clamp(11px, 7.6cqi, 12.5px); }
            .action-sub { font-size: clamp(9px, 6.2cqi, 10px); }
            .action-chevron { --mdc-icon-size: 14px; }
            .battery-foot { font-size: clamp(9px, 6.2cqi, 10.5px); gap: 4px; }
            .soc-big { font-size: clamp(20px, 14cqi, 24px); }
            .range-inline { font-size: clamp(13.5px, 9.5cqi, 16px); }
          }

          /* Sehr schmal (<= 138 px Kachelbreite): Mini-Graph ausblenden, damit Zahlenwerte voll lesbar bleiben */
          @container evtile (max-width: 138px) {
            .tile-slot[data-size="2x1"] .kpi-viz { display: none !important; }
            .action-chevron { display: none; }
          }
          .kpi-pill-tag.is-high { background: rgba(245, 158, 11, 0.16); color: var(--ev-plugged-fg); }
          .kpi-pill-tag.is-neutral { background: var(--ev-track); color: var(--ev-muted); }
          .kpi-body { display: flex; align-items: flex-end; justify-content: space-between; gap: 6px; width: 100%; min-width: 0; }
          .kpi-metrics { min-width: 0; flex: 1 1 auto; }
          .kpi-viz { flex: 0 0 auto; width: 60px; height: 32px; display: flex; align-items: flex-end; justify-content: flex-end; }
          .kpi-spark-viz {
            mask-image: linear-gradient(to right, transparent 0%, rgba(0, 0, 0, 0.45) 28%, #000 62%);
            -webkit-mask-image: linear-gradient(to right, transparent 0%, rgba(0, 0, 0, 0.45) 28%, #000 62%);
          }
          .mini-bars-svg { width: 100%; height: 100%; display: block; overflow: visible; }
          .st-trend-wrap { display: flex; flex-direction: column; gap: 8px; padding-top: 10px; border-top: 1px solid var(--ev-tile-border); }

          .kpi-value { font-size: 17px; font-weight: 700; letter-spacing: -0.4px; line-height: 1.1; font-variant-numeric: tabular-nums; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .kpi-unit { font-size: 10.5px; font-weight: 600; color: var(--ev-muted); margin-left: 2px; }
          .kpi-sub { font-size: 11px; font-weight: 600; color: var(--ev-accent-fg); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 2px; }

          .actions-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
          .action-btn {
            width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px;
            padding: 11px 13px; border-radius: var(--ev-tile-radius); background: var(--ev-tile-bg);
            border: 1px solid var(--ev-tile-border); box-sizing: border-box; min-width: 0;
          }
          .action-btn:hover { background: var(--ev-tile-hover); }
          .action-btn.is-climate-on { border-color: color-mix(in srgb, var(--ev-climate) 50%, transparent); background: color-mix(in srgb, var(--ev-climate) 12%, var(--ev-tile-bg)); }
          .action-btn.is-climate-on .icon-badge { background: var(--ev-climate); color: #ffffff; }
          .action-btn.is-climate-on .climate-fan,
          .sheet-badge.is-climate-on ha-icon { animation: spinSlow 2.6s linear infinite; }
          .action-btn.is-charge-on { border-color: color-mix(in srgb, var(--ev-accent) 55%, transparent); }
          .action-btn.is-camp-on { border-color: color-mix(in srgb, var(--ev-accent) 60%, transparent); background: color-mix(in srgb, var(--ev-accent) 12%, var(--ev-tile-bg)); }
          .action-btn.is-camp-on .icon-badge { background: var(--ev-accent); color: var(--ev-accent-text); }
          .action-btn.is-camp-on .action-sub { color: var(--ev-accent-fg); font-weight: 700; }
          .sheet-card.is-camp-active { border-color: color-mix(in srgb, var(--ev-accent) 55%, transparent); background: color-mix(in srgb, var(--ev-accent) 8%, var(--ev-tile-bg)); }
          .camp-warn { font-size: 11.5px; font-weight: 600; color: #ef4444; background: rgba(239, 68, 68, 0.12); border: 1px solid rgba(239, 68, 68, 0.30); border-radius: 12px; padding: 8px 11px; }
          .camp-sub-section { display: flex; flex-direction: column; gap: 7px; padding-top: 8px; border-top: 1px solid var(--ev-tile-border); }

          .comfort-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
          .comfort-btn {
            display: flex; align-items: center; gap: 10px; padding: 10px 11px;
            border-radius: 16px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); cursor: pointer;
            min-width: 0; box-sizing: border-box;
            transition: background 0.18s ease, border-color 0.2s ease, transform 0.12s ease;
          }
          .comfort-btn:hover { background: var(--ev-tile-hover); }
          .comfort-btn .comfort-ico {
            width: 34px; height: 34px; border-radius: 11px; display: inline-flex;
            align-items: center; justify-content: center; flex-shrink: 0;
            background: var(--ev-tile-bg); color: var(--ev-muted);
            border: 1px solid var(--ev-tile-border); transition: background 0.2s ease, color 0.2s ease;
          }
          .comfort-btn .comfort-ico ha-icon { --mdc-icon-size: 20px; }
          .comfort-btn .comfort-info { display: flex; flex-direction: column; min-width: 0; flex: 1; gap: 2px; }
          .comfort-btn .comfort-lbl { font-size: 12.5px; font-weight: 700; line-height: 1.15; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .comfort-btn .comfort-sub { font-size: 11px; font-weight: 600; color: var(--ev-muted); line-height: 1.15; }
          .comfort-bars { display: flex; gap: 3px; margin-top: 2px; }
          .comfort-bar { width: 12px; height: 4px; border-radius: 999px; background: var(--ev-track-light); transition: background 0.2s ease; }

          .comfort-btn.is-heat-on {
            border-color: rgba(249, 115, 22, 0.48);
            background: rgba(249, 115, 22, 0.11);
          }
          .comfort-btn.is-heat-on .comfort-ico {
            background: #f97316; color: #ffffff; border-color: transparent;
            box-shadow: 0 3px 10px rgba(249, 115, 22, 0.35);
          }
          .comfort-btn.is-heat-on .comfort-sub { color: #ea580c; }
          .ev-root.is-dark .comfort-btn.is-heat-on .comfort-sub { color: #fb923c; }
          .comfort-btn.is-heat-on .comfort-bar.lit { background: #f97316; }

          .comfort-btn.is-cool-on {
            border-color: color-mix(in srgb, var(--ev-climate) 52%, transparent);
            background: color-mix(in srgb, var(--ev-climate) 12%, var(--ev-bg));
          }
          .comfort-btn.is-cool-on .comfort-ico {
            background: var(--ev-climate); color: #ffffff; border-color: transparent;
          }
          .comfort-btn.is-cool-on .comfort-sub { color: var(--ev-climate); }
          .comfort-btn.is-cool-on .comfort-bar.lit { background: var(--ev-climate); }

          .action-left { display: flex; align-items: center; gap: 9px; flex: 1 1 auto; min-width: 0; }
          .action-text { display: flex; flex-direction: column; flex: 1 1 auto; min-width: 0; }
          .action-title { font-size: 13px; font-weight: 700; line-height: 1.15; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .action-sub { display: block; font-size: 11px; font-weight: 500; color: var(--ev-muted); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
          .action-sub:has(ha-icon) { display: inline-flex; align-items: center; gap: 4px; }
          .action-sub span { overflow: hidden; text-overflow: ellipsis; }
          .camp-sub-ico { --mdc-icon-size: 13px; flex-shrink: 0; color: var(--ev-accent-fg); }
          .action-btn.is-climate-on .action-sub { color: var(--ev-climate); font-weight: 700; }
          .action-btn.is-charge-on .action-sub { color: var(--ev-accent-fg); font-weight: 700; }
          .action-chevron { --mdc-icon-size: 17px; color: var(--ev-muted); opacity: 0.7; flex-shrink: 0; }

          .loc-card {
            position: relative; width: 100%; display: flex; justify-content: space-between; align-items: center;
            gap: 12px; padding: 12px 14px; border-radius: var(--ev-tile-radius);
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); overflow: hidden; box-sizing: border-box;
          }
          .loc-card:hover { background: var(--ev-tile-hover); }
          .loc-map-bg {
            position: absolute; right: 0; top: 0; bottom: 0; width: 46%; opacity: 0.14; pointer-events: none;
            mask-image: linear-gradient(to left, black 40%, transparent 100%);
            -webkit-mask-image: linear-gradient(to left, black 40%, transparent 100%);
          }
          .loc-left { position: relative; z-index: 1; display: flex; align-items: center; gap: 10px; min-width: 0; }
          .loc-text-col { display: flex; flex-direction: column; min-width: 0; }
          .loc-kicker { font-size: 10.5px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--ev-muted); }
          .loc-name { font-size: 13.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 1px; }
          .route-pill {
            position: relative; z-index: 1; display: inline-flex; align-items: center; gap: 5px;
            padding: 8px 13px; border-radius: 999px; background: var(--ev-accent); color: var(--ev-accent-text);
            font-size: 12px; font-weight: 700; flex-shrink: 0;
            box-shadow: 0 4px 12px color-mix(in srgb, var(--ev-accent) 28%, transparent);
          }
          .route-pill ha-icon { --mdc-icon-size: 14px; }

          .card.layout-horizontal.car-left:not(.no-hero) .tiles-grid {
            grid-template-columns: minmax(0, 3.6fr) repeat(4, minmax(0, 1fr));
            column-gap: 10px;
            row-gap: 10px;
          }
          .card.layout-horizontal.car-left:not(.no-hero) .tile-slot[data-tile="hero"] {
            grid-column: 1;
            grid-row: 1 / span var(--ev-hero-rows, 4);
            padding-right: 8px;
          }
          .card.layout-horizontal.car-left:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x1"],
          .card.layout-horizontal.car-left:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x2"] {
            grid-column: 2 / span 4;
          }
          .card.layout-horizontal.car-right:not(.no-hero) .tiles-grid {
            grid-template-columns: repeat(4, minmax(0, 1fr)) minmax(0, 3.6fr);
            column-gap: 10px;
            row-gap: 10px;
          }
          .card.layout-horizontal.car-right:not(.no-hero) .tile-slot[data-tile="hero"] {
            grid-column: 5;
            grid-row: 1 / span var(--ev-hero-rows, 4);
            padding-left: 8px;
          }
          .card.layout-horizontal.car-right:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x1"],
          .card.layout-horizontal.car-right:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x2"] {
            grid-column: 1 / span 4;
          }
          .card.layout-horizontal:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] { height: auto; min-height: 0; }
          .card.layout-horizontal:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] .tile-hero-inner { display: flex; }
          .card.layout-horizontal:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] .hero-only-btn { display: none; }
          .card.layout-horizontal:not(.car-inline):not(.no-hero) .hero-car { max-height: 245px; }

          @container (min-width: 540px) {
            .card.layout-auto.car-left:not(.no-hero) .tiles-grid {
              grid-template-columns: minmax(0, 3.6fr) repeat(4, minmax(0, 1fr));
              column-gap: 10px;
              row-gap: 10px;
            }
            .card.layout-auto.car-left:not(.no-hero) .tile-slot[data-tile="hero"] {
              grid-column: 1;
              grid-row: 1 / span var(--ev-hero-rows, 4);
              padding-right: 8px;
            }
            .card.layout-auto.car-left:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x1"],
            .card.layout-auto.car-left:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x2"] {
              grid-column: 2 / span 4;
            }
            .card.layout-auto.car-right:not(.no-hero) .tiles-grid {
              grid-template-columns: repeat(4, minmax(0, 1fr)) minmax(0, 3.6fr);
              column-gap: 10px;
              row-gap: 10px;
            }
            .card.layout-auto.car-right:not(.no-hero) .tile-slot[data-tile="hero"] {
              grid-column: 5;
              grid-row: 1 / span var(--ev-hero-rows, 4);
              padding-left: 8px;
            }
            .card.layout-auto.car-right:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x1"],
            .card.layout-auto.car-right:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x2"] {
              grid-column: 1 / span 4;
            }
            .card.layout-auto:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] { height: auto; min-height: 0; }
            .card.layout-auto:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] .tile-hero-inner { display: flex; }
            .card.layout-auto:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] .hero-only-btn { display: none; }
            .card.layout-auto:not(.car-inline):not(.no-hero) .hero-car { max-height: 245px; }
          }

          /* BOTTOM SHEETS */
          dialog.ev-sheet {
            padding: 0; border: none; background: transparent; color: var(--ev-text);
            max-width: 480px; width: calc(100vw - 24px); max-height: 90dvh; overflow: visible; margin: auto;
          }
          dialog.ev-sheet::backdrop {
            background: rgba(0, 0, 0, 0.56); backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px); animation: backdropFade 0.2s ease;
          }
          .sheet-box {
            background: var(--ev-sheet-bg); color: var(--ev-text); border: 1px solid var(--ev-border);
            border-radius: 28px; padding: 14px 18px 20px 18px; box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
            display: flex; flex-direction: column; gap: 13px; max-height: 88dvh; overflow-y: auto;
            box-sizing: border-box; animation: modalPop 0.24s cubic-bezier(0.22, 1, 0.36, 1);
          }
          .sheet-box > * { flex-shrink: 0; }
          @media (max-width: 640px) {
            dialog.ev-sheet { width: 100vw; max-width: 100vw; margin: auto 0 0 0; }
            .sheet-box {
              border-radius: 28px 28px 0 0; border-bottom: none;
              padding: 12px 16px calc(22px + env(safe-area-inset-bottom, 0px)) 16px;
              animation: sheetSlideUp 0.28s cubic-bezier(0.22, 1, 0.36, 1);
            }
          }

          .sheet-handle { width: 40px; height: 4px; border-radius: 999px; background: var(--ev-muted); opacity: 0.35; margin: 0 auto 2px auto; }
          .sheet-header { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
          .sheet-title-wrap { display: flex; align-items: center; gap: 10px; min-width: 0; }
          .sheet-badge {
            width: 36px; height: 36px; border-radius: 12px; display: inline-flex;
            align-items: center; justify-content: center; background: var(--ev-accent-soft);
            color: var(--ev-accent-fg); flex-shrink: 0;
          }
          .sheet-badge.climate-accent { background: color-mix(in srgb, var(--ev-climate) 16%, transparent); color: var(--ev-climate); }
          .sheet-badge.is-climate-on { background: var(--ev-climate); color: #ffffff; }
          .sheet-badge ha-icon { --mdc-icon-size: 20px; }
          .sheet-title { font-size: 16px; font-weight: 700; line-height: 1.15; }
          .sheet-sub { font-size: 12px; color: var(--ev-muted); margin-top: 2px; }
          .sheet-close {
            width: 34px; height: 34px; border-radius: 999px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-muted); display: inline-flex;
            align-items: center; justify-content: center; cursor: pointer; flex-shrink: 0;
          }
          .sheet-close:hover { background: var(--ev-tile-hover); color: var(--ev-text); }
          .sheet-close ha-icon { --mdc-icon-size: 18px; }

          .seg-tabs { display: flex; gap: 4px; padding: 4px; border-radius: 16px; background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); }
          .seg-tab {
            flex: 1; text-align: center; padding: 8px 10px; border-radius: 12px; border: none;
            background: transparent; color: var(--ev-muted); font-size: 12.5px; font-weight: 700;
            cursor: pointer; transition: background 0.18s ease, color 0.18s ease;
          }
          .seg-tab.active { background: var(--ev-accent); color: var(--ev-accent-text); }
          .sheet-pane { display: flex; flex-direction: column; gap: 12px; }
          .sheet-card { background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); border-radius: 20px; padding: 14px 16px; display: flex; flex-direction: column; gap: 11px; }
          .sheet-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
          .sheet-kicker { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ev-muted); }
          .live-head-left { display: inline-flex; align-items: center; gap: 7px; }
          .live-dot {
            width: 8px; height: 8px; border-radius: 50%; background: var(--ev-accent); flex-shrink: 0;
            box-shadow: 0 0 0 0 color-mix(in srgb, var(--ev-accent) 60%, transparent);
            animation: livePulse 1.8s ease-out infinite;
          }
          @keyframes livePulse {
            0% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--ev-accent) 60%, transparent); }
            70% { box-shadow: 0 0 0 7px color-mix(in srgb, var(--ev-accent) 0%, transparent); }
            100% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--ev-accent) 0%, transparent); }
          }
          .live-basis-note {
            font-size: 11px; color: var(--ev-muted); text-align: center;
            padding-top: 4px; border-top: 1px solid var(--ev-tile-border);
            line-height: 1.4;
          }
          .tapering-pill {
            display: inline-flex; align-items: center; gap: 4px; padding: 4px 9px;
            border-radius: 999px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-muted);
            font-size: 10.5px; font-weight: 700; cursor: pointer; flex-shrink: 0;
          }
          .tapering-pill ha-icon { --mdc-icon-size: 13px; }
          .tapering-pill.active {
            background: var(--ev-accent-soft); color: var(--ev-accent-fg);
            border-color: color-mix(in srgb, var(--ev-accent) 45%, transparent);
          }

          .sheet-kpi-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
          .sheet-kpi-grid.cols-3 { grid-template-columns: repeat(3, 1fr); }
          .sheet-kpi-grid.cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 7px; }
          .sheet-kpi-grid.cols-4 .sheet-mini-kpi { padding: 9px 8px; border-radius: 15px; min-width: 0; }
          .sheet-kpi-grid.cols-4 .sheet-kicker { font-size: 9.5px; letter-spacing: 0.03em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .sheet-kpi-grid.cols-4 .sheet-mini-val { font-size: 14px; white-space: nowrap; }
          .sheet-kpi-grid.cols-4 .sheet-mini-sub { font-size: 10px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .sheet-mini-kpi { background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); border-radius: 18px; padding: 11px 13px; display: flex; flex-direction: column; gap: 3px; }
          .sheet-mini-val { font-size: 17px; font-weight: 700; font-variant-numeric: tabular-nums; }
          .sheet-mini-sub { font-size: 11px; color: var(--ev-muted); }
          .td-road-strip-wrap { margin-top: 2px; display: flex; flex-direction: column; gap: 6px; }
          .td-road-strip { width: 100%; display: block; line-height: 0; }
          .td-road-svg { width: 100%; height: auto; display: block; }
          .td-road-km-line { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 10px; padding: 0 5.625%; font-size: 11.5px; color: var(--ev-muted); font-variant-numeric: tabular-nums; }
          .td-road-km-item { display: inline-flex; align-items: center; gap: 5px; font-weight: 600; color: var(--ev-text); }
          .td-road-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
          .merge-toolbar { display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; border-radius: 14px; background: color-mix(in srgb, var(--ev-accent) 10%, var(--ev-tile-bg)); border: 1px solid color-mix(in srgb, var(--ev-accent) 32%, transparent); }
          .merge-toolbar-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
          .merge-toggle-btn { display: inline-flex; align-items: center; gap: 5px; padding: 5px 10px; border-radius: 999px; border: 1px solid var(--ev-tile-border); background: var(--ev-tile-bg); color: var(--ev-text); font-size: 11.5px; font-weight: 700; cursor: pointer; }
          .merge-toggle-btn.active { background: var(--ev-accent); color: var(--ev-accent-text); border-color: transparent; }
          .merge-confirm-btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 8px 12px; border-radius: 11px; border: none; background: var(--ev-accent); color: var(--ev-accent-text); font-size: 12px; font-weight: 700; cursor: pointer; }
          .merge-confirm-btn:disabled { opacity: 0.45; cursor: not-allowed; }
          .trip-row.merge-sel { border-color: var(--ev-accent) !important; background: color-mix(in srgb, var(--ev-accent) 12%, var(--ev-tile-bg)) !important; }
          .merge-check { width: 20px; height: 20px; border-radius: 6px; border: 1.5px solid var(--ev-muted); display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; font-size: 13px; font-weight: 800; }
          .trip-row.merge-sel .merge-check { background: var(--ev-accent); border-color: var(--ev-accent); color: var(--ev-accent-text); }
          .lt-badge { display: inline-flex; align-items: center; gap: 4px; padding: 2px 7px; border-radius: 999px; font-size: 10.5px; font-weight: 700; background: color-mix(in srgb, var(--ev-accent) 16%, transparent); color: var(--ev-text); margin-left: 6px; }
          .lt-timeline { display: flex; flex-direction: column; gap: 8px; margin-top: 6px; }
          .lt-item { display: flex; align-items: flex-start; gap: 10px; padding: 8px 10px; border-radius: 12px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); }
          .lt-item.is-charge { border-color: color-mix(in srgb, var(--ev-accent) 42%, transparent); background: color-mix(in srgb, var(--ev-accent) 7%, var(--ev-bg)); }
          .lt-item-ico { width: 24px; height: 24px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; background: var(--ev-tile-bg); color: var(--ev-text); --mdc-icon-size: 15px; }
          .lt-item.is-charge .lt-item-ico { background: var(--ev-accent); color: var(--ev-accent-text); }
          .lt-item-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
          .lt-item-title { font-size: 12px; font-weight: 700; color: var(--ev-text); }
          .lt-item-sub { font-size: 11px; color: var(--ev-muted); font-variant-numeric: tabular-nums; }
          .tag-bar { display: flex; align-items: center; gap: 6px; overflow-x: auto; padding: 2px 0 4px 0; scrollbar-width: none; }
          .tag-bar::-webkit-scrollbar { display: none; }
          .tag-pill { display: inline-flex; align-items: center; gap: 4px; padding: 5px 10px; border-radius: 999px; border: 1px solid var(--ev-tile-border); background: var(--ev-tile-bg); color: var(--ev-text); font-size: 11.5px; font-weight: 700; white-space: nowrap; cursor: pointer; }
          .tag-pill.active { background: var(--ev-accent); color: var(--ev-accent-text); border-color: transparent; }
          .tag-chip-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
          .tag-chip { display: inline-flex; align-items: center; gap: 5px; padding: 4px 9px; border-radius: 999px; background: color-mix(in srgb, var(--ev-accent) 14%, var(--ev-bg)); border: 1px solid color-mix(in srgb, var(--ev-accent) 32%, transparent); color: var(--ev-text); font-size: 11.5px; font-weight: 700; }
          .tag-chip button { border: none; background: transparent; color: var(--ev-muted); cursor: pointer; padding: 0; font-size: 13px; line-height: 1; font-weight: 800; }
          .tag-chip.suggest { background: var(--ev-bg); border-color: var(--ev-tile-border); cursor: pointer; opacity: 0.85; }
          .tag-mini-badge { display: inline-flex; align-items: center; padding: 1px 6px; border-radius: 999px; font-size: 10px; font-weight: 700; background: color-mix(in srgb, var(--ev-accent) 14%, transparent); color: var(--ev-text); margin-left: 5px; }
          .meta-input-row { display: flex; align-items: center; gap: 6px; margin-top: 6px; }
          .meta-input-row input { flex: 1; min-width: 0; padding: 7px 10px; border-radius: 10px; border: 1px solid var(--ev-tile-border); background: var(--ev-bg); color: var(--ev-text); font-size: 12px; font-family: inherit; }
          .meta-input-row input.amt { flex: 0 0 84px; text-align: right; }
          .meta-add-btn { padding: 7px 11px; border-radius: 10px; border: none; background: var(--ev-accent); color: var(--ev-accent-text); font-size: 12px; font-weight: 700; cursor: pointer; flex-shrink: 0; }
          .ec-list { display: flex; flex-direction: column; gap: 6px; margin-top: 6px; }
          .ec-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 6px 10px; border-radius: 10px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); font-size: 12px; }
          .ec-del { border: none; background: transparent; color: var(--ev-muted); cursor: pointer; font-weight: 800; font-size: 14px; padding: 0 4px; }

          .source-banner {
            font-size: 11px; font-weight: 600; color: var(--ev-muted);
            background: color-mix(in srgb, var(--ev-accent) 9%, var(--ev-tile-bg));
            border: 1px solid color-mix(in srgb, var(--ev-accent) 26%, transparent);
            border-radius: 12px; padding: 7px 11px; text-align: center;
          }

          .trip-map-box {
            width: 100%; height: 245px; min-height: 245px; flex: 0 0 245px; border-radius: 18px; overflow: hidden;
            background: var(--ev-bg); border: 1px solid var(--ev-tile-border); position: relative; z-index: 1;
          }
          .ev-root.is-dark .trip-map-box .leaflet-tile-pane {
            filter: invert(100%) hue-rotate(180deg) brightness(92%) contrast(88%);
          }
          .trip-map-box .leaflet-control-attribution {
            font-size: 9px; line-height: 1.2; padding: 1px 6px; border-radius: 8px 0 0 0;
            background: rgba(255, 255, 255, 0.72); color: #475569;
          }
          .trip-map-box .leaflet-control-attribution a { color: inherit; text-decoration: none; }
          .ev-root.is-dark .trip-map-box .leaflet-control-attribution {
            background: rgba(17, 19, 22, 0.72); color: #94a3b8;
          }
          .map-placeholder {
            width: 100%; height: 100%; display: flex; align-items: center; justify-content: center;
            text-align: center; padding: 16px; font-size: 12.5px; color: var(--ev-muted); box-sizing: border-box;
          }

          .ev-svg-chart { width: 100%; height: auto; display: block; overflow: visible; }
          .donut-wrap { display: flex; align-items: center; justify-content: space-between; gap: 14px; }
          .donut-legend { flex: 1; display: flex; flex-direction: column; gap: 10px; min-width: 0; }
          .donut-leg-row { display: flex; align-items: center; gap: 8px; font-size: 12.5px; }
          .donut-dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
          .donut-leg-lbl { color: var(--ev-muted); flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .donut-leg-val { font-variant-numeric: tabular-nums; }
          .donut-svg { width: 118px; height: 118px; flex-shrink: 0; }

          .cal-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
          .cal-nav {
            width: 32px; height: 32px; border-radius: 10px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
          }
          .cal-nav:hover:not(:disabled) { background: var(--ev-tile-hover); }
          .cal-nav:disabled { opacity: 0.35; cursor: default; }
          .cal-nav ha-icon { --mdc-icon-size: 18px; }
          .cal-month-title { font-size: 14px; font-weight: 700; }
          .cal-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; text-align: center; }
          .cal-dow { font-size: 10.5px; font-weight: 700; color: var(--ev-muted); padding: 4px 0; }
          .cal-day {
            position: relative; height: 36px; border-radius: 11px; border: 1px solid transparent;
            background: transparent; color: var(--ev-text); font-size: 12.5px; font-weight: 600;
            display: flex; flex-direction: column; align-items: center; justify-content: center; cursor: pointer;
          }
          .cal-day.empty { pointer-events: none; }
          .cal-day:hover { background: var(--ev-tile-hover); }
          .cal-day.today { border-color: var(--ev-border); }
          .cal-day.has-charge { background: var(--ev-accent-soft); color: var(--ev-accent-fg); font-weight: 700; }
          .cal-day.selected { background: var(--ev-accent); color: var(--ev-accent-text); font-weight: 700; }
          .cal-dot { width: 4px; height: 4px; border-radius: 50%; background: currentColor; margin-top: 1px; }

          .mini-toggle { display: inline-flex; gap: 4px; padding: 3px; border-radius: 12px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); flex-shrink: 0; }
          .mini-pill {
            display: inline-flex; align-items: center; gap: 4px; padding: 5px 9px; border-radius: 9px;
            border: none; background: transparent; color: var(--ev-muted); font-size: 11px; font-weight: 700; cursor: pointer; white-space: nowrap;
          }
          .mini-pill ha-icon { --mdc-icon-size: 14px; }
          .mini-pill.active { background: var(--ev-accent); color: var(--ev-accent-text); }

          .hist-list { display: flex; flex-direction: column; gap: 8px; }
          .hist-row {
            width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 10px;
            padding: 11px 13px; border-radius: 16px; background: var(--ev-tile-bg);
            border: 1px solid var(--ev-tile-border); box-sizing: border-box;
          }
          .sheet-card .hist-row { background: var(--ev-bg); }
          .charge-row:hover, .trip-row:hover { background: var(--ev-tile-hover); border-color: color-mix(in srgb, var(--ev-accent) 40%, transparent); }
          .hist-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
          .hist-text { min-width: 0; }
          .hist-title { font-size: 13px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .trip-row .hist-title,
          .charge-row .hist-title {
            font-size: var(--item-title-fs, var(--trip-title-fs, 13px));
            line-height: 1.24;
            white-space: normal;
            display: -webkit-box;
            -webkit-box-orient: vertical;
            -webkit-line-clamp: 2;
            overflow: hidden;
            overflow-wrap: anywhere;
            text-overflow: unset;
          }
          .trip-row .lt-badge,
          .trip-row .tag-mini-badge {
            font-size: calc(var(--item-title-fs, var(--trip-title-fs, 13px)) * 0.78);
            line-height: 1.15;
            vertical-align: middle;
          }
          .hist-sub { font-size: 11px; color: var(--ev-muted); margin-top: 1px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .hist-kw { font-size: 11px; font-weight: 700; color: var(--ev-accent-fg); margin-top: 2px; font-variant-numeric: tabular-nums; }
          .hist-right-wrap { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
          .hist-right { text-align: right; flex-shrink: 0; }
          .hist-val { font-size: 13.5px; font-weight: 700; font-variant-numeric: tabular-nums; }
          .row-chev { --mdc-icon-size: 16px; color: var(--ev-muted); opacity: 0.75; }

          .type-badge { padding: 4px 8px; border-radius: 8px; font-size: 11px; font-weight: 700; flex-shrink: 0; }
          .type-badge.dc { background: var(--ev-accent-soft); color: var(--ev-accent-fg); }
          .type-badge.ac { background: color-mix(in srgb, #38bdf8 18%, transparent); color: var(--ev-climate); }
          .empty-note { font-size: 12px; color: var(--ev-muted); text-align: center; padding: 12px 8px; }

          .sheet-cta {
            width: 100%; display: flex; align-items: center; justify-content: center; gap: 8px;
            padding: 13px 16px; border-radius: 18px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-text); font-size: 13.5px; font-weight: 700; cursor: pointer;
          }
          .sheet-cta:hover { background: var(--ev-tile-hover); }
          .sheet-cta.primary { background: var(--ev-accent); color: var(--ev-accent-text); border-color: transparent; box-shadow: 0 6px 18px color-mix(in srgb, var(--ev-accent) 30%, transparent); }
          .sheet-cta.climate-on { background: var(--ev-climate); color: #ffffff; border-color: transparent; }
          .sheet-cta ha-icon { --mdc-icon-size: 18px; }

          .temp-stepper { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
          .step-btn {
            width: 44px; height: 44px; border-radius: 14px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
          }
          .step-btn:hover { background: var(--ev-tile-hover); }
          .step-btn ha-icon { --mdc-icon-size: 20px; }
          .temp-display { font-size: 30px; font-weight: 700; font-variant-numeric: tabular-nums; }

          .chip-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
          .chip-btn {
            padding: 8px 6px; border-radius: 12px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); font-size: 12px; font-weight: 700; text-align: center; cursor: pointer;
          }
          .chip-btn:hover { background: var(--ev-tile-hover); }
          .chip-btn.active { background: var(--ev-accent); color: var(--ev-accent-text); border-color: transparent; }
          .chip-btn.active-climate { background: var(--ev-climate); color: #ffffff; border-color: transparent; }

          .limit-val { font-size: 22px; font-weight: 700; color: var(--ev-accent-fg); font-variant-numeric: tabular-nums; }
          input[type="range"].ev-slider {
            -webkit-appearance: none; appearance: none; width: 100%; height: 10px;
            border-radius: 999px; background: var(--ev-track-light); outline: none; cursor: pointer;
            margin: 4px 0;
          }
          input[type="range"].ev-slider::-webkit-slider-thumb {
            -webkit-appearance: none; appearance: none; width: 24px; height: 24px; border-radius: 50%;
            background: var(--ev-accent); border: 3px solid var(--ev-sheet-bg); box-shadow: 0 2px 10px rgba(0, 0, 0, 0.35); cursor: pointer;
          }
          input[type="range"].ev-slider::-moz-range-thumb {
            width: 24px; height: 24px; border-radius: 50%; box-sizing: border-box;
            background: var(--ev-accent); border: 3px solid var(--ev-sheet-bg); box-shadow: 0 2px 10px rgba(0, 0, 0, 0.35); cursor: pointer;
          }
          input[type="range"].ev-slider::-moz-range-track {
            height: 10px; border-radius: 999px; background: transparent;
          }
          .slider-scale {
            display: flex; justify-content: space-between; font-size: 10px; font-weight: 600;
            color: var(--ev-muted); font-variant-numeric: tabular-nums; margin-top: -4px; padding: 0 2px;
          }

          .cost-edit-row { display: flex; align-items: center; gap: 8px; }
          .cost-input-wrap {
            position: relative; flex: 1; display: flex; align-items: center;
          }
          .ev-text-input, .ev-num-input {
            width: 100%; padding: 9px 12px; border-radius: 12px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); font: inherit; font-size: 13.5px; font-weight: 600;
            box-sizing: border-box; outline: none;
          }
          .ev-num-input { padding-right: 30px; font-variant-numeric: tabular-nums; }
          .ev-text-input:focus, .ev-num-input:focus { border-color: var(--ev-accent); }
          .cost-unit {
            position: absolute; right: 11px; font-size: 12.5px; font-weight: 700; color: var(--ev-muted); pointer-events: none;
          }
          .cost-save-btn {
            padding: 9px 14px; border-radius: 12px; border: none; background: var(--ev-accent);
            color: var(--ev-accent-text); font-size: 12.5px; font-weight: 700; cursor: pointer; flex-shrink: 0;
            white-space: nowrap;
          }
          .cost-save-btn:hover { filter: brightness(0.95); }

          .abo-list { display: flex; flex-direction: column; gap: 8px; }
          .abo-row {
            display: flex; align-items: center; justify-content: space-between; gap: 10px;
            padding: 10px 12px; border-radius: 14px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border);
            flex-wrap: wrap;
          }
          .abo-row.is-ended { opacity: 0.82; border-style: dashed; }
          .abo-main { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1 1 160px; }
          .abo-title-line { display: flex; align-items: center; gap: 6px; min-width: 0; }
          .abo-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ev-accent); flex-shrink: 0; }
          .abo-dot.once { background: #38bdf8; }
          .abo-dot.ended { background: #f59e0b; }
          .abo-name { font-size: 13px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .abo-sub { font-size: 11px; color: var(--ev-muted); font-variant-numeric: tabular-nums; }
          .abo-badge {
            font-size: 9.5px; font-weight: 700; padding: 2px 6px; border-radius: 999px; flex-shrink: 0;
          }
          .abo-badge.active { background: var(--ev-accent-soft); color: var(--ev-accent-fg); }
          .abo-badge.ended { background: rgba(245, 158, 11, 0.16); color: var(--ev-plugged-fg); }
          .abo-badge.once { background: color-mix(in srgb, #38bdf8 18%, transparent); color: var(--ev-climate); }
          .abo-badge.planned { background: var(--ev-track); color: var(--ev-muted); }
          .abo-right { display: flex; align-items: center; gap: 8px; flex-shrink: 0; margin-left: auto; }
          .abo-amount-col { display: flex; flex-direction: column; align-items: flex-end; }
          .abo-price { font-size: 13.5px; font-weight: 700; font-variant-numeric: tabular-nums; }
          .abo-rate { font-size: 10px; color: var(--ev-muted); font-variant-numeric: tabular-nums; }
          .abo-actions { display: flex; align-items: center; gap: 5px; }
          .abo-act-btn {
            padding: 5px 8px; border-radius: 9px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-text); font-size: 11px; font-weight: 700; cursor: pointer;
          }
          .abo-act-btn.warn { color: var(--ev-plugged-fg); border-color: rgba(245, 158, 11, 0.35); background: rgba(245, 158, 11, 0.10); }
          .abo-act-btn:hover { filter: brightness(0.95); }
          .abo-del-btn {
            width: 28px; height: 28px; border-radius: 9px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-muted); display: inline-flex;
            align-items: center; justify-content: center; cursor: pointer;
          }
          .abo-del-btn:hover { color: #ef4444; border-color: rgba(239, 68, 68, 0.35); }
          .abo-del-btn ha-icon { --mdc-icon-size: 15px; }
          .abo-del-confirm {
            padding: 5px 8px; border-radius: 9px; border: none; background: #ef4444; color: #ffffff;
            font-size: 11px; font-weight: 700; cursor: pointer;
          }
          .abo-form-box {
            display: flex; flex-direction: column; gap: 8px; padding-top: 9px; border-top: 1px solid var(--ev-tile-border);
          }
          .abo-add-form { display: grid; grid-template-columns: 1.3fr 0.9fr auto; gap: 7px; align-items: center; }
          .abo-dates-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
          .abo-date-field { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
          .abo-date-lbl { font-size: 10.5px; font-weight: 600; color: var(--ev-muted); }
          input[type="date"].ev-date {
            width: 100%; padding: 7px 9px; border-radius: 11px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); font: inherit; font-size: 12px; font-weight: 600;
            box-sizing: border-box; font-variant-numeric: tabular-nums;
          }
          .abo-once-end {
            width: 100%; padding: 7px 9px; border-radius: 11px; border: 1px dashed var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-muted); font-size: 12px; font-weight: 700;
            box-sizing: border-box; font-variant-numeric: tabular-nums;
          }
          .abo-preview {
            font-size: 11px; font-weight: 600; color: var(--ev-accent-fg);
            background: var(--ev-accent-soft); border-radius: 10px; padding: 6px 10px;
            font-variant-numeric: tabular-nums;
          }
          .abo-note { font-size: 10.5px; color: var(--ev-muted); line-height: 1.35; }

          .switch-pill {
            position: relative; width: 48px; height: 28px; border-radius: 999px; border: none;
            background: var(--ev-track-light); cursor: pointer; transition: background 0.2s ease; flex-shrink: 0;
          }
          .switch-pill::after {
            content: ""; position: absolute; top: 3px; left: 3px; width: 22px; height: 22px; border-radius: 50%;
            background: #ffffff; box-shadow: 0 2px 5px rgba(0, 0, 0, 0.25); transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1);
          }
          .switch-pill.on { background: var(--ev-accent); }
          .switch-pill.on-climate { background: var(--ev-climate); }
          .switch-pill.on::after, .switch-pill.on-climate::after { transform: translateX(20px); }

          input[type="time"].ev-time {
            padding: 8px 12px; border-radius: 12px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); font: inherit; font-size: 14px; font-weight: 700; font-variant-numeric: tabular-nums;
          }

          .sheet-hint { font-size: 12px; line-height: 1.45; color: var(--ev-muted); background: var(--ev-tile-bg); border: 1px dashed var(--ev-border); border-radius: 16px; padding: 11px 14px; }
          .sheet-link { display: inline-flex; align-items: center; justify-content: center; gap: 6px; background: transparent; border: none; color: var(--ev-muted); font-size: 12px; font-weight: 600; padding: 4px; cursor: pointer; margin: 0 auto; }
          .sheet-link:hover { color: var(--ev-text); }
          .sheet-link ha-icon { --mdc-icon-size: 15px; }

          @keyframes chargeShimmer { 0% { transform: translateX(-100%); } 100% { transform: translateX(100%); } }
          @keyframes auraBreath { 0%, 100% { transform: scale(1.04); } 50% { transform: scale(1.14); } }
          @keyframes pillGlow {
            0%, 100% { box-shadow: 0 0 10px color-mix(in srgb, var(--ev-accent) 35%, transparent); }
            50%      { box-shadow: 0 0 22px color-mix(in srgb, var(--ev-accent) 65%, transparent); }
          }
          @keyframes spinSlow { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
          @keyframes sheetSlideUp { from { transform: translateY(100%); opacity: 0.6; } to { transform: translateY(0); opacity: 1; } }
          @keyframes modalPop { from { transform: scale(0.95) translateY(10px); opacity: 0; } to { transform: scale(1) translateY(0); opacity: 1; } }
          @keyframes backdropFade { from { opacity: 0; } to { opacity: 1; } }
        
          .ev-card-ver-badge {
            position: absolute;
            right: 12px;
            bottom: 8px;
            font-size: 9.5px;
            font-weight: 600;
            letter-spacing: 0.02em;
            color: var(--ev-muted);
            opacity: 0.65;
            pointer-events: none;
            user-select: none;
            z-index: 2;
          }
</style>

        <div class="ev-root" id="ev-root">
          <div class="card ${layoutClass} ${posClass}" id="ev-card-frame">
            <div class="tiles-grid" id="tiles-grid">
              <!-- KACHEL: HERO -->
              <div class="tile-slot" id="slot-hero" data-tile="hero" data-size="4x2">
                <button class="hero-only-btn clickable" id="hero-only-btn" type="button" title="Fahrzeug & Akku öffnen">
                  <span class="icon-badge"><ha-icon id="hero-only-icon" icon="mdi:car-electric"></ha-icon></span>
                </button>
                <div class="tile-hero-inner">
                  <div class="hero-top">
                    <div>
                      <div class="car-title" id="title"></div>
                      <div class="car-subtitle" id="subtitle"></div>
                    </div>
                    <button class="status-pill pill-idle clickable" id="status-pill" type="button" title="Tippen zum Aktualisieren">
                      <ha-icon id="pill-icon" icon="mdi:refresh"></ha-icon>
                      <span id="pill-text">Aktualisieren</span>
                    </button>
                  </div>

                  <div class="odo-center-wrap hidden" id="odo-above">
                    <button class="odo-pill clickable" id="odo-above-btn" type="button" title="Fahrtenbuch öffnen">
                      <ha-icon icon="mdi:speedometer"></ha-icon>
                      <span class="odo-val">– km</span>
                    </button>
                  </div>

                  <div class="car-stage" id="car-stage">
                    <div class="car-aura"></div>
                    <button class="car-btn" id="car-btn" type="button" title="Akku & Reichweite öffnen">
                      <img class="hero-car" id="car-img" alt="Fahrzeug" />
                    </button>
                  </div>
                </div>
              </div>

              <!-- KACHEL: AKKU -->
              <div class="tile-slot" id="slot-battery" data-tile="battery" data-size="2x2">
                <button class="tile-battery clickable" id="tile-battery" type="button" title="Akku, Verbrauch & Ladelimit">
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
                    <span id="foot-left">Fahrbereit</span>
                    <b id="foot-right"></b>
                  </div>
                </button>
              </div>

              <!-- KACHEL: VERBRAUCH -->
              <div class="tile-slot" id="slot-consumption" data-tile="consumption" data-size="2x1">
                <button class="kpi-tile clickable" id="tile-consumption" type="button" title="Verbrauch & Kosten öffnen">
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
              <div class="tile-slot" id="slot-trips" data-tile="trips" data-size="2x1">
                <button class="kpi-tile clickable" id="tile-trips" type="button" title="Fahrtenbuch öffnen">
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
                      <div class="kpi-sub" id="kpi-trips-sub">Letzte 7 Tage</div>
                    </div>
                    <div class="kpi-viz kpi-bars-viz" id="mini-trips-bars"></div>
                  </div>
                </button>
              </div>

              <!-- KACHEL: KLIMA -->
              <div class="tile-slot" id="slot-climate" data-tile="climate" data-size="2x1">
                <button class="action-btn clickable" id="btn-climate" type="button">
                  <div class="action-left">
                    <span class="icon-badge"><ha-icon class="climate-fan" icon="mdi:fan"></ha-icon></span>
                    <div class="action-text">
                      <span class="action-title" data-i18n="tile_climate">Klima</span>
                      <span class="action-sub" id="climate-sub">Steuern</span>
                    </div>
                  </div>
                  <ha-icon class="action-chevron" icon="mdi:chevron-right"></ha-icon>
                </button>
              </div>

              <!-- KACHEL: LADEN -->
              <div class="tile-slot" id="slot-charge" data-tile="charge" data-size="2x1">
                <button class="action-btn clickable" id="btn-charge" type="button">
                  <div class="action-left">
                    <span class="icon-badge"><ha-icon icon="mdi:calendar-clock"></ha-icon></span>
                    <div class="action-text">
                      <span class="action-title" data-i18n="tile_charge">Laden</span>
                      <span class="action-sub" id="charge-sub">Planen & Verlauf</span>
                    </div>
                  </div>
                  <ha-icon class="action-chevron" icon="mdi:chevron-right"></ha-icon>
                </button>
              </div>

              <!-- KACHEL: STANDORT -->
              <div class="tile-slot" id="slot-location" data-tile="location" data-size="4x1">
                <button class="loc-card clickable" id="loc-btn" type="button">
                  <svg class="loc-map-bg" viewBox="0 0 200 80" preserveAspectRatio="none" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M10 15 L75 30 L140 10 L195 25"/>
                    <path d="M0 55 L60 45 L125 65 L200 50"/>
                    <path d="M55 0 L75 30 L60 80"/>
                    <path d="M135 0 L125 65 L150 80"/>
                    <circle cx="125" cy="40" r="14" stroke-dasharray="3 3"/>
                  </svg>
                  <div class="loc-left">
                    <span class="icon-badge"><ha-icon icon="mdi:map-marker-outline"></ha-icon></span>
                    <div class="loc-text-col">
                      <span class="loc-kicker" data-i18n="tile_location">Standort</span>
                      <span class="loc-name" id="loc-text">Standort unbekannt</span>
                    </div>
                  </div>
                  <div class="route-pill">
                    <span data-i18n="route">Route</span>
                    <ha-icon icon="mdi:navigation-variant-outline"></ha-icon>
                  </div>
                </button>
              </div>
                        <span class="ev-card-ver-badge" id="ev-card-ver-badge">v0.5.2</span>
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
                    <div class="sheet-title" data-i18n="tile_battery">Akku & Reichweite</div>
                    <div class="sheet-sub" id="sh-bat-status">Fahrbereit</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-battery" type="button" aria-label="Schließen">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>

              <div class="seg-tabs hidden" id="bat-tabs">
                <button class="seg-tab active" data-battab="battery" type="button" data-i18n="tab_battery">Akku</button>
                <button class="seg-tab" data-battab="v2x" id="bat-tab-v2x" type="button" data-i18n="tab_v2x">V2L / V2X</button>
              </div>

              <div class="sheet-pane" id="bat-pane-main">
                <div class="sheet-kpi-grid cols-3">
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
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="avg_cons_lbl">Ø Verbrauch</span>
                    <span class="sheet-mini-val" id="sh-bat-cons">–</span>
                    <span class="sheet-mini-sub" id="sh-bat-cons-unit">kWh/100 km</span>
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

                <div class="sheet-card" id="sh-cycles-card">
                  <div class="sheet-row">
                    <div>
                      <div class="sheet-kicker" data-i18n="cycles_title">Akkuzyklen (Fortlaufend)</div>
                      <div class="sheet-sub" id="sh-cycles-formula-sub">Basis 0,0 + geladene kWh / 77 kWh</div>
                    </div>
                    <div class="limit-val" id="sh-cycles-val">0,0</div>
                  </div>
                  <div class="cost-edit-row" id="sh-cycles-edit-row">
                    <div class="cost-input-wrap">
                      <input type="number" class="ev-num-input" id="sh-cycles-input" min="0" max="10000" step="0.1" inputmode="decimal" placeholder="0,0" style="padding-right:58px;" />
                      <span class="cost-unit" data-i18n="cycles_unit">Zyklen</span>
                    </div>
                    <button type="button" class="cost-save-btn clickable" id="sh-cycles-save" data-i18n="cycles_save">Basis setzen</button>
                  </div>
                </div>

                <div class="sheet-card" id="sh-limit-card">
                  <div class="sheet-row">
                    <div>
                      <div class="sheet-kicker" id="sh-limit-title">Ladelimit</div>
                      <div class="sheet-sub" id="sh-limit-sub">Maximaler Ziel-Ladestand (5-%-Schritte)</div>
                    </div>
                    <div style="display:flex;align-items:center;gap:10px;">
                      <button class="switch-pill hidden" id="sh-ha-limit-sw" type="button" aria-label="HA-Ladelimit aktiv"></button>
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
                </div>

                <div class="sheet-hint hidden" id="sh-limit-hint" data-i18n-html="limit_hint_html">
                  Hinterlege unter <b>Laden, Limit & Timer</b> eine <b>Ladelimit-Entität</b>, um das generelle Limit hier per Slider anzupassen.
                </div>
              </div>

              <div class="sheet-pane hidden" id="bat-pane-v2x">
                <div class="sheet-kpi-grid cols-3">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="v2x_power">V2L / V2X Leistung</span>
                    <span class="sheet-mini-val" id="sh-v2x-kw">0,0 kW</span>
                    <span class="sheet-mini-sub" id="sh-v2x-status-sub">Bereit / Inaktiv</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="v2x_discharged">Entladen (Gesamt)</span>
                    <span class="sheet-mini-val" id="sh-v2x-kwh">0,0 kWh</span>
                    <span class="sheet-mini-sub" id="sh-v2x-sessions-sub">0 Sessions</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="v2x_savings">Ersparnis</span>
                    <span class="sheet-mini-val" id="sh-v2x-savings">0,00 €</span>
                    <span class="sheet-mini-sub" id="sh-v2x-rem-sub">Restzeit –</span>
                  </div>
                </div>

                <div class="sheet-card">
                  <div class="sheet-row">
                    <span class="sheet-kicker" data-i18n="v2x_history">V2L / V2X Historie</span>
                  </div>
                  <div class="hist-list" id="sh-v2x-list"></div>
                </div>
              </div>

              <button class="sheet-link" id="sh-bat-more" type="button">
                <ha-icon icon="mdi:chart-line"></ha-icon>
                <span data-i18n="open_ha_history">Home-Assistant-Verlauf öffnen</span>
              </button>
            </div>
          </dialog>

          <!-- ==================== SHEET 2: LADEN (PLANUNG & HISTORIE) ==================== -->
          <dialog class="ev-sheet" id="sheet-charge">
            <div class="sheet-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:ev-station"></ha-icon></span>
                  <div>
                    <div class="sheet-title" data-i18n="charge_sheet_title">Laden & Verlauf</div>
                    <div class="sheet-sub" id="sh-charge-status">Bereit</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-charge" type="button" aria-label="Schließen">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>

              <div class="seg-tabs" id="charge-tabs">
                <button class="seg-tab active" id="charge-tab-plan-btn" data-tab="plan" type="button">Geplantes Laden</button>
                <button class="seg-tab" data-tab="history" type="button" data-i18n="tab_charge_history">Ladehistorie</button>
              </div>

              <div class="sheet-pane" id="charge-pane-plan">
                <div class="sheet-kpi-grid">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="charge_power">Ladeleistung</span>
                    <span class="sheet-mini-val" id="sh-charge-kw">0,0 kW</span>
                    <span class="sheet-mini-sub" id="sh-charge-eta">Nicht aktiv</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" id="sh-charge-right-kicker">Ziel / Limit</span>
                    <span class="sheet-mini-val" id="sh-charge-limit-read">80 %</span>
                    <span class="sheet-mini-sub" id="sh-charge-soc-read">Aktuell – %</span>
                  </div>
                </div>

                <div class="sheet-kpi-grid hidden" id="sh-live-km-grid">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="added_energy_lbl">Nachgeladen</span>
                    <span class="sheet-mini-val" id="sh-live-added-km">+0 km</span>
                    <span class="sheet-mini-sub" id="sh-live-added-kwh">+0,0 kWh</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="charge_rate_lbl">Laderate</span>
                    <span class="sheet-mini-val" id="sh-live-km-rate">0 km/h</span>
                    <span class="sheet-mini-sub" id="sh-live-km-min">0,0 km/Min</span>
                  </div>
                </div>

                <div class="sheet-card hidden" id="sh-live-curve-card">
                  <div class="sheet-row">
                    <span class="live-head-left">
                      <span class="live-dot"></span>
                      <span class="sheet-kicker" data-i18n="live_curve_title">Aktuelle Ladekurve</span>
                    </span>
                    <button type="button" class="tapering-pill clickable hidden" id="sh-live-tapering-btn" title="DC-Tapering-Korrektur für Restzeit ein-/ausschalten">
                      <ha-icon icon="mdi:chart-bell-curve"></ha-icon>
                      <span id="sh-live-tapering-lbl">Tapering</span>
                    </button>
                  </div>
                  <div class="sheet-sub" id="sh-live-curve-meta" style="font-weight:700;margin-top:-6px;">DC</div>
                  <div id="sh-live-curve-chart"></div>
                  <div class="live-basis-note" id="sh-live-cons-basis"></div>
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
                </div>

                <button class="sheet-cta clickable hidden" id="sh-charge-toggle" type="button">
                  <ha-icon icon="mdi:lightning-bolt"></ha-icon>
                  <span id="sh-charge-toggle-text">Ladevorgang starten</span>
                </button>

                <div class="sheet-hint hidden" id="sh-charge-plan-hint" data-i18n-html="charge_plan_hint_html">
                  Hinterlege unter <b>Laden, Limit & Timer</b> deinen <b>Abfahrts-Timer</b> oder <b>Lade-Schalter</b>, um geplantes Laden hier zu steuern.
                </div>
              </div>

              <div class="sheet-pane hidden" id="charge-pane-history">
                <div class="source-banner hidden" id="charge-source-badge"></div>

                <div class="sheet-card">
                  <div class="sheet-row">
                    <span class="sheet-kicker" data-i18n="charged_energy">Geladene Energie</span>
                    <div class="mini-toggle" id="charge-view-toggle">
                      <button class="mini-pill active" data-view="calendar" type="button">
                        <ha-icon icon="mdi:calendar-month"></ha-icon><span data-i18n="calendar">Kalender</span>
                      </button>
                      <button class="mini-pill" data-view="list" type="button">
                        <ha-icon icon="mdi:format-list-bulleted"></ha-icon><span data-i18n="list">Liste</span>
                      </button>
                    </div>
                  </div>
                  <div id="sh-charge-bars"></div>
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
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:lightning-bolt"></ha-icon></span>
                  <div>
                    <div class="sheet-title" id="cc-title">Ladekurve</div>
                    <div class="sheet-sub" id="cc-sub">Details</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-charge-curve" type="button" aria-label="Schließen">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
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
                  <span class="sheet-mini-sub" data-i18n="energy">Energie</span>
                </div>
              </div>

              <div class="sheet-card">
                <div class="sheet-row">
                  <span class="sheet-kicker" data-i18n="charge_power_axis">Ladeleistung (kW / %)</span>
                  <span class="sheet-sub" id="cc-soc-range" style="font-weight:700;">Start–Ende</span>
                </div>
                <div id="cc-chart"></div>
                <div class="sheet-sub" id="cc-meta" style="text-align:center;font-weight:600;"></div>
              </div>

              <div class="sheet-card">
                <div class="sheet-row">
                  <span class="sheet-kicker" data-i18n="enter_charge_cost">Ladekosten eintragen</span>
                  <span class="sheet-sub" id="cc-cost-rate" style="font-weight:700;color:var(--ev-accent-fg);">– ct/kWh</span>
                </div>
                <div class="cost-edit-row">
                  <div class="cost-input-wrap">
                    <input type="number" class="ev-num-input" id="cc-cost-input" min="0" step="0.01" inputmode="decimal" placeholder="0,00" />
                    <span class="cost-unit" data-currency-sym>€</span>
                  </div>
                  <button type="button" class="cost-save-btn clickable" id="cc-cost-save" data-i18n="save">Speichern</button>
                </div>
              </div>

              <div class="sheet-sub" id="cc-source-note" style="text-align:center;"></div>
            </div>
          </dialog>

          <!-- ==================== SHEET 3: STATISTIK, FAHRTENBUCH & KOSTEN ==================== -->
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
                <button class="sheet-close" id="close-stats" type="button" aria-label="Schließen">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>

              <div class="seg-tabs" id="stats-tabs">
                <button class="seg-tab active" data-tab="usage" type="button" data-i18n="tab_usage">Verbrauch</button>
                <button class="seg-tab" data-tab="trips" type="button" data-i18n="tab_trips">Fahrtenbuch</button>
                <button class="seg-tab" data-tab="costs" type="button" data-i18n="tab_costs">Kosten</button>
              </div>

              <div class="sheet-row">
                <div class="source-banner hidden" id="stats-source-badge" style="flex:1;"></div>
                <div class="mini-toggle" id="st-unit-toggle" style="margin-left:auto;">
                  <button class="mini-pill active" data-unit="kwh_100km" type="button">kWh/100 km</button>
                  <button class="mini-pill" data-unit="wh_km" type="button">Wh/km</button>
                </div>
              </div>

              <!-- TAB 1: VERBRAUCH, ZEITRAUM-AUSWAHL & JAHRESSCHÄTZUNG -->
              <div class="sheet-pane" id="stats-pane-usage">
                <div class="sheet-card">
                  <div class="sheet-row">
                    <div>
                      <div class="sheet-kicker" data-i18n="mileage_7d">Fahrleistung (7 Tage)</div>
                      <div class="sheet-mini-val" id="st-week-km" style="margin-top:2px;">– km</div>
                    </div>
                    <span class="sheet-sub" id="st-week-tap-hint">Tag antippen (km & Ø)</span>
                  </div>
                  <div id="st-mileage-bars"></div>
                </div>

                <!-- Zeitraum-Umschalter: Monatlich / Jährlich / Absolut + Navigation -->
                <div class="sheet-card">
                  <div class="sheet-row">
                    <span class="sheet-kicker" data-i18n="evaluation">Auswertung</span>
                    <div class="mini-toggle" id="st-period-toggle">
                      <button class="mini-pill active" data-period="month" type="button" data-i18n="period_month">Monatlich</button>
                      <button class="mini-pill" data-period="year" type="button" data-i18n="period_year">Jährlich</button>
                      <button class="mini-pill" data-period="all" type="button" data-i18n="period_all">Absolut</button>
                    </div>
                  </div>
                  <div class="cal-head" id="st-period-nav">
                    <button class="cal-nav" id="st-period-prev" type="button" aria-label="Vorheriger Zeitraum">
                      <ha-icon icon="mdi:chevron-left"></ha-icon>
                    </button>
                    <div class="cal-month-title" id="st-period-label">November 2026</div>
                    <button class="cal-nav" id="st-period-next" type="button" aria-label="Nächster Zeitraum">
                      <ha-icon icon="mdi:chevron-right"></ha-icon>
                    </button>
                  </div>
                  <div class="st-trend-wrap">
                    <div class="sheet-row">
                      <span class="sheet-kicker" id="st-cons-trend-title">Verbrauchsentwicklung</span>
                      <span class="sheet-sub" id="st-cons-trend-sub">–</span>
                    </div>
                    <div id="st-cons-trend-chart"></div>
                  </div>
                </div>

                <div class="sheet-kpi-grid">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="avg_cons_lbl">Ø Verbrauch</span>
                    <span class="sheet-mini-val"><span id="st-avg-cons">–</span> <span class="kpi-unit" id="st-avg-cons-unit">kWh/100 km</span></span>
                    <span class="sheet-mini-sub" id="st-cons-sub">– kWh</span>
                  </div>
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" data-i18n="distance_lbl">Fahrstrecke</span>
                    <span class="sheet-mini-val" id="st-period-km">– km</span>
                    <span class="sheet-mini-sub" id="st-period-km-sub">– Fahrten</span>
                  </div>
                </div>

                <!-- Dynamische Jahreskilometer-Schätzung -->
                <div class="sheet-card">
                  <div class="sheet-row">
                    <div>
                      <div class="sheet-kicker" id="st-proj-title">Jahreskilometer-Schätzung</div>
                      <div class="sheet-mini-val" id="st-proj-km" style="margin-top:3px;color:var(--ev-accent-fg);">– km</div>
                      <div class="sheet-sub" id="st-proj-sub">Dynamische Hochrechnung</div>
                    </div>
                    <span class="icon-badge"><ha-icon icon="mdi:trending-up"></ha-icon></span>
                  </div>
                </div>

                <!-- Verbrauch & Streckenanteil nach Straßenart -->
                <div class="sheet-card" id="st-road-class-card">
                  <div class="sheet-kicker" data-i18n="road_stats_title">Verbrauch & Anteil nach Straßenart</div>
                  <div id="st-road-class-list" style="display:flex;flex-direction:column;gap:10px;margin-top:4px;"></div>
                </div>

                <!-- Bordcomputer-Verbrauchskalibrierung (mit dynamischen Einheiten) -->
                <div class="sheet-card" id="st-cons-cal-card">
                  <div class="sheet-row">
                    <div>
                      <div class="sheet-kicker" data-i18n="cons_cal_title">Bordcomputer-Kalibrierung</div>
                      <div class="sheet-sub" id="st-cons-cal-sub">Optional: Langzeit-Strecke & Ø Verbrauch aus dem Auto übernehmen</div>
                    </div>
                    <button type="button" class="mini-pill hidden" id="st-cons-cal-reset" data-i18n="cons_cal_reset">Zurücksetzen</button>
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
                  </div>
                </div>
              </div>

              <!-- TAB 2: FAHRTENBUCH (KALENDER & LISTE) -->
              <div class="sheet-pane hidden" id="stats-pane-trips">
                <div class="sheet-row" style="gap:8px;flex-wrap:wrap;">
                  <span class="sheet-kicker" data-i18n="view_lbl">Ansicht</span>
                  <div style="display:flex;align-items:center;gap:6px;margin-left:auto;">
                    <button class="merge-toggle-btn hidden" id="trip-refresh-names" type="button">
                      <ha-icon icon="mdi:map-marker-radius-outline" style="--mdc-icon-size:14px;"></ha-icon>
                      <span id="trip-refresh-names-lbl" data-i18n="refresh_names_btn">Namen neu bestimmen</span>
                    </button>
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
                      <span id="trip-merge-confirm-lbl">2 Fahrten verbinden</span>
                    </button>
                  </div>
                </div>

                <div class="tag-bar hidden" id="trip-tag-filter-bar"></div>

                <div class="sheet-card hidden" id="trip-tag-summary-card">
                  <div class="sheet-row">
                    <span class="sheet-kicker" id="tag-sum-title">Tag-Auswertung</span>
                    <span class="lt-badge" id="tag-sum-count"></span>
                  </div>
                  <div class="sheet-kpi-grid cols-4" style="margin-top:4px;">
                    <div class="sheet-mini-kpi">
                      <span class="sheet-kicker">Strecke</span>
                      <span class="sheet-mini-val" id="tag-sum-km">–</span>
                      <span class="sheet-mini-sub" id="tag-sum-kwh">– kWh</span>
                    </div>
                    <div class="sheet-mini-kpi">
                      <span class="sheet-kicker">Ø Verbrauch</span>
                      <span class="sheet-mini-val" id="tag-sum-cons">–</span>
                      <span class="sheet-mini-sub" id="tag-sum-cons-u">kWh/100 km</span>
                    </div>
                    <div class="sheet-mini-kpi">
                      <span class="sheet-kicker">Ø Tempo</span>
                      <span class="sheet-mini-val" id="tag-sum-spd">–</span>
                      <span class="sheet-mini-sub" id="tag-sum-drive">Fahrzeit</span>
                    </div>
                    <div class="sheet-mini-kpi">
                      <span class="sheet-kicker">Gesamtkosten</span>
                      <span class="sheet-mini-val" id="tag-sum-cost">–</span>
                      <span class="sheet-mini-sub" id="tag-sum-cost-100">– / 100 km</span>
                    </div>
                  </div>
                  <div class="sheet-sub" id="tag-sum-times" style="margin-top:6px;"></div>
                  <div class="sheet-sub" id="tag-sum-charges" style="margin-top:2px;"></div>
                  <div class="sheet-sub" id="tag-sum-extras" style="margin-top:2px;"></div>
                </div>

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
                <div class="sheet-kpi-grid">
                  <div class="sheet-mini-kpi">
                    <span class="sheet-kicker" id="st-cost-100-kicker">Kosten / 100 km</span>
                    <span class="sheet-mini-val" id="st-cost-100">– €</span>
                    <span class="sheet-mini-sub" id="st-cost-100-sub">Effektiv</span>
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
                </div>

                <div class="sheet-card">
                  <div class="sheet-row">
                    <span class="sheet-kicker" data-i18n="subs_passes_title">Lade-Abos & Pässe</span>
                    <span class="sheet-sub" id="st-abo-total" style="font-weight:700;color:var(--ev-text);">0,00 €</span>
                  </div>
                  <div class="abo-list" id="st-abo-list"></div>
                  <div class="abo-form-box">
                    <div class="sheet-row">
                      <span class="abo-date-lbl" style="font-weight:700;text-transform:uppercase;letter-spacing:0.04em;" data-i18n="add_new">Neu hinzufügen</span>
                      <div class="mini-toggle" id="st-abo-type-toggle">
                        <button class="mini-pill active" data-abotype="recurring" type="button" data-i18n="monthly">Monatlich</button>
                        <button class="mini-pill" data-abotype="once" type="button" data-i18n="one_time">Einmalig</button>
                      </div>
                    </div>
                    <div class="abo-add-form">
                      <input type="text" class="ev-text-input" id="st-abo-name-input" placeholder="z. B. IONITY Passport" />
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
                    <div class="abo-date-field hidden" id="st-abo-charge-wrap" style="margin-top:6px;">
                      <span class="abo-date-lbl">Direkt einer bestimmten Ladung zuordnen (optional)</span>
                      <select class="ev-select" id="st-abo-charge-select" style="width:100%;margin-top:3px;padding:6px 8px;border-radius:10px;border:1px solid var(--ev-tile-border);background:var(--ev-bg);color:var(--ev-text);font-size:12px;">
                        <option value="">Automatisch im 1-Monats-Zeitraum (DC / Anbieter)</option>
                      </select>
                    </div>
                    <div class="abo-preview hidden" id="st-abo-preview"></div>
                    <div class="abo-note" data-i18n-html="abo_note_html">
                      Jeder Abrechnungszeitraum läuft ab dem Starttag genau 1 Monat. <b>Kündigen</b> beendet zum Ende des laufenden Zeitraums, bisherige Beiträge bleiben erhalten.
                    </div>
                  </div>
                </div>

                <div class="sheet-card">
                  <div class="sheet-row">
                    <span class="sheet-kicker" data-i18n="charges_costs_title">Ladevorgänge & Kosten</span>
                    <span class="sheet-sub" data-i18n="tap_to_edit">Antippen zum Bearbeiten</span>
                  </div>
                  <div class="hist-list" id="st-cost-charges-list"></div>
                </div>
              </div>
            </div>
          </dialog>

          <!-- ==================== SHEET 3B: FAHRT-DETAIL & ROUTEN-KARTE ==================== -->
          <dialog class="ev-sheet" id="sheet-trip-detail">
            <div class="sheet-box">
              <div class="sheet-handle"></div>
              <div class="sheet-header">
                <div class="sheet-title-wrap">
                  <span class="sheet-badge"><ha-icon icon="mdi:map-marker-path"></ha-icon></span>
                  <div style="min-width:0;">
                    <div class="sheet-title" id="td-title" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">Fahrt</div>
                    <div class="sheet-sub" id="td-sub">Details</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-trip-detail" type="button" aria-label="Schließen">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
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
                </div>
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="trip_avg_speed_lbl">Ø Tempo</span>
                  <span class="sheet-mini-val" id="td-avg-speed">– km/h</span>
                  <span class="sheet-mini-sub" data-i18n="trip_avg_speed_sub">Durchschnitt</span>
                </div>
                <div class="sheet-mini-kpi">
                  <span class="sheet-kicker" data-i18n="trip_cost_lbl">Kosten</span>
                  <span class="sheet-mini-val" id="td-cost">– €</span>
                  <span class="sheet-mini-sub" id="td-cost-sub" data-i18n="estimated">Geschätzt</span>
                </div>
              </div>

              <div class="sheet-card hidden" id="td-longtrip-card">
                <div class="sheet-row">
                  <span class="sheet-kicker" id="td-longtrip-kicker">Langstrecken-Übersicht</span>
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
                  <span class="sheet-kicker" id="td-profile-title">Verbrauchsverlauf der Fahrt</span>
                  <span class="sheet-sub" id="td-profile-soc-span"></span>
                </div>
                <div id="td-profile-chart"></div>
                <div class="td-road-strip-wrap hidden" id="td-road-strip-wrap">
                  <div class="td-road-strip" id="td-road-strip"></div>
                  <div class="td-road-km-line" id="td-road-km-line"></div>
                </div>
              </div>

              <div class="trip-map-box" id="td-map"></div>
              <div class="sheet-sub" id="td-route-note" style="text-align:center;"></div>

              <button class="sheet-cta primary clickable hidden" id="td-open-nav" type="button">
                <ha-icon icon="mdi:navigation-variant-outline"></ha-icon>
                <span data-i18n="open_route_maps">Route in Karten-App öffnen</span>
              </button>

              <div class="sheet-card hidden" id="td-meta-card">
                <div class="sheet-kicker">Tags (z. B. Schweden 26/27)</div>
                <div class="tag-chip-row" id="td-tags-list"></div>
                <div class="tag-chip-row hidden" id="td-tags-suggest"></div>
                <div class="meta-input-row">
                  <input type="text" id="td-tag-input" placeholder="Tag hinzufügen (z. B. Schweden 26/27)" />
                  <button type="button" class="meta-add-btn" id="td-tag-add-btn">+ Tag</button>
                </div>

                <div class="sheet-kicker" style="margin-top:10px;">Zusatzkosten (Maut, Fähre, Parken …)</div>
                <div class="ec-list" id="td-ec-list"></div>
                <div class="meta-input-row">
                  <input type="text" id="td-ec-label" placeholder="z. B. Maut / Fähre" />
                  <input type="number" class="amt" id="td-ec-amount" min="0" step="0.01" inputmode="decimal" placeholder="0,00 €" />
                  <button type="button" class="meta-add-btn" id="td-ec-add-btn">+</button>
                </div>
              </div>

              <button class="sheet-cta clickable hidden" id="td-unmerge-btn" type="button">
                <ha-icon icon="mdi:source-branch"></ha-icon>
                <span data-i18n="unmerge_btn">In Einzelfahrten aufteilen</span>
              </button>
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
                    <div class="sheet-sub" id="sh-climate-status">Bereit</div>
                  </div>
                </div>
                <button class="sheet-close" id="close-climate" type="button" aria-label="Schließen">
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </div>

              <button class="sheet-cta clickable hidden" id="sh-climate-toggle" type="button">
                <ha-icon icon="mdi:power"></ha-icon>
                <span id="sh-climate-toggle-text">Klimatisierung starten</span>
              </button>

              <div class="sheet-card hidden" id="sh-temp-card">
                <div class="sheet-kicker" data-i18n="target_temp">Zieltemperatur</div>
                <div class="temp-stepper">
                  <button class="step-btn clickable" id="sh-temp-minus" type="button" aria-label="Kälter">
                    <ha-icon icon="mdi:minus"></ha-icon>
                  </button>
                  <div class="temp-display" id="sh-temp-val">21,0 °C</div>
                  <button class="step-btn clickable" id="sh-temp-plus" type="button" aria-label="Wärmer">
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

              <div class="sheet-card hidden" id="sh-climate-timer-card">
                <div class="sheet-row">
                  <div>
                    <div class="sheet-kicker" data-i18n="dep_timer">Abfahrts-Timer</div>
                    <div class="sheet-sub" data-i18n="auto_precond">Automatisch vorklimatisieren</div>
                  </div>
                  <button class="switch-pill hidden" id="sh-climate-timer-sw" type="button" aria-label="Timer"></button>
                </div>
                <div class="sheet-row hidden" id="sh-climate-timer-time-row">
                  <span style="font-size:13px;font-weight:600;" data-i18n="time_lbl">Uhrzeit</span>
                  <input type="time" class="ev-time" id="sh-climate-timer-input" />
                </div>
              </div>

              <div class="sheet-card hidden" id="sh-comfort-card">
                <div class="sheet-kicker" data-i18n="windows_seats">Scheiben & Sitze</div>
                <div class="comfort-grid">
                  <button class="comfort-btn clickable hidden" id="sh-defrost-front-btn" type="button">
                    <span class="comfort-ico"><ha-icon icon="mdi:car-defrost-front"></ha-icon></span>
                    <span class="comfort-info">
                      <span class="comfort-lbl" data-i18n="front_defrost">Frontscheibe</span>
                      <span class="comfort-sub" id="sh-defrost-front-sub">Aus</span>
                    </span>
                  </button>

                  <button class="comfort-btn clickable hidden" id="sh-defrost-rear-btn" type="button">
                    <span class="comfort-ico"><ha-icon icon="mdi:car-defrost-rear"></ha-icon></span>
                    <span class="comfort-info">
                      <span class="comfort-lbl" data-i18n="rear_defrost">Heckscheibe</span>
                      <span class="comfort-sub" id="sh-defrost-rear-sub">Aus</span>
                    </span>
                  </button>

                  <button class="comfort-btn clickable hidden" id="sh-seat-left-btn" type="button">
                    <span class="comfort-ico"><ha-icon icon="mdi:car-seat-heater"></ha-icon></span>
                    <span class="comfort-info">
                      <span class="comfort-lbl" data-i18n="seat_left">Sitz links</span>
                      <span class="comfort-sub" id="sh-seat-left-sub">Aus</span>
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
                      <span class="comfort-sub" id="sh-seat-right-sub">Aus</span>
                      <span class="comfort-bars" id="sh-seat-right-bars">
                        <span class="comfort-bar"></span>
                        <span class="comfort-bar"></span>
                        <span class="comfort-bar"></span>
                      </span>
                    </span>
                  </button>
                </div>
              </div>

              <div class="sheet-card hidden" id="sh-camp-card">
                <div class="sheet-row">
                  <div style="display:flex;align-items:center;gap:10px;min-width:0;">
                    <span class="icon-badge" id="sh-camp-badge"><ha-icon icon="mdi:tent"></ha-icon></span>
                    <div style="min-width:0;">
                      <div style="font-size:13.5px;font-weight:700;" data-i18n="camp_mode">Camping-Modus</div>
                      <div class="sheet-sub" id="sh-camp-sub">Startet Klima automatisch neu</div>
                    </div>
                  </div>
                  <button class="switch-pill" id="sh-camp-sw" type="button" aria-label="Camping-Modus"></button>
                </div>

                <div class="camp-warn hidden" id="sh-camp-low-warn" data-i18n="camp_low_warn">
                  Akkustand liegt unter der Schutzgrenze – automatischer Neustart pausiert.
                </div>

                <div class="camp-sub-section hidden" id="sh-camp-interval-wrap">
                  <div class="sheet-row">
                    <span class="sheet-kicker" data-i18n="restart_interval">Neustart-Intervall</span>
                    <span style="font-size:12.5px;font-weight:700;" id="sh-camp-interval-val">15 Min</span>
                  </div>
                  <div class="chip-row" id="sh-camp-interval-chips">
                    <button class="chip-btn clickable" data-interval="10" type="button">10 Min</button>
                    <button class="chip-btn clickable" data-interval="15" type="button">15 Min</button>
                    <button class="chip-btn clickable" data-interval="20" type="button">20 Min</button>
                    <button class="chip-btn clickable" data-interval="25" type="button">25 Min</button>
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
              </div>

              <div class="sheet-hint hidden" id="sh-camp-setup-hint" data-i18n-html="camp_setup_hint_html">
                <b>Camping-Modus:</b> Hinterlege unter <b>Klima & Timer</b> deinen <b>Camping-Modus Schalter</b> (<code>input_boolean</code> + HA-Automation), damit die Klimatisierung dauerhaft neu gestartet wird.
              </div>

              <div class="sheet-hint hidden" id="sh-climate-hint" data-i18n-html="climate_hint_html">
                Noch keine Klima-Entität gefunden. Wähle oben dein <b>Fahrzeug-Gerät</b> oder unter <b>Klima & Timer</b> eine Entität aus.
              </div>

              <button class="sheet-link hidden" id="sh-climate-more" type="button">
                <ha-icon icon="mdi:chart-line"></ha-icon>
                <span data-i18n="open_ha_details">Home-Assistant-Details öffnen</span>
              </button>
            </div>
          </dialog>
        </div>
      `;

      const root = this.shadowRoot;
      const img = root.getElementById("car-img");
      img.onerror = () => {
        if (img.src !== DEFAULT_CAR_SVG) img.src = DEFAULT_CAR_SVG;
      };

      root.getElementById("status-pill").addEventListener("click", () => this._handleRefreshClick());
      root.getElementById("odo-above-btn").addEventListener("click", () => this._openStatsSheet("trips"));
      root.getElementById("car-btn").addEventListener("click", () => this._handleCarClick());
      root.getElementById("hero-only-btn").addEventListener("click", () => this._handleCarClick());
      root.getElementById("tile-battery").addEventListener("click", () => this._handleBatteryClick());
      root.getElementById("tile-consumption").addEventListener("click", () => this._openStatsSheet("usage"));
      root.getElementById("tile-trips").addEventListener("click", () => this._openStatsSheet("trips"));
      root.getElementById("btn-climate").addEventListener("click", () => this._handleClimateClick());
      root.getElementById("btn-charge").addEventListener("click", () => this._handleChargeClick("plan"));
      root.getElementById("loc-btn").addEventListener("click", () => this._handleLocationClick());

      const bindClose = (dlgId, btnId, onClose) => {
        const dlg = root.getElementById(dlgId);
        const closeNow = () => {
          if (dlg.open) dlg.close();
        };
        root.getElementById(btnId).addEventListener("click", closeNow);
        dlg.addEventListener("click", (e) => {
          if (e.target === dlg) closeNow();
        });
        dlg.addEventListener("close", () => {
          if (onClose) onClose();
          const sIdx = this._sheetStack.indexOf(dlg);
          if (sIdx !== -1) this._sheetStack.splice(sIdx, 1);
          if (dlg._closedByPopstate) {
            dlg._closedByPopstate = false;
            return;
          }
          if (dlg._skipHistoryBack) {
            dlg._skipHistoryBack = false;
            return;
          }
          try {
            if (
              window.history.state &&
              window.history.state._evHeroInst === this._instId &&
              window.history.state._evHeroSheet === dlg.id
            ) {
              this._ignoreNextPopstate += 1;
              window.history.back();
            }
          } catch {}
        });
      };
      bindClose("sheet-battery", "close-battery");
      bindClose("sheet-charge", "close-charge");
      bindClose("sheet-charge-curve", "close-charge-curve");
      bindClose("sheet-trip-detail", "close-trip-detail", () => this._destroyTripMap());
      bindClose("sheet-stats", "close-stats");
      bindClose("sheet-climate", "close-climate");

      root.querySelectorAll("#bat-tabs .seg-tab").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._batteryTab = btn.dataset.battab;
          this._renderBatterySheet();
        });
      });
      const cycSaveBtn = root.getElementById("sh-cycles-save");
      const cycInpEl = root.getElementById("sh-cycles-input");
      if (cycSaveBtn && cycInpEl) {
        const doSaveCycles = async () => {
          const ok = await this._saveCycleBaseline(cycInpEl.value);
          if (ok) {
            cycInpEl.value = "";
            cycSaveBtn.textContent = this._t("cycles_saved");
            setTimeout(() => {
              cycSaveBtn.textContent = this._t("cycles_save");
            }, 1400);
          }
        };
        cycSaveBtn.addEventListener("click", doSaveCycles);
        cycInpEl.addEventListener("keydown", (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            doSaveCycles();
          }
        });
      }
      root.querySelectorAll("#sh-soc-range-toggle .mini-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._socRange = btn.dataset.range;
          this._activeSocIdx = null;
          this._renderBatterySheet();
        });
      });
      const limitSlider = root.getElementById("sh-limit-slider");
      limitSlider.addEventListener("input", () => {
        const snapped = this._snapLimit(limitSlider.value);
        limitSlider.value = String(snapped);
        root.getElementById("sh-limit-val").textContent = `${snapped} %`;
        this._paintLimitSlider(limitSlider, snapped);
        root.querySelectorAll("#sh-limit-chips .chip-btn").forEach((btn) => {
          btn.classList.toggle("active", snapped === Number(btn.dataset.limit));
        });
      });
      limitSlider.addEventListener("change", () => {
        const snapped = this._snapLimit(limitSlider.value);
        this._localChargeLimit = snapped;
        try { localStorage.setItem("ev_hero_local_limit_v1", String(snapped)); } catch {}
        const limitId = this._eff("charge_limit_entity");
        if (limitId && (limitId.startsWith("number.") || limitId.startsWith("input_number."))) {
          this._setNumberEntity(limitId, snapped);
        } else {
          this._updateValues();
        }
      });
      root.querySelectorAll("#sh-limit-chips .chip-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const val = this._snapLimit(btn.dataset.limit);
          this._localChargeLimit = val;
          try { localStorage.setItem("ev_hero_local_limit_v1", String(val)); } catch {}
          limitSlider.value = String(val);
          root.getElementById("sh-limit-val").textContent = `${val} %`;
          this._paintLimitSlider(limitSlider, val);
          const limitId = this._eff("charge_limit_entity");
          if (limitId && (limitId.startsWith("number.") || limitId.startsWith("input_number."))) {
            this._setNumberEntity(limitId, val);
          } else {
            this._updateValues();
          }
        });
      });
      root.getElementById("sh-ha-limit-sw").addEventListener("click", () => {
        this._toggleEntity(this._eff("ha_charge_limit_switch"));
      });
      root.getElementById("sh-bat-more").addEventListener("click", () => {
        const d = root.getElementById("sheet-battery");
        if (d) { d._skipHistoryBack = true; if (d.open) d.close(); }
        this._openMoreInfo(this._eff("soc_entity"));
      });

      root.querySelectorAll("#charge-tabs .seg-tab").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._chargeTab = btn.dataset.tab;
          this._renderChargeSheet();
        });
      });
      root.querySelectorAll("#charge-view-toggle .mini-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._chargeView = btn.dataset.view;
          this._renderChargeSheet();
        });
      });
      root.getElementById("cal-prev").addEventListener("click", () => {
        this._calMonth = new Date(this._calMonth.getFullYear(), this._calMonth.getMonth() - 1, 1);
        this._renderChargeCalendar();
      });
      root.getElementById("cal-next").addEventListener("click", () => {
        this._calMonth = new Date(this._calMonth.getFullYear(), this._calMonth.getMonth() + 1, 1);
        this._renderChargeCalendar();
      });
      root.getElementById("sh-charge-toggle").addEventListener("click", () => {
        const isChg = this._isCharging();
        const pauseId = this._eff("charge_pause_entity");
        const startId = this._eff("charge_switch_entity");
        if (isChg && pauseId) {
          this._toggleEntity(pauseId);
        } else {
          this._toggleEntity(startId || pauseId);
        }
      });
      root.getElementById("sh-charge-timer-sw").addEventListener("click", () => {
        this._toggleEntity(this._eff("charge_timer_switch"));
      });
      root.getElementById("sh-charge-timer-input").addEventListener("change", (e) => {
        this._setTimeEntity(this._eff("charge_timer_time"), e.target.value);
      });
      root.getElementById("sh-live-tapering-btn").addEventListener("click", () => {
        this._dcTaperingEnabled = !this._dcTaperingEnabled;
        this._updateValues();
        this._renderLiveChargeSection();
      });

      const ccCostInp = root.getElementById("cc-cost-input");
      const ccCostSave = root.getElementById("cc-cost-save");
      const commitChargeCost = () => {
        if (!this._selectedCharge) return;
        if (this._saveChargeCost(this._selectedCharge, ccCostInp.value)) {
          ccCostSave.textContent = this._t("saved_ok");
          setTimeout(() => {
            if (ccCostSave) ccCostSave.textContent = this._t("save");
          }, 1200);
        }
      };
      ccCostInp.addEventListener("input", () => {
        const v = parseFloat(String(ccCostInp.value).replace(",", "."));
        const kwh = this._selectedCharge?.kwh || 0;
        root.getElementById("cc-cost-rate").textContent =
          Number.isFinite(v) && v >= 0 && kwh > 0 ? `${this._fmtSubUnitPrice(v / kwh, 1)}/kWh` : `– ${this._currency().sub}/kWh`;
      });
      ccCostInp.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          commitChargeCost();
        }
      });
      ccCostSave.addEventListener("click", commitChargeCost);

      const aboNameInp = root.getElementById("st-abo-name-input");
      const aboPriceInp = root.getElementById("st-abo-price-input");
      const aboStartInp = root.getElementById("st-abo-start-input");
      const aboEndInp = root.getElementById("st-abo-end-input");
      root.querySelectorAll("#st-abo-type-toggle .mini-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._aboFormType = btn.dataset.abotype;
          this._renderStatsSheet();
        });
      });
      const addAboNow = () => {
        const chgSelEl = root.getElementById("st-abo-charge-select");
        const selChargeId = this._aboFormType === "once" && chgSelEl ? chgSelEl.value : "";
        if (this._addAbo(aboNameInp.value, aboPriceInp.value, this._aboFormType, aboStartInp.value, aboEndInp.value, selChargeId)) {
          aboNameInp.value = "";
          aboPriceInp.value = "";
          aboEndInp.value = "";
        }
      };
      root.getElementById("st-abo-add-btn").addEventListener("click", addAboNow);
      aboStartInp.addEventListener("input", () => this._updateAboFormPreview());
      aboStartInp.addEventListener("change", () => this._updateAboFormPreview());
      aboEndInp.addEventListener("input", () => this._updateAboFormPreview());
      aboEndInp.addEventListener("change", () => this._updateAboFormPreview());
      aboPriceInp.addEventListener("input", () => this._updateAboFormPreview());
      aboPriceInp.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          addAboNow();
        }
      });

      root.querySelectorAll("#stats-tabs .seg-tab").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._statsTab = btn.dataset.tab;
          this._renderStatsSheet();
        });
      });
      root.querySelectorAll("#st-unit-toggle .mini-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          const prevUnit = this._effectiveConsumptionUnit();
          const calConsInp = root.getElementById("st-cons-cal-val");
          const prevTypedKwh100 = calConsInp?.value ? this._parseConsumptionToKwh100(calConsInp.value, prevUnit) : NaN;
          this._consumptionUnit = btn.dataset.unit;
          this._userPickedConsumptionUnit = true;
          if (calConsInp && Number.isFinite(prevTypedKwh100)) {
            const conv = this._convConsumption(prevTypedKwh100);
            calConsInp.value = Number.isFinite(conv) ? conv.toFixed(this._consumptionDigits()) : "";
          }
          this._updateValues();
          this._renderOpenSheets();
        });
      });
      const calSaveBtn = root.getElementById("st-cons-cal-save");
      const calResetBtn = root.getElementById("st-cons-cal-reset");
      const calDistInpEl = root.getElementById("st-cons-cal-dist");
      const calConsInpEl = root.getElementById("st-cons-cal-val");
      if (calSaveBtn && calDistInpEl && calConsInpEl) {
        const doSaveConsCal = async () => {
          const ok = await this._saveConsumptionBaseline(calDistInpEl.value, calConsInpEl.value, false);
          if (ok) {
            calDistInpEl.value = "";
            calConsInpEl.value = "";
            calSaveBtn.textContent = this._t("cons_cal_saved");
            setTimeout(() => {
              calSaveBtn.textContent = this._t("cons_cal_save");
            }, 1400);
          }
        };
        calSaveBtn.addEventListener("click", doSaveConsCal);
        [calDistInpEl, calConsInpEl].forEach((inp) => {
          inp.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              doSaveConsCal();
            }
          });
        });
      }
      if (calResetBtn) {
        calResetBtn.addEventListener("click", async () => {
          await this._saveConsumptionBaseline(0, 0, true);
          if (calDistInpEl) calDistInpEl.value = "";
          if (calConsInpEl) calConsInpEl.value = "";
        });
      }
      root.querySelectorAll("#st-period-toggle .mini-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._statsPeriodMode = btn.dataset.period;
          this._activeConsTrendIdx = null;
          this._renderStatsSheet();
        });
      });
      root.getElementById("st-period-prev").addEventListener("click", () => {
        if (this._statsPeriodMode === "month") {
          const list = this._getAvailableMonths();
          const idx = list.indexOf(this._statsSelectedMonth);
          if (idx >= 0 && idx < list.length - 1) this._statsSelectedMonth = list[idx + 1];
        } else if (this._statsPeriodMode === "year") {
          const list = this._getAvailableYears();
          const idx = list.indexOf(this._statsSelectedYear);
          if (idx >= 0 && idx < list.length - 1) this._statsSelectedYear = list[idx + 1];
        }
        this._activeConsTrendIdx = null;
        this._renderStatsSheet();
      });
      root.getElementById("st-period-next").addEventListener("click", () => {
        if (this._statsPeriodMode === "month") {
          const list = this._getAvailableMonths();
          const idx = list.indexOf(this._statsSelectedMonth);
          if (idx > 0) this._statsSelectedMonth = list[idx - 1];
        } else if (this._statsPeriodMode === "year") {
          const list = this._getAvailableYears();
          const idx = list.indexOf(this._statsSelectedYear);
          if (idx > 0) this._statsSelectedYear = list[idx - 1];
        }
        this._activeConsTrendIdx = null;
        this._renderStatsSheet();
      });

      root.querySelectorAll("#trip-view-toggle .mini-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._tripView = btn.dataset.view;
          this._renderStatsSheet();
        });
      });

      const refreshNamesBtn = root.getElementById("trip-refresh-names");
      if (refreshNamesBtn) {
        refreshNamesBtn.addEventListener("click", () => this._triggerRefreshTripNames());
      }
      const mergeToggleBtn = root.getElementById("trip-merge-toggle");
      if (mergeToggleBtn) {
        mergeToggleBtn.addEventListener("click", () => {
          this._tripMergeMode = !this._tripMergeMode;
          this._tripMergeSelectedIds.clear();
          this._renderStatsSheet();
        });
      }
      const mergeCancelBtn = root.getElementById("trip-merge-cancel");
      if (mergeCancelBtn) {
        mergeCancelBtn.addEventListener("click", () => {
          this._tripMergeMode = false;
          this._tripMergeSelectedIds.clear();
          this._renderStatsSheet();
        });
      }
      const mergeConfirmBtn = root.getElementById("trip-merge-confirm");
      if (mergeConfirmBtn) {
        mergeConfirmBtn.addEventListener("click", () => this._submitMergeTrips());
      }
      const unmergeBtn = root.getElementById("td-unmerge-btn");
      if (unmergeBtn) {
        unmergeBtn.addEventListener("click", () => this._submitUnmergeSelectedTrip());
      }
      const tagAddBtn = root.getElementById("td-tag-add-btn");
      const tagInput = root.getElementById("td-tag-input");
      if (tagAddBtn && tagInput) {
        const doAddTag = () => {
          const val = String(tagInput.value || "").trim();
          if (!val) return;
          tagInput.value = "";
          this._addTagToSelectedTrip(val);
        };
        tagAddBtn.addEventListener("click", doAddTag);
        tagInput.addEventListener("keydown", (e) => {
          if (e.key === "Enter") { e.preventDefault(); doAddTag(); }
        });
      }
      const ecAddBtn = root.getElementById("td-ec-add-btn");
      if (ecAddBtn) {
        ecAddBtn.addEventListener("click", () => {
          const lblEl = root.getElementById("td-ec-label");
          const amtEl = root.getElementById("td-ec-amount");
          const lbl = String(lblEl?.value || "").trim();
          const amt = parseFloat(String(amtEl?.value || "").replace(",", "."));
          if (!Number.isFinite(amt) || amt <= 0) return;
          if (lblEl) lblEl.value = "";
          if (amtEl) amtEl.value = "";
          this._addExtraCostToSelectedTrip(lbl || "Zusatzkosten", amt);
        });
      }
      root.getElementById("trip-cal-prev").addEventListener("click", () => {
        this._tripCalMonth = new Date(this._tripCalMonth.getFullYear(), this._tripCalMonth.getMonth() - 1, 1);
        this._renderTripCalendar();
      });
      root.getElementById("trip-cal-next").addEventListener("click", () => {
        this._tripCalMonth = new Date(this._tripCalMonth.getFullYear(), this._tripCalMonth.getMonth() + 1, 1);
        this._renderTripCalendar();
      });
      root.getElementById("td-open-nav").addEventListener("click", () => this._openTripInMaps());

      root.getElementById("sh-climate-toggle").addEventListener("click", () => {
        this._toggleEntity(this._eff("climate_entity"));
      });
      root.getElementById("sh-temp-minus").addEventListener("click", () => {
        const step = this._isFahrenheit() ? 1 : 0.5;
        const defT = this._isFahrenheit() ? 70 : 21;
        this._setClimateTemperature((this._getClimateTemperature() ?? defT) - step);
      });
      root.getElementById("sh-temp-plus").addEventListener("click", () => {
        const step = this._isFahrenheit() ? 1 : 0.5;
        const defT = this._isFahrenheit() ? 70 : 21;
        this._setClimateTemperature((this._getClimateTemperature() ?? defT) + step);
      });
      root.querySelectorAll("#sh-temp-chips .chip-btn").forEach((btn) => {
        btn.addEventListener("click", () => this._setClimateTemperature(Number(btn.dataset.temp)));
      });
      root.getElementById("sh-climate-timer-sw").addEventListener("click", () => {
        this._toggleEntity(this._eff("climate_timer_switch"));
      });
      root.getElementById("sh-climate-timer-input").addEventListener("change", (e) => {
        this._setTimeEntity(this._eff("climate_timer_time"), e.target.value);
      });
      root.getElementById("sh-defrost-front-btn").addEventListener("click", () => {
        this._toggleEntity(this._eff("defrost_front_entity") || this._config.climate_extra_entity);
      });
      root.getElementById("sh-defrost-rear-btn").addEventListener("click", () => {
        this._toggleEntity(this._eff("defrost_rear_entity"));
      });
      root.getElementById("sh-seat-left-btn").addEventListener("click", () => {
        this._cycleSeatEntity(this._eff("seat_left_entity"));
      });
      root.getElementById("sh-seat-right-btn").addEventListener("click", () => {
        this._cycleSeatEntity(this._eff("seat_right_entity"));
      });
      root.getElementById("sh-camp-sw").addEventListener("click", () => {
        this._toggleEntity(this._eff("camp_mode_entity"));
      });
      root.querySelectorAll("#sh-camp-interval-chips .chip-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._setNumberEntity(this._eff("camp_interval_entity"), Number(btn.dataset.interval));
        });
      });
      root.querySelectorAll("#sh-camp-soc-chips .chip-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._setNumberEntity(this._eff("camp_min_soc_entity"), Number(btn.dataset.minsoc));
        });
      });
      root.getElementById("sh-climate-more").addEventListener("click", () => {
        const d = root.getElementById("sheet-climate");
        if (d) { d._skipHistoryBack = true; if (d.open) d.close(); }
        this._openMoreInfo(this._eff("climate_entity"));
      });

      this._currentImgSrc = "";
      this._built = true;
      this._syncThemeClass();
    }

    _applyTileLayout(hasLocObj = true) {
      const root = this.shadowRoot;
      const grid = root?.getElementById("tiles-grid");
      const frame = root?.getElementById("ev-card-frame");
      if (!grid || !frame) return;

      const tiles = normalizeTilesConfig(this._config);
      const layoutMode = this._config.layout || "auto";
      const carPos = this._config.car_position || "left";

      frame.classList.remove("layout-auto", "layout-vertical", "layout-horizontal", "car-left", "car-right", "car-inline", "no-hero");
      frame.classList.add(`layout-${layoutMode}`, `car-${carPos}`);

      const heroTile = tiles.find((t) => t.id === "hero");
      if (!heroTile || !heroTile.visible) {
        frame.classList.add("no-hero");
      }

      const caps = this._getTileCapabilities(hasLocObj);
      const effectiveNonHero = [];
      for (const t of tiles) {
        const slot = root.getElementById(`slot-${t.id}`);
        if (!slot) continue;
        slot.dataset.size = t.size;
        const supported = caps[t.id] !== false;
        const isEffVisible = supported && t.visible;
        slot.classList.toggle("tile-user-hidden", !isEffVisible);
        grid.appendChild(slot);
        if (t.id !== "hero" && isEffVisible) {
          effectiveNonHero.push({ ...t, visible: true });
        }
      }

      const { rowCount } = computeGridPlacement(effectiveNonHero, 4);
      grid.style.setProperty("--ev-hero-rows", String(Math.max(1, rowCount)));
    }

    _syncLocaleAndStaticLabels() {
      const lang = this._lang();
      const cur = this._currency();
      const dUnit = this._distUnit();
      const isImp = this._isImperialDist();
      const isF = this._isFahrenheit();
      const loc = this._locale();
      CURRENT_LOCALE = loc;

      const localeKey = `${lang}|${dUnit}|${isF ? "F" : "C"}|${cur.code}`;
      if (this._lastLocaleKey === localeKey) return;
      const prevDist = this._lastLocaleKey ? this._lastLocaleKey.split("|")[1] : "";
      this._lastLocaleKey = localeKey;

      // If distance system switched (km <-> mi) and user hasn't forced an explicit unit in config, reset consumption unit to match!
      if (prevDist && prevDist !== dUnit && (this._config.consumption_unit || "auto") === "auto") {
        this._consumptionUnit = "auto";
        this._userPickedConsumptionUnit = false;
      }

      const root = this.shadowRoot;
      if (!root) return;

      root.querySelectorAll("[data-i18n]").forEach((el) => {
        el.textContent = this._t(el.dataset.i18n);
      });
      root.querySelectorAll("[data-i18n-html]").forEach((el) => {
        el.innerHTML = this._t(el.dataset.i18nHtml);
      });
      root.querySelectorAll("[data-currency-sym]").forEach((el) => {
        el.textContent = cur.sym;
      });

      const weekUnitEl = root.getElementById("kpi-week-unit");
      if (weekUnitEl) weekUnitEl.textContent = dUnit;

      const weekHintEl = root.getElementById("st-week-tap-hint");
      if (weekHintEl) weekHintEl.textContent = this._t("tap_day_hint", { u: dUnit });

      const cost100Kicker = root.getElementById("st-cost-100-kicker");
      if (cost100Kicker) cost100Kicker.textContent = this._t("cost_per_100", { u: dUnit });

      // Update consumption unit toggle pills (Metric: kWh/100 km | Wh/km  vs  Imperial: mi/kWh | Wh/mi)
      const unitBtns = root.querySelectorAll("#st-unit-toggle .mini-pill");
      if (unitBtns.length === 2) {
        if (isImp) {
          unitBtns[0].dataset.unit = "mi_kwh";
          unitBtns[0].textContent = "mi/kWh";
          unitBtns[1].dataset.unit = "wh_mi";
          unitBtns[1].textContent = "Wh/mi";
        } else {
          unitBtns[0].dataset.unit = "kwh_100km";
          unitBtns[0].textContent = "kWh/100 km";
          unitBtns[1].dataset.unit = "wh_km";
          unitBtns[1].textContent = "Wh/km";
        }
      }

      // Update climate preset temperature chips (°C vs °F)
      const tempChips = root.querySelectorAll("#sh-temp-chips .chip-btn");
      const presets = isF ? [66, 70, 72, 75] : [19, 21, 22, 24];
      const tUnit = this._tempUnit();
      tempChips.forEach((btn, i) => {
        if (presets[i] != null) {
          btn.dataset.temp = String(presets[i]);
          btn.textContent = `${presets[i]} ${tUnit}`;
        }
      });

      // Update camping interval chips label (Min / min)
      const minU = this._t("min_unit");
      root.querySelectorAll("#sh-camp-interval-chips .chip-btn").forEach((btn) => {
        btn.textContent = `${btn.dataset.interval} ${minU}`;
      });
    }

    _updateValues() {
      if (!this._built) return;
      this._refreshDiscovery();
      this._syncThemeClass();
      this._syncLocaleAndStaticLabels();

      const c = this._config;
      const root = this.shadowRoot;
      const sum = this._computeStatsSummary();

      const socId = this._eff("soc_entity");
      const rangeId = this._eff("range_entity");
      const odoId = this._eff("odometer_entity");
      const locId = this._eff("location_entity");
      const climateId = this._eff("climate_entity");
      const climateTempId = this._eff("climate_temp_entity");
      const climateTimerSwId = this._eff("climate_timer_switch");
      const climateTimerTimeId = this._eff("climate_timer_time");
      const defrostFrontId = this._eff("defrost_front_entity") || this._config.climate_extra_entity || "";
      const defrostRearId = this._eff("defrost_rear_entity");
      const seatLeftId = this._eff("seat_left_entity");
      const seatRightId = this._eff("seat_right_entity");
      const campModeId = this._eff("camp_mode_entity");
      const campIntervalId = this._eff("camp_interval_entity");
      const campMinSocId = this._eff("camp_min_soc_entity");
      const limitId = this._eff("charge_limit_entity");
      const chargeSwId = this._eff("charge_switch_entity");
      const chargeTimerSwId = this._eff("charge_timer_switch");
      const chargeTimerTimeId = this._eff("charge_timer_time");

      root.getElementById("title").textContent = this._resolveTitle();
      const subEl = root.getElementById("subtitle");
      if (c.subtitle) {
        subEl.textContent = c.subtitle;
        subEl.classList.remove("hidden");
      } else {
        subEl.classList.add("hidden");
      }

      const socNum = this._getNumber(socId, 0);
      const soc = Math.min(100, Math.max(0, Math.round(socNum)));
      const cap = this._getCapacityKwh();
      const storedKwh = Math.round((soc / 100) * cap);
      const isCharging = this._isCharging();
      const isPlugged = this._isPlugged();
      const kwNum = this._getPowerKw();
      const kwStr = fmtNum(kwNum, 1);
      const limitNum = this._getNumber(limitId, null);
      const dUnit = this._distUnit();

      const rangeInfo = this._getRangeDisplay();
      const rangeNum = rangeInfo.value;
      const rangeUnit = rangeInfo.unit;

      const pill = root.getElementById("status-pill");
      const pillIcon = root.getElementById("pill-icon");
      const pillText = root.getElementById("pill-text");
      if (c.show_status_pill !== false) {
        pill.classList.remove("hidden", "pill-idle", "pill-plugged", "pill-charging");
        if (isCharging) {
          pill.classList.add("pill-charging");
          pillIcon.setAttribute("icon", "mdi:lightning-bolt");
          pillText.textContent = kwNum > 0 ? this._t("charging_kw", { kw: kwStr }) : this._t("charging_short");
        } else if (isPlugged) {
          pill.classList.add("pill-plugged");
          pillIcon.setAttribute("icon", "mdi:refresh");
          const tsShort = toHHMM(Date.parse(this._getStateObj(socId)?.last_updated || "") || Date.now());
          pillText.textContent = this._t("plugged_short", { t: tsShort });
        } else {
          pill.classList.add("pill-idle");
          pillIcon.setAttribute("icon", "mdi:refresh");
          pillText.textContent = this._formatLastUpdated();
        }
      } else {
        pill.classList.add("hidden");
      }

      const odoKm = this._getOdoKm();
      const odoFormatted = odoKm !== null ? this._fmtDist(odoKm, 0) : null;
      const showOdoAbove = Boolean(odoFormatted) && (c.odometer_position || "above_car") !== "hidden";
      root.getElementById("odo-above").classList.toggle("hidden", !showOdoAbove);
      root.querySelectorAll(".odo-val").forEach((el) => (el.textContent = odoFormatted || `– ${dUnit}`));

      root.getElementById("car-stage").classList.toggle("is-charging", isCharging);
      root.getElementById("hero-only-btn").classList.toggle("is-charging", isCharging);
      root.getElementById("tile-battery").classList.toggle("is-charging", isCharging);
      const targetImg = this._resolveCarImage(isCharging, isPlugged);
      const carImg = root.getElementById("car-img");
      if (this._currentImgSrc !== targetImg) {
        this._currentImgSrc = targetImg;
        carImg.src = targetImg;
      }

      const rawSocFloat = this._getNumber(socId, null);
      const odoNow = this._getNumber(odoId, null);
      let displaySocText = "–";
      if (socId && rawSocFloat !== null) {
        if (this._config.sub_soc_estimation !== false && !isCharging) {
          const backendSubEntity = this._eff("sub_soc_entity");
          const backendSubSensor = backendSubEntity ? this._getNumber(backendSubEntity, null) : null;
          const backendSubPayload =
            this._integrationEntry?.sub_soc != null && Number.isFinite(Number(this._integrationEntry.sub_soc))
              ? Number(this._integrationEntry.sub_soc)
              : null;
          const backendSub = backendSubSensor !== null ? backendSubSensor : backendSubPayload;

          if (backendSub !== null && Math.abs(backendSub - rawSocFloat) <= 1.5) {
            displaySocText = fmtNum(backendSub, 1);
          } else if (odoNow !== null && odoNow > 0 && this._haOdoPts.length >= 2 && this._haSocPts.length >= 2) {
            const avgConsEst = this._computeStatsSummary().avgCons || 17.5;
            const liveSub = this._computeSubSocAtTs(this._haOdoPts, this._haSocPts, Date.now(), avgConsEst, "end");
            displaySocText = liveSub != null ? fmtNum(liveSub, 1) : String(soc);
          } else {
            displaySocText = String(soc);
          }
        } else {
          displaySocText = String(soc);
        }
      }
      root.getElementById("soc-val").textContent = displaySocText;
      const showRange = c.show_range !== false && Boolean(rangeId) && rangeNum !== null;
      root.getElementById("range-inline-wrap").classList.toggle("hidden", !showRange);
      if (showRange) {
        root.getElementById("range-val").textContent = Math.round(rangeNum);
        root.getElementById("range-unit").textContent = rangeUnit;
      }

      const sparkPts =
        this._socHistory24h.length >= 2 ? this._socHistory24h : this._getFallbackSoc24h(soc);
      this._renderMiniSparkline(root.getElementById("mini-soc-sparkline"), sparkPts);

      this._updateLiveChargeTracker(isCharging, soc, kwNum);
      const liveChg = isCharging ? this._getActiveChargeData() : null;

      const target = liveChg ? liveChg.target : limitNum !== null && limitNum > soc ? Math.round(limitNum) : soc < 80 ? 80 : 100;
      const timeEntity = target === 80 ? c.time_to_80_entity : target === 100 ? c.time_to_100_entity : null;
      let mins = liveChg ? liveChg.minsRemaining : this._getNumber(timeEntity, null);
      if (mins === null && isCharging && kwNum > 0.5) {
        const kwhNeeded = Math.max(0, ((target - soc) / 100) * cap);
        mins = (kwhNeeded / kwNum) * 60;
      }

      const footLeft = root.getElementById("foot-left");
      const footRight = root.getElementById("foot-right");
      if (isCharging) {
        footLeft.textContent = mins !== null ? `${this._formatDuration(mins)} → ${target}%` : this._t("charging_active");
        footRight.textContent = `${kwStr} kW`;
      } else if (isPlugged) {
        footLeft.textContent = this._t("plugged");
        footRight.textContent = limitNum !== null ? this._t("limit_short", { v: Math.round(limitNum) }) : `~${storedKwh} kWh`;
      } else {
        const v2xFoot = this._getV2xInfo();
        if (v2xFoot.active && v2xFoot.powerKw > 0.05) {
          footLeft.textContent = this._t("v2x_tile_active");
          footRight.textContent = `-${fmtNum(v2xFoot.powerKw, 1)} kW`;
        } else {
          footLeft.textContent = limitNum !== null ? this._t("limit_short", { v: Math.round(limitNum) }) : this._t("ready");
          footRight.textContent = `~${storedKwh} kWh`;
        }
      }

      const lowColor = !isCharging && soc <= 20 ? "#ef4444" : !isCharging && soc <= 30 ? "#f59e0b" : null;
      const batStep = Math.max(10, Math.min(100, Math.round(soc / 10) * 10));
      const batIconName = isCharging
        ? batStep >= 100
          ? "mdi:battery-charging-100"
          : `mdi:battery-charging-${batStep}`
        : batStep >= 100
        ? "mdi:battery"
        : `mdi:battery-${batStep}`;
      const batOnlyIcon = root.getElementById("bat-only-icon");
      if (batOnlyIcon) {
        batOnlyIcon.setAttribute("icon", batIconName);
        batOnlyIcon.style.color = lowColor || "";
      }
      const fill = root.getElementById("bar-fill");
      fill.style.width = `${soc}%`;
      fill.style.background = lowColor || "var(--ev-accent)";
      fill.classList.toggle("shimmer", isCharging);
      root.getElementById("bar-mark-80").classList.toggle("hidden", c.show_80_mark === false);

      root.getElementById("kpi-cons-val").textContent = this._fmtConsumptionVal(sum.avgCons);
      root.getElementById("kpi-cons-unit").textContent = this._consumptionUnitLabel();
      root.getElementById("kpi-cost-sub").textContent = `${this._fmtMoney(sum.costPer100Disp, 2)}/100 ${dUnit}`;

      // Dynamische Verbrauch-Sparkline (letzte 8 Fahrten) + Trend-Pill (invertiert bei mi/kWh!)
      const consTrips = this._trips
        .filter((t) => Number(t.consumption) >= 6 && Number(t.consumption) <= 55)
        .slice(0, 8)
        .reverse();
      const consVals = consTrips.map((t) => this._convConsumption(Number(t.consumption)));
      const avgDisp = this._convConsumption(sum.avgCons);
      this._renderMiniValueSparkline(
        root.getElementById("mini-cons-sparkline"),
        consVals.length >= 2 ? consVals : [avgDisp, avgDisp],
        "grad-mini-cons"
      );
      const consTrendEl = root.getElementById("kpi-cons-trend");
      if (consVals.length >= 1) {
        const latestKwh100 = Number(consTrips[consTrips.length - 1].consumption);
        const latestDisp = consVals[consVals.length - 1];
        const diffDisp = latestDisp - avgDisp;
        const diffKwh100 = latestKwh100 - sum.avgCons;
        const dDigits = this._consumptionDigits();
        const higherBetter = this._isHigherBetterConsumption();
        const isWorse = higherBetter ? diffDisp < 0 : diffKwh100 > 0;
        consTrendEl.classList.remove("hidden", "is-high", "is-neutral");
        if (Math.abs(diffKwh100) < 0.4) {
          consTrendEl.textContent = "≈ Ø";
          consTrendEl.classList.add("is-neutral");
        } else if (diffDisp > 0) {
          consTrendEl.textContent = `↗ +${fmtNum(Math.abs(diffDisp), dDigits)}`;
          if (isWorse) consTrendEl.classList.add("is-high");
        } else {
          consTrendEl.textContent = `↘ -${fmtNum(Math.abs(diffDisp), dDigits)}`;
          if (isWorse) consTrendEl.classList.add("is-high");
        }
      } else {
        consTrendEl.classList.add("hidden");
      }

      root.getElementById("kpi-week-val").textContent = fmtNum(this._convDist(sum.weekKm), 0);
      const lastTrip = this._trips[0];
      root.getElementById("kpi-trips-sub").textContent = lastTrip
        ? this._t("last_trip_short", { dist: this._fmtDist(lastTrip.km, 0) })
        : this._t("last_7_days");

      const miniDays = this._odoDaily.length
        ? this._odoDaily
        : Array.from({ length: 7 }, (_, i) => {
            const d = new Date();
            d.setDate(d.getDate() - (6 - i));
            const iso = toIsoDate(d);
            const km = this._trips.filter((t) => t.date === iso).reduce((s, t) => s + t.km, 0);
            return { date: iso, value: km };
          });
      this._renderMiniWeekBars(root.getElementById("mini-trips-bars"), miniDays);

      const cutoff7d = toIsoDate(new Date(Date.now() - 6 * 86400 * 1000));
      const weekTripCount = this._trips.filter((t) => t.date && t.date >= cutoff7d).length;
      const tripsBadgeEl = root.getElementById("kpi-trips-badge");
      if (weekTripCount > 0) {
        const longLbl = `${weekTripCount} ${weekTripCount === 1 ? this._t("trip_one") : this._t("trip_many")}`;
        tripsBadgeEl.innerHTML = `<span class="pill-long">${longLbl}</span><span class="pill-short">${weekTripCount}×</span>`;
        tripsBadgeEl.classList.remove("hidden", "is-neutral");
      } else {
        tripsBadgeEl.classList.add("hidden");
      }

      const climateObj = this._getStateObj(climateId);
      const climateOn = this._isActive(climateId);
      const climateTemp = this._getClimateTemperature();
      const climateTimerOn = this._isActive(climateTimerSwId);
      const campOn = this._isActive(campModeId);
      const campIntervalNum = this._getNumber(campIntervalId, null);
      const campMinSocNum = this._getNumber(campMinSocId, null);
      const chargeTimerOn = this._isActive(chargeTimerSwId);

      const btnClimate = root.getElementById("btn-climate");
      const climateSub = root.getElementById("climate-sub");
      btnClimate.classList.toggle("is-climate-on", climateOn && !campOn);
      btnClimate.classList.toggle("is-camp-on", campOn);
      if (campOn) {
        climateSub.innerHTML =
          climateTemp != null
            ? `<ha-icon class="camp-sub-ico" icon="mdi:tent"></ha-icon><span>${this._fmtTemp(climateTemp)}</span>`
            : `<ha-icon class="camp-sub-ico" icon="mdi:tent"></ha-icon><span>${this._t("active")}</span>`;
      } else if (climateOn) {
        climateSub.textContent = climateTemp != null ? this._t("active_temp", { temp: this._fmtTemp(climateTemp) }) : this._t("active");
      } else if (climateTimerOn && climateTimerTimeId) {
        climateSub.textContent = this._t("timer_time", { t: this._extractTimeHHMM(climateTimerTimeId) });
      } else if (climateObj) {
        const domain = climateId.split(".")[0];
        climateSub.textContent = domain === "button" || domain === "script" ? this._t("start") : this._t("off");
      } else {
        climateSub.textContent = this._t("control");
      }

      const btnCharge = root.getElementById("btn-charge");
      const chargeSub = root.getElementById("charge-sub");
      btnCharge.classList.toggle("is-charge-on", isCharging || chargeTimerOn);
      if (isCharging) {
        chargeSub.textContent = this._t("charging_kw", { kw: kwStr });
      } else if (chargeTimerOn && chargeTimerTimeId) {
        chargeSub.textContent = this._t("planned_time", { t: this._extractTimeHHMM(chargeTimerTimeId) });
      } else if (this._charges.length > 0) {
        chargeSub.textContent = this._t("sessions_planner", { n: this._charges.length });
      } else {
        chargeSub.textContent = this._t("plan_history");
      }

      const locObj = this._getStateObj(locId);
      if (locObj) {
        const zone = this._formatZoneName(locObj.state);
        const lat = parseFloat(locObj.attributes?.latitude);
        const lon = parseFloat(locObj.attributes?.longitude);

        let locText = this._t("loc_unknown");
        if (zone) {
          locText = zone;
        } else if (Number.isFinite(lat) && Number.isFinite(lon)) {
          const key = this._geoKey(lat, lon);
          const geo = this._geoCache[key];
          if (geo) {
            locText =
              geo.streetFull && geo.city && geo.streetFull !== geo.city
                ? `${geo.streetFull}, ${geo.city}`
                : geo.streetFull || geo.city || this._t("away");
          } else {
            locText = `${lat.toFixed(4)}, ${lon.toFixed(4)}`;
            if (this._pendingCurrentGeo !== key) {
              this._pendingCurrentGeo = key;
              this._fetchGeoAddress(lat, lon)
                .then(() => {
                  this._pendingCurrentGeo = "";
                  this._updateValues();
                })
                .catch(() => {
                  this._pendingCurrentGeo = "";
                });
            }
          }
        }
        root.getElementById("loc-text").textContent = locText;
      }

      this._applyTileLayout(Boolean(locObj));

      const isIgnOn = this._isIgnitionOn();
      root.getElementById("sh-bat-status").textContent = isCharging
        ? this._t("charging_active_kw", { kw: kwStr })
        : isPlugged
        ? this._t("cable_paused")
        : isIgnOn
        ? this._t("driving_ign")
        : this._t("ready");
      const modalSocVal = this._getLiveDisplaySoc(true);
      const modalSocText =
        socId && modalSocVal !== null
          ? this._config.sub_soc_estimation !== false && !isCharging
            ? `${fmtNum(modalSocVal, 1)} %`
            : `${Math.round(modalSocVal)} %`
          : "– %";
      const modalStoredKwh =
        modalSocVal !== null
          ? fmtNum((modalSocVal / 100) * cap, this._config.sub_soc_estimation !== false && !isCharging ? 1 : 0)
          : String(storedKwh);
      root.getElementById("sh-bat-soc").textContent = modalSocText;
      root.getElementById("sh-bat-kwh").textContent = `~${modalStoredKwh} / ${cap} kWh`;
      root.getElementById("sh-bat-range").textContent = rangeNum !== null ? `${Math.round(rangeNum)} ${rangeUnit}` : `– ${dUnit}`;
      const effSocFor100 = modalSocVal !== null && modalSocVal >= 5 ? modalSocVal : soc;
      const est100 = rangeNum !== null && effSocFor100 >= 5 ? Math.round((rangeNum / effSocFor100) * 100) : null;
      root.getElementById("sh-bat-100").textContent = est100 ? `~${est100} ${rangeUnit} (100%)` : this._t("projection");
      root.getElementById("sh-bat-cons").textContent = this._fmtConsumptionVal(sum.avgCons);
      root.getElementById("sh-bat-cons-unit").textContent = this._consumptionUnitLabel();

      const haLimitSwId = this._eff("ha_charge_limit_switch");
      const haLimitOn = this._isActive(haLimitSwId);
      const limitCard = root.getElementById("sh-limit-card");
      const isEditableLimit = Boolean(limitId && (limitId.startsWith("number.") || limitId.startsWith("input_number.")));
      const effLimit = this._snapLimit(limitNum !== null ? limitNum : this._localChargeLimit);

      limitCard.classList.remove("hidden");
      root.getElementById("sh-limit-hint").classList.add("hidden");
      const haSwEl = root.getElementById("sh-ha-limit-sw");
      haSwEl.classList.toggle("hidden", !haLimitSwId);
      haSwEl.classList.toggle("on", haLimitOn);
      root.getElementById("sh-limit-title").textContent = haLimitSwId ? this._t("ha_charge_limit") : this._t("charge_limit");
      root.getElementById("sh-limit-sub").textContent = haLimitSwId
        ? haLimitOn
          ? this._t("ha_limit_on")
          : this._t("ha_limit_off")
        : isEditableLimit
        ? this._t("limit_sub_edit")
        : this._t("limit_sub_local");

      const slider = root.getElementById("sh-limit-slider");
      slider.min = "20";
      slider.max = "100";
      slider.step = "5";
      slider.classList.remove("hidden");
      root.getElementById("sh-limit-chips").classList.remove("hidden");
      if (root.activeElement !== slider) {
        slider.value = String(effLimit);
        root.getElementById("sh-limit-val").textContent = `${effLimit} %`;
      }
      this._paintLimitSlider(slider, Number(slider.value));
      root.querySelectorAll("#sh-limit-chips .chip-btn").forEach((btn) => {
        btn.classList.toggle("active", effLimit === Number(btn.dataset.limit));
      });

      const planTabBtn = root.getElementById("charge-tab-plan-btn");
      if (planTabBtn) {
        planTabBtn.textContent = isCharging ? this._t("tab_active_charge") : this._t("tab_planned_charge");
      }

      root.getElementById("sh-charge-status").textContent = isCharging
        ? this._t("charging_active_kw", { kw: kwStr })
        : chargeTimerOn && chargeTimerTimeId
        ? this._t("planned_for", { t: this._t("time_oclock", { t: this._extractTimeHHMM(chargeTimerTimeId) }) })
        : isPlugged
        ? this._t("plugged_paused")
        : this._t("no_charge_active");

      root.getElementById("sh-charge-kw").textContent = `${kwStr} kW`;
      if (liveChg) {
        root.getElementById("sh-charge-eta").textContent = `Max ${fmtNum(liveChg.peakKw, 1)} · Ø ${fmtNum(liveChg.avgKw, 1)} kW`;
        root.getElementById("sh-charge-right-kicker").textContent = this._t("expected_end");
        root.getElementById("sh-charge-limit-read").textContent = liveChg.etaTimeStr;
        const tapTag = liveChg.taperingApplied ? " (Tapering)" : "";
        root.getElementById("sh-charge-soc-read").textContent =
          liveChg.minsRemaining !== null && liveChg.socCurrent < liveChg.target
            ? this._t("remaining_eta", { dur: this._formatDuration(liveChg.minsRemaining), tap: tapTag, s0: liveChg.socCurrent, s1: liveChg.target })
            : this._t("soc_target", { s0: liveChg.socCurrent, s1: liveChg.target });
      } else {
        root.getElementById("sh-charge-eta").textContent = isPlugged ? this._t("cable_connected") : this._t("not_plugged");
        root.getElementById("sh-charge-right-kicker").textContent = this._t("target_limit");
        root.getElementById("sh-charge-limit-read").textContent = `${effLimit} %`;
        root.getElementById("sh-charge-soc-read").textContent = socId ? this._t("current_soc", { v: soc }) : this._t("soc_unknown");
      }
      if (root.getElementById("sheet-charge")?.open && this._chargeTab === "plan") {
        this._renderLiveChargeSection();
      }

      const hasChargeTimer = Boolean(chargeTimerSwId || chargeTimerTimeId);
      root.getElementById("sh-charge-timer-card").classList.toggle("hidden", !hasChargeTimer);
      if (hasChargeTimer) {
        const sw = root.getElementById("sh-charge-timer-sw");
        sw.classList.toggle("hidden", !chargeTimerSwId);
        sw.classList.toggle("on", chargeTimerOn);
        root.getElementById("sh-charge-timer-time-row").classList.toggle("hidden", !chargeTimerTimeId);
        if (chargeTimerTimeId) {
          const inp = root.getElementById("sh-charge-timer-input");
          if (root.activeElement !== inp) inp.value = this._extractTimeHHMM(chargeTimerTimeId);
        }
      }

      const chargePauseId = this._eff("charge_pause_entity");
      const shChargeToggle = root.getElementById("sh-charge-toggle");
      if (chargeSwId || chargePauseId) {
        const domain = (chargeSwId || chargePauseId).split(".")[0];
        const swOn = (chargeSwId && this._isActive(chargeSwId)) || isCharging;
        shChargeToggle.classList.remove("hidden");
        shChargeToggle.classList.toggle("primary", !swOn);
        if (isCharging && chargePauseId) {
          root.getElementById("sh-charge-toggle-text").textContent = this._t("pause_charge");
        } else if (domain === "button" || domain === "script") {
          root.getElementById("sh-charge-toggle-text").textContent = chargeSwId ? this._t("start_charge") : this._t("pause_charge");
        } else {
          root.getElementById("sh-charge-toggle-text").textContent = swOn ? this._t("pause_charge") : this._t("start_charge");
        }
      } else {
        shChargeToggle.classList.add("hidden");
      }

      root.getElementById("sh-charge-plan-hint").classList.toggle("hidden", Boolean(hasChargeTimer || chargeSwId));

      root.getElementById("sh-climate-badge").classList.toggle("is-climate-on", climateOn || campOn);
      root.getElementById("sh-climate-status").textContent = campOn
        ? climateTemp != null
          ? this._t("camp_active_target", { temp: this._fmtTemp(climateTemp) })
          : this._t("camp_active")
        : climateOn
        ? climateTemp != null
          ? this._t("climate_active_target", { temp: this._fmtTemp(climateTemp) })
          : this._t("climate_running")
        : this._t("climate_off");

      const shClimateToggle = root.getElementById("sh-climate-toggle");
      if (climateId) {
        const domain = climateId.split(".")[0];
        shClimateToggle.classList.remove("hidden");
        shClimateToggle.classList.toggle("climate-on", climateOn);
        root.getElementById("sh-climate-toggle-text").textContent =
          domain === "button" || domain === "script"
            ? this._t("precond_start")
            : climateOn
            ? this._t("climate_stop")
            : this._t("climate_start");
      } else {
        shClimateToggle.classList.add("hidden");
      }

      const hasTemp = Boolean(climateTempId) || (Boolean(climateId) && climateId.startsWith("climate."));
      root.getElementById("sh-temp-card").classList.toggle("hidden", !hasTemp);
      if (hasTemp) {
        const tVal = climateTemp ?? (this._isFahrenheit() ? 70 : 21);
        root.getElementById("sh-temp-val").textContent = this._fmtTemp(tVal);
        root.querySelectorAll("#sh-temp-chips .chip-btn").forEach((btn) => {
          btn.classList.toggle("active-climate", Math.abs(Number(btn.dataset.temp) - tVal) < (this._isFahrenheit() ? 0.6 : 0.25));
        });
      }

      const hasClimateTimer = Boolean(climateTimerSwId || climateTimerTimeId);
      root.getElementById("sh-climate-timer-card").classList.toggle("hidden", !hasClimateTimer);
      if (hasClimateTimer) {
        const sw = root.getElementById("sh-climate-timer-sw");
        sw.classList.toggle("hidden", !climateTimerSwId);
        sw.classList.toggle("on-climate", climateTimerOn);
        root.getElementById("sh-climate-timer-time-row").classList.toggle("hidden", !climateTimerTimeId);
        if (climateTimerTimeId) {
          const inp = root.getElementById("sh-climate-timer-input");
          if (root.activeElement !== inp) inp.value = this._extractTimeHHMM(climateTimerTimeId);
        }
      }

      const hasComfort = Boolean(defrostFrontId || defrostRearId || seatLeftId || seatRightId);
      root.getElementById("sh-comfort-card").classList.toggle("hidden", !hasComfort);

      const updateDefrostBtn = (btnId, subId, entityId) => {
        const btn = root.getElementById(btnId);
        const has = Boolean(entityId);
        btn.classList.toggle("hidden", !has);
        if (!has) return;
        const on = this._isActive(entityId);
        const domain = entityId.split(".")[0];
        btn.classList.toggle("is-heat-on", on);
        root.getElementById(subId).textContent =
          domain === "button" || domain === "script" ? this._t("trigger") : on ? this._t("on") : this._t("off");
      };

      const updateSeatBtn = (btnId, subId, barsId, entityId) => {
        const btn = root.getElementById(btnId);
        const has = Boolean(entityId);
        btn.classList.toggle("hidden", !has);
        if (!has) return;
        const st = this._getSeatState(entityId);
        btn.classList.toggle("is-heat-on", st.active && st.mode === "heat");
        btn.classList.toggle("is-cool-on", st.active && st.mode === "cool");
        root.getElementById(subId).textContent = st.label;
        const barsWrap = root.getElementById(barsId);
        barsWrap.classList.toggle("hidden", st.maxLevel <= 1);
        barsWrap.querySelectorAll(".comfort-bar").forEach((bar, idx) => {
          bar.classList.toggle("lit", st.active && idx < st.level);
        });
      };

      updateDefrostBtn("sh-defrost-front-btn", "sh-defrost-front-sub", defrostFrontId);
      updateDefrostBtn("sh-defrost-rear-btn", "sh-defrost-rear-sub", defrostRearId);
      updateSeatBtn("sh-seat-left-btn", "sh-seat-left-sub", "sh-seat-left-bars", seatLeftId);
      updateSeatBtn("sh-seat-right-btn", "sh-seat-right-sub", "sh-seat-right-bars", seatRightId);

      const hasCampMode = Boolean(campModeId);
      const campCard = root.getElementById("sh-camp-card");
      campCard.classList.toggle("hidden", !hasCampMode);
      root.getElementById("sh-camp-setup-hint").classList.toggle("hidden", hasCampMode || Boolean(this._integrationEntry));
      if (hasCampMode) {
        campCard.classList.toggle("is-camp-active", campOn);
        root.getElementById("sh-camp-sw").classList.toggle("on", campOn);
        const parts = [];
        if (campIntervalNum != null) parts.push(this._t("camp_every", { m: Math.round(campIntervalNum) }));
        if (campMinSocNum != null) parts.push(this._t("camp_stop_below", { s: Math.round(campMinSocNum) }));
        root.getElementById("sh-camp-sub").textContent = campOn
          ? parts.length
            ? this._t("camp_active_parts", { p: parts.join(" · ") })
            : this._t("camp_active_auto")
          : parts.length
          ? this._t("camp_off_parts", { p: parts.join(" · ") })
          : this._t("camp_sub_regular");

        const isLowSocCamp = Boolean(socId && campMinSocNum != null && soc <= campMinSocNum);
        root.getElementById("sh-camp-low-warn").classList.toggle("hidden", !(campOn && isLowSocCamp));

        const hasCampInterval = Boolean(campIntervalId);
        root.getElementById("sh-camp-interval-wrap").classList.toggle("hidden", !hasCampInterval);
        if (hasCampInterval) {
          const iv = campIntervalNum != null ? Math.round(campIntervalNum) : 15;
          root.getElementById("sh-camp-interval-val").textContent = `${iv} ${this._t("min_unit")}`;
          root.querySelectorAll("#sh-camp-interval-chips .chip-btn").forEach((btn) => {
            btn.classList.toggle("active", iv === Number(btn.dataset.interval));
          });
        }

        const hasCampSoc = Boolean(campMinSocId);
        root.getElementById("sh-camp-soc-wrap").classList.toggle("hidden", !hasCampSoc);
        if (hasCampSoc) {
          const ms = campMinSocNum != null ? Math.round(campMinSocNum) : 20;
          root.getElementById("sh-camp-soc-val").textContent = `${ms} %`;
          root.querySelectorAll("#sh-camp-soc-chips .chip-btn").forEach((btn) => {
            btn.classList.toggle("active", ms === Number(btn.dataset.minsoc));
          });
        }
      }

      const hasAnyClimate = Boolean(climateId || hasTemp || hasClimateTimer || hasComfort || hasCampMode);
      root.getElementById("sh-climate-hint").classList.toggle("hidden", hasAnyClimate);
      root.getElementById("sh-climate-more").classList.toggle("hidden", !climateId);
    }
  }

  class EvHeroCardEditor extends HTMLElement {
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
    }

    setConfig(config) {
      this._config = {
        ...EvHeroCard.getStubConfig(),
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
        hass
          .callWS({ type: "ev_cockpit/list_entries" })
          .then((res) => {
            this._entries = Array.isArray(res?.entries) ? res.entries : [];
            this._syncLayoutControls();
          })
          .catch(() => {
            this._entries = [];
          });
      }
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
            c.charge_limit_entity ||
            c.charges_json_url
          ),
          location: Boolean(ic.location || c.location_entity),
        };
      }
      // Fallback ohne Integration: wenn manuelle Sensoren ohne Gerät gesetzt sind, prüfe diese
      if (!c.device_id && (c.soc_entity || c.odometer_entity || c.climate_entity || c.charging_entity || c.location_entity)) {
        return {
          hero: true,
          battery: Boolean(c.soc_entity),
          consumption: Boolean((c.odometer_entity && c.soc_entity) || c.consumption_entity || c.cost_per_100km_entity),
          trips: Boolean(c.odometer_entity || c.trips_json_url),
          climate: Boolean(c.climate_entity || c.climate_temp_entity || c.defrost_front_entity || c.defrost_rear_entity || c.seat_left_entity || c.seat_right_entity || c.camp_mode_entity),
          charge: Boolean(c.charging_entity || c.power_entity || c.plug_entity || c.charge_switch_entity || c.charge_limit_entity || c.charges_json_url || c.soc_entity),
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
      const schemaCfg = EvHeroCard.getFormSchema(this._lang());
      if (this._hass) form.hass = this._hass;
      form.schema = schemaCfg.schema;
      form.computeLabel = schemaCfg.computeLabel;
      form.computeHelper = schemaCfg.computeHelper;
      form.data = this._config;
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
      root.querySelectorAll("#ed-carpos-pills .ed-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.val === carPos);
      });

      const showCarPos = layoutMode !== "vertical";
      root.getElementById("ed-carpos-row").classList.toggle("hidden", !showCarPos);

      // 0. EV-Cockpit-Integrations-Auswahl aktualisieren (falls Integration installiert)
      const intCard = root.getElementById("ed-int-card");
      const intSel = root.getElementById("ed-int-select");
      const intNote = root.getElementById("ed-int-note");
      const matchedEntry = this._getMatchedEntry();
      const caps = this._getEditorTileCaps();

      root.querySelectorAll("[data-ed-i18n]").forEach((el) => {
        el.textContent = this._t(el.dataset.edI18n);
      });
      root.querySelectorAll("[data-ed-i18n-html]").forEach((el) => {
        el.innerHTML = this._t(el.dataset.edI18nHtml);
      });

      if (this._entries.length > 0) {
        intCard.classList.remove("hidden");
        const curId = this._config.entry_id || matchedEntry?.entry_id || "";
        intSel.innerHTML =
          `<option value="">${this._t("ed_manual")}</option>` +
          this._entries
            .map(
              (e) =>
                `<option value="${e.entry_id}" ${e.entry_id === curId ? "selected" : ""}>${e.title}</option>`
            )
            .join("");
        const missingCount = TILE_DEFS.filter((d) => caps[d.id] === false).length;
        intNote.textContent = matchedEntry
          ? missingCount > 0
            ? this._t("ed_conn_missing", { n: missingCount })
            : this._t("ed_conn_all")
          : this._t("ed_select_vehicle");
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

    _buildEditor() {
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
          .pv-tile span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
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
            <div class="ed-row">
              <span class="ed-lbl" data-ed-i18n="ed_vehicle">EV-Cockpit Fahrzeug</span>
              <select class="ed-select" id="ed-int-select"></select>
            </div>
            <div class="ed-hint" id="ed-int-note"></div>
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

      root.querySelectorAll("#ed-carpos-pills .ed-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._emitConfig({ ...this._config, car_position: btn.dataset.val });
          this._syncLayoutControls();
          this._syncForm();
        });
      });

      root.getElementById("ed-reset-btn").addEventListener("click", () => this._resetTiles());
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
        this._emitConfig(next);
        this._syncLayoutControls();
        this._syncForm();
      });

      const form = root.getElementById("ed-ha-form");
      form.addEventListener("value-changed", (ev) => {
        const val = ev.detail?.value;
        if (!val || typeof val !== "object") return;
        const next = { ...this._config, ...val };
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
      });

      this._built = true;
    }
  }

  if (!customElements.get("ev-hero-card-editor")) {
    customElements.define("ev-hero-card-editor", EvHeroCardEditor);
  }

  if (!customElements.get("ev-hero-card")) {
    customElements.define("ev-hero-card", EvHeroCard);
  }

  window.customCards = window.customCards || [];
  if (!window.customCards.some((card) => card.type === "ev-hero-card")) {
    window.customCards.push({
      type: "ev-hero-card",
      name: "EV Hero Card",
      description: "Multilingual, unit-aware Bento EV Cockpit with charging curves, trip log, route maps, climate & cost tracking.",
      preview: true,
    });
  }
})();
