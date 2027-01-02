import {
  ARENA_COLS,
  ARENA_ROW_OFF,
  ARENA_ROWS,
  AdvEnemy,
  AdvHazard,
  AdvPickup,
  ArenaData,
  BgStampPlacement,
  MAX_ADV_ENEMIES,
  MAX_ADV_HAZARDS,
  MAX_ADV_PUPS,
  MAX_BG_STAMPS,
  ResolvedStampInfo,
  getEffectiveTheme,
  getStampOrElement,
  roleToCollisionChar,
  slotToRole,
} from './Arena';

export interface BoxSelection {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface ClipboardRegion {
  w: number;
  h: number;
  rows: string[];
  stamps: BgStampPlacement[];
  advEnemies: AdvEnemy[];
  advHazards: AdvHazard[];
  advPickups: AdvPickup[];
}

export function normalizeBox(a: { x: number; y: number }, b: { x: number; y: number }): BoxSelection {
  return {
    x0: Math.min(a.x, b.x),
    y0: Math.min(a.y, b.y),
    x1: Math.max(a.x, b.x),
    y1: Math.max(a.y, b.y),
  };
}

export function getStampCollisionCells(sdef: ResolvedStampInfo | null): Array<[number, number, string]> {
  if (!sdef) return [];
  const cellCols: Array<[number, number, string]> = [];
  if (sdef.isCustomElement && sdef.cellSlots) {
    for (const [dx, dy, slot] of sdef.cellSlots) {
      const role = sdef.role === 'solid' ? 'solid' : slotToRole(slot, sdef.roleBounds);
      const ch = roleToCollisionChar(role);
      if (ch) cellCols.push([dx, dy, ch]);
    }
  } else if (sdef.isCustomElement) {
    const ch = roleToCollisionChar(sdef.role);
    if (ch) for (const [dx, dy] of sdef.cells) cellCols.push([dx, dy, ch]);
  }
  return cellCols;
}

export function getStampOccupiedCells(st: BgStampPlacement, sdef: ResolvedStampInfo | null): Array<[number, number]> {
  if (sdef && sdef.cells.length > 0) {
    return sdef.cells.map(([dx, dy]) => [st.x + dx, st.y + dy]);
  }
  const w = sdef?.w ?? 1;
  const h = sdef?.h ?? 1;
  const out: Array<[number, number]> = [];
  for (let dy = 0; dy < h; dy++) {
    for (let dx = 0; dx < w; dx++) out.push([st.x + dx, st.y + dy]);
  }
  return out;
}

export function isStampInBox(st: BgStampPlacement, sdef: ResolvedStampInfo | null, sel: BoxSelection): boolean {
  const w = sdef?.w ?? 1;
  const h = sdef?.h ?? 1;
  const cx = st.x + (w - 1) * 0.5;
  const cy = st.y + (h - 1) * 0.5;
  if (cx >= sel.x0 - 0.01 && cx <= sel.x1 + 0.01 && cy >= sel.y0 - 0.01 && cy <= sel.y1 + 0.01) {
    return true;
  }
  // Completely contained inside box
  if (st.x >= sel.x0 && st.x + w - 1 <= sel.x1 && st.y >= sel.y0 && st.y + h - 1 <= sel.y1) {
    return true;
  }
  return false;
}

export function isAdvEntityInBox(nesX: number, nesY: number, sel: BoxSelection): boolean {
  const tx = Math.floor((nesX + 4) / 8);
  const ty = Math.floor((nesY + 4) / 8) - ARENA_ROW_OFF;
  return tx >= sel.x0 && tx <= sel.x1 && ty >= sel.y0 && ty <= sel.y1;
}

/**
 * Tile a custom element / scenic stamp across a set of target cell coordinates `mask`,
 * anchored cleanly on `(originX, originY)` with stride `(sdef.w, sdef.h)`.
 */
export function stampRegionTiled(
  prev: ArenaData,
  stampId: string,
  pal: 0 | 1 | 2 | 3,
  mask: Set<string>,
  originX: number,
  originY: number,
  isAdvStage: boolean
): { next: ArenaData; placedCount: number } {
  if (mask.size === 0) return { next: prev, placedCount: 0 };
  const effTheme = getEffectiveTheme(prev);
  const sdef = getStampOrElement(stampId, effTheme);
  if (!sdef) return { next: prev, placedCount: 0 };

  const gridCols = prev.rows[0]?.length || ARENA_COLS;
  const gridRows = prev.rows.length || ARENA_ROWS;
  const sw = Math.max(1, sdef.w);
  const sh = Math.max(1, sdef.h);
  const newIsFg = Boolean(sdef.isCustomElement && sdef.role !== 'decor');
  const cellCols = getStampCollisionCells(sdef);

  let minX = gridCols;
  let maxX = -1;
  let minY = gridRows;
  let maxY = -1;
  for (const key of mask) {
    const [cxStr, cyStr] = key.split(',');
    const cx = Number(cxStr);
    const cy = Number(cyStr);
    if (cx < minX) minX = cx;
    if (cx > maxX) maxX = cx;
    if (cy < minY) minY = cy;
    if (cy > maxY) maxY = cy;
  }

  // Compute grid-aligned tile anchors covering `mask`
  const anchors: Array<[number, number]> = [];
  const startX = originX + Math.floor((minX - originX) / sw) * sw;
  const startY = originY + Math.floor((minY - originY) / sh) * sh;
  for (let ay = startY; ay <= maxY; ay += sh) {
    for (let ax = startX; ax <= maxX; ax += sw) {
      if (ax < 0 || ay < 0 || ax + sw > gridCols || ay + sh > gridRows) continue;
      // Require either all cells in mask (for clean interior fill) or anchor inside mask when mask is smaller than stamp
      const footprint = sdef.cells.length > 0 ? sdef.cells : [[0, 0] as [number, number]];
      let hits = 0;
      for (const [dx, dy] of footprint) {
        if (mask.has(`${ax + dx},${ay + dy}`)) hits++;
      }
      if (hits === footprint.length || (sw === 1 && sh === 1 && hits > 0)) {
        anchors.push([ax, ay]);
      }
    }
  }
  // Fallback when user clicked/selected a region smaller than a multi-tile stamp (e.g. 1-tall strip for a 2x2 tile)
  if (anchors.length === 0) {
    for (let ay = minY; ay <= maxY; ay += sh) {
      for (let ax = minX; ax <= maxX; ax += sw) {
        if (ax < 0 || ay < 0 || ax + sw > gridCols || ay + sh > gridRows) continue;
        if (mask.has(`${ax},${ay}`)) anchors.push([ax, ay]);
      }
    }
  }
  if (anchors.length === 0) return { next: prev, placedCount: 0 };

  const occupiedNew = new Set<string>();
  const originNew = new Set<string>();
  for (const [ax, ay] of anchors) {
    originNew.add(`${ax},${ay}`);
    if (sdef.cells.length > 0) {
      for (const [dx, dy] of sdef.cells) occupiedNew.add(`${ax + dx},${ay + dy}`);
    } else {
      for (let dy = 0; dy < sh; dy++) {
        for (let dx = 0; dx < sw; dx++) occupiedNew.add(`${ax + dx},${ay + dy}`);
      }
    }
  }

  const nextRows = prev.rows.map((r) => r.split(''));
  let rowsChanged = false;
  const cur: BgStampPlacement[] = [];
  for (const old of prev.bg_stamps ?? []) {
    const oldDef = getStampOrElement(old.stamp, effTheme);
    const oldIsFg = Boolean(oldDef && oldDef.isCustomElement && oldDef.role !== 'decor');
    const sameOrigin = originNew.has(`${old.x},${old.y}`);
    let overlaps = false;
    if (oldIsFg === newIsFg) {
      for (const [cx, cy] of getStampOccupiedCells(old, oldDef)) {
        if (occupiedNew.has(`${cx},${cy}`)) {
          overlaps = true;
          break;
        }
      }
    }
    if (sameOrigin || overlaps) {
      for (const [dx, dy, ch] of getStampCollisionCells(oldDef)) {
        const cx = old.x + dx;
        const cy = old.y + dy;
        if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows && nextRows[cy][cx] === ch) {
          nextRows[cy][cx] = '.';
          rowsChanged = true;
        }
      }
      continue;
    }
    cur.push(old);
  }

  let placedCount = 0;
  for (const [ax, ay] of anchors) {
    if (!isAdvStage && cur.length >= MAX_BG_STAMPS) break;
    cur.push({ stamp: stampId, x: ax, y: ay, pal });
    placedCount++;
    for (const [dx, dy, ch] of cellCols) {
      const cx = ax + dx;
      const cy = ay + dy;
      if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows) {
        nextRows[cy][cx] = ch;
        rowsChanged = true;
      }
    }
  }

  const nextTheme = prev.theme && prev.theme !== 'classic' ? prev.theme : 'japan';
  const nextSky = prev.sky ?? (nextTheme === 'japan' ? '0x21' : undefined);
  return {
    next: {
      ...prev,
      ...(rowsChanged ? { rows: nextRows.map((r) => r.join('')) } : {}),
      theme: nextTheme,
      ...(nextSky ? { sky: nextSky } : {}),
      bg_stamps: cur,
    },
    placedCount,
  };
}

/**
 * Flood-fill a contiguous region with ANY custom element or background stamp!
 */
export function fillBgStampInArena(
  prev: ArenaData,
  sx: number,
  sy: number,
  stampId: string,
  pal: 0 | 1 | 2 | 3,
  isAdvStage: boolean
): { next: ArenaData; placedCount: number } {
  const effTheme = getEffectiveTheme(prev);
  const sdef = getStampOrElement(stampId, effTheme);
  if (!sdef) return { next: prev, placedCount: 0 };

  const gridCols = prev.rows[0]?.length || ARENA_COLS;
  const gridRows = prev.rows.length || ARENA_ROWS;
  if (sx < 0 || sx >= gridCols || sy < 0 || sy >= gridRows) return { next: prev, placedCount: 0 };

  const newIsFg = Boolean(sdef.isCustomElement && sdef.role !== 'decor');

  // Build per-cell fill classification for this layer
  const fgStampAt = new Map<string, { stamp: string; pal: number }>();
  const bgStampAt = new Map<string, { stamp: string; pal: number }>();
  for (const st of prev.bg_stamps ?? []) {
    const def = getStampOrElement(st.stamp, effTheme);
    const isFg = Boolean(def && def.isCustomElement && def.role !== 'decor');
    const targetMap = isFg ? fgStampAt : bgStampAt;
    for (const [cx, cy] of getStampOccupiedCells(st, def)) {
      if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows) {
        targetMap.set(`${cx},${cy}`, { stamp: st.stamp, pal: st.pal });
      }
    }
  }

  const cellKey = (x: number, y: number): string => {
    const k = `${x},${y}`;
    const fg = fgStampAt.get(k);
    const bg = bgStampAt.get(k);
    const ch = prev.rows[y]?.[x] ?? '.';
    if (newIsFg) {
      if (fg) return `fg:${fg.stamp}:${fg.pal}`;
      if (ch !== '.') return `row:${ch}`;
      return 'empty';
    }
    if (bg) return `bg:${bg.stamp}:${bg.pal}`;
    if (fg || ch !== '.') return 'wall';
    return 'empty';
  };

  const targetKey = cellKey(sx, sy);
  const newKey = `${newIsFg ? 'fg' : 'bg'}:${stampId}:${pal}`;
  if (targetKey === newKey) return { next: prev, placedCount: 0 };

  const mask = new Set<string>();
  const queue: Array<[number, number]> = [[sx, sy]];
  mask.add(`${sx},${sy}`);
  while (queue.length > 0) {
    const [x, y] = queue.pop()!;
    const neighbors: Array<[number, number]> = [
      [x + 1, y],
      [x - 1, y],
      [x, y + 1],
      [x, y - 1],
    ];
    for (const [nx, ny] of neighbors) {
      if (nx < 0 || nx >= gridCols || ny < 0 || ny >= gridRows) continue;
      const nk = `${nx},${ny}`;
      if (mask.has(nk)) continue;
      if (cellKey(nx, ny) !== targetKey) continue;
      mask.add(nk);
      queue.push([nx, ny]);
    }
  }

  return stampRegionTiled(prev, stampId, pal, mask, sx, sy, isAdvStage);
}

/**
 * Rectangle-fill with ANY custom element or background stamp!
 */
export function paintBgRectInArena(
  prev: ArenaData,
  x0: number,
  y0: number,
  x1: number,
  y1: number,
  stampId: string,
  pal: 0 | 1 | 2 | 3,
  isAdvStage: boolean
): { next: ArenaData; placedCount: number } {
  const gridCols = prev.rows[0]?.length || ARENA_COLS;
  const gridRows = prev.rows.length || ARENA_ROWS;
  const minX = Math.max(0, Math.min(x0, x1));
  const maxX = Math.min(gridCols - 1, Math.max(x0, x1));
  const minY = Math.max(0, Math.min(y0, y1));
  const maxY = Math.min(gridRows - 1, Math.max(y0, y1));
  const mask = new Set<string>();
  for (let r = minY; r <= maxY; r++) {
    for (let c = minX; c <= maxX; c++) mask.add(`${c},${r}`);
  }
  return stampRegionTiled(prev, stampId, pal, mask, minX, minY, isAdvStage);
}

/**
 * Erase all terrain tiles, stamps/elements, and entities inside a BoxSelection.
 */
export function eraseBoxSelection(
  prev: ArenaData,
  sel: BoxSelection,
  isAdvStage: boolean
): { next: ArenaData; tiles: number; stamps: number; entities: number } {
  const effTheme = getEffectiveTheme(prev);
  const gridCols = prev.rows[0]?.length || ARENA_COLS;
  const gridRows = prev.rows.length || ARENA_ROWS;
  const x0 = Math.max(0, Math.min(gridCols - 1, sel.x0));
  const x1 = Math.max(0, Math.min(gridCols - 1, sel.x1));
  const y0 = Math.max(0, Math.min(gridRows - 1, sel.y0));
  const y1 = Math.max(0, Math.min(gridRows - 1, sel.y1));

  const grid = prev.rows.map((r) => r.split(''));
  let tiles = 0;
  for (let r = y0; r <= y1; r++) {
    for (let c = x0; c <= x1; c++) {
      if (grid[r][c] !== '.') {
        grid[r][c] = '.';
        tiles++;
      }
    }
  }

  const singleCell = x0 === x1 && y0 === y1;
  const keptStamps: BgStampPlacement[] = [];
  let removedStamps = 0;
  for (const st of prev.bg_stamps ?? []) {
    const sdef = getStampOrElement(st.stamp, effTheme);
    const hit =
      isStampInBox(st, sdef, { x0, y0, x1, y1 }) ||
      (singleCell && getStampOccupiedCells(st, sdef).some(([cx, cy]) => cx === x0 && cy === y0));
    if (hit) {
      removedStamps++;
      for (const [dx, dy, ch] of getStampCollisionCells(sdef)) {
        const cx = st.x + dx;
        const cy = st.y + dy;
        if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows && grid[cy][cx] === ch) {
          grid[cy][cx] = '.';
        }
      }
    } else {
      keptStamps.push(st);
    }
  }

  let removedEntities = 0;
  let advEnemies = prev.adv_enemies;
  let advHazards = prev.adv_hazards;
  let advPickups = prev.adv_pickups;
  let mpHazards = prev.hazards;

  if (isAdvStage) {
    const nextEn = (prev.adv_enemies ?? []).filter((en) => {
      const hit = isAdvEntityInBox(en.x, en.y, { x0, y0, x1, y1 });
      if (hit) removedEntities++;
      return !hit;
    });
    const nextHz = (prev.adv_hazards ?? []).filter((hz) => {
      const hx = hz.kind === 2 ? hz.minx : hz.x;
      const hit = isAdvEntityInBox(hx, hz.y, { x0, y0, x1, y1 });
      if (hit) removedEntities++;
      return !hit;
    });
    const nextPu = (prev.adv_pickups ?? []).filter((pu) => {
      const hit = isAdvEntityInBox(pu.x, pu.y, { x0, y0, x1, y1 });
      if (hit) removedEntities++;
      return !hit;
    });
    advEnemies = nextEn;
    advHazards = nextHz;
    advPickups = nextPu;
  } else {
    mpHazards = (prev.hazards ?? []).filter((h) => {
      const tx = Math.floor((h.x + 4) / 8);
      const ty = Math.floor((h.y + 4) / 8);
      const hit = tx >= x0 && tx <= x1 && ty >= y0 && ty <= y1;
      if (hit) removedEntities++;
      return !hit;
    });
  }

  return {
    next: {
      ...prev,
      rows: grid.map((r) => r.join('')),
      bg_stamps: keptStamps,
      ...(isAdvStage ? { adv_enemies: advEnemies, adv_hazards: advHazards, adv_pickups: advPickups } : { hazards: mpHazards }),
    },
    tiles,
    stamps: removedStamps,
    entities: removedEntities,
  };
}

function shiftEnemy(en: AdvEnemy, dxPx: number, dyPx: number, maxPx: number, maxPy: number): AdvEnemy {
  const minPy = ARENA_ROW_OFF * 8;
  const nx = Math.max(0, Math.min(maxPx, en.x + dxPx));
  const ny = Math.max(minPy, Math.min(maxPy, en.y + dyPx));
  if (en.kind === 2 && en.vx === 0 && en.maxx > en.minx) {
    const span = en.maxx - en.minx;
    const miny = Math.max(minPy, Math.min(maxPy - span, en.minx + dyPx));
    return { ...en, x: nx, y: ny, minx: miny, maxx: Math.min(maxPy, miny + span) };
  }
  if (en.maxx > en.minx) {
    const span = en.maxx - en.minx;
    const minx = Math.max(8, Math.min(Math.max(8, maxPx - span), en.minx + dxPx));
    return { ...en, x: nx, y: ny, minx, maxx: Math.min(maxPx, minx + span) };
  }
  return { ...en, x: nx, y: ny };
}

function shiftHazard(hz: AdvHazard, dxPx: number, dyPx: number, maxPx: number, maxPy: number): AdvHazard {
  const minPy = ARENA_ROW_OFF * 8;
  const ny = Math.max(minPy, Math.min(maxPy, hz.y + dyPx));
  if (hz.kind === 2) {
    return { ...hz, minx: Math.max(8, Math.min(maxPx, hz.minx + dxPx)), y: ny };
  }
  if (hz.kind === 6) {
    return { ...hz, x: Math.max(0, Math.min(maxPx, hz.x + dxPx)), y: ny };
  }
  const nx = Math.max(0, Math.min(maxPx, hz.x + dxPx));
  if (hz.kind === 3 || hz.kind === 5) {
    if (hz.maxx > hz.minx) {
      const span = hz.maxx - hz.minx;
      const miny = Math.max(minPy, Math.min(Math.max(minPy, maxPy - span), hz.minx + dyPx));
      return { ...hz, x: nx, y: ny, minx: miny, maxx: Math.min(maxPy, miny + span) };
    }
    return { ...hz, x: nx, y: ny };
  }
  if (hz.maxx > hz.minx) {
    const span = hz.maxx - hz.minx;
    const minx = Math.max(8, Math.min(Math.max(8, maxPx - span), hz.minx + dxPx));
    return { ...hz, x: nx, y: ny, minx, maxx: Math.min(maxPx, minx + span) };
  }
  return { ...hz, x: nx, y: ny };
}

/**
 * Move all terrain tiles, stamps/elements, and entities inside `sel` by `(dx, dy)` tiles!
 */
export function moveBoxSelection(
  prev: ArenaData,
  sel: BoxSelection,
  dx: number,
  dy: number,
  isAdvStage: boolean
): { next: ArenaData; nextSel: BoxSelection } {
  if (dx === 0 && dy === 0) return { next: prev, nextSel: sel };
  const effTheme = getEffectiveTheme(prev);
  const gridCols = prev.rows[0]?.length || ARENA_COLS;
  const gridRows = prev.rows.length || ARENA_ROWS;
  const maxPx = gridCols * 8 - 12;
  const maxPy = (gridRows + ARENA_ROW_OFF) * 8 - 8;

  const x0 = Math.max(0, Math.min(gridCols - 1, sel.x0));
  const x1 = Math.max(0, Math.min(gridCols - 1, sel.x1));
  const y0 = Math.max(0, Math.min(gridRows - 1, sel.y0));
  const y1 = Math.max(0, Math.min(gridRows - 1, sel.y1));

  // Clamp shift so the selection box stays inside the grid
  const cdx = Math.max(-x0, Math.min(gridCols - 1 - x1, dx));
  const cdy = Math.max(-y0, Math.min(gridRows - 1 - y1, dy));
  if (cdx === 0 && cdy === 0) return { next: prev, nextSel: sel };

  const grid = prev.rows.map((r) => r.split(''));

  // 1. Capture terrain chars inside box and clear source region
  const capturedTerrain: Array<[number, number, string]> = [];
  for (let r = y0; r <= y1; r++) {
    for (let c = x0; c <= x1; c++) {
      const ch = grid[r][c];
      if (ch !== '.') capturedTerrain.push([c, r, ch]);
      grid[r][c] = '.';
    }
  }

  // 2. Partition stamps into moving vs static
  const staticStamps: BgStampPlacement[] = [];
  const movingStamps: BgStampPlacement[] = [];
  for (const st of prev.bg_stamps ?? []) {
    const sdef = getStampOrElement(st.stamp, effTheme);
    if (isStampInBox(st, sdef, { x0, y0, x1, y1 })) {
      movingStamps.push(st);
      // Clear any leftover collision chars sticking outside box
      for (const [ox, oy, ch] of getStampCollisionCells(sdef)) {
        const cx = st.x + ox;
        const cy = st.y + oy;
        if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows && grid[cy][cx] === ch) {
          grid[cy][cx] = '.';
        }
      }
    } else {
      staticStamps.push(st);
    }
  }

  // 3. Write shifted terrain chars & collect destination cells of moved stamps
  const movedFgCells = new Set<string>();
  const movedBgCells = new Set<string>();
  const movedOrigins = new Set<string>();
  const shiftedStamps: BgStampPlacement[] = [];
  for (const st of movingStamps) {
    const sdef = getStampOrElement(st.stamp, effTheme);
    const nst: BgStampPlacement = { ...st, x: st.x + cdx, y: st.y + cdy };
    shiftedStamps.push(nst);
    movedOrigins.add(`${nst.x},${nst.y}`);
    const isFg = Boolean(sdef && sdef.isCustomElement && sdef.role !== 'decor');
    const targetSet = isFg ? movedFgCells : movedBgCells;
    for (const [cx, cy] of getStampOccupiedCells(nst, sdef)) {
      targetSet.add(`${cx},${cy}`);
    }
  }

  // Prune any static stamps overlapped by moved stamps on the same layer
  const keptStatic: BgStampPlacement[] = [];
  for (const st of staticStamps) {
    const sdef = getStampOrElement(st.stamp, effTheme);
    const isFg = Boolean(sdef && sdef.isCustomElement && sdef.role !== 'decor');
    const targetSet = isFg ? movedFgCells : movedBgCells;
    const sameOrigin = movedOrigins.has(`${st.x},${st.y}`);
    const overlaps = getStampOccupiedCells(st, sdef).some(([cx, cy]) => targetSet.has(`${cx},${cy}`));
    if (sameOrigin || overlaps) {
      for (const [ox, oy, ch] of getStampCollisionCells(sdef)) {
        const cx = st.x + ox;
        const cy = st.y + oy;
        if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows && grid[cy][cx] === ch) {
          grid[cy][cx] = '.';
        }
      }
      continue;
    }
    keptStatic.push(st);
  }

  for (const [c, r, ch] of capturedTerrain) {
    const nc = c + cdx;
    const nr = r + cdy;
    if (nc >= 0 && nc < gridCols && nr >= 0 && nr < gridRows) {
      grid[nr][nc] = ch;
    }
  }
  for (const st of shiftedStamps) {
    const sdef = getStampOrElement(st.stamp, effTheme);
    for (const [ox, oy, ch] of getStampCollisionCells(sdef)) {
      const cx = st.x + ox;
      const cy = st.y + oy;
      if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows) {
        grid[cy][cx] = ch;
      }
    }
  }

  // 4. Shift entities inside box
  const dxPx = cdx * 8;
  const dyPx = cdy * 8;
  const box = { x0, y0, x1, y1 };
  let advEnemies = prev.adv_enemies;
  let advHazards = prev.adv_hazards;
  let advPickups = prev.adv_pickups;
  let checkpoint = prev.checkpoint;
  let checkpoint2 = prev.checkpoint2;
  let spawns = prev.spawns;
  let powerups = prev.powerups;
  let mpHazards = prev.hazards;

  if (isAdvStage) {
    advEnemies = (prev.adv_enemies ?? []).map((en) =>
      isAdvEntityInBox(en.x, en.y, box) ? shiftEnemy(en, dxPx, dyPx, maxPx, maxPy) : en
    );
    advHazards = (prev.adv_hazards ?? []).map((hz) => {
      const hx = hz.kind === 2 ? hz.minx : hz.x;
      return isAdvEntityInBox(hx, hz.y, box) ? shiftHazard(hz, dxPx, dyPx, maxPx, maxPy) : hz;
    });
    advPickups = (prev.adv_pickups ?? []).map((pu) =>
      isAdvEntityInBox(pu.x, pu.y, box)
        ? {
            ...pu,
            x: Math.max(0, Math.min(maxPx, pu.x + dxPx)),
            y: Math.max(ARENA_ROW_OFF * 8, Math.min(maxPy, pu.y + dyPx)),
          }
        : pu
    );
    const shiftChk = (pt: [number, number] | undefined): [number, number] | undefined => {
      if (!pt || pt[0] <= 0) return pt;
      if (!isAdvEntityInBox(pt[0], pt[1], box)) return pt;
      return [
        Math.max(16, Math.min(maxPx, pt[0] + dxPx)),
        Math.max(ARENA_ROW_OFF * 8, Math.min(maxPy, pt[1] + dyPx)),
      ];
    };
    checkpoint = shiftChk(prev.checkpoint);
    checkpoint2 = shiftChk(prev.checkpoint2);
  } else {
    spawns = prev.spawns.map((sp) =>
      sp.x >= x0 && sp.x <= x1 && sp.y >= y0 && sp.y <= y1
        ? { ...sp, x: Math.max(0, Math.min(gridCols - 2, sp.x + cdx)), y: Math.max(0, Math.min(gridRows - 2, sp.y + cdy)) }
        : sp
    );
    powerups = prev.powerups.map((p) =>
      p.x >= x0 && p.x <= x1 && p.y >= y0 && p.y <= y1
        ? { x: Math.max(0, Math.min(gridCols - 1, p.x + cdx)), y: Math.max(0, Math.min(gridRows - 1, p.y + cdy)) }
        : p
    );
    mpHazards = prev.hazards.map((h) => {
      const tx = Math.floor((h.x + 4) / 8);
      const ty = Math.floor((h.y + 4) / 8);
      if (tx >= x0 && tx <= x1 && ty >= y0 && ty <= y1) {
        return {
          ...h,
          x: Math.max(0, Math.min(248, h.x + dxPx)),
          y: Math.max(0, Math.min(200, h.y + dyPx)),
          min_x: Math.max(0, Math.min(248, h.min_x + dxPx)),
          max_x: Math.max(0, Math.min(248, h.max_x + dxPx)),
          min_y: Math.max(0, Math.min(200, h.min_y + dyPx)),
          max_y: Math.max(0, Math.min(200, h.max_y + dyPx)),
        };
      }
      return h;
    });
  }

  return {
    next: {
      ...prev,
      rows: grid.map((r) => r.join('')),
      bg_stamps: [...keptStatic, ...shiftedStamps],
      ...(isAdvStage
        ? { adv_enemies: advEnemies, adv_hazards: advHazards, adv_pickups: advPickups, checkpoint, checkpoint2 }
        : { spawns, powerups, hazards: mpHazards }),
    },
    nextSel: { x0: x0 + cdx, y0: y0 + cdy, x1: x1 + cdx, y1: y1 + cdy },
  };
}

/**
 * Copy all terrain tiles, stamps/elements, and Adventure entities inside `sel` to a ClipboardRegion.
 */
export function copyBoxSelection(arena: ArenaData, sel: BoxSelection): ClipboardRegion {
  const effTheme = getEffectiveTheme(arena);
  const gridCols = arena.rows[0]?.length || ARENA_COLS;
  const gridRows = arena.rows.length || ARENA_ROWS;
  const x0 = Math.max(0, Math.min(gridCols - 1, sel.x0));
  const x1 = Math.max(0, Math.min(gridCols - 1, sel.x1));
  const y0 = Math.max(0, Math.min(gridRows - 1, sel.y0));
  const y1 = Math.max(0, Math.min(gridRows - 1, sel.y1));

  const rows: string[] = [];
  for (let r = y0; r <= y1; r++) {
    rows.push((arena.rows[r] ?? '').slice(x0, x1 + 1));
  }

  const box = { x0, y0, x1, y1 };
  const stamps = (arena.bg_stamps ?? [])
    .filter((st) => isStampInBox(st, getStampOrElement(st.stamp, effTheme), box))
    .map((st) => ({ ...st, x: st.x - x0, y: st.y - y0 }));

  const oxPx = x0 * 8;
  const oyPx = y0 * 8;
  const advEnemies = (arena.adv_enemies ?? [])
    .filter((en) => isAdvEntityInBox(en.x, en.y, box))
    .map((en) => ({
      ...en,
      x: en.x - oxPx,
      y: en.y - oyPx,
      minx: en.kind === 2 && en.vx === 0 ? en.minx - oyPx : en.maxx > en.minx ? en.minx - oxPx : en.minx,
      maxx: en.kind === 2 && en.vx === 0 ? en.maxx - oyPx : en.maxx > en.minx ? en.maxx - oxPx : en.maxx,
    }));

  const advHazards = (arena.adv_hazards ?? [])
    .filter((hz) => isAdvEntityInBox(hz.kind === 2 ? hz.minx : hz.x, hz.y, box))
    .map((hz) => {
      const isVert = hz.kind === 3 || hz.kind === 5;
      const isHoriz = hz.kind === 1 || hz.kind === 4;
      return {
        ...hz,
        x: hz.kind === 2 ? hz.x : hz.x - oxPx,
        y: hz.y - oyPx,
        minx:
          hz.kind === 6
            ? hz.minx
            : hz.kind === 2
            ? hz.minx - oxPx
            : isVert && hz.maxx > hz.minx
            ? hz.minx - oyPx
            : isHoriz && hz.maxx > hz.minx
            ? hz.minx - oxPx
            : hz.minx,
        maxx:
          isVert && hz.maxx > hz.minx
            ? hz.maxx - oyPx
            : isHoriz && hz.maxx > hz.minx
            ? hz.maxx - oxPx
            : hz.maxx,
      };
    });

  const advPickups = (arena.adv_pickups ?? [])
    .filter((pu) => isAdvEntityInBox(pu.x, pu.y, box))
    .map((pu) => ({ ...pu, x: pu.x - oxPx, y: pu.y - oyPx }));

  return {
    w: x1 - x0 + 1,
    h: y1 - y0 + 1,
    rows,
    stamps,
    advEnemies,
    advHazards,
    advPickups,
  };
}

/**
 * Paste a ClipboardRegion at `(destX, destY)` and return the updated ArenaData + new selection box.
 */
export function pasteClipboardAt(
  prev: ArenaData,
  clip: ClipboardRegion,
  destX: number,
  destY: number,
  isAdvStage: boolean
): { next: ArenaData; nextSel: BoxSelection } {
  const effTheme = getEffectiveTheme(prev);
  const gridCols = prev.rows[0]?.length || ARENA_COLS;
  const gridRows = prev.rows.length || ARENA_ROWS;
  const dx = Math.max(0, Math.min(gridCols - clip.w, destX));
  const dy = Math.max(0, Math.min(gridRows - clip.h, destY));
  const maxPx = gridCols * 8 - 12;
  const maxPy = (gridRows + ARENA_ROW_OFF) * 8 - 8;

  const grid = prev.rows.map((r) => r.split(''));
  for (let r = 0; r < clip.h; r++) {
    const line = clip.rows[r] ?? '';
    for (let c = 0; c < clip.w; c++) {
      const ch = line[c] ?? '.';
      if (ch !== '.' && dy + r < gridRows && dx + c < gridCols) {
        grid[dy + r][dx + c] = ch;
      }
    }
  }

  const newStamps: BgStampPlacement[] = clip.stamps.map((st) => ({
    ...st,
    x: st.x + dx,
    y: st.y + dy,
  }));

  const curStamps = [...(prev.bg_stamps ?? [])];
  for (const nst of newStamps) {
    if (!isAdvStage && curStamps.length >= MAX_BG_STAMPS) break;
    const ndef = getStampOrElement(nst.stamp, effTheme);
    const nIsFg = Boolean(ndef && ndef.isCustomElement && ndef.role !== 'decor');
    const nCells = new Set(getStampOccupiedCells(nst, ndef).map(([cx, cy]) => `${cx},${cy}`));
    for (let i = curStamps.length - 1; i >= 0; i--) {
      const old = curStamps[i];
      const odef = getStampOrElement(old.stamp, effTheme);
      const oIsFg = Boolean(odef && odef.isCustomElement && odef.role !== 'decor');
      if (old.x === nst.x && old.y === nst.y || (oIsFg === nIsFg && getStampOccupiedCells(old, odef).some(([cx, cy]) => nCells.has(`${cx},${cy}`)))) {
        curStamps.splice(i, 1);
      }
    }
    curStamps.push(nst);
    for (const [ox, oy, ch] of getStampCollisionCells(ndef)) {
      const cx = nst.x + ox;
      const cy = nst.y + oy;
      if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows) grid[cy][cx] = ch;
    }
  }

  const dxPx = dx * 8;
  const dyPx = dy * 8;
  const nextEnemies = [...(prev.adv_enemies ?? [])];
  const nextHazards = [...(prev.adv_hazards ?? [])];
  const nextPickups = [...(prev.adv_pickups ?? [])];

  if (isAdvStage) {
    for (const en of clip.advEnemies) {
      if (nextEnemies.length >= MAX_ADV_ENEMIES) break;
      nextEnemies.push(shiftEnemy(en, dxPx, dyPx, maxPx, maxPy));
    }
    for (const hz of clip.advHazards) {
      if (nextHazards.length >= MAX_ADV_HAZARDS) break;
      nextHazards.push(shiftHazard(hz, dxPx, dyPx, maxPx, maxPy));
    }
    for (const pu of clip.advPickups) {
      if (nextPickups.length >= MAX_ADV_PUPS) break;
      nextPickups.push({
        ...pu,
        x: Math.max(0, Math.min(maxPx, pu.x + dxPx)),
        y: Math.max(ARENA_ROW_OFF * 8, Math.min(maxPy, pu.y + dyPx)),
      });
    }
  }

  return {
    next: {
      ...prev,
      rows: grid.map((r) => r.join('')),
      bg_stamps: curStamps,
      ...(isAdvStage ? { adv_enemies: nextEnemies, adv_hazards: nextHazards, adv_pickups: nextPickups } : {}),
    },
    nextSel: { x0: dx, y0: dy, x1: dx + clip.w - 1, y1: dy + clip.h - 1 },
  };
}
