export const DomStyles4Mixin = (Base) => class extends Base {
  _domStylesPart4() {
    return `          .abo-del-btn {
            width: 28px; height: 28px; border-radius: 9px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-muted); display: inline-flex;
            align-items: center; justify-content: center; cursor: pointer;
          }
          .abo-del-btn:hover { color: #ef4444; border-color: rgba(239, 68, 68, 0.35); }
          .abo-del-btn ha-icon { --mdc-icon-size: 15px; }
          .abo-del-confirm {
            padding: 5px 8px; border-radius: 9px; border: none; background: #ef4444; color: #ffffff;
            font-size: 11px; font-weight: 700; cursor: pointer;
          }
          .abo-form-box {
            display: flex; flex-direction: column; gap: 8px; padding-top: 9px; border-top: 1px solid var(--ev-tile-border);
          }
          .abo-add-form { display: grid; grid-template-columns: 1.3fr 0.9fr auto; gap: 7px; align-items: center; }
          .abo-dates-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
          .abo-date-field { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
          .abo-date-lbl { font-size: 10.5px; font-weight: 600; color: var(--ev-muted); }
          input[type="date"].ev-date {
            width: 100%; padding: 7px 9px; border-radius: 11px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); font: inherit; font-size: 12px; font-weight: 600;
            box-sizing: border-box; font-variant-numeric: tabular-nums;
          }
          .abo-once-end {
            width: 100%; padding: 7px 9px; border-radius: 11px; border: 1px dashed var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-muted); font-size: 12px; font-weight: 700;
            box-sizing: border-box; font-variant-numeric: tabular-nums;
          }
          .abo-preview {
            font-size: 11px; font-weight: 600; color: var(--ev-accent-fg);
            background: var(--ev-accent-soft); border-radius: 10px; padding: 6px 10px;
            font-variant-numeric: tabular-nums;
          }
          .abo-note { font-size: 10.5px; color: var(--ev-muted); line-height: 1.35; }

          .switch-pill {
            position: relative; width: 48px; height: 28px; border-radius: 999px; border: none;
            background: var(--ev-track-light); cursor: pointer; transition: background 0.2s ease; flex-shrink: 0;
          }
          .switch-pill::after {
            content: ""; position: absolute; top: 3px; left: 3px; width: 22px; height: 22px; border-radius: 50%;
            background: #ffffff; box-shadow: 0 2px 5px rgba(0, 0, 0, 0.25); transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1);
          }
          .switch-pill.on { background: var(--ev-accent); }
          .switch-pill.on-climate { background: var(--ev-climate); }
          .switch-pill.on::after, .switch-pill.on-climate::after { transform: translateX(20px); }

          input[type="time"].ev-time {
            padding: 8px 12px; border-radius: 12px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); font: inherit; font-size: 14px; font-weight: 700; font-variant-numeric: tabular-nums;
          }

          .sheet-hint { font-size: 12px; line-height: 1.45; color: var(--ev-muted); background: var(--ev-tile-bg); border: 1px dashed var(--ev-border); border-radius: 16px; padding: 11px 14px; }
          .sheet-link { display: inline-flex; align-items: center; justify-content: center; gap: 6px; background: transparent; border: none; color: var(--ev-muted); font-size: 12px; font-weight: 600; padding: 4px; cursor: pointer; margin: 0 auto; }
          .sheet-link:hover { color: var(--ev-text); }
          .sheet-link ha-icon { --mdc-icon-size: 15px; }

          @keyframes chargeShimmer { 0% { transform: translateX(-100%); } 100% { transform: translateX(100%); } }
          @keyframes auraBreath { 0%, 100% { transform: scale(1.04); } 50% { transform: scale(1.14); } }
          @keyframes pillGlow {
            0%, 100% { box-shadow: 0 0 10px color-mix(in srgb, var(--ev-accent) 35%, transparent); }
            50%      { box-shadow: 0 0 22px color-mix(in srgb, var(--ev-accent) 65%, transparent); }
          }
          @keyframes spinSlow { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
          @keyframes sheetSlideUp { from { transform: translateY(100%); opacity: 0.6; } to { transform: translateY(0); opacity: 1; } }
          @keyframes modalPop { from { transform: translateY(12px); opacity: 0; } to { transform: translateY(0); opacity: 1; } }

          /* Native Motion (Slide + Fade, Sliding Pills, Chart Draw — Zero Zoom!) */
          @keyframes evMotionReveal {
            0% { opacity: 0; transform: translateY(14px); }
            100% { opacity: 1; transform: translateY(0); }
          }
          @keyframes evBarGrowY {
            from { transform: scaleY(0.06); opacity: 0.25; }
            to   { transform: scaleY(1); opacity: 1; }
          }
          @keyframes evBarGrowX {
            from { transform: scaleX(0.05); }
            to   { transform: scaleX(1); }
          }
          @keyframes evStrokeDraw {
            from { stroke-dashoffset: var(--ev-path-len, 600); }
            to   { stroke-dashoffset: 0; }
          }
          @keyframes evDonutPop {
            from { opacity: 0; transform: rotate(-18deg); }
            to   { opacity: 1; transform: rotate(0deg); }
          }
          .ev-m-reveal {
            animation: evMotionReveal 420ms cubic-bezier(0.22, 1, 0.36, 1) both;
            animation-delay: var(--ev-stagger, 0ms);
            will-change: transform, opacity;
          }
          .ev-m-bar-y {
            transform-box: fill-box;
            transform-origin: bottom center;
            animation: evBarGrowY 480ms cubic-bezier(0.22, 1, 0.36, 1) both;
            animation-delay: var(--ev-stagger, 0ms);
          }
          .ev-m-bar-x {
            transform-origin: left center;
            animation: evBarGrowX 480ms cubic-bezier(0.22, 1, 0.36, 1) both;
            animation-delay: var(--ev-stagger, 0ms);
          }
          .ev-m-stroke {
            stroke-dasharray: var(--ev-path-len, 600);
            animation: evStrokeDraw 620ms cubic-bezier(0.22, 1, 0.36, 1) both;
          }
          .ev-m-donut {
            transform-origin: center center;
            animation: evDonutPop 520ms cubic-bezier(0.22, 1, 0.36, 1) both;
          }
          .seg-tabs,
          .mini-toggle {
            position: relative;
          }
          .seg-tabs.has-slide-pill,
          .mini-toggle.has-slide-pill {
            position: relative;
            isolation: isolate;
          }
          .seg-tabs.has-slide-pill .seg-tab,
          .mini-toggle.has-slide-pill .mini-pill {
            position: relative;
            z-index: 2;
            transition: color 280ms cubic-bezier(0.22, 1, 0.36, 1);
          }
          .seg-tabs.has-slide-pill .seg-tab.active,
          .mini-toggle.has-slide-pill .mini-pill.active {
            background: transparent;
          }
          .ev-slide-pill {
            position: absolute;
            top: 0; left: 0;
            z-index: 1;
            pointer-events: none;
            background: var(--ev-accent);
            border-radius: 12px;
            box-shadow: 0 4px 12px color-mix(in srgb, var(--ev-accent) 30%, transparent);
            transition:
              transform 280ms cubic-bezier(0.22, 1, 0.36, 1),
              width 280ms cubic-bezier(0.22, 1, 0.36, 1),
              height 280ms cubic-bezier(0.22, 1, 0.36, 1);
            will-change: transform, width;
          }
          .mini-toggle.has-slide-pill .ev-slide-pill {
            border-radius: 9px;
          }
          .ev-ico-inline {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            --mdc-icon-size: 1.08em;
            width: 1.08em;
            height: 1.08em;
            vertical-align: -0.17em;
            margin-right: 3px;
            flex-shrink: 0;
          }
          .ev-ico-inline.tone-accent  { color: var(--ev-accent-fg); }
          .ev-ico-inline.tone-climate { color: var(--ev-climate); }
          .ev-ico-inline.tone-warn    { color: var(--ev-plugged-fg); }
          .ev-ico-inline.tone-muted   { color: var(--ev-muted); }
          @media (prefers-reduced-motion: reduce) {
            .ev-m-reveal, .ev-m-bar-y, .ev-m-bar-x, .ev-m-stroke, .ev-m-donut { animation: none !important; }
            .ev-slide-pill { transition: none !important; }
          }
          @keyframes backdropFade { from { opacity: 0; } to { opacity: 1; } }
        
          .ev-card-ver-badge {
            position: absolute;
            right: 12px;
            bottom: 8px;
            font-size: 9.5px;
            font-weight: 600;
            letter-spacing: 0.02em;
            color: var(--ev-muted);
            opacity: 0.65;
            pointer-events: auto;
            border: none;
            background: transparent;
            padding: 2px 5px;
            border-radius: 6px;
            cursor: pointer;
            font-family: inherit;
            line-height: 1.2;
            user-select: none;
            z-index: 2;
          }
          .ev-card-ver-badge:hover {
            opacity: 0.95;
            color: var(--ev-text);
          }
          .sheet-header-actions {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            flex-shrink: 0;
          }
          .share-ctrl-row {
            display: flex;
            align-items: center;
            gap: 6px;
            flex-wrap: wrap;
          }
          .share-toggle-chip {
            display: inline-flex;
            align-items: center;
            gap: 5px;
            padding: 6px 10px;
            border-radius: 999px;
            border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg);
            color: var(--ev-muted);
            font-size: 11px;
            font-weight: 700;
            cursor: pointer;
            transition: background 0.16s ease, color 0.16s ease, border-color 0.16s ease;
          }
          .share-toggle-chip ha-icon { --mdc-icon-size: 14px; }
          .share-toggle-chip.active {
            background: var(--ev-accent-soft);
            border-color: var(--ev-accent);
            color: var(--ev-accent-fg);
          }
          .share-preview-frame {
            border-radius: 16px;
            overflow: hidden;
            background: #0b111b;
            border: 1px solid var(--ev-tile-border);
            display: flex;
            align-items: center;
            justify-content: center;
            max-height: 54vh;
          }
          .share-preview-frame svg {
            width: 100%;
            height: auto;
            max-height: 54vh;
            display: block;
          }
          .share-action-row {
            display: flex;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;
          }
          .share-action-btn {
            flex: 1 1 110px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            padding: 9px 12px;
            border-radius: 12px;
            border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg);
            color: var(--ev-text);
            font-size: 12px;
            font-weight: 700;
            cursor: pointer;
            text-decoration: none;
            box-sizing: border-box;
          }
          .share-action-btn ha-icon { --mdc-icon-size: 16px; }
          .share-action-btn.primary {
            background: var(--ev-accent);
            border-color: var(--ev-accent);
            color: var(--ev-accent-text);
          }
          .share-action-btn:hover { filter: brightness(0.96); }
          .cat-exp-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
          }
          .cat-exp-pill {
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 4px 8px;
            border-radius: 999px;
            font-size: 10.5px;
            font-weight: 700;
            background: var(--ev-bg);
            border: 1px solid var(--ev-tile-border);
            color: var(--ev-text);
            font-variant-numeric: tabular-nums;
          }
          .cat-exp-pill.is-privacy {
            background: var(--ev-accent-soft);
            border-color: rgba(52, 232, 135, 0.35);
            color: var(--ev-accent-fg);
          }
          .cat-exp-curve-box {
            border-radius: 12px;
            padding: 8px 10px;
            background: var(--ev-bg);
            border: 1px solid var(--ev-tile-border);
          }
          .cat-exp-pre {
            margin: 0;
            max-height: 170px;
            overflow: auto;
            padding: 10px 12px;
            border-radius: 12px;
            background: var(--ev-bg);
            border: 1px solid var(--ev-tile-border);
            font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
            font-size: 10.5px;
            line-height: 1.42;
            color: var(--ev-text);
            white-space: pre;
            user-select: all;
          }
          .fr-card {
            display: flex;
            flex-direction: column;
            gap: 8px;
          }
          .fr-list {
            display: flex;
            flex-direction: column;
            gap: 6px;
          }
          .fr-row {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 8px 10px;
            border-radius: 12px;
            background: var(--ev-bg);
            border: 1px solid var(--ev-tile-border);
          }
          .fr-row.is-self {
            border-color: var(--ev-accent);
            background: color-mix(in srgb, var(--ev-accent) 9%, var(--ev-bg));
          }
          .fr-rank {
            width: 22px;
            height: 22px;
            border-radius: 999px;
            background: var(--ev-tile-bg);
            border: 1px solid var(--ev-tile-border);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 11px;
            font-weight: 800;
            color: var(--ev-text);
            flex-shrink: 0;
            font-variant-numeric: tabular-nums;
          }
          .fr-row.is-self .fr-rank {
            background: var(--ev-accent);
            border-color: var(--ev-accent);
            color: var(--ev-accent-text);
          }
          .fr-main { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 1px; }
          .fr-name-line {
            display: flex;
            align-items: center;
            gap: 5px;
            font-size: 12px;
            font-weight: 700;
            color: var(--ev-text);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
          }
          .fr-sub-line {
            font-size: 10px;
            color: var(--ev-muted);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            font-variant-numeric: tabular-nums;
          }
          .fr-metrics {
            display: flex;
            flex-direction: column;
            align-items: flex-end;
            gap: 2px;
            flex-shrink: 0;
            font-variant-numeric: tabular-nums;
          }
          .fr-score-pill {
            font-size: 11px;
            font-weight: 800;
            padding: 2px 7px;
            border-radius: 999px;
            background: var(--ev-tile-bg);
            border: 1px solid var(--ev-tile-border);
          }
          .fr-src-badge {
            font-size: 9px;
            font-weight: 700;
            text-transform: uppercase;
            padding: 1px 5px;
            border-radius: 6px;
            background: var(--ev-tile-bg);
            color: var(--ev-muted);
          }
          .fr-webhook-box {
            padding: 8px 10px;
            border-radius: 12px;
            background: var(--ev-bg);
            border: 1px solid var(--ev-tile-border);
            display: flex;
            align-items: center;
            gap: 8px;
          }
          .fr-webhook-code {
            flex: 1;
            min-width: 0;
            font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
            font-size: 10.5px;
            color: var(--ev-text);
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
          }
          .fr-import-area {
            width: 100%;
            min-height: 62px;
            padding: 8px 10px;
            border-radius: 11px;
            border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg);
            color: var(--ev-text);
            font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
            font-size: 10.5px;
            box-sizing: border-box;
            resize: vertical;
          }

          /* Stageshow Craft Layer: concentric geometry, specular hairline, optical alignment, crisp 8px bars */
          .ev-root {
            --ss-ease-travel: cubic-bezier(0.45, 0, 0.1, 1);
            --ss-ease-arrive: cubic-bezier(0.25, 0.8, 0.25, 1);
            --ev-radius: var(--ev-cockpit-radius, 24px);
            --ev-tile-radius: var(--ev-cockpit-tile-radius, 14px);
            --ev-bg: var(--ev-cockpit-bg, #f1f3f6);
            --ev-sheet-bg: var(--ev-cockpit-sheet-bg, #f1f3f6);
            --ev-tile-bg: var(--ev-cockpit-tile-bg, #ffffff);
            --ev-tile-hover: var(--ev-cockpit-tile-hover, #f8fafc);
            --ev-text: var(--ev-cockpit-text, #0f172a);
            --ev-muted: var(--ev-cockpit-muted, #64748b);
            --ev-accent-fg: color-mix(in srgb, var(--ev-accent) 64%, #062816);
            --ev-accent-soft: color-mix(in srgb, var(--ev-accent) 16%, transparent);
            --ev-border: var(--ev-cockpit-border, rgba(15, 23, 42, 0.068));
            --ev-tile-border: var(--ev-cockpit-tile-border, rgba(15, 23, 42, 0.068));
            --ev-track: var(--ev-cockpit-track, rgba(15, 23, 42, 0.085));
            --ev-shadow: var(--ev-cockpit-shadow, 0 1px 2px rgba(15, 23, 42, 0.04), 0 14px 36px rgba(15, 23, 42, 0.07));
            --ev-aura-idle: 0.06;
            --ev-aura-charge: 0.18;
            -webkit-font-smoothing: antialiased;
          }
          :host([data-theme="dark"]) .ev-root,
          .ev-root.is-dark {
            --ev-bg: var(--ev-cockpit-bg-dark, #0e1014);
            --ev-sheet-bg: var(--ev-cockpit-sheet-bg-dark, #111419);
            --ev-tile-bg: var(--ev-cockpit-tile-bg-dark, #171a20);
            --ev-tile-hover: var(--ev-cockpit-tile-hover-dark, #1f242d);
            --ev-text: var(--ev-cockpit-text-dark, #f8fafc);
            --ev-muted: var(--ev-cockpit-muted-dark, #8b95a5);
            --ev-accent-fg: var(--ev-accent);
            --ev-accent-soft: color-mix(in srgb, var(--ev-accent) 14%, transparent);
            --ev-border: var(--ev-cockpit-border-dark, rgba(255, 255, 255, 0.072));
            --ev-tile-border: var(--ev-cockpit-tile-border-dark, rgba(255, 255, 255, 0.072));
            --ev-track: var(--ev-cockpit-track-dark, rgba(255, 255, 255, 0.09));
            --ev-shadow: var(--ev-cockpit-shadow-dark, 0 20px 44px rgba(0, 0, 0, 0.44), inset 0 1px 0 rgba(255, 255, 255, 0.065));
            --ev-aura-idle: 0.08;
            --ev-aura-charge: 0.22;
          }
          .card { padding: 15px 15px 23px 15px; }
          .tiles-grid { --ev-gap: 9px; gap: 9px; }
          .ev-card-ver-badge { right: 19px; bottom: 5px; font-size: 9px; letter-spacing: 0.03em; opacity: 0.38; }
          .tile-battery, .kpi-tile, .action-btn, .loc-card, .sheet-card, .sheet-mini-kpi {
            border-radius: var(--ev-tile-radius);
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04), 0 3px 10px rgba(15, 23, 42, 0.025);
            transition: background 0.16s var(--ss-ease-travel), border-color 0.16s var(--ss-ease-travel), transform 0.12s var(--ss-ease-travel), box-shadow 0.18s var(--ss-ease-travel);
          }
          .ev-root.is-dark .tile-battery,
          .ev-root.is-dark .kpi-tile,
          .ev-root.is-dark .action-btn,
          .ev-root.is-dark .loc-card,
          .ev-root.is-dark .sheet-card,
          .ev-root.is-dark .sheet-mini-kpi {
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.065), 0 1px 2px rgba(0, 0, 0, 0.22);
          }
          .tile-battery, .kpi-tile { padding: 12px 14px; }
          .clickable:active { transform: scale(0.985); }
          .icon-badge { width: 28px; height: 28px; border-radius: 9px; flex: none; }
          .icon-badge ha-icon { --mdc-icon-size: 15px; }
          .car-title { font-size: 20px; font-weight: 700; letter-spacing: -0.03em; line-height: 1.12; }
          .car-subtitle { font-size: 12px; font-weight: 500; line-height: 1.3; margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .soc-big { font-size: 28px; font-weight: 700; letter-spacing: -0.04em; line-height: 1.0; font-variant-numeric: tabular-nums; white-space: nowrap; }
          .soc-big span { font-size: 13px; font-weight: 600; opacity: 0.62; margin-left: 2px; }
          .range-inline { font-size: 16px; font-weight: 700; letter-spacing: -0.02em; white-space: nowrap; }
          .kpi-value { letter-spacing: -0.03em; white-space: nowrap; }
          .kpi-unit { white-space: nowrap; font-weight: 500; }
          .action-sub { font-size: 10.5px; line-height: 1.22; white-space: normal; overflow-wrap: break-word; }
          .action-btn { padding: 10px 11px; gap: 6px; }
          .action-left { gap: 8px; }
          .battery-foot { font-size: 11px; padding-top: 7px; white-space: nowrap; }
          .status-pill, .odo-pill, .route-pill, .kpi-pill-tag, .seg-tab { text-box: trim-both cap alphabetic; }
          .status-pill { padding: 7px 12px; font-size: 11.5px; font-weight: 600; letter-spacing: -0.01em; white-space: nowrap; }
          .pill-charging { box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.34), 0 4px 14px color-mix(in srgb, var(--ev-accent) 26%, transparent); }
          .route-pill { padding: 9px 14px; font-weight: 700; letter-spacing: -0.01em; box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.32), 0 2px 8px color-mix(in srgb, var(--ev-accent) 20%, transparent); transition: filter 0.15s ease, transform 0.12s ease; }
          .route-pill:hover { filter: brightness(0.94); }
          .odo-pill { padding: 5px 11px; font-size: 11px; box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.065); }
          .bar-track { height: 8px; border-radius: 999px; }
          .bar-fill { transition: width 0.55s var(--ss-ease-arrive); }
          .bar-mark-80 { width: 2px; opacity: 0.9; }
          .sheet-kpi-grid.cols-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
          .sheet-kpi-grid.cols-4 .sheet-mini-kpi { padding: 10px 12px; border-radius: 14px; }
          .sheet-kpi-grid.cols-4 .sheet-kicker { font-size: 10px; letter-spacing: 0.05em; white-space: nowrap; }
          .sheet-kpi-grid.cols-4 .sheet-mini-val { font-size: 16px; letter-spacing: -0.025em; white-space: nowrap; }
          .sheet-kpi-grid.cols-4 .sheet-mini-sub { font-size: 10.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          #sh-charge-kpi-grid.cols-4 { grid-template-columns: repeat(4, minmax(0, 1fr)) !important; gap: 6px !important; }
          #sh-charge-kpi-grid.cols-4 .sheet-mini-kpi { padding: 8px 6px !important; border-radius: 13px !important; min-width: 0; }
          #sh-charge-kpi-grid.cols-4 .sheet-kicker { font-size: clamp(8.5px, 2.2vw, 9.5px) !important; letter-spacing: 0.02em !important; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          #sh-charge-kpi-grid.cols-4 .sheet-mini-val { font-size: clamp(11.5px, 3.2vw, 13.5px) !important; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          #sh-charge-kpi-grid.cols-4 .sheet-mini-sub { font-size: clamp(8.5px, 2.2vw, 9.5px) !important; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .cp-status-banner { display: flex; align-items: center; gap: 8px; padding: 9px 12px; border-radius: 14px; border: 1px solid var(--ev-tile-border); background: var(--ev-tile-bg); font-size: 12px; font-weight: 600; color: var(--ev-text); line-height: 1.32; --mdc-icon-size: 16px; }
          .cp-status-banner.is-active { border-color: color-mix(in srgb, var(--ev-accent) 42%, transparent); background: color-mix(in srgb, var(--ev-accent) 10%, var(--ev-tile-bg)); }
          .cp-status-banner.is-warn { border-color: color-mix(in srgb, #f59e0b 48%, transparent); background: color-mix(in srgb, #f59e0b 11%, var(--ev-tile-bg)); }
          .cp-dep-lbl { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 600; color: var(--ev-text); --mdc-icon-size: 16px; }
          .cp-quick-row { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; padding-top: 2px; }
          .cp-quick-row .split-pill { display: inline-flex; align-items: center; gap: 5px; --mdc-icon-size: 13px; }
          .cp-rec-pill { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 700; padding: 4px 10px; border-radius: 999px; background: color-mix(in srgb, var(--ev-accent) 13%, var(--ev-bg)); border: 1px solid color-mix(in srgb, var(--ev-accent) 32%, transparent); color: var(--ev-text); --mdc-icon-size: 13px; }
          .cp-adv-details { border-top: 1px dashed var(--ev-tile-border); padding-top: 9px; margin-top: 2px; }
          .cp-adv-summary { list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 11.5px; font-weight: 700; color: var(--ev-muted); }
          .cp-adv-summary::-webkit-details-marker { display: none; }
          .cp-adv-title { display: inline-flex; align-items: center; gap: 6px; --mdc-icon-size: 14px; }
          .cp-adv-meta { font-size: 11px; font-weight: 600; color: var(--ev-muted); opacity: 0.9; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .cp-ctrl-stack { display: flex; flex-direction: column; gap: 10px; }
          .cp-sub-log { margin-top: 4px; padding-top: 8px; border-top: 1px dashed var(--ev-tile-border); }
          .cc-addr-link { display: inline-flex; align-items: center; gap: 4px; margin: 2px 0 3px 0; padding: 0; border: none; background: transparent; color: var(--ev-accent-fg); font-family: inherit; font-size: 12px; font-weight: 600; text-align: left; cursor: pointer; --mdc-icon-size: 13px; max-width: 100%; }
          .cc-addr-link span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-decoration: underline; text-decoration-color: color-mix(in srgb, var(--ev-accent-fg) 45%, transparent); text-underline-offset: 2px; }
          .cc-addr-link:hover { opacity: 0.82; }
          .seg-tabs { padding: 3px; border-radius: 14px; }
          .seg-tab { border-radius: 11px; padding: 8px 10px; font-size: 12px; }
          .clim-tab-dot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; margin-left: 5px; vertical-align: middle; background: var(--ev-climate); }
          .clim-tab-dot.is-camp { background: var(--ev-accent); }
          .clim-hero-card { gap: 12px; }
          .clim-hero-card.is-climate-active { border-color: color-mix(in srgb, var(--ev-climate) 48%, transparent); background: color-mix(in srgb, var(--ev-climate) 7%, var(--ev-tile-bg)); }
          .clim-camp-banner { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 9px 11px; border-radius: 12px; border: 1px solid color-mix(in srgb, var(--ev-accent) 42%, transparent); background: color-mix(in srgb, var(--ev-accent) 12%, var(--ev-bg)); color: var(--ev-text); font: inherit; font-size: 12px; font-weight: 700; cursor: pointer; box-sizing: border-box; text-align: left; }
          .clim-camp-banner-left { display: inline-flex; align-items: center; gap: 7px; min-width: 0; color: var(--ev-accent-fg); --mdc-icon-size: 16px; }
          .clim-camp-banner-left span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .clim-camp-banner-act { display: inline-flex; align-items: center; gap: 2px; font-size: 11px; color: var(--ev-muted); flex-shrink: 0; --mdc-icon-size: 15px; }
          .clim-live-banner { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; padding: 8px 10px; border-radius: 12px; border: 1px solid color-mix(in srgb, var(--ev-climate) 35%, transparent); background: color-mix(in srgb, var(--ev-climate) 10%, var(--ev-bg)); }
          .clim-live-main { display: inline-flex; align-items: center; gap: 6px; min-width: 0; font-size: 12px; font-weight: 700; color: var(--ev-climate); --mdc-icon-size: 15px; }
          .clim-live-main ha-icon { animation: spinSlow 2.6s linear infinite; flex-shrink: 0; }
          .clim-live-actions { display: inline-flex; align-items: center; gap: 5px; margin-left: auto; flex-shrink: 0; }
          .clim-ext-btn { padding: 4px 8px; border-radius: 8px; border: 1px solid color-mix(in srgb, var(--ev-climate) 35%, transparent); background: var(--ev-tile-bg); color: var(--ev-text); font: inherit; font-size: 11px; font-weight: 700; cursor: pointer; font-variant-numeric: tabular-nums; }
          .clim-ext-btn:hover { border-color: var(--ev-climate); }
          .clim-clear-btn { width: 24px; height: 24px; border-radius: 8px; border: 1px solid var(--ev-tile-border); background: var(--ev-tile-bg); color: var(--ev-muted); display: inline-flex; align-items: center; justify-content: center; padding: 0; cursor: pointer; --mdc-icon-size: 14px; }
          .clim-clear-btn:hover { color: var(--ev-text); border-color: var(--ev-climate); }
          .clim-temp-section { display: flex; flex-direction: column; gap: 8px; }
          .clim-rt-section { padding-top: 10px; border-top: 1px solid var(--ev-tile-border); display: flex; flex-direction: column; gap: 8px; }
          .clim-until-toggle { display: inline-flex; align-items: center; gap: 4px; padding: 4px 9px; border-radius: 999px; border: 1px solid var(--ev-tile-border); background: var(--ev-bg); color: var(--ev-muted); font: inherit; font-size: 11px; font-weight: 700; cursor: pointer; --mdc-icon-size: 13px; }
          .clim-until-toggle.active { color: var(--ev-climate); border-color: color-mix(in srgb, var(--ev-climate) 45%, transparent); background: color-mix(in srgb, var(--ev-climate) 11%, var(--ev-bg)); }
          .chip-row.cols-6 { grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 5px; }
          .chip-row.cols-6 .chip-btn { padding: 7px 3px; font-size: 11.5px; }
          .clim-usage-bar { padding: 10px 13px; border-radius: 16px; }
          .clim-usage-left { display: inline-flex; align-items: center; gap: 6px; min-width: 0; --mdc-icon-size: 16px; }
          .clim-usage-right { display: inline-flex; align-items: center; gap: 7px; flex-shrink: 0; }
          .clim-usage-bar-val { font-size: 13.5px; font-weight: 700; font-variant-numeric: tabular-nums; color: var(--ev-text); }
          .clim-fallback-details { margin: 0; }
          .clim-fallback-summary { list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 8px; }
          .clim-fallback-summary::-webkit-details-marker { display: none; }
          .clim-fallback-right { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 700; color: var(--ev-text); flex-shrink: 0; }
          .clim-fallback-chev { --mdc-icon-size: 16px; color: var(--ev-muted); transition: transform 0.16s ease; }
          .clim-fallback-details[open] .clim-fallback-chev { transform: rotate(180deg); }
          .clim-ignition-note { display: flex; align-items: center; gap: 6px; padding-top: 8px; border-top: 1px solid var(--ev-tile-border); font-size: 11px; color: var(--ev-muted); --mdc-icon-size: 14px; }
          .sheet-box { border-radius: 24px 24px 0 0; }
          .hero-car { filter: drop-shadow(0 14px 20px rgba(0, 0, 0, 0.22)); transition: transform 0.35s var(--ss-ease-arrive); }
          .car-btn:hover .hero-car { transform: translateY(-2px); }

          /* ===== ADMIN SETTINGS BUTTON & SHEET ===== */
          .settings-badge {
            width: 30px; height: 30px; border-radius: 999px;
            display: inline-flex; align-items: center; justify-content: center;
            border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-muted);
            cursor: pointer; flex-shrink: 0; padding: 0; margin: 0;
            line-height: 0; box-sizing: border-box;
            transition: background 0.18s ease, color 0.18s ease, border-color 0.18s ease;
          }
          .settings-badge ha-icon { --mdc-icon-size: 15px; width: 15px; height: 15px; display: flex; align-items: center; justify-content: center; line-height: 0; }
          .settings-badge:hover { background: var(--ev-tile-hover); color: var(--ev-text); border-color: color-mix(in srgb, var(--ev-accent) 40%, var(--ev-tile-border)); }
          .tile-slot[data-tile="hero"][data-size="2x1"] .settings-badge { display: none !important; }

          .set-sheet-box { max-width: 520px; display: flex; flex-direction: column; gap: 12px; padding-bottom: 18px; }
          .set-search-wrap {
            position: relative; display: flex; align-items: center;
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
            border-radius: 14px; padding: 0 10px; gap: 8px;
          }
          .set-search-wrap:focus-within { border-color: var(--ev-accent); }
          .set-search-ico { --mdc-icon-size: 18px; color: var(--ev-muted); flex-shrink: 0; }
          .set-search-inp {
            flex: 1; min-width: 0; border: none; background: transparent;
            color: var(--ev-text); font: inherit; font-size: 13px; font-weight: 500;
            padding: 10px 0; outline: none;
          }
          .set-search-inp::placeholder { color: var(--ev-muted); }
          .set-search-clear { border: none; background: transparent; color: var(--ev-muted); padding: 4px; cursor: pointer; display: inline-flex; --mdc-icon-size: 16px; }
          .set-cat-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
          @media (max-width: 420px) { .set-cat-grid { grid-template-columns: 1fr; } }
          .set-cat-card {
            display: flex; align-items: center; gap: 10px; text-align: left;
            padding: 11px 12px; border-radius: 16px;
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
            color: var(--ev-text); font: inherit; cursor: pointer; box-sizing: border-box;
            transition: background 0.16s ease, border-color 0.16s ease;
          }
          .set-cat-card:hover { background: var(--ev-tile-hover); border-color: color-mix(in srgb, var(--ev-accent) 42%, var(--ev-tile-border)); }
          .set-cat-ico { width: 34px; height: 34px; border-radius: 11px; flex-shrink: 0; }
          .set-cat-ico ha-icon { --mdc-icon-size: 18px; }
          .set-cat-txt { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
          .set-cat-title { font-size: 12.5px; font-weight: 700; color: var(--ev-text); line-height: 1.2; }
          .set-cat-sub { font-size: 10.5px; font-weight: 500; color: var(--ev-muted); line-height: 1.25; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
          .set-cat-chev { --mdc-icon-size: 18px; color: var(--ev-muted); flex-shrink: 0; }

          .set-ha-footer { margin-top: 10px; padding: 11px 12px; border-radius: 14px; background: var(--ev-tile-bg); border: 1px dashed var(--ev-border); display: flex; flex-direction: column; gap: 8px; }
          .set-ha-note { font-size: 11px; color: var(--ev-muted); line-height: 1.35; }
          .set-ha-link {
            display: inline-flex; align-items: center; justify-content: center; gap: 6px;
            padding: 8px 12px; border-radius: 11px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); font: inherit; font-size: 12px; font-weight: 700; cursor: pointer;
            --mdc-icon-size: 15px;
          }
          .set-ha-link:hover { border-color: var(--ev-accent); color: var(--ev-accent-fg); }

          .set-back-bar {
            width: 100%; display: flex; align-items: center; gap: 5px;
            padding: 8px 10px; margin-bottom: 8px; border-radius: 12px;
            border: 1px solid var(--ev-tile-border); background: var(--ev-tile-bg);
            color: var(--ev-muted); font: inherit; font-size: 12px; font-weight: 700; cursor: pointer; box-sizing: border-box;
            --mdc-icon-size: 18px;
          }
          .set-back-bar:hover { color: var(--ev-text); background: var(--ev-tile-hover); }
          .set-back-cur { margin-left: auto; color: var(--ev-text); font-weight: 700; }
          .set-profile-note {
            display: flex; align-items: center; gap: 7px; padding: 8px 10px; margin-bottom: 8px;
            border-radius: 12px; font-size: 11px; font-weight: 600; color: var(--ev-accent-fg);
            background: var(--ev-accent-soft); --mdc-icon-size: 15px;
          }

          .set-fields-list { display: flex; flex-direction: column; gap: 8px; }
          .set-field-row {
            display: flex; flex-direction: column; gap: 7px;
            padding: 10px 12px; border-radius: 14px;
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
          }
          .set-field-row.is-inline { flex-direction: row; align-items: center; justify-content: space-between; gap: 12px; }
          .set-field-row.is-child {
            margin-left: 10px;
            border-left: 2.5px solid color-mix(in srgb, var(--ev-accent) 48%, var(--ev-tile-border));
            border-top-left-radius: 6px; border-bottom-left-radius: 6px;
          }
          .set-seg-row {
            display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 4px;
            padding: 3px; border-radius: 11px;
            background: var(--ev-bg); border: 1px solid var(--ev-tile-border);
          }
          .set-seg-btn {
            border: none; background: transparent; color: var(--ev-muted);
            font: inherit; font-size: 11.5px; font-weight: 700;
            padding: 7px 6px; border-radius: 8px; cursor: pointer;
            white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
          }
          .set-seg-btn:hover { color: var(--ev-text); }
          .set-seg-btn.active { background: var(--ev-accent); color: var(--ev-accent-text); }
          .set-field-meta { min-width: 0; flex: 1; }
          .set-field-lbl { font-size: 12.5px; font-weight: 700; color: var(--ev-text); display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
          .set-field-desc { font-size: 11px; color: var(--ev-muted); line-height: 1.3; margin-top: 2px; }
          .set-cat-tag {
            font-size: 9.5px; font-weight: 700; padding: 2px 6px; border-radius: 999px;
            background: var(--ev-accent-soft); color: var(--ev-accent-fg);
          }
          .set-inp-wrap { display: flex; align-items: center; gap: 6px; }
          .set-inp {
            width: 100%; min-width: 0; padding: 8px 10px; border-radius: 10px;
            border: 1px solid var(--ev-tile-border); background: var(--ev-bg);
            color: var(--ev-text); font: inherit; font-size: 12.5px; font-weight: 600;
            box-sizing: border-box; font-variant-numeric: tabular-nums; outline: none;
          }
          .set-inp:focus { border-color: var(--ev-accent); }
          .set-textarea { resize: vertical; min-height: 60px; font-family: monospace; font-size: 11.5px; }
          .set-unit-pill {
            padding: 7px 9px; border-radius: 10px; background: var(--ev-bg);
            border: 1px solid var(--ev-tile-border); font-size: 11px; font-weight: 700;
            color: var(--ev-muted); white-space: nowrap; flex-shrink: 0;
          }
          .set-pw-wrap { display: flex; align-items: center; gap: 6px; }
          .set-pw-btn {
            width: 34px; height: 34px; border-radius: 10px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-muted); display: inline-flex; align-items: center; justify-content: center;
            cursor: pointer; flex-shrink: 0; --mdc-icon-size: 16px;
          }
          .set-pw-btn:hover { color: var(--ev-text); }

          .set-sensor-box { margin-top: 10px; padding: 11px 12px; border-radius: 14px; background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); }
          .set-sensor-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
          .set-sensor-info { display: flex; align-items: center; gap: 9px; min-width: 0; }
          .set-webhook-row { margin-top: 9px; padding-top: 9px; border-top: 1px solid var(--ev-tile-border); display: flex; flex-direction: column; gap: 4px; }
          .set-webhook-code { font-size: 11px; color: var(--ev-accent-fg); background: var(--ev-bg); border: 1px solid var(--ev-tile-border); border-radius: 8px; padding: 6px 8px; overflow-wrap: anywhere; }

          .set-state-box {
            display: flex; align-items: center; justify-content: center; gap: 8px;
            padding: 18px 12px; border-radius: 14px; background: var(--ev-tile-bg);
            border: 1px dashed var(--ev-border); font-size: 12px; font-weight: 600; color: var(--ev-muted);
            --mdc-icon-size: 18px;
          }
          .set-state-box.is-err { color: #ef4444; border-color: rgba(239, 68, 68, 0.35); background: rgba(239, 68, 68, 0.08); }
          .set-spin { animation: spinSlow 1.1s linear infinite; }

          .set-toast {
            padding: 9px 12px; border-radius: 12px; font-size: 12px; font-weight: 700;
            background: var(--ev-accent-soft); color: var(--ev-accent-fg);
            border: 1px solid color-mix(in srgb, var(--ev-accent) 35%, transparent);
          }
          .set-toast.is-err { background: rgba(239, 68, 68, 0.14); color: #ef4444; border-color: rgba(239, 68, 68, 0.35); }

          .set-save-bar {
            position: sticky; bottom: 0; z-index: 5;
            display: flex; align-items: center; justify-content: space-between; gap: 10px;
            padding: 10px 12px; margin-top: 8px; border-radius: 15px;
            background: color-mix(in srgb, var(--ev-sheet-bg, var(--ev-bg)) 94%, transparent);
            backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
            border: 1px solid color-mix(in srgb, var(--ev-accent) 45%, var(--ev-tile-border));
            box-shadow: 0 10px 26px rgba(0, 0, 0, 0.22);
          }
          .set-dirty-pill { font-size: 11.5px; font-weight: 700; color: var(--ev-accent-fg); font-variant-numeric: tabular-nums; }
          .set-save-actions { display: inline-flex; align-items: center; gap: 7px; }
          .set-btn-ghost {
            padding: 8px 11px; border-radius: 10px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-muted); font: inherit; font-size: 12px; font-weight: 700; cursor: pointer;
          }
          .set-btn-ghost:hover { color: var(--ev-text); }
          .set-btn-save {
            display: inline-flex; align-items: center; gap: 6px;
            padding: 8px 14px; border-radius: 10px; border: none;
            background: var(--ev-accent); color: var(--ev-accent-text);
            font: inherit; font-size: 12px; font-weight: 800; cursor: pointer; --mdc-icon-size: 15px;
          }
          .set-btn-save:disabled { opacity: 0.6; cursor: default; }
</style>`;
  }
};
