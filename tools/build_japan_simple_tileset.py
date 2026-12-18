#!/usr/bin/env python3
"""Build dedicated Bank 54 'Japan Bamboo & Cobble' tileset (assets/custom_tilesets/japan_simple.chr).

Extracts every sprite [00]..[1D] cleanly from assets/reference/tileset-japan-simple.png
plus crisp Wooden Crate (2x2), Wood Deck, Cobblestone Slopes, and Steel Spikes,
and registers 'japan_simple' (chr0 = 54) in assets/custom_tilesets.json and assets/tiles.chr.

NES 4-Palette Architecture (Sky = 0x11 vivid royal azure blue):
  - Pal 0: [0x11, 0x01, 0x2C, 0x30] -> Fluffy white/cyan Clouds, HUD, Water, Steel Spikes
  - Pal 1: [0x11, 0x0A, 0x1A, 0x2A] -> Pine Forest treeline & lush Bamboo stalks
  - Pal 2: [0x11, 0x0F, 0x17, 0x27] -> Black-outlined Cobblestone ground, Wooden Scaffolding,
                                       Support Pillars, Diagonal Braces, Ladders & Wooden Crates
                                       (all sharing Pal 2 -> ZERO 2x2 palette bleed!)
  - Pal 3: [0x11, 0x01, 0x12, 0x26] -> Distant 2-tone rolling indigo Mountains & crimson accents

Usage: python3 tools/build_japan_simple_tileset.py
"""
import json
import os
import sys
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "arena_compiler"))
from tiles import NES_RGB

BASE_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_base_front_element.chr")
SPIDER_BASE_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_spider_boss.chr")
REF_SHEET = os.path.join(REPO_ROOT, "assets", "reference", "tileset-japan-simple.png")
VORTEX_SHEET = os.path.join(REPO_ROOT, "assets", "reference", "portal-vortex.png")
OUT_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_simple.chr")
OUT_SPIDER_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_simple_spider.chr")
MAIN_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")

BANK_IDX = 58
SPIDER_BANK_IDX = 59
DEFAULT_SKY = "0x11"
PALETTES = [
    ["0x11", "0x01", "0x2C", "0x30"],  # Pal 0: Clouds, Distant Indigo Mountains, HUD, Spikes
    ["0x11", "0x0A", "0x1A", "0x2A"],  # Pal 1: Pine Forest & Bamboo
    ["0x11", "0x0F", "0x17", "0x27"],  # Pal 2: Cobblestone, Wood Scaffold, Ladder, Crates
    ["0x11", "0x17", "0x26", "0x36"],  # Pal 3: Sakura Cherry Tree, Vermilion Torii Checkpoint & Red B/A
]

# Reference palette RGBs (used for nearest-color quantization when extracting from the PNG)
EXTRACT_REFS = {
    "cloud": [
        None,
        (20, 36, 132),      # 1: unused / deep shadow
        (108, 219, 238),    # 2: cyan cloud underside
        (252, 252, 252),    # 3: pure white cloud top
    ],
    "mountain": [
        None,
        (10, 20, 105),      # 1: deep navy shadow (0x01)
        (25, 55, 175),      # 2: mid indigo ridge (0x12)
        (248, 116, 96),     # 3: unused in mountain
    ],
    "forest": [
        None,
        (6, 58, 16),        # 1: deep pine shadow (0x0A)
        (24, 128, 36),      # 2: mid pine / bamboo green (0x1A)
        (115, 210, 65),     # 3: bright bamboo highlight (0x2A)
    ],
    "wood_ground": [
        None,
        (16, 12, 10),       # 1: pure black outline/mortar (0x0F)
        (132, 68, 12),      # 2: rich warm sienna brown (0x17)
        (205, 132, 42),     # 3: golden amber highlight (0x27)
    ],
}


def encode_2bpp_grid(grid: list[list[int]]) -> bytes:
    """Encode an 8x8 matrix of palette indices (0..3) into 16-byte NES 2bpp CHR."""
    out = bytearray(16)
    for y in range(8):
        p0 = p1 = 0
        for x in range(8):
            v = grid[y][x] & 3
            bit = 7 - x
            if v & 1:
                p0 |= 1 << bit
            if v & 2:
                p1 |= 1 << bit
        out[y] = p0
        out[y + 8] = p1
    return bytes(out)


def parse_tile(rows: list[str]) -> bytes:
    mp = {".": 0, "0": 0, "1": 1, "2": 2, "3": 3}
    return encode_2bpp_grid([[mp[ch] for ch in r] for r in rows])


def flip_h(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows]


def extract_sprite_tiles(
    sheet: Image.Image,
    bbox: tuple[int, int, int, int],
    tiles_w: int,
    tiles_h: int,
    kind: str,
    align_x: str = "center",
    align_y: str = "bottom",
    native_px_w: float = 157.5 / 16.0,
    native_px_h: float = 168.0 / 16.0,
    force_full_w: bool = False,
) -> list[bytes]:
    """Sample a sprite from the reference PNG onto an exact (tiles_w*8 x tiles_h*8) pixel grid
    using majority/center sampling, quantizing opaque pixels to palette indices 1..3.
    Returns row-major list of 16-byte NES CHR tiles (len = tiles_w * tiles_h).
    """
    x0, y0, x1, y1 = bbox
    sw, sh = x1 - x0, y1 - y0
    tw, th = tiles_w * 8, tiles_h * 8
    ip = sheet.load()
    refs = EXTRACT_REFS[kind]

    # Compute exact native pixel dimensions of the cropped sprite
    est_w = tw if force_full_w else max(1, min(tw, int(round(sw / native_px_w))))
    est_h = max(1, min(th, int(round(sh / native_px_h))))

    if align_x == "left":
        ox = 0
    elif align_x == "right":
        ox = tw - est_w
    else:
        ox = (tw - est_w) // 2

    if align_y == "top":
        oy = 0
    elif align_y == "center":
        oy = (th - est_h) // 2
    else:
        oy = th - est_h

    full = [[0] * tw for _ in range(th)]
    valid_idxs = [1, 2] if kind == "mountain" else ([2, 3] if kind == "cloud" else [1, 2, 3])

    for gy in range(est_h):
        sy = int(y0 + (gy + 0.5) * sh / est_h)
        sy = max(y0, min(y1 - 1, sy))
        for gx in range(est_w):
            sx = int(x0 + (gx + 0.5) * sw / est_w)
            sx = max(x0, min(x1 - 1, sx))
            r, g, b, a = ip[sx, sy]
            if a < 128:
                continue
            # Cloud white pixels are opaque white; nearest ref among valid_idxs
            best_i = valid_idxs[0]
            best_d = 10**9
            for idx in valid_idxs:
                rr, rg, rb = refs[idx]
                # Weighted perceptual distance
                d = (r - rr) ** 2 * 2 + (g - rg) ** 2 * 3 + (b - rb) ** 2 * 2
                if d < best_d:
                    best_d = d
                    best_i = idx
            if kind == "mountain":
                # Pal 0 mountain shading: 1 = solid deep navy (0x01); sunlit ridge (best_i==2) =
                # crisp 50% checkerboard dither of deep navy (1) + royal sky (0) -> exact mid-indigo!
                if best_i == 2:
                    full[oy + gy][ox + gx] = 1 if ((oy + gy + ox + gx) & 1) == 0 else 0
                else:
                    full[oy + gy][ox + gx] = 1
            else:
                full[oy + gy][ox + gx] = best_i

    # Slice into row-major 8x8 tiles
    tiles = []
    for ty in range(tiles_h):
        for tx in range(tiles_w):
            sub = [full[ty * 8 + r][tx * 8 : (tx + 1) * 8] for r in range(8)]
            tiles.append(encode_2bpp_grid(sub))
    return tiles


def build_handcrafted_extras() -> dict[int, bytes]:
    """Crisp wooden crate (2x2), wood deck plank, cobblestone slopes, steel spikes, wood underside."""
    out: dict[int, bytes] = {}

    # 0x64..0x67: 2x2 Chunky Black-Outlined Wooden Crate (from mockup, solid, Pal 2)
    # Note: 0x69..0x6C is kept verbatim from Bank 48 for the Stage 1 Breakable Brick Wall!
    crate_16 = [
        "1111111111111111",
        "1333333333333321",
        "1322222222222221",
        "1321111111111221",
        "1321222222331221",
        "1321222223311221",
        "1321222233121221",
        "1321222331221221",
        "1321223312221221",
        "1321233122221221",
        "1321331222221221",
        "1321312222221221",
        "1321111111111221",
        "1322222222222221",
        "1222222222222221",
        "1111111111111111",
    ]
    out[0x64] = parse_tile([r[0:8] for r in crate_16[0:8]])
    out[0x65] = parse_tile([r[8:16] for r in crate_16[0:8]])
    out[0x66] = parse_tile([r[0:8] for r in crate_16[8:16]])
    out[0x67] = parse_tile([r[8:16] for r in crate_16[8:16]])

    # 0x6D..0x70: Clean 2-plank Wooden Deck Beam (Left cap, Mid0, Mid1, Right cap — Oneway, Pal 2)
    deck_l = [
        "11111111",
        "13333331",
        "12222221",
        "11111111",
        "13333333",
        "12222222",
        "12222222",
        "11111111",
    ]
    deck_m0 = [
        "11111111",
        "33333331",
        "22222221",
        "11111111",
        "33313333",
        "22212222",
        "22212222",
        "11111111",
    ]
    deck_m1 = [
        "11111111",
        "33333331",
        "22222221",
        "11111111",
        "33333331",
        "22222221",
        "22222221",
        "11111111",
    ]
    deck_r = flip_h(deck_l)
    out[0x6D] = parse_tile(deck_l)
    out[0x6E] = parse_tile(deck_m0)
    out[0x6F] = parse_tile(deck_m1)
    out[0x70] = parse_tile(deck_r)

    # 0xAE..0xB1: Subtle wooden deck underside bracket shadow (Pal 2 / Pal 0)
    under_l = [
        "1221....",
        ".121....",
        "..11....",
        "........",
        "........",
        "........",
        "........",
        "........",
    ]
    under_m = [
        "11111111",
        "........",
        "........",
        "........",
        "........",
        "........",
        "........",
        "........",
    ]
    out[0xAE] = parse_tile(under_l)
    out[0xAF] = parse_tile(under_m)
    out[0xB0] = parse_tile(under_m)
    out[0xB1] = parse_tile(flip_h(under_l))

    # 0x8B..0x8C: Crisp black-outlined upward & downward steel spikes
    spk_u = [
        "..1.....",
        ".131..1.",
        ".131.131",
        "1321.131",
        "13211321",
        "12211221",
        "12211221",
        "11111111",
    ]
    spk_d = list(reversed(spk_u))
    out[0x8B] = parse_tile(spk_u)
    out[0x8C] = parse_tile(spk_d)

    # 0x17: Crisp 8x8 Swirling Galaxy Portal Vortex ('O', Pal 0)
    out[0x17] = parse_tile([
        "..1122..",
        ".122321.",
        "12333221",
        "12333321",
        "12333321",
        "12233321",
        ".123221.",
        "..2211..",
    ])

    # 0x8D..0x8E: 45-degree chunky cobblestone slopes ('/' & '\', Pal 2)
    slope_l = [
        ".......1",
        "......13",
        ".....133",
        "....1322",
        "...13221",
        "..132133",
        ".1322122",
        "13222122",
    ]
    out[0x8D] = parse_tile(slope_l)
    out[0x8E] = parse_tile(flip_h(slope_l))

    return out


def make_el(
    el_id: str,
    name: str,
    w: int,
    h: int,
    default_pal: int,
    role: str,
    tile_ids: list[int],
    parallax: bool = False,
) -> dict:
    cells = []
    for dy in range(h):
        for dx in range(w):
            tid = tile_ids[dy * w + dx]
            if tid >= 0:
                cells.append([dx, dy, tid])
    return {
        "id": el_id,
        "name": name,
        "w": w,
        "h": h,
        "defaultPal": default_pal,
        "role": role,
        "parallax": parallax,
        "coreTarget": None,
        "cells": cells,
    }


def main() -> None:
    with open(BASE_CHR, "rb") as f:
        bank = bytearray(f.read())
    assert len(bank) == 4096

    sheet = Image.open(REF_SHEET).convert("RGBA")

    def put_seq(start_tid: int, tiles: list[bytes]) -> list[int]:
        ids = []
        for i, raw in enumerate(tiles):
            tid = start_tid + i
            assert 0 <= tid < 256, f"Tile overflow: {tid:#x}"
            bank[tid * 16 : (tid + 1) * 16] = raw
            ids.append(tid)
        return ids

    # --- 1. SOLID GROUND (0x60..0x68, Pal 2) ---
    # [1B] Chunky 2x2 cobblestone (signature mockup ground!) -> 0x60..0x63
    cobble_main = put_seq(0x60, extract_sprite_tiles(sheet, (1496, 1302, 1654, 1470), 2, 2, "wood_ground"))
    # [1A] Speckled earth (top-left 8x8 tile) -> 0x68
    earth_tiles = extract_sprite_tiles(sheet, (1060, 1302, 1217, 1470), 2, 2, "wood_ground")
    earth_1 = put_seq(0x68, [earth_tiles[0]])

    # --- 2. SOLID WOODEN CRATE (0x64..0x67), BREAKABLE BRICK WALL (0x69..0x6C kept from Bank 48!),
    #        DECK BEAM (0x6D..0x70), SPIKES, SLOPES, UNDERSIDE ---
    for tid, raw in build_handcrafted_extras().items():
        bank[tid * 16 : (tid + 1) * 16] = raw
    wood_crate = [0x64, 0x65, 0x66, 0x67]
    wood_deck = [0x6D, 0x6E, 0x6F, 0x70]

    # --- 3. WOOD SCAFFOLDING (Top half = ONEWAY 0x71..0x76, Bottom half = DECOR via dedup pool) ---
    w12 = extract_sprite_tiles(sheet, (175, 1029, 332, 1197), 2, 2, "wood_ground")
    w13 = extract_sprite_tiles(sheet, (620, 1029, 777, 1197), 2, 2, "wood_ground")
    w14 = extract_sprite_tiles(sheet, (1109, 1029, 1165, 1197), 1, 2, "wood_ground")
    w15 = extract_sprite_tiles(sheet, (1496, 1029, 1654, 1197), 2, 2, "wood_ground")
    w16 = extract_sprite_tiles(sheet, (1953, 1029, 2086, 1197), 2, 2, "wood_ground")

    # Top halves into ONEWAY (0x71..0x76) so player stands cleanly on wood deck!
    w12_top = put_seq(0x71, w12[0:2])
    w13_top = put_seq(0x73, w13[0:2])
    w15_top = put_seq(0x75, w15[0:2])
    # [16] Wooden ladder into LADDER range (0x8F..0x92)!
    wood_ladder = put_seq(0x8F, w16)

    # Decor allocator: preserves 0x95..0xA2 (big_cherry_tree!), 0xA3..0xAD (big_torii + flames!),
    # 0xAE..0xB1 (wood underside), and 0xF2..0xFF (tutorial icons) verbatim from Bank 48!
    # Also uses free passable COL_EMPTY slots 0x5C..0x5F if needed, with automatic dedup & zero-skip!
    decor_pool = [0x93, 0x94] + list(range(0xB2, 0xF2)) + [0x5C, 0x5D, 0x5E, 0x5F]
    decor_cursor = [0]
    decor_cache: dict[bytes, int] = {}

    def alloc_decor(tiles: list[bytes]) -> list[int]:
        ids = []
        for raw in tiles:
            if not any(raw):
                ids.append(-1)  # empty cell — omit from stamp cells!
                continue
            if raw in decor_cache:
                ids.append(decor_cache[raw])
                continue
            assert decor_cursor[0] < len(decor_pool), f"Out of decor tile slots ({len(decor_pool)} used)!"
            tid = decor_pool[decor_cursor[0]]
            decor_cursor[0] += 1
            bank[tid * 16 : (tid + 1) * 16] = raw
            decor_cache[raw] = tid
            ids.append(tid)
        return ids

    w12_bot = alloc_decor(w12[2:4])
    w13_bot = alloc_decor(w13[2:4])
    w14_pil = alloc_decor(w14[0:2])
    w15_bot = alloc_decor(w15[2:4])

    # Solid horizon fill tile (solid '1' fill -> deep navy in Pal 0, deep pine in Pal 1)
    bg_fill_tid = alloc_decor([parse_tile(["11111111"] * 8)])[0]

    # --- 4. CLOUDS ([00]..[05], Pal 0) ---
    c00 = alloc_decor(extract_sprite_tiles(sheet, (175, 260, 309, 351), 2, 1, "cloud", align_x="right", align_y="bottom"))
    c01 = alloc_decor(extract_sprite_tiles(sheet, (620, 260, 777, 351), 2, 1, "cloud", align_x="center", align_y="bottom"))
    c02 = alloc_decor(extract_sprite_tiles(sheet, (1079, 260, 1218, 351), 2, 1, "cloud", align_x="left", align_y="bottom"))
    c03 = alloc_decor(extract_sprite_tiles(sheet, (1496, 283, 1645, 369), 2, 1, "cloud", align_x="center", align_y="bottom"))
    c04 = alloc_decor(extract_sprite_tiles(sheet, (1912, 272, 2125, 369), 3, 2, "cloud", align_x="center", align_y="bottom"))
    c05 = alloc_decor(extract_sprite_tiles(sheet, (2381, 303, 2540, 369), 2, 1, "cloud", align_x="center", align_y="bottom"))

    # --- 4b. 16x16 (2x2) Swirling Galaxy Portal Vortex (from assets/reference/portal-vortex.png Frame 1, Pal 0) ---
    vortex_im = Image.open(VORTEX_SHEET).convert("RGBA")
    vpx = vortex_im.load()
    vx0, vx1, vy0, vy1 = 84, 339, 623, 893
    vgrid = [[0] * 16 for _ in range(16)]
    for gy in range(16):
        sy = int(vy0 + (gy + 0.5) * (vy1 - vy0) / 16)
        for gx in range(16):
            sx = int(vx0 + (gx + 0.5) * (vx1 - vx0) / 16)
            r, g, b, a = vpx[sx, sy]
            if a < 128:
                continue
            lum = (r * 3 + g * 6 + b) // 10
            vgrid[gy][gx] = 3 if lum > 205 else (2 if (g > 125 or lum > 110) else 1)
    for y in range(8):
        for x in range(16):
            vgrid[15 - y][15 - x] = vgrid[y][x]
    vortex_tiles = [
        encode_2bpp_grid([vgrid[ty * 8 + r][tx * 8 : (tx + 1) * 8] for r in range(8)])
        for ty in range(2) for tx in range(2)
    ]
    portal_vortex = alloc_decor(vortex_tiles)

    # --- 5. MOUNTAINS ([06]..[0B], Pal 0 with deep navy + dithered mid-indigo ridge!) ---
    m06 = alloc_decor(extract_sprite_tiles(sheet, (175, 515, 332, 651), 2, 2, "mountain", align_y="bottom", force_full_w=True))
    m07 = alloc_decor(extract_sprite_tiles(sheet, (620, 515, 777, 651), 2, 2, "mountain", align_y="bottom", force_full_w=True))
    m09 = alloc_decor(extract_sprite_tiles(sheet, (1359, 528, 1746, 651), 5, 2, "mountain", align_y="bottom", force_full_w=True))
    m0b = alloc_decor(extract_sprite_tiles(sheet, (2384, 590, 2541, 651), 2, 1, "mountain", align_y="bottom", force_full_w=True))

    # --- 6. FOREST & BAMBOO ([0C]..[11], Pal 1) ---
    f0c = alloc_decor(extract_sprite_tiles(sheet, (199, 777, 305, 924), 2, 2, "forest", align_x="center", align_y="bottom"))
    f0d = alloc_decor(extract_sprite_tiles(sheet, (620, 786, 777, 924), 2, 2, "forest", align_y="bottom"))
    f0e = alloc_decor(extract_sprite_tiles(sheet, (1060, 777, 1217, 924), 2, 2, "forest", align_y="bottom"))
    f0f = alloc_decor(extract_sprite_tiles(sheet, (1503, 756, 1644, 924), 2, 2, "forest", align_x="center", align_y="bottom"))
    f10 = alloc_decor(extract_sprite_tiles(sheet, (1966, 756, 2077, 924), 2, 2, "forest", align_x="center", align_y="bottom"))
    f11 = alloc_decor(extract_sprite_tiles(sheet, (2386, 756, 2531, 924), 2, 2, "forest", align_x="center", align_y="bottom"))
    # Textured 2x2 Deep Pine Forest Body (layered evergreen pine silhouettes in Pal 1!)
    # Seamless organic continuation right beneath pine_forest_1 & pine_forest_2!
    forest_body_16 = [
        "1112111111121111",
        "1122211111222111",
        "1222221112222211",
        "1121211211212111",
        "1222222222222211",
        "2212212221221221",
        "1111112221111111",
        "1111122222111111",
        "1121111211112111",
        "1222112221122211",
        "2222212221222221",
        "1212111111121211",
        "1222211211222211",
        "2212212221221221",
        "1111112221111111",
        "1111111111111111",
    ]
    forest_body = alloc_decor([
        parse_tile([r[0:8] for r in forest_body_16[0:8]]),
        parse_tile([r[8:16] for r in forest_body_16[0:8]]),
        parse_tile([r[0:8] for r in forest_body_16[8:16]]),
        parse_tile([r[8:16] for r in forest_body_16[8:16]]),
    ])
    print(f"Allocated {decor_cursor[0]}/{len(decor_pool)} decor pool slots (preserving Cherry Tree 0x95..0xA2 & Torii 0xA3..0xAD!)")

    # Persist 4KB bank file (Bank 58: japan_simple)
    with open(OUT_CHR, "wb") as f:
        f.write(bank)
    print(f"Wrote {OUT_CHR} ({len(bank)} bytes)")

    # Build Bank 59: japan_simple_spider (japan_simple foreground + Bank 50 Tsuchigumo spiderwebs!)
    with open(SPIDER_BASE_CHR, "rb") as f:
        spider_bank = bytearray(f.read())
    assert len(spider_bank) == 4096
    # Overwrite portal (0x17), foreground terrain/wood/spikes/slopes/ladder (0x60..0x76, 0x8B..0x92, 0xAE..0xB1),
    # and safe non-web decor slots (0xB2..0xCF: wood scaffold/pillar, clouds, mtn_peak, mtn_hill, mtn_fill)
    spider_copy_slots = [0x17] + list(range(0x60, 0x77)) + list(range(0x8B, 0x93)) + list(range(0xAE, 0xD0))
    for slot_i in spider_copy_slots:
        off_i = slot_i * 16
        spider_bank[off_i : off_i + 16] = bank[off_i : off_i + 16]
    # Also pack pine_forest_1, pine_forest_2, forest_fill, and bamboo_cluster into 16 unused decor slots
    # (0x93..0x94, 0xB9..0xBE, 0xC4..0xC9, 0xD0..0xD1) so Stage 3 Z1 gets the full Pine+Bamboo horizon too!
    sp_pine1_slots = [0xB9, 0xBA, 0xBB, 0xBC]
    sp_pine2_slots = [0xC4, 0xC5, 0xC6, 0xC7]
    sp_ffill_slots = [0x93, 0x94, 0xBD, 0xBE]
    sp_bamb_slots  = [0xC8, 0xC9, 0xD0, 0xD1]
    for src_tids, dst_tids in (
        (f0d, sp_pine1_slots),
        (f0e, sp_pine2_slots),
        (forest_body, sp_ffill_slots),
        (f0f, sp_bamb_slots),
    ):
        for s_tid, d_tid in zip(src_tids, dst_tids):
            spider_bank[d_tid * 16 : (d_tid + 1) * 16] = bank[s_tid * 16 : (s_tid + 1) * 16]
    with open(OUT_SPIDER_CHR, "wb") as f:
        f.write(spider_bank)
    print(f"Wrote {OUT_SPIDER_CHR} ({len(spider_bank)} bytes)")

    # Patch Bank 58 & Bank 59 in assets/tiles.chr (keeping 0x0B..0x0F Celeste tiles copied from Bank 48 of tiles.chr!)
    with open(MAIN_CHR, "rb") as f:
        chr_all = bytearray(f.read())
    b48_off = 48 * 4096
    for target_b, src_bank in ((BANK_IDX, bank), (SPIDER_BANK_IDX, spider_bank)):
        bank_patch = bytearray(src_bank)
        for ci in range(0x0B, 0x10):
            co = ci * 16
            if not any(bank_patch[co : co + 16]):
                bank_patch[co : co + 16] = chr_all[b48_off + co : b48_off + co + 16]
        dst_off = target_b * 4096
        chr_all[dst_off : dst_off + 4096] = bank_patch
        print(f"Patched Bank {target_b} in {MAIN_CHR}")
    with open(MAIN_CHR, "wb") as f:
        f.write(chr_all)

    # Load Bank 48 big_cherry_tree & big_torii* element definitions directly so tile mappings match 1-to-1
    with open(CT_JSON, "r", encoding="utf-8") as f:
        doc = json.load(f)
    ts_list = doc.get("tilesets", [])
    b48_ts = next(t for t in ts_list if t["id"] == "japan_base_front_element")
    b48_els = {e["id"]: dict(e) for e in b48_ts["elements"]}
    cherry_el = dict(b48_els["big_cherry_tree"])
    cherry_el["defaultPal"] = 3
    torii_els = []
    for tid_name in ("big_torii", "big_torii_flame_1", "big_torii_flame_2", "big_torii_flame_3", "big_torii_flame_4"):
        if tid_name in b48_els:
            te = dict(b48_els[tid_name])
            te["defaultPal"] = 3
            torii_els.append(te)

    brick_el = dict(b48_els["brick_wall"])
    brick_el["name"] = "Breakable Brick Wall"
    brick_el["defaultPal"] = 2

    water_els = []
    for wid in ("top_water_1", "top_water_3"):
        if wid in b48_els:
            we = dict(b48_els[wid])
            we["defaultPal"] = 0
            water_els.append(we)

    # Build element catalog for Level Editor
    elements = [
        # Ground, Crates & Breakable Brick
        make_el("cobble_block", "Cobblestone Block", 2, 2, 2, "solid", cobble_main),
        make_el("wood_crate", "Wood Crate (Solid)", 2, 2, 2, "solid", wood_crate),
        make_el("earth_speckled", "Earth Speckled", 1, 1, 2, "solid", earth_1),
        brick_el,
        {
            "id": "upward_slope", "name": "Cobble Slope Up", "w": 2, "h": 2, "defaultPal": 2,
            "role": "slope_l", "parallax": False, "coreTarget": None,
            "cells": [[1, 0, 0x8D], [0, 1, 0x8D], [1, 1, 0x63]],
        },
        {
            "id": "downward_slope", "name": "Cobble Slope Down", "w": 2, "h": 2, "defaultPal": 2,
            "role": "slope_r", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0x8E], [0, 1, 0x62], [1, 1, 0x8E]],
        },
        # Wooden Platform, Scaffold & Ladder
        make_el("wood_deck", "Wood Deck (One-way)", 2, 1, 2, "oneway", [0x6E, 0x6F]),
        make_el("wood_deck_l", "Wood Deck Left Cap", 1, 1, 2, "oneway", [0x6D]),
        make_el("wood_deck_r", "Wood Deck Right Cap", 1, 1, 2, "oneway", [0x70]),
        make_el("wood_scaffold_l", "Wood Scaffold Left", 2, 2, 2, "oneway", w12_top + w12_bot),
        make_el("wood_scaffold_r", "Wood Scaffold Right", 2, 2, 2, "oneway", w13_top + w13_bot),
        make_el("wood_brace", "Wood Scaffold Brace", 2, 2, 2, "oneway", w15_top + w15_bot),
        make_el("wood_pillar", "Wood Support Pillar", 1, 2, 2, "decor", w14_pil),
        make_el("wood_ladder", "Wood Ladder", 2, 2, 2, "ladder", wood_ladder),
        # Hazards & Water (Pal 0)
        make_el("spikes_up", "Spikes Up", 1, 1, 0, "hazard", [0x8B]),
        make_el("spikes_down", "Spikes Down", 1, 1, 0, "hazard", [0x8C]),
        *water_els,
        # Teleportation Portal Vortex (Pal 0)
        make_el("portal_vortex", "Portal Vortex (2x2)", 2, 2, 0, "decor", portal_vortex),
        # Sakura Cherry Tree & Torii Checkpoint Gate (Pal 3)
        cherry_el,
        *torii_els,
        # Forest & Bamboo (Pal 1)
        make_el("pine_tree", "Pine Tree", 2, 2, 1, "decor", f0c),
        make_el("pine_forest_1", "Pine Forest A", 2, 2, 1, "decor", f0d),
        make_el("pine_forest_2", "Pine Forest B", 2, 2, 1, "decor", f0e),
        make_el("forest_fill", "Deep Forest Body (2x2)", 2, 2, 1, "decor", forest_body),
        make_el("bamboo_cluster", "Bamboo Cluster", 2, 2, 1, "decor", f0f),
        make_el("bamboo_single", "Bamboo Single", 2, 2, 1, "decor", f10),
        make_el("bamboo_twin", "Bamboo Twin", 2, 2, 1, "decor", f11),
        # Distant Rolling Mountains (Pal 0)
        make_el("mtn_wave", "Mountain Wave (5x2)", 5, 2, 0, "decor", m09),
        make_el("mtn_fill", "Mountain Base Fill (2x2)", 2, 2, 0, "decor", [bg_fill_tid] * 4),
        make_el("mtn_peak", "Mountain Peak", 2, 2, 0, "decor", m06),
        make_el("mtn_hill", "Mountain Hill", 2, 2, 0, "decor", m07),
        make_el("mtn_valley", "Mountain Valley", 2, 1, 0, "decor", m0b),
        # Fluffy Clouds (Pal 0)
        make_el("cloud_wide", "Cloud Wide (3x2)", 3, 2, 0, "decor", c04, parallax=True),
        make_el("cloud_left", "Cloud Left", 2, 1, 0, "decor", c00, parallax=True),
        make_el("cloud_mid", "Cloud Mid", 2, 1, 0, "decor", c01, parallax=True),
        make_el("cloud_right", "Cloud Right", 2, 1, 0, "decor", c02, parallax=True),
        make_el("cloud_compact", "Cloud Compact", 2, 1, 0, "decor", c03, parallax=True),
        make_el("cloud_small", "Cloud Small", 2, 1, 0, "decor", c05, parallax=True),
        # Preserved Tutorial Icons
        {
            "id": "dpad_right", "name": "dpad right", "w": 3, "h": 3, "defaultPal": 0,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[1, 0, 0xF2], [2, 0, 0xF7], [0, 1, 0xF3], [1, 1, 0xF4], [2, 1, 0xF5], [1, 2, 0xF6], [2, 2, 0xF8]],
        },
        {
            "id": "btn_b", "name": "button B", "w": 2, "h": 2, "defaultPal": 3,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xF9], [1, 0, 0xFA], [0, 1, 0xFB], [1, 1, 0xFC]],
        },
        {
            "id": "btn_a_press", "name": "button A press", "w": 2, "h": 2, "defaultPal": 3,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xFD], [1, 0, 0xFE], [0, 1, 0xFF], [1, 1, 0x5B]],
        },
    ]

    used_tids = {tid for el in elements for _, _, tid in el["cells"]}
    ts_entry = {
        "id": "japan_simple",
        "name": "Japan Bamboo & Cobble",
        "chr0": BANK_IDX,
        "defaultSky": DEFAULT_SKY,
        "hasScenery": True,
        "palettes": PALETTES,
        "baseTheme": "japan",
        "assignedCount": len(elements),
        "uniqueTilesUsed": len(used_tids),
        "maxTileSlots": 160,
        "roleBounds": [109, 123, 141, 142, 143, 147, 105],
        "roleUsage": {
            "solid": 9,
            "breakable": 4,
            "oneway": 10,
            "hazard": 2,
            "slope_l": 1,
            "slope_r": 1,
            "ladder": 4,
            "decor": len(used_tids) - 31,
        },
        "elements": elements,
    }
    idx = next((i for i, t in enumerate(ts_list) if t["id"] == "japan_simple"), None)
    if idx is None:
        ts_list.append(ts_entry)
    else:
        ts_list[idx] = ts_entry

    # Also register Bank 59: japan_simple_spider (japan_simple terrain + Stage 3 Z1 Tsuchigumo spiderwebs!)
    # Trim spiderweb cells that share a 2x2 NES attribute block with Stage 3 Z1 boss chamber platforms
    # (BOSS_CHAMBERS[2]: cols 200..231, rows 0..25) so webs stay crisp Pal 0 and platforms stay crisp Pal 2!
    sys.path.insert(0, REPO_ROOT)
    from tools.adv_gen.common import BOSS_CHAMBERS
    b2_rows = BOSS_CHAMBERS[2]
    b2_occ = set()
    for br, bline in enumerate(b2_rows):
        for bc, bch in enumerate(bline):
            gx = 200 + bc
            if bch in ("#", "%", "=", "|", "*", "-"):
                b2_occ.add((gx // 2, (br + 3) // 2))
                if bch == "-" and br + 1 < len(b2_rows) and b2_rows[br + 1][bc] == ".":
                    b2_occ.add((gx // 2, (br + 4) // 2))
    web_origins = {
        f"spider_web_r{wrow}c{wcol}": (wx, wy)
        for wrow, wy in ((0, 1), (1, 8), (2, 14))
        for wcol, wx in ((0, 202), (1, 209), (2, 216), (3, 223))
    }
    b50_ts = next(t for t in ts_list if t["id"] == "japan_spider_boss")
    spider_web_els = []
    for e in b50_ts["elements"]:
        if not e["id"].startswith("spider_web_"):
            continue
        ec = dict(e)
        if e["id"] in web_origins:
            wx, wy = web_origins[e["id"]]
            ec["cells"] = [
                cell for cell in e["cells"]
                if ((wx + int(cell[0])) // 2, (wy + int(cell[1]) + 3) // 2) not in b2_occ
            ]
        spider_web_els.append(ec)
    web_tids = {tid for e in spider_web_els for _, _, tid in e["cells"]}
    sp_reassigned = set(sp_pine1_slots + sp_pine2_slots + sp_ffill_slots + sp_bamb_slots)
    spider_elements = [
        dict(e) for e in elements
        if not any(tid in web_tids or tid in sp_reassigned or tid >= 0xD0 for _, _, tid in e["cells"])
    ] + [
        make_el("pine_forest_1", "Pine Forest A", 2, 2, 1, "decor", sp_pine1_slots),
        make_el("pine_forest_2", "Pine Forest B", 2, 2, 1, "decor", sp_pine2_slots),
        make_el("forest_fill", "Deep Forest Body (2x2)", 2, 2, 1, "decor", sp_ffill_slots),
        make_el("bamboo_cluster", "Bamboo Cluster", 2, 2, 1, "decor", sp_bamb_slots),
    ] + spider_web_els
    spider_used = {tid for el in spider_elements for _, _, tid in el["cells"]}
    spider_entry = {
        "id": "japan_simple_spider",
        "name": "Japan Cobble (Spider Boss)",
        "chr0": SPIDER_BANK_IDX,
        "defaultSky": DEFAULT_SKY,
        "hasScenery": True,
        "palettes": PALETTES,
        "baseTheme": "japan",
        "assignedCount": len(spider_elements),
        "uniqueTilesUsed": len(spider_used),
        "maxTileSlots": 160,
        "roleBounds": [109, 123, 141, 142, 143, 147, 105],
        "roleUsage": dict(ts_entry["roleUsage"]),
        "elements": spider_elements,
    }
    sidx = next((i for i, t in enumerate(ts_list) if t["id"] == "japan_simple_spider"), None)
    if sidx is None:
        ts_list.append(spider_entry)
    else:
        ts_list[sidx] = spider_entry

    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    print(f"Registered japan_simple (chr0={BANK_IDX}, {len(elements)} elements, {len(used_tids)} unique tiles) in {CT_JSON}")
    print(f"Registered japan_simple_spider (chr0={SPIDER_BANK_IDX}, {len(spider_elements)} elements, {len(spider_used)} unique tiles) in {CT_JSON}")

    # --- 7. Render NES-exact 256x192 Mockup Scene Preview (strict NES 2x2 attribute blocks!) ---
    pal_rgb = [[NES_RGB[int(c, 16)] for c in p] for p in PALETTES]
    el_by_id = {e["id"]: e for e in elements}

    W_T, H_T = 32, 24  # 256x192 gameplay area (below 3-row HUD)
    nt = [[0] * W_T for _ in range(H_T)]
    attr = [[0] * (W_T // 2) for _ in range(H_T // 2)]
    wanted = [[None] * W_T for _ in range(H_T)]

    def stamp(el_id: str, x: int, y: int, pal: int | None = None):
        el = el_by_id[el_id]
        p = el["defaultPal"] if pal is None else pal
        for dx, dy, tid in el["cells"]:
            cx, cy = x + dx, y + dy
            if 0 <= cx < W_T and 0 <= cy < H_T:
                nt[cy][cx] = tid
                wanted[cy][cx] = p
                attr[cy // 2][cx // 2] = p

    # Sky clouds (Pal 0, top rows 2..7)
    stamp("cloud_wide", 0, 2)
    stamp("cloud_compact", 8, 6)
    stamp("cloud_wide", 14, 2)
    stamp("cloud_wide", 16, 2)
    stamp("cloud_small", 20, 6)
    stamp("cloud_wide", 29, 2)

    # Distant rolling indigo mountains right on rows 14..15 (directly meeting forest treeline on row 16!)
    for mx in range(0, 32, 5):
        stamp("mtn_wave", mx, 14)

    # Pine forest treeline & textured deep forest body across ALL open columns (Pal 1, rows 16..19!)
    for fx in [0, 2, 4, 16, 18, 28, 30]:
        stamp("pine_forest_2" if (fx % 4 == 0) else "pine_forest_1", fx, 16)
        stamp("forest_fill", fx, 18)
    for fx in [16, 18]:
        stamp("forest_fill", fx, 20)

    # Bamboo stalks on left (Pal 1, rows 16..19)
    stamp("bamboo_cluster", 2, 16)
    stamp("bamboo_twin", 2, 18)

    # Wooden scaffolding platform (Pal 2, rows 16..19, cols 6..15 — exact 2x2 aligned, 0 clashes!)
    stamp("wood_scaffold_l", 6, 16)
    stamp("wood_ladder", 8, 16)
    stamp("wood_ladder", 8, 18)
    stamp("wood_scaffold_r", 10, 16)
    stamp("wood_brace", 12, 16)
    stamp("wood_scaffold_r", 14, 16)
    stamp("wood_pillar", 6, 18)
    stamp("wood_pillar", 11, 18)
    stamp("wood_pillar", 13, 18)
    stamp("wood_pillar", 15, 18)

    # Sakura Cherry Tree & Lit Torii Checkpoint Gate on solid ground right of the water pit (Pal 3!)
    stamp("big_cherry_tree", 20, 16)
    stamp("big_torii_flame_1", 24, 17)

    # Teleportation Portal Vortex hovering cleanly right of the Torii Gate (Pal 0, cols 28..29, rows 18..19!)
    stamp("portal_vortex", 28, 18)

    # Wooden crate on left & Breakable Brick Wall on right (Pal 2, rows 18..19)
    stamp("wood_crate", 0, 18)
    stamp("brick_wall", 30, 18)

    # Chunky cobblestone ground with a foaming water pit right after the scaffold (Pal 2 ground + Pal 0 water!)
    for gx in range(0, 32, 2):
        if gx in (16, 18):
            continue
        stamp("cobble_block", gx, 20)
        stamp("cobble_block", gx, 22)
    stamp("top_water_1", 16, 22)

    # Count any 2x2 palette clashes in the mockup scene!
    clashes = 0
    for ay in range(H_T // 2):
        for ax in range(W_T // 2):
            ps = {wanted[ay * 2 + dy][ax * 2 + dx] for dy in (0, 1) for dx in (0, 1)} - {None}
            if len(ps) > 1:
                clashes += 1
    print(f"NES Mockup scene 2x2 palette clashes: {clashes}")

    # Render strict NES PPU output
    scene = Image.new("RGB", (W_T * 8, H_T * 8), pal_rgb[0][0])
    spix = scene.load()
    for ty in range(H_T):
        for tx in range(W_T):
            tid = nt[ty][tx]
            if tid == 0:
                continue
            p = pal_rgb[attr[ty // 2][tx // 2]]
            td = bank[tid * 16 : (tid + 1) * 16]
            for r in range(8):
                b0, b1 = td[r], td[r + 8]
                for c in range(8):
                    bit = 7 - c
                    v = ((b0 >> bit) & 1) | (((b1 >> bit) & 1) << 1)
                    if v:
                        spix[tx * 8 + c, ty * 8 + r] = p[v]

    scratch_dir = "/home/brodrigues/.gemini/antigravity-cli/brain/f6cf64a1-2cb2-4c25-ab63-f6460b96c038/scratch"
    os.makedirs(scratch_dir, exist_ok=True)
    scene_path = os.path.join(scratch_dir, "bank54_mockup_scene.png")
    scene.resize((scene.width * 3, scene.height * 3), Image.NEAREST).save(scene_path)
    print(f"Saved {scene_path}")

    # Also render a nice element showcase sheet of all Bank 54 elements in their actual palettes!
    cols_per_row = 6
    cell_w, cell_h = 56, 36
    rows_n = (len(elements) + cols_per_row - 1) // cols_per_row
    sh_img = Image.new("RGB", (cols_per_row * cell_w + 16, rows_n * cell_h + 16), pal_rgb[0][0])
    sh_pix = sh_img.load()
    for idx_e, el in enumerate(elements):
        gx = 8 + (idx_e % cols_per_row) * cell_w
        gy = 8 + (idx_e // cols_per_row) * cell_h
        p = pal_rgb[el["defaultPal"]]
        for dx, dy, tid in el["cells"]:
            td = bank[tid * 16 : (tid + 1) * 16]
            for r in range(8):
                b0, b1 = td[r], td[r + 8]
                for c in range(8):
                    bit = 7 - c
                    v = ((b0 >> bit) & 1) | (((b1 >> bit) & 1) << 1)
                    if v:
                        px_x = gx + dx * 8 + c
                        px_y = gy + dy * 8 + r
                        if 0 <= px_x < sh_img.width and 0 <= px_y < sh_img.height:
                            sh_pix[px_x, px_y] = p[v]
    showcase_path = os.path.join(scratch_dir, "bank54_elements_showcase.png")
    sh_img.resize((sh_img.width * 3, sh_img.height * 3), Image.NEAREST).save(showcase_path)
    print(f"Saved {showcase_path}")


if __name__ == "__main__":
    main()
