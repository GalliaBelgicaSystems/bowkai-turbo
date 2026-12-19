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
TILE_SPIKE_L     = 0x0B
TILE_SPIKE_R     = 0x0C
TILE_CRUMBLE     = 0x0D
TILE_ICE         = 0x0E
TILE_SPRING      = 0x0F
TILE_RAW_SPR_R   = 0x05
TILE_RAW_SPR_L   = 0x07
TILE_STONE_TOP   = 0x10
TILE_STONE       = 0x11
TILE_WOOD        = 0x12
TILE_BRIDGE      = 0x13
TILE_SPIKE_UP    = 0x14
TILE_SPIKE_DN    = 0x15
TILE_PILLAR      = 0x16
TILE_PORTAL      = 0x17
TILE_CRACKED     = 0x18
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
TILE_TARGET      = 0x8C
TILE_GATE        = 0x8D
TILE_GATE_OPEN   = 0x8E

# Bank 12 custom-biome auto-skinner tables (exact match to src/adv_stamps_b12.c)
B12_CLS = [
    0, 0, 0, 0, 0, 8, 0, 8,  0, 0, 0, 7, 7, 8, 8, 8,
    1, 2, 2, 3, 5, 6, 2, 8,  4, 1, 2, 1, 2, 1, 2, 6,
]
B12_FUJI_CELLS = [
    (3, 0, 201), (4, 0, 202),
    (3, 1, 203), (4, 1, 204), (5, 1, 205),
    (2, 2, 206), (3, 2, 207), (4, 2, 208), (5, 2, 209),
    (0, 3, 210), (1, 3, 211), (2, 3, 212), (3, 3, 213), (4, 3, 214), (5, 3, 215), (6, 3, 216), (7, 3, 217),
    (0, 4, 218), (1, 4, 219), (2, 4, 220), (3, 4, 221), (4, 4, 221), (5, 4, 219), (6, 4, 222), (7, 4, 223),
    (0, 5, 224), (1, 5, 225), (2, 5, 225), (3, 5, 225), (4, 5, 225), (5, 5, 225), (6, 5, 225), (7, 5, 226),
    (0, 6, 225), (1, 6, 225), (2, 6, 225), (3, 6, 225), (4, 6, 225), (5, 6, 225), (6, 6, 225), (7, 6, 225),
    (0, 7, 225), (1, 7, 225), (2, 7, 225), (3, 7, 225), (4, 7, 225), (5, 7, 225), (6, 7, 225), (7, 7, 225),
]
B12_TREE_CELLS = [
    (0, 0, 149), (1, 0, 150), (2, 0, 151), (3, 0, 152),
    (0, 1, 153), (1, 1, 154), (2, 1, 155), (3, 1, 156),
    (0, 2, 157), (1, 2, 158), (2, 2, 159), (3, 2, 160),
    (1, 3, 161), (2, 3, 162),
]
B12_TORII_CELLS = [
    (0, 0, 163), (1, 0, 164), (2, 0, 165),
    (0, 1, 166), (2, 1, 167),
    (0, 2, 168), (2, 2, 169),
]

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
STAGE_CHR0_TBL = [48, 48, 48, 51, 51, 51, 52, 52, 52, 53, 53, 53]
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
    if ch == "<": return TILE_SPIKE_L
    if ch == ">": return TILE_SPIKE_R
    if ch == "C": return TILE_CRUMBLE
    if ch == "I": return TILE_ICE
    if ch == "S": return TILE_SPRING
    if ch == "}": return TILE_RAW_SPR_R
    if ch == "{": return TILE_RAW_SPR_L
    if ch == "G": return TILE_TARGET
    if ch == "D": return TILE_GATE
    if ch == "d": return TILE_GATE_OPEN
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
    if (t == TILE_STONE_TOP or t == TILE_STONE or (TILE_CRACKED <= t <= TILE_SAND_FILL) or
        t in (TILE_BAMBOO, TILE_BAMBOO_LF, TILE_MOUNT, TILE_CRUMBLE)):
        return 1
    if ((TILE_SPIKE_UP <= t <= TILE_PORTAL) or t == TILE_ICICLE_DN or
        t in (TILE_SPIKE_L, TILE_SPIKE_R, TILE_ICE, TILE_GATE)):
        return 2
    if t in (0x06, 0x04, 0x09, TILE_SPRING, TILE_RAW_SPR_R, TILE_RAW_SPR_L, TILE_TARGET):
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


def _render_grid_to_image(
    amap,
    get_attr_pal,
    ncols: int,
    nrows: int,
    chr_bytes: bytes,
    bank: int,
    palettes_4,
    boss_bank: int = None,
    boss_split_col: int = None,
    boss_palettes_4=None,
) -> Image.Image:
    get_img = _decode_bank_tiles(chr_bytes, bank, palettes_4)
    get_boss_img = (
        _decode_bank_tiles(chr_bytes, boss_bank, boss_palettes_4 or palettes_4)
        if (boss_bank is not None and boss_split_col is not None and boss_bank != bank)
        else None
    )
    sky_rgb = NES_RGB.get(palettes_4[0][0], (10, 10, 14))
    out = Image.new("RGB", (ncols * 8, nrows * 8), sky_rgb)
    if boss_palettes_4 is not None and boss_split_col is not None and boss_split_col < ncols:
        boss_sky_rgb = NES_RGB.get(boss_palettes_4[0][0], (10, 10, 14))
        out.paste(boss_sky_rgb, (boss_split_col * 8, 0, ncols * 8, nrows * 8))
    for r in range(nrows):
        row = amap[r]
        py = r * 8
        for c in range(ncols):
            t = row[c]
            if t == 0:
                continue
            p = get_attr_pal(r, c)
            img_fn = get_boss_img if (get_boss_img is not None and c >= boss_split_col) else get_img
            out.paste(img_fn(t, p), (c * 8, py))
    return out


def _adv_skin_custom_b12(
    amap,
    set_pal,
    stage: int,
    has_portal: bool,
    boss_col: int,
    ncols: int,
    nrows: int,
    checkpoints,
    do_scenery: bool = True,
    is_simple: bool = False,
    is_ice: bool = False,
    is_hell: bool = False,
    is_para: bool = False,
    wanted_pal=None,
    cell_src=None,
):
    """Exact Python port of adv_skin_ice_b12() in src/adv_stamps_b12.c (Banks 48/50/51/52/53/58/59)."""
    tall = nrows > 26
    skin_cols = boss_col if (not has_portal and stage in (6, 7) and 0 < boss_col < ncols) else ncols
    r_top_min = nrows
    r_top_max = 0

    def note_cell(py: int, px: int, pal: int, src: str):
        if wanted_pal is not None:
            wanted_pal[py][px] = pal
        if cell_src is not None:
            cell_src[py][px] = src

    def clear_cell(py: int, px: int):
        if wanted_pal is not None:
            wanted_pal[py][px] = -1
        if cell_src is not None:
            cell_src[py][px] = ""

    def is_ice_gnd(x: int) -> bool:
        return (0x60 <= x <= 0x67) or x == TILE_ICE

    def cst_put(py: int, px: int, tid: int, fl: int, src: str = "b12:scenery"):
        if px < 0 or px >= ncols or py < 0 or py >= nrows:
            return
        if not (fl & 0x80) and amap[py][px] != TILE_EMPTY:
            return
        amap[py][px] = tid
        set_pal(py, px, fl & 3)
        note_cell(py, px, fl & 3, src)

    def rect_clear(r0: int, c0: int, w: int, h: int) -> bool:
        if r0 < 2 or r0 + h >= nrows or c0 < 2 or c0 + w >= ncols:
            return False
        for dy in range(h):
            row = amap[r0 + dy]
            for dx in range(w):
                if row[c0 + dx] != TILE_EMPTY:
                    return False
        return True

    def stamp_tbl(tbl, r0: int, c0: int, pal: int, src: str = "b12:scenery"):
        for dx, dy, tid in tbl:
            cst_put(r0 + dy, c0 + dx, tid, pal, src)

    # Pass 1: Convert base RLE tiles to custom bank 0x60..0xFF tiles + 4-role biome palettes
    for rw in range(nrows):
        odd_sr = (rw + ARENA_ROW_OFF) & 1
        f0 = 0x66 if (rw & 3) == 3 else (0x65 if (rw & 1) else 0x64)
        f1 = 0x66 if (rw & 3) == 3 else (0x64 if (rw & 1) else 0x65)
        lpal = 0xFF
        lt = TILE_STONE
        row = amap[rw]
        for c in range(skin_cols):
            t = row[c]
            if not t:
                lt = 0
                lpal = 0xFF
                continue
            if t in (TILE_TARGET, TILE_GATE):
                nt = 0x1D if t == TILE_TARGET else 0x1E
                row[c] = nt
                lt = nt
                pal = 1 if is_para else 3
                set_pal(rw, c, pal)
                note_cell(rw, c, pal, "drill_sw:G" if t == TILE_TARGET else "drill_door:D")
                lpal = pal
                continue
            if t < 32:
                cls = B12_CLS[t]
                if cls == 2:
                    if is_simple:
                        up = amap[rw - 1][c] if rw > 0 else 0
                        if up in (0x60, 0x61):
                            row[c] = 0x63 if (c & 1) else 0x62
                        else:
                            row[c] = 0x61 if (c & 1) else 0x60
                        lt = 0x60
                        pal = 2
                        note_cell(rw, c, 2, "fill:%")
                    elif is_ice or is_hell or is_para:
                        row[c] = (0x67 if (c & 1) else 0x66) if (rw & 1) else (0x65 if (c & 1) else 0x64)
                        lt = 0x64
                        pal = 1
                        note_cell(rw, c, 1, "fill:%")
                        if c & 1:
                            if lpal == 1:
                                continue
                        elif odd_sr and rw > 0:
                            rt = amap[rw - 1][c]
                            if 0x60 <= rt <= 0x67:
                                lpal = 1
                                continue
                    else:
                        row[c] = f1 if (c & 1) else f0
                        lt = 0x64
                        pal = 2
                        note_cell(rw, c, 2, "fill:%")
                        if c & 1:
                            if lpal == 2:
                                continue
                        elif odd_sr and rw > 0:
                            rt = amap[rw - 1][c]
                            if 0x64 <= rt <= 0x66:
                                lpal = 2
                                continue
                elif cls == 1:
                    if rw < r_top_min:
                        r_top_min = rw
                    if rw > r_top_max:
                        r_top_max = rw
                    if is_simple:
                        row[c] = 0x61 if (c & 1) else 0x60
                        lt = 0x60
                        pal = 2
                        note_cell(rw, c, 2, "top:#")
                    else:
                        rt = row[c + 1] if (c + 1 < skin_cols) else TILE_STONE
                        if not lt and rt:
                            row[c] = 0x62
                        elif not rt and lt:
                            row[c] = 0x63
                        else:
                            row[c] = 0x61 if (c & 1) else 0x60
                        lt = 0x60
                        pal = 1
                        note_cell(rw, c, 1, "top:#")
                elif cls == 3:
                    rt = row[c + 1] if (c + 1 < skin_cols) else 0
                    if lt < 0x6D or lt > 0x70:
                        t0 = 0
                    elif rt != TILE_BRIDGE:
                        t0 = 3
                    else:
                        t0 = 2 if (c & 1) else 1
                    row[c] = 0x6D + t0
                    lt = row[c]
                    pal = 3 if is_ice else (2 if is_simple else (1 if is_para else 0))
                    note_cell(rw, c, pal, "bridge:-")
                    if not is_simple and rw + 1 < nrows and not amap[rw + 1][c]:
                        if (not is_ice and not is_hell and not is_para) or not odd_sr or rw + 2 >= nrows or not amap[rw + 2][c]:
                            amap[rw + 1][c] = 0xAE + t0
                            set_pal(rw + 1, c, pal)
                            note_cell(rw + 1, c, pal, "bridge_under:-")
                elif cls == 4:
                    row[c] = (0x6C if (c & 1) else 0x6B) if (rw & 1) else (0x6A if (c & 1) else 0x69)
                    lt = 0x69
                    pal = 3 if is_ice else (0 if is_hell else (1 if is_para else 2))
                    note_cell(rw, c, pal, "cracked:*")
                elif cls == 5:
                    if is_hell and rw == nrows - 1:
                        row[c] = 0x84 if (c & 1) else 0x83
                        lt = 0x83
                        pal = 3
                        note_cell(rw, c, 3, "hell_lava:^")
                    elif is_para and (
                        rw == nrows - 1
                        or (c > 0 and row[c - 1] in (0x83, 0x84))
                        or (c + 1 < skin_cols and row[c + 1] == 0x14)
                    ):
                        row[c] = 0x84 if (c & 1) else 0x83
                        lt = 0x83
                        pal = 1
                        note_cell(rw, c, 1, "para_gold_lava:^")
                    else:
                        row[c] = 0x8B
                        lt = 0x8B
                        pal = 0 if is_simple else 1
                        note_cell(rw, c, pal, "spike_up:^")
                elif cls == 6:
                    row[c] = 0x8C
                    lt = 0x8C
                    pal = 0 if is_simple else 1
                    note_cell(rw, c, pal, "spike_dn:v")
                elif cls == 7:
                    lt = t
                    pal = 0 if is_simple else 1
                    note_cell(rw, c, pal, "spike_lr")
                elif cls == 8:
                    lt = t
                    if (is_simple or ((is_ice or is_hell or is_para) and not tall)) and t == TILE_PORTAL:
                        pal = 1 if (is_hell or is_para) else 0
                    elif (is_simple or is_ice or is_hell or is_para) and t in (TILE_SPRING, TILE_RAW_SPR_R, TILE_RAW_SPR_L):
                        if is_ice and t == TILE_SPRING and rw + 1 < nrows and not amap[rw + 1][c]:
                            rt = row[c + 1] if (c + 1 < skin_cols) else 0
                            if (rt < 32 and B12_CLS[rt] in (1, 2)) or (0x60 <= rt <= 0x68):
                                row[c] = TILE_RAW_SPR_L
                                lt = TILE_RAW_SPR_L
                            elif lt in (0x60, 0x64):
                                row[c] = TILE_RAW_SPR_R
                                lt = TILE_RAW_SPR_R
                        pal = 2 if is_para else 3
                    elif is_para:
                        pal = 1
                    elif is_ice or is_hell:
                        pal = 3 if t == TILE_CRUMBLE else (1 if (t == TILE_ICE or (is_hell and t == TILE_PORTAL)) else 0)
                    else:
                        pal = 2 if (is_simple and t == TILE_CRUMBLE) else 0
                    lbl8 = {
                        TILE_CRUMBLE: "crumble:C",
                        TILE_ICE: "ice:I",
                        TILE_SPRING: "spring:S",
                        TILE_PORTAL: "portal:O",
                    }.get(t, f"t:0x{t:02X}")
                    note_cell(rw, c, pal, lbl8)
                else:
                    row[c] = TILE_EMPTY
                    clear_cell(rw, c)
                    lt = 0
                    lpal = 0xFF
                    continue
                if not (c & 1) or pal != lpal:
                    set_pal(rw, c, pal)
                    lpal = pal
            elif t < 0x60 or (0x80 <= t < 0xAE):
                row[c] = TILE_EMPTY
                clear_cell(rw, c)
                lt = 0
                lpal = 0xFF
            else:
                lt = t

    # Pass 2: Auto-place 45-degree slopes (0x8D '/' & 0x8E '\') on clean 1-tile steps
    b12_lim = (ncols - 6) if ncols > 6 else 0
    if has_portal:
        if ncols > 16:
            b12_lim = ncols - 16
    elif boss_col > 6 and (boss_col - 2) < b12_lim:
        b12_lim = boss_col - 2
    if r_top_min <= r_top_max:
        r_start = (r_top_min - 1) if r_top_min > 3 else 3
        r_end = r_top_max if r_top_max < nrows - 2 else (nrows - 2)
        if tall and not has_portal and r_start < 16:
            r_start = 16
        for rw in range(r_start, r_end):
            for c in range(6, b12_lim):
                t = amap[rw + 1][c]
                if (t & 0xFC) != 0x60:
                    continue
                if amap[rw][c] or amap[rw - 1][c]:
                    continue
                rt = amap[rw][c + 1] if c + 1 < ncols else 0
                lt = amap[rw][c - 1]
                if not lt and is_ice_gnd(rt) and not amap[rw - 1][c + 1]:
                    amap[rw][c] = 0x8D
                    spal = 2 if is_simple else 1
                    set_pal(rw, c, spal)
                    note_cell(rw, c, spal, "b12:slope_up")
                elif not rt and is_ice_gnd(lt) and not amap[rw - 1][c - 1]:
                    amap[rw][c] = 0x8E
                    spal = 2 if is_simple else 1
                    set_pal(rw, c, spal)
                    note_cell(rw, c, spal, "b12:slope_dn")

    # Pass 3: 2x2 attribute-aligned scenery (Fuji/volcano, distant mountains, trees, vignettes)
    if do_scenery and not ((is_ice or is_hell or is_para) and not tall):
        if not tall and not is_simple:
            c_end = min(224, (b12_lim - 12) if b12_lim > 12 else 0)
            for c in range(10, c_end, 20):
                if ((c >> 4) & 3) == 1 and rect_clear(14, c, 8, 8):
                    stamp_tbl(B12_FUJI_CELLS, 14, c, 0, "b12:fuji")
                elif (
                    nrows > 22
                    and c + 2 < ncols
                    and is_ice_gnd(amap[22][c])
                    and is_ice_gnd(amap[22][c + 2])
                    and rect_clear(20, c, 4, 2)
                ):
                    cst_put(20, c, 0xF0, 2, "b12:mtn")
                    cst_put(20, c + 1, 0xF1, 2, "b12:mtn")
                    cst_put(20, c + 2, 0xEF, 2, "b12:mtn")
                    cst_put(21, c, 0xE1, 2, "b12:mtn")
                    cst_put(21, c + 1, 0xE1, 2, "b12:mtn")
                    cst_put(21, c + 2, 0xE1, 2, "b12:mtn")

        if not is_para and r_top_min <= r_top_max:
            c_end = min(230, (b12_lim - 8) if b12_lim > 8 else 0)
            r_s3 = (r_top_min | 1) if r_top_min >= 7 else 7
            r_end = (r_top_max + 1) if (r_top_max + 1 < nrows - 2) else (nrows - 2)
            c_step = 16 if tall else 20
            for c in range(12, c_end, c_step):
                c2 = c & 0xFE
                kind = (c2 >> 3) & 3
                for rw in range(r_s3, r_end, 2):
                    if (c2 + 3 < ncols and
                        is_ice_gnd(amap[rw][c2]) and is_ice_gnd(amap[rw][c2 + 1]) and
                        is_ice_gnd(amap[rw][c2 + 2]) and is_ice_gnd(amap[rw][c2 + 3])):
                        if is_simple:
                            if kind in (0, 2) and rect_clear(rw - 4, c2, 4, 4):
                                stamp_tbl(B12_TREE_CELLS, rw - 4, c2, 3, "b12:tree")
                                break
                        elif is_ice or is_hell:
                            spal = 1 if is_hell else 0
                            if kind == 0 and rect_clear(rw - 4, c2, 4, 4):
                                stamp_tbl(B12_TREE_CELLS, rw - 4, c2, spal, "b12:tree")
                                break
                            elif kind in (1, 2) and rect_clear(rw - 2, c2, 4, 2):
                                cst_put(rw - 2, c2 + 1, 0xFE, spal, "b12:pagoda")
                                cst_put(rw - 1, c2, 0xEC, spal, "b12:cabin")
                                cst_put(rw - 1, c2 + 1, 0xFF, spal, "b12:pagoda")
                                cst_put(rw - 1, c2 + 2, 0xEE, spal, "b12:pagoda")
                                cst_put(rw - 1, c2 + 3, 0xED, spal, "b12:tree_sm")
                                break
                            elif rect_clear(rw - 2, c2, 4, 2):
                                cst_put(rw - 1, c2, 0xFC, spal, "b12:mtn")
                                cst_put(rw - 1, c2 + 1, 0xFA, spal, "b12:mtn")
                                cst_put(rw - 1, c2 + 2, 0xFB, spal, "b12:mtn")
                                cst_put(rw - 1, c2 + 3, 0xFD, spal, "b12:mtn")
                                break
                        elif kind == 0 and rect_clear(rw - 4, c2, 4, 4):
                            stamp_tbl(B12_TREE_CELLS, rw - 4, c2, 3, "b12:tree")
                            break
                        elif kind == 1 and rect_clear(rw - 2, c2, 4, 2):
                            cst_put(rw - 1, c2, 0xEE, 3, "b12:pagoda")
                            cst_put(rw - 1, c2 + 1, 0xEB, 3, "b12:torii_sm")
                            cst_put(rw - 1, c2 + 2, 0xED, 3, "b12:tree_sm")
                            break
                        elif kind == 2 and rect_clear(rw - 2, c2, 4, 2):
                            cst_put(rw - 1, c2, 0xED, 3, "b12:tree_sm")
                            cst_put(rw - 1, c2 + 1, 0xEE, 3, "b12:pagoda")
                            cst_put(rw - 1, c2 + 2, 0xEC, 3, "b12:cabin")
                            break
                        elif rect_clear(rw - 2, c2, 4, 2):
                            cst_put(rw - 1, c2, 0xF0, 2, "b12:mtn")
                            cst_put(rw - 1, c2 + 1, 0xF1, 2, "b12:mtn")
                            cst_put(rw - 1, c2 + 2, 0xEB, 3, "b12:torii_sm")
                            break

    # Pass 4: Stamp Torii Checkpoint gates at chk1, chk2, chk3
    t_pal = 2 if is_para else 3
    for chk in checkpoints:
        if not chk or len(chk) < 2:
            continue
        cx_px, cy_px = int(chk[0]), int(chk[1])
        if not cx_px or cy_px < 34:
            continue
        cc = cx_px >> 3
        fr = (cy_px - 10) >> 3
        if cc < 1 or cc + 1 >= ncols or fr < 3 or fr >= nrows:
            continue
        c0 = cc - 1
        r0 = fr - 3
        for dx, dy, tid in B12_TORII_CELLS:
            rr, px = r0 + dy, c0 + dx
            if 0 <= rr < nrows and 0 <= px < ncols and amap[rr][px] == TILE_EMPTY:
                cst_put(rr, px, tid, t_pal, "chk:torii")
        if 0 <= fr - 1 < nrows and amap[fr - 1][cc] == TILE_EMPTY:
            set_pal(fr - 1, cc, t_pal)


def _diagnose_bleed(cells, actual_pal: int, attr_by: int) -> str:
    """Produce a concise, actionable cause & fix hint for a 2x2 NES attribute block palette clash."""
    srcs = [c["src"] for c in cells]
    pals = sorted({c["wanted_pal"] for c in cells})
    if len(pals) == 1 and pals[0] != actual_pal:
        return (
            f"Tall-stage 30-row nametable wrap: block wants P{pals[0]} "
            f"but row +/-30 shares the same static NT attribute byte and writes P{actual_pal}."
        )
    if any(s == "top:#" for s in srcs) and any(s == "fill:%" for s in srcs):
        top_rows = sorted({c["y"] for c in cells if c["src"] == "top:#"})
        r_str = ",".join(str(r) for r in top_rows)
        return f"Grass/ground top '#' (P1) on odd row {r_str} shares 2x2 attr block with fill '%' (P2) below -> top bleeds P2; shift ledge to an even row (or use el:ground_2x1 on odd row)."
    if any(s == "chk:torii" for s in srcs):
        return f"Torii checkpoint (P3) shares 2x2 attr block with adjacent tile(s) ({'/'.join(f'P{p}' for p in pals)}) -> shift checkpoint X/floor row to 2x2 boundary."
    if any(s.startswith("bridge") for s in srcs):
        return f"1-way bridge/underside (P0) shares 2x2 attr block with non-P0 tile(s) -> leave 1 tile clearance or align bridge to even screen row."
    if any(s.startswith("b12:") for s in srcs):
        return f"Procedural scenery tile shares 2x2 attr block with foreground terrain ({'/'.join(f'P{p}' for p in pals)})."
    return f"2x2 attr block mixes palettes {' + '.join(f'P{p}' for p in pals)} (ROM renders P{actual_pal})."


def _collect_palette_bleeds(amap, wanted_pal, cell_src, get_pal, ncols: int, nrows: int):
    """Inspect every 2x2 NES attribute block and return all real palette clashes/bleeds."""
    blocks = {}
    for r in range(nrows):
        sr = r + ARENA_ROW_OFF
        by = sr >> 1
        row_t = amap[r]
        row_w = wanted_pal[r]
        row_s = cell_src[r]
        for c in range(ncols):
            t = row_t[c]
            if t == TILE_EMPTY:
                continue
            wp = row_w[c]
            if wp < 0:
                continue
            ap = get_pal(r, c)
            bx = c >> 1
            blocks.setdefault((bx, by), []).append({
                "x": c,
                "y": r,
                "sr": sr,
                "tile": f"0x{t:02X}",
                "src": row_s[c] or f"0x{t:02X}",
                "wanted_pal": wp,
                "actual_pal": ap,
                "bleeding": wp != ap,
            })

    clashes = []
    for (bx, by), cells in sorted(blocks.items()):
        wanted_set = sorted({c["wanted_pal"] for c in cells})
        bleeding = [c for c in cells if c["bleeding"]]
        if len(wanted_set) > 1 or bleeding:
            actual_pal = cells[0]["actual_pal"]
            clashes.append({
                "attr_block_x": bx,
                "attr_block_y": by,
                "col_range": [bx * 2, bx * 2 + 1],
                "row_range": [by * 2 - ARENA_ROW_OFF, by * 2 + 1 - ARENA_ROW_OFF],
                "palettes": wanted_set,
                "actual_pal": actual_pal,
                "bleeding_count": len(bleeding),
                "cause": _diagnose_bleed(cells, actual_pal, by),
                "cells": cells,
            })
    return clashes


def simulate_adventure_stage(stage_data: dict):
    """Run exact adv_decode_bank4 + adv_paint_backdrop_b10 + adv_skin_ice_b12 + bg_stamps.

    Returns a dict with amap, wanted_pal, cell_src, get_pal, ncols, nrows, bank, palettes_4,
    boss_bank, boss_split_col, theme_id, is_custom_theme.
    """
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
    wanted_pal = [[-1] * ncols for _ in range(nrows)]
    cell_src = [[""] * ncols for _ in range(nrows)]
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
            ch = line[c] if c < len(line) else "."
            t = _u_char_to_tile(stage, ch)
            amap[r][c] = t
            if t != TILE_EMPTY:
                p2 = _u_tile_pal(t)
                wanted_pal[r][c] = p2
                cell_src[r][c] = ch
                if p2 != 0:
                    set_pal(r, c, p2)

    # Giant BG bosses on Stage 7 Z1 (Gashadokuro) & Stage 8 Z1 (Yamata-no-Orochi)
    if (stage == 6 or stage == 7) and not has_portal:
        for orow in range(1, min(22, nrows)):
            for oc in range(boss_col + 1, min(boss_col + 31, ncols)):
                amap[orow][oc] = TILE_EMPTY
                wanted_pal[orow][oc] = -1
                cell_src[orow][oc] = ""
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
                        if amap[rr][cc] != TILE_EMPTY:
                            wanted_pal[rr][cc] = 3
                            cell_src[rr][cc] = "boss:gasha"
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
                        if amap[rr][cc] != TILE_EMPTY:
                            wanted_pal[rr][cc] = 2
                            cell_src[rr][cc] = "boss:orochi"
                        set_pal(rr, cc, 2)

    # 2. Resolve canonical theme, CHR0 bank, and palettes (100% identical to ROM!)
    req_theme_id, bank, palettes_4, _ = adventure_io.resolve_adventure_render_config(
        stage, zone, stage_data.get("theme"), stage_data.get("sky")
    )
    req_tdef = THEME_BY_ID.get(req_theme_id)
    is_custom_theme = bool(req_tdef and req_tdef.get("custom"))

    # Runtime backdrop painter (adv_paint_backdrop_b10 in src/adv_bg_b10.c)
    # Skipped on giant BG boss arenas AND on custom CHR0 tilesets (banks 48..63) matching src/adv_decode.c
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

    # 3. Bank 12 custom-biome auto-skinner (adv_skin_ice_b12 in src/adv_stamps_b12.c)
    bg_stamps = stage_data.get("bg_stamps") or []
    do_scenery = adventure_io.should_auto_scenery(
        stage_data, is_override=bool(stage_data.get("has_override"))
    )
    if is_custom_theme and adventure_io.should_auto_skin_custom(rows, bg_stamps, req_theme_id):
        _adv_skin_custom_b12(
            amap,
            set_pal,
            stage,
            has_portal,
            boss_col,
            ncols,
            nrows,
            (stage_data.get("checkpoint"), stage_data.get("checkpoint2"), stage_data.get("checkpoint3")),
            do_scenery=do_scenery,
            is_simple=(bank >= 58),
            is_ice=(bank == 51),
            is_hell=(bank == 52),
            is_para=(bank == 53),
            wanted_pal=wanted_pal,
            cell_src=cell_src,
        )

    # 4. Composite any editor-placed bg_stamps (built-in scenic stamps + custom grouped elements!)
    fuji_theme_idx = {"japan": 0, "lv2_bamboo": 0, "lv3_shrine": 0, "ice": 1, "hell": 2, "wartorn": 2, "sky": 3}.get(
        req_theme_id, STAGE_FUJI_THEME[stage]
    )
    for st in bg_stamps:
        sid = st.get("stamp")
        sdef = get_stamp_def(sid, req_theme_id)
        if not sdef:
            continue
        x0 = int(st.get("x", 0))
        y0 = int(st.get("y", 0))
        pal = int(st.get("pal", sdef.get("defaultPal", 0))) & 3
        is_custom_el = sid.startswith("el:") or ("role" in sdef) or (sid not in STAMP_BY_ID)
        is_bg_decor = is_custom_el and sdef.get("role") == "decor"
        if sid == "fuji":
            fmap = tbls["fuji_maps"][fuji_theme_idx]
            cells = [(dc, dr, fmap[dr][dc]) for dr in range(10) for dc in range(22) if fmap[dr][dc]]
        else:
            cells = sdef["cells"]
        for dx, dy, tidx in cells:
            rr, cc = y0 + dy, x0 + dx
            cell_fg = False if is_bg_decor else (is_custom_el and int(tidx) >= 0x60)
            if 0 <= rr < nrows and 0 <= cc < ncols and (cell_fg or amap[rr][cc] == TILE_EMPTY):
                amap[rr][cc] = tidx
                set_pal(rr, cc, pal)
                wanted_pal[rr][cc] = pal
                cell_src[rr][cc] = sid

    # 5. Bank 58/59 v6 Grand Multi-Row Layered Coastal Panorama + Hokusai Cloud Rings + Waterfall
    #    (exact 1-to-1 mirror of adv_paint_simple_horizon_b12 in src/adv_stamps_b12.c)
    if is_custom_theme and bank >= 58 and nrows == 26:
        is_spider = (bank == 59)
        max_c = ncols & 0xFE
        if is_spider:
            max_c = min(max_c, 196)
        elif not has_portal and stage == 1 and 0 < boss_col < max_c:
            max_c = boss_col & 0xFE
        nbx = max_c >> 1

        def _is_pal0_tile(tv: int) -> bool:
            return (
                tv == 0 or tv == TILE_PORTAL or tv == TILE_SPIKE_L or tv == TILE_SPIKE_R or
                (0x7B <= tv <= 0x82) or tv in (0x8B, 0x8C) or
                tv in (0xB4, 0xB5) or (0xC7 <= tv <= 0xCA)
            )

        def _is_kirby_gnd(tv: int) -> bool:
            return 0x60 <= tv <= 0x68

        def _is_gnd_or_slope(tv: int) -> bool:
            return (0x60 <= tv <= 0x68) or tv in (0x8D, 0x8E)

        def _is_cobble_brk(tv: int) -> bool:
            return 0x69 <= tv <= 0x6C

        def _blk_pure_gnd(r0: int, c0: int) -> bool:
            sr = r0 + ARENA_ROW_OFF
            ar = (sr & 0xFE) - ARENA_ROW_OFF
            ac = c0 & 0xFE
            for dr in (0, 1):
                rr = ar + dr
                if rr < 0 or rr >= nrows:
                    continue
                for dc in (0, 1):
                    cc = ac + dc
                    if cc < ncols:
                        tv = amap[rr][cc]
                        if tv and not _is_gnd_or_slope(tv):
                            return False
            return True

        def _is_upper_for(tv: int) -> bool:
            return tv in (0x24, 0x25, 0xAF, 0xB1, 0xBB, 0xBC, 0xC2, 0xC3, 0xC4, 0xC5, 0xC6)

        def _is_2x2_empty(r0: int, c0: int) -> bool:
            return (
                amap[r0][c0] == 0 and amap[r0][c0 + 1] == 0 and
                amap[r0 + 1][c0] == 0 and amap[r0 + 1][c0 + 1] == 0
            )

        def _span_clear(r0: int, c0: int, nblk: int) -> bool:
            return all(_is_2x2_empty(r0, c0 + (i << 1)) for i in range(nblk))

        def _put_row_span(r0: int, c0: int, src, pal: int, label: str):
            for i, tv in enumerate(src):
                if tv:
                    amap[r0][c0 + i] = tv
                    wanted_pal[r0][c0 + i] = pal
                    cell_src[r0][c0 + i] = label
                    if not (i & 1) or not src[i - 1]:
                        set_pal(r0, c0 + i, pal)

        def _put_2x2(r0: int, c0: int, t4, pal: int, src: str):
            amap[r0][c0] = t4[0]
            amap[r0][c0 + 1] = t4[1]
            amap[r0 + 1][c0] = t4[2]
            amap[r0 + 1][c0 + 1] = t4[3]
            set_pal(r0, c0, pal)
            for dr in (0, 1):
                for dc in (0, 1):
                    if t4[dr * 2 + dc] != 0:
                        wanted_pal[r0 + dr][c0 + dc] = pal
                        cell_src[r0 + dr][c0 + dc] = src

        mega_r13 = (0,0,0,0x27,0x28,0,0,0, 0,0, 0,0,0,0xCD,0xCE,0xCF,0xD0,0,0,0)
        mega_r14 = (0,0,0xCD,0x29,0x01,0xD0,0,0, 0,0, 0,0,0x2A,0x3B,0x3B,0x3B,0x3B,0x3C,0,0)
        mega_r15 = (0,0x2A,0x3B,0x3B,0x3B,0x3C,0xD1,0xD0, 0,0, 0,0xCD,0x01,0x29,0x01,0x01,0x01,0x01,0xD0,0)
        mega_r16 = (0,0xCD,0x29,0x01,0x01,0x01,0x29,0x01, 0,0, 0xCD,0x01,0x29,0x01,0x01,0x01,0x29,0x01,0x01,0xD0)
        mega_r17 = (0xCD,0x01, 0x22,0xB0,0xB0,0xB0,0xB0,0x23, 0x3D,0x3E, 0x22,0xB0,0xB0,0xB0,0xB0,0xB0,0xB0,0x23, 0x01,0x01)
        mega_r18 = (0x01,0x01, 0x24,0xAF,0xB1,0xAF,0xB1,0x25, 0x3F,0x2B, 0x24,0xAF,0xB1,0xAF,0xB1,0xAF,0xB1,0x25, 0x01,0x01)

        med_fuji_r14 = (0,0,0,0xCB,0xCC,0,0,0)
        med_fuji_r15 = (0,0,0xCD,0xCE,0xCF,0xD0,0,0)
        med_alp_r14  = (0,0,0,0x27,0x28,0,0,0)
        med_alp_r15  = (0,0,0xCD,0x29,0x01,0xD0,0,0)
        med_r16      = (0,0x2A,0x3B,0x3B,0x3B,0x3B,0x3C,0)
        med_r17      = (0xCD,0x01, 0x22,0xB0,0xB0,0x23, 0x01,0xD0)
        med_r18      = (0x01,0x01, 0x24,0xAF,0xB1,0x25, 0x01,0x01)

        # Pass A: Full-stage Kirby Seamless Jade-Mint Turf Auto-Tiler (0x60..0x68 & slopes 0x8D..0x8E, Pal 1)
        for fy in range(nrows):
            for c in range(ncols):
                tv = amap[fy][c]
                if _is_kirby_gnd(tv):
                    up_s = fy > 0 and (_is_gnd_or_slope(amap[fy - 1][c]) or _is_cobble_brk(amap[fy - 1][c]))
                    dn_s = fy == nrows - 1 or _is_kirby_gnd(amap[fy + 1][c]) or _is_cobble_brk(amap[fy + 1][c])
                    lt_s = c == 0 or _is_gnd_or_slope(amap[fy][c - 1])
                    rt_s = c + 1 == ncols or _is_gnd_or_slope(amap[fy][c + 1])
                    if not up_s:
                        if not lt_s and rt_s: nt = 0x66
                        elif not rt_s and lt_s: nt = 0x67
                        elif not dn_s: nt = 0x65
                        else: nt = 0x64
                    else:
                        if not lt_s and not rt_s: nt = 0x68
                        elif not lt_s: nt = 0x62
                        elif not rt_s: nt = 0x63
                        elif not dn_s: nt = 0x61
                        else: nt = 0x60
                    amap[fy][c] = nt
                    if _blk_pure_gnd(fy, c):
                        set_pal(fy, c, 1)
                        wanted_pal[fy][c] = 1
                        cell_src[fy][c] = "b13:kirby_turf"
                    else:
                        wanted_pal[fy][c] = 2
                elif tv in (0x8D, 0x8E) and _blk_pure_gnd(fy, c):
                    set_pal(fy, c, 1)
                    wanted_pal[fy][c] = 1
                    cell_src[fy][c] = "b13:kirby_slope"

        # Pass B1..B3: Adaptive Multi-Tier Horizon across Coastal (19), Mid-Terrace (17) & High Plateau (15)!
        # Only runs when do_scenery is True (Auto-Scenery ON); OFF keeps pure clean sky!
        mtn_kind = 0
        for band, base_r in (enumerate((19, 17, 15)) if do_scenery else ()):
            r_m2, r_m4, r_m6 = base_r - 2, base_r - 4, base_r - 6
            roff = base_r - 19

            raw_ok = [
                _is_2x2_empty(base_r, bx << 1) and (
                    band == 0 or (
                        _is_kirby_gnd(amap[base_r + 2][bx << 1]) and
                        _is_kirby_gnd(amap[base_r + 2][(bx << 1) + 1])
                    )
                )
                for bx in range(nbx)
            ]
            for_ok = [
                raw_ok[bx] and (bx == 0 or raw_ok[bx - 1]) and (bx + 1 >= nbx or raw_ok[bx + 1])
                for bx in range(nbx)
            ]
            for bx in range(nbx):
                if for_ok[bx]:
                    has_nb = (bx > 0 and for_ok[bx - 1]) or (bx + 1 < nbx and for_ok[bx + 1])
                    if not has_nb:
                        for_ok[bx] = False

            bx = 0
            while bx + 2 < nbx:
                c = bx << 1
                run = 0
                while bx + run < nbx and run < 10 and for_ok[bx + run]:
                    run += 1
                if run < 3 or (bx > 0 and not _is_2x2_empty(r_m2, c - 2)):
                    bx += 1
                    continue

                mood = mtn_kind % (6 if band == 0 else 5)

                if band == 0 and mood == 5 and run >= 4:
                    for i in range(3):
                        for_ok[bx + i] = False
                    mtn_kind += 1
                    bx += 4
                    continue

                if mood == 2:
                    mtn_kind += 1
                    bx += (5 if run > 5 else run) + 1
                    continue

                if mood in (1, 3):
                    hw = 4 if run >= 6 else 2
                    hx = bx + (1 if run > hw else 0)
                    hc = hx << 1
                    if (_span_clear(r_m2, hc, hw) and
                        (hx == 0 or _is_2x2_empty(r_m2, hc - 2)) and
                        (hx + hw >= nbx or _is_2x2_empty(r_m2, hc + (hw << 1)))):
                        for i in range(hw):
                            xc = hc + (i << 1)
                            t0 = 0xB2 if i == 0 else 0xAE
                            t1 = 0xB3 if (i + 1 == hw) else 0xAE
                            t2, t3 = 0xAF, 0xB1
                            if mood == 1 and hw >= 4:
                                if i == 1:
                                    t0, t2, t3 = 0xBA, 0xBB, 0xC2
                                elif i == 2:
                                    t2, t3 = 0xC3, 0xC4
                            elif mood == 1 and i == 0:
                                t2, t3 = 0xBC, 0xC2
                            _put_2x2(r_m2, xc, (t0, t1, t2, t3), 1, "b13:v6_hill_sky")
                        mtn_kind += 1
                        bx = hx + hw + 2
                        continue

                if (band == 0 and run >= 10 and
                    not _is_kirby_gnd(amap[21][c + 8]) and not _is_kirby_gnd(amap[21][c + 9]) and
                    (bx + 10 >= nbx or _is_2x2_empty(17, c + 20)) and
                    _span_clear(17, c, 10) and _span_clear(15, c, 10) and
                    _span_clear(13, c, 10) and _is_2x2_empty(11, c + 14)):
                    amap[12][c + 14] = 0xCB; amap[12][c + 15] = 0xCC
                    set_pal(11, c + 14, 0)
                    wanted_pal[12][c + 14] = 0; cell_src[12][c + 14] = "b13:v6_mega"
                    wanted_pal[12][c + 15] = 0; cell_src[12][c + 15] = "b13:v6_mega"
                    for rr, arr in ((13, mega_r13), (14, mega_r14), (15, mega_r15), (16, mega_r16)):
                        _put_row_span(rr, c, arr, 0, "b13:v6_mega")
                    for rr, arr in ((17, mega_r17), (18, mega_r18)):
                        for i, tv in enumerate(arr):
                            pal_i = 1 if (2 <= i <= 7 or 10 <= i <= 17) else 0
                            amap[rr][c + i] = tv
                            wanted_pal[rr][c + i] = pal_i
                            cell_src[rr][c + i] = "b13:v6_hill" if pal_i == 1 else "b13:v6_mega"
                            if not (i & 1):
                                set_pal(rr, c + i, pal_i)
                    _put_2x2(19, c + 8, (0x3F, 0x2B, 0x2C, 0x2F), 0, "b13:v6_waterfall")
                    for_ok[bx + 4] = False
                    mtn_kind += 1
                    bx += 12
                    continue

                if (run >= 4 and (bx + 4 >= nbx or _is_2x2_empty(r_m2, c + 8)) and
                    _span_clear(r_m2, c, 4) and _span_clear(r_m4, c, 4) and
                    _is_2x2_empty(r_m6, c + 2) and _is_2x2_empty(r_m6, c + 4)):
                    _put_row_span(14 + roff, c, med_alp_r14 if mood == 4 else med_fuji_r14, 0, "b13:v6_med")
                    _put_row_span(15 + roff, c, med_alp_r15 if mood == 4 else med_fuji_r15, 0, "b13:v6_med")
                    _put_row_span(16 + roff, c, med_r16, 0, "b13:v6_med")
                    for rr, arr in ((17 + roff, med_r17), (18 + roff, med_r18)):
                        for i, tv in enumerate(arr):
                            pal_i = 1 if (2 <= i <= 5) else 0
                            amap[rr][c + i] = tv
                            wanted_pal[rr][c + i] = pal_i
                            cell_src[rr][c + i] = "b13:v6_hill" if pal_i == 1 else "b13:v6_med"
                            if not (i & 1):
                                set_pal(rr, c + i, pal_i)
                    mtn_kind += 1
                    bx += 6
                    continue

                if _span_clear(r_m2, c, 3) and (bx + 3 >= nbx or _is_2x2_empty(r_m2, c + 6)):
                    use_alp = (mood == 4)
                    if not use_alp and not _is_2x2_empty(r_m4, c + 2):
                        use_alp = 1
                    if not use_alp:
                        amap[base_r - 3][c + 2] = 0xCB; amap[base_r - 3][c + 3] = 0xCC
                        set_pal(r_m4, c + 2, 0)
                        wanted_pal[base_r - 3][c + 2] = 0; cell_src[base_r - 3][c + 2] = "b13:v6_mtn"
                        wanted_pal[base_r - 3][c + 3] = 0; cell_src[base_r - 3][c + 3] = "b13:v6_mtn"
                        r_top = (0x00, 0xCD, 0xCE, 0xCF, 0xD0, 0x00)
                    else:
                        r_top = (0x00, 0xD1, 0xD2, 0xD1, 0xD0, 0x00)
                    r_bot = (0xCD, 0x01, 0x01, 0x01, 0x01, 0xD0)
                    for dc in range(6):
                        if r_top[dc]:
                            amap[r_m2][c + dc] = r_top[dc]
                            wanted_pal[r_m2][c + dc] = 0
                            cell_src[r_m2][c + dc] = "b13:v6_mtn"
                        amap[base_r - 1][c + dc] = r_bot[dc]
                        wanted_pal[base_r - 1][c + dc] = 0
                        cell_src[base_r - 1][c + dc] = "b13:v6_mtn"
                    set_pal(r_m2, c, 0); set_pal(r_m2, c + 2, 0); set_pal(r_m2, c + 4, 0)
                    mtn_kind += 1
                    bx += 5
                else:
                    bx += 1

            # Pass B3: Seamless Pine Forest + Villages Stamped On Forest (rows base_r..base_r+1, Pal 1)
            for bx in range(nbx):
                if not for_ok[bx]:
                    continue
                c = bx << 1
                is_l = (bx == 0 or not for_ok[bx - 1])
                is_r = (bx + 1 >= nbx or not for_ok[bx + 1])
                u0, u1 = amap[base_r - 1][c], amap[base_r - 1][c + 1]
                up0, up1 = _is_upper_for(u0), _is_upper_for(u1)

                if up0:          t0 = 0xB1
                elif u0 == 0xCD: t0 = 0xB6
                elif u0 == 0xD0: t0 = 0xB7
                elif u0:         t0 = 0xB0
                elif is_l:       t0 = 0xB2
                else:            t0 = 0xAE

                if up1:          t1 = 0xAF
                elif u1 == 0xCD: t1 = 0xB6
                elif u1 == 0xD0: t1 = 0xB7
                elif u1:         t1 = 0xB0
                elif is_r:       t1 = 0xB3
                else:            t1 = 0xAE

                t2, t3 = 0xB8, 0xB9
                if not is_l and not is_r:
                    ph = bx & 7
                    if ph == 1:
                        t2, t3 = 0xBC, 0xC2
                    elif ph == 2:
                        if up0:
                            t0, t2, t3 = 0x26, 0xBB, 0xC2
                        elif not u0:
                            t0, t2, t3 = 0xBA, 0xBB, 0xC2
                        else:
                            t2, t3 = 0xC3, 0xC4
                    elif ph == 3:
                        t2, t3 = 0xC3, 0xC4
                    elif ph == 4:
                        t2, t3 = 0xC5, 0xC6
                _put_2x2(base_r, c, (t0, t1, t2, t3), 1, "b13:v6_forest")

        # Pass B4: Continuous Sparkling Kirby Sea (rows 21..25, Pal 0) — only when do_scenery is True
        for c in (range(0, max_c, 2) if do_scenery else ()):
            for fy in (21, 23):
                if (_is_pal0_tile(amap[fy][c]) and _is_pal0_tile(amap[fy][c + 1]) and
                    _is_pal0_tile(amap[fy + 1][c]) and _is_pal0_tile(amap[fy + 1][c + 1])):
                    fill = (0xC7, 0xC8, 0xC9, 0xCA) if fy == 21 else (0xCA, 0xC9, 0xB4, 0xB5)
                    for idx4, (dr, dc) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
                        if amap[fy + dr][c + dc] == 0:
                            amap[fy + dr][c + dc] = fill[idx4]
                            wanted_pal[fy + dr][c + dc] = 0
                            cell_src[fy + dr][c + dc] = "b12:v6_sea"
                    set_pal(fy, c, 0)
            if _is_pal0_tile(amap[25][c]) and _is_pal0_tile(amap[25][c + 1]):
                for dc, tid_b in ((0, 0xB5), (1, 0xB4)):
                    if amap[25][c + dc] == 0:
                        amap[25][c + dc] = tid_b
                        wanted_pal[25][c + dc] = 0
                        cell_src[25][c + dc] = "b12:v6_sea"
                set_pal(25, c, 0)

    elif do_scenery and is_custom_theme and bank == 51 and nrows == 26:
        # Exact 1-to-1 mirror of adv_paint_ice_horizon_b13() in src/adv_celeste_b13.c
        max_c = ncols & 0xFE

        def _ice_2x2_empty(r0: int, c0: int) -> bool:
            return (
                amap[r0][c0] == 0 and amap[r0][c0 + 1] == 0 and
                amap[r0 + 1][c0] == 0 and amap[r0 + 1][c0 + 1] == 0
            )

        def _ice_is_gnd(tv: int) -> bool:
            return (0x60 <= tv <= 0x67) or tv == TILE_ICE

        def _ice_put2x2(r0: int, c0: int, t4, pal_i: int, src_lbl: str):
            amap[r0][c0] = t4[0]
            amap[r0][c0 + 1] = t4[1]
            amap[r0 + 1][c0] = t4[2]
            amap[r0 + 1][c0 + 1] = t4[3]
            set_pal(r0, c0, pal_i)
            for dr in (0, 1):
                for dc in (0, 1):
                    if t4[dr * 2 + dc] != 0:
                        wanted_pal[r0 + dr][c0 + dc] = pal_i
                        cell_src[r0 + dr][c0 + dc] = src_lbl

        # Pass I1: Bottom Horizon Layer — Gleaming Frozen Lake / Icy Water (r=21..24, Pal 0)
        for c in range(0, max_c, 2):
            e21 = _ice_2x2_empty(21, c)
            e23 = _ice_2x2_empty(23, c)
            if e21:
                _ice_put2x2(21, c, (0xF6, 0xF7, 0xF8, 0xF9), 0, "b13:ice_lake")
                if e23:
                    _ice_put2x2(23, c, (0xF9, 0xF8, 0xF8, 0xF9), 0, "b13:ice_lake")
            else:
                if e23:
                    _ice_put2x2(23, c, (0xF6, 0xF7, 0xF8, 0xF9), 0, "b13:ice_lake")
                if amap[21][c] == 0 and amap[21][c + 1] == 0 and _ice_is_gnd(amap[22][c]) and _ice_is_gnd(amap[22][c + 1]):
                    amap[21][c] = 0xF2
                    amap[21][c + 1] = 0xF3
                    set_pal(21, c, 1)
                    wanted_pal[21][c] = 1; cell_src[21][c] = "b13:ice_spruce"
                    wanted_pal[21][c + 1] = 1; cell_src[21][c + 1] = "b13:ice_spruce"

        # Pass I2: Middle Horizon Layer — Snow-Dusted Pine Forest ON TOP of Frozen Lake (r=19..20, Pal 2) + r=20 terrace spruces (Pal 1)
        for c in range(0, max_c, 2):
            if _ice_2x2_empty(19, c):
                _ice_put2x2(19, c, (0xF2, 0xF3, 0xF4, 0xF5), 2, "b13:ice_pine")
            elif amap[19][c] == 0 and amap[19][c + 1] == 0 and _ice_is_gnd(amap[20][c]) and _ice_is_gnd(amap[20][c + 1]):
                amap[19][c] = 0xF2; amap[19][c + 1] = 0xF3
                set_pal(19, c, 1)
                wanted_pal[19][c] = 1; cell_src[19][c] = "b13:ice_spruce"
                wanted_pal[19][c + 1] = 1; cell_src[19][c + 1] = "b13:ice_spruce"

        # Pass I3: Top Horizon Layer — Jagged Snow Alps & Snow-Covered Pagoda/Village ON TOP of Pine Forest (r=17..18, Pal 0)
        c = 2
        while c + 6 < max_c:
            run = 0
            while c + (run << 1) < max_c and run < 5 and amap[19][c + (run << 1)] == 0xF2 and _ice_2x2_empty(17, c + (run << 1)):
                run += 1
            if run >= 3:
                ph = (c >> 3) & 3
                if (ph & 1) == 0 and run >= 4:
                    r17 = (0, 0, 0xFC, 0xFA, 0xFB, 0xFD, 0, 0)
                    r18 = (0xFC, 0xFA, 0x01, 0x01, 0x01, 0x01, 0xFB, 0xFD)
                    for i, tv in enumerate(r17):
                        if tv:
                            amap[17][c + i] = tv; wanted_pal[17][c + i] = 0; cell_src[17][c + i] = "b13:ice_alps"
                    for i, tv in enumerate(r18):
                        amap[18][c + i] = tv; wanted_pal[18][c + i] = 0; cell_src[18][c + i] = "b13:ice_alps"
                    for i in range(0, 8, 2):
                        set_pal(17, c + i, 0)
                    c += 10
                elif (ph & 1) == 0:
                    r17 = (0, 0, 0xFC, 0xFA, 0xFD, 0)
                    r18 = (0xFC, 0xFA, 0x01, 0x01, 0xFB, 0xFD)
                    for i, tv in enumerate(r17):
                        if tv:
                            amap[17][c + i] = tv; wanted_pal[17][c + i] = 0; cell_src[17][c + i] = "b13:ice_alps"
                    for i, tv in enumerate(r18):
                        amap[18][c + i] = tv; wanted_pal[18][c + i] = 0; cell_src[18][c + i] = "b13:ice_alps"
                    for i in range(0, 6, 2):
                        set_pal(17, c + i, 0)
                    c += 8
                else:
                    amap[17][c + 2] = 0xFE; wanted_pal[17][c + 2] = 0; cell_src[17][c + 2] = "b13:ice_vil"
                    r18 = (0xED, 0xEC, 0xFF, 0xEE, 0xEC, 0xED)
                    for i, tv in enumerate(r18):
                        amap[18][c + i] = tv; wanted_pal[18][c + i] = 0; cell_src[18][c + i] = "b13:ice_vil"
                    for i in range(0, 6, 2):
                        set_pal(17, c + i, 0)
                    c += 8
            else:
                c += 2

        # Pass I4: High-Ridge Snowy Spruces (r=17 on r=18 Pal 1 ground) + Alps/Village behind them (r=15..16, Pal 0)
        for c in range(0, max_c, 2):
            if amap[17][c] == 0 and amap[17][c + 1] == 0 and _ice_is_gnd(amap[18][c]) and _ice_is_gnd(amap[18][c + 1]):
                amap[17][c] = 0xF2; amap[17][c + 1] = 0xF3
                set_pal(17, c, 1)
                wanted_pal[17][c] = 1; cell_src[17][c] = "b13:ice_spruce"
                wanted_pal[17][c + 1] = 1; cell_src[17][c + 1] = "b13:ice_spruce"
        c = 2
        while c + 6 < max_c:
            run = 0
            while c + (run << 1) < max_c and run < 4 and amap[17][c + (run << 1)] == 0xF2 and _ice_2x2_empty(15, c + (run << 1)):
                run += 1
            if run >= 3:
                if ((c >> 3) + 1) & 1:
                    amap[15][c + 2] = 0xFE; wanted_pal[15][c + 2] = 0; cell_src[15][c + 2] = "b13:ice_vil"
                    r_bot = (0xED, 0xEC, 0xFF, 0xEE, 0xEC, 0xED)
                    for i, tv in enumerate(r_bot):
                        amap[16][c + i] = tv; wanted_pal[16][c + i] = 0; cell_src[16][c + i] = "b13:ice_vil"
                    for i in range(0, 6, 2):
                        set_pal(15, c + i, 0)
                    c += 8
                elif run >= 4:
                    r_top = (0, 0, 0xFC, 0xFA, 0xFB, 0xFD, 0, 0)
                    r_bot = (0xFC, 0xFA, 0x01, 0x01, 0x01, 0x01, 0xFB, 0xFD)
                    for i, tv in enumerate(r_top):
                        if tv:
                            amap[15][c + i] = tv; wanted_pal[15][c + i] = 0; cell_src[15][c + i] = "b13:ice_alps"
                    for i, tv in enumerate(r_bot):
                        amap[16][c + i] = tv; wanted_pal[16][c + i] = 0; cell_src[16][c + i] = "b13:ice_alps"
                    for i in range(0, 8, 2):
                        set_pal(15, c + i, 0)
                    c += 10
                else:
                    r_bot = (0xFC, 0xFA, 0xFB, 0xFA, 0xFB, 0xFD)
                    for i, tv in enumerate(r_bot):
                        amap[16][c + i] = tv; wanted_pal[16][c + i] = 0; cell_src[16][c + i] = "b13:ice_alps"
                    for i in range(0, 6, 2):
                        set_pal(15, c + i, 0)
                    c += 8
            else:
                c += 2

        # Pass I5: Layered Fluffy Winter Clouds in Open Sky (r=3, r=5, r=7, Pal 0)
        for c in range(6, max_c - 6, 14):
            ph = (c >> 3) % 3
            cld_r = 3 if ph == 0 else (7 if ph == 1 else 5)
            if _ice_2x2_empty(cld_r, c) and _ice_2x2_empty(cld_r, c + 2):
                for dc, tv in enumerate((0xE3, 0xE4, 0xE5)):
                    amap[cld_r][c + dc] = tv
                    wanted_pal[cld_r][c + dc] = 0
                    cell_src[cld_r][c + dc] = "b13:ice_cloud"
                set_pal(cld_r, c, 0)
                set_pal(cld_r, c + 2, 0)

    elif do_scenery and is_custom_theme and bank == 52 and nrows == 26:
        # Exact 1-to-1 mirror of adv_paint_hell_horizon_b12() in src/adv_stamps_b12.c
        max_c = (
            (boss_col & 0xFE)
            if (not has_portal and stage in (6, 7) and 0 < boss_col < ncols)
            else (ncols & 0xFE)
        )

        def _h_2x2_empty(r0: int, c0: int) -> bool:
            return (
                amap[r0][c0] == 0 and amap[r0][c0 + 1] == 0 and
                amap[r0 + 1][c0] == 0 and amap[r0 + 1][c0 + 1] == 0
            )

        def _h_is_gnd(tv: int) -> bool:
            return (0x60 <= tv <= 0x67) or tv == TILE_ICE

        def _h_put2x2(r0: int, c0: int, t4, pal_i: int, src_lbl: str):
            amap[r0][c0] = t4[0]
            amap[r0][c0 + 1] = t4[1]
            amap[r0 + 1][c0] = t4[2]
            amap[r0 + 1][c0 + 1] = t4[3]
            set_pal(r0, c0, pal_i)
            for dr in (0, 1):
                for dc in (0, 1):
                    if t4[dr * 2 + dc] != 0:
                        wanted_pal[r0 + dr][c0 + dc] = pal_i
                        cell_src[r0 + dr][c0 + dc] = src_lbl

        def _h_ridge(fr: int):
            r_top = fr - 2
            c = 2
            while c + 6 < max_c:
                run = 0
                while c + (run << 1) < max_c and run < 4 and amap[fr][c + (run << 1)] == 0xF2 and _h_2x2_empty(r_top, c + (run << 1)):
                    run += 1
                if run >= 3:
                    ph = ((c >> 3) + (fr >> 1)) & 3
                    if (ph & 1) == 0 and run >= 4:
                        rt = (0, 0, 0xFC, 0xFA, 0xFB, 0xFD, 0, 0)
                        rb = (0xFC, 0xFA, 0x01, 0x01, 0x01, 0x01, 0xFB, 0xFD)
                        for i, tv in enumerate(rt):
                            if tv:
                                amap[r_top][c + i] = tv; wanted_pal[r_top][c + i] = 1; cell_src[r_top][c + i] = "b12:hell_volc"
                        for i, tv in enumerate(rb):
                            amap[r_top + 1][c + i] = tv; wanted_pal[r_top + 1][c + i] = 1; cell_src[r_top + 1][c + i] = "b12:hell_volc"
                        for i in range(0, 8, 2):
                            set_pal(r_top, c + i, 1)
                        if r_top >= 13 and _h_2x2_empty(r_top - 2, c + 2):
                            amap[r_top - 1][c + 3] = 0xEB; wanted_pal[r_top - 1][c + 3] = 2; cell_src[r_top - 1][c + 3] = "b12:hell_smoke"
                            set_pal(r_top - 2, c + 2, 2)
                        c += 10
                    elif (ph & 1) == 0:
                        rt = (0, 0, 0xFC, 0xFA, 0xFD, 0)
                        rb = (0xFC, 0xFA, 0x01, 0x01, 0xFB, 0xFD)
                        for i, tv in enumerate(rt):
                            if tv:
                                amap[r_top][c + i] = tv; wanted_pal[r_top][c + i] = 1; cell_src[r_top][c + i] = "b12:hell_volc"
                        for i, tv in enumerate(rb):
                            amap[r_top + 1][c + i] = tv; wanted_pal[r_top + 1][c + i] = 1; cell_src[r_top + 1][c + i] = "b12:hell_volc"
                        for i in range(0, 6, 2):
                            set_pal(r_top, c + i, 1)
                        if r_top >= 13 and _h_2x2_empty(r_top - 2, c + 2):
                            amap[r_top - 1][c + 3] = 0xEB; wanted_pal[r_top - 1][c + 3] = 2; cell_src[r_top - 1][c + 3] = "b12:hell_smoke"
                            set_pal(r_top - 2, c + 2, 2)
                        c += 8
                    else:
                        amap[r_top][c + 2] = 0xFE; wanted_pal[r_top][c + 2] = 1; cell_src[r_top][c + 2] = "b12:hell_vil"
                        rb = (0xED, 0xEC, 0xFF, 0xEE, 0xEC, 0xED)
                        for i, tv in enumerate(rb):
                            amap[r_top + 1][c + i] = tv; wanted_pal[r_top + 1][c + i] = 1; cell_src[r_top + 1][c + i] = "b12:hell_vil"
                        for i in range(0, 6, 2):
                            set_pal(r_top, c + i, 1)
                        c += 8
                else:
                    c += 2

        # Pass H1: Actual Lethal Boiling Molten Lava Pits (r=24..25, Pal 3)
        for c in range(0, max_c, 2):
            if amap[25][c] in (0, 0x83, 0x84) and amap[25][c + 1] in (0, 0x83, 0x84):
                amap[25][c] = 0x85; amap[25][c + 1] = 0x86
                set_pal(25, c, 3)
                wanted_pal[25][c] = 3; cell_src[25][c] = "b12:hell_lava"
                wanted_pal[25][c + 1] = 3; cell_src[25][c + 1] = "b12:hell_lava"
                if _h_2x2_empty(23, c):
                    amap[24][c] = 0x83; amap[24][c + 1] = 0x84
                    set_pal(23, c, 3)
                    wanted_pal[24][c] = 3; cell_src[24][c] = "b12:hell_lava"
                    wanted_pal[24][c + 1] = 3; cell_src[24][c + 1] = "b12:hell_lava"

        # Pass H2: Scorched Black Volcanic Thorn Forest (NO lava in horizon!)
        for c in range(0, max_c, 2):
            if _h_2x2_empty(21, c):
                _h_put2x2(21, c, (0xF2, 0xF3, 0xF4, 0xF5), 2, "b12:hell_thorn")
            elif amap[21][c] == 0 and amap[21][c + 1] == 0 and _h_is_gnd(amap[22][c]) and _h_is_gnd(amap[22][c + 1]):
                amap[21][c] = 0xF2; amap[21][c + 1] = 0xF3
                set_pal(21, c, 1)
                wanted_pal[21][c] = 1; cell_src[21][c] = "b12:hell_thorn"
                wanted_pal[21][c + 1] = 1; cell_src[21][c + 1] = "b12:hell_thorn"

            if _h_2x2_empty(19, c):
                _h_put2x2(19, c, (0xF2, 0xF3, 0xF4, 0xF5), 2, "b12:hell_thorn")
            elif amap[19][c] == 0 and amap[19][c + 1] == 0 and _h_is_gnd(amap[20][c]) and _h_is_gnd(amap[20][c + 1]):
                amap[19][c] = 0xF2; amap[19][c + 1] = 0xF3
                set_pal(19, c, 1)
                wanted_pal[19][c] = 1; cell_src[19][c] = "b12:hell_thorn"
                wanted_pal[19][c + 1] = 1; cell_src[19][c + 1] = "b12:hell_thorn"

            if amap[17][c] == 0 and amap[17][c + 1] == 0 and _h_is_gnd(amap[18][c]) and _h_is_gnd(amap[18][c + 1]):
                amap[17][c] = 0xF2; amap[17][c + 1] = 0xF3
                set_pal(17, c, 1)
                wanted_pal[17][c] = 1; cell_src[17][c] = "b12:hell_thorn"
                wanted_pal[17][c + 1] = 1; cell_src[17][c + 1] = "b12:hell_thorn"

            if _h_2x2_empty(15, c) and _h_is_gnd(amap[17][c]) and _h_is_gnd(amap[17][c + 1]):
                _h_put2x2(15, c, (0xF2, 0xF3, 0xF4, 0xF5), 2, "b12:hell_thorn")

        # Pass H3: Erupting Jagged Volcanoes (+ Smoke Plumes) & Burning Villages/Pagodas (Pal 1)
        _h_ridge(19)
        _h_ridge(17)
        _h_ridge(15)

        # Pass H4: Billowing 2-Row Dark Ash/Ember Clouds in Open High Sky (r=3..4, r=7..8, Pal 2)
        for c in range(6, max_c - 6, 14):
            cld_r = 7 if ((c >> 3) & 1) else 3
            if _h_2x2_empty(cld_r, c) and _h_2x2_empty(cld_r, c + 2):
                for dc, tv in enumerate((0xE3, 0xE4, 0xE4, 0xE5)):
                    amap[cld_r][c + dc] = tv; wanted_pal[cld_r][c + dc] = 2; cell_src[cld_r][c + dc] = "b12:hell_cloud"
                for dc, tv in enumerate((0xE6, 0xE7, 0xE7, 0xE8)):
                    amap[cld_r + 1][c + dc] = tv; wanted_pal[cld_r + 1][c + dc] = 2; cell_src[cld_r + 1][c + dc] = "b12:hell_cloud"
                set_pal(cld_r, c, 2)
                set_pal(cld_r, c + 2, 2)

    elif do_scenery and is_custom_theme and bank == 53 and nrows == 26:
        # Exact 1-to-1 mirror of adv_paint_para_horizon_b14() in src/adv_horizons_b14.c
        max_c = ncols & 0xFE

        def _p_2x2_empty(r0: int, c0: int) -> bool:
            return (
                amap[r0][c0] == 0 and amap[r0][c0 + 1] == 0 and
                amap[r0 + 1][c0] == 0 and amap[r0 + 1][c0 + 1] == 0
            )

        def _p_put2x2(r0: int, c0: int, t4, pal_i: int, src_lbl: str):
            amap[r0][c0] = t4[0]; amap[r0][c0 + 1] = t4[1]
            amap[r0 + 1][c0] = t4[2]; amap[r0 + 1][c0 + 1] = t4[3]
            set_pal(r0, c0, pal_i)
            for dr in (0, 1):
                for dc in (0, 1):
                    if t4[dr * 2 + dc] != 0:
                        wanted_pal[r0 + dr][c0 + dc] = pal_i
                        cell_src[r0 + dr][c0 + dc] = src_lbl

        for c in range(0, max_c, 2):
            if _p_2x2_empty(23, c):
                _p_put2x2(23, c, (0xF6, 0xF7, 0xF8, 0xF9), 0, "b14:para_lake")
            if _p_2x2_empty(21, c):
                _p_put2x2(21, c, (0xF2, 0xF3, 0xF4, 0xF5), 3, "b14:para_eden")
            if _p_2x2_empty(19, c):
                _p_put2x2(19, c, (0xF2, 0xF3, 0xF4, 0xF5), 3, "b14:para_eden")

        c = 2
        while c + 6 < max_c:
            run = 0
            while c + (run << 1) < max_c and run < 4 and amap[19][c + (run << 1)] == 0xF2 and _p_2x2_empty(17, c + (run << 1)):
                run += 1
            if run >= 3:
                ph = (c >> 3) & 3
                if (ph & 1) == 0 and run >= 4:
                    rt = (0, 0, 0xFC, 0xFA, 0xFB, 0xFD, 0, 0)
                    rb = (0xFC, 0xFA, 0x01, 0x01, 0x01, 0x01, 0xFB, 0xFD)
                    for i, tv in enumerate(rt):
                        if tv: amap[17][c + i] = tv; wanted_pal[17][c + i] = 1; cell_src[17][c + i] = "b14:para_mtn"
                    for i, tv in enumerate(rb):
                        amap[18][c + i] = tv; wanted_pal[18][c + i] = 1; cell_src[18][c + i] = "b14:para_mtn"
                    for i in range(0, 8, 2): set_pal(17, c + i, 1)
                    c += 10
                elif (ph & 1) == 0:
                    rt = (0, 0, 0xFC, 0xFA, 0xFD, 0)
                    rb = (0xFC, 0xFA, 0x01, 0x01, 0xFB, 0xFD)
                    for i, tv in enumerate(rt):
                        if tv: amap[17][c + i] = tv; wanted_pal[17][c + i] = 1; cell_src[17][c + i] = "b14:para_mtn"
                    for i, tv in enumerate(rb):
                        amap[18][c + i] = tv; wanted_pal[18][c + i] = 1; cell_src[18][c + i] = "b14:para_mtn"
                    for i in range(0, 6, 2): set_pal(17, c + i, 1)
                    c += 8
                else:
                    amap[17][c + 2] = 0xFE; wanted_pal[17][c + 2] = 1; cell_src[17][c + 2] = "b14:para_palace"
                    rb = (0xED, 0xEC, 0xFF, 0xEE, 0xEC, 0xED)
                    for i, tv in enumerate(rb):
                        amap[18][c + i] = tv; wanted_pal[18][c + i] = 1; cell_src[18][c + i] = "b14:para_palace"
                    for i in range(0, 6, 2): set_pal(17, c + i, 1)
                    c += 8
            else:
                c += 2

        for c in range(6, max_c - 6, 14):
            cld_r = 7 if ((c >> 3) & 1) else 3
            if _p_2x2_empty(cld_r, c) and _p_2x2_empty(cld_r, c + 2):
                if ((c >> 3) & 3) == 1:
                    for dc, tv in enumerate((0xC9, 0xCA, 0xCB, 0xCC)):
                        amap[cld_r][c + dc] = tv; wanted_pal[cld_r][c + dc] = 1; cell_src[cld_r][c + dc] = "b14:para_rainbow"
                    set_pal(cld_r, c, 1); set_pal(cld_r, c + 2, 1)
                else:
                    for dc, tv in enumerate((0xE3, 0xE4, 0xE4, 0xE5)):
                        amap[cld_r][c + dc] = tv; wanted_pal[cld_r][c + dc] = 0; cell_src[cld_r][c + dc] = "b14:para_cloud"
                    set_pal(cld_r, c, 0); set_pal(cld_r, c + 2, 0)

    elif do_scenery and is_custom_theme and bank == 53 and nrows != 26:
        # Exact 1-to-1 mirror of table-driven adv_paint_para_tall_b14() in src/adv_horizons_b14.c
        def _pt_is_gnd(tv: int) -> bool:
            return (0x60 <= tv <= 0x67) or tv == TILE_ICE

        def _pt_stamp(cells, r0: int, c0: int, pal_i, pal3, src_lbl: str):
            for dx, dy, tid in cells:
                rr, cc = r0 + dy, c0 + dx
                if 0 <= rr < nrows and 0 <= cc < ncols and amap[rr][cc] == TILE_EMPTY:
                    amap[rr][cc] = tid
                    p = pal3 if dy == 3 else pal_i
                    if p is not None:
                        set_pal(rr, cc, p)
                        wanted_pal[rr][cc] = p
                    else:
                        wanted_pal[rr][cc] = 1
                    cell_src[rr][cc] = src_lbl

        def _pt_rect_check(r0: int, c0: int, w: int, h: int, p1_ok: bool) -> bool:
            if r0 < 2 or r0 + h >= nrows or c0 < 2 or c0 + w >= ncols:
                return False
            for dy in range(h):
                row_a = amap[r0 + dy]
                for dx in range(w):
                    t = row_a[c0 + dx]
                    if t == TILE_EMPTY:
                        continue
                    if not p1_ok:
                        return False
                    if ((0x95 <= t <= 0xA9) or (0xE3 <= t <= 0xE8) or
                        t in (0xEB, 0xED, TILE_SPRING) or
                        (0xF2 <= t <= 0xF5) or (0x8F <= t <= 0x92)):
                        return False
            return True

        def _pt_wrap_ok(r0: int, c0: int, w: int, h: int, p1_ok: bool) -> bool:
            if r0 >= 30 and not _pt_rect_check(r0 - 30, c0, w, h, p1_ok):
                return False
            if r0 + 30 < nrows and not _pt_rect_check(r0 + 30, c0, w, h, p1_ok):
                return False
            if r0 >= 60 and not _pt_rect_check(r0 - 60, c0, w, h, p1_ok):
                return False
            if r0 + 60 < nrows and not _pt_rect_check(r0 + 60, c0, w, h, p1_ok):
                return False
            return True

        _PT_PAL8 = (
            (2,0,0xD1),(3,0,0xD2),(4,0,0xD3),
            (0,1,0xD4),(1,1,0xD5),(2,1,0xD6),(3,1,0xD7),(4,1,0xD8),(5,1,0xD9),(6,1,0xDA),(7,1,0xDB),
            (0,2,0xEC),(1,2,0xFF),(2,2,0xFF),(3,2,0xDC),(4,2,0xFF),(5,2,0xFF),(6,2,0xEC),(7,2,0xEE),
        )
        _PT_PAL6 = (
            (1,0,0xD1),(2,0,0xD2),(3,0,0xD3),
            (0,1,0xD5),(1,1,0xD6),(2,1,0xD7),(3,1,0xD8),(4,1,0xD9),(5,1,0xDB),
            (0,2,0xEC),(1,2,0xFF),(2,2,0xDC),(3,2,0xFF),(4,2,0xEC),(5,2,0xEE),
        )
        _PT_PAL4 = ((1,0,0xFE),(0,1,0xEC),(1,1,0xFF),(2,1,0xEE),(3,1,0xEC))
        _PT_RAYS = ((0,1,0xE9),(1,1,0xEA),(1,0,0xE9),(2,0,0xEA))
        _PT_EDEN4 = ((0,0,0xF2),(1,0,0xF3),(2,0,0xF2),(3,0,0xF3),(0,1,0xF4),(1,1,0xF5),(2,1,0xF4),(3,1,0xF5))
        _PT_EDEN2 = ((0,0,0xF2),(1,0,0xF3),(0,1,0xF4),(1,1,0xF5))
        _PT_MTN6 = ((1,0,0xFA),(2,0,0xFB),(4,0,0xFA),(0,1,0xFC),(1,1,0xDD),(2,1,0xDD),(3,1,0xFC),(4,1,0xDD),(5,1,0xFD))
        _PT_MTN4 = ((1,0,0xFA),(2,0,0xFB),(0,1,0xFC),(1,1,0xDD),(2,1,0xDD),(3,1,0xFD))
        _PT_CLD6 = (
            (0,0,0xE3),(1,0,0xE4),(2,0,0xE4),(3,0,0xE4),(4,0,0xE4),(5,0,0xE5),
            (0,1,0xE6),(1,1,0xE7),(2,1,0xE7),(3,1,0xE7),(4,1,0xE7),(5,1,0xE8),
        )
        _PT_CLD2 = ((0,0,0xE3),(1,0,0xE4),(2,0,0xE4),(3,0,0xE5),(0,1,0xE6),(1,1,0xE7),(2,1,0xE7),(3,1,0xE8))
        _PT_RBOW6 = ((0,0,0xC9),(1,0,0xCA),(2,0,0xCB),(3,0,0xCC),(4,0,0xCD),(5,0,0xCE),(0,1,0xCF),(5,1,0xD0))
        _PT_ISLE = ((0,0,0xEB),(1,0,0xEB),(2,0,0xED),(3,0,0xEB))

        # Pass T1 (2 sub-passes: Pal 1 landmarks first, then Pal 2/3 Trees & Eden Hedges!)
        for subp in (0, 1):
            for r in range(6, nrows - 1):
                even_sr = (((r + ARENA_ROW_OFF) % 30) & 1) == 0
                c_lim = boss_col if (not has_portal and boss_col > 8 and r < 18) else ncols
                c = (4 + ((r & 3) << 1)) & 0xFE
                while c + 6 < c_lim:
                    if (_pt_is_gnd(amap[r][c]) and _pt_is_gnd(amap[r][c + 1]) and
                        _pt_is_gnd(amap[r][c + 2]) and _pt_is_gnd(amap[r][c + 3]) and
                        _pt_rect_check(r - 2, c, 4, 2, False)):
                        wide6 = (
                            c + 8 < c_lim and
                            _pt_is_gnd(amap[r][c + 4]) and _pt_is_gnd(amap[r][c + 5]) and
                            _pt_rect_check(r - 2, c + 4, 2, 2, False)
                        )
                        wide8 = (
                            wide6 and c + 10 < c_lim and
                            _pt_is_gnd(amap[r][c + 6]) and _pt_is_gnd(amap[r][c + 7]) and
                            _pt_rect_check(r - 2, c + 6, 2, 2, False)
                        )
                        kind = ((c >> 2) + r) & 3
                        if subp == 0:
                            if kind == 1:
                                if wide8 and _pt_rect_check(r - 3, c, 8, 3, False):
                                    _pt_stamp(_PT_PAL8, r - 3, c, 1, 1, "b14:para_palace")
                                    if r >= 7 and _pt_rect_check(r - 5, c + 4, 3, 2, False):
                                        _pt_stamp(_PT_RAYS, r - 5, c + 4, 1, 1, "b14:para_sunbeam")
                                    c += 12
                                elif wide6 and _pt_rect_check(r - 3, c, 6, 3, False):
                                    _pt_stamp(_PT_PAL6, r - 3, c, 1, 1, "b14:para_palace")
                                    if r >= 7 and _pt_rect_check(r - 5, c + 3, 3, 2, False):
                                        _pt_stamp(_PT_RAYS, r - 5, c + 3, 1, 1, "b14:para_sunbeam")
                                    c += 10
                                else:
                                    _pt_stamp(_PT_PAL4, r - 2, c, 1, 1, "b14:para_palace")
                                    c += 8
                                continue
                            elif kind == 3:
                                if wide6:
                                    _pt_stamp(_PT_MTN6, r - 2, c, 1, 1, "b14:para_mtn")
                                    c += 10
                                else:
                                    _pt_stamp(_PT_MTN4, r - 2, c, 1, 1, "b14:para_mtn")
                                    c += 8
                                continue
                        else:
                            ok_tree = (
                                (_pt_rect_check(r - 4, c, 4, 4, False) and _pt_wrap_ok(r - 4, c, 4, 4, False))
                                if even_sr else
                                (r >= 7 and _pt_rect_check(r - 5, c, 4, 5, False) and _pt_wrap_ok(r - 5, c, 4, 4, False))
                            )
                            ok_eden = even_sr and _pt_wrap_ok(r - 2, c, 4, 2, False)
                            if kind == 0 and ok_tree:
                                _pt_stamp(B12_TREE_CELLS, r - 4, c, 2, 2 if even_sr else None, "b14:para_tree")
                                c += 8
                                continue
                            elif kind == 2 and ok_eden:
                                _pt_stamp(_PT_EDEN4, r - 2, c, 3, 3, "b14:para_eden")
                                if wide6 and _pt_wrap_ok(r - 2, c + 4, 2, 2, False):
                                    _pt_stamp(_PT_EDEN2, r - 2, c + 4, 3, 3, "b14:para_eden")
                                    c += 10
                                else:
                                    c += 8
                                continue
                            elif kind in (0, 2) and ok_tree:
                                _pt_stamp(B12_TREE_CELLS, r - 4, c, 2, 2 if even_sr else None, "b14:para_tree")
                                c += 8
                                continue
                            elif kind in (0, 2) and _pt_wrap_ok(r - 2, c, 4, 2, True):
                                _pt_stamp(_PT_PAL4 if kind == 0 else _PT_MTN4, r - 2, c, 1, 1,
                                          "b14:para_palace" if kind == 0 else "b14:para_mtn")
                                c += 8
                                continue
                    c += 2

        # Pass T2: Big Billowing Cumulus Cloud Banks, Grand 6x2 Rainbows & Floating Pagoda Islands
        for r in range(4, nrows - 4, 6):
            sr = (r + ARENA_ROW_OFF) % 30
            r_al = r + 1 if (sr & 1) else r
            c_lim = boss_col if (not has_portal and boss_col > 8 and r_al < 18) else ncols
            c = (4 + (6 if (r_al & 4) else 0)) & 0xFE
            while c + 6 < c_lim:
                if _pt_rect_check(r_al, c, 4, 2, False):
                    sk = ((c >> 2) + (r_al >> 1)) & 3
                    wide6 = (c + 8 < c_lim) and _pt_rect_check(r_al, c, 6, 2, False)
                    w_ok = _pt_wrap_ok(r_al, c, 6 if wide6 else 4, 2, False)
                    if sk == 2 and _pt_wrap_ok(r_al, c, 4, 2, False):
                        _pt_stamp(_PT_ISLE, r_al, c, 2, 2, "b14:para_island")
                    elif sk == 1 and wide6:
                        if w_ok or _pt_wrap_ok(r_al, c, 6, 2, True):
                            _pt_stamp(_PT_RBOW6, r_al, c, 1, 1, "b14:para_rainbow")
                    elif wide6 and (w_ok or _pt_wrap_ok(r_al, c, 6, 2, True)):
                        _pt_stamp(_PT_CLD6, r_al, c, 0 if w_ok else 1, 0 if w_ok else 1, "b14:para_cloud")
                    elif _pt_wrap_ok(r_al, c, 4, 2, False):
                        _pt_stamp(_PT_CLD2, r_al, c, 0, 0, "b14:para_cloud")
                    elif _pt_wrap_ok(r_al, c, 4, 2, True):
                        _pt_stamp(_PT_CLD2, r_al, c, 1, 1, "b14:para_cloud")
                c += 12

    # Bottom row 25 border rule from adv_load.c (legacy tilesets only; custom tilesets preserve row 25's exact palette)
    if not tall and nrows >= 26 and not is_custom_theme:
        for c in range(ncols):
            if amap[25][c] != TILE_EMPTY and amap[25][c] != TILE_ICICLE_DN:
                set_pal(25, c, 1)

    # Giant BG boss chambers (Stage 7 Gashadokuro = Bank 6, Stage 8 Yamata-no-Orochi = Bank 9)
    boss_bank = None
    boss_split_col = None
    boss_palettes_4 = None
    if not has_portal and stage in (6, 7):
        boss_bank = 6 if stage == 6 else 9
        bp = [list(p) for p in palettes_4]
        for p in bp:
            p[0] = 0x0F
        if stage == 6:
            bp[3] = [0x0F, 0x07, 0x27, 0x30]
        else:
            bp[2] = [0x0F, 0x07, 0x16, 0x27]
        boss_palettes_4 = bp
        if is_custom_theme and 0 < boss_col < ncols:
            boss_split_col = boss_col
        else:
            bank = boss_bank
            palettes_4 = boss_palettes_4

    # Collect 16x16 OAM Sonic Springs (mirroring b13_collect_springs in src/adv_celeste_b13.c)
    springs = []
    _tdef = THEME_BY_ID.get(req_theme_id)
    _rb0 = (_tdef.get("roleBounds") or [0x90])[0] if isinstance(_tdef, dict) else 0x90
    def _is_solid_t(tv: int) -> bool:
        if tv == 0:
            return False
        if tv >= 0x60:
            if is_custom_theme:
                return tv < _rb0
            return tv in (0x8C, 0x8D, 0x8F)
        if tv >= 0x20:
            return False
        if tv < 0x10:
            return tv in (0x0D, 0x0E)
        return bool(SOLID_1X[tv & 0x0F])

    for r in range(nrows):
        for c in range(ncols):
            tv = amap[r][c]
            if tv not in (TILE_SPRING, TILE_RAW_SPR_R, TILE_RAW_SPR_L):
                continue
            amap[r][c] = TILE_EMPTY
            wanted_pal[r][c] = -1
            cell_src[r][c] = ""
            if c + 1 < ncols and amap[r][c + 1] == tv:
                amap[r][c + 1] = TILE_EMPTY
                wanted_pal[r][c + 1] = -1
                cell_src[r][c + 1] = ""
            r0 = r - 1 if r > 0 else 0
            if tv == TILE_RAW_SPR_L:
                sdir = 3
                if c + 1 < ncols and _is_solid_t(amap[r][c + 1]) and c > 0:
                    c0 = c - 1
                else:
                    c0 = c if (c + 1 < ncols) else max(0, c - 1)
            else:
                sdir = 2 if tv == TILE_RAW_SPR_R else 1
                if c + 1 < ncols and not _is_solid_t(amap[r][c + 1]):
                    c0 = c
                else:
                    c0 = max(0, c - 1)
            springs.append((c0, r0, sdir))

    return {
        "amap": amap,
        "wanted_pal": wanted_pal,
        "cell_src": cell_src,
        "get_pal": get_pal,
        "ncols": ncols,
        "nrows": nrows,
        "bank": bank,
        "palettes_4": palettes_4,
        "boss_bank": boss_bank,
        "boss_split_col": boss_split_col,
        "boss_palettes_4": boss_palettes_4,
        "theme_id": req_theme_id,
        "is_custom_theme": is_custom_theme,
        "springs": springs,
    }


def render_adventure_stage(stage_data: dict, chr_bytes: bytes) -> Image.Image:
    """Run exact adv_decode_bank4 + adv_paint_backdrop_b10 + adv_skin_ice_b12 and render from tiles.chr."""
    sim = simulate_adventure_stage(stage_data)
    img = _render_grid_to_image(
        sim["amap"], sim["get_pal"], sim["ncols"], sim["nrows"], chr_bytes,
        sim["bank"], sim["palettes_4"],
        boss_bank=sim["boss_bank"], boss_split_col=sim["boss_split_col"],
        boss_palettes_4=sim.get("boss_palettes_4"),
    )
    # Composite the 4 transparent OAM Portal Vortex sprites over TILE_PORTAL on Bank 58/59 Zone 0!
    if sim["bank"] >= 58 and stage_data.get("has_portal"):
        amap = sim["amap"]
        px0 = py0 = None
        for r in range(sim["nrows"]):
            for c in range(sim["ncols"]):
                if amap[r][c] == TILE_PORTAL:
                    px0, py0 = c * 8, r * 8
                    break
            if px0 is not None:
                break
        if px0 is not None:
            vpal = [None, NES_RGB[0x01], NES_RGB[0x2C], NES_RGB[0x30]]
            pix = img.load()
            for k in range(4):
                off = 58 * 4096 + (0xE6 + k) * 16
                td = chr_bytes[off : off + 16]
                ox, oy = (k & 1) * 8, ((k >> 1) & 1) * 8
                for r in range(8):
                    b0, b1 = td[r], td[r + 8]
                    for c in range(8):
                        v = ((b0 >> (7 - c)) & 1) | (((b1 >> (7 - c)) & 1) << 1)
                        if v and 0 <= px0 + ox + c < img.width and 0 <= py0 + oy + r < img.height:
                            pix[px0 + ox + c, py0 + oy + r] = vpal[v]
    # Composite 16x16 OAM Sonic Springs (SPR_PAL 0: black outline, Sonic crimson red, cream highlight)
    if sim.get("springs"):
        tools_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        from spring_tiles import get_spring_grids
        up_g, right_g, left_g = get_spring_grids()
        spal = [None, NES_RGB[0x0F], NES_RGB[0x16], NES_RGB[0x37]]
        pix = img.load()
        for c0, r0, sdir in sim["springs"]:
            grid = up_g if sdir == 1 else (right_g if sdir == 2 else left_g)
            px0, py0 = c0 * 8, r0 * 8
            for y in range(16):
                ry = py0 + y
                if ry < 0 or ry >= img.height:
                    continue
                for x in range(16):
                    v = grid[y][x]
                    if v and 0 <= px0 + x < img.width:
                        pix[px0 + x, ry] = spal[v]
    return img


def analyze_adventure_bleeds(stage_data: dict):
    """Return exact ROM-level NES 2x2 attribute palette bleeds for an Adventure stage."""
    sim = simulate_adventure_stage(stage_data)
    clashes = _collect_palette_bleeds(
        sim["amap"], sim["wanted_pal"], sim["cell_src"], sim["get_pal"], sim["ncols"], sim["nrows"]
    )
    return {
        "id": stage_data.get("id", "unknown"),
        "mode": "adventure",
        "theme": sim["theme_id"],
        "bank": sim["bank"],
        "width": sim["ncols"],
        "height": sim["nrows"],
        "clash_count": len(clashes),
        "bleeding_cells": sum(c["bleeding_count"] for c in clashes),
        "clashes": clashes,
    }


def simulate_multiplayer_arena(arena_data: dict, mode: str = "multiplayer"):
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
    wanted_pal = [[-1] * ncols for _ in range(nrows)]
    cell_src = [[""] * ncols for _ in range(nrows)]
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
                wanted_pal[r][c] = p
                cell_src[r][c] = ch
                if p != 0:
                    set_pal(r, c, p)

    # Shooting Range injects 4 destructible cracked blocks matching src/arenas.c:262-265
    if mode == "range":
        for cc, rr in ((10, 14), (10, 15), (21, 14), (21, 15)):
            if rr < nrows and cc < ncols:
                amap[rr][cc] = TILE_CRACKED
                set_pal(rr, cc, 1)
                wanted_pal[rr][cc] = 1
                cell_src[rr][cc] = "*"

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
                wanted_pal[rr][cc] = pal
                cell_src[rr][cc] = sid

    return {
        "amap": amap,
        "wanted_pal": wanted_pal,
        "cell_src": cell_src,
        "get_pal": get_pal,
        "ncols": ncols,
        "nrows": nrows,
        "bank": bank,
        "palettes_4": palettes_4,
        "theme_id": theme_id,
    }


def render_multiplayer_arena(arena_data: dict, chr_bytes: bytes, mode: str = "multiplayer") -> Image.Image:
    """Run exact load_arena_b3 + arena_apply_stamp_b3 + 2x2 NES hardware attributes."""
    sim = simulate_multiplayer_arena(arena_data, mode=mode)
    return _render_grid_to_image(
        sim["amap"], sim["get_pal"], sim["ncols"], sim["nrows"], chr_bytes, sim["bank"], sim["palettes_4"]
    )


def analyze_multiplayer_bleeds(arena_data: dict, mode: str = "multiplayer"):
    """Return exact ROM-level NES 2x2 attribute palette bleeds for a Multiplayer/Trials/Range arena."""
    sim = simulate_multiplayer_arena(arena_data, mode=mode)
    clashes = _collect_palette_bleeds(
        sim["amap"], sim["wanted_pal"], sim["cell_src"], sim["get_pal"], sim["ncols"], sim["nrows"]
    )
    return {
        "id": arena_data.get("id", "unknown"),
        "mode": mode,
        "theme": sim["theme_id"],
        "bank": sim["bank"],
        "width": sim["ncols"],
        "height": sim["nrows"],
        "clash_count": len(clashes),
        "bleeding_cells": sum(c["bleeding_count"] for c in clashes),
        "clashes": clashes,
    }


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


def prepare_one_adv(sid: str) -> str:
    """Re-render a single Adventure stage preview PNG into public/rom_previews/."""
    with open(CHR_PATH, "rb") as f:
        chr_bytes = f.read()
    os.makedirs(OUT_PREVIEWS, exist_ok=True)
    data = adventure_io.get_level(sid)
    out_path = os.path.join(OUT_PREVIEWS, f"adv_{sid}.png")
    render_adventure_stage(data, chr_bytes).save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare-all", action="store_true")
    ap.add_argument("--prepare-adv", metavar="STAGE_ID")
    ap.add_argument("--render-json", metavar="JSON_PATH")
    ap.add_argument("--check-bleed", metavar="JSON_PATH")
    ap.add_argument("--out", metavar="PNG_PATH")
    args = ap.parse_args()

    if args.prepare_all:
        n = prepare_all()
        print(f"Prepared {n} ROM-exact level previews in {os.path.relpath(OUT_PREVIEWS, REPO_ROOT)}")
    elif args.prepare_adv:
        out_path = prepare_one_adv(args.prepare_adv)
        print(f"Prepared {os.path.relpath(out_path, REPO_ROOT)}")
    elif args.check_bleed:
        with open(args.check_bleed, "r", encoding="utf-8") as f:
            payload = json.load(f)
        mode = payload.get("editorMode") or payload.get("mode") or "multiplayer"
        arena = payload.get("arena", payload)
        if mode == "adventure" or arena.get("mode") == "adventure" or "stage_idx" in arena:
            rep = analyze_adventure_bleeds(arena)
        else:
            rep = analyze_multiplayer_bleeds(arena, mode=mode)
        print(json.dumps(rep, indent=2))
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
