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
    EN_SLIME,
    HZ_FIREBAR,
    HZ_SAW,
    PUP_BOLT,
    PUP_BOMB,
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
        ceil_ch = "=" if (flat and theme == 0) else "|"
        for c in range(cols):
            self.cv[0][c] = ceil_ch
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

    def col(self, dx: int) -> int:
        return self.c_start + dx if self.dir_sign >= 0 else self.c_start - dx

    def span(self, dx0: int, dx1: int) -> tuple[int, int]:
        a, b = self.col(dx0), self.col(dx1)
        return (min(a, b), max(a, b))

    def floor(self, dx0: int, dx1: int, r: int, ch: str = "#") -> None:
        a, b = self.span(dx0, dx1)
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

    def put(self, r: int, dx: int, ch: str) -> None:
        self.w.put(r, self.col(dx), ch)

    def slime(self, dx0: int, dx1: int, r: int) -> None:
        a, b = self.span(dx0, dx1)
        self.w.slime(a, b, r)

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

    def firebar(self, dx: int, pivot_r: int) -> None:
        if self.allow_haz:
            self.w.firebar(self.col(dx), pivot_r, tame=self.tame_firebar, diff=self.diff)

    def pickup(self, kind: int, dx: int, ledge_r: int) -> None:
        self.w.pickup(kind, self.col(dx), ledge_r)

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
    ctx.slime(takeoff_end + gap + 1, ctx.width - 2, r)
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
        # Staggered spikes force L -> R -> L -> R ping-pong wall-jumping!
        for rr in range(r - 6, r - 3):
            ctx.put(rr, 4, "%")
        for rr in range(r - 9, r - 6):
            ctx.put(rr, 4, "^")
        for rr in range(max(ctx.r_min, r_hi - 2), r - 9):
            ctx.put(rr, 4, "%")
        ctx.floor(10, ctx.width - 1, r_hi)
        for rr in range(r_hi + 1, r - 5):
            ctx.put(rr, 10, "%")
        for rr in range(r - 5, r - 2):
            ctx.put(rr, 10, "^")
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
}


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
    # Stage 5: Ashen Market — sawblades, rooftop lanes, cracked-block gates, dash-to-wall-climb
    "market": {
        "allow_haz": True,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": False,
        "pool": [
            "rooftop_lanes",
            "saw_catwalk",
            "cracked_breach",
            "archer_bastion",
            "dash_to_wall_climb",
            "gatehouse_gauntlet",
            "spike_hurdles",
        ],
    },
    # Stage 7: Tiger Lair — underground caverns, firebars, saws, dash chasm
    "lair": {
        "allow_haz": True,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": False,
        "pool": [
            "stalactite_cavern",
            "firebar_crossing",
            "cracked_breach",
            "saw_catwalk",
            "dash_chasm",
            "wall_jump_chimney",
            "gatehouse_gauntlet",
        ],
    },
    # Stage 8: Crimson Keep — full arsenal: dual hazards, dash-to-wall-climb, wall-jump chimney
    "keep": {
        "allow_haz": True,
        "allow_archers": True,
        "allow_bats": True,
        "allow_spikes": True,
        "tame_firebar": False,
        "pool": [
            "archer_bastion",
            "firebar_crossing",
            "saw_catwalk",
            "rooftop_lanes",
            "dash_to_wall_climb",
            "wall_jump_chimney",
            "dash_chasm",
            "switchback_gallery",
        ],
    },
}


def generate_flat_world_v3(
    seed: int,
    stage_idx: int,
    total_cols: int,
    boss_chamber_idx: int,
    recipe: str,
    total_stages: int = 11,
    history: list | None = None,
    max_attempts: int = 40,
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

        # Force signature hazard/movement setpieces per stage
        forced: list[str] = []
        if recipe == "citadel":
            forced.append("wall_jump_chimney")
        elif recipe == "valley":
            forced.extend(["firebar_crossing", "dash_chasm", "twin_piers"])
        elif recipe == "lair":
            forced.extend(["stalactite_cavern", "firebar_crossing", "dash_chasm"])
        elif recipe == "keep":
            forced.extend(["firebar_crossing", "dash_to_wall_climb", "saw_catwalk"])
        elif recipe == "market":
            forced.extend(["saw_catwalk", "dash_to_wall_climb", "rooftop_lanes"])

        while limit - c >= 18:
            rem = limit - c
            if rem <= 28:
                sp_w = rem
            elif rem <= 36:
                sp_w = rem // 2
            else:
                sp_w = rng.randint(18, min(26, rem - 18))

            # Pick next setpiece (no consecutive repeats, cap repeats <= 2)
            if forced and c >= 30:
                cand_name = forced.pop(0)
            else:
                cands = [
                    p
                    for p in pool
                    if p != prev_name and counts.get(p, 0) < 2
                ]
                if not cands:
                    cands = [p for p in pool if p != prev_name] or pool
                cand_name = rng.choice(cands)

            progress = c / max(1, boss_col)
            local_diff = min(1.0, max(0.1, camp_d * 0.7 + progress * 0.35))
            ctx = _Ctx(
                w=w,
                rng=rng,
                c_start=c,
                width=sp_w,
                r=r,
                r_min=6,
                r_max=22,
                dir_sign=1,
                diff=local_diff,
                allow_haz=theme_cfg["allow_haz"],
                allow_archers=theme_cfg["allow_archers"],
                allow_bats=theme_cfg["allow_bats"],
                allow_spikes=theme_cfg["allow_spikes"],
                tame_firebar=theme_cfg["tame_firebar"],
            )
            exit_r = SETPIECES[cand_name](ctx)
            w.note(cand_name, c, c + sp_w - 1, r, exit_r, diff=local_diff)
            counts[cand_name] = counts.get(cand_name, 0) + 1
            prev_name = cand_name
            r = exit_r
            c += sp_w

        # Smooth landing runway into the boss chamber
        while r < boss_row and c < boss_col - 5:
            r = min(boss_row, r + 3)
            w.ground(c, c + 4, r)
            c += 5
        if r > boss_row:
            r = boss_row
        if c < boss_col:
            w.ground(c, boss_col - 1, boss_row)

        _decorate_background(w.cv, rng, stage_idx, boss_col=boss_col)
        enemies = _prune(w.enemies, MAX_ENEMIES)
        hazards = w.hazards[:MAX_HAZARDS]
        pickups = w.pickups[:MAX_PICKUPS]
        rows_out = ["".join(row) for row in w.cv]
        grid = TileGrid(rows_out)

        # Stage 0 stays pure run+jump; stages 1+ unlock dash & spiked/spike-free wall-jumps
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
        )
        if not val.passed:
            last_err = val.reason
            continue
        if stage_idx >= 4:
            chks = _pick_two_checkpoints(grid, val, boss_col, hazards, enemies)
            if chks is None:
                last_err = "no checkpoint"
                continue
            chk, chk2 = chks
        else:
            chk_one = _pick_checkpoint(grid, val, boss_col, hazards, enemies)
            if chk_one is None:
                last_err = "no checkpoint"
                continue
            chk, chk2 = chk_one, (0, 0)
        perr = _place_guaranteed_pickups(pickups, grid, val, boss_col, hazards, camp_d)
        if perr:
            last_err = perr
            continue
        if len(enemies) < 5:
            last_err = "too few enemies"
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
# Procedural Tall Multi-Floor Serpentine Generator (v3)
# ---------------------------------------------------------------------------

def _connect_climb(w: WorldV3, rng: random.Random, c0: int, c1: int, r_bot: int, r_top: int) -> None:
    """Connect r_bot -> r_top inside [c0..c1] using alternating one-way ledges (no wall-jump needed)."""
    width = c1 - c0 + 1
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


def _connect_drop(w: WorldV3, c0: int, c1: int, r_top: int, r_bot: int) -> None:
    """Safe multi-ledge drop chute from r_top down to r_bot (no spikes, no blind drops)."""
    width = c1 - c0 + 1
    shelf_w = max(4, width // 2)
    r = r_top + 7
    i = 0
    while r <= r_bot - 4:
        if i % 2 == 0:
            w.oneway(c0, c0 + shelf_w - 1, r)
        else:
            w.oneway(c1 - shelf_w + 1, c1, r)
        r += 7
        i += 1


TALL_PLANS: dict[str, dict] = {
    "spire_tower": {
        "n_floors": 3,
        "pool": ["stepped_ridge", "saw_catwalk", "wall_jump_chimney", "ziggurat_keep"],
        "plunge": False,
        "climb_label": "spire_stairs",
        "drop_label": "spire_drop",
    },
    "sky_shrine": {
        "n_floors": 4,
        "pool": ["broken_viaduct", "floating_isles", "firebar_crossing", "courtyard_ambush"],
        "plunge": False,
        "climb_label": "sky_ascent",
        "drop_label": "sky_drop",
    },
    "pagoda": {
        "n_floors": 4,
        "pool": ["archer_bastion", "firebar_crossing", "dash_to_wall_climb", "rooftop_lanes"],
        "plunge": False,
        "climb_label": "pagoda_stairs",
        "drop_label": "pagoda_drop",
    },
    "depths_plunge": {
        "n_floors": 4,
        "pool": ["stalactite_cavern", "saw_catwalk", "cracked_breach", "spike_hurdles"],
        "plunge": True,
        "climb_label": "cavern_chimney",
        "drop_label": "cavern_chute",
    },
    "twin_palace": {
        "n_floors": 5,
        "pool": ["gatehouse_gauntlet", "rooftop_lanes", "firebar_crossing", "dash_chasm"],
        "plunge": True,
        "climb_label": "palace_belfry",
        "drop_label": "palace_chute",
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
    max_attempts: int = 20,
    portal_exit: bool = False,
    boss_chamber_idx: int = 0,
) -> GeneratedStage:
    assert (cols <= 64 and rows <= 96) or (cols <= 128 and rows <= 52), (
        f"tall/hybrid stage cap is 96x64 or 52x128, got {rows}x{cols}"
    )
    cfg = TALL_PLANS[plan]
    camp_d = campaign_difficulty(stage_idx, total_stages)
    if portal_exit:
        arena_c0, boss_col, goal_col = cols - 14, cols - 13, cols - 7
    else:
        arena_c0, boss_col, goal_col = cols - 32, cols - 32, cols - 28
    hist_fps = [ensure_fingerprint(h) for h in history] if history else []
    last_err = ""
    best: tuple[float, GeneratedStage] | None = None

    for attempt in range(max_attempts):
        sub_seed = seed + attempt * 9973
        rng = random.Random(sub_seed)
        start_r = rows - 26
        w = WorldV3(rng, cols, rows, flat=False, theme=1)
        _stamp_mixed_intro(w.cv, stage_idx, rows)

        n_floors = cfg["n_floors"]
        pool = list(cfg["pool"])

        # Compute clean non-overlapping floor row sequence ending at usable_bot (screen y=200!)
        usable_top = 12
        usable_bot = (rows - 10) if portal_exit else (rows - 5)
        if cols > 64 and rows <= 52:
            # Hybrid 2D (128x52): 3 full-width floors weaving across all 4x2 screens into full arena!
            floor_rows = [start_r, 12, usable_bot]
        elif plan == "twin_palace":
            # Ascend 4 floors (70 -> 50 -> 30 -> 14), then plunge down West chute to cellar -> Boss!
            floor_rows = [start_r, start_r - 18, start_r - 36, 14, usable_bot]
        elif plan == "pagoda":
            # Ascend 3 pagoda stories -> plunge down West chute to ground floor -> Boss!
            floor_rows = [start_r, 34, 14, usable_bot]
        elif cfg["plunge"] and n_floors >= 4:
            # Start at start_r, plunge down, ascend to usable_top, then plunge down to arena floor!
            floor_rows = [start_r, max(start_r + 12, usable_bot - 12), usable_top, usable_bot]
        else:
            # Clean climb up, ending at usable_bot into the full-screen boss chamber
            span = max(12, start_r - usable_top)
            step_r = max(11, span // max(1, n_floors - 1))
            floor_rows = [start_r - i * step_r for i in range(n_floors)]
            floor_rows = [max(usable_top, fr) for fr in floor_rows]
            floor_rows[-1] = usable_bot

        # Travel directions alternate L->R (+1) and R->L (-1)
        left_edge = 8 if cols > 64 else 3
        right_edge = arena_c0 - 2
        shaft_w = 7 if cols > 64 else 5
        prev_sp = ""
        floor_dir = 1

        # Bridge intro col 6 -> start of floor 0
        w.run_floor(7, max(left_edge, 8), start_r)

        for fi, fr in enumerate(floor_rows):
            is_last = fi == len(floor_rows) - 1
            has_next = not is_last
            f_left = 8 if fi == 0 else left_edge

            # Determine horizontal traversal span [c_a .. c_b] for this floor
            if floor_dir == 1:
                c_a = f_left if fi == 0 else f_left + shaft_w
                c_b = right_edge if is_last else right_edge - shaft_w
                entry_c = f_left
                exit_c = right_edge
            else:
                c_a = right_edge - shaft_w
                c_b = f_left + shaft_w
                entry_c = right_edge
                exit_c = f_left

            # On plunge/hybrid plans, keep the west shaft (f_left..f_left+shaft_w-1)
            # passable via a partial one-way + open drop gap so climbs/drops pass cleanly!
            if (cfg["plunge"] or (cols > 64 and rows <= 52) or plan == "pagoda") and fi < len(floor_rows) - 2 and floor_dir == 1:
                c_a = max(c_a, f_left + shaft_w)
                w.clear_rect(f_left, c_a - 1, fr, fr + 2)
                w.oneway(f_left, f_left + 2, fr)
            elif fi == 0:
                w.run_floor(f_left, c_a + 1, fr)
            elif floor_dir == 1:
                w.oneway(f_left, c_a, fr)
            else:
                w.oneway(c_a, right_edge, fr)

            # Place 1-4 setpieces along this floor depending on horizontal span
            hor_len = abs(c_b - c_a) + 1
            if hor_len < 32:
                seg_widths = [hor_len]
            else:
                n_segs = max(2, hor_len // 24)
                base_w = hor_len // n_segs
                seg_widths = [base_w] * (n_segs - 1) + [hor_len - base_w * (n_segs - 1)]
            cur_c = c_a
            cur_r = fr
            for si, sw in enumerate(seg_widths):
                if sw < 12:
                    w.run_floor(cur_c, c_b, cur_r)
                    cur_c = c_b
                    break
                cands = [p for p in pool if p != prev_sp]
                if plan == "twin_palace" and fi == 0:
                    cands = [p for p in cands if p not in ("firebar_crossing", "dash_chasm")] or ["gatehouse_gauntlet"]
                sp_name = rng.choice(cands or pool)
                if need_firebar and fi == 1 and si == 0 and "firebar_crossing" in pool:
                    sp_name = "firebar_crossing"
                prev_sp = sp_name
                ctx = _Ctx(
                    w=w,
                    rng=rng,
                    c_start=cur_c,
                    width=sw,
                    r=cur_r,
                    r_min=max(4, cur_r - 9),
                    r_max=min(rows - 4, cur_r + 3),
                    dir_sign=floor_dir,
                    diff=min(1.0, camp_d * 0.75 + 0.25 * (fi / max(1, n_floors - 1))),
                    allow_haz=True,
                    allow_archers=True,
                    allow_bats=True,
                    allow_spikes=False,  # keep tall floors pit/spike-free so vertical drops stay safe
                    tame_firebar=False,
                )
                cur_r = SETPIECES[sp_name](ctx)
                w.note(sp_name, cur_c, cur_c + floor_dir * (sw - 1), cur_r, cur_r, diff=ctx.diff)
                cur_c += floor_dir * sw

            # Connector to next floor
            if has_next:
                next_fr = floor_rows[fi + 1]
                if floor_dir == 1:
                    sh_c0, sh_c1 = right_edge - shaft_w + 1, right_edge
                    w.wall(right_edge + 1, min(cur_r, next_fr), max(cur_r, next_fr), ch="|")
                else:
                    sh_c0, sh_c1 = f_left, f_left + shaft_w - 1
                    # Never wall over the intro exit at start_r
                    w_bot = min(max(cur_r, next_fr), start_r - 5) if max(cur_r, next_fr) >= start_r - 4 else max(cur_r, next_fr)
                    if min(cur_r, next_fr) <= w_bot:
                        w.wall(f_left - 1, min(cur_r, next_fr), w_bot, ch="|")

                if next_fr < cur_r:
                    w.oneway(sh_c0, sh_c1, cur_r)
                    _connect_climb(w, rng, sh_c0, sh_c1, cur_r, next_fr)
                    w.note(cfg["climb_label"], sh_c0, sh_c1, cur_r, next_fr)
                else:
                    _connect_drop(w, sh_c0, sh_c1, cur_r, next_fr)
                    w.note(cfg["drop_label"], sh_c0, sh_c1, cur_r, next_fr)
            else:
                # Seal the entire boss arena divider wall except for the final floor's doorway!
                w.wall(arena_c0 - 1, 1, rows - 1, ch="|")
                # Final floor connects into the eastern boss arena!
                if floor_dir == -1:
                    # We ended on the left; add a final bridge right across to arena
                    w.oneway(f_left, arena_c0 - 1, cur_r)
                else:
                    w.run_floor(min(cur_c, arena_c0 - 1), arena_c0 - 1, cur_r)
                # Open a generous 6-tile doorway through the divider at cur_r
                w.clear_rect(arena_c0 - 1, arena_c0 - 1, max(1, cur_r - 6), cur_r - 1)
                w.put(cur_r, arena_c0 - 1, "-")
                arena_floor = cur_r

            floor_dir *= -1

        _stamp_mixed_arena(w.cv, arena_floor, arena_c0, cols, rows, portal=portal_exit, boss_chamber_idx=boss_chamber_idx)

        enemies = _prune(w.enemies, MAX_ENEMIES)
        hazards = w.hazards[:MAX_HAZARDS]
        pickups = w.pickups[:MAX_PICKUPS]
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
        )
        if not val.passed:
            last_err = val.reason
            continue
        if stage_idx >= 4:
            chks = _pick_two_checkpoints(grid, val, goal_col, hazards, enemies)
            if chks is None:
                last_err = "no checkpoint"
                continue
            chk, chk2 = chks
        else:
            chk_one = _pick_checkpoint(grid, val, goal_col, hazards, enemies)
            if chk_one is None:
                last_err = "no checkpoint"
                continue
            chk, chk2 = chk_one, (0, 0)
        perr = _place_guaranteed_pickups(pickups, grid, val, goal_col, hazards, camp_d)
        if perr:
            last_err = perr
            continue
        if len(enemies) < 5:
            last_err = f"too few enemies ({len(enemies)})"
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
