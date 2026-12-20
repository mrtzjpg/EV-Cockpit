import test from "node:test";
import assert from "node:assert/strict";

import { buildMiniMapGrid, formatTileUrl, latLonToTileCoord } from "../src/helpers/mini_map.js";

test("latLonToTileCoord computes expected Web Mercator tiles", () => {
  const origin = latLonToTileCoord(0, 0, 2);
  assert.equal(origin.tx, 2);
  assert.equal(origin.ty, 2);
  assert.ok(Math.abs(origin.px) < 1e-6);
  assert.ok(Math.abs(origin.py) < 1e-6);

  const stuttgart = latLonToTileCoord(48.7758, 9.1829, 15);
  assert.equal(stuttgart.z, 15);
  assert.ok(stuttgart.tx > 17000 && stuttgart.tx < 17500);
  assert.ok(stuttgart.ty > 11000 && stuttgart.ty < 11500);
  assert.ok(stuttgart.px >= 0 && stuttgart.px < 256);
  assert.ok(stuttgart.py >= 0 && stuttgart.py < 256);

  const clamped = latLonToTileCoord(90, 200, 3);
  assert.ok(clamped.ty >= 0 && clamped.ty < 8);
  assert.ok(clamped.tx >= 0 && clamped.tx < 8);
});

test("formatTileUrl substitutes Esri, CARTO, and custom placeholders", () => {
  const esri = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}";
  assert.equal(
    formatTileUrl(esri, { z: 15, x: 17220, y: 11264 }),
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/15/11264/17220"
  );

  const carto = "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png";
  const u = formatTileUrl(carto, { z: 15, x: 1, y: 2, subdomains: "abcd", retina: true });
  assert.equal(u, "https://d.basemaps.cartocdn.com/light_all/15/1/2@2x.png");
});

test("buildMiniMapGrid builds 3x3 grid with wrapped longitude and center anchor", () => {
  const tileSpec = {
    url: "https://{s}.example.com/{z}/{x}/{y}.png",
    opts: { subdomains: "ab" },
  };
  const grid = buildMiniMapGrid(0, -179.99, tileSpec, { zoom: 4 });
  assert.equal(grid.tiles.length, 9);
  const centers = grid.tiles.filter((t) => t.isCenter);
  assert.equal(centers.length, 1);
  assert.equal(centers[0].dx, 0);
  assert.equal(centers[0].dy, 0);
  assert.ok(grid.anchorX >= 256 && grid.anchorX < 512);
  assert.ok(grid.anchorY >= 256 && grid.anchorY < 512);
  // x wraps modulo 16 at zoom 4
  assert.ok(grid.tiles.some((t) => t.x === 15));
  assert.ok(grid.tiles.every((t) => t.x >= 0 && t.x < 16 && t.y >= 0 && t.y < 16));
});
