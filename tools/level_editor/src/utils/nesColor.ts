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

/**
 * Compute an optimal 4-entry index remap [0, m1, m2, m3] mapping localPal4 -> targetPal4.
 * Uses minimum-cost permutation over {1,2,3} if all 3 local colors are distinct,
 * otherwise greedy nearest so dark/mid/light separation is preserved!
 */
export function computeIndexRemap(localPal4: string[], targetPal4: string[]): [number, number, number, number] {
  const src = localPal4.map(nesHexToRgbTuple);
  const dst = targetPal4.map(nesHexToRgbTuple);

  // Check best greedy nearest vs best 1-to-1 permutation; prefer permutation unless greedy is dramatically closer
  const perms: Array<[number, number, number]> = [
    [1, 2, 3], [1, 3, 2], [2, 1, 3], [2, 3, 1], [3, 1, 2], [3, 2, 1],
  ];
  let bestPerm: [number, number, number] = [1, 2, 3];
  let bestPermCost = Infinity;
  for (const p of perms) {
    const cost =
      colorDistSq(src[1], dst[p[0]]) +
      colorDistSq(src[2], dst[p[1]]) +
      colorDistSq(src[3], dst[p[2]]);
    if (cost < bestPermCost) {
      bestPermCost = cost;
      bestPerm = p;
    }
  }

  const greedy: [number, number, number] = [1, 2, 3];
  let greedyCost = 0;
  for (let i = 1; i <= 3; i++) {
    let bk = 1;
    let bd = Infinity;
    for (let k = 1; k <= 3; k++) {
      const dist = colorDistSq(src[i], dst[k]);
      if (dist < bd) {
        bd = dist;
        bk = k;
      }
    }
    greedy[i - 1] = bk;
    greedyCost += bd;
  }

  // Prefer bijective permutation when it's within 1.45x of greedy (keeps 3 shades crisp instead of collapsing to 2)
  const chosen = bestPermCost <= greedyCost * 1.45 ? bestPerm : greedy;
  return [0, chosen[0], chosen[1], chosen[2]];
}

export function remapPixels(
  pixels: number[][],
  localPal4: string[],
  targetPal4: string[]
): number[][] {
  const map = computeIndexRemap(localPal4, targetPal4);
  if (map[1] === 1 && map[2] === 2 && map[3] === 3) return pixels;
  return pixels.map((row) => row.map((v) => map[v & 3]));
}

export function elementPaletteError(localPal4: string[], targetPal4: string[]): number {
  const map = computeIndexRemap(localPal4, targetPal4);
  const src = localPal4.map(nesHexToRgbTuple);
  const dst = targetPal4.map(nesHexToRgbTuple);
  return (
    colorDistSq(src[1], dst[map[1]]) +
    colorDistSq(src[2], dst[map[2]]) +
    colorDistSq(src[3], dst[map[3]])
  );
}

/**
 * Consolidate all kept elements' per-element Step-2 palettes into a strict NES-compliant
 * 4-subpalette theme (shared universal sky color 0 + 4 subpalettes x 3 colors),
 * and assign each element its best-matching subpalette index (0..3).
 */
export function consolidateGlobalPalettes(
  elements: Array<{ uid: string; localPal: string[]; pixels: number[][] }>,
  skyHex: string
): { palettes: string[][]; assignments: Record<string, 0 | 1 | 2 | 3> } {
  const defaultPals: string[][] = [
    [skyHex, '0x07', '0x16', '0x37'],
    [skyHex, '0x0A', '0x19', '0x20'],
    [skyHex, '0x01', '0x11', '0x30'],
    [skyHex, '0x0F', '0x27', '0x30'],
  ];

  if (elements.length === 0) {
    return { palettes: defaultPals, assignments: {} };
  }

  // Sort each element's 3 colors dark->light into a 9D RGB vector
  const vecs = elements.map((el) => {
    const sorted = [el.localPal[1], el.localPal[2], el.localPal[3]]
      .map((h) => ({ h, rgb: nesHexToRgbTuple(h) }))
      .sort((a, b) => rgbLuma(a.rgb) - rgbLuma(b.rgb));
    return {
      uid: el.uid,
      localPal: [skyHex, sorted[0].h, sorted[1].h, sorted[2].h],
      c: [sorted[0].rgb, sorted[1].rgb, sorted[2].rgb] as [RgbTuple, RgbTuple, RgbTuple],
    };
  });

  const vecDist = (a: [RgbTuple, RgbTuple, RgbTuple], b: [RgbTuple, RgbTuple, RgbTuple]) =>
    colorDistSq(a[0], b[0]) + colorDistSq(a[1], b[1]) + colorDistSq(a[2], b[2]);

  // Farthest-point seeding for up to 4 distinct subpalettes
  const centroids: Array<[RgbTuple, RgbTuple, RgbTuple]> = [
    [{ ...vecs[0].c[0] }, { ...vecs[0].c[1] }, { ...vecs[0].c[2] }],
  ];
  while (centroids.length < Math.min(4, vecs.length)) {
    let bestIdx = 0;
    let bestMinD = -1;
    for (let i = 0; i < vecs.length; i++) {
      let minD = Infinity;
      for (const ct of centroids) {
        const d = vecDist(vecs[i].c, ct);
        if (d < minD) minD = d;
      }
      if (minD > bestMinD) {
        bestMinD = minD;
        bestIdx = i;
      }
    }
    if (bestMinD <= 1) break;
    centroids.push([
      { ...vecs[bestIdx].c[0] },
      { ...vecs[bestIdx].c[1] },
      { ...vecs[bestIdx].c[2] },
    ]);
  }

  // Fill remaining slots with sensible defaults if < 4 distinct groups
  const kCount = centroids.length;
  for (let iter = 0; iter < 10; iter++) {
    const groups: Array<Array<[RgbTuple, RgbTuple, RgbTuple]>> = Array.from({ length: kCount }, () => []);
    for (const v of vecs) {
      let bk = 0;
      let bd = Infinity;
      for (let k = 0; k < kCount; k++) {
        const d = vecDist(v.c, centroids[k]);
        if (d < bd) {
          bd = d;
          bk = k;
        }
      }
      groups[bk].push(v.c);
    }
    for (let k = 0; k < kCount; k++) {
      if (groups[k].length === 0) continue;
      for (let s = 0; s < 3; s++) {
        let sr = 0, sg = 0, sb = 0;
        for (const g of groups[k]) {
          sr += g[s].r;
          sg += g[s].g;
          sb += g[s].b;
        }
        centroids[k][s] = {
          r: sr / groups[k].length,
          g: sg / groups[k].length,
          b: sb / groups[k].length,
        };
      }
    }
  }

  const palettes: string[][] = [];
  for (let k = 0; k < 4; k++) {
    if (k < centroids.length) {
      const used = new Set<string>([skyHex.toUpperCase()]);
      const cols: string[] = [];
      for (let s = 0; s < 3; s++) {
        const h = nearestNesHex(centroids[k][s], used);
        used.add(h.toUpperCase());
        cols.push(h);
      }
      cols.sort((a, b) => rgbLuma(nesHexToRgbTuple(a)) - rgbLuma(nesHexToRgbTuple(b)));
      palettes.push([skyHex, cols[0], cols[1], cols[2]]);
    } else {
      palettes.push([...defaultPals[k]]);
    }
  }

  // Assign each element to its closest global subpalette (0..3)
  const assignments: Record<string, 0 | 1 | 2 | 3> = {};
  for (const el of elements) {
    let bestP: 0 | 1 | 2 | 3 = 0;
    let bestErr = Infinity;
    for (let p = 0; p < 4; p++) {
      const err = elementPaletteError(el.localPal, palettes[p]);
      if (err < bestErr) {
        bestErr = err;
        bestP = p as 0 | 1 | 2 | 3;
      }
    }
    assignments[el.uid] = bestP;
  }

  return { palettes, assignments };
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
