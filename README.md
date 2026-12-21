<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/brand/logo-light.svg" />
  <img src="docs/brand/logo-light.svg" alt="EV Cockpit — Local EV Telemetry" width="380" />
</picture>

# EV Cockpit for Home Assistant

**Local, brand-agnostic EV telemetry, trip logging, charging analytics, physics-based efficiency scoring, dual-channel live notifications, and a customizable Bento dashboard card.**

[![Home Assistant Marketplace](https://img.shields.io/badge/HA%20Marketplace-HACS-41BDF5.svg?style=for-the-badge&logo=homeassistantcommunitystore&logoColor=white)](https://hacs.xyz/)
[![Marketplace Check](https://img.shields.io/github/actions/workflow/status/mrtzjpg/EV-Cockpit/hacs.yaml?style=for-the-badge&label=Marketplace%20Check&logo=github)](https://github.com/mrtzjpg/EV-Cockpit/actions/workflows/hacs.yaml)
[![GitHub Release](https://img.shields.io/github/v/release/mrtzjpg/EV-Cockpit?style=for-the-badge&color=34E887)](https://github.com/mrtzjpg/EV-Cockpit/releases)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.12+-41BDF5.svg?style=for-the-badge&logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge)](LICENSE)

<br />

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mrtzjpg&repository=EV-Cockpit&category=integration)

*No manual YAML · No custom template sensors · No paid cloud subscriptions · 100% local storage*

[Features](#feature-tour) · [Community](#7-zero-server-community) · [EV Wrapped](#8-ev-wrapped-yearly--monthly-story-recap) · [Compatibility](#brand-agnostic-capability-detection) · [Installation](#installation) · [Quick Start](#quick-start) · [Optional APIs](#optional-free-api-keys--integrations) · [Actions](#home-assistant-actions-services)

<br />

<img src="docs/showcase/showcase-overview-en.png" alt="EV Cockpit 7-Slide Brand-Agnostic App Showcase" width="100%" />

</div>

---

## Why EV Cockpit?

**EV Cockpit** connects to **any existing vehicle integration** in Home Assistant (FordPass, VW / Skoda / Cupra, Hyundai / Kia, BMW, Mercedes, Renault, Stellantis, Tesla, OVMS, etc.), automatically discovers your vehicle's entities, and pairs a rich local analytics backend with the bundled **EV Hero Card**.

* **Brand-Agnostic Auto-Discovery:** Works with virtually any EV integration. Features your vehicle does not expose sensors for are cleanly disabled, greyed out in the visual card editor, and hidden on the dashboard.
* **100% Local Long-Term Storage:** Trips, charging curves, subscriptions, climate/standby stats, and settings live locally inside Home Assistant's `.storage` directory — completely unaffected by Home Assistant's 10-day Recorder purge.
* **Multilingual & Unit-Aware:** Automatically adapts to Home Assistant's language (**English, German, French, Spanish, Portuguese**), distance & consumption units (`km`/`mi`, `kWh/100 km`, `Wh/km`, `mi/kWh`, `Wh/mi`), temperature (`°C`/`°F`), and local currency.
* **Zero External Runtime Dependencies:** Pure Python Home Assistant integration (`requirements: []`) and a self-contained ES2022 Web Component auto-registered at `/ev_cockpit/ev-hero-card.js` with Leaflet and the Kodchasan font bundled locally under `/ev_cockpit/vendor/` (no external CDN script or font loads).

---

## Feature Tour

### 1. Consumption Analytics, Road Classes & 1–100 Efficiency Score

Understand *why* your consumption changes from trip to trip — and what cruising speed gets you there fastest.

* **30-Day Consumption KPI & Road-Type Breakdown:** The main **Consumption** tile tracks your rolling **Last 30 Days** average (falling back to current month / all-time), while the Analytics sheet splits `7 Days`, `Monthly`, `Yearly`, and `All Time` into **Urban**, **Rural**, and **Motorway** metrics.
* **Physics-Based Efficiency Score (1–100):** Adjusts expected consumption for ambient temperature, wind speed & direction, rain/snow, elevation change, road mix, and winter tires.
* **Optimal Long-Distance Cruise Speed:** Combines your vehicle's learned DC charging curve with real speed-vs-consumption modeling to simulate 300 / 500 / 800 km routes and show both the **Fastest Cruise** and **Eco Pick**.
* **Winter Tire & Baseline Calibration:** Dedicated winter tire toggle (including retroactive date ranges and automatic penalty calibration) plus optional long-term odometer/consumption baseline alignment.

<div align="center">
  <img src="docs/showcase/readme/02-cockpit-light.png" alt="EV Cockpit Light Mode and 30-Day Consumption" width="42%" />
  &nbsp;&nbsp;
  <img src="docs/showcase/readme/04-curves.png" alt="EV Cockpit Speed Curve, Optimal Cruise Speed and Live Charging Curve" width="42%" />
</div>

---

### 2. Trip Log, Hybrid Phone-GPS & Multi-Leg Road Trips

* **Automatic Trip Detection:** Tracks trips via ignition state or odometer fallback, enhanced by **Sub-Percent SoC** and **Sub-Odometer** estimation between coarse vehicle updates.
* **Hybrid Phone-GPS & OSRM Map-Matching:** Optionally pair Home Assistant Companion App trackers (gated by car Bluetooth connection) for high-frequency GPS routes, synced map/elevation scrubbing, and automatic road-class detection.
* **2-Tier Driving Sync & Speed/Cold-Start Edge-Seeking:** Automatically separates lightweight **Local/Cloud Sync** (interval polling) from targeted **Remote Sync** (only fired right before expected 1% SoC drops and on trip end) — dynamically accounting for live GPS speed and cold-start cabin heating (`< 14 °C`) to minimize API & 12V load.
* **Physics Breakdown & "What-If" Savings:** Tap any trip's efficiency score to inspect exact weather/tire factors and concrete savings (e.g. capping motorway speed at 120 km/h).
* **Mergeable Multi-Stage Road Trips:** Combine individual legs into long-distance road trips with charging stops, breaks, custom `#tags`, extra costs (tolls/parking), and a **Passenger Cost Split** calculator.

<div align="center">
  <img src="docs/showcase/readme/05-trip-map.png" alt="EV Cockpit Trip Detail with Full-Width Consumption and Elevation Chart plus Route Map" width="44%" />
</div>

---

### 3. Live Charging Curves, Dynamic Tariffs, EVCC Solar & ICE / CO₂ Savings

* **Live & Historical Charging Curves:** Records real-time AC/DC curves with peak/average power, interruption markers, and **learned DC tapering ETA correction** that beats naive linear estimates.
* **Dynamic Home Tariffs & Smart Charging:** Connect any Home Assistant electricity price sensor (Tibber, Awattar, Nord Pool, EPEX Spot, etc. — including negative prices & surcharges) for time-weighted home charging costs and cheapest-window planning.
* **Native EVCC Solar Integration:** Switch EVCC modes (`Off`, `PV`, `Min+PV`, `Smart`, `Fast`), adjust target SoC, and track live solar share per charging session.
* **Smart Cloud Charge-Limit Sync:** Automatically debounces external cloud charge-limit writes (`0–15 s`, default `5 s`) with immediate flush on sheet close and 30 s confirmation, while keeping local Home Assistant and EVCC limits instant (`0 s`).
* **Charging Plans & ICE / CO₂ Comparison:** Track recurring charging subscriptions and one-month passes alongside real monetary and CO₂ savings compared to a petrol or diesel baseline.

<div align="center">
  <img src="docs/showcase/readme/03-live-charging.png" alt="EV Cockpit Live DC Fast Charging Status and Tapering ETA" width="44%" />
</div>

---

### 4. Dual-Channel Live Notifications, Climate Control & Camping Mode

* **Live Charging Notification (`ev_cockpit_live_charge`):** Persistent Android/iOS Companion App Live Update with SoC progress bar, dynamic target marker (`80%` → `100%`), live kW, added kWh, and countdown ETA.
* **Independent Climate & Camping Mode Notification (`ev_cockpit_live_climate`):** Runs on a **separate notification channel** so charging and climate/camping updates stay visible simultaneously — with target/cabin temperature, Camping Mode Battery Guard marker, restart interval, one-tap **Stop** button, and automatic Battery Guard stop alerts.
* **Power Drop & Throttle Alerts:** Instant alerts for sustained **AC load-sharing drops** and **DC coldgate / charger throttling**.
* **Cabin Climate, Frost Check & Camping Mode:** Control preconditioning, target temperature, front/rear defrost, and multi-stage seat heaters; schedule departure timers with an optional evening frost-check (**Yes/No** prompt); or run **Camping Mode** with automatic periodic climate restarts and a configurable **Battery Guard** cutoff.

<div align="center">
  <img src="docs/showcase/readme/07-live-updates.png" alt="EV Cockpit Dual-Channel Lock-Screen Live Updates for Charging and Camping Mode" width="44%" />
</div>

---

### 5. Customizable Bento Card, Visual Editor, Themes & In-Card Admin Settings

* **7 Modular Tiles:** Vehicle & Status, Battery & Range, Consumption, Trip Log, Climate, Charging, and Location.
* **Interactive 4-Column Visual Editor:** Reorder, toggle, and resize any tile (`1×1`, `2×1`, `2×2`, `4×1`, `4×2`) with live grid preview — zero YAML editing required.
* **Responsive Layouts:** Seamlessly adapts between vertical mobile dashboards and wide horizontal desktop/tablet views (`Auto`, `Vertical`, or `Wide`).
* **Polished Concentric Design & Themes:** Concentric rounded surfaces, optical typography, Auto Light/Dark/System modes, customizable **Design Themes & JSON Theme Importer**, custom parked & charging vehicle images, smooth animations with gliding tab indicators (`enable_animations`, respects `prefers-reduced-motion`), and pure color-matched MDI vector icons (zero emojis).
* **Compact Vehicle Status & Lock Pill:** Combines a 90°-rotated top-down silhouette (`SUV`, `Sedan`, `Hatchback`, `2-door Coupé`) with the lock status in the header — opening a full status pop-up with **Push-to-Lock**, **Slide-to-Unlock**, doors/windows/hood/trunk, tire pressure, 12V battery, DTC/warning counters, and an optional parked open-window **Rain Alert**.
* **In-Card Update Highlights:** Subtle "What's New?" banner after updates (for all users), reopenable anytime via the version stamp in the bottom-right corner.
* **In-Card Admin Settings Menu (Gear Icon):** Configure EV Cockpit directly inside the **EV Hero Card** (visible to Home Assistant admins only) — featuring instant **live search** across all options, **8 clear icon-grouped categories** (Vehicle & Polling, Driving & GPS, Climate & Frost Check, Charging & Tariffs, Notifications, Efficiency & Tires, Maps & APIs, Community & Friends), a unified **Driving Polling Mode** selector (`Off`, `Basic Interval`, `Dynamic Edge-Seeking`) with contextual sub-options, vehicle profile auto-fill, and one-tap **Re-detect Vehicle Sensors**. *(Home Assistant entity pickers remain cleanly under **Settings → Devices & Services → EV Cockpit → Configure**.)*

<div align="center">
  <img src="docs/showcase/readme/08-desktop-bento.png" alt="EV Cockpit Responsive Wide Bento Dashboard on Desktop and Tablet" width="92%" />
</div>

---

### 6. Battery Health, Interactive Range Map & V2L / V2X

* **Interactive Range Map:** Visualizes **Round-Trip** and **One-Way** reachable areas with selectable arrival reserves (`0%`, `10%`, `20%`) powered by free OSRM + elevation/speed modeling or optional **HERE EV Isolines** (with automatic monthly request cap).
* **Battery Cycles & Parked Drain:** Continuous full-cycle counter plus separated **Standby Drain** vs. **Climate Preconditioning** energy tracking.
* **V2L / V2X Discharge Tracking:** Automatically logs external discharging sessions when supported by your vehicle.

---

### 7. Zero-Server Community

Share milestones, crowd-source real-world vehicle profiles, and compare monthly efficiency with friends — **without any central server or cloud account**.

* **Frontend Share-Cards (PNG & SVG):** Export clean `4:5` or `1:1` graphics from any trip or reporting period in dark or light style with an optional **500 m start/end privacy blur** so home and work locations never appear on the route.
* **Crowd-Sourced Open EV Catalog (`ev_catalog.py`):** Export an anonymized JSON profile combining your learned 20 °C Urban / Rural / Motorway reference values and 10–80% DC fast-charging curve (zero GPS, zero timestamps, zero VINs, zero prices) and submit it in two clicks via GitHub Issue or PR.
* **Peer-to-Peer Friends Comparison:** Exchange lightweight monthly statistics (nickname, vehicle model, monthly efficiency score, consumption, and km/day trend — zero GPS and zero trip log) directly between Home Assistant instances via shared **Webhook** (`POST`), **MQTT** topic, or JSON paste.

<div align="center">
  <img src="docs/showcase/readme/09-desktop-community.png" alt="EV Cockpit Zero-Server Community: Share-Cards, Open EV Catalog Export and P2P Friends Sync" width="92%" />
</div>

---

### 8. EV Wrapped (Yearly & Monthly Story Recap)

Relive your EV year — or check in on last month — in an animated, Spotify/Instagram-inspired Story Deck rendered **100% locally** inside Home Assistant.

* **Responsive Story Deck:** Edge-to-edge fullscreen on mobile (swipe or tap left/right), centered Story frame on desktop, and adaptive landscape layout with side-by-side poster controls on wall tablets — styled with 10 vibrant per-slide palettes and interactive **Yearly Mini-Quizzes** (`distance`, `top_month`, `top_cpo` / `peak_kw`).
* **Explorer, Long-Distance & Vacation Detection:** Tracks visited **cities, regions/states, and countries** (retroactively enriched from GPS tracks while preserving manual names), **long-distance drives (`≥ 100 km` / `≥ 60 mi`)**, **farthest point from home**, automatic **overnight vacation & getaway detection (`≥ 1 night`)**, and the **Roadtrip Explorer** personality.
* **Compact 3-Slide Monthly Recap:** Fast overview with **Prior-Month Comparison** (`km`, consumption, Score deltas), **Year-to-Date (YTD)** balance strictly up to the selected month, and a concise Explorer highlight.
* **Exact Efficiency Score Parity & Benchmarks:** Reuses the same period efficiency engine as Statistics & Costs (Discharge-Block Aggregation + weather/tire-adjusted expected consumption), paired with official national mileage & household benchmarks (`DE`/KBA, `AT`, `CH`, `FR`, `ES`, `PT`, `GB`/UK DfT, `US`/FHWA, `EU`/Eurostat), Earth laps, Mount Everest elevation, and CO₂ tree equivalents.
* **100% Local Branded PNG Share Poster:** Export high-resolution `9:16` Story or `4:5` Post PNGs with 5 colorway swatches, a privacy toggle (hiding places & costs), EV Cockpit branding, and full 5-language (`DE`/`EN`/`FR`/`ES`/`PT`) + metric/imperial unit support.
* **Automatic Banner & Push Delivery:** Surfaces a dismissible hero banner and optional one-time push notifications (`wrapped_notify`) for the **Dec 15 Yearly Preview**, **Jan 1 Final Review**, and **1st-of-month Monthly Recap** — tapping opens the Wrapped Story Deck directly.

---

## Brand-Agnostic Capability Detection

EV Cockpit works out of the box with **any Home Assistant integration** that exposes standard EV sensors. Only entities your car actually supports are enabled:

| Vehicle Capability | Required Entity / Sensor | Enabled in EV Cockpit |
| :--- | :--- | :--- |
| **Battery & Range** | Battery SoC `%` (+ optional Range) | Sub-percent SoC, Range Map, Battery Cycles, Standby Drain |
| **Trips & Consumption** | Odometer (+ optional Ignition & GPS) | Trip Log, Road Classes, 1–100 Efficiency Score, Elevation & Route Map |
| **Charging Analytics** | Charging / Plug sensor (+ optional kW & Limit) | Live & Historical Charging Curves, Tapering ETA, Cost & ICE/CO₂ Stats |
| **Climate & Camping** | Climate / Switch (+ optional Temp, Defrost, Seats) | Cabin Controls, Departure Timer, Frost Check, Camping Mode & Battery Guard |
| **EVCC / Dynamic Tariffs** | Optional EVCC entities / HA price sensor | Solar Share Tracking, EVCC Mode Control, Time-Weighted Costs & Smart Charge |
| **Live Notifications** | Home Assistant Companion App (`notify.mobile_app_*`) | Separate Live Updates for Charging and Climate/Camping + Power Alerts |
| **Zero-Server Community Sync** | Local HA Webhook (`POST`) or MQTT integration | P2P Friends Leaderboard, Frontend PNG/SVG Share-Cards & Catalog JSON Export |
| **EV Wrapped (Story Recap)** | Local trip & charge history (no extra sensors) | Animated Yearly/Monthly Story Deck, Mini-Quizzes, Benchmarks & Local PNG Poster |

### Tested Integrations & Help Wanted

EV Cockpit is actively looking for testers running different vehicle integrations so auto-discovery and real-world DC charging curves keep getting better:

| Vehicle Integration | Status | Help Improve |
| :--- | :--- | :--- |
| **FordPass** | Verified (daily driver) | [Submit Vehicle Profile JSON](https://github.com/mrtzjpg/EV-Cockpit/issues/new?template=vehicle_profile.yml) |
| **VW / Skoda / Cupra, Hyundai / Kia, BMW, Mercedes, Renault, Stellantis, Tesla, Volvo / Polestar, OVMS** | Testers welcome | [Report Auto-Discovery / Missing Sensors](https://github.com/mrtzjpg/EV-Cockpit/issues/new?template=discovery_support.yml) |

> Using EV Cockpit with another car brand? Let us know which sensors worked automatically and export your anonymized 20 °C & DC charging curve profile straight from the card!

---

## Installation

### Method 1: Home Assistant Marketplace (HACS) (Recommended)

1. Open **Home Assistant Marketplace (HACS)** in Home Assistant.
2. Search for **EV Cockpit**, click **Download**, and **restart Home Assistant**.

Or open the repository directly with one click:

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mrtzjpg&repository=EV-Cockpit&category=integration)

<details>
<summary>Alternative: Add manually via Custom Repository URL</summary>

1. Open **Home Assistant Marketplace (HACS)** → `⋮` (top right) → **Custom repositories**.
2. Enter `https://github.com/mrtzjpg/EV-Cockpit` and select Category **Integration**.
3. Search for **EV Cockpit**, click **Download**, and **restart Home Assistant**.

</details>

### Method 2: Manual Installation

1. Download the latest release from [GitHub Releases](https://github.com/mrtzjpg/EV-Cockpit/releases).
2. Copy `custom_components/ev_cockpit` into your Home Assistant `/config/custom_components/ev_cockpit` directory.
3. **Restart Home Assistant**.

> **Note:** `ev-hero-card.js` is bundled with the integration and automatically registered at `/ev_cockpit/ev-hero-card.js` — no manual Lovelace resource entry is required.

---

## Quick Start

1. Go to **Settings → Devices & Services → Add Integration → EV Cockpit**.
2. Pick your vehicle device, confirm its net battery capacity and fallback electricity price, and review the auto-detected sensors.
3. Open any dashboard → **Edit Dashboard → Add Card → EV Hero Card** and select your EV Cockpit vehicle.
4. Fine-tune everything directly in the **In-Card Admin Settings Menu** (gear icon on the EV Hero Card — admin-only, with instant search and 8 icon categories) or under **Settings → Devices & Services → EV Cockpit → Configure** (entity pickers). *(After upgrading to `v0.15.1`, tap **Re-detect Vehicle Sensors** once if your car exposes both Local Sync and Remote Sync buttons.)*
   * **Map Keys & Hybrid Phone-GPS** (Bluetooth-gated Companion App tracking, OSRM / CARTO / HERE)
   * **Home Electricity Tariff & EVCC Solar**
   * **ICE Fuel & CO₂ Comparison**
   * **ABRP Telemetry & Evening Frost Check**
   * **Live Notifications & AC/DC Power Alerts**
   * **Vehicle Efficiency Profile & Winter Tires**
   * **Community & Friends (Zero-Server Sync)** (Nickname, P2P Webhook/MQTT endpoints, and publish cadence)

---

## Optional Free API Keys & Integrations

EV Cockpit works out of the box with **zero API keys**. Optional free keys unlock enhanced map tiles, EV isolines, or live ABRP streaming:

| Service | Benefit | Free Tier / Where to Get | Where to Configure |
| :--- | :--- | :--- | :--- |
| **CARTO Basemaps** | Crisp Light & Dark vector-styled map tiles | [carto.com](https://carto.com/) (free tier) | Configure → Map Keys & Hybrid GPS |
| **HERE Platform** | Traffic- & elevation-aware EV range isolines | [platform.here.com](https://platform.here.com/) (built-in monthly cap) | Configure → Map Keys & Hybrid GPS |
| **ABRP (Generic)** | Live telemetry streaming to A Better Routeplanner | ABRP → Settings → Live Data → Generic | Configure → ABRP & Weather Check |
| **EVCC** | Solar share tracking & charging mode control | Existing EVCC integration in Home Assistant | Configure → Home Tariff & EVCC |

---

## Home Assistant Actions (Services)

<details>
<summary><strong>Click to expand available <code>ev_cockpit.*</code> actions</strong></summary>

<br />

Run any action under **Developer Tools → Actions**:

| Action | Description |
| :--- | :--- |
| `ev_cockpit.import_json` | One-time import of existing trip or charging JSON files (e.g. `www/ev_trips.json`, `www/ev_charges.json`) into EV Cockpit's local storage. |
| `ev_cockpit.recalculate_history` | Retroactively migrates stored trips & charges (Sub-SoC, consumption, profiles) and backfills missing trips from HA Recorder history (`days`, `force`). |
| `ev_cockpit.refresh_trip_names` | Re-determines trip start/end names from GPS coordinates (`Start City → End City` or street addresses within the same city). |
| `ev_cockpit.set_winter_tires_retroactive` | Retroactively tags trips in a date range (`since_date`, optional `until_date`) as winter/summer tires and recalculates all efficiency scores. |
| `ev_cockpit.backfill_trip_weather` | Retroactively fetches historical hourly temperature, wind, and precipitation via Open-Meteo for stored trips and updates efficiency scores. |

Example (importing existing JSON data):

```yaml
action: ev_cockpit.import_json
data:
  trips_path: www/ev_trips.json
  charges_path: www/ev_charges.json
```

</details>

---

## Privacy & Local-First Design

* All trip logs, charging curves, subscriptions, and analytics are stored **locally** in Home Assistant's `.storage` folder.
* External lookups (OSRM routing/map-matching, Open-Meteo weather, Nominatim reverse geocoding, optional CARTO / HERE / ABRP) are only used for their specific feature and can be toggled in the integration options.
* No analytics, no tracking, no third-party cloud accounts required.

---

## Development & Credits

**EV Cockpit** was designed, written, and iteratively refined in collaboration with **Google Gemini**.

---

## License & Feedback

Licensed under the [MIT License](LICENSE).

- Found a bug, missing sensor for your car brand, or want to submit a vehicle profile? Open a structured form in the [Issue Tracker](https://github.com/mrtzjpg/EV-Cockpit/issues/new/choose).
- Have a question, want to share your dashboard setup, or discuss new ideas? Join [GitHub Discussions](https://github.com/mrtzjpg/EV-Cockpit/discussions).
- Interested in helping out? Read [CONTRIBUTING.md](CONTRIBUTING.md).
