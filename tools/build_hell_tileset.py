#!/usr/bin/env python3
"""Build dedicated Bank 52 Hell Biome tileset (assets/custom_tilesets/japan_hell_biome.chr)
+ 3 MMC3 R1 (2KB upper BG) heat-haze wobble animation banks (Banks 60..61 -> 1KB slots 240, 242, 244)
and patch them directly into assets/tiles.chr + assets/custom_tilesets.json.

NES 4-Palette Hell Architecture (Zero-IRQ, 0x06 deep blood-crimson sky):
  - Pal 0: [0x06, 0x0F, 0x10, 0x30] -> 2-Row Jet-Black HUD, Charred Iron One-Way Bridges + Struts
                                      (0x6D..0x70, 0xAE..0xB1), Iron Ladders (0x8F..0x92),
                                      Self-Contained Full 8x8 Breakable Iron Crates & Ash Bricks (0x69..0x6C)
  - Pal 1: [0x06, 0x0F, 0x16, 0x27] -> Dripping Lava Obsidian Ground Top (0x60..0x63),
                                      16x16 Cracked Magma-Veined Obsidian Blocks (0x64..0x67),
                                      Obsidian Flame Spikes & Stalactites (0x8B..0x8C, 0x0B..0x0C),
                                      Magma Slopes (0x8D..0x8E), Erupting Volcanoes (0xFA..0xFD),
                                      Burning Japanese Village & Pagoda (0xEC..0xEE, 0xFE..0xFF),
                                      Blazing Fire Cherry Tree (0x95..0xA2), Portal (0x17)
  - Pal 2: [0x06, 0x0F, 0x07, 0x17] -> Billowing 2-Row Dark Ash/Ember Clouds (0xE3..0xE8),
                                      Scorched Black Volcanic Thorn Forest (0xF2..0xF5),
                                      Volcano Smoke Plume (0xEB)
  - Pal 3: [0x06, 0x16, 0x27, 0x38] -> ACTUAL LETHAL Boiling Molten Lava Pit Hazard (0x83..0x86),
                                      Crumbly Molten Brimstone Platforms (0x0D normal, 0x12 shaking),
                                      Blazing Hell Springboard (0x0F), Fiery Torii Checkpoints (0xA3..0xAD)

MMC3 R1 Heat-Haze Wobble (6 CPU cycles/swap, ZERO IRQs, ZERO foreground wobble):
  - R0 = 208 (Bank 52 lower 2KB: 0x00..0x7F) stays LOCKED so HUD, obsidian ground, iron bridges,
    breakable bricks, crumbles, and springs stay 100% rock-solid!
  - R1 cycles across 1KB bank indices [210, 240, 242, 244] every 8 frames:
    * 0x83..0x86 (Boiling Lava Hazard): smooth bubbling horizontal magma churn!
    * 0x95..0xA2, 0xC9..0xFF (Fire Tree, Volcanoes, Burning Villages, Forest, Ash Clouds): gentle ±1px rising heat haze!
    * 0x8B..0x92, 0xA3..0xB1 (Spikes, Slopes, Ladders, Torii, Bridge Struts): kept IDENTICAL (rock-solid)!

Usage: python3 tools/build_hell_tileset.py
"""
import copy
import json
import os
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_base_front_element.chr")
OUT_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_hell_biome.chr")
MAIN_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")

BANK_IDX = 52
WOBBLE_R1_BANKS = (240, 242, 244)  # 1KB indices inside empty 4KB Banks 60 (240..243) and 61 (244..245)!
DEFAULT_SKY = "0x06"
PALETTES = [
    ["0x06", "0x0F", "0x10", "0x30"],  # Pal 0: Jet-Black HUD, Charred Iron Bridge/Ladder, Full 8x8 Breakable Crates/Bricks
    ["0x06", "0x0F", "0x16", "0x27"],  # Pal 1: Dripping Lava Top, 16x16 Cracked Magma Obsidian, Spikes, Slopes, Volcanoes, Village, Fire Tree
    ["0x06", "0x0F", "0x07", "0x17"],  # Pal 2: 2-Row Dark Ash/Ember Clouds, Scorched Volcanic Thorn Forest, Smoke Plumes
    ["0x06", "0x16", "0x27", "0x38"],  # Pal 3: Boiling Molten Lava Hazard (pits!), Crumbly Brimstone, Hell Spring, Fiery Torii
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
    assert len(rows) == 8, f"Expected 8 rows, got {len(rows)}"
    mp = {".": 0, "0": 0, "1": 1, "2": 2, "3": 3}
    grid = []
    for y, row in enumerate(rows):
        assert len(row) == 8, f"Row {y} len {len(row)} != 8: {row!r}"
        grid.append([mp[ch] for ch in row])
    return encode_2bpp_grid(grid)


def flip_h(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows]


def rot_ccw(rows: list[str]) -> list[str]:
    return ["".join(rows[c][7 - r] for c in range(8)) for r in range(8)]


def rot_cw(rows: list[str]) -> list[str]:
    return ["".join(rows[7 - c][r] for c in range(8)) for r in range(8)]


def apply_jetblack_hud_font(bank: bytearray) -> None:
    """Convert Bank 52 HUD font (0x20..0x5A) and HUD icons (0x01..0x0A) to crisp
    2-row Jet-Black (0x0F) bar + pure white (0x30) text + slate-grey (0x10) bevels (Pal 0)."""
    bank[0x01 * 16 : 0x02 * 16] = parse_tile(["11111111"] * 8)
    # 0x02 (TILE_DIVIDER): uniform jet-black bar (color 1 = 0x0F across Pal 0/1/2, non-zero for Sprite-0 hit!)
    bank[0x02 * 16 : 0x03 * 16] = parse_tile(["11111111"] * 8)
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
    # 0x60..0x63: Dripping Molten-Lava Obsidian Ground Top & Corners (Pal 1)
    # ------------------------------------------------------------------
    g_top0 = [
        "33333333",
        "23332332",
        "12321221",
        "11211121",
        "11111111",
        "12111111",
        "11111211",
        "11111111",
    ]
    g_top1 = [
        "33333333",
        "32333233",
        "21232121",
        "11121111",
        "11111111",
        "11112111",
        "11111111",
        "11211111",
    ]
    g_cor_l = [
        ".3333333",
        "23332332",
        "12321221",
        "11211121",
        "11111111",
        ".1211111",
        ".1111211",
        ".1111111",
    ]
    g_cor_r = flip_h(g_cor_l)
    tiles[0x60] = parse_tile(g_top0)
    tiles[0x61] = parse_tile(g_top1)
    tiles[0x62] = parse_tile(g_cor_l)
    tiles[0x63] = parse_tile(g_cor_r)

    # ------------------------------------------------------------------
    # 0x64..0x68: 16x16 Cracked Magma-Veined Obsidian Blocks (Pal 1)
    #   1px crimson mortar seam (top/left = 0) + organic glowing magma veins!
    # ------------------------------------------------------------------
    obs_tl = [
        "00000000",
        "01111111",
        "01121111",
        "01112111",
        "01112321",
        "01121121",
        "01111112",
        "01111111",
    ]
    obs_tr = [
        "00000000",
        "11111111",
        "11112111",
        "11121111",
        "12211111",
        "23111111",
        "12111211",
        "11112111",
    ]
    obs_bl = [
        "01111111",
        "01111211",
        "01121121",
        "01211112",
        "01111211",
        "01112111",
        "01111111",
        "01111111",
    ]
    obs_br = [
        "11111111",
        "12111111",
        "11211111",
        "11232111",
        "11121211",
        "11111211",
        "11111121",
        "11111111",
    ]
    obs_pillar = [
        "01111110",
        "01121110",
        "01123210",
        "01112110",
        "01211110",
        "01121210",
        "01112110",
        "00000000",
    ]
    tiles[0x64] = parse_tile(obs_tl)
    tiles[0x65] = parse_tile(obs_tr)
    tiles[0x66] = parse_tile(obs_bl)
    tiles[0x67] = parse_tile(obs_br)
    tiles[0x68] = parse_tile(obs_pillar)

    # ------------------------------------------------------------------
    # 0x69..0x6C: Self-Contained Full 8x8 Breakable Charred Iron Crates & Volcanic Bricks (Pal 0)
    # ------------------------------------------------------------------
    brk_a = [
        "12222221",
        "12321221",
        "12212221",
        "11111111",
        "12212221",
        "12212321",
        "12212121",
        "11111111",
    ]
    brk_b = [
        "12222221",
        "12322221",
        "12122121",
        "12211221",
        "12211221",
        "12122121",
        "12222221",
        "11111111",
    ]
    brk_c = [
        "12212221",
        "12212321",
        "12212121",
        "11111111",
        "12222221",
        "12321221",
        "12122221",
        "11111111",
    ]
    brk_d = [
        "12222221",
        "12122321",
        "12212221",
        "11111111",
        "12221221",
        "12321221",
        "12211221",
        "11111111",
    ]
    tiles[0x69] = parse_tile(brk_a)
    tiles[0x6A] = parse_tile(brk_b)
    tiles[0x6B] = parse_tile(brk_c)
    tiles[0x6C] = parse_tile(brk_d)

    # ------------------------------------------------------------------
    # 0x6D..0x70 + 0xAE..0xB1: Charred Volcanic Iron One-Way Bridge + Steel Struts (Pal 0)
    # ------------------------------------------------------------------
    plat_l = [
        "12322222",
        "12222122",
        "11111111",
        ".121.121",
        ".121.121",
        ".121.121",
        ".121.121",
        ".121.121",
    ]
    plat_m0 = [
        "22223222",
        "22122222",
        "11111111",
        "121..121",
        "121..121",
        "121..121",
        "121..121",
        "121..121",
    ]
    plat_m1 = [
        "22322222",
        "22222122",
        "11111111",
        "..121..1",
        "..121..1",
        "..121..1",
        "..121..1",
        "..121..1",
    ]
    plat_r = flip_h(plat_l)
    tiles[0x6D] = parse_tile(plat_l)
    tiles[0x6E] = parse_tile(plat_m0)
    tiles[0x6F] = parse_tile(plat_m1)
    tiles[0x70] = parse_tile(plat_r)

    strut_l = [
        ".121.121",
        ".121.121",
        ".121..1.",
        ".121....",
        ".121....",
        ".11.....",
        "........",
        "........",
    ]
    strut_m = [
        "121..121",
        ".1....1.",
        "........",
        "........",
        "........",
        "........",
        "........",
        "........",
    ]
    strut_m1 = [
        "..121..1",
        "...1....",
        "........",
        "........",
        "........",
        "........",
        "........",
        "........",
    ]
    strut_r = flip_h(strut_l)
    tiles[0xAE] = parse_tile(strut_l)
    tiles[0xAF] = parse_tile(strut_m)
    tiles[0xB0] = parse_tile(strut_m1)
    tiles[0xB1] = parse_tile(strut_r)

    # ------------------------------------------------------------------
    # 0x83..0x86: ACTUAL LETHAL Boiling Molten Lava Pit Hazard (Pal 3, R1-animated!)
    #   role = hazard (inside 0x7B..0x8C COL_SPIKE range!)
    #   0x83/0x84 = bubbling incandescent surface crest, 0x85/0x86 = churning magma body!
    # ------------------------------------------------------------------
    lava_top_a = [
        "........",
        "..33....",
        ".3323..3",
        "32222332",
        "22332221",
        "12222222",
        "22211223",
        "11222222",
    ]
    lava_top_b = [
        "........",
        "....33..",
        "3..3233.",
        "23322223",
        "21222332",
        "22212222",
        "32222122",
        "22221122",
    ]
    lava_body_a = [
        "22211222",
        "23322212",
        "12222112",
        "22112223",
        "22222332",
        "11222221",
        "22232211",
        "21222222",
    ]
    lava_body_b = [
        "12222212",
        "22122332",
        "22221222",
        "32222112",
        "21122222",
        "22233211",
        "12222222",
        "22112221",
    ]
    tiles[0x83] = parse_tile(lava_top_a)
    tiles[0x84] = parse_tile(lava_top_b)
    tiles[0x85] = parse_tile(lava_body_a)
    tiles[0x86] = parse_tile(lava_body_b)

    # ------------------------------------------------------------------
    # 0x87..0x8C & 0x0B..0x0C: Canonical Unified Bold Faceted Spikes (Pal 1: 1=black, 2=crimson, 3=gold)
    #   Identical unmistakable silhouette across EVERY biome (+ 8x16 tall spike support 0x87/0x8A & 0x88/0x89)!
    # ------------------------------------------------------------------
    spike_up = [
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
    tiles[0x8B] = parse_tile(spike_up)
    tiles[0x8C] = parse_tile(list(reversed(spike_up)))
    tiles[0x87] = parse_tile(spike16_up_top)
    tiles[0x8A] = parse_tile(spike16_up_bot)
    tiles[0x88] = parse_tile(list(reversed(spike16_up_bot)))
    tiles[0x89] = parse_tile(list(reversed(spike16_up_top)))
    tiles[0x0B] = parse_tile(rot_ccw(spike_up))
    tiles[0x0C] = parse_tile(rot_cw(spike_up))

    # ------------------------------------------------------------------
    # 0x8D..0x8E: Magma-Rimmed 45-Degree Volcanic Slopes (Pal 1)
    # ------------------------------------------------------------------
    slope_up = [
        ".......3",
        "......32",
        ".....321",
        "....3211",
        "...32121",
        "..321111",
        ".3211121",
        "32111111",
    ]
    tiles[0x8D] = parse_tile(slope_up)
    tiles[0x8E] = parse_tile(flip_h(slope_up))

    # ------------------------------------------------------------------
    # 0x8F..0x92: Charred Volcanic Iron Ladders (Pal 0)
    # ------------------------------------------------------------------
    lad_l = [
        ".121....",
        ".1222222",
        ".1211111",
        ".121....",
        ".121....",
        ".1222222",
        ".1211111",
        ".121....",
    ]
    lad_r = flip_h(lad_l)
    tiles[0x8F] = parse_tile(lad_l)
    tiles[0x90] = parse_tile(lad_r)
    tiles[0x91] = parse_tile(lad_l)
    tiles[0x92] = parse_tile(lad_r)

    # ------------------------------------------------------------------
    # 0x0D, 0x12, 0x0E, 0x0F, 0x17: Hell Celeste Mechanics Tiles
    # ------------------------------------------------------------------
    crumble_hell = [
        "33333333",
        "23212321",
        "12122121",
        "12221221",
        "11121111",
        ".2.1.3.1",
        "........",
        "........",
    ]
    crumble_hell_shk = [
        ".333333.",
        "23.12.21",
        "12.2.121",
        "1.22.21.",
        ".11.111.",
        ".2...3..",
        "........",
        "........",
    ]
    obsidian_ice = [
        "33333333",
        "23211232",
        "12321123",
        "11232112",
        "11123211",
        "12112321",
        "11111231",
        "11111111",
    ]
    hell_spring = [
        "33333333",
        "12233221",
        "11111111",
        "..1231..",
        ".121.21.",
        "..1321..",
        ".121.21.",
        "11222211",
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
    tiles[0x0D] = parse_tile(crumble_hell)
    tiles[0x12] = parse_tile(crumble_hell_shk)
    tiles[0x0E] = parse_tile(obsidian_ice)
    tiles[0x0F] = parse_tile(hell_spring)
    tiles[0x17] = parse_tile(portal_bg)

    # ------------------------------------------------------------------
    # 0x95..0xA2: Blazing Fire Cherry Tree (4x4, Pal 1, R1 heat-wobbled!)
    # ------------------------------------------------------------------
    tree_32 = [
        "..............3.................",
        "...........2..3..2..............",
        ".........2.32.2.23..............",
        "........23233232322.............",
        "......2.33223332232.2...........",
        ".....2322333233332232...........",
        "....233323333223332332..........",
        "...22332233211223322322.........",
        "..233233232111123233232.........",
        "..2322332211221122332232........",
        "...23322211233211222332.........",
        "....22321123332112322...........",
        ".....221112232111122............",
        "......2.111221111.2.............",
        ".........1111111................",
        "..........111111................",
        "...........1111.................",
        "...........1111.................",
        "...........1111.................",
        "...........1111.................",
        "...........1111.................",
        "...........1111.................",
        "...........1111.................",
        "...........1111.................",
        "..........111111................",
        "..........111111................",
        ".........11111111...............",
        "........1111111111..............",
        ".......111111111111.............",
        "......11111111111111............",
        ".....1111111111111111...........",
        "....111111111111111111..........",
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
    # 0xE3..0xE9: Billowing 2-Row Volcanic Ash Clouds (Pal 2) + Sky Embers (Pal 1)
    # ------------------------------------------------------------------
    cld_tl = [
        "......22",
        "....2222",
        "..222122",
        ".2211112",
        "22111111",
        "21111111",
        ".2211111",
        "..322222",
    ]
    cld_tm = [
        "22222222",
        "22222222",
        "21122112",
        "11111111",
        "11111111",
        "11111111",
        "11222211",
        "22333322",
    ]
    cld_tr = flip_h(cld_tl)
    cld_bl = [
        "...33222",
        ".....332",
        "........",
        "........",
        "........",
        "........",
        "........",
        "........",
    ]
    cld_bm = [
        "22222222",
        "33222233",
        "..3333..",
        "........",
        "........",
        "........",
        "........",
        "........",
    ]
    cld_br = flip_h(cld_bl)
    ember_sky = [
        "........",
        "........",
        "....3...",
        "........",
        "........",
        "........",
        ".2......",
        "........",
    ]
    tiles[0xE3] = parse_tile(cld_tl)
    tiles[0xE4] = parse_tile(cld_tm)
    tiles[0xE5] = parse_tile(cld_tr)
    tiles[0xE6] = parse_tile(cld_bl)
    tiles[0xE7] = parse_tile(cld_bm)
    tiles[0xE8] = parse_tile(cld_br)
    tiles[0xE9] = parse_tile(ember_sky)

    # ------------------------------------------------------------------
    # 0xEB..0xFF: Hell Horizon Scenery (NO lava in horizon — Scorched Forest + Volcanoes + Burning Villages!)
    # ------------------------------------------------------------------
    smoke_plume = [
        "..221...",
        ".21122..",
        "..1211..",
        "...21...",
        "..122...",
        "...12...",
        "....1...",
        "....2...",
    ]
    vil_hut = [
        "..3.2...",
        ".23232..",
        "1223211.",
        "11111111",
        "12111211",
        "11121111",
        "11111111",
        "11111111",
    ]
    vil_torii = [
        "........",
        "11111111",
        ".111111.",
        "..1..1..",
        "11111111",
        "..1..1..",
        "..1..1..",
        "11111111",
    ]
    vil_hall = [
        "....3...",
        "..2332..",
        ".12321..",
        "11111111",
        "11212111",
        "11111111",
        "12111211",
        "11111111",
    ]
    pag_top = [
        "...11...",
        "..1111..",
        ".111111.",
        "11121111",
        "..1111..",
        ".111111.",
        "11112111",
        "11111111",
    ]
    pag_base = [
        "11122111",
        "11111111",
        "12111121",
        "11122111",
        "11111111",
        "12121211",
        "11111111",
        "11111111",
    ]
    # Scorched Black Volcanic Thorn Forest (0xF2..0xF5, Pal 2)
    thorn_top_a = [
        "....1...",
        "...11...",
        "..111..1",
        ".1211.11",
        "11112111",
        "12111121",
        "11121111",
        "11111211",
    ]
    thorn_top_b = [
        "........",
        ".1....1.",
        "111..111",
        "1211.121",
        "11111111",
        "11211112",
        "11112111",
        "12111111",
    ]
    thorn_fill_a = [
        "11121111",
        "12111121",
        "11112111",
        "11211111",
        "11111211",
        "12111112",
        "11121111",
        "11111111",
    ]
    thorn_fill_b = [
        "11211112",
        "11112111",
        "12111111",
        "11111211",
        "11211111",
        "11112111",
        "12111121",
        "11111111",
    ]
    # Erupting Jagged Volcanoes with Glowing Lava Veins (0xFA..0xFD & 0xEF..0xF1, Pal 1)
    volc_pk_a = [
        "...232..",
        "..13231.",
        ".1123211",
        ".1121211",
        "11211211",
        "11211121",
        "12111121",
        "11111111",
    ]
    volc_pk_b = [
        "........",
        "........",
        "..1321..",
        ".112311.",
        "11121211",
        "11211121",
        "11111111",
        "11111111",
    ]
    volc_sl_l = [
        "........",
        "........",
        ".......1",
        "......11",
        ".....121",
        "...11211",
        "..112111",
        ".1111111",
    ]
    volc_sl_r = [
        "........",
        "........",
        "1.......",
        "11......",
        "121.....",
        "11211...",
        "111211..",
        "1111111.",
    ]

    tiles[0xEB] = parse_tile(smoke_plume)
    tiles[0xEC] = parse_tile(vil_hut)
    tiles[0xED] = parse_tile(vil_torii)
    tiles[0xEE] = parse_tile(vil_hall)
    tiles[0xEF] = parse_tile(volc_pk_b)
    tiles[0xF0] = parse_tile(volc_sl_l)
    tiles[0xF1] = parse_tile(volc_sl_r)
    tiles[0xF2] = parse_tile(thorn_top_a)
    tiles[0xF3] = parse_tile(thorn_top_b)
    tiles[0xF4] = parse_tile(thorn_fill_a)
    tiles[0xF5] = parse_tile(thorn_fill_b)
    tiles[0xFA] = parse_tile(volc_pk_a)
    tiles[0xFB] = parse_tile(volc_pk_b)
    tiles[0xFC] = parse_tile(volc_sl_l)
    tiles[0xFD] = parse_tile(volc_sl_r)
    tiles[0xFE] = parse_tile(pag_top)
    tiles[0xFF] = parse_tile(pag_base)

    # ------------------------------------------------------------------
    # 0xC0..0xC7: Hell Grotto Wall 2x2 repeating cobblestone tiles
    #   0xC0..0xC3: Full 4-color (Pal 2: 0=0x06, 1=0x0F, 2=0x07, 3=0x17)
    #   0xC4..0xC7: Palette-safe 2-color twins (0=0x06, 1=0x0F only) for mixed attr blocks
    # ------------------------------------------------------------------
    grotto_16 = [
        "..21111.3..21112",
        ".2133..21..213.1",
        "2133....11213..1",
        "133.....21.1...2",
        "13.....2211...22",
        "1.....221331221.",
        ".1222213.3..2112",
        "..11113.....21.2",
        "33.2113..33.113.",
        "3..213..23..2121",
        "..211...2...211.",
        "211.12.22..22133",
        "1.3..1221.11.13.",
        "13...111.1..11..",
        "12..212.1213.1.2",
        ".2111221.13..221",
    ]
    for qr in range(2):
        for qc in range(2):
            sub4 = [grotto_16[qr * 8 + y][qc * 8 : (qc + 1) * 8] for y in range(8)]
            sub2 = [row.replace("2", ".").replace("3", ".") for row in sub4]
            idx = qr * 2 + qc
            tiles[0xC0 + idx] = parse_tile(sub4)
            tiles[0xC4 + idx] = parse_tile(sub2)

    return tiles


def build_wobble_r1_frame(base_bank: bytearray, frame_idx: int) -> bytes:
    """Create a 2KB MMC3 R1 (tiles 0x80..0xFF) heat-haze wobble animation frame!
    - 0x83..0x86 (Boiling Lava Hazard): smooth bubbling horizontal churn!
    - 0x95..0xA2, 0xC9..0xFF (Fire Tree, Volcanoes, Burning Villages, Forest, Ash Clouds): gentle ±1px rising heat shimmer!
    - 0x8B..0x92, 0xA3..0xB1 (Spikes, Slopes, Ladders, Torii, Iron Bridge Struts): UNTOUCHED (100% rock-solid)!"""
    r1 = bytearray(base_bank[2048:4096])
    for tid in range(0x80, 0x100):
        off = (tid - 0x80) * 16
        g = decode_2bpp_grid(bytes(r1[off : off + 16]))
        if 0x83 <= tid <= 0x86:
            # Smooth churning lava waves + bubbling surface
            ng = []
            for y in range(8):
                sh = frame_idx if (y % 2 == 0) else (-frame_idx)
                ng.append([g[y][(x - sh) % 8] for x in range(8)])
            r1[off : off + 16] = encode_2bpp_grid(ng)
        elif (0x95 <= tid <= 0xA2) or (tid >= 0xC9):
            # Subtle rising ±1px volcanic heat-haze shimmer (only shifts 2 rows per 8px wave!)
            ng = []
            for y in range(8):
                ph = (y + frame_idx * 2) % 8
                if ph in (0, 1):
                    ng.append([g[y][0]] + [g[y][x - 1] for x in range(1, 8)])
                else:
                    ng.append(list(g[y]))
            r1[off : off + 16] = encode_2bpp_grid(ng)
    return bytes(r1)


def main() -> None:
    with open(BASE_CHR, "rb") as f:
        bank = bytearray(f.read())
    assert len(bank) == 4096

    apply_jetblack_hud_font(bank)

    new_tiles = build_tiles()
    for tid, raw16 in new_tiles.items():
        bank[tid * 16 : (tid + 1) * 16] = raw16

    with open(OUT_CHR, "wb") as f:
        f.write(bank)
    print(f"Wrote {OUT_CHR} ({len(bank)} bytes, {len(new_tiles)} hell tiles replaced)")

    # Patch Bank 52 + 3 MMC3 R1 heat-wobble 2KB frames (1KB slots 240, 242, 244) into assets/tiles.chr!
    with open(MAIN_CHR, "rb") as f:
        chr_all = bytearray(f.read())
    chr_all[BANK_IDX * 4096 : (BANK_IDX + 1) * 4096] = bank
    for fi, k1_slot in enumerate(WOBBLE_R1_BANKS, start=1):
        r1_bytes = build_wobble_r1_frame(bank, fi)
        off = k1_slot * 1024
        chr_all[off : off + 2048] = r1_bytes
    with open(MAIN_CHR, "wb") as f:
        f.write(chr_all)
    print(f"Patched Bank {BANK_IDX} + 3 MMC3 R1 heat-wobble 2KB banks (slots {WOBBLE_R1_BANKS}) into {MAIN_CHR}")

    # Register japan_hell_biome (chr0 = 52) in assets/custom_tilesets.json
    with open(CT_JSON, "r", encoding="utf-8") as f:
        doc = json.load(f)
    ts_list = doc.get("tilesets", [])
    base_ts = next(t for t in ts_list if t["id"] == "japan_base_front_element")
    hell_ts = copy.deepcopy(base_ts)
    hell_ts["id"] = "japan_hell_biome"
    hell_ts["name"] = "Japan Hell Biome"
    hell_ts["chr0"] = BANK_IDX
    hell_ts["sky"] = DEFAULT_SKY
    hell_ts["defaultSky"] = DEFAULT_SKY
    hell_ts["palettes"] = PALETTES

    pal_overrides = {
        "ground": 1,
        "floor_corner": 1,
        "floor_corner_right": 1,
        "ground_2": 1,
        "ground_2x1": 1,
        "upward_slope": 1,
        "downward_slope": 1,
        "spikes_2_halves": 1,
        "brick_wall": 0,
        "ladder": 0,
        "cloud_1_way_05": 0,
        "big_torii": 3,
        "big_torii_flame_1": 3,
        "big_torii_flame_2": 3,
        "big_torii_flame_3": 3,
        "big_torii_flame_4": 3,
        "big_cherry_tree": 1,
        "huge_fuji": 1,
        "clouds_02": 2,
        "clouds_06": 2,
        "torii_gate": 1,
        "small_house": 1,
        "small_cherry_tree": 1,
        "pagoda": 1,
        "small_mountain": 1,
        "mountain_filling": 1,
        "big_mountain_left": 1,
        "big_mountain_right": 1,
    }
    for el in hell_ts.get("elements", []):
        if el["id"] in pal_overrides:
            el["defaultPal"] = pal_overrides[el["id"]]

    extra_els = [
        {
            "id": "hell_lava_hazard", "name": "Boiling Lava Hazard (2x2)", "w": 2, "h": 2, "defaultPal": 3,
            "role": "hazard", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0x83], [1, 0, 0x84], [0, 1, 0x85], [1, 1, 0x86]],
        },
        {
            "id": "hell_thorn_forest", "name": "Scorched Forest (2x2)", "w": 2, "h": 2, "defaultPal": 2,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xF2], [1, 0, 0xF3], [0, 1, 0xF4], [1, 1, 0xF5]],
        },
        {
            "id": "hell_volcano_peaks", "name": "Erupting Volcanoes (4x1)", "w": 4, "h": 1, "defaultPal": 1,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xFC], [1, 0, 0xFA], [2, 0, 0xFB], [3, 0, 0xFD]],
        },
        {
            "id": "hell_burning_pagoda", "name": "Burning Pagoda (1x2)", "w": 1, "h": 2, "defaultPal": 1,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xFE], [0, 1, 0xFF]],
        },
        {
            "id": "hell_grotto_wall", "name": "Hell Grotto Wall (2x2)", "w": 2, "h": 2, "defaultPal": 2,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xC0], [1, 0, 0xC1], [0, 1, 0xC2], [1, 1, 0xC3]],
        },
    ]
    existing_ids = {e["id"] for e in hell_ts["elements"]}
    for ex in extra_els:
        if ex["id"] not in existing_ids:
            hell_ts["elements"].append(ex)

    idx = next((i for i, t in enumerate(ts_list) if t["id"] == "japan_hell_biome"), None)
    if idx is None:
        ts_list.append(hell_ts)
    else:
        ts_list[idx] = hell_ts
    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    print(f"Registered japan_hell_biome (chr0={BANK_IDX}) in {CT_JSON}")

    # Render crisp 4x labeled preview PNG
    pal = [
        (124, 8, 0),
        (0, 0, 0),
        (184, 28, 24),
        (248, 152, 40),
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
    raw.save("/tmp/tileset_bank52_raw.png")

    S = 4
    cell = 8 * S + 1
    margin = 28
    W = margin + 16 * cell + 2
    H = margin + 16 * cell + 2
    img = Image.new("RGB", (W, H), (24, 8, 8))
    draw = ImageDraw.Draw(img)
    for i in range(16):
        draw.text((margin + i * cell + 12, 8), f"{i:X}", fill=(255, 190, 120))
        draw.text((8, margin + i * cell + 10), f"{i:X}0", fill=(255, 190, 120))
    for t in range(256):
        col, row = t % 16, t // 16
        tile_im = raw.crop((col * 8, row * 8, col * 8 + 8, row * 8 + 8)).resize((8 * S, 8 * S), Image.NEAREST)
        x0 = margin + col * cell
        y0 = margin + row * cell
        img.paste(tile_im, (x0, y0))
        draw.rectangle([x0 - 1, y0 - 1, x0 + 8 * S, y0 + 8 * S], outline=(80, 28, 20))
    img.save("/tmp/tileset_bank52_hell.png")
    print("Saved /tmp/tileset_bank52_hell.png and /tmp/tileset_bank52_raw.png")


if __name__ == "__main__":
    main()
