# EV Cockpit - Modularisierungs- & Refactoring-Plan

Dieses Dokument beschreibt die aktuelle Codestruktur von EV Cockpit anhand exakt vermessener Zeilenzahlen und definiert eine risikoarme, schrittweise Roadmap in kleinen, einzeln per PR pruefbaren Paketen. Alle Regeln aus [AGENTS.md](./AGENTS.md) sind fuer jede Phase verbindlich.

---

## 1. Bestandsaufnahme (Ist-Stand)

### 1.1 Dateiuebersicht nach Groesse

| Datei | Zeilen | Status |
|---|---:|---|
| `custom_components/ev_cockpit/frontend/ev-hero-card.js` | 26.730 | Monolith #1 (Ziel: `frontend/src/` Module <= 800 Z., Bundle via `esbuild`) |
| `custom_components/ev_cockpit/coordinator.py` | 16.257 | Monolith #2 (Ziel: reine Orchestrierung <= 900 Z.) |
| `custom_components/ev_cockpit/config_flow.py` | 1.460 | Watchlist (spaltet sich spaeter sauber in Setup- & Options-Flow) |
| `custom_components/ev_cockpit/websocket_api.py` | 976 | Grenzbereich (<= 1.000 Z. halten) |
| `custom_components/ev_cockpit/discovery.py` | 752 | Im Zielbereich |
| `custom_components/ev_cockpit/storage.py` | 675 | Im Zielbereich |
| `custom_components/ev_cockpit/frontend/ev-admin-card.js` | 594 | Im Zielbereich |
| `custom_components/ev_cockpit/const.py` | 576 | Im Zielbereich |
| `custom_components/ev_cockpit/__init__.py` | 313 | Im Zielbereich |
| `custom_components/ev_cockpit/sensor.py` | 268 | Im Zielbereich |
| `custom_components/ev_cockpit/ev_catalog.py` | 240 | Im Zielbereich |
| `custom_components/ev_cockpit/switch.py` | 153 | Im Zielbereich |
| `custom_components/ev_cockpit/number.py` | 142 | Im Zielbereich |
| `custom_components/ev_cockpit/time.py` | 106 | Im Zielbereich |
| `custom_components/ev_cockpit/select.py` | 66 | Im Zielbereich |

**Bereits vorhandene Modularisierungs- & Test-Basis (`logic/` + `tests/`):**
Als erster Grundstein existieren bereits reine, HA-unabhaengige Logikmodule (**709 Zeilen**) und erste `pytest`-Tests (**286 Zeilen** inkl. `pyproject.toml` und `.github/workflows/tests.yaml`):
- `custom_components/ev_cockpit/logic/trip_math.py` (315 Z.) -> `tests/test_trip_math.py` (57 Z.)
- `custom_components/ev_cockpit/logic/charging_math.py` (260 Z.) -> `tests/test_charging_math.py` (82 Z.)
- `custom_components/ev_cockpit/logic/cost_ledger.py` (74 Z.) -> `tests/test_cost_ledger.py` (34 Z.)
- `custom_components/ev_cockpit/logic/climate_guard.py` (42 Z.) -> `tests/test_climate_guard.py` (104 Z.)
- `custom_components/ev_cockpit/logic/__init__.py` (18 Z.) & `tests/conftest.py` (9 Z.)

---

### 1.2 Verantwortlichkeiten in `coordinator.py` (16.257 Zeilen = 100 %)

| Zeilenbereich | Zeilen | Anteil | Aktuelle Verantwortlichkeit | Zielmodul | Phase |
|---|---:|---:|---|---|---|
| 1 - 1.040 | 1.040 | 6,4 % | Imports, Config, Lifecycle (`async_start`/`async_stop`), Restore, Rescan | Bleibt verschlankt in `coordinator.py` | Kern |
| 1.041 - 1.245 | 205 | 1,3 % | Live-Fahrzeug-Sensor-Reader (`get_odometer_km`, `get_gps_coords`, ...) | `coordinator.py` (oder `vehicle_reader.py`) | Kern |
| 1.246 - 1.321 | 76 | 0,5 % | Optionaler ABRP Telemetry Sync | `integrations/abrp.py` | Phase 4 |
| 1.322 - 1.541 | 220 | 1,4 % | Abend-Wettercheck & Morgen-Vorklimatisierung | `climate/preconditioning.py` | Phase 4 |
| 1.542 - 1.650 | 109 | 0,7 % | Fahrzeug-Ladeprotokoll-Parser (`extract_charge_log_entry`) | `logic/charging_math.py` | Phase 1 |
| 1.651 - 2.390 | 740 | 4,6 % | Sub-SoC-Estimator & Trip-Profil-Builder | `logic/sub_soc.py`, `logic/trip_profile.py` | Phase 1 |
| 2.391 - 3.976 | 1.586 | 9,8 % | Retroaktive Update- & Recorder-Migrations-Engine | `migrations/history_backfill.py` | Phase 4 |
| 3.977 - 5.042 | 1.066 | 6,6 % | Dynamischer Heimtarif, EVCC-Loadpoints, Smart Charge Planner, Overnight-Pausen, V2X | `logic/charging_planner.py`, `charging/planner.py` | Phase 1 & 4 |
| 5.043 - 5.375 | 333 | 2,0 % | ICE-Kraftstoffpreise (EU-API) & CO2-Ersparnis | `logic/ice_math.py`, `costs/ice_comparison.py` | Phase 2 |
| 5.376 - 8.238 | 2.863 | 17,6 % | Open-Meteo Wetter, 3-Zonen-Autobahnphysik, Effizienz-Score, Saison-/Wetter-Lernmodell, Winterreifen, `compute_stats` | `logic/trip_scoring.py`, `logic/trip_stats.py`, `weather/` | Phase 1 & 3 |
| 8.239 - 8.832 | 594 | 3,7 % | Event-Orchestrierung (Fahrt, Laden, Klima, Standby, Low-Battery Guard) | Verschlankt in `coordinator.py` + `climate/` | Phase 4 |
| 8.833 - 9.385 | 553 | 3,4 % | Sub-Odometer-Kalibrierung & Hybrid Phone GPS/BT Tracking | `trips/tracking.py` | Phase 1 / 3 |
| 9.386 - 10.621 | 1.236 | 7,6 % | Hoehenprofil (Open-Meteo Elevation), OSRM Map-Matching & Hoehenkorrektur | `logic/elevation_math.py`, `trips/elevation.py` | Phase 3 |
| 10.622 - 11.269 | 648 | 4,0 % | Langstrecken-Fahrtkonsolidierung (Auto bei Ladestopp & manuell) | `logic/trip_consolidation.py` | Phase 1 |
| 11.270 - 11.608 | 339 | 2,1 % | Virtual Battery Cost Ledger (gleitender kWh-Preis + Abo-Umlage) | `logic/cost_ledger.py`, `costs/ledger.py` | Phase 2 |
| 11.609 - 13.004 | 1.396 | 8,6 % | Reverse/Forward Geocoding (Nominatim), CPO-Lookup (Overpass + BNetzA), Trip-/Lade-Benennung | `geo/geocoding_cpo.py` | Phase 3 |
| 13.005 - 14.502 | 1.498 | 9,2 % | Live-Ladesession, adaptives AC/DC-Polling, Charge-Log-Merge, Lade-/Klima-Notifications, Power-Alerts | `logic/charging_session.py`, `charging/session.py`, `notifications.py` | Phase 1 & 4 |
| 14.503 - 14.964 | 462 | 2,8 % | Entity-Control-Helper, Camping-Mode, 1-Minuten-Timer-Scheduler | `climate/camping.py`, `coordinator.py` | Phase 4 |
| 14.965 - 15.505 | 541 | 3,3 % | EV-Reichweitenkarte ("Spiegelei": OSRM + Physik + optional HERE v8) | `range_map/calculator.py` | Phase 3 |
| 15.506 - 15.938 | 433 | 2,7 % | Zero-Server Community-Features (Katalog-JSON-Export & P2P Friends Sync Webhook/MQTT) | `friends_sync/sync.py` | Phase 4 |
| 15.939 - 16.257 | 319 | 2,0 % | WebSocket-API-Payloads (`to_summary_payload`, `to_full_payload`) & Admin-Diagnose | `coordinator.py` (oder `payloads.py`) | Kern |

---

### 1.3 Verantwortlichkeiten in `frontend/ev-hero-card.js` (26.730 Zeilen = 100 %)

| Zeilenbereich | Zeilen | Anteil | Aktuelle Verantwortlichkeit | Zielmodul (`frontend/src/`) | Phase |
|---|---:|---:|---|---|---|
| 1 - 3.644 | 3.644 | 13,6 % | `I18N` (5 Sprachen: de/en/fr/es/pt), Konstanten, Formatierer, synthetische Kurven | `i18n/{de,en,fr,es,pt}.js`, `helpers/` | Phase 5 |
| 3.645 - 5.926 | 2.282 | 8,5 % | `EvHeroCard` Konstruktor, Entity-Auto-Resolution, Theme/Unit/Waehrungs-/ICE-/Kosten-Helper | `helpers/`, `index.js` | Phase 5 / 6 |
| 5.927 - 7.425 | 1.499 | 5,6 % | Integration-WS-Client, Local-Cache, Charge/Trip-Metadaten, Kosten/Brutto-kWh, Tags | `data/api.js` | Phase 6 |
| 7.426 - 9.613 | 2.188 | 8,2 % | Daten-Normalisierung (`_normalizeCharge`, `_normalizeTrip`), History-Fallback, Perioden-Stats | `data/normalize.js`, `data/stats.js` | Phase 6 |
| 9.614 - 9.969 | 356 | 1,3 % | Leaflet-Routenkarte & OSRM-Geometrie | `charts/route_map.js` | Phase 5 |
| 9.970 - 11.624 | 1.655 | 6,2 % | SVG-Chart-Renderer (Sparklines, Balken, Splines mit dyn. Y-Achse, Lade-/Live-Kurven, Donuts) | `charts/svg_charts.js`, `charts/charge_curves.js` | Phase 5 |
| 11.625 - 12.872 | 1.248 | 4,7 % | Monatsverbrauchs-Blend, Sheet-Lifecycle/Swipe-to-Dismiss, Range-Map-UI | `sheets/sheet_shell.js`, `sheets/range_map.js` | Phase 6 |
| 12.873 - 15.008 | 2.136 | 8,0 % | Battery-Sheet, Charge-Planner-Details, EVCC-Card, Charge-History/Stats/Calendar/Curve-Sheet | `sheets/battery.js`, `sheets/charge.js` | Phase 6 |
| 15.009 - 18.188 | 3.180 | 11,9 % | Trip-Score, Optimal-Speed, Effizienz/Wetter/Reifen, Trip-Detail & Kombi-Chart, Road-Strip, Trip-Liste, Stats & Kosten | `sheets/stats.js`, `sheets/trip_detail.js` | Phase 6 |
| 18.189 - 23.753 | 5.565 | 20,8 % | Eingebettetes CSS (~2.000+ Z.) + Shadow-DOM-HTML-Template (~3.500+ Z.) + `_bindEvents` + `_applyLanguage` | `styles/*.css`, `templates/` | Phase 5 |
| 23.754 - 24.510 | 757 | 2,8 % | Main Hero Card Live-Render (`_updateValues`) | `components/hero.js` | Phase 6 |
| 24.511 - 25.360 | 850 | 3,2 % | Zero-Server Community-Popups (Share-Card PNG/SVG, Katalog-Export, Friends-Leaderboard) | `sheets/community.js` | Phase 6 |
| 25.361 - 26.730 | 1.370 | 5,1 % | `EvHeroCardEditor` (Visueller Lovelace-Einstellungseditor) | `editor/card_editor.js` | Phase 5 |

---

## 2. Erreichte Ziel-Architektur (Ist-Zustand nach Phase 1-6)

```text
custom_components/ev_cockpit/
  coordinator.py              # Schlanker HA-Orchestrator (977 Z., Mixin-Komposition)
  config_flow.py              # Setup-Flow (310 Z.)
  options_flow.py             # Options-Flow (447 Z.)
  config_schemas.py           # Gemeinsame Config/Options-Schemata & Presets (827 Z.)
  scheduler.py                # 1-Minuten-Timer- & Hintergrund-Scheduler (388 Z.)
  payloads.py                 # WebSocket-Summary/Full-Payloads & Diagnose (347 Z.)
  util.py                     # Gemeinsame Low-Level-Helfer (27 Z.)
  logic/                      # 19 reine Module ohne homeassistant.* / ..const (je 18-678 Z.)
    __init__.py (18), charging_math.py (265), charging_planner.py (345),
    charging_session.py (274), climate_guard.py (42), cost_ledger.py (614),
    elevation_math.py (295), friends_math.py (291), ice_math.py (236),
    naming_math.py (215), notifications_math.py (197), range_math.py (127),
    sub_soc.py (311), trip_consolidation.py (455), trip_math.py (315),
    trip_profile.py (379), trip_scoring.py (678), trip_stats.py (446),
    weather_math.py (262)
  trips/                      # efficiency (551), efficiency_summary (731), osrm (526),
                              # elevation (221), profile (279), events (155),
                              # phone_tracking (258), lifecycle (630), consolidation (266)
  charging/                   # home_tariff (238), notifications (664), planner (371), session (691)
  costs/                      # ledger (251), ice_comparison (190)
  weather/                    # car_weather (446)
  climate/                    # preconditioning (264), sessions (517), notifications (203), camping (122)
  geo/                        # cpo (566), naming (746)
  range_map/                  # calculator (491)
  vehicle/                    # reader (251)
  integrations/               # abrp (101), evcc (203)
  friends_sync/               # sync (259)
  migrations/                 # history_extract (765), runner (520), trip_repair (386)
  frontend/
    ev-hero-card.js           # Generiertes Einzel-Bundle fuer HACS (24.794 Z., Build via esbuild)
    ev-admin-card.js          # Schlanke Admin-Card (594 Z.)

frontend/
  build.mjs                   # esbuild-Build & --check Verification (52 Z.)
  src/                        # 58 modulare ES-Quelltexte (alle 24-863 Z., <= 900 Z.)
    index.js (118), constants.js (130), locale.js (24)
    i18n/{de,en,es,fr,pt,index}.js
    templates/{build_dom,html_1..4,styles_1..4}.js
    bindings/{events_1..3,events_helpers}.js
    helpers/{demo,discovery,format,leaflet,tiles}.js
    card/{actions,config,core,locale_units}.js
    data/{abos,api,history_extract,history_trips,meta,normalize,road_stats,stats,tags}.js
    charts/{charge_curves,live_charge,route_map,svg_charts}.js
    sheets/{battery,charge_history,charge_planner,community_friends,community_share,
            range_map,stats_efficiency,stats_render,trip_detail,trip_list,trip_score}.js
    components/hero.js (863)
    editor/{editor_core (697), editor_render (665)}.js

tests/                        # 19 Testdateien + conftest.py (offline via pytest -q)
  conftest.py, test_*.py
```

**Dokumentierte Architekturentscheidungen & Abweichungen vom Ursprungsentwurf:**
- **Backend Mixin-Pattern:** Statt tief verschachtelter Wrapper-Objekte mit Parameter-Tunneling wurden die Bereiche als flache Mixins auf `EvCockpitManager` ausgelagert (z. B. `trips/`, `charging/`, `climate/`, `geo/`, `migrations/`). Alle Instanzattribute verbleiben zentral in `coordinator.py.__init__`; alle Domain-Dateien bleiben unter 770 Zeilen. Hinweis: Logger-Namen der Mixins nutzen das jeweilige Submodul (`custom_components.ev_cockpit.<paket>.<modul>`), abgedeckt durch den Root-Logger `custom_components.ev_cockpit`.
- **`config_schemas.py` & `options_flow.py`:** `config_flow.py` (vorher 1.481 Z.) wurde in Setup (`config_flow.py`, 310 Z.), Options (`options_flow.py`, 447 Z.) und gemeinsame Schemata (`config_schemas.py`, 827 Z.) aufgeteilt.
- **`frontend/src/` im Repo-Root:** Liegt bewusst ausserhalb von `custom_components/ev_cockpit/`, damit Home Assistant und HACS ausschliesslich die fertige Datei `custom_components/ev_cockpit/frontend/ev-hero-card.js` ausliefern, waehrend `.github/workflows/frontend.yaml` per `npm run check` sicherstellt, dass Bundle und `frontend/src/` stets synchron sind. Innerhalb von `frontend/src/` wird `EvHeroCardRef` (`constants.js`) fuer Rueckverweise genutzt, da `class EvHeroCard` modul-lokal in `index.js` definiert ist.

---

## 3. Priorisierte Schritt-fuer-Schritt-Roadmap (PR-grosse Pakete)

Jeder Schritt ist so zugeschnitten, dass er als eigener, kleiner PR gemerged werden kann, die Integration jederzeit voll funktionsfaehig bleibt und jede ausgelagerte Berechnung sofort durch `pytest` abgesichert wird.

---

### Phase 1 (Prioritaet 1 - ERLEDIGT): Trip- & Charging-Berechnungen + `pytest`-Ausbau

*Ausgangslage:* `pyproject.toml`, `.github/workflows/tests.yaml`, `tests/conftest.py` sowie erste Basisfunktionen in `logic/trip_math.py`, `logic/charging_math.py`, `logic/cost_ledger.py` und `logic/climate_guard.py` existieren bereits. Phase 1 lagert nun die schweren Rechenkerne fuer Fahrten und Laden komplett aus.

- **PR 1.1 - Trip-Kernberechnungen (`sub_soc`, `trip_profile`, `trip_consolidation`) + `pytest`-Tests**
  - **Scope:**
    - Sub-SoC-Estimator & Trip-Profil-Rekonstruktion aus `coordinator.py` (Z. 1.667-2.390) in `logic/sub_soc.py` (~350 Z.) und `logic/trip_profile.py` (~350 Z.) auslagern.
    - Langstrecken-Konsolidierung (Auto-Merge bei Ladestopp + manuelles Verbinden/Trennen, Z. 10.622-11.269) in `logic/trip_consolidation.py` (~450 Z.) extrahieren.
    - Duplikate/toten Code in diesen Funktionen direkt entfernen; `coordinator.py` delegiert nur noch an `logic/`.
  - **Pflicht-Tests:** `tests/test_sub_soc.py`, `tests/test_trip_profile.py`, `tests/test_trip_consolidation.py` (inkl. Edge-Cases: kurze Fahrten, fehlende Nodes, negative SoC-Spruenge, Mehrfach-Merges).
  - **Ziel-Groesse:** ~1.150 Z. aus `coordinator.py` entfernt; neue Dateien je <= 500 Z.

- **PR 1.2 - Trip-Physik, Effizienz-Score & Statistik-Aggregation (`trip_scoring`, `trip_stats`)**
  - **Scope:**
    - 3-Zonen-Autobahnphysik, 1-100 Effizienz-Score, Perioden-Aggregation (7 Tage, Monats-Blend inkl. Vormonat, 30 Tage, Jahr, Gesamt) sowie Katalog-Fallback-Logik (`estimated`) aus `coordinator.py` (reine Rechenfunktionen innerhalb Z. 5.376-8.238) in `logic/trip_scoring.py` (~550 Z.) und `logic/trip_stats.py` (~500 Z.) extrahieren.
  - **Pflicht-Tests:** `tests/test_trip_scoring.py`, `tests/test_trip_stats.py` (Charakterisierungstests vorab fuer Stadt/Land/Autobahn, Kaelte/Regen, Monatswechsel und Null-Daten-Fallback).
  - **Ziel-Groesse:** ~1.100 Z. aus `coordinator.py` entfernt; neue Dateien je <= 600 Z.

- **PR 1.3 - Smart Charge Planner, Overnight-Pausen & Lade-Reconciliation**
  - **Scope:**
    - Smart-Charge-Planner-Mathematik (11 kW vs. 5,5 kW Reduktion, max. 2 Pausen mit 50-%-Restziel, dynamische Stromtarif-Fenster, Abfahrtszeit-Planung, Blockiergebuehr-Minimierung) aus `coordinator.py` (Z. 4.060-5.042) in `logic/charging_planner.py` (~600 Z.) extrahieren.
    - Fahrzeug-Ladeprotokoll-Parser (Z. 1.542-1.650), Live-ETA & Ladekurven-Merge-Logik (aus Z. 13.005-14.502) in `logic/charging_math.py` / `logic/charging_session.py` (~450 Z.) auslagern.
  - **Pflicht-Tests:** `tests/test_charging_planner.py` + Erweiterung `tests/test_charging_math.py` (AC/DC-Verluste, Brutto- vs. Netto-kWh, Pausen-Nachkorrektur bei veraenderter Ladeleistung, Tariffenster).
  - **Erwarteter Gesamteffekt Phase 1:** `coordinator.py` schrumpft um ca. 3.500-4.000 Zeilen; die gesamte kritische Fahrt- und Lade-Mathematik ist schnell und isoliert mit `pytest -q` getestet.

---

### Phase 2 (ERLEDIGT): Kosten, Virtual Battery Cost Ledger & ICE/CO2-Vergleich

- **PR 2.1 - Virtual Battery Cost Ledger, Tarifslots & Abo-Umlage (`logic/cost_ledger.py`) - ERLEDIGT**
  - **Scope:** Tarifslot-Parser (`parse_tariff_forecast_slots`), Live-Kostenintegration (`accumulate_active_charge_cost_slice`), Monatsarithmetik (`add_months_iso_str`), Abo-Monats- und Ladeumlage (`compute_active_monthly_abo_cost`, `compute_charge_abo_allocations`), effektiver Strompreis (`resolve_effective_price_per_kwh`) sowie das Virtual Battery Cost Ledger (`replay_virtual_battery_cost_ledger`) in reines Python ausgelagert.
  - **Pflicht-Tests:** Ausgebaut in `tests/test_cost_ledger.py` (Tarifeinheiten, Nordpool/24h/96-Slot-Parsing, gleitender kWh-Durchschnitt, PV-Anteil/Gruenstrom, Zusatzkosten, Einmal-/Monats-Abos, Mehr-Etappen-Rollups).

- **PR 2.2 - ICE-Vergleichskraftstoff & CO2-Ersparnis (`logic/ice_math.py`, `costs/ice_comparison.py`) - ERLEDIGT**
  - **Scope:** Laenderaufloesung, Kraftstoff-/CO2-Sensor-Normalisierung, EU-Board-/Historien-Preisaufloesung und Vergleichs-Aggregation nach `logic/ice_math.py` ausgelagert; asynchroner HTTP-Client, Caching und Backfill in `costs/ice_comparison.py` (ueber `costs/__init__.py`) gekapselt.
  - **Pflicht-Tests:** `tests/test_ice_math.py` (ISO3->ISO2, Cent/Gallon/kg-Normalisierung, Prioritaetskette Sensor/Live/Historie/Fallback, Benzin/Diesel-CO2, Leereintraege).

---

### Phase 3 (ERLEDIGT): Wetter, Hoehenprofil/OSRM, Geocoding/CPO & Reichweitenkarte

- **PR 3.1 - Wetter-Lernmodell & Winterreifen-Kalibrierung (`logic/weather_math.py`, `weather/car_weather.py`) - ERLEDIGT**
  - **Scope:** Reine Wetter-, Temperatur- und Winterreifen-Lernfunktionen nach `logic/weather_math.py` (262 Z.) ausgelagert; HA-Orchestrierung & Open-Meteo-Abruf in `weather/car_weather.py` (446 Z.).
  - **Pflicht-Tests:** `tests/test_weather_math.py` (3 Tests).

- **PR 3.2 - Hoehenprofil & OSRM Map-Matching (`logic/elevation_math.py`, `trips/elevation.py`, `trips/osrm.py`) - ERLEDIGT**
  - **Scope:** Reine Hoehen- und Glättungsmathematik nach `logic/elevation_math.py` (295 Z.) ausgelagert; OSRM/Elevation-Adapter in `trips/osrm.py` (526 Z.) und `trips/elevation.py` (221 Z.).
  - **Pflicht-Tests:** `tests/test_elevation_math.py` (3 Tests).

- **PR 3.3 - Geocoding, BNetzA/Overpass CPO-Lookup & Benennungslogik (`geo/cpo.py`, `geo/naming.py`, `logic/naming_math.py`) - ERLEDIGT**
  - **Scope:** Reine Benennungs- & CPO-Hilfsfunktionen nach `logic/naming_math.py` (215 Z.) ausgelagert; CPO-Lookup in `geo/cpo.py` (566 Z.) und Adress-/Benennungs-Orchestrierung in `geo/naming.py` (746 Z.).
  - **Pflicht-Tests:** `tests/test_naming_math.py` (3 Tests).

- **PR 3.4 - EV-Reichweitenkarte "Spiegelei" (`logic/range_math.py`, `range_map/calculator.py`) - ERLEDIGT**
  - **Scope:** Reine Polygon-/Reichweiten-Geometrie nach `logic/range_math.py` (127 Z.) ausgelagert; OSRM/HERE-Orchestrierung in `range_map/calculator.py` (491 Z.) plus `tests/test_range_math.py` (3 Tests).

---

### Phase 4 (ERLEDIGT): Klima, Notifications, EVCC/ABRP, Migrationen, Friends Sync & Config-Flow

Ziel nach Abschluss von Phase 4 erreicht: **`coordinator.py` liegt bei 977 Zeilen** (reine Orchestrierung, unterhalb der 1.000-Zeilen-Grenze).

- **PR 4.1 - Klima, Vorklimatisierung, Camping & Low-Battery Guard (`climate/`) - ERLEDIGT**
  - **Scope:** Ausgelagert in `climate/preconditioning.py` (264 Z.), `climate/sessions.py` (517 Z.), `climate/notifications.py` (203 Z.) und `climate/camping.py` (122 Z.); geprueft gegen `tests/test_climate_guard.py`.

- **PR 4.2 - Live-Ladesession, Notifications, EVCC & ABRP (`charging/`, `integrations/`) - ERLEDIGT**
  - **Scope:** Ausgelagert in `charging/home_tariff.py` (238 Z.), `charging/planner.py` (371 Z.), `charging/notifications.py` (664 Z.), `charging/session.py` (691 Z.), `integrations/abrp.py` (101 Z.), `integrations/evcc.py` (203 Z.) sowie `logic/notifications_math.py` (197 Z.) + `tests/test_notifications_math.py`.

- **PR 4.3 - Retroaktive Migrations- & Recorder-Backfill-Engine (`migrations/`) - ERLEDIGT**
  - **Scope:** Aufgeteilt in `migrations/trip_repair.py` (386 Z.), `migrations/history_extract.py` (765 Z.) und `migrations/runner.py` (520 Z.).

- **PR 4.4 - Zero-Server Community & P2P Friends Sync (`logic/friends_math.py`, `friends_sync/sync.py`) - ERLEDIGT**
  - **Scope:** Reine Anonymisierungs- & Paketfunktionen nach `logic/friends_math.py` (291 Z.) mit `tests/test_friends_math.py` (2 Tests) ausgelagert; Transport/Orchestrierung in `friends_sync/sync.py` (259 Z.).

- **PR 4.5 - `config_flow.py` & Hilfsschichten aufteilen - ERLEDIGT**
  - **Scope:** `config_flow.py` (vorher 1.481 Z.) in `config_flow.py` (310 Z.), `options_flow.py` (447 Z.) und `config_schemas.py` (827 Z.) getrennt; `vehicle/reader.py` (251 Z.), `scheduler.py` (388 Z.), `payloads.py` (347 Z.) und `util.py` (27 Z.) extrahiert.

---

### Phase 5 (ERLEDIGT): Frontend Build-Pipeline (`esbuild`) & statische Module

- **PR 5.1 - `esbuild`-Pipeline + Parity-Verifikation - ERLEDIGT**
  - **Scope:** `package.json`, `frontend/build.mjs` (52 Z.) und `.github/workflows/frontend.yaml` eingerichtet; erzeugt identisch ladbare Einzeldatei `custom_components/ev_cockpit/frontend/ev-hero-card.js` fuer HACS/Lovelace.

- **PR 5.2 - `I18N` (5 Sprachen), Templates, Styles & Event-Bindings extrahieren - ERLEDIGT**
  - **Scope:** `frontend/src/i18n/{de,en,es,fr,pt,index}.js`, `frontend/src/templates/{styles_1..4,html_1..4,build_dom}.js` und `frontend/src/bindings/{events_1..3,events_helpers}.js` extrahiert (`_buildDOM` Byte-fuer-Byte HTML-Paritaet verifiziert).

- **PR 5.3 - Charts, Leaflet-Karte & Lovelace Visual Editor extrahieren - ERLEDIGT**
  - **Scope:** `frontend/src/charts/{svg_charts,live_charge,charge_curves,route_map}.js` und `frontend/src/editor/{editor_core,editor_render}.js` (`EvHeroCardEditor`).

---

### Phase 6 (ERLEDIGT): Frontend Daten-Schicht, Sheet-Komponenten & Hero-Card

- **PR 6.1 - Daten-Schicht & Normalizer (`frontend/src/data/`, `frontend/src/helpers/`) - ERLEDIGT**
  - **Scope:** `data/{api,normalize,stats,history_extract,history_trips,abos,meta,tags,road_stats}.js` und `helpers/{demo,discovery,format,leaflet,tiles}.js`.

- **PR 6.2 - Einzelne Detail-Sheets (`frontend/src/sheets/`) - ERLEDIGT**
  - **Scope:** Aufgeteilt in 11 Module (`battery.js`, `charge_planner.js`, `charge_history.js`, `stats_efficiency.js`, `stats_render.js`, `trip_score.js`, `trip_list.js`, `trip_detail.js`, `range_map.js`, `community_share.js`, `community_friends.js`; alle <= 846 Z.).

- **PR 6.3 - Hero-Komponente, Card-Lifecycle & schlanker Entry-Point - ERLEDIGT**
  - **Scope:** `components/hero.js` (863 Z.), `card/{core,config,actions,locale_units}.js` und `frontend/src/index.js` (118 Z.); alle 58 Module in `frontend/src/` liegen bei 24-863 Zeilen (<= 900 Z.).

---

## 4. Qualitaets- & Sicherheitsnetz pro PR

Damit waehrend keiner Phase bestehende Funktionen brechen, gilt fuer jeden einzelnen PR:

1. **Keine Breaking Changes:** `.storage/ev_cockpit_*` Formate, HA Entity-IDs, WebSocket-Commands, Lovelace-Konfigurationsschluessel (`custom:ev-hero-card`) und der HACS-Auslieferungspfad bleiben 100 % abwaertskompatibel.
2. **Groessenlimit eingehalten:** Keine neu angelegte oder wesentlich geaenderte Quelldatei ueberschreitet 1.000 Zeilen (Ziel: 500-800 Zeilen).
3. **Test-Pflicht erfuellt:** Jede ausgelagerte Berechnung besitzt deterministische `pytest`-Tests unter `tests/`; die CI-Pipeline (`.github/workflows/tests.yaml`) ist gruen.
4. **Syntax- & HA-Checks gruen:** `node --check` fuer JS, gueltige JSON-Syntax sowie vollstaendige Schluessel-Paritaet ueber alle 5 `translations/*.json` (Hassfest).
5. **Sauberer Diff:** Maximal 1-2 fachlich zusammengehoerende Verantwortlichkeiten pro PR, keine Emojis, kein toter Code, keine unnoetigen Abstraktionen.
