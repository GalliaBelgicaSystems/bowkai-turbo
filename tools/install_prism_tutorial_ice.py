#!/usr/bin/env python3
"""Install the 27-tile Prism -> Switch tutorial sign (assets/tutorial_tiles/prism_switch/)
into Bank 51 (japan_ice_biome) and stamp it next to the locked gate in adventure/stage_4_z1.json.

Reclaims 27 completely unused decor slots in Bank 51 (japan_ice_biome):
  0..25 -> 0xC9..0xE2 (unused huge_fuji slots; never rendered on Ice stages)
  26    -> 0xAE       (unused all-zero slot; never rendered on Ice stages)

Palettes mapped cleanly to Bank 51 Ice palettes:
  - tut_prism_walls  -> Pal 1 (ice-blue / glacial teal / snow white)
  - tut_prism_ray    -> Pal 0 (indigo / cyan / snow white)
  - tut_prism_head   -> Pal 0 (indigo / cyan / snow white)
  - tut_prism_tail   -> Pal 2 (black / vivid crimson / white)
  - tut_prism_switch -> Pal 2 (black / vivid crimson / white, matching real 'G' switch!)
"""

import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TUT_DIR = os.path.join(REPO_ROOT, "assets", "tutorial_tiles", "prism_switch")
TUT_CHR = os.path.join(TUT_DIR, "prism_switch_tiles.chr")
TUT_LAYOUT = os.path.join(TUT_DIR, "prism_switch_layout.json")
ICE_CHR = os.path.join(REPO_ROOT, "assets", "custom_tilesets", "japan_ice_biome.chr")
TILES_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
CT_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")

BANK_ICE = 51
# 27 unused decor tile slots in Bank 51 (all >= roleBounds[5]=0x93 -> COL_EMPTY)
SLOT_MAP = list(range(0xC9, 0xE3)) + [0xAE]  # 26 + 1 = 27 slots

ICE_PAL_MAP = {
    "tut_prism_walls":  1,
    "tut_prism_ray":    0,
    "tut_prism_tail":   2,
    "tut_prism_head":   0,
    "tut_prism_switch": 2,
}

# Placement origin in adventure/stage_4_z1.json:
# cols 98..107, rows 7..12 (sr=10..15 even-aligned, 100% open sky right next to gate/switch,
# zero overlap with mod-30 boss arena platforms at rows 37..42!)
SIGN_X0 = 98
SIGN_Y0 = 7


# Wall tiles (Pal 1 on Bank 58 had 3=mint fill, 2=speckle, 1=border;
# on Bank 51 Ice Pal 1, 2=glacial teal fill, 3=snow sparkle, 1=ice-blue rim -> swap 2 <-> 3!)
WALL_TILE_INDICES = {0, 1, 2, 3, 4, 5, 14, 15, 16, 22, 23, 24}


def remap_tile_colors(raw: bytes, table: tuple[int, int, int, int]) -> bytes:
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y in range(8):
        b0 = b1 = 0
        for x in range(8):
            bit = 7 - x
            v = ((raw[y] >> bit) & 1) | (((raw[y + 8] >> bit) & 1) << 1)
            nv = table[v]
            if nv & 1:
                b0 |= 1 << bit
            if nv & 2:
                b1 |= 1 << bit
        p0[y] = b0
        p1[y] = b1
    return bytes(p0) + bytes(p1)


def load_tut_tiles() -> list[bytes]:
    raw = open(TUT_CHR, "rb").read()
    assert len(raw) == len(SLOT_MAP) * 16, f"Expected {len(SLOT_MAP)*16}B, got {len(raw)}B"
    out = []
    for i in range(len(SLOT_MAP)):
        t = raw[i * 16 : (i + 1) * 16]
        if i in WALL_TILE_INDICES:
            t = remap_tile_colors(t, (0, 1, 3, 2))
        out.append(t)
    return out


def patch_chr_bytes(chr_mut: bytearray) -> None:
    tiles = load_tut_tiles()
    base = BANK_ICE * 4096
    for raw, dst_tid in zip(tiles, SLOT_MAP):
        chr_mut[base + dst_tid * 16 : base + (dst_tid + 1) * 16] = raw


def update_custom_tilesets_json() -> list[dict]:
    layout = json.load(open(TUT_LAYOUT, "r", encoding="utf-8"))
    ct = json.load(open(CT_JSON, "r", encoding="utf-8"))
    ice = next(t for t in ct["tilesets"] if t["id"] == "japan_ice_biome")

    tut_ids = set(ICE_PAL_MAP.keys())
    elems = [e for e in ice["elements"] if e["id"] not in tut_ids]
    added = []
    for src_el in layout["elements"]:
        eid = src_el["id"]
        pal = ICE_PAL_MAP[eid]
        mapped_cells = [[int(dx), int(dy), SLOT_MAP[int(ti)]] for dx, dy, ti in src_el["cells"]]
        el = {
            "id": eid,
            "name": src_el["name"],
            "w": int(src_el["w"]),
            "h": int(src_el["h"]),
            "defaultPal": pal,
            "role": "decor",
            "parallax": False,
            "coreTarget": None,
            "cells": mapped_cells,
        }
        elems.append(el)
        added.append((eid, src_el["originInSign"], pal))
    ice["elements"] = elems
    with open(CT_JSON, "w", encoding="utf-8") as f:
        json.dump(ct, f, indent=2)
        f.write("\n")
    return added


def place_in_stage_4_z1(added: list) -> None:
    sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "arena_compiler"))
    import adventure_io
    import rom_render

    d = adventure_io.get_level("stage_4_z1")
    tut_stamps = {f"el:{eid}" for eid in ICE_PAL_MAP}
    stamps = [s for s in d.get("bg_stamps", []) if s.get("stamp") not in tut_stamps]
    for eid, (ox, oy), pal in added:
        stamps.append({
            "stamp": f"el:{eid}",
            "x": SIGN_X0 + int(ox),
            "y": SIGN_Y0 + int(oy),
            "pal": pal,
        })
    d["bg_stamps"] = stamps
    adventure_io.save_level("stage_4_z1", d)

    d2 = adventure_io.get_level("stage_4_z1")
    img = rom_render.render_adventure_stage(d2, open(TILES_CHR, "rb").read())
    img.save(os.path.join(REPO_ROOT, "tools", "level_editor", "public", "rom_previews", "adv_stage_4_z1.png"))


def main() -> None:
    tiles = load_tut_tiles()

    # 1. Patch assets/custom_tilesets/japan_ice_biome.chr
    ice_bytes = bytearray(open(ICE_CHR, "rb").read())
    for raw, dst_tid in zip(tiles, SLOT_MAP):
        ice_bytes[dst_tid * 16 : (dst_tid + 1) * 16] = raw
    with open(ICE_CHR, "wb") as f:
        f.write(ice_bytes)

    # 2. Patch Bank 51 of assets/tiles.chr
    full_chr = bytearray(open(TILES_CHR, "rb").read())
    patch_chr_bytes(full_chr)
    with open(TILES_CHR, "wb") as f:
        f.write(full_chr)

    # 3. Register 5 elements in japan_ice_biome (custom_tilesets.json)
    added = update_custom_tilesets_json()

    # 4. Stamp next to locked gate in adventure/stage_4_z1.json & regenerate preview
    place_in_stage_4_z1(added)
    print(f"Installed 27 Prism tutorial tiles into Bank 51 & stamped at ({SIGN_X0}, {SIGN_Y0}) in stage_4_z1.json")


if __name__ == "__main__":
    main()
