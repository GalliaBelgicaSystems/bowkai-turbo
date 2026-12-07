"""Difficulty curve profiling and per-hop / per-chunk challenge scoring."""

from .challenges import Chunk
from .validator import Trajectory

MOVE_CLASS_COST = {
    "WALK": 0.08,
    "NORMAL": 0.34,
    "PRECISION": 0.62,
    "WALLJUMP": 0.72,
    "DASH": 0.80,
    "FAILED": 1.00,
}


# Campaign difficulty model: D in [0..1] is the stage's position along the
# full campaign (0 = tutorial, 1 = final). Intra-level progress t in [0..1]
# rides on top so both the floor AND the ceiling rise monotonically with D.
# Designed for a ~12-stage campaign; works for any total_stages >= 1.
CAMPAIGN_LENGTH_DEFAULT = 12
MIN_COLS = 128
MAX_COLS = 224


def campaign_difficulty(stage_idx: int, total_stages: int = 4) -> float:
    """Monotonic campaign position 0..1 for stage_idx in [0, total_stages)."""
    if total_stages <= 1:
        return 0.0
    return max(0.0, min(1.0, stage_idx / float(total_stages - 1)))


def stage_length_for_difficulty(d: float, min_cols: int = MIN_COLS, max_cols: int = MAX_COLS) -> int:
    """Longer levels later: 128 -> 224 cols across the campaign. Round to 8."""
    d = max(0.0, min(1.0, d))
    cols = min_cols + (max_cols - min_cols) * d
    return int(round(cols / 8.0) * 8)


def target_difficulty(
    col: int,
    gauntlet_end: int = 95,
    stage_idx: int = 0,
    total_stages: int = 4,
    difficulty: float | None = None,
) -> float:
    """Smooth stepped parkour difficulty curve with recovery valleys.

    difficulty=D overrides stage_idx/total_stages mapping when given.
    Both floor and ceiling rise monotonically with D so later stages are
    strictly harder even at their easiest (post-intro) columns.
    """
    d = difficulty if difficulty is not None else campaign_difficulty(stage_idx, total_stages)
    t = max(0.0, min(1.0, (col - 3) / max(1, gauntlet_end - 3)))
    floor_d = 0.08 + 0.30 * d
    span_d = 0.22 + 0.32 * d
    # Normalized 5-phase intra-level shape s(t) in [0..1]
    if t < 0.18:
        s = 0.27 * (t / 0.18)
    elif t < 0.42:
        s = 0.27 + 0.36 * ((t - 0.18) / 0.24)
    elif t < 0.72:
        s = 0.63 + 0.26 * ((t - 0.42) / 0.30)
    else:
        s = min(1.0, 0.89 + 0.11 * ((t - 0.72) / 0.28))
    phase = floor_d + s * span_d

    # Periodic recovery dip around mid-stage (t ~ 0.45) and pre-boss breather (t ~ 0.90).
    # Early stages get deeper/longer breathers; late stages get shallower ones.
    if 0.42 <= t <= 0.50 or 0.88 <= t <= 0.96:
        phase *= 0.60 + 0.20 * d
    return max(0.08, min(0.92, phase))


def score_trajectory(traj: Trajectory) -> float:
    """Compute normalized [0..1] difficulty score for a single validated jump trajectory."""
    if not traj.reachable:
        return 1.0

    gap_tiles = max(0.0, float(traj.dst.c_start - traj.src.c_end - 1))
    climb_tiles = max(0.0, float(traj.src.row - traj.dst.row))
    width_tiles = float(traj.dst.width_tiles)

    gap_term = min(1.0, gap_tiles / 7.0)
    climb_term = min(1.0, climb_tiles / 5.0)
    tight_term = max(0.0, min(1.0, (5.0 - width_tiles) / 4.0))
    margin_term = max(0.0, min(1.0, (8.0 - max(0, traj.margin_px)) / 8.0))
    move_term = MOVE_CLASS_COST.get(traj.move_class, 0.4)

    score = (
        0.28 * gap_term
        + 0.22 * climb_term
        + 0.20 * tight_term
        + 0.15 * margin_term
        + 0.15 * move_term
    )
    return max(0.05, min(1.0, score))


def score_chunk(
    chunk: Chunk,
    bridge_traj: Trajectory,
    target: float,
    chunk_counts: dict[str, int] | None = None,
) -> float:
    """Score fitness of placing `chunk` at a given target difficulty & variety budget (higher = better)."""
    jump_diff = score_trajectory(bridge_traj) if bridge_traj.reachable else 1.0
    # Weight chunk's internal challenge design slightly higher than approach hop
    combined = 0.65 * chunk.base_diff + 0.35 * jump_diff
    err = abs(combined - target)
    fitness = 1.0 - err

    # Enforce healthy variety across a stage instead of repeating gap_jump
    if chunk_counts is not None:
        cnt = chunk_counts.get(chunk.name, 0)
        if cnt == 0 and chunk.name != "recovery":
            fitness += 0.22
        elif cnt > 0:
            fitness -= 0.14 * cnt

    # Reward comfortable edge margin when target difficulty isn't extreme
    if bridge_traj.reachable and target < 0.65 and bridge_traj.margin_px < 4:
        fitness -= 0.25
    return fitness
