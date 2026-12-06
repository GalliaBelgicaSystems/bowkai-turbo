"""Reachability validator and directed-graph BFS over 26x128 parkour grids."""

from collections import deque
from dataclasses import dataclass, field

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


def _col_standable(grid: TileGrid, r: int, c: int) -> bool:
    if r < 3 or r >= ARENA_ROWS:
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
    max_col = min(max_col, ADV_COLS - 2)
    for r in range(3, ARENA_ROWS):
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
) -> Trajectory | None:
    st = PlayerSimState(px=start_px, py=start_py, gnd=1, coyote=5)
    pts = [(st.px + 6, st.py + 7)]
    did_jump = False
    wall_jumps = 0
    dir_right = True
    wj_timer = 0
    best_traj: Trajectory | None = None

    for f in range(max_frames):
        left = not dir_right
        right = dir_right
        jump_trig = False
        jump_held = False
        dash_trig = False
        down = False

        if mode == "DROP_R":
            if f == 0:
                down = True
                jump_trig = True
        elif mode != "WALK":
            if not did_jump:
                if f == takeoff_delay or (st.coyote > 0 and not st.gnd and takeoff_delay == 99):
                    if mode == "DASH":
                        dash_trig = True
                    jump_trig = True
                    jump_held = True
                    did_jump = True
            else:
                if f < takeoff_delay + hold_jump_frames:
                    jump_held = True

        # Wall-jump support if hitting wall while airborne
        if mode == "WALLJUMP" and did_jump and st.wall != 0 and wall_jumps < 4 and wj_timer == 0:
            jump_trig = True
            jump_held = True
            wall_jumps += 1
            dir_right = (st.wall == 1)  # Bounce away from wall
            left = not dir_right
            right = dir_right
            wj_timer = 6
        elif mode == "WALLCLIMB" and did_jump and st.wall != 0 and wall_jumps < 5 and wj_timer == 0:
            jump_trig = True
            jump_held = True
            wall_jumps += 1
            # Keep pressing into wall to jump straight up & scale single vertical wall
            dir_right = (st.wall == 2)
            left = not dir_right
            right = dir_right
            wj_timer = 10
        elif wj_timer > 0:
            wj_timer -= 1
            jump_held = True
            if wj_timer == 0 and st.wall == 0:
                # Re-aim toward destination X
                target_cx = (dst.x_left + dst.x_right) >> 1
                dir_right = (st.px + 6) <= target_cx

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
        )
        pts.append((st.px + 6, st.py + 7))

        if st.hurt_pit or st.hurt_spike:
            return None

        on_dst, margin = _is_on_ledge(st, dst)
        if on_dst and f >= 1:
            # Classify difficulty of move
            if mode == "WALK" or mode == "DROP_R":
                mc = "WALK"
            elif mode == "DASH":
                mc = "DASH"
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
            # Grounded somewhere else; unless trying walljump or passing intermediate ground, allow short run? Better stop.
            if mode != "WALLJUMP":
                return None

    return None


def find_jump_path(
    grid: TileGrid,
    src: Ledge,
    dst: Ledge,
    allow_walljump: bool = True,
    allow_dash: bool = True,
) -> Trajectory:
    """Test whether dst_ledge is physically reachable from src_ledge under exact game physics."""
    # Prune impossible spatial deltas quickly
    dx_gap = dst.x_left - src.x_right
    dy_up = src.row - dst.row  # positive = climbing up
    if dx_gap > 112:  # > 14 tiles gap unreachable even with dash
        return Trajectory(src=src, dst=dst, reachable=False, move_class="FAILED")
    if dst.x_right < src.x_left - 24 and not allow_walljump:
        return Trajectory(src=src, dst=dst, reachable=False, move_class="FAILED")
    if dy_up > 5 and not allow_walljump:
        return Trajectory(src=src, dst=dst, reachable=False, move_class="FAILED")

    takeoff_x_edge = max(src.x_left, src.x_right - PLR_W)
    takeoff_x_mid = max(src.x_left, src.x_right - PLR_W - 8)
    start_py = src.stand_py

    # Run-up starting X so player hits top run speed before edge
    runup_x = max(8, max(src.x_left, src.x_right - 36))

    # 1. Simple walk / step off / one-way drop
    for sx in (takeoff_x_edge, src.x_left + 2):
        t = _simulate_script(grid, sx, start_py, dst, "WALK", 0, max_frames=48)
        if t:
            t.src = src
            return t
    if src.kind == COL_ONEWAY and dst.row > src.row and src.c_start <= dst.c_end and src.c_end >= dst.c_start:
        mid_x = max(src.x_left, min(src.x_right - PLR_W, ((max(src.c_start, dst.c_start) + min(src.c_end, dst.c_end)) * 4) - 6))
        t = _simulate_script(grid, mid_x, start_py, dst, "DROP_R", 0, max_frames=45)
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
            t = _simulate_script(grid, sx, start_py, dst, "JUMP", hold, takeoff_delay=delay, max_frames=65)
            if t:
                t.src = src
                if t.margin_px >= 6:
                    return t
                if best_prec is None or t.margin_px > best_prec.margin_px:
                    best_prec = t

    # Also test earlier jump from mid-ledge in case of low overhang near ledge edge
    if takeoff_x_mid < takeoff_x_edge:
        for hold in (24, 14, 4, 0):
            t = _simulate_script(grid, takeoff_x_mid, start_py, dst, "JUMP", hold, takeoff_delay=0, max_frames=65)
            if t:
                t.src = src
                if t.margin_px >= 6:
                    return t
                if best_prec is None or t.margin_px > best_prec.margin_px:
                    best_prec = t

    if best_prec is not None:
        return best_prec

    # 3. Dash-jump (needed only for wide chasms 6-9 tiles)
    if allow_dash:
        for sx in (takeoff_x_edge, takeoff_x_mid):
            t = _simulate_script(grid, sx, start_py, dst, "DASH", 26, takeoff_delay=0, max_frames=75)
            if t:
                t.src = src
                return t

    # 4. Wall-jump climb (cross-chimney bounce or single-wall straight-up scale)
    if allow_walljump and (dy_up >= 3 or dx_gap <= 56):
        for sx in (takeoff_x_edge, max(src.x_left, (src.x_left + src.x_right) // 2 - 6)):
            for wmode in ("WALLJUMP", "WALLCLIMB"):
                t = _simulate_script(grid, sx, start_py, dst, wmode, 22, takeoff_delay=0, max_frames=110)
                if t:
                    t.src = src
                    return t

    return Trajectory(src=src, dst=dst, reachable=False, move_class="FAILED")


def validate_level(
    grid: TileGrid,
    start_col: int = 3,
    goal_col: int = 96,
    allow_dash: bool = True,
    allow_walljump: bool = True,
    min_col: int = 1,
    max_col: int | None = None,
) -> ValidationResult:
    """Validate whole level end-to-end by building reachability graph & running BFS from start_col to goal_col."""
    hi_col = min(ADV_COLS - 2, max_col if max_col is not None else goal_col + 8)
    ledges = find_ledges(grid, min_col=min_col, max_col=hi_col)
    if not ledges:
        return ValidationResult(False, [], [], [], set(), False, "No standable ledges found")

    # Find spawn ledge near col 3 (prefer lowest solid ledge near player start y=186 -> row 22/23)
    spawn_idx = None
    best_score = 9999
    for idx, ld in enumerate(ledges):
        if ld.c_start <= start_col <= ld.c_end:
            dist = abs(ld.row - 23)
            if dist < best_score:
                best_score = dist
                spawn_idx = idx
    if spawn_idx is None:
        return ValidationResult(False, ledges, [], [], set(), False, f"No spawn ledge covering col {start_col}")

    visited: set[int] = {spawn_idx}
    queue: deque[int] = deque([spawn_idx])
    parent_traj: dict[int, Trajectory] = {}
    rejected: list[Trajectory] = []
    goal_idx: int | None = None

    # Pre-index forward candidate ledges
    while queue:
        u = queue.popleft()
        lu = ledges[u]
        if lu.c_end >= goal_col:
            goal_idx = u
            break

        # Consider candidate ledges ahead (or above via walljump/oneway) within plausible window
        candidates = []
        for v, lv in enumerate(ledges):
            if v in visited or v == u:
                continue
            dx = lv.c_start - lu.c_end
            dy = lu.row - lv.row
            if -4 <= dx <= 12 and -12 <= dy <= 16:
                candidates.append((v, dx, abs(dy)))

        candidates.sort(key=lambda item: (max(0, item[1]), item[2]))
        for v, _, _ in candidates:
            lv = ledges[v]
            traj = find_jump_path(grid, lu, lv, allow_walljump=allow_walljump, allow_dash=allow_dash)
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
    )
