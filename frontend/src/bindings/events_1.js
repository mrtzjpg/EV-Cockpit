import { DEFAULT_CAR_SVG } from "../constants.js";

export const DomEvents1Mixin = (Base) => class extends Base {
  _bindCoreAndCommunityEvents(root) {
  const img = root.getElementById("car-img");
  img.onerror = () => {
    if (img.src !== DEFAULT_CAR_SVG) img.src = DEFAULT_CAR_SVG;
  };

  root.getElementById("status-pill").addEventListener("click", () => this._handleRefreshClick());
  const settingsBtn = root.getElementById("settings-btn");
  if (settingsBtn) settingsBtn.addEventListener("click", () => this._openSettingsSheet());
  root.getElementById("lock-badge").addEventListener("click", () => {
    const lid = this._eff("lock_entity");
    if (lid) this._openMoreInfo(lid);
  });
  root.getElementById("odo-above-btn").addEventListener("click", () => this._openStatsSheet("trips"));
  root.getElementById("car-btn").addEventListener("click", () => this._handleCarClick());
  root.getElementById("hero-only-btn").addEventListener("click", () => this._handleCarClick());
  root.getElementById("tile-battery").addEventListener("click", () => this._handleBatteryClick());
  root.getElementById("tile-consumption").addEventListener("click", () => this._openStatsSheet("usage"));
  root.getElementById("tile-trips").addEventListener("click", () => this._openStatsSheet("trips"));
  root.getElementById("btn-climate").addEventListener("click", () => this._handleClimateClick());
  root.getElementById("btn-charge").addEventListener("click", () => this._handleChargeClick("plan"));
  root.getElementById("loc-btn").addEventListener("click", () => this._handleLocationClick());

  this._bindClose(root, "sheet-battery", "close-battery", () => {
    this._destroyRangeMap();
  });
  this._bindClose(root, "sheet-charge", "close-charge", () => {
    const sync = this._integrationEntry?.charge_limit_sync;
    if (sync?.is_cloud && sync?.state === "pending" && sync.target != null && typeof this._sendChargeLimitWs === "function") {
      this._sendChargeLimitWs(sync.target, { immediate: true });
    }
  });
  this._bindClose(root, "sheet-charge-curve", "close-charge-curve");
  this._bindClose(root, "sheet-trip-detail", "close-trip-detail", () => {
    this._selectedTripParent = null;
    this._selectedLegIndex = null;
    this._destroyTripMap();
  });
  const tdLegBackBtn = root.getElementById("td-leg-back-bar");
  if (tdLegBackBtn) {
    tdLegBackBtn.addEventListener("click", () => this._returnToParentTrip());
  }
  this._bindClose(root, "sheet-stats", "close-stats");
  this._bindClose(root, "sheet-climate", "close-climate");
  this._bindClose(root, "sheet-settings", "close-settings");
  if (typeof this._bindSettingsEvents === "function") this._bindSettingsEvents(root);
  this._bindClose(root, "sheet-wrapped", "close-wrapped");
  if (typeof this._bindWrappedEvents === "function") this._bindWrappedEvents(root);
  this._bindClose(root, "popup-whats-new", "close-popup-whats-new");
  if (typeof this._bindWhatsNewEvents === "function") this._bindWhatsNewEvents(root);
  this._bindClose(root, "popup-vehicle-status", "close-popup-vehicle-status");
  this._bindClose(root, "sheet-tag-color", "close-tag-color");
  this._bindClose(root, "popup-bat-range", "close-popup-bat-range");
  this._bindClose(root, "popup-bat-standby", "close-popup-bat-standby");
  this._bindClose(root, "popup-bat-cycles", "close-popup-bat-cycles");
  this._bindClose(root, "popup-charge-acdc", "close-popup-charge-acdc");
  this._bindClose(root, "popup-speed-opt", "close-popup-speed-opt");
  this._bindClose(root, "popup-eff-details", "close-popup-eff-details");
  this._bindClose(root, "popup-cons-cal", "close-popup-cons-cal");
  this._bindClose(root, "popup-tag-summary", "close-popup-tag-summary");
  this._bindClose(root, "popup-cost-ice", "close-popup-cost-ice");
  this._bindClose(root, "popup-cost-abos", "close-popup-cost-abos");
  this._bindClose(root, "popup-climate-usage", "close-popup-climate-usage");
  this._bindClose(root, "popup-charge-edit", "close-popup-charge-edit");
  this._bindClose(root, "popup-trip-score", "close-popup-trip-score");
  this._bindClose(root, "popup-trip-meta", "close-popup-trip-meta");
  this._bindClose(root, "popup-share-card", "close-popup-share-card");
  this._bindClose(root, "popup-catalog-export", "close-popup-catalog-export");
  this._bindClose(root, "popup-friends", "close-popup-friends");
  root.querySelectorAll("dialog.ev-sheet").forEach((dlg) => this._attachSheetSwipeDismiss(dlg));

  const tdShareBtn = root.getElementById("td-share-btn");
  if (tdShareBtn) tdShareBtn.addEventListener("click", () => this._openShareCardPopup("trip"));
  const stShareBtn = root.getElementById("st-share-btn");
  if (stShareBtn) stShareBtn.addEventListener("click", () => this._openShareCardPopup("period"));

  root.querySelectorAll("#share-aspect-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._shareAspect = btn.dataset.aspect === "1:1" ? "1:1" : "4:5";
      this._renderShareCardPopup();
    });
  });
  root.querySelectorAll("#share-theme-toggle .mini-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      this._shareTheme = btn.dataset.sthe === "light" ? "light" : "dark";
      this._renderShareCardPopup();
    });
  });
  const sharePrivBtn = root.getElementById("share-privacy-btn");
  if (sharePrivBtn) {
    sharePrivBtn.addEventListener("click", () => {
      this._sharePrivacyBlur = !this._sharePrivacyBlur;
      this._renderShareCardPopup();
    });
  }
  const shareCostBtn = root.getElementById("share-cost-btn");
  if (shareCostBtn) {
    shareCostBtn.addEventListener("click", () => {
      this._shareShowCost = !this._shareShowCost;
      this._renderShareCardPopup();
    });
  }
  const shareDlPngBtn = root.getElementById("share-dl-png-btn");
  if (shareDlPngBtn) shareDlPngBtn.addEventListener("click", () => this._downloadShareCardPng());
  const shareDlSvgBtn = root.getElementById("share-dl-svg-btn");
  if (shareDlSvgBtn) shareDlSvgBtn.addEventListener("click", () => this._downloadShareCardSvg());
  const shareNativeBtn = root.getElementById("share-native-btn");
  if (shareNativeBtn) shareNativeBtn.addEventListener("click", () => this._nativeShareCardPng());

  const stEffExpBtn = root.getElementById("st-eff-export-btn");
  if (stEffExpBtn) stEffExpBtn.addEventListener("click", () => this._openCatalogExportPopup());
  const stCommBar = root.getElementById("st-community-bar");
  if (stCommBar) stCommBar.addEventListener("click", () => this._openFriendsPopup());
  const stFriendsManageBtn = root.getElementById("st-friends-manage-btn");
  if (stFriendsManageBtn) stFriendsManageBtn.addEventListener("click", () => this._openFriendsPopup());

  const catExpModelInp = root.getElementById("cat-exp-model-inp");
  if (catExpModelInp) {
    catExpModelInp.addEventListener("input", () => {
      if (!this._catalogExportData) return;
      this._catalogExportData.vehicle_label = String(catExpModelInp.value || "").trim().slice(0, 80);
      this._renderCatalogExportPopup(false);
    });
  }
  const catExpCopyBtn = root.getElementById("cat-exp-copy-btn");
  if (catExpCopyBtn) {
    catExpCopyBtn.addEventListener("click", async () => {
      const jsonText = root.getElementById("cat-exp-json-pre")?.textContent || "";
      if (!jsonText) return;
      try { await navigator.clipboard?.writeText(jsonText); } catch {}
      const lbl = root.getElementById("cat-exp-copy-lbl");
      if (lbl) {
        lbl.textContent = this._t("cat_exp_copied");
        setTimeout(() => { lbl.textContent = this._t("cat_exp_copy"); }, 1400);
      }
    });
  }
  const catExpDlBtn = root.getElementById("cat-exp-dl-btn");
  if (catExpDlBtn) {
    catExpDlBtn.addEventListener("click", () => {
      const jsonText = root.getElementById("cat-exp-json-pre")?.textContent || "";
      if (!jsonText) return;
      const slug = String(this._catalogExportData?.profile_id || "ev_profile").replace(/[^a-z0-9_-]+/gi, "_");
      this._triggerTextDownload(`${slug}_catalog.json`, jsonText, "application/json");
    });
  }

  const frCopyWhBtn = root.getElementById("fr-copy-webhook-btn");
  if (frCopyWhBtn) {
    frCopyWhBtn.addEventListener("click", async () => {
      const path = root.getElementById("fr-webhook-path")?.textContent || "";
      const fullUrl = path && window.location?.origin ? `${window.location.origin}${path}` : path;
      try { await navigator.clipboard?.writeText(fullUrl); } catch {}
    });
  }
  const frSyncBtn = root.getElementById("fr-sync-now-btn");
  if (frSyncBtn) frSyncBtn.addEventListener("click", () => this._syncFriendsNow());
  const frCopySelfBtn = root.getElementById("fr-copy-self-btn");
  if (frCopySelfBtn) frCopySelfBtn.addEventListener("click", () => this._copyOwnFriendPacket());
  const frImportBtn = root.getElementById("fr-import-btn");
  if (frImportBtn) frImportBtn.addEventListener("click", () => this._importFriendJson());
  const frOpenCatBtn = root.getElementById("fr-open-catalog-btn");
  if (frOpenCatBtn) {
    frOpenCatBtn.addEventListener("click", () => {
      const frDlg = root.getElementById("popup-friends");
      if (frDlg?.open) {
        frDlg._skipHistoryBack = true;
        frDlg.close();
      }
      this._openCatalogExportPopup();
    });
  }

  this._bindPopupTrigger(root, "sh-bat-range-open-btn", "popup-bat-range", () => {
    const hasGps = Boolean(this._eff("location_entity"));
    const batRmWrap = root.getElementById("sh-bat-rm-wrap");
    if (batRmWrap) batRmWrap.classList.toggle("hidden", !hasGps);
    if (hasGps) {
      this._loadAndRenderRangeMap(false);
      if (this._batRangeMap && typeof this._batRangeMap.invalidateSize === "function") {
        this._batRangeMap.invalidateSize();
      }
    }
  });
  this._bindPopupTrigger(root, "sh-standby-open-btn", "popup-bat-standby", () => this._renderBatterySheet());
  this._bindPopupTrigger(root, "sh-cycles-open-btn", "popup-bat-cycles", () => this._renderBatterySheet());
  this._bindPopupTrigger(root, "sh-cstats-acdc-open-btn", "popup-charge-acdc", () => this._renderChargeStatsPane());
  this._bindPopupTrigger(root, "trip-tag-summary-card", "popup-tag-summary", () => this._renderTripTagBarAndSummary());
  this._bindPopupTrigger(root, "st-ice-card", "popup-cost-ice", () => this._renderStatsSheet());
  this._bindPopupTrigger(root, "st-abo-open-btn", "popup-cost-abos", () => this._renderStatsSheet());
  this._bindPopupTrigger(root, "sh-climate-usage-card", "popup-climate-usage", () => this._updateValues());
  this._bindPopupTrigger(root, "td-score-tile", "popup-trip-score", () => {
    if (this._selectedTrip) this._renderTripScoreCard(this._selectedTrip);
  });
  this._bindPopupTrigger(root, "td-meta-open-btn", "popup-trip-meta", () => {
    if (this._selectedTrip) this._renderTripMetaCard(this._selectedTrip);
  });

  root.addEventListener("click", (ev) => {
    const pill = ev.target?.closest?.(".seg-tab, .mini-pill");
    if (!pill) return;
    const scope = pill.closest("dialog") || root;
    requestAnimationFrame(() => this._syncSlidePills(scope));
  });

  }
};
