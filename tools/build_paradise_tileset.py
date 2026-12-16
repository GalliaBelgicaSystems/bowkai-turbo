#!/usr/bin/env python3
"""Build dedicated Bank 53 Celestial Paradise Biome tileset
(assets/custom_tilesets/japan_paradise_biome.chr) from the artist's
assets/heaven_tileset.png sprite sheet for Stages 10, 11, and 12.

Combines:
  - Foreground Celestial Paradise elements faithfully adapted from
    assets/heaven_tileset.png (16x8 grid):
      * 0x60..0x63: Curly billowing celestial cloud ground top & rounded corners
                    (Row 0 c=0..3)
      * 0x64..0x68: White marble & gold-trimmed palace masonry (Row 3 c=0..3),
                    carved golden temple relief brick (Row 0 c=8..9), and
                    fluted marble-gold columns (Row 3 c=4..5)
      * 0x69..0x6C: 2x2 breakable cracked golden shoji / temple bricks
                    (Row 0 c=8..9 & Row 3 c=12..13)
      * 0x6D..0x70 + 0xAE..0xB1: Winged celestial cloud one-way platforms
                    (Row 5 c=0..5) + tapered cloud puffs & golden sparkles
                    underneath (Row 1 c=4..7)
      * 0x8B..0x8C: Golden lotus/crown upward spikes (Row 0 c=12..13) &
                    hanging golden temple roof eaves / falling spikes (Row 0 c=10..11)
      * 0x8D..0x8E: Curly celestial cloud 45-degree slopes '/' & '\' (Row 1 c=0, 3)
      * 0x0B..0x0F: Paradise Celeste mechanics (golden lotus wall spikes '<' '>',
                    fluffy crumbling sky-cloud block 'C' Row 0 c=14..15,
                    gleaming celestial pearl/ice block 'I', golden lotus spring 'S')
      * 0xEB..0xF1: Distant Celestial Paradise vignettes (mini celestial Torii,
                    golden temple bell Row 6 c=0, blooming lotus flower Row 4 c=0,
                    golden pagoda spire Row 6 c=12, stepped golden pyramid &
                    sky-cloud mountain peaks Row 1 c=8..15)
  - Original Bank 48 (japan_base_front_element) HUD, font, sakura cherry tree
    (0x95..0xA2), checkpoint Torii & animated flame (0xA3..0xAD), colossal
    mountain (0xC9..0xE2), clouds, water, and ladders.

Usage: python3 tools/build_paradise_tileset.py
"""
import copy
import json
import os
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_base_front_element.chr")
OUT_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_paradise_biome.chr")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")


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


def flip_h(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows]


def rot_ccw(rows: list[str]) -> list[str]:
    return ["".join(rows[c][7 - r] for c in range(8)) for r in range(8)]


def rot_cw(rows: list[str]) -> list[str]:
    return ["".join(rows[7 - c][r] for c in range(8)) for r in range(8)]


def build_tiles() -> dict[int, bytes]:
    tiles: dict[int, bytes] = {}

    # ------------------------------------------------------------------
    # 0x60..0x63: Curly Celestial Cloud Ground Top & Rounded Ledge Caps
    #   From assets/heaven_tileset.png Row 0 c=0..3:
    #   Fluffy pure-white billowing clouds (3) with iconic Japanese cloud
    #   swirl outlines (1) and a subtle golden temple trim along the base (2)
    #   transitioning cleanly into the white marble & gold palace walls below.
    # ------------------------------------------------------------------
    g_top0 = [
        ".111.11.",
        "13331331",
        "33133333",
        "33333133",
        "31333333",
        "13333131",
        "11331111",
        "22222222",
    ]
    g_top1 = [
        ".11.111.",
        "13313331",
        "33333133",
        "33133333",
        "33333313",
        "13133331",
        "11113311",
        "22222222",
    ]
    g_cor_l = [
        "..11.11.",
        ".1331331",
        "13333133",
        "13133333",
        ".1333313",
        ".1133331",
        "..111311",
        "..222222",
    ]
    g_cor_r = flip_h(g_cor_l)
    tiles[0x60] = parse_tile(g_top0)
    tiles[0x61] = parse_tile(g_top1)
    tiles[0x62] = parse_tile(g_cor_l)
    tiles[0x63] = parse_tile(g_cor_r)

    # ------------------------------------------------------------------
    # 0x64..0x68: White Marble & Gold-Trimmed Celestial Palace Masonry
    #   From Row 3 c=0..5 & Row 0 c=8..9:
    #   0x64..0x65: White marble ashlar blocks (3) with gleaming gold trim (2)
    #               and warm bronze mortar seams (1).
    #   0x66:       Regal golden palace frieze brick (every 4th row accent).
    #   0x67..0x68: Fluted marble & gold celestial palace columns.
    # ------------------------------------------------------------------
    marble_b0 = [
        "11111111",
        "22222221",
        "33333321",
        "33333321",
        "11111111",
        "33213333",
        "33213333",
        "22212222",
    ]
    marble_b1 = [
        "11111111",
        "22212222",
        "33213333",
        "33213333",
        "11111111",
        "33333321",
        "33333321",
        "22222221",
    ]
    gold_frieze = [
        "11111111",
        "23333321",
        "23222221",
        "23233221",
        "23222221",
        "22222211",
        "11111111",
        "23212321",
    ]
    col_l = [
        "12222221",
        ".132321.",
        ".132321.",
        ".132321.",
        ".132321.",
        ".132321.",
        ".122221.",
        "12222221",
    ]
    col_r = flip_h(col_l)
    tiles[0x64] = parse_tile(marble_b0)
    tiles[0x65] = parse_tile(marble_b1)
    tiles[0x66] = parse_tile(gold_frieze)
    tiles[0x67] = parse_tile(col_l)
    tiles[0x68] = parse_tile(col_r)

    # ------------------------------------------------------------------
    # 0x69..0x6C: 2x2 Breakable Cracked Golden Shoji / Temple Bricks
    #   From Row 3 c=12..13 & Row 0 c=8..9:
    #   Ornate golden temple tiles with bold fracture cracks so players
    #   immediately recognize destructible walls.
    # ------------------------------------------------------------------
    brk_tl = [
        "12222221",
        "23321322",
        "2321.232",
        "221..122",
        "21212232",
        "22321222",
        "23222122",
        "12222211",
    ]
    brk_tr = flip_h(brk_tl)
    brk_bl = [
        "12222211",
        "23222122",
        "22321222",
        "21212232",
        "221..122",
        "2321.232",
        "23321322",
        "12222221",
    ]
    brk_br = flip_h(brk_bl)
    tiles[0x69] = parse_tile(brk_tl)
    tiles[0x6A] = parse_tile(brk_tr)
    tiles[0x6B] = parse_tile(brk_bl)
    tiles[0x6C] = parse_tile(brk_br)

    # ------------------------------------------------------------------
    # 0x6D..0x70 + 0xAE..0xB1: Winged Celestial Cloud One-Way Platforms
    #   From Row 5 c=0..5 (winged clouds!) & Row 1 c=4..7 (tapered puffs):
    #   Pal 0 = sky, 1=azure outline, 2=gleaming gold wings/trim, 3=white cloud!
    #   0x6D: Left golden angel wing sweeping off fluffy cloud cap
    #   0x6E..0x6F: Billowing white cloud bridge with golden celestial rail
    #   0x70: Mirrored right golden angel wing
    #   0xAE..0xB1: Tapered cloud undersides + twinkling golden sparkles
    # ------------------------------------------------------------------
    plat_l = [
        "22...111",
        "232.1333",
        ".2323333",
        "..223333",
        "..133333",
        "...11333",
        "....1111",
        "........",
    ]
    plat_m0 = [
        "11122111",
        "33333333",
        "33133333",
        "33333133",
        "33333333",
        "13333331",
        "11133111",
        "........",
    ]
    plat_m1 = [
        "11222211",
        "33333333",
        "33333133",
        "33133333",
        "33333333",
        "33331333",
        "11113311",
        "........",
    ]
    plat_r = flip_h(plat_l)
    tiles[0x6D] = parse_tile(plat_l)
    tiles[0x6E] = parse_tile(plat_m0)
    tiles[0x6F] = parse_tile(plat_m1)
    tiles[0x70] = parse_tile(plat_r)

    cld_u0 = [
        "...1331.",
        "....11..",
        "........",
        "..2.....",
        ".232....",
        "..2.....",
        "........",
        "........",
    ]
    cld_u1 = [
        ".13331..",
        "..111...",
        "........",
        ".....2..",
        "....232.",
        ".....2..",
        "........",
        "........",
    ]
    cld_u2 = [
        "..1331..",
        "...11...",
        "........",
        ".2......",
        "..2.....",
        "........",
        "........",
        "........",
    ]
    cld_u3 = flip_h(cld_u0)
    tiles[0xAE] = parse_tile(cld_u0)
    tiles[0xAF] = parse_tile(cld_u1)
    tiles[0xB0] = parse_tile(cld_u2)
    tiles[0xB1] = parse_tile(cld_u3)

    # ------------------------------------------------------------------
    # 0x8B..0x8C: Golden Lotus/Crown Upward Spikes & Hanging Golden Eaves
    #   From Row 0 c=12..13 ('^') & Row 0 c=10..11 ('v'):
    #   Sharp twin gleaming golden-crown spikes with bright white-gold tips (3),
    #   radiant gold body (2), and crisp outline (1).
    # ------------------------------------------------------------------
    spike_up = [
        ".1....1.",
        ".31..13.",
        "13211231",
        "12322321",
        "12222221",
        "11111111",
        "23333332",
        "22222222",
    ]
    spike_dn = [
        "22222222",
        "23333332",
        "11111111",
        "12222221",
        "12322321",
        "13211231",
        ".31..13.",
        ".1....1.",
    ]
    tiles[0x8B] = parse_tile(spike_up)
    tiles[0x8C] = parse_tile(spike_dn)

    # ------------------------------------------------------------------
    # 0x8D..0x8E: Curly Celestial Cloud 45-Degree Slopes ('/' & '\')
    #   From Row 1 c=0 & c=3:
    #   Crisp 45-deg billowing white cloud ramp (3) with curly azure edge (1)
    #   and golden celestial highlight trim (2).
    # ------------------------------------------------------------------
    slope_up = [
        ".......1",
        "......13",
        ".....133",
        "....1313",
        "...13333",
        "..131333",
        ".1333323",
        "13333222",
    ]
    slope_dn = flip_h(slope_up)
    tiles[0x8D] = parse_tile(slope_up)
    tiles[0x8E] = parse_tile(slope_dn)

    # ------------------------------------------------------------------
    # 0x0B..0x0F: Paradise Celeste Mechanics Tiles
    #   0x0B: Left-pointing golden crown wall spikes ('<')
    #   0x0C: Right-pointing golden crown wall spikes ('>')
    #   0x0D: Fluffy crumbling sky-cloud block ('C' — Row 0 c=14..15)
    #   0x0E: Gleaming celestial pearl/crystal slippery block ('I')
    #   0x0F: Golden celestial lotus bounce spring ('S' — Row 6 c=6)
    # ------------------------------------------------------------------
    tiles[0x0B] = parse_tile(rot_ccw(spike_up))
    tiles[0x0C] = parse_tile(rot_cw(spike_up))

    crumble_cloud = [
        ".111111.",
        "13333331",
        "13311331",
        "131..131",
        "13311331",
        "13333331",
        "11222211",
        ".111111.",
    ]
    celestial_ice = [
        "33222233",
        "32333223",
        "23311322",
        "23133132",
        "22311332",
        "32233323",
        "33222233",
        "11111111",
    ]
    lotus_spring = [
        ".232232.",
        "23333332",
        "12222221",
        "..1221..",
        ".12..21.",
        "..1221..",
        ".12..21.",
        "12222221",
    ]
    tiles[0x0D] = parse_tile(crumble_cloud)
    tiles[0x0E] = parse_tile(celestial_ice)
    tiles[0x0F] = parse_tile(lotus_spring)

    # ------------------------------------------------------------------
    # 0xEB..0xF1: Distant Celestial Paradise Skyline Vignettes
    #   0xEB (Pal 3): Mini Celestial Torii Gate (Row 3 c=10..11)
    #   0xEC (Pal 3): Golden Celestial Temple Bell (Row 6 c=0..2)
    #   0xED (Pal 3): Blooming Celestial Lotus Flower (Row 4 c=0)
    #   0xEE (Pal 3): Golden Celestial Pagoda Spire (Row 6 c=12..15)
    #   0xEF (Pal 2): Stepped Golden Temple Pyramid (Row 1 c=14..15)
    #   0xF0..0xF1 (Pal 2): Fluffy Sky-Cloud Mountain Peaks (Row 1 c=8..11)
    # ------------------------------------------------------------------
    mini_torii = [
        "23333332",
        ".111111.",
        "..1331..",
        "11133111",
        "..1..1..",
        "..1..1..",
        "..1..1..",
        ".11..11.",
    ]
    temple_bell = [
        "...11...",
        "..1221..",
        ".123221.",
        ".122221.",
        ".122221.",
        "11111111",
        "12322221",
        "...11...",
    ]
    celestial_lotus = [
        "...22...",
        "..2332..",
        ".232232.",
        "23233232",
        ".222222.",
        "11222211",
        ".111111.",
        "..1111..",
    ]
    gold_spire = [
        "...2....",
        "...32...",
        "..1321..",
        "..1321..",
        ".123221.",
        "12132121",
        "13132131",
        "12232221",
    ]
    gold_pyramid = [
        "...22...",
        "..2322..",
        ".232222.",
        ".222221.",
        "23222221",
        "22222211",
        "22222111",
        "11111111",
    ]
    cloud_peak_l = [
        ".......1",
        "......13",
        ".....133",
        "....1333",
        "...13333",
        "..133322",
        ".1333222",
        "13322222",
    ]
    cloud_peak_r = flip_h(cloud_peak_l)
    tiles[0xEB] = parse_tile(mini_torii)
    tiles[0xEC] = parse_tile(temple_bell)
    tiles[0xED] = parse_tile(celestial_lotus)
    tiles[0xEE] = parse_tile(gold_spire)
    tiles[0xEF] = parse_tile(gold_pyramid)
    tiles[0xF0] = parse_tile(cloud_peak_l)
    tiles[0xF1] = parse_tile(cloud_peak_r)

    return tiles


def main() -> None:
    with open(BASE_CHR, "rb") as f:
        bank = bytearray(f.read())
    assert len(bank) == 4096

    new_tiles = build_tiles()
    for tid, raw16 in new_tiles.items():
        bank[tid * 16 : (tid + 1) * 16] = raw16

    with open(OUT_CHR, "wb") as f:
        f.write(bank)
    print(f"Wrote {OUT_CHR} ({len(bank)} bytes, {len(new_tiles)} paradise tiles replaced)")

    # Register japan_paradise_biome (chr0 = 53) in assets/custom_tilesets.json
    with open(CT_JSON, "r", encoding="utf-8") as f:
        doc = json.load(f)
    ts_list = doc.get("tilesets", [])
    base_ts = next(t for t in ts_list if t["id"] == "japan_base_front_element")
    par_ts = copy.deepcopy(base_ts)
    par_ts["id"] = "japan_paradise_biome"
    par_ts["name"] = "Japan Paradise Biome"
    par_ts["chr0"] = 53
    par_ts["sky"] = "0x21"
    par_ts["palettes"] = [
        ["0x21", "0x11", "0x28", "0x30"],
        ["0x21", "0x12", "0x28", "0x30"],
        ["0x21", "0x17", "0x28", "0x30"],
        ["0x21", "0x16", "0x25", "0x30"],
    ]
    idx = next((i for i, t in enumerate(ts_list) if t["id"] == "japan_paradise_biome"), None)
    if idx is None:
        ts_list.append(par_ts)
    else:
        ts_list[idx] = par_ts
    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    print(f"Registered japan_paradise_biome (chr0=53) in {CT_JSON}")

    # Render crisp 4x labeled preview PNG in radiant celestial paradise palette
    pal = [
        (92, 168, 252),   # 0: celestial sky blue (0x21)
        (40, 88, 184),    # 1: azure outline / bronze shadow
        (248, 200, 56),   # 2: gleaming temple gold (0x28)
        (252, 252, 252),  # 3: pure white clouds / marble (0x30)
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
    raw.save("/tmp/tileset_bank53_raw.png")

    S = 4
    cell = 8 * S + 1
    margin = 28
    W = margin + 16 * cell + 2
    H = margin + 16 * cell + 2
    img = Image.new("RGB", (W, H), (36, 72, 136))
    draw = ImageDraw.Draw(img)
    for c in range(16):
        draw.text((margin + c * cell + 10, 8), f"{c:X}", fill=(252, 224, 128))
        draw.text((6, margin + c * cell + 10), f"{c:X}0", fill=(252, 224, 128))
    for t in range(256):
        r, c = t // 16, t % 16
        tile_im = raw.crop((c * 8, r * 8, c * 8 + 8, r * 8 + 8)).resize((8 * S, 8 * S), Image.NEAREST)
        img.paste(tile_im, (margin + c * cell, margin + r * cell))
    img.save("/tmp/tileset_bank53_labeled.png")
    print("Saved /tmp/tileset_bank53_labeled.png")


if __name__ == "__main__":
    main()
