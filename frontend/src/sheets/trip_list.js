import { fmtNum, formatDeDate, toIsoDate } from "../helpers/format.js";
import { tr } from "../i18n/index.js";

export const TripListSheetMixin = (Base) => class extends Base {
  async _triggerRefreshTripNames() {
    if (!this._hass || typeof this._hass.callWS !== "function") return;
    const entryId = this._integrationEntry?.entry_id || this._config.entry_id || "";
    this._nameRefreshActive = true;
    this._renderOpenSheets();
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/refresh_trip_names",
        entry_id: String(entryId),
        force: true,
      });
      if (Array.isArray(res?.charges)) {
        this._integrationCharges = res.charges
          .map((r) => this._normalizeCharge(r))
          .sort((a, b) => (b.ts || 0) - (a.ts || 0));
      }
      if (Array.isArray(res?.trips) || Array.isArray(res?.charges)) {
        if (Array.isArray(res?.trips)) {
          this._integrationTrips = res.trips
            .map((r) => this._normalizeTrip(r))
            .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        }
        this._rebuildMergedData();
        this._updateValues();
      }
      this._nameRefreshActive = Boolean(res?.running);
      this._renderOpenSheets();
      if (this._nameRefreshActive && !this._nameRefreshPollTimer) {
        this._nameRefreshPollTimer = setInterval(() => {
          if (!this._nameRefreshActive) {
            clearInterval(this._nameRefreshPollTimer);
            this._nameRefreshPollTimer = null;
            return;
          }
          this._loadIntegrationData(true);
        }, 4500);
      }
    } catch (err) {
      this._nameRefreshActive = false;
      this._renderOpenSheets();
      console.warn("[ev-hero-card] refresh_trip_names failed:", err);
    }
  }

  _getTripEffectiveTags(tr) {
    if (!tr) return [];
    if (Array.isArray(tr.effectiveTags)) return tr.effectiveTags;
    return Array.isArray(tr.tags) ? tr.tags : [];
  }

  _getAllExistingTags() {
    const seen = new Map();
    const pushTag = (tg) => {
      const clean = String(tg || "").trim();
      if (!clean) return;
      const low = clean.toLowerCase();
      if (!seen.has(low)) seen.set(low, clean);
    };
    for (const tr of this._trips || []) {
      for (const tg of this._getTripEffectiveTags(tr)) pushTag(tg);
    }
    for (const ch of this._charges || []) {
      for (const tg of this._getChargeEffectiveTags(ch)) pushTag(tg);
    }
    for (const abo of this._ensureAbosLoaded()) {
      for (const tg of abo.tags || []) pushTag(tg);
    }
    return Array.from(seen.values());
  }

  async _saveSelectedTripMeta(tags, extraCosts, excludedTags = null) {
    const t = this._selectedTrip;
    if (!t || !t.id || !this._hass || typeof this._hass.callWS !== "function") return;
    const entryId = this._integrationEntry?.entry_id || this._config.entry_id || "";
    const exList = Array.isArray(excludedTags)
      ? excludedTags
      : Array.isArray(t.excludedTags)
      ? t.excludedTags
      : [];
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/update_trip_meta",
        entry_id: String(entryId),
        trip_id: String(t.id),
        tags,
        excluded_tags: exList,
        extra_costs: extraCosts,
      });
      if (Array.isArray(res?.trips)) {
        this._integrationTrips = res.trips
          .map((r) => this._normalizeTrip(r))
          .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        this._rebuildMergedData();
        const refreshed = this._trips.find((x) => String(x.id || x.ts || "") === String(t.id));
        if (refreshed) this._selectedTrip = refreshed;
        this._updateValues();
        this._renderOpenSheets();
      }
    } catch (err) {
      console.warn("[ev-hero-card] update_trip_meta failed:", err);
    }
  }

  _addTagToSelectedTrip(tagStr) {
    const t = this._selectedTrip;
    if (!t) return;
    const low = tagStr.toLowerCase();
    const cur = Array.isArray(t.tags) ? [...t.tags] : [];
    if (!cur.some((x) => x.toLowerCase() === low)) cur.push(tagStr);
    if (Array.isArray(t.excludedTags)) {
      t.excludedTags = t.excludedTags.filter((x) => x.toLowerCase() !== low);
    }
    this._saveSelectedTripMeta(cur, Array.isArray(t.extraCosts) ? t.extraCosts : []);
  }

  _removeTagFromSelectedTrip(tagStr) {
    const t = this._selectedTrip;
    if (!t) return;
    const low = tagStr.toLowerCase();
    const next = (Array.isArray(t.tags) ? t.tags : []).filter((x) => x.toLowerCase() !== low);
    const wasAuto = Array.isArray(t.autoTags) && t.autoTags.some((x) => x.toLowerCase() === low);
    if (wasAuto) {
      const ex = Array.isArray(t.excludedTags) ? [...t.excludedTags] : [];
      if (!ex.some((x) => x.toLowerCase() === low)) ex.push(tagStr);
      t.excludedTags = ex;
    }
    this._saveSelectedTripMeta(next, Array.isArray(t.extraCosts) ? t.extraCosts : []);
  }

  _addExtraCostToSelectedTrip(label, amount) {
    const t = this._selectedTrip;
    if (!t) return;
    const cur = Array.isArray(t.extraCosts) ? [...t.extraCosts] : [];
    cur.push({ id: `ec_${Date.now()}`, label, amount: Math.round(amount * 100) / 100 });
    this._saveSelectedTripMeta(Array.isArray(t.tags) ? t.tags : [], cur);
  }

  _removeExtraCostFromSelectedTrip(ecId) {
    const t = this._selectedTrip;
    if (!t) return;
    const next = (Array.isArray(t.extraCosts) ? t.extraCosts : []).filter((x) => String(x.id) !== String(ecId));
    this._saveSelectedTripMeta(Array.isArray(t.tags) ? t.tags : [], next);
  }

  _renderTripMetaCard(t) {
    const root = this.shadowRoot;
    const card = root.getElementById("td-meta-card");
    const mBtn = root.getElementById("td-meta-open-btn");
    if (!card && !mBtn) return;
    const canEdit = this._tripsSource === "integration" && Boolean(t?.id);
    if (card) card.classList.toggle("hidden", !canEdit);
    if (mBtn) mBtn.classList.toggle("hidden", !canEdit);
    this._syncTdBentoLayout();
    if (!canEdit) return;

    const tagsEl = root.getElementById("td-tags-list");
    const expTags = Array.isArray(t.tags) ? t.tags : [];
    const autoTags = Array.isArray(t.autoTags)
      ? t.autoTags.filter((tg) => !expTags.some((e) => e.toLowerCase() === tg.toLowerCase()))
      : [];
    const curTags = this._getTripEffectiveTags(t);
    const chipsHtml = [
      ...expTags.map((tg) => {
        const eTg = this._escXml(tg);
        return `<span class="tag-chip"${this._tagStyleAttr(tg)}>${this._tagDotHtml(tg)}#${eTg}<button type="button" data-rm-tag="${eTg}">×</button></span>`;
      }),
      ...autoTags.map((tg) => {
        const eTg = this._escXml(tg);
        return `<span class="tag-chip suggest"${this._tagStyleAttr(tg, false, true)} title="${this._escXml(this._t("abo_auto_trips"))}">${this._tagDotHtml(tg)}#${eTg} · auto<button type="button" data-rm-tag="${eTg}">×</button></span>`;
      }),
    ];
    tagsEl.innerHTML = chipsHtml.length
      ? chipsHtml.join("")
      : `<span class="sheet-sub" style="font-size:11px;">${this._escXml(this._t("abo_no_tags"))}</span>`;
    tagsEl.querySelectorAll("[data-rm-tag]").forEach((btn) => {
      btn.addEventListener("click", () => this._removeTagFromSelectedTrip(btn.dataset.rmTag));
    });
    tagsEl.querySelectorAll("[data-tag-color-pick]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        this._openTagColorWheel(btn.dataset.tagColorPick);
      });
    });

    const sugEl = root.getElementById("td-tags-suggest");
    const smartSugs = this._getSmartTripTagSuggestions(t);
    if (sugEl) {
      sugEl.classList.toggle("hidden", !smartSugs.length);
      sugEl.innerHTML = smartSugs
        .map((s) => {
          const cls = s.isNew ? "tag-chip suggest smart-new" : "tag-chip suggest";
          const prefix = s.isNew ? `${this._ico("mdi:star-four-points", "tone-accent")}+ ` : s.score >= 85 ? `${this._ico("mdi:star-outline", "tone-accent")}+ ` : "+ ";
          const dot = s.isNew ? "" : this._tagDotHtml(s.tag, false);
          return `<button type="button" class="${cls}"${s.isNew ? "" : this._tagStyleAttr(s.tag, false, true)} data-add-tag="${this._escXml(s.tag)}" title="${this._escXml(s.reason)}">${dot}${prefix}${this._escXml(s.tag)}</button>`;
        })
        .join("");
      sugEl.querySelectorAll("[data-add-tag]").forEach((btn) => {
        btn.addEventListener("click", () => this._addTagToSelectedTrip(btn.dataset.addTag));
      });
    }

    const ecEl = root.getElementById("td-ec-list");
    const curEc = Array.isArray(t.extraCosts) ? t.extraCosts : [];
    ecEl.classList.toggle("hidden", !curEc.length && !this._tdEcEditOpen);
    ecEl.innerHTML = curEc.length
      ? curEc.map((ec) => `<div class="ec-row"><span>${this._escXml(ec.label)}</span><span style="display:inline-flex;align-items:center;gap:6px;"><b>${this._escXml(this._fmtMoney(ec.amount, 2))}</b><button type="button" class="ec-del" data-rm-ec="${this._escXml(ec.id)}">×</button></span></div>`).join("")
      : `<span class="sheet-sub" style="font-size:11px;">${this._escXml(this._t("no_extra_costs"))}</span>`;
    ecEl.querySelectorAll("[data-rm-ec]").forEach((btn) => {
      btn.addEventListener("click", () => this._removeExtraCostFromSelectedTrip(btn.dataset.rmEc));
    });

    const tdTagWrap = root.getElementById("td-tag-editor-wrap");
    const tdEcWrap = root.getElementById("td-ec-editor-wrap");
    const tdTagBtn = root.getElementById("td-tag-edit-toggle");
    const tdEcBtn = root.getElementById("td-ec-edit-toggle");
    if (tdTagWrap) tdTagWrap.classList.toggle("hidden", !this._tdTagEditOpen);
    if (tdEcWrap) tdEcWrap.classList.toggle("hidden", !this._tdEcEditOpen);
    if (tdTagBtn) tdTagBtn.classList.toggle("active", this._tdTagEditOpen);
    if (tdEcBtn) tdEcBtn.classList.toggle("active", this._tdEcEditOpen);

    const mVal = root.getElementById("td-meta-tile-val");
    const mSub = root.getElementById("td-meta-tile-sub");
    const isDeM = this._lang() === "de";
    const ecSum = curEc.reduce((acc, x) => acc + (Number(x.amount) || 0), 0);
    if (mVal) {
      if (curTags.length) {
        mVal.textContent = curTags.slice(0, 2).map((x) => `#${x}`).join(" ") + (curTags.length > 2 ? ` +${curTags.length - 2}` : "");
      } else if (ecSum > 0) {
        mVal.textContent = `+${this._fmtMoney(ecSum, 2)}`;
      } else {
        mVal.textContent = isDeM ? "+ Tag / Kosten" : "+ Tag / Costs";
      }
    }
    if (mSub) {
      if (ecSum > 0 && curTags.length) {
        mSub.textContent = isDeM ? `+${this._fmtMoney(ecSum, 2)} Zusatzkosten` : `+${this._fmtMoney(ecSum, 2)} extra costs`;
      } else if (ecSum > 0) {
        mSub.textContent = isDeM ? `${curEc.length} Zusatzkosten` : `${curEc.length} extra costs`;
      } else if (curTags.length) {
        mSub.textContent = isDeM ? "Tags & Zusatzkosten bearbeiten" : "Edit tags & extra costs";
      } else {
        mSub.textContent = isDeM ? "Maut, Fähre, Tags" : "Tolls, ferry, tags";
      }
    }
    this._syncTdBentoLayout();
  }

  _renderTripTagBarAndSummary() {
    const root = this.shadowRoot;
    const bar = root.getElementById("trip-tag-filter-bar");
    const sumCard = root.getElementById("trip-tag-summary-card");
    if (!bar || !sumCard) return;

    const allTags = this._getAllExistingTags();
    if (!allTags.length) {
      this._selectedTripTag = "";
      bar.classList.add("hidden");
      sumCard.classList.add("hidden");
      return;
    }
    if (this._selectedTripTag && !allTags.some((x) => x.toLowerCase() === this._selectedTripTag.toLowerCase())) {
      this._selectedTripTag = "";
    }

    bar.classList.remove("hidden");
    bar.innerHTML = [
      `<button type="button" class="tag-pill ${!this._selectedTripTag ? "active" : ""}" data-tag-filter="">${this._escXml(this._t("filter_all"))}</button>`,
      ...allTags.map((tg) => {
        const isAct = this._selectedTripTag.toLowerCase() === tg.toLowerCase();
        const eTg = this._escXml(tg);
        return `<span role="button" tabindex="0" class="tag-pill ${isAct ? "active" : ""}"${this._tagStyleAttr(tg, isAct)} data-tag-filter="${eTg}">${this._tagDotHtml(tg, true)}<span>#${eTg}</span></span>`;
      }),
    ].join("");

    bar.querySelectorAll("[data-tag-color-pick]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        this._openTagColorWheel(btn.dataset.tagColorPick);
      });
    });
    bar.querySelectorAll("[data-tag-filter]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        if (e.target.closest("[data-tag-color-pick]")) return;
        this._selectedTripTag = btn.dataset.tagFilter || "";
        this._renderStatsSheet();
      });
    });

    if (!this._selectedTripTag) {
      sumCard.classList.add("hidden");
      return;
    }

    const matched = this._trips.filter((tr) => Array.isArray(tr.tags) && this._getTripEffectiveTags(tr).some((tg) => tg.toLowerCase() === this._selectedTripTag.toLowerCase()));
    sumCard.classList.remove("hidden");

    const sumAll = this._computeStatsSummary();
    let totKm = 0, totKwh = 0, totDrive = 0, totTotal = 0, totChgMin = 0, totPauseMin = 0;
    let totEnergyCost = 0, totExtraCost = 0, totAboShare = 0;
    let chgCount = 0, chgKwh = 0, chgCost = 0;
    let minTs = Infinity, maxTs = 0;

    for (const tr of matched) {
      totKm += Number(tr.km || 0);
      const kwh = Number(tr.kwh || 0) > 0 ? Number(tr.kwh) : (Number(tr.km || 0) * sumAll.avgCons) / 100;
      totKwh += kwh;
      const dMin = Number(tr.driveDuration || tr.duration || 0);
      const cMin = Number(tr.chargeDuration || 0);
      const pMin = Number(tr.pauseDuration || 0);
      totDrive += dMin;
      totChgMin += cMin;
      totPauseMin += pMin;
      totTotal += Number(tr.totalDuration || (dMin + cMin + pMin));
      const eCost = Number.isFinite(tr.energyCost) && tr.energyCost !== null ? tr.energyCost : kwh * sumAll.avgPrice;
      totEnergyCost += eCost;
      totExtraCost += Number(tr.extraCostsTotal || 0);
      totAboShare += Number(tr.aboCostShare || 0);

      if (tr.ts > 0) {
        minTs = Math.min(minTs, tr.ts);
        maxTs = Math.max(maxTs, tr.ts + Math.max(1, Number(tr.totalDuration || dMin)) * 60000);
      }
      for (const st of Array.isArray(tr.stops) ? tr.stops : []) {
        if (st.type === "charge") {
          chgCount += 1;
          chgKwh += Number(st.kwh || 0);
          chgCost += Number(st.cost || 0);
        }
      }
    }

    if (chgCount === 0 && minTs < Infinity && maxTs > minTs) {
      for (const c of this._charges || []) {
        if (c.ts >= minTs - 3600000 && c.ts <= maxTs + 3600000) {
          chgCount += 1;
          chgKwh += Number(c.kwh || 0);
          chgCost += Number(c.cost || 0);
        }
      }
    }

    const avgCons = totKm > 0.1 ? (totKwh / totKm) * 100 : 0;
    const avgSpd = totDrive > 0 ? totKm / (totDrive / 60) : 0;

    const tripTagTitleEl = root.getElementById("tag-sum-title");
    tripTagTitleEl.innerHTML = `<span style="display:inline-flex;align-items:center;gap:6px;">${this._tagDotHtml(this._selectedTripTag)}#${this._escXml(this._selectedTripTag)}</span>`;
    const tripTagDot = tripTagTitleEl.querySelector("[data-tag-color-pick]");
    if (tripTagDot) {
      tripTagDot.addEventListener("click", (e) => {
        e.stopPropagation();
        this._openTagColorWheel(this._selectedTripTag);
      });
    }
    const pTagTitle = root.getElementById("tag-sum-popup-title");
    if (pTagTitle) pTagTitle.textContent = `#${this._selectedTripTag}`;
    root.getElementById("tag-sum-count").textContent = `${matched.length} ${matched.length === 1 ? this._t("trip_one") : this._t("trip_many")}`;
    const tagCompLine = root.getElementById("tag-sum-compact-line");
    if (tagCompLine) {
      const avgTagC = totKm > 0.1 ? (totKwh / totKm) * 100 : sumAll.avgCons;
      tagCompLine.textContent = `${this._fmtDist(totKm, 0)} · ${fmtNum(totKwh, 0)} kWh · ${this._avgMark()} ${this._fmtConsumptionVal(avgTagC)} ${this._consumptionUnitLabel()}`;
    }
    root.getElementById("tag-sum-km").textContent = this._fmtDist(totKm, 1);
    root.getElementById("tag-sum-kwh").textContent = `${fmtNum(totKwh, 1)} kWh`;
    root.getElementById("tag-sum-cons").textContent = avgCons > 0 ? this._fmtConsumptionVal(avgCons) : "–";
    root.getElementById("tag-sum-cons-u").textContent = this._consumptionUnitLabel();
    root.getElementById("tag-sum-spd").textContent = avgSpd > 0 ? `${fmtNum(this._convDist(avgSpd), 1)} ${this._speedUnit()}` : "–";
    root.getElementById("tag-sum-drive").textContent = `${this._t("drive_time_lbl")} ${this._formatDuration(totDrive)}`;

    const timeParts = [`${this._t("travel_time_lbl")}: ${this._formatDuration(totTotal)}`];
    if (totChgMin > 0) timeParts.push(`${this._t("charge_time_lbl")}: ${this._formatDuration(totChgMin)}`);
    if (totPauseMin > 0) timeParts.push(`${this._t("breaks_lbl")}: ${this._formatDuration(totPauseMin)}`);
    if (chgCount > 0) timeParts.push(`${this._t("charge_stops_lbl")}: ${chgCount}× (+${fmtNum(chgKwh, 1)} kWh)`);
    root.getElementById("tag-sum-times").textContent = timeParts.join(" · ");
  }

  async _submitMergeTrips() {
    const ids = Array.from(this._tripMergeSelectedIds);
    if (ids.length < 2 || !this._hass || typeof this._hass.callWS !== "function") return;
    const entryId = this._integrationEntry?.entry_id || this._config.entry_id || "";
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/merge_trips",
        entry_id: String(entryId),
        trip_ids: ids,
      });
      this._tripMergeMode = false;
      this._tripMergeSelectedIds.clear();
      if (Array.isArray(res?.trips)) {
        this._integrationTrips = res.trips
          .map((r) => this._normalizeTrip(r))
          .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        this._rebuildMergedData();
        this._updateValues();
        this._renderOpenSheets();
        this._resolveTripAddressesAsync();
      } else {
        await this._loadIntegrationData(true);
      }
    } catch (err) {
      console.warn("[ev-hero-card] merge_trips failed:", err);
    }
  }

  async _submitUnmergeSelectedTrip() {
    const t = this._selectedTrip;
    if (!t || !t.id || !this._hass || typeof this._hass.callWS !== "function") return;
    const entryId = this._integrationEntry?.entry_id || this._config.entry_id || "";
    try {
      const res = await this._hass.callWS({
        type: "ev_cockpit/unmerge_trip",
        entry_id: String(entryId),
        trip_id: String(t.id),
      });
      const dlg = this.shadowRoot?.getElementById("sheet-trip-detail");
      if (dlg && dlg.open) dlg.close();
      this._selectedTrip = null;
      if (Array.isArray(res?.trips)) {
        this._integrationTrips = res.trips
          .map((r) => this._normalizeTrip(r))
          .sort((a, b) => (b.ts || 0) - (a.ts || 0));
        this._rebuildMergedData();
        this._updateValues();
        this._renderOpenSheets();
        this._resolveTripAddressesAsync();
      } else {
        await this._loadIntegrationData(true);
      }
    } catch (err) {
      console.warn("[ev-hero-card] unmerge_trip failed:", err);
    }
  }

  _renderTripList(container, list) {
    if (!container) return;
    if (!list.length) {
      container.innerHTML = `<div class="empty-note">${this._t("no_trips")}</div>`;
      return;
    }
    const sum = this._computeStatsSummary();
    const inMerge = this._tripMergeMode;
    container.innerHTML = list
      .map((t) => {
        const estCost = (t.kwh > 0 ? t.kwh : (t.km * sum.avgCons) / 100) * sum.avgPrice;
        const consText =
          t.consumption > 0
            ? `${this._fmtConsumptionVal(t.consumption)} ${this._consumptionUnitLabel()}`
            : `~${this._fmtMoney(estCost, 2)}`;
        const hasRoute = Array.isArray(t.track) && t.track.length >= 2;
        const isMerged = Array.isArray(t.legs) && t.legs.length >= 2;
        const tid = String(t.id || t.ts || "");
        const isSel = inMerge && tid && this._tripMergeSelectedIds.has(tid);
        const legBadge = isMerged
          ? `<span class="lt-badge">${this._t("long_trip_badge", { n: t.legs.length })}</span>`
          : "";
        const effRowTags = this._getTripEffectiveTags(t);
        const tagBadges = effRowTags.length
          ? effRowTags.slice(0, 2).map((tg) => `<span class="tag-mini-badge"${this._tagStyleAttr(tg)}>${this._tagDotHtml(tg, false)}#${this._escXml(tg)}</span>`).join("")
          : "";
        const durDisp = isMerged && t.totalDuration > t.duration
          ? `${this._formatDuration(t.duration)} / ${this._formatDuration(t.totalDuration)}`
          : t.duration > 0
          ? this._formatDuration(t.duration)
          : "";
        const rawTitleText = t.from ? `${this._dispName(t.from)} → ${this._dispName(t.to)}` : this._dispName(String(t.to || ""));
        const titleLen = rawTitleText.length;
        const titleFsPx = titleLen <= 24 ? 13 : titleLen <= 34 ? 12 : titleLen <= 46 ? 11.2 : 10.4;
        return `
          <button type="button" class="hist-row trip-row clickable ${isSel ? "merge-sel" : ""}" data-trip-idx="${t._idx}" data-trip-id="${this._escXml(tid)}">
            <div class="hist-left">
              ${inMerge ? `<span class="merge-check">${isSel ? "✓" : ""}</span>` : `<span class="icon-badge"><ha-icon icon="${isMerged ? "mdi:map-marker-distance" : "mdi:road-variant"}"></ha-icon></span>`}
              <div class="hist-text">
                <div class="hist-title" style="--trip-title-fs:${titleFsPx}px;">${this._escXml(rawTitleText)}${legBadge}${tagBadges}</div>
                <div class="hist-sub">${formatDeDate(t.date)}${t.time ? ` · ${t.time}` : ""}${
          durDisp ? ` · ${durDisp}` : ""
        }</div>
              </div>
            </div>
            <div class="hist-right-wrap">
              <div class="hist-right">
                <div class="hist-val">${this._fmtDist(t.km, 1)}</div>
                <div class="hist-sub hist-cons-row">${this._scoreBadgeHtml(t.efficiencyScore, t.scoreConfidence)}${consText ? `<span>${consText}</span>` : ""}</div>
              </div>
              ${!inMerge && hasRoute ? `<ha-icon class="row-chev" icon="mdi:map-outline"></ha-icon>` : ""}
            </div>
          </button>`;
      })
      .join("");

    container.querySelectorAll(".trip-row").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (this._tripMergeMode) {
          const tid = btn.dataset.tripId;
          if (!tid) return;
          if (this._tripMergeSelectedIds.has(tid)) this._tripMergeSelectedIds.delete(tid);
          else this._tripMergeSelectedIds.add(tid);
          this._renderStatsSheet();
          return;
        }
        this._openTripDetail(Number(btn.dataset.tripIdx));
      });
    });
  }

  _renderTripCalendar() {
    const root = this.shadowRoot;
    const y = this._tripCalMonth.getFullYear();
    const m = this._tripCalMonth.getMonth();
    root.getElementById("trip-cal-month-label").textContent = `${this._months(false)[m]} ${y}`;

    const byDate = new Map();
    for (const t of this._trips) {
      const list = byDate.get(t.date) || [];
      list.push(t);
      byDate.set(t.date, list);
    }

    const firstDay = new Date(y, m, 1);
    const startOffset = (firstDay.getDay() + 6) % 7;
    const daysInMonth = new Date(y, m + 1, 0).getDate();
    const todayIso = toIsoDate(new Date());

    let cellsHtml = this._daysShort().map((d) => `<div class="cal-dow">${d}</div>`).join("");
    for (let i = 0; i < startOffset; i++) cellsHtml += `<div class="cal-day empty"></div>`;

    const monthPrefix = `${y}-${String(m + 1).padStart(2, "0")}`;
    if (!this._selectedTripCalDate || !this._selectedTripCalDate.startsWith(monthPrefix)) {
      const firstTripInMonth = this._trips.find((t) => t.date.startsWith(monthPrefix));
      this._selectedTripCalDate = firstTripInMonth ? firstTripInMonth.date : "";
    }

    for (let d = 1; d <= daysInMonth; d++) {
      const iso = `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      const hasTrip = (byDate.get(iso) || []).length > 0;
      const isSel = iso === this._selectedTripCalDate;
      const isToday = iso === todayIso;
      cellsHtml += `
        <button type="button" class="cal-day ${hasTrip ? "has-charge" : ""} ${isSel ? "selected" : ""} ${isToday ? "today" : ""}" data-date="${iso}">
          <span>${d}</span>
          ${hasTrip ? `<i class="cal-dot"></i>` : ""}
        </button>`;
    }

    const grid = root.getElementById("trip-cal-grid");
    grid.innerHTML = cellsHtml;
    grid.querySelectorAll("button.cal-day").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._selectedTripCalDate = btn.dataset.date;
        this._renderTripCalendar();
      });
    });

    const detailBox = root.getElementById("trip-cal-day-detail");
    const dayItems = this._selectedTripCalDate ? byDate.get(this._selectedTripCalDate) || [] : [];
    if (dayItems.length) {
      this._renderTripList(detailBox, dayItems);
    } else {
      detailBox.innerHTML = `<div class="empty-note">${
        this._selectedTripCalDate
          ? this._t("no_trip_on_day", { d: formatDeDate(this._selectedTripCalDate) })
          : this._t("tap_day_trip")
      }</div>`;
    }
  }
};
