#!/usr/bin/env python3
"""Prepare standalone NES 2bpp background tutorial tiles for the PRISM -> SWITCH sign.

Matches the Telegram illustration (ceiling bounce + dotted trajectory + bounce spark +
diagonal Prism Arrow diving into an L-walled switch) with 100% NES 2C02 2x2 attribute
compliance (0 attribute clashes, 10x6 tiles = 80x48 px = 5x3 attribute blocks).

NOTE: Intentionally standalone — does NOT modify assets/tiles.chr, custom_tilesets.json,
or any stage file until the user chooses which tileset/stage to place it in.

Outputs to assets/tutorial_tiles/prism_switch/:
  - prism_switch_tiles.chr   (raw NES 2bpp 16-byte tiles, deduplicated)
  - prism_switch_layout.json (10x6 tilemap, 5x3 attr palettes, & modular element defs)
  - preview.png              (NES-accurate assembled preview at 6x scale)
  - tiles_sheet.png          (all unique 8x8 tiles labeled with indices)
"""

import json
import os
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "tutorial_tiles", "prism_switch")

# NES 2C02 RGB approximations matching japan_simple (Bank 58) palettes:
#   Pal 0: [0x12 sky, 0x01 dark navy, 0x2C bright cyan, 0x30 pure white]
#   Pal 1: [0x12 sky, 0x01 dark navy, 0x0A dark green dots, 0x2B jade-mint turf]
#   Pal 3: [0x12 sky, 0x17 warm brown wood, 0x26 vermilion red, 0x36 coral-white glow]
SKY_RGB = (24, 56, 136)
PREVIEW_PALS = {
    0: [SKY_RGB, (12, 24, 92),  (56, 208, 248), (252, 252, 252)],
    1: [SKY_RGB, (12, 24, 92),  (0, 120, 48),   (64, 216, 128)],
    3: [SKY_RGB, (128, 60, 16), (224, 68, 44),  (252, 188, 148)],
}


def encode_tile_grid(grid: list[list[int]]) -> bytes:
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y in range(8):
        b0 = b1 = 0
        for x in range(8):
            v = grid[y][x] & 3
            bit = 7 - x
            if v & 1:
                b0 |= 1 << bit
            if v & 2:
                b1 |= 1 << bit
        p0[y] = b0
        p1[y] = b1
    return bytes(p0) + bytes(p1)


def parse_block(rows: list[str]) -> list[list[int]]:
    m = {".": 0, "0": 0, "1": 1, "2": 2, "3": 3}
    return [[m[ch] for ch in line] for line in rows]


def make_turf_rect(w_px: int, h_px: int, border_l=True, border_r=True, border_t=True, border_b=True) -> list[list[int]]:
    """Build a speckled jade-mint turf pixel grid (Pal 1) matching build_drill_tutorial_tiles.py."""
    g = [[3] * w_px for _ in range(h_px)]
    # Deterministic dark-green dot speckle matching the reference turf texture
    dots = {(1, 1), (5, 2), (6, 4), (2, 5), (4, 7)}
    for y in range(h_px):
        for x in range(w_px):
            if (x % 8, y % 8) in dots:
                g[y][x] = 2
    if border_t:
        for x in range(w_px):
            g[0][x] = 1
    if border_b:
        for x in range(w_px):
            g[h_px - 1][x] = 1
    if border_l:
        for y in range(h_px):
            g[y][0] = 1
    if border_r:
        for y in range(h_px):
            g[y][w_px - 1] = 1
    return g


def blit(dst: list[list[int]], src: list[list[int]], ox: int, oy: int) -> None:
    for y, row in enumerate(src):
        for x, v in enumerate(row):
            if v:
                dst[oy + y][ox + x] = v


def build_canvas():
    """Build 80x48px (10x6 tiles) 2bpp canvas + 5x3 NES 2x2 attribute palette map."""
    W, H = 80, 48
    canvas = [[0] * W for _ in range(H)]

    # 5x3 attribute block palette map (cols 0..9 in pairs, rows 0..5 in pairs)
    #   Attr block (bx, by) covers tiles (bx*2..bx*2+1, by*2..by*2+1).
    attr_pal = [
        # bx=0(0..1)  bx=1(2..3)  bx=2(4..5)  bx=3(6..7)  bx=4(8..9)
        [0,           1,          1,          0,          0],  # rows 0..1 (Ceiling block at cols 2..5)
        [0,           0,          3,          1,          1],  # rows 2..3 (Ray, Bounce*, RedTail, L-Roof)
        [0,           1,          0,          3,          1],  # rows 4..5 (Ray, Blocker, PrismHead, Switch, R-Wall)
    ]

    # 1. Ceiling bounce block (Pal 1): cols 2..5, rows 0..1 (x=16..47, y=0..15)
    blit(canvas, make_turf_rect(32, 16), 16, 0)

    # 2. Low left blocker block (Pal 1): cols 2..3, row 5 (x=16..31, y=40..47)
    blit(canvas, make_turf_rect(16, 8), 16, 40)

    # 3. L-shaped green wall framing the switch (Pal 1):
    #    Roof above switch: cols 6..7, row 3 (x=48..63, y=24..31)
    #    Right wall:        cols 8..9, rows 3..5 (x=64..79, y=24..47)
    l_roof = make_turf_rect(16, 8, border_l=True, border_r=False, border_t=True, border_b=True)
    l_wall = make_turf_rect(16, 24, border_l=True, border_r=True, border_t=True, border_b=True)
    # Seamless internal seam between roof (x=63, y=25..30) and right wall (x=64, y=25..30)
    for y in range(1, 7):
        l_wall[y][0] = 3
    blit(canvas, l_roof, 48, 24)
    blit(canvas, l_wall, 64, 24)

    # 4. Incoming 45-deg cyan/white dotted trajectory (Pal 0): x + y = 44 from (5, 39) up to (27, 17)
    for step in range(0, 22):
        px = 5 + step
        py = 39 - step
        if (step % 3) != 2:
            c = 3 if ((step // 3) % 2 == 0) else 2
            canvas[py][px] = c
            if px + 1 < 28 and (px // 8) == ((px + 1) // 8):
                canvas[py][px + 1] = 2 if c == 3 else 3

    # 5. Ceiling Bounce Starburst + Radiating Bounce Lines (Pal 0) right under ceiling at (x=28, y=16..18)
    star_pts = [
        (28, 16, 3), (27, 16, 2), (29, 16, 2),
        (26, 17, 2), (27, 17, 3), (28, 17, 3), (29, 17, 3), (30, 17, 2),
        (27, 18, 2), (28, 18, 3), (29, 18, 2),
        (28, 19, 2),
    ]
    for sx, sy, sc in star_pts:
        canvas[sy][sx] = sc
    burst_lines = [
        (21, 19, 3), (22, 19, 3), (23, 19, 3),
        (26, 22, 3), (26, 23, 3), (26, 24, 3),
        (29, 21, 3), (29, 22, 3), (29, 23, 3),
    ]
    for bx, by, bc in burst_lines:
        canvas[by][bx] = bc
    # Short outgoing dotted ray from bounce (29, 18) -> (31, 20) aimed straight at arrow tail (32, 22)
    canvas[19][30] = 3
    canvas[20][31] = 2

    # 6. Red-Feathered Arrow Fletching + Brown Wood Shaft angled 45-deg SE (Pal 3):
    #    Lives inside block [4..5, 2..3] (x=32..47, y=16..31).
    #    Axis: local_x = local_y - 6 -> exits cleanly at local x=8..10, y=15 (world x=40..42, y=31).
    tail_16 = parse_block([
        "................",  # y=16 (local 0)
        "................",  # y=17 (local 1)
        "................",  # y=18 (local 2)
        "................",  # y=19 (local 3)
        "................",  # y=20 (local 4)
        "..22............",  # y=21 (local 5)
        ".2322...........",  # y=22 (local 6)
        "221222..........",  # y=23 (local 7)
        ".221312.........",  # y=24 (local 8)
        "..21131.........",  # y=25 (local 9)
        "...21131........",  # y=26 (local 10)
        ".....1131.......",  # y=27 (local 11)
        "......1131......",  # y=28 (local 12)
        ".......1131.....",  # y=29 (local 13)
        "........1131....",  # y=30 (local 14)
        ".........1131...",  # y=31 (local 15) -> exits dead-center at local x=9..12!
    ])
    blit(canvas, tail_16, 32, 16)

    # 7. Gleaming Cyan/White Crystal Prism Arrowhead + Impact Flash (Pal 0):
    #    Lives inside block [4..5, 4..5] (x=32..47, y=32..47).
    #    Base joins shaft seamlessly at local x=9..12, y=0; crystal diamond points 45-deg SE into (15, 7)!
    prism_16 = parse_block([
        ".........1111...",  # y=32 (local 0) -> aligns directly with shaft x=9..12!
        "........123321..",  # y=33 (local 1)
        "........1233321.",  # y=34 (local 2)
        "........12332221",  # y=35 (local 3)
        ".........1223223",  # y=36 (local 4)
        ".........1222333",  # y=37 (local 5)
        "..........123333",  # y=38 (local 6)
        "...........33333",  # y=39 (local 7) -> crystal tip hits switch center-left!
        "..........323333",  # y=40 (local 8) -> radiating white impact sparkburst
        ".........3..3333",  # y=41 (local 9)
        "............3.33",  # y=42 (local 10)
        ".............3..",  # y=43 (local 11)
        "................",  # y=44 (local 12)
        "................",  # y=45 (local 13)
        "................",  # y=46 (local 14)
        "................",  # y=47 (local 15)
    ])
    blit(canvas, prism_16, 32, 32)

    # 8. Glowing 2x2 Switch with Impact Flash on Left Face (Pal 3):
    #    Lives cleanly inside block [6..7, 4..5] (cols 6..7, rows 4..5 -> x=48..63, y=32..47).
    #    Matches tut_drill_switch from build_drill_tutorial_tiles.py!
    sw_16 = parse_block([
        "1222222112222221",
        "2113311221133112",
        "2131131221311312",
        "3313313223133132",
        "3313313223133132",
        "3331131221311312",
        "3333311221133112",
        "3332222112222221",
        "3332222112222221",
        "3333311221133112",
        "3331131221311312",
        "3313313223133132",
        "3313313223133132",
        "2131131221311312",
        "2113311221133112",
        "1222222112222221",
    ])
    blit(canvas, sw_16, 48, 32)

    return canvas, attr_pal


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    canvas, attr_pal = build_canvas()

    # Deduplicate non-empty 8x8 tiles into an ordered table (tile index 0..N-1)
    tile_bytes: list[bytes] = []
    tile_lookup: dict[bytes, int] = {}
    tile_meta: list[dict] = []
    grid_map = [[-1] * 10 for _ in range(6)]
    empty_raw = bytes(16)

    for tr in range(6):
        for tc in range(10):
            sub = [canvas[tr * 8 + y][tc * 8 : tc * 8 + 8] for y in range(8)]
            raw = encode_tile_grid(sub)
            if raw == empty_raw:
                continue
            pal = attr_pal[tr // 2][tc // 2]
            if raw not in tile_lookup:
                idx = len(tile_bytes)
                tile_lookup[raw] = idx
                tile_bytes.append(raw)
                tile_meta.append({"index": idx, "defaultPal": pal, "firstCell": [tc, tr]})
            grid_map[tr][tc] = tile_lookup[raw]

    # Write raw NES 2bpp CHR tile pack
    chr_path = os.path.join(OUT_DIR, "prism_switch_tiles.chr")
    with open(chr_path, "wb") as f:
        for raw in tile_bytes:
            f.write(raw)

    # Group into modular 2x2-attribute-aligned Level Editor element definitions
    def collect_cells(pal_filter, x0=0, y0=0, x1=10, y1=6):
        cells = []
        for tr in range(y0, y1):
            for tc in range(x0, x1):
                if grid_map[tr][tc] >= 0 and attr_pal[tr // 2][tc // 2] == pal_filter:
                    cells.append([tc - x0, tr - y0, grid_map[tr][tc]])
        return cells

    elements = [
        {
            "id": "tut_prism_walls",
            "name": "Tutorial: Prism Bounce Walls",
            "w": 8, "h": 6, "defaultPal": 1, "role": "decor", "parallax": False,
            "originInSign": [2, 0],
            "cells": collect_cells(1, 2, 0, 10, 6),
        },
        {
            "id": "tut_prism_ray",
            "name": "Tutorial: Prism Bounce Ray & Spark",
            "w": 4, "h": 4, "defaultPal": 0, "role": "decor", "parallax": False,
            "originInSign": [0, 2],
            "cells": collect_cells(0, 0, 2, 4, 6),
        },
        {
            "id": "tut_prism_tail",
            "name": "Tutorial: Prism Arrow Tail (SE)",
            "w": 2, "h": 2, "defaultPal": 3, "role": "decor", "parallax": False,
            "originInSign": [4, 2],
            "cells": collect_cells(3, 4, 2, 6, 4),
        },
        {
            "id": "tut_prism_head",
            "name": "Tutorial: Prism Crystal Tip (SE)",
            "w": 2, "h": 2, "defaultPal": 0, "role": "decor", "parallax": False,
            "originInSign": [4, 4],
            "cells": collect_cells(0, 4, 4, 6, 6),
        },
        {
            "id": "tut_prism_switch",
            "name": "Tutorial: Prism Switch Hit",
            "w": 2, "h": 2, "defaultPal": 3, "role": "decor", "parallax": False,
            "originInSign": [6, 4],
            "cells": collect_cells(3, 6, 4, 8, 6),
        },
    ]

    layout_path = os.path.join(OUT_DIR, "prism_switch_layout.json")
    with open(layout_path, "w", encoding="utf-8") as f:
        json.dump({
            "widthTiles": 10,
            "heightTiles": 6,
            "uniqueTileCount": len(tile_bytes),
            "attrPalettes": attr_pal,
            "tileMap": grid_map,
            "tiles": tile_meta,
            "elements": elements,
            "notes": "Tile indices are 0-based relative to prism_switch_tiles.chr; add target bank base offset when importing into a tileset.",
        }, f, indent=2)

    # Render NES-accurate 6x preview PNG (shows exact 2x2 NES attribute rendering!)
    pad = 8
    im = Image.new("RGB", (80 + pad * 2, 48 + pad * 2), SKY_RGB)
    px = im.load()
    for tr in range(6):
        for tc in range(10):
            pal = PREVIEW_PALS[attr_pal[tr // 2][tc // 2]]
            for y in range(8):
                for x in range(8):
                    v = canvas[tr * 8 + y][tc * 8 + x]
                    if v:
                        px[pad + tc * 8 + x, pad + tr * 8 + y] = pal[v]
    prev_path = os.path.join(OUT_DIR, "preview.png")
    im.resize((im.width * 6, im.height * 6), Image.NEAREST).save(prev_path)

    # Render labeled unique tile sheet (8 tiles per row)
    cols_s = 8
    rows_s = (len(tile_bytes) + cols_s - 1) // cols_s
    cell = 12
    sh = Image.new("RGB", (cols_s * cell + 4, rows_s * cell + 4), (20, 24, 40))
    spx = sh.load()
    for idx, raw in enumerate(tile_bytes):
        pal = PREVIEW_PALS[tile_meta[idx]["defaultPal"]]
        ox = 4 + (idx % cols_s) * cell
        oy = 4 + (idx // cols_s) * cell
        for y in range(8):
            b0, b1 = raw[y], raw[8 + y]
            for x in range(8):
                v = ((b0 >> (7 - x)) & 1) | (((b1 >> (7 - x)) & 1) << 1)
                spx[ox + x, oy + y] = pal[v]
    sheet_path = os.path.join(OUT_DIR, "tiles_sheet.png")
    sh.resize((sh.width * 5, sh.height * 5), Image.NEAREST).save(sheet_path)

    print(f"Prepared {len(tile_bytes)} unique 8x8 NES 2bpp tiles in {OUT_DIR}")


if __name__ == "__main__":
    main()
