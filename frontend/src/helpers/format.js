import { CURRENT_LOCALE } from "../locale.js";

export function escHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function toIsoDate(d) {
  const dt = d instanceof Date ? d : new Date(d);
  if (Number.isNaN(dt.getTime())) return "";
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
}

export function toHHMM(d) {
  const dt = d instanceof Date ? d : new Date(d);
  if (Number.isNaN(dt.getTime())) return "";
  return `${String(dt.getHours()).padStart(2, "0")}:${String(dt.getMinutes()).padStart(2, "0")}`;
}

export function toDDMM(d, locale = CURRENT_LOCALE) {
  const dt = d instanceof Date ? d : new Date(d);
  if (Number.isNaN(dt.getTime())) return "–";
  return dt.toLocaleDateString(locale || "en-US", { day: "2-digit", month: "2-digit" });
}

export function formatShortDate(iso, locale = CURRENT_LOCALE) {
  if (!iso) return "–";
  const dt = new Date(iso.length === 10 ? `${iso}T12:00:00` : iso);
  if (Number.isNaN(dt.getTime())) return String(iso);
  return dt.toLocaleDateString(locale || "en-US", { day: "2-digit", month: "2-digit" });
}

export function formatDeDate(iso, locale = CURRENT_LOCALE) {
  if (!iso) return "–";
  const dt = new Date(iso.length === 10 ? `${iso}T12:00:00` : iso);
  if (Number.isNaN(dt.getTime())) return String(iso);
  return dt.toLocaleDateString(locale || "en-US", { day: "2-digit", month: "2-digit", year: "2-digit" });
}

export function fmtNum(val, digits = 1, locale = CURRENT_LOCALE) {
  if (!Number.isFinite(val)) return "–";
  return val.toLocaleString(locale || "en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function parseHistoryTs(item) {
  const raw = item?.last_changed ?? item?.last_updated ?? item?.lu ?? item?.lc;
  if (typeof raw === "number") return raw > 1e12 ? raw : raw * 1000;
  if (typeof raw === "string") {
    const n = Number(raw);
    if (Number.isFinite(n)) return n > 1e12 ? n : n * 1000;
    const p = Date.parse(raw);
    if (Number.isFinite(p)) return p;
  }
  return NaN;
}

export async function copyTextToClipboard(text, anchorEl = null) {
  const str = String(text ?? "");
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(str);
      return true;
    }
  } catch {
    // Fall back to execCommand for HTTP LAN / WebView / top-layer dialog contexts.
  }

  const tryExecCopy = (host) => {
    if (!host || typeof document === "undefined") return false;
    const ta = document.createElement("textarea");
    ta.value = str;
    ta.setAttribute("readonly", "");
    ta.style.cssText =
      "position:fixed;top:0;left:0;width:2px;height:2px;opacity:0;pointer-events:none;font-size:16px;";
    try {
      host.appendChild(ta);
      ta.focus({ preventScroll: true });
      ta.select();
      ta.setSelectionRange(0, str.length);
      return Boolean(document.execCommand("copy"));
    } catch {
      return false;
    } finally {
      ta.remove();
    }
  };

  const dialogHost =
    anchorEl?.closest?.("dialog") ||
    anchorEl?.getRootNode?.()?.querySelector?.("dialog[open]") ||
    null;
  if (dialogHost && tryExecCopy(dialogHost)) return true;
  if (typeof document !== "undefined" && tryExecCopy(document.body)) return true;
  return false;
}
