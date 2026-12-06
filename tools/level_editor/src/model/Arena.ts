export const ARENA_COLS = 32;
export const ARENA_ROWS = 26;
export const ARENA_ROW_OFF = 3;
export const MAX_PLAYERS = 4;
export const MAX_PUPS = 2;
export const MAX_HAZARDS = 2;

export type CollisionType = 'COL_EMPTY' | 'COL_SOLID' | 'COL_ONEWAY' | 'COL_SPIKE' | 'COL_PORTAL' | 'COL_CRACKED';
export type TileGroup = 'empty' | 'solid' | 'oneway' | 'hazard' | 'torii' | 'deco';

export interface TileDef {
  char: string;
  id: string;
  name: string;
  pt0: number;
  col: CollisionType;
  pal: 0 | 1 | 2 | 3;
  group: TileGroup;
  mirror: string;
  hotkey?: string;
}

export const TILES: TileDef[] = [
  { char: '.',  id: 'empty',     name: 'Empty',         pt0: 0x00, col: 'COL_EMPTY',   pal: 0, group: 'empty',  mirror: '.', hotkey: '0' },
  { char: '#',  id: 'stone_top', name: 'Mossy Turf',    pt0: 0x10, col: 'COL_SOLID',   pal: 1, group: 'solid',  mirror: '#', hotkey: '1' },
  { char: '%',  id: 'stone',     name: 'Stone Brick',   pt0: 0x11, col: 'COL_SOLID',   pal: 1, group: 'solid',  mirror: '%', hotkey: '2' },
  { char: '=',  id: 'wood',      name: 'Timber Beam',   pt0: 0x12, col: 'COL_SOLID',   pal: 0, group: 'solid',  mirror: '=', hotkey: '3' },
  { char: '|',  id: 'pillar',    name: 'Steel Panel',   pt0: 0x16, col: 'COL_SOLID',   pal: 2, group: 'solid',  mirror: '|', hotkey: '4' },
  { char: '*',  id: 'cracked',   name: 'Cracked Block', pt0: 0x18, col: 'COL_CRACKED', pal: 1, group: 'solid',  mirror: '*', hotkey: '8' },
  { char: '-',  id: 'bridge',    name: '1-Way Bridge',  pt0: 0x13, col: 'COL_ONEWAY',  pal: 0, group: 'oneway', mirror: '-', hotkey: '5' },
  { char: '^',  id: 'spike_up',  name: 'Floor Spike',   pt0: 0x14, col: 'COL_SPIKE',   pal: 2, group: 'hazard', mirror: '^', hotkey: '6' },
  { char: 'v',  id: 'spike_dn',  name: 'Ceil Spike',    pt0: 0x15, col: 'COL_SPIKE',   pal: 2, group: 'hazard', mirror: 'v', hotkey: '7' },
  { char: 'O',  id: 'portal',    name: 'Warp Portal',   pt0: 0x17, col: 'COL_PORTAL',  pal: 2, group: 'deco',   mirror: 'O', hotkey: '9' },
  { char: 'L',  id: 'lantern',   name: 'Lantern',       pt0: 0x84, col: 'COL_EMPTY',  pal: 0, group: 'deco',   mirror: 'L' },
  { char: 'B',  id: 'bamboo',    name: 'Bamboo Stalk',  pt0: 0x85, col: 'COL_EMPTY',  pal: 1, group: 'deco',   mirror: 'B' },
  { char: 'F',  id: 'bamboo_lf', name: 'Grass Bush',    pt0: 0x86, col: 'COL_EMPTY',  pal: 1, group: 'deco',   mirror: 'F' },
  { char: 'W',  id: 'shoji',     name: 'Arched Window', pt0: 0x87, col: 'COL_EMPTY',  pal: 0, group: 'deco',   mirror: 'W' },
  { char: 'T',  id: 'torii_l',   name: 'Torii Left',    pt0: 0x80, col: 'COL_EMPTY',  pal: 0, group: 'torii',  mirror: 'R' },
  { char: 'M',  id: 'torii_m',   name: 'Torii Beam',    pt0: 0x81, col: 'COL_EMPTY',  pal: 0, group: 'torii',  mirror: 'M' },
  { char: 'R',  id: 'torii_r',   name: 'Torii Right',   pt0: 0x82, col: 'COL_EMPTY',  pal: 0, group: 'torii',  mirror: 'T' },
  { char: 'P',  id: 'torii_p',   name: 'Torii Pillar',  pt0: 0x83, col: 'COL_EMPTY',  pal: 0, group: 'torii',  mirror: 'P' },
  { char: '/',  id: 'roof_l',    name: 'Pagoda Left',   pt0: 0x88, col: 'COL_EMPTY',  pal: 0, group: 'torii',  mirror: '\\' },
  { char: '\\', id: 'roof_r',    name: 'Pagoda Right',  pt0: 0x89, col: 'COL_EMPTY',  pal: 0, group: 'torii',  mirror: '/' },
  { char: 'A',  id: 'mount',     name: 'Mountain Peak', pt0: 0x8A, col: 'COL_EMPTY',  pal: 1, group: 'deco',   mirror: 'A' },
];

export const TILE_BY_CHAR = new Map<string, TileDef>(TILES.map((t) => [t.char, t]));
export const TILE_BY_ID = new Map<string, TileDef>(TILES.map((t) => [t.id, t]));

export const PALETTE_LABELS: Record<number, { label: string; color: string }> = {
  0: { label: 'P0 Wood/Torii', color: '#cc3024' },
  1: { label: 'P1 Jade/Stone', color: '#44981c' },
  2: { label: 'P2 Steel/Spike', color: '#205cd4' },
  3: { label: 'P3 HUD Gold', color: '#e09c18' },
};

export interface PlayerSpawn {
  player: number;
  x: number;
  y: number;
}

export interface PowerupSpot {
  x: number;
  y: number;
}

export interface MovingHazard {
  x: number;
  y: number;
  vx: number;
  vy: number;
  min_x: number;
  max_x: number;
  min_y: number;
  max_y: number;
}

export interface ArenaData {
  schema_version: number;
  id: string;
  name: string;
  width: number;
  height: number;
  rows: string[];
  spawns: PlayerSpawn[];
  powerups: PowerupSpot[];
  hazards: MovingHazard[];
}

export interface AttrClash {
  attrBlockX: number;
  attrBlockY: number;
  palettes: number[];
  cells: Array<{ x: number; y: number; char: string; pal: number }>;
}

export function findAttrClashes(rows: string[]): AttrClash[] {
  const blocks = new Map<string, Array<{ x: number; y: number; char: string; pal: number }>>();
  for (let r = 0; r < rows.length; r++) {
    const sr = r + ARENA_ROW_OFF;
    const row = rows[r];
    for (let c = 0; c < row.length; c++) {
      const ch = row[c];
      if (ch === '.') continue;
      const def = TILE_BY_CHAR.get(ch);
      if (!def) continue;
      const bx = c >> 1;
      const by = sr >> 1;
      const key = `${bx},${by}`;
      if (!blocks.has(key)) blocks.set(key, []);
      blocks.get(key)!.push({ x: c, y: r, char: ch, pal: def.pal });
    }
  }

  const clashes: AttrClash[] = [];
  for (const [key, cells] of blocks.entries()) {
    const pals = Array.from(new Set(cells.map((c) => c.pal))).sort((a, b) => a - b);
    if (pals.length > 1) {
      const [bxStr, byStr] = key.split(',');
      clashes.push({
        attrBlockX: Number(bxStr),
        attrBlockY: Number(byStr),
        palettes: pals,
        cells,
      });
    }
  }
  return clashes;
}

export interface LocalValidation {
  ok: boolean;
  errors: string[];
  warnings: string[];
  clashes: AttrClash[];
  wrapMismatches: number;
}

export function validateArenaLocal(arena: ArenaData): LocalValidation {
  const errors: string[] = [];
  const warnings: string[] = [];

  if (!/^[a-z][a-z0-9_]{0,23}$/.test(arena.id)) {
    errors.push(`Invalid id '${arena.id}' (use lowercase letters, digits, underscores)`);
  }
  if (!arena.name || arena.name.trim().length === 0 || arena.name.trim().length > 16) {
    errors.push('Arena name must be 1..16 characters');
  } else if (arena.name.trim().length > 12) {
    warnings.push('Names longer than 12 characters will clip in Setup Menu');
  }

  if (arena.rows.length !== ARENA_ROWS || arena.rows.some((r) => r.length !== ARENA_COLS)) {
    errors.push(`Grid must be ${ARENA_COLS}x${ARENA_ROWS}`);
    return { ok: false, errors, warnings, clashes: [], wrapMismatches: 0 };
  }

  const clashes = findAttrClashes(arena.rows);
  for (const cl of clashes) {
    warnings.push(
      `Attr block (${cl.attrBlockX},${cl.attrBlockY}) mixes ${cl.palettes.map((p) => `P${p}`).join(' + ')}`
    );
  }

  let wrapMismatches = 0;
  for (let c = 0; c < ARENA_COLS; c++) {
    const topOpen = (TILE_BY_CHAR.get(arena.rows[0][c])?.col ?? 'COL_EMPTY') === 'COL_EMPTY';
    const botOpen = (TILE_BY_CHAR.get(arena.rows[ARENA_ROWS - 1][c])?.col ?? 'COL_EMPTY') === 'COL_EMPTY';
    if (topOpen !== botOpen) wrapMismatches++;
  }
  if (wrapMismatches > 0) {
    warnings.push(`Top/bottom wrap openings differ in ${wrapMismatches} column(s)`);
  }

  arena.spawns.forEach((sp, idx) => {
    if (sp.x < 0 || sp.x > ARENA_COLS - 2 || sp.y < 0 || sp.y > ARENA_ROWS - 2) {
      errors.push(`P${idx + 1} spawn (${sp.x},${sp.y}) out of safe bounds`);
      return;
    }
    for (let dy = 0; dy < 2; dy++) {
      for (let dx = 0; dx < 2; dx++) {
        const ch = arena.rows[sp.y + dy]?.[sp.x + dx] ?? '.';
        const col = TILE_BY_CHAR.get(ch)?.col;
        if (col === 'COL_SOLID' || col === 'COL_CRACKED' || col === 'COL_SPIKE') {
          errors.push(`P${idx + 1} spawn (${sp.x},${sp.y}) overlaps ${col} at (${sp.x + dx},${sp.y + dy})`);
          return;
        }
      }
    }
  });

  let portalCount = 0;
  arena.rows.forEach((r) => {
    for (let c = 0; c < r.length; c++) if (r[c] === 'O') portalCount++;
  });
  if (portalCount !== 0 && portalCount !== 2) {
    errors.push(`Warp Portals ('O') must come in pairs (0 or 2 tiles, found ${portalCount})`);
  }

  arena.powerups.forEach((p, idx) => {
    const ch = arena.rows[p.y]?.[p.x] ?? '.';
    const col = TILE_BY_CHAR.get(ch)?.col;
    if (col === 'COL_SOLID' || col === 'COL_CRACKED' || col === 'COL_SPIKE') {
      errors.push(`Powerup ${idx + 1} (${p.x},${p.y}) inside ${col}`);
    }
  });

  arena.hazards.forEach((h, idx) => {
    if (h.min_x > h.x || h.x > h.max_x || h.min_y > h.y || h.y > h.max_y) {
      errors.push(`Hazard ${idx + 1} start (${h.x},${h.y}) outside patrol bounds`);
    }
    if (h.vx === 0 && h.vy === 0) {
      warnings.push(`Hazard ${idx + 1} is stationary (vx=0, vy=0)`);
    }
  });

  return {
    ok: errors.length === 0,
    errors,
    warnings,
    clashes,
    wrapMismatches,
  };
}

export function mirrorChar(ch: string): string {
  return TILE_BY_CHAR.get(ch)?.mirror ?? ch;
}

export function createBlankArena(id: string, name: string): ArenaData {
  const rows: string[] = [];
  rows.push('################################');
  for (let r = 1; r < ARENA_ROWS - 1; r++) {
    rows.push('%..............................%');
  }
  rows.push('################################');
  // Add balanced starter ledges & platforms (strictly 2x2 attr aligned)
  const setSpan = (r: number, c0: number, s: string) => {
    rows[r] = rows[r].slice(0, c0) + s + rows[r].slice(c0 + s.length);
  };
  setSpan(6, 2, '------');
  setSpan(6, 24, '------');
  setSpan(12, 11, '==========');
  setSpan(18, 2, '######');
  setSpan(19, 2, '%%%%%%');
  setSpan(18, 24, '######');
  setSpan(19, 24, '%%%%%%');
  setSpan(22, 12, '--------');

  return {
    schema_version: 1,
    id,
    name: name.toUpperCase().slice(0, 12),
    width: ARENA_COLS,
    height: ARENA_ROWS,
    rows,
    spawns: [
      { player: 1, x: 3, y: 4 },
      { player: 2, x: 27, y: 4 },
      { player: 3, x: 3, y: 16 },
      { player: 4, x: 27, y: 16 },
    ],
    powerups: [
      { x: 15, y: 11 },
      { x: 15, y: 21 },
    ],
    hazards: [],
  };
}
