#!/usr/bin/env python3
"""Compile Adventure Mode variable-width (26xN) stages into compact RLE C tables."""
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
OUT_H = os.path.join(REPO_ROOT, "src", "adventure_levels.h")

from tools.adv_gen.challenges import PUP_HEART
from tools.adv_gen.generator import BOSS_CHAMBERS, MAX_ENEMIES, MAX_HAZARDS, MAX_PICKUPS, generate_stage
from tools.adv_gen.physics import COL_ONEWAY, COL_SOLID, COL_SPIKE, TileGrid
from tools.adv_gen.validator import validate_level

# Campaign ramp: difficulties rise monotonically with stage index (D = idx/(N-1)).
# Stage 1 (hand, 128) is the tutorial, Stage 2 (hand, 144) adds spikes/slimes,
# Stage 3 (gen, 168, D=0.67) introduces firebars + wall-spike Meat Boy chunks
# (first sightings are forced tame), Stage 4 (gen, 192, D=1.0) reuses
# everything at full length/density.
# To add stages 5..N, append seeds here and bump ADV_STAGE_COUNT; the
# difficulty/length/unlock math in scorer.py + generator.py scales automatically.
TOTAL_STAGES = 4
GENERATED_PRESETS = [
    ("adv_stage_2", 77, 2, 168, 2),  # Mist Temple (Torii Shrine boss chamber)
    ("adv_stage_3", 15, 3, 192, 3),  # Demon Spire (Shadow Castle boss chamber)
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


def rle_encode(rows, cols):
    assert len(rows) == 26
    for r in rows:
        assert len(r) == cols, f"Row len {len(r)} != {cols}"
    flat = "".join(rows)
    assert len(flat) == 26 * cols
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


def all_stages():
    res = []  # (name, cols, chk_xy, rows)
    for name, total_cols, chk_xy, bc_idx, prefix_rows in HAND_STAGES:
        boss_col = total_cols - 32
        assert len(prefix_rows) == 26
        rows = [prefix_rows[r] + BOSS_CHAMBERS[bc_idx][r] for r in range(26)]
        assert all(len(row) == total_cols for row in rows)
        grid = TileGrid(rows)
        val = validate_level(grid, start_col=3, goal_col=boss_col, allow_dash=True, allow_walljump=True)
        assert val.passed, f"{name} failed reachability: {val.reason}"
        res.append((name, total_cols, chk_xy, rows))

    gen_objs = []
    for name, seed, sidx, total_cols, bc_idx in GENERATED_PRESETS:
        st = generate_stage(seed=seed, stage_idx=sidx, total_cols=total_cols, boss_chamber_idx=bc_idx, total_stages=TOTAL_STAGES)
        assert st.strict_passed, f"{name} (seed={seed}) bypassed strict quality gate"
        assert len(st.enemies) >= 5, f"{name} has too few enemies ({len(st.enemies)})"
        assert len(st.hazards) >= 1, f"{name} has no hazards"
        if sidx == TOTAL_STAGES - 1:
            assert any(h.kind == 2 for h in st.hazards), f"{name} final stage should showcase a firebar"
        assert any(p.kind == PUP_HEART for p in st.pickups), f"{name} missing guaranteed heart"
        grid = TileGrid(st.rows)
        for p in st.pickups:
            pc = p.x >> 3
            pr = (p.y - 24) >> 3
            assert grid.col_at_rc(pr, pc) < COL_SPIKE, f"{name} pickup {p} embedded in solid/spike"
            assert any(
                grid.col_at_rc(pr + dr, pc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)
            ), f"{name} pickup {p} has no standable ledge below"
        res.append((name, st.cols, st.checkpoint, st.rows))
        gen_objs.append(st)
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

    lines = [
        "/* Auto-generated by tools/compile_adventure.py — RLE (count, char) terminated by 0 */",
        "#ifndef ADVENTURE_LEVELS_H",
        "#define ADVENTURE_LEVELS_H",
        "",
    ]
    for name, cols, chk_xy, rows in stages:
        enc = rle_encode(rows, cols)
        lines.append(f"static const unsigned char {name}_rle[{len(enc)}] = {{")
        for off in range(0, len(enc), 16):
            chunk = ", ".join(f"0x{b:02X}" for b in enc[off:off + 16])
            lines.append(f"    {chunk},")
        lines.append("};")
        lines.append("")
        print(f"{name}: {26 * cols} -> {len(enc)} bytes RLE (cols={cols}, chk={chk_xy})")

    lines.append("static const unsigned char adv_stage_cols[4] = { " + ", ".join(str(s[1]) for s in stages) + " };")
    lines.append("static const unsigned int  adv_stage_chk_x[4] = { " + ", ".join(str(s[2][0]) for s in stages) + " };")
    lines.append("static const unsigned char adv_stage_chk_y[4] = { " + ", ".join(str(s[2][1]) for s in stages) + " };")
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
                if h.kind == 2:
                    packed = ((h.radius & 0xFF) << 8) | (h.phase & 0xFF)
                    lines.append(f"        {{ {h.kind}, {h.x}, {h.y}, {h.vx}, {h.minx}, {packed}, {h.balls} }},")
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

    lines.append("#endif /* ADVENTURE_LEVELS_H */")
    with open(OUT_H, "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
