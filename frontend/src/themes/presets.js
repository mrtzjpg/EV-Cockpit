// Built-in design theme presets for EV Hero Card.
// Each preset overrides semantic CSS custom properties (--ev-*) and optional scoped CSS rules.
// Community themes can follow the exact same JSON v1 schema ("ev-cockpit-theme/v1").

export const BUILTIN_THEMES = [
  {
    id: "default",
    name: "Default",
    author: "EV Cockpit",
    description: "Clean high-contrast Bento dashboard.",
    builtin: true,
    swatches: ["#f1f3f6", "#ffffff", "#34E887"],
    tokens: { light: {}, dark: {} },
    css: "",
  },
  {
    id: "liquid-glass",
    name: "Liquid Glass",
    author: "EV Cockpit",
    description: "Translucent frosted glass layers with specular edges.",
    builtin: true,
    swatches: ["#dbeafe", "#ffffff", "#0ea5e9"],
    tokens: {
      light: {
        "--ev-radius": "28px",
        "--ev-tile-radius": "18px",
        "--ev-bg": "linear-gradient(145deg, rgba(244, 248, 255, 0.72) 0%, rgba(226, 236, 250, 0.56) 100%)",
        "--ev-sheet-bg": "rgba(242, 246, 252, 0.86)",
        "--ev-tile-bg": "rgba(255, 255, 255, 0.56)",
        "--ev-tile-hover": "rgba(255, 255, 255, 0.78)",
        "--ev-text": "#0f172a",
        "--ev-muted": "#475569",
        "--ev-border": "rgba(255, 255, 255, 0.72)",
        "--ev-tile-border": "rgba(255, 255, 255, 0.68)",
        "--ev-track": "rgba(15, 23, 42, 0.10)",
        "--ev-shadow": "0 20px 44px rgba(15, 23, 42, 0.14), inset 0 1px 0 rgba(255, 255, 255, 0.92)",
        "--ev-aura-idle": "0.14",
        "--ev-aura-charge": "0.28",
      },
      dark: {
        "--ev-bg": "linear-gradient(145deg, rgba(22, 30, 46, 0.66) 0%, rgba(12, 16, 26, 0.58) 100%)",
        "--ev-sheet-bg": "rgba(18, 24, 36, 0.84)",
        "--ev-tile-bg": "rgba(255, 255, 255, 0.075)",
        "--ev-tile-hover": "rgba(255, 255, 255, 0.13)",
        "--ev-text": "#f8fafc",
        "--ev-muted": "#9fb0c7",
        "--ev-border": "rgba(255, 255, 255, 0.18)",
        "--ev-tile-border": "rgba(255, 255, 255, 0.14)",
        "--ev-track": "rgba(255, 255, 255, 0.12)",
        "--ev-shadow": "0 24px 54px rgba(0, 0, 0, 0.48), inset 0 1px 0 rgba(255, 255, 255, 0.24)",
        "--ev-aura-idle": "0.16",
        "--ev-aura-charge": "0.34",
      },
    },
    css: `
.ev-root .card {
  -webkit-backdrop-filter: blur(26px) saturate(175%);
  backdrop-filter: blur(26px) saturate(175%);
}
.ev-root .tile-battery,
.ev-root .kpi-tile,
.ev-root .action-btn,
.ev-root .loc-card,
.ev-root .sheet-card,
.ev-root .sheet-mini-kpi,
.ev-root .status-pill,
.ev-root .odo-pill {
  -webkit-backdrop-filter: blur(18px) saturate(165%);
  backdrop-filter: blur(18px) saturate(165%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.72), 0 8px 22px rgba(15, 23, 42, 0.08);
}
.ev-root.is-dark .tile-battery,
.ev-root.is-dark .kpi-tile,
.ev-root.is-dark .action-btn,
.ev-root.is-dark .loc-card,
.ev-root.is-dark .sheet-card,
.ev-root.is-dark .sheet-mini-kpi,
.ev-root.is-dark .status-pill,
.ev-root.is-dark .odo-pill {
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.20), 0 10px 26px rgba(0, 0, 0, 0.32);
}
.ev-root .sheet-box {
  -webkit-backdrop-filter: blur(28px) saturate(180%);
  backdrop-filter: blur(28px) saturate(180%);
  border-top: 1px solid rgba(255, 255, 255, 0.32);
}
.ev-root .route-pill,
.ev-root .icon-badge {
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.38);
}
`,
  },
  {
    id: "material-expressive",
    name: "Material Expressive",
    author: "EV Cockpit",
    description: "Material 3 Expressive tonal surfaces, generous radii, pill controls.",
    builtin: true,
    swatches: ["#e8edf4", "#ffffff", "#2563eb"],
    tokens: {
      light: {
        "--ev-radius": "32px",
        "--ev-tile-radius": "24px",
        "--ev-bg": "#edf1f7",
        "--ev-sheet-bg": "#f5f7fb",
        "--ev-tile-bg": "#ffffff",
        "--ev-tile-hover": "#e4ebf6",
        "--ev-text": "#191c22",
        "--ev-muted": "#5c6473",
        "--ev-border": "transparent",
        "--ev-tile-border": "transparent",
        "--ev-track": "#dbe2ee",
        "--ev-track-light": "#d0d9e8",
        "--ev-shadow": "0 2px 6px rgba(25, 28, 34, 0.05)",
        "--ev-aura-idle": "0.09",
        "--ev-aura-charge": "0.22",
      },
      dark: {
        "--ev-bg": "#111318",
        "--ev-sheet-bg": "#181b22",
        "--ev-tile-bg": "#212631",
        "--ev-tile-hover": "#2b3140",
        "--ev-text": "#e3e8f2",
        "--ev-muted": "#9aa4b8",
        "--ev-border": "transparent",
        "--ev-tile-border": "transparent",
        "--ev-track": "#2d3444",
        "--ev-track-light": "#363f52",
        "--ev-shadow": "0 2px 8px rgba(0, 0, 0, 0.35)",
        "--ev-aura-idle": "0.10",
        "--ev-aura-charge": "0.24",
      },
    },
    css: `
.ev-root .tiles-grid { --ev-gap: 11px; gap: 11px; }
.ev-root .card { padding: 18px 18px 25px 18px; }
.ev-root .tile-battery,
.ev-root .kpi-tile,
.ev-root .action-btn,
.ev-root .loc-card,
.ev-root .sheet-card,
.ev-root .sheet-mini-kpi {
  box-shadow: none;
  border-color: transparent;
}
.ev-root .icon-badge {
  border-radius: 999px;
  width: 32px;
  height: 32px;
}
.ev-root .action-btn {
  border-radius: 999px;
  padding: 10px 14px;
}
.ev-root .soc-big {
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.05em;
}
.ev-root .car-title {
  font-size: 22px;
  font-weight: 800;
  letter-spacing: -0.035em;
}
.ev-root .bar-track { height: 10px; border-radius: 999px; }
.ev-root .seg-tabs { border-radius: 999px; padding: 4px; border-color: transparent; background: var(--ev-track); }
.ev-root .seg-tab,
.ev-root .seg-tabs.has-slide-pill .ev-slide-pill { border-radius: 999px; }
.ev-root .sheet-cta,
.ev-root .chip-btn,
.ev-root .step-btn { border-radius: 999px; }
.ev-root .sheet-box { border-radius: 30px 30px 0 0; }
`,
  },
  {
    id: "retro",
    name: "Retro Digital",
    author: "EV Cockpit",
    description: "Sharp 80s digital cockpit with monospace numerals and LCD sheen.",
    builtin: true,
    swatches: ["#0d1110", "#161d1a", "#ffb020"],
    tokens: {
      light: {
        "--ev-radius": "6px",
        "--ev-tile-radius": "4px",
        "--ev-bg": "#d8dec8",
        "--ev-sheet-bg": "#d2d9c0",
        "--ev-tile-bg": "#e4e9d8",
        "--ev-tile-hover": "#edf1e3",
        "--ev-text": "#1b2419",
        "--ev-muted": "#4c5a46",
        "--ev-accent-fg": "#112014",
        "--ev-border": "#6f7d64",
        "--ev-tile-border": "#7b8a70",
        "--ev-track": "rgba(27, 36, 25, 0.16)",
        "--ev-track-light": "rgba(27, 36, 25, 0.22)",
        "--ev-shadow": "inset 0 0 0 1px rgba(255,255,255,0.45), 0 6px 18px rgba(27,36,25,0.16)",
        "--ev-aura-idle": "0.04",
        "--ev-aura-charge": "0.14",
      },
      dark: {
        "--ev-radius": "6px",
        "--ev-tile-radius": "4px",
        "--ev-bg": "#0b0f0d",
        "--ev-sheet-bg": "#0f1512",
        "--ev-tile-bg": "#131b17",
        "--ev-tile-hover": "#1b2620",
        "--ev-text": "#e6f5ea",
        "--ev-muted": "#7e9e8b",
        "--ev-border": "#2d4537",
        "--ev-tile-border": "#263b2f",
        "--ev-track": "rgba(255, 255, 255, 0.11)",
        "--ev-track-light": "rgba(255, 255, 255, 0.16)",
        "--ev-shadow": "0 14px 32px rgba(0, 0, 0, 0.58)",
        "--ev-aura-idle": "0.08",
        "--ev-aura-charge": "0.22",
      },
    },
    css: `
.ev-root .card::after {
  content: "";
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 3;
  opacity: 0.035;
  background: repeating-linear-gradient(
    0deg,
    transparent 0px,
    transparent 2px,
    currentColor 2px,
    currentColor 3px
  );
}
.ev-root .soc-big,
.ev-root .range-inline,
.ev-root .kpi-value,
.ev-root .odo-val,
.ev-root .temp-display,
.ev-root .sheet-mini-val {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Courier New", monospace;
  letter-spacing: -0.02em;
}
.ev-root .tile-battery,
.ev-root .kpi-tile,
.ev-root .action-btn,
.ev-root .loc-card,
.ev-root .sheet-card,
.ev-root .sheet-mini-kpi {
  box-shadow: none;
  border-width: 1px;
}
.ev-root .icon-badge,
.ev-root .status-pill,
.ev-root .odo-pill,
.ev-root .route-pill,
.ev-root .kpi-pill-tag,
.ev-root .bar-track,
.ev-root .bar-fill,
.ev-root .seg-tabs,
.ev-root .seg-tab,
.ev-root .chip-btn,
.ev-root .step-btn,
.ev-root .sheet-cta,
.ev-root .ev-slide-pill {
  border-radius: 4px !important;
}
.ev-root .car-title {
  text-transform: uppercase;
  letter-spacing: 0.05em;
  font-size: 17px;
}
.ev-root .bar-track { height: 10px; border: 1px solid var(--ev-tile-border); }
.ev-root .sheet-box { border-radius: 8px 8px 0 0; border-top: 2px solid var(--ev-border); }
`,
  },
];

export const BUILTIN_THEME_MAP = Object.fromEntries(BUILTIN_THEMES.map((t) => [t.id, t]));
