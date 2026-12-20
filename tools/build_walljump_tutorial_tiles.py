#!/usr/bin/env python3
"""Build 9 crisp 8x8 NES 2bpp background tutorial tiles (COL_EMPTY decor, Bank 58 japan_simple)
showing a Wall Jump trajectory (incoming NE dotted jump arrow -> wall kick starburst flash ->
rebound dashed left arrow) + modular 2x2 Kirby Jade-Mint speckled wall block (reusing existing
COL_EMPTY turf decor tiles 0xD5/0xD6/0xF0/0xD7), matching the user's Telegram reference with
transparent sky (color 0) and 100% real NES 2C02 2x2 attribute compliance!

Tile allocation in Bank 58 (9 unused COL_EMPTY slots: 0x40, 0x5C..0x5F, 0xEA..0xED):
  Pal 0 [0x12 sky, 0x01 dark navy, 0x2C bright cyan, 0x30 pure white]:
    0x5C  (0,0) Rebound left arrowhead (<-) + upper shaft
    0x5D  (1,0) Upper rebound dashed line
    0x5E  (2,0) Upper rebound dash approaching impact
    0x5F  (3,0) Upward diagonal kick sparks + top of starburst rays
    0xEA  (2,1) Converging rebound dash + incoming upper-right dot
    0xEB  (3,1) Bright white + cyan starburst wall-kick impact flash (flush right edge)
    0xEC  (1,2) Incoming mid diagonal dotted jump arc
    0xED  (2,2) Incoming upper-mid diagonal jump dot
    0x40  (0,3) Incoming bottom-left NE jump arrow (ne) + start dots

  Pal 1 [0x12 sky, 0x01 dark navy, 0x0A dark pine dots, 0x2B jade-mint turf] (0 new slots!):
    Reuses 0xD5 (TL), 0xD6 (TR), 0xF0 (BL), 0xD7 (BR) for tut_walljump_wall (2x2).
"""

import json
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
JS_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_simple.chr")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")
BANK_IDX = 58

# Exact Bank 58 (japan_simple) slot map for the 9 non-empty tiles of the 4x4 arrow/impact canvas
CELL_SLOTS = {
    (0, 0): 0x5C,
    (1, 0): 0x5D,
    (2, 0): 0x5E,
    (3, 0): 0x5F,
    (2, 1): 0xEA,
    (3, 1): 0xEB,
    (1, 2): 0xEC,
    (2, 2): 0xED,
    (0, 3): 0x40,
}

# Cleanly aligned 32x32 grid ensuring ONLY the 9 CELL_SLOTS tiles have non-zero pixels!
# Starburst core centered at y=6..10 (dead-center on the adjacent 16x16 wall block y=0..15!)
ARROWS_32X32 = [
    #01234567|89012345|67890123|45678901
    "....3....................3......",  # 00  <- top barb + upward kick spark 1
    "...33.....................3.....",  # 01  <- barb + spark 2
    "..333333..333..............3....",  # 02  <- shaft + dash 1 + spark 3
    ".33333331.111..333..........2..2",  # 03  <- tip + dash 2 + burst top rays
    "..331111.......111..333....22.22",  # 04  <- lower barb + dash 3 + burst upper
    "...331..............111....22232",  # 05  <- barb shadow + burst upper-core
    "....31...................2223333",  # 06  rebound + burst white core (dead-center!)
    "......................33.2233333",  # 07  rebound entry + bright white core
    "......................11.2233333",  # 08  bright white impact core
    "..........................223333",  # 09  impact core
    "......................33.2223333",  # 10  incoming entry + burst core
    "......................11...22232",  # 11  burst lower-core
    "...................33......22.22",  # 12  incoming dash 5 + burst lower rays
    "...................11.......2..2",  # 13  burst bottom rays
    "................................",  # 14
    "................................",  # 15
    "................33..............",  # 16  (2,2) incoming dash 4
    "................11..............",  # 17  (2,2)
    "................................",  # 18
    "............33..................",  # 19  (1,2) incoming dash 3
    "............11..................",  # 20  (1,2)
    ".........33.....................",  # 21  (1,2) incoming dash 2
    ".........11.....................",  # 22  (1,2)
    "................................",  # 23
    "......33........................",  # 24  (0,3) incoming dash 1 right out of NE arrow
    "..333.11........................",  # 25  (0,3) NE arrowhead top
    "...33...........................",  # 26  (0,3) NE arrowhead
    "..333...........................",  # 27  (0,3) NE diagonal shaft
    ".33.1...........................",  # 28  (0,3) NE tail
    ".11.............................",  # 29  (0,3) tail shadow
    "................................",  # 30
    "................................",  # 31
]
ARROWS_32X32 = [r.strip() for r in ARROWS_32X32]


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


def build_tiles() -> dict[int, bytes]:
    assert len(ARROWS_32X32) == 32
    for i, r in enumerate(ARROWS_32X32):
        assert len(r) == 32, f"Row {i} len {len(r)} != 32"
    tiles: dict[int, bytes] = {}
    for ty in range(4):
        for tx in range(4):
            sub = [ARROWS_32X32[ty * 8 + y][tx * 8 : (tx + 1) * 8] for y in range(8)]
            has_px = any(ch != "." for row in sub for ch in row)
            if has_px:
                assert (tx, ty) in CELL_SLOTS, f"Unexpected non-empty tile at ({tx},{ty})!"
                tiles[CELL_SLOTS[(tx, ty)]] = parse_tile(sub)
            else:
                assert (tx, ty) not in CELL_SLOTS, f"Expected non-empty tile at ({tx},{ty})!"
    return tiles


def patch_chr_bytes(chr_mut: bytearray) -> None:
    tiles = build_tiles()
    base = BANK_IDX * 4096
    for tid, raw in tiles.items():
        chr_mut[base + tid * 16 : base + (tid + 1) * 16] = raw


def update_custom_tilesets_json() -> None:
    with open(CT_JSON, "r", encoding="utf-8") as f:
        doc = json.load(f)
    ts = next((t for t in doc.get("tilesets", []) if t.get("id") == "japan_simple"), None)
    assert ts is not None, "japan_simple missing"

    new_els = [
        {
            "id": "tut_walljump_arrows",
            "name": "Tutorial: Wall Jump Arrows",
            "w": 4,
            "h": 4,
            "defaultPal": 0,
            "role": "decor",
            "parallax": False,
            "coreTarget": None,
            "cells": [[tx, ty, tid] for (tx, ty), tid in sorted(CELL_SLOTS.items(), key=lambda kv: (kv[0][1], kv[0][0]))],
        },
        {
            "id": "tut_walljump_wall",
            "name": "Tutorial: Wall Jump Block",
            "w": 2,
            "h": 2,
            "defaultPal": 1,
            "role": "decor",
            "parallax": False,
            "coreTarget": None,
            "cells": [[0, 0, 0xD5], [1, 0, 0xD6], [0, 1, 0xF0], [1, 1, 0xD7]],
        },
    ]

    els = ts.get("elements", [])
    by_id = {e.get("id"): i for i, e in enumerate(els)}
    for ne in new_els:
        if ne["id"] in by_id:
            els[by_id[ne["id"]]] = ne
        else:
            els.append(ne)
    ts["assignedCount"] = len(els)
    ts["uniqueTilesUsed"] = len({c[2] for e in els for c in e.get("cells", [])})

    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
    print(f"Updated {CT_JSON} with 2 Wall Jump Tutorial elements in japan_simple")


def save_preview(out_path: str) -> None:
    from PIL import Image
    tiles = build_tiles()
    with open(JS_CHR, "rb") as f:
        bank = bytearray(f.read())
    for tid, raw in tiles.items():
        bank[tid * 16 : (tid + 1) * 16] = raw

    # Bank 58 NES RGB palettes
    PALS = {
        0: [(28, 84, 216), (0, 30, 116), (60, 232, 236), (236, 238, 236)],  # 12, 01, 2C, 30
        1: [(28, 84, 216), (0, 30, 116), (0, 88, 0),     (88, 248, 152)],   # 12, 01, 0A, 2B
        3: [(28, 84, 216), (136, 72, 0), (236, 88, 60),  (248, 216, 184)],  # 12, 17, 26, 36
    }

    def decode_tile(tid):
        raw = bank[tid * 16 : (tid + 1) * 16]
        out = []
        for y in range(8):
            b0, b1 = raw[y], raw[y + 8]
            row = []
            for x in range(8):
                bit = 7 - x
                row.append(((b0 >> bit) & 1) | (((b1 >> bit) & 1) << 1))
            out.append(row)
        return out

    # Preview 8x6 tiles (64x48 px): tut_walljump_arrows at (1,1) + tut_walljump_wall at (5,1)
    W, H, S = 8 * 8, 6 * 8, 6
    im = Image.new("RGB", (W * S, H * S), PALS[0][0])
    px = im.load()

    def blit(tc, tr, tid, pal):
        g = decode_tile(tid)
        for y in range(8):
            for x in range(8):
                col = PALS[pal][g[y][x]]
                for dy in range(S):
                    for dx in range(S):
                        px[(tc * 8 + x) * S + dx, (tr * 8 + y) * S + dy] = col

    for (tx, ty), tid in CELL_SLOTS.items():
        blit(1 + tx, 1 + ty, tid, 0)
    for tx, ty, tid in ((0, 0, 0xD5), (1, 0, 0xD6), (0, 1, 0xF0), (1, 1, 0xD7)):
        blit(5 + tx, 1 + ty, tid, 1)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im.save(out_path)
    print(f"Saved preview to {out_path}")


def main() -> None:
    tiles = build_tiles()
    with open(JS_CHR, "rb") as f:
        bank = bytearray(f.read())
    for tid, raw in tiles.items():
        bank[tid * 16 : (tid + 1) * 16] = raw
    with open(JS_CHR, "wb") as f:
        f.write(bank)

    with open(TILES_CHR, "rb") as f:
        full_chr = bytearray(f.read())
    patch_chr_bytes(full_chr)
    with open(TILES_CHR, "wb") as f:
        f.write(full_chr)
    print(f"Patched {len(tiles)} Wall Jump Tutorial tiles into {JS_CHR} and Bank {BANK_IDX} of {TILES_CHR}")

    update_custom_tilesets_json()


if __name__ == "__main__":
    main()
