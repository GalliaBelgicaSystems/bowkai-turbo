"""Worlds: terrain-first level generator for Adventure Mode (v2).

Replaces the v1 10-col hop-chunk sampler with macro-architectural painters:
long walkable meadows, rolling hills, shrine ziggurats, multi-lane streets,
underground stalactite tunnels, battle courtyards, and multi-screen tall
towers / pagodas / caverns that travel both horizontally (left & right) and
vertically (up & down) across 2x2+ NES screens.

Every stage is proven playable by the exact-physics validator (spawn -> goal)
and enforces a hop budget so levels feel like adventures rather than hopspam.
"""

from __future__ import annotations

import random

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
from .generator import (
    MAX_ENEMIES,
    MAX_HAZARDS,
    MAX_PICKUPS,
    GeneratedStage,
    PlacedChunk,
    _decorate_background,
    _pick_checkpoint,
    _place_guaranteed_pickups,
    _stamp_boss_chamber,
    _stamp_intro,
    _stamp_mixed_arena,
    _stamp_mixed_intro,
)
from .physics import TileGrid
from .scorer import campaign_difficulty
from .similarity import novelty
from .validator import validate_level


def _py(row: int) -> int:
    """World Y of a ground actor standing on top of tile row `row`."""
    return 24 + row * 8 - 8


def _hops(val) -> int:
    return sum(1 for t in val.path_edges if getattr(t, "move_class", "") != "WALK")


def _prune(enemies: list[EnemySpec], cap: int) -> list[EnemySpec]:
    """Keep at most `cap` enemies, thinning evenly while preserving variety."""
    if len(enemies) <= cap:
        return list(enemies)
    order = sorted(range(len(enemies)), key=lambda i: enemies[i].x)
    n_drop = len(enemies) - cap
    drop = set()
    step = len(order) / n_drop
    for i in range(n_drop):
        drop.add(order[int(i * step + step / 2)])
    return [e for i, e in enumerate(enemies) if i not in drop]


class Overrun(Exception):
    """A painter would leave the canvas; the script skips it."""


class World:
    """Canvas + cursor for flat and tall multi-screen world painters."""

    def __init__(self, rng: random.Random, cols: int, rows: int, limit: int,
                 start_c: int, start_r: int, flat: bool):
        self.rng = rng
        self.cols = cols
        self.rows = rows
        self.limit = limit
        self.flat = flat
        self.cv = [["." for _ in range(cols)] for _ in range(rows)]
        for c in range(cols):
            self.cv[0][c] = "|"
        self.c = start_c
        self.r = start_r
        self.enemies: list[EnemySpec] = []
        self.hazards: list[HazardSpec] = []
        self.pickups: list[PickupSpec] = []
        self.placed: list[PlacedChunk] = []
        self.climbs = 0
        self.pit_hops = 0
        self.last_name = ""

    # -- low-level tile primitives -----------------------------------------
    def put(self, r: int, c: int, ch: str) -> None:
        if 0 <= r < self.rows and 0 <= c < self.cols:
            self.cv[r][c] = ch

    def get(self, r: int, c: int) -> str:
        if 0 <= r < self.rows and 0 <= c < self.cols:
            return self.cv[r][c]
        return "%"

    def need(self, n: int) -> None:
        if self.c + n >= self.limit:
            raise Overrun

    def ground(self, c0: int, c1: int, r: int, top: str = "#") -> None:
        """Solid mesa from row `r` down to the bottom of the map."""
        for c in range(c0, c1 + 1):
            self.put(r, c, top)
            for rr in range(r + 1, self.rows):
                self.put(rr, c, "%")

    def deck(self, c0: int, c1: int, r: int, thick: int = 2, ch: str = "=") -> None:
        """Floating solid deck (thin), open air below."""
        for c in range(c0, c1 + 1):
            for t in range(thick):
                self.put(r + t, c, ch)

    def oneway(self, c0: int, c1: int, r: int) -> None:
        for c in range(c0, c1 + 1):
            self.put(r, c, "-")

    def wall(self, c: int, r0: int, r1: int, ch: str = "%") -> None:
        for r in range(max(1, r0), min(self.rows, r1 + 1)):
            self.put(r, c, ch)

    def clear_rect(self, c0: int, c1: int, r0: int, r1: int) -> None:
        for r in range(max(1, r0), min(self.rows, r1 + 1)):
            for c in range(c0, c1 + 1):
                self.put(r, c, ".")

    def run_floor(self, c0: int, c1: int, r: int) -> None:
        if self.flat or r >= self.rows - 20:
            self.ground(c0, c1, r)
        else:
            self.deck(c0, c1, r)

    # -- entities ----------------------------------------------------------
    def slime(self, ca: int, cb: int, r: int) -> None:
        if cb - ca < 4:
            return
        self.enemies.append(EnemySpec(
            EN_SLIME, ((ca + cb) // 2) * 8, _py(r),
            1 if self.rng.random() < 0.5 else -1, ca * 8 + 4, cb * 8 - 12))

    def archer(self, c: int, r: int, perch: int = 2) -> None:
        pr = r - perch
        if pr < 3:
            return
        self.put(pr, c, "#")
        self.enemies.append(EnemySpec(EN_ARCHER, c * 8, _py(pr), 0, 0, 0, tmr=50))

    def bat(self, ca: int, cb: int, row: int) -> None:
        if row < 2 or cb <= ca + 2:
            return
        self.enemies.append(EnemySpec(
            EN_BAT, ca * 8, 24 + row * 8, 1, ca * 8, cb * 8))

    def vbat(self, c: int, r_top: int, r_bot: int) -> None:
        self.enemies.append(EnemySpec(
            EN_BAT, c * 8 + 4, 24 + (r_bot - 3) * 8, 0,
            24 + max(3, r_top) * 8, 24 + (r_bot - 2) * 8, tmr=1))

    def saw(self, ca: int, cb: int, r: int, speed: int = 1) -> None:
        self.hazards.append(HazardSpec(
            HZ_SAW, ((ca + cb) // 2) * 8, 24 + (r - 3) * 8, speed,
            ca * 8 + 4, cb * 8))

    def firebar(self, c: int, pivot_r: int, tame: bool = True, diff: float = 0.8) -> None:
        self.put(pivot_r - 1, c - 1, "=")
        self.put(pivot_r - 1, c, "=")
        self.put(pivot_r - 1, c + 1, "=")
        self.put(pivot_r, c, "=")
        self.hazards.append(_firebar_spec(c * 8 + 4, 24 + pivot_r * 8 + 4, diff, tame=tame))

    def pickup(self, kind: int, c: int, ledge_r: int) -> None:
        self.pickups.append(PickupSpec(kind, c * 8, 24 + (ledge_r - 2) * 8))

    def note(self, name: str, c0: int, c1: int, r0: int, r1: int) -> None:
        self.placed.append(PlacedChunk(name, c0, c1, r0, r1, 0.5, 0.5))
        self.last_name = name

    # -- stair/rung shaft helper for tall multi-floor buildings ------------
    def stairwell(self, c0: int, c1: int, r_bot: int, r_top: int,
                  step: int = 3, open_top: bool = True, label: str = "stairwell") -> None:
        """Easy-to-climb alternating one-way ledges between r_bot and r_top.
        No wall-jump needed; every step is a comfortable 3-row hop."""
        w = c1 - c0 + 1
        rung_w = max(5, min(7, w - 2))
        r = r_bot - step
        i = 0
        while r > r_top:
            if i % 2 == 0:
                self.oneway(c0, c0 + rung_w - 1, r)
            else:
                self.oneway(c1 - rung_w + 1, c1, r)
            r -= step
            i += 1
        if open_top:
            self.oneway(c0, c1, r_top)
        self.note(label, c0, c1, r_bot, r_top)

    def drop_chute(self, c0: int, c1: int, r_top: int, r_bot: int,
                   step: int = 9, label: str = "drop_chute") -> None:
        """Free-fall shaft with alternating catch ledges so you drop safely
        across 1-2 screens with zero jumping."""
        w = c1 - c0 + 1
        shelf_w = max(4, w // 2)
        r = r_top + step
        i = 0
        while r <= r_bot - 5:
            if i % 2 == 0:
                self.oneway(c0, c0 + shelf_w - 1, r)
            else:
                self.oneway(c1 - shelf_w + 1, c1, r)
            r += step
            i += 1
        self.note(label, c0, c1, r_top, r_bot)

    # -- flat-world painters -----------------------------------------------
    def meadow(self, n: int, foes: int = 2) -> None:
        self.need(n)
        c0, r = self.c + 1, self.r
        self.run_floor(c0, c0 + n - 1, r)
        span = n - 6
        for i in range(foes):
            if span < 5:
                break
            a = c0 + 3 + (span * i) // max(1, foes)
            self.slime(a, min(a + 7, c0 + n - 3), r)
        self.note("meadow", c0, c0 + n - 1, r, r)
        self.c = c0 + n - 1

    def rolling(self, n: int, up_budget: int = 2, rmin: int = 10, rmax: int = 22) -> None:
        self.need(n)
        c = self.c + 1
        end = c + n
        r = self.r
        ups = 0
        first = True
        while c < end:
            L = min(self.rng.randint(8, 14), end - c)
            if L < 5 and not first:
                L = end - c
            if not first:
                dr = self.rng.choice([-2, -1, 0, 0, 1, 2])
                if dr < 0 and ups >= up_budget:
                    dr = 0
                nr = max(rmin, min(rmax, r + dr))
                if nr < r:
                    ups += 1
                r = nr
            self.run_floor(c, c + L - 1, r)
            if L >= 9 and self.rng.random() < 0.6:
                self.slime(c + 2, c + L - 3, r)
            c += L
            first = False
        self.note("rolling", self.c + 1, c - 1, self.r, r)
        self.c = c - 1
        self.r = r

    def stairs(self, k: int, h: int = 2, tread: int = 6, up: bool = True,
               foes: bool = True) -> None:
        self.need(k * tread)
        c = self.c + 1
        r = self.r
        r0 = r
        for i in range(k):
            r = r - h if up else r + h
            r = max(6, min(self.rows - 4 if not self.flat else 22, r))
            self.run_floor(c, c + tread - 1, r)
            if foes and tread >= 6 and i % 2 == 1:
                self.slime(c + 1, c + tread - 2, r)
            c += tread
        self.note("stairs_up" if up else "stairs_down", self.c + 1, c - 1, r0, r)
        self.c = c - 1
        self.r = r

    def ziggurat(self, k: int = 3, h: int = 3, tread: int = 5, plateau: int = 10,
                 reward: int | None = PUP_SHIELD) -> None:
        total = k * tread * 2 + plateau
        self.need(total)
        c = self.c + 1
        r0 = self.r
        r = r0
        for _ in range(k):
            r -= h
            self.ground(c, c + tread - 1, r)
            c += tread
        top = r
        self.ground(c, c + plateau - 1, top)
        self.slime(c + 1, c + plateau - 2, top)
        self.archer(c + plateau - 2, top, 6)
        if self.rng.random() < 0.5:
            self.bat(c + 1, c + plateau - 2, top - 5)
        if reward is not None:
            self.pickup(reward, c + plateau // 2, top)
        c += plateau
        for _ in range(k):
            r += h
            self.ground(c, c + tread - 1, r)
            c += tread
        self.note("ziggurat", self.c + 1, c - 1, r0, r)
        self.c = c - 1
        self.r = r

    def canyon(self, n: int, broken: bool = False, bats: int = 2) -> None:
        self.need(n)
        c0 = self.c + 1
        r = self.r
        if r > self.rows - 8:
            raise Overrun
        gap_at = c0 + n // 2 - 1 if broken else -99
        for c in range(c0, c0 + n):
            for rr in range(r, self.rows):
                self.put(rr, c, ".")
            if gap_at <= c < gap_at + 2:
                continue
            self.put(r, c, "-")
            self.put(self.rows - 1, c, "^")
        for c in range(c0 + 5, c0 + n - 3, 11):
            for rr in range(r + 1, self.rows - 1):
                self.put(rr, c, "%")
        for i in range(bats):
            a = c0 + 3 + (n // max(1, bats)) * i
            self.bat(a, min(a + 10, c0 + n - 2), r - 4)
        if broken:
            self.pit_hops += 1
        self.note("canyon", c0, c0 + n - 1, r, r)
        self.c = c0 + n - 1

    def tunnel(self, n: int, headroom: int = 5, stalactites: bool = True,
               ceiling_wave: bool = False) -> None:
        self.need(n)
        c0 = self.c + 1
        r = self.r
        ceil_r = r - headroom
        if ceil_r < 4:
            raise Overrun
        self.run_floor(c0, c0 + n - 1, r)
        cr = ceil_r
        for c in range(c0, c0 + n):
            if ceiling_wave and self.rng.random() < 0.25:
                cr = max(max(4, r - 7), min(r - 4, cr + self.rng.choice((-1, 1))))
            for rr in range(1, cr + 1):
                self.put(rr, c, "|")
        if stalactites:
            for c in range(c0 + 6, c0 + n - 4, self.rng.randint(8, 12)):
                self.put(ceil_r + 1, c, "v")
        for c in list(range(c0, c0 + 2)) + list(range(c0 + n - 2, c0 + n)):
            for rr in range(1, r - 6):
                self.put(rr, c, "|")
        n_foes = 2 if n >= 18 else 1
        for i in range(n_foes):
            a = c0 + 5 + ((n - 12) * i) // max(1, n_foes)
            self.slime(a, min(a + 8, c0 + n - 6), r)
        self.archer(c0 + n - 4, r, 2)
        self.note("tunnel", c0, c0 + n - 1, r, r)
        self.c = c0 + n - 1

    def pit(self, g: int = 3) -> None:
        self.need(g + 6)
        c0 = self.c + 1
        r = self.r
        for c in range(c0, c0 + g):
            self.put(self.rows - 1, c, "^")
        self.pit_hops += 1
        self.note("pit", c0, c0 + g - 1, r, r)
        self.c = c0 + g - 1

    def lanes(self, n: int = 28) -> None:
        self.need(n)
        c0 = self.c + 1
        r = self.r
        if r < 13:
            raise Overrun
        self.ground(c0, c0 + n - 1, r)
        u = r - 8
        a = c0 + 2
        self.oneway(a, a + 2, r - 3)
        self.oneway(a + 4, a + 6, r - 6)
        self.deck(a + 7, c0 + n - 6, u, 1)
        self.archer(c0 + n - 8, u, 2)
        self.pickup(self.rng.choice((PUP_WINGS, PUP_BOMB, PUP_DRILL)), c0 + n // 2, u)
        self.saw(c0 + 8, c0 + 16, r)
        sc = c0 + n - 10
        for c in (sc, sc + 1):
            self.put(r, c, "^")
        self.slime(c0 + 4, c0 + 10, r)
        self.note("lanes", c0, c0 + n - 1, r, r)
        self.c = c0 + n - 1

    def yard(self, n: int = 26, reward: int | None = PUP_BOLT,
             has_archer: bool = True, has_bat: bool = True) -> None:
        self.need(n)
        c0 = self.c + 1
        r = self.r
        self.run_floor(c0, c0 + n - 1, r)
        if r >= 12:
            self.oneway(c0 + 3, c0 + 9, r - 4)
            self.oneway(c0 + n // 2 - 3, c0 + n // 2 + 3, r - 8 if r >= 14 else r - 4)
            self.oneway(c0 + n - 10, c0 + n - 4, r - 4)
            if has_archer:
                self.archer(c0 + n // 2 + 3, r - 8 if r >= 14 else r - 4, 1)
        self.slime(c0 + 5, c0 + 14, r)
        if has_bat:
            self.bat(c0 + 8, c0 + n - 6, r - 6)
        if reward is not None and r >= 14:
            self.pickup(reward, c0 + n // 2, r - 8)
        self.note("yard", c0, c0 + n - 1, r, r)
        self.c = c0 + n - 1

    def fire_hall(self, n: int = 16, tame: bool = True, diff: float = 0.8,
                  reward: int | None = PUP_BOMB) -> None:
        self.need(n)
        c0 = self.c + 1
        r = self.r
        if r < 9:
            raise Overrun
        self.run_floor(c0, c0 + n - 1, r)
        self.firebar(c0 + n // 2, r - 4, tame=tame, diff=diff)
        if not tame:
            self.slime(c0 + 2, c0 + 7, r)
        if reward is not None:
            self.pickup(reward, c0 + n - 3, r)
        self.note("fire_hall", c0, c0 + n - 1, r, r)
        self.c = c0 + n - 1

    def hurdle(self, h: int = 2, w: int = 3) -> None:
        self.need(w + 6)
        c0 = self.c + 1
        r = self.r
        self.run_floor(c0, c0 + 2, r)
        self.ground(c0 + 3, c0 + 3 + w - 1, r - h)
        self.run_floor(c0 + 3 + w, c0 + 5 + w, r)
        self.pit_hops += 1
        self.note("hurdle", c0, c0 + 5 + w, r, r)
        self.c = c0 + 5 + w

    def climb(self, K: int, ws: int = 14, rise: int = 3, bat: bool = False,
              guard: bool = True, reward: int | None = None) -> None:
        c0 = self.c + 1
        r0 = self.r
        rt = r0 - rise * K
        if rt < 6 or c0 + ws + 4 >= self.limit:
            raise Overrun
        self.ground(c0, c0 + ws - 1, r0)
        for k in range(1, K):
            row = r0 - rise * k
            if k % 2 == 1:
                self.oneway(c0, c0 + 8, row)
            else:
                self.oneway(c0 + ws - 9, c0 + ws - 1, row)
        self.oneway(c0, c0 + ws - 1, rt)
        for rr in range(rt + 1, r0):
            self.put(rr, c0 + ws, "%")
            self.put(rr, c0 + ws + 1, "%")
        if bat:
            self.vbat(c0 + 1, rt + 1, r0)
        if guard:
            self.slime(c0 + 1, c0 + ws - 2, r0)
        if reward is not None:
            self.pickup(reward, c0 + ws - 4, r0 - rise * max(1, K // 2))
        self.climbs += 1
        self.note("climb", c0, c0 + ws + 1, r0, rt)
        self.c = c0 + ws - 1
        self.r = rt


# ---------------------------------------------------------------------------
# Flat stage recipes (distinct horizontal worlds, low hop counts)
# ---------------------------------------------------------------------------

def _roll(rng: random.Random, v):
    if isinstance(v, tuple) and len(v) == 2 and all(isinstance(x, int) for x in v):
        return rng.randint(v[0], v[1])
    return v


FLAT_RECIPES: dict[str, dict] = {
    # Stage 1 (Bamboo Gauntlet): gentle opener — slimes only, 1 spike dip,
    # wooden canyon bridge, peaceful courtyard (0 hazards, 0 archers, 0 bats).
    "bamboo_grove": {
        "script": [
            ("meadow", {"n": (16, 18), "foes": 2}),
            ("pit", {"g": 2}),
            ("canyon", {"n": (14, 16), "bats": 0}),
            ("yard", {"n": (20, 22), "reward": PUP_SHIELD, "has_archer": False, "has_bat": False}),
            ("meadow", {"n": (14, 16), "foes": 2}),
        ],
        "filler": ["meadow"],
    },
    # Stage 2 (Oni Citadel): introduces Archers & Bats on elevated stone
    # terraces and a broken canyon bridge (still 0 moving hazards).
    "citadel": {
        "script": [
            ("stairs", {"k": 2, "h": 2, "tread": 6, "up": True}),
            ("canyon", {"n": (18, 20), "broken": True, "bats": 2}),
            ("yard", {"n": (22, 24), "reward": PUP_DRILL, "has_archer": True, "has_bat": True}),
            ("stairs", {"k": 2, "h": 2, "tread": 6, "up": False}),
            ("meadow", {"n": (12, 14), "foes": 2}),
        ],
        "filler": ["meadow"],
    },
    # Stage 3 (Mist Temple): introduces the FIRST tame rotating firebar (vx=1,
    # slow, solo, safe floor) + vertical-guide bat + high-perch archer ziggurat.
    "valley": {
        "script": [
            ("meadow", {"n": (12, 14), "foes": 1}),
            ("rolling", {"n": (20, 24), "up_budget": 1, "rmin": 17, "rmax": 22}),
            ("ziggurat", {"k": 2, "h": 3, "tread": 5, "plateau": 9, "reward": PUP_SHIELD}),
            ("climb", {"K": 3, "ws": 13, "rise": 3, "bat": True, "guard": False}),
            ("meadow", {"n": (10, 12), "foes": 1}),
            ("fire_hall", {"n": 16, "tame": True, "diff": 0.45, "reward": PUP_BOLT}),
            ("meadow", {"n": (12, 14), "foes": 1}),
        ],
        "filler": ["rolling", "meadow"],
    },
    # Stage 5 (Ashen Market): escalates sawblades (2 saws) + two-lane choice
    # (high loot rooftops vs trapped street), hurdles, battle plazas.
    "market": {
        "script": [
            ("lanes", {"n": 28}),
            ("hurdle", {"h": 2, "w": 3}),
            ("rolling", {"n": (22, 26), "up_budget": 1, "rmin": 16, "rmax": 22}),
            ("lanes", {"n": 28}),
            ("hurdle", {"h": 2, "w": 3}),
            ("yard", {"n": (24, 28), "reward": PUP_WINGS}),
            ("lanes", {"n": 26}),
        ],
        "filler": ["rolling", "hurdle"],
    },
    # Stage 7 (Tiger Lair): underground stalactite caverns, ambush pits,
    # medium rotating firebar (vx=2).
    "lair": {
        "script": [
            ("tunnel", {"n": (28, 34), "headroom": 5, "ceiling_wave": True}),
            ("pit", {"g": 3}),
            ("tunnel", {"n": (24, 30), "headroom": 6}),
            ("fire_hall", {"n": 16, "tame": False, "diff": 0.65, "reward": PUP_BOMB}),
            ("tunnel", {"n": (26, 32), "headroom": 5, "ceiling_wave": True}),
            ("pit", {"g": 3}),
            ("tunnel", {"n": (24, 30), "headroom": 6}),
            ("pit", {"g": 3}),
            ("tunnel", {"n": (20, 26), "headroom": 5}),
        ],
        "filler": ["tunnel"],
    },
    # Stage 8 (Crimson Keep): dual hazards (hover saw + fast firebar vx=4),
    # terraced fortress, grand ziggurat, dense battle yards.
    "keep": {
        "script": [
            ("stairs", {"k": 3, "h": 2, "tread": 7, "up": True}),
            ("yard", {"n": (24, 28), "reward": PUP_SHIELD}),
            ("stairs", {"k": 3, "h": 2, "tread": 6, "up": False}),
            ("lanes", {"n": 26}),
            ("ziggurat", {"k": 3, "h": 3, "tread": 5, "plateau": 10, "reward": PUP_DRILL}),
            ("fire_hall", {"n": 16, "tame": False, "diff": 0.85, "reward": PUP_BOLT}),
            ("yard", {"n": (24, 28), "reward": PUP_WINGS}),
        ],
        "filler": ["yard", "stairs"],
    },
}


def _run_script(w: World, recipe: dict) -> None:
    rng = w.rng
    for name, kw in recipe["script"]:
        kwargs = {k: _roll(rng, v) for k, v in kw.items()}
        try:
            getattr(w, name)(**kwargs)
        except Overrun:
            continue
    filler = recipe.get("filler", ["meadow"])
    guard = 0
    while w.limit - w.c > 28 and guard < 10:
        guard += 1
        name = rng.choice(filler)
        kw = {
            "meadow": {"n": rng.randint(10, 16), "foes": 1},
            "rolling": {"n": rng.randint(18, 24), "up_budget": 1, "rmin": 15, "rmax": 22},
            "tunnel": {"n": rng.randint(18, 24), "headroom": 6},
            "yard": {"n": 22, "reward": None},
            "stairs": {"k": 2, "h": 2, "tread": 6, "up": False},
            "hurdle": {"h": 2, "w": 3},
        }[name]
        try:
            getattr(w, name)(**kw)
        except Overrun:
            continue


def _finish_flat(w: World, boss_col: int, boss_row: int) -> None:
    while w.r < boss_row:
        step = min(4, boss_row - w.r)
        if w.c + 6 >= boss_col:
            break
        w.r += step
        w.ground(w.c + 1, w.c + 5, w.r)
        w.c += 5
    if w.r > boss_row:
        w.r = boss_row
    w.ground(w.c + 1, boss_col - 1, boss_row)
    w.c = boss_col - 1
    w.r = boss_row


def generate_flat_world(
    seed: int,
    stage_idx: int,
    total_cols: int,
    boss_chamber_idx: int,
    recipe: str,
    total_stages: int = 11,
    history: list | None = None,
    max_attempts: int = 50,
    hop_cap_per_100: float = 9.0,
) -> GeneratedStage:
    rec = FLAT_RECIPES[recipe]
    boss_col = total_cols - 32
    boss_row = 23 if boss_chamber_idx == 0 else 22
    camp_d = campaign_difficulty(stage_idx, total_stages)
    hist_fps = [ensure_fingerprint(h) for h in history] if history else []
    last_err = ""
    best: tuple[float, GeneratedStage] | None = None

    for attempt in range(max_attempts):
        sub_seed = seed + attempt * 9973
        rng = random.Random(sub_seed)
        w = World(rng, total_cols, 26, limit=boss_col - 14, start_c=6, start_r=22, flat=True)
        _stamp_intro(w.cv, stage_idx)
        _stamp_boss_chamber(w.cv, boss_chamber_idx, boss_col)
        _run_script(w, rec)
        _finish_flat(w, boss_col, boss_row)
        _decorate_background(w.cv, rng, stage_idx, boss_col=boss_col)
        enemies = _prune(w.enemies, MAX_ENEMIES)
        hazards = w.hazards[:MAX_HAZARDS]
        pickups = w.pickups[:MAX_PICKUPS]
        rows_out = ["".join(r) for r in w.cv]
        grid = TileGrid(rows_out)
        val = validate_level(
            grid, start_col=3, goal_col=boss_col,
            allow_dash=True, allow_walljump=True,
            enemies=tuple(enemies), hazards=tuple(hazards),
        )
        if not val.passed:
            last_err = val.reason
            continue
        chk = _pick_checkpoint(grid, val, boss_col, hazards, enemies)
        if chk is None:
            last_err = "no checkpoint"
            continue
        perr = _place_guaranteed_pickups(pickups, grid, val, boss_col, hazards, camp_d)
        if perr:
            last_err = perr
            continue
        hops = _hops(val)
        per100 = hops * 100.0 / max(1, boss_col)
        if per100 > hop_cap_per_100:
            last_err = f"too many hops {hops} ({per100:.1f}/100 cols)"
            continue
        if len(enemies) < 5:
            last_err = "too few enemies"
            continue
        if stage_idx >= 3 and len(hazards) < 1:
            last_err = "needs hazard"
            continue
        stage = GeneratedStage(
            seed=seed, used_seed=sub_seed, stage_idx=stage_idx, cols=total_cols,
            boss_col=boss_col, checkpoint=chk, rows=rows_out, enemies=enemies,
            hazards=hazards, pickups=pickups, placed_chunks=w.placed, validation=val,
            strict_passed=True, archetype=f"flat:{recipe}",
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
    raise RuntimeError(f"flat world failed seed={seed} stage={stage_idx} recipe={recipe}: {last_err}")


# ---------------------------------------------------------------------------
# Tall multi-screen worlds (54-56 rows x 64 cols = 2+ vertical x 2 horiz screens)
# ---------------------------------------------------------------------------

def _build_tall_spire(w: World, rng: random.Random, arena_c0: int) -> int:
    """Stage 4 (Demon Spire): Canyon approach -> central spire ascent -> high
    demon battlements -> terraced descent into the eastern arena."""
    r0 = w.r                        # 30
    r_mid = r0 - rng.randint(6, 8)  # ~23
    r_top = r_mid - rng.randint(10, 12)  # ~12
    r_arena = w.rows - rng.randint(13, 16)  # ~41

    # Western approach bridge over a deep gorge to the central spire base
    w.ground(7, 10, r0)
    w.oneway(11, 19, r0)
    w.bat(12, 20, r0 - 4)
    w.note("spire_bridge", 7, 19, r0, r0)

    # Central spire base terrace (cols 20..32) + climb up to r_top
    w.ground(20, 32, r0)
    w.slime(21, 29, r0)
    w.saw(21, 30, r0, speed=1)
    w.wall(33, r_top + 2, r0 - 1, ch="%")
    w.stairwell(22, 32, r0, r_top, step=3, open_top=True)
    w.vbat(23, r_top + 2, r0 - 1)
    w.pickup(PUP_SHIELD, 27, r_mid)
    w.note("central_spire", 20, 32, r0, r_top)

    # High upper battlement running east from the spire summit to the arena lip
    w.deck(33, arena_c0 - 3, r_top, thick=2)
    w.slime(35, 43, r_top)
    w.archer(44, r_top, perch=2)
    w.pickup(PUP_WINGS, 39, r_top)
    w.note("spire_battlement", 33, arena_c0 - 3, r_top, r_top)

    # Mid-height eastern balcony (visual depth + safe landing step before arena)
    w.deck(36, arena_c0 - 2, r_mid + 4, thick=2)
    w.slime(38, 45, r_mid + 4)
    w.note("east_balcony", 36, arena_c0 - 2, r_mid + 4, r_mid + 4)

    for c in range(22, arena_c0 - 4, 8):
        w.put(r_top - 3, c, "L")

    return r_arena


def _build_tall_sky_shrine(w: World, rng: random.Random, arena_c0: int) -> int:
    """Stage 6 (Sky Shrine, 64x64): 2.5-screen-tall non-linear sky sanctuary.
    Climb west torii tower -> cross high skybridge EAST -> drop/loop mid
    terrace -> climb into firebar shrine island (vx=2) -> plunge to arena."""
    r0 = w.r                        # 38 (on 64-row map)
    r_high = r0 - rng.randint(22, 24)  # ~14-16
    r_mid = r_high + rng.randint(12, 14)  # ~28
    r_arena = w.rows - rng.randint(12, 15)  # ~50

    # West shrine tower (cols 7..18): 2-screen climb!
    w.ground(7, 19, r0)
    w.wall(20, r_high + 2, r0 - 1)
    w.stairwell(8, 18, r0, r_high, step=3, open_top=True)
    w.vbat(9, r_high + 2, r0 - 1)
    w.slime(10, 17, r0)
    w.note("torii_tower", 7, 19, r0, r_high)

    # High skybridge (cols 19..35) over open sky, bats overhead
    w.deck(19, 25, r_high, thick=2)
    w.oneway(26, 35, r_high)
    w.bat(23, 37, r_high - 4)
    w.pickup(PUP_WINGS, 30, r_high)
    w.note("skybridge_west", 19, 35, r_high, r_high)

    # Lower shrine terrace (cols 23..40) with stair back up to the firebar island
    w.deck(23, 40, r_mid, thick=2)
    w.slime(25, 37, r_mid)
    w.archer(39, r_mid, perch=2)
    w.pickup(PUP_BOLT, 31, r_mid)
    w.stairwell(36, 41, r_mid, r_high + 2, step=3, open_top=False)
    w.note("lower_terrace", 23, 40, r_mid, r_mid)

    # Floating firebar shrine island (standard vx=2 firebar!)
    w.deck(37, arena_c0 - 1, r_high + 2, thick=2)
    w.firebar(43, r_high - 2, tame=False, diff=0.65)
    w.slime(38, 46, r_high + 2)
    w.note("shrine_island", 37, arena_c0 - 1, r_high + 2, r_high + 2)

    return r_arena


def _build_tall_pagoda(w: World, rng: random.Random, arena_c0: int) -> int:
    """Stage 9 (Iron Pagoda, 72x64): 3-screen-tall 4-story switchback pagoda!
    F1 (row 46) Right -> East stairs Up -> F2 (row 35) Left past saw ->
    West stairs Up -> F3 (row 23) Right past firebar (vx=2) -> East stairs Up ->
    Roof (row 11) Left/Right -> 45-row plunge into the courtyard boss arena!"""
    r1 = w.r                        # 46 (on 72-row map)
    r2 = r1 - 11                    # 35
    r3 = r2 - 12                    # 23
    r4 = r3 - 12                    # 11
    r_arena = w.rows - rng.randint(12, 14)  # ~59

    # Floor 1: solid ground cols 7..45, east stairwell at 36..44
    w.ground(7, 45, r1)
    w.slime(10, 22, r1)
    w.slime(24, 34, r1)
    w.note("pagoda_f1", 7, 45, r1, r1)

    # East stairwell F1 -> F2 + sealed east pagoda wall from r4+2 down to r1-1
    w.stairwell(36, 44, r1, r2, step=3, open_top=True, label="pagoda_east_stairs")
    w.wall(45, r4 + 2, r1 - 1, ch="|")

    # Floor 2: interior hall running WEST (cols 6..44) with firebar (vx=2)
    w.deck(16, 35, r2, thick=2)
    w.oneway(6, 15, r2)
    w.firebar(25, r2 - 4, tame=False, diff=0.65)
    w.archer(17, r2, perch=2)
    w.pickup(PUP_SHIELD, 30, r2)
    w.note("pagoda_f2_west", 6, 44, r2, r2)

    # West stairwell F2 -> F3 + sealed west pagoda wall from r4 down to r2-1
    w.stairwell(6, 15, r2, r3, step=3, open_top=True, label="pagoda_west_stairs")
    w.wall(5, r4, r2 - 1, ch="|")

    # Floor 3: interior hall running EAST (cols 6..44) with 2nd firebar (vx=2)
    # Solid deck over 36..44 seals F2 from F3 so you MUST traverse F2 West -> F3 East!
    w.deck(16, 44, r3, thick=2)
    w.firebar(25, r3 - 4, tame=False, diff=0.65)
    w.archer(33, r3, perch=2)
    w.pickup(PUP_BOMB, 20, r3)
    w.note("pagoda_f3_east", 6, 44, r3, r3)

    # East stairwell F3 -> Roof (r4)
    w.stairwell(36, 44, r3, r4, step=3, open_top=True, label="pagoda_roof_stairs")

    # Roof (Floor 4): keep stairwell mouth (36..44) one-way, deck on either side!
    w.deck(24, 35, r4, thick=2)
    w.oneway(36, 44, r4)
    w.deck(45, arena_c0 - 1, r4, thick=2)
    w.bat(26, 45, r4 - 4)
    w.slime(26, 35, r4)
    w.pickup(PUP_DRILL, 30, r4)
    w.note("pagoda_roof", 24, arena_c0 - 1, r4, r4)

    for c in range(12, 42, 10):
        w.put(r1 - 3, c, "L")
        w.put(r2 - 3, c, "L")
        w.put(r3 - 3, c, "L")

    return r_arena


def _build_tall_depths(w: World, rng: random.Random, arena_c0: int) -> int:
    """Stage 10 (Ember Dunes, 76x64): 3-screen-tall non-linear cavern labyrinth!
    Start (row 50) -> DROP DOWN west chasm to deep floor (row 70) ->
    RIGHT through stalactite firebar cavern (vx=4) -> UP east chimney to mid
    bridge (row 42) -> LEFT across mid bridge past sawblade -> UP central shaft
    to high rim (row 20) -> RIGHT across high rim -> PLUNGE into boss arena!"""
    r0 = w.r                        # 50 (on 76-row map)
    r_deep = w.rows - 6             # 70 (bottom of screen 3!)
    r_mid = 42                      # middle bridge
    r_high = 20                     # high volcanic rim
    r_arena = w.rows - rng.randint(13, 15)  # ~62

    # Western entrance & plunge shaft (cols 7..19) down to r_deep
    w.ground(7, 10, r0)
    w.drop_chute(11, 19, r0, r_deep, step=8, label="ember_plunge_chute")
    w.wall(20, r_mid + 2, r_deep - 7, ch="|")  # cavern wall forcing the plunge
    w.bat(11, 19, (r0 + r_deep) // 2)
    w.note("ember_plunge", 7, 19, r0, r_deep)

    # Deep subterranean cavern floor (cols 11..46) with stalactites + fast sawblade (vx=2)
    w.ground(11, 46, r_deep)
    ceil_r = r_deep - 8
    for c in range(21, 37):
        for rr in range(r_mid + 2, ceil_r + 1):
            w.put(rr, c, "|")
    for c in range(23, 36, 4):
        w.put(ceil_r + 1, c, "v")
    w.slime(13, 21, r_deep)
    w.saw(22, 36, r_deep, speed=2)
    w.slime(32, 41, r_deep)
    w.pickup(PUP_SHIELD, 23, r_deep)
    w.note("ember_cavern", 11, 46, r_deep, r_deep)

    # East chimney climbing UP from r_deep (70) to r_mid (42) — sealed on east!
    w.wall(47, r_high + 2, r_deep - 1, ch="|")
    w.stairwell(38, 46, r_deep, r_mid, step=3, open_top=True, label="ember_east_chimney")
    w.vbat(39, r_mid + 2, r_deep - 2)

    # Mid ember bridge running LEFT (cols 15..46) with 2nd hover sawblade!
    # Solid deck over 15..37 seals the western chasm from below so you MUST plunge deep first!
    w.deck(15, 37, r_mid, thick=2)
    w.saw(24, 36, r_mid, speed=2)
    w.archer(35, r_mid, perch=2)
    w.pickup(PUP_BOLT, 29, r_mid)
    w.note("ember_mid_west", 15, 46, r_mid, r_mid)

    # Central shaft climbing UP from r_mid (42) to high rim r_high (20)
    w.wall(14, r_high, r_mid - 1, ch="|")
    w.stairwell(15, 23, r_mid, r_high, step=3, open_top=True, label="ember_central_shaft")

    # High volcanic rim running RIGHT (cols 24..arena_c0-1) into the boss drop!
    w.deck(24, arena_c0 - 1, r_high, thick=2)
    w.slime(26, 38, r_high)
    w.bat(28, 46, r_high - 4)
    w.pickup(PUP_WINGS, 36, r_high)
    w.note("ember_high_rim", 24, arena_c0 - 1, r_high, r_high)

    return r_arena


def _build_tall_palace(w: World, rng: random.Random, arena_c0: int) -> int:
    """Stage 11 (Winter Palace, 84x64): 3.2-screen-tall Grand Finale Labyrinth!
    Start (row 58) -> UP west tower to mid gallery (row 36) -> RIGHT past fast
    firebar (vx=4) -> UP central belfry to icy roof (row 12) -> RIGHT ->
    60-ROW GRAND ICE CHUTE PLUNGE to deep cellar (row 74) -> cellar sawblade
    gauntlet -> throne room!"""
    r0 = w.r                        # 58 (on 84-row map)
    r_mid = 36                      # mid gallery
    r_top = 12                      # icy sky roof
    r_cellar = w.rows - 10          # 74 (deep cellar + arena floor!)

    # West tower climb (cols 7..17): r0 (58) -> r_mid (36)
    w.ground(7, 18, r0)
    w.wall(19, r_mid + 2, r_cellar - 7, ch="%")
    w.stairwell(8, 17, r0, r_mid, step=3, open_top=True, label="palace_west_tower")
    w.slime(9, 16, r0)
    w.vbat(9, r_mid + 2, r0 - 1)

    # Mid gallery running RIGHT (cols 18..38) past fast firebar (vx=4)!
    w.deck(18, 30, r_mid, thick=2)
    w.oneway(31, 38, r_mid)
    w.firebar(24, r_mid - 4, tame=False, diff=0.92)
    w.slime(18, 23, r_mid)
    w.pickup(PUP_WINGS, 28, r_mid)
    w.note("palace_mid_gallery", 18, 38, r_mid, r_mid)

    # Central belfry climbing UP from r_mid (36) to icy sky roof r_top (12)
    w.wall(39, r_top + 2, r_mid - 1, ch="%")
    w.stairwell(30, 38, r_mid, r_top, step=3, open_top=True, label="palace_belfry")

    # Icy sky roof (cols 24..39) at r_top: keep belfry mouth (30..38) one-way!
    w.deck(24, 29, r_top, thick=2)
    w.oneway(30, 38, r_top)
    w.deck(39, 39, r_top, thick=2)
    w.archer(26, r_top, perch=2)
    w.bat(26, 44, r_top - 4)
    w.pickup(PUP_BOMB, 33, r_top)
    w.note("palace_sky_roof", 24, 39, r_top, r_top)

    # Grand 62-row ice chute (cols 40..46) sealed on the east up to the ceiling!
    w.wall(arena_c0 - 3, 1, r_cellar - 7, ch="%")
    w.drop_chute(40, arena_c0 - 4, r_top, r_cellar, step=10, label="palace_grand_chute")

    # Deep palace cellar floor (cols 20..arena_c0+2) with hover sawblade & slimes -> throne!
    w.ground(20, arena_c0 + 2, r_cellar)
    w.saw(24, 38, r_cellar, speed=2)
    w.slime(22, 32, r_cellar)
    w.slime(36, arena_c0 - 4, r_cellar)
    w.pickup(PUP_SHIELD, 28, r_cellar)
    w.note("palace_cellar", 20, arena_c0 + 2, r_cellar, r_cellar)

    return r_cellar


TALL_BUILDERS = {
    "spire_tower": _build_tall_spire,
    "sky_shrine": _build_tall_sky_shrine,
    "pagoda": _build_tall_pagoda,
    "depths_plunge": _build_tall_depths,
    "twin_palace": _build_tall_palace,
}


def generate_tall_world(
    seed: int,
    stage_idx: int,
    cols: int,
    rows: int,
    plan: str,
    total_stages: int = 11,
    need_firebar: bool = False,
    history: list | None = None,
    max_attempts: int = 12,
    hop_cap: int = 24,
) -> GeneratedStage:
    assert cols <= 64 and rows <= 96, f"tall stage cap is 96x64, got {rows}x{cols}"
    camp_d = campaign_difficulty(stage_idx, total_stages)
    arena_c0, boss_col, goal_col = cols - 14, cols - 13, cols - 7
    hist_fps = [ensure_fingerprint(h) for h in history] if history else []
    builder = TALL_BUILDERS[plan]
    last_err = ""
    best: tuple[float, GeneratedStage] | None = None

    for attempt in range(max_attempts):
        sub_seed = seed + attempt * 9973
        rng = random.Random(sub_seed)
        floor = rows - 26
        w = World(rng, cols, rows, limit=arena_c0 - 1, start_c=6, start_r=floor, flat=False)
        _stamp_mixed_intro(w.cv, stage_idx, rows)
        arena_floor = builder(w, rng, arena_c0)
        _stamp_mixed_arena(w.cv, arena_floor, arena_c0, cols, rows)

        enemies = _prune(w.enemies, MAX_ENEMIES)
        hazards = w.hazards[:MAX_HAZARDS]
        pickups = w.pickups[:MAX_PICKUPS]
        rows_out = ["".join(r) for r in w.cv]
        grid = TileGrid(rows_out)
        val = validate_level(
            grid, start_col=3, goal_col=goal_col,
            allow_dash=True, allow_walljump=True,
            enemies=tuple(enemies), hazards=tuple(hazards),
        )
        if not val.passed:
            last_err = val.reason
            continue
        chk = _pick_checkpoint(grid, val, goal_col, hazards, enemies)
        if chk is None:
            last_err = "no checkpoint"
            continue
        perr = _place_guaranteed_pickups(pickups, grid, val, goal_col, hazards, camp_d)
        if perr:
            last_err = perr
            continue
        hops = _hops(val)
        if hops > hop_cap:
            last_err = f"too many hops {hops} > {hop_cap}"
            continue
        if len(enemies) < 5:
            last_err = f"too few enemies ({len(enemies)})"
            continue
        if stage_idx >= 3 and len(hazards) < 1:
            last_err = "needs hazard"
            continue
        if need_firebar and not any(h.kind == HZ_FIREBAR for h in hazards):
            last_err = "needs firebar"
            continue

        stage = GeneratedStage(
            seed=seed, used_seed=sub_seed, stage_idx=stage_idx, cols=cols,
            boss_col=boss_col, checkpoint=chk, rows=rows_out, enemies=enemies,
            hazards=hazards, pickups=pickups, placed_chunks=w.placed, validation=val,
            strict_passed=True, archetype=f"tall:{plan}",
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
    raise RuntimeError(f"tall world failed seed={seed} stage={stage_idx} plan={plan}: {last_err}")
