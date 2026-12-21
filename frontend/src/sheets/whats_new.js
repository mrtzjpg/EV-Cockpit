import { escHtml } from "../helpers/format.js";
import { WHATS_NEW_RELEASES } from "../i18n/whats_new.js";

const WN_STORAGE_KEY = "ev_cockpit_seen_version_v1";
const WN_LANGS = ["de", "en", "fr", "es", "pt"];

function cmpSemver(a, b) {
  const parse = (s) =>
    String(s || "")
      .trim()
      .replace(/^v/i, "")
      .split(".")
      .map((n) => parseInt(n, 10) || 0);
  const pa = parse(a);
  const pb = parse(b);
  for (let i = 0; i < 3; i++) {
    const d = (pa[i] || 0) - (pb[i] || 0);
    if (d !== 0) return d > 0 ? 1 : -1;
  }
  return 0;
}

export const WhatsNewMixin = (Base) => class extends Base {
  _currentCockpitVersion() {
    const raw = String(this._integrationEntry?.version || this._integrationEntry?.sw_version || "").trim();
    return raw.replace(/^v/i, "");
  }

  _resolveWhatsNewEntry(curVer) {
    const target = String(curVer || "").replace(/^v/i, "");
    return WHATS_NEW_RELEASES.find((r) => r.version === target) || WHATS_NEW_RELEASES[0];
  }

  _bindWhatsNewEvents(root) {
    root.getElementById("whats-new-open")?.addEventListener("click", () => this._openWhatsNewPopup());
    root.getElementById("whats-new-dismiss")?.addEventListener("click", (e) => {
      e.stopPropagation();
      this._markWhatsNewSeen();
    });
    root.getElementById("ev-card-ver-badge")?.addEventListener("click", (e) => {
      e.stopPropagation();
      this._openWhatsNewPopup();
    });
    root.getElementById("wn-ok-btn")?.addEventListener("click", () => {
      root.getElementById("popup-whats-new")?.close();
    });
    root.getElementById("set-whats-new-btn")?.addEventListener("click", () => {
      root.getElementById("sheet-settings")?.close();
      this._openWhatsNewPopup();
    });
  }

  _markWhatsNewSeen() {
    const curVer = this._currentCockpitVersion();
    if (curVer) {
      try { localStorage.setItem(WN_STORAGE_KEY, curVer); } catch {}
    }
    this.shadowRoot?.getElementById("whats-new-banner")?.classList.add("hidden");
  }

  _syncWhatsNewBanner() {
    const bannerEl = this.shadowRoot?.getElementById("whats-new-banner");
    const txtEl = this.shadowRoot?.getElementById("whats-new-text");
    if (!bannerEl || !txtEl) return;
    const curVer = this._currentCockpitVersion();
    if (!curVer || !this._integrationLoadedAt) {
      bannerEl.classList.add("hidden");
      return;
    }
    let seenVer = "";
    try { seenVer = localStorage.getItem(WN_STORAGE_KEY) || ""; } catch {}
    if (!seenVer) {
      const hasHistory =
        Boolean(this._integrationTrips?.length) ||
        Boolean(this._integrationCharges?.length) ||
        Boolean(this._trips?.length) ||
        Boolean(this._charges?.length) ||
        Boolean(this._integrationEntry?.trips?.length) ||
        Boolean(this._integrationEntry?.charges?.length);
      if (!hasHistory) {
        try { localStorage.setItem(WN_STORAGE_KEY, curVer); } catch {}
        bannerEl.classList.add("hidden");
        return;
      }
    } else if (cmpSemver(curVer, seenVer) <= 0) {
      bannerEl.classList.add("hidden");
      return;
    }
    txtEl.textContent = this._t("wn_banner", { v: curVer });
    bannerEl.classList.remove("hidden");
  }

  _openWhatsNewPopup() {
    const dlg = this.shadowRoot?.getElementById("popup-whats-new");
    if (!dlg) return;
    const curVer = this._currentCockpitVersion();
    this._markWhatsNewSeen();

    const rel = this._resolveWhatsNewEntry(curVer);
    const dispVer = curVer || rel?.version || "0.15.1";
    const langCode = this._lang ? this._lang() : "de";
    const rawIdx = WN_LANGS.indexOf(langCode);
    const langIdx = rawIdx >= 0 ? rawIdx : 1;
    const isAdmin = Boolean(this._hass?.user?.is_admin);

    const titleEl = this.shadowRoot.getElementById("wn-title");
    const subEl = this.shadowRoot.getElementById("wn-sub");
    const ghLink = this.shadowRoot.getElementById("wn-github-link");
    const listEl = this.shadowRoot.getElementById("wn-list");
    const actsEl = this.shadowRoot.getElementById("wn-actions");

    if (titleEl) titleEl.textContent = this._t("wn_title");
    if (subEl) subEl.textContent = this._t("wn_sub", { v: dispVer });
    if (ghLink) ghLink.href = `https://github.com/mrtzjpg/EV-Cockpit/releases/tag/v${encodeURIComponent(dispVer)}`;

    const items = rel?.items || [];
    if (listEl) {
      listEl.innerHTML = items.map((it) => {
        const tTxt = it.title?.[langIdx] || it.title?.[1] || it.title?.[0] || "";
        const dTxt = it.desc?.[langIdx] || it.desc?.[1] || it.desc?.[0] || "";
        return `<div class="wn-item">
          <span class="wn-ico"><ha-icon icon="${escHtml(it.icon || "mdi:creation")}"></ha-icon></span>
          <div class="wn-item-body">
            <div class="wn-item-title">${escHtml(tTxt)}</div>
            <div class="wn-item-desc">${escHtml(dTxt)}</div>
          </div>
        </div>`;
      }).join("");
    }

    if (actsEl) {
      const seenActs = new Set();
      const btns = [];
      for (const it of items) {
        if (!it.action || seenActs.has(it.action)) continue;
        if (it.adminOnly && !isAdmin) continue;
        seenActs.add(it.action);
        if (it.action === "wrapped" && typeof this._openWrappedSheet === "function") {
          btns.push(`<button type="button" class="wn-act-btn clickable" data-wn-act="wrapped"><ha-icon icon="mdi:creation"></ha-icon><span>${escHtml(this._t("wn_act_wrapped"))}</span></button>`);
        } else if (it.action === "settings" && typeof this._openSettingsSheet === "function") {
          btns.push(`<button type="button" class="wn-act-btn clickable" data-wn-act="settings"><ha-icon icon="mdi:cog-outline"></ha-icon><span>${escHtml(this._t("wn_act_settings"))}</span></button>`);
        }
      }
      actsEl.innerHTML = btns.join("");
      actsEl.classList.toggle("hidden", btns.length === 0);
      actsEl.querySelectorAll("[data-wn-act]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const act = btn.dataset.wnAct;
          dlg.close();
          if (act === "wrapped") this._openWrappedSheet("year", "");
          else if (act === "settings") this._openSettingsSheet();
        });
      });
    }

    this._showSheetModal(dlg);
  }
};
