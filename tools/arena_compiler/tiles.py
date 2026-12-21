"""Canonical tile, collision, palette, biome theme, scenic stamp, and mirror definitions for BOWKAI TURBO."""

import json as _json
import os as _os

ARENA_COLS = 32
ARENA_ROWS = 26
ARENA_ROW_OFF = 3
MAX_PLAYERS = 4
MAX_PUPS = 2
MAX_HAZARDS = 2
MAX_BG_STAMPS = 64

# Complete 54-color NES 2C02 PPU master palette (preserving BOWKAI TURBO tuned entries verbatim)
NES_RGB = {
    0x00: (102, 102, 102),
    0x01: (20, 36, 132),
    0x02: (36, 24, 148),
    0x03: (68, 0, 156),
    0x04: (112, 0, 120),
    0x05: (140, 0, 56),
    0x06: (128, 16, 8),
    0x07: (116, 36, 8),
    0x08: (76, 56, 0),
    0x09: (28, 84, 28),
    0x0A: (8, 84, 24),
    0x0B: (0, 80, 48),
    0x0C: (0, 64, 88),
    0x0F: (10, 10, 14),
    0x10: (173, 173, 173),
    0x11: (32, 92, 212),
    0x12: (56, 68, 228),
    0x13: (116, 40, 224),
    0x14: (168, 24, 180),
    0x15: (200, 24, 96),
    0x16: (204, 48, 36),
    0x17: (152, 76, 8),
    0x18: (136, 112, 0),
    0x19: (68, 152, 28),
    0x1A: (28, 168, 68),
    0x1B: (0, 156, 88),
    0x1C: (0, 128, 136),
    0x20: (236, 238, 236),
    0x21: (64, 176, 248),
    0x22: (92, 150, 252),
    0x23: (164, 116, 252),
    0x24: (232, 100, 244),
    0x25: (248, 96, 168),
    0x26: (248, 116, 96),
    0x27: (224, 156, 24),
    0x28: (204, 184, 24),
    0x29: (136, 212, 48),
    0x2A: (80, 216, 104),
    0x2B: (64, 216, 160),
    0x2C: (72, 208, 216),
    0x2D: (76, 76, 76),
    0x30: (252, 252, 252),
    0x31: (168, 220, 252),
    0x32: (188, 204, 252),
    0x33: (216, 188, 252),
    0x34: (248, 180, 252),
    0x35: (252, 168, 212),
    0x36: (252, 188, 176),
    0x37: (248, 224, 176),
    0x38: (244, 236, 160),
    0x39: (208, 244, 168),
    0x3A: (176, 244, 196),
    0x3B: (172, 244, 224),
    0x3C: (168, 236, 248),
    0x3D: (188, 188, 188),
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

# Selectable sky color presets (universal PPU color index 0)
SKY_PRESETS = [
    {"id": "0x0F", "hex": 0x0F, "name": "Night Black",     "rgb": "#0a0a0e"},
    {"id": "0x01", "hex": 0x01, "name": "Dusk Indigo",     "rgb": "#142484"},
    {"id": "0x02", "hex": 0x02, "name": "Storm Twilight",  "rgb": "#241894"},
    {"id": "0x06", "hex": 0x06, "name": "Volcanic Red",    "rgb": "#801008"},
    {"id": "0x11", "hex": 0x11, "name": "Winter / Mist",   "rgb": "#205cd4"},
    {"id": "0x12", "hex": 0x12, "name": "Royal Twilight",  "rgb": "#3844e4"},
    {"id": "0x22", "hex": 0x22, "name": "Highland Sky",    "rgb": "#5c96fc"},
    {"id": "0x21", "hex": 0x21, "name": "Spring / Sky",    "rgb": "#40b0f8"},
]
SKY_BY_ID = {s["id"]: s for s in SKY_PRESETS}
SKY_BY_HEX = {s["hex"]: s for s in SKY_PRESETS}

# Biome themes matching CHR0 banks (0 = Classic, 14..18 & 46..47 = Stage Scenic Themes)
BG_THEMES = [
    {
        "id": "classic",
        "name": "Classic Dojo (No Scenic Atlas)",
        "chr0": 0,
        "defaultSky": "0x0F",
        "hasScenery": False,
        "palettes": [
            [0x0F, 0x07, 0x16, 0x37],
            [0x0F, 0x0A, 0x19, 0x20],
            [0x0F, 0x01, 0x11, 0x30],
            [0x0F, 0x08, 0x27, 0x30],
        ],
    },
    {
        "id": "japan",
        "name": "Japan Lv1 (Sakura Countryside)",
        "chr0": 14,
        "defaultSky": "0x21",
        "hasScenery": True,
        "palettes": [
            [0x21, 0x07, 0x16, 0x35],
            [0x21, 0x07, 0x17, 0x2A],
            [0x21, 0x01, 0x11, 0x30],
            [0x21, 0x0F, 0x27, 0x30],
        ],
    },
    {
        "id": "lv2_bamboo",
        "name": "Japan Lv2 (Bamboo Hills)",
        "chr0": 46,
        "defaultSky": "0x22",
        "hasScenery": True,
        "palettes": [
            [0x22, 0x07, 0x17, 0x27],
            [0x22, 0x00, 0x10, 0x20],
            [0x22, 0x09, 0x1A, 0x2A],
            [0x22, 0x0F, 0x27, 0x30],
        ],
    },
    {
        "id": "lv3_shrine",
        "name": "Japan Lv3 (Mountain Shrine)",
        "chr0": 47,
        "defaultSky": "0x11",
        "hasScenery": True,
        "palettes": [
            [0x11, 0x07, 0x16, 0x37],
            [0x11, 0x00, 0x10, 0x20],
            [0x11, 0x01, 0x1C, 0x30],
            [0x11, 0x0F, 0x27, 0x30],
        ],
    },
    {
        "id": "ice",
        "name": "Ice (Frost Temple)",
        "chr0": 15,
        "defaultSky": "0x11",
        "hasScenery": True,
        "palettes": [
            [0x11, 0x07, 0x16, 0x30],
            [0x11, 0x01, 0x21, 0x30],
            [0x11, 0x02, 0x2C, 0x30],
            [0x11, 0x0F, 0x27, 0x30],
        ],
    },
    {
        "id": "hell",
        "name": "Hell (Volcanic Jigoku)",
        "chr0": 16,
        "defaultSky": "0x06",
        "hasScenery": True,
        "palettes": [
            [0x06, 0x0F, 0x16, 0x27],
            [0x06, 0x0F, 0x16, 0x27],
            [0x06, 0x0F, 0x16, 0x37],
            [0x06, 0x0F, 0x27, 0x30],
        ],
    },
    {
        "id": "wartorn",
        "name": "War-Torn (Iron Ruins)",
        "chr0": 17,
        "defaultSky": "0x02",
        "hasScenery": True,
        "palettes": [
            [0x02, 0x07, 0x16, 0x37],
            [0x02, 0x00, 0x10, 0x37],
            [0x02, 0x00, 0x10, 0x30],
            [0x02, 0x0F, 0x27, 0x30],
        ],
    },
    {
        "id": "sky",
        "name": "Sky (Celestial Shrine)",
        "chr0": 18,
        "defaultSky": "0x21",
        "hasScenery": True,
        "palettes": [
            [0x21, 0x08, 0x27, 0x30],
            [0x21, 0x11, 0x2C, 0x30],
            [0x21, 0x1C, 0x27, 0x30],
            [0x21, 0x0F, 0x27, 0x30],
        ],
    },
]


def _load_custom_tilesets():
    repo_root = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    ct_path = _os.path.join(repo_root, "assets", "custom_tilesets.json")
    if not _os.path.exists(ct_path):
        return
    try:
        with open(ct_path, "r", encoding="utf-8") as f:
            doc = _json.load(f)
        for t in doc.get("tilesets", []):
            pals = []
            for p in t.get("palettes", []):
                pals.append([int(x, 0) if isinstance(x, str) else int(x) for x in p])
            sky_id = t.get("defaultSky", "0x0F")
            sky_hex = int(sky_id, 0) if isinstance(sky_id, str) else int(sky_id)
            sky_id_norm = f"0x{sky_hex:02X}"
            if sky_id_norm not in SKY_BY_ID:
                r, g, b = NES_RGB.get(sky_hex, (10, 10, 14))
                entry = {"id": sky_id_norm, "hex": sky_hex, "name": f"NES {sky_id_norm}", "rgb": f"#{r:02x}{g:02x}{b:02x}"}
                SKY_PRESETS.append(entry)
                SKY_BY_ID[sky_id_norm] = entry
                SKY_BY_HEX[sky_hex] = entry
            BG_THEMES.append({
                "id": t["id"],
                "name": t["name"],
                "chr0": int(t["chr0"]),
                "defaultSky": sky_id_norm,
                "hasScenery": bool(t.get("hasScenery", True)),
                "palettes": pals,
                "custom": True,
                "roleBounds": t.get("roleBounds"),
                "elements": t.get("elements", []),
            })
    except Exception:
        pass


_load_custom_tilesets()
THEME_BY_ID = {t["id"]: t for t in BG_THEMES}

# Modular multi-tile scenic background stamps matching PT0 Banks 14..18 (and parallax 19..28).
# Order defines the numeric C enum stamp_id (0..12) used in src/arenas.c!
def _fuji_default_cells():
    # 22x10 giant Mt. Fuji silhouette (exact per-theme tile IDs loaded from src/fuji_map.h by exporter)
    spans = [
        (8, 14), (7, 15), (5, 17), (4, 18), (2, 20),
        (0, 22), (0, 22), (0, 22), (0, 22), (0, 22),
    ]
    return [[c, r, 0x91] for r, (c0, c1) in enumerate(spans) for c in range(c0, c1)]

BG_STAMPS = [
    {
        "id": "fuji",
        "c_id": 0,
        "name": "Giant Mt. Fuji / Volcano",
        "w": 22,
        "h": 10,
        "defaultPal": 2,
        "parallax": False,
        "cells": _fuji_default_cells(),
    },
    {
        "id": "pagoda",
        "c_id": 1,
        "name": "5-Story Pagoda",
        "w": 4,
        "h": 5,
        "defaultPal": 0,
        "parallax": False,
        "cells": (
            [[1, 0, 0xAF], [2, 0, 0xB0]]
            + [[c, r, 0xB1 + (r - 1) * 4 + c] for r in range(1, 5) for c in range(4)]
        ),
    },
    {
        "id": "shrine",
        "c_id": 2,
        "name": "Grand Shrine",
        "w": 6,
        "h": 3,
        "defaultPal": 0,
        "parallax": False,
        "cells": [[c, r, 0xC1 + r * 6 + c] for r in range(3) for c in range(6)],
    },
    {
        "id": "tree",
        "c_id": 3,
        "name": "Large Tree",
        "w": 4,
        "h": 4,
        "defaultPal": 0,
        "parallax": False,
        "cells": (
            [[c, r, 0xD3 + r * 4 + c] for r in range(3) for c in range(4)]
            + [[1, 3, 0xDF], [2, 3, 0xE0]]
        ),
    },
    {
        "id": "mountains",
        "c_id": 4,
        "name": "Mountain Range",
        "w": 6,
        "h": 2,
        "defaultPal": 2,
        "parallax": False,
        "cells": [[c, r, 0xE1 + r * 6 + c] for r in range(2) for c in range(6)],
    },
    {
        "id": "cloud_lg",
        "c_id": 5,
        "name": "Large Cloud (Parallax)",
        "w": 4,
        "h": 2,
        "defaultPal": 2,
        "parallax": True,
        "cells": [[c, r, 0xED + r * 4 + c] for r in range(2) for c in range(4)],
    },
    {
        "id": "cloud_sm",
        "c_id": 6,
        "name": "Small Cloud (Parallax)",
        "w": 2,
        "h": 1,
        "defaultPal": 2,
        "parallax": True,
        "cells": [[0, 0, 0x8C], [1, 0, 0x8D]],
    },
    {
        "id": "village",
        "c_id": 7,
        "name": "Distant Village",
        "w": 3,
        "h": 2,
        "defaultPal": 2,
        "parallax": False,
        "cells": [[c, r, 0xF5 + r * 3 + c] for r in range(2) for c in range(3)],
    },
    {
        "id": "bonsai",
        "c_id": 8,
        "name": "Pine Bonsai",
        "w": 2,
        "h": 2,
        "defaultPal": 1,
        "parallax": False,
        "cells": [[c, r, 0xFB + r * 2 + c] for r in range(2) for c in range(2)],
    },
    {
        "id": "lantern_tall",
        "c_id": 9,
        "name": "Stone Lantern",
        "w": 1,
        "h": 2,
        "defaultPal": 3,
        "parallax": False,
        "cells": [[0, 0, 0x7B], [0, 1, 0x7C]],
    },
    {
        "id": "fence",
        "c_id": 10,
        "name": "Lattice Fence",
        "w": 2,
        "h": 1,
        "defaultPal": 3,
        "parallax": False,
        "cells": [[0, 0, 0x7D], [1, 0, 0x7E]],
    },
    {
        "id": "mist",
        "c_id": 11,
        "name": "Horizon Mist (Parallax)",
        "w": 2,
        "h": 1,
        "defaultPal": 2,
        "parallax": True,
        "cells": [[0, 0, 0x90], [1, 0, 0x90]],
    },
    {
        "id": "wisps",
        "c_id": 12,
        "name": "Sky Wisps (Parallax)",
        "w": 2,
        "h": 2,
        "defaultPal": 2,
        "parallax": True,
        "cells": [[0, 0, 0x8E], [1, 1, 0x8F]],
    },
]
STAMP_BY_ID = {s["id"]: s for s in BG_STAMPS}


def get_stamp_def(stamp_id: str, theme_id: str = None):
    """Look up a built-in scenic stamp or a custom tileset grouped element ('el:<id>' or '<id>')."""
    if not stamp_id:
        return None
    if stamp_id in STAMP_BY_ID:
        return STAMP_BY_ID[stamp_id]
    el_key = stamp_id[3:] if stamp_id.startswith("el:") else stamp_id
    if theme_id and theme_id in THEME_BY_ID:
        for el in THEME_BY_ID[theme_id].get("elements") or []:
            if el.get("id") == el_key:
                return el
    # Fallback search across all custom themes
    for t in BG_THEMES:
        for el in t.get("elements") or []:
            if el.get("id") == el_key:
                return el
    return None


DEFAULT_ROLE_BOUNDS = [0x90, 0xA0, 0xB0, 0xB8, 0xC0, 0xC8]


def get_theme_role_bounds(theme_id: str):
    """Return [b_solid_all, b_oneway, b_hazard, b_slopel, b_sloper, b_ladder] for a custom theme."""
    t = THEME_BY_ID.get(theme_id) if theme_id else None
    if t and isinstance(t.get("roleBounds"), list) and len(t["roleBounds"]) >= 6:
        return [int(x) & 0xFF for x in t["roleBounds"][:6]]
    return list(DEFAULT_ROLE_BOUNDS)


def get_theme_breakable_bounds(theme_id: str):
    """Return (brk_lo, brk_hi) custom tile range for breakable tiles, or (0, 0) if none."""
    t = THEME_BY_ID.get(theme_id) if theme_id else None
    rb = t.get("roleBounds") if t else None
    if isinstance(rb, list) and len(rb) >= 7:
        lo = int(rb[6]) & 0xFF
        hi = int(rb[0]) & 0xFF
        if lo < hi:
            return (lo, hi)
    return (0, 0)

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
    {"char": "<",  "id": "spike_l",    "name": "Left Spike",    "pt0": 0x0B, "col": "COL_SPIKE",   "pal": 2, "group": "hazard", "mirror": ">", "advOnly": True},
    {"char": ">",  "id": "spike_r",    "name": "Right Spike",   "pt0": 0x0C, "col": "COL_SPIKE",   "pal": 2, "group": "hazard", "mirror": "<", "advOnly": True},
    {"char": "C",  "id": "crumble",    "name": "Brittle Block",  "pt0": 0x0D, "col": "COL_SOLID",   "pal": 1, "group": "adventure", "mirror": "C", "advOnly": True},
    {"char": "S",  "id": "spring",     "name": "Spring ↑ (16×16)", "pt0": 0x0F, "col": "COL_EMPTY", "pal": 0, "group": "adventure", "mirror": "S", "advOnly": True},
    {"char": "}",  "id": "spring_r",   "name": "Spring → (16×16)", "pt0": 0x05, "col": "COL_EMPTY", "pal": 0, "group": "adventure", "mirror": "{", "advOnly": True},
    {"char": "{",  "id": "spring_l",   "name": "Spring ← (16×16)", "pt0": 0x07, "col": "COL_EMPTY", "pal": 0, "group": "adventure", "mirror": "}", "advOnly": True},
    {"char": "I",  "id": "ice",        "name": "Slippery Ice",  "pt0": 0x0E, "col": "COL_SOLID",   "pal": 2, "group": "adventure", "mirror": "I", "advOnly": True},
    {"char": "G",  "id": "sw_target",  "name": "Arrow Switch",  "pt0": 0x8C, "col": "COL_SOLID",   "pal": 3, "group": "adventure", "mirror": "G", "advOnly": True},
    {"char": "d",  "id": "drill_sw",   "name": "Drill Switch",  "pt0": 0x8E, "col": "COL_SOLID",   "pal": 0, "group": "adventure", "mirror": "d", "advOnly": True},
    {"char": "D",  "id": "locked_door","name": "Locked Door",   "pt0": 0x8D, "col": "COL_SOLID",   "pal": 2, "group": "adventure", "mirror": "D", "advOnly": True},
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
