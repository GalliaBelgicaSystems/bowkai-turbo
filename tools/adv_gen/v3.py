"""v3 Procedural Action-Platformer Level Generator for BOWKAI Adventure Mode.

Replaces v2's fixed-recipe painters and hop-cap with:
1. Longer stages (flat 176..248 cols; tall 64x64..96 multi-floor serpentines).
2. A pacing-beat grammar that composes 16 compound, parameterized setpieces
   (combining terrain, enemies, hazards, cracked-block gates, and split routes).
3. Strict fairness validation: every stage's main path is proven clearable with
   `allow_walljump=False` and `allow_dash=False` (zero spike wall-drops, zero
   mandatory Kaizo tricks, zero blind drops onto spikes).
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .challenges import (
    EN_ARCHER,
    EN_BAT,
    EN_NINJA,
    EN_SLIME,
    HZ_FIREBAR,
    HZ_PLAT,
    HZ_SAW,
    HZ_VPLAT,
    HZ_VSAW,
    PUP_BOLT,
    PUP_BOMB,
    PUP_CRYSTAL,
    PUP_DRILL,
    PUP_HEART,
    PUP_SHIELD,
    PUP_WINGS,
    EnemySpec,
    HazardSpec,
    PickupSpec,
    _firebar_spec,
)
from .fingerprint import ensure_fingerprint, extract_fingerprint
from .common import (
    MAX_ENEMIES,
    MAX_HAZARDS,
    MAX_PICKUPS,
    GeneratedStage,
    PlacedChunk,
    _decorate_background,
    _pick_checkpoint,
    _pick_three_checkpoints,
    _pick_two_checkpoints,
    _place_guaranteed_pickups,
    _stamp_boss_chamber,
    _stamp_intro,
    _stamp_mixed_arena,
    _stamp_mixed_intro,
    _stamp_portal_exit,
)
from .physics import TileGrid
from .scorer import campaign_difficulty
from .similarity import novelty
from .validator import validate_level


def _py(row: int) -> int:
    """World Y of a ground actor standing on top of tile row `row`."""
    return 24 + row * 8 - 8


class Overrun(Exception):
    """A setpiece would exceed canvas bounds; caller skips or clamps."""


class WorldV3:
    """Canvas + directional cursor for v3 flat and tall multi-floor stages."""

    def __init__(
        self,
        rng: random.Random,
        cols: int,
        rows: int,
        flat: bool,
        theme: int = 0,
    ):
        self.rng = rng
        self.cols = cols
        self.rows = rows
        self.flat = flat
        self.theme = theme
        self.cv = [["." for _ in range(cols)] for _ in range(rows)]
        self.enemies: list[EnemySpec] = []
        self.hazards: list[HazardSpec] = []
        self.pickups: list[PickupSpec] = []
        self.placed: list[PlacedChunk] = []

    def put(self, r: int, c: int, ch: str) -> None:
        if 0 <= r < self.rows and 0 <= c < self.cols:
            self.cv[r][c] = ch

    def get(self, r: int, c: str | int) -> str:
        if 0 <= r < self.rows and 0 <= c < self.cols:
            return self.cv[r][c]
        return "%"

    def ground(self, c0: int, c1: int, r: int, top: str = "#") -> None:
        a, b = min(c0, c1), max(c0, c1)
        for c in range(a, b + 1):
            self.put(r, c, top)
            for rr in range(r + 1, self.rows):
                self.put(rr, c, "%")

    def deck(self, c0: int, c1: int, r: int, thick: int = 2, ch: str = "=") -> None:
        a, b = min(c0, c1), max(c0, c1)
        for c in range(a, b + 1):
            for t in range(thick):
                self.put(r + t, c, ch)

    def run_floor(self, c0: int, c1: int, r: int, ch: str = "#") -> None:
        if self.flat or r >= self.rows - 16:
            self.ground(c0, c1, r, top=ch)
        else:
            self.deck(c0, c1, r, thick=2, ch="=" if ch == "#" else ch)

    def oneway(self, c0: int, c1: int, r: int) -> None:
        a, b = min(c0, c1), max(c0, c1)
        for c in range(a, b + 1):
            self.put(r, c, "-")

    def wall(self, c: int, r0: int, r1: int, ch: str = "%") -> None:
        for r in range(max(1, min(r0, r1)), min(self.rows, max(r0, r1) + 1)):
            self.put(r, c, ch)

    def clear_rect(self, c0: int, c1: int, r0: int, r1: int) -> None:
        a, b = min(c0, c1), max(c0, c1)
        for r in range(max(1, min(r0, r1)), min(self.rows, max(r0, r1) + 1)):
            for c in range(a, b + 1):
                self.put(r, c, ".")

    # -- entities ----------------------------------------------------------
    def slime(self, ca: int, cb: int, r: int) -> None:
        a, b = min(ca, cb), max(ca, cb)
        if b - a < 3:
            return
        self.enemies.append(
            EnemySpec(
                EN_SLIME,
                ((a + b) // 2) * 8,
                _py(r),
                1 if self.rng.random() < 0.5 else -1,
                a * 8 + 4,
                b * 8 - 12,
            )
        )

    def archer(self, c: int, r: int, perch: int = 2) -> None:
        pr = r - perch
        if pr < 3:
            return
        self.put(pr, c, "#")
        self.enemies.append(EnemySpec(EN_ARCHER, c * 8, _py(pr), 0, 0, 0, tmr=48))

    def bat(self, ca: int, cb: int, row: int) -> None:
        a, b = min(ca, cb), max(ca, cb)
        if row < 2 or b <= a + 2:
            return
        self.enemies.append(
            EnemySpec(EN_BAT, ((a + b) // 2) * 8, 24 + row * 8, 1, a * 8, b * 8)
        )

    def vbat(self, c: int, r_top: int, r_bot: int) -> None:
        if r_bot - r_top < 4:
            return
        self.enemies.append(
            EnemySpec(
                EN_BAT,
                c * 8 + 4,
                24 + (r_bot - 3) * 8,
                0,
                24 + max(3, r_top) * 8,
                24 + (r_bot - 2) * 8,
                tmr=1,
            )
        )

    def saw(self, ca: int, cb: int, r: int, speed: int = 1) -> None:
        a, b = min(ca, cb), max(ca, cb)
        if b - a < 4:
            return
        self.hazards.append(
            HazardSpec(
                HZ_SAW,
                ((a + b) // 2) * 8,
                24 + (r - 3) * 8,
                speed,
                a * 8 + 4,
                b * 8,
            )
        )

    def firebar(self, c: int, pivot_r: int, tame: bool = False, diff: float = 0.7) -> None:
        if pivot_r < 4:
            return
        self.put(pivot_r - 1, c - 1, "=")
        self.put(pivot_r - 1, c, "=")
        self.put(pivot_r - 1, c + 1, "=")
        self.put(pivot_r, c, "=")
        self.hazards.append(
            _firebar_spec(c * 8 + 4, 24 + pivot_r * 8 + 4, diff, tame=tame)
        )

    def pickup(self, kind: int, c: int, ledge_r: int) -> None:
        self.pickups.append(PickupSpec(kind, c * 8, 24 + (ledge_r - 2) * 8))

    def crystal(self, c: int, row: int) -> None:
        """Floating mid-air Celeste Dash Crystal (respawns every 2.5s)."""
        if 2 <= row < self.rows - 2 and 2 <= c < self.cols - 2:
            self.pickups.append(PickupSpec(PUP_CRYSTAL, c * 8, 24 + row * 8))

    def ninja(self, c: int, r: int) -> None:
        if 4 <= c < self.cols - 6 and 4 <= r < self.rows - 1:
            self.enemies.append(EnemySpec(EN_NINJA, c * 8, 24 + r * 8 - 14, -1, 0, 0, tmr=18))

    def vsaw(self, c: int, r_top: int, r_bot: int, speed: int = 1) -> None:
        if r_bot - r_top < 4:
            return
        y_top = 24 + max(2, r_top) * 8
        y_bot = 24 + min(self.rows - 3, r_bot) * 8
        if y_bot - y_top < 24:
            return
        self.hazards.append(
            HazardSpec(
                HZ_VSAW,
                c * 8,
                (y_top + y_bot) // 2,
                speed,
                y_top,
                y_bot,
            )
        )

    def plat(self, ca: int, cb: int, row: int, speed: int = 1) -> None:
        """Horizontal 24px moving girder lift patrolling ca..cb at row."""
        a, b = min(ca, cb), max(ca, cb)
        if b - a < 3 or not (3 <= row < self.rows - 2):
            return
        minx = a * 8
        maxx = max(minx + 16, (b - 2) * 8)
        self.hazards.append(
            HazardSpec(
                HZ_PLAT,
                (minx + maxx) // 2,
                24 + row * 8,
                speed,
                minx,
                maxx,
            )
        )

    def vplat(self, c: int, r_top: int, r_bot: int, speed: int = 1) -> None:
        """Vertical 24px moving elevator lift patrolling r_top..r_bot at col c..c+2."""
        rt, rb = min(r_top, r_bot), max(r_top, r_bot)
        if rb - rt < 3 or not (2 <= c < self.cols - 4):
            return
        y_top = 24 + max(3, rt) * 8
        y_bot = 24 + min(self.rows - 3, rb) * 8
        if y_bot - y_top < 24:
            return
        self.hazards.append(
            HazardSpec(
                HZ_VPLAT,
                c * 8,
                (y_top + y_bot) // 2,
                speed,
                y_top,
                y_bot,
            )
        )

    def crumble(self, c0: int, c1: int, r: int) -> None:
        a, b = min(c0, c1), max(c0, c1)
        for c in range(a, b + 1):
            self.put(r, c, "C")

    def ice_floor(self, c0: int, c1: int, r: int) -> None:
        a, b = min(c0, c1), max(c0, c1)
        if self.flat or r >= self.rows - 16:
            self.ground(a, b, r, top="I")
        else:
            self.deck(a, b, r, thick=1, ch="I")
            self.deck(a, b, r + 1, thick=1, ch="%")

    def spring(self, c: int, floor_r: int) -> None:
        if 3 <= floor_r < self.rows:
            self.put(floor_r - 1, c, "S")

    def note(self, name: str, c0: int, c1: int, r0: int, r1: int, diff: float = 0.5) -> None:
        self.placed.append(PlacedChunk(name, min(c0, c1), max(c0, c1), r0, r1, diff, diff))


# ---------------------------------------------------------------------------
# Directional coordinate helper: lets every setpiece run Left->Right (+1)
# or Right->Left (-1) on tall serpentine floors.
# ---------------------------------------------------------------------------

@dataclass
class _Ctx:
    w: WorldV3
    rng: random.Random
    c_start: int      # entry column (leftmost if dir=+1, rightmost if dir=-1)
    width: int
    r: int            # entry surface row
    r_min: int        # highest allowed surface row (ceiling guard)
    r_max: int        # lowest allowed surface row (floor guard)
    dir_sign: int     # +1 (L->R) or -1 (R->L)
    diff: float
    allow_haz: bool
    allow_archers: bool
    allow_bats: bool
    allow_spikes: bool = True
    tame_firebar: bool = False
    allow_ninjas: bool = False
    ice_theme: bool = False

    def col(self, dx: int) -> int:
        return self.c_start + dx if self.dir_sign >= 0 else self.c_start - dx

    def span(self, dx0: int, dx1: int) -> tuple[int, int]:
        a, b = self.col(dx0), self.col(dx1)
        return (min(a, b), max(a, b))

    def floor(self, dx0: int, dx1: int, r: int, ch: str = "#") -> None:
        a, b = self.span(dx0, dx1)
        if self.ice_theme and ch == "#":
            self.w.ice_floor(a, b, r)
        else:
            self.w.run_floor(a, b, r, ch=ch)

    def ground(self, dx0: int, dx1: int, r: int, ch: str = "#") -> None:
        a, b = self.span(dx0, dx1)
        self.w.ground(a, b, r, top=ch)

    def deck(self, dx0: int, dx1: int, r: int, thick: int = 2, ch: str = "=") -> None:
        a, b = self.span(dx0, dx1)
        self.w.deck(a, b, r, thick=thick, ch=ch)

    def oneway(self, dx0: int, dx1: int, r: int) -> None:
        a, b = self.span(dx0, dx1)
        self.w.oneway(a, b, r)

    def crumble(self, dx0: int, dx1: int, r: int) -> None:
        a, b = self.span(dx0, dx1)
        self.w.crumble(a, b, r)

    def ice_floor(self, dx0: int, dx1: int, r: int) -> None:
        a, b = self.span(dx0, dx1)
        self.w.ice_floor(a, b, r)

    def spring(self, dx: int, floor_r: int) -> None:
        self.w.spring(self.col(dx), floor_r)

    def spike_face_entry(self, r: int, dx: int) -> None:
        """Wall spike pointing back toward entry side ('<' when L->R, '>' when R->L)."""
        self.put(r, dx, "<" if self.dir_sign >= 0 else ">")

    def spike_face_exit(self, r: int, dx: int) -> None:
        """Wall spike pointing toward exit side ('>' when L->R, '<' when R->L)."""
        self.put(r, dx, ">" if self.dir_sign >= 0 else "<")

    def put(self, r: int, dx: int, ch: str) -> None:
        self.w.put(r, self.col(dx), ch)

    def slime(self, dx0: int, dx1: int, r: int) -> None:
        a, b = self.span(dx0, dx1)
        self.w.slime(a, b, r)

    def ninja(self, dx: int, r: int) -> None:
        if self.allow_ninjas:
            self.w.ninja(self.col(dx), r)

    def archer(self, dx: int, r: int, perch: int = 2) -> None:
        if self.allow_archers:
            self.w.archer(self.col(dx), r, perch=perch)

    def bat(self, dx0: int, dx1: int, r: int) -> None:
        if self.allow_bats:
            a, b = self.span(dx0, dx1)
            self.w.bat(a, b, r)

    def vbat(self, dx: int, r_top: int, r_bot: int) -> None:
        if self.allow_bats:
            self.w.vbat(self.col(dx), r_top, r_bot)

    def saw(self, dx0: int, dx1: int, r: int, speed: int = 1) -> None:
        if self.allow_haz:
            a, b = self.span(dx0, dx1)
            self.w.saw(a, b, r, speed=speed)

    def vsaw(self, dx: int, r_top: int, r_bot: int, speed: int = 1) -> None:
        if self.allow_haz:
            self.w.vsaw(self.col(dx), r_top, r_bot, speed=speed)

    def plat(self, dx0: int, dx1: int, row: int, speed: int = 1) -> None:
        a, b = self.span(dx0, dx1)
        self.w.plat(a, b, row, speed=speed)

    def vplat(self, dx: int, r_top: int, r_bot: int, speed: int = 1) -> None:
        c = self.col(dx)
        if self.dir_sign < 0:
            c -= 2
        self.w.vplat(c, r_top, r_bot, speed=speed)

    def firebar(self, dx: int, pivot_r: int) -> None:
        if self.allow_haz:
            self.w.firebar(self.col(dx), pivot_r, tame=self.tame_firebar, diff=self.diff)

    def pickup(self, kind: int, dx: int, ledge_r: int) -> None:
        self.w.pickup(kind, self.col(dx), ledge_r)

    def crystal(self, dx: int, row: int) -> None:
        self.w.crystal(self.col(dx), row)

    def clamp_r(self, r: int) -> int:
        return max(self.r_min, min(self.r_max, r))


# ---------------------------------------------------------------------------
# 16 Compound, Fair Setpieces (each works L->R and R->L, flat and tall)
# ---------------------------------------------------------------------------

def _sp_stepped_ridge(ctx: _Ctx) -> int:
    """Ascending/descending stone terraces with slime patrol + optional archer perch."""
    r = ctx.r
    n_steps = 3 if ctx.width < 22 else 4
    step_w = ctx.width // n_steps
    dx = 0
    go_up = (r > ctx.r_min + 5) and (ctx.rng.random() < 0.55 or r >= ctx.r_max - 2)
    for i in range(n_steps):
        w_i = step_w if i < n_steps - 1 else (ctx.width - dx)
        if i > 0:
            delta = ctx.rng.choice([-3, -2]) if go_up else ctx.rng.choice([2, 3])
            r = ctx.clamp_r(r + delta)
        ctx.floor(dx, dx + w_i - 1, r)
        if w_i >= 5 and i % 2 == 1:
            ctx.slime(dx + 1, dx + w_i - 2, r)
        if i == n_steps // 2 and w_i >= 5:
            ctx.archer(dx + w_i - 2, r, perch=3)
        dx += w_i
    return r


def _sp_broken_viaduct(ctx: _Ctx) -> int:
    """Elevated bridge over a chasm with 2-3 tile gaps, stone piers, and swooping bat."""
    r = ctx.r
    if r > ctx.r_max - 3 and ctx.w.flat:
        r = ctx.clamp_r(r - 3)
    # Entry pier
    ctx.floor(0, 3, r)
    dx = 4
    while dx < ctx.width - 5:
        gap = 2 if ctx.diff < 0.45 else ctx.rng.choice([2, 3])
        if ctx.w.flat and ctx.allow_spikes:
            for g in range(gap):
                ctx.put(ctx.w.rows - 1, dx + g, "^")
        dx += gap
        span = min(ctx.rng.randint(4, 6), ctx.width - dx)
        if span <= 0:
            break
        if ctx.rng.random() < 0.5:
            ctx.oneway(dx, dx + span - 1, r)
        else:
            ctx.deck(dx, dx + span - 1, r, thick=2, ch="#")
            if ctx.w.flat:
                ctx.w.wall(ctx.col(dx + span // 2), r + 2, ctx.w.rows - 1, ch="%")
        dx += span
    if dx < ctx.width:
        ctx.floor(dx, ctx.width - 1, r)
    ctx.bat(4, ctx.width - 4, r - 4)
    return r


def _sp_archer_bastion(ctx: _Ctx) -> int:
    """Two-tier fort: lower floor with saw/slime + upper one-way catwalk with archer & loot."""
    r = ctx.r
    if r - 7 < ctx.r_min:
        return _sp_stepped_ridge(ctx)
    ctx.floor(0, ctx.width - 1, r)
    mid = ctx.width // 2
    ctx.oneway(3, 8, r - 4)
    ctx.oneway(9, mid + 4, r - 7)
    ctx.oneway(mid + 5, ctx.width - 4, r - 4)
    ctx.archer(mid + 3, r - 7, perch=2)
    ctx.pickup(ctx.rng.choice((PUP_BOLT, PUP_SHIELD, PUP_DRILL)), mid - 1, r - 7)
    if ctx.allow_haz and ctx.width >= 20:
        ctx.saw(5, ctx.width - 6, r, speed=1 if ctx.diff < 0.65 else 2)
    else:
        ctx.slime(5, ctx.width - 6, r)
    return r


def _sp_cracked_breach(ctx: _Ctx) -> int:
    """Bunker with cracked-block (*) gate to shoot open, plus high one-way bypass."""
    r = ctx.r
    if r - 6 < ctx.r_min:
        return _sp_stepped_ridge(ctx)
    ctx.floor(0, ctx.width - 1, r)
    gate_dx = ctx.width // 2 - 1
    # Solid bunker wall above the gate + cracked blocks at player height
    for dr in range(4, 7):
        ctx.put(r - dr, gate_dx, "%")
        ctx.put(r - dr, gate_dx + 1, "%")
    for dr in range(1, 4):
        ctx.put(r - dr, gate_dx, "*")
        ctx.put(r - dr, gate_dx + 1, "*")
    # Optional high one-way bypass over the bunker
    ctx.oneway(gate_dx - 5, gate_dx - 2, r - 4)
    ctx.oneway(gate_dx - 1, gate_dx + 2, r - 7)
    ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_WINGS, PUP_BOLT)), gate_dx, r - 7)
    ctx.slime(2, gate_dx - 2, r)
    ctx.slime(gate_dx + 3, ctx.width - 2, r)
    return r


def _sp_firebar_crossing(ctx: _Ctx) -> int:
    """Elevated 2-3 platform crossing with a rotating firebar mounted over the gap."""
    r = ctx.r
    if r - 7 < ctx.r_min:
        return _sp_stepped_ridge(ctx)
    mid = ctx.width // 2
    ctx.floor(0, mid - 2, r)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(mid - 1, mid + 2):
            ctx.put(ctx.w.rows - 1, dx, "^")
    else:
        ctx.oneway(mid - 1, mid + 1, r + 1)
    ctx.floor(mid + 2, ctx.width - 1, r)
    ctx.firebar(mid, r - 5)
    ctx.slime(1, mid - 3, r)
    return r


def _sp_saw_catwalk(ctx: _Ctx) -> int:
    """Long lower floor patrolled by a sawblade with staggered one-way catwalks above."""
    r = ctx.r
    if r - 6 < ctx.r_min:
        return _sp_stepped_ridge(ctx)
    ctx.floor(0, ctx.width - 1, r)
    ctx.saw(4, ctx.width - 5, r, speed=1 if ctx.diff < 0.6 else 2)
    ctx.oneway(3, 8, r - 4)
    ctx.oneway(10, ctx.width - 10, r - 5)
    ctx.oneway(ctx.width - 8, ctx.width - 3, r - 4)
    ctx.bat(5, ctx.width - 5, r - 7)
    return r


def _sp_stalactite_cavern(ctx: _Ctx) -> int:
    """Underground cavern with undulating ceiling, icicles/stalactites, cracked pillar, & foes."""
    r = ctx.r
    headroom = 7
    ceil_r = r - headroom
    if ceil_r < ctx.r_min + 1:
        return _sp_stepped_ridge(ctx)
    ctx.floor(0, ctx.width - 1, r)
    cr = ceil_r
    for dx in range(ctx.width):
        if 2 <= dx <= ctx.width - 3 and ctx.rng.random() < 0.25:
            cr = max(ctx.r_min + 1, min(r - 6, cr + ctx.rng.choice((-1, 1))))
        for rr in range(ctx.r_min, cr + 1):
            ctx.put(rr, dx, "|")
        if 4 <= dx <= ctx.width - 5 and dx % 7 == 0 and r - cr >= 6:
            ctx.put(cr + 1, dx, "v")
    # Cracked pillar near center
    p_dx = ctx.width // 2
    for rr in range(cr + 1, r):
        ctx.put(rr, p_dx, "*")
    ctx.slime(2, p_dx - 2, r)
    if ctx.allow_haz:
        ctx.saw(p_dx + 2, ctx.width - 3, r, speed=1)
    else:
        ctx.slime(p_dx + 2, ctx.width - 2, r)
    return r


def _sp_rooftop_lanes(ctx: _Ctx) -> int:
    """True 2-lane split: high rooftops with powerup & archer vs lower street with saw/slimes."""
    r = ctx.r
    if r - 8 < ctx.r_min:
        return _sp_stepped_ridge(ctx)
    ctx.floor(0, ctx.width - 1, r)
    # Lower street hurdle + saw
    hurdle_dx = ctx.width // 2
    ctx.ground(hurdle_dx - 1, hurdle_dx + 1, r - 2) if ctx.w.flat else ctx.deck(hurdle_dx - 1, hurdle_dx + 1, r - 2, thick=2, ch="#")
    if ctx.allow_haz:
        ctx.saw(3, hurdle_dx - 3, r, speed=1)
    else:
        ctx.slime(2, hurdle_dx - 2, r)
    ctx.slime(hurdle_dx + 3, ctx.width - 2, r)
    # Upper rooftop route
    ctx.oneway(2, 6, r - 4)
    ctx.deck(7, ctx.width - 6, r - 7, thick=1, ch="=")
    ctx.archer(ctx.width - 8, r - 7, perch=2)
    ctx.pickup(ctx.rng.choice((PUP_WINGS, PUP_DRILL, PUP_BOLT)), ctx.width // 2, r - 7)
    return r


def _sp_floating_isles(ctx: _Ctx) -> int:
    """Open gorge with 3-4 staggered floating islands at varied heights + patrolling bat."""
    r = ctx.r
    ctx.floor(0, 2, r)
    dx = 5
    cur_r = r
    while dx < ctx.width - 5:
        w_isle = min(ctx.rng.randint(4, 6), ctx.width - dx - 2)
        if w_isle < 3:
            break
        cur_r = ctx.clamp_r(cur_r + ctx.rng.choice([-2, -1, 0, 1, 2]))
        ctx.deck(dx, dx + w_isle - 1, cur_r, thick=2, ch="=")
        if ctx.w.flat and ctx.allow_spikes:
            for g in range(dx - 2, dx):
                ctx.put(ctx.w.rows - 1, g, "^")
        dx += w_isle + 2
    end_r = ctx.clamp_r(cur_r)
    ctx.floor(max(dx, ctx.width - 4), ctx.width - 1, end_r)
    ctx.bat(4, ctx.width - 4, max(ctx.r_min + 2, min(r, end_r) - 4))
    return end_r


def _sp_spike_hurdles(ctx: _Ctx) -> int:
    """Rhythmic sequence of 2-tile spike pits between 5-6 tile solid islands."""
    r = ctx.r
    dx = 0
    while dx < ctx.width:
        isl = min(ctx.rng.randint(5, 7), ctx.width - dx)
        ctx.floor(dx, dx + isl - 1, r)
        if isl >= 5 and dx > 0 and dx + isl < ctx.width:
            ctx.slime(dx + 1, dx + isl - 2, r)
        dx += isl
        if dx + 4 <= ctx.width:
            if ctx.allow_spikes:
                ctx.put(r, dx, "^")
                ctx.put(r, dx + 1, "^")
                if not ctx.w.flat:
                    ctx.deck(dx, dx + 1, r + 1, thick=1, ch="%")
            else:
                ctx.oneway(dx, dx + 1, r)
            dx += 2
            r = ctx.clamp_r(r + ctx.rng.choice([-1, 0, 1]))
    return r


def _sp_courtyard_ambush(ctx: _Ctx) -> int:
    """Wide multi-level plaza with 3 staggered one-way tiers, cracked cache, slime & bat."""
    r = ctx.r
    if r - 8 < ctx.r_min:
        return _sp_stepped_ridge(ctx)
    ctx.floor(0, ctx.width - 1, r)
    mid = ctx.width // 2
    ctx.oneway(3, 8, r - 4)
    ctx.oneway(mid - 4, mid + 4, r - 7)
    ctx.oneway(ctx.width - 9, ctx.width - 4, r - 4)
    # Cracked cache on mid tier
    ctx.put(r - 8, mid - 2, "*")
    ctx.put(r - 8, mid + 2, "*")
    ctx.pickup(ctx.rng.choice((PUP_SHIELD, PUP_HEART, PUP_BOLT)), mid, r - 7)
    ctx.slime(4, ctx.width - 5, r)
    ctx.bat(6, ctx.width - 6, r - 5)
    return r


def _sp_switchback_gallery(ctx: _Ctx) -> int:
    """Lower deck -> stepped one-way climb -> upper bridge with archer/firebar."""
    r = ctx.r
    if r - 7 < ctx.r_min:
        return _sp_stepped_ridge(ctx)
    mid = ctx.width // 2
    ctx.floor(0, mid + 2, r)
    ctx.slime(2, mid, r)
    ctx.oneway(mid - 3, mid + 1, r - 3)
    r_hi = ctx.clamp_r(r - 6)
    ctx.floor(mid + 2, ctx.width - 1, r_hi)
    if ctx.allow_haz and ctx.rng.random() < 0.5:
        ctx.firebar(mid + (ctx.width - mid) // 2, r_hi - 4)
    else:
        ctx.archer(ctx.width - 3, r_hi, perch=2)
    return r_hi


def _sp_twin_piers(ctx: _Ctx) -> int:
    """Two tall stone piers connected by a one-way bridge with vertical bat & high pickup."""
    r = ctx.r
    if r - 5 < ctx.r_min:
        return _sp_stepped_ridge(ctx)
    ctx.floor(0, 4, r)
    mid = ctx.width // 2
    ctx.oneway(5, mid - 3, r - 2)
    ctx.floor(mid - 2, mid + 2, r - 4)
    ctx.pickup(ctx.rng.choice((PUP_BOLT, PUP_SHIELD, PUP_WINGS)), mid, r - 4)
    ctx.oneway(mid + 3, ctx.width - 5, r - 2)
    ctx.floor(ctx.width - 4, ctx.width - 1, r)
    ctx.vbat(mid, max(ctx.r_min + 1, r - 10), r - 4)
    return r


def _sp_gatehouse_gauntlet(ctx: _Ctx) -> int:
    """Archway with cracked-block door, mid-court saw/slime, and elevated exit terrace."""
    r = ctx.r
    if r - 6 < ctx.r_min:
        return _sp_stepped_ridge(ctx)
    r_exit = ctx.clamp_r(r - 2)
    ctx.floor(0, ctx.width - 6, r)
    # Archway at dx=4
    ctx.put(r - 1, 4, "*")
    ctx.put(r - 2, 4, "*")
    ctx.put(r - 3, 4, "*")
    ctx.put(r - 4, 4, "%")
    ctx.put(r - 5, 4, "%")
    if ctx.allow_haz:
        ctx.saw(7, ctx.width - 8, r, speed=1 if ctx.diff < 0.7 else 2)
    else:
        ctx.slime(7, ctx.width - 8, r)
    ctx.floor(ctx.width - 5, ctx.width - 1, r_exit)
    ctx.archer(ctx.width - 3, r_exit, perch=2)
    return r_exit


def _sp_ziggurat_keep(ctx: _Ctx) -> int:
    """Stepped pyramid climb up 2 tiers to guarded plateau and stepped descent."""
    r = ctx.r
    if r - 6 < ctx.r_min:
        return _sp_stepped_ridge(ctx)
    tread = 4
    plateau = max(6, ctx.width - tread * 4)
    dx = 0
    ctx.floor(dx, dx + tread - 1, r - 2)
    dx += tread
    ctx.floor(dx, dx + tread - 1, r - 4)
    dx += tread
    top = r - 6
    ctx.floor(dx, dx + plateau - 1, top)
    ctx.slime(dx + 1, dx + plateau - 2, top)
    ctx.archer(dx + plateau - 2, top, perch=2)
    ctx.pickup(ctx.rng.choice((PUP_SHIELD, PUP_DRILL, PUP_BOLT)), dx + plateau // 2, top)
    dx += plateau
    ctx.floor(dx, dx + tread - 1, r - 4)
    dx += tread
    if dx < ctx.width:
        ctx.floor(dx, ctx.width - 1, r - 2)
    return r - 2


def _sp_rolling_terraces(ctx: _Ctx) -> int:
    """Smoothly undulating terraces with slimes and overhead bat."""
    r = ctx.r
    dx = 0
    while dx < ctx.width:
        seg = min(ctx.rng.randint(6, 9), ctx.width - dx)
        if dx > 0:
            r = ctx.clamp_r(r + ctx.rng.choice([-2, -1, 0, 1, 2]))
        ctx.floor(dx, dx + seg - 1, r)
        if seg >= 6 and ctx.rng.random() < 0.65:
            ctx.slime(dx + 1, dx + seg - 2, r)
        dx += seg
    ctx.bat(3, ctx.width - 3, max(ctx.r_min + 2, r - 5))
    return r


def _sp_dash_chasm(ctx: _Ctx) -> int:
    """Wide 7-tile chasm requiring jump + air-dash, with safe landing & optional bat."""
    r = ctx.r
    gap = 7 if ctx.diff < 0.65 else 8
    if ctx.width < gap + 10:
        return _sp_stepped_ridge(ctx)
    takeoff_end = max(4, (ctx.width - gap) // 2)
    ctx.floor(0, takeoff_end - 1, r)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(takeoff_end, takeoff_end + gap):
            ctx.put(ctx.w.rows - 1, dx, "^")
    ctx.floor(takeoff_end + gap, ctx.width - 1, r)
    if takeoff_end + gap + 3 <= ctx.width - 2:
        ctx.slime(takeoff_end + gap + 2, ctx.width - 2, r)
    ctx.bat(takeoff_end, takeoff_end + gap, max(ctx.r_min + 2, r - 5))
    return r


def _sp_wall_jump_chimney(ctx: _Ctx) -> int:
    """Forced alternating L<->R wall-jump chimney with staggered wall spikes."""
    r = ctx.r
    r_hi = ctx.clamp_r(r - 10 if (ctx.allow_spikes and ctx.diff >= 0.35 and r - 10 >= ctx.r_min + 2) else r - 7)
    rise = r - r_hi
    if rise < 5 or ctx.width < 18:
        return _sp_stepped_ridge(ctx)
    # Floor extends inside the shaft (dx=0..6) so player jumps up onto the inner left wall
    ctx.floor(0, 6, r)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(7, 11):
            ctx.put(ctx.w.rows - 1, dx, "^")
    # Left chimney wall (dx=4) + right chimney wall (dx=10)
    if rise >= 9 and ctx.allow_spikes:
        # Staggered directional wall spikes force L -> R -> L -> R ping-pong wall-jumping!
        for rr in range(r - 6, r - 3):
            ctx.put(rr, 4, "%")
        for rr in range(r - 9, r - 6):
            ctx.spike_face_exit(rr, 4)
        for rr in range(max(ctx.r_min, r_hi - 2), r - 9):
            ctx.put(rr, 4, "%")
        ctx.floor(10, ctx.width - 1, r_hi)
        for rr in range(r_hi + 1, r - 5):
            ctx.put(rr, 10, "%")
        for rr in range(r - 5, r - 2):
            ctx.spike_face_entry(rr, 10)
    else:
        for rr in range(max(ctx.r_min, r_hi - 2), r - 3):
            ctx.put(rr, 4, "%")
        for rr in range(r_hi + 1, r + 1):
            ctx.put(rr, 10, "%")
        ctx.floor(10, ctx.width - 1, r_hi)
    ctx.slime(11, ctx.width - 2, r_hi)
    ctx.pickup(ctx.rng.choice((PUP_BOLT, PUP_SHIELD, PUP_WINGS)), ctx.width - 3, r_hi)
    return r_hi


def _sp_dash_to_wall_climb(ctx: _Ctx) -> int:
    """Jump + dash across a 6-tile gap onto a vertical wall, then wall-jump up to the high ledge."""
    r = ctx.r
    r_hi = ctx.clamp_r(r - 6)
    if r - r_hi < 5 or ctx.width < 18:
        return _sp_stepped_ridge(ctx)
    ctx.floor(0, 4, r)
    gap = 6
    wall_dx = 5 + gap
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(5, wall_dx):
            ctx.put(ctx.w.rows - 1, dx, "^")
    # Catch wall from r_hi down to r+2
    for rr in range(r_hi + 1, min(ctx.w.rows, r + 3)):
        ctx.put(rr, wall_dx, "%")
    ctx.floor(wall_dx, ctx.width - 1, r_hi)
    ctx.archer(ctx.width - 3, r_hi, perch=2)
    ctx.pickup(ctx.rng.choice((PUP_DRILL, PUP_BOMB, PUP_WINGS)), wall_dx + 3, r_hi)
    return r_hi


# ---------------------------------------------------------------------------
# 12 Super Meat Boy / Celeste Precision Setpieces (Second Half & Late Stages)
# ---------------------------------------------------------------------------

def _sp_spike_pillar_gauntlet(ctx: _Ctx) -> int:
    """SMB 2-tile narrow pillars over spike pit with alternating low spiked ceilings."""
    r = ctx.r
    if ctx.width < 18 or r - 7 < ctx.r_min:
        return _sp_broken_viaduct(ctx)
    ctx.floor(0, 2, r)
    dx = 3
    cur_r = r
    idx = 0
    while dx < ctx.width - 6:
        gap = 3 if ctx.diff < 0.75 else ctx.rng.choice([3, 4])
        if ctx.w.flat and ctx.allow_spikes:
            for g in range(gap):
                ctx.put(ctx.w.rows - 1, dx + g, "^")
        dx += gap
        if dx >= ctx.width - 4:
            break
        pw = 2 if ctx.diff >= 0.55 else 3
        pw = min(pw, ctx.width - dx - 3)
        if pw < 2:
            break
        cur_r = ctx.clamp_r(cur_r + ctx.rng.choice([-2, -1, 0, 1]))
        ctx.deck(dx, dx + pw - 1, cur_r, thick=2, ch="=")
        if ctx.w.flat:
            ctx.w.wall(ctx.col(dx), cur_r + 2, ctx.w.rows - 1, ch="%")
        # Alternating low spiked ceiling above every other pillar forces controlled short-hops!
        if ctx.allow_spikes and idx % 2 == 0 and cur_r - 5 >= ctx.r_min + 1:
            for c_off in range(pw):
                ctx.put(cur_r - 5, dx + c_off, "|")
                ctx.put(cur_r - 4, dx + c_off, "v")
        dx += pw
        idx += 1
    end_r = ctx.clamp_r(cur_r)
    ctx.floor(max(dx, ctx.width - 4), ctx.width - 1, end_r)
    if ctx.allow_ninjas and ctx.width >= 20:
        ctx.ninja(ctx.width - 2, end_r)
    else:
        ctx.bat(4, ctx.width - 4, max(ctx.r_min + 2, min(r, end_r) - 5))
    return end_r


def _sp_overhang_lip_climb(ctx: _Ctx) -> int:
    """Classic SMB overhang climb: wall-kick out past a spiked lip, then curve over the top!"""
    r = ctx.r
    r_hi = ctx.clamp_r(r - 7)
    if r - r_hi < 6 or ctx.width < 18:
        return _sp_wall_jump_chimney(ctx)
    wall_dx = 9
    ctx.floor(0, wall_dx - 1, r)
    # Catch wall from r_hi+1 down to r; spiked lip juts out 1 tile at r_hi+2!
    for rr in range(r_hi + 1, r + 1):
        ctx.put(rr, wall_dx, "%")
    if ctx.allow_spikes:
        ctx.put(r_hi + 1, wall_dx - 1, "=")
        ctx.put(r_hi + 2, wall_dx - 1, "v")
        # Opposite helper kick wall at dx=4 with clean middle section + top spike tooth
        for rr in range(r_hi, r - 3):
            ctx.put(rr, 3, "%")
        ctx.spike_face_exit(r_hi, 4)
    else:
        for rr in range(r_hi, r - 3):
            ctx.put(rr, 3, "%")
    ctx.floor(wall_dx, ctx.width - 1, r_hi)
    ctx.slime(wall_dx + 2, ctx.width - 2, r_hi)
    return r_hi


def _sp_wall_bounce_abyss(ctx: _Ctx) -> int:
    """Celeste/SMB airborne abyss: jump+dash to suspended spire -> wall-climb past wall spikes -> dash to exit!"""
    r = ctx.r
    if ctx.width < 18 or r - 7 < ctx.r_min:
        return _sp_dash_chasm(ctx)
    ctx.floor(0, 2, r)
    p1 = 8
    r_mid = ctx.clamp_r(r - 4)
    land_dx = min(ctx.width - 4, p1 + 8)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(3, land_dx):
            ctx.put(ctx.w.rows - 1, dx, "^")
    # Suspended mid-chasm wall spire (dx=p1..p1+1) with crumble cap + lower wall spike!
    for rr in range(r_mid + 1, min(ctx.w.rows - 1, r + 2)):
        ctx.put(rr, p1, "%")
        ctx.put(rr, p1 + 1, "%")
    ctx.crumble(p1, p1 + 1, r_mid)
    if ctx.allow_spikes and r_mid + 3 < ctx.w.rows - 1:
        ctx.spike_face_entry(r_mid + 3, p1 - 1)
    # Suspended ceiling spike tooth over second gap forces crisp flat air-dash!
    if ctx.allow_spikes and r_mid - 4 >= ctx.r_min + 1:
        mid_gap = (p1 + 2 + land_dx) // 2
        ctx.put(r_mid - 4, mid_gap, "|")
        ctx.put(r_mid - 3, mid_gap, "v")
    ctx.floor(land_dx, ctx.width - 1, ctx.clamp_r(r_mid + 1))
    if ctx.allow_haz and ctx.width >= 20:
        ctx.vsaw(p1 + 4, max(ctx.r_min + 1, r_mid - 4), min(ctx.w.rows - 2, r + 1), speed=1)
    return ctx.clamp_r(r_mid + 1)


def _sp_low_ceil_hyper(ctx: _Ctx) -> int:
    """Low spiked ceiling (3-4 tiles headroom) over a 7-tile chasm: demands flat Hyper-Jump / Dash!"""
    r = ctx.r
    gap = 7 if ctx.diff < 0.7 else 8
    if ctx.width < gap + 10 or r - 6 < ctx.r_min:
        return _sp_dash_chasm(ctx)
    takeoff_end = max(4, (ctx.width - gap) // 2)
    ctx.floor(0, takeoff_end - 1, r)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(takeoff_end, takeoff_end + gap):
            ctx.put(ctx.w.rows - 1, dx, "^")
    # Low solid + spiked ceiling overhanging the gap (4 tiles clear above floor = 32px)
    ceil_r = r - 5
    for dx in range(takeoff_end + 1, takeoff_end + gap - 1):
        ctx.put(ceil_r, dx, "|")
        if ctx.allow_spikes:
            ctx.put(ceil_r + 1, dx, "v")
    ctx.floor(takeoff_end + gap, ctx.width - 1, r)
    if ctx.allow_ninjas:
        ctx.ninja(ctx.width - 2, r)
    else:
        ctx.slime(takeoff_end + gap + 1, ctx.width - 2, r)
    return r


def _sp_crumble_sprint(ctx: _Ctx) -> int:
    """Celeste non-stop sprint across 2-tile Crumble ('C') stepping blocks over spikes!"""
    r = ctx.r
    if ctx.width < 18:
        return _sp_broken_viaduct(ctx)
    ctx.floor(0, 2, r)
    dx = 3
    cur_r = r
    while dx < ctx.width - 5:
        gap = 2 if ctx.diff < 0.6 else ctx.rng.choice([2, 3])
        if ctx.w.flat and ctx.allow_spikes:
            for g in range(gap):
                ctx.put(ctx.w.rows - 1, dx + g, "^")
        dx += gap
        cw = min(3 if ctx.diff < 0.55 else 2, ctx.width - dx - 3)
        if cw < 2:
            break
        cur_r = ctx.clamp_r(cur_r + ctx.rng.choice([-1, 0, 1]))
        ctx.crumble(dx, dx + cw - 1, cur_r)
        dx += cw
    end_r = ctx.clamp_r(cur_r)
    ctx.floor(max(dx, ctx.width - 3), ctx.width - 1, end_r)
    if ctx.allow_haz and ctx.width >= 20:
        ctx.saw(4, ctx.width - 5, max(ctx.r_min + 2, min(r, end_r) - 2), speed=1 if ctx.diff < 0.7 else 2)
    else:
        ctx.bat(4, ctx.width - 4, max(ctx.r_min + 2, min(r, end_r) - 5))
    return end_r


def _sp_spring_vault(ctx: _Ctx) -> int:
    """Celeste bounce spring ('S') launching up 6-7 tiles past spikes onto an upper ledge!"""
    r = ctx.r
    r_hi = ctx.clamp_r(r - 7)
    if r - r_hi < 5 or ctx.width < 18:
        return _sp_stepped_ridge(ctx)
    spr_dx = 5
    ctx.floor(0, spr_dx + 1, r)
    ctx.spring(spr_dx, r)
    # Spike pit past the spring + upper landing shelf
    land_dx = spr_dx + 5
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(spr_dx + 2, land_dx):
            ctx.put(ctx.w.rows - 1, dx, "^")
    # Mid-air side spike guard on the wall face below landing so you must spring cleanly over it
    for rr in range(r_hi + 1, min(ctx.w.rows, r + 1)):
        ctx.put(rr, land_dx, "%")
    if ctx.allow_spikes and r_hi + 3 < r:
        ctx.spike_face_entry(r_hi + 2, land_dx - 1)
        ctx.spike_face_entry(r_hi + 3, land_dx - 1)
    ctx.floor(land_dx, ctx.width - 1, r_hi)
    if ctx.allow_archers:
        ctx.archer(ctx.width - 3, r_hi, perch=2)
    else:
        ctx.slime(land_dx + 1, ctx.width - 2, r_hi)
    return r_hi


def _sp_crystal_dash_chain(ctx: _Ctx) -> int:
    """Celeste mega-chasm (9-10 tiles) with mid-air Dash Crystal: jump -> dash -> crystal -> 2nd dash!"""
    r = ctx.r
    gap = min(10 if ctx.diff >= 0.65 else 9, ctx.width - 8)
    if gap < 8 or r - 5 < ctx.r_min:
        return _sp_dash_chasm(ctx)
    t_end = max(4, (ctx.width - gap) // 2)
    ctx.floor(0, t_end - 1, r)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(t_end, t_end + gap):
            ctx.put(ctx.w.rows - 1, dx, "^")
    # Floating Dash Crystal right in the sweet spot of the first air-dash!
    ctx.crystal(t_end + gap // 2, r - 2)
    ctx.floor(t_end + gap, ctx.width - 1, r)
    if ctx.allow_haz and ctx.width >= 21:
        ctx.vsaw(t_end + gap - 1, max(ctx.r_min + 1, r - 7), min(ctx.w.rows - 2, r + 1), speed=1)
    return r


def _sp_ice_momentum_run(ctx: _Ctx) -> int:
    """Slippery Ice ('I') islands with spike trenches and momentum jumps (Stages 5 & 11!)."""
    r = ctx.r
    if ctx.width < 18:
        return _sp_spike_hurdles(ctx)
    dx = 0
    cur_r = r
    while dx < ctx.width:
        seg = min(ctx.rng.randint(5, 7), ctx.width - dx)
        ctx.ice_floor(dx, dx + seg - 1, cur_r)
        if seg >= 6 and dx > 0 and dx + seg < ctx.width:
            ctx.slime(dx + 1, dx + seg - 2, cur_r)
        dx += seg
        if dx + 5 <= ctx.width:
            gap = 3 if ctx.diff >= 0.5 else 2
            if ctx.allow_spikes:
                if ctx.w.flat:
                    for g in range(gap):
                        ctx.put(ctx.w.rows - 1, dx + g, "^")
                else:
                    for g in range(gap):
                        ctx.put(cur_r, dx + g, "^")
                        ctx.put(cur_r + 1, dx + g, "%")
            dx += gap
            cur_r = ctx.clamp_r(cur_r + ctx.rng.choice([-1, 0, 1]))
    ctx.bat(4, ctx.width - 4, max(ctx.r_min + 2, cur_r - 5))
    return cur_r


def _sp_target_switch_gate(ctx: _Ctx) -> int:
    """TowerFall x Celeste: shoot the elevated Target Gong ('G') to open the timed 'D' gate, then dash through!"""
    r = ctx.r
    if r - 7 < ctx.r_min or ctx.width < 18:
        return _sp_cracked_breach(ctx)
    ctx.floor(0, ctx.width - 1, r)
    gate_dx = ctx.width - 6
    # Solid bunker above gate + 3-tile tall 'D' timed switch gate
    for dr in range(4, 7):
        ctx.put(r - dr, gate_dx, "%")
    for dr in range(1, 4):
        ctx.put(r - dr, gate_dx, "D")
    # Elevated bullseye target gong ('G') clearly visible in front of the gate!
    tgt_dx = max(4, gate_dx - 6)
    ctx.put(r - 5, tgt_dx, "G")
    # Spike hurdle in front of the gate so you have to shoot while hopping/dashing
    if ctx.allow_spikes and gate_dx - 3 > 3:
        ctx.put(r, gate_dx - 3, "^")
        ctx.put(r, gate_dx - 2, "^")
        if not ctx.w.flat:
            ctx.put(r + 1, gate_dx - 3, "%")
            ctx.put(r + 1, gate_dx - 2, "%")
    if ctx.allow_haz:
        ctx.saw(2, max(6, gate_dx - 5), r, speed=1)
    else:
        ctx.slime(2, max(6, gate_dx - 5), r)
    return r


def _sp_vsaw_chimney(ctx: _Ctx) -> int:
    """SMB vertical wall-jump chimney patrolled by a Vertical Saw + directional wall spikes!"""
    r = ctx.r
    r_hi = ctx.clamp_r(r - 9)
    if r - r_hi < 6 or ctx.width < 18:
        return _sp_wall_jump_chimney(ctx)
    ctx.floor(0, 6, r)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(7, 11):
            ctx.put(ctx.w.rows - 1, dx, "^")
    # Left wall dx=3, right wall dx=10 (7-tile wide shaft gives room for vertical saw down the middle!)
    for rr in range(max(ctx.r_min, r_hi - 1), r - 3):
        ctx.put(rr, 3, "%")
    for rr in range(r_hi + 1, r + 1):
        ctx.put(rr, 10, "%")
    if ctx.allow_spikes:
        ctx.spike_face_exit(r - 6, 4)
        ctx.spike_face_entry(r - 4, 9)
    ctx.floor(10, ctx.width - 1, r_hi)
    ctx.vsaw(6, r_hi + 1, r - 1, speed=1)
    ctx.pickup(ctx.rng.choice((PUP_SHIELD, PUP_BOLT, PUP_WINGS)), ctx.width - 3, r_hi)
    return r_hi


def _sp_air_breach_dash(ctx: _Ctx) -> int:
    """Shoot a cracked-block ('*') curtain mid-jump over a spike chasm, then dash through the breach!"""
    r = ctx.r
    gap = 7
    if ctx.width < gap + 10 or r - 6 < ctx.r_min:
        return _sp_cracked_breach(ctx)
    t_end = max(4, (ctx.width - gap) // 2)
    ctx.floor(0, t_end - 1, r)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(t_end, t_end + gap):
            ctx.put(ctx.w.rows - 1, dx, "^")
    wall_dx = t_end + gap // 2
    for dr in range(4, 7):
        ctx.put(r - dr, wall_dx, "%")
    for dr in range(0, 4):
        ctx.put(r - dr, wall_dx, "*")
    ctx.floor(t_end + gap, ctx.width - 1, r)
    ctx.archer(ctx.width - 3, r, perch=2)
    return r


def _sp_strawberry_alcove(ctx: _Ctx) -> int:
    """Celeste risk/reward: fast lower crumble crossing + optional spiked upper Strawberry loot alcove!"""
    r = ctx.r
    if r - 8 < ctx.r_min or ctx.width < 20:
        return _sp_crumble_sprint(ctx)
    ctx.floor(0, 3, r)
    mid = ctx.width // 2
    # Lower main path: 2 crumble pads over spikes
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(4, ctx.width - 4):
            ctx.put(ctx.w.rows - 1, dx, "^")
    ctx.crumble(5, 7, r)
    ctx.crumble(mid + 1, mid + 3, r)
    ctx.floor(ctx.width - 4, ctx.width - 1, r)
    # Optional upper "Strawberry" treasure shelf reached via spring or wall-kick!
    ctx.spring(2, r)
    ctx.oneway(mid - 3, mid + 3, r - 6)
    if ctx.allow_spikes:
        ctx.put(r - 8, mid - 3, "v")
        ctx.put(r - 8, mid + 3, "v")
    ctx.pickup(ctx.rng.choice((PUP_WINGS, PUP_SHIELD, PUP_BOMB, PUP_BOLT)), mid, r - 6)
    ctx.bat(5, ctx.width - 5, r - 4)
    return r


def _sp_moving_lift_chasm(ctx: _Ctx) -> int:
    """Mario Multiverse Track Lift Chasm: wide spiked abyss crossed via 1-2 horizontal moving girders."""
    r = ctx.r
    w = ctx.width
    r_exit = max(ctx.r_min, min(ctx.r_max, r + ctx.rng.choice((-2, 0, 0))))
    ctx.floor(0, 3, r)
    ctx.floor(w - 4, w - 1, r_exit)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(4, w - 4):
            ctx.put(ctx.w.rows - 1, dx, "^")
    gap = w - 8
    mid = w // 2
    if gap >= 15:
        ctx.plat(4, mid - 1, r, speed=1)
        ctx.plat(mid + 1, w - 5, r_exit, speed=-1)
        if ctx.allow_haz and ctx.diff >= 0.30:
            ctx.vsaw(mid, max(ctx.r_min - 2, r - 6), min(ctx.w.rows - 3, r + 2), speed=1)
        else:
            ctx.crystal(mid, min(r, r_exit) - 3)
    else:
        ctx.plat(4, w - 5, min(r, r_exit), speed=1)
        if ctx.allow_haz and ctx.diff >= 0.30:
            ctx.saw(4, w - 5, max(ctx.r_min + 2, min(r, r_exit) - 1), speed=1)
        elif ctx.allow_bats:
            ctx.bat(6, w - 6, min(r, r_exit) - 4)
    if ctx.allow_archers and w >= 22:
        ctx.archer(w - 2, r_exit, perch=2)
    return r_exit


def _sp_elevator_fortress(ctx: _Ctx) -> int:
    """Mario Multiverse Vertical Elevator Lift climbing up to an elevated fortress deck."""
    r = ctx.r
    w = ctx.width
    r_hi = max(ctx.r_min, r - 6)
    ctx.floor(0, 4, r)
    # Elevator shaft (dx=5..8)
    ctx.vplat(5, r_hi, r, speed=-1)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(5, 9):
            ctx.put(ctx.w.rows - 1, dx, "^")
    # Elevated fortress deck (dx=9..w-1)
    ctx.floor(9, w - 1, r_hi)
    # Carve a crumble or crystal pit mid-rooftop if wide enough
    if w >= 24:
        p0 = 13
        p1 = min(w - 6, p0 + 4)
        for dx in range(p0, p1 + 1):
            for rr in range(r_hi, min(ctx.w.rows, r_hi + 2)):
                ctx.put(rr, dx, ".")
        ctx.crumble(p0 + 1, p1 - 1, r_hi)
        if ctx.allow_haz:
            ctx.saw(p0 - 1, p1 + 1, r_hi, speed=1)
        else:
            ctx.crystal((p0 + p1) // 2, r_hi - 3)
    if ctx.allow_archers:
        ctx.archer(w - 3, r_hi, perch=2)
    elif ctx.allow_ninjas:
        ctx.ninja(w - 4, r_hi)
    return r_hi


def _sp_onoff_archery_room(ctx: _Ctx) -> int:
    """Bowkai x Mario Multiverse ON/OFF Switch Room: shoot 'G' to open 'D' wall AND solidify 'd' bridges!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 5, r)
    # Locked State-A gate wall at dx=6 (3 tiles tall) + overhead stone frame
    for dr in (1, 2, 3):
        ctx.put(r - dr, 6, "D")
    ctx.deck(5, 7, r - 4, thick=1, ch="%")
    # Shootable bullseye switch 'G' mounted cleanly at eye/up-angle height in front of the gate
    ctx.put(r - 3, 4, "G")
    # Spiked chasm past the gate (dx=7..w-6) crossed via State-B ('d') ON/OFF blocks!
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(7, w - 5):
            ctx.put(ctx.w.rows - 1, dx, "^")
    # Place 2-3 crisp State-B ('d') platforms (total <= 12 tiles with gate, well under MAX_SW_GATES=16!)
    span = w - 12
    if span >= 11:
        b1 = 8
        b2 = 8 + span // 2
        for dc in range(3):
            ctx.put(r, b1 + dc, "d")
            ctx.put(r - 1, b2 + dc, "d")
        if ctx.allow_haz and ctx.diff >= 0.4:
            ctx.vsaw(b1 + 4, max(ctx.r_min - 2, r - 6), min(ctx.w.rows - 3, r + 1), speed=1)
    else:
        b1 = 8
        for dc in range(min(4, max(2, span - 1))):
            ctx.put(r, b1 + dc, "d")
    ctx.floor(w - 5, w - 1, r)
    if ctx.allow_archers:
        ctx.archer(w - 2, r, perch=2)
    elif ctx.allow_ninjas:
        ctx.ninja(w - 3, r)
    return r


def _sp_bumper_pinball_chasm(ctx: _Ctx) -> int:
    """Mario Multiverse Bumper Pinball: floor spring + side-mounted wall bumper 'S' + dash crystal chasm!"""
    r = ctx.r
    w = ctx.width
    r_exit = max(ctx.r_min, r - 2)
    ctx.floor(0, 3, r)
    ctx.spring(3, r)
    ctx.floor(w - 4, w - 1, r_exit)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(4, w - 4):
            ctx.put(ctx.w.rows - 1, dx, "^")
    mid = w // 2
    # Mid-chasm bumper pillar: side-mounted spring facing entry + solid cap
    for rr in range(max(ctx.r_min - 1, r - 5), min(ctx.w.rows - 1, r)):
        ctx.put(rr, mid, "%")
    ctx.put(max(ctx.r_min - 1, r - 5), mid, "=")
    ctx.put(r - 3, mid - 1, "S")  # Side bumper!
    ctx.oneway(mid - 2, mid + 2, r - 1)  # Safety recovery pad below bumper
    ctx.crystal(min(w - 6, mid + 3), r - 4)
    if ctx.allow_haz and w >= 22:
        ctx.vsaw(mid + 5, max(ctx.r_min - 2, r - 6), min(ctx.w.rows - 3, r + 1), speed=1)
    elif ctx.allow_bats:
        ctx.bat(mid + 1, w - 5, r - 4)
    return r_exit


def _sp_icicle_gauntlet(ctx: _Ctx) -> int:
    """SMM2 Falling Icicle Cavern: enclosed ceiling lined with falling 'v' icicles + spike hurdles & cracked breach."""
    r = ctx.r
    w = ctx.width
    ceil_r = max(3, r - 7)
    ctx.floor(0, w - 1, r)
    # Enclosed rocky ceiling across the cavern
    ctx.deck(3, w - 4, ceil_r, thick=2, ch="%")
    bx = w - 6 if w >= 22 else -99
    # Hang up to 5 falling icicles spaced evenly along the ceiling (keep clear of breach column)
    step = max(4, (w - 8) // 4)
    placed_ic = 0
    for dx in range(5, w - 5, step):
        if placed_ic >= 5:
            break
        if abs(dx - bx) <= 1:
            continue
        ctx.put(ceil_r + 2, dx, "v")
        placed_ic += 1
    # Floor spike hurdles (strictly offset from icicle columns so player has clean rhythm!)
    if ctx.allow_spikes:
        for dx in range(7, w - 8, 7):
            if abs(dx - bx) <= 1:
                continue
            ctx.put(r - 1, dx, "^")
    # Cracked masonry barrier near exit (2 tiles tall: blast through with Bomb/Drill/arrows or vault over!)
    if bx > 0:
        ctx.put(r - 1, bx, "*")
        ctx.put(r - 2, bx, "*")
        ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_DRILL, PUP_BOLT)), 2, r)
    if ctx.allow_bats:
        ctx.bat(6, w - 8, ceil_r + 3)
    else:
        ctx.slime(4, w - 8, r)
    return r


def _sp_split_castle(ctx: _Ctx) -> int:
    """Dual-Path Double-Decker Fortress: tense lower dungeon tunnel vs. high-speed upper crumble skyway!"""
    r = ctx.r
    w = ctx.width
    r_hi = max(ctx.r_min, r - 6)
    ctx.floor(0, 3, r)
    ctx.floor(w - 4, w - 1, r)
    # Entry launch spring to upper skyway
    ctx.spring(3, r)
    # Lower tunnel floor (dx=4..w-5 at r) with spike pits & central firebar/slime
    mid = w // 2
    ctx.floor(4, mid - 2, r)
    ctx.floor(mid + 2, w - 5, r)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(mid - 1, mid + 2):
            ctx.put(ctx.w.rows - 1, dx, "^")
    ctx.oneway(mid - 1, mid + 1, r)
    if ctx.allow_haz and ctx.diff >= 0.35:
        ctx.firebar(mid, r - 2)
    else:
        ctx.slime(5, mid - 3, r)
    # Upper Skyway (dx=5..w-6 at r_hi): crumbling roof + crystal + bonus pickup!
    ctx.deck(5, 8, r_hi, thick=1, ch="=")
    ctx.crumble(10, min(w - 9, 13), r_hi)
    if w - 9 > 15:
        ctx.deck(15, w - 6, r_hi, thick=1, ch="=")
    else:
        ctx.oneway(min(w - 8, 14), w - 6, r_hi)
    ctx.crystal(mid, r_hi - 3)
    ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_DRILL, PUP_WINGS, PUP_SHIELD)), 7, r_hi)
    if ctx.allow_haz and w >= 26:
        ctx.saw(6, w - 7, r_hi, speed=1)
    return r


def _sp_crumble_sky_run(ctx: _Ctx) -> int:
    """SMB / Mario Donut-Block Staircase: 3 staggered crumble bridges over a spiked abyss with crystal & saw!"""
    r = ctx.r
    w = ctx.width
    r_exit = max(ctx.r_min, r - 2)
    ctx.floor(0, 3, r)
    ctx.floor(w - 4, w - 1, r_exit)
    if ctx.w.flat and ctx.allow_spikes:
        for dx in range(4, w - 4):
            ctx.put(ctx.w.rows - 1, dx, "^")
    # 3 staggered 2-3 tile crumble pads across the chasm
    inner = w - 8
    step = max(4, inner // 3)
    dx = 5
    for idx in range(3):
        if dx + 1 >= w - 5:
            break
        rr = max(ctx.r_min, r - (1 if idx == 1 else (2 if idx == 2 else 0)))
        pad_w = 2 if (ctx.diff >= 0.65 and inner < 16) else 3
        ctx.crumble(dx, min(w - 6, dx + pad_w - 1), rr)
        if idx == 1:
            ctx.crystal(dx + 1, rr - 3)
        dx += step
    if ctx.allow_haz:
        if ctx.rng.random() < 0.50:
            ctx.saw(4, w - 5, max(ctx.r_min + 2, r - 1), speed=1)
        else:
            ctx.vsaw(w // 2, max(ctx.r_min - 2, r - 6), min(ctx.w.rows - 3, r + 1), speed=1)
    return r_exit


SETPIECES = {
    "stepped_ridge": _sp_stepped_ridge,
    "broken_viaduct": _sp_broken_viaduct,
    "archer_bastion": _sp_archer_bastion,
    "cracked_breach": _sp_cracked_breach,
    "firebar_crossing": _sp_firebar_crossing,
    "saw_catwalk": _sp_saw_catwalk,
    "stalactite_cavern": _sp_stalactite_cavern,
    "rooftop_lanes": _sp_rooftop_lanes,
    "floating_isles": _sp_floating_isles,
    "spike_hurdles": _sp_spike_hurdles,
    "courtyard_ambush": _sp_courtyard_ambush,
    "switchback_gallery": _sp_switchback_gallery,
    "twin_piers": _sp_twin_piers,
    "gatehouse_gauntlet": _sp_gatehouse_gauntlet,
    "ziggurat_keep": _sp_ziggurat_keep,
    "rolling_terraces": _sp_rolling_terraces,
    "dash_chasm": _sp_dash_chasm,
    "wall_jump_chimney": _sp_wall_jump_chimney,
    "dash_to_wall_climb": _sp_dash_to_wall_climb,
    # SMB / Celeste setpieces
    "spike_pillar_gauntlet": _sp_spike_pillar_gauntlet,
    "overhang_lip_climb": _sp_overhang_lip_climb,
    "wall_bounce_abyss": _sp_wall_bounce_abyss,
    "low_ceil_hyper": _sp_low_ceil_hyper,
    "crumble_sprint": _sp_crumble_sprint,
    "spring_vault": _sp_spring_vault,
    "crystal_dash_chain": _sp_crystal_dash_chain,
    "ice_momentum_run": _sp_ice_momentum_run,
    "target_switch_gate": _sp_target_switch_gate,
    "vsaw_chimney": _sp_vsaw_chimney,
    "air_breach_dash": _sp_air_breach_dash,
    "strawberry_alcove": _sp_strawberry_alcove,
    # Mario Multiverse / Wild Macro-Setpieces
    "moving_lift_chasm": _sp_moving_lift_chasm,
    "elevator_fortress": _sp_elevator_fortress,
    "onoff_archery_room": _sp_onoff_archery_room,
    "bumper_pinball_chasm": _sp_bumper_pinball_chasm,
    "icicle_gauntlet": _sp_icicle_gauntlet,
    "split_castle": _sp_split_castle,
    "crumble_sky_run": _sp_crumble_sky_run,
}

# Role mapping for fingerprint/similarity compatibility
SETPIECE_ROLES = {
    "stepped_ridge": "vertical",
    "broken_viaduct": "precision",
    "archer_bastion": "combat",
    "cracked_breach": "combat",
    "firebar_crossing": "precision",
    "saw_catwalk": "precision",
    "stalactite_cavern": "combat",
    "rooftop_lanes": "traversal",
    "floating_isles": "precision",
    "spike_hurdles": "precision",
    "courtyard_ambush": "combat",
    "switchback_gallery": "vertical",
    "twin_piers": "vertical",
    "gatehouse_gauntlet": "combat",
    "ziggurat_keep": "vertical",
    "rolling_terraces": "traversal",
    "dash_chasm": "precision",
    "wall_jump_chimney": "vertical",
    "dash_to_wall_climb": "vertical",
    "spike_pillar_gauntlet": "precision",
    "overhang_lip_climb": "vertical",
    "wall_bounce_abyss": "precision",
    "low_ceil_hyper": "precision",
    "crumble_sprint": "precision",
    "spring_vault": "vertical",
    "crystal_dash_chain": "precision",
    "ice_momentum_run": "traversal",
    "target_switch_gate": "combat",
    "vsaw_chimney": "vertical",
    "air_breach_dash": "combat",
    "strawberry_alcove": "precision",
    "moving_lift_chasm": "traversal",
    "elevator_fortress": "vertical",
    "onoff_archery_room": "combat",
    "bumper_pinball_chasm": "precision",
    "icicle_gauntlet": "combat",
    "split_castle": "traversal",
    "crumble_sky_run": "precision",
}


def _prune_hazards(hazards: list[HazardSpec], cap: int) -> list[HazardSpec]:
    """Always preserve Moving Platforms (HZ_PLAT/HZ_VPLAT) first, then spatially thin remaining hazards."""
    if len(hazards) <= cap:
        return list(hazards)
    plats = [h for h in hazards if h.kind in (HZ_PLAT, HZ_VPLAT)]
    others = [h for h in hazards if h.kind not in (HZ_PLAT, HZ_VPLAT)]
    rem = max(0, cap - len(plats))
    if rem == 0:
        return plats[:cap]
    if len(others) <= rem:
        return plats + others
    order = sorted(range(len(others)), key=lambda i: (others[i].x, others[i].y))
    keep = set()
    step = len(order) / float(rem)
    for i in range(rem):
        keep.add(order[int(i * step + step / 2)])
    return plats + [h for i, h in enumerate(others) if i in keep]


def _prune_pickups(pickups: list[PickupSpec], cap: int) -> list[PickupSpec]:
    """Keep all Dash Crystals (critical for reachability!) before other pickups."""
    if len(pickups) <= cap:
        return list(pickups)
    crystals = [p for p in pickups if p.kind == PUP_CRYSTAL]
    others = [p for p in pickups if p.kind != PUP_CRYSTAL]
    rem = max(0, cap - len(crystals))
    return (crystals[:cap] + others[:rem])[:cap]


def _prune(enemies: list[EnemySpec], cap: int) -> list[EnemySpec]:
    if len(enemies) <= cap:
        return list(enemies)
    order = sorted(range(len(enemies)), key=lambda i: enemies[i].x)
    n_drop = len(enemies) - cap
    drop = set()
    step = len(order) / n_drop
    for i in range(n_drop):
        drop.add(order[int(i * step + step / 2)])
    return [e for i, e in enumerate(enemies) if i not in drop]


# ---------------------------------------------------------------------------
# Flat Stage Pacing Grammar (v3)
# ---------------------------------------------------------------------------

FLAT_THEMES: dict[str, dict] = {
    # Stage 1: Bamboo Gauntlet — slimes only, 0 hazards, 0 archers, 0 bats
    "bamboo_grove": {
        "allow_haz": False,
        "allow_archers": False,
        "allow_bats": False,
        "allow_spikes": True,
        "tame_firebar": False,
        "allow_ninjas": False,
        "ice_theme": False,
        "pool": [
            "rolling_terraces",
            "stepped_ridge",
            "broken_viaduct",
            "courtyard_ambush",
            "spike_hurdles",
            "ziggurat_keep",
            "floating_isles",
        ],
    },
    # Stage 2: Oni Citadel — introduces archers & bats + 1st wall-jump chimney
    "citadel": {
        "allow_haz": False,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": False,
        "allow_ninjas": False,
        "ice_theme": False,
        "pool": [
            "stepped_ridge",
            "broken_viaduct",
            "archer_bastion",
            "cracked_breach",
            "rooftop_lanes",
            "wall_jump_chimney",
            "ziggurat_keep",
            "switchback_gallery",
        ],
    },
    # Stage 3: Mist Temple — introduces 1st tame rotating firebar (vx=1) + dash chasm
    "valley": {
        "allow_haz": True,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": True,
        "allow_ninjas": False,
        "ice_theme": False,
        "pool": [
            "rolling_terraces",
            "ziggurat_keep",
            "firebar_crossing",
            "dash_chasm",
            "courtyard_ambush",
            "twin_piers",
            "switchback_gallery",
            "floating_isles",
        ],
    },
    # Stage 5: Frost Temple (Z0 & Z1) — Ice Biome II: moving track lifts, side bumpers, split fortress, crumble sky runs!
    "market": {
        "allow_haz": True,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": False,
        "allow_ninjas": True,
        "ice_theme": True,
        "pool": [
            "moving_lift_chasm",
            "elevator_fortress",
            "bumper_pinball_chasm",
            "crumble_sky_run",
            "ice_momentum_run",
            "crystal_dash_chain",
            "split_castle",
            "strawberry_alcove",
        ],
    },
    "frost_outer": {
        "allow_haz": True,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": False,
        "allow_ninjas": True,
        "ice_theme": True,
        "pool": [
            "moving_lift_chasm",
            "split_castle",
            "bumper_pinball_chasm",
            "ice_momentum_run",
            "crumble_sky_run",
            "spring_vault",
            "overhang_lip_climb",
            "strawberry_alcove",
        ],
    },
    # Stage 7: Tiger Lair (Z0 & Z1, Bank 52 Hell Biome) — Falling Stalactites, Track Lifts, Split Fortresses, Bumpers!
    "lair_outer": {
        "allow_haz": True,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": False,
        "allow_ninjas": True,
        "ice_theme": False,
        "pool": [
            "icicle_gauntlet",
            "moving_lift_chasm",
            "split_castle",
            "bumper_pinball_chasm",
            "spike_pillar_gauntlet",
            "low_ceil_hyper",
            "crumble_sky_run",
            "vsaw_chimney",
        ],
    },
    "lair": {
        "allow_haz": True,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": False,
        "allow_ninjas": True,
        "ice_theme": False,
        "pool": [
            "icicle_gauntlet",
            "stalactite_cavern",
            "firebar_crossing",
            "wall_bounce_abyss",
            "cracked_breach",
            "low_ceil_hyper",
            "spike_pillar_gauntlet",
            "vsaw_chimney",
        ],
    },
    # Stage 8: Crimson Keep (Z0 & Z1, Bank 52 Hell Biome) — Sky-Fortress Lifts, Bumpers, Split Castles & Crumble Runs!
    "keep_outer": {
        "allow_haz": True,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": False,
        "allow_ninjas": True,
        "ice_theme": False,
        "pool": [
            "split_castle",
            "moving_lift_chasm",
            "crumble_sky_run",
            "bumper_pinball_chasm",
            "elevator_fortress",
            "crystal_dash_chain",
            "saw_catwalk",
            "strawberry_alcove",
        ],
    },
    "keep": {
        "allow_haz": True,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": False,
        "allow_ninjas": True,
        "ice_theme": False,
        "pool": [
            "elevator_fortress",
            "moving_lift_chasm",
            "split_castle",
            "bumper_pinball_chasm",
            "crumble_sky_run",
            "crystal_dash_chain",
            "spring_vault",
            "saw_catwalk",
        ],
    },
}


_WIDE_SETPIECES = {
    "moving_lift_chasm",
    "elevator_fortress",
    "onoff_archery_room",
    "bumper_pinball_chasm",
    "icicle_gauntlet",
    "split_castle",
    "crumble_sky_run",
}
_GATE_SETPIECES = {"target_switch_gate", "onoff_archery_room"}


def generate_flat_world_v3(
    seed: int,
    stage_idx: int,
    total_cols: int,
    boss_chamber_idx: int,
    recipe: str,
    total_stages: int = 11,
    history: list | None = None,
    max_attempts: int = 45,
    portal_exit: bool = False,
) -> GeneratedStage:
    theme_cfg = FLAT_THEMES[recipe]
    boss_col = (total_cols - 16) if portal_exit else (total_cols - 32)
    boss_row = 22 if portal_exit else (23 if boss_chamber_idx == 0 else 22)
    camp_d = campaign_difficulty(stage_idx, total_stages)
    hist_fps = [ensure_fingerprint(h) for h in history] if history else []
    last_err = ""
    best: tuple[float, GeneratedStage] | None = None

    for attempt in range(max_attempts):
        sub_seed = seed + attempt * 9973
        rng = random.Random(sub_seed)
        w = WorldV3(rng, total_cols, 26, flat=True, theme=0 if stage_idx == 0 else 1)
        _stamp_intro(w.cv, stage_idx)
        if portal_exit:
            _stamp_portal_exit(w.cv, stage_idx, boss_col, total_cols, floor_row=boss_row)
        else:
            _stamp_boss_chamber(w.cv, boss_chamber_idx, boss_col)

        c = 7
        r = 22
        limit = boss_col - 10
        counts: dict[str, int] = {}
        prev_name = ""
        pool = list(theme_cfg["pool"])

        # Force signature Multiverse / SMB / Celeste macro-rooms per stage!
        forced: list[str] = []
        if recipe == "citadel":
            forced.append("wall_jump_chimney")
        elif recipe == "valley":
            forced.extend(["firebar_crossing", "dash_chasm", "twin_piers"])
        elif recipe == "market":
            forced.extend(["elevator_fortress", "moving_lift_chasm", "bumper_pinball_chasm", "crumble_sky_run"])
        elif recipe == "frost_outer":
            forced.extend(["moving_lift_chasm", "split_castle", "bumper_pinball_chasm", "crumble_sky_run"])
        elif recipe == "lair_outer":
            forced.extend(["icicle_gauntlet", "moving_lift_chasm", "split_castle", "bumper_pinball_chasm"])
        elif recipe == "lair":
            forced.extend(["icicle_gauntlet", "stalactite_cavern", "firebar_crossing", "wall_bounce_abyss", "cracked_breach"])
        elif recipe == "keep_outer":
            forced.extend(["split_castle", "moving_lift_chasm", "crumble_sky_run", "bumper_pinball_chasm"])
        elif recipe == "keep":
            forced.extend(["elevator_fortress", "moving_lift_chasm", "split_castle", "bumper_pinball_chasm", "crumble_sky_run"])

        gate_used = False
        while limit - c >= 18:
            rem = limit - c
            # Pick next setpiece first so wide macro-rooms get generous widths (24..32 cols)!
            if forced and c >= 24:
                cand_name = forced.pop(0)
            else:
                cands = [
                    p
                    for p in pool
                    if p != prev_name
                    and (not gate_used or p not in _GATE_SETPIECES)
                    and counts.get(p, 0) < (1 if p in _GATE_SETPIECES else 2)
                ]
                if not cands:
                    cands = [p for p in pool if p != prev_name and p not in _GATE_SETPIECES] or pool
                cand_name = rng.choice(cands)
            if cand_name in _GATE_SETPIECES:
                gate_used = True

            if rem <= 30:
                sp_w = rem
            elif rem <= 42:
                sp_w = rem // 2
            elif cand_name in _WIDE_SETPIECES:
                sp_w = rng.randint(24, min(32, rem - 18))
            else:
                sp_w = rng.randint(18, min(25, rem - 18))

            progress = c / max(1, boss_col)
            local_diff = min(1.0, max(0.1, camp_d * 0.7 + progress * 0.35))
            # Keep the final approach within smooth step-down height of the boss doorway
            cur_r_min = 14 if (boss_col - (c + sp_w) <= 24) else 6
            ctx = _Ctx(
                w=w,
                rng=rng,
                c_start=c,
                width=sp_w,
                r=r,
                r_min=cur_r_min,
                r_max=22,
                dir_sign=1,
                diff=local_diff,
                allow_haz=theme_cfg["allow_haz"],
                allow_archers=theme_cfg["allow_archers"],
                allow_bats=theme_cfg["allow_bats"],
                allow_spikes=theme_cfg["allow_spikes"],
                tame_firebar=theme_cfg["tame_firebar"],
                allow_ninjas=theme_cfg.get("allow_ninjas", False),
                ice_theme=theme_cfg.get("ice_theme", False),
            )
            exit_r = SETPIECES[cand_name](ctx)
            w.note(cand_name, c, c + sp_w - 1, r, exit_r, diff=local_diff)
            counts[cand_name] = counts.get(cand_name, 0) + 1
            prev_name = cand_name
            r = exit_r
            c += sp_w

        # Smooth landing runway into the boss chamber (guarantees walkable approach at boss_row)
        while r < boss_row and c < boss_col - 4:
            r = min(boss_row, r + 4)
            step_end = min(boss_col - 4, c + 3)
            w.ground(c, step_end, r)
            c = step_end + 1
        if c < boss_col:
            w.ground(c, boss_col - 1, boss_row)
        w.clear_rect(boss_col - 3, boss_col, max(2, boss_row - 6), boss_row - 1)

        _decorate_background(w.cv, rng, stage_idx, boss_col=boss_col)
        enemies = _prune(w.enemies, MAX_ENEMIES)
        hazards = _prune_hazards(w.hazards, MAX_HAZARDS)
        pickups = _prune_pickups(w.pickups, MAX_PICKUPS)
        rows_out = ["".join(row) for row in w.cv]
        grid = TileGrid(rows_out)

        use_complex = stage_idx >= 1
        goal_c = (boss_col + 6) if portal_exit else boss_col
        val = validate_level(
            grid,
            start_col=3,
            goal_col=goal_c,
            allow_dash=use_complex,
            allow_walljump=use_complex,
            enemies=tuple(enemies),
            hazards=tuple(hazards),
            pickups=tuple(pickups),
        )
        if not val.passed:
            last_err = val.reason
            continue

        # Second-half SMB/Celeste skill-floor gate: stages 6+ must require tech!
        if stage_idx >= 6:
            tech_hops = sum(1 for e in val.path_edges if e.move_class in ("DASH", "WALLJUMP", "PRECISION"))
            if tech_hops < 2:
                last_err = f"too gentle for late stage ({tech_hops} tech hops)"
                continue

        if stage_idx >= 5:
            chks3 = _pick_three_checkpoints(grid, val, boss_col, hazards, enemies)
            if chks3 is None:
                last_err = "no checkpoint"
                continue
            chk, chk2, chk3 = chks3
        elif stage_idx >= 4:
            chks = _pick_two_checkpoints(grid, val, boss_col, hazards, enemies)
            if chks is None:
                last_err = "no checkpoint"
                continue
            chk, chk2 = chks
            chk3 = (0, 0)
        else:
            chk_one = _pick_checkpoint(grid, val, boss_col, hazards, enemies)
            if chk_one is None:
                last_err = "no checkpoint"
                continue
            chk, chk2, chk3 = chk_one, (0, 0), (0, 0)
        perr = _place_guaranteed_pickups(pickups, grid, val, boss_col, hazards, camp_d)
        if perr:
            last_err = perr
            continue
        min_en = 2 if stage_idx >= 4 else 5
        if len(enemies) < min_en or (len(enemies) + len(hazards) < 5):
            last_err = f"too few enemies/hazards ({len(enemies)}/{len(hazards)})"
            continue
        if stage_idx >= 3 and len(hazards) < 1:
            last_err = "needs hazard"
            continue
        if stage_idx >= 5 and len(pickups) < 2:
            last_err = "needs >=2 pickups"
            continue

        stage = GeneratedStage(
            seed=seed,
            used_seed=sub_seed,
            stage_idx=stage_idx,
            cols=total_cols,
            boss_col=0 if portal_exit else boss_col,
            checkpoint=chk,
            rows=rows_out,
            enemies=enemies,
            hazards=hazards,
            pickups=pickups,
            placed_chunks=w.placed,
            validation=val,
            strict_passed=True,
            archetype=f"v3:{recipe}",
            checkpoint2=chk2,
            checkpoint3=chk3,
            has_portal=portal_exit,
        )
        if not hist_fps:
            return stage
        nov = novelty(extract_fingerprint(stage), hist_fps)
        if best is None or nov > best[0]:
            best = (nov, stage)
        if nov >= 0.35 or attempt >= max_attempts - 1:
            break

    if best is not None:
        return best[1]
    raise RuntimeError(f"v3 flat failed seed={seed} stage={stage_idx} recipe={recipe}: {last_err}")


# ---------------------------------------------------------------------------
# Procedural Tall + Wide Multi-Floor Serpentine Generator (v3 SMB/Celeste)
# ---------------------------------------------------------------------------

def _connect_climb(
    w: WorldV3,
    rng: random.Random,
    c0: int,
    c1: int,
    r_bot: int,
    r_top: int,
    spiked: bool = False,
    allow_vsaw: bool = False,
) -> None:
    """Connect r_bot -> r_top inside [c0..c1].

    Early stages: alternating one-way ledges.
    Late SMB/Celeste stages (`spiked=True`): spring-launch + alternating wall-kick
    shelves trimmed with directional `<`/`>` wall spikes and optional vertical saw!
    """
    width = c1 - c0 + 1
    if spiked and width >= 6 and (r_bot - r_top) >= 10:
        # Spring starter + alternating one-way/crumble ledges trimmed with
        # directional `<`/`>` wall spikes guarding the opposite lower wall!
        w.spring(c0 + width // 2, r_bot)
        rung_w = max(3, min(4, width - 3))
        r = r_bot - 4
        i = 0
        while r > r_top + 1:
            if i % 2 == 0:
                if i % 4 == 2:
                    w.crumble(c0 + 1, c0 + 2, r)
                else:
                    w.oneway(c0, c0 + rung_w - 1, r)
                if r >= r_top + 3 and r <= r_bot - 4:
                    w.put(r, c1, "<")
            else:
                if i % 4 == 3:
                    w.crumble(c1 - 2, c1 - 1, r)
                else:
                    w.oneway(c1 - rung_w + 1, c1, r)
                if r >= r_top + 3 and r <= r_bot - 4:
                    w.put(r, c0, ">")
            r -= 3
            i += 1
        w.oneway(c0, c1, r_top)
        if allow_vsaw and width >= 7 and rng.random() < 0.55:
            w.vsaw(c0 + width // 2, r_top + 2, r_bot - 2, speed=1)
        elif rng.random() < 0.5:
            w.vbat(c0 + width // 2, r_top + 2, r_bot - 2)
        return

    rung_w = max(4, min(6, width - 2))
    r = r_bot - 3
    i = 0
    while r > r_top:
        if i % 2 == 0:
            w.oneway(c0, c0 + rung_w - 1, r)
        else:
            w.oneway(c1 - rung_w + 1, c1, r)
        r -= 3
        i += 1
    w.oneway(c0, c1, r_top)
    if rng.random() < 0.6:
        w.vbat(c0 + width // 2, r_top + 2, r_bot - 1)


def _connect_drop(
    w: WorldV3,
    c0: int,
    c1: int,
    r_top: int,
    r_bot: int,
    spiked: bool = False,
) -> None:
    """Drop chute from r_top down to r_bot; late stages add SMB spike-tooth slalom walls."""
    width = c1 - c0 + 1
    shelf_w = max(3, width // 2)
    r = r_top + 6
    i = 0
    while r <= r_bot - 5:
        if i % 2 == 0:
            w.oneway(c0, c0 + shelf_w - 1, r)
            if spiked and width >= 6:
                w.put(r - 2, c1, "<")
        else:
            w.oneway(c1 - shelf_w + 1, c1, r)
            if spiked and width >= 6:
                w.put(r - 2, c0, ">")
        r += 6 if spiked else 7
        i += 1


TALL_PLANS: dict[str, dict] = {
    "spire_approach": {
        "n_floors": 3,
        "pool": ["saw_catwalk", "moving_lift_chasm", "bumper_pinball_chasm", "crumble_sky_run", "floating_isles", "strawberry_alcove", "ice_momentum_run"],
        "plunge": False,
        "climb_label": "spire_stairs",
        "drop_label": "spire_drop",
        "ice_theme": True,
        "tall_arch": "sky_climb",
    },
    "spire_tower": {
        "n_floors": 3,
        "pool": ["saw_catwalk", "moving_lift_chasm", "bumper_pinball_chasm", "crumble_sky_run", "ice_momentum_run", "spring_vault", "strawberry_alcove"],
        "plunge": False,
        "climb_label": "spire_stairs",
        "drop_label": "spire_drop",
        "ice_theme": True,
        "tall_arch": "open_mountain",
    },
    "sky_approach": {
        "n_floors": 3,
        "pool": ["saw_catwalk", "moving_lift_chasm", "bumper_pinball_chasm", "crystal_dash_chain", "crumble_sky_run", "floating_isles", "ice_momentum_run"],
        "plunge": False,
        "climb_label": "sky_ascent",
        "drop_label": "sky_drop",
        "ice_theme": True,
        "tall_arch": "open_mountain",
    },
    "sky_shrine": {
        "n_floors": 3,
        "pool": ["icicle_gauntlet", "saw_catwalk", "split_castle", "firebar_crossing", "crumble_sky_run", "wall_bounce_abyss", "crystal_dash_chain"],
        "plunge": True,
        "climb_label": "sky_ascent",
        "drop_label": "sky_drop",
        "ice_theme": True,
        "tall_arch": "abyss_descent",
    },
    "pagoda_outer": {
        "n_floors": 3,
        "pool": ["icicle_gauntlet", "saw_catwalk", "moving_lift_chasm", "bumper_pinball_chasm", "crumble_sky_run", "spike_pillar_gauntlet", "vsaw_chimney", "low_ceil_hyper"],
        "plunge": True,
        "climb_label": "pagoda_stairs",
        "drop_label": "pagoda_drop",
        "ice_theme": False,
        "tall_arch": "abyss_descent",
    },
    "pagoda": {
        "n_floors": 4,
        "pool": ["icicle_gauntlet", "saw_catwalk", "moving_lift_chasm", "split_castle", "firebar_crossing", "spike_pillar_gauntlet", "crumble_sky_run", "bumper_pinball_chasm"],
        "plunge": False,
        "climb_label": "pagoda_stairs",
        "drop_label": "pagoda_drop",
        "ice_theme": False,
        "tall_arch": "sealed_tower",
    },
    "ember_approach": {
        "n_floors": 3,
        "pool": ["icicle_gauntlet", "saw_catwalk", "onoff_archery_room", "moving_lift_chasm", "wall_bounce_abyss", "firebar_crossing", "crumble_sky_run", "air_breach_dash"],
        "plunge": False,
        "climb_label": "cavern_chimney",
        "drop_label": "cavern_chute",
        "ice_theme": False,
        "tall_arch": "z_dip",
    },
    "depths_plunge": {
        "n_floors": 4,
        "pool": ["icicle_gauntlet", "saw_catwalk", "onoff_archery_room", "moving_lift_chasm", "firebar_crossing", "wall_bounce_abyss", "crumble_sky_run", "bumper_pinball_chasm"],
        "plunge": True,
        "climb_label": "cavern_chimney",
        "drop_label": "cavern_chute",
        "ice_theme": False,
        "tall_arch": "abyss_descent",
    },
    "winter_approach": {
        "n_floors": 3,
        "pool": ["saw_catwalk", "onoff_archery_room", "moving_lift_chasm", "bumper_pinball_chasm", "crumble_sky_run", "crystal_dash_chain", "ice_momentum_run", "strawberry_alcove"],
        "plunge": False,
        "climb_label": "palace_belfry",
        "drop_label": "palace_chute",
        "ice_theme": True,
        "tall_arch": "sky_climb",
    },
    "twin_palace": {
        "n_floors": 4,
        "pool": ["saw_catwalk", "onoff_archery_room", "moving_lift_chasm", "bumper_pinball_chasm", "crumble_sky_run", "crystal_dash_chain", "firebar_crossing", "ice_momentum_run", "wall_bounce_abyss"],
        "plunge": False,
        "climb_label": "palace_belfry",
        "drop_label": "palace_chute",
        "ice_theme": True,
        "tall_arch": "open_mountain",
    },
    "summit_approach": {
        "n_floors": 3,
        "pool": ["saw_catwalk", "onoff_archery_room", "moving_lift_chasm", "bumper_pinball_chasm", "crumble_sky_run", "crystal_dash_chain", "wall_bounce_abyss", "icicle_gauntlet"],
        "plunge": False,
        "climb_label": "summit_chimney",
        "drop_label": "summit_chute",
        "ice_theme": False,
        "tall_arch": "twin_peak",
    },
    "celeste_summit": {
        "n_floors": 4,
        "pool": ["saw_catwalk", "onoff_archery_room", "moving_lift_chasm", "bumper_pinball_chasm", "crumble_sky_run", "crystal_dash_chain", "wall_bounce_abyss", "firebar_crossing", "icicle_gauntlet"],
        "plunge": False,
        "climb_label": "summit_chimney",
        "drop_label": "summit_chute",
        "ice_theme": False,
        "tall_arch": "sealed_tower",
    },
}


def generate_tall_world_v3(
    seed: int,
    stage_idx: int,
    cols: int,
    rows: int,
    plan: str,
    total_stages: int = 11,
    need_firebar: bool = False,
    history: list | None = None,
    max_attempts: int = 28,
    portal_exit: bool = False,
    boss_chamber_idx: int = 0,
) -> GeneratedStage:
    assert (
        (cols <= 64 and rows <= 96)
        or (cols <= 96 and rows <= 68)
        or (cols <= 128 and rows <= 52)
    ), f"tall/wide stage cap is 96x64, 68x96, or 52x128, got {rows}x{cols}"
    cfg = TALL_PLANS[plan]
    camp_d = campaign_difficulty(stage_idx, total_stages)
    if portal_exit:
        arena_c0, boss_col, goal_col = cols - 14, cols - 13, cols - 7
    else:
        arena_c0, boss_col, goal_col = cols - 32, cols - 32, cols - 28
    hist_fps = [ensure_fingerprint(h) for h in history] if history else []
    last_err = ""
    best: tuple[float, GeneratedStage] | None = None
    spiked_tall = stage_idx >= 5
    ice_theme = cfg.get("ice_theme", False)
    tall_arch = cfg.get("tall_arch", "z_dip" if (rows <= 52 and cols > 64) else "sealed_tower")

    for attempt in range(max_attempts):
        sub_seed = seed + attempt * 9973
        rng = random.Random(sub_seed)
        if tall_arch == "abyss_descent":
            start_r = 12
        elif tall_arch == "open_mountain":
            start_r = rows - 10
        else:
            start_r = rows - 26
        w = WorldV3(rng, cols, rows, flat=False, theme=1)
        _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=start_r)

        n_floors = cfg["n_floors"]
        pool = list(cfg["pool"])

        usable_top = 12
        usable_bot = (rows - 10) if portal_exit else (rows - 5)
        shaft_w = 6
        chute_w = 6
        div_c = arena_c0 - chute_w - 2  # Solid vertical wall sealing boss drop chute (when used)
        prev_sp = ""
        sw_used = False

        def _place_span(
            c_from: int, c_to: int, start_row: int, direction: int, fi_norm: float,
            r_max_cap: int | None = None,
            r_min_cap: int | None = None,
        ) -> int:
            nonlocal prev_sp, sw_used
            hor_len = abs(c_to - c_from) + 1
            if hor_len < 36:
                seg_widths = [hor_len]
            else:
                n_segs = max(2, hor_len // 24)
                base_w = hor_len // n_segs
                seg_widths = [base_w] * (n_segs - 1) + [hor_len - base_w * (n_segs - 1)]
            cur_c = c_from
            cur_r = start_row
            for si, sw in enumerate(seg_widths):
                if sw < 14:
                    w.run_floor(cur_c, c_to, cur_r)
                    break
                cands = [
                    p for p in pool
                    if p != prev_sp and (not sw_used or p not in _GATE_SETPIECES)
                ]
                sp_name = rng.choice(cands or pool)
                if need_firebar and fi_norm >= 0.3 and si == 0 and "firebar_crossing" in pool and not any(h.kind == HZ_FIREBAR for h in w.hazards):
                    sp_name = "firebar_crossing"
                if sp_name in _GATE_SETPIECES:
                    sw_used = True
                prev_sp = sp_name
                rmin = max(4, cur_r - 8)
                if r_min_cap is not None:
                    rmin = max(rmin, r_min_cap)
                rmax = min(rows - 4, cur_r + 3)
                if r_max_cap is not None:
                    rmax = min(rmax, r_max_cap)
                ctx = _Ctx(
                    w=w,
                    rng=rng,
                    c_start=cur_c,
                    width=sw,
                    r=cur_r,
                    r_min=rmin,
                    r_max=rmax,
                    dir_sign=direction,
                    diff=min(1.0, camp_d * 0.75 + 0.25 * fi_norm),
                    allow_haz=True,
                    allow_archers=True,
                    allow_bats=True,
                    allow_spikes=spiked_tall,
                    tame_firebar=False,
                    allow_ninjas=(stage_idx >= 4),
                    ice_theme=ice_theme,
                )
                cur_r = SETPIECES[sp_name](ctx)
                w.note(sp_name, cur_c, cur_c + direction * (sw - 1), cur_r, cur_r, diff=ctx.diff)
                cur_c += direction * sw
            return cur_r

        # Bridge intro col 6 -> col 8
        w.run_floor(7, 8, start_r)

        if tall_arch == "open_mountain":
            # Pure Celeste Open-Air Mountain Ascent (ZERO grey shafts!):
            # Bottom-left start -> Mid Elevator/Spring Ascent -> High Floating Archipelago -> Cloud Cascade to Arena!
            r_mid = max(usable_top + 8, rows // 2 - 2)
            mid_c = max(32, (8 + arena_c0) // 2 - 6)
            # Tier 0: Foothills (L->R, 8 .. mid_c - 6 at start_r)
            r0 = _place_span(8, mid_c - 6, start_r, +1, 0.15, r_min_cap=r_mid + 6)
            # Open-Air Vertical Elevator Lift + Spring Stepping Stones (mid_c - 5 .. mid_c + 1): r0 -> r_mid
            w.run_floor(mid_c - 6, mid_c - 4, r0)
            w.vplat(mid_c - 3, r_mid, r0, speed=-1)
            # Backup side cloud steps beside elevator so speedrunners can wall-kick/spring-climb too!
            step_r = r0 - 5
            si = 0
            while step_r > r_mid + 2:
                sc = (mid_c + 1) if (si % 2 == 0) else (mid_c - 5)
                w.oneway(sc, sc + 2, step_r)
                if si == 0:
                    w.spring(sc + 1, step_r)
                step_r -= 6
                si += 1
            w.note(cfg["climb_label"], mid_c - 5, mid_c + 2, r0, r_mid)

            # Tier 1: High Floating Mountain Ridge (L->R, mid_c + 2 .. arena_c0 - 11 at r_mid)
            w.run_floor(mid_c, mid_c + 2, r_mid)
            r1 = _place_span(mid_c + 3, arena_c0 - 11, r_mid, +1, 0.65, r_max_cap=r_mid + 5)

            # Open-Air Cloud Cascade down into Arena doorway (ZERO inner vertical wall!)
            c_cur = arena_c0 - 10
            r_cur = r1
            w.deck(c_cur - 1, c_cur + 1, r_cur, thick=1, ch="=")
            w.crystal(c_cur + 3, max(4, r_cur - 2))
            w.bat(mid_c + 2, arena_c0 - 12, max(4, r_mid - 4))
            if stage_idx >= 3:
                w.saw(mid_c + 6, min(arena_c0 - 14, mid_c + 24), max(6, r_mid - 1), speed=1)
                w.vsaw(mid_c + 3, max(4, r_mid - 6), min(rows - 4, r_mid + 3), speed=1)
            while r_cur < usable_bot - 5:
                r_cur = min(usable_bot - 3, r_cur + 7)
                c_pad = min(arena_c0 - 4, c_cur + 2)
                w.oneway(c_pad, c_pad + 2, r_cur)
                c_cur = c_pad
            w.note(cfg["drop_label"], arena_c0 - 10, arena_c0 - 2, r1, usable_bot)

        elif tall_arch == "abyss_descent":
            # Top-to-Bottom 3-Tier Sealed Subterranean Labyrinth Descent (start_r=12 -> bottom!)
            east_c1 = arena_c0 - 2
            east_c0 = east_c1 - shaft_w + 1
            r_mid = 29 if rows <= 52 else 34
            r_low = (rows - 9) if portal_exit else (rows - 6)

            # Tier 0 (Top, r=12, L->R: 8 .. east_c0 - 1)
            r0 = _place_span(8, east_c0 - 1, start_r, +1, 0.15, r_max_cap=start_r + 3)
            # East Sealed Drop Chute (east_c0 .. east_c1): r0 -> r_mid
            w.deck(8, east_c0 - 1, r_mid - 9, thick=1, ch="%")  # Solid rock ceiling sealing Tier 1!
            _connect_drop(w, east_c0, east_c1, r0, r_mid, spiked=True)
            w.note(cfg["drop_label"], east_c0, east_c1, r0, r_mid)
            w.run_floor(east_c0 - 1, east_c1, r_mid)

            # Tier 1 (Mid, r=r_mid, R->L: east_c0 - 2 .. 8 + shaft_w)
            w_c0, w_c1 = 8, 8 + shaft_w - 1
            r1 = _place_span(east_c0 - 2, w_c1 + 1, r_mid, -1, 0.50, r_min_cap=r_mid - 3, r_max_cap=r_mid + 2)
            # West Sealed Drop Chute (w_c0 .. w_c1): r1 -> r_low
            w.deck(w_c1 + 1, east_c1, r_low - 9, thick=1, ch="%")  # Solid rock ceiling sealing Tier 2!
            w.wall(7, r1, r_low, ch="|")
            _connect_drop(w, w_c0, w_c1, r1, r_low, spiked=True)
            w.note(cfg["drop_label"], w_c0, w_c1, r1, r_low)
            w.run_floor(w_c0, w_c1 + 2, r_low)

            # Tier 2 (Deep Cavern Sprint, r=r_low, L->R: w_c1 + 3 .. arena_c0 - 4) straight into Portal/Boss!
            r2 = _place_span(w_c1 + 3, arena_c0 - 4, r_low, +1, 0.85, r_min_cap=r_low - 3, r_max_cap=r_low + 1)
            if stage_idx >= 4:
                w.saw(w_c1 + 8, min(arena_c0 - 8, w_c1 + 26), max(8, r_low - 1), speed=1)
            w.run_floor(arena_c0 - 4, arena_c0 - 2, r2)
            if r2 > usable_bot + 2:
                w.oneway(arena_c0 - 4, arena_c0 - 2, (r2 + usable_bot) // 2)

        elif tall_arch == "sky_climb":
            # 128x52 Sky-Climb: Early West Ascent -> High-Altitude 2.5-Screen Skyway -> Deep East Plunge!
            w_c0 = 24
            w_c1 = w_c0 + shaft_w - 1
            w_wall = w_c1 + 1
            r0 = _place_span(8, w_c0 - 1, start_r, +1, 0.15)
            w.deck(w_c0, w_c1, r0, thick=2, ch="=")
            w.wall(w_wall, usable_top + 1, rows - 1, ch="|")
            _connect_climb(
                w, rng, w_c0, w_c1, r0, usable_top,
                spiked=spiked_tall, allow_vsaw=(stage_idx >= 4),
            )
            w.note(cfg["climb_label"], w_c0, w_c1, r0, usable_top)
            w.deck(w_c1, w_wall + 1, usable_top, thick=1, ch="=")
            w.run_floor(w_wall + 1, w_wall + 2, usable_top)

            r_sky = _place_span(
                w_wall + 3, div_c - 1, usable_top, +1, 0.55,
                r_max_cap=usable_top + 7,
            )
            w.wall(div_c, r_sky + 1, rows - 1, ch="|")
            w.deck(div_c - 1, div_c + 1, r_sky, thick=1, ch="=")
            ch_c0, ch_c1 = div_c + 1, arena_c0 - 2
            _connect_drop(w, ch_c0, ch_c1, r_sky, usable_bot, spiked=(stage_idx >= 6))
            w.note(cfg["drop_label"], ch_c0, ch_c1, r_sky, usable_bot)

        elif tall_arch == "twin_peak":
            # 128x52 Twin-Peak: West Climb -> High Central Sky Bridge -> Deep Mid-Canyon Plunge -> Low Valley Sprint!
            w_c0 = 24
            w_c1 = w_c0 + shaft_w - 1
            w_wall = w_c1 + 1
            peak_r = usable_top + 2
            r0 = _place_span(8, w_c0 - 1, start_r, +1, 0.12)
            w.deck(w_c0, w_c1, r0, thick=2, ch="=")
            w.wall(w_wall, peak_r + 1, rows - 1, ch="|")
            _connect_climb(
                w, rng, w_c0, w_c1, r0, peak_r,
                spiked=spiked_tall, allow_vsaw=(stage_idx >= 4),
            )
            w.note(cfg["climb_label"], w_c0, w_c1, r0, peak_r)
            w.deck(w_c1, w_wall + 1, peak_r, thick=1, ch="=")
            w.run_floor(w_wall + 1, w_wall + 2, peak_r)

            mid_drop_c0 = 62
            mid_drop_c1 = mid_drop_c0 + shaft_w - 1
            r1 = _place_span(
                w_wall + 3, mid_drop_c0 - 1, peak_r, +1, 0.42,
                r_max_cap=peak_r + 6,
            )
            r_low = rows - 7
            w.wall(mid_drop_c1 + 1, min(r1, r_low), r_low - 6, ch="|")
            _connect_drop(w, mid_drop_c0, mid_drop_c1, r1, r_low, spiked=(stage_idx >= 6))
            w.note(cfg["drop_label"], mid_drop_c0, mid_drop_c1, r1, r_low)
            w.run_floor(mid_drop_c0, mid_drop_c1 + 2, r_low)

            r2 = _place_span(mid_drop_c1 + 3, div_c - 1, r_low, +1, 0.78)
            w.run_floor(div_c - 1, div_c + 1, r2)
            if r2 > usable_bot:
                w.oneway(div_c, div_c + 2, (r2 + usable_bot) // 2)
            else:
                w.oneway(div_c, div_c + 2, usable_bot)

        elif tall_arch == "z_dip":
            # 128x52 Z-Route + Mega-Climb (4x2.2 screens, 100% shortcut-proof!)
            mid_c = max(36, (8 + div_c) // 2)
            r0 = _place_span(8, mid_c - shaft_w, start_r, +1, 0.15)
            r_low = rows - 7
            w.wall(mid_c + 1, min(r0, r_low), r_low - 6, ch="|")
            _connect_drop(w, mid_c - shaft_w + 1, mid_c, r0, r_low, spiked=(stage_idx >= 6))
            w.note(cfg["drop_label"], mid_c - shaft_w + 1, mid_c, r0, r_low)
            w.run_floor(mid_c - shaft_w + 1, mid_c + 2, r_low)

            r1 = _place_span(mid_c + 3, div_c - shaft_w - 1, r_low, +1, 0.55)
            w.deck(div_c - shaft_w, div_c - 1, r1, thick=2, ch="=")
            w.wall(div_c, usable_top + 1, rows - 1, ch="|")
            _connect_climb(
                w, rng, div_c - shaft_w, div_c - 1, r1, usable_top,
                spiked=spiked_tall, allow_vsaw=(stage_idx >= 4),
            )
            w.note(cfg["climb_label"], div_c - shaft_w, div_c - 1, r1, usable_top)

            w.deck(div_c - 1, div_c + 1, usable_top, thick=1, ch="=")
            ch_c0, ch_c1 = div_c + 1, arena_c0 - 2
            _connect_drop(w, ch_c0, ch_c1, usable_top, usable_bot, spiked=(stage_idx >= 6))
            w.note(cfg["drop_label"], ch_c0, ch_c1, usable_top, usable_bot)

        else:
            # 96x68 (or 64x80+) TRUE SEALED 3-Floor Full-Width Fortress (ZERO floor skipping!)
            r_mid = max(usable_top + 15, (start_r + usable_top) // 2)
            # Floor 0 (r=start_r, L->R: 8 .. div_c - shaft_w - 1)
            r0 = _place_span(8, div_c - shaft_w - 1, start_r, +1, 0.15, r_min_cap=r_mid + 6)
            # Solid ceiling slab sealing Floor 0 from Floor 1 (prevents skipping Floor 1!)
            w.deck(8, div_c - shaft_w - 1, r_mid + 3, thick=2, ch="%")
            # East Climb 1 (div_c - shaft_w .. div_c - 1): r0 -> r_mid (Vertical Elevator Lift + Spiked Wall!)
            w.deck(div_c - shaft_w, div_c - 1, r0, thick=2, ch="=")
            w.wall(div_c, usable_top + 1, rows - 1, ch="|")
            w.vplat(div_c - shaft_w + 1, r_mid, r0, speed=-1)
            _connect_climb(
                w, rng, div_c - shaft_w, div_c - 1, r0, r_mid,
                spiked=spiked_tall, allow_vsaw=False,
            )
            w.note(cfg["climb_label"], div_c - shaft_w, div_c - 1, r0, r_mid)

            # Floor 1 (r=r_mid, R->L: div_c - shaft_w - 1 .. 8 + shaft_w)
            w.oneway(div_c - shaft_w, div_c - 1, r_mid)
            r1 = _place_span(div_c - shaft_w - 1, 8 + shaft_w, r_mid, -1, 0.48, r_min_cap=usable_top + 6, r_max_cap=r_mid + 1)
            # Solid ceiling slab sealing Floor 1 from Floor 2 (prevents skipping West Climb!)
            w.deck(8 + shaft_w, div_c - 1, usable_top + 3, thick=2, ch="%")
            # West Climb 2 (8 .. 8 + shaft_w - 1): r1 -> usable_top
            w.deck(8, 8 + shaft_w - 1, r1, thick=2, ch="=")
            w.wall(7, usable_top, r1, ch="|")
            _connect_climb(
                w, rng, 8, 8 + shaft_w - 1, r1, usable_top,
                spiked=spiked_tall, allow_vsaw=(stage_idx >= 6),
            )
            w.note(cfg["climb_label"], 8, 8 + shaft_w - 1, r1, usable_top)

            # Floor 2 (r=usable_top, L->R across top: 8 + shaft_w .. div_c - 1)
            w.oneway(8, 8 + shaft_w, usable_top)
            r2 = _place_span(8 + shaft_w, div_c - 1, usable_top, +1, 0.82, r_max_cap=usable_top + 1)
            r_drop_top = min(r2, usable_top + 2)
            w.deck(div_c - 1, div_c + 1, r_drop_top, thick=1, ch="=")
            ch_c0, ch_c1 = div_c + 1, arena_c0 - 2
            _connect_drop(w, ch_c0, ch_c1, r_drop_top, usable_bot, spiked=(stage_idx >= 6))
            w.note(cfg["drop_label"], ch_c0, ch_c1, r_drop_top, usable_bot)

        # Seal boss arena wall, stamp arena, then carve guaranteed clean floor + doorway at usable_bot!
        w.wall(arena_c0 - 1, 1, rows - 1, ch="|")
        arena_floor = _stamp_mixed_arena(
            w.cv, usable_bot, arena_c0, cols, rows,
            portal=portal_exit, boss_chamber_idx=boss_chamber_idx,
        )
        if tall_arch == "abyss_descent":
            w.run_floor(arena_c0 - 4, arena_c0 + 2, arena_floor)
        else:
            w.run_floor(div_c + 1, arena_c0 + 2, arena_floor)
        w.clear_rect(arena_c0 - 1, arena_c0 + 1, max(1, arena_floor - 6), arena_floor - 1)

        enemies = _prune(w.enemies, MAX_ENEMIES)
        hazards = _prune_hazards(w.hazards, MAX_HAZARDS)
        pickups = _prune_pickups(w.pickups, MAX_PICKUPS)
        rows_out = ["".join(r) for r in w.cv]
        grid = TileGrid(rows_out)

        val = validate_level(
            grid,
            start_col=3,
            goal_col=goal_col,
            allow_dash=True,
            allow_walljump=True,
            enemies=tuple(enemies),
            hazards=tuple(hazards),
            pickups=tuple(pickups),
        )
        if not val.passed:
            last_err = val.reason
            continue
        if stage_idx >= 5:
            chks3 = _pick_three_checkpoints(grid, val, goal_col, hazards, enemies)
            if chks3 is None:
                last_err = "no checkpoint"
                continue
            chk, chk2, chk3 = chks3
        elif stage_idx >= 4:
            chks = _pick_two_checkpoints(grid, val, goal_col, hazards, enemies)
            if chks is None:
                last_err = "no checkpoint"
                continue
            chk, chk2 = chks
            chk3 = (0, 0)
        else:
            chk_one = _pick_checkpoint(grid, val, goal_col, hazards, enemies)
            if chk_one is None:
                last_err = "no checkpoint"
                continue
            chk, chk2, chk3 = chk_one, (0, 0), (0, 0)
        perr = _place_guaranteed_pickups(pickups, grid, val, goal_col, hazards, camp_d)
        if perr:
            last_err = perr
            continue
        min_en = 1 if stage_idx >= 4 else 4
        if len(enemies) < min_en or (len(enemies) + len(hazards) < 3):
            last_err = f"too few enemies/hazards ({len(enemies)}/{len(hazards)})"
            continue
        if stage_idx >= 3 and len(hazards) < 1:
            last_err = "needs hazard"
            continue
        if stage_idx >= 5 and len(pickups) < 2:
            last_err = "needs >=2 pickups"
            continue
        if need_firebar and not any(h.kind == HZ_FIREBAR for h in hazards):
            last_err = "needs firebar"
            continue

        stage = GeneratedStage(
            seed=seed,
            used_seed=sub_seed,
            stage_idx=stage_idx,
            cols=cols,
            boss_col=0 if portal_exit else boss_col,
            checkpoint=chk,
            rows=rows_out,
            enemies=enemies,
            hazards=hazards,
            pickups=pickups,
            placed_chunks=w.placed,
            validation=val,
            strict_passed=True,
            archetype=f"v3tall:{plan}",
            checkpoint2=chk2,
            checkpoint3=chk3,
            has_portal=portal_exit,
        )
        if not hist_fps:
            return stage
        nov = novelty(extract_fingerprint(stage), hist_fps)
        if best is None or nov > best[0]:
            best = (nov, stage)
        if nov >= 0.35 or attempt >= max_attempts - 1:
            break

    if best is not None:
        return best[1]
    raise RuntimeError(f"v3 tall failed seed={seed} stage={stage_idx} plan={plan}: {last_err}")


generate_flat_world = generate_flat_world_v3
generate_tall_world = generate_tall_world_v3
