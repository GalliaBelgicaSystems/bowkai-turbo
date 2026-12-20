#!/usr/bin/env python3
"""Generate and patch 8x16 pickup item sprite tiles into assets/tiles.chr.

Special arrow pickups (Bomb, Bolt, Prism, Drill) already have crisp vertical
8x16 sprite pairs in R5 (0xCC/0xCD, 0xD3, 0xD7, 0xDB + 0xC9 feathered tail) in
both Adventure traversal (Bank 13/21/22/23) and Arcade (Bank 19).

This module adds the matching vertical Bramble arrowhead and crisp 8x16 pixel
art for non-arrow pickups (Mirror Shield, Tengu Wings, Ruby Heart, Shadow Cloak)
without touching BG CHR or Boss banks:

  Adventure traversal R2 (4KB banks 13, 21, 22, 23):
    0x18 / 0x19  Mirror Shield (8x16, Pal 1)    [reuses unused SPR_DEAD slots]
    0x1A / 0x37  Tengu Wings   (8x16, Pal 0)    [reuses SPR_DEAD + old 8x8 bomb]
    0x1B (+0xC9) Bramble Arrow (8x16, Pal 2)    [reuses SPR_DEAD]
    0x3B / 0x3F  Ruby Heart    (8x16, Pal 0)    [reuses old 8x8 bolt/drill]

  Arcade / Multiplayer / Shooting Range Bank 19 R3 (1KB bank 77 empty slots):
    0x70 / 0x71  Mirror Shield (8x16, Pal 1)
    0x72 / 0x73  Tengu Wings   (8x16, Pal 0)
    0x6C (+0xC9) Bramble Arrow (8x16, Pal 2)
    0x6F / 0x7C  Shadow Cloak  (8x16, Pal 1)
"""

import os

HERO_TRAV_BANKS = (13, 21, 22, 23)
ARCADE_R3_1K = 77  # Bank 19, $1400..$17FF (tiles 0x40..0x7F)

# Adventure traversal R2 tile slots
ADV_SHIELD_T = 0x18
ADV_SHIELD_B = 0x19
ADV_WINGS_T  = 0x1A
ADV_WINGS_B  = 0x37
ADV_BRAMB_V  = 0x1B
ADV_HEART_T  = 0x3B
ADV_HEART_B  = 0x3F

# Arcade Bank 19 R3 tile slots (all empty in stock Bank 19)
ARC_SHIELD_T = 0x70
ARC_SHIELD_B = 0x71
ARC_WINGS_T  = 0x72
ARC_WINGS_B  = 0x73
ARC_BRAMB_V  = 0x6C
ARC_CLOAK_T  = 0x6F
ARC_CLOAK_B  = 0x7C

# 8x16 Mirror Kite Shield (Pal 1: 1=Black, 2=Cobalt Blue, 3=Pure White)
SHIELD_8X16 = [
    "..1111..",
    ".133331.",
    "13223331",
    "13233221",
    "13332221",
    "13322231",
    "13222321",
    "13223221",
    "13232221",
    "13222221",
    "13222221",
    ".132221.",
    ".132221.",
    "..1321..",
    "..1331..",
    "...11...",
]

# 8x16 Tengu Feather Wing (Pal 0: 1=Black, 2=Crimson Red, 3=Cream White)
WINGS_8X16 = [
    ".111....",
    "12221...",
    "122221..",
    ".122221.",
    ".1322221",
    "..133221",
    ".133331.",
    "..133331",
    ".133331.",
    "..133331",
    "..13331.",
    "...13331",
    "...1331.",
    "....1331",
    "....131.",
    ".....1..",
]

# 8x8 Vertical Bramble Vine Arrowhead (sits above 0xC9 ARR_TAIL_V; Pal 2: 1=Black, 2=Jade, 3=Cream)
BRAMB_V_8X8 = [
    "...11...",
    "..1331..",
    ".133331.",
    "12133121",
    ".122221.",
    "12212221",
    ".122221.",
    "..1221..",
]

# 8x16 Ruby Heart Pickup (Pal 0: 1=Black, 2=Crimson Red, 3=Cream White)
HEART_8X16 = [
    "........",
    "..3.....",
    ".11..11.",
    "12211221",
    "12322221",
    "12322221",
    "12222221",
    "12222221",
    ".122221.",
    ".122221.",
    "..1221..",
    "..1221..",
    "...11...",
    "........",
    "....3...",
    "........",
]

# 8x16 Shadow Cloak Pickup (Pal 1: 1=Black, 2=Dark Blue, 3=White Eyes)
CLOAK_8X16 = [
    "..1111..",
    ".122221.",
    "12211221",
    "12111121",
    "12131321",
    "12111121",
    ".121121.",
    ".122221.",
    ".122221.",
    "12222221",
    "12211221",
    "12211221",
    "12111121",
    "12122121",
    "11.11.11",
    "........",
]


def _parse(rows):
    m = {".": 0, "0": 0, "1": 1, "2": 2, "3": 3}
    return [[m[ch] for ch in r] for r in rows]


def _encode_8x8(grid, oy=0):
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y in range(8):
        b0 = 0
        b1 = 0
        for x in range(8):
            c = grid[oy + y][x] & 3
            b0 = (b0 << 1) | (c & 1)
            b1 = (b1 << 1) | ((c >> 1) & 1)
        p0[y] = b0
        p1[y] = b1
    return bytes(p0) + bytes(p1)


def build_item_tiles():
    sh = _parse(SHIELD_8X16)
    wg = _parse(WINGS_8X16)
    br = _parse(BRAMB_V_8X8)
    ht = _parse(HEART_8X16)
    ck = _parse(CLOAK_8X16)
    return {
        "shield_t": _encode_8x8(sh, 0),
        "shield_b": _encode_8x8(sh, 8),
        "wings_t":  _encode_8x8(wg, 0),
        "wings_b":  _encode_8x8(wg, 8),
        "bramb_v":  _encode_8x8(br, 0),
        "heart_t":  _encode_8x8(ht, 0),
        "heart_b":  _encode_8x8(ht, 8),
        "cloak_t":  _encode_8x8(ck, 0),
        "cloak_b":  _encode_8x8(ck, 8),
    }


def patch_tiles_chr(chr_path: str):
    """Patch 8x16 pickup item tiles into Adventure R2 banks and Arcade Bank 19 R3."""
    with open(chr_path, "rb") as f:
        data = bytearray(f.read())
    t = build_item_tiles()

    adv_map = {
        ADV_SHIELD_T: t["shield_t"],
        ADV_SHIELD_B: t["shield_b"],
        ADV_WINGS_T:  t["wings_t"],
        ADV_WINGS_B:  t["wings_b"],
        ADV_BRAMB_V:  t["bramb_v"],
        ADV_HEART_T:  t["heart_t"],
        ADV_HEART_B:  t["heart_b"],
    }
    for bank4k in HERO_TRAV_BANKS:
        base = bank4k * 4096
        for slot, tb in adv_map.items():
            off = base + slot * 16
            data[off : off + 16] = tb

    arc_map = {
        ARC_SHIELD_T: t["shield_t"],
        ARC_SHIELD_B: t["shield_b"],
        ARC_WINGS_T:  t["wings_t"],
        ARC_WINGS_B:  t["wings_b"],
        ARC_BRAMB_V:  t["bramb_v"],
        ARC_CLOAK_T:  t["cloak_t"],
        ARC_CLOAK_B:  t["cloak_b"],
    }
    arc_base = ARCADE_R3_1K * 1024
    for slot, tb in arc_map.items():
        local = slot - 0x40
        off = arc_base + local * 16
        data[off : off + 16] = tb

    with open(chr_path, "wb") as f:
        f.write(data)
    return len(HERO_TRAV_BANKS)


if __name__ == "__main__":
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    chr_path = os.path.join(repo, "assets", "tiles.chr")
    patch_tiles_chr(chr_path)
    print(f"Patched 8x16 pickup item tiles into Adventure R2 & Arcade Bank 19 R3 in {chr_path}")
