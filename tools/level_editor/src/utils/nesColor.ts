/**
 * Perceptual NES 2C02 color matching, per-element closest-palette extraction,
 * global 4-subpalette NES constraint consolidation, non-destructive index remapping,
 * and 8x8 CHR tile deduplication budget counting.
 */

import { NES_MASTER_PALETTE, nesHexToRgb } from '../model/Arena';

export type QuantMethod = 'rgb' | 'luma' | 'bayer';

export interface RgbTuple {
  r: number;
  g: number;
  b: number;
}

export const MAX_ELEMENT_CHR_SLOTS = 170;

export function hexToRgb(hex: string): RgbTuple {
  const h = hex.replace('#', '');
  return {
    r: parseInt(h.slice(0, 2), 16) || 0,
    g: parseInt(h.slice(2, 4), 16) || 0,
    b: parseInt(h.slice(4, 6), 16) || 0,
  };
}

export function normalizeNesHex(hex: string): string {
  const clean = hex.trim().replace(/^0x/i, '').toUpperCase();
  return `0x${clean.padStart(2, '0')}`;
}

export function nesHexToRgbTuple(nesHex: string): RgbTuple {
  return hexToRgb(nesHexToRgb(nesHex));
}

export function rgbLuma(c: RgbTuple): number {
  return 0.299 * c.r + 0.587 * c.g + 0.114 * c.b;
}

/** Perceptual weighted RGB squared distance (redmean) */
export function colorDistSq(a: RgbTuple, b: RgbTuple): number {
  const rmean = (a.r + b.r) * 0.5;
  const dr = a.r - b.r;
  const dg = a.g - b.g;
  const db = a.b - b.b;
  return ((2 + rmean / 256) * dr * dr) + (4 * dg * dg) + ((2 + (255 - rmean) / 256) * db * db);
}

const NES_PAL_RGB: Array<{ hex: string; rgb: RgbTuple; luma: number }> = NES_MASTER_PALETTE.map((e) => {
  const rgb = hexToRgb(e.rgb);
  return { hex: e.hex, rgb, luma: rgbLuma(rgb) };
});

export function nearestNesHex(rgb: RgbTuple, exclude?: Set<string>): string {
  let best = NES_PAL_RGB[0].hex;
  let bestD = Infinity;
  for (const e of NES_PAL_RGB) {
    if (exclude && exclude.has(e.hex.toUpperCase())) continue;
    const d = colorDistSq(rgb, e.rgb);
    if (d < bestD) {
      bestD = d;
      best = e.hex;
    }
  }
  return best;
}

/**
 * Extract the 3 closest NES 2C02 colors specifically for ONE cropped/grid-stripped element.
 * Returns [skyHex, darkNes, midNes, lightNes].
 */
export function extractClosestElementPalette(
  srcCanvas: HTMLCanvasElement,
  skyHex: string
): [string, string, string, string] {
  const w = srcCanvas.width;
  const h = srcCanvas.height;
  if (w < 1 || h < 1) return [skyHex, '0x0F', '0x10', '0x30'];

  const ctx = srcCanvas.getContext('2d');
  if (!ctx) return [skyHex, '0x0F', '0x10', '0x30'];
  const d = ctx.getImageData(0, 0, w, h).data;

  // Quantize source pixels into 32x32x32 buckets for ultra-fast deterministic k-means
  const buckets = new Map<number, { r: number; g: number; b: number; cnt: number }>();
  const step = Math.max(1, Math.floor((w * h) / 6000));
  for (let i = 0; i < w * h; i += step) {
    const o = i * 4;
    if (d[o + 3] < 48) continue;
    const r = d[o], g = d[o + 1], b = d[o + 2];
    const key = ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3);
    const cur = buckets.get(key);
    if (cur) {
      cur.r += r;
      cur.g += g;
      cur.b += b;
      cur.cnt++;
    } else {
      buckets.set(key, { r, g, b, cnt: 1 });
    }
  }

  const samples: Array<{ rgb: RgbTuple; weight: number; luma: number }> = [];
  for (const b of buckets.values()) {
    const rgb = { r: b.r / b.cnt, g: b.g / b.cnt, b: b.b / b.cnt };
    samples.push({ rgb, weight: b.cnt, luma: rgbLuma(rgb) });
  }

  if (samples.length === 0) return [skyHex, '0x0F', '0x10', '0x30'];

  // Sort by luminance and seed 3 centroids at 15th, 50th, 85th weighted percentiles
  samples.sort((a, b) => a.luma - b.luma);
  const totalW = samples.reduce((acc, s) => acc + s.weight, 0);
  const pickAt = (frac: number): RgbTuple => {
    let acc = 0;
    const target = totalW * frac;
    for (const s of samples) {
      acc += s.weight;
      if (acc >= target) return { ...s.rgb };
    }
    return { ...samples[samples.length - 1].rgb };
  };

  let centroids: RgbTuple[] = [pickAt(0.14), pickAt(0.52), pickAt(0.86)];

  // 8 iterations of weighted k-means in perceptual RGB space
  for (let iter = 0; iter < 8; iter++) {
    const sums = [
      { r: 0, g: 0, b: 0, w: 0 },
      { r: 0, g: 0, b: 0, w: 0 },
      { r: 0, g: 0, b: 0, w: 0 },
    ];
    for (const s of samples) {
      let bestK = 0;
      let bestD = Infinity;
      for (let k = 0; k < 3; k++) {
        const dist = colorDistSq(s.rgb, centroids[k]);
        if (dist < bestD) {
          bestD = dist;
          bestK = k;
        }
      }
      sums[bestK].r += s.rgb.r * s.weight;
      sums[bestK].g += s.rgb.g * s.weight;
      sums[bestK].b += s.rgb.b * s.weight;
      sums[bestK].w += s.weight;
    }
    for (let k = 0; k < 3; k++) {
      if (sums[k].w > 0) {
        centroids[k] = {
          r: sums[k].r / sums[k].w,
          g: sums[k].g / sums[k].w,
          b: sums[k].b / sums[k].w,
        };
      }
    }
  }

  // Sort centroids dark -> light, then snap to 3 distinct NES 2C02 colors
  centroids.sort((a, b) => rgbLuma(a) - rgbLuma(b));
  const used = new Set<string>([skyHex.toUpperCase()]);
  const picked: string[] = [];
  for (const c of centroids) {
    const h = nearestNesHex(c, used);
    used.add(h.toUpperCase());
    picked.push(h);
  }
  picked.sort((a, b) => rgbLuma(nesHexToRgbTuple(a)) - rgbLuma(nesHexToRgbTuple(b)));
  return [skyHex, picked[0], picked[1], picked[2]];
}

const BAYER2 = [
  [-0.25, 0.25],
  [0.5, -0.0],
];

/**
 * Quantize a clean source canvas into a (tilesH*8) x (tilesW*8) 2-bit NES pixel grid (0..3).
 */
export function quantizeCanvasToGrid(
  srcCanvas: HTMLCanvasElement,
  tilesW: number,
  tilesH: number,
  pal4Hex: string[],
  method: QuantMethod = 'rgb'
): number[][] {
  const pw = Math.max(8, tilesW * 8);
  const ph = Math.max(8, tilesH * 8);
  const tmp = document.createElement('canvas');
  tmp.width = pw;
  tmp.height = ph;
  const ctx = tmp.getContext('2d');
  if (!ctx) return Array.from({ length: ph }, () => Array(pw).fill(0));
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(srcCanvas, 0, 0, srcCanvas.width, srcCanvas.height, 0, 0, pw, ph);
  const d = ctx.getImageData(0, 0, pw, ph).data;

  const palRgb = pal4Hex.map(nesHexToRgbTuple);
  const palLuma = palRgb.map(rgbLuma);
  // Sorted luminance order for luma/bayer mapping
  const lumaRank = [1, 2, 3].sort((a, b) => palLuma[a] - palLuma[b]);

  const grid: number[][] = [];
  for (let y = 0; y < ph; y++) {
    const row: number[] = new Array(pw);
    for (let x = 0; x < pw; x++) {
      const o = (y * pw + x) * 4;
      const a = d[o + 3];
      if (a < 48) {
        row[x] = 0;
        continue;
      }
      const px: RgbTuple = { r: d[o], g: d[o + 1], b: d[o + 2] };
      if (method === 'luma' || method === 'bayer') {
        let lum = rgbLuma(px) / 255;
        if (method === 'bayer') {
          lum = Math.max(0, Math.min(1, lum + BAYER2[y & 1][x & 1] * 0.22));
        }
        // Check if pixel is essentially the sky/BG color
        if (colorDistSq(px, palRgb[0]) < 900) {
          row[x] = 0;
        } else if (lum < 0.34) {
          row[x] = lumaRank[0];
        } else if (lum < 0.68) {
          row[x] = lumaRank[1];
        } else {
          row[x] = lumaRank[2];
        }
      } else {
        // Perceptual RGB nearest across indices 1..3 (transparent pixels already mapped to 0)
        // Only map opaque pixels to 0 if they match sky color very tightly
        let bestIdx = 1;
        let bestD = Infinity;
        for (let k = 1; k < 4; k++) {
          const dist = colorDistSq(px, palRgb[k]);
          if (dist < bestD) {
            bestD = dist;
            bestIdx = k;
          }
        }
        if (colorDistSq(px, palRgb[0]) < bestD * 0.35 && colorDistSq(px, palRgb[0]) < 1200) {
          bestIdx = 0;
        }
        row[x] = bestIdx;
      }
    }
    grid.push(row);
  }
  return grid;
}

export function countPixelIndices(pixels: number[][]): [number, number, number, number] {
  const counts: [number, number, number, number] = [0, 0, 0, 0];
  for (let y = 0; y < pixels.length; y++) {
    const row = pixels[y];
    for (let x = 0; x < row.length; x++) {
      counts[row[x] & 3]++;
    }
  }
  return counts;
}

const INJECTIVE_SLOTS_1: number[][] = [[1], [2], [3]];
const INJECTIVE_SLOTS_2: number[][] = [
  [1, 2], [1, 3], [2, 1], [2, 3], [3, 1], [3, 2],
];
const INJECTIVE_SLOTS_3: number[][] = [
  [1, 2, 3], [1, 3, 2], [2, 1, 3], [2, 3, 1], [3, 1, 2], [3, 2, 1],
];

/**
 * Compute an optimal 4-entry index remap [0, m1, m2, m3] mapping localPal4 -> targetPal4.
 * When pixelCounts is supplied, only indices actually drawn in the element's pixels affect the mapping.
 * Uses minimum-cost injective mapping over used indices if within 1.45x of greedy so shade separation is preserved.
 */
export function computeIndexRemap(
  localPal4: string[],
  targetPal4: string[],
  pixelCounts?: [number, number, number, number]
): [number, number, number, number] {
  const src = localPal4.map(nesHexToRgbTuple);
  const dst = targetPal4.map(nesHexToRgbTuple);

  const used = pixelCounts
    ? [1, 2, 3].filter((i) => pixelCounts[i] > 0)
    : [1, 2, 3];

  if (used.length === 0) return [0, 1, 2, 3];

  const greedyMap: [number, number, number, number] = [0, 1, 2, 3];
  let greedyCost = 0;
  for (const i of used) {
    let bk = 1;
    let bd = Infinity;
    for (let k = 1; k <= 3; k++) {
      const dist = colorDistSq(src[i], dst[k]);
      if (dist < bd) {
        bd = dist;
        bk = k;
      }
    }
    greedyMap[i] = bk;
    greedyCost += bd;
  }

  const candidates =
    used.length === 1
      ? INJECTIVE_SLOTS_1
      : used.length === 2
      ? INJECTIVE_SLOTS_2
      : INJECTIVE_SLOTS_3;

  let bestInj = candidates[0];
  let bestInjCost = Infinity;
  for (const p of candidates) {
    let cost = 0;
    for (let j = 0; j < used.length; j++) {
      cost += colorDistSq(src[used[j]], dst[p[j]]);
    }
    if (cost < bestInjCost) {
      bestInjCost = cost;
      bestInj = p;
    }
  }

  if (bestInjCost <= greedyCost * 1.45) {
    const out: [number, number, number, number] = [0, 1, 2, 3];
    for (let j = 0; j < used.length; j++) {
      out[used[j]] = bestInj[j];
    }
    return out;
  }
  return greedyMap;
}

export function remapPixels(
  pixels: number[][],
  localPal4: string[],
  targetPal4: string[]
): number[][] {
  const counts = countPixelIndices(pixels);
  const map = computeIndexRemap(localPal4, targetPal4, counts);
  if (map[1] === 1 && map[2] === 2 && map[3] === 3) return pixels;
  return pixels.map((row) => row.map((v) => map[v & 3]));
}

export function elementPaletteError(
  localPal4: string[],
  targetPal4: string[],
  pixelCounts?: [number, number, number, number]
): number {
  const map = computeIndexRemap(localPal4, targetPal4, pixelCounts);
  const src = localPal4.map(nesHexToRgbTuple);
  const dst = targetPal4.map(nesHexToRgbTuple);
  if (!pixelCounts) {
    return (
      colorDistSq(src[1], dst[map[1]]) +
      colorDistSq(src[2], dst[map[2]]) +
      colorDistSq(src[3], dst[map[3]])
    );
  }
  let err = 0;
  for (let i = 1; i <= 3; i++) {
    if (pixelCounts[i] > 0) {
      err += pixelCounts[i] * colorDistSq(src[i], dst[map[i]]);
    }
  }
  return err;
}

export interface MinimizePaletteOptions {
  /** Max active subpalettes allowed (1..4, default 4). Algorithm uses fewer whenever possible. */
  maxPalettes?: 1 | 2 | 3 | 4;
  /** Color merge strength 0..100 (0 = lossless color preservation, 100 = aggressive merging). */
  mergeStrength?: number;
}

export interface PaletteConsolidationResult {
  palettes: string[][];
  assignments: Record<string, 0 | 1 | 2 | 3>;
  activePaletteCount: number;
  uniqueColorCount: number;
  sourceColorCount: number;
}

interface ElementColorInfo {
  uid: string;
  localPal: string[];
  counts: [number, number, number, number];
  usedHexes: string[];
}

function buildPaletteTuple(skyHex: string, colors: string[]): string[] {
  const normSky = normalizeNesHex(skyHex);
  const unique = Array.from(new Set(colors.map(normalizeNesHex)));
  const sorted = unique
    .map((h) => ({ h, luma: rgbLuma(nesHexToRgbTuple(h)) }))
    .sort((a, b) => a.luma - b.luma)
    .map((x) => x.h);
  if (sorted.length === 0) return [normSky, '0x0F', '0x10', '0x30'];
  const c1 = sorted[0];
  const c2 = sorted[1] ?? sorted[0];
  const c3 = sorted[2] ?? c2;
  return [normSky, c1, c2, c3];
}

function pickBestMergedSubpalette(
  groupEls: ElementColorInfo[],
  colorsA: Set<string>,
  colorsB: Set<string>,
  skyHex: string,
  strength: number
): { pal: string[]; err: number } {
  const candidates: string[][] = [];
  if (colorsA.size > 0) candidates.push(buildPaletteTuple(skyHex, Array.from(colorsA)));
  if (colorsB.size > 0) candidates.push(buildPaletteTuple(skyHex, Array.from(colorsB)));

  // Weighted color pool across groupEls
  const weightMap = new Map<string, number>();
  const coOccurs = new Map<string, Set<string>>();
  for (const el of groupEls) {
    const used: string[] = [];
    for (let k = 1; k <= 3; k++) {
      if (el.counts[k] <= 0) continue;
      const hx = normalizeNesHex(el.localPal[k]);
      weightMap.set(hx, (weightMap.get(hx) ?? 0) + el.counts[k]);
      used.push(hx);
    }
    for (const a of used) {
      let s = coOccurs.get(a);
      if (!s) {
        s = new Set();
        coOccurs.set(a, s);
      }
      for (const b of used) if (b !== a) s.add(b);
    }
  }
  for (const c of colorsA) if (!weightMap.has(c)) weightMap.set(c, 1);
  for (const c of colorsB) if (!weightMap.has(c)) weightMap.set(c, 1);

  const byWeight = Array.from(weightMap.entries()).sort((a, b) => b[1] - a[1]);
  if (byWeight.length > 0) {
    candidates.push(buildPaletteTuple(skyHex, byWeight.slice(0, 3).map((x) => x[0])));
  }

  // Agglomerative shrink of union colors down to <= 3 colors
  const pool = new Map<string, number>(weightMap);
  while (pool.size > 3) {
    const keys = Array.from(pool.keys());
    let bestI = 0;
    let bestJ = 1;
    let bestScore = Infinity;
    for (let i = 0; i < keys.length; i++) {
      const rgbI = nesHexToRgbTuple(keys[i]);
      const wI = pool.get(keys[i]) ?? 1;
      for (let j = i + 1; j < keys.length; j++) {
        const rgbJ = nesHexToRgbTuple(keys[j]);
        const wJ = pool.get(keys[j]) ?? 1;
        const co = coOccurs.get(keys[i])?.has(keys[j]) ? (strength >= 75 ? 2.0 : 3.2) : 1.0;
        const dist = colorDistSq(rgbI, rgbJ);
        const score = dist * Math.min(wI, wJ) * co;
        if (score < bestScore) {
          bestScore = score;
          bestI = i;
          bestJ = j;
        }
      }
    }
    const ka = keys[bestI];
    const kb = keys[bestJ];
    const wa = pool.get(ka) ?? 1;
    const wb = pool.get(kb) ?? 1;
    const keep = wa >= wb ? ka : kb;
    const drop = wa >= wb ? kb : ka;
    pool.set(keep, wa + wb);
    pool.delete(drop);
  }
  if (pool.size > 0) {
    candidates.push(buildPaletteTuple(skyHex, Array.from(pool.keys())));
  }

  let bestPal = candidates[0] ?? [skyHex, '0x0F', '0x10', '0x30'];
  let bestErr = Infinity;
  for (const cand of candidates) {
    let err = 0;
    for (const el of groupEls) {
      err += elementPaletteError(el.localPal, cand, el.counts);
    }
    if (err < bestErr) {
      bestErr = err;
      bestPal = cand;
    }
  }
  return { pal: bestPal, err: bestErr };
}

/**
 * Minimize the number of unique NES colors and active subpalettes (<= maxPalettes)
 * required to represent all kept elements cleanly.
 */
export function minimizeGlobalPalettes(
  elements: Array<{ uid: string; localPal: string[]; pixels: number[][] }>,
  skyHex: string,
  options?: MinimizePaletteOptions
): PaletteConsolidationResult {
  const defaultPals: string[][] = [
    [skyHex, '0x07', '0x16', '0x37'],
    [skyHex, '0x0A', '0x19', '0x20'],
    [skyHex, '0x01', '0x11', '0x30'],
    [skyHex, '0x0F', '0x27', '0x30'],
  ];

  if (elements.length === 0) {
    return {
      palettes: defaultPals,
      assignments: {},
      activePaletteCount: 0,
      uniqueColorCount: 0,
      sourceColorCount: 0,
    };
  }

  const maxPalettes = options?.maxPalettes ?? 4;
  const strength = Math.max(0, Math.min(100, options?.mergeStrength ?? 35));
  const maxDistSq = strength === 0 ? 0 : Math.round(18000 * Math.pow(strength / 100, 1.85));

  // 1. Gather per-element used colors and global pixel weights / co-occurrence
  const colorWeight = new Map<string, number>();
  const coOccurs = new Map<string, Set<string>>();
  const elInfos: ElementColorInfo[] = elements.map((el) => {
    const counts = countPixelIndices(el.pixels);
    const usedSet = new Set<string>();
    for (let k = 1; k <= 3; k++) {
      if (counts[k] > 0) {
        const hx = normalizeNesHex(el.localPal[k]);
        usedSet.add(hx);
        colorWeight.set(hx, (colorWeight.get(hx) ?? 0) + counts[k]);
      }
    }
    const usedHexes = Array.from(usedSet);
    for (const a of usedHexes) {
      let s = coOccurs.get(a);
      if (!s) {
        s = new Set();
        coOccurs.set(a, s);
      }
      for (const b of usedHexes) if (b !== a) s.add(b);
    }
    return { uid: el.uid, localPal: el.localPal, counts, usedHexes };
  });

  const sourceColorCount = colorWeight.size;

  // 2. Agglomerative perceptual color merging within maxDistSq (guarding intra-element contrast)
  const colorClusters = new Map<string, { members: string[]; weight: number }>();
  for (const [hx, w] of colorWeight.entries()) {
    colorClusters.set(hx, { members: [hx], weight: w });
  }

  while (colorClusters.size > 1 && maxDistSq > 0) {
    const keys = Array.from(colorClusters.keys());
    let bestA = '';
    let bestB = '';
    let bestEffDist = Infinity;

    for (let i = 0; i < keys.length; i++) {
      const ka = keys[i];
      const ca = colorClusters.get(ka)!;
      const rgbA = nesHexToRgbTuple(ka);
      for (let j = i + 1; j < keys.length; j++) {
        const kb = keys[j];
        const cb = colorClusters.get(kb)!;
        const rgbB = nesHexToRgbTuple(kb);

        let co = false;
        for (const ma of ca.members) {
          const s = coOccurs.get(ma);
          if (!s) continue;
          for (const mb of cb.members) {
            if (s.has(mb)) {
              co = true;
              break;
            }
          }
          if (co) break;
        }
        const penalty = co ? (strength >= 75 ? 2.0 : 3.5) : 1.0;
        const effDist = colorDistSq(rgbA, rgbB) * penalty;
        if (effDist < bestEffDist) {
          bestEffDist = effDist;
          bestA = ka;
          bestB = kb;
        }
      }
    }

    if (!bestA || bestEffDist > maxDistSq) break;

    const clA = colorClusters.get(bestA)!;
    const clB = colorClusters.get(bestB)!;
    const mergedMembers = [...clA.members, ...clB.members];
    const totalW = clA.weight + clB.weight;

    // Pick best representative NES hex among {bestA, bestB, weighted centroid nearest}
    let avgR = 0, avgG = 0, avgB = 0;
    for (const m of mergedMembers) {
      const w = colorWeight.get(m) ?? 1;
      const rgb = nesHexToRgbTuple(m);
      avgR += rgb.r * w;
      avgG += rgb.g * w;
      avgB += rgb.b * w;
    }
    const centroidHex = normalizeNesHex(nearestNesHex({ r: avgR / totalW, g: avgG / totalW, b: avgB / totalW }));
    const repCandidates = Array.from(new Set([bestA, bestB, centroidHex]));
    let chosenRep = bestA;
    let chosenCost = Infinity;
    for (const cand of repCandidates) {
      const candRgb = nesHexToRgbTuple(cand);
      let cost = 0;
      for (const m of mergedMembers) {
        cost += (colorWeight.get(m) ?? 1) * colorDistSq(nesHexToRgbTuple(m), candRgb);
      }
      if (cost < chosenCost) {
        chosenCost = cost;
        chosenRep = cand;
      }
    }

    colorClusters.delete(bestA);
    colorClusters.delete(bestB);
    const existingTarget = colorClusters.get(chosenRep);
    if (existingTarget) {
      existingTarget.members.push(...mergedMembers);
      existingTarget.weight += totalW;
    } else {
      colorClusters.set(chosenRep, { members: mergedMembers, weight: totalW });
    }
  }

  const hexRep = new Map<string, string>();
  for (const [repHex, cl] of colorClusters.entries()) {
    for (const m of cl.members) hexRep.set(m, repHex);
  }

  // 3. Exact set-cover bin packing of reduced color sets into subpalettes of size <= 3
  interface Bin {
    colors: Set<string>;
    elements: ElementColorInfo[];
    pal: string[];
  }
  const binsByKey = new Map<string, Bin>();
  const emptyElements: ElementColorInfo[] = [];

  for (const el of elInfos) {
    if (el.usedHexes.length === 0) {
      emptyElements.push(el);
      continue;
    }
    const req = Array.from(new Set(el.usedHexes.map((h) => hexRep.get(h) ?? h))).sort();
    const key = req.join(',');
    const existing = binsByKey.get(key);
    if (existing) {
      existing.elements.push(el);
    } else {
      binsByKey.set(key, {
        colors: new Set(req),
        elements: [el],
        pal: buildPaletteTuple(skyHex, req),
      });
    }
  }

  const bins: Bin[] = Array.from(binsByKey.values());

  // Greedily merge pairs of bins whose union has <= 3 colors (zero added distortion)
  while (bins.length > 1) {
    let bestI = -1;
    let bestJ = -1;
    let bestScore = -Infinity;

    for (let i = 0; i < bins.length; i++) {
      for (let j = i + 1; j < bins.length; j++) {
        const union = new Set([...bins[i].colors, ...bins[j].colors]);
        if (union.size > 3) continue;
        let overlap = 0;
        for (const c of bins[i].colors) if (bins[j].colors.has(c)) overlap++;
        const isSubset = union.size === Math.max(bins[i].colors.size, bins[j].colors.size);
        const score = (isSubset ? 1000 : 0) + overlap * 100 - union.size * 10;
        if (score > bestScore) {
          bestScore = score;
          bestI = i;
          bestJ = j;
        }
      }
    }

    if (bestI < 0) break;
    const unionColors = new Set([...bins[bestI].colors, ...bins[bestJ].colors]);
    bins[bestI] = {
      colors: unionColors,
      elements: [...bins[bestI].elements, ...bins[bestJ].elements],
      pal: buildPaletteTuple(skyHex, Array.from(unionColors)),
    };
    bins.splice(bestJ, 1);
  }

  // 4. If bins exceed maxPalettes, reduce bins by dissolving or merging with minimum pixel error
  const binErr = (b: Bin) =>
    b.elements.reduce((acc, el) => acc + elementPaletteError(el.localPal, b.pal, el.counts), 0);

  while (bins.length > maxPalettes) {
    const currentErrs = bins.map(binErr);
    let bestAction:
      | { kind: 'dissolve'; dropIdx: number; deltaErr: number }
      | { kind: 'merge'; i: number; j: number; pal: string[]; deltaErr: number }
      | null = null;

    // Option A: dissolve bin j and route each element to its best remaining bin
    for (let j = 0; j < bins.length; j++) {
      let newErr = 0;
      for (const el of bins[j].elements) {
        let minElErr = Infinity;
        for (let k = 0; k < bins.length; k++) {
          if (k === j) continue;
          const e = elementPaletteError(el.localPal, bins[k].pal, el.counts);
          if (e < minElErr) minElErr = e;
        }
        newErr += minElErr;
      }
      const deltaErr = newErr - currentErrs[j];
      if (!bestAction || deltaErr < bestAction.deltaErr) {
        bestAction = { kind: 'dissolve', dropIdx: j, deltaErr };
      }
    }

    // Option B: merge bins i and j into a new 3-color subpalette
    for (let i = 0; i < bins.length; i++) {
      for (let j = i + 1; j < bins.length; j++) {
        const combinedEls = [...bins[i].elements, ...bins[j].elements];
        const merged = pickBestMergedSubpalette(
          combinedEls,
          bins[i].colors,
          bins[j].colors,
          skyHex,
          strength
        );
        const deltaErr = merged.err - (currentErrs[i] + currentErrs[j]);
        if (!bestAction || deltaErr < bestAction.deltaErr) {
          bestAction = { kind: 'merge', i, j, pal: merged.pal, deltaErr };
        }
      }
    }

    if (!bestAction) break;
    if (bestAction.kind === 'dissolve') {
      const dropped = bins.splice(bestAction.dropIdx, 1)[0];
      for (const el of dropped.elements) {
        let bestK = 0;
        let minE = Infinity;
        for (let k = 0; k < bins.length; k++) {
          const e = elementPaletteError(el.localPal, bins[k].pal, el.counts);
          if (e < minE) {
            minE = e;
            bestK = k;
          }
        }
        bins[bestK].elements.push(el);
      }
    } else {
      const { i, j, pal } = bestAction;
      bins[i] = {
        colors: new Set(pal.slice(1)),
        elements: [...bins[i].elements, ...bins[j].elements],
        pal,
      };
      bins.splice(j, 1);
    }
  }

  // Fallback if all elements were completely empty (all index 0)
  if (bins.length === 0) {
    bins.push({
      colors: new Set(['0x0F', '0x10', '0x30']),
      elements: [...emptyElements],
      pal: [skyHex, '0x0F', '0x10', '0x30'],
    });
  } else if (emptyElements.length > 0) {
    bins[0].elements.push(...emptyElements);
  }

  // 5. Iterative slot refinement & cross-palette color reuse polish
  for (let pass = 0; pass < 3; pass++) {
    // Reassign every non-empty element to best bin
    for (const b of bins) b.elements = [];
    for (const el of elInfos) {
      if (el.usedHexes.length === 0) {
        bins[0].elements.push(el);
        continue;
      }
      let bestK = 0;
      let bestE = Infinity;
      for (let k = 0; k < bins.length; k++) {
        const e = elementPaletteError(el.localPal, bins[k].pal, el.counts);
        if (e < bestE) {
          bestE = e;
          bestK = k;
        }
      }
      bins[bestK].elements.push(el);
    }

    // Drop empty bins
    for (let k = bins.length - 1; k >= 0; k--) {
      if (bins[k].elements.length === 0 && bins.length > 1) {
        bins.splice(k, 1);
      }
    }

    // Collect global colors currently used by other bins to encourage color sharing
    for (let k = 0; k < bins.length; k++) {
      const slotSums = [
        { r: 0, g: 0, b: 0, w: 0 },
        { r: 0, g: 0, b: 0, w: 0 },
        { r: 0, g: 0, b: 0, w: 0 },
        { r: 0, g: 0, b: 0, w: 0 },
      ];
      for (const el of bins[k].elements) {
        const map = computeIndexRemap(el.localPal, bins[k].pal, el.counts);
        for (let s = 1; s <= 3; s++) {
          if (el.counts[s] <= 0) continue;
          const dst = map[s];
          const rgb = nesHexToRgbTuple(el.localPal[s]);
          slotSums[dst].r += rgb.r * el.counts[s];
          slotSums[dst].g += rgb.g * el.counts[s];
          slotSums[dst].b += rgb.b * el.counts[s];
          slotSums[dst].w += el.counts[s];
        }
      }

      const otherColors = new Set<string>();
      for (let ok = 0; ok < bins.length; ok++) {
        if (ok === k) continue;
        for (let s = 1; s <= 3; s++) otherColors.add(normalizeNesHex(bins[ok].pal[s]));
      }

      const usedColors: string[] = [];
      for (let s = 1; s <= 3; s++) {
        if (slotSums[s].w <= 0) continue;
        const avg: RgbTuple = {
          r: slotSums[s].r / slotSums[s].w,
          g: slotSums[s].g / slotSums[s].w,
          b: slotSums[s].b / slotSums[s].w,
        };
        const nearest = normalizeNesHex(nearestNesHex(avg));
        const nearestDist = colorDistSq(avg, nesHexToRgbTuple(nearest));

        // Prefer an existing global color from another bin if within tolerance so total colors stay minimal,
        // without collapsing two distinct slots of this same bin onto the same color.
        let chosen = nearest;
        let bestShareD = Infinity;
        const shareThreshold = Math.max(nearestDist * 1.15, maxDistSq * 0.25);
        for (const oc of otherColors) {
          if (usedColors.includes(oc)) continue;
          const d = colorDistSq(avg, nesHexToRgbTuple(oc));
          if (d <= shareThreshold && d < bestShareD) {
            bestShareD = d;
            chosen = oc;
          }
        }
        usedColors.push(chosen);
      }

      if (usedColors.length > 0) {
        bins[k].pal = buildPaletteTuple(skyHex, usedColors);
        bins[k].colors = new Set(usedColors);
      }
    }
  }

  // Final sort by element count descending so P0 is primary
  bins.sort((a, b) => b.elements.length - a.elements.length);

  // Final assignment + actual used unique color count
  const assignments: Record<string, 0 | 1 | 2 | 3> = {};
  const activeBins = new Set<number>();
  const usedGlobalColors = new Set<string>();

  for (const el of elInfos) {
    if (el.usedHexes.length === 0) {
      assignments[el.uid] = 0;
      activeBins.add(0);
      continue;
    }
    let bestK = 0;
    let bestE = Infinity;
    for (let k = 0; k < bins.length; k++) {
      const e = elementPaletteError(el.localPal, bins[k].pal, el.counts);
      if (e < bestE) {
        bestE = e;
        bestK = k;
      }
    }
    assignments[el.uid] = bestK as 0 | 1 | 2 | 3;
    activeBins.add(bestK);
    const map = computeIndexRemap(el.localPal, bins[bestK].pal, el.counts);
    for (let s = 1; s <= 3; s++) {
      if (el.counts[s] > 0) {
        usedGlobalColors.add(normalizeNesHex(bins[bestK].pal[map[s]]));
      }
    }
  }

  const palettes: string[][] = [];
  for (let k = 0; k < 4; k++) {
    if (k < bins.length) {
      palettes.push([...bins[k].pal]);
    } else {
      palettes.push([skyHex, ...defaultPals[k].slice(1)]);
    }
  }

  return {
    palettes,
    assignments,
    activePaletteCount: activeBins.size,
    uniqueColorCount: usedGlobalColors.size,
    sourceColorCount,
  };
}

/**
 * Consolidate all kept elements' per-element Step-2 palettes into a strict NES-compliant
 * up-to-4-subpalette theme (shared universal sky color 0 + up to 4 subpalettes x 3 colors),
 * minimizing both total colors and active subpalettes while preserving visual fidelity.
 */
export function consolidateGlobalPalettes(
  elements: Array<{ uid: string; localPal: string[]; pixels: number[][] }>,
  skyHex: string
): { palettes: string[][]; assignments: Record<string, 0 | 1 | 2 | 3> } {
  const res = minimizeGlobalPalettes(elements, skyHex, { maxPalettes: 4, mergeStrength: 35 });
  return { palettes: res.palettes, assignments: res.assignments };
}

/**
 * Count deduplicated non-empty 8x8 CHR tiles across all kept elements (role-aware, matching tileset_io.py 100%).
 */
export function countUniqueChrTiles(
  pixelGrids: Array<{ uid?: string; w: number; h: number; role?: string; cellRoles?: string[][]; pixels: number[][] }>
): { uniqueCount: number; totalNonEmpty: number; maxSlots: number; perItemUnique: Record<string, number> } {
  const seen = new Set<string>();
  const perItemUnique: Record<string, number> = {};
  let totalNonEmpty = 0;
  for (let idx = 0; idx < pixelGrids.length; idx++) {
    const g = pixelGrids[idx];
    const hPx = g.pixels.length;
    const wPx = hPx ? g.pixels[0].length : 0;
    const itemSeen = new Set<string>();
    const elRole = g.role || 'decor';
    for (let ty = 0; ty < g.h; ty++) {
      for (let tx = 0; tx < g.w; tx++) {
        let nonZero = false;
        let key = '';
        for (let y = 0; y < 8; y++) {
          const py = ty * 8 + y;
          const row = py < hPx ? g.pixels[py] : null;
          for (let x = 0; x < 8; x++) {
            const px = tx * 8 + x;
            const v = row && px < wPx ? (row[px] & 3) : 0;
            if (v !== 0) nonZero = true;
            key += v;
          }
        }
        if (nonZero) {
          totalNonEmpty++;
          let cellRole = g.cellRoles?.[ty]?.[tx];
          if (!cellRole) {
            if (elRole === 'bridge') cellRole = ty === g.h - 1 ? 'oneway' : 'decor';
            else if (elRole === 'slope_l') {
              const diagY = g.h - 1 - (g.w > 1 ? Math.round((tx * (g.h - 1)) / (g.w - 1)) : 0);
              cellRole = ty === diagY ? 'slope_l' : 'decor';
            } else if (elRole === 'slope_r') {
              const diagY = g.w > 1 ? Math.round((tx * (g.h - 1)) / (g.w - 1)) : 0;
              cellRole = ty === diagY ? 'slope_r' : 'decor';
            } else {
              cellRole = elRole;
            }
          }
          const fullKey = `${cellRole}:${key}`;
          seen.add(fullKey);
          itemSeen.add(fullKey);
        }
      }
    }
    if (g.uid) perItemUnique[g.uid] = itemSeen.size;
  }
  return {
    uniqueCount: seen.size,
    totalNonEmpty,
    maxSlots: MAX_ELEMENT_CHR_SLOTS,
    perItemUnique,
  };
}

export type ShiftFillMode = 0 | 1 | 2 | 3 | 'wrap';

/** Shift a 2D NES pixel grid (values 0..3) by (dx, dy) pixels.
 *  Exposed edges are filled with palette index 0..3 or wrapped around ('wrap'). */
export function shiftPixelGrid(
  pixels: number[][],
  dx: number,
  dy: number,
  fill: ShiftFillMode
): number[][] {
  const h = pixels.length;
  const w = pixels[0]?.length ?? 0;
  if (h === 0 || w === 0 || (dx === 0 && dy === 0)) return pixels.map((r) => [...r]);
  const out: number[][] = Array.from({ length: h }, () => new Array<number>(w).fill(0));
  for (let y = 0; y < h; y++) {
    const sy = y - dy;
    for (let x = 0; x < w; x++) {
      const sx = x - dx;
      if (fill === 'wrap') {
        const wy = ((sy % h) + h) % h;
        const wx = ((sx % w) + w) % w;
        out[y][x] = pixels[wy][wx] & 3;
      } else if (sy >= 0 && sy < h && sx >= 0 && sx < w) {
        out[y][x] = pixels[sy][sx] & 3;
      } else {
        out[y][x] = fill & 3;
      }
    }
  }
  return out;
}
