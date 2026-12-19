export const DEFAULT_CAR_SVG = `data:image/svg+xml;utf8,${encodeURIComponent(`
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

export const LEAFLET_CSS_URL = "/ev_cockpit/vendor/leaflet.css";

export const LEAFLET_JS_URL = "/ev_cockpit/vendor/leaflet.js";

export const KODCHASAN_CSS_URL = "/ev_cockpit/vendor/kodchasan.css";

export const KEYLESS_DEFAULT_TILE_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}";

export const CARTO_LIGHT_TILE_URL = "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png";

export const CARTO_DARK_TILE_URL = "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png";

export const DEFAULT_TILE_URL = KEYLESS_DEFAULT_TILE_URL;

export const CHARGING_STATES = new Set([
  "charging", "fast_charging", "dc_charging", "ac_charging",
  "in_progress", "in progress",
  "on", "true", "active", "1",
]);

export const PLUGGED_STATES = new Set([
  "connected", "plugged", "plugged in", "plugged_in",
  "on", "true", "1", "ready", "complete", "paused", "notready", "wait",
]);

export const ACTIVE_STATES = new Set([
  "on", "heat", "cool", "heat_cool", "auto", "fan_only",
  "dry", "active", "running", "true", "1",
]);

export const IGNITION_ON_STATES = new Set([
  "on", "run", "running", "start", "driving", "active",
  "ready", "true", "1", "ignition_on", "ein", "an",
]);

export const IGNITION_OFF_STATES = new Set([
  "off", "key_out", "key_in", "accessory", "acc", "parked",
  "inactive", "false", "0", "ignition_off", "aus",
]);

export const KM_PER_MILE = 1.609344;

export const CURRENCY_META = {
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

export function getCurrencyMeta(code) {
  const c = String(code || "EUR").trim().toUpperCase();
  return CURRENCY_META[c]
    ? { code: c, ...CURRENCY_META[c] }
    : { code: c || "EUR", sym: c || "€", sub: "ct", after: true };
}

export const EDITOR_SENSOR_KEYS = [
  "soc_entity",
  "range_entity",
  "odometer_entity",
  "ignition_entity",
  "location_entity",
  "lock_entity",
  "charging_entity",
  "plug_entity",
  "power_entity",
  "charge_limit_entity",
  "charge_switch_entity",
  "charge_pause_entity",
  "charge_reduced_entity",
  "charge_timer_switch",
  "charge_timer_time",
  "climate_entity",
  "climate_status_entity",
  "climate_remaining_entity",
  "climate_temp_entity",
  "climate_timer_switch",
  "climate_timer_time",
  "defrost_front_entity",
  "defrost_rear_entity",
  "seat_left_entity",
  "seat_right_entity",
  "camp_mode_entity",
  "camp_interval_entity",
  "camp_min_soc_entity",
  "camp_duration_entity",
  "refresh_entity",
  "image_entity",
  "consumption_entity",
  "cost_per_100km_entity",
  "monthly_cost_entity",
  "time_to_80_entity",
  "time_to_100_entity",
];

export const EDITOR_SENSOR_KEY_SET = new Set(EDITOR_SENSOR_KEYS);

export let EvHeroCardRef = null;
export function setEvHeroCardRef(cls) {
  EvHeroCardRef = cls;
}
