# EV Cockpit - Architecture, Contributor & AI Agent Rules

This document defines binding engineering rules for human contributors and AI coding agents working on EV Cockpit. Follow these rules on every change to keep the repository modular, reviewable, predictable, and safe for Home Assistant users.

---

## 1. Core Clean-Code & Pragmatism Rules
- **Single Responsibility & Small Functions:** Keep functions small, focused, and easy to read with shallow nesting and early returns/guard clauses.
- **No Over-Engineering:** Solve the concrete problem cleanly. Do not invent speculative abstractions, plugin frameworks, deep class hierarchies, or wrapper layers that only pass calls through.
- **Boy Scout Rule:** When touching an area of code, immediately remove dead code, unused imports/helpers, and duplicated logic within scope.
- **Correctness & Clarity First:** Give new modules, classes, and public functions concise docstrings explaining purpose, parameters, and return units (e.g., `kWh`, `km`, `ct/kWh`, `W`).

---

## 2. File Size & Modularization Targets
- **Target maximum file size: 500-1,000 lines per source file** (Python and JavaScript).
- **Zero bloat in monoliths or generated bundles:** Keep every handwritten source module under **1,000 lines**. Never edit the generated bundle `custom_components/ev_cockpit/frontend/ev-hero-card.js` directly (always edit `frontend/src/` and rebuild). Never put large inline math or new UI sheets into `coordinator.py` or `config_flow.py` - extract into focused domain modules instead.
- **Incremental Strangler Fig Refactoring:** Extract one bounded concern at a time -> cover with tests -> delegate from the legacy call site -> delete the old inline implementation. Never attempt risky big-bang rewrites.

---

## 3. Backend Architecture Rules (`custom_components/ev_cockpit/`)

### `coordinator.py` = Orchestration & Mixin Composition Only
- **Allowed in `coordinator.py`:** Home Assistant lifecycle (`async_start`/`async_stop`), entity state subscriptions, instance state initialization (`__init__`), property/device helpers, and composing domain mixins into `EvCockpitManager`.
- **Forbidden in `coordinator.py`:** Complex domain rules, consumption/scoring physics, smart charge planner math, geocoding/CPO parsers, cost ledger arithmetic, or weather learning models.
- **Mixin Rules:** Domain packages compose methods onto `EvCockpitManager` as Python mixin classes (`class *Mixin:`). Mixins must **not** define `__init__` or introduce new hidden mutable instance state outside `coordinator.py`, and shared low-level helpers live in `util.py`.

### Clear Domain Modules
Split backend logic cleanly by domain instead of keeping monolithic files:
- **`logic/` (Pure Math & Stateless Rules - ZERO `homeassistant.*` or `..const` imports):**
  Every pure calculation, heuristic, normalization, or decision function belongs under `custom_components/ev_cockpit/logic/` with zero Home Assistant runtime dependencies so it runs directly under plain `pytest`:
  - `logic/trip_math.py`, `logic/trip_profile.py`, `logic/trip_scoring.py`, `logic/trip_stats.py`, `logic/trip_consolidation.py`, `logic/sub_soc.py`
  - `logic/charging_math.py`, `logic/charging_planner.py`, `logic/charging_session.py`
  - `logic/cost_ledger.py`, `logic/ice_math.py`
  - `logic/weather_math.py`, `logic/elevation_math.py`, `logic/naming_math.py`, `logic/range_math.py`
  - `logic/climate_guard.py`, `logic/notifications_math.py`, `logic/friends_math.py`
- **Domain Mixins & Services (HA & I/O boundaries, each <= 1,000 lines):**
  - `trips/` (`efficiency.py`, `efficiency_summary.py`, `osrm.py`, `elevation.py`, `profile.py`, `events.py`, `phone_tracking.py`, `lifecycle.py`, `consolidation.py`)
  - `charging/` (`home_tariff.py`, `planner.py`, `notifications.py`, `session.py`)
  - `costs/` (`ledger.py`, `ice_comparison.py`)
  - `weather/` (`car_weather.py`)
  - `climate/` (`preconditioning.py`, `sessions.py`, `notifications.py`, `camping.py`)
  - `geo/` (`cpo.py`, `naming.py`)
  - `range_map/` (`calculator.py`)
  - `vehicle/` (`reader.py`)
  - `integrations/` (`abrp.py`, `evcc.py`)
  - `friends_sync/` (`sync.py`)
  - `migrations/` (`history_extract.py`, `trip_repair.py`, `runner.py`)
  - Top-level helpers: `scheduler.py`, `payloads.py`, `util.py`, `config_flow.py`, `options_flow.py`, `config_schemas.py`

---

## 4. Frontend Architecture Rules (`frontend/src/` -> `custom_components/ev_cockpit/frontend/`)
- All Lovelace card changes happen exclusively in modular ES files under `frontend/src/` (each <= 900 lines), bundled into the single HACS-compatible resource `custom_components/ev_cockpit/frontend/ev-hero-card.js` via `node frontend/build.mjs` (`npm run build` / `npm run check`):
  - `frontend/src/i18n/` - Translations (`de`, `en`, `fr`, `es`, `pt`, `index.js`).
  - `frontend/src/templates/` - Shadow-DOM styles (`styles_1..4.js`), HTML templates (`html_1..4.js`), and `build_dom.js`.
  - `frontend/src/bindings/` - DOM event listener wiring (`events_1..3.js`, `events_helpers.js`).
  - `frontend/src/helpers/` - Formatters, demo state, discovery helpers, Leaflet loader, tile layout helpers.
  - `frontend/src/card/` - Core lifecycle, config, actions, locale/unit helpers (use `EvHeroCardRef` from `constants.js` instead of direct class-scope identifiers to avoid cross-module `ReferenceError`).
  - `frontend/src/data/` - WebSocket client, local cache, normalization, period stats, abos, metadata, tags, road stats, recorder history helpers.
  - `frontend/src/charts/` - SVG charts, live/history charge curves, Leaflet route map.
  - `frontend/src/sheets/` - Individual detail sheets (`battery.js`, `charge_planner.js`, `charge_history.js`, `stats_efficiency.js`, `stats_render.js`, `trip_score.js`, `trip_list.js`, `trip_detail.js`, `range_map.js`, `community_share.js`, `community_friends.js`).
  - `frontend/src/components/` - Main Hero card tiles (`hero.js`).
  - `frontend/src/editor/` - Visual Lovelace editor (`editor_core.js`, `editor_render.js`).
  - `frontend/src/index.js` - `EvHeroCard` prototype mixin assembly & `customElements.define(...)` registration.
- Keep `custom_components/ev_cockpit/frontend/ev-admin-card.js` separate and under 1,000 lines (594 lines).
- Do **not** edit `custom_components/ev_cockpit/frontend/ev-hero-card.js` manually; CI (`.github/workflows/frontend.yaml`) enforces `npm run check` (`node frontend/build.mjs --check`).

---

## 5. Mandatory Testing Rules (`tests/`)
- **Mandatory `pytest` coverage:** Every newly added, extracted, or modified calculation or business rule **must** include small, isolated, deterministic `pytest` unit tests under `tests/`.
- **Zero Home Assistant runtime dependency:** `tests/conftest.py` adds `custom_components/ev_cockpit` to `sys.path` so tests import `logic.*` directly and run offline in under 2 seconds (`pytest -q`).
- **Characterization tests before refactoring:** Before moving legacy math out of `coordinator.py`, write tests capturing current edge-case behavior (`None` inputs, zero distance, missing wallbox meters, negative deltas, winter/summer extremes, empty/single-point histories).
- CI executes `.github/workflows/tests.yaml` automatically on pull requests and pushes.

---

## 6. Home Assistant, Privacy & UI Standards
- **Zero emojis:** Never put emojis in backend code, UI templates, translations, logs, or docs. Use `mdi:*` icons in the UI and plain text / standard punctuation everywhere else.
- **Hassfest compliance:** Any config or option key added to `config_flow.py` **must** have matching entries across **all 5** translation files (`custom_components/ev_cockpit/translations/{de,en,es,fr,pt}.json`), and `manifest.json` + `hacs.json` must remain valid JSON.
- **100% local-first privacy:** Core trip and charge recording must always work completely offline without external APIs. Optional lookups (Open-Meteo, Overpass, BNetzA, OSRM, ABRP, HERE, P2P Friends Sync) must gracefully degrade.
- **Backwards compatibility:** Never break `.storage/ev_cockpit_*` schemas, WebSocket API commands, Home Assistant entity IDs, or Lovelace card config keys. Bump the corresponding calculation or naming version in `const.py` when retroactive recalculation is needed.
- **Respect vehicle controls:** Never send wake or turn-off commands (e.g., climate, defrost, or seat heater shutoff) unless opt-in settings or active EV Cockpit timers explicitly authorize it and the target entity is currently active.

---

## 7. Repository Facts & Token Efficiency (Micro-Skills)
Inspired by lightweight repository-facts indexing, use these verified facts to avoid wasting context tokens on blind full-file reads:

- **Do NOT read the generated bundle end-to-end:** Never read the generated `custom_components/ev_cockpit/frontend/ev-hero-card.js` bundle; inspect and edit the focused ES modules under `frontend/src/` instead. Search first (`rg -n` / `Select-String`) before opening larger files.
- **Repository Map:**
  - Integration root: `custom_components/ev_cockpit/` (`coordinator.py` 977 Z., `config_flow.py` 310 Z., `options_flow.py` 447 Z., `config_schemas.py` 827 Z.)
  - Pure unit-tested math: `custom_components/ev_cockpit/logic/` (19 files, 0 HA imports)
  - Domain Mixin packages: `trips/`, `charging/`, `costs/`, `weather/`, `climate/`, `geo/`, `range_map/`, `vehicle/`, `integrations/`, `friends_sync/`, `migrations/`, plus `scheduler.py`, `payloads.py`, `util.py`
  - Modular frontend source & build: `frontend/src/` (58 files, all <= 863 Z.) & `frontend/build.mjs` (`package.json`, `.github/workflows/frontend.yaml`)
  - Unit tests & CI: `tests/` (`conftest.py`, 19 `test_*.py`), `pyproject.toml`, `.github/workflows/tests.yaml`
  - Constants & version/migration flags: `custom_components/ev_cockpit/const.py` (`FRONTEND_CACHE_BUST`, calc/naming version constants)
  - Translations: `custom_components/ev_cockpit/translations/{de,en,es,fr,pt}.json`
  - Refactoring roadmap: `REFACTORING_PLAN.md`
- **Standard Verification Checks:**
  - Backend logic & bytecode: `python -m compileall -q custom_components/ev_cockpit`, `ruff check custom_components/ev_cockpit --select F`, and `pytest -q`
  - Frontend build & parity: `npm run check` (`node frontend/build.mjs --check`) and `node --check <local-copy-of-ev-hero-card.js>` (Note: on Windows UNC network paths, copy `.js` to a local temp directory before running `node --check`).
  - Translations & manifests: Validate JSON syntax and verify matching `config_flow.py` / `config_schemas.py` keys across all 5 `translations/*.json` files.
  - Release notes in-card: On every version bump, add a new top entry in `frontend/src/i18n/whats_new.js` (`WHATS_NEW_RELEASES`) with 5 non-empty strings (`de/en/fr/es/pt`) and valid `mdi:*` icons.
  - Emoji guard: Verify no Unicode emoji codepoints are introduced in `.py`, `.js`, `.json`, or `.md` diffs.
