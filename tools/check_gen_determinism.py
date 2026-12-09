#!/usr/bin/env python3
"""Byte-for-byte determinism: the same seed must emit the same stage.

The campaign regenerates often; a nondeterministic generator would ship
different levels from identical sources without any diff to review.
Covers one flat and one mixed stage (placement, entities, validation).

Run: python3 tools/check_gen_determinism.py  (also wired into `make test`)
"""

import sys

sys.path.insert(0, ".")

from tools.adv_gen.generator import generate_mixed_stage, generate_stage


def signature(st) -> tuple:
    return (
        st.used_seed,
        tuple(st.rows),
        tuple((p.name, p.c_start, p.c_end, p.entry_row, p.exit_row) for p in st.placed_chunks),
        tuple((e.kind, e.x, e.y, e.vx, e.minx, e.maxx, e.tmr) for e in st.enemies),
        tuple((h.kind, h.x, h.y, h.vx, h.minx, h.maxx, h.phase) for h in st.hazards),
        tuple((p.kind, p.x, p.y) for p in st.pickups),
        st.validation.reason,
    )


def main() -> int:
    flat_a = generate_stage(seed=202, stage_idx=2, total_cols=168, boss_chamber_idx=2,
                            total_stages=11, firebar_seen=False)
    flat_b = generate_stage(seed=202, stage_idx=2, total_cols=168, boss_chamber_idx=2,
                            total_stages=11, firebar_seen=False)
    if signature(flat_a) != signature(flat_b):
        print("DETERMINISM FAIL: flat stage differs across identical runs")
        return 1
    mixed_a = generate_mixed_stage(seed=3, stage_idx=10, cols=62, rows=56, total_stages=11,
                                   firebar_seen=True, ban=frozenset({"high_road"}))
    mixed_b = generate_mixed_stage(seed=3, stage_idx=10, cols=62, rows=56, total_stages=11,
                                   firebar_seen=True, ban=frozenset({"high_road"}))
    if signature(mixed_a) != signature(mixed_b):
        print("DETERMINISM FAIL: mixed stage differs across identical runs")
        return 1
    print(f"determinism OK: flat cols={flat_a.cols} chunks={len(flat_a.placed_chunks)}, "
          f"mixed cols={mixed_a.cols} rows={len(mixed_a.rows)} chunks={len(mixed_a.placed_chunks)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
