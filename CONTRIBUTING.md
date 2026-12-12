# Contributing to EV Cockpit

Thank you for helping improve **EV Cockpit** for every EV driver on Home Assistant! You do not need to write Python or JavaScript to make a big difference.

---

## 1. Submit Real-World Vehicle Profiles (`ev_catalog.py`)

EV Cockpit uses 20 °C reference consumption values (Urban, Rural, Motorway) and 10–80% DC charging curves to score trips accurately and predict realistic charging times.

1. Open your EV Hero Card → **Stats & Costs → Friends / Catalog → Export Vehicle Profile**.
2. Review the generated JSON — it contains **zero GPS coordinates, zero timestamps, zero VINs, and zero prices**.
3. Open a [Vehicle Profile Issue](https://github.com/mrtzjpg/EV-Cockpit/issues/new?template=vehicle_profile.yml) and paste the JSON, or submit a Pull Request updating `custom_components/ev_cockpit/ev_catalog.py`.

---

## 2. Improve Brand-Agnostic Auto-Discovery (`discovery.py`)

Every car integration exposes slightly different entity names, device classes, or units.

- If EV Cockpit missed a sensor (SoC, range, odometer, charging power, plug status, cabin temperature, defrost, seat heaters) or picked the wrong one, please open an [Auto-Discovery Issue](https://github.com/mrtzjpg/EV-Cockpit/issues/new?template=discovery_support.yml).
- Sharing sanitized entity IDs and units from **Developer Tools → States** allows matching rules in `custom_components/ev_cockpit/discovery.py` to be added quickly for everyone using that vehicle brand.

---

## 3. Translations & Code Pull Requests

- Integration logic lives under `custom_components/ev_cockpit/` (Python backend + single-file ES2022 frontend `frontend/ev-hero-card.js`).
- Translations live under `custom_components/ev_cockpit/translations/` (`de.json`, `en.json`, `es.json`, `fr.json`, `pt.json`).
  - Note: Home Assistant's `hassfest` validator rejects raw `http://` / `https://` URLs and HTML angle brackets inside translation strings — always use `description_placeholders` when adding links.
- Please open Pull Requests targeting `main` and make sure no personal `.storage` files, API keys, or VINs are included.
