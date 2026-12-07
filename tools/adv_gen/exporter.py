"""Export generated Adventure Mode stages to RLE C headers and JSON metadata."""

import json
from .challenges import EnemySpec, HazardSpec, PickupSpec
from .generator import GeneratedStage, MAX_ENEMIES, MAX_HAZARDS, MAX_PICKUPS

EN_NAMES = {1: "EN_SLIME", 2: "EN_BAT", 3: "EN_ARCHER"}
PUP_NAMES = {
    1: "PUP_SHIELD",
    2: "PUP_WINGS",
    3: "PUP_BOMB",
    4: "PUP_DRILL",
    5: "PUP_BOLT",
    9: "PUP_HEART",
}


def rle_encode(rows: list[str]) -> list[int]:
    flat = "".join(rows)
    assert len(flat) == 26 * len(rows[0]), f"non-rectangular rows {len(flat)}"
    out: list[int] = []
    i = 0
    n = len(flat)
    while i < n:
        ch = flat[i]
        cnt = 1
        while i + cnt < n and flat[i + cnt] == ch and cnt < 255:
            cnt += 1
        out.append(cnt)
        out.append(ord(ch))
        i += cnt
    out.append(0)
    return out


def format_stage_c_snippet(stage: GeneratedStage, sym_name: str = "adv_gen_stage") -> str:
    """Format generated tiles (RLE) + padded Bank 2 entity tables as C snippet."""
    enc = rle_encode(stage.rows)
    lines = [
        f"/* Seed={stage.seed} (used={stage.used_seed}) | {stage.validation.reason} | {len(enc)} bytes RLE */",
        f"static const unsigned char {sym_name}_rle[{len(enc)}] = {{",
    ]
    for off in range(0, len(enc), 16):
        chunk = ", ".join(f"0x{b:02X}" for b in enc[off : off + 16])
        lines.append(f"    {chunk},")
    lines.append("};")

    # Padded entity tables matching AdvEnDef [8], [3], AdvPupDef [5]
    en_padded: list[EnemySpec] = list(stage.enemies[:MAX_ENEMIES])
    while len(en_padded) < MAX_ENEMIES:
        en_padded.append(EnemySpec(0, 0, 240, 0, 0, 0))
    lines.append(f"/* Enemies ({len(stage.enemies)}/{MAX_ENEMIES}) */")
    for e in en_padded:
        en_id = EN_NAMES.get(e.kind, "0")
        lines.append(f"    {{ {en_id}, {e.x}, {e.y}, {e.vx}, {e.minx}, {e.maxx}, {e.tmr} }},")

    hz_padded: list[HazardSpec] = list(stage.hazards[:MAX_HAZARDS])
    while len(hz_padded) < MAX_HAZARDS:
        hz_padded.append(HazardSpec(0, 0, 240, 0, 0, 0))
    lines.append(f"/* Hazards ({len(stage.hazards)}/{MAX_HAZARDS}) */")
    for h in hz_padded:
        if h.kind == 2:
            # Firebar packing: minx=center_x, maxx=(radius<<8)|phase0, tmr=balls.
            # Mirrors tools/compile_adventure.py packing + src/adv_load.c decoding.
            # The runtime arm is fixed at 24px; anything else would silently
            # diverge from the baked table, so fail loudly here.
            assert h.radius == 24, f"firebar radius must be 24, got {h.radius}"
            packed = ((h.radius & 0xFF) << 8) | (h.phase & 0xFF)
            lines.append(f"    {{ {h.kind}, {h.x}, {h.y}, {h.vx}, {h.minx}, {packed}, {h.balls} }},")
        else:
            lines.append(f"    {{ {h.kind}, {h.x}, {h.y}, {h.vx}, {h.minx}, {h.maxx}, 0 }},")

    pu_padded: list[PickupSpec] = list(stage.pickups[:MAX_PICKUPS])
    while len(pu_padded) < MAX_PICKUPS:
        pu_padded.append(PickupSpec(0, 0, 240))
    lines.append(f"/* Pickups ({len(stage.pickups)}/{MAX_PICKUPS}) */")
    for p in pu_padded:
        pu_id = PUP_NAMES.get(p.kind, "PUP_NONE")
        lines.append(f"    {{ {pu_id}, {p.x}, {p.y} }},")

    return "\n".join(lines)


def export_json(stage: GeneratedStage, out_path: str) -> None:
    enc = rle_encode(stage.rows)
    payload = {
        "seed": stage.seed,
        "used_seed": stage.used_seed,
        "stage_idx": stage.stage_idx,
        "rle_bytes": len(enc),
        "validation": {
            "passed": stage.validation.passed,
            "reason": stage.validation.reason,
            "hops": len(stage.validation.path_edges),
            "move_classes": [t.move_class for t in stage.validation.path_edges],
        },
        "chunks": [c.__dict__ for c in stage.placed_chunks],
        "enemies": [e.__dict__ for e in stage.enemies],
        "hazards": [h.__dict__ for h in stage.hazards],
        "pickups": [p.__dict__ for p in stage.pickups],
        "rows": stage.rows,
    }
    with open(out_path, "w") as f:
        json.dump(payload, f, indent=2)
