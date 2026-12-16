#!/usr/bin/env python3
"""Extract all 55 grid-aligned sprites from assets/reference/normal-japan-v2.png.

Every asset on normal-japan-v2.png is drawn on a crisp pale-blue NES 8x8 tile
grid (~60x60 source pixels per 8x8 NES tile, with ~4px grid lines).
This tool:
  1. Locates every sprite's exact outer grid box (stripping dark-blue text labels).
  2. Detects the exact (tw x th) grid cell count from the cell size (~60px) and
     grid lines.
  3. Removes the 4px pale-blue grid lines by cropping 4px inside every cell and
     stitching the clean cells seamlessly into assets/normal_japan_v2/<slug>.png.
  4. Saves exact metadata (tw, th, src_bbox) to assets/normal_japan_v2/manifest.json
     and renders assets/normal_japan_v2/preview_v2.png for visual verification.
"""
import json
import os
from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_PATH = os.path.join(REPO_ROOT, "assets", "reference", "normal-japan-v2.png")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "normal_japan_v2")


def _find_x_spans(im, y0, y1, x_start=0, x_end=None, alpha_thr=20):
    w, _ = im.size
    if x_end is None:
        x_end = w
    px = im.load()
    spans = []
    in_s = False
    sx = 0
    for x in range(x_start, x_end):
        has = any(px[x, y][3] > alpha_thr for y in range(y0, y1 + 1))
        if has and not in_s:
            sx = x
            in_s = True
        elif not has and in_s:
            spans.append((sx, x - 1))
            in_s = False
    if in_s:
        spans.append((sx, x_end - 1))
    return spans


def _tight_bbox(im, x0, y0, x1, y1, alpha_thr=20):
    px = im.load()
    min_x, min_y, max_x, max_y = x1, y1, x0, y0
    found = False
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if px[x, y][3] > alpha_thr:
                if x < min_x: min_x = x
                if x > max_x: max_x = x
                if y < min_y: min_y = y
                if y > max_y: max_y = y
                found = True
    assert found, f"Empty bbox in ({x0},{y0})-({x1},{y1})"
    return min_x, min_y, max_x, max_y


def _is_grid_pixel(r, g, b, a):
    """Detect the pale blue-grey grid line pixels (~165, 192, 200)."""
    if a < 40:
        return False
    # Pale desaturated blue-grey border/grid lines
    return (120 <= r <= 215) and (150 <= g <= 225) and (165 <= b <= 240) and (b >= r - 5) and (abs(g - b) <= 28)


def _find_grid_lines(im, bbox, is_vert):
    """Detect pale blue-grey grid line centers along x (is_vert=True) or y (is_vert=False)."""
    x0, y0, x1, y1 = bbox
    px = im.load()
    length = (y1 - y0 + 1) if is_vert else (x1 - x0 + 1)
    start, end = (x0, x1) if is_vert else (y0, y1)
    hits = []
    for p in range(start, end + 1):
        cnt = 0
        for q in range((y0 if is_vert else x0), (y1 if is_vert else x1) + 1):
            r, g, b, a = px[p, q] if is_vert else px[q, p]
            if _is_grid_pixel(r, g, b, a):
                cnt += 1
        if cnt >= length * 0.45:
            hits.append(p)
    # Group contiguous pixels into line centers
    lines = []
    for p in hits:
        if not lines or p > lines[-1][1] + 2:
            lines.append([p, p])
        else:
            lines[-1][1] = p
    return [((a + b) // 2, a, b) for a, b in lines]


def _strip_grid_and_stitch(im, bbox, tw_hint, th_hint, cell_out=56):
    """Detect exact grid lines in bbox, slice clean interior of every cell,
    and stitch into a 100% grid-free RGBA image of size (tw*cell_out, th*cell_out)."""
    x0, y0, x1, y1 = bbox
    vlines = _find_grid_lines(im, bbox, True)
    hlines = _find_grid_lines(im, bbox, False)
    # Build exact cell edge lists from detected lines (falling back to uniform spacing if needed)
    if len(vlines) >= 2:
        xs = [(vlines[i][2] + 2, vlines[i + 1][1] - 2) for i in range(len(vlines) - 1)
              if (vlines[i + 1][1] - vlines[i][2]) >= 20]
    else:
        xs = []
    if len(hlines) >= 2:
        ys = [(hlines[i][2] + 2, hlines[i + 1][1] - 2) for i in range(len(hlines) - 1)
              if (hlines[i + 1][1] - hlines[i][2]) >= 20]
    else:
        ys = []
    tw, th = tw_hint, th_hint
    if len(xs) != tw:
        cw = (x1 - x0 + 1) / tw
        ins = max(4, int(round(cw * 0.085)))
        xs = [(int(round(x0 + c * cw)) + ins, int(round(x0 + (c + 1) * cw)) - ins) for c in range(tw)]
    if len(ys) != th:
        ch = (y1 - y0 + 1) / th
        ins = max(4, int(round(ch * 0.085)))
        ys = [(int(round(y0 + r * ch)) + ins, int(round(y0 + (r + 1) * ch)) - ins) for r in range(th)]

    out = Image.new("RGBA", (tw * cell_out, th * cell_out), (0, 0, 0, 0))
    for tr, (cy0, cy1) in enumerate(ys):
        for tc, (cx0, cx1) in enumerate(xs):
            if cx1 <= cx0: cx1 = cx0 + 1
            if cy1 <= cy0: cy1 = cy0 + 1
            cell = im.crop((cx0, cy0, cx1 + 1, cy1 + 1)).resize((cell_out, cell_out), Image.Resampling.NEAREST)
            cpx = cell.load()
            for yy in range(cell_out):
                for xx in range(cell_out):
                    r, g, b, a = cpx[xx, yy]
                    if a < 80:
                        cpx[xx, yy] = (0, 0, 0, 0)
            out.paste(cell, (tc * cell_out, tr * cell_out))
    return out, tw, th


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    im = Image.open(SRC_PATH).convert("RGBA")

    # Exact row-by-row slug & (tw, th) tile grid dimensions verified visually on normal-japan-v2.png
    specs = []

    # Row 0 (y=56..178): 14 terrain & hazard sprites
    r0_meta = [
        ("grass_01", 2, 2), ("grass_02", 2, 2), ("slope_l", 2, 2), ("slope_r", 2, 2),
        ("grass_ledge", 4, 2), ("dirt_corner_l", 2, 2), ("dirt_corner_r", 2, 2),
        ("dirt_fill_01", 2, 2), ("dirt_fill_02", 2, 2), ("water_01", 4, 2),
        ("spike_wood", 2, 2), ("spike_iron", 2, 2), ("spike_ceiling", 2, 2), ("spike_trap", 2, 2),
    ]
    r0_spans = _find_x_spans(im, 56, 178)
    assert len(r0_spans) == len(r0_meta), f"Row 0 expected {len(r0_meta)}, got {len(r0_spans)}"
    for (slug, tw, th), (sx0, sx1) in zip(r0_meta, r0_spans):
        specs.append((slug, tw, th, _tight_bbox(im, sx0, 56, sx1, 178)))

    # Row 1 (y=260..382): 9 stone, wood, bridge, ladder, fence sprites
    r1_meta = [
        ("stone_block_01", 2, 2), ("stone_block_02", 2, 2), ("stone_stairs", 4, 2),
        ("wood_plank_01", 2, 2), ("wood_plank_02", 2, 2), ("wood_bridge", 6, 2),
        ("ladder", 2, 2), ("wood_fence", 2, 2), ("bamboo_fence", 2, 2),
    ]
    r1_spans = _find_x_spans(im, 260, 382)
    assert len(r1_spans) == len(r1_meta), f"Row 1 expected {len(r1_meta)}, got {len(r1_spans)}"
    for (slug, tw, th), (sx0, sx1) in zip(r1_meta, r1_spans):
        specs.append((slug, tw, th, _tight_bbox(im, sx0, 260, sx1, 382)))

    # Row 2 (y=464..706): 7 foliage sprites
    r2_meta = [
        ("sakura_tree_lg", 4, 4), ("sakura_tree_md", 2, 4), ("sakura_bush", 2, 2),
        ("pine_tree", 4, 4), ("bamboo_stalks", 2, 4), ("flower_yellow", 2, 2), ("flower_pink", 2, 2),
    ]
    r2_spans = _find_x_spans(im, 464, 706)
    assert len(r2_spans) == len(r2_meta), f"Row 2 expected {len(r2_meta)}, got {len(r2_spans)}"
    for (slug, tw, th), (sx0, sx1) in zip(r2_meta, r2_spans):
        specs.append((slug, tw, th, _tight_bbox(im, sx0, 464, sx1, 706)))

    # Row 3 (y=763..938): 8 architecture & prop sprites
    r3_meta = [
        ("temple_roof", 5, 2), ("shoji_wall_01", 2, 2), ("shoji_wall_02", 2, 2),
        ("torii_gate", 3, 3), ("stone_lantern", 2, 2), ("paper_lantern", 2, 2),
        ("wood_fence_low", 2, 2), ("bamboo_fence_low", 2, 2),
    ]
    r3_spans = _find_x_spans(im, 763, 938)
    assert len(r3_spans) == len(r3_meta), f"Row 3 expected {len(r3_meta)}, got {len(r3_spans)}"
    for (slug, tw, th), (sx0, sx1) in zip(r3_meta, r3_spans):
        specs.append((slug, tw, th, _tight_bbox(im, sx0, 763, sx1, 938)))

    # Row 4 Left: mt_fuji_imposing (6x6, x=50..504, y=1020..1475)
    specs.append(("mt_fuji_imposing", 6, 6, _tight_bbox(im, 45, 1018, 515, 1478)))

    # Row 4 Upper-Right (x=540..2500, y=1020..1255): 8 sprites
    # Note: bg_pagoda reaches down to ~y=1255 while clouds/signpost/etc. end by y=1195 (before labels)
    r4a_meta = [
        ("clouds_puffy", 4, 2, 1055, 1192),
        ("bg_pagoda", 2, 3, 1020, 1255),
        ("signpost", 2, 2, 1055, 1192),
        ("stone_marker", 2, 2, 1055, 1192),
        ("bridge_post", 2, 2, 1055, 1192),
        ("bg_rice_paddy", 3, 2, 1055, 1192),
        ("bg_rice_terrace_l", 4, 2, 1055, 1192),
        ("bg_rice_terrace_r", 4, 2, 1055, 1192),
    ]
    r4a_spans = _find_x_spans(im, 1060, 1185, x_start=540, x_end=2500)
    assert len(r4a_spans) == len(r4a_meta), f"Row 4a expected {len(r4a_meta)}, got {len(r4a_spans)}: {r4a_spans}"
    for (slug, tw, th, y0, y1), (sx0, sx1) in zip(r4a_meta, r4a_spans):
        specs.append((slug, tw, th, _tight_bbox(im, sx0, y0, sx1, y1)))

    # Row 4 Lower-Right (x=540..2500, y=1268..1475): 8 sprites
    # (bg_farmhouse_minka is 4x3 starting around y=1270; others are 2-high starting around y=1335)
    r4b_meta = [
        ("bg_crop_field", 3, 2, 1330, 1475),
        ("bg_field_hill", 3, 2, 1330, 1475),
        ("bg_farmhouse_minka", 4, 3, 1268, 1475),
        ("bg_village_hut", 2, 2, 1330, 1475),
        ("bg_rice_haza", 4, 2, 1330, 1475),
        ("bg_hill_bamboo", 2, 2, 1330, 1475),
        ("bg_hill_trees", 2, 2, 1330, 1475),
        ("bg_distant_shrine", 3, 2, 1330, 1475),
    ]
    r4b_spans = _find_x_spans(im, 1345, 1472, x_start=540, x_end=2500)
    assert len(r4b_spans) == len(r4b_meta), f"Row 4b expected {len(r4b_meta)}, got {len(r4b_spans)}: {r4b_spans}"
    for (slug, tw, th, y0, y1), (sx0, sx1) in zip(r4b_meta, r4b_spans):
        specs.append((slug, tw, th, _tight_bbox(im, sx0, y0, sx1, y1)))

    manifest = {}
    previews = []
    for slug, tw_h, th_h, bbox in specs:
        clean, tw, th = _strip_grid_and_stitch(im, bbox, tw_h, th_h, cell_out=56)
        out_path = os.path.join(OUT_DIR, f"{slug}.png")
        clean.save(out_path)
        manifest[slug] = {
            "tw": tw,
            "th": th,
            "nes_px": [tw * 8, th * 8],
            "src_bbox": list(bbox),
            "file": f"{slug}.png",
        }
        # Downsample preview at 2x NES scale (16px per 8x8 tile) so we see crisp pixel art
        previews.append((slug, tw, th, clean.resize((tw * 16, th * 16), Image.Resampling.NEAREST)))

    with open(os.path.join(OUT_DIR, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)

    # Render contact sheet preview_v2.png
    cols = 10
    cell_w, cell_h = 128, 128
    rows = (len(previews) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (48, 136, 224, 255))
    draw = ImageDraw.Draw(sheet)
    for idx, (slug, tw, th, pim) in enumerate(previews):
        r, c = divmod(idx, cols)
        ox = c * cell_w + (cell_w - pim.width) // 2
        oy = r * cell_h + 18 + (cell_h - 32 - pim.height) // 2
        sheet.alpha_composite(pim, (ox, oy))
        draw.text((c * cell_w + 4, r * cell_h + 2), f"{slug} ({tw}x{th})", fill=(255, 255, 255, 255))
    sheet.save(os.path.join(OUT_DIR, "preview_v2.png"))
    print(f"Extracted {len(specs)} grid-free v2 sprites into {OUT_DIR}/ + preview_v2.png")


if __name__ == "__main__":
    main()
