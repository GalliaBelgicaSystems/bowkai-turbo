#!/usr/bin/env python3
"""Build 17 crisp 8x8 NES 2bpp background tutorial tiles (COL_EMPTY decor, Bank 59 japan_simple_spider,
Stage 3 Z1 Tsuchigumo Spider Boss) for the Wall Jump tutorial:
  - tut_walljump_arrows (4x4, Pal 0, transparent sky): 9 tiles at 0xCB..0xD2 & 0x3F
  - tut_walljump_wall   (2x2, Pal 1, Kirby jade-mint speckled wall decor): 4 tiles at 0xBA, 0xBB, 0xBC, 0xC2
    (copied verbatim from Bank 58 0xD5, 0xD6, 0xF0, 0xD7)
  - btn_a_press         (2x2, Pal 3, A-button press prompt): 4 tiles at 0xC3, 0xC4, 0x3D, 0x3E
    (copied verbatim from Bank 58 0xFD, 0xFE, 0xFF, 0x5B)

Reclaims only unused decor slots in Stage 3 Z1 (fuji_peak, alpine_chain, mountain_waterfall,
village_pagoda, village_shrine, village_huts), keeping ALL 12 spiderweb pieces, cherry trees,
torii, clouds, sea, forest, slopes, and gameplay tiles 100% untouched.
Bank 58 (japan_simple, Stages 1 & 2) is NOT modified!
"""

import json
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
JS_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_simple.chr")
SPIDER_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_simple_spider.chr")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")
SRC_BANK_IDX = 58
BANK_IDX = 59

# Bank 59 (japan_simple_spider) slot map for the 9 non-empty tiles of the 4x4 arrow/impact canvas
CELL_SLOTS = {
    (0, 0): 0xCB,
    (1, 0): 0xCC,
    (2, 0): 0xCD,
    (3, 0): 0xCE,
    (2, 1): 0xCF,
    (3, 1): 0xD0,
    (1, 2): 0xD1,
    (2, 2): 0xD2,
    (0, 3): 0x3F,
}

# Bank 58 -> Bank 59 tile copies for tut_walljump_wall (Pal 1) and btn_a_press (Pal 3)
WALL_COPY = [(0xD5, 0xBA), (0xD6, 0xBB), (0xF0, 0xBC), (0xD7, 0xC2)]
BTNA_COPY = [(0xFD, 0xC3), (0xFE, 0xC4), (0xFF, 0x3D), (0x5B, 0x3E)]

RECLAIMED_SPIDER_ELS = {
    "fuji_peak",
    "alpine_chain",
    "mountain_waterfall",
    "village_pagoda",
    "village_shrine",
    "village_huts",
}

# 32x32 (4x4 tiles) Wall-Jump Arrows + Wall-Kick Impact Starburst
# Pal 0: '.' = 0 (transparent sky), '1' = 0x01 dark navy crisp shadow,
#        '2' = 0x2C bright cyan starburst rays, '3' = 0x30 pure white arrows/dots/core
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


def build_arrow_tiles() -> dict[int, bytes]:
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


def build_all_tiles(src_b58: bytes | bytearray) -> dict[int, bytes]:
    tiles = build_arrow_tiles()
    for src_id, dst_id in WALL_COPY + BTNA_COPY:
        tiles[dst_id] = bytes(src_b58[src_id * 16 : (src_id + 1) * 16])
    return tiles


def patch_chr_bytes(chr_mut: bytearray) -> None:
    src_base = SRC_BANK_IDX * 4096
    src_b58 = chr_mut[src_base : src_base + 4096]
    tiles = build_all_tiles(src_b58)
    dst_base = BANK_IDX * 4096
    for tid, raw in tiles.items():
        chr_mut[dst_base + tid * 16 : dst_base + (tid + 1) * 16] = raw


def update_custom_tilesets_json() -> None:
    with open(CT_JSON, "r", encoding="utf-8") as f:
        doc = json.load(f)

    # Ensure Wall Jump tutorial is NOT in japan_simple (Bank 58, Stages 1 & 2)
    ts58 = next((t for t in doc.get("tilesets", []) if t.get("id") == "japan_simple"), None)
    if ts58 is not None:
        els58 = [e for e in ts58.get("elements", []) if e.get("id") not in ("tut_walljump_arrows", "tut_walljump_wall")]
        ts58["elements"] = els58
        ts58["assignedCount"] = len(els58)
        ts58["uniqueTilesUsed"] = len({c[2] for e in els58 for c in e.get("cells", [])})

    # Register in japan_simple_spider (Bank 59, Stage 3 Z1 Spider Boss)
    ts59 = next((t for t in doc.get("tilesets", []) if t.get("id") == "japan_simple_spider"), None)
    assert ts59 is not None, "japan_simple_spider missing"

    new_els = [
        {
            "id": "btn_a_press",
            "name": "button A press",
            "w": 2,
            "h": 2,
            "defaultPal": 3,
            "role": "decor",
            "parallax": False,
            "coreTarget": None,
            "cells": [[0, 0, 0xC3], [1, 0, 0xC4], [0, 1, 0x3D], [1, 1, 0x3E]],
        },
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
            "cells": [[0, 0, 0xBA], [1, 0, 0xBB], [0, 1, 0xBC], [1, 1, 0xC2]],
        },
    ]

    els59 = [e for e in ts59.get("elements", []) if e.get("id") not in RECLAIMED_SPIDER_ELS]
    by_id = {e.get("id"): i for i, e in enumerate(els59)}
    for ne in new_els:
        if ne["id"] in by_id:
            els59[by_id[ne["id"]]] = ne
        else:
            els59.append(ne)
    ts59["elements"] = els59
    ts59["assignedCount"] = len(els59)
    ts59["uniqueTilesUsed"] = len({c[2] for e in els59 for c in e.get("cells", [])})

    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
    print(f"Updated {CT_JSON}: moved Wall Jump tutorial (+ button A press) into japan_simple_spider (Bank 59)")


def main() -> None:
    with open(JS_CHR, "rb") as f:
        src_b58 = f.read()
    tiles = build_all_tiles(src_b58)

    with open(SPIDER_CHR, "rb") as f:
        bank = bytearray(f.read())
    for tid, raw in tiles.items():
        bank[tid * 16 : (tid + 1) * 16] = raw
    with open(SPIDER_CHR, "wb") as f:
        f.write(bank)

    with open(TILES_CHR, "rb") as f:
        full_chr = bytearray(f.read())
    patch_chr_bytes(full_chr)
    with open(TILES_CHR, "wb") as f:
        f.write(full_chr)
    print(f"Patched {len(tiles)} Wall Jump + A-Button tiles into {SPIDER_CHR} and Bank {BANK_IDX} of {TILES_CHR}")

    update_custom_tilesets_json()


if __name__ == "__main__":
    main()
