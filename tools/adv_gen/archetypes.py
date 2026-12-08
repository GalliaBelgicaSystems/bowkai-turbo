"""Gameplay archetypes for Adventure Mode stages.

An archetype is a gameplay structure -- climb, descent, combat expedition,
precision gauntlet, traversal, endurance run -- that steers chunk selection
(pool fronting), ordering (early vs late pools), and fitness bonuses while a
stage is assembled. They are steering biases, not straitjackets: unlock
gates, validation, and difficulty targets still decide what can place.

The campaign avoids reusing an archetype by picking the least-recently-used
eligible one given the fingerprints of previously generated stages.
"""

from .challenges import (
    ASCENT_CHUNKS,
    COMBAT_CHUNKS,
    DESCENT_CHUNKS,
    FIREBAR_CHUNKS,
    MIXED_DOWN,
    MIXED_HIGH,
    MIXED_LOW,
    MIXED_UP,
    PRECISION_CHUNKS,
)

# NOTE: UNLOCK_D lives in generator.py (difficulty schedule) and is imported
# lazily inside _unlock_of to avoid a challenges<->generator import cycle.


def _unlock_of(name: str, camp_d: float) -> float:
    from .generator import UNLOCK_D

    return UNLOCK_D.get(name, 0.0)


def _unlocked(names, camp_d: float) -> list[str]:
    return [n for n in names if _unlock_of(n, camp_d) <= camp_d + 1e-9]


# Each flat archetype: minimum campaign difficulty, early/late pool fronting
# (chunk names moved ahead when present), and flat fitness bonuses.
FLAT_ARCHETYPES: dict[str, dict] = {
    "summit": {
        "min_d": 0.20,
        "early_front": ["vertical_ascent", "wall_chimney", "wall_climb", "meat_shaft"],
        "late_front": ["patrol_bridge", "gap_jump", "oneway_tiers", "cracked_gate"],
        "bonus": {**{c: 0.15 for c in ASCENT_CHUNKS}, **{c: 0.08 for c in PRECISION_CHUNKS}},
        "needs": ("ASCENT", 2),
        "blurb": "vertical climb to a high route, easier ground after",
    },
    "abyss": {
        "min_d": 0.35,
        "early_front": ["gap_jump", "oneway_tiers", "patrol_bridge", "spike_thread"],
        "late_front": ["vertical_descent", "spike_descend_dash", "oneway_tiers", "gap_jump"],
        "bonus": {**{c: 0.15 for c in DESCENT_CHUNKS}},
        "needs": ("DESCENT", 1),
        "blurb": "traverse then commit to a dangerous descent",
    },
    "skirmish": {
        "min_d": 0.10,
        "early_front": ["patrol_bridge", "spike_pit", "cracked_gate", "sawblade_archer"],
        "late_front": ["sawblade_archer", "cracked_chain", "cracked_gate", "spike_pit"],
        "bonus": {c: 0.15 for c in COMBAT_CHUNKS},
        "needs": ("COMBAT", 2),
        "blurb": "combat-forward expedition, fights set the pace",
    },
    "gauntlet": {
        "min_d": 0.35,
        "early_front": ["spike_thread", "spike_pit", "oneway_tiers", "gap_jump"],
        "late_front": ["tight_wall_dash_up", "spike_kick_pit", "meat_shaft", "firebar_cross", "firebar_shaft"],
        "bonus": {**{c: 0.15 for c in PRECISION_CHUNKS}, **{c: 0.10 for c in FIREBAR_CHUNKS}},
        "needs": ("PRECISION", 2),
        "blurb": "precision platforming that tightens toward the boss",
    },
    "traverse": {
        "min_d": 0.0,
        "early_front": ["gap_jump", "oneway_tiers", "patrol_bridge", "recovery"],
        "late_front": ["oneway_tiers", "gap_jump", "patrol_bridge", "wall_climb"],
        "bonus": {"gap_jump": 0.12, "oneway_tiers": 0.12, "patrol_bridge": 0.10, "wall_climb": 0.10},
        "needs": ("ANY", 0),
        "blurb": "leg-driven traversal, hazards rare and combat light",
    },
    "endurance": {
        "min_d": 0.10,
        "early_front": ["recovery", "patrol_bridge", "gap_jump", "spike_pit"],
        "late_front": ["recovery", "sawblade_archer", "cracked_gate", "oneway_tiers"],
        "bonus": {
            "recovery": 0.12,
            "patrol_bridge": 0.10,
            "gap_jump": 0.10,
            "sawblade_archer": 0.10,
            "cracked_gate": 0.10,
        },
        "needs": ("ANY", 0),
        "blurb": "long steady expedition punctuated by breathers",
    },
}

ARCHETYPE_ORDER = ("traverse", "summit", "skirmish", "endurance", "abyss", "gauntlet")

_ROLE_SETS = {
    "ASCENT": ASCENT_CHUNKS,
    "DESCENT": DESCENT_CHUNKS,
    "COMBAT": COMBAT_CHUNKS,
    "PRECISION": PRECISION_CHUNKS,
}


def eligible_archetypes(camp_d: float) -> list[str]:
    """Archetypes whose core mechanics have unlocked by campaign difficulty."""
    ok = []
    for name in ARCHETYPE_ORDER:
        spec = FLAT_ARCHETYPES[name]
        if camp_d + 1e-9 < spec["min_d"]:
            continue
        need_set, need_n = spec["needs"]
        if need_set == "ANY":
            ok.append(name)
        elif len(_unlocked(_ROLE_SETS[need_set], camp_d)) >= need_n:
            ok.append(name)
    return ok or ["traverse"]


def pick_archetype(history, camp_d: float, kind: str = "flat", stage_idx: int = 0, seed: int = 0) -> str:
    """Least-recently-used eligible archetype given campaign history.

    Never-used archetypes come first, then the least recently used; any
    remaining tie rotates deterministically by (stage_idx, seed) so that a
    batch of same-index candidates from different seeds fans out instead of
    collapsing onto one archetype. Mixed stages are steered by phase soft
    preferences instead (see mixed_preferences); their label records the
    HIGH pick for repetition reports.
    """
    from .fingerprint import ensure_fingerprint

    if kind != "flat":
        return "mixed"
    fps = [ensure_fingerprint(h) for h in history if ensure_fingerprint(h).kind == "flat"]
    eligible = eligible_archetypes(camp_d)
    if not fps:
        return eligible[(stage_idx + seed) % len(eligible)]
    use_count = {name: 0 for name in eligible}
    last_used: dict[str, int] = {}
    for i, fp in enumerate(fps):
        if fp.archetype in use_count:
            use_count[fp.archetype] += 1
            last_used[fp.archetype] = i
    min_count = min(use_count.values())
    tied = [n for n in eligible if use_count[n] == min_count]
    tied.sort(key=lambda n: (last_used.get(n, -1), ARCHETYPE_ORDER.index(n)))
    if len(tied) == 1:
        return tied[0]
    return tied[(stage_idx + seed) % len(tied)]


def front_for(archetype: str, t: float) -> list[str]:
    """Pool fronting for intra-stage progress t in 0..1."""
    spec = FLAT_ARCHETYPES.get(archetype)
    if spec is None:
        return []
    return list(spec["late_front"] if t >= 0.5 else spec["early_front"])


def fit_bonus(archetype: str) -> dict[str, float]:
    spec = FLAT_ARCHETYPES.get(archetype)
    return dict(spec["bonus"]) if spec else {}


def mixed_preferences(history) -> dict[str, list[str]]:
    """Soft per-phase chunk ordering from mixed-stage history: least-used
    chunks first. Steering only -- unlocks, bans, and validation still rule
    what can place."""
    from .fingerprint import ensure_fingerprint

    use_count: dict[str, int] = {}
    last_used: dict[str, int] = {}
    for i, h in enumerate(history):
        fp = ensure_fingerprint(h)
        if fp.kind != "mixed":
            continue
        for name, frac in fp.chunk_hist.items():
            use_count[name] = use_count.get(name, 0) + int(round(frac * 10))
            last_used[name] = i
    prefs = {}
    for phase, pool in (("UP", MIXED_UP), ("HIGH", MIXED_HIGH), ("DOWN", MIXED_DOWN), ("LOW", MIXED_LOW)):
        prefs[phase] = sorted(pool, key=lambda n: (use_count.get(n, 0), last_used.get(n, -1), n))
    return prefs
