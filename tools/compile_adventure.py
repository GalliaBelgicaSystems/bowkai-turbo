#!/usr/bin/env python3
"""Compile Adventure Mode variable-width (26xN) stages into compact RLE C tables."""
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
OUT_H = os.path.join(REPO_ROOT, "src", "adventure_levels.h")
OUT_RLE = os.path.join(REPO_ROOT, "src", "adv_rle.c")

from tools.adv_gen.challenges import HZ_FIREBAR, PUP_HEART
from tools.adv_gen.fingerprint import extract_fingerprint
from tools.adv_gen.generator import BOSS_CHAMBERS, MAX_ENEMIES, MAX_HAZARDS, MAX_PICKUPS, generate_mixed_stage, generate_stage
from tools.adv_gen.physics import COL_ONEWAY, COL_SOLID, COL_SPIKE, TileGrid
from tools.adv_gen.validator import validate_level

# Campaign ramp: difficulties rise monotonically with stage index (D = idx/(N-1)).
# Stages 1-2 hand-authored; stages 3-8 generated flat with rising
# length/density; stages 9-11 are generated mixed tall stages (vertical snake
# + horizontal traverses + end arena); stage 12 is the hand-authored proof
# ascent.
# Bosses 1-4: Daitengu/Shuten-Doji/Orochi/Tamamo; 5-8: Nobunaga/Kenshin/
# Shingen/Yukimura warlord stat variants (HP/palette/opening timer, same 4
# handlers) since PT1 holds exactly 4 boss
# metasprite pairs; stages 9-11 rematch Shingen/Nobunaga/Yukimura at full
# 12 HP with faster openers before the proof ascent.
# Difficulty/length/unlock math in scorer.py + generator.py scales automatically.
TOTAL_STAGES = 12
GENERATED_PRESETS = [
    ("adv_stage_2", 202, 2, 168, 2),  # Mist Temple (Torii Shrine boss chamber)
    ("adv_stage_3", 10, 3, 184, 3),  # Demon Spire (Shadow Castle boss chamber)
    ("adv_stage_4", 3, 4, 192, 4),  # Ashen Market (Nobunaga fortress)
    ("adv_stage_5", 137, 5, 200, 5),  # Sky Shrine (Kenshin duel)
    ("adv_stage_6", 8, 6, 208, 6),  # Tiger Lair (Shingen hunt)
    ("adv_stage_7", 7, 7, 216, 7),  # Crimson Keep (Yukimura final)
    # Mixed snakes differ by geometry, spine, bans, and pools -- not just one
    # ban each. Stage 9 runs wider (64) with a stretched HIGH traverse;
    # stage 10 keeps 52 rows with proportional bands and a banished plain
    # high_road, so the depths-heavy back half reads differently. (56 rows
    # proved ungeneratable: the fixed 10-14-row climbs and chute drops
    # cannot span the taller map, and every seed stalls or degenerates.)
    ("adv_stage_8", 5, 8, 60, 48, 6, "mixed", frozenset({"ember_skyway"}), None),
    ("adv_stage_9", 2, 9, 64, 52, 4, "mixed", frozenset({"firebar_traverse"}), (17, 33, 39)),
    ("adv_stage_10", 3, 10, 62, 52, 7, "mixed", frozenset({"high_road"}), None)
]

# Hand-authored Stage 1 (128 cols, baseline) & Stage 2 (144 cols = +16 cols / +16.7% playable)
# Only playable prefix cols (96 for Stage 1, 112 for Stage 2) are listed here; boss chambers are appended from BOSS_CHAMBERS.
HAND_STAGES = [
    (
        "adv_stage_0",
        128,
        (51 * 8, 24 + 22 * 8 - 14),  # Checkpoint at col 51 (x=408, y=186) at right end of central # terrace
        0,
        [
            "================================================================================================",
            "%..L........L..............L.......L...............L...........L.......L...............L........",
            "%...............................................................................................",
            "%......A...............................%............................................A...........",
            "%.....AAA..............................%...........................................AAA..........",
            "%......................................%........................................................",
            "%...................----...............%...................................................----.",
            "%......................................%........................................................",
            "%..............###.....................%........................................................",
            "%..............%%%.............----....%.....############.......................................",
            "%......................................%.....%%%%%%%%%%%%..........................----.........",
            "%..........###.........................%........................................................",
            "%..........%%%.........................%................----....................................",
            "%......................................%..---....................###............................",
            "%..........................###.........%.........................%%%.......---..................",
            "%..........................%%%.........%........---..............................###............",
            "%......................................%.........................................%%%............",
            "%...................###..................................................................---....",
            "%...................%%%.........................................................................",
            "%..TMMMMR.................................L...........................L.........................",
            "%..P....P.........###.........................---...............................................",
            "%..W.LL.W..F...B..%%%...........----.......F.......B...........###...........----.....###.......",
            "################......###..................##########..........%%%....---.............%%%.......",
            "%%%%%%%%%%%%%%%%..^^..%%%..^^...........^..%%%%%%%%%%..^^......%%%..^^................%%%.....##",
            "%%%%%%%%%%%%%%%%######%%%#####........###..%%%%%%%%%%#####....%%%%#####..............%%%%.....%%",
            "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%........%%%..%%%%%%%%%%%%%%%....%%%%%%%%%..............%%%%.....%%",
        ],
    ),
    (
        "adv_stage_1",
        144,
        (67 * 8, 24 + 22 * 8 - 14),  # Mid-stage checkpoint at col 67 (x=536, y=186)
        1,
        [
            "||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||||",
            "%..L........vvvv.......L..............vvvv.......L...........vvv..L..........L..vv..............L...............",
            "%...............................................................................................................",
            "%......................................|........................................................................",
            "%......................................|........................................................................",
            "%.................----.................|........................................................................",
            "%......................................|........................................................................",
            "%......................................|.....============.......................................................",
            "%......................................|.....*..........*.......................................................",
            "%......................................|.....*..........*...............----....................----............",
            "%............===.......................|.....============.......................................................",
            "%......................................|..................................----..................................",
            "%......................................|..............----......................................................",
            "%......===........===..................|............................................==.............===..........",
            "%......................................|........................................................................",
            "%......................................|.....----...............==..............................................",
            "%........................===...........|.................................-----..................................",
            "%......................................|........................................................................",
            "%..L...................................|..........----..........................................................",
            "%...........---...................................................W..L..W.......................................",
            "%...................................................................................====........................",
            "%..W..L..W........===..........----.........---................==.......#######........................---......",
            "##########.............................######..........===......#######.%%%%%%%.........................########",
            "%%%%%%%%%%..^^^^.......^^^^^^..........%%%%%%..^^^^^..........%%%%%%%%%.%%%%%%%..^^^^^^.....########....%%%%%%%%",
            "%%%%%%%%%%########...##########.......%%%%%%%########........%%%%%%%%%%.%%%%%%%.########...%%%%%%%%%%...%%%%%%%%",
            "%%%%%%%%%%%%%%%%%%...%%%%%%%%%%.......%%%%%%%%%%%%%%%........%%%%%%%%%%.%%%%%%%.%%%%%%%%...%%%%%%%%%%...%%%%%%%%",
        ],
    ),
]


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
PROOF_COLS = 32
PROOF_ROWS = 52
PROOF_ARENA_ROW = 13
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
    # Arena: solid plateau on the right half, entering from the shaft at col 8.
    for c in range(8, cols - 1):
        g[PROOF_ARENA_ROW][c] = "#"
        g[PROOF_ARENA_ROW + 1][c] = "%"
    # Shrine dressing above the arena (decor tiles are non-solid).
    for c, t in enumerate("TMMMMR", start=19):
        g[9][c] = t
    g[10][19] = "P"
    g[10][24] = "P"
    g[11][19] = "W"
    g[11][21] = "L"
    g[11][22] = "L"
    g[11][24] = "W"
    g[7][11] = "L"
    # Zigzag ladder in the shaft: rows 15..45, one platform every 3 rows.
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
    "boss_col": 8,
    "rows": _build_proof_rows(),
    # (type, x, y, vx, minx, maxx, tmr): 1=slime 2=bat 3=archer
    "enemies": [
        (1, 56, 400, 1, 40, 120, 0),
        (1, 32, 328, 1, 24, 48, 0),
        (2, 128, 280, 1, 96, 208, 0),
        (3, 40, 184, 0, 0, 0, 45),
    ],
    # (type, x, y, vx, minx, maxx, tmr): 1=saw
    "hazards": [
        (1, 96, 400, 1, 64, 152, 0),
    ],
    # (kind, x, y): 9=heart 1=shield 5=bolt
    "pickups": [
        (1, 40, 392),
        (9, 40, 248),
        (5, 40, 152),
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
        if ld.row <= 13 and ld.c_end >= 8:
            goal_idx = idx
            break
    assert goal_idx is not None, "proof: no arena ledge at row<=13 covering col>=8"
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
    firebar_seen = False
    for preset in GENERATED_PRESETS:
        # Flat presets are 5-tuples (rows always 26); mixed are 9-tuples with
        # geometry, skeleton ban, and phase bands.
        if len(preset) > 6:
            name, seed, sidx, total_cols, total_rows, bc_idx, layout, ban, bands = preset
        else:
            name, seed, sidx, total_cols, bc_idx = preset
            total_rows, layout, ban, bands = 26, "flat", frozenset(), None
        # Flat stages scale over TOTAL-1 (the proof ascent is unscaled).
        # Campaign history flows forward: each generated stage sees the
        # fingerprints of the ones before it, so archetype choice and the
        # novelty pick actively avoid repeating earlier gameplay.
        if layout == "mixed":
            st = generate_mixed_stage(seed=seed, stage_idx=sidx, cols=total_cols, rows=total_rows, total_stages=TOTAL_STAGES - 1,
                                      firebar_seen=firebar_seen, ban=ban,
                                      history=history, novelty_picks=3, bands=bands)
            assert len(st.rows) == total_rows and st.cols == total_cols and st.cols <= 64, \
                f"{name} mixed layout must be {total_rows}x{total_cols} (got {len(st.rows)}x{st.cols})"
        else:
            st = generate_stage(seed=seed, stage_idx=sidx, total_cols=total_cols, boss_chamber_idx=bc_idx, total_stages=TOTAL_STAGES - 1,
                                firebar_seen=firebar_seen,
                                history=history, novelty_picks=3)
            assert len(st.rows) == 26, f"{name} flat layout must be 26 rows"
        history.append(extract_fingerprint(st))
        firebar_seen = firebar_seen or any(h.kind == HZ_FIREBAR for h in st.hazards)
        assert st.strict_passed, f"{name} (seed={seed}) bypassed strict quality gate"
        assert len(st.enemies) >= 5, f"{name} has too few enemies ({len(st.enemies)})"
        # Hazard chunks unlock at D=0.28, so the D=0.2 opener ships hazard-free
        # by design (the strict gate already requires one wherever unlocked).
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
    # nearest neighbor. Cross-kind (flat vs mixed) pairs score far apart by
    # construction, so this binds the flat-flat and mixed-mixed pairs -- the
    # exact "levels feel the same" complaint. Fails the build, not silently.
    from tools.adv_gen.similarity import pairwise_report
    rep = pairwise_report(history)
    print(f"campaign similarity: n={rep['n']} min_nn={rep['min_nn']:.3f} mean_nn={rep['mean_nn']:.3f} pairs={rep['pairs']}")
    assert rep["min_nn"] >= 0.08, f"campaign too similar: min nearest-neighbor distance {rep['min_nn']:.3f} < 0.08 {rep['pairs']}"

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


def main():
    stages, gen_objs = all_stages()
    en_names = {0: "0", 1: "EN_SLIME", 2: "EN_BAT", 3: "EN_ARCHER"}
    pup_names = {
        0: "PUP_NONE",
        1: "PUP_SHIELD",
        2: "PUP_WINGS",
        3: "PUP_BOMB",
        4: "PUP_DRILL",
        5: "PUP_BOLT",
        9: "PUP_HEART",
    }

    # RLE lives in BANK4 (16K switchable) so the 8-stage campaign fits; the
    # fixed-bank decoder (src/adv_decode.c) maps BANK4 to read it. Tables stay
    # in adventure_levels.h (RODATA2, read while BANK2 is mapped).
    rle_lines = [
        "/* Auto-generated by tools/compile_adventure.py — stage RLE in BANK4. */",
        "/* RLE (count, char) terminated by 0; read via adv_decode_rle_fixed(). */",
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
    with open(OUT_RLE, "w") as f:
        f.write("\n".join(rle_lines) + "\n")

    lines = [
        "/* Auto-generated by tools/compile_adventure.py — tables (RODATA2). RLE in src/adv_rle.c (BANK4). */",
        "#ifndef ADVENTURE_LEVELS_H",
        "#define ADVENTURE_LEVELS_H",
        "",
    ]
    assert len(stages) == TOTAL_STAGES, f"emitting {len(stages)} stages, want TOTAL_STAGES={TOTAL_STAGES}"
    nrows = [len(s[3]) for s in stages]
    # Spawn contract (also hardcoded in adv_load_stage_b2): every flat stage
    # spawns at (24,186); the proof ascent spawns at PROOF_STAGE["spawn"].
    boss_col = [s[4] for s in stages]
    lines.append(f"static const unsigned char adv_stage_cols[{TOTAL_STAGES}] = {{ " + ", ".join(str(s[1]) for s in stages) + " };")
    lines.append(f"static const unsigned char adv_stage_rows[{TOTAL_STAGES}] = {{ " + ", ".join(str(n) for n in nrows) + " };")
    lines.append(f"static const unsigned int  adv_stage_chk_x[{TOTAL_STAGES}] = {{ " + ", ".join(str(s[2][0]) for s in stages) + " };")
    lines.append(f"static const unsigned int  adv_stage_chk_y[{TOTAL_STAGES}] = {{ " + ", ".join(str(s[2][1]) for s in stages) + " };")
    # No spawn tables: every flat stage spawns at (24,186) and only the proof
    # differs (24,394); the loader hardcodes that (BANK2 rodata is full).
    lines.append(f"static const unsigned char adv_stage_boss_col[{TOTAL_STAGES}] = {{ " + ", ".join(str(b) for b in boss_col) + " };")
    lines.append("")

    lines.append(f"static const AdvEnDef adv_gen_en_tbl[{len(gen_objs)}][{MAX_ENEMIES}] = {{")
    for st in gen_objs:
        lines.append("    {")
        for i in range(MAX_ENEMIES):
            if i < len(st.enemies):
                e = st.enemies[i]
                lines.append(f"        {{ {en_names[e.kind]}, {e.x}, {e.y}, {e.vx}, {e.minx}, {e.maxx}, {e.tmr} }},")
            else:
                lines.append("        { 0, 0, 240, 0, 0, 0, 0 },")
        lines.append("    },")
    lines.append("};")
    lines.append("")

    lines.append(f"static const AdvEnDef adv_gen_haz_tbl[{len(gen_objs)}][{MAX_HAZARDS}] = {{")
    for st in gen_objs:
        lines.append("    {")
        for i in range(MAX_HAZARDS):
            if i < len(st.hazards):
                h = st.hazards[i]
                if h.kind == HZ_FIREBAR:
                    # maxx = start phase (0..31); the 24px arm is baked into
                    # fb_off and the tip-ball runtime (src/adv_actors_b5.c).
                    lines.append(f"        {{ {h.kind}, {h.x}, {h.y}, {h.vx}, {h.minx}, {h.phase}, 0 }},")
                else:
                    lines.append(f"        {{ {h.kind}, {h.x}, {h.y}, {h.vx}, {h.minx}, {h.maxx}, 0 }},")
            else:
                lines.append("        { 0, 0, 240, 0, 0, 0, 0 },")
        lines.append("    },")
    lines.append("};")
    lines.append("")

    lines.append(f"static const AdvPupDef adv_gen_pup_tbl[{len(gen_objs)}][{MAX_PICKUPS}] = {{")
    for st in gen_objs:
        lines.append("    {")
        for i in range(MAX_PICKUPS):
            if i < len(st.pickups):
                p = st.pickups[i]
                lines.append(f"        {{ {pup_names[p.kind]}, {p.x}, {p.y} }},")
            else:
                lines.append("        { PUP_NONE, 0, 240 },")
        lines.append("    },")
    lines.append("};")
    lines.append("")

    # Proof vertical stage entity tables (hand-authored; AdvEnDef/AdvPupDef
    # come from src/adv_load.c, same as the generated tables above).
    lines.append(f"static const AdvEnDef adv_proof_en_tbl[{MAX_ENEMIES}] = {{")
    for i in range(MAX_ENEMIES):
        if i < len(PROOF_STAGE["enemies"]):
            e = PROOF_STAGE["enemies"][i]
            lines.append(f"    {{ {en_names[e[0]]}, {e[1]}, {e[2]}, {e[3]}, {e[4]}, {e[5]}, {e[6]} }},")
        else:
            lines.append("    { 0, 0, 240, 0, 0, 0, 0 },")
    lines.append("};")
    lines.append("")
    lines.append(f"static const AdvEnDef adv_proof_haz_tbl[{MAX_HAZARDS}] = {{")
    for i in range(MAX_HAZARDS):
        if i < len(PROOF_STAGE["hazards"]):
            h = PROOF_STAGE["hazards"][i]
            lines.append(f"    {{ {h[0]}, {h[1]}, {h[2]}, {h[3]}, {h[4]}, {h[5]}, 0 }},")
        else:
            lines.append("    { 0, 0, 240, 0, 0, 0, 0 },")
    lines.append("};")
    lines.append("")
    lines.append(f"static const AdvPupDef adv_proof_pup_tbl[{MAX_PICKUPS}] = {{")
    for i in range(MAX_PICKUPS):
        if i < len(PROOF_STAGE["pickups"]):
            k, x, y = PROOF_STAGE["pickups"][i]
            lines.append(f"    {{ {pup_names[k]}, {x}, {y} }},")
        else:
            lines.append("    { PUP_NONE, 0, 240 },")
    lines.append("};")
    lines.append("")

    lines.append("#endif /* ADVENTURE_LEVELS_H */")
    with open(OUT_H, "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
