#!/usr/bin/env python3
"""Generate and patch Adventure-only 8x8 sprite CHR tiles for 16x16 animated Sonic-style springs.

Zero BG CHR slots touched; Multiplayer Bank 19 untouched!
Uses hardware H/V sprite mirroring so ALL THREE 16x16 springs + animated stretch coil fit in 5 sprite tiles:
  R2 (Adventure hero traversal 4KB banks 13, 21, 22, 23):
    0x3C  SPR_SPRING_UT    Top-left 8x8 of 16x16 Vertical Spring (H-mirrored for TR)
    0x3E  SPR_SPRING_UB    Bottom-left 8x8 of 16x16 Vertical Spring (H-mirrored for BR)
  R3 (Adventure traversal 4KB banks 13, 21, 22, 23 + 1KB biome R3 banks 183, 216, 246):
    0x40  SPR_SPRING_COIL  8x8 90-deg symmetric criss-cross coil stem (centered OAM bridge during sproing extend!)
  R4 (Adventure traversal 1KB banks 179 R4_ADV_NINJA_LO & 182 R4_ADV_NINJA_HI):
    0xBD  SPR_SPRING_HL    Top-left 8x8 of 16x16 Horizontal Right Spring (V-mirrored for BL; H-flipped for Left)
    0xBE  SPR_SPRING_HR    Top-right 8x8 of 16x16 Horizontal Right Spring (V-mirrored for BR; H-flipped for Left)

NES 2bpp indices (rendered with SPR_PAL 0: 1=0x0F black outline, 2=0x16 Sonic red, 3=0x37 cream/gold highlight):
"""

import os

SPR_SPRING_UT   = 0x3C
SPR_SPRING_UB   = 0x3E
SPR_SPRING_COIL = 0x40
SPR_SPRING_HL   = 0xBD
SPR_SPRING_HR   = 0xBE

HERO_TRAV_BANKS = (13, 21, 22, 23)
R3_ADV_BIOME_1K = (183, 216, 246)  # R3_ADV_RAIJIN, R3_ADV_SKEL, R3_ADV_ICE
R4_ADV_NINJA_LO = 179
R4_ADV_NINJA_HI = 182

# 16x16 Vertical Bounce Spring (symmetrical L/R -> TL + BL mirror into full 16x16!)
SPRING_UP_16X16 = [
    "..111111111111..",
    ".13333333333331.",
    "1322222222222231",
    "1222223333222221",
    ".11111111111111.",
    "....132..231....",
    "...132....231...",
    "....132..231....",
    ".....132231.....",
    "....132..231....",
    "...132....231...",
    "....132..231....",
    ".11111111111111.",
    "1333333333333331",
    "1221222222221221",
    "1111111111111111",
]

# 8x8 90-degree rotationally symmetric criss-cross coil stem (grid[r][c] == grid[c][r]).
# Placed as a single centered 5th OAM sprite during Sonic "sproing!" extension so ONE tile
# seamlessly bridges bumper and base for UP, RIGHT, AND LEFT springs!
SPRING_COIL_8X8 = [
    ".11..11.",
    "13211231",
    "12322321",
    ".123321.",
    ".123321.",
    "12322321",
    "13211231",
    ".11..11.",
]


def _parse_16x16(rows):
    m = {".": 0, "0": 0, "1": 1, "2": 2, "3": 3}
    return [[m[ch] for ch in r] for r in rows]


def _rot90_cw(grid):
    # Rotate 16x16 grid 90 deg CW: base flush on LEFT wall, Sonic bumper pad faces RIGHT (symmetrical T/B!)
    return [[grid[15 - x][y] for x in range(16)] for y in range(16)]


def _flip_h(grid):
    return [list(reversed(r)) for r in grid]


def _encode_8x8(grid, ox, oy):
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y in range(8):
        b0 = 0
        b1 = 0
        for x in range(8):
            c = grid[oy + y][ox + x] & 3
            b0 = (b0 << 1) | (c & 1)
            b1 = (b1 << 1) | ((c >> 1) & 1)
        p0[y] = b0
        p1[y] = b1
    return bytes(p0) + bytes(p1)


def get_spring_grids():
    """Return (up_16x16, right_16x16, left_16x16) 2bpp grids (0..3)."""
    up = _parse_16x16(SPRING_UP_16X16)
    right = _rot90_cw(up)
    left = _flip_h(right)
    return up, right, left


def build_spring_sprite_tiles():
    """Return dict of the 5 NES 2bpp 16-byte sprite tiles."""
    up, right, _ = get_spring_grids()
    coil = _parse_16x16(SPRING_COIL_8X8)
    return {
        SPR_SPRING_UT:   _encode_8x8(up, 0, 0),
        SPR_SPRING_UB:   _encode_8x8(up, 0, 8),
        SPR_SPRING_COIL: _encode_8x8(coil, 0, 0),
        SPR_SPRING_HL:   _encode_8x8(right, 0, 0),
        SPR_SPRING_HR:   _encode_8x8(right, 8, 0),
    }


def patch_chr_bytes(data: bytearray):
    """Patch the 5 Sonic 16x16 animated spring sprite tiles into CHR bytearray in-place."""
    tiles = build_spring_sprite_tiles()
    # 1. R2 (0x3C, 0x3E) & R3 (0x40) in Adventure hero traversal 4KB banks (13, 21, 22, 23)
    for bank4k in HERO_TRAV_BANKS:
        base = bank4k * 4096
        for slot in (SPR_SPRING_UT, SPR_SPRING_UB, SPR_SPRING_COIL):
            off = base + slot * 16
            data[off : off + 16] = tiles[slot]
    # 2. R3 (0x40 -> local 0x00) in 1KB biome R3 banks (183 Raijin, 216 Skel, 246 Ice)
    for bank1k in R3_ADV_BIOME_1K:
        off = bank1k * 1024 + (SPR_SPRING_COIL - 0x40) * 16
        data[off : off + 16] = tiles[SPR_SPRING_COIL]
    # 3. R4 (0xBD -> local 0x3D, 0xBE -> local 0x3E) in 1KB banks 179 & 182
    for bank1k in (R4_ADV_NINJA_LO, R4_ADV_NINJA_HI):
        base = bank1k * 1024
        for slot in (SPR_SPRING_HL, SPR_SPRING_HR):
            local = slot - 0x80
            off = base + local * 16
            data[off : off + 16] = tiles[slot]
    return len(HERO_TRAV_BANKS)


def patch_tiles_chr(chr_path: str):
    """Patch the 5 Sonic 16x16 animated spring sprite tiles into assets/tiles.chr."""
    with open(chr_path, "rb") as f:
        data = bytearray(f.read())
    n = patch_chr_bytes(data)
    with open(chr_path, "wb") as f:
        f.write(data)
    return n


if __name__ == "__main__":
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    chr_path = os.path.join(repo, "assets", "tiles.chr")
    patch_tiles_chr(chr_path)
    print(f"Patched 5 animated Sonic 16x16 spring sprite tiles into Adventure R2/R3/R4 banks in {chr_path}")
