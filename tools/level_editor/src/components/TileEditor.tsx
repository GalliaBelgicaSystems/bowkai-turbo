import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { BG_THEMES, BgThemeDef } from '../model/Arena';
import {
  ChrBankCatalogItem,
  ChrBankData,
  RepoAssetItem,
  fetchChrBank,
  fetchChrBanks,
  fetchRepoAssets,
  fetchTilesets,
  revertChrSlots,
  saveChrTile,
  setTilesetElementPalette,
  transferTilesetElements,
} from '../io/api';
import { PngImportWizard } from './PngImportWizard';
import { ShiftFillMode, shiftPixelGrid } from '../utils/nesColor';

type TileTool = 'pencil' | 'eraser' | 'fill' | 'eyedropper';
type FitMode = 'contain' | 'cover' | 'stretch';
type QuantMode = 'rgb' | 'luma';

interface TileEditorProps {
  initialTheme: string;
  assetRev?: number;
  onAssetsUpdated: (msg: string) => void;
  onNewTileset: () => void;
  onEditGroupedTileset?: (themeId: string) => void;
}

const FALLBACK_BANKS: ChrBankCatalogItem[] = [
  ...BG_THEMES.map((t) => ({
    id: t.id,
    name: `${t.name} (Bank ${t.chr0})`,
    bank: t.chr0,
    group: 'World & Level Tilesets (PT0)',
    isSprites: false,
  })),
  {
    id: 'sprites',
    name: 'Bowkai + Daitengu Boss (Bank 1)',
    bank: 1,
    group: 'Heroes, Enemies & VFX (PT1)',
    isSprites: true,
  },
];

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace('#', '');
  return [
    parseInt(clean.slice(0, 2), 16) || 0,
    parseInt(clean.slice(2, 4), 16) || 0,
    parseInt(clean.slice(4, 6), 16) || 0,
  ];
}

function makeEmptyGrid(size: 8 | 16): number[][] {
  return Array.from({ length: size }, () => Array(size).fill(0));
}

function cloneGrid(g: number[][]): number[][] {
  return g.map((r) => [...r]);
}

function decodeSlotTo8x8(tstr: string | undefined): number[][] {
  const out = makeEmptyGrid(8);
  if (!tstr || tstr.length < 64) return out;
  for (let y = 0; y < 8; y++) {
    for (let x = 0; x < 8; x++) {
      out[y][x] = Number(tstr[y * 8 + x]) & 3;
    }
  }
  return out;
}

function loadSlotsToGrid(bank: ChrBankData, baseSlot: number, size: 8 | 16): number[][] {
  if (size === 8) {
    return decodeSlotTo8x8(bank.tiles[baseSlot]);
  }
  const g = makeEmptyGrid(16);
  const offsets: Array<[number, number, number]> = [
    [0, 0, baseSlot],
    [8, 0, (baseSlot + 1) & 255],
    [0, 8, (baseSlot + 2) & 255],
    [8, 8, (baseSlot + 3) & 255],
  ];
  for (const [ox, oy, s] of offsets) {
    const sub = decodeSlotTo8x8(bank.tiles[s]);
    for (let y = 0; y < 8; y++) {
      for (let x = 0; x < 8; x++) {
        g[oy + y][ox + x] = sub[y][x];
      }
    }
  }
  return g;
}

function quantizeImageToGrid(
  img: HTMLImageElement,
  size: 8 | 16,
  paletteHex: string[],
  fit: FitMode,
  quantMode: QuantMode,
  keyCornerBg: boolean
): number[][] {
  const off = document.createElement('canvas');
  off.width = size;
  off.height = size;
  const ctx = off.getContext('2d');
  if (!ctx) return makeEmptyGrid(size);

  ctx.imageSmoothingEnabled = false;
  ctx.clearRect(0, 0, size, size);

  const iw = img.naturalWidth || img.width;
  const ih = img.naturalHeight || img.height;
  if (fit === 'stretch') {
    ctx.drawImage(img, 0, 0, iw, ih, 0, 0, size, size);
  } else if (fit === 'contain') {
    const scale = Math.min(size / iw, size / ih);
    const dw = Math.max(1, Math.round(iw * scale));
    const dh = Math.max(1, Math.round(ih * scale));
    const dx = Math.floor((size - dw) / 2);
    const dy = Math.floor((size - dh) / 2);
    ctx.drawImage(img, 0, 0, iw, ih, dx, dy, dw, dh);
  } else {
    // cover
    const scale = Math.max(size / iw, size / ih);
    const sw = size / scale;
    const sh = size / scale;
    const sx = (iw - sw) / 2;
    const sy = (ih - sh) / 2;
    ctx.drawImage(img, sx, sy, sw, sh, 0, 0, size, size);
  }

  const data = ctx.getImageData(0, 0, size, size).data;
  const palRgb = paletteHex.map(hexToRgb);

  // Sample corner pixel if keyCornerBg is enabled
  const bgR = data[0];
  const bgG = data[1];
  const bgB = data[2];
  const bgA = data[3];

  const out = makeEmptyGrid(size);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const idx = (y * size + x) * 4;
      const r = data[idx];
      const g = data[idx + 1];
      const b = data[idx + 2];
      const a = data[idx + 3];
      if (a < 128) {
        out[y][x] = 0;
        continue;
      }
      if (keyCornerBg && bgA >= 128) {
        const dBg = Math.abs(r - bgR) + Math.abs(g - bgG) + Math.abs(b - bgB);
        if (dBg < 24) {
          out[y][x] = 0;
          continue;
        }
      }
      if (quantMode === 'luma') {
        const luma = 0.299 * r + 0.587 * g + 0.114 * b;
        if (luma < 85) out[y][x] = 1;
        else if (luma < 178) out[y][x] = 2;
        else out[y][x] = 3;
      } else {
        // Perceptual RGB distance against indices 1..3 (and 0 if not keying alpha)
        let bestC = 1;
        let bestDist = Infinity;
        for (let c = 1; c <= 3; c++) {
          const [pr, pg, pb] = palRgb[c];
          const dr = r - pr;
          const dg = g - pg;
          const db = b - pb;
          const dist = dr * dr * 0.3 + dg * dg * 0.59 + db * db * 0.11;
          if (dist < bestDist) {
            bestDist = dist;
            bestC = c;
          }
        }
        out[y][x] = bestC;
      }
    }
  }
  return out;
}

export const TileEditor: React.FC<TileEditorProps> = ({
  initialTheme,
  assetRev = 0,
  onAssetsUpdated,
  onNewTileset,
  onEditGroupedTileset,
}) => {
  const [bankCatalog, setBankCatalog] = useState<ChrBankCatalogItem[]>(FALLBACK_BANKS);
  const [repoAssets, setRepoAssets] = useState<RepoAssetItem[]>([]);
  const [selectedRepoAsset, setSelectedRepoAsset] = useState<string>('');
  const [theme, setTheme] = useState<string>(initialTheme || 'japan');
  const [bankData, setBankData] = useState<ChrBankData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [tileSize, setTileSize] = useState<8 | 16>(8);
  const [selectedSlot, setSelectedSlot] = useState<number>(0x10);
  const [activePal, setActivePal] = useState<number>(0);
  const [activeColor, setActiveColor] = useState<number>(2);
  const [tool, setTool] = useState<TileTool>('pencil');

  const [pixels, setPixels] = useState<number[][]>(() => makeEmptyGrid(8));
  const [undoStack, setUndoStack] = useState<number[][][]>([]);
  const [redoStack, setRedoStack] = useState<number[][][]>([]);
  const [dirty, setDirty] = useState(false);
  const [isPainting, setIsPainting] = useState(false);
  const [shiftAmount, setShiftAmount] = useState<number>(1);
  const [shiftFill, setShiftFill] = useState<ShiftFillMode>(0);

  // PNG Import state
  const [showWizard, setShowWizard] = useState(false);
  const [importedImg, setImportedImg] = useState<HTMLImageElement | null>(null);
  const [importedName, setImportedName] = useState<string>('');
  const [fitMode, setFitMode] = useState<FitMode>('contain');
  const [quantMode, setQuantMode] = useState<QuantMode>('rgb');
  const [keyCornerBg, setKeyCornerBg] = useState<boolean>(false);

  // Save / Create New state
  const [saveMode, setSaveMode] = useState<'overwrite' | 'create'>('overwrite');
  const [newTileName, setNewTileName] = useState<string>('');
  const [customSlotHex, setCustomSlotHex] = useState<string>('auto');
  const [isSaving, setIsSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string>('Select a tile from the CHR bank or import a PNG');

  const [hoverSheetSlot, setHoverSheetSlot] = useState<number | null>(null);
  const [hoverPixel, setHoverPixel] = useState<{ x: number; y: number } | null>(null);

  const sheetCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const editCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const previewCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadBank = useCallback(
    async (targetTheme: string, keepSlot?: number, keepSize?: 8 | 16) => {
      setLoading(true);
      setError(null);
      try {
        const data = await fetchChrBank(targetTheme);
        setBankData(data);
        const slot = keepSlot ?? (data.namedTiles[0]?.slot ?? 0x10);
        const sz = keepSize ?? tileSize;
        setSelectedSlot(slot);
        setPixels(loadSlotsToGrid(data, slot, sz));
        setUndoStack([]);
        setRedoStack([]);
        setDirty(false);
        const named = data.namedTiles.find((n) => n.slot === slot);
        if (named) setActivePal(named.pal);
      } catch (err: any) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    },
    [tileSize]
  );

  const [customThemes, setCustomThemes] = useState<BgThemeDef[]>(() => BG_THEMES.filter((t) => t.custom));
  const [transferTarget, setTransferTarget] = useState<string>('');
  const [transferName, setTransferName] = useState<string>('');
  const [transferring, setTransferring] = useState<boolean>(false);

  useEffect(() => {
    fetchChrBanks()
      .then((banks) => {
        if (banks.length > 0) setBankCatalog(banks);
      })
      .catch(() => {});
    fetchRepoAssets()
      .then((assets) => setRepoAssets(assets))
      .catch(() => {});
    fetchTilesets()
      .then((res) => setCustomThemes(res.themes.filter((t) => t.custom)))
      .catch(() => {});
  }, [assetRev]);

  const otherCustomTargets = customThemes.filter((t) => t.id !== theme);
  const effTransferTarget = otherCustomTargets.some((t) => t.id === transferTarget)
    ? transferTarget
    : otherCustomTargets[0]?.id ?? '';

  const matchingCustomSourceEl = useMemo(() => {
    const srcTs = customThemes.find((t) => t.id === theme);
    if (!srcTs?.elements) return null;
    return srcTs.elements.find((el) => el.cells.some((c) => c[2] === selectedSlot)) ?? null;
  }, [customThemes, theme, selectedSlot]);

  const handleSendTileToTileset = async (mode: 'move' | 'copy') => {
    if (!effTransferTarget) return;
    setTransferring(true);
    try {
      const slotTag = `tile_${selectedSlot.toString(16).toLowerCase().padStart(2, '0')}`;
      const elName =
        transferName.trim() ||
        selectedNamedTile?.name ||
        (mode === 'move' && matchingCustomSourceEl ? matchingCustomSourceEl.name : slotTag);
      const canMoveSource = mode === 'move' && Boolean(matchingCustomSourceEl);
      const tw = tileSize / 8;
      const res = await transferTilesetElements({
        targetTilesetId: effTransferTarget,
        sourceTilesetId: canMoveSource ? theme : undefined,
        sourceElementIds: canMoveSource && matchingCustomSourceEl ? [matchingCustomSourceEl.id] : undefined,
        mode: canMoveSource ? 'move' : 'copy',
        remapPalette: true,
        elements: [
          {
            name: elName,
            w: tw,
            h: tw,
            pal: 'auto',
            localPal: activePaletteNes,
            role: matchingCustomSourceEl?.role ?? 'decor',
            pixels,
          },
        ],
      });
      if (!res.success) throw new Error(res.error || 'Transfer failed');
      const msg = `${canMoveSource ? 'Moved' : 'Copied'} '${elName}' (${tileSize}×${tileSize}) → custom tileset '${effTransferTarget}'`;
      setStatusMsg(msg);
      setTransferName('');
      await loadBank(theme, selectedSlot, tileSize);
      onAssetsUpdated(msg);
    } catch (err: any) {
      setStatusMsg(`Transfer error: ${err.message}`);
    } finally {
      setTransferring(false);
    }
  };

  useEffect(() => {
    if (initialTheme) setTheme(initialTheme);
  }, [initialTheme]);

  useEffect(() => {
    loadBank(theme);
  }, [theme]);

  const bankGroups = useMemo(() => {
    const map = new Map<string, ChrBankCatalogItem[]>();
    for (const b of bankCatalog) {
      if (!map.has(b.group)) map.set(b.group, []);
      map.get(b.group)!.push(b);
    }
    return Array.from(map.entries());
  }, [bankCatalog]);

  const assetGroups = useMemo(() => {
    const map = new Map<string, RepoAssetItem[]>();
    for (const a of repoAssets) {
      if (!map.has(a.group)) map.set(a.group, []);
      map.get(a.group)!.push(a);
    }
    return Array.from(map.entries());
  }, [repoAssets]);

  const activeSlots = useMemo(() => {
    if (tileSize === 8) return [selectedSlot];
    return [selectedSlot, (selectedSlot + 1) & 255, (selectedSlot + 2) & 255, (selectedSlot + 3) & 255];
  }, [selectedSlot, tileSize]);

  const activePaletteHex = useMemo(() => {
    return bankData?.palettes[activePal] ?? ['#0a0a0e', '#555555', '#aaaaaa', '#ffffff'];
  }, [bankData, activePal]);

  const activePaletteNes = useMemo(() => {
    return bankData?.palettesNes[activePal] ?? ['0x0F', '0x00', '0x10', '0x30'];
  }, [bankData, activePal]);

  const hasOverrideOnSelected = useMemo(() => {
    if (!bankData) return false;
    const ovSet = new Set(bankData.overriddenSlots);
    return activeSlots.some((s) => ovSet.has(s));
  }, [bankData, activeSlots]);

  const selectedNamedTile = useMemo(() => {
    return bankData?.namedTiles.find((t) => t.slot === selectedSlot) ?? null;
  }, [bankData, selectedSlot]);

  const pushUndo = useCallback(
    (snapshot: number[][]) => {
      setUndoStack((u) => [...u.slice(-39), cloneGrid(snapshot)]);
      setRedoStack([]);
    },
    []
  );

  const handleUndo = useCallback(() => {
    if (undoStack.length === 0) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((u) => u.slice(0, -1));
    setRedoStack((r) => [...r, cloneGrid(pixels)]);
    setPixels(prev);
    setDirty(true);
  }, [undoStack, pixels]);

  const handleRedo = useCallback(() => {
    if (redoStack.length === 0) return;
    const next = redoStack[redoStack.length - 1];
    setRedoStack((r) => r.slice(0, -1));
    setUndoStack((u) => [...u, cloneGrid(pixels)]);
    setPixels(next);
    setDirty(true);
  }, [redoStack, pixels]);

  const selectSlot = (slot: number, sz: 8 | 16 = tileSize, pal?: number) => {
    if (!bankData) return;
    setSelectedSlot(slot);
    setTileSize(sz);
    setPixels(loadSlotsToGrid(bankData, slot, sz));
    setUndoStack([]);
    setRedoStack([]);
    setDirty(false);
    if (pal !== undefined) setActivePal(pal);
    const named = bankData.namedTiles.find((n) => n.slot === slot);
    setStatusMsg(
      `Loaded $${slot.toString(16).toUpperCase().padStart(2, '0')}${named ? ` (${named.name})` : ''} [${sz}×${sz}]`
    );
  };

  const handleSizeToggle = (nextSize: 8 | 16) => {
    if (nextSize === tileSize || !bankData) return;
    setTileSize(nextSize);
    setPixels(loadSlotsToGrid(bankData, selectedSlot, nextSize));
    setUndoStack([]);
    setRedoStack([]);
    setDirty(false);
  };

  // Keyboard shortcuts inside Tile Editor
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes((e.target as HTMLElement)?.tagName)) return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        if (e.shiftKey) handleRedo();
        else handleUndo();
        return;
      }
      const k = e.key.toLowerCase();
      if (k === 'b') setTool('pencil');
      else if (k === 'e') setTool('eraser');
      else if (k === 'g') setTool('fill');
      else if (k === 'i') setTool('eyedropper');
      else if (k === '1') setActiveColor(0);
      else if (k === '2') setActiveColor(1);
      else if (k === '3') setActiveColor(2);
      else if (k === '4') setActiveColor(3);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [handleUndo, handleRedo]);

  // 1. Render full 16x16 CHR Bank Sheet canvas
  useEffect(() => {
    const canvas = sheetCanvasRef.current;
    if (!canvas || !bankData) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const scale = 2; // 256x256 display
    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = activePaletteHex[0];
    ctx.fillRect(0, 0, 128 * scale, 128 * scale);

    const pal = activePaletteHex;
    for (let s = 0; s < 256; s++) {
      const tx = (s & 15) * 8 * scale;
      const ty = (s >> 4) * 8 * scale;
      const tstr = bankData.tiles[s];
      for (let y = 0; y < 8; y++) {
        for (let x = 0; x < 8; x++) {
          const c = Number(tstr[y * 8 + x]) & 3;
          if (c !== 0) {
            ctx.fillStyle = pal[c];
            ctx.fillRect(tx + x * scale, ty + y * scale, scale, scale);
          }
        }
      }
    }

    // Subtle 8x8 tile grid
    ctx.strokeStyle = 'rgba(255,255,255,0.08)';
    ctx.lineWidth = 1;
    for (let i = 1; i < 16; i++) {
      ctx.beginPath();
      ctx.moveTo(i * 8 * scale + 0.5, 0);
      ctx.lineTo(i * 8 * scale + 0.5, 128 * scale);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i * 8 * scale + 0.5);
      ctx.lineTo(128 * scale, i * 8 * scale + 0.5);
      ctx.stroke();
    }

    // Highlight overridden slots in green
    ctx.strokeStyle = '#3fb950';
    ctx.lineWidth = 1.5;
    for (const s of bankData.overriddenSlots) {
      ctx.strokeRect((s & 15) * 8 * scale + 1, (s >> 4) * 8 * scale + 1, 8 * scale - 2, 8 * scale - 2);
    }

    // Highlight active selected slot(s)
    ctx.strokeStyle = '#58a6ff';
    ctx.lineWidth = 2;
    for (const s of activeSlots) {
      ctx.strokeRect((s & 15) * 8 * scale + 1, (s >> 4) * 8 * scale + 1, 8 * scale - 2, 8 * scale - 2);
    }

    if (hoverSheetSlot !== null) {
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.5;
      ctx.strokeRect(
        (hoverSheetSlot & 15) * 8 * scale + 0.5,
        (hoverSheetSlot >> 4) * 8 * scale + 0.5,
        8 * scale - 1,
        8 * scale - 1
      );
    }
  }, [bankData, activePaletteHex, activeSlots, hoverSheetSlot]);

  // 2. Render Main Pixel Editor Canvas (320x320)
  const canvasSize = 320;
  const cellPx = canvasSize / tileSize;

  useEffect(() => {
    const canvas = editCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const pal = activePaletteHex;
    for (let y = 0; y < tileSize; y++) {
      for (let x = 0; x < tileSize; x++) {
        const c = pixels[y]?.[x] ?? 0;
        const px = x * cellPx;
        const py = y * cellPx;
        if (c === 0) {
          // Subtle sky-tinted checkerboard for index 0 (transparent/BG)
          ctx.fillStyle = pal[0];
          ctx.fillRect(px, py, cellPx, cellPx);
          ctx.fillStyle = (x + y) % 2 === 0 ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.08)';
          ctx.fillRect(px, py, cellPx, cellPx);
        } else {
          ctx.fillStyle = pal[c];
          ctx.fillRect(px, py, cellPx, cellPx);
        }
      }
    }

    // Pixel gridlines
    ctx.strokeStyle = 'rgba(255,255,255,0.14)';
    ctx.lineWidth = 1;
    for (let i = 1; i < tileSize; i++) {
      ctx.beginPath();
      ctx.moveTo(i * cellPx + 0.5, 0);
      ctx.lineTo(i * cellPx + 0.5, canvasSize);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i * cellPx + 0.5);
      ctx.lineTo(canvasSize, i * cellPx + 0.5);
      ctx.stroke();
    }

    // 8x8 quadrant crosshair in 16x16 metatile mode
    if (tileSize === 16) {
      ctx.strokeStyle = 'rgba(255, 215, 0, 0.75)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(canvasSize / 2, 0);
      ctx.lineTo(canvasSize / 2, canvasSize);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, canvasSize / 2);
      ctx.lineTo(canvasSize, canvasSize / 2);
      ctx.stroke();
    }

    if (hoverPixel) {
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 2;
      ctx.strokeRect(hoverPixel.x * cellPx + 1, hoverPixel.y * cellPx + 1, cellPx - 2, cellPx - 2);
    }
  }, [pixels, tileSize, cellPx, activePaletteHex, hoverPixel]);

  // 3. Render 3x3 Live Seamless Tiling Preview
  useEffect(() => {
    const canvas = previewCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const scale = tileSize === 8 ? 5 : 3; // 120px or 144px
    const total = tileSize * 3 * scale;
    if (canvas.width !== total || canvas.height !== total) {
      canvas.width = total;
      canvas.height = total;
    }
    const pal = activePaletteHex;
    ctx.fillStyle = pal[0];
    ctx.fillRect(0, 0, total, total);

    for (let repY = 0; repY < 3; repY++) {
      for (let repX = 0; repX < 3; repX++) {
        for (let y = 0; y < tileSize; y++) {
          for (let x = 0; x < tileSize; x++) {
            const c = pixels[y]?.[x] ?? 0;
            if (c !== 0) {
              ctx.fillStyle = pal[c];
              ctx.fillRect(
                (repX * tileSize + x) * scale,
                (repY * tileSize + y) * scale,
                scale,
                scale
              );
            }
          }
        }
      }
    }
  }, [pixels, tileSize, activePaletteHex]);

  // Pixel Painting handlers
  const getPixelCoord = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const c = editCanvasRef.current;
    if (!c) return null;
    const r = c.getBoundingClientRect();
    const x = Math.floor(((e.clientX - r.left) / r.width) * tileSize);
    const y = Math.floor(((e.clientY - r.top) / r.height) * tileSize);
    if (x < 0 || x >= tileSize || y < 0 || y >= tileSize) return null;
    return { x, y };
  };

  const paintPixel = (x: number, y: number, colorVal: number) => {
    setPixels((prev) => {
      if (prev[y]?.[x] === colorVal) return prev;
      const next = cloneGrid(prev);
      next[y][x] = colorVal;
      return next;
    });
    setDirty(true);
  };

  const floodFill = (sx: number, sy: number, newVal: number) => {
    const target = pixels[sy]?.[sx];
    if (target === undefined || target === newVal) return;
    pushUndo(pixels);
    const next = cloneGrid(pixels);
    const q: Array<[number, number]> = [[sx, sy]];
    while (q.length > 0) {
      const [x, y] = q.pop()!;
      if (x < 0 || x >= tileSize || y < 0 || y >= tileSize) continue;
      if (next[y][x] !== target) continue;
      next[y][x] = newVal;
      q.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]);
    }
    setPixels(next);
    setDirty(true);
  };

  const handleEditMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const pt = getPixelCoord(e);
    if (!pt) return;
    if (e.button === 2 || tool === 'eyedropper') {
      const picked = pixels[pt.y][pt.x];
      setActiveColor(picked);
      if (tool === 'eyedropper') setTool('pencil');
      return;
    }
    if (tool === 'fill') {
      floodFill(pt.x, pt.y, activeColor);
      return;
    }
    pushUndo(pixels);
    setIsPainting(true);
    paintPixel(pt.x, pt.y, tool === 'eraser' ? 0 : activeColor);
  };

  const handleEditMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const pt = getPixelCoord(e);
    setHoverPixel(pt);
    if (!isPainting || !pt) return;
    if (tool === 'pencil' || tool === 'eraser') {
      paintPixel(pt.x, pt.y, tool === 'eraser' ? 0 : activeColor);
    }
  };

  // Transforms
  const applyTransform = (fn: (g: number[][]) => number[][]) => {
    pushUndo(pixels);
    setPixels(fn(pixels));
    setDirty(true);
  };

  // PNG Import & Quantize
  const applyImportedPng = useCallback(
    (img: HTMLImageElement, nextFit = fitMode, nextQuant = quantMode, nextKey = keyCornerBg) => {
      pushUndo(pixels);
      const q = quantizeImageToGrid(img, tileSize, activePaletteHex, nextFit, nextQuant, nextKey);
      setPixels(q);
      setDirty(true);
      setStatusMsg(`Imported & quantized PNG to ${tileSize}×${tileSize} (NES 4-color)`);
    },
    [pixels, pushUndo, tileSize, activePaletteHex, fitMode, quantMode, keyCornerBg]
  );

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      setImportedImg(img);
      setImportedName(file.name);
      if (!newTileName) {
        setNewTileName(file.name.replace(/\.[^.]+$/, '').replace(/[^a-zA-Z0-9_]/g, '_'));
      }
      applyImportedPng(img);
    };
    img.src = url;
    e.target.value = '';
  };

  const handlePickRepoAsset = (relPath: string) => {
    setSelectedRepoAsset(relPath);
    if (!relPath) return;
    const img = new Image();
    img.onload = () => {
      const baseName = relPath.split('/').pop() || relPath;
      setImportedImg(img);
      setImportedName(baseName);
      setNewTileName(baseName.replace(/\.[^.]+$/, '').replace(/[^a-zA-Z0-9_]/g, '_'));
      applyImportedPng(img);
    };
    img.src = `/api/assets/file?path=${encodeURIComponent(relPath)}`;
  };

  // Save (Overwrite or Create New)
  const handleSaveTile = async () => {
    if (!bankData) return;
    setIsSaving(true);
    try {
      let slotsPayload: number[] | 'auto' = activeSlots;
      if (saveMode === 'create') {
        const trimmed = customSlotHex.trim().toLowerCase();
        if (!trimmed || trimmed === 'auto') {
          slotsPayload = 'auto';
        } else {
          const parsed = parseInt(trimmed, 16);
          if (!Number.isInteger(parsed) || parsed < 0 || parsed > 255) {
            setStatusMsg('Invalid hex slot (use e.g. 90 or "auto")');
            setIsSaving(false);
            return;
          }
          slotsPayload =
            tileSize === 8
              ? [parsed]
              : [parsed, (parsed + 1) & 255, (parsed + 2) & 255, (parsed + 3) & 255];
        }
      }

      const res = await saveChrTile({
        theme,
        mode: saveMode,
        size: tileSize,
        slots: slotsPayload,
        pixels,
        pal: activePal,
        name: saveMode === 'create' ? newTileName.trim() || 'custom_tile' : selectedNamedTile?.name,
      });

      if (res.success && res.slots) {
        const targetSlot = res.slots[0];
        const slotStr = res.slots.map((s) => `$${s.toString(16).toUpperCase().padStart(2, '0')}`).join(', ');
        const msg =
          saveMode === 'create'
            ? `Created new ${tileSize}×${tileSize} tile at ${slotStr} (${res.png})`
            : `Overwrote ${slotStr} in ${theme} CHR bank & refreshed editor tiles`;
        setStatusMsg(msg);
        await loadBank(theme, targetSlot, tileSize);
        onAssetsUpdated(msg);
      } else {
        setStatusMsg(`Save failed: ${res.error}`);
      }
    } catch (err: any) {
      setStatusMsg(`Save error: ${err.message}`);
    } finally {
      setIsSaving(false);
    }
  };

  const handleRevert = async () => {
    if (!bankData || !hasOverrideOnSelected) return;
    const slotStr = activeSlots.map((s) => `$${s.toString(16).toUpperCase().padStart(2, '0')}`).join(', ');
    if (!window.confirm(`Revert ${slotStr} in '${theme}' back to original generated CHR tile?`)) return;
    setIsSaving(true);
    try {
      const res = await revertChrSlots(theme, activeSlots);
      if (res.success) {
        const msg = `Reverted ${slotStr} in ${theme} CHR bank`;
        setStatusMsg(msg);
        await loadBank(theme, selectedSlot, tileSize);
        onAssetsUpdated(msg);
      } else {
        setStatusMsg(`Revert failed: ${res.error}`);
      }
    } catch (err: any) {
      setStatusMsg(`Revert error: ${err.message}`);
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="tile-editor-shell">
      {/* Left Sidebar: Theme + Named Tiles + Full 256-slot CHR Bank */}
      <aside className="left-sidebar tile-ed-left">
        <div className="panel">
          <div className="panel-header">
            <h3>CHR Bank</h3>
            <div className="btn-row">
              {bankData && <span className="badge">Bank #{bankData.bank}</span>}
              <button
                className="btn-mini"
                onClick={onNewTileset}
                title="Create a brand-new NES tileset from a reference image"
              >
                ➕ New
              </button>
            </div>
          </div>
          <select
            className="select-input"
            style={{ width: '100%' }}
            value={theme}
            onChange={(e) => setTheme(e.target.value)}
            title="Select any of the 30 CHR banks packed in assets/tiles.chr"
          >
            {bankGroups.map(([group, items]) => (
              <optgroup key={group} label={group}>
                {items.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
          {bankData && (
            <div className="muted" style={{ marginTop: 6 }}>
              {bankData.overriddenSlots.length} edited · {bankData.emptySlots.length} free slots
            </div>
          )}
        </div>

        <div className="panel tile-ed-bank-scroll">
          {/* Full 16x16 CHR Sheet */}
          <div className="panel-header" style={{ marginBottom: 4 }}>
            <h3>All 256 Slots</h3>
            <span className="muted">
              {hoverSheetSlot !== null
                ? `$${hoverSheetSlot.toString(16).toUpperCase().padStart(2, '0')}`
                : `$${selectedSlot.toString(16).toUpperCase().padStart(2, '0')}`}
            </span>
          </div>
          <div className="chr-sheet-wrap">
            <canvas
              ref={sheetCanvasRef}
              width={256}
              height={256}
              className="chr-sheet-canvas"
              onMouseMove={(e) => {
                const r = e.currentTarget.getBoundingClientRect();
                const col = Math.floor(((e.clientX - r.left) / r.width) * 16);
                const row = Math.floor(((e.clientY - r.top) / r.height) * 16);
                if (col >= 0 && col < 16 && row >= 0 && row < 16) setHoverSheetSlot(row * 16 + col);
              }}
              onMouseLeave={() => setHoverSheetSlot(null)}
              onClick={() => {
                if (hoverSheetSlot !== null) selectSlot(hoverSheetSlot);
              }}
            />
          </div>

          {/* Quick-pick Named Game Tiles */}
          {bankData && bankData.namedTiles.length > 0 && (
            <div style={{ marginTop: 10 }}>
              <div className="palette-sec-title">Named Level Tiles</div>
              <div className="tile-ed-named-list">
                {bankData.namedTiles.map((nt) => {
                  const isOv = bankData.overriddenSlots.includes(nt.slot);
                  return (
                    <button
                      key={nt.id}
                      className={`tile-ed-chip ${selectedSlot === nt.slot ? 'selected' : ''}`}
                      onClick={() => selectSlot(nt.slot, 8, nt.pal)}
                      title={`'${nt.char}' ${nt.name} — Slot $${nt.slot.toString(16).toUpperCase().padStart(2, '0')}, P${nt.pal}`}
                    >
                      <span className="tile-ed-hex">
                        ${nt.slot.toString(16).toUpperCase().padStart(2, '0')}
                      </span>
                      <span className="tile-ed-chip-name">{nt.name}</span>
                      {isOv && <span className="tile-ed-ov-dot" title="Custom Override" />}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Custom Created Tiles */}
          {bankData && bankData.customTiles.length > 0 && (
            <div style={{ marginTop: 10 }}>
              <div className="palette-sec-title">Custom Created Tiles</div>
              <div className="tile-ed-named-list">
                {bankData.customTiles.map((ct) => {
                  const sz: 8 | 16 = ct.size === 16 ? 16 : 8;
                  const dimLbl = ct.tilesW && ct.tilesH ? `${ct.tilesW}×${ct.tilesH}t` : `${ct.size}×${ct.size}`;
                  return (
                    <button
                      key={ct.id}
                      className={`tile-ed-chip ${selectedSlot === ct.slots[0] ? 'selected' : ''}`}
                      onClick={() => selectSlot(ct.slots[0], sz, ct.pal)}
                    >
                      <span className="tile-ed-hex">
                        ${ct.slots[0].toString(16).toUpperCase().padStart(2, '0')}
                      </span>
                      <span className="tile-ed-chip-name">
                        {ct.name} ({dimLbl})
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </aside>

      {/* Center: NES Pixel Canvas + Tools + 4-Color Palette */}
      <section className="tile-ed-center">
        <div className="tile-ed-toolbar">
          <div className="tool-group">
            <button
              className={`btn btn-sm ${tileSize === 8 ? 'active' : ''}`}
              onClick={() => handleSizeToggle(8)}
            >
              8×8 Tile
            </button>
            <button
              className={`btn btn-sm ${tileSize === 16 ? 'active' : ''}`}
              onClick={() => handleSizeToggle(16)}
            >
              16×16 Metatile
            </button>
          </div>
          <div className="tool-divider" />
          <div className="tool-group">
            <button className={`btn btn-sm ${tool === 'pencil' ? 'active' : ''}`} onClick={() => setTool('pencil')} title="Pencil (B)">
              ✏️ Pencil
            </button>
            <button className={`btn btn-sm ${tool === 'eraser' ? 'active' : ''}`} onClick={() => setTool('eraser')} title="Eraser (E)">
              🧹 Eraser
            </button>
            <button className={`btn btn-sm ${tool === 'fill' ? 'active' : ''}`} onClick={() => setTool('fill')} title="Flood Fill (G)">
              🪣 Fill
            </button>
            <button className={`btn btn-sm ${tool === 'eyedropper' ? 'active' : ''}`} onClick={() => setTool('eyedropper')} title="Eyedropper (I)">
              🧪 Pick
            </button>
          </div>
          <div className="tool-divider" />
          <div className="tool-group">
            <button
              className="btn btn-sm"
              onClick={() => applyTransform((g) => g.map((r) => [...r].reverse()))}
              title="Flip Horizontal"
            >
              ↔ Flip H
            </button>
            <button
              className="btn btn-sm"
              onClick={() => applyTransform((g) => [...g].reverse().map((r) => [...r]))}
              title="Flip Vertical"
            >
              ↕ Flip V
            </button>
            <button
              className="btn btn-sm"
              onClick={() =>
                applyTransform((g) =>
                  Array.from({ length: tileSize }, (_, y) =>
                    Array.from({ length: tileSize }, (_, x) => g[tileSize - 1 - x][y])
                  )
                )
              }
              title="Rotate 90° Clockwise"
            >
              ↻ 90°
            </button>
            <button
              className="btn btn-sm"
              onClick={() => applyTransform(() => makeEmptyGrid(tileSize))}
              title="Clear to index 0"
            >
              🗑️ Clear
            </button>
          </div>
          <div className="tool-divider" />
          <div className="tool-group">
            <button className="btn btn-sm" disabled={undoStack.length === 0} onClick={handleUndo}>
              ↩
            </button>
            <button className="btn btn-sm" disabled={redoStack.length === 0} onClick={handleRedo}>
              ↪
            </button>
          </div>
          <div className="tool-divider" />
          <div className="tool-group">
            <button
              className="btn btn-sm btn-accent"
              disabled={!bankData}
              onClick={() => setShowWizard(true)}
              title="Open interactive PNG Crop, Tile Size & NES Quantization Wizard"
            >
              ✨ PNG Import Wizard
            </button>
            {onEditGroupedTileset && BG_THEMES.find((t) => t.id === theme)?.custom && (
              <button
                className="btn btn-sm"
                style={{ borderColor: '#38bdf8', color: '#7dd3fc' }}
                onClick={() => onEditGroupedTileset(theme)}
                title="Re-edit this custom tileset's grouped multi-tile elements (2×2, 3×4, etc.)"
              >
                🧩 Edit Grouped Tiles
              </button>
            )}
          </div>
        </div>

        {/* NES 2-Bitplane Subpalette Bar */}
        <div className="tile-ed-pal-bar">
          <div className="tool-group">
            <span className="muted">Subpalette:</span>
            {[0, 1, 2, 3].map((p) => (
              <button
                key={p}
                className={`btn btn-sm ${activePal === p ? 'active' : ''}`}
                onClick={() => setActivePal(p)}
              >
                P{p}
              </button>
            ))}
          </div>
          <div className="tool-divider" />
          <div className="tool-group">
            {[0, 1, 2, 3].map((c) => (
              <button
                key={c}
                className={`nes-color-btn ${activeColor === c ? 'active' : ''}`}
                onClick={() => {
                  setActiveColor(c);
                  if (tool === 'eraser' || tool === 'eyedropper') setTool('pencil');
                }}
                title={`Color index ${c} (${activePaletteNes[c]}) — Hotkey ${c + 1}`}
              >
                <span className="nes-swatch" style={{ background: activePaletteHex[c] }} />
                <span>
                  {c === 0 ? '0 BG' : `${c}`} <small>{activePaletteNes[c]}</small>
                </span>
              </button>
            ))}
            {matchingCustomSourceEl && (
              <button
                className="btn btn-sm"
                style={{ borderColor: '#22c55e', color: '#86efac', fontWeight: 700, marginLeft: 4 }}
                disabled={transferring}
                onClick={async () => {
                  setTransferring(true);
                  try {
                    const res = await setTilesetElementPalette({
                      tilesetId: theme,
                      elementId: matchingCustomSourceEl.id,
                      pal: activePal,
                    });
                    if (!res.success) throw new Error(res.error || 'Failed to update element palette');
                    const msg = `Set '${matchingCustomSourceEl.name}' global palette to P${activePal}`;
                    setStatusMsg(msg);
                    onAssetsUpdated(msg);
                  } catch (err: any) {
                    setStatusMsg(`Palette update error: ${err.message}`);
                  } finally {
                    setTransferring(false);
                  }
                }}
                title={`Assign Global Palette P${activePal} as the default palette for '${matchingCustomSourceEl.name}'`}
              >
                ✓ Set '{matchingCustomSourceEl.name}' = P{activePal}
              </button>
            )}
          </div>
        </div>

        {/* Pixel Shift Bar (shift X px L/R/U/D with chosen fill color or wrap) */}
        <div className="tile-ed-pal-bar" style={{ paddingTop: 4, paddingBottom: 4 }}>
          <div className="tool-group">
            <span className="muted">Shift:</span>
            <input
              type="number"
              min={1}
              max={16}
              value={shiftAmount}
              onChange={(e) => setShiftAmount(Math.max(1, Math.min(16, Number(e.target.value) || 1)))}
              style={{
                width: 42,
                padding: '2px 4px',
                fontSize: 11,
                background: '#0f172a',
                color: '#f8fafc',
                border: '1px solid #334155',
                borderRadius: 3,
              }}
              title="Pixels to shift per click (1..16)"
            />
            <span className="muted">px</span>
            <button
              className="btn btn-sm"
              onClick={() => applyTransform((g) => shiftPixelGrid(g, -shiftAmount, 0, shiftFill))}
              title={`Shift ${shiftAmount}px left`}
            >
              ← Left
            </button>
            <button
              className="btn btn-sm"
              onClick={() => applyTransform((g) => shiftPixelGrid(g, shiftAmount, 0, shiftFill))}
              title={`Shift ${shiftAmount}px right`}
            >
              → Right
            </button>
            <button
              className="btn btn-sm"
              onClick={() => applyTransform((g) => shiftPixelGrid(g, 0, -shiftAmount, shiftFill))}
              title={`Shift ${shiftAmount}px up`}
            >
              ↑ Up
            </button>
            <button
              className="btn btn-sm"
              onClick={() => applyTransform((g) => shiftPixelGrid(g, 0, shiftAmount, shiftFill))}
              title={`Shift ${shiftAmount}px down`}
            >
              ↓ Down
            </button>
          </div>
          <div className="tool-divider" />
          <div className="tool-group">
            <span className="muted">Fill:</span>
            {([0, 1, 2, 3] as const).map((ci) => (
              <button
                key={ci}
                className={`btn btn-sm ${shiftFill === ci ? 'active' : ''}`}
                style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}
                onClick={() => setShiftFill(ci)}
                title={ci === 0 ? 'Fill exposed pixels with Color 0 (BG)' : `Fill exposed pixels with Color ${ci} (${activePaletteNes[ci]})`}
              >
                <span className="nes-swatch" style={{ background: activePaletteHex[ci], width: 10, height: 10 }} />
                <span>{ci}</span>
              </button>
            ))}
            <button
              className={`btn btn-sm ${shiftFill === 'wrap' ? 'active' : ''}`}
              onClick={() => setShiftFill('wrap')}
              title="Wrap pixels seamlessly from opposite edge"
            >
              🔁 Wrap
            </button>
          </div>
        </div>

        <div className="tile-ed-canvas-stage">
          {loading && <div className="muted">Loading CHR bank...</div>}
          {error && <div className="check-item err">Error: {error}</div>}
          <div className="canvas-frame">
            <canvas
              ref={editCanvasRef}
              width={canvasSize}
              height={canvasSize}
              style={{ width: canvasSize, height: canvasSize, cursor: tool === 'eyedropper' ? 'copy' : 'crosshair' }}
              onContextMenu={(e) => e.preventDefault()}
              onMouseDown={handleEditMouseDown}
              onMouseMove={handleEditMouseMove}
              onMouseUp={() => setIsPainting(false)}
              onMouseLeave={() => {
                setIsPainting(false);
                setHoverPixel(null);
              }}
            />
          </div>
          <div className="muted" style={{ marginTop: 8 }}>
            Slot{activeSlots.length > 1 ? 's' : ''}:{' '}
            <strong>{activeSlots.map((s) => `$${s.toString(16).toUpperCase().padStart(2, '0')}`).join(', ')}</strong>
            {selectedNamedTile ? ` · ${selectedNamedTile.name} ('${selectedNamedTile.char}')` : ''}
            {hoverPixel ? ` · Px (${hoverPixel.x}, ${hoverPixel.y}) = index ${pixels[hoverPixel.y]?.[hoverPixel.x]}` : ''}
            {dirty ? ' · ● unsaved' : ''}
          </div>
          <div className="muted" style={{ marginTop: 4 }}>{statusMsg}</div>
        </div>
      </section>

      {/* Right Sidebar: 3x3 Tiling Preview, PNG Importer, Save (Overwrite / Create New) */}
      <aside className="right-sidebar tile-ed-right">
        <div className="panel inspector-panel">
          <div className="panel-header">
            <h3>Tile Tools</h3>
            {hasOverrideOnSelected && <span className="status-pill warn">Edited</span>}
          </div>

          <div className="inspector-scroll">
            {/* 3x3 Live Seamless Tiling Preview */}
            <section className="insp-section">
              <h4>3×3 Seamless Preview</h4>
              <div className="tile-preview-center">
                <canvas ref={previewCanvasRef} className="tile-preview-canvas" />
              </div>
            </section>

            {/* PNG Import & Resize with NES Quantizer */}
            <section className="insp-section">
              <h4>📥 Import PNG &amp; Crop</h4>
              <button
                className="btn btn-accent"
                style={{ width: '100%', fontWeight: 700, marginBottom: 8 }}
                disabled={!bankData}
                onClick={() => setShowWizard(true)}
              >
                ✨ Open PNG Crop &amp; Quantize Wizard...
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/png,image/webp,image/gif,image/jpeg"
                style={{ display: 'none' }}
                onChange={handleFileChange}
              />
              <button
                className="btn btn-sm"
                style={{ width: '100%' }}
                onClick={() => fileInputRef.current?.click()}
              >
                📂 Quick Import PNG ({tileSize}×{tileSize})...
              </button>
              {assetGroups.length > 0 && (
                <label className="field" style={{ marginTop: 8 }}>
                  <span>📚 Or Pick Imported Repo Asset ({repoAssets.length} PNGs)</span>
                  <select
                    className="select-input"
                    value={selectedRepoAsset}
                    onChange={(e) => handlePickRepoAsset(e.target.value)}
                  >
                    <option value="">-- Select a sprite / tileset PNG --</option>
                    {assetGroups.map(([group, items]) => (
                      <optgroup key={group} label={group}>
                        {items.map((a) => (
                          <option key={a.path} value={a.path}>
                            {a.name}
                          </option>
                        ))}
                      </optgroup>
                    ))}
                  </select>
                </label>
              )}
              {importedName && (
                <div className="muted" style={{ marginTop: 6 }}>
                  Loaded: <strong>{importedName}</strong>
                </div>
              )}

              <label className="field" style={{ marginTop: 8 }}>
                <span>Resize Mode (Nearest-Neighbor → {tileSize}×{tileSize})</span>
                <select
                  className="select-input"
                  value={fitMode}
                  onChange={(e) => {
                    const next = e.target.value as FitMode;
                    setFitMode(next);
                    if (importedImg) applyImportedPng(importedImg, next, quantMode, keyCornerBg);
                  }}
                >
                  <option value="contain">Contain (keep aspect)</option>
                  <option value="cover">Cover (fill &amp; crop)</option>
                  <option value="stretch">Stretch to fit</option>
                </select>
              </label>

              <label className="field">
                <span>NES 4-Color Quantization</span>
                <select
                  className="select-input"
                  value={quantMode}
                  onChange={(e) => {
                    const next = e.target.value as QuantMode;
                    setQuantMode(next);
                    if (importedImg) applyImportedPng(importedImg, fitMode, next, keyCornerBg);
                  }}
                >
                  <option value="rgb">Match Active Palette (P{activePal} RGB)</option>
                  <option value="luma">Brightness Ramp (Dark/Mid/Bright)</option>
                </select>
              </label>

              <label className="tile-ed-checkbox">
                <input
                  type="checkbox"
                  checked={keyCornerBg}
                  onChange={(e) => {
                    const next = e.target.checked;
                    setKeyCornerBg(next);
                    if (importedImg) applyImportedPng(importedImg, fitMode, quantMode, next);
                  }}
                />
                <span>Treat top-left corner color as transparent (0)</span>
              </label>

              {importedImg && (
                <button
                  className="btn btn-sm"
                  style={{ marginTop: 6, width: '100%' }}
                  onClick={() => applyImportedPng(importedImg)}
                >
                  🔄 Re-Apply with P{activePal} Palette
                </button>
              )}
            </section>

            {/* Save Mode: Overwrite or Create New */}
            <section className="insp-section">
              <h4>💾 Save to NES CHR Bank</h4>
              <div className="btn-row" style={{ marginBottom: 8 }}>
                <button
                  className={`btn btn-sm ${saveMode === 'overwrite' ? 'active' : ''}`}
                  style={{ flex: 1 }}
                  onClick={() => setSaveMode('overwrite')}
                >
                  Overwrite Slot
                </button>
                <button
                  className={`btn btn-sm ${saveMode === 'create' ? 'active' : ''}`}
                  style={{ flex: 1 }}
                  onClick={() => setSaveMode('create')}
                >
                  + Create New
                </button>
              </div>

              {saveMode === 'overwrite' ? (
                <div className="muted" style={{ marginBottom: 8 }}>
                  Overwrites{' '}
                  <strong>
                    {activeSlots.map((s) => `$${s.toString(16).toUpperCase().padStart(2, '0')}`).join(', ')}
                  </strong>{' '}
                  in <code>assets/tiles.chr</code> (bank #{bankData?.bank ?? 0}) &amp; persists in{' '}
                  <code>assets/chr_overrides.json</code>.
                </div>
              ) : (
                <>
                  <label className="field">
                    <span>New Tile Name</span>
                    <input
                      className="text-input"
                      placeholder="e.g. moss_stone"
                      value={newTileName}
                      onChange={(e) => setNewTileName(e.target.value)}
                      maxLength={32}
                    />
                  </label>
                  <label className="field">
                    <span>Target CHR Slot (hex or &quot;auto&quot;)</span>
                    <input
                      className="text-input"
                      placeholder="auto"
                      value={customSlotHex}
                      onChange={(e) => setCustomSlotHex(e.target.value)}
                      maxLength={8}
                    />
                  </label>
                </>
              )}

              <button
                className="btn btn-success"
                style={{ width: '100%', fontWeight: 700 }}
                disabled={isSaving || !bankData}
                onClick={handleSaveTile}
              >
                {isSaving
                  ? 'Saving...'
                  : saveMode === 'overwrite'
                    ? `💾 Overwrite ${activeSlots.map((s) => '$' + s.toString(16).toUpperCase().padStart(2, '0')).join(',')}`
                    : '✨ Create New Tile'}
              </button>

              {hasOverrideOnSelected && (
                <button
                  className="btn btn-warning btn-sm"
                  style={{ width: '100%', marginTop: 8 }}
                  disabled={isSaving}
                  onClick={handleRevert}
                >
                  ↩️ Revert Slot to Original
                </button>
              )}
            </section>

            {otherCustomTargets.length > 0 && (
              <section className="insp-section">
                <h4>📦 Send / Move to Custom Tileset</h4>
                <label className="field">
                  <span>Destination Tileset</span>
                  <select
                    className="select-input"
                    value={effTransferTarget}
                    onChange={(e) => setTransferTarget(e.target.value)}
                    disabled={transferring}
                  >
                    {otherCustomTargets.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.name} ({t.id})
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>Element Name (optional)</span>
                  <input
                    className="text-input"
                    placeholder={
                      selectedNamedTile?.name ||
                      matchingCustomSourceEl?.name ||
                      `tile_${selectedSlot.toString(16).padStart(2, '0')}`
                    }
                    value={transferName}
                    onChange={(e) => setTransferName(e.target.value)}
                    maxLength={32}
                  />
                </label>
                <div className="btn-row">
                  {matchingCustomSourceEl && (
                    <button
                      className="btn btn-sm"
                      style={{ flex: 1, borderColor: '#f59e0b', color: '#fde68a', fontWeight: 700 }}
                      disabled={transferring || !effTransferTarget}
                      onClick={() => handleSendTileToTileset('move')}
                      title={`Move grouped element '${matchingCustomSourceEl.name}' out of '${theme}' into '${effTransferTarget}'`}
                    >
                      {transferring ? '…' : '📦 Move →'}
                    </button>
                  )}
                  <button
                    className="btn btn-sm"
                    style={{ flex: 1 }}
                    disabled={transferring || !effTransferTarget}
                    onClick={() => handleSendTileToTileset('copy')}
                    title={`Copy this ${tileSize}×${tileSize} tile to '${effTransferTarget}'`}
                  >
                    {transferring ? '…' : '📋 Copy →'}
                  </button>
                </div>
              </section>
            )}
          </div>
        </div>
      </aside>

      {showWizard && bankData && (
        <PngImportWizard
          bankData={bankData}
          repoAssets={repoAssets}
          initialPal={activePal}
          selectedSlot={selectedSlot}
          initialTilesW={tileSize / 8}
          initialTilesH={tileSize / 8}
          onClose={() => setShowWizard(false)}
          onApplyToEditor={(grid, sz, pal, suggestedName) => {
            pushUndo(pixels);
            setTileSize(sz);
            setPixels(grid);
            setActivePal(pal);
            setNewTileName(suggestedName);
            setDirty(true);
            setShowWizard(false);
            setStatusMsg(`Loaded ${sz}×${sz} quantized PNG into Pixel Editor (unsaved — click Save to persist)`);
          }}
          onSavedToChr={async (slots, tw, th, pal, msg) => {
            setShowWizard(false);
            setActivePal(pal);
            setStatusMsg(msg);
            const nextSz: 8 | 16 = tw === 2 && th === 2 ? 16 : 8;
            await loadBank(theme, slots[0], nextSz);
            onAssetsUpdated(msg);
          }}
        />
      )}
    </div>
  );
};
