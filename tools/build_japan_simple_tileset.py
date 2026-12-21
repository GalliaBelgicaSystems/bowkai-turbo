#!/usr/bin/env python3
"""Build Bank 58 'Japan Coastal Village' (japan_simple) & Bank 59 'Japan Spider Boss' (japan_simple_spider).

NES 4-Palette Architecture (v3A Kirby Zero-Hole Horizon, Sky = 0x11 azure, ZERO IRQ, ZERO 2x2 bleeds):
  - Pal 0: [0x11, 0x01, 0x2C, 0x30] -> 2-Row Midnight-Black HUD, Fluffy Clouds, Distant Snow-Capped
                                       Mt. Fuji & Japanese Village/Hills Silhouette, Continuous Kirby
                                       Sparkling Sea, Foreground Water Waves & Full 8x8 Steel Spikes
  - Pal 1: [0x11, 0x0F, 0x17, 0x2A] -> Integrated Kirby-Style 16x16 Green-Grass-Topped Brown Earth
                                       Ground (0x64..0x67, 100% solid, zero sky holes above ground!)
  - Pal 2: [0x11, 0x0F, 0x17, 0x27] -> Crisp Black-Outlined Beveled Underground Earth (0x60..0x63),
                                       Solid Chunky Cobble Breakable Wall (0x69..0x6C), Light Half-High
                                       Wood Decks (0x6D..0x70) & Brittle Planks (0x0D/0x12), Ladders
  - Pal 3: [0x11, 0x17, 0x26, 0x36] -> Sakura Cherry Tree (0x95..0xA2), Vermilion Torii Checkpoint
                                       + 4 Flame Frames (0xA3..0xAD), & Tutorial B/A Icons

Usage: python3 tools/build_japan_simple_tileset.py
"""
import json
import os
import sys
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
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
DEFAULT_SKY = "0x12"
PALETTES = [
    ["0x12", "0x01", "0x2C", "0x30"],  # Pal 0: 2-Row Midnight HUD, Clouds, Mountain Chain+Fuji, Waterfall, Sparkling Sea, Water, Full-Height Spikes
    ["0x12", "0x01", "0x0A", "0x2B"],  # Pal 1: Shared 0x01 mountain indigo! #005800 Deep Pine Forest + #58F898 Kirby Jade-Mint Turf & Villages!
    ["0x12", "0x0F", "0x17", "0x27"],  # Pal 2: Cobble Breakables, Light Half-High Wood Decks/Brittle Planks, Ladders
    ["0x12", "0x17", "0x26", "0x36"],  # Pal 3: Sakura Cherry Tree, Vermilion Torii Checkpoint, Full 8x8 Red Springboard & Red B/A
]

EXTRACT_REFS = {
    "cloud": [None, (20, 36, 132), (108, 219, 238), (252, 252, 252)],
    "wood_ground": [None, (18, 12, 8), (168, 72, 20), (236, 160, 48)],
}


def encode_2bpp_grid(grid: list[list[int]]) -> bytes:
    p0, p1 = bytearray(8), bytearray(8)
    for r in range(8):
        b0 = b1 = 0
        for c in range(8):
            v = grid[r][c] & 3
            bit = 7 - c
            if v & 1:
                b0 |= 1 << bit
            if v & 2:
                b1 |= 1 << bit
        p0[r], p1[r] = b0, b1
    return bytes(p0) + bytes(p1)


def decode_2bpp_grid(raw16: bytes) -> list[list[int]]:
    out = []
    for r in range(8):
        b0, b1 = raw16[r], raw16[r + 8]
        out.append([((b0 >> (7 - c)) & 1) | (((b1 >> (7 - c)) & 1) << 1) for c in range(8)])
    return out


def parse_tile(rows8: list[str]) -> bytes:
    assert len(rows8) == 8
    grid = []
    for line in rows8:
        assert len(line) == 8
        grid.append([0 if ch == "." else int(ch) for ch in line])
    return encode_2bpp_grid(grid)


def flip_h(rows8: list[str]) -> list[str]:
    return [r[::-1] for r in rows8]


def rot_ccw(rows8: list[str]) -> list[str]:
    return ["".join(rows8[c][7 - r] for c in range(8)) for r in range(8)]


def rot_cw(rows8: list[str]) -> list[str]:
    return ["".join(rows8[7 - c][r] for c in range(8)) for r in range(8)]


def dark_back_raw(raw16: bytes) -> bytes:
    """Replace transparent (0) pixels with color 1 (0x0A deep forest green in Pal 2, 0x01 midnight in Pal 0)."""
    g = decode_2bpp_grid(raw16)
    return encode_2bpp_grid([[1 if v == 0 else v for v in row] for row in g])


def is_sky_bg(r: int, g: int, b: int) -> bool:
    return b > 140 and r < 85 and g < 145 and (b - r) > 85


def nearest_idx(r: int, g: int, b: int, ref_cols: list) -> int:
    best_i, best_d = 1, 10**9
    for i in (1, 2, 3):
        rr, gg, bb = ref_cols[i]
        d = (r - rr) ** 2 + (g - gg) ** 2 + (b - bb) ** 2
        if d < best_d:
            best_d, best_i = d, i
    return best_i


def extract_sprite_tiles(
    img: Image.Image,
    bbox: tuple[int, int, int, int],
    w_tiles: int,
    h_tiles: int,
    ref_key: str,
    *,
    align_x: str = "center",
    align_y: str = "bottom",
) -> list[bytes]:
    x0, y0, x1, y1 = bbox
    crop = img.crop((x0, y0, x1, y1))
    cw, ch = crop.size
    pix = crop.load()
    min_x, min_y, max_x, max_y = cw, ch, -1, -1
    for y in range(ch):
        for x in range(cw):
            r, g, b, a = pix[x, y]
            if a > 128 and not is_sky_bg(r, g, b):
                if x < min_x: min_x = x
                if x > max_x: max_x = x
                if y < min_y: min_y = y
                if y > max_y: max_y = y
    if max_x < min_x:
        return [bytes(16)] * (w_tiles * h_tiles)
    fg_w = max_x - min_x + 1
    fg_h = max_y - min_y + 1
    out_w, out_h = w_tiles * 8, h_tiles * 8
    scale = min(out_w / fg_w, out_h / fg_h)
    dst_w = max(1, min(out_w, int(round(fg_w * scale))))
    dst_h = max(1, min(out_h, int(round(fg_h * scale))))
    ox = (out_w - dst_w) // 2 if align_x == "center" else (0 if align_x == "left" else out_w - dst_w)
    oy = (out_h - dst_h) if align_y == "bottom" else (0 if align_y == "top" else (out_h - dst_h) // 2)

    ref_cols = EXTRACT_REFS[ref_key]
    grid = [[0] * out_w for _ in range(out_h)]
    for dy in range(dst_h):
        sy0 = min_y + int(dy * fg_h / dst_h)
        sy1 = max(sy0 + 1, min_y + int((dy + 1) * fg_h / dst_h))
        for dx in range(dst_w):
            sx0 = min_x + int(dx * fg_w / dst_w)
            sx1 = max(sx0 + 1, min_x + int((dx + 1) * fg_w / dst_w))
            counts = [0, 0, 0, 0]
            for sy in range(sy0, min(max_y + 1, sy1)):
                for sx in range(sx0, min(max_x + 1, sx1)):
                    r, g, b, a = pix[sx, sy]
                    if a < 128 or is_sky_bg(r, g, b):
                        counts[0] += 1
                    else:
                        counts[nearest_idx(r, g, b, ref_cols)] += 1
            fg_tot = counts[1] + counts[2] + counts[3]
            if fg_tot == 0 or fg_tot * 3 < (counts[0] + fg_tot):
                grid[oy + dy][ox + dx] = 0
            else:
                if ref_key == "wood_ground" and counts[1] * 3 >= fg_tot:
                    grid[oy + dy][ox + dx] = 1
                else:
                    grid[oy + dy][ox + dx] = max((1, 2, 3), key=lambda k: counts[k])

    tiles = []
    for ty in range(h_tiles):
        for tx in range(w_tiles):
            sub = [grid[ty * 8 + r][tx * 8 : (tx + 1) * 8] for r in range(8)]
            tiles.append(encode_2bpp_grid(sub))
    return tiles


def make_el(el_id, name, w, h, default_pal, role, tile_ids, parallax=False):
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


def apply_midnight_hud_font(bank: bytearray) -> None:
    """Convert Bank 58/59 HUD font (0x20..0x5A) and HUD icons (0x01..0x0A) to crisp
    2-row Midnight-Black (0x01) bar + pure white (0x30) text + cyan (0x2C) pips (Pal 0)."""
    # 0x01: Solid midnight-black fill
    bank[0x01 * 16 : 0x02 * 16] = parse_tile(["11111111"] * 8)
    # 0x02 (TILE_DIVIDER): Midnight-black bar with crisp 1px cyan bottom rule on row 7 (Sprite-0 split!)
    bank[0x02 * 16 : 0x03 * 16] = parse_tile(["11111111"] * 7 + ["22222222"])
    # 0x04 (TILE_AMMO_FULL): Crisp arrow icon on midnight-black
    bank[0x04 * 16 : 0x05 * 16] = parse_tile([
        "11133111",
        "11333311",
        "13333331",
        "11132111",
        "11132111",
        "11232211",
        "11111111",
        "11111111",
    ])
    # 0x05 (TILE_AMMO_NONE): Hollow cyan arrow slot on midnight-black
    bank[0x05 * 16 : 0x06 * 16] = parse_tile([
        "11121111",
        "11212111",
        "11121111",
        "11121111",
        "11121111",
        "11111111",
        "11111111",
        "11111111",
    ])
    # 0x09 (TILE_HEART_FULL): Crisp mockup filled LIFE square pip (white + cyan shadow on midnight-black)
    bank[0x09 * 16 : 0x0A * 16] = parse_tile([
        "11111111",
        "13333331",
        "13333321",
        "13333321",
        "13333321",
        "13222221",
        "11111111",
        "11111111",
    ])
    # 0x0A (TILE_HEART_NONE): Crisp hollow LIFE square pip
    bank[0x0A * 16 : 0x0B * 16] = parse_tile([
        "11111111",
        "12222221",
        "12111121",
        "12111121",
        "12111121",
        "12222221",
        "11111111",
        "11111111",
    ])
    # Convert ASCII 0x20..0x5A (except 0x40 on spider bank? Wait: 0x40 is '@', never used in HUD;
    # spider_web uses 0x40! So skip 0x40 to keep spider_web intact on Bank 59 too!)
    for code in range(0x20, 0x5B):
        if code == 0x40:
            continue
        raw = bytes(bank[code * 16 : (code + 1) * 16])
        g = decode_2bpp_grid(raw)
        ng = [[3 if v >= 2 else 1 for v in row] for row in g]
        bank[code * 16 : (code + 1) * 16] = encode_2bpp_grid(ng)


def main() -> None:
    with open(BASE_CHR, "rb") as f:
        bank = bytearray(f.read())
    assert len(bank) == 4096

    sheet = Image.open(REF_SHEET).convert("RGBA")

    def put_tile(tid: int, raw: bytes) -> int:
        bank[tid * 16 : (tid + 1) * 16] = raw
        return tid

    def put_seq(start_tid: int, tiles: list[bytes]) -> list[int]:
        return [put_tile(start_tid + i, t) for i, t in enumerate(tiles)]

    # --- 0. Midnight-Black 2-Row HUD Font & Icons (0x01..0x0A, 0x20..0x5A except 0x40) ---
    apply_midnight_hud_font(bank)

    # --- 1. KIRBY SEAMLESS JADE-MINT TURF GROUND (0x60..0x68, SOLID, Pal 1: 1=0x01 border, 2=0x0A tufts, 3=0x2B #58F898 turf) ---
    # Auto-tiled in BANK13 (Pass A): 0x60 mid, 0x61 bot, 0x62 cliff_l, 0x63 cliff_r, 0x64 top, 0x65 thin, 0x66 top_l, 0x67 top_r, 0x68 pillar
    earth_sq = put_seq(0x60, [
        parse_tile(["33333333","32333333","33333333","33333233","33333333","33233333","33333333","33333323"]),  # 0x60 mid
        parse_tile(["33333333","32333333","33333333","33333233","33333333","33233333","33333333","11111111"]),  # 0x61 bot
        parse_tile(["13333333","13233333","13333333","13333233","13333333","13233333","13333333","13333323"]),  # 0x62 cliff_l
        parse_tile(["33333321","32333321","33333321","33333221","33333321","33233321","33333321","33333221"]),  # 0x63 cliff_r
    ])

    # --- 1B. BRITTLE / CRUMBLING HALF-HEIGHT LIGHT WOOD PLATFORM (0x0D normal, 0x12 shaking, Pal 2) ---
    # Exact sleek light half-height golden-tan wood plank style from mockup, with crisp crack notches!
    put_tile(0x0D, parse_tile([
        "11111111",
        "13331331",
        "13221231",
        "12212221",
        "11111111",
        "13213221",
        "12212221",
        "11111111",
    ]))
    put_tile(0x12, parse_tile([
        "111.1111",
        "1331.331",
        "1221.231",
        "121..121",
        "111.1111",
        "132.1321",
        "121..121",
        "111.1111",
    ]))

    # --- 1C. FULL 8x8 FAMICOM RED-COIL SPRINGBOARD (0x0F, TILE_SPRING, Pal 3!) ---
    # Chunky 8px gleaming steel top & bottom plates (1=0x17 dark rim, 3=0x36 highlight) + bold red zigzag coil (2=0x26)!
    put_tile(0x0F, parse_tile([
        "13333331",
        "11111111",
        ".122221.",
        ".11.221.",
        ".122221.",
        ".122.11.",
        "13333331",
        "11111111",
    ]))

    # --- 2. KIRBY TURF TOP / CORNERS / PILLAR (0x64..0x68, SOLID, Pal 1) ---
    grass_earth = put_seq(0x64, [
        parse_tile(["11111111","33333333","32333233","33333333","33323333","33333333","32333333","33333233"]),  # 0x64 top
        parse_tile(["11111111","33333333","32333233","33333333","33323333","33333333","32333333","11111111"]),  # 0x65 thin
        parse_tile([".1111111","13333333","13233233","13333333","13323333","13333333","13233333","13333233"]),  # 0x66 top_l
        parse_tile(["1111111.","33333331","32333221","33333321","33323321","33333321","32333321","33333221"]),  # 0x67 top_r
    ])
    earth_1 = put_seq(0x68, [
        parse_tile(["13333321","13233321","13333321","13333221","13333321","13233321","13333321","13333221"]),  # 0x68 pillar
    ])

    # --- 3. BREAKABLE BRICK WALL (0x69..0x6C, Pal 2): Chunky Round Cobblestone from last round! ---
    cobble_brk = put_seq(0x69, extract_sprite_tiles(sheet, (1496, 1302, 1654, 1470), 2, 2, "wood_ground"))

    # --- 4. ONE-WAY WOOD DECKS (Sky-backed 0x6D..0x70 & Forest-backed 0x71..0x74),
    #        WOOD SCAFFOLD TOPS (0x75..0x7A), UNDERSIDE (0xAE..0xB1) ---
    deck_l_raw = parse_tile(["11111111","13333333","13222212","12222212","11111111","13222222","12222222","11111111"])
    deck_m1_raw = parse_tile(["11111111","33333333","22122222","22122222","11111111","33333313","22222212","11111111"])
    deck_m2_raw = parse_tile(["11111111","33333333","22222122","22222122","11111111","33133333","22122222","11111111"])
    deck_r_raw = parse_tile(flip_h(["11111111","13333333","13222212","12222212","11111111","13222222","12222222","11111111"]))
    put_seq(0x6D, [deck_l_raw, deck_m1_raw, deck_m2_raw, deck_r_raw])
    # Forest-backed wood deck (0x71..0x74 — identical solid deck, paired cleanly with 0x0A forest below!)
    put_seq(0x71, [dark_back_raw(deck_l_raw), dark_back_raw(deck_m1_raw), dark_back_raw(deck_m2_raw), dark_back_raw(deck_r_raw)])

    w12 = extract_sprite_tiles(sheet, (175, 1029, 332, 1197), 2, 2, "wood_ground")
    w13 = extract_sprite_tiles(sheet, (620, 1029, 777, 1197), 2, 2, "wood_ground")
    w14 = extract_sprite_tiles(sheet, (1109, 1029, 1165, 1197), 1, 2, "wood_ground")
    w15 = extract_sprite_tiles(sheet, (1496, 1029, 1654, 1197), 2, 2, "wood_ground")
    w16 = extract_sprite_tiles(sheet, (1953, 1029, 2086, 1197), 2, 2, "wood_ground")
    # 0x75..0x76: Forest-backed wood brace top (oneway); 0x77..0x7A: Sky-backed scaffold L/R top (oneway)
    put_seq(0x75, [dark_back_raw(w15[0]), dark_back_raw(w15[1])])
    put_seq(0x77, w12[0:2])
    put_seq(0x79, w13[0:2])

    # 0xAE..0xB1: Clean bridge underside brackets (sky-backed)
    under_l = ["11111111",".1321...",".121....","..11....","........","........","........","........"]
    under_m = ["11111111","........","........","........","........","........","........","........"]
    put_seq(0xAE, [parse_tile(under_l), parse_tile(under_m), parse_tile(under_m), parse_tile(flip_h(under_l))])

    # --- 5. HAZARDS (Canonical Unified Bold Single-Tooth Faceted Spikes across ALL biomes: 0x8B/0x8C, 0x0B/0x0C, Pal 0), SLOPES (0x8D..0x8E), LADDERS (0x8F..0x94) ---
    spk_u = [
        "...3....",
        "..131...",
        "..1321..",
        ".13321..",
        ".132221.",
        "1332221.",
        "13222221",
        "11111111",
    ]
    put_tile(0x8B, parse_tile(spk_u))
    put_tile(0x8C, parse_tile(list(reversed(spk_u))))
    put_tile(0x0B, parse_tile(rot_ccw(spk_u)))
    put_tile(0x0C, parse_tile(rot_cw(spk_u)))

    # Seamless Kirby jade-mint 45-degree slopes (Pal 1)
    slope_l = [".......1","......13",".....133","....1323","...13333","..132333",".1333323","13233333"]
    put_tile(0x8D, parse_tile(slope_l))
    put_tile(0x8E, parse_tile(flip_h(slope_l)))

    # 0x8F..0x92: Sky-backed wooden ladder (2x2); 0x93..0x94: Forest-backed wooden ladder (2x1 repeating!)
    wood_ladder_sky = put_seq(0x8F, w16)
    wood_ladder_for = put_seq(0x93, [dark_back_raw(w16[0]), dark_back_raw(w16[1])])

    # --- 6. DECOR SLOTS (0x22..0x2C, 0x2F, 0x3B..0x3F, 0xAE..0xD2 shared IDENTICALLY on Bank 58 & Bank 59!) ---
    # Preserves HUD ASCII (0x20, 0x21, 0x2D, 0x2E, 0x30..0x3A, 0x41..0x5A), Sakura+Torii (0x95..0xAD),
    # Clouds (0xBD..0xC1), Bank 59 spiderwebs (0x40, 0x5B..0x5F, 0xD3..0xFF), and Bank 58 tutorials (0xF2..0xFF, 0x5B)!

    # A. Multi-Row Organic Rolling Deep Pine Horizon Forest (Pal 1: 0=0x12 sky, 1=0x01 mountain indigo, 2=0x0A #005800 deep pine, 3=0x2B jade-mint!)
    fs_top     = parse_tile(["........","..2222..",".222222.","22222222","22212222","22122221","22222122","21222222"])
    for_mid_a  = parse_tile(["22211222","22122122","22222222","21222212","12222221","22211222","22222222","22122122"])
    fm_top     = parse_tile(["11111111","11222211","12222221","22222222","22212222","22122221","22222122","21222222"])
    for_mid_b  = parse_tile(["21222212","12222221","22211222","22222222","22122122","22222222","21222212","12222221"])
    for_tl     = parse_tile(["........",".....222","...22222","..222222",".2222122",".2222222","22212222","22222212"])
    for_tr     = parse_tile(["........","222.....","22222...","222222..","2212222.","2222222.","22221222","21222222"])
    fm_sl_l    = parse_tile(["..111111",".1222211","12222221","22222222","22212222","22122221","22222122","21222222"])
    fm_sl_r    = parse_tile(["111111..","1122221.","12222221","22222222","22212222","22122221","22222122","21222222"])
    for_bot_a  = parse_tile(["22221222","22122221","22222122","21221222","12112211","11121112","12111211","11111111"])
    for_bot_b  = parse_tile(["22122212","22221222","21222212","22212122","11212112","11221121","11112112","11111111"])
    fh_sl_l    = parse_tile(["11111111","11111111","11111221","11112222","11122222","11222122","12222222","22212221"])
    fh_sl_r    = parse_tile(["11111111","11111111","12211111","22221111","22222111","22122211","22222221","12221222"])
    fh_flank_l = parse_tile(["11111222","11122222","11222212","12222222","22212222","22222122","21222222","22221221"])
    fh_flank_r = parse_tile(["22211111","22222111","21222211","22222221","22221222","22122222","22222212","12212222"])

    # B. Kirby Sparkling Sea (0xB4..0xB5 deep, 0xC7..0xCA top/body, Pal 0)
    sea_top_a  = parse_tile(["33223322","........","2232...2","........",".22..232","........","2...22..","........"])
    sea_top_b  = parse_tile(["22332233","........","..2232..","........","232..22.","........","...22..2","........"])
    sea_body_a = parse_tile([".222....","........","....232.","........","22....2.","........","...222..","........"])
    sea_body_b = parse_tile(["....222.","........",".232....","........","..2..22.","........","222.....","........"])
    sea_deep_a = parse_tile(["..22....","........",".....22.","........",".22.....","........","....22..","........"])
    sea_deep_b = parse_tile([".....22.","........",".22.....","........","....22..","........","..22....","........"])

    # C. Villages Stamped Directly On Top Of The Deep Pine Forest (0xBA..0xBC, 0xC2..0xC6, 0x26, Pal 1!)
    vf_pag_t  = parse_tile(["...11...","...11...","..1331..",".111111.","2.1331.2","21111112","22133122","21111112"])
    vf_pag_tf = parse_tile(["22211222","22211222","22133122","21111112","22133122","21111112","22133122","21111112"])
    vf_pag_b  = parse_tile(["11111111","22133122","11111111","21333312","11111111","11311311","11333311","11111111"])
    vf_hut_a  = parse_tile(["22211222","22111122","21133112","11111111","11333311","11311311","11333311","11111111"])
    vf_hut_b  = parse_tile(["22122222","22211222","22133122","21111112","11333311","11331311","11333311","11111111"])
    vf_shr_l  = parse_tile(["22222111","22211333","21111111","11133333","12133133","11133133","11133333","11111111"])
    vf_shr_r  = parse_tile(["11122222","33311222","11111112","33333111","33133121","33133111","33333111","11111111"])
    vf_tor_l  = parse_tile(["22221222","13333333","21111111","22312222","21333333","12312211","11311111","11111111"])
    vf_tor_r  = parse_tile(["22122222","33333331","11111112","22221322","33333312","11221321","11111311","11111111"])

    # D. Towering Multi-Row Japanese Alps + Grand Snow-Capped Mt. Fuji + Hokusai Cloud Rings (Pal 0!)
    fj_pk_l     = parse_tile(["........","........","........",".......3","......33",".....333","....3333","...33333"])
    fj_pk_r     = parse_tile(["........","........","........","3.......","33......","333.....","3332....","33322..."])
    mtn_sl_l    = parse_tile([".......2","......22",".....222","....2221","...22111","..221111",".2211111","22111111"])
    fj_m2       = parse_tile(["..333333",".3333333","33333333","33323333","22222332","22212222","21111211","11111111"])
    fj_m3       = parse_tile(["33322...","333221..","3322111.","32221111","22111111","21111111","11111111","11111111"])
    mtn_sl_r    = parse_tile(["1.......","11......","111.....","1111....","11111...","111111..","1111111.","11111111"])
    mc_pk_a     = parse_tile(["........","....3...","...332..","..33211.",".2221111","22211111","22111111","21111111"])
    mc_val      = parse_tile(["........","........","........","........","1.......","11....22","111..221","11112211"])
    alp_pk_l    = parse_tile(["........",".......3","......33",".....333","....3332","...32222","..222211",".2221111"])
    alp_pk_r    = parse_tile(["........","3.......","33......","332.....","3221....","22111...","211111..","1111111."])
    mtn_ridge_l = parse_tile(["11111221","11112211","11122111","11221111","12211111","22111111","21111111","11111111"])
    cm_sl_l     = parse_tile([".......2","......22","...33322",".3333333","33333333",".2222222",".2211111","22111111"])
    cm_mid_a    = parse_tile(["11111111","11333111","33333331","33333333","22333322","12222221","11111111","11111111"])
    cm_sl_r     = parse_tile(["1.......","11......","13333...","3333333.","33333333","2222222.","111111..","1111111."])

    # E. Mountain Waterfall Cascading Into The Sea (Pal 0: 0x3D/3E top, 0x3F/2B mid, 0x2C/2F foaming splash!)
    wf_top_l = parse_tile(["11111...","111111..","1111111.","11111222","11112332","11112323","11112232","11112323"])
    wf_top_r = parse_tile([".....222","....2211","...22111","22211111","33221111","23321111","32221111","23221111"])
    wf_mid_l = parse_tile(["11112322","11112232","11112332","11112233","11112322","11112332","11112232","11112323"])
    wf_mid_r = parse_tile(["32321111","23221111","22321111","33221111","23221111","32321111","23221111","33221111"])
    wf_bot_l = parse_tile(["11112322","11112232","11123332","11233333","12332333","23333323","33323333","33333333"])
    wf_bot_r = parse_tile(["32321111","23221111","33322111","33333211","33323321","32333332","33332333","33333333"])

    # Pack shared extended panorama tiles into unused non-HUD punctuation slots (0x22..0x2C, 0x2F, 0x3B..0x3F)
    put_seq(0x22, [
        fh_sl_l, fh_sl_r, fh_flank_l, fh_flank_r,  # 0x22..0x25
        vf_pag_tf,                                  # 0x26
        alp_pk_l, alp_pk_r, mtn_ridge_l, cm_sl_l,   # 0x27..0x2A
        wf_mid_r, wf_bot_l,                         # 0x2B..0x2C
    ])
    put_tile(0x2F, wf_bot_r)
    put_seq(0x3B, [cm_mid_a, cm_sl_r, wf_top_l, wf_top_r, wf_mid_l])  # 0x3B..0x3F

    put_seq(0xAE, [
        fs_top, for_mid_a, fm_top, for_mid_b,    # 0xAE..0xB1
        for_tl, for_tr, sea_deep_a, sea_deep_b,  # 0xB2..0xB5
        fm_sl_l, fm_sl_r, for_bot_a, for_bot_b,  # 0xB6..0xB9
        vf_pag_t, vf_pag_b, vf_hut_a,            # 0xBA..0xBC
    ])

    # 0xBD..0xC1: Crisp Fluffy Clouds (Pal 0)
    c_wide = extract_sprite_tiles(sheet, (1912, 272, 2125, 369), 3, 2, "cloud", align_x="center", align_y="bottom")
    c_comp = extract_sprite_tiles(sheet, (1496, 283, 1645, 369), 2, 1, "cloud", align_x="center", align_y="bottom")
    put_seq(0xBD, c_wide[3:6])  # 3x1 bottom row holds the complete crisp cloud!
    put_seq(0xC0, c_comp[0:2])  # 2x1 compact cloud

    put_seq(0xC2, [
        vf_hut_b, vf_shr_l, vf_shr_r, vf_tor_l, vf_tor_r,      # 0xC2..0xC6
        sea_top_a, sea_top_b, sea_body_a, sea_body_b,          # 0xC7..0xCA
        fj_pk_l, fj_pk_r, mtn_sl_l, fj_m2, fj_m3, mtn_sl_r,    # 0xCB..0xD0
        mc_pk_a, mc_val,                                        # 0xD1..0xD2
    ])

    # 0x17 (TILE_PORTAL): Seamless Kirby sparkling sea behind the animated 4-sprite OAM Portal Vortex (Pal 0)!
    put_tile(0x17, sea_body_a)

    # 0xE6..0xE9: 16x16 (2x2) Swirling Galaxy Portal Vortex (from portal-vortex.png Frame 1; also copied to OAM Bank 252 0xEC..0xEF!)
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
    put_seq(0xE6, vortex_tiles)
    # 0xEA..0xEB: Sky-backed scaffold bottom legs (for w12_bot / w13_bot)
    put_seq(0xEA, w12[2:4])
    put_seq(0xEC, w13[2:4])

    # Persist Bank 58: japan_simple.chr
    with open(OUT_CHR, "wb") as f:
        f.write(bank)
    print(f"Wrote {OUT_CHR} ({len(bank)} bytes)")

    # --- Build Bank 59: japan_simple_spider (HUD + Grass-Topped Earth + Cobble + v3A Horizon + Spiderwebs!) ---
    with open(SPIDER_BASE_CHR, "rb") as f:
        spider_bank = bytearray(f.read())
    assert len(spider_bank) == 4096
    apply_midnight_hud_font(spider_bank)
    # Copy core foreground + brittle planks + shared v3A horizon verbatim from Bank 58!
    # Preserves 0x40, 0x5B..0x5F, 0xD3..0xFF spiderwebs & 0x95..0xAD Sakura + Torii!
    spider_copy_slots = (
        [0x0B, 0x0C, 0x0D, 0x0F, 0x12, 0x17, 0x2F]
        + list(range(0x22, 0x2D))
        + list(range(0x3B, 0x40))
        + list(range(0x60, 0x7B))
        + list(range(0x8B, 0x95))
        + list(range(0xAE, 0xD3))
    )
    for slot_i in spider_copy_slots:
        off_i = slot_i * 16
        spider_bank[off_i : off_i + 16] = bank[off_i : off_i + 16]
    with open(OUT_SPIDER_CHR, "wb") as f:
        f.write(spider_bank)
    print(f"Wrote {OUT_SPIDER_CHR} ({len(spider_bank)} bytes)")

    # Patch Bank 58 & Bank 59 in assets/tiles.chr + pack OAM vortex sprites into 1KB Bank 252 (0xEC..0xEF)!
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
    for ck_idx in (252, 253):
        dst_base = ck_idx * 1024 + 0x2C * 16
        for k in range(4):
            chr_all[dst_base + k * 16 : dst_base + (k + 1) * 16] = vortex_tiles[k]
    with open(MAIN_CHR, "wb") as f:
        f.write(chr_all)
    print("Patched OAM Portal Vortex tiles (0xEC..0xEF) into 1KB Banks 252 & 253")

    # --- Register Bank 58 & Bank 59 in assets/custom_tilesets.json ---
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
    water_els = []
    for wid in ("top_water_1", "top_water_3"):
        if wid in b48_els:
            we = dict(b48_els[wid])
            we["defaultPal"] = 0
            water_els.append(we)

    elements = [
        # Kirby Seamless Jade-Mint Turf Ground (Pal 1) & Cobble Breakable Brick Wall (Pal 2)
        make_el("cobble_block", "Kirby Turf Block (2x2)", 2, 2, 1, "solid", [0x60, 0x60, 0x60, 0x60]),
        make_el("grass_earth_block", "Kirby Turf Top (2x2)", 2, 2, 1, "solid", [0x64, 0x64, 0x60, 0x60]),
        make_el("earth_speckled", "Kirby Turf Single", 1, 1, 1, "solid", earth_1),
        make_el("brick_wall", "Breakable Cobble Wall", 2, 2, 2, "breakable", cobble_brk),
        {
            "id": "upward_slope", "name": "Turf Slope Up", "w": 2, "h": 2, "defaultPal": 1,
            "role": "slope_l", "parallax": False, "coreTarget": None,
            "cells": [[1, 0, 0x8D], [0, 1, 0x8D], [1, 1, 0x60]],
        },
        {
            "id": "downward_slope", "name": "Turf Slope Down", "w": 2, "h": 2, "defaultPal": 1,
            "role": "slope_r", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0x8E], [0, 1, 0x60], [1, 1, 0x8E]],
        },
        # Light Half-High Wooden Decks, Scaffolds & Ladders (Pal 2)
        make_el("wood_deck", "Wood Deck (Light Plank)", 2, 1, 2, "oneway", [0x6E, 0x6F]),
        make_el("wood_deck_l", "Wood Deck Left Cap", 1, 1, 2, "oneway", [0x6D]),
        make_el("wood_deck_r", "Wood Deck Right Cap", 1, 1, 2, "oneway", [0x70]),
        make_el("wood_scaffold_l", "Wood Scaffold Left", 2, 2, 2, "oneway", [0x77, 0x78, 0xEA, 0xEB]),
        make_el("wood_scaffold_r", "Wood Scaffold Right", 2, 2, 2, "oneway", [0x79, 0x7A, 0xEC, 0xED]),
        make_el("wood_ladder", "Wood Ladder", 2, 2, 2, "ladder", wood_ladder_sky),
        # Hazards & Water (Pal 0)
        make_el("spikes_up", "Spikes Up (Full 8x8)", 1, 1, 0, "hazard", [0x8B]),
        make_el("spikes_down", "Spikes Down (Full 8x8)", 1, 1, 0, "hazard", [0x8C]),
        *water_els,
        # Portal Vortex (Pal 0)
        make_el("portal_vortex", "Portal Vortex (2x2)", 2, 2, 0, "decor", [0xE6, 0xE7, 0xE8, 0xE9]),
        # Sakura Cherry Tree & Torii Checkpoint Gate (Pal 3)
        cherry_el,
        *torii_els,
        # Seamless Multi-Row Horizon Forest & Villages-on-Forest (Pal 1, shared Bank 58 & 59!)
        make_el("horizon_forest", "Horizon Forest (2x2)", 2, 2, 1, "decor", [0xAE, 0xAE, 0xB8, 0xB9]),
        make_el("horizon_forest_mtn", "Horizon Forest Mtn (2x2)", 2, 2, 1, "decor", [0xB0, 0xB0, 0xB8, 0xB9]),
        make_el("village_pagoda", "Forest Pagoda", 2, 2, 1, "decor", [0xBA, 0xAE, 0xBB, 0xC2]),
        make_el("village_shrine", "Forest Shrine", 2, 2, 1, "decor", [0xAE, 0xAE, 0xC3, 0xC4]),
        make_el("village_huts", "Forest Huts", 2, 2, 1, "decor", [0xAE, 0xAE, 0xBC, 0xC2]),
        make_el("village_torii", "Forest Torii", 2, 2, 1, "decor", [0xAE, 0xAE, 0xC5, 0xC6]),
        # Grand Snow-Capped Mt. Fuji, Alpine Chain, Waterfall & Continuous Kirby Sea (Pal 0, shared Bank 58 & 59!)
        make_el("fuji_peak", "Grand Mt. Fuji (6x3)", 6, 3, 0, "decor", [
            -1, -1, 0xCB, 0xCC, -1, -1,
            -1, 0xCD, 0xCE, 0xCF, 0xD0, -1,
            0xCD, 0x01, 0x01, 0x01, 0x01, 0xD0,
        ]),
        make_el("alpine_chain", "Alpine Mountain Chain (6x2)", 6, 2, 0, "decor", [
            -1, 0xD1, 0xD2, 0xD1, 0xD0, -1,
            0xCD, 0x01, 0x01, 0x01, 0x01, 0xD0,
        ]),
        make_el("mountain_waterfall", "Mountain Waterfall (2x4)", 2, 4, 0, "decor", [
            0x3D, 0x3E, 0x3F, 0x2B, 0x3F, 0x2B, 0x2C, 0x2F,
        ]),
        make_el("sea_horizon", "Sparkling Sea Top (2x2)", 2, 2, 0, "decor", [0xC7, 0xC8, 0xC9, 0xCA]),
        make_el("sea_deep", "Sparkling Sea Deep (2x2)", 2, 2, 0, "decor", [0xB4, 0xB5, 0xB5, 0xB4]),
        # Fluffy Clouds (Pal 0)
        make_el("cloud_wide", "Cloud Wide (3x1)", 3, 1, 0, "decor", [0xBD, 0xBE, 0xBF], parallax=True),
        make_el("cloud_compact", "Cloud Compact (2x1)", 2, 1, 0, "decor", [0xC0, 0xC1], parallax=True),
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
    ROLE_BOUNDS = [109, 123, 141, 142, 143, 149, 105]
    ts_entry = {
        "id": "japan_simple",
        "name": "Japan Village & Forest",
        "chr0": BANK_IDX,
        "defaultSky": DEFAULT_SKY,
        "hasScenery": True,
        "palettes": PALETTES,
        "baseTheme": "japan",
        "assignedCount": len(elements),
        "uniqueTilesUsed": len(used_tids),
        "maxTileSlots": 160,
        "roleBounds": ROLE_BOUNDS,
        "roleUsage": {
            "solid": 9,
            "breakable": 4,
            "oneway": 14,
            "hazard": 2,
            "slope_l": 1,
            "slope_r": 1,
            "ladder": 6,
            "decor": len(used_tids) - 37,
        },
        "elements": elements,
    }
    idx = next((i for i, t in enumerate(ts_list) if t["id"] == "japan_simple"), None)
    if idx is None:
        ts_list.append(ts_entry)
    else:
        ts_list[idx] = ts_entry

    # Also register Bank 59: japan_simple_spider (with 2x2-cleared Tsuchigumo boss chamber spiderwebs!)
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
    spider_elements = [
        dict(e) for e in elements
        if not any(tid in web_tids or tid >= 0xD3 for _, _, tid in e["cells"])
    ] + spider_web_els
    spider_used = {tid for el in spider_elements for _, _, tid in el["cells"]}
    spider_entry = {
        "id": "japan_simple_spider",
        "name": "Japan Village (Spider Boss)",
        "chr0": SPIDER_BANK_IDX,
        "defaultSky": DEFAULT_SKY,
        "hasScenery": True,
        "palettes": PALETTES,
        "baseTheme": "japan",
        "assignedCount": len(spider_elements),
        "uniqueTilesUsed": len(spider_used),
        "maxTileSlots": 160,
        "roleBounds": ROLE_BOUNDS,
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
    print(f"Registered japan_simple (chr0={BANK_IDX}, {len(elements)} elements, {len(used_tids)} unique tiles)")
    print(f"Registered japan_simple_spider (chr0={SPIDER_BANK_IDX}, {len(spider_elements)} elements, {len(spider_used)} unique tiles)")


if __name__ == "__main__":
    main()
