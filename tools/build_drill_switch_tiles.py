#!/usr/bin/env python3
"""Build 5 crisp 8x8 NES 2bpp tiles for Drill/Prism Switches & Timed/Locked Shrine Doors
and patch them into all 5 custom Adventure biome CHR banks (51, 52, 53, 58, 59):

  0x10  TILE_TIMED_DOOR    5-second Timed Barrier Gate (COL_SOLID=4, opened by Drill Switch in combo mode)
  0x16  TILE_PRISM_SW      Unactivated Prism Crystal Switch (COL_SOLID=4, triggered by Prism Arrow)
  0x1C  TILE_DRILL_SW_ON   Lit/activated wall switch seal (COL_SOLID=4)
  0x1D  TILE_DRILL_SW      Unactivated wall-embedded Drill Switch bullseye (COL_SOLID=4)
  0x1E  TILE_DRILL_DOOR    Locked Shrine Gate / Portcullis Door (COL_SOLID=4)
"""

import json
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
CT_DIR = os.path.join(REPO_ROOT, "assets", "custom_tilesets")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")

CUSTOM_BANKS = [
    (51, "japan_ice_biome.chr"),
    (52, "japan_hell_biome.chr"),
    (53, "japan_paradise_biome.chr"),
    (58, "japan_simple.chr"),
    (59, "japan_simple_spider.chr"),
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


def build_tiles() -> dict[int, bytes]:
    # 0x1D: Unactivated Wall-Embedded Drill Switch Target (Pal 3 on B58/59: 1=vermilion, 2=gold, 3=white)
    # Recessed dark/gold metal bevel with crisp vermilion target ring & glowing white bullseye core!
    sw_off = [
        "12222221",
        "21133112",
        "21311312",
        "23133132",
        "23133132",
        "21311312",
        "21133112",
        "12222221",
    ]
    # 0x1C: Activated Wall-Embedded Drill Switch Seal (bright white-gold lit diamond + corner glow!)
    sw_on = [
        "22233222",
        "22333322",
        "23333332",
        "33322333",
        "33322333",
        "23333332",
        "22333322",
        "22233222",
    ]
    # 0x1E: Locked Shrine Door / Portcullis Gate (heavy vermilion slats + golden crossbeam + white rivets!)
    door_locked = [
        "12111121",
        "12133121",
        "22222222",
        "12122121",
        "12122121",
        "22222222",
        "12133121",
        "12111121",
    ]
    # 0x10: Timed 5-Second Barrier Gate (distinct diagonal/shutter energy bars with glowing lock core)
    timed_door = [
        "12322321",
        "12211221",
        "12133121",
        "13322331",
        "13322331",
        "12133121",
        "12211221",
        "12322321",
    ]
    # 0x16: Prism Crystal Switch (faceted bright diamond prism recessed in dark bevel frame)
    prism_sw = [
        "11222211",
        "12133121",
        "21333312",
        "23322332",
        "23322332",
        "21333312",
        "12133121",
        "11222211",
    ]
    return {
        0x10: parse_tile(timed_door),
        0x16: parse_tile(prism_sw),
        0x1C: parse_tile(sw_on),
        0x1D: parse_tile(sw_off),
        0x1E: parse_tile(door_locked),
    }


def patch_chr_bytes(chr_mut: bytearray) -> None:
    tiles = build_tiles()
    for bank, _fname in CUSTOM_BANKS:
        base = bank * 4096
        for tid, raw in tiles.items():
            chr_mut[base + tid * 16 : base + (tid + 1) * 16] = raw


def main() -> None:
    tiles = build_tiles()
    # 1. Patch individual custom tileset .chr files
    for bank, fname in CUSTOM_BANKS:
        path = os.path.join(CT_DIR, fname)
        if os.path.exists(path):
            with open(path, "rb") as f:
                data = bytearray(f.read())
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
    print(f"Patched Drill Switch (0x1D/0x1C) & Locked Door (0x1E) into banks {[b for b, _ in CUSTOM_BANKS]} & {TILES_CHR}")


if __name__ == "__main__":
    main()
