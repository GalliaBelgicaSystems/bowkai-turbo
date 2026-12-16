"""Shared data structures, boss chambers, intro/arena stamps, and safety helpers for v3."""

import random
from dataclasses import dataclass

from .challenges import (
    FIREBAR_ARM_PX,
    HZ_FIREBAR,
    HZ_PLAT,
    HZ_VPLAT,
    HZ_VSAW,
    PUP_BOLT,
    PUP_CRYSTAL,
    PUP_HEART,
    EnemySpec,
    HazardSpec,
    PickupSpec,
)
from .physics import ARENA_ROWS, COL_ONEWAY, COL_SOLID, COL_SPIKE, TileGrid
from .validator import ValidationResult

MAX_ENEMIES = 10
MAX_HAZARDS = 8
MAX_PICKUPS = 6

# Boss Chambers (26x32 each): adapted from multiplayer arenas with zero environmental hazards
BOSS_CHAMBER_0 = [
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%......AAA............AAA......%",
    "%.....AAAAA..........AAAAA.....%",
    "%..............................%",
    "%..............A...............%",
    "%.............AAA..............%",
    "%..............................%",
    "%.........................TMMMR%",
    "%.....----................P...P%",
    "%.................------..W...W%",
    "%..............................%",
    "%..L.......................L...%",
    "%........------................%",
    "%....................------....%",
    "%..............................%",
    "%..............................%",
    "......----........----.........%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...F.B....................B.F..%",
    "################################",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
]

BOSS_CHAMBER_1 = [
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%....----..............----....%",
    "%..............................%",
    "%............######............%",
    "%............%%%%%%............%",
    "%..W........................W..%",
    "%..............................%",
    "%..-----................-----..%",
    "%..............................%",
    "%..L........................L..%",
    "%...........========...........%",
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "....------............------...%",
    "...............................%",
    "...............................%",
    "...............................%",
    "################################",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
]

BOSS_CHAMBER_2 = [
    "%..............................%",
    "%..............................%",
    "%...........TMMMMMMR...........%",
    "%...........P......P...........%",
    "%...........P......P...........%",
    "%..............................%",
    "%...........========...........%",
    "%....----..............----....%",
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%..-----..TMMMMMMMMMMR..-----..%",
    "%.........P....LL....P.........%",
    "%.........P..........P.........%",
    "%.........P..........P.........%",
    "%...........========...........%",
    "%..............................%",
    "....-----..............-----...%",
    "...............................%",
    "...............................%",
    "...AA......................AA..%",
    "################################",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
]

BOSS_CHAMBER_3 = [
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%....----..............----....%",
    "%...........TMMMMMMR...........%",
    "%...........P......P...........%",
    "%...........P......P...........%",
    "%...........========...........%",
    "%..............................%",
    "%..----..................----..%",
    "%..W........................W..%",
    "%..............................%",
    "%..........----------..........%",
    "%..............................%",
    "%..L........................L..%",
    "%....------..........------....%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "################################",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
]

BOSS_CHAMBER_4 = [
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%......AAA............AAA......%",
    "%.....AAAAA..........AAAAA.....%",
    "%..............................%",
    "%....----..............----....%",
    "%..............................%",
    "%...........TMMMMMMR...........%",
    "%...........P......P...........%",
    "%...........========...........%",
    "%..............................%",
    "%..W........................W..%",
    "%......------.........------...%",
    "%..............................%",
    "%..L........................L..%",
    "%...........========...........%",
    "%..............................%",
    "....------............------...%",
    "...............................%",
    "...............................%",
    "...F.B....................B.F..%",
    "################################",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
]

BOSS_CHAMBER_5 = [
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%.....AAAAA..........AAAAA.....%",
    "%......AAA............AAA......%",
    "%..............................%",
    "%..............A...............%",
    "%.............AAA..............%",
    "%..............................%",
    "%.........................TMMMR%",
    "%.....----................P...P%",
    "%.................------.W...W.%",
    "%..............................%",
    "%..L.......................L...%",
    "%........------................%",
    "%....................------....%",
    "%..............................%",
    "%..............................%",
    "......----........----.........%",
    "...............................%",
    "...............................%",
    "...AA......................AA..%",
    "################################",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
]

BOSS_CHAMBER_6 = [
    "%..............................%",
    "%..............................%",
    "%...........TMMMMMMR...........%",
    "%...........P......P...........%",
    "%...........P......P...........%",
    "%..............................%",
    "%....----..............----....%",
    "%..............................%",
    "%............######............%",
    "%............%%%%%%............%",
    "%..W........................W..%",
    "%..............................%",
    "%..-----................-----..%",
    "%..............................%",
    "%..L........................L..%",
    "%...........========...........%",
    "%..............................%",
    "%..............................%",
    "....------............------...%",
    "...............................%",
    "...............................%",
    "...............................%",
    "################################",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
]

BOSS_CHAMBER_7 = [
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%..............................%",
    "%......AAA............AAA......%",
    "%....----..............----....%",
    "%...........TMMMMMMR...........%",
    "%...........P......P...........%",
    "%...........P......P...........%",
    "%...........========...........%",
    "%..----..................----..%",
    "%..............................%",
    "%..W........................W..%",
    "%..............................%",
    "%..........----------..........%",
    "%..L........................L..%",
    "%....------..........------....%",
    "%..............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "...............................%",
    "################################",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
    "%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%",
]

BOSS_CHAMBERS = [
    BOSS_CHAMBER_0,
    BOSS_CHAMBER_1,
    BOSS_CHAMBER_2,
    BOSS_CHAMBER_3,
    BOSS_CHAMBER_4,
    BOSS_CHAMBER_5,
    BOSS_CHAMBER_6,
    BOSS_CHAMBER_7,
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
    cols: int
    boss_col: int
    checkpoint: tuple[int, int]
    rows: list[str]
    enemies: list[EnemySpec]
    hazards: list[HazardSpec]
    pickups: list[PickupSpec]
    placed_chunks: list[PlacedChunk]
    validation: ValidationResult
    strict_passed: bool = True
    archetype: str = ""
    checkpoint2: tuple[int, int] = (0, 0)
    checkpoint3: tuple[int, int] = (0, 0)
    has_portal: bool = False


def _stamp_boss_chamber(canvas: list[list[str]], boss_chamber_idx: int, boss_col: int) -> None:
    tmpl = BOSS_CHAMBERS[boss_chamber_idx]
    assert len(tmpl) == ARENA_ROWS, f"BOSS_CHAMBER_{boss_chamber_idx} has {len(tmpl)} rows, want {ARENA_ROWS}"
    floor = [r for r, t in enumerate(tmpl) if t == "#" * 32]
    want_floor = [23] if boss_chamber_idx == 0 else [22]
    assert floor == want_floor, f"BOSS_CHAMBER_{boss_chamber_idx} floor at {floor}, want {want_floor}"
    for r in range(ARENA_ROWS):
        assert len(tmpl[r]) == 32, f"BOSS_CHAMBER_{boss_chamber_idx} row {r} len {len(tmpl[r])}"
        for dx, ch in enumerate(tmpl[r]):
            canvas[r][boss_col + dx] = ch


def _stamp_intro(canvas: list[list[str]], stage_idx: int) -> int:
    """Create guaranteed safe P1 start room (cols 0..6, floor row 22)."""
    for c in range(0, 7):
        if c == 0:
            for r in range(0, 22):
                canvas[r][c] = "%"
        canvas[22][c] = "#"
        for r in range(23, 26):
            canvas[r][c] = "%"
    if stage_idx == 0:
        canvas[21][2] = "T"
        canvas[21][3] = "M"
        canvas[21][4] = "R"
    else:
        canvas[21][2] = "W"
        canvas[21][4] = "L"
    return 22


def _stamp_mixed_intro(canvas: list[list[str]], stage_idx: int, nrows: int = 52, floor_row: int | None = None) -> int:
    """Safe start room for tall stages: floor row (default nrows-26), solid below, left wall."""
    floor = floor_row if floor_row is not None else (nrows - 26)
    for c in range(0, 7):
        canvas[floor][c] = "#"
        for r in range(floor + 1, nrows):
            canvas[r][c] = "%"
    for r in range(0, floor):
        canvas[r][0] = "%"
    canvas[floor - 1][2] = "W"
    canvas[floor - 1][4] = "L"
    return floor


def _stamp_mixed_arena(
    canvas: list[list[str]],
    floor_row: int,
    arena_c0: int = 50,
    ncols: int = 64,
    nrows: int = 52,
    portal: bool = False,
    boss_chamber_idx: int = 0,
) -> int:
    """Full-screen 32-col boss arena (or compact Zone 0 portal shrine) for tall/hybrid stages."""
    if not portal and ncols - arena_c0 >= 32:
        # Place boss floor at nrows - 5 (y=200px at boss_cam_y = nrows*8 - 216),
        # matching flat stages with a full 256x200 open arena and 4 solid ground rows.
        floor_row = nrows - 5
        r_top = floor_row - 22  # nrows - 27: row 0 of 26-row BOSS_CHAMBERS (screen y=24)
        top_clear = max(1, nrows - 30)
        for r in range(top_clear, nrows):
            for c in range(arena_c0, ncols):
                canvas[r][c] = "." if r < floor_row else "%"
        tmpl = BOSS_CHAMBERS[boss_chamber_idx]
        for dr in range(ARENA_ROWS):
            rr = r_top + dr
            if not (1 <= rr < nrows):
                continue
            for dx, ch in enumerate(tmpl[dr]):
                canvas[rr][arena_c0 + dx] = ch
        # Fill top wall/columns up to ceiling & solid floor at very bottom row
        for r in range(top_clear, r_top):
            canvas[r][arena_c0] = "%"
            canvas[r][ncols - 1] = "%"
        for c in range(arena_c0, ncols):
            canvas[nrows - 1][c] = "%"
        # Carve generous 6-tile entrance doorway on the left arena wall above floor_row
        for r in range(max(top_clear + 1, floor_row - 6), floor_row):
            canvas[r][arena_c0] = "."
        return floor_row

    floor_row = max(nrows - 20, min(nrows - 10, floor_row))
    for c in range(arena_c0 - 3, ncols):
        if c >= arena_c0:
            for r in range(1, floor_row):
                canvas[r][c] = "."
        canvas[floor_row][c] = "#"
        for r in range(floor_row + 1, nrows):
            canvas[r][c] = "%"
    for r in range(1, nrows):
        canvas[r][ncols - 1] = "%"
    if portal:
        pc = arena_c0 + 5
        for c, t in enumerate("TMMMMR", start=pc - 2):
            canvas[floor_row - 4][c] = t
        canvas[floor_row - 3][pc - 2] = "P"
        canvas[floor_row - 3][pc + 3] = "P"
        canvas[floor_row - 2][pc - 2] = "P"
        canvas[floor_row - 2][pc + 3] = "P"
        canvas[floor_row - 1][pc - 2] = "P"
        canvas[floor_row - 1][pc + 3] = "P"
        canvas[floor_row - 2][pc] = "O"
        canvas[floor_row - 2][pc + 1] = "O"
        canvas[floor_row - 1][pc] = "O"
        canvas[floor_row - 1][pc + 1] = "O"
    return floor_row


def _stamp_portal_exit(canvas: list[list[str]], stage_idx: int, portal_col: int, total_cols: int, floor_row: int = 22) -> None:
    """Stamp a 16-col flat Zone 0 exit shrine containing the Warp Portal 'O'."""
    for c in range(portal_col, total_cols):
        for r in range(0, floor_row):
            canvas[r][c] = "."
        canvas[floor_row][c] = "#"
        for r in range(floor_row + 1, ARENA_ROWS):
            canvas[r][c] = "%"
    for r in range(0, ARENA_ROWS):
        canvas[r][total_cols - 1] = "%"
    pc = portal_col + 6
    for c, t in enumerate("TMMMMR", start=pc - 2):
        canvas[floor_row - 4][c] = t
    for dr in (1, 2, 3):
        canvas[floor_row - dr][pc - 2] = "P"
        canvas[floor_row - dr][pc + 3] = "P"
    canvas[floor_row - 2][pc] = "O"
    canvas[floor_row - 2][pc + 1] = "O"
    canvas[floor_row - 1][pc] = "O"
    canvas[floor_row - 1][pc + 1] = "O"
    canvas[floor_row - 1][portal_col + 2] = "L"
    canvas[floor_row - 1][total_cols - 3] = "L"


def _decorate_background(canvas: list[list[str]], rng: random.Random, stage_idx: int, boss_col: int = 96) -> None:
    """Add safe decorative lanterns (only under ceilings) and mountains in empty upper sky tiles."""
    for c in range(10, boss_col - 4, 11):
        if canvas[0][c] != "." and canvas[1][c] == "." and canvas[2][c] == ".":
            canvas[1][c] = "L"
    if stage_idx == 0:
        for c in range(14, boss_col - 6, 26):
            if all(canvas[r][c + dc] == "." for r in range(3, 5) for dc in range(-1, 2)):
                canvas[3][c] = "A"
                canvas[4][c - 1] = "A"
                canvas[4][c] = "A"
                canvas[4][c + 1] = "A"


def _hz_near_cx(h: HazardSpec, cx: int, cy: int) -> bool:
    if h.kind in (HZ_PLAT, HZ_VPLAT):
        return False
    if h.kind == HZ_FIREBAR:
        rr = FIREBAR_ARM_PX
        return h.x - rr - 16 <= cx <= h.x + rr + 16 and abs(h.y - (cy + 6)) <= rr + 16
    if h.kind == HZ_VSAW:
        return abs(h.x - cx) <= 24 and h.minx - 16 <= cy + 6 <= h.maxx + 16
    return h.minx - 16 <= cx <= h.maxx + 16 and abs(h.y - (cy + 6)) <= 24


def _hz_near_hx(h: HazardSpec, hx: int, hy: int) -> bool:
    if h.kind in (HZ_PLAT, HZ_VPLAT):
        return False
    if h.kind == HZ_FIREBAR:
        rr = FIREBAR_ARM_PX
        return h.x - rr - 8 <= hx <= h.x + rr + 8 and abs(h.y - hy) <= rr + 8
    if h.kind == HZ_VSAW:
        return abs(h.x - hx) <= 16 and h.minx - 8 <= hy <= h.maxx + 8
    return h.minx - 8 <= hx <= h.maxx + 8 and abs(h.y - hy) <= 16


def _pick_three_checkpoints(
    grid: TileGrid,
    val: ValidationResult,
    goal_col: int,
    hazards: list[HazardSpec],
    enemies: list[EnemySpec],
) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int]] | None:
    """Pick up to three safe checkpoint ledges along the validated path (~25%, ~50%, ~75%)."""
    spine_pos: dict[tuple[int, int, int], float] = {}
    n_edges = max(1, len(val.path_edges))
    for idx, edge in enumerate(val.path_edges):
        k = (edge.dst.row, edge.dst.c_start, edge.dst.c_end)
        if k not in spine_pos:
            spine_pos[k] = (idx + 1) / float(n_edges)

    cands: list[tuple[int, float, int, int]] = []
    for li in val.visited_indices:
        ld = val.ledges[li]
        if ld.c_end < 12 or ld.c_start > goal_col - 10 or ld.row < 6:
            continue
        k = (ld.row, ld.c_start, ld.c_end)
        prog = spine_pos.get(k, min(0.95, max(0.05, ld.c_start / max(1, goal_col))))
        for c in range(max(10, ld.c_start + 1), min(goal_col - 8, ld.c_end - 1) + 1):
            if grid.tile_at_rc(ld.row, c) in ("C", "S"):
                continue
            if any(grid.col_at_rc(ld.row - dr, c) >= COL_SPIKE for dr in range(1, 5)):
                continue
            cx = c * 8
            cy = 24 + ld.row * 8 - 14
            if any(_hz_near_cx(h, cx, cy) for h in hazards):
                continue
            if any(abs(e.x - cx) <= 24 and abs(e.y - cy) <= 20 for e in enemies):
                continue
            kind_pen = 0 if ld.kind == COL_SOLID else 1
            cands.append((kind_pen, prog, cx, cy))
    if not cands:
        return None
    c1 = min(cands, key=lambda item: (item[0], abs(item[1] - 0.27)))
    chk1 = (c1[2], c1[3])
    cands2 = [
        item for item in cands
        if abs(item[2] - chk1[0]) + abs(item[3] - chk1[1]) >= 80 and item[1] >= c1[1] - 0.05
    ]
    if not cands2:
        cands2 = [item for item in cands if abs(item[2] - chk1[0]) + abs(item[3] - chk1[1]) >= 40]
    if not cands2:
        return chk1, (0, 0), (0, 0)
    c2 = min(cands2, key=lambda item: (item[0], abs(item[1] - 0.54)))
    chk2 = (c2[2], c2[3])
    cands3 = [
        item for item in cands
        if abs(item[2] - chk1[0]) + abs(item[3] - chk1[1]) >= 80
        and abs(item[2] - chk2[0]) + abs(item[3] - chk2[1]) >= 80
        and item[1] >= c2[1] - 0.05
    ]
    if not cands3:
        return chk1, chk2, (0, 0)
    c3 = min(cands3, key=lambda item: (item[0], abs(item[1] - 0.78)))
    chk3 = (c3[2], c3[3])
    return chk1, chk2, chk3


def _pick_two_checkpoints(
    grid: TileGrid,
    val: ValidationResult,
    goal_col: int,
    hazards: list[HazardSpec],
    enemies: list[EnemySpec],
) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """Pick two safe checkpoint ledges along the validated path (~1/3 and ~2/3)."""
    # Map each ledge along the validated spine to its path progress t in [0..1]
    spine_pos: dict[tuple[int, int, int], float] = {}
    n_edges = max(1, len(val.path_edges))
    for idx, edge in enumerate(val.path_edges):
        k = (edge.dst.row, edge.dst.c_start, edge.dst.c_end)
        if k not in spine_pos:
            spine_pos[k] = (idx + 1) / float(n_edges)

    cands: list[tuple[int, float, int, int]] = []
    for li in val.visited_indices:
        ld = val.ledges[li]
        if ld.c_end < 12 or ld.c_start > goal_col - 10 or ld.row < 6:
            continue
        k = (ld.row, ld.c_start, ld.c_end)
        prog = spine_pos.get(k, min(0.95, max(0.05, ld.c_start / max(1, goal_col))))
        for c in range(max(10, ld.c_start + 1), min(goal_col - 8, ld.c_end - 1) + 1):
            if grid.tile_at_rc(ld.row, c) in ("C", "S"):
                continue
            if any(grid.col_at_rc(ld.row - dr, c) >= COL_SPIKE for dr in range(1, 5)):
                continue
            cx = c * 8
            cy = 24 + ld.row * 8 - 14
            if any(_hz_near_cx(h, cx, cy) for h in hazards):
                continue
            if any(abs(e.x - cx) <= 24 and abs(e.y - cy) <= 20 for e in enemies):
                continue
            kind_pen = 0 if ld.kind == COL_SOLID else 1
            cands.append((kind_pen, prog, cx, cy))
    if not cands:
        return None
    # Checkpoint 1: safest near 1/3 progress (or col)
    c1 = min(cands, key=lambda item: (item[0], abs(item[1] - 0.34)))
    chk1 = (c1[2], c1[3])
    # Checkpoint 2: safest near 2/3 progress, distinct from chk1
    cands2 = [
        item for item in cands
        if abs(item[2] - chk1[0]) + abs(item[3] - chk1[1]) >= 96 and item[1] >= c1[1] - 0.05
    ]
    if not cands2:
        cands2 = [item for item in cands if abs(item[2] - chk1[0]) + abs(item[3] - chk1[1]) >= 48]
    if not cands2:
        return chk1, (0, 0)
    c2 = min(cands2, key=lambda item: (item[0], abs(item[1] - 0.68)))
    chk2 = (c2[2], c2[3])
    return chk1, chk2


def _pick_checkpoint(
    grid: TileGrid,
    val: ValidationResult,
    boss_col: int,
    hazards: list[HazardSpec],
    enemies: list[EnemySpec],
    target_prog: float = 0.68,
) -> tuple[int, int] | None:
    """Safest single checkpoint ledge ~20s before the boss (target_prog along validated path)."""
    spine_pos: dict[tuple[int, int, int], float] = {}
    n_edges = max(1, len(val.path_edges))
    for idx, edge in enumerate(val.path_edges):
        k = (edge.dst.row, edge.dst.c_start, edge.dst.c_end)
        if k not in spine_pos:
            spine_pos[k] = (idx + 1) / float(n_edges)

    cand_chk: list[tuple[int, float, int, int]] = []
    for li in val.visited_indices:
        ld = val.ledges[li]
        if ld.c_end < 12 or ld.c_start > boss_col - 10 or ld.row < 6:
            continue
        k = (ld.row, ld.c_start, ld.c_end)
        prog = spine_pos.get(k, min(0.92, max(0.08, ld.c_start / max(1, boss_col))))
        for c in range(max(10, ld.c_start + 1), min(boss_col - 8, ld.c_end - 1) + 1):
            if grid.tile_at_rc(ld.row, c) in ("C", "S"):
                continue
            if any(grid.col_at_rc(ld.row - dr, c) >= COL_SPIKE for dr in range(1, 5)):
                continue
            cx = c * 8
            cy = 24 + ld.row * 8 - 14
            haz_near = any(_hz_near_cx(h, cx, cy) for h in hazards)
            en_near = any(abs(e.x - cx) <= 24 and abs(e.y - cy) <= 20 for e in enemies)
            if haz_near or en_near:
                continue
            kind_pen = 0 if ld.kind == COL_SOLID else 1
            cand_chk.append((kind_pen, abs(prog - target_prog), cx, cy))
    if not cand_chk:
        return None
    cand_chk.sort()
    _, _, chk_x, chk_y = cand_chk[0]
    return chk_x, chk_y


def _safe_ledge_spots(
    grid: TileGrid,
    val: ValidationResult,
    boss_col: int,
    hazards: list[HazardSpec],
    mid_col: int,
) -> list[tuple[int, int, int, int]]:
    spots: list[tuple[int, int, int, int]] = []
    for li in val.visited_indices:
        ld = val.ledges[li]
        if ld.c_end < 8 or ld.c_start > boss_col - 8 or ld.row < 4:
            continue
        hr = ld.row - 2
        for c in range(max(7, ld.c_start), min(boss_col - 4, ld.c_end) + 1):
            if grid.tile_at_rc(ld.row, c) in ("C", "S"):
                continue
            if grid.col_at_rc(hr, c) >= COL_SPIKE or grid.col_at_rc(hr + 1, c) >= COL_SPIKE:
                continue
            if grid.col_at_rc(ld.row, c) not in (COL_SOLID, COL_ONEWAY):
                continue
            hx, hy = c * 8, 24 + hr * 8
            haz_near = any(_hz_near_hx(h, hx, hy) for h in hazards)
            spots.append((1 if haz_near else 0, abs(c - mid_col), hx, hy))
    spots.sort()
    return spots


def _place_guaranteed_pickups(
    pickups: list[PickupSpec],
    grid: TileGrid,
    val: ValidationResult,
    boss_col: int,
    hazards: list[HazardSpec],
    camp_d: float,
) -> str | None:
    """Guarantee a heart on a validated ledge, plus a second pickup on late stages."""
    mid_col = boss_col // 2
    used_px = {p.x for p in pickups}
    if not any(p.kind == PUP_HEART for p in pickups):
        cand_hearts = _safe_ledge_spots(grid, val, boss_col, hazards, mid_col)
        if not cand_hearts:
            return "No safe standable ledge found for guaranteed heart pickup"
        _, _, hx, hy = cand_hearts[0]
        used_px.add(hx)
        if len(pickups) < MAX_PICKUPS:
            pickups.append(PickupSpec(PUP_HEART, hx, hy))
        else:
            pickups[0] = PickupSpec(PUP_HEART, hx, hy)
    if camp_d >= 0.45 and len(pickups) < 2:
        cand_extra = [s for s in _safe_ledge_spots(grid, val, boss_col, hazards, mid_col) if s[2] not in used_px]
        if not cand_extra:
            return "No second safe standable ledge found for late-stage pickup"
        _, _, ex, ey = cand_extra[0]
        if len(pickups) >= MAX_PICKUPS:
            return "No pickup slot left for late-stage second pickup"
        pickups.append(PickupSpec(PUP_BOLT, ex, ey))

    for p in pickups:
        if p.kind == PUP_CRYSTAL:
            # Dash Crystals intentionally float mid-air over wide chasms!
            pc = p.x >> 3
            pr = (p.y - 24) >> 3
            if grid.col_at_rc(pr, pc) >= COL_SPIKE:
                return "Dash crystal placed inside solid/spike"
            continue
        pc = p.x >> 3
        pr = (p.y - 24) >> 3
        if grid.col_at_rc(pr, pc) >= COL_SPIKE or not any(
            grid.col_at_rc(pr + dr, pc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)
        ):
            return "Pickup placed inside solid/spike or without nearby standable ledge"
    return None
