export const ARENA_COLS = 32;
export const ARENA_ROWS = 26;
export const ARENA_ROW_OFF = 3;
export const MAX_PLAYERS = 4;
export const MAX_PUPS = 2;
export const MAX_HAZARDS = 2;
export const MAX_BG_STAMPS = 64;

export type EditorMode = 'multiplayer' | 'adventure' | 'trials' | 'range';

export interface EditorModeDef {
  id: EditorMode;
  label: string;
  badge: string;
}

export const EDITOR_MODES: EditorModeDef[] = [
  { id: 'multiplayer', label: '⚔️ Multiplayer',   badge: 'MP' },
  { id: 'adventure',   label: '🗺️ Adventure (1P)', badge: 'ADV' },
  { id: 'trials',      label: '🎯 Trials',         badge: 'TRIAL' },
  { id: 'range',       label: '🏹 Shooting Range', badge: 'RANGE' },
];

export type BgThemeId = string;

export interface NesColorEntry {
  hex: string;
  rgb: string;
}

// Complete 54-color NES 2C02 PPU master palette (grouped into 4 luminance rows)
export const NES_MASTER_PALETTE: NesColorEntry[] = [
  // Row 0: Dark ($00..$0C, $0F)
  { hex: '0x00', rgb: '#666666' }, { hex: '0x01', rgb: '#142484' }, { hex: '0x02', rgb: '#241894' },
  { hex: '0x03', rgb: '#44009c' }, { hex: '0x04', rgb: '#700078' }, { hex: '0x05', rgb: '#8c0038' },
  { hex: '0x06', rgb: '#801008' }, { hex: '0x07', rgb: '#742408' }, { hex: '0x08', rgb: '#4c3800' },
  { hex: '0x09', rgb: '#1c541c' }, { hex: '0x0A', rgb: '#085418' }, { hex: '0x0B', rgb: '#005030' },
  { hex: '0x0C', rgb: '#004058' }, { hex: '0x0F', rgb: '#0a0a0e' },
  // Row 1: Medium ($10..$1C)
  { hex: '0x10', rgb: '#adadad' }, { hex: '0x11', rgb: '#205cd4' }, { hex: '0x12', rgb: '#3844e4' },
  { hex: '0x13', rgb: '#7428e0' }, { hex: '0x14', rgb: '#a818b4' }, { hex: '0x15', rgb: '#c81860' },
  { hex: '0x16', rgb: '#cc3024' }, { hex: '0x17', rgb: '#984c08' }, { hex: '0x18', rgb: '#887000' },
  { hex: '0x19', rgb: '#44981c' }, { hex: '0x1A', rgb: '#1ca844' }, { hex: '0x1B', rgb: '#009c58' },
  { hex: '0x1C', rgb: '#008088' }, { hex: '0x2D', rgb: '#4c4c4c' },
  // Row 2: Bright ($20..$2C)
  { hex: '0x20', rgb: '#eceeec' }, { hex: '0x21', rgb: '#40b0f8' }, { hex: '0x22', rgb: '#5c96fc' },
  { hex: '0x23', rgb: '#a474fc' }, { hex: '0x24', rgb: '#e864f4' }, { hex: '0x25', rgb: '#f860a8' },
  { hex: '0x26', rgb: '#f87460' }, { hex: '0x27', rgb: '#e09c18' }, { hex: '0x28', rgb: '#ccb818' },
  { hex: '0x29', rgb: '#88d430' }, { hex: '0x2A', rgb: '#50d868' }, { hex: '0x2B', rgb: '#40d8a0' },
  { hex: '0x2C', rgb: '#48d0d8' }, { hex: '0x3D', rgb: '#bcbcbc' },
  // Row 3: Pastel ($30..$3C)
  { hex: '0x30', rgb: '#fcfcfc' }, { hex: '0x31', rgb: '#a8dcfc' }, { hex: '0x32', rgb: '#bcccfc' },
  { hex: '0x33', rgb: '#d8bcfc' }, { hex: '0x34', rgb: '#f8b4fc' }, { hex: '0x35', rgb: '#fca8d4' },
  { hex: '0x36', rgb: '#fcbcb0' }, { hex: '0x37', rgb: '#f8e0b0' }, { hex: '0x38', rgb: '#f4eca0' },
  { hex: '0x39', rgb: '#d0f4a8' }, { hex: '0x3A', rgb: '#b0f4c4' }, { hex: '0x3B', rgb: '#acf4e0' },
  { hex: '0x3C', rgb: '#a8ecf8' },
];

export const NES_COLOR_BY_HEX = new Map<string, string>(
  NES_MASTER_PALETTE.map((c) => [c.hex.toUpperCase(), c.rgb])
);

export function nesHexToRgb(hex: string): string {
  return NES_COLOR_BY_HEX.get(hex.toUpperCase()) ?? '#0a0a0e';
}

export interface SkyPreset {
  id: string;
  name: string;
  rgb: string;
}

export const SKY_PRESETS: SkyPreset[] = [
  { id: '0x0F', name: 'Night Black',    rgb: '#0a0a0e' },
  { id: '0x01', name: 'Dusk Indigo',    rgb: '#142484' },
  { id: '0x02', name: 'Storm Twilight', rgb: '#241894' },
  { id: '0x06', name: 'Volcanic Red',   rgb: '#801008' },
  { id: '0x11', name: 'Winter / Mist',  rgb: '#205cd4' },
  { id: '0x12', name: 'Royal Twilight', rgb: '#3844e4' },
  { id: '0x22', name: 'Highland Sky',   rgb: '#5c96fc' },
  { id: '0x21', name: 'Spring / Sky',   rgb: '#40b0f8' },
];
export const SKY_BY_ID = new Map<string, SkyPreset>(SKY_PRESETS.map((s) => [s.id, s]));

export type TileRole = 'decor' | 'solid' | 'breakable' | 'oneway' | 'hazard' | 'slope_l' | 'slope_r' | 'ladder';
export type ElementRole = TileRole | 'bridge';

export const DEFAULT_ROLE_BOUNDS = [0x90, 0xa0, 0xb0, 0xb8, 0xc0, 0xc8];

export function slotToRole(slot: number, roleBounds?: number[]): TileRole {
  const b = roleBounds && roleBounds.length >= 6 ? roleBounds : DEFAULT_ROLE_BOUNDS;
  if (slot < 0x60) return 'decor';
  if (slot < b[0]) {
    if (b.length >= 7 && slot >= b[6]) return 'breakable';
    return 'solid';
  }
  if (slot < b[1]) return 'oneway';
  if (slot < b[2]) return 'hazard';
  if (slot < b[3]) return 'slope_l';
  if (slot < b[4]) return 'slope_r';
  if (slot < b[5]) return 'ladder';
  return 'decor';
}

export interface CustomElementDef {
  id: string;
  name: string;
  w: number;
  h: number;
  defaultPal: 0 | 1 | 2 | 3;
  role: ElementRole;
  parallax?: boolean;
  coreTarget?: string | null;
  /** [dx, dy, chrTileIdx] triples inside the w x h bounding box */
  cells: Array<[number, number, number]>;
}

export interface BgThemeDef {
  id: BgThemeId;
  name: string;
  chr0: number;
  defaultSky: string;
  hasScenery: boolean;
  custom?: boolean;
  palettes?: string[][];
  roleBounds?: number[];
  elements?: CustomElementDef[];
}

export const BG_THEMES: BgThemeDef[] = [
  { id: 'classic',    name: 'Classic Dojo (No Scenery)',     chr0: 0,  defaultSky: '0x0F', hasScenery: false },
  { id: 'japan',      name: 'Japan Lv1 (Sakura Countryside)',chr0: 14, defaultSky: '0x21', hasScenery: true },
  { id: 'lv2_bamboo', name: 'Japan Lv2 (Bamboo Hills)',      chr0: 46, defaultSky: '0x22', hasScenery: true },
  { id: 'lv3_shrine', name: 'Japan Lv3 (Mountain Shrine)',   chr0: 47, defaultSky: '0x11', hasScenery: true },
  { id: 'ice',        name: 'Ice (Frost Temple)',            chr0: 15, defaultSky: '0x11', hasScenery: true },
  { id: 'hell',       name: 'Hell (Volcanic Jigoku)',        chr0: 16, defaultSky: '0x06', hasScenery: true },
  { id: 'wartorn',    name: 'War-Torn (Iron Ruins)',         chr0: 17, defaultSky: '0x02', hasScenery: true },
  { id: 'sky',        name: 'Sky (Celestial Shrine)',        chr0: 18, defaultSky: '0x21', hasScenery: true },
];
export const THEME_BY_ID = new Map<BgThemeId, BgThemeDef>(BG_THEMES.map((t) => [t.id, t]));

export function syncBgThemes(nextThemes: BgThemeDef[]): void {
  BG_THEMES.length = 0;
  THEME_BY_ID.clear();
  for (const t of nextThemes) {
    BG_THEMES.push(t);
    THEME_BY_ID.set(t.id, t);
  }
}

export interface BgStampDef {
  id: string;
  name: string;
  w: number;
  h: number;
  defaultPal: 0 | 1 | 2 | 3;
  parallax: boolean;
  /** Non-empty [dx, dy] tile cells inside the w x h bounding box */
  cells: Array<[number, number]>;
}

const rectCells = (w: number, h: number): Array<[number, number]> => {
  const out: Array<[number, number]> = [];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) out.push([x, y]);
  return out;
};

export const BG_STAMPS: BgStampDef[] = [
  {
    id: 'fuji', name: 'Giant Mt. Fuji / Volcano', w: 22, h: 10, defaultPal: 2, parallax: false,
    cells: [
      [8, 14], [7, 15], [5, 17], [4, 18], [2, 20],
      [0, 22], [0, 22], [0, 22], [0, 22], [0, 22],
    ].flatMap(([c0, c1], r) =>
      Array.from({ length: c1 - c0 }, (_, i): [number, number] => [c0 + i, r])
    ),
  },
  {
    id: 'pagoda', name: '5-Story Pagoda', w: 4, h: 5, defaultPal: 0, parallax: false,
    cells: [[1,0],[2,0], ...rectCells(4, 4).map(([x, y]): [number, number] => [x, y + 1])],
  },
  { id: 'shrine',       name: 'Grand Shrine',     w: 6, h: 3, defaultPal: 0, parallax: false, cells: rectCells(6, 3) },
  {
    id: 'tree', name: 'Large Tree', w: 4, h: 4, defaultPal: 0, parallax: false,
    cells: [...rectCells(4, 3), [1,3], [2,3]],
  },
  { id: 'mountains',    name: 'Mountain Range',   w: 6, h: 2, defaultPal: 2, parallax: false, cells: rectCells(6, 2) },
  { id: 'cloud_lg',     name: 'Large Cloud',      w: 4, h: 2, defaultPal: 2, parallax: true,  cells: rectCells(4, 2) },
  { id: 'cloud_sm',     name: 'Small Cloud',      w: 2, h: 1, defaultPal: 2, parallax: true,  cells: [[0,0],[1,0]] },
  { id: 'village',      name: 'Distant Village',  w: 3, h: 2, defaultPal: 2, parallax: false, cells: rectCells(3, 2) },
  { id: 'bonsai',       name: 'Pine Bonsai',      w: 2, h: 2, defaultPal: 1, parallax: false, cells: rectCells(2, 2) },
  { id: 'lantern_tall', name: 'Stone Lantern',    w: 1, h: 2, defaultPal: 3, parallax: false, cells: [[0,0],[0,1]] },
  { id: 'fence',        name: 'Lattice Fence',    w: 2, h: 1, defaultPal: 3, parallax: false, cells: [[0,0],[1,0]] },
  { id: 'mist',         name: 'Horizon Mist',     w: 2, h: 1, defaultPal: 2, parallax: true,  cells: [[0,0],[1,0]] },
  { id: 'wisps',        name: 'Sky Wisps',        w: 2, h: 2, defaultPal: 2, parallax: true,  cells: [[0,0],[1,1]] },
];
export const STAMP_BY_ID = new Map<string, BgStampDef>(BG_STAMPS.map((s) => [s.id, s]));

export interface ResolvedStampInfo {
  id: string;
  stampKey: string;
  name: string;
  w: number;
  h: number;
  defaultPal: 0 | 1 | 2 | 3;
  parallax: boolean;
  isCustomElement: boolean;
  role: ElementRole;
  cells: Array<[number, number]>;
  /** For custom elements: [dx, dy, chrTileSlot] so per-tile collision/layering is exact */
  cellSlots?: Array<[number, number, number]>;
  roleBounds?: number[];
}

/** Look up either a built-in scenic stamp ('cloud_lg', 'tree', ...) or a custom tileset grouped element ('el:<id>'). */
export function getStampOrElement(stampKey: string, themeId?: BgThemeId): ResolvedStampInfo | null {
  if (!stampKey) return null;
  const builtin = STAMP_BY_ID.get(stampKey);
  if (builtin) {
    return {
      id: builtin.id,
      stampKey: builtin.id,
      name: builtin.name,
      w: builtin.w,
      h: builtin.h,
      defaultPal: builtin.defaultPal,
      parallax: builtin.parallax,
      isCustomElement: false,
      role: 'decor',
      cells: builtin.cells,
    };
  }
  const elId = stampKey.startsWith('el:') ? stampKey.slice(3) : stampKey;
  const findInTheme = (t: BgThemeDef | undefined): { el: CustomElementDef; rb?: number[] } | undefined => {
    const el = t?.elements?.find((e) => e.id === elId);
    return el ? { el, rb: t?.roleBounds } : undefined;
  };

  let hit = themeId ? findInTheme(THEME_BY_ID.get(themeId)) : undefined;
  if (!hit) {
    for (const t of BG_THEMES) {
      hit = findInTheme(t);
      if (hit) break;
    }
  }
  if (!hit) return null;
  const { el: found, rb } = hit;
  return {
    id: found.id,
    stampKey: `el:${found.id}`,
    name: found.name,
    w: found.w,
    h: found.h,
    defaultPal: found.defaultPal,
    parallax: false,
    isCustomElement: true,
    role: found.role || 'decor',
    cells: found.cells.map(([dx, dy]) => [dx, dy]),
    cellSlots: found.cells,
    roleBounds: rb,
  };
}

export function roleToCollisionChar(role: ElementRole): string | null {
  if (role === 'solid') return '#';
  if (role === 'breakable') return '*';
  if (role === 'oneway') return '-';
  if (role === 'hazard') return '^';
  return null;
}

export interface BgStampPlacement {
  stamp: string;
  x: number;
  y: number;
  pal: 0 | 1 | 2 | 3;
}

export type CollisionType = 'COL_EMPTY' | 'COL_SOLID' | 'COL_ONEWAY' | 'COL_SPIKE' | 'COL_PORTAL' | 'COL_CRACKED';
export type TileGroup = 'empty' | 'solid' | 'oneway' | 'hazard' | 'adventure' | 'torii' | 'deco';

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
  advOnly?: boolean;
  desc?: string;
}

export const TILES: TileDef[] = [
  { char: '.',  id: 'empty',     name: 'Empty',         pt0: 0x00, col: 'COL_EMPTY',   pal: 0, group: 'empty',  mirror: '.', hotkey: '0' },
  { char: '#',  id: 'stone_top', name: 'Mossy Turf',    pt0: 0x10, col: 'COL_SOLID',   pal: 1, group: 'solid',  mirror: '#', hotkey: '1' },
  { char: '%',  id: 'stone',     name: 'Stone Brick',   pt0: 0x11, col: 'COL_SOLID',   pal: 1, group: 'solid',  mirror: '%', hotkey: '2' },
  { char: '=',  id: 'wood',      name: 'Timber Beam',   pt0: 0x12, col: 'COL_SOLID',   pal: 0, group: 'solid',  mirror: '=', hotkey: '3' },
  { char: '|',  id: 'pillar',    name: 'Steel Panel',   pt0: 0x16, col: 'COL_SOLID',   pal: 2, group: 'solid',  mirror: '|', hotkey: '4' },
  { char: '*',  id: 'cracked',   name: 'Cracked Block', pt0: 0x18, col: 'COL_CRACKED', pal: 1, group: 'solid',  mirror: '*', hotkey: '8' },
  { char: '-',  id: 'bridge',    name: '1-Way Bridge',  pt0: 0x13, col: 'COL_ONEWAY',  pal: 0, group: 'oneway', mirror: '-', hotkey: '5' },
  { char: '^',  id: 'spike_up',   name: 'Floor Spike',   pt0: 0x14, col: 'COL_SPIKE',   pal: 2, group: 'hazard',    mirror: '^', hotkey: '6' },
  { char: 'v',  id: 'spike_dn',   name: 'Ceil Spike',    pt0: 0x15, col: 'COL_SPIKE',   pal: 2, group: 'hazard',    mirror: 'v', hotkey: '7' },
  { char: '<',  id: 'spike_l',    name: 'Left Spike',    pt0: 0x0B, col: 'COL_SPIKE',   pal: 2, group: 'hazard',    mirror: '>', advOnly: true, desc: 'Left-facing wall spike' },
  { char: '>',  id: 'spike_r',    name: 'Right Spike',   pt0: 0x0C, col: 'COL_SPIKE',   pal: 2, group: 'hazard',    mirror: '<', advOnly: true, desc: 'Right-facing wall spike' },
  { char: 'C',  id: 'crumble',    name: 'Brittle Block',   pt0: 0x0D, col: 'COL_SOLID',   pal: 1, group: 'adventure', mirror: 'C', advOnly: true, desc: 'Crumbles & disintegrates when walked on, then respawns' },
  { char: 'S',  id: 'spring',     name: 'Spring ↑ (16×16)', pt0: 0x0F, col: 'COL_EMPTY',  pal: 0, group: 'adventure', mirror: 'S', advOnly: true, desc: '16×16 Sonic bounce spring launching archer straight UP' },
  { char: '}',  id: 'spring_r',   name: 'Spring → (16×16)', pt0: 0x05, col: 'COL_EMPTY',  pal: 0, group: 'adventure', mirror: '{', advOnly: true, desc: '16×16 Sonic horizontal spring blasting archer RIGHT' },
  { char: '{',  id: 'spring_l',   name: 'Spring ← (16×16)', pt0: 0x07, col: 'COL_EMPTY',  pal: 0, group: 'adventure', mirror: '}', advOnly: true, desc: '16×16 Sonic horizontal spring blasting archer LEFT' },
  { char: 'I',  id: 'ice',        name: 'Slippery Ice',  pt0: 0x0E, col: 'COL_SOLID',   pal: 2, group: 'adventure', mirror: 'I', advOnly: true, desc: 'Low-friction icy floor' },
  { char: 'G',  id: 'sw_target',  name: 'Arrow Switch',  pt0: 0x8C, col: 'COL_SOLID',   pal: 3, group: 'adventure', mirror: 'G', advOnly: true, desc: 'Shoot with an arrow to open Locked Doors (D)' },
  { char: 'd',  id: 'drill_sw',   name: 'Drill Switch',  pt0: 0x8E, col: 'COL_SOLID',   pal: 0, group: 'adventure', mirror: 'd', advOnly: true, desc: 'Wall-embedded switch activated only by Drill Arrows' },
  { char: 'D',  id: 'locked_door',name: 'Locked Door',   pt0: 0x8D, col: 'COL_SOLID',   pal: 2, group: 'adventure', mirror: 'D', advOnly: true, desc: 'Solid gate opened by Arrow Switch (G) or Drill Switch (d)' },
  { char: 'O',  id: 'portal',     name: 'Warp Portal',   pt0: 0x17, col: 'COL_PORTAL',  pal: 2, group: 'deco',      mirror: 'O', hotkey: '9' },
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

export const MAX_ADV_ENEMIES = 32;
export const MAX_ADV_HAZARDS = 32;
export const MAX_ADV_PUPS = 16;

export type AdvEntityCategory = 'enemy' | 'hazard' | 'pickup';

export interface AdvEntityBrush {
  category: AdvEntityCategory;
  kind: number;
}

export interface AdvEntityCatalogItem {
  category: AdvEntityCategory;
  kind: number;
  label: string;
  desc: string;
  color: string;
}

export const ADV_ENEMY_CATALOG: AdvEntityCatalogItem[] = [
  { category: 'enemy', kind: 1, label: 'Wanyudo / Slime', desc: 'Ground patroller', color: '#f85149' },
  { category: 'enemy', kind: 2, label: 'Tengu / Bat', desc: 'Flying patroller', color: '#e040fb' },
  { category: 'enemy', kind: 3, label: 'Skeleton Archer', desc: 'Stationary shooter', color: '#ff9800' },
  { category: 'enemy', kind: 4, label: 'Running Ninja', desc: 'Fast patroller / jumper', color: '#ff1744' },
  { category: 'enemy', kind: 5, label: 'Ko-Raijin', desc: 'Lightning flyer', color: '#eab308' },
  { category: 'enemy', kind: 6, label: 'Shield Skeleton', desc: 'Armored patroller', color: '#94a3b8' },
  { category: 'enemy', kind: 7, label: 'Blue Ice Oni', desc: '32x32 miniboss (3 HP)', color: '#38bdf8' },
  { category: 'enemy', kind: 8, label: 'Wall Spider', desc: 'Wall-crawling web-spitter (Fire Web in Hell)', color: '#ef4444' },
];

export const ADV_HAZARD_CATALOG: AdvEntityCatalogItem[] = [
  { category: 'hazard', kind: 1, label: 'Moving Saw', desc: 'Horizontal saw (2-way or 1-way loop)', color: '#ff6d00' },
  { category: 'hazard', kind: 3, label: 'Vertical Saw', desc: 'Vertical saw (2-way or 1-way loop)', color: '#f59e0b' },
  { category: 'hazard', kind: 5, label: 'Elevator (V-Plat)', desc: 'Vertical rideable elevator platform', color: '#22c55e' },
  { category: 'hazard', kind: 4, label: 'Moving Plat (H-Plat)', desc: 'Horizontal rideable platform', color: '#14b8a6' },
  { category: 'hazard', kind: 2, label: 'Firebar', desc: 'Rotating flame bar', color: '#ff9100' },
  { category: 'hazard', kind: 6, label: 'Geyser', desc: 'Erupting ice/lava jet', color: '#38bdf8' },
];

export const ADV_PICKUP_CATALOG: AdvEntityCatalogItem[] = [
  { category: 'pickup', kind: 9, label: 'Heart', desc: 'Restores +1 HP', color: '#ff3366' },
  { category: 'pickup', kind: 1, label: 'Shield', desc: 'Blocks 1 hit', color: '#38bdf8' },
  { category: 'pickup', kind: 2, label: 'Wings', desc: 'Extra air jump', color: '#a78bfa' },
  { category: 'pickup', kind: 3, label: 'Bomb Arrow', desc: 'Explosive arrows', color: '#f97316' },
  { category: 'pickup', kind: 4, label: 'Drill Arrow', desc: 'Piercing drill arrows', color: '#eab308' },
  { category: 'pickup', kind: 5, label: 'Bolt Arrow', desc: 'Fast lightning arrows', color: '#22d3ee' },
  { category: 'pickup', kind: 6, label: 'Prism Arrow', desc: 'Bouncing laser arrows', color: '#e879f9' },
  { category: 'pickup', kind: 10, label: 'Dash Crystal', desc: 'Refreshes air dash', color: '#34d399' },
];

export const ADV_ENEMY_LABELS: Record<number, string> = Object.fromEntries(
  ADV_ENEMY_CATALOG.map((e) => [e.kind, e.label])
);
export const ADV_HAZARD_LABELS: Record<number, string> = Object.fromEntries(
  ADV_HAZARD_CATALOG.map((h) => [h.kind, h.label])
);
export const ADV_PICKUP_LABELS: Record<number, string> = Object.fromEntries(
  ADV_PICKUP_CATALOG.map((p) => [p.kind, p.label])
);

export function createAdvEnemy(kind: number, x: number, y: number, maxPx: number): AdvEnemy {
  const label = ADV_ENEMY_LABELS[kind] ?? `Enemy ${kind}`;
  if (kind === 3) {
    return { kind, label, x, y, vx: 0, minx: 0, maxx: 0, tmr: 46 };
  }
  const halfSpan = kind === 7 ? 56 : kind === 2 || kind === 5 ? 36 : kind === 4 ? 32 : 24;
  const minx = Math.max(8, x - halfSpan);
  const maxx = Math.min(Math.max(minx + 8, maxPx - 16), x + halfSpan);
  const vx = kind === 2 || kind === 5 ? 1 : -1;
  return { kind, label, x, y, vx, minx, maxx, tmr: 0 };
}

export function createAdvHazard(kind: number, x: number, y: number, maxPx: number, maxPy = 560): AdvHazard {
  if (kind === 2) {
    return { kind: 2, label: 'Firebar', x: 0, y, vx: 1, minx: x, maxx: 0, tmr: 0 };
  }
  if (kind === 6) {
    return { kind: 6, label: 'Geyser', x, y, vx: 0, minx: 5, maxx: 0, tmr: 0 };
  }
  if (kind === 5) {
    const miny = Math.max(24, y - 48);
    const maxy = Math.min(maxPy, Math.max(miny + 8, y + 48));
    return { kind: 5, label: 'V-Plat', x, y, vx: -1, minx: miny, maxx: maxy, tmr: 0 };
  }
  if (kind === 4) {
    const minx = Math.max(8, x - 48);
    const maxx = Math.min(Math.max(minx + 8, maxPx - 24), x + 48);
    return { kind: 4, label: 'H-Plat', x, y, vx: 1, minx, maxx, tmr: 0 };
  }
  if (kind === 3) {
    const miny = Math.max(24, y - 32);
    const maxy = Math.min(maxPy, Math.max(miny + 8, y + 32));
    return { kind: 3, label: 'V-Saw', x, y, vx: 1, minx: miny, maxx: maxy, tmr: 0 };
  }
  const minx = Math.max(8, x - 32);
  const maxx = Math.min(Math.max(minx + 8, maxPx - 16), x + 32);
  return { kind: 1, label: 'Saw', x, y, vx: 1, minx, maxx, tmr: 0 };
}

export function createAdvPickup(kind: number, x: number, y: number): AdvPickup {
  return { kind, label: ADV_PICKUP_LABELS[kind] ?? `Pickup ${kind}`, x, y };
}

export interface AdvEnemy {
  kind: number;
  label: string;
  x: number;
  y: number;
  vx: number;
  minx: number;
  maxx: number;
  tmr: number;
}

export interface AdvHazard {
  kind: number;
  label: string;
  x: number;
  y: number;
  vx: number;
  minx: number;
  maxx: number;
  /** Saws only: 0 = 2-way bounce patrol; >=1 = 1-way loop (disappears for (tmr-1)/30s then respawns at start). */
  tmr?: number;
}

export interface AdvPickup {
  kind: number;
  label: string;
  x: number;
  y: number;
}

export interface ArenaData {
  schema_version: number;
  id: string;
  name: string;
  width: number;
  height: number;
  mode?: EditorMode;
  stage_idx?: number;
  zone?: number;
  boss_name?: string;
  boss_col?: number;
  boss_floor_row?: number;
  has_portal?: boolean;
  checkpoint?: [number, number];
  checkpoint2?: [number, number];
  adv_enemies?: AdvEnemy[];
  adv_hazards?: AdvHazard[];
  adv_pickups?: AdvPickup[];
  has_override?: boolean;
  auto_scenery?: boolean;
  theme?: BgThemeId;
  sky?: string;
  bg_stamps?: BgStampPlacement[];
  rows: string[];
  spawns: PlayerSpawn[];
  powerups: PowerupSpot[];
  hazards: MovingHazard[];
}

export function getEffectiveTheme(arena: ArenaData): BgThemeId {
  return arena.theme ?? 'classic';
}

export function getEffectiveSkyRgb(arena: ArenaData): string {
  const theme = THEME_BY_ID.get(getEffectiveTheme(arena)) ?? BG_THEMES[0];
  const skyId = arena.sky ?? theme.defaultSky;
  return SKY_BY_ID.get(skyId)?.rgb ?? nesHexToRgb(skyId);
}

export interface AttrClash {
  attrBlockX: number;
  attrBlockY: number;
  palettes: number[];
  cells: Array<{ x: number; y: number; char: string; pal: number }>;
}

export function findAttrClashes(
  rows: string[],
  bgStamps?: BgStampPlacement[],
  themeId?: BgThemeId,
  checkpoints?: Array<[number, number] | undefined>
): AttrClash[] {
  const nrows = rows.length;
  const ncols = rows[0]?.length ?? ARENA_COLS;
  // Detect whether Bank-12 custom-biome auto-skinning (adv_skin_ice_b12) applies to RLE terrain
  const themeDef = themeId ? THEME_BY_ID.get(themeId) : undefined;
  const isCustomSkinTheme = Boolean(
    themeDef?.custom && themeDef.chr0 >= 48 && (themeDef.roleBounds?.[0] ?? 0) > 0x60
  );

  const fgCovered = new Set<string>();
  if (isCustomSkinTheme && bgStamps) {
    for (const st of bgStamps) {
      const sdef = getStampOrElement(st.stamp, themeId);
      if (!sdef || !sdef.isCustomElement || sdef.role === 'decor') continue;
      const entries: Array<[number, number, number]> = sdef.cellSlots
        ? sdef.cellSlots
        : sdef.cells.map(([dx, dy]) => [dx, dy, 0x60]);
      for (const [dx, dy, slot] of entries) {
        if (slot >= 0x60) fgCovered.add(`${st.x + dx},${st.y + dy}`);
      }
    }
  }
  let useB12Skin = false;
  if (isCustomSkinTheme) {
    outer: for (let r = 0; r < nrows; r++) {
      const row = rows[r];
      for (let c = 0; c < row.length; c++) {
        if (row[c] !== '.' && !fgCovered.has(`${c},${r}`)) {
          useB12Skin = true;
          break outer;
        }
      }
    }
  }

  // Exact Bank-12 custom-tileset RLE palette map (matches src/adv_stamps_b12.c adv_skin_ice_b12)
  const isSimpleTheme = Boolean(themeDef?.custom && themeDef.chr0 >= 58);
  const b12CharPal = (ch: string): number | null => {
    if (ch === 'S' || ch === '}' || ch === '{') return null; // 16x16 OAM Sprite springs — zero BG palette clash!
    if (isSimpleTheme) {
      if (ch === '#' || ch === '%' || ch === '=' || ch === '|' || ch === '*' || ch === '-' || ch === 'C') return 2;
      if (ch === 'O') return 1;
      if (ch === '^' || ch === 'v' || ch === '<' || ch === '>' || ch === 'I') return 0;
      return null;
    }
    if (ch === '#') return 1;
    if (ch === '%' || ch === '=' || ch === '|' || ch === '*') return 2;
    if (ch === '-') return 0;
    if (ch === '^' || ch === 'v' || ch === '<' || ch === '>') return 1;
    if (ch === 'C' || ch === 'I' || ch === 'O') return 0;
    return null; // Decor chars (L/W/T/M/R/P/B/F///\/A) are cleared to empty by Bank 12 Pass 1
  };
  const legacyExtraPal: Record<string, number> = {
    C: 1,
    I: 2,
    S: 3,
    '<': 2,
    '>': 2,
    G: 3,
    D: 2,
    d: 0,
  };

  // Track effective cell palette per (c, r) so foreground custom elements override placeholder '#'/'-'/'^' palette accurately
  const cellMap = new Map<string, { x: number; y: number; char: string; pal: number }>();

  for (let r = 0; r < nrows; r++) {
    const row = rows[r];
    for (let c = 0; c < row.length; c++) {
      const ch = row[c];
      if (ch === '.') continue;
      if (useB12Skin) {
        const pal = b12CharPal(ch);
        if (pal === null) continue;
        cellMap.set(`${c},${r}`, { x: c, y: r, char: ch, pal });
        // Bank-12 one-way bridges ('-') also stamp an underside tile (0xAE..0xB1) in row+1 if empty
        if (ch === '-' && r + 1 < nrows && (rows[r + 1]?.[c] ?? '.') === '.') {
          cellMap.set(`${c},${r + 1}`, { x: c, y: r + 1, char: 'bridge_under', pal: isSimpleTheme ? 2 : 0 });
        }
      } else {
        const def = TILE_BY_CHAR.get(ch);
        const pal = def ? def.pal : legacyExtraPal[ch];
        if (pal === undefined) continue;
        cellMap.set(`${c},${r}`, { x: c, y: r, char: ch, pal });
      }
    }
  }

  // Bank-12 Pass 4: Torii checkpoint gates (P3) at chk1 / chk2
  if (useB12Skin && checkpoints) {
    const toriiOffsets: Array<[number, number]> = [
      [0, 0], [1, 0], [2, 0],
      [0, 1], [2, 1],
      [0, 2], [2, 2],
    ];
    for (const chk of checkpoints) {
      if (!chk || chk[0] <= 0 || chk[1] < 34) continue;
      const cc = chk[0] >> 3;
      const fr = (chk[1] - 10) >> 3;
      if (cc < 1 || cc + 1 >= ncols || fr < 3 || fr >= nrows) continue;
      const c0 = cc - 1;
      const r0 = fr - 3;
      for (const [dx, dy] of toriiOffsets) {
        const key = `${c0 + dx},${r0 + dy}`;
        if (!cellMap.has(key)) {
          cellMap.set(key, { x: c0 + dx, y: r0 + dy, char: 'chk:torii', pal: 3 });
        }
      }
    }
  }

  if (bgStamps) {
    for (const st of bgStamps) {
      const sdef = getStampOrElement(st.stamp, themeId);
      if (!sdef) continue;
      const isBgDecor = sdef.isCustomElement && sdef.role === 'decor';
      const entries: Array<[number, number, number]> =
        sdef.isCustomElement && sdef.cellSlots
          ? sdef.cellSlots
          : sdef.cells.map(([dx, dy]) => [dx, dy, 0]);
      for (const [dx, dy, slot] of entries) {
        const c = st.x + dx;
        const r = st.y + dy;
        if (c < 0 || c >= ncols || r < 0 || r >= nrows) continue;
        const isFgCell = isBgDecor ? false : sdef.isCustomElement && slot >= 0x60;
        const key = `${c},${r}`;
        if (!isFgCell && cellMap.has(key)) continue;
        cellMap.set(key, { x: c, y: r, char: sdef.isCustomElement ? `el:${sdef.id}` : `bg:${sdef.id}`, pal: st.pal });
      }
    }
  }

  const blocks = new Map<string, Array<{ x: number; y: number; char: string; pal: number }>>();
  for (const cell of cellMap.values()) {
    const sr = cell.y + ARENA_ROW_OFF;
    const bx = cell.x >> 1;
    const by = sr >> 1;
    const key = `${bx},${by}`;
    if (!blocks.has(key)) blocks.set(key, []);
    blocks.get(key)!.push(cell);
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
  const cols = arena.rows[0]?.length ?? arena.width ?? ARENA_COLS;
  const nrows = arena.rows.length;
  const isAdv = arena.mode === 'adventure';

  if (isAdv) {
    if (nrows < 26 || arena.rows.some((r) => r.length !== cols)) {
      errors.push(`Adventure grid rows must all match width ${cols}`);
      return { ok: false, errors, warnings, clashes: [], wrapMismatches: 0 };
    }
    const clashes = findAttrClashes(arena.rows, arena.bg_stamps, arena.theme, [arena.checkpoint, arena.checkpoint2]);
    if (clashes.length > 0) {
      warnings.push(`${clashes.length} NES 2x2 attribute block(s) mix palettes (red boxes in 2×2 Attr view)`);
      const maxList = 12;
      for (const cl of clashes.slice(0, maxList)) {
        const col0 = cl.attrBlockX * 2;
        const row0 = cl.attrBlockY * 2 - ARENA_ROW_OFF;
        warnings.push(
          `Cols ${col0}-${col0 + 1}, rows ${row0}-${row0 + 1}: mixes ${cl.palettes.map((p) => `P${p}`).join(' + ')}`
        );
      }
      if (clashes.length > maxList) {
        warnings.push(`... and ${clashes.length - maxList} more clashing 2×2 blocks (click Validate for full list)`);
      }
    }
    return { ok: errors.length === 0, errors, warnings, clashes, wrapMismatches: 0 };
  }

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

  const stamps = arena.bg_stamps ?? [];
  if (stamps.length > MAX_BG_STAMPS) {
    errors.push(`Maximum ${MAX_BG_STAMPS} background stamps allowed (found ${stamps.length})`);
  }
  if (stamps.length > 0 && (arena.theme ?? 'classic') === 'classic') {
    warnings.push("Background stamps require a scenic theme (Japan/Ice/Hell/War-Torn/Sky); compiler will auto-use 'japan'");
  }

  const clashes = findAttrClashes(arena.rows, stamps, arena.theme);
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
