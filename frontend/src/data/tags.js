import { escHtml, formatDeDate, toIsoDate } from "../helpers/format.js";
import { tr } from "../i18n/index.js";

export const TagsMixin = (Base) => class extends Base {

  _getTagColor(tagStr) {
    const low = String(tagStr || "").trim().toLowerCase();
    if (!low) return "";
    const c = this._tagColors?.[low];
    return typeof c === "string" && /^#[0-9a-fA-F]{6}$/.test(c) ? c : "";
  }

  _hexToRgb(hex) {
    const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(String(hex || ""));
    if (!m) return { r: 52, g: 232, b: 135 };
    return { r: parseInt(m[1], 16), g: parseInt(m[2], 16), b: parseInt(m[3], 16) };
  }

  _rgbToHex(r, g, b) {
    const c = (n) => Math.max(0, Math.min(255, Math.round(n))).toString(16).padStart(2, "0");
    return `#${c(r)}${c(g)}${c(b)}`;
  }

  _hsvToRgb(h, s, v) {
    const hh = ((h % 360) + 360) % 360;
    const c = v * s;
    const x = c * (1 - Math.abs(((hh / 60) % 2) - 1));
    const m = v - c;
    let r1 = 0, g1 = 0, b1 = 0;
    if (hh < 60) [r1, g1, b1] = [c, x, 0];
    else if (hh < 120) [r1, g1, b1] = [x, c, 0];
    else if (hh < 180) [r1, g1, b1] = [0, c, x];
    else if (hh < 240) [r1, g1, b1] = [0, x, c];
    else if (hh < 300) [r1, g1, b1] = [x, 0, c];
    else [r1, g1, b1] = [c, 0, x];
    return { r: (r1 + m) * 255, g: (g1 + m) * 255, b: (b1 + m) * 255 };
  }

  _rgbToHsv(r, g, b) {
    const rn = r / 255, gn = g / 255, bn = b / 255;
    const max = Math.max(rn, gn, bn), min = Math.min(rn, gn, bn);
    const d = max - min;
    let h = 0;
    if (d > 0) {
      if (max === rn) h = 60 * (((gn - bn) / d) % 6);
      else if (max === gn) h = 60 * ((bn - rn) / d + 2);
      else h = 60 * ((rn - gn) / d + 4);
    }
    if (h < 0) h += 360;
    const s = max === 0 ? 0 : d / max;
    return { h, s, v: max };
  }

  _contrastTextForHex(hex) {
    const { r, g, b } = this._hexToRgb(hex);
    const yiq = (r * 299 + g * 587 + b * 114) / 1000;
    return yiq >= 145 ? "#0b1116" : "#ffffff";
  }

  _tagStyleAttr(tagStr, isActive = false, isAuto = false, extraCss = "") {
    const hex = this._getTagColor(tagStr);
    let baseCss = "";
    if (hex) {
      if (isActive) {
        const fg = this._contrastTextForHex(hex);
        baseCss = `background:${hex};border-color:${hex};color:${fg};`;
      } else if (isAuto) {
        baseCss = `background:color-mix(in srgb, ${hex} 12%, var(--ev-bg));border-color:color-mix(in srgb, ${hex} 42%, transparent);`;
      } else {
        baseCss = `background:color-mix(in srgb, ${hex} 20%, var(--ev-bg));border-color:color-mix(in srgb, ${hex} 52%, transparent);`;
      }
    }
    const full = `${baseCss}${extraCss || ""}`;
    return full ? ` style="${full}"` : "";
  }

  _tagDotHtml(tagStr, clickable = true) {
    const hex = this._getTagColor(tagStr);
    const bg = hex || "var(--ev-accent)";
    if (!clickable) {
      return `<span class="tag-color-dot static" style="background:${bg};"></span>`;
    }
    return `<button type="button" class="tag-color-dot" data-tag-color-pick="${escHtml(tagStr)}" title="${this._escXml(this._t("tag_color_choose"))}" aria-label="${this._escXml(this._t("tag_color_choose"))}" style="background:${bg} !important;"></button>`;
  }

  _extractCpoTagCandidate(rawText) {
    const txt = String(rawText || "").trim();
    if (!txt) return "";
    const low = txt.toLowerCase();
    const rules = [
      [["ionity"], "IONITY"],
      [["enbw", "hypernetz", "mobility+"], "EnBW"],
      [["aral pulse", "aral"], "Aral pulse"],
      [["ewe go", "ewe-go", "ewego"], "EWE Go"],
      [["tesla", "supercharger"], "Tesla Supercharger"],
      [["fastned"], "Fastned"],
      [["allego"], "Allego"],
      [["shell recharge", "shell"], "Shell Recharge"],
      [["vattenfall", "incharge"], "Vattenfall"],
      [["e.on", "eon drive", "edri"], "E.ON Drive"],
      [["pfalzwerke"], "Pfalzwerke"],
      [["citywatt"], "Citywatt"],
      [["maingau", "einfachstromladen"], "Maingau"],
      [["aldi süd", "aldi sued", "aldi nord", "aldi"], "Aldi"],
      [["lidl"], "Lidl"],
      [["kaufland"], "Kaufland"],
      [["totalenergies", "total energies"], "TotalEnergies"],
      [["comfort charge"], "Comfort Charge"],
      [["lichtblick"], "LichtBlick"],
      [["teag", "thüringer energie"], "TEAG"],
      [["swlb", "stadtwerke ludwigsburg"], "SWLB"],
      [["deer"], "deer"],
      [["mvv"], "MVV"],
      [["rheinenergie"], "RheinEnergie"],
      [["stadtwerke münchen", "swm"], "SWM"],
      [["hamburger energiewerke", "stromnetz hamburg"], "Hamburg Energie"],
      [["edeka"], "Edeka"],
      [["rewe"], "REWE"],
      [["ikea"], "IKEA"],
      [["porsche charging"], "Porsche Charging"],
      [["audi charging"], "Audi charging hub"],
      [["mercedes-benz", "mercedes me charge"], "Mercedes-Benz Charging"],
      [["bp pulse"], "bp pulse"],
      [["circle k"], "Circle K"],
      [["electra"], "Electra"],
      [["atlante"], "Atlante"],
      [["be charge", "plenitude"], "Plenitude"],
      [["enel x", "ewiva"], "Ewiva"],
      [["iberdrola"], "Iberdrola"],
      [["endesa", "zunder"], "Zunder"],
      [["virta"], "Virta"],
      [["chargepoint"], "ChargePoint"],
      [["mer germany", "mer "], "Mer"],
    ];
    for (const [tokens, canonical] of rules) {
      if (tokens.some((tok) => low.includes(tok))) return canonical;
    }
    return "";
  }

  _cleanCityForTag(rawPlace) {
    const s = String(rawPlace || "").trim();
    if (!s || this._isPlaceholderPlaceName(s)) return "";
    const low = s.toLowerCase();
    if (["zuhause", "home", "domicile", "casa"].includes(low)) return "";
    // Take city part after comma if "Street 12, City", else strip trailing house numbers
    let cand = s.includes(",") ? s.split(",").pop().trim() : s;
    cand = cand.replace(/\s+\d+[a-zA-Z]?$/, "").trim();
    if (cand.length < 3 || cand.length > 32) return "";
    if (/^\d+$/.test(cand)) return "";
    return cand;
  }

  _getSmartChargeTagSuggestions(charge) {
    if (!charge) return [];
    const curSet = new Set(this._getChargeEffectiveTags(charge).map((x) => x.toLowerCase()));
    const allExisting = this._getAllExistingTags();
    const scored = new Map();

    const addCand = (label, score, reason, isNew = false) => {
      const clean = String(label || "").trim();
      if (!clean) return;
      const low = clean.toLowerCase();
      if (curSet.has(low)) return;
      const prev = scored.get(low);
      if (!prev || score > prev.score) {
        scored.set(low, {
          tag: prev ? prev.tag : clean,
          score,
          reason: prev && prev.score >= score ? prev.reason : reason,
          isNew: prev ? (prev.isNew && isNew) : isNew,
        });
      }
    };

    // 1. CPO detection from charge.cpo / location / stationAddress (e.g. "IONITY Merklingen" -> "IONITY")
    const cpoBlob = `${charge.cpo || ""} ${charge.location || ""} ${charge.stationAddress || ""}`;
    const detectedCpo = this._extractCpoTagCandidate(cpoBlob);
    const cpoLow = detectedCpo.toLowerCase();
    const cpoFirstToken = cpoLow.split(/\s+/)[0] || "";

    if (detectedCpo) {
      let matchedExistingCpo = false;
      for (const tg of allExisting) {
        const tgLow = tg.toLowerCase();
        if (tgLow === cpoLow || tgLow.includes(cpoLow) || (cpoFirstToken.length >= 4 && tgLow.includes(cpoFirstToken))) {
          addCand(tg, 120, this._t("tag_match_cpo", { cpo: detectedCpo }), false);
          matchedExistingCpo = true;
        }
      }
      if (!matchedExistingCpo) {
        addCand(detectedCpo, 96, this._t("tag_new_cpo", { cpo: detectedCpo }), true);
      }
    } else if (charge.isHome) {
      const homeLbl = this._t("home");
      const exHome = allExisting.find((tg) => tg.toLowerCase() === homeLbl.toLowerCase() || tg.toLowerCase() === "home" || tg.toLowerCase() === "zuhause");
      if (exHome) addCand(exHome, 105, this._t("tag_home_detected"), false);
      else addCand(homeLbl, 82, this._t("tag_new_home"), true);
    }

    // 2. Existing tags on active Abos covering this charge's date or matching CPO
    const chDate = String(charge.date || "").slice(0, 10);
    for (const abo of this._ensureAbosLoaded()) {
      if (!Array.isArray(abo.tags) || !abo.tags.length) continue;
      const aboCpo = this._extractCpoTagCandidate(abo.name || "");
      const dateInWin = chDate && abo.startDate && chDate >= abo.startDate && (!abo.endDate || chDate <= abo.endDate);
      if ((detectedCpo && aboCpo === detectedCpo) || dateInWin) {
        const boost = detectedCpo && aboCpo === detectedCpo ? 115 : 88;
        for (const tg of abo.tags) {
          addCand(tg, boost, this._t("tag_from_abo", { name: abo.name }), false);
        }
      }
    }

    // 3. Existing tags from trips/charges within +/- 24h (e.g. active roadtrip tag)
    const chTs = Number(charge.ts) || 0;
    if (chTs > 0) {
      for (const tr of this._trips || []) {
        const dtH = Math.abs((Number(tr.ts) || 0) - chTs) / 3600000;
        if (dtH <= 24) {
          for (const tg of this._getTripEffectiveTags(tr)) {
            addCand(tg, 110 - Math.min(20, dtH), this._t("tag_same_period_trip"), false);
          }
          // If near a long-distance trip without a tag yet, suggest "<DestinationCity> <YY>"
          if ((tr.mergedTrip || Number(tr.km) >= 65) && !this._getTripEffectiveTags(tr).length) {
            const city = this._cleanCityForTag(tr.to);
            const yr = String(tr.date || "").slice(2, 4);
            if (city && yr) {
              const cand = `${city} ${yr}`;
              if (!allExisting.some((x) => x.toLowerCase() === cand.toLowerCase())) {
                addCand(cand, 76, this._t("tag_new_travel"), true);
              }
            }
          }
        }
      }
      for (const other of this._charges || []) {
        if (other === charge) continue;
        const dtH = Math.abs((Number(other.ts) || 0) - chTs) / 3600000;
        if (dtH <= 24) {
          for (const tg of this._getChargeEffectiveTags(other)) {
            addCand(tg, 100 - Math.min(20, dtH), this._t("tag_same_period_chg"), false);
          }
        }
        // Same station / normalized location
        const sameLoc =
          charge.location &&
          other.location &&
          !this._isPlaceholderPlaceName(charge.location) &&
          charge.location.toLowerCase() === other.location.toLowerCase();
        if (sameLoc) {
          for (const tg of this._getChargeEffectiveTags(other)) {
            addCand(tg, 92, this._t("tag_same_loc", { loc: this._dispName(charge.location) }), false);
          }
        }
      }
    }

    // 4. Remaining existing tags as fallback
    for (const tg of allExisting) {
      addCand(tg, 20, this._t("tag_existing_tip"), false);
    }

    return Array.from(scored.values())
      .sort((a, b) => b.score - a.score)
      .slice(0, 8);
  }

  _getSmartTripTagSuggestions(trip) {
    if (!trip) return [];
    const curSet = new Set(this._getTripEffectiveTags(trip).map((x) => x.toLowerCase()));
    const allExisting = this._getAllExistingTags();
    const scored = new Map();

    const addCand = (label, score, reason, isNew = false) => {
      const clean = String(label || "").trim();
      if (!clean) return;
      const low = clean.toLowerCase();
      if (curSet.has(low)) return;
      const prev = scored.get(low);
      if (!prev || score > prev.score) {
        scored.set(low, {
          tag: prev ? prev.tag : clean,
          score,
          reason: prev && prev.score >= score ? prev.reason : reason,
          isNew: prev ? (prev.isNew && isNew) : isNew,
        });
      }
    };

    const trTs = Number(trip.ts) || 0;
    const trTrack = Array.isArray(trip.track) ? trip.track : [];
    const trStartPt = trTrack.length >= 1 ? trTrack[0] : null;
    const trEndPt = trTrack.length >= 2 ? trTrack[trTrack.length - 1] : null;
    const fromLow = String(trip.from || "").trim().toLowerCase();
    const toLow = String(trip.to || "").trim().toLowerCase();

    // 1. Existing tags from nearby trips & charges (+/- 24h) + same route/location
    let sameRouteWeekdayCount = 0;
    const routeTagCounts = new Map();

    for (const other of this._trips || []) {
      if (other === trip) continue;
      const oTs = Number(other.ts) || 0;
      if (trTs > 0 && oTs > 0) {
        const dtH = Math.abs(oTs - trTs) / 3600000;
        if (dtH <= 24) {
          for (const tg of this._getTripEffectiveTags(other)) {
            addCand(tg, 115 - Math.min(20, dtH), this._t("tag_same_period_trip"), false);
          }
        }
      }

      // Route / endpoint similarity (<= 350 m GPS or matching non-placeholder names)
      const oTrk = Array.isArray(other.track) ? other.track : [];
      const oStart = oTrk.length >= 1 ? oTrk[0] : null;
      const oEnd = oTrk.length >= 2 ? oTrk[oTrk.length - 1] : null;
      const gpsSameStart = trStartPt && oStart && this._haversineMeters(trStartPt, oStart) <= 350;
      const gpsSameEnd = trEndPt && oEnd && this._haversineMeters(trEndPt, oEnd) <= 350;
      const gpsReverse =
        trStartPt && trEndPt && oStart && oEnd &&
        this._haversineMeters(trStartPt, oEnd) <= 350 &&
        this._haversineMeters(trEndPt, oStart) <= 350;
      const nameSameRoute =
        fromLow && toLow &&
        !this._isPlaceholderPlaceName(trip.from) && !this._isPlaceholderPlaceName(trip.to) &&
        ((String(other.from || "").toLowerCase() === fromLow && String(other.to || "").toLowerCase() === toLow) ||
         (String(other.from || "").toLowerCase() === toLow && String(other.to || "").toLowerCase() === fromLow));

      if ((gpsSameStart && gpsSameEnd) || gpsReverse || nameSameRoute) {
        const oDt = other.date ? new Date(`${other.date}T12:00:00`) : null;
        const dow = oDt && !Number.isNaN(oDt.getTime()) ? oDt.getDay() : -1;
        if (dow >= 1 && dow <= 5) sameRouteWeekdayCount += 1;
        for (const tg of this._getTripEffectiveTags(other)) {
          const k = tg.toLowerCase();
          routeTagCounts.set(k, { tag: tg, cnt: (routeTagCounts.get(k)?.cnt || 0) + 1 });
        }
      } else if (gpsSameEnd && toLow && !["zuhause", "home"].includes(toLow)) {
        for (const tg of this._getTripEffectiveTags(other)) {
          addCand(tg, 86, this._t("tag_same_dest"), false);
        }
      }
    }

    for (const rec of routeTagCounts.values()) {
      addCand(rec.tag, 95 + Math.min(18, rec.cnt * 3), this._t("tag_same_route", { n: rec.cnt }), false);
    }

    // 2. Charges within +/- 24h + CPO of charging stops on this trip
    const stopCpos = new Set();
    for (const st of Array.isArray(trip.stops) ? trip.stops : []) {
      if (st?.type === "charge") {
        const cpo = this._extractCpoTagCandidate(st.location || "");
        if (cpo) stopCpos.add(cpo);
      }
    }
    if (trTs > 0) {
      for (const ch of this._charges || []) {
        const dtH = Math.abs((Number(ch.ts) || 0) - trTs) / 3600000;
        if (dtH <= 24) {
          for (const tg of this._getChargeEffectiveTags(ch)) {
            addCand(tg, 108 - Math.min(18, dtH), this._t("tag_same_period_chg"), false);
          }
          if (dtH <= 3) {
            const cpo = this._extractCpoTagCandidate(`${ch.cpo || ""} ${ch.location || ""}`);
            if (cpo) stopCpos.add(cpo);
          }
        }
      }
    }
    for (const cpo of stopCpos) {
      const cLow = cpo.toLowerCase();
      const cTok = cLow.split(/\s+/)[0] || "";
      const exCpo = allExisting.find((tg) => {
        const l = tg.toLowerCase();
        return l === cLow || l.includes(cLow) || (cTok.length >= 4 && l.includes(cTok));
      });
      if (exCpo) addCand(exCpo, 102, this._t("tag_stop_cpo", { cpo }), false);
      else addCand(cpo, 78, this._t("tag_new_cpo", { cpo }), true);
    }

    // 3. New smart trip tags: Long-distance destination + year, Commute, Weekend trip
    const isLong = Boolean(trip.mergedTrip || Number(trip.km) >= 65 || stopCpos.size > 0);
    if (isLong) {
      const city = this._cleanCityForTag(trip.to);
      const yr = String(trip.date || "").slice(2, 4);
      if (city && yr) {
        const cand = `${city} ${yr}`;
        const ex = allExisting.find((tg) => tg.toLowerCase().includes(city.toLowerCase()));
        if (ex) addCand(ex, 104, this._t("tag_dest_match", { tag: ex }), false);
        else addCand(cand, 90, this._t("tag_new_city", { city }), true);
      }
    }

    const trDt = trip.date ? new Date(`${trip.date}T12:00:00`) : null;
    const trDow = trDt && !Number.isNaN(trDt.getTime()) ? trDt.getDay() : -1;
    if (trDow >= 1 && trDow <= 5 && sameRouteWeekdayCount >= 2 && Number(trip.km) >= 4) {
      const commLbl = this._t("tag_commute");
      const exComm = allExisting.find((tg) => ["pendeln", "arbeit", "commute", "work", "büro"].includes(tg.toLowerCase()));
      if (exComm) addCand(exComm, 94, this._t("tag_recurring_weekday"), false);
      else addCand(commLbl, 84, this._t("tag_new_commute"), true);
    }
    if ((trDow === 0 || trDow === 6) && Number(trip.km) >= 50) {
      const wkLbl = this._t("tag_weekend");
      const exWk = allExisting.find((tg) => tg.toLowerCase() === wkLbl.toLowerCase());
      if (exWk) addCand(exWk, 80, this._t("tag_weekend_long"), false);
      else addCand(wkLbl, 72, this._t("tag_new_weekend"), true);
    }

    // 4. Remaining existing tags
    for (const tg of allExisting) {
      addCand(tg, 20, this._t("tag_existing_tip"), false);
    }

    return Array.from(scored.values())
      .sort((a, b) => b.score - a.score)
      .slice(0, 8);
  }

  _buildTagSplitBoxHtml(tripCostTotal, receiptTotal = null) {
    if (!(Number.isFinite(tripCostTotal) && tripCostTotal > 0.01)) return "";
    const n = Math.max(2, Math.min(9, Number(this._tagSplitCount) || 2));
    const perPersonTrip = tripCostTotal / n;
    const showReceiptDiff =
      Number.isFinite(receiptTotal) &&
      receiptTotal > 0.01 &&
      Math.abs(receiptTotal - tripCostTotal) >= 0.5;
    const perPersonReceipt = showReceiptDiff ? receiptTotal / n : 0;

    const pills = [2, 3, 4, 5]
      .map(
        (cnt) =>
          `<button type="button" class="split-pill ${n === cnt ? "active" : ""}" data-split-n="${cnt}">÷${cnt}</button>`
      )
      .join("");

    return `
      <div class="tag-split-box">
        <div class="tag-split-row">
          <span class="tag-split-lbl">${this._ico("mdi:account-group-outline", "tone-accent")}${escHtml(this._t("tag_split_title"))}</span>
          <div class="tag-split-pills">
            ${pills}
            <button type="button" class="split-pill" data-split-step="1" title="${escHtml(this._t("tag_split_add_person"))}">+</button>
          </div>
          <b class="tag-split-val">${this._fmtMoney(perPersonTrip, 2)} <span style="font-size:10px;font-weight:600;color:var(--ev-muted);">${escHtml(this._t("tag_split_per_person"))} (÷${n})</span></b>
        </div>
        ${
          showReceiptDiff
            ? `<div class="tag-split-note">${escHtml(this._t("tag_split_receipt_note", { trip: this._fmtMoney(tripCostTotal, 2), receipt: this._fmtMoney(receiptTotal, 2), per: this._fmtMoney(perPersonReceipt, 2), pp: this._t("tag_split_per_person") }))}</div>`
            : `<div class="tag-split-note">${escHtml(this._t("tag_split_trip_note", { trip: this._fmtMoney(tripCostTotal, 2) }))}</div>`
        }
      </div>
    `;
  }

  _bindTagSplitControls(container) {
    if (!container) return;
    container.querySelectorAll("[data-split-n]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        this._tagSplitCount = Math.max(2, Math.min(9, Number(btn.dataset.splitN) || 2));
        this._renderStatsSheet();
      });
    });
    container.querySelectorAll("[data-split-step]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const cur = Math.max(2, Number(this._tagSplitCount) || 2);
        this._tagSplitCount = cur >= 9 ? 2 : cur + 1;
        this._renderStatsSheet();
      });
    });
  }

  _saveTagColor(tagStr, hexColor) {
    const low = String(tagStr || "").trim().toLowerCase();
    if (!low) return;
    const cleanHex = typeof hexColor === "string" && /^#[0-9a-fA-F]{6}$/.test(hexColor.trim()) ? hexColor.trim().toLowerCase() : "";
    if (!this._tagColors || typeof this._tagColors !== "object") this._tagColors = {};
    if (cleanHex) this._tagColors[low] = cleanHex;
    else delete this._tagColors[low];
    this._saveLocalCache("ev_hero_tag_colors_v1", this._tagColors, 200);
    if (this._integrationEntry?.settings) {
      this._integrationEntry.settings.tag_colors = { ...this._tagColors };
    }
    if (this._hass && typeof this._hass.callWS === "function") {
      this._hass
        .callWS({
          type: "ev_cockpit/set_tag_color",
          entry_id: this._integrationEntry?.entry_id || this._config.entry_id || "",
          tag: low,
          color: cleanHex,
        })
        .catch((err) => console.warn("[ev-hero-card] set_tag_color failed:", err));
    }
    this._renderOpenSheets();
  }

  _openTagColorWheel(tagStr) {
    const clean = String(tagStr || "").trim();
    if (!clean) return;
    this._colorWheelTag = clean;
    const existing = this._getTagColor(clean) || (this._config.accent_color || "#34e887");
    const rgb = this._hexToRgb(existing);
    this._cwHsv = this._rgbToHsv(rgb.r, rgb.g, rgb.b);
    const root = this.shadowRoot;
    const dlg = root.getElementById("sheet-tag-color");
    if (!dlg) return;
    root.getElementById("cw-tag-name").textContent = `#${clean}`;
    const vSlider = root.getElementById("cw-val-slider");
    if (vSlider) vSlider.value = String(Math.round(this._cwHsv.v * 100));
    this._showSheetModal(dlg);
    this._drawTagColorWheel();
    this._updateTagColorWheelPreview();
  }

  _drawTagColorWheel() {
    const root = this.shadowRoot;
    const canvas = root?.getElementById("cw-canvas");
    if (!canvas) return;
    const size = canvas.width;
    const r = size / 2;
    const ctx = canvas.getContext("2d");
    const img = ctx.createImageData(size, size);
    const data = img.data;
    const val = Math.max(0.1, Math.min(1, this._cwHsv.v));

    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        const dx = x - r;
        const dy = y - r;
        const dist = Math.sqrt(dx * dx + dy * dy);
        const idx = (y * size + x) * 4;
        if (dist <= r - 1) {
          const sat = Math.min(1, dist / (r - 1));
          let angle = (Math.atan2(dy, dx) * 180) / Math.PI;
          if (angle < 0) angle += 360;
          const rgb = this._hsvToRgb(angle, sat, val);
          data[idx] = Math.round(rgb.r);
          data[idx + 1] = Math.round(rgb.g);
          data[idx + 2] = Math.round(rgb.b);
          data[idx + 3] = dist > r - 2.5 ? Math.round(((r - 1 - dist) / 1.5) * 255) : 255;
        } else {
          data[idx + 3] = 0;
        }
      }
    }
    ctx.putImageData(img, 0, 0);

    const rad = (this._cwHsv.h * Math.PI) / 180;
    const px = r + Math.cos(rad) * this._cwHsv.s * (r - 4);
    const py = r + Math.sin(rad) * this._cwHsv.s * (r - 4);
    const selRgb = this._hsvToRgb(this._cwHsv.h, this._cwHsv.s, this._cwHsv.v);
    const selHex = this._rgbToHex(selRgb.r, selRgb.g, selRgb.b);

    ctx.beginPath();
    ctx.arc(px, py, 9, 0, Math.PI * 2);
    ctx.fillStyle = selHex;
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = "#ffffff";
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(px, py, 10.5, 0, Math.PI * 2);
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = "rgba(0,0,0,0.45)";
    ctx.stroke();
  }

  _updateTagColorWheelPreview() {
    const root = this.shadowRoot;
    if (!root) return;
    const rgb = this._hsvToRgb(this._cwHsv.h, this._cwHsv.s, this._cwHsv.v);
    const hex = this._rgbToHex(rgb.r, rgb.g, rgb.b);
    const fg = this._contrastTextForHex(hex);
    const hexInp = root.getElementById("cw-hex-input");
    if (hexInp && document.activeElement !== hexInp) hexInp.value = hex.toUpperCase();
    const preview = root.getElementById("cw-preview-chip");
    if (preview) {
      preview.textContent = `#${this._colorWheelTag || "Tag"}`;
      preview.style.background = hex;
      preview.style.color = fg;
      preview.style.borderColor = hex;
    }
    const previewSoft = root.getElementById("cw-preview-soft");
    if (previewSoft) {
      previewSoft.innerHTML = `<span class="tag-color-dot static" style="background:${hex};"></span>#${this._escXml(this._colorWheelTag || "Tag")}`;
      previewSoft.style.background = `color-mix(in srgb, ${hex} 20%, var(--ev-bg))`;
      previewSoft.style.borderColor = `color-mix(in srgb, ${hex} 52%, transparent)`;
    }
  }

  _cancelAbo(id) {
    const list = this._ensureAbosLoaded();
    const item = list.find((a) => a.id === id);
    if (!item || item.billingType === "once") return;
    const todayIso = toIsoDate(new Date());
    const info = this._getAboBillingInfo(item, todayIso);
    // Kündigung beendet das Abo zum Ablauf des aktuell bezahlten 1-Monats-Zeitraums
    item.endDate = info.periodEnd || todayIso;
    this._aboDeleteConfirmId = "";
    this._persistAbos();
    this._updateValues();
    this._renderOpenSheets();
  }

  _reactivateAbo(id) {
    const list = this._ensureAbosLoaded();
    const item = list.find((a) => a.id === id);
    if (!item || item.billingType === "once") return;
    item.endDate = null;
    this._aboDeleteConfirmId = "";
    this._persistAbos();
    this._updateValues();
    this._renderOpenSheets();
  }

  _removeAbo(id) {
    const list = this._ensureAbosLoaded();
    this._abos = list.filter((a) => a.id !== id);
    this._aboDeleteConfirmId = "";
    this._persistAbos();
    this._updateValues();
    this._renderOpenSheets();
  }

  _updateAboFormPreview() {
    const root = this.shadowRoot;
    if (!root) return;
    const startInp = root.getElementById("st-abo-start-input");
    const endInp = root.getElementById("st-abo-end-input");
    const priceInp = root.getElementById("st-abo-price-input");
    const onceEndVal = root.getElementById("st-abo-once-end-val");
    const previewEl = root.getElementById("st-abo-preview");
    if (!startInp || !previewEl) return;

    const todayIso = toIsoDate(new Date());
    const startDate = startInp.value || todayIso;
    const isOnce = this._aboFormType === "once";
    const amt = parseFloat(String(priceInp?.value || "").replace(",", "."));
    const hasAmt = Number.isFinite(amt) && amt > 0;
    const oneMonthEnd = this._addDaysIso(this._addMonthsIso(startDate, 1), -1);

    if (onceEndVal) onceEndVal.textContent = formatDeDate(oneMonthEnd);

    if (isOnce) {
      const amtPart = hasAmt ? ` · ${this._fmtMoney(amt, 2)}` : "";
      previewEl.textContent = this._t("sub_prev_once", { s: formatDeDate(startDate), e: formatDeDate(oneMonthEnd), amt: amtPart });
      previewEl.classList.remove("hidden");
      return;
    }

    const endDate = endInp?.value || "";
    if (endDate && endDate < startDate) {
      previewEl.textContent = this._t("sub_prev_err");
      previewEl.classList.remove("hidden");
      return;
    }

    const simAbo = this._normalizeAbo({
      billingType: "recurring",
      startDate,
      endDate: endDate || null,
      amount: hasAmt ? amt : 0,
    });
    const evalRef = endDate && endDate > todayIso ? endDate : todayIso;
    const info = this._getAboBillingInfo(simAbo, evalRef);
    const monLbl = `${info.cycles} ${info.cycles === 1 ? this._t("month_one") : this._t("month_many")}`;

    if (startDate > todayIso && !endDate) {
      previewEl.textContent = this._t("sub_prev_future", { s: formatDeDate(startDate), e: formatDeDate(oneMonthEnd) });
    } else if (endDate) {
      const amtPart = hasAmt ? ` × ${this._fmtMoney(amt, 2)} = ${this._fmtMoney(info.cycles * amt, 2)}` : "";
      previewEl.textContent = this._t("sub_prev_ended", { s: formatDeDate(info.periodStart), e: formatDeDate(info.periodEnd), m: monLbl, amt: amtPart });
    } else {
      const amtPart = hasAmt ? this._t("sub_prev_so_far", { v: this._fmtMoney(info.cycles * amt, 2) }) : "";
      previewEl.textContent = this._t("sub_prev_running", { s: formatDeDate(startDate), m: monLbl, e: formatDeDate(info.periodEnd), amt: amtPart });
    }
    previewEl.classList.remove("hidden");
  }
};
