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


def target_difficulty(col: int, gauntlet_end: int = 95, stage_idx: int = 0) -> float:
    """Smooth stepped parkour difficulty curve with recovery valleys across cols 3..95."""
    t = max(0.0, min(1.0, (col - 3) / max(1, gauntlet_end - 3)))
    base_floor = 0.14 if stage_idx == 0 else 0.24
    # 5-phase progression + gentle sinusoidal wave to prevent monotonous flat difficulty
    if t < 0.18:
        phase = base_floor + 0.15 * (t / 0.18)
    elif t < 0.42:
        phase = base_floor + 0.15 + 0.20 * ((t - 0.18) / 0.24)
    elif t < 0.72:
        phase = base_floor + 0.35 + 0.22 * ((t - 0.42) / 0.30)
    else:
        phase = min(0.90, base_floor + 0.57 + 0.18 * ((t - 0.72) / 0.28))

    # Periodic recovery dip around mid-stage (t ~ 0.45) and pre-boss breather (t ~ 0.90)
    if 0.42 <= t <= 0.50 or 0.88 <= t <= 0.96:
        phase *= 0.65
    return max(0.10, min(0.92, phase))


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
