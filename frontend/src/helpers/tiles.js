export const TILE_DEFS = [
  { id: "hero", labelKey: "tile_hero", label: "Vehicle & Status", icon: "mdi:car-electric", defaultSize: "4x2", defaultVisible: true, missingKey: "", missingHint: "" },
  { id: "battery", labelKey: "tile_battery", label: "Battery & Range", icon: "mdi:battery-charging", defaultSize: "2x2", defaultVisible: true, missingKey: "miss_battery", missingHint: "No SoC sensor" },
  { id: "consumption", labelKey: "tile_consumption", label: "Consumption", icon: "mdi:chart-areaspline", defaultSize: "2x1", defaultVisible: true, missingKey: "miss_consumption", missingHint: "No SoC / odometer sensor" },
  { id: "trips", labelKey: "tile_trips", label: "Trip Log", icon: "mdi:road-variant", defaultSize: "2x1", defaultVisible: true, missingKey: "miss_trips", missingHint: "No odometer" },
  { id: "climate", labelKey: "tile_climate", label: "Climate", icon: "mdi:fan", defaultSize: "2x1", defaultVisible: true, missingKey: "miss_climate", missingHint: "No climate entity" },
  { id: "charge", labelKey: "tile_charge", label: "Charging", icon: "mdi:calendar-clock", defaultSize: "2x1", defaultVisible: true, missingKey: "miss_charge", missingHint: "No charging sensor" },
  { id: "location", labelKey: "tile_location", label: "Location", icon: "mdi:map-marker-outline", defaultSize: "4x1", defaultVisible: true, missingKey: "miss_location", missingHint: "No GPS tracker" },
];

export const TILE_DEF_MAP = Object.fromEntries(TILE_DEFS.map((d) => [d.id, d]));

export const VALID_TILE_SIZES = new Set(["1x1", "2x1", "2x2", "4x1", "4x2"]);

export function migrateTileSize(rawSize, tileId) {
  if (VALID_TILE_SIZES.has(rawSize)) return rawSize;
  if (rawSize === "half") return "2x1";
  if (rawSize === "tall") return "2x2";
  if (rawSize === "full") return tileId === "hero" ? "4x2" : "4x1";
  return TILE_DEF_MAP[tileId]?.defaultSize || "2x1";
}

export function parseTileSpan(size, cols = 4) {
  switch (size) {
    case "4x2": return { cs: Math.min(4, cols), rs: 2 };
    case "4x1": return { cs: Math.min(4, cols), rs: 1 };
    case "2x2": return { cs: Math.min(2, cols), rs: 2 };
    case "2x1": return { cs: Math.min(2, cols), rs: 1 };
    case "1x1": return { cs: 1, rs: 1 };
    default:    return { cs: Math.min(2, cols), rs: 1 };
  }
}

export function getDefaultTiles(config = {}) {
  const showActions = config?.show_actions !== false;
  const showLocation = config?.show_location !== false;
  return TILE_DEFS.map((d) => ({
    id: d.id,
    size: d.defaultSize,
    visible:
      d.id === "climate" || d.id === "charge"
        ? showActions
        : d.id === "location"
        ? showLocation
        : d.defaultVisible,
  }));
}

export function normalizeTilesConfig(config = {}) {
  const raw = config?.tiles;
  if (!Array.isArray(raw) || !raw.length) {
    return getDefaultTiles(config);
  }
  const seen = new Set();
  const out = [];
  for (const item of raw) {
    const id = typeof item === "string" ? item : item?.id;
    const def = TILE_DEF_MAP[id];
    if (!def || seen.has(id)) continue;
    seen.add(id);
    const rawSize = typeof item === "object" && item ? item.size : def.defaultSize;
    const size = migrateTileSize(rawSize, id);
    const visible = typeof item === "object" && item ? item.visible !== false : true;
    out.push({ id, size, visible });
  }
  for (const def of TILE_DEFS) {
    if (!seen.has(def.id)) {
      out.push({ id: def.id, size: def.defaultSize, visible: def.defaultVisible });
    }
  }
  return out;
}

export function computeGridPlacement(tiles, cols = 4) {
  const occupied = [];
  const isFree = (r, c, rs, cs) => {
    for (let rr = r; rr < r + rs; rr++) {
      for (let cc = c; cc < c + cs; cc++) {
        if (occupied[rr]?.[cc]) return false;
      }
    }
    return true;
  };
  const mark = (r, c, rs, cs) => {
    for (let rr = r; rr < r + rs; rr++) {
      if (!occupied[rr]) occupied[rr] = [];
      for (let cc = c; cc < c + cs; cc++) {
        occupied[rr][cc] = true;
      }
    }
  };
  const placements = [];
  let maxRow = 0;
  for (const t of tiles) {
    if (!t.visible) continue;
    const { cs, rs } = parseTileSpan(t.size, cols);
    let placed = false;
    for (let r = 0; !placed; r++) {
      for (let c = 0; c <= cols - cs; c++) {
        if (isFree(r, c, rs, cs)) {
          mark(r, c, rs, cs);
          placements.push({ ...t, row: r + 1, col: c + 1, rowSpan: rs, colSpan: cs });
          if (r + rs > maxRow) maxRow = r + rs;
          placed = true;
          break;
        }
      }
    }
  }
  return { placements, rowCount: Math.max(1, maxRow) };
}
