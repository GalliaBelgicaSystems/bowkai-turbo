"""Gameplay fingerprints for Adventure Mode stages.

A fingerprint summarizes what a level *plays like* -- movement demands,
verticality, combat, hazards, pacing, composition -- derived from actual
level data (placed chunks, validated path edges, entity tables, tile rows),
not just generator metadata. The campaign generator compares new levels
against these to avoid repeating nearly identical gameplay experiences.
"""

from dataclasses import asdict, dataclass, field

MOVE_CLASSES = ("WALK", "NORMAL", "PRECISION", "WALLJUMP", "DASH")
ENEMY_NAMES = {1: "slime", 2: "bat", 3: "archer", 4: "ninja"}
HAZARD_NAMES = {1: "saw", 2: "firebar", 3: "vsaw", 4: "plat", 5: "vplat"}


def _norm_hist(counts: dict, keys) -> dict[str, float]:
    total = sum(counts.get(k, 0) for k in keys)
    if total <= 0:
        return {k: 0.0 for k in keys}
    return {k: counts.get(k, 0) / total for k in keys}


def _quartiles(values: list[float]) -> list[float]:
    """Mean of each chronological quarter; short lists repeat their mean."""
    if not values:
        return [0.0, 0.0, 0.0, 0.0]
    if len(values) == 1:
        return [values[0]] * 4
    out = []
    n = len(values)
    for q in range(4):
        lo = (n * q) // 4
        hi = (n * (q + 1)) // 4
        seg = values[lo:hi] or [sum(values) / n]
        out.append(sum(seg) / len(seg))
    return out


@dataclass
class StageFingerprint:
    """Normalized gameplay summary of one stage. All floats are 0..1 scale
    (or documented tile counts); every field derives from level data."""

    kind: str = "flat"  # "flat" | "mixed"
    stage_idx: int = 0
    cols: int = 0
    n_chunks: int = 0
    # Chunk vocabulary: normalized counts + adjacent-pair counts.
    chunk_hist: dict[str, float] = field(default_factory=dict)
    bigrams: dict[str, float] = field(default_factory=dict)
    # Movement actually required by the validated critical path.
    moves: dict[str, float] = field(default_factory=dict)
    n_hops: int = 0
    climb_tiles: float = 0.0
    descend_tiles: float = 0.0
    climb_frac: float = 0.0
    descend_frac: float = 0.0
    # Mean path height (tile row, lower = higher on screen) per quarter:
    # captures high-route vs low-route structure.
    height_quartiles: list[float] = field(default_factory=lambda: [0.0] * 4)
    # Combat / hazard presence, normalized by stage length.
    enemies_per_10: float = 0.0
    enemy_mix: dict[str, float] = field(default_factory=dict)
    hazards_per_10: float = 0.0
    hazard_mix: dict[str, float] = field(default_factory=dict)
    hazard_kinds: list[str] = field(default_factory=list)
    # Composition: fraction of chunks per gameplay role.
    combat_frac: float = 0.0
    precision_frac: float = 0.0
    traversal_frac: float = 0.0
    vertical_frac: float = 0.0
    recovery_count: int = 0
    pickups_per_10: float = 0.0
    # Pacing: mean realized chunk difficulty per quarter + end-start slope.
    pacing: list[float] = field(default_factory=lambda: [0.0] * 4)
    pacing_slope: float = 0.0
    checkpoint_frac: float = 0.0
    # Raw tile densities from the level rows (spikes '^', one-ways '-').
    spike_density: float = 0.0
    oneway_density: float = 0.0
    # Steering label chosen while generating ("" for foreign levels).
    archetype: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "StageFingerprint":
        fp = StageFingerprint()
        for k, v in d.items():
            if hasattr(fp, k):
                setattr(fp, k, v)
        return fp


def ensure_fingerprint(stage) -> StageFingerprint:
    """Accept a GeneratedStage or an existing fingerprint."""
    if isinstance(stage, StageFingerprint):
        return stage
    return extract_fingerprint(stage)


def extract_fingerprint(stage) -> StageFingerprint:
    """Build a fingerprint from a GeneratedStage (duck-typed: works with any
    object carrying rows/placed_chunks/enemies/hazards/pickups/validation/
    checkpoint/cols/stage_idx, plus optional archetype)."""
    from .challenges import chunk_role

    rows = list(stage.rows)
    nrows = len(rows)
    cols = int(getattr(stage, "cols", len(rows[0]) if rows else 0))
    placed = list(getattr(stage, "placed_chunks", []))
    enemies = list(getattr(stage, "enemies", []))
    hazards = list(getattr(stage, "hazards", []))
    pickups = list(getattr(stage, "pickups", []))
    val = getattr(stage, "validation", None)
    edges = list(getattr(val, "path_edges", [])) if val is not None else []
    chk = getattr(stage, "checkpoint", (0, 0)) or (0, 0)

    names = [p.name for p in placed]
    n = max(1, len(names))
    counts: dict[str, int] = {}
    for nm in names:
        counts[nm] = counts.get(nm, 0) + 1
    chunk_hist = {k: v / n for k, v in counts.items()}
    bigrams: dict[str, int] = {}
    for a, b in zip(names, names[1:]):
        k = f"{a}>{b}"
        bigrams[k] = bigrams.get(k, 0) + 1
    nb = max(1, len(names) - 1)
    bigrams = {k: v / nb for k, v in bigrams.items()}

    mv: dict[str, int] = {}
    climb = descend = 0.0
    n_climb = n_desc = 0
    heights: list[float] = []
    for t in edges:
        mc = getattr(t, "move_class", "NORMAL")
        mv[mc] = mv.get(mc, 0) + 1
        up = max(0.0, float(t.src.row - t.dst.row))
        dn = max(0.0, float(t.dst.row - t.src.row))
        climb += up
        descend += dn
        if up > 0.5:
            n_climb += 1
        if dn > 0.5:
            n_desc += 1
        heights.append(float(t.dst.row) / max(1, nrows))
    moves = _norm_hist(mv, MOVE_CLASSES)
    ne = max(1, len(edges))

    em: dict[str, int] = {}
    for e in enemies:
        nm = ENEMY_NAMES.get(getattr(e, "kind", 0), "other")
        em[nm] = em.get(nm, 0) + 1
    enemy_mix = _norm_hist(em, ("slime", "bat", "archer", "ninja"))
    hz: dict[str, int] = {}
    for h in hazards:
        nm = HAZARD_NAMES.get(getattr(h, "kind", 0), "other")
        hz[nm] = hz.get(nm, 0) + 1
    hazard_mix = _norm_hist(hz, ("saw", "firebar", "vsaw", "plat", "vplat"))

    roles = [chunk_role(nm) for nm in names]
    combat_frac = roles.count("combat") / n
    precision_frac = roles.count("precision") / n
    vertical_frac = roles.count("vertical") / n
    traversal_frac = roles.count("traversal") / n

    scale = max(1, cols) / 10.0
    diffs = [float(getattr(p, "realized_diff", 0.0)) for p in placed]

    flat = "".join(rows)
    area = max(1, len(flat))
    spike_density = flat.count("^") / area
    oneway_density = flat.count("-") / area

    return StageFingerprint(
        kind="mixed" if nrows > 26 else "flat",
        stage_idx=int(getattr(stage, "stage_idx", 0)),
        cols=cols,
        n_chunks=len(names),
        chunk_hist=chunk_hist,
        bigrams=bigrams,
        moves=moves,
        n_hops=len(edges),
        climb_tiles=climb,
        descend_tiles=descend,
        climb_frac=n_climb / ne,
        descend_frac=n_desc / ne,
        height_quartiles=_quartiles(heights),
        enemies_per_10=len(enemies) / scale,
        enemy_mix=enemy_mix,
        hazards_per_10=len(hazards) / scale,
        hazard_mix=hazard_mix,
        hazard_kinds=sorted(hz.keys()),
        combat_frac=combat_frac,
        precision_frac=precision_frac,
        traversal_frac=traversal_frac,
        vertical_frac=vertical_frac,
        recovery_count=names.count("recovery"),
        pickups_per_10=len(pickups) / scale,
        pacing=_quartiles(diffs),
        pacing_slope=(diffs[-1] - diffs[0]) if len(diffs) >= 2 else 0.0,
        checkpoint_frac=float(chk[0]) / max(1, cols * 8),
        spike_density=spike_density,
        oneway_density=oneway_density,
        archetype=str(getattr(stage, "archetype", "") or ""),
    )
