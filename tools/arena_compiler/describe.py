#!/usr/bin/env python3
"""Generate semantic Markdown or JSON descriptions of BOWKAI TURBO arena files."""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tiles import ARENA_COLS, ARENA_ROWS, TILE_BY_CHAR
from validate import validate_arena


def analyze_arena(data):
    val = validate_arena(data)
    rows = data.get("rows", [])

    # Check horizontal symmetry
    total_cells = ARENA_ROWS * (ARENA_COLS // 2)
    sym_matches = 0
    for row in rows:
        for c in range(ARENA_COLS // 2):
            lc = row[c]
            rc = row[ARENA_COLS - 1 - c]
            expected_rc = TILE_BY_CHAR.get(lc, {}).get("mirror", lc)
            if rc == expected_rc:
                sym_matches += 1
    sym_pct = round(100.0 * sym_matches / total_cells, 1) if total_cells else 0.0

    # Check wrap corridors
    top_bot_gaps = [c for c in range(ARENA_COLS) if rows[0][c] == "." and rows[-1][c] == "."]
    side_gaps = [r for r in range(ARENA_ROWS) if rows[r][0] == "." and rows[r][-1] == "."]

    return {
        "id": data.get("id"),
        "name": data.get("name"),
        "valid": val["ok"],
        "errors": val["errors"],
        "warnings": val["warnings"],
        "stats": val["stats"],
        "symmetry_percent": sym_pct,
        "vertical_wrap_columns": top_bot_gaps,
        "horizontal_wrap_rows": side_gaps,
        "spawns": data.get("spawns", []),
        "powerups": data.get("powerups", []),
        "hazards": data.get("hazards", []),
    }


def format_markdown(info):
    lines = [
        f"# Arena: {info['name']} (`{info['id']}`)",
        "",
        f"- **Validation:** {'VALID' if info['valid'] else 'INVALID'}",
        f"- **Horizontal Symmetry:** {info['symmetry_percent']}%",
        f"- **NES 2x2 Attribute Clashes:** {info['stats'].get('attr_clashes', 0)}",
        f"- **Tiles:** solid={info['stats'].get('solid_tiles', 0)}, oneway={info['stats'].get('oneway_tiles', 0)}, spike={info['stats'].get('spike_tiles', 0)}, deco={info['stats'].get('deco_tiles', 0)}",
        f"- **Vertical Wrap Columns (0..31):** {info['vertical_wrap_columns'] or 'None'}",
        f"- **Horizontal Wrap Rows (0..25):** {info['horizontal_wrap_rows'] or 'None'}",
        "",
        "## Spawns",
    ]
    for i, sp in enumerate(info["spawns"], 1):
        lines.append(f"- **P{i}:** tile `({sp['x']}, {sp['y']})` (px `{sp['x']*8}, {sp['y']*8}`)")
    lines.append("")
    lines.append("## Powerup Pedestals")
    for i, p in enumerate(info["powerups"], 1):
        lines.append(f"- **Pedestal {i}:** tile `({p['x']}, {p['y']})`")
    lines.append("")
    lines.append("## Moving Hazards")
    if not info["hazards"]:
        lines.append("- None")
    else:
        for i, h in enumerate(info["hazards"], 1):
            axis = "Horizontal" if h["vx"] != 0 and h["vy"] == 0 else ("Vertical" if h["vy"] != 0 and h["vx"] == 0 else "Diagonal")
            lines.append(
                f"- **Hazard {i} ({axis}):** start `({h['x']}, {h['y']})`, vel `({h['vx']}, {h['vy']})`, bounds X `[{h['min_x']}..{h['max_x']}]` Y `[{h['min_y']}..{h['max_y']}]`"
            )
    if info["warnings"]:
        lines.append("")
        lines.append("## Warnings")
        for w in info["warnings"]:
            lines.append(f"- {w}")
    if info["errors"]:
        lines.append("")
        lines.append("## Errors")
        for e in info["errors"]:
            lines.append(f"- {e}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Describe BOWKAI TURBO arena JSON file.")
    parser.add_argument("file", help="Path to arena JSON")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    args = parser.parse_args()

    with open(args.file, "r", encoding="utf-8") as f:
        data = json.load(f)
    info = analyze_arena(data)
    if args.format == "json":
        print(json.dumps(info, indent=2))
    else:
        print(format_markdown(info))


if __name__ == "__main__":
    main()
