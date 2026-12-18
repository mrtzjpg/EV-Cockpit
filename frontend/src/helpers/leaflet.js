import { KODCHASAN_CSS_URL, LEAFLET_JS_URL } from "../constants.js";

export let leafletLoadPromise = null;

export function loadLeaflet() {
  if (window.L && typeof window.L.map === "function") {
    return Promise.resolve(window.L);
  }
  if (leafletLoadPromise) return leafletLoadPromise;
  leafletLoadPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = LEAFLET_JS_URL;
    script.async = true;
    script.onload = () => (window.L ? resolve(window.L) : reject(new Error("Leaflet nicht geladen")));
    script.onerror = () => {
      leafletLoadPromise = null;
      reject(new Error("Leaflet Ladefehler"));
    };
    document.head.appendChild(script);
  });
  return leafletLoadPromise;
}

export function ensureKodchasanFont() {
  if (document.getElementById("ev-hero-font-kodchasan")) return;
  const link = document.createElement("link");
  link.id = "ev-hero-font-kodchasan";
  link.rel = "stylesheet";
  link.href = KODCHASAN_CSS_URL;
  document.head.appendChild(link);
}
