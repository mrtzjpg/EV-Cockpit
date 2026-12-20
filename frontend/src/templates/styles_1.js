import { LEAFLET_CSS_URL } from "../constants.js";

export const DomStyles1Mixin = (Base) => class extends Base {
  _domStylesPart1({ layoutClass, posClass, accent, fontStack }) {
    return `        <link rel="stylesheet" href="${LEAFLET_CSS_URL}" />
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
          /* Flexible Mindesthöhen statt starrer Clipping-Höhen: Kacheln wachsen bei Bedarf sauber mit */
          .tile-slot[data-size="1x1"] { grid-column: span 1; grid-row: span 1; min-height: var(--ev-row-h); height: 100%; }
          .tile-slot[data-size="2x1"] { grid-column: span 2; grid-row: span 1; min-height: var(--ev-row-h); height: 100%; }
          .tile-slot[data-size="4x1"] { grid-column: span 4; grid-row: span 1; min-height: var(--ev-row-h); height: 100%; }
          .tile-slot[data-size="2x2"] { grid-column: span 2; grid-row: span 2; min-height: calc(var(--ev-row-h) * 2 + var(--ev-gap)); height: 100%; }
          .tile-slot[data-size="4x2"] { grid-column: span 4; grid-row: span 2; min-height: calc(var(--ev-row-h) * 2 + var(--ev-gap)); height: 100%; }
          /* Vollbreite Fahrzeug-Hero darf vertikal natürlich wachsen, da sie alle 4 Spalten belegt */
          .tile-slot[data-tile="hero"][data-size="4x2"] {
            height: auto;
            min-height: calc(var(--ev-row-h) * 2 + var(--ev-gap));
          }
          .tile-slot.tile-user-hidden { display: none !important; }

          .tile-slot > button,
          .tile-slot > .tile-hero-inner {
            min-height: 100%;
            height: auto;
            overflow: visible;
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
          .tile-slot[data-tile="location"][data-size="1x1"] .loc-real-map,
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
          .tile-slot[data-tile="hero"][data-size="2x1"] .car-title { font-size: clamp(11px, 7cqi, 13.5px); line-height: 1.15; white-space: normal; overflow-wrap: break-word; }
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
            font-size: clamp(12.5px, 8.2cqi, 15.5px);
            line-height: 1.12;
            display: flex;
            align-items: baseline;
            flex-wrap: wrap;
            column-gap: 2px;
          }
          .tile-slot[data-tile="consumption"][data-size="2x1"] .kpi-sub,
          .tile-slot[data-tile="trips"][data-size="2x1"] .kpi-sub {
            font-size: clamp(9.5px, 5.8cqi, 10.8px);
            line-height: 1.18;
            margin-top: 2px;
          }
          .tile-slot[data-tile="consumption"][data-size="2x1"] .kpi-viz,
          .tile-slot[data-tile="trips"][data-size="2x1"] .kpi-viz {
            width: 46px;
            height: 28px;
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
          .tile-slot[data-tile="location"][data-size="2x1"] .loc-card { padding: 10px 12px; --loc-pin-x: 68%; --loc-pin-y: 50%; }
          .tile-slot[data-tile="location"][data-size="2x1"] .route-pill { padding: 8px; }
          .tile-slot[data-tile="location"][data-size="2x1"] .route-pill span { display: none; }
          .tile-slot[data-tile="location"][data-size="2x2"] .loc-card {
            flex-direction: column; align-items: stretch; justify-content: space-between; padding: 15px;
            --loc-pin-x: 50%; --loc-pin-y: 54%;
          }
          .tile-slot[data-tile="location"][data-size="2x2"] .loc-real-mask {
            mask-image: linear-gradient(to bottom, transparent 0%, rgba(0, 0, 0, 0.85) 30%, rgba(0, 0, 0, 0.85) 74%, transparent 100%);
            -webkit-mask-image: linear-gradient(to bottom, transparent 0%, rgba(0, 0, 0, 0.85) 30%, rgba(0, 0, 0, 0.85) 74%, transparent 100%);
          }
          .tile-slot[data-tile="location"][data-size="2x2"] .loc-real-tiles { opacity: 0.56; }
          .tile-slot[data-tile="location"][data-size="2x2"] .route-pill { justify-content: center; width: 100%; box-sizing: border-box; }
          .tile-slot[data-tile="location"][data-size="4x2"] .loc-card { padding: 18px 20px; --loc-pin-x: 64%; --loc-pin-y: 50%; }
          .tile-slot[data-tile="location"][data-size="4x2"] .loc-name { font-size: 16px; }
          .tile-slot[data-tile="location"][data-size="4x2"] .loc-map-bg { width: 58%; opacity: 0.22; }
          .tile-slot[data-tile="location"][data-size="4x2"] .loc-real-tiles { opacity: 0.62; }

          .hero-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
          .hero-top-actions { display: inline-flex; align-items: center; gap: 6px; flex-shrink: 0; }
          .lock-badge {
            width: 30px; height: 30px; border-radius: 999px;
            display: inline-flex; align-items: center; justify-content: center;
            border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-muted);
            cursor: pointer; flex-shrink: 0; padding: 0; margin: 0;
            line-height: 0; box-sizing: border-box;
            transition: background 0.18s ease, color 0.18s ease, border-color 0.18s ease, transform 0.12s ease;
          }
          .lock-badge ha-icon {
            --mdc-icon-size: 15px;
            width: 15px; height: 15px;
            display: flex; align-items: center; justify-content: center;
            line-height: 0;
          }
          .lock-badge:hover { background: var(--ev-tile-hover); color: var(--ev-text); }
          .lock-badge.is-locked {
            color: var(--ev-accent-fg);
            border-color: color-mix(in srgb, var(--ev-accent) 32%, var(--ev-tile-border));
            background: color-mix(in srgb, var(--ev-accent) 10%, var(--ev-tile-bg));
          }
          .lock-badge.is-unlocked {
            color: #f59e0b;
            border-color: rgba(245, 158, 11, 0.48);
            background: rgba(245, 158, 11, 0.16);
            box-shadow: 0 0 12px rgba(245, 158, 11, 0.22);
          }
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
          .battery-foot b { color: var(--ev-text); font-weight: 600; white-space: nowrap; }`;
  }
};
