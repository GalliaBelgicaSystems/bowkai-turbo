"""Reachability validator and directed-graph BFS over 26x128 parkour grids."""

from collections import deque
from dataclasses import dataclass, field

from .challenges import FIREBAR_ARM_PX, HZ_FIREBAR, HZ_GEYSER, HZ_PLAT, HZ_VPLAT, HZ_VSAW, PUP_CRYSTAL
from .physics import (
    ADV_COLS,
    ARENA_ROWS,
    ARENA_Y_TOP,
    COL_EMPTY,
    COL_ONEWAY,
    COL_SOLID,
    COL_SPIKE,
    PLR_H,
    PLR_W,
    PlayerSimState,
    TileGrid,
    step_player,
)


@dataclass(frozen=True)
class Ledge:
    row: int       # Surface row (tile player stands ON)
    c_start: int   # First column
    c_end: int     # Last column (inclusive)
    kind: int      # COL_SOLID or COL_ONEWAY

    @property
    def width_tiles(self) -> int:
        return self.c_end - self.c_start + 1

    @property
    def stand_py(self) -> int:
        return ARENA_Y_TOP + self.row * 8 - PLR_H

    @property
    def x_left(self) -> int:
        return self.c_start * 8

    @property
    def x_right(self) -> int:
        return (self.c_end + 1) * 8


@dataclass
class Trajectory:
    src: Ledge
    dst: Ledge
    reachable: bool
    move_class: str  # WALK, NORMAL, PRECISION, DASH, WALLJUMP, FAILED
    points: list[tuple[int, int]] = field(default_factory=list)
    landing_px: int = 0
    margin_px: int = 0
    frames: int = 0


@dataclass
class ValidationResult:
    passed: bool
    ledges: list[Ledge]
    path_edges: list[Trajectory]
    rejected_edges: list[Trajectory]
    visited_indices: set[int]
    goal_reached: bool
    reason: str = ""
    bat_checked: int = 0


def _triangle_pos(start: int, vel: int, lo: int, hi: int, steps: int) -> int:
    if hi <= lo:
        return start
    span = hi - lo
    period = 2 * span
    cur = max(lo, min(hi, start))
    if vel >= 0:
        u = (cur - lo + steps) % period
    else:
        u = (period - (cur - lo) + steps) % period
    return lo + u if u <= span else hi - (u - span)


def _bat_period(bat) -> int:
    if bat.vx == 0:
        return max(4, 4 * max(1, bat.maxx - bat.minx))
    return max(4, 2 * max(1, bat.maxx - bat.minx))


def _bat_pos_at(bat, frame: int, phase: int) -> tuple[int, int]:
    t = frame + phase
    if bat.vx == 0:
        vy = -1 if bat.tmr else 1
        by = _triangle_pos(bat.y, vy, bat.minx, bat.maxx, t >> 1)
        return bat.x, by
    bx = _triangle_pos(bat.x, bat.vx, bat.minx, bat.maxx, t)
    by = _triangle_pos(bat.y, -1, bat.y - 4, bat.y + 4, t >> 2)
    return bx, by


def _bat_near_span(bat, src: Ledge, dst: Ledge) -> bool:
    span_lo = min(src.x_left, dst.x_left) - 16
    span_hi = max(src.x_right, dst.x_right) + 16
    if bat.vx == 0:
        return span_lo <= bat.x + 9 and bat.x <= span_hi
    return span_lo <= bat.maxx + 9 and bat.minx <= span_hi


# 32-step arm offset table shared with the NES runtime (src/adventure.c, src/bank2.c).
# Baked (cos*24)//128 for the fixed 24px arm; sin offset = table[(phase+8)&31].
FIREBAR_STEPS = 32
_FIREBAR_OFF = [23, 23, 21, 19, 16, 13, 9, 4, 0, -5, -10, -14, -17, -20, -22, -24, -24, -24, -22, -20, -17, -14, -10, -5, 0, 4, 9, 13, 16, 19, 21, 23]


def _firebar_balls(haz, frame: int, phase_frac: float = 0.0) -> list[tuple[int, int]]:
    """Exact ball center for a kind==2 firebar. Matches the NES runtime
    (src/firebar.c): tick advances by vx per frame, ang = (phase0 +
    (tick >> 3)) % 32; fixed 24px arm. Only the tip ball exists -- it is
    drawn and collided against, exactly as the runtime does."""
    phase0 = getattr(haz, "phase", 0) or 0
    rate = max(0, min(8, haz.vx))
    ang = (phase0 + ((frame * rate) >> 3) + int(FIREBAR_STEPS * phase_frac)) % FIREBAR_STEPS
    return [(haz.x + _FIREBAR_OFF[ang], haz.y + _FIREBAR_OFF[(ang + 8) % FIREBAR_STEPS])]


def _haz_near_span(haz, src: Ledge, dst: Ledge) -> bool:
    kind = getattr(haz, "kind", 1)
    if kind in (HZ_PLAT, HZ_VPLAT):
        return False
    span_lo = min(src.x_left, dst.x_left) - 16
    span_hi = max(src.x_right, dst.x_right) + 16
    if kind == HZ_FIREBAR:
        radius = FIREBAR_ARM_PX
        return span_lo <= haz.x + radius + 8 and haz.x - radius - 8 <= span_hi
    if kind == HZ_VSAW:
        return span_lo <= haz.x + 8 and haz.x <= span_hi
    if kind == HZ_GEYSER:
        return span_lo <= haz.x + 16 and haz.x <= span_hi
    return span_lo <= haz.maxx + 8 and haz.minx <= span_hi


def _slime_near_span(slime, src: Ledge, dst: Ledge) -> bool:
    span_lo = min(src.x_left, dst.x_left) - 8
    span_hi = max(src.x_right, dst.x_right) + 8
    return span_lo <= slime.maxx + 9 and slime.minx <= span_hi


def _hits_active_hazards(
    px: int,
    py: int,
    vy: int,
    frame: int,
    bats: tuple,
    slimes: tuple,
    hazards: tuple,
    bat_mode: str,
    phase_frac: float,
) -> bool:
    if bat_mode == "NONE":
        return False
    for bat in bats:
        if bat_mode == "SWEPT":
            if bat.vx == 0:
                bx0, bx1 = bat.x, bat.x + 9
                by0, by1 = bat.minx, bat.maxx + 9
            else:
                bx0, bx1 = bat.minx, bat.maxx + 9
                # C bob band is anchored at spawn [y-8..y] or [y..y+8] depending on frame_cnt&32
                by0, by1 = bat.y - 8, bat.y + 17
            if px + PLR_W >= bx0 and px <= bx1 and py + PLR_H >= by0 and py <= by1:
                return True
        else:
            phase = int(_bat_period(bat) * phase_frac)
            bx, by = _bat_pos_at(bat, frame, phase)
            if px + PLR_W >= bx and px <= bx + 9 and py + PLR_H >= by - 4 and py <= by + 13:
                return True
    for sl in slimes:
        if bat_mode == "SWEPT":
            if px + PLR_W >= sl.minx and px <= sl.maxx + 9 and py + PLR_H >= sl.y and py <= sl.y + 9:
                if not (vy > 8 and py + PLR_H <= sl.y + 6):
                    return True
        else:
            period = max(4, 2 * max(1, sl.maxx - sl.minx))
            sx = _triangle_pos(sl.x, sl.vx, sl.minx, sl.maxx, frame + int(period * phase_frac))
            if px + PLR_W >= sx and px <= sx + 9 and py + PLR_H >= sl.y and py <= sl.y + 9:
                if not (vy > 8 and py + PLR_H <= sl.y + 6):
                    return True
    for haz in hazards:
        hkind = getattr(haz, "kind", 1)
        if hkind in (HZ_PLAT, HZ_VPLAT):
            continue
        if hkind == HZ_FIREBAR:
            if bat_mode == "SWEPT":
                radius = FIREBAR_ARM_PX
                # Conservative swept disc: pivot-centered square covering full rotation
                if px + PLR_W >= haz.x - radius - 4 and px <= haz.x + radius + 4 and py + PLR_H >= haz.y - radius - 4 and py <= haz.y + radius + 4:
                    return True
            else:
                for bx, by in _firebar_balls(haz, frame, phase_frac):
                    if px + PLR_W >= bx - 4 and px <= bx + 4 and py + PLR_H >= by - 2 and py <= by + 2:
                        return True
            continue
        if hkind == HZ_GEYSER:
            ht = haz.minx if 3 <= haz.minx <= 6 else 5
            full_h = ht * 8
            if bat_mode == "SWEPT":
                if px + PLR_W >= haz.x + 3 and px <= haz.x + 13 and py + PLR_H >= haz.y - full_h + 2 and py <= haz.y:
                    return True
            else:
                ph = (frame + (haz.vx & 127) + int(128 * phase_frac)) & 127
                if 56 <= ph < 114:
                    cur_h = (28 if ht >= 5 else 22) if (ph < 66 or ph >= 104) else full_h
                    if px + PLR_W >= haz.x + 3 and px <= haz.x + 13 and py + PLR_H >= haz.y - cur_h + 2 and py <= haz.y:
                        return True
            continue
        if hkind == HZ_VSAW:
            if bat_mode == "SWEPT":
                if px + PLR_W >= haz.x and px <= haz.x + 8 and py + PLR_H >= haz.minx - 2 and py <= haz.maxx + 10:
                    return True
            else:
                spd = max(1, abs(haz.vx))
                period = max(4, 2 * max(1, (haz.maxx - haz.minx) // spd))
                hy = _triangle_pos(haz.y, haz.vx or 1, haz.minx, haz.maxx, (frame * spd) + int(period * phase_frac))
                if px + PLR_W >= haz.x and px <= haz.x + 8 and abs((py + 7) - (hy + 4)) < 10:
                    return True
            continue
        if bat_mode == "SWEPT":
            if px + PLR_W >= haz.minx and px <= haz.maxx + 8 and py <= haz.y + 6 and py >= haz.y - 12:
                return True
        else:
            period = max(4, 2 * max(1, haz.maxx - haz.minx))
            hx = _triangle_pos(haz.x, haz.vx, haz.minx, haz.maxx, frame + int(period * phase_frac))
            if px + PLR_W >= hx and px <= hx + 8 and py <= haz.y + 6 and py >= haz.y - 12:
                return True
    return False


def _col_standable(grid: TileGrid, r: int, c: int) -> bool:
    if r < 3 or r >= grid.nrows:
        return False
    surf = grid.col_at_rc(r, c)
    if surf != COL_SOLID and surf != COL_ONEWAY:
        return False
    above1 = grid.col_at_rc(r - 1, c)
    above2 = grid.col_at_rc(r - 2, c)
    # Require clearance (non-solid, non-spike) in the two tiles directly above feet
    if above1 >= COL_SPIKE or above2 >= COL_SPIKE:
        return False
    return True


def find_ledges(grid: TileGrid, min_col: int = 1, max_col: int = 102) -> list[Ledge]:
    """Extract all contiguous standable horizontal ledges from the tile grid."""
    ledges: list[Ledge] = []
    max_col = min(max_col, grid.cols - 2)
    for r in range(3, grid.nrows):
        c = min_col
        while c <= max_col:
            if _col_standable(grid, r, c):
                kind = grid.col_at_rc(r, c)
                c0 = c
                while c + 1 <= max_col and _col_standable(grid, r, c + 1):
                    # Split solid vs one-way only if desired; keeping contiguous by standability helps walking across transitions
                    c += 1
                ledges.append(Ledge(row=r, c_start=c0, c_end=c, kind=kind))
                c += 1
            else:
                c += 1
    return ledges


def _is_on_ledge(st: PlayerSimState, dst: Ledge) -> tuple[bool, int]:
    """Check if player is safely grounded on dst and return edge margin in pixels."""
    if not st.gnd or st.hurt_pit or st.hurt_spike:
        return False, -99
    if st.py != dst.stand_py:
        return False, -99
    center_x = st.px + (PLR_W >> 1)
    xl = dst.x_left
    xr = dst.x_right
    # Must have player feet within ledge span
    if st.px + PLR_W - 2 < xl or st.px + 2 > xr:
        return False, -99
    margin = min(center_x - xl, xr - center_x)
    return True, margin


def _simulate_script(
    grid: TileGrid,
    start_px: int,
    start_py: int,
    dst: Ledge,
    mode: str,
    hold_jump_frames: int,
    takeoff_delay: int = 0,
    max_frames: int = 90,
    bats: tuple = (),
    slimes: tuple = (),
    hazards: tuple = (),
    bat_mode: str = "NONE",
    phase_frac: float = 0.0,
    wj_hold_away: int = 6,
    max_wall_jumps: int = 4,
    dash_at: int = 0,
    dir_right: bool = True,
    crystals: tuple = (),
) -> Trajectory | None:
    st = PlayerSimState(px=start_px, py=start_py, gnd=1, coyote=5)
    pts = [(st.px + 6, st.py + 7)]
    did_jump = False
    wall_jumps = 0
    wj_timer = 0
    hit_spring = False
    got_crystal = False
    dash_after_wj = -1
    best_traj: Trajectory | None = None

    if _hits_active_hazards(st.px, st.py, st.vy, 0, bats, slimes, hazards, bat_mode, phase_frac):
        return None

    for f in range(max_frames):
        left = not dir_right
        right = dir_right
        jump_trig = False
        jump_held = False
        dash_trig = False
        down = False

        if mode == "DROP_R":
            left = False
            right = False
            if f == 0:
                down = True
                jump_trig = True
        elif mode == "DROP_AIM":
            target_cx = (dst.x_left + dst.x_right) >> 1
            cx_now = st.px + 6
            if cx_now < target_cx - 2:
                left, right = False, True
            elif cx_now > target_cx + 2:
                left, right = True, False
            else:
                left, right = False, False
        elif mode == "SPRING":
            if hit_spring:
                target_cx = (dst.x_left + dst.x_right) >> 1
                cx_now = st.px + 6
                if st.py <= dst.stand_py + 4:
                    dir_right = cx_now <= target_cx
                left = not dir_right
                right = dir_right
                if dash_at > 0 and f >= dash_at and st.dash_cd == 0 and st.vy >= -8:
                    dash_trig = True
                if st.wall != 0 and wall_jumps < max_wall_jumps and wj_timer == 0:
                    jump_trig = True
                    jump_held = True
                    wall_jumps += 1
                    dir_right = (st.wall == 1)
                    left = not dir_right
                    right = dir_right
                    wj_timer = 10
        elif mode == "HYPER":
            if f == takeoff_delay:
                dash_trig = True
            elif f == takeoff_delay + 2:
                jump_trig = True
                jump_held = True
                did_jump = True
            elif did_jump and f < takeoff_delay + 2 + hold_jump_frames:
                jump_held = True
        elif mode == "RISE":
            # Vertical shaft climb: shuffle under the target, then jump
            # straight up with no steering (rises through one-ways).
            target_cx = (dst.x_left + dst.x_right) >> 1
            cx_now = st.px + 6
            if not did_jump:
                if cx_now < target_cx - 2:
                    left, right = False, True
                elif cx_now > target_cx + 2:
                    left, right = True, False
                else:
                    left, right = False, False
                if f >= takeoff_delay and abs(cx_now - target_cx) <= 4:
                    jump_trig = True
                    jump_held = True
                    did_jump = True
            else:
                left, right = False, False
                if f < takeoff_delay + hold_jump_frames:
                    jump_held = True
        elif mode != "WALK":
            if not did_jump:
                if f == takeoff_delay or (st.coyote > 0 and not st.gnd and takeoff_delay == 99):
                    if mode in ("DASH", "DASH_WALL", "CRYSTAL_DASH") and dash_at == 0:
                        dash_trig = True
                    jump_trig = True
                    jump_held = True
                    did_jump = True
            else:
                if f < takeoff_delay + hold_jump_frames:
                    jump_held = True
                if mode in ("DASH", "DASH_WALL", "CRYSTAL_DASH") and dash_at > 0 and f == takeoff_delay + dash_at:
                    dash_trig = True
                if mode == "CRYSTAL_DASH" and got_crystal and st.dash_cd == 0 and st.dash == 0 and st.vy >= -10:
                    dash_trig = True
                    got_crystal = False

        # Wall-jump support (also active in DASH_WALL / WALL_DASH compound modes!)
        if mode in ("WALLJUMP", "DASH_WALL", "WALL_DASH") and did_jump and st.wall != 0 and wall_jumps < max_wall_jumps and wj_timer == 0:
            jump_trig = True
            jump_held = True
            wall_jumps += 1
            if mode == "DASH_WALL" and st.py > dst.stand_py + 12:
                # Wall-climb / wall-bounce straight up if still well below target
                dir_right = (st.wall == 2)
            else:
                dir_right = (st.wall == 1)  # Bounce away from wall
            left = not dir_right
            right = dir_right
            wj_timer = wj_hold_away
            if mode == "WALL_DASH" and dash_at > 0:
                dash_after_wj = f + dash_at
        elif mode == "WALLCLIMB" and did_jump and st.wall != 0 and wall_jumps < 6 and wj_timer == 0:
            jump_trig = True
            jump_held = True
            wall_jumps += 1
            dir_right = (st.wall == 2)
            left = not dir_right
            right = dir_right
            wj_timer = 10
        elif wj_timer > 0:
            wj_timer -= 1
            jump_held = True
            if st.py <= dst.stand_py - 2 and wj_timer < wj_hold_away - 4:
                target_cx = (dst.x_left + dst.x_right) >> 1
                dir_right = (st.px + 6) <= target_cx
            elif wj_timer == 0 and st.wall == 0:
                target_cx = (dst.x_left + dst.x_right) >> 1
                dir_right = (st.px + 6) <= target_cx

        if mode == "WALL_DASH" and dash_after_wj > 0 and f == dash_after_wj and st.dash_cd == 0:
            dash_trig = True
            dash_after_wj = -1

        st = step_player(
            grid,
            st,
            left=left,
            right=right,
            down=down,
            jump_held=jump_held,
            jump_trig=jump_trig,
            dash_trig=dash_trig,
            shoot_break=True,
            crystals=crystals,
        )
        if st.hit_spring:
            hit_spring = True
        if st.hit_crystal:
            got_crystal = True
        pts.append((st.px + 6, st.py + 7))

        if st.hurt_pit or st.hurt_spike:
            return None
        if _hits_active_hazards(st.px, st.py, st.vy, f + 1, bats, slimes, hazards, bat_mode, phase_frac):
            return None

        on_dst, margin = _is_on_ledge(st, dst)
        if on_dst and f >= 1:
            if mode == "WALK" or mode == "DROP_R":
                mc = "WALK"
            elif mode in ("DASH_WALL", "WALL_DASH", "CRYSTAL_DASH"):
                mc = "DASH"
            elif mode in ("DASH", "HYPER"):
                mc = "DASH"
            elif mode == "SPRING":
                mc = "PRECISION"
            elif mode in ("WALLJUMP", "WALLCLIMB") and wall_jumps > 0:
                mc = "WALLJUMP"
            elif margin < 6 or dst.width_tiles <= 2:
                mc = "PRECISION"
            else:
                mc = "NORMAL"
            best_traj = Trajectory(
                src=dst,  # filled by caller
                dst=dst,
                reachable=True,
                move_class=mc,
                points=pts,
                landing_px=st.px,
                margin_px=margin,
                frames=f + 1,
            )
            return best_traj

        # Abort early if fell well below target and below landing plane without upward momentum
        if st.gnd and f > takeoff_delay + 2 and (st.px >= dst.x_right or st.py > dst.stand_py + 8):
            if mode not in ("WALLJUMP", "DASH_WALL", "WALL_DASH", "SPRING"):
                return None

    return None


def _find_jump_path_mode(
    grid: TileGrid,
    src: Ledge,
    dst: Ledge,
    allow_walljump: bool,
    allow_dash: bool,
    bats: tuple,
    slimes: tuple,
    hazards: tuple,
    bat_mode: str,
    dir_right: bool = True,
    crystals: tuple = (),
) -> Trajectory:
    dx_gap = (dst.x_left - src.x_right) if dir_right else (src.x_left - dst.x_right)
    dy_up = src.row - dst.row  # positive = climbing up
    if dir_right:
        takeoff_x_edge = max(src.x_left, src.x_right - PLR_W)
        takeoff_x_mid = max(src.x_left, src.x_right - PLR_W - 8)
        walk_sx = src.x_left + 2
        wall_sx = max(src.x_left, (src.x_left + src.x_right) // 2 - 6)
        start_py = src.stand_py
        runup_x = max(8, max(src.x_left, src.x_right - 36))
    else:
        takeoff_x_edge = min(src.x_right - PLR_W, src.x_left)
        takeoff_x_mid = min(src.x_right - PLR_W, src.x_left + 8)
        walk_sx = src.x_right - PLR_W - 2
        wall_sx = min(src.x_right - PLR_W, (src.x_left + src.x_right) // 2)
        start_py = src.stand_py
        runup_x = min(src.x_right - 8, src.x_left + 36)

    def try_script(
        sx: int,
        mode: str,
        hold: int,
        delay: int = 0,
        max_frames: int = 90,
        wj_hold_away: int = 6,
        max_wall_jumps: int = 4,
        dash_at: int = 0,
    ) -> Trajectory | None:
        if bat_mode != "DYNAMIC":
            return _simulate_script(
                grid, sx, start_py, dst, mode, hold, takeoff_delay=delay, max_frames=max_frames,
                bats=bats, slimes=slimes, hazards=hazards, bat_mode=bat_mode, phase_frac=0.0,
                wj_hold_away=wj_hold_away, max_wall_jumps=max_wall_jumps, dash_at=dash_at,
                dir_right=dir_right, crystals=crystals,
            )
        passing_traj: Trajectory | None = None
        pass_cnt = 0
        for p_idx, p_frac in enumerate((0.0, 0.25, 0.50, 0.75)):
            t = _simulate_script(
                grid, sx, start_py, dst, mode, hold, takeoff_delay=delay, max_frames=max_frames,
                bats=bats, slimes=slimes, hazards=hazards, bat_mode="DYNAMIC", phase_frac=p_frac,
                wj_hold_away=wj_hold_away, max_wall_jumps=max_wall_jumps, dash_at=dash_at,
                dir_right=dir_right, crystals=crystals,
            )
            if t is not None:
                pass_cnt += 1
                if passing_traj is None:
                    passing_traj = t
            elif p_idx == 2 and pass_cnt == 0:
                return None
        return passing_traj if pass_cnt >= 2 else None

    # 1. Simple walk / step off / one-way drop / steered chute drop
    for sx in (takeoff_x_edge, walk_sx):
        t = try_script(sx, "WALK", 0, max_frames=48)
        if t:
            t.src = src
            return t
    if dst.row > src.row and dx_gap <= 32:
        drop_frames = 155 if (dst.row - src.row) > 24 else (120 if (dst.row - src.row) > 12 else 65)
        for sx in (takeoff_x_edge, walk_sx):
            t = try_script(sx, "DROP_AIM", 0, max_frames=drop_frames)
            if t:
                t.src = src
                return t
    if src.kind == COL_ONEWAY and dst.row > src.row and src.c_start <= dst.c_end and src.c_end >= dst.c_start:
        mid_x = max(src.x_left, min(src.x_right - PLR_W, ((max(src.c_start, dst.c_start) + min(src.c_end, dst.c_end)) * 4) - 6))
        t = try_script(mid_x, "DROP_R", 0, max_frames=65)
        if t:
            t.src = src
            return t

    # 1b. Straight vertical rise for overlapping zigzag-shaft ledges
    if dst.x_left < src.x_right - 4 and dst.x_right > src.x_left + 4 and 1 <= dy_up <= 6:
        rise_x = (dst.x_left + dst.x_right) // 2 - (PLR_W >> 1)
        rise_x = min(max(rise_x, src.x_left), src.x_right - PLR_W)
        t = try_script(rise_x, "RISE", 24, delay=2, max_frames=65)
        if t:
            t.src = src
            return t

    # 2. Normal run + jumps across realistic release timings & takeoff points
    best_prec: Trajectory | None = None
    runup_dist = max(0, takeoff_x_edge - runup_x)
    est_delay = max(0, int(runup_dist / 1.55))
    delays = sorted({est_delay, max(0, est_delay - 3), max(0, est_delay + 2), 99})

    for delay in delays:
        sx = runup_x if delay != 99 else takeoff_x_edge
        for hold in (24, 16, 10, 4, 0):
            t = try_script(sx, "JUMP", hold, delay=delay, max_frames=65)
            if t:
                t.src = src
                if t.margin_px >= 6:
                    return t
                if best_prec is None or t.margin_px > best_prec.margin_px:
                    best_prec = t

    if (takeoff_x_mid < takeoff_x_edge) if dir_right else (takeoff_x_mid > takeoff_x_edge):
        for hold in (24, 14, 4, 0):
            t = try_script(takeoff_x_mid, "JUMP", hold, delay=0, max_frames=65)
            if t:
                t.src = src
                if t.margin_px >= 6:
                    return t
                if best_prec is None or t.margin_px > best_prec.margin_px:
                    best_prec = t

    if best_prec is not None:
        return best_prec

    # 3. Spring bounce pad ('S' on src ledge!)
    has_spring = any(
        grid.tile_at_rc(src.row - 1, c) == "S"
        for c in range(max(0, src.c_start), min(grid.cols, src.c_end + 1))
    )
    if has_spring:
        for sx in (walk_sx, wall_sx, takeoff_x_edge):
            for da in (0, 22):
                t = try_script(sx, "SPRING", 0, delay=0, max_frames=120, max_wall_jumps=4, dash_at=da if allow_dash else 0)
                if t:
                    t.src = src
                    return t

    # 4. Jump + Dash / Hyper-Jump / Crystal-Dash-Chain (only when gap warrants dash!)
    if allow_dash and (dx_gap >= 24 or dy_up <= -2):
        for dash_at in (0, 14, 18):
            for sx, dly in ((takeoff_x_edge, 0), (runup_x, est_delay), (takeoff_x_mid, 0)):
                for hold in (24, 14, 6):
                    t = try_script(sx, "DASH", hold, delay=dly, max_frames=85, dash_at=dash_at)
                    if t:
                        t.src = src
                        return t
        # Ground Hyper-Jump (dash -> jump 2f later: flat, fast arc for low spiked ceilings!)
        if dx_gap >= 32 and -2 <= dy_up <= 2:
            for sx in (takeoff_x_mid, takeoff_x_edge):
                for hold in (12, 6, 20):
                    t = try_script(sx, "HYPER", hold, delay=0, max_frames=85)
                    if t:
                        t.src = src
                        return t
        # Crystal Double-Dash Chain across mega 9..14 tile chasms
        if crystals and dx_gap >= 52:
            for dash_at in (12, 16, 0):
                for sx in (takeoff_x_edge, takeoff_x_mid):
                    t = try_script(sx, "CRYSTAL_DASH", 22, delay=0, max_frames=105, dash_at=dash_at)
                    if t:
                        t.src = src
                        return t

    # 5. Wall-jump climb / ping-pong chimney / compound DASH+WALL & WALL+DASH chains
    if allow_walljump and (dy_up >= 3 or (dx_gap >= 24 and dx_gap <= 96 and dy_up >= -4)):
        for sx in (takeoff_x_edge, wall_sx):
            for wmode in ("WALLJUMP", "WALLCLIMB"):
                t = try_script(sx, wmode, 22, delay=0, max_frames=110)
                if t:
                    t.src = src
                    return t
        if dy_up >= 4 or dx_gap >= 32:
            for sx in (takeoff_x_edge, wall_sx):
                for w_hold in (22, 12):
                    t = try_script(sx, "WALLJUMP", w_hold, delay=0, max_frames=145, wj_hold_away=18, max_wall_jumps=7)
                    if t:
                        t.src = src
                        return t
        if allow_dash and (dx_gap >= 24 or dy_up >= 4):
            for da in (12, 0):
                t = try_script(takeoff_x_edge, "DASH_WALL", 20, delay=0, max_frames=135, wj_hold_away=14, max_wall_jumps=6, dash_at=da)
                if t:
                    t.src = src
                    return t
            for da in (8, 14):
                t = try_script(takeoff_x_edge, "WALL_DASH", 20, delay=0, max_frames=135, wj_hold_away=14, max_wall_jumps=6, dash_at=da)
                if t:
                    t.src = src
                    return t

    return Trajectory(src=src, dst=dst, reachable=False, move_class="FAILED")


def find_jump_path(
    grid: TileGrid,
    src: Ledge,
    dst: Ledge,
    allow_walljump: bool = True,
    allow_dash: bool = True,
    enemies: tuple = (),
    hazards: tuple = (),
    direction: int = 1,
    pickups: tuple = (),
) -> Trajectory:
    """Test whether dst_ledge is physically reachable from src_ledge under exact game physics."""
    dx_gap = (dst.x_left - src.x_right) if direction >= 0 else (src.x_left - dst.x_right)
    dy_up = src.row - dst.row  # positive = climbing up
    max_gap = 152 if (allow_dash and allow_walljump) else 112
    if dx_gap > max_gap:
        return Trajectory(src=src, dst=dst, reachable=False, move_class="FAILED")
    if direction >= 0 and dst.x_right < src.x_left - 24 and not allow_walljump:
        return Trajectory(src=src, dst=dst, reachable=False, move_class="FAILED")
    if direction < 0 and src.x_right < dst.x_left - 24 and not allow_walljump:
        return Trajectory(src=src, dst=dst, reachable=False, move_class="FAILED")
    has_spring = any(
        grid.tile_at_rc(src.row - 1, c) == "S"
        for c in range(max(0, src.c_start), min(grid.cols, src.c_end + 1))
    )
    if dy_up > (9 if has_spring else 5) and not allow_walljump:
        return Trajectory(src=src, dst=dst, reachable=False, move_class="FAILED")

    local_bats = tuple(e for e in enemies if e.kind == 2 and _bat_near_span(e, src, dst))
    local_slimes = tuple(e for e in enemies if e.kind == 1 and _slime_near_span(e, src, dst))
    local_haz = tuple(h for h in hazards if _haz_near_span(h, src, dst))
    span_lo = min(src.x_left, dst.x_left) - 16
    span_hi = max(src.x_right, dst.x_right) + 16
    local_crystals = tuple((p.x, p.y) for p in pickups if p.kind == PUP_CRYSTAL and span_lo <= p.x <= span_hi)

    base = _find_jump_path_mode(grid, src, dst, allow_walljump, allow_dash, (), (), (), "NONE", dir_right=(direction >= 0), crystals=local_crystals)
    if not local_bats and not local_slimes and not local_haz:
        return base
    if not base.reachable:
        return base

    swept = _find_jump_path_mode(grid, src, dst, allow_walljump, allow_dash, local_bats, local_slimes, local_haz, "SWEPT", dir_right=(direction >= 0), crystals=local_crystals)
    if swept.reachable:
        return swept
    return _find_jump_path_mode(grid, src, dst, allow_walljump, allow_dash, local_bats, local_slimes, local_haz, "DYNAMIC", dir_right=(direction >= 0), crystals=local_crystals)


def validate_level(
    grid: TileGrid,
    start_col: int = 3,
    goal_col: int = 96,
    allow_dash: bool = True,
    allow_walljump: bool = True,
    min_col: int = 1,
    max_col: int | None = None,
    enemies: tuple = (),
    hazards: tuple = (),
    pickups: tuple = (),
    goal_rows: tuple[int, int] | None = None,
) -> ValidationResult:
    """Validate whole level end-to-end by building reachability graph & running BFS from start_col to goal_col."""
    bat_cnt = sum(1 for e in enemies if e.kind == 2)
    hi_col = min(grid.cols - 2, max_col if max_col is not None else (grid.cols - 2 if goal_rows is not None else goal_col + 8))

    # Solver view: model moving track platforms (HZ_PLAT / HZ_VPLAT) as virtual one-way pads
    # along their rails and shootable ON/OFF switches ('G' + 'D'/'d') as toggleable bridges/gates!
    has_target = any("G" in r for r in grid.rows)
    has_plat = any(getattr(h, "kind", 1) in (HZ_PLAT, HZ_VPLAT) for h in hazards)
    has_d = any(("d" in r or "D" in r) for r in grid.rows)
    if (has_target and has_d) or has_plat:
        vrows = [list(r) for r in grid.rows]
        if has_target and has_d:
            for r_i in range(grid.nrows):
                for c_i in range(grid.cols):
                    ch = vrows[r_i][c_i]
                    if ch == "D":
                        vrows[r_i][c_i] = "."
                    elif ch == "d":
                        vrows[r_i][c_i] = "-"
        for h in hazards:
            hk = getattr(h, "kind", 1)
            if hk == HZ_PLAT:
                pr = (h.y - ARENA_Y_TOP) >> 3
                if 2 <= pr < grid.nrows:
                    xs = list(range(h.minx, h.maxx + 1, 40))
                    if not xs or xs[-1] != h.maxx:
                        xs.append(h.maxx)
                    for px_i in xs:
                        c0 = max(1, px_i >> 3)
                        for dc in range(3):
                            cc = c0 + dc
                            if cc < grid.cols - 1 and vrows[pr][cc] == ".":
                                vrows[pr][cc] = "-"
            elif hk == HZ_VPLAT:
                c0 = max(1, h.x >> 3)
                ys = list(range(h.minx, h.maxx + 1, 32))
                if not ys or ys[-1] != h.maxx:
                    ys.append(h.maxx)
                for py_i in ys:
                    pr = (py_i - ARENA_Y_TOP) >> 3
                    if 2 <= pr < grid.nrows:
                        for dc in range(3):
                            cc = c0 + dc
                            if cc < grid.cols - 1 and vrows[pr][cc] == ".":
                                vrows[pr][cc] = "-"
        work_grid = TileGrid(["".join(r) for r in vrows])
    else:
        work_grid = grid

    ledges = find_ledges(work_grid, min_col=min_col, max_col=hi_col)
    if not ledges:
        return ValidationResult(False, [], [], [], set(), False, "No standable ledges found", bat_checked=bat_cnt)

    # Find spawn ledge near col 3 (flat: row 22/23; tall: topmost solid ledge matching src/adv_load.c)
    spawn_idx = None
    best_score = 9999
    for idx, ld in enumerate(ledges):
        if ld.c_start <= start_col <= ld.c_end:
            score = ld.row if work_grid.nrows > 26 else abs(ld.row - 23)
            if score < best_score:
                best_score = score
                spawn_idx = idx
    if spawn_idx is None:
        return ValidationResult(False, ledges, [], [], set(), False, f"No spawn ledge covering col {start_col}", bat_checked=bat_cnt)

    visited: set[int] = {spawn_idx}
    queue: deque[int] = deque([spawn_idx])
    parent_traj: dict[int, Trajectory] = {}
    rejected: list[Trajectory] = []
    goal_idx: int | None = None
    is_tall = work_grid.nrows > 26

    # Pre-index candidate ledges (overlapping overhead ledges + tall switchbacks)
    wrows = work_grid.rows
    wcols = work_grid.cols
    while queue:
        u = queue.popleft()
        lu = ledges[u]
        if lu.c_end >= goal_col and (goal_rows is None or (goal_rows[0] <= lu.row <= goal_rows[1])):
            goal_idx = u
            break

        # Consider candidate ledges ahead, overlapping above/below, or leftward on tall maps
        candidates = []
        for v, lv in enumerate(ledges):
            if v in visited or v == u:
                continue
            dx_r = lv.c_start - lu.c_end
            dx_l = lu.c_start - lv.c_end
            dy = lu.row - lv.row
            overlap = (lv.c_start <= lu.c_end and lv.c_end >= lu.c_start)
            min_dy = -70 if is_tall else -14
            max_dy = 16
            max_dx = 14 if allow_dash else 12
            if not (min_dy <= dy <= max_dy):
                continue
            if overlap or (-4 <= dx_r <= max_dx) or (is_tall and -4 <= dx_l <= max_dx):
                if is_tall and abs(dy) >= 4:
                    r_lo, r_hi = (lv.row, lu.row - 1) if dy > 0 else (lu.row, lv.row - 1)
                    c_lo = max(0, min(lu.c_start, lv.c_start) - 6)
                    c_hi = min(wcols - 1, max(lu.c_end, lv.c_end) + 6)
                    if any(all(wrows[rr][cc] in ("#", "%") for cc in range(c_lo, c_hi + 1)) for rr in range(r_lo, r_hi)):
                        continue
                candidates.append((v, dx_r, dx_l, abs(dy)))

        candidates.sort(key=lambda item: (min(max(0, item[1]), max(0, item[2])) if is_tall else max(0, item[1]), item[3]))
        for v, dx_r, dx_l, _ in candidates:
            lv = ledges[v]
            # Try rightward first; on tall maps (or overlapping left shifts) also try leftward
            dirs = (1, -1) if (is_tall or lv.c_end < lu.c_end) else (1,)
            traj = Trajectory(src=lu, dst=lv, reachable=False, move_class="FAILED")
            for d in dirs:
                t = find_jump_path(
                    work_grid,
                    lu,
                    lv,
                    allow_walljump=allow_walljump,
                    allow_dash=allow_dash,
                    enemies=enemies,
                    hazards=hazards,
                    direction=d,
                    pickups=pickups,
                )
                if t.reachable:
                    traj = t
                    break
            if traj.reachable:
                visited.add(v)
                parent_traj[v] = traj
                queue.append(v)
            elif 1 <= lv.c_start - lu.c_end <= 9 and -4 <= lu.row - lv.row <= 4:
                rejected.append(traj)

    if goal_idx is None:
        max_col_reached = max(ledges[idx].c_end for idx in visited)
        return ValidationResult(
            passed=False,
            ledges=ledges,
            path_edges=list(parent_traj.values()),
            rejected_edges=rejected,
            visited_indices=visited,
            goal_reached=False,
            reason=f"BFS stalled at col {max_col_reached} (goal col {goal_col} unreachable)",
            bat_checked=bat_cnt,
        )

    # Reconstruct winning spine path from spawn to goal
    spine: list[Trajectory] = []
    cur = goal_idx
    while cur != spawn_idx:
        t = parent_traj[cur]
        spine.append(t)
        cur = ledges.index(t.src)
    spine.reverse()

    return ValidationResult(
        passed=True,
        ledges=ledges,
        path_edges=spine,
        rejected_edges=rejected,
        visited_indices=visited,
        goal_reached=True,
        reason=f"Goal reached in {len(spine)} validated hops",
        bat_checked=bat_cnt,
    )
