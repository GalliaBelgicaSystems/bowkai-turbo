import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  BG_THEMES,
  BgThemeDef,
  ElementRole,
  NES_MASTER_PALETTE,
  TileRole,
  nesHexToRgb,
} from '../model/Arena';
import {
  RepoAssetItem,
  TilesetDraftSummary,
  TilesetElementPayload,
  createTilesetRemote,
  deleteTilesetDraft,
  deleteTilesetRemote,
  fetchRepoAssets,
  fetchTilesetDraft,
  fetchTilesetDrafts,
  fetchTilesets,
  saveTilesetDraft,
  transferTilesetElements,
  uploadReferenceAsset,
} from '../io/api';
import {
  DetectedRect,
  InternalGridResult,
  SheetDetectResult,
  buildGridStrippedCanvas,
  detectInternalGridLines,
  detectSheetRegions,
} from '../utils/gridDetect';
import {
  QuantMethod,
  ShiftFillMode,
  computeIndexRemap,
  countPixelIndices,
  countUniqueChrTiles,
  minimizeGlobalPalettes,
  nesHexToRgbTuple,
  normalizeNesHex,
  rgbLuma,
  shiftPixelGrid,
  extractClosestElementPalette,
  quantizeCanvasToGrid,
  remapPixels,
} from '../utils/nesColor';

interface TilesetCreatorWizardProps {
  onClose: () => void;
  onCreated: (newThemeId: string, updatedThemes: BgThemeDef[]) => void;
  onThemesChanged: (updatedThemes: BgThemeDef[]) => void;
  /** Optional custom tileset ID to auto-load immediately for re-editing */
  initialTilesetId?: string | null;
  /** Optional grouped element ID (e.g. 'brick_wall') to jump straight to on Step 2 */
  initialElementId?: string | null;
}

type ItemStatus = 'pending' | 'kept' | 'skipped';
type PaintTool = 'pencil' | 'eraser' | 'fill' | 'eyedropper' | 'role' | 'stamp';

interface TileStampClipboard {
  name: string;
  tilesW: number;
  tilesH: number;
  pixels: number[][];
  localPal: string[];
  cellRoles?: TileRole[][];
}

const STAMP_CLIPBOARD_KEY = 'bowkai_tileset_stamp_v1';

function readStoredStamp(): TileStampClipboard | null {
  try {
    const raw = window.localStorage.getItem(STAMP_CLIPBOARD_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || !Array.isArray(parsed.pixels) || parsed.pixels.length === 0) return null;
    return parsed as TileStampClipboard;
  } catch {
    return null;
  }
}

interface SourceSheet {
  id: string;
  label: string;
  assetPath: string;
  dataUrl: string;
  img: HTMLImageElement;
  detect: SheetDetectResult;
}

interface WalkthroughItem {
  uid: string;
  /** Original element ID when loaded from a saved custom tileset (preserved on save so existing level stamps never break!) */
  origId?: string;
  /** Original [dx, dy, slot] cells when loaded from a saved custom tileset (for in-place CHR slot preservation) */
  origCells?: [number, number, number][];
  /** Which loaded SourceSheet this box belongs to (empty string if loaded from a saved CHR tileset) */
  sheetId: string;
  name: string;
  crop: DetectedRect;
  tilesW: number;
  tilesH: number;
  role: ElementRole;
  /** Optional per-8x8-tile role overrides (tilesH rows x tilesW cols) */
  cellRoles?: TileRole[][];
  coreTarget: string;
  status: ItemStatus;
  /** Per-element closest 4 NES hex colors [sky, c1, c2, c3] */
  localPal: string[];
  /** Assigned global subpalette index (0..palettes.length-1; 0..3 required when saving to NES ROM) */
  globalPalIdx: number;
  /** True when user explicitly assigned/locked a global subpalette in Step 2 */
  pinnedGlobalPal?: boolean;
  /** Whether Step 3 remaps localPal -> globalPal non-destructively */
  useAutoRemap: boolean;
  method: QuantMethod;
  stripGrid: boolean;
  /** (tilesH*8) x (tilesW*8) 2-bit pixel grid (values 0..3) */
  pixels: number[][];
  initialized: boolean;
  edited: boolean;
}

const DEFAULT_PALETTES: string[][] = [
  ['0x21', '0x07', '0x16', '0x37'],
  ['0x21', '0x0A', '0x19', '0x20'],
  ['0x21', '0x01', '0x11', '0x30'],
  ['0x21', '0x0F', '0x27', '0x30'],
];

const CORE_TILE_OPTIONS: Array<{ value: string; label: string }> = [
  { value: '', label: 'None (Grouped Element Only)' },
  { value: 'stone_top', label: 'Also set Mossy Turf (#)' },
  { value: 'stone', label: 'Also set Stone Brick (%)' },
  { value: 'wood', label: 'Also set Timber Beam (=)' },
  { value: 'bridge', label: 'Also set 1-Way Bridge (-)' },
  { value: 'pillar', label: 'Also set Steel Panel (|)' },
  { value: 'spike_up', label: 'Also set Floor Spike (^)' },
  { value: 'spike_dn', label: 'Also set Ceiling Spike (v)' },
  { value: 'cracked', label: 'Also set Cracked Block (*)' },
];

const ROLE_OPTIONS: Array<{ value: ElementRole; label: string; color: string; tip: string }> = [
  { value: 'decor',     label: 'Decor (BG)',       color: '#7dd3fc', tip: 'Non-colliding background/scenery element' },
  { value: 'solid',     label: 'Solid Terrain',    color: '#86efac', tip: 'Full solid block collision' },
  { value: 'breakable', label: 'Breakable (Bomb)', color: '#fb923c', tip: 'Solid terrain that shatters when hit by Bomb Arrows' },
  { value: 'oneway',    label: '1-Way Ledge',      color: '#fde047', tip: 'Jump through from below, stand on top' },
  { value: 'bridge',    label: 'Bridge (NES)',     color: '#f59e0b', tip: 'Classic NES bridge: bottom row = 1-Way deck, top rows = BG railings' },
  { value: 'hazard',    label: 'Hazard / Spike',   color: '#fca5a5', tip: 'Lethal spike / hazard collision' },
  { value: 'slope_l',   label: 'Slope / (Up)',     color: '#c4b5fd', tip: '45° diagonal ramp rising left-to-right (/)' },
  { value: 'slope_r',   label: 'Slope \\ (Dn)',    color: '#f0abfc', tip: '45° diagonal ramp falling left-to-right (\\)' },
  { value: 'ladder',    label: 'Ladder',           color: '#fdba74', tip: 'Climbable up/down with D-Pad' },
];

const TILE_ROLE_BRUSHES: Array<{ value: TileRole; short: string; label: string; color: string; fill: string }> = [
  { value: 'decor',     short: 'BG',  label: 'Decor',     color: '#7dd3fc', fill: 'rgba(125,211,252,0.18)' },
  { value: 'solid',     short: 'SOL', label: 'Solid',     color: '#86efac', fill: 'rgba(134,239,172,0.28)' },
  { value: 'breakable', short: 'BRK', label: 'Breakable', color: '#fb923c', fill: 'rgba(251,146,60,0.28)' },
  { value: 'oneway',    short: '1W',  label: '1-Way',     color: '#fde047', fill: 'rgba(253,224,71,0.28)' },
  { value: 'hazard',    short: 'HZ',  label: 'Hazard',    color: '#fca5a5', fill: 'rgba(252,165,165,0.28)' },
  { value: 'slope_l',   short: '/',   label: 'Slope /',   color: '#c4b5fd', fill: 'rgba(196,181,253,0.28)' },
  { value: 'slope_r',   short: '\\',  label: 'Slope \\',  color: '#f0abfc', fill: 'rgba(240,171,252,0.28)' },
  { value: 'ladder',    short: 'LD',  label: 'Ladder',    color: '#fdba74', fill: 'rgba(253,186,116,0.28)' },
];

const TILE_ROLE_BY_ID = new Map(TILE_ROLE_BRUSHES.map((b) => [b.value, b]));

function buildDefaultCellRoles(role: ElementRole, w: number, h: number): TileRole[][] {
  return Array.from({ length: h }, (_, ty) =>
    Array.from({ length: w }, (_, tx): TileRole => {
      if (role === 'bridge') return ty === h - 1 ? 'oneway' : 'decor';
      if (role === 'slope_l') {
        const diagY = h - 1 - (w > 1 ? Math.round((tx * (h - 1)) / (w - 1)) : 0);
        return ty === diagY ? 'slope_l' : 'decor';
      }
      if (role === 'slope_r') {
        const diagY = w > 1 ? Math.round((tx * (h - 1)) / (w - 1)) : 0;
        return ty === diagY ? 'slope_r' : 'decor';
      }
      return role;
    })
  );
}

function slugify(s: string, fallback = 'custom_tileset'): string {
  const clean = s
    .toLowerCase()
    .replace(/[^a-z0-9_]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 24);
  if (!clean || !/^[a-z]/.test(clean)) return fallback;
  return clean;
}

function makeCleanCropCanvas(
  img: HTMLImageElement,
  crop: DetectedRect,
  stripGrid: boolean
): { canvas: HTMLCanvasElement; grid: InternalGridResult } {
  const grid = detectInternalGridLines(img, crop);
  const hasGrid =
    grid.cellsX.length >= 1 && grid.cellsY.length >= 1 && (grid.vLines.length > 0 || grid.hLines.length > 0);
  if (stripGrid && hasGrid) {
    return { canvas: buildGridStrippedCanvas(img, crop, grid), grid };
  }
  const sw = Math.max(1, Math.round(crop.w));
  const sh = Math.max(1, Math.round(crop.h));
  const c = document.createElement('canvas');
  c.width = sw;
  c.height = sh;
  const ctx = c.getContext('2d');
  if (ctx) {
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(img, Math.round(crop.x), Math.round(crop.y), sw, sh, 0, 0, sw, sh);
  }
  return { canvas: c, grid };
}

function loadHtmlImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const loaded = new Image();
    loaded.crossOrigin = 'anonymous';
    loaded.onload = () => resolve(loaded);
    loaded.onerror = () => reject(new Error(`Failed to load PNG: ${url}`));
    loaded.src = url;
  });
}

const ElementThumbCanvas: React.FC<{
  pixels: number[][];
  pal4Hex: string[];
  maxPx?: number;
}> = ({ pixels, pal4Hex, maxPx = 96 }) => {
  const ref = useRef<HTMLCanvasElement | null>(null);
  const h = pixels.length;
  const w = h ? pixels[0].length : 0;

  useEffect(() => {
    const c = ref.current;
    if (!c || w < 1 || h < 1) return;
    const scale = Math.max(1, Math.min(4, Math.floor(maxPx / Math.max(w, h))));
    c.width = w * scale;
    c.height = h * scale;
    const ctx = c.getContext('2d');
    if (!ctx) return;
    ctx.imageSmoothingEnabled = false;
    const rgbs = pal4Hex.map((hx) => nesHexToRgb(hx));
    ctx.fillStyle = rgbs[0];
    ctx.fillRect(0, 0, c.width, c.height);
    for (let y = 0; y < h; y++) {
      const row = pixels[y];
      for (let x = 0; x < w; x++) {
        const v = row[x] & 3;
        if (v === 0) continue;
        ctx.fillStyle = rgbs[v];
        ctx.fillRect(x * scale, y * scale, scale, scale);
      }
    }
  }, [pixels, pal4Hex, w, h, maxPx]);

  return (
    <canvas
      ref={ref}
      style={{
        imageRendering: 'pixelated',
        display: 'block',
        margin: '0 auto',
        border: '1px solid #334155',
        borderRadius: 3,
      }}
    />
  );
};

export const TilesetCreatorWizard: React.FC<TilesetCreatorWizardProps> = ({
  onClose,
  onCreated,
  onThemesChanged,
  initialTilesetId,
  initialElementId,
}) => {
  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);

  // Tileset metadata
  const [tsName, setTsName] = useState<string>('Custom Forest');
  const [tsId, setTsId] = useState<string>('custom_forest');
  const [baseTheme, setBaseTheme] = useState<string>('japan');
  const [sky, setSky] = useState<string>('0x21');
  const [palettes, setPalettes] = useState<string[][]>(DEFAULT_PALETTES.map((p) => [...p]));
  const [globalConsolidated, setGlobalConsolidated] = useState<boolean>(false);

  // Server state: themes, free banks, repo assets, saved drafts
  const [freeBanks, setFreeBanks] = useState<number[]>([]);
  const [themesList, setThemesList] = useState<BgThemeDef[]>(BG_THEMES);
  const [drafts, setDrafts] = useState<TilesetDraftSummary[]>([]);
  const [repoAssets, setRepoAssets] = useState<RepoAssetItem[]>([]);
  const [selectedAsset, setSelectedAsset] = useState<string>('');

  // Multi-image support: list of loaded reference sheets + currently viewed sheet tab on Step 1
  const [sheets, setSheets] = useState<SourceSheet[]>([]);
  const [activeSheetId, setActiveSheetId] = useState<string>('');
  const [items, setItems] = useState<WalkthroughItem[]>([]);
  const [currentIdx, setCurrentIdx] = useState<number>(0);

  // Step 1 drag-to-add custom box state
  const sheetCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const [addingBox, setAddingBox] = useState<{ startX: number; startY: number; curX: number; curY: number } | null>(null);

  // Step 2 pixel editor & source preview state
  const srcCropCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const pixelCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const [paintTool, setPaintTool] = useState<PaintTool>('pencil');
  const [activeTileRoleBrush, setActiveTileRoleBrush] = useState<TileRole>('oneway');
  const [activeColorIdx, setActiveColorIdx] = useState<0 | 1 | 2 | 3>(1);
  const [pixelZoom, setPixelZoom] = useState<number>(10);
  const [showPixelGrid, setShowPixelGrid] = useState<boolean>(true);
  const [shiftAmount, setShiftAmount] = useState<number>(1);
  const [shiftFill, setShiftFill] = useState<ShiftFillMode>(0);
  const [editingLocalSlot, setEditingLocalSlot] = useState<number | null>(null);
  const [remapOnGlobalPick, setRemapOnGlobalPick] = useState<boolean>(false);
  const [undoStack, setUndoStack] = useState<
    Array<{ pixels: number[][]; tilesW: number; tilesH: number; cellRoles?: TileRole[][] }>
  >([]);
  const isPaintingRef = useRef<boolean>(false);
  const paintButtonRef = useRef<number>(0);

  // Step 2 tile/group stamp clipboard & compositing state
  const [clipboardStamp, setClipboardStamp] = useState<TileStampClipboard | null>(() => readStoredStamp());
  const [stampSnapGrid, setStampSnapGrid] = useState<boolean>(true);
  const [stampSkipBg, setStampSkipBg] = useState<boolean>(true);
  const [stampRemapPal, setStampRemapPal] = useState<boolean>(true);
  const [stampAutoExpand, setStampAutoExpand] = useState<boolean>(true);
  const [hoverPixel, setHoverPixel] = useState<{ px: number; py: number } | null>(null);
  const [externalStampThemeId, setExternalStampThemeId] = useState<string>('');
  const [externalStampItems, setExternalStampItems] = useState<TileStampClipboard[]>([]);
  const [loadingExternalStamps, setLoadingExternalStamps] = useState<boolean>(false);

  // Step 3 global palette slot picker, minimization & overview state
  const [editingGlobalSlot, setEditingGlobalSlot] = useState<{ pal: number; idx: number } | null>(null);
  const [editingSkyPicker, setEditingSkyPicker] = useState<boolean>(false);
  const [minMaxPalettes, setMinMaxPalettes] = useState<1 | 2 | 3 | 4>(4);
  const [minMergeStrength, setMinMergeStrength] = useState<number>(35);
  const [showColorOverview, setShowColorOverview] = useState<boolean>(true);
  const [overviewFilterHex, setOverviewFilterHex] = useState<string | null>(null);
  const [palCopySourceId, setPalCopySourceId] = useState<string>('');
  const [palCopyTargetSlot, setPalCopyTargetSlot] = useState<number>(0);
  const [palCopySky, setPalCopySky] = useState<boolean>(false);

  // Save/draft & cross-tileset transfer status
  const [saving, setSaving] = useState<boolean>(false);
  const [transferTargetId, setTransferTargetId] = useState<string>('');
  const [transferring, setTransferring] = useState<boolean>(false);
  const [draftStatus, setDraftStatus] = useState<string>('');
  const [error, setError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    fetchTilesets()
      .then((res) => {
        setFreeBanks(res.freeBanks);
        setThemesList(res.themes);
      })
      .catch(() => {});
    fetchTilesetDrafts()
      .then(setDrafts)
      .catch(() => {});
    fetchRepoAssets()
      .then((list) => {
        setRepoAssets(list);
        const preferred =
          list.find((a) => a.path === 'assets/reference/normal-japan-v2.png') ||
          list.find((a) => a.path.startsWith('assets/reference/')) ||
          list[0];
        if (preferred) setSelectedAsset(preferred.path);
      })
      .catch(() => {});
  }, []);

  const syncSkyToPalettes = useCallback((newSky: string) => {
    setSky(newSky);
    setPalettes((prev) => prev.map((p) => [newSky, p[1], p[2], p[3]]));
  }, []);

  const sheetById = useMemo(() => {
    const m = new Map<string, SourceSheet>();
    for (const s of sheets) m.set(s.id, s);
    return m;
  }, [sheets]);

  const activeSheet = sheetById.get(activeSheetId) ?? sheets[0] ?? null;

  const sampleItemFromImage = useCallback(
    (
      baseItem: WalkthroughItem,
      loadedImg: HTMLImageElement,
      opts?: {
        reExtractPalette?: boolean;
        overrideW?: number;
        overrideH?: number;
        overrideStrip?: boolean;
        overrideMethod?: QuantMethod;
        overrideCrop?: DetectedRect;
      }
    ): WalkthroughItem => {
      const crop = opts?.overrideCrop ?? baseItem.crop;
      const stripGrid = opts?.overrideStrip ?? baseItem.stripGrid;
      const method = opts?.overrideMethod ?? baseItem.method;
      const { canvas, grid } = makeCleanCropCanvas(loadedImg, crop, stripGrid);

      const inferredW = grid.inferredW ?? Math.max(1, Math.min(8, Math.round(crop.w / 60) || 2));
      const inferredH = grid.inferredH ?? Math.max(1, Math.min(8, Math.round(crop.h / 60) || 2));
      const tilesW = opts?.overrideW ?? (baseItem.initialized ? baseItem.tilesW : inferredW);
      const tilesH = opts?.overrideH ?? (baseItem.initialized ? baseItem.tilesH : inferredH);

      const localPal =
        opts?.reExtractPalette || !baseItem.initialized
          ? extractClosestElementPalette(canvas, sky)
          : baseItem.localPal;

      const pixels = quantizeCanvasToGrid(canvas, tilesW, tilesH, localPal, method);
      return {
        ...baseItem,
        crop,
        stripGrid,
        method,
        tilesW,
        tilesH,
        localPal,
        pixels,
        initialized: true,
        edited: false,
      };
    },
    [sky]
  );

  /** Add a reference PNG sheet into the current tileset (supports multiple sheets!) */
  const addSheetImage = useCallback(
    async (opts: { url: string; label: string; assetPath: string; dataUrl: string; replace?: boolean }) => {
      setError(null);
      try {
        const loaded = await loadHtmlImage(opts.url);
        const det = detectSheetRegions(loaded);
        const newSheetId = `sheet_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
        const newSheet: SourceSheet = {
          id: newSheetId,
          label: opts.label,
          assetPath: opts.assetPath,
          dataUrl: opts.dataUrl,
          img: loaded,
          detect: det,
        };

        const regions: DetectedRect[] =
          det.regions.length > 0
            ? det.regions
            : [{ x: 0, y: 0, w: Math.min(loaded.naturalWidth, 128), h: Math.min(loaded.naturalHeight, 128) }];

        const basePrefix = slugify(opts.label.split('/').pop()?.replace(/\.png$/i, '') || 'el', 'el').slice(0, 12);

        setSheets((prev) => (opts.replace ? [newSheet] : [...prev, newSheet]));
        setActiveSheetId(newSheetId);

        setItems((prev) => {
          const baseList = opts.replace ? [] : prev;
          const startNum = baseList.length;
          const appended: WalkthroughItem[] = regions.map((r, i) => ({
            uid: `el_${Date.now().toString(36)}_${startNum + i}_${i}`,
            sheetId: newSheetId,
            name: `${basePrefix}_${String(i + 1).padStart(2, '0')}`,
            crop: r,
            tilesW: 2,
            tilesH: 2,
            role: 'decor',
            coreTarget: '',
            status: 'pending',
            localPal: [sky, '0x0F', '0x10', '0x30'],
            globalPalIdx: 0,
            useAutoRemap: true,
            method: 'rgb',
            stripGrid: true,
            pixels: [],
            initialized: false,
            edited: false,
          }));
          return [...baseList, ...appended];
        });
        if (opts.replace) setCurrentIdx(0);
        setGlobalConsolidated(false);
        setDraftStatus(`Added '${opts.label.split('/').pop()}' (+${regions.length} detected boxes)`);
      } catch (err: any) {
        setError(err.message || `Failed to load PNG: ${opts.label}`);
      }
    },
    [sky]
  );

  const handleAddRepoAsset = () => {
    if (!selectedAsset) return;
    addSheetImage({
      url: `/api/assets/file?path=${encodeURIComponent(selectedAsset)}`,
      label: selectedAsset,
      assetPath: selectedAsset,
      dataUrl: '',
      replace: false,
    });
  };

  const handleUploadPng = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const dataUrl = String(reader.result || '');
      try {
        const up = await uploadReferenceAsset(file.name, dataUrl);
        if (up.success && up.path) {
          fetchRepoAssets().then(setRepoAssets).catch(() => {});
          setSelectedAsset(up.path);
          await addSheetImage({
            url: `/api/assets/file?path=${encodeURIComponent(up.path)}`,
            label: up.path,
            assetPath: up.path,
            dataUrl: '',
            replace: false,
          });
          setDraftStatus(`Saved uploaded PNG to ${up.path} and auto-detected boxes!`);
          return;
        }
      } catch {
        // Fallback to in-memory dataUrl if server upload fails
      }
      addSheetImage({
        url: dataUrl,
        label: file.name,
        assetPath: '',
        dataUrl,
        replace: false,
      });
    };
    reader.readAsDataURL(file);
    e.target.value = '';
  };

  const handleRemoveSheet = (sid: string) => {
    setSheets((prev) => {
      const next = prev.filter((s) => s.id !== sid);
      if (activeSheetId === sid) setActiveSheetId(next[0]?.id ?? '');
      return next;
    });
    setItems((prev) => prev.filter((it) => it.sheetId !== sid));
    setCurrentIdx(0);
  };

  // Current item & its source image on Step 2
  const curItem = items[currentIdx] ?? null;
  const curImg = curItem ? sheetById.get(curItem.sheetId)?.img ?? null : null;

  useEffect(() => {
    if (step !== 2 || !curItem || !curImg || curItem.initialized) return;
    const sampled = sampleItemFromImage(curItem, curImg, { reExtractPalette: true });
    setItems((prev) => prev.map((it, idx) => (idx === currentIdx ? sampled : it)));
    setUndoStack([]);
    setEditingLocalSlot(null);
  }, [step, currentIdx, curItem, curImg, sampleItemFromImage]);

  useEffect(() => {
    if (!curItem) return;
    const maxDim = Math.max(curItem.tilesW * 8, curItem.tilesH * 8, 8);
    const ideal = Math.max(4, Math.min(14, Math.floor(320 / maxDim)));
    setPixelZoom(ideal);
  }, [currentIdx, curItem?.tilesW, curItem?.tilesH]);

  const updateCurrentItem = useCallback(
    (updater: (it: WalkthroughItem) => WalkthroughItem) => {
      setItems((prev) => prev.map((it, idx) => (idx === currentIdx ? updater(it) : it)));
    },
    [currentIdx]
  );

  // ---------------- STEP 1: Draw active sheet with its detected clickable boxes ----------------
  const activeSheetItems = useMemo(
    () => (activeSheet ? items.map((it, idx) => ({ it, idx })).filter(({ it }) => it.sheetId === activeSheet.id) : []),
    [activeSheet, items]
  );

  useEffect(() => {
    if (step !== 1 || !activeSheet || !sheetCanvasRef.current) return;
    const img = activeSheet.img;
    const c = sheetCanvasRef.current;
    const maxW = 780;
    const maxH = 380;
    const scale = Math.min(maxW / img.naturalWidth, maxH / img.naturalHeight, 1);
    c.width = Math.max(1, Math.round(img.naturalWidth * scale));
    c.height = Math.max(1, Math.round(img.naturalHeight * scale));
    const ctx = c.getContext('2d');
    if (!ctx) return;
    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = '#0f172a';
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.drawImage(img, 0, 0, c.width, c.height);

    activeSheetItems.forEach(({ it, idx }) => {
      const rx = it.crop.x * scale;
      const ry = it.crop.y * scale;
      const rw = it.crop.w * scale;
      const rh = it.crop.h * scale;
      const skipped = it.status === 'skipped';
      ctx.save();
      ctx.strokeStyle = skipped ? 'rgba(248, 113, 113, 0.7)' : it.status === 'kept' ? '#38bdf8' : '#22c55e';
      ctx.lineWidth = skipped ? 1 : 2;
      if (skipped) ctx.setLineDash([3, 3]);
      ctx.strokeRect(rx, ry, rw, rh);
      ctx.fillStyle = skipped
        ? 'rgba(239, 68, 68, 0.14)'
        : it.status === 'kept'
        ? 'rgba(56, 189, 248, 0.16)'
        : 'rgba(34, 197, 94, 0.12)';
      ctx.fillRect(rx, ry, rw, rh);
      ctx.setLineDash([]);
      ctx.fillStyle = skipped ? 'rgba(127, 29, 29, 0.88)' : 'rgba(15, 23, 42, 0.85)';
      ctx.fillRect(rx, ry, 22, 13);
      ctx.fillStyle = skipped ? '#fca5a5' : '#f8fafc';
      ctx.font = 'bold 9px monospace';
      ctx.fillText(String(idx + 1), rx + 3, ry + 10);
      ctx.restore();
    });

    if (addingBox) {
      const x0 = Math.min(addingBox.startX, addingBox.curX) * scale;
      const y0 = Math.min(addingBox.startY, addingBox.curY) * scale;
      const bw = Math.abs(addingBox.curX - addingBox.startX) * scale;
      const bh = Math.abs(addingBox.curY - addingBox.startY) * scale;
      ctx.strokeStyle = '#facc15';
      ctx.lineWidth = 2;
      ctx.strokeRect(x0, y0, bw, bh);
    }
  }, [step, activeSheet, activeSheetItems, addingBox]);

  const sheetPointerToImg = (e: React.MouseEvent<HTMLCanvasElement>): { x: number; y: number } | null => {
    const c = sheetCanvasRef.current;
    if (!c || !activeSheet) return null;
    const img = activeSheet.img;
    const rect = c.getBoundingClientRect();
    const x = Math.max(0, Math.min(img.naturalWidth, Math.round(((e.clientX - rect.left) / rect.width) * img.naturalWidth)));
    const y = Math.max(0, Math.min(img.naturalHeight, Math.round(((e.clientY - rect.top) / rect.height) * img.naturalHeight)));
    return { x, y };
  };

  const handleSheetMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const pt = sheetPointerToImg(e);
    if (!pt) return;
    setAddingBox({ startX: pt.x, startY: pt.y, curX: pt.x, curY: pt.y });
  };

  const handleSheetMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!addingBox) return;
    const pt = sheetPointerToImg(e);
    if (!pt) return;
    setAddingBox((prev) => (prev ? { ...prev, curX: pt.x, curY: pt.y } : null));
  };

  const handleSheetMouseUp = () => {
    if (!addingBox || !activeSheet) return;
    const dx = Math.abs(addingBox.curX - addingBox.startX);
    const dy = Math.abs(addingBox.curY - addingBox.startY);
    if (dx < 8 && dy < 8) {
      const px = addingBox.startX;
      const py = addingBox.startY;
      let hitIdx = -1;
      let bestArea = Infinity;
      activeSheetItems.forEach(({ it, idx }) => {
        const r = it.crop;
        if (px >= r.x && px <= r.x + r.w && py >= r.y && py <= r.y + r.h) {
          const area = r.w * r.h;
          if (area < bestArea) {
            bestArea = area;
            hitIdx = idx;
          }
        }
      });
      if (hitIdx >= 0) {
        setItems((prev) =>
          prev.map((it, i) =>
            i === hitIdx ? { ...it, status: it.status === 'skipped' ? 'pending' : 'skipped' } : it
          )
        );
      }
    } else if (dx >= 12 && dy >= 12) {
      const newRect: DetectedRect = {
        x: Math.min(addingBox.startX, addingBox.curX),
        y: Math.min(addingBox.startY, addingBox.curY),
        w: dx,
        h: dy,
      };
      setItems((prev) => [
        ...prev,
        {
          uid: `el_${Date.now().toString(36)}_${prev.length}`,
          sheetId: activeSheet.id,
          name: `custom_${String(prev.length + 1).padStart(2, '0')}`,
          crop: newRect,
          tilesW: 2,
          tilesH: 2,
          role: 'decor',
          coreTarget: '',
          status: 'pending',
          localPal: [sky, '0x0F', '0x10', '0x30'],
          globalPalIdx: 0,
          useAutoRemap: true,
          method: 'rgb',
          stripGrid: true,
          pixels: [],
          initialized: false,
          edited: false,
        },
      ]);
    }
    setAddingBox(null);
  };

  // ---------------- STEP 2: Zoomed source crop + internal grid lines ----------------
  const curGrid = useMemo(() => {
    if (step !== 2 || !curImg || !curItem) return null;
    return detectInternalGridLines(curImg, curItem.crop);
  }, [step, curImg, curItem?.crop]);

  useEffect(() => {
    if (step !== 2 || !curImg || !curItem || !srcCropCanvasRef.current) return;
    const c = srcCropCanvasRef.current;
    const cw = Math.max(1, Math.round(curItem.crop.w));
    const ch = Math.max(1, Math.round(curItem.crop.h));
    const scale = Math.min(200 / cw, 160 / ch, 3);
    c.width = Math.max(1, Math.round(cw * scale));
    c.height = Math.max(1, Math.round(ch * scale));
    const ctx = c.getContext('2d');
    if (!ctx) return;
    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = '#0f172a';
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.drawImage(curImg, Math.round(curItem.crop.x), Math.round(curItem.crop.y), cw, ch, 0, 0, c.width, c.height);

    if (curGrid) {
      ctx.strokeStyle = '#4ade80';
      ctx.lineWidth = 1.5;
      for (const vl of curGrid.vLines) {
        const lx = Math.round(vl.center * scale) + 0.5;
        ctx.beginPath();
        ctx.moveTo(lx, 0);
        ctx.lineTo(lx, c.height);
        ctx.stroke();
      }
      for (const hl of curGrid.hLines) {
        const ly = Math.round(hl.center * scale) + 0.5;
        ctx.beginPath();
        ctx.moveTo(0, ly);
        ctx.lineTo(c.width, ly);
        ctx.stroke();
      }
    }
  }, [step, curImg, curItem, curGrid]);

  // ---------------- STEP 2: Full-element pixel editor ----------------
  useEffect(() => {
    if (step !== 2 || !curItem || !pixelCanvasRef.current || curItem.pixels.length === 0) return;
    const c = pixelCanvasRef.current;
    const ph = curItem.pixels.length;
    const pw = curItem.pixels[0]?.length || 8;
    const z = pixelZoom;
    c.width = pw * z;
    c.height = ph * z;
    const ctx = c.getContext('2d');
    if (!ctx) return;
    ctx.imageSmoothingEnabled = false;

    const palRgbs = curItem.localPal.map((hx) => nesHexToRgb(hx));
    for (let y = 0; y < ph; y++) {
      const row = curItem.pixels[y];
      for (let x = 0; x < pw; x++) {
        const v = row[x] & 3;
        if (v === 0) {
          ctx.fillStyle = (x + y) % 2 === 0 ? palRgbs[0] : '#111827';
          ctx.fillRect(x * z, y * z, z, z);
          ctx.fillStyle = palRgbs[0];
          ctx.globalAlpha = 0.72;
          ctx.fillRect(x * z, y * z, z, z);
          ctx.globalAlpha = 1;
        } else {
          ctx.fillStyle = palRgbs[v];
          ctx.fillRect(x * z, y * z, z, z);
        }
      }
    }

    if (showPixelGrid && z >= 6) {
      ctx.strokeStyle = 'rgba(255,255,255,0.12)';
      ctx.lineWidth = 1;
      for (let x = 1; x < pw; x++) {
        if (x % 8 === 0) continue;
        ctx.beginPath();
        ctx.moveTo(x * z + 0.5, 0);
        ctx.lineTo(x * z + 0.5, c.height);
        ctx.stroke();
      }
      for (let y = 1; y < ph; y++) {
        if (y % 8 === 0) continue;
        ctx.beginPath();
        ctx.moveTo(0, y * z + 0.5);
        ctx.lineTo(c.width, y * z + 0.5);
        ctx.stroke();
      }
    }

    ctx.strokeStyle = 'rgba(250, 204, 21, 0.75)';
    ctx.lineWidth = 1.5;
    for (let x = 8; x < pw; x += 8) {
      ctx.beginPath();
      ctx.moveTo(x * z + 0.5, 0);
      ctx.lineTo(x * z + 0.5, c.height);
      ctx.stroke();
    }
    for (let y = 8; y < ph; y += 8) {
      ctx.beginPath();
      ctx.moveTo(0, y * z + 0.5);
      ctx.lineTo(c.width, y * z + 0.5);
      ctx.stroke();
    }

    // Visual 45-degree diagonal guide when element role is slope_l (/) or slope_r (\)
    if (curItem.role === 'slope_l' || curItem.role === 'slope_r') {
      ctx.save();
      ctx.strokeStyle = 'rgba(196, 181, 253, 0.9)';
      ctx.lineWidth = 2;
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      if (curItem.role === 'slope_l') {
        ctx.moveTo(0, c.height);
        ctx.lineTo(c.width, 0);
      } else {
        ctx.moveTo(0, 0);
        ctx.lineTo(c.width, c.height);
      }
      ctx.stroke();
      ctx.restore();
    }

    // Per-8x8-tile role overlay (shown when painting tile roles, on Bridges, or when custom per-tile roles exist)
    if (paintTool === 'role' || curItem.role === 'bridge' || curItem.cellRoles) {
      const roleGrid = curItem.cellRoles ?? buildDefaultCellRoles(curItem.role, curItem.tilesW, curItem.tilesH);
      ctx.save();
      for (let ty = 0; ty < curItem.tilesH; ty++) {
        for (let tx = 0; tx < curItem.tilesW; tx++) {
          const rVal = roleGrid[ty]?.[tx] ?? 'decor';
          const meta = TILE_ROLE_BY_ID.get(rVal);
          if (!meta) continue;
          const bx = tx * 8 * z;
          const by = ty * 8 * z;
          const bw = 8 * z;
          const bh = 8 * z;
          if (paintTool === 'role' || rVal !== 'decor') {
            ctx.fillStyle = meta.fill;
            ctx.fillRect(bx, by, bw, bh);
          }
          // Compact role pill in top-left corner of each 8x8 tile
          const pillW = Math.min(bw - 2, 24);
          const pillH = Math.min(bh - 2, 13);
          ctx.fillStyle = 'rgba(2, 6, 23, 0.82)';
          ctx.fillRect(bx + 1, by + 1, pillW, pillH);
          ctx.fillStyle = meta.color;
          ctx.font = 'bold 9px monospace';
          ctx.fillText(meta.short, bx + 3, by + 11);
        }
      }
      ctx.restore();
    }

    // Live translucent Stamp ghost preview on hover
    if (paintTool === 'stamp' && clipboardStamp && hoverPixel && clipboardStamp.pixels.length > 0) {
      const sh = clipboardStamp.pixels.length;
      const sw = clipboardStamp.pixels[0]?.length || 8;
      const ox = stampSnapGrid ? Math.floor(hoverPixel.px / 8) * 8 : hoverPixel.px;
      const oy = stampSnapGrid ? Math.floor(hoverPixel.py / 8) * 8 : hoverPixel.py;
      const previewPixels = stampRemapPal
        ? remapPixels(clipboardStamp.pixels, clipboardStamp.localPal, curItem.localPal)
        : clipboardStamp.pixels;

      ctx.save();
      ctx.globalAlpha = 0.7;
      for (let sy = 0; sy < sh; sy++) {
        const py = oy + sy;
        if (py < 0 || py >= ph) continue;
        const row = previewPixels[sy];
        for (let sx = 0; sx < sw; sx++) {
          const px = ox + sx;
          if (px < 0 || px >= pw) continue;
          const v = row[sx] & 3;
          if (v === 0 && stampSkipBg) continue;
          ctx.fillStyle = palRgbs[v];
          ctx.fillRect(px * z, py * z, z, z);
        }
      }
      ctx.globalAlpha = 0.95;
      ctx.setLineDash([4, 3]);
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 2;
      ctx.strokeRect(ox * z + 1, oy * z + 1, sw * z - 2, sh * z - 2);
      ctx.restore();
    }
  }, [
    step,
    curItem,
    pixelZoom,
    showPixelGrid,
    paintTool,
    clipboardStamp,
    hoverPixel,
    stampSnapGrid,
    stampSkipBg,
    stampRemapPal,
  ]);

  const applyPixelAt = useCallback(
    (px: number, py: number, button: number, isClickStart: boolean) => {
      if (!curItem || curItem.pixels.length === 0) return;
      const ph = curItem.pixels.length;
      const pw = curItem.pixels[0]?.length || 0;
      if (px < 0 || py < 0 || px >= pw || py >= ph) return;

      if (paintTool === 'stamp' && button === 0) {
        if (!isClickStart || !clipboardStamp || clipboardStamp.pixels.length === 0) return;
        const sh = clipboardStamp.pixels.length;
        const sw = clipboardStamp.pixels[0]?.length || 8;
        const ox = stampSnapGrid ? Math.floor(px / 8) * 8 : px;
        const oy = stampSnapGrid ? Math.floor(py / 8) * 8 : py;

        const targetW = stampAutoExpand
          ? Math.min(8, Math.max(curItem.tilesW, Math.ceil((ox + sw) / 8)))
          : curItem.tilesW;
        const targetH = stampAutoExpand
          ? Math.min(8, Math.max(curItem.tilesH, Math.ceil((oy + sh) / 8)))
          : curItem.tilesH;
        const newPw = targetW * 8;
        const newPh = targetH * 8;

        const nextPixels = Array.from({ length: newPh }, (_, y) =>
          Array.from({ length: newPw }, (_, x) => curItem.pixels[y]?.[x] ?? 0)
        );
        const srcPixels = stampRemapPal
          ? remapPixels(clipboardStamp.pixels, clipboardStamp.localPal, curItem.localPal)
          : clipboardStamp.pixels;

        for (let sy = 0; sy < sh; sy++) {
          const dy = oy + sy;
          if (dy < 0 || dy >= newPh) continue;
          const srow = srcPixels[sy];
          for (let sx = 0; sx < sw; sx++) {
            const dx = ox + sx;
            if (dx < 0 || dx >= newPw) continue;
            const v = srow[sx] & 3;
            if (v === 0 && stampSkipBg) continue;
            nextPixels[dy][dx] = v;
          }
        }

        let nextCellRoles = curItem.cellRoles
          ? Array.from({ length: targetH }, (_, ty) =>
              Array.from({ length: targetW }, (_, tx) => curItem.cellRoles?.[ty]?.[tx] ?? 'decor')
            )
          : undefined;
        if (ox % 8 === 0 && oy % 8 === 0 && clipboardStamp.cellRoles) {
          const baseRoles =
            nextCellRoles ?? buildDefaultCellRoles(curItem.role, targetW, targetH);
          const btx = Math.floor(ox / 8);
          const bty = Math.floor(oy / 8);
          for (let sty = 0; sty < clipboardStamp.tilesH; sty++) {
            const dty = bty + sty;
            if (dty < 0 || dty >= targetH) continue;
            for (let stx = 0; stx < clipboardStamp.tilesW; stx++) {
              const dtx = btx + stx;
              if (dtx < 0 || dtx >= targetW) continue;
              const sr = clipboardStamp.cellRoles[sty]?.[stx];
              if (sr && sr !== 'decor') baseRoles[dty][dtx] = sr;
            }
          }
          nextCellRoles = baseRoles;
        }

        setUndoStack((prev) => [
          ...prev.slice(-19),
          {
            pixels: curItem.pixels.map((r) => [...r]),
            tilesW: curItem.tilesW,
            tilesH: curItem.tilesH,
            cellRoles: curItem.cellRoles?.map((r) => [...r]),
          },
        ]);
        updateCurrentItem((it) => ({
          ...it,
          tilesW: targetW,
          tilesH: targetH,
          pixels: nextPixels,
          cellRoles: nextCellRoles,
          edited: true,
        }));
        setDraftStatus(
          `Stamped '${clipboardStamp.name}' (${clipboardStamp.tilesW}×${clipboardStamp.tilesH}) at (${ox}, ${oy}) — ↩ Undo available`
        );
        return;
      }

      if (paintTool === 'role') {
        const tx = Math.floor(px / 8);
        const ty = Math.floor(py / 8);
        if (tx < 0 || ty < 0 || tx >= curItem.tilesW || ty >= curItem.tilesH) return;
        const nextRole: TileRole = button === 2 ? 'decor' : activeTileRoleBrush;
        updateCurrentItem((it) => {
          const base = it.cellRoles
            ? it.cellRoles.map((r) => [...r])
            : buildDefaultCellRoles(it.role, it.tilesW, it.tilesH);
          if (base[ty]?.[tx] === nextRole) return it;
          base[ty][tx] = nextRole;
          return { ...it, cellRoles: base };
        });
        return;
      }

      if (paintTool === 'eyedropper' && button === 0) {
        const picked = (curItem.pixels[py][px] & 3) as 0 | 1 | 2 | 3;
        setActiveColorIdx(picked);
        setPaintTool('pencil');
        return;
      }

      const targetVal = button === 2 || paintTool === 'eraser' ? 0 : activeColorIdx;

      if (paintTool === 'fill' && button === 0) {
        if (!isClickStart) return;
        const origVal = curItem.pixels[py][px] & 3;
        if (origVal === targetVal) return;
        setUndoStack((prev) => [
          ...prev.slice(-19),
          {
            pixels: curItem.pixels.map((r) => [...r]),
            tilesW: curItem.tilesW,
            tilesH: curItem.tilesH,
            cellRoles: curItem.cellRoles?.map((r) => [...r]),
          },
        ]);
        const next = curItem.pixels.map((r) => [...r]);
        const stack: Array<[number, number]> = [[px, py]];
        while (stack.length > 0) {
          const [cx, cy] = stack.pop()!;
          if (cx < 0 || cy < 0 || cx >= pw || cy >= ph) continue;
          if ((next[cy][cx] & 3) !== origVal) continue;
          next[cy][cx] = targetVal;
          stack.push([cx - 1, cy], [cx + 1, cy], [cx, cy - 1], [cx, cy + 1]);
        }
        updateCurrentItem((it) => ({ ...it, pixels: next, edited: true }));
        return;
      }

      if ((curItem.pixels[py][px] & 3) === targetVal) return;
      if (isClickStart) {
        setUndoStack((prev) => [
          ...prev.slice(-19),
          {
            pixels: curItem.pixels.map((r) => [...r]),
            tilesW: curItem.tilesW,
            tilesH: curItem.tilesH,
            cellRoles: curItem.cellRoles?.map((r) => [...r]),
          },
        ]);
      }
      updateCurrentItem((it) => {
        const next = it.pixels.map((r, ry) => (ry === py ? r.map((v, rx) => (rx === px ? targetVal : v)) : r));
        return { ...it, pixels: next, edited: true };
      });
    },
    [
      curItem,
      paintTool,
      activeTileRoleBrush,
      activeColorIdx,
      updateCurrentItem,
      clipboardStamp,
      stampSnapGrid,
      stampAutoExpand,
      stampRemapPal,
      stampSkipBg,
    ]
  );

  const getPixelCoords = (e: React.MouseEvent<HTMLCanvasElement>): { px: number; py: number } | null => {
    const c = pixelCanvasRef.current;
    if (!c || !curItem) return null;
    const rect = c.getBoundingClientRect();
    const px = Math.floor(((e.clientX - rect.left) / rect.width) * (curItem.tilesW * 8));
    const py = Math.floor(((e.clientY - rect.top) / rect.height) * (curItem.tilesH * 8));
    return { px, py };
  };

  const handlePixelMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    e.preventDefault();
    const pt = getPixelCoords(e);
    if (!pt) return;
    setHoverPixel(pt);
    isPaintingRef.current = true;
    paintButtonRef.current = e.button;
    applyPixelAt(pt.px, pt.py, e.button, true);
  };

  const handlePixelMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const pt = getPixelCoords(e);
    setHoverPixel(pt);
    if (!isPaintingRef.current || !pt) return;
    applyPixelAt(pt.px, pt.py, paintButtonRef.current, false);
  };

  const handlePixelMouseUp = () => {
    isPaintingRef.current = false;
  };

  const handleUndo = () => {
    if (undoStack.length === 0) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    updateCurrentItem((it) => ({
      ...it,
      pixels: prev.pixels,
      tilesW: prev.tilesW,
      tilesH: prev.tilesH,
      cellRoles: prev.cellRoles,
      edited: true,
    }));
  };

  const handleFlip = (axis: 'h' | 'v') => {
    if (!curItem || curItem.pixels.length === 0) return;
    setUndoStack((prev) => [
      ...prev.slice(-19),
      {
        pixels: curItem.pixels.map((r) => [...r]),
        tilesW: curItem.tilesW,
        tilesH: curItem.tilesH,
        cellRoles: curItem.cellRoles?.map((r) => [...r]),
      },
    ]);
    updateCurrentItem((it) => ({
      ...it,
      pixels: axis === 'h' ? it.pixels.map((r) => [...r].reverse()) : [...it.pixels].reverse(),
      edited: true,
    }));
  };

  /** Shift current element pixels by (dx, dy) px, filling exposed edges with shiftFill (0..3 or 'wrap'). */
  const handleShiftPixels = (dx: number, dy: number) => {
    if (!curItem || curItem.pixels.length === 0) return;
    const stepPx = Math.max(1, Math.min(32, Math.round(shiftAmount) || 1));
    const sdx = dx * stepPx;
    const sdy = dy * stepPx;
    setUndoStack((prev) => [
      ...prev.slice(-19),
      {
        pixels: curItem.pixels.map((r) => [...r]),
        tilesW: curItem.tilesW,
        tilesH: curItem.tilesH,
        cellRoles: curItem.cellRoles?.map((r) => [...r]),
      },
    ]);
    updateCurrentItem((it) => ({
      ...it,
      pixels: shiftPixelGrid(it.pixels, sdx, sdy, shiftFill),
      edited: true,
    }));
    const dirLbl = dx < 0 ? 'left' : dx > 0 ? 'right' : dy < 0 ? 'up' : 'down';
    const fillLbl = shiftFill === 'wrap' ? 'wrap' : `color ${shiftFill}`;
    setDraftStatus(`Shifted '${curItem.name}' ${stepPx}px ${dirLbl} (${fillLbl}) — ↩ Undo available`);
  };

  /** Remove empty outer 8x8 tile rows/columns ('auto') or manually slice an outer tile row/column ('top'|'bottom'|'left'|'right') */
  const handleTrimTiles = (mode: 'auto' | 'top' | 'bottom' | 'left' | 'right') => {
    if (!curItem || curItem.pixels.length === 0) return;
    const tw = curItem.tilesW;
    const th = curItem.tilesH;
    let tx0 = 0;
    let tx1 = tw - 1;
    let ty0 = 0;
    let ty1 = th - 1;

    if (mode === 'top') {
      if (th <= 1) return;
      ty0 = 1;
    } else if (mode === 'bottom') {
      if (th <= 1) return;
      ty1 = th - 2;
    } else if (mode === 'left') {
      if (tw <= 1) return;
      tx0 = 1;
    } else if (mode === 'right') {
      if (tw <= 1) return;
      tx1 = tw - 2;
    } else {
      // Auto-trim all completely empty (all index-0) outer 8x8 tile rows & columns
      let minTx = tw;
      let maxTx = -1;
      let minTy = th;
      let maxTy = -1;
      for (let ty = 0; ty < th; ty++) {
        for (let tx = 0; tx < tw; tx++) {
          let nonZero = false;
          for (let y = 0; y < 8 && !nonZero; y++) {
            const row = curItem.pixels[ty * 8 + y];
            if (!row) continue;
            for (let x = 0; x < 8; x++) {
              if ((row[tx * 8 + x] & 3) !== 0) {
                nonZero = true;
                break;
              }
            }
          }
          if (nonZero) {
            if (tx < minTx) minTx = tx;
            if (tx > maxTx) maxTx = tx;
            if (ty < minTy) minTy = ty;
            if (ty > maxTy) maxTy = ty;
          }
        }
      }
      if (maxTx < minTx || maxTy < minTy) return; // Completely blank element
      if (minTx === 0 && maxTx === tw - 1 && minTy === 0 && maxTy === th - 1) {
        setDraftStatus('No completely empty outer 8×8 tile rows or columns to trim.');
        return;
      }
      tx0 = minTx;
      tx1 = maxTx;
      ty0 = minTy;
      ty1 = maxTy;
    }

    const newW = tx1 - tx0 + 1;
    const newH = ty1 - ty0 + 1;
    const newPixels = curItem.pixels
      .slice(ty0 * 8, (ty1 + 1) * 8)
      .map((row) => row.slice(tx0 * 8, (tx1 + 1) * 8));
    const newCellRoles = curItem.cellRoles
      ? curItem.cellRoles.slice(ty0, ty1 + 1).map((row) => row.slice(tx0, tx1 + 1))
      : undefined;

    setUndoStack((prev) => [
      ...prev.slice(-19),
      {
        pixels: curItem.pixels.map((r) => [...r]),
        tilesW: tw,
        tilesH: th,
        cellRoles: curItem.cellRoles?.map((r) => [...r]),
      },
    ]);
    updateCurrentItem((it) => ({
      ...it,
      tilesW: newW,
      tilesH: newH,
      pixels: newPixels,
      cellRoles: newCellRoles,
      edited: true,
    }));
    setDraftStatus(`Trimmed '${curItem.name}' from ${tw}×${th} → ${newW}×${newH} tiles (↩ Undo available)`);
  };

  const findNextActiveIndex = (fromIdx: number, dir: 1 | -1, list: WalkthroughItem[]): number => {
    for (let i = fromIdx + dir; i >= 0 && i < list.length; i += dir) {
      if (list[i].status !== 'skipped') return i;
    }
    return -1;
  };

  const handleKeepAndNext = () => {
    const updated = items.map((it, idx) => (idx === currentIdx ? { ...it, status: 'kept' as ItemStatus } : it));
    setItems(updated);
    const nextIdx = findNextActiveIndex(currentIdx, 1, updated);
    if (nextIdx >= 0) {
      setCurrentIdx(nextIdx);
    } else {
      goToGlobalPaletteStep(updated);
    }
  };

  const handleSkipAndNext = () => {
    const updated = items.map((it, idx) => (idx === currentIdx ? { ...it, status: 'skipped' as ItemStatus } : it));
    setItems(updated);
    const nextIdx = findNextActiveIndex(currentIdx, 1, updated);
    if (nextIdx >= 0) {
      setCurrentIdx(nextIdx);
    } else {
      goToGlobalPaletteStep(updated);
    }
  };

  const handlePrevElement = () => {
    const prevIdx = findNextActiveIndex(currentIdx, -1, items);
    if (prevIdx >= 0) setCurrentIdx(prevIdx);
    else if (currentIdx > 0) setCurrentIdx(currentIdx - 1);
  };

  const handleDuplicateCurrentItem = () => {
    if (!curItem) return;
    const usedNames = new Set(items.map((it) => it.name.toLowerCase()));
    const baseName = curItem.name.replace(/_copy\d*$/i, '');
    let copyName = `${baseName}_copy`;
    let n = 2;
    while (usedNames.has(copyName.toLowerCase())) {
      copyName = `${baseName}_copy${n++}`;
    }
    const copy: WalkthroughItem = {
      ...curItem,
      uid: `dup_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`,
      origId: undefined,
      origCells: undefined,
      name: copyName,
      crop: { ...curItem.crop },
      localPal: [...curItem.localPal] as [string, string, string, string],
      pixels: curItem.pixels.map((r) => [...r]),
      cellRoles: curItem.cellRoles ? curItem.cellRoles.map((r) => [...r]) : undefined,
      coreTarget: '',
      status: curItem.status === 'skipped' ? 'pending' : curItem.status,
      edited: true,
    };
    const insertIdx = currentIdx + 1;
    setItems((prev) => [...prev.slice(0, insertIdx), copy, ...prev.slice(insertIdx)]);
    setCurrentIdx(insertIdx);
    setUndoStack([]);
    setDraftStatus(`Copied '${curItem.name}' → '${copyName}' (#${insertIdx + 1})`);
  };

  const activateClipboardStamp = (st: TileStampClipboard) => {
    setClipboardStamp(st);
    try {
      window.localStorage.setItem(STAMP_CLIPBOARD_KEY, JSON.stringify(st));
    } catch {
      // ignore storage quota errors
    }
    setPaintTool('stamp');
    setDraftStatus(
      `Stamp ready: '${st.name}' (${st.tilesW}×${st.tilesH}) — open any larger group and click on the pixel canvas to paste!`
    );
  };

  const handleCopyItemAsStamp = (srcItem?: WalkthroughItem) => {
    let target = srcItem ?? curItem;
    if (!target) return;
    if (target.pixels.length === 0 && target.sheetId) {
      const sh = sheetById.get(target.sheetId);
      if (sh) target = sampleItemFromImage(target, sh.img, { reExtractPalette: true });
    }
    if (target.pixels.length === 0) return;
    activateClipboardStamp({
      name: target.name,
      tilesW: target.tilesW,
      tilesH: target.tilesH,
      pixels: target.pixels.map((r) => [...r]),
      localPal: [...target.localPal],
      cellRoles: target.cellRoles ? target.cellRoles.map((r) => [...r]) : undefined,
    });
  };

  const handleFlipStamp = (axis: 'h' | 'v') => {
    if (!clipboardStamp) return;
    const next: TileStampClipboard = {
      ...clipboardStamp,
      pixels:
        axis === 'h'
          ? clipboardStamp.pixels.map((r) => [...r].reverse())
          : [...clipboardStamp.pixels].reverse(),
      cellRoles: clipboardStamp.cellRoles
        ? axis === 'h'
          ? clipboardStamp.cellRoles.map((r) => [...r].reverse())
          : [...clipboardStamp.cellRoles].reverse()
        : undefined,
    };
    activateClipboardStamp(next);
  };

  const handleLoadExternalStampTheme = async (tid: string) => {
    setExternalStampThemeId(tid);
    if (!tid) {
      setExternalStampItems([]);
      return;
    }
    setLoadingExternalStamps(true);
    try {
      const res = await fetchTilesetDraft(tid);
      if (!res.success || !res.draft) throw new Error(res.error || `Failed to load '${tid}'`);
      const d = res.draft;
      const dSky = d.sky || '0x21';
      const loaded: TileStampClipboard[] = (d.items || [])
        .filter((it: any) => Array.isArray(it.pixels) && it.pixels.length > 0 && it.status !== 'skipped')
        .map((it: any, idx: number) => ({
          name: it.name || `el_${idx + 1}`,
          tilesW: it.tilesW || Math.max(1, Math.round((it.pixels[0]?.length || 8) / 8)),
          tilesH: it.tilesH || Math.max(1, Math.round(it.pixels.length / 8)),
          pixels: it.pixels,
          localPal: it.localPal || [dSky, '0x0F', '0x10', '0x30'],
          cellRoles: Array.isArray(it.cellRoles) ? it.cellRoles : undefined,
        }));
      setExternalStampItems(loaded);
      if (loaded.length > 0) {
        activateClipboardStamp(loaded[0]);
      }
    } catch (err: any) {
      setError(err.message || `Failed to load stamps from '${tid}'`);
    } finally {
      setLoadingExternalStamps(false);
    }
  };

  const handleCreateBlankElement = () => {
    const usedNames = new Set(items.map((it) => it.name.toLowerCase()));
    let blankName = 'composite_group';
    let n = 2;
    while (usedNames.has(blankName.toLowerCase())) {
      blankName = `composite_group_${n++}`;
    }
    const basePal = (curItem?.localPal ? [...curItem.localPal] : [...(palettes[0] ?? [sky, '0x0F', '0x10', '0x30'])]) as [
      string,
      string,
      string,
      string,
    ];
    const blank: WalkthroughItem = {
      uid: `blank_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`,
      sheetId: '',
      name: blankName,
      crop: { x: 0, y: 0, w: 32, h: 32 },
      tilesW: 4,
      tilesH: 4,
      role: 'decor',
      coreTarget: '',
      status: 'kept',
      localPal: basePal,
      globalPalIdx: curItem?.globalPalIdx ?? 0,
      useAutoRemap: true,
      method: 'rgb',
      stripGrid: true,
      pixels: Array.from({ length: 32 }, () => Array(32).fill(0)),
      initialized: true,
      edited: true,
    };
    const insertIdx = items.length;
    setItems((prev) => [...prev, blank]);
    setCurrentIdx(insertIdx);
    setUndoStack([]);
    setDraftStatus(`Created blank 4×4 group '${blankName}' — resize up to 8×8 or stamp tiles into it!`);
  };

  const applyMinimization = useCallback(
    (list: WalkthroughItem[], maxPal: 1 | 2 | 3 | 4, strength: number) => {
      const kept = list.filter((it) => it.status === 'kept' && it.pixels.length > 0);
      if (kept.length === 0) return { nextList: list, nextPals: palettes, summary: '' };
      const pinnedItems = kept.filter((it) => it.pinnedGlobalPal);
      const unpinnedItems = kept.filter((it) => !it.pinnedGlobalPal);

      const nextPals = palettes.slice(0, 4).map((p) => [sky, p[1], p[2], p[3]]);
      while (nextPals.length < 4) {
        nextPals.push([sky, '0x0F', '0x10', '0x30']);
      }
      if (unpinnedItems.length === 0) {
        // Pack any pinned indices >= 4 cleanly into free <4 slots during 4-palette minimization
        const usedLow = new Set(pinnedItems.filter((it) => it.globalPalIdx < 4).map((it) => it.globalPalIdx));
        const highRemap = new Map<number, number>();
        for (const it of pinnedItems) {
          if (it.globalPalIdx >= 4 && !highRemap.has(it.globalPalIdx)) {
            const dst = [0, 1, 2, 3].find((i) => !usedLow.has(i));
            if (dst !== undefined && palettes[it.globalPalIdx]) {
              nextPals[dst] = [sky, palettes[it.globalPalIdx][1], palettes[it.globalPalIdx][2], palettes[it.globalPalIdx][3]];
              usedLow.add(dst);
              highRemap.set(it.globalPalIdx, dst);
            }
          }
        }
        const remappedList = list.map((it) =>
          highRemap.has(it.globalPalIdx) ? { ...it, globalPalIdx: highRemap.get(it.globalPalIdx)! } : it
        );
        return {
          nextList: remappedList,
          nextPals,
          summary: `All ${pinnedItems.length} element(s) locked to P0–P3 (≤4 NES hardware limit).`,
        };
      }

      if (pinnedItems.length === 0) {
        const res = minimizeGlobalPalettes(kept, sky, { maxPalettes: maxPal, mergeStrength: strength });
        const nextList = list.map((it) =>
          res.assignments[it.uid] !== undefined ? { ...it, globalPalIdx: res.assignments[it.uid] } : it
        );
        return {
          nextList,
          nextPals: res.palettes,
          summary: `Minimized ${res.sourceColorCount} Step-2 color(s) → ${res.uniqueColorCount} global color(s) in ${res.activePaletteCount}/4 subpalette(s)`,
        };
      }

      // Pack pinned palettes (promoting any >=4 pinned palettes if a <4 slot is free)
      const highRemap = new Map<number, number>();
      const lockedSlots = new Set<number>();
      for (const it of pinnedItems) {
        if (it.globalPalIdx < 4) lockedSlots.add(it.globalPalIdx);
      }
      for (const it of pinnedItems) {
        if (it.globalPalIdx >= 4) {
          if (highRemap.has(it.globalPalIdx)) continue;
          const freeSlot = [0, 1, 2, 3].find((i) => !lockedSlots.has(i));
          if (freeSlot !== undefined && palettes[it.globalPalIdx]) {
            nextPals[freeSlot] = [sky, palettes[it.globalPalIdx][1], palettes[it.globalPalIdx][2], palettes[it.globalPalIdx][3]];
            lockedSlots.add(freeSlot);
            highRemap.set(it.globalPalIdx, freeSlot);
          } else {
            highRemap.set(it.globalPalIdx, 3);
            lockedSlots.add(3);
          }
        }
      }
      const freeSlots = [0, 1, 2, 3].filter((i) => !lockedSlots.has(i));
      const unpinnedBudget = Math.max(1, Math.min(4, freeSlots.length || maxPal)) as 1 | 2 | 3 | 4;
      const res = minimizeGlobalPalettes(unpinnedItems, sky, { maxPalettes: unpinnedBudget, mergeStrength: strength });
      const slotMap = new Map<number, number>();
      let cursor = 0;
      for (const pIdx of [0, 1, 2, 3]) {
        const usedByCluster = unpinnedItems.some((it) => res.assignments[it.uid] === pIdx);
        if (!usedByCluster) continue;
        if (cursor < freeSlots.length) {
          const dst = freeSlots[cursor++];
          nextPals[dst] = [...res.palettes[pIdx]];
          slotMap.set(pIdx, dst);
        } else {
          const dst = Array.from(lockedSlots)[0] ?? 0;
          slotMap.set(pIdx, dst);
        }
      }
      const nextList = list.map((it) => {
        if (it.pinnedGlobalPal) {
          return highRemap.has(it.globalPalIdx) ? { ...it, globalPalIdx: highRemap.get(it.globalPalIdx)! } : it;
        }
        const c = res.assignments[it.uid];
        if (c === undefined) return it;
        return { ...it, globalPalIdx: slotMap.get(c) ?? it.globalPalIdx };
      });
      return {
        nextList,
        nextPals,
        summary: `Preserved ${pinnedItems.length} locked element(s); minimized ${unpinnedItems.length} other(s) into free P0–P3 slots.`,
      };
    },
    [palettes, sky]
  );

  const goToGlobalPaletteStep = useCallback(
    (latestItems?: WalkthroughItem[], forceRecluster = false) => {
      const list = latestItems ?? items;
      let finalized = list.map((it) => {
        if (it.status === 'kept' && !it.initialized) {
          const sh = sheetById.get(it.sheetId);
          if (sh) return sampleItemFromImage(it, sh.img, { reExtractPalette: true });
        }
        return it;
      });
      const kept = finalized.filter((it) => it.status === 'kept' && it.pixels.length > 0);
      if (kept.length > 0 && (!globalConsolidated || forceRecluster)) {
        const out = applyMinimization(finalized, minMaxPalettes, minMergeStrength);
        setPalettes(out.nextPals);
        finalized = out.nextList;
        setGlobalConsolidated(true);
      }
      setItems(finalized);
      setStep(3);
    },
    [items, sheetById, sampleItemFromImage, globalConsolidated, applyMinimization, minMaxPalettes, minMergeStrength]
  );

  const runMinimizePalettes = useCallback(
    (overrideMaxP?: 1 | 2 | 3 | 4, overrideStrength?: number) => {
      const maxPal = overrideMaxP ?? minMaxPalettes;
      const strength = overrideStrength ?? minMergeStrength;
      const out = applyMinimization(items, maxPal, strength);
      if (!out.summary) return;
      setPalettes(out.nextPals);
      setItems(out.nextList);
      setGlobalConsolidated(true);
      setDraftStatus(out.summary);
    },
    [items, minMaxPalettes, minMergeStrength, applyMinimization]
  );

  const keptElementsWithFinalPixels = useMemo(() => {
    return items
      .filter((it) => it.status === 'kept' && it.pixels.length > 0)
      .map((it) => {
        const targetPal = palettes[it.globalPalIdx] ?? palettes[0];
        const finalPixels = it.useAutoRemap ? remapPixels(it.pixels, it.localPal, targetPal) : it.pixels;
        return { item: it, targetPal, finalPixels };
      });
  }, [items, palettes]);

  const colorOverview = useMemo(() => {
    const palElemCounts: number[] = palettes.map(() => 0);
    const palUsedColors: Array<Set<string>> = palettes.map(() => new Set());

    interface TargetBucket {
      dstHex: string;
      palIdxs: Set<number>;
      pixels: number;
      elementNames: string[];
    }
    interface SrcBucket {
      srcHex: string;
      totalPixels: number;
      elementUids: Set<string>;
      elementNames: string[];
      targets: Map<string, TargetBucket>;
    }
    interface DstBucket {
      dstHex: string;
      totalPixels: number;
      palIdxs: Set<number>;
      fromSrcHexes: Set<string>;
      elementUids: Set<string>;
    }

    const srcMap = new Map<string, SrcBucket>();
    const dstMap = new Map<string, DstBucket>();

    for (const { item, targetPal } of keptElementsWithFinalPixels) {
      const pIdx = item.globalPalIdx >= 0 && item.globalPalIdx < palettes.length ? item.globalPalIdx : 0;
      palElemCounts[pIdx]++;
      const counts = countPixelIndices(item.pixels);
      const map = item.useAutoRemap
        ? computeIndexRemap(item.localPal, targetPal, counts)
        : ([0, 1, 2, 3] as [number, number, number, number]);

      for (let c = 1; c <= 3; c++) {
        const pxCount = counts[c];
        if (pxCount <= 0) continue;
        const srcHex = normalizeNesHex(item.localPal[c] ?? sky);
        const dstHex = normalizeNesHex(targetPal[map[c]] ?? sky);
        palUsedColors[pIdx].add(dstHex);

        let sb = srcMap.get(srcHex);
        if (!sb) {
          sb = {
            srcHex,
            totalPixels: 0,
            elementUids: new Set(),
            elementNames: [],
            targets: new Map(),
          };
          srcMap.set(srcHex, sb);
        }
        sb.totalPixels += pxCount;
        if (!sb.elementUids.has(item.uid)) {
          sb.elementUids.add(item.uid);
          sb.elementNames.push(item.name);
        }

        let tb = sb.targets.get(dstHex);
        if (!tb) {
          tb = { dstHex, palIdxs: new Set(), pixels: 0, elementNames: [] };
          sb.targets.set(dstHex, tb);
        }
        tb.pixels += pxCount;
        tb.palIdxs.add(pIdx);
        if (!tb.elementNames.includes(item.name)) {
          tb.elementNames.push(item.name);
        }

        let db = dstMap.get(dstHex);
        if (!db) {
          db = {
            dstHex,
            totalPixels: 0,
            palIdxs: new Set(),
            fromSrcHexes: new Set(),
            elementUids: new Set(),
          };
          dstMap.set(dstHex, db);
        }
        db.totalPixels += pxCount;
        db.palIdxs.add(pIdx);
        db.fromSrcHexes.add(srcHex);
        db.elementUids.add(item.uid);
      }
    }

    const sortByLuma = (aHex: string, bHex: string) =>
      rgbLuma(nesHexToRgbTuple(aHex)) - rgbLuma(nesHexToRgbTuple(bHex));

    const srcEntries = Array.from(srcMap.values())
      .map((sb) => {
        const targets = Array.from(sb.targets.values())
          .map((tb) => ({
            dstHex: tb.dstHex,
            palIdxs: Array.from(tb.palIdxs).sort((a, b) => a - b),
            pixels: tb.pixels,
            elementNames: tb.elementNames,
            isExact: tb.dstHex === sb.srcHex,
          }))
          .sort((a, b) => b.pixels - a.pixels);
        return {
          srcHex: sb.srcHex,
          totalPixels: sb.totalPixels,
          elementUids: sb.elementUids,
          elementNames: sb.elementNames,
          targets,
          allExact: targets.length === 1 && targets[0].isExact,
        };
      })
      .sort((a, b) => sortByLuma(a.srcHex, b.srcHex));

    const globalColors = Array.from(dstMap.values())
      .map((db) => ({
        dstHex: db.dstHex,
        totalPixels: db.totalPixels,
        palIdxs: Array.from(db.palIdxs).sort((a, b) => a - b),
        fromSrcHexes: Array.from(db.fromSrcHexes).sort(sortByLuma),
        elementUids: db.elementUids,
      }))
      .sort((a, b) => sortByLuma(a.dstHex, b.dstHex));

    return {
      palElemCounts,
      palUsedColors,
      srcEntries,
      globalColors,
      activePaletteCount: palElemCounts.filter((c) => c > 0).length,
      sourceColorCount: srcEntries.length,
      mergedColorCount: globalColors.length,
    };
  }, [keptElementsWithFinalPixels, sky]);

  const chrBudget = useMemo(() => {
    return countUniqueChrTiles(
      keptElementsWithFinalPixels.map(({ item, finalPixels }) => ({
        uid: item.uid,
        w: item.tilesW,
        h: item.tilesH,
        role: item.role,
        cellRoles: item.cellRoles,
        pixels: finalPixels,
      }))
    );
  }, [keptElementsWithFinalPixels]);

  // ---------------- Save / Resume / Merge Drafts & Saved Custom Tilesets ----------------
  const serializeDraftPayload = (overrideId?: string) => {
    const safeId = slugify(overrideId ?? (tsId || tsName), 'untitled_draft');
    return {
      id: safeId,
      name: tsName || safeId,
      baseTheme,
      sky,
      palettes,
      globalConsolidated,
      step,
      currentIndex: currentIdx,
      sourceLabel: sheets.map((s) => s.label.split('/').pop()).join(' + '),
      sheetsMeta: sheets.map((s) => ({
        id: s.id,
        label: s.label,
        assetPath: s.assetPath,
        dataUrl: s.assetPath ? '' : s.dataUrl,
      })),
      items,
    };
  };

  const handleSaveDraft = async () => {
    setError(null);
    setDraftStatus('Saving draft…');
    try {
      const res = await saveTilesetDraft(serializeDraftPayload());
      if (!res.success) throw new Error(res.error || 'Failed to save draft');
      if (res.drafts) setDrafts(res.drafts);
      const t = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      setDraftStatus(`Draft saved (${t})`);
    } catch (err: any) {
      setDraftStatus('');
      setError(err.message);
    }
  };

  /** Load a draft or saved tileset — either replacing the workspace ('open') or merging into it ('merge')! */
  const handleLoadOrMerge = async (
    targetId: string,
    mode: 'open' | 'merge',
    focusElementId?: string | null
  ) => {
    setError(null);
    setDraftStatus(mode === 'merge' ? `Merging '${targetId}'…` : `Loading '${targetId}'…`);
    try {
      const res = await fetchTilesetDraft(targetId);
      if (!res.success || !res.draft) throw new Error(res.error || 'Failed to load');
      const d = res.draft;
      const dSky = d.sky || d.palettes?.[0]?.[0] || sky;

      // Rehydrate source sheets (supports both new multi-sheet drafts and legacy single-sheet drafts)
      const rawSheets: Array<{ id: string; label: string; assetPath: string; dataUrl: string }> =
        Array.isArray(d.sheetsMeta) && d.sheetsMeta.length > 0
          ? d.sheetsMeta
          : d.sourceAssetPath || d.sourceDataUrl
          ? [
              {
                id: 'legacy_sheet',
                label: d.sourceLabel || d.sourceAssetPath || 'Sheet',
                assetPath: d.sourceAssetPath || '',
                dataUrl: d.sourceDataUrl || '',
              },
            ]
          : [];

      const sheetIdRemap = new Map<string, string>();
      const loadedSheets: SourceSheet[] = [];
      for (const sm of rawSheets) {
        const url = sm.assetPath ? `/api/assets/file?path=${encodeURIComponent(sm.assetPath)}` : sm.dataUrl;
        if (!url) continue;
        try {
          const loadedImg = await loadHtmlImage(url);
          const det = detectSheetRegions(loadedImg);
          const newId = mode === 'merge' ? `${sm.id}_m_${Date.now().toString(36)}` : sm.id;
          sheetIdRemap.set(sm.id, newId);
          loadedSheets.push({
            id: newId,
            label: sm.label,
            assetPath: sm.assetPath,
            dataUrl: sm.dataUrl,
            img: loadedImg,
            detect: det,
          });
        } catch {
          // If original source PNG is missing, items with baked pixels still work!
        }
      }

      const rawItems: any[] = d.items || [];
      const parsedItems: WalkthroughItem[] = rawItems
        .filter((it) => (mode === 'merge' ? it.status === 'kept' || (it.pixels && it.pixels.length > 0) : true))
        .map((it: any, idx: number) => {
          const origSid = it.sheetId || (rawSheets[0]?.id ?? '');
          const mappedSid = sheetIdRemap.get(origSid) ?? '';
          return {
            uid: mode === 'merge' ? `m_${targetId}_${Date.now().toString(36)}_${idx}` : it.uid || `restored_${idx}`,
            origId: mode === 'merge' ? undefined : (typeof it.origId === 'string' && it.origId ? it.origId : undefined),
            origCells: mode === 'merge' ? undefined : (Array.isArray(it.origCells) ? it.origCells : undefined),
            sheetId: mappedSid,
            name: it.name || `element_${idx + 1}`,
            crop: it.crop || { x: 0, y: 0, w: (it.tilesW || 2) * 8, h: (it.tilesH || 2) * 8 },
            tilesW: it.tilesW || 2,
            tilesH: it.tilesH || 2,
            role: (it.role || 'decor') as ElementRole,
            cellRoles: Array.isArray(it.cellRoles) ? it.cellRoles : undefined,
            coreTarget: it.coreTarget || '',
            status: (mode === 'merge' ? 'kept' : it.status || 'pending') as ItemStatus,
            localPal: it.localPal || [dSky, '0x0F', '0x10', '0x30'],
            globalPalIdx: Math.max(0, Number(it.globalPalIdx ?? 0)),
            pinnedGlobalPal: Boolean(it.pinnedGlobalPal ?? (res.fromSavedTileset && mode === 'open')),
            useAutoRemap: mode === 'merge' ? true : it.useAutoRemap ?? true,
            method: it.method || 'rgb',
            stripGrid: it.stripGrid ?? true,
            pixels: it.pixels || [],
            initialized: Boolean(it.initialized || (it.pixels && it.pixels.length > 0)),
            edited: Boolean(it.edited),
          };
        });

      if (mode === 'merge') {
        if (loadedSheets.length > 0) {
          setSheets((prev) => [...prev, ...loadedSheets]);
          if (!activeSheetId) setActiveSheetId(loadedSheets[0].id);
        }
        setItems((prev) => {
          const usedNames = new Set(prev.map((x) => x.name.toLowerCase()));
          const deduped = parsedItems.map((it) => {
            let nm = it.name;
            let k = 2;
            while (usedNames.has(nm.toLowerCase())) {
              nm = `${it.name}_${k++}`;
            }
            usedNames.add(nm.toLowerCase());
            return { ...it, name: nm };
          });
          return [...prev, ...deduped];
        });
        // Reset consolidation so Step 3 automatically unifies all merged elements' palettes!
        setGlobalConsolidated(false);
        setDraftStatus(`Merged ${parsedItems.length} element(s) from '${d.name || targetId}' — go to Step 3 to unify NES palettes!`);
      } else {
        setTsId(d.id || targetId);
        setTsName(d.name || targetId);
        setBaseTheme(d.baseTheme || 'japan');
        setSky(dSky);
        if (Array.isArray(d.palettes) && d.palettes.length >= 1) {
          setPalettes(d.palettes.map((p: string[]) => [dSky, p[1], p[2], p[3]]));
        }
        setGlobalConsolidated(Boolean(d.globalConsolidated || res.fromSavedTileset));
        setSheets(loadedSheets);
        setActiveSheetId(loadedSheets[0]?.id ?? '');
        setItems(parsedItems);
        let startIdx = Math.max(0, Math.min(parsedItems.length - 1, d.currentIndex || 0));
        let targetStep = (d.step >= 1 && d.step <= 4 ? d.step : parsedItems.length > 0 ? 2 : 1) as 1 | 2 | 3 | 4;
        if (focusElementId && parsedItems.length > 0) {
          const want = focusElementId.toLowerCase();
          const matchIdx = parsedItems.findIndex(
            (it) => slugify(it.name, it.uid).toLowerCase() === want || it.name.toLowerCase() === want
          );
          if (matchIdx >= 0) {
            startIdx = matchIdx;
          } else {
            const firstKept = parsedItems.findIndex((it) => it.status === 'kept');
            if (firstKept >= 0) startIdx = firstKept;
          }
          targetStep = 2;
        } else if (focusElementId === '' && parsedItems.length > 0) {
          // Opened via "Edit Tileset" -> jump directly to Step 2 on first kept element
          const firstKept = parsedItems.findIndex((it) => it.status === 'kept');
          startIdx = firstKept >= 0 ? firstKept : 0;
          targetStep = 2;
        }
        setCurrentIdx(startIdx);
        setUndoStack([]);
        setStep(targetStep);
        setDraftStatus(
          focusElementId
            ? `Editing '${parsedItems[startIdx]?.name ?? focusElementId}' in '${d.name}' — click 💾 Quick Save when done`
            : res.fromSavedTileset
            ? `Loaded saved tileset '${d.name}'`
            : `Resumed draft '${d.name}'`
        );
      }
    } catch (err: any) {
      setDraftStatus('');
      setError(err.message);
    }
  };

  // Auto-open a requested saved custom tileset & grouped element when launched from the Level Editor / Tile Editor
  const autoOpenedRef = useRef<boolean>(false);
  useEffect(() => {
    if (initialTilesetId && !autoOpenedRef.current) {
      autoOpenedRef.current = true;
      handleLoadOrMerge(initialTilesetId, 'open', initialElementId ?? '');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialTilesetId, initialElementId]);

  const handleDeleteDraft = async (draftId: string) => {
    const res = await deleteTilesetDraft(draftId);
    if (res.success && res.drafts) setDrafts(res.drafts);
  };

  const usedOverP3Count = useMemo(
    () => keptElementsWithFinalPixels.filter(({ item }) => item.globalPalIdx >= 4).length,
    [keptElementsWithFinalPixels]
  );

  const paletteValidationError = useMemo(() => {
    if (palettes.length > 4) {
      return `NES hardware allows max 4 BG subpalettes (P0–P3), currently visualizing ${palettes.length}.${
        usedOverP3Count > 0 ? ` ${usedOverP3Count} element(s) use P4+` : ''
      } Remove extra palettes or run Minimize before saving.`;
    }
    if (usedOverP3Count > 0) {
      return `${usedOverP3Count} element(s) reference subpalette P4+ (max P3). Reassign them to P0–P3 before saving.`;
    }
    return null;
  }, [palettes.length, usedOverP3Count]);

  const handleAddPalette = () => {
    setPalettes((prev) => [...prev, [sky, '0x0F', '0x10', '0x30']]);
    setDraftStatus(`Added scratch subpalette P${palettes.length} for visualization`);
  };

  const handleRemovePalette = (pIdx: number) => {
    if (palettes.length <= 1) return;
    setPalettes((prev) => prev.filter((_, i) => i !== pIdx));
    setItems((prev) =>
      prev.map((it) => {
        if (it.globalPalIdx === pIdx) {
          return { ...it, globalPalIdx: Math.max(0, Math.min(palettes.length - 2, pIdx === 0 ? 0 : pIdx - 1)) };
        }
        if (it.globalPalIdx > pIdx) {
          return { ...it, globalPalIdx: it.globalPalIdx - 1 };
        }
        return it;
      })
    );
    setEditingGlobalSlot(null);
    setDraftStatus(`Removed subpalette P${pIdx}`);
  };

  const handleSwapPalettes = (a: number, b: number) => {
    if (a === b || a < 0 || b < 0 || a >= palettes.length || b >= palettes.length) return;
    setPalettes((prev) => {
      const next = prev.map((p) => [...p]);
      const tmp = next[a];
      next[a] = next[b];
      next[b] = tmp;
      return next;
    });
    setItems((prev) =>
      prev.map((it) => {
        if (it.globalPalIdx === a) return { ...it, globalPalIdx: b };
        if (it.globalPalIdx === b) return { ...it, globalPalIdx: a };
        return it;
      })
    );
    setEditingGlobalSlot(null);
    setDraftStatus(`Swapped P${a} ↔ P${b}`);
  };

  const handleReplacePaletteWithColors = (dstIdx: number, srcPal4: string[], label: string) => {
    setPalettes((prev) =>
      prev.map((p, i) => (i === dstIdx ? [sky, srcPal4[1], srcPal4[2], srcPal4[3]] : p))
    );
    setDraftStatus(`Replaced P${dstIdx} colors from ${label}`);
  };

  const handleTrimExtraPalettes = () => {
    if (palettes.length <= 4 || usedOverP3Count > 0) return;
    setPalettes((prev) => prev.slice(0, 4));
    setEditingGlobalSlot(null);
    setDraftStatus('Trimmed unused P4+ palettes down to hardware 4 (P0–P3)');
  };

  // ---------------- Step 4: Final Save as Reusable NES Custom Tileset ----------------
  const handleFinalSave = async () => {
    setError(null);
    const cleanId = slugify(tsId, '');
    if (!cleanId) {
      setError('Enter a valid lowercase tileset ID (e.g. my_forest).');
      return;
    }
    if (keptElementsWithFinalPixels.length === 0) {
      setError('Keep at least 1 element before saving.');
      return;
    }
    if (paletteValidationError) {
      setError(paletteValidationError);
      return;
    }
    if (chrBudget.uniqueCount > chrBudget.maxSlots) {
      setError(
        `Exceeds 4KB CHR bank capacity (${chrBudget.uniqueCount}/${chrBudget.maxSlots} unique 8×8 tiles). Skip or shrink a few elements first.`
      );
      return;
    }
    setSaving(true);
    try {
      const elementsPayload: TilesetElementPayload[] = keptElementsWithFinalPixels.map(({ item, finalPixels }) => ({
        id: item.origId || slugify(item.name, item.uid),
        name: item.name,
        w: item.tilesW,
        h: item.tilesH,
        pal: item.globalPalIdx,
        role: item.role,
        cellRoles: item.cellRoles,
        origCells: item.origCells,
        coreTarget: item.coreTarget || undefined,
        pixels: finalPixels,
      }));
      const res = await createTilesetRemote({
        id: cleanId,
        name: tsName.trim() || cleanId,
        baseTheme,
        sky,
        palettes,
        elements: elementsPayload,
      });
      if (!res.success) throw new Error(res.error || 'Failed to save custom tileset');
      await saveTilesetDraft({ ...serializeDraftPayload(cleanId), globalConsolidated: true, step: 3 }).catch(() => {});
      onCreated(cleanId, res.themes || themesList);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteSavedTileset = async (id: string) => {
    if (!window.confirm(`Delete custom tileset '${id}' and free its 4KB CHR bank?`)) return;
    try {
      const res = await deleteTilesetRemote(id);
      if (res.success && res.themes) {
        setThemesList(res.themes);
        onThemesChanged(res.themes);
        const refreshed = await fetchTilesets();
        setFreeBanks(refreshed.freeBanks);
      }
    } catch (err: any) {
      setError(err.message);
    }
  };

  const customThemes = themesList.filter((t) => t.custom);
  const currentSavedId = slugify(tsId, '');
  const otherCustomThemes = customThemes.filter((t) => t.id !== currentSavedId);
  const effectiveTransferTarget =
    otherCustomThemes.some((t) => t.id === transferTargetId)
      ? transferTargetId
      : otherCustomThemes[0]?.id ?? '';

  const handleTransferCurrentItem = async (mode: 'move' | 'copy') => {
    if (!curItem || !effectiveTransferTarget) return;
    setError(null);
    setTransferring(true);
    try {
      const targetPalList = palettes[curItem.globalPalIdx] ?? palettes[0];
      const finalPixels = curItem.useAutoRemap
        ? remapPixels(curItem.pixels, curItem.localPal, targetPalList)
        : curItem.pixels;
      const isSourceSaved = customThemes.some((t) => t.id === currentSavedId);
      const srcElId = slugify(curItem.name, curItem.uid);
      const res = await transferTilesetElements({
        targetTilesetId: effectiveTransferTarget,
        sourceTilesetId: mode === 'move' && isSourceSaved ? currentSavedId : undefined,
        sourceElementIds: mode === 'move' && isSourceSaved ? [srcElId] : undefined,
        mode,
        remapPalette: true,
        elements: [
          {
            id: srcElId,
            name: curItem.name,
            w: curItem.tilesW,
            h: curItem.tilesH,
            pal: 'auto',
            localPal: curItem.useAutoRemap ? targetPalList : curItem.localPal,
            role: curItem.role,
            cellRoles: curItem.cellRoles,
            coreTarget: curItem.coreTarget || undefined,
            pixels: finalPixels,
          },
        ],
      });
      if (!res.success) throw new Error(res.error || `Failed to ${mode} element`);
      if (res.themes) {
        setThemesList(res.themes);
        onThemesChanged(res.themes);
      }
      const targetLabel =
        otherCustomThemes.find((t) => t.id === effectiveTransferTarget)?.name || effectiveTransferTarget;
      if (mode === 'move') {
        const remaining = items.filter((it) => it.uid !== curItem.uid);
        if (remaining.length > 0) {
          setItems(remaining);
          setCurrentIdx((idx) => Math.min(idx, remaining.length - 1));
        } else {
          setItems((prev) =>
            prev.map((it) => (it.uid === curItem.uid ? { ...it, status: 'skipped' } : it))
          );
        }
        setUndoStack([]);
      }
      setDraftStatus(
        `${mode === 'move' ? 'Moved' : 'Copied'} '${curItem.name}' → '${targetLabel}'`
      );
    } catch (err: any) {
      setError(err.message);
    } finally {
      setTransferring(false);
    }
  };

  const includedCount = items.filter((it) => it.status !== 'skipped').length;
  const keptCount = items.filter((it) => it.status === 'kept').length;

  return (
    <div className="modal-backdrop" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div
        className="modal-card"
        style={{
          width: 'min(1180px, 96vw)',
          maxHeight: '94vh',
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
        }}
      >
        {/* Header */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '10px 16px',
            borderBottom: '1px solid #334155',
            gap: 12,
            flexWrap: 'wrap',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <h2 style={{ margin: 0, fontSize: 16 }}>🧩 Guided NES Tileset &amp; Element Builder</h2>
            <span className="badge" style={{ background: '#1e293b', color: '#94a3b8' }}>
              {freeBanks.length}/16 CHR banks free
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            {([
              [1, `1. Sheets & Merge (${sheets.length})`],
              [2, `2. Walkthrough (${keptCount}/${includedCount})`],
              [3, '3. Global NES Palette'],
              [4, '4. Save Tileset'],
            ] as Array<[1 | 2 | 3 | 4, string]>).map(([n, lbl]) => (
              <button
                key={n}
                className={`btn-mini ${step === n ? 'active' : ''}`}
                disabled={(n >= 2 && items.length === 0) || (n >= 3 && keptCount === 0)}
                onClick={() => {
                  if (n === 3) goToGlobalPaletteStep();
                  else setStep(n);
                }}
              >
                {lbl}
              </button>
            ))}

            {items.length > 0 && (
              <button
                className="btn-mini"
                onClick={handleSaveDraft}
                title="Save your multi-sheet walkthrough progress to resume anytime"
                style={{ background: '#0f766e', borderColor: '#14b8a6', color: '#f0fdfa' }}
              >
                💾 Save Draft
              </button>
            )}
            <button className="btn-mini" onClick={onClose}>
              ✕
            </button>
          </div>
        </div>

        {/* Status / Error Banner */}
        {(error || draftStatus) && (
          <div
            style={{
              padding: '6px 16px',
              fontSize: 12,
              background: error ? '#450a0a' : '#064e3b',
              color: error ? '#fecaca' : '#a7f3d0',
              borderBottom: '1px solid #334155',
              display: 'flex',
              justifyContent: 'space-between',
            }}
          >
            <span>{error || draftStatus}</span>
            {error && (
              <button className="btn-mini" onClick={() => setError(null)}>
                Dismiss
              </button>
            )}
          </div>
        )}

        {/* Body */}
        <div style={{ flex: 1, overflowY: 'auto', padding: 14 }}>
          {/* ==================== STEP 1: MULTI-SHEET LOAD, BOXES & TILESET MERGE ==================== */}
          {step === 1 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {/* Resume Draft or Open / Merge Existing Custom Tilesets */}
              {(drafts.length > 0 || customThemes.length > 0) && (
                <div
                  style={{
                    background: '#0f172a',
                    border: '1px solid #334155',
                    borderRadius: 6,
                    padding: 10,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8,
                  }}
                >
                  {drafts.length > 0 && (
                    <div>
                      <div style={{ fontSize: 11, fontWeight: 700, color: '#5eead4', marginBottom: 4 }}>
                        📂 Saved Drafts (Resume OR Merge into Current Tileset)
                      </div>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        {drafts.map((d) => (
                          <div
                            key={d.id}
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: 4,
                              background: '#1e293b',
                              border: '1px solid #0d9488',
                              borderRadius: 4,
                              padding: '4px 6px',
                              fontSize: 12,
                            }}
                          >
                            <button
                              className="btn-mini"
                              style={{ background: '#0f766e', borderColor: '#14b8a6' }}
                              onClick={() => handleLoadOrMerge(d.id, 'open')}
                              title="Resume this draft as your active tileset"
                            >
                              ▶ {d.name} ({d.keptCount}/{d.totalBoxes})
                            </button>
                            <button
                              className="btn-mini"
                              onClick={() => handleLoadOrMerge(d.id, 'merge')}
                              title="Merge all kept elements from this draft into your current tileset"
                            >
                              🔀 Merge
                            </button>
                            <button
                              className="btn-mini"
                              title="Delete draft"
                              onClick={() => handleDeleteDraft(d.id)}
                            >
                              🗑
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {customThemes.length > 0 && (
                    <div>
                      <div style={{ fontSize: 11, fontWeight: 700, color: '#93c5fd', marginBottom: 4 }}>
                        🎨 Saved Custom Tilesets (Edit OR Merge Multiple Tilesets Together)
                      </div>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        {customThemes.map((t) => (
                          <div
                            key={t.id}
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: 4,
                              background: '#1e293b',
                              border: '1px solid #334155',
                              borderRadius: 4,
                              padding: '4px 6px',
                              fontSize: 12,
                            }}
                          >
                            <button
                              className="btn-mini"
                              onClick={() => handleLoadOrMerge(t.id, 'open')}
                              title="Open this custom tileset for editing"
                            >
                              ✏️ {t.name} (#{t.chr0} · {t.elements?.length ?? 0} el)
                            </button>
                            <button
                              className="btn-mini"
                              style={{ borderColor: '#60a5fa', color: '#bfdbfe' }}
                              onClick={() => handleLoadOrMerge(t.id, 'merge')}
                              title="Merge all elements from this tileset into your current tileset"
                            >
                              🔀 Merge
                            </button>
                            <button
                              className="btn-mini"
                              title="Delete tileset & free CHR bank"
                              onClick={() => handleDeleteSavedTileset(t.id)}
                            >
                              🗑
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Add Reference PNG Bar (can be clicked multiple times to combine several images into ONE tileset!) */}
              <div
                style={{
                  display: 'flex',
                  gap: 8,
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  background: '#0f172a',
                  border: '1px solid #334155',
                  borderRadius: 6,
                  padding: 10,
                }}
              >
                <span style={{ fontSize: 12, fontWeight: 600 }}>
                  {sheets.length === 0 ? 'Reference PNG:' : 'Add Another Reference PNG:'}
                </span>
                <select
                  className="select-input"
                  style={{ flex: 1, minWidth: 240 }}
                  value={selectedAsset}
                  onChange={(e) => setSelectedAsset(e.target.value)}
                >
                  {repoAssets.map((a) => (
                    <option key={a.path} value={a.path}>
                      [{a.group}] {a.name}
                    </option>
                  ))}
                </select>
                <button className="btn-mini active" onClick={handleAddRepoAsset}>
                  {sheets.length === 0 ? '🔍 Load & Detect Boxes' : '➕ Add Reference Sheet'}
                </button>
                <button className="btn-mini" onClick={() => fileInputRef.current?.click()}>
                  {sheets.length === 0 ? '📁 Upload PNG…' : '📁 Add Uploaded PNG…'}
                </button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/png,image/*"
                  style={{ display: 'none' }}
                  onChange={handleUploadPng}
                />
              </div>

              {/* Multi-Sheet Tabs + Merged Summary */}
              {(sheets.length > 0 || items.length > 0) && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      flexWrap: 'wrap',
                      gap: 8,
                    }}
                  >
                    <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', alignItems: 'center' }}>
                      {sheets.map((s, sIdx) => {
                        const cnt = items.filter((it) => it.sheetId === s.id).length;
                        const inc = items.filter((it) => it.sheetId === s.id && it.status !== 'skipped').length;
                        const isAct = activeSheet?.id === s.id;
                        return (
                          <div
                            key={s.id}
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: 4,
                              background: isAct ? '#1d4ed8' : '#1e293b',
                              border: isAct ? '1px solid #60a5fa' : '1px solid #334155',
                              borderRadius: 4,
                              padding: '2px 6px',
                            }}
                          >
                            <button
                              onClick={() => setActiveSheetId(s.id)}
                              style={{
                                background: 'transparent',
                                border: 'none',
                                color: '#f8fafc',
                                cursor: 'pointer',
                                fontSize: 11,
                                fontWeight: isAct ? 700 : 500,
                                padding: 0,
                              }}
                            >
                              Sheet {sIdx + 1}: {s.label.split('/').pop()} ({inc}/{cnt})
                            </button>
                            <button
                              onClick={() => handleRemoveSheet(s.id)}
                              title="Remove this sheet and its boxes"
                              style={{
                                background: 'transparent',
                                border: 'none',
                                color: '#fca5a5',
                                cursor: 'pointer',
                                fontSize: 11,
                                padding: '0 2px',
                              }}
                            >
                              ✕
                            </button>
                          </div>
                        );
                      })}
                      {items.some((it) => !it.sheetId) && (
                        <span className="badge" style={{ background: '#1e3a8a', color: '#bfdbfe', fontSize: 11 }}>
                          + {items.filter((it) => !it.sheetId).length} merged elements
                        </span>
                      )}
                    </div>

                    <div style={{ display: 'flex', gap: 6 }}>
                      {activeSheet && (
                        <>
                          <button
                            className="btn-mini"
                            onClick={() =>
                              setItems((prev) =>
                                prev.map((it) =>
                                  it.sheetId === activeSheet.id
                                    ? { ...it, status: it.status === 'kept' ? 'kept' : 'pending' }
                                    : it
                                )
                              )
                            }
                          >
                            Include Sheet
                          </button>
                          <button
                            className="btn-mini"
                            onClick={() =>
                              setItems((prev) =>
                                prev.map((it) =>
                                  it.sheetId === activeSheet.id ? { ...it, status: 'skipped' } : it
                                )
                              )
                            }
                          >
                            Skip Sheet
                          </button>
                        </>
                      )}
                      {keptCount > 0 && (
                        <button className="btn-mini" onClick={() => goToGlobalPaletteStep()}>
                          Palette Step ({keptCount} kept) →
                        </button>
                      )}
                      <button
                        className="btn-mini active"
                        disabled={includedCount === 0}
                        onClick={() => {
                          const firstIdx = items.findIndex((it) => it.status !== 'skipped');
                          setCurrentIdx(firstIdx >= 0 ? firstIdx : 0);
                          setStep(2);
                        }}
                      >
                        Walkthrough ({includedCount} total) →
                      </button>
                    </div>
                  </div>

                  {activeSheet && (
                    <>
                      <div style={{ fontSize: 11, color: '#94a3b8' }}>
                        <strong>{activeSheet.label}</strong> ({activeSheet.img.naturalWidth}×
                        {activeSheet.img.naturalHeight}px) — {activeSheet.detect.summary}. Click boxes to toggle
                        include/skip, or drag on empty space to add a custom box.
                      </div>
                      <div
                        style={{
                          background: '#020617',
                          border: '1px solid #334155',
                          borderRadius: 6,
                          padding: 8,
                          display: 'flex',
                          justifyContent: 'center',
                          overflow: 'auto',
                        }}
                      >
                        <canvas
                          ref={sheetCanvasRef}
                          style={{ cursor: 'crosshair', imageRendering: 'pixelated', maxWidth: '100%' }}
                          onMouseDown={handleSheetMouseDown}
                          onMouseMove={handleSheetMouseMove}
                          onMouseUp={handleSheetMouseUp}
                          onMouseLeave={handleSheetMouseUp}
                        />
                      </div>
                    </>
                  )}
                </div>
              )}

              {sheets.length === 0 && items.length === 0 && (
                <div
                  style={{
                    padding: 36,
                    textAlign: 'center',
                    color: '#94a3b8',
                    border: '1px dashed #334155',
                    borderRadius: 8,
                  }}
                >
                  Load one or more reference PNGs above (you can combine multiple sheets into a single tileset!), or
                  resume / merge existing custom tilesets &amp; drafts.
                </div>
              )}
            </div>
          )}

          {/* ==================== STEP 2: ELEMENT-BY-ELEMENT WALKTHROUGH ==================== */}
          {step === 2 && curItem && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {/* Top Navigation */}
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 8,
                  flexWrap: 'wrap',
                  background: '#0f172a',
                  border: '1px solid #334155',
                  borderRadius: 6,
                  padding: '8px 10px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  <button className="btn-mini" onClick={handlePrevElement} disabled={currentIdx === 0}>
                    ← Prev
                  </button>
                  <select
                    className="select-input"
                    style={{ maxWidth: 230, fontSize: 12, fontWeight: 700 }}
                    value={currentIdx}
                    onChange={(e) => {
                      setCurrentIdx(Number(e.target.value));
                      setUndoStack([]);
                    }}
                    title="Jump directly to any grouped element in this tileset"
                  >
                    {items.map((it, idx) => (
                      <option key={it.uid} value={idx}>
                        #{idx + 1} {it.name} ({it.tilesW}×{it.tilesH})
                        {it.status === 'kept' ? ' ✓' : it.status === 'skipped' ? ' (skipped)' : ''}
                      </option>
                    ))}
                  </select>
                  <span className="badge" style={{ background: '#1e293b', color: '#86efac' }}>
                    {keptCount} kept
                  </span>
                  {curItem.sheetId && sheetById.get(curItem.sheetId) && (
                    <span style={{ fontSize: 11, color: '#94a3b8' }}>
                      from <code>{sheetById.get(curItem.sheetId)!.label.split('/').pop()}</code>
                    </span>
                  )}
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                  <button
                    className="btn-mini"
                    style={{ borderColor: '#22d3ee', color: '#67e8f9' }}
                    onClick={() => handleCopyItemAsStamp()}
                    title="Copy this element into the Stamp brush so you can paste/composite it into any larger element group (works across tilesets too!)"
                  >
                    📌 Use as Stamp
                  </button>
                  <button
                    className="btn-mini"
                    style={{ borderColor: '#a855f7', color: '#e9d5ff' }}
                    onClick={handleCreateBlankElement}
                    title="Create a new blank 4×4 (resizable up to 8×8) element group to stamp tiles/groups into"
                  >
                    ➕ New Blank Group
                  </button>
                  <button
                    className="btn-mini"
                    style={{ borderColor: '#38bdf8', color: '#7dd3fc' }}
                    onClick={handleDuplicateCurrentItem}
                    title="Duplicate this element right after it so you can create a variant (e.g. different palette or edit)"
                  >
                    📋 Copy Tile
                  </button>
                  <button className="btn-mini" onClick={handleSkipAndNext}>
                    ⏭ Skip
                  </button>
                  <button
                    className="btn-mini active"
                    style={{ background: '#15803d', borderColor: '#22c55e', color: '#fff', fontWeight: 700 }}
                    onClick={handleKeepAndNext}
                  >
                    ✓ Keep &amp; Next →
                  </button>
                  <button
                    className="btn-mini"
                    disabled={keptCount === 0}
                    onClick={() => goToGlobalPaletteStep()}
                  >
                    Global Palette ({keptCount}) →
                  </button>
                  {globalConsolidated && keptCount > 0 && (
                    <button
                      className="btn-mini active"
                      style={{ background: '#0284c7', borderColor: '#38bdf8', color: '#fff', fontWeight: 700 }}
                      disabled={saving || Boolean(paletteValidationError) || chrBudget.uniqueCount > chrBudget.maxSlots}
                      onClick={handleFinalSave}
                      title={
                        paletteValidationError
                          ? paletteValidationError
                          : 'Save updated grouped elements straight back to this custom tileset & refresh the Level Editor'
                      }
                    >
                      {saving ? 'Saving…' : '💾 Quick Save'}
                    </button>
                  )}
                </div>
              </div>

              {/* Jumpable Filmstrip */}
              <div
                style={{
                  display: 'flex',
                  gap: 4,
                  overflowX: 'auto',
                  padding: '4px 2px',
                  borderBottom: '1px solid #1e293b',
                }}
              >
                {items.map((it, idx) => {
                  const isCur = idx === currentIdx;
                  const bg = isCur
                    ? '#2563eb'
                    : it.status === 'kept'
                    ? '#14532d'
                    : it.status === 'skipped'
                    ? '#1e293b'
                    : '#0f172a';
                  const col = isCur
                    ? '#fff'
                    : it.status === 'kept'
                    ? '#86efac'
                    : it.status === 'skipped'
                    ? '#64748b'
                    : '#cbd5e1';
                  return (
                    <button
                      key={it.uid}
                      onClick={() => {
                        setCurrentIdx(idx);
                        setUndoStack([]);
                      }}
                      style={{
                        flexShrink: 0,
                        fontSize: 11,
                        padding: '3px 7px',
                        borderRadius: 4,
                        border: isCur ? '1px solid #60a5fa' : '1px solid #334155',
                        background: bg,
                        color: col,
                        cursor: 'pointer',
                        textDecoration: it.status === 'skipped' ? 'line-through' : 'none',
                      }}
                      title={`${it.name} (${it.tilesW}×${it.tilesH} · ${it.role}) · ${it.status}`}
                    >
                      #{idx + 1}
                      {it.status === 'kept' ? ' ✓' : ''}
                    </button>
                  );
                })}
              </div>

              {/* Main 2-Column Element Workspace */}
              <div style={{ display: 'grid', gridTemplateColumns: '330px 1fr', gap: 12, alignItems: 'start' }}>
                {/* LEFT COLUMN */}
                <div
                  style={{
                    background: '#0f172a',
                    border: '1px solid #334155',
                    borderRadius: 6,
                    padding: 10,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 10,
                  }}
                >
                  {curImg && (
                    <div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                        <span style={{ fontSize: 11, fontWeight: 700, color: '#94a3b8' }}>Source Box + Detected Grid</span>
                        {curGrid && (curGrid.vLines.length > 0 || curGrid.hLines.length > 0) && (
                          <button
                            className={`btn-mini ${curItem.stripGrid ? 'active' : ''}`}
                            onClick={() => {
                              const nextStrip = !curItem.stripGrid;
                              updateCurrentItem((it) => sampleItemFromImage(it, curImg, { overrideStrip: nextStrip }));
                            }}
                          >
                            ✂️ Strip Grid {curGrid.inferredW && curGrid.inferredH ? `(${curGrid.inferredW}×${curGrid.inferredH})` : ''}
                          </button>
                        )}
                      </div>
                      <div
                        style={{
                          background: '#020617',
                          borderRadius: 4,
                          padding: 6,
                          display: 'flex',
                          justifyContent: 'center',
                        }}
                      >
                        <canvas ref={srcCropCanvasRef} style={{ imageRendering: 'pixelated' }} />
                      </div>
                    </div>
                  )}

                  {/* Name & Size */}
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                    <label style={{ fontSize: 11, color: '#94a3b8' }}>
                      Element Name
                      <input
                        className="text-input"
                        style={{ width: '100%', marginTop: 2 }}
                        value={curItem.name}
                        onChange={(e) => updateCurrentItem((it) => ({ ...it, name: e.target.value }))}
                      />
                    </label>

                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                      <label style={{ fontSize: 11, color: '#94a3b8' }}>
                        Width (tiles)
                        <select
                          className="select-input"
                          style={{ width: '100%', marginTop: 2 }}
                          value={curItem.tilesW}
                          onChange={(e) => {
                            const nw = Number(e.target.value);
                            if (curImg) {
                              updateCurrentItem((it) => ({
                                ...sampleItemFromImage(it, curImg, { overrideW: nw }),
                                cellRoles: undefined,
                              }));
                            } else {
                              updateCurrentItem((it) => ({
                                ...it,
                                tilesW: nw,
                                cellRoles: undefined,
                                pixels: Array.from({ length: it.tilesH * 8 }, (_, y) =>
                                  Array.from({ length: nw * 8 }, (_, x) => it.pixels[y]?.[x] ?? 0)
                                ),
                              }));
                            }
                          }}
                        >
                          {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => (
                            <option key={n} value={n}>
                              {n} tile{n > 1 ? 's' : ''} ({n * 8}px)
                            </option>
                          ))}
                        </select>
                      </label>

                      <label style={{ fontSize: 11, color: '#94a3b8' }}>
                        Height (tiles)
                        <select
                          className="select-input"
                          style={{ width: '100%', marginTop: 2 }}
                          value={curItem.tilesH}
                          onChange={(e) => {
                            const nh = Number(e.target.value);
                            if (curImg) {
                              updateCurrentItem((it) => ({
                                ...sampleItemFromImage(it, curImg, { overrideH: nh }),
                                cellRoles: undefined,
                              }));
                            } else {
                              updateCurrentItem((it) => ({
                                ...it,
                                tilesH: nh,
                                cellRoles: undefined,
                                pixels: Array.from({ length: nh * 8 }, (_, y) =>
                                  Array.from({ length: it.tilesW * 8 }, (_, x) => it.pixels[y]?.[x] ?? 0)
                                ),
                              }));
                            }
                          }}
                        >
                          {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => (
                            <option key={n} value={n}>
                              {n} tile{n > 1 ? 's' : ''} ({n * 8}px)
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>

                    {/* Role / Collision (incl. 45° Diagonal Slopes & Climbable Ladders!) */}
                    <div>
                      <div style={{ fontSize: 11, color: '#94a3b8', marginBottom: 3 }}>
                        Role / Physics (Slopes walk diagonally!)
                      </div>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 4 }}>
                        {ROLE_OPTIONS.map((ro) => (
                          <button
                            key={ro.value}
                            className={`btn-mini ${curItem.role === ro.value ? 'active' : ''}`}
                            title={ro.tip}
                            style={{
                              borderColor: curItem.role === ro.value ? ro.color : '#334155',
                              color: curItem.role === ro.value ? ro.color : '#cbd5e1',
                            }}
                            onClick={() =>
                              updateCurrentItem((it) => ({
                                ...it,
                                role: ro.value,
                                cellRoles: undefined,
                              }))
                            }
                          >
                            {ro.label}
                          </button>
                        ))}
                      </div>
                    </div>

                    <label style={{ fontSize: 11, color: '#94a3b8' }}>
                      Core Tile Override (optional)
                      <select
                        className="select-input"
                        style={{ width: '100%', marginTop: 2 }}
                        value={curItem.coreTarget}
                        onChange={(e) => updateCurrentItem((it) => ({ ...it, coreTarget: e.target.value }))}
                      >
                        {CORE_TILE_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    </label>

                    {otherCustomThemes.length > 0 && (
                      <div style={{ borderTop: '1px solid #1e293b', paddingTop: 6 }}>
                        <div style={{ fontSize: 11, color: '#94a3b8', marginBottom: 4 }}>
                          Move / Copy to Another Tileset
                        </div>
                        <div style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
                          <select
                            className="select-input"
                            style={{ flex: 1, minWidth: 0, fontSize: 11 }}
                            value={effectiveTransferTarget}
                            onChange={(e) => setTransferTargetId(e.target.value)}
                            disabled={transferring}
                          >
                            {otherCustomThemes.map((t) => (
                              <option key={t.id} value={t.id}>
                                {t.name} ({t.id})
                              </option>
                            ))}
                          </select>
                          <button
                            className="btn-mini"
                            style={{ borderColor: '#f59e0b', color: '#fde68a', fontWeight: 700 }}
                            disabled={transferring || !effectiveTransferTarget}
                            onClick={() => handleTransferCurrentItem('move')}
                            title="Move this tile / tile group to the selected tileset and remove it from here"
                          >
                            {transferring ? '…' : 'Move →'}
                          </button>
                          <button
                            className="btn-mini"
                            disabled={transferring || !effectiveTransferTarget}
                            onClick={() => handleTransferCurrentItem('copy')}
                            title="Copy this tile / tile group into the selected tileset (keep it here too)"
                          >
                            Copy →
                          </button>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Per-Element Closest 4 NES Colors + Quick Global Palette Assignment */}
                  <div style={{ borderTop: '1px solid #1e293b', paddingTop: 8 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                      <span style={{ fontSize: 11, fontWeight: 700, color: '#facc15' }}>
                        Colors (This Element)
                      </span>
                      {curImg && (
                        <button
                          className="btn-mini"
                          onClick={() =>
                            updateCurrentItem((it) => sampleItemFromImage(it, curImg, { reExtractPalette: true }))
                          }
                        >
                          ✨ Auto
                        </button>
                      )}
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 5 }}>
                      {curItem.localPal.map((hx, cIdx) => {
                        const isPaint = activeColorIdx === cIdx;
                        const isEditing = editingLocalSlot === cIdx;
                        return (
                          <div key={cIdx} style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
                            <button
                              onClick={() => setActiveColorIdx(cIdx as 0 | 1 | 2 | 3)}
                              style={{
                                height: 28,
                                borderRadius: 4,
                                background: nesHexToRgb(hx),
                                border: isPaint ? '2px solid #facc15' : '1px solid #475569',
                                cursor: 'pointer',
                              }}
                              title={cIdx === 0 ? 'Index 0 (Transparent / BG)' : `Paint with color ${cIdx} (${hx})`}
                            >
                              <span
                                style={{
                                  fontSize: 9,
                                  fontWeight: 700,
                                  background: 'rgba(0,0,0,0.6)',
                                  color: '#fff',
                                  padding: '1px 3px',
                                  borderRadius: 2,
                                }}
                              >
                                {cIdx === 0 ? 'BG' : `C${cIdx}`}
                              </span>
                            </button>
                            <button
                              className={`btn-mini ${isEditing ? 'active' : ''}`}
                              style={{ fontSize: 9, padding: '1px 2px' }}
                              onClick={() => setEditingLocalSlot(isEditing ? null : cIdx)}
                            >
                              {hx}
                            </button>
                          </div>
                        );
                      })}
                    </div>

                    {editingLocalSlot !== null && (
                      <div
                        style={{
                          marginTop: 8,
                          padding: 6,
                          background: '#020617',
                          border: '1px solid #475569',
                          borderRadius: 4,
                        }}
                      >
                        <div style={{ fontSize: 10, color: '#94a3b8', marginBottom: 4 }}>
                          Pick NES 2C02 color for {editingLocalSlot === 0 ? 'BG (0)' : `Color ${editingLocalSlot}`}:
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(14, 1fr)', gap: 2 }}>
                          {NES_MASTER_PALETTE.map((mc) => (
                            <button
                              key={mc.hex}
                              title={`${mc.hex} (${mc.rgb})`}
                              onClick={() => {
                                const nextPal = [...curItem.localPal];
                                nextPal[editingLocalSlot] = mc.hex;
                                updateCurrentItem((it) => ({ ...it, localPal: nextPal }));
                                setEditingLocalSlot(null);
                              }}
                              style={{
                                height: 15,
                                background: mc.rgb,
                                border:
                                  curItem.localPal[editingLocalSlot]?.toUpperCase() === mc.hex.toUpperCase()
                                    ? '2px solid #fff'
                                    : '1px solid #1e293b',
                                cursor: 'pointer',
                                padding: 0,
                              }}
                            />
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Direct Global Subpalette Picker & Push Right in Step 2 */}
                    <div
                      style={{
                        marginTop: 8,
                        paddingTop: 8,
                        borderTop: '1px solid #1e293b',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 5,
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 4, flexWrap: 'wrap' }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: '#7dd3fc' }}>
                          Global Palette: P{curItem.globalPalIdx}
                          {curItem.globalPalIdx >= 4 ? ' (Visual)' : ''}
                          {curItem.pinnedGlobalPal ? ' 🔒' : ''}
                        </span>
                        <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                          <button
                            type="button"
                            className="btn-mini"
                            style={{ padding: '1px 5px', fontSize: 9 }}
                            onClick={handleAddPalette}
                            title="Add an extra scratch palette (P4+) for visualizing"
                          >
                            + P{palettes.length}
                          </button>
                          <label
                            style={{ display: 'inline-flex', alignItems: 'center', gap: 3, fontSize: 10, color: '#94a3b8', cursor: 'pointer' }}
                            title="When checked, clicking a Global Palette nearest-remaps existing pixel indices to match its colors"
                          >
                            <input
                              type="checkbox"
                              checked={remapOnGlobalPick}
                              onChange={(e) => setRemapOnGlobalPick(e.target.checked)}
                            />
                            Remap px
                          </label>
                        </div>
                      </div>

                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 4 }}>
                        {palettes.map((gp, pIdx) => {
                          const isActive = curItem.globalPalIdx === pIdx;
                          return (
                            <button
                              key={pIdx}
                              type="button"
                              onClick={() => {
                                const targetPal = [sky, gp[1], gp[2], gp[3]];
                                updateCurrentItem((it) => ({
                                  ...it,
                                  globalPalIdx: pIdx,
                                  pinnedGlobalPal: true,
                                  useAutoRemap: false,
                                  pixels: remapOnGlobalPick
                                    ? remapPixels(it.pixels, it.localPal, targetPal)
                                    : it.pixels,
                                  localPal: [...targetPal],
                                }));
                                setDraftStatus(
                                  `Set '${curItem.name}' to Global P${pIdx}${pIdx >= 4 ? ' (visualization only; promote to P0–P3 before saving)' : ' (locked against auto-merge)'}`
                                );
                              }}
                              title={`Use Global P${pIdx} (${gp.join(', ')}) for this element`}
                              style={{
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'space-between',
                                gap: 4,
                                padding: '3px 6px',
                                borderRadius: 4,
                                background: isActive ? '#0c4a6e' : '#020617',
                                border: isActive
                                  ? pIdx >= 4
                                    ? '1px solid #f59e0b'
                                    : '1px solid #38bdf8'
                                  : pIdx >= 4
                                  ? '1px dashed #475569'
                                  : '1px solid #334155',
                                color: isActive ? '#f0f9ff' : '#cbd5e1',
                                fontSize: 10,
                                fontWeight: 700,
                                cursor: 'pointer',
                              }}
                            >
                              <span>P{pIdx}{isActive && curItem.pinnedGlobalPal ? '✓' : ''}</span>
                              <span style={{ display: 'inline-flex', gap: 2 }}>
                                {gp.map((hx, ci) => (
                                  <span
                                    key={ci}
                                    style={{
                                      width: 9,
                                      height: 9,
                                      borderRadius: 2,
                                      background: nesHexToRgb(hx),
                                      border: '1px solid rgba(255,255,255,0.35)',
                                    }}
                                  />
                                ))}
                              </span>
                            </button>
                          );
                        })}
                      </div>

                      <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="btn-mini"
                          style={{ flex: 1, borderColor: '#22c55e', color: '#86efac', fontWeight: 700 }}
                          onClick={() => {
                            const nextSky = curItem.localPal[0] || sky;
                            const updated = curItem.localPal.map((c, idx) => (idx === 0 ? nextSky : c));
                            setSky(nextSky);
                            setPalettes((prev) =>
                              prev.map((p, idx) =>
                                idx === curItem.globalPalIdx ? updated : [nextSky, p[1], p[2], p[3]]
                              )
                            );
                            updateCurrentItem((it) => ({
                              ...it,
                              pinnedGlobalPal: true,
                              useAutoRemap: false,
                            }));
                            setGlobalConsolidated(true);
                            setDraftStatus(
                              `Updated Global P${curItem.globalPalIdx} to match '${curItem.name}' colors & locked it!`
                            );
                          }}
                          title={`Save this element's 4 colors into Global P${curItem.globalPalIdx}`}
                        >
                          ✓ Set P{curItem.globalPalIdx} = This
                        </button>
                        {curItem.pinnedGlobalPal && (
                          <button
                            type="button"
                            className="btn-mini"
                            onClick={() => {
                              updateCurrentItem((it) => ({ ...it, pinnedGlobalPal: false }));
                              setDraftStatus(`Unlocked '${curItem.name}' for auto-minimization`);
                            }}
                            title="Allow Step 3 palette minimizer to reassign this element automatically"
                          >
                            🔓 Unlock
                          </button>
                        )}
                      </div>
                    </div>

                    {curImg && (
                      <div style={{ display: 'flex', gap: 4, marginTop: 8, alignItems: 'center' }}>
                        {(['rgb', 'luma', 'bayer'] as QuantMethod[]).map((m) => (
                          <button
                            key={m}
                            className={`btn-mini ${curItem.method === m ? 'active' : ''}`}
                            onClick={() =>
                              updateCurrentItem((it) => sampleItemFromImage(it, curImg, { overrideMethod: m }))
                            }
                          >
                            {m.toUpperCase()}
                          </button>
                        ))}
                        <button
                          className="btn-mini"
                          style={{ marginLeft: 'auto' }}
                          onClick={() => updateCurrentItem((it) => sampleItemFromImage(it, curImg))}
                        >
                          ↻ Re-sample
                        </button>
                      </div>
                    )}
                  </div>
                </div>

                {/* RIGHT COLUMN: Pixel Editor */}
                <div
                  style={{
                    background: '#0f172a',
                    border: '1px solid #334155',
                    borderRadius: 6,
                    padding: 10,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                    {([
                      ['pencil', '✏️ Pencil'],
                      ['eraser', '🧹 Eraser'],
                      ['fill', '🪣 Fill'],
                      ['eyedropper', '💉 Pick'],
                      ['stamp', '🖼️ Stamp'],
                      ['role', '🎯 Tile Roles'],
                    ] as Array<[PaintTool, string]>).map(([t, lbl]) => (
                      <button
                        key={t}
                        className={`btn-mini ${paintTool === t ? 'active' : ''}`}
                        style={
                          t === 'role'
                            ? { borderColor: paintTool === 'role' ? '#f59e0b' : '#475569', color: '#fde68a' }
                            : t === 'stamp'
                            ? { borderColor: paintTool === 'stamp' ? '#22d3ee' : '#475569', color: '#67e8f9' }
                            : undefined
                        }
                        title={
                          t === 'role'
                            ? 'Paint collision/physics role per 8×8 tile (e.g. Bridge: top row BG railings + bottom row 1-Way deck)'
                            : t === 'stamp'
                            ? 'Stamp a copied tile or grouped element onto this element canvas'
                            : undefined
                        }
                        onClick={() => setPaintTool(t)}
                      >
                        {lbl}
                      </button>
                    ))}
                    <span style={{ color: '#334155' }}>|</span>
                    <button className="btn-mini" onClick={() => handleFlip('h')}>
                      ↔ Flip H
                    </button>
                    <button className="btn-mini" onClick={() => handleFlip('v')}>
                      ↕ Flip V
                    </button>
                    <button className="btn-mini" onClick={handleUndo} disabled={undoStack.length === 0}>
                      ↩ Undo
                    </button>
                    <label style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 11, marginLeft: 'auto' }}>
                      <input
                        type="checkbox"
                        checked={showPixelGrid}
                        onChange={(e) => setShowPixelGrid(e.target.checked)}
                      />
                      Grid
                    </label>
                    <label style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: 11 }}>
                      Zoom
                      <input
                        type="range"
                        min={4}
                        max={16}
                        value={pixelZoom}
                        onChange={(e) => setPixelZoom(Number(e.target.value))}
                        style={{ width: 68 }}
                      />
                    </label>
                  </div>

                  {/* Outer 8x8 Tile Row/Col Trim Bar (e.g. import 2x2 grass, then strip blank top row -> crisp 2x1!) */}
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 5,
                      flexWrap: 'wrap',
                      background: '#020617',
                      border: '1px solid #1e293b',
                      borderRadius: 5,
                      padding: '4px 8px',
                    }}
                  >
                    <span style={{ fontSize: 10, color: '#94a3b8', fontWeight: 700 }}>Trim 8×8 Tiles:</span>
                    <button
                      className="btn-mini"
                      style={{ borderColor: '#38bdf8', color: '#7dd3fc' }}
                      onClick={() => handleTrimTiles('auto')}
                      title="Automatically remove all completely empty outer 8×8 tile rows & columns (keeps remaining pixels 1:1 without squishing!)"
                    >
                      ✂️ Auto-Trim Empty
                    </button>
                    <button
                      className="btn-mini"
                      disabled={curItem.tilesH <= 1}
                      onClick={() => handleTrimTiles('top')}
                      title="Remove top 8px tile row (shrinks height by 1 tile without rescaling)"
                    >
                      − Top Row
                    </button>
                    <button
                      className="btn-mini"
                      disabled={curItem.tilesH <= 1}
                      onClick={() => handleTrimTiles('bottom')}
                      title="Remove bottom 8px tile row (shrinks height by 1 tile without rescaling)"
                    >
                      − Bot Row
                    </button>
                    <button
                      className="btn-mini"
                      disabled={curItem.tilesW <= 1}
                      onClick={() => handleTrimTiles('left')}
                      title="Remove leftmost 8px tile column (shrinks width by 1 tile without rescaling)"
                    >
                      − Left Col
                    </button>
                    <button
                      className="btn-mini"
                      disabled={curItem.tilesW <= 1}
                      onClick={() => handleTrimTiles('right')}
                      title="Remove rightmost 8px tile column (shrinks width by 1 tile without rescaling)"
                    >
                      − Right Col
                    </button>
                  </div>

                  {/* Pixel Shift Bar (great for creating animation frames: shift X px L/R/U/D & fill edge or wrap!) */}
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 5,
                      flexWrap: 'wrap',
                      background: '#020617',
                      border: '1px solid #1e293b',
                      borderRadius: 5,
                      padding: '4px 8px',
                    }}
                  >
                    <span style={{ fontSize: 10, color: '#94a3b8', fontWeight: 700 }}>Shift Pixels:</span>
                    <input
                      type="number"
                      min={1}
                      max={32}
                      value={shiftAmount}
                      onChange={(e) => setShiftAmount(Math.max(1, Math.min(32, Number(e.target.value) || 1)))}
                      style={{
                        width: 42,
                        padding: '1px 4px',
                        fontSize: 11,
                        background: '#0f172a',
                        color: '#f8fafc',
                        border: '1px solid #334155',
                        borderRadius: 3,
                      }}
                      title="Pixels to shift per click (1..32)"
                    />
                    <span style={{ fontSize: 10, color: '#64748b' }}>px</span>
                    <button
                      className="btn-mini"
                      onClick={() => handleShiftPixels(-1, 0)}
                      title={`Shift ${shiftAmount}px left`}
                    >
                      ← Left
                    </button>
                    <button
                      className="btn-mini"
                      onClick={() => handleShiftPixels(1, 0)}
                      title={`Shift ${shiftAmount}px right`}
                    >
                      → Right
                    </button>
                    <button
                      className="btn-mini"
                      onClick={() => handleShiftPixels(0, -1)}
                      title={`Shift ${shiftAmount}px up`}
                    >
                      ↑ Up
                    </button>
                    <button
                      className="btn-mini"
                      onClick={() => handleShiftPixels(0, 1)}
                      title={`Shift ${shiftAmount}px down`}
                    >
                      ↓ Down
                    </button>
                    <span style={{ color: '#334155' }}>|</span>
                    <span style={{ fontSize: 10, color: '#94a3b8' }}>Fill:</span>
                    {([0, 1, 2, 3] as const).map((ci) => {
                      const [r, g, b] = nesHexToRgb(curItem.localPal[ci]);
                      const isSel = shiftFill === ci;
                      return (
                        <button
                          key={ci}
                          className={`btn-mini ${isSel ? 'active' : ''}`}
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 3,
                            padding: '1px 5px',
                            borderColor: isSel ? '#38bdf8' : '#334155',
                          }}
                          onClick={() => setShiftFill(ci)}
                          title={ci === 0 ? 'Fill exposed pixels with Color 0 (Sky / Transparent)' : `Fill exposed pixels with Color ${ci} (${curItem.localPal[ci]})`}
                        >
                          <span
                            style={{
                              width: 9,
                              height: 9,
                              borderRadius: 2,
                              background: `rgb(${r},${g},${b})`,
                              border: '1px solid rgba(255,255,255,0.45)',
                              display: 'inline-block',
                            }}
                          />
                          <span>{ci === 0 ? '0' : ci}</span>
                        </button>
                      );
                    })}
                    <button
                      className={`btn-mini ${shiftFill === 'wrap' ? 'active' : ''}`}
                      style={{
                        borderColor: shiftFill === 'wrap' ? '#38bdf8' : '#334155',
                        color: shiftFill === 'wrap' ? '#7dd3fc' : undefined,
                      }}
                      onClick={() => setShiftFill('wrap')}
                      title="Wrap pixels seamlessly from the opposite edge (great for water waves & scrolling loops!)"
                    >
                      🔁 Wrap
                    </button>
                  </div>

                  {paintTool === 'stamp' && (
                    <div
                      style={{
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 6,
                        background: '#082f49',
                        border: '1px solid #0284c7',
                        borderRadius: 5,
                        padding: '7px 9px',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                        <span style={{ fontSize: 11, fontWeight: 700, color: '#67e8f9' }}>
                          🖼️ Tile / Group Stamp:
                        </span>
                        {clipboardStamp ? (
                          <>
                            <span
                              className="badge"
                              style={{ background: '#0c4a6e', color: '#e0f2fe', border: '1px solid #38bdf8' }}
                            >
                              {clipboardStamp.name} ({clipboardStamp.tilesW}×{clipboardStamp.tilesH})
                            </span>
                            <button
                              type="button"
                              className="btn-mini"
                              onClick={() => handleFlipStamp('h')}
                              title="Flip active stamp horizontally before stamping"
                            >
                              ↔ Flip
                            </button>
                            <button
                              type="button"
                              className="btn-mini"
                              onClick={() => handleFlipStamp('v')}
                              title="Flip active stamp vertically before stamping"
                            >
                              ↕ Flip
                            </button>
                          </>
                        ) : (
                          <span style={{ fontSize: 11, color: '#bae6fd' }}>
                            Pick an element below or click <strong>📌 Use as Stamp</strong> on any element
                          </span>
                        )}
                        <button
                          type="button"
                          className="btn-mini"
                          style={{ marginLeft: 'auto', borderColor: '#38bdf8', color: '#7dd3fc' }}
                          onClick={() => handleCopyItemAsStamp(curItem)}
                          title="Copy currently edited element as the active stamp"
                        >
                          📌 Stamp = Current
                        </button>
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap', fontSize: 11 }}>
                        <label style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: '#cbd5e1' }}>
                          <span>From this tileset:</span>
                          <select
                            className="select-input"
                            style={{ maxWidth: 165, fontSize: 11 }}
                            value=""
                            onChange={(e) => {
                              const picked = items.find((it) => it.uid === e.target.value);
                              if (picked) handleCopyItemAsStamp(picked);
                            }}
                          >
                            <option value="">-- pick element --</option>
                            {items.map((it, idx) => (
                              <option key={it.uid} value={it.uid}>
                                #{idx + 1} {it.name} ({it.tilesW}×{it.tilesH})
                              </option>
                            ))}
                          </select>
                        </label>

                        <label style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: '#cbd5e1' }}>
                          <span>Or tileset:</span>
                          <select
                            className="select-input"
                            style={{ maxWidth: 150, fontSize: 11 }}
                            value={externalStampThemeId}
                            onChange={(e) => handleLoadExternalStampTheme(e.target.value)}
                          >
                            <option value="">-- other tileset --</option>
                            {themesList
                              .filter((t) => t.custom && t.id !== tsId)
                              .map((t) => (
                                <option key={t.id} value={t.id}>
                                  {t.name} ({t.elements?.length ?? 0})
                                </option>
                              ))}
                          </select>
                        </label>

                        {externalStampThemeId && (
                          <select
                            className="select-input"
                            style={{ maxWidth: 160, fontSize: 11 }}
                            disabled={loadingExternalStamps || externalStampItems.length === 0}
                            value=""
                            onChange={(e) => {
                              const found = externalStampItems[Number(e.target.value)];
                              if (found) activateClipboardStamp(found);
                            }}
                          >
                            <option value="">
                              {loadingExternalStamps ? 'Loading…' : '-- pick external el --'}
                            </option>
                            {externalStampItems.map((el, idx) => (
                              <option key={`${el.name}_${idx}`} value={idx}>
                                {el.name} ({el.tilesW}×{el.tilesH})
                              </option>
                            ))}
                          </select>
                        )}
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', fontSize: 10, color: '#e0f2fe' }}>
                        <label style={{ display: 'inline-flex', alignItems: 'center', gap: 3, cursor: 'pointer' }}>
                          <input
                            type="checkbox"
                            checked={stampSnapGrid}
                            onChange={(e) => setStampSnapGrid(e.target.checked)}
                          />
                          Snap 8×8 Tile Grid
                        </label>
                        <label style={{ display: 'inline-flex', alignItems: 'center', gap: 3, cursor: 'pointer' }}>
                          <input
                            type="checkbox"
                            checked={stampSkipBg}
                            onChange={(e) => setStampSkipBg(e.target.checked)}
                          />
                          Transparent Sky (0)
                        </label>
                        <label style={{ display: 'inline-flex', alignItems: 'center', gap: 3, cursor: 'pointer' }}>
                          <input
                            type="checkbox"
                            checked={stampRemapPal}
                            onChange={(e) => setStampRemapPal(e.target.checked)}
                          />
                          Remap Colors to Target
                        </label>
                        <label style={{ display: 'inline-flex', alignItems: 'center', gap: 3, cursor: 'pointer' }}>
                          <input
                            type="checkbox"
                            checked={stampAutoExpand}
                            onChange={(e) => setStampAutoExpand(e.target.checked)}
                          />
                          Auto-Grow Group ≤8×8
                        </label>
                      </div>
                    </div>
                  )}

                  {paintTool === 'role' && (
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 5,
                        flexWrap: 'wrap',
                        background: '#1e293b',
                        border: '1px solid #f59e0b',
                        borderRadius: 5,
                        padding: '6px 8px',
                      }}
                    >
                      <span style={{ fontSize: 11, fontWeight: 700, color: '#fde68a' }}>
                        8×8 Tile Role Brush:
                      </span>
                      {TILE_ROLE_BRUSHES.map((b) => (
                        <button
                          key={b.value}
                          className={`btn-mini ${activeTileRoleBrush === b.value ? 'active' : ''}`}
                          style={{
                            borderColor: activeTileRoleBrush === b.value ? b.color : '#334155',
                            color: b.color,
                          }}
                          onClick={() => setActiveTileRoleBrush(b.value)}
                        >
                          {b.short}: {b.label}
                        </button>
                      ))}
                      {curItem.cellRoles && (
                        <button
                          className="btn-mini"
                          style={{ marginLeft: 'auto' }}
                          onClick={() => updateCurrentItem((it) => ({ ...it, cellRoles: undefined }))}
                        >
                          Reset to Preset
                        </button>
                      )}
                    </div>
                  )}

                  <div
                    style={{
                      background: '#020617',
                      border: '1px solid #1e293b',
                      borderRadius: 6,
                      padding: 14,
                      minHeight: 320,
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      justifyContent: 'center',
                      overflow: 'auto',
                    }}
                  >
                    <canvas
                      ref={pixelCanvasRef}
                      style={{
                        imageRendering: 'pixelated',
                        cursor: paintTool === 'eyedropper' ? 'copy' : 'crosshair',
                        border: '1px solid #475569',
                      }}
                      onContextMenu={(e) => e.preventDefault()}
                      onMouseDown={handlePixelMouseDown}
                      onMouseMove={handlePixelMouseMove}
                      onMouseUp={handlePixelMouseUp}
                      onMouseLeave={() => {
                        setHoverPixel(null);
                        handlePixelMouseUp();
                      }}
                    />
                    <div style={{ marginTop: 8, fontSize: 11, color: '#94a3b8' }}>
                      Grouped Element: <strong>{curItem.tilesW}×{curItem.tilesH} tiles</strong> ({curItem.tilesW * 8}×
                      {curItem.tilesH * 8} px) · Left-click paint · Right-click erase · Gold lines = 8×8 tiles
                      {(curItem.role === 'slope_l' || curItem.role === 'slope_r') &&
                        ' · Dashed purple line = 45° walkable diagonal surface'}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ==================== STEP 3: GLOBAL NES PALETTE CONSOLIDATION ==================== */}
          {step === 3 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div
                style={{
                  background: '#0f172a',
                  border: '1px solid #334155',
                  borderRadius: 6,
                  padding: 12,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 10,
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                  <div>
                    <div style={{ fontSize: 13, fontWeight: 700, color: '#f8fafc' }}>
                      NES Background Palettes (1 Shared Sky + {palettes.length} Subpalette{palettes.length === 1 ? '' : 's'} — 4 Max for ROM Save)
                    </div>
                    <div style={{ fontSize: 11, color: '#94a3b8' }}>
                      Add &gt;4 palettes or copy from other tilesets to visualize &amp; compare, then promote/trim/minimize to ≤4 (P0–P3) to validate!
                    </div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                    <button
                      className="btn-mini"
                      style={{ borderColor: '#38bdf8', color: '#7dd3fc' }}
                      onClick={handleAddPalette}
                      title="Add another palette slot (P4+) for comparing & visualizing colors"
                    >
                      ➕ Add Palette (P{palettes.length})
                    </button>
                    {palettes.length > 4 && usedOverP3Count === 0 && (
                      <button
                        className="btn-mini"
                        style={{ borderColor: '#f59e0b', color: '#fde68a' }}
                        onClick={handleTrimExtraPalettes}
                        title="Remove unused visualization palettes above P3 so tileset validates for NES ROM export"
                      >
                        ✂️ Trim Unused &gt;P3
                      </button>
                    )}
                    <button
                      className="btn-mini active"
                      onClick={() => runMinimizePalettes()}
                      title="Minimize total unique NES colors and active subpalettes across all kept elements into ≤4"
                    >
                      🗜️ Minimize Colors &amp; Palettes
                    </button>
                    <span
                      className="badge"
                      style={{
                        background: paletteValidationError ? '#78350f' : '#14532d',
                        color: paletteValidationError ? '#fde68a' : '#86efac',
                        fontSize: 11,
                      }}
                      title={paletteValidationError || 'Within NES hardware 4-subpalette limit'}
                    >
                      {palettes.length <= 4 && usedOverP3Count === 0
                        ? `✓ ${palettes.length}/4 Pals (Valid)`
                        : `⚠ ${palettes.length}/4 Pals (Visual Only)`}
                    </span>
                    <span
                      className="badge"
                      style={{
                        background: chrBudget.uniqueCount > chrBudget.maxSlots ? '#7f1d1d' : '#1e293b',
                        color: chrBudget.uniqueCount > chrBudget.maxSlots ? '#fecaca' : '#86efac',
                        fontSize: 11,
                      }}
                    >
                      CHR Budget: {chrBudget.uniqueCount} / {chrBudget.maxSlots} unique 8×8 tiles
                    </span>
                  </div>
                </div>

                {paletteValidationError && (
                  <div
                    style={{
                      padding: '6px 10px',
                      background: '#451a03',
                      border: '1px solid #f59e0b',
                      borderRadius: 5,
                      color: '#fde68a',
                      fontSize: 11,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 8,
                    }}
                  >
                    <span>⚠️ {paletteValidationError}</span>
                  </div>
                )}

                {/* Copy / Import Palettes From Another Tileset */}
                {(() => {
                  const otherSources = themesList.filter((t) => t.id !== currentSavedId);
                  const effSource =
                    otherSources.find((t) => t.id === palCopySourceId) ?? otherSources[0] ?? null;
                  if (!effSource || !effSource.palettes?.length) return null;
                  const safeDstIdx = Math.min(palCopyTargetSlot, palettes.length - 1);
                  return (
                    <div
                      style={{
                        background: '#020617',
                        border: '1px solid #1e293b',
                        borderRadius: 5,
                        padding: '8px 10px',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 6,
                        fontSize: 11,
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                        <span style={{ color: '#7dd3fc', fontWeight: 700 }}>
                          📋 Copy Palettes from Tileset:
                        </span>
                        <select
                          className="select-input"
                          style={{ fontSize: 11 }}
                          value={effSource.id}
                          onChange={(e) => setPalCopySourceId(e.target.value)}
                        >
                          {otherSources.map((t) => (
                            <option key={t.id} value={t.id}>
                              {t.name} ({t.custom ? 'Custom' : 'Built-in'})
                            </option>
                          ))}
                        </select>
                        <label style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: '#94a3b8' }}>
                          <input
                            type="checkbox"
                            checked={palCopySky}
                            onChange={(e) => setPalCopySky(e.target.checked)}
                          />
                          Copy Sky
                        </label>
                        <span style={{ color: '#64748b' }}>|</span>
                        <span style={{ color: '#94a3b8' }}>Replace Target:</span>
                        <select
                          className="select-input"
                          style={{ fontSize: 11 }}
                          value={safeDstIdx}
                          onChange={(e) => setPalCopyTargetSlot(Number(e.target.value))}
                        >
                          {palettes.map((_, i) => (
                            <option key={i} value={i}>
                              P{i}
                            </option>
                          ))}
                        </select>
                        <button
                          className="btn-mini"
                          style={{ marginLeft: 'auto', borderColor: '#38bdf8', color: '#7dd3fc' }}
                          onClick={() => {
                            const srcPals = effSource.palettes;
                            if (!srcPals || srcPals.length === 0) return;
                            const nextSky = palCopySky ? (effSource.defaultSky || srcPals[0][0]) : sky;
                            if (palCopySky) setSky(nextSky);
                            const appended = srcPals.map((sp) => [nextSky, sp[1], sp[2], sp[3]]);
                            setPalettes((prev) => [
                              ...prev.map((p) => [nextSky, p[1], p[2], p[3]]),
                              ...appended,
                            ]);
                            setDraftStatus(`Appended ${appended.length} palette(s) from '${effSource.name}' for visualization`);
                          }}
                          title="Append all subpalettes from this tileset as extra visualization palettes"
                        >
                          + Append All
                        </button>
                        <button
                          className="btn-mini"
                          style={{ borderColor: '#f59e0b', color: '#fde68a' }}
                          onClick={() => {
                            const srcPals = effSource.palettes;
                            if (!srcPals || srcPals.length === 0) return;
                            const nextSky = palCopySky ? (effSource.defaultSky || srcPals[0][0]) : sky;
                            if (palCopySky) setSky(nextSky);
                            const replaced = srcPals.map((sp) => [nextSky, sp[1], sp[2], sp[3]]);
                            setPalettes(replaced);
                            setItems((prev) =>
                              prev.map((it) => ({
                                ...it,
                                globalPalIdx: Math.min(it.globalPalIdx, replaced.length - 1),
                              }))
                            );
                            setDraftStatus(`Replaced palettes with '${effSource.name}'`);
                          }}
                          title="Replace all current palettes with this tileset's palettes"
                        >
                          ⇄ Replace All
                        </button>
                      </div>

                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        {effSource.palettes.map((sp, spIdx) => (
                          <div
                            key={spIdx}
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: 4,
                              background: '#0f172a',
                              border: '1px solid #334155',
                              borderRadius: 4,
                              padding: '3px 6px',
                            }}
                          >
                            <span style={{ fontWeight: 700, color: '#cbd5e1', fontSize: 10 }}>P{spIdx}</span>
                            {sp.map((hx, ci) => (
                              <span
                                key={ci}
                                title={`${hx}`}
                                style={{
                                  width: 11,
                                  height: 11,
                                  borderRadius: 2,
                                  background: nesHexToRgb(hx),
                                  border: '1px solid rgba(255,255,255,0.35)',
                                }}
                              />
                            ))}
                            <button
                              className="btn-mini"
                              style={{ padding: '1px 5px', fontSize: 9 }}
                              onClick={() => {
                                const nextSky = palCopySky ? (effSource.defaultSky || sp[0]) : sky;
                                if (palCopySky) setSky(nextSky);
                                setPalettes((prev) => [
                                  ...prev.map((p) => [nextSky, p[1], p[2], p[3]]),
                                  [nextSky, sp[1], sp[2], sp[3]],
                                ]);
                                setDraftStatus(`Added '${effSource.name}' P${spIdx} as P${palettes.length}`);
                              }}
                              title={`Append ${effSource.name} P${spIdx} as a new scratch palette P${palettes.length}`}
                            >
                              + Add
                            </button>
                            <button
                              className="btn-mini"
                              style={{ padding: '1px 5px', fontSize: 9, borderColor: '#f59e0b', color: '#fde68a' }}
                              onClick={() => {
                                const nextSky = palCopySky ? (effSource.defaultSky || sp[0]) : sky;
                                if (palCopySky) setSky(nextSky);
                                handleReplacePaletteWithColors(
                                  safeDstIdx,
                                  [nextSky, sp[1], sp[2], sp[3]],
                                  `'${effSource.name}' P${spIdx}`
                                );
                              }}
                              title={`Replace current P${safeDstIdx} with ${effSource.name} P${spIdx}`}
                            >
                              ⇄ P{safeDstIdx}
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                })()}

                {/* Minimization Algorithm Controls */}
                <div
                  style={{
                    background: '#020617',
                    border: '1px solid #1e293b',
                    borderRadius: 5,
                    padding: '7px 10px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    flexWrap: 'wrap',
                    gap: 10,
                    fontSize: 11,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 5, flexWrap: 'wrap' }}>
                    <span style={{ color: '#94a3b8', fontWeight: 600 }}>Max Palettes:</span>
                    {([
                      [1, '1'],
                      [2, '2'],
                      [3, '3'],
                      [4, '≤4 (Auto)'],
                    ] as Array<[1 | 2 | 3 | 4, string]>).map(([val, lbl]) => (
                      <button
                        key={val}
                        className={`btn-mini ${minMaxPalettes === val ? 'active' : ''}`}
                        style={{ padding: '2px 7px', fontSize: 10 }}
                        onClick={() => {
                          setMinMaxPalettes(val);
                          runMinimizePalettes(val, minMergeStrength);
                        }}
                      >
                        {lbl}
                      </button>
                    ))}
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                    <span style={{ color: '#94a3b8', fontWeight: 600 }}>Color Merge:</span>
                    {([
                      [0, 'Exact'],
                      [25, 'Tight'],
                      [45, 'Balanced'],
                      [75, 'Minimal'],
                    ] as Array<[number, string]>).map(([sVal, sLbl]) => (
                      <button
                        key={sLbl}
                        className={`btn-mini ${minMergeStrength === sVal ? 'active' : ''}`}
                        style={{ padding: '2px 7px', fontSize: 10 }}
                        onClick={() => {
                          setMinMergeStrength(sVal);
                          runMinimizePalettes(minMaxPalettes, sVal);
                        }}
                      >
                        {sLbl}
                      </button>
                    ))}
                    <input
                      type="range"
                      min={0}
                      max={100}
                      step={5}
                      value={minMergeStrength}
                      onChange={(e) => {
                        const next = Number(e.target.value);
                        setMinMergeStrength(next);
                        runMinimizePalettes(minMaxPalettes, next);
                      }}
                      title={`Color merge aggressiveness: ${minMergeStrength}%`}
                      style={{ width: 84, accentColor: '#facc15', cursor: 'pointer' }}
                    />
                    <span style={{ color: '#fde047', fontSize: 10, minWidth: 28, textAlign: 'right' }}>
                      {minMergeStrength}%
                    </span>
                  </div>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '150px repeat(auto-fill, minmax(195px, 1fr))', gap: 8 }}>
                  <div style={{ background: '#1e293b', border: '1px solid #475569', borderRadius: 5, padding: 8 }}>
                    <div style={{ fontSize: 11, fontWeight: 700, color: '#7dd3fc', marginBottom: 4 }}>
                      Universal Sky (C0)
                    </div>
                    <button
                      onClick={() => {
                        setEditingGlobalSlot(null);
                        setEditingSkyPicker((v) => !v);
                      }}
                      style={{
                        width: '100%',
                        height: 32,
                        background: nesHexToRgb(sky),
                        border: editingSkyPicker ? '2px solid #facc15' : '1px solid #64748b',
                        borderRadius: 4,
                        cursor: 'pointer',
                        color: '#fff',
                        textShadow: '0 1px 2px #000',
                        fontWeight: 700,
                        fontSize: 11,
                      }}
                    >
                      {sky}
                    </button>
                  </div>

                  {palettes.map((pal, pIdx) => {
                    const elCount = colorOverview.palElemCounts[pIdx] ?? 0;
                    const isUsed = elCount > 0;
                    const isScratch = pIdx >= 4;
                    return (
                      <div
                        key={pIdx}
                        style={{
                          background: '#1e293b',
                          border: isScratch
                            ? '1px dashed #f59e0b'
                            : isUsed
                            ? '1px solid #475569'
                            : '1px dashed #334155',
                          borderRadius: 5,
                          padding: 8,
                          opacity: isUsed || isScratch ? 1 : 0.72,
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4, gap: 4 }}>
                          <span style={{ fontSize: 11, fontWeight: 700, color: isScratch ? '#fde68a' : '#e2e8f0' }}>
                            P{pIdx}{isScratch ? ' (Visual)' : ''}
                          </span>
                          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                            <span
                              style={{
                                fontSize: 9,
                                fontWeight: 700,
                                padding: '1px 5px',
                                borderRadius: 3,
                                background: isUsed ? '#14532d' : '#0f172a',
                                color: isUsed ? '#86efac' : '#64748b',
                              }}
                            >
                              {isUsed ? `${elCount} el` : 'Unused'}
                            </span>
                            {pIdx > 0 && (
                              <button
                                className="btn-mini"
                                style={{ padding: '0 4px', fontSize: 9 }}
                                onClick={() => handleSwapPalettes(pIdx, pIdx - 1)}
                                title={`Swap P${pIdx} ↔ P${pIdx - 1}`}
                              >
                                ←
                              </button>
                            )}
                            {pIdx < palettes.length - 1 && (
                              <button
                                className="btn-mini"
                                style={{ padding: '0 4px', fontSize: 9 }}
                                onClick={() => handleSwapPalettes(pIdx, pIdx + 1)}
                                title={`Swap P${pIdx} ↔ P${pIdx + 1}`}
                              >
                                →
                              </button>
                            )}
                            {palettes.length > 1 && (
                              <button
                                className="btn-mini"
                                style={{ padding: '0 4px', fontSize: 9, borderColor: '#7f1d1d', color: '#fca5a5' }}
                                onClick={() => handleRemovePalette(pIdx)}
                                title={`Remove subpalette P${pIdx}`}
                              >
                                ✕
                              </button>
                            )}
                          </div>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 4 }}>
                          {pal.map((hx, cIdx) => {
                            const isLockedSky = cIdx === 0;
                            const isEd = editingGlobalSlot?.pal === pIdx && editingGlobalSlot?.idx === cIdx;
                            return (
                              <button
                                key={cIdx}
                                disabled={isLockedSky}
                                onClick={() => {
                                  setEditingSkyPicker(false);
                                  setEditingGlobalSlot(isEd ? null : { pal: pIdx, idx: cIdx });
                                }}
                                style={{
                                  height: 32,
                                  background: nesHexToRgb(hx),
                                  border: isEd ? '2px solid #facc15' : '1px solid #64748b',
                                  borderRadius: 4,
                                  cursor: isLockedSky ? 'not-allowed' : 'pointer',
                                  opacity: isLockedSky ? 0.7 : 1,
                                  color: '#fff',
                                  textShadow: '0 1px 2px #000',
                                  fontSize: 9,
                                  fontWeight: 700,
                                }}
                              >
                                {isLockedSky ? 'SKY' : hx}
                              </button>
                            );
                          })}
                        </div>
                        {palettes.length > 1 && (
                          <div style={{ display: 'flex', gap: 3, marginTop: 5, alignItems: 'center' }}>
                            <select
                              className="select-input"
                              style={{ flex: 1, fontSize: 9, padding: '1px 3px' }}
                              value=""
                              onChange={(e) => {
                                const srcIdx = Number(e.target.value);
                                if (!Number.isNaN(srcIdx) && palettes[srcIdx]) {
                                  handleReplacePaletteWithColors(pIdx, palettes[srcIdx], `P${srcIdx}`);
                                }
                              }}
                            >
                              <option value="">Replace P{pIdx} from…</option>
                              {palettes.map((_, oi) =>
                                oi !== pIdx ? (
                                  <option key={oi} value={oi}>
                                    Copy P{oi} into P{pIdx}
                                  </option>
                                ) : null
                              )}
                            </select>
                            {isScratch && (
                              <button
                                className="btn-mini"
                                style={{ fontSize: 9, padding: '1px 5px', borderColor: '#f59e0b', color: '#fde68a' }}
                                onClick={() => handleSwapPalettes(pIdx, Math.min(3, palettes.length - 1))}
                                title="Swap this scratch palette into hardware slot P3"
                              >
                                ⇄ P3
                              </button>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>

                {(editingSkyPicker || editingGlobalSlot) && (
                  <div style={{ background: '#020617', border: '1px solid #facc15', borderRadius: 5, padding: 8 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6, fontSize: 11 }}>
                      <span style={{ color: '#fde047', fontWeight: 700 }}>
                        {editingSkyPicker
                          ? 'Choose Universal Sky / BG Color (Index 0 for all 4 subpalettes):'
                          : `Choose NES 2C02 color for Subpalette P${editingGlobalSlot!.pal} · Color ${editingGlobalSlot!.idx}:`}
                      </span>
                      <button
                        className="btn-mini"
                        onClick={() => {
                          setEditingSkyPicker(false);
                          setEditingGlobalSlot(null);
                        }}
                      >
                        Done
                      </button>
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(14, 1fr)', gap: 3 }}>
                      {NES_MASTER_PALETTE.map((mc) => (
                        <button
                          key={mc.hex}
                          title={`${mc.hex} (${mc.rgb})`}
                          onClick={() => {
                            if (editingSkyPicker) {
                              syncSkyToPalettes(mc.hex);
                              setEditingSkyPicker(false);
                            } else if (editingGlobalSlot) {
                              setPalettes((prev) =>
                                prev.map((p, pi) =>
                                  pi === editingGlobalSlot.pal
                                    ? p.map((v, ci) => (ci === editingGlobalSlot.idx ? mc.hex : v))
                                    : p
                                )
                              );
                              setEditingGlobalSlot(null);
                            }
                          }}
                          style={{
                            height: 20,
                            background: mc.rgb,
                            border: '1px solid #334155',
                            borderRadius: 2,
                            cursor: 'pointer',
                            fontSize: 8,
                            color: '#fff',
                            textShadow: '0 1px 2px #000',
                          }}
                        >
                          {mc.hex.slice(2)}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Simple Overview of Step-2 Chosen Colors -> Merged Global Colors */}
              <div
                style={{
                  background: '#0f172a',
                  border: '1px solid #334155',
                  borderRadius: 6,
                  padding: '10px 12px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 8,
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <span style={{ fontSize: 12, fontWeight: 700, color: '#f8fafc' }}>
                      🎨 Color Merge Overview (Step 2 → Global)
                    </span>
                    <span className="badge" style={{ background: '#1e293b', color: '#cbd5e1', fontSize: 10 }}>
                      Step 2: {colorOverview.sourceColorCount} color{colorOverview.sourceColorCount === 1 ? '' : 's'}
                    </span>
                    <span style={{ color: '#64748b', fontSize: 11 }}>→</span>
                    <span className="badge" style={{ background: '#1e293b', color: '#7dd3fc', fontSize: 10 }}>
                      Global: {colorOverview.mergedColorCount} color{colorOverview.mergedColorCount === 1 ? '' : 's'} in{' '}
                      {colorOverview.activePaletteCount}/4 palette{colorOverview.activePaletteCount === 1 ? '' : 's'}
                    </span>
                    {colorOverview.sourceColorCount > colorOverview.mergedColorCount && (
                      <span className="badge" style={{ background: '#14532d', color: '#86efac', fontSize: 10 }}>
                        −{colorOverview.sourceColorCount - colorOverview.mergedColorCount} reduced
                      </span>
                    )}
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    {overviewFilterHex && (
                      <button
                        className="btn-mini active"
                        style={{ fontSize: 10, padding: '2px 7px' }}
                        onClick={() => setOverviewFilterHex(null)}
                      >
                        Filter: {overviewFilterHex} ✕
                      </button>
                    )}
                    <button
                      className="btn-mini"
                      style={{ fontSize: 10, padding: '2px 8px' }}
                      onClick={() => setShowColorOverview((v) => !v)}
                    >
                      {showColorOverview ? '▾ Hide' : '▸ Show'}
                    </button>
                  </div>
                </div>

                {showColorOverview && (
                  <>
                    {colorOverview.srcEntries.length === 0 ? (
                      <div style={{ fontSize: 11, color: '#64748b' }}>
                        No foreground colors drawn in kept elements yet.
                      </div>
                    ) : (
                      <>
                        <div
                          style={{
                            display: 'grid',
                            gridTemplateColumns: 'repeat(auto-fill, minmax(265px, 1fr))',
                            gap: 6,
                            maxHeight: 220,
                            overflowY: 'auto',
                            paddingRight: 2,
                          }}
                        >
                          {colorOverview.srcEntries.map((entry) => {
                            const isSelected = overviewFilterHex === entry.srcHex;
                            return (
                              <div
                                key={entry.srcHex}
                                onClick={() =>
                                  setOverviewFilterHex((prev) => (prev === entry.srcHex ? null : entry.srcHex))
                                }
                                title={`Click to filter elements using ${entry.srcHex} (${entry.elementNames.join(', ')})`}
                                style={{
                                  background: isSelected ? '#1e293b' : '#020617',
                                  border: isSelected ? '1px solid #facc15' : '1px solid #1e293b',
                                  borderRadius: 5,
                                  padding: '5px 8px',
                                  display: 'flex',
                                  alignItems: 'center',
                                  justifyContent: 'space-between',
                                  gap: 8,
                                  cursor: 'pointer',
                                  fontSize: 10,
                                }}
                              >
                                {/* Chosen Step-2 color */}
                                <div style={{ display: 'flex', alignItems: 'center', gap: 6, minWidth: 94 }}>
                                  <span
                                    style={{
                                      width: 16,
                                      height: 16,
                                      borderRadius: 3,
                                      background: nesHexToRgb(entry.srcHex),
                                      border: '1px solid #64748b',
                                      flexShrink: 0,
                                    }}
                                  />
                                  <div style={{ lineHeight: 1.15 }}>
                                    <div style={{ fontWeight: 700, color: '#f8fafc' }}>{entry.srcHex}</div>
                                    <div style={{ fontSize: 9, color: '#94a3b8' }}>
                                      {entry.elementUids.size} el · {entry.totalPixels}px
                                    </div>
                                  </div>
                                </div>

                                <span style={{ color: '#64748b', fontWeight: 700, flexShrink: 0 }}>→</span>

                                {/* Merged target color(s) */}
                                <div
                                  style={{
                                    display: 'flex',
                                    flexWrap: 'wrap',
                                    alignItems: 'center',
                                    justifyContent: 'flex-end',
                                    gap: 4,
                                    flex: 1,
                                  }}
                                >
                                  {entry.targets.map((t) => (
                                    <span
                                      key={t.dstHex}
                                      title={`${t.elementNames.join(', ')} (${t.pixels}px)`}
                                      style={{
                                        display: 'inline-flex',
                                        alignItems: 'center',
                                        gap: 4,
                                        background: '#0f172a',
                                        border: t.isExact ? '1px solid #166534' : '1px solid #475569',
                                        borderRadius: 4,
                                        padding: '2px 5px',
                                      }}
                                    >
                                      <span
                                        style={{
                                          width: 11,
                                          height: 11,
                                          borderRadius: 2,
                                          background: nesHexToRgb(t.dstHex),
                                          border: '1px solid #64748b',
                                        }}
                                      />
                                      <span style={{ fontWeight: 700, color: t.isExact ? '#86efac' : '#fde047' }}>
                                        {t.dstHex}
                                      </span>
                                      <span style={{ color: '#94a3b8', fontSize: 9 }}>
                                        {t.palIdxs.map((p) => `P${p}`).join(',')}
                                      </span>
                                      {t.isExact && (
                                        <span style={{ color: '#4ade80', fontSize: 9 }} title="Exact match">
                                          ✓
                                        </span>
                                      )}
                                    </span>
                                  ))}
                                </div>
                              </div>
                            );
                          })}
                        </div>

                        {/* Surviving global colors summary */}
                        <div
                          style={{
                            borderTop: '1px solid #1e293b',
                            paddingTop: 6,
                            display: 'flex',
                            alignItems: 'center',
                            flexWrap: 'wrap',
                            gap: 5,
                            fontSize: 10,
                          }}
                        >
                          <span style={{ color: '#94a3b8', fontWeight: 600, marginRight: 2 }}>
                            Global colors ({colorOverview.mergedColorCount}):
                          </span>
                          {colorOverview.globalColors.map((gc) => {
                            const isSel = overviewFilterHex === gc.dstHex;
                            const mergedOther = gc.fromSrcHexes.filter((h) => h !== gc.dstHex);
                            return (
                              <button
                                key={gc.dstHex}
                                onClick={() =>
                                  setOverviewFilterHex((prev) => (prev === gc.dstHex ? null : gc.dstHex))
                                }
                                title={`Used in ${gc.palIdxs.map((p) => `P${p}`).join(', ')} · from Step-2: ${gc.fromSrcHexes.join(', ')}`}
                                style={{
                                  display: 'inline-flex',
                                  alignItems: 'center',
                                  gap: 4,
                                  background: isSel ? '#1e293b' : '#020617',
                                  border: isSel ? '1px solid #facc15' : '1px solid #334155',
                                  borderRadius: 4,
                                  padding: '2px 6px',
                                  color: '#e2e8f0',
                                  cursor: 'pointer',
                                  fontSize: 10,
                                }}
                              >
                                <span
                                  style={{
                                    width: 10,
                                    height: 10,
                                    borderRadius: 2,
                                    background: nesHexToRgb(gc.dstHex),
                                    border: '1px solid #64748b',
                                  }}
                                />
                                <strong>{gc.dstHex}</strong>
                                <span style={{ color: '#7dd3fc', fontSize: 9 }}>
                                  {gc.palIdxs.map((p) => `P${p}`).join(',')}
                                </span>
                                {mergedOther.length > 0 && (
                                  <span style={{ color: '#94a3b8', fontSize: 9 }}>
                                    ← {mergedOther.join(',')}
                                  </span>
                                )}
                              </button>
                            );
                          })}
                        </div>
                      </>
                    )}
                  </>
                )}
              </div>

              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                  <span style={{ fontSize: 12, fontWeight: 700, color: '#cbd5e1' }}>
                    Live Preview of All {keptElementsWithFinalPixels.length} Kept Elements
                  </span>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button className="btn-mini" onClick={() => setStep(1)}>
                      ➕ Add / Merge More
                    </button>
                    <button
                      className="btn-mini active"
                      disabled={keptElementsWithFinalPixels.length === 0 || chrBudget.uniqueCount > chrBudget.maxSlots}
                      onClick={() => setStep(4)}
                    >
                      Next: Name &amp; Save Tileset →
                    </button>
                  </div>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(175px, 1fr))', gap: 8 }}>
                  {keptElementsWithFinalPixels
                    .filter(({ item, targetPal }) => {
                      if (!overviewFilterHex) return true;
                      const counts = countPixelIndices(item.pixels);
                      const map = item.useAutoRemap
                        ? computeIndexRemap(item.localPal, targetPal, counts)
                        : ([0, 1, 2, 3] as [number, number, number, number]);
                      for (let c = 1; c <= 3; c++) {
                        if (counts[c] <= 0) continue;
                        if (normalizeNesHex(item.localPal[c] ?? '') === overviewFilterHex) return true;
                        if (normalizeNesHex(targetPal[map[c]] ?? '') === overviewFilterHex) return true;
                      }
                      return false;
                    })
                    .map(({ item, targetPal, finalPixels }) => {
                    const realIdx = items.findIndex((x) => x.uid === item.uid);
                    const roleInfo = ROLE_OPTIONS.find((r) => r.value === item.role);
                    return (
                      <div
                        key={item.uid}
                        style={{
                          background: '#0f172a',
                          border: '1px solid #334155',
                          borderRadius: 6,
                          padding: 8,
                          display: 'flex',
                          flexDirection: 'column',
                          gap: 6,
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 11 }}>
                          <strong style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {item.name}
                          </strong>
                          <span style={{ color: roleInfo?.color ?? '#94a3b8', flexShrink: 0, fontSize: 10 }}>
                            {item.tilesW}×{item.tilesH} · {chrBudget.perItemUnique[item.uid] ?? 0}t
                          </span>
                        </div>

                        <div
                          style={{
                            minHeight: 82,
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            background: '#020617',
                            borderRadius: 4,
                            padding: 4,
                          }}
                        >
                          <ElementThumbCanvas pixels={finalPixels} pal4Hex={targetPal} maxPx={88} />
                        </div>

                        <div style={{ display: 'grid', gridTemplateColumns: `repeat(${Math.min(6, palettes.length)}, 1fr)`, gap: 3 }}>
                          {palettes.map((_, p) => (
                            <button
                              key={p}
                              className={`btn-mini ${item.globalPalIdx === p ? 'active' : ''}`}
                              style={{
                                padding: '2px 0',
                                fontSize: 10,
                                borderColor: p >= 4 && item.globalPalIdx === p ? '#f59e0b' : undefined,
                              }}
                              onClick={() =>
                                setItems((prev) =>
                                  prev.map((x) =>
                                    x.uid === item.uid ? { ...x, globalPalIdx: p, pinnedGlobalPal: true } : x
                                  )
                                )
                              }
                              title={p >= 4 ? `Visualize with scratch palette P${p}` : `Assign Global Palette P${p}`}
                            >
                              P{p}
                            </button>
                          ))}
                        </div>

                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: 10 }}>
                          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 3, color: '#94a3b8' }}>
                            <input
                              type="checkbox"
                              checked={item.useAutoRemap}
                              onChange={(e) =>
                                setItems((prev) =>
                                  prev.map((x) => (x.uid === item.uid ? { ...x, useAutoRemap: e.target.checked } : x))
                                )
                              }
                            />
                            Remap
                          </label>
                          <div style={{ display: 'flex', gap: 4 }}>
                            <button
                              className="btn-mini"
                              style={{ fontSize: 10, padding: '1px 5px' }}
                              onClick={() => {
                                if (realIdx >= 0) {
                                  setCurrentIdx(realIdx);
                                  setStep(2);
                                }
                              }}
                            >
                              ✏️ Edit
                            </button>
                            <button
                              className="btn-mini"
                              style={{ fontSize: 10, padding: '1px 5px' }}
                              onClick={() =>
                                setItems((prev) =>
                                  prev.map((x) => (x.uid === item.uid ? { ...x, status: 'skipped' } : x))
                                )
                              }
                            >
                              ✕
                            </button>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}

          {/* ==================== STEP 4: SAVE AS REUSABLE TILESET ==================== */}
          {step === 4 && (
            <div style={{ maxWidth: 680, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div
                style={{
                  background: '#0f172a',
                  border: '1px solid #334155',
                  borderRadius: 8,
                  padding: 16,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 12,
                }}
              >
                <h3 style={{ margin: 0, fontSize: 15 }}>💾 Save Custom NES Tileset &amp; Grouped Elements</h3>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                  <label style={{ fontSize: 12, color: '#cbd5e1' }}>
                    Display Name
                    <input
                      className="text-input"
                      style={{ width: '100%', marginTop: 4 }}
                      value={tsName}
                      onChange={(e) => {
                        setTsName(e.target.value);
                        setTsId(slugify(e.target.value, 'custom_tileset'));
                      }}
                    />
                  </label>
                  <label style={{ fontSize: 12, color: '#cbd5e1' }}>
                    Tileset ID (lowercase_slug)
                    <input
                      className="text-input"
                      style={{ width: '100%', marginTop: 4 }}
                      value={tsId}
                      onChange={(e) => setTsId(e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, ''))}
                    />
                  </label>
                </div>

                <label style={{ fontSize: 12, color: '#cbd5e1' }}>
                  Base Theme (supplies HUD font &amp; fallback default tiles)
                  <select
                    className="select-input"
                    style={{ width: '100%', marginTop: 4 }}
                    value={baseTheme}
                    onChange={(e) => setBaseTheme(e.target.value)}
                  >
                    {themesList
                      .filter((t) => !t.custom)
                      .map((t) => (
                        <option key={t.id} value={t.id}>
                          {t.name} (CHR #{t.chr0})
                        </option>
                      ))}
                  </select>
                </label>

                <div
                  style={{
                    background: '#020617',
                    border: '1px solid #1e293b',
                    borderRadius: 6,
                    padding: 12,
                    fontSize: 12,
                    display: 'grid',
                    gridTemplateColumns: 'repeat(3, 1fr)',
                    gap: 8,
                  }}
                >
                  <div>
                    <div style={{ color: '#94a3b8', fontSize: 11 }}>Grouped Elements</div>
                    <div style={{ fontSize: 18, fontWeight: 700, color: '#86efac' }}>
                      {keptElementsWithFinalPixels.length}
                    </div>
                  </div>
                  <div>
                    <div style={{ color: '#94a3b8', fontSize: 11 }}>Unique 8×8 CHR Tiles</div>
                    <div style={{ fontSize: 18, fontWeight: 700, color: '#7dd3fc' }}>
                      {chrBudget.uniqueCount} / {chrBudget.maxSlots}
                    </div>
                  </div>
                  <div>
                    <div style={{ color: '#94a3b8', fontSize: 11 }}>Target CHR Bank</div>
                    <div style={{ fontSize: 18, fontWeight: 700, color: '#fde047' }}>
                      #{themesList.find((t) => t.id === tsId)?.chr0 ?? freeBanks[0] ?? 'FULL'}
                    </div>
                  </div>
                </div>

                {paletteValidationError && (
                  <div
                    style={{
                      background: '#451a03',
                      border: '1px solid #f59e0b',
                      borderRadius: 6,
                      padding: 10,
                      fontSize: 12,
                      color: '#fde68a',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 8,
                    }}
                  >
                    <span>⚠️ {paletteValidationError}</span>
                    {usedOverP3Count === 0 && (
                      <button className="btn-mini" onClick={handleTrimExtraPalettes}>
                        ✂️ Trim Unused &gt;P3
                      </button>
                    )}
                  </div>
                )}

                <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 4 }}>
                  <button className="btn-mini" onClick={() => setStep(3)}>
                    ← Back to Palette
                  </button>
                  <button
                    className="btn-mini active"
                    style={{
                      background: '#15803d',
                      borderColor: '#22c55e',
                      color: '#fff',
                      padding: '8px 18px',
                      fontSize: 13,
                      fontWeight: 700,
                    }}
                    disabled={saving || keptElementsWithFinalPixels.length === 0 || Boolean(paletteValidationError)}
                    onClick={handleFinalSave}
                    title={paletteValidationError || undefined}
                  >
                    {saving ? '⏳ Packing CHR & Exporting…' : '💾 Save Tileset & Use in Level Editor'}
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
