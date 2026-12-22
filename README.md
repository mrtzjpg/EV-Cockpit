<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/brand/logo-light.svg" />
  <img src="docs/brand/logo-light.svg" alt="EV Cockpit — Local EV Telemetry" width="380" />
</picture>

# EV Cockpit for Home Assistant

**Local, brand-agnostic EV telemetry, customizable design themes, compact vehicle status & lock controls, smart auto-pause charging, trip analytics, EV Wrapped, and anonymized diagnostics.**

[![Home Assistant Marketplace](https://img.shields.io/badge/HA%20Marketplace-HACS-41BDF5.svg?style=for-the-badge&logo=homeassistantcommunitystore&logoColor=white)](https://hacs.xyz/)
[![Marketplace Check](https://img.shields.io/github/actions/workflow/status/mrtzjpg/EV-Cockpit/hacs.yaml?style=for-the-badge&label=Marketplace%20Check&logo=github)](https://github.com/mrtzjpg/EV-Cockpit/actions/workflows/hacs.yaml)
[![GitHub Release](https://img.shields.io/github/v/release/mrtzjpg/EV-Cockpit?style=for-the-badge&color=34E887)](https://github.com/mrtzjpg/EV-Cockpit/releases)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.12+-41BDF5.svg?style=for-the-badge&logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge)](LICENSE)

<br />

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mrtzjpg&repository=EV-Cockpit&category=integration)

*No manual YAML · No custom template sensors · No paid cloud subscriptions · 100% local storage*

[Features](#feature-tour) · [Themes](docs/THEMING.md) · [EV Wrapped](#6-ev-wrapped-yearly--monthly-story-recap) · [Diagnostics](#7-in-card-admin-settings--anonymized-diagnostics) · [Compatibility](#brand-agnostic-capability-detection) · [Installation](#installation) · [Quick Start](#quick-start) · [Actions](#home-assistant-actions-services)

<br />

<img src="docs/showcase/showcase-overview-en.png" alt="EV Cockpit v0.15.3 Showcase — 4 Design Themes, Vehicle Status Pill, Charge Planner and EV Wrapped" width="100%" />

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

### 1. Customizable Bento Card, Built-in Design Themes & Vehicle Status

Style your cockpit your way — and check doors, windows, tires, and lock state at a single glance.

* **4 Built-in Design Themes + Theme Importer:** Switch instantly between **Default**, **Liquid Glass**, **Material Expressive**, and **Retro** directly in the card editor, or import community themes (`.json` / `.css`, `ev-cockpit-theme/v1`) and local `/local/` files — 100% sanitized and zero external CDNs. See the [Theming Guide](docs/THEMING.md).
* **Compact Vehicle Status & Lock Pill:** Combines a 90°-rotated top-down silhouette (`SUV`, `Sedan`, `Hatchback`, `2-door Coupé`) with the lock status right in the header — opening a full status pop-up with **Push-to-Lock**, **Slide-to-Unlock**, doors/windows/hood/trunk, tire pressure, 12V battery, DTC/warning counters, and an optional parked open-window **Rain Alert**.
* **7 Modular Tiles & Visual 4-Column Editor:** Reorder, toggle, and resize any tile (`1×1`, `2×1`, `2×2`, `4×1`, `4×2`) with live grid preview, Auto Light/Dark/System modes, custom parked & charging vehicle images, live map Location tile, gliding tab indicators, and pure MDI vector icons (zero emojis).
* **In-Card Update Highlights:** Subtle "What's New?" banner after updates (for all users), reopenable anytime via the version badge.

<div align="center">
  <img src="docs/showcase/readme/10-themes-gallery.png" alt="EV Cockpit 4 Built-in Design Themes: Default, Liquid Glass, Material Expressive and Retro" width="96%" />
</div>

<br />

<div align="center">
  <img src="docs/showcase/readme/11-vehicle-status-light.png" alt="EV Cockpit Light Mode Header Pill and Vehicle Status & Lock Pop-up" width="84%" />
</div>

<br />

<div align="center">
  <img src="docs/showcase/readme/08-desktop-bento.png" alt="EV Cockpit Responsive Wide Bento Dashboard on Desktop and Tablet" width="92%" />
</div>

---

### 2. Consumption Analytics, Road Classes & 1–100 Efficiency Score

Understand *why* your consumption changes from trip to trip — and what cruising speed gets you there fastest.

* **30-Day Consumption KPI & Road-Type Breakdown:** Tracks your rolling **Last 30 Days** average while splitting `7 Days`, `Monthly`, `Yearly`, and `All Time` into **Urban**, **Rural**, and **Motorway** metrics.
* **Physics-Based Efficiency Score (1–100):** Adjusts expected consumption for ambient temperature, wind speed & direction, rain/snow, elevation change, road mix, and winter tires.
* **Optimal Long-Distance Cruise Speed:** Combines your vehicle's learned DC charging curve with real speed-vs-consumption modeling to simulate 300 / 500 / 800 km routes and show both the **Fastest Cruise** and **Eco Pick**.
* **Winter Tire & Baseline Calibration:** Dedicated winter tire toggle (including retroactive date ranges and automatic penalty calibration) plus optional long-term odometer/consumption baseline alignment.

<div align="center">
  <img src="docs/showcase/readme/04-curves.png" alt="EV Cockpit Speed Curve, Optimal Cruise Speed and Live Charging Curve" width="46%" />
</div>

---

### 3. Trip Log, Hybrid Phone-GPS & 2-Tier Driving Sync

* **Automatic Trip Detection:** Tracks trips via ignition state or odometer fallback, enhanced by **Sub-Percent SoC** and **Sub-Odometer** estimation between coarse vehicle updates.
* **Hybrid Phone-GPS & Underground Garage Recovery:** Pair Home Assistant Companion App trackers (gated by car Bluetooth connection) for high-frequency GPS routes, automatic road-class detection, and **smartphone GPS fallback when parking underground** (including 10-day retroactive Recorder recovery).
* **2-Tier Driving Sync & Speed/Cold-Start Edge-Seeking:** Separates lightweight **Local/Cloud Sync** (interval polling) from targeted **Remote Sync** (only fired right before expected 1% SoC drops and on trip end) — accounting for live GPS speed and cold-start cabin heating (`< 14 °C`) to minimize API & 12V load.
* **Mergeable Multi-Stage Road Trips & Physics Breakdown:** Combine legs into road trips with charging stops, custom `#tags`, tolls/parking, and a **Passenger Cost Split** calculator, plus trip-level "What-If" savings.

<div align="center">
  <img src="docs/showcase/readme/05-trip-map.png" alt="EV Cockpit Trip Detail with Full-Width Consumption and Elevation Chart plus Route Map" width="46%" />
</div>

---

### 4. Minimal Smart Charge Planner, Live Curves, EVCC Solar & Cloud Limit Sync

* **Redesigned Minimal-Text Charge Planner:** Just set your departure time — EV Cockpit automatically decides whether **0, 1, or 2 smart pauses** are optimal (no manual strategy selector), shows live net-vs-gross ETA and persistent timers across restarts, and keeps compact icon-led options (`5.5 / 11 / 22 kW` tiers, Repeat, Instant Reserve, Move-car Alert, Preconditioning Sync, and localized Overnight Planner Log with reliable clipboard copy).
* **Smart Cloud Charge-Limit Sync:** Debounces external cloud charge-limit writes (`0–15 s`, default `5 s`), flushes immediately when closing the Charging sheet, polls live after the countdown, performs up to **3 automatic retries with backoff** on flaky cloud APIs, and sends a push notification on final failure — while keeping local Home Assistant and EVCC limits instant (`0 s`).
* **Live & Historical Charging Curves:** Real-time AC/DC curves with peak/average power, interruption markers, and **learned DC tapering ETA correction**.
* **Dynamic Home Tariffs, EVCC Solar & ICE / CO₂ Savings:** Time-weighted electricity costs (Tibber, Awattar, Nord Pool, EPEX Spot), native EVCC mode & target SoC control, recurring charging plans, and real petrol/diesel cost & CO₂ comparisons.

<div align="center">
  <img src="docs/showcase/readme/12-charge-planner-cloud.png" alt="EV Cockpit Active Charging Curve with Cloud Limit Sync and Redesigned Minimal Charge Planner" width="84%" />
</div>

---

### 5. Redesigned Climate Control, Camping Mode & Dual-Channel Live Notifications

* **Redesigned Climate Control:** Clear target temperature controls, presets, front/rear defrost, multi-stage seat heaters, remaining-time countdown, target **Until time**, and one-tap **`+15m` / `+30m`** duration extension — auto-stopping on ignition.
* **Auto-Restart Camping Mode:** Set max duration (`∞` to `12 h`), **Battery Guard** auto-stop SoC, and restart interval; EV Cockpit detects when the vehicle shuts off climate and restarts it automatically.
* **Dual-Channel Lock-Screen Live Updates:** Persistent Android/iOS Companion App notifications on separate channels for **Charging** (`ev_cockpit_live_charge`) and **Climate/Camping** (`ev_cockpit_live_climate`), plus instant **AC load-sharing drop** and **DC coldgate / throttling** alerts.

<div align="center">
  <img src="docs/showcase/readme/13-climate-camp.png" alt="EV Cockpit Redesigned Climate Control and Auto-Restart Camping Mode" width="84%" />
</div>

<br />

<div align="center">
  <img src="docs/showcase/readme/07-live-updates.png" alt="EV Cockpit Dual-Channel Lock-Screen Live Updates for Charging and Camping Mode" width="46%" />
</div>

---

### 6. EV Wrapped (Yearly & Monthly Story Recap)

Relive your EV year — or check in on last month — in an animated, Spotify/Instagram-inspired Story Deck rendered **100% locally** inside Home Assistant.

* **Responsive Story Deck:** Edge-to-edge fullscreen on mobile (swipe or tap left/right), centered Story frame on desktop, and adaptive landscape layout on wall tablets — with vibrant per-slide palettes and interactive **Yearly Mini-Quizzes** (`distance`, `top_month`, `peak_kw`).
* **Explorer, Long-Distance & Vacation Detection:** Tracks visited **cities, regions/states, and countries**, **long-distance drives (`≥ 100 km` / `≥ 60 mi`)**, **farthest point from home**, and automatic **overnight vacation detection (`≥ 1 night`)**.
* **Compact 3-Slide Monthly Recap & Benchmarks:** Prior-Month comparison, Year-to-Date (YTD) balance, exact Efficiency Score parity, official national mileage benchmarks (`DE`/KBA, `AT`, `CH`, `FR`, `ES`, `PT`, `GB`/UK DfT, `US`/FHWA, `EU`/Eurostat), Earth laps, and Mount Everest elevation.
* **Local Branded PNG Poster & Automatic Delivery:** Export `9:16` Story or `4:5` Post PNGs with privacy toggle and EV Cockpit branding, plus dismissible hero banners and optional push alerts (`Dec 15` Preview, `Jan 1` Final, and 1st of each month).

<div align="center">
  <img src="docs/showcase/readme/14-ev-wrapped.png" alt="EV Cockpit EV Wrapped Animated Yearly Story Recap with Mini-Quiz and Records" width="84%" />
</div>

---

### 7. In-Card Admin Settings & Anonymized Diagnostics

* **In-Card Admin Settings Menu (Gear Icon):** Visible to Home Assistant admins only — with instant **live search** across **6 clean icon-grouped categories** (*Vehicle & Battery*, *Climate & Preheating*, *Notifications & Alerts*, *Charging, Costs & CO₂*, *Maps & Efficiency*, *ABRP & Community*), unified **Driving Polling Mode**, vehicle profile auto-fill, and one-tap **Re-detect Vehicle Sensors**. *(Home Assistant entity pickers remain cleanly under **Settings → Devices & Services → EV Cockpit → Configure**.)*
* **One-Click Anonymized Diagnostics Export:** Download (`ev-cockpit-diagnostics-YYYY-MM-DD.json`) or copy a full troubleshooting snapshot directly from the Settings sheet — or via Home Assistant's native **Settings → Devices & Services → EV Cockpit → ⋮ → Download diagnostics**. Strictly removes GPS coordinates, addresses, routes, custom zone names, VINs (`<VIN>`), vehicle/phone names, device IDs, emails, URLs, IPs, and API keys while keeping entity mappings, capabilities, live sync/planner state, recent trips/charges metrics, and bounded backend logs.

<div align="center">
  <img src="docs/showcase/readme/15-settings-diagnostics.png" alt="EV Cockpit In-Card Admin Settings and Anonymized Diagnostics Export" width="84%" />
</div>

---

### 8. Battery Health, Interactive Range Map & Zero-Server Community

* **Interactive Range Map:** Visualizes **Round-Trip** and **One-Way** reachable areas with selectable arrival reserves (`0%`, `10%`, `20%`) powered by free OSRM + elevation/speed modeling or optional **HERE EV Isolines**.
* **Battery Cycles, Parked Drain & V2L / V2X:** Continuous full-cycle counter, separated **Standby Drain** vs. **Climate Preconditioning** energy, and automatic V2L/V2X discharge tracking.
* **Zero-Server Community:** Export `4:5` or `1:1` **Frontend Share-Cards** (PNG/SVG with 500 m start/end privacy blur), submit anonymized 20 °C & DC curve profiles to the **Open EV Catalog**, and compare monthly efficiency with friends via **P2P Webhook / MQTT / JSON** — no central server required.

<div align="center">
  <img src="docs/showcase/readme/09-desktop-community.png" alt="EV Cockpit Zero-Server Community: Share-Cards, Open EV Catalog Export and P2P Friends Sync" width="92%" />
</div>

---

## Brand-Agnostic Capability Detection

EV Cockpit works out of the box with **any Home Assistant integration** that exposes standard EV sensors. Only entities your car actually supports are enabled:

| Vehicle Capability | Required Entity / Sensor | Enabled in EV Cockpit |
| :--- | :--- | :--- |
| **Battery & Range** | Battery SoC `%` (+ optional Range) | Sub-percent SoC, Range Map, Battery Cycles, Standby Drain |
| **Trips & Consumption** | Odometer (+ optional Ignition & GPS) | Trip Log, Hybrid Phone-GPS, Road Classes, 1–100 Score, Elevation & Map |
| **Charging Analytics** | Charging / Plug sensor (+ optional kW & Limit) | Minimal Auto-Pause Planner, Curves, Cloud Limit Sync, Cost & ICE/CO₂ |
| **Vehicle Status & Lock** | Auto-discovered doors, windows, tires, 12V, DTCs, lock | Compact Status & Lock Pill, Push-to-Lock / Slide-to-Unlock, Rain Alert |
| **Climate & Camping** | Climate / Switch (+ optional Temp, Defrost, Seats) | Duration Extension, Departure Timer, Frost Check, Auto-Restart Camp |
| **Design Themes** | None (built-in) | 4 Built-in Themes, JSON/CSS Theme Importer, HA Theme Inheritance |
| **EVCC / Dynamic Tariffs** | Optional EVCC entities / HA price sensor | Solar Share Tracking, EVCC Mode Control, Time-Weighted Costs |
| **Live Notifications** | Home Assistant Companion App (`notify.mobile_app_*`) | Separate Live Updates for Charging and Climate/Camping + Power Alerts |
| **EV Wrapped & Diagnostics** | Local trip & charge history (no extra sensors) | Animated Story Recap, Mini-Quizzes, PNG Poster & Anonymized Diagnostics |

### Tested Integrations & Help Wanted

| Vehicle Integration | Status | Help Improve |
| :--- | :--- | :--- |
| **FordPass** | Verified (daily driver) | [Submit Vehicle Profile JSON](https://github.com/mrtzjpg/EV-Cockpit/issues/new?template=vehicle_profile.yml) |
| **VW / Skoda / Cupra, Hyundai / Kia, BMW, Mercedes, Renault, Stellantis, Tesla, Volvo / Polestar, OVMS** | Testers welcome | [Report Auto-Discovery / Attach Diagnostics JSON](https://github.com/mrtzjpg/EV-Cockpit/issues/new?template=discovery_support.yml) |

> Using EV Cockpit with another car brand? Export an anonymized Diagnostics JSON straight from the card's Settings sheet and attach it to a GitHub issue so we can improve auto-discovery for your integration!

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
3. Open any dashboard → **Edit Dashboard → Add Card → EV Hero Card**, select your EV Cockpit vehicle, and optionally pick a **Design Theme** or **Vehicle Body Style**.
4. Fine-tune everything directly in the **In-Card Admin Settings Menu** (gear icon on the EV Hero Card — admin-only, live search across **6 icon categories**) or under **Settings → Devices & Services → EV Cockpit → Configure** (entity pickers):
   * **Vehicle & Battery** (capacity, losses, dynamic charge/driving polling, cloud limit debounce)
   * **Climate & Preheating** (lead time, evening frost check, low-battery climate guard)
   * **Notifications & Alerts** (live updates, AC/DC power alerts, unlocked & rain alerts, Wrapped alerts)
   * **Charging, Costs & CO₂** (home tariff surcharge, smart charging, ICE & CO₂ comparison)
   * **Maps & Efficiency** (vehicle profile, winter tires, CARTO / HERE keys, OSRM & sub-odometer)
   * **ABRP & Community** (ABRP live streaming, P2P Friends sync & **Re-detect Vehicle Sensors**)

---

## Optional Free API Keys & Integrations

EV Cockpit works out of the box with **zero API keys**. Optional free keys unlock enhanced map tiles, EV isolines, or live ABRP streaming:

| Service | Benefit | Free Tier / Where to Get | Where to Configure |
| :--- | :--- | :--- | :--- |
| **CARTO Basemaps** | Crisp Light & Dark vector-styled map tiles | [carto.com](https://carto.com/) (free tier) | Card Settings → Maps & Efficiency |
| **HERE Platform** | Traffic- & elevation-aware EV range isolines | [platform.here.com](https://platform.here.com/) (built-in monthly cap) | Card Settings → Maps & Efficiency |
| **ABRP (Generic)** | Live telemetry streaming to A Better Routeplanner | ABRP → Settings → Live Data → Generic | Card Settings → ABRP & Community |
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

* All trip logs, charging curves, subscriptions, themes, and analytics are stored **locally** in Home Assistant's `.storage` folder.
* The **Anonymized Diagnostics Export** strips all locations, GPS coordinates, addresses, routes, custom zone names, VINs, vehicle/phone names, device IDs, emails, URLs, IPs, and API keys before saving or copying.
* External lookups (OSRM routing/map-matching, Open-Meteo weather, Nominatim reverse geocoding, optional CARTO / HERE / ABRP) are only used for their specific feature and can be toggled in the integration options.
* No analytics, no tracking, no third-party cloud accounts required.

---

## Development & Credits

**EV Cockpit** was designed, written, and iteratively refined in collaboration with **Google Gemini**.

---

## License & Feedback

Licensed under the [MIT License](LICENSE).

- Found a bug, missing sensor for your car brand, or want to submit a vehicle profile? Open a structured form in the [Issue Tracker](https://github.com/mrtzjpg/EV-Cockpit/issues/new/choose) and attach an **anonymized Diagnostics JSON** from the card's Settings sheet if helpful.
- Have a question, want to share a custom theme or dashboard setup, or discuss new ideas? Join [GitHub Discussions](https://github.com/mrtzjpg/EV-Cockpit/discussions).
- Interested in helping out? Read [CONTRIBUTING.md](CONTRIBUTING.md).
