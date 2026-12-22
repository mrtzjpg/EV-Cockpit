export const DomStyles3Mixin = (Base) => class extends Base {
  _domStylesPart3() {
    return `          .st-bento-roads {
            grid-column: 1;
            grid-row: span 2;
            justify-content: space-between;
            gap: 8px;
          }
          .st-usage-bento.no-eff-tile .st-bento-roads {
            grid-row: span 1;
          }
          .st-mini-score-pill {
            display: inline-flex; align-items: center; justify-content: center; gap: 3px;
            padding: 1.5px 7px; border-radius: 999px;
            font-size: 10.5px; font-weight: 800; font-variant-numeric: tabular-nums;
            border: 1.5px solid currentColor; background: color-mix(in srgb, currentColor 12%, transparent);
            white-space: nowrap; flex-shrink: 0;
          }
          .st-mini-kpd-pill {
            display: inline-flex; align-items: center;
            padding: 1.5px 6px; border-radius: 999px;
            font-size: 9.5px; font-weight: 700; font-variant-numeric: tabular-nums;
            color: var(--ev-muted); background: var(--ev-bg); border: 1px solid var(--ev-border);
            white-space: nowrap; flex-shrink: 0;
          }
          .st-mini-trend {
            font-size: 10.5px; font-weight: 700; line-height: 1.25; color: var(--ev-muted);
            white-space: normal; overflow-wrap: break-word;
          }
          .st-mini-trend.is-good { color: #16a34a; }
          .ev-root.is-dark .st-mini-trend.is-good { color: #34E887; }
          .st-mini-trend.is-bad { color: #dc2626; }
          .ev-root.is-dark .st-mini-trend.is-bad { color: #f87171; }
          .st-mini-trend.is-eco { color: #15803d; }
          .ev-root.is-dark .st-mini-trend.is-eco { color: #4ade80; }
          .st-rc-score-tag {
            display: inline-flex; align-items: center; justify-content: center;
            padding: 1px 6px; border-radius: 999px;
            font-size: 9.8px; font-weight: 800; font-variant-numeric: tabular-nums;
            border: 1.2px solid currentColor; background: color-mix(in srgb, currentColor 11%, transparent);
            flex-shrink: 0;
          }
          .st-rc-row {
            display: flex;
            flex-direction: column;
            gap: 2px;
            min-width: 0;
          }
          .st-rc-line1 {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 4px;
            font-size: 11px;
            line-height: 1.2;
          }
          .st-rc-line2 {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            gap: 4px;
            font-size: 11px;
            line-height: 1.2;
            font-variant-numeric: tabular-nums;
            flex-wrap: wrap;
          }
          .st-rc-line3 {
            font-size: 9.8px;
            line-height: 1.18;
            color: var(--ev-muted);
            font-variant-numeric: tabular-nums;
          }
          .st-bento-main-row {
            display: flex;
            align-items: baseline;
            flex-wrap: wrap;
            gap: 2px 6px;
            margin-top: 1px;
          }
          .st-drawer-close-btn {
            display: inline-flex; align-items: center; justify-content: center;
            width: 24px; height: 24px; border-radius: 999px;
            border: 1px solid var(--ev-border); background: var(--ev-bg);
            color: var(--ev-muted); cursor: pointer; flex-shrink: 0;
          }
          .st-drawer-close-btn:hover { color: var(--ev-text); border-color: var(--ev-accent); }
          .eff-trend-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
          .eff-trend-pill { display: inline-flex; align-items: center; gap: 4px; padding: 4px 9px; border-radius: 10px; font-size: 11px; font-weight: 700; line-height: 1.25; white-space: normal; overflow-wrap: break-word; background: var(--ev-bg); border: 1px solid var(--ev-border); color: var(--ev-muted); }
          .eff-trend-pill.is-good { color: #16a34a; border-color: color-mix(in srgb, #34E887 48%, transparent); background: color-mix(in srgb, #34E887 13%, var(--ev-bg)); }
          .ev-root.is-dark .eff-trend-pill.is-good { color: #34E887; }
          .eff-trend-pill.is-bad { color: #dc2626; border-color: color-mix(in srgb, #ef4444 45%, transparent); background: color-mix(in srgb, #ef4444 10%, var(--ev-bg)); }
          .ev-root.is-dark .eff-trend-pill.is-bad { color: #f87171; }
          .eff-trend-pill.is-eco { color: #15803d; border-color: color-mix(in srgb, #34E887 52%, transparent); background: color-mix(in srgb, #34E887 15%, var(--ev-bg)); }
          .ev-root.is-dark .eff-trend-pill.is-eco { color: #4ade80; }
          .eff-breakdown-box { margin-top: 9px; padding-top: 8px; border-top: 1px dashed var(--ev-border); }
          .eff-basis-note { font-size: 10.5px; color: var(--ev-muted); line-height: 1.38; }
          .eff-rc-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(92px, 1fr)); gap: 6px; margin-top: 7px; }
          .eff-rc-box { padding: 6px 8px; border-radius: 10px; background: var(--ev-bg); border: 1px solid var(--ev-border); display: flex; flex-direction: column; gap: 2px; min-width: 0; }
          .eff-rc-head { display: flex; align-items: center; gap: 4px; font-size: 10px; font-weight: 700; color: var(--ev-muted); }
          .eff-rc-sc { margin-left: auto; font-size: 11px; font-weight: 800; font-variant-numeric: tabular-nums; }
          .eff-rc-vals { font-size: 11px; font-weight: 700; color: var(--ev-text); font-variant-numeric: tabular-nums; line-height: 1.2; }
          .eff-rc-sub { font-size: 9.5px; color: var(--ev-muted); font-variant-numeric: tabular-nums; }
          .eff-tip-title { font-size: 11.5px; font-weight: 700; color: var(--ev-text); }
          .eff-tip-body { font-size: 10.8px; color: var(--ev-muted); margin-top: 2px; line-height: 1.38; }
          .lt-badge { display: inline-flex; align-items: center; gap: 4px; padding: 2px 7px; border-radius: 999px; font-size: 10.5px; font-weight: 700; background: color-mix(in srgb, var(--ev-accent) 16%, transparent); color: var(--ev-text); margin-left: 6px; }
          .lt-timeline { display: flex; flex-direction: column; gap: 8px; margin-top: 6px; }
          .lt-item { display: flex; align-items: flex-start; gap: 10px; padding: 8px 10px; border-radius: 12px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); width: 100%; box-sizing: border-box; text-align: left; font-family: inherit; color: var(--ev-text); }
          .lt-leg-btn { cursor: pointer; align-items: center; transition: border-color 0.16s, background 0.16s; }
          .lt-leg-btn:hover { border-color: color-mix(in srgb, var(--ev-accent) 55%, transparent); background: var(--ev-tile-hover); }
          .td-leg-back-bar { display: flex; align-items: center; gap: 7px; width: 100%; padding: 8px 12px; border-radius: 12px; border: 1px solid color-mix(in srgb, var(--ev-accent) 42%, transparent); background: color-mix(in srgb, var(--ev-accent) 10%, var(--ev-tile-bg)); color: var(--ev-text); font-family: inherit; font-size: 12px; font-weight: 700; cursor: pointer; box-sizing: border-box; text-align: left; }
          .td-leg-back-bar:hover { background: color-mix(in srgb, var(--ev-accent) 18%, var(--ev-tile-bg)); }
          .lt-item.is-charge { border-color: color-mix(in srgb, var(--ev-accent) 42%, transparent); background: color-mix(in srgb, var(--ev-accent) 7%, var(--ev-bg)); }
          .lt-item-ico { width: 24px; height: 24px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; background: var(--ev-tile-bg); color: var(--ev-text); --mdc-icon-size: 15px; }
          .lt-item.is-charge .lt-item-ico { background: var(--ev-accent); color: var(--ev-accent-text); }
          .lt-item-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
          .lt-item-title { font-size: 12px; font-weight: 700; color: var(--ev-text); }
          .lt-item-sub { font-size: 11px; color: var(--ev-muted); font-variant-numeric: tabular-nums; }
          .tag-bar { display: flex; align-items: center; gap: 6px; overflow-x: auto; padding: 2px 0 4px 0; scrollbar-width: none; }
          .tag-bar::-webkit-scrollbar { display: none; }
          .tag-pill { box-sizing: border-box; height: 30px; min-height: 30px; display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 0 11px; margin: 0; border-radius: 999px; border: 1px solid var(--ev-tile-border); background: var(--ev-tile-bg); color: var(--ev-text); font-family: inherit; font-size: 11.5px; font-weight: 700; line-height: 1; white-space: nowrap; flex-shrink: 0; cursor: pointer; vertical-align: middle; -webkit-appearance: none; appearance: none; }
          .tag-pill > span { display: inline-flex; align-items: center; line-height: 1; }
          .tag-pill.active { background: var(--ev-accent); color: var(--ev-accent-text); border-color: transparent; }
          .tag-chip-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
          .tag-chip { display: inline-flex; align-items: center; gap: 5px; padding: 4px 9px; border-radius: 999px; background: color-mix(in srgb, var(--ev-accent) 14%, var(--ev-bg)); border: 1px solid color-mix(in srgb, var(--ev-accent) 32%, transparent); color: var(--ev-text); font-size: 11.5px; font-weight: 700; }
          .tag-chip button:not(.tag-color-dot) { border: none; background: transparent; color: var(--ev-muted); cursor: pointer; padding: 0; font-size: 13px; line-height: 1; font-weight: 800; }
          .tag-chip.suggest { background: var(--ev-bg); border-color: var(--ev-tile-border); cursor: pointer; opacity: 0.9; }
          .tag-chip.suggest.smart-new { border-style: dashed; border-color: color-mix(in srgb, var(--ev-accent) 55%, var(--ev-tile-border)); background: color-mix(in srgb, var(--ev-accent) 9%, var(--ev-bg)); opacity: 1; }
          .tag-mini-badge { display: inline-flex; align-items: center; gap: 4px; padding: 1px 6px; border-radius: 999px; font-size: 10px; font-weight: 700; background: color-mix(in srgb, var(--ev-accent) 14%, transparent); border: 1px solid transparent; color: var(--ev-text); margin-left: 5px; }
          .tag-chip button.tag-color-dot, .tag-color-dot { width: 14px; height: 14px; border-radius: 50%; border: 2px solid rgba(255,255,255,0.85); box-shadow: 0 0 0 1px rgba(0,0,0,0.24); flex-shrink: 0; padding: 0 !important; cursor: pointer; display: inline-block; transition: transform 120ms ease; -webkit-appearance: none; appearance: none; }
          .tag-chip button.tag-color-dot:hover, .tag-color-dot:hover { transform: scale(1.22); }
          .tag-color-dot.static { width: 8px; height: 8px; border-width: 1px; cursor: inherit; pointer-events: none; }
          .cw-wrap { display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 6px 0; width: 100%; box-sizing: border-box; }
          .cw-canvas { width: 212px; height: 212px; max-width: 100%; border-radius: 50%; cursor: crosshair; touch-action: none; box-shadow: 0 8px 24px rgba(0,0,0,0.22); }
          .cw-slider-row { width: 100%; display: flex; align-items: center; gap: 10px; }
          .cw-slider-row input[type="range"] { flex: 1; min-width: 0; accent-color: var(--ev-accent); }
          .cw-presets { display: grid; grid-template-columns: repeat(5, 28px); justify-content: center; gap: 10px; width: 100%; }
          .cw-swatch { width: 28px; height: 28px; border-radius: 50%; border: 2px solid rgba(255,255,255,0.55); box-shadow: 0 1px 4px rgba(0,0,0,0.25); cursor: pointer; padding: 0; transition: transform 120ms ease; }
          .cw-swatch:hover { transform: scale(1.14); }
          .cw-preview-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 8px; width: 100%; }
          .cw-hex-row { display: flex; align-items: center; gap: 6px; width: 100%; box-sizing: border-box; }
          .cw-hex-row input { flex: 1 1 0; min-width: 0; width: 0; padding: 8px 9px; border-radius: 10px; border: 1px solid var(--ev-tile-border); background: var(--ev-bg); color: var(--ev-text); font-size: 12.5px; font-weight: 700; font-family: ui-monospace, monospace; text-transform: uppercase; box-sizing: border-box; }
          .cw-hex-row button { flex-shrink: 0; white-space: nowrap; }
          .tag-split-box { margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--ev-tile-border); display: flex; flex-direction: column; gap: 4px; }
          .tag-split-row { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
          .tag-split-lbl { font-size: 11px; font-weight: 700; color: var(--ev-muted); }
          .tag-split-pills { display: inline-flex; align-items: center; gap: 4px; }
          .split-pill { border: 1px solid var(--ev-tile-border); background: var(--ev-bg); color: var(--ev-text); border-radius: 999px; padding: 2px 8px; font-size: 11px; font-weight: 700; cursor: pointer; }
          .split-pill.active { background: var(--ev-accent); color: var(--ev-accent-text); border-color: transparent; }
          .tag-split-val { margin-left: auto; font-size: 13.5px; color: var(--ev-accent-fg); white-space: nowrap; }
          .tag-split-note { font-size: 10.5px; color: var(--ev-muted); }
          .cstats-split-row { padding: 8px 10px; border-radius: 11px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); display: flex; flex-direction: column; gap: 3px; }
          .cstats-split-head { display: flex; align-items: center; gap: 7px; font-size: 12px; color: var(--ev-text); }
          .cstats-range-overall { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 5px; padding: 6px 8px; border-radius: 11px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); text-align: center; }
          .cstats-range-overall > div { display: flex; flex-direction: column; gap: 1px; }
          .cstats-range-overall b { font-size: 13px; color: var(--ev-accent-fg); }
          .cstats-range-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; margin-top: 6px; }
          .cstats-range-col { padding: 7px 9px; border-radius: 11px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); display: flex; flex-direction: column; gap: 2px; }
          .cstats-range-col.is-long { border-color: color-mix(in srgb, var(--ev-accent) 42%, var(--ev-tile-border)); }
          .cstats-range-head { display: flex; align-items: center; gap: 4px; font-size: 10px; font-weight: 700; color: var(--ev-muted); }
          .cstats-range-main { font-size: 14.5px; font-weight: 800; color: var(--ev-text); display: flex; align-items: baseline; gap: 4px; margin-top: 1px; }
          .cstats-range-tag { font-size: 9px; font-weight: 700; color: var(--ev-accent-fg); background: color-mix(in srgb, var(--ev-accent) 16%, transparent); padding: 1px 5px; border-radius: 999px; }
          .cstats-range-line { display: flex; justify-content: space-between; font-size: 10.5px; color: var(--ev-muted); }
          .cstats-range-line b { color: var(--ev-text); }
          .cstats-range-delta { margin-top: 6px; padding: 7px 9px; border-radius: 10px; border: 1px solid var(--ev-tile-border); background: var(--ev-bg); }
          .range-map-box.is-compact { height: 190px; min-height: 190px; }
          .bat-rm-kpis { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; margin-top: 6px; }
          .cp-divider { margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--ev-tile-border); display: flex; flex-direction: column; gap: 7px; }
          .cp-phase-badge { display: inline-flex; align-items: center; gap: 5px; padding: 4px 9px; border-radius: 999px; font-size: 11px; font-weight: 700; background: color-mix(in srgb, var(--ev-accent) 14%, var(--ev-bg)); color: var(--ev-text); border: 1px solid color-mix(in srgb, var(--ev-accent) 32%, transparent); align-self: flex-start; --mdc-icon-size: 14px; }
          .cp-phase-badge.is-warn { background: color-mix(in srgb, #f59e0b 14%, var(--ev-bg)); border-color: color-mix(in srgb, #f59e0b 40%, transparent); color: var(--ev-text); }
          .cp-tier-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 5px; }
          .cp-tier { padding: 7px 6px; border-radius: 11px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); display: flex; flex-direction: column; align-items: center; gap: 2px; font-variant-numeric: tabular-nums; }
          .cp-tier.is-rec { border-color: var(--ev-accent); background: color-mix(in srgb, var(--ev-accent) 13%, var(--ev-bg)); box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ev-accent) 22%, transparent); }
          .cp-tier-kw { font-size: 11.5px; font-weight: 800; color: var(--ev-text); }
          .cp-tier-dur { font-size: 10.5px; font-weight: 600; color: var(--ev-muted); }
          .cp-ctrl-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
          .cp-ctrl-lbl { display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; font-weight: 600; color: var(--ev-muted); --mdc-icon-size: 14px; }
          .cp-log-summary { list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; font-weight: 700; color: var(--ev-text); }
          .cp-log-summary::-webkit-details-marker { display: none; }
          .cp-log-list { margin-top: 8px; max-height: 220px; overflow-y: auto; display: flex; flex-direction: column; gap: 5px; padding-right: 2px; }
          .cp-log-row { padding: 6px 8px; border-radius: 9px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); display: flex; flex-direction: column; gap: 2px; font-size: 11px; }
          .cp-log-top { display: flex; align-items: center; justify-content: space-between; gap: 6px; font-weight: 700; font-variant-numeric: tabular-nums; }
          .cp-log-detail { color: var(--ev-muted); line-height: 1.32; }
          .cp-log-actions { display: flex; gap: 6px; margin-top: 8px; }
          .bat-rm-kpi { display: flex; flex-direction: column; gap: 1px; padding: 7px 9px; border-radius: 11px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); }
          .bat-rm-kpi b { font-size: 14.5px; font-weight: 800; color: var(--ev-text); font-variant-numeric: tabular-nums; }
          .bat-rm-wrap:not(.hidden) + .bat-range-forecasts { margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--ev-tile-border); }
          .cstats-range-delta.is-pos { border-color: color-mix(in srgb, var(--ev-accent) 45%, transparent); background: color-mix(in srgb, var(--ev-accent) 9%, var(--ev-bg)); }
          .cstats-range-delta.is-neg { border-color: rgba(245, 158, 11, 0.42); background: rgba(245, 158, 11, 0.08); }
          .cstats-fact-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
          .cstats-fact-col { padding: 9px 10px; border-radius: 12px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); display: flex; flex-direction: column; gap: 4px; }
          .collapse-head-btn { width: 100%; border: none; background: transparent; padding: 0; color: inherit; font-family: inherit; display: flex; align-items: center; justify-content: space-between; gap: 8px; cursor: pointer; text-align: left; }
          .ice-sum-pill { font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 999px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); color: var(--ev-text); white-space: nowrap; }
          .ice-sum-pill.is-pos { color: var(--ev-accent-fg); border-color: color-mix(in srgb, var(--ev-accent) 42%, transparent); background: color-mix(in srgb, var(--ev-accent) 11%, var(--ev-bg)); }
          .ice-sum-pill.is-neg { color: #f59e0b; border-color: rgba(245, 158, 11, 0.4); background: rgba(245, 158, 11, 0.1); }
          .subtle-toggle-btn { display: inline-flex; align-items: center; justify-content: center; gap: 5px; padding: 5px 10px; border-radius: 999px; border: 1px solid var(--ev-tile-border); background: var(--ev-bg); color: var(--ev-text); font-family: inherit; font-size: 11.5px; font-weight: 700; cursor: pointer; white-space: nowrap; }
          .subtle-toggle-btn.active { border-color: color-mix(in srgb, var(--ev-accent) 55%, transparent); background: color-mix(in srgb, var(--ev-accent) 14%, var(--ev-bg)); color: var(--ev-accent-fg); }
          .sheet-cross-link { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 10px 13px; border-radius: 14px; border: 1px dashed var(--ev-tile-border); background: var(--ev-tile-bg); color: var(--ev-text); font-family: inherit; font-size: 12px; font-weight: 700; cursor: pointer; }
          .sheet-cross-link:hover { border-color: var(--ev-accent); }
          .detail-edit-bar { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
          .meta-input-row { display: flex; align-items: center; gap: 6px; margin-top: 6px; }
          .meta-input-row input { flex: 1; min-width: 0; padding: 7px 10px; border-radius: 10px; border: 1px solid var(--ev-tile-border); background: var(--ev-bg); color: var(--ev-text); font-size: 12px; font-family: inherit; }
          .meta-input-row input.amt { flex: 0 0 84px; text-align: right; }
          .meta-add-btn { padding: 7px 11px; border-radius: 10px; border: none; background: var(--ev-accent); color: var(--ev-accent-text); font-size: 12px; font-weight: 700; cursor: pointer; flex-shrink: 0; }
          .ec-list { display: flex; flex-direction: column; gap: 6px; margin-top: 6px; }
          .ec-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 6px 10px; border-radius: 10px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); font-size: 12px; }
          .ec-del { border: none; background: transparent; color: var(--ev-muted); cursor: pointer; font-weight: 800; font-size: 14px; padding: 0 4px; }

          .source-banner {
            font-size: 11px; font-weight: 600; color: var(--ev-muted);
            background: color-mix(in srgb, var(--ev-accent) 9%, var(--ev-tile-bg));
            border: 1px solid color-mix(in srgb, var(--ev-accent) 26%, transparent);
            border-radius: 12px; padding: 7px 11px; text-align: center;
          }

          .trip-map-box {
            width: 100%; height: 245px; min-height: 245px; flex: 0 0 245px; border-radius: 18px; overflow: hidden;
            background: var(--ev-bg); border: 1px solid var(--ev-tile-border); position: relative; z-index: 1;
          }
          .trip-map-box .leaflet-tile-pane {
            filter: grayscale(82%) brightness(102%) contrast(98%);
          }
          .ev-root.is-dark .trip-map-box .leaflet-tile-pane {
            filter: invert(100%) hue-rotate(180deg) grayscale(82%) brightness(92%) contrast(92%);
          }
          .trip-map-box.is-carto-tile .leaflet-tile-pane {
            filter: brightness(99%) contrast(102%);
          }
          .ev-root.is-dark .trip-map-box.is-carto-tile .leaflet-tile-pane {
            filter: brightness(106%) contrast(103%);
          }
          .range-map-box { height: 300px; }
          .range-legend-row {
            display: flex; align-items: center; justify-content: center; gap: 14px; flex-wrap: wrap;
            font-size: 11px; font-weight: 700; color: var(--ev-muted); margin-top: 2px;
          }
          .range-leg-item { display: inline-flex; align-items: center; gap: 6px; }
          .range-leg-swatch {
            width: 14px; height: 10px; border-radius: 4px; display: inline-block; box-sizing: border-box;
          }
          .range-leg-swatch.rt {
            background: color-mix(in srgb, var(--ev-accent) 34%, transparent);
            border: 2px solid var(--ev-accent);
          }
          .range-leg-swatch.ow {
            background: color-mix(in srgb, var(--ev-accent) 14%, transparent);
            border: 1.8px dashed var(--ev-accent);
          }
          .range-ctrl-row {
            display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
          }
          .range-refresh-btn {
            width: 28px; height: 28px; border-radius: 999px;
            border: 1px solid var(--ev-tile-border); background: var(--ev-bg);
            color: var(--ev-muted); display: inline-flex; align-items: center; justify-content: center;
            cursor: pointer; padding: 0;
          }
          .range-refresh-btn:hover { background: var(--ev-tile-hover); color: var(--ev-text); }
          .range-refresh-btn ha-icon { --mdc-icon-size: 15px; width: 15px; height: 15px; display: flex; align-items: center; justify-content: center; line-height: 0; }
          .range-refresh-btn.is-spinning ha-icon { animation: spinSlow 0.9s linear infinite; }
          .range-provider-pill {
            font-size: 11px; font-weight: 600; color: var(--ev-muted); text-align: center;
            padding: 6px 10px; border-radius: 11px;
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
          }
          .trip-map-box .leaflet-control-attribution {
            font-size: 9px; line-height: 1.2; padding: 1px 6px; border-radius: 8px 0 0 0;
            background: rgba(255, 255, 255, 0.72); color: #475569;
          }
          .trip-map-box .leaflet-control-attribution a { color: inherit; text-decoration: none; }
          .ev-root.is-dark .trip-map-box .leaflet-control-attribution {
            background: rgba(17, 19, 22, 0.72); color: #94a3b8;
          }
          .map-placeholder {
            width: 100%; height: 100%; display: flex; align-items: center; justify-content: center;
            text-align: center; padding: 16px; font-size: 12.5px; color: var(--ev-muted); box-sizing: border-box;
          }

          .ev-svg-chart { width: 100%; height: auto; display: block; overflow: visible; }
          .donut-wrap { display: flex; align-items: center; justify-content: space-between; gap: 14px; }
          .donut-legend { flex: 1; display: flex; flex-direction: column; gap: 10px; min-width: 0; }
          .donut-leg-row { display: flex; align-items: center; gap: 8px; font-size: 12.5px; }
          .donut-dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
          .donut-leg-lbl { color: var(--ev-muted); flex: 1; line-height: 1.22; white-space: normal; overflow-wrap: break-word; }
          .donut-leg-val { font-variant-numeric: tabular-nums; }
          .donut-svg { width: 118px; height: 118px; flex-shrink: 0; }

          .cal-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
          .cal-nav {
            width: 32px; height: 32px; border-radius: 10px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
          }
          .cal-nav:hover:not(:disabled) { background: var(--ev-tile-hover); }
          .cal-nav:disabled { opacity: 0.35; cursor: default; }
          .cal-nav ha-icon { --mdc-icon-size: 18px; }
          .cal-month-title { font-size: 14px; font-weight: 700; }
          .cal-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; text-align: center; }
          .cal-dow { font-size: 10.5px; font-weight: 700; color: var(--ev-muted); padding: 4px 0; }
          .cal-day {
            position: relative; height: 36px; border-radius: 11px; border: 1px solid transparent;
            background: transparent; color: var(--ev-text); font-size: 12.5px; font-weight: 600;
            display: flex; flex-direction: column; align-items: center; justify-content: center; cursor: pointer;
          }
          .cal-day.empty { pointer-events: none; }
          .cal-day:hover { background: var(--ev-tile-hover); }
          .cal-day.today { border-color: var(--ev-border); }
          .cal-day.has-charge { background: var(--ev-accent-soft); color: var(--ev-accent-fg); font-weight: 700; }
          .cal-day.selected { background: var(--ev-accent); color: var(--ev-accent-text); font-weight: 700; }
          .cal-dot { width: 4px; height: 4px; border-radius: 50%; background: currentColor; margin-top: 1px; }

          .mini-toggle { display: inline-flex; gap: 4px; padding: 3px; border-radius: 12px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); flex-shrink: 0; }
          .mini-pill {
            display: inline-flex; align-items: center; gap: 4px; padding: 5px 9px; border-radius: 9px;
            border: none; background: transparent; color: var(--ev-muted); font-size: 11px; font-weight: 700; cursor: pointer; white-space: nowrap;
          }
          .mini-pill ha-icon { --mdc-icon-size: 14px; }
          .mini-pill.active { background: var(--ev-accent); color: var(--ev-accent-text); }

          .hist-list { display: flex; flex-direction: column; gap: 8px; }
          .hist-row {
            width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 10px;
            padding: 11px 13px; border-radius: 16px; background: var(--ev-tile-bg);
            border: 1px solid var(--ev-tile-border); box-sizing: border-box;
          }
          .sheet-card .hist-row { background: var(--ev-bg); }
          .charge-row:hover, .trip-row:hover { background: var(--ev-tile-hover); border-color: color-mix(in srgb, var(--ev-accent) 40%, transparent); }
          .hist-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
          .hist-text { min-width: 0; }
          .hist-title { font-size: 13px; font-weight: 700; line-height: 1.24; white-space: normal; overflow-wrap: break-word; }
          .trip-row .hist-title,
          .charge-row .hist-title {
            font-size: var(--item-title-fs, var(--trip-title-fs, 13px));
            line-height: 1.24;
            white-space: normal;
            overflow-wrap: break-word;
          }
          .trip-row .lt-badge,
          .trip-row .tag-mini-badge {
            font-size: calc(var(--item-title-fs, var(--trip-title-fs, 13px)) * 0.78);
            line-height: 1.15;
            vertical-align: middle;
          }
          .hist-sub { font-size: 11px; color: var(--ev-muted); margin-top: 2px; line-height: 1.22; white-space: normal; overflow-wrap: break-word; }
          .hist-cons-row { display: inline-flex; align-items: center; justify-content: flex-end; gap: 5px; flex-wrap: nowrap; white-space: nowrap; }
          .hist-cons-row .eff-mini-badge { margin-left: 0; flex-shrink: 0; }
          .hist-kw { font-size: 11px; font-weight: 700; color: var(--ev-accent-fg); margin-top: 2px; font-variant-numeric: tabular-nums; }
          .hist-right-wrap { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
          .hist-right { text-align: right; flex-shrink: 0; }
          .hist-val { font-size: 13.5px; font-weight: 700; font-variant-numeric: tabular-nums; }
          .row-chev { --mdc-icon-size: 16px; color: var(--ev-muted); opacity: 0.75; }

          .type-badge { padding: 4px 8px; border-radius: 8px; font-size: 11px; font-weight: 700; flex-shrink: 0; }
          .type-badge.dc { background: var(--ev-accent-soft); color: var(--ev-accent-fg); }
          .type-badge.ac { background: color-mix(in srgb, #38bdf8 18%, transparent); color: var(--ev-climate); }
          .pv-inline-pill { color: #eab308; font-weight: 700; }
          .evcc-badge-pill {
            font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px;
            background: color-mix(in srgb, #eab308 16%, transparent); color: #eab308;
            white-space: nowrap;
          }
          .evcc-mode-row {
            display: flex; gap: 6px; width: 100%; background: var(--ev-track);
            padding: 4px; border-radius: 14px;
          }
          .evcc-mode-btn {
            flex: 1; border: none; background: transparent; color: var(--ev-muted);
            font: inherit; font-size: 12px; font-weight: 700; padding: 8px 6px;
            border-radius: 10px; cursor: pointer; transition: background 0.16s, color 0.16s;
          }
          .evcc-mode-btn.active {
            background: var(--ev-accent); color: var(--ev-accent-text);
          }
          .evcc-solar-bar {
            width: 100%; height: 8px; border-radius: 999px; overflow: hidden;
            background: var(--ev-track);
          }
          .evcc-solar-fill {
            height: 100%; width: 0%; border-radius: 999px;
            background: linear-gradient(90deg, #facc15 0%, var(--ev-accent) 100%);
            transition: width 0.35s ease;
          }
          .evcc-solar-text { font-size: 11.5px; font-weight: 600; color: var(--ev-muted); margin-top: 5px; }
          .evcc-meta-line { font-size: 11.5px; color: var(--ev-muted); line-height: 1.4; }
          .pv-cost-summary {
            margin-top: 8px; padding: 7px 10px; border-radius: 10px; font-size: 12px; font-weight: 700;
            background: color-mix(in srgb, #eab308 14%, transparent); color: #eab308; text-align: center;
          }
          .cons-equiv-gag {
            margin-top: 4px; font-size: 10.5px; font-weight: 600; color: var(--ev-muted);
            opacity: 0.92; line-height: 1.3;
          }
          .ice-ref-pill {
            font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px;
            background: var(--ev-track); color: var(--ev-muted); white-space: nowrap;
          }
          .ice-kpi-val.is-pos { color: var(--ev-accent-fg); }
          .ice-kpi-val.is-neg { color: #f87171; }
          .ice-charge-note {
            margin-top: 6px; padding: 7px 10px; border-radius: 10px; font-size: 11.5px; font-weight: 600;
            text-align: center; line-height: 1.35;
          }
          .ice-charge-note.is-pos {
            background: color-mix(in srgb, var(--ev-accent) 13%, transparent); color: var(--ev-accent-fg);
          }
          .ice-charge-note.is-neg {
            background: color-mix(in srgb, #f87171 14%, transparent); color: #f87171;
          }
          .ice-co2-box {
            margin-top: 6px; padding: 9px 11px; border-radius: 12px;
            display: flex; flex-direction: column; gap: 2px; text-align: center;
          }
          .ice-co2-box.is-pos {
            background: color-mix(in srgb, var(--ev-accent) 13%, transparent);
          }
          .ice-co2-box.is-neg {
            background: color-mix(in srgb, #f87171 14%, transparent);
          }
          .ice-co2-val { font-size: 13.5px; font-weight: 700; color: var(--ev-accent-fg); }
          .ice-co2-box.is-neg .ice-co2-val { color: #f87171; }
          .ice-co2-sub { font-size: 11px; color: var(--ev-muted); }
          .title-edit-row { display: flex; align-items: center; gap: 6px; min-width: 0; }
          .title-edit-btn {
            width: 26px; height: 26px; border-radius: 999px; border: 1px solid var(--ev-border);
            background: var(--ev-track); color: var(--ev-muted); flex-shrink: 0;
            display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
            transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
          }
          .title-edit-btn:hover, .title-edit-btn:active {
            color: var(--ev-text); border-color: var(--ev-accent);
          }
          .title-edit-box {
            display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
            padding: 8px 10px; border-radius: 14px; background: var(--ev-tile-bg);
            border: 1px solid var(--ev-border);
          }
          .title-edit-box input {
            flex: 1 1 110px; min-width: 0; padding: 7px 10px; border-radius: 10px;
            border: 1px solid var(--ev-border); background: var(--ev-sheet-bg);
            color: var(--ev-text); font: inherit; font-size: 12.5px; font-weight: 600;
          }
          .title-edit-box input:focus { outline: none; border-color: var(--ev-accent); }
          .title-edit-box.stacked { flex-direction: column; align-items: stretch; }
          .title-edit-box.stacked input { flex: none; width: 100%; box-sizing: border-box; }
          .title-edit-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
          .green-toggle-row { display: flex; justify-content: center; margin-top: 6px; }
          .green-toggle-btn {
            display: inline-flex; align-items: center; gap: 6px;
            padding: 6px 12px; border-radius: 999px; border: 1px solid var(--ev-border);
            background: var(--ev-track); color: var(--ev-muted);
            font: inherit; font-size: 11.5px; font-weight: 700; cursor: pointer;
            transition: all 0.18s ease;
          }
          .green-toggle-btn.active {
            background: color-mix(in srgb, var(--ev-accent) 18%, transparent);
            border-color: var(--ev-accent);
            color: var(--ev-accent-fg);
          }
          .empty-note { font-size: 12px; color: var(--ev-muted); text-align: center; padding: 12px 8px; }

          .sheet-cta {
            width: 100%; display: flex; align-items: center; justify-content: center; gap: 8px;
            padding: 13px 16px; border-radius: 18px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-text); font-size: 13.5px; font-weight: 700; cursor: pointer;
          }
          .sheet-cta:hover { background: var(--ev-tile-hover); }
          .sheet-cta.primary { background: var(--ev-accent); color: var(--ev-accent-text); border-color: transparent; box-shadow: 0 6px 18px color-mix(in srgb, var(--ev-accent) 30%, transparent); }
          .sheet-cta.climate-on { background: var(--ev-climate); color: #ffffff; border-color: transparent; }
          .sheet-cta ha-icon { --mdc-icon-size: 18px; }

          .temp-stepper { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
          .step-btn {
            width: 44px; height: 44px; border-radius: 14px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
          }
          .step-btn:hover { background: var(--ev-tile-hover); }
          .step-btn ha-icon { --mdc-icon-size: 20px; }
          .temp-display { font-size: 30px; font-weight: 700; font-variant-numeric: tabular-nums; }

          .chip-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
          .chip-btn {
            padding: 8px 6px; border-radius: 12px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); font-size: 12px; font-weight: 700; text-align: center; cursor: pointer;
          }
          .chip-btn:hover { background: var(--ev-tile-hover); }
          .chip-btn.active { background: var(--ev-accent); color: var(--ev-accent-text); border-color: transparent; }
          .chip-btn.active-climate { background: var(--ev-climate); color: #ffffff; border-color: transparent; }

          .limit-val { font-size: 22px; font-weight: 700; color: var(--ev-accent-fg); font-variant-numeric: tabular-nums; }
          input[type="range"].ev-slider {
            -webkit-appearance: none; appearance: none; width: 100%; height: 10px;
            border-radius: 999px; background: var(--ev-track-light); outline: none; cursor: pointer;
            margin: 4px 0;
          }
          input[type="range"].ev-slider::-webkit-slider-thumb {
            -webkit-appearance: none; appearance: none; width: 24px; height: 24px; border-radius: 50%;
            background: var(--ev-accent); border: 3px solid var(--ev-sheet-bg); box-shadow: 0 2px 10px rgba(0, 0, 0, 0.35); cursor: pointer;
          }
          input[type="range"].ev-slider::-moz-range-thumb {
            width: 24px; height: 24px; border-radius: 50%; box-sizing: border-box;
            background: var(--ev-accent); border: 3px solid var(--ev-sheet-bg); box-shadow: 0 2px 10px rgba(0, 0, 0, 0.35); cursor: pointer;
          }
          input[type="range"].ev-slider::-moz-range-track {
            height: 10px; border-radius: 999px; background: transparent;
          }
          .slider-scale {
            display: flex; justify-content: space-between; font-size: 10px; font-weight: 600;
            color: var(--ev-muted); font-variant-numeric: tabular-nums; margin-top: -4px; padding: 0 2px;
          }

          .cost-edit-row { display: flex; align-items: center; gap: 8px; }
          .cost-input-wrap {
            position: relative; flex: 1; display: flex; align-items: center;
          }
          .ev-text-input, .ev-num-input {
            width: 100%; padding: 9px 12px; border-radius: 12px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-bg); color: var(--ev-text); font: inherit; font-size: 13.5px; font-weight: 600;
            box-sizing: border-box; outline: none;
          }
          .ev-num-input { padding-right: 30px; font-variant-numeric: tabular-nums; }
          .ev-text-input:focus, .ev-num-input:focus { border-color: var(--ev-accent); }
          .cost-unit {
            position: absolute; right: 11px; font-size: 12.5px; font-weight: 700; color: var(--ev-muted); pointer-events: none;
          }
          .cost-save-btn {
            padding: 9px 14px; border-radius: 12px; border: none; background: var(--ev-accent);
            color: var(--ev-accent-text); font-size: 12.5px; font-weight: 700; cursor: pointer; flex-shrink: 0;
            white-space: nowrap;
          }
          .cost-save-btn:hover { filter: brightness(0.95); }

          .abo-list { display: flex; flex-direction: column; gap: 8px; }
          .abo-row {
            display: flex; align-items: center; justify-content: space-between; gap: 10px;
            padding: 10px 12px; border-radius: 14px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border);
            flex-wrap: wrap;
          }
          .abo-row.is-ended { opacity: 0.82; border-style: dashed; }
          .abo-main { display: flex; flex-direction: column; gap: 3px; min-width: 0; flex: 1 1 160px; }
          .abo-title-line { display: flex; align-items: center; gap: 6px; min-width: 0; }
          .abo-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ev-accent); flex-shrink: 0; }
          .abo-dot.once { background: #38bdf8; }
          .abo-dot.ended { background: #f59e0b; }
          .abo-name { font-size: 13px; font-weight: 700; line-height: 1.22; white-space: normal; overflow-wrap: break-word; }
          .abo-sub { font-size: 11px; color: var(--ev-muted); font-variant-numeric: tabular-nums; }
          .abo-badge {
            font-size: 9.5px; font-weight: 700; padding: 2px 6px; border-radius: 999px; flex-shrink: 0;
          }
          .abo-badge.active { background: var(--ev-accent-soft); color: var(--ev-accent-fg); }
          .abo-badge.ended { background: rgba(245, 158, 11, 0.16); color: var(--ev-plugged-fg); }
          .abo-badge.once { background: color-mix(in srgb, #38bdf8 18%, transparent); color: var(--ev-climate); }
          .abo-badge.planned { background: var(--ev-track); color: var(--ev-muted); }
          .abo-right { display: flex; align-items: center; gap: 8px; flex-shrink: 0; margin-left: auto; }
          .abo-amount-col { display: flex; flex-direction: column; align-items: flex-end; }
          .abo-price { font-size: 13.5px; font-weight: 700; font-variant-numeric: tabular-nums; }
          .abo-rate { font-size: 10px; color: var(--ev-muted); font-variant-numeric: tabular-nums; }
          .abo-actions { display: flex; align-items: center; gap: 5px; }
          .abo-act-btn {
            padding: 5px 8px; border-radius: 9px; border: 1px solid var(--ev-tile-border);
            background: var(--ev-tile-bg); color: var(--ev-text); font-size: 11px; font-weight: 700; cursor: pointer;
          }
          .abo-act-btn.warn { color: var(--ev-plugged-fg); border-color: rgba(245, 158, 11, 0.35); background: rgba(245, 158, 11, 0.10); }
          .abo-act-btn:hover { filter: brightness(0.95); }`;
  }
};
