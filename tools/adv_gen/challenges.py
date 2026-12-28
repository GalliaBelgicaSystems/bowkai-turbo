"""Parametric parkour challenge chunk builders for 26x128 NES Adventure grids."""

import random
from dataclasses import dataclass, field


# Entity types matching src/game.h
EN_SLIME = 1
EN_BAT = 2
EN_ARCHER = 3
EN_NINJA = 4
EN_RAIJIN = 5
EN_SKEL = 6
EN_SPIDER = 8

PUP_SHIELD = 1
PUP_WINGS = 2
PUP_BOMB = 3
PUP_DRILL = 4
PUP_BOLT = 5
PUP_HEART = 9
PUP_CRYSTAL = 10  # respawning Celeste dash/airjump refresh crystal


@dataclass
class EnemySpec:
    kind: int
    x: int
    y: int
    vx: int
    minx: int
    maxx: int
    tmr: int = 0


HZ_SAW = 1
HZ_FIREBAR = 2  # rotating Mario-style firebar: pivot (x,y), vx=arm speed, phase=start angle
HZ_VSAW = 3     # vertical patrolling saw: x=world x, y=start y, vx=vy speed, minx=min_y, maxx=max_y
HZ_PLAT = 4     # horizontal moving lift (24px wide): x=start x, y=world y, vx=speed, minx=min_x, maxx=max_x
HZ_VPLAT = 5    # vertical moving lift (24px wide): x=world x, y=start y, vx=vy speed, minx=min_y, maxx=max_y
HZ_GEYSER = 6   # erupting Ice/Hell geyser: x=vent left x, y=floor top y, vx=phase(0..127), minx=peak_tiles(3..6)
FIREBAR_STEPS = 32  # angular LUT steps shared with NES runtime + validator
FIREBAR_ARM_PX = 24  # fixed arm length; src/firebar.c bakes it into fb_off


@dataclass
class HazardSpec:
    kind: int
    x: int
    y: int
    vx: int
    minx: int
    maxx: int
    phase: int = 0  # firebar only: start angle 0..31; the arm is FIREBAR_ARM_PX and
    # every bar renders and collides as ONE tip ball
    tmr: int = 0    # saws only: 0 = 2-way bounce; >=1 = 1-way loop (wait = tmr-1 ticks @ 30Hz before respawn)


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


def _empty_canvas(width: int, theme: int = 0, nrows: int = 26) -> list[list[str]]:
    ceil_ch = "=" if theme == 0 else "|"
    g = [["." for _ in range(width)] for _ in range(nrows)]
    for c in range(width):
        g[0][c] = ceil_ch
    return g


def _fill_solid_pillar(g: list[list[str]], c0: int, c1: int, top_row: int, theme: int = 0, nrows: int = 26) -> None:
    top_ch = "#" if theme == 0 else "="
    body_ch = "%" if theme == 0 else "%"
    if theme == 1 and top_row < 20:
        top_ch = "="
        body_ch = "="
    for c in range(c0, c1 + 1):
        g[top_row][c] = top_ch
        for r in range(top_row + 1, nrows):
            g[r][c] = body_ch if (theme == 0 or top_row >= 20) else "."
    if theme == 1 and top_row < 20:
        # Floating timber platform is 1-tile thick '='
        pass


def _fill_floor_block(g: list[list[str]], c0: int, c1: int, top_row: int, theme: int = 0, nrows: int = 26) -> None:
    top_ch = "#"
    body_ch = "%"
    for c in range(c0, c1 + 1):
        g[top_row][c] = top_ch
        for r in range(top_row + 1, nrows):
            g[r][c] = body_ch


def _fill_platform(g: list[list[str]], c0: int, c1: int, top_row: int, theme: int = 0) -> None:
    """Fill grounded block near bottom (top_row >= 17) or 2-tile floating platform aloft."""
    if top_row >= 17:
        _fill_floor_block(g, c0, c1, top_row, theme)
        return
    nrows = len(g)
    top_ch = "#" if theme == 0 else "="
    body_ch = "%" if theme == 0 else "="
    for c in range(c0, c1 + 1):
        g[top_row][c] = top_ch
        if top_row + 1 < nrows - 1:
            g[top_row + 1][c] = body_ch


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
        w_out = rng.randint(3, 5)
    else:
        gap = rng.randint(4, 6)
        dy = rng.randint(-2, 2)
        w_in = rng.randint(2, 3)
        w_out = rng.randint(3, 4)

    exit_row = max(8, min(23, entry_row + dy))
    width = w_in + gap + w_out
    g = _empty_canvas(width, theme)

    _fill_platform(g, 0, w_in - 1, entry_row, theme)
    _fill_platform(g, w_in + gap, width - 1, exit_row, theme)

    # Occasional floating bridge over large gaps at lower diff
    if gap >= 5 and diff < 0.55:
        mid = w_in + (gap // 2) - 1
        _put_oneway(g, mid, mid + 2, min(entry_row, exit_row) + 1)

    enemies: list[EnemySpec] = []
    if gap >= 3 and diff >= 0.25 and rng.random() < 0.75:
        bat_r = max(2, min(entry_row, exit_row) - 7)
        enemies.append(EnemySpec(EN_BAT, (w_in + gap // 2) * 8, 24 + bat_r * 8, 1, w_in * 8, (width - 1) * 8))
    if w_out >= 4 and rng.random() < 0.65:
        out_c0 = w_in + gap
        enemies.append(
            EnemySpec(
                EN_SLIME,
                (out_c0 + w_out // 2) * 8,
                _row_to_py(exit_row),
                -1 if rng.random() < 0.5 else 1,
                out_c0 * 8 + 4,
                width * 8 - 16,
            )
        )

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

    _fill_platform(g, 0, w_in - 1, entry_row, theme)
    cur_r = entry_row
    cur_c = w_in + g_w
    pickups: list[PickupSpec] = []
    enemies: list[EnemySpec] = []

    for i in range(steps):
        step_dy = rng.choice([-3, -2, -2, 2])
        next_r = max(8, min(22, cur_r + step_dy))
        _put_oneway(g, cur_c, cur_c + seg_w - 1, next_r)
        if i == steps - 1 and diff >= 0.20:
            pickups.append(PickupSpec(PUP_HEART if rng.random() < 0.55 else PUP_BOMB, (cur_c + 1) * 8, 24 + (next_r - 2) * 8))
        cur_r = next_r
        cur_c += seg_w + 2

    # Safety stone floor below for early game or aerial bat patrol
    if diff < 0.35 and entry_row >= 17:
        _fill_floor_block(g, w_in, width - 4, 24, theme)
    elif diff >= 0.25:
        enemies.append(EnemySpec(EN_BAT, (w_in + 4) * 8, 24 + max(2, min(entry_row, cur_r) - 6) * 8, 1, w_in * 8, (width - 3) * 8))

    exit_row = max(8, min(23, cur_r + rng.randint(0, 2)))
    exit_c0 = cur_c - 1
    _fill_platform(g, exit_c0, width - 1, exit_row, theme)
    if width - exit_c0 >= 4 and rng.random() < 0.60:
        enemies.append(
            EnemySpec(
                EN_SLIME,
                (exit_c0 + 1) * 8,
                _row_to_py(exit_row),
                -1,
                exit_c0 * 8 + 4,
                width * 8 - 16,
            )
        )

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
    floor_r = max(14, min(23, entry_row))
    spike_len = 2 if diff < 0.50 else 3
    islands = 1 if diff < 0.65 else 2
    width = 3 + islands * (spike_len + 4) + 3
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, width - 1, floor_r + 1, theme)
    # Raise entry & exit ledges to match entry_row smoothly
    if entry_row < floor_r + 1:
        _fill_floor_block(g, 0, 2, entry_row, theme)

    c = 3
    for _ in range(islands):
        g[floor_r][c] = "#"
        g[floor_r][c + 1] = "#"
        c += 2
        for s in range(spike_len):
            g[floor_r][c + s] = "^"
        c += spike_len
        g[floor_r][c] = "#"
        g[floor_r][c + 1] = "#"
        c += 2

    for ec in range(c, width):
        g[floor_r][ec] = "#"

    # High ceiling spikes only if floor is low enough (>= 10 rows gap)
    if diff >= 0.55 and floor_r >= 20:
        for sc in range(5, width - 5):
            if sc % 5 in (0, 1):
                g[1][sc] = "v"

    enemies: list[EnemySpec] = []
    if diff >= 0.25:
        enemies.append(EnemySpec(EN_BAT, (width // 2) * 8, 24 + max(3, floor_r - 7) * 8, 1, 2 * 8, (width - 2) * 8))
    if width - c >= 3 and rng.random() < 0.70:
        enemies.append(EnemySpec(EN_SLIME, (width - 2) * 8, _row_to_py(floor_r), -1, c * 8, width * 8 - 16))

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
    base_r = max(15, min(23, entry_row))
    top_r = max(8, base_r - rng.randint(5, 7))
    width = 12
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, 5, base_r, theme)
    left_top = max(4, top_r - 2)
    for r in range(left_top, base_r - 3):
        g[r][1] = "|" if theme == 1 else "%"
    _fill_floor_block(g, 7, width - 1, top_r, theme)

    # Helpful one-way rung inside shaft if difficulty is moderate
    if diff < 0.70:
        mid_r = (base_r + top_r) // 2 + 1
        _put_oneway(g, 3, 5, mid_r)

    enemies: list[EnemySpec] = [
        EnemySpec(EN_SLIME, 9 * 8, _row_to_py(top_r), 1, 7 * 8 + 4, width * 8 - 16),
    ]
    # Guide bat appears from the chimney's tame intro onward: the shaft is the
    # earliest chunk that teaches the vertical-patrol bat, and the intro sample
    # is capped at unlock + 0.10 (0.30), so a 0.35 gate would hide it for good.
    if diff >= 0.28:
        enemies.append(
            EnemySpec(
                EN_BAT,
                4 * 8,
                24 + (base_r - 3) * 8,
                0,
                24 + max(3, top_r - 1) * 8,
                24 + (base_r - 2) * 8,
                tmr=1,
            )
        )

    return Chunk(
        name="wall_chimney",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 5),
        exit_span=(7, width - 1),
        enemies=enemies,
        base_diff=0.55 if diff >= 0.65 else 0.42,
    )


def build_cracked_gate(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Platform with destructible '*' barrier, optional high detour, and Slime guard."""
    r = max(8, min(22, entry_row))
    width = 12
    g = _empty_canvas(width, theme)
    _fill_platform(g, 0, width - 1, r, theme)

    # Solid roof cap over gate + 2 tall '*' cracked tiles (cols 5, row r-2..r-1)
    g[r - 3][4] = "#"
    g[r - 3][5] = "#"
    g[r - 3][6] = "#"
    g[r - 2][5] = "*"
    g[r - 1][5] = "*"

    # Bypass bridge above roof
    _put_oneway(g, 2, 4, r - 4)
    pickups = [PickupSpec(PUP_DRILL if theme == 1 else PUP_BOLT, 5 * 8, 24 + (r - 5) * 8)]
    enemies = [
        EnemySpec(EN_SLIME, 8 * 8, _row_to_py(r), 1, 6 * 8 + 4, width * 8 - 16),
    ]

    return Chunk(
        name="cracked_gate",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 3),
        exit_span=(6, width - 1),
        enemies=enemies,
        pickups=pickups,
        base_diff=0.45,
    )


def build_patrol_bridge(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Long solid arena walkway guarded by Slime patrol and optional Bat/Archer."""
    r = max(9, min(23, entry_row))
    gap_l = 2
    plat_w = rng.randint(6, 8)
    gap_r = 2
    width = 2 + gap_l + plat_w + gap_r + 2
    g = _empty_canvas(width, theme)

    _fill_platform(g, 0, 1, entry_row, theme)
    p0 = 2 + gap_l
    p1 = p0 + plat_w - 1
    _fill_platform(g, p0, p1, r, theme)
    _fill_platform(g, p1 + 1 + gap_r, width - 1, r, theme)

    # Overhead one-way catwalk for alternative route
    if plat_w >= 7:
        _put_oneway(g, p0 + 1, p1 - 1, r - 4)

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
    if diff >= 0.30 and r >= 10:
        enemies.append(
            EnemySpec(
                EN_BAT,
                (p0 + 3) * 8,
                24 + max(3, r - 7) * 8,
                1,
                p0 * 8,
                p1 * 8,
            )
        )
    if diff >= 0.60:
        # Late-campaign double patrol: second slime sweeping the opposite half
        enemies.append(
            EnemySpec(
                EN_SLIME,
                (p0 + 1) * 8,
                _row_to_py(r),
                -1,
                p0 * 8 + 4,
                (p0 + plat_w // 2) * 8,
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
        base_diff=0.42 + (0.12 if len(enemies) > 1 else 0.0),
    )


def build_sawblade_archer(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Platform crossing featuring moving sawblade hazard, elevated Archer sentry, and Slime."""
    r = max(10, min(23, entry_row))
    width = 14
    g = _empty_canvas(width, theme)

    _fill_platform(g, 0, 2, r, theme)
    _fill_platform(g, 5, 9, r, theme)
    _fill_platform(g, 11, width - 1, r, theme)

    hazards = [
        HazardSpec(
            1,
            7 * 8,
            24 + (r - 3) * 8,
            1,
            4 * 8 + 4,
            10 * 8,
        )
    ]
    enemies: list[EnemySpec] = []
    # Archer sentry on 1-tile high perch (col 9, row r-6) so diagonal downward bolts clear the ledge
    perch_r = max(4, r - 6)
    g[perch_r][9] = "#" if theme == 0 else "="
    enemies.append(EnemySpec(EN_ARCHER, 9 * 8, _row_to_py(perch_r), 0, 0, 0, tmr=50))
    if diff >= 0.35:
        enemies.append(EnemySpec(EN_SLIME, 7 * 8, _row_to_py(r), -1, 5 * 8 + 2, 10 * 8 - 14))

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
        base_diff=0.62 if len(enemies) > 1 else 0.54,
    )


def build_wall_climb(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Single-wall climb cliff requiring straight-up wall jump over a gap."""
    base_r = max(15, min(23, entry_row))
    climb = rng.randint(5, 6)
    top_r = max(8, base_r - climb)
    gap = 1 if diff < 0.55 else 2
    width = 3 + gap + 5
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, 2, base_r, theme)
    tower_c = 3 + gap
    _fill_floor_block(g, tower_c, width - 1, top_r, theme)
    for r in range(top_r + 1, 26):
        g[r][tower_c] = "|" if theme == 1 else "%"

    enemies = [
        EnemySpec(EN_SLIME, (tower_c + 2) * 8, _row_to_py(top_r), 1, tower_c * 8 + 4, width * 8 - 16),
    ]

    return Chunk(
        name="wall_climb",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 2),
        exit_span=(tower_c, width - 1),
        enemies=enemies,
        base_diff=0.58 + 0.04 * (climb - 5),
    )


def build_vertical_ascent(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Vertical climb shaft blocking the bottom path and sending player UP with a guide bat."""
    base_r = max(16, min(23, entry_row))
    top_r = rng.randint(8, 10)
    width = 14
    tower_c = 9
    g = _empty_canvas(width, theme)

    # Bottom solid floor across entry + shaft base (cols 0..8)
    _fill_floor_block(g, 0, tower_c - 1, base_r, theme)
    # Right solid tower blocking lower passage (cols 9..13, from top_r down to row 25)
    _fill_floor_block(g, tower_c, width - 1, top_r, theme)
    for r in range(top_r + 1, 26):
        g[r][tower_c] = "|" if theme == 1 else "%"

    # Left shaft wall starting above 4-tile entry doorway (base_r - 4 .. base_r - 1)
    left_top = max(3, top_r - 1)
    for r in range(left_top, base_r - 4):
        g[r][1] = "|" if theme == 1 else "%"

    # Staggered one-way rungs climbing cleanly up the shaft (leave col 8 open below top_r for clean lip jump)
    climb_rows: list[int] = []
    r_cur = base_r - 3
    while r_cur > top_r + 3:
        climb_rows.append(r_cur)
        r_cur -= 3
    climb_rows.append(top_r + 3)

    rung_spans = [(3, 5), (5, 7), (4, 6), (5, 7)]
    for idx, rr in enumerate(climb_rows):
        c0, c1 = rung_spans[idx % len(rung_spans)]
        _put_oneway(g, c0, c1, rr)

    # Lanterns marking the upward route
    g[base_r - 2][7] = "L"
    if top_r >= 4:
        g[top_r - 2][11] = "L"

    # Guide bat flying UP/DOWN on the left side of the shaft + Slime guard on top landing
    enemies = [
        EnemySpec(
            EN_BAT,
            2 * 8 + 4,
            24 + (base_r - 3) * 8,
            0,
            24 + max(3, top_r - 1) * 8,
            24 + (base_r - 2) * 8,
            tmr=1,
        ),
        EnemySpec(
            EN_SLIME,
            11 * 8,
            _row_to_py(top_r),
            1,
            tower_c * 8 + 4,
            width * 8 - 16,
        ),
    ]

    return Chunk(
        name="vertical_ascent",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 3),
        exit_span=(tower_c, width - 1),
        enemies=enemies,
        base_diff=0.45,
    )


def build_vertical_descent(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Vertical drop chute blocking the upper path and sending player DOWN with a guide bat."""
    top_r = max(7, min(14, entry_row))
    bot_r = rng.randint(19, 22)
    width = 13
    g = _empty_canvas(width, theme)

    # Upper entry ledge (cols 0..3)
    _fill_platform(g, 0, 3, top_r, theme)

    # Solid lower landing floor (cols 3..12)
    _fill_floor_block(g, 3, width - 1, bot_r, theme)

    # Right solid wall blocking upper path, leaving 4-row doorway at bottom (bot_r - 4 .. bot_r - 1)
    wall_bot = bot_r - 5
    for c in range(9, width):
        for r in range(1, wall_bot + 1):
            g[r][c] = ("|" if c == 9 else "%") if theme == 1 else "%"
        g[wall_bot][c] = "#" if theme == 0 else "="

    # Mid-chute one-way catch shelf for safe readable descent
    mid_r = (top_r + bot_r) // 2
    _put_oneway(g, 5, 7, mid_r)

    # Lanterns marking the bottom doorway
    g[bot_r - 2][10] = "L"

    # Guide bat flying DOWN/UP in the drop chute + Slime patrolling bottom floor
    enemies = [
        EnemySpec(
            EN_BAT,
            6 * 8,
            24 + (top_r + 1) * 8,
            0,
            24 + max(3, top_r - 1) * 8,
            24 + (bot_r - 2) * 8,
            tmr=0,
        ),
        EnemySpec(
            EN_SLIME,
            9 * 8,
            _row_to_py(bot_r),
            -1,
            5 * 8 + 4,
            width * 8 - 16,
        ),
    ]

    return Chunk(
        name="vertical_descent",
        width=width,
        cols=g,
        entry_row=top_r,
        exit_row=bot_r,
        entry_span=(0, 3),
        exit_span=(9, width - 1),
        enemies=enemies,
        base_diff=0.44,
    )


def build_recovery(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Safe wide breather sanctuary with Torii/Lantern backdrop and optional Heart/Shield."""
    r = max(8, min(22, entry_row))
    width = 9
    g = _empty_canvas(width, theme)
    _fill_platform(g, 0, width - 1, r, theme)

    # Torii gate (Stage 0) or Window/Lantern shrine (Stage 1)
    if theme == 0:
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


def build_spike_thread(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Super Meat Boy tight spike corridor: v ceiling spikes force crisp tap-jumps across 3-tile spike beds."""
    floor_r = max(14, min(22, entry_row))
    hops = 2 if diff < 0.55 else (3 if diff < 0.75 else 4)
    spike_w = 3
    island_w = 2 if diff < 0.60 else 1
    width = 3 + hops * (spike_w + island_w) + 2
    g = _empty_canvas(width, theme)

    _fill_floor_block(g, 0, width - 1, floor_r + 1, theme)
    _fill_platform(g, 0, 2, floor_r, theme)

    ceil_beam_r = floor_r - 6
    c = 3
    for _ in range(hops):
        for s in range(spike_w):
            g[floor_r][c + s] = "^"
        c += spike_w
        for w in range(island_w):
            g[floor_r][c + w] = "#"
        c += island_w
    for ec in range(c, width):
        g[floor_r][ec] = "#"

    # Solid overhead mass down to ceil_beam_r + downward spikes 'v' at floor_r-5
    # (Forces player through the 32px tunnel: full jumps strike 'v', crisp tap-jumps clear 3-tile spikes)
    if ceil_beam_r >= 1:
        wall_ch = "|" if theme == 1 else "%"
        for cc in range(3, width - 2):
            for rr in range(1, ceil_beam_r):
                g[rr][cc] = wall_ch
            g[ceil_beam_r][cc] = "#" if theme == 0 else "="
            g[ceil_beam_r + 1][cc] = "v"

    return Chunk(
        name="spike_thread",
        width=width,
        cols=g,
        entry_row=floor_r,
        exit_row=floor_r,
        entry_span=(0, 2),
        exit_span=(width - 2 - island_w, width - 1),
        base_diff=0.78 if hops >= 4 else (0.68 if hops == 3 else 0.58),
    )


def build_meat_shaft(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """No-assist opposing-wall chimney above a spike floor with a spiked landing lip."""
    base_r = max(12, min(23, entry_row))
    top_r = max(6, base_r - rng.randint(5, 7))
    width = 12
    g = _empty_canvas(width, theme)

    # Entry ledge (0..2) + spike pit across shaft bottom (3..6)
    _fill_floor_block(g, 0, 6, base_r + 1, theme)
    for c in range(0, 3):
        g[base_r][c] = "#"
    for c in range(3, 7):
        g[base_r][c] = "^"

    # Left vertical wall sealed up to row 1 above 4-row doorway (base_r-4 .. base_r-1 open)
    # so player cannot vault over the top-left and must wall-kick strictly inside the chimney
    wall_ch = "|" if theme == 1 else "%"
    for r in range(1, base_r - 4):
        g[r][1] = wall_ch

    # Right solid tower (cols 7..11) + spiked upper edge tooth at (col 7, top_r-1)
    _fill_floor_block(g, 7, width - 1, top_r, theme)
    for r in range(top_r + 1, 26):
        g[r][7] = wall_ch
    if diff >= 0.45 and top_r >= 5:
        g[top_r - 1][7] = "^"

    return Chunk(
        name="meat_shaft",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 2),
        exit_span=(8, width - 1),
        base_diff=0.74,
    )


def build_spike_kick_pit(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Super Meat Boy ping-pong transfer: kick off right wall to spike-topped block, then up onto high ledge."""
    base_r = max(10, min(22, entry_row))
    top_r = base_r - 4
    width = 12
    g = _empty_canvas(width, theme)

    wall_ch = "|" if theme == 1 else "%"
    # Entry ledge (0..2) and spike floor bed across cols 3..7
    _fill_floor_block(g, 0, 7, base_r + 1, theme)
    for c in range(0, 3):
        g[base_r][c] = "#"
    for c in range(3, 8):
        g[base_r][c] = "^"

    # Floating mid-air kick block (cols 3..4, rows top_r-2 .. base_r-4) capped with spikes '^'
    for r in range(max(2, top_r - 2), base_r - 3):
        g[r][3] = wall_ch
        g[r][4] = "#" if r == max(2, top_r - 2) else wall_ch
    if top_r - 3 >= 1:
        g[top_r - 3][3] = "^"
        g[top_r - 3][4] = "^"

    # Right cliff wall (cols 8..11 at top_r) + 1-tile overhanging lip at (col 7, top_r) blocking straight wallclimb
    _fill_floor_block(g, 8, width - 1, top_r, theme)
    for r in range(top_r + 1, 26):
        g[r][8] = wall_ch
    g[top_r][7] = "#" if theme == 0 else "="

    return Chunk(
        name="spike_kick_pit",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 2),
        exit_span=(7, width - 1),
        base_diff=0.78,
    )


def build_tight_wall_dash_up(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Tight 24-32px lateral-spiked wall-kick chimney leading to a mandatory 10-tile Jump+Dash chasm."""
    base_r = max(13, min(22, entry_row))
    top_r = max(6, base_r - 6)
    gap_dash = 10  # 80px chasm: unjumpable without Jump + Mid-Air Dash
    width = 9 + gap_dash + 3
    g = _empty_canvas(width, theme)
    wall_ch = "|" if theme == 1 else "%"
    plat_ch = "#" if theme == 0 else "="

    # Entry (0..1) + shaft spike floor (2..4)
    _fill_floor_block(g, 0, 4, base_r + 1, theme)
    g[base_r][0] = "#"
    g[base_r][1] = "#"
    for c in range(2, 5):
        g[base_r][c] = "^"

    # Left wall sealed to ceiling above 4-row doorway (base_r-4 .. base_r-1 open)
    for r in range(1, base_r - 4):
        g[r][1] = wall_ch

    # Narrow 3-tile open chimney (cols 2..4 = 24px wide -> only 12px wiggle room!)
    # Right tower at cols 5..8, takeoff perch cols 6..8 at top_r
    _fill_floor_block(g, 5, 8, top_r, theme)
    for r in range(top_r + 1, 26):
        g[r][5] = wall_ch
    # Lateral/lip spikes guarding chimney margins: upper cliff tooth + low corner spike
    if top_r >= 4:
        g[top_r - 1][5] = "^"
    g[base_r - 1][4] = "^"
    if top_r >= 4:
        g[top_r - 3][2] = "v"

    # Wide 10-tile Jump+Dash chasm -> exit landing ledge
    exit_c0 = 9 + gap_dash
    _fill_floor_block(g, exit_c0, width - 1, top_r, theme)
    g[top_r][exit_c0] = plat_ch

    return Chunk(
        name="tight_wall_dash_up",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 1),
        exit_span=(exit_c0, width - 1),
        base_diff=0.84,
    )


def build_spike_descend_dash(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Narrow lateral-spiked vertical drop chute with weave ledge into a mandatory 10-tile Jump+Dash trench."""
    top_r = max(8, min(14, entry_row))
    bot_r = min(22, top_r + 8)
    gap_dash = 10  # 80px trench: requires Jump + Mid-Air Dash
    chute_exit_end = 9
    width = chute_exit_end + 1 + gap_dash + 3
    g = _empty_canvas(width, theme)
    wall_ch = "|" if theme == 1 else "%"

    # Upper entry ledge (0..2)
    _fill_platform(g, 0, 2, top_r, theme)
    # Left wall sealing drop shaft below entry (col 2, top_r+1..25)
    for r in range(top_r + 1, 26):
        g[r][2] = wall_ch

    # Right chute wall hanging from ceiling down to 4-row exit doorway
    for r in range(1, bot_r - 4):
        g[r][7] = wall_ch
    g[bot_r - 5][7] = "#" if theme == 0 else "="

    # Bottom catch floor: spikes under left half of chute (3..4), safe stone (5..9)
    _fill_floor_block(g, 3, chute_exit_end, bot_r, theme)
    g[bot_r][3] = "^"
    g[bot_r][4] = "^"

    # Lateral spike on right wall (col 6, top_r+2), 1-tile weave ledge (col 3, top_r+4),
    # and lower lateral spike (col 3, top_r+7) forcing a left-right drop weave
    g[top_r + 2][6] = "^"
    g[top_r + 4][3] = "#"
    if top_r + 7 < bot_r:
        g[top_r + 7][3] = "^"

    # Wide 10-tile Jump+Dash spike trench -> exit ledge
    exit_c0 = chute_exit_end + 1 + gap_dash
    _fill_floor_block(g, chute_exit_end + 1, exit_c0 - 1, bot_r + 1, theme)
    for c in range(chute_exit_end + 1, exit_c0):
        if bot_r < 25:
            g[bot_r][c] = "^"
    _fill_floor_block(g, exit_c0, width - 1, bot_r, theme)

    return Chunk(
        name="spike_descend_dash",
        width=width,
        cols=g,
        entry_row=top_r,
        exit_row=bot_r,
        entry_span=(0, 2),
        exit_span=(exit_c0, width - 1),
        base_diff=0.82,
    )


def _firebar_spec(cx_px: int, cy_px: int, diff: float, tame: bool = False) -> HazardSpec:
    """Shared firebar tuning.

    vx = arm speed added to the tick each frame; phase = (tick >> 3) % 32.
    Constant shifts keep the NES runtime division-free: tame vx=1
    (256f/rev), standard vx=2 (128f/rev), fast vx=4 (64f/rev). The arm must
    turn slowly relative to a jump (~30f) so the validator can find a timing
    window. Every bar renders and collides as a single tip ball on a fixed
    FIREBAR_ARM_PX arm (offsets come from a baked table shared with the NES
    runtime).
    """
    if tame or diff < 0.55:
        return HazardSpec(HZ_FIREBAR, cx_px, cy_px, 1, cx_px, cx_px, phase=0)
    if diff < 0.75:
        return HazardSpec(HZ_FIREBAR, cx_px, cy_px, 2, cx_px, cx_px, phase=8)
    return HazardSpec(HZ_FIREBAR, cx_px, cy_px, 4, cx_px, cx_px, phase=16)


def build_firebar_cross(rng: random.Random, entry_row: int, diff: float, theme: int = 0, tame: bool | None = None) -> Chunk:
    """Mario-style rotating firebar: a pivot hangs over a 4-wide trench and the
    arm periodically sweeps the jump arc. Time the jump for when the arm is up.

    The trench is floored one tile below, so a mistimed jump costs time, not
    a life -- but the 24px arm still dips into the trench, it is not a safe pit.
    """
    r = max(12, min(22, entry_row))
    width = 14
    g = _empty_canvas(width, theme)
    _fill_platform(g, 0, 4, r, theme)
    _fill_platform(g, 9, width - 1, r, theme)
    # Safety floor one tile below the trench so a mistimed jump costs time, not a life
    _fill_floor_block(g, 5, 8, r + 1, theme)
    # Pivot beam over the trench center; the 24px arm dips into the jump arc
    pivot_c = 6
    pivot_r = r - 4
    for cc in range(5, 8):
        g[pivot_r - 1][cc] = "#" if theme == 0 else "="
    g[pivot_r][pivot_c] = "#" if theme == 0 else "="
    # Explicit tame flag from the generator (float caps like 0.5 + 0.1 must not
    # leak a fast bar through a `< 0.60` boundary test).
    if tame is None:
        tame = diff < 0.60
    cx = pivot_c * 8 + 4
    cy = 24 + pivot_r * 8 + 4
    hazards = [_firebar_spec(cx, cy, diff, tame=tame)]
    enemies: list[EnemySpec] = []
    if diff >= 0.70:
        enemies.append(EnemySpec(EN_SLIME, 11 * 8, _row_to_py(r), -1, 9 * 8 + 4, width * 8 - 16))
    return Chunk(
        name="firebar_cross",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 4),
        exit_span=(9, width - 1),
        hazards=hazards,
        enemies=enemies,
        base_diff=0.55 if tame else 0.70,
    )


def build_firebar_shaft(rng: random.Random, entry_row: int, diff: float, theme: int = 0, tame: bool | None = None) -> Chunk:
    """Rung climb with a side-mounted firebar: the arm sweeps across the rungs
    and the validator only keeps crossings with a real timing window.

    The 24px arm reaches x=pivot-24, so outer rung columns are NOT safe by
    geometry alone -- cross only when the validator says the window exists.
    """
    base_r = max(15, min(23, entry_row))
    top_r = max(8, base_r - rng.randint(5, 6))
    width = 15
    tower_c = 10
    g = _empty_canvas(width, theme)
    _fill_floor_block(g, 0, tower_c - 1, base_r, theme)
    _fill_floor_block(g, tower_c, width - 1, top_r, theme)
    wall_ch = "|" if theme == 1 else "%"
    for rr in range(top_r + 1, 26):
        g[rr][tower_c] = wall_ch
    # Left-side one-way rungs climbing the safe side of the shaft
    r_cur = base_r - 3
    rung_spans = [(3, 5), (5, 7), (4, 6), (2, 4)]
    idx = 0
    while r_cur > top_r + 2:
        c0, c1 = rung_spans[idx % len(rung_spans)]
        _put_oneway(g, c0, c1, r_cur)
        r_cur -= 3
        idx += 1
    # Pivot on the tower face at mid-shaft; a 24px arm cannot reach the left rungs
    pivot_c, pivot_r = tower_c - 1, (base_r + top_r) // 2
    g[pivot_r][pivot_c] = "#" if theme == 0 else "="
    cx = pivot_c * 8 + 4
    cy = 24 + pivot_r * 8 + 4
    # Explicit tame flag from the generator; default matches the old behavior
    # (full speed) for non-intro placements.
    hazards = [_firebar_spec(cx, cy, diff, tame=False if tame is None else tame)]
    return Chunk(
        name="firebar_shaft",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 4),
        exit_span=(tower_c, width - 1),
        hazards=hazards,
        base_diff=0.76,
    )


def build_cracked_chain(rng: random.Random, entry_row: int, diff: float, theme: int = 0) -> Chunk:
    """Two cracked walls in a row: shoot through (or detour over) twice. Meat Boy attrition."""
    r = max(9, min(22, entry_row))
    width = 17
    g = _empty_canvas(width, theme)
    _fill_platform(g, 0, width - 1, r, theme)
    for gate_c in (5, 11):
        g[r - 3][gate_c - 1] = "#"
        g[r - 3][gate_c] = "#"
        g[r - 3][gate_c + 1] = "#"
        g[r - 2][gate_c] = "*"
        g[r - 1][gate_c] = "*"
    _put_oneway(g, 3, 6, r - 4)
    _put_oneway(g, 9, 12, r - 4)
    pickups = [PickupSpec(PUP_DRILL if theme == 1 else PUP_BOLT, 8 * 8, 24 + (r - 5) * 8)]
    enemies = [EnemySpec(EN_SLIME, 8 * 8, _row_to_py(r), 1, 6 * 8 + 4, 10 * 8)]
    if diff >= 0.60:
        enemies.append(EnemySpec(EN_BAT, 8 * 8, 24 + max(3, r - 7) * 8, 1, 3 * 8, 13 * 8))
    return Chunk(
        name="cracked_chain",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 2),
        exit_span=(13, width - 1),
        enemies=enemies,
        pickups=pickups,
        base_diff=0.58,
    )


def build_shaft_up(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Tall mixed-mode climb shaft: entry floor at the bottom, tower landing
    10-14 rows up, zigzag one-way rungs between. Exits high on the right.

    The vertical guide bat bobs in a left alcove clear of both the slow rung
    line and the fast tower-face walljump line, so the validator always keeps
    a crossing (its swept box vetoes anything it overlaps)."""
    base_r = max(nrows - 28, min(nrows - 10, entry_row))
    top_r = max(4, base_r - rng.randint(10, 14))
    width = 11
    tower_c = 7
    g = _empty_canvas(width, theme, nrows)
    _fill_floor_block(g, 0, tower_c - 1, base_r, theme, nrows)
    _fill_floor_block(g, tower_c, width - 1, top_r, theme, nrows)
    wall_ch = "|" if theme == 1 else "%"
    for r in range(top_r, base_r - 4):
        g[r][0] = wall_ch
    # Zigzag rungs every 3 rows up the open shaft interior (right of the bat)
    r_cur = base_r - 3
    spans = [(3, 5), (4, 6), (3, 5), (4, 6), (3, 5)]
    idx = 0
    while r_cur > top_r + 2:
        c0, c1 = spans[idx % len(spans)]
        _put_oneway(g, c0, c1, r_cur)
        r_cur -= 3
        idx += 1
    g[base_r - 2][6] = "L"
    enemies = [
        EnemySpec(
            EN_BAT,
            1 * 8 + 4,
            24 + (base_r - 3) * 8,
            0,
            24 + max(3, top_r - 1) * 8,
            24 + (base_r - 2) * 8,
            tmr=1,
        ),
        EnemySpec(
            EN_SLIME,
            8 * 8 + 4,
            _row_to_py(top_r),
            1,
            tower_c * 8 + 4,
            width * 8 - 16,
        ),
    ]
    return Chunk(
        name="shaft_up",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 4),
        exit_span=(tower_c, width - 1),
        enemies=enemies,
        base_diff=0.55,
    )


def build_cavern_climb(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Rugged mixed-mode climb: offset solid steps between a low entry block
    and a high exit block, 6-9 rows of wall-jump-flavored ascent."""
    base_r = max(nrows - 32, min(nrows - 10, entry_row))
    top_r = max(4, base_r - rng.randint(10, 13))
    width = 10
    g = _empty_canvas(width, theme, nrows)
    _fill_floor_block(g, 0, 4, base_r, theme, nrows)
    _fill_floor_block(g, 7, width - 1, top_r, theme, nrows)
    r_cur = base_r - 3
    left = True
    while r_cur > top_r + 1:
        c0, c1 = (2, 4) if left else (4, 6)
        for c in range(c0, c1 + 1):
            g[r_cur][c] = "#"
        left = not left
        r_cur -= 3
    g[base_r - 2][3] = "L"
    # Static archer on a high perch: it never vetoes the validator the way a
    # patrolling bat would, but it still shoots up the climb in real time.
    enemies = [
        EnemySpec(
            EN_ARCHER,
            8 * 8,
            24 + max(2, top_r - 4) * 8,
            0,
            0,
            0,
            50,
        ),
        EnemySpec(
            EN_SLIME,
            8 * 8,
            _row_to_py(top_r),
            -1,
            7 * 8 + 4,
            width * 8 - 16,
        ),
    ]
    return Chunk(
        name="cavern_climb",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 3),
        exit_span=(7, width - 1),
        enemies=enemies,
        base_diff=0.60,
    )


def build_high_road(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Narrow mixed-mode skyway traverse: floating platform segments with
    small gaps and mild elevation change, patrolled by a bat."""
    r = max(5, min(18, entry_row))
    exit_r = max(5, min(18, r + rng.randint(-2, 2)))
    width = rng.randint(9, 12)
    g = _empty_canvas(width, theme, nrows)
    gap1 = rng.randint(1, 2)
    a = width // 3
    b = a + gap1
    gap2 = rng.randint(1, 2)
    c = 2 * width // 3
    d = c + gap2
    mid_r = (r + exit_r) // 2
    _fill_platform(g, 0, a, r, theme)
    _fill_platform(g, b + 1, c, mid_r, theme)
    _fill_platform(g, d + 1, width - 1, exit_r, theme)
    if diff >= 0.60:
        _put_oneway(g, b, b, min(r, mid_r) - 3)
    g[r - 2][2] = "L"
    enemies = [
        EnemySpec(
            EN_BAT,
            (width // 2) * 8,
            24 + max(2, min(r, exit_r) - 5) * 8,
            1,
            2 * 8,
            (width - 2) * 8,
        ),
    ]
    if diff >= 0.55:
        enemies.append(
            EnemySpec(
                EN_ARCHER,
                (width - 2) * 8,
                24 + max(2, exit_r - 6) * 8,
                0,
                0,
                0,
                50,
            )
        )
    return Chunk(
        name="high_road",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=exit_r,
        entry_span=(0, 2),
        exit_span=(width - 3, width - 1),
        enemies=enemies,
        base_diff=0.50,
    )


def build_drop_shaft(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Open mixed-mode drop chute: enter high on the left, fall down the
    shaft past a catch shelf, land on the floor below. Width 7 (like the
    well) so the phase end-cap probe bound admits it on the same columns."""
    top_r = max(5, min(16, entry_row))
    bot_r = max(min(nrows - 22, top_r + 18), min(nrows - 8, top_r + rng.randint(12, 18)))
    width = 7
    g = _empty_canvas(width, theme, nrows)
    _fill_platform(g, 0, 2, top_r, theme)
    _fill_floor_block(g, 2, width - 1, bot_r, theme, nrows)
    wall_ch = "|" if theme == 1 else "%"
    for r in range(1, bot_r - 4):
        g[r][width - 1] = wall_ch
    mid_r = (top_r + bot_r) // 2
    _put_oneway(g, 2, 4, mid_r)
    g[bot_r - 2][width - 2] = "L"
    # Static archer on the shaft wall: it harasses the fall in real time but
    # never vetoes the validator the way a patrolling bat does (a slow
    # 20-row fall always overlaps a shaft bat's swept box in every phase).
    # Floor slime patrols the left corner, clear of the exit span and the
    # LOW hop that leaves from it (a patroller straddling the exit vetoes
    # the boundary crossing in every dynamic phase).
    enemies = [
        EnemySpec(
            EN_ARCHER,
            (width - 2) * 8,
            24 + mid_r * 8,
            0,
            0,
            0,
            50,
        ),
        EnemySpec(
            EN_SLIME,
            1 * 8,
            _row_to_py(bot_r),
            1,
            8,
            2 * 8 + 4,
        ),
    ]
    return Chunk(
        name="drop_shaft",
        width=width,
        cols=g,
        entry_row=top_r,
        exit_row=bot_r,
        entry_span=(0, 2),
        exit_span=(3, width - 1),
        enemies=enemies,
        base_diff=0.42,
    )


def build_depth_run(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Low mixed-mode gauntlet floor: patrolling saw, slime guard and a
    jumpable spike strip across a long low traverse."""
    r = max(nrows - 20, min(nrows - 10, entry_row))
    width = rng.randint(8, 11)
    g = _empty_canvas(width, theme, nrows)
    _fill_floor_block(g, 0, width - 1, r, theme, nrows)
    spike_c = rng.randint(2, max(2, width - 4))
    for c in range(spike_c, spike_c + 2):
        g[r][c] = "^"
    g[r - 2][2] = "L"
    saw_y = 24 + r * 8 - 8
    hazards = [
        HazardSpec(HZ_SAW, (width // 2) * 8, saw_y, 1 if diff < 0.70 else 2, 3 * 8, (width - 3) * 8),
    ]
    enemies = [
        EnemySpec(
            EN_SLIME,
            2 * 8,
            _row_to_py(r),
            1,
            8,
            (spike_c - 1) * 8,
        ),
        EnemySpec(
            EN_BAT,
            (width - 3) * 8,
            24 + max(2, r - 7) * 8,
            -1,
            (spike_c + 2) * 8,
            (width - 1) * 8,
        ),
    ]
    return Chunk(
        name="depth_run",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 2),
        exit_span=(width - 3, width - 1),
        enemies=enemies,
        hazards=hazards,
        base_diff=0.58,
    )


def build_depth_run_b(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Saw-less low traverse for stages that already placed a hazard: slime
    guard and jumpable spike strip, no patrol to time."""
    r = max(nrows - 20, min(nrows - 10, entry_row))
    width = rng.randint(8, 11)
    g = _empty_canvas(width, theme, nrows)
    _fill_floor_block(g, 0, width - 1, r, theme, nrows)
    spike_c = rng.randint(2, max(2, width - 4))
    for c in range(spike_c, spike_c + 2):
        g[r][c] = "^"
    g[r - 2][2] = "L"
    enemies = [
        EnemySpec(
            EN_SLIME,
            2 * 8,
            _row_to_py(r),
            1,
            8,
            (spike_c - 1) * 8,
        ),
        EnemySpec(
            EN_BAT,
            (width - 3) * 8,
            24 + max(2, r - 7) * 8,
            -1,
            (spike_c + 2) * 8,
            (width - 1) * 8,
        ),
    ]
    return Chunk(
        name="depth_run_b",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 2),
        exit_span=(width - 3, width - 1),
        enemies=enemies,
        base_diff=0.50,
    )


def build_firebar_traverse(rng: random.Random, entry_row: int, diff: float, theme: int = 0, tame: bool | None = None, nrows: int = 48) -> Chunk:
    """Mixed-mode skyway with a rotating firebar sweeping the middle gap:
    cross only when the arm points away."""
    r = max(8, min(16, entry_row))
    width = 10
    g = _empty_canvas(width, theme, nrows)
    _fill_platform(g, 0, 2, r, theme)
    _fill_platform(g, 6, width - 1, r, theme)
    _fill_floor_block(g, 3, 5, r + 1, theme, nrows)
    pivot_c, pivot_r = 4, r - 4
    for cc in range(3, 6):
        g[pivot_r - 1][cc] = "#" if theme == 0 else "="
    g[pivot_r][pivot_c] = "#" if theme == 0 else "="
    if tame is None:
        tame = diff < 0.60
    cx = pivot_c * 8 + 4
    cy = 24 + pivot_r * 8 + 4
    hazards = [_firebar_spec(cx, cy, diff, tame=tame)]
    enemies = [
        EnemySpec(
            EN_SLIME,
            8 * 8,
            _row_to_py(r),
            -1,
            6 * 8 + 4,
            width * 8 - 16,
        ),
    ]
    return Chunk(
        name="firebar_traverse",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 2),
        exit_span=(6, width - 1),
        hazards=hazards,
        enemies=enemies,
        base_diff=0.55 if tame else 0.72,
    )


def build_ember_skyway(rng: random.Random, entry_row: int, diff: float, theme: int = 0, tame: bool | None = None, nrows: int = 48) -> Chunk:
    """Ascending mixed-mode skyway: step up early, then jump a gap under a
    sweeping firebar onto a higher exit platform. Same proven veto pattern
    as firebar_traverse (pivot over the gap, every standable tile clear of
    the swept square, only transient jump arcs graze it) with a stepped
    entry and a raised exit, so the HIGH traverse varies even where the
    strict gate demands a firebar. Fast-bar base equals firebar_traverse so
    the two trade wins instead of one shutting the other out."""
    r = max(10, min(16, entry_row))
    rise = rng.randint(1, 3)
    exit_r = max(5, r - rise)
    width = 11
    g = _empty_canvas(width, theme, nrows)
    _fill_platform(g, 0, 2, r, theme)
    mid_r = (r + exit_r) // 2 + 1
    _put_oneway(g, 3, 4, mid_r)
    _fill_platform(g, 5, width - 1, exit_r, theme)
    # Pivot over the gap right of the step: swept square (cols pivot_c±3)
    # clears the entry platform (cols 0-2), the step below it, and the exit
    # platform above it -- exactly the traverse arrangement, shifted right.
    pivot_c, pivot_r = 6, exit_r - 4
    for cc in range(5, 8):
        g[pivot_r - 1][cc] = "#" if theme == 0 else "="
    g[pivot_r][pivot_c] = "#" if theme == 0 else "="
    if tame is None:
        tame = diff < 0.60
    cx = pivot_c * 8 + 4
    cy = 24 + pivot_r * 8 + 4
    hazards = [_firebar_spec(cx, cy, diff, tame=tame)]
    enemies = [
        EnemySpec(
            EN_SLIME,
            8 * 8,
            _row_to_py(exit_r),
            -1,
            6 * 8 + 4,
            width * 8 - 16,
        ),
        # Static entry archer: the validator ignores archers, so this adds
        # real-time pressure for free without risking the placement veto.
        EnemySpec(
            EN_ARCHER,
            1 * 8,
            24 + max(2, r - 5) * 8,
            0,
            0,
            0,
            50,
        ),
    ]
    return Chunk(
        name="ember_skyway",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=exit_r,
        entry_span=(0, 2),
        exit_span=(8, width - 1),
        hazards=hazards,
        enemies=enemies,
        base_diff=0.58 if tame else 0.72,
    )



def build_spike_well(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Narrow mixed-mode well: enter high on the left, drop past alternating
    one-way catch shelves onto a spike-striped floor. Tighter twin of
    drop_shaft so the descent varies. Base equals drop_shaft exactly so the
    two trade wins on bridge geometry and sampling noise instead of one
    shutting the other out of every stage."""
    top_r = max(5, min(16, entry_row))
    bot_r = max(min(nrows - 22, top_r + 18), min(nrows - 8, top_r + rng.randint(12, 17)))
    width = 7
    g = _empty_canvas(width, theme, nrows)
    _fill_platform(g, 0, 2, top_r, theme)
    _fill_floor_block(g, 0, width - 1, bot_r, theme, nrows)
    wall_ch = "|" if theme == 1 else "%"
    for r in range(1, bot_r - 4):
        g[r][width - 1] = wall_ch
    m1 = top_r + (bot_r - top_r) // 3
    m2 = top_r + 2 * (bot_r - top_r) // 3
    _put_oneway(g, 3, 5, m1)
    _put_oneway(g, 1, 3, m2)
    for c in (2, 3):
        g[bot_r][c] = "^"
    g[bot_r - 2][5] = "L"
    # Static archer on the fall line: harasses the drop in real time but
    # never vetoes the validator the way a patrolling bat would.
    enemies = [
        EnemySpec(
            EN_ARCHER,
            (width - 2) * 8,
            24 + m1 * 8,
            0,
            0,
            0,
            50,
        ),
        EnemySpec(
            EN_SLIME,
            1 * 8,
            _row_to_py(bot_r),
            1,
            8,
            3 * 8,
        ),
    ]
    return Chunk(
        name="spike_well",
        width=width,
        cols=g,
        entry_row=top_r,
        exit_row=bot_r,
        entry_span=(0, 2),
        exit_span=(4, width - 1),
        enemies=enemies,
        base_diff=0.42,
    )


def build_spire_chimney(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Narrow mixed-mode wall-kick chimney: solid side walls squeeze a
    5-wide flue with alternating one-way rungs, entry low-left, exit
    high-right. Tighter twin of shaft_up: the flue forces strict vertical
    kicks instead of the wide zigzag, so the UP climb varies."""
    base_r = max(nrows - 28, min(nrows - 10, entry_row))
    top_r = max(4, base_r - rng.randint(10, 13))
    width = 9
    g = _empty_canvas(width, theme, nrows)
    _fill_floor_block(g, 0, 2, base_r, theme, nrows)
    _fill_floor_block(g, 6, width - 1, top_r, theme, nrows)
    wall_ch = "|" if theme == 1 else "%"
    for r in range(top_r, base_r - 2):
        g[r][0] = wall_ch
        g[r][width - 1] = wall_ch
    r_cur = base_r - 3
    idx = 0
    while r_cur > top_r + 1:
        c0, c1 = (2, 4) if idx % 2 == 0 else (4, 6)
        _put_oneway(g, c0, c1, r_cur)
        r_cur -= 3
        idx += 1
    g[base_r - 2][1] = "L"
    # Static archer mid-flue: it harasses the climb without vetoing the
    # validator the way a patrolling bat would in a 3-wide shaft.
    enemies = [
        EnemySpec(
            EN_ARCHER,
            7 * 8,
            24 + max(2, (top_r + base_r) // 2) * 8,
            0,
            0,
            0,
            50,
        ),
        EnemySpec(
            EN_SLIME,
            7 * 8,
            _row_to_py(top_r),
            -1,
            6 * 8 + 4,
            width * 8 - 16,
        ),
    ]
    return Chunk(
        name="spire_chimney",
        width=width,
        cols=g,
        entry_row=base_r,
        exit_row=top_r,
        entry_span=(0, 2),
        exit_span=(6, width - 1),
        enemies=enemies,
        base_diff=0.62,
    )


def build_cinder_hop(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """One-way hopping traverse: solid entry/exit blocks with two floating
    one-way pads between over a 2-col gap each, gentle rise. All air under
    the HIGH crossing, unlike high_road's solid platforms."""
    r = max(6, min(18, entry_row))
    exit_r = max(4, min(16, r - rng.randint(0, 3)))
    width = 13
    g = _empty_canvas(width, theme, nrows)
    mid_r = (r + exit_r) // 2
    _fill_platform(g, 0, 2, r, theme)
    _put_oneway(g, 4, 5, r)
    _put_oneway(g, 7, 8, mid_r)
    _fill_platform(g, 10, width - 1, exit_r, theme)
    g[r - 2][1] = "L"
    enemies = [
        EnemySpec(
            EN_BAT,
            6 * 8,
            24 + max(2, min(r, exit_r) - 5) * 8,
            1,
            3 * 8,
            9 * 8,
        ),
        EnemySpec(
            EN_SLIME,
            10 * 8,
            _row_to_py(exit_r),
            -1,
            10 * 8 + 4,
            width * 8 - 16,
        ),
    ]
    if diff >= 0.55:
        enemies.append(
            EnemySpec(
                EN_ARCHER,
                1 * 8,
                24 + max(2, r - 6) * 8,
                0,
                0,
                0,
                50,
            )
        )
    return Chunk(
        name="cinder_hop",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=exit_r,
        entry_span=(0, 2),
        exit_span=(10, width - 1),
        enemies=enemies,
        base_diff=0.56,
    )


def build_ash_causeway(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Low solid causeway at HIGH altitude: full floor block patrolled by a
    saw and a slime, static archer sniping from the exit end. The grounded
    fight plays nothing like the skyway gaps around it."""
    r = max(8, min(16, entry_row))
    width = 11
    g = _empty_canvas(width, theme, nrows)
    _fill_floor_block(g, 0, width - 1, r, theme, nrows)
    spike_c = rng.randint(6, 7)
    for c in range(spike_c, spike_c + 2):
        g[r][c] = "^"
    g[r - 2][2] = "L"
    saw_y = 24 + r * 8 - 8
    hazards = [
        HazardSpec(HZ_SAW, 5 * 8, saw_y, 1 if diff < 0.70 else 2, 2 * 8, 5 * 8),
    ]
    enemies = [
        EnemySpec(
            EN_SLIME,
            2 * 8,
            _row_to_py(r),
            1,
            8,
            (spike_c - 1) * 8,
        ),
        EnemySpec(
            EN_ARCHER,
            9 * 8,
            24 + max(2, r - 4) * 8,
            0,
            0,
            0,
            50,
        ),
    ]
    return Chunk(
        name="ash_causeway",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 2),
        exit_span=(width - 3, width - 1),
        enemies=enemies,
        hazards=hazards,
        base_diff=0.64,
    )


def build_ember_drop(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Spike-edged drop chute: enter high on the left, fall past mirrored
    catch shelves onto a floor whose edges are spiked and center is clear.
    Same family as spike_well with the shelves and spikes swapped side to
    side, so descents stop mirroring each other."""
    top_r = max(5, min(16, entry_row))
    bot_r = max(min(nrows - 22, top_r + 18), min(nrows - 8, top_r + rng.randint(12, 17)))
    width = 8
    g = _empty_canvas(width, theme, nrows)
    _fill_platform(g, 0, 2, top_r, theme)
    _fill_floor_block(g, 0, width - 1, bot_r, theme, nrows)
    wall_ch = "|" if theme == 1 else "%"
    for r in range(1, bot_r - 4):
        g[r][0] = wall_ch
    m1 = top_r + (bot_r - top_r) // 3
    m2 = top_r + 2 * (bot_r - top_r) // 3
    _put_oneway(g, 4, 6, m1)
    _put_oneway(g, 2, 4, m2)
    for c in (1, 2, 6):
        g[bot_r][c] = "^"
    g[bot_r - 2][4] = "L"
    enemies = [
        EnemySpec(
            EN_ARCHER,
            1 * 8,
            24 + m1 * 8,
            0,
            0,
            0,
            50,
        ),
        EnemySpec(
            EN_SLIME,
            4 * 8,
            _row_to_py(bot_r),
            1,
            3 * 8 + 4,
            5 * 8,
        ),
    ]
    return Chunk(
        name="ember_drop",
        width=width,
        cols=g,
        entry_row=top_r,
        exit_row=bot_r,
        entry_span=(0, 2),
        exit_span=(3, width - 1),
        enemies=enemies,
        base_diff=0.46,
    )


def build_low_nest(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Archer-nest depths: flat floor, a 2-high perch pillar with a static
    archer, a second archer at the exit end, slime patrol, one jumpable
    spike strip. Sawless pressure cooker for stages that already placed a
    patrol to time."""
    r = max(nrows - 20, min(nrows - 10, entry_row))
    width = rng.randint(10, 12)
    g = _empty_canvas(width, theme, nrows)
    _fill_floor_block(g, 0, width - 1, r, theme, nrows)
    for rr in range(r - 2, r):
        g[rr][4] = "#" if theme == 0 else "="
        g[rr][5] = "#" if theme == 0 else "="
    for c in (7, 8):
        g[r][c] = "^"
    g[r - 2][2] = "L"
    enemies = [
        EnemySpec(
            EN_SLIME,
            1 * 8,
            _row_to_py(r),
            1,
            8,
            6 * 8,
        ),
        EnemySpec(
            EN_ARCHER,
            4 * 8,
            24 + (r - 4) * 8,
            0,
            0,
            0,
            50,
        ),
        EnemySpec(
            EN_ARCHER,
            (width - 2) * 8,
            24 + max(2, r - 6) * 8,
            0,
            0,
            0,
            50,
        ),
    ]
    return Chunk(
        name="low_nest",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 2),
        exit_span=(width - 3, width - 1),
        enemies=enemies,
        base_diff=0.60,
    )


def build_twin_spikes(rng: random.Random, entry_row: int, diff: float, theme: int = 0, nrows: int = 48) -> Chunk:
    """Double spike-strip depths: two jumpable strips split the floor into
    three pads, slime holds the middle pad, bat patrols above. Sawless, so
    it pairs with depth_run instead of echoing it."""
    r = max(nrows - 20, min(nrows - 10, entry_row))
    width = 12
    g = _empty_canvas(width, theme, nrows)
    _fill_floor_block(g, 0, width - 1, r, theme, nrows)
    for c in (3, 4, 7, 8):
        g[r][c] = "^"
    g[r - 2][1] = "L"
    enemies = [
        EnemySpec(
            EN_SLIME,
            5 * 8,
            _row_to_py(r),
            1,
            5 * 8,
            6 * 8 + 4,
        ),
        EnemySpec(
            EN_BAT,
            9 * 8,
            24 + max(2, r - 7) * 8,
            -1,
            6 * 8,
            10 * 8,
        ),
    ]
    return Chunk(
        name="twin_spikes",
        width=width,
        cols=g,
        entry_row=r,
        exit_row=r,
        entry_span=(0, 2),
        exit_span=(width - 3, width - 1),
        enemies=enemies,
        base_diff=0.58,
    )


CHALLENGE_BUILDERS = {
    "gap_jump": build_gap_jump,
    "oneway_tiers": build_oneway_tiers,
    "spike_pit": build_spike_pit,
    "spike_thread": build_spike_thread,
    "wall_chimney": build_wall_chimney,
    "meat_shaft": build_meat_shaft,
    "spike_kick_pit": build_spike_kick_pit,
    "tight_wall_dash_up": build_tight_wall_dash_up,
    "spike_descend_dash": build_spike_descend_dash,
    "wall_climb": build_wall_climb,
    "vertical_ascent": build_vertical_ascent,
    "vertical_descent": build_vertical_descent,
    "cracked_gate": build_cracked_gate,
    "cracked_chain": build_cracked_chain,
    "firebar_cross": build_firebar_cross,
    "firebar_shaft": build_firebar_shaft,
    "patrol_bridge": build_patrol_bridge,
    "sawblade_archer": build_sawblade_archer,
    "recovery": build_recovery,
    "shaft_up": build_shaft_up,
    "cavern_climb": build_cavern_climb,
    "high_road": build_high_road,
    "drop_shaft": build_drop_shaft,
    "depth_run": build_depth_run,
    "depth_run_b": build_depth_run_b,
    "firebar_traverse": build_firebar_traverse,
    "ember_skyway": build_ember_skyway,
    "spike_well": build_spike_well,
    "spire_chimney": build_spire_chimney,
    "cinder_hop": build_cinder_hop,
    "ash_causeway": build_ash_causeway,
    "ember_drop": build_ember_drop,
    "low_nest": build_low_nest,
    "twin_spikes": build_twin_spikes,
}


# Chunk role vocabulary: which gameplay each chunk delivers. Lives here
# (beside the builders) so the generator, fingerprint, similarity, and
# archetype modules share one definition instead of drifting apart.
COMBAT_CHUNKS = {"patrol_bridge", "sawblade_archer", "spike_pit", "cracked_gate", "cracked_chain"}
ASCENT_CHUNKS = {"vertical_ascent", "wall_chimney", "wall_climb", "meat_shaft", "spike_kick_pit", "tight_wall_dash_up"}
DESCENT_CHUNKS = {"vertical_descent", "spike_descend_dash"}
WALLJUMP_SPIKE_CHUNKS = {"meat_shaft", "spike_kick_pit", "tight_wall_dash_up", "firebar_shaft"}
DASH_PRECISION_CHUNKS = {"tight_wall_dash_up", "spike_descend_dash"}
PRECISION_CHUNKS = {"meat_shaft", "spike_kick_pit", "spike_thread", "tight_wall_dash_up", "spike_descend_dash", "firebar_cross", "firebar_shaft", "cracked_chain"}
FIREBAR_CHUNKS = {"firebar_cross", "firebar_shaft", "firebar_traverse", "ember_skyway"}
# Mixed tall-stage phase pools (left-to-right snake: climb, traverse high,
# drop, run the depths, climb again into the arena drop-shaft).
MIXED_UP = {"shaft_up", "cavern_climb", "spire_chimney"}
MIXED_HIGH = {"high_road", "firebar_traverse", "ember_skyway", "cinder_hop", "ash_causeway"}
MIXED_DOWN = {"drop_shaft", "spike_well", "ember_drop"}
MIXED_LOW = {"depth_run", "depth_run_b", "low_nest", "twin_spikes"}
MIXED_ALL = MIXED_UP | MIXED_HIGH | MIXED_DOWN | MIXED_LOW
MIXED_COLS = 60
MIXED_ROWS = 48
MIXED_ARENA_C0 = 46
MIXED_BOSS_COL = 47
MIXED_GOAL_COL = 53
HAZARD_CHUNKS = {"sawblade_archer"} | FIREBAR_CHUNKS


def chunk_role(name: str) -> str:
    """Coarse gameplay role of one chunk for composition fingerprints."""
    if name == "recovery":
        return "recovery"
    if name in COMBAT_CHUNKS:
        return "combat"
    if name in PRECISION_CHUNKS:
        return "precision"
    if name in ASCENT_CHUNKS or name in DESCENT_CHUNKS:
        return "vertical"
    from .v4 import SETPIECE_ROLES_V4
    if name in SETPIECE_ROLES_V4:
        return SETPIECE_ROLES_V4[name]
    from .v3 import SETPIECE_ROLES
    if name in SETPIECE_ROLES:
        return SETPIECE_ROLES[name]
    if name in ("climb_shaft", "drop_chute") or name.endswith(("_stairs", "_ascent", "_chimney", "_belfry", "_drop", "_chute", "_walljump", "_wallclimb", "_elevator", "_lift", "_alpha", "_omega", "_plunge")):
        return "vertical"
    return "traversal"
