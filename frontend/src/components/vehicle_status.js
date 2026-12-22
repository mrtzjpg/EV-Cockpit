import { escHtml } from "../helpers/format.js";

const VS_LANG_IDX = { de: 0, en: 1, fr: 2, es: 3, pt: 4 };
const VS_TXT = {
  title: ["Fahrzeugstatus & Warnungen", "Vehicle Status & Warnings", "État & Alertes du véhicule", "Estado y Alertas", "Estado e Alertas"],
  ok_all: ["Alles geschlossen & OK", "All closed & OK", "Tout fermé & OK", "Todo cerrado y OK", "Tudo fechado e OK"],
  rain_warn: ["Fenster / Schiebedach offen bei Regen!", "Window / sunroof open in rain!", "Vitre / toit ouvrant ouvert sous la pluie !", "¡Ventanilla / techo abierto con lluvia!", "Janela / teto aberto com chuva!"],
  openings: ["Türen, Fenster & Hauben", "Doors, Windows & Hatches", "Portes, vitres & coffres", "Puertas, ventanas y tapas", "Portas, janelas e tampas"],
  warnings: ["Warnungen & Diagnose", "Warnings & Diagnostics", "Alertes & diagnostic", "Alertas y diagnóstico", "Alertas e diagnóstico"],
  open: ["Offen", "Open", "Ouvert", "Abierto", "Aberto"],
  closed: ["Geschlossen", "Closed", "Fermé", "Cerrado", "Fechado"],
  ok: ["OK", "OK", "OK", "OK", "OK"],
  unknown: ["Unbekannt", "Unknown", "Inconnu", "Desconocido", "Desconhecido"],
  cl_pending: ["Sende {v} % in {s} s…", "Sending {v}% in {s}s…", "Envoi de {v} % dans {s} s…", "Enviando {v}% en {s} s…", "A enviar {v}% em {s} s…"],
  cl_sending: ["Sende {v} % ans Fahrzeug…", "Sending {v}% to vehicle…", "Envoi de {v} % au véhicule…", "Enviando {v}% al vehículo…", "A enviar {v}% ao veículo…"],
  cl_retrying: ["Wiederhole {v} % ({a}/{m})…", "Retrying {v}% ({a}/{m})…", "Nouvelle tentative {v} % ({a}/{m})…", "Reintentando {v} % ({a}/{m})…", "A tentar novamente {v} % ({a}/{m})…"],
  cl_confirmed: ["Bestätigt: {v} %", "Confirmed: {v}%", "Confirmé : {v} %", "Confirmado: {v}%", "Confirmado: {v}%"],
  cl_timeout: ["Nicht übernommen ({v} %)", "Not applied ({v}%)", "Non appliqué ({v} %)", "No aplicado ({v}%)", "Não aplicado ({v}%)"],
  cl_now: ["Jetzt", "Now", "Envoyer", "Ahora", "Agora"],
  cl_retry: ["Erneut", "Retry", "Réessayer", "Reintentar", "Repetir"],
  lock_btn: ["Fahrzeug verriegeln", "Lock vehicle", "Verrouiller le véhicule", "Bloquear vehículo", "Trancar veículo"],
  unlock_slide: ["Zum Entriegeln schieben", "Slide to unlock", "Glisser pour déverrouiller", "Desliza para desbloquear", "Deslize para destrancar"],
  locking: ["Verriegelt…", "Locking…", "Verrouillage…", "Bloqueando…", "A trancar…"],
  unlocking: ["Entriegelt…", "Unlocking…", "Déverrouillage…", "Desbloqueando…", "A destrancar…"],
  locked_lbl: ["Verriegelt", "Locked", "Verrouillé", "Bloqueado", "Trancado"],
  unlocked_lbl: ["Entriegelt", "Unlocked", "Déverrouillé", "Desbloqueado", "Destrancado"],
};

function vsT(card, key, vars = null) {
  const idx = VS_LANG_IDX[card._lang ? card._lang() : "de"] ?? 1;
  let out = VS_TXT[key]?.[idx] ?? VS_TXT[key]?.[1] ?? key;
  if (vars) {
    for (const [k, v] of Object.entries(vars)) out = out.replaceAll(`{${k}}`, String(v ?? ""));
  }
  return out;
}

const CAR_SHAPES = {
  suv: {
    doors: 4,
    body: "M19 10 C24 5, 40 5, 45 10 C51 16, 53 26, 53 56 C53 86, 52 98, 46 105 C42 109, 22 109, 18 105 C12 98, 11 86, 11 56 C11 26, 13 16, 19 10 Z",
    mirrorL: "M11 33 L4 36.5 L5.5 40 L11.5 38 Z",
    mirrorR: "M53 33 L60 36.5 L58.5 40 L52.5 38 Z",
    lightL: "M17 12 C19.5 9.2, 23 8.2, 25 9 L23.5 14 L15.5 17 Z",
    lightR: "M47 12 C44.5 9.2, 41 8.2, 39 9 L40.5 14 L48.5 17 Z",
    windshield: "M16 33 C22 28, 42 28, 48 33 L45 46 C38 43.5, 26 43.5, 19 46 Z",
    rearGlass: "M19 92 C26 94.5, 38 94.5, 45 92 L47 100 C40 104, 24 104, 17 100 Z",
    winFL: "M14.5 38 L18.2 44.5 L18.2 59 L14.2 59 Z",
    winFR: "M49.5 38 L45.8 44.5 L45.8 59 L49.8 59 Z",
    winRL: "M14.2 62 L18.2 62 L18.8 83 L14.8 88 Z",
    winRR: "M49.8 62 L45.8 62 L45.2 83 L49.2 88 Z",
    hood: "M16 14 C23 9, 41 9, 48 14 L46.5 31 C40 27.5, 24 27.5, 17.5 31 Z",
    trunk: "M18 93 C25 95, 39 95, 46 93 L45 104 C40 107.5, 24 107.5, 19 104 Z",
    roof: "M21 48 C27 46, 37 46, 43 48 L43 87 C37 89, 27 89, 21 87 Z",
    doorWings: {
      fl: "M11 38 L2 49", fr: "M53 38 L62 49",
      rl: "M11 62 L2 74", rr: "M53 62 L62 74",
    },
    aggArcs: ["M7.5 39 C4.5 52, 4.5 68, 7.5 83", "M56.5 39 C59.5 52, 59.5 68, 56.5 83"],
    tires: [[2.5, 21], [55.5, 21], [2.5, 78], [55.5, 78]],
  },
  sedan: {
    doors: 4,
    body: "M20 9 C25 4, 39 4, 44 9 C50 15, 52 27, 52 58 C52 87, 51 101, 45 107 C40 111, 24 111, 19 107 C13 101, 12 87, 12 58 C12 27, 14 15, 20 9 Z",
    mirrorL: "M12 34 L5 37.5 L6.5 41 L12.5 39 Z",
    mirrorR: "M52 34 L59 37.5 L57.5 41 L51.5 39 Z",
    lightL: "M18 11 C20.5 8, 23.5 7, 25.5 8 L24 13.5 L16 16 Z",
    lightR: "M46 11 C43.5 8, 40.5 7, 38.5 8 L40 13.5 L48 16 Z",
    windshield: "M17 34 C23 29, 41 29, 47 34 L44 47 C38 44.5, 26 44.5, 20 47 Z",
    rearGlass: "M20 79 C26 81.5, 38 81.5, 44 79 L47 93 C40 97, 24 97, 17 93 Z",
    winFL: "M15.2 39 L19 45.5 L19 59.5 L15 59.5 Z",
    winFR: "M48.8 39 L45 45.5 L45 59.5 L49 59.5 Z",
    winRL: "M15 62.5 L19 62.5 L19.2 76.5 L15.5 81 Z",
    winRR: "M49 62.5 L45 62.5 L44.8 76.5 L48.5 81 Z",
    hood: "M17 14 C23 8.5, 41 8.5, 47 14 L46 32 C40 28.5, 24 28.5, 18 32 Z",
    trunk: "M17 94 C24 97, 40 97, 47 94 L45 106 C40 109.5, 24 109.5, 19 106 Z",
    roof: "M21.5 49 C27 47, 37 47, 42.5 49 L42.5 77 C37 79, 27 79, 21.5 77 Z",
    doorWings: {
      fl: "M12 39 L3 50", fr: "M52 39 L61 50",
      rl: "M12 62 L3 73", rr: "M52 62 L61 73",
    },
    aggArcs: ["M8 40 C5.5 52, 5.5 66, 8 78", "M56 40 C58.5 52, 58.5 66, 56 78"],
    tires: [[3, 21], [55, 21], [3, 79], [55, 79]],
  },
  hatch: {
    doors: 4,
    body: "M20 13 C25 8, 39 8, 44 13 C50 19, 52 29, 52 58 C52 84, 51 95, 46 101 C41 105, 23 105, 18 101 C13 95, 12 84, 12 58 C12 29, 14 19, 20 13 Z",
    mirrorL: "M12 35 L5 38.5 L6.5 42 L12.5 40 Z",
    mirrorR: "M52 35 L59 38.5 L57.5 42 L51.5 40 Z",
    lightL: "M17.5 15 C20 12, 23 11, 25 12 L23.5 17 L16 20 Z",
    lightR: "M46.5 15 C44 12, 41 11, 39 12 L40.5 17 L48 20 Z",
    windshield: "M17 34 C23 29.5, 41 29.5, 47 34 L44 47 C38 44.5, 26 44.5, 20 47 Z",
    rearGlass: "M19 88 C26 90.5, 38 90.5, 45 88 L47 97 C40 100.5, 24 100.5, 17 97 Z",
    winFL: "M15.2 39.5 L19 45.5 L19 60 L15 60 Z",
    winFR: "M48.8 39.5 L45 45.5 L45 60 L49 60 Z",
    winRL: "M15 63 L19 63 L19.2 80 L15.5 85 Z",
    winRR: "M49 63 L45 63 L44.8 80 L48.5 85 Z",
    hood: "M17 17 C23 12, 41 12, 47 17 L46 32 C40 29, 24 29, 18 32 Z",
    trunk: "M18 90 C25 92.5, 39 92.5, 46 90 L45 101 C40 103.5, 24 103.5, 19 101 Z",
    roof: "M21.5 49 C27 47, 37 47, 42.5 49 L42.5 84 C37 86, 27 86, 21.5 84 Z",
    doorWings: {
      fl: "M12 39 L3 50", fr: "M52 39 L61 50",
      rl: "M12 63 L3 74", rr: "M52 63 L61 74",
    },
    aggArcs: ["M8 40 C5.5 53, 5.5 67, 8 81", "M56 40 C58.5 53, 58.5 67, 56 81"],
    tires: [[3, 23], [55, 23], [3, 76], [55, 76]],
  },
  coupe: {
    doors: 2,
    body: "M21 9 C26 4, 38 4, 43 9 C49 16, 52 28, 52 46 C52 57, 54 66, 53 84 C52 97, 49 104, 44 107 C39 110, 25 110, 20 107 C15 104, 12 97, 11 84 C10 66, 12 57, 12 46 C12 28, 15 16, 21 9 Z",
    mirrorL: "M12 39 L4.5 42.5 L6 45.5 L12.5 43.5 Z",
    mirrorR: "M52 39 L59.5 42.5 L58 45.5 L51.5 43.5 Z",
    lightL: "M18.5 11 C21 8, 24 7, 25.5 8.5 L24 14 L16 17 Z",
    lightR: "M45.5 11 C43 8, 40 7, 38.5 8.5 L40 14 L48 17 Z",
    windshield: "M17.5 39 C23.5 33.5, 40.5 33.5, 46.5 39 L43.5 53 C37.5 50.5, 26.5 50.5, 20.5 53 Z",
    rearGlass: "M20.5 76 C26 78.5, 38 78.5, 43.5 76 L46.5 92 C40 97, 24 97, 17.5 92 Z",
    winFL: "M15.2 44.5 L19.2 51.5 L19.2 72.5 L15.2 79 Z",
    winFR: "M48.8 44.5 L44.8 51.5 L44.8 72.5 L48.8 79 Z",
    hood: "M17.5 14 C24 8.5, 40 8.5, 46.5 14 L45.5 37 C39.5 33, 24.5 33, 18.5 37 Z",
    trunk: "M18 93 C24 96.5, 40 96.5, 46 93 L44 106 C39 109, 25 109, 20 106 Z",
    roof: "M22 55 C27 53, 37 53, 42 55 L42 74 C37 76, 27 76, 22 74 Z",
    doorWings: { fl: "M12 45 L1.5 60", fr: "M52 45 L62.5 60" },
    aggArcs: ["M7.5 47 C4 58, 4 68, 7.5 79", "M56.5 47 C60 58, 60 68, 56.5 79"],
    tires: [[2.5, 23], [55.5, 23], [2.5, 79], [55.5, 79]],
  },
};

export const VehicleStatusMixin = (Base) => class extends Base {
  _renderTopDownCarSvg(diag = {}, size = "rail") {
    const d = diag || {};
    const styleKey = String(this._config?.status_rail_car_style || "suv");
    const shape = CAR_SHAPES[styleKey] || CAR_SHAPES.suv;
    const isTwoDoor = shape.doors === 2;
    const winRisk = d.rain_risk ? " is-rain" : "";
    const hasSpecificDoor = Boolean(d.door_fl || d.door_fr || d.door_rl || d.door_rr || d.hood || d.trunk);
    const hasSpecificWin = Boolean(d.window_fl || d.window_fr || d.window_rl || d.window_rr || d.sunroof);
    const hasSpecificTire = Boolean(d.tire_fl || d.tire_fr || d.tire_rl || d.tire_rr);
    const genericDoors = !hasSpecificDoor && Boolean(d.doors_any);
    const genericWins = !hasSpecificWin && Boolean(d.windows_any);

    const doorFl = Boolean(d.door_fl || (isTwoDoor && d.door_rl));
    const doorFr = Boolean(d.door_fr || (isTwoDoor && d.door_rr));
    const doorRl = !isTwoDoor && Boolean(d.door_rl);
    const doorRr = !isTwoDoor && Boolean(d.door_rr);

    const winCls = (on) => `td-win${(on || genericWins) ? ` is-open${winRisk}` : ""}`;
    const zoneCls = (on, extra = "") => `td-zone${on ? ` is-open${extra}` : ""}`;
    const tireCls = (t) => `td-wheel${(t || (!hasSpecificTire && d.tire_any)) ? " is-alert" : ""}`;
    const bodyCls = d.rain_risk || d.tire_any || hasSpecificTire
      ? " is-alert"
      : (d.any_open || genericDoors || genericWins ? " is-warn" : "");

    const wingsSvg = [
      doorFl ? `<path class="td-door-wing" d="${shape.doorWings.fl}"></path>` : "",
      doorFr ? `<path class="td-door-wing" d="${shape.doorWings.fr}"></path>` : "",
      doorRl && shape.doorWings.rl ? `<path class="td-door-wing" d="${shape.doorWings.rl}"></path>` : "",
      doorRr && shape.doorWings.rr ? `<path class="td-door-wing" d="${shape.doorWings.rr}"></path>` : "",
      genericDoors ? shape.aggArcs.map((p) => `<path class="td-door-arc" d="${p}"></path>`).join("") : "",
    ].join("");

    const rearWinsSvg = !isTwoDoor && shape.winRL && shape.winRR
      ? `<path class="${winCls(d.window_rl)}" d="${shape.winRL}"></path>
         <path class="${winCls(d.window_rr)}" d="${shape.winRR}"></path>`
      : "";

    const [tfl, tfr, trl, trr] = shape.tires;
    const w = size === "popup" ? 104 : 15;
    const h = size === "popup" ? 188 : 26;

    return `<svg class="td-car-svg is-${size}${bodyCls}" viewBox="0 0 64 116" width="${w}" height="${h}" aria-hidden="true">
      <rect class="${tireCls(d.tire_fl)}" x="${tfl[0]}" y="${tfl[1]}" width="6" height="16" rx="2.5"></rect>
      <rect class="${tireCls(d.tire_fr)}" x="${tfr[0]}" y="${tfr[1]}" width="6" height="16" rx="2.5"></rect>
      <rect class="${tireCls(d.tire_rl)}" x="${trl[0]}" y="${trl[1]}" width="6" height="16" rx="2.5"></rect>
      <rect class="${tireCls(d.tire_rr)}" x="${trr[0]}" y="${trr[1]}" width="6" height="16" rx="2.5"></rect>
      <path class="td-mirror" d="${shape.mirrorL}"></path>
      <path class="td-mirror" d="${shape.mirrorR}"></path>
      <path class="td-body" d="${shape.body}"></path>
      <path class="td-light" d="${shape.lightL}"></path>
      <path class="td-light" d="${shape.lightR}"></path>
      <path class="${zoneCls(d.hood)}" d="${shape.hood}"></path>
      <path class="td-glass" d="${shape.windshield}"></path>
      <path class="td-glass" d="${shape.rearGlass}"></path>
      <path class="${winCls(d.window_fl || (isTwoDoor && d.window_rl))}" d="${shape.winFL}"></path>
      <path class="${winCls(d.window_fr || (isTwoDoor && d.window_rr))}" d="${shape.winFR}"></path>
      ${rearWinsSvg}
      <path class="${zoneCls(d.sunroof, winRisk)}" d="${shape.roof}"></path>
      <path class="${zoneCls(d.trunk)}" d="${shape.trunk}"></path>
      ${wingsSvg}
    </svg>`;
  }

  _renderHeroStatusRail(lockState = null) {
    const rail = this.shadowRoot?.getElementById("hero-status-rail");
    if (!rail) return false;
    const mode = String(this._config?.status_rail_mode || "always");
    const vs = this._integrationEntry?.vehicle_status;
    if (mode === "off" || !vs || !vs.has_any) {
      rail.classList.add("hidden");
      rail.innerHTML = "";
      return false;
    }
    if (mode === "only_active" && vs.overall === "ok" && lockState?.status !== "unlocked") {
      rail.classList.add("hidden");
      rail.innerHTML = "";
      return false;
    }
    const diag = vs.car_diagram || {};
    let activeCount = 0;
    for (const it of vs.items || []) {
      if (it?.status === "warn" || it?.status === "alert") {
        activeCount += it.slot === "dtc_count" ? Math.max(1, Number(it.count) || 1) : 1;
      }
    }
    const effOverall = vs.overall === "alert"
      ? "alert"
      : (vs.overall === "warn" || lockState?.status === "unlocked" ? "warn" : (vs.overall || "unknown"));
    const lockHtml = lockState
      ? `<span class="hsr-sep"></span><ha-icon class="hsr-lock-ico is-${escHtml(lockState.status || "locked")}" icon="${escHtml(lockState.icon || "mdi:lock")}"></ha-icon>`
      : "";
    const cntHtml = activeCount > 0
      ? `<span class="hsr-cnt is-${escHtml(effOverall)}">${escHtml(String(activeCount))}</span>`
      : "";
    rail.innerHTML = `<button type="button" class="hsr-car-btn is-${escHtml(effOverall)}${lockState ? " has-lock" : ""} clickable" id="hero-topdown-btn" title="${escHtml(vsT(this, "title"))}" aria-label="${escHtml(vsT(this, "title"))}">
      <span class="hsr-car-rot">${this._renderTopDownCarSvg(diag, "rail")}</span>${lockHtml}${cntHtml}
    </button>`;
    rail.classList.remove("hidden");

    rail.querySelector("#hero-topdown-btn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      this._openVehicleStatusPopup();
    });
    if (this.shadowRoot?.getElementById("popup-vehicle-status")?.open && !this._vsSlideDragging) {
      this._renderVehicleStatusPopupBody();
    }
    return true;
  }

  _bindVsUnlockSlider(track, lockEid) {
    const thumb = track?.querySelector("#vs-unlock-thumb");
    const fill = track?.querySelector("#vs-unlock-fill");
    const lbl = track?.querySelector("#vs-unlock-lbl");
    if (!track || !thumb || !fill) return;
    let dragging = false;
    let startX = 0;
    let curX = 0;
    let maxX = 1;
    let done = false;

    const reset = () => {
      curX = 0;
      thumb.style.transform = "translateX(0px)";
      fill.style.width = "0px";
    };

    const onDown = (e) => {
      if (done) return;
      dragging = true;
      this._vsSlideDragging = true;
      track.classList.add("is-dragging");
      startX = e.clientX;
      maxX = Math.max(1, track.getBoundingClientRect().width - thumb.getBoundingClientRect().width - 8);
      try { thumb.setPointerCapture(e.pointerId); } catch {}
    };
    const onMove = (e) => {
      if (!dragging || done) return;
      curX = Math.max(0, Math.min(maxX, e.clientX - startX));
      thumb.style.transform = `translateX(${curX}px)`;
      fill.style.width = `${curX + thumb.getBoundingClientRect().width + 4}px`;
    };
    const onUp = () => {
      if (!dragging) return;
      dragging = false;
      this._vsSlideDragging = false;
      track.classList.remove("is-dragging");
      if (curX / maxX >= 0.82) {
        done = true;
        track.classList.add("is-done");
        thumb.style.transform = `translateX(${maxX}px)`;
        fill.style.width = "100%";
        if (lbl) lbl.textContent = vsT(this, "unlocking");
        this._callService("lock", "unlock", { entity_id: lockEid });
      } else {
        reset();
      }
    };

    thumb.addEventListener("pointerdown", onDown);
    thumb.addEventListener("pointermove", onMove);
    thumb.addEventListener("pointerup", onUp);
    thumb.addEventListener("pointercancel", onUp);
  }

  _renderVehicleStatusPopupBody() {
    const body = this.shadowRoot?.getElementById("vs-popup-body");
    const titleEl = this.shadowRoot?.getElementById("vs-popup-title");
    const vs = this._integrationEntry?.vehicle_status;
    if (!body || !vs) return;
    if (titleEl) titleEl.textContent = vsT(this, "title");

    const diag = vs.car_diagram || {};
    const openings = (vs.items || []).filter((i) => i.group === "opening");
    const warnings = (vs.items || []).filter((i) => i.group === "warning");

    const lockEid = this._eff("lock_entity");
    const lockState = this._getLockState(lockEid);
    const canControlLock = Boolean(lockEid && lockEid.startsWith("lock."));
    let lockHtml = "";
    if (canControlLock && lockState?.status === "unlocked") {
      lockHtml = `<button type="button" class="vs-lock-push clickable" id="vs-lock-push-btn">
        <ha-icon icon="mdi:lock"></ha-icon>
        <span>${escHtml(vsT(this, "lock_btn"))}</span>
      </button>`;
    } else if (canControlLock && lockState) {
      lockHtml = `<div class="vs-slide-track" id="vs-unlock-slider" role="slider" aria-label="${escHtml(vsT(this, "unlock_slide"))}">
        <div class="vs-slide-fill" id="vs-unlock-fill"></div>
        <span class="vs-slide-lbl" id="vs-unlock-lbl">${escHtml(vsT(this, "unlock_slide"))}</span>
        <div class="vs-slide-thumb" id="vs-unlock-thumb"><ha-icon icon="mdi:lock-open-variant"></ha-icon></div>
      </div>`;
    } else if (lockState && lockEid) {
      const isUnl = lockState.status === "unlocked";
      lockHtml = `<button type="button" class="vs-row is-${isUnl ? "warn" : "ok"} clickable" data-vs-more="${escHtml(lockEid)}">
        <div class="vs-row-l">
          <span class="vs-dot"></span>
          <div class="vs-row-txt"><div class="vs-row-name">${escHtml(lockState.label)}</div></div>
        </div>
        <span class="vs-row-val">${escHtml(vsT(this, isUnl ? "unlocked_lbl" : "locked_lbl"))}</span>
      </button>`;
    }

    const renderRow = (it) => {
      const stTxt = it.group === "opening"
        ? (it.is_open === true ? vsT(this, "open") : (it.is_open === false ? vsT(this, "closed") : vsT(this, "unknown")))
        : (it.slot === "dtc_count" && it.count > 0 ? `${it.count}` : (it.status === "ok" ? vsT(this, "ok") : (it.status === "unknown" ? vsT(this, "unknown") : "!")));
      return `<button type="button" class="vs-row is-${escHtml(it.status || "unknown")} clickable" data-vs-more="${escHtml(it.entity_id)}">
        <div class="vs-row-l">
          <span class="vs-dot"></span>
          <div class="vs-row-txt">
            <div class="vs-row-name">${escHtml(it.name)}</div>
            ${it.detail ? `<div class="vs-row-det">${escHtml(it.detail)}</div>` : ""}
          </div>
        </div>
        <span class="vs-row-val">${escHtml(stTxt)}</span>
      </button>`;
    };

    const rainBanner = diag.rain_risk
      ? `<div class="vs-rain-banner"><ha-icon icon="mdi:weather-pouring"></ha-icon><span>${escHtml(vsT(this, "rain_warn"))}</span></div>`
      : "";
    const statusPill = vs.overall === "ok"
      ? `<div class="vs-all-ok"><ha-icon icon="mdi:check-circle-outline"></ha-icon><span>${escHtml(vsT(this, "ok_all"))}</span></div>`
      : "";

    body.innerHTML = `
      ${rainBanner}
      <div class="vs-hero-preview">${this._renderTopDownCarSvg(diag, "popup")}</div>
      ${statusPill}
      ${lockHtml}
      ${openings.length ? `<div class="vs-sec-lbl">${escHtml(vsT(this, "openings"))}</div><div class="vs-list">${openings.map(renderRow).join("")}</div>` : ""}
      ${warnings.length ? `<div class="vs-sec-lbl">${escHtml(vsT(this, "warnings"))}</div><div class="vs-list">${warnings.map(renderRow).join("")}</div>` : ""}
    `;
    const pushBtn = body.querySelector("#vs-lock-push-btn");
    if (pushBtn && lockEid) {
      pushBtn.addEventListener("click", () => {
        pushBtn.disabled = true;
        const sp = pushBtn.querySelector("span");
        if (sp) sp.textContent = vsT(this, "locking");
        this._callService("lock", "lock", { entity_id: lockEid });
      });
    }
    const slider = body.querySelector("#vs-unlock-slider");
    if (slider && lockEid) this._bindVsUnlockSlider(slider, lockEid);
    body.querySelectorAll("[data-vs-more]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.dataset.vsMore) this._openMoreInfo(btn.dataset.vsMore);
      });
    });
  }

  _openVehicleStatusPopup() {
    const dlg = this.shadowRoot?.getElementById("popup-vehicle-status");
    if (!dlg || !this._integrationEntry?.vehicle_status) return;
    this._renderVehicleStatusPopupBody();
    this._showSheetModal(dlg);
  }

  _sendChargeLimitWs(value, { immediate = false, cancel = false } = {}) {
    const entryId = this._integrationEntry?.entry_id || "";
    if (!this._hass || !entryId) return Promise.resolve(null);
    return this._hass.callWS({
      type: "ev_cockpit/set_charge_limit",
      entry_id: entryId,
      ...(value != null ? { value: Number(value) } : {}),
      immediate: Boolean(immediate),
      cancel: Boolean(cancel),
    }).then((res) => {
      if (res?.charge_limit_sync && this._integrationEntry) {
        this._integrationEntry.charge_limit_sync = res.charge_limit_sync;
        this._renderChargeLimitSyncBar();
      }
      return res;
    }).catch(() => null);
  }

  _renderChargeLimitSyncBar() {
    const bar = this.shadowRoot?.getElementById("sh-limit-sync-bar");
    if (!bar) return;
    const sync = this._integrationEntry?.charge_limit_sync;
    if (this._clSyncTimer) {
      clearInterval(this._clSyncTimer);
      this._clSyncTimer = null;
    }
    if (this._clSyncPollTimer) {
      clearInterval(this._clSyncPollTimer);
      this._clSyncPollTimer = null;
    }
    if (!sync || !sync.is_cloud || !sync.state || sync.state === "idle") {
      bar.classList.add("hidden");
      bar.innerHTML = "";
      return;
    }
    const startPoll = () => {
      if (this._clSyncPollTimer) return;
      this._clSyncPollTimer = setInterval(() => {
        const open = this.shadowRoot?.getElementById("sheet-charge")?.open;
        const st = this._integrationEntry?.charge_limit_sync?.state;
        if (!open || !st || st === "idle") {
          clearInterval(this._clSyncPollTimer);
          this._clSyncPollTimer = null;
          return;
        }
        if (typeof this._loadIntegrationData === "function") this._loadIntegrationData(true);
      }, 2000);
    };
    const tgt = Math.round(Number(sync.target ?? 0));
    bar.className = `cl-sync-bar is-${escHtml(sync.state)}`;
    if (sync.state === "pending") {
      const rem = Math.max(1, Math.ceil((Number(sync.send_at_ts || 0) * 1000 - Date.now()) / 1000));
      bar.innerHTML = `<span class="cl-sync-txt"><ha-icon icon="mdi:timer-sand"></ha-icon><span id="cl-sync-rem">${escHtml(vsT(this, "cl_pending", { v: tgt, s: rem }))}</span></span>
        <span class="cl-sync-btns">
          <button type="button" class="cl-sync-btn is-go clickable" id="cl-sync-now">${escHtml(vsT(this, "cl_now"))}</button>
          <button type="button" class="cl-sync-btn clickable" id="cl-sync-cancel" aria-label="Cancel"><ha-icon icon="mdi:close"></ha-icon></button>
        </span>`;
      bar.querySelector("#cl-sync-now")?.addEventListener("click", () => this._sendChargeLimitWs(tgt, { immediate: true }));
      bar.querySelector("#cl-sync-cancel")?.addEventListener("click", () => this._sendChargeLimitWs(null, { cancel: true }));
      this._clSyncTimer = setInterval(() => {
        const remEl = this.shadowRoot?.getElementById("cl-sync-rem");
        const s = this._integrationEntry?.charge_limit_sync;
        if (!remEl || !s || s.state !== "pending") {
          clearInterval(this._clSyncTimer);
          this._clSyncTimer = null;
          return;
        }
        const curTgt = Math.round(Number(s.target ?? tgt));
        const left = Math.max(0, Math.ceil((Number(s.send_at_ts || 0) * 1000 - Date.now()) / 1000));
        if (left <= 0) {
          clearInterval(this._clSyncTimer);
          this._clSyncTimer = null;
          bar.className = "cl-sync-bar is-sending";
          bar.innerHTML = `<span class="cl-sync-txt"><ha-icon icon="mdi:loading" class="set-spin"></ha-icon><span>${escHtml(vsT(this, "cl_sending", { v: curTgt }))}</span></span>`;
          if (typeof this._loadIntegrationData === "function") this._loadIntegrationData(true);
          startPoll();
          return;
        }
        remEl.textContent = vsT(this, "cl_pending", { v: curTgt, s: left });
      }, 500);
    } else if (sync.state === "sending") {
      bar.innerHTML = `<span class="cl-sync-txt"><ha-icon icon="mdi:loading" class="set-spin"></ha-icon><span>${escHtml(vsT(this, "cl_sending", { v: tgt }))}</span></span>`;
      startPoll();
    } else if (sync.state === "retrying") {
      const attempt = Number(sync.attempt || 2);
      const maxAtt = Number(sync.max_attempts || 3);
      bar.innerHTML = `<span class="cl-sync-txt"><ha-icon icon="mdi:refresh" class="set-spin"></ha-icon><span>${escHtml(vsT(this, "cl_retrying", { v: tgt, a: attempt, m: maxAtt }))}</span></span>`;
      startPoll();
    } else if (sync.state === "confirmed") {
      bar.innerHTML = `<span class="cl-sync-txt"><ha-icon icon="mdi:check-circle-outline"></ha-icon><span>${escHtml(vsT(this, "cl_confirmed", { v: tgt }))}</span></span>`;
      startPoll();
    } else if (sync.state === "timeout") {
      bar.innerHTML = `<span class="cl-sync-txt"><ha-icon icon="mdi:alert-circle-outline"></ha-icon><span>${escHtml(vsT(this, "cl_timeout", { v: tgt }))}</span></span>
        <button type="button" class="cl-sync-btn is-go clickable" id="cl-sync-retry">${escHtml(vsT(this, "cl_retry"))}</button>`;
      bar.querySelector("#cl-sync-retry")?.addEventListener("click", () => this._sendChargeLimitWs(tgt, { immediate: true }));
      startPoll();
    }
  }
};
