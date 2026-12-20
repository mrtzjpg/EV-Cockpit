import { KM_PER_MILE } from "../constants.js";
import { escHtml, fmtNum } from "../helpers/format.js";
import { getLocalizedMonths } from "../i18n/index.js";

const PERS_ICONS = {
  highway_glider: "mdi:highway",
  city_regen: "mdi:city-variant-outline",
  fast_charger: "mdi:lightning-bolt",
  solar_hunter: "mdi:solar-power-variant-outline",
  comfort_captain: "mdi:snowflake-thermometer",
  roadtrip_explorer: "mdi:compass-rose",
  balanced_ev: "mdi:car-electric",
};

export const WrappedSheetMixin = (Base) => class extends Base {
  _bindWrappedEvents(root) {
    root.getElementById("st-wrapped-btn")?.addEventListener("click", () => this._openWrappedSheet("year", ""));

    root.getElementById("wrapped-hero-open")?.addEventListener("click", () => {
      const b = this._integrationEntry?.wrapped_banner;
      if (b) this._openWrappedSheet(b.mode, b.period);
    });
    root.getElementById("wrapped-hero-dismiss")?.addEventListener("click", (e) => {
      e.stopPropagation();
      const b = this._integrationEntry?.wrapped_banner;
      if (b?.key) {
        try { localStorage.setItem(`ev_wrapped_dismissed_${b.key}`, "1"); } catch {}
      }
      root.getElementById("wrapped-hero-banner")?.classList.add("hidden");
    });

    root.querySelectorAll("#wr-mode-toggle .mini-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.dataset.wrmode === "month" ? "month" : "year";
        if (mode !== this._wrappedMode) this._openWrappedSheet(mode, "");
      });
    });

    root.getElementById("wr-period-sel")?.addEventListener("change", (e) => {
      this._openWrappedSheet(this._wrappedMode || "year", e.target.value);
    });

    root.getElementById("wr-prev-btn")?.addEventListener("click", () => this._stepWrappedSlide(-1));
    root.getElementById("wr-next-btn")?.addEventListener("click", () => this._stepWrappedSlide(1));

    const stage = root.getElementById("wr-stage");
    if (stage) {
      let sx = 0;
      let sy = 0;
      stage.addEventListener("touchstart", (e) => {
        sx = e.touches?.[0]?.clientX || 0;
        sy = e.touches?.[0]?.clientY || 0;
      }, { passive: true });
      stage.addEventListener("touchend", (e) => {
        const dx = (e.changedTouches?.[0]?.clientX || 0) - sx;
        const dy = (e.changedTouches?.[0]?.clientY || 0) - sy;
        if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.2) {
          this._stepWrappedSlide(dx < 0 ? 1 : -1);
        }
      }, { passive: true });
      stage.addEventListener("click", (e) => {
        if (e.target.closest("button, select, input, label, a, canvas, .wr-quiz-card")) return;
        const rect = stage.getBoundingClientRect();
        const relX = (e.clientX - rect.left) / Math.max(1, rect.width);
        if (relX < 0.28) this._stepWrappedSlide(-1);
        else if (relX > 0.72) this._stepWrappedSlide(1);
      });
    }

    const dlg = root.getElementById("sheet-wrapped");
    if (dlg) {
      dlg.addEventListener("keydown", (e) => {
        if (e.key === "ArrowRight") this._stepWrappedSlide(1);
        else if (e.key === "ArrowLeft") this._stepWrappedSlide(-1);
      });
    }
  }

  _syncWrappedBanner() {
    const bannerEl = this.shadowRoot?.getElementById("wrapped-hero-banner");
    const txtEl = this.shadowRoot?.getElementById("wrapped-hero-text");
    if (!bannerEl || !txtEl) return;
    const b = this._integrationEntry?.wrapped_banner;
    if (!b || !b.key) {
      bannerEl.classList.add("hidden");
      return;
    }
    let dismissed = false;
    try { dismissed = localStorage.getItem(`ev_wrapped_dismissed_${b.key}`) === "1"; } catch {}
    if (dismissed) {
      bannerEl.classList.add("hidden");
      return;
    }
    const key = b.mode === "year"
      ? (b.is_preview ? "wr_banner_year_prev" : "wr_banner_year_fin")
      : "wr_banner_month";
    txtEl.textContent = this._t(key, { p: b.period });
    bannerEl.classList.remove("hidden");
  }

  async _openWrappedSheet(mode = "year", period = "") {
    const dlg = this.shadowRoot?.getElementById("sheet-wrapped");
    if (!dlg || !this._integrationEntry?.entry_id) return;

    this._wrappedMode = mode === "month" ? "month" : "year";
    this._wrappedSlideIdx = 0;
    this._wrappedQuizAnswers = {};
    this._wrappedAspect = this._wrappedAspect || (this._wrappedMode === "year" ? "9:16" : "4:5");
    this._wrappedPrivacy = this._wrappedPrivacy !== false;
    this._wrappedPosterPalette = this._wrappedPosterPalette || "auto";

    this.shadowRoot.querySelectorAll("#wr-mode-toggle .mini-pill").forEach((b) => {
      b.classList.toggle("active", b.dataset.wrmode === this._wrappedMode);
    });
    if (!dlg.open) this._showSheetModal(dlg);

    const content = this.shadowRoot.getElementById("wr-slide-content");
    const prog = this.shadowRoot.getElementById("wr-progress");
    const shell = this.shadowRoot.getElementById("wr-story-shell");
    if (shell) shell.setAttribute("data-wr-theme", "emerald");
    if (content) {
      content.innerHTML = `<div class="wr-empty"><ha-icon icon="mdi:loading" class="set-spin"></ha-icon><span>${escHtml(this._t("wr_loading"))}</span></div>`;
    }
    if (prog) prog.innerHTML = "";

    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/get_wrapped",
        entry_id: this._integrationEntry.entry_id,
        mode: this._wrappedMode,
        period: String(period || ""),
      });
      this._wrappedData = res?.wrapped || null;
      const subEl = this.shadowRoot.getElementById("wr-sub");
      if (subEl && this._wrappedData?.vehicle_name) {
        subEl.textContent = this._wrappedData.vehicle_name;
      }
      this._populateWrappedPeriods();
      this._wrappedSlides = this._buildWrappedSlides(this._wrappedData);
      this._renderWrappedSlide();
    } catch (err) {
      if (content) content.innerHTML = `<div class="wr-empty">${escHtml(this._t("wr_load_err"))}</div>`;
      console.warn("[ev-hero-card] get_wrapped failed:", err);
    }
  }

  _populateWrappedPeriods() {
    const sel = this.shadowRoot?.getElementById("wr-period-sel");
    const d = this._wrappedData;
    if (!sel || !d) return;
    const list = d.mode === "month" ? (d.available_months || []) : (d.available_years || []);
    sel.innerHTML = list.map((p) => `<option value="${escHtml(p)}" ${p === d.period ? "selected" : ""}>${escHtml(p)}</option>`).join("");
  }

  _wrDist(km) {
    const imp = Boolean(this._wrappedData?.is_imperial);
    return `${fmtNum(imp ? (km || 0) / KM_PER_MILE : (km || 0), 0)} ${imp ? "mi" : "km"}`;
  }

  _wrCons(kwh100) {
    if (kwh100 == null || !Number.isFinite(Number(kwh100))) return "–";
    const imp = Boolean(this._wrappedData?.is_imperial);
    if (imp) return `${fmtNum(100 / (Number(kwh100) / KM_PER_MILE), 2)} mi/kWh`;
    return `${fmtNum(Number(kwh100), 1)} kWh/100 km`;
  }

  _wrTemp(c) {
    if (c == null || !Number.isFinite(Number(c))) return "–";
    const isF = this._isFahrenheit ? this._isFahrenheit() : Boolean(this._wrappedData?.is_imperial);
    return isF ? `${fmtNum(Number(c) * 1.8 + 32, 1)} °F` : `${fmtNum(Number(c), 1)} °C`;
  }

  _wrSignedPct(v) {
    if (v == null || !Number.isFinite(Number(v))) return "–";
    return `${v >= 0 ? "+" : ""}${Math.round(v)} %`;
  }

  _stepWrappedSlide(delta) {
    const slides = this._wrappedSlides || [];
    if (!slides.length) return;
    const nxt = this._wrappedSlideIdx + delta;
    if (nxt >= slides.length) {
      this.shadowRoot?.getElementById("sheet-wrapped")?.close();
      return;
    }
    this._wrappedSlideIdx = Math.max(0, nxt);
    this._renderWrappedSlide();
  }

  _animateWrappedNumbers(container) {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) return;
    container.querySelectorAll("[data-wr-count]").forEach((el) => {
      const target = Number(el.dataset.wrCount);
      const suffix = el.dataset.wrSuffix || "";
      const digits = Number(el.dataset.wrDigits || 0);
      if (!Number.isFinite(target) || target === 0) return;
      const dur = 540;
      const t0 = performance.now();
      const step = (now) => {
        const p = Math.min(1, (now - t0) / dur);
        const eased = 1 - Math.pow(1 - p, 3);
        el.textContent = `${fmtNum(target * eased, digits)}${suffix}`;
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
  }

  _renderQuizBox(quizId) {
    const d = this._wrappedData;
    const q = (d?.quizzes || []).find((x) => x.id === quizId);
    if (!q) return "";
    const lang = this._lang ? this._lang() : "de";
    const monthsFull = getLocalizedMonths(lang, false);
    const chosen = this._wrappedQuizAnswers[quizId];
    const qTitle = quizId === "distance"
      ? this._t("wr_quiz_dist_q", { p: d.period })
      : this._t(`wr_quiz_${quizId}_q`);

    const btns = (q.options || []).map((opt, idx) => {
      const lbl = quizId === "top_month" ? (monthsFull[opt.month_idx] || opt.label) : opt.label;
      let cls = "wr-quiz-btn clickable";
      let icon = "mdi:checkbox-blank-circle-outline";
      if (chosen !== undefined) {
        if (idx === q.correct_idx) {
          cls += " is-correct";
          icon = "mdi:check-circle";
        } else if (idx === chosen) {
          cls += " is-wrong";
          icon = "mdi:close-circle";
        }
      }
      return `<button type="button" class="${cls}" data-wr-quiz="${escHtml(quizId)}" data-wr-opt="${idx}" ${chosen !== undefined ? "disabled" : ""}>
        <ha-icon icon="${icon}"></ha-icon><span>${escHtml(lbl)}</span>
      </button>`;
    }).join("");

    let fb = "";
    if (chosen !== undefined) {
      const ok = chosen === q.correct_idx;
      const corrOpt = q.options[q.correct_idx];
      const corrLbl = quizId === "top_month" ? (monthsFull[corrOpt?.month_idx] || corrOpt?.label) : corrOpt?.label;
      fb = `<div class="wr-quiz-fb ${ok ? "is-ok" : ""}">
        <ha-icon icon="${ok ? "mdi:party-popper" : "mdi:lightbulb-on-outline"}"></ha-icon>
        <span>${escHtml(ok ? this._t("wr_quiz_ok") : `${this._t("wr_quiz_miss")} ${corrLbl}`)}</span>
      </div>`;
    }
    const skipBtn = chosen === undefined
      ? `<button type="button" class="wr-quiz-skip clickable" data-wr-reveal="${escHtml(quizId)}">${escHtml(this._t("wr_skip_quiz"))}</button>`
      : "";
    return `<div class="wr-quiz-card wr-anim" style="--d:1">
      <div class="wr-quiz-head">
        <span class="wr-quiz-tag"><ha-icon icon="mdi:help-circle-outline"></ha-icon>${escHtml(this._t("wr_quiz_tag"))}</span>
        ${skipBtn}
      </div>
      <div class="wr-quiz-q">${escHtml(qTitle)}</div>
      <div class="wr-quiz-opts">${btns}</div>
      ${fb}
    </div>`;
  }

  _buildWrappedSlides(d) {
    if (!d || ((d.totals?.trips || 0) === 0 && (d.charging?.count || 0) === 0)) {
      return [{ id: "empty", theme: "emerald", render: () => `<div class="wr-empty"><ha-icon icon="mdi:car-outline"></ha-icon><span>${escHtml(this._t("wr_no_data"))}</span></div>` }];
    }
    const lang = this._lang ? this._lang() : "de";
    const monthsFull = getLocalizedMonths(lang, false);
    const monthsShort = getLocalizedMonths(lang, true);
    const cur = d.currency_symbol || "€";
    const imp = Boolean(d.is_imperial);
    const b = d.comparisons?.benchmark || {};
    const t = d.totals || {};
    const ch = d.charging || {};
    const rec = d.records || {};
    const cmp = d.comparisons || {};
    const heroDistVal = imp ? (t.km || 0) / KM_PER_MILE : (t.km || 0);
    const distUnit = imp ? " mi" : " km";

    const renderShare = () => `
      <div class="wr-slide is-center is-share">
        <div class="wr-kicker wr-anim" style="--d:0"><ha-icon icon="mdi:share-variant-outline"></ha-icon>${escHtml(this._t("wr_share_k"))}</div>
        <div class="wr-share-layout">
          <div class="wr-share-preview wr-anim" style="--d:1"><canvas id="wr-preview-canvas"></canvas></div>
          <div class="wr-share-side">
            <div class="wr-share-controls wr-anim" style="--d:2">
              <div class="wr-mode-toggle" id="wr-aspect-toggle">
                <button type="button" class="mini-pill ${this._wrappedAspect === "9:16" ? "active" : ""}" data-wraspect="9:16">9:16 Story</button>
                <button type="button" class="mini-pill ${this._wrappedAspect === "4:5" ? "active" : ""}" data-wraspect="4:5">4:5 Post</button>
              </div>
              <div class="wr-swatches" id="wr-palette-swatches">
                ${[["auto", "linear-gradient(135deg,#34e887,#8b5cf6,#fbbf24)"], ["emerald", "#34e887"], ["violet", "#ec4899"], ["sunset", "#fbbf24"], ["ocean", "#38bdf8"]].map(([id, bg]) =>
                  `<button type="button" class="wr-swatch clickable ${this._wrappedPosterPalette === id ? "active" : ""}" data-wrpal="${id}" style="background:${bg}" aria-label="${id}"></button>`
                ).join("")}
              </div>
              <label class="wr-priv-row">
                <input type="checkbox" id="wr-priv-cb" ${this._wrappedPrivacy ? "checked" : ""} />
                <span>${escHtml(this._t("wr_share_priv"))}</span>
              </label>
            </div>
            <div class="wr-share-btns wr-anim" style="--d:3">
              <button type="button" class="wr-nav-btn is-primary clickable" id="wr-dl-btn">
                <ha-icon icon="mdi:download"></ha-icon><span>${escHtml(this._t("wr_dl_png"))}</span>
              </button>
              <button type="button" class="wr-nav-btn clickable" id="wr-share-btn">
                <ha-icon icon="mdi:share-variant-outline"></ha-icon><span>${escHtml(this._t("wr_share_native"))}</span>
              </button>
            </div>
          </div>
        </div>
      </div>`;

    // ===== MONTHLY: COMPACT 3 SLIDES (incl. Prior-Month Compare & YTD Balance) =====
    if (d.mode === "month") {
      const pm = d.prev_month_compare;
      const ytd = d.ytd;
      const mIdx = Math.max(0, Math.min(11, parseInt(String(d.period || "").slice(5, 7), 10) - 1 || 0));
      const mShort = monthsShort[mIdx] || String(d.period || "").slice(5, 7);
      const pmDeltaCons = pm?.delta_cons != null
        ? (imp
          ? `${pm.delta_cons <= 0 ? "+" : ""}${fmtNum((pm.prev_cons && t.avg_cons_kwh_100) ? (100 / (t.avg_cons_kwh_100 / KM_PER_MILE)) - (100 / (pm.prev_cons / KM_PER_MILE)) : 0, 2)} mi/kWh`
          : `${pm.delta_cons >= 0 ? "+" : ""}${fmtNum(pm.delta_cons, 1)} kWh/100`)
        : "–";
      const pmDeltaKm = pm?.delta_km != null
        ? `${pm.delta_km >= 0 ? "+" : "-"}${this._wrDist(Math.abs(pm.delta_km))}${pm.delta_km_pct != null ? ` (${this._wrSignedPct(pm.delta_km_pct)})` : ""}`
        : "–";

      return [
        {
          id: "m_overview",
          theme: "emerald",
          render: () => `
            <div class="wr-slide is-center">
              <div class="wr-slide-ico sm wr-anim" style="--d:0"><ha-icon icon="mdi:map-marker-distance"></ha-icon></div>
              <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_m_overview_k"))} · ${escHtml(d.period)}</div>
              <div class="wr-hero-num wr-anim" style="--d:1" data-wr-count="${heroDistVal}" data-wr-suffix="${distUnit}" data-wr-digits="0">${escHtml(this._wrDist(t.km))}</div>
              <div class="wr-sub wr-anim" style="--d:1">${escHtml(this._t("wr_s_trips_sub", { n: t.trips, h: fmtNum((t.drive_min || 0) / 60, 1) }))}</div>
              <div class="wr-stat-grid wr-anim" style="--d:2">
                <div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:leaf"></ha-icon>${escHtml(this._t("avg_cons_lbl"))}</div><div class="wr-stat-val">${escHtml(this._wrCons(t.avg_cons_kwh_100))}</div></div>
                <div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:medal-outline"></ha-icon>${escHtml(this._t("wr_score_lbl"))}</div><div class="wr-stat-val">${t.avg_score != null ? `${t.avg_score}/100` : "–"}</div></div>
              </div>
              ${pm?.has_data ? `
                <div class="wr-bench-list wr-anim" style="--d:3">
                  <div class="wr-stat-lbl" style="padding:0 2px;"><ha-icon icon="mdi:compare-horizontal"></ha-icon>${escHtml(this._t("wr_m_vs_prev", { p: pm.prev_period }))}</div>
                  <div class="wr-bench-row"><span>${escHtml(this._t("wr_s_dist_k"))}</span><b>${escHtml(pmDeltaKm)}</b></div>
                  <div class="wr-bench-row"><span>${escHtml(this._t("avg_cons_lbl"))}</span><b>${escHtml(pmDeltaCons)}</b></div>
                  ${pm.delta_score != null ? `<div class="wr-bench-row"><span>${escHtml(this._t("wr_score_lbl"))}</span><b>${pm.delta_score >= 0 ? "+" : ""}${pm.delta_score} ${escHtml(this._t("wr_m_pts"))}</b></div>` : ""}
                </div>
              ` : ""}
              ${d.explorer && ((d.explorer.cities_count || 0) >= 2 || (d.explorer.long_trips?.count || 0) > 0 || (d.explorer.vacations?.count || 0) > 0) ? `
                <div class="wr-pill wr-anim" style="--d:4"><ha-icon icon="mdi:compass-outline"></ha-icon>${escHtml(
                  (d.explorer.vacations?.count || 0) > 0
                    ? this._t("wr_exp_vac_val", { c: d.explorer.vacations.count, n: d.explorer.vacations.total_nights })
                    : this._t("wr_exp_m_hint", { c: d.explorer.cities_count || 0, l: d.explorer.long_trips?.count || 0 })
                )}</div>
              ` : ""}
            </div>`,
        },
        {
          id: "m_chg",
          theme: "cyan",
          render: () => `
            <div class="wr-slide is-center">
              <div class="wr-slide-ico sm wr-anim" style="--d:0"><ha-icon icon="mdi:ev-station"></ha-icon></div>
              <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_m_chg_k"))}</div>
              <div class="wr-hero-num wr-anim" style="--d:1" data-wr-count="${ch.kwh || 0}" data-wr-suffix=" kWh" data-wr-digits="0">${escHtml(fmtNum(ch.kwh || 0, 0))} kWh</div>
              <div class="wr-stat-grid wr-anim" style="--d:2">
                <div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:cash"></ha-icon>${escHtml(this._t("wr_m_cost_lbl"))}</div><div class="wr-stat-val">${escHtml(fmtNum(ch.cost || 0, 2))} ${escHtml(cur)}</div></div>
                <div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:piggy-bank-outline"></ha-icon>${escHtml(this._t("wr_saved_ice"))}</div><div class="wr-stat-val">${escHtml(fmtNum(ch.ice_savings || 0, 2))} ${escHtml(cur)}</div></div>
                ${ch.top_cpo ? `<div class="wr-stat is-wide"><div class="wr-stat-lbl"><ha-icon icon="mdi:map-marker-star-outline"></ha-icon>${escHtml(this._t("wr_top_cpo"))}</div><div class="wr-stat-val">${escHtml(ch.top_cpo.name)} (${ch.top_cpo.count}×)</div></div>` : ""}
              </div>
              ${ytd && ytd.km > 0 ? `
                <div class="wr-bench-list wr-anim" style="--d:3">
                  <div class="wr-stat-lbl" style="padding:0 2px;"><ha-icon icon="mdi:calendar-check-outline"></ha-icon>${escHtml(this._t("wr_m_ytd_title", { y: ytd.year, m: mShort }))}</div>
                  <div class="wr-stat-grid">
                    <div class="wr-stat"><div class="wr-stat-lbl">${escHtml(this._t("wr_s_dist_k"))}</div><div class="wr-stat-val">${escHtml(this._wrDist(ytd.km))}</div></div>
                    <div class="wr-stat"><div class="wr-stat-lbl">${escHtml(this._t("avg_cons_lbl"))}</div><div class="wr-stat-val">${escHtml(this._wrCons(ytd.avg_cons_kwh_100))}</div></div>
                    <div class="wr-stat"><div class="wr-stat-lbl">${escHtml(this._t("tile_charge"))}</div><div class="wr-stat-val">${escHtml(fmtNum(ytd.charged_kwh || 0, 0))} kWh</div></div>
                    <div class="wr-stat"><div class="wr-stat-lbl">${escHtml(this._t("wr_saved_ice"))}</div><div class="wr-stat-val">${escHtml(fmtNum(ytd.ice_savings || 0, 0))} ${escHtml(cur)}</div></div>
                  </div>
                </div>
                <div class="wr-pill wr-anim" style="--d:4"><ha-icon icon="mdi:chart-donut"></ha-icon>${escHtml(this._t("wr_m_ytd_share", { pct: ytd.share_of_year_km_pct || 0 }))}</div>
              ` : ""}
            </div>`,
        },
        { id: "m_share", theme: "midnight", isShare: true, render: renderShare },
      ];
    }

    // ===== YEARLY: FULLSCREEN SPOTIFY-STYLE STORY DECK =====
    const slides = [];
    slides.push({
      id: "y_dist",
      theme: "emerald",
      render: () => {
        const revealed = this._wrappedQuizAnswers.distance !== undefined || !(d.quizzes || []).some((q) => q.id === "distance");
        return `<div class="wr-slide is-center">
          <div class="wr-slide-ico wr-anim" style="--d:0"><ha-icon icon="mdi:road-variant"></ha-icon></div>
          <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_s_dist_k"))} · ${escHtml(d.period)}${d.is_preview ? ` · ${escHtml(this._t("wr_preview_badge"))}` : ""}</div>
          ${this._renderQuizBox("distance")}
          ${revealed ? `
            <div class="wr-hero-num wr-anim" style="--d:1" data-wr-count="${heroDistVal}" data-wr-suffix="${distUnit}" data-wr-digits="0">${escHtml(this._wrDist(t.km))}</div>
            <div class="wr-sub wr-anim" style="--d:2">${escHtml(this._t("wr_s_trips_sub", { n: t.trips, h: fmtNum((t.drive_min || 0) / 60, 1) }))}</div>
            <div class="wr-pill wr-anim" style="--d:3"><ha-icon icon="mdi:earth"></ha-icon>${escHtml(this._t("wr_earth_laps", { x: fmtNum(cmp.earth_laps || 0, 2) }))}</div>
            ${cmp.pct_vs_country_km != null ? `<div class="wr-note wr-anim" style="--d:4">${escHtml(this._t("wr_vs_country", { pct: this._wrSignedPct(cmp.pct_vs_country_km), cc: cmp.country_code, avg: this._wrDist(b.annual_km), src: b.km_source }))}</div>` : ""}
          ` : `<div class="wr-tap-hint wr-anim" style="--d:3">${escHtml(this._t("wr_tap_hint"))}</div>`}
        </div>`;
      },
    });

    const pId = d.personality?.id || "balanced_ev";
    slides.push({
      id: "y_pers",
      theme: "violet",
      render: () => `
        <div class="wr-slide is-center">
          <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_s_pers_k"))}</div>
          <div class="wr-pers-badge wr-anim" style="--d:1"><ha-icon icon="${escHtml(PERS_ICONS[pId] || "mdi:car-electric")}"></ha-icon></div>
          <div class="wr-pers-title wr-anim" style="--d:2">${escHtml(this._t(`wr_p_${pId}`))}</div>
          <div class="wr-sub wr-anim" style="--d:3">${escHtml(this._t(`wr_p_${pId}_d`, { v: d.personality?.metric_val ?? 0 }))}</div>
        </div>`,
    });

    const maxM = Math.max(1, ...(d.monthly_km || [1]));
    const bars12 = (d.monthly_km || []).map((km, i) => `
      <div class="wr-bar-col">
        <div class="wr-bar ${d.best_month?.month_idx === i ? "is-best" : ""}" style="--h:${Math.max(6, Math.round((km / maxM) * 100))}%;--i:${i}"></div>
        <span>${escHtml((monthsShort[i] || "").slice(0, 1))}</span>
      </div>`).join("");
    slides.push({
      id: "y_month",
      theme: "ocean",
      render: () => {
        const revealed = this._wrappedQuizAnswers.top_month !== undefined || !(d.quizzes || []).some((q) => q.id === "top_month");
        return `<div class="wr-slide">
          <div class="wr-slide-head">
            <div class="wr-slide-ico sm wr-anim" style="--d:0"><ha-icon icon="mdi:calendar-star"></ha-icon></div>
            <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_s_month_k"))}</div>
          </div>
          ${this._renderQuizBox("top_month")}
          ${revealed ? `
            ${d.best_month ? `<div class="wr-pill wr-anim" style="--d:1"><ha-icon icon="mdi:trophy-outline"></ha-icon>${escHtml(this._t("wr_best_month_lbl", { m: monthsFull[d.best_month.month_idx] || "", d: this._wrDist(d.best_month.km) }))}</div>` : ""}
            <div class="wr-bars-12 wr-anim" style="--d:2">${bars12}</div>
            <div class="wr-road-row wr-anim" style="--d:3">
              <span>${escHtml(this._t("wr_road_u"))}: <b>${d.road_mix?.urban_pct || 0}%</b></span>
              <span>${escHtml(this._t("wr_road_r"))}: <b>${d.road_mix?.rural_pct || 0}%</b></span>
              <span>${escHtml(this._t("wr_road_m"))}: <b>${d.road_mix?.motorway_pct || 0}%</b></span>
            </div>
          ` : ""}
        </div>`;
      },
    });

    const exp = d.explorer;
    if (exp && ((exp.cities_count || 0) >= 2 || (exp.long_trips?.count || 0) > 0 || (exp.vacations?.count || 0) > 0 || exp.farthest_from_home)) {
      const longThrDisp = imp ? "60 mi" : `${exp.long_trips?.threshold_km || 100} km`;
      const hasCitiesHero = (exp.cities_count || 0) >= 2;
      const expPillTxt = (exp.countries_count || 0) >= 2
        ? this._t("wr_exp_countries_pill", { n: exp.countries_count })
        : (exp.states_count || 0) >= 2
          ? this._t("wr_exp_states_pill", { n: exp.states_count })
          : (exp.long_trips?.count || 0) > 0
            ? this._t("wr_exp_long_pill", { n: exp.long_trips.count })
            : "";
      const expVacTop = exp.vacations?.longest;
      slides.push({
        id: "y_explorer",
        theme: "teal",
        render: () => `
          <div class="wr-slide is-center">
            <div class="wr-slide-ico wr-anim" style="--d:0"><ha-icon icon="mdi:earth"></ha-icon></div>
            <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_s_exp_k"))}</div>
            <div class="wr-hero-num wr-anim" style="--d:1">${escHtml(hasCitiesHero ? this._t("wr_exp_cities", { n: exp.cities_count }) : `${exp.long_trips?.count || 0}×`)}</div>
            ${expPillTxt ? `<div class="wr-pill wr-anim" style="--d:2"><ha-icon icon="mdi:compass-rose"></ha-icon>${escHtml(expPillTxt)}</div>` : ""}
            <div class="wr-stat-grid wr-anim" style="--d:3">
              ${(exp.long_trips?.count || 0) > 0 ? `<div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:road-variant"></ha-icon>${escHtml(this._t("wr_exp_long_lbl", { t: longThrDisp }))}</div><div class="wr-stat-val">${exp.long_trips.count}× · ${escHtml(this._wrDist(exp.long_trips.total_km))}</div></div>` : ""}
              ${(exp.vacations?.count || 0) > 0 ? `<div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:bag-suitcase-outline"></ha-icon>${escHtml(this._t("wr_exp_vac_lbl"))}</div><div class="wr-stat-val">${escHtml(this._t("wr_exp_vac_val", { c: exp.vacations.count, n: exp.vacations.total_nights }))}</div></div>` : ""}
              ${exp.farthest_from_home ? `<div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:map-marker-distance"></ha-icon>${escHtml(this._t("wr_exp_farthest"))}</div><div class="wr-stat-val">${escHtml(this._wrDist(exp.farthest_from_home.km))}${exp.farthest_from_home.place ? ` · ${escHtml(exp.farthest_from_home.place)}` : ""}</div></div>` : ""}
              ${(exp.countries_count || 0) >= 2 ? `<div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:flag-outline"></ha-icon>${escHtml(this._t("wr_exp_places"))}</div><div class="wr-stat-val">${escHtml((exp.countries || []).join(" · "))}</div></div>` : (exp.states_count || 0) >= 1 ? `<div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:map-outline"></ha-icon>${escHtml(this._t("wr_exp_regions"))}</div><div class="wr-stat-val">${escHtml((exp.states || []).slice(0, 3).join(", "))}</div></div>` : ""}
              ${expVacTop ? `<div class="wr-stat is-wide"><div class="wr-stat-lbl"><ha-icon icon="mdi:airplane-takeoff"></ha-icon>${escHtml(this._t("wr_exp_vac_lbl"))}</div><div class="wr-stat-val">${escHtml(this._t("wr_exp_vac_top", { p: expVacTop.destination, n: expVacTop.nights, d: this._wrDist(expVacTop.total_km) }))}</div></div>` : ""}
            </div>
          </div>`,
      });
    }

    slides.push({
      id: "y_eff",
      theme: "amber",
      render: () => `
        <div class="wr-slide is-center">
          <div class="wr-slide-ico wr-anim" style="--d:0"><ha-icon icon="mdi:trophy-outline"></ha-icon></div>
          <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_s_eff_k"))}</div>
          <div class="wr-hero-num wr-anim" style="--d:1"${t.avg_score != null ? ` data-wr-count="${t.avg_score}" data-wr-suffix=" / 100" data-wr-digits="0"` : ""}>${t.avg_score != null ? `${t.avg_score} / 100` : escHtml(this._wrCons(t.avg_cons_kwh_100))}</div>
          ${cmp.pct_vs_class_cons != null ? `<div class="wr-pill wr-anim" style="--d:2"><ha-icon icon="mdi:leaf"></ha-icon>${escHtml(this._t(cmp.is_weather_adjusted ? "wr_vs_soll" : "wr_vs_class", { pct: this._wrSignedPct(cmp.pct_vs_class_cons), ref: this._wrCons(cmp.class_ref_cons) }))}</div>` : ""}
          <div class="wr-stat-grid wr-anim" style="--d:3">
            ${rec.best_eff_trip ? `<div class="wr-stat is-wide"><div class="wr-stat-lbl"><ha-icon icon="mdi:speedometer-slow"></ha-icon>${escHtml(this._t("wr_rec_best"))}</div><div class="wr-stat-val">${escHtml(this._wrCons(rec.best_eff_trip.cons_kwh_100))} · ${escHtml(this._wrDist(rec.best_eff_trip.km))}</div></div>` : ""}
            ${rec.longest_trip ? `<div class="wr-stat is-wide"><div class="wr-stat-lbl"><ha-icon icon="mdi:map-marker-path"></ha-icon>${escHtml(this._t("wr_rec_long"))}</div><div class="wr-stat-val">${escHtml(this._wrDist(rec.longest_trip.km))}</div></div>` : ""}
            ${t.ascent_m > 50 ? `<div class="wr-stat is-wide"><div class="wr-stat-lbl"><ha-icon icon="mdi:image-filter-hdr"></ha-icon>${escHtml(this._t("wr_rec_elev"))}</div><div class="wr-stat-val">${escHtml(fmtNum(imp ? t.ascent_m * 3.28084 : t.ascent_m, 0))} ${imp ? "ft" : "m"} · ${escHtml(this._t("wr_everest", { x: fmtNum(cmp.everest_climbs || 0, 1) }))}</div></div>` : ""}
          </div>
        </div>`,
    });

    if (ch.count > 0) {
      const q3 = (d.quizzes || []).some((q) => q.id === "top_cpo") ? "top_cpo" : "peak_kw";
      slides.push({
        id: "y_chg",
        theme: "cyan",
        render: () => {
          const revealed = this._wrappedQuizAnswers[q3] !== undefined || !(d.quizzes || []).some((q) => q.id === q3);
          return `<div class="wr-slide">
            <div class="wr-slide-head">
              <div class="wr-slide-ico sm wr-anim" style="--d:0"><ha-icon icon="mdi:flash"></ha-icon></div>
              <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_s_chg_k"))}</div>
            </div>
            ${this._renderQuizBox(q3)}
            ${revealed ? `
              <div class="wr-hero-num wr-anim" style="--d:1" data-wr-count="${ch.kwh || 0}" data-wr-suffix=" kWh" data-wr-digits="0">${escHtml(fmtNum(ch.kwh || 0, 0))} kWh</div>
              <div class="wr-stat-grid wr-anim" style="--d:2">
                ${ch.top_cpo ? `<div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:ev-station"></ha-icon>${escHtml(this._t("wr_top_cpo"))}</div><div class="wr-stat-val">${escHtml(ch.top_cpo.name)} (${ch.top_cpo.count}×)</div></div>` : ""}
                <div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:lightning-bolt"></ha-icon>${escHtml(this._t("wr_peak_kw"))}</div><div class="wr-stat-val">${escHtml(fmtNum(ch.peak_kw || 0, 0))} kW</div></div>
              </div>
              <div class="wr-note wr-anim" style="--d:3">${escHtml(this._t("wr_ac_dc_mix", { ac: ch.ac_pct || 0, dc: ch.dc_pct || 0 }))}</div>
              <div class="wr-pill wr-anim" style="--d:4"><ha-icon icon="mdi:home-lightning-bolt-outline"></ha-icon>${escHtml(this._t("wr_hh_equiv", { x: fmtNum(cmp.households_equiv || 0, 2), src: b.hh_source || "" }))}</div>
            ` : ""}
          </div>`;
        },
      });
    }

    slides.push({
      id: "y_eco",
      theme: "forest",
      render: () => `
        <div class="wr-slide is-center">
          <div class="wr-slide-ico wr-anim" style="--d:0"><ha-icon icon="mdi:pine-tree"></ha-icon></div>
          <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_s_eco_k"))}</div>
          <div class="wr-hero-num wr-anim" style="--d:1" data-wr-count="${ch.ice_savings || 0}" data-wr-suffix=" ${escHtml(cur)}" data-wr-digits="0">${escHtml(fmtNum(ch.ice_savings || 0, 0))} ${escHtml(cur)}</div>
          <div class="wr-sub wr-anim" style="--d:2">${escHtml(imp ? this._t("wr_fuel_saved_gal", { g: fmtNum((ch.ice_fuel_l || 0) / 3.785411784, 0) }) : this._t("wr_fuel_saved", { l: fmtNum(ch.ice_fuel_l || 0, 0) }))}</div>
          <div class="wr-stat-grid wr-anim" style="--d:3">
            <div class="wr-stat is-wide"><div class="wr-stat-lbl"><ha-icon icon="mdi:molecule-co2"></ha-icon>${escHtml(this._t("wr_co2_saved"))}</div><div class="wr-stat-val">${escHtml(fmtNum(ch.co2_saved_kg || 0, 0))} kg · ${escHtml(this._t("wr_trees_eq", { t: fmtNum(cmp.trees_equiv || 0, 0) }))}</div></div>
          </div>
        </div>`,
    });

    const comf = d.comfort || {};
    if (rec.coldest_trip || rec.warmest_trip || comf.climate_count > 0 || comf.camping_hours > 0) {
      slides.push({
        id: "y_comf",
        theme: "frost",
        render: () => `
          <div class="wr-slide is-center">
            <div class="wr-slide-ico wr-anim" style="--d:0"><ha-icon icon="mdi:snowflake-thermometer"></ha-icon></div>
            <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_s_comf_k"))}</div>
            <div class="wr-stat-grid wr-anim" style="--d:2">
              ${rec.coldest_trip ? `<div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:snowflake"></ha-icon>${escHtml(this._t("wr_coldest"))}</div><div class="wr-stat-val">${escHtml(this._wrTemp(rec.coldest_trip.temp_c))}</div></div>` : ""}
              ${rec.warmest_trip ? `<div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:weather-sunny"></ha-icon>${escHtml(this._t("wr_warmest"))}</div><div class="wr-stat-val">${escHtml(this._wrTemp(rec.warmest_trip.temp_c))}</div></div>` : ""}
              ${rec.summer_cons != null && rec.winter_cons != null ? `<div class="wr-stat is-wide"><div class="wr-stat-lbl"><ha-icon icon="mdi:thermometer-lines"></ha-icon>${escHtml(this._t("wr_season_cmp"))}</div><div class="wr-stat-val">${escHtml(this._wrCons(rec.summer_cons))} / ${escHtml(this._wrCons(rec.winter_cons))}</div></div>` : ""}
              ${comf.climate_count > 0 ? `<div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:fan"></ha-icon>${escHtml(this._t("wr_clim_cnt"))}</div><div class="wr-stat-val">${comf.climate_count}×</div></div>` : ""}
              ${comf.camping_hours > 0 ? `<div class="wr-stat"><div class="wr-stat-lbl"><ha-icon icon="mdi:tent"></ha-icon>${escHtml(this._t("wr_camp_h"))}</div><div class="wr-stat-val">${escHtml(fmtNum(comf.camping_hours, 1))} h</div></div>` : ""}
            </div>
          </div>`,
      });
    }

    const qs = d.quizzes || [];
    const qOk = qs.filter((q) => this._wrappedQuizAnswers[q.id] === q.correct_idx).length;
    slides.push({
      id: "y_bench",
      theme: "indigo",
      render: () => `
        <div class="wr-slide">
          <div class="wr-slide-head">
            <div class="wr-slide-ico sm wr-anim" style="--d:0"><ha-icon icon="mdi:account-group-outline"></ha-icon></div>
            <div class="wr-kicker wr-anim" style="--d:0">${escHtml(this._t("wr_s_bench_k"))}</div>
          </div>
          <div class="wr-bench-list wr-anim" style="--d:1">
            <div class="wr-bench-row"><span>${escHtml(this._t("wr_bench_km", { src: b.km_source || "" }))}</span><b>${escHtml(this._wrSignedPct(cmp.pct_vs_country_km))}</b></div>
            <div class="wr-bench-row"><span>${escHtml(this._t(cmp.is_weather_adjusted ? "wr_bench_soll" : "wr_bench_cons"))}</span><b>${escHtml(this._wrSignedPct(cmp.pct_vs_class_cons))}</b></div>
            <div class="wr-bench-row"><span>${escHtml(this._t("wr_bench_hh", { src: b.hh_source || "" }))}</span><b>${escHtml(fmtNum(cmp.households_equiv || 0, 2))}×</b></div>
            ${cmp.friends_rank ? `<div class="wr-bench-row"><span>${escHtml(this._t("wr_bench_friends"))}</span><b>${escHtml(this._t("wr_rank_val", { r: cmp.friends_rank.rank, t: cmp.friends_rank.total }))}</b></div>` : ""}
          </div>
          ${(d.top_destinations || []).length ? `<div class="wr-dest-list wr-anim" style="--d:2"><div class="wr-stat-lbl">${escHtml(this._t("wr_top_dest"))}</div>${d.top_destinations.map((x, i) => `<div class="wr-dest-item"><span>#${i + 1} ${escHtml(x.name)}</span><b>${x.count}×</b></div>`).join("")}</div>` : ""}
          ${qs.length ? `<div class="wr-pill wr-anim" style="--d:3"><ha-icon icon="mdi:check-decagram"></ha-icon>${escHtml(this._t("wr_quiz_score", { ok: qOk, tot: qs.length }))}</div>` : ""}
        </div>`,
    });

    slides.push({ id: "y_share", theme: "midnight", isShare: true, render: renderShare });
    return slides;
  }

  _renderWrappedSlide() {
    const slides = this._wrappedSlides || [];
    const idx = Math.max(0, Math.min(slides.length - 1, this._wrappedSlideIdx || 0));
    this._wrappedSlideIdx = idx;
    const root = this.shadowRoot;
    if (!root || !slides.length) return;

    const shell = root.getElementById("wr-story-shell");
    if (shell) shell.setAttribute("data-wr-theme", slides[idx].theme || "emerald");

    const prog = root.getElementById("wr-progress");
    if (prog) {
      prog.innerHTML = slides.map((_, i) => `<span class="wr-prog-seg ${i < idx ? "done" : (i === idx ? "active" : "")}"></span>`).join("");
    }
    const content = root.getElementById("wr-slide-content");
    if (content) {
      content.innerHTML = slides[idx].render();
      this._animateWrappedNumbers(content);

      content.querySelectorAll("[data-wr-quiz]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const qid = btn.dataset.wrQuiz;
          if (this._wrappedQuizAnswers[qid] !== undefined) return;
          this._wrappedQuizAnswers[qid] = Number(btn.dataset.wrOpt);
          this._renderWrappedSlide();
        });
      });
      content.querySelectorAll("[data-wr-reveal]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const qid = btn.dataset.wrReveal;
          this._wrappedQuizAnswers[qid] = -1;
          this._renderWrappedSlide();
        });
      });
      if (slides[idx].isShare) {
        const drawPrev = () => {
          const target = content.querySelector("#wr-preview-canvas");
          const src = this._renderWrappedCanvas(this._wrappedData, {
            aspect: this._wrappedAspect,
            privacy: this._wrappedPrivacy,
            palette: this._wrappedPosterPalette || "auto",
          });
          if (target && src) {
            target.width = src.width;
            target.height = src.height;
            target.getContext("2d")?.drawImage(src, 0, 0);
          }
        };
        drawPrev();
        content.querySelectorAll("[data-wrpal]").forEach((sw) => {
          sw.addEventListener("click", () => {
            this._wrappedPosterPalette = sw.dataset.wrpal || "auto";
            content.querySelectorAll("[data-wrpal]").forEach((x) => x.classList.toggle("active", x === sw));
            drawPrev();
          });
        });
        content.querySelectorAll("[data-wraspect]").forEach((b) => {
          b.addEventListener("click", () => {
            this._wrappedAspect = b.dataset.wraspect === "4:5" ? "4:5" : "9:16";
            content.querySelectorAll("[data-wraspect]").forEach((x) => x.classList.toggle("active", x === b));
            drawPrev();
          });
        });
        content.querySelector("#wr-priv-cb")?.addEventListener("change", (e) => {
          this._wrappedPrivacy = Boolean(e.target.checked);
          drawPrev();
        });
        content.querySelector("#wr-dl-btn")?.addEventListener("click", () => this._downloadWrappedPng());
        content.querySelector("#wr-share-btn")?.addEventListener("click", () => this._nativeShareWrappedPng());
      }
    }

    const prevBtn = root.getElementById("wr-prev-btn");
    const nextLbl = root.getElementById("wr-next-lbl");
    const cntEl = root.getElementById("wr-counter");
    if (prevBtn) prevBtn.disabled = idx === 0;
    if (cntEl) cntEl.textContent = `${idx + 1} / ${slides.length}`;
    if (nextLbl) nextLbl.textContent = idx === slides.length - 1 ? this._t("wr_done") : this._t("wr_next");
  }
};
