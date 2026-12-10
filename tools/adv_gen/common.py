"""Shared data structures, boss chambers, intro/arena stamps, and safety helpers for v3."""

import random
from dataclasses import dataclass

from .challenges import (
    FIREBAR_ARM_PX,
    HZ_FIREBAR,
    PUP_BOLT,
    PUP_HEART,
    EnemySpec,
    HazardSpec,
    PickupSpec,
)
from .physics import ARENA_ROWS, COL_ONEWAY, COL_SOLID, COL_SPIKE, TileGrid
from .validator import ValidationResult

MAX_ENEMIES = 10
MAX_HAZARDS = 4
MAX_PICKUPS = 6

# Boss Chambers (26x32 each): adapted from multiplayer arenas with zero environmental hazards
BOSS_CHAMBER_0 = [
    "================================",
    "%L............................L%",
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
    "||||||||||||||||||||||||||||||||",
    "%..L........................L..%",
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
    "================================",
    "%..L........................L..%",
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
    "||||||||||||||||||||||||||||||||",
    "%..L........................L..%",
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
    "||||||||||||||||||||||||||||||||",
    "%..L........................L..%",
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
    "================================",
    "%L............................L%",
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
    "================================",
    "%..L........................L..%",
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
    "||||||||||||||||||||||||||||||||",
    "%..L........................L..%",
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
    ceil_ch = "=" if stage_idx == 0 else "|"
    for c in range(0, 7):
        canvas[0][c] = ceil_ch
        if c == 0:
            for r in range(1, 22):
                canvas[r][c] = "%"
        canvas[22][c] = "#"
        for r in range(23, 26):
            canvas[r][c] = "%"
    canvas[1][3] = "L"
    if stage_idx == 0:
        canvas[21][2] = "T"
        canvas[21][3] = "M"
        canvas[21][4] = "R"
    else:
        canvas[21][2] = "W"
        canvas[21][4] = "L"
    return 22


def _stamp_mixed_intro(canvas: list[list[str]], stage_idx: int, nrows: int = 52) -> int:
    """Safe start room for tall stages: floor row nrows-26, solid below, left wall."""
    floor = nrows - 26
    for c in range(0, 7):
        canvas[0][c] = "|"
        canvas[floor][c] = "#"
        for r in range(floor + 1, nrows):
            canvas[r][c] = "%"
    for r in range(1, floor):
        canvas[r][0] = "%"
    canvas[1][3] = "L"
    canvas[floor - 1][2] = "W"
    canvas[floor - 1][4] = "L"
    return floor


def _stamp_mixed_arena(
    canvas: list[list[str]],
    floor_row: int,
    arena_c0: int = 50,
    ncols: int = 64,
    nrows: int = 52,
) -> int:
    """Compact end arena for tall stages: open drop shaft above, flat floor, solid right edge."""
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
    return floor_row


def _decorate_background(canvas: list[list[str]], rng: random.Random, stage_idx: int, boss_col: int = 96) -> None:
    """Add safe decorative lanterns and mountains in empty upper sky tiles."""
    for c in range(10, boss_col - 4, 11):
        if canvas[1][c] == "." and canvas[2][c] == ".":
            canvas[1][c] = "L"
    if stage_idx == 0:
        for c in range(14, boss_col - 6, 26):
            if all(canvas[r][c + dc] == "." for r in range(3, 5) for dc in range(-1, 2)):
                canvas[3][c] = "A"
                canvas[4][c - 1] = "A"
                canvas[4][c] = "A"
                canvas[4][c + 1] = "A"


def _hz_near_cx(h: HazardSpec, cx: int, cy: int) -> bool:
    if h.kind == HZ_FIREBAR:
        rr = FIREBAR_ARM_PX
        return h.x - rr - 16 <= cx <= h.x + rr + 16 and abs(h.y - (cy + 6)) <= rr + 16
    return h.minx - 16 <= cx <= h.maxx + 16 and abs(h.y - (cy + 6)) <= 24


def _hz_near_hx(h: HazardSpec, hx: int, hy: int) -> bool:
    if h.kind == HZ_FIREBAR:
        rr = FIREBAR_ARM_PX
        return h.x - rr - 8 <= hx <= h.x + rr + 8 and abs(h.y - hy) <= rr + 8
    return h.minx - 8 <= hx <= h.maxx + 8 and abs(h.y - hy) <= 16


def _pick_checkpoint(
    grid: TileGrid,
    val: ValidationResult,
    boss_col: int,
    hazards: list[HazardSpec],
    enemies: list[EnemySpec],
) -> tuple[int, int] | None:
    """Safest mid-stage checkpoint ledge, in world pixels, or None."""
    mid_col = boss_col // 2
    cand_chk: list[tuple[int, int, int, int]] = []
    for li in val.visited_indices:
        ld = val.ledges[li]
        if ld.c_end < 12 or ld.c_start > boss_col - 12 or ld.row < 6:
            continue
        for c in range(max(10, ld.c_start + 1), min(boss_col - 10, ld.c_end - 1) + 1):
            if any(grid.col_at_rc(ld.row - dr, c) >= COL_SPIKE for dr in range(1, 5)):
                continue
            cx = c * 8
            cy = 24 + ld.row * 8 - 14
            haz_near = any(_hz_near_cx(h, cx, cy) for h in hazards)
            en_near = any(abs(e.x - cx) <= 24 and abs(e.y - cy) <= 20 for e in enemies)
            if haz_near or en_near:
                continue
            kind_pen = 0 if ld.kind == COL_SOLID else 1
            cand_chk.append((kind_pen, abs(c - mid_col), cx, cy))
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
    if camp_d >= 0.70 and len(pickups) < 2:
        cand_extra = [s for s in _safe_ledge_spots(grid, val, boss_col, hazards, mid_col) if s[2] not in used_px]
        if not cand_extra:
            return "No second safe standable ledge found for late-stage pickup"
        _, _, ex, ey = cand_extra[0]
        if len(pickups) >= MAX_PICKUPS:
            return "No pickup slot left for late-stage second pickup"
        pickups.append(PickupSpec(PUP_BOLT, ex, ey))

    for p in pickups:
        pc = p.x >> 3
        pr = (p.y - 24) >> 3
        if grid.col_at_rc(pr, pc) >= COL_SPIKE or not any(
            grid.col_at_rc(pr + dr, pc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)
        ):
            return "Pickup placed inside solid/spike or without nearby standable ledge"
    return None
