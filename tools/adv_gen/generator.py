"""Seeded constraint-based procedural parkour level generator for BOWKAI Adventure Mode."""

import random
from dataclasses import dataclass, field

from .challenges import (
    CHALLENGE_BUILDERS,
    Chunk,
    EN_ARCHER,
    EnemySpec,
    HazardSpec,
    PUP_HEART,
    PickupSpec,
)
from .physics import ADV_COLS, ARENA_ROWS, COL_ONEWAY, COL_SOLID, TileGrid
from .scorer import score_chunk, score_trajectory, target_difficulty
from .validator import Ledge, ValidationResult, find_jump_path, validate_level

MAX_ENEMIES = 8
MAX_HAZARDS = 3
MAX_PICKUPS = 5

BOSS_CHAMBER_0 = [
    "================================",
    "..............................L%",
    "...............................%",
    "........A......................%",
    ".......AAA.....................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "..........................TMMMR%",
    "......----................P...P%",
    "..................------..W...W%",
    "...............................%",
    "...............................%",
    "...............................%",
    ".............------......------%",
    "...............................%",
    "...............................%",
    "...............................%",
    "....L..........................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "################################",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
]

BOSS_CHAMBER_1 = [
    "||||||||||||||||||||||||||||||||",
    "..............................L%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "......----.....................%",
    "..................------.......%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...........-----..........-----%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "################################",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
]


@dataclass
class PlacedChunk:
    name: str
    c_start: int
    c_end: int
    entry_row: int
    exit_row: int
    target_diff: float
    realized_diff: float


@dataclass
class GeneratedStage:
    seed: int
    used_seed: int
    stage_idx: int
    rows: list[str]
    enemies: list[EnemySpec]
    hazards: list[HazardSpec]
    pickups: list[PickupSpec]
    placed_chunks: list[PlacedChunk]
    validation: ValidationResult


def _stamp_boss_chamber(canvas: list[list[str]], stage_idx: int) -> None:
    tmpl = BOSS_CHAMBER_0 if stage_idx == 0 else BOSS_CHAMBER_1
    for r in range(ARENA_ROWS):
        for dx, ch in enumerate(tmpl[r]):
            canvas[r][96 + dx] = ch


def _stamp_intro(canvas: list[list[str]], stage_idx: int) -> int:
    """Create guaranteed safe P1 start room (cols 0..6, floor row 22)."""
    ceil_ch = "=" if stage_idx == 0 else "|"
    for c in range(0, 7):
        canvas[0][c] = ceil_ch
        if c == 0:
            for r in range(1, 22):
                canvas[r][c] = "%"
        canvas[22][c] = "#"
        for r in range(23, 26):
            canvas[r][c] = "%"
    # Torch + bamboo/shoji detail
    canvas[1][3] = "L"
    if stage_idx == 0:
        canvas[21][2] = "T"
        canvas[21][3] = "M"
        canvas[21][4] = "R"
    else:
        canvas[21][2] = "W"
        canvas[21][4] = "L"
    return 22


def _stamp_chunk(canvas: list[list[str]], chunk: Chunk, c0: int) -> None:
    for r in range(ARENA_ROWS):
        for dx in range(chunk.width):
            if c0 + dx < 96:
                canvas[r][c0 + dx] = chunk.cols[r][dx]


def _clear_cols(canvas: list[list[str]], c0: int, c1: int, stage_idx: int) -> None:
    ceil_ch = "=" if stage_idx == 0 else "|"
    for c in range(c0, min(96, c1)):
        canvas[0][c] = ceil_ch
        for r in range(1, ARENA_ROWS):
            canvas[r][c] = "."


def _choose_candidate_types(rng: random.Random, diff: float, prev_name: str, need_recovery: bool) -> list[str]:
    if need_recovery:
        return ["recovery", "gap_jump"]
    if diff < 0.30:
        pool = ["gap_jump", "oneway_tiers", "patrol_bridge"]
    elif diff < 0.56:
        pool = ["oneway_tiers", "spike_pit", "patrol_bridge", "cracked_gate", "wall_chimney", "gap_jump"]
    else:
        pool = ["spike_pit", "wall_climb", "sawblade_archer", "wall_chimney", "patrol_bridge", "oneway_tiers", "cracked_gate", "gap_jump"]

    pool = [p for p in pool if p != prev_name]
    rng.shuffle(pool)
    return pool[:5]


def _decorate_background(canvas: list[list[str]], rng: random.Random, stage_idx: int) -> None:
    """Add safe decorative lanterns, bamboo stalks, or backdrop pillars in empty upper sky tiles."""
    for c in range(10, 92, 11):
        if canvas[1][c] == "." and canvas[2][c] == ".":
            canvas[1][c] = "L"
    if stage_idx == 0:
        for c in range(14, 90, 26):
            if all(canvas[r][c + dc] == "." for r in range(3, 5) for dc in range(-1, 2)):
                canvas[3][c] = "A"
                canvas[4][c - 1] = "A"
                canvas[4][c] = "A"
                canvas[4][c + 1] = "A"


def generate_stage(
    seed: int,
    stage_idx: int = 0,
    max_attempts: int = 12,
) -> GeneratedStage:
    """Generate a complete validated 26x128 parkour stage deterministically from seed."""
    boss_row = 23 if stage_idx == 0 else 22
    last_err = ""

    for attempt in range(max_attempts):
        sub_seed = seed + attempt * 9973
        rng = random.Random(sub_seed)
        canvas = [["." for _ in range(ADV_COLS)] for _ in range(ARENA_ROWS)]
        for c in range(ADV_COLS):
            canvas[0][c] = "=" if stage_idx == 0 else "|"

        cur_row = _stamp_intro(canvas, stage_idx)
        _stamp_boss_chamber(canvas, stage_idx)

        cur_col = 7
        prev_exit_ledge = Ledge(row=cur_row, c_start=1, c_end=6, kind=COL_SOLID)
        placed: list[PlacedChunk] = []
        enemies: list[EnemySpec] = []
        hazards: list[HazardSpec] = []
        pickups: list[PickupSpec] = []
        chunk_counts: dict[str, int] = {}
        prev_name = ""
        fatigue = 0.0
        backtracks = 0

        while cur_col < 86:
            rem = 96 - cur_col
            if rem <= 12:
                break

            tdiff = target_difficulty(cur_col, gauntlet_end=95, stage_idx=stage_idx)
            need_rec = (fatigue >= 1.35) or (36 <= cur_col <= 56 and chunk_counts.get("recovery", 0) == 0 and prev_name != "recovery")
            cand_types = _choose_candidate_types(rng, tdiff, prev_name, need_rec)

            best_tuple = None
            for cname in cand_types:
                builder = CHALLENGE_BUILDERS[cname]
                for _sample in range(3):
                    ch = builder(rng, cur_row, tdiff, theme=stage_idx)
                    if cur_col + ch.width > 94:
                        continue
                    if cur_col < 32:
                        gap_before = 1 if (cname != "recovery" and cur_col > 8) else 0
                    elif tdiff < 0.60:
                        gap_before = rng.randint(1, 3) if cname != "recovery" else 0
                    else:
                        gap_before = rng.randint(2, 4) if cname != "recovery" else 0
                    place_c = cur_col + gap_before
                    if place_c + ch.width > 94:
                        continue

                    _clear_cols(canvas, cur_col, place_c + ch.width, stage_idx)
                    _stamp_chunk(canvas, ch, place_c)
                    grid_tmp = TileGrid(["".join(r) for r in canvas])

                    entry_ledge = Ledge(
                        row=ch.entry_row,
                        c_start=place_c + ch.entry_span[0],
                        c_end=place_c + ch.entry_span[1],
                        kind=COL_SOLID,
                    )
                    bridge = find_jump_path(grid_tmp, prev_exit_ledge, entry_ledge, allow_walljump=True, allow_dash=(tdiff >= 0.72))
                    if not bridge.reachable:
                        continue

                    # Also verify internal traversal from chunk entry -> chunk exit (bounded scan for speed)
                    exit_ledge = Ledge(
                        row=ch.exit_row,
                        c_start=place_c + ch.exit_span[0],
                        c_end=place_c + ch.exit_span[1],
                        kind=COL_SOLID,
                    )
                    if ch.entry_span != ch.exit_span or ch.entry_row != ch.exit_row:
                        sub_val = validate_level(
                            grid_tmp,
                            start_col=entry_ledge.c_start,
                            goal_col=exit_ledge.c_start,
                            allow_dash=(tdiff >= 0.72),
                            allow_walljump=True,
                            min_col=place_c,
                            max_col=place_c + ch.width,
                        )
                        if not sub_val.passed:
                            continue

                    fit = score_chunk(ch, bridge, tdiff, chunk_counts=chunk_counts)
                    # Budget guard penalty if exceeding entity slots early
                    if len(enemies) + len(ch.enemies) > MAX_ENEMIES:
                        fit -= 0.15
                    if len(hazards) + len(ch.hazards) > MAX_HAZARDS:
                        fit -= 0.15

                    if best_tuple is None or fit > best_tuple[0]:
                        best_tuple = (fit, place_c, ch, bridge, entry_ledge, exit_ledge)

            if best_tuple is None:
                _clear_cols(canvas, cur_col, 95, stage_idx)
                if backtracks < 3 and placed:
                    last_p = placed.pop()
                    _clear_cols(canvas, last_p.c_start, 95, stage_idx)
                    cur_col = last_p.c_start
                    cur_row = last_p.entry_row
                    prev_exit_ledge = Ledge(row=cur_row, c_start=max(1, cur_col - 4), c_end=max(1, cur_col - 1), kind=COL_SOLID)
                    backtracks += 1
                    continue
                else:
                    # Emit safe connector bridge
                    gap_ch = CHALLENGE_BUILDERS["gap_jump"](rng, cur_row, 0.2, theme=stage_idx)
                    if cur_col + gap_ch.width <= 94:
                        _stamp_chunk(canvas, gap_ch, cur_col)
                        best_tuple = (
                            0.5,
                            cur_col,
                            gap_ch,
                            find_jump_path(TileGrid(["".join(r) for r in canvas]), prev_exit_ledge, Ledge(gap_ch.entry_row, cur_col, cur_col + gap_ch.entry_span[1], COL_SOLID)),
                            None,
                            Ledge(gap_ch.exit_row, cur_col + gap_ch.exit_span[0], cur_col + gap_ch.exit_span[1], COL_SOLID),
                        )
                    else:
                        break

            _, place_c, ch, bridge, _en, exit_ledge = best_tuple
            _clear_cols(canvas, cur_col, place_c + ch.width, stage_idx)
            _stamp_chunk(canvas, ch, place_c)

            px_off = place_c * 8
            for e in ch.enemies:
                if len(enemies) < MAX_ENEMIES:
                    if e.kind == EN_ARCHER:
                        enemies.append(EnemySpec(e.kind, e.x + px_off, e.y, e.vx, 0, 0, tmr=e.tmr or 50))
                    else:
                        enemies.append(EnemySpec(e.kind, e.x + px_off, e.y, e.vx, e.minx + px_off, e.maxx + px_off, tmr=e.tmr))
            for h in ch.hazards:
                if len(hazards) < MAX_HAZARDS:
                    hazards.append(HazardSpec(h.kind, h.x + px_off, h.y, h.vx, h.minx + px_off, h.maxx + px_off))
            for p in ch.pickups:
                if len(pickups) < MAX_PICKUPS:
                    pickups.append(PickupSpec(p.kind, p.x + px_off, p.y))

            real_d = 0.65 * ch.base_diff + 0.35 * score_trajectory(bridge)
            placed.append(PlacedChunk(ch.name, place_c, place_c + ch.width - 1, ch.entry_row, ch.exit_row, tdiff, real_d))
            chunk_counts[ch.name] = chunk_counts.get(ch.name, 0) + 1

            if ch.name == "recovery":
                fatigue = 0.0
            else:
                fatigue += real_d

            prev_name = ch.name
            cur_row = ch.exit_row
            cur_col = place_c + ch.width
            prev_exit_ledge = exit_ledge

        # Bridge final gap smoothly from cur_col into Boss Chamber (col 96, boss_row)
        # Leave optional 2-tile threshold gap at cols cur_col..95 or flat approach step
        if cur_col < 96:
            bridge_row = max(boss_row - 2, min(23, cur_row))
            step_c = cur_col + (2 if 96 - cur_col >= 5 else 0)
            for c in range(step_c, 96):
                canvas[bridge_row][c] = "#"
                for r in range(bridge_row + 1, 26):
                    canvas[r][c] = "%"
            # Ensure doorway headroom above cols 94..96
            for c in range(max(7, step_c - 1), 98):
                for r in range(max(1, min(bridge_row, boss_row) - 4), min(bridge_row, boss_row)):
                    if canvas[r][c] in ("#", "%", "=", "|", "^", "v", "*"):
                        canvas[r][c] = "."

        # Guarantee at least one PUP_HEART in every generated stage (crucial for 3-HP balance)
        if not any(p.kind == PUP_HEART for p in pickups) and placed:
            target_ch = placed[len(placed) // 2]
            hx = ((target_ch.c_start + target_ch.c_end) // 2) * 8
            hy = 24 + max(6, target_ch.entry_row - 2) * 8
            if len(pickups) < MAX_PICKUPS:
                pickups.append(PickupSpec(PUP_HEART, hx, hy))
            else:
                pickups[0] = PickupSpec(PUP_HEART, pickups[0].x, pickups[0].y)

        _decorate_background(canvas, rng, stage_idx)
        rows_out = ["".join(r) for r in canvas]
        grid = TileGrid(rows_out)
        val = validate_level(grid, start_col=3, goal_col=96, allow_dash=True, allow_walljump=True)
        if val.passed:
            return GeneratedStage(
                seed=seed,
                used_seed=sub_seed,
                stage_idx=stage_idx,
                rows=rows_out,
                enemies=enemies,
                hazards=hazards,
                pickups=pickups,
                placed_chunks=placed,
                validation=val,
            )
        last_err = val.reason

    raise RuntimeError(f"Failed to validate generated stage for seed={seed} after {max_attempts} attempts: {last_err}")
