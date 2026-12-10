#!/usr/bin/env python3
"""Byte-for-byte determinism: the same seed must emit the same stage.

The campaign regenerates often; a nondeterministic generator would ship
different levels from identical sources without any diff to review.
Covers one flat and one mixed stage (placement, entities, validation).

Run: python3 tools/check_gen_determinism.py  (also wired into `make test`)
"""

import sys

sys.path.insert(0, ".")

from tools.adv_gen.worlds import generate_flat_world, generate_tall_world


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
    flat_a = generate_flat_world(seed=202, stage_idx=2, total_cols=168, boss_chamber_idx=2,
                                 recipe="valley", total_stages=11)
    flat_b = generate_flat_world(seed=202, stage_idx=2, total_cols=168, boss_chamber_idx=2,
                                 recipe="valley", total_stages=11)
    if signature(flat_a) != signature(flat_b):
        print("DETERMINISM FAIL: flat stage differs across identical runs")
        return 1
    tall_a = generate_tall_world(seed=806, stage_idx=8, cols=64, rows=72, plan="pagoda",
                                 total_stages=11, need_firebar=True)
    tall_b = generate_tall_world(seed=806, stage_idx=8, cols=64, rows=72, plan="pagoda",
                                 total_stages=11, need_firebar=True)
    if signature(tall_a) != signature(tall_b):
        print("DETERMINISM FAIL: tall stage differs across identical runs")
        return 1
    print(f"determinism OK: flat cols={flat_a.cols} regions={len(flat_a.placed_chunks)}, "
          f"tall cols={tall_a.cols} rows={len(tall_a.rows)} regions={len(tall_a.placed_chunks)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
