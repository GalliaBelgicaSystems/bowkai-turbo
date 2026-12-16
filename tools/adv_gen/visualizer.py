"""Pillow PNG debug visualizer for BOWKAI 26x128 Adventure levels and validated trajectories."""

from PIL import Image, ImageDraw

from .challenges import EN_ARCHER, EN_BAT, EN_SLIME, FIREBAR_ARM_PX, PUP_HEART
from .physics import ADV_COLS, ARENA_ROWS, ARENA_Y_TOP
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
    "<": (236, 68, 68),
    ">": (236, 68, 68),
    "C": (212, 148, 86),
    "I": (128, 224, 248),
    "S": (252, 208, 40),
    "G": (248, 96, 176),
    "D": (196, 56, 92),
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

CHUNK_SHORT = {
    "gap_jump": "GAP",
    "oneway_tiers": "TIERS",
    "spike_pit": "SPIKE",
    "wall_chimney": "CHIM",
    "wall_climb": "CLIMB",
    "vertical_ascent": "UP!",
    "vertical_descent": "DOWN!",
    "cracked_gate": "CRACK",
    "patrol_bridge": "PATROL",
    "sawblade_archer": "SAW/ARC",
    "recovery": "SAFE",
}


def render_level_image(
    rows: list[str],
    validation: ValidationResult,
    enemies=(),
    hazards=(),
    pickups=(),
    placed_chunks=(),
    stage_idx: int = 0,
    title: str = "Generated Parkour Level",
    scale: int = 3,
) -> Image.Image:
    """Render full 1024x208 world, chunk labels, trajectories, entities, and telemetry graph to PIL Image."""
    px_per_tile = 4 * scale  # 12px/tile when scale=3
    f = px_per_tile / 8.0

    world_w = ADV_COLS * px_per_tile
    world_h = ARENA_ROWS * px_per_tile
    header_h = 20
    panel_h = 112
    img = Image.new("RGB", (world_w, header_h + world_h + panel_h), (12, 14, 22))
    draw = ImageDraw.Draw(img)

    # Top chunk-sequence ruler
    draw.rectangle([0, 0, world_w, header_h - 1], fill=(18, 22, 32))
    for ch in placed_chunks:
        cx0 = ch.c_start * px_per_tile
        cx1 = (ch.c_end + 1) * px_per_tile
        draw.line([(cx0, 2), (cx0, header_h - 2)], fill=(70, 90, 120), width=1)
        draw.text((cx0 + 4, 4), f"{CHUNK_SHORT.get(ch.name, ch.name[:5])}({ch.realized_diff:.2f})", fill=(180, 210, 255))
        draw.line([(cx1 - 2, 2), (cx1 - 2, header_h - 2)], fill=(50, 62, 85), width=1)
    draw.text((96 * px_per_tile + 8, 4), "BOSS CHAMBER (LOCKED AT X=768)", fill=(240, 110, 100))

    # Subtle 1-screen (32-col) vertical grid markers & Boss chamber gate
    for sc in range(0, ADV_COLS, 32):
        gx = sc * px_per_tile
        col_line = (110, 46, 46) if sc == 96 else (30, 36, 52)
        draw.line([(gx, header_h), (gx, header_h + world_h)], fill=col_line, width=2 if sc == 96 else 1)

    # Tiles
    for r in range(ARENA_ROWS):
        for c in range(ADV_COLS):
            ch = rows[r][c]
            if ch == ".":
                continue
            x0 = c * px_per_tile
            y0 = header_h + r * px_per_tile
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
                    draw.line(
                        [(x0, y0), (x1, y0)],
                        fill=(min(255, color[0] + 45), min(255, color[1] + 45), min(255, color[2] + 45)),
                    )

    # Rejected jump attempts (thin red)
    for rej in validation.rejected_edges[:40]:
        sx = int(((rej.src.x_right - 4) * f))
        sy = header_h + int((rej.src.stand_py + 7 - ARENA_Y_TOP) * f)
        dx = int(((rej.dst.x_left + 4) * f))
        dy = header_h + int((rej.dst.stand_py + 7 - ARENA_Y_TOP) * f)
        draw.line([(sx, sy), (dx, dy)], fill=(150, 42, 42), width=1)

    # Validated spine trajectories (color-coded by move class)
    for traj in validation.path_edges:
        col = (
            (64, 240, 220)
            if traj.move_class in ("WALK", "NORMAL")
            else ((250, 210, 64) if traj.move_class == "PRECISION" else (240, 110, 250))
        )
        for i in range(0, len(traj.points) - 1, 2):
            px0, py0 = traj.points[i]
            px1, py1 = traj.points[min(len(traj.points) - 1, i + 1)]
            draw.line(
                [
                    int(px0 * f),
                    header_h + int((py0 - ARENA_Y_TOP) * f),
                    int(px1 * f),
                    header_h + int((py1 - ARENA_Y_TOP) * f),
                ],
                fill=col,
                width=2,
            )

    # Enemies, sawblades, pickups
    for e in enemies:
        ex = int(e.x * f)
        ey = header_h + int((e.y - ARENA_Y_TOP) * f)
        if e.kind == EN_SLIME:
            draw.line([int(e.minx * f), ey + 10, int(e.maxx * f), ey + 10], fill=(80, 200, 80), width=1)
            draw.rectangle([ex, ey, ex + int(12 * f), ey + int(12 * f)], fill=(80, 240, 100), outline=(255, 255, 255))
        elif e.kind == EN_BAT:
            if e.vx == 0:
                y0 = header_h + int((e.minx - ARENA_Y_TOP) * f)
                y1 = header_h + int((e.maxx - ARENA_Y_TOP) * f)
                draw.line([ex + 6, y0, ex + 6, y1], fill=(160, 90, 220), width=2)
            else:
                draw.line([int(e.minx * f), ey + 6, int(e.maxx * f), ey + 6], fill=(160, 90, 220), width=1)
            draw.ellipse([ex, ey, ex + int(12 * f), ey + int(10 * f)], fill=(190, 110, 255), outline=(255, 255, 255))
        else:
            draw.rectangle([ex, ey, ex + int(12 * f), ey + int(14 * f)], fill=(255, 140, 40), outline=(255, 255, 255))

    for h in hazards:
        hx = int(h.x * f)
        hy = header_h + int((h.y - ARENA_Y_TOP) * f)
        if getattr(h, "kind", 1) == 2:
            rr = int(FIREBAR_ARM_PX * f)
            draw.ellipse([hx - rr, hy - rr, hx + rr, hy + rr], outline=(255, 120, 40))
            draw.ellipse([hx - 4, hy - 4, hx + 8, hy + 8], fill=(255, 120, 40), outline=(255, 255, 255))
        else:
            draw.line([int(h.minx * f), hy + 6, int(h.maxx * f), hy + 6], fill=(240, 220, 60), width=2)
            draw.ellipse([hx - 4, hy - 4, hx + 8, hy + 8], fill=(255, 240, 90), outline=(220, 60, 40))

    for p in pickups:
        px = int(p.x * f)
        py = header_h + int((p.y - ARENA_Y_TOP) * f)
        pcol = (255, 70, 120) if p.kind == PUP_HEART else (90, 220, 255)
        draw.rectangle([px, py, px + int(10 * f), py + int(10 * f)], fill=pcol, outline=(255, 255, 255))

    # Bottom telemetry panel + Legend
    y_bot = header_h + world_h
    graph_h = panel_h - 36
    draw.rectangle([0, y_bot, world_w, y_bot + panel_h], fill=(20, 24, 34))
    draw.text(
        (10, y_bot + 5),
        f"{title} | {validation.reason} | PASS={validation.passed} | EN={len(enemies)} HAZ={len(hazards)} PUP={len(pickups)}",
        fill=(235, 240, 250),
    )

    # Legend swatches: right-aligned at scale>=3, second line cleanly below title at scale<=2
    leg_items = [
        ("NORMAL/WALK", (64, 240, 220)),
        ("PRECISION", (250, 210, 64)),
        ("DASH/WALLJMP", (240, 110, 250)),
        ("TARGET CURVE", (100, 170, 255)),
        ("HOP SCORE", (80, 255, 160)),
    ]
    if world_w >= 1350:
        lx = world_w - 640
        ly = y_bot + 5
    else:
        lx = 10
        ly = y_bot + 20
        graph_h = panel_h - 48
    for label, lc in leg_items:
        draw.rectangle([lx, ly + 2, lx + 10, ly + 10], fill=lc)
        draw.text((lx + 14, ly), label, fill=(210, 215, 225))
        lx += 122 if world_w >= 1350 else 118

    # Difficulty gridlines
    for pct in (0.25, 0.50, 0.75):
        gy = int(y_bot + panel_h - 10 - pct * graph_h)
        draw.line([(3 * px_per_tile, gy), (96 * px_per_tile, gy)], fill=(34, 40, 56), width=1)

    pts_curve = []
    for c in range(3, 96):
        d = target_difficulty(c, 95, stage_idx=stage_idx)
        pts_curve.append((c * px_per_tile + px_per_tile // 2, int(y_bot + panel_h - 10 - d * graph_h)))
    if len(pts_curve) >= 2:
        draw.line(pts_curve, fill=(100, 170, 255), width=2)

    for t in validation.path_edges:
        d = score_trajectory(t)
        hx = int(((t.src.c_end + t.dst.c_start) * 0.5) * px_per_tile)
        hy = int(y_bot + panel_h - 10 - d * graph_h)
        draw.ellipse([hx - 3, hy - 3, hx + 3, hy + 3], fill=(80, 255, 160))

    return img


def render_level_png(
    rows: list[str],
    validation: ValidationResult,
    out_path: str,
    enemies=(),
    hazards=(),
    pickups=(),
    placed_chunks=(),
    stage_idx: int = 0,
    title: str = "Generated Parkour Level",
    scale: int = 3,
) -> None:
    img = render_level_image(
        rows,
        validation,
        enemies=enemies,
        hazards=hazards,
        pickups=pickups,
        placed_chunks=placed_chunks,
        stage_idx=stage_idx,
        title=title,
        scale=scale,
    )
    img.save(out_path)


def render_sheet_png(stages: list, out_path: str, scale: int = 2) -> None:
    """Stack multiple GeneratedStage visualizations vertically into a single comparison sheet."""
    imgs = [
        render_level_image(
            st.rows,
            st.validation,
            enemies=st.enemies,
            hazards=st.hazards,
            pickups=st.pickups,
            placed_chunks=st.placed_chunks,
            stage_idx=st.stage_idx,
            title=f"Seed {st.seed} (Stage {st.stage_idx + 1})",
            scale=scale,
        )
        for st in stages
    ]
    w = max(im.width for im in imgs)
    total_h = sum(im.height + 6 for im in imgs)
    sheet = Image.new("RGB", (w, total_h), (8, 10, 14))
    y = 0
    for im in imgs:
        sheet.paste(im, (0, y))
        y += im.height + 6
    sheet.save(out_path)
