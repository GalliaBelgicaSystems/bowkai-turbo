#!/usr/bin/env python3
"""ROM-exact NES 2x2 attribute-block palette-bleed detector for BOWKAI TURBO.

Runs the exact ROM unpack + Bank-12 custom-biome auto-skinner + bg_stamps + 2x2
hardware attribute pipeline (via tools/arena_compiler/rom_render.py) and reports
every 2x2 attribute block where non-empty tiles want conflicting NES palettes
(or where the final hardware attribute differs from a tile's wanted palette).

Usage:
  python3 tools/check_palette_bleed.py --all
  python3 tools/check_palette_bleed.py stage_2_z0 stage_2_z1 --detail
  python3 tools/check_palette_bleed.py adventure/stage_2_z0.json --json
  python3 tools/check_palette_bleed.py adventure/stage_1_z1.json --strict
"""

import argparse
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AC_DIR = os.path.join(REPO_ROOT, "tools", "arena_compiler")
if AC_DIR not in sys.path:
    sys.path.insert(0, AC_DIR)

import adventure_io
import rom_render

ARENAS_DIR = os.path.join(REPO_ROOT, "arenas")


def analyze_target(target: str):
    if os.path.exists(target):
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("mode") == "adventure" or "stage_idx" in data:
            return rom_render.analyze_adventure_bleeds(data)
        return rom_render.analyze_multiplayer_bleeds(data, mode="multiplayer")

    if target.startswith("stage_"):
        data = adventure_io.get_level(target)
        return rom_render.analyze_adventure_bleeds(data)

    mp_path = os.path.join(ARENAS_DIR, f"{target}.json")
    if os.path.exists(mp_path):
        with open(mp_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return rom_render.analyze_multiplayer_bleeds(data, mode="multiplayer")

    raise FileNotFoundError(f"Unknown stage/arena id or path: {target}")


def summarize_causes(clashes):
    by_cause = {}
    for cl in clashes:
        c = cl["cause"]
        by_cause[c] = by_cause.get(c, 0) + 1
    return sorted(by_cause.items(), key=lambda kv: (-kv[1], kv[0]))


def main():
    ap = argparse.ArgumentParser(description="Detect ROM-exact NES 2x2 palette bleeds in BOWKAI TURBO levels.")
    ap.add_argument("targets", nargs="*", help="Stage IDs (e.g. stage_2_z0), arena IDs (dojo), or JSON paths")
    ap.add_argument("--all", action="store_true", help="Check all 23 Adventure zones + all Multiplayer arenas")
    ap.add_argument("--adventure", action="store_true", help="Check all 23 Adventure zones")
    ap.add_argument("--multiplayer", action="store_true", help="Check all Multiplayer arenas")
    ap.add_argument("--detail", action="store_true", help="List individual clashing 2x2 blocks")
    ap.add_argument("--max-detail", type=int, default=30, help="Max clash blocks printed per level with --detail")
    ap.add_argument("--json", action="store_true", help="Output structured JSON report")
    ap.add_argument("--strict", action="store_true", help="Exit 1 if any palette bleed is found")
    args = ap.parse_args()

    targets = list(args.targets)
    if args.all or (not targets and not args.adventure and not args.multiplayer):
        args.adventure = True
        args.multiplayer = True

    reports = []
    for t in targets:
        reports.append(analyze_target(t))
    if args.adventure:
        for item in adventure_io.list_levels():
            reports.append(rom_render.analyze_adventure_bleeds(adventure_io.get_level(item["id"])))
    if args.multiplayer:
        reg_path = os.path.join(ARENAS_DIR, "registry.json")
        if os.path.exists(reg_path):
            with open(reg_path, "r", encoding="utf-8") as f:
                reg = json.load(f)
            for aid in reg.get("arenas", []):
                ap_file = os.path.join(ARENAS_DIR, f"{aid}.json")
                if os.path.exists(ap_file):
                    with open(ap_file, "r", encoding="utf-8") as f:
                        adata = json.load(f)
                    reports.append(rom_render.analyze_multiplayer_bleeds(adata, mode="multiplayer"))

    total_clashes = sum(r["clash_count"] for r in reports)
    total_bleeding = sum(r["bleeding_cells"] for r in reports)

    if args.json:
        print(json.dumps({
            "total_levels": len(reports),
            "total_clashes": total_clashes,
            "total_bleeding_cells": total_bleeding,
            "reports": reports,
        }, indent=2))
    else:
        for r in reports:
            status = "CLEAN" if r["clash_count"] == 0 else f"{r['clash_count']:3d} clashes ({r['bleeding_cells']:3d} bleeding tiles)"
            print(f"{r['mode'][:3].upper()} {r['id']:14s} | {r['theme']:24s} (B{r['bank']:02d}) | {status}")
            if r["clash_count"] > 0:
                for cause, cnt in summarize_causes(r["clashes"])[:4]:
                    print(f"    [{cnt:3d}x] {cause}")
                if args.detail:
                    for cl in r["clashes"][: args.max_detail]:
                        cell_desc = ", ".join(
                            f"({c['x']},{c['y']}) {c['src']} wants P{c['wanted_pal']}->P{c['actual_pal']}"
                            for c in cl["cells"]
                        )
                        print(f"      attr({cl['attr_block_x']},{cl['attr_block_y']}) cols {cl['col_range'][0]}..{cl['col_range'][1]} rows {cl['row_range'][0]}..{cl['row_range'][1]}: {cell_desc}")
                    if len(r["clashes"]) > args.max_detail:
                        print(f"      ... ({len(r['clashes']) - args.max_detail} more clashing 2x2 blocks)")
        print(f"\nTotal: {len(reports)} level(s), {total_clashes} clashing 2x2 attribute block(s), {total_bleeding} bleeding tile(s).")

    if args.strict and total_clashes > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
