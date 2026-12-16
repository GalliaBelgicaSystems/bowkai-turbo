#!/usr/bin/env python3
"""Build dedicated Bank 52 Hell Biome tileset (assets/custom_tilesets/japan_hell_biome.chr).

Combines:
  - Foreground volcanic/hellish map elements inspired by the user's Hellish reference sheet:
    magma-crusted volcanic ground & corners (0x60..0x63), ember-mortared dark basalt bricks
    (0x64..0x65), carved demon-face relief stone (0x66), lava-veined volcanic columns (0x67..0x68),
    2x2 breakable magma-cracked honeycomb basalt (0x69..0x6C), scorched ember plank bridges
    with dripping molten stalactite underside (0x6D..0x70, 0xAE..0xB1), jagged obsidian flame
    spikes & dripping magma stalactites (0x8B..0x8C), glowing magma-rimmed 45-deg volcanic
    slopes (0x8D..0x8E), and hell-styled Celeste mechanics (0x0B..0x0F: obsidian wall spikes,
    cracked magma crumble block, glossy obsidian block, forged ember spring).
  - Original Bank 48 (japan_base_front_element) HUD, font, Torii checkpoint & animated
    flame (0xA3..0xAD), trees (0x95..0xA2, 0xED), pagodas (0xEE), shrines (0xEC), distant
    Torii (0xEB), colossal Mt. Fuji volcano (0xC9..0xE2), distant mountains (0xE1, 0xEF..0xF1),
    clouds, lava-water, and ladders.

Usage: python3 tools/build_hell_tileset.py
"""
import copy
import json
import os
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_base_front_element.chr")
OUT_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_hell_biome.chr")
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
    # 0x60..0x63: Volcanic Magma-Crust Ground Top & Rounded Ledge Corners
    #   Scorched volcanic rim (2/3) with glowing molten fissure veins (3)
    #   dripping over charred basalt rock (1).
    # ------------------------------------------------------------------
    g_top0 = [
        "23322332",
        "32233223",
        "12321232",
        "11211121",
        "21112111",
        "11211112",
        "12111211",
        "11121111",
    ]
    g_top1 = [
        "32233223",
        "23322332",
        "21232122",
        "11121112",
        "11211121",
        "21111211",
        "11121112",
        "12111121",
    ]
    g_cor_l = [
        ".2332233",
        "23223322",
        "11232123",
        ".1121112",
        ".1211121",
        ".1112111",
        ".1211112",
        ".1111211",
    ]
    g_cor_r = flip_h(g_cor_l)
    tiles[0x60] = parse_tile(g_top0)
    tiles[0x61] = parse_tile(g_top1)
    tiles[0x62] = parse_tile(g_cor_l)
    tiles[0x63] = parse_tile(g_cor_r)

    # ------------------------------------------------------------------
    # 0x64..0x68: Dark Volcanic Basalt Bricks w/ Ember Mortar (0x64..0x65),
    #             Carved Demon Relief Stone (0x66), Lava-Veined Rock (0x67..0x68)
    # ------------------------------------------------------------------
    basalt_b0 = [
        "11311111",
        "22212221",
        "21212211",
        "11131111",
        "21222122",
        "11212121",
        "11111311",
        "22212221",
    ]
    basalt_b1 = [
        "11111311",
        "22112221",
        "21112121",
        "13111111",
        "22212221",
        "21212121",
        "11131111",
        "22112221",
    ]
    demon_stone = [
        "12222221",
        "21322312",
        "22122122",
        "21211212",
        "22133122",
        "21211212",
        "12122121",
        "11222211",
    ]
    lava_col_l = [
        "12211321",
        "12113211",
        "12212111",
        "11232121",
        "12121121",
        "12213211",
        "11212121",
        "12111321",
    ]
    lava_col_r = flip_h(lava_col_l)
    tiles[0x64] = parse_tile(basalt_b0)
    tiles[0x65] = parse_tile(basalt_b1)
    tiles[0x66] = parse_tile(demon_stone)
    tiles[0x67] = parse_tile(lava_col_l)
    tiles[0x68] = parse_tile(lava_col_r)

    # ------------------------------------------------------------------
    # 0x69..0x6C: 2x2 Breakable Magma-Cracked Basalt Honeycomb
    #   Dark volcanic chunks separated by blazing molten fissures (2/3)
    # ------------------------------------------------------------------
    hc_tl = [
        "23211232",
        "31122113",
        "21133112",
        "12311321",
        "13111131",
        "21122112",
        "31233213",
        "23111132",
    ]
    hc_tr = flip_h(hc_tl)
    hc_bl = [
        "23111132",
        "31233213",
        "21122112",
        "13111131",
        "12311321",
        "21133112",
        "31122113",
        "23211232",
    ]
    hc_br = flip_h(hc_bl)
    tiles[0x69] = parse_tile(hc_tl)
    tiles[0x6A] = parse_tile(hc_tr)
    tiles[0x6B] = parse_tile(hc_bl)
    tiles[0x6C] = parse_tile(hc_br)

    # ------------------------------------------------------------------
    # 0x6D..0x70 + 0xAE..0xB1: Scorched Ember Plank / Magma Bridges
    #   + Dripping Molten Lava & Charred Crags Underside!
    # ------------------------------------------------------------------
    plat_l = [
        ".2323223",
        "32222322",
        "12122121",
        "11232112",
        ".1121111",
        "..11.11.",
        "........",
        "........",
    ]
    plat_m0 = [
        "23223232",
        "22322223",
        "12112211",
        "21232121",
        "11121111",
        ".11..11.",
        "........",
        "........",
    ]
    plat_m1 = [
        "32232232",
        "22223222",
        "11221121",
        "12123212",
        "11112111",
        ".11..11.",
        "........",
        "........",
    ]
    plat_r = flip_h(plat_l)
    tiles[0x6D] = parse_tile(plat_l)
    tiles[0x6E] = parse_tile(plat_m0)
    tiles[0x6F] = parse_tile(plat_m1)
    tiles[0x70] = parse_tile(plat_r)

    # Dripping magma drops & charred crags under bridges (0xAE..0xB1)
    dr_u0 = [
        "..1231..",
        "...12...",
        "...23...",
        "....2...",
        "........",
        "...3....",
        "........",
        "........",
    ]
    dr_u1 = [
        ".121.123",
        "..2...12",
        "..3....2",
        "........",
        "......3.",
        "........",
        "........",
        "........",
    ]
    dr_u2 = [
        "1231.12.",
        ".12...2.",
        "..2...3.",
        "..3.....",
        "........",
        "........",
        "........",
        "........",
    ]
    dr_u3 = flip_h(dr_u0)
    tiles[0xAE] = parse_tile(dr_u0)
    tiles[0xAF] = parse_tile(dr_u1)
    tiles[0xB0] = parse_tile(dr_u2)
    tiles[0xB1] = parse_tile(dr_u3)

    # ------------------------------------------------------------------
    # 0x8B..0x8C: Jagged Obsidian Flame Spikes & Dripping Lava Stalactites
    # ------------------------------------------------------------------
    spike_up = [
        "..3.....",
        "..32..3.",
        ".231..32",
        ".231.231",
        "1231.231",
        "12211221",
        "11211121",
        "11111111",
    ]
    spike_dn = [
        "11111111",
        "12321231",
        "12311221",
        ".132.23.",
        ".12..12.",
        "..3...2.",
        "..2.....",
        "........",
    ]
    tiles[0x8B] = parse_tile(spike_up)
    tiles[0x8C] = parse_tile(spike_dn)

    # ------------------------------------------------------------------
    # 0x8D..0x8E: Glowing Magma-Rimmed 45-Degree Volcanic Slopes ('/' & '\')
    # ------------------------------------------------------------------
    slope_up = [
        ".......3",
        "......32",
        ".....321",
        "....3221",
        "...32121",
        "..321122",
        ".3212112",
        "32111211",
    ]
    slope_dn = flip_h(slope_up)
    tiles[0x8D] = parse_tile(slope_up)
    tiles[0x8E] = parse_tile(slope_dn)

    # ------------------------------------------------------------------
    # 0x0B..0x0F: Hell-Styled Celeste Mechanics Tiles
    #   0x0B: Left-pointing obsidian flame wall spikes ('<')
    #   0x0C: Right-pointing obsidian flame wall spikes ('>')
    #   0x0D: Magma-Cracked Crumble Block ('C')
    #   0x0E: Slick Volcanic Obsidian Block ('I')
    #   0x0F: Forged Ember Bounce Spring ('S')
    # ------------------------------------------------------------------
    tiles[0x0B] = parse_tile(rot_ccw(spike_up))
    tiles[0x0C] = parse_tile(rot_cw(spike_up))
    crumble_magma = [
        "23211232",
        "31122113",
        "21233212",
        "12311321",
        "13122131",
        "21233212",
        "31122113",
        "23211232",
    ]
    obsidian_ice = [
        "33222233",
        "32111232",
        "21112321",
        "21123211",
        "11232111",
        "12321121",
        "21111211",
        "11111111",
    ]
    hell_spring = [
        ".333333.",
        "32333223",
        "11111111",
        "..2321..",
        ".231.21.",
        ".12321..",
        ".231.21.",
        "12222221",
    ]
    tiles[0x0D] = parse_tile(crumble_magma)
    tiles[0x0E] = parse_tile(obsidian_ice)
    tiles[0x0F] = parse_tile(hell_spring)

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
    print(f"Wrote {OUT_CHR} ({len(bank)} bytes, {len(new_tiles)} hell tiles replaced)")

    # Register japan_hell_biome (chr0 = 52) in assets/custom_tilesets.json
    with open(CT_JSON, "r", encoding="utf-8") as f:
        doc = json.load(f)
    ts_list = doc.get("tilesets", [])
    base_ts = next(t for t in ts_list if t["id"] == "japan_base_front_element")
    hell_ts = copy.deepcopy(base_ts)
    hell_ts["id"] = "japan_hell_biome"
    hell_ts["name"] = "Japan Hell Biome"
    hell_ts["chr0"] = 52
    hell_ts["sky"] = "0x0F"
    hell_ts["palettes"] = [
        ["0x0F", "0x06", "0x16", "0x27"],
        ["0x0F", "0x07", "0x16", "0x27"],
        ["0x0F", "0x07", "0x00", "0x17"],
        ["0x0F", "0x07", "0x27", "0x30"],
    ]
    idx = next((i for i, t in enumerate(ts_list) if t["id"] == "japan_hell_biome"), None)
    if idx is None:
        ts_list.append(hell_ts)
    else:
        ts_list[idx] = hell_ts
    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    print(f"Registered japan_hell_biome (chr0=52) in {CT_JSON}")

    # Render crisp 4x labeled preview PNG in red/brownish volcanic palette
    pal = [
        (16, 8, 8),      # 0: pitch black volcanic night
        (110, 38, 18),   # 1: charred brown / umber
        (216, 62, 24),   # 2: molten lava crimson-orange
        (252, 184, 68),  # 3: blazing ember gold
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
    img = Image.new("RGB", (W, H), (24, 12, 10))
    draw = ImageDraw.Draw(img)
    for i in range(16):
        draw.text((margin + i * cell + 12, 8), f"{i:X}", fill=(255, 196, 128))
        draw.text((8, margin + i * cell + 10), f"{i:X}0", fill=(255, 196, 128))
    for t in range(256):
        col, row = t % 16, t // 16
        tile_im = raw.crop((col * 8, row * 8, col * 8 + 8, row * 8 + 8)).resize((8 * S, 8 * S), Image.NEAREST)
        x0 = margin + col * cell
        y0 = margin + row * cell
        img.paste(tile_im, (x0, y0))
        draw.rectangle([x0 - 1, y0 - 1, x0 + 8 * S, y0 + 8 * S], outline=(72, 32, 24))
    img.save("/tmp/tileset_bank52_hell.png")
    print("Saved /tmp/tileset_bank52_hell.png and /tmp/tileset_bank52_raw.png")


if __name__ == "__main__":
    main()
