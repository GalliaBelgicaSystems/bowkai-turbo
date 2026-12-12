import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ChrBankData, RepoAssetItem, saveChrTile } from '../io/api';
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

interface PngImportWizardProps {
  bankData: ChrBankData;
  repoAssets: RepoAssetItem[];
  initialPal: number;
  selectedSlot: number;
  initialTilesW: number;
  initialTilesH: number;
  onClose: () => void;
  onApplyToEditor: (pixels: number[][], size: 8 | 16, pal: number, suggestedName: string) => void;
  onSavedToChr: (slots: number[], tilesW: number, tilesH: number, pal: number, msg: string) => void;
}

const BAYER_2X2 = [
  [-0.25, 0.25],
  [0.5, -0.5],
];

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace('#', '');
  return [
    parseInt(clean.slice(0, 2), 16) || 0,
    parseInt(clean.slice(2, 4), 16) || 0,
    parseInt(clean.slice(4, 6), 16) || 0,
  ];
}

function quantizeCroppedRegion(
  src: HTMLImageElement | HTMLCanvasElement,
  crop: CropRect,
  tilesW: number,
  tilesH: number,
  paletteHex: string[],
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
    const dx = Math.floor((outW - dw) / 2);
    const dy = Math.floor((outH - dh) / 2);
    ctx.drawImage(src, sx, sy, sw, sh, dx, dy, dw, dh);
  } else {
    const scale = Math.max(outW / sw, outH / sh);
    const cw = outW / scale;
    const ch = outH / scale;
    const cx = sx + (sw - cw) / 2;
    const cy = sy + (sh - ch) / 2;
    ctx.drawImage(src, cx, cy, cw, ch, 0, 0, outW, outH);
  }

  // Sample exact top-left pixel of the cropped source region for corner BG keying
  let bgR = 0;
  let bgG = 0;
  let bgB = 0;
  let bgA = 0;
  if (keyCornerBg) {
    const pxCanv = document.createElement('canvas');
    pxCanv.width = 1;
    pxCanv.height = 1;
    const pctx = pxCanv.getContext('2d');
    if (pctx) {
      pctx.drawImage(src, sx, sy, 1, 1, 0, 0, 1, 1);
      const d = pctx.getImageData(0, 0, 1, 1).data;
      bgR = d[0];
      bgG = d[1];
      bgB = d[2];
      bgA = d[3];
    }
  }

  const data = ctx.getImageData(0, 0, outW, outH).data;
  const palRgb = paletteHex.map(hexToRgb);
  const out: number[][] = Array.from({ length: outH }, () => Array(outW).fill(0));

  for (let y = 0; y < outH; y++) {
    for (let x = 0; x < outW; x++) {
      const idx = (y * outW + x) * 4;
      let r = data[idx];
      let g = data[idx + 1];
      let b = data[idx + 2];
      const a = data[idx + 3];
      if (a < 128) {
        out[y][x] = 0;
        continue;
      }
      if (keyWhiteBg && r >= 255 - bgTol && g >= 255 - bgTol && b >= 255 - bgTol) {
        out[y][x] = 0;
        continue;
      }
      if (keyCornerBg && bgA >= 128) {
        const distBg = Math.max(Math.abs(r - bgR), Math.abs(g - bgG), Math.abs(b - bgB));
        if (distBg <= bgTol) {
          out[y][x] = 0;
          continue;
        }
      }

      if (dither) {
        const bias = BAYER_2X2[y & 1][x & 1] * 28;
        r = Math.max(0, Math.min(255, r + bias));
        g = Math.max(0, Math.min(255, g + bias));
        b = Math.max(0, Math.min(255, b + bias));
      }

      if (quantMode === 'luma') {
        const luma = 0.299 * r + 0.587 * g + 0.114 * b;
        if (luma < darkCut) out[y][x] = 1;
        else if (luma < brightCut) out[y][x] = 2;
        else out[y][x] = 3;
      } else {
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

function autoTrimCrop(img: HTMLImageElement, keyCorner: boolean, keyWhite: boolean, tol: number): CropRect {
  const w = img.naturalWidth;
  const h = img.naturalHeight;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');
  if (!ctx) return { x: 0, y: 0, w, h };
  ctx.drawImage(img, 0, 0);
  const d = ctx.getImageData(0, 0, w, h).data;
  const bgR = d[0];
  const bgG = d[1];
  const bgB = d[2];
  const bgA = d[3];

  let minX = w;
  let minY = h;
  let maxX = -1;
  let maxY = -1;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4;
      const r = d[i];
      const g = d[i + 1];
      const b = d[i + 2];
      const a = d[i + 3];
      if (a < 128) continue;
      if (keyWhite && r >= 255 - tol && g >= 255 - tol && b >= 255 - tol) continue;
      if (keyCorner && bgA >= 128 && Math.max(Math.abs(r - bgR), Math.abs(g - bgG), Math.abs(b - bgB)) <= tol) {
        continue;
      }
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
  }
  if (maxX < minX || maxY < minY) return { x: 0, y: 0, w, h };
  return { x: minX, y: minY, w: maxX - minX + 1, h: maxY - minY + 1 };
}

export const PngImportWizard: React.FC<PngImportWizardProps> = ({
  bankData,
  repoAssets,
  initialPal,
  selectedSlot,
  initialTilesW,
  initialTilesH,
  onClose,
  onApplyToEditor,
  onSavedToChr,
}) => {
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [img, setImg] = useState<HTMLImageElement | null>(null);
  const [sourceName, setSourceName] = useState<string>('');
  const [selectedAsset, setSelectedAsset] = useState<string>('');

  // Step 1: Crop & Auto-Grid state
  const [crop, setCrop] = useState<CropRect>({ x: 0, y: 0, w: 16, h: 16 });
  const [cropZoom, setCropZoom] = useState<'fit' | 1 | 2 | 4>('fit');
  const [dragMode, setDragMode] = useState<'none' | 'draw' | 'move'>('none');
  const dragStartRef = useRef<{ x: number; y: number; origCrop: CropRect; moved?: boolean } | null>(null);
  const [sheetDetect, setSheetDetect] = useState<SheetDetectResult | null>(null);
  const [showAutoBoxes, setShowAutoBoxes] = useState<boolean>(true);
  const [stripGridLines, setStripGridLines] = useState<boolean>(true);

  // Step 2: Tile dimensions & NES quantization
  const [tilesW, setTilesW] = useState<number>(initialTilesW);
  const [tilesH, setTilesH] = useState<number>(initialTilesH);
  const [fitMode, setFitMode] = useState<FitMode>('contain');
  const [palIdx, setPalIdx] = useState<number>(initialPal);
  const [quantMode, setQuantMode] = useState<QuantMode>('rgb');
  const [darkCut, setDarkCut] = useState<number>(85);
  const [brightCut, setBrightCut] = useState<number>(178);
  const [dither, setDither] = useState<boolean>(false);
  const [keyCornerBg, setKeyCornerBg] = useState<boolean>(false);
  const [keyWhiteBg, setKeyWhiteBg] = useState<boolean>(false);
  const [bgTol, setBgTol] = useState<number>(24);
  const [showTileGrid, setShowTileGrid] = useState<boolean>(true);
  const [showSkyBg, setShowSkyBg] = useState<boolean>(true);

  // Step 3: Save options
  const [saveMode, setSaveMode] = useState<'create' | 'overwrite'>('create');
  const [tileName, setTileName] = useState<string>('');
  const [slotInput, setSlotInput] = useState<string>('auto');
  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cropCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const origPreviewRef = useRef<HTMLCanvasElement | null>(null);
  const quantPreviewRef = useRef<HTMLCanvasElement | null>(null);
  const finalPreviewRef = useRef<HTMLCanvasElement | null>(null);

  const assetGroups = useMemo(() => {
    const map = new Map<string, RepoAssetItem[]>();
    for (const a of repoAssets) {
      if (!map.has(a.group)) map.set(a.group, []);
      map.get(a.group)!.push(a);
    }
    return Array.from(map.entries());
  }, [repoAssets]);

  const activePaletteHex = bankData.palettes[palIdx] ?? ['#0a0a0e', '#555555', '#aaaaaa', '#ffffff'];
  const activePaletteNes = bankData.palettesNes[palIdx] ?? ['0x0F', '0x00', '0x10', '0x30'];

  const loadImageElement = (loaded: HTMLImageElement, filename: string) => {
    setImg(loaded);
    setSourceName(filename);
    const clean = filename.replace(/\.[^.]+$/, '').replace(/[^a-zA-Z0-9_]/g, '_');
    setTileName(clean || 'imported_tile');
    const det = detectSheetRegions(loaded);
    setSheetDetect(det);
    const initCrop =
      det.regions.length === 1
        ? det.regions[0]
        : { x: 0, y: 0, w: loaded.naturalWidth, h: loaded.naturalHeight };
    setCrop(initCrop);
    setCropZoom('fit');
    if (det.regions.length <= 1) {
      const ig = detectInternalGridLines(loaded, initCrop);
      if (ig.inferredW) setTilesW(ig.inferredW);
      if (ig.inferredH) setTilesH(ig.inferredH);
    }
  };

  const handleDiskFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const url = URL.createObjectURL(file);
    const im = new Image();
    im.onload = () => {
      URL.revokeObjectURL(url);
      loadImageElement(im, file.name);
    };
    im.src = url;
    e.target.value = '';
  };

  const handleRepoAsset = (relPath: string) => {
    setSelectedAsset(relPath);
    if (!relPath) return;
    const im = new Image();
    im.onload = () => {
      const base = relPath.split('/').pop() || relPath;
      loadImageElement(im, base);
    };
    im.src = `/api/assets/file?path=${encodeURIComponent(relPath)}`;
  };

  // Compute display scale for Step 1 crop canvas
  const cropDisplay = useMemo(() => {
    if (!img) return { scale: 1, dw: 480, dh: 320 };
    const iw = img.naturalWidth;
    const ih = img.naturalHeight;
    let scale = 1;
    if (cropZoom === 'fit') {
      scale = Math.min(540 / iw, 340 / ih);
      if (scale >= 1) scale = Math.max(1, Math.floor(scale));
    } else {
      scale = cropZoom;
    }
    return { scale, dw: Math.max(1, Math.round(iw * scale)), dh: Math.max(1, Math.round(ih * scale)) };
  }, [img, cropZoom]);

  // Auto-detect internal grid lines inside the current crop box
  const internalGrid: InternalGridResult | null = useMemo(() => {
    if (!img || crop.w < 14 || crop.h < 14) return null;
    return detectInternalGridLines(img, crop);
  }, [img, crop]);

  const hasDetectedGrid = Boolean(
    internalGrid && (internalGrid.vLines.length > 0 || internalGrid.hLines.length > 0) &&
    (internalGrid.cellsX.length > 0 || internalGrid.cellsY.length > 0)
  );

  // Compute quantized grid live whenever inputs change (auto-stripping detected grid lines when enabled!)
  const quantized = useMemo(() => {
    if (!img) return null;
    if (stripGridLines && hasDetectedGrid && internalGrid) {
      const cleanCanvas = buildGridStrippedCanvas(img, crop, internalGrid);
      return quantizeCroppedRegion(
        cleanCanvas,
        { x: 0, y: 0, w: cleanCanvas.width, h: cleanCanvas.height },
        tilesW,
        tilesH,
        activePaletteHex,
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
    return quantizeCroppedRegion(
      img,
      crop,
      tilesW,
      tilesH,
      activePaletteHex,
      fitMode,
      quantMode,
      darkCut,
      brightCut,
      dither,
      keyCornerBg,
      keyWhiteBg,
      bgTol
    );
  }, [img, crop, stripGridLines, hasDetectedGrid, internalGrid, tilesW, tilesH, activePaletteHex, fitMode, quantMode, darkCut, brightCut, dither, keyCornerBg, keyWhiteBg, bgTol]);

  const tileStats = useMemo(() => {
    if (!quantized) return { total: 0, nonEmpty: 0, unique: 0 };
    const total = tilesW * tilesH;
    const uniq = new Set<string>();
    let nonEmpty = 0;
    for (let ty = 0; ty < tilesH; ty++) {
      for (let tx = 0; tx < tilesW; tx++) {
        let s = '';
        let any = false;
        for (let y = 0; y < 8; y++) {
          for (let x = 0; x < 8; x++) {
            const v = quantized[ty * 8 + y][tx * 8 + x];
            if (v !== 0) any = true;
            s += v;
          }
        }
        if (any) {
          nonEmpty++;
          uniq.add(s);
        }
      }
    }
    return { total, nonEmpty, unique: uniq.size };
  }, [quantized, tilesW, tilesH]);

  // Draw Step 1 Interactive Crop Canvas
  useEffect(() => {
    if (step !== 1 || !img) return;
    const canvas = cropCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const { dw, dh, scale } = cropDisplay;
    canvas.width = dw;
    canvas.height = dh;

    // Checkerboard background
    ctx.fillStyle = '#141923';
    ctx.fillRect(0, 0, dw, dh);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(img, 0, 0, dw, dh);

    // Dim outside crop
    const cx = crop.x * scale;
    const cy = crop.y * scale;
    const cw = crop.w * scale;
    const ch = crop.h * scale;
    ctx.fillStyle = 'rgba(0, 0, 0, 0.58)';
    ctx.fillRect(0, 0, dw, cy);
    ctx.fillRect(0, cy + ch, dw, dh - (cy + ch));
    ctx.fillRect(0, cy, cx, ch);
    ctx.fillRect(cx + cw, cy, dw - (cx + cw), ch);

    // Draw auto-detected clickable sprite/tile boxes across the sheet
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

    // Draw auto-detected internal grid lines inside crop box (neon lime) or fallback uniform tile divisions (gold)
    if (hasDetectedGrid && internalGrid) {
      ctx.save();
      ctx.strokeStyle = '#3fb950';
      ctx.lineWidth = 1.5;
      for (const vl of internalGrid.vLines) {
        const gx = (crop.x + vl.center) * scale;
        ctx.beginPath();
        ctx.moveTo(gx, cy);
        ctx.lineTo(gx, cy + ch);
        ctx.stroke();
      }
      for (const hl of internalGrid.hLines) {
        const gy = (crop.y + hl.center) * scale;
        ctx.beginPath();
        ctx.moveTo(cx, gy);
        ctx.lineTo(cx + cw, gy);
        ctx.stroke();
      }
      ctx.restore();
    } else {
      ctx.strokeStyle = 'rgba(255, 215, 0, 0.45)';
      ctx.lineWidth = 1;
      for (let i = 1; i < tilesW; i++) {
        const gx = cx + (cw * i) / tilesW;
        ctx.beginPath();
        ctx.moveTo(gx, cy);
        ctx.lineTo(gx, cy + ch);
        ctx.stroke();
      }
      for (let j = 1; j < tilesH; j++) {
        const gy = cy + (ch * j) / tilesH;
        ctx.beginPath();
        ctx.moveTo(cx, gy);
        ctx.lineTo(cx + cw, gy);
        ctx.stroke();
      }
    }

    // Bright crop outline
    ctx.strokeStyle = '#58a6ff';
    ctx.lineWidth = 2;
    ctx.strokeRect(cx + 1, cy + 1, Math.max(2, cw - 2), Math.max(2, ch - 2));
  }, [step, img, crop, cropDisplay, tilesW, tilesH, showAutoBoxes, sheetDetect, hasDetectedGrid, internalGrid]);

  // Draw Step 2 & Step 3 previews
  useEffect(() => {
    if (!img || !quantized) return;

    // Original cropped source preview (Step 2)
    if (step === 2 && origPreviewRef.current) {
      const oc = origPreviewRef.current;
      const octx = oc.getContext('2d');
      if (octx) {
        const maxDim = 200;
        const sc = Math.min(maxDim / Math.max(1, crop.w), maxDim / Math.max(1, crop.h));
        const pw = Math.max(32, Math.round(crop.w * sc));
        const ph = Math.max(32, Math.round(crop.h * sc));
        oc.width = pw;
        oc.height = ph;
        octx.fillStyle = '#141923';
        octx.fillRect(0, 0, pw, ph);
        octx.imageSmoothingEnabled = false;
        octx.drawImage(img, crop.x, crop.y, crop.w, crop.h, 0, 0, pw, ph);
      }
    }

    // Quantized NES preview (Step 2 or Step 3)
    const targetCanvas = step === 2 ? quantPreviewRef.current : step === 3 ? finalPreviewRef.current : null;
    if (targetCanvas) {
      const ctx = targetCanvas.getContext('2d');
      if (ctx) {
        const outW = tilesW * 8;
        const outH = tilesH * 8;
        const maxDim = 224;
        const pxScale = Math.max(2, Math.floor(Math.min(maxDim / outW, maxDim / outH)));
        targetCanvas.width = outW * pxScale;
        targetCanvas.height = outH * pxScale;

        for (let y = 0; y < outH; y++) {
          for (let x = 0; x < outW; x++) {
            const c = quantized[y][x];
            if (c === 0) {
              if (showSkyBg) {
                ctx.fillStyle = activePaletteHex[0];
              } else {
                ctx.fillStyle = (x + y) % 2 === 0 ? '#1c222e' : '#12161f';
              }
            } else {
              ctx.fillStyle = activePaletteHex[c];
            }
            ctx.fillRect(x * pxScale, y * pxScale, pxScale, pxScale);
          }
        }

        if (showTileGrid) {
          ctx.strokeStyle = 'rgba(255, 215, 0, 0.55)';
          ctx.lineWidth = 1;
          for (let tx = 1; tx < tilesW; tx++) {
            ctx.beginPath();
            ctx.moveTo(tx * 8 * pxScale + 0.5, 0);
            ctx.lineTo(tx * 8 * pxScale + 0.5, outH * pxScale);
            ctx.stroke();
          }
          for (let ty = 1; ty < tilesH; ty++) {
            ctx.beginPath();
            ctx.moveTo(0, ty * 8 * pxScale + 0.5);
            ctx.lineTo(outW * pxScale, ty * 8 * pxScale + 0.5);
            ctx.stroke();
          }
        }
      }
    }
  }, [step, img, crop, quantized, tilesW, tilesH, activePaletteHex, showTileGrid, showSkyBg]);

  // Interactive crop drag handlers
  const eventToImagePx = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!img || !cropCanvasRef.current) return { x: 0, y: 0 };
    const rect = cropCanvasRef.current.getBoundingClientRect();
    const x = Math.round(((e.clientX - rect.left) / rect.width) * img.naturalWidth);
    const y = Math.round(((e.clientY - rect.top) / rect.height) * img.naturalHeight);
    return {
      x: Math.max(0, Math.min(img.naturalWidth, x)),
      y: Math.max(0, Math.min(img.naturalHeight, y)),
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
      const dx = pt.x - st.x;
      const dy = pt.y - st.y;
      const nx = Math.max(0, Math.min(img.naturalWidth - st.origCrop.w, st.origCrop.x + dx));
      const ny = Math.max(0, Math.min(img.naturalHeight - st.origCrop.h, st.origCrop.y + dy));
      setCrop({ ...st.origCrop, x: nx, y: ny });
    } else {
      const x0 = Math.min(st.x, pt.x);
      const y0 = Math.min(st.y, pt.y);
      const w = Math.max(1, Math.abs(pt.x - st.x));
      const h = Math.max(1, Math.abs(pt.y - st.y));
      setCrop({ x: x0, y: y0, w, h });
    }
  };

  const handleCropMouseUp = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (img && dragMode !== 'none' && dragStartRef.current && !dragStartRef.current.moved) {
      // Single click: snap to auto-detected sprite/grid box under cursor!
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
      // Finished dragging a new crop box: auto-infer tile count if crisp grid lines are detected inside it
      const ig = detectInternalGridLines(img, crop);
      if (ig.inferredW && ig.vLines.length >= 2) setTilesW(ig.inferredW);
      if (ig.inferredH && ig.hLines.length >= 2) setTilesH(ig.inferredH);
    }
    setDragMode('none');
  };

  const snapCrop = (stepPx: number) => {
    if (!img) return;
    const x = Math.floor(crop.x / stepPx) * stepPx;
    const y = Math.floor(crop.y / stepPx) * stepPx;
    const w = Math.max(stepPx, Math.min(img.naturalWidth - x, Math.round(crop.w / stepPx) * stepPx));
    const h = Math.max(stepPx, Math.min(img.naturalHeight - y, Math.round(crop.h / stepPx) * stepPx));
    setCrop({ x, y, w, h });
  };

  const canLoadIntoPixelEditor = (tilesW === 1 && tilesH === 1) || (tilesW === 2 && tilesH === 2);
  const totalSlots = tilesW * tilesH;

  const handleSaveDirectly = async () => {
    if (!quantized) return;
    setIsSaving(true);
    setSaveError(null);
    try {
      let slotsPayload: number[] | 'auto';
      if (saveMode === 'create') {
        const trimmed = slotInput.trim().toLowerCase();
        if (!trimmed || trimmed === 'auto') {
          slotsPayload = 'auto';
        } else {
          const base = parseInt(trimmed, 16);
          if (!Number.isInteger(base) || base < 0 || base > 255) {
            setSaveError('Invalid hex slot (e.g. 90 or "auto")');
            setIsSaving(false);
            return;
          }
          slotsPayload = Array.from({ length: totalSlots }, (_, k) => (base + k) & 255);
        }
      } else {
        slotsPayload = Array.from({ length: totalSlots }, (_, k) => (selectedSlot + k) & 255);
      }

      const res = await saveChrTile({
        theme: bankData.theme,
        mode: saveMode,
        tilesW,
        tilesH,
        slots: slotsPayload,
        pixels: quantized,
        pal: palIdx,
        name: tileName.trim() || 'imported_tile',
      });

      if (res.success && res.slots) {
        const s0 = res.slots[0].toString(16).toUpperCase().padStart(2, '0');
        const sN = res.slots[res.slots.length - 1].toString(16).toUpperCase().padStart(2, '0');
        const span = res.slots.length === 1 ? `$${s0}` : `$${s0}..$${sN} (${res.slots.length} tiles)`;
        onSavedToChr(
          res.slots,
          tilesW,
          tilesH,
          palIdx,
          `Imported ${tilesW}×${tilesH} (${tilesW * 8}×${tilesH * 8}px) into ${bankData.theme} ${span}`
        );
      } else {
        setSaveError(res.error || 'Failed to save to CHR');
      }
    } catch (err: any) {
      setSaveError(err.message);
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card wizard-modal" onClick={(e) => e.stopPropagation()}>
        {/* Header & Stepper */}
        <div className="row-between">
          <div>
            <h3>✨ NES PNG Import &amp; Crop Wizard</h3>
            <div className="muted">
              Target Bank: <strong>{bankData.themeName}</strong> (Bank #{bankData.bank} · {bankData.emptySlots.length}{' '}
              free slots)
            </div>
          </div>
          <button className="btn-mini" onClick={onClose} title="Close">
            ✕
          </button>
        </div>

        <div className="wizard-stepper">
          <button className={`wizard-step ${step === 1 ? 'active' : ''}`} onClick={() => setStep(1)}>
            1. Source &amp; Crop
          </button>
          <button
            className={`wizard-step ${step === 2 ? 'active' : ''}`}
            disabled={!img}
            onClick={() => img && setStep(2)}
          >
            2. Size &amp; Quantize
          </button>
          <button
            className={`wizard-step ${step === 3 ? 'active' : ''}`}
            disabled={!img}
            onClick={() => img && setStep(3)}
          >
            3. Apply / Save
          </button>
        </div>

        {/* STEP 1: Source Selection & Interactive Crop */}
        {step === 1 && (
          <div className="wizard-body">
            <div className="wizard-source-row">
              <input
                ref={fileInputRef}
                type="file"
                accept="image/png,image/webp,image/gif,image/jpeg"
                style={{ display: 'none' }}
                onChange={handleDiskFile}
              />
              <button className="btn btn-primary" onClick={() => fileInputRef.current?.click()}>
                📂 Choose PNG from Disk...
              </button>
              <select
                className="select-input"
                style={{ flex: 1 }}
                value={selectedAsset}
                onChange={(e) => handleRepoAsset(e.target.value)}
              >
                <option value="">📚 Or pick from repo assets ({repoAssets.length} PNGs)...</option>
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
            </div>

            {!img ? (
              <div className="wizard-empty">
                Pick a PNG from disk or from the repo assets dropdown above to crop and quantize it into NES tiles.
              </div>
            ) : (
              <>
                <div className="wizard-crop-toolbar">
                  <div className="btn-row">
                    <span className="muted">
                      <strong>{sourceName}</strong> ({img.naturalWidth}×{img.naturalHeight}px)
                    </span>
                    <button
                      className="btn-mini"
                      onClick={() => setCrop({ x: 0, y: 0, w: img.naturalWidth, h: img.naturalHeight })}
                    >
                      Full Image
                    </button>
                    <button
                      className="btn-mini"
                      onClick={() => setCrop(autoTrimCrop(img, keyCornerBg, keyWhiteBg, bgTol))}
                      title="Tight-crop around non-transparent pixels"
                    >
                      ✨ Auto-Trim
                    </button>
                    <button className="btn-mini" onClick={() => snapCrop(8)}>
                      Snap 8px
                    </button>
                    <button className="btn-mini" onClick={() => snapCrop(16)}>
                      Snap 16px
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
                        title="Automatically remove detected grid line pixels before quantizing to NES tiles"
                      >
                        ✂️ Strip Grid ({internalGrid?.cellsX.length || 1}×{internalGrid?.cellsY.length || 1})
                      </button>
                    )}
                  </div>
                  <div className="btn-row">
                    <span className="muted">Zoom:</span>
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
                {(sheetDetect || hasDetectedGrid) && (
                  <div className="row-between" style={{ fontSize: 11 }}>
                    <span className="check-ok">
                      {hasDetectedGrid && internalGrid
                        ? `✓ Auto-detected ${internalGrid.vLines.length}V × ${internalGrid.hLines.length}H grid lines → ${internalGrid.cellsX.length || 1}×${internalGrid.cellsY.length || 1} tiles${stripGridLines ? ' (stripping lines cleanly)' : ''}`
                        : sheetDetect?.summary}
                    </span>
                    {hasDetectedGrid && internalGrid?.inferredW && internalGrid?.inferredH && (
                      <button
                        className="btn-mini"
                        onClick={() => {
                          setTilesW(internalGrid.inferredW!);
                          setTilesH(internalGrid.inferredH!);
                        }}
                      >
                        Use {internalGrid.inferredW}×{internalGrid.inferredH} tiles
                      </button>
                    )}
                  </div>
                )}

                <div className="wizard-crop-inputs">
                  <label>
                    X
                    <input
                      type="number"
                      className="num-input"
                      min={0}
                      max={img.naturalWidth - 1}
                      value={crop.x}
                      onChange={(e) =>
                        setCrop((c) => ({
                          ...c,
                          x: Math.max(0, Math.min(img.naturalWidth - 1, Number(e.target.value))),
                        }))
                      }
                    />
                  </label>
                  <label>
                    Y
                    <input
                      type="number"
                      className="num-input"
                      min={0}
                      max={img.naturalHeight - 1}
                      value={crop.y}
                      onChange={(e) =>
                        setCrop((c) => ({
                          ...c,
                          y: Math.max(0, Math.min(img.naturalHeight - 1, Number(e.target.value))),
                        }))
                      }
                    />
                  </label>
                  <label>
                    W
                    <input
                      type="number"
                      className="num-input"
                      min={1}
                      max={img.naturalWidth - crop.x}
                      value={crop.w}
                      onChange={(e) =>
                        setCrop((c) => ({
                          ...c,
                          w: Math.max(1, Math.min(img.naturalWidth - c.x, Number(e.target.value))),
                        }))
                      }
                    />
                  </label>
                  <label>
                    H
                    <input
                      type="number"
                      className="num-input"
                      min={1}
                      max={img.naturalHeight - crop.y}
                      value={crop.h}
                      onChange={(e) =>
                        setCrop((c) => ({
                          ...c,
                          h: Math.max(1, Math.min(img.naturalHeight - c.y, Number(e.target.value))),
                        }))
                      }
                    />
                  </label>
                  <span className="muted" style={{ alignSelf: 'end', paddingBottom: 4 }}>
                    Drag to select crop · Drag inside to move · Shift+drag to redraw
                  </span>
                </div>
              </>
            )}
          </div>
        )}

        {/* STEP 2: Target Tile Grid Size & Live NES Quantization */}
        {step === 2 && img && (
          <div className="wizard-body wizard-step2-grid">
            <div className="wizard-controls-col">
              <div className="insp-section">
                <h4>Target NES Tile Dimensions</h4>
                <div className="wizard-dim-row">
                  <label className="field" style={{ flex: 1 }}>
                    <span>Tiles Wide (1..8)</span>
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
                    <span>Tiles High (1..8)</span>
                    <input
                      type="number"
                      className="num-input"
                      min={1}
                      max={8}
                      value={tilesH}
                      onChange={(e) => setTilesH(Math.max(1, Math.min(8, Number(e.target.value) || 1)))}
                    />
                  </label>
                </div>
                <div className="btn-row" style={{ marginTop: 4 }}>
                  {(
                    [
                      [1, 1, '1×1 (8×8)'],
                      [2, 2, '2×2 (16×16)'],
                      [2, 4, '2×4'],
                      [4, 4, '4×4 (32×32)'],
                      [6, 3, '6×3'],
                    ] as Array<[number, number, string]>
                  ).map(([w, h, lbl]) => (
                    <button
                      key={lbl}
                      className={`btn-mini ${tilesW === w && tilesH === h ? 'active' : ''}`}
                      onClick={() => {
                        setTilesW(w);
                        setTilesH(h);
                      }}
                    >
                      {lbl}
                    </button>
                  ))}
                </div>

                <label className="field" style={{ marginTop: 8 }}>
                  <span>Resize Fit (Nearest-Neighbor → {tilesW * 8}×{tilesH * 8}px)</span>
                  <select
                    className="select-input"
                    value={fitMode}
                    onChange={(e) => setFitMode(e.target.value as FitMode)}
                  >
                    <option value="contain">Contain (keep aspect ratio)</option>
                    <option value="cover">Cover (fill &amp; crop edges)</option>
                    <option value="stretch">Stretch to exact grid</option>
                  </select>
                </label>
              </div>

              <div className="insp-section">
                <h4>NES 4-Color Palette &amp; Quantization</h4>
                <div className="btn-row" style={{ marginBottom: 6 }}>
                  {[0, 1, 2, 3].map((p) => (
                    <button
                      key={p}
                      className={`btn btn-sm ${palIdx === p ? 'active' : ''}`}
                      onClick={() => setPalIdx(p)}
                    >
                      P{p}
                    </button>
                  ))}
                </div>
                <div className="btn-row" style={{ marginBottom: 8 }}>
                  {[0, 1, 2, 3].map((c) => (
                    <span key={c} className="wizard-pal-pill">
                      <span className="nes-swatch" style={{ background: activePaletteHex[c] }} />
                      <span>
                        {c === 0 ? 'BG' : c} {activePaletteNes[c]}
                      </span>
                    </span>
                  ))}
                </div>

                <label className="field">
                  <span>Quantize Method</span>
                  <select
                    className="select-input"
                    value={quantMode}
                    onChange={(e) => setQuantMode(e.target.value as QuantMode)}
                  >
                    <option value="rgb">Perceptual RGB (match P{palIdx} colors)</option>
                    <option value="luma">Luminance Ramp (custom cutoffs)</option>
                  </select>
                </label>

                {quantMode === 'luma' && (
                  <div style={{ marginTop: 6 }}>
                    <label className="field">
                      <span>Dark → Mid cutoff: {darkCut}</span>
                      <input
                        type="range"
                        min={16}
                        max={160}
                        value={darkCut}
                        onChange={(e) => setDarkCut(Number(e.target.value))}
                      />
                    </label>
                    <label className="field">
                      <span>Mid → Highlight cutoff: {brightCut}</span>
                      <input
                        type="range"
                        min={100}
                        max={240}
                        value={brightCut}
                        onChange={(e) => setBrightCut(Number(e.target.value))}
                      />
                    </label>
                  </div>
                )}

                <label className="tile-ed-checkbox">
                  <input type="checkbox" checked={dither} onChange={(e) => setDither(e.target.checked)} />
                  <span>2×2 Ordered Bayer Dither</span>
                </label>
                <label className="tile-ed-checkbox">
                  <input type="checkbox" checked={keyCornerBg} onChange={(e) => setKeyCornerBg(e.target.checked)} />
                  <span>Key out top-left pixel color → transparent (0)</span>
                </label>
                <label className="tile-ed-checkbox">
                  <input type="checkbox" checked={keyWhiteBg} onChange={(e) => setKeyWhiteBg(e.target.checked)} />
                  <span>Key out white background → transparent (0)</span>
                </label>
                {(keyCornerBg || keyWhiteBg) && (
                  <label className="field" style={{ marginTop: 6 }}>
                    <span>BG Key Tolerance: {bgTol}</span>
                    <input
                      type="range"
                      min={0}
                      max={80}
                      value={bgTol}
                      onChange={(e) => setBgTol(Number(e.target.value))}
                    />
                  </label>
                )}
              </div>
            </div>

            <div className="wizard-preview-col">
              <div className="insp-section">
                <div className="row-between">
                  <h4>Cropped Source ({crop.w}×{crop.h}px)</h4>
                </div>
                <div className="wizard-preview-box">
                  <canvas ref={origPreviewRef} className="tile-preview-canvas" />
                </div>
              </div>

              <div className="insp-section">
                <div className="row-between">
                  <h4>
                    NES Output ({tilesW * 8}×{tilesH * 8}px)
                  </h4>
                  <div className="btn-row">
                    <button
                      className={`btn-mini ${showTileGrid ? 'active' : ''}`}
                      onClick={() => setShowTileGrid((v) => !v)}
                    >
                      8×8 Grid
                    </button>
                    <button
                      className={`btn-mini ${showSkyBg ? 'active' : ''}`}
                      onClick={() => setShowSkyBg((v) => !v)}
                    >
                      {showSkyBg ? 'Sky BG' : 'Checker'}
                    </button>
                  </div>
                </div>
                <div className="wizard-preview-box">
                  <canvas ref={quantPreviewRef} className="tile-preview-canvas" />
                </div>
                <div className="muted" style={{ marginTop: 6, textAlign: 'center' }}>
                  <strong>
                    {tilesW}×{tilesH} = {tileStats.total} CHR tile{tileStats.total > 1 ? 's' : ''}
                  </strong>{' '}
                  ({tileStats.nonEmpty} non-empty, {tileStats.unique} unique)
                </div>
              </div>
            </div>
          </div>
        )}

        {/* STEP 3: Destination — Load into Pixel Editor or Save Directly to CHR Bank */}
        {step === 3 && img && quantized && (
          <div className="wizard-body wizard-step2-grid">
            <div className="wizard-preview-col">
              <div className="insp-section">
                <h4>Final NES Tile Preview</h4>
                <div className="wizard-preview-box">
                  <canvas ref={finalPreviewRef} className="tile-preview-canvas" />
                </div>
                <div className="muted" style={{ marginTop: 8, textAlign: 'center' }}>
                  {tilesW}×{tilesH} tiles ({tilesW * 8}×{tilesH * 8} px) · Palette P{palIdx} · Bank #{bankData.bank}
                </div>
              </div>
            </div>

            <div className="wizard-controls-col">
              {canLoadIntoPixelEditor && (
                <div className="insp-section">
                  <h4>Option A — Touch Up Pixels First</h4>
                  <p className="muted" style={{ marginBottom: 8 }}>
                    Loads this quantized {tilesW * 8}×{tilesH * 8} image straight into the NES Pixel Editor canvas so
                    you can hand-edit pixels before saving.
                  </p>
                  <button
                    className="btn btn-primary"
                    style={{ width: '100%' }}
                    onClick={() => {
                      onApplyToEditor(quantized, (tilesW * 8) as 8 | 16, palIdx, tileName.trim() || 'imported_tile');
                    }}
                  >
                    ✏️ Load into Pixel Editor ({tilesW * 8}×{tilesH * 8})
                  </button>
                </div>
              )}

              <div className="insp-section">
                <h4>{canLoadIntoPixelEditor ? 'Option B — Save Directly to CHR Bank' : 'Save Multi-Tile Asset to CHR Bank'}</h4>
                <div className="btn-row" style={{ marginBottom: 8 }}>
                  <button
                    className={`btn btn-sm ${saveMode === 'create' ? 'active' : ''}`}
                    style={{ flex: 1 }}
                    onClick={() => setSaveMode('create')}
                  >
                    + Create New ({totalSlots} slot{totalSlots > 1 ? 's' : ''})
                  </button>
                  <button
                    className={`btn btn-sm ${saveMode === 'overwrite' ? 'active' : ''}`}
                    style={{ flex: 1 }}
                    onClick={() => setSaveMode('overwrite')}
                  >
                    Overwrite from ${selectedSlot.toString(16).toUpperCase().padStart(2, '0')}
                  </button>
                </div>

                <label className="field">
                  <span>Tile / Asset Name</span>
                  <input
                    className="text-input"
                    value={tileName}
                    onChange={(e) => setTileName(e.target.value)}
                    placeholder="e.g. sakura_tree_custom"
                    maxLength={32}
                  />
                </label>

                {saveMode === 'create' && (
                  <label className="field">
                    <span>Start CHR Slot (hex or &quot;auto&quot; — {bankData.emptySlots.length} free)</span>
                    <input
                      className="text-input"
                      value={slotInput}
                      onChange={(e) => setSlotInput(e.target.value)}
                      placeholder="auto"
                      maxLength={8}
                    />
                  </label>
                )}

                {saveError && (
                  <div className="check-item err" style={{ marginBottom: 6 }}>
                    ✕ {saveError}
                  </div>
                )}

                <button
                  className="btn btn-success"
                  style={{ width: '100%', fontWeight: 700, marginTop: 4 }}
                  disabled={isSaving}
                  onClick={handleSaveDirectly}
                >
                  {isSaving
                    ? 'Saving to CHR Bank...'
                    : saveMode === 'create'
                      ? `💾 Save New ${tilesW}×${tilesH} Asset to CHR`
                      : `💾 Overwrite ${totalSlots} Slot${totalSlots > 1 ? 's' : ''} in CHR`}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Footer Navigation */}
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
            {step < 3 && (
              <button
                className="btn btn-primary"
                disabled={!img}
                onClick={() => setStep((s) => (s + 1) as 1 | 2 | 3)}
              >
                Next →
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
