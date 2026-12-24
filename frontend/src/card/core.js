import { EvHeroCardRef } from "../constants.js";
import { toIsoDate } from "../helpers/format.js";

export const CardCoreMixin = (Base) => class extends Base {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._currentImgSrc = "";
    this._built = false;
    this._discovered = {};
    this._discoveredKey = "";
    this._integrationEntry = null;
    this._integrationEntities = {};
    this._integrationCaps = null;
    this._integrationCharges = [];
    this._integrationTrips = [];
    this._integrationActiveCharge = null;
    this._integrationLoadedAt = 0;
    this._integrationLoading = false;
    this._integrationKey = "";

    // Daten-Quellen & Caches
    this._charges = [];
    this._trips = [];
    this._jsonCharges = [];
    this._jsonTrips = [];
    this._haCharges = [];
    this._haTrips = [];
    this._chargesSource = "demo";
    this._tripsSource = "demo";
    this._jsonLoadedAt = 0;
    this._historyLoadedAt = 0;
    this._historyEntityKey = "";
    this._loadingHistory = false;
    this._socHistory24h = [];
    this._socHistory10d = [];
    this._haOdoPts = [];
    this._haSocPts = [];
    this._haPowerPts = [];
    this._haIgnPts = [];
    this._liveChargeSession = null;
    this._odoDaily = [];

    // Geocoding & Routing Caches
    this._geoCache = this._loadLocalCache("ev_hero_geo_cache_v1");
    this._routeCache = this._loadLocalCache("ev_hero_route_cache_v2");
    this._geocodingActive = false;
    this._pendingCurrentGeo = "";

    // UI-Zustände
    this._socRange = "24h"; // 24h | 10d
    this._batteryTab = "battery"; // battery | v2x
    this._localCycleState = this._loadLocalCache("ev_hero_cycles_v1");
    this._localConsBaseline = this._loadLocalCache("ev_hero_cons_base_v1");
    this._chargeTab = "plan";
    this._chargeView = "calendar";
    this._tripView = "calendar";
    this._statsTab = "usage";

    // Zeitraum-Steuerung unter Verbrauch
    this._statsPeriodMode = "month";
    this._statsWeekOffset = 0; // month | year | all
    this._statsSelectedMonth = toIsoDate(new Date()).slice(0, 7); // YYYY-MM
    this._statsSelectedYear = String(new Date().getFullYear()); // YYYY

    // Zeitraum-Steuerung unter Lade-Statistik (rein Ladefakten, ohne Kosten)
    this._chargeStatsPeriodMode = "month"; // month | year | all
    this._chargeStatsMonth = toIsoDate(new Date()).slice(0, 7);
    this._chargeStatsYear = String(new Date().getFullYear());
    this._activeChargeStatsBarIdx = null;
    this._tagSplitCount = 2;
    this._friendsSync = null;
    this._shareMode = "trip";
    this._shareAspect = "4:5";
    this._shareTheme = "dark";
    this._sharePrivacyBlur = true;
    this._shareShowCost = true;
    this._shareLastSvg = "";
    this._catalogExportData = null;

    // Progressive-Disclosure-Zustände (standardmäßig aufgeräumt / eingeklappt)
    this._cyclesEditOpen = false;
    this._consCalOpen = false;
    this._winterRetroOpen = false;
    this._winterRetroFeedback = "";
    this._speedOptExpanded = false;
    this._effDetailsExpanded = false;
    this._weatherBackfillBusy = false;
    this._weatherBackfillFeedback = "";
    this._iceExpanded = false;
    this._aboFormOpen = false;
    this._ccEditOpen = false;
    this._tdTagEditOpen = false;
    this._tdEcEditOpen = false;

    this._calMonth = new Date(new Date().getFullYear(), new Date().getMonth(), 1);
    this._selectedCalDate = "";
    this._tripCalMonth = new Date(new Date().getFullYear(), new Date().getMonth(), 1);
    this._selectedTripCalDate = "";
    this._selectedCharge = null;
    this._selectedTrip = null;
    this._selectedTripParent = null;
    this._selectedLegIndex = null;
    this._tripMergeMode = false;
    this._tripMergeSelectedIds = new Set();
    this._chargeMergeMode = false;
    this._chargeMergeSelectedIds = new Set();
    this._chargeMergeError = "";
    this._optTripDistKm = 500;
    this._optDcSource = "learned";
    this._activeSpeedCurvePos = null;
    this._elevCache = this._loadLocalCache("ev_hero_elev_cache_v1");
    this._elevFetchInFlight = new Set();
    this._syncConsMarker = null;
    this._syncElevMarker = null;
    this._syncMapMarker = null;
    this._tripScrubMarker = null;
    this._tripScrubHalo = null;
    this._localDcBaseKw = (() => {
      try {
        const v = parseFloat(localStorage.getItem("ev_hero_dc_base_kw_v1") || "");
        return Number.isFinite(v) && v >= 20 && v <= 400 ? v : 95;
      } catch {
        return 95;
      }
    })();
    this._nameRefreshPollTimer = null;
    this._nameRefreshActive = false;
    this._selectedTripTag = "";
    this._selectedCostTag = "";
    this._tagColors = this._loadLocalCache("ev_hero_tag_colors_v1");
    this._colorWheelTag = "";
    this._cwHsv = { h: 147, s: 0.78, v: 0.91 };
    this._instId = `evh_${Math.random().toString(36).slice(2, 10)}`;
    this._sheetStack = [];
    this._ignoreNextPopstate = 0;
    this._onPopState = (e) => this._handlePopState(e);
    this._onLocationChanged = () => this._consumeDeepLink();
    this._lastReportedDashUrl = "";
    this._pendingDeepLink = null;
    this._tripMap = null;
    this._tripTileLayer = null;
    this._batRangeMap = null;
    this._batRangeTileLayer = null;
    this._rangeMapData = null;
    this._rangeMapLoading = false;
    this._rangeSocMode = "current"; // current | full
    this._rangeReserveSoc = (() => {
      try {
        const v = parseInt(localStorage.getItem("ev_hero_range_reserve_v1") || "10", 10);
        return [0, 10, 20].includes(v) ? v : 10;
      } catch {
        return 10;
      }
    })();
    this._activeCurveIdx = null;
    this._activeLiveCurvePos = null;
    this._dcTaperingEnabled = true;
    this._activeTripProfIdx = null;
    this._consumptionUnit = "auto";
    this._userPickedConsumptionUnit = false;
    this._lastLocaleKey = "";
    this._activeSocIdx = null;
    this._activeBarIdx = null;
    this._activeChargeBarIdx = null;
    this._activeConsTrendIdx = null;
    this._localChargeLimit = (() => {
      try {
        const saved = parseInt(localStorage.getItem("ev_hero_local_limit_v1") || "", 10);
        return Number.isFinite(saved) && saved >= 20 && saved <= 100 ? saved : 80;
      } catch {
        return 80;
      }
    })();
    this._chargeCostOverrides = this._loadLocalCache("ev_hero_charge_costs_v1");
    this._chargeMetaOverrides = this._loadLocalCache("ev_hero_charge_meta_v1");
    this._tripNameOverrides = this._loadLocalCache("ev_hero_trip_names_v1");
    this._abos = null;
    this._aboFormType = "recurring"; // recurring | once
    this._aboDeleteConfirmId = "";

    this._mediaQuery = window.matchMedia
      ? window.matchMedia("(prefers-color-scheme: dark)")
      : null;
    this._onMediaChange = () => this._syncThemeClass();
    this._onThemesChanged = () => {
      if (typeof this._applyDesignTheme === "function") this._applyDesignTheme();
    };
  }

  connectedCallback() {
    if (this._mediaQuery?.addEventListener) {
      this._mediaQuery.addEventListener("change", this._onMediaChange);
    } else if (this._mediaQuery?.addListener) {
      this._mediaQuery.addListener(this._onMediaChange);
    }
    window.addEventListener("popstate", this._onPopState, true);
    window.addEventListener("location-changed", this._onLocationChanged);
    window.addEventListener("hashchange", this._onLocationChanged);
    window.addEventListener("ev-cockpit-themes-changed", this._onThemesChanged);
    this._syncThemeClass();
    if (typeof this._applyDesignTheme === "function") this._applyDesignTheme();
    requestAnimationFrame(() => this._consumeDeepLink());
  }

  disconnectedCallback() {
    if (this._mediaQuery?.removeEventListener) {
      this._mediaQuery.removeEventListener("change", this._onMediaChange);
    } else if (this._mediaQuery?.removeListener) {
      this._mediaQuery.removeListener(this._onMediaChange);
    }
    window.removeEventListener("popstate", this._onPopState, true);
    window.removeEventListener("location-changed", this._onLocationChanged);
    window.removeEventListener("hashchange", this._onLocationChanged);
    window.removeEventListener("ev-cockpit-themes-changed", this._onThemesChanged);
    this._sheetStack = [];
    if (this._nameRefreshPollTimer) {
      clearInterval(this._nameRefreshPollTimer);
      this._nameRefreshPollTimer = null;
    }
    this._destroyTripMap();
    this._destroyRangeMap();
    if (this._emojiObserver) { this._emojiObserver.disconnect(); this._emojiObserver = null; }
  }

  _showSheetModal(dlg) {
    if (!dlg || dlg.open) return;
    dlg._closedByPopstate = false;
    dlg._skipHistoryBack = false;
    dlg.showModal();
    this._onSheetOpenedMotion(dlg);
    if (!this._sheetStack.includes(dlg)) {
      this._sheetStack.push(dlg);
      try {
        const baseState =
          window.history.state && typeof window.history.state === "object"
            ? { ...window.history.state }
            : {};
        window.history.pushState(
          { ...baseState, _evHeroSheet: dlg.id, _evHeroInst: this._instId },
          "",
          window.location.href
        );
      } catch {}
    }
  }

  _handlePopState(e) {
    if (this._ignoreNextPopstate > 0) {
      this._ignoreNextPopstate -= 1;
      if (e && typeof e.stopImmediatePropagation === "function") e.stopImmediatePropagation();
      return;
    }
    // Remove any already-closed dialogs from stack top
    while (this._sheetStack.length && !this._sheetStack[this._sheetStack.length - 1].open) {
      this._sheetStack.pop();
    }
    if (!this._sheetStack.length) return;
    const topDlg = this._sheetStack.pop();
    if (e && typeof e.stopImmediatePropagation === "function") e.stopImmediatePropagation();
    if (topDlg && topDlg.open) {
      topDlg._closedByPopstate = true;
      topDlg.close();
    }
  }

  /* ===============================================================
     NATIVE UI MOTION (SLIDE-PILLS, STAGGER REVEAL, COUNT-UP, CHARTS)
     & COLOR-SCHEME MDI VECTOR ICONS
     =============================================================== */
  _animationsEnabled() {
    if (this._config?.enable_animations === false) return false;
    if (typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return false;
    }
    return true;
  }

  _onSheetOpenedMotion(dlg) {
    if (!dlg) return;
    requestAnimationFrame(() => {
      this._syncSlidePills(dlg);
      if (this._animationsEnabled()) {
        this._animateContainerMotion(dlg, { countUp: true });
      }
    });
  }

  _onSheetRenderedMotion(dlgId, sig) {
    const dlg = this.shadowRoot?.getElementById(dlgId);
    if (!dlg || !dlg.open) return;
    requestAnimationFrame(() => {
      this._syncSlidePills(dlg);
      if (!this._animationsEnabled()) return;
      if (dlg._evLastMotionSig !== sig) {
        dlg._evLastMotionSig = sig;
        this._animateContainerMotion(dlg, { countUp: true });
      }
    });
  }

  _syncSlidePills(scopeRoot = null) {
    const root = scopeRoot || this.shadowRoot;
    if (!root) return;
    const enabled = this._animationsEnabled();
    const groups =
      typeof root.matches === "function" && root.matches(".seg-tabs, .mini-toggle")
        ? [root]
        : root.querySelectorAll(".seg-tabs, .mini-toggle");
    groups.forEach((grp) => {
      if (!enabled) {
        grp.classList.remove("has-slide-pill");
        grp.querySelector(".ev-slide-pill")?.remove();
        return;
      }
      if (typeof ResizeObserver === "function" && !grp._evPillRO) {
        const ro = new ResizeObserver(() => {
          if (grp.isConnected && !grp.classList.contains("hidden") && grp.offsetParent !== null) {
            this._syncSlidePills(grp);
          }
        });
        ro.observe(grp);
        grp._evPillRO = ro;
      }
      if (grp.classList.contains("hidden") || grp.offsetParent === null) return;
      const activeBtn = grp.querySelector(".seg-tab.active, .mini-pill.active");
      if (!activeBtn) {
        grp.classList.remove("has-slide-pill");
        grp.querySelector(".ev-slide-pill")?.remove();
        return;
      }
      grp.classList.add("has-slide-pill");
      if (typeof getComputedStyle === "function" && getComputedStyle(grp).position === "static") {
        grp.style.position = "relative";
      }
      let x;
      let y;
      let w;
      let h;
      if (activeBtn.offsetParent === grp) {
        x = activeBtn.offsetLeft;
        y = activeBtn.offsetTop;
        w = activeBtn.offsetWidth;
        h = activeBtn.offsetHeight;
      } else {
        const gr = grp.getBoundingClientRect();
        const br = activeBtn.getBoundingClientRect();
        x = br.left - gr.left - (grp.clientLeft || 0);
        y = br.top - gr.top - (grp.clientTop || 0);
        w = br.width;
        h = br.height;
      }
      if (
        w <= 0 ||
        h <= 0 ||
        x < -2 ||
        y < -2 ||
        x > grp.clientWidth + 2 ||
        y > grp.clientHeight + 2
      ) {
        grp.classList.remove("has-slide-pill");
        grp.querySelector(".ev-slide-pill")?.remove();
        return;
      }
      let pill = grp.querySelector(".ev-slide-pill");
      const isFirst = !pill;
      if (!pill) {
        pill = document.createElement("span");
        pill.className = "ev-slide-pill";
        grp.prepend(pill);
      }
      if (isFirst) pill.style.transition = "none";
      pill.style.width = `${w}px`;
      pill.style.height = `${h}px`;
      pill.style.transform = `translate3d(${x}px, ${y}px, 0)`;
      if (isFirst) {
        void pill.offsetWidth;
        pill.style.transition = "";
      }
    });
  }

  _animateNumberText(el, durMs = 520) {
    if (el && el._evCountRaf) {
      cancelAnimationFrame(el._evCountRaf);
      el._evCountRaf = null;
    }
  }

  _animateChartsIn(container) {
    return;
  }

  _animateContainerMotion(container, opts = {}) {
    if (!container) return;
    this._syncSlidePills(container);
  }

  _ico(iconName, tone = "tone-accent") {
    return `<ha-icon class="ev-ico-inline ${tone}" icon="${iconName}"></ha-icon>`;
  }

  _getEmojiIconSpec() {
    if (EvHeroCardRef._emojiSpecCache) return EvHeroCardRef._emojiSpecCache;
    const map = {
      "\u26A1": { icon: "mdi:lightning-bolt", tone: "tone-accent" },
      "\uD83C\uDF3F": { icon: "mdi:leaf", tone: "tone-accent" },
      "\uD83C\uDF31": { icon: "mdi:sprout", tone: "tone-accent" },
      "\u2705": { icon: "mdi:check-circle-outline", tone: "tone-accent" },
      "\uD83D\uDCC8": { icon: "mdi:trending-up", tone: "tone-accent" },
      "\uD83D\uDCC9": { icon: "mdi:trending-down", tone: "tone-accent" },
      "\uD83D\uDD0B": { icon: "mdi:battery-charging-80", tone: "tone-accent" },
      "\u26FA": { icon: "mdi:tent", tone: "tone-accent" },
      "\uD83C\uDFAF": { icon: "mdi:target", tone: "tone-accent" },
      "\uD83D\uDEE1\uFE0F": { icon: "mdi:shield-check-outline", tone: "tone-accent" },
      "\uD83D\uDEE1": { icon: "mdi:shield-check-outline", tone: "tone-accent" },
      "\u2728": { icon: "mdi:star-four-points", tone: "tone-accent" },
      "\u2744\uFE0F": { icon: "mdi:snowflake", tone: "tone-climate" },
      "\u2744": { icon: "mdi:snowflake", tone: "tone-climate" },
      "\uD83C\uDF28\uFE0F": { icon: "mdi:weather-snowy-heavy", tone: "tone-climate" },
      "\uD83C\uDF28": { icon: "mdi:weather-snowy-heavy", tone: "tone-climate" },
      "\uD83C\uDF27\uFE0F": { icon: "mdi:weather-rainy", tone: "tone-climate" },
      "\uD83C\uDF27": { icon: "mdi:weather-rainy", tone: "tone-climate" },
      "\uD83D\uDCA7": { icon: "mdi:water-outline", tone: "tone-climate" },
      "\uD83D\uDCA8": { icon: "mdi:weather-windy", tone: "tone-climate" },
      "\uD83C\uDF0A": { icon: "mdi:waves", tone: "tone-climate" },
      "\uD83C\uDF21\uFE0F": { icon: "mdi:thermometer", tone: "tone-climate" },
      "\uD83C\uDF21": { icon: "mdi:thermometer", tone: "tone-climate" },
      "\u2600\uFE0F": { icon: "mdi:white-balance-sunny", tone: "tone-warn" },
      "\u2600": { icon: "mdi:white-balance-sunny", tone: "tone-warn" },
      "\uD83C\uDF24\uFE0F": { icon: "mdi:weather-partly-cloudy", tone: "tone-warn" },
      "\uD83C\uDF24": { icon: "mdi:weather-partly-cloudy", tone: "tone-warn" },
      "\u26A0\uFE0F": { icon: "mdi:alert-outline", tone: "tone-warn" },
      "\u26A0": { icon: "mdi:alert-outline", tone: "tone-warn" },
      "\uD83D\uDCA1": { icon: "mdi:lightbulb-outline", tone: "tone-warn" },
      "\u26FD": { icon: "mdi:gas-station-outline", tone: "tone-muted" },
      "\uD83D\uDE97": { icon: "mdi:car-outline", tone: "tone-muted" },
      "\uD83D\uDEE3\uFE0F": { icon: "mdi:highway", tone: "tone-muted" },
      "\uD83D\uDEE3": { icon: "mdi:highway", tone: "tone-muted" },
      "\uD83D\uDDFA\uFE0F": { icon: "mdi:map-outline", tone: "tone-muted" },
      "\uD83D\uDDFA": { icon: "mdi:map-outline", tone: "tone-muted" },
      "\uD83D\uDCCD": { icon: "mdi:map-marker-outline", tone: "tone-muted" },
      "\uD83E\uDDED": { icon: "mdi:compass-outline", tone: "tone-muted" },
      "\uD83D\uDCF1": { icon: "mdi:cellphone", tone: "tone-muted" },
      "\uD83D\uDCE6": { icon: "mdi:package-variant-closed", tone: "tone-muted" },
      "\uD83D\uDC65": { icon: "mdi:account-group-outline", tone: "tone-muted" },
      "\uD83C\uDFAB": { icon: "mdi:ticket-outline", tone: "tone-muted" },
    };
    const keys = Object.keys(map).sort((a, b) => b.length - a.length);
    const re = new RegExp(
      "(" + keys.map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")",
      "g"
    );
    EvHeroCardRef._emojiSpecCache = { map, re };
    return EvHeroCardRef._emojiSpecCache;
  }

  _replaceEmojisInNode(rootNode) {
    if (!rootNode || this._emojiReplaceBusy) return;
    const { map, re } = this._getEmojiIconSpec();
    this._emojiReplaceBusy = true;
    try {
      const walker = document.createTreeWalker(rootNode, NodeFilter.SHOW_TEXT, null);
      const toProcess = [];
      let node;
      while ((node = walker.nextNode())) {
        const val = node.nodeValue;
        if (!val) continue;
        re.lastIndex = 0;
        if (!re.test(val)) continue;
        const parent = node.parentElement;
        if (!parent) continue;
        const tag = parent.tagName;
        if (tag === "STYLE" || tag === "SCRIPT" || tag === "TEXTAREA" || tag === "INPUT") continue;
        toProcess.push({ node, tag });
      }

      for (const item of toProcess) {
        const textNode = item.node;
        if (!textNode.parentNode) continue;
        const raw = textNode.nodeValue || "";
        if (item.tag === "OPTION") {
          textNode.nodeValue = raw.replace(re, "").replace(/\s{2,}/g, " ").trim();
          continue;
        }
        const frag = document.createDocumentFragment();
        let lastIdx = 0;
        re.lastIndex = 0;
        let m;
        while ((m = re.exec(raw)) !== null) {
          if (m.index > lastIdx) {
            frag.appendChild(document.createTextNode(raw.slice(lastIdx, m.index)));
          }
          const spec = map[m[0]];
          if (spec) {
            const ico = document.createElement("ha-icon");
            ico.setAttribute("icon", spec.icon);
            ico.className = `ev-ico-inline ${spec.tone}`;
            frag.appendChild(ico);
          }
          let nextPos = m.index + m[0].length;
          if (raw[nextPos] === " ") nextPos += 1;
          lastIdx = nextPos;
          re.lastIndex = nextPos;
        }
        if (lastIdx < raw.length) {
          frag.appendChild(document.createTextNode(raw.slice(lastIdx)));
        }
        textNode.parentNode.replaceChild(frag, textNode);
      }
    } finally {
      this._emojiReplaceBusy = false;
    }
  }

  _installEmojiIconObserver() {
    const sr = this.shadowRoot;
    if (!sr) return;
    if (this._emojiObserver) {
      this._emojiObserver.disconnect();
      this._emojiObserver = null;
    }
    let queued = false;
    const schedule = () => {
      if (queued) return;
      queued = true;
      queueMicrotask(() => {
        queued = false;
        this._replaceEmojisInNode(sr);
      });
    };
    this._emojiObserver = new MutationObserver(() => {
      if (!this._emojiReplaceBusy) schedule();
    });
    this._emojiObserver.observe(sr, { childList: true, subtree: true, characterData: true });
    this._replaceEmojisInNode(sr);
  }
};
