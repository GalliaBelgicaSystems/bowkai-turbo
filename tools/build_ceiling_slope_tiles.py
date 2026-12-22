#!/usr/bin/env python3
"""Build 90-deg rotated ceiling slope tiles (0x19 fill, 0x1A ceiling '/', 0x1B ceiling '\\')
from each custom biome's 0x8D ('/') and 0x8E ('\\') floor slope tiles, patch all 5 custom
Adventure biome CHR banks (51, 52, 53, 58, 59) + assets/tiles.chr, and register
ceiling_slope_l (◤) and ceiling_slope_r (◥) 2x2 elements in assets/custom_tilesets.json.

All three slots (0x19, 0x1A, 0x1B) are COL_SOLID=4 in adv_col_lut, so:
  - Player & normal arrows collide cleanly as solid ceiling slopes (never snapping up like floor ramps).
  - Prism Arrows (ARR_LASER) reflect at exact 90-degree angles in adv_prism_slope_b9() (BANK9)
    for all 4 slope orientations: upward_slope (◢), downward_slope (◣), ceiling_slope_l (◤), ceiling_slope_r (◥).
"""

import json
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
CT_DIR = os.path.join(REPO_ROOT, "assets", "custom_tilesets")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")

CUSTOM_BANKS = [
    (51, "japan_ice_biome.chr", "japan_ice_biome"),
    (52, "japan_hell_biome.chr", "japan_hell_biome"),
    (53, "japan_paradise_biome.chr", "japan_paradise_biome"),
    (58, "japan_simple.chr", "japan_simple"),
    (59, "japan_simple_spider.chr", "japan_simple_spider"),
]

TILE_CEIL_FILL = 0x19
TILE_CEIL_SLOPE_L = 0x1A  # ◤ top-left filled, diagonal '/'
TILE_CEIL_SLOPE_R = 0x1B  # ◥ top-right filled, diagonal '\'


def decode_tile(raw: bytes) -> list[list[int]]:
    return [
        [((raw[y] >> (7 - x)) & 1) | (((raw[y + 8] >> (7 - x)) & 1) << 1) for x in range(8)]
        for y in range(8)
    ]


def encode_tile(grid: list[list[int]]) -> bytes:
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y in range(8):
        b0 = b1 = 0
        for x in range(8):
            v = grid[y][x]
            bit = 7 - x
            if v & 1:
                b0 |= 1 << bit
            if v & 2:
                b1 |= 1 << bit
        p0[y] = b0
        p1[y] = b1
    return bytes(p0) + bytes(p1)


def rot180(grid: list[list[int]]) -> list[list[int]]:
    return [[grid[7 - y][7 - x] for x in range(8)] for y in range(8)]


def build_bank_ceiling_tiles(bank_data: bytes, bank_id: int) -> dict[int, bytes]:
    g8d = decode_tile(bank_data[0x8D * 16 : 0x8E * 16])
    g8e = decode_tile(bank_data[0x8E * 16 : 0x8F * 16])
    ceil_l = rot180(g8d)  # ◤ (/)
    ceil_r = rot180(g8e)  # ◥ (\)

    # Interior fill color for corner notch cleanup (Ice 0x8D has 3 transparent corner pixels at BR)
    fill_val = 2 if bank_id == 51 else 1
    for y in range(8):
        for x in range(8):
            if x + y <= 1 and ceil_l[y][x] == 0:
                ceil_l[y][x] = fill_val
            if (7 - x) + y <= 1 and ceil_r[y][x] == 0:
                ceil_r[y][x] = fill_val

    if bank_id == 51:
        # Solid glacial teal crystal fill matching Ice blocks & slope interior
        fill = [[2] * 8 for _ in range(8)]
        fill[2][2] = 3
        fill[5][5] = 3
        fill[1][6] = 3
    elif bank_id in (58, 59):
        # Match solid earth interior used by upward_slope / downward_slope in Simple/Spider
        fill = decode_tile(bank_data[0x60 * 16 : 0x61 * 16])
    else:
        # Hell (52) / Paradise (53): use 0x66 interior solid fill
        fill = decode_tile(bank_data[0x66 * 16 : 0x67 * 16])

    return {
        TILE_CEIL_FILL: encode_tile(fill),
        TILE_CEIL_SLOPE_L: encode_tile(ceil_l),
        TILE_CEIL_SLOPE_R: encode_tile(ceil_r),
    }


def patch_chr_bytes(chr_mut: bytearray) -> None:
    for bank, _fname, _tid in CUSTOM_BANKS:
        base = bank * 4096
        bank_slice = bytes(chr_mut[base : base + 4096])
        tiles = build_bank_ceiling_tiles(bank_slice, bank)
        for tid, raw in tiles.items():
            chr_mut[base + tid * 16 : base + (tid + 1) * 16] = raw


def update_custom_tilesets_json() -> None:
    with open(CT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    target_ids = {tid for _, _, tid in CUSTOM_BANKS}
    for ts in data.get("tilesets", []):
        if ts.get("id") not in target_ids:
            continue
        elems = [e for e in ts.get("elements", []) if e.get("id") not in ("ceiling_slope_l", "ceiling_slope_r")]
        dn_idx = next((i for i, e in enumerate(elems) if e.get("id") == "downward_slope"), len(elems) - 1)
        is_simple = ts.get("id") in ("japan_simple", "japan_simple_spider")
        new_els = [
            {
                "id": "ceiling_slope_l",
                "name": "Turf Ceil Slope /" if is_simple else "ceiling slope /",
                "w": 2,
                "h": 2,
                "defaultPal": 1,
                "role": "slope_l",
                "parallax": False,
                "coreTarget": None,
                "cells": [[0, 0, TILE_CEIL_FILL], [1, 0, TILE_CEIL_SLOPE_L], [0, 1, TILE_CEIL_SLOPE_L]],
            },
            {
                "id": "ceiling_slope_r",
                "name": "Turf Ceil Slope \\" if is_simple else "ceiling slope \\",
                "w": 2,
                "h": 2,
                "defaultPal": 1,
                "role": "slope_r",
                "parallax": False,
                "coreTarget": None,
                "cells": [[0, 0, TILE_CEIL_SLOPE_R], [1, 0, TILE_CEIL_FILL], [1, 1, TILE_CEIL_SLOPE_R]],
            },
        ]
        elems[dn_idx + 1 : dn_idx + 1] = new_els
        ts["elements"] = elems

    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def main() -> None:
    # 1. Patch individual custom tileset .chr files
    for bank, fname, _tid in CUSTOM_BANKS:
        path = os.path.join(CT_DIR, fname)
        if os.path.exists(path):
            with open(path, "rb") as f:
                data = bytearray(f.read())
            tiles = build_bank_ceiling_tiles(bytes(data), bank)
            for tid, raw in tiles.items():
                data[tid * 16 : (tid + 1) * 16] = raw
            with open(path, "wb") as f:
                f.write(data)

    # 2. Patch assets/tiles.chr
    with open(TILES_CHR, "rb") as f:
        full_chr = bytearray(f.read())
    patch_chr_bytes(full_chr)
    with open(TILES_CHR, "wb") as f:
        f.write(full_chr)

    # 3. Register ceiling_slope_l and ceiling_slope_r in assets/custom_tilesets.json
    update_custom_tilesets_json()
    print(f"Patched Ceiling Slopes (0x19/0x1A/0x1B) into banks {[b for b, _, _ in CUSTOM_BANKS]}, {TILES_CHR}, & {CT_JSON}")


if __name__ == "__main__":
    main()
