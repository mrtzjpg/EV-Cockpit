import { toIsoDate } from "./format.js";

export function buildSyntheticCurve(socStart, socEnd, avgKw, peakKw, type) {
  const s0 = Number.isFinite(socStart) ? Math.max(0, Math.min(98, Math.round(socStart))) : 20;
  const s1 = Number.isFinite(socEnd) ? Math.max(s0 + 2, Math.min(100, Math.round(socEnd))) : 80;
  const pKw = Math.max(1, peakKw || avgKw || (type === "DC" ? 120 : 11));
  const aKw = Math.max(1, avgKw || pKw * (type === "DC" ? 0.72 : 0.96));
  const steps = 8;
  const pts = [];

  for (let i = 0; i <= steps; i++) {
    const f = i / steps;
    const soc = Math.round(s0 + f * (s1 - s0));
    let kw = aKw;
    if (type === "DC") {
      if (f < 0.15) kw = pKw * (0.72 + (f / 0.15) * 0.28);
      else if (soc <= 42) kw = pKw;
      else if (soc <= 80) kw = pKw - ((soc - 42) / 38) * (pKw * 0.45);
      else kw = Math.max(18, pKw * 0.55 * (1 - ((soc - 80) / 25) * 0.72));
    } else {
      kw = soc > 94 ? Math.max(2.5, aKw * (1 - (soc - 94) * 0.1)) : aKw;
    }
    pts.push({ soc, kw: Math.round(kw * 10) / 10 });
  }
  return pts;
}

export function buildDemoData() {
  const now = new Date();
  const dayOffset = (n) => {
    const d = new Date(now);
    d.setDate(d.getDate() - n);
    return toIsoDate(d);
  };
  const tsOffset = (n) => Date.now() - n * 86400 * 1000;

  const charges = [
    {
      date: dayOffset(1), time: "18:20", ts: tsOffset(1), kwh: 38.4, cost: 18.82, type: "DC",
      location: "IONITY Leonberg", duration: 28, socStart: 18, socEnd: 68, peakKw: 134.2, avgKw: 82.3,
      curve: [
        { soc: 18, kw: 112 }, { soc: 24, kw: 134.2 }, { soc: 34, kw: 129.5 },
        { soc: 45, kw: 108.0 }, { soc: 56, kw: 86.4 }, { soc: 64, kw: 71.2 }, { soc: 68, kw: 64.0 },
      ],
      curveEstimated: false,
    },
    {
      date: dayOffset(4), time: "09:15", ts: tsOffset(4), kwh: 26.2, cost: 11.79, type: "AC",
      location: "SWLB Ludwigsburg", duration: 146, socStart: 42, socEnd: 76, peakKw: 11.0, avgKw: 10.8,
      curve: buildSyntheticCurve(42, 76, 10.8, 11.0, "AC"),
      curveEstimated: true,
    },
    {
      date: dayOffset(7), time: "17:40", ts: tsOffset(7), kwh: 44.8, cost: 23.30, type: "DC",
      location: "EWE Go Ditzingen", duration: 34, socStart: 22, socEnd: 80, peakKw: 128.0, avgKw: 79.1,
      curve: buildSyntheticCurve(22, 80, 79.1, 128.0, "DC"),
      curveEstimated: true,
    },
  ];

  const trips = [
    {
      date: dayOffset(0), time: "07:45", ts: tsOffset(0), km: 32.4, kwh: 5.5, consumption: 17.0, duration: 34,
      from: "Zuhause", to: "Ditzingen",
      track: [[48.8973, 9.1916], [48.8266, 9.0672]],
    },
    {
      date: dayOffset(1), time: "17:10", ts: tsOffset(1), km: 33.1, kwh: 5.9, consumption: 17.8, duration: 38,
      from: "Ditzingen", to: "Zuhause",
      track: [[48.8266, 9.0672], [48.8973, 9.1916]],
    },
    {
      date: dayOffset(3), time: "14:20", ts: tsOffset(3), km: 18.5, kwh: 3.0, consumption: 16.2, duration: 24,
      from: "Ludwigsburg", to: "Stuttgart",
      track: [[48.8973, 9.1916], [48.7758, 9.1829]],
    },
  ];

  return { charges, trips };
}
