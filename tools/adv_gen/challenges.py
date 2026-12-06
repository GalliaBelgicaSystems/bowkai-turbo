"""Parametric parkour challenge chunk builders for 26x128 NES Adventure grids."""

import random
from dataclasses import dataclass, field


# Entity types matching src/game.h
EN_SLIME = 1
EN_BAT = 2
EN_ARCHER = 3

PUP_SHIELD = 1
PUP_WINGS = 2
PUP_BOMB = 3
PUP_DRILL = 4
PUP_BOLT = 5
PUP_HEART = 9


@dataclass
class EnemySpec:
    kind: int
    x: int
    y: int
    vx: int
    minx: int
    maxx: int
    tmr: int = 0


@dataclass
class HazardSpec:
    kind: int
    x: int
    y: int
    vx: int
    minx: int
    maxx: int


@dataclass
class PickupSpec:
    kind: int
    x: int
    y: int


@dataclass
class Chunk:
    name: str
    width: int
    cols: list[list[str]]  # [row][dx], 26 x width
    entry_row: int
    exit_row: int
    entry_span: tuple[int, int]  # (local c_start, local c_end)
    exit_span: tuple[int, int]   # (local c_start, local c_end)
    enemies: list[EnemySpec] = field(default_factory=list)
    hazards: list[HazardSpec] = field(default_factory=list)
    pickups: list[PickupSpec] = field(default_factory=list)
    base_diff: float = 0.3


def _empty_canvas(width: int, theme: int = 0) -> list[list[str]]:
    ceil_ch = "=" if theme == 0 else "|"
    g = [["." for _ in range(width)] for _ in range(26)]
    for c in range(width):
        g[0][c] = ceil_ch
    return g


def _fill_solid_pillar(g: list[list[str]], c0: int, c1: int, top_row: int, theme: int = 0) -> None:
    top_ch = "#" if theme == 0 else "="
    body_ch = "%" if theme == 0 else "%"
    if theme == 1 and top_row < 20:
        top_ch = "="
        body_ch = "="
    for c in range(c0, c1 + 1):
        g[top_row][c] = top_ch
        for r in range(top_row + 1, 26):
            g[r][c] = body_ch if (theme == 0 or top_row >= 20) else "."
    if theme == 1 and top_row < 20:
        # Floating timber platform is 1-tile thick '='
        pass


def _fill_floor_block(g: list[list[str]], c0: int, c1: int, top_row: int, theme: int = 0) -> None:
    top_ch = "#"
    body_ch = "%"
    for c in range(c0, c1 + 1):
        g[top_row][c] = top_ch
        for r in range(top_row + 1, 26):
            g[r][c] = body_ch


def _put_oneway(g: list[list[str]], c0: int, c1: int, row: int) -> None:
    for c in range(c0, c1 + 1):
        g[row][c] = "-"


def _row_to_py(row: int) -> int:
    # 8-px ground enemy sprite sits flush on top of floor row (y_floor - 8)
    return 24 + row * 8 - 8


def build_gap_jump(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Two ledges separated by a pit gap and optional elevation change."""
    if diff < 0.35:
        gap = rng.randint(1, 2)
        dy = rng.randint(-1, 1)
        w_in = rng.randint(3, 5)
        w_out = rng.randint(4, 6)
    elif diff < 0.65:
        gap = rng.randint(3, 4)
        dy = rng.randint(-2, 2)
        w_in = rng.randint(2, 4)
        w_out = rng.randint(3, 4)
    else:
        gap = rng.randint(4, 6)
        dy = rng.randint(-2, 2)
        w_in = rng.randint(2, 3)
        w_out = rng.randint(2, 3)

    exit_row = max(14, min(23, entry_row + dy))
    width = w_in + gap + w_out
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, w_in - 1, entry_row, theme)
    _fill_floor_block(g, w_in + gap, width - 1, exit_row, theme)

    # Occasional floating bridge over large gaps at lower diff
    if gap >= 5 and diff < 0.55:
        mid = w_in + (gap // 2) - 1
        _put_oneway(g, mid, mid + 2, min(entry_row, exit_row) + 1)

    enemies: list[EnemySpec] = []
    if gap >= 4 and diff >= 0.40 and rng.random() < 0.70:
        bat_r = max(6, min(entry_row, exit_row) - 5)
        enemies.append(EnemySpec(EN_BAT, (w_in + gap // 2) * 8, 24 + bat_r * 8, 1, w_in * 8, (width - 1) * 8))

    diff_est = min(0.90, 0.14 + 0.10 * gap + 0.06 * max(0, entry_row - exit_row) + max(0, (4 - w_out) * 0.06))
    return Chunk(
        name="gap_jump",
        width=width,
        cols=g,
        entry_row=entry_row,
        exit_row=exit_row,
        entry_span=(0, w_in - 1),
        exit_span=(w_in + gap, width - 1),
        enemies=enemies,
        base_diff=diff_est,
    )


def build_oneway_tiers(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Ascending/descending sequence of one-way bridges with optional bonus upper pickup."""
    steps = 2 if diff < 0.45 else 3
    w_in = 3
    g_w = 1
    seg_w = 4 if diff < 0.55 else 3
    width = w_in + steps * (seg_w + 2) + 3
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, w_in - 1, entry_row, theme)
    cur_r = entry_row
    cur_c = w_in + g_w
    pickups: list[PickupSpec] = []
    enemies: list[EnemySpec] = []

    for i in range(steps):
        step_dy = rng.choice([-3, -2, -2, 2])
        next_r = max(10, min(22, cur_r + step_dy))
        _put_oneway(g, cur_c, cur_c + seg_w - 1, next_r)
        if i == steps - 1 and diff >= 0.25:
            pickups.append(PickupSpec(PUP_HEART if rng.random() < 0.55 else PUP_BOMB, (cur_c + 1) * 8, 24 + (next_r - 2) * 8))
        cur_r = next_r
        cur_c += seg_w + 2

    # Safety stone floor below for early game or pit below at higher diff
    if diff < 0.40:
        _fill_floor_block(g, w_in, width - 4, 24, theme)
    elif diff >= 0.55 and rng.random() < 0.6:
        enemies.append(EnemySpec(EN_BAT, (w_in + 4) * 8, 24 + max(6, entry_row - 6) * 8, 1, w_in * 8, (width - 3) * 8))

    exit_row = max(14, min(23, cur_r + rng.randint(0, 2)))
    exit_c0 = cur_c - 1
    _fill_floor_block(g, exit_c0, width - 1, exit_row, theme)

    return Chunk(
        name="oneway_tiers",
        width=width,
        cols=g,
        entry_row=entry_row,
        exit_row=exit_row,
        entry_span=(0, w_in - 1),
        exit_span=(exit_c0, width - 1),
        enemies=enemies,
        pickups=pickups,
        base_diff=0.25 + 0.10 * steps,
    )


def build_spike_pit(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Solid walkway interrupted by 1..3-tile spike beds and raised stepping blocks."""
    floor_r = max(18, min(23, entry_row))
    spike_len = 2 if diff < 0.50 else 3
    islands = 1 if diff < 0.72 else 2
    width = 3 + islands * (spike_len + 4) + 2
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, width - 1, floor_r + 1, theme)
    # Raise entry & exit ledges to match entry_row smoothly
    if entry_row < floor_r + 1:
        _fill_floor_block(g, 0, 2, entry_row, theme)

    c = 3
    for _ in range(islands):
        # Solid safe pad
        g[floor_r][c] = "#"
        g[floor_r][c + 1] = "#"
        c += 2
        # Spike bed sitting on floor_r + 1 (at row floor_r)
        for s in range(spike_len):
            g[floor_r][c + s] = "^"
        c += spike_len
        # Raised 1-tile step block for variety
        g[floor_r][c] = "#"
        g[floor_r][c + 1] = "#"
        c += 2

    g[floor_r][width - 2] = "#"
    g[floor_r][width - 1] = "#"

    # High ceiling spikes only if floor is low enough (>= 10 rows gap)
    if diff >= 0.55 and floor_r >= 20:
        for sc in range(5, width - 5):
            if sc % 5 in (0, 1):
                g[1][sc] = "v"

    enemies: list[EnemySpec] = []
    if diff >= 0.40:
        enemies.append(EnemySpec(EN_BAT, (width // 2) * 8, 24 + max(6, floor_r - 6) * 8, 1, 2 * 8, (width - 2) * 8))

    return Chunk(
        name="spike_pit",
        width=width,
        cols=g,
        entry_row=entry_row,
        exit_row=floor_r,
        entry_span=(0, 2),
        exit_span=(width - 4, width - 1),
        enemies=enemies,
        base_diff=0.35 + 0.12 * spike_len + 0.08 * islands,
    )


def build_wall_chimney(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Opposing vertical walls (4 tiles apart) requiring 1-2 wall jumps or one-way assist."""
    base_r = max(19, min(23, entry_row))
    top_r = max(11, base_r - rng.randint(5, 7))
    # Layout: [0..2 entry floor] [3..6 empty 4-tile shaft] [7..10 high wall & exit]
    width = 12
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, 5, base_r, theme)
    # Left pillar starting above head of entry (leaves 4-row doorway row base_r-4..base_r-1)
    left_top = max(5, top_r - 2)
    for r in range(left_top, base_r - 3):
        g[r][1] = "|" if theme == 1 else "%"
    # Right solid tower from top_r down to 25 (starts at col 7 -> shaft width = cols 2..6 = 5 tiles = 40px walljump corridor!)
    _fill_floor_block(g, 7, width - 1, top_r, theme)

    # Helpful one-way rung inside shaft if difficulty is moderate
    if diff < 0.65:
        mid_r = (base_r + top_r) // 2 + 1
        _put_oneway(g, 3, 5, mid_r)

    return Chunk(
        name="wall_chimney",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 5),
        exit_span=(7, width - 1),
        base_diff=0.55 if diff >= 0.65 else 0.42,
    )


def build_cracked_gate(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Elevated platform with destructible '*' barrier and optional high detour."""
    r = max(17, min(22, entry_row))
    width = 11
    g = _empty_canvas(width, theme)
    _fill_floor_block(g, 0, width - 1, r, theme)

    # Solid roof cap over gate + 2 tall '*' cracked tiles (cols 5, row r-2..r-1)
    g[r - 3][4] = "#"
    g[r - 3][5] = "#"
    g[r - 3][6] = "#"
    g[r - 2][5] = "*"
    g[r - 1][5] = "*"

    # Bypass bridge above roof
    _put_oneway(g, 2, 4, r - 4)
    pickups = [PickupSpec(PUP_DRILL if theme == 1 else PUP_BOLT, 5 * 8, 24 + (r - 5) * 8)]

    return Chunk(
        name="cracked_gate",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 3),
        exit_span=(6, width - 1),
        pickups=pickups,
        base_diff=0.45,
    )


def build_patrol_bridge(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Long solid arena walkway guarded by Slime patrol and optional Bat."""
    r = max(18, min(23, entry_row))
    gap_l = 2
    plat_w = rng.randint(6, 8)
    gap_r = 2
    width = 2 + gap_l + plat_w + gap_r + 2
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, 1, entry_row, theme)
    p0 = 2 + gap_l
    p1 = p0 + plat_w - 1
    _fill_floor_block(g, p0, p1, r, theme)
    _fill_floor_block(g, p1 + 1 + gap_r, width - 1, r, theme)

    # Overhead one-way catwalk for alternative route
    if plat_w >= 8:
        _put_oneway(g, p0 + 2, p1 - 2, r - 4)

    enemies = [
        EnemySpec(
            EN_SLIME,
            (p0 + plat_w // 2) * 8,
            _row_to_py(r),
            1 if rng.random() < 0.5 else -1,
            p0 * 8 + 4,
            (p1 + 1) * 8 - 16,
        )
    ]
    if diff >= 0.50:
        enemies.append(
            EnemySpec(
                EN_BAT,
                (p0 + 3) * 8,
                24 + max(6, r - 8) * 8,
                1,
                p0 * 8,
                p1 * 8,
            )
        )

    return Chunk(
        name="patrol_bridge",
        width=width,
        cols=g,
        entry_row=entry_row,
        exit_row=r,
        entry_span=(0, 1),
        exit_span=(p1 + 1 + gap_r, width - 1),
        enemies=enemies,
        base_diff=0.48 + (0.12 if len(enemies) > 1 else 0.0),
    )


def build_sawblade_archer(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Platform crossing featuring moving sawblade hazard and/or elevated Archer sentry."""
    r = max(18, min(23, entry_row))
    width = 14
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, 2, r, theme)
    _fill_floor_block(g, 5, 9, r, theme)
    _fill_floor_block(g, 11, width - 1, r, theme)

    hazards = []
    enemies = []
    # Moving sawblade sweeping above middle bridge (cols 4..10)
    hazards.append(
        HazardSpec(
            1,
            7 * 8,
            24 + (r - 2) * 8,
            1,
            4 * 8 + 4,
            10 * 8,
        )
    )
    # Archer sentry on high perch (cols 8..10, row r-6)
    perch_r = max(10, r - 6)
    _fill_floor_block(g, 8, 10, perch_r, theme) if False else None
    for c in range(8, 11):
        g[perch_r][c] = "#" if theme == 0 else "="
    if diff >= 0.45:
        enemies.append(EnemySpec(EN_ARCHER, 9 * 8, _row_to_py(perch_r), 0, 0, 0, tmr=50))

    return Chunk(
        name="sawblade_archer",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 2),
        exit_span=(11, width - 1),
        enemies=enemies,
        hazards=hazards,
        base_diff=0.68 if enemies else 0.56,
    )


def build_wall_climb(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Single-wall climb cliff requiring straight-up wall jump (hold into wall + Jump) over a gap."""
    base_r = max(19, min(23, entry_row))
    climb = rng.randint(5, 6)
    top_r = max(11, base_r - climb)
    gap = 1 if diff < 0.55 else 2
    width = 3 + gap + 4
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, 2, base_r, theme)
    tower_c = 3 + gap
    _fill_floor_block(g, tower_c, width - 1, top_r, theme)
    # Wall face uses pillar/stone tiles cleanly for clear visual read
    for r in range(top_r + 1, 26):
        g[r][tower_c] = "|" if theme == 1 else "%"

    return Chunk(
        name="wall_climb",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 2),
        exit_span=(tower_c, width - 1),
        base_diff=0.58 + 0.04 * (climb - 5),
    )


def build_recovery(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Safe wide breather sanctuary with Torii/Lantern backdrop and optional Heart/Shield."""
    r = max(19, min(22, entry_row))
    width = 9
    g = _empty_canvas(width, theme)
    _fill_floor_block(g, 0, width - 1, r, theme)

    # Torii gate (Stage 0) or Window/Lantern shrine (Stage 1)
    if theme == 0:
        # 5-col Torii: T M M M R / P . L . P / W . . . W
        if r >= 5:
            for idx, ch in enumerate("TMMMR"):
                g[r - 3][2 + idx] = ch
            g[r - 2][2] = "P"
            g[r - 2][4] = "L"
            g[r - 2][6] = "P"
            g[r - 1][2] = "W"
            g[r - 1][6] = "W"
    else:
        g[r - 2][2] = "W"
        g[r - 2][4] = "L"
        g[r - 2][6] = "W"

    pup_kind = PUP_HEART if rng.random() < 0.65 else rng.choice([PUP_SHIELD, PUP_WINGS])
    pickups = [PickupSpec(pup_kind, 4 * 8, 24 + (r - 2) * 8)]

    return Chunk(
        name="recovery",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, width - 1),
        exit_span=(0, width - 1),
        pickups=pickups,
        base_diff=0.12,
    )


CHALLENGE_BUILDERS = {
    "gap_jump": build_gap_jump,
    "oneway_tiers": build_oneway_tiers,
    "spike_pit": build_spike_pit,
    "wall_chimney": build_wall_chimney,
    "wall_climb": build_wall_climb,
    "cracked_gate": build_cracked_gate,
    "patrol_bridge": build_patrol_bridge,
    "sawblade_archer": build_sawblade_archer,
    "recovery": build_recovery,
}
