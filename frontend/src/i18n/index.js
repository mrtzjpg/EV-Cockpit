import de from "./de.js";
import en from "./en.js";
import fr from "./fr.js";
import es from "./es.js";
import pt from "./pt.js";
import { SETTINGS_I18N } from "./settings_i18n.js";
import { WRAPPED_I18N } from "./wrapped_i18n.js";
import { WHATS_NEW_UI } from "./whats_new.js";

export const I18N = {
  de: { ...de, ...SETTINGS_I18N.de, ...WRAPPED_I18N.de, ...WHATS_NEW_UI.de },
  en: { ...en, ...SETTINGS_I18N.en, ...WRAPPED_I18N.en, ...WHATS_NEW_UI.en },
  fr: { ...fr, ...SETTINGS_I18N.fr, ...WRAPPED_I18N.fr, ...WHATS_NEW_UI.fr },
  es: { ...es, ...SETTINGS_I18N.es, ...WRAPPED_I18N.es, ...WHATS_NEW_UI.es },
  pt: { ...pt, ...SETTINGS_I18N.pt, ...WRAPPED_I18N.pt, ...WHATS_NEW_UI.pt },
};

export function tr(lang, key, vars = null) {
  const dict = I18N[lang] || I18N.en;
  let out = dict[key] ?? I18N.en[key] ?? I18N.de[key] ?? key;
  if (vars && typeof out === "string") {
    for (const [k, v] of Object.entries(vars)) {
      out = out.replaceAll(`{${k}}`, String(v ?? ""));
    }
  }
  return out;
}
export function getLocalizedDaysShort(lang) {
  const map = {
    de: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"],
    en: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    fr: ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"],
    es: ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"],
    pt: ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"],
  };
  return map[lang] || map.en;
}
export function getLocalizedMonths(lang, short = false) {
  const full = {
    de: ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"],
    en: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    fr: ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"],
    es: ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"],
    pt: ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"],
  };
  const abbr = {
    de: ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"],
    en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    fr: ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Aoû", "Sep", "Oct", "Nov", "Déc"],
    es: ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"],
    pt: ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"],
  };
  const src = short ? abbr : full;
  return src[lang] || src.en;
}
export const DAYS_SHORT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
export const MONTHS_DE = getLocalizedMonths("de", false);
export const MONTHS_SHORT = getLocalizedMonths("de", true);
