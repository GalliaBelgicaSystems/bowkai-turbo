"""Pillow PNG debug visualizer for BOWKAI 26x128 Adventure levels and validated trajectories."""

from PIL import Image, ImageDraw

from .challenges import EN_ARCHER, EN_BAT, EN_SLIME, PUP_HEART
from .generator import GeneratedStage
from .physics import ADV_COLS, ARENA_ROWS, ARENA_Y_TOP, TileGrid
from .scorer import score_trajectory, target_difficulty
from .validator import ValidationResult

TILE_COLORS = {
    "#": (56, 148, 64),
    "%": (34, 102, 46),
    "=": (168, 92, 36),
    "|": (110, 118, 134),
    "-": (224, 168, 48),
    "*": (200, 128, 64),
    "^": (220, 44, 44),
    "v": (220, 44, 44),
    "O": (132, 82, 224),
    "L": (248, 220, 112),
    "T": (190, 62, 40),
    "M": (190, 62, 40),
    "R": (190, 62, 40),
    "P": (160, 48, 32),
    "W": (96, 84, 72),
    "B": (46, 120, 56),
    "F": (72, 160, 78),
    "A": (50, 68, 92),
}


def render_level_png(
    rows: list[str],
    validation: ValidationResult,
    out_path: str,
    enemies=(),
    hazards=(),
    pickups=(),
    stage_idx: int = 0,
    title: str = "Generated Parkour Level",
    scale: int = 3,
) -> None:
    """Render full 1024x208 world, trajectories, entities, and difficulty graph to PNG."""
    ts = 8 * scale // 2  # Wait: 1024 * 1.5 = 1536 -> use 12px/tile (scale=3 -> 1 tile = 12px, 1536x312 + telemetry 108px)
    px_per_tile = 4 * scale  # 12px/tile when scale=3; 1 px = 1.5px * (scale/2) -> factor = px_per_tile / 8
    f = px_per_tile / 8.0

    world_w = ADV_COLS * px_per_tile
    world_h = ARENA_ROWS * px_per_tile
    panel_h = 108
    img = Image.new("RGB", (world_w, world_h + panel_h), (12, 14, 22))
    draw = ImageDraw.Draw(img)

    # Subtle 1-screen (32-col) vertical grid markers & Boss chamber tint
    for sc in range(0, ADV_COLS, 32):
        gx = sc * px_per_tile
        col_line = (90, 50, 50) if sc == 96 else (30, 36, 52)
        draw.line([(gx, 0), (gx, world_h)], fill=col_line, width=2 if sc == 96 else 1)

    # Tiles
    for r in range(ARENA_ROWS):
        for c in range(ADV_COLS):
            ch = rows[r][c]
            if ch == ".":
                continue
            x0 = c * px_per_tile
            y0 = r * px_per_tile
            x1 = x0 + px_per_tile - 1
            y1 = y0 + px_per_tile - 1
            color = TILE_COLORS.get(ch, (120, 120, 120))
            if ch == "-":
                draw.rectangle([x0, y0, x1, y0 + max(2, px_per_tile // 3)], fill=color)
            elif ch == "^":
                draw.polygon([(x0, y1), ((x0 + x1) // 2, y0 + 2), (x1, y1)], fill=color)
            elif ch == "v":
                draw.polygon([(x0, y0), ((x0 + x1) // 2, y1 - 2), (x1, y0)], fill=color)
            else:
                draw.rectangle([x0, y0, x1, y1], fill=color)
                if ch in ("#", "=", "*"):
                    draw.line([(x0, y0), (x1, y0)], fill=(min(255, color[0] + 45), min(255, color[1] + 45), min(255, color[2] + 45)))

    # Rejected edges (dashed red)
    for rej in validation.rejected_edges[:40]:
        sx = int(((rej.src.x_right - 4) * f))
        sy = int((rej.src.stand_py + 7 - ARENA_Y_TOP) * f)
        dx = int(((rej.dst.x_left + 4) * f))
        dy = int((rej.dst.stand_py + 7 - ARENA_Y_TOP) * f)
        draw.line([(sx, sy), (dx, dy)], fill=(150, 42, 42), width=1)

    # Validated spine trajectories (cyan/gold dots)
    for traj in validation.path_edges:
        col = (64, 240, 220) if traj.move_class in ("WALK", "NORMAL") else (
            (250, 210, 64) if traj.move_class == "PRECISION" else (240, 110, 250)
        )
        for i in range(0, len(traj.points) - 1, 2):
            px0, py0 = traj.points[i]
            px1, py1 = traj.points[min(len(traj.points) - 1, i + 1)]
            draw.line(
                [int(px0 * f), int((py0 - ARENA_Y_TOP) * f), int(px1 * f), int((py1 - ARENA_Y_TOP) * f)],
                fill=col,
                width=2,
            )

    # Enemies, sawblades, pickups
    for e in enemies:
        ex = int(e.x * f)
        ey = int((e.y - ARENA_Y_TOP) * f)
        if e.kind == EN_SLIME:
            draw.line([int(e.minx * f), ey + 10, int(e.maxx * f), ey + 10], fill=(80, 200, 80), width=1)
            draw.rectangle([ex, ey, ex + int(12 * f), ey + int(12 * f)], fill=(80, 240, 100), outline=(255, 255, 255))
        elif e.kind == EN_BAT:
            draw.line([int(e.minx * f), ey + 6, int(e.maxx * f), ey + 6], fill=(160, 90, 220), width=1)
            draw.ellipse([ex, ey, ex + int(12 * f), ey + int(10 * f)], fill=(190, 110, 255), outline=(255, 255, 255))
        else:
            draw.rectangle([ex, ey, ex + int(12 * f), ey + int(14 * f)], fill=(255, 140, 40), outline=(255, 255, 255))

    for h in hazards:
        hx = int(h.x * f)
        hy = int((h.y - ARENA_Y_TOP) * f)
        draw.line([int(h.minx * f), hy + 6, int(h.maxx * f), hy + 6], fill=(240, 220, 60), width=2)
        draw.ellipse([hx - 4, hy - 4, hx + 8, hy + 8], fill=(255, 240, 90), outline=(220, 60, 40))

    for p in pickups:
        px = int(p.x * f)
        py = int((p.y - ARENA_Y_TOP) * f)
        pcol = (255, 70, 120) if p.kind == PUP_HEART else (90, 220, 255)
        draw.rectangle([px, py, px + int(10 * f), py + int(10 * f)], fill=pcol, outline=(255, 255, 255))

    # Bottom telemetry panel: target difficulty curve + realized hops
    py_base = world_h + 12
    graph_h = panel_h - 32
    draw.rectangle([0, world_h, world_w, world_h + panel_h], fill=(20, 24, 34))
    draw.text((10, world_h + 4), f"{title} | {validation.reason} | PASS={validation.passed}", fill=(235, 240, 250))

    # Target curve
    pts_curve = []
    for c in range(3, 96):
        d = target_difficulty(c, 95, stage_idx=stage_idx)
        pts_curve.append((c * px_per_tile + px_per_tile // 2, int(world_h + panel_h - 10 - d * graph_h)))
    if len(pts_curve) >= 2:
        draw.line(pts_curve, fill=(100, 170, 255), width=2)

    # Realized hop markers
    for t in validation.path_edges:
        d = score_trajectory(t)
        hx = int(((t.src.c_end + t.dst.c_start) * 0.5) * px_per_tile)
        hy = int(world_h + panel_h - 10 - d * graph_h)
        draw.ellipse([hx - 3, hy - 3, hx + 3, hy + 3], fill=(80, 255, 160))

    img.save(out_path)
