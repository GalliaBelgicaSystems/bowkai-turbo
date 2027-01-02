#!/usr/bin/env python3
"""Build dedicated Bank 53 Heaven / Paradise Biome tileset (Stages 10, 11, and 12)
+ 3 MMC3 R1 2KB Celestial Shimmer CHR frames (1KB slots 218, 230, 248) for zero-IRQ
real-time animated waterfall foam, sunbeams, twinkling portal & sparkling paradise scenery!

Approved 4-Palette NES 2C02 Heaven / Paradise Architecture (universal BG = 0x21 azure sky;
shared 0x30 pure white at color index 3 in ALL 4 palettes for seamless cloud transitions!):
  - Pal 0 [0x21, 0x0F, 0x2C, 0x30]: Jet-Black 2-row HUD w/ cyan pips, Fluffy cyan-shaded sky clouds
                                    (0xE3..0xE8), Sparkling celestial waterfall & lake (0xF6..0xF9),
                                    Celestial crystal spikes (0x8B, 0x8C, 0x0B, 0x0C), Glossy sky-crystal (0x0E)
  - Pal 1 [0x21, 0x27, 0x38, 0x30]: Cloud-topped gilded marble ground (0x60..0x63), 16x16 gilded white marble
                                    blocks (0x64..0x67), Self-contained 8x8 breakable golden sanctuary crates
                                    (0x69..0x6C), Golden cloud one-way bridges + struts (0x6D..0x70, 0xAE..0xB1),
                                    Marble slopes (0x8D..0x8E), Crumbly cloud-gold (0x0D/0x12), Celestial Golden
                                    Palace & Pearly Gates (0xFE..0xFF, 0xEC, 0xEE), Snow-capped golden mountains
                                    (0xFA..0xFD, 0xEF..0xF1), Rainbow arch (0xC9..0xCC), Diagonal sunbeams (0xE9..0xEA),
                                    Celestial Portal (0x17)
  - Pal 2 [0x21, 0x1A, 0x27, 0x30]: 4x4 Golden-Fruit Paradise Tree (0x95..0xA2), Vine-draped Golden Torii
                                    Checkpoint (0xA3..0xAD), Floating Emerald+Gold Village Islands (0xEB, 0xED),
                                    Golden Springboard (0x0F)
  - Pal 3 [0x21, 0x0A, 0x2A, 0x30]: Organic 2-tone Emerald Eden Flower Bushes (0xF2..0xF5),
                                    Emerald Paradise Ladders (0x8F..0x92)

Usage: python3 tools/build_paradise_tileset.py
"""

import json
import math
import os
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_base_front_element.chr")
OUT_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_paradise_biome.chr")
TILES_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")

PARA_BANK = 53
# 3 extra 2KB MMC3 R1 Celestial Shimmer frames in free even 1KB slots (frame 0 = 214 = Bank 53 R1)
PARA_R1_FRAMES = (218, 230, 248)


def parse_tile(rows: list[str]) -> bytes:
    assert len(rows) == 8, f"Expected 8 rows, got {len(rows)}"
    out = bytearray(16)
    mp = {".": 0, "0": 0, "1": 1, "2": 2, "3": 3}
    for y, row in enumerate(rows):
        assert len(row) == 8, f"Row {y} len {len(row)} != 8: {row!r}"
        p0 = p1 = 0
        for x, ch in enumerate(row):
            v = mp[ch]
            bit = 7 - x
            if v & 1:
                p0 |= 1 << bit
            if v & 2:
                p1 |= 1 << bit
        out[y] = p0
        out[y + 8] = p1
    return bytes(out)


def decode_2bpp_grid(raw: bytes) -> list[list[int]]:
    grid = []
    for y in range(8):
        p0, p1 = raw[y], raw[y + 8]
        grid.append([((p0 >> (7 - x)) & 1) | (((p1 >> (7 - x)) & 1) << 1) for x in range(8)])
    return grid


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


def flip_h(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows]


def rot_ccw(rows: list[str]) -> list[str]:
    return ["".join(rows[c][7 - r] for c in range(8)) for r in range(8)]


def rot_cw(rows: list[str]) -> list[str]:
    return ["".join(rows[7 - c][r] for c in range(8)) for r in range(8)]


def build_jet_black_hud(bank: bytearray) -> None:
    """Crisp Jet-Black 2-row HUD for Pal 0 [0x21, 0x0F, 0x2C, 0x30] (cyan pips, pure white text)."""
    bank[0x01 * 16 : 0x02 * 16] = parse_tile(["11111111"] * 8)  # solid index 1 (gold mountain fill in Pal 1, black HUD in Pal 0)
    bank[0x02 * 16 : 0x03 * 16] = parse_tile(["33333333"] * 8)  # pure white cloud fill (index 3, shared across all 4 pals!)
    bank[0x03 * 16 : 0x04 * 16] = parse_tile(["11111111"] * 8)
    bank[0x04 * 16 : 0x05 * 16] = parse_tile([
        "11111111", "12222221", "12333321", "12333321",
        "12333321", "12333321", "12222221", "11111111",
    ])
    bank[0x05 * 16 : 0x06 * 16] = parse_tile([
        "11111111", "12222221", "12111121", "12111121",
        "12111121", "12111121", "12222221", "11111111",
    ])
    bank[0x06 * 16 : 0x07 * 16] = parse_tile([
        "11131111", "11333111", "12333211", "11131111",
        "11131111", "11232111", "11121111", "11111111",
    ])
    bank[0x07 * 16 : 0x08 * 16] = parse_tile(["11111111"] * 6 + ["22222222", "33333333"])
    bank[0x08 * 16 : 0x09 * 16] = parse_tile([
        "11111111", "11131111", "11333111", "13323311",
        "11333111", "11131111", "11111111", "11111111",
    ])
    bank[0x09 * 16 : 0x0A * 16] = parse_tile([
        "11111111", "11232111", "12333211", "12323211",
        "12333211", "11232111", "11111111", "11111111",
    ])
    bank[0x0A * 16 : 0x0B * 16] = parse_tile([
        "11111111", "12222221", "12111121", "12111121",
        "12111121", "12222221", "11111111", "11111111",
    ])
    for code in range(0x20, 0x5B):
        if code == 0x40:
            continue
        raw = bytes(bank[code * 16 : (code + 1) * 16])
        g = decode_2bpp_grid(raw)
        ng = [[3 if v >= 2 else 1 for v in row] for row in g]
        bank[code * 16 : (code + 1) * 16] = encode_2bpp_grid(ng)


def build_translucent_wobbly_cloud_tiles(frame_idx: int) -> dict[int, bytes]:
    """Generate 0xE3..0xE8: airy, translucent, wobbly mist-clouds for Paradise (Stages 10..12).
    Uses a clean 50% translucent sky-dithered weave anchored to (x+y)&1 (zero vertical striping,
    azure sky 0x21 breathes right through the entire cloud!) with soft pastel tint (color 2) and
    delicate upper-puff white vapor glints (color 3) — zero solid opaque bars, zero flat edges —
    plus a smooth 4-frame sinusoidal billow & horizontal scanline wobble via MMC3 R1!"""
    phase = frame_idx * (math.pi * 0.5)
    grid = [[0] * 24 for _ in range(16)]

    # Base puffy cumulus silhouette (x=0..23, y=0..15):
    # Left cap (0..7) curves up from wispy tip, Mid (8..15) forms a broad billowy puff
    # that tiles seamlessly mod 8, Right cap (16..23) tapers down gracefully.
    # For each pixel (x, y), displace sample coords by a smooth 4-frame wobble wave!
    for y in range(16):
        # Smooth horizontal scanline sway (+1 / 0 / -1 px ribbons rolling upward)
        h_sway = 1.05 * math.sin(y * 0.52 - phase)
        for x in range(24):
            # Keep mid-tile horizontal coordinates periodic mod 8 so 4x2 & 6x2 clouds stay seamless
            if 8 <= x < 16:
                u = ((x - 8) - h_sway) % 8.0
                # Broad, soft cumulus dome (gentle 1-puff arch per 8px, NOT spiky teeth!)
                dome = math.sin(math.pi * (u / 8.0))  # 0 at tile seam, 1 at center
                # Travelling vertical wobble across the puffs (top & bottom gently breathe!)
                v_top = 0.85 * math.sin(2.0 * math.pi * (u / 8.0) + phase)
                v_bot = 0.85 * math.sin(2.0 * math.pi * (u / 8.0) - phase + 1.0)
                y_top = 3.2 - 1.9 * dome + v_top
                y_bot = 12.6 + 1.1 * dome + v_bot
            else:
                sx = x - h_sway
                # Left cap: smooth rounded puff from x=1..7 joining y_top=3.2 / y_bot=12.6 at x=8
                # Right cap: smooth rounded puff from x=16..22 tapering from y_top=3.2 / y_bot=12.6 at x=16
                if x < 8:
                    # Normalized distance from seam x=8 toward outer tip x=0.8
                    t = max(0.0, min(1.0, (sx - 0.8) / 7.2))
                    puff = math.sin(math.pi * (t ** 0.75)) * 1.4
                    y_top = 8.4 - 5.2 * (t ** 0.55) - puff + 0.75 * math.sin(sx * 0.7 + phase)
                    y_bot = 9.0 + 3.6 * (t ** 0.55) + 0.7 * math.sin(sx * 0.7 - phase)
                    if sx < 0.8:
                        continue
                else:
                    t = max(0.0, min(1.0, (23.2 - sx) / 7.2))
                    puff = math.sin(math.pi * (t ** 0.75)) * 1.4
                    y_top = 8.4 - 5.2 * (t ** 0.55) - puff + 0.75 * math.sin(sx * 0.7 + phase)
                    y_bot = 9.0 + 3.6 * (t ** 0.55) + 0.7 * math.sin(sx * 0.7 - phase)
                    if sx > 23.2:
                        continue

            if y < y_top or y > y_bot:
                continue

            depth = min(y - y_top, y_bot - y)
            # Clean, rock-steady 50% translucent screen-door dither (azure sky shows through every odd pixel!)
            if ((x + y) & 1) != 0:
                continue

            # Soft wispy upper-puff white vapor highlights (color 3), rest soft pastel mist (color 2)
            if y <= 7 and depth >= 1.5 and (y - y_top) <= 3.6:
                grid[y][x] = 3
            else:
                grid[y][x] = 2

    out: dict[int, bytes] = {}
    tids = ((0xE3, 0, 0), (0xE4, 8, 0), (0xE5, 16, 0),
            (0xE6, 0, 8), (0xE7, 8, 8), (0xE8, 16, 8))
    for tid, x0, y0 in tids:
        sub = [grid[y0 + dy][x0 : x0 + 8] for dy in range(8)]
        out[tid] = encode_2bpp_grid(sub)
    return out


def build_translucent_oam_clouds() -> dict[int, bytes]:
    """Matching translucent airy mist tiles for Paradise-only OAM parallax clouds
    (0x4C, 0x4D, 0x5F in dedicated 1KB R3_ADV_RAIJIN bank 183, Stages 10..12)."""
    oam_top = [
        "........",
        ".....3.3",
        "...3.3.3",
        "..3.3.3.",
        ".3.3.3.3",
        "2.3.3.3.",
        ".2.2.2.2",
        "2.2.2.2.",
    ]
    oam_mid = [
        ".2.2.2.2",
        "2.2.2.2.",
        ".2.2.2.2",
        "2.2.2.2.",
        ".2.2.2.2",
        "2.2.2.2.",
        ".2.2.2..",
        "........",
    ]
    oam_edge = [
        "........",
        "......3.",
        "....3.3.",
        "..3.3.2.",
        ".2.2.2.2",
        "2.2.2.2.",
        "..2.2.2.",
        "........",
    ]
    return {
        0x4C: parse_tile(oam_top),
        0x4D: parse_tile(oam_mid),
        0x5F: parse_tile(oam_edge),
    }


def build_tiles() -> dict[int, bytes]:
    tiles: dict[int, bytes] = {}

    # ------------------------------------------------------------------
    # 0x60..0x63: Fluffy Cloud-Topped Gilded White Marble Ground (Pal 1)
    #   Pal 1 = [0x21 sky/mortar, 0x27 gold, 0x38 cream-gold, 0x30 pure white]
    # ------------------------------------------------------------------
    g_top0 = [
        "33333333",
        "33333333",
        "33333333",
        "03333033",
        "00000000",
        "01111111",
        "01333323",
        "01333233",
    ]
    g_top1 = [
        "33333333",
        "33333333",
        "33333333",
        "33033330",
        "00000000",
        "11111110",
        "32333310",
        "33233310",
    ]
    g_cor_l = [
        ".3333333",
        "33333333",
        "33333333",
        ".0333033",
        ".0000000",
        ".0111111",
        ".0133323",
        ".0133233",
    ]
    g_cor_r = flip_h(g_cor_l)
    tiles[0x60] = parse_tile(g_top0)
    tiles[0x61] = parse_tile(g_top1)
    tiles[0x62] = parse_tile(g_cor_l)
    tiles[0x63] = parse_tile(g_cor_r)

    # ------------------------------------------------------------------
    # 0x64..0x68: 16x16 Gilded White Marble Blocks (Pal 1)
    #   Exact match to 1194-heaven.jpeg: azure 1px mortar seam, golden frame,
    #   gleaming pure white marble face with delicate diagonal golden veins!
    # ------------------------------------------------------------------
    marb_tl = [
        "00000000",
        "01111111",
        "01333333",
        "01333333",
        "01333213",
        "01332333",
        "01333333",
        "01333333",
    ]
    marb_tr = [
        "00000000",
        "11111110",
        "33333310",
        "33332310",
        "33323310",
        "33233310",
        "32333310",
        "23333310",
    ]
    marb_bl = [
        "01333323",
        "01333233",
        "01332333",
        "01323333",
        "01333333",
        "01333333",
        "01111111",
        "00000000",
    ]
    marb_br = [
        "33333310",
        "33333310",
        "33313310",
        "33233310",
        "33333310",
        "33333310",
        "11111110",
        "00000000",
    ]
    marb_pillar = [
        "01321231",
        "01321231",
        "01321231",
        "01321231",
        "01321231",
        "01321231",
        "01321231",
        "01111111",
    ]
    tiles[0x64] = parse_tile(marb_tl)
    tiles[0x65] = parse_tile(marb_tr)
    tiles[0x66] = parse_tile(marb_bl)
    tiles[0x67] = parse_tile(marb_br)
    tiles[0x68] = parse_tile(marb_pillar)

    # ------------------------------------------------------------------
    # 0x69..0x6C: Self-Contained Full 8x8 Breakable Golden Sanctuary Crates (Pal 1)
    # ------------------------------------------------------------------
    brk_a = [
        "11111111",
        "12222221",
        "12111121",
        "12133221",
        "12132321",
        "12111121",
        "12222221",
        "11111111",
    ]
    brk_b = [
        "11111111",
        "12222221",
        "12133121",
        "12321321",
        "12312321",
        "12133121",
        "12222221",
        "11111111",
    ]
    brk_c = [
        "11111111",
        "12222221",
        "12111121",
        "12123321",
        "12133121",
        "12111121",
        "12222221",
        "11111111",
    ]
    brk_d = [
        "11111111",
        "12222221",
        "12132121",
        "12213121",
        "12312221",
        "12123121",
        "12222221",
        "11111111",
    ]
    tiles[0x69] = parse_tile(brk_a)
    tiles[0x6A] = parse_tile(brk_b)
    tiles[0x6B] = parse_tile(brk_c)
    tiles[0x6C] = parse_tile(brk_d)

    # ------------------------------------------------------------------
    # 0x6D..0x70 + 0xAE..0xB1: Golden Cloud One-Way Bridges & Gilded Struts (Pal 1)
    # ------------------------------------------------------------------
    br_l = [
        "..333333",
        ".3333333",
        "12222222",
        "12322232",
        "11111111",
        ".1211111",
        "..121...",
        "........",
    ]
    br_m1 = [
        "33333333",
        "33333333",
        "22222222",
        "23222232",
        "11111111",
        "11111111",
        "........",
        "........",
    ]
    br_m2 = [
        "33333333",
        "33333333",
        "22222222",
        "22322322",
        "11111111",
        "11111111",
        "........",
        "........",
    ]
    br_r = flip_h(br_l)
    un_l = [
        "..121...",
        "..121...",
        "..121...",
        "...11...",
        "........",
        "........",
        "........",
        "........",
    ]
    un_m1 = [
        ".33..33.",
        "..3333..",
        "........",
        "........",
        "........",
        "........",
        "........",
        "........",
    ]
    un_m2 = [
        "..3333..",
        "...33...",
        "........",
        "........",
        "........",
        "........",
        "........",
        "........",
    ]
    un_r = flip_h(un_l)
    tiles[0x6D] = parse_tile(br_l)
    tiles[0x6E] = parse_tile(br_m1)
    tiles[0x6F] = parse_tile(br_m2)
    tiles[0x70] = parse_tile(br_r)
    tiles[0xAE] = parse_tile(un_l)
    tiles[0xAF] = parse_tile(un_m1)
    tiles[0xB0] = parse_tile(un_m2)
    tiles[0xB1] = parse_tile(un_r)

    # ------------------------------------------------------------------
    # 0x87..0x8C & 0x0B..0x0C: Canonical Unified Bold Faceted Spikes (Pal 0: 1=0x0F black, 2=0x2C cyan, 3=0x30 white)
    #   Identical unmistakable silhouette across EVERY biome (+ 8x16 tall spike support 0x87/0x8A & 0x88/0x89)!
    # ------------------------------------------------------------------
    spk_up = [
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
    tiles[0x8B] = parse_tile(spk_up)
    tiles[0x8C] = parse_tile(spk_up[::-1])
    tiles[0x87] = parse_tile(spike16_up_top)
    tiles[0x8A] = parse_tile(spike16_up_bot)
    tiles[0x88] = parse_tile(spike16_up_bot[::-1])
    tiles[0x89] = parse_tile(spike16_up_top[::-1])
    tiles[0x0B] = parse_tile(rot_ccw(spk_up))
    tiles[0x0C] = parse_tile(rot_cw(spk_up))

    # ------------------------------------------------------------------
    # 0x8D..0x8E: 45-degree Cloud-Topped Gilded Marble Slopes (Pal 1)
    # ------------------------------------------------------------------
    slope_up = [
        "......33",
        ".....333",
        "....3331",
        "...33313",
        "..333133",
        ".3331323",
        "33313333",
        "33111111",
    ]
    tiles[0x8D] = parse_tile(slope_up)
    tiles[0x8E] = parse_tile(flip_h(slope_up))

    # ------------------------------------------------------------------
    # 0x8F..0x92: Emerald Paradise Ladders (Pal 3: 1=0x0A, 2=0x2A, 3=0x30 white rungs)
    # ------------------------------------------------------------------
    lad = [
        ".12..21.",
        ".133331.",
        ".12..21.",
        ".12..21.",
        ".12..21.",
        ".133331.",
        ".12..21.",
        ".12..21.",
    ]
    for lid in (0x8F, 0x90, 0x91, 0x92):
        tiles[lid] = parse_tile(lad)

    # ------------------------------------------------------------------
    # 0x83..0x86: ACTUAL LETHAL Boiling Liquid Gold / Celestial Sunfire Lava Pits (Pal 1, R1-animated!)
    #   role = hazard (inside 0x7B..0x8C COL_SPIKE range!)
    #   Pal 1: 0=0x21 azure sky, 1=0x27 molten imperial gold, 2=0x38 luminous cream-gold, 3=0x30 white-hot crest!
    # ------------------------------------------------------------------
    gold_lava_top_a = [
        "........",
        ".33..3..",
        "32233223",
        "21222212",
        "11232111",
        "12221121",
        "11111232",
        "12111121",
    ]
    gold_lava_top_b = [
        "........",
        "....33..",
        "23322332",
        "12212221",
        "11112321",
        "21122211",
        "32111112",
        "21112111",
    ]
    gold_lava_body_a = [
        "11221111",
        "12321121",
        "11211232",
        "11111121",
        "21112111",
        "32123211",
        "21112111",
        "11111112",
    ]
    gold_lava_body_b = [
        "11112211",
        "12112321",
        "23211211",
        "12111111",
        "11121112",
        "11232123",
        "11121112",
        "12111111",
    ]
    tiles[0x83] = parse_tile(gold_lava_top_a)
    tiles[0x84] = parse_tile(gold_lava_top_b)
    tiles[0x85] = parse_tile(gold_lava_body_a)
    tiles[0x86] = parse_tile(gold_lava_body_b)

    # ------------------------------------------------------------------
    # 0x0D/0x12 Crumble Cloud-Gold (Pal 1), 0x0E Sky-Crystal (Pal 0),
    # 0x0F Golden Springboard (Pal 2), 0x17 Celestial Portal (Pal 1)
    # ------------------------------------------------------------------
    crumble_para = [
        ".333333.",
        "33333333",
        "12233221",
        "12122121",
        ".112211.",
        "..2..2..",
        "........",
        "........",
    ]
    crumble_para_shk = [
        "..3333..",
        "33.33.33",
        "12.32.21",
        ".12..21.",
        "..1..1..",
        "........",
        "........",
        "........",
    ]
    sky_crystal = [
        "11111111",
        "13322221",
        "13232221",
        "12223221",
        "12222321",
        "12222231",
        "12222221",
        "11111111",
    ]
    gold_spring = [
        "33333333",
        "23333332",
        "22222222",
        "..2332..",
        ".23..32.",
        "..2332..",
        ".222222.",
        "22222222",
    ]
    portal_para = [
        "..3..2..",
        ".232..3.",
        "..2.3...",
        "2..333.2",
        "...323..",
        ".3..3.2.",
        "..2...3.",
        "........",
    ]
    tiles[0x0D] = parse_tile(crumble_para)
    tiles[0x12] = parse_tile(crumble_para_shk)
    tiles[0x0E] = parse_tile(sky_crystal)
    tiles[0x0F] = parse_tile(gold_spring)
    tiles[0x17] = parse_tile(portal_para)

    # ------------------------------------------------------------------
    # 0x95..0xA2: 4x4 Golden-Fruit Paradise Tree (Pal 2: 1=emerald, 2=gold fruit/trunk, 3=sparkle)
    # ------------------------------------------------------------------
    tree_32 = [
        "............11111111............",
        ".........11111111111111.........",
        ".......111111113211111111.......",
        "......11111111122111111111......",
        ".....1111321111111111321111.....",
        "....111112211111111112211111....",
        "....111111111111111111111111....",
        "...11111111111321111111111111...",
        "...11111111111221111111111111...",
        "...11132111111111111113211111...",
        "...11122111111111111112211111...",
        "....111111111111111111111111....",
        "....111111113211111111111111....",
        ".....1111111221111113211111.....",
        "......11111111111111221111......",
        "........1111111111111111........",
        "..........111123211111..........",
        ".............22322..............",
        ".............22322..............",
        ".............22322..............",
        ".............22322..............",
        ".............22322..............",
        ".............22322..............",
        ".............22322..............",
        ".............22322..............",
        ".............22322..............",
        "............2223222.............",
        "...........222232222............",
        "..........22222322222...........",
        ".........2222222222222..........",
        "........222222222222222.........",
        "........222222222222222.........",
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
    # 0xA3..0xA9: 3x3 Vine-Draped Golden Torii Checkpoint Gate (Pal 2: emerald vines + gold + white flowers!)
    # ------------------------------------------------------------------
    torii_24 = [
        "222222222222222222222222",
        "233333333333333333333332",
        ".2222222222222222222222.",
        "...232............232...",
        "..22222222222222222222..",
        "...232..3..33..3..232...",
        "...232..3..33..3..232...",
        "..11311..........11311..",
        "...232............232...",
        "...232............232...",
        "..11321..........12311..",
        "...232............232...",
        "...232............232...",
        "..13221..........12231..",
        "...232............232...",
        "...232............232...",
        "..11311..........11311..",
        "...232............232...",
        "...232............232...",
        "..12311..........11321..",
        "...232............232...",
        "..22322..........22322..",
        ".2222222........2222222.",
        ".2222222........2222222.",
    ]
    # Note: b12_torii_cells uses (0,0)=163, (1,0)=164, (2,0)=165, (0,1)=166, (2,1)=167, (0,2)=168, (2,2)=169
    torii_map = [
        (0, 0, 0xA3), (1, 0, 0xA4), (2, 0, 0xA5),
        (0, 1, 0xA6),               (2, 1, 0xA7),
        (0, 2, 0xA8),               (2, 2, 0xA9),
    ]
    for tc, tr, tid in torii_map:
        sub = [torii_24[tr * 8 + y][tc * 8 : (tc + 1) * 8] for y in range(8)]
        tiles[tid] = parse_tile(sub)

    # ------------------------------------------------------------------
    # 0xC9..0xD0: GRAND 6x2 Celestial Rainbow Arch emerging from fluffy clouds (48x16px, Pal 1, R1 shimmered!)
    # ------------------------------------------------------------------
    rb_48x16 = []
    for y in range(16):
        row_s = []
        for x in range(48):
            dx = x - 23.5
            dy = 17.0 - y
            dist = (dx * dx + (dy * 1.18) ** 2) ** 0.5
            ch = "."
            if 18.0 <= dist <= 22.8:
                if dist >= 21.5:
                    ch = "1"  # Outer bright gold rim
                elif dist >= 20.1:
                    ch = "2"  # Luminous cream-gold middle band
                elif dist >= 18.8:
                    ch = "3"  # Radiant pure white inner band
                else:
                    ch = "2"  # Soft golden inner glow
            # Fluffy pure-white cloud tufts anchoring left & right rainbow legs (y >= 11)
            if y >= 11:
                if (x <= 10 and (x + (15 - y) * 2) >= 4) or (x >= 37 and ((47 - x) + (15 - y) * 2) >= 4):
                    if y == 15:
                        ch = "2" if (x <= 9 or x >= 38) else ch
                    elif (x in (0, 10, 37, 47) and y == 11):
                        pass
                    else:
                        ch = "3"
            row_s.append(ch)
        rb_48x16.append("".join(row_s))

    # Slice top row (0xC9..0xCE) and anchored legs (0xCF left, 0xD0 right)
    for tc in range(6):
        sub = [rb_48x16[y][tc * 8 : (tc + 1) * 8] for y in range(8)]
        tiles[0xC9 + tc] = parse_tile(sub)
    tiles[0xCF] = parse_tile([rb_48x16[8 + y][0:8] for y in range(8)])
    tiles[0xD0] = parse_tile([rb_48x16[8 + y][40:48] for y in range(8)])

    # ------------------------------------------------------------------
    # 0xD1..0xDD + 0xEC, 0xEE, 0xFE, 0xFF: MONUMENTAL 8x3 Celestial Palace & Pearly Gates (64x24px, Pal 1!)
    #   Directly modeled from heaven_nes_3x.png: towering golden central pagoda spire, twin pinnacles,
    #   gleaming white marble colonnade with golden pillars, sanctuary entrance, and Pearly Gates wing!
    # ------------------------------------------------------------------
    pal_64x24 = [
        # 0       8       16      24      32      40      48      56
        "...........................11...................................",  # 0
        "...........................11...................................",  # 1
        "..........................1111..................................",  # 2
        ".........................112211.................................",  # 3
        "..................1.....11222211.....1..........................",  # 4
        ".................111...1112222111...111.........................",  # 5
        ".................121..111112211111..121.........................",  # 6
        "................11211.111111111111.11211........................",  # 7
        "....11.........11111111112222221111111111.........11............",  # 8
        "...2222.......1111221111122222211111221111.......2222...........",  # 9
        "..333333.....111111111111111111111111111111.....333333..........",  # 10
        ".33333333...33333333333333333333333333333333...33333333....1..1.",  # 11
        ".31313133...33113333113331111113331133331133...31313133...312213",  # 12
        ".31313133...33113333113331222213331133331133...31313133..3312213",  # 13
        ".33333333...33333333333331222213333333333333...33333333..3312213",  # 14
        "3333333333333333333333333333333333333333333333333333333333333333",  # 15
        "333333333333333333333333331111333333333333333333333333333..11..3",  # 16
        "331133113333311333113333312222133333113331133333113311333.1221.3",  # 17
        "3311331133333113331133333121121333331133311333331133113331212113",  # 18
        "3311331133333113331133333122221333331133311333331133113331212113",  # 19
        "3311331133333113331133333121121333331133311333331133113331212113",  # 20
        "3311331133333113331133333122221333331133311333331133113331212113",  # 21
        "3333333333333333333333333322223333333333333333333333333333333333",  # 22
        "3333333333333333333333333333333333333333333333333333333333333333",  # 23
    ]
    pal_slice_map = [
        # Row 0 (dy=0): cols 2, 3, 4 (spires!)
        (2, 0, 0xD1), (3, 0, 0xD2), (4, 0, 0xD3),
        # Row 1 (dy=1): cols 0..7 (golden roofs + left/right rotundas + gate arch!)
        (0, 1, 0xD4), (1, 1, 0xD5), (2, 1, 0xD6), (3, 1, 0xD7),
        (4, 1, 0xD8), (5, 1, 0xD9), (6, 1, 0xDA), (7, 1, 0xDB),
        # Row 2 (dy=2): center sanctuary entrance (0xDC)
        (3, 2, 0xDC),
    ]
    for tc, tr, tid in pal_slice_map:
        sub = [pal_64x24[tr * 8 + y][tc * 8 : (tc + 1) * 8] for y in range(8)]
        tiles[tid] = parse_tile(sub)

    # 0xDD: Dithered sunlit-gold/snow alpine mountain fill tile (Pal 1)
    mtn_dither = [
        "32322111",
        "23221111",
        "32221111",
        "22211111",
        "22111111",
        "21111111",
        "11111111",
        "11111111",
    ]
    tiles[0xDD] = parse_tile(mtn_dither)

    # ------------------------------------------------------------------
    # 0xE3..0xE8: TRANSLUCENT, WOBBLY 16px-TALL MIST CLOUDS (frame 0; frames 1..3 wobble via MMC3 R1!)
    # ------------------------------------------------------------------
    tiles.update(build_translucent_wobbly_cloud_tiles(0))
    sunbeam_a = [
        "....2332",
        "...2332.",
        "...2332.",
        "..2332..",
        "..2332..",
        ".2332...",
        ".2332...",
        "2332....",
    ]
    sunbeam_b = [
        ".....232",
        "....232.",
        "....232.",
        "...232..",
        "...232..",
        "..232...",
        "..232...",
        ".232....",
    ]
    tiles[0xE9] = parse_tile(sunbeam_a)
    tiles[0xEA] = parse_tile(sunbeam_b)

    # ------------------------------------------------------------------
    # 0xEB..0xFF: Celestial Palace, Pearly Gates, Snow-Capped Golden Mountains,
    #             Organic Emerald Eden Flower Bushes, and Sparkling Waterfall/Lake!
    # ------------------------------------------------------------------
    # 0xEB & 0xED: Floating Emerald+Gold Pagoda Island (Pal 2: 1=emerald, 2=gold shrine, 3=cloud)
    isl_shrine = [
        "........",
        ".222222.",
        "..2322..",
        ".222222.",
        "11111111",
        "11111111",
        ".333333.",
        "........",
    ]
    isl_pagoda = [
        "...22...",
        "..2222..",
        ".223222.",
        "..2222..",
        "11111111",
        "11111111",
        ".333333.",
        "........",
    ]
    # 0xEC, 0xEE, 0xFE, 0xFF: Celestial Golden Palace & Pearly Gates (Pal 1: 1=gold, 2=cream, 3=white)
    palace_rotunda = [
        "...11...",
        "..2222..",
        ".333333.",
        ".313131.",
        ".313131.",
        ".313131.",
        "33333333",
        "33333333",
    ]
    pearly_gates = [
        "3..11..3",
        "3.1221.3",
        "31212113",
        "31212113",
        "31212113",
        "31212113",
        "33333333",
        "33333333",
    ]
    palace_spire = [
        "...11...",
        "...11...",
        "..1111..",
        ".112211.",
        "11122111",
        "11111111",
        "11211211",
        "11111111",
    ]
    palace_hall = [
        "33111133",
        "31322313",
        "31322313",
        "31311313",
        "31322313",
        "31311313",
        "33322333",
        "33333333",
    ]
    # 0xF2..0xF5: Organic 2-Tone Emerald Eden Flower Bushes (Pal 3: 1=0x0A, 2=0x2A, 3=white flowers!)
    eden_top_a = [
        "..2222..",
        ".222222.",
        "22232222",
        "22313222",
        "22232212",
        "21222222",
        "22221222",
        "22122221",
    ]
    eden_top_b = [
        "...222..",
        ".222222.",
        "22222222",
        "22122322",
        "22223132",
        "22222322",
        "21222222",
        "22212212",
    ]
    eden_fill_a = [
        "22222122",
        "21232222",
        "22313221",
        "22232222",
        "22222212",
        "21222222",
        "22212222",
        "22222122",
    ]
    eden_fill_b = [
        "21222222",
        "22222122",
        "22223222",
        "22131322",
        "22223221",
        "22222222",
        "22122212",
        "22222222",
    ]
    # 0xF6..0xF9: Sparkling Celestial Waterfall & Azure Lake (Pal 0: 0=0x21 azure, 2=0x2C cyan, 3=0x30 white foam)
    water_top_a = [
        "33223222",
        "22233223",
        "22222222",
        "00222000",
        "00000000",
        "00000222",
        "00000000",
        "02220000",
    ]
    water_top_b = [
        "22332232",
        "32222332",
        "22222222",
        "00000222",
        "00000000",
        "02220000",
        "00000000",
        "00002220",
    ]
    water_deep_a = [
        "00000000",
        "02220000",
        "00000000",
        "00000222",
        "00000000",
        "00222000",
        "00000000",
        "00000000",
    ]
    water_deep_b = [
        "00000000",
        "00002220",
        "00000000",
        "02220000",
        "00000000",
        "00000222",
        "00000000",
        "00000000",
    ]
    # 0xFA..0xFD & 0xEF..0xF1: Snow-Capped Golden Mountains (Pal 1: 3=snow, 2=sunlit gold, 1=shadow gold)
    mtn_pk_a = [
        "...33...",
        "..3333..",
        ".333322.",
        ".332211.",
        "22221111",
        "22211111",
        "22111111",
        "21111111",
    ]
    mtn_pk_b = [
        "........",
        "........",
        "..333...",
        ".33322..",
        "2222111.",
        "22211111",
        "22111111",
        "21111111",
    ]
    mtn_sl_l = [
        "........",
        "........",
        ".......3",
        "......32",
        ".....322",
        "...32222",
        "..222211",
        ".2221111",
    ]
    mtn_sl_r = [
        "........",
        "........",
        "2.......",
        "11......",
        "111.....",
        "11111...",
        "111111..",
        "1111111.",
    ]

    tiles[0xEB] = parse_tile(isl_shrine)
    tiles[0xEC] = parse_tile(palace_rotunda)
    tiles[0xED] = parse_tile(isl_pagoda)
    tiles[0xEE] = parse_tile(pearly_gates)
    tiles[0xEF] = parse_tile(mtn_pk_b)
    tiles[0xF0] = parse_tile(mtn_sl_l)
    tiles[0xF1] = parse_tile(mtn_sl_r)
    tiles[0xF2] = parse_tile(eden_top_a)
    tiles[0xF3] = parse_tile(eden_top_b)
    tiles[0xF4] = parse_tile(eden_fill_a)
    tiles[0xF5] = parse_tile(eden_fill_b)
    tiles[0xF6] = parse_tile(water_top_a)
    tiles[0xF7] = parse_tile(water_top_b)
    tiles[0xF8] = parse_tile(water_deep_a)
    tiles[0xF9] = parse_tile(water_deep_b)
    tiles[0xFA] = parse_tile(mtn_pk_a)
    tiles[0xFB] = parse_tile(mtn_pk_b)
    tiles[0xFC] = parse_tile(mtn_sl_l)
    tiles[0xFD] = parse_tile(mtn_sl_r)
    tiles[0xFE] = parse_tile(palace_spire)
    tiles[0xFF] = parse_tile(palace_hall)

    return tiles


def build_shimmer_r1_frame(base_r1: bytes, frame_idx: int) -> bytes:
    """Create one 2KB MMC3 R1 Celestial Shimmer frame (tiles 0x80..0xFF):
    animates waterfall/lake glints (0xF6..0xF9), sunbeams (0xE9..0xEA), rainbow shimmer
    (0xC9..0xCC), and gentle cloud/foliage breeze (0xE3..0xE8, 0xF2..0xF5) with zero IRQs!"""
    r1 = bytearray(base_r1)
    assert len(r1) == 2048

    def roll_h(tid: int, shift: int):
        loc = tid - 0x80
        g = decode_2bpp_grid(bytes(r1[loc * 16 : (loc + 1) * 16]))
        ng = [[row[(x - shift) & 7] for x in range(8)] for row in g]
        r1[loc * 16 : (loc + 1) * 16] = encode_2bpp_grid(ng)

    def shimmer_rows(tid: int, row_shift: list[int]):
        loc = tid - 0x80
        g = decode_2bpp_grid(bytes(r1[loc * 16 : (loc + 1) * 16]))
        ng = [[g[y][(x - row_shift[y]) & 7] for x in range(8)] for y in range(8)]
        r1[loc * 16 : (loc + 1) * 16] = encode_2bpp_grid(ng)

    # 1. Sparkling Celestial Lake/Waterfall (0xF6..0xF9) + Boiling Liquid Gold Lava Pits (0x83..0x86)!
    for tid in (0x83, 0x84, 0x85, 0x86, 0xF6, 0xF7, 0xF8, 0xF9):
        roll_h(tid, (frame_idx * 2) & 7)
    # Bubble sparkle glint on Liquid Gold surface crests (0x83..0x84)
    if frame_idx in (1, 3):
        for tid in (0x83, 0x84):
            loc = tid - 0x80
            g = decode_2bpp_grid(bytes(r1[loc * 16 : (loc + 1) * 16]))
            bx = (2 if tid == 0x83 else 5) if frame_idx == 1 else (6 if tid == 0x83 else 1)
            g[0][bx] = 3
            r1[loc * 16 : (loc + 1) * 16] = encode_2bpp_grid(g)

    # 2. Diagonal Sunbeams pulse gently (swap subtle 2<->3 sparkle on alternate frames)
    if frame_idx in (1, 3):
        for tid in (0xE9, 0xEA):
            loc = tid - 0x80
            g = decode_2bpp_grid(bytes(r1[loc * 16 : (loc + 1) * 16]))
            ng = [[3 if (v == 2 and ((x + y + frame_idx) & 3) == 0) else v for x, v in enumerate(row)] for y, row in enumerate(g)]
            r1[loc * 16 : (loc + 1) * 16] = encode_2bpp_grid(ng)

    # 3. Gentle celestial breeze on upper Golden-Fruit tree canopy & Eden blossom twinkle
    if frame_idx in (1, 2):
        s = 1 if frame_idx == 1 else -1
        for tid in range(0x95, 0xA1):
            shimmer_rows(tid, [s, s, 0, 0, 0, 0, 0, 0])

    # 4. Rainbow twinkle (0xCB, 0xCC peak)
    if frame_idx == 2:
        for tid in (0xCB, 0xCC):
            loc = tid - 0x80
            g = decode_2bpp_grid(bytes(r1[loc * 16 : (loc + 1) * 16]))
            for y in range(8):
                for x in range(8):
                    if g[y][x] == 2 and ((x + y) & 3) == 0:
                        g[y][x] = 3
            r1[loc * 16 : (loc + 1) * 16] = encode_2bpp_grid(g)

    # 5. Translucent wobbly Paradise mist clouds (0xE3..0xE8): full 4-frame sinusoidal wobble!
    for tid, raw in build_translucent_wobbly_cloud_tiles(frame_idx).items():
        loc = tid - 0x80
        r1[loc * 16 : (loc + 1) * 16] = raw

    return bytes(r1)


def update_custom_tilesets_json() -> None:
    with open(CT_JSON, "r", encoding="utf-8") as f:
        doc = json.load(f)

    pals = [
        ["0x21", "0x0F", "0x2C", "0x30"],
        ["0x21", "0x27", "0x38", "0x30"],
        ["0x21", "0x1A", "0x27", "0x30"],
        ["0x21", "0x0A", "0x2A", "0x30"],
    ]

    found = None
    for ts in doc.get("tilesets", []):
        if ts.get("id") == "japan_paradise_biome":
            found = ts
            break
    assert found is not None, "japan_paradise_biome missing from custom_tilesets.json"
    found["chr0"] = PARA_BANK
    found["sky"] = "0x21"
    found["palettes"] = pals

    # Update defaultPal on elements to match our 4-palette architecture
    pal_overrides = {
        "ground_top": 1, "ground_fill": 1, "ground_2x1": 1, "brick_wall": 1,
        "bridge": 1, "one_way_bridge": 1, "slope_up": 1, "slope_dn": 1,
        "crumble": 1, "portal_vortex": 1,
        "spike_up": 0, "spike_dn": 0, "ice_block": 0,
        "big_cherry_tree": 2, "big_torii": 2, "spring": 2,
        "ladder": 3,
    }
    els = found.get("elements", [])
    existing_ids = set()
    for e in els:
        eid = e.get("id")
        existing_ids.add(eid)
        if eid in pal_overrides:
            e["defaultPal"] = pal_overrides[eid]

    # Add/update new Paradise scenic elements with explicit w/h
    new_els = [
        {"id": "para_eden_bushes", "label": "Eden Flower Bushes", "role": "decor", "w": 2, "h": 2, "defaultPal": 3,
         "cells": [[0, 0, 0xF2], [1, 0, 0xF3], [0, 1, 0xF4], [1, 1, 0xF5]]},
        {"id": "para_gold_palace", "label": "Grand Celestial Palace", "role": "decor", "w": 8, "h": 3, "defaultPal": 1,
         "cells": [
             [2, 0, 0xD1], [3, 0, 0xD2], [4, 0, 0xD3],
             [0, 1, 0xD4], [1, 1, 0xD5], [2, 1, 0xD6], [3, 1, 0xD7], [4, 1, 0xD8], [5, 1, 0xD9], [6, 1, 0xDA], [7, 1, 0xDB],
             [0, 2, 0xEC], [1, 2, 0xFF], [2, 2, 0xFF], [3, 2, 0xDC], [4, 2, 0xFF], [5, 2, 0xFF], [6, 2, 0xEC], [7, 2, 0xEE],
         ]},
        {"id": "para_gold_mtns", "label": "Golden Mountains", "role": "decor", "w": 6, "h": 2, "defaultPal": 1,
         "cells": [[1, 0, 0xFA], [2, 0, 0xFB], [4, 0, 0xFA], [0, 1, 0xFC], [1, 1, 0xDD], [2, 1, 0xDD], [3, 1, 0xFC], [4, 1, 0xDD], [5, 1, 0xFD]]},
        {"id": "para_rainbow", "label": "Grand Celestial Rainbow", "role": "decor", "w": 6, "h": 2, "defaultPal": 1,
         "cells": [[0, 0, 0xC9], [1, 0, 0xCA], [2, 0, 0xCB], [3, 0, 0xCC], [4, 0, 0xCD], [5, 0, 0xCE], [0, 1, 0xCF], [5, 1, 0xD0]]},
        {"id": "para_pagoda_island", "label": "Floating Pagoda Island", "role": "decor", "w": 4, "h": 1, "defaultPal": 2,
         "cells": [[0, 0, 0xEB], [1, 0, 0xEB], [2, 0, 0xED], [3, 0, 0xEB]]},
        {"id": "para_gold_lava", "label": "Liquid Gold Lava (2x2)", "role": "hazard", "w": 2, "h": 2, "defaultPal": 1,
         "cells": [[0, 0, 0x83], [1, 0, 0x84], [0, 1, 0x85], [1, 1, 0x86]]},
    ]
    by_id = {e.get("id"): idx for idx, e in enumerate(els)}
    for ne in new_els:
        if ne["id"] in by_id:
            els[by_id[ne["id"]]] = ne
        else:
            els.append(ne)

    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
    print(f"Updated {CT_JSON} (japan_paradise_biome -> Bank {PARA_BANK}, 4 NES palettes)")


def main():
    with open(BASE_CHR, "rb") as f:
        bank = bytearray(f.read())
    assert len(bank) == 4096

    build_jet_black_hud(bank)
    tiles = build_tiles()
    for tid, raw in tiles.items():
        bank[tid * 16 : (tid + 1) * 16] = raw

    with open(OUT_CHR, "wb") as f:
        f.write(bank)
    print(f"Wrote {OUT_CHR} ({len(tiles)} Paradise tiles replaced + Jet-Black HUD)")

    # Patch Bank 53 + 3 MMC3 R1 2KB Celestial Shimmer frames (1KB slots 218, 230, 248) into assets/tiles.chr
    with open(TILES_CHR, "rb") as f:
        full_chr = bytearray(f.read())
    full_chr[PARA_BANK * 4096 : (PARA_BANK + 1) * 4096] = bank
    base_r1 = bytes(bank[2048:4096])
    for fi, k1_slot in enumerate(PARA_R1_FRAMES, start=1):
        sh_r1 = build_shimmer_r1_frame(base_r1, fi)
        full_chr[k1_slot * 1024 : (k1_slot + 2) * 1024] = sh_r1

    # Also patch Paradise-only OAM parallax cloud sprites (0x4C, 0x4D, 0x5F) in 1KB R3_ADV_RAIJIN (slot 183)
    # so behind-BG floating parallax clouds in Stages 10..12 match the translucent airy mist look!
    r3_base = 183 * 1024
    for tid, raw in build_translucent_oam_clouds().items():
        loc = tid - 0x40
        full_chr[r3_base + loc * 16 : r3_base + (loc + 1) * 16] = raw

    with open(TILES_CHR, "wb") as f:
        f.write(full_chr)
    print(f"Patched Bank {PARA_BANK} + 3 MMC3 R1 2KB Celestial Shimmer frames at 1KB slots {PARA_R1_FRAMES} + R3_ADV_RAIJIN (183) translucent OAM clouds into {TILES_CHR}")

    update_custom_tilesets_json()


if __name__ == "__main__":
    main()
