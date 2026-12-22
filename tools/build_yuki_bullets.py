#!/usr/bin/env python3
"""Patch high-visibility, black-outlined shmup danmaku bullet tiles into CHR1 Bank 2 (Yuki-Onna R5):
  0xFA: Chunky 8x8 round glowing energy orb (thick black outline 1, vivid rim 2, pure white 4x4 core 3)
  0xFB: Chunky 8x8 4-point star-diamond bullet (thick black outline 1, vivid halo 2, white core 3)
Uses Pal 0 (Black/Crimson/Cream) and Pal 3 (Black/Gold/White) for maximum contrast against Ice sky!
"""
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")

def parse_tile(rows):
    p0, p1 = bytearray(8), bytearray(8)
    for y, line in enumerate(rows):
        b0 = b1 = 0
        for x, ch in enumerate(line):
            v = 0 if ch == "." else int(ch)
            bit = 7 - x
            if v & 1: b0 |= 1 << bit
            if v & 2: b1 |= 1 << bit
        p0[y], p1[y] = b0, b1
    return bytes(p0) + bytes(p1)

ORB_8X8 = parse_tile([
    "..1111..",
    ".122221.",
    "12233221",
    "12333321",
    "12333321",
    "12233221",
    ".122221.",
    "..1111..",
])

STAR_8X8 = parse_tile([
    "...11...",
    "..1221..",
    ".123321.",
    "12333321",
    "12333321",
    ".123321.",
    "..1221..",
    "...11...",
])

def main():
    data = bytearray(open(TILES_CHR, "rb").read())
    bank2 = 2 * 4096
    data[bank2 + 0xFA * 16 : bank2 + 0xFB * 16] = ORB_8X8
    data[bank2 + 0xFB * 16 : bank2 + 0xFC * 16] = STAR_8X8
    open(TILES_CHR, "wb").write(data)
    print(f"Patched chunky shmup orb (0xFA) & star-diamond (0xFB) into CHR1 Bank 2 of {TILES_CHR}")

if __name__ == "__main__":
    main()
