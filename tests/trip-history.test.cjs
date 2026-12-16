/* node --test tests/trip-history.test.cjs */
const { test } = require("node:test");
const assert = require("node:assert/strict");

global.window = {};
global.HTMLElement = class {};
const elements = new Map();
global.customElements = { get: key => elements.get(key), define: (key, cls) => elements.set(key, cls) };
require("../custom_components/ev_cockpit/frontend/ev-hero-card.js");

const t = Date.parse("2026-12-14T10:22:35Z");
const first = { ts: t, duration: 20, km: 2, startKm: 100, endKm: 102 };
const next = { ts: t + 1306000, duration: 3, km: 3, startKm: 102, endKm: 105 };

function card() {
  const c = Object.create(elements.get("ev-hero-card").prototype);
  Object.assign(c, {
    _config: { show_demo_fallback: false }, _integrationCharges: [], _jsonCharges: [],
    _haCharges: [], _haOdoPts: [], _haSocPts: [], _haTrips: [],
  });
  c._integrationTrips = [c._normalizeTrip(first)];
  return c;
}

test("Renault #3: a stored 20-minute trip cannot hide the next 3 km", () => {
  const c = card();
  c._haOdoPts = [{ts: t - 3600000, val: 100}, {ts: t, val: 102}, {ts: t + 1513000, val: 105}];
  c._haSocPts = [{ts: t - 3600000, val: 80}, {ts: t + 1513000, val: 79}];
  c._haTrips = c._extractTripsFromHistory(c._haOdoPts, c._haSocPts);
  assert.equal(c._haTrips.length, 2);
  assert.equal(c._haTrips[0].ts - (t + 20 * 60000), 106000);
  c._rebuildMergedData();
  assert.deepEqual(c._trips.map(x => x.km), [3, 2]);
});

test("close start times must not consume another odometer interval in the first match pass", () => {
  const c = card();
  c._haOdoPts = [{ts: t}, {ts: t + 600000}];
  c._haSocPts = [{ts: t, val: 80}, {ts: t + 600000, val: 79}];
  c._haTrips = [{...next, ts: t + 300000}];
  c._rebuildMergedData();
  assert.equal(c._trips.length, 2);
});

test("retain the time fallback without odometer evidence and reject true duplicates", () => {
  const c = card();
  c._haTrips = [first, {...next, startKm: null, endKm: null}];
  c._rebuildMergedData();
  assert.equal(c._trips.length, 1);
});
