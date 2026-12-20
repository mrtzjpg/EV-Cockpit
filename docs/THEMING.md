# EV Cockpit Hero Card — Theming Guide

EV Hero Card supports custom design themes **100% locally** (no external CDNs, no fork required).

## Built-in Themes

| Theme ID | Description |
| --- | --- |
| `default` | Clean high-contrast Bento dashboard |
| `liquid-glass` | Translucent frosted glass layers with specular top edges |
| `material-expressive` | Material 3 Expressive tonal surfaces, generous radii, pill controls |
| `retro` | Sharp 80s/90s digital cockpit with monospace numerals and LCD sheen |

Pick a theme directly in the Card Editor (**Sensors & Design → Design Theme**) or via YAML:

```yaml
type: custom:ev-hero-card
design_theme: liquid-glass
```

---

## 1. Import a Theme in the Card Editor (JSON or CSS)

Open **Card Editor → Sensors & Design → Design Theme → Import**:

- **Upload** a `.json` or `.css` file
- **Paste** JSON (`ev-cockpit-theme/v1`) or raw CSS
- **Load a local HA file** from `/local/...` or `/hacsfiles/...` (remote `http://` / `https://` URLs are rejected for security)

Click **Template** in the editor to copy a starter JSON file, or **Export** to save your active theme.

Imported themes are embedded into the card config (`custom_theme`), so they automatically sync across all your devices.

### JSON v1 Format (`ev-cockpit-theme/v1`)

```json
{
  "schema": "ev-cockpit-theme/v1",
  "id": "my-custom-theme",
  "name": "My Custom Theme",
  "author": "Your Name",
  "description": "Short description.",
  "swatches": ["#eef2ff", "#ffffff", "#6366f1"],
  "tokens": {
    "light": {
      "--ev-radius": "26px",
      "--ev-tile-radius": "16px",
      "--ev-bg": "#eef2ff",
      "--ev-tile-bg": "#ffffff",
      "--ev-text": "#1e1b4b"
    },
    "dark": {
      "--ev-bg": "#0f1021",
      "--ev-tile-bg": "#1e213f",
      "--ev-text": "#eef2ff"
    }
  },
  "css": ".ev-root .tile-battery { border-width: 1px; }"
}
```

### Raw CSS Format (`/local/ev-cockpit-themes/my-theme.css`)

```css
/* @id: nord-frost */
/* @name: Nord Frost */
/* @author: Your Name */
/* @swatches: #eceff4, #e5e9f0, #88c0d0 */

.ev-root {
  --ev-bg: #eceff4;
  --ev-tile-bg: #e5e9f0;
  --ev-text: #2e3440;
}

.ev-root.is-dark {
  --ev-bg: #2e3440;
  --ev-tile-bg: #3b4252;
  --ev-text: #eceff4;
}
```

YAML config using a local file:

```yaml
type: custom:ev-hero-card
custom_theme_url: /local/ev-cockpit-themes/my-theme.css
```

### Security Rules

All imported and local themes are automatically sanitized:
- `<style>` / `</style>`, `@import`, `expression()`, `javascript:`, `behavior:`, and external `url(http...)` / `url(//...)` are stripped.
- `custom_theme_url` only allows same-origin `/local/` or `/hacsfiles/` paths ending in `.css` or `.json`.
- Only `--ev-*` custom properties are accepted inside `tokens.light` and `tokens.dark`.
- `.hidden { display: none !important; }` is always preserved.

---

## 2. Home Assistant Theme Inheritance (`themes.yaml`)

You can style EV Hero Card globally from your HA theme without touching the card config:

```yaml
my_ha_theme:
  ev-cockpit-radius: "28px"
  ev-cockpit-tile-radius: "18px"
  ev-cockpit-bg: "#f4f6fa"
  ev-cockpit-tile-bg: "#ffffff"
  ev-cockpit-text: "#111827"
  ev-cockpit-muted: "#6b7280"
  ev-cockpit-bg-dark: "#0d1117"
  ev-cockpit-tile-bg-dark: "#161b22"
  ev-cockpit-text-dark: "#f0f6fc"
  ev-cockpit-muted-dark: "#8b949e"
```

### Exposed CSS Shadow Parts

For `card-mod` or global styling, the card exposes:
`root`, `card`, `grid`, `tile-hero`, `tile-battery`, `tile-consumption`, `tile-trips`, `tile-climate`, `tile-charge`, `tile-location`, `status-pill`, `odo-pill`, `car-stage`.

---

## 3. Standalone Theme Plugins (`window.evCockpitThemes`)

Third-party HACS theme plugins can register themes directly into the Card Editor dropdown:

```js
window.evCockpitThemes?.register({
  id: "cyber-amber",
  name: "Cyber Amber",
  author: "Community",
  swatches: ["#0d0b08", "#1c1610", "#ff9f1c"],
  tokens: {
    dark: {
      "--ev-bg": "#0d0b08",
      "--ev-tile-bg": "#1c1610",
      "--ev-text": "#fff3dc",
    },
  },
  css: ".ev-root .card { border: 1px solid #ff9f1c44; }",
});
```

Built-in themes (`default`, `liquid-glass`, `material-expressive`, `retro`) cannot be overwritten by plugins. Calling `register` or `unregister` dispatches `ev-cockpit-themes-changed` so open cards and editors update immediately.
