/**
 * Automatic sprite-region & internal grid-line detection for reference PNG sheets.
 * Runs 100% client-side on HTMLImageElement (< 25ms even on 2720x1530 reference sheets).
 */

export interface DetectedRect {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface GridLineBand {
  center: number;
  start: number;
  end: number;
}

export interface InternalGridResult {
  vLines: GridLineBand[];
  hLines: GridLineBand[];
  /** Clean interior cell X intervals [x0, x1] (relative to crop.x) */
  cellsX: Array<[number, number]>;
  /** Clean interior cell Y intervals [y0, y1] (relative to crop.y) */
  cellsY: Array<[number, number]>;
  /** Suggested NES tile count inferred from detected grid lines */
  inferredW: number | null;
  inferredH: number | null;
  lineColorRgb: [number, number, number] | null;
}

export interface SheetDetectResult {
  mode: 'grid-lines' | 'islands' | 'uniform' | 'none';
  regions: DetectedRect[];
  vLines: GridLineBand[];
  hLines: GridLineBand[];
  summary: string;
}

function groupHitsToBands(hits: number[], maxGap = 2): GridLineBand[] {
  if (hits.length === 0) return [];
  const bands: Array<[number, number]> = [];
  for (const p of hits) {
    if (bands.length === 0 || p > bands[bands.length - 1][1] + maxGap) {
      bands.push([p, p]);
    } else {
      bands[bands.length - 1][1] = p;
    }
  }
  return bands.map(([start, end]) => ({ start, end, center: Math.round((start + end) / 2) }));
}

function isPaleBlueGridPixel(r: number, g: number, b: number, a: number): boolean {
  if (a < 40) return false;
  return r >= 115 && r <= 220 && g >= 145 && g <= 230 && b >= 160 && b <= 245 && b >= r - 8 && Math.abs(g - b) <= 32;
}

/**
 * Detect internal vertical & horizontal grid lines inside a cropped sprite/tile region.
 * Supports:
 *   1. Pale blue-grey reference grid lines (like normal-japan-v2.png)
 *   2. Any uniform solid-color grid lines (black, dark grey, white, cyan, magenta, etc.)
 * Returns exact line bands, clean cell interiors (grid lines stripped!), and inferred tilesW x tilesH.
 */
export function detectInternalGridLines(img: HTMLImageElement, crop: DetectedRect): InternalGridResult {
  const sx = Math.max(0, Math.min(img.naturalWidth - 1, Math.round(crop.x)));
  const sy = Math.max(0, Math.min(img.naturalHeight - 1, Math.round(crop.y)));
  const sw = Math.max(1, Math.min(img.naturalWidth - sx, Math.round(crop.w)));
  const sh = Math.max(1, Math.min(img.naturalHeight - sy, Math.round(crop.h)));

  if (sw < 14 || sh < 14) {
    return { vLines: [], hLines: [], cellsX: [], cellsY: [], inferredW: null, inferredH: null, lineColorRgb: null };
  }

  // Cap analysis canvas to max 640px for snappy performance; scale bands back to crop pixels
  const scale = Math.min(1, 640 / Math.max(sw, sh));
  const aw = Math.max(8, Math.round(sw * scale));
  const ah = Math.max(8, Math.round(sh * scale));

  const canv = document.createElement('canvas');
  canv.width = aw;
  canv.height = ah;
  const ctx = canv.getContext('2d');
  if (!ctx) {
    return { vLines: [], hLines: [], cellsX: [], cellsY: [], inferredW: null, inferredH: null, lineColorRgb: null };
  }
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(img, sx, sy, sw, sh, 0, 0, aw, ah);
  const d = ctx.getImageData(0, 0, aw, ah).data;

  // Step 1: Check for pale-blue grid lines OR learn dominant border/separator color
  // Sample the 4 outer edges (2px deep) to see if there's a consistent frame/grid color
  const borderBuckets = new Map<string, { count: number; r: number; g: number; b: number }>();
  let paleBlueHits = 0;
  let opaqueBorder = 0;

  const sampleBorderPx = (x: number, y: number) => {
    const i = (y * aw + x) * 4;
    const r = d[i], g = d[i + 1], b = d[i + 2], a = d[i + 3];
    if (a < 80) return;
    opaqueBorder++;
    if (isPaleBlueGridPixel(r, g, b, a)) paleBlueHits++;
    const key = `${r >> 4},${g >> 4},${b >> 4}`;
    const cur = borderBuckets.get(key);
    if (cur) {
      cur.count++;
      cur.r += r;
      cur.g += g;
      cur.b += b;
    } else {
      borderBuckets.set(key, { count: 1, r, g, b });
    }
  };

  for (let x = 0; x < aw; x++) {
    sampleBorderPx(x, 0);
    sampleBorderPx(x, Math.min(ah - 1, 1));
    sampleBorderPx(x, ah - 1);
    sampleBorderPx(x, Math.max(0, ah - 2));
  }
  for (let y = 0; y < ah; y++) {
    sampleBorderPx(0, y);
    sampleBorderPx(Math.min(aw - 1, 1), y);
    sampleBorderPx(aw - 1, y);
    sampleBorderPx(Math.max(0, aw - 2), y);
  }

  let candidateRgb: [number, number, number] | null = null;
  let usePaleBlue = opaqueBorder > 0 && paleBlueHits >= opaqueBorder * 0.35;

  if (!usePaleBlue && opaqueBorder > 0) {
    let bestBucket: { count: number; r: number; g: number; b: number } | null = null;
    for (const b of borderBuckets.values()) {
      if (!bestBucket || b.count > bestBucket.count) bestBucket = b;
    }
    if (bestBucket && bestBucket.count >= opaqueBorder * 0.35) {
      candidateRgb = [
        Math.round(bestBucket.r / bestBucket.count),
        Math.round(bestBucket.g / bestBucket.count),
        Math.round(bestBucket.b / bestBucket.count),
      ];
    }
  } else if (usePaleBlue) {
    candidateRgb = [170, 195, 205];
  }

  // Also check if the interior contains strong pale-blue grid lines (handles loose hand-drawn crops with transparent margins!)
  if (!usePaleBlue) {
    let pbCols = 0;
    let pbRows = 0;
    for (let x = 0; x < aw; x++) {
      let c = 0;
      for (let y = 0; y < ah; y++) {
        const i = (y * aw + x) * 4;
        if (isPaleBlueGridPixel(d[i], d[i + 1], d[i + 2], d[i + 3])) c++;
      }
      if (c >= ah * 0.45) pbCols++;
    }
    for (let y = 0; y < ah; y++) {
      let c = 0;
      for (let x = 0; x < aw; x++) {
        const i = (y * aw + x) * 4;
        if (isPaleBlueGridPixel(d[i], d[i + 1], d[i + 2], d[i + 3])) c++;
      }
      if (c >= aw * 0.45) pbRows++;
    }
    if (pbCols >= 2 && pbRows >= 2) {
      usePaleBlue = true;
      candidateRgb = [170, 195, 205];
    }
  }

  const matchesLineColor = (r: number, g: number, b: number, a: number): boolean => {
    if (a < 50) return false;
    if (usePaleBlue) return isPaleBlueGridPixel(r, g, b, a);
    if (candidateRgb) {
      return (
        Math.abs(r - candidateRgb[0]) <= 26 &&
        Math.abs(g - candidateRgb[1]) <= 26 &&
        Math.abs(b - candidateRgb[2]) <= 26
      );
    }
    return false;
  };

  const scanAxis = (isVert: boolean): GridLineBand[] => {
    const outer = isVert ? aw : ah;
    const inner = isVert ? ah : aw;
    const hits: number[] = [];

    if (usePaleBlue || candidateRgb) {
      for (let p = 0; p < outer; p++) {
        let mCnt = 0;
        for (let q = 0; q < inner; q++) {
          const i = isVert ? (q * aw + p) * 4 : (p * aw + q) * 4;
          if (matchesLineColor(d[i], d[i + 1], d[i + 2], d[i + 3])) mCnt++;
        }
        if (mCnt >= inner * 0.45) hits.push(p);
      }
    }

    // Fallback: uniform-color low-variance line detector (catches interior-only grid lines with no outer border!)
    if (hits.length === 0) {
      for (let p = 1; p < outer - 1; p++) {
        let sumR = 0, sumG = 0, sumB = 0, cnt = 0;
        for (let q = 0; q < inner; q++) {
          const i = isVert ? (q * aw + p) * 4 : (p * aw + q) * 4;
          if (d[i + 3] >= 80) {
            sumR += d[i];
            sumG += d[i + 1];
            sumB += d[i + 2];
            cnt++;
          }
        }
        if (cnt < inner * 0.72) continue;
        const mr = sumR / cnt, mg = sumG / cnt, mb = sumB / cnt;
        let close = 0;
        let contrast = 0;
        for (let q = 0; q < inner; q++) {
          const i = isVert ? (q * aw + p) * 4 : (p * aw + q) * 4;
          if (d[i + 3] < 80) continue;
          if (Math.abs(d[i] - mr) <= 18 && Math.abs(d[i + 1] - mg) <= 18 && Math.abs(d[i + 2] - mb) <= 18) {
            close++;
          }
          // Check contrast against neighbors p-1 or p+1 so solid flat interiors aren't mistaken for grid lines
          const iPrev = isVert ? (q * aw + (p - 1)) * 4 : ((p - 1) * aw + q) * 4;
          const iNext = isVert ? (q * aw + (p + 1)) * 4 : ((p + 1) * aw + q) * 4;
          const diffP = Math.abs(d[i] - d[iPrev]) + Math.abs(d[i + 1] - d[iPrev + 1]) + Math.abs(d[i + 2] - d[iPrev + 2]);
          const diffN = Math.abs(d[i] - d[iNext]) + Math.abs(d[i + 1] - d[iNext + 1]) + Math.abs(d[i + 2] - d[iNext + 2]);
          if (diffP > 42 || diffN > 42) contrast++;
        }
        if (close >= cnt * 0.82 && contrast >= cnt * 0.25) {
          hits.push(p);
        }
      }
    }

    const rawBands = groupHitsToBands(hits, Math.max(2, Math.round(2 * scale)));
    // Filter out very thick solid stripes (> 12% of width/height) which are art, not grid lines
    const maxThick = Math.max(4, Math.round(outer * 0.12));
    return rawBands
      .filter((b) => b.end - b.start + 1 <= maxThick)
      .map((b) => ({
        start: Math.round(b.start / scale),
        center: Math.round(b.center / scale),
        end: Math.round(b.end / scale),
      }));
  };

  const vLines = scanAxis(true);
  const hLines = scanAxis(false);

  const buildCells = (lines: GridLineBand[], totalLen: number): Array<[number, number]> => {
    if (lines.length === 0) return [];
    // Include outer edges if the first/last line isn't near 0 / totalLen
    const edges: Array<[number, number]> = [];
    const pad = Math.max(1, Math.round(totalLen * 0.01));
    if (lines[0].start > totalLen * 0.12) {
      edges.push([0, lines[0].start - pad]);
    }
    for (let i = 0; i < lines.length - 1; i++) {
      const a = lines[i].end + pad;
      const b = lines[i + 1].start - pad;
      if (b - a >= Math.max(6, totalLen * 0.08)) {
        edges.push([a, b]);
      }
    }
    const last = lines[lines.length - 1];
    if (totalLen - 1 - last.end > totalLen * 0.12) {
      edges.push([last.end + pad, totalLen - 1]);
    }
    return edges;
  };

  const cellsX = buildCells(vLines, sw);
  const cellsY = buildCells(hLines, sh);

  const inferredW = cellsX.length >= 1 && cellsX.length <= 8 ? cellsX.length : null;
  const inferredH = cellsY.length >= 1 && cellsY.length <= 8 ? cellsY.length : null;

  return {
    vLines,
    hLines,
    cellsX,
    cellsY,
    inferredW,
    inferredH,
    lineColorRgb: candidateRgb,
  };
}

/**
 * Build a clean grid-stripped HTMLCanvasElement from a crop box by stitching only
 * the clean interior of each detected cell (removing grid line pixels completely).
 */
export function buildGridStrippedCanvas(
  img: HTMLImageElement,
  crop: DetectedRect,
  grid: InternalGridResult
): HTMLCanvasElement {
  const xs = grid.cellsX.length > 0 ? grid.cellsX : [[0, Math.max(0, crop.w - 1)] as [number, number]];
  const ys = grid.cellsY.length > 0 ? grid.cellsY : [[0, Math.max(0, crop.h - 1)] as [number, number]];

  const cellW = Math.max(8, Math.round(xs.reduce((acc, [a, b]) => acc + (b - a + 1), 0) / xs.length));
  const cellH = Math.max(8, Math.round(ys.reduce((acc, [a, b]) => acc + (b - a + 1), 0) / ys.length));

  const out = document.createElement('canvas');
  out.width = xs.length * cellW;
  out.height = ys.length * cellH;
  const ctx = out.getContext('2d');
  if (!ctx) return out;
  ctx.imageSmoothingEnabled = false;

  for (let r = 0; r < ys.length; r++) {
    const [y0, y1] = ys[r];
    const sh = Math.max(1, y1 - y0 + 1);
    for (let c = 0; c < xs.length; c++) {
      const [x0, x1] = xs[c];
      const sw = Math.max(1, x1 - x0 + 1);
      ctx.drawImage(
        img,
        Math.round(crop.x + x0),
        Math.round(crop.y + y0),
        sw,
        sh,
        c * cellW,
        r * cellH,
        cellW,
        cellH
      );
    }
  }
  return out;
}

/**
 * Auto-detect clickable sprite/tile bounding boxes across an entire reference sheet PNG.
 * Works for transparent-BG sheets (normal-japan-v2, japanese-tileset, etc.), full-sheet
 * grid-line sheets, and packed uniform tilesets (e.g. kenney/tilemap_packed.png).
 */
export function detectSheetRegions(img: HTMLImageElement): SheetDetectResult {
  const iw = img.naturalWidth;
  const ih = img.naturalHeight;
  if (iw < 8 || ih < 8) {
    return { mode: 'none', regions: [], vLines: [], hLines: [], summary: 'Image too small' };
  }

  // Downsample to max 1024px wide (preserves 6-8px gaps between sprites and text labels cleanly)
  const scale = Math.min(1, 1024 / Math.max(iw, ih));
  const aw = Math.max(8, Math.round(iw * scale));
  const ah = Math.max(8, Math.round(ih * scale));

  const c = document.createElement('canvas');
  c.width = aw;
  c.height = ah;
  const ctx = c.getContext('2d');
  if (!ctx) return { mode: 'none', regions: [], vLines: [], hLines: [], summary: 'Canvas error' };
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(img, 0, 0, aw, ah);
  const d = ctx.getImageData(0, 0, aw, ah).data;

  // Determine whether image has meaningful transparency or a uniform corner background
  let transpCount = 0;
  for (let i = 3; i < d.length; i += 4) {
    if (d[i] < 40) transpCount++;
  }
  const hasAlphaBg = transpCount >= aw * ah * 0.08;

  const bgR = d[0], bgG = d[1], bgB = d[2], bgA = d[3];
  let cornerBgCount = 0;
  if (!hasAlphaBg && bgA >= 128) {
    for (let i = 0; i < d.length; i += 4) {
      if (Math.abs(d[i] - bgR) <= 16 && Math.abs(d[i + 1] - bgG) <= 16 && Math.abs(d[i + 2] - bgB) <= 16) {
        cornerBgCount++;
      }
    }
  }
  const hasSolidBg = !hasAlphaBg && cornerBgCount >= aw * ah * 0.14;

  // 1. Island / Connected-Component detection on transparent or solid-color background sheets
  if (hasAlphaBg || hasSolidBg) {
    const mask = new Uint8Array(aw * ah);
    for (let y = 0; y < ah; y++) {
      for (let x = 0; x < aw; x++) {
        const i = (y * aw + x) * 4;
        if (hasAlphaBg) {
          if (d[i + 3] >= 40) mask[y * aw + x] = 1;
        } else {
          if (
            d[i + 3] >= 40 &&
            (Math.abs(d[i] - bgR) > 16 || Math.abs(d[i + 1] - bgG) > 16 || Math.abs(d[i + 2] - bgB) > 16)
          ) {
            mask[y * aw + x] = 1;
          }
        }
      }
    }

    const visited = new Uint8Array(aw * ah);
    const comps: DetectedRect[] = [];
    const stack = new Int32Array(aw * ah);
    let maxAreaFrac = 0;

    for (let y = 0; y < ah; y++) {
      for (let x = 0; x < aw; x++) {
        const start = y * aw + x;
        if (!mask[start] || visited[start]) continue;
        let sp = 0;
        stack[sp++] = start;
        visited[start] = 1;
        let minX = x, maxX = x, minY = y, maxY = y;
        let fgPx = 0;
        while (sp > 0) {
          const cur = stack[--sp];
          const cx = cur % aw;
          const cy = (cur - cx) / aw;
          fgPx++;
          if (cx < minX) minX = cx;
          if (cx > maxX) maxX = cx;
          if (cy < minY) minY = cy;
          if (cy > maxY) maxY = cy;
          // 8-connected neighbors (joins diagonal pixels without bridging multi-pixel transparent gaps!)
          for (let dy = -1; dy <= 1; dy++) {
            const ny = cy + dy;
            if (ny < 0 || ny >= ah) continue;
            const nRow = ny * aw;
            for (let dx = -1; dx <= 1; dx++) {
              if (dx === 0 && dy === 0) continue;
              const nx = cx + dx;
              if (nx < 0 || nx >= aw) continue;
              const ni = nRow + nx;
              if (mask[ni] && !visited[ni]) {
                visited[ni] = 1;
                stack[sp++] = ni;
              }
            }
          }
        }
        const bw = maxX - minX + 1;
        const bh = maxY - minY + 1;
        // Skip tiny speckles & thin text-label pills underneath sprites
        if (fgPx >= 36 && bw >= 10 && bh >= 10) {
          const fullW = Math.round(bw / scale);
          const fullH = Math.round(bh / scale);
          if (iw >= 1200 && fullH <= 42 && fullW > fullH * 2.1) continue;
          const areaFrac = (fullW * fullH) / (iw * ih);
          if (areaFrac > maxAreaFrac) maxAreaFrac = areaFrac;
          comps.push({
            x: Math.max(0, Math.floor(minX / scale)),
            y: Math.max(0, Math.floor(minY / scale)),
            w: Math.min(iw, fullW),
            h: Math.min(ih, fullH),
          });
        }
      }
    }

    // If a single island covers > 22% of a sheet whose dimensions divide cleanly into uniform tiles,
    // it's a packed tilemap (e.g. kenney/tilemap_packed.png) — fall through to uniform tile detection!
    const looksPacked =
      maxAreaFrac > 0.22 &&
      [16, 18, 24, 32, 8].some(
        (step) => iw % step === 0 && ih % step === 0 && iw / step >= 2 && ih / step >= 2 && (iw / step) * (ih / step) <= 1600
      );

    if (!looksPacked && comps.length >= 2 && comps.length <= 400) {
      // Sort top-to-bottom in bands, then left-to-right
      comps.sort((a, b) => (Math.abs(a.y - b.y) > 24 ? a.y - b.y : a.x - b.x));
      return {
        mode: 'islands',
        regions: comps,
        vLines: [],
        hLines: [],
        summary: `Detected ${comps.length} sprite/tile regions (click any green box to crop + auto-detect grid!)`,
      };
    }
  }

  // 2. Full-sheet explicit grid lines (e.g. solid separator grid across whole image)
  const fullGrid = detectInternalGridLines(img, { x: 0, y: 0, w: iw, h: ih });
  if (fullGrid.cellsX.length >= 2 && fullGrid.cellsY.length >= 2) {
    const regions: DetectedRect[] = [];
    for (const [y0, y1] of fullGrid.cellsY) {
      for (const [x0, x1] of fullGrid.cellsX) {
        regions.push({ x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 });
      }
    }
    return {
      mode: 'grid-lines',
      regions,
      vLines: fullGrid.vLines,
      hLines: fullGrid.hLines,
      summary: `Detected ${fullGrid.cellsX.length}×${fullGrid.cellsY.length} grid (${regions.length} cells) from grid lines`,
    };
  }

  // 3. Packed uniform tilemap fallback (e.g. 630x630 with 18x18 tiles or 256x256 with 16x16 tiles)
  for (const step of [16, 18, 24, 32, 8]) {
    if (iw % step === 0 && ih % step === 0 && iw / step >= 2 && ih / step >= 2 && (iw / step) * (ih / step) <= 1600) {
      const cols = iw / step;
      const rows = ih / step;
      const regions: DetectedRect[] = [];
      for (let r = 0; r < rows; r++) {
        for (let col = 0; col < cols; col++) {
          regions.push({ x: col * step, y: r * step, w: step, h: step });
        }
      }
      return {
        mode: 'uniform',
        regions,
        vLines: [],
        hLines: [],
        summary: `Detected uniform ${step}×${step}px tilemap (${cols}×${rows} tiles)`,
      };
    }
  }

  return {
    mode: 'none',
    regions: [],
    vLines: [],
    hLines: [],
    summary: 'No automatic sheet grid detected — drag to select any crop box',
  };
}
