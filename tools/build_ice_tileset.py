#!/usr/bin/env python3
"""Build dedicated Bank 51 Ice Biome tileset (assets/custom_tilesets/japan_ice_biome.chr).

Combines:
  - Foreground ice map elements inspired by the user's two ice reference sheets:
    snow-capped ground & corners (0x60..0x63), crisp ice bricks & frosted cobblestone
    walls (0x64..0x68), cracked breakable ice (0x69..0x6C), snow-topped one-way ice
    platforms + hanging mini-icicles (0x6D..0x70, 0xAE..0xB1), sharp ice spikes &
    icicles (0x8B..0x8C), snow-capped 45-deg icy slopes (0x8D..0x8E), and ice-styled
    Celeste mechanics tiles (0x0B..0x0F: wall ice spikes, crumble ice, glossy ice, spring).
  - Original Bank 48 (japan_base_front_element) HUD, font, Torii checkpoint & animated
    flame (0xA3..0xAD), frosted trees (0x95..0xA2, 0xED), pagodas (0xEE), snow cabins
    (0xEC), distant Torii (0xEB), colossal Mt. Fuji (0xC9..0xE2), distant mountains
    (0xE1, 0xEF..0xF1), clouds, water, and ladders.

Usage: python3 tools/build_ice_tileset.py
"""
import copy
import json
import os
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_base_front_element.chr")
OUT_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_ice_biome.chr")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")


def parse_tile(rows: list[str]) -> bytes:
    """Convert 8x8 ASCII art ('.'=0, '1'=dark, '2'=mid, '3'=bright) to 16-byte NES 2bpp CHR."""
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


def flip_v(rows: list[str]) -> list[str]:
    return list(reversed(rows))


def rot_ccw(rows: list[str]) -> list[str]:
    return ["".join(rows[c][7 - r] for c in range(8)) for r in range(8)]


def rot_cw(rows: list[str]) -> list[str]:
    return ["".join(rows[7 - c][r] for c in range(8)) for r in range(8)]


def build_tiles() -> dict[int, bytes]:
    tiles: dict[int, bytes] = {}

    # ------------------------------------------------------------------
    # 0x60..0x63: Snow-Capped Icy Ground Top & Rounded Ledge Corners
    #   Thick bright snow drift (3) with icy cyan bevel (2) over frosted
    #   ice/stone underside (1/2) — tiles seamlessly at 16px period.
    # ------------------------------------------------------------------
    g_top0 = [
        "33333333",
        "33333333",
        "23332333",
        "12231232",
        "11121121",
        "21211211",
        "12112112",
        "11121121",
    ]
    g_top1 = [
        "33333333",
        "33333333",
        "33233323",
        "23122312",
        "12111211",
        "11212112",
        "21121211",
        "11211112",
    ]
    g_cor_l = [
        ".3333333",
        "33333333",
        "33233323",
        "22122312",
        "11111211",
        ".1212112",
        ".1121211",
        ".1211121",
    ]
    g_cor_r = flip_h(g_cor_l)
    tiles[0x60] = parse_tile(g_top0)
    tiles[0x61] = parse_tile(g_top1)
    tiles[0x62] = parse_tile(g_cor_l)
    tiles[0x63] = parse_tile(g_cor_r)

    # ------------------------------------------------------------------
    # 0x64..0x68: Ice Bricks (0x64..0x65), Frosted Cobblestone (0x66),
    #             Frozen Cliff Rock Pillars (0x67..0x68)
    # ------------------------------------------------------------------
    ice_brick0 = [
        "11111111",
        "33333321",
        "22322221",
        "22222211",
        "11111111",
        "22213332",
        "22112322",
        "21112222",
    ]
    ice_brick1 = [
        "11111111",
        "33213333",
        "22112232",
        "21112222",
        "11111111",
        "33333321",
        "23222221",
        "22222211",
    ]
    cobble = [
        "12332112",
        "23222213",
        "22221212",
        "12211111",
        "11123321",
        "23132222",
        "22122212",
        "11112111",
    ]
    cliff_l = [
        "12332121",
        "12322112",
        "12221221",
        "11211232",
        "12321221",
        "12211121",
        "12221232",
        "11211221",
    ]
    cliff_r = flip_h(cliff_l)
    tiles[0x64] = parse_tile(ice_brick0)
    tiles[0x65] = parse_tile(ice_brick1)
    tiles[0x66] = parse_tile(cobble)
    tiles[0x67] = parse_tile(cliff_l)
    tiles[0x68] = parse_tile(cliff_r)

    # ------------------------------------------------------------------
    # 0x69..0x6C: Breakable Cracked Ice Block (2x2) — sharp crystal
    #             fractures inside glossy ice block
    # ------------------------------------------------------------------
    crack_tl = [
        "13333332",
        "33222122",
        "32221222",
        "32212122",
        "32122212",
        "32221222",
        "22212222",
        "22122211",
    ]
    crack_tr = [
        "23333331",
        "22232221",
        "22122221",
        "21221221",
        "12212221",
        "22122121",
        "22221221",
        "12212211",
    ]
    crack_bl = [
        "22122212",
        "32212122",
        "32221222",
        "32122212",
        "32221222",
        "22212222",
        "21222222",
        "11111111",
    ]
    crack_br = [
        "21221221",
        "12212221",
        "22122121",
        "21222211",
        "22212221",
        "22122121",
        "22222211",
        "11111111",
    ]
    tiles[0x69] = parse_tile(crack_tl)
    tiles[0x6A] = parse_tile(crack_tr)
    tiles[0x6B] = parse_tile(crack_bl)
    tiles[0x6C] = parse_tile(crack_br)

    # ------------------------------------------------------------------
    # 0x6D..0x70 + 0xAE..0xB1: Snow-Capped Glossy Ice One-Way Platforms
    #   + Dangling Mini-Icicles Underside!
    # ------------------------------------------------------------------
    plat_l = [
        ".3333333",
        "33333333",
        "23322332",
        "12223222",
        ".1232221",
        "..112211",
        "....11..",
        "........",
    ]
    plat_m0 = [
        "33333333",
        "33333333",
        "22332232",
        "23222322",
        "22223222",
        "11222211",
        "..11..11",
        "........",
    ]
    plat_m1 = [
        "33333333",
        "33333333",
        "32233222",
        "22322232",
        "22222322",
        "11222211",
        "11..11..",
        "........",
    ]
    plat_r = flip_h(plat_l)
    tiles[0x6D] = parse_tile(plat_l)
    tiles[0x6E] = parse_tile(plat_m0)
    tiles[0x6F] = parse_tile(plat_m1)
    tiles[0x70] = parse_tile(plat_r)

    # Dangling mini-icicles directly under one-way platforms (0xAE..0xB1)
    ic_u0 = [
        "..32132.",
        "..23121.",
        "..12.1..",
        "...2....",
        "...1....",
        "........",
        "........",
        "........",
    ]
    ic_u1 = [
        "321.321.",
        "231.231.",
        "12..221.",
        ".1..12..",
        ".....2..",
        ".....1..",
        "........",
        "........",
    ]
    ic_u2 = [
        ".321321.",
        ".23121..",
        ".221.1..",
        ".12.....",
        "..2.....",
        "..1.....",
        "........",
        "........",
    ]
    ic_u3 = flip_h(ic_u0)
    tiles[0xAE] = parse_tile(ic_u0)
    tiles[0xAF] = parse_tile(ic_u1)
    tiles[0xB0] = parse_tile(ic_u2)
    tiles[0xB1] = parse_tile(ic_u3)

    # ------------------------------------------------------------------
    # 0x8B..0x8C: Sharp Crystalline Upward Ice Spikes & Ceiling Icicles
    # ------------------------------------------------------------------
    spike_up = [
        "..3.....",
        "..31..3.",
        ".321..31",
        ".321.321",
        "3221.321",
        "32213221",
        "22112211",
        "11111111",
    ]
    spike_dn = [
        "11111111",
        "32213221",
        "32213221",
        ".321.321",
        ".321.32.",
        "..31..2.",
        "..2.....",
        "..1.....",
    ]
    tiles[0x8B] = parse_tile(spike_up)
    tiles[0x8C] = parse_tile(spike_dn)

    # ------------------------------------------------------------------
    # 0x8D..0x8E: Crisp Snow-Capped 45-Degree Icy Slopes ('/' & '\')
    # ------------------------------------------------------------------
    slope_up = [
        ".......3",
        "......33",
        ".....332",
        "....3322",
        "...33232",
        "..332322",
        ".3322221",
        "33222211",
    ]
    slope_dn = flip_h(slope_up)
    tiles[0x8D] = parse_tile(slope_up)
    tiles[0x8E] = parse_tile(slope_dn)

    # ------------------------------------------------------------------
    # 0x0B..0x0F: Ice-Styled Celeste Mechanics Tiles
    #   0x0B: Left-pointing ice wall spikes ('<')
    #   0x0C: Right-pointing ice wall spikes ('>')
    #   0x0D: Cracked Crumble Ice Block ('C')
    #   0x0E: Glossy Slippery Ice Block ('I')
    #   0x0F: Frosted Bounce Spring ('S')
    # ------------------------------------------------------------------
    tiles[0x0B] = parse_tile(rot_ccw(spike_up))
    tiles[0x0C] = parse_tile(rot_cw(spike_up))
    crumble_ice = [
        "13333331",
        "33221221",
        "32212221",
        "32122121",
        "32221221",
        "32122211",
        "22212121",
        "11111111",
    ]
    glossy_ice = [
        "33333333",
        "33222332",
        "32223322",
        "32233222",
        "22332222",
        "23322232",
        "22222321",
        "11111111",
    ]
    ice_spring = [
        ".333333.",
        "32333223",
        "11111111",
        "..2321..",
        ".231.21.",
        ".12321..",
        ".231.21.",
        "12222221",
    ]
    tiles[0x0D] = parse_tile(crumble_ice)
    tiles[0x0E] = parse_tile(glossy_ice)
    tiles[0x0F] = parse_tile(ice_spring)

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
    print(f"Wrote {OUT_CHR} ({len(bank)} bytes, {len(new_tiles)} ice tiles replaced)")

    # Register japan_ice_biome (chr0 = 51) in assets/custom_tilesets.json
    with open(CT_JSON, "r", encoding="utf-8") as f:
        doc = json.load(f)
    ts_list = doc.get("tilesets", [])
    base_ts = next(t for t in ts_list if t["id"] == "japan_base_front_element")
    ice_ts = copy.deepcopy(base_ts)
    ice_ts["id"] = "japan_ice_biome"
    ice_ts["name"] = "Japan Ice Biome"
    ice_ts["chr0"] = 51
    ice_ts["sky"] = "0x11"
    ice_ts["palettes"] = [
        ["0x11", "0x01", "0x2C", "0x30"],
        ["0x11", "0x01", "0x21", "0x30"],
        ["0x11", "0x0F", "0x00", "0x31"],
        ["0x11", "0x02", "0x22", "0x30"],
    ]
    idx = next((i for i, t in enumerate(ts_list) if t["id"] == "japan_ice_biome"), None)
    if idx is None:
        ts_list.append(ice_ts)
    else:
        ts_list[idx] = ice_ts
    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    print(f"Registered japan_ice_biome (chr0=51) in {CT_JSON}")

    # Render crisp 4x labeled preview PNG for inspection & Telegram
    pal = [
        (20, 32, 110),
        (36, 98, 212),
        (112, 216, 248),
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
