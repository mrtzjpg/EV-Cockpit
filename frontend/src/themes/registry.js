// Pure EV Cockpit Theme Registry, Validator, Parser & Compiler.
// No DOM dependency required for parsing/sanitizing/compiling (safe for Node unit tests).
import { BUILTIN_THEMES, BUILTIN_THEME_MAP } from "./presets.js";

export const THEME_SCHEMA_ID = "ev-cockpit-theme/v1";
export const IMPORTED_THEMES_STORAGE_KEY = "ev_cockpit_imported_themes_v1";

const TOKEN_NAME_RE = /^--ev-[a-z0-9-]+$/i;
const THEME_ID_BAD_RE = /[^a-z0-9_-]+/g;

export function sanitizeThemeId(rawId, fallback = "custom-theme") {
  const cleaned = String(rawId || "")
    .trim()
    .toLowerCase()
    .replace(/\s+/g, "-")
    .replace(THEME_ID_BAD_RE, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48);
  return cleaned || fallback;
}

export function sanitizeTokenMap(rawTokens) {
  const out = {};
  if (!rawTokens || typeof rawTokens !== "object" || Array.isArray(rawTokens)) {
    return out;
  }
  for (const [key, val] of Object.entries(rawTokens)) {
    const k = String(key || "").trim();
    if (!TOKEN_NAME_RE.test(k)) continue;
    const v = String(val ?? "").trim();
    if (!v || v.length > 260) continue;
    if (/[;{}<>]/.test(v)) continue;
    if (/javascript\s*:|expression\s*\(|@import|url\s*\(\s*['"]?\s*(?:https?:|\/\/)/i.test(v)) continue;
    out[k] = v;
  }
  return out;
}

export function sanitizeThemeCss(rawCss) {
  if (typeof rawCss !== "string") return "";
  let css = rawCss.slice(0, 64000);
  css = css.replace(/<\/?\s*style\b[^>]*>/gi, "");
  css = css.replace(/@import\b[^;]*;?/gi, "");
  css = css.replace(/expression\s*\([^)]*\)/gi, "");
  css = css.replace(/javascript\s*:[^;}"']*/gi, "");
  css = css.replace(/url\(\s*(['"]?)\s*(?:https?:|\/\/)[^)]*\)/gi, "none");
  css = css.replace(/behavior\s*:[^;}"']*/gi, "");
  return css.trim();
}

export function validateLocalThemeUrl(rawUrl) {
  const raw = String(rawUrl || "").trim();
  if (!raw) return "";
  if (/^[a-z][a-z0-9+.-]*:/i.test(raw)) return "";
  if (raw.startsWith("//")) return "";
  const noQuery = raw.split("?")[0].split("#")[0];
  if (noQuery.includes("..") || noQuery.includes("\\")) return "";
  if (!noQuery.startsWith("/local/") && !noQuery.startsWith("/hacsfiles/")) return "";
  if (!/\.(?:css|json)$/i.test(noQuery)) return "";
  return raw;
}

function extractCssMeta(cssText) {
  const readTag = (tag) => {
    const m = cssText.match(new RegExp(`\\/\\*\\s*@${tag}\\s*:\\s*([^\\n*]+?)\\s*\\*\\/`, "i"));
    return m ? m[1].trim() : "";
  };
  return {
    id: readTag("id"),
    name: readTag("name"),
    author: readTag("author"),
    description: readTag("description"),
    swatches: readTag("swatches")
      .split(",")
      .map((s) => s.trim())
      .filter((s) => /^#[0-9a-f]{3,8}$/i.test(s) || /^rgba?\(/i.test(s))
      .slice(0, 4),
  };
}

function inferSwatches(tokens, fallback = ["#f1f3f6", "#ffffff", "#34E887"]) {
  const light = tokens?.light || {};
  const dark = tokens?.dark || {};
  const bg = light["--ev-bg"] || dark["--ev-bg"] || fallback[0];
  const tile = light["--ev-tile-bg"] || dark["--ev-tile-bg"] || fallback[1];
  const accent = light["--ev-accent"] || dark["--ev-accent"] || fallback[2];
  return [bg, tile, accent].map((s) => (String(s).includes("gradient") ? fallback[0] : s));
}

export function normalizeThemeDef(def, source = "plugin") {
  if (!def || typeof def !== "object") {
    throw new Error("Theme definition must be an object.");
  }
  const name = String(def.name || def.label || def.id || "Custom Theme").trim().slice(0, 64);
  const id = sanitizeThemeId(def.id || name);
  const light = sanitizeTokenMap(def.tokens?.light || def.light);
  const dark = sanitizeTokenMap(def.tokens?.dark || def.dark);
  const css = sanitizeThemeCss(def.css || "");
  if (!Object.keys(light).length && !Object.keys(dark).length && !css && source !== "builtin") {
    throw new Error("Theme contains no valid --ev-* tokens or CSS rules.");
  }
  const rawSwatches = Array.isArray(def.swatches)
    ? def.swatches.map((s) => String(s || "").trim()).filter(Boolean).slice(0, 4)
    : [];
  const swatches = rawSwatches.length >= 2 ? rawSwatches : inferSwatches({ light, dark });
  return {
    schema: THEME_SCHEMA_ID,
    id,
    name: name || id,
    author: String(def.author || "").trim().slice(0, 64),
    description: String(def.description || "").trim().slice(0, 180),
    builtin: source === "builtin",
    source,
    swatches,
    tokens: { light, dark },
    css,
  };
}

export function parseThemeInput(raw, fallbackName = "Custom Theme") {
  const text = String(raw || "").trim();
  if (!text) {
    throw new Error("Theme input is empty.");
  }
  if (text.startsWith("{")) {
    let parsed;
    try {
      parsed = JSON.parse(text);
    } catch {
      throw new Error("Invalid JSON syntax.");
    }
    return normalizeThemeDef(
      {
        ...parsed,
        name: parsed.name || parsed.label || fallbackName,
      },
      "imported"
    );
  }
  const meta = extractCssMeta(text);
  const css = sanitizeThemeCss(text);
  if (!css) {
    throw new Error("Theme CSS is empty after sanitization.");
  }
  const baseName = meta.name || fallbackName.replace(/\.(?:css|json)$/i, "") || "Custom Theme";
  return normalizeThemeDef(
    {
      id: meta.id || baseName,
      name: baseName,
      author: meta.author || "Local CSS",
      description: meta.description || "",
      swatches: meta.swatches,
      tokens: { light: {}, dark: {} },
      css,
    },
    "imported"
  );
}

export function compileThemeCss(themeDef) {
  if (!themeDef || themeDef.id === "default") return "";
  const parts = [];
  const lightTokens = sanitizeTokenMap(themeDef.tokens?.light);
  const darkTokens = sanitizeTokenMap(themeDef.tokens?.dark);
  const lightEntries = Object.entries(lightTokens);
  const darkEntries = Object.entries(darkTokens);

  if (lightEntries.length) {
    const body = lightEntries.map(([k, v]) => `  ${k}: ${v};`).join("\n");
    parts.push(`.ev-root {\n${body}\n}`);
  }
  if (darkEntries.length) {
    const body = darkEntries.map(([k, v]) => `  ${k}: ${v};`).join("\n");
    parts.push(`:host([data-theme="dark"]) .ev-root,\n.ev-root.is-dark {\n${body}\n}`);
  }
  const safeCss = sanitizeThemeCss(themeDef.css || "");
  if (safeCss) parts.push(safeCss);
  // Always protect core utility hiding rule so themes cannot accidentally break hidden panes
  parts.push(".hidden { display: none !important; }");
  return parts.join("\n\n");
}

export function exportThemeJson(themeDef) {
  const src = typeof themeDef === "string" ? BUILTIN_THEME_MAP[themeDef] || getThemeRegistry().get(themeDef) : themeDef;
  if (!src) return "";
  const payload = {
    schema: THEME_SCHEMA_ID,
    id: sanitizeThemeId(src.id || src.name),
    name: String(src.name || src.id || "Custom Theme"),
    author: String(src.author || ""),
    description: String(src.description || ""),
    swatches: Array.isArray(src.swatches) ? src.swatches.slice(0, 4) : [],
    tokens: {
      light: sanitizeTokenMap(src.tokens?.light),
      dark: sanitizeTokenMap(src.tokens?.dark),
    },
    css: sanitizeThemeCss(src.css || ""),
  };
  return JSON.stringify(payload, null, 2);
}

export function getThemeTemplateJson() {
  return JSON.stringify(
    {
      schema: THEME_SCHEMA_ID,
      id: "my-custom-theme",
      name: "My Custom Theme",
      author: "Your Name",
      description: "Short description of your theme.",
      swatches: ["#e2e8f0", "#ffffff", "#8b5cf6"],
      tokens: {
        light: {
          "--ev-radius": "26px",
          "--ev-tile-radius": "16px",
          "--ev-bg": "#eef2ff",
          "--ev-sheet-bg": "#f5f7ff",
          "--ev-tile-bg": "#ffffff",
          "--ev-tile-hover": "#f1f5ff",
          "--ev-text": "#1e1b4b",
          "--ev-muted": "#6366f1",
          "--ev-border": "rgba(99, 102, 241, 0.16)",
          "--ev-tile-border": "rgba(99, 102, 241, 0.14)",
        },
        dark: {
          "--ev-bg": "#0f1021",
          "--ev-sheet-bg": "#15172e",
          "--ev-tile-bg": "#1e213f",
          "--ev-tile-hover": "#282c52",
          "--ev-text": "#eef2ff",
          "--ev-muted": "#a5b4fc",
          "--ev-border": "rgba(165, 180, 252, 0.18)",
          "--ev-tile-border": "rgba(165, 180, 252, 0.14)",
        },
      },
      css: ".ev-root .tile-battery { border-width: 1px; }",
    },
    null,
    2
  );
}

const _pluginThemes = new Map();

function hasLocalStorage() {
  try {
    return typeof localStorage !== "undefined" && localStorage !== null;
  } catch {
    return false;
  }
}

export function loadImportedThemes() {
  if (!hasLocalStorage()) return [];
  try {
    const raw = localStorage.getItem(IMPORTED_THEMES_STORAGE_KEY);
    if (!raw) return [];
    const arr = JSON.parse(raw);
    if (!Array.isArray(arr)) return [];
    const out = [];
    for (const item of arr) {
      try {
        out.push(normalizeThemeDef(item, "imported"));
      } catch {
        // Ignore corrupted entries
      }
    }
    return out;
  } catch {
    return [];
  }
}

function notifyThemesChanged() {
  if (typeof window !== "undefined" && typeof window.dispatchEvent === "function") {
    window.dispatchEvent(new CustomEvent("ev-cockpit-themes-changed"));
  }
}

export function saveImportedTheme(def) {
  const norm = normalizeThemeDef(def, "imported");
  if (BUILTIN_THEME_MAP[norm.id]) {
    norm.id = sanitizeThemeId(`${norm.id}-custom`);
  }
  if (hasLocalStorage()) {
    const existing = loadImportedThemes().filter((t) => t.id !== norm.id);
    existing.push(norm);
    localStorage.setItem(IMPORTED_THEMES_STORAGE_KEY, JSON.stringify(existing));
  }
  notifyThemesChanged();
  return norm;
}

export function deleteImportedTheme(themeId) {
  const id = sanitizeThemeId(themeId, "");
  if (!id || !hasLocalStorage()) return false;
  const existing = loadImportedThemes();
  const next = existing.filter((t) => t.id !== id);
  if (next.length === existing.length) return false;
  localStorage.setItem(IMPORTED_THEMES_STORAGE_KEY, JSON.stringify(next));
  notifyThemesChanged();
  return true;
}

export function getThemeRegistry() {
  return {
    version: "1",
    register(def) {
      const norm = normalizeThemeDef(def, "plugin");
      if (BUILTIN_THEME_MAP[norm.id]) {
        throw new Error(`Cannot overwrite built-in theme "${norm.id}".`);
      }
      _pluginThemes.set(norm.id, norm);
      notifyThemesChanged();
      return norm;
    },
    unregister(id) {
      const ok = _pluginThemes.delete(sanitizeThemeId(id, ""));
      if (ok) notifyThemesChanged();
      return ok;
    },
    list() {
      const imported = loadImportedThemes();
      const map = new Map();
      for (const t of BUILTIN_THEMES) map.set(t.id, { ...t, source: "builtin" });
      for (const t of _pluginThemes.values()) map.set(t.id, t);
      for (const t of imported) map.set(t.id, t);
      return Array.from(map.values());
    },
    get(id) {
      const key = String(id || "default").trim();
      if (BUILTIN_THEME_MAP[key]) return { ...BUILTIN_THEME_MAP[key], source: "builtin" };
      if (_pluginThemes.has(key)) return _pluginThemes.get(key);
      const imported = loadImportedThemes();
      return imported.find((t) => t.id === key) || { ...BUILTIN_THEME_MAP.default, source: "builtin" };
    },
    parseThemeInput,
    compileThemeCss,
    exportThemeJson,
    templateJson: getThemeTemplateJson,
    saveImportedTheme,
    deleteImportedTheme,
    validateLocalThemeUrl,
  };
}

export function installGlobalThemeRegistry() {
  if (typeof window === "undefined") return;
  if (!window.evCockpitThemes) {
    window.evCockpitThemes = getThemeRegistry();
  }
}
