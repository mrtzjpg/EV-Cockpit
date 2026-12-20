export const BuildDomMixin = (Base) => class extends Base {
  _buildDOM() {
    const c = this._config;
    const layoutClass = `layout-${c.layout || "auto"}`;
    const posClass = `car-${c.car_position || "left"}`;
    const accent = c.accent_color || "#34E887";
    const fontStack =
      c.use_kodchasan !== false
        ? `'Kodchasan', system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`
        : `var(--paper-font-body1_-_font-family, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif)`;

    this._lastLocaleKey = "";
    this.shadowRoot.innerHTML = `
${[
      this._domStylesPart1({ layoutClass, posClass, accent, fontStack }),
      this._domStylesPart2(),
      this._domStylesPart3(),
      this._domStylesPart4(),
      this._domStylesPart5(),
      `<style id="ev-design-theme-style"></style>`,
      this._domHtmlPart1({ layoutClass, posClass, accent, fontStack }),
      this._domHtmlPart2(),
      this._domHtmlPart3(),
      this._domHtmlPart4(),
      this._domHtmlPart5(),
    ].join("\n")}
      `;

    const root = this.shadowRoot;
    this._bindCoreAndCommunityEvents(root);
    this._bindBatteryAndChargeEvents(root);
    this._bindCostStatsTripAndClimateEvents(root);

    this._currentImgSrc = "";
    this._built = true;
    this._syncThemeClass();
    if (typeof this._applyDesignTheme === "function") this._applyDesignTheme();
    this._installEmojiIconObserver();
    if (!this._introPlayedOnce && this._animationsEnabled()) {
      this._introPlayedOnce = true;
      requestAnimationFrame(() => {
        const rootEl = this.shadowRoot?.getElementById("ev-root");
        if (rootEl) this._animateContainerMotion(rootEl, { isMainCard: true, countUp: false });
      });
    }
  }
};
