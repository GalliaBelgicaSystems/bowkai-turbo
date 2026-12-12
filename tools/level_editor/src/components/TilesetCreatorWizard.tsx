import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  BG_STAMPS,
  BG_THEMES,
  BgThemeDef,
  NES_MASTER_PALETTE,
  TILES,
  nesHexToRgb,
} from '../model/Arena';
import {
  RepoAssetItem,
  TilesetAssignmentPayload,
  createTilesetRemote,
} from '../io/api';
import {
  InternalGridResult,
  SheetDetectResult,
  buildGridStrippedCanvas,
  detectInternalGridLines,
  detectSheetRegions,
} from '../utils/gridDetect';

type FitMode = 'contain' | 'cover' | 'stretch';
type QuantMode = 'rgb' | 'luma';

interface CropRect {
  x: number;
  y: number;
  w: number;
  h: number;
}

interface TargetSlotOption {
  id: string;
  label: string;
  group: string;
  defaultW: number;
  defaultH: number;
  defaultPal: number;
}

interface AssignedEntry {
  target: string;
  label: string;
  tilesW: number;
  tilesH: number;
  pal: number;
  pixels: number[][];
  thumbUrl: string;
}

interface TilesetCreatorWizardProps {
  repoAssets: RepoAssetItem[];
  freeBanks: number[];
  onClose: () => void;
  onCreated: (newThemeId: string, newSky: string, updatedThemes: BgThemeDef[], msg: string) => void;
}

const BAYER_2X2 = [
  [-0.25, 0.25],
  [0.5, -0.5],
];

function hexToRgbTuple(hex: string): [number, number, number] {
  const rgb = hex.startsWith('0x') || hex.startsWith('0X') ? nesHexToRgb(hex) : hex;
  const clean = rgb.replace('#', '');
  return [
    parseInt(clean.slice(0, 2), 16) || 0,
    parseInt(clean.slice(2, 4), 16) || 0,
    parseInt(clean.slice(4, 6), 16) || 0,
  ];
}

function closestNesHex(r: number, g: number, b: number, excludeHex?: Set<string>): string {
  let best = '0x0F';
  let bestD = Infinity;
  for (const entry of NES_MASTER_PALETTE) {
    if (excludeHex && excludeHex.has(entry.hex)) continue;
    const [pr, pg, pb] = hexToRgbTuple(entry.rgb);
    const dr = r - pr;
    const dg = g - pg;
    const db = b - pb;
    const d = dr * dr * 0.3 + dg * dg * 0.59 + db * db * 0.11;
    if (d < bestD) {
      bestD = d;
      best = entry.hex;
    }
  }
  return best;
}

function autoExtractPalettesFromImage(img: HTMLImageElement): { sky: string; palettes: string[][] } {
  const c = document.createElement('canvas');
  const sw = Math.min(128, img.naturalWidth);
  const sh = Math.min(128, img.naturalHeight);
  c.width = sw;
  c.height = sh;
  const ctx = c.getContext('2d');
  if (!ctx) {
    return {
      sky: '0x21',
      palettes: [
        ['0x21', '0x07', '0x16', '0x37'],
        ['0x21', '0x09', '0x19', '0x2A'],
        ['0x21', '0x01', '0x11', '0x30'],
        ['0x21', '0x0F', '0x27', '0x30'],
      ],
    };
  }
  ctx.drawImage(img, 0, 0, sw, sh);
  const d = ctx.getImageData(0, 0, sw, sh).data;

  // Count mapped NES colors across the image
  const counts = new Map<string, number>();
  for (let i = 0; i < d.length; i += 4) {
    if (d[i + 3] < 128) continue;
    const h = closestNesHex(d[i], d[i + 1], d[i + 2]);
    counts.set(h, (counts.get(h) || 0) + 1);
  }
  const topLeftSky = d[3] >= 128 ? closestNesHex(d[0], d[1], d[2]) : '0x21';
  const sorted = Array.from(counts.entries())
    .sort((a, b) => b[1] - a[1])
    .map(([h]) => h);

  const lumaOf = (hex: string) => {
    const [r, g, b] = hexToRgbTuple(hex);
    return 0.299 * r + 0.587 * g + 0.114 * b;
  };
  const nonSky = sorted.filter((h) => h !== topLeftSky);
  const darks = nonSky.filter((h) => lumaOf(h) < 105);
  const mids = nonSky.filter((h) => lumaOf(h) >= 85 && lumaOf(h) < 195);
  const brights = nonSky.filter((h) => lumaOf(h) >= 165);

  const pick = (arr: string[], idx: number, fb: string) => arr[idx % arr.length] || fb;
  const sky = topLeftSky;
  return {
    sky,
    palettes: [
      [sky, pick(darks, 0, '0x07'), pick(mids, 0, '0x16'), pick(brights, 0, '0x37')],
      [sky, pick(darks, 1, '0x09'), pick(mids, 1, '0x19'), pick(brights, 1, '0x2A')],
      [sky, pick(darks, 2, '0x01'), pick(mids, 2, '0x11'), pick(brights, 2, '0x30')],
      [sky, '0x0F', pick(mids, 3, '0x27'), '0x30'],
    ],
  };
}

function quantizeCrop(
  src: HTMLImageElement | HTMLCanvasElement,
  crop: CropRect,
  tilesW: number,
  tilesH: number,
  palHex4: string[],
  fit: FitMode,
  quantMode: QuantMode,
  darkCut: number,
  brightCut: number,
  dither: boolean,
  keyCornerBg: boolean,
  keyWhiteBg: boolean,
  bgTol: number
): number[][] {
  const outW = tilesW * 8;
  const outH = tilesH * 8;
  const off = document.createElement('canvas');
  off.width = outW;
  off.height = outH;
  const ctx = off.getContext('2d');
  if (!ctx) return Array.from({ length: outH }, () => Array(outW).fill(0));

  ctx.imageSmoothingEnabled = false;
  ctx.clearRect(0, 0, outW, outH);

  const srcW = src instanceof HTMLImageElement ? src.naturalWidth : src.width;
  const srcH = src instanceof HTMLImageElement ? src.naturalHeight : src.height;
  const sx = Math.max(0, Math.min(srcW - 1, Math.round(crop.x)));
  const sy = Math.max(0, Math.min(srcH - 1, Math.round(crop.y)));
  const sw = Math.max(1, Math.min(srcW - sx, Math.round(crop.w)));
  const sh = Math.max(1, Math.min(srcH - sy, Math.round(crop.h)));

  if (fit === 'stretch') {
    ctx.drawImage(src, sx, sy, sw, sh, 0, 0, outW, outH);
  } else if (fit === 'contain') {
    const scale = Math.min(outW / sw, outH / sh);
    const dw = Math.max(1, Math.round(sw * scale));
    const dh = Math.max(1, Math.round(sh * scale));
    ctx.drawImage(src, sx, sy, sw, sh, Math.floor((outW - dw) / 2), Math.floor((outH - dh) / 2), dw, dh);
  } else {
    const scale = Math.max(outW / sw, outH / sh);
    const cw = outW / scale;
    const ch = outH / scale;
    ctx.drawImage(src, sx + (sw - cw) / 2, sy + (sh - ch) / 2, cw, ch, 0, 0, outW, outH);
  }

  let bgR = 0, bgG = 0, bgB = 0, bgA = 0;
  if (keyCornerBg) {
    const p1 = document.createElement('canvas');
    p1.width = 1;
    p1.height = 1;
    const pctx = p1.getContext('2d');
    if (pctx) {
      pctx.drawImage(src, sx, sy, 1, 1, 0, 0, 1, 1);
      const d1 = pctx.getImageData(0, 0, 1, 1).data;
      bgR = d1[0]; bgG = d1[1]; bgB = d1[2]; bgA = d1[3];
    }
  }

  const data = ctx.getImageData(0, 0, outW, outH).data;
  const palRgb = palHex4.map(hexToRgbTuple);
  const out: number[][] = Array.from({ length: outH }, () => Array(outW).fill(0));

  for (let y = 0; y < outH; y++) {
    for (let x = 0; x < outW; x++) {
      const idx = (y * outW + x) * 4;
      let r = data[idx], g = data[idx + 1], b = data[idx + 2];
      const a = data[idx + 3];
      if (a < 128) { out[y][x] = 0; continue; }
      if (keyWhiteBg && r >= 255 - bgTol && g >= 255 - bgTol && b >= 255 - bgTol) { out[y][x] = 0; continue; }
      if (keyCornerBg && bgA >= 128 && Math.max(Math.abs(r - bgR), Math.abs(g - bgG), Math.abs(b - bgB)) <= bgTol) {
        out[y][x] = 0;
        continue;
      }
      if (dither) {
        const bias = BAYER_2X2[y & 1][x & 1] * 28;
        r = Math.max(0, Math.min(255, r + bias));
        g = Math.max(0, Math.min(255, g + bias));
        b = Math.max(0, Math.min(255, b + bias));
      }
      if (quantMode === 'luma') {
        const luma = 0.299 * r + 0.587 * g + 0.114 * b;
        out[y][x] = luma < darkCut ? 1 : luma < brightCut ? 2 : 3;
      } else {
        let bestC = 1;
        let bestD = Infinity;
        for (let c = 1; c <= 3; c++) {
          const [pr, pg, pb] = palRgb[c];
          const dr = r - pr, dg = g - pg, db = b - pb;
          const dist = dr * dr * 0.3 + dg * dg * 0.59 + db * db * 0.11;
          if (dist < bestD) { bestD = dist; bestC = c; }
        }
        out[y][x] = bestC;
      }
    }
  }
  return out;
}

function renderThumbDataUrl(pixels: number[][], palHex4: string[]): string {
  const h = pixels.length;
  const w = pixels[0]?.length || 8;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');
  if (!ctx) return '';
  const rgbs = palHex4.map(nesHexToRgb);
  ctx.fillStyle = rgbs[0];
  ctx.fillRect(0, 0, w, h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const v = pixels[y][x];
      if (v !== 0) {
        ctx.fillStyle = rgbs[v];
        ctx.fillRect(x, y, 1, 1);
      }
    }
  }
  return c.toDataURL('image/png');
}

function autoTrim(img: HTMLImageElement, keyCorner: boolean, keyWhite: boolean, tol: number): CropRect {
  const w = img.naturalWidth, h = img.naturalHeight;
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const ctx = c.getContext('2d');
  if (!ctx) return { x: 0, y: 0, w, h };
  ctx.drawImage(img, 0, 0);
  const d = ctx.getImageData(0, 0, w, h).data;
  const bgR = d[0], bgG = d[1], bgB = d[2], bgA = d[3];
  let minX = w, minY = h, maxX = -1, maxY = -1;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4;
      const r = d[i], g = d[i + 1], b = d[i + 2], a = d[i + 3];
      if (a < 128) continue;
      if (keyWhite && r >= 255 - tol && g >= 255 - tol && b >= 255 - tol) continue;
      if (keyCorner && bgA >= 128 && Math.max(Math.abs(r - bgR), Math.abs(g - bgG), Math.abs(b - bgB)) <= tol) continue;
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
  }
  if (maxX < minX || maxY < minY) return { x: 0, y: 0, w, h };
  return { x: minX, y: minY, w: maxX - minX + 1, h: maxY - minY + 1 };
}

const TARGET_OPTIONS: TargetSlotOption[] = [
  ...TILES.filter((t) => t.char !== '.').map((t) => ({
    id: t.id,
    label: `'${t.char}' ${t.name} (1×1)`,
    group: 'Terrain & Level Tiles',
    defaultW: 1,
    defaultH: 1,
    defaultPal: t.pal,
  })),
  ...BG_STAMPS.filter((s) => s.id !== 'fuji').map((s) => ({
    id: `stamp:${s.id}`,
    label: `${s.name} (${s.w}×${s.h})`,
    group: 'Scenic Multi-Tile Stamps',
    defaultW: s.w,
    defaultH: s.h,
    defaultPal: s.defaultPal,
  })),
  { id: 'slot:90', label: 'Custom CHR Slot ($90)', group: 'Custom CHR Slot', defaultW: 2, defaultH: 2, defaultPal: 0 },
];

export const TilesetCreatorWizard: React.FC<TilesetCreatorWizardProps> = ({
  repoAssets,
  freeBanks,
  onClose,
  onCreated,
}) => {
  const [step, setStep] = useState<1 | 2 | 3>(1);

  // Step 1: Metadata, Reference Image & 4 NES Subpalettes
  const [tsName, setTsName] = useState<string>('Autumn Shrine');
  const [tsId, setTsId] = useState<string>('autumn_shrine');
  const [baseTheme, setBaseTheme] = useState<string>('japan');
  const [img, setImg] = useState<HTMLImageElement | null>(null);
  const [sourceName, setSourceName] = useState<string>('');
  const [selectedAsset, setSelectedAsset] = useState<string>('');

  const [skyHex, setSkyHex] = useState<string>('0x21');
  const [palettes, setPalettes] = useState<string[][]>([
    ['0x21', '0x07', '0x16', '0x37'],
    ['0x21', '0x09', '0x19', '0x2A'],
    ['0x21', '0x01', '0x11', '0x30'],
    ['0x21', '0x0F', '0x27', '0x30'],
  ]);
  // Which palette slot is currently targeted by the 54-color NES picker
  const [editingColorSlot, setEditingColorSlot] = useState<{ pal: -1 | 0 | 1 | 2 | 3; idx: number }>({
    pal: -1,
    idx: 0,
  });

  // Step 2: Slicing & Assigning Tiles from the Reference Image
  const [crop, setCrop] = useState<CropRect>({ x: 0, y: 0, w: 32, h: 32 });
  const [cropZoom, setCropZoom] = useState<'fit' | 1 | 2 | 4>('fit');
  const [dragMode, setDragMode] = useState<'none' | 'draw' | 'move'>('none');
  const dragStartRef = useRef<{ x: number; y: number; origCrop: CropRect; moved?: boolean } | null>(null);
  const [sheetDetect, setSheetDetect] = useState<SheetDetectResult | null>(null);
  const [showAutoBoxes, setShowAutoBoxes] = useState<boolean>(true);
  const [stripGridLines, setStripGridLines] = useState<boolean>(true);

  const [targetSlot, setTargetSlot] = useState<string>('stone_top');
  const [customSlotHex, setCustomSlotHex] = useState<string>('90');
  const [tilesW, setTilesW] = useState<number>(1);
  const [tilesH, setTilesH] = useState<number>(1);
  const [palIdx, setPalIdx] = useState<number>(1);
  const [fitMode, setFitMode] = useState<FitMode>('contain');
  const [quantMode, setQuantMode] = useState<QuantMode>('rgb');
  const [darkCut, setDarkCut] = useState<number>(85);
  const [brightCut, setBrightCut] = useState<number>(178);
  const [dither, setDither] = useState<boolean>(false);
  const [keyCornerBg, setKeyCornerBg] = useState<boolean>(false);
  const [keyWhiteBg, setKeyWhiteBg] = useState<boolean>(false);
  const [bgTol, setBgTol] = useState<number>(24);

  const [assignments, setAssignments] = useState<AssignedEntry[]>([]);

  // Step 3: Save
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cropCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const quantCanvasRef = useRef<HTMLCanvasElement | null>(null);

  const assetGroups = useMemo(() => {
    const map = new Map<string, RepoAssetItem[]>();
    for (const a of repoAssets) {
      if (!map.has(a.group)) map.set(a.group, []);
      map.get(a.group)!.push(a);
    }
    return Array.from(map.entries());
  }, [repoAssets]);

  const targetGroups = useMemo(() => {
    const map = new Map<string, TargetSlotOption[]>();
    for (const t of TARGET_OPTIONS) {
      if (!map.has(t.group)) map.set(t.group, []);
      map.get(t.group)!.push(t);
    }
    return Array.from(map.entries());
  }, []);

  const updateSky = (hex: string) => {
    setSkyHex(hex);
    setPalettes((prev) => prev.map((p) => [hex, p[1], p[2], p[3]]));
  };

  const applyNesColorPick = (hex: string) => {
    if (editingColorSlot.pal === -1) {
      updateSky(hex);
    } else {
      const pIdx = editingColorSlot.pal;
      const cIdx = editingColorSlot.idx;
      setPalettes((prev) =>
        prev.map((row, r) => (r === pIdx ? row.map((v, i) => (i === cIdx ? hex : v)) : row))
      );
    }
  };

  const handleLoadImage = (loaded: HTMLImageElement, fname: string) => {
    setImg(loaded);
    setSourceName(fname);
    const det = detectSheetRegions(loaded);
    setSheetDetect(det);
    const firstCrop =
      det.regions.length > 0
        ? det.regions[0]
        : { x: 0, y: 0, w: Math.min(loaded.naturalWidth, 128), h: Math.min(loaded.naturalHeight, 128) };
    setCrop(firstCrop);
    setCropZoom('fit');
  };

  const handleDiskFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const url = URL.createObjectURL(file);
    const im = new Image();
    im.onload = () => {
      URL.revokeObjectURL(url);
      handleLoadImage(im, file.name);
    };
    im.src = url;
    e.target.value = '';
  };

  const handleRepoAsset = (relPath: string) => {
    setSelectedAsset(relPath);
    if (!relPath) return;
    const im = new Image();
    im.onload = () => {
      handleLoadImage(im, relPath.split('/').pop() || relPath);
    };
    im.src = `/api/assets/file?path=${encodeURIComponent(relPath)}`;
  };

  const cropDisplay = useMemo(() => {
    if (!img) return { scale: 1, dw: 420, dh: 300 };
    const iw = img.naturalWidth, ih = img.naturalHeight;
    let scale = 1;
    if (cropZoom === 'fit') {
      scale = Math.min(440 / iw, 340 / ih);
      if (scale >= 1) scale = Math.max(1, Math.floor(scale));
    } else {
      scale = cropZoom;
    }
    return { scale, dw: Math.max(1, Math.round(iw * scale)), dh: Math.max(1, Math.round(ih * scale)) };
  }, [img, cropZoom]);

  const activePalHex = palettes[palIdx] ?? palettes[0];

  const internalGrid: InternalGridResult | null = useMemo(() => {
    if (!img || crop.w < 14 || crop.h < 14) return null;
    return detectInternalGridLines(img, crop);
  }, [img, crop]);

  const hasDetectedGrid = Boolean(
    internalGrid && (internalGrid.vLines.length > 0 || internalGrid.hLines.length > 0) &&
    (internalGrid.cellsX.length > 0 || internalGrid.cellsY.length > 0)
  );

  const quantized = useMemo(() => {
    if (!img) return null;
    if (stripGridLines && hasDetectedGrid && internalGrid) {
      const cleanCanvas = buildGridStrippedCanvas(img, crop, internalGrid);
      return quantizeCrop(
        cleanCanvas,
        { x: 0, y: 0, w: cleanCanvas.width, h: cleanCanvas.height },
        tilesW,
        tilesH,
        activePalHex,
        fitMode,
        quantMode,
        darkCut,
        brightCut,
        dither,
        keyCornerBg,
        keyWhiteBg,
        bgTol
      );
    }
    return quantizeCrop(
      img,
      crop,
      tilesW,
      tilesH,
      activePalHex,
      fitMode,
      quantMode,
      darkCut,
      brightCut,
      dither,
      keyCornerBg,
      keyWhiteBg,
      bgTol
    );
  }, [img, crop, stripGridLines, hasDetectedGrid, internalGrid, tilesW, tilesH, activePalHex, fitMode, quantMode, darkCut, brightCut, dither, keyCornerBg, keyWhiteBg, bgTol]);

  // Draw Step 2 Crop Canvas
  useEffect(() => {
    if (step !== 2 || !img) return;
    const canvas = cropCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const { dw, dh, scale } = cropDisplay;
    canvas.width = dw;
    canvas.height = dh;

    ctx.fillStyle = '#141923';
    ctx.fillRect(0, 0, dw, dh);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(img, 0, 0, dw, dh);

    const cx = crop.x * scale, cy = crop.y * scale, cw = crop.w * scale, ch = crop.h * scale;
    ctx.fillStyle = 'rgba(0, 0, 0, 0.56)';
    ctx.fillRect(0, 0, dw, cy);
    ctx.fillRect(0, cy + ch, dw, dh - (cy + ch));
    ctx.fillRect(0, cy, cx, ch);
    ctx.fillRect(cx + cw, cy, dw - (cx + cw), ch);

    if (showAutoBoxes && sheetDetect && sheetDetect.regions.length > 0) {
      ctx.save();
      ctx.strokeStyle = 'rgba(63, 185, 80, 0.72)';
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 3]);
      for (const r of sheetDetect.regions) {
        ctx.strokeRect(r.x * scale + 0.5, r.y * scale + 0.5, Math.max(2, r.w * scale - 1), Math.max(2, r.h * scale - 1));
      }
      ctx.restore();
    }

    if (hasDetectedGrid && internalGrid) {
      ctx.save();
      ctx.strokeStyle = '#3fb950';
      ctx.lineWidth = 1.5;
      for (const vl of internalGrid.vLines) {
        const gx = (crop.x + vl.center) * scale;
        ctx.beginPath(); ctx.moveTo(gx, cy); ctx.lineTo(gx, cy + ch); ctx.stroke();
      }
      for (const hl of internalGrid.hLines) {
        const gy = (crop.y + hl.center) * scale;
        ctx.beginPath(); ctx.moveTo(cx, gy); ctx.lineTo(cx + cw, gy); ctx.stroke();
      }
      ctx.restore();
    } else {
      ctx.strokeStyle = 'rgba(255, 215, 0, 0.5)';
      ctx.lineWidth = 1;
      for (let i = 1; i < tilesW; i++) {
        const gx = cx + (cw * i) / tilesW;
        ctx.beginPath(); ctx.moveTo(gx, cy); ctx.lineTo(gx, cy + ch); ctx.stroke();
      }
      for (let j = 1; j < tilesH; j++) {
        const gy = cy + (ch * j) / tilesH;
        ctx.beginPath(); ctx.moveTo(cx, gy); ctx.lineTo(cx + cw, gy); ctx.stroke();
      }
    }
    ctx.strokeStyle = '#58a6ff';
    ctx.lineWidth = 2;
    ctx.strokeRect(cx + 1, cy + 1, Math.max(2, cw - 2), Math.max(2, ch - 2));
  }, [step, img, crop, cropDisplay, tilesW, tilesH, showAutoBoxes, sheetDetect, hasDetectedGrid, internalGrid]);

  // Draw Step 2 Live Quantized Preview
  useEffect(() => {
    if (step !== 2 || !quantized || !quantCanvasRef.current) return;
    const canvas = quantCanvasRef.current;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const outW = tilesW * 8, outH = tilesH * 8;
    const pxScale = Math.max(2, Math.floor(Math.min(180 / outW, 140 / outH)));
    canvas.width = outW * pxScale;
    canvas.height = outH * pxScale;
    const rgbs = activePalHex.map(nesHexToRgb);
    ctx.fillStyle = rgbs[0];
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (let y = 0; y < outH; y++) {
      for (let x = 0; x < outW; x++) {
        const v = quantized[y][x];
        if (v !== 0) {
          ctx.fillStyle = rgbs[v];
          ctx.fillRect(x * pxScale, y * pxScale, pxScale, pxScale);
        }
      }
    }
    ctx.strokeStyle = 'rgba(255, 215, 0, 0.45)';
    ctx.lineWidth = 1;
    for (let tx = 1; tx < tilesW; tx++) {
      ctx.beginPath(); ctx.moveTo(tx * 8 * pxScale + 0.5, 0); ctx.lineTo(tx * 8 * pxScale + 0.5, canvas.height); ctx.stroke();
    }
    for (let ty = 1; ty < tilesH; ty++) {
      ctx.beginPath(); ctx.moveTo(0, ty * 8 * pxScale + 0.5); ctx.lineTo(canvas.width, ty * 8 * pxScale + 0.5); ctx.stroke();
    }
  }, [step, quantized, tilesW, tilesH, activePalHex]);

  const eventToImagePx = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!img || !cropCanvasRef.current) return { x: 0, y: 0 };
    const rect = cropCanvasRef.current.getBoundingClientRect();
    return {
      x: Math.max(0, Math.min(img.naturalWidth, Math.round(((e.clientX - rect.left) / rect.width) * img.naturalWidth))),
      y: Math.max(0, Math.min(img.naturalHeight, Math.round(((e.clientY - rect.top) / rect.height) * img.naturalHeight))),
    };
  };

  const handleCropMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!img) return;
    const pt = eventToImagePx(e);
    const inside =
      pt.x >= crop.x && pt.x <= crop.x + crop.w && pt.y >= crop.y && pt.y <= crop.y + crop.h &&
      (crop.w < img.naturalWidth || crop.h < img.naturalHeight);
    if (inside && !e.shiftKey) {
      setDragMode('move');
      dragStartRef.current = { x: pt.x, y: pt.y, origCrop: { ...crop }, moved: false };
    } else {
      setDragMode('draw');
      dragStartRef.current = { x: pt.x, y: pt.y, origCrop: { ...crop }, moved: false };
    }
  };

  const handleCropMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!img || dragMode === 'none' || !dragStartRef.current) return;
    const pt = eventToImagePx(e);
    const st = dragStartRef.current;
    if (Math.abs(pt.x - st.x) >= 3 || Math.abs(pt.y - st.y) >= 3) st.moved = true;
    if (!st.moved) return;
    if (dragMode === 'move') {
      setCrop({
        ...st.origCrop,
        x: Math.max(0, Math.min(img.naturalWidth - st.origCrop.w, st.origCrop.x + (pt.x - st.x))),
        y: Math.max(0, Math.min(img.naturalHeight - st.origCrop.h, st.origCrop.y + (pt.y - st.y))),
      });
    } else {
      setCrop({
        x: Math.min(st.x, pt.x),
        y: Math.min(st.y, pt.y),
        w: Math.max(1, Math.abs(pt.x - st.x)),
        h: Math.max(1, Math.abs(pt.y - st.y)),
      });
    }
  };

  const handleCropMouseUp = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (img && dragMode !== 'none' && dragStartRef.current && !dragStartRef.current.moved) {
      if (showAutoBoxes && sheetDetect && sheetDetect.regions.length > 0) {
        const pt = eventToImagePx(e);
        const hit = sheetDetect.regions.find(
          (r) => pt.x >= r.x && pt.x <= r.x + r.w && pt.y >= r.y && pt.y <= r.y + r.h
        );
        if (hit) {
          setCrop({ ...hit });
          const ig = detectInternalGridLines(img, hit);
          if (ig.inferredW) setTilesW(ig.inferredW);
          if (ig.inferredH) setTilesH(ig.inferredH);
        }
      }
    } else if (img && dragMode === 'draw' && dragStartRef.current?.moved) {
      const ig = detectInternalGridLines(img, crop);
      if (ig.inferredW && ig.vLines.length >= 2) setTilesW(ig.inferredW);
      if (ig.inferredH && ig.hLines.length >= 2) setTilesH(ig.inferredH);
    }
    setDragMode('none');
  };

  const handleSelectTarget = (id: string) => {
    setTargetSlot(id);
    const opt = TARGET_OPTIONS.find((t) => t.id === id);
    if (opt) {
      setTilesW(opt.defaultW);
      setTilesH(opt.defaultH);
      setPalIdx(opt.defaultPal);
    }
  };

  const handleAssignCurrent = () => {
    if (!quantized) return;
    const effectiveTarget = targetSlot.startsWith('slot:') ? `slot:${customSlotHex.trim() || '90'}` : targetSlot;
    const opt = TARGET_OPTIONS.find((t) => t.id === targetSlot);
    const label = targetSlot.startsWith('slot:') ? `Slot $${(customSlotHex.trim() || '90').toUpperCase()}` : opt?.label || effectiveTarget;
    const thumbUrl = renderThumbDataUrl(quantized, activePalHex);
    const entry: AssignedEntry = {
      target: effectiveTarget,
      label,
      tilesW,
      tilesH,
      pal: palIdx,
      pixels: quantized.map((r) => [...r]),
      thumbUrl,
    };
    setAssignments((prev) => [...prev.filter((a) => a.target !== effectiveTarget), entry]);
  };

  const handleCreateTileset = async () => {
    const cleanId = tsId.trim().toLowerCase();
    if (!/^[a-z][a-z0-9_]{0,23}$/.test(cleanId)) {
      setSaveError('Invalid tileset ID (use lowercase letters, numbers, underscores)');
      return;
    }
    setIsSaving(true);
    setSaveError(null);
    try {
      const payloadAssignments: TilesetAssignmentPayload[] = assignments.map((a) => ({
        target: a.target,
        tilesW: a.tilesW,
        tilesH: a.tilesH,
        pal: a.pal,
        pixels: a.pixels,
      }));
      const res = await createTilesetRemote({
        id: cleanId,
        name: tsName.trim() || cleanId,
        baseTheme,
        sky: skyHex,
        palettes,
        assignments: payloadAssignments,
      });
      if (res.success && res.themes) {
        onCreated(
          cleanId,
          skyHex,
          res.themes,
          `Created new tileset '${tsName.trim() || cleanId}' in CHR0 Bank #${res.bank} (${assignments.length} assigned pieces)!`
        );
      } else {
        setSaveError(res.error || 'Failed to create tileset');
      }
    } catch (err: any) {
      setSaveError(err.message);
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card wizard-modal ts-creator-modal" onClick={(e) => e.stopPropagation()}>
        <div className="row-between">
          <div>
            <h3>🎨 Create New NES Tileset from Reference Image</h3>
            <div className="muted">
              Allocates a real 4KB CHR0 bank in <code>assets/tiles.chr</code> ({freeBanks.length} free banks:{' '}
              {freeBanks.length > 0 ? `#${freeBanks[0]}..#${freeBanks[freeBanks.length - 1]}` : 'none'})
            </div>
          </div>
          <button className="btn-mini" onClick={onClose}>
            ✕
          </button>
        </div>

        <div className="wizard-stepper">
          <button className={`wizard-step ${step === 1 ? 'active' : ''}`} onClick={() => setStep(1)}>
            1. Reference &amp; NES Palette
          </button>
          <button
            className={`wizard-step ${step === 2 ? 'active' : ''}`}
            disabled={!img}
            onClick={() => img && setStep(2)}
          >
            2. Slice &amp; Assign Tiles ({assignments.length})
          </button>
          <button className={`wizard-step ${step === 3 ? 'active' : ''}`} onClick={() => setStep(3)}>
            3. Review &amp; Create Tileset
          </button>
        </div>

        {/* STEP 1: Name, Reference Image & Full 54-Color NES Palette Picker */}
        {step === 1 && (
          <div className="wizard-body wizard-step2-grid">
            <div className="wizard-controls-col">
              <div className="insp-section">
                <h4>Tileset Identity &amp; Base Template</h4>
                <label className="field">
                  <span>Tileset Name</span>
                  <input
                    className="text-input"
                    value={tsName}
                    onChange={(e) => {
                      setTsName(e.target.value);
                      setTsId(
                        e.target.value
                          .toLowerCase()
                          .replace(/[^a-z0-9]+/g, '_')
                          .replace(/^_+|_+$/g, '')
                          .slice(0, 24) || 'custom_ts'
                      );
                    }}
                    maxLength={36}
                  />
                </label>
                <label className="field">
                  <span>Tileset ID (lowercase slug)</span>
                  <input
                    className="text-input"
                    value={tsId}
                    onChange={(e) => setTsId(e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, ''))}
                    maxLength={24}
                  />
                </label>
                <label className="field">
                  <span>Base Template (keeps HUD font &amp; fallback tiles)</span>
                  <select className="select-input" value={baseTheme} onChange={(e) => setBaseTheme(e.target.value)}>
                    {BG_THEMES.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.name} (Bank #{t.chr0})
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="insp-section">
                <h4>Reference Image Source</h4>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/png,image/webp,image/gif,image/jpeg"
                  style={{ display: 'none' }}
                  onChange={handleDiskFile}
                />
                <button
                  className="btn btn-primary"
                  style={{ width: '100%', marginBottom: 8 }}
                  onClick={() => fileInputRef.current?.click()}
                >
                  📂 Choose Reference PNG from Disk...
                </button>
                <select
                  className="select-input"
                  style={{ width: '100%' }}
                  value={selectedAsset}
                  onChange={(e) => handleRepoAsset(e.target.value)}
                >
                  <option value="">📚 Or pick a repo reference sheet ({repoAssets.length} PNGs)...</option>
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
                {img && (
                  <div className="row-between" style={{ marginTop: 8 }}>
                    <span className="muted">
                      Loaded: <strong>{sourceName}</strong> ({img.naturalWidth}×{img.naturalHeight})
                    </span>
                    <button
                      className="btn btn-sm btn-accent"
                      onClick={() => {
                        const auto = autoExtractPalettesFromImage(img);
                        setSkyHex(auto.sky);
                        setPalettes(auto.palettes);
                      }}
                    >
                      ✨ Auto-Pick Palette
                    </button>
                  </div>
                )}
              </div>
            </div>

            {/* Right: 4 NES Subpalettes + Full 54-Color NES 2C02 Master Palette */}
            <div className="wizard-controls-col">
              <div className="insp-section">
                <h4>NES Sky &amp; 4 Subpalettes (Click any slot to edit)</h4>
                <div className="ts-pal-editor-rows">
                  <div className="ts-pal-row">
                    <span className="ts-pal-lbl">Sky (0)</span>
                    <button
                      className={`ts-pal-slot ${editingColorSlot.pal === -1 ? 'active' : ''}`}
                      onClick={() => setEditingColorSlot({ pal: -1, idx: 0 })}
                    >
                      <span className="nes-swatch" style={{ background: nesHexToRgb(skyHex) }} />
                      <span>{skyHex}</span>
                    </button>
                    <span className="muted">Shared across P0..P3</span>
                  </div>

                  {(['P0 Wood/Props', 'P1 Ground', 'P2 Sky/Spikes', 'P3 HUD/Gold'] as const).map((lbl, pi) => (
                    <div key={pi} className="ts-pal-row">
                      <span className="ts-pal-lbl">{lbl}</span>
                      {[1, 2, 3].map((ci) => {
                        const hex = palettes[pi][ci];
                        const isSel = editingColorSlot.pal === pi && editingColorSlot.idx === ci;
                        return (
                          <button
                            key={ci}
                            className={`ts-pal-slot ${isSel ? 'active' : ''}`}
                            onClick={() => setEditingColorSlot({ pal: pi as 0 | 1 | 2 | 3, idx: ci })}
                          >
                            <span className="nes-swatch" style={{ background: nesHexToRgb(hex) }} />
                            <span>{hex}</span>
                          </button>
                        );
                      })}
                    </div>
                  ))}
                </div>
              </div>

              <div className="insp-section">
                <h4>
                  54-Color NES Master Palette →{' '}
                  {editingColorSlot.pal === -1
                    ? 'Sky (Color 0)'
                    : `P${editingColorSlot.pal} Color ${editingColorSlot.idx}`}
                </h4>
                <div className="nes-master-grid">
                  {NES_MASTER_PALETTE.map((c) => {
                    const currentHex =
                      editingColorSlot.pal === -1 ? skyHex : palettes[editingColorSlot.pal][editingColorSlot.idx];
                    return (
                      <button
                        key={c.hex}
                        className={`nes-master-cell ${currentHex === c.hex ? 'active' : ''}`}
                        style={{ background: c.rgb }}
                        onClick={() => applyNesColorPick(c.hex)}
                        title={`NES ${c.hex} (${c.rgb})`}
                      />
                    );
                  })}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* STEP 2: Interactive Slice & Assign Tiles from the Reference Sheet */}
        {step === 2 && img && (
          <div className="wizard-body">
            <div className="wizard-step2-grid">
              {/* Left: Crop Canvas */}
              <div className="wizard-controls-col">
                <div className="wizard-crop-toolbar">
                  <div className="btn-row">
                    <button
                      className="btn-mini"
                      onClick={() => setCrop({ x: 0, y: 0, w: img.naturalWidth, h: img.naturalHeight })}
                    >
                      Full
                    </button>
                    <button
                      className="btn-mini"
                      onClick={() => setCrop(autoTrim(img, keyCornerBg, keyWhiteBg, bgTol))}
                    >
                      ✨ Trim
                    </button>
                    <button
                      className="btn-mini"
                      onClick={() =>
                        setCrop((c) => ({
                          x: Math.floor(c.x / 8) * 8,
                          y: Math.floor(c.y / 8) * 8,
                          w: Math.max(8, Math.round(c.w / 8) * 8),
                          h: Math.max(8, Math.round(c.h / 8) * 8),
                        }))
                      }
                    >
                      Snap 8px
                    </button>
                    {sheetDetect && sheetDetect.regions.length > 0 && (
                      <button
                        className={`btn-mini ${showAutoBoxes ? 'active' : ''}`}
                        onClick={() => setShowAutoBoxes((v) => !v)}
                        title={sheetDetect.summary}
                      >
                        🔍 Boxes ({sheetDetect.regions.length})
                      </button>
                    )}
                    {hasDetectedGrid && (
                      <button
                        className={`btn-mini ${stripGridLines ? 'active' : ''}`}
                        onClick={() => setStripGridLines((v) => !v)}
                        title="Strip detected grid line pixels cleanly before quantizing"
                      >
                        ✂️ Strip Grid ({internalGrid?.cellsX.length || 1}×{internalGrid?.cellsY.length || 1})
                      </button>
                    )}
                  </div>
                  <div className="btn-row">
                    {(['fit', 1, 2, 4] as const).map((z) => (
                      <button
                        key={String(z)}
                        className={`btn-mini ${cropZoom === z ? 'active' : ''}`}
                        onClick={() => setCropZoom(z)}
                      >
                        {z === 'fit' ? 'Fit' : `${z}×`}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="wizard-crop-stage">
                  <canvas
                    ref={cropCanvasRef}
                    className="wizard-crop-canvas"
                    onMouseDown={handleCropMouseDown}
                    onMouseMove={handleCropMouseMove}
                    onMouseUp={handleCropMouseUp}
                    onMouseLeave={() => setDragMode('none')}
                  />
                </div>
                <div className="muted">
                  {hasDetectedGrid && internalGrid ? (
                    <span className="check-ok">
                      ✓ Detected {internalGrid.vLines.length}V × {internalGrid.hLines.length}H grid lines →{' '}
                      {internalGrid.cellsX.length || 1}×{internalGrid.cellsY.length || 1} tiles
                      {stripGridLines ? ' (stripping lines)' : ''}
                    </span>
                  ) : (
                    <>
                      Crop: ({crop.x}, {crop.y}) {crop.w}×{crop.h}px ·{' '}
                      {sheetDetect && sheetDetect.regions.length > 0
                        ? 'Click any green box or drag to crop'
                        : 'Drag to box-select · Drag inside to slide'}
                    </>
                  )}
                </div>
              </div>

              {/* Right: Target Slot, Tile Dimensions, Palette & Live Quantize */}
              <div className="wizard-controls-col">
                <div className="insp-section">
                  <h4>Assign Cropped Piece to Tileset Slot</h4>
                  <label className="field">
                    <span>Target Tile / Prop Slot</span>
                    <select
                      className="select-input"
                      value={targetSlot}
                      onChange={(e) => handleSelectTarget(e.target.value)}
                    >
                      {targetGroups.map(([group, items]) => (
                        <optgroup key={group} label={group}>
                          {items.map((opt) => (
                            <option key={opt.id} value={opt.id}>
                              {opt.label}
                            </option>
                          ))}
                        </optgroup>
                      ))}
                    </select>
                  </label>

                  {targetSlot.startsWith('slot:') && (
                    <label className="field">
                      <span>CHR Start Slot (Hex)</span>
                      <input
                        className="text-input"
                        value={customSlotHex}
                        onChange={(e) => setCustomSlotHex(e.target.value)}
                        maxLength={4}
                      />
                    </label>
                  )}

                  <div className="wizard-dim-row">
                    <label className="field" style={{ flex: 1 }}>
                      <span>Tiles Wide</span>
                      <input
                        type="number"
                        className="num-input"
                        min={1}
                        max={8}
                        value={tilesW}
                        onChange={(e) => setTilesW(Math.max(1, Math.min(8, Number(e.target.value) || 1)))}
                      />
                    </label>
                    <label className="field" style={{ flex: 1 }}>
                      <span>Tiles High</span>
                      <input
                        type="number"
                        className="num-input"
                        min={1}
                        max={8}
                        value={tilesH}
                        onChange={(e) => setTilesH(Math.max(1, Math.min(8, Number(e.target.value) || 1)))}
                      />
                    </label>
                    <label className="field" style={{ flex: 1 }}>
                      <span>Fit</span>
                      <select
                        className="select-input"
                        value={fitMode}
                        onChange={(e) => setFitMode(e.target.value as FitMode)}
                      >
                        <option value="contain">Contain</option>
                        <option value="cover">Cover</option>
                        <option value="stretch">Stretch</option>
                      </select>
                    </label>
                  </div>

                  <div className="row-between" style={{ marginTop: 6 }}>
                    <div className="btn-row">
                      {[0, 1, 2, 3].map((p) => (
                        <button
                          key={p}
                          className={`btn-mini ${palIdx === p ? 'active' : ''}`}
                          onClick={() => setPalIdx(p)}
                        >
                          P{p}
                        </button>
                      ))}
                    </div>
                    <select
                      className="select-input"
                      value={quantMode}
                      onChange={(e) => setQuantMode(e.target.value as QuantMode)}
                    >
                      <option value="rgb">Palette RGB</option>
                      <option value="luma">Luma Ramp</option>
                    </select>
                  </div>

                  {quantMode === 'luma' && (
                    <div className="wizard-dim-row" style={{ marginTop: 6 }}>
                      <label className="field" style={{ flex: 1 }}>
                        <span>Dark: {darkCut}</span>
                        <input type="range" min={16} max={160} value={darkCut} onChange={(e) => setDarkCut(Number(e.target.value))} />
                      </label>
                      <label className="field" style={{ flex: 1 }}>
                        <span>Bright: {brightCut}</span>
                        <input type="range" min={100} max={240} value={brightCut} onChange={(e) => setBrightCut(Number(e.target.value))} />
                      </label>
                    </div>
                  )}

                  <div className="btn-row" style={{ marginTop: 4 }}>
                    <label className="tile-ed-checkbox">
                      <input type="checkbox" checked={dither} onChange={(e) => setDither(e.target.checked)} />
                      <span>Dither</span>
                    </label>
                    <label className="tile-ed-checkbox">
                      <input type="checkbox" checked={keyCornerBg} onChange={(e) => setKeyCornerBg(e.target.checked)} />
                      <span>Corner BG→0</span>
                    </label>
                    <label className="tile-ed-checkbox">
                      <input type="checkbox" checked={keyWhiteBg} onChange={(e) => setKeyWhiteBg(e.target.checked)} />
                      <span>White→0</span>
                    </label>
                  </div>

                  <div className="wizard-preview-box" style={{ minHeight: 96, marginTop: 8 }}>
                    <canvas ref={quantCanvasRef} className="tile-preview-canvas" />
                  </div>

                  <button
                    className="btn btn-primary"
                    style={{ width: '100%', marginTop: 8, fontWeight: 700 }}
                    onClick={handleAssignCurrent}
                  >
                    ➕ Assign to Tileset ({tilesW * 8}×{tilesH * 8}px)
                  </button>
                </div>
              </div>
            </div>

            {/* Assigned Tiles Tray */}
            <div className="insp-section">
              <div className="row-between">
                <h4>Assigned Pieces in New Tileset ({assignments.length})</h4>
                {assignments.length > 0 && (
                  <button className="btn-mini danger" onClick={() => setAssignments([])}>
                    Clear All
                  </button>
                )}
              </div>
              {assignments.length === 0 ? (
                <div className="muted">
                  No pieces assigned yet — crop a tile/prop above and click <strong>Assign to Tileset</strong> (or
                  skip straight to Step 3 to create a custom-palette copy of {baseTheme}).
                </div>
              ) : (
                <div className="ts-assigned-tray">
                  {assignments.map((a) => (
                    <div key={a.target} className="ts-assigned-card">
                      <img src={a.thumbUrl} alt={a.label} className="ts-assigned-thumb" />
                      <div className="ts-assigned-meta">
                        <strong>{a.label}</strong>
                        <span className="muted">
                          {a.tilesW}×{a.tilesH}t · P{a.pal}
                        </span>
                      </div>
                      <button
                        className="btn-mini danger"
                        onClick={() => setAssignments((prev) => prev.filter((x) => x.target !== a.target))}
                        title="Remove"
                      >
                        ✕
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* STEP 3: Review & Create Tileset */}
        {step === 3 && (
          <div className="wizard-body">
            <div className="insp-section">
              <h4>Ready to Create Custom NES Tileset</h4>
              <div className="adv-meta-grid">
                <div>
                  <span className="muted">Name:</span> <strong>{tsName}</strong> (ID: <code>{tsId}</code>)
                </div>
                <div>
                  <span className="muted">CHR0 Bank:</span>{' '}
                  <strong>{freeBanks.length > 0 ? `Bank #${freeBanks[0]}` : 'No free banks'}</strong> (cloned from{' '}
                  <code>{baseTheme}</code>)
                </div>
                <div>
                  <span className="muted">Sky Color:</span>{' '}
                  <span className="nes-swatch" style={{ background: nesHexToRgb(skyHex), verticalAlign: 'middle' }} />{' '}
                  <code>{skyHex}</code>
                </div>
                <div>
                  <span className="muted">Assigned Tiles / Props:</span> <strong>{assignments.length}</strong>
                </div>
              </div>

              <div className="ts-pal-summary-row" style={{ marginTop: 10 }}>
                {palettes.map((row, pi) => (
                  <div key={pi} className="wizard-pal-pill">
                    <strong>P{pi}</strong>
                    {row.map((hex, ci) => (
                      <span
                        key={ci}
                        className="nes-swatch"
                        style={{ background: nesHexToRgb(hex), width: 14, height: 14 }}
                        title={hex}
                      />
                    ))}
                  </div>
                ))}
              </div>

              {assignments.length > 0 && (
                <div className="ts-assigned-tray" style={{ marginTop: 10 }}>
                  {assignments.map((a) => (
                    <div key={a.target} className="ts-assigned-card">
                      <img src={a.thumbUrl} alt={a.label} className="ts-assigned-thumb" />
                      <div className="ts-assigned-meta">
                        <strong>{a.label}</strong>
                        <span className="muted">
                          {a.tilesW}×{a.tilesH}t · P{a.pal}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {saveError && (
                <div className="check-item err" style={{ marginTop: 8 }}>
                  ✕ {saveError}
                </div>
              )}

              <button
                className="btn btn-success"
                style={{ width: '100%', marginTop: 12, padding: '9px 14px', fontSize: 13, fontWeight: 700 }}
                disabled={isSaving || freeBanks.length === 0}
                onClick={handleCreateTileset}
              >
                {isSaving ? '⏳ Building 4KB CHR Bank & Exporting Assets...' : '✅ Create Tileset & Activate in Editor'}
              </button>
            </div>
          </div>
        )}

        <div className="modal-actions" style={{ justifyContent: 'space-between', marginTop: 4 }}>
          <button className="btn" onClick={onClose}>
            Cancel
          </button>
          <div className="btn-row">
            {step > 1 && (
              <button className="btn" onClick={() => setStep((s) => (s - 1) as 1 | 2 | 3)}>
                ← Back
              </button>
            )}
            {step === 1 && (
              <button
                className="btn btn-primary"
                onClick={() => setStep(img ? 2 : 3)}
              >
                {img ? 'Next: Slice Tiles →' : 'Skip Slicing → Review'}
              </button>
            )}
            {step === 2 && (
              <button className="btn btn-primary" onClick={() => setStep(3)}>
                Next: Review &amp; Create →
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
