import { escHtml } from "../helpers/format.js";
import {
  deleteImportedTheme,
  exportThemeJson,
  getThemeRegistry,
  getThemeTemplateJson,
  normalizeThemeDef,
  parseThemeInput,
  saveImportedTheme,
  validateLocalThemeUrl,
} from "../themes/registry.js";

export const EditorThemesMixin = (Base) => class extends Base {
  _initThemeEditorState() {
    this._themeImportOpen = false;
    this._themeStatus = "";
    this._themeStatusOk = true;
    this._onThemesChangedEd = () => {
      if (this._built) this._renderThemeCard();
    };
  }

  _bindThemeCardEvents(root) {
    const toggleBtn = root.getElementById("ed-theme-import-toggle");
    if (toggleBtn) {
      toggleBtn.addEventListener("click", () => {
        this._themeImportOpen = !this._themeImportOpen;
        this._renderThemeCard();
      });
    }

    const fileBtn = root.getElementById("ed-theme-file-btn");
    const fileInp = root.getElementById("ed-theme-file-input");
    if (fileBtn && fileInp) {
      fileBtn.addEventListener("click", () => fileInp.click());
      fileInp.addEventListener("change", (ev) => {
        const file = ev.target?.files?.[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = () => {
          this._handleThemeImportRaw(String(reader.result || ""), file.name || "Imported Theme");
          fileInp.value = "";
        };
        reader.onerror = () => {
          this._setThemeStatus(this._t("ed_theme_import_err", { msg: "File read error" }), false);
        };
        reader.readAsText(file);
      });
    }

    const pasteApply = root.getElementById("ed-theme-paste-apply");
    const pasteArea = root.getElementById("ed-theme-paste-input");
    if (pasteApply && pasteArea) {
      pasteApply.addEventListener("click", () => {
        if (this._handleThemeImportRaw(pasteArea.value, "Custom Theme")) {
          pasteArea.value = "";
        }
      });
    }

    const urlBtn = root.getElementById("ed-theme-url-btn");
    const urlInp = root.getElementById("ed-theme-url-input");
    if (urlBtn && urlInp) {
      urlBtn.addEventListener("click", () => {
        const raw = String(urlInp.value || "").trim();
        const valid = validateLocalThemeUrl(raw);
        if (!valid) {
          this._setThemeStatus(this._t("ed_theme_url_invalid"), false);
          return;
        }
        this._emitConfig({
          ...this._config,
          design_theme: "custom-url",
          custom_theme: null,
          custom_theme_url: valid,
        });
        this._setThemeStatus(this._t("ed_theme_active_url", { url: valid }), true);
        this._renderThemeCard();
      });
    }

    const clearUrlBtn = root.getElementById("ed-theme-clear-url");
    if (clearUrlBtn) {
      clearUrlBtn.addEventListener("click", () => {
        this._emitConfig({
          ...this._config,
          design_theme: "default",
          custom_theme: null,
          custom_theme_url: "",
        });
        this._themeStatus = "";
        this._renderThemeCard();
      });
    }

    const exportBtn = root.getElementById("ed-theme-export-btn");
    if (exportBtn) {
      exportBtn.addEventListener("click", () => this._exportActiveTheme());
    }

    const tplBtn = root.getElementById("ed-theme-tpl-btn");
    if (tplBtn) {
      tplBtn.addEventListener("click", async () => {
        const tpl = getThemeTemplateJson();
        try {
          await navigator.clipboard?.writeText(tpl);
        } catch {
          if (pasteArea) {
            this._themeImportOpen = true;
            pasteArea.value = tpl;
            this._renderThemeCard();
          }
        }
        this._setThemeStatus(this._t("ed_theme_tpl_copied"), true);
      });
    }
  }

  _setThemeStatus(msg, ok = true) {
    this._themeStatus = msg || "";
    this._themeStatusOk = Boolean(ok);
    const el = this.shadowRoot?.getElementById("ed-theme-status");
    if (el) {
      el.textContent = this._themeStatus;
      el.classList.toggle("hidden", !this._themeStatus);
      el.classList.toggle("is-err", !this._themeStatusOk);
    }
  }

  _handleThemeImportRaw(raw, fallbackName) {
    try {
      const parsed = parseThemeInput(raw, fallbackName);
      const saved = saveImportedTheme(parsed);
      this._emitConfig({
        ...this._config,
        design_theme: saved.id,
        custom_theme: saved,
        custom_theme_url: "",
      });
      this._themeImportOpen = false;
      this._setThemeStatus(this._t("ed_theme_import_ok", { name: saved.name }), true);
      this._renderThemeCard();
      return true;
    } catch (err) {
      this._setThemeStatus(
        this._t("ed_theme_import_err", { msg: err?.message || "Invalid theme" }),
        false
      );
      return false;
    }
  }

  _exportActiveTheme() {
    const reg = getThemeRegistry();
    const curId = String(this._config?.design_theme || "default");
    const theme =
      this._config?.custom_theme && (curId === "custom" || curId === this._config.custom_theme.id)
        ? this._config.custom_theme
        : reg.get(curId);
    const json = exportThemeJson(theme);
    if (!json) return;
    const blob = new Blob([json], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${theme?.id || "ev-theme"}.ev-theme.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  _renderThemeCard() {
    const root = this.shadowRoot;
    if (!root) return;
    const grid = root.getElementById("ed-theme-grid");
    if (!grid) return;

    const setTxt = (id, key) => {
      const el = root.getElementById(id);
      if (el) el.textContent = this._t(key);
    };
    setTxt("ed-themes-title", "ed_themes_title");
    setTxt("ed-themes-sub", "ed_themes_sub");
    setTxt("ed-theme-import-lbl", "ed_theme_import_btn");
    setTxt("ed-theme-export-lbl", "ed_theme_export_btn");
    setTxt("ed-theme-tpl-lbl", "ed_theme_tpl_btn");
    setTxt("ed-theme-file-lbl", "ed_theme_file_btn");
    setTxt("ed-theme-paste-apply", "ed_theme_apply_btn");
    setTxt("ed-theme-url-lbl", "ed_theme_url_lbl");
    setTxt("ed-theme-url-btn", "ed_theme_url_load");
    setTxt("ed-theme-clear-url", "ed_theme_clear_url");
    setTxt("ed-theme-hint", "ed_theme_hint");

    const pasteArea = root.getElementById("ed-theme-paste-input");
    if (pasteArea) pasteArea.placeholder = this._t("ed_theme_paste_ph");
    const urlInp = root.getElementById("ed-theme-url-input");
    if (urlInp) {
      urlInp.placeholder = this._t("ed_theme_url_ph");
      if (root.activeElement !== urlInp) {
        urlInp.value = String(this._config?.custom_theme_url || "");
      }
    }

    const importBox = root.getElementById("ed-theme-import-box");
    if (importBox) importBox.classList.toggle("hidden", !this._themeImportOpen);

    const activeUrl = validateLocalThemeUrl(this._config?.custom_theme_url);
    const activeUrlBar = root.getElementById("ed-theme-active-url-bar");
    const activeUrlTxt = root.getElementById("ed-theme-active-url-txt");
    if (activeUrlBar && activeUrlTxt) {
      activeUrlBar.classList.toggle("hidden", !activeUrl);
      if (activeUrl) activeUrlTxt.textContent = this._t("ed_theme_active_url", { url: activeUrl });
    }

    const statusEl = root.getElementById("ed-theme-status");
    if (statusEl) {
      statusEl.textContent = this._themeStatus || "";
      statusEl.classList.toggle("hidden", !this._themeStatus);
      statusEl.classList.toggle("is-err", !this._themeStatusOk);
    }

    const themes = getThemeRegistry().list();
    if (this._config?.custom_theme && typeof this._config.custom_theme === "object") {
      try {
        const inlineDef = normalizeThemeDef(this._config.custom_theme, "imported");
        if (!themes.some((t) => t.id === inlineDef.id)) {
          themes.push(inlineDef);
        }
      } catch {
        // Ignore invalid inline object
      }
    }

    const activeId = activeUrl ? "" : String(this._config?.design_theme || "default");
    const badgeLabel = (src) =>
      src === "builtin"
        ? this._t("ed_theme_badge_builtin")
        : src === "plugin"
        ? this._t("ed_theme_badge_plugin")
        : this._t("ed_theme_badge_imported");

    grid.innerHTML = themes
      .map((t) => {
        const isActive = t.id === activeId;
        const sw = (Array.isArray(t.swatches) ? t.swatches : ["#f1f3f6", "#ffffff", "#34E887"])
          .slice(0, 3)
          .map((c) => `<span class="ed-theme-dot" style="background:${escHtml(c)};"></span>`)
          .join("");
        const delBtn =
          t.source === "imported"
            ? `<button type="button" class="ed-theme-del" data-del-theme="${escHtml(t.id)}" aria-label="${escHtml(this._t("ed_theme_del_aria"))}" title="${escHtml(this._t("ed_theme_del_aria"))}"><ha-icon icon="mdi:trash-can-outline"></ha-icon></button>`
            : "";
        return `
          <div class="ed-theme-card ${isActive ? "active" : ""}" data-theme-id="${escHtml(t.id)}" role="button" tabindex="0">
            <div class="ed-theme-card-top">
              <span class="ed-theme-swatches">${sw}</span>
              ${delBtn}
            </div>
            <div class="ed-theme-name">${escHtml(t.name)}</div>
            <div class="ed-theme-meta">${escHtml(badgeLabel(t.source))}</div>
          </div>`;
      })
      .join("");

    grid.querySelectorAll(".ed-theme-card").forEach((card) => {
      const selectTheme = () => {
        const id = card.dataset.themeId;
        const chosen = themes.find((x) => x.id === id);
        if (!chosen) return;
        const next = {
          ...this._config,
          design_theme: chosen.id,
          custom_theme_url: "",
          custom_theme: chosen.source === "imported" ? chosen : null,
        };
        this._emitConfig(next);
        this._themeStatus = "";
        this._renderThemeCard();
      };
      card.addEventListener("click", selectTheme);
      card.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectTheme();
        }
      });
    });

    grid.querySelectorAll(".ed-theme-del").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const delId = btn.dataset.delTheme;
        deleteImportedTheme(delId);
        if (this._config?.design_theme === delId) {
          this._emitConfig({
            ...this._config,
            design_theme: "default",
            custom_theme: null,
            custom_theme_url: "",
          });
        }
        this._renderThemeCard();
      });
    });
  }
};
