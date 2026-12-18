#!/usr/bin/env python3
"""Render one map PNG per campaign stage with the validated player trace.

Map tiles + validated hop spine (the physics-sim route the validator proved)
+ entities + spawn/checkpoint/boss markers. Output: screenshots/stage_map_NN.png
"""
import os
import sys
from collections import deque

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PIL import Image, ImageDraw

from tools.adv_gen.challenges import FIREBAR_ARM_PX, HZ_FIREBAR, HZ_PLAT, HZ_VPLAT, HZ_VSAW, PUP_CRYSTAL, PUP_HEART
from tools.adv_gen.physics import ARENA_Y_TOP, TileGrid
from tools.adv_gen.validator import find_jump_path, find_ledges, validate_level
from tools.adv_gen.visualizer import TILE_COLORS
from tools.compile_adventure import HAND_STAGES, PROOF_STAGE, TOTAL_STAGES, all_stages

STAGE_NAMES = [
    "TENGU SAKURA VALE", "ONI BAMBOO HILLS", "TSUCHIGUMO SHRINE", "DEMON SPIRE",
    "FROST TEMPLE", "SKY SHRINE", "TIGER LAIR", "CRIMSON KEEP",
    "IRON PAGODA", "LOTUS GARDENS", "CLOUD PALACE", "SKY ASCENT",
]

TRACE_COLORS = {
    "WALK": (64, 240, 220), "NORMAL": (64, 240, 220),
    "PRECISION": (250, 210, 64), "DASH": (240, 110, 250),
    "WALLJUMP": (240, 110, 250),
}

OUT_DIR = os.path.join(REPO_ROOT, "screenshots")


def proof_path_edges(rows):
    """BFS the summit shaft like validate_proof, but return the winning edge chain."""
    grid = TileGrid(rows)
    ledges = find_ledges(grid, min_col=0, max_col=31)
    spawn_idx = None
    for idx, ld in enumerate(ledges):
        if ld.c_start <= 2 <= ld.c_end and (spawn_idx is None or ld.row > ledges[spawn_idx].row):
            spawn_idx = idx
    assert spawn_idx is not None
    goal_idx = None
    for idx, ld in enumerate(ledges):
        if ld.row <= 13 and ld.c_end >= 8:
            goal_idx = idx
            break
    assert goal_idx is not None
    parent = {spawn_idx: None}
    edge_of = {}
    queue = deque([spawn_idx])
    while queue:
        u = queue.popleft()
        if u == goal_idx:
            break
        lu = ledges[u]
        for v, lv in enumerate(ledges):
            if v in parent:
                continue
            dx = lv.c_start - lu.c_end
            dx2 = lu.c_start - lv.c_end
            dy = lu.row - lv.row
            if max(dx, dx2) > 14 or not -16 <= dy <= 16:
                continue
            traj = find_jump_path(grid, lu, lv, allow_walljump=True, allow_dash=True, direction=1)
            if not traj.reachable:
                traj = find_jump_path(grid, lu, lv, allow_walljump=True, allow_dash=True, direction=-1)
            if traj.reachable:
                parent[v] = u
                edge_of[v] = traj
                queue.append(v)
    assert goal_idx in parent, "proof ascent unreachable"
    edges, cur = [], goal_idx
    while cur != spawn_idx:
        edges.append(edge_of[cur])
        cur = parent[cur]
    edges.reverse()
    return edges


def render_stage(rows, edges, title, subtitle, out_path, enemies=(), hazards=(),
                  pickups=(), spawn=None, checkpoint=None, checkpoint2=None, checkpoint3=None,
                  boss_col=None, scale=3):
    nrows, ncols = len(rows), len(rows[0])
    ppt = 4 * scale
    f = ppt / 8.0
    header_h = 24
    img = Image.new("RGB", (ncols * ppt, header_h + nrows * ppt), (12, 14, 22))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, ncols * ppt, header_h - 1], fill=(18, 22, 32))
    d.text((8, 5), f"{title}   |   {subtitle}", fill=(235, 240, 250))
    for r in range(nrows):
        for c in range(ncols):
            ch = rows[r][c]
            if ch == ".":
                continue
            x0, y0 = c * ppt, header_h + r * ppt
            x1, y1 = x0 + ppt - 1, y0 + ppt - 1
            color = TILE_COLORS.get(ch, (120, 120, 120))
            if ch == "-":
                d.rectangle([x0, y0, x1, y0 + max(2, ppt // 3)], fill=color)
            elif ch == "^":
                d.polygon([(x0, y1), ((x0 + x1) // 2, y0 + 2), (x1, y1)], fill=color)
            elif ch == "v":
                d.polygon([(x0, y0), ((x0 + x1) // 2, y1 - 2), (x1, y0)], fill=color)
            elif ch == "<":
                d.polygon([(x1, y0), (x0 + 2, (y0 + y1) // 2), (x1, y1)], fill=color)
            elif ch == ">":
                d.polygon([(x0, y0), (x1 - 2, (y0 + y1) // 2), (x0, y1)], fill=color)
            elif ch == "d":
                d.rectangle([x0 + 1, y0 + 1, x1 - 1, y1 - 1], outline=(80, 170, 255), width=2)
            elif ch == "D":
                d.rectangle([x0, y0, x1, y1], fill=(220, 60, 70), outline=(255, 190, 190))
            elif ch == "G":
                d.rectangle([x0, y0, x1, y1], fill=(255, 220, 60), outline=(240, 40, 40))
            else:
                d.rectangle([x0, y0, x1, y1], fill=color)
    # Player trace: validated hop spine, colored by move class.
    for traj in edges:
        col = TRACE_COLORS.get(traj.move_class, (240, 110, 250))
        pts = traj.points
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            d.line([x0 * f, header_h + (y0 - ARENA_Y_TOP) * f,
                    x1 * f, header_h + (y1 - ARENA_Y_TOP) * f], fill=col, width=3)
        if pts:
            ex, ey = pts[-1]
            ex, ey = ex * f, header_h + (ey - ARENA_Y_TOP) * f
            d.ellipse([ex - 3, ey - 3, ex + 3, ey + 3], fill=(255, 255, 255))
    # Entities.
    for e in enemies:
        kind, ex, ey = e[0], e[1], e[2]
        X, Y = int(ex * f), header_h + int((ey - ARENA_Y_TOP) * f)
        if kind == 1:
            d.rectangle([X, Y, X + int(12 * f), Y + int(12 * f)], fill=(80, 240, 100), outline=(255, 255, 255))
        elif kind == 2:
            d.ellipse([X, Y, X + int(12 * f), Y + int(10 * f)], fill=(190, 110, 255), outline=(255, 255, 255))
        else:
            d.rectangle([X, Y, X + int(12 * f), Y + int(14 * f)], fill=(255, 140, 40), outline=(255, 255, 255))
    for h in hazards:
        kind, hx, hy = h[0], h[1], h[2]
        hmin = h[3] if len(h) >= 5 else None
        hmax = h[4] if len(h) >= 5 else None
        X, Y = int(hx * f), header_h + int((hy - ARENA_Y_TOP) * f)
        if kind == HZ_FIREBAR:
            rr = int(FIREBAR_ARM_PX * f)
            d.ellipse([X - rr, Y - rr, X + rr, Y + rr], outline=(255, 120, 40))
            d.ellipse([X - 4, Y - 4, X + 4, Y + 4], fill=(255, 120, 40), outline=(255, 255, 255))
        elif kind == HZ_PLAT:
            if hmin is not None and hmax is not None:
                d.line([(int(hmin * f), Y + 3), (int((hmax + 24) * f), Y + 3)], fill=(180, 140, 70), width=2)
            d.rectangle([X, Y, X + int(24 * f), Y + int(7 * f)], fill=(235, 185, 70), outline=(255, 245, 190))
        elif kind == HZ_VPLAT:
            if hmin is not None and hmax is not None:
                y0 = header_h + int((hmin - ARENA_Y_TOP) * f)
                y1 = header_h + int((hmax - ARENA_Y_TOP) * f)
                d.line([(X + int(12 * f), y0), (X + int(12 * f), y1)], fill=(80, 200, 220), width=2)
            d.rectangle([X, Y, X + int(24 * f), Y + int(7 * f)], fill=(90, 230, 245), outline=(240, 255, 255))
        elif kind == HZ_VSAW:
            if hmin is not None and hmax is not None:
                y0 = header_h + int((hmin - ARENA_Y_TOP) * f)
                y1 = header_h + int((hmax - ARENA_Y_TOP) * f)
                d.line([(X, y0), (X, y1)], fill=(255, 180, 60), width=2)
            d.ellipse([X - 5, Y - 5, X + 5, Y + 5], fill=(255, 190, 60), outline=(240, 60, 40))
        else:
            if hmin is not None and hmax is not None:
                d.line([(int(hmin * f), Y), (int(hmax * f), Y)], fill=(240, 220, 60), width=2)
            d.ellipse([X - 4, Y - 4, X + 4, Y + 4], fill=(255, 240, 90), outline=(220, 60, 40))
    for p in pickups:
        kind, X, Y = p[0], int(p[1] * f), header_h + int((p[2] - ARENA_Y_TOP) * f)
        if kind == PUP_CRYSTAL:
            cx, cy = X + int(5 * f), Y + int(5 * f)
            r = max(4, int(5 * f))
            d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)],
                      fill=(64, 255, 190), outline=(255, 255, 255))
        else:
            col = (255, 70, 120) if kind == PUP_HEART else (90, 220, 255)
            d.rectangle([X, Y, X + int(10 * f), Y + int(10 * f)], fill=col, outline=(255, 255, 255))

    def marker(px, py, col, label):
        X, Y = int(px * f), header_h + int((py - ARENA_Y_TOP) * f)
        d.ellipse([X - 5, Y - 5, X + 5, Y + 5], fill=col, outline=(255, 255, 255))
        d.text((X + 8, Y - 6), label, fill=col)

    if spawn is not None:
        marker(spawn[0], spawn[1], (80, 255, 120), "SPAWN")
    if checkpoint is not None:
        marker(checkpoint[0], checkpoint[1], (250, 230, 90), "CHK1")
    if checkpoint2 is not None and checkpoint2[0] > 0:
        marker(checkpoint2[0], checkpoint2[1], (250, 180, 70), "CHK2")
    if checkpoint3 is not None and checkpoint3[0] > 0:
        marker(checkpoint3[0], checkpoint3[1], (250, 140, 60), "CHK3")
    if boss_col is not None and boss_col > 0:
        gx = boss_col * ppt
        d.line([(gx, header_h), (gx, header_h + nrows * ppt)], fill=(240, 70, 60), width=2)
        d.text((gx + 6, header_h + 6), "BOSS", fill=(240, 110, 100))
    img.save(out_path)
    print(f"Saved {out_path}")


def main():
    stages, gen_objs = all_stages()
    assert len(stages) == TOTAL_STAGES
    from tools.adv_gen.fingerprint import extract_fingerprint
    from tools.compile_adventure import all_zone0
    z0_map = all_zone0([extract_fingerprint(st) for st in gen_objs[3:]])
    gen_iter = iter(gen_objs)
    os.makedirs(OUT_DIR, exist_ok=True)
    for i, (name, cols, chk, rows, _boss_col) in enumerate(stages):
        stg_no = i + 1
        title = f"STAGE {stg_no}: {STAGE_NAMES[i]}"
        out = os.path.join(OUT_DIR, f"stage_map_{stg_no:02d}.png")
        if name == PROOF_STAGE["name"] and len(gen_objs) < TOTAL_STAGES:
            edges = proof_path_edges(rows)
            render_stage(rows, edges, title, "hand-authored vertical proof ascent",
                         out, enemies=[(e[0], e[1], e[2]) for e in PROOF_STAGE["enemies"]],
                         hazards=[(h[0], h[1], h[2]) for h in PROOF_STAGE["hazards"]],
                         pickups=PROOF_STAGE["pickups"],
                         spawn=PROOF_STAGE["spawn"], checkpoint=PROOF_STAGE["chk"],
                         boss_col=PROOF_STAGE["boss_col"])
        else:
            st = next(gen_iter)
            nrows = len(rows)
            sp_r = next((rr for rr in range(2, nrows) if rows[rr][3] in "#%=|CI" and rows[rr - 1][3] not in "#%=|CI"), nrows - 26) if nrows > 26 else 22
            sp_y = (24 + (sp_r << 3) - 14) if nrows > 26 else 186
            hops = sum(1 for t in st.validation.path_edges if getattr(t, "move_class", "") != "WALK")
            subtitle = (f"seed {st.seed} | {nrows}x{st.cols} | {st.archetype} | hops={hops} | "
                        f"EN={len(st.enemies)} HAZ={len(st.hazards)} PUP={len(st.pickups)}")
            render_stage(rows, st.validation.path_edges, title, subtitle, out,
                         enemies=[(e.kind, e.x, e.y) for e in st.enemies],
                         hazards=[(h.kind, h.x, h.y, h.minx, h.maxx) for h in st.hazards],
                         pickups=[(p.kind, p.x, p.y) for p in st.pickups],
                         spawn=(24, sp_y), checkpoint=st.checkpoint,
                         checkpoint2=getattr(st, "checkpoint2", (0, 0)),
                         checkpoint3=getattr(st, "checkpoint3", (0, 0)),
                         boss_col=st.boss_col)
            if i in z0_map:
                _zn, zst = z0_map[i]
                znrows = len(zst.rows)
                zsp_r = next((rr for rr in range(2, znrows) if zst.rows[rr][3] in "#%=|CI" and zst.rows[rr - 1][3] not in "#%=|CI"), znrows - 26) if znrows > 26 else 22
                zsp_y = (24 + (zsp_r << 3) - 14) if znrows > 26 else 186
                zhops = sum(1 for t in zst.validation.path_edges if getattr(t, "move_class", "") != "WALK")
                zsub = (f"ZONE 1 (PORTAL) | seed {zst.seed} | {znrows}x{zst.cols} | {zst.archetype} | "
                        f"hops={zhops} | EN={len(zst.enemies)} HAZ={len(zst.hazards)} PUP={len(zst.pickups)}")
                zout = os.path.join(OUT_DIR, f"stage_map_{stg_no:02d}_z0.png")
                render_stage(zst.rows, zst.validation.path_edges, title, zsub, zout,
                             enemies=[(e.kind, e.x, e.y) for e in zst.enemies],
                             hazards=[(h.kind, h.x, h.y, h.minx, h.maxx) for h in zst.hazards],
                             pickups=[(p.kind, p.x, p.y) for p in zst.pickups],
                             spawn=(24, zsp_y), checkpoint=zst.checkpoint,
                             checkpoint2=getattr(zst, "checkpoint2", (0, 0)),
                             checkpoint3=getattr(zst, "checkpoint3", (0, 0)),
                             boss_col=None)


if __name__ == "__main__":
    main()
