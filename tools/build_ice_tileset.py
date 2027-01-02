#!/usr/bin/env python3
"""Build dedicated Bank 51 Ice Biome tileset (assets/custom_tilesets/japan_ice_biome.chr)
and patch Bank 51 directly into assets/tiles.chr + assets/custom_tilesets.json.

NES 4-Palette Architecture (Zero-IRQ, Zero terrain-on-terrain bleeds, shared 0x30 snow white):
  - Pal 0: [sky, 0x01, 0x21, 0x30] -> 2-Row Midnight-Navy HUD, Winter Clouds, Jagged Snow Alps,
                                      Mt. Fuji, Distant Winter Pine Forest (0xF2..0xF5),
                                      Frozen Lake + Ice Floes, Snow Pagoda/Village,
                                      Frosted Sakura Tree (0x95..0xA2), Portal (0x17)
  - Pal 1: [sky, 0x01, 0x1C, 0x30] -> Thick Organic Dripping Snow-Capped Crystal Top (0x60..0x63),
                                      16x16 Faceted Glacial-Teal Crystal Ice Blocks (0x64..0x67),
                                      Glossy Slippery Ice (0x0E), 45-deg Ice Slopes (0x8D..0x8E)
  - Pal 2: [sky, 0x0F, 0x16, 0x30] -> HIGH-CONTRAST CRIMSON HAZARD SPIKES (Black outline, vivid crimson
                                      body, razor-white tips: 0x8B..0x8C, 0x0B..0x0C)
  - Pal 3: [sky, 0x17, 0x27, 0x30] -> Warm High-Contrast Snow-Capped Interactive Wood & Breakables:
                                      Breakable Frosted Brick Wall (0x69..0x6C),
                                      Snow-Capped Wooden One-Way Bridge + Support Beams (0x6D..0x70, 0xAE..0xB1),
                                      Crumbly Frosted Cracked Wooden Platforms (0x0D normal, 0x12 shaking),
                                      Snow-Dusted Wooden Ladders (0x8F..0x92),
                                      Warm Snow-Capped Torii Checkpoint + Flames (0xA3..0xAD),
                                      Full 8x8 Snow-Capped Famicom Springboard (0x0F)

Usage: python3 tools/build_ice_tileset.py
"""
import copy
import json
import os
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_base_front_element.chr")
SIMPLE_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_simple.chr")
OUT_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_ice_biome.chr")
MAIN_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")

BANK_IDX = 51
DEFAULT_SKY = "0x11"
PALETTES = [
    ["0x11", "0x01", "0x21", "0x30"],  # Pal 0: Midnight HUD, Clouds, Jagged Alps, Pine Forest, Frozen Lake, Snow Village, Frosted Sakura
    ["0x11", "0x21", "0x1C", "0x30"],  # Pal 1: Unified Ice Terrain — 0=sky seam, 1=light blue (slippery ice), 2=glacial teal (crystal blocks), 3=snow white!
    ["0x11", "0x0F", "0x16", "0x30"],  # Pal 2: High-Contrast Crimson 8x16 Danger Spikes & Famicom Springboard
    ["0x11", "0x0F", "0x21", "0x30"],  # Pal 3: Frosty Stage 1-3 Sprites (2x2 Cobble Bricks, 1-Way Decks, Crumble, Ladders, Torii)
]


def encode_2bpp_grid(grid: list[list[int]]) -> bytes:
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


def decode_2bpp_grid(raw16: bytes) -> list[list[int]]:
    out = []
    for y in range(8):
        p0, p1 = raw16[y], raw16[y + 8]
        out.append([((p0 >> (7 - x)) & 1) | (((p1 >> (7 - x)) & 1) << 1) for x in range(8)])
    return out


def parse_tile(rows: list[str]) -> bytes:
    """Convert 8x8 ASCII art ('.'=0, '1'=dark, '2'=mid, '3'=bright) to 16-byte NES 2bpp CHR."""
    assert len(rows) == 8, f"Expected 8 rows, got {len(rows)}"
    mp = {".": 0, "0": 0, "1": 1, "2": 2, "3": 3}
    grid = []
    for y, row in enumerate(rows):
        assert len(row) == 8, f"Row {y} len {len(row)} != 8: {row!r}"
        grid.append([mp[ch] for ch in row])
    return encode_2bpp_grid(grid)


def flip_h(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows]


def flip_v(rows: list[str]) -> list[str]:
    return list(reversed(rows))


def rot_ccw(rows: list[str]) -> list[str]:
    return ["".join(rows[c][7 - r] for c in range(8)) for r in range(8)]


def rot_cw(rows: list[str]) -> list[str]:
    return ["".join(rows[7 - c][r] for c in range(8)) for r in range(8)]


def apply_midnight_hud_font(bank: bytearray) -> None:
    """Convert Bank 51 HUD font (0x20..0x5A) and HUD icons (0x01..0x0A) to crisp
    2-row Midnight-Navy (0x01) bar + pure white (0x30) text + icy blue (0x21) pips (Pal 0)."""
    bank[0x01 * 16 : 0x02 * 16] = parse_tile(["11111111"] * 8)
    # 0x02 (TILE_DIVIDER): Midnight-navy bar with crisp 1px icy-blue bottom rule on row 7 (Sprite-0 split!)
    bank[0x02 * 16 : 0x03 * 16] = parse_tile(["11111111"] * 7 + ["22222222"])
    # 0x04 (TILE_AMMO_FULL): Crisp arrow icon on midnight-navy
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
    # 0x05 (TILE_AMMO_NONE): Hollow icy-blue arrow slot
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
    # 0x09 (TILE_HEART_FULL): Crisp filled LIFE square pip (white + icy shadow on midnight-navy)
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
    for code in range(0x20, 0x5B):
        if code == 0x40:
            continue
        raw = bytes(bank[code * 16 : (code + 1) * 16])
        g = decode_2bpp_grid(raw)
        ng = [[3 if v >= 2 else 1 for v in row] for row in g]
        bank[code * 16 : (code + 1) * 16] = encode_2bpp_grid(ng)


def build_tiles() -> dict[int, bytes]:
    tiles: dict[int, bytes] = {}

    # ------------------------------------------------------------------
    # 0x60..0x63: Thick Organic Dripping Snow-Capped Crystal Ice Top (Pal 1)
    #   Pal 1 = [0=sky/dark seam, 1=light-blue slippery ice, 2=glacial teal, 3=snow white]
    # ------------------------------------------------------------------
    g_top0 = [
        "33333333",
        "33333333",
        "33333333",
        ".3323332",
        ".3222322",
        ".2232222",
        ".2222223",
        ".2222222",
    ]
    g_top1 = [
        "33333333",
        "33333333",
        "33333333",
        "3323333.",
        "2222332.",
        "2232222.",
        "2222222.",
        "2222322.",
    ]
    g_cor_l = [
        ".3333333",
        "33333333",
        "33333333",
        ".3323332",
        ".3222322",
        ".2232222",
        ".2222222",
        ".2222222",
    ]
    g_cor_r = flip_h(g_cor_l)
    tiles[0x60] = parse_tile(g_top0)
    tiles[0x61] = parse_tile(g_top1)
    tiles[0x62] = parse_tile(g_cor_l)
    tiles[0x63] = parse_tile(g_cor_r)

    # ------------------------------------------------------------------
    # 0x64..0x68: 16x16 Faceted Glacial-Teal Crystal Ice Cubes (Pal 1)
    #   0x64=TL, 0x65=TR, 0x66=BL, 0x67=BR form a crisp beveled 16x16
    #   crystal ice block with specular corner glints & diagonal sparkle.
    #   0x68 = single-column crystal pillar accent.
    # ------------------------------------------------------------------
    ice_tl = [
        "........",
        ".3333333",
        ".3222222",
        ".3232222",
        ".2222222",
        ".2222322",
        ".2222222",
        ".2222222",
    ]
    ice_tr = [
        "........",
        "3333332.",
        "2222222.",
        "2222322.",
        "2222222.",
        "2232222.",
        "2222222.",
        "2222222.",
    ]
    ice_bl = [
        ".2222222",
        ".2222222",
        ".2232222",
        ".2222222",
        ".2222232",
        ".2222222",
        ".2222222",
        "........",
    ]
    ice_br = [
        "2222222.",
        "2222322.",
        "2222222.",
        "2222222.",
        "2223222.",
        "2222222.",
        "222222..",
        "........",
    ]
    ice_pillar = [
        ".333332.",
        ".322222.",
        ".223222.",
        ".222222.",
        ".222322.",
        ".222222.",
        ".232222.",
        "........",
    ]
    tiles[0x64] = parse_tile(ice_tl)
    tiles[0x65] = parse_tile(ice_tr)
    tiles[0x66] = parse_tile(ice_bl)
    tiles[0x67] = parse_tile(ice_br)
    tiles[0x68] = parse_tile(ice_pillar)

    # ------------------------------------------------------------------
    # Exact Stage 1-3 Sprite Geometry (from japan_simple.chr) in Frosty Theme (Pal 3):
    #   0x69..0x6C: 2x2 Chunky Cobblestone/Brick Wall (Breakable Bricks)
    #   0x6D..0x70: Clean Floating Double-Plank 1-Way Deck (L, M1, M2, R)
    #   0x8F..0x92: 2x2 Wooden Ladder
    #   0x0D / 0x12: Framed Cracked Crumble Plank (Normal / Shaking)
    #   0x0F: Full 8x8 Famicom Springboard (Pal 2: black/red/white!)
    # ------------------------------------------------------------------
    with open(SIMPLE_CHR, "rb") as sf:
        simple_bank = sf.read()
    assert len(simple_bank) == 4096
    for tid in (0x69, 0x6A, 0x6B, 0x6C, 0x6D, 0x6E, 0x6F, 0x70, 0x8F, 0x90, 0x91, 0x92, 0x0D, 0x12, 0x0F):
        tiles[tid] = simple_bank[tid * 16 : (tid + 1) * 16]

    # Underside slots 0xAE..0xB1 kept completely empty (matching clean floating Stage 1-3 decks)
    blank_tile = parse_tile(["........"] * 8)
    for tid in (0xAE, 0xAF, 0xB0, 0xB1):
        tiles[tid] = blank_tile

    # ------------------------------------------------------------------
    # 0x87..0x8C & 0x0B..0x0C: Canonical Unified Bold Faceted Spikes (Pal 2: 1=black, 2=crimson, 3=white)
    #   - Standalone 8x8 spikes:  0x8B (up), 0x8C (down), 0x0B (left), 0x0C (right)
    #   - Giant 8x16 floor spike: 0x87 (top razor tip) over 0x8A (wide faceted base)
    #   - Giant 8x16 ceil spike:  0x88 (wide ceiling base) over 0x89 (bottom razor tip) — static, never detaches!
    # ------------------------------------------------------------------
    spike_up_1 = [
        "...3....",
        "..131...",
        "..1321..",
        ".13321..",
        ".132221.",
        "1332221.",
        "13222221",
        "11111111",
    ]
    spike16_up_top = [
        "...3....",
        "...31...",
        "..1321..",
        "..1321..",
        "..13221.",
        ".133221.",
        ".132221.",
        ".1322221",
    ]
    spike16_up_bot = [
        ".1322221",
        "13322221",
        "13222121",
        "13222121",
        "13221221",
        "12221221",
        "12222221",
        "11111111",
    ]
    tiles[0x8B] = parse_tile(spike_up_1)
    tiles[0x8C] = parse_tile(flip_v(spike_up_1))
    tiles[0x87] = parse_tile(spike16_up_top)
    tiles[0x8A] = parse_tile(spike16_up_bot)
    tiles[0x88] = parse_tile(flip_v(spike16_up_bot))
    tiles[0x89] = parse_tile(flip_v(spike16_up_top))

    # ------------------------------------------------------------------
    # 0x8D..0x8E: Crisp Snow-Capped 45-Degree Crystal Ice Slopes (Pal 1)
    # ------------------------------------------------------------------
    slope_up = [
        ".......3",
        "......33",
        ".....333",
        "....3322",
        "...33232",
        "..332222",
        ".332222.",
        "332222..",
    ]
    slope_dn = flip_h(slope_up)
    tiles[0x8D] = parse_tile(slope_up)
    tiles[0x8E] = parse_tile(slope_dn)

    # ------------------------------------------------------------------
    # 0x0B..0x0C, 0x0E, 0x17: Ice-Styled Mechanics Tiles
    #   0x0B/0x0C: Left/Right wall spikes (Pal 2)
    #   0x0E: Glossy Slippery Mirror Ice Block (Pal 1: 1=light blue, 3=white!)
    #   0x17: Frozen Ice Vortex Sparkle tile behind OAM Portal Vortex (Pal 0)
    # ------------------------------------------------------------------
    tiles[0x0B] = parse_tile(rot_ccw(spike_up_1))
    tiles[0x0C] = parse_tile(rot_cw(spike_up_1))

    glossy_ice = [
        "........",
        ".133113.",
        ".331133.",
        ".311331.",
        ".113311.",
        ".133113.",
        ".331131.",
        "........",
    ]
    portal_bg = [
        "..3..2..",
        ".232..2.",
        "..2.3...",
        "2..333.2",
        "...323..",
        ".2..3.2.",
        "..2...3.",
        "........",
    ]
    tiles[0x0E] = parse_tile(glossy_ice)
    tiles[0x17] = parse_tile(portal_bg)

    # 0xB2 / 0xB3: Rotated Sideways Kickback Bumper Springs (Pal 2 — matches 0x0F Famicom spring!)
    spr_rows = ["".join(".123"[v] for v in row) for row in decode_2bpp_grid(tiles[0x0F])]
    tiles[0xB2] = parse_tile(rot_ccw(spr_rows))
    tiles[0xB3] = parse_tile(rot_cw(spr_rows))

    # ------------------------------------------------------------------
    # 0x95..0xA2: Frosted Sakura Cherry Tree with Hanging Icicles (4x4, Pal 0)
    #   Pal 0 = [sky, 0x01 midnight trunk, 0x21 ice-blue shadow, 0x30 snow-white canopy]
    # ------------------------------------------------------------------
    tree_grid = [
        "............33333333............",
        ".........33333333333333.........",
        ".......333333332233333333.......",
        ".....3333323333333323333333.....",
        "....333333333322333333333333....",
        "...33323333333333333323333333...",
        "..3333333322333333223333333333..",
        "..3333323333333233333333233333..",
        ".333333333223333333223333333333.",
        ".332333333333233333333333233333.",
        ".333332233333332233333223333333.",
        "..3332222333222222333222233333..",
        "..233322332222332222332233322...",
        "...2222222222211222222222222....",
        "....32222221211112122222223.....",
        ".....3.22..11111111..22..3......",
        "......3.....111111......3.......",
        ".............1111...............",
        ".............1111...............",
        ".............1111...............",
        ".............1111...............",
        "............111111..............",
        "...........11111111.............",
        "..........1111111111............",
    ]
    # 0x95..0xA0 = 3 rows x 4 cols (canopy + branches), 0xA1..0xA2 = bottom trunk cols 1..2
    # Wait: b12_tree_cells is 4 rows tall (rows 0..2 full 4 cols, row 3 cols 1..2 = 32x32 total!)
    tree_32 = [
        "............33333333............",
        ".........33333333333333.........",
        ".......333333332233333333.......",
        ".....3333323333333323333333.....",
        "....333333333322333333333333....",
        "...33323333333333333323333333...",
        "..3333333322333333223333333333..",
        "..3333323333333233333333233333..",
        ".333333333223333333223333333333.",
        ".332333333333233333333333233333.",
        ".333332233333332233333223333333.",
        "..3332222333222222333222233333..",
        "..233322332222332222332233322...",
        "...2222222222211222222222222....",
        "....32222221211112122222223.....",
        ".....3.22..11111111..22..3......",
        ".....3..2...111111...2...3......",
        "......3.....111111......3.......",
        ".............1111...............",
        ".............1111...............",
        ".............1111...............",
        ".............1111...............",
        ".............1111...............",
        ".............1111...............",
        ".............1111...............",
        ".............1111...............",
        "............111111..............",
        "............111111..............",
        "...........11111111.............",
        "...........11111111.............",
        "..........1111111111............",
        ".........111111111111...........",
    ]
    tid_cur = 0x95
    for tr in range(3):
        for tc in range(4):
            sub = [tree_32[tr * 8 + y][tc * 8 : (tc + 1) * 8] for y in range(8)]
            tiles[tid_cur] = parse_tile(sub)
            tid_cur += 1
    for tc in (1, 2):
        sub = [tree_32[24 + y][tc * 8 : (tc + 1) * 8] for y in range(8)]
        tiles[tid_cur] = parse_tile(sub)
        tid_cur += 1

    # ------------------------------------------------------------------
    # 0xE3..0xEA: Crisp Winter Clouds (Pal 0: pure white 3, icy blue 2)
    # ------------------------------------------------------------------
    cld_l = [
        "........",
        ".....333",
        "...33333",
        "..333333",
        ".3333333",
        "..223322",
        "...22222",
        "........",
    ]
    cld_m = [
        "........",
        "33333333",
        "33333333",
        "33333333",
        "33333333",
        "22332233",
        "22222222",
        "........",
    ]
    cld_r = flip_h(cld_l)
    tiles[0xE3] = parse_tile(cld_l)
    tiles[0xE4] = parse_tile(cld_m)
    tiles[0xE5] = parse_tile(cld_r)

    # ------------------------------------------------------------------
    # 0xEB..0xF1 + 0xF2..0xFF: Ice Biome Layered Horizon Panorama Tiles!
    #   - 0xF2..0xF5: Snow-Dusted Pine-Teal Evergreen Winter Forest (Pal 2)
    #   - 0xF6..0xF9: Frozen Lake with Gleaming White Ice Floes (Pal 0)
    #   - 0xFA..0xFD: Jagged Snow-Capped Winter Alps (Pal 0)
    #   - 0xFE..0xFF + 0xEC/0xEE: Snow-Covered Japanese Winter Pagoda & Village (Pal 0)
    # ------------------------------------------------------------------
    # Snow-dusted pine-teal winter forest (Pal 2: 1=0x0B deep pine, 2=0x1C teal, 3=0x30 snow)
    pine_top_a = [
        "...33...",
        "..3333..",
        ".322223.",
        "32232223",
        "22122212",
        "21123112",
        "11211211",
        "12111121",
    ]
    pine_top_b = [
        "........",
        "...33...",
        "..3333..",
        ".323223.",
        "32222223",
        "21223212",
        "11121111",
        "12112112",
    ]
    pine_fill_a = [
        "12111211",
        "11131112",
        "21111211",
        "11211111",
        "11112131",
        "12111111",
        "11121121",
        "11111111",
    ]
    pine_fill_b = [
        "11211111",
        "11112112",
        "13111111",
        "11121121",
        "21111111",
        "11113112",
        "11211111",
        "11111211",
    ]
    tiles[0xF2] = parse_tile(pine_top_a)
    tiles[0xF3] = parse_tile(pine_top_b)
    tiles[0xF4] = parse_tile(pine_fill_a)
    tiles[0xF5] = parse_tile(pine_fill_b)

    # Frozen Lake with Gleaming Ice Floes (Pal 0: 0=sky, 1=0x01 navy, 2=0x21 ice azure, 3=0x30 snow white)
    lake_top_a = [
        "33333333",
        "33333333",
        "22333222",
        "22222233",
        "33222222",
        "22223332",
        "22222222",
        "23322222",
    ]
    lake_top_b = [
        "33333333",
        "33333333",
        "22223322",
        "33222222",
        "22233322",
        "22222233",
        "23322222",
        "22222332",
    ]
    lake_body_a = [
        "22222222",
        "23332222",
        "22222233",
        "22222222",
        "33222332",
        "22222222",
        "22333222",
        "22222222",
    ]
    lake_body_b = [
        "22223322",
        "22222222",
        "22332222",
        "22222333",
        "22222222",
        "33222222",
        "22223322",
        "22222222",
    ]
    tiles[0xF6] = parse_tile(lake_top_a)
    tiles[0xF7] = parse_tile(lake_top_b)
    tiles[0xF8] = parse_tile(lake_body_a)
    tiles[0xF9] = parse_tile(lake_body_b)

    # ------------------------------------------------------------------
    # 0xB4..0xBD: Dedicated Solid / Slippery 2x2 Ice Blocks (Bank 51)
    #   Unified Pal 1 = [0=sky/dark seam, 1=light blue (0x21), 2=glacial teal (0x1C), 3=snow white (0x30)]!
    #   - 0xB4..0xB7: Slippery Ice (2x2, Pal 1) -> SOLID + SLIPPERY!
    #                 Bright light-blue mirror-ice cube with bold diagonal white sheen.
    #   - 0xB8..0xBB: Frozen Lake (2x2, Pal 0) -> SOLID + SLIPPERY!
    #                 Gleaming white-topped frozen lake surface with ice floes.
    #   - 0xBC..0xBD: Ice-Top Cap (TL/TR, Pal 1) -> light-blue slippery ice top half
    #                 over glacial-teal crystal bottom (0x66/0x67) — zero attribute clashes!
    # ------------------------------------------------------------------
    slip_tl = [
        "........",
        ".3333333",
        ".3111331",
        ".3113311",
        ".3133111",
        ".1331111",
        ".1311111",
        ".1111113",
    ]
    slip_tr = [
        "........",
        "3333331.",
        "1113311.",
        "1133111.",
        "1331113.",
        "3311133.",
        "3111331.",
        "1113311.",
    ]
    slip_bl = [
        ".1111133",
        ".1111331",
        ".1113311",
        ".1133111",
        ".1331111",
        ".1311111",
        ".1111111",
        "........",
    ]
    slip_br = [
        "1133111.",
        "1331111.",
        "3311111.",
        "3111111.",
        "1111311.",
        "1113111.",
        "111111..",
        "........",
    ]
    tiles[0xB4] = parse_tile(slip_tl)
    tiles[0xB5] = parse_tile(slip_tr)
    tiles[0xB6] = parse_tile(slip_bl)
    tiles[0xB7] = parse_tile(slip_br)

    tiles[0xB8] = parse_tile(lake_top_a)
    tiles[0xB9] = parse_tile(lake_top_b)
    tiles[0xBA] = parse_tile(lake_body_a)
    tiles[0xBB] = parse_tile(lake_body_b)

    ice_cap_tl = [
        "........",
        ".3333333",
        ".3111331",
        ".3113311",
        ".3133111",
        ".1331111",
        ".1311111",
        "........",
    ]
    ice_cap_tr = [
        "........",
        "3333331.",
        "1113311.",
        "1133111.",
        "1331113.",
        "3311133.",
        "3111331.",
        "........",
    ]
    tiles[0xBC] = parse_tile(ice_cap_tl)
    tiles[0xBD] = parse_tile(ice_cap_tr)

    # 0xBE..0xBF: Glossy Slippery 45-Degree Ice-Top Slopes (Pal 1, matching 0xBC/0xBD ice_top_block!)
    #   Pal 1: 0=sky, 1=light ice blue (0x21), 2=glacial teal crystal (0x1C), 3=white specular glint (0x30)
    ice_slope_up = [
        ".......3",
        "......31",
        ".....311",
        "....3131",
        "...31112",
        "..313122",
        ".3111222",
        "31112222",
    ]
    ice_slope_dn = flip_h(ice_slope_up)
    tiles[0xBE] = parse_tile(ice_slope_up)
    tiles[0xBF] = parse_tile(ice_slope_dn)

    # Jagged Snow-Capped Winter Alps (Pal 0: 0=sky, 1=0x01 midnight indigo, 2=0x21 ice ridge, 3=0x30 snow cap)
    alp_pk_a = [
        "........",
        "...3....",
        "..333...",
        ".33323..",
        "3321233.",
        "21111221",
        "11111111",
        "11111111",
    ]
    alp_pk_b = [
        "........",
        "........",
        "..3...3.",
        ".333.333",
        "33233321",
        "21122111",
        "11111111",
        "11111111",
    ]
    alp_sl_l = [
        "........",
        "........",
        ".......3",
        "......33",
        "....3332",
        "...33211",
        "..221111",
        ".1111111",
    ]
    alp_sl_r = [
        "........",
        "........",
        "3.......",
        "32......",
        "211.....",
        "1111....",
        "11111...",
        "111111..",
    ]
    tiles[0xFA] = parse_tile(alp_pk_a)
    tiles[0xFB] = parse_tile(alp_pk_b)
    tiles[0xFC] = parse_tile(alp_sl_l)
    tiles[0xFD] = parse_tile(alp_sl_r)

    # Snow-Covered Japanese Winter Pagoda & Village (Pal 0)
    pag_top = [
        "...33...",
        "..3333..",
        ".313313.",
        "33333333",
        ".131131.",
        "33333333",
        "11322311",
        "33333333",
    ]
    pag_base = [
        "13311331",
        "33333333",
        "11311311",
        "11333311",
        "11311311",
        "33333333",
        "33333333",
        "33333333",
    ]
    vil_hut = [
        "........",
        "........",
        "..3333..",
        ".333333.",
        "33133133",
        "11311311",
        "11333311",
        "33333333",
    ]
    vil_hall = [
        "........",
        "........",
        "........",
        "33333333",
        "11222211",
        "13131311",
        "11111111",
        "33333333",
    ]
    vil_pine = [
        "........",
        "...33...",
        "..3333..",
        ".323323.",
        ".212212.",
        "32122123",
        "..1111..",
        "33333333",
    ]
    tiles[0xFE] = parse_tile(pag_top)
    tiles[0xFF] = parse_tile(pag_base)
    tiles[0xEC] = parse_tile(vil_hut)
    tiles[0xEE] = parse_tile(vil_hall)
    tiles[0xED] = parse_tile(vil_pine)

    # Crisp Distant Mountain Peaks (0xEF..0xF1, Pal 0) for Pass 3 tall stages too!
    tiles[0xEF] = parse_tile(alp_pk_b)
    tiles[0xF0] = parse_tile(alp_sl_l)
    tiles[0xF1] = parse_tile(alp_sl_r)

    return tiles


def main() -> None:
    with open(BASE_CHR, "rb") as f:
        bank = bytearray(f.read())
    assert len(bank) == 4096

    # Apply crisp 2-row Midnight-Navy HUD font & icons
    apply_midnight_hud_font(bank)

    # Replace Bank 51 ice tiles
    new_tiles = build_tiles()
    for tid, raw16 in new_tiles.items():
        bank[tid * 16 : (tid + 1) * 16] = raw16

    with open(OUT_CHR, "wb") as f:
        f.write(bank)
    print(f"Wrote {OUT_CHR} ({len(bank)} bytes, {len(new_tiles)} ice tiles replaced)")

    # Patch Bank 51 directly into assets/tiles.chr!
    with open(MAIN_CHR, "rb") as f:
        chr_all = bytearray(f.read())
    dst_off = BANK_IDX * 4096
    chr_all[dst_off : dst_off + 4096] = bank
    with open(MAIN_CHR, "wb") as f:
        f.write(chr_all)
    print(f"Patched Bank {BANK_IDX} directly into {MAIN_CHR}")

    # Register japan_ice_biome (chr0 = 51) in assets/custom_tilesets.json
    with open(CT_JSON, "r", encoding="utf-8") as f:
        doc = json.load(f)
    ts_list = doc.get("tilesets", [])
    base_ts = next(t for t in ts_list if t["id"] == "japan_base_front_element")
    ice_ts = copy.deepcopy(base_ts)
    ice_ts["id"] = "japan_ice_biome"
    ice_ts["name"] = "Japan Ice Biome"
    ice_ts["chr0"] = BANK_IDX
    ice_ts["sky"] = DEFAULT_SKY
    ice_ts["defaultSky"] = DEFAULT_SKY
    ice_ts["palettes"] = PALETTES

    # Update default palettes on elements to match our new 4-palette Ice Biome architecture!
    pal_overrides = {
        "ground": 1,
        "floor_corner": 1,
        "floor_corner_right": 1,
        "ground_2": 1,
        "ground_2x1": 1,
        "upward_slope": 1,
        "downward_slope": 1,
        "spikes_2_halves": 2,
        "brick_wall": 3,
        "ladder": 3,
        "cloud_1_way_05": 3,
        "big_torii": 3,
        "big_torii_flame_1": 3,
        "big_torii_flame_2": 3,
        "big_torii_flame_3": 3,
        "big_torii_flame_4": 3,
        "big_cherry_tree": 0,
        "huge_fuji": 0,
        "clouds_02": 0,
        "clouds_06": 0,
        "torii_gate": 3,
        "small_house": 0,
        "small_cherry_tree": 0,
        "pagoda": 0,
        "small_mountain": 0,
        "mountain_filling": 0,
        "big_mountain_left": 0,
        "big_mountain_right": 0,
    }
    for el in ice_ts.get("elements", []):
        if el["id"] in pal_overrides:
            el["defaultPal"] = pal_overrides[el["id"]]
        if el["id"] == "ground_2":
            # Fix BR tile from 0x66 -> 0x67 so 2x2 crystal cube has a clean right-edge border
            el["cells"] = [[0, 0, 0x64], [1, 0, 0x65], [0, 1, 0x66], [1, 1, 0x67]]

    # Prepend crisp 2x2 Ice solid & slippery blocks right at the top of Elements & Stamps!
    front_els = [
        {
            "id": "ice_snow_block", "name": "Snow-Top Block (2x2)", "w": 2, "h": 2, "defaultPal": 1,
            "role": "solid", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0x60], [1, 0, 0x61], [0, 1, 0x66], [1, 1, 0x67]],
        },
        {
            "id": "ice_top_block", "name": "Ice-Top Block (2x2 · Slippery)", "w": 2, "h": 2, "defaultPal": 1,
            "role": "solid", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xBC], [1, 0, 0xBD], [0, 1, 0x66], [1, 1, 0x67]],
        },
        {
            "id": "ice_upward_slope", "name": "Ice-Top Slope Up (2x2 · Slippery)", "w": 2, "h": 2, "defaultPal": 1,
            "role": "slope_l", "parallax": False, "coreTarget": None,
            "cells": [[1, 0, 0xBE], [0, 1, 0xBE], [1, 1, 0x93]],
        },
        {
            "id": "ice_downward_slope", "name": "Ice-Top Slope Down (2x2 · Slippery)", "w": 2, "h": 2, "defaultPal": 1,
            "role": "slope_r", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xBF], [0, 1, 0x94], [1, 1, 0xBF]],
        },
        {
            "id": "ice_slippery_block", "name": "Slippery Ice (2x2)", "w": 2, "h": 2, "defaultPal": 1,
            "role": "solid", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xB4], [1, 0, 0xB5], [0, 1, 0xB6], [1, 1, 0xB7]],
        },
        {
            "id": "ice_frozen_lake", "name": "Frozen Lake (2x2 · Slippery)", "w": 2, "h": 2, "defaultPal": 0,
            "role": "solid", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xB8], [1, 0, 0xB9], [0, 1, 0xBA], [1, 1, 0xBB]],
        },
    ]
    front_ids = {e["id"] for e in front_els} | {"cloud_1_way_07"}
    ice_ts["elements"] = front_els + [e for e in ice_ts["elements"] if e["id"] not in front_ids]

    # Add our Ice Horizon Panorama decor elements for the Level Editor too!
    extra_els = [
        {
            "id": "ice_pine_forest", "name": "Snowy Pine Forest (2x2)", "w": 2, "h": 2, "defaultPal": 0,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xF2], [1, 0, 0xF3], [0, 1, 0xF4], [1, 1, 0xF5]],
        },
        {
            "id": "ice_alps_peaks", "name": "Snowy Alps Peaks (4x1)", "w": 4, "h": 1, "defaultPal": 0,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xFC], [1, 0, 0xFA], [2, 0, 0xFB], [3, 0, 0xFD]],
        },
        {
            "id": "ice_snow_pagoda", "name": "Snow Pagoda (1x2)", "w": 1, "h": 2, "defaultPal": 0,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xFE], [0, 1, 0xFF]],
        },
        {
            "id": "ice_bumper_l", "name": "Bumper Spring Left", "w": 1, "h": 1, "defaultPal": 3,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xB2]],
        },
        {
            "id": "ice_bumper_r", "name": "Bumper Spring Right", "w": 1, "h": 1, "defaultPal": 3,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xB3]],
        },
    ]
    existing_ids = {e["id"] for e in ice_ts["elements"]}
    for ex in extra_els:
        if ex["id"] not in existing_ids:
            ice_ts["elements"].append(ex)

    idx = next((i for i, t in enumerate(ts_list) if t["id"] == "japan_ice_biome"), None)
    if idx is None:
        ts_list.append(ice_ts)
    else:
        ts_list[idx] = ice_ts
    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    print(f"Registered japan_ice_biome (chr0={BANK_IDX}) in {CT_JSON}")

    # Render crisp 4x labeled preview PNG for inspection
    pal = [
        (36, 98, 212),
        (16, 26, 108),
        (24, 136, 136),
        (248, 252, 255),
    ]
    raw = Image.new("RGB", (128, 128))
    rpix = raw.load()
    for t in range(256):
        tx, ty = (t % 16) * 8, (t // 16) * 8
        td = bank[t * 16 : (t + 1) * 16]
        for y in range(8):
            p0, p1 = td[y], td[y + 8]
            for x in range(8):
                bit = 7 - x
                v = ((p0 >> bit) & 1) | (((p1 >> bit) & 1) << 1)
                rpix[tx + x, ty + y] = pal[v]
    raw.save("/tmp/tileset_bank51_raw.png")

    S = 4
    cell = 8 * S + 1
    margin = 28
    W = margin + 16 * cell + 2
    H = margin + 16 * cell + 2
    img = Image.new("RGB", (W, H), (14, 18, 34))
    draw = ImageDraw.Draw(img)
    for i in range(16):
        draw.text((margin + i * cell + 12, 8), f"{i:X}", fill=(180, 220, 255))
        draw.text((8, margin + i * cell + 10), f"{i:X}0", fill=(180, 220, 255))
    for t in range(256):
        col, row = t % 16, t // 16
        tile_im = raw.crop((col * 8, row * 8, col * 8 + 8, row * 8 + 8)).resize((8 * S, 8 * S), Image.NEAREST)
        x0 = margin + col * cell
        y0 = margin + row * cell
        img.paste(tile_im, (x0, y0))
        draw.rectangle([x0 - 1, y0 - 1, x0 + 8 * S, y0 + 8 * S], outline=(40, 56, 96))
    img.save("/tmp/tileset_bank51_ice.png")
    print("Saved /tmp/tileset_bank51_ice.png and /tmp/tileset_bank51_raw.png")


if __name__ == "__main__":
    main()
