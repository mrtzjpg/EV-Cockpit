export let CURRENT_LOCALE = "de-DE";

export function setCurrentLocale(v) { CURRENT_LOCALE = v; }

export function resolveLangCode(config, hass, entry) {
  const raw =
    (config?.language && config.language !== "auto" ? config.language : "") ||
    hass?.language ||
    hass?.locale?.language ||
    entry?.system_units?.language ||
    (typeof navigator !== "undefined" ? navigator.language : "") ||
    "en";
  const code = String(raw).toLowerCase().split(/[-_]/)[0];
  return ["de", "en", "fr", "es", "pt"].includes(code) ? code : "en";
}

export function resolveLocale(lang, hass, currencyCode) {
  if (hass?.locale?.language && String(hass.locale.language).includes("-")) return hass.locale.language;
  if (lang === "de") return currencyCode === "CHF" ? "de-CH" : "de-DE";
  if (lang === "fr") return "fr-FR";
  if (lang === "es") return "es-ES";
  if (lang === "pt") return "pt-PT";
  return currencyCode === "GBP" ? "en-GB" : "en-US";
}
