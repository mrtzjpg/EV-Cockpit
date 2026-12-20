import { fmtNum, toIsoDate } from "../helpers/format.js";

export const CommunityFriendsMixin = (Base) => class extends Base {

  _computeClientFallbackCatalogProfile() {
    const eff = this._integrationEntry?.efficiency || {};
    const s = this._integrationEntry?.settings || {};
    const dcCharges = (this._charges || []).filter((c) => String(c.type || "").toUpperCase() === "DC" && Array.isArray(c.curve) && c.curve.length >= 3);
    const buckets = {};
    for (const chg of dcCharges) {
      for (const pt of chg.curve) {
        const soc = Number(pt.soc);
        const kw = Number(pt.kw);
        if (!Number.isFinite(soc) || !Number.isFinite(kw) || kw < 3) continue;
        const b = Math.round(soc / 5) * 5;
        if (b >= 10 && b <= 95) (buckets[b] ||= []).push(kw);
      }
    }
    const curve5 = Object.keys(buckets)
      .map(Number)
      .sort((a, b) => a - b)
      .map((b) => [b, Math.round((buckets[b].reduce((x, y) => x + y, 0) / buckets[b].length) * 10) / 10]);
    const peakKw = dcCharges.length ? Math.max(...dcCharges.map((c) => Number(c.peakKw) || 0)) : Math.round((Number(eff.dc_avg_10_80_kw) || 115) * 1.25);
    const inWin = curve5.filter(([s]) => s >= 10 && s <= 80).map(([, kw]) => kw);
    const avg1080 = inWin.length ? Math.round((inWin.reduce((x, y) => x + y, 0) / inWin.length) * 10) / 10 : Number(eff.dc_avg_10_80_kw || s.dc_base_avg_kw || 110);
    const u = Number(s.ref_urban_kwh_100 || eff.ref_urban || 14.5);
    const r = Number(s.ref_rural_kwh_100 || eff.ref_rural || 16.5);
    const m = Number(s.ref_motorway_kwh_100 || eff.ref_motorway_130 || 22.9);
    const label = String(eff.profile_label || this._integrationEntry?.title || "EV Profile");
    const pid = String(eff.profile_id || s.vehicle_profile_id || "custom_ev");
    return {
      schema_version: 1,
      ev_cockpit_version: this._integrationEntry?.version || "0.12.2",
      anonymized: true,
      profile_id: pid,
      vehicle_label: label,
      usable_kwh: Number(s.battery_capacity_kwh || 77),
      weight_kg: Math.round(Number(s.vehicle_weight_kg || 2100)),
      has_heat_pump: Boolean(s.vehicle_has_heat_pump ?? true),
      ref_20c_kwh_100: {
        urban: u,
        rural: r,
        motorway_130: m,
        sources: { urban: "configured", rural: "configured", motorway_130: "configured" },
        sample_trips: this._trips.length,
        sample_km: Math.round(this._trips.reduce((acc, t) => acc + (Number(t.km) || 0), 0)),
      },
      dc_charging: {
        source: curve5.length >= 3 ? "measured" : "profile_fallback",
        dc_peak_kw: Math.round(peakKw * 10) / 10,
        dc_avg_10_80_kw: avg1080,
        sample_dc_sessions: dcCharges.length,
        curve_5pct: curve5,
      },
    };
  }

  async _openCatalogExportPopup() {
    const dlg = this.shadowRoot?.getElementById("popup-catalog-export");
    if (!dlg) return;
    this._catalogExportData = null;
    if (this._hass && typeof this._hass.callWS === "function") {
      try {
        const eid = this._integrationEntry?.entry_id || this._config?.entry_id || "";
        const res = await this._hass.callWS({ type: "ev_cockpit/export_catalog_profile", entry_id: eid });
        if (res && typeof res === "object" && res.ref_20c_kwh_100) {
          this._catalogExportData = res;
        }
      } catch {}
    }
    if (!this._catalogExportData) {
      this._catalogExportData = this._computeClientFallbackCatalogProfile();
    }
    this._renderCatalogExportPopup(true);
    this._showSheetModal(dlg);
  }

  _buildCatalogDcCurveSvg(curve5) {
    if (!Array.isArray(curve5) || curve5.length < 2) {
      return `<div class="sheet-sub" style="text-align:center;padding:8px 0;">${this._escXml(this._t("no_dc_curve_stored"))}</div>`;
    }
    const w = 380;
    const h = 92;
    const padL = 30;
    const padR = 14;
    const padT = 14;
    const padB = 22;
    const maxKw = Math.max(40, ...curve5.map(([, kw]) => Number(kw) || 0)) * 1.1;
    const pts = curve5
      .map(([soc, kw]) => {
        const x = padL + ((Math.max(5, Math.min(95, Number(soc))) - 5) / 90) * (w - padL - padR);
        const y = padT + (1 - Math.max(0, Number(kw)) / maxKw) * (h - padT - padB);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
    return `<svg viewBox="0 0 ${w} ${h}" style="width:100%;height:92px;display:block;">
      <polyline points="${pts}" fill="none" stroke="var(--ev-accent)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
      <text x="${padL}" y="${h - 4}" font-size="10" fill="var(--ev-muted)">10% SoC</text>
      <text x="${w - padR}" y="${h - 4}" text-anchor="end" font-size="10" fill="var(--ev-muted)">95% SoC · Peak ${fmtNum(maxKw / 1.1, 0)} kW</text>
    </svg>`;
  }

  _renderCatalogExportPopup(syncInput = false) {
    const root = this.shadowRoot;
    const data = this._catalogExportData;
    if (!root || !data) return;
    const inp = root.getElementById("cat-exp-model-inp");
    if (inp && syncInput) inp.value = data.vehicle_label || "";

    const ref = data.ref_20c_kwh_100 || {};
    const dc = data.dc_charging || {};
    const pillsEl = root.getElementById("cat-exp-pills");
    if (pillsEl) {
      pillsEl.innerHTML = `
        <span class="cat-exp-pill is-privacy"><ha-icon icon="mdi:shield-check-outline" style="--mdc-icon-size:13px;"></ha-icon>${this._escXml(this._t("cat_exp_privacy_note"))}</span>
        <span class="cat-exp-pill">20 °C: ${fmtNum(Number(ref.urban || 0), 1)} / ${fmtNum(Number(ref.rural || 0), 1)} / ${fmtNum(Number(ref.motorway_130 || 0), 1)} kWh/100</span>
        <span class="cat-exp-pill">DC: ${fmtNum(Number(dc.dc_avg_10_80_kw || 0), 0)} ${this._avgMark()} · ${fmtNum(Number(dc.dc_peak_kw || 0), 0)} kW Peak</span>
        <span class="cat-exp-pill">${Number(ref.sample_trips || 0)} Trips · ${Number(dc.sample_dc_sessions || 0)} DC</span>
      `;
    }
    const curveBox = root.getElementById("cat-exp-curve-box");
    if (curveBox) curveBox.innerHTML = this._buildCatalogDcCurveSvg(dc.curve_5pct);

    const jsonStr = JSON.stringify(data, null, 2);
    const pre = root.getElementById("cat-exp-json-pre");
    if (pre) pre.textContent = jsonStr;

    const ghLink = root.getElementById("cat-exp-gh-link");
    if (ghLink) {
      const title = `[Vehicle Profile] ${data.vehicle_label || data.profile_id}`;
      const body = `### Crowd-Sourced EV Profile Submission\n\n- **Model:** ${data.vehicle_label}\n- **Battery (net):** ${data.usable_kwh} kWh\n- **20 °C Real Consumption (Urban / Rural / 130 km/h):** ${ref.urban} / ${ref.rural} / ${ref.motorway_130} kWh/100km\n- **DC 10–80% Avg / Peak:** ${dc.dc_avg_10_80_kw} kW / ${dc.dc_peak_kw} kW\n\n\`\`\`json\n${jsonStr}\n\`\`\``;
      ghLink.href = `https://github.com/mrtzjpg/EV-Cockpit/issues/new?labels=vehicle-profile&title=${encodeURIComponent(title)}&body=${encodeURIComponent(body.slice(0, 3500))}`;
    }
  }

  _getEffectiveFriendsSync() {
    if (this._friendsSync && typeof this._friendsSync === "object") return this._friendsSync;
    const eff = this._integrationEntry?.efficiency || {};
    const ym = toIsoDate(new Date()).slice(0, 7);
    const curM = eff.by_month?.[ym] || eff.period_30d || {};
    return {
      enabled: false,
      sender_id: "local_self",
      webhook_id: "",
      webhook_path: "/api/webhook/...",
      mqtt_enabled: false,
      mqtt_topic: "ev_cockpit/friends",
      self_packet: {
        sender_id: "local_self",
        nickname: this._t("friends_you"),
        vehicle: eff.profile_label || this._integrationEntry?.title || "EV",
        month: ym,
        month_score: curM.score ?? eff.score_30d ?? null,
        avg_cons_kwh_100: curM.actual_cons ?? null,
        km_per_day: curM.km_per_day ?? null,
        km_per_day_delta_pct: curM.comparison?.km_per_day_delta_pct ?? null,
      },
      friends: [],
    };
  }

  _renderFriendsLeaderboardHtml(fs, compact = false) {
    const selfPkt = fs.self_packet ? { ...fs.self_packet, _isSelf: true } : null;
    const rows = [...(Array.isArray(fs.friends) ? fs.friends : []), ...(selfPkt ? [selfPkt] : [])].sort((a, b) => {
      const sa = Number(a.month_score ?? a.score_30d ?? -1);
      const sb = Number(b.month_score ?? b.score_30d ?? -1);
      return sb - sa;
    });
    if (rows.length <= 1 && !compact && (!fs.friends || !fs.friends.length)) {
      return `<div class="sheet-sub" style="padding:6px 2px;">${this._escXml(this._t("friends_empty"))}</div>`;
    }
    const cUnit = this._consumptionUnitLabel();
    const dUnit = this._distUnit();
    const dayW = this._lang() === "de" ? "Tag" : "d";
    const visible = compact ? rows.slice(0, 4) : rows;
    return visible
      .map((r, idx) => {
        const sc = Number.isFinite(Number(r.month_score ?? r.score_30d)) ? Math.round(Number(r.month_score ?? r.score_30d)) : null;
        const scCol = sc !== null ? this._scoreColorHex(sc) : "var(--ev-muted)";
        const consTxt = Number.isFinite(Number(r.avg_cons_kwh_100)) ? `${this._fmtConsumptionVal(Number(r.avg_cons_kwh_100))} ${cUnit}` : "–";
        const kpdVal = Number.isFinite(Number(r.km_per_day)) ? `${fmtNum(this._convDist(Number(r.km_per_day)), 0)} ${dUnit}/${dayW}` : "";
        const deltaNum = Number(r.km_per_day_delta_pct);
        const deltaTxt = Number.isFinite(deltaNum) && deltaNum !== 0 ? ` (${deltaNum > 0 ? "+" : ""}${Math.round(deltaNum)}%)` : "";
        const subLine = [r.vehicle || "EV", kpdVal ? `${kpdVal}${deltaTxt}` : ""].filter(Boolean).join(" · ");
        const delBtn = !compact && !r._isSelf
          ? `<button type="button" class="abo-del-btn" data-friend-del="${this._escXml(r.sender_id)}" title="Remove"><ha-icon icon="mdi:trash-can-outline"></ha-icon></button>`
          : "";
        const youBadge = r._isSelf ? `<span class="fr-src-badge" style="color:var(--ev-accent-fg);">${this._escXml(this._t("friends_you"))}</span>` : "";
        const srcBadge = !compact && !r._isSelf && r.source ? `<span class="fr-src-badge">${this._escXml(r.source)}</span>` : "";
        return `
          <div class="fr-row ${r._isSelf ? "is-self" : ""}">
            <span class="fr-rank">${idx + 1}</span>
            <div class="fr-main">
              <div class="fr-name-line"><span>${this._escXml(r.nickname || "Friend")}</span>${youBadge}${srcBadge}</div>
              <div class="fr-sub-line">${this._escXml(subLine)}</div>
            </div>
            <div class="fr-metrics">
              <span class="fr-score-pill" style="color:${scCol};">${sc !== null ? `${sc}/100` : "–"}</span>
              <span class="fr-sub-line">${this._escXml(consTxt)}</span>
            </div>
            ${delBtn}
          </div>
        `;
      })
      .join("");
  }

  _renderFriendsSummaryCard() {
    const root = this.shadowRoot;
    const card = root?.getElementById("st-friends-card");
    const list = root?.getElementById("st-friends-summary-list");
    if (!card || !list) return;
    const fs = this._getEffectiveFriendsSync();
    const hasFriends = Array.isArray(fs.friends) && fs.friends.length > 0;
    const showCard = Boolean(fs.enabled || hasFriends);
    card.classList.toggle("hidden", !showCard);
    if (showCard) list.innerHTML = this._renderFriendsLeaderboardHtml(fs, true);
  }

  _openFriendsPopup() {
    const dlg = this.shadowRoot?.getElementById("popup-friends");
    if (!dlg) return;
    this._renderFriendsPopup();
    this._showSheetModal(dlg);
  }

  _renderFriendsPopup() {
    const root = this.shadowRoot;
    if (!root) return;
    const fs = this._getEffectiveFriendsSync();
    const list = root.getElementById("fr-popup-list");
    if (list) {
      list.innerHTML = this._renderFriendsLeaderboardHtml(fs, false);
      list.querySelectorAll("[data-friend-del]").forEach((btn) => {
        btn.addEventListener("click", () => this._deleteFriendById(btn.dataset.friendDel));
      });
    }
    const whEl = root.getElementById("fr-webhook-path");
    if (whEl) whEl.textContent = fs.webhook_path || "/api/webhook/<configure_in_options>";
    const mqttPill = root.getElementById("fr-mqtt-pill");
    if (mqttPill) {
      mqttPill.textContent = fs.mqtt_enabled ? `MQTT: ${fs.mqtt_topic || "ev_cockpit/friends"}` : "Webhook";
    }
  }

  async _syncFriendsNow() {
    const root = this.shadowRoot;
    const lbl = root?.getElementById("fr-sync-now-lbl");
    if (this._hass && typeof this._hass.callWS === "function") {
      try {
        const eid = this._integrationEntry?.entry_id || this._config?.entry_id || "";
        const res = await this._hass.callWS({ type: "ev_cockpit/sync_friends", entry_id: eid });
        if (res?.friends_sync) {
          this._friendsSync = res.friends_sync;
          if (this._integrationEntry) this._integrationEntry.friends_sync = res.friends_sync;
        }
      } catch (err) {
        console.warn("[ev-hero-card] sync_friends failed:", err);
      }
    }
    this._renderFriendsSummaryCard();
    this._renderFriendsPopup();
    if (lbl) {
      lbl.textContent = this._t("friends_synced");
      setTimeout(() => { lbl.textContent = this._t("friends_sync_now"); }, 1400);
    }
  }

  async _copyOwnFriendPacket() {
    const fs = this._getEffectiveFriendsSync();
    const txt = JSON.stringify(fs.self_packet || {}, null, 2);
    try { await navigator.clipboard?.writeText(txt); } catch {}
    const lbl = this.shadowRoot?.getElementById("fr-copy-self-lbl");
    if (lbl) {
      lbl.textContent = this._t("cat_exp_copied");
      setTimeout(() => { lbl.textContent = this._t("friends_copy_mine"); }, 1400);
    }
  }

  async _importFriendJson() {
    const ta = this.shadowRoot?.getElementById("fr-import-textarea");
    const raw = String(ta?.value || "").trim();
    if (!raw) return;
    let parsed;
    try { parsed = JSON.parse(raw); } catch { return; }
    if (!parsed || typeof parsed !== "object") return;
    if (this._hass && typeof this._hass.callWS === "function") {
      try {
        const eid = this._integrationEntry?.entry_id || this._config?.entry_id || "";
        const res = await this._hass.callWS({ type: "ev_cockpit/import_friend_packet", entry_id: eid, packet: parsed });
        if (res?.friends_sync) {
          this._friendsSync = res.friends_sync;
          if (this._integrationEntry) this._integrationEntry.friends_sync = res.friends_sync;
        }
      } catch (err) {
        console.warn("[ev-hero-card] import_friend_packet failed:", err);
      }
    } else {
      const fs = this._getEffectiveFriendsSync();
      fs.friends = [...(fs.friends || []).filter((f) => f.sender_id !== parsed.sender_id), { ...parsed, source: "manual" }];
      this._friendsSync = fs;
    }
    if (ta) ta.value = "";
    this._renderFriendsSummaryCard();
    this._renderFriendsPopup();
  }

  async _deleteFriendById(senderId) {
    if (!senderId) return;
    if (this._hass && typeof this._hass.callWS === "function") {
      try {
        const eid = this._integrationEntry?.entry_id || this._config?.entry_id || "";
        const res = await this._hass.callWS({ type: "ev_cockpit/delete_friend", entry_id: eid, sender_id: senderId });
        if (res?.friends_sync) {
          this._friendsSync = res.friends_sync;
          if (this._integrationEntry) this._integrationEntry.friends_sync = res.friends_sync;
        }
      } catch (err) {
        console.warn("[ev-hero-card] delete_friend failed:", err);
      }
    } else if (this._friendsSync) {
      this._friendsSync.friends = (this._friendsSync.friends || []).filter((f) => f.sender_id !== senderId);
    }
    this._renderFriendsSummaryCard();
    this._renderFriendsPopup();
  }
};
