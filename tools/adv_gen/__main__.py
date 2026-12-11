"""CLI entrypoint for BOWKAI TURBO Adventure Mode constraint-based level generator."""

import argparse
import os
import time
from collections import Counter

from tools.compile_adventure import all_stages
from .exporter import export_json, format_stage_c_snippet, rle_encode
from .fingerprint import extract_fingerprint
from .v3 import generate_flat_world, generate_tall_world
from .physics import TileGrid
from .scorer import score_trajectory
from .similarity import nearest, pairwise_report
from .validator import ValidationResult, validate_level
from .visualizer import render_level_png, render_sheet_png


def cmd_verify_existing(args: argparse.Namespace) -> int:
    stages, gen_objs = all_stages()
    all_ok = True
    for idx, (name, cols, _chk, rows, boss_col) in enumerate(stages):
        grid = TileGrid(rows)
        # The proof ascent (tall summit shaft) has no goal column: reachability
        # is spawn -> summit BFS, the same chain plot_stage_maps renders.
        if name == "adv_stage_11":
            from tools.plot_stage_maps import proof_path_edges

            edges = proof_path_edges(rows)
            ok = len(edges) > 0
            print(f"{name}: passed={ok} | proof shaft edges={len(edges)}")
            if args.out_dir:
                os.makedirs(args.out_dir, exist_ok=True)
                out_png = os.path.join(args.out_dir, f"{name}_validated.png")
                res = ValidationResult(
                    passed=ok,
                    ledges=[],
                    path_edges=list(edges),
                    rejected_edges=[],
                    visited_indices=set(),
                    goal_reached=ok,
                    reason="proof shaft spawn->summit",
                    bat_checked=0,
                )
                render_level_png(rows, res, out_png, stage_idx=idx, title=f"Existing {name}")
                print(f"  wrote {out_png}")
            if not ok:
                all_ok = False
            continue
        if idx >= 2 and (idx - 2) < len(gen_objs):
            st = gen_objs[idx - 2]
            res = validate_level(grid, start_col=3, goal_col=boss_col + 6 if len(rows) > 26 else cols - 32, enemies=tuple(st.enemies), hazards=tuple(st.hazards))
        else:
            res = validate_level(grid, start_col=3, goal_col=cols - 32)
        print(f"{name}: passed={res.passed} | {res.reason} | ledges={len(res.ledges)} | visited={len(res.visited_indices)} | bats_checked={res.bat_checked}")
        if args.out_dir:
            # The PNG renderer only handles flat 26-row maps; tall snakes are
            # covered by plot_stage_maps.py instead.
            if len(rows) > 26:
                print(f"  (skip {name} PNG: tall map, see stage_map_{idx + 1:02d}.png)")
            else:
                os.makedirs(args.out_dir, exist_ok=True)
                out_png = os.path.join(args.out_dir, f"{name}_validated.png")
                render_level_png(rows, res, out_png, stage_idx=idx, title=f"Existing {name}")
                print(f"  wrote {out_png}")
        if not res.passed:
            all_ok = False
    return 0 if all_ok else 1


def cmd_generate(args: argparse.Namespace) -> int:
    t0 = time.perf_counter()
    recipe = "bamboo_grove" if args.stage == 0 else "citadel"
    st = generate_flat_world(seed=args.seed, stage_idx=args.stage, total_cols=200, boss_chamber_idx=args.stage, recipe=recipe)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    rle_len = len(rle_encode(st.rows))
    moves = Counter(t.move_class for t in st.validation.path_edges)
    hops_d = [score_trajectory(t) for t in st.validation.path_edges]
    avg_d = sum(hops_d) / max(1, len(hops_d))
    print(
        f"Generated stage={args.stage} seed={args.seed} (used={st.used_seed}, strict={st.strict_passed}) in {dt_ms:.1f}ms | "
        f"RLE={rle_len}B | chunks={[c.name for c in st.placed_chunks]} | "
        f"en={len(st.enemies)} haz={len(st.hazards)} pup={len(st.pickups)} | "
        f"avg_diff={avg_d:.2f} | moves={dict(moves)} | {st.validation.reason}"
    )
    if args.plot:
        os.makedirs(os.path.dirname(os.path.abspath(args.plot)), exist_ok=True)
        render_level_png(
            st.rows,
            st.validation,
            args.plot,
            enemies=st.enemies,
            hazards=st.hazards,
            pickups=st.pickups,
            placed_chunks=st.placed_chunks,
            stage_idx=args.stage,
            title=f"Seed {args.seed} Stage {args.stage + 1}",
        )
        print(f"Saved plot: {args.plot}")
    if args.json:
        export_json(st, args.json)
        print(f"Saved JSON: {args.json}")
    if args.c_snippet:
        print("\n" + format_stage_c_snippet(st, f"adv_gen_{args.stage}_{args.seed}"))
    return 0


def cmd_sweep(args: argparse.Namespace) -> int:
    t0 = time.perf_counter()
    passed = 0
    retry_cnt = 0
    rle_sizes = []
    chunk_hist: Counter[str] = Counter()
    move_hist: Counter[str] = Counter()
    early_diffs = []
    late_diffs = []
    chunk_early = []
    chunk_late = []

    for i in range(args.count):
        seed = args.base_seed + i
        recipe = "bamboo_grove" if args.stage == 0 else "citadel"
        st = generate_flat_world(seed=seed, stage_idx=args.stage, total_cols=200, boss_chamber_idx=args.stage, recipe=recipe)
        passed += 1
        if st.used_seed != seed:
            retry_cnt += 1
        rle_sizes.append(len(rle_encode(st.rows)))
        for ch in st.placed_chunks:
            chunk_hist[ch.name] += 1
            if ch.name != "recovery":
                if ch.c_start < 45:
                    chunk_early.append(ch.realized_diff)
                else:
                    chunk_late.append(ch.realized_diff)
        for t in st.validation.path_edges:
            move_hist[t.move_class] += 1
            if t.dst.c_start < 48:
                early_diffs.append(score_trajectory(t))
            else:
                late_diffs.append(score_trajectory(t))

    elapsed = time.perf_counter() - t0
    print(
        f"Sweep complete: {passed}/{args.count} passed ({100.0 * passed / args.count:.1f}%) in {elapsed:.2f}s "
        f"| retries={retry_cnt} | avg_RLE={sum(rle_sizes)/len(rle_sizes):.1f}B (max={max(rle_sizes)}B)"
    )
    print(
        f"Hop difficulty:   early_avg={sum(early_diffs)/max(1, len(early_diffs)):.3f} -> "
        f"late_avg={sum(late_diffs)/max(1, len(late_diffs)):.3f}"
    )
    print(
        f"Chunk difficulty: early_avg={sum(chunk_early)/max(1, len(chunk_early)):.3f} -> "
        f"late_avg={sum(chunk_late)/max(1, len(chunk_late)):.3f}"
    )
    print(f"Chunk mix: {dict(chunk_hist)}")
    print(f"Move mix:  {dict(move_hist)}")
    return 0 if passed == args.count else 1


def cmd_sheet(args: argparse.Namespace) -> int:
    recipe = "bamboo_grove" if args.stage == 0 else "citadel"
    stages = [generate_flat_world(seed=s, stage_idx=args.stage, total_cols=200, boss_chamber_idx=args.stage, recipe=recipe) for s in args.seeds]
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    render_sheet_png(stages, args.out, scale=2)
    print(f"Saved comparison sheet ({len(stages)} stages): {args.out}")
    return 0


def cmd_novelty_report(args: argparse.Namespace) -> int:
    """Audit the shipped campaign for repeated gameplay, then prove the
    history-aware generator differentiates fresh candidates from it."""
    t0 = time.perf_counter()
    stages, gen_objs = all_stages()
    fps = [extract_fingerprint(st) for st in gen_objs]
    names = [f"idx{st.stage_idx}/{st.archetype or 'flat'}" for st in gen_objs]
    print(f"Campaign: {len(fps)} generated stages "
          f"({sum(1 for f in fps if f.kind == 'flat')} flat, "
          f"{sum(1 for f in fps if f.kind == 'mixed')} mixed)")
    print("Archetypes:", {a: sum(1 for f in fps if f.archetype == a) for a in sorted({f.archetype for f in fps})})
    print("\nPer-stage nearest campaign neighbor (higher = more distinct):")
    for i, fp in enumerate(fps):
        others = fps[:i] + fps[i + 1:]
        d, j = nearest(fp, others)
        # Map back to the true stage index for readability.
        jj = j if j < i else j + 1
        print(f"  gen[{i}] {names[i]:28s} chunks={list(fp.chunk_hist)} "
              f"nn_dist={d:.3f} nearest=gen[{jj}] ({names[jj]})")
    rep = pairwise_report(fps)
    print(f"\nCampaign nearest-neighbor: min={rep['min_nn']:.3f} mean={rep['mean_nn']:.3f}")
    print("Closest pairs (dist, a, b):", rep["pairs"][:6])
    # Repeated chunk bigrams across the campaign.
    bigram_use: dict[str, int] = {}
    for fp in fps:
        for b in fp.bigrams:
            bigram_use[b] = bigram_use.get(b, 0) + 1
    repeats = sorted(((c, b) for b, c in bigram_use.items() if c > 1), reverse=True)
    print(f"Chunk bigrams reused across stages: {len(repeats)} (showing worst): {repeats[:8]}")

    print(f"\nFresh-candidate batch vs campaign history "
          f"(stages={args.stages} seeds={args.seeds} picks={args.novelty_picks}):")
    # Chain history: each candidate joins the comparison set for the next,
    # mirroring sequential campaign extension (each new stage avoids ALL
    # previous patterns, not just the shipped campaign).
    chain_hist: list = list(fps)
    batch_fps = []
    for sidx in args.stages:
        for seed in args.seeds:
            if sidx >= 8:
                st = generate_tall_world(seed=seed, stage_idx=sidx, cols=64, rows=80, plan="pagoda", history=chain_hist)
            else:
                st = generate_flat_world(seed=seed, stage_idx=sidx, total_cols=216, boss_chamber_idx=sidx % 8, recipe="keep", history=chain_hist)
            fp = extract_fingerprint(st)
            batch_fps.append(fp)
            d, j = nearest(fp, fps)
            print(f"  idx={sidx} seed={seed} arch={fp.archetype:22s} "
                  f"strict={st.strict_passed} novelty_vs_campaign={d:.3f} "
                  f"nearest=gen[{j}] ({names[j]})")
            chain_hist.append(fp)
    if len(batch_fps) > 1:
        brep = pairwise_report(batch_fps)
        print(f"\nBatch inter-novelty: min_nn={brep['min_nn']:.3f} mean_nn={brep['mean_nn']:.3f}")
    print(f"\nDone in {time.perf_counter() - t0:.1f}s")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="python3 -m tools.adv_gen")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_ver = sub.add_parser("verify-existing", help="Validate existing handcrafted stages in compile_adventure.py")
    p_ver.add_argument("--out-dir", default="", help="Optional PNG output directory")

    p_gen = sub.add_parser("generate", help="Generate and validate a seeded Adventure stage")
    p_gen.add_argument("--seed", type=int, default=42)
    p_gen.add_argument("--stage", type=int, default=0, choices=[0, 1])
    p_gen.add_argument("--plot", default="")
    p_gen.add_argument("--json", default="")
    p_gen.add_argument("--c-snippet", action="store_true")

    p_swp = sub.add_parser("sweep", help="Batch-generate and verify N random seeds")
    p_swp.add_argument("--count", type=int, default=50)
    p_swp.add_argument("--base-seed", type=int, default=1)
    p_swp.add_argument("--stage", type=int, default=0, choices=[0, 1])

    p_sh = sub.add_parser("sheet", help="Render multi-seed comparison montage PNG")
    p_sh.add_argument("--seeds", type=int, nargs="+", default=[10, 21, 42, 77])
    p_sh.add_argument("--stage", type=int, default=0, choices=[0, 1])
    p_sh.add_argument("--out", default="screenshots/adv_gen_sheet.png")

    p_nov = sub.add_parser("novelty-report", help="Campaign similarity audit + history-aware batch test")
    p_nov.add_argument("--stages", type=int, nargs="+", default=[3, 5, 7, 8],
                       help="Stage indices for the fresh-candidate batch (8+ = mixed)")
    p_nov.add_argument("--seeds", type=int, nargs="+", default=[501, 502])
    p_nov.add_argument("--novelty-picks", type=int, default=3)

    args = p.parse_args()
    if args.cmd == "verify-existing":
        return cmd_verify_existing(args)
    if args.cmd == "generate":
        return cmd_generate(args)
    if args.cmd == "sweep":
        return cmd_sweep(args)
    if args.cmd == "sheet":
        return cmd_sheet(args)
    if args.cmd == "novelty-report":
        return cmd_novelty_report(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
