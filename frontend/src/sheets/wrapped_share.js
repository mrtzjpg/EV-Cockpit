import { KM_PER_MILE } from "../constants.js";
import { fmtNum } from "../helpers/format.js";
import { getLocalizedMonths } from "../i18n/index.js";

const WR_PALETTES = {
  emerald: { g1: "#021a16", g2: "#0a4f3b", g3: "#0d7a58", a1: "#34e887", a2: "#22d3ee", a3: "#fde047", badgeText: "#052019" },
  violet:  { g1: "#16092d", g2: "#4c1d95", g3: "#7e22ce", a1: "#f472b6", a2: "#38bdf8", a3: "#fde047", badgeText: "#1f0938" },
  sunset:  { g1: "#270d06", g2: "#9a3412", g3: "#c2410c", a1: "#fbbf24", a2: "#fb7185", a3: "#fef08a", badgeText: "#2b1106" },
  ocean:   { g1: "#04162c", g2: "#0c4a6e", g3: "#0284c7", a1: "#38bdf8", a2: "#34e887", a3: "#a5f3fc", badgeText: "#041e32" },
  frost:   { g1: "#0a1228", g2: "#1e3a8a", g3: "#1d4ed8", a1: "#60a5fa", a2: "#67e8f9", a3: "#e0f2fe", badgeText: "#081430" },
};

const PERS_TO_PALETTE = {
  fast_charger: "violet",
  highway_glider: "ocean",
  solar_hunter: "sunset",
  comfort_captain: "frost",
  roadtrip_explorer: "ocean",
  city_regen: "emerald",
  balanced_ev: "emerald",
};

const PERS_ICON = {
  fast_charger: "bolt",
  highway_glider: "road",
  solar_hunter: "sun",
  comfort_captain: "snowflake",
  roadtrip_explorer: "earth",
  city_regen: "leaf",
  balanced_ev: "car",
};

function drawRoundRect(ctx, x, y, w, h, r) {
  const rad = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
}

function drawCanvasIcon(ctx, kind, cx, cy, size, color) {
  const s = size * 0.5;
  ctx.save();
  ctx.translate(cx, cy);
  ctx.fillStyle = color;
  ctx.strokeStyle = color;
  ctx.lineWidth = Math.max(2.5, size * 0.11);
  ctx.lineCap = "round";
  ctx.lineJoin = "round";

  if (kind === "sparkle") {
    ctx.beginPath();
    ctx.moveTo(0, -s);
    ctx.quadraticCurveTo(s * 0.18, -s * 0.18, s, 0);
    ctx.quadraticCurveTo(s * 0.18, s * 0.18, 0, s);
    ctx.quadraticCurveTo(-s * 0.18, s * 0.18, -s, 0);
    ctx.quadraticCurveTo(-s * 0.18, -s * 0.18, 0, -s);
    ctx.closePath();
    ctx.fill();
    // Small companion star
    ctx.beginPath();
    const ox = s * 0.72, oy = -s * 0.68, sr = s * 0.34;
    ctx.moveTo(ox, oy - sr);
    ctx.quadraticCurveTo(ox + sr * 0.2, oy - sr * 0.2, ox + sr, oy);
    ctx.quadraticCurveTo(ox + sr * 0.2, oy + sr * 0.2, ox, oy + sr);
    ctx.quadraticCurveTo(ox - sr * 0.2, oy + sr * 0.2, ox - sr, oy);
    ctx.quadraticCurveTo(ox - sr * 0.2, oy - sr * 0.2, ox, oy - sr);
    ctx.fill();
  } else if (kind === "bolt") {
    ctx.beginPath();
    ctx.moveTo(s * 0.18, -s * 0.95);
    ctx.lineTo(-s * 0.62, s * 0.10);
    ctx.lineTo(s * 0.02, s * 0.10);
    ctx.lineTo(-s * 0.22, s * 0.95);
    ctx.lineTo(s * 0.64, -s * 0.14);
    ctx.lineTo(0, -s * 0.14);
    ctx.closePath();
    ctx.fill();
  } else if (kind === "leaf") {
    ctx.beginPath();
    ctx.moveTo(-s * 0.75, s * 0.75);
    ctx.quadraticCurveTo(-s * 0.85, -s * 0.65, s * 0.78, -s * 0.78);
    ctx.quadraticCurveTo(s * 0.68, s * 0.78, -s * 0.75, s * 0.75);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = "rgba(0,0,0,0.28)";
    ctx.lineWidth = Math.max(2, size * 0.08);
    ctx.beginPath();
    ctx.moveTo(-s * 0.65, s * 0.65);
    ctx.quadraticCurveTo(0, 0, s * 0.42, -s * 0.42);
    ctx.stroke();
  } else if (kind === "trophy") {
    ctx.beginPath();
    ctx.moveTo(-s * 0.56, -s * 0.75);
    ctx.lineTo(s * 0.56, -s * 0.75);
    ctx.lineTo(s * 0.42, s * 0.05);
    ctx.quadraticCurveTo(0, s * 0.38, -s * 0.42, s * 0.05);
    ctx.closePath();
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(0, s * 0.24);
    ctx.lineTo(0, s * 0.66);
    ctx.moveTo(-s * 0.42, s * 0.70);
    ctx.lineTo(s * 0.42, s * 0.70);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(-s * 0.56, -s * 0.40, s * 0.26, Math.PI * 0.5, Math.PI * 1.5);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(s * 0.56, -s * 0.40, s * 0.26, -Math.PI * 0.5, Math.PI * 0.5);
    ctx.stroke();
  } else if (kind === "tree") {
    ctx.beginPath();
    ctx.moveTo(0, -s * 0.92);
    ctx.lineTo(s * 0.68, s * 0.05);
    ctx.lineTo(s * 0.30, s * 0.05);
    ctx.lineTo(s * 0.78, s * 0.56);
    ctx.lineTo(-s * 0.78, s * 0.56);
    ctx.lineTo(-s * 0.30, s * 0.05);
    ctx.lineTo(-s * 0.68, s * 0.05);
    ctx.closePath();
    ctx.fill();
    ctx.fillRect(-s * 0.16, s * 0.52, s * 0.32, s * 0.38);
  } else if (kind === "coin") {
    ctx.beginPath();
    ctx.arc(0, 0, s * 0.78, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(s * 0.26, -s * 0.30);
    ctx.arc(s * 0.06, 0, s * 0.34, -0.65, 0.65, true);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(-s * 0.38, -s * 0.10);
    ctx.lineTo(s * 0.18, -s * 0.10);
    ctx.moveTo(-s * 0.38, s * 0.12);
    ctx.lineTo(s * 0.18, s * 0.12);
    ctx.stroke();
  } else if (kind === "earth") {
    ctx.beginPath();
    ctx.arc(0, 0, s * 0.78, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(0, 0, s * 0.36, s * 0.78, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(-s * 0.76, 0);
    ctx.lineTo(s * 0.76, 0);
    ctx.stroke();
  } else if (kind === "road") {
    ctx.beginPath();
    ctx.moveTo(-s * 0.32, -s * 0.85);
    ctx.lineTo(-s * 0.76, s * 0.85);
    ctx.moveTo(s * 0.32, -s * 0.85);
    ctx.lineTo(s * 0.76, s * 0.85);
    ctx.stroke();
    for (const dy of [-0.55, 0, 0.55]) {
      ctx.beginPath();
      ctx.moveTo(0, s * (dy - 0.12));
      ctx.lineTo(0, s * (dy + 0.12));
      ctx.stroke();
    }
  } else if (kind === "sun") {
    ctx.beginPath();
    ctx.arc(0, 0, s * 0.42, 0, Math.PI * 2);
    ctx.fill();
    for (let i = 0; i < 8; i++) {
      const a = (i * Math.PI) / 4;
      ctx.beginPath();
      ctx.moveTo(Math.cos(a) * s * 0.62, Math.sin(a) * s * 0.62);
      ctx.lineTo(Math.cos(a) * s * 0.88, Math.sin(a) * s * 0.88);
      ctx.stroke();
    }
  } else if (kind === "snowflake") {
    for (let i = 0; i < 3; i++) {
      const a = (i * Math.PI) / 3;
      ctx.beginPath();
      ctx.moveTo(-Math.cos(a) * s * 0.82, -Math.sin(a) * s * 0.82);
      ctx.lineTo(Math.cos(a) * s * 0.82, Math.sin(a) * s * 0.82);
      ctx.stroke();
    }
  } else if (kind === "car") {
    ctx.beginPath();
    ctx.moveTo(-s * 0.78, s * 0.18);
    ctx.lineTo(-s * 0.62, -s * 0.38);
    ctx.lineTo(s * 0.48, -s * 0.38);
    ctx.lineTo(s * 0.82, s * 0.08);
    ctx.lineTo(s * 0.82, s * 0.44);
    ctx.lineTo(-s * 0.78, s * 0.44);
    ctx.closePath();
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(-s * 0.42, s * 0.48, s * 0.22, 0, Math.PI * 2);
    ctx.arc(s * 0.44, s * 0.48, s * 0.22, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

function drawEvCockpitLogo(ctx, x, y, size) {
  const cx = x + size / 2;
  const cy = y + size / 2;
  const rad = size * 0.23;

  ctx.save();
  // Squircle base matching brand/icon.png
  const bg = ctx.createRadialGradient(cx, cy - size * 0.08, size * 0.05, cx, cy, size * 0.72);
  bg.addColorStop(0, "#0b2419");
  bg.addColorStop(1, "#040f0a");
  ctx.fillStyle = bg;
  drawRoundRect(ctx, x, y, size, size, rad);
  ctx.fill();

  // Subtle emerald rim border
  ctx.strokeStyle = "rgba(52, 232, 135, 0.34)";
  ctx.lineWidth = Math.max(1.5, size * 0.025);
  drawRoundRect(ctx, x + 1, y + 1, size - 2, size - 2, rad - 1);
  ctx.stroke();

  const arcR = size * 0.31;
  const startA = Math.PI * 0.78;
  const endFull = Math.PI * 2.22;
  const activeEnd = Math.PI * 1.94;

  // Faint gauge track
  ctx.lineCap = "round";
  ctx.strokeStyle = "rgba(52, 232, 135, 0.18)";
  ctx.lineWidth = Math.max(3, size * 0.068);
  ctx.beginPath();
  ctx.arc(cx, cy + size * 0.02, arcR, startA, endFull);
  ctx.stroke();

  // Tick marks inside gauge ring
  ctx.strokeStyle = "rgba(52, 232, 135, 0.42)";
  ctx.lineWidth = Math.max(1.2, size * 0.022);
  const tickR1 = arcR - size * 0.085;
  const tickR2 = arcR - size * 0.055;
  for (let i = 0; i <= 6; i++) {
    const a = startA + (i / 6) * (endFull - startA);
    ctx.beginPath();
    ctx.moveTo(cx + Math.cos(a) * tickR1, cy + size * 0.02 + Math.sin(a) * tickR1);
    ctx.lineTo(cx + Math.cos(a) * tickR2, cy + size * 0.02 + Math.sin(a) * tickR2);
    ctx.stroke();
  }

  // Active glowing gauge arc
  const ag = ctx.createLinearGradient(cx - arcR, cy + arcR * 0.4, cx + arcR, cy - arcR * 0.4);
  ag.addColorStop(0, "#10b981");
  ag.addColorStop(0.6, "#34e887");
  ag.addColorStop(1, "#a7f3d0");
  ctx.strokeStyle = ag;
  ctx.lineWidth = Math.max(3.2, size * 0.072);
  ctx.shadowColor = "#34e887";
  ctx.shadowBlur = size * 0.14;
  ctx.beginPath();
  ctx.arc(cx, cy + size * 0.02, arcR, startA, activeEnd);
  ctx.stroke();

  // Glowing endpoint dot
  const dx = cx + Math.cos(activeEnd) * arcR;
  const dy = cy + size * 0.02 + Math.sin(activeEnd) * arcR;
  ctx.fillStyle = "#ffffff";
  ctx.shadowBlur = size * 0.16;
  ctx.beginPath();
  ctx.arc(dx, dy, size * 0.048, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "#10b981";
  ctx.shadowBlur = 0;
  ctx.beginPath();
  ctx.arc(dx, dy, size * 0.024, 0, Math.PI * 2);
  ctx.fill();

  // Center lightning bolt
  const bs = size * 0.21;
  const bgBolt = ctx.createLinearGradient(cx, cy - bs, cx, cy + bs);
  bgBolt.addColorStop(0, "#e6fff2");
  bgBolt.addColorStop(1, "#34e887");
  ctx.fillStyle = bgBolt;
  ctx.shadowColor = "#34e887";
  ctx.shadowBlur = size * 0.12;
  ctx.beginPath();
  ctx.moveTo(cx + bs * 0.22, cy - bs * 0.92);
  ctx.lineTo(cx - bs * 0.56, cy + bs * 0.08);
  ctx.lineTo(cx + bs * 0.02, cy + bs * 0.08);
  ctx.lineTo(cx - bs * 0.22, cy + bs * 0.96);
  ctx.lineTo(cx + bs * 0.58, cy - bs * 0.12);
  ctx.lineTo(cx + bs * 0.02, cy - bs * 0.12);
  ctx.closePath();
  ctx.fill();

  // Subtle horizon glow arc under bolt
  ctx.shadowBlur = size * 0.08;
  ctx.strokeStyle = "rgba(110, 231, 183, 0.72)";
  ctx.lineWidth = Math.max(1.4, size * 0.024);
  ctx.beginPath();
  ctx.arc(cx, cy + size * 0.72, size * 0.46, Math.PI * 1.38, Math.PI * 1.62);
  ctx.stroke();
  ctx.restore();
}

export const WrappedShareMixin = (Base) => class extends Base {
  _renderWrappedCanvas(data, { aspect = "9:16", privacy = true, palette = "auto" } = {}) {
    const isStory = aspect === "9:16";
    const W = 1080;
    const H = isStory ? 1920 : 1350;
    const canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;

    const pId = data.personality?.id || "balanced_ev";
    const palKey = palette && palette !== "auto" && WR_PALETTES[palette]
      ? palette
      : (PERS_TO_PALETTE[pId] || "emerald");
    const pal = WR_PALETTES[palKey];
    const fontFamily = "system-ui, -apple-system, 'Segoe UI', sans-serif";

    // 1. Rich multi-stop diagonal background
    const bg = ctx.createLinearGradient(0, 0, W, H);
    bg.addColorStop(0, pal.g1);
    bg.addColorStop(0.55, pal.g2);
    bg.addColorStop(1, pal.g3);
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    // 2. Layered Spotify-style geometric ribbons & radial light blooms
    const blooms = [
      [W * 0.88, H * 0.12, 540, pal.a1, 0.36],
      [W * 0.12, H * 0.88, 520, pal.a2, 0.30],
      [W * 0.50, H * 0.42, 460, pal.a3, 0.10],
    ];
    blooms.forEach(([bx, by, br, col, alpha]) => {
      ctx.save();
      ctx.globalAlpha = alpha;
      const rg = ctx.createRadialGradient(bx, by, 20, bx, by, br);
      rg.addColorStop(0, col);
      rg.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = rg;
      ctx.fillRect(0, 0, W, H);
      ctx.restore();
    });

    // Diagonal translucent ribbons
    ctx.save();
    ctx.translate(W * 0.72, H * 0.18);
    ctx.rotate(-0.34);
    ctx.fillStyle = "rgba(255,255,255,0.06)";
    drawRoundRect(ctx, -420, -48, 860, 96, 48);
    ctx.fill();
    ctx.fillStyle = "rgba(255,255,255,0.045)";
    drawRoundRect(ctx, -280, 74, 720, 62, 31);
    ctx.fill();
    ctx.restore();

    ctx.save();
    ctx.translate(W * 0.22, H * 0.84);
    ctx.rotate(-0.28);
    ctx.fillStyle = "rgba(255,255,255,0.05)";
    drawRoundRect(ctx, -380, -40, 760, 80, 40);
    ctx.fill();
    ctx.restore();

    // Subtle geometric dot-grid accent in top-left
    ctx.save();
    ctx.fillStyle = "rgba(255,255,255,0.12)";
    for (let rx = 0; rx < 6; rx++) {
      for (let ry = 0; ry < 4; ry++) {
        ctx.beginPath();
        ctx.arc(68 + rx * 28, 72 + ry * 28, 3.2, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    ctx.restore();

    // Inner subtle frame border
    ctx.strokeStyle = "rgba(255,255,255,0.14)";
    ctx.lineWidth = 3;
    drawRoundRect(ctx, 30, 30, W - 60, H - 60, 48);
    ctx.stroke();

    const pad = 74;
    let y = isStory ? 116 : 74;

    // 3. Top Header Pill + Vehicle Chip
    ctx.fillStyle = pal.a1;
    drawRoundRect(ctx, pad, y, 300, 56, 28);
    ctx.fill();
    drawCanvasIcon(ctx, "sparkle", pad + 34, y + 28, 28, pal.badgeText);
    ctx.fillStyle = pal.badgeText;
    ctx.font = `900 24px ${fontFamily}`;
    ctx.textBaseline = "middle";
    ctx.fillText(`WRAPPED · ${data.period || ""}`, pad + 58, y + 29);

    const vName = String(data.vehicle_name || "EV Cockpit").slice(0, 22);
    ctx.font = `700 24px ${fontFamily}`;
    const vw = Math.min(380, ctx.measureText(vName).width + 44);
    ctx.fillStyle = "rgba(255,255,255,0.14)";
    drawRoundRect(ctx, W - pad - vw, y, vw, 56, 28);
    ctx.fill();
    ctx.fillStyle = "#ffffff";
    ctx.textAlign = "right";
    ctx.fillText(vName, W - pad - 22, y + 29);
    ctx.textAlign = "left";

    // 4. Personality Emblem + Title
    y += isStory ? 108 : 88;
    const embSize = isStory ? 118 : 96;
    const embGrad = ctx.createLinearGradient(pad, y, pad + embSize, y + embSize);
    embGrad.addColorStop(0, pal.a1);
    embGrad.addColorStop(1, pal.a2);
    ctx.fillStyle = embGrad;
    drawRoundRect(ctx, pad, y, embSize, embSize, 34);
    ctx.fill();
    drawCanvasIcon(ctx, PERS_ICON[pId] || "car", pad + embSize / 2, y + embSize / 2, embSize * 0.6, pal.badgeText);

    const tx = pad + embSize + 30;
    const titleText = data.mode === "year"
      ? this._t("wr_share_title_y", { p: data.period || "" })
      : this._t("wr_share_title_m", { p: data.period || "" });
    ctx.fillStyle = "#ffffff";
    ctx.font = `900 ${isStory ? 62 : 52}px ${fontFamily}`;
    ctx.textBaseline = "alphabetic";
    ctx.fillText(titleText, tx, y + (isStory ? 56 : 46));
    ctx.fillStyle = pal.a1;
    ctx.font = `800 ${isStory ? 34 : 30}px ${fontFamily}`;
    ctx.fillText(this._t(`wr_p_${pId}`), tx, y + (isStory ? 100 : 84));

    // 5. Giant Spotlight Hero Number (Distance)
    const imp = Boolean(data.is_imperial);
    const distNum = imp ? (data.totals?.km || 0) / KM_PER_MILE : (data.totals?.km || 0);
    const distStr = `${fmtNum(distNum, 0)} ${imp ? "mi" : "km"}`;
    y += isStory ? 236 : 186;
    const numGrad = ctx.createLinearGradient(pad, y - 90, pad + 680, y);
    numGrad.addColorStop(0, "#ffffff");
    numGrad.addColorStop(1, pal.a3);
    ctx.fillStyle = numGrad;
    ctx.font = `900 ${isStory ? 124 : 98}px ${fontFamily}`;
    ctx.fillText(distStr, pad, y);

    y += isStory ? 46 : 38;
    const hours = fmtNum((data.totals?.drive_min || 0) / 60, 1);
    const subStr = this._t("wr_s_trips_sub", { n: data.totals?.trips || 0, h: hours });
    ctx.fillStyle = "rgba(255,255,255,0.86)";
    ctx.font = `700 ${isStory ? 30 : 25}px ${fontFamily}`;
    ctx.fillText(subStr, pad, y);

    // Highlight pill (Earth laps or vs Prior Month)
    y += isStory ? 28 : 20;
    let pillTxt = this._t("wr_earth_laps", { x: fmtNum(data.comparisons?.earth_laps || 0, 2) });
    let pillIcon = "earth";
    if (data.mode === "month" && data.prev_month_compare?.delta_km_pct != null) {
      const pct = data.prev_month_compare.delta_km_pct;
      pillTxt = `${pct >= 0 ? "+" : ""}${Math.round(pct)} % vs. ${data.prev_month_compare.prev_period}`;
      pillIcon = "sparkle";
    } else if (data.comparisons?.pct_vs_country_km != null) {
      const pct = data.comparisons.pct_vs_country_km;
      pillTxt = `${pct >= 0 ? "+" : ""}${Math.round(pct)} % vs. ${data.comparisons.country_code} (${data.comparisons.benchmark?.km_source || ""})`;
    }
    ctx.font = `800 24px ${fontFamily}`;
    const pillW = Math.min(W - pad * 2, ctx.measureText(pillTxt).width + 82);
    ctx.fillStyle = "rgba(255,255,255,0.16)";
    drawRoundRect(ctx, pad, y, pillW, 50, 25);
    ctx.fill();
    drawCanvasIcon(ctx, pillIcon, pad + 30, y + 25, 26, pal.a1);
    ctx.fillStyle = "#ffffff";
    ctx.textBaseline = "middle";
    ctx.fillText(pillTxt, pad + 56, y + 26);
    ctx.textBaseline = "alphabetic";

    // 6. 2x2 Frosted Glass KPI Grid with Colored Vector Icon Circles
    const avgKwh = data.totals?.avg_cons_kwh_100;
    const effStr = avgKwh != null
      ? (imp ? `${fmtNum(100 / (avgKwh / KM_PER_MILE), 2)} mi/kWh` : `${fmtNum(avgKwh, 1)} kWh/100`)
      : "–";
    const scoreStr = data.totals?.avg_score != null ? `${data.totals.avg_score}/100` : "–";
    const chStr = `${fmtNum(data.charging?.kwh || 0, 0)} kWh`;
    const cur = data.currency_symbol || "€";
    const lastTile = privacy
      ? ["tree", pal.a1, this._t("wr_co2_saved"), `${fmtNum(data.charging?.co2_saved_kg || 0, 0)} kg`, this._t("wr_trees_eq", { t: fmtNum(data.comparisons?.trees_equiv || 0, 0) })]
      : ["coin", pal.a3, this._t("wr_saved_ice"), `${fmtNum(data.charging?.ice_savings || 0, 0)} ${cur}`, imp ? this._t("wr_fuel_saved_gal", { g: fmtNum((data.charging?.ice_fuel_l || 0) / 3.785411784, 0) }) : this._t("wr_fuel_saved", { l: fmtNum(data.charging?.ice_fuel_l || 0, 0) })];

    const kpis = [
      ["leaf", pal.a1, this._t("avg_cons_lbl"), effStr, data.comparisons?.pct_vs_class_cons != null
        ? this._t(data.comparisons?.is_weather_adjusted ? "wr_vs_soll_short" : "wr_vs_class_short", {
            pct: `${data.comparisons.pct_vs_class_cons >= 0 ? "+" : ""}${Math.round(data.comparisons.pct_vs_class_cons)} %`,
          })
        : ""],
      ["trophy", pal.a3, this._t("wr_score_lbl"), scoreStr, data.comparisons?.friends_rank ? `#${data.comparisons.friends_rank.rank}/${data.comparisons.friends_rank.total}` : ""],
      ["bolt", pal.a2, this._t("tile_charge"), chStr, data.charging?.peak_kw > 0 ? `${this._t("wr_peak_short")} ${fmtNum(data.charging.peak_kw, 0)} kW` : ""],
      lastTile,
    ];

    y += isStory ? 96 : 74;
    const gap = 24;
    const cw = (W - pad * 2 - gap) / 2;
    const chH = isStory ? 248 : 196;

    kpis.forEach(([ico, tint, lbl, val, sub], idx) => {
      const col = idx % 2;
      const row = Math.floor(idx / 2);
      const x = pad + col * (cw + gap);
      const cy = y + row * (chH + gap);

      ctx.fillStyle = "rgba(255,255,255,0.12)";
      ctx.strokeStyle = "rgba(255,255,255,0.22)";
      ctx.lineWidth = 2;
      drawRoundRect(ctx, x, cy, cw, chH, 34);
      ctx.fill();
      ctx.stroke();

      // Tinted icon badge
      ctx.save();
      ctx.fillStyle = tint;
      ctx.globalAlpha = 0.24;
      ctx.beginPath();
      ctx.arc(x + 56, cy + 56, 30, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
      drawCanvasIcon(ctx, ico, x + 56, cy + 56, 32, tint);

      ctx.fillStyle = "rgba(255,255,255,0.78)";
      ctx.font = `700 22px ${fontFamily}`;
      ctx.fillText(String(lbl).slice(0, 20), x + 102, cy + 63);

      ctx.fillStyle = "#ffffff";
      ctx.font = `900 ${isStory ? 54 : 44}px ${fontFamily}`;
      ctx.fillText(String(val).slice(0, 14), x + 32, cy + (isStory ? 166 : 138));

      if (sub) {
        ctx.fillStyle = tint;
        ctx.font = `700 21px ${fontFamily}`;
        ctx.fillText(String(sub).slice(0, 26), x + 32, cy + (isStory ? 210 : 172));
      }
    });

    y += 2 * (chH + gap) + 12;

    // 7. Rich Bottom Visual Strip (Yearly: 12-Month Bars + Road Mix | Monthly: YTD Strip)
    const lang = this._lang ? this._lang() : "de";
    const mShort = getLocalizedMonths(lang, true);
    if (data.mode === "year" && Array.isArray(data.monthly_km) && data.monthly_km.some((v) => v > 0)) {
      const boxH = isStory ? 290 : 196;
      ctx.fillStyle = "rgba(0,0,0,0.22)";
      ctx.strokeStyle = "rgba(255,255,255,0.18)";
      drawRoundRect(ctx, pad, y, W - pad * 2, boxH, 34);
      ctx.fill();
      ctx.stroke();

      const maxKm = Math.max(1, ...data.monthly_km);
      const innerW = W - pad * 2 - 68;
      const bw = innerW / 12 - 12;
      const chartH = boxH - 96;
      data.monthly_km.forEach((km, i) => {
        const bh = Math.max(10, (km / maxKm) * chartH);
        const bx = pad + 34 + i * (innerW / 12) + 6;
        const by = y + 32 + (chartH - bh);
        const isBest = data.best_month?.month_idx === i;
        ctx.fillStyle = isBest ? pal.a1 : "rgba(255,255,255,0.28)";
        drawRoundRect(ctx, bx, by, bw, bh, 8);
        ctx.fill();
        ctx.fillStyle = isBest ? pal.a1 : "rgba(255,255,255,0.68)";
        ctx.font = `800 18px ${fontFamily}`;
        ctx.textAlign = "center";
        ctx.fillText((mShort[i] || "").slice(0, 1), bx + bw / 2, y + boxH - 28);
      });
      ctx.textAlign = "left";
      y += boxH + 22;

      // Road mix stacked bar (yearly story)
      const rm = data.road_mix || {};
      const rmSum = (rm.urban_pct || 0) + (rm.rural_pct || 0) + (rm.motorway_pct || 0);
      if (isStory && rmSum > 0) {
        const barW = W - pad * 2;
        const segs = [
          [rm.urban_pct || 0, pal.a1, this._t("wr_road_u")],
          [rm.rural_pct || 0, pal.a2, this._t("wr_road_r")],
          [rm.motorway_pct || 0, pal.a3, this._t("wr_road_m")],
        ];
        let sx = pad;
        segs.forEach(([pct, col]) => {
          if (pct <= 0) return;
          const sw = Math.max(16, (pct / 100) * barW - 4);
          ctx.fillStyle = col;
          drawRoundRect(ctx, sx, y, sw, 20, 10);
          ctx.fill();
          sx += sw + 6;
        });
        ctx.font = `700 22px ${fontFamily}`;
        let lx = pad;
        segs.forEach(([pct, col, name]) => {
          ctx.fillStyle = col;
          ctx.beginPath();
          ctx.arc(lx + 9, y + 48, 8, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = "rgba(255,255,255,0.88)";
          const txt = `${name} ${pct}%`;
          ctx.fillText(txt, lx + 26, y + 55);
          lx += ctx.measureText(txt).width + 62;
        });
      }
    } else if (data.mode === "month" && data.ytd && data.ytd.km > 0) {
      const boxH = isStory ? 196 : 150;
      ctx.fillStyle = "rgba(0,0,0,0.24)";
      ctx.strokeStyle = "rgba(255,255,255,0.20)";
      drawRoundRect(ctx, pad, y, W - pad * 2, boxH, 32);
      ctx.fill();
      ctx.stroke();

      const yDist = imp ? data.ytd.km / KM_PER_MILE : data.ytd.km;
      ctx.fillStyle = pal.a1;
      ctx.font = `800 22px ${fontFamily}`;
      ctx.fillText(this._t("wr_ytd_short", { y: data.ytd.year }), pad + 34, y + 48);
      ctx.fillStyle = "#ffffff";
      ctx.font = `900 ${isStory ? 44 : 38}px ${fontFamily}`;
      ctx.fillText(`${fmtNum(yDist, 0)} ${imp ? "mi" : "km"}  ·  ${fmtNum(data.ytd.charged_kwh || 0, 0)} kWh`, pad + 34, y + (isStory ? 114 : 98));
      ctx.fillStyle = "rgba(255,255,255,0.78)";
      ctx.font = `700 22px ${fontFamily}`;
      ctx.fillText(this._t("wr_m_ytd_share", { pct: data.ytd.share_of_year_km_pct || 0 }), pad + 34, y + (isStory ? 160 : 132));
    }

    // 8. Official EV Cockpit Brand Lockup Footer (matching brand/icon.png + brand/dark_logo.png)
    const logoSize = isStory ? 74 : 66;
    const ly = H - logoSize - (isStory ? 48 : 38);
    drawEvCockpitLogo(ctx, pad, ly, logoSize);

    const wtx = pad + logoSize + 20;
    ctx.textBaseline = "alphabetic";
    ctx.fillStyle = "#ffffff";
    ctx.font = `800 ${isStory ? 31 : 28}px ${fontFamily}`;
    ctx.fillText("EV Cockpit", wtx, ly + logoSize * 0.47);

    // Emerald dash + LOCAL EV TELEMETRY subtitle
    ctx.fillStyle = "#34e887";
    drawRoundRect(ctx, wtx, ly + logoSize * 0.67, 24, 4, 2);
    ctx.fill();
    ctx.fillStyle = "rgba(167, 243, 208, 0.90)";
    ctx.font = `700 ${isStory ? 14 : 13}px ${fontFamily}`;
    ctx.fillText("L O C A L   E V   T E L E M E T R Y", wtx + 34, ly + logoSize * 0.75);

    if (!privacy && data.charging?.top_cpo?.name) {
      ctx.textAlign = "right";
      ctx.fillStyle = pal.a3;
      ctx.font = `800 ${isStory ? 24 : 22}px ${fontFamily}`;
      ctx.fillText(`#1 ${data.charging.top_cpo.name}`, W - pad, ly + logoSize * 0.56);
      ctx.textAlign = "left";
    }
    return canvas;
  }

  _downloadWrappedPng() {
    if (!this._wrappedData) return;
    const canvas = this._renderWrappedCanvas(this._wrappedData, {
      aspect: this._wrappedAspect || "9:16",
      privacy: this._wrappedPrivacy !== false,
      palette: this._wrappedPosterPalette || "auto",
    });
    if (!canvas) return;
    canvas.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `ev-wrapped-${this._wrappedData.period || "summary"}.png`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
    }, "image/png");
  }

  async _nativeShareWrappedPng() {
    if (!this._wrappedData) return;
    const canvas = this._renderWrappedCanvas(this._wrappedData, {
      aspect: this._wrappedAspect || "9:16",
      privacy: this._wrappedPrivacy !== false,
      palette: this._wrappedPosterPalette || "auto",
    });
    if (!canvas) return;
    const blob = await new Promise((res) => canvas.toBlob(res, "image/png"));
    if (!blob) return;
    const file = new File([blob], `ev-wrapped-${this._wrappedData.period || "summary"}.png`, { type: "image/png" });
    if (navigator.canShare && navigator.canShare({ files: [file] })) {
      try {
        await navigator.share({ files: [file], title: `EV Wrapped ${this._wrappedData.period || ""}` });
        return;
      } catch {}
    }
    this._downloadWrappedPng();
  }
};
