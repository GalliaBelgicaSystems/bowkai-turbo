"""Weighted gameplay similarity between stage fingerprints.

Structural similarities weigh more than superficial ones: shared chunk
sequences and movement demands dominate, while raw length or pickup counts
only nudge the score. Novelty of a candidate is its distance to the nearest
campaign neighbor -- a new level must differ from *every* previous level,
not just the average.
"""

from .fingerprint import StageFingerprint, ensure_fingerprint

# Component weights; structural identity first, cosmetics last.
W_CHUNK = 0.22
W_BIGRAM = 0.18
W_MOVES = 0.12
W_HEIGHT = 0.10
W_ENEMY = 0.08
W_HAZARD = 0.08
W_ROLES = 0.08
W_PACING = 0.07
W_STRUCT = 0.07


def _cosine_dist(a: dict[str, float], b: dict[str, float]) -> float:
    keys = set(a) | set(b)
    if not keys:
        return 0.0
    dot = sum(a.get(k, 0.0) * b.get(k, 0.0) for k in keys)
    na = sum(v * v for v in a.values()) ** 0.5
    nb = sum(v * v for v in b.values()) ** 0.5
    if na <= 0.0 or nb <= 0.0:
        # One side empty (e.g. no hazards): identical iff both empty.
        return 0.0 if (na <= 0.0 and nb <= 0.0) else 1.0
    return max(0.0, min(1.0, 1.0 - dot / (na * nb)))


def _l1(a: list[float], b: list[float], scale: float = 1.0) -> float:
    n = max(len(a), len(b), 1)
    aa = list(a) + [0.0] * (n - len(a))
    bb = list(b) + [0.0] * (n - len(b))
    return max(0.0, min(1.0, sum(abs(x - y) for x, y in zip(aa, bb)) / (n * scale)))


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def similarity(a: StageFingerprint, b: StageFingerprint) -> tuple[float, dict[str, float]]:
    """Gameplay distance in 0..1 (0 = identical feel, 1 = nothing alike).

    Returns (distance, component breakdown). Cross-kind (flat vs mixed)
    pairs score far apart on vocabulary alone, which is intended: a snake
    climb plays nothing like a flat gauntlet.
    """
    parts: dict[str, float] = {}
    parts["chunk"] = _cosine_dist(a.chunk_hist, b.chunk_hist)
    parts["bigram"] = _cosine_dist(a.bigrams, b.bigrams)
    parts["moves"] = _cosine_dist(a.moves, b.moves)
    parts["height"] = _l1(a.height_quartiles, b.height_quartiles)
    span = max(a.climb_tiles + a.descend_tiles, b.climb_tiles + b.descend_tiles, 1.0)
    parts["vertical"] = _l1(
        [a.climb_tiles / span, a.descend_tiles / span, a.climb_frac, a.descend_frac],
        [b.climb_tiles / span, b.descend_tiles / span, b.climb_frac, b.descend_frac],
        scale=1.0,
    )
    parts["enemy"] = 0.6 * _cosine_dist(a.enemy_mix, b.enemy_mix) + 0.4 * _clamp01(
        abs(a.enemies_per_10 - b.enemies_per_10) / 2.0
    )
    parts["hazard"] = 0.6 * _cosine_dist(a.hazard_mix, b.hazard_mix) + 0.4 * _clamp01(
        abs(a.hazards_per_10 - b.hazards_per_10) / 1.0
    )
    parts["roles"] = _l1(
        [a.combat_frac, a.precision_frac, a.traversal_frac, a.vertical_frac],
        [b.combat_frac, b.precision_frac, b.traversal_frac, b.vertical_frac],
        scale=2.0,
    )
    parts["pacing"] = _l1(a.pacing, b.pacing) * 0.7 + _clamp01(abs(a.pacing_slope - b.pacing_slope)) * 0.3
    parts["struct"] = (
        _clamp01(abs(a.cols - b.cols) / 120.0)
        + _clamp01(abs(a.checkpoint_frac - b.checkpoint_frac))
        + _clamp01(abs(a.recovery_count - b.recovery_count) / 2.0)
        + _clamp01(abs(a.spike_density - b.spike_density) / 0.01)
        + _clamp01(abs(a.oneway_density - b.oneway_density) / 0.01)
    ) / 5.0

    dist = (
        W_CHUNK * parts["chunk"]
        + W_BIGRAM * parts["bigram"]
        + W_MOVES * parts["moves"]
        + W_HEIGHT * (parts["height"] + parts["vertical"]) / 2.0
        + W_ENEMY * parts["enemy"]
        + W_HAZARD * parts["hazard"]
        + W_ROLES * parts["roles"]
        + W_PACING * parts["pacing"]
        + W_STRUCT * parts["struct"]
    )
    return _clamp01(dist), parts


def nearest(fp: StageFingerprint, history) -> tuple[float, int]:
    """(distance, index) of the most similar history member. Empty history
    scores maximal novelty."""
    fps = [ensure_fingerprint(h) for h in history]
    if not fps:
        return 1.0, -1
    best, idx = 2.0, -1
    for i, h in enumerate(fps):
        d, _ = similarity(fp, h)
        if d < best:
            best, idx = d, i
    return best, idx


def novelty(fp, history) -> float:
    """How different a candidate feels from everything in history (0..1)."""
    d, _ = nearest(ensure_fingerprint(fp), history)
    return d


def pairwise_report(fps: list[StageFingerprint]) -> dict:
    """Nearest-neighbor stats + most-similar pairs for a diagnosis report."""
    n = len(fps)
    if n < 2:
        return {"n": n, "min_nn": 1.0, "mean_nn": 1.0, "pairs": []}
    nn_dist, nn_of = [], []
    pairs = []
    for i in range(n):
        best, bj = 2.0, -1
        for j in range(n):
            if i == j:
                continue
            d, _ = similarity(fps[i], fps[j])
            pairs.append((d, i, j))
            if d < best:
                best, bj = d, j
        nn_dist.append(best)
        nn_of.append(bj)
    pairs.sort()
    return {
        "n": n,
        "min_nn": min(nn_dist),
        "mean_nn": sum(nn_dist) / n,
        "nn_of": nn_of,
        "pairs": [(round(d, 3), i, j) for d, i, j in pairs[: min(8, len(pairs))]],
    }
