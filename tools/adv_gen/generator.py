"""Seeded constraint-based procedural parkour level generator for BOWKAI Adventure Mode."""

import random
from dataclasses import dataclass, field, replace

from .archetypes import fit_bonus, front_for, mixed_preferences, pick_archetype
from .challenges import (
    ASCENT_CHUNKS,
    CHALLENGE_BUILDERS,
    COMBAT_CHUNKS,
    DASH_PRECISION_CHUNKS,
    DESCENT_CHUNKS,
    FIREBAR_CHUNKS,
    HAZARD_CHUNKS,
    MIXED_ALL,
    MIXED_ARENA_C0,
    MIXED_BOSS_COL,
    MIXED_COLS,
    MIXED_DOWN,
    MIXED_GOAL_COL,
    MIXED_HIGH,
    MIXED_LOW,
    MIXED_ROWS,
    MIXED_UP,
    PRECISION_CHUNKS,
    WALLJUMP_SPIKE_CHUNKS,
    Chunk,
    EN_ARCHER,
    EnemySpec,
    FIREBAR_ARM_PX,
    HazardSpec,
    HZ_FIREBAR,
    PUP_BOLT,
    PUP_HEART,
    PickupSpec,
)
from .fingerprint import StageFingerprint, ensure_fingerprint, extract_fingerprint
from .physics import ADV_COLS, ARENA_ROWS, COL_ONEWAY, COL_SOLID, COL_SPIKE, TileGrid
from .similarity import novelty
from .scorer import (
    campaign_difficulty,
    score_chunk,
    score_trajectory,
    stage_length_for_difficulty,
    target_difficulty,
)
from .validator import Ledge, ValidationResult, find_jump_path, validate_level

MAX_ENEMIES = 10
MAX_HAZARDS = 4
MAX_PICKUPS = 6

# Boss Chambers (26x32 each): adapted from multiplayer arenas with zero environmental hazards
# Stage 1: Daitengu (Flying) — Bamboo Dojo / Peaks style with open upper sky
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

# Stage 2: Shuten-Doji (On-foot) — adapted ONI FORTRESS (no spikes/cracked blocks)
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

# Stage 3: Yamata-no-Orochi (On-foot) — adapted TORII SHRINE (no spikes)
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

# Stage 4: Tamamo-no-Mae (On-foot) — adapted SHADOW CASTLE (no spikes)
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

# Stage 5: Oda Nobunaga (On-foot warlord) — Demon-Market fortress remix (no spikes)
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

# Stage 6: Uesugi Kenshin (Flying duelist) — Sky-Shrine remix with open upper sky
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

# Stage 7: Takeda Shingen (On-foot hunter) — Tiger-Lair remix (no spikes)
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

# Stage 8: Sanada Yukimura (Final duelist) — Crimson-Castle remix (no spikes)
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

BOSS_CHAMBERS = [BOSS_CHAMBER_0, BOSS_CHAMBER_1, BOSS_CHAMBER_2, BOSS_CHAMBER_3,
                 BOSS_CHAMBER_4, BOSS_CHAMBER_5, BOSS_CHAMBER_6, BOSS_CHAMBER_7]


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
    # Torch + bamboo/shoji detail
    canvas[1][3] = "L"
    if stage_idx == 0:
        canvas[21][2] = "T"
        canvas[21][3] = "M"
        canvas[21][4] = "R"
    else:
        canvas[21][2] = "W"
        canvas[21][4] = "L"
    return 22


def _stamp_chunk(canvas: list[list[str]], chunk: Chunk, c0: int, boss_col: int, nrows: int = ARENA_ROWS) -> None:
    for r in range(nrows):
        for dx in range(chunk.width):
            if c0 + dx < boss_col and r < len(chunk.cols):
                canvas[r][c0 + dx] = chunk.cols[r][dx]


def _clear_cols(canvas: list[list[str]], c0: int, c1: int, stage_idx: int, boss_col: int, nrows: int = ARENA_ROWS) -> None:
    ceil_ch = "=" if stage_idx == 0 else "|"
    for c in range(c0, min(boss_col, c1)):
        canvas[0][c] = ceil_ch
        for r in range(1, nrows):
            canvas[r][c] = "."


# Chunk role vocabulary lives in challenges.py (beside the builders); the
# plain import above keeps every name importable from this module too.

# Monotonic unlock schedule: chunk -> minimum campaign difficulty D (0..1).
# A mechanic's first appearance is always sampled tame (see generate_stage),
# so it is introduced in isolation before reuse at full intensity later.
UNLOCK_D = {
    "gap_jump": 0.0,
    "patrol_bridge": 0.0,
    "recovery": 0.0,
    "spike_pit": 0.08,
    "oneway_tiers": 0.08,
    "wall_chimney": 0.20,
    "cracked_gate": 0.20,
    "wall_climb": 0.20,
    "sawblade_archer": 0.28,
    "spike_thread": 0.35,
    "vertical_ascent": 0.35,
    "vertical_descent": 0.35,
    "meat_shaft": 0.50,
    "firebar_cross": 0.50,
    "cracked_chain": 0.50,
    "spike_kick_pit": 0.62,
    "firebar_shaft": 0.62,
    "tight_wall_dash_up": 0.72,
    "spike_descend_dash": 0.72,
    "shaft_up": 0.75,
    "cavern_climb": 0.75,
    "high_road": 0.75,
    "drop_shaft": 0.78,
    "ember_skyway": 0.78,
    "spike_well": 0.80,
    "depth_run": 0.80,
    "depth_run_b": 0.80,
    "firebar_traverse": 0.80,
    "spire_chimney": 0.78,
    "cinder_hop": 0.78,
    "ash_causeway": 0.82,
    "ember_drop": 0.82,
    "low_nest": 0.84,
    "twin_spikes": 0.84,
}
INTRO_TAME_WINDOW = 0.10  # first-seen mechanic sampled at min(diff, unlock+window)
# Mechanics unlocked more than this far below the current difficulty are assumed
# to have been taught by earlier stages, so the intro queue-jump only forces
# mechanics from the current campaign band (intro-before-reuse spans stages).
INTRO_ASSUMED_WINDOW = 0.25

# Minimum nearest-history distance for a shipped stage. Below this the stage
# feels like a reskin of an earlier one, so the sampler keeps trying (the
# attempt loop still bounds the cost, and the last attempts accept the best
# found rather than failing the build).
MIN_NOVELTY = 0.12


def _hz_near_cx(h: HazardSpec, cx: int, cy: int) -> bool:
    """Checkpoint safety: is pixel (cx, cy) inside any hazard's keep-out zone?"""
    if h.kind == HZ_FIREBAR:
        rr = FIREBAR_ARM_PX
        return h.x - rr - 16 <= cx <= h.x + rr + 16 and abs(h.y - (cy + 6)) <= rr + 16
    return h.minx - 16 <= cx <= h.maxx + 16 and abs(h.y - (cy + 6)) <= 24


def _hz_near_hx(h: HazardSpec, hx: int, hy: int) -> bool:
    """Heart-pickup safety: is pixel (hx, hy) inside any hazard's keep-out zone?"""
    if h.kind == HZ_FIREBAR:
        rr = FIREBAR_ARM_PX
        return h.x - rr - 8 <= hx <= h.x + rr + 8 and abs(h.y - hy) <= rr + 8
    return h.minx - 8 <= hx <= h.maxx + 8 and abs(h.y - hy) <= 16


def _shift_enemy(e: EnemySpec, px_off: int) -> EnemySpec:
    """Move a chunk-local enemy to stage coordinates.

    Archers have no patrol bounds and vertical-patrol bats store world Y (not
    X) in minx/maxx, so only horizontal patrols shift their bounds.
    """
    if e.kind == EN_ARCHER:
        return replace(e, x=e.x + px_off, minx=0, maxx=0)
    if e.vx == 0:
        return replace(e, x=e.x + px_off)
    return replace(e, x=e.x + px_off, minx=e.minx + px_off, maxx=e.maxx + px_off)


def _shift_hazard(h: HazardSpec, px_off: int, phase: int | None = None) -> HazardSpec:
    """Move a chunk-local hazard to stage coordinates, optionally overriding a
    firebar's start phase (bars vary it by stage so they don't sweep in lockstep)."""
    h = replace(h, x=h.x + px_off, minx=h.minx + px_off, maxx=h.maxx + px_off)
    if phase is None or h.kind != HZ_FIREBAR:
        return h
    return replace(h, phase=phase)


def _choose_candidate_types(
    rng: random.Random,
    diff: float,
    prev_name: str,
    need_recovery: bool,
    cur_col: int,
    cur_row: int,
    chunk_counts: dict[str, int],
    did_ascent: bool,
    did_descent: bool,
    combat_count: int,
    boss_col: int = 96,
    has_hazard: bool = False,
    difficulty: float = 0.0,
    introduced: frozenset[str] | set[str] = frozenset(),
    archetype: str = "",
) -> list[str]:
    def _locked(name: str) -> bool:
        return UNLOCK_D.get(name, 0.0) > difficulty + 1e-9

    # Force clear verticality arc: climb to upper route around early-mid, descend past midpoint
    ascent_hi = max(44, (boss_col * 46) // 100)
    descent_lo = max(52, (boss_col * 54) // 100)
    if not did_ascent and 20 <= cur_col <= ascent_hi and cur_row >= 16:
        asc = [c for c in ["tight_wall_dash_up", "meat_shaft", "spike_kick_pit", "vertical_ascent"] if not _locked(c) and c != prev_name]
        if asc:
            rng.shuffle(asc)
            return asc
    if did_ascent and not did_descent and cur_row <= 14 and cur_col >= descent_lo:
        desc = [c for c in ["spike_descend_dash", "vertical_descent", "oneway_tiers", "gap_jump"] if not _locked(c) and c != prev_name]
        if desc:
            # Shuffle a copy of the head pair in place: shuffling the slice
            # itself would randomize a temporary and change nothing.
            head = desc[:2]
            rng.shuffle(head)
            return head + desc[2:]

    if need_recovery and chunk_counts.get("recovery", 0) == 0:
        return ["recovery", "patrol_bridge", "gap_jump"]

    has_prec = any(chunk_counts.get(k, 0) > 0 for k in PRECISION_CHUNKS)
    if cur_row <= 14:
        # Upper skyway traversal: keep altitude high and rich with combat/precision obstacles
        pool = ["patrol_bridge", "sawblade_archer", "spike_thread", "cracked_gate", "cracked_chain", "firebar_cross", "oneway_tiers", "gap_jump"]
        if chunk_counts.get("recovery", 0) == 0 and cur_col >= 38:
            pool.append("recovery")
    elif diff < 0.30:
        pool = ["patrol_bridge", "sawblade_archer", "spike_pit", "cracked_gate", "wall_chimney", "oneway_tiers", "gap_jump"]
    elif diff < 0.56:
        pool = ["patrol_bridge", "sawblade_archer", "spike_thread", "spike_pit", "cracked_gate", "cracked_chain", "firebar_cross", "tight_wall_dash_up", "meat_shaft", "spike_kick_pit", "wall_chimney", "wall_climb", "oneway_tiers"]
    else:
        pool = ["tight_wall_dash_up", "spike_descend_dash", "spike_kick_pit", "meat_shaft", "firebar_shaft", "firebar_cross", "spike_thread", "sawblade_archer", "patrol_bridge", "spike_pit", "cracked_gate", "cracked_chain", "wall_climb", "wall_chimney"]
    # Monotonic unlock gate: later mechanics simply do not exist early
    pool = [p for p in pool if not _locked(p)]
    if not pool:
        pool = ["gap_jump", "patrol_bridge", "oneway_tiers"]

    # Cap repeats per chunk type (scales for longer stages) and disallow consecutive repeats
    max_rep = 3 if boss_col > 120 else 2
    filtered = []
    for p in pool:
        if p == prev_name:
            continue
        cap = 1 if p in ("recovery", "vertical_ascent", "vertical_descent", "spike_descend_dash", "tight_wall_dash_up", "firebar_shaft") else (2 if p == "gap_jump" and boss_col > 120 else (1 if p == "gap_jump" else max_rep))
        if chunk_counts.get(p, 0) < cap:
            filtered.append(p)
    if not filtered:
        filtered = [p for p in pool if p != prev_name] or pool

    rng.shuffle(filtered)
    # Campaign-history archetype steering: front this stage's structural
    # pools (early vs late) without touching unlocks, caps, or the
    # intro-isolation and hazard/combat/precision priorities below.
    if archetype:
        t = cur_col / max(1, boss_col)
        ordered = [p for p in front_for(archetype, t) if p in filtered]
        if ordered:
            filtered = ordered + [p for p in filtered if p not in ordered]
    # Intro-before-reuse: a newly unlocked mechanic jumps the queue once so the
    # player meets it in isolation before it is mixed into the general rotation.
    unseen = [p for p in filtered if p in UNLOCK_D and UNLOCK_D[p] > 0.0 and p not in introduced]
    if unseen:
        unseen.sort(key=lambda p: UNLOCK_D[p])
        first = unseen[0]
        filtered = [first] + [p for p in filtered if p != first]
        return filtered[:4]
    # Bias hazard, Meat Boy precision, and combat chunks ahead of bare terrain
    if cur_col >= 36 and not has_hazard and any(p in pool for p in HAZARD_CHUNKS):
        hz_first = [p for p in filtered if p in HAZARD_CHUNKS]
        others = [p for p in filtered if p not in HAZARD_CHUNKS]
        if hz_first:
            filtered = hz_first + others
    elif cur_col >= 18 and not has_prec:
        prec_first = [p for p in filtered if p in PRECISION_CHUNKS]
        others = [p for p in filtered if p not in PRECISION_CHUNKS]
        filtered = prec_first + others
    elif cur_col >= 18 and combat_count < 2:
        combat_first = [p for p in filtered if p in COMBAT_CHUNKS]
        others = [p for p in filtered if p not in COMBAT_CHUNKS]
        filtered = combat_first + others
    return filtered[:4]


def _decorate_background(canvas: list[list[str]], rng: random.Random, stage_idx: int, boss_col: int = 96) -> None:
    """Add safe decorative lanterns, bamboo stalks, or backdrop pillars in empty upper sky tiles."""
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


@dataclass
class _Placement:
    """Inputs for one candidate-chunk scan. The scan stamps and clears
    `canvas` while probing, so the buffer is shared rather than copied."""

    canvas: list[list[str]]
    rng: random.Random
    stage_idx: int
    boss_col: int
    camp_d: float
    tdiff: float
    cur_col: int
    cur_row: int
    prev_name: str
    prev_exit_ledge: Ledge
    allow_dash_here: bool
    placed: list[PlacedChunk]
    chunk_counts: dict[str, int]
    enemies: list[EnemySpec]
    hazards: list[HazardSpec]
    combat_count: int
    introduced: set[str]
    solo_bar: bool
    firebar_seen: bool
    nrows: int = ARENA_ROWS
    tight: bool = False
    # Soft per-chunk fitness nudges from the campaign-history archetype.
    arch_fit: dict = field(default_factory=dict)


def _chunk_tuning(
    cname: str,
    tdiff: float,
    introduced: set[str],
    camp_d: float,
    placed: list[PlacedChunk],
    firebar_seen: bool,
) -> tuple[float, bool]:
    """Difficulty for one candidate chunk, plus whether it must be sampled tame.

    Intro-before-reuse: the first sighting of a mechanic is sampled tame. The
    campaign's first firebar is always that tame intro -- a lone slow bar so
    the player learns the timing before meeting fast ones. Later stages
    showcase full-speed bars instead.
    """
    eff_cap = UNLOCK_D.get(cname, 0.0) + INTRO_TAME_WINDOW
    is_intro = cname not in introduced and UNLOCK_D.get(cname, 0.0) > 0.0
    first_bar_stage = cname in FIREBAR_CHUNKS and not firebar_seen and not any(
        p.name in FIREBAR_CHUNKS for p in placed
    )
    showcase = (
        cname in FIREBAR_CHUNKS
        and camp_d >= 0.60
        and not first_bar_stage
        and not any(p.name in FIREBAR_CHUNKS for p in placed)
    )
    eff_diff = min(tdiff, eff_cap) if is_intro else tdiff
    if showcase:
        eff_diff = max(eff_diff, 0.80)
    # Force tame explicitly: float caps like 0.5 + 0.1 sit exactly on the
    # builder's `< 0.60` boundary and must not leak a fast bar.
    force_tame = (is_intro or first_bar_stage) and cname in FIREBAR_CHUNKS and not showcase
    return eff_diff, force_tame


def _select_chunk(st: _Placement, cand_types: list[str]):
    """Probe every candidate chunk type and keep the best-fitting placement.

    Returns (fit, place_c, chunk, bridge, entry_ledge, exit_ledge) or None.
    Probes stamp and clear st.canvas in place; the winner is re-stamped by the
    caller.
    """
    best_tuple = None
    for cname in cand_types:
        if cname == st.prev_name:
            continue
        builder = CHALLENGE_BUILDERS[cname]
        eff_diff, force_tame = _chunk_tuning(
            cname, st.tdiff, st.introduced, st.camp_d, st.placed, st.firebar_seen
        )
        for _sample in range(3):
            if st.tight:
                ch = builder(st.rng, st.cur_row, eff_diff, theme=st.stage_idx, nrows=st.nrows,
                             **({"tame": True} if force_tame else {}))
            else:
                ch = builder(st.rng, st.cur_row, eff_diff, theme=st.stage_idx, **({"tame": True} if force_tame else {}))
            # The intro bar stands alone: skip hazard-bearing chunks for the
            # rest of its stage.
            if st.solo_bar and ch.hazards:
                continue
            if st.cur_col + ch.width > st.boss_col - 2:
                continue
            if st.tight:
                gap_before = st.rng.randint(0, 1)
            elif cname in ("recovery", "vertical_ascent", "vertical_descent"):
                gap_before = 0 if cname == "recovery" else st.rng.randint(0, 1)
            elif st.cur_col < 32:
                gap_before = 1 if st.cur_col > 8 else 0
            elif st.tdiff < 0.60:
                gap_before = st.rng.randint(1, 2)
            else:
                gap_before = st.rng.randint(1, 3)
            place_c = st.cur_col + gap_before
            if place_c + ch.width > st.boss_col - 2:
                continue

            _clear_cols(st.canvas, st.cur_col, place_c + ch.width, st.stage_idx, st.boss_col, st.nrows)
            _stamp_chunk(st.canvas, ch, place_c, st.boss_col, st.nrows)
            grid_tmp = TileGrid(["".join(r) for r in st.canvas])

            px_off = place_c * 8
            ch_enemies_shifted = tuple(_shift_enemy(e, px_off) for e in ch.enemies)
            ch_haz_shifted = tuple(_shift_hazard(h, px_off) for h in ch.hazards)

            entry_ledge = Ledge(
                row=ch.entry_row,
                c_start=place_c + ch.entry_span[0],
                c_end=place_c + ch.entry_span[1],
                kind=COL_SOLID,
            )
            bridge = find_jump_path(
                grid_tmp,
                st.prev_exit_ledge,
                entry_ledge,
                allow_walljump=True,
                allow_dash=st.allow_dash_here,
                enemies=ch_enemies_shifted,
                hazards=ch_haz_shifted,
            )
            if not bridge.reachable:
                continue

            exit_ledge = Ledge(
                row=ch.exit_row,
                c_start=place_c + ch.exit_span[0],
                c_end=place_c + ch.exit_span[1],
                kind=COL_SOLID,
            )
            if ch.entry_span != ch.exit_span or ch.entry_row != ch.exit_row:
                sub_val = validate_level(
                    grid_tmp,
                    start_col=entry_ledge.c_start,
                    goal_col=exit_ledge.c_start,
                    allow_dash=st.allow_dash_here,
                    allow_walljump=True,
                    min_col=place_c,
                    max_col=place_c + ch.width,
                    enemies=ch_enemies_shifted,
                    hazards=ch_haz_shifted,
                )
                if not sub_val.passed:
                    continue

            fit = score_chunk(ch, bridge, st.tdiff, chunk_counts=st.chunk_counts) + st.rng.uniform(-0.08, 0.08)
            if cname in ASCENT_CHUNKS or cname in DESCENT_CHUNKS:
                fit += 0.35
            if cname in DASH_PRECISION_CHUNKS and not any(p.name in DASH_PRECISION_CHUNKS for p in st.placed):
                fit += 0.30
            if st.camp_d >= 0.60 and cname in FIREBAR_CHUNKS and not any(p.name in FIREBAR_CHUNKS for p in st.placed):
                # Late stages must showcase a firebar; make the first one sticky
                # instead of hoping it wins the fitness lottery.
                fit += 0.55
            if cname in WALLJUMP_SPIKE_CHUNKS and not any(p.name in WALLJUMP_SPIKE_CHUNKS for p in st.placed):
                fit += 0.25
            elif cname in COMBAT_CHUNKS and st.combat_count < 2:
                fit += 0.15
            # Campaign-history archetype steering: soft fitness nudge only.
            # Unlocks, validation, and difficulty matching still decide.
            fit += st.arch_fit.get(cname, 0.0)
            if len(st.enemies) + len(ch.enemies) > MAX_ENEMIES:
                fit -= 0.15
            if len(st.hazards) + len(ch.hazards) > MAX_HAZARDS:
                fit -= 0.15

            if best_tuple is None or fit > best_tuple[0]:
                best_tuple = (fit, place_c, ch, bridge, entry_ledge, exit_ledge)
    return best_tuple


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
    """Safe standable ledges for guaranteed pickups, best-first:
    (hazard penalty, distance from mid-stage, x, y)."""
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
    """Guarantee a heart on a validated ledge, plus a second pickup on long
    stages. Returns an error string when no safe ledge exists, else None."""
    mid_col = boss_col // 2
    used_px = {p.x for p in pickups}
    # At least one PUP_HEART on a validated standable ledge (non-solid, non-spike).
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
    # Deliberate call, not seed luck: the longest stages (D>=0.70) ship at least
    # two pickups, a heart plus one special, so the hardest stretch is never
    # the stingiest.
    if camp_d >= 0.70 and len(pickups) < 2:
        cand_extra = [s for s in _safe_ledge_spots(grid, val, boss_col, hazards, mid_col) if s[2] not in used_px]
        if not cand_extra:
            return "No second safe standable ledge found for late-stage pickup"
        _, _, ex, ey = cand_extra[0]
        if len(pickups) >= MAX_PICKUPS:
            return "No pickup slot left for late-stage second pickup"
        pickups.append(PickupSpec(PUP_BOLT, ex, ey))

    # Every pickup must sit clear of solid/spike tiles and above a standable ledge.
    for p in pickups:
        pc = p.x >> 3
        pr = (p.y - 24) >> 3
        if grid.col_at_rc(pr, pc) >= COL_SPIKE or not any(
            grid.col_at_rc(pr + dr, pc) in (COL_SOLID, COL_ONEWAY) for dr in range(1, 6)
        ):
            return "Pickup placed inside solid/spike or without nearby standable ledge"
    return None


def generate_stage(
    seed: int,
    stage_idx: int = 0,
    max_attempts: int = 20,
    total_cols: int | None = None,
    boss_chamber_idx: int | None = None,
    total_stages: int = 4,
    difficulty: float | None = None,
    firebar_seen: bool = False,
    history: list | None = None,
    archetype: str | None = None,
    novelty_picks: int = 1,
) -> GeneratedStage:
    """Generate a complete validated 26xN parkour stage deterministically from seed.

    difficulty D in [0..1] defaults to stage_idx/(total_stages-1) so the
    campaign ramps monotonically no matter how many stages exist. When
    total_cols is None it is derived from D (128 -> 224) for longer later
    levels; pass an explicit width to override (e.g. hand-tuned stages).

    history (GeneratedStage list or fingerprints) makes the generator
    campaign-aware: it steers this stage toward the least-used eligible
    gameplay archetype and, with novelty_picks > 1, keeps the most novel
    of the first strict-passing candidates. Deterministic and optional --
    without history the generator behaves exactly as before.
    """
    camp_d = difficulty if difficulty is not None else campaign_difficulty(stage_idx, total_stages)
    if total_cols is None:
        total_cols = stage_length_for_difficulty(camp_d)
    boss_col = total_cols - 32
    bc_idx = stage_idx if boss_chamber_idx is None else boss_chamber_idx
    boss_row = 23 if bc_idx == 0 else 22
    last_err = ""
    hist_fps = [ensure_fingerprint(h) for h in history] if history else []
    arch = archetype or pick_archetype(hist_fps, camp_d, "flat", stage_idx, seed)
    arch_fit = fit_bonus(arch)
    winners: list[tuple[bool, float, GeneratedStage]] = []

    for attempt in range(max_attempts):
        sub_seed = seed + attempt * 9973
        rng = random.Random(sub_seed)
        canvas = [["." for _ in range(total_cols)] for _ in range(ARENA_ROWS)]
        for c in range(total_cols):
            canvas[0][c] = "=" if stage_idx == 0 else "|"

        cur_row = _stamp_intro(canvas, stage_idx)
        _stamp_boss_chamber(canvas, bc_idx, boss_col)

        cur_col = 7
        prev_exit_ledge = Ledge(row=cur_row, c_start=1, c_end=6, kind=COL_SOLID)
        placed: list[PlacedChunk] = []
        enemies: list[EnemySpec] = []
        hazards: list[HazardSpec] = []
        pickups: list[PickupSpec] = []
        undo_stack: list[tuple[int, int, int, str, float, Ledge]] = []
        chunk_counts: dict[str, int] = {}
        prev_name = ""
        fatigue = 0.0
        backtracks = 0
        did_ascent = False
        did_descent = False
        combat_count = 0
        # Once the campaign's first firebar is placed, this stage ships no
        # further hazards: the intro bar stands alone.
        solo_bar = False

        while cur_col < boss_col - 10:
            rem = boss_col - cur_col
            if rem <= 12:
                break

            tdiff = target_difficulty(cur_col, gauntlet_end=boss_col - 1, stage_idx=stage_idx, total_stages=total_stages, difficulty=camp_d)
            mid_lo = (boss_col * 48) // 100
            mid_hi = (boss_col * 68) // 100
            need_rec = (fatigue >= 1.45) or (mid_lo <= cur_col <= mid_hi and chunk_counts.get("recovery", 0) == 0 and prev_name != "recovery" and did_descent)
            introduced = {p.name for p in placed} | {name for name, u in UNLOCK_D.items() if u < camp_d - INTRO_ASSUMED_WINDOW}
            cand_types = _choose_candidate_types(
                rng,
                tdiff,
                prev_name,
                need_recovery=need_rec,
                cur_col=cur_col,
                cur_row=cur_row,
                chunk_counts=chunk_counts,
                did_ascent=did_ascent,
                did_descent=did_descent,
                combat_count=combat_count,
                boss_col=boss_col,
                has_hazard=(len(hazards) > 0),
                difficulty=camp_d,
                introduced=introduced,
                archetype=arch,
            )
            # Tutorial: no dash-gated jumps until the player has room to learn them
            allow_dash_here = (cur_col >= 18) and (camp_d > 0.05 or cur_col >= 40)

            best_tuple = _select_chunk(
                _Placement(
                    canvas=canvas,
                    rng=rng,
                    stage_idx=stage_idx,
                    boss_col=boss_col,
                    camp_d=camp_d,
                    tdiff=tdiff,
                    cur_col=cur_col,
                    cur_row=cur_row,
                    prev_name=prev_name,
                    prev_exit_ledge=prev_exit_ledge,
                    allow_dash_here=allow_dash_here,
                    placed=placed,
                    chunk_counts=chunk_counts,
                    enemies=enemies,
                    hazards=hazards,
                    combat_count=combat_count,
                    introduced=introduced,
                    solo_bar=solo_bar,
                    firebar_seen=firebar_seen,
                    arch_fit=arch_fit,
                ),
                cand_types,
            )

            if best_tuple is None:
                _clear_cols(canvas, cur_col, boss_col - 1, stage_idx, boss_col)
                if backtracks < 3 and placed:
                    last_p = placed.pop()
                    en_n, hz_n, pu_n, old_prev, old_fat, old_exit = undo_stack.pop()
                    enemies = enemies[:en_n]
                    hazards = hazards[:hz_n]
                    pickups = pickups[:pu_n]
                    chunk_counts[last_p.name] = max(0, chunk_counts.get(last_p.name, 1) - 1)
                    if last_p.name in COMBAT_CHUNKS:
                        combat_count = max(0, combat_count - 1)
                    did_ascent = any(p.name in ASCENT_CHUNKS for p in placed)
                    did_descent = any(p.name in DESCENT_CHUNKS for p in placed)
                    solo_bar = not firebar_seen and any(h.kind == HZ_FIREBAR for h in hazards)
                    prev_name = old_prev
                    fatigue = old_fat
                    _clear_cols(canvas, last_p.c_start, boss_col - 1, stage_idx, boss_col)
                    cur_col = last_p.c_start
                    cur_row = last_p.entry_row
                    prev_exit_ledge = old_exit
                    backtracks += 1
                    continue
                else:
                    if prev_name == "gap_jump":
                        fb_name = "recovery" if chunk_counts.get("recovery", 0) == 0 else "patrol_bridge"
                    else:
                        # Any non-gap previous chunk falls back to a plain gap
                        # (prev_name == "patrol_bridge" lands here too).
                        fb_name = "gap_jump"
                    gap_ch = CHALLENGE_BUILDERS[fb_name](rng, cur_row, 0.2, theme=stage_idx)
                    if cur_col + gap_ch.width <= boss_col - 2:
                        _stamp_chunk(canvas, gap_ch, cur_col, boss_col)
                        best_tuple = (
                            0.5,
                            cur_col,
                            gap_ch,
                            find_jump_path(TileGrid(["".join(r) for r in canvas]), prev_exit_ledge, Ledge(gap_ch.entry_row, cur_col, cur_col + gap_ch.entry_span[1], COL_SOLID)),
                            None,
                            Ledge(gap_ch.exit_row, cur_col + gap_ch.exit_span[0], cur_col + gap_ch.exit_span[1], COL_SOLID),
                        )
                    else:
                        break

            _, place_c, ch, bridge, _en, exit_ledge = best_tuple
            _clear_cols(canvas, cur_col, place_c + ch.width, stage_idx, boss_col)
            _stamp_chunk(canvas, ch, place_c, boss_col)
            undo_stack.append((len(enemies), len(hazards), len(pickups), prev_name, fatigue, prev_exit_ledge))

            px_off = place_c * 8
            for e in ch.enemies:
                if len(enemies) < MAX_ENEMIES:
                    se = _shift_enemy(e, px_off)
                    if se.kind == EN_ARCHER and not se.tmr:
                        se = replace(se, tmr=50)
                    enemies.append(se)
            firebars_before = sum(1 for h in hazards if h.kind == HZ_FIREBAR)
            for h in ch.hazards:
                if len(hazards) < MAX_HAZARDS:
                    if h.kind == HZ_FIREBAR:
                        first_ever = not firebar_seen and firebars_before == 0
                        # Showcase bars vary their start phase by stage so the
                        # shipped fast bars do not all sweep in lockstep; the
                        # intro bar keeps phase 0.
                        phase = h.phase if (first_ever or camp_d < 0.60) else (stage_idx * 8) % 32
                        hazards.append(_shift_hazard(h, px_off, phase=phase))
                        if first_ever:
                            solo_bar = True
                    else:
                        hazards.append(_shift_hazard(h, px_off))
            for p in ch.pickups:
                if len(pickups) < MAX_PICKUPS:
                    pickups.append(PickupSpec(p.kind, p.x + px_off, p.y))

            real_d = 0.65 * ch.base_diff + 0.35 * score_trajectory(bridge)
            placed.append(PlacedChunk(ch.name, place_c, place_c + ch.width - 1, ch.entry_row, ch.exit_row, tdiff, real_d))
            chunk_counts[ch.name] = chunk_counts.get(ch.name, 0) + 1
            if ch.name in ASCENT_CHUNKS:
                did_ascent = True
            if ch.name in DESCENT_CHUNKS:
                did_descent = True
            if ch.name in COMBAT_CHUNKS:
                combat_count += 1

            if ch.name == "recovery":
                fatigue = 0.0
            else:
                fatigue += real_d

            prev_name = ch.name
            cur_row = ch.exit_row
            cur_col = place_c + ch.width
            prev_exit_ledge = exit_ledge

        # Bridge final gap smoothly from cur_col into Boss Chamber (boss_col, boss_row)
        if cur_col < boss_col:
            bridge_row = max(boss_row - 2, min(23, cur_row))
            step_c = cur_col + (2 if boss_col - cur_col >= 5 else 0)
            for c in range(step_c, boss_col):
                canvas[bridge_row][c] = "#"
                for r in range(bridge_row + 1, 26):
                    canvas[r][c] = "%"
            for c in range(max(7, step_c - 1), boss_col + 2):
                for r in range(max(1, min(bridge_row, boss_row) - 4), min(bridge_row, boss_row)):
                    if canvas[r][c] in ("#", "%", "=", "|", "^", "v", "*"):
                        canvas[r][c] = "."

        _decorate_background(canvas, rng, stage_idx, boss_col=boss_col)
        rows_out = ["".join(r) for r in canvas]
        grid = TileGrid(rows_out)
        val = validate_level(
            grid,
            start_col=3,
            goal_col=boss_col,
            allow_dash=True,
            allow_walljump=True,
            enemies=tuple(enemies),
            hazards=tuple(hazards),
        )
        if not val.passed:
            last_err = val.reason
            continue

        chk_spot = _pick_checkpoint(grid, val, boss_col, hazards, enemies)
        if chk_spot is None:
            last_err = "No safe mid-stage checkpoint ledge found"
            continue
        chk_x, chk_y = chk_spot

        pup_err = _place_guaranteed_pickups(pickups, grid, val, boss_col, hazards, camp_d)
        if pup_err is not None:
            last_err = pup_err
            continue

        distinct_types = len({p.name for p in placed})
        has_vert = did_ascent and did_descent
        has_consec = any(placed[idx].name == placed[idx + 1].name for idx in range(len(placed) - 1))
        has_prec_chunk = any(p.name in PRECISION_CHUNKS for p in placed)
        has_wj_spike = any(p.name in WALLJUMP_SPIKE_CHUNKS for p in placed)
        has_firebar = any(p.name in FIREBAR_CHUNKS for p in placed)
        # Scaled quality gate: tutorial passes easy, late stages must prove density.
        # Thresholds rise monotonically with campaign difficulty camp_d.
        need_combat = 0 if camp_d < 0.10 else (1 if camp_d < 0.30 else (2 if camp_d < 0.70 else 3))
        need_en = 0 if camp_d < 0.10 else (5 if camp_d < 0.70 else 7)
        # Hazard chunks unlock at 0.28 (sawblade) / 0.50 (firebar), so early
        # tutorial stages legitimately ship hazard-free.
        need_haz = 0 if camp_d < 0.30 else 1
        need_types = 2 if camp_d < 0.10 else (3 if camp_d < 0.30 else (4 if camp_d < 0.70 else 5))
        need_vert = camp_d >= 0.35 and boss_col >= 120
        need_prec = camp_d >= 0.35
        need_wj = camp_d >= 0.50
        need_firebar = camp_d >= 0.60
        meets_strict = (
            combat_count >= need_combat
            and len(enemies) >= need_en
            and len(hazards) >= need_haz
            and distinct_types >= need_types
            and (has_vert or not need_vert)
            and (has_prec_chunk or not need_prec)
            and (has_wj_spike or not need_wj)
            and (has_firebar or not need_firebar)
            and not has_consec
        )
        # Enforce combat chunks, verticality, diversity, & no consecutive repeats unless in final fallback window
        strict_gate = attempt < (max_attempts - 3)
        if strict_gate and not meets_strict:
            last_err = (
                f"Quality gate unmet D={camp_d:.2f} (combat={combat_count}/{need_combat}, en={len(enemies)}/{need_en}, haz={len(hazards)}/{need_haz}, "
                f"types={distinct_types}/{need_types}, vert={did_ascent}/{did_descent}, firebar={has_firebar}, consec={has_consec})"
            )
            continue

        stage = GeneratedStage(
            seed=seed,
            used_seed=sub_seed,
            stage_idx=stage_idx,
            cols=total_cols,
            boss_col=boss_col,
            checkpoint=(chk_x, chk_y),
            rows=rows_out,
            enemies=enemies,
            hazards=hazards,
            pickups=pickups,
            placed_chunks=placed,
            validation=val,
            strict_passed=meets_strict,
            archetype=arch,
        )
        if not hist_fps:
            return stage
        # Campaign-aware: keep the most novel of the first strict passes.
        # Novelty never overrides playability -- validation and the strict
        # gate already passed; this only chooses among playable winners.
        winners.append((meets_strict, novelty(extract_fingerprint(stage), hist_fps), stage))
        if len(winners) >= max(1, novelty_picks):
            winners.sort(key=lambda w: (w[0], w[1]), reverse=True)
            # Novelty floor: a winner that echoes history too closely sends
            # the sampler back for another attempt (bounded by the for
            # loop). Validation and the strict gate already passed, so this
            # only spends attempts, never ships a worse stage.
            if winners[0][1] >= MIN_NOVELTY or attempt >= max_attempts - 1:
                break
            winners.pop()

    if winners:
        winners.sort(key=lambda w: (w[0], w[1]), reverse=True)
        return winners[0][2]
    raise RuntimeError(f"Failed to validate generated stage for seed={seed} after {max_attempts} attempts: {last_err}")


def _mixed_phase(cur_col: int, up_end: int = 16, high_end: int = 26, down_end: int = 34) -> str:
    """Snake phase by column. Ends scale with stage width (and spine: a
    sky-spine stage stretches HIGH, a depths-spine stage starts LOW early)."""
    if cur_col < up_end:
        return "UP"
    if cur_col < high_end:
        return "HIGH"
    if cur_col < down_end:
        return "DOWN"
    return "LOW"


_MIXED_POOLS = {
    "UP": ["shaft_up", "cavern_climb", "spire_chimney"],
    "HIGH": ["high_road", "firebar_traverse", "ember_skyway", "cinder_hop", "ash_causeway"],
    "DOWN": ["drop_shaft", "spike_well", "ember_drop"],
    "LOW": ["depth_run", "depth_run_b", "low_nest", "twin_spikes"],
}


def _mixed_candidates(rng: random.Random, phase: str, prev_name: str,
                      chunk_counts: dict[str, int], camp_d: float,
                      firebar_placed: bool,
                      ban: frozenset[str] = frozenset()) -> list[str]:
    pool = [p for p in _MIXED_POOLS[phase]
            if p != prev_name and chunk_counts.get(p, 0) < 2 and p not in ban]
    if not pool:
        pool = ([p for p in _MIXED_POOLS[phase] if p != prev_name and p not in ban]
                or [p for p in _MIXED_POOLS[phase] if p not in ban]
                or [p for p in _MIXED_POOLS[phase] if p != prev_name]
                or _MIXED_POOLS[phase])
    rng.shuffle(pool)
    if phase == "HIGH" and camp_d >= 0.60 and not firebar_placed:
        fb = [p for p in pool if p in FIREBAR_CHUNKS]
        if fb:
            pool = fb + [p for p in pool if p not in FIREBAR_CHUNKS]
    if phase == "LOW" and firebar_placed:
        # A hazard is already placed: prefer the saw-less traverse so the
        # run does not hinge on a second patrol-timing validation.
        nobar = [p for p in pool if p == "depth_run_b"]
        if nobar:
            pool = nobar + [p for p in pool if p != "depth_run_b"]
    return pool[:4]


def _stamp_mixed_intro(canvas: list[list[str]], stage_idx: int, nrows: int = MIXED_ROWS) -> int:
    """Safe start room for mixed stages: floor row nrows-26, solid below,
    left wall."""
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


def _stamp_mixed_arena(canvas: list[list[str]], floor_row: int, arena_c0: int = MIXED_ARENA_C0, ncols: int = MIXED_COLS, nrows: int = MIXED_ROWS) -> int:
    """Compact end arena: open drop shaft above, flat floor, solid right edge.
    The boss-floor scan takes the topmost solid at boss_col+4, so every row
    above the floor stays empty in the arena columns."""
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


def generate_mixed_stage(seed: int, stage_idx: int = 8, max_attempts: int = 20,
                          cols: int = MIXED_COLS, rows: int = MIXED_ROWS, total_stages: int = 11,
                          firebar_seen: bool = True,
                          ban: frozenset[str] | set[str] = frozenset(),
                          history: list | None = None,
                          archetype: str | None = None,
                          novelty_picks: int = 1,
                          bands: tuple[int, int, int] | None = None) -> GeneratedStage:
    """Generate a validated mixed tall stage: climb, traverse high, drop,
    run the depths, then fall into a compact end arena.

    Same left-to-right probe machinery as flat stages, but the pools follow a
    vertical snake schedule and the finale is a stamped arena instead of the
    32-column boss chamber. `ban` excludes chunk types from every phase pool
    so shipped stages can lock distinct skeletons by construction. `rows`
    scales the map vertically (64-stride buffer caps both axes at 64) and
    `bands` sets the (UP, HIGH, DOWN) phase ends: a sky spine stretches HIGH,
    a depths spine starts LOW early.

    `history` (GeneratedStage list or fingerprints) steers phase picks
    toward the least-used chunks via soft fitness nudges and, with
    novelty_picks > 1, keeps the most novel of the first strict passes.
    """
    assert cols <= 64, "tall 64-stride map caps mixed stages at 64 cols"
    assert rows <= 64, "tall 64-stride map caps mixed stages at 64 rows"
    camp_d = campaign_difficulty(stage_idx, total_stages)
    assert camp_d >= 0.75, "mixed pools unlock at D>=0.75"
    arena_c0, boss_col, goal_col = cols - 14, cols - 13, cols - 7
    # Classic 60-wide ends (16/26/34, caps +2) reproduce exactly at cols=60;
    # wider/narrower stages scale proportionally unless bands override.
    up_end, high_end, down_end = bands if bands is not None else (
        round(cols * 16 / 60), round(cols * 26 / 60), round(cols * 34 / 60))
    last_err = ""
    hist_fps = [ensure_fingerprint(h) for h in history] if history else []
    # Least-used chunk per phase first: soft nudge, bans/unlocks still rule.
    # Weighted to beat sampling noise (uniform +/-0.08): without this the
    # fitness landscape converges every seed onto the same skeleton and the
    # novelty floor can never be satisfied.
    _prefs = mixed_preferences(hist_fps)
    arch_fit: dict[str, float] = {}
    for _phase, _pool in (("UP", MIXED_UP), ("HIGH", MIXED_HIGH),
                          ("DOWN", MIXED_DOWN), ("LOW", MIXED_LOW)):
        _ordered = _prefs.get(_phase, list(_pool))
        _n = len(_ordered)
        for _rank, _nm in enumerate(_ordered):
            arch_fit[_nm] = 0.30 * (1.0 - _rank / max(1, _n - 1))
    winners: list[tuple[bool, float, GeneratedStage]] = []

    for attempt in range(max_attempts):
        sub_seed = seed + attempt * 9973
        rng = random.Random(sub_seed)
        canvas = [["." for _ in range(cols)] for _ in range(rows)]
        for c in range(cols):
            canvas[0][c] = "|"

        cur_row = _stamp_mixed_intro(canvas, stage_idx, rows)
        cur_col = 7
        prev_exit_ledge = Ledge(row=cur_row, c_start=1, c_end=6, kind=COL_SOLID)
        placed: list[PlacedChunk] = []
        enemies: list[EnemySpec] = []
        hazards: list[HazardSpec] = []
        pickups: list[PickupSpec] = []
        undo_stack: list[tuple[int, int, int, str, Ledge]] = []
        chunk_counts: dict[str, int] = {}
        prev_name = ""
        backtracks = 0

        while cur_col < arena_c0 - 6:
            phase = _mixed_phase(cur_col, up_end, high_end, down_end)
            # Per-phase end caps keep each snake segment inside its zone so
            # the next phase always has room (probe bound = cap + 2).
            cap = {"UP": up_end + 2, "HIGH": high_end + 2, "DOWN": down_end + 2, "LOW": arena_c0 + 1}[phase]
            tdiff = target_difficulty(cur_col, gauntlet_end=arena_c0 - 1,
                                      stage_idx=stage_idx, total_stages=total_stages,
                                      difficulty=camp_d)
            introduced = {p.name for p in placed} | {name for name, u in UNLOCK_D.items() if u < camp_d - INTRO_ASSUMED_WINDOW}
            allow_dash_here = cur_col >= 18
            firebar_placed = any(h.kind == HZ_FIREBAR for h in hazards)
            cand_types = _mixed_candidates(rng, phase, prev_name, chunk_counts, camp_d, firebar_placed, ban)
            best_tuple = _select_chunk(
                _Placement(
                    canvas=canvas,
                    rng=rng,
                    stage_idx=stage_idx,
                    camp_d=camp_d,
                    tdiff=tdiff,
                    cur_col=cur_col,
                    cur_row=cur_row,
                    prev_name=prev_name,
                    prev_exit_ledge=prev_exit_ledge,
                    allow_dash_here=allow_dash_here,
                    nrows=rows,
                    tight=True,
                    boss_col=cap + 2,
                    placed=placed,
                    chunk_counts=chunk_counts,
                    enemies=enemies,
                    hazards=hazards,
                    combat_count=0,
                    introduced=introduced,
                    solo_bar=False,
                    firebar_seen=firebar_seen,
                    arch_fit=arch_fit,
                ),
                cand_types,
            )

            if best_tuple is None:
                _clear_cols(canvas, cur_col, arena_c0 - 1, stage_idx, arena_c0 + 3, rows)
                if backtracks < 3 and placed:
                    last_p = placed.pop()
                    en_n, hz_n, pu_n, old_prev, old_exit = undo_stack.pop()
                    enemies = enemies[:en_n]
                    hazards = hazards[:hz_n]
                    pickups = pickups[:pu_n]
                    chunk_counts[last_p.name] = max(0, chunk_counts.get(last_p.name, 1) - 1)
                    prev_name = old_prev
                    _clear_cols(canvas, last_p.c_start, arena_c0 - 1, stage_idx, arena_c0 + 3, rows)
                    cur_col = last_p.c_start
                    cur_row = last_p.entry_row
                    prev_exit_ledge = old_exit
                    backtracks += 1
                    continue
                else:
                    fb = None
                    for _fb_try in range(5):
                        cand = CHALLENGE_BUILDERS["depth_run_b"](rng, cur_row, 0.3)
                        if cur_col + cand.width <= arena_c0 - 1:
                            fb = cand
                            break
                    if fb is not None:
                        _stamp_chunk(canvas, fb, cur_col, arena_c0 + 1, rows)
                        best_tuple = (
                            0.5,
                            cur_col,
                            fb,
                            find_jump_path(TileGrid(["".join(r) for r in canvas]), prev_exit_ledge, Ledge(fb.entry_row, cur_col, cur_col + fb.entry_span[1], COL_SOLID)),
                            None,
                            Ledge(fb.exit_row, cur_col + fb.exit_span[0], cur_col + fb.exit_span[1], COL_SOLID),
                        )
                    else:
                        break

            _, place_c, ch, bridge, _en, exit_ledge = best_tuple
            _clear_cols(canvas, cur_col, place_c + ch.width, stage_idx, arena_c0 + 3, rows)
            _stamp_chunk(canvas, ch, place_c, arena_c0 + 3, rows)
            undo_stack.append((len(enemies), len(hazards), len(pickups), prev_name, prev_exit_ledge))

            px_off = place_c * 8
            for e in ch.enemies:
                if len(enemies) < MAX_ENEMIES:
                    se = _shift_enemy(e, px_off)
                    if se.kind == EN_ARCHER and not se.tmr:
                        se = replace(se, tmr=50)
                    enemies.append(se)
            firebars_before = sum(1 for h in hazards if h.kind == HZ_FIREBAR)
            for h in ch.hazards:
                if len(hazards) < MAX_HAZARDS:
                    if h.kind == HZ_FIREBAR:
                        first_ever = not firebar_seen and firebars_before == 0
                        phase_h = h.phase if (first_ever or camp_d < 0.60) else (stage_idx * 8) % 32
                        hazards.append(_shift_hazard(h, px_off, phase=phase_h))
                    else:
                        hazards.append(_shift_hazard(h, px_off))
            for p in ch.pickups:
                if len(pickups) < MAX_PICKUPS:
                    pickups.append(PickupSpec(p.kind, p.x + px_off, p.y))

            real_d = 0.65 * ch.base_diff + 0.35 * score_trajectory(bridge)
            placed.append(PlacedChunk(ch.name, place_c, place_c + ch.width - 1, ch.entry_row, ch.exit_row, tdiff, real_d))
            prev_name = ch.name
            cur_row = ch.exit_row
            cur_col = place_c + ch.width
            prev_exit_ledge = exit_ledge
            chunk_counts[ch.name] = chunk_counts.get(ch.name, 0) + 1

        if not placed or placed[-1].name not in MIXED_LOW or cur_col < arena_c0 - 10:
            last_err = (f"Snake incomplete (last={[p.name for p in placed[-1:]]} cur={cur_col}); retry")
            continue

        arena_floor = _stamp_mixed_arena(canvas, cur_row, arena_c0, cols, rows)
        rows_out = ["".join(r) for r in canvas]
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
            last_err = val.reason + f" (snake={[p.name for p in placed]})"
            continue

        chk_spot = _pick_checkpoint(grid, val, goal_col, hazards, enemies)
        if chk_spot is None:
            last_err = "No safe mid-stage checkpoint ledge found"
            continue
        chk_x, chk_y = chk_spot

        pup_err = _place_guaranteed_pickups(pickups, grid, val, goal_col, hazards, camp_d)
        if pup_err is not None:
            last_err = pup_err
            continue

        # Climb bar scales with map height (intro floor sits at rows-26, so
        # rows-36 always means "10 rows above the start floor"). A fixed
        # row-12 bar passes at 48 rows but is unreachable from the deeper
        # 52/56-row starts, whose builders climb a fixed 10-14 rows.
        up_climbed = any(p.name in MIXED_UP and p.exit_row <= rows - 36 for p in placed)
        down_dropped = any(p.name in MIXED_DOWN and p.exit_row >= rows - 22 for p in placed)
        has_high = any(p.name in MIXED_HIGH for p in placed)
        has_low = any(p.name in MIXED_LOW for p in placed)
        has_firebar = any(h.kind == HZ_FIREBAR for h in hazards)
        distinct_types = len({p.name for p in placed})
        has_consec = any(placed[i].name == placed[i + 1].name for i in range(len(placed) - 1))
        meets_strict = (
            len(enemies) >= 7
            and len(hazards) >= 1
            and any(p.kind == PUP_HEART for p in pickups)
            and len(pickups) >= 2
            and up_climbed
            and down_dropped
            and has_high
            and has_low
            and has_firebar
            and distinct_types >= 4
            and not has_consec
        )
        strict_gate = attempt < (max_attempts - 3)
        if strict_gate and not meets_strict:
            last_err = (
                f"Mixed gate unmet D={camp_d:.2f} (en={len(enemies)}/7, haz={len(hazards)}/1, "
                f"types={distinct_types}/4, up={up_climbed} down={down_dropped} "
                f"high={has_high} low={has_low} firebar={has_firebar})"
            )
            continue

        _high = [p.name for p in placed if p.name in MIXED_HIGH]
        stage = GeneratedStage(
            seed=seed,
            used_seed=sub_seed,
            stage_idx=stage_idx,
            cols=cols,
            boss_col=boss_col,
            checkpoint=(chk_x, chk_y),
            rows=rows_out,
            enemies=enemies,
            hazards=hazards,
            pickups=pickups,
            placed_chunks=placed,
            validation=val,
            strict_passed=meets_strict,
            archetype=archetype or (f"mixed:{_high[0]}" if _high else "mixed"),
        )
        if not hist_fps:
            return stage
        # Campaign-aware: keep the most novel of the first strict passes;
        # validation and the strict gate already passed, so playability
        # is never traded for novelty.
        winners.append((meets_strict, novelty(extract_fingerprint(stage), hist_fps), stage))
        if len(winners) >= max(1, novelty_picks):
            winners.sort(key=lambda w: (w[0], w[1]), reverse=True)
            # Novelty floor: a winner that echoes history too closely sends
            # the sampler back for another attempt (bounded by the for
            # loop). Validation and the strict gate already passed, so this
            # only spends attempts, never ships a worse stage.
            if winners[0][1] >= MIN_NOVELTY or attempt >= max_attempts - 1:
                break
            winners.pop()

    if winners:
        winners.sort(key=lambda w: (w[0], w[1]), reverse=True)
        return winners[0][2]
    raise RuntimeError(f"Failed to validate mixed stage for seed={seed} after {max_attempts} attempts: {last_err}")
