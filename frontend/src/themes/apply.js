// Mixin that resolves and applies the active design theme inside EvHeroCard's Shadow DOM.
import {
  compileThemeCss,
  getThemeRegistry,
  normalizeThemeDef,
  parseThemeInput,
  validateLocalThemeUrl,
} from "./registry.js";

const _localUrlCache = new Map();
const _localUrlInFlight = new Map();

export const ThemeApplyMixin = (Base) => class extends Base {
  _resolveActiveThemeDef() {
    const c = this._config || {};
    const wantedId = String(c.design_theme || "default").trim() || "default";

    // 1. Inline theme object in card config (synced across devices via Lovelace YAML)
    if (c.custom_theme && typeof c.custom_theme === "object") {
      try {
        const inlineDef = normalizeThemeDef(c.custom_theme, "imported");
        if (wantedId === "custom" || wantedId === inlineDef.id) {
          return inlineDef;
        }
      } catch {
        // Fall through to registry / default
      }
    }

    // 2. Local Home Assistant theme file (/local/... or /hacsfiles/...)
    const safeUrl = validateLocalThemeUrl(c.custom_theme_url);
    if (safeUrl) {
      const cached = _localUrlCache.get(safeUrl);
      if (cached) return cached;
      return getThemeRegistry().get("default");
    }

    // 3. Built-in, plugin-registered, or localStorage-imported theme
    return getThemeRegistry().get(wantedId);
  }

  async _loadLocalThemeUrl(rawUrl) {
    const safeUrl = validateLocalThemeUrl(rawUrl);
    if (!safeUrl || typeof fetch !== "function") return null;
    if (_localUrlCache.has(safeUrl)) return _localUrlCache.get(safeUrl);
    if (_localUrlInFlight.has(safeUrl)) return _localUrlInFlight.get(safeUrl);

    const task = (async () => {
      try {
        const res = await fetch(safeUrl, { credentials: "same-origin", cache: "no-store" });
        if (!res.ok) return null;
        const text = await res.text();
        const fileName = safeUrl.split("/").pop()?.split("?")[0] || "Local Theme";
        const parsed = parseThemeInput(text, fileName);
        _localUrlCache.set(safeUrl, parsed);
        if (validateLocalThemeUrl(this._config?.custom_theme_url) === safeUrl) {
          this._applyDesignTheme();
        }
        return parsed;
      } catch {
        return null;
      } finally {
        _localUrlInFlight.delete(safeUrl);
      }
    })();

    _localUrlInFlight.set(safeUrl, task);
    return task;
  }

  _applyDesignTheme() {
    const root = this.shadowRoot;
    if (!root) return;
    const styleEl = root.getElementById("ev-design-theme-style");
    const rootEl = root.getElementById("ev-root");
    const c = this._config || {};

    const safeUrl = validateLocalThemeUrl(c.custom_theme_url);
    if (safeUrl && !_localUrlCache.has(safeUrl)) {
      this._loadLocalThemeUrl(safeUrl);
    }

    const def = this._resolveActiveThemeDef();
    const themeId = def?.id || "default";
    this.setAttribute("data-design-theme", themeId);
    if (rootEl) rootEl.setAttribute("data-design-theme", themeId);
    if (styleEl) {
      styleEl.textContent = compileThemeCss(def);
    }
  }
};
