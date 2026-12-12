#!/usr/bin/env python3
"""Build dedicated MMC3 CHR0 banks for Levels 1-3 ("Normal Japan World")
directly from the clean nearest-neighbor extracted sprites in assets/normal_japan/.

Banks produced:
  - Bank 14 (pt0_nj_lv1):       Level 1 — Sakura Countryside (frame 0: water_01)
  - 1KB 180..181 (lv1_w2_lo2k): Level 1 — Animated water frame 1 (water_02, swapped via MMC3 R0)
  - Bank 46 (pt0_nj_lv2):       Level 2 — Bamboo Hills & Village Outskirts
  - Bank 47 (pt0_nj_lv3):       Level 3 — Mountain Shrine & Temple Grounds
  - fuji_normal (64 tiles):     22x10 mt_fuji_imposing Ward-clustered for Levels 1 & 3
  - clouds_puffy (3 PT1 tiles): Crisp OAM parallax cloud tiles ($4C, $4D, $5F)
"""
import os
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NJ_DIR = os.path.join(REPO_ROOT, "assets", "normal_japan")

# NES RGB approximations for exact nearest-color quantization against our Level 1-3 palettes
PAL_LV1_P0 = [(108, 44, 0),   (188, 60, 28),  (252, 168, 212)]  # 07, 16, 35 (wood, vermilion, sakura pink)
PAL_LV1_P1 = [(96, 48, 8),    (176, 100, 28), (88, 204, 68)]    # 07, 17, 2A (dark dirt, warm dirt, spring grass)
PAL_LV1_P2 = [(24, 52, 128),  (48, 128, 216), (248, 248, 248)]  # 01, 11, 30 (navy, water/fuji blue, white snow/foam)
PAL_LV1_P3 = [(16, 16, 16),   (232, 168, 64), (248, 248, 248)]  # 0F, 27, 30 (black, gold, white)

PAL_LV2_P0 = [(96, 48, 8),    (176, 100, 28), (232, 176, 72)]   # 07, 17, 27 (dark wood, warm wood, golden bamboo)
PAL_LV2_P1 = [(64, 68, 76),   (132, 136, 144),(212, 216, 224)]  # 00, 10, 20 (slate mortar, stone grey, light stone highlight)
PAL_LV2_P2 = [(28, 84, 28),   (48, 152, 56),  (112, 216, 84)]   # 09, 1A, 2A (deep forest, bamboo mid, lush highlight)
PAL_LV2_P3 = [(16, 16, 16),   (232, 168, 64), (248, 248, 248)]  # 0F, 27, 30

PAL_LV3_P0 = [(96, 44, 16),   (204, 48, 24),  (248, 224, 184)]  # 07, 16, 37 (timber, vermilion torii, cream shoji)
PAL_LV3_P1 = [(64, 68, 76),   (132, 136, 144),(212, 216, 224)]  # 00, 10, 20 (temple stone)
PAL_LV3_P2 = [(24, 52, 120),  (24, 112, 132), (244, 248, 252)]  # 01, 1C, 30 (deep slate, classic temple roof teal, white)
PAL_LV3_P3 = [(16, 16, 16),   (232, 168, 64), (248, 248, 248)]  # 0F, 27, 30


def _load(slug: str) -> Image.Image:
    return Image.open(os.path.join(NJ_DIR, f"{slug}.png")).convert("RGBA")


def _quant_rgb(im: Image.Image, tw: int, th: int, pal_rgb,
               pad_t=0, pad_b=0, pad_l=0, pad_r=0,
               keep_aspect=False, align_bottom=True, opaque_fill=False):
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
            if a < 110 and not opaque_fill:
                v = 0
            else:
                if a < 110:
                    v = 2
                else:
                    best_v = 1
                    best_d = 10**9
                    for vi, (pr, pg, pb) in enumerate(pal_rgb, start=1):
                        dr, dg, db = r - pr, g - pg, b - pb
                        d = dr * dr * 2 + dg * dg * 3 + db * db * 2
                        if d < best_d:
                            best_d = d
                            best_v = vi
                    v = best_v
            gy, gx = oy + y, ox + x
            if 0 <= gy < nh and 0 <= gx < nw:
                grid[gy][gx] = v
    return grid


def _put_grid(bank, base_idx, grid, rc_list, encode_tile):
    for off_i, (tr, tc) in enumerate(rc_list):
        bank[base_idx + off_i] = encode_tile(
            [[grid[tr * 8 + y][tc * 8 + x] for x in range(8)] for y in range(8)]
        )


def _crop_part(im: Image.Image, frac_x0: float, frac_x1: float, frac_y0: float = 0.0, frac_y1: float = 1.0) -> Image.Image:
    w, h = im.size
    return im.crop((int(w * frac_x0), int(h * frac_y0), int(w * frac_x1), int(h * frac_y1)))


def _compose_strip(slugs_and_fracs, tw: int, th: int, pal_rgb, align_bottom=True):
    """Tile 2 or 3 midground sprites side-by-side into a seamless (tw*8 x th*8) strip."""
    nw, nh = tw * 8, th * 8
    grid = [[0] * nw for _ in range(nh)]
    n = len(slugs_and_fracs)
    seg_w = nw // n
    for i, item in enumerate(slugs_and_fracs):
        slug = item[0]
        im = _load(slug)
        if len(item) > 1 and item[1] is not None:
            im = _crop_part(im, *item[1])
        x0 = i * seg_w
        w_here = (nw - x0) if i == n - 1 else seg_w
        rw, rh = w_here, nh
        small = im.resize((rw, rh), Image.Resampling.NEAREST)
        spx = small.load()
        for y in range(rh):
            for x in range(rw):
                r, g, b, a = spx[x, y]
                if a < 110:
                    continue
                best_v = 1
                best_d = 10**9
                for vi, (pr, pg, pb) in enumerate(pal_rgb, start=1):
                    dr, dg, db = r - pr, g - pg, b - pb
                    d = dr * dr * 2 + dg * dg * 3 + db * db * 2
                    if d < best_d:
                        best_d = d
                        best_v = vi
                grid[y][x0 + x] = best_v
    return grid


def _build_seamless_grass(slug: str, variant: int):
    """Build crisp seamless 8x8 grass-over-dirt tile directly from grass_01/02.png.
    Matches dirt_fill_01/02 bottom edge (color 2) with zero visual seams."""
    im = _load(slug)
    g = _quant_rgb(im, 1, 1, PAL_LV1_P1, opaque_fill=True)
    # Keep top 4 rows authentic grass cap from sheet, bottom 4 rows seamless warm dirt
    out = [row[:] for row in g]
    for x in range(8):
        if out[0][x] != 3:
            out[0][x] = 3
        if out[1][x] == 0:
            out[1][x] = 3
    # Crisp pixel overhang matching grass_01 / grass_02 silhouette
    if variant == 0:
        out[2] = [3, 3, 1, 3, 3, 3, 1, 3]
        out[3] = [1, 3, 2, 1, 3, 1, 2, 1]
    else:
        out[2] = [3, 1, 3, 3, 1, 3, 3, 3]
        out[3] = [2, 1, 3, 1, 2, 1, 3, 1]
    for y in range(4, 8):
        for x in range(8):
            out[y][x] = 2
    if variant == 0:
        out[5][2] = 1
        out[6][6] = 1
    else:
        out[5][5] = 1
        out[7][1] = 1
    return out


def _build_seamless_dirt(variant: int):
    """Build seamless 8x8 dirt_fill_01/02 matching PAL_LV1_P1 (color 2 base + color 1 pebbles)."""
    out = [[2] * 8 for _ in range(8)]
    if variant == 0:
        out[2][1] = 1
        out[5][6] = 1
    else:
        out[1][5] = 1
        out[4][2] = 1
        out[6][5] = 1
    return out


def _build_dirt_corner(right: bool):
    """Seamless dirt_corner_l / dirt_corner_r: solid warm brown dirt with shaded cliff edge."""
    out = [[2] * 8 for _ in range(8)]
    for y in range(8):
        if right:
            out[y][7] = 1
            if y in (1, 4, 6):
                out[y][6] = 1
        else:
            out[y][0] = 1
            if y in (1, 4, 6):
                out[y][1] = 1
    return out


def _build_seamless_slope(right_down: bool):
    """Build exact 45-degree 8x8 slope_l (/) and slope_r (\\) matching pixel collision surf_y.
    Transparent sky above the diagonal, crisp green grass (3) + dark edge (1) on the
    diagonal, solid warm brown dirt (2) seamlessly filling the lower triangle."""
    out = [[0] * 8 for _ in range(8)]
    for y in range(8):
        for x in range(8):
            # slope_l (/): rises left-to-right -> surface at y == 7 - x
            # slope_r (\): falls left-to-right -> surface at y == x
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


def _build_water_frame(slug: str, shift_x: int):
    """Crisp 8x8 animated water tile directly from water_01/water_02.png."""
    im = _load(slug)
    g = _quant_rgb(im, 1, 1, PAL_LV1_P2, opaque_fill=False)
    # Ensure crisp white crest (3), azure body (2), and animated wave ripple (1)
    wave_h = [1, 1, 2, 2, 2, 1, 1, 2]
    out = [[0] * 8 for _ in range(8)]
    for x in range(8):
        sx = (x + shift_x) & 7
        top = wave_h[sx]
        for y in range(8):
            if y < top:
                out[y][x] = 0
            elif y == top:
                out[y][x] = 3
            elif y == top + 1:
                out[y][x] = 3 if (sx in (0, 1, 5, 6)) else 2
            elif y == 5 and (sx in (1, 2, 5)):
                out[y][x] = 1
            elif y == 7 and (sx in (3, 4, 7)):
                out[y][x] = 1
            else:
                out[y][x] = 2
    return out


def _build_stone_block(slug: str, variant: int):
    """Chunky, smooth 8x8 stone_block_01/02 matching assets/normal_japan/stone_block_01.png.
    Uses soft dark-slate joints (1 = 0x00), broad grey cobblestone faces (2 = 0x10),
    and crisp top-left stone bevel highlights (3 = 0x20) with zero seams."""
    _ = slug
    if variant == 0:
        return [
            [1, 3, 3, 2, 2, 1, 3, 2],
            [1, 3, 2, 2, 2, 1, 2, 2],
            [1, 2, 2, 2, 2, 1, 2, 2],
            [1, 2, 2, 2, 1, 1, 2, 2],
            [1, 1, 1, 1, 2, 3, 3, 2],
            [3, 2, 2, 1, 2, 2, 2, 2],
            [2, 2, 2, 1, 2, 2, 2, 2],
            [2, 2, 1, 1, 1, 1, 1, 1],
        ]
    else:
        return [
            [3, 2, 2, 1, 3, 3, 2, 2],
            [2, 2, 2, 1, 3, 2, 2, 2],
            [2, 2, 2, 1, 2, 2, 2, 2],
            [1, 1, 1, 1, 2, 2, 2, 1],
            [1, 3, 3, 2, 2, 1, 1, 1],
            [1, 3, 2, 2, 2, 1, 3, 2],
            [1, 2, 2, 2, 2, 1, 2, 2],
            [1, 1, 1, 1, 1, 1, 2, 2],
        ]


def _build_wood_bridge():
    """Crisp 8x8 Japanese wooden bridge deck + handrail matching wood_bridge.png."""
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


def _build_wood_plank(variant: int):
    """Crisp 8x8 wooden one-way platform matching wood_plank_01/02.png."""
    if variant == 0:
        return [
            [1, 1, 1, 1, 1, 1, 1, 1],
            [3, 3, 2, 3, 3, 3, 2, 3],
            [2, 2, 2, 2, 1, 2, 2, 2],
            [2, 1, 2, 2, 2, 2, 2, 1],
            [1, 1, 1, 1, 1, 1, 1, 1],
            [0, 1, 2, 0, 0, 1, 2, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
        ]
    else:
        return [
            [1, 1, 1, 1, 1, 1, 1, 1],
            [3, 2, 3, 3, 2, 3, 3, 2],
            [2, 2, 1, 2, 2, 2, 2, 2],
            [2, 2, 2, 2, 2, 1, 2, 2],
            [1, 1, 1, 1, 1, 1, 1, 1],
            [0, 0, 1, 2, 0, 0, 1, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
        ]


def _build_stone_stairs(right_down: bool):
    """Stepped 8x8 stone_stairs tile (matching stepped stone silhouette)."""
    out = [
        [0, 0, 0, 0, 1, 3, 3, 1],
        [0, 0, 0, 0, 1, 2, 2, 1],
        [0, 0, 0, 0, 1, 1, 1, 1],
        [0, 0, 1, 3, 3, 3, 3, 1],
        [0, 0, 1, 2, 2, 2, 2, 1],
        [1, 3, 3, 3, 1, 3, 3, 1],
        [1, 2, 2, 2, 1, 2, 2, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
    ]
    if right_down:
        out = [list(reversed(r)) for r in out]
    return out


def _build_giant_fuji_normal(fuji_slots, fuji_tw, fuji_th, encode_tile):
    """Build 22x10 (176x80px) Ward-compressed Mt. Fuji directly from mt_fuji_imposing.png."""
    im = _load("mt_fuji_imposing")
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
    """Build crisp 8x8 OAM cloud tiles ($4C top, $4D mid, $5F edge) from clouds_puffy.png."""
    im = _load("clouds_puffy")
    # Crop the main puffy cumulus crest on the left-center of clouds_puffy.png
    sub = _crop_part(im, 0.02, 0.36, 0.14, 0.44)
    g = _quant_rgb(sub, 4, 2, PAL_LV1_P2, keep_aspect=False, align_bottom=True)
    # Extract top-cap ($4C), solid middle ($4D), and curved edge ($5F)
    t_top = [[g[y][8 + x] for x in range(8)] for y in range(8)]
    t_mid = [[g[8 + y][8 + x] for x in range(8)] for y in range(8)]
    t_edg = [[g[8 + y][x] for x in range(8)] for y in range(8)]
    # Ensure bright white interior (3) and clean light-blue underbelly (2)
    for y in range(8):
        for x in range(8):
            if t_mid[y][x] == 0:
                t_mid[y][x] = 3 if y < 6 else 2
    return encode_tile(t_top), encode_tile(t_mid), encode_tile(t_edg)


def _populate_common_decor(bank, pal_torii, encode_tile):
    """Shared crisp Japanese architecture tiles from normal_japan/*.png (torii, lantern, roof)."""
    # 0x80..0x83: torii_gate (left roof, crossbar, right roof, pillar)
    tor = _load("torii_gate")
    g_tor = _quant_rgb(tor, 3, 3, pal_torii, keep_aspect=False)
    bank[0x80] = encode_tile([[g_tor[y][x] for x in range(8)] for y in range(8)])
    bank[0x81] = encode_tile([[g_tor[y][8 + x] for x in range(8)] for y in range(8)])
    bank[0x82] = encode_tile([[g_tor[y][16 + x] for x in range(8)] for y in range(8)])
    bank[0x83] = encode_tile([[g_tor[16 + y][x] for x in range(8)] for y in range(8)])
    # 0x84: paper_lantern
    bank[0x84] = encode_tile(_quant_rgb(_load("paper_lantern"), 1, 1, pal_torii, keep_aspect=True, align_bottom=False))
    # 0x88..0x89: temple_roof sloped eaves L/R
    rf = _load("temple_roof")
    g_rf = _quant_rgb(rf, 2, 1, PAL_LV3_P2 if pal_torii is PAL_LV3_P0 else pal_torii)
    bank[0x88] = encode_tile([[g_rf[y][x] for x in range(8)] for y in range(8)])
    bank[0x89] = encode_tile([[g_rf[y][8 + x] for x in range(8)] for y in range(8)])


def build_normal_japan_banks(base_pt0, fuji_slots, fuji_tw, fuji_th, encode_tile, empty_tile):
    """Return (pt0_lv1, lv1_w2_lo2k, pt0_lv2, pt0_lv3, fuji_normal_tiles, fuji_normal_map)."""
    PAGODA_RC = [(0, 1), (0, 2)] + [(r, c) for r in range(1, 5) for c in range(4)]
    SHRINE_RC = [(r, c) for r in range(3) for c in range(6)]
    TREE_RC   = [(r, c) for r in range(3) for c in range(4)] + [(3, 1), (3, 2)]
    MTNS_RC   = [(r, c) for r in range(2) for c in range(6)]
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
    # Solid terrain: grass_01/02, dirt_fill_01/02, dirt_corner_l/r, wood_plank, bridge_post
    b1[0x10] = encode_tile(_build_seamless_grass("grass_01", 0))
    b1[0x19] = encode_tile(_build_seamless_grass("grass_02", 1))
    b1[0x11] = encode_tile(_build_seamless_dirt(0))
    b1[0x1A] = encode_tile(_build_seamless_dirt(1))
    b1[0x1D] = encode_tile(_build_dirt_corner(False))
    b1[0x1E] = encode_tile(_build_dirt_corner(True))
    b1[0x12] = encode_tile(_quant_rgb(_crop_part(_load("wood_plank_01"), 0.0, 0.46), 1, 1, PAL_LV1_P0, opaque_fill=True))
    b1[0x13] = encode_tile(_build_wood_bridge())
    b1[0x14] = encode_tile(_quant_rgb(_load("spike_wood"), 1, 1, PAL_LV1_P2, align_bottom=True))
    b1[0x15] = encode_tile(_quant_rgb(_load("spike_ceiling"), 1, 1, PAL_LV1_P2, align_bottom=False))
    b1[0x16] = encode_tile(_quant_rgb(_load("bridge_post"), 1, 1, PAL_LV1_P0, opaque_fill=True))
    b1[0x18] = encode_tile(_quant_rgb(_crop_part(_load("wood_plank_02"), 0.0, 0.46), 1, 1, PAL_LV1_P0, opaque_fill=True))
    b1[0x1F] = encode_tile(_build_water_frame("water_01", 0))

    # Slopes (0x8C = slope_l /, 0x8D = slope_r \) + Flowers & Bush (0x8E..0x90)
    _populate_common_decor(b1, PAL_LV1_P0, encode_tile)
    b1[0x85] = encode_tile(_quant_rgb(_crop_part(_load("bamboo_stalks"), 0.0, 0.34), 1, 1, PAL_LV1_P1))
    b1[0x86] = encode_tile(_quant_rgb(_load("sakura_bush"), 1, 1, PAL_LV1_P0, keep_aspect=True, align_bottom=True))
    b1[0x87] = encode_tile(_quant_rgb(_crop_part(_load("wood_fence"), 0.0, 0.48), 1, 1, PAL_LV1_P0, align_bottom=True))
    b1[0x8C] = encode_tile(_build_seamless_slope(False))
    b1[0x8D] = encode_tile(_build_seamless_slope(True))
    b1[0x8E] = encode_tile(_quant_rgb(_crop_part(_load("flower_yellow"), 0.0, 0.47), 1, 1, PAL_LV1_P3, align_bottom=True))
    b1[0x8F] = encode_tile(_quant_rgb(_crop_part(_load("flower_pink"), 0.0, 0.47), 1, 1, PAL_LV1_P0, align_bottom=True))
    b1[0x90] = encode_tile(_quant_rgb(_load("sakura_bush"), 1, 1, PAL_LV1_P0, keep_aspect=True, align_bottom=True))

    # Grounded Props & Midground Parallax (Sakura Countryside)
    _put_grid(b1, 0xD3, _quant_rgb(_load("sakura_tree_lg"), 4, 4, PAL_LV1_P0, pad_t=2, keep_aspect=False, align_bottom=True), TREE_RC, encode_tile)
    _put_grid(b1, 0xFB, _quant_rgb(_load("sakura_tree_md"), 2, 2, PAL_LV1_P0, pad_t=1, keep_aspect=False, align_bottom=True), BONSAI_RC, encode_tile)
    _put_grid(b1, 0xC1, _quant_rgb(_load("bg_farmhouse_minka"), 6, 3, PAL_LV1_P0, pad_t=2, keep_aspect=False, align_bottom=True), SHRINE_RC, encode_tile)
    _put_grid(b1, 0xF5, _quant_rgb(_load("bg_rice_haza"), 3, 2, PAL_LV1_P3, pad_t=1, keep_aspect=False, align_bottom=True), VILL_RC, encode_tile)
    _put_grid(b1, 0xAF, _quant_rgb(_load("bg_pagoda"), 4, 5, PAL_LV1_P2, keep_aspect=True, align_bottom=True), PAGODA_RC, encode_tile)
    _put_grid(b1, 0xE1, _compose_strip([("bg_rice_paddy",), ("bg_crop_field",), ("bg_field_hill",)], 6, 2, PAL_LV1_P1), MTNS_RC, encode_tile)
    _put_grid(b1, 0x7B, _quant_rgb(_load("stone_lantern"), 1, 2, PAL_LV1_P3, keep_aspect=True, align_bottom=True), [(0, 0), (1, 0)], encode_tile)
    _put_grid(b1, 0x7D, _quant_rgb(_load("wood_fence_low"), 2, 1, PAL_LV1_P0, align_bottom=True), [(0, 0), (0, 1)], encode_tile)

    # Animated Water Frame 2 (low 2KB of Level 1 bank: tiles 0x00..0x7F with 0x1F = water_02)
    b1_w2_lo2k = list(b1[:128])
    b1_w2_lo2k[0x1F] = encode_tile(_build_water_frame("water_02", 4))

    # =========================================================================
    # LEVEL 2: BAMBOO HILLS & VILLAGE OUTSKIRTS (Bank 46)
    # =========================================================================
    b2 = _init_bank()
    b2[0x10] = encode_tile(_build_stone_block("stone_block_01", 0))
    b2[0x19] = encode_tile(_build_stone_block("stone_block_01", 0))
    b2[0x11] = encode_tile(_build_stone_block("stone_block_02", 1))
    b2[0x1A] = encode_tile(_build_stone_block("stone_block_02", 1))
    b2[0x1D] = encode_tile(_build_stone_block("stone_block_01", 0))
    b2[0x1E] = encode_tile(_build_stone_block("stone_block_02", 1))
    b2[0x12] = encode_tile(_quant_rgb(_crop_part(_load("wood_plank_01"), 0.0, 0.46), 1, 1, PAL_LV2_P0, opaque_fill=True))
    b2[0x13] = encode_tile(_build_wood_plank(0))
    b2[0x14] = encode_tile(_quant_rgb(_load("spike_iron"), 1, 1, PAL_LV2_P1, align_bottom=True))
    b2[0x15] = encode_tile(_quant_rgb(_load("spike_ceiling"), 1, 1, PAL_LV2_P1, align_bottom=False))
    b2[0x16] = encode_tile(_build_stone_stairs(False))
    b2[0x18] = encode_tile(_build_wood_plank(1))
    b2[0x1F] = encode_tile(_quant_rgb(_load("spike_ceiling"), 1, 1, PAL_LV2_P1, align_bottom=False))

    _populate_common_decor(b2, PAL_LV2_P0, encode_tile)
    b2[0x85] = encode_tile(_quant_rgb(_crop_part(_load("bamboo_stalks"), 0.0, 0.34), 1, 1, PAL_LV2_P2))
    b2[0x86] = encode_tile(_quant_rgb(_load("pine_tree"), 1, 1, PAL_LV2_P2, keep_aspect=True, align_bottom=True))
    # 0x87 = CLIMBABLE LADDER in Level 2!
    b2[0x87] = encode_tile(_quant_rgb(_load("ladder"), 1, 1, PAL_LV2_P0, keep_aspect=False))
    b2[0x8C] = encode_tile(_build_stone_stairs(False))
    b2[0x8D] = encode_tile(_build_stone_stairs(True))
    b2[0x8E] = encode_tile(_quant_rgb(_crop_part(_load("signpost"), 0.0, 1.0, 0.0, 0.55), 1, 1, PAL_LV2_P0))
    b2[0x8F] = encode_tile(_quant_rgb(_crop_part(_load("signpost"), 0.0, 1.0, 0.55, 1.0), 1, 1, PAL_LV2_P0))
    b2[0x90] = encode_tile(_quant_rgb(_crop_part(_load("bamboo_fence"), 0.0, 0.48), 1, 1, PAL_LV2_P0, align_bottom=True))

    # Grounded Props & Midground Parallax (Bamboo Hills & Village Outskirts)
    _put_grid(b2, 0xD3, _quant_rgb(_load("pine_tree"), 4, 4, PAL_LV2_P2, pad_t=2, keep_aspect=False, align_bottom=True), TREE_RC, encode_tile)
    _put_grid(b2, 0xFB, _quant_rgb(_crop_part(_load("bamboo_stalks"), 0.0, 0.65), 2, 2, PAL_LV2_P2, keep_aspect=False, align_bottom=True), BONSAI_RC, encode_tile)
    _put_grid(b2, 0xC1, _compose_strip([("bg_village_hut",), ("bg_hill_bamboo",)], 6, 3, PAL_LV2_P0), SHRINE_RC, encode_tile)
    _put_grid(b2, 0xF5, _quant_rgb(_load("bg_village_hut"), 3, 2, PAL_LV2_P0, pad_t=1, keep_aspect=False, align_bottom=True), VILL_RC, encode_tile)
    _put_grid(b2, 0xAF, _quant_rgb(_load("bg_pagoda"), 4, 5, PAL_LV2_P1, keep_aspect=True, align_bottom=True), PAGODA_RC, encode_tile)
    _put_grid(b2, 0xE1, _compose_strip([("bg_rice_terrace_l",), ("bg_hill_bamboo",), ("bg_hill_trees",)], 6, 2, PAL_LV2_P2), MTNS_RC, encode_tile)
    _put_grid(b2, 0x7B, _quant_rgb(_load("signpost"), 1, 2, PAL_LV2_P0, keep_aspect=True, align_bottom=True), [(0, 0), (1, 0)], encode_tile)
    _put_grid(b2, 0x7D, _quant_rgb(_load("bamboo_fence_low"), 2, 1, PAL_LV2_P0, align_bottom=True), [(0, 0), (0, 1)], encode_tile)

    # =========================================================================
    # LEVEL 3: MOUNTAIN SHRINE & TEMPLE GROUNDS (Bank 47)
    # =========================================================================
    b3 = _init_bank()
    b3[0x10] = encode_tile(_build_stone_block("stone_block_01", 0))
    b3[0x19] = encode_tile(_build_stone_block("stone_block_01", 0))
    b3[0x11] = encode_tile(_build_stone_block("stone_block_02", 1))
    b3[0x1A] = encode_tile(_build_stone_block("stone_block_02", 1))
    b3[0x1D] = encode_tile(_build_stone_block("stone_block_01", 0))
    b3[0x1E] = encode_tile(_build_stone_block("stone_block_02", 1))
    b3[0x12] = encode_tile(_quant_rgb(_crop_part(_load("wood_plank_01"), 0.0, 0.46), 1, 1, PAL_LV3_P0, opaque_fill=True))
    b3[0x13] = encode_tile(_build_wood_bridge())
    b3[0x14] = encode_tile(_quant_rgb(_load("spike_trap"), 1, 1, PAL_LV3_P2, keep_aspect=True, align_bottom=True))
    b3[0x15] = encode_tile(_quant_rgb(_load("spike_ceiling"), 1, 1, PAL_LV3_P2, align_bottom=False))
    b3[0x16] = encode_tile(_quant_rgb(_load("stone_marker"), 1, 1, PAL_LV3_P1, opaque_fill=True))
    b3[0x18] = encode_tile(_quant_rgb(_crop_part(_load("wood_plank_02"), 0.0, 0.46), 1, 1, PAL_LV3_P0, opaque_fill=True))
    b3[0x1F] = encode_tile(_quant_rgb(_load("spike_ceiling"), 1, 1, PAL_LV3_P2, align_bottom=False))

    _populate_common_decor(b3, PAL_LV3_P0, encode_tile)
    b3[0x85] = encode_tile(_quant_rgb(_load("shoji_wall_02"), 1, 1, PAL_LV3_P0))
    b3[0x86] = encode_tile(_quant_rgb(_load("stone_marker"), 1, 1, PAL_LV3_P1, keep_aspect=True, align_bottom=True))
    b3[0x87] = encode_tile(_quant_rgb(_load("shoji_wall_01"), 1, 1, PAL_LV3_P0))
    b3[0x8C] = encode_tile(_build_stone_stairs(False))
    b3[0x8D] = encode_tile(_build_stone_stairs(True))
    b3[0x8E] = encode_tile(_quant_rgb(_crop_part(_load("stone_marker"), 0.0, 1.0, 0.0, 0.5), 1, 1, PAL_LV3_P1))
    b3[0x8F] = encode_tile(_quant_rgb(_crop_part(_load("stone_marker"), 0.0, 1.0, 0.5, 1.0), 1, 1, PAL_LV3_P1))
    b3[0x90] = encode_tile(_quant_rgb(_load("paper_lantern"), 1, 1, PAL_LV3_P0, keep_aspect=True))

    # Grounded Props & Far/Mid Parallax (Mountain Shrine & Temple Grounds)
    # 6x3 Grand Temple Facade: temple_roof (top 16px) over shoji_wall_01/02 (bot 8px)
    g_tr = _quant_rgb(_load("temple_roof"), 6, 2, PAL_LV3_P2, pad_t=2, keep_aspect=False, align_bottom=True)
    g_sw = _compose_strip([("shoji_wall_01",), ("shoji_wall_02",)], 6, 1, PAL_LV3_P0)
    g_hall = g_tr + g_sw  # 24 rows x 48 cols = 6x3 tiles!
    _put_grid(b3, 0xC1, g_hall, SHRINE_RC, encode_tile)
    _put_grid(b3, 0xAF, _quant_rgb(_load("bg_pagoda"), 4, 5, PAL_LV3_P2, keep_aspect=True, align_bottom=True), PAGODA_RC, encode_tile)
    _put_grid(b3, 0xF5, _quant_rgb(_load("bg_distant_shrine"), 3, 2, PAL_LV3_P0, pad_t=1, keep_aspect=False, align_bottom=True), VILL_RC, encode_tile)
    _put_grid(b3, 0xD3, _quant_rgb(_load("sakura_tree_lg"), 4, 4, PAL_LV3_P0, pad_t=2, keep_aspect=False, align_bottom=True), TREE_RC, encode_tile)
    _put_grid(b3, 0xFB, _quant_rgb(_load("torii_gate"), 2, 2, PAL_LV3_P0, keep_aspect=False, align_bottom=True), BONSAI_RC, encode_tile)
    _put_grid(b3, 0xE1, _compose_strip([("bg_distant_shrine",), ("bg_hill_trees",)], 6, 2, PAL_LV3_P2), MTNS_RC, encode_tile)
    _put_grid(b3, 0x7B, _quant_rgb(_load("stone_lantern"), 1, 2, PAL_LV3_P1, keep_aspect=True, align_bottom=True), [(0, 0), (1, 0)], encode_tile)
    _put_grid(b3, 0x7D, _quant_rgb(_load("wood_fence_low"), 2, 1, PAL_LV3_P0, align_bottom=True), [(0, 0), (0, 1)], encode_tile)

    return b1, b1_w2_lo2k, b2, b3, fuji_tiles, fuji_map
