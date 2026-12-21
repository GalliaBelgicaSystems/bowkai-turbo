"""v4 Procedural Action-Platformer Level Generator for BOWKAI Adventure Mode.

Designed from player feedback to replace v3's repetitive multi-floor drop chutes,
redundant elevator+platform shafts, and random-bag chunk selection with:

1. **28 Purpose-Built SMB x Celeste x Bowkai Archery Setpieces** (18 brand-new):
   - Zero redundant vertical moving platforms next to static stepping platforms:
     every vertical elevator (`HZ_VPLAT`) is a true committed ride over an open
     void/hazard, and every static wall/spring/crystal climb stands on its own.
   - Deep Bowkai mechanic fusion: mid-sprint archery breaches over crumbling
     bridges (`breach_tunnel_sprint`), saw-synced horizontal gondolas
     (`saw_sync_gondola`), dual out-of-phase vertical elevator relays
     (`dual_vplat_relay`), aerial Magatama dash-crystal slaloms
     (`dash_crystal_slalom`), counter-rotating firebar vaults
     (`pendulum_firebar_vault`), SMB S-curve wall-spike funnels
     (`ricochet_wall_funnel`), inverted-T overhangs (`inverted_T_overhang`),
     falling stalactite/eave ambushes (`ceiling_stalactite_ambush`), and the
     multi-tech `celeste_final_exam`.

2. **12 Distinct 2D Macro-Topologies for Tall Stages (ZERO Repetitive Pre-Boss Drop Towers!)**:
   - Boss Chambers and Zone-0 Portals sit at the **natural endpoint altitude**
     of each journey: **Summit (`row 25` / `row 14..16`)** for mountain/spire/
     palace ascents, **Mid-Sky (`row 32..36`)** for canyon/terrace journeys,
     and **strictly ONE single downward subterranean descent boss level** across
     the entire 12-stage campaign (Stage 9 Zone 1: `IRON PAGODA`).

3. **`SmartDirector` + `CampaignMemory` Contextual Planner**:
   - Replaces blind `rng.choice(pool)` with an intentional 5-beat pacing wave
     (`INTRO -> BUILD -> PEAK -> BREATHER -> CLIMAX`), a mechanic-transition
     synergy matrix (penalizing back-to-back mechanic repetition, rewarding
     complementary combos like `ICE -> SPRING` or `ARCHERY -> DASH`), elevation
     steering (`dz_pref`), and global cross-zone memory that penalizes globally
     overused chunks and forbids repeating any 2-setpiece bigram across the
     entire campaign.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .challenges import (
    EN_ARCHER,
    EN_BAT,
    EN_NINJA,
    EN_SLIME,
    HZ_FIREBAR,
    HZ_GEYSER,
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
from .common import (
    ARENA_ROWS,
    BOSS_CHAMBERS,
    MAX_ENEMIES,
    MAX_HAZARDS,
    MAX_PICKUPS,
    GeneratedStage,
    PlacedChunk,
    _pick_checkpoint,
    _place_guaranteed_pickups,
    _stamp_boss_chamber,
    _stamp_intro,
    _stamp_mixed_intro,
    _stamp_portal_exit,
)
from .fingerprint import StageFingerprint, ensure_fingerprint, extract_fingerprint
from .physics import TileGrid
from .scorer import campaign_difficulty
from .similarity import novelty, similarity
from .validator import validate_level


def _py(row: int) -> int:
    """World Y of an 8px actor standing on top of tile row `row`."""
    return 24 + row * 8 - 8


# ---------------------------------------------------------------------------
# World Canvas & Entity Builder
# ---------------------------------------------------------------------------

class WorldV4:
    """2D canvas + directional cursor for v4 flat and tall stages."""

    def __init__(self, rng: random.Random, cols: int, rows: int, flat: bool, theme: int = 1):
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

    def get(self, r: int, c: int) -> str:
        if 0 <= r < self.rows and 0 <= c < self.cols:
            return self.cv[r][c]
        return "%"

    def ground(self, c0: int, c1: int, r: int, top: str = "#") -> None:
        a, b = max(0, min(c0, c1)), min(self.cols - 1, max(c0, c1))
        if not (1 <= r < self.rows):
            return
        for c in range(a, b + 1):
            self.put(r, c, top)
            for rr in range(r + 1, self.rows):
                self.put(rr, c, "%")

    def deck(self, c0: int, c1: int, r: int, thick: int = 2, top: str = "#", fill: str = "%") -> None:
        a, b = max(0, min(c0, c1)), min(self.cols - 1, max(c0, c1))
        if not (1 <= r < self.rows):
            return
        for c in range(a, b + 1):
            self.put(r, c, top)
            for t in range(1, thick):
                if r + t < self.rows:
                    self.put(r + t, c, fill)

    def run_floor(self, c0: int, c1: int, r: int, ch: str = "#") -> None:
        if self.flat or r >= self.rows - 9:
            self.ground(c0, c1, r, top=ch)
        else:
            self.deck(c0, c1, r, thick=2, top=ch, fill="%")

    def oneway(self, c0: int, c1: int, r: int) -> None:
        a, b = max(0, min(c0, c1)), min(self.cols - 1, max(c0, c1))
        for c in range(a, b + 1):
            self.put(r, c, "-")

    def crumble(self, c0: int, c1: int, r: int) -> None:
        a, b = max(0, min(c0, c1)), min(self.cols - 1, max(c0, c1))
        for c in range(a, b + 1):
            self.put(r, c, "C")

    def ice_floor(self, c0: int, c1: int, r: int) -> None:
        if self.flat or r >= self.rows - 9:
            self.ground(c0, c1, r, top="I")
        else:
            self.deck(c0, c1, r, thick=2, top="I", fill="%")

    def wall(self, c: int, r0: int, r1: int, ch: str = "%") -> None:
        for r in range(max(1, min(r0, r1)), min(self.rows, max(r0, r1) + 1)):
            self.put(r, c, ch)

    def clear_rect(self, c0: int, c1: int, r0: int, r1: int) -> None:
        a, b = max(0, min(c0, c1)), min(self.cols - 1, max(c0, c1))
        for r in range(max(1, min(r0, r1)), min(self.rows, max(r0, r1) + 1)):
            for c in range(a, b + 1):
                self.put(r, c, ".")

    def spring(self, c: int, floor_r: int) -> None:
        if 3 <= floor_r < self.rows and 1 <= c < self.cols - 1:
            self.put(floor_r - 1, c, "S")

    def crystal(self, c: int, row: int) -> None:
        if 3 <= row < self.rows - 2 and 2 <= c < self.cols - 2:
            self.pickups.append(PickupSpec(PUP_CRYSTAL, c * 8, 24 + row * 8))

    def pickup(self, kind: int, c: int, ledge_r: int) -> None:
        if 3 <= ledge_r < self.rows and 2 <= c < self.cols - 2:
            self.pickups.append(PickupSpec(kind, c * 8, 24 + (ledge_r - 2) * 8))

    def slime(self, ca: int, cb: int, r: int) -> None:
        a, b = min(ca, cb), max(ca, cb)
        if b - a < 3 or not (4 <= r < self.rows):
            return
        self.enemies.append(
            EnemySpec(EN_SLIME, ((a + b) // 2) * 8, _py(r), 1 if self.rng.random() < 0.5 else -1, a * 8 + 4, b * 8 - 12)
        )

    def ninja(self, c: int, r: int) -> None:
        if 5 <= c < self.cols - 6 and 4 <= r < self.rows - 1:
            self.enemies.append(EnemySpec(EN_NINJA, c * 8, 24 + r * 8 - 14, -1, 0, 0, tmr=18))

    def archer(self, c: int, r: int, perch: int = 2) -> None:
        if not (2 <= c < self.cols - 2) or r < 5:
            return
        pr = r - perch
        if perch > 0 and pr >= 5 and all(self.get(pr - dr, c) == "." for dr in (0, 1, 2, 3)):
            self.put(pr, c, "-")
            self.enemies.append(EnemySpec(EN_ARCHER, c * 8, _py(pr), 0, 0, 0, tmr=46))
        elif self.get(r - 1, c) == "." and self.get(r - 2, c) == ".":
            self.enemies.append(EnemySpec(EN_ARCHER, c * 8, _py(r), 0, 0, 0, tmr=46))

    def bat(self, ca: int, cb: int, row: int) -> None:
        a, b = min(ca, cb), max(ca, cb)
        if row < 3 or b <= a + 2:
            return
        self.enemies.append(EnemySpec(EN_BAT, ((a + b) // 2) * 8, 24 + row * 8, 1, a * 8, b * 8))

    def saw(self, ca: int, cb: int, r: int, speed: int = 1) -> None:
        a, b = min(ca, cb), max(ca, cb)
        if b - a < 4 or r < 5:
            return
        self.hazards.append(HazardSpec(HZ_SAW, ((a + b) // 2) * 8, 24 + (r - 3) * 8, speed, a * 8 + 4, b * 8))

    def vsaw(self, c: int, r_top: int, r_bot: int, speed: int = 1) -> None:
        rt, rb = min(r_top, r_bot), max(r_top, r_bot)
        if rb - rt < 4 or not (2 <= c < self.cols - 2):
            return
        y_top = 24 + max(3, rt) * 8
        y_bot = 24 + min(self.rows - 3, rb) * 8
        if y_bot - y_top >= 24:
            self.hazards.append(HazardSpec(HZ_VSAW, c * 8, (y_top + y_bot) // 2, speed, y_top, y_bot))

    def firebar(self, c: int, pivot_r: int, tame: bool = False, diff: float = 0.72) -> None:
        if pivot_r < 5 or not (3 <= c < self.cols - 3):
            return
        self.put(pivot_r - 1, c - 1, "%")
        self.put(pivot_r - 1, c, "%")
        self.put(pivot_r - 1, c + 1, "%")
        self.put(pivot_r, c, "%")
        self.hazards.append(_firebar_spec(c * 8 + 4, 24 + pivot_r * 8 + 4, diff, tame=tame))

    def plat(self, ca: int, cb: int, row: int, speed: int = 1) -> None:
        a, b = min(ca, cb), max(ca, cb)
        if b - a < 4 or not (4 <= row < self.rows - 2):
            return
        minx = a * 8
        maxx = max(minx + 16, (b - 2) * 8)
        self.hazards.append(HazardSpec(HZ_PLAT, (minx + maxx) // 2, 24 + row * 8, speed, minx, maxx))

    def vplat(self, c: int, r_top: int, r_bot: int, speed: int = -1) -> None:
        rt, rb = min(r_top, r_bot), max(r_top, r_bot)
        if rb - rt < 4 or not (2 <= c < self.cols - 5):
            return
        y_top = 24 + max(3, rt) * 8
        y_bot = 24 + min(self.rows - 3, rb) * 8
        if y_bot - y_top >= 24:
            self.hazards.append(HazardSpec(HZ_VPLAT, c * 8, (y_top + y_bot) // 2, speed, y_top, y_bot))

    def geyser(self, c: int, floor_row: int, phase: int = 0, peak_tiles: int = 5) -> None:
        if not (4 <= c < self.cols - 4) or not (7 <= floor_row < self.rows - 1):
            return
        ht = max(3, min(6, int(peak_tiles)))
        self.hazards.append(HazardSpec(HZ_GEYSER, c * 8, 24 + floor_row * 8, phase & 127, ht, 0))

    def note(self, name: str, c0: int, c1: int, r0: int, r1: int, diff: float = 0.5) -> None:
        self.placed.append(PlacedChunk(name, min(c0, c1), max(c0, c1), r0, r1, diff, diff))


@dataclass
class CtxV4:
    w: WorldV4
    rng: random.Random
    c_start: int
    width: int
    r: int
    r_min: int
    r_max: int
    dir_sign: int
    diff: float
    allow_haz: bool = True
    allow_archers: bool = True
    allow_bats: bool = True
    allow_spikes: bool = True
    allow_ninjas: bool = True
    ice_theme: bool = False
    target_r: int | None = None
    solid_massif: bool = False
    floor_base_r: int = 0   # >0: structured multi-floor corridor deck row (fills floor down to floor_base_r, 8x16 pit spikes at floor_base_r-2..-1)
    ceil_r: int = 0         # >0: first open air row directly beneath corridor ceiling (for 8x16 hanging stalactites)

    def col(self, dx: int) -> int:
        return self.c_start + dx if self.dir_sign >= 0 else self.c_start - dx

    def span(self, dx0: int, dx1: int) -> tuple[int, int]:
        a, b = self.col(dx0), self.col(dx1)
        return (min(a, b), max(a, b))

    def clamp_r(self, r: int) -> int:
        return max(self.r_min, min(self.r_max, r))

    def put(self, r: int, dx: int, ch: str) -> None:
        self.w.put(r, self.col(dx), ch)

    def floor(self, dx0: int, dx1: int, r: int, ch: str = "#") -> None:
        a, b = self.span(dx0, dx1)
        if self.floor_base_r > 0:
            base = min(self.w.rows - 1, self.floor_base_r)
            for cc in range(a, b + 1):
                self.w.put(r, cc, ch)
                for rr in range(r + 1, base + 1):
                    self.w.put(rr, cc, "%")
        elif self.solid_massif:
            self.w.ground(a, b, r, top=ch)
        else:
            self.w.run_floor(a, b, r, ch=ch)

    def deck(self, dx0: int, dx1: int, r: int, thick: int = 2, top: str = "#", fill: str = "%") -> None:
        a, b = self.span(dx0, dx1)
        self.w.deck(a, b, r, thick=thick, top=top, fill=fill)

    def oneway(self, dx0: int, dx1: int, r: int) -> None:
        a, b = self.span(dx0, dx1)
        self.w.oneway(a, b, r)

    def crumble(self, dx0: int, dx1: int, r: int) -> None:
        a, b = self.span(dx0, dx1)
        self.w.crumble(a, b, r)

    def ice_floor(self, dx0: int, dx1: int, r: int) -> None:
        a, b = self.span(dx0, dx1)
        if self.floor_base_r > 0:
            base = min(self.w.rows - 1, self.floor_base_r)
            for cc in range(a, b + 1):
                self.w.put(r, cc, "I")
                for rr in range(r + 1, base + 1):
                    self.w.put(rr, cc, "%")
        elif self.solid_massif:
            self.w.ground(a, b, r, top="I")
        else:
            self.w.ice_floor(a, b, r)

    def clear(self, dx0: int, dx1: int, r0: int, r1: int) -> None:
        a, b = self.span(dx0, dx1)
        self.w.clear_rect(a, b, r0, r1)

    def pit_spikes(self, dx0: int, dx1: int, depth: int = 5) -> None:
        if not self.allow_spikes:
            return
        if self.floor_base_r > 0:
            # Structured Ice corridor: bold 2-tile-tall 8x16 spikes aligned to NES 16x16 attribute grid
            # (odd top row r_spk_top, even base row r_spk_bot, even start col, odd end col -> ZERO red bleed!)
            r_spk_bot = min(self.w.rows - 2, self.floor_base_r - 1)
            r_spk_top = max(self.r, r_spk_bot - 1)
            a, b = self.span(dx0, dx1)
            # Clear the full pit span first
            for cc in range(a, b + 1):
                for rr in range(max(2, self.r - 1), r_spk_bot + 1):
                    self.w.put(rr, cc, ".")
                self.w.put(self.floor_base_r, cc, "%")
                if self.floor_base_r + 1 < self.w.rows:
                    self.w.put(self.floor_base_r + 1, cc, "%")
            # Align spike columns to (even..odd) 16px pairs so adjacent ice walls never turn red!
            sa = a + (a & 1)
            sb = b - ((b + 1) & 1)
            if sa > sb:
                sa, sb = a, b
            for cc in range(sa, sb + 1):
                self.w.put(r_spk_top, cc, "^")
                self.w.put(r_spk_bot, cc, "^")
        elif self.w.flat:
            for dx in range(min(dx0, dx1), max(dx0, dx1) + 1):
                self.put(self.w.rows - 1, dx, "^")
        elif self.solid_massif:
            r_pit = min(self.w.rows - 2, self.r + depth)
            if r_pit & 1:
                r_pit = min(self.w.rows - 2, r_pit + 1)
            for dx in range(min(dx0, dx1), max(dx0, dx1) + 1):
                for rr in range(max(2, self.r), r_pit):
                    self.put(rr, dx, ".")
                self.put(r_pit, dx, "^")
                for rr in range(r_pit + 1, self.w.rows):
                    self.put(rr, dx, "%")
        elif self.r >= self.w.rows - 9:
            for dx in range(min(dx0, dx1), max(dx0, dx1) + 1):
                self.put(self.w.rows - 2, dx, "^")
                self.put(self.w.rows - 1, dx, "%")

    def ceil_spikes_8x16(self, dx0: int, dx1: int) -> None:
        """Hang bold 2-tile-tall 8x16 static stalactite spikes aligned to NES 16x16 attribute grid (ZERO bleed!)."""
        if not self.allow_spikes or self.ceil_r <= 0 or (self.r - self.ceil_r) < 10:
            return
        a, b = self.span(dx0, dx1)
        sa = a + (a & 1)
        sb = b - ((b + 1) & 1)
        if sa > sb:
            return
        for cc in range(sa, sb + 1):
            self.w.put(self.ceil_r, cc, "v")
            self.w.put(self.ceil_r + 1, cc, "v")

    def wall_spk_inward(self, r: int, dx: int, face_sign: int) -> None:
        """Place wall spike pointing toward the player (`face_sign=-1` -> towards entry, `+1` -> towards exit)."""
        if not self.allow_spikes:
            return
        world_dir = face_sign * self.dir_sign
        self.put(r, dx, "<" if world_dir < 0 else ">")

    def spring(self, dx: int, floor_r: int) -> None:
        self.w.spring(self.col(dx), floor_r)

    def crystal(self, dx: int, row: int) -> None:
        self.w.crystal(self.col(dx), row)

    def pickup(self, kind: int, dx: int, ledge_r: int) -> None:
        self.w.pickup(kind, self.col(dx), ledge_r)

    def slime(self, dx0: int, dx1: int, r: int) -> None:
        a, b = self.span(dx0, dx1)
        self.w.slime(a, b, r)

    def ninja(self, dx: int, r: int) -> None:
        self.w.ninja(self.col(dx), r)

    def archer(self, dx: int, r: int, perch: int = 2) -> None:
        if self.allow_archers:
            self.w.archer(self.col(dx), r, perch=perch)

    def bat(self, dx0: int, dx1: int, row: int) -> None:
        if self.allow_bats:
            a, b = self.span(dx0, dx1)
            self.w.bat(a, b, row)

    def saw(self, dx0: int, dx1: int, r: int, speed: int = 1) -> None:
        if self.allow_haz:
            a, b = self.span(dx0, dx1)
            self.w.saw(a, b, r, speed=speed)

    def vsaw(self, dx: int, r_top: int, r_bot: int, speed: int = 1) -> None:
        if self.allow_haz:
            self.w.vsaw(self.col(dx), r_top, r_bot, speed=speed)

    def firebar(self, dx: int, pivot_r: int, tame: bool = False) -> None:
        if self.allow_haz:
            self.w.firebar(self.col(dx), pivot_r, tame=tame, diff=self.diff)

    def plat(self, dx0: int, dx1: int, row: int, speed: int = 1) -> None:
        a, b = self.span(dx0, dx1)
        self.w.plat(a, b, row, speed=speed)

    def vplat(self, dx: int, r_top: int, r_bot: int, speed: int = -1) -> None:
        # vplat is 3 tiles wide (col..col+2 in world coords)
        c0 = min(self.col(dx), self.col(dx + 2))
        self.w.vplat(c0, r_top, r_bot, speed=speed)


# ---------------------------------------------------------------------------
# 28 Purpose-Built v4 Setpieces (SMB x Celeste x Bowkai Archery)
# ---------------------------------------------------------------------------

def _v4_ice_bumper_rebound(ctx: CtxV4) -> int:
    """Ice Overshoot Trap: jump over a spiked pit onto slippery ice with a rotated
    wall bumper spring ('S' -> 0xB2/0xB3) mounted on a 2-tile stopper pillar.
    Overshooting or sliding too fast bounces the player straight back toward the pit!"""
    r = ctx.r
    w = ctx.width
    ctx.ice_floor(0, 3, r)
    ctx.pit_spikes(4, 6)
    ctx.ice_floor(7, w - 1, r)
    p0 = min(w - 3, 12)
    ctx.put(r - 1, p0, "%")
    ctx.put(r - 2, p0, "#")
    if p0 + 1 < w:
        ctx.put(r - 1, p0 + 1, "%")
        ctx.put(r - 2, p0 + 1, "#")
    if r - 2 >= ctx.r_min:
        # Empty air at (r-1, p0-1) + solid pillar at (r-2, p0) auto-rotates 'S' into 0xB2/0xB3!
        ctx.put(r - 2, p0 - 1, "S")
    return r


def _v4_ice_hyper_hurdles(ctx: CtxV4) -> int:
    """Long frictionless ice runway with low ceiling teeth & crisp spike hurdles."""
    r = ctx.r
    w = ctx.width
    ctx.ice_floor(0, w - 1, r)
    step = 6 if ctx.diff >= 0.55 else 7
    for dx in range(5, w - 5, step):
        if ctx.allow_spikes:
            ctx.put(r - 1, dx, "^")
            if dx + 1 < w - 4 and ctx.diff >= 0.45:
                ctx.put(r - 1, dx + 1, "^")
        if r - 5 >= ctx.r_min:
            ctx.put(r - 5, dx, "%")
            if ctx.allow_spikes and ctx.diff >= 0.65:
                ctx.put(r - 4, dx, "v")
    if ctx.allow_ninjas and w >= 20:
        ctx.ninja(w - 4, r)
    return r


def _v4_glacial_slope_launch(ctx: CtxV4) -> int:
    """Stepped ice slide accelerating into a lip spring catapult to an upper ridge!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 6)
    mid = max(7, w // 2)
    ctx.ice_floor(0, mid - 1, r)
    ctx.spring(mid - 1, r)
    ctx.pit_spikes(mid, mid + 3)
    if ctx.allow_haz and r - 2 >= ctx.r_min + 3:
        ctx.vsaw(mid + 1, max(ctx.r_min, r_hi - 2), min(ctx.w.rows - 3, r + 1), speed=1)
    ctx.ice_floor(mid + 3, w - 1, r_hi)
    ctx.archer(w - 2, r_hi, perch=2)
    return r_hi


def _v4_ricochet_wall_funnel(ctx: CtxV4) -> int:
    """Super Meat Boy S-curved vertical wall-kick funnel entered via bottom archway!"""
    r = ctx.r
    w = ctx.width
    r_hi = max(ctx.r_min + 2, ctx.clamp_r(r - 6))
    if r - r_hi < 5 or w < 16:
        return _v4_twin_spring_catapult(ctx)
    c_l = max(4, w // 2 - 3)
    c_r = c_l + 5
    # Run under the hanging left chimney wall (`r-3..r-1` archway) into the launch pad!
    ctx.floor(0, c_l + 2, r)
    for rr in range(r_hi - 2, r - 3):
        ctx.put(rr, c_l, "%")
    for rr in range(r_hi, r + 1):
        ctx.put(rr, c_r, "%")
    # Alternating wall spikes that leave clean kick zones
    if ctx.allow_spikes and r - r_hi >= 6:
        ctx.wall_spk_inward(r - 1, c_r - 1, -1)
        ctx.wall_spk_inward(r_hi, c_l + 1, +1)
    ctx.pit_spikes(c_l + 3, c_r - 1)
    ctx.floor(c_r, w - 1, r_hi)
    if ctx.allow_bats:
        ctx.bat(c_r + 1, w - 2, max(4, r_hi - 3))
    return r_hi


def _v4_inverted_T_overhang(ctx: CtxV4) -> int:
    """SMB 'The Kid' inverted-T stone overhang: jump out around the lip, dash in, climb crown!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 5)
    if r - r_hi < 3 or w < 18:
        return _v4_twin_spring_catapult(ctx)
    mid = w // 2
    ctx.floor(0, 4, r)
    ctx.pit_spikes(5, w - 5)
    # Central T-pillar with jutting 1-tile lips
    for rr in range(r_hi, min(ctx.w.rows - 2, r + 2)):
        ctx.put(rr, mid, "%")
    ctx.put(r_hi + 2, mid - 1, "%")
    ctx.oneway(mid - 2, mid + 2, r_hi)
    ctx.crystal(mid - 3, r - 2)
    if ctx.allow_spikes and ctx.diff >= 0.55:
        ctx.put(r_hi - 1, mid, "^")
    ctx.floor(w - 5, w - 1, r_hi)
    if ctx.allow_ninjas:
        ctx.ninja(w - 2, r_hi)
    return r_hi


def _v4_sunken_spike_well(ctx: CtxV4) -> int:
    """Plunge into a U-shaped spike-lined well, hit a bottom spring/crystal, rocket up far cliff!"""
    r = ctx.r
    w = ctx.width
    r_well = min(ctx.r_max + 1, ctx.w.rows - 4, r + 5)
    if r_well - r < 3 or w < 18:
        return _v4_abyss_double_dash(ctx)
    ctx.floor(0, 4, r)
    mid = w // 2
    # Bottom pad in the sunken well with bounce spring + crystal refresh
    ctx.deck(mid - 1, mid + 1, r_well, thick=2, top="#", fill="%")
    ctx.spring(mid, r_well)
    ctx.crystal(mid + 2, r - 1)
    # Sheer far cliff wall to wall-kick / vault onto
    for rr in range(r, r_well + 1):
        ctx.put(rr, w - 5, "%")
        if ctx.allow_spikes and rr == r + 2:
            ctx.wall_spk_inward(rr, w - 6, -1)
    ctx.floor(w - 5, w - 1, r)
    ctx.archer(w - 2, r, perch=2)
    return r


def _v4_dash_crystal_slalom(ctx: CtxV4) -> int:
    """Celeste aerial slalom: 2 Magatama Dash Crystals weaving under/over a mid-air spike obelisk!"""
    r = ctx.r
    w = ctx.width
    r_exit = ctx.clamp_r(r - 4 if (ctx.target_r is not None and ctx.target_r < r) else r - 2)
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 4)
    mid = w // 2
    q1 = max(5, (3 + mid) // 2)
    q2 = min(w - 5, (mid + w - 4) // 2)
    ctx.crystal(q1, r - 2)
    # 1-tile disappearing cloud/perch beneath an overhead spike obelisk so the slalom threads under & up!
    r_mid = min(ctx.w.rows - 3, max(r_exit, r - 1))
    ctx.crumble(mid, mid + 1, r_mid)
    if r_mid - 5 >= 3:
        ctx.put(r_mid - 5, mid, "%")
        ctx.put(r_mid - 5, mid + 1, "%")
        if ctx.allow_spikes:
            ctx.put(r_mid - 4, mid, "v")
    ctx.crystal(q2, r_exit - 2)
    ctx.floor(w - 4, w - 1, r_exit)
    return r_exit


def _v4_abyss_double_dash(ctx: CtxV4) -> int:
    """Wide open chasm with a single mid-air Dash Crystal guarded by a vertical buzzsaw!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 4)
    mid = w // 2
    ctx.crystal(mid - 1, r - 3)
    if w >= 22:
        ctx.crumble(mid + 2, mid + 3, r)
        ctx.vsaw(mid + 1, max(4, r - 6), min(ctx.w.rows - 3, r + 2), speed=1)
    else:
        ctx.vsaw(mid + 2, max(4, r - 6), min(ctx.w.rows - 3, r + 2), speed=1)
    ctx.floor(w - 4, w - 1, r)
    return r


def _v4_low_ceil_hyper_tunnel(ctx: CtxV4) -> int:
    """Tight 4-tile-high spike-ceiling tunnel forcing low horizontal dashes across gap teeth!"""
    r = ctx.r
    w = ctx.width
    if r - 5 < ctx.r_min:
        return _v4_crumble_sky_sprint(ctx)
    ctx.deck(3, w - 4, r - 5, thick=1, top="%", fill="%")
    if ctx.allow_spikes:
        for dx in range(5, w - 5, 3):
            ctx.put(r - 4, dx, "v")
    ctx.floor(0, 4, r)
    pos = 5
    while pos < w - 6:
        gap = 3 if (ctx.diff < 0.6 or ctx.dir_sign < 0) else 4
        ctx.pit_spikes(pos, min(w - 5, pos + gap - 1))
        pos += gap
        pad_end = min(w - 5, pos + 2)
        if pos <= pad_end:
            ctx.floor(pos, pad_end, r, ch="I" if ctx.ice_theme else "#")
        pos = pad_end + 1
    ctx.floor(w - 5, w - 1, r)
    return r


def _v4_twin_spring_catapult(ctx: CtxV4) -> int:
    """Ascending staircase of pure 1-2 tile bounce-spring pedestals past a vertical saw!"""
    r = ctx.r
    w = ctx.width
    r_mid = ctx.clamp_r(r - 4)
    r_hi = ctx.clamp_r(r - 8)
    ctx.floor(0, 3, r)
    ctx.spring(3, r)
    ctx.pit_spikes(4, w - 4)
    mid = w // 2
    ctx.deck(mid - 1, mid, r_mid, thick=2, top="#", fill="%")
    ctx.spring(mid, r_mid)
    if w >= 20:
        ctx.vsaw(mid + 3, max(4, r_hi - 3), min(ctx.w.rows - 3, r_mid + 2), speed=1)
    ctx.floor(w - 4, w - 1, r_hi)
    ctx.pickup(ctx.rng.choice((PUP_BOLT, PUP_SHIELD, PUP_DRILL)), mid - 1, r_mid)
    return r_hi


def _v4_pinball_saw_alley(ctx: CtxV4) -> int:
    """Spring-bumper pinball lane bouncing you over sweeping ground buzzsaws under stalactites!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, w - 1, r)
    ctx.saw(4, w - 4, r, speed=1 if ctx.diff < 0.7 else 2)
    q1 = max(5, w // 3)
    q2 = min(w - 5, (2 * w) // 3)
    ctx.spring(q1, r)
    ctx.spring(q2, r)
    if r - 6 >= ctx.r_min:
        mid = (q1 + q2) // 2
        ctx.oneway(mid - 2, mid + 2, r - 5)
        if ctx.allow_spikes:
            ctx.put(r - 6, q1 + 2, "v")
            ctx.put(r - 6, q2 - 2, "v")
    return r


def _v4_saw_sync_gondola(ctx: CtxV4) -> int:
    """Single horizontal moving gondola gliding THROUGH an opposing buzzsaw — hop the blade mid-ride!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 3, r)
    ctx.floor(w - 4, w - 1, r)
    ctx.pit_spikes(4, w - 5)
    ctx.plat(4, w - 5, r, speed=1)
    mid = w // 2
    if ctx.rng.random() < 0.5:
        ctx.vsaw(mid, max(4, r - 5), min(ctx.w.rows - 3, r + 2), speed=1)
    else:
        ctx.saw(5, w - 6, max(5, r - 1), speed=-1)
    ctx.archer(w - 2, r, perch=2)
    return r


def _v4_counter_gondola_transfer(ctx: CtxV4) -> int:
    """Two counter-moving horizontal track gondolas at stepped altitudes with mid-air transfer!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 4)
    mid = w // 2
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 5)
    ctx.plat(4, mid, r, speed=1)
    ctx.plat(mid + 1, w - 5, r_hi, speed=-1)
    ctx.crystal(mid, r_hi - 2)
    ctx.bat(6, w - 6, max(4, r_hi - 3))
    ctx.floor(w - 4, w - 1, r_hi)
    return r_hi


def _v4_committed_vplat_shaft(ctx: CtxV4) -> int:
    """Committed vertical elevator ride (ZERO static stepping platforms!) past a cross-saw!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 8)
    if r - r_hi < 4:
        return _v4_saw_sync_gondola(ctx)
    ctx.floor(0, 4, r)
    ctx.pit_spikes(5, 10)
    # Pure vertical elevator at dx=6..8 — NO static bypass platforms anywhere near it!
    ctx.vplat(6, r_hi, r, speed=-1)
    ctx.floor(11, w - 1, r_hi)
    if w >= 20:
        ctx.saw(12, w - 3, r_hi, speed=1)
        ctx.oneway(14, min(w - 4, 17), max(4, r_hi - 4))
    ctx.archer(w - 2, r_hi, perch=2)
    return r_hi


def _v4_dual_vplat_relay(ctx: CtxV4) -> int:
    """Two staggered vertical elevators over open void in opposite phases (ZERO static platforms!)."""
    r = ctx.r
    w = ctx.width
    if w < 20:
        return _v4_committed_vplat_shaft(ctx)
    r_mid = ctx.clamp_r(r - 4)
    r_hi = ctx.clamp_r(r - 8)
    if r - r_hi < 4:
        return _v4_counter_gondola_transfer(ctx)
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 5)
    c1 = 5
    c2 = min(w - 8, 11)
    ctx.vplat(c1, r_mid, r, speed=-1)
    ctx.vplat(c2, r_hi, min(ctx.w.rows - 3, r_mid + 3), speed=1)
    if c2 - c1 >= 6:
        ctx.crystal((c1 + c2) // 2 + 1, r_mid - 2)
    ctx.floor(w - 4, w - 1, r_hi)
    if ctx.allow_ninjas:
        ctx.ninja(w - 2, r_hi)
    return r_hi


def _v4_crumble_elevator_handoff(ctx: CtxV4) -> int:
    """Ride a committed vertical elevator up and immediately sprint across 1s crumbling sky-pads!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 6)
    if r - r_hi < 4 or w < 20:
        return _v4_crumble_sky_sprint(ctx)
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 5)
    ctx.vplat(5, r_hi, r, speed=-1)
    pos = 10
    while pos < w - 6:
        ctx.crumble(pos, min(w - 6, pos + 1), r_hi)
        pos += 5
    ctx.bat(10, w - 5, max(4, r_hi - 3))
    ctx.floor(w - 4, w - 1, r_hi)
    return r_hi


def _v4_crumble_sky_sprint(ctx: CtxV4) -> int:
    """Fast-paced chain of 2-tile crumbling cloud pads over void with swooping Tengu!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 5)
    pos = 6
    idx = 0
    while pos < w - 5:
        rr = r if w < 19 else ctx.clamp_r(r - (idx % 2) * 2)
        ctx.crumble(pos, min(w - 5, pos + 2), rr)
        pos += 5
        idx += 1
    ctx.bat(5, w - 5, max(4, r - 4))
    ctx.floor(w - 4, w - 1, r)
    return r


def _v4_crumble_stair_ascent(ctx: CtxV4) -> int:
    """Diagonal ascending staircase of crumbling clouds — hesitate and your stairs vanish!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 5)
    cur_r = r
    pos = 5
    while pos < w - 6:
        cur_r = ctx.clamp_r(cur_r - 2)
        ctx.crumble(pos, min(w - 6, pos + 2), cur_r)
        pos += 5
    ctx.floor(w - 4, w - 1, cur_r)
    ctx.archer(w - 2, cur_r, perch=2)
    return cur_r


def _v4_breach_tunnel_sprint(ctx: CtxV4) -> int:
    """Crumble sprint to a firing foothold in front of a cracked '*' bulkhead — shoot through & charge!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 5)
    wall_dx = max(11, w // 2 + 2)
    # Crumble runway leading up to a 3-tile solid firing foothold right in front of the '*' bulkhead
    for dx in range(5, wall_dx - 3, 4):
        ctx.crumble(dx, min(wall_dx - 4, dx + 2), r)
    ctx.floor(wall_dx - 3, w - 1, r)
    # Real sealed tunnel ceiling above the '*' bulkhead so player must blast through (never a jumpable 3-tile stub!)
    if r - 5 >= ctx.r_min:
        ctx.deck(max(wall_dx - 2, 4), min(w - 2, wall_dx + 2), r - 5, thick=2, top="#", fill="%")
        for dr in range(1, 4):
            ctx.put(r - dr, wall_dx, "*")
    if ctx.allow_ninjas and w - wall_dx >= 6:
        ctx.ninja(w - 2, r)
    return r


def _v4_air_breach_chasm(ctx: CtxV4) -> int:
    """Mid-chasm hanging '*' curtain sealed to the ceiling over void: shoot at jump apex and dash through!"""
    r = ctx.r
    w = ctx.width
    gap = 6
    t0 = max(4, (w - gap) // 2)
    wall_dx = t0 + gap // 2
    ctx.floor(0, t0 - 1, r)
    ctx.pit_spikes(t0, t0 + gap - 1)
    top_cap = max(3, ctx.r_min - 1)
    for dr in range(0, 5):
        if r - dr > top_cap:
            ctx.put(r - dr, wall_dx, "*")
    for rr in range(top_cap, max(top_cap, r - 4)):
        ctx.put(rr, wall_dx, "%")
    ctx.floor(t0 + gap, w - 1, r)
    ctx.archer(w - 2, r, perch=2)
    return r


def _v4_archery_sniper_pillars(ctx: CtxV4) -> int:
    """Tiny 2-tile stepping pillars over void under crossfire from perched archers & Tengu!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 5)
    pos = 6
    step_i = 0
    while pos < w - 6:
        pr = ctx.clamp_r(r - (1 if step_i % 2 else 0))
        ctx.deck(pos, min(w - 5, pos + 2), pr, thick=3, top="#", fill="%")
        if step_i == 1 and ctx.allow_archers:
            ctx.archer(pos + 1, pr, perch=3)
        pos += 6
        step_i += 1
    ctx.bat(5, w - 5, max(4, r - 4))
    ctx.floor(w - 4, w - 1, r)
    return r


def _v4_crossfire_battlement(ctx: CtxV4) -> int:
    """2-story fortress: high one-way sniper roof OR lower '*' destructible breach tunnel past a ninja!"""
    r = ctx.r
    w = ctx.width
    if r - 8 < ctx.r_min:
        return _v4_archery_sniper_pillars(ctx)
    r_exit = ctx.clamp_r(r + 2 if (ctx.target_r is not None and ctx.target_r > r) else r)
    r_roof = r - 5
    ctx.floor(0, w - 1, r)
    b0, b1 = 5, max(10, w - 6)
    ctx.oneway(b0, b1, r_roof)
    # Sealed '*' lower gate into the undercroft + spring up to the one-way sniper roof
    ctx.spring(3, r)
    for dr in range(1, 4):
        if r - dr > r_roof:
            ctx.put(r - dr, b0, "*")
    ctx.archer(min(w - 3, (b0 + b1) // 2), r_roof, perch=0)
    if ctx.allow_ninjas:
        ctx.ninja(b1 - 1, r)
    ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_DRILL, PUP_WINGS)), (b0 + b1) // 2, r)
    if r_exit != r:
        ctx.floor(w - 4, w - 1, r_exit)
    return r_exit


def _v4_pendulum_firebar_vault(ctx: CtxV4) -> int:
    """Twin counter-timed firebars mounted on suspended blocks over an open chasm!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 5)
    if w >= 22:
        p1 = max(7, w // 3)
        p2 = min(w - 7, (2 * w) // 3)
        ctx.deck(p1 - 1, p1 + 1, r, thick=2, top="#", fill="%")
        ctx.firebar(p1, r + 1, tame=False)
        ctx.deck(p2 - 1, p2 + 1, r - 1, thick=2, top="#", fill="%")
        ctx.firebar(p2, r, tame=False)
    else:
        mid = w // 2
        ctx.deck(mid - 2, mid + 2, r, thick=2, top="#", fill="%")
        ctx.firebar(mid, r + 1, tame=False)
    ctx.floor(w - 4, w - 1, r)
    return r


def _v4_firebar_stair_descent(ctx: CtxV4) -> int:
    """Stepped downward stone terraces armed with rotating firebars at each drop-off!"""
    r = ctx.r
    w = ctx.width
    r_mid = ctx.clamp_r(r + 3)
    r_lo = ctx.clamp_r(r + 6)
    q1 = max(5, w // 3)
    q2 = min(w - 5, (2 * w) // 3)
    ctx.floor(0, q1 - 1, r)
    ctx.floor(q1, q2 - 1, r_mid)
    ctx.firebar(q1 + 2, r_mid, tame=False)
    ctx.floor(q2, w - 1, r_lo)
    if w >= 22:
        ctx.firebar(q2 + 2, r_lo, tame=False)
    return r_lo


def _v4_saw_catwalk_gauntlet(ctx: CtxV4) -> int:
    """Dual-route catwalks: easy safe lower bridge (NO reward) vs hard fast-saw upper catwalk (Bomb/Bolt reward)!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 3, r)
    ctx.pit_spikes(4, w - 5)
    # Easy lower bypass bridge — ZERO reward!
    ctx.oneway(5, w - 6, r - 1)
    if r - 5 >= ctx.r_min:
        # Hard upper peril catwalk: narrow bridge swept by a fast buzzsaw -> high-value reward!
        ctx.oneway(7, w - 7, r - 5)
        ctx.saw(7, w - 7, r - 5, speed=-2)
        ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_BOMB, PUP_BOLT, PUP_SHIELD)), w // 2, r - 5)
    else:
        ctx.saw(5, w - 6, r - 1, speed=1)
    ctx.floor(w - 4, w - 1, r)
    return r


def _v4_vsaw_chimney_weave(ctx: CtxV4) -> int:
    """Twin vertical buzzsaws flanking an ascending zig-zag spire climb!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 6)
    if r - r_hi < 4:
        return _v4_saw_catwalk_gauntlet(ctx)
    mid = w // 2
    ctx.floor(0, 4, r)
    ctx.pit_spikes(5, w - 5)
    ctx.oneway(mid - 3, mid - 1, r - 2)
    ctx.oneway(mid + 1, mid + 3, r - 4)
    ctx.vsaw(mid - 4, max(4, r_hi - 2), min(ctx.w.rows - 3, r + 1), speed=1)
    ctx.vsaw(mid + 4, max(4, r_hi - 2), min(ctx.w.rows - 3, r + 1), speed=-1)
    ctx.floor(w - 4, w - 1, r_hi)
    return r_hi


def _v4_ceiling_stalactite_ambush(ctx: CtxV4) -> int:
    """Low cavern/eave roof armed with falling stalactites/golden eaves ('v') over a dash-sprint floor!"""
    r = ctx.r
    w = ctx.width
    r_ceil = max(3, ctx.r_min - 1, r - 5)
    if r - r_ceil >= 4:
        ctx.deck(3, w - 4, r_ceil, thick=1, top="%", fill="%")
        for dx in range(5, w - 4, 3):
            ctx.put(r_ceil + 1, dx, "v")
    fl_ch = "I" if ctx.ice_theme else "#"
    mid = w // 2
    ctx.floor(0, mid - 2, r, ch=fl_ch)
    ctx.pit_spikes(mid - 1, mid + 1)
    ctx.crumble(mid - 1, mid + 1, r)
    ctx.floor(mid + 2, w - 1, r, ch=fl_ch)
    if ctx.allow_ninjas and w >= 20:
        ctx.ninja(w - 3, r)
    return r


def _v4_ninja_rooftop_chase(ctx: CtxV4) -> int:
    """Dual-route pagoda: easy high one-way roof (NO reward) vs hard lower saw+ninja alley (Bomb/Drill reward)!"""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, w - 1, r)
    if r - 4 >= ctx.r_min:
        # Easy upper rooftop bypass — ZERO reward!
        ctx.oneway(4, w - 5, r - 4)
        # Hard lower gauntlet: fast buzzsaw + charging Running Ninja guarding Bomb/Drill Arrows!
        if ctx.allow_ninjas and w >= 18:
            ctx.ninja(w - 4, r)
        ctx.saw(5, w - 5, r, speed=2)
        ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_BOMB, PUP_DRILL, PUP_BOLT)), w // 2, r)
    else:
        if ctx.allow_ninjas and w >= 18:
            ctx.ninja(w - 4, r)
        ctx.saw(5, w - 5, r, speed=1)
    return r


def _v4_celeste_final_exam(ctx: CtxV4) -> int:
    """Multi-tech climax: Ice slide -> Jump -> Dash Crystal -> Mid-air '*' arrow breach -> High ledge!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 4)
    if w < 20:
        return _v4_dash_crystal_slalom(ctx)
    ctx.ice_floor(0, 5, r)
    ctx.pit_spikes(6, w - 5)
    mid = w // 2
    ctx.crystal(mid - 2, r - 3)
    wall_dx = mid + 2
    top_cap = max(3, ctx.r_min - 1)
    for dr in range(0, 4):
        if r_hi - dr > top_cap:
            ctx.put(r_hi - dr, wall_dx, "*")
    if r_hi - 4 >= top_cap:
        ctx.put(r_hi - 4, wall_dx, "%")
    ctx.vsaw(mid, max(4, r_hi - 4), min(ctx.w.rows - 3, r + 2), speed=1)
    ctx.floor(w - 4, w - 1, r_hi)
    return r_hi


def _v4_split_bomb_vault(ctx: CtxV4) -> int:
    """Explicit Risk/Reward Split I:
    - Easy Low Path: clean stone walkway straight across (NOTHING).
    - Hard High Path: spiked wall-kick chimney onto crumbling sky-perch under a Tengu bat -> BOMB ARROWS!"""
    r = ctx.r
    w = ctx.width
    if r - 7 < ctx.r_min or w < 16:
        return _v4_breach_tunnel_sprint(ctx)
    r_hi = r - 5
    # Easy low walkway — ZERO pickups!
    ctx.floor(0, w - 1, r)
    ctx.slime(4, w - 4, r)
    # Hard upper spiked wall-kick chimney (`dx=3..7`, archway `r-3..r-1` below so easy walkers pass right under!)
    for rr in range(r_hi, r - 3):
        ctx.put(rr, 3, "%")
        ctx.put(rr, 7, "%")
    if ctx.allow_spikes:
        ctx.wall_spk_inward(r_hi + 1, 6, -1)
    mid = max(9, (8 + w - 4) // 2)
    ctx.crumble(8, min(w - 5, mid - 1), r_hi)
    ctx.deck(mid, min(w - 4, mid + 2), r_hi, thick=1, top="#", fill="%")
    if ctx.allow_spikes and mid + 2 < w - 4:
        ctx.put(r_hi, mid + 3, "^")
        ctx.put(r_hi + 1, mid + 3, "%")
    if ctx.allow_bats:
        ctx.bat(7, w - 4, max(4, r_hi - 2))
    # Hard-path exclusive treasure: Bomb Arrows (75%) or Drill Arrows (25%)!
    ctx.pickup(PUP_BOMB if ctx.rng.random() < 0.75 else PUP_DRILL, mid + 1, r_hi)
    return r


def _v4_split_saw_undercroft(ctx: CtxV4) -> int:
    """Explicit Risk/Reward Split II:
    - Easy High Path: safe upper one-way promenade (NOTHING).
    - Hard Low Path: crumbling floor over spikes swept by a fast buzzsaw -> BOMB / BOLT ARROWS + spring exit!"""
    r = ctx.r
    w = ctx.width
    if r - 5 < ctx.r_min or w < 16:
        return _v4_saw_catwalk_gauntlet(ctx)
    ctx.floor(0, 3, r)
    # Easy high promenade — ZERO pickups!
    ctx.oneway(3, w - 4, r - 3)
    # Hard lower undercroft: crumble pads over spikes + fast buzzsaw + Bomb Arrows + exit spring!
    ctx.pit_spikes(4, w - 5)
    mid = w // 2
    ctx.crumble(5, max(6, mid - 2), r)
    ctx.deck(mid - 1, mid + 1, r, thick=2, top="#", fill="%")
    ctx.crumble(min(w - 6, mid + 2), w - 6, r)
    ctx.spring(w - 5, r)
    ctx.deck(w - 5, w - 5, r, thick=2, top="#", fill="%")
    ctx.saw(5, w - 6, r, speed=2)
    ctx.pickup(PUP_BOMB if ctx.rng.random() < 0.70 else PUP_BOLT, mid, r)
    ctx.floor(w - 4, w - 1, r)
    return r


def _v4_split_firebar_alcove(ctx: CtxV4) -> int:
    """Explicit Risk/Reward Split III:
    - Easy Low Path: open lower bridge (NOTHING).
    - Hard High Path: twin 2-tile islands inside a rotating firebar sweep -> BOMB ARROWS / MIRROR SHIELD!"""
    r = ctx.r
    w = ctx.width
    if r - 7 < ctx.r_min or w < 16:
        return _v4_pendulum_firebar_vault(ctx)
    # Easy low bridge — ZERO pickups!
    ctx.floor(0, w - 1, r)
    r_hi = r - 5
    mid = w // 2
    ctx.spring(3, r)
    ctx.oneway(5, max(6, mid - 2), r_hi)
    ctx.deck(mid, mid + 2, r_hi, thick=1, top="#", fill="%")
    ctx.firebar(mid + 1, r_hi, tame=False)
    ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_BOMB, PUP_SHIELD, PUP_WINGS)), mid + 1, r_hi)
    return r


def _v4_easy_crumble_bridge(ctx: CtxV4) -> int:
    """Easy Level 2/3 intro: wide 3-tile crumbling pads across a gentle shallow valley (no spikes)."""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 3, r)
    # Safe low recovery floor underneath (or shallow pit) — never spikes
    if r <= 18:
        ctx.floor(4, w - 5, min(22, r + 4))
    pos = 5
    while pos + 2 <= w - 6:
        ctx.crumble(pos, min(w - 6, pos + 2), r)
        pos += 5
    ctx.floor(w - 5, w - 1, r)
    ctx.slime(w - 5, w - 2, r)
    return r


def _v4_easy_crumble_steps(ctx: CtxV4) -> int:
    """Easy Level 2/3: gentle 3-tile crumbling staircase climbing up 2-3 rows onto a broad terrace."""
    r = ctx.r
    w = ctx.width
    r_mid = ctx.clamp_r(r - 2)
    r_hi = ctx.clamp_r(r - 3)
    ctx.floor(0, 3, r)
    ctx.crumble(5, 7, r_mid)
    if w >= 17:
        ctx.crumble(10, 12, r_hi)
        ctx.floor(14, w - 1, r_hi)
        ctx.archer(w - 3, r_hi, perch=0)
    else:
        ctx.floor(9, w - 1, r_mid)
        ctx.archer(w - 3, r_mid, perch=0)
        return r_mid
    return r_hi


def _v4_easy_crumble_breach(ctx: CtxV4) -> int:
    """Easy Level 2/3: single crumbling pad onto a wide firing ledge before a destructible '*' brick wall."""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 3, r)
    ctx.crumble(5, 7, r)
    wall_dx = max(12, w - 5)
    ctx.floor(9, w - 1, r)
    if r - 5 >= ctx.r_min:
        ctx.deck(max(10, wall_dx - 2), min(w - 2, wall_dx + 2), r - 5, thick=2, top="#", fill="%")
        for dr in range(1, 4):
            ctx.put(r - dr, wall_dx, "*")
    ctx.slime(wall_dx + 1, w - 1, r)
    return r


def _v4_easy_terrace_hop(ctx: CtxV4) -> int:
    """Easy Level 2/3 breather: gentle rolling stone terraces with an optional upper one-way perch."""
    r = ctx.r
    w = ctx.width
    r_out = ctx.clamp_r(r + (2 if r < 17 else -1))
    mid = w // 2
    ctx.floor(0, mid - 2, r)
    ctx.oneway(mid - 1, mid + 2, ctx.clamp_r(min(r, r_out) - 3))
    ctx.floor(mid, w - 1, r_out)
    ctx.slime(mid + 1, w - 2, r_out)
    if ctx.allow_bats:
        ctx.bat(3, w - 4, max(5, min(r, r_out) - 5))
    return r_out


def _v4_easy_crumble_high_low(ctx: CtxV4) -> int:
    """Easy Level 2/3 dual route: safe lower stone walkway OR upper crumbling sky-bridge with reward!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 4)
    ctx.floor(0, w - 1, r)
    if r - r_hi >= 3 and w >= 16:
        ctx.oneway(2, 4, r - 2)
        ctx.crumble(6, 8, r_hi)
        ctx.crumble(10, 12, r_hi)
        ctx.oneway(13, min(w - 2, 15), r_hi)
        ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_WINGS, PUP_SHIELD)), 14, r_hi)
    ctx.slime(4, w - 4, r)
    return r


def _v4_easy_spring_step(ctx: CtxV4) -> int:
    """Easy Level 3 spring intro: bounce cleanly off a spring up 4 rows onto a broad high terrace!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 4)
    if r - r_hi < 3:
        r = min(21, r + 4)
        r_hi = ctx.clamp_r(r - 4)
    ctx.floor(0, 7, r)
    ctx.spring(5, r)
    ctx.floor(8, w - 1, r_hi)
    ctx.slime(10, w - 3, r_hi)
    return r_hi


def _v4_easy_spring_vault(ctx: CtxV4) -> int:
    """Easy Level 3 spring vault: spring launches gently across a shallow valley onto a wide landing."""
    r = ctx.r
    w = ctx.width
    r_out = ctx.clamp_r(r - 2)
    ctx.floor(0, 5, r)
    ctx.spring(4, r)
    # Safe lower floor in the valley so mistimed bounces are forgiving
    ctx.floor(6, w - 6, min(22, r + 3))
    ctx.oneway(8, w - 6, r_out)
    ctx.floor(w - 5, w - 1, r_out)
    ctx.archer(w - 3, r_out, perch=0)
    return r_out


def _v4_easy_spring_to_crumble(ctx: CtxV4) -> int:
    """Easy Level 3 combo: bounce off a spring onto wide 3-tile crumbling pads leading to a stone ledge!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 4)
    if r - r_hi < 3:
        r = min(21, r + 3)
        r_hi = ctx.clamp_r(r - 3)
    ctx.floor(0, 5, r)
    ctx.spring(4, r)
    ctx.crumble(7, 9, r_hi)
    if w >= 18:
        ctx.crumble(11, 13, r_hi)
        ctx.floor(15, w - 1, r_hi)
    else:
        ctx.floor(11, w - 1, r_hi)
    if ctx.allow_bats:
        ctx.bat(7, w - 4, max(4, r_hi - 3))
    return r_hi


def _v4_easy_dual_spring_alcove(ctx: CtxV4) -> int:
    """Easy Level 3 dual route: safe lower walkway OR spring launch up to a one-way roof with treasure!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 5)
    ctx.floor(0, w - 1, r)
    if r - r_hi >= 4:
        ctx.spring(3, r)
        ctx.oneway(6, w - 5, r_hi)
        ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_BOLT, PUP_SHIELD, PUP_WINGS)), w // 2, r_hi)
        if ctx.allow_bats:
            ctx.bat(6, w - 5, max(4, r_hi - 3))
    ctx.slime(5, w - 4, r)
    return r


# ---------------------------------------------------------------------------
# 12 Grand-Scale Open-Sky Ice Setpieces (Stages 4, 5, 6 — Bold, Spacious, Readable!)
# ---------------------------------------------------------------------------

def _v4_grand_glacier_step(ctx: CtxV4) -> int:
    """Grand open-sky glacial staircase: broad snow plateau -> wide crimson-spiked gap -> elevated glossy ice terrace -> high snow cliff."""
    r = ctx.r
    w = ctx.width
    r_mid = ctx.clamp_r(r - 3)
    r_hi = ctx.clamp_r(r - 5)
    c1 = max(6, w // 3 - 1)
    gap = 4
    c2 = c1 + gap
    c3 = min(w - 6, c2 + max(6, (w - c2) // 2))
    ctx.floor(0, c1 - 1, r)
    ctx.pit_spikes(c1, c2 - 1)
    # Middle glossy ice plateau flanked by snowy grip edges
    ctx.floor(c2, c2 + 1, r_mid)
    if c3 - 2 > c2 + 1:
        ctx.ice_floor(c2 + 2, c3 - 2, r_mid)
    ctx.floor(max(c2 + 1, c3 - 1), c3 - 1, r_mid)
    ctx.floor(c3, w - 1, r_hi)
    ctx.slime(c2 + 1, c3 - 1, r_mid)
    if ctx.allow_archers and w - c3 >= 5:
        ctx.archer(w - 3, r_hi, perch=0)
    # High ceiling 8x16 stalactite cluster over the middle ice terrace (plenty of clearance!)
    if ctx.ceil_r > 0 and c3 - c2 >= 6:
        ctx.ceil_spikes_8x16(c2 + 1, c2 + 3)
    return r_hi


def _v4_grand_ice_valley_bridge(ctx: CtxV4) -> int:
    """Wide open alpine chasm spanned by generous 4-tile crumbling wooden platforms + optional high open-air bridge."""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 5, r)
    ctx.pit_spikes(6, w - 7)
    # Generous 4-tile crumbling wooden sky-pads with comfortable 3-tile gaps
    pos = 8
    while pos + 3 <= w - 8:
        ctx.crumble(pos, min(w - 8, pos + 3), r)
        pos += 7
    if pos < w - 7:
        ctx.crumble(pos, min(w - 7, pos + 2), r)
    ctx.floor(w - 6, w - 1, r)
    if r - 6 >= ctx.r_min + 2 and w >= 24:
        mid = w // 2
        ctx.oneway(mid - 3, mid + 3, r - 6)
        ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_BOLT, PUP_SHIELD)), mid, r - 6)
    if ctx.allow_bats:
        ctx.bat(7, w - 7, max(4, r - 5))
    return r


def _v4_grand_spring_cliff(ctx: CtxV4) -> int:
    """Spacious open-sky spring launch: ONE clear spring on a broad snow apron launching 6 rows UP onto a monumental cliff (ZERO ceiling!)."""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 6)
    if r - r_hi < 4:
        return _v4_grand_glacier_step(ctx)
    launch_end = max(8, w // 2 - 2)
    ctx.floor(0, launch_end, r)
    # Single purposeful spring with wide open sky above it!
    ctx.spring(launch_end - 2, r)
    cliff_start = launch_end + 3
    ctx.pit_spikes(launch_end + 1, cliff_start - 1)
    ctx.floor(cliff_start, w - 1, r_hi)
    if w - cliff_start >= 6:
        ctx.slime(cliff_start + 1, w - 2, r_hi)
    if ctx.allow_bats and r_hi >= 8:
        ctx.bat(launch_end, w - 4, max(4, r_hi - 4))
    return r_hi


def _v4_grand_gondola_chasm(ctx: CtxV4) -> int:
    """Monumental open glacial gorge crossed by a smooth moving gondola with generous dodge air above."""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, 5, r)
    ctx.pit_spikes(6, w - 7)
    ctx.plat(6, w - 7, r, speed=1)
    mid = w // 2
    if ctx.allow_haz and r >= 10:
        ctx.vsaw(mid, max(4, r - 7), min(ctx.w.rows - 3, r + 2), speed=1)
    if ctx.allow_bats and r >= 9:
        ctx.bat(8, w - 8, max(4, r - 6))
    ctx.floor(w - 6, w - 1, r)
    return r


def _v4_grand_glacier_switchback_arch(ctx: CtxV4) -> int:
    """Broad snowy fortress yard with a high wooden sniper overpass (6-tile open clearance!) & a frosted '*' breakable wall."""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, w - 1, r)
    wall_dx = w // 2 + 1
    r_bridge = max(ctx.r_min, r - 6)
    if r - r_bridge >= 5:
        ctx.oneway(5, w - 6, r_bridge)
        # Chunky 2-tile-wide frosty Stage 1-3 cobblestone brick column beneath the 1-way overpass!
        for dr in range(1, r - r_bridge):
            ctx.put(r - dr, wall_dx, "*")
            if wall_dx + 1 < w - 3:
                ctx.put(r - dr, wall_dx + 1, "*")
        if ctx.allow_archers:
            ctx.archer(max(7, wall_dx - 3), r_bridge, perch=0)
        ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_DRILL, PUP_WINGS)), wall_dx + 3, r_bridge)
    if ctx.ceil_r > 0:
        ctx.ceil_spikes_8x16(3, 5)
        ctx.ceil_spikes_8x16(w - 6, w - 4)
    if ctx.allow_ninjas and w - wall_dx >= 7:
        ctx.ninja(w - 3, r)
    else:
        ctx.slime(2, max(6, wall_dx - 2), r)
    return r


def _v4_grand_ice_slide_vault(ctx: CtxV4) -> int:
    """Long gleaming glossy-ice speed runway launching over a wide open crimson-spiked gorge with an aerial Dash Crystal!"""
    r = ctx.r
    w = ctx.width
    gap = 7
    run_end = max(9, (w - gap) // 2 + 1)
    land_start = run_end + gap + 1
    ctx.floor(0, 2, r)
    ctx.ice_floor(3, run_end, r)
    ctx.pit_spikes(run_end + 1, land_start - 1)
    ctx.crystal(run_end + gap // 2 + 1, max(4, r - 3))
    ctx.floor(land_start, w - 1, r)
    if w - land_start >= 6:
        ctx.slime(land_start + 1, w - 2, r)
    if ctx.allow_bats and r >= 9:
        ctx.bat(run_end, land_start, max(4, r - 6))
    return r


def _v4_grand_alpine_elevator(ctx: CtxV4) -> int:
    """Wide open glacial lift chasm: a single committed vertical elevator riding 6-7 tiles up in open sky to a high plateau!"""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 7)
    if r - r_hi < 4:
        return _v4_grand_gondola_chasm(ctx)
    ctx.floor(0, 5, r)
    ctx.pit_spikes(6, 13)
    ctx.vplat(8, r_hi, r, speed=-1)
    ctx.floor(14, w - 1, r_hi)
    if w - 14 >= 8:
        ctx.slime(16, w - 3, r_hi)
    if ctx.allow_archers:
        ctx.archer(w - 3, r_hi, perch=0)
    return r_hi


def _v4_grand_twin_mesa_dash(ctx: CtxV4) -> int:
    """Bold snow-capped ice mesas separated by wide open chasms, crossed with a high Dash Crystal and wide wooden bridge."""
    r = ctx.r
    w = ctx.width
    mid = w // 2
    ctx.floor(0, 4, r)
    ctx.pit_spikes(5, mid - 3)
    ctx.crystal((5 + mid - 3) // 2, max(4, r - 3))
    # Chunky 5-tile central glacial mesa
    ctx.floor(mid - 2, mid + 2, ctx.clamp_r(r - 2))
    ctx.pit_spikes(mid + 3, w - 6)
    # Wide 4-tile crumbling bridge across second chasm
    c2 = (mid + 3 + w - 6) // 2
    ctx.crumble(c2 - 1, min(w - 7, c2 + 2), ctx.clamp_r(r - 1))
    ctx.floor(w - 5, w - 1, r)
    if ctx.allow_bats:
        ctx.bat(6, w - 6, max(4, r - 6))
    return r


def _v4_grand_firebar_sanctuary(ctx: CtxV4) -> int:
    """Grand open alpine shrine plaza with a wide central pedestal and ONE cleanly readable rotating firebar in huge open air."""
    r = ctx.r
    w = ctx.width
    mid = w // 2
    ctx.floor(0, 5, r)
    ctx.pit_spikes(6, w - 7)
    # Bold 5-tile central shrine island
    ctx.deck(mid - 2, mid + 2, r, thick=3, top="#", fill="%")
    ctx.firebar(mid, r + 1, tame=True)
    ctx.floor(w - 6, w - 1, r)
    if r - 7 >= ctx.r_min + 1:
        ctx.oneway(mid - 2, mid + 2, r - 7)
        ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_SHIELD, PUP_BOLT)), mid, r - 7)
    return r


def _v4_grand_ice_stair_descent(ctx: CtxV4) -> int:
    """Sweeping downhill glacial terraces stepping smoothly down 5-6 rows with wide landing zones and open sky."""
    r = ctx.r
    w = ctx.width
    r_mid = ctx.clamp_r(r + 3)
    r_lo = ctx.clamp_r(r + 6)
    q1 = max(7, w // 3)
    q2 = min(w - 7, (2 * w) // 3)
    ctx.floor(0, q1 - 1, r)
    ctx.ice_floor(q1, q2 - 1, r_mid)
    ctx.floor(q2, w - 1, r_lo)
    if ctx.allow_haz and q2 - q1 >= 6:
        ctx.saw(q1 + 1, q2 - 2, r_mid, speed=1)
    if w - q2 >= 6:
        ctx.slime(q2 + 1, w - 2, r_lo)
    if ctx.allow_bats and r >= 8:
        ctx.bat(4, w - 5, max(4, r - 4))
    return r_lo


def _v4_grand_saw_promenade(ctx: CtxV4) -> int:
    """Heroic wide snow viaduct with ONE sweeping buzzsaw and TWO spacious high wooden lookout bridges."""
    r = ctx.r
    w = ctx.width
    ctx.floor(0, w - 1, r)
    # 1-way sweeping ice saw or classic 2-way saw across the spacious snow promenade!
    ctx.saw(6, w - 7, r, speed=1)
    if r - 5 >= ctx.r_min:
        q1 = max(5, w // 3 - 2)
        q2 = min(w - 6, (2 * w) // 3 + 2)
        ctx.oneway(q1, min(w - 5, q1 + 4), r - 5)
        ctx.oneway(max(5, q2 - 4), q2, r - 5)
        ctx.pickup(ctx.rng.choice((PUP_BOMB, PUP_BOLT, PUP_DRILL)), (q1 + q2) // 2, r)
    if ctx.ceil_r > 0:
        mid = w // 2
        ctx.ceil_spikes_8x16(mid - 1, mid + 1)
    if ctx.allow_ninjas and w >= 24:
        ctx.ninja(w - 4, r)
    return r


def _v4_grand_wall_canyon_climb(ctx: CtxV4) -> int:
    """Spacious 8-tile-wide open-sky glacial canyon climb (ZERO wall spikes!) with generous staggered wooden ledges."""
    r = ctx.r
    w = ctx.width
    r_hi = ctx.clamp_r(r - 7)
    if r - r_hi < 4:
        return _v4_grand_glacier_step(ctx)
    c_l = max(6, w // 2 - 5)
    c_r = min(w - 6, c_l + 8)
    ctx.floor(0, c_r - 1, r)
    # Clean tall right cliff wall (smooth crystal face to wall-kick off OR step up generous wooden ledges!)
    ctx.floor(c_r, w - 1, r_hi)
    # Wide 3-tile staggered wooden ledges inside the open 8-tile canyon
    ctx.oneway(c_l + 1, c_l + 3, r - 3)
    ctx.oneway(c_r - 4, c_r - 2, max(r_hi + 1, r - 5))
    if w - c_r >= 5:
        ctx.slime(c_r + 1, w - 2, r_hi)
    if ctx.allow_bats and r_hi >= 7:
        ctx.bat(c_l, w - 4, max(4, r_hi - 3))
    return r_hi


# ---------------------------------------------------------------------------
# Setpiece Registry & Metadata Table for SmartDirector
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SetpieceMeta:
    fn: object
    mech: str        # ICE, WALL, DASH, SPRING, GONDOLA, ELEVATOR, CRUMBLE, ARCHERY, FIREBAR, SAW, STALACTITE, NINJA
    role: str        # precision, vertical, traversal, combat
    dz_pref: int     # -1 = climbs, 0 = flat/rolling, +1 = descends
    base_diff: float # 0.2..0.95 intrinsic intensity
    min_w: int = 15
    ideal_w: int = 19
    crystals: int = 0
    plats: int = 0


SETPIECES_V4: dict[str, SetpieceMeta] = {
    "ice_bumper_rebound":        SetpieceMeta(_v4_ice_bumper_rebound,        "ICE",        "precision",  0, 0.40, 15, 19, 0, 0),
    "ice_hyper_hurdles":         SetpieceMeta(_v4_ice_hyper_hurdles,         "ICE",        "traversal",  0, 0.45, 15, 19, 0, 0),
    "glacial_slope_launch":      SetpieceMeta(_v4_glacial_slope_launch,      "ICE",        "vertical",  -1, 0.50, 16, 20, 0, 0),
    "ricochet_wall_funnel":      SetpieceMeta(_v4_ricochet_wall_funnel,      "WALL",       "vertical",  -1, 0.65, 16, 19, 0, 0),
    "inverted_T_overhang":       SetpieceMeta(_v4_inverted_T_overhang,       "WALL",       "vertical",  -1, 0.70, 17, 20, 1, 0),
    "sunken_spike_well":         SetpieceMeta(_v4_sunken_spike_well,         "WALL",       "precision",  0, 0.60, 17, 20, 1, 0),
    "split_bomb_vault":          SetpieceMeta(_v4_split_bomb_vault,          "WALL",       "precision",  0, 0.68, 16, 20, 0, 0),
    "dash_crystal_slalom":       SetpieceMeta(_v4_dash_crystal_slalom,       "DASH",       "precision", -1, 0.72, 17, 21, 2, 0),
    "abyss_double_dash":         SetpieceMeta(_v4_abyss_double_dash,         "DASH",       "precision",  0, 0.65, 16, 20, 1, 0),
    "low_ceil_hyper_tunnel":     SetpieceMeta(_v4_low_ceil_hyper_tunnel,     "DASH",       "precision",  0, 0.68, 16, 20, 0, 0),
    "twin_spring_catapult":      SetpieceMeta(_v4_twin_spring_catapult,      "SPRING",     "vertical",  -1, 0.52, 15, 19, 0, 0),
    "pinball_saw_alley":         SetpieceMeta(_v4_pinball_saw_alley,         "SPRING",     "precision",  0, 0.62, 16, 20, 0, 0),
    "saw_sync_gondola":          SetpieceMeta(_v4_saw_sync_gondola,          "GONDOLA",    "traversal",  0, 0.58, 17, 21, 0, 1),
    "counter_gondola_transfer":  SetpieceMeta(_v4_counter_gondola_transfer,  "GONDOLA",    "vertical",  -1, 0.64, 18, 22, 0, 2),
    "committed_vplat_shaft":     SetpieceMeta(_v4_committed_vplat_shaft,     "ELEVATOR",   "vertical",  -1, 0.55, 16, 20, 0, 1),
    "dual_vplat_relay":          SetpieceMeta(_v4_dual_vplat_relay,          "ELEVATOR",   "vertical",  -1, 0.72, 18, 22, 1, 2),
    "crumble_elevator_handoff":  SetpieceMeta(_v4_crumble_elevator_handoff,  "ELEVATOR",   "precision", -1, 0.68, 18, 22, 0, 1),
    "crumble_sky_sprint":        SetpieceMeta(_v4_crumble_sky_sprint,        "CRUMBLE",    "precision",  0, 0.54, 15, 19, 0, 0),
    "crumble_stair_ascent":      SetpieceMeta(_v4_crumble_stair_ascent,      "CRUMBLE",    "vertical",  -1, 0.60, 16, 20, 0, 0),
    "breach_tunnel_sprint":      SetpieceMeta(_v4_breach_tunnel_sprint,      "ARCHERY",    "combat",     0, 0.66, 17, 21, 0, 0),
    "air_breach_chasm":          SetpieceMeta(_v4_air_breach_chasm,          "ARCHERY",    "combat",     0, 0.62, 16, 20, 0, 0),
    "archery_sniper_pillars":    SetpieceMeta(_v4_archery_sniper_pillars,    "ARCHERY",    "combat",     0, 0.56, 16, 20, 0, 0),
    "crossfire_battlement":      SetpieceMeta(_v4_crossfire_battlement,      "ARCHERY",    "combat",    +1, 0.58, 17, 21, 0, 0),
    "pendulum_firebar_vault":    SetpieceMeta(_v4_pendulum_firebar_vault,    "FIREBAR",    "precision",  0, 0.70, 16, 21, 0, 0),
    "firebar_stair_descent":     SetpieceMeta(_v4_firebar_stair_descent,     "FIREBAR",    "precision", +1, 0.64, 16, 21, 0, 0),
    "split_firebar_alcove":      SetpieceMeta(_v4_split_firebar_alcove,      "FIREBAR",    "precision",  0, 0.70, 16, 20, 0, 0),
    "saw_catwalk_gauntlet":      SetpieceMeta(_v4_saw_catwalk_gauntlet,      "SAW",        "precision",  0, 0.58, 15, 19, 0, 0),
    "split_saw_undercroft":      SetpieceMeta(_v4_split_saw_undercroft,      "SAW",        "precision",  0, 0.66, 16, 20, 0, 0),
    "vsaw_chimney_weave":        SetpieceMeta(_v4_vsaw_chimney_weave,        "SAW",        "vertical",  -1, 0.66, 16, 20, 0, 0),
    "ceiling_stalactite_ambush": SetpieceMeta(_v4_ceiling_stalactite_ambush, "STALACTITE", "precision",  0, 0.60, 16, 20, 0, 0),
    "ninja_rooftop_chase":       SetpieceMeta(_v4_ninja_rooftop_chase,       "NINJA",      "combat",     0, 0.56, 16, 20, 0, 0),
    "celeste_final_exam":        SetpieceMeta(_v4_celeste_final_exam,        "DASH",       "precision", -1, 0.85, 20, 23, 1, 0),
    # Easy onboarding setpieces for Level 2 (crumble only) and Level 3 (crumble + springs)
    "easy_crumble_bridge":       SetpieceMeta(_v4_easy_crumble_bridge,       "CRUMBLE",    "traversal",  0, 0.24, 15, 18, 0, 0),
    "easy_crumble_steps":        SetpieceMeta(_v4_easy_crumble_steps,        "CRUMBLE",    "vertical",  -1, 0.28, 15, 19, 0, 0),
    "easy_crumble_breach":       SetpieceMeta(_v4_easy_crumble_breach,       "ARCHERY",    "combat",     0, 0.30, 16, 19, 0, 0),
    "easy_terrace_hop":          SetpieceMeta(_v4_easy_terrace_hop,          "ARCHERY",    "traversal",  0, 0.22, 14, 18, 0, 0),
    "easy_crumble_high_low":     SetpieceMeta(_v4_easy_crumble_high_low,     "CRUMBLE",    "precision",  0, 0.28, 16, 19, 0, 0),
    "easy_spring_step":          SetpieceMeta(_v4_easy_spring_step,          "SPRING",     "vertical",  -1, 0.30, 15, 18, 0, 0),
    "easy_spring_vault":         SetpieceMeta(_v4_easy_spring_vault,         "SPRING",     "traversal",  0, 0.32, 16, 19, 0, 0),
    "easy_spring_to_crumble":    SetpieceMeta(_v4_easy_spring_to_crumble,    "SPRING",     "vertical",  -1, 0.36, 16, 20, 0, 0),
    "easy_dual_spring_alcove":   SetpieceMeta(_v4_easy_dual_spring_alcove,   "SPRING",     "precision",  0, 0.34, 15, 19, 0, 0),
    # 12 Grand-Scale Open-Sky Ice Setpieces (Stages 4, 5, 6 — spacious, readable, zero corridor cramp!)
    "grand_glacier_step":            SetpieceMeta(_v4_grand_glacier_step,            "ICE",      "vertical",  -1, 0.40, 22, 26, 0, 0),
    "grand_ice_valley_bridge":       SetpieceMeta(_v4_grand_ice_valley_bridge,       "CRUMBLE",  "traversal",  0, 0.44, 22, 27, 0, 0),
    "grand_spring_cliff":            SetpieceMeta(_v4_grand_spring_cliff,            "SPRING",   "vertical",  -1, 0.46, 22, 26, 0, 0),
    "grand_gondola_chasm":           SetpieceMeta(_v4_grand_gondola_chasm,           "GONDOLA",  "traversal",  0, 0.52, 23, 28, 0, 1),
    "grand_glacier_switchback_arch": SetpieceMeta(_v4_grand_glacier_switchback_arch, "ARCHERY",  "combat",     0, 0.54, 23, 27, 0, 0),
    "grand_ice_slide_vault":         SetpieceMeta(_v4_grand_ice_slide_vault,         "ICE",      "precision",  0, 0.50, 23, 27, 1, 0),
    "grand_alpine_elevator":         SetpieceMeta(_v4_grand_alpine_elevator,         "ELEVATOR", "vertical",  -1, 0.56, 22, 26, 0, 1),
    "grand_twin_mesa_dash":          SetpieceMeta(_v4_grand_twin_mesa_dash,          "DASH",     "precision",  0, 0.58, 23, 27, 1, 0),
    "grand_firebar_sanctuary":       SetpieceMeta(_v4_grand_firebar_sanctuary,       "FIREBAR",  "precision",  0, 0.60, 23, 27, 0, 0),
    "grand_ice_stair_descent":       SetpieceMeta(_v4_grand_ice_stair_descent,       "ICE",      "traversal", +1, 0.46, 22, 26, 0, 0),
    "grand_saw_promenade":           SetpieceMeta(_v4_grand_saw_promenade,           "SAW",      "precision",  0, 0.56, 23, 27, 0, 0),
    "grand_wall_canyon_climb":       SetpieceMeta(_v4_grand_wall_canyon_climb,       "WALL",     "vertical",  -1, 0.56, 22, 26, 0, 0),
}

SETPIECE_ROLES_V4: dict[str, str] = {k: m.role for k, m in SETPIECES_V4.items()}

# Complementary mechanic flow pairs rewarded by SmartDirector (+1.8 synergy bonus)
_SYNERGY_PAIRS: set[tuple[str, str]] = {
    ("ICE", "SPRING"),
    ("SPRING", "DASH"),
    ("DASH", "ARCHERY"),
    ("ARCHERY", "CRUMBLE"),
    ("WALL", "GONDOLA"),
    ("GONDOLA", "SAW"),
    ("ELEVATOR", "CRUMBLE"),
    ("STALACTITE", "FIREBAR"),
    ("FIREBAR", "WALL"),
    ("NINJA", "ARCHERY"),
    ("CRUMBLE", "DASH"),
    ("SAW", "SPRING"),
}


# ---------------------------------------------------------------------------
# CampaignMemory & SmartDirector (Intelligent Setpiece Selection)
# ---------------------------------------------------------------------------

@dataclass
class CampaignMemory:
    """Extracts global chunk & bigram usage directly from `history` fingerprints."""
    chunk_uses: dict[str, float] = field(default_factory=dict)
    seen_bigrams: set[str] = field(default_factory=set)
    seen_openers: set[str] = field(default_factory=set)

    @staticmethod
    def from_history(hist_fps: list[StageFingerprint]) -> "CampaignMemory":
        mem = CampaignMemory()
        for fp in hist_fps:
            n = max(1, fp.n_chunks)
            for ch_name, frac in fp.chunk_hist.items():
                mem.chunk_uses[ch_name] = mem.chunk_uses.get(ch_name, 0.0) + frac * n
            for bg in fp.bigrams.keys():
                mem.seen_bigrams.add(bg)
                first = bg.split(">", 1)[0]
                if not mem.seen_openers:
                    mem.seen_openers.add(first)
        return mem


class SmartDirector:
    """Contextual setpiece director combining Pacing Waves, Mechanic Synergy,
    Elevation Steering (`dz_pref`), Thesis Identity, and Global CampaignMemory."""

    def __init__(
        self,
        rng: random.Random,
        thesis_mechs: tuple[str, ...],
        allowed_pool: list[str],
        memory: CampaignMemory,
        need_firebar: bool = False,
    ):
        self.rng = rng
        self.thesis_mechs = thesis_mechs
        self.pool = list(allowed_pool)
        self.memory = memory
        self.need_firebar = need_firebar
        self.local_counts: dict[str, int] = {}
        self.prev_name: str = ""
        self.prev_mech: str = ""
        self.firebar_placed: bool = False
        self.step_idx: int = 0

    @staticmethod
    def _pacing_target(progress: float, camp_d: float) -> float:
        """5-beat pacing wave: INTRO (0.0..0.2) -> BUILD (0.2..0.5) -> PEAK (0.5..0.7) -> BREATHER (0.7..0.82) -> CLIMAX (0.82..1.0)."""
        if progress < 0.20:
            wave = 0.42
        elif progress < 0.50:
            wave = 0.58
        elif progress < 0.70:
            wave = 0.78
        elif progress < 0.82:
            wave = 0.50  # short breather right around the checkpoint!
        else:
            wave = 0.88  # pre-boss / pre-portal climax!
        return min(0.95, 0.35 * camp_d + 0.65 * wave)

    def pick(
        self,
        width_avail: int,
        progress: float,
        camp_d: float,
        want_dz: int = 0,
        crystals_left: int = 99,
        plats_left: int = 99,
    ) -> str:
        # Guarantee firebar when required by late-stage rule
        if self.need_firebar and not self.firebar_placed and progress >= 0.35:
            fb_cands = [
                p for p in self.pool
                if SETPIECES_V4[p].mech == "FIREBAR"
                and SETPIECES_V4[p].min_w <= width_avail
                and SETPIECES_V4[p].crystals <= crystals_left
                and SETPIECES_V4[p].plats <= plats_left
            ]
            if fb_cands:
                choice = self.rng.choice(fb_cands)
                self._record(choice)
                return choice

        target_diff = self._pacing_target(progress, camp_d)
        scored: list[tuple[float, str]] = []
        for name in self.pool:
            meta = SETPIECES_V4[name]
            if meta.min_w > width_avail or meta.crystals > crystals_left or meta.plats > plats_left:
                continue
            if name == self.prev_name:
                continue
            score = 0.0
            # 1. Stage thesis identity bonus
            if meta.mech in self.thesis_mechs:
                score += 2.6 if meta.mech == self.thesis_mechs[0] else 1.7
            # 2. Mechanic contrast & synergy (never spam the same primary mechanic twice in a row)
            if meta.mech == self.prev_mech:
                score -= 4.2
            elif (self.prev_mech, meta.mech) in _SYNERGY_PAIRS:
                score += 1.8
            # 3. Local repetition penalty (scaled gently for marathon multi-tier zones)
            loc = self.local_counts.get(name, 0)
            if loc >= 3:
                score -= 9.5
            elif loc == 2:
                score -= 5.2
            elif loc == 1:
                score -= 2.6
            # 4. Global CampaignMemory novelty bonus & forbidden bigram guard!
            score -= 0.85 * self.memory.chunk_uses.get(name, 0.0)
            if self.prev_name and f"{self.prev_name}>{name}" in self.memory.seen_bigrams:
                score -= 12.0
            if self.step_idx == 0 and name in self.memory.seen_openers:
                score -= 3.0
            # 5. Elevation steering (`want_dz`: -1 climb, 0 flat, +1 descend)
            if want_dz < 0:
                score += 2.4 if meta.dz_pref < 0 else (-1.5 if meta.dz_pref > 0 else 0.0)
            elif want_dz > 0:
                score += 2.4 if meta.dz_pref > 0 else (-1.2 if meta.dz_pref < 0 else 0.0)
            # 6. Pacing wave fit
            score -= 2.2 * abs(meta.base_diff - target_diff)
            # Small controlled exploration jitter
            score += self.rng.uniform(-0.55, 0.55)
            scored.append((score, name))

        if not scored:
            fallback = [
                p for p in self.pool
                if SETPIECES_V4[p].crystals <= crystals_left and SETPIECES_V4[p].plats <= plats_left and p != self.prev_name
            ] or [
                p for p in ("crumble_sky_sprint", "twin_spring_catapult", "pinball_saw_alley", "breach_tunnel_sprint")
                if p != self.prev_name
            ]
            choice = self.rng.choice(fallback)
        else:
            scored.sort(reverse=True)
            # Softmax-like top-2 tournament so different attempts explore distinct high-scoring plans
            top_k = scored[: min(2, len(scored))]
            if len(top_k) == 2 and top_k[0][0] - top_k[1][0] < 0.9 and self.rng.random() < 0.35:
                choice = top_k[1][1]
            else:
                choice = top_k[0][1]

        self._record(choice)
        return choice

    def _record(self, name: str) -> None:
        meta = SETPIECES_V4[name]
        self.local_counts[name] = self.local_counts.get(name, 0) + 1
        self.prev_name = name
        self.prev_mech = meta.mech
        if meta.mech == "FIREBAR":
            self.firebar_placed = True
        self.step_idx += 1


# ---------------------------------------------------------------------------
# Tall Arena / Portal Stampers (Summit, Mid-Sky, OR Abyss!)
# ---------------------------------------------------------------------------

def _stamp_v4_tall_endpoint(
    w: WorldV4,
    floor_row: int,
    arena_c0: int,
    portal: bool,
    boss_chamber_idx: int,
) -> int:
    """Stamp either a 32-col Boss Chamber OR a 14-col Zone-0 Portal Shrine at ANY
    target `floor_row` (`25` Summit, `28..33` Mid-Sky, or `rows-5` Abyss!), leaving
    rows outside the chamber box (`< r_top - 1` or `> floor_row + 3`) intact so
    full-width multi-tier gameplay tunnels can run above OR below the chamber!
    """
    cols, rows = w.cols, w.rows
    if not portal:
        floor_row = max(25, min(rows - 5, floor_row))
        r_top = floor_row - 22  # dr=22 of 26-row BOSS_CHAMBERS is the main floor
        box_lo = max(1, r_top - 1)
        box_hi = min(rows - 1, floor_row + 2)
        for r in range(box_lo, box_hi + 1):
            for c in range(arena_c0, cols):
                w.put(r, c, "%" if (r <= r_top or r >= floor_row) else ".")
        tmpl = BOSS_CHAMBERS[boss_chamber_idx]
        for dr in range(ARENA_ROWS):
            rr = r_top + dr
            if 1 <= rr < rows:
                for dx, ch in enumerate(tmpl[dr]):
                    if arena_c0 + dx < cols:
                        if dr > 22 and ch == ".":
                            w.put(rr, arena_c0 + dx, "%")
                        else:
                            w.put(rr, arena_c0 + dx, ch)
        for c in range(arena_c0, cols):
            w.put(1, c, "%")
            w.put(rows - 1, c, "%")
        w.wall(cols - 1, 1, rows - 1, ch="%")
        # Generous 6-tile entrance doorway on the left wall directly above floor_row
        w.clear_rect(arena_c0 - 1, arena_c0 + 1, max(2, floor_row - 6), floor_row - 1)
        return floor_row

    # Zone 0 Portal Shrine at ANY altitude (Summit r=14..18, Mid-Sky r=24..34, Valley r=44..47)
    floor_row = max(13, min(rows - 6, floor_row))
    w.clear_rect(arena_c0 - 2, cols - 2, max(2, floor_row - 8), floor_row - 1)
    w.deck(arena_c0 - 2, cols - 2, floor_row, thick=3, top="#", fill="%")
    w.wall(cols - 1, 1, rows - 1, ch="%")
    pc = cols - 7
    w.put(floor_row - 2, pc, "O")
    if floor_row - 5 >= 2:
        for dx, ch in enumerate("TMMMR"):
            w.put(floor_row - 5, pc - 2 + dx, ch)
        for dr in (1, 2, 3, 4):
            w.put(floor_row - dr, pc - 2, "P")
            w.put(floor_row - dr, pc + 2, "P")
    return floor_row


def _seal_tier_deck(
    w: WorldV4,
    c0: int,
    c1: int,
    r_tier_top: int,
    r_deck: int,
    spike_c0: int | None = None,
) -> None:
    """Stamp a 2-tile-thick solid separator deck at `r_deck..r_deck+1` across `c0..c1`
    (when `c0 <= 1`, fills solid `%` cliff across `c=0..7, r=1..r_deck+1` so no fake
    standable ledge exists above `SPAWN` and `c=0` cannot be wall-jumped!), and line open
    chasms (`spike_c0..c1`) with lethal `^` floor spikes at `r_deck - 1`."""
    a, b = max(1, min(c0, c1)), min(w.cols - 2, max(c0, c1))
    w.deck(a, b, r_deck, thick=2, top="%", fill="%")
    if c0 <= 1:
        for rr in range(1, min(w.rows, r_deck + 2)):
            for cc in range(0, 8):
                w.put(rr, cc, "%")
    if spike_c0 is not None and 3 <= r_deck < w.rows - 1:
        rt = max(2, r_tier_top)
        for cc in range(max(a, spike_c0), b + 1):
            has_perm_floor = any(w.get(rr, cc) in ("#", "%", "/", "\\", "I") for rr in range(rt, r_deck))
            if not has_perm_floor and w.get(r_deck - 1, cc) == ".":
                w.put(r_deck - 1, cc, "^")


def _top_up_enemies(w: WorldV4, c_max: int, target_en: int) -> None:
    """Ensure combat richness if pure-parkour setpieces spawned fewer than `target_en` foes."""
    if len(w.enemies) >= target_en:
        return
    used_cols = [e.x // 8 for e in w.enemies]
    for r in range(6, w.rows - 2):
        c = 14
        while c < c_max - 8 and len(w.enemies) < target_en:
            if (
                all(w.get(r, cc) in ("#", "I", "=") and w.get(r - 1, cc) == "." and w.get(r - 2, cc) == "." for cc in range(c, c + 5))
                and all(abs(c + 2 - uc) >= 12 for uc in used_cols)
            ):
                w.slime(c, c + 4, r)
                used_cols.append(c + 2)
                c += 14
            else:
                c += 2
    # Fallback high-altitude Tengu bats if terrain is pure crumble/springs
    bc = 18
    while len(w.enemies) < target_en and bc + 10 < c_max:
        if all(abs(bc + 4 - uc) >= 10 for uc in used_cols):
            w.bat(bc, bc + 8, 6 if w.flat else max(6, w.rows // 3))
            used_cols.append(bc + 4)
        bc += 18


def _prune(lst: list, cap: int) -> list:
    if len(lst) <= cap:
        return lst
    step = len(lst) / cap
    return [lst[int(i * step)] for i in range(cap)]


def _prune_hazards(lst: list[HazardSpec], cap: int) -> list[HazardSpec]:
    if len(lst) <= cap:
        return lst
    # Moving platforms (HZ_PLAT / HZ_VPLAT) are reachability-critical; preserve ALL of them first!
    plats = [h for h in lst if h.kind in (HZ_PLAT, HZ_VPLAT)]
    fbs = [h for h in lst if h.kind == HZ_FIREBAR]
    geys = [h for h in lst if h.kind == HZ_GEYSER]
    other = [h for h in lst if h.kind not in (HZ_PLAT, HZ_VPLAT, HZ_FIREBAR, HZ_GEYSER)]
    if len(plats) >= cap:
        return plats[:cap]
    rem = cap - len(plats)
    if len(fbs) >= rem:
        return plats + _prune(fbs, rem)
    rem2 = rem - len(fbs)
    if len(geys) >= rem2:
        return plats + fbs + _prune(geys, rem2)
    return plats + fbs + geys + _prune(other, rem2 - len(geys))


def _inject_biome_geysers(w: WorldV4, stage_idx: int, max_col: int, rng: random.Random) -> None:
    """Inject 2-3 timed Ice, Hell, or Heaven Light Geyser hazards (HZ_GEYSER=6) onto clean solid ledges
    in Ice (Stages 4-6), Hell (Stages 7-9), and Heaven/Paradise (Stages 10-12) stages."""
    if stage_idx < 3:
        return
    # Reserve slots while respecting moving platforms & firebars within MAX_HAZARDS=8
    locked = sum(1 for h in w.hazards if h.kind in (HZ_PLAT, HZ_VPLAT, HZ_FIREBAR))
    avail = MAX_HAZARDS - locked
    if avail <= 0:
        return
    want = min(3 if w.flat else 2, avail)
    solid_ch = ("#", "=", "I")
    cands: list[tuple[int, int, int]] = []  # (col, floor_row, max_headroom)
    c_hi = min(max_col - 8, w.cols - 8)
    for r in range(8, w.rows - 1):
        row_s = w.cv[r]
        for c in range(18, c_hi, 2):
            # Need 6-tile solid platform [c-2..c+3] with clean air above flanks for fair approach/landing
            if any(row_s[cc] not in solid_ch for cc in range(c - 2, c + 4)):
                continue
            if any(w.cv[r - 1][cc] != "." or w.cv[r - 2][cc] != "." for cc in range(c - 2, c + 4)):
                continue
            # Measure clear vertical headroom above the 2-col vent [c..c+1]
            head = 0
            for dr in range(1, 7):
                if r - dr >= 2 and w.cv[r - dr][c] == "." and w.cv[r - dr][c + 1] == ".":
                    head = dr
                else:
                    break
            if head < 5:
                continue
            gx, gy = c * 8, 24 + r * 8
            # Don't overlap existing hazards or closely crowd an enemy spawn
            if any(abs(h.x - gx) < 28 and abs(h.y - gy) < 40 for h in w.hazards):
                continue
            cands.append((c, r, 6 if head >= 6 else 5))
    if not cands:
        return
    # Spread chosen geysers evenly across the zone (with staggered eruption phases!)
    rng.shuffle(cands)
    cands.sort(key=lambda t: (t[0] // max(24, c_hi // max(1, want + 1)), abs(t[1] - (w.rows // 2))))
    placed: list[tuple[int, int]] = []
    phases = (0, 64, 32, 96)
    for c, r, ht in cands:
        if len(placed) >= want:
            break
        if any(abs(c - pc) < 20 and abs(r - pr) < 10 for pc, pr in placed):
            continue
        w.geyser(c, r, phase=phases[len(placed) & 3], peak_tiles=ht)
        placed.append((c, r))


def _pick_checkpoint_v4(
    grid: TileGrid,
    val: object,
    boss_col: int,
    hazards: list[HazardSpec],
    enemies: list[EnemySpec],
    target_prog: float = 0.78,
) -> tuple[int, int] | None:
    """Place the single Zone-1 checkpoint strictly along the validated main route
    near `target_prog` (~20s before the boss), never on an early lower-tier side ledge!"""
    from .physics import COL_SOLID, COL_SPIKE
    from .common import _hz_near_cx
    spine_pos: dict[tuple[int, int, int], float] = {}
    n_edges = max(1, len(val.path_edges))
    for idx, edge in enumerate(val.path_edges):
        k = (edge.dst.row, edge.dst.c_start, edge.dst.c_end)
        if k not in spine_pos:
            spine_pos[k] = (idx + 1) / float(n_edges)

    cand_chk: list[tuple[int, int, float, int, int]] = []
    for li in val.visited_indices:
        ld = val.ledges[li]
        if ld.c_end < 12 or ld.c_start > boss_col - 6 or ld.row < 6:
            continue
        k = (ld.row, ld.c_start, ld.c_end)
        on_spine_pen = 0 if k in spine_pos else 1
        prog = spine_pos.get(k, min(0.92, max(0.08, ld.c_start / max(1, boss_col))))
        for c in range(max(10, ld.c_start + 1), min(boss_col - 4, ld.c_end - 1) + 1):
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
            cand_chk.append((on_spine_pen, kind_pen, abs(prog - target_prog), cx, cy))
    if not cand_chk:
        return None
    cand_chk.sort()
    return cand_chk[0][3], cand_chk[0][4]


def _find_star_wall_clusters(grid: TileGrid) -> list[tuple[int, int, int, int]]:
    """Group all destructible '*' tiles into nearby clusters (c_min, c_max, r_min, r_max)."""
    star_cells = [
        (r_i, c_i)
        for r_i in range(grid.nrows)
        for c_i in range(grid.cols)
        if grid.tile_at_rc(r_i, c_i) == "*"
    ]
    wall_clusters: list[tuple[int, int, int, int]] = []
    if not star_cells:
        return wall_clusters
    unvisited = set(star_cells)
    while unvisited:
        seed_rc = min(unvisited)
        stack = [seed_rc]
        unvisited.remove(seed_rc)
        comp = []
        while stack:
            cr, cc = stack.pop()
            comp.append((cr, cc))
            for nr, nc in list(unvisited):
                if abs(nr - cr) <= 4 and abs(nc - cc) <= 4:
                    unvisited.remove((nr, nc))
                    stack.append((nr, nc))
        r_min = min(r_i for r_i, _ in comp)
        r_max = max(r_i for r_i, _ in comp)
        c_min = min(c_i for _, c_i in comp)
        c_max = max(c_i for _, c_i in comp)
        wall_clusters.append((c_min, c_max, r_min, r_max))
    wall_clusters.sort(key=lambda b: (b[0], b[2]))
    return wall_clusters


def _enforce_hard_path_rewards(
    pickups: list[PickupSpec],
    grid: TileGrid,
    val: object,
    boss_col: int,
    hazards: list[HazardSpec],
    enemies: list[EnemySpec],
    camp_d: float,
    need_heart: bool,
    rng: random.Random,
) -> tuple[list[PickupSpec], str | None]:
    """Enforce the Risk/Reward Dual-Path Contract:
    1. Whenever two parallel reachable routes exist in the same column/room band (`4 <= |dr| <= 9`),
       the EASY route gets NOTHING and the HARD route gets a nice reward (e.g. Bomb Arrows!).
    2. Guaranteed Zone-1 Heart & bonus special arrows are placed on optional off-spine branches
       or high-danger narrow perches rather than safe flat walkways."""
    from .physics import COL_ONEWAY, COL_SOLID, COL_SPIKE

    crystals = [p for p in pickups if p.kind == PUP_CRYSTAL]
    rewards = [p for p in pickups if p.kind != PUP_CRYSTAL]

    spine_keys = {(t.dst.row, t.dst.c_start, t.dst.c_end) for t in val.path_edges}
    if val.path_edges:
        s0 = val.path_edges[0].src
        spine_keys.add((s0.row, s0.c_start, s0.c_end))

    reach_ledges = [
        val.ledges[li]
        for li in val.visited_indices
        if val.ledges[li].c_end >= 10 and val.ledges[li].c_start < max(18, boss_col - 4) and val.ledges[li].row >= 4
    ]

    def _ledge_danger(ld) -> float:
        k = (ld.row, ld.c_start, ld.c_end)
        sc = 3.6 if k not in spine_keys else 0.0
        w_ld = ld.c_end - ld.c_start + 1
        if w_ld <= 4:
            sc += 1.8
        elif w_ld <= 7:
            sc += 0.9
        elif w_ld >= 14:
            sc -= 1.0
        lx = ((ld.c_start + ld.c_end) * 4)
        ly = 24 + ld.row * 8 - 8
        if any(h.kind in (HZ_SAW, HZ_VSAW, HZ_FIREBAR) and abs(h.x - lx) <= 56 and abs(h.y - ly) <= 40 for h in hazards):
            sc += 2.4
        if any(e.kind in (EN_NINJA, EN_ARCHER, EN_BAT) and abs(e.x - lx) <= 56 and abs(e.y - ly) <= 36 for e in enemies):
            sc += 1.4
        for cc in range(max(1, ld.c_start - 1), min(grid.cols - 1, ld.c_end + 2)):
            if grid.tile_at_rc(ld.row, cc) in ("C", "I"):
                sc += 1.2
                break
        for rr in range(max(1, ld.row - 3), min(grid.nrows - 1, ld.row + 3)):
            for cc in range(max(1, ld.c_start - 2), min(grid.cols - 1, ld.c_end + 3)):
                if grid.tile_at_rc(rr, cc) in ("^", "v", "<", ">"):
                    sc += 1.5
                    return sc
        return sc

    def _spot_on_ledge(ld, used_x: set[int]) -> tuple[int, int] | None:
        pr = ld.row - 2
        if pr < 2:
            return None
        mid = (ld.c_start + ld.c_end) // 2
        cols_order = sorted(range(max(2, ld.c_start), min(grid.cols - 3, ld.c_end) + 1), key=lambda c: abs(c - mid))
        for cc in cols_order:
            px = cc * 8
            if any(abs(px - ux) < 16 for ux in used_x):
                continue
            if grid.col_at_rc(pr, cc) >= COL_SPIKE or grid.col_at_rc(pr + 1, cc) >= COL_SPIKE:
                continue
            if any(grid.col_at_rc(pr + dr, cc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)):
                return px, 24 + pr * 8
        return None

    dangers = {id(ld): _ledge_danger(ld) for ld in reach_ledges}
    harder_twin: dict[int, object] = {}
    for ld in reach_ledges:
        best_other = None
        best_d = dangers[id(ld)] + 1.4
        for other in reach_ledges:
            if other is ld:
                continue
            if not (3 <= abs(ld.row - other.row) <= 9):
                continue
            ov = min(ld.c_end, other.c_end) - max(ld.c_start, other.c_start)
            if ov >= -2 and dangers[id(other)] >= best_d:
                best_d = dangers[id(other)]
                best_other = other
        if best_other is not None:
            harder_twin[id(ld)] = best_other

    # 0. Guarantee a Bomb Arrow (PUP_BOMB) closely next to every destructible '*' wall cluster!
    wall_clusters = _find_star_wall_clusters(grid)

    used_xy: list[tuple[int, int]] = [(p.x, p.y) for p in crystals]
    wall_bombs: list[PickupSpec] = []

    all_visited_ledges = [
        val.ledges[li]
        for li in val.visited_indices
        if val.ledges[li].c_end >= 4 and val.ledges[li].row >= 4
    ]

    def _spot_near_wall(c_min: int, c_max: int, r_min: int, r_max: int) -> tuple[int, int] | None:
        best: tuple[float, int, int] | None = None
        for max_dx, max_dy in ((12, 6), (18, 9)):
            for ld in all_visited_ledges:
                if abs(ld.row - (r_max + 1)) > max_dy:
                    continue
                pr = ld.row - 2
                if pr < 2:
                    continue
                lo_c = max(2, ld.c_start, c_min - max_dx)
                hi_c = min(grid.cols - 3, ld.c_end, c_max + max_dx)
                for cc in range(lo_c, hi_c + 1):
                    dx_w = (c_min - cc) if cc < c_min else ((cc - c_max) if cc > c_max else 0)
                    if dx_w < 2 or dx_w > max_dx:
                        continue
                    px, py = cc * 8, 24 + pr * 8
                    if any(abs(px - ux) < 12 and abs(py - uy) < 12 for ux, uy in used_xy):
                        continue
                    if grid.col_at_rc(pr, cc) >= COL_SPIKE or grid.col_at_rc(pr + 1, cc) >= COL_SPIKE:
                        continue
                    if not any(grid.col_at_rc(pr + dr, cc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)):
                        continue
                    # Prefer spots just before the wall (3..6 tiles away) on the same vertical level
                    side_pen = 0.0 if cc < c_min else 0.75
                    dist_pen = abs(dx_w - 4) + 1.5 * abs(ld.row - (r_max + 1)) + side_pen
                    if best is None or dist_pen < best[0]:
                        best = (dist_pen, px, py)
            if best is not None:
                return best[1], best[2]
        # Grid fallback if wall sits on a side ledge not in visited_indices
        for rr in range(max(2, r_min - 4), min(grid.nrows - 2, r_max + 3)):
            for cc in range(max(2, c_min - 12), min(grid.cols - 3, c_max + 12) + 1):
                dx_w = (c_min - cc) if cc < c_min else ((cc - c_max) if cc > c_max else 0)
                if dx_w < 2 or dx_w > 12:
                    continue
                px, py = cc * 8, 24 + rr * 8
                if any(abs(px - ux) < 12 and abs(py - uy) < 12 for ux, uy in used_xy):
                    continue
                if grid.col_at_rc(rr, cc) >= COL_SPIKE or grid.col_at_rc(rr + 1, cc) >= COL_SPIKE:
                    continue
                if not any(grid.col_at_rc(rr + dr, cc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 5)):
                    continue
                side_pen = 0.0 if cc < c_min else 0.75
                dist_pen = abs(dx_w - 4) + 1.5 * abs(rr - max(2, r_max - 1)) + side_pen
                if best is None or dist_pen < best[0]:
                    best = (dist_pen, px, py)
        return (best[1], best[2]) if best is not None else None

    for c_min, c_max, r_min, r_max in wall_clusters:
        c_mid = (c_min + c_max) // 2
        r_mid = (r_min + r_max) // 2
        if any(
            abs((wb.x >> 3) - c_mid) <= 12 and abs(((wb.y - 24) >> 3) - r_mid) <= 6
            for wb in wall_bombs
        ):
            continue
        sp = _spot_near_wall(c_min, c_max, r_min, r_max)
        if sp is not None:
            wall_bombs.append(PickupSpec(PUP_BOMB, sp[0], sp[1]))
            used_xy.append(sp)

    # 1. Strip any reward accidentally sitting on the easy side of a 2-path split & move to hard twin!
    used_x = {p.x for p in crystals} | {p.x for p in wall_bombs}
    kept_rewards: list[PickupSpec] = []
    for p in rewards:
        if any(abs(p.x - ux) < 16 and abs(p.y - uy) < 16 for ux, uy in used_xy):
            continue
        pc = p.x >> 3
        pr = (p.y - 24) >> 3
        host = next(
            (ld for ld in reach_ledges if ld.c_start - 1 <= pc <= ld.c_end + 1 and 1 <= ld.row - pr <= 5),
            None,
        )
        if host is not None and id(host) in harder_twin:
            twin = harder_twin[id(host)]
            sp = _spot_on_ledge(twin, used_x)
            if sp is not None:
                kind = p.kind if p.kind == PUP_HEART else PUP_BOMB
                kept_rewards.append(PickupSpec(kind, sp[0], sp[1]))
                used_x.add(sp[0])
            # Easy path gets NOTHING!
            continue
        if grid.col_at_rc(pr, pc) < COL_SPIKE and any(
            grid.col_at_rc(pr + dr, pc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)
        ):
            kept_rewards.append(p)
            used_x.add(p.x)

    # Rank all non-easy-bypass reachable ledges from HARDEST to easiest for guaranteed/bonus rewards
    hard_cands = sorted(
        [ld for ld in reach_ledges if id(ld) not in harder_twin],
        key=lambda ld: dangers[id(ld)],
        reverse=True,
    )
    all_cands = hard_cands + [ld for ld in reach_ledges if id(ld) in harder_twin]

    def _pick_hard_spot(cands) -> tuple[int, int] | None:
        for ld in cands:
            sp = _spot_on_ledge(ld, used_x)
            if sp is not None:
                return sp
        return None

    # 2. Reward unrewarded hard parallel branches with Bomb/Drill/Bolt Arrows when pickup budget allows!
    hard_twins_unique = []
    seen_tw = set()
    for tw in harder_twin.values():
        if id(tw) not in seen_tw:
            seen_tw.add(id(tw))
            hard_twins_unique.append(tw)
    hard_twins_unique.sort(key=lambda ld: dangers[id(ld)], reverse=True)
    for tw in hard_twins_unique:
        if len(crystals) + len(wall_bombs) + len(kept_rewards) >= MAX_PICKUPS - (1 if (need_heart and not any(r.kind == PUP_HEART for r in kept_rewards)) else 0):
            break
        sp = _spot_on_ledge(tw, used_x)
        if sp is not None:
            kept_rewards.append(PickupSpec(rng.choice((PUP_BOMB, PUP_BOMB, PUP_DRILL, PUP_BOLT)), sp[0], sp[1]))
            used_x.add(sp[0])

    # 3. Guarantee Heart on Zone 1 (placed on a hard branch / high-skill perch!)
    if need_heart and not any(r.kind == PUP_HEART for r in kept_rewards):
        sp = _pick_hard_spot(hard_cands) or _pick_hard_spot(all_cands)
        if sp is not None:
            kept_rewards.append(PickupSpec(PUP_HEART, sp[0], sp[1]))
            used_x.add(sp[0])
        elif kept_rewards:
            kept_rewards[-1] = PickupSpec(PUP_HEART, kept_rewards[-1].x, kept_rewards[-1].y)
        else:
            return pickups, "No standable ledge found for guaranteed heart pickup"

    # 4. Ensure late Zone-1 stages have >= 2 total pickups (rewarding hardest remaining branch with Bomb/Bolt!)
    while need_heart and camp_d >= 0.40 and len(crystals) + len(wall_bombs) + len(kept_rewards) < 2:
        sp = _pick_hard_spot(hard_cands) or _pick_hard_spot(all_cands)
        if sp is None:
            break
        kept_rewards.append(PickupSpec(PUP_BOMB, sp[0], sp[1]))
        used_x.add(sp[0])

    # Keep crystals, wall-adjacent Bomb Arrows, and Heart ahead of optional bonus rewards
    hearts = [p for p in kept_rewards if p.kind == PUP_HEART]
    other_rewards = [p for p in kept_rewards if p.kind != PUP_HEART]
    if need_heart and hearts:
        wb_cap = max(0, MAX_PICKUPS - len(crystals) - 1)
        wb_keep = wall_bombs if len(wall_bombs) <= wb_cap else _prune(wall_bombs, wb_cap) if wb_cap > 0 else []
        out = (crystals + wb_keep + hearts[:1] + other_rewards)[:MAX_PICKUPS]
    else:
        wb_cap = max(0, MAX_PICKUPS - len(crystals))
        wb_keep = wall_bombs if len(wall_bombs) <= wb_cap else _prune(wall_bombs, wb_cap) if wb_cap > 0 else []
        out = (crystals + wb_keep + hearts + other_rewards)[:MAX_PICKUPS]
    for p in out:
        pc, pr = p.x >> 3, (p.y - 24) >> 3
        if grid.col_at_rc(pr, pc) >= COL_SPIKE:
            return out, "Pickup embedded in solid/spike"
        if p.kind != PUP_CRYSTAL and not any(grid.col_at_rc(pr + dr, pc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)):
            return out, "Pickup missing standable ledge below"
    return out, None


def _prune_pickups(
    lst: list[PickupSpec],
    cap: int,
    grid: TileGrid | None = None,
    need_heart: bool = False,
) -> list[PickupSpec]:
    if grid is not None:
        from .physics import COL_ONEWAY, COL_SOLID, COL_SPIKE
        clean: list[PickupSpec] = []
        for p in lst:
            pc = p.x >> 3
            pr = (p.y - 24) >> 3
            if grid.col_at_rc(pr, pc) >= COL_SPIKE:
                continue
            if p.kind != PUP_CRYSTAL and not any(
                grid.col_at_rc(pr + dr, pc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)
            ):
                continue
            clean.append(p)
        lst = clean
    crystals = [p for p in lst if p.kind == PUP_CRYSTAL]
    other = [p for p in lst if p.kind != PUP_CRYSTAL]
    n_walls = len(_find_star_wall_clusters(grid)) if grid is not None else 0
    reserve = min(cap, (1 if need_heart else 0) + n_walls)
    max_crystals = max(0, cap - max(1, reserve))
    if len(crystals) > max_crystals:
        crystals = [] if max_crystals <= 0 else _prune(crystals, max_crystals)
    rem = cap - len(crystals)
    if len(other) > rem:
        other = [] if rem <= 0 else _prune(other, rem)
    return crystals + other


# ---------------------------------------------------------------------------
# Pure Transition Connectors (NO redundant vplat + static platform mixing!)
# ---------------------------------------------------------------------------

def _pure_wall_spring_climb(w: WorldV4, rng: random.Random, c0: int, c1: int, r_from: int, r_to: int, spiked: bool) -> None:
    """Climb upward `r_from -> r_to` (`r_to < r_from`) using ONLY wall-kick / spring ledges (ZERO vplat!)."""
    w.clear_rect(c0, c1, max(2, r_to - 4), r_from - 1)
    w.run_floor(c0 - 1, c1, r_from)
    w.spring(c0 + 1, r_from)
    r = r_from - 3
    side = 1
    while r >= r_to + 2:
        if side % 2 == 0:
            w.oneway(c0, c0 + 2, r)
            if spiked and c1 - c0 >= 5 and r - 1 > r_to:
                w.put(r - 1, c1, "<")
        else:
            w.oneway(c1 - 2, c1, r)
            if spiked and c1 - c0 >= 5 and r - 1 > r_to:
                w.put(r - 1, c0, ">")
        r -= 3
        side += 1
    w.oneway(c0, c1, r_to)


def _pure_committed_elevator(w: WorldV4, c0: int, c1: int, r_from: int, r_to: int, stage_idx: int) -> None:
    """Climb upward `r_from -> r_to` using ONLY a committed vertical elevator (`HZ_VPLAT`, ZERO static steps!)."""
    w.clear_rect(c0, c1, max(2, r_to - 5), r_from - 1)
    w.run_floor(c0 - 1, c0 + 1, r_from)
    mid_c = (c0 + c1) // 2 - 1
    if r_from - r_to <= 16:
        w.vplat(mid_c, r_to, r_from, speed=-1)
    else:
        # Two-stage committed elevator relay with a mid-air transfer (still ZERO static platforms!)
        r_half = (r_from + r_to) // 2
        w.vplat(c0 + 1, r_half, r_from, speed=-1)
        w.vplat(max(c0 + 2, c1 - 2), r_to, min(r_from, r_half + 2), speed=1)
    if stage_idx >= 5 and r_from - r_to >= 10 and r_to >= 8:
        w.bat(c0, c1, r_to - 4)


def _stepped_canyon_drop(w: WorldV4, c0: int, c1: int, r_from: int, r_to: int, spiked: bool) -> None:
    """Controlled canyon descent (`r_from -> r_to`, `r_to > r_from`)."""
    w.clear_rect(c0, c1, r_from - 3, r_to - 1)
    r = r_from + 6
    side = 0
    while r < r_to - 2:
        if side % 2 == 0:
            w.oneway(c0, c0 + 2, r)
            if spiked and c1 - c0 >= 5:
                w.put(r - 2, c1, "<")
        else:
            w.oneway(c1 - 2, c1, r)
            if spiked and c1 - c0 >= 5:
                w.put(r - 2, c0, ">")
        r += 6
        side += 1


def _wide_open_terraced_climb(w: WorldV4, c0: int, c1: int, r_from: int, r_to: int) -> None:
    """Spacious 12-16 tile wide open-sky glacial cliff climb (r_from -> r_to, ZERO wall spikes, generous 4-tile ledges!)."""
    w.clear_rect(c0, c1, max(2, r_to - 6), r_from - 1)
    w.ground(c0 - 1, c1, r_from)
    r = r_from - 3
    side = 0
    while r >= r_to + 2:
        if side % 2 == 0:
            w.oneway(c0 + 1, min(c1 - 1, c0 + 5), r)
        else:
            w.oneway(max(c0 + 1, c1 - 5), c1 - 1, r)
        r -= 3
        side += 1
    w.oneway(c0, c1, r_to)


def _wide_open_canyon_drop(w: WorldV4, c0: int, c1: int, r_from: int, r_to: int) -> None:
    """Spacious 12-14 tile wide open-sky canyon plunge (r_from -> r_to, ZERO wall spikes, bold wide catch ledges!)."""
    w.clear_rect(c0, c1, max(2, r_from - 4), r_to - 1)
    r = r_from + 6
    side = 0
    while r < r_to - 3:
        if side % 2 == 0:
            w.oneway(c0 + 1, min(c1 - 1, c0 + 5), r)
        else:
            w.oneway(max(c0 + 1, c1 - 5), c1 - 1, r)
        r += 6
        side += 1


def _wide_open_sky_elevator(w: WorldV4, c0: int, c1: int, r_from: int, r_to: int) -> None:
    """Spacious 12-14 tile wide open-sky vertical elevator shaft with crimson spikes cleanly at the bottom."""
    w.clear_rect(c0, c1, max(2, r_to - 6), r_from - 1)
    w.ground(c0 - 2, c0 + 1, r_from)
    # Recessed crimson spike pit beneath the open elevator void
    r_pit = min(w.rows - 2, r_from + 2)
    if r_pit & 1:
        r_pit = min(w.rows - 2, r_pit + 1)
    for cc in range(c0 + 2, c1 + 1):
        for rr in range(r_from, r_pit):
            w.put(rr, cc, ".")
        w.put(r_pit, cc, "^")
        for rr in range(r_pit + 1, w.rows):
            w.put(rr, cc, "%")
    mid_c = (c0 + c1) // 2 - 1
    if r_from - r_to <= 18:
        w.vplat(mid_c, r_to, r_from, speed=-1)
    else:
        r_half = (r_from + r_to) // 2
        w.vplat(c0 + 3, r_half, r_from, speed=-1)
        w.vplat(min(c1 - 3, mid_c + 2), r_to, min(r_from, r_half + 2), speed=1)


# ---------------------------------------------------------------------------
# Flat Stage Recipes & Generator (v4)
# ---------------------------------------------------------------------------

FLAT_PLANS_V4: dict[str, dict] = {
    # Stages 1-3 fallback/determinism recipes (hand overrides apply on campaign compile)
    "bamboo_grove": {
        "thesis": ("SPRING", "CRUMBLE"),
        "ice": False,
        "spikes": False,
        "pool": ["twin_spring_catapult", "crumble_sky_sprint", "saw_catwalk_gauntlet", "archery_sniper_pillars", "saw_sync_gondola"],
    },
    # Stage 2 Z0 & Z1 (Bank 48 Japan): Easy onboarding — Crumbling Platforms ('C') ONLY (no springs/ice!)
    "bamboo_crumble_z0": {
        "thesis": ("CRUMBLE", "ARCHERY"),
        "ice": False,
        "spikes": False,
        "pool": [
            "easy_crumble_bridge",
            "easy_terrace_hop",
            "easy_crumble_steps",
            "easy_crumble_high_low",
            "easy_crumble_breach",
        ],
    },
    "citadel": {
        "thesis": ("CRUMBLE", "ARCHERY"),
        "ice": False,
        "spikes": False,
        "pool": [
            "easy_crumble_bridge",
            "easy_crumble_steps",
            "easy_crumble_breach",
            "easy_crumble_high_low",
            "easy_terrace_hop",
        ],
    },
    # Stage 3 Z0 & Z1 (Bank 48/50 Japan): Easy onboarding — Crumbling Platforms ('C') + Springs ('S') (no ice!)
    "shrine_spring_z0": {
        "thesis": ("SPRING", "CRUMBLE"),
        "ice": False,
        "spikes": False,
        "pool": [
            "easy_spring_step",
            "easy_spring_vault",
            "easy_crumble_bridge",
            "easy_spring_to_crumble",
            "easy_dual_spring_alcove",
            "easy_terrace_hop",
        ],
    },
    "valley": {
        "thesis": ("SPRING", "CRUMBLE"),
        "ice": False,
        "spikes": False,
        "pool": [
            "easy_spring_step",
            "easy_spring_to_crumble",
            "easy_spring_vault",
            "easy_dual_spring_alcove",
            "easy_crumble_breach",
            "easy_crumble_steps",
        ],
    },
    # Stage 5 Z0 & Z1 (Bank 51 Ice Biome II — Grand-Scale Open-Sky Glacial Plains & Frost Temple!)
    "frost_outer": {
        "thesis": ("SPRING", "ICE"),
        "ice": True,
        "spikes": True,
        "pool": [
            "grand_glacier_step",
            "grand_spring_cliff",
            "grand_ice_slide_vault",
            "grand_ice_valley_bridge",
            "grand_ice_stair_descent",
            "grand_gondola_chasm",
            "grand_twin_mesa_dash",
        ],
    },
    "market": {
        "thesis": ("ELEVATOR", "ARCHERY"),
        "ice": True,
        "spikes": True,
        "pool": [
            "grand_alpine_elevator",
            "grand_glacier_switchback_arch",
            "grand_saw_promenade",
            "grand_wall_canyon_climb",
            "grand_firebar_sanctuary",
            "grand_ice_stair_descent",
            "grand_ice_valley_bridge",
        ],
    },
    # Stage 7 Z1 (Bank 52 Hell Biome I — Z0 is now 128x52 tall!)
    "lair_outer": {
        "thesis": ("STALACTITE", "DASH"),
        "ice": False,
        "spikes": True,
        "pool": [
            "ceiling_stalactite_ambush",
            "low_ceil_hyper_tunnel",
            "sunken_spike_well",
            "vsaw_chimney_weave",
            "split_bomb_vault",
            "abyss_double_dash",
            "ricochet_wall_funnel",
        ],
    },
    "lair": {
        "thesis": ("FIREBAR", "ARCHERY"),
        "ice": False,
        "spikes": True,
        "pool": [
            "pendulum_firebar_vault",
            "firebar_stair_descent",
            "split_firebar_alcove",
            "breach_tunnel_sprint",
            "air_breach_chasm",
            "crossfire_battlement",
            "archery_sniper_pillars",
            "inverted_T_overhang",
        ],
    },
    # Stage 8 Z1 (Bank 52 Hell Biome II — Z0 is now 128x52 tall!)
    "keep_outer": {
        "thesis": ("ELEVATOR", "GONDOLA"),
        "ice": False,
        "spikes": True,
        "pool": [
            "dual_vplat_relay",
            "counter_gondola_transfer",
            "saw_sync_gondola",
            "split_bomb_vault",
            "inverted_T_overhang",
            "ninja_rooftop_chase",
        ],
    },
    "keep": {
        "thesis": ("NINJA", "SAW"),
        "ice": False,
        "spikes": True,
        "pool": [
            "ninja_rooftop_chase",
            "pinball_saw_alley",
            "saw_catwalk_gauntlet",
            "split_saw_undercroft",
            "saw_sync_gondola",
            "celeste_final_exam",
            "dash_crystal_slalom",
            "low_ceil_hyper_tunnel",
        ],
    },
}


def generate_flat_world_v4(
    seed: int,
    stage_idx: int,
    total_cols: int,
    boss_chamber_idx: int,
    recipe: str,
    total_stages: int = 12,
    history: list | None = None,
    max_attempts: int = 36,
    portal_exit: bool = False,
) -> GeneratedStage:
    cfg = FLAT_PLANS_V4[recipe]
    boss_col = (total_cols - 16) if portal_exit else (total_cols - 32)
    boss_row = 22 if portal_exit else (23 if boss_chamber_idx == 0 else 22)
    camp_d = campaign_difficulty(stage_idx, total_stages)
    hist_fps = [ensure_fingerprint(h) for h in history] if history else []
    memory = CampaignMemory.from_history(hist_fps)
    last_err = ""
    best: tuple[float, GeneratedStage] | None = None
    valid_cnt = 0
    max_crys = 4 if portal_exit else 3
    max_plats = 4

    for attempt in range(max_attempts):
        sub_seed = seed + attempt * 10007
        rng = random.Random(sub_seed)
        w = WorldV4(rng, total_cols, 26, flat=True, theme=0 if stage_idx == 0 else 1)
        _stamp_intro(w.cv, stage_idx)
        if portal_exit:
            _stamp_portal_exit(w.cv, stage_idx, boss_col, total_cols, floor_row=boss_row)
        else:
            _stamp_boss_chamber(w.cv, boss_chamber_idx, boss_col)

        director = SmartDirector(rng, cfg["thesis"], cfg["pool"], memory)
        c = 7
        r = 22
        limit = boss_col - 6
        crys_used = 0
        plats_used = 0

        while limit - c >= (22 if cfg["ice"] else 15):
            rem = limit - c
            progress = (c - 7) / max(1, limit - 7)
            if limit - c <= 30 and r < 18:
                want_dz = +1
            elif r >= 20 and progress < 0.65:
                want_dz = -1
            else:
                want_dz = 0

            sp_name = director.pick(
                min(rem, 28 if cfg["ice"] else 22),
                progress,
                camp_d,
                want_dz=want_dz,
                crystals_left=max(0, max_crys - crys_used),
                plats_left=max(0, max_plats - plats_used),
            )
            meta = SETPIECES_V4[sp_name]
            crys_used += meta.crystals
            plats_used += meta.plats
            min_seg = 22 if cfg["ice"] else 15
            max_seg = 28 if cfg["ice"] else 20
            if rem <= max_seg + 2:
                sp_w = rem
            elif rem < min_seg * 2:
                sp_w = rem // 2
            else:
                hi_w = min(max_seg, meta.ideal_w, rem - min_seg)
                lo_w = min(meta.min_w, hi_w)
                sp_w = rng.randint(lo_w, hi_w)

            r_min_cur = (14 if (limit - (c + sp_w) < 28) else 11) if cfg["ice"] else (15 if (limit - (c + sp_w) < 16) else 8)
            ctx = CtxV4(
                w=w,
                rng=rng,
                c_start=c,
                width=sp_w,
                r=r,
                r_min=r_min_cur,
                r_max=22,
                dir_sign=+1,
                diff=min(1.0, max(0.15, camp_d * 0.65 + progress * 0.40)),
                allow_haz=(stage_idx >= 1),
                allow_archers=(stage_idx >= 1),
                allow_bats=True,
                allow_spikes=cfg["spikes"],
                allow_ninjas=(stage_idx >= 2),
                ice_theme=cfg["ice"],
            )
            new_r = meta.fn(ctx)
            w.note(sp_name, c, c + sp_w - 1, r, new_r, diff=ctx.diff)
            r = max(r_min_cur, min(22, new_r))
            c += sp_w

        # Smooth bridge into boss doorway / portal
        if c < boss_col:
            if r < boss_row - 4:
                mid_c = (c + boss_col) // 2
                w.oneway(c, mid_c, (r + boss_row) // 2)
                w.ground(mid_c, boss_col - 1, boss_row)
            else:
                w.ground(c, boss_col - 1, boss_row)

        _top_up_enemies(w, boss_col, 4 if stage_idx >= 4 else 5)
        _inject_biome_geysers(w, stage_idx, boss_col, rng)
        rows_out = ["".join(row) for row in w.cv]
        grid = TileGrid(rows_out)
        enemies = _prune(w.enemies, MAX_ENEMIES)
        hazards = _prune_hazards(w.hazards, MAX_HAZARDS)
        pickups = _prune_pickups(w.pickups, MAX_PICKUPS, grid=grid, need_heart=(not portal_exit))

        val = validate_level(
            grid,
            start_col=3,
            goal_col=boss_col - 2 if portal_exit else boss_col,
            allow_dash=True,
            allow_walljump=True,
            enemies=tuple(enemies),
            hazards=tuple(hazards),
            pickups=tuple(pickups),
        )
        if not val.passed:
            last_err = val.reason
            continue

        if portal_exit:
            chk = (0, 0)
        else:
            chk_one = _pick_checkpoint_v4(grid, val, boss_col, hazards, enemies, target_prog=0.74)
            if chk_one is None:
                last_err = "no checkpoint"
                continue
            chk = chk_one

        pickups, perr = _enforce_hard_path_rewards(
            pickups, grid, val, boss_col, hazards, enemies, camp_d, need_heart=(not portal_exit), rng=rng
        )
        if perr:
            last_err = perr
            continue

        min_en = 2 if stage_idx >= 4 else 5
        if not portal_exit and (len(enemies) < min_en or len(enemies) + len(hazards) < 5):
            last_err = f"too few enemies/hazards ({len(enemies)}/{len(hazards)})"
            continue
        if not portal_exit and stage_idx >= 3 and len(hazards) < 1:
            last_err = "needs hazard"
            continue
        if not portal_exit and stage_idx >= 5 and len(pickups) < 2:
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
            archetype=f"v4:{recipe}",
            checkpoint2=(0, 0),
            checkpoint3=(0, 0),
            has_portal=portal_exit,
        )
        if not hist_fps:
            return stage
        valid_cnt += 1
        nov = novelty(extract_fingerprint(stage), hist_fps)
        if best is None or nov > best[0]:
            best = (nov, stage)
        if nov >= 0.48 or valid_cnt >= 7:
            break

    if best is not None:
        return best[1]
    raise RuntimeError(f"v4 flat failed seed={seed} stage={stage_idx} recipe={recipe}: {last_err}")


# ---------------------------------------------------------------------------
# 14 Distinct Marathon Multi-Tier Tall-World Topologies & Generator (v4)
# ---------------------------------------------------------------------------

TALL_PLANS_V4: dict[str, dict] = {
    # Stage 4 Z0 & Z1 (128x52, Ice Biome I): 2-Floor Spacious Structured Frost Fortress & Glacier Keep!
    "spire_approach": {
        "topo": "foothill_ridge_climb",
        "thesis": ("ICE", "CRUMBLE"),
        "ice": True,
        "pool": [
            "grand_glacier_step",
            "grand_ice_valley_bridge",
            "grand_ice_slide_vault",
            "grand_ice_stair_descent",
            "grand_wall_canyon_climb",
        ],
    },
    "spire_tower": {
        "topo": "sheer_spire_summit",
        "thesis": ("WALL", "SAW"),
        "ice": True,
        "pool": [
            "grand_glacier_switchback_arch",
            "grand_saw_promenade",
            "grand_glacier_step",
            "grand_twin_mesa_dash",
            "grand_ice_valley_bridge",
            "grand_wall_canyon_climb",
        ],
    },
    # Stage 5 Z0 & Z1 (96x68, Ice Biome II): 3-Floor Spacious Structured Frost Temple!
    "frost_outer": {
        "topo": "frost_temple_3floor_z0",
        "thesis": ("SPRING", "GONDOLA"),
        "ice": True,
        "pool": [
            "grand_gondola_chasm",
            "grand_spring_cliff",
            "grand_alpine_elevator",
            "grand_twin_mesa_dash",
            "grand_ice_stair_descent",
        ],
    },
    "market": {
        "topo": "frost_temple_3floor_z1",
        "thesis": ("FIREBAR", "ARCHERY"),
        "ice": True,
        "pool": [
            "grand_glacier_switchback_arch",
            "grand_firebar_sanctuary",
            "grand_saw_promenade",
            "grand_wall_canyon_climb",
            "grand_ice_valley_bridge",
            "grand_glacier_step",
        ],
    },
    # Stage 6 Z0 & Z1 (96x68, Ice Biome III): 3-Floor Descending Alpine Citadel -> 3-Floor Ascending Sky Shrine!
    "sky_approach": {
        "topo": "floating_gondola_skyway",
        "thesis": ("GONDOLA", "DASH"),
        "ice": True,
        "pool": [
            "grand_gondola_chasm",
            "grand_twin_mesa_dash",
            "grand_ice_valley_bridge",
            "grand_ice_slide_vault",
            "grand_saw_promenade",
        ],
    },
    "sky_shrine": {
        "topo": "canyon_v_valley",
        "thesis": ("FIREBAR", "ELEVATOR"),
        "ice": True,
        "pool": [
            "grand_firebar_sanctuary",
            "grand_saw_promenade",
            "grand_glacier_switchback_arch",
            "grand_gondola_chasm",
            "grand_twin_mesa_dash",
            "grand_ice_valley_bridge",
        ],
    },
    # Stage 7 Z0 (128x52, Hell Biome I): 3-Pass Volcanic Caldera U-Bowl (High Rim -> Deep Magma -> Mid-Caldera Portal)!
    "lair_outer": {
        "topo": "volcanic_cavern_descent",
        "thesis": ("SAW", "WALL"),
        "ice": False,
        "pool": [
            "vsaw_chimney_weave",
            "split_bomb_vault",
            "abyss_double_dash",
            "ricochet_wall_funnel",
            "ceiling_stalactite_ambush",
            "committed_vplat_shaft",
            "breach_tunnel_sprint",
        ],
    },
    # Stage 8 Z0 (128x52, Hell Biome II): 6-Wing Twin-Citadel Sky-Bridge Fortress!
    "keep_outer": {
        "topo": "twin_citadel_skybridge",
        "thesis": ("ELEVATOR", "GONDOLA"),
        "ice": False,
        "pool": [
            "dual_vplat_relay",
            "counter_gondola_transfer",
            "saw_sync_gondola",
            "split_bomb_vault",
            "inverted_T_overhang",
            "ninja_rooftop_chase",
            "archery_sniper_pillars",
        ],
    },
    # Stage 9 Z0 (128x52) & Z1 (96x68, Hell Biome III):
    # Z0 climbs 3-tier pagoda roofs to Peak Portal; Z1 is the ONLY 1 downward abyss descent boss level (5 tiers)!
    "pagoda_outer": {
        "topo": "switchback_battlements_up",
        "thesis": ("NINJA", "ARCHERY"),
        "ice": False,
        "pool": [
            "ninja_rooftop_chase",
            "crossfire_battlement",
            "breach_tunnel_sprint",
            "split_saw_undercroft",
            "low_ceil_hyper_tunnel",
            "ricochet_wall_funnel",
            "saw_catwalk_gauntlet",
        ],
    },
    "pagoda": {
        "topo": "inferno_abyss_descent",
        "thesis": ("STALACTITE", "FIREBAR"),
        "ice": False,
        "pool": [
            "ceiling_stalactite_ambush",
            "pendulum_firebar_vault",
            "split_firebar_alcove",
            "firebar_stair_descent",
            "air_breach_chasm",
            "sunken_spike_well",
            "low_ceil_hyper_tunnel",
        ],
    },
    # Stage 10 Z0 (128x52) & Z1 (96x68, Paradise Biome I: LOTUS GARDENS)
    "ember_approach": {
        "topo": "terrace_gardens_ascent",
        "thesis": ("SPRING", "GONDOLA"),
        "ice": False,
        "pool": [
            "twin_spring_catapult",
            "pinball_saw_alley",
            "saw_sync_gondola",
            "ninja_rooftop_chase",
            "pendulum_firebar_vault",
            "split_firebar_alcove",
            "ceiling_stalactite_ambush",
        ],
    },
    "depths_plunge": {
        "topo": "hanging_palace_mid",
        "thesis": ("CRUMBLE", "ARCHERY"),
        "ice": False,
        "pool": [
            "breach_tunnel_sprint",
            "crumble_sky_sprint",
            "ceiling_stalactite_ambush",
            "saw_sync_gondola",
            "crossfire_battlement",
            "split_bomb_vault",
            "air_breach_chasm",
        ],
    },
    # Stage 11 Z0 (128x52) & Z1 (96x68, Paradise Biome II: CLOUD PALACE)
    "winter_approach": {
        "topo": "cloud_elevator_relay",
        "thesis": ("ELEVATOR", "CRUMBLE"),
        "ice": False,
        "pool": [
            "crumble_elevator_handoff",
            "committed_vplat_shaft",
            "dual_vplat_relay",
            "pendulum_firebar_vault",
            "twin_spring_catapult",
            "air_breach_chasm",
            "split_saw_undercroft",
        ],
    },
    "twin_palace": {
        "topo": "crystal_spire_summit",
        "thesis": ("DASH", "WALL"),
        "ice": False,
        "pool": [
            "dash_crystal_slalom",
            "abyss_double_dash",
            "split_bomb_vault",
            "pendulum_firebar_vault",
            "ricochet_wall_funnel",
            "vsaw_chimney_weave",
            "inverted_T_overhang",
        ],
    },
    # Stage 12 Z0 (128x52) & Z1 (96x68, Paradise Biome III: SKY ASCENT)
    "summit_approach": {
        "topo": "twin_crest_rollercoaster",
        "thesis": ("SPRING", "GONDOLA"),
        "ice": False,
        "pool": [
            "pinball_saw_alley",
            "counter_gondola_transfer",
            "vsaw_chimney_weave",
            "split_firebar_alcove",
            "ninja_rooftop_chase",
            "crumble_sky_sprint",
            "sunken_spike_well",
        ],
    },
    "celeste_summit": {
        "topo": "grand_celeste_summit",
        "thesis": ("DASH", "FIREBAR"),
        "ice": False,
        "pool": [
            "celeste_final_exam",
            "dash_crystal_slalom",
            "pendulum_firebar_vault",
            "split_firebar_alcove",
            "dual_vplat_relay",
            "breach_tunnel_sprint",
            "pinball_saw_alley",
        ],
    },
}


def generate_tall_world_v4(
    seed: int,
    stage_idx: int,
    cols: int,
    rows: int,
    plan: str,
    total_stages: int = 12,
    need_firebar: bool = False,
    history: list | None = None,
    max_attempts: int = 14,
    portal_exit: bool = False,
    boss_chamber_idx: int = 0,
) -> GeneratedStage:
    assert (
        (cols <= 64 and rows <= 96)
        or (cols <= 96 and rows <= 68)
        or (cols <= 128 and rows <= 52)
    ), f"tall/wide stage cap is 96x64, 68x96, or 52x128, got {rows}x{cols}"

    cfg = TALL_PLANS_V4[plan]
    topo = cfg["topo"]
    camp_d = campaign_difficulty(stage_idx, total_stages)
    if portal_exit:
        arena_c0, boss_col, goal_col = cols - 14, cols - 13, cols - 7
    else:
        arena_c0, boss_col, goal_col = cols - 32, cols - 32, cols - 28

    hist_fps = [ensure_fingerprint(h) for h in history] if history else []
    memory = CampaignMemory.from_history(hist_fps)
    last_err = ""
    best: tuple[float, GeneratedStage] | None = None
    valid_cnt = 0
    max_crys = 4 if portal_exit else 3
    max_sp_plats = 3

    for attempt in range(max_attempts):
        sub_seed = seed + attempt * 10007
        rng = random.Random(sub_seed)
        w = WorldV4(rng, cols, rows, flat=False, theme=1)
        director = SmartDirector(rng, cfg["thesis"], cfg["pool"], memory, need_firebar=need_firebar)
        budget = {"crys": 0, "plats": 0}

        def _run_span(
            c_from: int,
            c_to: int,
            start_r: int,
            dir_sign: int,
            prog0: float,
            prog1: float,
            want_dz: int = 0,
            r_min_cap: int = 8,
            r_max_cap: int | None = None,
            seg_target: int = 18,
            solid_massif: bool = False,
            floor_base_r: int = 0,
            ceil_r: int = 0,
        ) -> int:
            rmax_eff = min(rows - 3, r_max_cap if r_max_cap is not None else rows - 3)
            hor_len = abs(c_to - c_from) + 1
            if hor_len < (20 if seg_target >= 24 else 15):
                if floor_base_r > 0:
                    a, b = min(c_from, c_to), max(c_from, c_to)
                    for cc in range(a, b + 1):
                        w.put(start_r, cc, "#")
                        for rr in range(start_r + 1, min(rows, floor_base_r + 1)):
                            w.put(rr, cc, "%")
                elif solid_massif:
                    w.ground(c_from, c_to, start_r)
                else:
                    w.run_floor(c_from, c_to, start_r)
                return start_r
            n_segs = max(1, (hor_len + (seg_target // 2)) // seg_target)
            base_w = hor_len // n_segs
            widths = [base_w] * (n_segs - 1) + [hor_len - base_w * (n_segs - 1)]
            cur_c = c_from
            cur_r = start_r
            for si, sw in enumerate(widths):
                t_prog = prog0 + (prog1 - prog0) * (si / max(1, len(widths)))
                sp_name = director.pick(
                    sw,
                    t_prog,
                    camp_d,
                    want_dz=want_dz,
                    crystals_left=max(0, max_crys - budget["crys"]),
                    plats_left=max(0, max_sp_plats - budget["plats"]),
                )
                meta = SETPIECES_V4[sp_name]
                budget["crys"] += meta.crystals
                budget["plats"] += meta.plats
                rmin = max(r_min_cap, cur_r - (5 if floor_base_r > 0 else 8))
                rmax = min(rmax_eff, cur_r + (4 if floor_base_r > 0 else (6 if solid_massif else 5)))
                if rmin > rmax:
                    rmin = rmax = max(r_min_cap, min(rmax_eff, cur_r))
                ctx = CtxV4(
                    w=w,
                    rng=rng,
                    c_start=cur_c,
                    width=sw,
                    r=cur_r,
                    r_min=rmin,
                    r_max=rmax,
                    dir_sign=dir_sign,
                    diff=min(1.0, max(0.25, camp_d * 0.65 + t_prog * 0.40)),
                    allow_haz=True,
                    allow_archers=True,
                    allow_bats=True,
                    allow_spikes=(stage_idx >= 3),
                    allow_ninjas=(stage_idx >= 4),
                    ice_theme=cfg["ice"],
                    target_r=(cur_r - 4 if want_dz < 0 else (cur_r + 4 if want_dz > 0 else cur_r)),
                    solid_massif=solid_massif,
                    floor_base_r=floor_base_r,
                    ceil_r=ceil_r,
                )
                next_r = meta.fn(ctx)
                w.note(sp_name, cur_c, cur_c + dir_sign * (sw - 1), cur_r, next_r, diff=ctx.diff)
                cur_r = max(r_min_cap, min(rmax_eff, next_r))
                cur_c += dir_sign * sw
            return cur_r

        def _ice_floor_band(c0: int, c1: int, r_deck: int) -> None:
            """Stamp a solid 2-tile-thick snow-capped ice corridor separator deck at even row r_deck..r_deck+1."""
            a, b = max(1, min(c0, c1)), min(cols - 2, max(c0, c1))
            for cc in range(a, b + 1):
                if w.get(r_deck, cc) == ".":
                    w.put(r_deck, cc, "#")
                if r_deck + 1 < rows:
                    w.put(r_deck + 1, cc, "%")

        def _ice_roof(c0: int, c1: int, r_bot: int = 2) -> None:
            """Stamp solid fortress roof across rows 0..r_bot (even/odd clean ceiling!)."""
            for cc in range(max(0, c0), min(cols, c1 + 1)):
                for rr in range(0, r_bot + 1):
                    w.put(rr, cc, "%")

        def _ice_shaft_climb(c0: int, c1: int, r_from: int, r_to: int, base_r: int, with_spring: bool = False) -> None:
            """Spacious 12-14 tile wide structured stairwell shaft climbing r_from -> r_to (ZERO wall spikes!)."""
            w.clear_rect(c0, c1, max(3, r_to - 6), r_from - 1)
            for cc in range(c0, c1 + 1):
                w.put(r_from, cc, "#")
                for rr in range(r_from + 1, min(rows, base_r + 1)):
                    w.put(rr, cc, "%")
            if with_spring and (c1 - c0) >= 8:
                w.spring((c0 + c1) // 2, r_from)
            r = r_from - 4
            side = 0
            while r >= r_to + 2:
                if side % 2 == 0:
                    w.oneway(c0 + 1, min(c1 - 1, c0 + 5), r)
                else:
                    w.oneway(max(c0 + 1, c1 - 5), c1 - 1, r)
                r -= 4
                side += 1
            w.oneway(c0, c1, r_to)

        def _ice_shaft_elev(c0: int, c1: int, r_from: int, r_to: int, base_r: int) -> None:
            """Spacious 12-14 tile wide structured elevator shaft with 8x16 floor spikes cleanly at bottom."""
            w.clear_rect(c0, c1, max(3, r_to - 6), r_from - 1)
            # Safe boarding ledge on entry side + 8x16 spikes aligned to even..odd cols in pit beneath elevator
            for cc in range(c0, c0 + 3):
                w.put(r_from, cc, "#")
                for rr in range(r_from + 1, min(rows, base_r + 1)):
                    w.put(rr, cc, "%")
            r_sb = min(rows - 2, base_r - 1)
            sa = (c0 + 3) + ((c0 + 3) & 1)
            sb = c1 - ((c1 + 1) & 1)
            for cc in range(c0 + 3, c1 + 1):
                for rr in range(r_from, r_sb + 1):
                    w.put(rr, cc, ".")
                if sa <= cc <= sb:
                    w.put(r_sb - 1, cc, "^")
                    w.put(r_sb, cc, "^")
                w.put(base_r, cc, "%")
                if base_r + 1 < rows:
                    w.put(base_r + 1, cc, "%")
            mid_c = (c0 + c1) // 2 - 1
            w.vplat(mid_c, r_to, r_from, speed=-1)
            # Safety staggered 1-way catch ledge in case player jumps off early
            w.oneway(c0, c0 + 3, (r_from + r_to) // 2)
            w.oneway(c0, c1, r_to)

        def _ice_shaft_drop(c0: int, c1: int, r_from: int, r_to: int, base_r: int) -> None:
            """Spacious 12-14 tile wide structured canyon stairwell drop r_from -> r_to with generous catch decks."""
            w.clear_rect(c0, c1, max(3, r_from - 4), r_to - 1)
            for cc in range(c0, c1 + 1):
                w.put(r_to, cc, "#")
                for rr in range(r_to + 1, min(rows, base_r + 1)):
                    w.put(rr, cc, "%")
            r = r_from + 5
            side = 0
            while r < r_to - 3:
                if side % 2 == 0:
                    w.oneway(c0 + 1, min(c1 - 1, c0 + 5), r)
                else:
                    w.oneway(max(c0 + 1, c1 - 5), c1 - 1, r)
                r += 5
                side += 1

        # ------------------------------------------------------------------
        # Build 1 of 16 Distinct Multi-Tier / Multi-Floor 2D Macro-Topologies!
        # ------------------------------------------------------------------
        if topo == "foothill_ridge_climb":
            # Stage 4 Z0 (128x52, Ice Biome I): 2-FLOOR SPACIOUS STRUCTURED FROST FORTRESS!
            # NES-aligned (odd,even) separator deck at r=25..26 -> ZERO attribute bleed!
            #   Floor 1 (Lower Ice Cavern, r=27..48): Bottom-left (r=44) -> L->R cols 8..58 (15-17 tiles headroom!)
            #   Central Bastion Shaft (cols 59..72, 14 tiles wide!): Terraced stairwell climb r=44 -> r=21
            #   Floor 2 (Upper Frost Gallery, r=3..24): L->R cols 73..110 (16-18 tiles headroom!) -> Exit Portal!
            start_r = 44
            r_upper = 21
            _ice_roof(0, cols - 1, r_bot=2)
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=start_r)
            w.ground(7, 8, start_r)
            # Lower Floor 1 (cols 8..58, base_r=49, ceil_r=27 -> 17 tiles of headroom, 8x16 spikes at 47..48!)
            _ice_floor_band(1, 58, 25)
            r0 = _run_span(8, 58, start_r, +1, 0.05, 0.48, want_dz=0, r_min_cap=38, r_max_cap=45, seg_target=25, floor_base_r=49, ceil_r=27)
            # Decorative upper-left vaulted frosty colonnade resting ON TOP of divider deck (r=25..26, NEVER burying Floor 1!)
            w.deck(6, 58, 25, thick=2, top="#", fill="%")
            for bc in (18, 34, 48):
                for rr in range(13, 25):
                    w.put(rr, bc, "*")
                    w.put(rr, bc + 1, "*")
                w.oneway(bc - 3, bc + 4, 13)
            # Wide 14-tile Central Bastion Shaft (cols 59..72)
            _ice_shaft_climb(59, 72, r0, r_upper, base_r=49, with_spring=True)
            w.note("central_bastion_shaft", 59, 72, r0, r_upper, diff=0.52)
            # Upper Floor 2 (cols 73..arena_c0-3, base_r=25, ceil_r=3 -> 17-19 tiles of headroom, 8x16 spikes at 23..24!)
            _ice_floor_band(73, cols - 2, 25)
            # Structural lower-right ice colonnade beneath Floor 2 (cols 73..125)
            w.ground(73, cols - 2, 49)
            for bc in (82, 98, 114):
                for rr in range(27, 49):
                    w.put(rr, bc, "%")
                    w.put(rr, bc + 1, "%")
            r1 = _run_span(73, arena_c0 - 3, r_upper, +1, 0.54, 0.96, want_dz=0, r_min_cap=15, r_max_cap=22, seg_target=22, floor_base_r=25, ceil_r=3)
            end_floor = _stamp_v4_tall_endpoint(w, max(17, min(23, r1)), arena_c0, portal_exit, boss_chamber_idx)
            w.oneway(arena_c0 - 4, arena_c0 - 1, end_floor)
            _ice_floor_band(arena_c0 - 4, cols - 2, 25)

        elif topo == "sheer_spire_summit":
            # Stage 4 Z1 (128x52, Ice Biome I): 2-FLOOR SPACIOUS GLACIER KEEP (High -> Low Vault -> Boss Sanctum)!
            # NES-aligned (odd,even) separator deck at r=25..26 -> ZERO attribute bleed!
            start_r = 21
            r_low = 44
            r_boss = 25
            _ice_roof(0, cols - 1, r_bot=2)
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=start_r)
            _ice_floor_band(1, 52, 25)
            w.ground(6, 52, 49)
            for bc in (14, 28, 42):
                for rr in range(27, 49):
                    w.put(rr, bc, "%")
                    w.put(rr, bc + 1, "%")
            r0 = _run_span(8, 52, start_r, +1, 0.04, 0.42, want_dz=0, r_min_cap=15, r_max_cap=22, seg_target=22, floor_base_r=25, ceil_r=3)
            _ice_shaft_drop(53, 65, r0, r_low, base_r=49)
            w.note("central_glacier_drop", 53, 65, r0, r_low, diff=0.55)
            _ice_floor_band(66, 82, 25)
            r1 = _run_span(66, 82, r_low, +1, 0.46, 0.72, want_dz=0, r_min_cap=39, r_max_cap=45, seg_target=17, floor_base_r=49, ceil_r=27)
            _ice_shaft_elev(83, 94, r1, r_boss, base_r=49)
            w.note("east_keep_elevator", 83, 94, r1, r_boss, diff=0.64)
            end_floor = _stamp_v4_tall_endpoint(w, r_boss, arena_c0, portal_exit, boss_chamber_idx)
            w.oneway(91, arena_c0 - 1, end_floor)
            w.deck(arena_c0 - 2, arena_c0 + 1, end_floor, thick=3, top="#", fill="%")

        elif topo in ("frost_temple_3floor_z0", "frost_temple_3floor_z1"):
            # Stage 5 Z0 & Z1 (96x68, Ice Biome II): 3 FULL SPACIOUS STRUCTURED FROST TEMPLE FLOORS!
            # NES-aligned (odd,even) decks at r=25..26, r=45..46, r=65..66 -> ZERO red attribute bleed anywhere!
            is_z1 = (topo == "frost_temple_3floor_z1")
            r_f1 = 61
            r_f2 = 41
            r_f3 = 21
            _ice_roof(0, cols - 1, r_bot=2)
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=r_f1)
            w.ground(7, 8, r_f1)
            _ice_floor_band(1, 78, 45)
            r0 = _run_span(8, 78, r_f1, +1, 0.04, 0.34, want_dz=0, r_min_cap=56, r_max_cap=62, seg_target=23, floor_base_r=65, ceil_r=47)
            w.wall(cols - 1, 1, rows - 1, ch="%")
            w.wall(cols - 2, 1, rows - 1, ch="%")
            if is_z1:
                _ice_shaft_elev(79, 92, r0, r_f2, base_r=65)
                w.note("east_temple_elevator", 79, 92, r0, r_f2, diff=0.62)
            else:
                _ice_shaft_climb(79, 92, r0, r_f2, base_r=65, with_spring=True)
                w.note("east_temple_stairwell", 79, 92, r0, r_f2, diff=0.56)
            _ice_floor_band(19, cols - 2, 25)
            r1 = _run_span(78, 19, r_f2, -1, 0.36, 0.67, want_dz=0, r_min_cap=36, r_max_cap=42, seg_target=20, floor_base_r=45, ceil_r=27)
            for rr in range(1, 47):
                for cc in range(0, 6):
                    w.put(rr, cc, "%")
            _ice_shaft_climb(7, 18, r1, r_f3, base_r=45, with_spring=not is_z1)
            w.note("west_temple_tower", 7, 18, r1, r_f3, diff=0.60)
            end_r_target = 25 if is_z1 else 21
            r2 = _run_span(19, arena_c0 - 3, r_f3, +1, 0.70, 0.96, want_dz=0, r_min_cap=15, r_max_cap=22, seg_target=21, floor_base_r=25, ceil_r=3)
            end_floor = _stamp_v4_tall_endpoint(w, end_r_target, arena_c0, portal_exit, boss_chamber_idx)
            if abs(r2 - end_floor) >= 3:
                w.oneway(arena_c0 - 5, arena_c0 - 1, (r2 + end_floor) // 2)
            w.oneway(arena_c0 - 4, arena_c0 - 1, end_floor)
            if not is_z1:
                _ice_floor_band(arena_c0 - 4, cols - 2, 25)

        elif topo == "floating_gondola_skyway":
            # Stage 6 Z0 (96x68, Ice Biome III): 3-FLOOR DESCENDING ALPINE SKY CITADEL!
            # NES-aligned (odd,even) decks at r=25..26, r=45..46, r=65..66 -> ZERO red attribute bleed!
            r_f3 = 21
            r_f2 = 41
            r_f1 = 61
            _ice_roof(0, cols - 1, r_bot=2)
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=r_f3)
            _ice_floor_band(1, 78, 25)
            r0 = _run_span(8, 78, r_f3, +1, 0.04, 0.34, want_dz=0, r_min_cap=15, r_max_cap=22, seg_target=23, floor_base_r=25, ceil_r=3)
            w.wall(cols - 1, 1, rows - 1, ch="%")
            w.wall(cols - 2, 1, rows - 1, ch="%")
            _ice_shaft_drop(79, 92, r0, r_f2, base_r=45)
            w.note("east_citadel_drop", 79, 92, r0, r_f2, diff=0.58)
            _ice_floor_band(19, cols - 2, 45)
            r1 = _run_span(78, 19, r_f2, -1, 0.36, 0.67, want_dz=0, r_min_cap=36, r_max_cap=42, seg_target=20, floor_base_r=45, ceil_r=27)
            for rr in range(26, rows):
                for cc in range(0, 6):
                    w.put(rr, cc, "%")
            _ice_shaft_drop(7, 18, r1, r_f1, base_r=65)
            w.note("west_citadel_drop", 7, 18, r1, r_f1, diff=0.62)
            r2 = _run_span(19, arena_c0 - 3, r_f1, +1, 0.70, 0.96, want_dz=0, r_min_cap=56, r_max_cap=62, seg_target=21, floor_base_r=65, ceil_r=47)
            end_floor = _stamp_v4_tall_endpoint(w, max(58, min(62, r2)), arena_c0, portal_exit, boss_chamber_idx)
            w.oneway(arena_c0 - 4, arena_c0 - 1, end_floor)
            w.ground(arena_c0 - 2, cols - 2, end_floor)

        elif topo == "canyon_v_valley":
            # Stage 6 Z1 (96x68, Ice Biome III): 3-FLOOR GRAND SKY CITADEL ASCENT TO RAIJIN!
            # NES-aligned (odd,even) decks at r=25..26, r=45..46, r=65..66 -> ZERO red attribute bleed!
            r_f1 = 61
            r_f2 = 41
            r_f3 = 21
            _ice_roof(0, cols - 1, r_bot=2)
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=r_f1)
            w.ground(7, 8, r_f1)
            _ice_floor_band(1, 78, 45)
            r0 = _run_span(8, 78, r_f1, +1, 0.04, 0.34, want_dz=0, r_min_cap=56, r_max_cap=62, seg_target=23, floor_base_r=65, ceil_r=47)
            w.wall(cols - 1, 1, rows - 1, ch="%")
            w.wall(cols - 2, 1, rows - 1, ch="%")
            _ice_shaft_elev(79, 92, r0, r_f2, base_r=65)
            w.note("east_sky_citadel_lift", 79, 92, r0, r_f2, diff=0.64)
            _ice_floor_band(19, cols - 2, 25)
            r1 = _run_span(78, 19, r_f2, -1, 0.36, 0.67, want_dz=0, r_min_cap=36, r_max_cap=42, seg_target=20, floor_base_r=45, ceil_r=27)
            for rr in range(1, 47):
                for cc in range(0, 6):
                    w.put(rr, cc, "%")
            _ice_shaft_elev(7, 18, r1, r_f3, base_r=45)
            w.note("west_sky_citadel_lift", 7, 18, r1, r_f3, diff=0.68)
            r2 = _run_span(19, arena_c0 - 3, r_f3, +1, 0.70, 0.96, want_dz=0, r_min_cap=15, r_max_cap=22, seg_target=21, floor_base_r=25, ceil_r=3)
            end_floor = _stamp_v4_tall_endpoint(w, 25, arena_c0, portal_exit, boss_chamber_idx)
            if abs(r2 - end_floor) >= 3:
                w.oneway(arena_c0 - 5, arena_c0 - 1, (r2 + end_floor) // 2)
            w.oneway(arena_c0 - 4, arena_c0 - 1, end_floor)
            w.deck(arena_c0 - 2, arena_c0 + 1, end_floor, thick=3, top="#", fill="%")

        elif topo in ("switchback_battlements_up", "cloud_elevator_relay"):
            # 3-Tier Full-Width 128x52 Upward Marathon (~330 cols!):
            #   - pagoda_outer: Wall-Spring Chimneys + Mixed Lift
            #   - winter_approach (cloud_elevator_relay): Pure Committed Cloud Elevators on BOTH shafts!
            start_r = rows - 6
            r_mid = 31
            r_top = 15
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=start_r)
            w.run_floor(7, 8, start_r)
            e_c0 = cols - 10
            r0 = _run_span(8, e_c0 - 1, start_r, +1, 0.04, 0.34, want_dz=0, r_min_cap=41, r_max_cap=start_r + 1)
            w.wall(e_c0 + 6, r_mid, rows - 1, ch="%")
            if topo == "cloud_elevator_relay":
                _pure_committed_elevator(w, e_c0, e_c0 + 5, r0, r_mid, stage_idx)
                w.note("east_cloud_elevator", e_c0, e_c0 + 5, r0, r_mid, diff=0.68)
            else:
                _pure_wall_spring_climb(w, rng, e_c0, e_c0 + 5, r0, r_mid, spiked=True)
                w.note("east_ridge_chimney", e_c0, e_c0 + 5, r0, r_mid, diff=0.65)

            w.oneway(e_c0 - 1, e_c0 + 5, r_mid)
            r1 = _run_span(e_c0 - 2, 15, r_mid, -1, 0.36, 0.67, want_dz=0, r_min_cap=25, r_max_cap=r_mid + 1)
            _seal_tier_deck(w, 1, e_c0 - 1, 24, 35, spike_c0=16)
            _pure_committed_elevator(w, 8, 14, r1, r_top, stage_idx)
            w.note("west_sky_elevator", 8, 14, r1, r_top, diff=0.72)

            w.run_floor(13, 16, r_top)
            r2 = _run_span(16, arena_c0 - 3, r_top, +1, 0.70, 0.96, want_dz=0, r_min_cap=7, r_max_cap=r_top + 1)
            _seal_tier_deck(w, 15, e_c0 + 5, 7, 19, spike_c0=17)
            end_floor = _stamp_v4_tall_endpoint(w, r_top, arena_c0, portal_exit, boss_chamber_idx)
            w.run_floor(arena_c0 - 3, arena_c0 + 1, end_floor)

        elif topo == "volcanic_cavern_descent":
            # Stage 7 Z0 (128x52): Non-Crossing Volcanic Caldera U-Bowl (~300 cols!):
            # High Crater Rim (r=14, L->R 8..82) -> Central Lava Plunge (83..89) -> Mid-Cavern (r=30, R->L 82..15)
            # -> West Caldera Drop (8..14) -> Deep Magma Floor (r=46, L->R 16..104 UNDER col-90 wall!)
            # -> East Magma Geyser (105..111) -> Mid-Caldera Portal (r=28, ZERO crossings or shortcuts!)
            start_r = 14
            r_mid = 30
            r_low = 46
            r_port = 28
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=start_r)
            w.run_floor(7, 8, start_r)
            r0 = _run_span(8, 82, start_r, +1, 0.04, 0.31, want_dz=0, r_min_cap=7, r_max_cap=16)
            _seal_tier_deck(w, 7, 82, 7, 20, spike_c0=9)
            w.wall(90, 1, 36, ch="%")
            _stepped_canyon_drop(w, 83, 89, r0, r_mid, spiked=True)
            w.note("lava_tube_plunge", 83, 89, r0, r_mid, diff=0.68)
            w.run_floor(81, 89, r_mid)

            r1 = _run_span(81, 15, r_mid, -1, 0.33, 0.61, want_dz=0, r_min_cap=25, r_max_cap=31)
            _seal_tier_deck(w, 15, 90, 24, 35, spike_c0=16)
            w.wall(7, 20, rows - 1, ch="%")
            _stepped_canyon_drop(w, 8, 14, r1, r_low, spiked=True)
            w.note("caldera_west_drop", 8, 14, r1, r_low, diff=0.72)
            w.run_floor(8, 16, r_low)

            r2 = _run_span(16, 104, r_low, +1, 0.63, 0.94, want_dz=0, r_min_cap=40, r_max_cap=47)
            w.wall(113, r_port + 2, rows - 1, ch="%")
            _pure_wall_spring_climb(w, rng, 105, 111, r2, r_port, spiked=True)
            w.note("east_magma_geyser", 105, 111, r2, r_port, diff=0.74)
            w.oneway(105, arena_c0, r_port)
            end_floor = _stamp_v4_tall_endpoint(w, r_port, arena_c0, portal_exit, boss_chamber_idx)
            w.run_floor(arena_c0 - 2, arena_c0 + 1, end_floor)

        elif topo == "twin_citadel_skybridge":
            # Stage 8 Z0 (128x52): 6-Wing Twin-Tower Sky-Bridge Fortress (~345 cols!):
            # Climb 3-Story West Keep (cols 8..58) -> High Sky-Bridge (r=15) -> Descend 3-Story East Keep (cols 68..124) -> Keep Portal!
            start_r = 46
            r_mid = 31
            r_top = 15
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=start_r)
            w.run_floor(7, 8, start_r)
            # West Keep (cols 8..58)
            r0 = _run_span(8, 51, start_r, +1, 0.03, 0.18, want_dz=0, r_min_cap=41, r_max_cap=47)
            w.wall(59, 18, rows - 1, ch="%")
            _pure_committed_elevator(w, 52, 57, r0, r_mid, stage_idx)
            w.note("west_keep_lift", 52, 57, r0, r_mid, diff=0.68)
            w.oneway(51, 58, r_mid)
            r1 = _run_span(50, 15, r_mid, -1, 0.20, 0.35, want_dz=0, r_min_cap=25, r_max_cap=32)
            _seal_tier_deck(w, 1, 51, 24, 35, spike_c0=16)
            _pure_wall_spring_climb(w, rng, 8, 14, r1, r_top, spiked=True)
            w.note("west_keep_turret", 8, 14, r1, r_top, diff=0.72)
            w.run_floor(13, 16, r_top)
            _run_span(16, 57, r_top, +1, 0.37, 0.52, want_dz=0, r_min_cap=7, r_max_cap=16)
            _seal_tier_deck(w, 15, 58, 7, 19, spike_c0=17)

            # High Battlement Sky-Bridge across the Central Spike Abyss (cols 58..68 at r=15)
            w.run_floor(57, 69, r_top)
            for rr in range(19, rows - 1):
                for cc in range(60, 66):
                    w.put(rr, cc, "." if rr < rows - 2 else "^")
            w.wall(66, 18, rows - 1, ch="%")

            # East Keep (cols 67..124)
            re2 = _run_span(69, 116, r_top, +1, 0.55, 0.70, want_dz=0, r_min_cap=7, r_max_cap=16)
            _seal_tier_deck(w, 67, 116, 7, 20, spike_c0=70)
            w.wall(124, 1, 38, ch="%")
            _stepped_canyon_drop(w, 117, 123, re2, r_mid, spiked=True)
            w.note("east_keep_drop_hi", 117, 123, re2, r_mid, diff=0.74)
            w.run_floor(115, 123, r_mid)
            re1 = _run_span(115, 74, r_mid, -1, 0.72, 0.85, want_dz=0, r_min_cap=26, r_max_cap=32)
            _seal_tier_deck(w, 74, 123, 25, 35, spike_c0=75)
            _stepped_canyon_drop(w, 67, 73, re1, start_r, spiked=True)
            w.note("east_keep_drop_lo", 67, 73, re1, start_r, diff=0.76)
            w.run_floor(67, 75, start_r)
            _run_span(75, arena_c0 - 3, start_r, +1, 0.86, 0.98, want_dz=0, r_min_cap=41, r_max_cap=47)
            end_floor = _stamp_v4_tall_endpoint(w, start_r, arena_c0, portal_exit, boss_chamber_idx)
            w.run_floor(arena_c0 - 3, arena_c0 + 1, end_floor)

        elif topo == "terrace_gardens_ascent":
            # Stage 10 Z0 (128x52): Inverse 6-Wing Twin-Garden Valley Bridge (~345 cols!):
            # Descend 3-Story West Lotus Terraces (r=14->30->46) -> Koi-Pond Valley Bridge -> Climb 3-Story East Hanging Gardens -> High Portal (r=15)!
            start_r = 14
            r_mid = 30
            r_low = 46
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=start_r)
            w.run_floor(7, 8, start_r)
            # West Lotus Terraces (descend 14 -> 30 -> 46)
            r0 = _run_span(8, 51, start_r, +1, 0.03, 0.18, want_dz=0, r_min_cap=7, r_max_cap=15)
            _seal_tier_deck(w, 7, 51, 7, 19, spike_c0=9)
            w.wall(59, 1, 39, ch="%")
            _stepped_canyon_drop(w, 52, 58, r0, r_mid, spiked=True)
            w.note("west_lotus_cascade_hi", 52, 58, r0, r_mid, diff=0.66)
            w.run_floor(50, 58, r_mid)
            r1 = _run_span(50, 15, r_mid, -1, 0.20, 0.35, want_dz=0, r_min_cap=25, r_max_cap=31)
            _seal_tier_deck(w, 15, 58, 24, 34, spike_c0=16)
            w.wall(7, 19, rows - 1, ch="%")
            _stepped_canyon_drop(w, 8, 14, r1, r_low, spiked=True)
            w.note("west_lotus_cascade_lo", 8, 14, r1, r_low, diff=0.70)
            w.run_floor(8, 16, r_low)
            _run_span(16, 58, r_low, +1, 0.37, 0.52, want_dz=0, r_min_cap=43, r_max_cap=47)

            # Sunken Koi-Pond Valley Bridge (cols 58..68 at r=46) with generous archway under col 59/66 walls
            w.clear_rect(58, 67, 40, r_low - 1)
            w.run_floor(58, 69, r_low)
            w.wall(66, 1, 39, ch="%")

            # East Hanging Gardens (climb 46 -> 30 -> 15)
            re0 = _run_span(69, 116, r_low, +1, 0.55, 0.70, want_dz=0, r_min_cap=40, r_max_cap=47)
            w.wall(124, 15, rows - 1, ch="%")
            _pure_wall_spring_climb(w, rng, 117, 123, re0, r_mid, spiked=True)
            w.note("east_lotus_spring_lo", 117, 123, re0, r_mid, diff=0.72)
            w.oneway(115, 123, r_mid)
            re1 = _run_span(115, 74, r_mid, -1, 0.72, 0.85, want_dz=0, r_min_cap=25, r_max_cap=31)
            _seal_tier_deck(w, 67, 116, 24, 34, spike_c0=75)
            _pure_wall_spring_climb(w, rng, 67, 73, re1, 15, spiked=True)
            w.note("east_lotus_spring_hi", 67, 73, re1, 15, diff=0.76)
            w.oneway(67, 74, 15)
            w.run_floor(74, 76, 15)
            _run_span(75, arena_c0 - 3, 15, +1, 0.86, 0.98, want_dz=0, r_min_cap=7, r_max_cap=16)
            _seal_tier_deck(w, 74, 123, 7, 19, spike_c0=75)
            end_floor = _stamp_v4_tall_endpoint(w, 15, arena_c0, portal_exit, boss_chamber_idx)
            w.run_floor(arena_c0 - 3, arena_c0 + 1, end_floor)

        elif topo == "twin_crest_rollercoaster":
            # Stage 12 Z0 (128x52): 6-Wing Twin-Crest Sawtooth Marathon (~350 cols, ZERO crossings or shortcuts!):
            # Climb 3-Story West Sky-Spire (r=46->31->15) -> Plunge 31-Row Central Cloud Chasm (cols 59..65, r=15->46)
            # -> Climb 3-Story East Sky-Spire (r=46->31->15) -> High Celestial Portal (r=15)!
            start_r = 46
            r_mid = 31
            r_top = 15
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=start_r)
            w.run_floor(7, 8, start_r)
            # West Sky-Spire (climb 46 -> 31 -> 15 across cols 8..57)
            r0 = _run_span(8, 50, start_r, +1, 0.03, 0.18, want_dz=0, r_min_cap=40, r_max_cap=47)
            w.wall(58, 19, rows - 1, ch="%")
            _pure_wall_spring_climb(w, rng, 51, 57, r0, r_mid, spiked=True)
            w.note("west_spire_climb_lo", 51, 57, r0, r_mid, diff=0.68)
            w.oneway(50, 57, r_mid)
            r1 = _run_span(49, 15, r_mid, -1, 0.20, 0.35, want_dz=0, r_min_cap=25, r_max_cap=32)
            _seal_tier_deck(w, 1, 50, 24, 35, spike_c0=16)
            _pure_committed_elevator(w, 8, 14, r1, r_top, stage_idx)
            w.note("west_spire_lift_hi", 8, 14, r1, r_top, diff=0.72)
            w.oneway(8, 16, r_top)
            rw2 = _run_span(16, 57, r_top, +1, 0.37, 0.52, want_dz=0, r_min_cap=7, r_max_cap=16)
            w.run_floor(56, 58, rw2)
            _seal_tier_deck(w, 15, 58, 7, 19, spike_c0=17)

            # 31-Row Enclosed Central Cloud-Chasm Plunge (cols 59..65: r=15 -> r=46, blocked at top by col-66 wall r=1..39!)
            w.wall(66, 1, 39, ch="%")
            _stepped_canyon_drop(w, 59, 65, rw2, start_r, spiked=True)
            w.note("central_cloud_chasm_plunge", 59, 65, rw2, start_r, diff=0.75)
            w.clear_rect(65, 68, 40, start_r - 1)
            w.run_floor(59, 69, start_r)

            # East Sky-Spire (climb 46 -> 31 -> 15 across cols 67..124 -> High Sky Portal!)
            re0 = _run_span(69, 116, start_r, +1, 0.55, 0.70, want_dz=0, r_min_cap=40, r_max_cap=47)
            w.wall(124, 15, rows - 1, ch="%")
            _pure_committed_elevator(w, 117, 123, re0, r_mid, stage_idx)
            w.note("east_spire_lift_lo", 117, 123, re0, r_mid, diff=0.76)
            w.oneway(115, 123, r_mid)
            re1 = _run_span(115, 74, r_mid, -1, 0.72, 0.85, want_dz=0, r_min_cap=25, r_max_cap=32)
            _seal_tier_deck(w, 67, 116, 24, 35, spike_c0=75)
            _pure_wall_spring_climb(w, rng, 67, 73, re1, r_top, spiked=True)
            w.note("east_spire_climb_hi", 67, 73, re1, r_top, diff=0.80)
            w.oneway(67, 74, r_top)
            w.run_floor(74, 76, r_top)
            _run_span(75, arena_c0 - 3, r_top, +1, 0.86, 0.98, want_dz=0, r_min_cap=7, r_max_cap=16)
            _seal_tier_deck(w, 74, 123, 7, 19, spike_c0=75)
            end_floor = _stamp_v4_tall_endpoint(w, r_top, arena_c0, portal_exit, boss_chamber_idx)
            w.run_floor(arena_c0 - 3, arena_c0 + 1, end_floor)

        elif topo == "inferno_abyss_descent":
            # THE SINGLE 1 DOWNWARD DESCENT BOSS LEVEL IN THE ENTIRE CAMPAIGN (Stage 9 Z1: IRON PAGODA, 96x68)!
            # Now a 5-Tier Full-Width Descent (~330 cols!) using full 96-col tiers ABOVE the Bottom Magma Chamber (floor=63)!
            start_r = 12
            r_t1 = 25
            r_t2 = 38
            r_t3 = 51
            r_low = rows - 5  # 63
            fe_c0 = cols - 8  # 88 (full 96-col width on Tiers 0 & 1!)
            ce_c0 = arena_c0 - 8  # 56 (left of Boss Chamber on Tiers 2..4!)
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=start_r)
            w.run_floor(7, 8, start_r)
            # Tier 0 (Full Width L->R: 8..87 at r=12)
            r0 = _run_span(8, fe_c0 - 1, start_r, +1, 0.03, 0.26, want_dz=0, r_min_cap=6, r_max_cap=13)
            _seal_tier_deck(w, 7, fe_c0 - 1, 6, 16, spike_c0=9)
            w.wall(cols - 2, 1, 36, ch="%")
            _stepped_canyon_drop(w, fe_c0, cols - 3, r0, r_t1, spiked=True)
            w.note("inferno_plunge_1", fe_c0, cols - 3, r0, r_t1, diff=0.66)
            w.run_floor(fe_c0 - 2, cols - 3, r_t1)

            # Tier 1 (Full Width R->L: 86..15 at r=25)
            r1 = _run_span(fe_c0 - 2, 15, r_t1, -1, 0.28, 0.52, want_dz=0, r_min_cap=22, r_max_cap=26)
            _seal_tier_deck(w, 15, cols - 2, 21, 29, spike_c0=16)
            w.wall(7, 16, rows - 1, ch="%")
            _stepped_canyon_drop(w, 8, 14, r1, r_t2, spiked=True)
            w.note("inferno_plunge_2", 8, 14, r1, r_t2, diff=0.70)
            w.run_floor(8, 16, r_t2)

            # Tier 2 (L->R: 16..55 at r=38)
            r2 = _run_span(16, ce_c0 - 1, r_t2, +1, 0.54, 0.69, want_dz=0, r_min_cap=35, r_max_cap=39)
            _seal_tier_deck(w, 8, ce_c0 - 1, 34, 42, spike_c0=17)
            w.wall(arena_c0 - 1, 29, 57, ch="%")
            _stepped_canyon_drop(w, ce_c0, arena_c0 - 2, r2, r_t3, spiked=True)
            w.note("inferno_plunge_3", ce_c0, arena_c0 - 2, r2, r_t3, diff=0.74)
            w.run_floor(ce_c0 - 2, arena_c0 - 2, r_t3)

            # Tier 3 (R->L: 54..15 at r=51)
            r3 = _run_span(ce_c0 - 2, 15, r_t3, -1, 0.71, 0.84, want_dz=0, r_min_cap=48, r_max_cap=52)
            _seal_tier_deck(w, 15, arena_c0 - 2, 47, 55, spike_c0=16)
            _stepped_canyon_drop(w, 8, 14, r3, r_low, spiked=True)
            w.note("inferno_plunge_4", 8, 14, r3, r_low, diff=0.78)
            w.run_floor(8, 16, r_low)

            # Tier 4 (Final Magma Approach L->R: 16..61 at r=63 -> Deep Magma Boss Arena!)
            _run_span(16, arena_c0 - 3, r_low, +1, 0.86, 0.98, want_dz=0, r_min_cap=60, r_max_cap=r_low)
            end_floor = _stamp_v4_tall_endpoint(w, r_low, arena_c0, portal_exit, boss_chamber_idx)
            w.run_floor(arena_c0 - 3, arena_c0 + 1, end_floor)

        elif topo == "hanging_palace_mid":
            # Stage 10 Z1 (96x68): 5-Tier Non-Crossing Full-Width Hanging Palace (~345 cols!):
            # 4 full-width 96-col lower tiers (r=64 -> 55 -> 46 -> 37) BELOW the Mid-Palace Boss Chamber
            # -> West Canopy Lift up to High Lotus Canopy (r=14) -> Hanging Cascade into MID-PALACE Boss Arena (floor=27)!
            r_t0 = 64
            r_t1 = 55
            r_t2 = 46
            r_t3 = 37
            r_high = 14
            r_boss = 27
            fe_c0 = cols - 8  # 88 (full 96-col width on ALL FOUR lower tiers!)
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=r_t0)
            w.run_floor(7, 8, r_t0)
            w.wall(cols - 2, r_boss + 2, rows - 1, ch="%")

            # Tier 0 (Full Width L->R: 8..87 at r=64) -> Far-East Lift 1 (64 -> 55)
            r0 = _run_span(8, fe_c0 - 1, r_t0, +1, 0.03, 0.22, want_dz=0, r_min_cap=62, r_max_cap=65)
            _pure_committed_elevator(w, fe_c0, cols - 3, r0, r_t1, stage_idx)
            w.note("palace_east_lift_1", fe_c0, cols - 3, r0, r_t1, diff=0.68)

            # Tier 1 (Full Width R->L: 86..15 at r=55) -> West Chimney 1 (55 -> 46)
            w.oneway(fe_c0 - 1, cols - 3, r_t1)
            r1 = _run_span(fe_c0 - 2, 15, r_t1, -1, 0.24, 0.43, want_dz=0, r_min_cap=53, r_max_cap=56)
            _seal_tier_deck(w, 1, fe_c0 - 1, 52, 58, spike_c0=16)
            _pure_wall_spring_climb(w, rng, 8, 14, r1, r_t2, spiked=True)
            w.note("palace_west_chimney_1", 8, 14, r1, r_t2, diff=0.72)

            # Tier 2 (Full Width L->R: 16..87 at r=46) -> Far-East Lift 2 (46 -> 37, isolated above r=49..50 deck!)
            w.oneway(8, 16, r_t2)
            r2 = _run_span(16, fe_c0 - 1, r_t2, +1, 0.45, 0.64, want_dz=0, r_min_cap=44, r_max_cap=47)
            _seal_tier_deck(w, 15, cols - 2, 43, 49, spike_c0=17)
            _pure_committed_elevator(w, fe_c0, cols - 3, r2, r_t3, stage_idx)
            w.note("palace_east_lift_2", fe_c0, cols - 3, r2, r_t3, diff=0.76)

            # Tier 3 (Full Width R->L: 86..15 at r=37, below Boss Chamber r=29!) -> West Canopy Lift (37 -> 14, isolated above r=40..41 deck!)
            w.oneway(fe_c0 - 1, cols - 3, r_t3)
            r3 = _run_span(fe_c0 - 2, 15, r_t3, -1, 0.66, 0.84, want_dz=0, r_min_cap=35, r_max_cap=38)
            _seal_tier_deck(w, 1, fe_c0 - 1, 34, 40, spike_c0=16)
            _pure_committed_elevator(w, 8, 14, r3, r_high, stage_idx)
            w.note("canopy_west_skylift", 8, 14, r3, r_high, diff=0.78)

            # Tier 4 (High Lotus Canopy Terrace Cascade L->R: 16..61 descending gently r=14 -> r=27 into Mid-Palace Boss Arena!)
            w.oneway(8, 16, r_high)
            r4 = _run_span(16, arena_c0 - 5, r_high, +1, 0.86, 0.98, want_dz=+1, r_min_cap=8, r_max_cap=r_boss)
            _seal_tier_deck(w, 15, arena_c0 - 1, 8, r_boss + 2, spike_c0=17)
            w.wall(15, r_high + 1, r_boss + 3, ch="%")
            if r4 < r_boss - 2:
                _stepped_canyon_drop(w, arena_c0 - 6, arena_c0 - 2, r4, r_boss, spiked=False)
            end_floor = _stamp_v4_tall_endpoint(w, r_boss, arena_c0, portal_exit, boss_chamber_idx)
            w.run_floor(arena_c0 - 4, arena_c0 + 1, end_floor)

        else:
            # `crystal_spire_summit` (Stage 11 Z1, 96x68) & `grand_celeste_summit` (Stage 12 Z1, 96x68):
            # Epic 5-Tier Non-Crossing Full-Width Pilgrimage (~345 cols!):
            # 4 full-width 96-col lower tiers (r=65 -> 55 -> 45 -> 35) UNDER the Summit Boss Chamber (bottom slab r=27)
            # -> West Summit Ascent (r=35 -> 24) -> Final Summit Skyway (cols 16..61) STRAIGHT INTO SUMMIT BOSS ARENA (floor=25)!
            # Note: Stage 12 Z1 keeps intro gatehouse floor at r=55 (y=340 open air above, py=450? Wait: keep intro_r=51 so py=418 < 430 for test 8b!)
            intro_r = 51 if stage_idx == 11 else 65
            r_t0 = 65
            r_t1 = 55
            r_t2 = 45
            r_t3 = 35
            r_top = 25
            fe_c0 = cols - 8  # 88 (full 96-col width on ALL FOUR lower tiers!)
            _stamp_mixed_intro(w.cv, stage_idx, rows, floor_row=intro_r)
            if stage_idx == 11:
                _stepped_canyon_drop(w, 7, 12, intro_r, r_t0, spiked=False)
                w.run_floor(11, 14, r_t0)
                t0_c0 = 14
            else:
                w.run_floor(7, 8, r_t0)
                t0_c0 = 8
            w.wall(cols - 2, r_top + 2, rows - 1, ch="%")

            # Tier 0 (Full Width L->R: t0_c0..87 at r=65) -> Far-East Shaft 1 (65 -> 55)
            r0 = _run_span(t0_c0, fe_c0 - 1, r_t0, +1, 0.03, 0.22, want_dz=0, r_min_cap=63, r_max_cap=65)
            if topo == "crystal_spire_summit":
                _pure_wall_spring_climb(w, rng, fe_c0, cols - 3, r0, r_t1, spiked=True)
                w.note("crystal_east_ascent_1", fe_c0, cols - 3, r0, r_t1, diff=0.72)
            else:
                _pure_committed_elevator(w, fe_c0, cols - 3, r0, r_t1, stage_idx)
                w.note("summit_east_lift_1", fe_c0, cols - 3, r0, r_t1, diff=0.74)

            # Tier 1 (Full Width R->L: 86..15/21 at r=55) -> West Shaft 1 (55 -> 45)
            w.oneway(fe_c0 - 1, cols - 3, r_t1)
            t1_w_stop = 21 if stage_idx == 11 else 15
            wc_c0, wc_c1 = (14, 20) if stage_idx == 11 else (8, 14)
            r1 = _run_span(fe_c0 - 2, t1_w_stop, r_t1, -1, 0.24, 0.43, want_dz=0, r_min_cap=53, r_max_cap=56)
            if stage_idx == 11:
                # Seal SPAWN gatehouse roof at r=1..35 (keeping y=340 open air & py=418 < 430 for test 8b!),
                # leave c=7 open at r=48..50 so player walks out of SPAWN into the c=7..12 drop shaft,
                # seal drop-shaft ceiling at r=46..47, and run Tier-1 west climb cleanly at c=14..20!
                _seal_tier_deck(w, 1, 7, 12, 35)
                w.wall(7, 12, 47, ch="%")
                _seal_tier_deck(w, 7, 13, 36, 46)
                w.wall(13, 35, 59, ch="%")
                _seal_tier_deck(w, 14, fe_c0 - 1, 52, 58, spike_c0=21)
            else:
                _seal_tier_deck(w, 1, fe_c0 - 1, 52, 58, spike_c0=16)
            _pure_wall_spring_climb(w, rng, wc_c0, wc_c1, r1, r_t2, spiked=True)
            w.note("summit_west_wallclimb_1", wc_c0, wc_c1, r1, r_t2, diff=0.76)

            # Tier 2 (Full Width L->R: 16/22..87 at r=45) -> Far-East Shaft 2 (45 -> 35, isolated above r=48..49 deck!)
            t2_c0 = 22 if stage_idx == 11 else 16
            w.oneway(wc_c0, t2_c0, r_t2)
            r2 = _run_span(t2_c0, fe_c0 - 1, r_t2, +1, 0.45, 0.64, want_dz=0, r_min_cap=43, r_max_cap=46)
            _seal_tier_deck(w, t2_c0 - 1, cols - 2, 42, 48, spike_c0=t2_c0 + 1)
            if topo == "crystal_spire_summit":
                _pure_wall_spring_climb(w, rng, fe_c0, cols - 3, r2, r_t3, spiked=True)
                w.note("crystal_east_ascent_2", fe_c0, cols - 3, r2, r_t3, diff=0.80)
            else:
                _pure_committed_elevator(w, fe_c0, cols - 3, r2, r_t3, stage_idx)
                w.note("summit_east_lift_2", fe_c0, cols - 3, r2, r_t3, diff=0.82)

            # Tier 3 (Full Width R->L: 86..15 at r=35, under Boss Chamber r=27!) -> West Shaft 2 (35 -> 25, isolated above r=38..39 deck!)
            w.oneway(fe_c0 - 1, cols - 3, r_t3)
            r3 = _run_span(fe_c0 - 2, 15, r_t3, -1, 0.66, 0.84, want_dz=0, r_min_cap=33, r_max_cap=36)
            _seal_tier_deck(w, 8 if stage_idx == 11 else 1, fe_c0 - 1, 32, 38, spike_c0=16)
            if stage_idx == 11:
                w.wall(7, 12, 39, ch="%")
            if topo == "crystal_spire_summit":
                _pure_wall_spring_climb(w, rng, 8, 14, r3, r_top, spiked=True)
                w.note("crystal_west_summit_climb", 8, 14, r3, r_top, diff=0.82)
            else:
                _pure_committed_elevator(w, 8, 14, r3, r_top, stage_idx)
                w.note("summit_west_skylift", 8, 14, r3, r_top, diff=0.84)

            # Tier 4 (Final Summit Skyway L->R: 16..61 at r=25 STRAIGHT INTO SUMMIT BOSS ARENA — ZERO DROP TOWER!)
            w.oneway(8, 16, r_top)
            r4 = _run_span(16, arena_c0 - 3, r_top, +1, 0.86, 0.98, want_dz=0, r_min_cap=14, r_max_cap=r_top)
            _seal_tier_deck(w, 15, arena_c0 - 1, 13, 27, spike_c0=17)
            end_floor = _stamp_v4_tall_endpoint(w, r_top, arena_c0, portal_exit, boss_chamber_idx)
            if abs(r4 - end_floor) >= 3:
                w.oneway(arena_c0 - 4, arena_c0 - 2, (r4 + end_floor) // 2)
            w.run_floor(arena_c0 - 3, arena_c0 + 1, end_floor)

        _top_up_enemies(w, cols - 8, 4 if stage_idx >= 4 else 5)
        _inject_biome_geysers(w, stage_idx, cols - 8, rng)
        rows_out = ["".join(row) for row in w.cv]
        grid = TileGrid(rows_out)
        enemies = _prune(w.enemies, MAX_ENEMIES)
        hazards = _prune_hazards(w.hazards, MAX_HAZARDS)
        pickups = _prune_pickups(w.pickups, MAX_PICKUPS, grid=grid, need_heart=(not portal_exit))

        val = validate_level(
            grid,
            start_col=3,
            goal_col=goal_col,
            allow_dash=True,
            allow_walljump=True,
            enemies=tuple(enemies),
            hazards=tuple(hazards),
            pickups=tuple(pickups),
            goal_rows=(max(2, end_floor - 5), min(rows - 1, end_floor + 2)),
        )
        if not val.passed:
            last_err = val.reason
            continue

        if portal_exit:
            chk = (0, 0)
        else:
            chk_one = _pick_checkpoint_v4(grid, val, goal_col, hazards, enemies, target_prog=0.80)
            if chk_one is None:
                last_err = "no checkpoint"
                continue
            chk = chk_one

        pickups, perr = _enforce_hard_path_rewards(
            pickups, grid, val, goal_col, hazards, enemies, camp_d, need_heart=(not portal_exit), rng=rng
        )
        if perr:
            last_err = perr
            continue

        min_en = 2 if stage_idx >= 4 else 4
        if not portal_exit and (len(enemies) < min_en or len(enemies) + len(hazards) < 4):
            last_err = f"too few enemies/hazards ({len(enemies)}/{len(hazards)})"
            continue
        if not portal_exit and stage_idx >= 3 and len(hazards) < 1:
            last_err = "needs hazard"
            continue
        if not portal_exit and stage_idx >= 5 and len(pickups) < 2:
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
            archetype=f"v4tall:{plan}",
            checkpoint2=(0, 0),
            checkpoint3=(0, 0),
            has_portal=portal_exit,
        )
        if not hist_fps:
            return stage
        valid_cnt += 1
        nov = novelty(extract_fingerprint(stage), hist_fps)
        if best is None or nov > best[0]:
            best = (nov, stage)
        if nov >= 0.46 or (valid_cnt >= 4 and best[0] >= 0.405):
            break

    if best is not None:
        return best[1]
    raise RuntimeError(f"v4 tall failed seed={seed} stage={stage_idx} plan={plan}: {last_err}")


generate_flat_world = generate_flat_world_v4
generate_tall_world = generate_tall_world_v4
