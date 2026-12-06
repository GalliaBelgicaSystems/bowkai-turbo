#!/usr/bin/env python3
"""
Generate 8 KB NES 2bpp CHR-ROM (assets/tiles.chr) for BOWKAI.

Pattern Table 0 (tiles 0x00..0xFF): Background tiles, 8x8 ASCII font (0x20..0x7E),
                                     Japanese arena architecture, hazards, UI icons.
Pattern Table 1 (tiles 0x00..0xFF): 16x16 Archer metasprites, 8-way arrows,
                                     aim reticles, catch aura, moving hazards, FX.
"""

import os
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
OUT_PREVIEW = os.path.join(REPO_ROOT, "assets", "chr_preview.png")

CHAR_MAP = {'.': 0, ' ': 0, '0': 0, '1': 1, '2': 2, '3': 3}


def parse_8x8(rows):
    assert len(rows) == 8, f"Expected 8 rows, got {len(rows)}"
    grid = []
    for r in rows:
        assert len(r) == 8, f"Expected 8 cols in '{r}', got {len(r)}"
        grid.append([CHAR_MAP[c] for c in r])
    return grid


def parse_16x16(rows):
    """Parse a 16x16 metasprite into 4 8x8 grids: (TL, TR, BL, BR)."""
    assert len(rows) == 16, f"Expected 16 rows, got {len(rows)}"
    for r in rows:
        assert len(r) == 16, f"Expected 16 cols in '{r}', got {len(r)}"
    tl = [[CHAR_MAP[rows[y][x]] for x in range(8)] for y in range(8)]
    tr = [[CHAR_MAP[rows[y][x + 8]] for x in range(8)] for y in range(8)]
    bl = [[CHAR_MAP[rows[y + 8][x]] for x in range(8)] for y in range(8)]
    br = [[CHAR_MAP[rows[y + 8][x + 8]] for x in range(8)] for y in range(8)]
    return tl, tr, bl, br


def encode_tile(grid):
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y in range(8):
        b0 = 0
        b1 = 0
        for x in range(8):
            c = grid[y][x] & 3
            bit = 7 - x
            if c & 1:
                b0 |= 1 << bit
            if c & 2:
                b1 |= 1 << bit
        p0[y] = b0
        p1[y] = b1
    return bytes(p0) + bytes(p1)


def empty_tile():
    return bytes(16)


# Crisp 8x8 bitmap font (color 3 = bright foreground, color 0 = bg, 1px drop/bold feel)
# Using classic clean 7x7 glyphs inside 8x8 cells, encoded as color 3 (so BG pal index 3 = ink/white)
FONT_5X7 = {
    ' ': ["     ", "     ", "     ", "     ", "     ", "     ", "     "],
    '!': ["  X  ", "  X  ", "  X  ", "  X  ", "  X  ", "     ", "  X  "],
    '"': [" X X ", " X X ", "     ", "     ", "     ", "     ", "     "],
    '#': [" X X ", "XXXXX", " X X ", " X X ", "XXXXX", " X X ", "     "],
    '$': ["  X  ", " XXXX", "X X  ", " XXX ", "  X X", "XXXX ", "  X  "],
    '%': ["XX  X", "XX X ", "  X  ", " X   ", "X XX ", "X  XX", "     "],
    '&': [" XX  ", "X  X ", " XX  ", "X X X", "X  X ", " XX X", "     "],
    '\'':["  X  ", "  X  ", " X   ", "     ", "     ", "     ", "     "],
    '(': ["   X ", "  X  ", " X   ", " X   ", " X   ", "  X  ", "   X "],
    ')': [" X   ", "  X  ", "   X ", "   X ", "   X ", "  X  ", " X   "],
    '*': ["  X  ", "X X X", " XXX ", "X X X", "  X  ", "     ", "     "],
    '+': ["     ", "  X  ", "  X  ", "XXXXX", "  X  ", "  X  ", "     "],
    ',': ["     ", "     ", "     ", "     ", "  X  ", "  X  ", " X   "],
    '-': ["     ", "     ", "     ", "XXXXX", "     ", "     ", "     "],
    '.': ["     ", "     ", "     ", "     ", "     ", " XX  ", " XX  "],
    '/': ["    X", "   X ", "  X  ", "  X  ", " X   ", "X    ", "     "],
    '0': [" XXX ", "X   X", "X  XX", "X X X", "XX  X", "X   X", " XXX "],
    '1': ["  X  ", " XX  ", "  X  ", "  X  ", "  X  ", "  X  ", " XXX "],
    '2': [" XXX ", "X   X", "    X", "  XX ", " X   ", "X    ", "XXXXX"],
    '3': ["XXXX ", "    X", "    X", " XXX ", "    X", "    X", "XXXX "],
    '4': ["   X ", "  XX ", " X X ", "X  X ", "XXXXX", "   X ", "   X "],
    '5': ["XXXXX", "X    ", "XXXX ", "    X", "    X", "X   X", " XXX "],
    '6': [" XXX ", "X    ", "XXXX ", "X   X", "X   X", "X   X", " XXX "],
    '7': ["XXXXX", "    X", "   X ", "  X  ", " X   ", " X   ", " X   "],
    '8': [" XXX ", "X   X", "X   X", " XXX ", "X   X", "X   X", " XXX "],
    '9': [" XXX ", "X   X", "X   X", " XXXX", "    X", "   X ", " XX  "],
    ':': ["     ", " XX  ", " XX  ", "     ", " XX  ", " XX  ", "     "],
    ';': ["     ", " XX  ", " XX  ", "     ", " XX  ", "  X  ", " X   "],
    '<': ["   X ", "  X  ", " X   ", "X    ", " X   ", "  X  ", "   X "],
    '=': ["     ", "     ", "XXXXX", "     ", "XXXXX", "     ", "     "],
    '>': [" X   ", "  X  ", "   X ", "    X", "   X ", "  X  ", " X   "],
    '?': [" XXX ", "X   X", "    X", "  XX ", "  X  ", "     ", "  X  "],
    '@': [" XXX ", "X   X", "X XXX", "X X X", "X XXX", "X    ", " XXX "],
    'A': [" XXX ", "X   X", "X   X", "XXXXX", "X   X", "X   X", "X   X"],
    'B': ["XXXX ", "X   X", "X   X", "XXXX ", "X   X", "X   X", "XXXX "],
    'C': [" XXX ", "X   X", "X    ", "X    ", "X    ", "X   X", " XXX "],
    'D': ["XXXX ", "X   X", "X   X", "X   X", "X   X", "X   X", "XXXX "],
    'E': ["XXXXX", "X    ", "X    ", "XXXX ", "X    ", "X    ", "XXXXX"],
    'F': ["XXXXX", "X    ", "X    ", "XXXX ", "X    ", "X    ", "X    "],
    'G': [" XXX ", "X   X", "X    ", "X  XX", "X   X", "X   X", " XXX "],
    'H': ["X   X", "X   X", "X   X", "XXXXX", "X   X", "X   X", "X   X"],
    'I': [" XXX ", "  X  ", "  X  ", "  X  ", "  X  ", "  X  ", " XXX "],
    'J': ["  XXX", "   X ", "   X ", "   X ", "X  X ", "X  X ", " XX  "],
    'K': ["X   X", "X  X ", "X X  ", "XX   ", "X X  ", "X  X ", "X   X"],
    'L': ["X    ", "X    ", "X    ", "X    ", "X    ", "X    ", "XXXXX"],
    'M': ["X   X", "XX XX", "X X X", "X   X", "X   X", "X   X", "X   X"],
    'N': ["X   X", "XX  X", "X X X", "X  XX", "X   X", "X   X", "X   X"],
    'O': [" XXX ", "X   X", "X   X", "X   X", "X   X", "X   X", " XXX "],
    'P': ["XXXX ", "X   X", "X   X", "XXXX ", "X    ", "X    ", "X    "],
    'Q': [" XXX ", "X   X", "X   X", "X   X", "X X X", "X  X ", " XX X"],
    'R': ["XXXX ", "X   X", "X   X", "XXXX ", "X X  ", "X  X ", "X   X"],
    'S': [" XXXX", "X    ", "X    ", " XXX ", "    X", "    X", "XXXX "],
    'T': ["XXXXX", "  X  ", "  X  ", "  X  ", "  X  ", "  X  ", "  X  "],
    'U': ["X   X", "X   X", "X   X", "X   X", "X   X", "X   X", " XXX "],
    'V': ["X   X", "X   X", "X   X", "X   X", " X X ", " X X ", "  X  "],
    'W': ["X   X", "X   X", "X   X", "X   X", "X X X", "XX XX", "X   X"],
    'X': ["X   X", "X   X", " X X ", "  X  ", " X X ", "X   X", "X   X"],
    'Y': ["X   X", "X   X", " X X ", "  X  ", "  X  ", "  X  ", "  X  "],
    'Z': ["XXXXX", "    X", "   X ", "  X  ", " X   ", "X    ", "XXXXX"],
    '[': [" XXX ", " X   ", " X   ", " X   ", " X   ", " X   ", " XXX "],
    '\\':["X    ", " X   ", "  X  ", "  X  ", "   X ", "    X", "     "],
    ']': [" XXX ", "   X ", "   X ", "   X ", "   X ", "   X ", " XXX "],
    '^': ["  X  ", " X X ", "X   X", "     ", "     ", "     ", "     "],
    '_': ["     ", "     ", "     ", "     ", "     ", "     ", "XXXXX"],
}


def make_font_tile(ch, fg=3, shadow=1):
    glyph = FONT_5X7.get(ch.upper(), FONT_5X7[' '])
    grid = [[0] * 8 for _ in range(8)]
    for y in range(7):
        for x in range(5):
            if glyph[y][x] == 'X':
                grid[y][x + 1] = fg
                if shadow and y + 1 < 8 and x + 2 < 8 and grid[y + 1][x + 2] == 0:
                    grid[y + 1][x + 2] = shadow
    # Re-apply foreground so fg overwrites any shadow
    for y in range(7):
        for x in range(5):
            if glyph[y][x] == 'X':
                grid[y][x + 1] = fg
    return grid


def build_chr():
    pt0 = [empty_tile() for _ in range(256)]
    pt1 = [empty_tile() for _ in range(256)]

    # --- Font 0x20..0x7E in PT0 (BG) only (PT1 is reserved for sprites) ---
    for code in range(0x20, 0x7F):
        ch = chr(code)
        if ch in FONT_5X7 or ch.upper() in FONT_5X7:
            pt0[code] = encode_tile(make_font_tile(ch, fg=3, shadow=1))

    # --- PT0: UI & Decorative Tiles (0x01..0x0F) ---
    # 0x01: Night sky / dojo subtle texture
    pt0[0x01] = encode_tile(parse_8x8([
        "........",
        "..1.....",
        "........",
        "........",
        "......1.",
        "........",
        "........",
        "........",
    ]))
    # 0x02: Horizontal wooden divider
    pt0[0x02] = encode_tile(parse_8x8([
        "........",
        "........",
        "........",
        "22222222",
        "33333333",
        "11111111",
        "........",
        "........",
    ]))
    # 0x03: Menu Cursor (Arrowhead / Kunai pointing right)
    pt0[0x03] = encode_tile(parse_8x8([
        "........",
        "..3.....",
        "..33....",
        "223333..",
        "1122333.",
        "..11....",
        "..1.....",
        "........",
    ]))
    # 0x04: HUD Arrow Ammo Filled (pointing up)
    pt0[0x04] = encode_tile(parse_8x8([
        "...3....",
        "..333...",
        ".3.3.3..",
        "...2....",
        "...2....",
        "..222...",
        ".2.2.2..",
        "........",
    ]))
    # 0x05: HUD Arrow Ammo Empty
    pt0[0x05] = encode_tile(parse_8x8([
        "........",
        "...1....",
        "..1.1...",
        "...1....",
        "...1....",
        "..1.1...",
        "........",
        "........",
    ]))
    # 0x06: HUD Win Star Filled
    pt0[0x06] = encode_tile(parse_8x8([
        "...3....",
        "...3....",
        ".33333..",
        "..322...",
        "..2223..",
        ".2...2..",
        "........",
        "........",
    ]))
    # 0x07: HUD Win Star Empty
    pt0[0x07] = encode_tile(parse_8x8([
        "........",
        "...1....",
        ".11.11..",
        "..1.1...",
        ".1...1..",
        "........",
        "........",
        "........",
    ]))
    # 0x08: HUD Skull (dead player)
    pt0[0x08] = encode_tile(parse_8x8([
        "..2222..",
        ".233332.",
        ".213312.",
        ".233332.",
        "..2332..",
        "..2121..",
        "........",
        "........",
    ]))

    # --- PT0: Arena Tiles (0x10..0x1F) ---
    # 0x10: Solid Stone/Moss Top Block
    pt0[0x10] = encode_tile(parse_8x8([
        "33333333",
        "22322232",
        "11111111",
        "22212221",
        "22212221",
        "11111111",
        "21222122",
        "11111111",
    ]))
    # 0x11: Solid Stone Brick Interior
    pt0[0x11] = encode_tile(parse_8x8([
        "22212221",
        "22212221",
        "22212221",
        "11111111",
        "21222212",
        "21222212",
        "21222212",
        "11111111",
    ]))
    # 0x12: Solid Wood/Temple Beam
    pt0[0x12] = encode_tile(parse_8x8([
        "33333333",
        "22222222",
        "12221222",
        "22222222",
        "22122221",
        "22222222",
        "11111111",
        "........",
    ]))
    # 0x13: One-Way Wooden Bridge / Shoji Platform
    pt0[0x13] = encode_tile(parse_8x8([
        "33333333",
        "22122212",
        "11111111",
        ".1....1.",
        "........",
        "........",
        "........",
        "........",
    ]))
    # 0x14: Floor Spikes (pointing UP)
    pt0[0x14] = encode_tile(parse_8x8([
        "........",
        "........",
        ".3....3.",
        ".32..32.",
        "33213321",
        "22112211",
        "11111111",
        "11111111",
    ]))
    # 0x15: Ceiling Spikes (pointing DOWN)
    pt0[0x15] = encode_tile(parse_8x8([
        "11111111",
        "11111111",
        "22112211",
        "33213321",
        ".32..32.",
        ".3....3.",
        "........",
        "........",
    ]))
    # 0x16: Fortress Pillar / Wall
    pt0[0x16] = encode_tile(parse_8x8([
        "12322321",
        "12322321",
        "12322321",
        "11111111",
        "12322321",
        "12322321",
        "12322321",
        "11111111",
    ]))
    # 0x17: Wrap Portal Edge Marker
    pt0[0x17] = encode_tile(parse_8x8([
        "........",
        "..3.....",
        "...3....",
        "....3...",
        "...3....",
        "..3.....",
        "........",
        "........",
    ]))

    # --- PT0: Japanese Decorative Background Tiles (0x80..0x8F) ---
    # 0x80: Torii Top Left
    pt0[0x80] = encode_tile(parse_8x8([
        "33......",
        "22333333",
        "11222222",
        "..111111",
        "....22..",
        "....22..",
        "....22..",
        "....22..",
    ]))
    # 0x81: Torii Top Mid
    pt0[0x81] = encode_tile(parse_8x8([
        "........",
        "33333333",
        "22222222",
        "11111111",
        "........",
        "22222222",
        "11111111",
        "........",
    ]))
    # 0x82: Torii Top Right
    pt0[0x82] = encode_tile(parse_8x8([
        "......33",
        "33333322",
        "22222211",
        "111111..",
        "..22....",
        "..22....",
        "..22....",
        "..22....",
    ]))
    # 0x83: Torii Pillar
    pt0[0x83] = encode_tile(parse_8x8([
        "..1221..",
        "..1221..",
        "..1221..",
        "..1221..",
        "..1221..",
        "..1221..",
        "..1221..",
        "..1221..",
    ]))
    # 0x84: Paper Lantern (Chochin)
    pt0[0x84] = encode_tile(parse_8x8([
        "...11...",
        "..2332..",
        ".233332.",
        ".231132.",
        ".233332.",
        ".233332.",
        "..2222..",
        "...11...",
    ]))
    # 0x85: Bamboo Stalk
    pt0[0x85] = encode_tile(parse_8x8([
        "...23...",
        "...23...",
        "...23...",
        "..1111..",
        "...23...",
        "...23...",
        "...23...",
        "..1111..",
    ]))
    # 0x86: Bamboo Leaves
    pt0[0x86] = encode_tile(parse_8x8([
        ".22.....",
        "..22.33.",
        "...23...",
        "11.23.22",
        "...23...",
        "..1111..",
        "...23...",
        "...23...",
    ]))
    # 0x87: Shoji Window Lattice
    pt0[0x87] = encode_tile(parse_8x8([
        "11111111",
        "12212211",
        "12212211",
        "11111111",
        "12212211",
        "12212211",
        "11111111",
        "........",
    ]))
    # 0x88: Pagoda Roof Left
    pt0[0x88] = encode_tile(parse_8x8([
        "......33",
        "....3322",
        "..332222",
        "33222222",
        "11111111",
        "........",
        "........",
        "........",
    ]))
    # 0x89: Pagoda Roof Right
    pt0[0x89] = encode_tile(parse_8x8([
        "33......",
        "2233....",
        "222233..",
        "22222233",
        "11111111",
        "........",
        "........",
        "........",
    ]))
    # 0x8A: Mountain Silhouette
    pt0[0x8A] = encode_tile(parse_8x8([
        "........",
        "...33...",
        "..3333..",
        "..2222..",
        ".222222.",
        ".122221.",
        "11122111",
        "11111111",
    ]))

    # =========================================================================
    # PT1: Sprites (16x16 Archer Frames, 8-dir Arrows, Reticles, Hazards, FX)
    # =========================================================================

    def put_16x16(base_idx, rows):
        tl, tr, bl, br = parse_16x16(rows)
        pt1[base_idx + 0] = encode_tile(tl)
        pt1[base_idx + 1] = encode_tile(tr)
        pt1[base_idx + 2] = encode_tile(bl)
        pt1[base_idx + 3] = encode_tile(br)

    # 0x00..0x03: Archer IDLE (facing RIGHT)
    put_16x16(0x00, [
        ".....111111.....",
        "....12222221....",
        "11..12222221....",
        ".11122222221....",
        "11.133331331....",
        "...133331331....",
        "....1333331.....",
        "....1222221.....",
        "...122232221....",
        "..13222322213...",
        "..1.1222221.3...",
        "....1221221.3...",
        "....121.121.....",
        "....121.121.....",
        "....111.111.....",
        "................",
    ])

    # 0x04..0x07: Archer RUN 1 (stride open)
    put_16x16(0x04, [
        ".....111111.....",
        "....12222221....",
        "111.12222221....",
        "..1122222221....",
        "....13331331....",
        "....13331331....",
        ".....133331.....",
        "....1222221.....",
        "...122232221....",
        "..13.22322.13...",
        ".....12221..3...",
        "....1221221.....",
        "...121...121....",
        "..121.....121...",
        "..111.....111...",
        "................",
    ])

    # 0x08..0x0B: Archer RUN 2 (passing stride)
    put_16x16(0x08, [
        "................",
        ".....111111.....",
        "....12222221....",
        "11..12222221....",
        ".11122222221....",
        "....13331331....",
        "....13331331....",
        ".....133331.....",
        "....1222221.....",
        "....12232213....",
        "....12222213....",
        ".....12221......",
        ".....12121......",
        ".....12121......",
        ".....11111......",
        "................",
    ])

    # 0x0C..0x0F: Archer JUMP / AIRBORNE
    put_16x16(0x0C, [
        ".....111111.....",
        "11..12222221....",
        ".11.12222221....",
        "..1122222221....",
        "....13331331....",
        "....13331331....",
        ".....133331.....",
        "...122222221....",
        "..13222322213...",
        "....1223221.....",
        "....1222221.....",
        "...1221.1221....",
        "..1211...1121...",
        "..111.....111...",
        "................",
        "................",
    ])

    # 0x10..0x13: Archer DRAW BOW (aiming)
    put_16x16(0x10, [
        ".....111111.....",
        "....12222221....",
        "11..12222221....",
        ".11122222221....",
        "....13331331....",
        "....13331331....",
        ".....133331...2.",
        "....1222221..23.",
        "...122333333333.",
        "....1222221..23.",
        "....1222221...2.",
        "....1221221.....",
        "....121.121.....",
        "....121.121.....",
        "....111.111.....",
        "................",
    ])

    # 0x14..0x17: Archer WALL SLIDE / CROUCH
    put_16x16(0x14, [
        "................",
        "................",
        ".....111111.....",
        "....12222221....",
        "11..12222221....",
        ".11122222221....",
        "....13331331....",
        "....13331331....",
        ".....133331.....",
        "...12222221.....",
        "..13222322213...",
        "....1222221.....",
        "...1221.1221....",
        "...1111.1111....",
        "................",
        "................",
    ])

    # 0x18..0x1B: Archer DEAD / KO
    put_16x16(0x18, [
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "....1111........",
        "..11222211......",
        ".122313122111...",
        ".1223333222221..",
        ".1223131222221..",
        "..11222211111...",
        "....1111........",
        "................",
        "................",
        "................",
    ])

    # --- 8-Direction Arrows (0x20..0x23) ---
    # 0x20: Arrow RIGHT (OAM_FLIP_H -> LEFT)
    pt1[0x20] = encode_tile(parse_8x8([
        "........",
        "........",
        ".2...3..",
        "2333333.",
        "12222233",
        "2333333.",
        ".2...3..",
        "........",
    ]))
    # 0x21: Arrow UP (OAM_FLIP_V -> DOWN)
    pt1[0x21] = encode_tile(parse_8x8([
        "...33...",
        "..3333..",
        ".3.32.3.",
        "...32...",
        "...32...",
        "..2322..",
        ".2.12.2.",
        "........",
    ]))
    # 0x22: Arrow UP-RIGHT (H/V flips cover NW, SE, SW!)
    pt1[0x22] = encode_tile(parse_8x8([
        "....3333",
        ".....333",
        "....32.3",
        "...32..3",
        ".232....",
        "232.....",
        "12.2....",
        "........",
    ]))
    # 0x23: Stuck Arrow Glint / Sparkle
    pt1[0x23] = encode_tile(parse_8x8([
        "........",
        "...3....",
        "...3....",
        ".33233..",
        "...3....",
        "...3....",
        "........",
        "........",
    ]))

    # --- Aim Reticle Pips (0x28..0x2B) ---
    # 0x28: Aim Pip Crosshair
    pt1[0x28] = encode_tile(parse_8x8([
        "........",
        "...3....",
        "........",
        ".3.2.3..",
        "........",
        "...3....",
        "........",
        "........",
    ]))
    # 0x29: Aim Pointer RIGHT (H flip -> LEFT)
    pt1[0x29] = encode_tile(parse_8x8([
        "........",
        "...1....",
        "...31...",
        "..3231..",
        "...31...",
        "...1....",
        "........",
        "........",
    ]))
    # 0x2A: Aim Pointer UP (V flip -> DOWN)
    pt1[0x2A] = encode_tile(parse_8x8([
        "........",
        "...3....",
        "..323...",
        ".13331..",
        "..111...",
        "........",
        "........",
        "........",
    ]))
    # 0x2B: Aim Pointer UP-RIGHT (H/V flips -> NW, SE, SW)
    pt1[0x2B] = encode_tile(parse_8x8([
        "........",
        "...333..",
        "....231.",
        "...333..",
        "..1.1...",
        "........",
        "........",
        "........",
    ]))

    # --- FX & Catch Aura & Hazards (0x30..0x3B) ---
    # 0x30: Catch / Parry Ring 1
    pt1[0x30] = encode_tile(parse_8x8([
        "..3333..",
        ".3....3.",
        "3......3",
        "3......3",
        "3......3",
        "3......3",
        ".3....3.",
        "..3333..",
    ]))
    # 0x31: Catch / Parry Ring 2 (spark burst)
    pt1[0x31] = encode_tile(parse_8x8([
        "3......3",
        ".3....3.",
        "..2..2..",
        "........",
        "........",
        "..2..2..",
        ".3....3.",
        "3......3",
    ]))
    # 0x32: Dust / Death Puff Small
    pt1[0x32] = encode_tile(parse_8x8([
        "........",
        "...33...",
        "..3333..",
        ".322233.",
        ".322223.",
        "..2222..",
        "........",
        "........",
    ]))
    # 0x33: Dust / Death Puff Large
    pt1[0x33] = encode_tile(parse_8x8([
        "..333...",
        ".33333..",
        "3322233.",
        "32222233",
        "32222233",
        ".222222.",
        "..2222..",
        "........",
    ]))
    # 0x34: Pickup / Catch Sparkle
    pt1[0x34] = encode_tile(parse_8x8([
        "...3....",
        "...2....",
        "..232...",
        "3233323.",
        "..232...",
        "...2....",
        "...3....",
        "........",
    ]))
    # 0x38: Oni Shuriken / Fireball Frame 1
    pt1[0x38] = encode_tile(parse_8x8([
        "...13...",
        "...23...",
        ".1.22.11",
        "33233222",
        "22233233",
        "11.22.1.",
        "...32...",
        "...31...",
    ]))
    # 0x39: Oni Shuriken / Fireball Frame 2
    pt1[0x39] = encode_tile(parse_8x8([
        "1......3",
        ".21..32.",
        "..2232..",
        "..3333..",
        "..3333..",
        "..2322..",
        ".23..12.",
        "3......1",
    ]))
    # 0x3A: Champion Crown
    pt1[0x3A] = encode_tile(parse_8x8([
        "........",
        "3..33..3",
        "3.3223.3",
        "33233233",
        "22222222",
        "11111111",
        "........",
        "........",
    ]))

    chr_data = b"".join(pt0) + b"".join(pt1)
    assert len(chr_data) == 8192, f"Expected 8192 bytes, got {len(chr_data)}"

    os.makedirs(os.path.dirname(OUT_CHR), exist_ok=True)
    with open(OUT_CHR, "wb") as f:
        f.write(chr_data)

    # Also write a preview PNG (256x128: top half PT0, bottom half PT1) for visual inspection
    palette = [
        (18, 18, 28),     # 0: Dark bg
        (48, 36, 48),     # 1: Outline/dark
        (212, 68, 56),    # 2: Crimson/primary
        (248, 236, 200),  # 3: Cream/highlight
    ]
    im = Image.new("RGB", (256, 128))
    px = im.load()
    for half, table in enumerate((pt0, pt1)):
        for idx in range(256):
            tx = (idx % 16) * 8
            ty = half * 128 + (idx // 16) * 8
            if half == 1:
                # Place PT1 on right half of 256x128? Better: 128x256 sheet
                pass
    im = Image.new("RGB", (128, 256))
    px = im.load()
    for half, table in enumerate((pt0, pt1)):
        for idx in range(256):
            tx = (idx % 16) * 8
            ty = half * 128 + (idx // 16) * 8
            tile = table[idx]
            for y in range(8):
                b0 = tile[y]
                b1 = tile[y + 8]
                for x in range(8):
                    bit = 7 - x
                    c = ((b0 >> bit) & 1) | (((b1 >> bit) & 1) << 1)
                    px[tx + x, ty + y] = palette[c]
    im.save(OUT_PREVIEW)
    print(f"Generated {OUT_CHR} ({len(chr_data)} bytes) and {OUT_PREVIEW}")


if __name__ == "__main__":
    build_chr()
