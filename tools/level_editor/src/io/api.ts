import { ArenaData, BgThemeDef, ElementRole, TileRole } from '../model/Arena';

export interface ArenaListItem {
  id: string;
  name: string;
  index: number;
  hazards: number;
}

export interface AdventureLevelListItem {
  id: string;
  name: string;
  index: number;
  stage_idx: number;
  zone: number;
  width: number;
  height: number;
  layout: 'flat' | 'tall';
  theme: string;
  sky: string;
  boss: string;
  boss_col?: number;
  has_portal: boolean;
  has_override: boolean;
}

export async function fetchAdventureList(): Promise<AdventureLevelListItem[]> {
  const res = await fetch('/api/adventure/levels');
  const body = await res.json();
  if (!res.ok || !body.success) throw new Error(body.error || 'Failed to fetch adventure levels');
  return body.levels || [];
}

export async function fetchAdventureLevel(id: string): Promise<ArenaData> {
  const res = await fetch(`/api/adventure/level?id=${encodeURIComponent(id)}`);
  const body = await res.json();
  if (!res.ok || !body.success) throw new Error(body.error || `Failed to load adventure level ${id}`);
  return body.data;
}

export async function saveAdventureLevel(
  id: string,
  data: ArenaData
): Promise<{ success: boolean; id?: string; path?: string; error?: string }> {
  const res = await fetch('/api/adventure/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id, data }),
  });
  return await res.json();
}

export async function resetAdventureLevel(
  id: string
): Promise<{ success: boolean; id?: string; error?: string }> {
  const res = await fetch('/api/adventure/reset', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id }),
  });
  return await res.json();
}

export async function fetchArenaList(): Promise<{ arenas: ArenaListItem[]; order: string[] }> {
  const res = await fetch('/api/arenas');
  const body = await res.json();
  if (!res.ok || !body.success) throw new Error(body.error || 'Failed to fetch arena list');
  return { arenas: body.arenas || [], order: body.order || [] };
}

export async function fetchArenaData(id: string): Promise<ArenaData> {
  const res = await fetch(`/api/arena?id=${encodeURIComponent(id)}`);
  const body = await res.json();
  if (!res.ok || !body.success) throw new Error(body.error || `Failed to load arena ${id}`);
  return body.data;
}

export async function saveArenaToServer(
  data: ArenaData,
  previousId?: string | null
): Promise<{ success: boolean; id?: string; path?: string; order?: string[]; error?: string }> {
  const res = await fetch('/api/save-arena', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id: data.id, data, previousId: previousId ?? null }),
  });
  return await res.json();
}

export async function deleteArenaOnServer(
  id: string
): Promise<{ success: boolean; order?: string[]; error?: string }> {
  const res = await fetch('/api/delete-arena', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id }),
  });
  return await res.json();
}

export async function reorderArenasOnServer(
  order: string[]
): Promise<{ success: boolean; order?: string[]; error?: string }> {
  const res = await fetch('/api/reorder-arenas', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ order }),
  });
  return await res.json();
}

export async function validateArenaRemote(
  data: ArenaData,
  strict = false
): Promise<{ ok: boolean; errors: string[]; warnings: string[]; stats?: any; error?: string }> {
  const res = await fetch('/api/validate-arena', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data, strict }),
  });
  return await res.json();
}

export async function describeArenaRemote(
  data: ArenaData,
  format: 'markdown' | 'json' = 'markdown'
): Promise<{ success: boolean; output?: string; error?: string }> {
  const res = await fetch('/api/describe-arena', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data, format }),
  });
  return await res.json();
}

export async function compileRomRemote(): Promise<{
  success: boolean;
  log?: string;
  romPath?: string[];
  error?: string;
}> {
  const res = await fetch('/api/compile-rom', { method: 'POST' });
  return await res.json();
}

export async function runGameRemote(): Promise<{
  success: boolean;
  emulator?: string;
  message?: string;
  error?: string;
}> {
  const res = await fetch('/api/run-game', { method: 'POST' });
  return await res.json();
}

export interface ChrNamedTile {
  char: string;
  id: string;
  name: string;
  slot: number;
  pal: number;
  category: string;
}

export interface ChrCustomTile {
  id: string;
  name: string;
  theme: string;
  bank: number;
  size: number;
  tilesW?: number;
  tilesH?: number;
  slots: number[];
  pal: number;
  png: string;
}

export interface ChrBankData {
  theme: string;
  themeName: string;
  bank: number;
  isSprites: boolean;
  palettes: string[][];
  palettesNes: string[][];
  namedTiles: ChrNamedTile[];
  customTiles: ChrCustomTile[];
  tiles: string[];
  overriddenSlots: number[];
  emptySlots: number[];
}

export interface ChrBankCatalogItem {
  id: string;
  name: string;
  bank: number;
  group: string;
  isSprites: boolean;
}

export interface RepoAssetItem {
  path: string;
  name: string;
  group: string;
}

export interface TilesetAssignmentPayload {
  target: string;
  tilesW: number;
  tilesH: number;
  pal: number;
  pixels: number[][];
}

export interface TilesetElementPayload {
  id: string;
  name: string;
  w: number;
  h: number;
  pal: number;
  role: ElementRole;
  cellRoles?: TileRole[][];
  origCells?: [number, number, number][];
  coreTarget?: string;
  pixels: number[][];
}

export interface TilesetDraftSummary {
  id: string;
  name: string;
  updatedAt: string;
  step: number;
  currentIndex: number;
  totalBoxes: number;
  keptCount: number;
  skippedCount: number;
  sourceLabel: string;
}

export async function fetchTilesets(): Promise<{ themes: BgThemeDef[]; freeBanks: number[]; maxElementTiles?: number }> {
  const res = await fetch('/api/tilesets');
  const body = await res.json();
  if (!res.ok || !body.success) throw new Error(body.error || 'Failed to fetch tilesets');
  return { themes: body.themes || [], freeBanks: body.freeBanks || [], maxElementTiles: body.maxElementTiles };
}

export async function createTilesetRemote(payload: {
  id: string;
  name: string;
  baseTheme: string;
  sky: string;
  palettes: string[][];
  assignments?: TilesetAssignmentPayload[];
  elements?: TilesetElementPayload[];
}): Promise<{ success: boolean; tileset?: any; bank?: number; uniqueTilesUsed?: number; themes?: BgThemeDef[]; error?: string }> {
  const res = await fetch('/api/tilesets/create', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return await res.json();
}

export async function fetchTilesetDrafts(): Promise<TilesetDraftSummary[]> {
  const res = await fetch('/api/tilesets/drafts');
  const body = await res.json();
  if (!res.ok || !body.success) return [];
  return body.drafts || [];
}

export async function fetchTilesetDraft(id: string): Promise<{ success: boolean; draft?: any; fromSavedTileset?: boolean; error?: string }> {
  const res = await fetch(`/api/tilesets/draft?id=${encodeURIComponent(id)}`);
  return await res.json();
}

export async function saveTilesetDraft(draft: any): Promise<{ success: boolean; id?: string; updatedAt?: string; drafts?: TilesetDraftSummary[]; error?: string }> {
  const res = await fetch('/api/tilesets/draft/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(draft),
  });
  return await res.json();
}

export async function deleteTilesetDraft(id: string): Promise<{ success: boolean; deleted?: string; drafts?: TilesetDraftSummary[]; error?: string }> {
  const res = await fetch('/api/tilesets/draft/delete', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id }),
  });
  return await res.json();
}

export async function deleteTilesetRemote(
  id: string
): Promise<{ success: boolean; deleted?: string; themes?: BgThemeDef[]; error?: string }> {
  const res = await fetch('/api/tilesets/delete', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id }),
  });
  return await res.json();
}

export async function transferTilesetElements(payload: {
  targetTilesetId: string;
  sourceTilesetId?: string;
  sourceElementIds?: string[];
  mode?: 'move' | 'copy';
  remapPalette?: boolean;
  elements?: Array<{
    id?: string;
    name: string;
    w: number;
    h: number;
    pal: number | 'auto';
    localPal?: string[];
    role: string;
    cellRoles?: string[][];
    coreTarget?: string;
    pixels: number[][];
  }>;
}): Promise<{
  success: boolean;
  targetTilesetId?: string;
  sourceTilesetId?: string;
  movedIds?: string[];
  themes?: BgThemeDef[];
  error?: string;
}> {
  const res = await fetch('/api/tilesets/transfer-element', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return await res.json();
}

export async function setTilesetElementPalette(payload: {
  tilesetId: string;
  elementId: string;
  pal: number;
}): Promise<{ success: boolean; pal?: number; themes?: BgThemeDef[]; error?: string }> {
  const res = await fetch('/api/tilesets/set-element-pal', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return await res.json();
}

export async function copyTilesetPalettes(payload: {
  sourceTilesetId: string;
  targetTilesetId: string;
  sourcePalIdx?: number;
  targetPalIdx?: number;
  copySky?: boolean;
}): Promise<{ success: boolean; targetTilesetId?: string; themes?: BgThemeDef[]; error?: string }> {
  const res = await fetch('/api/tilesets/copy-palettes', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return await res.json();
}

export async function fetchChrBanks(): Promise<ChrBankCatalogItem[]> {
  const res = await fetch('/api/chr/banks');
  const body = await res.json();
  if (!res.ok || !body.success) throw new Error(body.error || 'Failed to fetch CHR banks');
  return body.banks || [];
}

export async function fetchRepoAssets(): Promise<RepoAssetItem[]> {
  const res = await fetch('/api/assets/list');
  const body = await res.json();
  if (!res.ok || !body.success) throw new Error(body.error || 'Failed to fetch repo assets');
  return body.assets || [];
}

export async function uploadReferenceAsset(
  filename: string,
  dataUrl: string
): Promise<{ success: boolean; path?: string; name?: string; error?: string }> {
  const res = await fetch('/api/assets/upload', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ filename, dataUrl }),
  });
  return await res.json();
}

export async function fetchChrBank(theme: string): Promise<ChrBankData> {
  const res = await fetch(`/api/chr/bank?theme=${encodeURIComponent(theme)}`);
  const body = await res.json();
  if (!res.ok || !body.success) throw new Error(body.error || `Failed to load CHR bank ${theme}`);
  return body;
}

export async function saveChrTile(payload: {
  theme: string;
  mode: 'overwrite' | 'create';
  size?: 8 | 16;
  tilesW?: number;
  tilesH?: number;
  slot?: number;
  slots?: number[] | 'auto';
  pixels: number[][];
  pal: number;
  name?: string;
}): Promise<{
  success: boolean;
  theme?: string;
  bank?: number;
  tilesW?: number;
  tilesH?: number;
  slots?: number[];
  png?: string;
  error?: string;
}> {
  const res = await fetch('/api/chr/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return await res.json();
}

export async function revertChrSlots(
  theme: string,
  slots: number[]
): Promise<{ success: boolean; reverted?: number[]; error?: string }> {
  const res = await fetch('/api/chr/revert', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ theme, slots }),
  });
  return await res.json();
}

export function downloadArenaJson(arena: ArenaData): void {
  const blob = new Blob([JSON.stringify(arena, null, 2) + '\n'], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${arena.id || 'arena'}.json`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export function promptUploadArenaJson(): Promise<ArenaData | null> {
  return new Promise((resolve) => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.json,application/json';
    input.onchange = () => {
      const file = input.files?.[0];
      if (!file) {
        resolve(null);
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        try {
          resolve(JSON.parse(String(reader.result)));
        } catch {
          resolve(null);
        }
      };
      reader.readAsText(file);
    };
    input.click();
  });
}
