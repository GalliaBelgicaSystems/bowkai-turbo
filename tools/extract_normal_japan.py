#!/usr/bin/env python3
"""Extract all 56 Normal Japan World sprites from assets/reference/normal-japan.png.

Strips all dark-blue text labels cleanly, enforces crisp nearest-neighbor pixel
crops (no smoothing/anti-aliasing), registers each asset by its exact sluggified
name with layering & collision metadata in assets/normal_japan/manifest.json,
and writes a verification contact sheet preview_extracted.png.
"""
import json
import os
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_PATH = os.path.join(REPO_ROOT, "assets", "reference", "normal-japan.png")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "normal_japan")

# Exact bounding regions (x0, y0, x1, y1) inclusive-exclusive for every asset on the sheet,
# with optional mask rectangles (mx0, my0, mx1, my1) in sheet coords to exclude neighboring overlap.
# Layer categories:
#   solid, slope, oneway, climbable, hazard_spike, hazard_water, decor_foliage,
#   decor_arch, parallax_mid, parallax_far
ASSETS = [
    # --- Row 1: Terrain, Water & Hazards (y=80..226; labels at y=235..265) ---
    ("grass_01",          (84,   80,  212, 226), "solid",        "full",   []),
    ("grass_02",          (229,  80,  357, 226), "solid",        "full",   []),
    ("slope_l",           (411,  80,  544, 226), "slope",        "slope_l",[]),
    ("slope_r",           (567,  80,  701, 226), "slope",        "slope_r",[]),
    ("grass_ledge",       (754,  80, 1028, 226), "solid",        "full",   []),
    ("dirt_corner_l",     (1082, 80, 1210, 226), "solid",        "full",   []),
    ("dirt_corner_r",     (1227, 80, 1355, 226), "solid",        "full",   []),
    ("dirt_fill_01",      (1382, 80, 1510, 226), "solid",        "full",   []),
    ("dirt_fill_02",      (1527, 80, 1655, 226), "solid",        "full",   []),
    ("water_01",          (1709, 80, 1837, 226), "hazard_water", "hazard", []),
    ("water_02",          (1854, 80, 1982, 226), "hazard_water", "hazard", []),
    ("spike_wood",        (2036, 80, 2166, 226), "hazard_spike", "hazard", []),
    ("spike_iron",        (2191, 80, 2320, 226), "hazard_spike", "hazard", []),
    ("spike_ceiling",     (2348, 80, 2477, 226), "hazard_spike", "hazard", []),
    ("spike_trap",        (2503, 80, 2637, 226), "hazard_spike", "hazard", []),

    # --- Row 2: Stone, Wood Platforms, Bridge, Ladder & Fences (y=315..462; labels at y=471..501) ---
    ("stone_block_01",    (84,  315,  212, 462), "solid",        "full",   []),
    ("stone_block_02",    (229, 315,  357, 462), "solid",        "full",   []),
    ("stone_stairs",      (411, 315,  687, 462), "solid",        "full",   []),
    ("wood_plank_01",     (740, 315, 1018, 462), "oneway",       "oneway", []),
    ("wood_plank_02",     (1070,315, 1344, 462), "oneway",       "oneway", []),
    ("wood_bridge",       (1397,315, 1819, 462), "oneway",       "oneway", []),
    ("ladder",            (1888,315, 1984, 462), "climbable",    "ladder", []),
    ("wood_fence",        (2045,315, 2315, 462), "decor_arch",   "none",   []),
    ("bamboo_fence",      (2366,315, 2638, 462), "decor_arch",   "none",   []),

    # --- Row 3: Foliage & Flowers (y=515..776; labels at y=784..814) ---
    ("sakura_tree_lg",    (83,  515,  557, 776), "decor_foliage","none",   []),
    ("sakura_tree_md",    (626, 515,  892, 776), "decor_foliage","none",   []),
    ("sakura_bush",       (948, 515, 1132, 776), "decor_foliage","none",   []),
    ("pine_tree",         (1188,515, 1501, 776), "decor_foliage","none",   []),
    ("bamboo_stalks",     (1558,515, 1989, 776), "decor_foliage","none",   []),
    ("flower_yellow",     (2045,515, 2311, 776), "decor_foliage","none",   []),
    ("flower_pink",       (2371,515, 2635, 776), "decor_foliage","none",   []),

    # --- Row 4: Temple Architecture & Lanterns (y=815..1020; labels at y=1029..1059) ---
    ("temple_roof",       (84,  815,  556,1020), "decor_arch",   "none",   []),
    ("shoji_wall_01",     (626, 815,  952,1020), "decor_arch",   "none",   []),
    ("shoji_wall_02",     (1022,815, 1325,1020), "decor_arch",   "none",   []),
    ("torii_gate",        (1387,815, 1684,1020), "decor_arch",   "none",   []),
    ("stone_lantern",     (1744,815, 1841,1020), "decor_arch",   "none",   []),
    ("paper_lantern",     (1903,815, 1971,1020), "decor_arch",   "none",   []),
    ("wood_fence_low",    (2058,815, 2299,1020), "decor_arch",   "none",   []),
    ("bamboo_fence_low",  (2372,815, 2633,1020), "decor_arch",   "none",   []),

    # --- Row 5: Far Background & Props (y=1064..1255; labels at y=1262..1292) ---
    ("mt_fuji_imposing",  (85, 1064,  969,1255), "parallax_far", "none",   [(918, 1064, 969, 1185)]),
    ("clouds_puffy",      (920,1064, 1681,1255), "parallax_far", "none",   [(920, 1205, 972, 1255)]),
    ("bg_pagoda",         (1725,1064,1858,1255), "parallax_far", "none",   []),
    ("signpost",          (1893,1064,1995,1255), "decor_arch",   "none",   []),
    ("stone_marker",      (2051,1064,2138,1255), "decor_arch",   "none",   []),
    ("bridge_post",       (2192,1064,2316,1255), "decor_arch",   "none",   []),

    # --- Row 6: Midground & Distant Parallax (y=1320..1452; labels at y=1459..1489) ---
    ("bg_rice_paddy",     (85, 1320,  269,1452), "parallax_mid", "none",   []),
    ("bg_rice_terrace_l", (321,1320,  506,1452), "parallax_mid", "none",   []),
    ("bg_rice_terrace_r", (558,1320,  742,1452), "parallax_mid", "none",   []),
    ("bg_crop_field",     (794,1320,  979,1452), "parallax_mid", "none",   []),
    ("bg_field_hill",     (1031,1320,1215,1452), "parallax_mid", "none",   []),
    ("bg_farmhouse_minka",(1279,1320,1441,1452), "parallax_mid", "none",   []),
    ("bg_village_hut",    (1528,1320,1664,1452), "parallax_mid", "none",   []),
    ("bg_rice_haza",      (1748,1320,1916,1452), "parallax_mid", "none",   []),
    ("bg_hill_bamboo",    (1977,1320,2162,1452), "parallax_mid", "none",   []),
    ("bg_hill_trees",     (2214,1320,2398,1452), "parallax_mid", "none",   []),
    ("bg_distant_shrine", (2451,1320,2635,1452), "parallax_far", "none",   []),
]


def trim_alpha(im: Image.Image, thresh: int = 32) -> Image.Image:
    px = im.load()
    w, h = im.size
    x0, y0, x1, y1 = w, h, 0, 0
    for y in range(h):
        for x in range(w):
            if px[x, y][3] >= thresh:
                if x < x0: x0 = x
                if y < y0: y0 = y
                if x + 1 > x1: x1 = x + 1
                if y + 1 > y1: y1 = y + 1
    assert x1 > x0 and y1 > y0, "Empty sprite crop!"
    return im.crop((x0, y0, x1, y1))


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    sheet = Image.open(SRC_PATH).convert("RGBA")
    manifest = {"source": "assets/reference/normal-japan.png", "filter": "nearest", "assets": {}}
    thumbs = []

    for slug, (x0, y0, x1, y1), layer, collision, masks in ASSETS:
        crop = sheet.crop((x0, y0, x1, y1)).copy()
        if masks:
            cpx = crop.load()
            cw, ch = crop.size
            for mx0, my0, mx1, my1 in masks:
                for yy in range(max(0, my0 - y0), min(ch, my1 - y0)):
                    for xx in range(max(0, mx0 - x0), min(cw, mx1 - x0)):
                        cpx[xx, yy] = (0, 0, 0, 0)
        trimmed = trim_alpha(crop)
        out_path = os.path.join(OUT_DIR, f"{slug}.png")
        trimmed.save(out_path)
        manifest["assets"][slug] = {
            "file": f"assets/normal_japan/{slug}.png",
            "width": trimmed.width,
            "height": trimmed.height,
            "layer": layer,
            "collision": collision,
        }
        thumbs.append((slug, trimmed))

    with open(os.path.join(OUT_DIR, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)

    # Render clean nearest-neighbor contact sheet for visual verification
    cols = 8
    cell_w, cell_h = 150, 120
    rows = (len(thumbs) + cols - 1) // cols
    prev = Image.new("RGBA", (cols * cell_w, rows * cell_h), (235, 244, 255, 255))
    dr = ImageDraw.Draw(prev)
    for i, (slug, im) in enumerate(thumbs):
        r, c = divmod(i, cols)
        ox, oy = c * cell_w, r * cell_h
        dr.rectangle((ox + 2, oy + 2, ox + cell_w - 3, oy + cell_h - 3), outline=(180, 195, 215, 255))
        scale = min((cell_w - 16) / im.width, (cell_h - 28) / im.height, 1.0)
        nw = max(1, int(round(im.width * scale)))
        nh = max(1, int(round(im.height * scale)))
        small = im.resize((nw, nh), Image.Resampling.NEAREST)
        prev.alpha_composite(small, (ox + (cell_w - nw) // 2, oy + 6 + (cell_h - 28 - nh) // 2))
        dr.text((ox + 6, oy + cell_h - 16), slug[:21], fill=(20, 35, 65, 255))
    prev.save(os.path.join(OUT_DIR, "preview_extracted.png"))
    print(f"Extracted {len(thumbs)} sprites -> {OUT_DIR}/ + manifest.json")


if __name__ == "__main__":
    main()
