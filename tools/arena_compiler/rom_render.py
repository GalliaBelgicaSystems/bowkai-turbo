#!/usr/bin/env python3
"""Pixel-exact NES PPU renderer for BOWKAI TURBO levels (Adventure + Multiplayer + Trials + Range).

Replicates the exact ROM load & rendering pipeline:
  - Adventure: src/adv_unpack.c + src/adv_bg_b10.c + crt0.s (adv_nj_fill_b10) + src/adv_load.c + src/screens.c (adv_bg_pals)
  - Multiplayer/Trials/Range: src/arenas.c (load_arena_b3 + arena_apply_stamp_b3 + 2x2 hardware attrs)
  - CHR pixels: live assets/tiles.chr (including any Tile Editor overrides!)

Usage:
  python3 tools/arena_compiler/rom_render.py --prepare-all
  python3 tools/arena_compiler/rom_render.py --render-json <payload.json> --out <out.png>
"""

import argparse
import json
import os
import re
import sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tiles import (
    ARENA_COLS,
    ARENA_ROW_OFF,
    ARENA_ROWS,
    BG_PALETTES,
    BG_STAMPS,
    BG_THEMES,
    NES_RGB,
    SKY_BY_ID,
    TILE_BY_CHAR,
    get_stamp_def,
    get_theme_role_bounds,
)
from validate import REPO_ROOT
import adventure_io

CHR_PATH = os.path.join(REPO_ROOT, "assets", "tiles.chr")
ARENAS_DIR = os.path.join(REPO_ROOT, "arenas")
OUT_PREVIEWS = os.path.join(REPO_ROOT, "tools", "level_editor", "public", "rom_previews")

THEME_BY_ID = {t["id"]: t for t in BG_THEMES}
STAMP_BY_ID = {s["id"]: s for s in BG_STAMPS}

# Tile IDs matching src/game.h
TILE_EMPTY       = 0x00
TILE_STONE_TOP   = 0x10
TILE_STONE       = 0x11
TILE_WOOD        = 0x12
TILE_BRIDGE      = 0x13
TILE_SPIKE_UP    = 0x14
TILE_SPIKE_DN    = 0x15
TILE_PILLAR      = 0x16
TILE_CRACKED     = 0x17
TILE_PORTAL      = 0x18
TILE_CASTLE_TOP  = 0x19
TILE_CASTLE_FILL = 0x1A
TILE_SNOW_TOP    = 0x1B
TILE_SNOW_FILL   = 0x1C
TILE_SAND_TOP    = 0x1D
TILE_SAND_FILL   = 0x1E
TILE_ICICLE_DN   = 0x1F
TILE_TORII_L     = 0x80
TILE_TORII_M     = 0x81
TILE_TORII_R     = 0x82
TILE_TORII_P     = 0x83
TILE_LANTERN     = 0x84
TILE_BAMBOO      = 0x85
TILE_BAMBOO_LF   = 0x86
TILE_SHOJI       = 0x87
TILE_ROOF_L      = 0x88
TILE_ROOF_R      = 0x89
TILE_MOUNT       = 0x8A
TILE_CACTUS      = 0x8B

# Exact tables from src/adv_unpack.c & src/adv_load.c
U_BIOME_TOP = [
    TILE_STONE_TOP, TILE_CASTLE_TOP, TILE_CASTLE_TOP, TILE_SAND_TOP,
    TILE_SNOW_TOP, TILE_STONE_TOP, TILE_CASTLE_TOP, TILE_SAND_TOP,
    TILE_CASTLE_TOP, TILE_SAND_TOP, TILE_SNOW_TOP, TILE_STONE_TOP,
]
U_BIOME_FILL = [
    TILE_STONE, TILE_CASTLE_FILL, TILE_CASTLE_FILL, TILE_SAND_FILL,
    TILE_SNOW_FILL, TILE_STONE, TILE_CASTLE_FILL, TILE_SAND_FILL,
    TILE_CASTLE_FILL, TILE_SAND_FILL, TILE_SNOW_FILL, TILE_STONE,
]
U_ICICLE = [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0]
U_CACTUS = [0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0]
STAGE_CHR0_TBL = [14, 46, 47, 16, 15, 18, 17, 16, 17, 16, 15, 18]
STAGE_FUJI_THEME = [0, 0, 0, 2, 1, 3, 2, 2, 2, 2, 1, 3]

SOLID_1X = [1, 1, 1, 0, 0, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1]
NJ_DIRT_16X16 = [0x11, 0x1A, 0x1B, 0x1C]
NJ_STONE_16X16 = [0x10, 0x19, 0x11, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E]

PROP_NONE    = 0
PROP_PAGODA  = 1
PROP_SHRINE  = 2
PROP_TREE    = 3
PROP_VILLAGE = 4
PROP_BONSAI  = 5
PROP_LANTERN = 6
PROP_FENCE   = 7

BG_F_FUJI    = 0x01
BG_F_MTNS    = 0x02
BG_F_CLOUDS  = 0x04
BG_F_PCLOUDS = 0x08
BG_F_PWISPS  = 0x10
BG_F_PMIST   = 0x20

BG_RECIPES = [
    (BG_F_FUJI | BG_F_CLOUDS | BG_F_MTNS,                            PROP_TREE,    PROP_SHRINE,  PROP_BONSAI,  PROP_VILLAGE, 0, 3, 22),
    (BG_F_MTNS | BG_F_CLOUDS,                                        PROP_TREE,    PROP_BONSAI,  PROP_VILLAGE, PROP_FENCE,   2, 0, 21),
    (BG_F_FUJI | BG_F_MTNS | BG_F_CLOUDS,                            PROP_SHRINE,  PROP_BONSAI,  PROP_PAGODA,  PROP_VILLAGE, 0, 0, 22),
    (BG_F_FUJI | BG_F_CLOUDS | BG_F_PWISPS | BG_F_PCLOUDS,           PROP_PAGODA,  PROP_TREE,    PROP_LANTERN, PROP_FENCE,   0, 1, 21),
    (BG_F_FUJI | BG_F_MTNS | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS, PROP_PAGODA, PROP_TREE,   PROP_SHRINE,  PROP_BONSAI,  1, 2, 22),
    (BG_F_FUJI | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS | BG_F_PMIST, PROP_PAGODA, PROP_TREE,  PROP_SHRINE,  PROP_LANTERN, 0, 1, 17),
    (BG_F_MTNS | BG_F_PWISPS | BG_F_PCLOUDS,                         PROP_VILLAGE, PROP_TREE,    PROP_FENCE,   PROP_LANTERN, 0, 1, 22),
    (BG_F_FUJI | BG_F_MTNS | BG_F_PWISPS,                            PROP_SHRINE,  PROP_PAGODA,  PROP_TREE,    PROP_LANTERN, 0, 1, 21),
    (BG_F_MTNS | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS,           PROP_PAGODA,  PROP_VILLAGE, PROP_LANTERN, PROP_FENCE,   0, 1, 22),
    (BG_F_FUJI | BG_F_MTNS | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS, PROP_TREE,  PROP_VILLAGE, PROP_FENCE,   PROP_LANTERN, 0, 1, 22),
    (BG_F_FUJI | BG_F_MTNS | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS, PROP_SHRINE, PROP_TREE,   PROP_PAGODA,  PROP_LANTERN, 1, 2, 22),
    (BG_F_FUJI | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS | BG_F_PMIST, PROP_PAGODA, PROP_TREE,  PROP_LANTERN, PROP_BONSAI,  0, 1, 17),
]

FLAT_QHI = [2, 0, 0, 2, 2, 0, 0, 2, 2, 0, 0, 2, 2, 0, 0, 2, 2, 0, 0, 2, 2, 0, 0, 2, 2, 0]
FLAT_R0  = [0, 1, 1, 3, 3, 5, 5, 7, 7, 9, 9, 11, 11, 13, 13, 15, 15, 17, 17, 19, 19, 21, 21, 23, 23, 25]

_CACHE = {}


def _load_static_tables():
    if _CACHE:
        return _CACHE

    # 1. Exact 12x16 adv_bg_pals from src/screens.c (strip /* ... */ comments first!)
    screens_txt = open(os.path.join(REPO_ROOT, "src", "screens.c"), encoding="utf-8").read()
    m = re.search(r"adv_bg_pals\[ADV_STAGE_COUNT\]\[16\]\s*=\s*\{(.*?)\n\};", screens_txt, re.S)
    pal_body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    vals = [int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]{2}", pal_body)]
    assert len(vals) == 12 * 16, f"Expected 192 palette bytes, got {len(vals)}"
    adv_pals = []
    for s in range(12):
        row = vals[s * 16 : (s + 1) * 16]
        adv_pals.append([row[0:4], row[4:8], row[8:12], row[12:16]])

    # 2. Exact 4x10x22 fuji_maps from src/fuji_map.h
    fuji_txt = open(os.path.join(REPO_ROOT, "src", "fuji_map.h"), encoding="utf-8").read()
    fvals = [int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]{2}", fuji_txt)]
    fuji_maps = []
    for ti in range(4):
        base = ti * 220
        fuji_maps.append([fvals[base + r * 22 : base + (r + 1) * 22] for r in range(10)])

    # 3. Exact 21x13 gasha_tile_map from src/gashadokuro_map.h
    g_txt = open(os.path.join(REPO_ROOT, "src", "gashadokuro_map.h"), encoding="utf-8").read()
    gvals = [int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]{2}", g_txt)]
    gasha_map = [gvals[r * 13 : (r + 1) * 13] for r in range(21)]

    # 4. Exact 21x26 orochi_tile_map from src/orochi_map.h
    o_txt = open(os.path.join(REPO_ROOT, "src", "orochi_map.h"), encoding="utf-8").read()
    ovals = [int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]{2}", o_txt)]
    orochi_map = [ovals[r * 26 : (r + 1) * 26] for r in range(21)]

    _CACHE["adv_pals"] = adv_pals
    _CACHE["fuji_maps"] = fuji_maps
    _CACHE["gasha_map"] = gasha_map
    _CACHE["orochi_map"] = orochi_map
    return _CACHE


def _bg_is_solid(t: int) -> bool:
    return (t & 0xF0) == 0x10 and bool(SOLID_1X[t & 0x0F])


def _u_char_to_tile(stage: int, ch: str) -> int:
    if ch == "#": return U_BIOME_TOP[stage]
    if ch == "%": return U_BIOME_FILL[stage]
    if ch == "=": return TILE_WOOD
    if ch == "|": return TILE_PILLAR
    if ch == "*": return TILE_CRACKED
    if ch == "-": return TILE_BRIDGE
    if ch == "^": return TILE_SPIKE_UP
    if ch == "v": return TILE_ICICLE_DN if U_ICICLE[stage] else TILE_SPIKE_DN
    if ch == "O": return TILE_PORTAL
    if ch == "L": return TILE_LANTERN
    if ch == "B": return TILE_CACTUS if U_CACTUS[stage] else TILE_BAMBOO
    if ch == "F": return TILE_CACTUS if U_CACTUS[stage] else TILE_BAMBOO_LF
    if ch == "W": return TILE_SHOJI
    if ch == "T": return TILE_TORII_L
    if ch == "M": return TILE_TORII_M
    if ch == "R": return TILE_TORII_R
    if ch == "P": return TILE_TORII_P
    if ch == "/": return TILE_ROOF_L
    if ch == "\\": return TILE_ROOF_R
    if ch == "A": return TILE_MOUNT
    return TILE_EMPTY


def _u_tile_pal(t: int) -> int:
    if t == TILE_STONE_TOP or t == TILE_STONE or (TILE_CRACKED <= t <= TILE_SAND_FILL) or t in (TILE_BAMBOO, TILE_BAMBOO_LF, TILE_MOUNT):
        return 1
    if (TILE_SPIKE_UP <= t <= TILE_PORTAL) or t == TILE_ICICLE_DN:
        return 2
    if t in (0x06, 0x04, 0x09):
        return 3
    return 0


def _mp_tile_pal(t: int) -> int:
    if t in (TILE_STONE_TOP, TILE_STONE, TILE_CRACKED, TILE_BAMBOO, TILE_BAMBOO_LF, TILE_MOUNT):
        return 1
    if t in (TILE_SPIKE_UP, TILE_SPIKE_DN, TILE_PILLAR, TILE_PORTAL):
        return 2
    if t in (0x06, 0x04):
        return 3
    return 0


def _decode_bank_tiles(chr_bytes: bytes, bank: int, palettes_4):
    """Pre-decode all 256 tiles x 4 palettes as raw RGB 8x8 tile images for fast pasting."""
    base_bank = bank * 4096
    # Precompute 2-bit index tables per tile
    idx_tiles = []
    for s in range(256):
        off = base_bank + s * 16
        arr = bytearray(64)
        for y in range(8):
            b0 = chr_bytes[off + y]
            b1 = chr_bytes[off + y + 8]
            row_i = y * 8
            for x in range(8):
                bit = 7 - x
                arr[row_i + x] = ((b0 >> bit) & 1) | (((b1 >> bit) & 1) << 1)
        idx_tiles.append(arr)

    # Cache rendered RGB bytes on demand per (tile, pal)
    pal_rgbs = [[NES_RGB.get(c, (10, 10, 14)) for c in pal] for pal in palettes_4]
    tile_imgs = {}

    def get_img(t: int, p: int):
        key = (t, p)
        im = tile_imgs.get(key)
        if im is None:
            rgb = pal_rgbs[p]
            buf = bytearray(64 * 3)
            arr = idx_tiles[t]
            for i in range(64):
                r, g, b = rgb[arr[i]]
                j = i * 3
                buf[j] = r
                buf[j + 1] = g
                buf[j + 2] = b
            im = Image.frombytes("RGB", (8, 8), bytes(buf))
            tile_imgs[key] = im
        return im

    return get_img


def _render_grid_to_image(amap, get_attr_pal, ncols: int, nrows: int, chr_bytes: bytes, bank: int, palettes_4) -> Image.Image:
    get_img = _decode_bank_tiles(chr_bytes, bank, palettes_4)
    sky_rgb = NES_RGB.get(palettes_4[0][0], (10, 10, 14))
    out = Image.new("RGB", (ncols * 8, nrows * 8), sky_rgb)
    for r in range(nrows):
        row = amap[r]
        py = r * 8
        for c in range(ncols):
            t = row[c]
            if t == 0:
                continue
            p = get_attr_pal(r, c)
            out.paste(get_img(t, p), (c * 8, py))
    return out


def render_adventure_stage(stage_data: dict, chr_bytes: bytes) -> Image.Image:
    """Run exact adv_decode_bank4 + adv_nj_autotile_b10 + adv_paint_backdrop_b10 and render from tiles.chr."""
    tbls = _load_static_tables()
    stage = int(stage_data.get("stage_idx", 0))
    if stage < 0 or stage >= 12:
        stage = 0
    has_portal = bool(stage_data.get("has_portal", False))
    zone = 0 if has_portal else int(stage_data.get("zone", 1))
    boss_col = int(stage_data.get("boss_col", 0))
    rows = stage_data["rows"]
    nrows = len(rows)
    ncols = len(rows[0]) if nrows > 0 else 32
    tall = nrows > 26

    # 1. Unpack RLE/char rows into arena_map & 2x2 hardware adv_attrs
    amap = [[TILE_EMPTY] * ncols for _ in range(nrows)]
    adv_attrs = bytearray(512)

    def attr_loc(r: int, c: int):
        if not tall:
            sr = r + ARENA_ROW_OFF
            q = ((sr & 2)) | ((c & 2) >> 1)
            aidx = ((sr >> 2) << 6) | (c >> 2)
            return aidx, q * 2
        sr = (r + ARENA_ROW_OFF) % 30
        q = ((sr & 2)) | ((c & 2) >> 1)
        if ncols > 64:
            aidx = (((sr >> 2) & 7) << 6) | (c >> 2)
        else:
            aidx = (((sr >> 2) & 7) << 3) | ((c & 31) >> 2) | (64 if (c & 32) else 0)
        return aidx, q * 2

    def get_pal(r: int, c: int) -> int:
        aidx, sh = attr_loc(r, c)
        return (adv_attrs[aidx] >> sh) & 3

    def set_pal(r: int, c: int, p: int):
        aidx, sh = attr_loc(r, c)
        adv_attrs[aidx] = (adv_attrs[aidx] & ~(3 << sh)) | ((p & 3) << sh)

    for r in range(nrows):
        line = rows[r]
        for c in range(ncols):
            t = _u_char_to_tile(stage, line[c] if c < len(line) else ".")
            amap[r][c] = t
            if t != TILE_EMPTY:
                p2 = _u_tile_pal(t)
                if p2 != 0:
                    set_pal(r, c, p2)

    # Giant BG bosses on Stage 7 Z1 (Gashadokuro) & Stage 8 Z1 (Yamata-no-Orochi)
    if (stage == 6 or stage == 7) and not has_portal:
        for orow in range(1, min(22, nrows)):
            for oc in range(boss_col + 1, min(boss_col + 31, ncols)):
                amap[orow][oc] = TILE_EMPTY
        if stage == 6:
            gmap = tbls["gasha_map"]
            for orow in range(21):
                rr = orow + 1
                if rr >= nrows:
                    break
                for oc in range(13):
                    cc = boss_col + 18 + oc
                    if cc < ncols:
                        amap[rr][cc] = gmap[orow][oc]
                        aidx, sh = attr_loc(rr, cc)
                        adv_attrs[aidx] |= (3 << sh)
        else:
            omap = tbls["orochi_map"]
            for orow in range(21):
                rr = orow + 1
                if rr >= nrows:
                    break
                for oc in range(26):
                    cc = boss_col + 3 + oc
                    if cc < ncols:
                        amap[rr][cc] = omap[orow][oc]
                        set_pal(rr, cc, 2)

    # 2. Runtime backdrop painter (adv_paint_backdrop_b10 in src/adv_bg_b10.c)
    # Skipped on giant BG boss arenas AND on custom CHR0 tilesets (banks 48..63) matching src/adv_decode.c
    req_tdef = THEME_BY_ID.get(stage_data.get("theme") or "")
    is_custom_theme = bool(req_tdef and req_tdef.get("custom"))
    if not is_custom_theme and not ((stage == 6 or stage == 7) and not has_portal):
        rmax = nrows - 1
        cmax = ncols - 1
        flags, prop0, prop1, prop2, prop3, tree_pal, vill_pal, hor_r = BG_RECIPES[stage]
        props = [prop0, prop1, prop2, prop3]
        if not has_portal and boss_col > 6:
            x_lim = boss_col - 2
        else:
            x_lim = (ncols - 6) if ncols > 8 else ncols

        def bg_put_fast(pr: int, pc: int, pt: int, pal: int):
            if pr <= 0 or pr >= rmax or pc <= 0 or pc >= cmax:
                return
            if amap[pr][pc] != TILE_EMPTY:
                return
            cur_p = get_pal(pr, pc)
            if cur_p != pal:
                if not tall:
                    r0 = FLAT_R0[pr]
                    c0 = pc & 0xFE
                    if amap[r0][c0] or (c0 + 1 < ncols and amap[r0][c0 + 1]):
                        return
                    if r0 < 25:
                        if amap[r0 + 1][c0] or (c0 + 1 < ncols and amap[r0 + 1][c0 + 1]):
                            return
                else:
                    sr = (pr + ARENA_ROW_OFF) % 30
                    r0 = pr - 1 if (sr & 1) else pr
                    c0 = pc & 0xFE
                    if r0 >= 0 and (amap[r0][c0] or (c0 + 1 < ncols and amap[r0][c0 + 1])):
                        return
                    if r0 + 1 < nrows and (amap[r0 + 1][c0] or (c0 + 1 < ncols and amap[r0 + 1][c0 + 1])):
                        return
                set_pal(pr, pc, pal)
            amap[pr][pc] = pt

        def bg_put2x2_flat(r: int, c: int, t0: int, t1: int, pal: int):
            if r <= 0 or r + 1 >= rmax or c <= 0 or c + 1 >= cmax:
                return
            if amap[r][c] or amap[r][c + 1] or amap[r + 1][c] or amap[r + 1][c + 1]:
                return
            set_pal(r, c, pal)
            amap[r][c] = t0
            amap[r][c + 1] = t0 + 1
            amap[r + 1][c] = t1
            amap[r + 1][c + 1] = t1 + 1

        def bg_rect_clear(r0: int, c0: int, tw: int, th: int) -> bool:
            if r0 < 2 or r0 + th >= nrows or c0 < 2 or c0 + tw + 1 >= ncols:
                return False
            for dr in range(th):
                row = amap[r0 + dr]
                for dc in range(tw):
                    if row[c0 + dc] != TILE_EMPTY:
                        return False
            return True

        def bg_solid_count(r: int, c0: int, w: int) -> int:
            if r >= nrows or c0 + w >= ncols:
                return 0
            row = amap[r]
            return sum(1 for dc in range(w) if _bg_is_solid(row[c0 + dc]))

        def bg_find_floor(col: int) -> int:
            if col < 0 or col >= ncols or nrows < 25:
                return 0
            prev_t = amap[7][col]
            for r in range(8, 25):
                cur_t = amap[r][col]
                if prev_t == 0 and _bg_is_solid(cur_t):
                    return r
                prev_t = cur_t
            return 0

        def bg_stamp_pagoda(r0: int, c0: int, top_pal: int, bot_pal: int):
            t = 0xAF
            bg_put_fast(r0, c0 + 1, t, top_pal); t += 1
            bg_put_fast(r0, c0 + 2, t, top_pal); t += 1
            for dr in range(1, 5):
                p = bot_pal if dr == 4 else top_pal
                for dc in range(4):
                    bg_put_fast(r0 + dr, c0 + dc, t, p); t += 1

        def bg_stamp_tree(r0: int, c0: int, pal: int, bot_pal: int):
            t = 0xD3
            for dr in range(3):
                for dc in range(4):
                    bg_put_fast(r0 + dr, c0 + dc, t, pal); t += 1
            bg_put_fast(r0 + 3, c0 + 1, t, bot_pal); t += 1
            bg_put_fast(r0 + 3, c0 + 2, t, bot_pal)

        def bg_stamp_rect(r0: int, c0: int, tw: int, th: int, base_t: int, pal: int):
            t = base_t
            for dr in range(th):
                for dc in range(tw):
                    bg_put_fast(r0 + dr, c0 + dc, t, pal); t += 1

        def bg_try_prop(prop: int, floor_r: int, c: int) -> int:
            share_floor = (floor_r + ARENA_ROW_OFF) & 1
            if c & 1:
                c += 1
            if prop == PROP_PAGODA:
                if floor_r >= 8 and bg_solid_count(floor_r, c, 4) == 4 and bg_rect_clear(floor_r - 6, c, 4, 6):
                    tp = 2 if stage <= 2 else 0
                    bg_stamp_pagoda(floor_r - 5, c, tp, 1 if share_floor else tp)
                    return 6
            elif prop == PROP_SHRINE:
                if floor_r >= 6 and bg_solid_count(floor_r, c, 6) == 6 and bg_rect_clear(floor_r - 4, c, 6, 4):
                    t = 0xC1
                    for dr in range(3):
                        if stage == 2 and dr < 2:
                            p = 2
                        else:
                            p = 1 if (dr == 2 and share_floor) else 0
                        for dc in range(6):
                            bg_put_fast(floor_r - 3 + dr, c + dc, t, p); t += 1
                    return 8
            elif prop == PROP_TREE:
                if floor_r >= 7 and bg_solid_count(floor_r, c, 4) == 4 and bg_rect_clear(floor_r - 5, c, 4, 5):
                    bg_stamp_tree(floor_r - 4, c, tree_pal, 1 if share_floor else tree_pal)
                    return 6
            elif prop == PROP_VILLAGE:
                if floor_r >= 5 and bg_solid_count(floor_r, c, 3) == 3 and bg_rect_clear(floor_r - 3, c, 3, 3):
                    t = 0xF5
                    for dr in range(2):
                        p = 1 if (dr == 1 and share_floor) else vill_pal
                        for dc in range(3):
                            bg_put_fast(floor_r - 2 + dr, c + dc, t, p); t += 1
                    return 5
            elif prop == PROP_BONSAI:
                h_b = 4 if (stage <= 2 and floor_r >= 7 and bg_rect_clear(floor_r - 5, c, 2, 5)) else 2
                if floor_r >= 5 and bg_solid_count(floor_r, c, 2) == 2 and (h_b == 4 or bg_rect_clear(floor_r - 3, c, 2, 3)):
                    pal_b = (0 if stage == 0 else 2) if h_b == 4 else (0 if stage <= 2 else 1)
                    t = 0xED if h_b == 4 else 0xFB
                    for dr in range(h_b):
                        p = 1 if (dr == h_b - 1 and share_floor) else pal_b
                        bg_put_fast(floor_r - h_b + dr, c, t, p); t += 1
                        bg_put_fast(floor_r - h_b + dr, c + 1, t, p); t += 1
                    return 4
            elif prop == PROP_LANTERN:
                if floor_r >= 5 and bg_solid_count(floor_r, c, 1) == 1 and bg_rect_clear(floor_r - 3, c, 1, 3):
                    pl = 0 if stage == 1 else (1 if stage == 2 else 3)
                    bg_put_fast(floor_r - 2, c, 0x7B, pl)
                    bg_put_fast(floor_r - 1, c, 0x7C, 1 if share_floor else pl)
                    return 3
            elif prop == PROP_FENCE:
                if floor_r >= 4 and bg_solid_count(floor_r, c, 4) == 4 and bg_rect_clear(floor_r - 2, c, 4, 2):
                    pf = 1 if share_floor else (0 if stage <= 2 else 3)
                    for dc in range(4):
                        bg_put_fast(floor_r - 1, c + dc, 0x7D + (dc & 1), pf)
                    return 5
            return 0

        # PASS 0: Normal Japan World (Levels 1-3) autotiling, slopes, water & ladders
        if stage <= 2 and not tall:
            # adv_nj_fill_b10 (crt0.s)
            if stage > 0:
                for c in range(1, cmax):
                    if amap[0][c] == TILE_PILLAR:
                        amap[0][c] = TILE_WOOD
                for dc in range(64):
                    adv_attrs[dc] &= 0x0F
            for r in range(2, min(10, nrows)):
                for c in range(1, cmax):
                    if amap[r][c] == TILE_MOUNT:
                        amap[r][c] = TILE_EMPTY
            for r in range(10, nrows):
                row = amap[r]
                for c in range(1, cmax):
                    t = row[c]
                    if t == 0:
                        continue
                    if t == TILE_MOUNT:
                        row[c] = TILE_EMPTY
                        continue
                    if stage == 0:
                        if t == TILE_STONE_TOP:
                            if c & 1:
                                row[c] = 0x19
                        elif t == TILE_STONE:
                            if row[c - 1] == 0:
                                row[c] = 0x1D
                            elif c + 1 < ncols and row[c + 1] == 0:
                                row[c] = 0x1E
                            else:
                                row[c] = NJ_DIRT_16X16[((r & 1) << 1) | (c & 1)]
                    else:
                        if t in (0x10, 0x11, 0x19, 0x1A):
                            idx = (c & 1) | ((r & 1) << 1) | ((((r >> 1) ^ (c >> 1)) & 1) << 2)
                            row[c] = NJ_STONE_16X16[idx]

            # Slopes + Stage 2 iron spike Pal 1
            prev_r = 0
            for dc in range(6, max(6, x_lim - 4)):
                if prev_r and _bg_is_solid(amap[prev_r][dc]) and amap[prev_r - 1][dc] == TILE_EMPTY:
                    cur_r = prev_r
                else:
                    cur_r = bg_find_floor(dc)
                if 10 <= cur_r <= 23:
                    if prev_r and cur_r == prev_r - 1:
                        r0_c = dc - 1
                        bg_put_fast(cur_r, r0_c, 0x8C, 1)
                        if stage == 0 and amap[cur_r][r0_c] == 0x8C:
                            amap[prev_r][r0_c] = TILE_STONE
                        cur_r = 0
                    elif prev_r and cur_r == prev_r + 1:
                        bg_put_fast(prev_r, dc, 0x8D, 1)
                        if stage == 0 and amap[prev_r][dc] == 0x8D:
                            amap[cur_r][dc] = TILE_STONE
                        cur_r = 0
                    elif stage == 1:
                        cur_above = amap[cur_r - 1][dc]
                        if cur_above in (TILE_SPIKE_UP, TILE_SPIKE_DN):
                            set_pal(cur_r - 1, dc, 1)
                prev_r = cur_r

            # Stage 1 pit water (rows 24..25)
            if stage == 0 and nrows >= 26:
                for dc in range(4, x_lim - 1, 2):
                    c1 = dc + 1
                    if (amap[24][dc] == 0 and amap[25][dc] == 0 and
                        amap[24][c1] == 0 and amap[25][c1] == 0 and
                        not _bg_is_solid(amap[23][dc]) and not _bg_is_solid(amap[23][c1])):
                        set_pal(24, dc, 2)
                        set_pal(25, dc, 2)
                        amap[24][dc] = TILE_ICICLE_DN
                        amap[25][dc] = TILE_ICICLE_DN
                        amap[24][c1] = TILE_ICICLE_DN
                        amap[25][c1] = TILE_ICICLE_DN

            # Stage 2 climbable wooden ladders (0x87, Pal 0)
            if stage == 1 and nrows >= 24:
                placed = 0
                last_c = 0
                for dc in range(12, max(12, x_lim - 6)):
                    if placed >= 6:
                        break
                    if dc < last_c + 18:
                        continue
                    for dr in range(9, 20):
                        if amap[dr][dc] == TILE_BRIDGE and amap[dr][dc - 1] == TILE_BRIDGE:
                            r0 = dr + 1
                            while r0 < 24 and amap[r0][dc] == TILE_EMPTY:
                                r0 += 1
                            if dr + 3 <= r0 <= dr + 6 and r0 < nrows and _bg_is_solid(amap[r0][dc]):
                                for rr in range(dr + 1, r0):
                                    bg_put_fast(rr, dc, TILE_SHOJI, 0)
                                last_c = dc
                                placed += 1
                                break

        # PASS 1: Grounded Midground Props
        p_idx = (stage + zone) & 3
        if not tall:
            c = 6
            while c < x_lim - 6:
                f_r = bg_find_floor(c)
                if f_r >= 8:
                    run_len = 0
                    while run_len < 8 and c + run_len < x_lim and _bg_is_solid(amap[f_r][c + run_len]):
                        run_len += 1
                    if run_len >= 4:
                        want_p = props[p_idx & 3]
                        step = bg_try_prop(want_p, f_r, c)
                        if not step and want_p != PROP_LANTERN:
                            step = bg_try_prop(PROP_BONSAI, f_r, c)
                        if not step:
                            step = bg_try_prop(PROP_LANTERN, f_r, c)
                        if step:
                            gap = 5 if stage in (1, 2) else 10
                            p_idx += 1
                            if c >= x_lim - step - gap - 4:
                                break
                            c += step + gap
                            continue
                c += 4

            if stage in (0, 2):
                for dc in range(9, max(9, x_lim - 4), 12):
                    f_r = bg_find_floor(dc)
                    if 10 <= f_r <= 23:
                        if stage == 0:
                            pt = (0x8F if (dc & 8) else 0x90) if (dc & 4) else 0x8E
                            pp = 0 if (dc & 4) else 3
                        else:
                            pt = TILE_LANTERN if (dc & 4) else TILE_BAMBOO_LF
                            pp = 0 if (dc & 4) else 1
                        bg_put_fast(f_r - 1, dc, pt, pp)
        else:
            for r in range(10, nrows - 3, 3):
                c = 4
                while c < ncols - 6:
                    if _bg_is_solid(amap[r][c]) and amap[r - 1][c] == TILE_EMPTY:
                        run_len = 0
                        while run_len < 6 and c + run_len < ncols and _bg_is_solid(amap[r][c + run_len]):
                            run_len += 1
                        if run_len >= 4:
                            step = bg_try_prop(props[p_idx & 3], r, c)
                            if not step:
                                step = bg_try_prop(PROP_LANTERN, r, c)
                            if step:
                                p_idx += 1
                                if c >= ncols - step - 12:
                                    break
                                c += step + 6
                                continue
                    c += 2

        # PASS 2: ONE Colossal 22x10 Mt. Fuji / Volcano behind Boss Arena
        if not has_portal and (flags & BG_F_FUJI):
            view_c = (ncols - 32) if (boss_col + 32 > ncols) else boss_col
            fc = (view_c + 5) & 0xFE
            c_end = min(ncols, view_c + 32)
            for mr in range(2, nrows):
                for mc in range(view_c, c_end):
                    if amap[mr][mc] == TILE_MOUNT:
                        amap[mr][mc] = TILE_EMPTY
            b_floor = 0
            if not tall:
                mid_c = min(ncols - 1, fc + 11)
                for rr in range(nrows - 1, 7, -1):
                    if _bg_is_solid(amap[rr][mid_c]) and not _bg_is_solid(amap[rr - 1][mid_c]):
                        b_floor = rr
                        break
                if not b_floor:
                    b_floor = 22
            else:
                bc = boss_col + 4 if (boss_col + 4 < ncols) else (ncols - 1)
                for r in range(3, nrows):
                    if _bg_is_solid(amap[r][bc]):
                        b_floor = r
                        break
                if not b_floor:
                    b_floor = 20
            r0 = (b_floor - 10) if b_floor > 12 else 2
            share_f = (b_floor + ARENA_ROW_OFF) & 1
            fmap = tbls["fuji_maps"][STAGE_FUJI_THEME[stage]]
            if 2 <= r0 and r0 + 10 < nrows and 1 <= fc and fc + 22 < ncols:
                for dr in range(10):
                    p = 1 if (dr == 9 and share_f) else 2
                    for dc in range(22):
                        t = fmap[dr][dc]
                        if t:
                            bg_put_fast(r0 + dr, fc + dc, t, p)

        if not tall:
            if flags & BG_F_MTNS:
                pal_m = 1 if stage == 0 else 2
                step_m = 18 if stage == 0 else 8
                for c in range(2, max(2, x_lim - 6), step_m):
                    f_r = bg_find_floor(c + 3)
                    if f_r < 12:
                        continue
                    odd_f = (f_r + ARENA_ROW_OFF) & 1
                    if odd_f and stage > 2:
                        continue
                    r = f_r - 2
                    if bg_solid_count(f_r, c, 6) != 6 or not bg_rect_clear(r, c, 6, 2):
                        continue
                    if not odd_f:
                        bg_put2x2_flat(r, c, 0xE1, 0xE7, pal_m)
                        bg_put2x2_flat(r, c + 2, 0xE3, 0xE9, pal_m)
                        bg_put2x2_flat(r, c + 4, 0xE5, 0xEB, pal_m)
                    else:
                        for dc in range(6):
                            bg_put_fast(r, c + dc, 0xE1 + dc, pal_m)
                        for dc in range(6):
                            amap[r + 1][c + dc] = 0xE7 + dc

            if flags & BG_F_PMIST:
                hr = hor_r - 1 if ((hor_r + ARENA_ROW_OFF) & 1) else hor_r
                for c in range(2, ncols - 2):
                    bg_put_fast(hr - 1, c, 0x90, 2)

        # PASS 3: Floating Sky Shrines (Stages 6 & 12) + Sky Wisps
        if (flags & BG_F_CLOUDS) and stage in (5, 11):
            if not tall:
                alt = 0
                c = 6 + ((stage << 2) & 6)
                if c & 1:
                    c += 1
                while c < ncols - 6:
                    r = 5 if (alt & 1) else 3
                    if bg_rect_clear(r, c, 4, 2):
                        bg_put2x2_flat(r, c, 0xED, 0xF1, 2)
                        bg_put2x2_flat(r, c + 2, 0xEF, 0xF3, 2)
                    alt += 1
                    if c >= ncols - 24:
                        break
                    c += 18
            else:
                for r in range(3, max(3, nrows - 12), 12):
                    rr = r + 1 if ((r + ARENA_ROW_OFF) & 1) else r
                    c = 6 + (((rr + (rr << 1)) + (stage << 2)) & 10)
                    if c & 1:
                        c += 1
                    while c < ncols - 6:
                        if bg_rect_clear(rr, c, 4, 2):
                            bg_stamp_rect(rr, c, 4, 2, 0xED, 2)
                        if c >= ncols - 24:
                            break
                        c += 18

        if flags & BG_F_PWISPS:
            max_r = (nrows - 6) if tall else 11
            for r in range(3, max_r, 6):
                rr = r + 1 if ((r + ARENA_ROW_OFF) & 1) else r
                for c in range(4, ncols - 4, 8):
                    bg_put_fast(rr, c, 0x8E, 2)
                    bg_put_fast(rr + 1, c + 1, 0x8F, 2)

    # Composite any editor-placed bg_stamps (built-in scenic stamps + custom grouped elements!)
    req_theme_for_stamps = stage_data.get("theme") or ""
    b_ladder_adv = get_theme_role_bounds(req_theme_for_stamps)[5]
    fuji_theme_idx = {"japan": 0, "lv2_bamboo": 0, "lv3_shrine": 0, "ice": 1, "hell": 2, "wartorn": 2, "sky": 3}.get(
        req_theme_for_stamps, STAGE_FUJI_THEME[stage]
    )
    for st in stage_data.get("bg_stamps") or []:
        sid = st.get("stamp")
        sdef = get_stamp_def(sid, req_theme_for_stamps)
        if not sdef:
            continue
        x0 = int(st.get("x", 0))
        y0 = int(st.get("y", 0))
        pal = int(st.get("pal", sdef.get("defaultPal", 0))) & 3
        is_custom_el = sid.startswith("el:") or (sid not in STAMP_BY_ID)
        if sid == "fuji":
            fmap = tbls["fuji_maps"][fuji_theme_idx]
            cells = [(dc, dr, fmap[dr][dc]) for dr in range(10) for dc in range(22) if fmap[dr][dc]]
        else:
            cells = sdef["cells"]
        for dx, dy, tidx in cells:
            rr, cc = y0 + dy, x0 + dx
            cell_fg = is_custom_el and (0x60 <= int(tidx) < b_ladder_adv)
            if 0 <= rr < nrows and 0 <= cc < ncols and (cell_fg or amap[rr][cc] == TILE_EMPTY):
                amap[rr][cc] = tidx
                set_pal(rr, cc, pal)

    # Bottom row 25 border rule from adv_load.c (legacy tilesets only; custom tilesets preserve row 25's exact palette)
    is_custom_theme_adv = bool(THEME_BY_ID.get(req_theme_for_stamps, {}).get("custom"))
    if not tall and nrows >= 26 and not is_custom_theme_adv:
        for c in range(ncols):
            if amap[25][c] != TILE_EMPTY and amap[25][c] != TILE_ICICLE_DN:
                set_pal(25, c, 1)

    bank = STAGE_CHR0_TBL[stage]
    palettes_4 = tbls["adv_pals"][stage]

    # Respect explicit theme/sky selection in editor (so switching tilesets in Adventure previews live!)
    req_theme_id = stage_data.get("theme")
    default_theme_id = adventure_io.STAGE_META[stage]["theme"] if stage < len(adventure_io.STAGE_META) else None
    if req_theme_id and req_theme_id in THEME_BY_ID and req_theme_id != default_theme_id:
        tdef = THEME_BY_ID[req_theme_id]
        bank = tdef["chr0"]
        sky_id = stage_data.get("sky") or tdef["defaultSky"]
        sky_hex = SKY_BY_ID.get(sky_id, {"hex": tdef["palettes"][0][0]})["hex"]
        palettes_4 = [[sky_hex, p[1], p[2], p[3]] for p in tdef["palettes"]]
    elif not has_portal:
        if stage == 6:
            bank = 6
        elif stage == 7:
            bank = 9

    return _render_grid_to_image(amap, get_pal, ncols, nrows, chr_bytes, bank, palettes_4)


def render_multiplayer_arena(arena_data: dict, chr_bytes: bytes, mode: str = "multiplayer") -> Image.Image:
    """Run exact load_arena_b3 + arena_apply_stamp_b3 + 2x2 NES hardware attributes."""
    tbls = _load_static_tables()
    rows = arena_data["rows"]
    nrows = len(rows)
    ncols = len(rows[0]) if nrows > 0 else ARENA_COLS

    theme_id = arena_data.get("theme") or "classic"
    theme = THEME_BY_ID.get(theme_id, BG_THEMES[0])
    bank = theme["chr0"]
    sky_id = arena_data.get("sky") or theme["defaultSky"]
    sky_hex = SKY_BY_ID.get(sky_id, {"hex": 0x0F})["hex"]
    palettes_4 = [[sky_hex, p[1], p[2], p[3]] for p in theme["palettes"]]

    amap = [[TILE_EMPTY] * ncols for _ in range(nrows)]
    attrs = bytearray(64)

    def get_pal(r: int, c: int) -> int:
        sr = r + ARENA_ROW_OFF
        aidx = ((sr >> 2) << 3) | (c >> 2)
        sh = ((sr & 2) << 1) | (c & 2)
        return (attrs[aidx] >> sh) & 3

    def set_pal(r: int, c: int, p: int):
        sr = r + ARENA_ROW_OFF
        aidx = ((sr >> 2) << 3) | (c >> 2)
        sh = ((sr & 2) << 1) | (c & 2)
        attrs[aidx] = (attrs[aidx] & ~(3 << sh)) | ((p & 3) << sh)

    for r in range(nrows):
        line = rows[r]
        for c in range(ncols):
            ch = line[c] if c < len(line) else "."
            tdef = TILE_BY_CHAR.get(ch)
            t = tdef["pt0"] if tdef else TILE_EMPTY
            amap[r][c] = t
            if t != TILE_EMPTY:
                p = _mp_tile_pal(t)
                if p != 0:
                    set_pal(r, c, p)

    # Shooting Range injects 4 destructible cracked blocks matching src/arenas.c:262-265
    if mode == "range":
        for cc, rr in ((10, 14), (10, 15), (21, 14), (21, 15)):
            if rr < nrows and cc < ncols:
                amap[rr][cc] = TILE_CRACKED
                set_pal(rr, cc, 1)

    # Composite editor-placed bg_stamps (built-in scenic stamps + custom grouped elements!)
    b_ladder_mp = get_theme_role_bounds(theme_id)[5]
    fuji_theme_idx = {"japan": 0, "lv2_bamboo": 0, "lv3_shrine": 0, "ice": 1, "hell": 2, "wartorn": 2, "sky": 3}.get(theme_id, 0)
    for st in arena_data.get("bg_stamps") or []:
        sid = st.get("stamp")
        sdef = get_stamp_def(sid, theme_id)
        if not sdef:
            continue
        x0 = int(st.get("x", 0))
        y0 = int(st.get("y", 0))
        pal = int(st.get("pal", sdef.get("defaultPal", 0))) & 3
        is_custom_el = sid.startswith("el:") or (sid not in STAMP_BY_ID)
        if sid == "fuji":
            fmap = tbls["fuji_maps"][fuji_theme_idx]
            cells = [(dc, dr, fmap[dr][dc]) for dr in range(10) for dc in range(22) if fmap[dr][dc]]
        else:
            cells = sdef["cells"]
        for dx, dy, tidx in cells:
            rr, cc = y0 + dy, x0 + dx
            cell_fg = is_custom_el and (0x60 <= int(tidx) < b_ladder_mp)
            if 0 <= rr < nrows and 0 <= cc < ncols and (cell_fg or amap[rr][cc] == TILE_EMPTY):
                amap[rr][cc] = tidx
                set_pal(rr, cc, pal)

    return _render_grid_to_image(amap, get_pal, ncols, nrows, chr_bytes, bank, palettes_4)


def prepare_all() -> int:
    """Pre-render all 22 Adventure stages + all Multiplayer arenas (+ Shooting Range) to public/rom_previews/."""
    with open(CHR_PATH, "rb") as f:
        chr_bytes = f.read()
    os.makedirs(OUT_PREVIEWS, exist_ok=True)
    count = 0

    # 1. All 22 Adventure stages
    for item in adventure_io.list_levels():
        data = adventure_io.get_level(item["id"])
        im = render_adventure_stage(data, chr_bytes)
        im.save(os.path.join(OUT_PREVIEWS, f"adv_{item['id']}.png"))
        count += 1

    # 2. All Multiplayer arenas (from arenas/registry.json)
    reg_path = os.path.join(ARENAS_DIR, "registry.json")
    with open(reg_path, "r", encoding="utf-8") as f:
        reg = json.load(f)
    for aid in reg.get("arenas", []):
        ap = os.path.join(ARENAS_DIR, f"{aid}.json")
        if not os.path.exists(ap):
            continue
        with open(ap, "r", encoding="utf-8") as f:
            adata = json.load(f)
        render_multiplayer_arena(adata, chr_bytes, mode="multiplayer").save(
            os.path.join(OUT_PREVIEWS, f"mp_{aid}.png")
        )
        count += 1
        if aid == "dojo":
            render_multiplayer_arena(adata, chr_bytes, mode="range").save(
                os.path.join(OUT_PREVIEWS, "range_dojo.png")
            )
            count += 1

    return count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare-all", action="store_true")
    ap.add_argument("--render-json", metavar="JSON_PATH")
    ap.add_argument("--out", metavar="PNG_PATH")
    args = ap.parse_args()

    if args.prepare_all:
        n = prepare_all()
        print(f"Prepared {n} ROM-exact level previews in {os.path.relpath(OUT_PREVIEWS, REPO_ROOT)}")
    elif args.render_json and args.out:
        with open(CHR_PATH, "rb") as f:
            chr_bytes = f.read()
        with open(args.render_json, "r", encoding="utf-8") as f:
            payload = json.load(f)
        mode = payload.get("editorMode") or payload.get("mode") or "multiplayer"
        arena = payload.get("arena", payload)
        if mode == "adventure" or arena.get("mode") == "adventure":
            im = render_adventure_stage(arena, chr_bytes)
        else:
            im = render_multiplayer_arena(arena, chr_bytes, mode=mode)
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        im.save(args.out)
    else:
        ap.error("Specify --prepare-all or (--render-json and --out)")


if __name__ == "__main__":
    main()
