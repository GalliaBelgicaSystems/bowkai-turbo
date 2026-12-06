"""Canonical tile, collision, palette, and mirror definitions for BOWKAI TURBO."""

ARENA_COLS = 32
ARENA_ROWS = 26
ARENA_ROW_OFF = 3
MAX_PLAYERS = 4
MAX_PUPS = 2
MAX_HAZARDS = 2

# NES 2C02 PPU RGB entries used by BOWKAI TURBO palettes
NES_RGB = {
    0x01: (20, 36, 132),
    0x07: (116, 36, 8),
    0x08: (76, 56, 0),
    0x0A: (8, 84, 24),
    0x0F: (10, 10, 14),
    0x11: (32, 92, 212),
    0x12: (56, 68, 228),
    0x16: (204, 48, 36),
    0x19: (68, 152, 28),
    0x1A: (28, 168, 68),
    0x20: (236, 238, 236),
    0x27: (224, 156, 24),
    0x30: (252, 252, 252),
    0x37: (248, 224, 176),
}

BG_PALETTES = [
    [0x0F, 0x07, 0x16, 0x37],  # Pal 0: Cedar / Vermilion / Cream (Wood, Torii, UI)
    [0x0F, 0x0A, 0x19, 0x20],  # Pal 1: Forest / Bamboo / Moss / White Stone
    [0x0F, 0x01, 0x11, 0x30],  # Pal 2: Indigo / Steel / Silver (Spikes, Pillar)
    [0x0F, 0x08, 0x27, 0x30],  # Pal 3: Umber / Gold / White (HUD Stars/Score)
]

SPR_PALETTES = [
    [0x0F, 0x0F, 0x16, 0x37],  # P1: Crimson
    [0x0F, 0x0F, 0x12, 0x30],  # P2: Cobalt Blue
    [0x0F, 0x0F, 0x1A, 0x37],  # P3: Jade Green
    [0x0F, 0x0F, 0x27, 0x30],  # P4: Imperial Gold
]

# Collision enum values (matching src/game.h)
COL_EMPTY = 0
COL_SOLID = 1
COL_ONEWAY = 2
COL_SPIKE = 3
COL_PORTAL = 4
COL_CRACKED = 5

# Ordered tile definitions matching src/arenas.c & src/game.h
TILES = [
    {"char": ".",  "id": "empty",      "name": "Empty",         "pt0": 0x00, "col": "COL_EMPTY",   "pal": 0, "group": "empty",  "mirror": "."},
    {"char": "#",  "id": "stone_top",  "name": "Mossy Turf",    "pt0": 0x10, "col": "COL_SOLID",   "pal": 1, "group": "solid",  "mirror": "#"},
    {"char": "%",  "id": "stone",      "name": "Stone Brick",   "pt0": 0x11, "col": "COL_SOLID",   "pal": 1, "group": "solid",  "mirror": "%"},
    {"char": "=",  "id": "wood",       "name": "Timber Beam",   "pt0": 0x12, "col": "COL_SOLID",   "pal": 0, "group": "solid",  "mirror": "="},
    {"char": "|",  "id": "pillar",     "name": "Steel Panel",   "pt0": 0x16, "col": "COL_SOLID",   "pal": 2, "group": "solid",  "mirror": "|"},
    {"char": "*",  "id": "cracked",    "name": "Cracked Block", "pt0": 0x18, "col": "COL_CRACKED", "pal": 1, "group": "solid",  "mirror": "*"},
    {"char": "-",  "id": "bridge",     "name": "1-Way Bridge",  "pt0": 0x13, "col": "COL_ONEWAY",  "pal": 0, "group": "oneway", "mirror": "-"},
    {"char": "^",  "id": "spike_up",   "name": "Floor Spike",   "pt0": 0x14, "col": "COL_SPIKE",   "pal": 2, "group": "hazard", "mirror": "^"},
    {"char": "v",  "id": "spike_dn",   "name": "Ceil Spike",    "pt0": 0x15, "col": "COL_SPIKE",   "pal": 2, "group": "hazard", "mirror": "v"},
    {"char": "O",  "id": "portal",     "name": "Warp Portal",   "pt0": 0x17, "col": "COL_PORTAL",  "pal": 2, "group": "deco",   "mirror": "O"},
    {"char": "L",  "id": "lantern",    "name": "Lantern",      "pt0": 0x84, "col": "COL_EMPTY",  "pal": 0, "group": "deco",   "mirror": "L"},
    {"char": "B",  "id": "bamboo",     "name": "Bamboo Stalk", "pt0": 0x85, "col": "COL_EMPTY",  "pal": 1, "group": "deco",   "mirror": "B"},
    {"char": "F",  "id": "bamboo_lf",  "name": "Grass Bush",   "pt0": 0x86, "col": "COL_EMPTY",  "pal": 1, "group": "deco",   "mirror": "F"},
    {"char": "W",  "id": "shoji",      "name": "Arched Window","pt0": 0x87, "col": "COL_EMPTY",  "pal": 0, "group": "deco",   "mirror": "W"},
    {"char": "T",  "id": "torii_l",    "name": "Torii Left",   "pt0": 0x80, "col": "COL_EMPTY",  "pal": 0, "group": "torii",  "mirror": "R"},
    {"char": "M",  "id": "torii_m",    "name": "Torii Beam",   "pt0": 0x81, "col": "COL_EMPTY",  "pal": 0, "group": "torii",  "mirror": "M"},
    {"char": "R",  "id": "torii_r",    "name": "Torii Right",  "pt0": 0x82, "col": "COL_EMPTY",  "pal": 0, "group": "torii",  "mirror": "T"},
    {"char": "P",  "id": "torii_p",    "name": "Torii Pillar", "pt0": 0x83, "col": "COL_EMPTY",  "pal": 0, "group": "torii",  "mirror": "P"},
    {"char": "/",  "id": "roof_l",     "name": "Pagoda Left",  "pt0": 0x88, "col": "COL_EMPTY",  "pal": 0, "group": "torii",  "mirror": "\\"},
    {"char": "\\", "id": "roof_r",     "name": "Pagoda Right", "pt0": 0x89, "col": "COL_EMPTY",  "pal": 0, "group": "torii",  "mirror": "/"},
    {"char": "A",  "id": "mount",      "name": "Mountain Peak","pt0": 0x8A, "col": "COL_EMPTY",  "pal": 1, "group": "deco",   "mirror": "A"},
]

TILE_BY_CHAR = {t["char"]: t for t in TILES}
TILE_BY_ID = {t["id"]: t for t in TILES}
