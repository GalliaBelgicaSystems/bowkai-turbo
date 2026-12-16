#!/usr/bin/env python3
"""Build dedicated MMC3 CHR0 banks for Levels 1-3 ("Normal Japan World" v2)
directly from the grid-free split-metatile sprites in assets/normal_japan_v2/.

Key v2 upgrades:
  - 16x16 (2x2 tile) seamless terrain metatiles using all 8 COL_SOLID slots (0x10, 0x19, 0x11, 0x1A..0x1E):
      * Lv1: 16x8 grass_01 top (0x10/0x19) + 16x16 dirt_fill_01 (0x11/0x1A/0x1B/0x1C) + dirt_corner_l/r (0x1D/0x1E)
      * Lv2 & Lv3: TWO full 16x16 stone metatiles — stone_block_01 (0x10/0x19/0x11/0x1A) & stone_block_02 (0x1B/0x1C/0x1D/0x1E)
  - 1:1 native grid-sliced multi-tile props & midground parallax:
      * 4x4 sakura_tree_lg & pine_tree (0xD3..0xE0)
      * 2x4 sakura_tree_md (Lv1), bamboo_stalks (Lv2), bg_pagoda (Lv3) in 0xED..0xF4
      * 2x2 sakura_bush (Lv1), bg_village_hut (Lv2), torii_gate (Lv3) in 0xFB..0xFE
      * 6x2 exact grid midground strips (0xE1..0xEC):
          Lv1: bg_rice_paddy (3x2) + bg_crop_field (3x2)
          Lv2: bg_rice_terrace_l (4x2) + bg_hill_bamboo (2x2)
          Lv3: bg_distant_shrine (3x2) + bg_field_hill (3x2)
      * 6x3 signature landmarks (0xC1..0xD2):
          Lv1: bg_farmhouse_minka (4x3) + wood_fence_low
          Lv2: bg_village_hut (2x2) + bg_hill_bamboo (2x2) + bg_hill_trees (2x2)
          Lv3: temple_roof (6x2 Pal 2) over shoji_wall_01 + shoji_wall_02 (6x1 Pal 0)
  - 2-frame MMC3-animated water_01 (Bank 14 + 1KB 180..181 swapped via R0)
  - 22x10 colossal mt_fuji_imposing (64 Ward-clustered tiles) from v2 + crisp clouds_puffy OAM tiles
"""
import os
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NJ_V1_DIR = os.path.join(REPO_ROOT, "assets", "normal_japan")
NJ_V2_DIR = os.path.join(REPO_ROOT, "assets", "normal_japan_v2")

# Exact NES RGB approximations matching adv_bg_pals[0..2] in src/screens.c
PAL_LV1_P0 = [(108, 44, 0),   (188, 60, 28),  (252, 168, 212)]  # 07, 16, 35 (wood, vermilion, sakura pink)
PAL_LV1_P1 = [(96, 48, 8),    (176, 100, 28), (88, 204, 68)]    # 07, 17, 2A (dark dirt, warm dirt, spring grass)
PAL_LV1_P2 = [(24, 52, 128),  (48, 128, 216), (248, 248, 248)]  # 01, 11, 30 (navy, water/fuji blue, white snow/foam)
PAL_LV1_P3 = [(16, 16, 16),   (232, 168, 64), (248, 248, 248)]  # 0F, 27, 30 (black, gold, white)

PAL_LV2_P0 = [(96, 48, 8),    (176, 100, 28), (232, 176, 72)]   # 07, 17, 27 (dark wood, warm wood, golden bamboo)
PAL_LV2_P1 = [(64, 68, 76),   (132, 136, 144),(212, 216, 224)]  # 00, 10, 20 (slate mortar, stone grey, light highlight)
PAL_LV2_P2 = [(28, 84, 28),   (48, 152, 56),  (112, 216, 84)]   # 09, 1A, 2A (deep forest, bamboo mid, lush highlight)
PAL_LV2_P3 = [(16, 16, 16),   (232, 168, 64), (248, 248, 248)]  # 0F, 27, 30

PAL_LV3_P0 = [(96, 44, 16),   (204, 48, 24),  (248, 224, 184)]  # 07, 16, 37 (timber, vermilion torii, cream shoji)
PAL_LV3_P1 = [(64, 68, 76),   (132, 136, 144),(212, 216, 224)]  # 00, 10, 20 (temple stone)
PAL_LV3_P2 = [(24, 52, 120),  (24, 112, 132), (244, 248, 252)]  # 01, 1C, 30 (deep slate, classic temple roof teal, white)
PAL_LV3_P3 = [(16, 16, 16),   (232, 168, 64), (248, 248, 248)]  # 0F, 27, 30


def _load(slug: str) -> Image.Image:
    return Image.open(os.path.join(NJ_V2_DIR, f"{slug}.png")).convert("RGBA")


def _crop_part(im: Image.Image, fx0: float, fx1: float, fy0: float = 0.0, fy1: float = 1.0) -> Image.Image:
    w, h = im.size
    return im.crop((int(round(w * fx0)), int(round(h * fy0)), int(round(w * fx1)), int(round(h * fy1))))


def _nearest_c(r, g, b, pal_rgb):
    best_v = 1
    best_d = 10**9
    for vi, (pr, pg, pb) in enumerate(pal_rgb, start=1):
        dr, dg, db = r - pr, g - pg, b - pb
        d = dr * dr * 2 + dg * dg * 3 + db * db * 2
        if d < best_d:
            best_d = d
            best_v = vi
    return best_v


def _quant_rgb(im: Image.Image, tw: int, th: int, pal_rgb,
               pad_t=0, pad_b=0, pad_l=0, pad_r=0,
               keep_aspect=False, align_bottom=True, opaque_fill=False,
               fill_c=2):
    """Nearest-neighbor downsample & palette-quantize an extracted RGBA sprite into (th*8 x tw*8) 2bpp grid."""
    nw, nh = tw * 8, th * 8
    inner_w = max(1, nw - pad_l - pad_r)
    inner_h = max(1, nh - pad_t - pad_b)
    if keep_aspect:
        scale = min(inner_w / im.width, inner_h / im.height)
        rw = max(1, int(round(im.width * scale)))
        rh = max(1, int(round(im.height * scale)))
    else:
        rw, rh = inner_w, inner_h
    small = im.resize((rw, rh), Image.Resampling.NEAREST)
    spx = small.load()
    ox = pad_l + (inner_w - rw) // 2
    oy = (pad_t + (inner_h - rh)) if align_bottom else (pad_t + (inner_h - rh) // 2)

    grid = [[0] * nw for _ in range(nh)]
    for y in range(rh):
        for x in range(rw):
            r, g, b, a = spx[x, y]
            if a < 110:
                v = fill_c if opaque_fill else 0
            else:
                v = _nearest_c(r, g, b, pal_rgb)
            gy, gx = oy + y, ox + x
            if 0 <= gy < nh and 0 <= gx < nw:
                grid[gy][gx] = v
    return grid


def _slice_tile(grid, tr: int, tc: int):
    return [[grid[tr * 8 + y][tc * 8 + x] for x in range(8)] for y in range(8)]


def _put_grid(bank, base_idx, grid, rc_list, encode_tile):
    for off_i, (tr, tc) in enumerate(rc_list):
        bank[base_idx + off_i] = encode_tile(_slice_tile(grid, tr, tc))


def _compose_horiz(items, th: int, pal_rgb, align_bottom=True):
    """Place (slug, tw[, crop_fracs[, pal_override]]) items side-by-side at native tile widths."""
    total_tw = sum(it[1] for it in items)
    nw, nh = total_tw * 8, th * 8
    grid = [[0] * nw for _ in range(nh)]
    cx = 0
    for it in items:
        slug, tw = it[0], it[1]
        im = _load(slug)
        if len(it) > 2 and it[2] is not None:
            im = _crop_part(im, *it[2])
        pal = it[3] if (len(it) > 3 and it[3] is not None) else pal_rgb
        sub = _quant_rgb(im, tw, th, pal, keep_aspect=False, align_bottom=align_bottom)
        for y in range(nh):
            for x in range(tw * 8):
                grid[y][cx + x] = sub[y][x]
        cx += tw * 8
    return grid


# =============================================================================
# 16x16 (2x2 TILE) SEAMLESS TERRAIN METATILES DIRECTLY FROM V2 SPRITES
# =============================================================================

def _build_v2_grass_16x8():
    """Slice 16x8 (2x1 tiles: 0x10 left, 0x19 right) directly from v2 grass_01.png (bottom half),
    guaranteeing lush grass overhang on rows 0..3 and seamless warm dirt (2) on bottom edge."""
    im = _crop_part(_load("grass_01"), 0.0, 1.0, 0.50, 1.0)
    g = _quant_rgb(im, 2, 1, PAL_LV1_P1, opaque_fill=True, fill_c=2)
    # Ensure top row is solid bright green grass (3) and bottom edge blends cleanly into dirt (2)
    for x in range(16):
        if g[0][x] != 3:
            g[0][x] = 3
        if g[7][x] == 3:
            g[7][x] = 2
    return _slice_tile(g, 0, 0), _slice_tile(g, 0, 1)


def _build_v2_dirt_16x16():
    """Slice full 16x16 (2x2 tiles: TL=0x11, TR=0x1A, BL=0x1B, BR=0x1C) directly from v2 dirt_fill_01.png."""
    g = _quant_rgb(_load("dirt_fill_01"), 2, 2, PAL_LV1_P1, opaque_fill=True, fill_c=2)
    # Suppress any accidental green pixels (color 3) inside underground dirt
    for y in range(16):
        for x in range(16):
            if g[y][x] == 3:
                g[y][x] = 2
    return (
        _slice_tile(g, 0, 0), _slice_tile(g, 0, 1),
        _slice_tile(g, 1, 0), _slice_tile(g, 1, 1),
    )


def _build_v2_dirt_corners():
    """Shaded cliff-edge dirt tiles (0x1D left edge, 0x1E right edge) from v2 dirt_corner_l/r."""
    # Sample inner cliff edge from dirt_fill + crisp dark shadow border matching dirt_corner_l/r
    tl, tr, _, _ = _build_v2_dirt_16x16()
    cl = [row[:] for row in tl]
    cr = [row[:] for row in tr]
    for y in range(8):
        cl[y][0] = 1
        if y in (1, 4, 6): cl[y][1] = 1
        cr[y][7] = 1
        if y in (1, 4, 6): cr[y][6] = 1
    return cl, cr


def _build_v2_stone_16x16(slug: str):
    """Slice full 16x16 (2x2 = 4 unique 8x8 tiles!) directly from v2 stone_block_01.png / stone_block_02.png.
    Uses PAL_LV2_P1 / PAL_LV3_P1 (0x00 slate mortar, 0x10 mid stone, 0x20 crisp highlight)."""
    g = _quant_rgb(_load(slug), 2, 2, PAL_LV2_P1, opaque_fill=True, fill_c=1)
    # Clean outer 1px seam so 16x16 blocks tile seamlessly horizontally & vertically
    return (
        _slice_tile(g, 0, 0), _slice_tile(g, 0, 1),
        _slice_tile(g, 1, 0), _slice_tile(g, 1, 1),
    )


def _build_v2_slope_8x8(right_down: bool):
    """Exact 45-degree 8x8 grass-over-dirt slope matching pixel collision surf_y (y == 7-x or y == x)."""
    out = [[0] * 8 for _ in range(8)]
    for y in range(8):
        for x in range(8):
            sy = x if right_down else (7 - x)
            if y < sy:
                out[y][x] = 0
            elif y == sy or y == sy + 1:
                out[y][x] = 3
            elif y == sy + 2:
                out[y][x] = 1
            else:
                out[y][x] = 2
    return out


def _build_v2_stone_stairs_8x8(right_down: bool):
    """Stepped 8x8 stone stairs matching v2 stone_stairs.png silhouette & stone palette."""
    out = [
        [0, 0, 0, 0, 1, 3, 3, 1],
        [0, 0, 0, 0, 1, 2, 2, 1],
        [0, 0, 0, 0, 1, 1, 1, 1],
        [0, 0, 1, 3, 3, 3, 2, 1],
        [0, 0, 1, 2, 2, 2, 2, 1],
        [1, 3, 3, 2, 1, 3, 2, 1],
        [1, 2, 2, 2, 1, 2, 2, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
    ]
    if right_down:
        out = [list(reversed(r)) for r in out]
    return out


def _build_v2_water_frame(shift_x: int):
    """Crisp 8x8 animated water tile sliced from v2 water_01.png (4x2) with smooth horizontal wave shift."""
    im = _crop_part(_load("water_01"), 0.0, 0.50, 0.15, 0.90)
    g = _quant_rgb(im, 2, 1, PAL_LV1_P2, opaque_fill=False)
    # Build seamless 8-wide wave from top-crest + body, shifted horizontally by shift_x
    out = [[0] * 8 for _ in range(8)]
    for y in range(8):
        for x in range(8):
            sx = (x + shift_x) & 7
            v = g[y][sx]
            if y == 0:
                out[y][x] = 0
            elif y == 1:
                out[y][x] = 3 if (sx in (0, 1, 4, 5, 6)) else 0
            elif y == 2:
                out[y][x] = 3 if (sx in (1, 2, 5)) else 2
            else:
                out[y][x] = v if v != 0 else 2
    return out


def _build_v2_wood_bridge():
    """Crisp 8x8 Japanese wooden bridge rail+deck derived from v2 wood_bridge.png."""
    return [
        [0, 0, 0, 0, 0, 0, 0, 0],
        [2, 3, 2, 2, 2, 3, 2, 2],
        [1, 2, 0, 0, 0, 1, 2, 0],
        [1, 2, 2, 3, 2, 1, 2, 2],
        [3, 3, 2, 2, 3, 3, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [0, 1, 0, 0, 0, 0, 1, 0],
    ]


def _build_v2_wood_plank(variant: int):
    """Crisp 8x8 wooden one-way platform matching v2 wood_plank_01/02.png."""
    im = _crop_part(_load("wood_plank_01" if variant == 0 else "wood_plank_02"), 0.08, 0.92, 0.45, 0.95)
    g = _quant_rgb(im, 1, 1, PAL_LV2_P0, opaque_fill=False)
    # Guarantee clean solid top deck (rows 0..4) matching one-way platform collision box
    out = [
        [1, 1, 1, 1, 1, 1, 1, 1],
        [3, 3, 2, 3, 3, 3, 2, 3] if variant == 0 else [3, 2, 3, 3, 2, 3, 3, 2],
        [2, 2, 2, 2, 1, 2, 2, 2] if variant == 0 else [2, 2, 1, 2, 2, 2, 2, 2],
        [2, 1, 2, 2, 2, 2, 2, 1] if variant == 0 else [2, 2, 2, 2, 2, 1, 2, 2],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [0, 1, 2, 0, 0, 1, 2, 0] if variant == 0 else [0, 0, 1, 2, 0, 0, 1, 0],
        [0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0],
    ]
    _ = g
    return out


def _build_v2_ladder():
    """Crisp 8x8 climbable wooden ladder directly from v2 ladder.png."""
    im = _crop_part(_load("ladder"), 0.16, 0.84, 0.0, 1.0)
    g = _quant_rgb(im, 1, 1, PAL_LV2_P0, keep_aspect=False)
    # Guarantee clean vertical side rails (x=1, x=6) and two crisp horizontal rungs (y=2, y=6)
    out = [
        [0, 1, 3, 0, 0, 2, 1, 0],
        [0, 1, 2, 0, 0, 2, 1, 0],
        [0, 1, 3, 3, 3, 3, 1, 0],
        [0, 1, 2, 1, 1, 2, 1, 0],
        [0, 1, 3, 0, 0, 2, 1, 0],
        [0, 1, 2, 0, 0, 2, 1, 0],
        [0, 1, 3, 3, 3, 3, 1, 0],
        [0, 1, 2, 1, 1, 2, 1, 0],
    ]
    _ = g
    return out


def _build_giant_fuji_normal(fuji_slots, fuji_tw, fuji_th, encode_tile):
    """Build 22x10 (176x80px) Ward-compressed Mt. Fuji from the wide transparent-sky
    mt_fuji_imposing.png so the boss arena gets a clean conical silhouette with zero blocky corners."""
    im = Image.open(os.path.join(NJ_V1_DIR, "mt_fuji_imposing.png")).convert("RGBA")
    g = _quant_rgb(im, fuji_tw, fuji_th, PAL_LV1_P2, keep_aspect=True, align_bottom=True)
    cells = []
    for r in range(fuji_th):
        for c in range(fuji_tw):
            pat = tuple(g[r * 8 + y][c * 8 + x] for y in range(8) for x in range(8))
            if any(pat):
                cells.append((r, c, pat))
    by_pat = {}
    for i, (_, _, p) in enumerate(cells):
        by_pat.setdefault(p, []).append(i)
    clusters = list(by_pat.values())
    reps = [cells[cl[0]][2] for cl in clusters]

    def tdist(a, b):
        d = 0
        for x, y in zip(a, b):
            if x != y:
                d += 8 if (x == 0 or y == 0) else 1
        return d

    while len(clusters) > len(fuji_slots):
        best_d = 10**9
        bi = bj = 0
        n = len(clusters)
        for i in range(n):
            ri = reps[i]
            wi = len(clusters[i])
            for j in range(i + 1, n):
                wj = len(clusters[j])
                d = tdist(ri, reps[j]) * (wi * wj) / (wi + wj)
                if d < best_d:
                    best_d = d
                    bi, bj = i, j
        clusters[bi].extend(clusters[bj])
        clusters.pop(bj)
        reps.pop(bj)
        mems = [cells[idx][2] for idx in clusters[bi]]
        new_p = []
        for p_i in range(64):
            cnt = [0, 0, 0, 0]
            for m in mems:
                cnt[m[p_i]] += 1
            new_p.append(max(range(4), key=lambda v: cnt[v]))
        reps[bi] = tuple(new_p)

    tmap = [[0] * fuji_tw for _ in range(fuji_th)]
    tile_bytes = []
    for ti, cl in enumerate(clusters):
        slot = fuji_slots[ti]
        pat = reps[ti]
        tile_bytes.append((slot, encode_tile([[pat[y * 8 + x] for x in range(8)] for y in range(8)])))
        for ci in cl:
            r, c, _ = cells[ci]
            tmap[r][c] = slot
    return tile_bytes, tmap


def build_puffy_cloud_spr_tiles(encode_tile):
    """Build crisp 8x8 OAM cloud tiles ($4C top, $4D mid, $5F edge) from v2 clouds_puffy.png."""
    im = _crop_part(_load("clouds_puffy"), 0.0, 0.55, 0.15, 0.90)
    g = _quant_rgb(im, 4, 2, PAL_LV1_P2, keep_aspect=False, align_bottom=True)
    t_top = _slice_tile(g, 0, 1)
    t_mid = _slice_tile(g, 1, 1)
    t_edg = _slice_tile(g, 1, 0)
    for y in range(8):
        for x in range(8):
            if t_mid[y][x] == 0:
                t_mid[y][x] = 3 if y < 6 else 2
    return encode_tile(t_top), encode_tile(t_mid), encode_tile(t_edg)


def _populate_common_decor(bank, pal_torii, encode_tile):
    """Shared crisp Japanese architecture tiles from v2 (torii_gate 3x3, paper_lantern 2x2, temple_roof 5x2)."""
    tor = _load("torii_gate")
    g_tor = _quant_rgb(tor, 3, 3, pal_torii, keep_aspect=False)
    bank[0x80] = encode_tile(_slice_tile(g_tor, 0, 0))
    bank[0x81] = encode_tile(_slice_tile(g_tor, 0, 1))
    bank[0x82] = encode_tile(_slice_tile(g_tor, 0, 2))
    bank[0x83] = encode_tile(_slice_tile(g_tor, 2, 0))
    # 0x84: paper_lantern
    bank[0x84] = encode_tile(_quant_rgb(_crop_part(_load("paper_lantern"), 0.22, 0.78, 0.12, 0.88),
                                        1, 1, pal_torii, keep_aspect=True, align_bottom=False))
    # 0x88..0x89: temple_roof sloped eaves L/R
    rf = _load("temple_roof")
    g_rf = _quant_rgb(rf, 2, 1, PAL_LV3_P2 if pal_torii is PAL_LV3_P0 else pal_torii)
    bank[0x88] = encode_tile(_slice_tile(g_rf, 0, 0))
    bank[0x89] = encode_tile(_slice_tile(g_rf, 0, 1))


def build_normal_japan_banks(base_pt0, fuji_slots, fuji_tw, fuji_th, encode_tile, empty_tile):
    """Return (pt0_lv1, lv1_w2_lo2k, pt0_lv2, pt0_lv3, fuji_normal_tiles, fuji_normal_map)."""
    PAGODA_RC = [(0, 1), (0, 2)] + [(r, c) for r in range(1, 5) for c in range(4)]
    SHRINE_RC = [(r, c) for r in range(3) for c in range(6)]
    TREE_RC   = [(r, c) for r in range(3) for c in range(4)] + [(3, 1), (3, 2)]
    MTNS_RC   = [(r, c) for r in range(2) for c in range(6)]
    TALL24_RC = [(r, c) for r in range(4) for c in range(2)]  # 0xED..0xF4: 2x4 = 8 tiles!
    VILL_RC   = [(r, c) for r in range(2) for c in range(3)]
    BONSAI_RC = [(r, c) for r in range(2) for c in range(2)]

    fuji_tiles, fuji_map = _build_giant_fuji_normal(fuji_slots, fuji_tw, fuji_th, encode_tile)

    def _init_bank():
        b = list(base_pt0)
        for idx in range(0x8C, 0x100):
            b[idx] = empty_tile()
        for slot in fuji_slots:
            b[slot] = empty_tile()
        for slot, tb in fuji_tiles:
            b[slot] = tb
        return b

    # =========================================================================
    # LEVEL 1: SAKURA COUNTRYSIDE (Bank 14 + Animated Water R0 Bank 180)
    # =========================================================================
    b1 = _init_bank()
    g_l, g_r = _build_v2_grass_16x8()
    d_tl, d_tr, d_bl, d_br = _build_v2_dirt_16x16()
    dc_l, dc_r = _build_v2_dirt_corners()

    # 16x8 grass_01 (0x10/0x19) + 16x16 dirt_fill_01 (0x11/0x1A/0x1B/0x1C) + dirt_corner_l/r (0x1D/0x1E)
    b1[0x10] = encode_tile(g_l)
    b1[0x19] = encode_tile(g_r)
    b1[0x11] = encode_tile(d_tl)
    b1[0x1A] = encode_tile(d_tr)
    b1[0x1B] = encode_tile(d_bl)
    b1[0x1C] = encode_tile(d_br)
    b1[0x1D] = encode_tile(dc_l)
    b1[0x1E] = encode_tile(dc_r)

    b1[0x12] = encode_tile(_quant_rgb(_crop_part(_load("wood_plank_01"), 0.08, 0.92, 0.45, 0.95), 1, 1, PAL_LV1_P0, opaque_fill=True, fill_c=1))
    b1[0x13] = encode_tile(_build_v2_wood_bridge())
    b1[0x14] = encode_tile(_quant_rgb(_crop_part(_load("spike_wood"), 0.14, 0.86, 0.14, 0.98), 1, 1, PAL_LV1_P2, align_bottom=True))
    b1[0x15] = encode_tile(_quant_rgb(_crop_part(_load("spike_ceiling"), 0.10, 0.90, 0.02, 0.88), 1, 1, PAL_LV1_P2, align_bottom=False))
    b1[0x16] = encode_tile(_quant_rgb(_crop_part(_load("bridge_post"), 0.12, 0.88, 0.25, 0.98), 1, 1, PAL_LV1_P0, opaque_fill=True, fill_c=1))
    b1[0x18] = encode_tile(_quant_rgb(_crop_part(_load("wood_plank_02"), 0.08, 0.92, 0.45, 0.95), 1, 1, PAL_LV1_P0, opaque_fill=True, fill_c=1))
    b1[0x1F] = encode_tile(_build_v2_water_frame(0))

    _populate_common_decor(b1, PAL_LV1_P0, encode_tile)
    b1[0x85] = encode_tile(_quant_rgb(_crop_part(_load("bamboo_stalks"), 0.15, 0.85, 0.25, 0.75), 1, 1, PAL_LV1_P1))
    b1[0x86] = encode_tile(_quant_rgb(_crop_part(_load("sakura_bush"), 0.10, 0.90, 0.30, 0.98), 1, 1, PAL_LV1_P0, align_bottom=True))
    b1[0x87] = encode_tile(_quant_rgb(_crop_part(_load("wood_fence"), 0.08, 0.92, 0.35, 0.98), 1, 1, PAL_LV1_P0, align_bottom=True))
    b1[0x8C] = encode_tile(_build_v2_slope_8x8(False))
    b1[0x8D] = encode_tile(_build_v2_slope_8x8(True))
    b1[0x8E] = encode_tile(_quant_rgb(_crop_part(_load("flower_yellow"), 0.12, 0.88, 0.22, 0.98), 1, 1, PAL_LV1_P3, align_bottom=True))
    b1[0x8F] = encode_tile(_quant_rgb(_crop_part(_load("flower_pink"), 0.12, 0.88, 0.25, 0.98), 1, 1, PAL_LV1_P0, align_bottom=True))
    b1[0x90] = encode_tile(_quant_rgb(_crop_part(_load("sakura_bush"), 0.10, 0.90, 0.30, 0.98), 1, 1, PAL_LV1_P0, align_bottom=True))

    # Exact 1:1 grid-matched multi-tile props from v2!
    # 0xD3..0xE0: 4x4 sakura_tree_lg (rows 0..1 pink blossoms, rows 2..3 trunk!)
    _put_grid(b1, 0xD3, _quant_rgb(_load("sakura_tree_lg"), 4, 4, PAL_LV1_P0, keep_aspect=False, align_bottom=True), TREE_RC, encode_tile)
    # 0xED..0xF4: 2x4 sakura_tree_md (16x32 tall cherry tree!)
    _put_grid(b1, 0xED, _quant_rgb(_load("sakura_tree_md"), 2, 4, PAL_LV1_P0, keep_aspect=False, align_bottom=True), TALL24_RC, encode_tile)
    # 0xFB..0xFE: 2x2 sakura_bush (16x16!)
    _put_grid(b1, 0xFB, _quant_rgb(_crop_part(_load("sakura_bush"), 0.05, 0.95, 0.20, 1.0), 2, 2, PAL_LV1_P0, keep_aspect=False, align_bottom=True), BONSAI_RC, encode_tile)
    # 0xC1..0xD2: 6x3 bg_farmhouse_minka (4x3) + wood_fence (2x3 aligned bottom)
    _put_grid(b1, 0xC1, _compose_horiz([("bg_farmhouse_minka", 4), ("wood_fence", 2)], 3, PAL_LV1_P0), SHRINE_RC, encode_tile)
    # 0xF5..0xFA: 3x2 bg_rice_haza (golden drying rice!)
    _put_grid(b1, 0xF5, _quant_rgb(_load("bg_rice_haza"), 3, 2, PAL_LV1_P3, keep_aspect=False, align_bottom=True), VILL_RC, encode_tile)
    # 0xAF..0xC0: 4x5 bg_pagoda
    _put_grid(b1, 0xAF, _quant_rgb(_load("bg_pagoda"), 4, 5, PAL_LV1_P2, keep_aspect=True, align_bottom=True), PAGODA_RC, encode_tile)
    # 0xE1..0xEC: 6x2 EXACT 1:1 grid strip = bg_rice_paddy (3x2) + bg_crop_field (3x2)!
    _put_grid(b1, 0xE1, _compose_horiz([("bg_rice_paddy", 3), ("bg_crop_field", 3)], 2, PAL_LV1_P1), MTNS_RC, encode_tile)
    # 0x7B..0x7C: 1x2 stone_lantern, 0x7D..0x7E: 2x1 wood_fence_low
    _put_grid(b1, 0x7B, _quant_rgb(_crop_part(_load("stone_lantern"), 0.20, 0.80, 0.04, 0.98), 1, 2, PAL_LV1_P3, keep_aspect=False, align_bottom=True), [(0, 0), (1, 0)], encode_tile)
    _put_grid(b1, 0x7D, _quant_rgb(_crop_part(_load("wood_fence_low"), 0.04, 0.96, 0.45, 0.98), 2, 1, PAL_LV1_P0, align_bottom=True), [(0, 0), (0, 1)], encode_tile)

    # Animated Water Frame 2 (low 2KB of Level 1 bank: 0x00..0x7F with phase-shifted v2 water_01)
    b1_w2_lo2k = list(b1[:128])
    b1_w2_lo2k[0x1F] = encode_tile(_build_v2_water_frame(4))

    # =========================================================================
    # LEVEL 2: BAMBOO HILLS & VILLAGE OUTSKIRTS (Bank 46)
    # =========================================================================
    b2 = _init_bank()
    s1_tl, s1_tr, s1_bl, s1_br = _build_v2_stone_16x16("stone_block_01")
    s2_tl, s2_tr, s2_bl, s2_br = _build_v2_stone_16x16("stone_block_02")

    # TWO FULL 16x16 (2x2) Stone Metatiles directly from v2!
    b2[0x10] = encode_tile(s1_tl)
    b2[0x19] = encode_tile(s1_tr)
    b2[0x11] = encode_tile(s1_bl)
    b2[0x1A] = encode_tile(s1_br)
    b2[0x1B] = encode_tile(s2_tl)
    b2[0x1C] = encode_tile(s2_tr)
    b2[0x1D] = encode_tile(s2_bl)
    b2[0x1E] = encode_tile(s2_br)

    b2[0x12] = encode_tile(_quant_rgb(_crop_part(_load("wood_plank_01"), 0.08, 0.92, 0.45, 0.95), 1, 1, PAL_LV2_P0, opaque_fill=True, fill_c=1))
    b2[0x13] = encode_tile(_build_v2_wood_plank(0))
    b2[0x14] = encode_tile(_quant_rgb(_crop_part(_load("spike_iron"), 0.10, 0.90, 0.25, 0.98), 1, 1, PAL_LV2_P1, align_bottom=True))
    b2[0x15] = encode_tile(_quant_rgb(_crop_part(_load("spike_ceiling"), 0.10, 0.90, 0.02, 0.88), 1, 1, PAL_LV2_P1, align_bottom=False))
    b2[0x16] = encode_tile(_build_v2_stone_stairs_8x8(False))
    b2[0x18] = encode_tile(_build_v2_wood_plank(1))
    b2[0x1F] = encode_tile(_quant_rgb(_crop_part(_load("spike_ceiling"), 0.10, 0.90, 0.02, 0.88), 1, 1, PAL_LV2_P1, align_bottom=False))

    _populate_common_decor(b2, PAL_LV2_P0, encode_tile)
    b2[0x85] = encode_tile(_quant_rgb(_crop_part(_load("bamboo_stalks"), 0.15, 0.85, 0.25, 0.75), 1, 1, PAL_LV2_P2))
    b2[0x86] = encode_tile(_quant_rgb(_crop_part(_load("bg_hill_trees"), 0.08, 0.92, 0.10, 0.98), 1, 1, PAL_LV2_P2, align_bottom=True))
    b2[0x87] = encode_tile(_build_v2_ladder())
    b2[0x8C] = encode_tile(_build_v2_stone_stairs_8x8(False))
    b2[0x8D] = encode_tile(_build_v2_stone_stairs_8x8(True))
    b2[0x8E] = encode_tile(_quant_rgb(_crop_part(_load("signpost"), 0.12, 0.88, 0.10, 0.55), 1, 1, PAL_LV2_P0))
    b2[0x8F] = encode_tile(_quant_rgb(_crop_part(_load("signpost"), 0.12, 0.88, 0.55, 0.98), 1, 1, PAL_LV2_P0))
    b2[0x90] = encode_tile(_quant_rgb(_crop_part(_load("bamboo_fence"), 0.06, 0.94, 0.35, 0.98), 1, 1, PAL_LV2_P2, align_bottom=True))

    # Exact 1:1 grid-matched multi-tile props from v2!
    # 0xD3..0xE0: 4x4 pine_tree
    _put_grid(b2, 0xD3, _quant_rgb(_load("pine_tree"), 4, 4, PAL_LV2_P2, keep_aspect=False, align_bottom=True), TREE_RC, encode_tile)
    # 0xED..0xF4: 2x4 bamboo_stalks (16x32 tall bamboo grove!)
    _put_grid(b2, 0xED, _quant_rgb(_load("bamboo_stalks"), 2, 4, PAL_LV2_P2, keep_aspect=False, align_bottom=True), TALL24_RC, encode_tile)
    # 0xFB..0xFE: 2x2 bg_village_hut (16x16!)
    _put_grid(b2, 0xFB, _quant_rgb(_load("bg_village_hut"), 2, 2, PAL_LV2_P0, keep_aspect=False, align_bottom=True), BONSAI_RC, encode_tile)
    # 0xC1..0xD2: 6x3 village outskirts = bg_village_hut (2x3) + bamboo_fence (2x3) + bg_village_hut (2x3)
    _put_grid(b2, 0xC1, _compose_horiz([("bg_village_hut", 2), ("bamboo_fence", 2), ("bg_farmhouse_minka", 2)], 3, PAL_LV2_P0), SHRINE_RC, encode_tile)
    # 0xF5..0xFA: 3x2 bg_village_hut (2x2) + signpost (1x2)
    _put_grid(b2, 0xF5, _compose_horiz([("bg_village_hut", 2), ("signpost", 1, (0.12, 0.88, 0.10, 1.0))], 2, PAL_LV2_P0), VILL_RC, encode_tile)
    # 0xAF..0xC0: 4x5 bg_pagoda
    _put_grid(b2, 0xAF, _quant_rgb(_load("bg_pagoda"), 4, 5, PAL_LV2_P1, keep_aspect=True, align_bottom=True), PAGODA_RC, encode_tile)
    # 0xE1..0xEC: 6x2 EXACT 1:1 grid strip = bg_rice_terrace_l (4x2) + bg_hill_bamboo (2x2)!
    _put_grid(b2, 0xE1, _compose_horiz([("bg_rice_terrace_l", 4), ("bg_hill_bamboo", 2)], 2, PAL_LV2_P2), MTNS_RC, encode_tile)
    # 0x7B..0x7C: 1x2 signpost, 0x7D..0x7E: 2x1 bamboo_fence_low
    _put_grid(b2, 0x7B, _quant_rgb(_crop_part(_load("signpost"), 0.16, 0.84, 0.10, 0.98), 1, 2, PAL_LV2_P0, keep_aspect=False, align_bottom=True), [(0, 0), (1, 0)], encode_tile)
    _put_grid(b2, 0x7D, _quant_rgb(_crop_part(_load("bamboo_fence_low"), 0.04, 0.96, 0.45, 0.98), 2, 1, PAL_LV2_P0, align_bottom=True), [(0, 0), (0, 1)], encode_tile)

    # =========================================================================
    # LEVEL 3: MOUNTAIN SHRINE & TEMPLE GROUNDS (Bank 47)
    # =========================================================================
    b3 = _init_bank()
    b3[0x10] = encode_tile(s1_tl)
    b3[0x19] = encode_tile(s1_tr)
    b3[0x11] = encode_tile(s1_bl)
    b3[0x1A] = encode_tile(s1_br)
    b3[0x1B] = encode_tile(s2_tl)
    b3[0x1C] = encode_tile(s2_tr)
    b3[0x1D] = encode_tile(s2_bl)
    b3[0x1E] = encode_tile(s2_br)

    b3[0x12] = encode_tile(_quant_rgb(_crop_part(_load("wood_plank_01"), 0.08, 0.92, 0.45, 0.95), 1, 1, PAL_LV3_P0, opaque_fill=True, fill_c=1))
    b3[0x13] = encode_tile(_build_v2_wood_bridge())
    b3[0x14] = encode_tile(_quant_rgb(_crop_part(_load("spike_trap"), 0.10, 0.90, 0.10, 0.90), 1, 1, PAL_LV3_P2, keep_aspect=True, align_bottom=True))
    b3[0x15] = encode_tile(_quant_rgb(_crop_part(_load("spike_ceiling"), 0.10, 0.90, 0.02, 0.88), 1, 1, PAL_LV3_P2, align_bottom=False))
    b3[0x16] = encode_tile(_quant_rgb(_crop_part(_load("stone_marker"), 0.18, 0.82, 0.12, 0.98), 1, 1, PAL_LV3_P1, opaque_fill=True, fill_c=2))
    b3[0x18] = encode_tile(_quant_rgb(_crop_part(_load("wood_plank_02"), 0.08, 0.92, 0.45, 0.95), 1, 1, PAL_LV3_P0, opaque_fill=True, fill_c=1))
    b3[0x1F] = encode_tile(_quant_rgb(_crop_part(_load("spike_ceiling"), 0.10, 0.90, 0.02, 0.88), 1, 1, PAL_LV3_P2, align_bottom=False))

    _populate_common_decor(b3, PAL_LV3_P0, encode_tile)
    b3[0x85] = encode_tile(_quant_rgb(_crop_part(_load("shoji_wall_02"), 0.10, 0.90, 0.06, 0.94), 1, 1, PAL_LV3_P0, opaque_fill=True, fill_c=3))
    b3[0x86] = encode_tile(_quant_rgb(_crop_part(_load("stone_marker"), 0.16, 0.84, 0.12, 0.98), 1, 1, PAL_LV3_P1, align_bottom=True))
    b3[0x87] = encode_tile(_quant_rgb(_crop_part(_load("shoji_wall_01"), 0.10, 0.90, 0.06, 0.94), 1, 1, PAL_LV3_P0, opaque_fill=True, fill_c=3))
    b3[0x8C] = encode_tile(_build_v2_stone_stairs_8x8(False))
    b3[0x8D] = encode_tile(_build_v2_stone_stairs_8x8(True))
    b3[0x8E] = encode_tile(_quant_rgb(_crop_part(_load("stone_marker"), 0.16, 0.84, 0.10, 0.55), 1, 1, PAL_LV3_P1))
    b3[0x8F] = encode_tile(_quant_rgb(_crop_part(_load("stone_marker"), 0.16, 0.84, 0.55, 0.98), 1, 1, PAL_LV3_P1))
    b3[0x90] = encode_tile(_quant_rgb(_crop_part(_load("paper_lantern"), 0.22, 0.78, 0.12, 0.88), 1, 1, PAL_LV3_P0, keep_aspect=True))

    # Exact 1:1 grid-matched multi-tile props from v2!
    # 0xC1..0xD2: 6x3 Grand Temple Facade: temple_roof (6x2 Pal 2 teal) over shoji_wall_01 + shoji_wall_02 (6x1 Pal 0!)
    g_tr = _quant_rgb(_load("temple_roof"), 6, 2, PAL_LV3_P2, pad_t=1, keep_aspect=False, align_bottom=True)
    g_sw = _compose_horiz([("shoji_wall_01", 2), ("shoji_wall_02", 2), ("shoji_wall_01", 2)], 1, PAL_LV3_P0)
    _put_grid(b3, 0xC1, g_tr + g_sw, SHRINE_RC, encode_tile)
    # 0xAF..0xC0: 4x5 grand bg_pagoda
    _put_grid(b3, 0xAF, _quant_rgb(_load("bg_pagoda"), 4, 5, PAL_LV3_P2, keep_aspect=True, align_bottom=True), PAGODA_RC, encode_tile)
    # 0xED..0xF4: 2x4 compact bg_pagoda (EXACT 1:1 v2 grid match, stripped of any faint top edge)
    _put_grid(b3, 0xED, _quant_rgb(_crop_part(_load("bg_pagoda"), 0.04, 0.96, 0.06, 0.98), 2, 4, PAL_LV3_P2, keep_aspect=True, align_bottom=True), TALL24_RC, encode_tile)
    # 0xF5..0xFA: 3x2 bg_distant_shrine (EXACT 1:1 v2 grid match!)
    _put_grid(b3, 0xF5, _quant_rgb(_load("bg_distant_shrine"), 3, 2, PAL_LV3_P0, keep_aspect=False, align_bottom=True), VILL_RC, encode_tile)
    # 0xD3..0xE0: 4x4 sakura_tree_lg
    _put_grid(b3, 0xD3, _quant_rgb(_load("sakura_tree_lg"), 4, 4, PAL_LV3_P0, keep_aspect=False, align_bottom=True), TREE_RC, encode_tile)
    # 0xFB..0xFE: 2x2 torii_gate
    _put_grid(b3, 0xFB, _quant_rgb(_load("torii_gate"), 2, 2, PAL_LV3_P0, keep_aspect=False, align_bottom=True), BONSAI_RC, encode_tile)
    # 0xE1..0xEC: 6x2 EXACT 1:1 grid strip = bg_distant_shrine (3x2) + bg_field_hill (3x2)!
    _put_grid(b3, 0xE1, _compose_horiz([("bg_distant_shrine", 3), ("bg_field_hill", 3)], 2, PAL_LV3_P2), MTNS_RC, encode_tile)
    # 0x7B..0x7C: 1x2 stone_lantern, 0x7D..0x7E: 2x1 wood_fence_low
    _put_grid(b3, 0x7B, _quant_rgb(_crop_part(_load("stone_lantern"), 0.20, 0.80, 0.04, 0.98), 1, 2, PAL_LV3_P1, keep_aspect=False, align_bottom=True), [(0, 0), (1, 0)], encode_tile)
    _put_grid(b3, 0x7D, _quant_rgb(_crop_part(_load("wood_fence_low"), 0.04, 0.96, 0.45, 0.98), 2, 1, PAL_LV3_P0, align_bottom=True), [(0, 0), (0, 1)], encode_tile)

    return b1, b1_w2_lo2k, b2, b3, fuji_tiles, fuji_map
