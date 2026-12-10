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
SPLASH_PNG = os.path.join(REPO_ROOT, "assets", "gallia_belgica_systems.png")
OUT_SPLASH_H = os.path.join(REPO_ROOT, "src", "splash_logo_map.h")
SPLASH_TILE_BASE = 0x90

KENNEY_SHEET = os.path.join(REPO_ROOT, "assets", "kenney", "tilemap_packed.png")
SENGOKU_DIR = os.path.join(REPO_ROOT, "assets", "sengoku_bosses")
TILE_STEP = 21

CHAR_MAP = {'.': 0, ' ': 0, '0': 0, '1': 1, '2': 2, '3': 3}


def load_kenney_sheet():
    return Image.open(KENNEY_SHEET).convert("RGBA")


def kenney_cell(sheet, row, col):
    x0 = col * TILE_STEP
    y0 = row * TILE_STEP
    return sheet.crop((x0, y0, x0 + TILE_STEP, y0 + TILE_STEP))


def kenney_char_16x16(sheet, row, col, add_bow=False):
    """Downsample a 21x21 Kenney character tile cleanly into a 16x16 2bpp NES sprite grid.

    Maps: 0=transparent, 1=eyes/mouth (NES $0F), 2=suit color, 3=bright visor/helmet rim.
    """
    cell = kenney_cell(sheet, row, col).crop((1, 0, TILE_STEP - 1, TILE_STEP))  # 19x21
    grid = [[0] * 16 for _ in range(16)]
    for ty in range(16):
        sy0 = int(ty * TILE_STEP / 16)
        sy1 = max(sy0 + 1, int((ty + 1) * TILE_STEP / 16))
        for tx in range(16):
            sx0 = int(tx * 19 / 16)
            sx1 = max(sx0 + 1, int((tx + 1) * 19 / 16))
            vals = []
            eye = False
            for sy in range(sy0, min(TILE_STEP, sy1)):
                for sx in range(sx0, min(19, sx1)):
                    r, g, b, a = cell.getpixel((sx, sy))
                    if a >= 128:
                        lum = int(0.299 * r + 0.587 * g + 0.114 * b)
                        if lum >= 230:
                            vals.append(3)
                        elif lum <= 145:
                            vals.append(1)
                            eye = True
                        else:
                            vals.append(2)
                    else:
                        vals.append(0)
            nz = [v for v in vals if v > 0]
            if len(nz) * 2 >= len(vals):
                grid[ty][tx] = 1 if eye else max(set(nz), key=nz.count)
    if add_bow:
        # Compact bow limbs & arrowhead extending from character's right arm
        for y, x, c in [
            (5, 13, 3), (6, 14, 3), (7, 15, 2), (8, 15, 3),
            (9, 15, 2), (10, 14, 3), (11, 13, 3), (8, 13, 3), (8, 14, 3),
        ]:
            grid[y][x] = c
    tl = [row_[:8] for row_ in grid[:8]]
    tr = [row_[8:] for row_ in grid[:8]]
    bl = [row_[:8] for row_ in grid[8:]]
    br = [row_[8:] for row_ in grid[8:]]
    return tl, tr, bl, br


def kenney_tile_8x8(sheet, row, col, quant_fn, tight_bbox=False, align=None, flip_v=False):
    """Sample a 21x21 Kenney tile into an 8x8 2bpp NES tile grid."""
    cell = kenney_cell(sheet, row, col)
    grid = [[0] * 8 for _ in range(8)]
    if tight_bbox:
        bbox = cell.getbbox()
        if not bbox:
            return grid
        x0, y0, x1, y1 = bbox
        cw, ch = max(1, x1 - x0), max(1, y1 - y0)
        if align == "top":
            # Keep natural horizontal crop, place vertical span flush at y=0..dst_h
            dst_h = max(2, min(8, round(ch * 8 / TILE_STEP)))
            for ty in range(dst_h):
                sy = min(y1 - 1, y0 + int((ty + 0.5) * ch / dst_h))
                for tx in range(8):
                    sx = min(TILE_STEP - 1, int((tx + 0.5) * TILE_STEP / 8))
                    grid[ty][tx] = quant_fn(cell.getpixel((sx, sy)), tx, ty)
        elif align == "bottom":
            dst_h = max(3, min(8, round(ch * 8 / TILE_STEP)))
            y_off = 8 - dst_h
            for dy in range(dst_h):
                sy = min(y1 - 1, y0 + int((dy + 0.5) * ch / dst_h))
                for tx in range(8):
                    sx = min(TILE_STEP - 1, int((tx + 0.5) * TILE_STEP / 8))
                    ty = 7 - (y_off + dy) if flip_v else (y_off + dy)
                    grid[ty][tx] = quant_fn(cell.getpixel((sx, sy)), tx, y_off + dy)
            return grid
        else:
            for ty in range(8):
                sy = min(y1 - 1, y0 + int((ty + 0.5) * ch / 8))
                for tx in range(8):
                    sx = min(x1 - 1, x0 + int((tx + 0.5) * cw / 8))
                    grid[ty][tx] = quant_fn(cell.getpixel((sx, sy)), tx, ty)
    else:
        for ty in range(8):
            sy = min(TILE_STEP - 1, int((ty + 0.5) * TILE_STEP / 8))
            for tx in range(8):
                sx = min(TILE_STEP - 1, int((tx + 0.5) * TILE_STEP / 8))
                grid[ty][tx] = quant_fn(cell.getpixel((sx, sy)), tx, ty)
    if flip_v:
        grid.reverse()
    return grid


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
    sheet = load_kenney_sheet()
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
    # 0x06: HUD Win Star Filled (Kenney Star row 3, col 16)
    pt0[0x06] = encode_tile(kenney_tile_8x8(
        sheet, 3, 16,
        lambda p, x, y: 0 if p[3] < 128 else (3 if p[1] >= 220 else 2),
        tight_bbox=True,
    ))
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
    # 0x09: HUD Heart Full (Adventure HP)
    pt0[0x09] = encode_tile(parse_8x8([
        ".22..22.",
        "23222222",
        "23322222",
        "22222222",
        ".222222.",
        "..2222..",
        "...22...",
        "........",
    ]))
    # 0x0A: HUD Heart Empty (Lost Adventure HP)
    pt0[0x0A] = encode_tile(parse_8x8([
        ".11..11.",
        "1..11..1",
        "1......1",
        "1......1",
        ".1....1.",
        "..1..1..",
        "...11...",
        "........",
    ]))

    # --- PT0: Arena Tiles (0x10..0x1F) sourced from Kenney Platformer Art: Pixel Redux ---
    # 0x10: Solid Turf / Moss Top Block (Kenney grassy top: row 4, col 2)
    pt0[0x10] = encode_tile(kenney_tile_8x8(
        sheet, 4, 2,
        lambda p, x, y: 0 if p[3] < 128 else (3 if y == 0 else (2 if p[1] > p[0] + 10 else (2 if p[0] >= 198 else 1))),
    ))
    # 0x11: Solid Chevron Earth Interior (Kenney dirt block: row 5, col 4)
    pt0[0x11] = encode_tile(kenney_tile_8x8(
        sheet, 5, 4,
        lambda p, x, y: 0 if p[3] < 128 else (2 if p[0] >= 198 else 1),
    ))
    # 0x12: Solid Framed Wood Block (Kenney wooden box: row 6, col 12)
    pt0[0x12] = encode_tile(kenney_tile_8x8(
        sheet, 6, 12,
        lambda p, x, y: 0 if p[3] < 128 else (3 if y == 0 else (1 if (x == 0 or x == 7 or y == 7 or p[0] < 130) else 2)),
    ))
    # 0x13: One-Way Bridge Platform (Kenney hanging bridge: row 11, col 17)
    pt0[0x13] = encode_tile(kenney_tile_8x8(
        sheet, 11, 17,
        lambda p, x, y: 0 if p[3] < 128 else (3 if y == 0 else (2 if p[0] >= 170 else 1)),
        tight_bbox=True, align="top",
    ))
    # 0x14: Floor Spikes UP (Kenney metallic spikes: row 2, col 10)
    def _spike_q(p, x, y):
        if p[3] < 128:
            return 0
        lum = int(0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2])
        return 3 if lum >= 203 else (2 if lum >= 190 else 1)
    pt0[0x14] = encode_tile(kenney_tile_8x8(sheet, 2, 10, _spike_q, tight_bbox=True, align="bottom"))
    # 0x15: Ceiling Spikes DOWN (Kenney metallic spikes flipped vertically)
    pt0[0x15] = encode_tile(kenney_tile_8x8(sheet, 2, 10, _spike_q, tight_bbox=True, align="bottom", flip_v=True))
    # 0x16: Fortress Pillar / Riveted Block (Kenney metal panel: row 24, col 21)
    pt0[0x16] = encode_tile(kenney_tile_8x8(
        sheet, 24, 21,
        lambda p, x, y: 0 if p[3] < 128 else (1 if p[0] <= 165 else (3 if p[0] >= 186 else 2)),
    ))
    # 0x17: Arcane Warp Portal Vortex ('O')
    pt0[0x17] = encode_tile(parse_8x8([
        "..3333..",
        ".322223.",
        "32133123",
        "323..323",
        "323..323",
        "32133123",
        ".322223.",
        "..3333..",
    ]))
    # 0x18: Destructible Cracked Stone Block ('*')
    pt0[0x18] = encode_tile(parse_8x8([
        "33332333",
        "32212213",
        "32122123",
        "21233223",
        "32221212",
        "32122123",
        "31221223",
        "11112111",
    ]))
    # 0x19: Biome 1 Castle Slate Top (Kenney stone cap: row 10, col 2)
    pt0[0x19] = encode_tile(kenney_tile_8x8(
        sheet, 10, 2,
        lambda p, x, y: 0 if p[3] < 128 else (3 if y == 0 else (2 if y <= 3 else (2 if (p[0] > 165 or (x + y) % 5 == 0) else 1))),
    ))
    # 0x1A: Biome 1 Castle Masonry Interior (Kenney brick block: row 11, col 4)
    pt0[0x1A] = encode_tile(kenney_tile_8x8(
        sheet, 11, 4,
        lambda p, x, y: 0 if p[3] < 128 else (2 if p[0] >= 176 else 1),
    ))
    # 0x1B: Biome 2 Snow/Ice Crest Top (Kenney crystal snow cap: row 16, col 2)
    pt0[0x1B] = encode_tile(kenney_tile_8x8(
        sheet, 16, 2,
        lambda p, x, y: 0 if p[3] < 128 else (3 if p[0] >= 220 else (2 if p[0] >= 200 else 1)),
    ))
    # 0x1C: Biome 2 Frost Ice Interior (Kenney frost stone: row 3, col 4)
    pt0[0x1C] = encode_tile(kenney_tile_8x8(
        sheet, 3, 4,
        lambda p, x, y: 0 if p[3] < 128 else (2 if p[0] >= 192 else 1),
    ))
    # 0x1D: Biome 3 Desert Sandstone Top (Kenney sand top: row 0, col 2)
    pt0[0x1D] = encode_tile(kenney_tile_8x8(
        sheet, 0, 2,
        lambda p, x, y: 0 if p[3] < 128 else (3 if (y <= 1 or p[0] >= 225) else (2 if p[0] >= 198 else 1)),
    ))
    # 0x1E: Biome 3 Desert Sandstone Interior (Kenney sand block: row 1, col 4)
    pt0[0x1E] = encode_tile(kenney_tile_8x8(
        sheet, 1, 4,
        lambda p, x, y: 0 if p[3] < 128 else (2 if p[0] >= 198 else 1),
    ))
    # 0x1F: Biome 2 Hanging Crystal Icicles DOWN (Kenney icicles: row 19, col 0)
    pt0[0x1F] = encode_tile(kenney_tile_8x8(
        sheet, 19, 0,
        lambda p, x, y: 0 if p[3] < 128 else (3 if p[0] >= 210 else 2),
        tight_bbox=True, align="top",
    ))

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
    # 0x84: Wall Torch (Kenney lit torch: row 10, col 16, aspect-preserved)
    pt0[0x84] = encode_tile(kenney_tile_8x8(
        sheet, 10, 16,
        lambda p, x, y: 0 if p[3] < 128 else (3 if (y <= 3 and p[0] >= 220) else (2 if y <= 3 else 1)),
        tight_bbox=False,
    ))
    # 0x85: Plant Stem / Bamboo (Kenney tree trunk: row 22, col 13)
    pt0[0x85] = encode_tile(kenney_tile_8x8(
        sheet, 22, 13,
        lambda p, x, y: 0 if p[3] < 128 else (3 if p[1] >= 180 else (2 if p[1] >= 140 else 1)),
    ))
    # 0x86: Foliage Bush (Kenney grass bush: row 1, col 16)
    pt0[0x86] = encode_tile(kenney_tile_8x8(
        sheet, 1, 16,
        lambda p, x, y: 0 if p[3] < 128 else (2 if p[1] >= 198 else 1),
    ))
    # 0x87: Castle Lattice Window (Kenney arched window: row 25, col 11)
    pt0[0x87] = encode_tile(kenney_tile_8x8(
        sheet, 25, 11,
        lambda p, x, y: 0 if p[3] < 128 else (3 if p[2] >= 230 else (2 if p[0] >= 190 else 1)),
    ))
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
    # 0x8B: Desert Cactus Prop (Kenney cactus: row 0, col 18)
    pt0[0x8B] = encode_tile(kenney_tile_8x8(
        sheet, 0, 18,
        lambda p, x, y: 0 if p[3] < 128 else (3 if p[1] >= 170 else 2),
        tight_bbox=True, align="bottom",
    ))

    # --- PT0: Gallia Belgica Systems Boot Splash Logo (0x90..0xC6) ---
    splash_shades = {
        (255, 255, 255): 0,
        (184, 68, 68): 1,
        (0, 60, 242): 2,
        (0, 0, 0): 3,
        (122, 122, 122): 3,
    }
    sim = Image.open(SPLASH_PNG).convert("RGB")
    sw, sh = sim.size
    assert sw % 8 == 0 and sh % 8 == 0
    spx = sim.load()
    stx, sty = sw // 8, sh // 8
    unique_tiles = {}
    tile_order = []
    splash_map = []
    for ty in range(sty):
        for tx in range(stx):
            g = [[splash_shades[spx[tx * 8 + x, ty * 8 + y]] for x in range(8)] for y in range(8)]
            enc = encode_tile(g)
            if enc not in unique_tiles:
                unique_tiles[enc] = len(tile_order)
                tile_order.append(enc)
            splash_map.append(SPLASH_TILE_BASE + unique_tiles[enc])

    assert SPLASH_TILE_BASE + len(tile_order) <= 0xC8
    for i, enc in enumerate(tile_order):
        pt0[SPLASH_TILE_BASE + i] = enc

    # --- PT0: Bold 16px-tall Beveled "BOWKAI" Title Logo (0xC7..0xFF) ---
    TITLE_BASE = SPLASH_TILE_BASE + len(tile_order)
    lw, lh = 160, 16  # 20 x 2 tiles (cols 6..25)
    body = [[0] * lw for _ in range(lh)]
    word = "BOWKAI"
    for li, ch in enumerate(word):
        glyph = FONT_5X7[ch]
        ox = li * 28  # 20px wide letter (5*4) + 8px spacing -> 5*28 + 20 = 160px exact
        for gy in range(7):
            for gx in range(5):
                if glyph[gy][gx] == 'X':
                    for dy in range(2):
                        for dx in range(4):
                            body[gy * 2 + dy][ox + gx * 4 + dx] = 1

    canvas = [[0] * lw for _ in range(lh)]
    for py in range(lh):
        for px in range(lw):
            if body[py][px]:
                # Top-edge cream bevel (3) wherever pixel above is empty, vermilion body (2) elsewhere
                canvas[py][px] = 3 if (py == 0 or not body[py - 1][px]) else 2
                # Drop shadow (1) 2px down, 1px right
                for sy, sx in ((py + 1, px + 1), (py + 2, px + 1), (py + 2, px)):
                    if sy < lh and sx < lw and not body[sy][sx]:
                        canvas[sy][sx] = 1

    tl_w, tl_h = lw // 8, lh // 8
    tl_unique = {empty_tile(): 0}
    tl_tiles = []
    tl_map = []
    for ty in range(tl_h):
        for tx in range(tl_w):
            g = [[canvas[ty * 8 + y][tx * 8 + x] for x in range(8)] for y in range(8)]
            enc = encode_tile(g)
            if enc == empty_tile():
                tl_map.append(0x00)
            else:
                if enc not in tl_unique:
                    idx = TITLE_BASE + len(tl_tiles)
                    tl_unique[enc] = idx
                    tl_tiles.append(enc)
                tl_map.append(tl_unique[enc])

    assert TITLE_BASE + len(tl_tiles) <= 256, f"Title logo overflow: {TITLE_BASE + len(tl_tiles)}"
    for i, enc in enumerate(tl_tiles):
        pt0[TITLE_BASE + i] = enc

    with open(OUT_SPLASH_H, "w") as hf:
        hf.write("/* Auto-generated by tools/generate_chr.py */\n")
        hf.write("#ifndef SPLASH_LOGO_MAP_H\n#define SPLASH_LOGO_MAP_H\n\n")
        hf.write(f"#define SPLASH_LOGO_W {stx}\n")
        hf.write(f"#define SPLASH_LOGO_H {sty}\n")
        hf.write(f"#define SPLASH_LOGO_X {(32 - stx) // 2}\n")
        hf.write(f"#define SPLASH_LOGO_Y {(30 - sty) // 2}\n\n")
        hf.write(f"static const unsigned char splash_logo_map[{len(splash_map)}] = {{\n")
        for r in range(sty):
            row = splash_map[r * stx:(r + 1) * stx]
            hf.write("    " + ", ".join(f"0x{b:02X}" for b in row) + ",\n")
        hf.write("};\n\n")
        hf.write(f"#define TITLE_LOGO_W {tl_w}\n")
        hf.write(f"#define TITLE_LOGO_H {tl_h}\n")
        hf.write(f"#define TITLE_LOGO_X {(32 - tl_w) // 2}\n")
        hf.write(f"#define TITLE_LOGO_Y 5\n\n")
        hf.write(f"static const unsigned char title_logo_map[{len(tl_map)}] = {{\n")
        for r in range(tl_h):
            row = tl_map[r * tl_w:(r + 1) * tl_w]
            hf.write("    " + ", ".join(f"0x{b:02X}" for b in row) + ",\n")
        hf.write("};\n\n#endif /* SPLASH_LOGO_MAP_H */\n")
    print(f"Splash tiles: {len(tile_order)} (0x{SPLASH_TILE_BASE:02X}..0x{SPLASH_TILE_BASE+len(tile_order)-1:02X}), Title logo tiles: {len(tl_tiles)} (0x{TITLE_BASE:02X}..0x{TITLE_BASE+len(tl_tiles)-1:02X})")

    # =========================================================================
    # PT1: Sprites (16x16 Archer Frames, 8-dir Arrows, Reticles, Hazards, FX)
    # =========================================================================

    def put_kenney_16x16(base_idx, row, col, add_bow=False):
        tl, tr, bl, br = kenney_char_16x16(sheet, row, col, add_bow=add_bow)
        pt1[base_idx + 0] = encode_tile(tl)
        pt1[base_idx + 1] = encode_tile(tr)
        pt1[base_idx + 2] = encode_tile(bl)
        pt1[base_idx + 3] = encode_tile(br)

    # Kenney Platformer Art: Pixel Redux character frames (row 0, cols 19..28)
    put_kenney_16x16(0x00, 0, 19)                # IDLE
    put_kenney_16x16(0x04, 0, 26)                # RUN 1
    put_kenney_16x16(0x08, 0, 27)                # RUN 2
    put_kenney_16x16(0x0C, 0, 28)                # JUMP
    put_kenney_16x16(0x10, 0, 21, add_bow=True)  # DRAW BOW
    put_kenney_16x16(0x14, 0, 23)                # WALL SLIDE / BRACE
    put_kenney_16x16(0x18, 0, 22)                # DEAD / KO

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
    # 0x34: Pickup / Catch Sparkle (Kenney Starburst row 28, col 26)
    pt1[0x34] = encode_tile(kenney_tile_8x8(
        sheet, 28, 26,
        lambda p, x, y: 0 if p[3] < 128 else (3 if p[2] >= 220 else 2),
        tight_bbox=True,
    ))
    # 0x35: TowerFall Shield Powerup (Kenney Shield row 23, col 27)
    pt1[0x35] = encode_tile(kenney_tile_8x8(
        sheet, 23, 27,
        lambda p, x, y: 0 if p[3] < 128 else (3 if p[0] >= 210 and x >= 4 else (1 if (x == 0 or x == 7 or y == 0 or y == 7) else 2)),
        tight_bbox=True,
    ))
    # 0x36: TowerFall Feather Wings Powerup
    pt1[0x36] = encode_tile(parse_8x8([
        ".3333...",
        "332233..",
        "3222233.",
        ".222223.",
        "..2233..",
        ".223....",
        ".33.....",
        "........",
    ]))
    # 0x37: TowerFall Bomb Arrows Powerup (Kenney Bomb row 8, col 17)
    pt1[0x37] = encode_tile(kenney_tile_8x8(
        sheet, 8, 17,
        lambda p, x, y: 0 if p[3] < 128 else (3 if (y <= 1 or (x == 2 and y == 3)) else (2 if p[1] >= 184 else 1)),
        tight_bbox=True,
    ))
    # 0x38: Spinning Hazard Frame 1 (Kenney Sawblade/Gear row 7, col 24)
    def _gear_q(p, x, y):
        if p[3] < 128:
            return 0
        lum = int(0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2])
        return 3 if lum >= 175 else (2 if lum >= 135 else 1)
    pt1[0x38] = encode_tile(kenney_tile_8x8(sheet, 7, 24, _gear_q))
    # 0x39: Spinning Hazard Frame 2 (Kenney Sawblade/Gear row 7, col 25)
    pt1[0x39] = encode_tile(kenney_tile_8x8(sheet, 7, 25, _gear_q))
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
    # 0x3B: TowerFall Bolt/Laser Arrows Powerup (Kenney Bolt Sword row 23, col 24)
    pt1[0x3B] = encode_tile(kenney_tile_8x8(
        sheet, 23, 24,
        lambda p, x, y: 0 if p[3] < 128 else (3 if p[1] >= 190 else (2 if p[0] >= 140 else 1)),
        tight_bbox=True,
    ))
    # 0x3C: Bomb Arrow Fuse Ember / Orb
    pt1[0x3C] = encode_tile(parse_8x8([
        "........",
        "..3..3..",
        "...22...",
        ".323323.",
        "...22...",
        "..3..3..",
        "........",
        "........",
    ]))
    # 0x3D: Explosion Blast Burst
    pt1[0x3D] = encode_tile(parse_8x8([
        "3..22..3",
        ".323323.",
        ".233332.",
        "23333332",
        "23333332",
        ".233332.",
        ".323323.",
        "3..22..3",
    ]))
    # 0x3E: TowerFall Ricochet / Prism Arrows Powerup
    pt1[0x3E] = encode_tile(parse_8x8([
        "...33...",
        "..3223..",
        ".323323.",
        "32333323",
        "32333323",
        ".322223.",
        "..3223..",
        "...11...",
    ]))
    # 0x3F: TowerFall Drill Arrows Powerup
    pt1[0x3F] = encode_tile(parse_8x8([
        "....3...",
        "...323..",
        "..33123.",
        ".3223223",
        "3223121.",
        ".12231..",
        "..121...",
        "...1....",
    ]))
    # 0x40: TowerFall Bramble Thorn Seed Powerup
    pt1[0x40] = encode_tile(parse_8x8([
        "3..33..3",
        ".322223.",
        "32311323",
        ".213312.",
        "32133123",
        ".322223.",
        "3..11..3",
        "........",
    ]))
    # 0x41: TowerFall Shadow Cloak Orb Powerup
    pt1[0x41] = encode_tile(parse_8x8([
        "..3333..",
        ".322223.",
        "32131223",
        "32222223",
        "32211223",
        "32122123",
        ".31..13.",
        "........",
    ]))
    # 0x42: Powerup Treasure Chest Pedestal
    pt1[0x42] = encode_tile(parse_8x8([
        "........",
        ".333333.",
        "32233223",
        "31133113",
        "32222223",
        "32122123",
        "11111111",
        "........",
    ]))
    # 0x43: Active Bramble Thorn Trap
    pt1[0x43] = encode_tile(parse_8x8([
        "3..3..3.",
        ".3.2.3..",
        "2323232.",
        "3212123.",
        ".23232.3",
        "3.212.3.",
        ".12221..",
        "1111111.",
    ]))
    # 0x44: Sudden Death Overtime Ghost / Oni Skull
    pt1[0x44] = encode_tile(parse_8x8([
        "..3333..",
        ".333333.",
        "33133133",
        "33133133",
        "33333333",
        ".323323.",
        "..2.2.2.",
        "........",
    ]))
    # 0x45: Trials Mode Bullseye Target Crystal
    pt1[0x45] = encode_tile(parse_8x8([
        "..3333..",
        ".322223.",
        "32333323",
        "32311323",
        "32311323",
        "32333323",
        ".322223.",
        "..1111..",
    ]))
    # 0x46: Sprite 0 Split Trigger Bar (rows 3..5 overlap TILE_DIVIDER)
    pt1[0x46] = encode_tile(parse_8x8([
        "........",
        "........",
        "........",
        "33333333",
        "33333333",
        "33333333",
        "........",
        "........",
    ]))
    # 0x47: Adventure Heart Pickup
    pt1[0x47] = encode_tile(parse_8x8([
        ".22..22.",
        "23222222",
        "23322222",
        "22222222",
        ".222222.",
        "..2222..",
        "...22...",
        "........",
    ]))
    # 0x4E: Tall-mode HUD empty heart (outline of 0x47; paired with SPR_HUD_NONE)
    pt1[0x4E] = encode_tile(parse_8x8([
        ".22..22.",
        "23.22..2",
        "23.....2",
        "2......2",
        ".2....2.",
        "..2..2..",
        "...22...",
        "........",
    ]))
    # 0x4F: Tall-mode HUD ammo pip (paired with SPR_HUD_AMMO)
    pt1[0x4F] = encode_tile(parse_8x8([
        "...3....",
        "..333...",
        "..333...",
        "...3....",
        "........",
        "........",
        "........",
        "........",
    ]))
    # 0x48..0x49: Adventure Oni Slime (2 bounce frames)
    pt1[0x48] = encode_tile(parse_8x8([
        ".3....3.",
        ".233332.",
        ".222222.",
        "22132132",
        "22222222",
        "22322322",
        ".111111.",
        "........",
    ]))
    pt1[0x49] = encode_tile(parse_8x8([
        "........",
        "3......3",
        ".233332.",
        "22132132",
        "22222222",
        "22322322",
        "11111111",
        "........",
    ]))
    # 0x4A..0x4B: Adventure Tengu Bat (2 wing flap frames)
    pt1[0x4A] = encode_tile(parse_8x8([
        "3......3",
        "32.33.23",
        "32322323",
        ".212212.",
        "..2332..",
        "..2..2..",
        "........",
        "........",
    ]))
    pt1[0x4B] = encode_tile(parse_8x8([
        "........",
        "...33...",
        "..3223..",
        "32122123",
        "32233223",
        ".12..21.",
        "........",
        "........",
    ]))
    # 0x4C..0x4D: Adventure Oni Sentry Archer (8x8 hooded marksman, 2 aim/draw frames)
    pt1[0x4C] = encode_tile(parse_8x8([
        "..3333..",
        ".322223.",
        "32132132",
        ".222222.",
        "3.2332.3",
        "3.2222.3",
        ".11..11.",
        "........",
    ]))
    pt1[0x4D] = encode_tile(parse_8x8([
        "..3333..",
        ".322223.",
        "32132132",
        ".222222.",
        ".3233233",
        ".3222233",
        ".11..11.",
        "........",
    ]))
    # 0x50..0x53: Boss 1 — Tengu Warden (16x16 winged boss metasprite)
    def put_16x16_art(base_idx, rows):
        tl, tr, bl, br = parse_16x16(rows)
        pt1[base_idx + 0] = encode_tile(tl)
        pt1[base_idx + 1] = encode_tile(tr)
        pt1[base_idx + 2] = encode_tile(bl)
        pt1[base_idx + 3] = encode_tile(br)

    put_16x16_art(0x50, [
        "3..3........3..3",
        "33.33.3333.33.33",
        "3232332222332323",
        "3222222222222223",
        ".22221322312222.",
        ".12221122112221.",
        "..222233332222..",
        "..122221122221..",
        "...2233223322...",
        "...2222222222...",
        "..322212212223..",
        "..322222222223..",
        "...1222..2221...",
        "...111....111...",
        "..331......133..",
        "................",
    ])
    # 0x54..0x57: Boss 2 — Shogun Oni (16x16 horned armored warlord)
    put_16x16_art(0x54, [
        ".33..........33.",
        ".333..3333..333.",
        "..233322223332..",
        "..222222222222..",
        "..122132231221..",
        "..122112211221..",
        ".33222233222233.",
        "3222231111322223",
        "3222332222332223",
        ".12222333322221.",
        "..222222222222..",
        "..223322223322..",
        "..12221..12221..",
        "..2222....2222..",
        ".3311......1133.",
        "................",
    ])
    # 0x58: Boss Energy Fireball / Orb
    pt1[0x58] = encode_tile(parse_8x8([
        "..3333..",
        ".323323.",
        "32333323",
        "33333333",
        "33333333",
        "32333323",
        ".323323.",
        "..3333..",
    ]))
    # 0x59..0x5C: Checkpoint Flagpole (Finial Top, Shaft+Base, 2 Fluttering Flag Frames)
    pt1[0x59] = encode_tile(parse_8x8([
        "..22....",
        ".2332...",
        "..22....",
        "..33....",
        "..33....",
        "..33....",
        "..33....",
        "..33....",
    ]))
    pt1[0x5A] = encode_tile(parse_8x8([
        "..33....",
        "..33....",
        "..33....",
        "..33....",
        "..33....",
        ".2332...",
        "122221..",
        "111111..",
    ]))
    pt1[0x5B] = encode_tile(parse_8x8([
        "22222...",
        "2322222.",
        "22232222",
        "2322222.",
        "22222...",
        "22......",
        "........",
        "........",
    ]))
    pt1[0x5C] = encode_tile(parse_8x8([
        "2222....",
        "2232222.",
        "22223222",
        "223222..",
        "2222....",
        "22......",
        "........",
        "........",
    ]))

    # 0xE0..0xE9: Tall-mode HUD stage digits 0-9 (3px font, color 3).
    def put_digit(idx, rows):
        full = [r + "..." for r in rows] + ["........", "........", "........"]
        pt1[idx] = encode_tile(parse_8x8(full))
    put_digit(0xE0, [".333.", "3...3", "3...3", "3...3", ".333."])
    put_digit(0xE1, ["..3..", "..3..", "..3..", "..3..", "..3.."])
    put_digit(0xE2, [".333.", "....3", ".333.", "3....", ".333."])
    put_digit(0xE3, [".333.", "....3", ".333.", "....3", ".333."])
    put_digit(0xE4, ["3...3", "3...3", ".333.", "....3", "....3"])
    put_digit(0xE5, [".333.", "3....", ".333.", "....3", ".333."])
    put_digit(0xE6, [".333.", "3....", ".333.", "3...3", ".333."])
    put_digit(0xE7, [".333.", "....3", "....3", "....3", "....3"])
    put_digit(0xE8, [".333.", "3...3", ".333.", "3...3", ".333."])
    put_digit(0xE9, [".333.", "3...3", ".333.", "....3", ".333."])
    # 0xEA: Tall-mode HUD empty ammo pip (outline of the 0x4F pip).
    pt1[0xEA] = encode_tile(parse_8x8([
        "...3....",
        "..3.3...",
        "..3.3...",
        "...3....",
        "........",
        "........",
        "........",
        "........",
    ]))
    # 0xEB..0xED: Yuki-Onna directional 8x8 ice shard projectiles (Pal 1: Cobalt/White).
    # 0xEB: Horizontal shard (pointing East; OAM_FLIP_H for West)
    pt1[0xEB] = encode_tile(parse_8x8([
        "........",
        "........",
        "..222...",
        "2233322.",
        "23333332",
        "2233322.",
        "..222...",
        "........",
    ]))
    # 0xEC: Diagonal shard (pointing NE; OAM_FLIP_H/V for NW/SE/SW)
    pt1[0xEC] = encode_tile(parse_8x8([
        "......22",
        "....2232",
        "...23332",
        "..23332.",
        ".23332..",
        "23322...",
        "222.....",
        "........",
    ]))
    # 0xED: Vertical shard (pointing North; OAM_FLIP_V for South)
    pt1[0xED] = encode_tile(parse_8x8([
        "...2....",
        "..232...",
        "..232...",
        ".23332..",
        ".23332..",
        "..232...",
        "..222...",
        "...2....",
    ]))

    # 0x60..0xDF: Sengoku Pixel Pack 32x32 Boss Metasprites (4 bosses x 2 frames x 16 tiles)
    def sengoku_boss_32x32(base_idx, filename, dark_thresh=28, bright_thresh=152, trim_px=(0, 0, 0, 0), target_pt=None, preserve_dark=False):
        if target_pt is None:
            target_pt = pt1
        im = Image.open(os.path.join(SENGOKU_DIR, filename)).convert("RGBA")
        bbox = im.getbbox()
        if bbox:
            x0, y0, x1, y1 = bbox
            im = im.crop((
                x0 + trim_px[0],
                y0 + trim_px[1],
                max(x0 + trim_px[0] + 1, x1 - trim_px[2]),
                max(y0 + trim_px[1] + 1, y1 - trim_px[3]),
            ))
        w, h = im.size
        scale = min(32 / w, 32 / h)
        nw = max(1, round(w * scale))
        nh = max(1, round(h * scale))
        ox = (32 - nw) // 2
        oy = 32 - nh
        grid = [[0] * 32 for _ in range(32)]
        px = im.load()
        for ty in range(nh):
            y0 = int(ty * h / nh)
            y1 = max(y0 + 1, int((ty + 1) * h / nh))
            for tx in range(nw):
                x0 = int(tx * w / nw)
                x1 = max(x0 + 1, int((tx + 1) * w / nw))
                lums = []
                for sy in range(y0, min(h, y1)):
                    for sx in range(x0, min(w, x1)):
                        r, g, b, a = px[sx, sy]
                        if a >= 128:
                            lums.append(0.299 * r + 0.587 * g + 0.114 * b)
                total = (y1 - y0) * (x1 - x0)
                if len(lums) * 2 >= total:
                    avg_lum = sum(lums) / len(lums)
                    max_lum = max(lums)
                    min_lum = min(lums)
                    if preserve_dark and min_lum <= dark_thresh and avg_lum <= 140:
                        c = 1
                    elif max_lum >= bright_thresh and avg_lum >= bright_thresh - 25:
                        c = 3
                    elif avg_lum <= dark_thresh:
                        c = 1
                    else:
                        c = 2
                    grid[oy + ty][ox + tx] = c
        # Write row-major 4x4 8x8 tiles into target_pt[base_idx + r*4 + c]
        for r in range(4):
            for col in range(4):
                tile = [grid[r * 8 + py][col * 8 : (col + 1) * 8] for py in range(8)]
                target_pt[base_idx + r * 4 + col] = encode_tile(tile)

    # Stage 1: Daitengu (Pal 0: Black/Red/Cream)
    sengoku_boss_32x32(0x60, "daitengu_idle.png", dark_thresh=26, bright_thresh=150)
    sengoku_boss_32x32(0x70, "daitengu_atk.png", dark_thresh=26, bright_thresh=150)
    # Stage 2: Shuten-Doji Oni Warlord (Pal 0: Black/Red/Cream)
    sengoku_boss_32x32(0x80, "shutendoji_idle.png", dark_thresh=34, bright_thresh=145)
    sengoku_boss_32x32(0x90, "shutendoji_atk.png", dark_thresh=34, bright_thresh=145)
    # Stage 3: Yamata-no-Orochi (Pal 2: Black/Jade Green/Cream)
    sengoku_boss_32x32(0xA0, "orochi_idle.png", dark_thresh=26, bright_thresh=155)
    sengoku_boss_32x32(0xB0, "orochi_move.png", dark_thresh=26, bright_thresh=155)
    # Stage 4: Tamamo-no-Mae (Pal 3: Black/Imperial Gold/White)
    sengoku_boss_32x32(0xC0, "tamamo_idle.png", dark_thresh=45, bright_thresh=165)
    sengoku_boss_32x32(0xD0, "tamamo_move.png", dark_thresh=45, bright_thresh=165)

    # CHR1 Bank 2 (4KB PT1 alt): Yuki-Onna (Pal 1: Black/Cobalt Blue/Pure White)
    # All non-boss tiles (0x00..0x5F, 0xE0..0xFF) stay identical to Bank 1.
    pt1_yuki = list(pt1)
    sengoku_boss_32x32(0x60, "yukionna_moving.png", dark_thresh=40, bright_thresh=180, target_pt=pt1_yuki, preserve_dark=True)
    sengoku_boss_32x32(0x70, "yukionna_atk.png", dark_thresh=40, bright_thresh=180, target_pt=pt1_yuki, preserve_dark=True)

    # 16 KB CHR-ROM = 4 x 4KB MMC1 banks:
    #   Bank 0: PT0 background
    #   Bank 1: PT1 default sprites (Daitengu, Shuten-Doji, Orochi, Tamamo)
    #   Bank 2: PT1 Yuki-Onna sprites (0x60 moving, 0x70 ice-shards attack)
    #   Bank 3: PT1 spare (copy of Bank 1)
    chr_data = b"".join(pt0) + b"".join(pt1) + b"".join(pt1_yuki) + b"".join(pt1)
    assert len(chr_data) == 16384, f"Expected 16384 bytes, got {len(chr_data)}"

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
