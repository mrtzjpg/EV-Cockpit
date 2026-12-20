import { EvHeroCardRef } from "../constants.js";
import { ensureKodchasanFont } from "../helpers/leaflet.js";

export const CardConfigMixin = (Base) => class extends Base {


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
      design_theme: "default",
      custom_theme_url: "",
      custom_theme: null,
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
      show_ice_comparison: true,
      show_co2_savings: true,
      show_energy_equivalent: true,
      enable_animations: true,
    };
  }

  static getConfigElement() {
    return document.createElement("ev-hero-card-editor");
  }

  static getFormSchema(lang = "de", resolvedSensors = null) {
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
      carto_api_key: "CARTO Basemaps API-Key (optional)",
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
      show_ice_comparison: "Verbrenner-Vergleich anzeigen (Liter & Geld)",
      show_co2_savings: "CO₂-Ersparnis anzeigen (Länder-Strommix)",
      show_energy_equivalent: "Energieäquivalent in Detailansichten anzeigen",
      enable_animations: "UI-Animationen & gleitende Tabs",
      soc_entity: "Akkustand (SoC)",
      range_entity: "Reichweite",
      charging_entity: "Ladestatus",
      charging_attribute: "Ladestatus-Attribut",
      plug_entity: "Steckerstatus",
      power_entity: "Ladeleistung (für Live & Ladekurve)",
      odometer_entity: "Kilometerstand",
      ignition_entity: "Zündungsstatus (On/Off für exakte Fahrten)",
      location_entity: "Standort / GPS-Tracker (auch extern z. B. Freematics)",
      lock_entity: "Türverriegelung / Schloss (Schloss-Symbol auf Karte)",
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
      charge_pause_entity: "Laden Pause / Stopp (Button)",
      charge_reduced_entity: "Reduzierter AC-Ladestrom (5,5 kW)",
      charge_timer_switch: "Geplantes Laden Aktiv-Schalter",
      charge_timer_time: "Abfahrtszeit",
      charge_navigation_path: "Externer Pfad (z. B. #laden)",
      climate_tap_action: "Klick-Aktion (Klima-Button)",
      climate_entity: "Klima-Steuerung",
      climate_status_entity: "Klima-Status-Sensor (optional)",
      climate_remaining_entity: "Klima-Restzeit-Sensor (optional)",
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
      camp_duration_entity: "Camping-Maximaldauer (Stunden, optional)",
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
      carto_api_key: "CARTO Basemaps API Key (optional)",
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
      show_ice_comparison: "Show ICE Fuel & Cost Comparison",
      show_co2_savings: "Show CO₂ Savings (Country Grid Mix)",
      show_energy_equivalent: "Show Fuel Energy Equivalent in Detail Views",
      enable_animations: "UI Animations & Sliding Tabs",
      soc_entity: "Battery SoC",
      range_entity: "Range",
      charging_entity: "Charging Status",
      charging_attribute: "Charging Status Attribute",
      plug_entity: "Plug Status",
      power_entity: "Charging Power (Live & Curves)",
      odometer_entity: "Odometer",
      ignition_entity: "Ignition State (for exact trips)",
      location_entity: "Location / GPS Tracker",
      lock_entity: "Door Lock Status (Lock Icon on Card)",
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
      charge_pause_entity: "Charge Pause / Stop (Button)",
      charge_reduced_entity: "Reduced AC Charging Current (5.5 kW)",
      charge_timer_switch: "Scheduled Charge Switch",
      charge_timer_time: "Departure Time",
      charge_navigation_path: "External Path (e.g. #charging)",
      climate_tap_action: "Tap Action (Climate Tile)",
      climate_entity: "Climate Control",
      climate_status_entity: "Climate Status Sensor (optional)",
      climate_remaining_entity: "Climate Remaining Time Sensor (optional)",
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
      carto_api_key: "Optional & kostenlos (carto.com/basemaps/apikey, ohne Kreditkarte, 5 Mio./Monat): schaltet helle/dunkle CARTO-Karten frei. Leer = Standardkarte ohne Key.",
    };
    const HELPERS_EN = {
      device_id: "Select your car — sensors are auto-detected and the last 10 days of HA history are analyzed.",
      location_entity: "You can also pick a more accurate external GPS tracker here for exact routes.",
      carto_api_key: "Optional & free (carto.com/basemaps/apikey, no credit card, 5M/month): unlocks CARTO Light/Dark maps. Blank = keyless default map.",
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
                    { value: "auto", label: isDe ? "Dynamisch (HA & System)" : "Dynamic (HA & system)" },
                    { value: "system", label: isDe ? "Nur System (OS Light/Dark)" : "System only (OS light/dark)" },
                    { value: "dark", label: isDe ? "Immer Dark (Comet)" : "Always dark (Comet)" },
                    { value: "light", label: isDe ? "Immer Light (ParkVolt)" : "Always light (ParkVolt)" },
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
                    { value: "pt", label: "Português" },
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
          title: isDe ? "Statistik, Fahrtenbuch & Kosten" : "Statistics, Trip Log & Costs",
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
            { name: "show_ice_comparison", selector: { boolean: {} } },
            { name: "show_co2_savings", selector: { boolean: {} } },
            { name: "show_energy_equivalent", selector: { boolean: {} } },
            { name: "show_demo_fallback", selector: { boolean: {} } },
          ],
        },
        {
          type: "expandable",
          flatten: true,
          title: isDe ? "Laden, Limit & Timer" : "Charging, Limit & Timer",
          icon: "mdi:ev-station",
          expanded: false,
          schema: [
            {
              name: "charge_tap_action",
              selector: {
                select: {
                  mode: "dropdown",
                  options: [
                    { value: "popup", label: isDe ? "Eingebautes Laden- & Historie-Sheet" : "Built-in charging & history sheet" },
                    { value: "navigate", label: isDe ? "Externer Pfad (#laden)" : "External path (#charging)" },
                    { value: "more-info", label: isDe ? "Home-Assistant-Details" : "Home Assistant details" },
                  ],
                },
              },
            },
            { name: "charge_limit_entity", selector: { entity: { domain: ["number", "input_number", "sensor"] } } },
            { name: "charge_switch_entity", selector: { entity: { domain: ["switch", "input_boolean", "button", "script"] } } },
            { name: "charge_pause_entity", selector: { entity: { domain: ["button", "switch", "script"] } } },
            { name: "charge_reduced_entity", selector: { entity: { domain: ["switch", "select", "number"] } } },
            { name: "charge_timer_switch", selector: { entity: { domain: ["switch", "input_boolean"] } } },
            { name: "charge_timer_time", selector: { entity: { domain: ["input_datetime", "time"] } } },
            { name: "dc_tapering_correction", selector: { boolean: {} } },
            { name: "charge_navigation_path", selector: { text: {} } },
          ],
        },
        {
          type: "expandable",
          flatten: true,
          title: isDe ? "Klima & Timer" : "Climate & Timer",
          icon: "mdi:fan",
          expanded: false,
          schema: [
            {
              name: "climate_tap_action",
              selector: {
                select: {
                  mode: "dropdown",
                  options: [
                    { value: "popup", label: isDe ? "Eingebautes Klima-Sheet" : "Built-in climate sheet" },
                    { value: "toggle", label: isDe ? "Direkt schalten (Toggle / Press)" : "Switch directly (toggle / press)" },
                    { value: "navigate", label: isDe ? "Externer Pfad (#klima)" : "External path (#climate)" },
                    { value: "more-info", label: isDe ? "Home-Assistant-Details" : "Home Assistant details" },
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
            {
              name: "climate_status_entity",
              selector: {
                entity: {
                  domain: ["sensor", "binary_sensor"],
                },
              },
            },
            {
              name: "climate_remaining_entity",
              selector: {
                entity: {
                  domain: ["sensor"],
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
            { name: "camp_duration_entity", selector: { entity: { domain: ["input_number", "number"] } } },
            { name: "climate_navigation_path", selector: { text: {} } },
          ],
        },
        {
          type: "expandable",
          flatten: true,
          title: isDe ? "Sensoren manuell überschreiben" : "Override sensors manually",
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
            { name: "lock_entity", selector: { entity: { domain: ["lock", "binary_sensor", "sensor"] } } },
            { name: "refresh_entity", selector: { entity: { domain: ["button", "script"] } } },
            { name: "time_to_80_entity", selector: { entity: { domain: "sensor" } } },
            { name: "time_to_100_entity", selector: { entity: { domain: "sensor" } } },
          ],
        },
        {
          type: "expandable",
          flatten: true,
          title: isDe ? "Layout, Bilder & Navigation" : "Layout, Images & Navigation",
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
                        { value: "auto", label: isDe ? "Automatisch (Hoch/Quer)" : "Automatic (portrait/landscape)" },
                        { value: "vertical", label: isDe ? "Immer Hochkant" : "Always portrait" },
                        { value: "horizontal", label: isDe ? "Immer Querformat" : "Always landscape" },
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
                        { value: "left", label: isDe ? "Auto links (Quer)" : "Car on the left (landscape)" },
                        { value: "right", label: isDe ? "Auto rechts (Quer)" : "Car on the right (landscape)" },
                        { value: "inline", label: isDe ? "Frei im Kachel-Raster" : "Free in the tile grid" },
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
                        { value: "above_car", label: isDe ? "km-Pill über dem Auto" : "Odometer pill above the car" },
                        { value: "hidden", label: isDe ? "Ausgeblendet" : "Hidden" },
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
                        { value: "auto", label: isDe ? "Automatisch (Android geo: / iOS / PC)" : "Automatic (Android geo: / iOS / PC)" },
                        { value: "geo", label: isDe ? "Immer App-Auswahl (geo:)" : "Always app picker (geo:)" },
                        { value: "google", label: isDe ? "Immer Google Maps" : "Always Google Maps" },
                        { value: "apple", label: isDe ? "Immer Apple Maps" : "Always Apple Maps" },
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
            { name: "carto_api_key", selector: { text: {} } },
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
                { name: "enable_animations", selector: { boolean: {} } },
              ],
            },
          ],
        },
      ],
      computeLabel: (schema) => (isDe ? LABELS[schema.name] : LABELS_EN[schema.name]) || LABELS[schema.name] || schema.title || schema.name,
      computeHelper: (schema) => {
        const baseHelp = isDe ? HELPERS[schema.name] : HELPERS_EN[schema.name];
        const info = resolvedSensors && schema.name ? resolvedSensors[schema.name] : null;
        if (!info) return baseHelp;
        let statusTxt = "";
        if (info.source === "manual") {
          statusTxt = isDe
            ? "Manuell überschrieben (Feld leeren = zurück auf Auto)"
            : "Manually overridden (clear field to revert to auto)";
        } else if (info.source === "integration") {
          statusTxt = isDe
            ? "Aktiv über EV-Cockpit-Integration"
            : "Active via EV Cockpit integration";
        } else if (info.source === "helper") {
          statusTxt = isDe
            ? "Automatisch von EV Cockpit bereitgestellt"
            : "Auto-provided by EV Cockpit";
        } else if (info.source === "auto") {
          statusTxt = isDe
            ? "Automatisch am Gerät erkannt"
            : "Auto-detected from device";
        } else {
          statusTxt = isDe
            ? "Nicht erkannt (optional manuell wählen)"
            : "Not detected (optional manual override)";
        }
        return baseHelp ? `${statusTxt} · ${baseHelp}` : statusTxt;
      },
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
      ...EvHeroCardRef.getStubConfig(),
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
    if (this._pendingDeepLink || String(window.location.search || window.location.hash || "").includes("ev_sheet=")) {
      this._consumeDeepLink();
    }
  }
};
