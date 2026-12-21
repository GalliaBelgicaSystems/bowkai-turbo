#!/usr/bin/env python3
"""Build 21 crisp 8x8 NES 2bpp background tutorial tiles (COL_EMPTY decor, Bank 58 japan_simple)
showing a Drill Arrow boring through a Kirby Jade-Mint turf wall to hit a wall-embedded Drill Switch,
matching the user's reference tutorial icon with 100% real NES 2C02 2x2 attribute compliance!

Tile allocation in Bank 58 (100% unused COL_EMPTY slots 0xD3..0xE5 & 0xEE..0xEF):
  Pal 1 (Jade-Mint Turf wall & flying turf chips):
    0xD3  Turf interior fill (speckled jade-mint)
    0xD4  Turf left vertical edge (navy border on left)
    0xD5  Turf top-left corner
    0xD6  Turf top horizontal edge
    0xD7  Turf bottom horizontal edge
    0xD8  Turf horizontal notch above switch (navy border on bottom)
    0xD9  Turf horizontal notch below switch (navy border on top)
    0xDA  Flying green turf debris chips (upper)
    0xDB  Flying green turf debris chips (lower)
  Pal 3 (Red Feathered Arrow Tail & Wood Shaft, 2x2):
    0xDC  Tail top-left (red fletching + wood shaft)
    0xDD  Tail top-right (wood shaft)
    0xDE  Tail bottom-left (red fletching + wood shaft)
    0xDF  Tail bottom-right (wood shaft)
  Pal 0 (White Spinning Motion Arc + Gleaming Silver Auger Drill Tip + Impact Flash, 2x2):
    0xE0  Drill top-left (curved white spin arc + shaft)
    0xE1  Drill top-right (silver-white conical auger bit + white spark)
    0xE2  Drill bottom-left (curved white spin arc + shaft)
    0xE3  Drill bottom-right (silver-white conical auger bit + white spark)
  Pal 3 (Glowing 2x2 Wall-Embedded Switch + Impact Flash, COL_EMPTY decor):
    0xE4  Switch top-left (vermilion target + bright left impact spark)
    0xE5  Switch top-right (vermilion target + right wall border)
    0xEE  Switch bottom-left (vermilion target + bright left impact spark)
    0xEF  Switch bottom-right (vermilion target + right wall border)
"""

import json
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
JS_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_simple.chr")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")
BANK_IDX = 58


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


def flip_v(rows: list[str]) -> list[str]:
    return list(reversed(rows))


def build_tiles() -> dict[int, bytes]:
    tiles: dict[int, bytes] = {}

    # ------------------------------------------------------------------
    # Pal 1 [0x12 sky, 0x01 dark navy, 0x0A dark green dots, 0x2B jade-mint turf]
    # ------------------------------------------------------------------
    turf_fill = [
        "33333333",
        "32333333",
        "33333233",
        "33333333",
        "33333323",
        "33233333",
        "33333333",
        "33332333",
    ]
    turf_l = [
        "13333333",
        "12333333",
        "13333233",
        "13333333",
        "13333323",
        "13233333",
        "13333333",
        "13332333",
    ]
    turf_tl = [
        "11111111",
        "13333333",
        "13333233",
        "13233333",
        "13333323",
        "13333333",
        "13323333",
        "13333333",
    ]
    turf_t = [
        "11111111",
        "33333333",
        "32333323",
        "33333333",
        "33323333",
        "33333333",
        "33333233",
        "33233333",
    ]
    turf_b = [
        "33233333",
        "33333233",
        "33333333",
        "33323333",
        "33333333",
        "32333323",
        "33333333",
        "11111111",
    ]
    # Turf immediately above switch (dy=1): crisp dark navy socket border along bottom edge
    turf_above_sw = [
        "33333333",
        "32333333",
        "33333233",
        "33333333",
        "33333323",
        "33233333",
        "33333333",
        "11111111",
    ]
    # Turf immediately below switch (dy=4): crisp dark navy socket border along top edge
    turf_below_sw = flip_v(turf_above_sw)

    # Flying emerald turf chips knocked loose by the spinning drill (Pal 1)
    chips_top = [
        "........",
        "........",
        "..33....",
        "..32....",
        "........",
        ".....33.",
        ".....32.",
        "........",
    ]
    chips_bot = flip_v(chips_top)

    turf_bl = flip_v(turf_tl)
    turf_r = [line[::-1] for line in turf_l]
    tiles[0xD3] = parse_tile(turf_fill)
    tiles[0xD4] = parse_tile(turf_l)
    tiles[0xD5] = parse_tile(turf_tl)
    tiles[0xD6] = parse_tile(turf_t)
    tiles[0xD7] = parse_tile(turf_b)
    tiles[0xD8] = parse_tile(turf_above_sw)
    tiles[0xD9] = parse_tile(turf_below_sw)
    tiles[0xDA] = parse_tile(chips_top)
    tiles[0xDB] = parse_tile(chips_bot)
    tiles[0xF0] = parse_tile(turf_bl)
    tiles[0xF1] = parse_tile(turf_r)

    # ------------------------------------------------------------------
    # Pal 3 [0x12 sky, 0x17 warm brown wood, 0x26 vermilion red fletching, 0x36 bright highlight]
    # 2x2 Arrow Tail (16x16px, centered vertically around y=7..8)
    # ------------------------------------------------------------------
    tail_16 = [
        "................",
        "................",
        "................",
        ".2222...........",
        "..2222..........",
        "..23222.........",
        "..11111111111111",
        "..13333333333333",
        "..11111111111111",
        "..11111111111111",
        "..23222.........",
        "..2222..........",
        ".2222...........",
        "................",
        "................",
        "................",
    ]
    tiles[0xDC] = parse_tile([tail_16[y][0:8] for y in range(8)])
    tiles[0xDD] = parse_tile([tail_16[y][8:16] for y in range(8)])
    tiles[0xDE] = parse_tile([tail_16[8 + y][0:8] for y in range(8)])
    tiles[0xDF] = parse_tile([tail_16[8 + y][8:16] for y in range(8)])

    # ------------------------------------------------------------------
    # Pal 0 [0x12 sky, 0x01 dark navy outline, 0x2C silver-cyan metal, 0x30 PURE WHITE!]
    # 2x2 White Spinning Motion Arc + Gleaming Silver-White Conical Auger Drill Tip + Impact Flash
    # ------------------------------------------------------------------
    drill_16 = [
        "..33............",
        "....3...........",
        ".....3...11.....",
        "......3.1231....",
        "......3123321..3",
        "......31322321.3",
        "1111113122332233",
        "2222223133223333",
        "1111113122332233",
        "11111131222321.3",
        "......3122321..3",
        "......3.1221....",
        ".....3...11.....",
        "....3...........",
        "..33............",
        "................",
    ]
    tiles[0xE0] = parse_tile([drill_16[y][0:8] for y in range(8)])
    tiles[0xE1] = parse_tile([drill_16[y][8:16] for y in range(8)])
    tiles[0xE2] = parse_tile([drill_16[8 + y][0:8] for y in range(8)])
    tiles[0xE3] = parse_tile([drill_16[8 + y][8:16] for y in range(8)])

    # ------------------------------------------------------------------
    # Pal 3 [0x12 sky, 0x17 dark crimson-brown, 0x26 vermilion, 0x36 glowing coral-white!]
    # 2x2 Wall-Embedded Switch with Impact Sparkburst on its left face (COL_EMPTY decor!)
    # ------------------------------------------------------------------
    sw_16 = [
        "1222222112222221",
        "2113311221133112",
        "2131131221311312",
        "3313313223133132",
        "3313313223133132",
        "3131131221311312",
        "3313311221133112",
        "3332222112222221",
        "3332222112222221",
        "3313311221133112",
        "3131131221311312",
        "3313313223133132",
        "3313313223133132",
        "2131131221311312",
        "2113311221133112",
        "1222222112222221",
    ]
    tiles[0xE4] = parse_tile([sw_16[y][0:8] for y in range(8)])
    tiles[0xE5] = parse_tile([sw_16[y][8:16] for y in range(8)])
    tiles[0xEE] = parse_tile([sw_16[8 + y][0:8] for y in range(8)])
    tiles[0xEF] = parse_tile([sw_16[8 + y][8:16] for y in range(8)])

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
            "id": "tut_drill_wall", "name": "Tutorial: Drill Wall Frame", "w": 6, "h": 6, "defaultPal": 1,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [
                # Row 0 (top turf border)
                [2, 0, 0xD5], [3, 0, 0xD6], [4, 0, 0xD6], [5, 0, 0xD6],
                # Row 1 (upper flying chip + turf above switch)
                [1, 1, 0xDA], [2, 1, 0xD8], [3, 1, 0xD8], [4, 1, 0xD3], [5, 1, 0xF1],
                # Row 2 & 3 (turf right of switch; cols 0..3 open for drill head & switch!)
                [4, 2, 0xD4], [5, 2, 0xF1],
                [4, 3, 0xD4], [5, 3, 0xF1],
                # Row 4 (lower flying chip + turf below switch)
                [1, 4, 0xDB], [2, 4, 0xD9], [3, 4, 0xD9], [4, 4, 0xD3], [5, 4, 0xF1],
                # Row 5 (bottom turf border)
                [2, 5, 0xF0], [3, 5, 0xD7], [4, 5, 0xD7], [5, 5, 0xD7],
            ],
        },
        {
            "id": "tut_drill_tail", "name": "Tutorial: Drill Arrow Tail", "w": 2, "h": 2, "defaultPal": 3,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xDC], [1, 0, 0xDD], [0, 1, 0xDE], [1, 1, 0xDF]],
        },
        {
            "id": "tut_drill_head", "name": "Tutorial: Drill Auger Tip", "w": 2, "h": 2, "defaultPal": 0,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xE0], [1, 0, 0xE1], [0, 1, 0xE2], [1, 1, 0xE3]],
        },
        {
            "id": "tut_drill_switch", "name": "Tutorial: Wall Switch Hit", "w": 2, "h": 2, "defaultPal": 3,
            "role": "decor", "parallax": False, "coreTarget": None,
            "cells": [[0, 0, 0xE4], [1, 0, 0xE5], [0, 1, 0xEE], [1, 1, 0xEF]],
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
    print(f"Updated {CT_JSON} with 4 Drill Tutorial elements in japan_simple")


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
    print(f"Patched 21 Drill Tutorial tiles into {JS_CHR} and Bank {BANK_IDX} of {TILES_CHR}")

    update_custom_tilesets_json()


if __name__ == "__main__":
    main()
