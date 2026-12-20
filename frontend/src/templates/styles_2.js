export const DomStyles2Mixin = (Base) => class extends Base {
  _domStylesPart2() {
    return `
          .kpi-stack { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
          .kpi-tile {
            width: 100%; flex: 1; background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
            border-radius: var(--ev-tile-radius); padding: 12px 13px; display: flex;
            flex-direction: column; justify-content: space-between; gap: 6px; min-width: 0; box-sizing: border-box;
          }
          .kpi-tile:hover { background: var(--ev-tile-hover); }
          .tile-label-wrap { display: flex; align-items: center; gap: 6px; font-size: clamp(9.5px, 6.2cqi, 11.5px); font-weight: 600; color: var(--ev-muted); flex: 1 1 auto; min-width: 0; }
          .tile-label-wrap > span:not(.icon-badge) { min-width: 0; white-space: normal; line-height: 1.15; overflow-wrap: break-word; }

          .icon-badge {
            width: 26px; height: 26px; border-radius: 9px; display: inline-flex;
            align-items: center; justify-content: center; background: var(--ev-accent-soft);
            color: var(--ev-accent-fg); flex-shrink: 0;
          }
          .icon-badge ha-icon { --mdc-icon-size: 15px; }

          .kpi-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; width: 100%; min-width: 0; }
          .kpi-pill-tag {
            display: inline-flex; align-items: center; gap: 2px; padding: 2px 6px;
            border-radius: 999px; font-size: 9.5px; font-weight: 700; line-height: 1.25;
            white-space: nowrap; flex-shrink: 0; font-variant-numeric: tabular-nums;
            background: var(--ev-accent-soft); color: var(--ev-accent-fg);
          }
          .kpi-pill-tag .pill-short { display: none; }
          .kpi-pill-tag .pill-long { display: inline; }

          /* Mittelbreit (z. B. 410–460 px Karte): kompakte Pille + dynamische Schriftgröße */
          @container evtile (max-width: 205px) {
            .kpi-head { gap: 4px; }
            .kpi-pill-tag { padding: 2px 5px; font-size: clamp(8.5px, 4.6cqi, 9.5px); }
            .kpi-pill-tag .pill-long { display: none; }
            .kpi-pill-tag .pill-short { display: inline; }
            .kpi-tile { padding-left: 10px !important; padding-right: 10px !important; }
            .tile-label-wrap { gap: 5px !important; font-size: clamp(9.5px, 6.2cqi, 11px) !important; }
            .kpi-body { gap: 4px; }
            .tile-slot[data-size="2x1"] .kpi-value { font-size: clamp(13px, 8.8cqi, 15.5px); }
            .tile-slot[data-size="2x1"] .kpi-viz { width: 44px !important; }
            .kpi-unit { font-size: clamp(8.5px, 5.2cqi, 10px); }
            .kpi-sub { font-size: clamp(9px, 5.8cqi, 10.5px) !important; }
            .action-btn { padding: 10px 10px; gap: 4px; }
            .action-left { gap: 7px; }
            .action-title { font-size: clamp(11.5px, 7.6cqi, 13px); }
            .action-sub { font-size: clamp(9.5px, 6cqi, 11px); }
            .action-chevron { --mdc-icon-size: 15px; }
          }

          /* Schmal (z. B. Handy-Ansicht <= 175 px Kachelbreite): dynamische Pille ganz ausblenden & Schrift stufenlos anpassen */
          @container evtile (max-width: 175px) {
            .kpi-pill-tag { display: none !important; }
            .kpi-tile { padding-left: 9px !important; padding-right: 9px !important; }
            .tile-label-wrap { gap: 5px !important; font-size: clamp(9.5px, 6.6cqi, 11px) !important; }
            .tile-slot[data-size="2x1"] .kpi-value { font-size: clamp(12.5px, 8.8cqi, 14.5px); }
            .tile-slot[data-size="2x1"] .kpi-viz { width: 38px !important; }
            .kpi-unit { font-size: clamp(8px, 5.2cqi, 9.2px); }
            .kpi-sub { font-size: clamp(8.8px, 5.8cqi, 9.8px) !important; }
            .action-btn { padding: 9px 9px; gap: 3px; }
            .action-left { gap: 6px; }
            .action-btn .icon-badge { width: 24px; height: 24px; border-radius: 8px; }
            .action-btn .icon-badge ha-icon { --mdc-icon-size: 14px; }
            .action-title { font-size: clamp(11px, 7.6cqi, 12.5px); }
            .action-sub { font-size: clamp(9px, 6.2cqi, 10px); }
            .action-chevron { --mdc-icon-size: 14px; }
            .battery-foot { font-size: clamp(9px, 6.2cqi, 10.5px); gap: 4px; }
            .soc-big { font-size: clamp(20px, 14cqi, 24px); }
            .range-inline { font-size: clamp(13.5px, 9.5cqi, 16px); }
          }

          /* Sehr schmal (<= 138 px Kachelbreite): Mini-Graph ausblenden, damit Zahlenwerte voll lesbar bleiben */
          @container evtile (max-width: 138px) {
            .tile-slot[data-size="2x1"] .kpi-viz { display: none !important; }
            .action-chevron { display: none; }
          }
          .kpi-pill-tag.is-high { background: rgba(245, 158, 11, 0.16); color: var(--ev-plugged-fg); }
          .kpi-pill-tag.is-neutral { background: var(--ev-track); color: var(--ev-muted); }
          .kpi-body { display: flex; align-items: flex-end; justify-content: space-between; gap: 6px; width: 100%; min-width: 0; }
          .kpi-metrics { min-width: 0; flex: 1 1 auto; }
          .kpi-viz { flex: 0 0 auto; width: 60px; height: 32px; display: flex; align-items: flex-end; justify-content: flex-end; }
          .kpi-spark-viz {
            mask-image: linear-gradient(to right, transparent 0%, rgba(0, 0, 0, 0.45) 28%, #000 62%);
            -webkit-mask-image: linear-gradient(to right, transparent 0%, rgba(0, 0, 0, 0.45) 28%, #000 62%);
          }
          .mini-bars-svg { width: 100%; height: 100%; display: block; overflow: visible; }
          .st-trend-wrap { display: flex; flex-direction: column; gap: 8px; padding-top: 10px; border-top: 1px solid var(--ev-tile-border); }

          .kpi-value { font-size: clamp(13px, 8.8cqi, 17px); font-weight: 700; letter-spacing: -0.4px; line-height: 1.12; font-variant-numeric: tabular-nums; white-space: normal; overflow-wrap: break-word; }
          .kpi-unit { font-size: clamp(8.5px, 5cqi, 10.5px); font-weight: 600; color: var(--ev-muted); margin-left: 2px; white-space: nowrap; }
          .kpi-sub { font-size: clamp(9px, 5.8cqi, 11px); font-weight: 600; color: var(--ev-accent-fg); white-space: normal; line-height: 1.18; overflow-wrap: break-word; margin-top: 2px; }

          .actions-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
          .action-btn {
            width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px;
            padding: 11px 13px; border-radius: var(--ev-tile-radius); background: var(--ev-tile-bg);
            border: 1px solid var(--ev-tile-border); box-sizing: border-box; min-width: 0;
          }
          .action-btn:hover { background: var(--ev-tile-hover); }
          .action-btn.is-climate-on { border-color: color-mix(in srgb, var(--ev-climate) 50%, transparent); background: color-mix(in srgb, var(--ev-climate) 12%, var(--ev-tile-bg)); }
          .action-btn.is-climate-on .icon-badge { background: var(--ev-climate); color: #ffffff; }
          .action-btn.is-climate-on .climate-fan,
          .sheet-badge.is-climate-on ha-icon { animation: spinSlow 2.6s linear infinite; }
          .action-btn.is-charge-on { border-color: color-mix(in srgb, var(--ev-accent) 55%, transparent); }
          .action-btn.is-camp-on { border-color: color-mix(in srgb, var(--ev-accent) 60%, transparent); background: color-mix(in srgb, var(--ev-accent) 12%, var(--ev-tile-bg)); }
          .action-btn.is-camp-on .icon-badge { background: var(--ev-accent); color: var(--ev-accent-text); }
          .action-btn.is-camp-on .action-sub { color: var(--ev-accent-fg); font-weight: 700; }
          .sheet-card.is-camp-active { border-color: color-mix(in srgb, var(--ev-accent) 55%, transparent); background: color-mix(in srgb, var(--ev-accent) 8%, var(--ev-tile-bg)); }
          .camp-warn { font-size: 11.5px; font-weight: 600; color: #ef4444; background: rgba(239, 68, 68, 0.12); border: 1px solid rgba(239, 68, 68, 0.30); border-radius: 12px; padding: 8px 11px; }
          .clim-usage-live {
            display: flex; align-items: center; gap: 6px;
            font-size: 11.5px; font-weight: 700; color: var(--ev-climate);
            background: color-mix(in srgb, var(--ev-climate) 12%, transparent);
            border: 1px solid color-mix(in srgb, var(--ev-climate) 32%, transparent);
            border-radius: 11px; padding: 6px 10px;
          }
          .clim-usage-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px; }
          .clim-usage-box {
            display: flex; flex-direction: column; gap: 1px;
            padding: 7px 9px; border-radius: 11px;
            background: var(--ev-bg); border: 1px solid var(--ev-tile-border);
            min-width: 0;
          }
          .clim-usage-val {
            font-size: 14px; font-weight: 700; line-height: 1.15;
            color: var(--ev-text); font-variant-numeric: tabular-nums;
          }
          .clim-usage-pct {
            font-size: 10.5px; font-weight: 700; color: var(--ev-climate);
            font-variant-numeric: tabular-nums;
          }
          .clim-usage-sub {
            font-size: 9.8px; color: var(--ev-muted); line-height: 1.25;
            font-variant-numeric: tabular-nums;
          }
          .standby-live-bar {
            display: flex; align-items: center; gap: 6px;
            font-size: 11px; font-weight: 700; color: var(--ev-accent-fg);
            background: color-mix(in srgb, var(--ev-accent) 11%, transparent);
            border: 1px solid color-mix(in srgb, var(--ev-accent) 28%, transparent);
            border-radius: 10px; padding: 5px 9px;
          }
          .standby-foot-row {
            display: flex; align-items: center; justify-content: space-between; gap: 8px;
            padding-top: 8px; border-top: 1px solid var(--ev-tile-border);
            font-size: 11.5px; color: var(--ev-muted); font-variant-numeric: tabular-nums;
          }
          .standby-foot-row b { color: var(--ev-text); font-weight: 700; }
          .camp-sub-section { display: flex; flex-direction: column; gap: 7px; padding-top: 8px; border-top: 1px solid var(--ev-tile-border); }

          .comfort-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
          .comfort-btn {
            display: flex; align-items: center; gap: 10px; padding: 10px 11px;
            border-radius: 16px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); cursor: pointer;
            min-width: 0; box-sizing: border-box;
            transition: background 0.18s ease, border-color 0.2s ease, transform 0.12s ease;
          }
          .comfort-btn:hover { background: var(--ev-tile-hover); }
          .comfort-btn .comfort-ico {
            width: 34px; height: 34px; border-radius: 11px; display: inline-flex;
            align-items: center; justify-content: center; flex-shrink: 0;
            background: var(--ev-tile-bg); color: var(--ev-muted);
            border: 1px solid var(--ev-tile-border); transition: background 0.2s ease, color 0.2s ease;
          }
          .comfort-btn .comfort-ico ha-icon { --mdc-icon-size: 20px; }
          .comfort-btn .comfort-info { display: flex; flex-direction: column; min-width: 0; flex: 1; gap: 2px; }
          .comfort-btn .comfort-lbl { font-size: 12px; font-weight: 700; line-height: 1.18; white-space: normal; overflow-wrap: break-word; }
          .comfort-btn .comfort-sub { font-size: 11px; font-weight: 600; color: var(--ev-muted); line-height: 1.15; }
          .comfort-bars { display: flex; gap: 3px; margin-top: 2px; }
          .comfort-bar { width: 12px; height: 4px; border-radius: 999px; background: var(--ev-track-light); transition: background 0.2s ease; }

          .comfort-btn.is-heat-on {
            border-color: rgba(249, 115, 22, 0.48);
            background: rgba(249, 115, 22, 0.11);
          }
          .comfort-btn.is-heat-on .comfort-ico {
            background: #f97316; color: #ffffff; border-color: transparent;
            box-shadow: 0 3px 10px rgba(249, 115, 22, 0.35);
          }
          .comfort-btn.is-heat-on .comfort-sub { color: #ea580c; }
          .ev-root.is-dark .comfort-btn.is-heat-on .comfort-sub { color: #fb923c; }
          .comfort-btn.is-heat-on .comfort-bar.lit { background: #f97316; }

          .comfort-btn.is-cool-on {
            border-color: color-mix(in srgb, var(--ev-climate) 52%, transparent);
            background: color-mix(in srgb, var(--ev-climate) 12%, var(--ev-bg));
          }
          .comfort-btn.is-cool-on .comfort-ico {
            background: var(--ev-climate); color: #ffffff; border-color: transparent;
          }
          .comfort-btn.is-cool-on .comfort-sub { color: var(--ev-climate); }
          .comfort-btn.is-cool-on .comfort-bar.lit { background: var(--ev-climate); }

          .action-left { display: flex; align-items: center; gap: 9px; flex: 1 1 auto; min-width: 0; }
          .action-text { display: flex; flex-direction: column; flex: 1 1 auto; min-width: 0; }
          .action-title { font-size: clamp(11px, 7.6cqi, 13px); font-weight: 700; line-height: 1.16; white-space: normal; overflow-wrap: break-word; }
          .action-sub { display: block; font-size: clamp(9.2px, 6cqi, 11px); font-weight: 500; color: var(--ev-muted); margin-top: 2px; white-space: normal; line-height: 1.18; overflow-wrap: break-word; max-width: 100%; }
          .action-sub:has(ha-icon) { display: inline-flex; align-items: center; gap: 4px; flex-wrap: wrap; }
          .action-sub span { white-space: normal; overflow-wrap: break-word; }
          .camp-sub-ico { --mdc-icon-size: 13px; flex-shrink: 0; color: var(--ev-accent-fg); }
          .action-btn.is-climate-on .action-sub { color: var(--ev-climate); font-weight: 700; }
          .action-btn.is-charge-on .action-sub { color: var(--ev-accent-fg); font-weight: 700; }
          .action-chevron { --mdc-icon-size: 17px; color: var(--ev-muted); opacity: 0.7; flex-shrink: 0; }

          .tile-slot > button.loc-card,
          .loc-card {
            position: relative; width: 100%; display: flex; justify-content: space-between; align-items: center;
            gap: 12px; padding: 12px 14px; border-radius: var(--ev-tile-radius);
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); overflow: hidden; box-sizing: border-box;
            --loc-pin-x: 62%; --loc-pin-y: 50%;
          }
          .loc-card:hover { background: var(--ev-tile-hover); }
          .loc-map-bg {
            position: absolute; right: 0; top: 0; bottom: 0; width: 46%; height: 100%; display: block;
            opacity: 0.14; pointer-events: none; z-index: 0;
            mask-image: linear-gradient(to left, black 40%, transparent 100%);
            -webkit-mask-image: linear-gradient(to left, black 40%, transparent 100%);
          }
          .loc-real-map {
            position: absolute; inset: 0; overflow: hidden; border-radius: inherit;
            pointer-events: none; z-index: 0;
          }
          .loc-real-mask {
            position: absolute; inset: 0; overflow: hidden;
            mask-image: linear-gradient(to left, rgba(0, 0, 0, 0.95) 0%, rgba(0, 0, 0, 0.85) 36%, rgba(0, 0, 0, 0.25) 56%, transparent 72%);
            -webkit-mask-image: linear-gradient(to left, rgba(0, 0, 0, 0.95) 0%, rgba(0, 0, 0, 0.85) 36%, rgba(0, 0, 0, 0.25) 56%, transparent 72%);
          }
          .loc-real-tiles {
            position: absolute; left: var(--loc-pin-x, 62%); top: var(--loc-pin-y, 50%);
            width: 768px; height: 768px; display: grid;
            grid-template-columns: repeat(3, 256px); grid-template-rows: repeat(3, 256px);
            opacity: 0.48; will-change: transform;
            filter: grayscale(68%) brightness(103%) contrast(98%);
          }
          .ev-root.is-dark .loc-real-tiles {
            opacity: 0.42;
            filter: invert(100%) hue-rotate(180deg) grayscale(75%) brightness(92%) contrast(94%);
          }
          .loc-real-map.is-carto-tile .loc-real-tiles {
            opacity: 0.62;
            filter: brightness(99%) contrast(103%);
          }
          .ev-root.is-dark .loc-real-map.is-carto-tile .loc-real-tiles {
            opacity: 0.56;
            filter: brightness(108%) contrast(104%);
          }
          .loc-real-tiles img {
            width: 256px; height: 256px; display: block; border: 0;
            user-select: none; -webkit-user-drag: none;
          }
          .loc-map-pin {
            position: absolute; left: var(--loc-pin-x, 62%); top: var(--loc-pin-y, 50%);
            transform: translate(-50%, -50%);
            width: 11px; height: 11px; border-radius: 50%;
            background: var(--ev-accent); border: 2.5px solid var(--ev-tile-bg);
            box-shadow: 0 0 0 5px color-mix(in srgb, var(--ev-accent) 26%, transparent), 0 2px 6px rgba(0, 0, 0, 0.28);
            z-index: 1;
          }
          .loc-left { position: relative; z-index: 2; display: flex; align-items: center; gap: 10px; min-width: 0; }
          .loc-text-col { display: flex; flex-direction: column; min-width: 0; }
          .loc-kicker { font-size: 10.5px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--ev-muted); }
          .loc-name { font-size: 13px; font-weight: 700; line-height: 1.22; white-space: normal; overflow-wrap: break-word; margin-top: 1px; }
          .route-pill {
            position: relative; z-index: 2; display: inline-flex; align-items: center; gap: 5px;
            padding: 8px 13px; border-radius: 999px; background: var(--ev-accent); color: var(--ev-accent-text);
            font-size: 12px; font-weight: 700; flex-shrink: 0;
            box-shadow: 0 4px 12px color-mix(in srgb, var(--ev-accent) 28%, transparent);
          }
          .route-pill ha-icon { --mdc-icon-size: 14px; }

          .card.layout-horizontal.car-left:not(.no-hero) .tiles-grid {
            grid-template-columns: minmax(0, 3.6fr) repeat(4, minmax(0, 1fr));
            column-gap: 10px;
            row-gap: 10px;
          }
          .card.layout-horizontal.car-left:not(.no-hero) .tile-slot[data-tile="hero"] {
            grid-column: 1;
            grid-row: 1 / span var(--ev-hero-rows, 4);
            padding-right: 8px;
          }
          .card.layout-horizontal.car-left:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x1"],
          .card.layout-horizontal.car-left:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x2"] {
            grid-column: 2 / span 4;
          }
          .card.layout-horizontal.car-right:not(.no-hero) .tiles-grid {
            grid-template-columns: repeat(4, minmax(0, 1fr)) minmax(0, 3.6fr);
            column-gap: 10px;
            row-gap: 10px;
          }
          .card.layout-horizontal.car-right:not(.no-hero) .tile-slot[data-tile="hero"] {
            grid-column: 5;
            grid-row: 1 / span var(--ev-hero-rows, 4);
            padding-left: 8px;
          }
          .card.layout-horizontal.car-right:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x1"],
          .card.layout-horizontal.car-right:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x2"] {
            grid-column: 1 / span 4;
          }
          .card.layout-horizontal:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] { height: auto; min-height: 0; }
          .card.layout-horizontal:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] .tile-hero-inner { display: flex; }
          .card.layout-horizontal:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] .hero-only-btn { display: none; }
          .card.layout-horizontal:not(.car-inline):not(.no-hero) .hero-car { max-height: 245px; }

          @container (min-width: 540px) {
            .card.layout-auto.car-left:not(.no-hero) .tiles-grid {
              grid-template-columns: minmax(0, 3.6fr) repeat(4, minmax(0, 1fr));
              column-gap: 10px;
              row-gap: 10px;
            }
            .card.layout-auto.car-left:not(.no-hero) .tile-slot[data-tile="hero"] {
              grid-column: 1;
              grid-row: 1 / span var(--ev-hero-rows, 4);
              padding-right: 8px;
            }
            .card.layout-auto.car-left:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x1"],
            .card.layout-auto.car-left:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x2"] {
              grid-column: 2 / span 4;
            }
            .card.layout-auto.car-right:not(.no-hero) .tiles-grid {
              grid-template-columns: repeat(4, minmax(0, 1fr)) minmax(0, 3.6fr);
              column-gap: 10px;
              row-gap: 10px;
            }
            .card.layout-auto.car-right:not(.no-hero) .tile-slot[data-tile="hero"] {
              grid-column: 5;
              grid-row: 1 / span var(--ev-hero-rows, 4);
              padding-left: 8px;
            }
            .card.layout-auto.car-right:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x1"],
            .card.layout-auto.car-right:not(.no-hero) .tile-slot:not([data-tile="hero"])[data-size="4x2"] {
              grid-column: 1 / span 4;
            }
            .card.layout-auto:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] { height: auto; min-height: 0; }
            .card.layout-auto:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] .tile-hero-inner { display: flex; }
            .card.layout-auto:not(.car-inline):not(.no-hero) .tile-slot[data-tile="hero"] .hero-only-btn { display: none; }
            .card.layout-auto:not(.car-inline):not(.no-hero) .hero-car { max-height: 245px; }
          }

          /* BOTTOM SHEETS */
          dialog.ev-sheet {
            padding: 0; border: none; background: transparent; color: var(--ev-text);
            max-width: 480px; width: calc(100vw - 24px); max-height: 90dvh; overflow: visible; margin: auto;
          }
          dialog.ev-sheet::backdrop {
            background: rgba(0, 0, 0, 0.56); backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px); animation: backdropFade 0.2s ease;
          }
          .sheet-box {
            background: var(--ev-sheet-bg); color: var(--ev-text); border: 1px solid var(--ev-border);
            border-radius: 28px; padding: 14px 18px 20px 18px; box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
            display: flex; flex-direction: column; gap: 13px; max-height: 88dvh; overflow-y: auto;
            box-sizing: border-box; animation: modalPop 0.24s cubic-bezier(0.22, 1, 0.36, 1);
          }
          .sheet-box > * { flex-shrink: 0; }
          dialog.ev-sheet.is-popup {
            max-width: 420px;
            width: calc(100vw - 28px);
            max-height: 78dvh;
            margin: auto;
          }
          dialog.ev-sheet.is-popup::backdrop {
            background: rgba(0, 0, 0, 0.42);
            backdrop-filter: blur(5px);
            -webkit-backdrop-filter: blur(5px);
          }
          dialog.ev-sheet.is-popup .sheet-box {
            border-radius: 24px;
            padding: 13px 16px 16px 16px;
            max-height: 76dvh;
            gap: 10px;
            box-shadow: 0 20px 50px rgba(0, 0, 0, 0.5);
            animation: modalPop 0.2s cubic-bezier(0.22, 1, 0.36, 1);
          }
          @media (max-width: 640px) {
            dialog.ev-sheet:not(.is-popup) { width: 100vw; max-width: 100vw; margin: auto 0 0 0; }
            dialog.ev-sheet:not(.is-popup) .sheet-box {
              border-radius: 28px 28px 0 0; border-bottom: none;
              padding: 11px 15px calc(18px + env(safe-area-inset-bottom, 0px)) 15px;
              gap: 10px;
              animation: sheetSlideUp 0.28s cubic-bezier(0.22, 1, 0.36, 1);
            }
            dialog.ev-sheet.is-popup {
              width: calc(100vw - 24px);
              max-width: 420px;
              margin: auto;
            }
            dialog.ev-sheet.is-popup .sheet-box {
              border-radius: 24px;
              border-bottom: 1px solid var(--ev-border);
              padding: 13px 15px 16px 15px;
            }
          }

          .sheet-handle { width: 40px; height: 4px; border-radius: 999px; background: var(--ev-muted); opacity: 0.35; margin: 0 auto 2px auto; }
          .sheet-header { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
          .sheet-title-wrap { display: flex; align-items: center; gap: 10px; min-width: 0; }
          .sheet-badge {
            width: 36px; height: 36px; border-radius: 12px; display: inline-flex;
            align-items: center; justify-content: center; background: var(--ev-accent-soft);
            color: var(--ev-accent-fg); flex-shrink: 0;
          }
          .sheet-badge.climate-accent { background: color-mix(in srgb, var(--ev-climate) 16%, transparent); color: var(--ev-climate); }
          .sheet-badge.is-climate-on { background: var(--ev-climate); color: #ffffff; }
          .sheet-badge ha-icon { --mdc-icon-size: 20px; }
          .sheet-title { font-size: 16px; font-weight: 700; line-height: 1.15; }
          .sheet-sub { font-size: 12px; color: var(--ev-muted); margin-top: 2px; }
          .sheet-close {
            width: 34px; height: 34px; border-radius: 999px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-muted); display: inline-flex;
            align-items: center; justify-content: center; cursor: pointer; flex-shrink: 0;
          }
          .sheet-close:hover { background: var(--ev-tile-hover); color: var(--ev-text); }
          .sheet-close ha-icon { --mdc-icon-size: 18px; width: 18px; height: 18px; display: flex; align-items: center; justify-content: center; line-height: 0; }

          .seg-tabs { display: flex; gap: 4px; padding: 4px; border-radius: 16px; background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); }
          .seg-tab {
            flex: 1; text-align: center; padding: 8px 10px; border-radius: 12px; border: none;
            background: transparent; color: var(--ev-muted); font-size: 12.5px; font-weight: 700;
            cursor: pointer; transition: background 0.18s ease, color 0.18s ease;
          }
          .seg-tab.active { background: var(--ev-accent); color: var(--ev-accent-text); }
          .sheet-pane { display: flex; flex-direction: column; gap: 12px; }
          .sheet-card { background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); border-radius: 20px; padding: 14px 16px; display: flex; flex-direction: column; gap: 11px; }
          .sheet-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
          .sheet-kicker { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ev-muted); }
          .live-head-left { display: inline-flex; align-items: center; gap: 7px; }
          .live-dot {
            width: 8px; height: 8px; border-radius: 50%; background: var(--ev-accent); flex-shrink: 0;
            box-shadow: 0 0 0 0 color-mix(in srgb, var(--ev-accent) 60%, transparent);
            animation: livePulse 1.8s ease-out infinite;
          }
          @keyframes livePulse {
            0% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--ev-accent) 60%, transparent); }
            70% { box-shadow: 0 0 0 7px color-mix(in srgb, var(--ev-accent) 0%, transparent); }
            100% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--ev-accent) 0%, transparent); }
          }
          .live-basis-note {
            font-size: 11px; color: var(--ev-muted); text-align: center;
            padding-top: 4px; border-top: 1px solid var(--ev-tile-border);
            line-height: 1.4;
          }
          .tapering-pill {
            display: inline-flex; align-items: center; gap: 4px; padding: 4px 9px;
            border-radius: 999px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-muted);
            font-size: 10.5px; font-weight: 700; cursor: pointer; flex-shrink: 0;
          }
          .tapering-pill ha-icon { --mdc-icon-size: 13px; }
          .tapering-pill.active {
            background: var(--ev-accent-soft); color: var(--ev-accent-fg);
            border-color: color-mix(in srgb, var(--ev-accent) 45%, transparent);
          }

          .sheet-kpi-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
          .sheet-kpi-grid.cols-3 { grid-template-columns: repeat(3, 1fr); }
          .sheet-kpi-grid.cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 7px; }
          .sheet-kpi-grid.cols-4 .sheet-mini-kpi { padding: 9px 8px; border-radius: 15px; min-width: 0; }
          .sheet-kpi-grid.cols-4 .sheet-kicker { font-size: clamp(8.2px, 2.3vw, 9.5px); letter-spacing: 0.02em; line-height: 1.18; white-space: normal; overflow-wrap: break-word; }
          .sheet-kpi-grid.cols-4 .sheet-mini-val { font-size: clamp(11.5px, 3.4vw, 14px); line-height: 1.15; white-space: normal; overflow-wrap: break-word; }
          .sheet-kpi-grid.cols-4 .sheet-mini-sub { font-size: clamp(8.8px, 2.4vw, 10px); line-height: 1.2; white-space: normal; overflow-wrap: break-word; }
          .sheet-mini-kpi { background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); border-radius: 18px; padding: 11px 13px; display: flex; flex-direction: column; gap: 3px; }
          .sheet-mini-val { font-size: 17px; font-weight: 700; font-variant-numeric: tabular-nums; }
          .sheet-mini-sub { font-size: 11px; color: var(--ev-muted); }
          .td-road-strip-wrap { margin-top: 2px; display: flex; flex-direction: column; gap: 6px; }
          .td-road-strip { width: 100%; display: block; line-height: 0; }
          .td-road-svg { width: 100%; height: auto; display: block; }
          .td-road-km-line { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 10px; padding: 0 1.5%; font-size: 11.5px; color: var(--ev-muted); font-variant-numeric: tabular-nums; }
          .td-road-km-item { display: inline-flex; align-items: center; gap: 5px; font-weight: 600; color: var(--ev-text); }
          .td-road-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
          .td-elev-wrap { margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--ev-tile-border); display: flex; flex-direction: column; gap: 4px; }
          .td-elev-adj { font-size: 11.5px; font-weight: 700; color: #38bdf8; }
          .speed-qual-pill { display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 700; }
          .speed-qual-pill.good { background: color-mix(in srgb, var(--ev-accent) 16%, transparent); color: var(--ev-accent-fg); }
          .speed-qual-pill.warn { background: rgba(56, 189, 248, 0.14); color: #38bdf8; }
          .speed-qual-pill.low { background: rgba(245, 158, 11, 0.15); color: #f59e0b; }
          .opt-dc-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; padding: 8px 10px; border-radius: 12px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); margin-top: 6px; }
          .opt-bars { display: flex; flex-direction: column; gap: 6px; margin-top: 8px; }
          .opt-bar-row { display: grid; grid-template-columns: 34px 1fr 56px 34px; align-items: center; gap: 7px; font-size: 11.5px; font-variant-numeric: tabular-nums; padding: 3px 6px; border-radius: 8px; }
          .opt-bar-row.is-best { background: color-mix(in srgb, var(--ev-accent) 12%, transparent); font-weight: 700; }
          .opt-bar-spd { font-weight: 700; color: var(--ev-text); text-align: right; }
          .opt-bar-track { height: 10px; border-radius: 999px; background: var(--ev-tile-border); overflow: hidden; display: flex; }
          .opt-bar-drive { height: 100%; background: var(--ev-accent); }
          .opt-bar-chg { height: 100%; background: #f59e0b; }
          .opt-bar-time { text-align: right; color: var(--ev-text); font-weight: 600; }
          .opt-bar-stops { text-align: right; color: var(--ev-muted); font-size: 10.5px; }
          .merge-toolbar { display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; border-radius: 14px; background: color-mix(in srgb, var(--ev-accent) 10%, var(--ev-tile-bg)); border: 1px solid color-mix(in srgb, var(--ev-accent) 32%, transparent); }
          .merge-toolbar-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
          .merge-toggle-btn { display: inline-flex; align-items: center; gap: 5px; padding: 5px 10px; border-radius: 999px; border: 1px solid var(--ev-tile-border); background: var(--ev-tile-bg); color: var(--ev-text); font-size: 11.5px; font-weight: 700; cursor: pointer; }
          .merge-toggle-btn.active { background: var(--ev-accent); color: var(--ev-accent-text); border-color: transparent; }
          .merge-confirm-btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 8px 12px; border-radius: 11px; border: none; background: var(--ev-accent); color: var(--ev-accent-text); font-size: 12px; font-weight: 700; cursor: pointer; }
          .merge-confirm-btn:disabled { opacity: 0.45; cursor: not-allowed; }
          .trip-row.merge-sel, .charge-row.merge-sel { border-color: var(--ev-accent) !important; background: color-mix(in srgb, var(--ev-accent) 12%, var(--ev-tile-bg)) !important; }
          .merge-check { width: 20px; height: 20px; border-radius: 6px; border: 1.5px solid var(--ev-muted); display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; font-size: 13px; font-weight: 800; }
          .trip-row.merge-sel .merge-check, .charge-row.merge-sel .merge-check { background: var(--ev-accent); border-color: var(--ev-accent); color: var(--ev-accent-text); }
          .eff-mini-badge {
            display: inline-flex; align-items: center; justify-content: center;
            min-width: 22px; height: 17px; padding: 0 5px; margin-left: 5px;
            border-radius: 999px; border: 1px solid currentColor;
            font-size: 10px; font-weight: 800; font-variant-numeric: tabular-nums;
            vertical-align: middle; line-height: 1;
          }
          .eff-score-head { display: flex; align-items: center; gap: 12px; }
          .eff-score-ring {
            width: 46px; height: 46px; flex: 0 0 46px; border-radius: 50%;
            border: 3px solid var(--ev-accent); display: flex; align-items: center; justify-content: center;
            font-size: 17px; font-weight: 800; font-variant-numeric: tabular-nums;
            background: color-mix(in srgb, var(--ev-accent) 8%, var(--ev-bg));
          }
          .eff-ctx-row { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; }
          .eff-ctx-pill {
            display: inline-flex; align-items: center; gap: 4px; padding: 2px 8px;
            border-radius: 999px; font-size: 10.5px; font-weight: 600;
            background: var(--ev-bg); border: 1px solid var(--ev-border); color: var(--ev-muted);
          }
          .eff-traffic-dot {
            display: inline-block; width: 7px; height: 7px; border-radius: 50%;
            margin-right: 5px; vertical-align: middle; flex-shrink: 0;
          }
          .eff-traffic-dot.green { background: #34E887; box-shadow: 0 0 6px rgba(52,232,135,0.55); }
          .eff-traffic-dot.yellow { background: #f59e0b; box-shadow: 0 0 6px rgba(245,158,11,0.45); }
          .eff-traffic-dot.red { background: #ef4444; box-shadow: 0 0 6px rgba(239,68,68,0.45); }
          .eff-ctx-pill.clickable { cursor: pointer; transition: border-color .15s, background .15s; }
          .eff-ctx-pill.clickable:hover { border-color: var(--ev-accent); color: var(--ev-text); }
          .eff-wt-bar {
            display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
            margin-top: 10px; padding-top: 9px; border-top: 1px solid var(--ev-border);
          }
          .eff-wt-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
          .eff-wt-retro-box {
            margin-top: 8px; padding: 9px 10px; border-radius: 11px;
            background: var(--ev-bg); border: 1px solid var(--ev-border);
            display: flex; flex-direction: column; gap: 7px;
          }
          .eff-wt-retro-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
          .eff-wt-retro-field { display: flex; flex-direction: column; gap: 2px; flex: 1; min-width: 112px; }
          .eff-wt-retro-lbl { font-size: 10px; font-weight: 600; color: var(--ev-muted); }
          .eff-tips-list { display: flex; flex-direction: column; gap: 6px; margin-top: 9px; padding-top: 9px; border-top: 1px solid var(--ev-border); }
          .eff-tip-item {
            padding: 7px 9px; border-radius: 10px;
            background: var(--ev-bg); border: 1px solid var(--ev-border);
            border-left: 3px solid var(--ev-accent);
          }
          .eff-tip-item.kind-speed_cap { border-left-color: #f59e0b; }
          .eff-tip-item.kind-time_balance { border-left-color: #38bdf8; }
          .eff-tip-item.kind-smoothness { border-left-color: #38bdf8; }
          .eff-tip-item.kind-great_efficiency { border-left-color: #34E887; }
          .eff-tip-item.kind-consumption_gap { border-left-color: #f59e0b; }
          .eff-tip-item.kind-speed_ok { border-left-color: var(--ev-muted); }
          .st-usage-bento {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 10px;
            align-items: stretch;
          }
          .st-bento-tile {
            background: var(--ev-tile-bg);
            border: 1px solid var(--ev-tile-border);
            border-radius: 18px;
            padding: 11px 13px;
            display: flex;
            flex-direction: column;
            gap: 3px;
            min-width: 0;
            box-sizing: border-box;
            text-align: left;
            font-family: inherit;
            color: var(--ev-text);
          }
          .st-bento-btn {
            cursor: pointer;
            width: 100%;
            transition: border-color 0.16s, background 0.16s;
          }
          .st-bento-btn:hover {
            border-color: color-mix(in srgb, var(--ev-accent) 48%, var(--ev-tile-border));
            background: var(--ev-tile-hover);
          }
          .st-bento-btn.is-expanded {
            border-color: color-mix(in srgb, var(--ev-accent) 62%, var(--ev-tile-border));
            background: color-mix(in srgb, var(--ev-accent) 7%, var(--ev-tile-bg));
          }
          .st-bento-span2 {
            grid-column: 1 / -1;
          }
          .st-compact-bar {
            display: flex; align-items: center; justify-content: space-between; gap: 8px;
            width: 100%; padding: 9px 12px; border-radius: 15px;
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
            color: var(--ev-text); font-family: inherit; text-align: left; cursor: pointer;
            box-sizing: border-box; transition: border-color 0.16s, background 0.16s;
          }
          .st-compact-bar:hover {
            border-color: color-mix(in srgb, var(--ev-accent) 48%, var(--ev-tile-border));
            background: var(--ev-tile-hover);
          }
          #sheet-stats .cal-grid { gap: 3px; }
          #sheet-stats .cal-day { min-height: 33px; padding: 3px 2px; border-radius: 9px; }
          #sheet-stats .cal-wrap, #sheet-stats #trip-cal-wrap { padding: 10px 12px; gap: 6px; }
          #sheet-climate .temp-stepper { padding: 4px 0; }
          #sheet-climate .comfort-btn { padding: 8px 10px; }
          #sheet-trip-detail #td-profile-chart svg { width: 100%; height: auto; display: block; }
          #sheet-trip-detail .trip-map-box { height: 158px; }
          .st-footer-bar-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 10px;
          }
          .st-footer-bar-grid .st-compact-bar {
            flex-direction: column;
            align-items: flex-start;
            gap: 3px;
            padding: 9px 11px;
          }
          .st-compact-bar-head {
            display: flex;
            align-items: center;
            justify-content: space-between;
            width: 100%;
            gap: 6px;
          }
          .cc-edit-lbl {
            font-size: 9.5px;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: var(--ev-muted);
          }
          .sheet-header-actions { display: inline-flex; align-items: center; gap: 6px; flex-shrink: 0; }
          .sheet-head-ico-btn {
            width: 34px; height: 34px; border-radius: 999px; border: 1px solid var(--ev-border);
            background: var(--ev-tile-bg); color: var(--ev-muted); display: inline-flex;
            align-items: center; justify-content: center; cursor: pointer;
            transition: border-color 0.15s, color 0.15s, background 0.15s;
          }
          .sheet-head-ico-btn:hover { color: var(--ev-text); border-color: var(--ev-accent); background: var(--ev-tile-hover); }
          .sheet-head-ico-btn ha-icon { --mdc-icon-size: 17px; }
          .st-compact-bar.is-slim { padding: 7px 11px; border-radius: 13px; }
          .td-action-row { display: flex; gap: 8px; flex-wrap: nowrap; }
          .td-action-row > button { flex: 1 1 0; min-width: 0; padding: 9px 10px; font-size: 12px; }
          .td-savings-teaser {
            font-size: 10.5px; font-weight: 700; line-height: 1.25; color: var(--ev-accent-fg);
            white-space: normal; overflow-wrap: break-word; margin-top: auto;
          }
          .td-savings-teaser.is-warn { color: #f59e0b; }
          .td-savings-teaser.is-muted { color: var(--ev-muted); font-weight: 600; }`;
  }
};
