#!/usr/bin/env python3
"""Build 7 pixel-art 8x8 Famicom Geyser sprite tiles (for Ice & Hell Biomes) and patch assets/tiles.chr.

Tile layout (all 7 tiles are 100% unused in Adventure Mode traversal):
  R3 (1KB bank 246 R3_ADV_ICE for Stages 4-6; 1KB bank 216 R3_ADV_SKEL for Stages 7-9):
    0x41  SPR_GEYSER_CAP_B   Bottom-left 8x8 of 16x16 rounded foamy/molten plume head (H-mirrored)
    0x42  SPR_GEYSER_VENT    Left 8x8 of 16x8 floor crack fissure vent (H-mirrored)
    0x43  SPR_GEYSER_BURST   Left 8x8 of 16x8 Frame 2 initial burst spray (H-mirrored)
    0x44  SPR_GEYSER_SPLASH  Left 8x8 of 16x8 Frame 7 retreating splash droplets (H-mirrored)
    0x45  SPR_GEYSER_CAP_T   Top-left 8x8 of 16x16 rounded foamy/molten plume head (H-mirrored)
  R4 (1KB banks 179 R4_ADV_NINJA_LO & 182 R4_ADV_NINJA_HI):
    0xB5  SPR_GEYSER_SHAFT0  8x8 steady vertical jet column (Frames 3, 4, 6)
  R2 (Adventure traversal hero banks 13, 21, 22, 23; MP Bank 19 untouched!):
    0x3A  SPR_GEYSER_SHAFT1  8x8 churning foam/magma jet column (Frame 5, alternating H-flip)

NES 2bpp color indices:
  0 = transparent
  1 = crisp dark outline (Ice Pal 1: 0x0F, Hell Pal 0: 0x0F)
  2 = primary liquid/jet (Ice Pal 1: 0x12 cobalt blue, Hell Pal 0: 0x16 crimson lava)
  3 = bright foam/crest  (Ice Pal 1: 0x30 pure white,  Hell Pal 0: 0x37 molten gold-cream)
"""

import os
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHR_PATH = os.path.join(REPO_ROOT, "assets", "tiles.chr")

R3_ADV_ICE = 246
R3_ADV_SKEL = 216
R3_ADV_RAIJIN = 183
R4_ADV_NINJA_LO = 179
R4_ADV_NINJA_HI = 182
HERO_TRAV_BANKS = (13, 21, 22, 23)


def parse_tile(rows: list[str]) -> bytes:
    assert len(rows) == 8
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y, line in enumerate(rows):
        assert len(line) == 8, f"Bad row len {len(line)}: {line!r}"
        b0 = b1 = 0
        for x, ch in enumerate(line):
            v = 0 if ch == "." else int(ch)
            bit = 7 - x
            if v & 1:
                b0 |= 1 << bit
            if v & 2:
                b1 |= 1 << bit
        p0[y] = b0
        p1[y] = b1
    return bytes(p0) + bytes(p1)


def build_geyser_tiles() -> dict[str, bytes]:
    # 0x42: Left half of 16x8 floor crack fissure vent (sits flush on floor surface)
    # Drawn at sx (normal) + sx+8 (OAM_FLIP_H) -> dark rim + glowing crest + jagged center fissure!
    vent_l = [
        "1111111.",
        "3333331.",
        "3332331.",
        "2222221.",
        "2222211.",
        "111111..",
        "........",
        "........",
    ]
    # 0x43: Left half of 16x8 Frame 2 BURST spray (bubbling droplets erupting from fissure!)
    burst_l = [
        "........",
        "....3...",
        "..3...2.",
        ".....23.",
        "...22222",
        "....1222",
        ".....122",
        ".....122",
    ]
    # 0x44: Left half of 16x8 Frame 7 SPLASH droplets (spraying outward left/right!)
    splash_l = [
        "........",
        "........",
        "..2.....",
        "....3...",
        ".3....2.",
        "....222.",
        "..223322",
        ".1222222",
    ]
    # 0x45: Top-left 8x8 of 16x16 rounded foamy/molten plume cap (matches reference sheet!)
    cap_t = [
        "....1111",
        "...13333",
        "..133333",
        ".1333333",
        ".1333333",
        ".1333333",
        ".1333323",
        ".1333222",
    ]
    # 0x41: Bottom-left 8x8 of 16x16 rounded plume cap tapering cleanly into centered 8px shaft!
    cap_b = [
        ".1332222",
        ".1332222",
        ".1322222",
        "..122222",
        "...11222",
        "....1222",
        "....1222",
        "....1222",
    ]
    # 0xB5: 8x8 steady vertical jet column (centered at sx+4, connects seamlessly to cap_b!)
    shaft0 = [
        "12222221",
        "12222221",
        "12222221",
        "12222221",
        "12222221",
        "12222221",
        "12222221",
        "12222221",
    ]
    # 0x3A: 8x8 churning foam/magma jet column (alternating white/gold bubbles along beam!)
    shaft1 = [
        "13222221",
        "13222221",
        "12222221",
        "12222231",
        "12222231",
        "12222221",
        "12322221",
        "12322221",
    ]
    return {
        "cap_b":  parse_tile(cap_b),
        "vent":   parse_tile(vent_l),
        "burst":  parse_tile(burst_l),
        "splash": parse_tile(splash_l),
        "cap_t":  parse_tile(cap_t),
        "shaft0": parse_tile(shaft0),
        "shaft1": parse_tile(shaft1),
    }


def patch_chr_bytes(chr_mut: bytearray) -> None:
    """Apply all 7 Geyser sprite tiles into a mutable 256KB tiles.chr bytearray."""
    g = build_geyser_tiles()

    # 1. Build R3_ADV_ICE (1KB bank 246) as a copy of Bank 13 R3 (0x40..0x7F)
    b13_r3_off = 13 * 4096 + 0x40 * 16
    ice_r3_off = R3_ADV_ICE * 1024
    chr_mut[ice_r3_off : ice_r3_off + 1024] = chr_mut[b13_r3_off : b13_r3_off + 1024]

    # 2. Patch 0x41..0x45 into R3_ADV_ICE (246), R3_ADV_SKEL (216), AND R3_ADV_RAIJIN (183 -> Paradise Light Geyser!)
    r3_map = {
        0x41: g["cap_b"],
        0x42: g["vent"],
        0x43: g["burst"],
        0x44: g["splash"],
        0x45: g["cap_t"],
    }
    for k1 in (R3_ADV_ICE, R3_ADV_SKEL, R3_ADV_RAIJIN):
        base = k1 * 1024
        for tid, raw in r3_map.items():
            loc = tid - 0x40
            chr_mut[base + loc * 16 : base + (loc + 1) * 16] = raw

    # 3. Patch 0xB5 (local 0x35) into R4_ADV_NINJA_LO (179) and R4_ADV_NINJA_HI (182)
    for k1 in (R4_ADV_NINJA_LO, R4_ADV_NINJA_HI):
        base = k1 * 1024 + (0xB5 - 0x80) * 16
        chr_mut[base : base + 16] = g["shaft0"]

    # 4. Patch 0x3A into R2 of Adventure traversal hero banks (13, 21, 22, 23; MP Bank 19 untouched!)
    for b in HERO_TRAV_BANKS:
        off = b * 4096 + 0x3A * 16
        chr_mut[off : off + 16] = g["shaft1"]


def render_preview(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    g = build_geyser_tiles()

    def decode(raw: bytes) -> list[list[int]]:
        out = []
        for y in range(8):
            b0, b1 = raw[y], raw[y + 8]
            out.append([((b0 >> (7 - x)) & 1) | (((b1 >> (7 - x)) & 1) << 1) for x in range(8)])
        return out

    tiles = {k: decode(v) for k, v in g.items()}

    def draw_tile(img: Image.Image, px: int, py: int, name: str, pal: list, flip_h: bool = False):
        grid = tiles[name]
        pix = img.load()
        for y in range(8):
            for x in range(8):
                sx = (7 - x) if flip_h else x
                v = grid[y][sx]
                if v and 0 <= px + x < img.width and 0 <= py + y < img.height:
                    pix[px + x, py + y] = pal[v]

    # Exact ROM sprite palettes (src/main.c spr_pal)
    pal_ice = [None, (10, 10, 14), (24, 60, 196), (248, 252, 255)]     # Pal 1: 0x0F, 0x12, 0x30
    pal_hell = [None, (10, 10, 14), (184, 36, 16), (248, 216, 120)]    # Pal 0: 0x0F, 0x16, 0x37

    def draw_frame(im: Image.Image, bx: int, floor_y: int, frame_idx: int, pal: list, tick: int = 0):
        # Always draw 16x8 floor crack vent sitting on top of floor_y
        draw_tile(im, bx, floor_y, "vent", pal, False)
        draw_tile(im, bx + 8, floor_y, "vent", pal, True)
        if frame_idx == 1:  # BURST
            draw_tile(im, bx, floor_y - 8, "burst", pal, False)
            draw_tile(im, bx + 8, floor_y - 8, "burst", pal, True)
        elif frame_idx in (2, 3, 4, 5):  # RISING / PEAK / CHURN / FALLING
            n_shaft = 2 if frame_idx in (2, 5) else 4
            is_churn = (frame_idx == 4)
            sname = "shaft1" if is_churn else "shaft0"
            for k in range(n_shaft):
                fh = bool((k ^ tick) & 1) if is_churn else False
                draw_tile(im, bx + 4, floor_y - 8 - k * 8, sname, pal, fh)
            cap_y = floor_y - 8 - n_shaft * 8
            draw_tile(im, bx, cap_y, "cap_b", pal, False)
            draw_tile(im, bx + 8, cap_y, "cap_b", pal, True)
            draw_tile(im, bx, cap_y - 8, "cap_t", pal, False)
            draw_tile(im, bx + 8, cap_y - 8, "cap_t", pal, True)
        elif frame_idx == 6:  # SPLASH
            draw_tile(im, bx, floor_y - 8, "splash", pal, False)
            draw_tile(im, bx + 8, floor_y - 8, "splash", pal, True)

    # Static comparison strip (Top row: Ice Biome sky 0x11, Bottom row: Hell Biome sky 0x06)
    cw, ch = 24, 72
    sheet = Image.new("RGB", (cw * 8, ch * 2), (0, 0, 0))
    # Ice background top half, Hell background bottom half
    sheet.paste((24, 96, 196), (0, 0, cw * 8, ch))
    sheet.paste((116, 16, 8), (0, ch, cw * 8, ch * 2))
    # Floor strip beneath vents
    sheet.paste((104, 188, 224), (0, 58, cw * 8, ch))
    sheet.paste((36, 12, 12), (0, ch + 58, cw * 8, ch * 2))
    for fi in range(8):
        draw_frame(sheet, fi * cw + 4, 58, fi, pal_ice, tick=0)
        draw_frame(sheet, fi * cw + 4, ch + 58, fi, pal_hell, tick=0)
    sheet_4x = sheet.resize((sheet.width * 4, sheet.height * 4), Image.NEAREST)
    sheet_path = os.path.join(out_dir, "geyser_ice_hell_8frames_4x.png")
    sheet_4x.save(sheet_path)
    print("Wrote", sheet_path, sheet_4x.size)


def main():
    with open(CHR_PATH, "rb") as f:
        chr_mut = bytearray(f.read())
    patch_chr_bytes(chr_mut)
    with open(CHR_PATH, "wb") as f:
        f.write(chr_mut)
    print("Patched 7 Geyser sprite tiles into assets/tiles.chr (R3=246/216, R4=179/182, R2=13/21/22/23)")
    render_preview("/home/brodrigues/.gemini/antigravity-cli/brain/f6cf64a1-2cb2-4c25-ab63-f6460b96c038/scratch/geyser_preview")


if __name__ == "__main__":
    main()
