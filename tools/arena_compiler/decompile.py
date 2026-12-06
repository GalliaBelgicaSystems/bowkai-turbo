#!/usr/bin/env python3
"""Decompile the original 6 arenas from src/arenas.c into arenas/*.json + registry.json."""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tiles import ARENA_COLS, ARENA_ROWS
from validate import ARENAS_DIR, REGISTRY_PATH, REPO_ROOT

SRC_ARENAS = os.path.join(REPO_ROOT, "src", "arenas.c")

ARENA_ORDER = ["dojo", "shrine", "fort", "peaks", "temple", "castle"]
ARENA_NAMES = {
    "dojo": "BAMBOO DOJO",
    "shrine": "TORII SHRINE",
    "fort": "ONI FORTRESS",
    "peaks": "MISTY PEAKS",
    "temple": "CLOUD TEMPLE",
    "castle": "SHADOW KEEP",
}
HAZARDS_BY_ARENA = {
    "dojo": [],
    "shrine": [
        {"x": 124, "y": 152, "vx": 1, "vy": 0, "min_x": 88, "max_x": 160, "min_y": 152, "max_y": 152}
    ],
    "fort": [
        {"x": 72, "y": 72, "vx": 1, "vy": 0, "min_x": 40, "max_x": 208, "min_y": 72, "max_y": 72},
        {"x": 176, "y": 120, "vx": -1, "vy": 0, "min_x": 40, "max_x": 208, "min_y": 120, "max_y": 120},
    ],
    "peaks": [
        {"x": 96, "y": 88, "vx": 1, "vy": 0, "min_x": 48, "max_x": 200, "min_y": 88, "max_y": 88}
    ],
    "temple": [
        {"x": 124, "y": 96, "vx": 0, "vy": 1, "min_x": 124, "max_x": 124, "min_y": 32, "max_y": 168}
    ],
    "castle": [
        {"x": 80, "y": 104, "vx": 1, "vy": 0, "min_x": 44, "max_x": 204, "min_y": 104, "max_y": 104},
        {"x": 124, "y": 88, "vx": 0, "vy": 1, "min_x": 124, "max_x": 124, "min_y": 72, "max_y": 128},
    ],
}


def unescape_c_str(raw):
    return raw.replace("\\\\", "\\").replace('\\"', '"')


def parse_rows(src, aid):
    m = re.search(rf"static const char \* const arena_{aid}\[ARENA_ROWS\]\s*=\s*\{{(.*?)\}};", src, re.DOTALL)
    if not m:
        raise ValueError(f"Could not find arena_{aid} in src/arenas.c")
    block = m.group(1)
    strs = re.findall(r'"((?:[^"\\]|\\.)*)"', block)
    rows = [unescape_c_str(s) for s in strs]
    if len(rows) != ARENA_ROWS or any(len(r) != ARENA_COLS for r in rows):
        raise ValueError(f"Unexpected dimensions in arena_{aid}: {len(rows)} rows")
    return rows


def parse_tuple_table(src, name):
    m = re.search(rf"{name}\[ARENA_COUNT\].*?\{{(.*?)\n\}};", src, re.DOTALL)
    if not m:
        raise ValueError(f"Could not find {name} in src/arenas.c")
    body = m.group(1)
    # Match each arena's outer { { x, y }, ... } line
    arena_lines = re.findall(r"\{\s*(\{\s*\d+\s*,\s*\d+\s*\}(?:\s*,\s*\{\s*\d+\s*,\s*\d+\s*\})*)\s*\}", body)
    parsed = []
    for line in arena_lines:
        pairs = [(int(x), int(y)) for x, y in re.findall(r"\{\s*(\d+)\s*,\s*(\d+)\s*\}", line)]
        parsed.append(pairs)
    return parsed


def main():
    with open(SRC_ARENAS, "r", encoding="utf-8") as f:
        src = f.read()

    spawns_all = parse_tuple_table(src, "spawn_coords")
    pups_all = parse_tuple_table(src, "pup_coords")
    if len(spawns_all) != len(ARENA_ORDER) or len(pups_all) != len(ARENA_ORDER):
        raise ValueError("Mismatch in spawn_coords / pup_coords arena count")

    os.makedirs(ARENAS_DIR, exist_ok=True)
    for idx, aid in enumerate(ARENA_ORDER):
        rows = parse_rows(src, aid)
        obj = {
            "schema_version": 1,
            "id": aid,
            "name": ARENA_NAMES[aid],
            "width": ARENA_COLS,
            "height": ARENA_ROWS,
            "rows": rows,
            "spawns": [{"player": i + 1, "x": x, "y": y} for i, (x, y) in enumerate(spawns_all[idx])],
            "powerups": [{"x": x, "y": y} for x, y in pups_all[idx]],
            "hazards": HAZARDS_BY_ARENA[aid],
        }
        out_path = os.path.join(ARENAS_DIR, f"{aid}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2)
            f.write("\n")
        print(f"Wrote {os.path.relpath(out_path, REPO_ROOT)}")

    with open(REGISTRY_PATH, "w", encoding="utf-8") as f:
        json.dump({"version": 1, "arenas": ARENA_ORDER}, f, indent=2)
        f.write("\n")
    print(f"Wrote {os.path.relpath(REGISTRY_PATH, REPO_ROOT)}")


if __name__ == "__main__":
    main()
