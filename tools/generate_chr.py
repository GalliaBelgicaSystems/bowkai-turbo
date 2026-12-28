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
HERO_SHEET = os.path.join(REPO_ROOT, "assets", "hero_sprites.png")
DIFF_HEROES_SHEET = os.path.join(REPO_ROOT, "assets", "reference", "different-heroes.png")
SENGOKU_DIR = os.path.join(REPO_ROOT, "assets", "sengoku_bosses")
TILE_STEP = 21

CHAR_MAP = {'.': 0, ' ': 0, '0': 0, '1': 1, '2': 2, '3': 3}


def load_kenney_sheet():
    return Image.open(KENNEY_SHEET).convert("RGBA")


def kenney_cell(sheet, row, col):
    x0 = col * TILE_STEP
    y0 = row * TILE_STEP
    return sheet.crop((x0, y0, x0 + TILE_STEP, y0 + TILE_STEP))


def hero_pose_16x16(hero_sheet, pose_idx):
    """Convert one 48x48 cell of assets/hero_sprites.png into a crisp 16x16 2bpp NES metasprite.

    Maps: 0=transparent, 1=black interior eyes/mouth ($0F),
          2=team color headband/bow ($16/$12/$1A/$27), 3=body/arrow highlight ($37/$30).
    """
    cell_sz = 48
    cell = hero_sheet.crop((pose_idx * cell_sz, 0, (pose_idx + 1) * cell_sz, cell_sz))
    spx = cell.load()

    def classify(r, g, b, a):
        if a < 128 or (r > 245 and g > 245 and b > 245):
            return 0
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        if lum < 55:
            return 1
        if r >= 135 and g < 75 and b < 55:
            return 2
        if abs(r - g) < 20 and abs(g - b) < 20 and lum < 190:
            return 0
        if r >= 180 and g < 130:
            return 4
        return 3

    cxs, cys = [], []
    for y in range(cell_sz):
        for x in range(cell_sz):
            if classify(*spx[x, y]) in (2, 3, 4):
                cxs.append(x)
                cys.append(y)
    sub = cell.crop((min(cxs), min(cys), max(cxs) + 1, max(cys) + 1))
    sw, sh = sub.size
    spx = sub.load()

    if pose_idx == 8:
        nh = 9
        nw = min(16, max(12, round(sw * (nh / sh))))
    elif pose_idx == 6:
        nh = 12
        nw = min(16, max(13, round(sw * (nh / sh))))
    else:
        scale = min(16.0 / sw, 16.0 / sh)
        nw = max(1, min(16, round(sw * scale)))
        nh = max(1, min(16, round(sh * scale)))
    ox = (16 - nw) // 2
    oy = 16 - nh

    grid = [[0] * 16 for _ in range(16)]
    for ty in range(nh):
        sy0 = int(ty * sh / nh)
        sy1 = max(sy0 + 1, int((ty + 1) * sh / nh))
        for tx in range(nw):
            sx0 = int(tx * sw / nw)
            sx1 = max(sx0 + 1, int((tx + 1) * sw / nw))
            counts = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}
            for sy in range(sy0, min(sh, sy1)):
                for sx in range(sx0, min(sw, sx1)):
                    counts[classify(*spx[sx, sy])] += 1
            total = (sy1 - sy0) * (sx1 - sx0)
            col_fg = counts[2] + counts[3] + counts[4]
            all_fg = col_fg + counts[1]
            if counts[2] * 5 >= total:
                grid[oy + ty][ox + tx] = 2
                continue
            if all_fg * 2 < total:
                continue
            if counts[1] * 3 >= total and (counts[3] + counts[4]) * 5 >= total:
                grid[oy + ty][ox + tx] = 1
            elif counts[3] + counts[4] >= counts[1]:
                grid[oy + ty][ox + tx] = 2 if counts[4] >= counts[3] * 2 else 3
            else:
                grid[oy + ty][ox + tx] = 1

    cleaned = [row[:] for row in grid]
    for y in range(16):
        for x in range(16):
            if grid[y][x] == 1:
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + dx, y + dy
                    if nx < 0 or nx >= 16 or ny < 0 or ny >= 16 or grid[ny][nx] == 0:
                        cleaned[y][x] = 0
                        break

    tl = [row_[:8] for row_ in cleaned[:8]]
    tr = [row_[8:] for row_ in cleaned[:8]]
    bl = [row_[:8] for row_ in cleaned[8:]]
    br = [row_[8:] for row_ in cleaned[8:]]
    return tl, tr, bl, br


def load_alt_hero_poses():
    """Extract & quantize SAMURAI, NINJA, and ASHIGARU (10 poses each, 16x16 2bpp)
    from assets/reference/different-heroes.png.

    Returns dict: {"samurai": [...10x (tl,tr,bl,br)], "ninja": [...], "ashigaru": [...]}.
    Palette assignments in-game:
      - SAMURAI  (Pal 0: 1=$0F black, 2=$16 crimson armor/bow, 3=$37 gold horns/skin)
      - NINJA    (Pal 1: 1=$0F black suit/outline, 2=$12 cobalt shinobi cloth, 3=$30 silver headband/scarf/eyes)
      - ASHIGARU (Pal 3: 1=$0F black outline/hakama, 2=$27 straw hat/vest/bow, 3=$30 bright face/highlights)
    """
    im = Image.open(DIFF_HEROES_SHEET).convert("RGBA")
    w, h = im.size
    px = im.load()

    def classify_samurai(r, g, b, a):
        if a < 128:
            return 0
        # Gold horns / peach face / bright highlights -> 3
        if (r >= 170 and g >= 120) or (r >= 190 and g >= 140 and b >= 80):
            return 3
        # Crimson armor / kabuto / bow -> 2
        if r >= 80 and r > g + 30 and r > b + 30:
            return 2
        # Black outline / dark indigo pants / boots -> 1
        return 1

    def classify_ninja(r, g, b, a):
        if a < 128:
            return 0
        # Bright face, silver headband plate, white highlights, crimson scarf -> 3
        if (r >= 150 and g >= 110) or (r >= 140 and g < 70 and b < 70):
            return 3
        # Deep black outline -> 1; navy/slate shinobi cloth -> 2
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        if lum < 18 and b < 28:
            return 1
        return 2

    def classify_ashigaru(r, g, b, a):
        if a < 128:
            return 0
        # Bright face / light cream / white highlights -> 3
        if r >= 185 and g >= 150 and b >= 95:
            return 3
        # Straw hat / tan lamellar vest / red headband / bow -> 2
        if (r >= 85 and g >= 50) or (r >= 130 and g < 70 and b < 60):
            return 2
        # Dark outline / under-hat shadow / dark blue hakama / boots -> 1
        return 1

    row_defs = [
        ("samurai",  127, 440, classify_samurai),
        ("ninja",    643, 945, classify_ninja),
        ("ashigaru", 1148, 1455, classify_ashigaru),
    ]

    result = {}
    for name, y0, y1, clf in row_defs:
        # Auto-detect the 10 horizontally separated pose bounding boxes in this row
        cols = []
        in_c = False
        for x in range(w):
            has = any(px[x, y][3] >= 128 for y in range(y0, y1 + 1, 2))
            if has and not in_c:
                x0 = x
                in_c = True
            elif not has and in_c:
                if x - x0 >= 40:
                    cols.append((x0, x - 1))
                in_c = False
        if in_c and w - x0 >= 40:
            cols.append((x0, w - 1))
        assert len(cols) == 10, f"Expected 10 poses for {name}, found {len(cols)}"

        poses = []
        for pose_idx, (cx0, cx1) in enumerate(cols):
            # Tighten vertical bounding box per pose
            py0, py1 = y1, y0
            for y in range(y0, y1 + 1):
                if any(px[x, y][3] >= 128 for x in range(cx0, cx1 + 1, 2)):
                    if y < py0:
                        py0 = y
                    if y > py1:
                        py1 = y
            sw = cx1 - cx0 + 1
            sh = py1 - py0 + 1

            # Normalize heights so all poses align smoothly with 16x16 NES hitbox
            if pose_idx == 8:  # DEAD / KO lying flat
                nh = 7
                nw = min(16, max(12, round(sw * (nh / sh))))
            elif pose_idx == 6:  # DUCK crouching low
                nh = 13
                nw = min(16, max(11, round(sw * (nh / sh))))
            else:
                scale = min(16.0 / sw, 16.0 / sh)
                nh = max(1, min(16, round(sh * scale)))
                nw = max(1, min(16, round(sw * scale)))
                # Keep standing/running silhouettes full 16px tall when aspect allows
                if sh > sw and nh < 16:
                    nh = 16
                    nw = min(16, max(10, round(sw * (16.0 / sh))))

            ox = (16 - nw) // 2
            oy = 16 - nh

            grid = [[0] * 16 for _ in range(16)]
            for ty in range(nh):
                sy0 = py0 + int(ty * sh / nh)
                sy1 = py0 + max(int(ty * sh / nh) + 1, int((ty + 1) * sh / nh))
                for tx in range(nw):
                    sx0 = cx0 + int(tx * sw / nw)
                    sx1 = cx0 + max(int(tx * sw / nw) + 1, int((tx + 1) * sw / nw))
                    counts = [0, 0, 0, 0]
                    for sy in range(sy0, min(py1 + 1, sy1)):
                        for sx in range(sx0, min(cx1 + 1, sx1)):
                            counts[clf(*px[sx, sy])] += 1
                    total = max(1, (min(py1 + 1, sy1) - sy0) * (min(cx1 + 1, sx1) - sx0))
                    fg = counts[1] + counts[2] + counts[3]
                    if fg * 3 < total:
                        continue
                    # Preserve thin bright accents (horns/face/scarf/arrow) & primary armor/bow
                    if counts[3] * 4 >= total and counts[3] >= counts[2] // 2:
                        grid[oy + ty][ox + tx] = 3
                    elif counts[2] * 4 >= total and counts[2] * 2 >= counts[1]:
                        grid[oy + ty][ox + tx] = 2
                    elif counts[3] >= counts[2] and counts[3] >= counts[1]:
                        grid[oy + ty][ox + tx] = 3
                    elif counts[2] >= counts[1]:
                        grid[oy + ty][ox + tx] = 2
                    else:
                        grid[oy + ty][ox + tx] = 1

            tl = [row_[:8] for row_ in grid[:8]]
            tr = [row_[8:] for row_ in grid[:8]]
            bl = [row_[:8] for row_ in grid[8:]]
            br = [row_[8:] for row_ in grid[8:]]
            poses.append((tl, tr, bl, br))
        result[name] = poses
    return result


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
    # 0x0B: Left-Pointing Wall Spikes ('<', mounted on right wall)
    pt0[0x0B] = encode_tile(parse_8x8([
        "......12",
        "...32212",
        "33221112",
        "...21112",
        "......12",
        "...32212",
        "33221112",
        "...21112",
    ]))
    # 0x0C: Right-Pointing Wall Spikes ('>', mounted on left wall)
    pt0[0x0C] = encode_tile(parse_8x8([
        "21......",
        "21223...",
        "21112233",
        "21112...",
        "21......",
        "21223...",
        "21112233",
        "21112...",
    ]))
    # 0x0D: Fragile Crumble Block ('C', shakes then falls)
    pt0[0x0D] = encode_tile(parse_8x8([
        "333.3333",
        "22.222.2",
        "2.211.21",
        ".211.11.",
        "211.2112",
        "2.111.12",
        "11.1.111",
        "111.1111",
    ]))
    # 0x0E: Slippery Ice Block ('I', glossy frost top)
    pt0[0x0E] = encode_tile(parse_8x8([
        "33333333",
        "32332233",
        "22322232",
        "23222322",
        "22223221",
        "12232211",
        "11222111",
        "11111111",
    ]))
    # 0x0F: Bounce Spring Pad ('S', coiled launcher)
    pt0[0x0F] = encode_tile(parse_8x8([
        "........",
        ".333333.",
        "22222222",
        "..1..1..",
        ".111111.",
        "..1..1..",
        ".111111.",
        "11111111",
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
    # 0x17: Arcane Warp Portal Vortex ('O') — swirling galaxy spiral
    pt0[0x17] = encode_tile(parse_8x8([
        "..1122..",
        ".122321.",
        "12333221",
        "12333321",
        "12333321",
        "12233321",
        ".123221.",
        "..2211..",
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
    # 0x8C: Archery Target Switch Gong ('G', shoot to open 'D' gates)
    pt0[0x8C] = encode_tile(parse_8x8([
        ".222222.",
        "23333332",
        "23222232",
        "23233232",
        "23233232",
        "23222232",
        "23333332",
        ".222222.",
    ]))
    # 0x8D: Closed Switch Gate ('D', solid iron bars)
    pt0[0x8D] = encode_tile(parse_8x8([
        "32222223",
        "21322312",
        "21322312",
        "32233223",
        "21322312",
        "21322312",
        "21322312",
        "32222223",
    ]))
    # 0x8E: Open Switch Gate Outline (non-solid ghost frame)
    pt0[0x8E] = encode_tile(parse_8x8([
        "1.1..1.1",
        "........",
        "1......1",
        "........",
        "........",
        "1......1",
        "........",
        "1.1..1.1",
    ]))
    # 0x8F: Shaking Crumble Block Warning Frame
    pt0[0x8F] = encode_tile(parse_8x8([
        "33.33.33",
        "3.2.22.3",
        ".22..22.",
        "2..33..2",
        "2..33..2",
        ".22..22.",
        "1.1..1.1",
        "11.11.11",
    ]))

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
    # PT1: Sprites (16x16 Hero Archer Frames, 8-dir Arrows, Reticles, Hazards, FX)
    # =========================================================================

    hero_sheet = Image.open(HERO_SHEET).convert("RGBA")

    def put_hero_16x16(base_idx, pose_idx):
        tl, tr, bl, br = hero_pose_16x16(hero_sheet, pose_idx)
        pt1[base_idx + 0] = encode_tile(tl)
        pt1[base_idx + 1] = encode_tile(tr)
        pt1[base_idx + 2] = encode_tile(bl)
        pt1[base_idx + 3] = encode_tile(br)

    # Custom high-res Hero Archer sprites (assets/hero_sprites.png, 10 poses)
    put_hero_16x16(0x00, 0)  # SPR_IDLE
    put_hero_16x16(0x04, 1)  # SPR_RUN1
    put_hero_16x16(0x08, 2)  # SPR_RUN2
    put_hero_16x16(0x0C, 3)  # SPR_JUMP
    put_hero_16x16(0x10, 4)  # SPR_DRAW (forward)
    put_hero_16x16(0x14, 7)  # SPR_WALL / HURT recoil
    put_hero_16x16(0x18, 8)  # SPR_DEAD / KO
    put_hero_16x16(0x1C, 6)  # SPR_DUCK / crouch
    put_hero_16x16(0x24, 5)  # SPR_DRAW_UP (aiming up / NE / NW)
    put_hero_16x16(0x2C, 9)  # SPR_WIN (victory cheer)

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
    # Powerups (8 icons from assets/reference/powerups.png, in exact README order):
    #   (0,0) 0x35 Mirror Shield  (Pal 1: Cobalt Blue + White gleam + Black rim)
    #   (0,1) 0x36 Tengu Wings    (Pal 0: Crimson top + Cream-White feathers + Black outline)
    #   (0,2) 0x37 Bomb Arrows    (Pal 0: Crimson bomb + Cream fletching/spark + Black)
    #   (0,3) 0x3B Bolt Arrows    (Pal 3: Gold lightning bolt + White highlight + Black)
    #   (1,0) 0x3E Ricochet Arrow (Pal 1: Cobalt Blue crystal tip + White shaft + Black)
    #   (1,1) 0x3F Drill Arrows   (Pal 3: Gold spiral drill tip + White shaft + Black)
    #   (1,2) 0x40 Bramble Arrows (Pal 2: Jade Green vines + Cream arrow + Black)
    #   (1,3) 0x41 Shadow Cloak   (Pal 1: Dark Blue hooded cloak + Glowing White eyes + Black)
    pup_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "powerups.png")).convert("RGBA")
    pup_cw, pup_ch = pup_im.size[0] // 4, pup_im.size[1] // 2

    def powerup_8x8(row, col, mode):
        cell = pup_im.crop((col * pup_cw, row * pup_ch, (col + 1) * pup_cw, (row + 1) * pup_ch))
        cpx = cell.load()
        xs, ys = [], []
        for y in range(pup_ch):
            for x in range(pup_cw):
                r, g, b, a = cpx[x, y]
                if a >= 128 and not (r > 245 and g > 245 and b > 245):
                    xs.append(x); ys.append(y)
        sub = cell.crop((min(xs), min(ys), max(xs) + 1, max(ys) + 1))
        sw, sh = sub.size
        spx = sub.load()
        scale = min(8.0 / sw, 8.0 / sh)
        nw = max(1, min(8, int(round(sw * scale))))
        nh = max(1, min(8, int(round(sh * scale))))
        ox = (8 - nw) // 2
        oy = (8 - nh) // 2
        grid = [[0] * 8 for _ in range(8)]
        for ty in range(nh):
            sy0 = int(ty * sh / nh)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / nh))
            for tx in range(nw):
                sx0 = int(tx * sw / nw)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / nw))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 128:
                            cnt[0] += 1
                        else:
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            if lum < 45:
                                cnt[1] += 1
                            elif mode == "cloak":
                                if r > 150 and g > 150 and b > 180:
                                    cnt[3] += 1  # glowing eyes
                                else:
                                    cnt[2] += 1  # dark indigo cloak
                            elif mode == "shield":
                                if r > 190 and g > 190 and b > 190:
                                    cnt[3] += 1  # white mirror reflection & silver rim
                                elif b > r + 40:
                                    cnt[2] += 1  # cyan/blue mirror surface
                                else:
                                    cnt[3] += 1  # silver frame
                            elif mode == "bolt":
                                if r > 220 and g > 195:
                                    cnt[3] += 1
                                else:
                                    cnt[2] += 1
                            else:
                                if r > 195 and g > 195 and b > 195:
                                    cnt[3] += 1  # white wings / fletching / shaft
                                elif mode == "bomb" and r > 220 and g > 170:
                                    cnt[3] += 1  # yellow fuse spark
                                else:
                                    cnt[2] += 1  # colored head/wings/vines
                fg = cnt[1] + cnt[2] + cnt[3]
                total = fg + cnt[0]
                if fg * 3 < total:
                    continue
                if mode == "cloak" and cnt[3] > 0:
                    grid[oy + ty][ox + tx] = 3
                elif cnt[2] >= cnt[3] and cnt[2] * 2 >= cnt[1]:
                    grid[oy + ty][ox + tx] = 2
                elif cnt[3] * 2 >= cnt[1]:
                    grid[oy + ty][ox + tx] = 3
                else:
                    grid[oy + ty][ox + tx] = 1
        return encode_tile(grid)

    pt1[0x35] = powerup_8x8(0, 0, "shield")
    pt1[0x36] = powerup_8x8(0, 1, "wings")
    pt1[0x37] = powerup_8x8(0, 2, "bomb")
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
    pt1[0x3B] = powerup_8x8(0, 3, "bolt")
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
    pt1[0x3E] = powerup_8x8(1, 0, "ricochet")
    pt1[0x3F] = powerup_8x8(1, 1, "drill")
    pt1[0x40] = powerup_8x8(1, 2, "bramble")
    # 0x41: Shadow Cloak — hooded dark blue cloak with two distinct glowing eyes
    pt1[0x41] = encode_tile(parse_8x8([
        "..1221..",
        ".121121.",
        ".1231321",
        ".121121.",
        ".122221.",
        "12211221",
        "121..121",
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
    # 0x48..0x4B, 0x50..0x57, 0x5D..0x5E, 0xFD..0xFF:
    # 6-Frame Death Smoke Puff animation from assets/reference/puff-smoke.png
    # (4-way symmetric H/V mirrored sprites shared across EVERY PT1 bank — 0 CHR switches!):
    #   Frame 0 (0x5D):       8x8  centered initial spark puff (Pal 3: Black/Gold/White)
    #   Frame 1 (0x5E):       16x16 4-lobe burst (1 TL 8x8 tile mirrored 4 ways, Pal 1)
    #   Frame 2 (0x50..0x53): 32x32 separating clouds (2x2 TL quadrant mirrored 4 ways, Pal 1)
    #   Frame 3 (0x54..0x57): 32x32 full outward puffs (2x2 TL quadrant mirrored 4 ways, Pal 1)
    #   Frame 4 (0x48..0x4B): 32x32 swirling crescents (2x2 TL quadrant mirrored 4 ways, Pal 1)
    #   Frame 5 (0xFD..0xFF): 32x32 dissipating wisps (3 non-empty TL tiles [TL,TR,BL] mirrored 4 ways, Pal 1)
    puff_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "puff-smoke.png")).convert("RGBA")
    puff_px = puff_im.load()
    puff_cy = 655.5

    def quant_puff_32(f):
        cx = 252.5 + 510.5 * f
        span = 424.0
        x0, y0 = cx - span / 2.0, puff_cy - span / 2.0
        grid = [[0] * 32 for _ in range(32)]
        for ty in range(32):
            sy0 = int(y0 + ty * span / 32)
            sy1 = max(sy0 + 1, int(y0 + (ty + 1) * span / 32))
            for tx in range(32):
                sx0 = int(x0 + tx * span / 32)
                sx1 = max(sx0 + 1, int(x0 + (tx + 1) * span / 32))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, sy1):
                    for sx in range(sx0, sx1):
                        r, g, b, a = puff_px[sx, sy]
                        if a < (45 if f == 5 else 100):
                            cnt[0] += 1
                        else:
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            if lum < 75:
                                cnt[1] += 1
                            elif lum < 200:
                                cnt[2] += 1
                            else:
                                cnt[3] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                tot = fg + cnt[0]
                if fg * (6 if f == 5 else 3) < tot:
                    grid[ty][tx] = 0
                elif f == 5:
                    grid[ty][tx] = 3 if cnt[3] >= cnt[2] else 2
                elif cnt[1] * 3 >= fg:
                    grid[ty][tx] = 1
                elif cnt[3] >= cnt[2]:
                    grid[ty][tx] = 3
                else:
                    grid[ty][tx] = 2
        return grid

    # Frame 0: centered 8x8 rosette with golden 2x2 ignition spark from puff-smoke.png cell 0
    f0_cx, f0_span = 252.5, 96.0
    f0_x0, f0_y0 = f0_cx - f0_span / 2.0, puff_cy - f0_span / 2.0
    f0_grid = [[0] * 8 for _ in range(8)]
    for ty in range(8):
        sy0 = int(f0_y0 + ty * f0_span / 8)
        sy1 = max(sy0 + 1, int(f0_y0 + (ty + 1) * f0_span / 8))
        for tx in range(8):
            sx0 = int(f0_x0 + tx * f0_span / 8)
            sx1 = max(sx0 + 1, int(f0_x0 + (tx + 1) * f0_span / 8))
            cnt = {0: 0, 1: 0, 2: 0, 3: 0}
            spark = 0
            for sy in range(sy0, sy1):
                for sx in range(sx0, sx1):
                    r, g, b, a = puff_px[sx, sy]
                    if a < 100:
                        cnt[0] += 1
                    else:
                        lum = 0.299 * r + 0.587 * g + 0.114 * b
                        if r > 170 and g > 120 and b < 110:
                            spark += 1
                            cnt[2] += 1
                        elif lum < 75:
                            cnt[1] += 1
                        elif lum < 200:
                            cnt[2] += 1
                        else:
                            cnt[3] += 1
            fg = cnt[1] + cnt[2] + cnt[3]
            if fg * 3 < fg + cnt[0]:
                v = 0
            elif spark > 0 and spark * 5 >= fg:
                v = 2
            elif cnt[1] * 3 >= fg:
                v = 1
            else:
                v = 3
            f0_grid[ty][tx] = v
    for y in range(4):
        for x in range(4):
            v = f0_grid[y][x]
            f0_grid[y][7 - x] = f0_grid[7 - y][x] = f0_grid[7 - y][7 - x] = v
    pt1[0x5D] = encode_tile(f0_grid)

    # Frame 1: inner TL 8x8 tile (row 8..15, col 8..15) mirrored 4 ways -> 16x16
    f1_grid = quant_puff_32(1)
    pt1[0x5E] = encode_tile([[f1_grid[8 + y][8 + x] for x in range(8)] for y in range(8)])

    # Frames 2..4: full 16x16 TL quadrant (4 tiles: TL, TR, BL, BR) mirrored 4 ways -> 32x32
    for pf, base_slot in ((2, 0x50), (3, 0x54), (4, 0x48)):
        pg = quant_puff_32(pf)
        for qk in range(4):
            qr, qc = (qk >> 1) * 8, (qk & 1) * 8
            pt1[base_slot + qk] = encode_tile([[pg[qr + y][qc + x] for x in range(8)] for y in range(8)])

    # Frame 5: 3 non-empty TL quadrant tiles (TL, TR, BL; inner BR tile is empty) -> 0xFD..0xFF
    f5_grid = quant_puff_32(5)
    for qk in range(3):
        qr, qc = (qk >> 1) * 8, (qk & 1) * 8
        pt1[0xFD + qk] = encode_tile([[f5_grid[qr + y][qc + x] for x in range(8)] for y in range(8)])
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
    # 0x4C, 0x4D, 0x5F: Shared OAM parallax cloud sprite tiles (copied into all PT1 banks).
    # Drawn with OAM_BEHIND (0x20) using ONLY colors 2 (soft shadow) & 3 (bright highlight):
    #   Pal 1 (0x12/0x30) = Day/Night/Ice/Wartorn, Pal 0 (0x16/0x37) = Hell, Pal 3 (0x27/0x30) = Sky.
    #   0x4C: Upper cumulus dome (joins seamlessly over 0x4D; mirrors cleanly for 4x2 crown)
    #   0x4D: Full-width fluffy belly + shaded underside
    #   0x5F: Tapered outer wing (also pairs with 0x5F|H for standalone 2x1 small cloud)
    pt1[0x4C] = encode_tile(parse_8x8([
        "........",
        "....333.",
        "..333333",
        ".3333333",
        ".3333333",
        "33333333",
        "33333333",
        "33333333",
    ]))
    pt1[0x4D] = encode_tile(parse_8x8([
        "33333333",
        "33333333",
        "33333333",
        "33333333",
        "33333333",
        "22223322",
        "22222222",
        "22222222",
    ]))
    pt1[0x5F] = encode_tile(parse_8x8([
        ".....333",
        "...33333",
        "..333333",
        ".3333333",
        "33333333",
        "23333322",
        ".2222222",
        "..222222",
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

    # Stage 1 & Rematches (Stages 6 & 12 Kenshin): Daitengu Boss (CHR1 Bank 1 + Hero copies Banks 24..26)
    # Extracted 1:1 pixel-exact from the native 192x108 Famicom grid in assets/reference/daitengu-boss.png:
    #   0x60..0xDF (8x 32x32 poses, all facing RIGHT by default; Pal 0 Crimson Daitengu / Pal 1 Cobalt Kenshin):
    #     0x60: Hover Wings UP      (Row 0 Col 0, flipped right)
    #     0x70: Hover Wings MID     (Row 0 Col 1, flipped right)
    #     0x80: Hover Wings DOWN    (Row 0 Col 2, flipped right)
    #     0x90: Fan Attack Windup   (Row 1 Col 0)
    #     0xA0: Fan Attack Swing    (Row 1 Col 1)
    #     0xB0: Fan Attack Thrust   (Row 1 Col 2)
    #     0xC0: Swoop Dive          (Row 2 Col 0)
    #     0xD0: Hurt / Hit Stagger  (Row 2 Col 2)
    #   0xEE..0xF6 (Wind / Tornado projectiles, Pal 1 Cobalt Blue + Pure White):
    #     0xEE..0xF1: 16x16 Swirling Vertical Tornado (Row 3 Col 1)
    #     0xF2..0xF5: 16x16 Horizontal Wind Gust Cone (Row 3 Col 2)
    #     0xF6:       8x8 Small Wind Swirl Puff (Row 3 Col 0)
    dt_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "daitengu-boss.png")).convert("RGBA")
    dt_w, dt_h = dt_im.size
    dt_px = dt_im.load()
    dt_cw, dt_ch = dt_w / 192.0, dt_h / 108.0

    def daitengu_sample_grid(x0, y0, x1, y1, wind=False, flip_h=False):
        sw, sh = x1 - x0, y1 - y0
        g = [[0] * sw for _ in range(sh)]
        for ly in range(sh):
            sy = int((y0 + ly + 0.5) * dt_ch)
            for lx in range(sw):
                sx = int((x0 + lx + 0.5) * dt_cw)
                r, gr, b, a = dt_px[sx, sy]
                if a < 128:
                    c = 0
                elif wind:
                    c = 3 if (r > 195 and gr > 195 and b > 195) else 2
                else:
                    if r < 45 and gr < 45 and b < 45:
                        c = 1  # black outline
                    elif r > 140 and gr < 85:
                        c = 2  # crimson red body/face/fan
                    else:
                        c = 3  # white wings/robe/beard + gold eye/fan-hilt highlight
                g[ly][sw - 1 - lx if flip_h else lx] = c
        return g

    def daitengu_pose_32x32(base_idx, x0, y0, x1, y1, ox, oy, flip_h=False):
        sub = daitengu_sample_grid(x0, y0, x1, y1, wind=False, flip_h=flip_h)
        canvas = [[0] * 32 for _ in range(32)]
        for ly, row in enumerate(sub):
            for lx, val in enumerate(row):
                if 0 <= oy + ly < 32 and 0 <= ox + lx < 32:
                    canvas[oy + ly][ox + lx] = val
        for r in range(4):
            for col in range(4):
                tile = [canvas[r * 8 + py][col * 8 : (col + 1) * 8] for py in range(8)]
                pt1[base_idx + r * 4 + col] = encode_tile(tile)

    daitengu_pose_32x32(0x60,  47,  2,  71, 26, ox=4, oy=6,  flip_h=True)   # Hover Wings UP
    daitengu_pose_32x32(0x70,  73,  5,  99, 25, ox=3, oy=9,  flip_h=True)   # Hover Wings MID
    daitengu_pose_32x32(0x80, 101,  5, 125, 25, ox=4, oy=9,  flip_h=True)   # Hover Wings DOWN
    daitengu_pose_32x32(0x90,  50, 28,  69, 54, ox=6, oy=4,  flip_h=False)  # Fan Attack Raise
    daitengu_pose_32x32(0xA0,  73, 35,  97, 54, ox=4, oy=11, flip_h=False)  # Fan Attack Swing
    daitengu_pose_32x32(0xB0, 100, 35, 129, 54, ox=2, oy=11, flip_h=False)  # Fan Attack Thrust
    daitengu_pose_32x32(0xC0,  48, 59,  71, 78, ox=5, oy=7,  flip_h=False)  # Swoop Dive
    daitengu_pose_32x32(0xD0,  96, 61, 120, 81, ox=4, oy=8,  flip_h=False)  # Hurt / Hit Stagger

    def daitengu_wind_16x16(base_idx, x0, y0, x1, y1, ox, oy):
        sub = daitengu_sample_grid(x0, y0, x1, y1, wind=True, flip_h=False)
        canvas = [[0] * 16 for _ in range(16)]
        for ly, row in enumerate(sub):
            for lx, val in enumerate(row):
                if 0 <= oy + ly < 16 and 0 <= ox + lx < 16:
                    canvas[oy + ly][ox + lx] = val
        for r in range(2):
            for col in range(2):
                tile = [canvas[r * 8 + py][col * 8 : (col + 1) * 8] for py in range(8)]
                pt1[base_idx + r * 2 + col] = encode_tile(tile)

    daitengu_wind_16x16(0xEE,  77, 89,  91, 102, ox=1, oy=2)  # Swirling Vertical Tornado (14x13)
    daitengu_wind_16x16(0xF2, 100, 87, 116, 102, ox=0, oy=1)  # Horizontal Wind Gust Cone (16x15)
    pt1[0xF6] = encode_tile(daitengu_sample_grid(56, 91, 64, 99, wind=True, flip_h=False))  # 8x8 Wind Puff

    # CHR1 Bank 2 (4KB PT1 alt): Yuki-Onna (Pal 1: Black/Cobalt Blue/Pure White)
    # All non-boss tiles (0x00..0x5F, 0xE0..0xFF) stay identical to Bank 1.
    pt1_yuki = list(pt1)
    sengoku_boss_32x32(0x60, "yukionna_moving.png", dark_thresh=40, bright_thresh=180, target_pt=pt1_yuki, preserve_dark=True)
    sengoku_boss_32x32(0x70, "yukionna_atk.png", dark_thresh=40, bright_thresh=180, target_pt=pt1_yuki, preserve_dark=True)

    # CHR1 Bank 3 (4KB PT1 alt 2): Tsuchigumo dangling spider boss (Pal 3: Black/Gold/White)
    # 0x60..0x8F: 3-frame walking/scuttling animation; 0x90..0x9F: web-spit attack pose;
    # 0xA0: circular white spider web projectile; 0xA1..0xA2: vertical dangling silk string.
    pt1_tsuchi = list(pt1)

    def tsuchigumo_32x32(base_idx, filename):
        im = Image.open(os.path.join(SENGOKU_DIR, filename)).convert("RGBA")
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        w, h = im.size
        px = im.load()

        def cls(r, g, b, a):
            if a < 128 or (r > 250 and g > 250 and b > 250):
                return 0
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 45:
                return 1  # black outline / leg creases
            if r > 180 and g > 180 and b > 180:
                return 3  # white fangs
            if r >= 150 and g < 75 and b < 50:
                return 4  # red eyes / leg tips / abdomen stripes -> highlight
            return 2      # golden-amber spider body & legs

        cxs, cys = [], []
        for y in range(h):
            for x in range(w):
                if cls(*px[x, y]) in (2, 3, 4):
                    cxs.append(x)
                    cys.append(y)
        pad = max(1, w // 48)
        im = im.crop((max(0, min(cxs) - pad), max(0, min(cys) - pad),
                      min(w, max(cxs) + 1 + pad), min(h, max(cys) + 1 + pad)))
        w, h = im.size
        px = im.load()
        scale = min(32.0 / w, 32.0 / h)
        nw = max(1, min(32, round(w * scale)))
        nh = max(1, min(32, round(h * scale)))
        ox = (32 - nw) // 2
        oy = (32 - nh) // 2
        grid = [[0] * 32 for _ in range(32)]
        for ty in range(nh):
            y0 = int(ty * h / nh)
            y1 = max(y0 + 1, int((ty + 1) * h / nh))
            for tx in range(nw):
                x0 = int(tx * w / nw)
                x1 = max(x0 + 1, int((tx + 1) * w / nw))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}
                for sy in range(y0, min(h, y1)):
                    for sx in range(x0, min(w, x1)):
                        cnt[cls(*px[sx, sy])] += 1
                tot = (y1 - y0) * (x1 - x0)
                fg = cnt[1] + cnt[2] + cnt[3] + cnt[4]
                if fg * 2 < tot:
                    continue
                if cnt[3] * 3 >= fg or cnt[4] * 3 >= fg:
                    grid[oy + ty][ox + tx] = 3
                elif cnt[2] >= cnt[1]:
                    grid[oy + ty][ox + tx] = 2
                else:
                    grid[oy + ty][ox + tx] = 1
        for r in range(4):
            for col in range(4):
                tile = [grid[r * 8 + py][col * 8 : (col + 1) * 8] for py in range(8)]
                pt1_tsuchi[base_idx + r * 4 + col] = encode_tile(tile)

    tsuchigumo_32x32(0x60, "tsuchigumo_walk0.png")
    tsuchigumo_32x32(0x70, "tsuchigumo_walk1.png")
    tsuchigumo_32x32(0x80, "tsuchigumo_walk2.png")
    tsuchigumo_32x32(0x90, "tsuchigumo_atk.png")
    # 0xFA (R5, safe from MMC3 R4 48x48 boss pose swaps) & 0xA0 (preview):
    # Bold dark-outlined spinning spider-web projectile (Pal 1: 1=black, 2=cobalt blue, 3=white)
    _web_proj = encode_tile(parse_8x8([
        "..1331..",
        ".132231.",
        "13233231",
        "32311323",
        "32311323",
        "13233231",
        ".132231.",
        "..1331..",
    ]))
    pt1_tsuchi[0xA0] = _web_proj
    pt1_tsuchi[0xFA] = _web_proj
    # 0xA1..0xA2: Vertical dangling spider silk string (2 alternating organic strands)
    pt1_tsuchi[0xA1] = encode_tile(parse_8x8([
        "...3....",
        "...32...",
        "...3....",
        "..23....",
        "...3....",
        "...3....",
        "...32...",
        "...3....",
    ]))
    pt1_tsuchi[0xA2] = encode_tile(parse_8x8([
        "...3....",
        "..23....",
        "...3....",
        "...32...",
        "...3....",
        "...3....",
        "..23....",
        "...3....",
    ]))

    # CHR1 Bank 4 (4KB PT1 alt 3): Oni Boss (Pal 0: Black/Red/Cream) + Club Smash Wave (Pal 3)
    # 0x60..0xDF: 8 Oni poses (idle, walk1-3, jump, fall, smash windup, smash impact)
    # 0xEE..0xF9: 3 x 16x16 Club Smash Ground Wave frames (4 tiles each, TL/TR/BL/BR)
    # 0xFA: 8x8 diagonal rising rock projectile (ejected left & right on jump landing)
    pt1_oni = list(pt1)

    def oni_32x32(base_idx, filename):
        im = Image.open(os.path.join(SENGOKU_DIR, filename)).convert("RGBA")
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        w, h = im.size
        px = im.load()

        def cls(r, g, b, a):
            if a < 128 or (r > 250 and g > 250 and b > 250):
                return 0
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 45:
                return 1  # black hair / outline / eyebrows
            if g >= 95:
                return 3  # golden horns / club / loincloth / fangs
            if r >= 110 and g < 95:
                return 2  # crimson red Oni skin
            return 1

        scale = min(32.0 / w, 32.0 / h)
        nw = max(1, min(32, round(w * scale)))
        nh = max(1, min(32, round(h * scale)))
        ox = (32 - nw) // 2
        oy = 32 - nh
        grid = [[0] * 32 for _ in range(32)]
        for ty in range(nh):
            y0 = int(ty * h / nh)
            y1 = max(y0 + 1, int((ty + 1) * h / nh))
            for tx in range(nw):
                x0 = int(tx * w / nw)
                x1 = max(x0 + 1, int((tx + 1) * w / nw))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(y0, min(h, y1)):
                    for sx in range(x0, min(w, x1)):
                        cnt[cls(*px[sx, sy])] += 1
                tot = (y1 - y0) * (x1 - x0)
                fg = cnt[1] + cnt[2] + cnt[3]
                if fg * 2 < tot:
                    continue
                if cnt[3] * 3 >= fg:
                    grid[oy + ty][ox + tx] = 3
                elif cnt[2] >= cnt[1]:
                    grid[oy + ty][ox + tx] = 2
                else:
                    grid[oy + ty][ox + tx] = 1
        for r in range(4):
            for col in range(4):
                tile = [grid[r * 8 + py][col * 8 : (col + 1) * 8] for py in range(8)]
                pt1_oni[base_idx + r * 4 + col] = encode_tile(tile)

    def oni_wave_16x16(base_idx, filename):
        im = Image.open(os.path.join(SENGOKU_DIR, filename)).convert("RGBA")
        w, h = im.size  # 48x48 bottom-aligned preserving relative heights across the 3 frames
        px = im.load()

        def cls(r, g, b, a):
            if a < 128 or (r > 250 and g > 250 and b > 250):
                return 0
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 45:
                return 1
            if lum >= 185:
                return 3  # cream/white foam crest
            return 2      # golden-ochre earth wave

        grid = [[0] * 16 for _ in range(16)]
        for ty in range(16):
            y0, y1 = ty * 3, (ty + 1) * 3
            for tx in range(16):
                x0, x1 = tx * 3, (tx + 1) * 3
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(y0, y1):
                    for sx in range(x0, x1):
                        cnt[cls(*px[sx, sy])] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                if fg < 4:
                    continue
                if cnt[3] * 3 >= fg:
                    grid[ty][tx] = 3
                elif cnt[2] >= cnt[1]:
                    grid[ty][tx] = 2
                else:
                    grid[ty][tx] = 1
        pt1_oni[base_idx + 0] = encode_tile([row[:8] for row in grid[:8]])
        pt1_oni[base_idx + 1] = encode_tile([row[8:] for row in grid[:8]])
        pt1_oni[base_idx + 2] = encode_tile([row[:8] for row in grid[8:]])
        pt1_oni[base_idx + 3] = encode_tile([row[8:] for row in grid[8:]])

    for idx in range(8):
        oni_32x32(0x60 + idx * 0x10, f"oni_{idx}.png")
    for idx in range(3):
        oni_wave_16x16(0xEE + idx * 4, f"oni_wave{idx}.png")
    # 0xFA: Earthen rock/debris projectile ejected diagonally on Oni jump landing (Pal 3)
    pt1_oni[0xFA] = encode_tile(parse_8x8([
        "..232...",
        ".23322..",
        "2322221.",
        "2221222.",
        ".22221..",
        "..1221..",
        "........",
        "........",
    ]))

    # --- Bank 5 (PT1 Gashadokuro): 48x16 spiky lance-tipped femur bone (0xE0..0xEB) ---
    pt1_gasha = list(pt1)
    femur_im = Image.open(os.path.join(REPO_ROOT, "assets", "femur.png")).convert("RGBA")
    fpx = femur_im.load()
    fw, fh = femur_im.size
    fx0, fx1, fy0, fy1 = fw, 0, fh, 0
    for y in range(fh):
        for x in range(fw):
            if fpx[x, y][3] > 128:
                if x < fx0: fx0 = x
                if x > fx1: fx1 = x
                if y < fy0: fy0 = y
                if y > fy1: fy1 = y
    # Flip horizontally so the spiky lance tip points LEFT (toward left wall!)
    fcrop = femur_im.crop((fx0, fy0, fx1 + 1, fy1 + 1)).transpose(Image.FLIP_LEFT_RIGHT)
    fcw, fch = fcrop.size
    fscale = min(48.0 / fcw, 16.0 / fch)
    fnw, fnh = max(1, int(round(fcw * fscale))), max(1, int(round(fch * fscale)))
    fsc = fcrop.resize((fnw, fnh), Image.NEAREST)
    fcanv = Image.new("RGBA", (48, 16), (0, 0, 0, 0))
    fcanv.paste(fsc, (0, (16 - fnh) // 2))
    fcpx = fcanv.load()
    fgrid = [[0] * 48 for _ in range(16)]
    for y in range(16):
        for x in range(48):
            r, g, b, a = fcpx[x, y]
            if a < 128:
                fgrid[y][x] = 0
            else:
                lum = (r * 30 + g * 59 + b * 11) // 100
                if lum < 60:
                    fgrid[y][x] = 1
                elif lum < 215:
                    fgrid[y][x] = 2
                else:
                    fgrid[y][x] = 3
    for row in range(2):
        for col in range(6):
            tile = [fgrid[row * 8 + py][col * 8 : (col + 1) * 8] for py in range(8)]
            pt1_gasha[0xE0 + row * 6 + col] = encode_tile(tile)

    # --- Banks 6 & 7 (PT0 Gashadokuro IDLE & ROAR): Full-height 13x21 (104x168px) giant skeleton ---
    # Preserves all HUD/arena tiles ($00, $02, $04..$05, $09..$0A, $10..$1F), decorations ($80..$8F),
    # and uppercase banner/HUD characters ($20, $21, $2E, $30..$3A, $41..$5A).
    gasha_im = Image.open(os.path.join(REPO_ROOT, "assets", "gashadokuro.png")).convert("RGBA")
    g_poses = [gasha_im.crop((i * 64, 0, (i + 1) * 64, 64)) for i in range(3)]
    GASHA_TW, GASHA_TH = 13, 21

    def gasha_quantize(pose_im):
        pw, ph = pose_im.size
        ppx = pose_im.load()
        x0, x1, y0, y1 = pw, 0, ph, 0
        for y in range(ph):
            for x in range(pw):
                if ppx[x, y][3] > 128:
                    if x < x0: x0 = x
                    if x > x1: x1 = x
                    if y < y0: y0 = y
                    if y > y1: y1 = y
        crop = pose_im.crop((x0, y0, x1 + 1, y1 + 1))
        cw, ch = crop.size
        nh = GASHA_TH * 8
        nw = min(GASHA_TW * 8, int(round(cw * (nh / ch))))
        sc = crop.resize((nw, nh), Image.NEAREST)
        canv = Image.new("RGBA", (GASHA_TW * 8, GASHA_TH * 8), (0, 0, 0, 0))
        canv.paste(sc, (GASHA_TW * 8 - nw, 0))  # Right-aligned against right wall
        cpx = canv.load()
        grid = [[0] * (GASHA_TW * 8) for _ in range(GASHA_TH * 8)]
        for y in range(GASHA_TH * 8):
            for x in range(GASHA_TW * 8):
                r, g, b, a = cpx[x, y]
                if a < 128:
                    grid[y][x] = 0
                else:
                    lum = (r * 30 + g * 59 + b * 11) // 100
                    if lum < 60:
                        grid[y][x] = 0  # Pure black 0x0F (background, eye sockets, mouth, outline)
                    elif lum < 215:
                        grid[y][x] = 2  # Warm bone beige 0x27
                    else:
                        grid[y][x] = 3  # Pure bone white 0x30
        return grid

    g_idle_grid = gasha_quantize(g_poses[0])
    g_roar_grid = gasha_quantize(g_poses[2])
    g_empty = tuple((0,) * 8 for _ in range(8))

    # Free PT0 tile slots unused during gameplay, HUD, decorations, or uppercase banners (178 slots)
    gasha_free_slots = (
        [0x01, 0x03, 0x06, 0x07, 0x08, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F]
        + list(range(0x22, 0x2E)) + [0x2F]
        + list(range(0x3B, 0x41))
        + list(range(0x5B, 0x80))
        + list(range(0x90, 0x100))
    )
    pt0_gasha_idle = list(pt0)
    pt0_gasha_roar = list(pt0)
    pair_to_slot = {}
    gasha_map = [[0] * GASHA_TW for _ in range(GASHA_TH)]
    slot_cur = 0
    for ty in range(GASHA_TH):
        for tx in range(GASHA_TW):
            t0 = tuple(tuple(g_idle_grid[ty * 8 + r][tx * 8 : tx * 8 + 8]) for r in range(8))
            t2 = tuple(tuple(g_roar_grid[ty * 8 + r][tx * 8 : tx * 8 + 8]) for r in range(8))
            if t0 == g_empty and t2 == g_empty:
                gasha_map[ty][tx] = 0
                continue
            key = (t0, t2)
            if key not in pair_to_slot:
                assert slot_cur < len(gasha_free_slots), f"Gashadokuro exceeded {len(gasha_free_slots)} free PT0 tiles"
                slot = gasha_free_slots[slot_cur]
                slot_cur += 1
                pair_to_slot[key] = slot
                pt0_gasha_idle[slot] = encode_tile([list(row) for row in t0])
                pt0_gasha_roar[slot] = encode_tile([list(row) for row in t2])
            gasha_map[ty][tx] = pair_to_slot[key]

    gasha_hdr_path = os.path.join(REPO_ROOT, "src", "gashadokuro_map.h")
    with open(gasha_hdr_path, "w") as hf:
        hf.write("/* Auto-generated by tools/generate_chr.py — 13x21 Gashadokuro BG tile map */\n")
        hf.write(f"#define GASHA_TW {GASHA_TW}\n")
        hf.write(f"#define GASHA_TH {GASHA_TH}\n")
        hf.write(f"static const unsigned char gasha_tile_map[{GASHA_TH}][{GASHA_TW}] = {{\n")
        for row in gasha_map:
            hf.write("    { " + ", ".join(f"0x{v:02X}" for v in row) + " },\n")
        hf.write("};\n")
    print(f"Generated {gasha_hdr_path} ({slot_cur}/{len(gasha_free_slots)} unique Gashadokuro BG tiles)")

    # --- Bank 8 (PT1 Nine-Tailed Fox / Tamamo-no-Mae) ---
    # Running, jumping & blue Kitsunebi fireball poses from 9-tail-fox-animations.png;
    # dedicated 3-phase tail whip animation ONLY from 9-tail-fox-whip.png.
    pt1_fox = list(pt1)
    fox_anim_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "9-tail-fox-animations.png")).convert("RGBA")
    fox_whip_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "9-tail-fox-whip.png")).convert("RGBA")

    def fox_tight_crop(im, box):
        sub = im.crop(box)
        sw, sh = sub.size
        spx = sub.load()
        x0, x1, y0, y1 = sw, 0, sh, 0
        for y in range(sh):
            for x in range(sw):
                r, g, b, a = spx[x, y]
                if a > 128 and not (r > 245 and g > 245 and b > 245):
                    if x < x0: x0 = x
                    if x > x1: x1 = x
                    if y < y0: y0 = y
                    if y > y1: y1 = y
        return sub.crop((x0, y0, x1 + 1, y1 + 1))

    def fox_quantize(crop, tw, th, align_x="center"):
        cw, ch = crop.size
        scale = min((tw * 8) / cw, (th * 8) / ch)
        nw = max(1, int(round(cw * scale)))
        nh = max(1, int(round(ch * scale)))
        ox = (tw * 8 - nw) // 2 if align_x == "center" else 0
        oy = th * 8 - nh  # bottom-aligned
        cpx = crop.load()
        grid = [[0] * (tw * 8) for _ in range(th * 8)]
        for ty in range(nh):
            sy0 = int(ty * ch / nh)
            sy1 = max(sy0 + 1, int((ty + 1) * ch / nh))
            for tx in range(nw):
                sx0 = int(tx * cw / nw)
                sx1 = max(sx0 + 1, int((tx + 1) * cw / nw))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(ch, sy1)):
                    for sx in range(sx0, min(cw, sx1)):
                        r, g, b, a = cpx[sx, sy]
                        if a < 128 or (r > 245 and g > 245 and b > 245):
                            cnt[0] += 1
                        else:
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            if lum >= 175:
                                cnt[3] += 1
                            elif lum < 38:
                                cnt[1] += 1
                            else:
                                cnt[2] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                tot = fg + cnt[0]
                if fg * 2 < tot:
                    continue
                if cnt[3] * 3 >= fg:
                    grid[oy + ty][ox + tx] = 3
                elif cnt[2] >= cnt[1]:
                    grid[oy + ty][ox + tx] = 2
                else:
                    grid[oy + ty][ox + tx] = 1
        return grid

    def fox_put_32x32(base_idx, grid):
        for r in range(4):
            for col in range(4):
                tile = [grid[r * 8 + py][col * 8 : (col + 1) * 8] for py in range(8)]
                pt1_fox[base_idx + r * 4 + col] = encode_tile(tile)

    fox_put_32x32(0x60, fox_quantize(fox_tight_crop(fox_anim_im, (419, 85, 765, 402)), 4, 4))    # Run 1
    fox_put_32x32(0x70, fox_quantize(fox_tight_crop(fox_anim_im, (822, 85, 1179, 402)), 4, 4))   # Run 2
    fox_put_32x32(0x80, fox_quantize(fox_tight_crop(fox_anim_im, (1615, 85, 1938, 402)), 4, 4))  # Jump Up
    fox_put_32x32(0x90, fox_quantize(fox_tight_crop(fox_anim_im, (2346, 85, 2658, 372)), 4, 4))  # Jump Fall (ground line stripped)
    fox_put_32x32(0xA0, fox_quantize(fox_tight_crop(fox_anim_im, (40, 861, 425, 1134)), 4, 4))   # Shoot Kitsunebi Ground
    fox_put_32x32(0xB0, fox_quantize(fox_tight_crop(fox_anim_im, (1111, 861, 1455, 1120)), 4, 4))# Shoot Kitsunebi Air
    fox_put_32x32(0xC0, fox_quantize(fox_tight_crop(fox_whip_im, (556, 431, 1016, 887)), 4, 4))  # Whip 1: Raise Tail
    fox_put_32x32(0xD0, fox_quantize(fox_tight_crop(fox_whip_im, (1088, 431, 1602, 887)), 4, 4)) # Whip 2: Arch Overhead

    # Whip 3 (Full Extended Strike): 56x32 split into 32x32 body (0xE0..0xEF) + 24x16 tip (0xF0..0xF5, rows 12..27)
    w3_grid = fox_quantize(fox_tight_crop(fox_whip_im, (1650, 431, 2487, 887)), 7, 4, "left")
    fox_put_32x32(0xE0, [row[:32] for row in w3_grid])
    for r in range(2):
        for col in range(3):
            tile = [w3_grid[12 + r * 8 + py][32 + col * 8 : 32 + (col + 1) * 8] for py in range(8)]
            pt1_fox[0xF0 + r * 3 + col] = encode_tile(tile)

    # Blue Kitsunebi Fireball projectile (16x8 = 2 tiles at 0xF6..0xF7)
    k_grid = fox_quantize(fox_tight_crop(fox_anim_im, (1711, 861, 1859, 1134)), 2, 1)
    pt1_fox[0xF6] = encode_tile([row[:8] for row in k_grid])
    pt1_fox[0xF7] = encode_tile([row[8:16] for row in k_grid])

    # --- Banks 9, 10 (PT0 Yamata-no-Orochi full-screen 26x21 BG) & Bank 11 (PT1 Orochi elemental attacks) ---
    orochi_mov_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "yamato-no-orochi-heads-moving.png")).convert("RGBA")
    orochi_atk_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "yamato-no-orochi-heads-attacking.png")).convert("RGBA")
    OROCHI_TW, OROCHI_TH = 26, 21
    OROCHI_LW, OROCHI_LH = OROCHI_TW * 4, OROCHI_TH * 4  # 104x84 logical pixels doubled to 208x168

    o_crop = fox_tight_crop(orochi_mov_im, (228, 19, 1134, 751))
    ocw, och = o_crop.size
    oscale = min(OROCHI_LW / ocw, OROCHI_LH / och)
    onw, onh = max(1, int(round(ocw * oscale))), max(1, int(round(och * oscale)))
    oox, ooy = (OROCHI_LW - onw) // 2, OROCHI_LH - onh
    osc = o_crop.resize((onw, onh), Image.NEAREST)
    ospx = osc.load()
    olgrid = [[0] * OROCHI_LW for _ in range(OROCHI_LH)]
    for y in range(onh):
        for x in range(onw):
            r, g, b, a = ospx[x, y]
            if a < 128 or (r > 245 and g > 245 and b > 245):
                continue
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 30:
                olgrid[ooy + y][oox + x] = 0
            elif (r > 180 and g > 160) or lum >= 185:
                olgrid[ooy + y][oox + x] = 3  # white horns / glowing gold eyes
            elif r > g + 25:
                olgrid[ooy + y][oox + x] = 2  # crimson red underbelly
            else:
                olgrid[ooy + y][oox + x] = 1  # emerald dragon green
    ogrid = [[olgrid[y // 2][x // 2] for x in range(OROCHI_TW * 8)] for y in range(OROCHI_TH * 8)]

    from collections import Counter as _Counter
    o_cells = [
        tuple(tuple(ogrid[ty * 8 + r][tx * 8 : tx * 8 + 8]) for r in range(8))
        for ty in range(OROCHI_TH)
        for tx in range(OROCHI_TW)
    ]
    o_counts = _Counter(t for t in o_cells if t != g_empty)
    o_uniq = list(o_counts.keys())
    o_n = len(o_uniq)
    o_vecs = [[t[r * 2][c * 2] for r in range(4) for c in range(4)] for t in o_uniq]
    o_w = [o_counts[k] for k in o_uniq]
    o_par = list(range(o_n))

    def o_find(x):
        while o_par[x] != x:
            o_par[x] = o_par[o_par[x]]
            x = o_par[x]
        return x

    o_edges = []
    for i in range(o_n):
        vi = o_vecs[i]
        for j in range(i + 1, o_n):
            vj = o_vecs[j]
            d = 0
            for k in range(16):
                if vi[k] != vj[k]:
                    if vi[k] == 3 or vj[k] == 3:
                        d += 4
                    elif vi[k] == 0 or vj[k] == 0:
                        d += 2
                    else:
                        d += 1
            if d <= 16:
                o_edges.append((d, i, j))
    o_edges.sort()
    o_clusters = o_n
    for d, i, j in o_edges:
        if o_clusters <= 176:
            break
        ri, rj = o_find(i), o_find(j)
        if ri != rj:
            if o_w[ri] < o_w[rj]:
                ri, rj = rj, ri
            o_par[rj] = ri
            o_w[ri] += o_w[rj]
            o_clusters -= 1

    pt0_orochi0 = list(pt0)
    pt0_orochi1 = list(pt0)
    rep_to_slot = {}
    orochi_map = [[0] * OROCHI_TW for _ in range(OROCHI_TH)]
    o_slot_cur = 0
    for ty in range(OROCHI_TH):
        for tx in range(OROCHI_TW):
            t = o_cells[ty * OROCHI_TW + tx]
            if t == g_empty:
                orochi_map[ty][tx] = 0
                continue
            rep = o_uniq[o_find(o_uniq.index(t))]
            if rep not in rep_to_slot:
                assert o_slot_cur < len(gasha_free_slots), "Orochi exceeded free PT0 tiles"
                slot = gasha_free_slots[o_slot_cur]
                o_slot_cur += 1
                rep_to_slot[rep] = slot
                t_list = [list(row) for row in rep]
                pt0_orochi0[slot] = encode_tile(t_list)
                # Subtle breathing shimmer in bank 10: shift 1px vertically inside tile on non-eye pixels
                t_sh = [list(row) for row in t_list]
                has_eye = any(3 in row for row in t_list)
                if has_eye:
                    # Glow eyes brighter by swapping adjacent green/crimson edge into cream glint
                    pt0_orochi1[slot] = encode_tile(t_sh)
                else:
                    t_sh = t_list[1:] + [t_list[7]]
                    pt0_orochi1[slot] = encode_tile(t_sh)
            orochi_map[ty][tx] = rep_to_slot[rep]

    orochi_hdr_path = os.path.join(REPO_ROOT, "src", "orochi_map.h")
    with open(orochi_hdr_path, "w") as hf:
        hf.write("/* Auto-generated by tools/generate_chr.py — 26x21 full-screen Yamata-no-Orochi BG tile map */\n")
        hf.write(f"#define OROCHI_TW {OROCHI_TW}\n")
        hf.write(f"#define OROCHI_TH {OROCHI_TH}\n")
        hf.write(f"static const unsigned char orochi_tile_map[{OROCHI_TH}][{OROCHI_TW}] = {{\n")
        for row in orochi_map:
            hf.write("    { " + ", ".join(f"0x{v:02X}" for v in row) + " },\n")
        hf.write("};\n")
    print(f"Generated {orochi_hdr_path} ({o_slot_cur}/{len(gasha_free_slots)} unique Orochi BG tiles)")

    # Bank 11 (PT1 Yamata-no-Orochi): 16x16 charge aura (0x60..0x63) + 4x 16x16 elemental attacks (0x64..0x73)
    pt1_orochi = list(pt1)
    # 0x60..0x63: 16x16 glowing elemental charge ring / roaring telegraph overlay
    aura_16 = [
        "....33333333....",
        "..332222222233..",
        ".32211....11223.",
        ".321........123.",
        "321...3..3...123",
        "32...3....3...23",
        "32..3......3..23",
        "32............23",
        "32............23",
        "32..3......3..23",
        "32...3....3...23",
        "321...3..3...123",
        ".321........123.",
        ".32211....11223.",
        "..332222222233..",
        "....33333333....",
    ]
    def put_16x16_grid(bank, base, grid16):
        bank[base + 0] = encode_tile([row[:8] for row in grid16[:8]])
        bank[base + 1] = encode_tile([row[8:16] for row in grid16[:8]])
        bank[base + 2] = encode_tile([row[:8] for row in grid16[8:16]])
        bank[base + 3] = encode_tile([row[8:16] for row in grid16[8:16]])

    put_16x16_grid(pt1_orochi, 0x60, [[0 if ch == "." else int(ch) for ch in row] for row in aura_16])

    def orochi_elem_16x16(base, box, mode):
        crop = orochi_atk_im.crop(box)
        cw, ch = crop.size
        cpx = crop.load()
        grid = [[0] * 16 for _ in range(16)]
        for ty in range(16):
            sy0, sy1 = int(ty * ch / 16), max(int(ty * ch / 16) + 1, int((ty + 1) * ch / 16))
            for tx in range(16):
                sx0, sx1 = int(tx * cw / 16), max(int(tx * cw / 16) + 1, int((tx + 1) * cw / 16))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(ch, sy1)):
                    for sx in range(sx0, min(cw, sx1)):
                        r, g, b, a = cpx[sx, sy]
                        # Exclude white bg and nearby green dragon head pixels
                        if a < 128 or (r > 240 and g > 240 and b > 240) or (g > r + 25 and g > b + 25):
                            cnt[0] += 1
                        else:
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            if mode == "fire":
                                if lum < 40: cnt[1] += 1
                                elif g > 130: cnt[3] += 1
                                else: cnt[2] += 1
                            elif mode == "ice":
                                if lum < 40: cnt[1] += 1
                                elif r > 110 or g > 180: cnt[3] += 1
                                else: cnt[2] += 1
                            elif mode == "venom":
                                if lum < 35: cnt[1] += 1
                                elif r > 150 or b > 150: cnt[3] += 1
                                else: cnt[2] += 1
                            else:  # boulder
                                if lum < 35: cnt[1] += 1
                                elif lum > 140: cnt[3] += 1
                                else: cnt[2] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                if fg * 2 < fg + cnt[0]:
                    continue
                if cnt[3] >= cnt[2] and cnt[3] >= cnt[1]:
                    grid[ty][tx] = 3
                elif cnt[2] >= cnt[1]:
                    grid[ty][tx] = 2
                else:
                    grid[ty][tx] = 1
        put_16x16_grid(pt1_orochi, base, grid)

    orochi_elem_16x16(0x64, (1415, 575, 1565, 695), "fire")    # Fireball (Pal 0)
    orochi_elem_16x16(0x68, (1415, 810, 1605, 995), "ice")     # Ice Stream (Pal 1)
    orochi_elem_16x16(0x6C, (2510, 745, 2635, 905), "venom")   # Dark/Venom Orb (Pal 2)
    orochi_elem_16x16(0x70, (2505, 550, 2630, 660), "boulder") # Boulder (Pal 3)

    def put_str_grid(bank, base, rows_str, tw, th):
        grid = [[0 if ch == "." else int(ch) for ch in row] for row in rows_str]
        for r in range(th):
            for c in range(tw):
                bank[base + r * tw + c] = encode_tile(
                    [row[c * 8 : c * 8 + 8] for row in grid[r * 8 : r * 8 + 8]]
                )

    # 0x74..0x75: 8x16 emerald green dragon neck back (Pal 2: 1=black, 2=green, 3=cream scale glint)
    orochi_neck_g = [
        "..112222",
        ".1223222",
        ".1222221",
        ".1232221",
        ".1222222",
        ".1222222",
        "..123222",
        "..122221",
        "..122221",
        ".1223222",
        ".1222222",
        ".1232221",
        ".1222221",
        ".1222222",
        "..123222",
        "..122222",
    ]
    put_str_grid(pt1_orochi, 0x74, orochi_neck_g, 1, 2)

    # 0x76..0x77: 8x16 crimson ribbed dragon throat/underbelly (Pal 0: 1=black rib, 2=crimson, 3=cream ridge)
    orochi_neck_r = [
        "222221..",
        "111111..",
        "2222321.",
        "2222221.",
        "222221..",
        "111111..",
        "2222321.",
        "2222221.",
        "222221..",
        "111111..",
        "2222321.",
        "2222221.",
        "222221..",
        "111111..",
        "2222321.",
        "222221..",
    ]
    put_str_grid(pt1_orochi, 0x76, orochi_neck_r, 1, 2)

    # 0x80..0x88: 24x24 (3x3) fierce serpent-dragon head with JAWS WIDE OPEN (Pal 2, facing right/down)
    orochi_head_open = [
        ".331..331...............",
        "..1331.1331.............",
        "...13311131.............",
        "..1122222211............",
        ".1222222222211..........",
        "12222111222222111.......",
        ".122113311222222211.....",
        "..1221311222222222211...",
        ".122221122222222212221..",
        "12222222222222222222221.",
        ".1222222222111111112221.",
        "..12222221131..131.1311.",
        "..1222221..3....3...3...",
        "..1222211...............",
        "...122211...............",
        "...122211...3....3......",
        "...12221111131..1311....",
        "....12222222221112221...",
        ".....122222222222221....",
        "......1122222222211.....",
        "........111222211.......",
        "...........1111.........",
        "........................",
        "........................",
    ]
    put_str_grid(pt1_orochi, 0x80, orochi_head_open, 3, 3)

    # 0x89: 8x8 crimson open throat / gullet inside gaping jaws (Pal 0)
    orochi_maw = [
        ".111111.",
        "12222221",
        "12223221",
        "12232221",
        "1222221.",
        ".12221..",
        "..111...",
        "........",
    ]
    put_str_grid(pt1_orochi, 0x89, orochi_maw, 1, 1)

    # 0x90..0x98: 24x24 (3x3) fierce serpent-dragon head with JAWS CLAMPED SHUT (Pal 2)
    orochi_head_bite = [
        ".331..331...............",
        "..1331.1331.............",
        "...13311131.............",
        "..1122222211............",
        ".1222222222211..........",
        "12222111122222111.......",
        ".122111331222222211.....",
        "..1222111222222222211...",
        ".122222222222222212221..",
        "12222222222222222222221.",
        ".1222222222222222222221.",
        "..122222221111111112221.",
        "..122222213131131313111.",
        "...122221113131131311...",
        "...12222211111111111....",
        "....1222222222222221....",
        ".....12222222222211.....",
        "......11222222211.......",
        "........1112211.........",
        "...........11...........",
        "........................",
        "........................",
        "........................",
        "........................",
    ]
    put_str_grid(pt1_orochi, 0x90, orochi_head_bite, 3, 3)

    # --- Bank 12 (PT1 Nure-onna): 7x 32x32 poses (0x60..0xCF) + 16x16 hole (0xD0..0xD3) + 16x16 fireball (0xD4..0xD7) ---
    nure_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "nure-onna.png")).convert("RGBA")
    pt1_nure = list(pt1)

    def nure_pose_32x32(base, box, align="center"):
        crop = nure_im.crop(box)
        cw, ch = crop.size
        cpx = crop.load()
        # Tight alpha crop
        xs, ys = [], []
        for y in range(ch):
            for x in range(cw):
                if cpx[x, y][3] >= 128:
                    xs.append(x); ys.append(y)
        sub = crop.crop((min(xs), min(ys), max(xs) + 1, max(ys) + 1))
        sw, sh = sub.size
        spx = sub.load()
        scale = min(32.0 / sw, 32.0 / sh)
        nw = max(1, min(32, int(round(sw * scale))))
        nh = max(1, min(32, int(round(sh * scale))))
        ox = (32 - nw) // 2
        oy = (32 - nh) // 2
        if align == "bottom":
            oy = 32 - nh
        elif align == "top":
            oy = 0
        elif align == "right":
            ox = 32 - nw
        grid = [[0] * 32 for _ in range(32)]
        for ty in range(nh):
            sy0 = int(ty * sh / nh)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / nh))
            for tx in range(nw):
                sx0 = int(tx * sw / nw)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / nw))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 128:
                            cnt[0] += 1
                        else:
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            if lum < 40:
                                cnt[1] += 1  # jet-black hair & outlines
                            elif (r > 180 and g > 180 and b > 180) or (b > 140 and g > 135):
                                cnt[3] += 1  # ghostly white face, bright cyan belly ribs & splash
                            else:
                                cnt[2] += 1  # deep oceanic teal serpent scales
                fg = cnt[1] + cnt[2] + cnt[3]
                if fg * 2 < fg + cnt[0]:
                    continue
                if cnt[3] * 2 >= fg:
                    grid[oy + ty][ox + tx] = 3
                elif cnt[2] >= cnt[1]:
                    grid[oy + ty][ox + tx] = 2
                else:
                    grid[oy + ty][ox + tx] = 1
        for tr in range(4):
            for tc in range(4):
                pt1_nure[base + tr * 4 + tc] = encode_tile(
                    [row[tc * 8 : tc * 8 + 8] for row in grid[tr * 8 : tr * 8 + 8]]
                )

    nw_cell, nh_cell = nure_im.size[0] // 4, nure_im.size[1] // 2
    nure_pose_32x32(0x60, (0 * nw_cell, 0, 1 * nw_cell, nh_cell), "center")              # Glide horizontal
    nure_pose_32x32(0x70, (1 * nw_cell, 0, 2 * nw_cell, nh_cell), "center")              # Roar / attack
    nure_pose_32x32(0x80, (2 * nw_cell, 0, 3 * nw_cell, nh_cell), "bottom")              # Peek UP from floor
    nure_pose_32x32(0x90, (3 * nw_cell, 0, 4 * nw_cell, nh_cell), "top")                 # Peek DOWN from ceiling
    nure_pose_32x32(0xA0, (0 * nw_cell, nh_cell, 1 * nw_cell, 2 * nh_cell), "right")     # Peek OUT from wall
    nure_pose_32x32(0xB0, (1 * nw_cell, nh_cell, 2 * nw_cell, 2 * nh_cell), "center")    # Dive diagonally down
    nure_pose_32x32(0xC0, (2 * nw_cell, nh_cell, 3 * nw_cell, 2 * nh_cell), "center")    # Rise diagonally up

    # 0xD0..0xD3: 16x16 dark burrow/water portal hole (Pal 1: 1=black void, 2=blue rim, 3=white splash)
    nure_hole_16 = [
        "....3..22..3....",
        "..3.22222222.3..",
        ".32221111112223.",
        "..221111111122..",
        ".22111111111122.",
        "3211111111111123",
        "2211111111111122",
        "2211111111111122",
        "2211111111111122",
        "2211111111111122",
        "3211111111111123",
        ".22111111111122.",
        "..221111111122..",
        ".32221111112223.",
        "..3.22222222.3..",
        "....3..22..3....",
    ]
    put_str_grid(pt1_nure, 0xD0, nure_hole_16, 2, 2)

    # 0xD4..0xD7: 16x16 blazing serpent fireball (Pal 0: 1=black, 2=crimson flame, 3=gold core)
    nure_fire_16 = [
        "......22..2.....",
        "....222222......",
        "...22233222.2...",
        "..2233333222....",
        ".223333333222...",
        ".2333333333222..",
        "223333333332222.",
        "223333333333222.",
        "223333333333222.",
        "223333333332222.",
        ".2333333333222..",
        ".223333333222...",
        "..2233333222....",
        "...22233222.2...",
        "....222222......",
        "......22..2.....",
    ]
    put_str_grid(pt1_nure, 0xD4, nure_fire_16, 2, 2)

    # --- Bank 13 (PT1 Adventure Standard Enemies — mapped while boss_lock == 0) ---
    # 0x60..0x6F: Wanyudo 4x 16x16 rolling flaming wheel frames (top row of wanyudo.png)
    # 0x70..0x7F: Flying Tengu 4x 16x16 flapping frames (first 4 sprites of tengu.png)
    pt1_adv_enemies = list(pt1)
    wanyudo_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "wanyudo.png")).convert("RGBA")
    wy_cw, wy_ch = wanyudo_im.size[0] // 4, wanyudo_im.size[1] // 2
    for w_idx in range(4):
        w_base = 0x60 + w_idx * 4
        cell = wanyudo_im.crop((w_idx * wy_cw, 0, (w_idx + 1) * wy_cw, wy_ch))
        cpx = cell.load()
        xs, ys = [], []
        for y in range(wy_ch):
            for x in range(wy_cw):
                r, g, b, a = cpx[x, y]
                if a >= 128 and not (r > 245 and g > 245 and b > 245):
                    xs.append(x); ys.append(y)
        sub = cell.crop((min(xs), min(ys), max(xs) + 1, max(ys) + 1))
        sw, sh = sub.size
        spx = sub.load()
        grid = [[0] * 16 for _ in range(16)]
        for ty in range(16):
            sy0 = int(ty * sh / 16)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / 16))
            for tx in range(16):
                sx0 = int(tx * sw / 16)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / 16))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 128 or (r > 245 and g > 245 and b > 245):
                            cnt[0] += 1
                        else:
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            if lum < 40: cnt[1] += 1
                            elif g > 110 or lum >= 145: cnt[3] += 1
                            else: cnt[2] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                total = fg + cnt[0]
                if fg * 2 < total: continue
                in_face = (5 <= tx <= 10 and 5 <= ty <= 10)
                if in_face and cnt[3] * 3 >= total: grid[ty][tx] = 3
                elif cnt[3] >= cnt[2] and cnt[3] >= cnt[1]: grid[ty][tx] = 3
                elif cnt[2] * 2 >= cnt[1]: grid[ty][tx] = 2
                else: grid[ty][tx] = 1
        w_faces = (
            ((6, 7), (9, 7), (7, 9), (8, 9)),
            ((6, 7), (8, 6), (7, 9), (8, 9)),
            ((6, 8), (8, 6), (8, 9), (9, 8)),
            ((6, 6), (9, 7), (7, 9), (8, 9)),
        )
        for fx, fy in w_faces[w_idx]:
            grid[fy][fx] = 1
        put_16x16_grid(pt1_adv_enemies, w_base, grid)

    # Flying Tengu enemy (first 4 sprites of assets/reference/tengu.png) -> 0x70..0x7F
    tengu_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "tengu.png")).convert("RGBA")
    tengu_frames = (
        ((879,  69, 1043, 235), 0, (5, 7)),  # 0x70: Wings UP
        ((1133, 92, 1322, 227), 3, (5, 7)),  # 0x74: Wings MID
        ((1406, 105, 1569, 261), 1, (5, 5)), # 0x78: Wings DOWN
        ((1668, 75, 1836, 235), 0, (5, 7)),  # 0x7C: Wings UP (recovery)
    )
    for t_idx, (tbox, oy_pref, eye_xy) in enumerate(tengu_frames):
        sub = tengu_im.crop(tbox)
        sw, sh = sub.size
        spx = sub.load()
        # Keep consistent scale relative to ~168px body so Tengu stays steady while wings flap!
        scale = min(16.0 / max(sw, 168.0), 16.0 / max(sh, 166.0))
        nw = max(1, min(16, int(round(sw * scale))))
        nh = max(1, min(16, int(round(sh * scale))))
        ox = (16 - nw) // 2
        oy = min(16 - nh, oy_pref)
        grid = [[0] * 16 for _ in range(16)]
        for ty in range(nh):
            sy0 = int(ty * sh / nh)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / nh))
            for tx in range(nw):
                sx0 = int(tx * sw / nw)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / nw))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 128:
                            cnt[0] += 1
                        else:
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            if lum < 55:
                                cnt[1] += 1  # black outline, hair cap, fierce eye
                            elif r > 175 and g > 175 and b > 175:
                                cnt[3] += 1  # pure white flapping wings & beard
                            else:
                                cnt[2] += 1  # crimson red face, nose & body
                fg = cnt[1] + cnt[2] + cnt[3]
                total = fg + cnt[0]
                if fg * 2 < total:
                    continue
                if cnt[3] * 3 >= fg * 2:
                    grid[oy + ty][ox + tx] = 3
                elif cnt[2] * 3 >= fg:
                    grid[oy + ty][ox + tx] = 2
                elif cnt[3] >= cnt[1]:
                    grid[oy + ty][ox + tx] = 3
                else:
                    grid[oy + ty][ox + tx] = 1
        grid[eye_xy[1]][eye_xy[0]] = 1
        put_16x16_grid(pt1_adv_enemies, 0x70 + t_idx * 4, grid)

    # Hooded Shadow Archer Sentry (EN_SENTRY): 2x 16x16 hero-sized poses at 0xC0..0xC7 in Bank 13 (Pal 1: Black/Cobalt/White)
    sentry_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "sentry-enemy.png")).convert("RGBA")
    sentry_boxes = [
        (312, 215, 1129, 1297),   # 0xC0..0xC3: Standing hooded archer holding bow left
        (1511, 120, 2761, 1297),  # 0xC4..0xC7: Battle stance drawing bow & aiming arrow left
    ]
    for s_idx, s_box in enumerate(sentry_boxes):
        sub = sentry_im.crop(s_box)
        sw, sh = sub.size
        spx = sub.load()
        scale = min(16.0 / sw, 16.0 / sh)
        nw = max(1, min(16, int(round(sw * scale))))
        nh = max(1, min(16, int(round(sh * scale))))
        ox = (16 - nw) // 2
        oy = 16 - nh  # bottom-aligned to platform feet
        grid = [[0] * 16 for _ in range(16)]
        for ty in range(nh):
            sy0 = int(ty * sh / nh)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / nh))
            for tx in range(nw):
                sx0 = int(tx * sw / nw)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / nw))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 128 or (r > 245 and g > 245 and b > 245):
                            cnt[0] += 1
                            continue
                        lum = 0.299 * r + 0.587 * g + 0.114 * b
                        if lum < 40:
                            cnt[1] += 1  # black outline & deep hood shadow
                        elif lum >= 162 or (r > 185 and g > 135):
                            cnt[3] += 1  # white shinobi mask, hands, arrow tip, bowstring, quiver fletchings
                        else:
                            cnt[2] += 1  # deep indigo/cobalt hooded cloak, bow, sash
                fg = cnt[1] + cnt[2] + cnt[3]
                tot = fg + cnt[0]
                if fg * 3 < tot:
                    continue
                if cnt[3] * 3 >= fg:
                    grid[oy + ty][ox + tx] = 3
                elif cnt[2] * 3 >= fg:
                    grid[oy + ty][ox + tx] = 2
                else:
                    grid[oy + ty][ox + tx] = 1
        # Crisp white shinobi face mask under hood (+ gleaming arrow shaft/tip when drawing!)
        if s_idx == 0:
            grid[4][6] = 3; grid[4][7] = 3
        else:
            grid[4][7] = 3; grid[4][8] = 3
            grid[6][0] = 3; grid[6][1] = 3; grid[6][2] = 3; grid[6][3] = 3; grid[6][4] = 3; grid[6][5] = 3
        put_16x16_grid(pt1_adv_enemies, 0xC0 + s_idx * 4, grid)

    # --- Floating Powerup Pickup Name Banners (0x80..0xB5: 9 x 6 tiles = 54 tiles) ---
    # Written into BOTH pt1 (Arcade) and pt1_adv_enemies (Adventure traversal) AFTER all boss
    # banks have already cloned pt1, so zero boss tiles are affected.
    PUP_MINI_FONT = {
        'A': [".#.", "#.#", "###", "#.#", "#.#"],
        'B': ["##.", "#.#", "##.", "#.#", "##."],
        'C': [".##", "#..", "#..", "#..", ".##"],
        'D': ["##.", "#.#", "#.#", "#.#", "##."],
        'E': ["###", "#..", "##.", "#..", "###"],
        'G': [".###", "#...", "#.##", "#..#", ".###"],
        'H': ["#.#", "#.#", "###", "#.#", "#.#"],
        'I': ["#", "#", "#", "#", "#"],
        'K': ["#.#", "#.#", "##.", "#.#", "#.#"],
        'L': ["#..", "#..", "#..", "#..", "###"],
        'M': ["#...#", "##.##", "#.#.#", "#...#", "#...#"],
        'N': ["#..#", "##.#", "#.##", "#..#", "#..#"],
        'O': [".#.", "#.#", "#.#", "#.#", ".#."],
        'P': ["##.", "#.#", "##.", "#..", "#.."],
        'R': ["##.", "#.#", "##.", "#.#", "#.#"],
        'S': [".##", "#..", ".#.", "..#", "##."],
        'T': ["###", ".#.", ".#.", ".#.", ".#."],
        'U': ["#.#", "#.#", "#.#", "#.#", "###"],
        'W': ["#...#", "#...#", "#.#.#", "##.##", "#...#"],
        '+': ["...", ".#.", "###", ".#.", "..."],
        '1': [".#", "##", ".#", ".#", ".#"],
    }
    PUP_LABEL_STRINGS = [
        "MIRROR SHIELD",  # 1: PUP_SHIELD   (0x80..0x85)
        "TENGU WINGS",    # 2: PUP_WINGS    (0x86..0x8B)
        "BOMB ARROWS",    # 3: PUP_BOMB     (0x8C..0x91)
        "BOLT ARROWS",    # 4: PUP_BOLT     (0x92..0x97)
        "PRISM ARROWS",   # 5: PUP_RICOCHET (0x98..0x9D)
        "DRILL ARROWS",   # 6: PUP_DRILL    (0x9E..0xA3)
        "BRAMBLE",        # 7: PUP_BRAMBLE  (0xA4..0xA9)
        "SHADOW CLOAK",   # 8: PUP_CLOAK    (0xAA..0xAF)
        "+1 HEART",       # 9: PUP_HEART    (0xB0..0xB5)
    ]

    def render_pup_label_tiles(text):
        def measure(sp_w):
            w = 0
            for idx_c, ch in enumerate(text):
                if ch == ' ':
                    w += sp_w
                else:
                    if idx_c > 0 and text[idx_c - 1] != ' ':
                        w += 1
                    w += len(PUP_MINI_FONT[ch][0])
            return w

        sp_w = 3 if measure(3) <= 46 else 2
        tw_px = measure(sp_w)
        assert tw_px <= 46, f"Powerup label '{text}' too wide ({tw_px}px > 46px)"
        fg = [[0] * 48 for _ in range(8)]
        cx = (48 - tw_px) // 2
        for idx_c, ch in enumerate(text):
            if ch == ' ':
                cx += sp_w
                continue
            if idx_c > 0 and text[idx_c - 1] != ' ':
                cx += 1
            glyph = PUP_MINI_FONT[ch]
            gw = len(glyph[0])
            for gy in range(5):
                for gx in range(gw):
                    if glyph[gy][gx] == '#':
                        fg[1 + gy][cx + gx] = 1
            cx += gw
        # Build 48x8 2bpp grid: 3 = bright text, 1 = crisp 1px black outline, 2 = colored accent underline
        grid = [[0] * 48 for _ in range(8)]
        for y in range(8):
            for x in range(48):
                if fg[y][x]:
                    grid[y][x] = 3
                else:
                    nbr = False
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = y + dy, x + dx
                            if 0 <= ny < 8 and 0 <= nx < 48 and fg[ny][nx]:
                                nbr = True
                                break
                        if nbr:
                            break
                    if nbr:
                        grid[y][x] = 1
        # Accent colored bottom highlight row directly beneath letters (y=7 where y=6 is black outline)
        for x in range(48):
            if grid[6][x] == 1 and grid[5][x] == 3:
                grid[7][x] = 2
        tiles = []
        for t in range(6):
            tile = [grid[py][t * 8 : (t + 1) * 8] for py in range(8)]
            tiles.append(encode_tile(tile))
        return tiles

    pup_lbl_tiles_all = [render_pup_label_tiles(lbl_text) for lbl_text in PUP_LABEL_STRINGS]
    for lbl_i, lbl_tiles in enumerate(pup_lbl_tiles_all):
        base_slot = 0x80 + lbl_i * 6
        for t_off, t_bytes in enumerate(lbl_tiles):
            pt1_adv_enemies[base_slot + t_off] = t_bytes

    # --- 6-Frame Zone-to-Zone Teleportation Beam (CHR1 Bank 20 pt1_tele) ---
    # Moved to its own dedicated PT1 bank (Bank 20, switched in during adv.clear == 2)
    # so Bank 13 (pt1_adv_enemies) and Bank 19 (pt1_arcade) share the exact same 51-tile
    # Special Arrows Flight + Impact atlas at 0xC8..0xDF, 0xEB..0xFC, 0xB6..0xBE!
    pt1_tele = list(pt1_adv_enemies)
    tele_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "teleportation.png")).convert("RGBA")
    tele_px = tele_im.load()
    tele_w, tele_h = tele_im.size
    tele_bot_y = 1228.0
    tele_scale = 14.0

    def quant_tele_box(cx, y_bot, nw, nh, mirror_h=True, boost_spark=False):
        x0 = cx - (nw * tele_scale) / 2.0
        y0 = y_bot - nh * tele_scale
        grid = [[0] * nw for _ in range(nh)]
        for ty in range(nh):
            sy0 = max(0, int(y0 + ty * tele_scale))
            sy1 = min(tele_h, max(sy0 + 1, int(y0 + (ty + 1) * tele_scale)))
            for tx in range(nw):
                sx0 = max(0, int(x0 + tx * tele_scale))
                sx1 = min(tele_w, max(sx0 + 1, int(x0 + (tx + 1) * tele_scale)))
                c0 = c2 = c3 = 0
                for sy in range(sy0, sy1):
                    for sx in range(sx0, sx1):
                        r, g, b, a = tele_px[sx, sy]
                        if a < 80:
                            c0 += 1
                        elif (r > 175 and g > 210) or (g > 170 and b > 220):
                            c3 += 1
                        else:
                            c2 += 1
                fg = c2 + c3
                tot = fg + c0
                if fg * (6 if boost_spark else 4) < tot:
                    grid[ty][tx] = 0
                elif c3 * 2 >= fg:
                    grid[ty][tx] = 3
                else:
                    grid[ty][tx] = 2
        if mirror_h:
            for y in range(nh):
                for x in range(nw // 2):
                    grid[y][nw - 1 - x] = grid[y][x]
        return grid

    def slice_tile(g, r, c):
        return [[g[r * 8 + y][c * 8 + x] for x in range(8)] for y in range(8)]

    # F0: 16x16 bottom-left 8x8 -> 0xC8
    tf0 = quant_tele_box(253.5, tele_bot_y, 16, 16, mirror_h=True)
    pt1_tele[0xC8] = encode_tile(slice_tile(tf0, 1, 0))

    # F1: 16x40 left column (5 rows top-to-bottom) -> 0xC9..0xCD
    tf1 = quant_tele_box(765.0, tele_bot_y, 16, 40, mirror_h=True)
    for tr in range(5):
        pt1_tele[0xC9 + tr] = encode_tile(slice_tile(tf1, tr, 0))

    # F2: 32x16 base left 16x16 (4 tiles) -> 0xCE..0xD1; 16x16 repeating shaft left 8x16 (2 tiles) -> 0xD2..0xD3
    tf2_base = quant_tele_box(1276.0, tele_bot_y, 32, 16, mirror_h=True)
    for tr in range(2):
        for tc in range(2):
            pt1_tele[0xCE + tr * 2 + tc] = encode_tile(slice_tile(tf2_base, tr, tc))
    tf2_shaft = quant_tele_box(1276.0, tele_bot_y - 16 * tele_scale, 16, 16, mirror_h=True)
    pt1_tele[0xD2] = encode_tile(slice_tile(tf2_shaft, 0, 0))
    pt1_tele[0xD3] = encode_tile(slice_tile(tf2_shaft, 1, 0))

    # F3: 32x64 swirling-ring pillar left half -> 10 tiles (0xD4..0xDD)
    tf3 = quant_tele_box(1784.0, tele_bot_y, 32, 64, mirror_h=True)
    tele_f3_rc = [(0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (6, 0), (6, 1), (7, 0), (7, 1)]
    for ti, (tr, tc) in enumerate(tele_f3_rc):
        pt1_tele[0xD4 + ti] = encode_tile(slice_tile(tf3, tr, tc))

    # F5: crisp star sparkles -> 0xDE (5x5 star), 0xDF (3x3 twinkle)
    pt1_tele[0xDE] = encode_tile(parse_8x8([
        "........",
        "...2....",
        "..232...",
        ".23332..",
        "..232...",
        "...2....",
        "........",
        "........",
    ]))
    pt1_tele[0xDF] = encode_tile(parse_8x8([
        "........",
        "........",
        "...2....",
        "..232...",
        "...2....",
        "........",
        "........",
        "........",
    ]))

    # F4: 24x56 dissolving vertical streaks & stars (18 non-empty tiles -> 0xEE..0xFC, 0xB6..0xB8)
    tf4 = quant_tele_box(2280.0, tele_bot_y, 24, 56, mirror_h=False, boost_spark=True)
    tele_f4_rc = [
        (0, 1),
        (1, 0), (1, 1), (1, 2),
        (2, 0), (2, 2),
        (3, 0), (3, 1), (3, 2),
        (4, 0), (4, 1), (4, 2),
        (5, 0), (5, 1), (5, 2),
        (6, 0), (6, 1), (6, 2),
    ]
    tele_f4_slots = list(range(0xEE, 0xFD)) + [0xB6, 0xB7, 0xB8]
    for (tr, tc), slot in zip(tele_f4_rc, tele_f4_slots):
        pt1_tele[slot] = encode_tile(slice_tile(tf4, tr, tc))

    # --- Bank 19 (pt1_arcade) + Bank 13 (pt1_adv_enemies): Shared 5-Arrow Flight & Impact Atlas ---
    # Extracted from assets/reference/special-arrows.png (Bomb, Bolt, Ricochet Prism, Drill, Bramble):
    #   Flight (0xC8..0xDF, 24 tiles):
    #     0xC8..0xC9: Shared checkered fletching+shaft tail (H right / V up)
    #     0xCA..0xCE: Bomb head H0/H1, V0/V1, Diagonal NE (Pal 0)
    #     0xCF..0xD4: Bolt 16x8 H F0 (CF,D0), H F1 (D1,D2), V (D3), Diagonal NE (D4) (Pal 3)
    #     0xD5..0xD8: Ricochet Prism head H0/H1, V, Diagonal NE (Pal 1)
    #     0xD9..0xDC: Drill head H0/H1, V, Diagonal NE (Pal 3)
    #     0xDD..0xDF: Bramble 16x8 H (DD,DE), Diagonal/V (DF) (Pal 2)
    #   Impact & Bramble Trap (0xEB..0xFC + 0xB6..0xBE, 27 tiles):
    #     0xEB:       Bomb impact F0 flash (16x16 4-way mirrored, Pal 3)
    #     0xEC..0xEF: Bomb impact F1/F2 starburst (32x32 4-way mirrored, Pal 0 -> Pal 3)
    #     0xF0..0xF3: Bomb impact F3 smoke ring (32x32 4-way mirrored, Pal 1)
    #     0xF4:       Bolt impact F0 electric flash (16x16 4-way mirrored, Pal 3)
    #     0xF5..0xF8: Bolt impact F1 jagged lightning starburst (32x32 4-way mirrored, Pal 3)
    #     0xF9:       Bolt impact F2 dissipating sparks (16x16 4-way mirrored, Pal 3/1)
    #     0xFA:       Prism bounce sparkle burst (16x16 4-way mirrored, Pal 1)
    #     0xFB:       Prism final diamond shatter (16x16 4-way mirrored, Pal 1)
    #     0xFC:       Drill wall-bore golden spark burst (16x16 4-way mirrored, Pal 3)
    #     0xB6:       Drill stone rubble scatter (16x16 4-way mirrored, Pal 1)
    #     0xB7..0xB8: Bramble sprout vines (16x16 H-mirrored, Pal 2)
    #     0xB9..0xBC: Bramble active 16x16 thorny bush trap (2x2, Pal 2)
    #     0xBD..0xBE: Bramble despawn leaf scatter (16x16 H-mirrored, Pal 2)
    pt1_arcade = list(pt1)
    for lbl_i, lbl_tiles in enumerate(pup_lbl_tiles_all):
        base_slot = 0x80 + lbl_i * 6
        for t_off, t_bytes in enumerate(lbl_tiles):
            pt1_arcade[base_slot + t_off] = t_bytes
    sa_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "special-arrows.png")).convert("RGBA")
    sa_px = sa_im.load()

    def sa_tight_crop(box):
        x0, y0, x1, y1 = box
        xs, ys = [], []
        for y in range(y0, y1):
            for x in range(x0, x1):
                r, g, b, a = sa_px[x, y]
                if a > 128 and not (r > 246 and g > 246 and b > 246):
                    xs.append(x); ys.append(y)
        return sa_im.crop((min(xs), min(ys), max(xs) + 1, max(ys) + 1)) if xs else sa_im.crop(box)

    def sa_quant(box, gw, gh, mode="bomb", align="center"):
        sub = sa_tight_crop(box)
        sw, sh = sub.size
        spx = sub.load()
        sc = min(gw / sw, gh / sh)
        nw = max(1, min(gw, round(sw * sc)))
        nh = max(1, min(gh, round(sh * sc)))
        ox = (gw - nw) // 2 if align == "center" else (0 if align == "left" else gw - nw)
        oy = (gh - nh) // 2 if align != "bottom" else (gh - nh)
        grid = [[0] * gw for _ in range(gh)]

        def cls(r, g, b, a):
            if a < 128 or (r > 246 and g > 246 and b > 246):
                return 0
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if mode == "bomb":
                if lum < 55: return 1
                if (r > 215 and g > 165) or lum > 195: return 3
                return 2
            elif mode == "bomb_blast":
                if lum < 48: return 1
                if (r > 225 and g > 155) or lum > 205: return 3
                return 2
            elif mode == "smoke":
                if lum < 92: return 1
                if (r > 200 and g < 160) or lum > 172: return 3
                return 2
            elif mode == "bolt":
                if lum < 50: return 1
                if lum > 218 or (r > 235 and g > 208 and b > 95): return 3
                return 2
            elif mode == "prism":
                if lum < 60: return 1
                if lum > 192 or (r > 175 and g > 212): return 3
                return 2
            elif mode == "drill":
                if lum < 55: return 1
                if lum > 192 or (r > 220 and g > 192 and b > 115): return 3
                return 2
            elif mode == "bramble":
                if lum < 45: return 1
                if lum > 180 or (g > 180 and r > 125): return 3
                return 2
            return 1

        for ty in range(nh):
            y0 = int(ty * sh / nh); y1 = max(y0 + 1, int((ty + 1) * sh / nh))
            for tx in range(nw):
                x0 = int(tx * sw / nw); x1 = max(x0 + 1, int((tx + 1) * sw / nw))
                cnt = [0, 0, 0, 0]
                for sy in range(y0, min(sh, y1)):
                    for sx in range(x0, min(sw, x1)):
                        cnt[cls(*spx[sx, sy])] += 1
                tot = (y1 - y0) * (x1 - x0)
                fg = cnt[1] + cnt[2] + cnt[3]
                if fg * 3 < tot:
                    continue
                if mode in ("bolt", "bomb_blast", "prism", "smoke"):
                    if cnt[3] * 2 >= fg: grid[oy + ty][ox + tx] = 3
                    elif cnt[2] >= cnt[1]: grid[oy + ty][ox + tx] = 2
                    else: grid[oy + ty][ox + tx] = 1
                elif mode == "bramble":
                    if cnt[3] * 2 >= fg: grid[oy + ty][ox + tx] = 3
                    elif cnt[2] * 3 >= fg: grid[oy + ty][ox + tx] = 2
                    else: grid[oy + ty][ox + tx] = 1
                else:
                    if cnt[3] * 3 >= fg * 2: grid[oy + ty][ox + tx] = 3
                    elif cnt[2] >= cnt[1] and cnt[2] >= cnt[3]: grid[oy + ty][ox + tx] = 2
                    elif cnt[3] >= cnt[1]: grid[oy + ty][ox + tx] = 3
                    else: grid[oy + ty][ox + tx] = 1
        return grid

    def sa_rot90_ccw(g):
        h, w = len(g), len(g[0])
        return [[g[x][w - 1 - y] for x in range(h)] for y in range(w)]

    def sa_put(slot, grid8):
        tb = encode_tile(grid8)
        pt1_arcade[slot] = tb
        pt1_adv_enemies[slot] = tb

    # Shared Arrow Fletching + Shaft Tail (0xC8 H-right, 0xC9 V-up): bright white checkered fletching
    tail_h = parse_8x8([
        "........",
        ".313....",
        "..313...",
        "13333333",
        "11111111",
        "..313...",
        ".313....",
        "........",
    ])
    sa_put(0xC8, tail_h)
    sa_put(0xC9, sa_rot90_ccw(tail_h))

    # 1. Bomb Arrow Flight (0xCA..0xCE, Pal 0)
    sa_bomb0 = sa_quant((111, 63, 419, 315), 16, 8, "bomb")
    sa_bomb1 = sa_quant((541, 63, 886, 315), 16, 8, "bomb")
    bomb_head0 = [r[8:16] for r in sa_bomb0]
    bomb_head1 = [r[8:16] for r in sa_bomb1]
    sa_put(0xCA, bomb_head0)
    sa_put(0xCB, bomb_head1)
    sa_put(0xCC, sa_rot90_ccw(bomb_head0))
    sa_put(0xCD, sa_rot90_ccw(bomb_head1))
    sa_put(0xCE, parse_8x8([
        "......3.",
        "....2232",
        "...2322.",
        "...2221.",
        "..3121..",
        ".31.....",
        "313.....",
        ".1......",
    ]))

    # 2. Bolt Arrow Flight (0xCF..0xD4, Pal 3)
    sa_bolt0 = sa_quant((111, 352, 430, 615), 16, 8, "bolt")
    sa_bolt1 = sa_quant((545, 352, 865, 615), 16, 8, "bolt")
    sa_put(0xCF, [r[0:8] for r in sa_bolt0])
    sa_put(0xD0, [r[8:16] for r in sa_bolt0])
    sa_put(0xD1, [r[0:8] for r in sa_bolt1])
    sa_put(0xD2, [r[8:16] for r in sa_bolt1])
    sa_put(0xD3, parse_8x8([
        "....3...",
        "...32...",
        "..322...",
        "..2333..",
        "...232..",
        "...22...",
        "..32....",
        "..2.....",
    ]))
    sa_put(0xD4, parse_8x8([
        "......3.",
        "....332.",
        "...322..",
        "..233...",
        "...232..",
        "..322...",
        ".32.....",
        "2.......",
    ]))

    # 3. Ricochet Prism Arrow Flight (0xD5..0xD8, Pal 1)
    sa_prism0 = sa_quant((110, 654, 427, 915), 16, 8, "prism")
    sa_prism1 = sa_quant((555, 654, 909, 915), 16, 8, "prism")
    prism_head0 = [r[8:16] for r in sa_prism0]
    prism_head1 = [r[8:16] for r in sa_prism1]
    sa_put(0xD5, prism_head0)
    sa_put(0xD6, prism_head1)
    sa_put(0xD7, sa_rot90_ccw(prism_head0))
    sa_prism_ne = sa_quant((1031, 654, 1275, 915), 8, 8, "prism")
    sa_put(0xD8, sa_prism_ne)

    # 4. Drill Arrow Flight (0xD9..0xDC, Pal 3)
    sa_drill0 = sa_quant((110, 981, 429, 1174), 16, 8, "drill")
    sa_drill1 = sa_quant((519, 981, 837, 1174), 16, 8, "drill")
    drill_head0 = [r[8:16] for r in sa_drill0]
    drill_head1 = [r[8:16] for r in sa_drill1]
    sa_put(0xD9, drill_head0)
    sa_put(0xDA, drill_head1)
    sa_put(0xDB, sa_rot90_ccw(drill_head0))
    sa_put(0xDC, parse_8x8([
        ".....23.",
        "....322.",
        "...232..",
        "..223...",
        "..31....",
        ".31.....",
        "313.....",
        ".1......",
    ]))

    # 5. Bramble Arrow Flight (0xDD..0xDF, Pal 2)
    sa_bramb0 = sa_quant((110, 1244, 426, 1470), 16, 8, "bramble")
    sa_put(0xDD, [r[0:8] for r in sa_bramb0])
    sa_put(0xDE, [r[8:16] for r in sa_bramb0])
    sa_put(0xDF, parse_8x8([
        ".....33.",
        "....323.",
        "...232..",
        "..232...",
        ".3212...",
        ".132....",
        "313.....",
        "........",
    ]))

    # Impact Effects (4-way mirrored 16x16 / 32x32 + H-mirrored 16x16 Bramble)
    # Bomb Impact: F0 flash (0xEB), F1/F2 32x32 starburst (0xEC..0xEF), F3 32x32 smoke ring (0xF0..0xF3)
    sa_b_imp0 = sa_quant((1540, 63, 1747, 315), 16, 16, "bomb_blast")
    sa_b_imp1 = sa_quant((1883, 63, 2176, 315), 32, 32, "bomb_blast")
    sa_b_imp2 = sa_quant((2302, 63, 2594, 315), 32, 32, "smoke")
    sa_put(0xEB, slice_tile(sa_b_imp0, 0, 0))
    for qr in range(2):
        for qc in range(2):
            sa_put(0xEC + qr * 2 + qc, slice_tile(sa_b_imp1, qr, qc))
            sa_put(0xF0 + qr * 2 + qc, slice_tile(sa_b_imp2, qr, qc))

    # Bolt Impact: F0 flash (0xF4), F1 32x32 jagged lightning starburst (0xF5..0xF8), F2 fading sparks (0xF9)
    sa_l_imp0 = sa_quant((1140, 352, 1351, 615), 16, 16, "bolt")
    sa_l_imp1 = sa_quant((1429, 352, 1755, 615), 32, 32, "bolt")
    sa_put(0xF4, slice_tile(sa_l_imp0, 0, 0))
    for qr in range(2):
        for qc in range(2):
            sa_put(0xF5 + qr * 2 + qc, slice_tile(sa_l_imp1, qr, qc))
    sa_put(0xF9, parse_8x8([
        ".2......",
        "..3..2..",
        ".....3..",
        ".2......",
        "..3.2...",
        "....3...",
        "..2.....",
        "........",
    ]))

    # Ricochet Prism Impact: F0 cyan bounce burst (0xFA), F1 4-diamond shatter (0xFB)
    sa_p_imp0 = sa_quant((730, 654, 909, 915), 16, 16, "prism")
    sa_put(0xFA, slice_tile(sa_p_imp0, 0, 0))
    sa_put(0xFB, parse_8x8([
        "........",
        "..2.....",
        ".232....",
        "..2..3..",
        "........",
        "...2....",
        "........",
        "........",
    ]))

    # Drill Impact: F0 golden drill sparks (0xFC), F1 flying stone rubble (0xB6)
    sa_put(0xFC, parse_8x8([
        ".3......",
        "..23....",
        "....23..",
        ".2...33.",
        "...23333",
        "..333323",
        "....3233",
        ".....332",
    ]))
    sa_put(0xB6, parse_8x8([
        ".12.....",
        "1231....",
        ".12..2..",
        "....231.",
        ".2...1..",
        "231.....",
        ".1......",
        "........",
    ]))

    # Bramble Sprout (0xB7..0xB8 H-mirrored 16x16), Active 16x16 Bush (0xB9..0xBC), Leaf Scatter (0xBD..0xBE H-mirrored 16x16)
    sa_br_spr  = sa_quant((1060, 1244, 1313, 1470), 16, 16, "bramble", align="bottom")
    sa_br_bush = sa_quant((1393, 1244, 1771, 1470), 16, 16, "bramble", align="bottom")
    sa_br_leaf = sa_quant((1857, 1244, 2209, 1470), 16, 16, "bramble")
    sa_put(0xB7, slice_tile(sa_br_spr, 0, 0))
    sa_put(0xB8, slice_tile(sa_br_spr, 1, 0))
    for qr in range(2):
        for qc in range(2):
            sa_put(0xB9 + qr * 2 + qc, slice_tile(sa_br_bush, qr, qc))
    sa_put(0xBD, slice_tile(sa_br_leaf, 0, 0))
    sa_put(0xBE, slice_tile(sa_br_leaf, 1, 0))
    # Breakable Brick Quarter-Chunk Debris (0xBF: shared across PT1 arcade & traversal banks; rotated via H/V flip)
    sa_put(0xBF, parse_8x8([
        ".11111..",
        "1333221.",
        "1322221.",
        "1222111.",
        ".122221.",
        ".11121..",
        "...11...",
        "........",
    ]))

    # --- Bank 14 (PT0 Generic Japanese Tileset from assets/reference/japanese-tileset.png) ---
    # Used for Japanese village/citadel/temple/shrine/pagoda stages (Stages 1, 2, 3, 6, 9, 12)
    # while Bank 0 stays for Ice/Snow (Yuki-Onna), Desert, Title/Menu, and Arcade arenas.
    pt0_japan = list(pt0)
    jp_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "japanese-tileset.png")).convert("RGBA")

    def jp_quant_8x8(box, mode="warm", flip_v=False, opaque_bg=False):
        """Downsample a source tile cell from japanese-tileset.png into an 8x8 2bpp NES tile."""
        sub = jp_im.crop(box)
        sw, sh = sub.size
        spx = sub.load()
        grid = [[0] * 8 for _ in range(8)]
        for ty in range(8):
            sy0 = int(ty * sh / 8)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / 8))
            for tx in range(8):
                sx0 = int(tx * sw / 8)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / 8))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 128 or (not opaque_bg and r > 246 and g > 246 and b > 246):
                            cnt[0] += 1
                            continue
                        lum = 0.299 * r + 0.587 * g + 0.114 * b
                        if mode == "grass":
                            # Pal 1 on Forest (0F, 07 earth, 1A green, 2A bright green)
                            if lum < 36:
                                cnt[0] += 1
                            elif g > r + 15 and g > b + 15:
                                cnt[3 if g > 148 else 2] += 1
                            else:
                                cnt[1] += 1  # rich earth brown
                        elif mode == "earth":
                            # Packed earth fill: solid rich brown (1) with subtle darker soil specks (0)
                            if lum < 64:
                                cnt[0] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "stone":
                            # Cobblestone masonry (Pal 1: 0F, 00 dark grey, 10 mid grey, 30 white)
                            if lum < 68:
                                cnt[0] += 1
                            elif lum < 122:
                                cnt[1] += 1
                            elif lum < 168:
                                cnt[2] += 1
                            else:
                                cnt[3] += 1
                        elif mode == "wood":
                            # Pal 0 (0F outline, 07 warm cedar wood, 37 sunlit plank top highlight)
                            if lum < 52:
                                cnt[0] += 1
                            elif lum >= 145:
                                cnt[3] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "torii":
                            # Crimson Torii gate / red bridge (Pal 0: 0F, 07 shadow, 16 red, 37 highlight)
                            if lum < 56:
                                cnt[0] += 1
                            elif r > g + 35 and r > 125:
                                cnt[2] += 1
                            elif lum >= 155:
                                cnt[3] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "shoji":
                            # Shoji sliding screen (Pal 0: 0F outline, 07 wood frame, 37 cream paper)
                            if lum < 55:
                                cnt[0] += 1
                            elif lum < 155:
                                cnt[1] += 1
                            else:
                                cnt[3] += 1
                        elif mode == "lantern":
                            # Hanging chochin paper lantern (Pal 0: 0F, 07 rim, 16 warm band, 37 cream glow)
                            if lum < 55:
                                cnt[0] += 1
                            elif lum >= 195:
                                cnt[3] += 1
                            elif lum >= 135:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "foliage":
                            # Bamboo / Bonsai pine (Pal 1: 0F, 07 trunk, 1A green, 2A bright green)
                            if lum < 45:
                                cnt[0] += 1
                            elif g > r + 8 and g > b + 8:
                                cnt[3 if lum >= 132 else 2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "roof":
                            # Kawara tiled roof (Pal 0: 0F, 07 shadow, 16 ridge, 37 tile highlight)
                            if lum < 46:
                                cnt[0] += 1
                            elif lum < 84:
                                cnt[1] += 1
                            elif lum < 114:
                                cnt[2] += 1
                            else:
                                cnt[3] += 1
                        elif mode == "crate":
                            # Destructible cracked timber/stone block (Pal 1: 0 cracks, 1 body, 2 highlight)
                            if lum < 74:
                                cnt[0] += 1
                            elif lum < 146:
                                cnt[1] += 1
                            else:
                                cnt[2] += 1
                        else:  # "spike" / steel (Pal 2: 0F, 01/02 dark, 11/12 mid steel, 30 bright glint)
                            if lum < 48:
                                cnt[0] += 1
                            elif lum < 105:
                                cnt[1] += 1
                            elif lum < 158:
                                cnt[2] += 1
                            else:
                                cnt[3] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                tot = fg + cnt[0]
                if not opaque_bg and fg * 3 < tot:
                    val = 0
                elif opaque_bg and cnt[0] * 3 > tot * 2:
                    val = 0
                else:
                    best = max((1, 2, 3), key=lambda k: cnt[k])
                    val = best if (opaque_bg or cnt[best] > 0) else 0
                grid[7 - ty if flip_v else ty][tx] = val
        return grid

    # Solid terrain & interactive tiles — clean flat-colored NES surfaces inspired by japanese-tileset.png
    # 0x10 TILE_STONE_TOP: Grey cobblestone cap resting on flat warm brown dirt (japanese-tileset.png Tile #5)
    # Pal 1 on Stage 1: 1=0x08 dark earth/mortar, 2=0x17 warm brown dirt, 3=0x10 cobblestone grey
    jp_cobble_top = [
        [1, 3, 3, 1, 3, 3, 3, 1],
        [3, 3, 3, 1, 3, 3, 3, 3],
        [1, 3, 3, 1, 1, 3, 3, 1],
        [1, 1, 2, 1, 2, 1, 1, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 1, 2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 1, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
    ]
    pt0_japan[0x10] = encode_tile(jp_cobble_top)                                                       # TILE_STONE_TOP: Grey cobblestones on brown dirt
    # 0x11 TILE_STONE: Clean flat warm brown earth fill (minimal subtle soil flecks, zero grid noise)
    jp_earth = [[2] * 8 for _ in range(8)]
    for py_e, px_e in ((1, 2), (4, 6), (6, 3)):
        jp_earth[py_e][px_e] = 1
    pt0_japan[0x11] = encode_tile(jp_earth)                                                            # TILE_STONE: Flat warm brown earth fill
    jp_wood = jp_quant_8x8((0, 226, 213, 433), mode="wood")
    jp_wood[0] = [0, 3, 3, 3, 3, 3, 3, 0]
    jp_wood[1] = [1, 3, 1, 3, 3, 1, 3, 1]
    jp_wood[2] = [1, 1, 1, 1, 1, 1, 1, 1]
    pt0_japan[0x12] = encode_tile(jp_wood)                                                             # TILE_WOOD: Warm cedar wooden beam
    jp_bridge = jp_quant_8x8((2276, 887, 2488, 1091), mode="torii")
    jp_bridge[0] = [3, 2, 3, 2, 3, 2, 3, 2]
    pt0_japan[0x13] = encode_tile(jp_bridge)                                                           # TILE_BRIDGE: Red Japanese bridge deck
    jp_spk = jp_quant_8x8((0, 1170, 213, 1311), mode="spike")
    # Crisp gleaming 3-prong steel floor spikes on cobblestone base
    jp_spk[0] = [0, 3, 0, 0, 3, 0, 0, 3]
    jp_spk[1] = [0, 3, 2, 0, 3, 2, 0, 3]
    jp_spk[2] = [2, 3, 2, 2, 3, 2, 2, 3]
    pt0_japan[0x14] = encode_tile(jp_spk)                                                              # TILE_SPIKE_UP: Steel spikes on stone
    pt0_japan[0x15] = encode_tile(list(reversed(jp_spk)))                                              # TILE_SPIKE_DN: Ceiling spikes
    pt0_japan[0x16] = encode_tile(jp_quant_8x8((726, 226, 856, 433), mode="wood"))                     # TILE_PILLAR: Timber pillar
    jp_crate = jp_quant_8x8((11, 1331, 201, 1524), mode="crate", opaque_bg=True)
    # Crisp diagonal crate brace + X crack lines so destructible blocks are instantly readable
    jp_crate[0] = [0, 1, 1, 1, 1, 1, 1, 0]
    jp_crate[7] = [0, 1, 1, 1, 1, 1, 1, 0]
    for k in range(1, 7):
        jp_crate[k][0] = 0; jp_crate[k][7] = 0
        jp_crate[k][k] = 0
    pt0_japan[0x18] = encode_tile(jp_crate)                                                            # TILE_CRACKED: Destructible wooden crate
    # 0x19 TILE_CASTLE_TOP & 0x1A TILE_CASTLE_FILL: Clean flat castle stonework (calm, low-noise)
    jp_castle_top = [
        [3, 3, 3, 3, 3, 3, 3, 1],
        [3, 3, 3, 3, 3, 3, 3, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [2, 2, 2, 1, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 1],
        [2, 2, 2, 2, 2, 2, 2, 2],
    ]
    jp_castle_fill = [
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 1],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [1, 2, 2, 2, 1, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 2, 1, 2, 2, 2, 2],
    ]
    pt0_japan[0x19] = encode_tile(jp_castle_top)                                                       # TILE_CASTLE_TOP: Clean stone cap
    pt0_japan[0x1A] = encode_tile(jp_castle_fill)                                                      # TILE_CASTLE_FILL: Flat calm masonry fill
    # Japanese architectural & nature decorations
    pt0_japan[0x80] = encode_tile(jp_quant_8x8((0, 887, 213, 1091), mode="torii"))                     # TILE_TORII_L: Red Torii left roof
    pt0_japan[0x81] = encode_tile(jp_quant_8x8((456, 887, 670, 1091), mode="torii"))                   # TILE_TORII_M: Red Torii crossbar
    pt0_japan[0x82] = encode_tile(jp_quant_8x8((228, 887, 441, 1091), mode="torii"))                   # TILE_TORII_R: Red Torii right roof
    pt0_japan[0x83] = encode_tile(jp_quant_8x8((705, 887, 875, 1091), mode="torii"))                   # TILE_TORII_P: Red Torii stone-footed pillar
    jp_lant = jp_quant_8x8((2074, 1107, 2234, 1311), mode="lantern")
    # Symmetric glowing chochin paper lantern with hanging cord & wooden caps
    jp_lant = [
        [0, 0, 0, 1, 1, 0, 0, 0],
        [0, 0, 1, 1, 1, 1, 0, 0],
        [0, 2, 3, 3, 3, 3, 2, 0],
        [0, 2, 2, 3, 3, 2, 2, 0],
        [0, 2, 3, 3, 3, 3, 2, 0],
        [0, 2, 2, 3, 3, 2, 2, 0],
        [0, 0, 1, 2, 2, 1, 0, 0],
        [0, 0, 0, 1, 1, 0, 0, 0],
    ]
    pt0_japan[0x84] = encode_tile(jp_lant)                                                             # TILE_LANTERN: Hanging chochin paper lantern
    pt0_japan[0x85] = encode_tile(jp_quant_8x8((1368, 1107, 1579, 1311), mode="foliage"))              # TILE_BAMBOO: Japanese bamboo stalks
    pt0_japan[0x86] = encode_tile(jp_quant_8x8((1601, 1107, 1806, 1311), mode="foliage"))              # TILE_BAMBOO_LF: Japanese bonsai/pine tree
    jp_shoji = jp_quant_8x8((0, 667, 213, 872), mode="shoji", opaque_bg=True)
    # Preserve crisp inner Japanese shoji lattice muntins inside warm cream paper
    for k in range(1, 7):
        jp_shoji[3][k] = 1
        jp_shoji[k][3] = 1
    pt0_japan[0x87] = encode_tile(jp_shoji)                                                            # TILE_SHOJI: Shoji sliding screen
    jp_rfl = jp_quant_8x8((0, 448, 213, 652), mode="roof")
    for k in range(8):
        if 7 - k >= 0:
            jp_rfl[k][7 - k] = 3
            if 7 - k + 1 < 8:
                jp_rfl[k][7 - k + 1] = 2
    pt0_japan[0x88] = encode_tile(jp_rfl)                                                              # TILE_ROOF_L: Sloped kawara tiled roof left
    pt0_japan[0x89] = encode_tile([list(reversed(row)) for row in jp_rfl])                             # TILE_ROOF_R: Sloped kawara tiled roof right

    # --- Bank 15 (PT0 Icy Japanese Tileset from assets/reference/ice-tileset.png) ---
    # Used for all Snow/Ice Adventure levels (Stage 5 Frost Temple & Stage 11 Winter Palace — Yuki-Onna).
    pt0_ice = list(pt0)
    ice_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "ice-tileset.png")).convert("RGBA")

    def ice_quant_8x8(box, mode="snow_stone", flip_v=False, opaque_bg=False):
        """Downsample a source tile cell from ice-tileset.png into an 8x8 2bpp NES tile."""
        sub = ice_im.crop(box)
        sw, sh = sub.size
        spx = sub.load()
        grid = [[0] * 8 for _ in range(8)]
        for ty in range(8):
            sy0 = int(ty * sh / 8)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / 8))
            for tx in range(8):
                sx0 = int(tx * sw / 8)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / 8))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 128 or (not opaque_bg and r > 246 and g > 246 and b > 246):
                            cnt[0] += 1
                            continue
                        lum = 0.299 * r + 0.587 * g + 0.114 * b
                        if mode == "snow_stone":
                            # Pal 1 (0F mortar, 11 glacier blue stone, 21 light ice, 30 pure snow white)
                            if lum < 64:
                                cnt[0] += 1
                            elif lum >= 205 or (b > 215 and lum >= 185):
                                cnt[3] += 1
                            elif lum >= 132:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "cracked_ice":
                            # Shattered ice block (Pal 1: 0/1 dark fracture lines, 2 glacier blue, 3 frost highlight)
                            if lum < 125:
                                cnt[0] += 1
                            elif lum < 162:
                                cnt[1] += 1
                            elif lum >= 215:
                                cnt[3] += 1
                            else:
                                cnt[2] += 1
                        elif mode == "ice_wood":
                            # Pal 0 (0F outline, 1 dark wood/teal, 2 mid, 3 snow & icicles!)
                            if lum < 52:
                                cnt[0] += 1
                            elif lum >= 195 or (b > r + 20 and lum >= 155):
                                cnt[3] += 1
                            elif r > g + 30 and r > 125:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "ice_torii":
                            # Snow-draped red Torii / frosted bridge (Pal 0: 3 snow/icicles, 2 red/cyan, 1 dark)
                            if lum < 52:
                                cnt[0] += 1
                            elif lum >= 195 or (b > r + 20 and lum >= 155):
                                cnt[3] += 1
                            elif r > g + 35 and r > 120:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "ice_foliage":
                            # Frosted bamboo & snow-capped bonsai (Pal 1: 3 snow cap, 2 pale ice needles, 1 dark trunk/stalk)
                            if lum < 48:
                                cnt[0] += 1
                            elif lum >= 195 or (b > r + 15 and lum >= 165):
                                cnt[3] += 1
                            elif g > r + 8 or lum >= 120:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "ice_roof":
                            # Snow-covered sloped kawara roof (Pal 0: 3 thick snow, 2 mid roof, 1 shadow)
                            if lum < 48:
                                cnt[0] += 1
                            elif lum >= 185:
                                cnt[3] += 1
                            elif lum >= 105:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        else:  # "icicle" / "ice_spike" (Pal 2: 0F, 02 deep blue, 2C ice cyan, 30 white glint)
                            if lum < 52:
                                cnt[0] += 1
                            elif lum >= 205:
                                cnt[3] += 1
                            elif lum >= 135:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                tot = fg + cnt[0]
                if not opaque_bg and fg * 3 < tot:
                    val = 0
                elif opaque_bg and cnt[0] * 3 > tot * 2:
                    val = 0
                else:
                    best = max((1, 2, 3), key=lambda k: cnt[k])
                    val = best if (opaque_bg or cnt[best] > 0) else 0
                grid[7 - ty if flip_v else ty][tx] = val
        return grid

    # Solid snow/ice terrain: crisp snow cap on clean flat glacier stone (low noise)
    ice_top = [
        [3, 3, 3, 3, 3, 3, 3, 3],
        [3, 3, 3, 3, 3, 3, 3, 3],
        [2, 3, 3, 2, 3, 3, 2, 3],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 2, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 2, 1, 1],
    ]
    ice_fill = [[1] * 8 for _ in range(8)]
    for iy, ix in ((2, 1), (2, 2), (5, 5), (5, 6)):
        ice_fill[iy][ix] = 2
    pt0_ice[0x1B] = encode_tile(ice_top)                                                               # TILE_SNOW_TOP: Clean snow cap on flat ice stone
    pt0_ice[0x1C] = encode_tile(ice_fill)                                                              # TILE_SNOW_FILL: Flat frost stone fill
    ice_wood = ice_quant_8x8((0, 228, 213, 432), mode="ice_wood")
    ice_wood[0] = [0, 3, 3, 3, 3, 3, 3, 0]
    ice_wood[1] = [3, 3, 1, 3, 3, 1, 3, 3]
    ice_wood[2] = [1, 1, 1, 1, 1, 1, 1, 1]
    ice_wood[3] = [0, 3, 1, 0, 3, 0, 1, 3]  # hanging white icicles under frosted beam
    pt0_ice[0x12] = encode_tile(ice_wood)                                                              # TILE_WOOD: Snow-draped wooden beam + icicles
    ice_br = ice_quant_8x8((2276, 887, 2488, 1091), mode="ice_torii")
    ice_br[0] = [3, 3, 3, 2, 3, 3, 3, 2]
    pt0_ice[0x13] = encode_tile(ice_br)                                                                # TILE_BRIDGE: Frost-laden red bridge deck
    ice_spk = ice_quant_8x8((0, 1150, 213, 1311), mode="icicle")
    ice_spk[0] = [0, 3, 0, 0, 3, 0, 0, 3]
    ice_spk[1] = [0, 3, 2, 0, 3, 2, 0, 3]
    ice_spk[2] = [2, 3, 2, 2, 3, 2, 2, 3]
    pt0_ice[0x14] = encode_tile(ice_spk)                                                               # TILE_SPIKE_UP: Crystal ice spikes
    pt0_ice[0x15] = encode_tile(list(reversed(ice_spk)))                                               # TILE_SPIKE_DN: Ceiling ice spikes
    ice_ic = ice_quant_8x8((913, 0, 1125, 212), mode="icicle")
    ice_ic[0] = [3, 3, 3, 3, 3, 3, 3, 3]
    ice_ic[1] = [2, 3, 2, 2, 3, 2, 3, 2]
    ice_ic[2] = [1, 3, 2, 1, 3, 2, 2, 1]
    ice_ic[3] = [0, 3, 2, 0, 2, 3, 0, 0]
    ice_ic[4] = [0, 2, 0, 0, 2, 3, 0, 0]
    ice_ic[5] = [0, 3, 0, 0, 0, 3, 0, 0]
    ice_ic[6] = [0, 0, 0, 0, 0, 2, 0, 0]
    ice_ic[7] = [0, 0, 0, 0, 0, 0, 0, 0]
    pt0_ice[0x1F] = encode_tile(ice_ic)                                                                # TILE_ICICLE_DN: Jagged ceiling icicles
    pt0_ice[0x16] = encode_tile(ice_quant_8x8((726, 228, 856, 432), mode="icicle"))                    # TILE_PILLAR: Frost-draped timber pillar
    ice_crk = ice_quant_8x8((456, 1107, 670, 1311), mode="cracked_ice", opaque_bg=True)
    # Crisp glacier cube with bright snow rim and dark starburst fracture crack
    ice_crk[0] = [3, 3, 3, 3, 3, 3, 3, 2]
    for k in range(1, 7):
        ice_crk[k][0] = 3; ice_crk[k][7] = 1
    ice_crk[7] = [2, 1, 1, 1, 1, 1, 1, 1]
    for cy_i, cx_i in ((2, 3), (3, 3), (3, 4), (4, 2), (4, 4), (4, 5), (5, 3), (5, 5)):
        ice_crk[cy_i][cx_i] = 0
    pt0_ice[0x18] = encode_tile(ice_crk)                                                               # TILE_CRACKED: Shattered glacier ice block
    # Frozen Japanese architectural & winter nature decorations
    pt0_ice[0x80] = encode_tile(ice_quant_8x8((0, 887, 213, 1091), mode="ice_torii"))                  # TILE_TORII_L: Snow-draped Torii left
    pt0_ice[0x81] = encode_tile(ice_quant_8x8((456, 887, 670, 1091), mode="ice_torii"))                # TILE_TORII_M: Snow-draped Torii crossbar
    pt0_ice[0x82] = encode_tile(ice_quant_8x8((228, 887, 442, 1091), mode="ice_torii"))                # TILE_TORII_R: Snow-draped Torii right
    pt0_ice[0x83] = encode_tile(ice_quant_8x8((705, 887, 875, 1091), mode="ice_torii"))                # TILE_TORII_P: Snow-draped Torii pillar
    ice_lant = [
        [0, 0, 0, 1, 1, 0, 0, 0],
        [0, 0, 3, 3, 3, 3, 0, 0],  # snow cap on lantern
        [0, 2, 3, 3, 3, 3, 2, 0],
        [0, 2, 2, 3, 3, 2, 2, 0],
        [0, 2, 3, 3, 3, 3, 2, 0],
        [0, 2, 2, 3, 3, 2, 2, 0],
        [0, 0, 1, 2, 2, 1, 0, 0],
        [0, 0, 0, 1, 1, 0, 0, 0],
    ]
    pt0_ice[0x84] = encode_tile(ice_lant)                                                              # TILE_LANTERN: Snow-capped chochin lantern
    pt0_ice[0x85] = encode_tile(ice_quant_8x8((1368, 1107, 1579, 1311), mode="ice_foliage"))           # TILE_BAMBOO: Frosted bamboo stalks
    pt0_ice[0x86] = encode_tile(ice_quant_8x8((1600, 1107, 1806, 1311), mode="ice_foliage"))           # TILE_BAMBOO_LF: Snow-capped bonsai pine
    ice_shoji = [[3] * 8 for _ in range(8)]
    for k in range(8):
        ice_shoji[0][k] = 1; ice_shoji[7][k] = 1
        ice_shoji[k][0] = 1; ice_shoji[k][7] = 1
        ice_shoji[3][k] = 1; ice_shoji[k][3] = 1
    ice_shoji[1][1] = 2; ice_shoji[1][2] = 2; ice_shoji[6][5] = 2; ice_shoji[6][6] = 2                 # Icy/frosted corner accents
    pt0_ice[0x87] = encode_tile(ice_shoji)                                                             # TILE_SHOJI: Frosted shoji screen
    ice_rfl = ice_quant_8x8((0, 447, 213, 652), mode="ice_roof")
    for k in range(8):
        if 7 - k >= 0:
            ice_rfl[k][7 - k] = 3
            if 7 - k + 1 < 8:
                ice_rfl[k][7 - k + 1] = 3
            if 7 - k + 2 < 8:
                ice_rfl[k][7 - k + 2] = 2
    pt0_ice[0x88] = encode_tile(ice_rfl)                                                               # TILE_ROOF_L: Snow-blanketed kawara roof left
    pt0_ice[0x89] = encode_tile([list(reversed(row)) for row in ice_rfl])                              # TILE_ROOF_R: Snow-blanketed kawara roof right

    # --- Bank 16 (PT0 Hellish Volcanic Jigoku Tileset from assets/reference/hell-tileset.png) ---
    # Used for Hellish/Volcanic/Demon Adventure stages: Stage 4 (Demon Spire), Stage 8 (Crimson Keep Zone 0),
    # and Stage 10 (Ember Dunes).
    pt0_hell = list(pt0)
    hell_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "hell-tileset.png")).convert("RGBA")

    def hell_quant_8x8(box, mode="lava_rock", flip_v=False, opaque_bg=False):
        """Downsample a source tile cell from hell-tileset.png into an 8x8 2bpp NES tile."""
        sub = hell_im.crop(box)
        sw, sh = sub.size
        spx = sub.load()
        grid = [[0] * 8 for _ in range(8)]
        for ty in range(8):
            sy0 = int(ty * sh / 8)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / 8))
            for tx in range(8):
                sx0 = int(tx * sw / 8)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / 8))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 128 or (not opaque_bg and r > 246 and g > 246 and b > 246):
                            cnt[0] += 1
                            continue
                        lum = 0.299 * r + 0.587 * g + 0.114 * b
                        if mode == "lava_rock":
                            # Pal 1 (0F obsidian crack, 00 dark basalt, 16 crimson magma, 27 molten gold/bone)
                            if lum < 44:
                                cnt[0] += 1
                            elif (r > 205 and g > 125) or lum >= 185:
                                cnt[3] += 1  # bright molten lava / bone highlight
                            elif r > g + 45 and r > 125:
                                cnt[2] += 1  # glowing red magma veins
                            else:
                                cnt[1] += 1  # dark basalt boulders
                        elif mode == "hell_wood":
                            # Pal 0 (0F outline, 06 charred dark wood, 16 crimson ember, 27 bright flame/gold)
                            if lum < 44:
                                cnt[0] += 1
                            elif (r > 195 and g > 115) or lum >= 170:
                                cnt[3] += 1
                            elif r > g + 35 and r > 115:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "hell_torii":
                            # Horned-skull blood Torii / scorched red bridge (Pal 0: 3 bone/gold, 2 red, 1 charred)
                            if lum < 44:
                                cnt[0] += 1
                            elif lum >= 165 and g > 120:
                                cnt[3] += 1  # horned skull bone & bright embers
                            elif r > g + 35 and r > 115:
                                cnt[2] += 1  # blood red lacquer
                            else:
                                cnt[1] += 1
                        elif mode == "hell_flame":
                            # Flaming skull stakes / spider lilies (Pal 1: 3 yellow-gold flame/skull, 2 red fire, 1 charred)
                            if lum < 48:
                                cnt[0] += 1
                            elif (r > 200 and g > 135) or lum >= 180:
                                cnt[3] += 1
                            elif r > g + 35 and r > 115:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        else:  # "hell_spike" / pillar (Pal 2: 0F, 06 charred, 16 blood/flame, 37 bone/glint)
                            if lum < 48:
                                cnt[0] += 1
                            elif lum >= 165:
                                cnt[3] += 1
                            elif r > g + 30 and r > 115:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                tot = fg + cnt[0]
                if not opaque_bg and fg * 3 < tot:
                    val = 0
                elif opaque_bg and cnt[0] * 3 > tot * 2:
                    val = 0
                else:
                    best = max((1, 2, 3), key=lambda k: cnt[k])
                    val = best if (opaque_bg or cnt[best] > 0) else 0
                grid[7 - ty if flip_v else ty][tx] = val
        return grid

    # Solid volcanic terrain: crisp ember crust on clean flat dark obsidian (low noise)
    h_top = [
        [2, 3, 2, 2, 3, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 3, 2],
        [1, 2, 1, 1, 2, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 2, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 2, 1],
    ]
    pt0_hell[0x1D] = encode_tile(h_top)                                                                # TILE_SAND_TOP: Clean molten basalt crust
    h_fill = [[1] * 8 for _ in range(8)]
    for hy, hx in ((2, 2), (5, 6), (6, 5)):
        h_fill[hy][hx] = 2
    pt0_hell[0x1E] = encode_tile(h_fill)                                                               # TILE_SAND_FILL: Flat volcanic obsidian fill
    h_wood = hell_quant_8x8((0, 226, 213, 432), mode="hell_wood")
    h_wood[0] = [0, 2, 3, 2, 1, 2, 3, 0]
    h_wood[1] = [1, 2, 2, 1, 2, 3, 2, 1]
    h_wood[2] = [1, 1, 0, 1, 1, 0, 1, 1]
    pt0_hell[0x12] = encode_tile(h_wood)                                                               # TILE_WOOD: Charred ember-cracked plank
    h_br = hell_quant_8x8((2277, 887, 2488, 1091), mode="hell_torii")
    h_br[0] = [3, 2, 2, 3, 2, 2, 3, 2]
    pt0_hell[0x13] = encode_tile(h_br)                                                                 # TILE_BRIDGE: Scorched blood-red bridge
    h_spk = hell_quant_8x8((0, 1150, 212, 1311), mode="hell_spike")
    h_spk[0] = [0, 3, 0, 0, 3, 0, 0, 3]
    h_spk[1] = [0, 2, 3, 0, 2, 3, 0, 2]
    h_spk[2] = [1, 2, 3, 1, 2, 3, 1, 2]
    pt0_hell[0x14] = encode_tile(h_spk)                                                                # TILE_SPIKE_UP: Blood-tipped bone spikes
    pt0_hell[0x15] = encode_tile(list(reversed(h_spk)))                                                # TILE_SPIKE_DN: Ceiling bone spikes
    pt0_hell[0x16] = encode_tile(hell_quant_8x8((726, 226, 856, 432), mode="hell_spike"))              # TILE_PILLAR: Burning timber pillar
    h_crk = [[1] * 8 for _ in range(8)]
    for k in range(8):
        h_crk[0][k] = 0; h_crk[7][k] = 0; h_crk[k][0] = 0; h_crk[k][7] = 0
    for k in range(1, 7):
        h_crk[k][k] = 2
        h_crk[k][7 - k] = 2
    h_crk[3][3] = 3; h_crk[3][4] = 3; h_crk[4][3] = 3; h_crk[4][4] = 3                                 # Glowing molten core in cracked crate
    pt0_hell[0x18] = encode_tile(h_crk)                                                                # TILE_CRACKED: Magma-cracked volcanic crate
    # Hellish Japanese architectural & Jigoku decorations
    pt0_hell[0x80] = encode_tile(hell_quant_8x8((0, 887, 212, 1091), mode="hell_torii"))               # TILE_TORII_L: Horned-skull blood Torii left
    pt0_hell[0x81] = encode_tile(hell_quant_8x8((456, 887, 669, 1091), mode="hell_torii"))             # TILE_TORII_M: Cracked blood Torii crossbar
    pt0_hell[0x82] = encode_tile(hell_quant_8x8((228, 887, 441, 1091), mode="hell_torii"))             # TILE_TORII_R: Horned-skull blood Torii right
    pt0_hell[0x83] = encode_tile(hell_quant_8x8((705, 887, 875, 1091), mode="hell_torii"))             # TILE_TORII_P: Cracked blood Torii pillar
    h_lant = [
        [0, 0, 0, 1, 1, 0, 0, 0],
        [0, 0, 1, 1, 1, 1, 0, 0],
        [0, 2, 2, 3, 3, 2, 2, 0],
        [0, 2, 3, 3, 3, 3, 2, 0],
        [0, 2, 2, 3, 3, 2, 2, 0],
        [0, 2, 2, 3, 2, 2, 2, 0],
        [0, 0, 1, 2, 2, 1, 0, 0],
        [0, 0, 0, 1, 1, 0, 0, 0],
    ]
    pt0_hell[0x84] = encode_tile(h_lant)                                                               # TILE_LANTERN: Cursed hellfire chochin lantern
    pt0_hell[0x85] = encode_tile(hell_quant_8x8((1368, 1107, 1579, 1311), mode="hell_flame"))          # TILE_BAMBOO: Charred dead bamboo
    pt0_hell[0x86] = encode_tile(hell_quant_8x8((1827, 1107, 2031, 1311), mode="hell_flame"))          # TILE_BAMBOO_LF: Crimson Higanbana spider lilies
    h_shoji = [[3] * 8 for _ in range(8)]
    for k in range(8):
        h_shoji[0][k] = 1; h_shoji[7][k] = 1; h_shoji[k][0] = 1; h_shoji[k][7] = 1
        h_shoji[3][k] = 1; h_shoji[k][3] = 1
    h_shoji[2][2] = 0; h_shoji[2][5] = 2; h_shoji[5][2] = 2; h_shoji[5][5] = 0; h_shoji[6][5] = 2      # Torn blood-stained shoji
    pt0_hell[0x87] = encode_tile(h_shoji)                                                              # TILE_SHOJI: Torn blood-stained shoji screen
    h_rfl = hell_quant_8x8((0, 448, 213, 652), mode="hell_wood")
    for k in range(8):
        if 7 - k >= 0:
            h_rfl[k][7 - k] = 3 if (k & 1) else 2
            if 7 - k + 1 < 8:
                h_rfl[k][7 - k + 1] = 2
    pt0_hell[0x88] = encode_tile(h_rfl)                                                                # TILE_ROOF_L: Ember-veined obsidian roof left
    pt0_hell[0x89] = encode_tile([list(reversed(row)) for row in h_rfl])                               # TILE_ROOF_R: Ember-veined obsidian roof right
    pt0_hell[0x8B] = encode_tile(hell_quant_8x8((228, 1107, 441, 1311), mode="hell_flame"))            # TILE_CACTUS: Flaming skull torch stakes

    # --- Bank 17 (PT0 War-Torn Sengoku Battlefield Tileset from assets/reference/wartorn-tileset.png) ---
    # Used for Stage 6 (Sky Shrine - Kenshin), Stage 7 (Tiger Lair Zone 0 -> Gashadokuro), and Stage 9 (Iron Pagoda - Nure-onna).
    pt0_wartorn = list(pt0)
    wt_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "wartorn-tileset.png")).convert("RGBA")

    def wt_quant_8x8(box, mode="wt_stone", flip_v=False, opaque_bg=False):
        """Downsample a source tile cell from wartorn-tileset.png into an 8x8 2bpp NES tile."""
        sub = wt_im.crop(box)
        sw, sh = sub.size
        spx = sub.load()
        grid = [[0] * 8 for _ in range(8)]
        for ty in range(8):
            sy0 = int(ty * sh / 8)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / 8))
            for tx in range(8):
                sx0 = int(tx * sw / 8)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / 8))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 128 or (not opaque_bg and r > 246 and g > 246 and b > 246):
                            cnt[0] += 1
                            continue
                        lum = 0.299 * r + 0.587 * g + 0.114 * b
                        if mode == "wt_grass":
                            # Pal 1 on Stage 6 (0F crater, 07 muddy earth, 19 scorched grass, 37 bone/debris)
                            if lum < 44:
                                cnt[0] += 1
                            elif lum >= 175:
                                cnt[3] += 1
                            elif g > r + 10 and g > b + 10:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "wt_stone":
                            # Pal 1 on Stage 7/9 (0F crack/blast, 00 dark ash stone, 10 mid cobble, 37 embedded bones!)
                            if lum < 52:
                                cnt[0] += 1
                            elif (r > 195 and g > 175 and b > 120) or lum >= 188:
                                cnt[3] += 1  # scattered battlefield bones
                            elif lum >= 112:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "wt_wood":
                            # Pal 0 (0F scorch/gap, 07 dark timber, 16 ember/red, 37 arrow fletching/light wood)
                            if lum < 50:
                                cnt[0] += 1
                            elif lum >= 175:
                                cnt[3] += 1
                            elif r > g + 35 and r > 125:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "wt_torii":
                            # Shattered arrow-stuck red Torii / splintered bridge (Pal 0: 3 arrow/parchment, 2 red, 1 dark)
                            if lum < 50:
                                cnt[0] += 1
                            elif lum >= 175:
                                cnt[3] += 1
                            elif r > g + 35 and r > 120:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "wt_banner":
                            # Tattered samurai war banners / battlefield pine (Pal 1: 3 tattered cloth, 2 sage/mid, 1 pole/trunk)
                            if lum < 48:
                                cnt[0] += 1
                            elif lum >= 170:
                                cnt[3] += 1
                            elif g > r + 8 or lum >= 115:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        else:  # "wt_spike" / arrow-pierced pillar (Pal 2: 0F, 00/02 dark iron, 10/12 steel, 30 glint/arrows)
                            if lum < 50:
                                cnt[0] += 1
                            elif lum >= 175:
                                cnt[3] += 1
                            elif lum >= 108:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                tot = fg + cnt[0]
                if not opaque_bg and fg * 3 < tot:
                    val = 0
                elif opaque_bg and cnt[0] * 3 > tot * 2:
                    val = 0
                else:
                    best = max((1, 2, 3), key=lambda k: cnt[k])
                    val = best if (opaque_bg or cnt[best] > 0) else 0
                grid[7 - ty if flip_v else ty][tx] = val
        return grid

    # Solid war-torn battlefield terrain: clean weathered stone cap on flat dark earth/slate
    wt_gr = [
        [2, 3, 2, 2, 2, 3, 2, 1],
        [2, 2, 2, 1, 2, 2, 2, 2],
        [1, 2, 1, 1, 1, 2, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 2, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
    ]
    pt0_wartorn[0x10] = encode_tile(wt_gr)                                                             # TILE_STONE_TOP: Weathered cobble on dark soil
    wt_mud = [[1] * 8 for _ in range(8)]
    for my_w, mx_w in ((2, 2), (5, 5), (6, 2)):
        wt_mud[my_w][mx_w] = 2
    pt0_wartorn[0x11] = encode_tile(wt_mud)                                                            # TILE_STONE: Flat trench earth fill
    wt_ct = [
        [3, 3, 3, 1, 3, 3, 3, 1],
        [2, 3, 2, 1, 2, 3, 2, 2],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 2, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 2, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
    ]
    pt0_wartorn[0x19] = encode_tile(wt_ct)                                                             # TILE_CASTLE_TOP: Clean weathered fortress cap
    wt_cf = [[1] * 8 for _ in range(8)]
    for wy, wx in ((1, 6), (4, 2), (7, 5)):
        wt_cf[wy][wx] = 2
    pt0_wartorn[0x1A] = encode_tile(wt_cf)                                                             # TILE_CASTLE_FILL: Flat weathered fortress wall
    wt_wd = wt_quant_8x8((0, 226, 213, 432), mode="wt_wood")
    wt_wd[0] = [0, 3, 1, 0, 1, 1, 3, 0]  # splintered top + stuck arrow tip
    wt_wd[1] = [1, 1, 2, 0, 2, 3, 1, 1]  # scorched ember burn mark
    wt_wd[2] = [1, 0, 1, 1, 1, 1, 0, 1]
    pt0_wartorn[0x12] = encode_tile(wt_wd)                                                             # TILE_WOOD: Scorched arrow-pierced beam
    wt_br = wt_quant_8x8((2277, 887, 2488, 1091), mode="wt_torii")
    wt_br[0] = [2, 0, 2, 3, 2, 2, 0, 2]
    pt0_wartorn[0x13] = encode_tile(wt_br)                                                             # TILE_BRIDGE: Splintered crimson bridge
    wt_spk = wt_quant_8x8((0, 1130, 212, 1311), mode="wt_spike")
    wt_spk[0] = [3, 3, 0, 0, 3, 0, 3, 3]  # iron spikes + stuck arrow fletchings
    wt_spk[1] = [0, 3, 2, 0, 3, 2, 0, 3]
    wt_spk[2] = [1, 2, 2, 1, 2, 2, 1, 2]
    pt0_wartorn[0x14] = encode_tile(wt_spk)                                                            # TILE_SPIKE_UP: Arrow-riddled iron spikes
    pt0_wartorn[0x15] = encode_tile(list(reversed(wt_spk)))                                            # TILE_SPIKE_DN: Ceiling war spikes
    wt_pil = [
        [0, 3, 0, 1, 2, 0, 0, 0],  # arrow stuck diagonally in top left
        [0, 0, 3, 1, 2, 0, 0, 0],
        [0, 0, 0, 1, 0, 0, 0, 0],
        [0, 0, 0, 2, 1, 0, 3, 0],  # arrow stuck diagonally in middle right
        [0, 0, 0, 1, 2, 3, 0, 0],
        [0, 0, 0, 1, 2, 0, 0, 0],
        [0, 0, 0, 2, 1, 0, 0, 0],
        [0, 0, 1, 1, 2, 1, 0, 0],
    ]
    pt0_wartorn[0x16] = encode_tile(wt_pil)                                                            # TILE_PILLAR: Arrow-pierced timber pillar
    wt_crk = [[1] * 8 for _ in range(8)]
    for k in range(8):
        wt_crk[0][k] = 0; wt_crk[7][k] = 0; wt_crk[k][0] = 0; wt_crk[k][7] = 0
    for k in range(1, 7):
        wt_crk[k][k] = 0
    wt_crk[1][6] = 3; wt_crk[2][5] = 3; wt_crk[4][2] = 2; wt_crk[5][2] = 2                             # Arrow-pierced cracked supply crate
    pt0_wartorn[0x18] = encode_tile(wt_crk)                                                            # TILE_CRACKED: Battle-scarred supply crate
    # War-torn Japanese architecture & battlefield relics
    pt0_wartorn[0x80] = encode_tile(wt_quant_8x8((0, 887, 212, 1091), mode="wt_torii"))                # TILE_TORII_L: Shattered Torii left
    pt0_wartorn[0x81] = encode_tile(wt_quant_8x8((456, 887, 669, 1091), mode="wt_torii"))              # TILE_TORII_M: Cracked Torii crossbar
    pt0_wartorn[0x82] = encode_tile(wt_quant_8x8((228, 887, 441, 1091), mode="wt_torii"))              # TILE_TORII_R: Shattered Torii right
    pt0_wartorn[0x83] = encode_tile(wt_quant_8x8((705, 887, 875, 1091), mode="wt_torii"))              # TILE_TORII_P: Cracked Torii pillar
    wt_lant = [
        [0, 0, 0, 1, 0, 0, 0, 0],
        [0, 0, 1, 1, 1, 0, 0, 0],
        [0, 2, 3, 0, 3, 2, 0, 0],  # torn/cracked flickering war lantern
        [0, 2, 3, 3, 2, 0, 0, 0],
        [0, 0, 2, 3, 3, 2, 0, 0],
        [0, 2, 0, 2, 2, 0, 0, 0],
        [0, 0, 1, 2, 1, 0, 0, 0],
        [0, 0, 0, 1, 0, 0, 0, 0],
    ]
    pt0_wartorn[0x84] = encode_tile(wt_lant)                                                           # TILE_LANTERN: Cracked flickering war lantern
    wt_flag = [
        [0, 1, 3, 3, 0, 0, 1, 0],  # twin tattered samurai sashimono battle banners
        [0, 1, 3, 2, 3, 0, 1, 3],
        [0, 1, 3, 3, 0, 0, 1, 2],
        [0, 1, 3, 0, 0, 0, 1, 3],
        [0, 1, 0, 0, 0, 0, 1, 0],
        [0, 1, 0, 0, 0, 0, 1, 0],
        [0, 1, 0, 0, 0, 1, 0, 0],
        [1, 1, 0, 0, 1, 1, 0, 0],
    ]
    pt0_wartorn[0x85] = encode_tile(wt_flag)                                                           # TILE_BAMBOO: Tattered samurai war banners
    pt0_wartorn[0x86] = encode_tile(wt_quant_8x8((1601, 1107, 1801, 1311), mode="wt_banner"))          # TILE_BAMBOO_LF: Wind-swept battlefield pine
    wt_shoji = [[3] * 8 for _ in range(8)]
    for k in range(8):
        wt_shoji[0][k] = 1; wt_shoji[7][k] = 1; wt_shoji[k][0] = 1; wt_shoji[k][7] = 1
        wt_shoji[3][k] = 1; wt_shoji[k][3] = 1
    wt_shoji[1][2] = 0; wt_shoji[2][1] = 0; wt_shoji[4][5] = 0; wt_shoji[5][4] = 0; wt_shoji[5][6] = 2 # Slashed & arrow-torn shoji screen
    pt0_wartorn[0x87] = encode_tile(wt_shoji)                                                          # TILE_SHOJI: Torn battle-scarred shoji screen
    wt_rfl = wt_quant_8x8((0, 448, 213, 652), mode="wt_wood")
    for k in range(8):
        if 7 - k >= 0:
            wt_rfl[k][7 - k] = 0 if (k == 3) else 3
            if 7 - k + 1 < 8:
                wt_rfl[k][7 - k + 1] = 2 if (k in (2, 5)) else 1
    pt0_wartorn[0x88] = encode_tile(wt_rfl)                                                            # TILE_ROOF_L: Battle-chipped kawara roof left
    pt0_wartorn[0x89] = encode_tile([list(reversed(row)) for row in wt_rfl])                           # TILE_ROOF_R: Battle-chipped kawara roof right

    # --- Bank 18 (PT0 Celestial Sky Palace Tileset from assets/reference/sky-tileset.png) ---
    # Used for Stage 6 (Sky Shrine) and Stage 12 (Sky Ascent) — white marble, clouds, imperial gold!
    pt0_sky = list(pt0)
    sky_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "sky-tileset.png")).convert("RGBA")

    def sky_quant_8x8(box, mode="sky_cloud", flip_v=False, opaque_bg=False):
        """Downsample a source tile cell from sky-tileset.png into an 8x8 2bpp NES tile."""
        sub = sky_im.crop(box)
        sw, sh = sub.size
        spx = sub.load()
        grid = [[0] * 8 for _ in range(8)]
        for ty in range(8):
            sy0 = int(ty * sh / 8)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / 8))
            for tx in range(8):
                sx0 = int(tx * sw / 8)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / 8))
                cnt = {0: 0, 1: 0, 2: 0, 3: 0}
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 128 or (not opaque_bg and r > 246 and g > 246 and b > 246):
                            cnt[0] += 1
                            continue
                        lum = 0.299 * r + 0.587 * g + 0.114 * b
                        if mode == "sky_cloud":
                            # Pal 1 (0F outline, 11 sky blue, 2C pale cyan cloud, 30 pure white marble/cloud)
                            if lum < 75:
                                cnt[0] += 1
                            elif lum >= 225:
                                cnt[3] += 1
                            elif lum >= 170:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "sky_gold":
                            # Pal 0 (0F outline, 08 bronze shadow, 27 imperial gold, 30 pure white marble)
                            if lum < 55:
                                cnt[0] += 1
                            elif lum >= 210 and abs(r - b) < 35:
                                cnt[3] += 1  # white marble
                            elif r > b + 28 and lum >= 120:
                                cnt[2] += 1  # imperial gold trim
                            elif lum >= 165:
                                cnt[3] += 1
                            else:
                                cnt[1] += 1
                        elif mode == "sky_foliage":
                            # Celestial jade bamboo & white-blossom sky bonsai (Pal 1: 3 white blossom, 2 cyan/jade, 1 blue/stem)
                            if lum < 55:
                                cnt[0] += 1
                            elif lum >= 205:
                                cnt[3] += 1
                            elif lum >= 140:
                                cnt[2] += 1
                            else:
                                cnt[1] += 1
                        else:  # "sky_pillar" / gilded spikes (Pal 2: 0F, 1C turquoise, 27 gold, 30 white marble)
                            if lum < 55:
                                cnt[0] += 1
                            elif r > b + 25 and lum >= 115:
                                cnt[2] += 1  # imperial gold band/spike
                            elif lum >= 195:
                                cnt[3] += 1  # white marble / gleam
                            else:
                                cnt[1] += 1  # turquoise stone
                fg = cnt[1] + cnt[2] + cnt[3]
                tot = fg + cnt[0]
                if not opaque_bg and fg * 3 < tot:
                    val = 0
                elif opaque_bg and cnt[0] * 3 > tot * 2:
                    val = 0
                else:
                    best = max((1, 2, 3), key=lambda k: cnt[k])
                    val = best if (opaque_bg or cnt[best] > 0) else 0
                grid[7 - ty if flip_v else ty][tx] = val
        return grid

    # Solid celestial cloud & white-marble terrain
    # Solid celestial marble terrain: crisp white cloud-stone trim on clean flat teal marble
    sky_top = [
        [3, 3, 3, 3, 3, 3, 3, 3],
        [3, 3, 3, 3, 3, 3, 3, 3],
        [2, 2, 3, 2, 2, 3, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 2, 1, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
    ]
    pt0_sky[0x10] = encode_tile(sky_top)                                                               # TILE_STONE_TOP: Clean cloud-marble top
    sky_fill = [[2] * 8 for _ in range(8)]
    for sy, sx in ((2, 3), (6, 7)):
        sky_fill[sy][sx] = 1
    pt0_sky[0x11] = encode_tile(sky_fill)                                                              # TILE_STONE: Flat celestial marble fill
    sky_wd = sky_quant_8x8((0, 226, 213, 432), mode="sky_gold")
    sky_wd[0] = [2, 3, 3, 3, 3, 3, 3, 2]  # white marble slab with imperial gold trim
    sky_wd[1] = [2, 2, 3, 3, 3, 3, 2, 2]
    sky_wd[2] = [1, 2, 2, 2, 2, 2, 2, 1]
    pt0_sky[0x12] = encode_tile(sky_wd)                                                                # TILE_WOOD: Gold-trimmed white marble beam
    sky_br = sky_quant_8x8((2277, 887, 2488, 1091), mode="sky_gold")
    sky_br[0] = [3, 2, 3, 2, 3, 2, 3, 2]  # gleaming imperial gold palace bridge
    sky_br[1] = [2, 2, 2, 2, 2, 2, 2, 2]
    pt0_sky[0x13] = encode_tile(sky_br)                                                                # TILE_BRIDGE: Imperial golden bridge deck
    sky_spk = [
        [0, 3, 0, 0, 3, 0, 0, 3],  # gilded golden palace spear spikes
        [0, 3, 2, 0, 3, 2, 0, 3],
        [0, 2, 2, 0, 2, 2, 0, 2],
        [2, 3, 2, 2, 3, 2, 2, 3],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [1, 3, 1, 1, 3, 1, 1, 3],
        [1, 1, 3, 1, 1, 3, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1],
    ]
    pt0_sky[0x14] = encode_tile(sky_spk)                                                               # TILE_SPIKE_UP: Golden celestial spikes
    pt0_sky[0x15] = encode_tile(list(reversed(sky_spk)))                                               # TILE_SPIKE_DN: Ceiling golden spikes
    sky_pil = [
        [0, 0, 2, 2, 2, 2, 0, 0],  # gold-banded white marble column
        [0, 0, 1, 3, 3, 1, 0, 0],
        [0, 0, 1, 3, 3, 3, 0, 0],
        [0, 0, 1, 3, 1, 3, 0, 0],
        [0, 0, 1, 3, 3, 3, 0, 0],
        [0, 0, 1, 3, 3, 1, 0, 0],
        [0, 0, 2, 2, 2, 2, 0, 0],
        [0, 2, 2, 3, 3, 2, 2, 0],
    ]
    pt0_sky[0x16] = encode_tile(sky_pil)                                                               # TILE_PILLAR: Gold-banded white marble pillar
    sky_crk = [
        [2, 2, 3, 3, 3, 3, 2, 2],  # ornamental marble slab with sky-blue crack
        [2, 3, 3, 1, 3, 3, 3, 2],
        [3, 3, 1, 0, 3, 3, 3, 3],
        [3, 3, 3, 0, 1, 3, 3, 3],
        [3, 3, 3, 1, 0, 3, 3, 3],
        [3, 3, 3, 3, 1, 3, 3, 3],
        [2, 3, 3, 3, 3, 3, 3, 2],
        [2, 2, 3, 3, 3, 3, 2, 2],
    ]
    pt0_sky[0x18] = encode_tile(sky_crk)                                                               # TILE_CRACKED: Cracked celestial marble block
    # Celestial Sky Palace architecture & sky flora
    pt0_sky[0x80] = encode_tile(sky_quant_8x8((0, 887, 212, 1091), mode="sky_gold"))                   # TILE_TORII_L: Gold-capped marble Torii left
    pt0_sky[0x81] = encode_tile(sky_quant_8x8((456, 887, 669, 1091), mode="sky_gold"))                 # TILE_TORII_M: Gold-capped marble Torii beam
    pt0_sky[0x82] = encode_tile(sky_quant_8x8((228, 887, 441, 1091), mode="sky_gold"))                 # TILE_TORII_R: Gold-capped marble Torii right
    pt0_sky[0x83] = encode_tile(sky_quant_8x8((705, 887, 875, 1091), mode="sky_gold"))                 # TILE_TORII_P: Gold-footed marble Torii pillar
    sky_lant = [
        [0, 0, 0, 1, 1, 0, 0, 0],
        [0, 0, 1, 2, 2, 1, 0, 0],
        [0, 2, 3, 3, 3, 3, 2, 0],  # glowing golden celestial chochin lantern
        [0, 2, 2, 3, 3, 2, 2, 0],
        [0, 2, 3, 3, 3, 3, 2, 0],
        [0, 2, 2, 3, 3, 2, 2, 0],
        [0, 0, 1, 2, 2, 1, 0, 0],
        [0, 0, 0, 1, 1, 0, 0, 0],
    ]
    pt0_sky[0x84] = encode_tile(sky_lant)                                                              # TILE_LANTERN: Golden celestial lantern
    pt0_sky[0x85] = encode_tile(sky_quant_8x8((1368, 1107, 1579, 1311), mode="sky_foliage"))           # TILE_BAMBOO: Celestial jade bamboo
    pt0_sky[0x86] = encode_tile(sky_quant_8x8((1601, 1107, 1801, 1311), mode="sky_foliage"))           # TILE_BAMBOO_LF: Cloud-blossom sky bonsai
    sky_shoji = [[3] * 8 for _ in range(8)]
    for k in range(8):
        sky_shoji[0][k] = 2; sky_shoji[7][k] = 2; sky_shoji[k][0] = 2; sky_shoji[k][7] = 2
        sky_shoji[3][k] = 2; sky_shoji[k][3] = 2
    sky_shoji[0][0] = 1; sky_shoji[0][7] = 1; sky_shoji[7][0] = 1; sky_shoji[7][7] = 1                 # Gold-framed celestial shoji screen
    pt0_sky[0x87] = encode_tile(sky_shoji)                                                             # TILE_SHOJI: Gold-framed shoji screen
    sky_rfl = sky_quant_8x8((0, 448, 213, 652), mode="sky_gold")
    for k in range(8):
        if 7 - k >= 0:
            sky_rfl[k][7 - k] = 2
            if 7 - k + 1 < 8:
                sky_rfl[k][7 - k + 1] = 3
    pt0_sky[0x88] = encode_tile(sky_rfl)                                                               # TILE_ROOF_L: Gold-trimmed celestial roof left
    pt0_sky[0x89] = encode_tile([list(reversed(row)) for row in sky_rfl])                              # TILE_ROOF_R: Gold-trimmed celestial roof right

    # --- Scenic Background Atlas & Giant 22x10 Boss-Arena Mt. Fuji (Banks 14..28) ---
    # Replaces unused Splash/Title logo copies & unused lowercase ASCII (0x60..0x7A) in stage PT0 banks:
    #   64 FUJI_SLOTS (0x0B..0x0F, 0x60..0x7A, 0x7F, 0x91..0xAE, 0xFF):
    #                    22x10 (176x80) Giant Mt. Fuji / Erupting Volcano (per-theme Ward-compressed -> src/fuji_map.h)
    #   0x8C..0x8D (2):  2x1  (16x8)  Authentic Small Reference Cloud (parallax 0/3/5px)
    #   0x8E..0x90 (3):  8x8          Parallax sky wisps/snow/embers & horizon mist (0/3/5px)
    #   0xAF..0xC0 (18): 4x5  (32x40) 5-Story Pagoda
    #   0xC1..0xD2 (18): 6x3  (48x24) Grand Shrine / Temple Hall
    #   0xD3..0xE0 (14): 4x4  (32x32) Large Sakura / Frost / Flaming / Celestial Tree
    #   0xE1..0xEC (12): 6x2  (48x16) Distant Mountain Range Strip
    #   0xED..0xF4 (8):  4x2  (32x16) Authentic Large Reference Cloud / Floating Sky Shrine (parallax 0/3/5px)
    #   0xF5..0xFA (6):  3x2  (24x16) Distant Village Rooftops
    #   0xFB..0xFE (4):  2x2  (16x16) Pine Bonsai Tree
    #   0x7B..0x7C (2):  1x2  (8x16)  Tall Stone Lantern
    #   0x7D..0x7E (2):  2x1  (16x8)  Wooden Lattice Fence
    def _decode_t(tb):
        g = [[0] * 8 for _ in range(8)]
        for y in range(8):
            b0, b1 = tb[y], tb[y + 8]
            for x in range(8):
                bit = 7 - x
                g[y][x] = ((b0 >> bit) & 1) | (((b1 >> bit) & 1) << 1)
        return g

    def _seal_solid_tiles(bank):
        # Prevent colored sky (index 0) from leaking through mortar/holes in solid ground/wall tiles
        for idx in (0x10, 0x11, 0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E):
            g = _decode_t(bank[idx])
            changed = False
            for y in range(8):
                for x in range(8):
                    if g[y][x] == 0:
                        g[y][x] = 1
                        changed = True
            if changed:
                bank[idx] = encode_tile(g)

    bg_sheets = {
        k: Image.open(os.path.join(REPO_ROOT, "assets", "reference", f"background-{k}.png")).convert("RGBA")
        for k in ("normal", "icy", "hellish", "sky")
    }

    def quant_bg_stamp(sheet_im, bbox, tw, th, theme, mode):
        x0, y0, x1, y1 = bbox
        sub = sheet_im.crop((x0, y0, x1, y1))
        sw, sh = sub.size
        spx = sub.load()
        nw, nh = tw * 8, th * 8
        grid = [[0] * nw for _ in range(nh)]
        for ty in range(nh):
            sy0 = int(ty * sh / nh)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / nh))
            for tx in range(nw):
                sx0 = int(tx * sw / nw)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / nw))
                c = [0, 0, 0, 0]
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 100 or (r > 248 and g > 248 and b > 248):
                            c[0] += 1
                        else:
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            if theme == "hellish":
                                if (r > 180 and g > 105) or lum > 175:
                                    c[3] += 2
                                elif lum < 52:
                                    c[1] += 1
                                else:
                                    c[2] += 1
                            elif theme == "sky":
                                if mode in ("fuji", "mtn"):
                                    if lum > 212:
                                        c[3] += 1
                                    elif r > b + 20 and lum > 150:
                                        c[2] += 2  # golden sunlit highlight
                                    else:
                                        c[1] += 1  # jade/teal mountain body
                                elif mode == "cloud":
                                    if lum > 225:
                                        c[3] += 1
                                    elif lum > 155:
                                        c[2] += 1
                                    else:
                                        c[1] += 1
                                elif mode == "tree":
                                    if lum > 215:
                                        c[3] += 1
                                    elif lum > 140:
                                        c[2] += 1
                                    else:
                                        c[1] += 1
                                else:
                                    if lum < 95:
                                        c[1] += 1
                                    elif lum > 200:
                                        c[3] += 1
                                    else:
                                        c[2] += 1
                            elif theme == "icy":
                                if mode in ("fuji", "mtn", "cloud"):
                                    if lum > 210:
                                        c[3] += 1
                                    elif lum > 115:
                                        c[2] += 1
                                    else:
                                        c[1] += 1
                                elif mode == "tree":
                                    if lum > 205:
                                        c[3] += 1
                                    elif lum > 120:
                                        c[2] += 1
                                    else:
                                        c[1] += 1
                                else:
                                    if lum < 85:
                                        c[1] += 1
                                    elif lum > 190:
                                        c[3] += 1
                                    else:
                                        c[2] += 1
                            else:  # normal / wartorn
                                if mode == "bonsai":
                                    if g > r + 15 and g > 85:
                                        c[3 if g > 130 else 2] += 2
                                    elif lum < 95:
                                        c[1] += 1
                                    else:
                                        c[2] += 1
                                elif mode == "cloud":
                                    if lum > 222:
                                        c[3] += 1
                                    elif lum > 170:
                                        c[2] += 1
                                    else:
                                        c[1] += 1
                                elif mode in ("fuji", "mtn"):
                                    if lum > 200:
                                        c[3] += 1
                                    elif lum > 102:
                                        c[2] += 1
                                    else:
                                        c[1] += 1
                                elif mode == "tree":
                                    if lum < 95:
                                        c[1] += 1
                                    elif lum > 188:
                                        c[3] += 1
                                    else:
                                        c[2] += 1
                                else:
                                    if lum < 85:
                                        c[1] += 1
                                    elif lum > 185:
                                        c[3] += 1
                                    else:
                                        c[2] += 1
                fg = c[1] + c[2] + c[3]
                tot = fg + c[0]
                if fg * 3 < tot:
                    grid[ty][tx] = 0
                elif c[3] >= c[2] and c[3] >= c[1]:
                    grid[ty][tx] = 3
                elif c[2] >= c[1]:
                    grid[ty][tx] = 2
                else:
                    grid[ty][tx] = 1
        return grid

    def _put_grid_masked(bank, base_idx, g, rc_list):
        for off_i, (tr, tc) in enumerate(rc_list):
            bank[base_idx + off_i] = encode_tile([[g[tr * 8 + y][tc * 8 + x] for x in range(8)] for y in range(8)])

    FUJI_TW, FUJI_TH = 22, 10
    FUJI_SLOTS = (
        list(range(0x0B, 0x10))    # 5 slots: 0x0B..0x0F
        + list(range(0x60, 0x7B))  # 27 slots: 0x60..0x7A (unused lowercase ASCII in gameplay banks)
        + [0x7F]                   # 1 slot
        + list(range(0x91, 0xAF))  # 30 slots: 0x91..0xAE
        + [0xFF]                   # 1 slot -> 64 unique CHR tiles!
    )
    assert len(FUJI_SLOTS) == 64

    def build_giant_fuji_for_theme(sheet_im, q_theme):
        """Quantize 22x10 (176x80px) Mt. Fuji / Volcano and Ward-cluster into 64 CHR tiles."""
        g = quant_bg_stamp(sheet_im, (56, 136, 1312, 712), FUJI_TW, FUJI_TH, q_theme, "fuji")
        cells = []
        for r in range(FUJI_TH):
            for c in range(FUJI_TW):
                pat = tuple(g[r * 8 + y][c * 8 + x] for y in range(8) for x in range(8))
                if any(pat):
                    cells.append((r, c, pat))
        by_pat = {}
        for i, (_, _, p) in enumerate(cells):
            by_pat.setdefault(p, []).append(i)
        clusters = list(by_pat.values())
        reps = [cells[cl[0]][2] for cl in clusters]

        def tdist(a, b):
            d = 0
            for x, y in zip(a, b):
                if x != y:
                    d += 8 if (x == 0 or y == 0) else 1
            return d

        while len(clusters) > len(FUJI_SLOTS):
            best_d = 10**9
            bi = bj = 0
            n = len(clusters)
            for i in range(n):
                ri = reps[i]
                wi = len(clusters[i])
                for j in range(i + 1, n):
                    wj = len(clusters[j])
                    d = tdist(ri, reps[j]) * (wi * wj) / (wi + wj)
                    if d < best_d:
                        best_d = d
                        bi, bj = i, j
            clusters[bi].extend(clusters[bj])
            clusters.pop(bj)
            reps.pop(bj)
            mems = [cells[idx][2] for idx in clusters[bi]]
            new_p = []
            for p_i in range(64):
                cnt = [0, 0, 0, 0]
                for m in mems:
                    cnt[m[p_i]] += 1
                new_p.append(max(range(4), key=lambda v: cnt[v]))
            reps[bi] = tuple(new_p)

        tmap = [[0] * FUJI_TW for _ in range(FUJI_TH)]
        tile_bytes = []
        for ti, cl in enumerate(clusters):
            slot = FUJI_SLOTS[ti]
            pat = reps[ti]
            tile_bytes.append((slot, encode_tile([[pat[y * 8 + x] for x in range(8)] for y in range(8)])))
            for ci in cl:
                r, c, _ = cells[ci]
                tmap[r][c] = slot
        return tile_bytes, tmap

    from normal_japan_chr import build_normal_japan_banks
    pt0_nj_lv1, nj_lv1_w2_lo2k, pt0_nj_lv2, pt0_nj_lv3, fuji_nj_tiles, fuji_nj_map = build_normal_japan_banks(
        pt0, FUJI_SLOTS, FUJI_TW, FUJI_TH, encode_tile, empty_tile
    )

    fuji_cache = {}
    for fk in ("icy", "hellish", "sky"):
        fuji_cache[fk] = build_giant_fuji_for_theme(bg_sheets[fk], fk)
    fuji_cache["normal"] = (fuji_nj_tiles, fuji_nj_map)

    # Emit src/fuji_map.h for BANK10 (Adventure boss arenas) and BANK3 (Arena Editor)
    fuji_hdr = [
        "/* Auto-generated by tools/generate_chr.py — DO NOT EDIT */",
        "#ifndef FUJI_MAP_H",
        "#define FUJI_MAP_H",
        "",
        f"#define FUJI_TW {FUJI_TW}",
        f"#define FUJI_TH {FUJI_TH}",
        "",
        "/* Theme index: 0=normal/japan, 1=icy, 2=hellish/wartorn, 3=sky */",
        f"static const unsigned char fuji_maps[4][{FUJI_TH}][{FUJI_TW}] = {{",
    ]
    for fi, fk in enumerate(("normal", "icy", "hellish", "sky")):
        _, tmap = fuji_cache[fk]
        fuji_hdr.append(f"    {{ /* {fi}: {fk} */")
        for r in range(FUJI_TH):
            row_s = ", ".join(f"0x{v:02X}" for v in tmap[r])
            comma = "," if r < FUJI_TH - 1 else ""
            fuji_hdr.append(f"        {{ {row_s} }}{comma}")
        fuji_hdr.append("    }" + ("," if fi < 3 else ""))
    fuji_hdr.extend(["};", "", "#endif /* FUJI_MAP_H */", ""])
    with open(os.path.join(REPO_ROOT, "src", "fuji_map.h"), "w", encoding="utf-8") as f:
        f.write("\n".join(fuji_hdr))
    print(f"Generated {os.path.join(REPO_ROOT, 'src', 'fuji_map.h')} ({FUJI_TW}x{FUJI_TH} giant Mt. Fuji, 64 tiles/theme)")

    PAGODA_RC = [(0, 1), (0, 2)] + [(r, c) for r in range(1, 5) for c in range(4)]
    SHRINE_RC = [(r, c) for r in range(3) for c in range(6)]
    TREE_RC   = [(r, c) for r in range(3) for c in range(4)] + [(3, 1), (3, 2)]
    MTNS_RC   = [(r, c) for r in range(2) for c in range(6)]
    CLOUD_RC  = [(r, c) for r in range(2) for c in range(4)]
    VILL_RC   = [(r, c) for r in range(2) for c in range(3)]
    BONSAI_RC = [(r, c) for r in range(2) for c in range(2)]

    # Seamless 8px-period parallax sky wisps/snow/embers (0x8E..0x8F) & horizon mist (0x90)
    # Note: 0x8C..0x8D (2x1 small cloud) and 0xED..0xF4 (4x2 large cloud) are extracted directly
    # from the reference background sheets and pre-shifted across the 3 CHR parallax phases!
    PARALLAX_ACCENTS = {
        "normal": [
            ["........", ".33.....", "........", ".....22.", "........", "..232...", "........", "........"],
            ["........", "....22..", "........", ".32.....", "........", "......2.", "........", "........"],
            ["........", "........", "........", "..222...", ".23332..", "22222222", "11222211", "11111111"],
        ],
        "icy": [
            ["..3.....", "........", "......3.", "........", "...2....", "........", ".3......", ".....2.."],
            [".....3..", "........", ".2......", "........", "......3.", "........", "..2.....", "........"],
            ["........", "........", "..33....", ".33332..", "22333222", "22222222", "12222221", "11111111"],
        ],
        "hellish": [
            ["........", "..3.....", "........", ".....2..", "........", ".2......", "....3...", "........"],
            ["........", ".....2..", "..3.....", "........", "......2.", "........", ".3......", "........"],
            ["........", "........", "........", "..221...", "1232211.", "11222111", "11111111", "11111111"],
        ],
        "wartorn": [
            ["........", "...2....", "........", "......3.", "........", ".2......", "........", "....2..."],
            ["........", ".3......", "........", "....2...", "........", "......2.", "........", "..2....."],
            ["........", "........", "........", "..121...", ".122211.", "11222111", "11111111", "11111111"],
        ],
        "sky": [
            ["........", "..3.....", ".323....", "..3.....", "........", ".....2..", "........", "........"],
            ["........", ".....3..", "........", ".2......", "........", "...3....", "..323...", "...3...."],
            ["........", "........", ".333....", "333332..", "33333332", "23333322", "22232222", "12222212"],
        ],
    }

    def quant_bg_stamp_padded(sheet_im, bbox, tw, th, theme, mode, pad_r=5, pad_l=0, pad_t=0, pad_b=0):
        """Quantize a reference crop into a (tw*8 x th*8) grid with transparent horizontal
        travel headroom so multi-tile parallax shifts (0, 3, 5 px) never clip or wrap."""
        nw, nh = tw * 8, th * 8
        inner_w = max(4, nw - pad_l - pad_r)
        inner_h = max(4, nh - pad_t - pad_b)
        sub = sheet_im.crop(bbox)
        sw, sh = sub.size
        spx = sub.load()
        full = [[0] * nw for _ in range(nh)]
        # Reuse quant_bg_stamp's pixel classifier at exact inner_w x inner_h
        for ty in range(inner_h):
            sy0 = int(ty * sh / inner_h)
            sy1 = max(sy0 + 1, int((ty + 1) * sh / inner_h))
            for tx in range(inner_w):
                sx0 = int(tx * sw / inner_w)
                sx1 = max(sx0 + 1, int((tx + 1) * sw / inner_w))
                c = [0, 0, 0, 0]
                for sy in range(sy0, min(sh, sy1)):
                    for sx in range(sx0, min(sw, sx1)):
                        r, g, b, a = spx[sx, sy]
                        if a < 100 or (r > 248 and g > 248 and b > 248):
                            c[0] += 1
                        else:
                            lum = 0.299 * r + 0.587 * g + 0.114 * b
                            if theme == "hellish":
                                if (r > 180 and g > 105) or lum > 175:
                                    c[3] += 2
                                elif lum < 52:
                                    c[1] += 1
                                else:
                                    c[2] += 1
                            elif theme == "sky":
                                if lum > 225:
                                    c[3] += 1
                                elif lum > 155:
                                    c[2] += 1
                                else:
                                    c[1] += 1
                            elif theme == "icy":
                                if lum > 210:
                                    c[3] += 1
                                elif lum > 115:
                                    c[2] += 1
                                else:
                                    c[1] += 1
                            else:
                                if lum > 222:
                                    c[3] += 1
                                elif lum > 170:
                                    c[2] += 1
                                else:
                                    c[1] += 1
                fg = c[1] + c[2] + c[3]
                tot = fg + c[0]
                if fg * 3 < tot:
                    v = 0
                elif c[3] >= c[2] and c[3] >= c[1]:
                    v = 3
                elif c[2] >= c[1]:
                    v = 2
                else:
                    v = 1
                full[pad_t + ty][pad_l + tx] = v
        return full

    def populate_stage_scenery(bank, theme_key):
        _seal_solid_tiles(bank)
        # Clear unused logo range 0x8C..0xFF cleanly
        for idx in range(0x8C, 0x100):
            bank[idx] = empty_tile()
        # Parallax sky accents 0x8E..0x90 (wisps/snow/embers/stars + horizon mist)
        for off_i, rows in enumerate(PARALLAX_ACCENTS[theme_key]):
            bank[0x8E + off_i] = encode_tile(parse_8x8(rows))
        # Choose source sheet(s): wartorn blends hellish architecture/ruins with dark normal terrain
        src_main = bg_sheets["hellish" if theme_key == "wartorn" else theme_key]
        src_norm = bg_sheets["normal"]
        q_theme  = "hellish" if theme_key == "wartorn" else theme_key

        # Authentic small reference cloud (2x1 = 16x8 at 0x8C..0x8D) with 5px right headroom for parallax
        _put_grid_masked(
            bank, 0x8C,
            quant_bg_stamp_padded(src_main, (2085, 119, 2318, 182), 2, 1, q_theme, "cloud", pad_r=5, pad_l=0, pad_t=1, pad_b=1),
            [(0, 0), (0, 1)],
        )
        # Giant 22x10 Mt. Fuji / Erupting Volcano into the 64 FUJI_SLOTS
        for slot in FUJI_SLOTS:
            bank[slot] = empty_tile()
        for slot, tb in fuji_cache[q_theme][0]:
            bank[slot] = tb
        _put_grid_masked(bank, 0xAF, quant_bg_stamp(src_main, (1344, 400, 1648, 960), 4, 5, q_theme, "bldg"), PAGODA_RC)
        _put_grid_masked(bank, 0xC1, quant_bg_stamp(src_main, (1672, 664, 2160, 960), 6, 3, q_theme, "bldg"), SHRINE_RC)
        _put_grid_masked(bank, 0xD3, quant_bg_stamp(src_main, (56, 776, 648, 1256), 4, 4, q_theme, "tree"), TREE_RC)
        _put_grid_masked(bank, 0xE1, quant_bg_stamp(src_main, (56, 1320, 1360, 1480), 6, 2, q_theme, "mtn"), MTNS_RC)
        # Authentic large reference cloud (4x2 = 32x16 at 0xED..0xF4) with 5px right headroom for parallax
        cloud_box = (1677, 420, 2669, 640) if theme_key == "sky" else (1360, 68, 1977, 193)
        _put_grid_masked(
            bank, 0xED,
            quant_bg_stamp_padded(src_main, cloud_box, 4, 2, q_theme, "cloud", pad_r=5, pad_l=0, pad_t=2, pad_b=2),
            CLOUD_RC,
        )
        _put_grid_masked(bank, 0xF5, quant_bg_stamp(src_main, (2432, 856, 2672, 960), 3, 2, q_theme, "bldg"), VILL_RC)
        b_im = src_norm if theme_key in ("normal", "wartorn") else src_main
        b_th = "normal" if theme_key in ("normal", "wartorn") else q_theme
        _put_grid_masked(bank, 0xFB, quant_bg_stamp(b_im, (2392, 1024, 2672, 1256), 2, 2, b_th, "bonsai" if b_th == "normal" else "tree"), BONSAI_RC)
        _put_grid_masked(bank, 0x7B, quant_bg_stamp(src_main, (1960, 1360, 2024, 1480), 1, 2, q_theme, "bldg"), [(0, 0), (1, 0)])
        _put_grid_masked(bank, 0x7D, quant_bg_stamp(src_main, (2160, 1408, 2448, 1480), 2, 1, q_theme, "bldg"), [(0, 0), (0, 1)])

    def _shift_multi_tile_strip(base_bank, out_bank, base_idx, tw, th, shift_px):
        """Horizontally shift a tw x th multi-tile bitmap across all its tiles seamlessly."""
        nw, nh = tw * 8, th * 8
        g = [[0] * nw for _ in range(nh)]
        for tr in range(th):
            for tc in range(tw):
                t = _decode_t(base_bank[base_idx + tr * tw + tc])
                for y in range(8):
                    for x in range(8):
                        g[tr * 8 + y][tc * 8 + x] = t[y][x]
        sg = [[row[(x - shift_px) % nw] for x in range(nw)] for row in g]
        for tr in range(th):
            for tc in range(tw):
                out_bank[base_idx + tr * tw + tc] = encode_tile(
                    [[sg[tr * 8 + y][tc * 8 + x] for x in range(8)] for y in range(8)]
                )

    def make_parallax_shift_bank(base_bank, shift_px):
        nb = list(base_bank)
        # Shift authentic 2x1 small reference cloud (0x8C..0x8D) across full 16px width
        _shift_multi_tile_strip(base_bank, nb, 0x8C, 2, 1, shift_px)
        # Shift 8x8 sky wisps/snow/embers & horizon mist (0x8E..0x90)
        for idx in range(0x8E, 0x91):
            g = _decode_t(base_bank[idx])
            sg = [[row[(x - shift_px) & 7] for x in range(8)] for row in g]
            nb[idx] = encode_tile(sg)
        # Shift authentic 4x2 large reference cloud (0xED..0xF4) across full 32px width
        _shift_multi_tile_strip(base_bank, nb, 0xED, 4, 2, shift_px)
        return nb

    for bank_ref, t_key in ((pt0_ice, "icy"), (pt0_hell, "hellish"), (pt0_wartorn, "wartorn"), (pt0_sky, "sky")):
        populate_stage_scenery(bank_ref, t_key)
    pt0_japan[:] = pt0_nj_lv1

    pt0_phase1 = [make_parallax_shift_bank(b, 3) for b in (pt0_japan, pt0_ice, pt0_hell, pt0_wartorn, pt0_sky)]
    pt0_phase2 = [make_parallax_shift_bank(b, 5) for b in (pt0_japan, pt0_ice, pt0_hell, pt0_wartorn, pt0_sky)]

    # Build hero-swapped PT1 banks for SAMURAI, NINJA, and ASHIGARU (from different-heroes.png):
    #   Banks 21..23: Adventure Traversal + Shooting Range (copies of Bank 13 with hero poses swapped)
    #   Banks 24..26: Boss Bank 1 (Daitengu / Kenshin — Stages 1, 6, 12) for Samurai / Ninja / Ashigaru
    #   Banks 27..29: Boss Bank 4 (Oni — Stages 2, 10) for Samurai / Ninja / Ashigaru
    alt_heroes = load_alt_hero_poses()
    HERO_POSE_SLOTS = [
        (0x00, 0), (0x04, 1), (0x08, 2), (0x0C, 3), (0x10, 4),
        (0x14, 7), (0x18, 8), (0x1C, 6), (0x24, 5), (0x2C, 9),
    ]

    def make_hero_bank(base_pt1, hero_name):
        b = list(base_pt1)
        poses = alt_heroes[hero_name]
        for base_idx, pose_idx in HERO_POSE_SLOTS:
            tl, tr, bl, br = poses[pose_idx]
            b[base_idx + 0] = encode_tile(tl)
            b[base_idx + 1] = encode_tile(tr)
            b[base_idx + 2] = encode_tile(bl)
            b[base_idx + 3] = encode_tile(br)
        return b

    # --- Wire artist-supplied PNG gizmos (assets/gizmo_sprites.png & assets/hell_tiles_v2.png) ---
    _gizmo_path = os.path.join(REPO_ROOT, "assets", "gizmo_sprites.png")
    _hell_v2_path = os.path.join(REPO_ROOT, "assets", "hell_tiles_v2.png")

    def _sample_rgba_8x8(src_im, box, t1_frac=0.36, t2_frac=0.72, hub=False):
        crop = src_im.crop(box).resize((8, 8), Image.Resampling.BOX)
        px = crop.load()
        opaque = [
            0.299 * px[x, y][0] + 0.587 * px[x, y][1] + 0.114 * px[x, y][2]
            for y in range(8) for x in range(8) if px[x, y][3] >= 96
        ]
        if not opaque:
            return [[0] * 8 for _ in range(8)]
        lo, hi = min(opaque), max(opaque)
        t1 = lo + (hi - lo) * t1_frac
        t2 = lo + (hi - lo) * t2_frac
        grid = [[0] * 8 for _ in range(8)]
        for y in range(8):
            for x in range(8):
                r, g, b, a = px[x, y]
                if a < 96:
                    continue
                lum = 0.299 * r + 0.587 * g + 0.114 * b
                if hi - lo < 18:
                    grid[y][x] = 2
                elif lum <= t1:
                    grid[y][x] = 1
                elif lum <= t2:
                    grid[y][x] = 2
                else:
                    grid[y][x] = 3
        if hub:
            grid[3][3] = 1
            grid[3][4] = 1
            grid[4][3] = 1
            grid[4][4] = 1
        return grid

    _gizmo_im = Image.open(_gizmo_path).convert("RGBA") if os.path.exists(_gizmo_path) else None
    _hell_v2_im = Image.open(_hell_v2_path).convert("RGBA") if os.path.exists(_hell_v2_path) else None
    if _gizmo_im is not None:
        _g_spring   = encode_tile(_sample_rgba_8x8(_gizmo_im, (467, 1076, 680, 1275)))
        _g_icicle   = encode_tile(_sample_rgba_8x8(_gizmo_im, (0, 765, 213, 1006)))
        _g_fall_ici = encode_tile(_sample_rgba_8x8(_gizmo_im, (240, 765, 383, 1020)))
        _g_stalact  = encode_tile(_sample_rgba_8x8(_gizmo_im, (793, 765, 1006, 1006)))
        _g_target   = encode_tile(_sample_rgba_8x8(_gizmo_im, (255, 382, 383, 510)))
        _g_gate_on  = encode_tile(_sample_rgba_8x8(_gizmo_im, (1360, 382, 1488, 510)))
        _g_gate_off = encode_tile(_sample_rgba_8x8(_gizmo_im, (1756, 382, 1884, 510)))
        _g_plat_end = encode_tile(_sample_rgba_8x8(_gizmo_im, (0, 0, 213, 255)))
        _g_plat_mid = encode_tile(_sample_rgba_8x8(_gizmo_im, (226, 0, 440, 213)))
        _g_buzz0    = encode_tile(_sample_rgba_8x8(_gizmo_im, (0, 510, 255, 765), hub=True))
        _g_buzz1    = encode_tile(_sample_rgba_8x8(_gizmo_im, (269, 510, 510, 765), hub=True))
        _g_magatama = encode_tile(_sample_rgba_8x8(_gizmo_im, (56, 1317, 199, 1502)))

        # Upgrade BG tiles on standard PT0 & PT0_ICE (propagates to custom banks 48-52 too!)
        pt0[0x0F]     = _g_spring
        pt0_ice[0x0F] = _g_spring
        pt0[0x1F]     = _g_icicle
        pt0_ice[0x1F] = _g_icicle
        pt0[0x8C]     = _g_target
        pt0[0x8D]     = _g_gate_on
        pt0[0x8E]     = _g_gate_off

        # Upgrade Adventure Traversal sprites in pt1_adv_enemies (inherited by all 4 hero banks!)
        # 16x16 4-quadrant mirrored spinning Super Meat Boy buzzsaw (TL quadrants at 0x38/0x39, 0 deg & 22.5 deg!)
        _g_buzz16_0 = encode_tile(parse_8x8([
            "......13",
            ".....123",
            "..11.123",
            "..231233",
            "...23322",
            ".1123211",
            "1233321.",
            "1333221.",
        ]))
        _g_buzz16_1 = encode_tile(parse_8x8([
            "....12..",
            "....1321",
            "...12332",
            ".1123333",
            "12333222",
            ".1233211",
            "..23321.",
            "..12221.",
        ]))
        pt1_adv_enemies[0x38] = _g_buzz16_0  # Adventure 16x16 Spinning Buzzsaw F0 (TL quadrant)
        pt1_adv_enemies[0x39] = _g_buzz16_1  # Adventure 16x16 Spinning Buzzsaw F1 (TL quadrant)
        pt1_adv_enemies[0x3A] = _g_plat_end  # Moving Girder End-Cap + Pulley Wheel
        pt1_adv_enemies[0x42] = _g_plat_mid  # Moving Girder Center Beam
        pt1_adv_enemies[0x44] = _g_fall_ici  # Falling Ice Icicle / Stalactite
        pt1_adv_enemies[0x45] = _g_magatama  # Spirit Magatama Dash Refresh Crystal
        # Keep crisp 8x8 artist buzzsaws for Arcade/Multiplayer in pt1
        pt1[0x38] = _g_buzz0
        pt1[0x39] = _g_buzz1

    _g_hell_crm = encode_tile(_sample_rgba_8x8(_hell_v2_im, (170 * 8, 0, 170 * 9, 170))) if _hell_v2_im is not None else None
    if _g_hell_crm is not None:
        pt0[0x0D] = _g_hell_crm

    pt1_adv_samurai  = make_hero_bank(pt1_adv_enemies, "samurai")
    pt1_adv_ninja    = make_hero_bank(pt1_adv_enemies, "ninja")
    pt1_adv_ashigaru = make_hero_bank(pt1_adv_enemies, "ashigaru")

    pt1_b1_samurai   = make_hero_bank(pt1, "samurai")
    pt1_b1_ninja     = make_hero_bank(pt1, "ninja")
    pt1_b1_ashigaru  = make_hero_bank(pt1, "ashigaru")

    pt1_b4_samurai   = make_hero_bank(pt1_oni, "samurai")
    pt1_b4_ninja     = make_hero_bank(pt1_oni, "ninja")
    pt1_b4_ashigaru  = make_hero_bank(pt1_oni, "ashigaru")

    # Embed Samurai/Ninja/Ashigaru SPR_WIN poses into pt1_tele (Bank 20) at 0x00/0x04/0x08
    # (Bowkai SPR_WIN stays at 0x2C) so the selected hero never flickers to Bowkai during teleport!
    for slot_base, h_name in ((0x00, "samurai"), (0x04, "ninja"), (0x08, "ashigaru")):
        tl, tr, bl, br = alt_heroes[h_name][9]
        pt1_tele[slot_base + 0] = encode_tile(tl)
        pt1_tele[slot_base + 1] = encode_tile(tr)
        pt1_tele[slot_base + 2] = encode_tile(bl)
        pt1_tele[slot_base + 3] = encode_tile(br)

    # 128 KB CHR-ROM = 32 x 4KB MMC1 banks (NES_CHR_BANKS = 16 in nes.cfg):
    #   Bank 0: PT0 default background (Splash, Title, Menu, Arcade)
    #   Bank 1: PT1 Boss sprites (Daitengu, Kenshin, Shogun — Bowkai hero)
    #   Bank 2: PT1 Yuki-Onna sprites
    #   Bank 3: PT1 Tsuchigumo sprites
    #   Bank 4: PT1 Oni sprites (Bowkai hero)
    #   Bank 5: PT1 Gashadokuro sprites (48x16 spiky femur bone at 0xE0..0xEB)
    #   Bank 6: PT0 Gashadokuro IDLE (full-height 13x21 BG skeleton)
    #   Bank 7: PT0 Gashadokuro ROAR (full-height 13x21 roaring BG skeleton)
    #   Bank 8: PT1 Nine-Tailed Fox / Tamamo sprites
    #   Bank 9: PT0 Yamata-no-Orochi full-screen 26x21 BG (frame 0)
    #   Bank 10: PT0 Yamata-no-Orochi full-screen 26x21 BG (frame 1)
    #   Bank 11: PT1 Yamata-no-Orochi sprites
    #   Bank 12: PT1 Nure-onna sprites
    #   Bank 13: PT1 Adventure standard enemies + 5-Arrow Atlas (Bowkai hero)
    #   Banks 14..18: PT0 Stage tilesets + Scenic Atlas: Japan, Ice, Hell, Wartorn, Sky
    #   Bank 19: PT1 Arcade/Multiplayer/Trials sprites + 5-Arrow Atlas
    #   Bank 20: PT1 6-Frame Zone Teleportation Beam (mapped during adv.clear == 2)
    #   Banks 21..23: PT1 Adventure Traversal (Samurai, Ninja, Ashigaru)
    #   Banks 24..26: PT1 Boss Bank 1 — Daitengu/Kenshin (Samurai, Ninja, Ashigaru)
    #   Banks 27..29: PT1 Boss Bank 4 — Oni (Samurai, Ninja, Ashigaru)
    #   Banks 30..31: 2 spare 4KB CHR banks
    # Build all 10 imposing 48x48 multi-palette boss pose banks (1KB banks 112..178)
    # + 4KB projectile base banks 24..27 (Raijin, Ushi-oni, Kamaitachi, Otakemaru)
    from gen_bosses48 import build_all_bosses48
    new_boss_pt1, pose_banks_1k = build_all_bosses48(pt1)

    # 256 KB CHR-ROM = 256 x 1KB MMC3 banks (NES_CHR_BANKS = 32 in nes.cfg):
    #   4KB Banks 0..23  (1KB 0..95):   Base PT0/PT1, existing boss projectile banks, traversal, heroes R2=(52,84,88,92)
    #   4KB Banks 24..27 (1KB 96..111): Raijin, Ushi-oni, Kamaitachi, Otakemaru projectile base banks
    #   1KB Banks 112..178 (67 KB):     All 67 imposing 48x48 multi-palette boss poses (mapped to MMC3 R4!)
    #   1KB Bank 179 (1 KB):            Alignment pad
    #   1KB Banks 180..181 (2 KB):      Level 1 Normal Japan animated water frame 2 (swapped via MMC3 R0!)
    #   1KB Banks 182..183 (2 KB):      Alignment pad
    #   4KB Bank 46 (1KB 184..187):     Level 2 Normal Japan (Bamboo Hills & Village Outskirts)
    #   4KB Bank 47 (1KB 188..191):     Level 3 Normal Japan (Mountain Shrine & Temple Grounds)
    #   1KB Banks 192..255 (64 KB):     64 spare 1KB CHR banks for future expansion
    # Build Adventure Traversal R4 1KB banks (1KB 179 & 1KB 182) containing the 5-pose
    # Running Ninja enemy (0x80..0x93) + 3-frame spinning Shuriken (0x94..0x96) + split
    # Powerup Pickup Labels (0x98..0xB5: labels 1..5 in Bank 179, labels 6..9 in Bank 182)
    # + Drill/Bramble/Brick Chunk (0xB6..0xBF, copied verbatim from pt1_adv_enemies).
    _nj_en_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "ninja-enemy.png")).convert("RGBA")
    _nj_en_px = _nj_en_im.load()
    _nj_en_boxes = [
        (60, 586, 424, 946),    # 0x9E..0xA1: run_1 (facing right, full 16px height)
        (496, 586, 860, 946),   # 0xA2..0xA5: run_2
        (932, 586, 1295, 945),  # 0xA6..0xA9: throw_windup
        (1368, 586, 1734, 945), # 0xAA..0xAD: throw_release
        (1803, 586, 2168, 946), # 0xAE..0xB1: throw_follow
    ]
    _nj_eye_slits = [(2, 13), (2, 12), (4, 12), (2, 11), (2, 12)]
    _nj_shur_boxes = [
        (2233, 714, 2344, 816), # 0xB2: shuriken_1
        (2396, 714, 2509, 816), # 0xB3: shuriken_2
        (2561, 714, 2674, 816), # 0xB4: shuriken_3
    ]

    def _nj_cls_body(r, g, b, a):
        if a < 128 or (r > 238 and g > 238 and b > 238):
            return 0
        if r > 130 and r > g * 1.45 and r > b * 1.55:
            return 2  # crimson flowing scarf
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        if lum >= 145 or (r > 180 and g > 130 and b > 95):
            return 3  # peach skin, eyes, shin-guard / shuriken highlights
        return 1      # dark shinobi outfit & outline

    def _nj_extract_16x16(box, eye_rc):
        x0, y0, x1, y1 = box
        bw, bh = x1 - x0, y1 - y0
        cx_raw = [x for x in range(x0, x1)
                  if sum(1 for y in range(y0, y1) if _nj_en_px[x, y][0] < 90 and _nj_en_px[x, y][1] < 90 and _nj_en_px[x, y][2] < 90) > bh * 0.75]
        cy_raw = [y for y in range(y0, y1)
                  if sum(1 for x in range(x0, x1) if _nj_en_px[x, y][0] < 90 and _nj_en_px[x, y][1] < 90 and _nj_en_px[x, y][2] < 90) > bw * 0.75]
        cx_lines = {x + d for x in cx_raw for d in (-2, -1, 0, 1, 2)}
        cy_lines = {y + d for y in cy_raw for d in (-2, -1, 0, 1, 2)}
        xs, ys = [], []
        for y in range(y0, y1):
            if y in cy_lines: continue
            for x in range(x0, x1):
                if x in cx_lines: continue
                if _nj_cls_body(*_nj_en_px[x, y]) != 0:
                    xs.append(x); ys.append(y)
        ax0, ay0, ax1, ay1 = min(xs), min(ys), max(xs) + 1, max(ys) + 1
        aw, ah = ax1 - ax0, ay1 - ay0
        # Fill full 16x16 sprite box so Ninja matches the Shadow Archer Sentry's full 16px height!
        grid = [[0] * 16 for _ in range(16)]
        for ty in range(16):
            sy0 = ay0 + int(ty * ah / 16)
            sy1 = max(sy0 + 1, ay0 + int((ty + 1) * ah / 16))
            for tx in range(16):
                sx0 = ax0 + int(tx * aw / 16)
                sx1 = max(sx0 + 1, ax0 + int((tx + 1) * aw / 16))
                cnt = [0, 0, 0, 0]
                for sy in range(sy0, min(ay1, sy1)):
                    if sy in cy_lines: continue
                    for sx in range(sx0, min(ax1, sx1)):
                        if sx in cx_lines: continue
                        cnt[_nj_cls_body(*_nj_en_px[sx, sy])] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                tot = fg + cnt[0]
                if tot == 0 or fg * 3 < tot:
                    continue
                if cnt[2] * 3 >= fg:
                    grid[ty][tx] = 2
                elif cnt[3] * 3 >= fg:
                    grid[ty][tx] = 3
                else:
                    grid[ty][tx] = 1
        grid[eye_rc[0]][eye_rc[1]] = 3
        return grid

    def _nj_extract_shur_8x8(box, idx):
        x0, y0, x1, y1 = box
        def cls(r, g, b, a):
            if a < 128 or (r > 240 and g > 240 and b > 240):
                return 0
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 85: return 1
            if lum >= 152: return 3
            return 2
        xs, ys = [], []
        for y in range(y0, y1):
            for x in range(x0, x1):
                if cls(*_nj_en_px[x, y]) != 0:
                    xs.append(x); ys.append(y)
        ax0, ay0, ax1, ay1 = min(xs), min(ys), max(xs) + 1, max(ys) + 1
        aw, ah = ax1 - ax0, ay1 - ay0
        grid = [[0] * 8 for _ in range(8)]
        for ty in range(8):
            sy0 = ay0 + int(ty * ah / 8)
            sy1 = max(sy0 + 1, ay0 + int((ty + 1) * ah / 8))
            for tx in range(8):
                sx0 = ax0 + int(tx * aw / 8)
                sx1 = max(sx0 + 1, ax0 + int((tx + 1) * aw / 8))
                cnt = [0, 0, 0, 0]
                for sy in range(sy0, min(ay1, sy1)):
                    for sx in range(sx0, min(ax1, sx1)):
                        cnt[cls(*_nj_en_px[sx, sy])] += 1
                fg = cnt[1] + cnt[2] + cnt[3]
                tot = fg + cnt[0]
                if tot == 0 or fg * 3 < tot:
                    continue
                if cnt[3] * 2 >= fg: grid[ty][tx] = 3
                elif cnt[1] >= cnt[2]: grid[ty][tx] = 1
                else: grid[ty][tx] = 2
        if idx < 2:
            grid[4][4] = 1  # crisp center axle hole on crisp shuriken frames
        return grid

    r4_ninja_lo = [bytes(16)] * 64
    r4_ninja_hi = [bytes(16)] * 64
    # Labels 1..5 at 0x80..0x9D (local 0x00..0x1D) in Bank 179; Labels 6..9 at 0x80..0x97 in Bank 182
    # Keeps MIRROR SHIELD at exact 0x80..0x85 matching Arcade Bank 19 & verify_rom.lua!
    for lbl_i, lbl_tiles in enumerate(pup_lbl_tiles_all):
        if lbl_i < 5:
            base = lbl_i * 6               # 0x80..0x9D in Bank 179
            for t_off, tb in enumerate(lbl_tiles):
                r4_ninja_lo[base + t_off] = tb
        else:
            base = (lbl_i - 5) * 6         # 0x80..0x97 in Bank 182
            for t_off, tb in enumerate(lbl_tiles):
                r4_ninja_hi[base + t_off] = tb
    # Running Ninja 5 poses at 0x9E..0xB1 (local 0x1E..0x31), identical in both Bank 179 & 182
    for p_idx, (p_box, eye_rc) in enumerate(zip(_nj_en_boxes, _nj_eye_slits)):
        g16 = _nj_extract_16x16(p_box, eye_rc)
        put_16x16_grid(r4_ninja_lo, 0x1E + p_idx * 4, g16)
        put_16x16_grid(r4_ninja_hi, 0x1E + p_idx * 4, g16)
    # 3-frame spinning Shuriken at 0xB2..0xB4 (local 0x32..0x34), identical in both Bank 179 & 182
    for s_idx, s_box in enumerate(_nj_shur_boxes):
        tb = encode_tile(_nj_extract_shur_8x8(s_box, s_idx))
        r4_ninja_lo[0x32 + s_idx] = tb
        r4_ninja_hi[0x32 + s_idx] = tb
    # Preserve shared Drill rubble, Bramble bush, and Brick debris chunk (0xB6..0xBF -> local 0x36..0x3F)
    for loc in range(0x36, 0x40):
        r4_ninja_lo[loc] = pt1_adv_enemies[0x80 + loc]
        r4_ninja_hi[loc] = pt1_adv_enemies[0x80 + loc]

    # Build 1KB Bank 183 (R3_ADV_RAIJIN): Celestial Paradise R3 enemy bank (Stages 10..12).
    # Copies 0x40..0x6F verbatim from pt1_adv_enemies and places 4x 16x16 Ko-Raijin poses
    # (from assets/reference/ko-raijin.png) at 0x70..0x7F (local 0x30..0x3F, facing LEFT, Pal 2 Jade/Cream):
    #   0x70: Float 1 (Row 0 [0])
    #   0x74: Float 2 (Row 0 [2])
    #   0x78: Drum telegraph (Row 1 [2])
    #   0x7C: Throw lightning bolt (Row 2 [1])
    r3_raijin_1k = list(pt1_adv_enemies[0x40:0x80])
    _kr_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "ko-raijin.png")).convert("RGBA")
    _kr_frames = (
        (873,  85, 1049, 272),  # 0x70: Float 1
        (1405, 79, 1581, 266),  # 0x74: Float 2
        (1394, 323, 1581, 510), # 0x78: Drum telegraph
        (1150, 561, 1332, 748), # 0x7C: Throw lightning bolt
    )
    for _ki, _kbox in enumerate(_kr_frames):
        _sub = _kr_im.crop(_kbox)
        _sw, _sh = _sub.size
        _spx = _sub.load()
        _scale = min(16.0 / max(_sw, 182.0), 16.0 / max(_sh, 187.0))
        _nw = max(1, min(16, int(round(_sw * _scale))))
        _nh = max(1, min(16, int(round(_sh * _scale))))
        _ox = (16 - _nw) // 2
        _oy = 16 - _nh
        _grid = [[0] * 16 for _ in range(16)]
        for _ty in range(_nh):
            _sy0 = int(_ty * _sh / _nh)
            _sy1 = max(_sy0 + 1, int((_ty + 1) * _sh / _nh))
            for _tx in range(_nw):
                _sx0 = int(_tx * _sw / _nw)
                _sx1 = max(_sx0 + 1, int((_tx + 1) * _sw / _nw))
                _cnt = [0, 0, 0, 0]
                for _sy in range(_sy0, min(_sh, _sy1)):
                    for _sx in range(_sx0, min(_sw, _sx1)):
                        _r, _g, _b, _a = _spx[_sx, _sy]
                        if _a < 128:
                            _cnt[0] += 1
                        else:
                            _lum = 0.299 * _r + 0.587 * _g + 0.114 * _b
                            if _lum < 58:
                                _cnt[1] += 1  # black outline & eyes
                            elif (_r > 165 and _g > 155 and _b > 145) or (_r > 185 and _g > 135 and _b < 110):
                                _cnt[3] += 1  # white cloud, cream drum, golden horns & lightning
                            else:
                                _cnt[2] += 1  # teal/jade thunder-imp body
                _fg = _cnt[1] + _cnt[2] + _cnt[3]
                _tot = _fg + _cnt[0]
                if _tot == 0 or _fg * 2 < _tot:
                    continue
                if _cnt[3] * 3 >= _fg * 2:
                    _grid[_oy + _ty][_ox + _tx] = 3
                elif _cnt[2] * 3 >= _fg:
                    _grid[_oy + _ty][_ox + _tx] = 2
                elif _cnt[3] >= _cnt[1]:
                    _grid[_oy + _ty][_ox + _tx] = 3
                else:
                    _grid[_oy + _ty][_ox + _tx] = 1
        put_16x16_grid(r3_raijin_1k, 0x30 + _ki * 4, _grid)

    # Build 1KB Bank 216 (R3_ADV_SKEL): Hell Biome R3 enemy bank (Stages 7..9).
    # Copies 0x40..0x7F verbatim from pt1_adv_enemies and places 4x 16x16 Shield Skeleton poses
    # (from assets/reference/shield-skeleton.jpg) at 0x60..0x6F (local 0x20..0x2F, facing LEFT, Pal 3 Gold/White):
    #   0x60: Walk 1 (shield up)
    #   0x64: Walk 2 (shield up)
    #   0x68: Shield brace / guard
    #   0x6C: Spear thrust attack (guard OPEN — vulnerable!)
    r3_skel_1k = list(pt1_adv_enemies[0x40:0x80])
    _sk_im = Image.open(os.path.join(REPO_ROOT, "assets", "reference", "shield-skeleton.jpg")).convert("RGB")
    _sk_frames = (
        (458,   29,  654,  232),  # 0x60: Walk 1 (shield up)
        (1132,  30, 1328,  232),  # 0x64: Walk 2 (shield up)
        (1115, 303, 1276,  485),  # 0x68: Shield brace / guard
        (1088, 1061, 1304, 1251), # 0x6C: Spear thrust (guard open!)
    )
    for _si, _sbox in enumerate(_sk_frames):
        _sub = _sk_im.crop(_sbox)
        _sw, _sh = _sub.size
        _spx = _sub.load()
        _scale = min(16.0 / max(_sw, 200.0), 16.0 / max(_sh, 204.0))
        _nw = max(1, min(16, int(round(_sw * _scale))))
        _nh = max(1, min(16, int(round(_sh * _scale))))
        _ox = (16 - _nw) // 2
        _oy = 16 - _nh
        _grid = [[0] * 16 for _ in range(16)]
        for _ty in range(_nh):
            _sy0 = int(_ty * _sh / _nh)
            _sy1 = max(_sy0 + 1, int((_ty + 1) * _sh / _nh))
            for _tx in range(_nw):
                _sx0 = int(_tx * _sw / _nw)
                _sx1 = max(_sx0 + 1, int((_tx + 1) * _sw / _nw))
                _cnt = [0, 0, 0, 0]
                for _sy in range(_sy0, min(_sh, _sy1)):
                    for _sx in range(_sx0, min(_sw, _sx1)):
                        _r, _g, _b = _spx[_sx, _sy]
                        if _r < 36 and _g < 36 and _b < 36:
                            _cnt[0] += 1
                        elif _b > 115 or (_r > 180 and _g > 180 and _b > 165):
                            _cnt[3] += 1  # white bones/skull, bright blue-white shield face & spear tip
                        else:
                            _cnt[2] += 1  # bronze-gold straw hat, armor vest, spear shaft, shield rim
                _fg = _cnt[2] + _cnt[3]
                _tot = _fg + _cnt[0]
                if _tot == 0 or _fg * 3 < _tot:
                    continue
                if _cnt[3] * 2 >= _fg:
                    _grid[_oy + _ty][_ox + _tx] = 3
                else:
                    _grid[_oy + _ty][_ox + _tx] = 2
        put_16x16_grid(r3_skel_1k, 0x20 + _si * 4, _grid)

    assert len(pose_banks_1k) == 67, f"Expected 67 pose_banks_1k, got {len(pose_banks_1k)}"
    nj_extra_1k = (
        b"".join(r4_ninja_lo)            # 1KB 179: Ninja enemy + Shuriken + Labels 1..5 + B6..BF
        + b"".join(nj_lv1_w2_lo2k)       # 1KB 180..181 (2KB Level 1 water_02)
        + b"".join(r4_ninja_hi)          # 1KB 182: Ninja enemy + Shuriken + Labels 6..9 + B6..BF
        + b"".join(r3_raijin_1k)         # 1KB 183: R3_ADV_RAIJIN (Stages 10..12 Ko-Raijin at 0x70..0x7F)
        + b"".join(pt0_nj_lv2)           # 1KB 184..187 (4KB Bank 46: Level 2)
        + b"".join(pt0_nj_lv3)           # 1KB 188..191 (4KB Bank 47: Level 3)
    )
    spare_1k = 256 - (28 * 4 + len(pose_banks_1k) + len(nj_extra_1k) // 1024)
    assert spare_1k >= 0, f"CHR overflow: {spare_1k}"
    chr_data = (
        b"".join(pt0) + b"".join(pt1) + b"".join(pt1_yuki) + b"".join(pt1_tsuchi)
        + b"".join(pt1_oni) + b"".join(pt1_gasha) + b"".join(pt0_gasha_idle) + b"".join(pt0_gasha_roar)
        + b"".join(pt1_fox) + b"".join(pt0_orochi0) + b"".join(pt0_orochi1) + b"".join(pt1_orochi)
        + b"".join(pt1_nure) + b"".join(pt1_adv_enemies)
        + b"".join(pt0_japan) + b"".join(pt0_ice) + b"".join(pt0_hell) + b"".join(pt0_wartorn) + b"".join(pt0_sky)
        + b"".join(pt1_arcade) + b"".join(pt1_tele)
        + b"".join(pt1_adv_samurai) + b"".join(pt1_adv_ninja) + b"".join(pt1_adv_ashigaru)
        + b"".join(new_boss_pt1["raijin"]) + b"".join(new_boss_pt1["ushioni"])
        + b"".join(new_boss_pt1["kamaitachi"]) + b"".join(new_boss_pt1["otakemaru"])
        + b"".join(pose_banks_1k)
        + nj_extra_1k
        + bytes(spare_1k * 1024)
    )
    assert len(chr_data) == 262144, f"Expected 262144 bytes, got {len(chr_data)}"

    # Apply any persistent user custom tilesets (4KB CHR banks 48..63) saved via the Tileset Creator Wizard
    _ct_path = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")
    if os.path.exists(_ct_path):
        import json as _json
        with open(_ct_path, "r", encoding="utf-8") as _ctf:
            _ct_doc = _json.load(_ctf)
        _chr_mut = bytearray(chr_data)
        _ct_cnt = 0
        for _ts in _ct_doc.get("tilesets", []):
            _b = int(_ts.get("chr0", 0))
            _cfile = os.path.join(REPO_ROOT, "assets", "custom_tilesets", f"{_ts['id']}.chr")
            if 48 <= _b <= 63 and os.path.exists(_cfile):
                with open(_cfile, "rb") as _bf:
                    _raw_bank = _bf.read()
                if len(_raw_bank) == 4096:
                    _chr_mut[_b * 4096 : (_b + 1) * 4096] = _raw_bank
                    # Preserve our SMB/Celeste tiles (< > C I S at 0x0B..0x0F) in blank low slots of custom banks
                    for _ci in range(0x0B, 0x10):
                        _co = _b * 4096 + _ci * 16
                        if not any(_chr_mut[_co : _co + 16]):
                            _chr_mut[_co : _co + 16] = pt0_ice[_ci]
                    # Apply artist Hell PNG upgrades onto Bank 52 (japan_hell_biome)
                    if _b == 52 and _gizmo_im is not None:
                        _chr_mut[_b * 4096 + 0x8C * 16 : _b * 4096 + 0x8D * 16] = _g_stalact
                        if _g_hell_crm is not None:
                            _chr_mut[_b * 4096 + 0x0D * 16 : _b * 4096 + 0x0E * 16] = _g_hell_crm
                    _ct_cnt += 1
        if _ct_cnt:
            # Build custom parallax cloud sprite R5 slices (bank 63 chunks 252=hero, 253=Daitengu boss)
            # at unused flat-stage HUD slots 0xE0..0xE9 so OAM_BEHIND renders clouds_02 & clouds_06 at 1px parallax.
            _c02 = _c06 = None
            _ct_bank = 49
            for _ts in _ct_doc.get("tilesets", []):
                _els = {e["id"]: e for e in _ts.get("elements", []) if isinstance(e, dict)} if isinstance(_ts.get("elements"), list) else (_ts.get("elements") or {})
                if "clouds_02" in _els and "clouds_06" in _els:
                    _ct_bank = int(_ts.get("chr0", 49))
                    _c02 = [int(c[2]) & 0xFF for c in sorted(_els["clouds_02"].get("cells", []), key=lambda x: (x[1], x[0]))]
                    _c06 = [int(c[2]) & 0xFF for c in sorted(_els["clouds_06"].get("cells", []), key=lambda x: (x[1], x[0]))]
                    break
            if _c02 and _c06 and len(_c02) == 6 and len(_c06) == 4:
                for _ck_idx, _src_b in ((252, 13), (253, 1)):
                    _dst_off = _ck_idx * 1024
                    _src_off = _src_b * 4096 + 0xC0 * 16
                    _chr_mut[_dst_off : _dst_off + 1024] = _chr_mut[_src_off : _src_off + 1024]
                    for _k, _ti in enumerate(_c02):
                        _s = _ct_bank * 4096 + _ti * 16
                        _d = _dst_off + (0x20 + _k) * 16
                        _chr_mut[_d : _d + 16] = _chr_mut[_s : _s + 16]
                    for _k, _ti in enumerate(_c06):
                        _s = _ct_bank * 4096 + _ti * 16
                        _d = _dst_off + (0x26 + _k) * 16
                        _chr_mut[_d : _d + 16] = _chr_mut[_s : _s + 16]
                    # Also pack the 4 16x16 Swirling Portal Vortex OAM sprite tiles (0xEC..0xEF) from Bank 58 (0xE6..0xE9)!
                    for _k in range(4):
                        _s = 58 * 4096 + (0xE6 + _k) * 16
                        _d = _dst_off + (0x2C + _k) * 16
                        if any(_chr_mut[_s : _s + 16]):
                            _chr_mut[_d : _d + 16] = _chr_mut[_s : _s + 16]
            chr_data = bytes(_chr_mut)
            print(f"Applied {_ct_cnt} custom tileset bank(s) from assets/custom_tilesets/")

    # Place 1KB Bank 216 (R3_ADV_SKEL: Hell Biome Shield Skeleton at 0x60..0x6F)
    _chr_mut_sk = bytearray(chr_data)
    _chr_mut_sk[216 * 1024 : 217 * 1024] = b"".join(r3_skel_1k)

    # -------------------------------------------------------------------------
    # Title Screen PT0 Bank (4KB Bank 55 = 1KB 220..223) +
    # 3 Animated Lightning Bolt 2KB Sprite Banks (1KB 224..229 -> R4+R5 0x80..0xFF)
    # Generated from assets/reference/title-screen.jpeg and lightning-bolts.png.
    # -------------------------------------------------------------------------
    _ts_jpg = os.path.join(REPO_ROOT, "assets", "reference", "title-screen.jpeg")
    _lb_png = os.path.join(REPO_ROOT, "assets", "reference", "lightning-bolts.png")
    if os.path.exists(_ts_jpg) and os.path.exists(_lb_png):
        _NES_TITLE_RGB = {
            0x0F: (0, 0, 0),
            0x0C: (0, 64, 96),
            0x16: (184, 36, 16),
            0x17: (160, 72, 0),
            0x27: (236, 148, 20),
            0x30: (248, 248, 248),
            0x38: (244, 228, 128),
        }
        _TITLE_PALS = [
            [0x0F, 0x16, 0x27, 0x30],  # Pal 0: Katakana + BOWKAI upper chrome (red, gold, white)
            [0x0F, 0x16, 0x17, 0x27],  # Pal 1: BOWKAI lower chrome + TURBO (red, burnt orange, gold)
            [0x0F, 0x0C, 0x38, 0x30],  # Pal 2: Night sky, dithered clouds, crescent moon, stars
            [0x0F, 0x0C, 0x27, 0x30],  # Pal 3: Castle torches, menu text, cursor, moonlit ground
        ]
        _TITLE_PALS_RGB = [[_NES_TITLE_RGB[c] for c in p] for p in _TITLE_PALS]

        def _tdist2(c1, c2):
            dr = c1[0] - c2[0]; dg = c1[1] - c2[1]; db = c1[2] - c2[2]
            return dr * dr * 2 + dg * dg * 3 + db * db * 2

        _tim = Image.open(_ts_jpg).convert("RGB")
        _tpx = _tim.load()
        _tsmall = [[None] * 256 for _ in range(192)]
        for _y in range(192):
            for _x in range(256):
                _rs, _gs, _bs = [], [], []
                for _dy in range(2, 7):
                    for _dx in range(2, 7):
                        _r, _g, _b = _tpx[_x * 9 + _dx, _y * 9 + _dy]
                        _rs.append(_r); _gs.append(_g); _bs.append(_b)
                _rs.sort(); _gs.sort(); _bs.sort()
                _tsmall[_y][_x] = (_rs[12], _gs[12], _bs[12])

        _y_shift = -24  # Places katakana at y=8 (row 1) and mountain base at y=98 (row 12)
        _t_attr_grid = []
        for _by in range(7):  # 7 attr rows = 14 tile rows (y=0..111)
            _arow = []
            for _bx in range(16):
                _bp, _be = 2, 10**18
                for _pi in range(4):
                    _e = 0
                    _pal = _TITLE_PALS_RGB[_pi]
                    for _dy in range(16):
                        _sy = _by * 16 + _dy - _y_shift
                        if _sy < 0 or _sy >= 192:
                            continue
                        for _dx in range(16):
                            _rgb = _tsmall[_sy][_bx * 16 + _dx]
                            _e += min(_tdist2(_rgb, _pc) for _pc in _pal)
                    if _e < _be:
                        _be = _e; _bp = _pi
                # Keep BOWKAI's lower burnt-orange chrome band uniform across all letters
                if _by == 2 and 3 <= _bx <= 12:
                    _bp = 1
                _arow.append(_bp)
            _t_attr_grid.append(_arow)

        # Pack top 4 NES attribute rows (32 bytes covering tile rows 0..15;
        # bottom half of attr row 3 = tile rows 14..15 uses Pal 3 for menu text)
        _title_attr_32 = []
        for _ar in range(4):
            for _ac in range(8):
                _tl = _t_attr_grid[_ar * 2][_ac * 2]
                _tr = _t_attr_grid[_ar * 2][_ac * 2 + 1]
                if _ar == 3:
                    _bl = 3
                    _br = 3
                else:
                    _bl = _t_attr_grid[_ar * 2 + 1][_ac * 2]
                    _br = _t_attr_grid[_ar * 2 + 1][_ac * 2 + 1]
                _title_attr_32.append(_tl | (_tr << 2) | (_bl << 4) | (_br << 6))

        # Build PT0 Bank 55: reserve essential UI tiles + used uppercase ASCII letters
        pt0_title = [empty_tile() for _ in range(256)]
        _title_used_chars = sorted(set("ADVENTUREMODMLTIPLYRSHOOTINGRANGEGALLIABELGICASYSTEMS"))
        _title_reserved = {0x00, 0x02, 0x03, 0x10, 0x20} | {ord(c) for c in _title_used_chars}
        pt0_title[0x02] = pt0[0x02]  # TILE_DIVIDER
        pt0_title[0x03] = pt0[0x03]  # TILE_CURSOR
        # Moonlit night ground ridge (tile 0x10, Pal 3: color 1 = $0C moonlit blue -> flashes cyan with lightning!)
        _title_gnd_grid = [
            [1, 1, 1, 1, 1, 1, 1, 1],
            [1, 1, 0, 1, 1, 1, 0, 1],
            [0, 1, 0, 0, 1, 0, 0, 0],
            [0, 0, 0, 1, 0, 0, 1, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
        ]
        pt0_title[0x10] = encode_tile(_title_gnd_grid)
        for _ch in _title_used_chars:
            pt0_title[ord(_ch)] = pt0[ord(_ch)]

        _free_slots = [i for i in range(256) if i not in _title_reserved]
        _tile_to_idx = {empty_tile(): 0x00}
        _title_art_map = []
        _alloc_pos = 0
        for _ty in range(14):
            for _tx in range(32):
                _pi = _t_attr_grid[_ty // 2][_tx // 2]
                _pal = _TITLE_PALS_RGB[_pi]
                _tgrid = []
                for _dy in range(8):
                    _sy = _ty * 8 + _dy - _y_shift
                    _row = []
                    for _dx in range(8):
                        if _sy < 0 or _sy >= 192:
                            _row.append(0)
                        else:
                            _rgb = _tsmall[_sy][_tx * 8 + _dx]
                            _row.append(min(range(4), key=lambda k: _tdist2(_rgb, _pal[k])))
                    _tgrid.append(_row)
                _enc = encode_tile(_tgrid)
                if _enc not in _tile_to_idx:
                    assert _alloc_pos < len(_free_slots), f"Title PT0 overflow: {_alloc_pos} >= {len(_free_slots)}"
                    _slot = _free_slots[_alloc_pos]
                    _alloc_pos += 1
                    pt0_title[_slot] = _enc
                    _tile_to_idx[_enc] = _slot
                _title_art_map.append(_tile_to_idx[_enc])

        _chr_mut_sk[55 * 4096 : 56 * 4096] = b"".join(pt0_title)

        # Build 3 Lightning Bolt 2KB Sprite Banks (1KB 224..229 -> MMC3 R4+R5 tiles 0x80..0xFF)
        _lim = Image.open(_lb_png).convert("RGBA")
        _lw, _lh = _lim.size
        _lpx = _lim.load()
        _lb_bands_y = [(183, 558), (628, 1004), (1074, 1449)]
        _lb_col_cx = [687, 1219, 1749, 2282]
        _lb_tw, _lb_th = 48, 64
        _lb_max_spr = 30

        _bolt_off = []
        _bolt_cnt = []
        _bolt_tile0 = []
        _bolt_xy = []
        for _bi, (_y0, _y1) in enumerate(_lb_bands_y):
            _bank_tiles = [empty_tile() for _ in range(128)]
            _bt_pos = 0
            _scale_y = _lb_th / 376.0
            _sx_scale = min(_scale_y, (_lb_tw - 2) / (405.0 if _bi == 2 else 360.0))
            _src_w = _lb_tw / _sx_scale
            for _fi in range(4):
                _cx_est = _lb_col_cx[_fi]
                _xs = [
                    x for y in range(_y0, _y0 + 55, 2)
                    for x in range(_cx_est - 220, _cx_est + 220, 2)
                    if 0 <= x < _lw and _lpx[x, y][3] > 128
                ]
                _cx = sum(_xs) / len(_xs) if _xs else _cx_est
                _x_left = _cx - _src_w * (0.22 if _bi == 1 else 0.50)
                _grid = [[0] * _lb_tw for _ in range(_lb_th)]
                for _ny in range(_lb_th):
                    _sy0 = _y0 + int(_ny / _scale_y)
                    _sy1 = max(_sy0 + 1, _y0 + int((_ny + 1) / _scale_y))
                    for _nx in range(_lb_tw):
                        _sx0 = int(_x_left + _nx / _sx_scale)
                        _sx1 = max(_sx0 + 1, int(_x_left + (_nx + 1) / _sx_scale))
                        _c0 = _c2 = _c3 = 0
                        for _sy in range(_sy0, min(_y1, _sy1)):
                            for _sx in range(_sx0, _sx1):
                                if _sx < 0 or _sx >= _lw:
                                    continue
                                _r, _g, _b, _a = _lpx[_sx, _sy]
                                if _a < 100:
                                    _c0 += 1
                                elif _r > 222 and _g > 222 and _b > 205:
                                    _c3 += 1  # white hot core (color 3 = $30)
                                else:
                                    _c2 += 1  # electric yellow/cyan glow (color 2 = $28)
                        _fg = _c2 + _c3
                        _tot = _fg + _c0
                        if _fg == 0:
                            continue
                        _thresh = 0.14 if _fi in (0, 3) else 0.22
                        if _fg / max(1, _tot) >= _thresh:
                            _grid[_ny][_nx] = 3 if _c3 >= _c2 else 2

                _ftiles = []
                for _tr in range(_lb_th // 8):
                    for _tc in range(_lb_tw // 8):
                        _pcnt = sum(1 for _dy in range(8) for _dx in range(8) if _grid[_tr * 8 + _dy][_tc * 8 + _dx] != 0)
                        if _pcnt > 0:
                            _tg = [[_grid[_tr * 8 + _dy][_tc * 8 + _dx] for _dx in range(8)] for _dy in range(8)]
                            _ftiles.append((_pcnt, _tc, _tr, _tg))
                if len(_ftiles) > _lb_max_spr:
                    _ftiles.sort(key=lambda x: -x[0])
                    _ftiles = _ftiles[:_lb_max_spr]
                    _ftiles.sort(key=lambda x: (x[2], x[1]))

                assert _bt_pos + len(_ftiles) <= 128, f"Bolt {_bi} overflow: {_bt_pos + len(_ftiles)}"
                _bolt_off.append(len(_bolt_xy))
                _bolt_cnt.append(len(_ftiles))
                _bolt_tile0.append(0x80 + _bt_pos)
                for _, _tc, _tr, _tg in _ftiles:
                    _bank_tiles[_bt_pos] = encode_tile(_tg)
                    _bt_pos += 1
                    _bolt_xy.append((_tr << 4) | _tc)

            _b_base = (224 + _bi * 2) * 1024
            _chr_mut_sk[_b_base : _b_base + 2048] = b"".join(_bank_tiles)

        _out_title_h = os.path.join(REPO_ROOT, "src", "title_screen_data.h")
        with open(_out_title_h, "w") as _thf:
            _thf.write("#ifndef TITLE_SCREEN_DATA_H\n#define TITLE_SCREEN_DATA_H\n\n")
            _thf.write("/* Auto-generated by tools/generate_chr.py from title-screen.jpeg & lightning-bolts.png */\n")
            _thf.write("#define TITLE_CHR0_BANK    55\n")
            _thf.write("#define TITLE_BOLT_R4_BASE 224\n")
            _thf.write("#define TITLE_ART_ROWS     14\n")
            _thf.write("#define TITLE_GROUND_TILE  0x10\n\n")
            _bg_flat = [c for p in _TITLE_PALS for c in p]
            _thf.write("static const unsigned char title_bg_pal[16] = {\n    ")
            _thf.write(", ".join(f"0x{c:02X}" for c in _bg_flat))
            _thf.write("\n};\n\n")
            _thf.write("static const unsigned char title_art_map[448] = {\n")
            for _r in range(14):
                _row_vals = ", ".join(f"0x{v:02X}" for v in _title_art_map[_r * 32 : (_r + 1) * 32])
                _thf.write(f"    {_row_vals},\n")
            _thf.write("};\n\n")
            _thf.write("static const unsigned char title_art_attr[32] = {\n")
            for _r in range(4):
                _row_vals = ", ".join(f"0x{v:02X}" for v in _title_attr_32[_r * 8 : (_r + 1) * 8])
                _thf.write(f"    {_row_vals},\n")
            _thf.write("};\n\n")
            _thf.write("static const unsigned int title_bolt_off[12] = { " + ", ".join(str(v) for v in _bolt_off) + " };\n")
            _thf.write("static const unsigned char title_bolt_cnt[12] = { " + ", ".join(str(v) for v in _bolt_cnt) + " };\n")
            _thf.write("static const unsigned char title_bolt_tile0[12] = { " + ", ".join(f"0x{v:02X}" for v in _bolt_tile0) + " };\n")
            _thf.write(f"static const unsigned char title_bolt_xy[{len(_bolt_xy)}] = {{\n")
            for _i in range(0, len(_bolt_xy), 16):
                _chunk = ", ".join(f"0x{v:02X}" for v in _bolt_xy[_i : _i + 16])
                _thf.write(f"    {_chunk},\n")
            _thf.write("};\n\n#endif\n")
        print(f"Title screen PT0 Bank 55: {_alloc_pos} artwork tiles (+{len(_title_reserved)} UI); 3 lightning bolts in 1KB 224..229 ({len(_bolt_xy)} total metasprites)")

    chr_data = bytes(_chr_mut_sk)

    # Apply any persistent user tile overrides saved via the web NES Tile Editor
    _ov_path = os.path.join(REPO_ROOT, "assets", "chr_overrides.json")
    if os.path.exists(_ov_path):
        import json as _json
        with open(_ov_path, "r", encoding="utf-8") as _ovf:
            _ov = _json.load(_ovf)
        _chr_mut = bytearray(chr_data)
        _ov_cnt = 0
        for _k, _rec in _ov.get("tiles", {}).items():
            try:
                _b, _s = (int(x) for x in _k.split(":"))
                _raw = bytes.fromhex(_rec["hex"])
                _off = _b * 4096 + _s * 16
                if len(_raw) == 16 and 0 <= _off and _off + 16 <= len(_chr_mut):
                    _chr_mut[_off : _off + 16] = _raw
                    _ov_cnt += 1
            except Exception:
                pass
        if _ov_cnt:
            chr_data = bytes(_chr_mut)
            print(f"Applied {_ov_cnt} tile override(s) from assets/chr_overrides.json")

    # Patch Ice, Hell & Heaven animated Geyser sprite tiles (R3=246/216/183, R4=179/182, R2=13/21/22/23)
    try:
        from item_tiles import patch_tiles_chr as _patch_items
        _patch_items(OUT_CHR)
    except Exception:
        pass
    try:
        import build_geyser_sprites as _bgs
        _chr_g = bytearray(chr_data)
        _bgs.patch_chr_bytes(_chr_g)
        chr_data = bytes(_chr_g)
    except Exception as _ge:
        print(f"Warning: could not patch geyser sprites: {_ge}")

    # Patch animated Sonic 16x16 spring sprite tiles (R2=0x3C/0x3E, R3=0x40, R4=0xBD/0xBE) after R3_ADV_ICE is built
    try:
        import spring_tiles as _st
        _chr_s = bytearray(chr_data)
        _st.patch_chr_bytes(_chr_s)
        chr_data = bytes(_chr_s)
    except Exception as _se:
        print(f"Warning: could not patch spring sprites: {_se}")

    # Patch Wall-Embedded Drill Switch (0x1D/0x1C) & Locked Shrine Door (0x1E) into all custom biome banks
    try:
        import build_drill_switch_tiles as _bds
        _chr_d = bytearray(chr_data)
        _bds.patch_chr_bytes(_chr_d)
        chr_data = bytes(_chr_d)
    except Exception as _de:
        print(f"Warning: could not patch drill switch tiles: {_de}")

    # Patch 90-deg Rotated Ceiling Slopes (0x19/0x1A/0x1B) into all custom biome banks
    try:
        import build_ceiling_slope_tiles as _bcs
        _chr_cs = bytearray(chr_data)
        _bcs.patch_chr_bytes(_chr_cs)
        chr_data = bytes(_chr_cs)
    except Exception as _cse:
        print(f"Warning: could not patch ceiling slope tiles: {_cse}")

    # Patch Bank 51 Ice Prism -> Switch Background Tutorial Sign
    try:
        import install_prism_tutorial_ice as _bpt
        _chr_pt = bytearray(chr_data)
        _bpt.patch_chr_bytes(_chr_pt)
        chr_data = bytes(_chr_pt)
    except Exception as _pte:
        print(f"Warning: could not patch ice prism tutorial tiles: {_pte}")

    # Patch Bank 58 Drill-Switch & Wall-Jump Background Tutorial Signs
    try:
        import build_drill_tutorial_tiles as _bdt
        _chr_t = bytearray(chr_data)
        _bdt.patch_chr_bytes(_chr_t)
        chr_data = bytes(_chr_t)
    except Exception as _te:
        print(f"Warning: could not patch drill tutorial tiles: {_te}")
    try:
        import build_walljump_tutorial_tiles as _bwt
        _chr_w = bytearray(chr_data)
        _bwt.patch_chr_bytes(_chr_w)
        chr_data = bytes(_chr_w)
    except Exception as _we:
        print(f"Warning: could not patch wall-jump tutorial tiles: {_we}")

    # Patch 32x32 Blue Ice Oni Miniboss (R3=247, R5=250) after R3_ADV_ICE & springs are finalized
    try:
        import build_blue_oni_sprites as _boni
        _chr_o = bytearray(chr_data)
        _boni.patch_chr_bytes(_chr_o)
        chr_data = bytes(_chr_o)
    except Exception as _oe:
        print(f"Warning: could not patch Blue Ice Oni sprites: {_oe}")

    # Patch 16x16 Wall-Crawling Spider enemy (R5=217)
    try:
        import build_spider_sprites as _bspi
        _chr_sp = bytearray(chr_data)
        _bspi.patch_chr_bytes(_chr_sp)
        chr_data = bytes(_chr_sp)
    except Exception as _se:
        print(f"Warning: could not patch Wall Spider sprites: {_se}")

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

    # --- Export crisp 3x-scaled NES-palette sprite preview PNGs into assets/ ---
    def decode_chr_tile(tile_bytes):
        out_t = [[0] * 8 for _ in range(8)]
        for y in range(8):
            b0 = tile_bytes[y]
            b1 = tile_bytes[y + 8]
            for x in range(8):
                bit = 7 - x
                out_t[y][x] = ((b0 >> bit) & 1) | (((b1 >> bit) & 1) << 1)
        return out_t

    def blit_tile(img_px, bank, idx, dx, dy, pal):
        t = decode_chr_tile(bank[idx])
        for y in range(8):
            for x in range(8):
                c = t[y][x]
                if c != 0:
                    img_px[dx + x, dy + y] = pal[c]

    def blit_grid(img_px, bank, base, tw, th, dx, dy, pal):
        for r in range(th):
            for col in range(tw):
                blit_tile(img_px, bank, base + r * tw + col, dx + col * 8, dy + r * 8, pal)

    BG_COL = (18, 18, 28)
    PAL_CRIMSON = [BG_COL, (0, 0, 0), (200, 48, 36), (248, 224, 168)]
    PAL_BLUE    = [BG_COL, (0, 0, 0), (36, 80, 216), (248, 248, 248)]
    PAL_GOLD    = [BG_COL, (0, 0, 0), (224, 176, 88), (248, 248, 248)]
    PAL_BONE    = [BG_COL, (90, 50, 15), (224, 176, 88), (248, 248, 248)]

    def save_preview(filename, w, h, draw_fn):
        p_im = Image.new("RGB", (w, h), BG_COL)
        draw_fn(p_im.load())
        p_im.resize((w * 3, h * 3), Image.NEAREST).save(os.path.join(REPO_ROOT, "assets", filename))

    # 1. Hero Archer (10 poses 16x16 at 0x00..0x27)
    def _draw_hero(p):
        for i in range(10):
            blit_grid(p, pt1, i * 4, 2, 2, 6 + i * 20, 6, PAL_CRIMSON)
    save_preview("preview_hero.png", 6 + 10 * 20 + 2, 28, _draw_hero)

    # 2. Yuki-Onna (2 poses 32x32 + 3 ice shards)
    def _draw_yuki(p):
        blit_grid(p, pt1_yuki, 0x60, 4, 4, 6, 6, PAL_BLUE)
        blit_grid(p, pt1_yuki, 0x70, 4, 4, 44, 6, PAL_BLUE)
        for i in range(3):
            blit_tile(p, pt1_yuki, 0xEB + i, 84 + i * 12, 18, PAL_BLUE)
    save_preview("preview_yuki_onna.png", 124, 44, _draw_yuki)

    # 3. Tsuchigumo (3 walk poses + attack pose + web + silk string)
    def _draw_tsuchi(p):
        for i in range(4):
            blit_grid(p, pt1_tsuchi, 0x60 + i * 0x10, 4, 4, 6 + i * 38, 6, PAL_GOLD)
        blit_tile(p, pt1_tsuchi, 0xA0, 160, 18, PAL_BLUE)
        blit_tile(p, pt1_tsuchi, 0xA1, 176, 14, PAL_BLUE)
        blit_tile(p, pt1_tsuchi, 0xA2, 176, 22, PAL_BLUE)
    save_preview("preview_tsuchigumo.png", 192, 44, _draw_tsuchi)

    # 4. Oni (8 poses 32x32 + 3x 16x16 ground waves + rock)
    def _draw_oni(p):
        for i in range(8):
            blit_grid(p, pt1_oni, 0x60 + i * 0x10, 4, 4, 6 + i * 36, 6, PAL_CRIMSON)
        for i in range(3):
            blit_grid(p, pt1_oni, 0xEE + i * 4, 2, 2, 6 + i * 22, 44, PAL_GOLD)
        blit_tile(p, pt1_oni, 0xFA, 76, 48, PAL_GOLD)
    save_preview("preview_oni.png", 6 + 8 * 36 + 2, 66, _draw_oni)

    # 5. Gashadokuro (Idle + Roar full-height 13x21 BG + 48x16 spiky femur)
    def _draw_gasha(p):
        for ty in range(GASHA_TH):
            for tx in range(GASHA_TW):
                tidx = gasha_map[ty][tx]
                if tidx:
                    blit_tile(p, pt0_gasha_idle, tidx, 6 + tx * 8, 6 + ty * 8, PAL_BONE)
                    blit_tile(p, pt0_gasha_roar, tidx, 120 + tx * 8, 6 + ty * 8, PAL_BONE)
        blit_grid(p, pt1_gasha, 0xE0, 6, 2, 6, 180, PAL_GOLD)
    save_preview("preview_gashadokuro.png", 232, 202, _draw_gasha)

    # 6. 9-Tailed Fox (Run 1/2, Jump Up/Fall, Ground/Air Kitsunebi, Whip 1/2/3+tip, Blue Fireball)
    def _draw_fox(p):
        for i in range(8):
            blit_grid(p, pt1_fox, 0x60 + i * 0x10, 4, 4, 6 + i * 36, 6, PAL_BLUE)
        # Full 56x32 Whip 3 strike (32x32 body + 24x16 extended tip)
        blit_grid(p, pt1_fox, 0xE0, 4, 4, 6, 44, PAL_BLUE)
        blit_grid(p, pt1_fox, 0xF0, 3, 2, 6 + 32, 44 + 12, PAL_BLUE)
        # 16x8 Blue Kitsunebi fireball
        blit_grid(p, pt1_fox, 0xF6, 2, 1, 74, 56, PAL_BLUE)
    save_preview("preview_9tail_fox.png", 6 + 8 * 36 + 2, 82, _draw_fox)

    # 7. Yamata-no-Orochi (Full-screen 26x21 BG + aura + 4 elements + descending neck & biting heads)
    PAL_OROCHI = [BG_COL, (0, 148, 0), (196, 40, 28), (248, 228, 168)]
    PAL_JADE   = [BG_COL, (0, 0, 0), (0, 168, 68), (248, 224, 168)]
    def _draw_orochi(p):
        for ty in range(OROCHI_TH):
            for tx in range(OROCHI_TW):
                tidx = orochi_map[ty][tx]
                if tidx:
                    blit_tile(p, pt0_orochi0, tidx, 6 + tx * 8, 6 + ty * 8, PAL_OROCHI)
        blit_grid(p, pt1_orochi, 0x60, 2, 2, 6, 180, PAL_GOLD)
        blit_grid(p, pt1_orochi, 0x64, 2, 2, 26, 180, PAL_CRIMSON)
        blit_grid(p, pt1_orochi, 0x68, 2, 2, 46, 180, PAL_BLUE)
        blit_grid(p, pt1_orochi, 0x6C, 2, 2, 66, 180, PAL_JADE)
        blit_grid(p, pt1_orochi, 0x70, 2, 2, 86, 180, PAL_GOLD)
        # Neck segment (green scales + crimson ribbed throat)
        blit_grid(p, pt1_orochi, 0x74, 1, 2, 110, 180, PAL_JADE)
        blit_grid(p, pt1_orochi, 0x76, 1, 2, 118, 180, PAL_CRIMSON)
        # Open-jaw lunging head + crimson gullet
        blit_tile(p, pt1_orochi, 0x89, 134 + 10, 178 + 11, PAL_CRIMSON)
        blit_grid(p, pt1_orochi, 0x80, 3, 3, 134, 178, PAL_JADE)
        # Clamped-jaw biting head
        blit_grid(p, pt1_orochi, 0x90, 3, 3, 166, 178, PAL_JADE)
    save_preview("preview_orochi.png", 6 + OROCHI_TW * 8 + 6, 208, _draw_orochi)

    # 8. Nure-onna (7 poses 32x32 + hole portal + fireball)
    def _draw_nure(p):
        for i in range(7):
            blit_grid(p, pt1_nure, 0x60 + i * 0x10, 4, 4, 6 + i * 36, 6, PAL_BLUE)
        blit_grid(p, pt1_nure, 0xD0, 2, 2, 6, 44, PAL_BLUE)
        blit_grid(p, pt1_nure, 0xD4, 2, 2, 30, 44, PAL_CRIMSON)
    save_preview("preview_nure_onna.png", 6 + 7 * 36 + 2, 66, _draw_nure)

    # 9. Wanyudo (4x 16x16 rolling flaming wheel frames in Bank 13 at 0x60..0x6F)
    def _draw_wanyudo(p):
        for i in range(4):
            blit_grid(p, pt1_adv_enemies, 0x60 + i * 4, 2, 2, 6 + i * 20, 6, PAL_CRIMSON)
    save_preview("preview_wanyudo.png", 6 + 4 * 20 + 2, 28, _draw_wanyudo)

    # 10. Flying Tengu Enemy (first 4x 16x16 flapping frames in Bank 13 at 0x70..0x7F)
    def _draw_tengu_en(p):
        for i in range(4):
            blit_grid(p, pt1_adv_enemies, 0x70 + i * 4, 2, 2, 6 + i * 20, 6, PAL_CRIMSON)
    save_preview("preview_tengu_enemy.png", 6 + 4 * 20 + 2, 28, _draw_tengu_en)

    # 10b. Ko-Raijin Enemy (4x 16x16 poses in 1KB Bank 183 at 0x70..0x7F, Pal 2 Jade/Cream)
    def _draw_ko_raijin(p):
        for i in range(4):
            blit_grid(p, r3_raijin_1k, 0x30 + i * 4, 2, 2, 6 + i * 20, 6, PAL_JADE)
    save_preview("preview_ko_raijin.png", 6 + 4 * 20 + 2, 28, _draw_ko_raijin)

    # 10c. Shield Skeleton Enemy (4x 16x16 poses in 1KB Bank 216 at 0x60..0x6F, Pal 3 Gold/White)
    def _draw_shield_skel(p):
        for i in range(4):
            blit_grid(p, r3_skel_1k, 0x20 + i * 4, 2, 2, 6 + i * 20, 6, PAL_GOLD)
    save_preview("preview_shield_skel.png", 6 + 4 * 20 + 2, 28, _draw_shield_skel)

    # 10b. Hooded Shadow Archer Sentry (2x 16x16 idle/draw frames in Bank 13 at 0xC0..0xC7)
    def _draw_sentry_en(p):
        for i in range(2):
            blit_grid(p, pt1_adv_enemies, 0xC0 + i * 4, 2, 2, 6 + i * 20, 6, PAL_BLUE)
    save_preview("preview_sentry_enemy.png", 6 + 2 * 20 + 2, 28, _draw_sentry_en)

    # 11. Powerups (all 8 icons + floating pickup text labels + refresh screenshots/pup_*.png 60x60 README icons)
    pup_preview_specs = [
        ("shield",   0x35, PAL_BLUE),
        ("wings",    0x36, PAL_CRIMSON),
        ("bomb",     0x37, PAL_CRIMSON),
        ("bolt",     0x3B, PAL_GOLD),
        ("ricochet", 0x3E, PAL_BLUE),
        ("drill",    0x3F, PAL_GOLD),
        ("bramble",  0x40, PAL_JADE),
        ("cloak",    0x41, PAL_BLUE),
    ]
    def _draw_pups(p):
        all_rows = pup_preview_specs + [("heart", 0x47, PAL_CRIMSON)]
        for i, (_, tidx, pal) in enumerate(all_rows):
            ry = 6 + i * 12
            blit_tile(p, pt1_arcade, tidx, 6, ry, pal)
            blit_grid(p, pt1_arcade, 0x80 + i * 6, 6, 1, 18, ry, pal)
    save_preview("preview_powerups.png", 18 + 48 + 6, 6 + 9 * 12 + 4, _draw_pups)
    for pname, tidx, pal in pup_preview_specs:
        icon = Image.new("RGB", (10, 10), BG_COL)
        blit_tile(icon.load(), pt1, tidx, 1, 1, pal)
        icon.resize((60, 60), Image.NEAREST).save(os.path.join(REPO_ROOT, "screenshots", f"pup_{pname}.png"))

    # 11b. 6-Frame Death Smoke Puff (4-way mirrored CHR tiles from assets/reference/puff-smoke.png)
    def blit_tile_flip(img_px, bank, idx, dx, dy, pal, fh=False, fv=False):
        t = decode_chr_tile(bank[idx])
        for y in range(8):
            sy = (7 - y) if fv else y
            for x in range(8):
                sx = (7 - x) if fh else x
                c = t[sy][sx]
                if c != 0:
                    img_px[dx + x, dy + y] = pal[c]

    def _draw_puff_smoke(p):
        for pf in range(6):
            cx = 22 + pf * 36
            cy = 22
            if pf == 0:
                blit_tile_flip(p, pt1, 0x5D, cx - 4, cy - 4, PAL_GOLD)
            elif pf == 1:
                blit_tile_flip(p, pt1, 0x5E, cx - 8, cy - 8, PAL_BLUE, False, False)
                blit_tile_flip(p, pt1, 0x5E, cx,     cy - 8, PAL_BLUE, True,  False)
                blit_tile_flip(p, pt1, 0x5E, cx - 8, cy,     PAL_BLUE, False, True)
                blit_tile_flip(p, pt1, 0x5E, cx,     cy,     PAL_BLUE, True,  True)
            else:
                base = (0x50, 0x54, 0x48, 0xFD)[pf - 2]
                cnt = 3 if pf == 5 else 4
                for qk in range(cnt):
                    ox = -8 if (qk & 1) else -16
                    oy = -8 if (qk & 2) else -16
                    nx = 0  if (qk & 1) else 8
                    ny = 0  if (qk & 2) else 8
                    blit_tile_flip(p, pt1, base + qk, cx + ox, cy + oy, PAL_BLUE, False, False)
                    blit_tile_flip(p, pt1, base + qk, cx + nx, cy + oy, PAL_BLUE, True,  False)
                    blit_tile_flip(p, pt1, base + qk, cx + ox, cy + ny, PAL_BLUE, False, True)
                    blit_tile_flip(p, pt1, base + qk, cx + nx, cy + ny, PAL_BLUE, True,  True)
    save_preview("preview_puff_smoke.png", 6 + 6 * 36 + 2, 44, _draw_puff_smoke)

    # 11c. 6-Frame Zone Teleportation Beam (CHR1 Bank 20 pt1_tele from teleportation.png)
    def _draw_teleport(p):
        ybot = 94
        # F0
        cx = 22
        blit_tile_flip(p, pt1_tele, 0xC8, cx - 8, ybot - 8, PAL_BLUE, False, False)
        blit_tile_flip(p, pt1_tele, 0xC8, cx,     ybot - 8, PAL_BLUE, True,  False)
        # F1
        cx = 22 + 38
        for tr in range(5):
            ty = ybot - 40 + tr * 8
            blit_tile_flip(p, pt1_tele, 0xC9 + tr, cx - 8, ty, PAL_BLUE, False, False)
            blit_tile_flip(p, pt1_tele, 0xC9 + tr, cx,     ty, PAL_BLUE, True,  False)
        # F2 (base + tiled shaft to top)
        cx = 22 + 2 * 38
        for tr in range(2):
            ty = ybot - 16 + tr * 8
            blit_tile_flip(p, pt1_tele, 0xCE + tr * 2 + 0, cx - 16, ty, PAL_BLUE, False, False)
            blit_tile_flip(p, pt1_tele, 0xCE + tr * 2 + 1, cx - 8,  ty, PAL_BLUE, False, False)
            blit_tile_flip(p, pt1_tele, 0xCE + tr * 2 + 1, cx,      ty, PAL_BLUE, True,  False)
            blit_tile_flip(p, pt1_tele, 0xCE + tr * 2 + 0, cx + 8,  ty, PAL_BLUE, True,  False)
        sy = ybot - 24
        st = 1
        while sy >= 4:
            blit_tile_flip(p, pt1_tele, 0xD2 + st, cx - 8, sy, PAL_BLUE, False, False)
            blit_tile_flip(p, pt1_tele, 0xD2 + st, cx,     sy, PAL_BLUE, True,  False)
            sy -= 8
            st ^= 1
        # F3
        cx = 22 + 3 * 38
        for ti, (tr, tc) in enumerate(tele_f3_rc):
            ty = ybot - 64 + tr * 8
            lx = (cx - 16) if tc == 0 else (cx - 8)
            rx = (cx + 8)  if tc == 0 else cx
            blit_tile_flip(p, pt1_tele, 0xD4 + ti, lx, ty, PAL_BLUE, False, False)
            blit_tile_flip(p, pt1_tele, 0xD4 + ti, rx, ty, PAL_BLUE, True,  False)
        # F4
        cx = 22 + 4 * 38
        for (tr, tc), slot in zip(tele_f4_rc, tele_f4_slots):
            blit_tile_flip(p, pt1_tele, slot, cx - 12 + tc * 8, ybot - 56 + tr * 8, PAL_BLUE, False, False)
        # F5
        cx = 22 + 5 * 38
        for dx, dy, st in ((-8, -38, 0xDE), (-1, -33, 0xDE), (5, -22, 0xDE),
                           (-1, -47, 0xDF), (5, -45, 0xDF), (-10, -12, 0xDF), (3, -10, 0xDF)):
            blit_tile_flip(p, pt1_tele, st, cx + dx, ybot + dy, PAL_BLUE, False, False)
    save_preview("preview_teleportation.png", 6 + 6 * 38 + 4, 100, _draw_teleport)

    # 11d. 5 Special Arrow Power-Up Flight & Impact Animations (Bank 19 pt1_arcade + Bank 13 pt1_adv_enemies)
    def _draw_special_arrows(p):
        def blit_m4_16(idx, cx, cy, pal):
            blit_tile_flip(p, pt1_arcade, idx, cx - 8, cy - 8, pal, False, False)
            blit_tile_flip(p, pt1_arcade, idx, cx,     cy - 8, pal, True,  False)
            blit_tile_flip(p, pt1_arcade, idx, cx - 8, cy,     pal, False, True)
            blit_tile_flip(p, pt1_arcade, idx, cx,     cy,     pal, True,  True)

        def blit_m4_32(base, cx, cy, pal):
            for qk in range(4):
                ox = -8 if (qk & 1) else -16
                oy = -8 if (qk & 2) else -16
                nx = 0  if (qk & 1) else 8
                ny = 0  if (qk & 2) else 8
                blit_tile_flip(p, pt1_arcade, base + qk, cx + ox, cy + oy, pal, False, False)
                blit_tile_flip(p, pt1_arcade, base + qk, cx + nx, cy + oy, pal, True,  False)
                blit_tile_flip(p, pt1_arcade, base + qk, cx + ox, cy + ny, pal, False, True)
                blit_tile_flip(p, pt1_arcade, base + qk, cx + nx, cy + ny, pal, True,  True)

        # Row 0: Bomb
        y = 22
        blit_tile_flip(p, pt1_arcade, 0xC8, 8,  y - 4, PAL_CRIMSON)
        blit_tile_flip(p, pt1_arcade, 0xCA, 16, y - 4, PAL_CRIMSON)
        blit_tile_flip(p, pt1_arcade, 0xC8, 34, y - 4, PAL_CRIMSON)
        blit_tile_flip(p, pt1_arcade, 0xCB, 42, y - 4, PAL_CRIMSON)
        blit_tile_flip(p, pt1_arcade, 0xCE, 60, y - 4, PAL_CRIMSON)
        blit_m4_16(0xEB, 86,  y, PAL_GOLD)
        blit_m4_32(0xEC, 122, y, PAL_CRIMSON)
        blit_m4_32(0xEC, 160, y, PAL_GOLD)
        blit_m4_32(0xF0, 198, y, PAL_BLUE)
        # Row 1: Bolt
        y = 60
        blit_tile_flip(p, pt1_arcade, 0xCF, 8,  y - 4, PAL_GOLD)
        blit_tile_flip(p, pt1_arcade, 0xD0, 16, y - 4, PAL_GOLD)
        blit_tile_flip(p, pt1_arcade, 0xD1, 34, y - 4, PAL_GOLD)
        blit_tile_flip(p, pt1_arcade, 0xD2, 42, y - 4, PAL_GOLD)
        blit_tile_flip(p, pt1_arcade, 0xD4, 60, y - 4, PAL_GOLD)
        blit_m4_16(0xF4, 86,  y, PAL_GOLD)
        blit_m4_32(0xF5, 122, y, PAL_GOLD)
        blit_m4_16(0xF9, 158, y, PAL_GOLD)
        # Row 2: Ricochet Prism
        y = 94
        blit_tile_flip(p, pt1_arcade, 0xC8, 8,  y - 4, PAL_BLUE)
        blit_tile_flip(p, pt1_arcade, 0xD5, 16, y - 4, PAL_BLUE)
        blit_tile_flip(p, pt1_arcade, 0xC8, 34, y - 4, PAL_BLUE)
        blit_tile_flip(p, pt1_arcade, 0xD6, 42, y - 4, PAL_BLUE)
        blit_tile_flip(p, pt1_arcade, 0xD8, 60, y - 4, PAL_BLUE)
        blit_m4_16(0xFA, 86,  y, PAL_BLUE)
        blit_m4_16(0xFB, 114, y, PAL_BLUE)
        # Row 3: Drill
        y = 122
        blit_tile_flip(p, pt1_arcade, 0xC8, 8,  y - 4, PAL_GOLD)
        blit_tile_flip(p, pt1_arcade, 0xD9, 16, y - 4, PAL_GOLD)
        blit_tile_flip(p, pt1_arcade, 0xC8, 34, y - 4, PAL_GOLD)
        blit_tile_flip(p, pt1_arcade, 0xDA, 42, y - 4, PAL_GOLD)
        blit_tile_flip(p, pt1_arcade, 0xDC, 60, y - 4, PAL_GOLD)
        blit_m4_16(0xFC, 86,  y, PAL_GOLD)
        blit_m4_16(0xB6, 114, y, PAL_BLUE)
        # Row 4: Bramble
        y = 152
        blit_tile_flip(p, pt1_arcade, 0xDD, 8,  y - 4, PAL_JADE)
        blit_tile_flip(p, pt1_arcade, 0xDE, 16, y - 4, PAL_JADE)
        blit_tile_flip(p, pt1_arcade, 0xDF, 36, y - 4, PAL_JADE)
        blit_tile_flip(p, pt1_arcade, 0xB7, 56, y - 8, PAL_JADE, False, False)
        blit_tile_flip(p, pt1_arcade, 0xB7, 64, y - 8, PAL_JADE, True,  False)
        blit_tile_flip(p, pt1_arcade, 0xB8, 56, y,     PAL_JADE, False, False)
        blit_tile_flip(p, pt1_arcade, 0xB8, 64, y,     PAL_JADE, True,  False)
        blit_grid(p, pt1_arcade, 0xB9, 2, 2, 80, y - 8, PAL_JADE)
        blit_tile_flip(p, pt1_arcade, 0xBD, 106, y - 8, PAL_JADE, False, False)
        blit_tile_flip(p, pt1_arcade, 0xBD, 114, y - 8, PAL_JADE, True,  False)
        blit_tile_flip(p, pt1_arcade, 0xBE, 106, y,     PAL_JADE, False, False)
        blit_tile_flip(p, pt1_arcade, 0xBE, 114, y,     PAL_JADE, True,  False)
    save_preview("preview_special_arrows.png", 224, 174, _draw_special_arrows)

    # 12. Japanese Generic Tileset (Bank 14 pt0_japan: 20 tiles rendered with exact NES Stage 1/2 palettes)
    PAL_JP_WARM   = [BG_COL, (124, 52, 20), (200, 48, 36), (248, 224, 168)]   # 0F, 07, 16, 37
    PAL_JP_FOREST = [BG_COL, (124, 52, 20), (0, 168, 68), (88, 216, 84)]      # 0F, 07, 1A, 2A
    PAL_JP_STONE  = [BG_COL, (100, 100, 100), (168, 168, 168), (248, 248, 248)]  # 0F, 00, 10, 30
    PAL_JP_STEEL  = [BG_COL, (32, 56, 136), (80, 128, 216), (248, 248, 248)]  # 0F, 01, 11, 30
    jp_preview_tiles = [
        (0x10, PAL_JP_FOREST), (0x11, PAL_JP_FOREST), (0x19, PAL_JP_STONE), (0x1A, PAL_JP_STONE), (0x18, PAL_JP_FOREST),
        (0x12, PAL_JP_WARM),   (0x13, PAL_JP_WARM),   (0x16, PAL_JP_WARM),  (0x14, PAL_JP_STEEL), (0x15, PAL_JP_STEEL),
        (0x80, PAL_JP_WARM),   (0x81, PAL_JP_WARM),   (0x82, PAL_JP_WARM),  (0x83, PAL_JP_WARM),  (0x84, PAL_JP_WARM),
        (0x85, PAL_JP_FOREST), (0x86, PAL_JP_FOREST), (0x87, PAL_JP_WARM),  (0x88, PAL_JP_WARM),  (0x89, PAL_JP_WARM),
    ]
    def _draw_jp_tiles(p):
        for i, (tidx, pal) in enumerate(jp_preview_tiles):
            blit_tile(p, pt0_japan, tidx, 6 + (i % 5) * 14, 6 + (i // 5) * 14, pal)
    save_preview("preview_japan_tileset.png", 6 + 5 * 14 + 2, 6 + 4 * 14 + 2, _draw_jp_tiles)

    # 13. Icy Japanese Tileset (Bank 15 pt0_ice: 19 tiles rendered with exact NES Frost Temple palettes)
    PAL_ICE_WARM  = [BG_COL, (124, 52, 20), (200, 48, 36), (248, 248, 248)]    # 0F, 07, 16, 30
    PAL_ICE_SNOW  = [BG_COL, (36, 80, 216), (104, 168, 248), (248, 248, 248)]  # 0F, 11, 21, 30
    PAL_ICE_SPIKE = [BG_COL, (24, 40, 148), (116, 216, 248), (248, 248, 248)]  # 0F, 02, 2C, 30
    ice_preview_tiles = [
        (0x1B, PAL_ICE_SNOW),  (0x1C, PAL_ICE_SNOW),  (0x18, PAL_ICE_SNOW),  (0x1F, PAL_ICE_SPIKE), (0x16, PAL_ICE_SPIKE),
        (0x12, PAL_ICE_WARM),  (0x13, PAL_ICE_WARM),  (0x14, PAL_ICE_SPIKE), (0x15, PAL_ICE_SPIKE), (0x84, PAL_ICE_WARM),
        (0x80, PAL_ICE_WARM),  (0x81, PAL_ICE_WARM),  (0x82, PAL_ICE_WARM),  (0x83, PAL_ICE_WARM),  (0x87, PAL_ICE_WARM),
        (0x85, PAL_ICE_SNOW),  (0x86, PAL_ICE_SNOW),  (0x88, PAL_ICE_WARM),  (0x89, PAL_ICE_WARM),
    ]
    def _draw_ice_tiles(p):
        for i, (tidx, pal) in enumerate(ice_preview_tiles):
            blit_tile(p, pt0_ice, tidx, 6 + (i % 5) * 14, 6 + (i // 5) * 14, pal)
    save_preview("preview_ice_tileset.png", 6 + 5 * 14 + 2, 6 + 4 * 14 + 2, _draw_ice_tiles)

    # 14. Hellish Volcanic Jigoku Tileset (Bank 16 pt0_hell: 19 tiles rendered with exact NES Demon Spire palettes)
    PAL_HELL_WARM  = [BG_COL, (104, 24, 16), (200, 48, 36), (248, 184, 56)]    # 0F, 06, 16, 27
    PAL_HELL_LAVA  = [BG_COL, (92, 92, 92),  (200, 48, 36), (248, 184, 56)]    # 0F, 00, 16, 27
    PAL_HELL_SPIKE = [BG_COL, (104, 24, 16), (200, 48, 36), (248, 224, 168)]   # 0F, 06, 16, 37
    hell_preview_tiles = [
        (0x1D, PAL_HELL_LAVA),  (0x1E, PAL_HELL_LAVA),  (0x18, PAL_HELL_LAVA),  (0x8B, PAL_HELL_LAVA),  (0x16, PAL_HELL_SPIKE),
        (0x12, PAL_HELL_WARM),  (0x13, PAL_HELL_WARM),  (0x14, PAL_HELL_SPIKE), (0x15, PAL_HELL_SPIKE), (0x84, PAL_HELL_WARM),
        (0x80, PAL_HELL_WARM),  (0x81, PAL_HELL_WARM),  (0x82, PAL_HELL_WARM),  (0x83, PAL_HELL_WARM),  (0x87, PAL_HELL_WARM),
        (0x85, PAL_HELL_LAVA),  (0x86, PAL_HELL_LAVA),  (0x88, PAL_HELL_WARM),  (0x89, PAL_HELL_WARM),
    ]
    def _draw_hell_tiles(p):
        for i, (tidx, pal) in enumerate(hell_preview_tiles):
            blit_tile(p, pt0_hell, tidx, 6 + (i % 5) * 14, 6 + (i // 5) * 14, pal)
    save_preview("preview_hell_tileset.png", 6 + 5 * 14 + 2, 6 + 4 * 14 + 2, _draw_hell_tiles)

    # 15. War-Torn Sengoku Battlefield Tileset (Bank 17 pt0_wartorn: 20 tiles with Stage 6/7/9 palettes)
    PAL_WT_WARM  = [BG_COL, (124, 52, 20),  (200, 48, 36),  (248, 224, 168)]  # 0F, 07, 16, 37
    PAL_WT_GRASS = [BG_COL, (124, 52, 20),  (88, 168, 32),  (248, 224, 168)]  # 0F, 07, 19, 37
    PAL_WT_STONE = [BG_COL, (92, 92, 92),   (168, 168, 168),(248, 224, 168)]  # 0F, 00, 10, 37
    PAL_WT_IRON  = [BG_COL, (92, 92, 92),   (168, 168, 168),(248, 248, 248)]  # 0F, 00, 10, 30
    wt_preview_tiles = [
        (0x10, PAL_WT_GRASS), (0x11, PAL_WT_GRASS), (0x19, PAL_WT_STONE), (0x1A, PAL_WT_STONE), (0x18, PAL_WT_STONE),
        (0x12, PAL_WT_WARM),  (0x13, PAL_WT_WARM),  (0x16, PAL_WT_IRON),  (0x14, PAL_WT_IRON),  (0x15, PAL_WT_IRON),
        (0x80, PAL_WT_WARM),  (0x81, PAL_WT_WARM),  (0x82, PAL_WT_WARM),  (0x83, PAL_WT_WARM),  (0x84, PAL_WT_WARM),
        (0x85, PAL_WT_STONE), (0x86, PAL_WT_GRASS), (0x87, PAL_WT_WARM),  (0x88, PAL_WT_WARM),  (0x89, PAL_WT_WARM),
    ]
    def _draw_wt_tiles(p):
        for i, (tidx, pal) in enumerate(wt_preview_tiles):
            blit_tile(p, pt0_wartorn, tidx, 6 + (i % 5) * 14, 6 + (i // 5) * 14, pal)
    save_preview("preview_wartorn_tileset.png", 6 + 5 * 14 + 2, 6 + 4 * 14 + 2, _draw_wt_tiles)

    # 16. Celestial Sky Palace Tileset (Bank 18 pt0_sky: 18 tiles with Sky Shrine / Sky Ascent palettes)
    PAL_SKY_GOLD   = [BG_COL, (124, 80, 20),  (248, 184, 56), (248, 248, 248)]  # 0F, 08, 27, 30
    PAL_SKY_CLOUD  = [BG_COL, (36, 80, 216),  (116, 216, 248),(248, 248, 248)]  # 0F, 11, 2C, 30
    PAL_SKY_PILLAR = [BG_COL, (0, 128, 136),  (248, 184, 56), (248, 248, 248)]  # 0F, 1C, 27, 30
    sky_preview_tiles = [
        (0x10, PAL_SKY_CLOUD), (0x11, PAL_SKY_CLOUD), (0x18, PAL_SKY_CLOUD), (0x12, PAL_SKY_GOLD),   (0x13, PAL_SKY_GOLD),
        (0x16, PAL_SKY_PILLAR),(0x14, PAL_SKY_PILLAR),(0x15, PAL_SKY_PILLAR),(0x84, PAL_SKY_GOLD),   (0x87, PAL_SKY_GOLD),
        (0x80, PAL_SKY_GOLD),  (0x81, PAL_SKY_GOLD),  (0x82, PAL_SKY_GOLD),  (0x83, PAL_SKY_GOLD),   (0x85, PAL_SKY_CLOUD),
        (0x86, PAL_SKY_CLOUD), (0x88, PAL_SKY_GOLD),  (0x89, PAL_SKY_GOLD),
    ]
    def _draw_sky_tiles(p):
        for i, (tidx, pal) in enumerate(sky_preview_tiles):
            blit_tile(p, pt0_sky, tidx, 6 + (i % 5) * 14, 6 + (i // 5) * 14, pal)
    save_preview("preview_sky_tileset.png", 6 + 5 * 14 + 2, 6 + 4 * 14 + 2, _draw_sky_tiles)

    # 17. All 4 Playable Adventure Heroes (Bowkai, Samurai, Ninja, Ashigaru) x 10 poses
    def _draw_all_heroes(p):
        hero_rows = [
            (pt1_adv_enemies,  PAL_CRIMSON),
            (pt1_adv_samurai,  PAL_CRIMSON),
            (pt1_adv_ninja,    PAL_BLUE),
            (pt1_adv_ashigaru, PAL_GOLD),
        ]
        pose_order = [0x00, 0x04, 0x08, 0x0C, 0x10, 0x24, 0x1C, 0x14, 0x18, 0x2C]
        for r, (bank, pal) in enumerate(hero_rows):
            for c, tidx in enumerate(pose_order):
                blit_grid(p, bank, tidx, 2, 2, 6 + c * 20, 6 + r * 22, pal)
    save_preview("preview_heroes.png", 6 + 10 * 20 + 2, 6 + 4 * 22 + 2, _draw_all_heroes)

    # 18. Daitengu Boss (Bank 1 pt1: 8x 32x32 poses Crimson Daitengu + Cobalt Kenshin + Wind/Tornado VFX)
    def _draw_daitengu(p):
        for i in range(8):
            blit_grid(p, pt1, 0x60 + i * 16, 4, 4, 6 + i * 36, 6, PAL_CRIMSON)
            blit_grid(p, pt1, 0x60 + i * 16, 4, 4, 6 + i * 36, 42, PAL_BLUE)
        blit_grid(p, pt1, 0xEE, 2, 2, 6, 80, PAL_BLUE)
        blit_grid(p, pt1, 0xF2, 2, 2, 28, 80, PAL_BLUE)
        blit_tile(p, pt1, 0xF6, 50, 84, PAL_BLUE)
    save_preview("preview_daitengu.png", 6 + 8 * 36 + 2, 102, _draw_daitengu)

    print(f"Generated {OUT_CHR} ({len(chr_data)} bytes), {OUT_PREVIEW}, and 18 sprite/tile previews in assets/")


if __name__ == "__main__":
    build_chr()
