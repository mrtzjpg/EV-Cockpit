// Pure Web Mercator slippy-map tile helper for the Location tile mini-map snippet.
const TILE_SIZE = 256;
const MAX_LAT = 85.05112878;

export function latLonToTileCoord(lat, lon, zoom = 15) {
  const z = Math.max(0, Math.min(19, Math.floor(Number(zoom) || 15)));
  const n = 2 ** z;
  const clampedLat = Math.max(-MAX_LAT, Math.min(MAX_LAT, Number(lat)));
  const normLon = ((((Number(lon) + 180) % 360) + 360) % 360) - 180;
  const xFloat = ((normLon + 180) / 360) * n;
  const latRad = (clampedLat * Math.PI) / 180;
  const yFloat = ((1 - Math.log(Math.tan(latRad) + 1 / Math.cos(latRad)) / Math.PI) / 2) * n;

  const tx = Math.max(0, Math.min(n - 1, Math.floor(xFloat)));
  const ty = Math.max(0, Math.min(n - 1, Math.floor(yFloat)));
  const px = (xFloat - tx) * TILE_SIZE;
  const py = (yFloat - ty) * TILE_SIZE;
  return { z, tx, ty, px, py };
}

export function formatTileUrl(template, { z, x, y, subdomains = "abcd", retina = false }) {
  const subs = String(subdomains || "abcd");
  const s = subs.length ? subs[Math.abs(x + y) % subs.length] : "a";
  return String(template || "")
    .replace("{s}", s)
    .replace("{z}", String(z))
    .replace("{x}", String(x))
    .replace("{y}", String(y))
    .replace("{r}", retina ? "@2x" : "");
}

export function buildMiniMapGrid(lat, lon, tileSpec, { zoom = 15, retina = false } = {}) {
  const coord = latLonToTileCoord(lat, lon, zoom);
  const n = 2 ** coord.z;
  const template = tileSpec?.url || "";
  const subdomains = tileSpec?.opts?.subdomains || "abcd";
  const tiles = [];

  for (let dy = -1; dy <= 1; dy += 1) {
    for (let dx = -1; dx <= 1; dx += 1) {
      const x = ((coord.tx + dx) % n + n) % n;
      const y = Math.max(0, Math.min(n - 1, coord.ty + dy));
      tiles.push({
        dx,
        dy,
        x,
        y,
        isCenter: dx === 0 && dy === 0,
        url: formatTileUrl(template, { z: coord.z, x, y, subdomains, retina }),
      });
    }
  }

  return {
    z: coord.z,
    tx: coord.tx,
    ty: coord.ty,
    anchorX: TILE_SIZE + coord.px,
    anchorY: TILE_SIZE + coord.py,
    tiles,
  };
}
