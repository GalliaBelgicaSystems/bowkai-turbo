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
OUT_RLE_HI = os.path.join(REPO_ROOT, "src", "adv_rle_hi_b9.c")
OUT_ZONE0 = os.path.join(REPO_ROOT, "src", "adv_zone0_b6.c")
OUT_ZONE0_HI = os.path.join(REPO_ROOT, "src", "adv_zone0_hi_b6.c")
OUT_OVERRIDES = os.path.join(REPO_ROOT, "src", "adv_overrides.h")

_AC_DIR = os.path.join(REPO_ROOT, "tools", "arena_compiler")
if _AC_DIR not in sys.path:
    sys.path.insert(0, _AC_DIR)
from tiles import SKY_BY_ID, THEME_BY_ID, get_stamp_def, get_theme_breakable_bounds, get_theme_role_bounds
from adventure_io import (
    STAGE_META as ADV_STAGE_META,
    get_default_theme,
    resolve_adventure_render_config,
    should_auto_scenery,
    should_auto_skin_custom,
)

from tools.adv_gen.challenges import HZ_FIREBAR, PUP_CRYSTAL, PUP_HEART
from tools.adv_gen.common import BOSS_CHAMBERS, MAX_ENEMIES, MAX_HAZARDS, MAX_PICKUPS
from tools.adv_gen.fingerprint import extract_fingerprint
from tools.adv_gen.physics import COL_ONEWAY, COL_SOLID, COL_SPIKE, TileGrid
from tools.adv_gen.v4 import generate_flat_world, generate_tall_world
from tools.adv_gen.validator import validate_level

# Campaign ramp: Stage 1 uses hand-authored JSON override; Stages 2-3 are easy procedural
# onboarding stages (Stage 2: crumbling platforms only; Stage 3: crumbling platforms + springs);
# Stages 4-12 escalate into longer flat gauntlets (252x26 per zone = 504 cols) and truly tall+wide
# 2D worlds (128x52 = 4x2.2 screens and 96x68 = 3x3 screens per zone) packed with SMB/Celeste tech.
TOTAL_STAGES = 12
# (name, seed, stage_idx, cols, rows, boss_chamber_idx, layout, recipe)
# Zone 1 (Boss Area) presets: ALL 12 stages (0..11)
GENERATED_PRESETS = [
    ("adv_stage_0",  101,  0, 248, 26, 0, "flat", "bamboo_grove"),   # 1: Tengu Sakura Vale (hand override)
    ("adv_stage_1",  112,  1, 232, 26, 1, "flat", "citadel"),        # 2: Oni Bamboo Hills (easy procedural: crumble only)
    ("adv_stage_2",  202,  2, 232, 26, 2, "flat", "valley"),         # 3: Tsuchigumo Shrine (easy procedural: crumble + springs)
    ("adv_stage_3",  1301,  3, 128, 52, 3, "tall", "spire_tower"),    # 4: Ice Biome I (2-floor spacious structured fortress)
    ("adv_stage_4",  1402,  4,  96, 68, 4, "tall", "market"),         # 5: Ice Biome II (3-floor spacious Frost Temple!)
    ("adv_stage_5",  1503,  5,  96, 68, 5, "tall", "sky_shrine"),     # 6: Ice Biome III (3-floor spacious Sky Citadel!)
    ("adv_stage_6",  604,  6, 252, 26, 6, "flat", "lair"),           # 7: Tiger Lair (SMB spiked caverns & wall-bounce)
    ("adv_stage_7",  705,  7, 252, 26, 7, "flat", "keep"),           # 8: Crimson Keep (full SMB/Celeste flat gauntlet)
    ("adv_stage_8",  806,  8,  96, 68, 6, "tall", "pagoda"),         # 9: Iron Pagoda (3x3-screen tall+wide!)
    ("adv_stage_9",  907,  9,  96, 68, 4, "tall", "depths_plunge"),  # 10: Ember Dunes (3x3-screen tall+wide!)
    ("adv_stage_10", 108, 10,  96, 68, 7, "tall", "twin_palace"),    # 11: Winter Palace (3x3-screen Ice Celeste!)
    ("adv_stage_11", 119, 11,  96, 68, 5, "tall", "celeste_summit"), # 12: Sky Ascent (3x3-screen Celeste Summit Finale!)
]

# Zone 0 (Pre-Boss Portal Area) presets for stages 1..11 (ALL 11 stages after Stage 1!)
# Every flat stage reaches 504 cols total; every tall stage chains 128x52 Z0 -> 96x68/128x52 Z1!
ZONE0_PRESETS = [
    ("adv_z0_stage_1",  5112,  1, 232, 26, 1, "flat", "bamboo_crumble_z0"),
    ("adv_z0_stage_2",  5202,  2, 232, 26, 2, "flat", "shrine_spring_z0"),
    ("adv_z0_stage_3",  6301,  3, 128, 52, 3, "tall", "spire_approach"),
    ("adv_z0_stage_4",  6402,  4,  96, 68, 4, "tall", "frost_outer"),
    ("adv_z0_stage_5",  6503,  5,  96, 68, 5, "tall", "sky_approach"),
    ("adv_z0_stage_6",  5604,  6, 128, 52, 6, "tall", "lair_outer"),
    ("adv_z0_stage_7",  5705,  7, 128, 52, 7, "tall", "keep_outer"),
    ("adv_z0_stage_8",  5806,  8, 128, 52, 6, "tall", "pagoda_outer"),
    ("adv_z0_stage_9",  5907,  9, 128, 52, 4, "tall", "ember_approach"),
    ("adv_z0_stage_10", 5108, 10, 128, 52, 7, "tall", "winter_approach"),
    ("adv_z0_stage_11", 5119, 11, 128, 52, 5, "tall", "summit_approach"),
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
                plan=recipe, total_stages=TOTAL_STAGES,
                need_firebar=(sidx in (8, 10, 11)), history=history,
                boss_chamber_idx=bc_idx,
            )
            assert len(st.rows) == total_rows and st.cols == total_cols and (
                (st.cols <= 64 and len(st.rows) <= 96)
                or (st.cols <= 96 and len(st.rows) <= 68)
                or (st.cols <= 128 and len(st.rows) <= 52)
            ), f"{name} tall/wide layout must fit WRAM cap (got {len(st.rows)}x{st.cols})"
        else:
            st = generate_flat_world(
                seed=seed, stage_idx=sidx, total_cols=total_cols,
                boss_chamber_idx=bc_idx, recipe=recipe,
                total_stages=TOTAL_STAGES, history=history,
            )
            assert len(st.rows) == 26, f"{name} flat layout must be 26 rows"
        history.append(extract_fingerprint(st))
        assert st.strict_passed, f"{name} (seed={seed}) bypassed strict quality gate"
        min_en = (1 if (layout == "tall" and sidx >= 4) else (4 if layout == "tall" else (2 if sidx >= 4 else 5)))
        min_tot = 3 if layout == "tall" else 5
        assert len(st.enemies) >= min_en and (len(st.enemies) + len(st.hazards) >= min_tot), (
            f"{name} has too few enemies/hazards ({len(st.enemies)}/{len(st.hazards)})"
        )
        if sidx >= 3:
            assert len(st.hazards) >= 1, f"{name} has no hazards"
        if sidx >= 5:
            assert len(st.pickups) >= 2, f"{name} late stage ships only {len(st.pickups)} pickup(s)"
        if sidx in (10, 11):
            assert any(h.kind == HZ_FIREBAR for h in st.hazards), f"{name} late stage should showcase a firebar"
        assert any(p.kind == PUP_HEART for p in st.pickups), f"{name} missing guaranteed heart"
        grid = TileGrid(st.rows)
        for p in st.pickups:
            pc = p.x >> 3
            pr = (p.y - 24) >> 3
            assert grid.col_at_rc(pr, pc) < COL_SPIKE, f"{name} pickup {p} embedded in solid/spike"
            if p.kind != PUP_CRYSTAL:
                assert any(
                    grid.col_at_rc(pr + dr, pc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)
                ), f"{name} pickup {p} has no standable ledge below"
        res.append((name, st.cols, st.checkpoint, st.rows, st.boss_col))
        gen_objs.append(st)

    from tools.adv_gen.similarity import pairwise_report
    rep = pairwise_report(history)
    print(f"campaign similarity: n={rep['n']} min_nn={rep['min_nn']:.3f} mean_nn={rep['mean_nn']:.3f} pairs={rep['pairs']}")
    assert rep["min_nn"] >= 0.28, f"campaign too similar: min nearest-neighbor distance {rep['min_nn']:.3f} < 0.28 {rep['pairs']}"
    return res, gen_objs


def all_zone0(history=None):
    """Build Zone 0 (pre-boss portal areas) for stages 1..10."""
    z0_objs = {}
    hist = list(history) if history else []
    for name, seed, sidx, total_cols, total_rows, bc_idx, layout, recipe in ZONE0_PRESETS:
        if layout == "tall":
            st = generate_tall_world(
                seed=seed, stage_idx=sidx, cols=total_cols, rows=total_rows,
                plan=recipe, total_stages=TOTAL_STAGES,
                need_firebar=False, history=hist, portal_exit=True,
            )
        else:
            st = generate_flat_world(
                seed=seed, stage_idx=sidx, total_cols=total_cols,
                boss_chamber_idx=bc_idx, recipe=recipe,
                total_stages=TOTAL_STAGES, history=hist, portal_exit=True,
            )
        assert st.strict_passed and st.has_portal
        hist.append(extract_fingerprint(st))
        z0_objs[sidx] = (name, st)
    return z0_objs


MAX_ROM_ENEMIES = 32
MAX_ROM_HAZARDS = 32
MAX_ROM_PICKUPS = 16


def _emit_entity_tables(lines, prefix, objs, proof_stage=None, export=False):
    en_names = {0: "0", 1: "EN_SLIME", 2: "EN_BAT", 3: "EN_ARCHER", 4: "EN_NINJA", 5: "EN_RAIJIN", 6: "EN_SKEL", 7: "EN_ONI", 8: "EN_SPIDER"}
    pup_names = {
        0: "PUP_NONE", 1: "PUP_SHIELD", 2: "PUP_WINGS",
        3: "PUP_BOMB", 4: "PUP_DRILL", 5: "PUP_BOLT", 6: "PUP_RICOCHET",
        9: "PUP_HEART", 10: "PUP_CRYSTAL",
    }
    qual = "" if export else "static "
    all_en, en_offs, en_cnts = [], [], []
    all_hz, hz_offs, hz_cnts = [], [], []
    all_pu, pu_offs, pu_cnts = [], [], []

    for st in objs:
        en_offs.append(len(all_en))
        es = [e for e in st.enemies if int(e.kind) != 0][:MAX_ROM_ENEMIES]
        en_cnts.append(len(es))
        for e in es:
            all_en.append(f"    {{ {en_names[e.kind]}, {e.x}, {e.y}, {e.vx}, {e.minx}, {e.maxx}, {e.tmr} }},")

        hz_offs.append(len(all_hz))
        hs = [h for h in st.hazards if int(h.kind) != 0][:MAX_ROM_HAZARDS]
        hz_cnts.append(len(hs))
        for h in hs:
            if h.kind == HZ_FIREBAR:
                all_hz.append(f"    {{ {h.kind}, {h.x}, {h.y}, {h.vx}, {h.minx}, {h.phase}, 0 }},")
            else:
                htmr = int(getattr(h, "tmr", 0)) & 0xFF
                all_hz.append(f"    {{ {h.kind}, {h.x}, {h.y}, {h.vx}, {h.minx}, {h.maxx}, {htmr} }},")

        pu_offs.append(len(all_pu))
        ps = [p for p in st.pickups if int(p.kind) != 0][:MAX_ROM_PICKUPS]
        pu_cnts.append(len(ps))
        for p in ps:
            all_pu.append(f"    {{ {pup_names[p.kind]}, {p.x}, {p.y} }},")

    if proof_stage is not None:
        en_offs.append(len(all_en))
        es = [e for e in proof_stage["enemies"] if int(e[0]) != 0][:MAX_ROM_ENEMIES]
        en_cnts.append(len(es))
        for e in es:
            all_en.append(f"    {{ {en_names[e[0]]}, {e[1]}, {e[2]}, {e[3]}, {e[4]}, {e[5]}, {e[6]} }},")

        hz_offs.append(len(all_hz))
        hs = [h for h in proof_stage["hazards"] if int(h[0]) != 0][:MAX_ROM_HAZARDS]
        hz_cnts.append(len(hs))
        for h in hs:
            all_hz.append(f"    {{ {h[0]}, {h[1]}, {h[2]}, {h[3]}, {h[4]}, {h[5]}, 0 }},")

        pu_offs.append(len(all_pu))
        ps = [p for p in proof_stage["pickups"] if int(p[0]) != 0][:MAX_ROM_PICKUPS]
        pu_cnts.append(len(ps))
        for k, x, y in ps:
            all_pu.append(f"    {{ {pup_names[k]}, {x}, {y} }},")

    if not all_en:
        all_en.append("    { 0, 0, 240, 0, 0, 0, 0 },")
    if not all_hz:
        all_hz.append("    { 0, 0, 240, 0, 0, 0, 0 },")
    if not all_pu:
        all_pu.append("    { PUP_NONE, 0, 240 },")

    n = len(en_offs)
    lines.append(f"static const AdvEnDef {prefix}_en_pool[{len(all_en)}] = {{")
    lines.extend(all_en)
    lines.append("};")
    lines.append(f"{qual}const AdvEnDef * const {prefix}_en[{n}] = {{ " + ", ".join(f"&{prefix}_en_pool[{o if c else 0}]" for o, c in zip(en_offs, en_cnts)) + " };")
    lines.append(f"{qual}const unsigned char {prefix}_en_cnt[{n}] = {{ " + ", ".join(str(c) for c in en_cnts) + " };")
    lines.append("")

    lines.append(f"static const AdvEnDef {prefix}_haz_pool[{len(all_hz)}] = {{")
    lines.extend(all_hz)
    lines.append("};")
    lines.append(f"{qual}const AdvEnDef * const {prefix}_haz[{n}] = {{ " + ", ".join(f"&{prefix}_haz_pool[{o if c else 0}]" for o, c in zip(hz_offs, hz_cnts)) + " };")
    lines.append(f"{qual}const unsigned char {prefix}_haz_cnt[{n}] = {{ " + ", ".join(str(c) for c in hz_cnts) + " };")
    lines.append("")

    lines.append(f"static const AdvPupDef {prefix}_pup_pool[{len(all_pu)}] = {{")
    lines.extend(all_pu)
    lines.append("};")
    lines.append(f"{qual}const AdvPupDef * const {prefix}_pup[{n}] = {{ " + ", ".join(f"&{prefix}_pup_pool[{o if c else 0}]" for o, c in zip(pu_offs, pu_cnts)) + " };")
    lines.append(f"{qual}const unsigned char {prefix}_pup_cnt[{n}] = {{ " + ", ".join(str(c) for c in pu_cnts) + " };")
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
    work = [list(r) for r in grid]
    stream = []

    # Pass 0: Greedy 2D tiled 2x2 rectangle compression [0x80, x0, y0, fl, w_pairs, h_rows, t00, t01, t10, t11]
    # Saves ~10x bytes on repeated 2x2 solid/brick/ice/lake structures (ground_2, brick_wall, ice blocks, etc.)!
    for cy in range(nrows - 1):
        cx = 0
        while cx + 1 < ncols:
            c00 = work[cy][cx]
            c01 = work[cy][cx + 1]
            c10 = work[cy + 1][cx]
            c11 = work[cy + 1][cx + 1]
            if c00 is None or c01 is None or c10 is None or c11 is None:
                cx += 1
                continue
            fl = c00[1]
            if c01[1] != fl or c10[1] != fl or c11[1] != fl:
                cx += 1
                continue
            t00, t01, t10, t11 = c00[0], c01[0], c10[0], c11[0]
            # Extend width in 2-col pairs across rows cy and cy+1
            wp = 1
            while cx + (wp + 1) * 2 <= ncols and wp < 127:
                a0 = work[cy][cx + wp * 2]
                a1 = work[cy][cx + wp * 2 + 1]
                b0 = work[cy + 1][cx + wp * 2]
                b1 = work[cy + 1][cx + wp * 2 + 1]
                if (a0 == (t00, fl) and a1 == (t01, fl) and
                        b0 == (t10, fl) and b1 == (t11, fl)):
                    wp += 1
                else:
                    break
            # Extend height row-by-row matching alternating (t00,t01) / (t10,t11)
            hr = 2
            while cy + hr < nrows and hr < 127:
                et0, et1 = (t10, t11) if (hr & 1) else (t00, t01)
                ok = True
                for k in range(wp):
                    if (work[cy + hr][cx + k * 2] != (et0, fl) or
                            work[cy + hr][cx + k * 2 + 1] != (et1, fl)):
                        ok = False
                        break
                if not ok:
                    break
                hr += 1
            # Emit 2D rect (10 bytes) whenever it strictly beats per-row 1D encoding (~6 bytes/row)
            if (wp == 1 and hr >= 3) or (wp >= 2 and hr >= 2):
                stream.extend([0x80, cx, cy, fl, wp, hr, t00, t01, t10, t11])
                for dy in range(hr):
                    for dx in range(wp * 2):
                        work[cy + dy][cx + dx] = None
                cx += wp * 2
            else:
                cx += 1

    for cy in range(nrows):
        cx = 0
        row = work[cy]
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
    skin_ov = [0] * (TOTAL_STAGES * 2)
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

    def _intern_pal(palettes_4, label: str) -> int:
        pal16 = []
        for p in palettes_4:
            pal16.extend([int(p[0]), int(p[1]), int(p[2]), int(p[3])])
        match_idx = next((idx for idx, (_, p16) in enumerate(pal_tbl) if p16 == pal16), None)
        if match_idx is not None:
            return match_idx
        pal_tbl.append((label, pal16))
        return len(pal_tbl) - 1

    for sidx in range(TOTAL_STAGES):
        meta = ADV_STAGE_META[sidx] if sidx < len(ADV_STAGE_META) else {"theme": "japan", "sky": "0x21"}
        for zone in (0, 1):
            slot = sidx * 2 + zone
            ov = ov_map.get((sidx, zone))
            if not ov:
                continue

            default_theme = get_default_theme(sidx, zone)
            req_theme = ov.get("theme") or default_theme
            req_sky = ov.get("sky") or meta["sky"]
            tinfo = THEME_BY_ID.get(req_theme)
            _, resolved_bank, resolved_pals, needs_pal_ov = resolve_adventure_render_config(
                sidx, zone, req_theme, req_sky
            )
            if tinfo:
                chr0_ov[slot] = 0xFF if resolved_bank == 0 else resolved_bank
            if tinfo and tinfo.get("custom"):
                rb_ov[slot] = get_theme_role_bounds(req_theme)
                brk_lo_ov[slot], brk_hi_ov[slot] = get_theme_breakable_bounds(req_theme)

            if needs_pal_ov:
                pal_idx_ov[slot] = _intern_pal(
                    resolved_pals, f"STG {sidx + 1} Z{zone} ({req_theme}, sky={req_sky})"
                )

            if zone == 1:
                ov_rows = stages[sidx][3]
                ncols, nrows = stages[sidx][1], len(ov_rows)
            elif sidx in z0_map:
                zst = z0_map[sidx][1]
                ov_rows = zst.rows
                ncols, nrows = zst.cols, len(ov_rows)
            else:
                ov_rows = []
                ncols, nrows = 0, 0

            stamps = ov.get("bg_stamps") or []
            if should_auto_skin_custom(ov_rows, stamps, req_theme):
                skin_ov[slot] = (
                    1
                    | (2 if should_auto_scenery(ov, is_override=True) else 0)
                    | (4 if resolved_bank >= 58 else 0)
                )
                rl = _extract_torii_rleg(req_theme)
                if rl is not None:
                    torii_has[slot] = 1
                    torii_rleg = rl
            elif should_auto_scenery(ov, is_override=True):
                skin_ov[slot] |= 2
            if resolved_bank >= 58:
                skin_ov[slot] |= 8 | (16 if resolved_bank == 59 else 0)

            b_ladder = rb_ov[slot][5] if (tinfo and tinfo.get("custom")) else 0xC8
            ov_chk = ov.get("checkpoint")
            chk_tcol = (int(ov_chk[0]) // 8) if isinstance(ov_chk, list) and len(ov_chk) >= 2 and int(ov_chk[0]) > 0 else -1
            chk_trow = ((int(ov_chk[1]) - 24) // 8) if chk_tcol >= 0 else -1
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
                    if sid in ("el:clouds_02", "el:clouds_06", "el:cloud_wide", "el:cloud_compact"):
                        oy = max(24, sy0 * 8 + 23)
                        if oy < 224:
                            slot_pclouds.append(((sx0 * 8) & 511, oy & 0xFF, 0 if sid in ("el:clouds_02", "el:cloud_wide") else 1))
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
                    if sid in ("el:top_water_1", "el:top_water_3"):
                        if wtr_anim_data is None:
                            wtr_anim_data = _extract_2f_anim(req_theme, ("top_water_1", "top_water_3"), 8)
                        if wtr_anim_data is not None and 0 <= sx0 < ncols and 0 <= sy0 < nrows:
                            slot_wtrs.append((sx0 & 0xFF, sy0 & 0xFF))
                    is_bg_decor = is_custom_el and sdef.get("role") == "decor"
                    for dx, dy, tidx in sdef.get("cells") or []:
                        cx, cy = sx0 + int(dx), sy0 + int(dy)
                        if 0 <= cx < ncols and 0 <= cy < nrows:
                            ti = int(tidx) & 0xFF
                            if is_bg_decor and 0x0B <= ti <= 0x1F:
                                raise ValueError(
                                    f"Custom decor element {sid!r} in {req_theme!r} uses interactive tile 0x{ti:02X} (0x0B..0x1F); relocate to a safe decor slot!"
                                )
                            fg_bit = 0 if is_bg_decor else (0x80 if (is_custom_el and (ti >= 0x60 or ti in (0x19, 0x1A, 0x1B))) else 0)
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
                if slot_pclouds and nrows <= 26:
                    pcloud_off[slot] = len(pclouds)
                    pcloud_cnt[slot] = len(slot_pclouds)
                    pclouds.extend(slot_pclouds)
                # Fold redundant auto-skinned Ice Biome crystal fill (0x64..0x67, Pal 1) back into RLE '%'
                # so editor-painted el:ground_2 blocks use 0 RODATA12 stamp bytes while staying pixel-exact!
                if (skin_ov[slot] & 1) and req_theme == "japan_ice_biome" and ov_rows:
                    mut_rows = [list(r) for r in ov_rows]
                    folded = False
                    odd_flip = 1 if nrows > 26 else 0
                    for cy in range(nrows):
                        for cx in range(ncols):
                            cell = grid[cy][cx]
                            if cell is None:
                                continue
                            ti, fl = cell
                            if (fl & 3) == 1 and mut_rows[cy][cx] in ("#", "%"):
                                exp_fill = (0x66 if ((cy ^ odd_flip) & 1) else 0x64) + (cx & 1)
                                if ti == exp_fill:
                                    mut_rows[cy][cx] = "%"
                                    grid[cy][cx] = None
                                    folded = True
                    if folded:
                        new_rows = ["".join(r) for r in mut_rows]
                        if zone == 1:
                            s_old = stages[sidx]
                            stages[sidx] = (s_old[0], s_old[1], s_old[2], new_rows, s_old[4])
                        elif sidx in z0_map:
                            z0_map[sidx][1].rows = new_rows
                enc = _encode_cst_grid(grid, ncols, nrows)
                if len(enc) > 1:
                    cst_off[slot] = len(cst_stream)
                    cst_stream.extend(enc)

    # Stage 2 Z0/Z1 & Stage 3 Z0 (slots 2, 3, 4): Bank 58 Japan Bamboo & Cobble (japan_simple)
    # Stage 3 Z1 (slot 5): Bank 59 Japan Cobble Spider Boss (japan_simple_spider + spider_web boss backdrop)
    # Stages 4-6 (slots 6..11): Bank 51 Ice Biome (japan_ice_biome)
    # Stages 7-9 (slots 12..17): Bank 52 Hell Biome (japan_hell_biome)
    # Stages 10-12 (slots 18..23): Bank 53 Celestial Paradise Biome (japan_paradise_biome)
    for _theme_key, _slot_specs, _use_pal0 in (
        ("japan_simple",             ((1, 0, True), (1, 1, True), (2, 0, True)), True),
        ("japan_simple_spider",      ((2, 1, True),), True),
        ("japan_ice_biome",          ((3, 0, False), (3, 1, False), (4, 0, True), (4, 1, True), (5, 0, False), (5, 1, False)), False),
        ("japan_hell_biome",         ((6, 0, False), (6, 1, False), (7, 0, False), (7, 1, False), (8, 0, False), (8, 1, False)), False),
        ("japan_paradise_biome",     ((9, 0, False), (9, 1, False), (10, 0, False), (10, 1, False), (11, 0, False), (11, 1, False)), False),
    ):
        _bt = THEME_BY_ID.get(_theme_key) or THEME_BY_ID.get("japan_base_front_element")
        if _bt and _bt.get("chr0", 0) >= 48:
            _bid = _bt["id"]
            _brb = get_theme_role_bounds(_bid)
            _bblo, _bbhi = get_theme_breakable_bounds(_bid)
            _brl = _extract_torii_rleg(_bid)
            for _sidx, _z, _want_pcloud in _slot_specs:
                _sl = _sidx * 2 + _z
                if (_sidx, _z) not in ov_map and chr0_ov[_sl] == 0:
                    chr0_ov[_sl] = int(_bt["chr0"])
                    rb_ov[_sl] = list(_brb)
                    brk_lo_ov[_sl] = _bblo
                    brk_hi_ov[_sl] = _bbhi
                    skin_ov[_sl] = 3 | ((4 | 8 | (16 if int(_bt["chr0"]) == 59 else 0)) if int(_bt["chr0"]) >= 58 else 0)
                    _, _, _rpals, _rneed = resolve_adventure_render_config(_sidx, _z, _bid, None)
                    if _rneed and pal_idx_ov[_sl] == 0xFF:
                        pal_idx_ov[_sl] = _intern_pal(_rpals, f"STG {_sidx + 1} Z{_z} ({_bid})")
                    if _brl is not None:
                        torii_has[_sl] = 1
                        torii_rleg = _brl
                    if _want_pcloud and pcloud_cnt[_sl] == 0 and len(pclouds) >= 8:
                        # Share existing multi-layer clouds_02 (0.50x) + clouds_06 (0.25x) parallax slice (0 RODATA11 bytes)
                        pcloud_off[_sl] = 0
                        pcloud_cnt[_sl] = min(8, len(pclouds))
                    # Stage 3 Z1 (Tsuchigumo boss chamber): preserve spider_web_* backdrop stamps in cols 202..229
                    if _sidx == 2 and _z == 1 and cst_off[_sl] == 0:
                        _ncols, _nrows = stages[_sidx][1], len(stages[_sidx][3])
                        _sgrid = [[None] * _ncols for _ in range(_nrows)]
                        for _wrow, _wy in ((0, 1), (1, 8), (2, 14)):
                            for _wcol, _wx in ((0, 202), (1, 209), (2, 216), (3, 223)):
                                _sdef = get_stamp_def(f"el:spider_web_r{_wrow}c{_wcol}", _bid)
                                if not _sdef:
                                    continue
                                for _dx, _dy, _tid in _sdef.get("cells", []):
                                    _gx, _gy = _wx + int(_dx), _wy + int(_dy)
                                    if 0 <= _gx < _ncols and 0 <= _gy < _nrows:
                                        _sgrid[_gy][_gx] = (int(_tid) & 0xFF, 0)
                        _senc = _encode_cst_grid(_sgrid, _ncols, _nrows)
                        if len(_senc) > 1:
                            cst_off[_sl] = len(cst_stream)
                            cst_stream.extend(_senc)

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
        f"static const unsigned char adv_skin_ov[{TOTAL_STAGES * 2}] = {{ " + ", ".join(str(x) for x in skin_ov) + " };",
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


def _resolve_spawn(rows, ov=None):
    """Return (col, row) player spawn matching the Level Editor (spawns[0] or bottom-up col-3 scan)."""
    if ov and isinstance(ov.get("spawns"), list) and len(ov["spawns"]) > 0:
        sp = ov["spawns"][0]
        if isinstance(sp, dict) and "x" in sp and "y" in sp:
            return (max(1, min(250, int(sp["x"]))), max(0, min(250, int(sp["y"]))))
    nr = len(rows)
    sc = 3
    for r in range(nr - 1, 2, -1):
        if rows[r][sc] in ("#", "%", "=", "|") and rows[r - 1][sc] == ".":
            return (sc, max(1, r - 2))
    return (0, 0)


def main():
    stages, gen_objs = all_stages()
    z0_map = all_zone0([extract_fingerprint(st) for st in gen_objs[3:]])
    # Full pairwise zone-by-zone similarity check across ALL 18 procedural zones (Stages 4..12 Z0 & Z1)
    from tools.adv_gen.similarity import pairwise_report
    all_proc_labels, all_proc_fps = [], []
    for _si in range(3, TOTAL_STAGES):
        _zst = z0_map[_si][1]
        all_proc_labels.append(f"S{_si + 1:02d}_Z0")
        all_proc_fps.append(extract_fingerprint(_zst))
        all_proc_labels.append(f"S{_si + 1:02d}_Z1")
        all_proc_fps.append(extract_fingerprint(gen_objs[_si]))
    rep18 = pairwise_report(all_proc_fps)
    top_named = [(d, all_proc_labels[i], all_proc_labels[j]) for d, i, j in rep18["pairs"][:6]]
    print(f"all-zones similarity: n={rep18['n']} min_nn={rep18['min_nn']:.3f} mean_nn={rep18['mean_nn']:.3f} closest={top_named}")
    assert rep18["min_nn"] >= 0.40, (
        f"all-zones too similar: min_nn={rep18['min_nn']:.3f} < 0.40 closest={top_named}"
    )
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
            # Honor explicit checkpoint/checkpoint2 from Zone 0 JSON override if placed, else (0, 0)
            ov_z0_c1 = ov.get("checkpoint")
            ov_z0_c2 = ov.get("checkpoint2")
            zst.checkpoint = (int(ov_z0_c1[0]), int(ov_z0_c1[1])) if isinstance(ov_z0_c1, list) and len(ov_z0_c1) >= 2 and int(ov_z0_c1[0]) > 0 else (0, 0)
            zst.checkpoint2 = (int(ov_z0_c2[0]), int(ov_z0_c2[1])) if isinstance(ov_z0_c2, list) and len(ov_z0_c2) >= 2 and int(ov_z0_c2[0]) > 0 else (0, 0)
            zst.checkpoint3 = (0, 0)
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

    # Stages 7..9 (sidx in 6..8, Hell Biome): place Shield Skeletons (EN_SKEL = 6;
    # R3 Bank 216 maps 0x60..0x6F to Shield Skeleton) patrolling solid ground ledges.
    def _promote_skeletons(st_obj, rows, target_cnt=3):
        enemies = list(st_obj.enemies)
        nrows = len(rows)
        ncols = len(rows[0]) if nrows else 0
        solid_ch = set("#%=I-")

        def _floor_span(ex_px, ey_px):
            c = max(1, min(ncols - 2, ex_px >> 3))
            r0 = max(1, min(nrows - 2, (ey_px - 24) >> 3))
            # Scan down for standable floor
            fr = None
            for dr in range(0, 6):
                rr = r0 + dr
                if rr < nrows and rows[rr][c] in solid_ch and (rr == 0 or rows[rr - 1][c] not in set("#%*")):
                    fr = rr
                    break
            if fr is None:
                return None
            a = c
            while a > 1 and rows[fr][a - 1] in solid_ch and rows[fr - 1][a - 1] not in set("#%*^<>"):
                a -= 1
            b = c
            while b < ncols - 2 and rows[fr][b + 1] in solid_ch and rows[fr - 1][b + 1] not in set("#%*^<>"):
                b += 1
            if b - a < 3:
                return None
            lo = a * 8 + 4
            hi = max(lo + 8, b * 8 - 12)
            sx = max(lo, min(hi, ex_px))
            return sx, 16 + fr * 8, lo, hi

        sk_cnt = 0
        # 1. Convert any EN_SLIME (1) first
        for idx, e in enumerate(enemies):
            if int(e.kind) == 1:
                enemies[idx] = SimpleNamespace(
                    kind=6, x=int(e.x), y=int(e.y), vx=int(e.vx) or -1,
                    minx=int(e.minx), maxx=int(e.maxx), tmr=58 + (sk_cnt * 19) % 56,
                )
                sk_cnt += 1
        # 2. Promote ground EN_NINJA (4) / EN_ARCHER (3) slots to Shield Skeletons up to target_cnt
        for pass_kinds in ((4,), (3,)):
            for idx, e in enumerate(enemies):
                if sk_cnt >= target_cnt:
                    break
                if int(e.kind) in pass_kinds:
                    sp = _floor_span(int(e.x), int(e.y))
                    if sp is not None:
                        sx, sy, lo, hi = sp
                        enemies[idx] = SimpleNamespace(
                            kind=6, x=sx, y=sy, vx=-1 if (sk_cnt & 1) else 1,
                            minx=lo, maxx=hi, tmr=58 + (sk_cnt * 19) % 56,
                        )
                        sk_cnt += 1
        st_obj.enemies = enemies

    for sidx in (6, 7, 8):
        _promote_skeletons(gen_objs[sidx], stages[sidx][3], target_cnt=3)
        if sidx in z0_map:
            _promote_skeletons(z0_map[sidx][1], z0_map[sidx][1].rows, target_cnt=3)

    # Stages 10..12 (sidx in 9..11, Celestial Paradise): place Ko-Raijin (EN_RAIJIN = 5)
    # flying in 8 directions and throwing lightning bolts over tricky platform sections!
    _TRICKY_KEYS = (
        "crumble", "gondola", "vplat", "elevator", "dash", "spring",
        "saw", "firebar", "pillar", "overhang", "chimney", "abyss",
        "catwalk", "slalom", "exam", "vault", "ice_hyper",
    )

    def _promote_raijins(st_obj, cols, nrows, target_cnt=4):
        enemies = list(st_obj.enemies)
        max_px = max(48, cols * 8 - 24)
        max_py = max(60, nrows * 8 - 28)
        # 1. Convert any EN_BAT (2) on Stages 10..12 to EN_RAIJIN (5) (R3 Bank 183 maps 0x70..0x7F to Ko-Raijin)
        raijin_cnt = 0
        for idx, e in enumerate(enemies):
            if int(e.kind) == 2:
                ex = int(e.x)
                ey = max(36, min(max_py, int(e.y)))
                lo = int(e.minx) if int(e.vx) != 0 and int(e.minx) < int(e.maxx) else max(16, ex - 56)
                hi = int(e.maxx) if int(e.vx) != 0 and int(e.minx) < int(e.maxx) else min(max_px, ex + 56)
                enemies[idx] = SimpleNamespace(
                    kind=5, x=ex, y=ey, vx=-1, minx=lo, maxx=hi, tmr=42 + (raijin_cnt * 19) % 44
                )
                raijin_cnt += 1
        # 2. Place additional Ko-Raijins above tricky platform setpieces
        tricky = [
            ch for ch in getattr(st_obj, "placed_chunks", ())
            if any(k in ch.name.lower() for k in _TRICKY_KEYS) and ch.c_end - ch.c_start >= 8
        ]
        for ch in tricky:
            if raijin_cnt >= target_cnt:
                break
            cx = ((ch.c_start + ch.c_end) // 2) * 8
            cy = max(36, min(max_py, 24 + (min(ch.entry_row, ch.exit_row) - 4) * 8))
            if any(int(e.kind) == 5 and abs(int(e.x) - cx) <= 84 and abs(int(e.y) - cy) <= 56 for e in enemies):
                continue
            lo = max(16, ch.c_start * 8)
            hi = min(max_px, ch.c_end * 8)
            if hi - lo < 48:
                lo, hi = max(16, cx - 48), min(max_px, cx + 48)
            spec = SimpleNamespace(
                kind=5, x=cx, y=cy, vx=-1, minx=lo, maxx=hi, tmr=40 + (raijin_cnt * 21) % 48
            )
            if len(enemies) < MAX_ENEMIES:
                enemies.append(spec)
                raijin_cnt += 1
            else:
                rep_i = next((i for i in range(len(enemies) - 1, 0, -1) if int(enemies[i].kind) in (1, 3)), None)
                if rep_i is not None:
                    enemies[rep_i] = spec
                    raijin_cnt += 1
        st_obj.enemies = enemies

    for sidx in (9, 10, 11):
        _promote_raijins(gen_objs[sidx], stages[sidx][1], len(stages[sidx][3]), target_cnt=4)
        if sidx in z0_map:
            _zst = z0_map[sidx][1]
            _promote_raijins(_zst, _zst.cols, len(_zst.rows), target_cnt=4)

    _emit_adv_overrides(ov_map, stages, z0_map)

    # Helper to emit a self-contained banked RLE decoder C file (used for BANK9 Zone 1 hi,
    # BANK14 Zone 0 lo, and BANK6 Zone 0 hi).
    def _emit_bank_decoder(out_path, bank_label, func_name, prefix, stage_offset, items, is_portal, include_orochi=False, bank_id=4):
        n = len(items)
        blines = [
            f"/* Auto-generated by tools/compile_adventure.py — {bank_label}. */",
            "#include \"game.h\"",
        ]
        if include_orochi:
            blines.append("#include \"orochi_map.h\"")
        blines.extend([
            "",
            f"static const unsigned char {prefix}_biome_top[ADV_STAGE_COUNT] = {{",
            "    TILE_STONE_TOP, TILE_CASTLE_TOP, TILE_CASTLE_TOP, TILE_SAND_TOP,",
            "    TILE_SNOW_TOP, TILE_STONE_TOP, TILE_CASTLE_TOP, TILE_SAND_TOP,",
            "    TILE_CASTLE_TOP, TILE_SAND_TOP, TILE_SNOW_TOP, TILE_STONE_TOP",
            "};",
            f"static const unsigned char {prefix}_biome_fill[ADV_STAGE_COUNT] = {{",
            "    TILE_STONE, TILE_CASTLE_FILL, TILE_CASTLE_FILL, TILE_SAND_FILL,",
            "    TILE_SNOW_FILL, TILE_STONE, TILE_CASTLE_FILL, TILE_SAND_FILL,",
            "    TILE_CASTLE_FILL, TILE_SAND_FILL, TILE_SNOW_FILL, TILE_STONE",
            "};",
            f"static const unsigned char {prefix}_icicle[ADV_STAGE_COUNT] = {{ 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0 }};",
            f"static const unsigned char {prefix}_cactus[ADV_STAGE_COUNT] = {{ 0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0 }};",
            "",
            f"static unsigned char {prefix}_char_to_tile(unsigned char stage, char ch) {{",
            "    switch (ch) {",
            f"        case '#': return {prefix}_biome_top[stage];",
            f"        case '%': return {prefix}_biome_fill[stage];",
            "        case '=': return TILE_WOOD;",
            "        case '|': return TILE_PILLAR;",
            "        case '*': return TILE_CRACKED;",
            "        case '-': return TILE_BRIDGE;",
            "        case '^': return TILE_SPIKE_UP;",
            f"        case 'v': return {prefix}_icicle[stage] ? TILE_ICICLE_DN : TILE_SPIKE_DN;",
            "        case '<': return TILE_SPIKE_L;",
            "        case '>': return TILE_SPIKE_R;",
            "        case 'C': return TILE_CRUMBLE;",
            "        case 'I': return TILE_ICE;",
            "        case 'S': return TILE_SPRING;",
            "        case '}': return TILE_RAW_SPR_R;",
            "        case '{': return TILE_RAW_SPR_L;",
            "        case 'G': return TILE_TARGET;",
            "        case 'D': return TILE_GATE;",
            "        case 'd': return TILE_GATE_OPEN;",
            "        case 'X': return TILE_CRUMBLE_SHK;",
            "        case 'O': return TILE_PORTAL;",
            "        case 'L': return TILE_LANTERN;",
            f"        case 'B': return {prefix}_cactus[stage] ? TILE_CACTUS : TILE_BAMBOO;",
            f"        case 'F': return {prefix}_cactus[stage] ? TILE_CACTUS : TILE_BAMBOO_LF;",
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
            f"static unsigned char {prefix}_tile_pal(unsigned char t) {{",
            "    if (t == TILE_STONE_TOP || t == TILE_STONE || (t >= TILE_CRACKED && t <= TILE_SAND_FILL) ||",
            "        t == TILE_BAMBOO || t == TILE_BAMBOO_LF || t == TILE_MOUNT || t == TILE_CRUMBLE)",
            "        return 1;",
            "    if ((t >= TILE_SPIKE_UP && t <= TILE_PORTAL) || t == TILE_ICICLE_DN ||",
            "        t == TILE_SPIKE_L || t == TILE_SPIKE_R || t == TILE_ICE || t == TILE_GATE)",
            "        return 2;",
            "    if (t == TILE_STAR_FULL || t == TILE_AMMO_FULL || t == TILE_HEART_FULL ||",
            "        t == TILE_SPRING || t == TILE_RAW_SPR_R || t == TILE_RAW_SPR_L || t == TILE_TARGET)",
            "        return 3;",
            "    return 0;",
            "}",
            "",
        ])
        rle_syms = []
        objs = []
        cols_l, rows_l, bcol_l, c1_l, c2_l, c3_l, sp_l = [], [], [], [], [], [], []
        for sym_name, cols, chk1, rows, bcol, obj in items:
            enc = rle_encode(rows, cols, len(rows))
            blines.append(f"static const unsigned char {sym_name}_rle[{len(enc)}] = {{")
            for off in range(0, len(enc), 16):
                chunk = ", ".join(f"0x{b:02X}" for b in enc[off:off + 16])
                blines.append(f"    {chunk},")
            blines.append("};")
            blines.append("")
            rle_syms.append(f"{sym_name}_rle")
            objs.append(obj)
            cols_l.append(cols)
            rows_l.append(len(rows))
            bcol_l.append(bcol)
            c1_l.append(chk1)
            c2_l.append(obj.checkpoint2)
            c3_l.append(getattr(obj, "checkpoint3", (0, 0)))
            sp_l.append(getattr(obj, "spawn", (0, 0)))
            print(f"{sym_name}: {len(rows) * cols} -> {len(enc)} bytes RLE (cols={cols} rows={len(rows)} chk={chk1})")

        blines.append(f"static const unsigned char * const {prefix}_rle_tbl[{n}] = {{ " + ", ".join(rle_syms) + " };")
        blines.append(f"static const unsigned char {prefix}_cols[{n}] = {{ " + ", ".join(str(x) for x in cols_l) + " };")
        blines.append(f"static const unsigned char {prefix}_rows[{n}] = {{ " + ", ".join(str(x) for x in rows_l) + " };")
        if not is_portal:
            blines.append(f"static const unsigned char {prefix}_boss_col[{n}] = {{ " + ", ".join(str(x) for x in bcol_l) + " };")
            blines.append(f"static const unsigned char {prefix}_boss_flr[{n}] = {{ " + ", ".join(str(int(getattr(o, 'boss_floor_row', 0) or 0)) for o in objs) + " };")
        blines.append(f"static const unsigned int  {prefix}_chk_x[{n}] = {{ " + ", ".join(str(c[0]) for c in c1_l) + " };")
        blines.append(f"static const unsigned int  {prefix}_chk_y[{n}] = {{ " + ", ".join(str(c[1]) for c in c1_l) + " };")
        blines.append(f"static const unsigned int  {prefix}_chk2_x[{n}] = {{ " + ", ".join(str(c[0]) for c in c2_l) + " };")
        blines.append(f"static const unsigned int  {prefix}_chk2_y[{n}] = {{ " + ", ".join(str(c[1]) for c in c2_l) + " };")
        blines.append(f"static const unsigned int  {prefix}_chk3_x[{n}] = {{ " + ", ".join(str(c[0]) for c in c3_l) + " };")
        blines.append(f"static const unsigned int  {prefix}_chk3_y[{n}] = {{ " + ", ".join(str(c[1]) for c in c3_l) + " };")
        blines.append(f"static const unsigned char {prefix}_sp_x[{n}] = {{ " + ", ".join(str(s[0]) for s in sp_l) + " };")
        blines.append(f"static const unsigned char {prefix}_sp_y[{n}] = {{ " + ", ".join(str(s[1]) for s in sp_l) + " };")
        blines.append("")
        _emit_entity_tables(blines, f"adv_{prefix}", objs, proof_stage=None)
        blines.extend([
            f"void {func_name}(unsigned char stage) {{",
            f"    unsigned char zi = (unsigned char)(stage - {stage_offset});",
            "    const unsigned char *rle;",
            "    unsigned char ncols, nrows, r, c, t, cnt, p2, sr, sh, tall;",
            "    unsigned int aidx, row_off, row_step;",
            "    unsigned char *dst;",
            f"    if (zi >= {n}) zi = 0;",
            f"    ncols = {prefix}_cols[zi];",
            f"    nrows = {prefix}_rows[zi];",
            "    adv.cols = ncols;",
            "    adv.rows = nrows;",
            f"    adv.boss_col = {'0' if is_portal else f'{prefix}_boss_col[zi]'};",
            ("    adv.boss_floor_y = 0;" if is_portal else f"    adv.boss_floor_y = {prefix}_boss_flr[zi] ? ((unsigned int)ARENA_Y_TOP + ((unsigned int){prefix}_boss_flr[zi] << 3)) : 0;"),
            f"    adv.has_portal = {'1' if is_portal else '0'};",
            f"    adv.chk_x = {prefix}_chk_x[zi];",
            f"    adv.chk_y = {prefix}_chk_y[zi];",
            f"    adv.chk2_x = {prefix}_chk2_x[zi];",
            f"    adv.chk2_y = {prefix}_chk2_y[zi];",
            f"    adv_chk3_x = {prefix}_chk3_x[zi];",
            f"    adv_chk3_y = {prefix}_chk3_y[zi];",
            f"    if ({prefix}_sp_x[zi]) {{",
            f"        adv.px = (unsigned int){prefix}_sp_x[zi] << 3;",
            f"        adv.py = (unsigned int)ARENA_Y_TOP + ((unsigned int)({prefix}_sp_y[zi] + 2) << 3) - PLR_H;",
            "    }",
            f"    adv_str_bank    = {bank_id};",
            f"    adv_str_en_ptr  = adv_{prefix}_en[zi];",
            f"    adv_str_en_cnt  = adv_{prefix}_en_cnt[zi];",
            f"    adv_str_haz_ptr = adv_{prefix}_haz[zi];",
            f"    adv_str_haz_cnt = adv_{prefix}_haz_cnt[zi];",
            f"    adv_str_pup_ptr = adv_{prefix}_pup[zi];",
            f"    adv_str_pup_cnt = adv_{prefix}_pup_cnt[zi];",
            f"    rle = {prefix}_rle_tbl[zi];",
            "    tall = (nrows > 26);",
            "    row_off = 0;",
            "    row_step = tall ? ((ncols > 96) ? 128U : ((ncols > 64) ? 96U : 64U)) : 256U;",
            "    dst = arena_map;",
            "    r = 0; c = 0;",
            "    while (*rle) {",
            "        audio_pump_fixed();",
            "        cnt = *rle++;",
            f"        t = {prefix}_char_to_tile(stage, (char)(*rle++));",
            f"        p2 = (t != TILE_EMPTY) ? {prefix}_tile_pal(t) : 0;",
            "        while (cnt-- && r < nrows) {",
            "            if (!(c & 15)) audio_pump_fixed();",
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
            "            if (c == ncols) { c = 0; r++; row_off += row_step; dst = arena_map + row_off; audio_pump_fixed(); }",
            "        }",
            "    }",
        ])
        if include_orochi:
            blines.extend([
                "    if (stage == 7) {",
                "        unsigned char oc, orow;",
                "        for (orow = 1; orow < 22; orow++) {",
                "            unsigned int ro = (unsigned int)orow << 8;",
                "            audio_pump_fixed();",
                "            for (oc = (unsigned char)(adv.boss_col + 1); oc < (unsigned char)(adv.boss_col + 31); oc++)",
                "                arena_map[ro + oc] = TILE_EMPTY;",
                "        }",
                "        for (orow = 0; orow < OROCHI_TH; orow++) {",
                "            unsigned int ro = (unsigned int)(orow + 1) << 8;",
                "            sr = (unsigned char)(orow + 4);",
                "            audio_pump_fixed();",
                "            for (oc = 0; oc < OROCHI_TW; oc++) {",
                "                c = (unsigned char)(adv.boss_col + 3 + oc);",
                "                arena_map[ro + c] = orochi_tile_map[orow][oc];",
                "                sh = (unsigned char)(((sr & 2) << 1) | (c & 2));",
                "                aidx = (((unsigned int)sr >> 2) << 6) | (c >> 2);",
                "                adv_attrs[aidx] = (unsigned char)((adv_attrs[aidx] & ~(3 << sh)) | (2 << sh));",
                "            }",
                "        }",
                "    }",
            ])
        blines.append("}")
        with open(out_path, "w") as f:
            f.write("\n".join(blines) + "\n")

    assert len(stages) == TOTAL_STAGES and len(gen_objs) == TOTAL_STAGES

    # Resolve P1 spawn (col, row) and optional explicit boss_floor_row for every zone.
    for sidx in range(TOTAL_STAGES):
        _ov1 = ov_map.get((sidx, 1))
        gen_objs[sidx].spawn = _resolve_spawn(stages[sidx][3], _ov1)
        gen_objs[sidx].boss_floor_row = int(_ov1.get("boss_floor_row", 0) or 0) if _ov1 else 0
    for sidx, (_zname, zst) in z0_map.items():
        zst.spawn = _resolve_spawn(zst.rows, ov_map.get((sidx, 0)))

    # 1a. BANK4: Zone 1 stages 0..6 (src/adv_rle.c, unpacked by src/adv_unpack.c)
    B4_LO = 7
    rle_lines = [
        "/* Auto-generated by tools/compile_adventure.py — Zone 1 stages 0..6 RLE + tables in BANK4. */",
        "#include \"game.h\"",
        "",
    ]
    for name, cols, chk_xy, rows, _boss_col in stages[:B4_LO]:
        enc = rle_encode(rows, cols, len(rows))
        rle_lines.append(f"const unsigned char {name}_rle[{len(enc)}] = {{")
        for off in range(0, len(enc), 16):
            chunk = ", ".join(f"0x{b:02X}" for b in enc[off:off + 16])
            rle_lines.append(f"    {chunk},")
        rle_lines.append("};")
        rle_lines.append("")
        print(f"{name}: {len(rows) * cols} -> {len(enc)} bytes RLE (cols={cols} rows={len(rows)} chk={chk_xy})")

    lo_stages = stages[:B4_LO]
    lo_objs = gen_objs[:B4_LO]
    rle_lines.append(f"const unsigned char adv_b4_cols[{B4_LO}] = {{ " + ", ".join(str(s[1]) for s in lo_stages) + " };")
    rle_lines.append(f"const unsigned char adv_b4_rows[{B4_LO}] = {{ " + ", ".join(str(len(s[3])) for s in lo_stages) + " };")
    rle_lines.append(f"const unsigned char adv_b4_boss_col[{B4_LO}] = {{ " + ", ".join(str(s[4]) for s in lo_stages) + " };")
    rle_lines.append(f"const unsigned char adv_b4_boss_flr[{B4_LO}] = {{ " + ", ".join(str(int(getattr(o, 'boss_floor_row', 0) or 0)) for o in lo_objs) + " };")
    rle_lines.append(f"const unsigned int  adv_b4_chk_x[{B4_LO}] = {{ " + ", ".join(str(s[2][0]) for s in lo_stages) + " };")
    rle_lines.append(f"const unsigned int  adv_b4_chk_y[{B4_LO}] = {{ " + ", ".join(str(s[2][1]) for s in lo_stages) + " };")
    rle_lines.append(f"const unsigned int  adv_b4_chk2_x[{B4_LO}] = {{ " + ", ".join(str(o.checkpoint2[0]) for o in lo_objs) + " };")
    rle_lines.append(f"const unsigned int  adv_b4_chk2_y[{B4_LO}] = {{ " + ", ".join(str(o.checkpoint2[1]) for o in lo_objs) + " };")
    rle_lines.append(f"const unsigned int  adv_b4_chk3_x[{B4_LO}] = {{ " + ", ".join(str(getattr(o, 'checkpoint3', (0, 0))[0]) for o in lo_objs) + " };")
    rle_lines.append(f"const unsigned int  adv_b4_chk3_y[{B4_LO}] = {{ " + ", ".join(str(getattr(o, 'checkpoint3', (0, 0))[1]) for o in lo_objs) + " };")
    rle_lines.append(f"const unsigned char adv_b4_sp_x[{B4_LO}] = {{ " + ", ".join(str(getattr(o, 'spawn', (0, 0))[0]) for o in lo_objs) + " };")
    rle_lines.append(f"const unsigned char adv_b4_sp_y[{B4_LO}] = {{ " + ", ".join(str(getattr(o, 'spawn', (0, 0))[1]) for o in lo_objs) + " };")
    rle_lines.append("")
    _emit_entity_tables(rle_lines, "adv_b4", lo_objs, proof_stage=None, export=True)
    with open(OUT_RLE, "w") as f:
        f.write("\n".join(rle_lines) + "\n")

    # 1b. BANK9: Zone 1 stages 7..11 (src/adv_rle_hi_b9.c)
    hi_z1_items = [
        (stages[i][0], stages[i][1], stages[i][2], stages[i][3], stages[i][4], gen_objs[i])
        for i in range(B4_LO, TOTAL_STAGES)
    ]
    _emit_bank_decoder(
        OUT_RLE_HI, "Zone 1 stages 7..11 RLE + decoder in BANK9",
        "adv_decode_bank9", "b9", B4_LO, hi_z1_items, is_portal=False, include_orochi=True, bank_id=9,
    )

    # 2a. BANK14: Zone 0 stages 1..6 (src/adv_zone0_b6.c)
    z0_lo_items = [
        (z0_map[i][0], z0_map[i][1].cols, z0_map[i][1].checkpoint, z0_map[i][1].rows, 0, z0_map[i][1])
        for i in sorted(z0_map.keys()) if i < B4_LO
    ]
    _emit_bank_decoder(
        OUT_ZONE0, "Zone 0 stages 1..6 RLE + decoder in BANK14",
        "adv_decode_zone0_b6", "z0", 1, z0_lo_items, is_portal=True, include_orochi=False, bank_id=14,
    )

    # 2b. BANK6: Zone 0 stages 7..11 (src/adv_zone0_hi_b6.c)
    z0_hi_items = [
        (z0_map[i][0], z0_map[i][1].cols, z0_map[i][1].checkpoint, z0_map[i][1].rows, 0, z0_map[i][1])
        for i in sorted(z0_map.keys()) if i >= B4_LO
    ]
    _emit_bank_decoder(
        OUT_ZONE0_HI, "Zone 0 stages 7..11 RLE + decoder in BANK6",
        "adv_decode_zone0_hi_b6", "z0h", B4_LO, z0_hi_items, is_portal=True, include_orochi=False, bank_id=6,
    )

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
