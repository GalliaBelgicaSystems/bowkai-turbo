"""Exact 60 Hz 4.4 fixed-point Adventure Mode player physics matching src/adventure.c."""

from dataclasses import dataclass

ARENA_ROWS = 26
ADV_COLS = 128
ARENA_Y_TOP = 24
BOSS_START_COL = 96

PLR_W = 12
PLR_H = 14

MOVE_ACCEL = 5
MOVE_DECEL = 6
MAX_RUN_VX = 26
JUMP_VY = -58
WALL_JUMP_VX = 30
WALL_JUMP_VY = -52
GRAVITY = 3
MAX_FALL_VY = 54
WALL_SLIDE_VY = 10

COYOTE_FRAMES = 5
JUMP_BUF_FRAMES = 5
DASH_FRAMES = 8
DASH_VX = 54
DASH_CD_FRAMES = 28

COL_EMPTY = 0
COL_PORTAL = 1
COL_ONEWAY = 2
COL_SPIKE = 3
COL_SOLID = 4
COL_CRACKED = 5

SOLID_CHARS = {"#", "%", "=", "|", "*", "C", "I", "G", "D"}

CHAR_TO_COL = {
    "#": COL_SOLID,
    "%": COL_SOLID,
    "=": COL_SOLID,
    "|": COL_SOLID,
    "*": COL_CRACKED,
    "C": COL_SOLID,
    "I": COL_SOLID,
    "G": COL_SOLID,
    "D": COL_SOLID,
    "d": COL_EMPTY,
    "-": COL_ONEWAY,
    "^": COL_SPIKE,
    "v": COL_SPIKE,
    "<": COL_SPIKE,
    ">": COL_SPIKE,
    "S": COL_EMPTY,
    "O": COL_PORTAL,
}


def char_to_col(ch: str) -> int:
    return CHAR_TO_COL.get(ch, COL_EMPTY)


class TileGrid:
    """NxM tile grid wrapper with fast O(1) collision queries (26 rows flat, up to 52 tall)."""

    def __init__(self, rows: list[str]):
        if not rows or not rows[0] or any(len(r) != len(rows[0]) for r in rows):
            raise ValueError("Expected non-empty uniform rows")
        self.nrows = len(rows)
        self.cols = len(rows[0])
        self.boss_start_col = self.cols - 32
        self.rows = list(rows)
        self.col_map = [[char_to_col(ch) for ch in row] for row in rows]

    def col_at(self, wx: int, wy: int, boss_lock: bool = False) -> int:
        col = wx >> 3
        if col < 0 or col >= self.cols:
            return COL_SOLID
        if boss_lock and col < self.boss_start_col:
            return COL_SOLID
        if wy < ARENA_Y_TOP:
            return COL_EMPTY
        row = (wy - ARENA_Y_TOP) >> 3
        if row >= self.nrows:
            return COL_EMPTY
        return self.col_map[row][col]

    def tile_at(self, wx: int, wy: int) -> str:
        col = wx >> 3
        if col < 0 or col >= self.cols or wy < ARENA_Y_TOP:
            return "."
        row = (wy - ARENA_Y_TOP) >> 3
        if row < 0 or row >= self.nrows:
            return "."
        return self.rows[row][col]

    def tile_at_rc(self, r: int, c: int) -> str:
        return self.rows[r][c]

    def col_at_rc(self, r: int, c: int) -> int:
        if r < 0 or r >= self.nrows or c < 0 or c >= self.cols:
            return COL_SOLID
        return self.col_map[r][c]


@dataclass
class PlayerSimState:
    px: int
    py: int
    vx: int = 0
    vy: int = 0
    subx: int = 0
    suby: int = 0
    gnd: int = 1
    wall: int = 0
    coyote: int = COYOTE_FRAMES
    jbuf: int = 0
    drop: int = 0
    dash: int = 0
    dash_cd: int = 0
    facing: int = 0  # 0 = right, 1 = left
    wings: int = 0
    airjump: int = 1
    hurt_pit: bool = False
    hurt_spike: bool = False
    frame: int = 0
    hit_spring: bool = False
    hit_crystal: bool = False

    def copy(self) -> "PlayerSimState":
        return PlayerSimState(**self.__dict__)


def _clamp_s8(val: int) -> int:
    if val < -128:
        return -128
    if val > 127:
        return 127
    return val


def step_player(
    grid: TileGrid,
    st: PlayerSimState,
    left: bool = False,
    right: bool = False,
    up: bool = False,
    down: bool = False,
    jump_held: bool = False,
    jump_trig: bool = False,
    dash_trig: bool = False,
    shoot_break: bool = False,
    crystals: tuple = (),
) -> PlayerSimState:
    """Advance player physics by 1 NTSC frame (exact port of adv_step_player + BANK13).

    If shoot_break is True, COL_CRACKED ('*') and switch-gate ('D') tiles are
    treated as passable (simulating shooting ahead with an arrow).
    """
    s = st.copy()
    s.frame += 1
    s.hurt_pit = False
    s.hurt_spike = False
    s.hit_spring = False
    s.hit_crystal = False

    on_ice = bool(s.gnd and grid.tile_at(s.px + (PLR_W >> 1), s.py + PLR_H + 1) == "I")
    accel = 1 if on_ice else MOVE_ACCEL
    decel = 1 if on_ice else MOVE_DECEL

    if s.drop > 0:
        s.drop -= 1
    if s.dash > 0:
        s.dash -= 1
    if s.dash_cd > 0:
        s.dash_cd -= 1

    if left:
        s.facing = 1
    elif right:
        s.facing = 0

    if dash_trig and s.dash_cd == 0:
        s.dash = DASH_FRAMES
        s.dash_cd = DASH_CD_FRAMES
        s.vx = -DASH_VX if s.facing else DASH_VX
        s.vy = 0

    duck = 1 if (s.gnd and down and s.dash == 0) else 0

    if s.dash > 0:
        s.vx = -DASH_VX if s.facing else DASH_VX
    elif duck:
        if s.vx > decel:
            s.vx -= decel
        elif s.vx < -decel:
            s.vx += decel
        else:
            s.vx = 0
    else:
        if left:
            if s.vx > -MAX_RUN_VX:
                s.vx -= accel
                if s.vx < -MAX_RUN_VX:
                    s.vx = -MAX_RUN_VX
            elif s.vx < -MAX_RUN_VX and (s.frame & 1):
                s.vx += 1
        elif right:
            if s.vx < MAX_RUN_VX:
                s.vx += accel
                if s.vx > MAX_RUN_VX:
                    s.vx = MAX_RUN_VX
            elif s.vx > MAX_RUN_VX and (s.frame & 1):
                s.vx -= 1
        else:
            if s.vx > decel:
                s.vx -= decel
            elif s.vx < -decel:
                s.vx += decel
            else:
                s.vx = 0

    def is_solid(wx: int, wy: int) -> bool:
        c = grid.col_at(wx, wy)
        if shoot_break and (c == COL_CRACKED or grid.tile_at(wx, wy) == "D"):
            return False
        return c >= COL_SOLID

    # Horizontal movement + collision
    if s.vx != 0:
        sx = s.subx + s.vx
        dx = sx >> 4
        s.subx = sx & 0x0F
        nx = s.px + dx
        max_px = (grid.cols * 8) - 20
        if nx < 8:
            s.px = 8
            s.vx = 0
        elif nx > max_px:
            s.px = max_px
            s.vx = 0
        else:
            s.px = nx

    xl = s.px
    xr = s.px + (PLR_W - 1)
    yt = s.py + 2
    yb = s.py + (PLR_H - 2)
    s.wall = 0
    if s.vx > 0:
        if is_solid(xr, yt) or is_solid(xr, yb):
            s.px = (xr & 0xFFF8) - PLR_W
            s.subx = 15
            s.vx = 0
            if not s.gnd:
                s.wall = 2
    elif s.vx < 0:
        if is_solid(xl, yt) or is_solid(xl, yb):
            s.px = (xl & 0xFFF8) + 8
            s.subx = 0
            s.vx = 0
            if not s.gnd:
                s.wall = 1
    if not s.gnd and s.wall == 0:
        if left and (is_solid(s.px - 1, yt) or is_solid(s.px - 1, yb)):
            s.wall = 1
            s.vx = 0
            s.subx = 0
        elif right and (is_solid(s.px + PLR_W, yt) or is_solid(s.px + PLR_W, yb)):
            s.wall = 2
            s.vx = 0
            s.subx = 15

    if s.gnd:
        s.coyote = COYOTE_FRAMES
    elif s.coyote > 0:
        s.coyote -= 1

    if jump_trig:
        if (
            down
            and s.gnd
            and grid.col_at(s.px + (PLR_W >> 1), s.py + PLR_H + 1) == COL_ONEWAY
        ):
            s.drop = 10
            s.gnd = 0
            s.coyote = 0
        else:
            s.jbuf = JUMP_BUF_FRAMES
    elif s.jbuf > 0:
        s.jbuf -= 1

    if s.gnd and s.dash == 0 and s.dash_cd > 6:
        s.dash_cd = 6
    if s.gnd or s.wall != 0:
        s.airjump = 1
    if s.jbuf > 0:
        if s.coyote > 0:
            if s.dash > 0:
                s.dash = 0
                s.vx = -DASH_VX if s.facing else DASH_VX
            s.vy = JUMP_VY
            s.gnd = 0
            s.coyote = 0
            s.jbuf = 0
        else:
            wdir = s.wall
            if wdir == 0 and not s.gnd:
                if is_solid(s.px - 3, yt) or is_solid(s.px - 3, yb):
                    wdir = 1
                elif is_solid(s.px + PLR_W + 2, yt) or is_solid(s.px + PLR_W + 2, yb):
                    wdir = 2
            if wdir != 0:
                s.vy = -66 if s.dash > 0 else WALL_JUMP_VY
                s.dash = 0
                s.dash_cd = 0
                if (wdir == 1 and (left or (up and not right))) or (wdir == 2 and (right or (up and not left))):
                    s.vx = 10 if wdir == 1 else -10
                else:
                    s.vx = WALL_JUMP_VX if wdir == 1 else -WALL_JUMP_VX
                    s.facing = 0 if wdir == 1 else 1
                s.jbuf = 0
            elif s.wings and s.airjump:
                s.airjump = 0
                s.vy = JUMP_VY
                s.jbuf = 0

    if s.vy < -22 and not jump_held:
        s.vy = -22
    if s.dash > 0:
        s.vy = 0
    else:
        s.vy = _clamp_s8(s.vy + GRAVITY)
        if s.wall != 0 and s.vy > 0:
            if s.vy > WALL_SLIDE_VY:
                s.vy = WALL_SLIDE_VY
        elif s.vy > MAX_FALL_VY:
            s.vy = MAX_FALL_VY

    # Vertical movement + collision
    prev_b = s.py + PLR_H
    sy = s.suby + s.vy
    dy = sy >> 4
    s.suby = sy & 0x0F
    ny = s.py + dy
    if ny < ARENA_Y_TOP:
        ny = ARENA_Y_TOP
        s.vy = 0
    if ny > grid.nrows * 8 + 16:
        ny = grid.nrows * 8 + 16
    s.py = ny

    s.gnd = 0
    xl = s.px + 1
    xr = s.px + (PLR_W - 2)
    if s.vy < 0:
        if is_solid(xl, s.py) or is_solid(xr, s.py):
            s.py = ((s.py - ARENA_Y_TOP) & ~7) + ARENA_Y_TOP + 8
            s.suby = 0
            s.vy = 0
    else:
        yb = s.py + PLR_H
        c1 = grid.col_at(xl, yb)
        c2 = grid.col_at(xr, yb)
        hit = (is_solid(xl, yb) or is_solid(xr, yb))
        if not hit and s.drop == 0 and (c1 == COL_ONEWAY or c2 == COL_ONEWAY):
            ptop = ((yb - ARENA_Y_TOP) & ~7) + ARENA_Y_TOP + 2
            if prev_b <= ptop:
                hit = True
        if hit:
            s.py = ((yb - ARENA_Y_TOP) & ~7) + ARENA_Y_TOP - PLR_H
            s.suby = 0
            s.vy = 0
            s.gnd = 1

    # Bounce Springs ('S') + Side Bumpers & Dash Crystals (PUP_CRYSTAL) — exact match to BANK13
    if (
        grid.tile_at(s.px + 3, s.py + PLR_H - 2) == "S"
        or grid.tile_at(s.px + PLR_W - 4, s.py + PLR_H - 2) == "S"
    ):
        s.vy = -76
        s.gnd = 0
        s.coyote = 0
        s.dash = 0
        s.dash_cd = 0
        s.airjump = 1
        s.hit_spring = True
    elif s.py >= ARENA_Y_TOP:
        def _is_wall_bumper(px_x: int, px_y: int, wall_dx: int) -> bool:
            if grid.tile_at(px_x, px_y) != "S":
                return False
            if grid.tile_at(px_x, px_y + 8) != ".":
                return False
            return grid.col_at(px_x + wall_dx, px_y) >= COL_SOLID

        if _is_wall_bumper(s.px + PLR_W, s.py + 6, +8) or _is_wall_bumper(s.px + PLR_W, s.py + 2, +8):
            s.vy = -36
            s.vx = -52
            s.facing = 1
            s.gnd = 0
            s.coyote = 0
            s.dash = 0
            s.dash_cd = 0
            s.airjump = 1
            s.hit_spring = True
        elif _is_wall_bumper(s.px - 1, s.py + 6, -8) or _is_wall_bumper(s.px - 1, s.py + 2, -8):
            s.vy = -36
            s.vx = 52
            s.facing = 0
            s.gnd = 0
            s.coyote = 0
            s.dash = 0
            s.dash_cd = 0
            s.airjump = 1
            s.hit_spring = True
        elif not s.gnd:
            if grid.tile_at(s.px - 1, s.py + 6) == "S":
                s.vy = -68
                s.vx = 42
                s.facing = 0
                s.dash = 0
                s.dash_cd = 0
                s.airjump = 1
                s.hit_spring = True
            elif grid.tile_at(s.px + PLR_W, s.py + 6) == "S":
                s.vy = -68
                s.vx = -42
                s.facing = 1
                s.dash = 0
                s.dash_cd = 0
                s.airjump = 1
                s.hit_spring = True

    if crystals:
        for cx, cy in crystals:
            if (s.px + PLR_W >= cx and s.px <= cx + 10) and abs((s.py + 7) - (cy + 4)) < 12:
                s.dash_cd = 0
                s.airjump = 1
                s.hit_crystal = True
                break

    # Hazards
    if s.py >= grid.nrows * 8 + 8 and grid.col_at(s.px + 6, grid.nrows * 8 + 20) == COL_EMPTY:
        s.hurt_pit = True
    if (
        grid.col_at(s.px + 3, s.py + PLR_H - 2) == COL_SPIKE
        or grid.col_at(s.px + PLR_W - 4, s.py + PLR_H - 2) == COL_SPIKE
        or grid.col_at(s.px + (PLR_W >> 1), s.py + 3) == COL_SPIKE
    ):
        s.hurt_spike = True

    return s
