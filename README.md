# EV Cockpit (Home Assistant Integration + EV Hero Card)

A local, brand-agnostic **Home Assistant custom integration** paired with a customizable **EV Hero Card** — featuring trip logging, route maps, live & historical charging curves, cost & subscription tracking, climate/seat controls, and Camping Mode. No manual YAML, no custom helpers, and no cloud subscriptions required.

## Highlights

* **Guided 3-Step Quick Setup & Categorized Options Menu (v0.8.6):** Pick your vehicle, review auto-detected sensors, and optionally step through modules (Map API keys, Home Tariff/EVCC, ICE/CO₂, ABRP/Weather) with built-in instructions on where to get free API keys and tokens. Re-scan vehicle sensors anytime with one click directly from the card editor or Options menu.
* **Automatic Capability Detection:** Features your car doesn't provide sensors for are automatically disabled, greyed out in the visual card editor, and hidden on the dashboard card.
* **Multilingual & Unit-Aware (v0.4.1):**
  * Automatically follows Home Assistant's language (**English, German, French, Spanish**).
  * Automatically adapts to your HA unit system & currency (**km / mi**, **kWh/100 km / Wh/km / mi/kWh / Wh/mi**, **°C / °F**, and local currencies like **€, $, £, CHF, kr**).
* **Customizable Bento Card:** Reorder, resize (`1×1`, `2×1`, `2×2`, `4×1`, `4×2`), or hide tiles in the visual editor. Supports Light/Dark Mode and custom vehicle images (idle & charging).
* **Trip Log & Route Maps:** Automatic trip detection (via ignition state or odometer fallback), per-trip consumption curve, and interactive road-routed maps (Leaflet + OSRM).
* **Charging Curves & Costs:** Live charging curve with optional **DC tapering ETA correction**, calendar & list views, manual cost overrides, and recurring/one-time charging subscription tracking.
* **Climate, Timers & Camping Mode:** Preconditioning, defrost & seat heater controls, departure timers, optional evening frost/weather check notifications, and Camping Mode with battery SoC cutoff.
* **Universal Dynamic Home Tariff & Wallbox Meter (v0.5.0):** Connect any HA electricity price sensor (Tibber, EPEX Spot, Octopus, Nordpool, Amber, or custom templates — incl. negative prices & optional surcharge) for automatic time-weighted home charging cost calculation, optional gross wallbox kWh metering, and cheapest-window departure charging.
* **Battery Cycles & V2L / V2X (v0.4.1):** Tracks battery cycle count (manual baseline + continuous calculation from charged kWh) and integrates V2L/V2X discharge stats & history.
* **100% Local Storage:** All trips, charges, and settings live locally in Home Assistant's `.storage` folder. Includes dynamic AC/DC/driving polling, optional HA-managed charge limit, and optional ABRP telemetry.

## Installation

1. Copy `custom_components/ev_cockpit` into `/config/custom_components/ev_cockpit` (or add the repository via HACS).
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration**, search for **EV Cockpit**, and select your vehicle.
4. Add the **EV Hero Card** to your dashboard (automatically registered — no manual `/www` resource needed) and select your vehicle.

## Importing Existing JSON Data

If you previously stored trip or charging logs in JSON files (e.g., `www/ev_trips.json`), you can import them once under **Developer Tools → Actions**:

```yaml
action: ev_cockpit.import_json
data:
  trips_path: www/ev_trips.json
  charges_path: www/ev_charges.json
```
