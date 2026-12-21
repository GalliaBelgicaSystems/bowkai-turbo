#!/usr/bin/env python3
"""Validate BOWKAI TURBO arena JSON files (schema, NES 2x2 attributes, spawns, hazards)."""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tiles import (
    ARENA_COLS,
    ARENA_ROW_OFF,
    ARENA_ROWS,
    MAX_BG_STAMPS,
    MAX_HAZARDS,
    MAX_PLAYERS,
    MAX_PUPS,
    SKY_BY_ID,
    STAMP_BY_ID,
    THEME_BY_ID,
    TILE_BY_CHAR,
    get_stamp_def,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ARENAS_DIR = os.path.join(REPO_ROOT, "arenas")
REGISTRY_PATH = os.path.join(ARENAS_DIR, "registry.json")
ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,23}$")


def find_attr_clashes(rows, bg_stamps=None, theme_id=None):
    """Return list of NES 2x2 attribute-block palette clashes across rows 3..28."""
    blocks = {}
    fg_occ = set()
    for r, row in enumerate(rows):
        sr = r + ARENA_ROW_OFF
        for c, ch in enumerate(row):
            if ch == ".":
                continue
            info = TILE_BY_CHAR.get(ch)
            if not info:
                continue
            fg_occ.add((c, r))
            key = (c >> 1, sr >> 1)
            blocks.setdefault(key, []).append((c, r, sr, ch, info["pal"]))

    if bg_stamps:
        for st in bg_stamps:
            if not isinstance(st, dict):
                continue
            sdef = get_stamp_def(st.get("stamp", ""), theme_id)
            if not sdef:
                continue
            sx, sy = st.get("x", 0), st.get("y", 0)
            pal = st.get("pal", sdef.get("defaultPal", 0))
            if not (isinstance(sx, int) and isinstance(sy, int) and isinstance(pal, int)):
                continue
            for dx, dy, _ in sdef["cells"]:
                c, r = sx + dx, sy + dy
                if 0 <= c < ARENA_COLS and 0 <= r < ARENA_ROWS and (c, r) not in fg_occ:
                    sr = r + ARENA_ROW_OFF
                    key = (c >> 1, sr >> 1)
                    blocks.setdefault(key, []).append((c, r, sr, f"bg:{sdef['id']}", pal))

    clashes = []
    for (bx, by), items in sorted(blocks.items()):
        pals = sorted(set(it[4] for it in items))
        if len(pals) > 1:
            clashes.append({
                "attr_block_x": bx,
                "attr_block_y": by,
                "palettes": pals,
                "cells": [{"x": it[0], "y": it[1], "char": it[3], "pal": it[4]} for it in items],
            })
    return clashes


def validate_arena(data, filename="<memory>"):
    """Validate an arena or Adventure stage dict. Returns dict with ok, errors, warnings, stats."""
    errors = []
    warnings = []

    if not isinstance(data, dict):
        return {"ok": False, "errors": [f"{filename}: top-level must be JSON object"], "warnings": [], "stats": {}}

    # Adventure stage JSON validation (with ROM-exact Bank-12 palette-bleed detection)
    if data.get("mode") == "adventure" or "stage_idx" in data:
        rows = data.get("rows")
        if not isinstance(rows, list) or len(rows) < ARENA_ROWS:
            errors.append(f"Adventure rows must have at least {ARENA_ROWS} rows")
            return {"ok": False, "errors": errors, "warnings": warnings, "stats": {}, "clashes": []}
        ncols = len(rows[0])
        if any(not isinstance(r, str) or len(r) != ncols for r in rows):
            errors.append(f"All Adventure rows must have identical width {ncols}")
            return {"ok": False, "errors": errors, "warnings": warnings, "stats": {}, "clashes": []}
        import rom_render
        bleed = rom_render.analyze_adventure_bleeds(data)
        clashes = bleed["clashes"]
        for cl in clashes:
            warnings.append(
                f"Attr block ({cl['attr_block_x']},{cl['attr_block_y']}) "
                f"[cols {cl['col_range'][0]}..{cl['col_range'][1]}, rows {cl['row_range'][0]}..{cl['row_range'][1]}]: "
                f"{cl['cause']}"
            )
        stats = {
            "width": ncols,
            "height": len(rows),
            "attr_clashes": len(clashes),
            "bleeding_cells": bleed["bleeding_cells"],
        }
        return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings, "stats": stats, "clashes": clashes}

    aid = data.get("id", "")
    if not isinstance(aid, str) or not ID_RE.match(aid):
        errors.append(f"Invalid id '{aid}' (must match ^[a-z][a-z0-9_]{{0,23}}$)")

    name = data.get("name", "")
    if not isinstance(name, str) or not (1 <= len(name.strip()) <= 16):
        errors.append(f"Invalid name '{name}' (must be 1..16 characters)")
    else:
        for ch in name:
            if not (32 <= ord(ch) <= 126):
                errors.append(f"Arena name '{name}' contains non-ASCII character")
                break
        if len(name.strip()) > 12:
            warnings.append(f"Name '{name}' > 12 chars will be truncated in Setup Menu ARENA row")

    if data.get("width", ARENA_COLS) != ARENA_COLS:
        errors.append(f"width must be {ARENA_COLS}, got {data.get('width')}")
    if data.get("height", ARENA_ROWS) != ARENA_ROWS:
        errors.append(f"height must be {ARENA_ROWS}, got {data.get('height')}")

    rows = data.get("rows")
    if not isinstance(rows, list) or len(rows) != ARENA_ROWS:
        errors.append(f"rows must contain exactly {ARENA_ROWS} strings")
        return {"ok": False, "errors": errors, "warnings": warnings, "stats": {}}

    tile_counts = {}
    has_spikes = False
    for r, row in enumerate(rows):
        if not isinstance(row, str) or len(row) != ARENA_COLS:
            errors.append(f"Row {r} must be a {ARENA_COLS}-character string (got {len(row) if isinstance(row, str) else type(row).__name__})")
            continue
        for c, ch in enumerate(row):
            if ch not in TILE_BY_CHAR or TILE_BY_CHAR[ch].get("advOnly"):
                errors.append(f"Row {r} col {c}: unknown tile char '{ch}'")
            else:
                tile_counts[ch] = tile_counts.get(ch, 0) + 1
                if TILE_BY_CHAR[ch]["col"] == "COL_SPIKE":
                    has_spikes = True

    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings, "stats": {}}

    # Theme, sky, and scenic background stamps check (all optional, backwards-compatible)
    theme = data.get("theme", "classic")
    if theme not in THEME_BY_ID:
        errors.append(f"Unknown theme '{theme}' (expected one of {', '.join(THEME_BY_ID)})")
    sky = data.get("sky")
    if sky is not None and sky not in SKY_BY_ID:
        errors.append(f"Unknown sky '{sky}' (expected one of {', '.join(SKY_BY_ID)})")
    bg_stamps = data.get("bg_stamps", [])
    if not isinstance(bg_stamps, list):
        errors.append("bg_stamps must be a list")
        bg_stamps = []
    else:
        if len(bg_stamps) > MAX_BG_STAMPS:
            errors.append(f"bg_stamps may contain at most {MAX_BG_STAMPS} entries (got {len(bg_stamps)})")
        if bg_stamps and theme == "classic":
            warnings.append("bg_stamps placed on 'classic' theme — switch theme to japan/ice/hell/wartorn/sky so scenic tiles render")
        for i, st in enumerate(bg_stamps):
            if not isinstance(st, dict):
                errors.append(f"bg_stamp {i+1} must be an object")
                continue
            sid = st.get("stamp", "")
            sdef = get_stamp_def(sid, theme)
            if not sdef:
                errors.append(f"bg_stamp {i+1}: unknown stamp '{sid}'")
                continue
            sx, sy = st.get("x"), st.get("y")
            pal = st.get("pal", sdef.get("defaultPal", 0))
            if not (isinstance(sx, int) and isinstance(sy, int)):
                errors.append(f"bg_stamp {i+1} ('{sid}'): x and y must be integers")
            elif not (0 <= sx < ARENA_COLS and 0 <= sy < ARENA_ROWS):
                errors.append(f"bg_stamp {i+1} ('{sid}'): ({sx},{sy}) out of arena bounds")
            if not (isinstance(pal, int) and 0 <= pal <= 3):
                errors.append(f"bg_stamp {i+1} ('{sid}'): pal must be 0..3")

    # NES 2x2 attribute block clash check
    clashes = find_attr_clashes(rows, bg_stamps, theme)
    for cl in clashes:
        desc = ", ".join(f"({cell['x']},{cell['y']}) '{cell['char']}' P{cell['pal']}" for cell in cl["cells"])
        warnings.append(f"NES 2x2 attribute block ({cl['attr_block_x']},{cl['attr_block_y']}) mixes palettes {cl['palettes']}: {desc}")

    # Vertical wrap alignment check (top row vs bottom row)
    wrap_mismatches = 0
    for c in range(ARENA_COLS):
        top_open = TILE_BY_CHAR[rows[0][c]]["col"] == "COL_EMPTY"
        bot_open = TILE_BY_CHAR[rows[ARENA_ROWS - 1][c]]["col"] == "COL_EMPTY"
        if top_open != bot_open:
            wrap_mismatches += 1
    if wrap_mismatches > 0:
        warnings.append(f"Top/bottom wrap openings differ in {wrap_mismatches} column(s) — falling through may hit solid border")

    # Spawns check
    spawns = data.get("spawns", [])
    if not isinstance(spawns, list) or len(spawns) != MAX_PLAYERS:
        errors.append(f"spawns must contain {MAX_PLAYERS} entries (P1..P4)")
    else:
        for i, sp in enumerate(spawns):
            if not isinstance(sp, dict):
                errors.append(f"Spawn {i+1} must be object")
                continue
            sx, sy = sp.get("x", -1), sp.get("y", -1)
            if not (isinstance(sx, int) and isinstance(sy, int)):
                errors.append(f"P{i+1} spawn coordinates must be integers")
                continue
            if not (0 <= sx <= ARENA_COLS - 2 and 0 <= sy <= ARENA_ROWS - 2):
                errors.append(f"P{i+1} spawn ({sx},{sy}) out of safe bounds (0..{ARENA_COLS-2}, 0..{ARENA_ROWS-2})")
                continue
            # Check archer 12x14 footprint across 2x2 tiles
            blocked = []
            for dy in (0, 1):
                for dx in (0, 1):
                    col_type = TILE_BY_CHAR[rows[sy + dy][sx + dx]]["col"]
                    if col_type in ("COL_SOLID", "COL_CRACKED", "COL_SPIKE"):
                        blocked.append(f"({sx+dx},{sy+dy})={col_type}")
            if blocked:
                errors.append(f"P{i+1} spawn ({sx},{sy}) overlaps {', '.join(blocked)}")

    # Portal pairing check (0 or 2 portals)
    portal_count = tile_counts.get("O", 0)
    if portal_count not in (0, 2):
        errors.append(f"Portals ('O') must come in a pair (0 or 2 tiles, found {portal_count})")

    # Powerup pedestals check
    pups = data.get("powerups", [])
    if not isinstance(pups, list) or len(pups) != MAX_PUPS:
        errors.append(f"powerups must contain exactly {MAX_PUPS} pedestal positions")
    else:
        for i, p in enumerate(pups):
            if not isinstance(p, dict):
                errors.append(f"Powerup {i+1} must be object")
                continue
            px, py = p.get("x", -1), p.get("y", -1)
            if not (isinstance(px, int) and isinstance(py, int)):
                errors.append(f"Powerup {i+1} coordinates must be integers")
                continue
            if not (0 <= px < ARENA_COLS and 0 <= py < ARENA_ROWS):
                errors.append(f"Powerup {i+1} ({px},{py}) out of arena bounds")
                continue
            col_type = TILE_BY_CHAR[rows[py][px]]["col"]
            if col_type in ("COL_SOLID", "COL_CRACKED", "COL_SPIKE"):
                errors.append(f"Powerup {i+1} ({px},{py}) placed inside {col_type}")

    # Hazards check
    hazards = data.get("hazards", [])
    if not isinstance(hazards, list) or len(hazards) > MAX_HAZARDS:
        errors.append(f"hazards may contain at most {MAX_HAZARDS} entries")
    else:
        for i, h in enumerate(hazards):
            if not isinstance(h, dict):
                errors.append(f"Hazard {i+1} must be object")
                continue
            for key in ("x", "y", "vx", "vy", "min_x", "max_x", "min_y", "max_y"):
                if not isinstance(h.get(key), int):
                    errors.append(f"Hazard {i+1} missing integer '{key}'")
            if all(isinstance(h.get(k), int) for k in ("x", "y", "vx", "vy", "min_x", "max_x", "min_y", "max_y")):
                if not (0 <= h["min_x"] <= h["x"] <= h["max_x"] <= 248):
                    errors.append(f"Hazard {i+1} X bounds invalid: min_x={h['min_x']}, x={h['x']}, max_x={h['max_x']}")
                if not (0 <= h["min_y"] <= h["y"] <= h["max_y"] <= 200):
                    errors.append(f"Hazard {i+1} Y bounds invalid: min_y={h['min_y']}, y={h['y']}, max_y={h['max_y']}")
                if h["vx"] == 0 and h["vy"] == 0:
                    warnings.append(f"Hazard {i+1} is stationary (vx=0, vy=0)")

    stats = {
        "solid_tiles": sum(cnt for ch, cnt in tile_counts.items() if TILE_BY_CHAR[ch]["col"] == "COL_SOLID"),
        "oneway_tiles": sum(cnt for ch, cnt in tile_counts.items() if TILE_BY_CHAR[ch]["col"] == "COL_ONEWAY"),
        "spike_tiles": sum(cnt for ch, cnt in tile_counts.items() if TILE_BY_CHAR[ch]["col"] == "COL_SPIKE"),
        "deco_tiles": sum(cnt for ch, cnt in tile_counts.items() if ch != "." and TILE_BY_CHAR[ch]["col"] == "COL_EMPTY"),
        "has_spikes": has_spikes,
        "attr_clashes": len(clashes),
        "wrap_mismatches": wrap_mismatches,
        "hazards": len(hazards) if isinstance(hazards, list) else 0,
    }
    return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings, "stats": stats, "clashes": clashes}


def main():
    parser = argparse.ArgumentParser(description="Validate BOWKAI TURBO arena JSON files.")
    parser.add_argument("files", nargs="*", help="Arena JSON file(s) to validate")
    parser.add_argument("--all", action="store_true", help="Validate all arenas in arenas/registry.json")
    parser.add_argument("--strict", action="store_true", help="Treat warnings (e.g. attribute clashes) as errors")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args()

    paths = list(args.files)
    if args.all or not paths:
        if os.path.exists(REGISTRY_PATH):
            with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
                reg = json.load(f)
            paths = [os.path.join(ARENAS_DIR, f"{aid}.json") for aid in reg.get("arenas", [])]

    all_ok = True
    results = []
    for p in paths:
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            res = validate_arena(data, p)
        except Exception as exc:
            res = {"ok": False, "errors": [f"{p}: {exc}"], "warnings": [], "stats": {}, "clashes": []}

        if args.strict and res["warnings"]:
            res["ok"] = False
            res["errors"].extend(res["warnings"])

        if not res["ok"]:
            all_ok = False
        results.append({"file": p, **res})

        if not args.json:
            status = "ARENA VALID" if res["ok"] else "INVALID"
            print(f"{os.path.basename(p)}: {status}")
            for err in res["errors"]:
                print(f"  ERROR: {err}")
            for warn in res["warnings"]:
                print(f"  WARN : {warn}")

    if args.json:
        print(json.dumps({"ok": all_ok, "results": results}, indent=2))

    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
