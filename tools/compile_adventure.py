#!/usr/bin/env python3
"""Compile Adventure Mode variable-width (26xN) stages into compact RLE C tables."""
import json
import os
import sys
from types import SimpleNamespace

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
ADV_OVERRIDE_DIR = os.path.join(REPO_ROOT, "adventure")
OUT_H = os.path.join(REPO_ROOT, "src", "adventure_levels.h")
OUT_RLE = os.path.join(REPO_ROOT, "src", "adv_rle.c")
OUT_ZONE0 = os.path.join(REPO_ROOT, "src", "adv_zone0_b6.c")
OUT_OVERRIDES = os.path.join(REPO_ROOT, "src", "adv_overrides.h")

_AC_DIR = os.path.join(REPO_ROOT, "tools", "arena_compiler")
if _AC_DIR not in sys.path:
    sys.path.insert(0, _AC_DIR)
from tiles import SKY_BY_ID, THEME_BY_ID, get_stamp_def, get_theme_breakable_bounds, get_theme_role_bounds
from adventure_io import STAGE_META as ADV_STAGE_META

from tools.adv_gen.challenges import HZ_FIREBAR, PUP_HEART
from tools.adv_gen.common import BOSS_CHAMBERS, MAX_ENEMIES, MAX_HAZARDS, MAX_PICKUPS
from tools.adv_gen.fingerprint import extract_fingerprint
from tools.adv_gen.physics import COL_ONEWAY, COL_SOLID, COL_SPIKE, TileGrid
from tools.adv_gen.v3 import generate_flat_world, generate_tall_world
from tools.adv_gen.validator import validate_level

# Campaign ramp: stages 1-2 hand-authored; stages 3-11 alternate distinct
# terrain-first flat horizontal worlds (long walkable runs, hills, multi-lane
# streets, tunnels, fortress keeps) and multi-screen vertical+horizontal tall
# worlds (up to 56x64: spires, skybridges, 3-story pagodas, deep caverns,
# grand palaces); stage 12 is the hand-authored proof ascent.
TOTAL_STAGES = 12
# (name, seed, stage_idx, cols, rows, boss_chamber_idx, layout, recipe)
# Zone 1 (Boss Area) presets: stages 0..10
GENERATED_PRESETS = [
    ("adv_stage_0",  101,  0, 248, 26, 0, "flat", "bamboo_grove"),  # 1: Bamboo Gauntlet (max-width opener, 2 checkpoints)
    ("adv_stage_1",  112,  1, 232, 26, 1, "flat", "citadel"),       # 2: Oni Citadel Zone 2
    ("adv_stage_2",  202,  2, 232, 26, 2, "flat", "valley"),        # 3: Mist Temple Zone 2
    ("adv_stage_3",  301,  3, 128, 52, 3, "tall", "spire_tower"),   # 4: Demon Spire Zone 2 (4x2-screen 2D hybrid)
    ("adv_stage_4",  402,  4, 240, 26, 4, "flat", "market"),        # 5: Ashen Market Zone 2
    ("adv_stage_5",  503,  5, 128, 52, 5, "tall", "sky_shrine"),    # 6: Sky Shrine Zone 2 (4x2-screen 2D hybrid)
    ("adv_stage_6",  604,  6, 240, 26, 6, "flat", "lair"),          # 7: Tiger Lair Zone 2
    ("adv_stage_7",  705,  7, 248, 26, 7, "flat", "keep"),          # 8: Crimson Keep Zone 2
    ("adv_stage_8",  806,  8,  64, 80, 6, "tall", "pagoda"),        # 9: Iron Pagoda Zone 2 (4-story tall)
    ("adv_stage_9",  907,  9,  64, 88, 4, "tall", "depths_plunge"), # 10: Ember Dunes Zone 2 (cavern climb)
    ("adv_stage_10", 108, 10,  64, 96, 7, "tall", "twin_palace"),   # 11: Winter Palace Zone 2 (5-floor labyrinth)
]

# Zone 0 (Pre-Boss Portal Area) presets for stages 1..10
# Note: each Zone 0 ends at a Warp Portal 'O' into Zone 1, doubling stage length
# (up to 496 cols!) and mixing horizontal + 2D hybrid / tall layouts in one stage.
ZONE0_PRESETS = [
    ("adv_z0_stage_1",  5112,  1, 232, 26, 1, "flat", "citadel"),
    ("adv_z0_stage_2",  5202,  2, 232, 26, 2, "flat", "valley"),
    ("adv_z0_stage_3",  5301,  3, 216, 26, 3, "flat", "valley"),
    ("adv_z0_stage_4",  5402,  4, 240, 26, 4, "flat", "market"),
    ("adv_z0_stage_5",  5503,  5, 216, 26, 5, "flat", "valley"),
    ("adv_z0_stage_6",  5604,  6, 240, 26, 6, "flat", "lair"),
    ("adv_z0_stage_7",  5705,  7, 248, 26, 7, "flat", "keep"),
    ("adv_z0_stage_8",  5806,  8, 216, 26, 6, "flat", "keep"),
    ("adv_z0_stage_9",  5907,  9, 128, 52, 4, "tall", "spire_tower"),
    ("adv_z0_stage_10", 5108, 10, 128, 52, 7, "tall", "sky_shrine"),
]

# All 11 campaign stages are now procedurally generated; kept empty for imports.
HAND_STAGES = []


def rle_encode(rows, cols, nrows):
    assert len(rows) == nrows
    for r in rows:
        assert len(r) == cols, f"Row len {len(r)} != {cols}"
    flat = "".join(rows)
    assert len(flat) == nrows * cols
    out = []
    i = 0
    n = len(flat)
    while i < n:
        ch = flat[i]
        cnt = 1
        while i + cnt < n and flat[i + cnt] == ch and cnt < 255:
            cnt += 1
        out.append(cnt)
        out.append(ord(ch))
        i += cnt
    out.append(0)
    return out


# Proof vertical stage: 32 cols x 52 rows. A left-hand shaft climbs in 3-row
# zigzag steps of overlapping one-way platforms (a straight-up jump always
# connects two neighbours), tops out on the Kenshin arena floor at row 13, and
# the same open shaft is the way back down: fall off the arena edge and the
# 2D camera chases you past each platform until you land, or miss them all and
# drop to the floor.
# Stage 12 (PROOF_STAGE): tall zigzag climb leading to full-screen summit arena at row 25
# (screen y=200px at boss_cam_y=24: full 240px wide x 200px tall Otakemaru arena!).
PROOF_COLS = 32
PROOF_ROWS = 52
PROOF_ARENA_ROW = 25
PROOF_FLOOR_ROW = 48
PROOF_STEP = 3
PROOF_SPAN_LEFT = (2, 7)
PROOF_SPAN_RIGHT = (4, 9)


def _build_proof_rows():
    cols, nrows = PROOF_COLS, PROOF_ROWS
    g = [["."] * cols for _ in range(nrows)]
    for r in range(nrows):
        g[r][0] = "#"
        g[r][cols - 1] = "#"
    # Ceiling border across summit top
    for c in range(1, cols - 1):
        g[0][c] = "="
    # Full-width summit floor at row 25 (screen y=200px) with 1-way shaft entry at cols 3..6
    for c in range(1, cols - 1):
        g[PROOF_ARENA_ROW][c] = "-" if 3 <= c <= 6 else "#"
    for c in range(8, cols - 1):
        for r in range(PROOF_ARENA_ROW + 1, PROOF_ARENA_ROW + 4):
            g[r][c] = "%"
    # Summit shrine archway & floating sky fighting platforms across the full screen
    for c, t in enumerate("TMMMMMMR", start=12):
        g[7][c] = t
    for r in (8, 9):
        g[r][12] = "P"
        g[r][19] = "P"
    for c in range(4, 10):
        g[18][c] = "-"
    for c in range(22, 28):
        g[18][c] = "-"
    for c in range(12, 20):
        g[14][c] = "-"
    g[PROOF_ARENA_ROW - 1][2] = "L"
    g[PROOF_ARENA_ROW - 1][29] = "L"
    g[17][6] = "L"
    g[17][25] = "L"
    # Zigzag ladder in the shaft: rows 27..45, one platform every 3 rows
    r = PROOF_FLOOR_ROW - PROOF_STEP
    left = True
    while r > PROOF_ARENA_ROW + 1:
        c0, c1 = PROOF_SPAN_LEFT if left else PROOF_SPAN_RIGHT
        for c in range(c0, c1 + 1):
            g[r][c] = "-"
        left = not left
        r -= PROOF_STEP
    # Ground floor + pit fill.
    for c in range(1, cols - 1):
        g[PROOF_FLOOR_ROW][c] = "#"
        for r in range(PROOF_FLOOR_ROW + 1, nrows):
            g[r][c] = "%"
    return ["".join(row) for row in g]


PROOF_STAGE = {
    "name": "adv_stage_11",
    "cols": PROOF_COLS,
    "spawn": (24, 394),
    "chk": (24, 250),
    "boss_col": 1,
    "rows": _build_proof_rows(),
    # (type, x, y, vx, minx, maxx, tmr): 1=slime 2=bat 3=archer
    "enemies": [
        (1, 56, 400, 1, 40, 120, 0),
        (1, 32, 328, 1, 24, 48, 0),
        (2, 128, 280, 1, 96, 208, 0),
        (3, 40, 272, 0, 0, 0, 45),
    ],
    # (type, x, y, vx, minx, maxx, tmr): 1=saw
    "hazards": [
        (1, 96, 400, 1, 64, 152, 0),
    ],
    # (kind, x, y): 9=heart 1=shield 5=bolt
    "pickups": [
        (1, 40, 392),
        (9, 40, 248),
        (5, 48, 160),
    ],
}


def validate_proof(rows):
    """Vertical BFS over the physics-sim jump graph: spawn ledge to arena floor."""
    from collections import deque
    from tools.adv_gen.validator import find_jump_path, find_ledges
    grid = TileGrid(rows)
    ledges = find_ledges(grid, min_col=0, max_col=31)
    spawn_idx = None
    for idx, ld in enumerate(ledges):
        if ld.c_start <= 2 <= ld.c_end and (spawn_idx is None or ld.row > ledges[spawn_idx].row):
            spawn_idx = idx
    assert spawn_idx is not None, "proof: no spawn ledge covering col 2"
    goal_idx = None
    for idx, ld in enumerate(ledges):
        if ld.row == PROOF_ARENA_ROW and ld.c_end >= 8:
            goal_idx = idx
            break
    assert goal_idx is not None, f"proof: no arena ledge at row=={PROOF_ARENA_ROW} covering col>=8"
    visited = {spawn_idx}
    queue = deque([spawn_idx])
    while queue:
        u = queue.popleft()
        if u == goal_idx:
            return
        lu = ledges[u]
        for v, lv in enumerate(ledges):
            if v in visited:
                continue
            dx = lv.c_start - lu.c_end
            dx2 = lu.c_start - lv.c_end
            dy = lu.row - lv.row
            if max(dx, dx2) > 14 or not -16 <= dy <= 16:
                continue
            # Zigzag shaft: steer toward the target from either flank.
            traj = find_jump_path(grid, lu, lv, allow_walljump=True, allow_dash=True, direction=1)
            if not traj.reachable:
                traj = find_jump_path(grid, lu, lv, allow_walljump=True, allow_dash=True, direction=-1)
            if traj.reachable:
                visited.add(v)
                queue.append(v)
    reached = sorted((ledges[i].row, ledges[i].c_start) for i in visited)
    raise AssertionError(f"proof: arena unreachable (visited {len(visited)} ledges, lowest {reached[-3:]})")


def all_stages():
    res = []  # (name, cols, chk_xy, rows, boss_col)
    for name, total_cols, chk_xy, bc_idx, prefix_rows in HAND_STAGES:
        boss_col = total_cols - 32
        assert len(prefix_rows) == 26
        assert len(BOSS_CHAMBERS[bc_idx]) == 26, f"BOSS_CHAMBER_{bc_idx} has {len(BOSS_CHAMBERS[bc_idx])} rows"
        rows = [prefix_rows[r] + BOSS_CHAMBERS[bc_idx][r] for r in range(26)]
        assert all(len(row) == total_cols for row in rows)
        grid = TileGrid(rows)
        val = validate_level(grid, start_col=3, goal_col=boss_col, allow_dash=True, allow_walljump=True)
        assert val.passed, f"{name} failed reachability: {val.reason}"
        res.append((name, total_cols, chk_xy, rows, total_cols - 32))

    gen_objs = []
    history = []  # fingerprints of generated stages, in campaign order
    for name, seed, sidx, total_cols, total_rows, bc_idx, layout, recipe in GENERATED_PRESETS:
        if layout == "tall":
            st = generate_tall_world(
                seed=seed, stage_idx=sidx, cols=total_cols, rows=total_rows,
                plan=recipe, total_stages=TOTAL_STAGES - 1,
                need_firebar=(sidx in (8, 10)), history=history,
                boss_chamber_idx=bc_idx,
            )
            assert len(st.rows) == total_rows and st.cols == total_cols and (st.cols <= 64 or (st.cols <= 128 and len(st.rows) <= 52)), \
                f"{name} tall/hybrid layout must be {total_rows}x{total_cols} (got {len(st.rows)}x{st.cols})"
        else:
            st = generate_flat_world(
                seed=seed, stage_idx=sidx, total_cols=total_cols,
                boss_chamber_idx=bc_idx, recipe=recipe,
                total_stages=TOTAL_STAGES - 1, history=history,
            )
            assert len(st.rows) == 26, f"{name} flat layout must be 26 rows"
        history.append(extract_fingerprint(st))
        assert st.strict_passed, f"{name} (seed={seed}) bypassed strict quality gate"
        assert len(st.enemies) >= 5, f"{name} has too few enemies ({len(st.enemies)})"
        if sidx >= 3:
            assert len(st.hazards) >= 1, f"{name} has no hazards"
        if sidx >= 5:
            assert len(st.pickups) >= 2, f"{name} late stage ships only {len(st.pickups)} pickup(s)"
        if sidx == TOTAL_STAGES - 2:
            assert any(h.kind == HZ_FIREBAR for h in st.hazards), f"{name} final stage should showcase a firebar"
        assert any(p.kind == PUP_HEART for p in st.pickups), f"{name} missing guaranteed heart"
        grid = TileGrid(st.rows)
        for p in st.pickups:
            pc = p.x >> 3
            pr = (p.y - 24) >> 3
            assert grid.col_at_rc(pr, pc) < COL_SPIKE, f"{name} pickup {p} embedded in solid/spike"
            assert any(
                grid.col_at_rc(pr + dr, pc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)
            ), f"{name} pickup {p} has no standable ledge below"
        res.append((name, st.cols, st.checkpoint, st.rows, st.boss_col))
        gen_objs.append(st)

    # Campaign similarity gate: every shipped stage must stand apart from its
    # nearest neighbor. Fails the build, not silently.
    from tools.adv_gen.similarity import pairwise_report
    rep = pairwise_report(history)
    print(f"campaign similarity: n={rep['n']} min_nn={rep['min_nn']:.3f} mean_nn={rep['mean_nn']:.3f} pairs={rep['pairs']}")
    assert rep["min_nn"] >= 0.35, f"campaign too similar: min nearest-neighbor distance {rep['min_nn']:.3f} < 0.35 {rep['pairs']}"

    # Proof vertical stage (hand-authored, machine-validated climb).
    p = PROOF_STAGE
    assert len(p["rows"]) == 52 and p["cols"] <= 64 and all(len(r) == p["cols"] for r in p["rows"])
    validate_proof(p["rows"])
    grid = TileGrid(p["rows"])
    for kind, x, y in p["pickups"]:
        pc, pr = x >> 3, (y - 24) >> 3
        assert grid.col_at_rc(pr, pc) < COL_SPIKE, f"proof pickup {(kind, x, y)} embedded in solid/spike"
        assert any(
            grid.col_at_rc(pr + dr, pc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)
        ), f"proof pickup {(kind, x, y)} has no standable ledge below"
    assert any(k == PUP_HEART for k, _, _ in p["pickups"]), "proof missing guaranteed heart"
    res.append((p["name"], p["cols"], p["chk"], p["rows"], p["boss_col"]))
    return res, gen_objs


def all_zone0(history=None):
    """Build Zone 0 (pre-boss portal areas) for stages 1..10."""
    z0_objs = {}
    hist = list(history) if history else []
    for name, seed, sidx, total_cols, total_rows, bc_idx, layout, recipe in ZONE0_PRESETS:
        if layout == "tall":
            st = generate_tall_world(
                seed=seed, stage_idx=sidx, cols=total_cols, rows=total_rows,
                plan=recipe, total_stages=TOTAL_STAGES - 1,
                need_firebar=False, history=hist, portal_exit=True,
            )
        else:
            st = generate_flat_world(
                seed=seed, stage_idx=sidx, total_cols=total_cols,
                boss_chamber_idx=bc_idx, recipe=recipe,
                total_stages=TOTAL_STAGES - 1, history=hist, portal_exit=True,
            )
        assert st.strict_passed and st.has_portal
        hist.append(extract_fingerprint(st))
        z0_objs[sidx] = (name, st)
    return z0_objs


def _emit_entity_tables(lines, prefix, objs, proof_stage=None):
    en_names = {0: "0", 1: "EN_SLIME", 2: "EN_BAT", 3: "EN_ARCHER", 4: "EN_NINJA"}
    pup_names = {
        0: "PUP_NONE", 1: "PUP_SHIELD", 2: "PUP_WINGS",
        3: "PUP_BOMB", 4: "PUP_DRILL", 5: "PUP_BOLT", 9: "PUP_HEART",
    }
    n = len(objs) + (1 if proof_stage is not None else 0)
    lines.append(f"static const AdvEnDef {prefix}_en_data[{n}][{MAX_ENEMIES}] = {{")
    for st in objs:
        lines.append("    {")
        for i in range(MAX_ENEMIES):
            if i < len(st.enemies):
                e = st.enemies[i]
                lines.append(f"        {{ {en_names[e.kind]}, {e.x}, {e.y}, {e.vx}, {e.minx}, {e.maxx}, {e.tmr} }},")
            else:
                lines.append("        { 0, 0, 240, 0, 0, 0, 0 },")
        lines.append("    },")
    if proof_stage is not None:
        lines.append("    {")
        for i in range(MAX_ENEMIES):
            if i < len(proof_stage["enemies"]):
                e = proof_stage["enemies"][i]
                lines.append(f"        {{ {en_names[e[0]]}, {e[1]}, {e[2]}, {e[3]}, {e[4]}, {e[5]}, {e[6]} }},")
            else:
                lines.append("        { 0, 0, 240, 0, 0, 0, 0 },")
        lines.append("    },")
    lines.append("};")
    lines.append("")

    lines.append(f"static const AdvEnDef {prefix}_haz_data[{n}][{MAX_HAZARDS}] = {{")
    for st in objs:
        lines.append("    {")
        for i in range(MAX_HAZARDS):
            if i < len(st.hazards):
                h = st.hazards[i]
                if h.kind == HZ_FIREBAR:
                    lines.append(f"        {{ {h.kind}, {h.x}, {h.y}, {h.vx}, {h.minx}, {h.phase}, 0 }},")
                else:
                    lines.append(f"        {{ {h.kind}, {h.x}, {h.y}, {h.vx}, {h.minx}, {h.maxx}, 0 }},")
            else:
                lines.append("        { 0, 0, 240, 0, 0, 0, 0 },")
        lines.append("    },")
    if proof_stage is not None:
        lines.append("    {")
        for i in range(MAX_HAZARDS):
            if i < len(proof_stage["hazards"]):
                h = proof_stage["hazards"][i]
                lines.append(f"        {{ {h[0]}, {h[1]}, {h[2]}, {h[3]}, {h[4]}, {h[5]}, 0 }},")
            else:
                lines.append("        { 0, 0, 240, 0, 0, 0, 0 },")
        lines.append("    },")
    lines.append("};")
    lines.append("")

    lines.append(f"static const AdvPupDef {prefix}_pup_data[{n}][{MAX_PICKUPS}] = {{")
    for st in objs:
        lines.append("    {")
        for i in range(MAX_PICKUPS):
            if i < len(st.pickups):
                p = st.pickups[i]
                lines.append(f"        {{ {pup_names[p.kind]}, {p.x}, {p.y} }},")
            else:
                lines.append("        { PUP_NONE, 0, 240 },")
        lines.append("    },")
    if proof_stage is not None:
        lines.append("    {")
        for i in range(MAX_PICKUPS):
            if i < len(proof_stage["pickups"]):
                k, x, y = proof_stage["pickups"][i]
                lines.append(f"        {{ {pup_names[k]}, {x}, {y} }},")
            else:
                lines.append("        { PUP_NONE, 0, 240 },")
        lines.append("    },")
    lines.append("};")
    lines.append("")


def _load_adv_override(stage_idx: int, zone: int):
    path = os.path.join(ADV_OVERRIDE_DIR, f"stage_{stage_idx + 1}_z{zone}.json")
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _encode_cst_grid(grid, ncols: int, nrows: int):
    """Compress a 2D (tidx, fl) custom-stamp grid into a compact bytecode stream.
    Commands:
      0x00                                  -> end of stage stream
      0x80 | pairs (1..127), cx, cy, fl, t0, t1 -> repeat 2-tile pair (t0, t1) `pairs` times horizontally
      count (1..127), cx, cy, fl, t0..tN-1  -> literal horizontal span of `count` tiles with same `fl`
    """
    stream = []
    for cy in range(nrows):
        cx = 0
        row = grid[cy]
        while cx < ncols:
            cell = row[cx]
            if cell is None:
                cx += 1
                continue
            fl = cell[1]
            # Collect maximal contiguous run with the exact same flags `fl`
            end = cx + 1
            while end < ncols and row[end] is not None and row[end][1] == fl:
                end += 1
            # Encode [cx .. end) using 2-tile pattern runs whenever >= 3 pairs (6+ tiles) repeat
            p = cx
            while p < end:
                # Check if a 2-tile pattern (t0, t1) repeats >= 3 times starting at p
                if p + 5 < end:
                    t0, t1 = row[p][0], row[p + 1][0]
                    pairs = 1
                    while p + (pairs + 1) * 2 <= end and pairs < 127:
                        if row[p + pairs * 2][0] == t0 and row[p + pairs * 2 + 1][0] == t1:
                            pairs += 1
                        else:
                            break
                    if pairs >= 3:
                        stream.extend([0x80 | pairs, p, cy, fl, t0, t1])
                        p += pairs * 2
                        continue
                # Otherwise collect literal tiles until end or until a >=3-pair pattern starts
                lit_start = p
                lit = []
                while p < end and len(lit) < 127:
                    if p + 5 < end and len(lit) > 0:
                        t0, t1 = row[p][0], row[p + 1][0]
                        if (row[p + 2][0] == t0 and row[p + 3][0] == t1 and
                                row[p + 4][0] == t0 and row[p + 5][0] == t1):
                            break
                    lit.append(row[p][0])
                    p += 1
                stream.extend([len(lit), lit_start, cy, fl])
                stream.extend(lit)
            cx = end
    stream.append(0x00)
    return stream


def _extract_chk_anim(req_theme: str):
    """Extract up to 4 differing (dx, dy) tiles across Torii checkpoint frames (0=unlit, 1..4=flame 1..4)
    or legacy checkpoint_not_active & checkpoint_active_1..3."""
    torii_names = ["big_torii", "big_torii_flame_1", "big_torii_flame_2", "big_torii_flame_3", "big_torii_flame_4"]
    defs = [get_stamp_def(f"el:{n}", req_theme) for n in torii_names]
    if any(d is None for d in defs):
        legacy_names = ["checkpoint_not_active", "checkpoint_active_1", "checkpoint_active_2", "checkpoint_active_3"]
        defs = [get_stamp_def(f"el:{n}", req_theme) for n in legacy_names]
        if any(d is None for d in defs):
            return None
        defs.append(defs[-1])  # 5th frame duplicates frame 3 for legacy 4-frame checkpoints
    maps = [{(int(dx), int(dy)): int(ti) & 0xFF for dx, dy, ti in (d.get("cells") or [])} for d in defs]
    all_coords = sorted(set().union(*[m.keys() for m in maps]), key=lambda xy: (xy[1], xy[0]))
    diff_coords = [xy for xy in all_coords if len({m.get(xy, 0) for m in maps}) > 1]
    if not diff_coords or len(diff_coords) > 4:
        return None
    dx_arr = [0] * 4
    dy_arr = [0] * 4
    frm = [[0] * 4 for _ in range(5)]
    for k, (dx, dy) in enumerate(diff_coords):
        dx_arr[k] = dx
        dy_arr[k] = dy
        for f in range(5):
            frm[f][k] = maps[f].get((dx, dy), 0)
    return (len(diff_coords), dx_arr, dy_arr, frm)


def _extract_torii_rleg(req_theme: str):
    """Extract the 3 CHR tile IDs for the right leg (dx == 2) of big_torii."""
    sdef = get_stamp_def("el:big_torii", req_theme)
    if not sdef:
        return None
    rleg = [0, 0, 0]
    for dx, dy, tidx in sdef.get("cells") or []:
        if int(dx) == 2 and 0 <= int(dy) <= 2:
            rleg[int(dy)] = int(tidx) & 0xFF
    return rleg if any(rleg) else None


def _extract_2f_anim(req_theme: str, names, max_cells: int):
    """Extract up to `max_cells` differing (dx, dy) tiles between two element frames."""
    defs = [get_stamp_def(f"el:{n}", req_theme) for n in names]
    if any(d is None for d in defs):
        return None
    maps = [{(int(dx), int(dy)): int(ti) & 0xFF for dx, dy, ti in (d.get("cells") or [])} for d in defs]
    all_coords = sorted(set().union(*[m.keys() for m in maps]), key=lambda xy: (xy[1], xy[0]))
    diff_coords = [xy for xy in all_coords if len({m.get(xy, 0) for m in maps}) > 1]
    if not diff_coords or len(diff_coords) > max_cells:
        return None
    dx_arr = [0] * max_cells
    dy_arr = [0] * max_cells
    frm = [[0] * max_cells for _ in range(2)]
    for k, (dx, dy) in enumerate(diff_coords):
        dx_arr[k] = dx
        dy_arr[k] = dy
        for f in range(2):
            frm[f][k] = maps[f].get((dx, dy), 0)
    return (len(diff_coords), dx_arr, dy_arr, frm)


def _emit_adv_overrides(ov_map, stages, z0_map):
    """Emit src/adv_overrides.h for Adventure custom CHR0 banks, dynamic role bounds, NES palettes, stamps/elements, and animated BG/OAM elements."""
    chr0_ov = [0] * (TOTAL_STAGES * 2)
    rb_ov = [[0x60, 0x60, 0x60, 0x60, 0x60, 0x60] for _ in range(TOTAL_STAGES * 2)]
    brk_lo_ov = [0] * (TOTAL_STAGES * 2)
    brk_hi_ov = [0] * (TOTAL_STAGES * 2)
    pal_idx_ov = [0xFF] * (TOTAL_STAGES * 2)
    pal_tbl = []
    cst_off = [0] * (TOTAL_STAGES * 2)
    cst_stream = [0x00]  # byte 0 = empty stream sentinel
    chk_col_ov = [0xFF] * (TOTAL_STAGES * 2)
    chk_row_ov = [0] * (TOTAL_STAGES * 2)
    chk_anim_data = None
    torii_has = [0] * (TOTAL_STAGES * 2)
    torii_rleg = [0, 0, 0]
    cld_off = [0] * (TOTAL_STAGES * 2)
    cld_cnt = [0] * (TOTAL_STAGES * 2)
    cld_coords = []
    cld_anim_data = None
    wtr_off = [0] * (TOTAL_STAGES * 2)
    wtr_cnt = [0] * (TOTAL_STAGES * 2)
    wtr_coords = []
    wtr_anim_data = None
    pcloud_off = [0] * (TOTAL_STAGES * 2)
    pcloud_cnt = [0] * (TOTAL_STAGES * 2)
    pclouds = []

    for sidx in range(TOTAL_STAGES):
        meta = ADV_STAGE_META[sidx] if sidx < len(ADV_STAGE_META) else {"theme": "japan", "sky": "0x21"}
        for zone in (0, 1):
            slot = sidx * 2 + zone
            ov = ov_map.get((sidx, zone))
            if not ov:
                continue

            req_theme = ov.get("theme") or meta["theme"]
            req_sky = ov.get("sky") or meta["sky"]
            tinfo = THEME_BY_ID.get(req_theme)
            if tinfo and (req_theme != meta["theme"] or tinfo.get("custom")):
                chr0_ov[slot] = int(tinfo["chr0"])
            if tinfo and tinfo.get("custom"):
                rb_ov[slot] = get_theme_role_bounds(req_theme)
                brk_lo_ov[slot], brk_hi_ov[slot] = get_theme_breakable_bounds(req_theme)

            if tinfo and (req_theme != meta["theme"] or req_sky != meta["sky"] or tinfo.get("custom")):
                sky_hex = SKY_BY_ID.get(req_sky, {"hex": int(tinfo["palettes"][0][0])})["hex"]
                pal16 = []
                for p in tinfo["palettes"]:
                    pal16.extend([sky_hex, int(p[1]), int(p[2]), int(p[3])])
                match_idx = next((idx for idx, (_, p16) in enumerate(pal_tbl) if p16 == pal16), None)
                if match_idx is not None:
                    pal_idx_ov[slot] = match_idx
                else:
                    pal_idx_ov[slot] = len(pal_tbl)
                    pal_tbl.append((f"STG {sidx + 1} Z{zone} ({req_theme}, sky={req_sky})", pal16))

            if zone == 1:
                ncols, nrows = stages[sidx][1], len(stages[sidx][3])
            elif sidx in z0_map:
                zst = z0_map[sidx][1]
                ncols, nrows = zst.cols, len(zst.rows)
            else:
                ncols, nrows = 0, 0

            b_ladder = rb_ov[slot][5] if (tinfo and tinfo.get("custom")) else 0xC8
            ov_chk = ov.get("checkpoint")
            chk_tcol = (int(ov_chk[0]) // 8) if isinstance(ov_chk, list) and len(ov_chk) >= 2 and int(ov_chk[0]) > 0 else -1
            chk_trow = ((int(ov_chk[1]) - 24) // 8) if chk_tcol >= 0 else -1
            stamps = ov.get("bg_stamps") or []
            if stamps and ncols > 0 and nrows > 0:
                slot_clds = []
                slot_wtrs = []
                slot_pclouds = []
                grid = [[None] * ncols for _ in range(nrows)]
                for st in stamps:
                    sid = st.get("stamp", "")
                    sdef = get_stamp_def(sid, req_theme)
                    if not sdef:
                        continue
                    sx0 = int(st.get("x", 0))
                    sy0 = int(st.get("y", 0))
                    if sid in ("el:clouds_02", "el:clouds_06"):
                        oy = max(24, sy0 * 8 + 23)
                        if oy < 224:
                            slot_pclouds.append(((sx0 * 8) & 511, oy & 0xFF, 0 if sid == "el:clouds_02" else 1))
                        continue
                    sp = int(st.get("pal", sdef.get("defaultPal", 0))) & 3
                    is_custom_el = sid.startswith("el:") or ("role" in sdef)
                    if sid == "el:big_torii":
                        rl = _extract_torii_rleg(req_theme)
                        if rl is not None:
                            torii_has[slot] = 1
                            torii_rleg = rl
                        if chk_col_ov[slot] == 0xFF and chk_tcol >= 0:
                            sw = int(sdef.get("w", 3))
                            sh = int(sdef.get("h", 3))
                            if sx0 - 1 <= chk_tcol <= sx0 + sw and sy0 - 1 <= chk_trow <= sy0 + sh:
                                anim = _extract_chk_anim(req_theme)
                                if anim is not None:
                                    chk_col_ov[slot] = sx0 & 0xFF
                                    chk_row_ov[slot] = sy0 & 0xFF
                                    chk_anim_data = anim
                    if sid == "el:checkpoint_not_active" and chk_col_ov[slot] == 0xFF:
                        anim = _extract_chk_anim(req_theme)
                        if anim is not None:
                            chk_col_ov[slot] = sx0 & 0xFF
                            chk_row_ov[slot] = sy0 & 0xFF
                            chk_anim_data = anim
                    if sid == "el:cloud_1_way_06":
                        if cld_anim_data is None:
                            cld_anim_data = _extract_2f_anim(req_theme, ("cloud_1_way_06", "cloud_1_way_07"), 9)
                        if cld_anim_data is not None and 0 <= sx0 < ncols and 0 <= sy0 < nrows:
                            slot_clds.append((sx0 & 0xFF, sy0 & 0xFF))
                    if sid == "el:top_water_1":
                        if wtr_anim_data is None:
                            wtr_anim_data = _extract_2f_anim(req_theme, ("top_water_1", "top_water_3"), 8)
                        if wtr_anim_data is not None and 0 <= sx0 < ncols and 0 <= sy0 < nrows:
                            slot_wtrs.append((sx0 & 0xFF, sy0 & 0xFF))
                    is_bg_decor = is_custom_el and sdef.get("role") == "decor"
                    for dx, dy, tidx in sdef.get("cells") or []:
                        cx, cy = sx0 + int(dx), sy0 + int(dy)
                        if 0 <= cx < ncols and 0 <= cy < nrows:
                            ti = int(tidx) & 0xFF
                            fg_bit = 0 if is_bg_decor else (0x80 if (is_custom_el and ti >= 0x60) else 0)
                            # Background decor does not overwrite already-placed foreground solid/oneway/hazard/slope/ladder cells
                            prev = grid[cy][cx]
                            if not fg_bit and prev is not None and (prev[1] & 0x80):
                                continue
                            grid[cy][cx] = (ti, sp | fg_bit)
                if slot_clds:
                    cld_off[slot] = len(cld_coords)
                    cld_cnt[slot] = len(slot_clds)
                    cld_coords.extend(slot_clds)
                if slot_wtrs:
                    wtr_off[slot] = len(wtr_coords)
                    wtr_cnt[slot] = len(slot_wtrs)
                    wtr_coords.extend(slot_wtrs)
                if slot_pclouds:
                    pcloud_off[slot] = len(pclouds)
                    pcloud_cnt[slot] = len(slot_pclouds)
                    pclouds.extend(slot_pclouds)
                enc = _encode_cst_grid(grid, ncols, nrows)
                if len(enc) > 1:
                    cst_off[slot] = len(cst_stream)
                    cst_stream.extend(enc)

    out = [
        "/* Auto-generated by tools/compile_adventure.py — Adventure JSON overrides (CHR0, role bounds, palettes, stamps/elements, checkpoint anim). */",
        "",
        "#ifdef ADV_OV_CHR0",
        f"static const unsigned char adv_chr0_ov[{TOTAL_STAGES * 2}] = {{ " + ", ".join(str(x) for x in chr0_ov) + " };",
        f"static const unsigned char adv_rb_ov[{TOTAL_STAGES * 2}][6] = {{",
    ]
    for i, rb in enumerate(rb_ov):
        comma = "," if i < len(rb_ov) - 1 else ""
        out.append("    { " + ", ".join(f"0x{b:02X}" for b in rb) + f" }}{comma}")
    out.extend([
        "};",
        "#endif",
        "",
        "#ifdef ADV_OV_PALS",
        f"static const unsigned char adv_pal_ov_idx[{TOTAL_STAGES * 2}] = {{ " + ", ".join(f"0x{x:02X}" for x in pal_idx_ov) + " };",
    ])
    if not pal_tbl:
        out.append("static const unsigned char adv_pal_ov_tbl[1][16] = { { 0 } };")
    else:
        out.append(f"static const unsigned char adv_pal_ov_tbl[{len(pal_tbl)}][16] = {{")
        for i, (label, pal16) in enumerate(pal_tbl):
            comma = "," if i < len(pal_tbl) - 1 else ""
            out.append(f"    /* {label} */ {{ " + ", ".join(f"0x{b:02X}" for b in pal16) + f" }}{comma}")
        out.append("};")
    out.extend([
        "#endif",
        "",
        "#ifdef ADV_OV_STAMPS",
        f"static const unsigned int  adv_cst_off[{TOTAL_STAGES * 2}] = {{ " + ", ".join(str(x) for x in cst_off) + " };",
        f"static const unsigned char adv_cst_stream[{len(cst_stream)}] = {{",
    ])
    for off in range(0, len(cst_stream), 16):
        chunk = ", ".join(f"0x{b:02X}" for b in cst_stream[off:off + 16])
        out.append(f"    {chunk},")
    out.extend([
        "};",
        "#endif",
        "",
        "#if defined(ADV_OV_CHK) || defined(ADV_OV_CHK_COL)",
        f"static const unsigned char adv_chk_col_ov[{TOTAL_STAGES * 2}] = {{ " + ", ".join(f"0x{x:02X}" for x in chk_col_ov) + " };",
        "#endif",
        "",
        "#ifdef ADV_OV_CHK",
        f"static const unsigned char adv_torii_has[{TOTAL_STAGES * 2}] = {{ " + ", ".join(str(x) for x in torii_has) + " };",
        "static const unsigned char adv_torii_rleg[3] = { " + ", ".join(f"0x{x:02X}" for x in torii_rleg) + " };",
        f"static const unsigned char adv_brk_lo_ov[{TOTAL_STAGES * 2}] = {{ " + ", ".join(f"0x{x:02X}" for x in brk_lo_ov) + " };",
        f"static const unsigned char adv_brk_hi_ov[{TOTAL_STAGES * 2}] = {{ " + ", ".join(f"0x{x:02X}" for x in brk_hi_ov) + " };",
        f"static const unsigned char adv_chk_row_ov[{TOTAL_STAGES * 2}] = {{ " + ", ".join(f"0x{x:02X}" for x in chk_row_ov) + " };",
    ])
    if chk_anim_data is None:
        out.extend([
            "static const unsigned char adv_chk_ncells = 0;",
            "static const unsigned char adv_chk_dx[4] = { 0, 0, 0, 0 };",
            "static const unsigned char adv_chk_dy[4] = { 0, 0, 0, 0 };",
            "static const unsigned char adv_chk_frm[5][4] = { { 0 } };",
        ])
    else:
        nc, dx_a, dy_a, frm_a = chk_anim_data
        out.append(f"static const unsigned char adv_chk_ncells = {nc};")
        out.append("static const unsigned char adv_chk_dx[4] = { " + ", ".join(str(x) for x in dx_a) + " };")
        out.append("static const unsigned char adv_chk_dy[4] = { " + ", ".join(str(x) for x in dy_a) + " };")
        out.append("static const unsigned char adv_chk_frm[5][4] = {")
        for f in range(5):
            comma = "," if f < 4 else ""
            out.append("    { " + ", ".join(f"0x{b:02X}" for b in frm_a[f]) + f" }}{comma}")
        out.append("};")
    def _emit_2f_anim(prefix, off_arr, cnt_arr, coords, anim_data, max_cells):
        out.append(f"static const unsigned char {prefix}_off[{TOTAL_STAGES * 2}] = {{ " + ", ".join(str(x) for x in off_arr) + " };")
        out.append(f"static const unsigned char {prefix}_cnt[{TOTAL_STAGES * 2}] = {{ " + ", ".join(str(x) for x in cnt_arr) + " };")
        if not coords or anim_data is None:
            out.extend([
                f"static const unsigned char {prefix}_ncells = 0;",
                f"static const unsigned char {prefix}_col[1] = {{ 0 }};",
                f"static const unsigned char {prefix}_row[1] = {{ 0 }};",
                f"static const unsigned char {prefix}_dx[{max_cells}] = {{ 0 }};",
                f"static const unsigned char {prefix}_dy[{max_cells}] = {{ 0 }};",
                f"static const unsigned char {prefix}_frm[2][{max_cells}] = {{ {{ 0 }} }};",
            ])
        else:
            nc, dx_a, dy_a, frm_a = anim_data
            out.append(f"static const unsigned char {prefix}_ncells = {nc};")
            out.append(f"static const unsigned char {prefix}_col[{len(coords)}] = {{ " + ", ".join(str(c[0]) for c in coords) + " };")
            out.append(f"static const unsigned char {prefix}_row[{len(coords)}] = {{ " + ", ".join(str(c[1]) for c in coords) + " };")
            out.append(f"static const unsigned char {prefix}_dx[{max_cells}] = {{ " + ", ".join(str(x) for x in dx_a) + " };")
            out.append(f"static const unsigned char {prefix}_dy[{max_cells}] = {{ " + ", ".join(str(x) for x in dy_a) + " };")
            out.append(f"static const unsigned char {prefix}_frm[2][{max_cells}] = {{")
            for f in range(2):
                comma = "," if f < 1 else ""
                out.append("    { " + ", ".join(f"0x{b:02X}" for b in frm_a[f]) + f" }}{comma}")
            out.append("};")

    _emit_2f_anim("adv_cld", cld_off, cld_cnt, cld_coords, cld_anim_data, 9)
    _emit_2f_anim("adv_wtr", wtr_off, wtr_cnt, wtr_coords, wtr_anim_data, 8)
    out.append(f"static const unsigned char adv_pcloud_off[{TOTAL_STAGES * 2}] = {{ " + ", ".join(str(x) for x in pcloud_off) + " };")
    out.append(f"static const unsigned char adv_pcloud_cnt[{TOTAL_STAGES * 2}] = {{ " + ", ".join(str(x) for x in pcloud_cnt) + " };")
    if not pclouds:
        out.extend([
            "const unsigned char adv_pcloud_xl[1] = { 0 };",
            "const unsigned char adv_pcloud_xh[1] = { 0 };",
            "const unsigned char adv_pcloud_y[1] = { 0 };",
            "const unsigned char adv_pcloud_kind[1] = { 0 };",
        ])
    else:
        out.append(f"const unsigned char adv_pcloud_xl[{len(pclouds)}] = {{ " + ", ".join(str(c[0] & 0xFF) for c in pclouds) + " };")
        out.append(f"const unsigned char adv_pcloud_xh[{len(pclouds)}] = {{ " + ", ".join(str((c[0] >> 8) & 1) for c in pclouds) + " };")
        out.append(f"const unsigned char adv_pcloud_y[{len(pclouds)}] = {{ " + ", ".join(str(c[1]) for c in pclouds) + " };")
        out.append(f"const unsigned char adv_pcloud_kind[{len(pclouds)}] = {{ " + ", ".join(str(c[2]) for c in pclouds) + " };")
    out.extend([
        "#endif",
        "",
    ])
    with open(OUT_OVERRIDES, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


def main():
    stages, gen_objs = all_stages()
    z0_map = all_zone0([extract_fingerprint(st) for st in gen_objs])
    ov_map = {}

    # Apply any hand-edited JSON overrides saved by the web Level Editor in adventure/stage_<N>_z<0|1>.json
    for sidx in range(len(stages)):
        ov = _load_adv_override(sidx, 1)
        if ov:
            ov_map[(sidx, 1)] = ov
        if ov and isinstance(ov.get("rows"), list):
            name, cols, chk_xy, _rows, bcol = stages[sidx]
            ov_rows = ov["rows"]
            ov_cols = len(ov_rows[0])
            ov_chk = tuple(ov["checkpoint"]) if isinstance(ov.get("checkpoint"), list) else chk_xy
            ov_bcol = int(ov.get("boss_col", bcol))
            stages[sidx] = (name, ov_cols, ov_chk, ov_rows, ov_bcol)
            if sidx < len(gen_objs):
                if isinstance(ov.get("checkpoint2"), list):
                    gen_objs[sidx].checkpoint2 = tuple(ov["checkpoint2"])
                if isinstance(ov.get("adv_enemies"), list):
                    gen_objs[sidx].enemies = [
                        SimpleNamespace(
                            kind=int(e["kind"]), x=int(e["x"]), y=int(e["y"]),
                            vx=int(e.get("vx", 0)), minx=int(e.get("minx", 0)),
                            maxx=int(e.get("maxx", 0)), tmr=int(e.get("tmr", 0)),
                        )
                        for e in ov["adv_enemies"]
                    ]
                if isinstance(ov.get("adv_hazards"), list):
                    gen_objs[sidx].hazards = [
                        SimpleNamespace(
                            kind=int(h["kind"]), x=int(h["x"]), y=int(h["y"]),
                            vx=int(h.get("vx", 0)), minx=int(h.get("minx", 0)),
                            maxx=int(h.get("maxx", 0)), phase=int(h.get("phase", h.get("maxx", 0))),
                            tmr=int(h.get("tmr", 0)),
                        )
                        for h in ov["adv_hazards"]
                    ]
                if isinstance(ov.get("adv_pickups"), list):
                    gen_objs[sidx].pickups = [
                        SimpleNamespace(kind=int(p["kind"]), x=int(p["x"]), y=int(p["y"]))
                        for p in ov["adv_pickups"]
                    ]
            print(f"[override] Applied adventure/stage_{sidx + 1}_z1.json ({ov_cols}x{len(ov_rows)})")
    for sidx, (zname, zst) in list(z0_map.items()):
        ov = _load_adv_override(sidx, 0)
        if ov:
            ov_map[(sidx, 0)] = ov
        if ov and isinstance(ov.get("rows"), list):
            zst.rows = ov["rows"]
            zst.cols = len(zst.rows[0])
            if isinstance(ov.get("checkpoint"), list):
                zst.checkpoint = tuple(ov["checkpoint"])
            if isinstance(ov.get("checkpoint2"), list):
                zst.checkpoint2 = tuple(ov["checkpoint2"])
            if isinstance(ov.get("adv_enemies"), list):
                zst.enemies = [
                    SimpleNamespace(
                        kind=int(e["kind"]), x=int(e["x"]), y=int(e["y"]),
                        vx=int(e.get("vx", 0)), minx=int(e.get("minx", 0)),
                        maxx=int(e.get("maxx", 0)), tmr=int(e.get("tmr", 0)),
                    )
                    for e in ov["adv_enemies"]
                ]
            if isinstance(ov.get("adv_hazards"), list):
                zst.hazards = [
                    SimpleNamespace(
                        kind=int(h["kind"]), x=int(h["x"]), y=int(h["y"]),
                        vx=int(h.get("vx", 0)), minx=int(h.get("minx", 0)),
                        maxx=int(h.get("maxx", 0)), phase=int(h.get("phase", h.get("maxx", 0))),
                        tmr=int(h.get("tmr", 0)),
                    )
                    for h in ov["adv_hazards"]
                ]
            if isinstance(ov.get("adv_pickups"), list):
                zst.pickups = [
                    SimpleNamespace(kind=int(p["kind"]), x=int(p["x"]), y=int(p["y"]))
                    for p in ov["adv_pickups"]
                ]
            print(f"[override] Applied adventure/stage_{sidx + 1}_z0.json ({zst.cols}x{len(zst.rows)})")

    # Introduce Running Ninjas (EN_NINJA = 4) starting from Stage 2 onward:
    # Stage 2 (Z0 & Z1) places them via adventure/stage_2_z*.json; for procedural flat stages
    # Stage 3+ without a hand override, promote up to 2 non-leading EN_SLIME slots to EN_NINJA.
    def _promote_ninjas(enemies, max_count=2):
        promoted = 0
        for idx, e in enumerate(enemies):
            if idx == 0 or promoted >= max_count:
                continue
            if int(e.kind) == 1 and int(e.x) >= 200:
                enemies[idx] = SimpleNamespace(
                    kind=4, x=int(e.x), y=int(e.y), vx=-1, minx=0, maxx=int(e.y), tmr=18
                )
                promoted += 1

    for sidx in range(2, len(gen_objs)):
        if (sidx, 1) not in ov_map and len(stages[sidx][3]) <= 26:
            _promote_ninjas(gen_objs[sidx].enemies, 2)
    for sidx, (_zname, zst) in z0_map.items():
        if sidx >= 2 and (sidx, 0) not in ov_map and len(zst.rows) <= 26:
            _promote_ninjas(zst.enemies, 2)

    _emit_adv_overrides(ov_map, stages, z0_map)

    # 1. BANK4: Zone 1 RLE + Zone 1 metadata & entity tables (src/adv_rle.c)
    rle_lines = [
        "/* Auto-generated by tools/compile_adventure.py — Zone 1 RLE + tables in BANK4. */",
        "#include \"game.h\"",
        "",
    ]
    for name, cols, chk_xy, rows, _boss_col in stages:
        enc = rle_encode(rows, cols, len(rows))
        rle_lines.append(f"const unsigned char {name}_rle[{len(enc)}] = {{")
        for off in range(0, len(enc), 16):
            chunk = ", ".join(f"0x{b:02X}" for b in enc[off:off + 16])
            rle_lines.append(f"    {chunk},")
        rle_lines.append("};")
        rle_lines.append("")
        print(f"{name}: {len(rows) * cols} -> {len(enc)} bytes RLE (cols={cols} rows={len(rows)} chk={chk_xy})")

    assert len(stages) == TOTAL_STAGES
    nrows = [len(s[3]) for s in stages]
    chk1_list = [s[2] for s in stages]
    chk2_list = [st.checkpoint2 for st in gen_objs] + [(0, 0)]
    boss_col = [s[4] for s in stages]
    rle_lines.append(f"const unsigned char adv_b4_cols[{TOTAL_STAGES}] = {{ " + ", ".join(str(s[1]) for s in stages) + " };")
    rle_lines.append(f"const unsigned char adv_b4_rows[{TOTAL_STAGES}] = {{ " + ", ".join(str(n) for n in nrows) + " };")
    rle_lines.append(f"const unsigned char adv_b4_boss_col[{TOTAL_STAGES}] = {{ " + ", ".join(str(b) for b in boss_col) + " };")
    rle_lines.append(f"const unsigned int  adv_b4_chk_x[{TOTAL_STAGES}] = {{ " + ", ".join(str(c[0]) for c in chk1_list) + " };")
    rle_lines.append(f"const unsigned int  adv_b4_chk_y[{TOTAL_STAGES}] = {{ " + ", ".join(str(c[1]) for c in chk1_list) + " };")
    rle_lines.append(f"const unsigned int  adv_b4_chk2_x[{TOTAL_STAGES}] = {{ " + ", ".join(str(c[0]) for c in chk2_list) + " };")
    rle_lines.append(f"const unsigned int  adv_b4_chk2_y[{TOTAL_STAGES}] = {{ " + ", ".join(str(c[1]) for c in chk2_list) + " };")
    rle_lines.append("")
    _emit_entity_tables(rle_lines, "adv_b4", gen_objs, proof_stage=PROOF_STAGE)
    rle_lines.append(f"const AdvEnDef * const adv_b4_en[{TOTAL_STAGES}] = {{ " + ", ".join(f"adv_b4_en_data[{i}]" for i in range(TOTAL_STAGES)) + " };")
    rle_lines.append(f"const AdvEnDef * const adv_b4_haz[{TOTAL_STAGES}] = {{ " + ", ".join(f"adv_b4_haz_data[{i}]" for i in range(TOTAL_STAGES)) + " };")
    rle_lines.append(f"const AdvPupDef * const adv_b4_pup[{TOTAL_STAGES}] = {{ " + ", ".join(f"adv_b4_pup_data[{i}]" for i in range(TOTAL_STAGES)) + " };")
    with open(OUT_RLE, "w") as f:
        f.write("\n".join(rle_lines) + "\n")

    # 2. BANK6: Zone 0 RLE + tables + decoder (src/adv_zone0_b6.c)
    z0_indices = sorted(z0_map.keys())
    z0_objs = [z0_map[idx][1] for idx in z0_indices]
    z0_lines = [
        "/* Auto-generated by tools/compile_adventure.py — Zone 0 RLE + decoder in BANK6. */",
        "#include \"game.h\"",
        "",
        "static const unsigned char z0_biome_top[ADV_STAGE_COUNT] = {",
        "    TILE_STONE_TOP, TILE_CASTLE_TOP, TILE_CASTLE_TOP, TILE_SAND_TOP,",
        "    TILE_SNOW_TOP, TILE_STONE_TOP, TILE_CASTLE_TOP, TILE_SAND_TOP,",
        "    TILE_CASTLE_TOP, TILE_SAND_TOP, TILE_SNOW_TOP, TILE_STONE_TOP",
        "};",
        "static const unsigned char z0_biome_fill[ADV_STAGE_COUNT] = {",
        "    TILE_STONE, TILE_CASTLE_FILL, TILE_CASTLE_FILL, TILE_SAND_FILL,",
        "    TILE_SNOW_FILL, TILE_STONE, TILE_CASTLE_FILL, TILE_SAND_FILL,",
        "    TILE_CASTLE_FILL, TILE_SAND_FILL, TILE_SNOW_FILL, TILE_STONE",
        "};",
        "static const unsigned char z0_icicle[ADV_STAGE_COUNT] = { 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0 };",
        "static const unsigned char z0_cactus[ADV_STAGE_COUNT] = { 0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0 };",
        "",
        "static unsigned char z0_char_to_tile(unsigned char stage, char ch) {",
        "    switch (ch) {",
        "        case '#': return z0_biome_top[stage];",
        "        case '%': return z0_biome_fill[stage];",
        "        case '=': return TILE_WOOD;",
        "        case '|': return TILE_PILLAR;",
        "        case '*': return TILE_CRACKED;",
        "        case '-': return TILE_BRIDGE;",
        "        case '^': return TILE_SPIKE_UP;",
        "        case 'v': return z0_icicle[stage] ? TILE_ICICLE_DN : TILE_SPIKE_DN;",
        "        case 'O': return TILE_PORTAL;",
        "        case 'L': return TILE_LANTERN;",
        "        case 'B': return z0_cactus[stage] ? TILE_CACTUS : TILE_BAMBOO;",
        "        case 'F': return z0_cactus[stage] ? TILE_CACTUS : TILE_BAMBOO_LF;",
        "        case 'W': return TILE_SHOJI;",
        "        case 'T': return TILE_TORII_L;",
        "        case 'M': return TILE_TORII_M;",
        "        case 'R': return TILE_TORII_R;",
        "        case 'P': return TILE_TORII_P;",
        "        case '/': return TILE_ROOF_L;",
        "        case '\\\\':return TILE_ROOF_R;",
        "        case 'A': return TILE_MOUNT;",
        "        default:  return TILE_EMPTY;",
        "    }",
        "}",
        "static unsigned char z0_tile_pal(unsigned char t) {",
        "    if (t == TILE_STONE_TOP || t == TILE_STONE || (t >= TILE_CRACKED && t <= TILE_SAND_FILL) ||",
        "        t == TILE_BAMBOO || t == TILE_BAMBOO_LF || t == TILE_MOUNT) return 1;",
        "    if ((t >= TILE_SPIKE_UP && t <= TILE_PORTAL) || t == TILE_ICICLE_DN) return 2;",
        "    if (t == TILE_STAR_FULL || t == TILE_AMMO_FULL || t == TILE_HEART_FULL) return 3;",
        "    return 0;",
        "}",
        "",
    ]
    for sidx in z0_indices:
        zname, zst = z0_map[sidx]
        enc = rle_encode(zst.rows, zst.cols, len(zst.rows))
        z0_lines.append(f"static const unsigned char {zname}_rle[{len(enc)}] = {{")
        for off in range(0, len(enc), 16):
            chunk = ", ".join(f"0x{b:02X}" for b in enc[off:off + 16])
            z0_lines.append(f"    {chunk},")
        z0_lines.append("};")
        z0_lines.append("")
        print(f"{zname}: {len(zst.rows) * zst.cols} -> {len(enc)} bytes RLE (cols={zst.cols} rows={len(zst.rows)} chk1={zst.checkpoint} chk2={zst.checkpoint2})")

    nz = len(z0_objs)
    z0_lines.append(f"static const unsigned char * const z0_rle_tbl[{nz}] = {{ " + ", ".join(f"{z0_map[i][0]}_rle" for i in z0_indices) + " };")
    z0_lines.append(f"static const unsigned char z0_cols[{nz}] = {{ " + ", ".join(str(st.cols) for st in z0_objs) + " };")
    z0_lines.append(f"static const unsigned char z0_rows[{nz}] = {{ " + ", ".join(str(len(st.rows)) for st in z0_objs) + " };")
    z0_lines.append(f"static const unsigned int  z0_chk_x[{nz}] = {{ " + ", ".join(str(st.checkpoint[0]) for st in z0_objs) + " };")
    z0_lines.append(f"static const unsigned int  z0_chk_y[{nz}] = {{ " + ", ".join(str(st.checkpoint[1]) for st in z0_objs) + " };")
    z0_lines.append(f"static const unsigned int  z0_chk2_x[{nz}] = {{ " + ", ".join(str(st.checkpoint2[0]) for st in z0_objs) + " };")
    z0_lines.append(f"static const unsigned int  z0_chk2_y[{nz}] = {{ " + ", ".join(str(st.checkpoint2[1]) for st in z0_objs) + " };")
    z0_lines.append("")
    _emit_entity_tables(z0_lines, "adv_z0", z0_objs, proof_stage=None)
    z0_lines.extend([
        "void adv_decode_zone0_b6(unsigned char stage) {",
        "    unsigned char zi = (unsigned char)(stage - 1);",
        "    const unsigned char *rle;",
        "    const AdvEnDef *ets;",
        "    const AdvPupDef *pus;",
        "    unsigned char ncols, nrows, r, c, t, cnt, p2, sr, sh, tall, stride;",
        "    unsigned int aidx, row_off, row_step;",
        "    unsigned char *dst;",
        "    if (zi >= " + str(nz) + ") zi = 0;",
        "    ncols = z0_cols[zi];",
        "    nrows = z0_rows[zi];",
        "    adv.cols = ncols;",
        "    adv.rows = nrows;",
        "    adv.boss_col = 0;",
        "    adv.has_portal = 1;",
        "    adv.chk_x = z0_chk_x[zi];",
        "    adv.chk_y = z0_chk_y[zi];",
        "    adv.chk2_x = z0_chk2_x[zi];",
        "    adv.chk2_y = z0_chk2_y[zi];",
        "    ets = adv_z0_en_data[zi];",
        "    for (c = 0; c < MAX_ADV_ENEMIES; c++) {",
        "        const AdvEnDef *e = &ets[c];",
        "        adv.en_type[c] = e->type;",
        "        adv.en_x[c] = e->x; adv.en_y[c] = e->y;",
        "        adv.en_vx[c] = e->vx;",
        "        adv.en_vy[c] = (e->type == EN_NINJA) ? 0 : ((e->type == EN_BAT && e->vx == 0 && e->tmr) ? -1 : 1);",
        "        adv.en_hp[c] = 1;",
        "        adv.en_minx[c] = e->minx; adv.en_maxx[c] = e->maxx;",
        "        adv.en_tmr[c] = e->tmr;",
        "    }",
        "    ets = adv_z0_haz_data[zi];",
        "    for (c = 0; c < MAX_ADV_HAZARDS; c++) {",
        "        const AdvEnDef *hz = &ets[c];",
        "        adv.ah_active[c] = hz->type;",
        "        adv.ah_x[c] = (hz->type == HZ_FIREBAR) ? 0 : hz->x;",
        "        adv.ah_y[c] = hz->y; adv.ah_vx[c] = hz->vx;",
        "        adv.ah_minx[c] = hz->minx; adv.ah_maxx[c] = hz->maxx;",
        "    }",
        "    pus = adv_z0_pup_data[zi];",
        "    for (c = 0; c < MAX_ADV_PUPS; c++) {",
        "        const AdvPupDef *pu = &pus[c];",
        "        adv.ap_type[c] = pu->type; adv.ap_x[c] = pu->x; adv.ap_y[c] = pu->y;",
        "    }",
        "    rle = z0_rle_tbl[zi];",
        "    tall = (nrows > 26);",
        "    stride = tall ? ((ncols > 64) ? 7 : 6) : 8;",
        "    row_off = 0;",
        "    row_step = 1U << stride;",
        "    dst = arena_map;",
        "    r = 0; c = 0;",
        "    while (*rle) {",
        "        cnt = *rle++;",
        "        t = z0_char_to_tile(stage, (char)(*rle++));",
        "        p2 = (t != TILE_EMPTY) ? z0_tile_pal(t) : 0;",
        "        while (cnt-- && r < nrows) {",
        "            *dst++ = t;",
        "            if (p2 != 0) {",
        "                if (tall) {",
        "                    sr = (unsigned char)((r + ARENA_ROW_OFF) % 30);",
        "                    sh = (unsigned char)(((sr & 2) << 1) | (c & 2));",
        "                    if (ncols > 64) aidx = (((unsigned int)(sr >> 2) & 7) << 6) | (c >> 2);",
        "                    else aidx = (((unsigned int)(sr >> 2) & 7) << 3) | ((c & 31) >> 2) | ((c & 32) ? 64 : 0);",
        "                } else {",
        "                    sr = r + ARENA_ROW_OFF;",
        "                    sh = (unsigned char)(((sr & 2) << 1) | (c & 2));",
        "                    aidx = (((unsigned int)sr >> 2) << 6) | (c >> 2);",
        "                }",
        "                adv_attrs[aidx] = (unsigned char)((adv_attrs[aidx] & ~(3 << sh)) | (p2 << sh));",
        "            }",
        "            c++;",
        "            if (c == ncols) { c = 0; r++; row_off += row_step; dst = arena_map + row_off; }",
        "        }",
        "    }",
        "}",
    ])
    with open(OUT_ZONE0, "w") as f:
        f.write("\n".join(z0_lines) + "\n")

    # 3. Tiny header for BANK2 + check_adv_offsets.py (src/adventure_levels.h)
    has_z0 = [1 if i in z0_map else 0 for i in range(TOTAL_STAGES)]
    lines = [
        "/* Auto-generated by tools/compile_adventure.py — stage width & zone index (RODATA2). */",
        "#ifndef ADVENTURE_LEVELS_H",
        "#define ADVENTURE_LEVELS_H",
        "",
        f"static const unsigned char adv_stage_cols[{TOTAL_STAGES}] = {{ " + ", ".join(str(s[1]) for s in stages) + " };",
        f"static const unsigned char adv_has_zone0[{TOTAL_STAGES}] = {{ " + ", ".join(str(x) for x in has_z0) + " };",
        "",
        "#endif /* ADVENTURE_LEVELS_H */",
    ]
    with open(OUT_H, "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
