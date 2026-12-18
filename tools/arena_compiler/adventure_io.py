#!/usr/bin/env python3
"""Read, save, and reset Adventure Mode stages (Zone 0 & Zone 1) for the web Level Editor.

Reads the live RLE maps & entity tables directly from src/adv_rle.c (Zone 1) and
src/adv_zone0_b6.c (Zone 0) in ~10ms, preferring any saved user override in
adventure/<id>.json.

CLI:
  python3 tools/arena_compiler/adventure_io.py --list
  python3 tools/arena_compiler/adventure_io.py --get <id>
  python3 tools/arena_compiler/adventure_io.py --save <id> <json_path>
  python3 tools/arena_compiler/adventure_io.py --reset <id>
"""
import argparse
import json
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ADV_DIR = os.path.join(REPO_ROOT, "adventure")
RLE_C = os.path.join(REPO_ROOT, "src", "adv_rle.c")
RLE_HI_C = os.path.join(REPO_ROOT, "src", "adv_rle_hi_b9.c")
Z0_C = os.path.join(REPO_ROOT, "src", "adv_zone0_b6.c")
Z0_HI_C = os.path.join(REPO_ROOT, "src", "adv_zone0_hi_b6.c")

STAGE_META = [
    {"stage": 0,  "title": "TENGU SAKURA VALE",  "theme": "japan",      "sky": "0x21", "boss": "Daitengu"},
    {"stage": 1,  "title": "ONI BAMBOO HILLS",   "theme": "japan_base_front_element", "sky": "0x21", "boss": "Oni"},
    {"stage": 2,  "title": "TSUCHIGUMO SHRINE",  "theme": "japan_base_front_element", "sky": "0x21", "boss": "Tsuchigumo"},
    {"stage": 3,  "title": "DEMON SPIRE",        "theme": "japan_ice_biome", "sky": "0x02", "boss": "Tamamo-no-Mae"},
    {"stage": 4,  "title": "FROST TEMPLE",       "theme": "japan_ice_biome", "sky": "0x11", "boss": "Yuki-onna"},
    {"stage": 5,  "title": "SKY SHRINE",         "theme": "japan_ice_biome", "sky": "0x21", "boss": "Raijin"},
    {"stage": 6,  "title": "TIGER LAIR",         "theme": "japan_hell_biome", "sky": "0x0F", "boss": "Gashadokuro"},
    {"stage": 7,  "title": "CRIMSON KEEP",       "theme": "japan_hell_biome", "sky": "0x0F", "boss": "Yamata-no-Orochi"},
    {"stage": 8,  "title": "IRON PAGODA",        "theme": "japan_hell_biome", "sky": "0x06", "boss": "Nure-onna"},
    {"stage": 9,  "title": "EMBER DUNES",        "theme": "hell",       "sky": "0x06", "boss": "Ushi-oni"},
    {"stage": 10, "title": "WINTER PALACE",      "theme": "ice",        "sky": "0x11", "boss": "Kamaitachi"},
    {"stage": 11, "title": "SKY ASCENT",         "theme": "sky",        "sky": "0x21", "boss": "Otakemaru"},
]

EN_NAME_TO_ID = {"0": 0, "EN_SLIME": 1, "EN_BAT": 2, "EN_ARCHER": 3, "EN_NINJA": 4, "EN_RAIJIN": 5, "EN_SKEL": 6}
EN_ID_TO_LABEL = {1: "Wanyudo / Slime", 2: "Tengu / Bat", 3: "Skeleton Archer", 4: "Running Ninja"}
PUP_NAME_TO_ID = {
    "PUP_NONE": 0, "PUP_SHIELD": 1, "PUP_WINGS": 2,
    "PUP_BOMB": 3, "PUP_DRILL": 4, "PUP_BOLT": 5, "PUP_HEART": 9, "PUP_CRYSTAL": 10,
}
PUP_ID_TO_LABEL = {
    1: "Shield", 2: "Wings", 3: "Bomb Arrow", 4: "Drill Arrow", 5: "Bolt Arrow",
    9: "Heart", 10: "Dash Crystal",
}


def _parse_u8_array(txt: str, name: str):
    m = re.search(rf"{re.escape(name)}\[\d+\]\s*=\s*\{{([^}}]+)\}}", txt, re.S)
    assert m, f"Array {name} not found"
    return [int(x.strip(), 0) for x in m.group(1).split(",") if x.strip()]


def _parse_rle_bytes(txt: str, sym: str):
    m = re.search(rf"{re.escape(sym)}\[\d+\]\s*=\s*\{{([^}}]+)\}}", txt, re.S)
    assert m, f"RLE array {sym} not found"
    return [int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]{2}", m.group(1))]


def _rle_decode(enc, cols: int, nrows: int):
    chars = []
    i = 0
    while i < len(enc) and enc[i] != 0:
        cnt = enc[i]
        ch = chr(enc[i + 1])
        chars.append(ch * cnt)
        i += 2
    flat = "".join(chars)
    assert len(flat) == cols * nrows, f"RLE len {len(flat)} != {cols}*{nrows}"
    return [flat[r * cols : (r + 1) * cols] for r in range(nrows)]


def _parse_struct_2d(txt: str, name: str):
    """Parse static const AdvEnDef/AdvPupDef name[N][M] = { { { ... }, ... }, ... };"""
    m = re.search(rf"{re.escape(name)}\[\d+\]\[\d+\]\s*=\s*\{{(.*?)\n\}};", txt, re.S)
    assert m, f"Table {name} not found"
    body = m.group(1)
    # Split outer blocks by "    {" ... "    },"
    outer_blocks = re.findall(r"    \{\n(.*?)\n    \}", body, re.S)
    result = []
    for blk in outer_blocks:
        entries = []
        for inner in re.findall(r"\{\s*([^}]+)\s*\}", blk):
            parts = [p.strip() for p in inner.split(",")]
            entries.append(parts)
        result.append(entries)
    return result


def _load_all_compiled():
    with open(RLE_C, "r", encoding="utf-8") as f:
        rle_txt = f.read()
    rle_hi_txt = open(RLE_HI_C, "r", encoding="utf-8").read() if os.path.exists(RLE_HI_C) else ""
    with open(Z0_C, "r", encoding="utf-8") as f:
        z0_txt = f.read()
    z0_hi_txt = open(Z0_HI_C, "r", encoding="utf-8").read() if os.path.exists(Z0_HI_C) else ""

    b4_cols = _parse_u8_array(rle_txt, "adv_b4_cols")
    b4_rows = _parse_u8_array(rle_txt, "adv_b4_rows")
    b4_boss = _parse_u8_array(rle_txt, "adv_b4_boss_col")
    b4_chkx = _parse_u8_array(rle_txt, "adv_b4_chk_x")
    b4_chky = _parse_u8_array(rle_txt, "adv_b4_chk_y")
    b4_chk2x = _parse_u8_array(rle_txt, "adv_b4_chk2_x")
    b4_chk2y = _parse_u8_array(rle_txt, "adv_b4_chk2_y")
    b4_en = _parse_struct_2d(rle_txt, "adv_b4_en_data")
    b4_haz = _parse_struct_2d(rle_txt, "adv_b4_haz_data")
    b4_pup = _parse_struct_2d(rle_txt, "adv_b4_pup_data")
    if rle_hi_txt:
        b4_cols += _parse_u8_array(rle_hi_txt, "b9_cols")
        b4_rows += _parse_u8_array(rle_hi_txt, "b9_rows")
        b4_boss += _parse_u8_array(rle_hi_txt, "b9_boss_col")
        b4_chkx += _parse_u8_array(rle_hi_txt, "b9_chk_x")
        b4_chky += _parse_u8_array(rle_hi_txt, "b9_chk_y")
        b4_chk2x += _parse_u8_array(rle_hi_txt, "b9_chk2_x")
        b4_chk2y += _parse_u8_array(rle_hi_txt, "b9_chk2_y")
        b4_en += _parse_struct_2d(rle_hi_txt, "adv_b9_en_data")
        b4_haz += _parse_struct_2d(rle_hi_txt, "adv_b9_haz_data")
        b4_pup += _parse_struct_2d(rle_hi_txt, "adv_b9_pup_data")

    z0_cols = _parse_u8_array(z0_txt, "z0_cols")
    z0_rows = _parse_u8_array(z0_txt, "z0_rows")
    z0_chkx = _parse_u8_array(z0_txt, "z0_chk_x")
    z0_chky = _parse_u8_array(z0_txt, "z0_chk_y")
    z0_chk2x = _parse_u8_array(z0_txt, "z0_chk2_x")
    z0_chk2y = _parse_u8_array(z0_txt, "z0_chk2_y")
    z0_en = _parse_struct_2d(z0_txt, "adv_z0_en_data")
    z0_haz = _parse_struct_2d(z0_txt, "adv_z0_haz_data")
    z0_pup = _parse_struct_2d(z0_txt, "adv_z0_pup_data")
    if z0_hi_txt:
        z0_cols += _parse_u8_array(z0_hi_txt, "z0h_cols")
        z0_rows += _parse_u8_array(z0_hi_txt, "z0h_rows")
        z0_chkx += _parse_u8_array(z0_hi_txt, "z0h_chk_x")
        z0_chky += _parse_u8_array(z0_hi_txt, "z0h_chk_y")
        z0_chk2x += _parse_u8_array(z0_hi_txt, "z0h_chk2_x")
        z0_chk2y += _parse_u8_array(z0_hi_txt, "z0h_chk2_y")
        z0_en += _parse_struct_2d(z0_hi_txt, "adv_z0h_en_data")
        z0_haz += _parse_struct_2d(z0_hi_txt, "adv_z0h_haz_data")
        z0_pup += _parse_struct_2d(z0_hi_txt, "adv_z0h_pup_data")

    return {
        "rle_txt": rle_txt + "\n" + rle_hi_txt, "z0_txt": z0_txt + "\n" + z0_hi_txt,
        "b4": (b4_cols, b4_rows, b4_boss, b4_chkx, b4_chky, b4_chk2x, b4_chk2y, b4_en, b4_haz, b4_pup),
        "z0": (z0_cols, z0_rows, z0_chkx, z0_chky, z0_chk2x, z0_chk2y, z0_en, z0_haz, z0_pup),
    }


def _extract_entities(en_rows, haz_rows, pup_rows):
    enemies = []
    for parts in en_rows:
        kind = EN_NAME_TO_ID.get(parts[0], 0)
        if kind == 0:
            continue
        enemies.append({
            "kind": kind,
            "label": EN_ID_TO_LABEL.get(kind, f"Enemy {kind}"),
            "x": int(parts[1]),
            "y": int(parts[2]),
            "vx": int(parts[3]),
            "minx": int(parts[4]),
            "maxx": int(parts[5]),
            "tmr": int(parts[6]),
        })
    hazards = []
    for parts in haz_rows:
        kind = int(parts[0])
        if kind == 0:
            continue
        hazards.append({
            "kind": kind,
            "label": "Firebar" if kind == 2 else "Saw",
            "x": int(parts[1]),
            "y": int(parts[2]),
            "vx": int(parts[3]),
            "minx": int(parts[4]),
            "maxx": int(parts[5]),
        })
    pickups = []
    for parts in pup_rows:
        kind = PUP_NAME_TO_ID.get(parts[0], 0)
        if kind == 0:
            continue
        pickups.append({
            "kind": kind,
            "label": PUP_ID_TO_LABEL.get(kind, f"Pickup {kind}"),
            "x": int(parts[1]),
            "y": int(parts[2]),
        })
    return enemies, hazards, pickups


def _stage_id(stage_idx: int, zone: int) -> str:
    return f"stage_{stage_idx + 1}_z{zone}"


def _parse_stage_id(sid: str):
    m = re.match(r"^stage_(\d+)_z([01])$", sid)
    if not m:
        raise ValueError(f"Invalid adventure level id: {sid}")
    sidx = int(m.group(1)) - 1
    zone = int(m.group(2))
    if not (0 <= sidx < 12):
        raise ValueError(f"Stage index out of range: {sidx}")
    if zone == 0 and not (1 <= sidx <= 11):
        raise ValueError(f"Stage {sidx + 1} has no Zone 0")
    return sidx, zone


def list_levels():
    compiled = _load_all_compiled()
    b4_cols, b4_rows, b4_boss, *_ = compiled["b4"]
    z0_cols, z0_rows, *_ = compiled["z0"]
    items = []
    idx = 0
    for sidx, meta in enumerate(STAGE_META):
        # Zone 0 first (if stage 2..12)
        if 1 <= sidx <= 11 and (sidx - 1) < len(z0_cols):
            zi = sidx - 1
            sid = _stage_id(sidx, 0)
            cols, rows = z0_cols[zi], z0_rows[zi]
            ov = os.path.exists(os.path.join(ADV_DIR, f"{sid}.json"))
            items.append({
                "id": sid,
                "name": f"STG {sidx + 1} (Z0): {meta['title']}",
                "index": idx,
                "stage_idx": sidx,
                "zone": 0,
                "width": cols,
                "height": rows,
                "layout": "tall" if rows > 26 else "flat",
                "theme": meta["theme"],
                "sky": meta["sky"],
                "boss": meta["boss"],
                "has_portal": True,
                "has_override": ov,
            })
            idx += 1
        # Zone 1 (Boss Area)
        sid = _stage_id(sidx, 1)
        cols, rows = b4_cols[sidx], b4_rows[sidx]
        ov = os.path.exists(os.path.join(ADV_DIR, f"{sid}.json"))
        zone_tag = "Z1" if (1 <= sidx <= 10) else "BOSS"
        items.append({
            "id": sid,
            "name": f"STG {sidx + 1} ({zone_tag}): {meta['title']}",
            "index": idx,
            "stage_idx": sidx,
            "zone": 1,
            "width": cols,
            "height": rows,
            "layout": "tall" if rows > 26 else "flat",
            "theme": meta["theme"],
            "sky": meta["sky"],
            "boss": meta["boss"],
            "boss_col": b4_boss[sidx],
            "has_portal": False,
            "has_override": ov,
        })
        idx += 1
    return items


def get_level(sid: str):
    sidx, zone = _parse_stage_id(sid)
    meta = STAGE_META[sidx]
    ov_path = os.path.join(ADV_DIR, f"{sid}.json")
    if os.path.exists(ov_path):
        with open(ov_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["has_override"] = True
        data.setdefault("spawns", [])
        data.setdefault("powerups", [])
        data.setdefault("hazards", [])
        data.setdefault("bg_stamps", [])
        for en in data.get("adv_enemies") or []:
            if not en.get("label"):
                kind = int(en.get("kind", 0))
                en["label"] = EN_ID_TO_LABEL.get(kind, f"Enemy {kind}")
        for hz in data.get("adv_hazards") or []:
            if not hz.get("label"):
                kind = int(hz.get("kind", 0))
                hz["label"] = "Firebar" if kind == 2 else "Saw"
        for pu in data.get("adv_pickups") or []:
            if not pu.get("label"):
                kind = int(pu.get("kind", 0))
                pu["label"] = PUP_ID_TO_LABEL.get(kind, f"Pickup {kind}")
        return data

    compiled = _load_all_compiled()
    if zone == 1:
        b4_cols, b4_rows, b4_boss, b4_chkx, b4_chky, b4_chk2x, b4_chk2y, b4_en, b4_haz, b4_pup = compiled["b4"]
        sym = f"adv_stage_{sidx}_rle"
        cols, nrows = b4_cols[sidx], b4_rows[sidx]
        rows = _rle_decode(_parse_rle_bytes(compiled["rle_txt"], sym), cols, nrows)
        enemies, adv_hazards, pickups = _extract_entities(b4_en[sidx], b4_haz[sidx], b4_pup[sidx])
        chk1 = [b4_chkx[sidx], b4_chky[sidx]]
        chk2 = [b4_chk2x[sidx], b4_chk2y[sidx]]
        boss_col = b4_boss[sidx]
        has_portal = False
    else:
        zi = sidx - 1
        z0_cols, z0_rows, z0_chkx, z0_chky, z0_chk2x, z0_chk2y, z0_en, z0_haz, z0_pup = compiled["z0"]
        sym = f"adv_z0_stage_{sidx}_rle"
        cols, nrows = z0_cols[zi], z0_rows[zi]
        rows = _rle_decode(_parse_rle_bytes(compiled["z0_txt"], sym), cols, nrows)
        enemies, adv_hazards, pickups = _extract_entities(z0_en[zi], z0_haz[zi], z0_pup[zi])
        chk1 = [z0_chkx[zi], z0_chky[zi]]
        chk2 = [z0_chk2x[zi], z0_chk2y[zi]]
        boss_col = 0
        has_portal = True

    # Find P1 spawn row near col 3 (same logic as adv_load.c)
    spawn_c = 3
    spawn_r = nrows - 5
    for r in range(nrows - 1, 2, -1):
        if rows[r][spawn_c] in ("#", "%", "=", "|") and rows[r - 1][spawn_c] == ".":
            spawn_r = r - 2
            break

    return {
        "schema_version": 1,
        "mode": "adventure",
        "id": sid,
        "name": f"STG {sidx + 1} ({'Z0' if zone == 0 else 'Z1'}): {meta['title']}",
        "stage_idx": sidx,
        "zone": zone,
        "boss_name": meta["boss"],
        "width": cols,
        "height": nrows,
        "theme": meta["theme"],
        "sky": meta["sky"],
        "bg_stamps": [],
        "rows": rows,
        "spawns": [{"player": 1, "x": spawn_c, "y": max(1, spawn_r)}],
        "powerups": [],
        "hazards": [],
        "boss_col": boss_col,
        "has_portal": has_portal,
        "checkpoint": chk1,
        "checkpoint2": chk2,
        "adv_enemies": enemies,
        "adv_hazards": adv_hazards,
        "adv_pickups": pickups,
        "has_override": False,
    }


def save_level(sid: str, data: dict):
    sidx, zone = _parse_stage_id(sid)
    rows = data.get("rows")
    if not isinstance(rows, list) or len(rows) < 26:
        raise ValueError("Invalid adventure rows")
    cols = len(rows[0])
    if any(len(r) != cols for r in rows):
        raise ValueError("All rows must have identical width")
    out = dict(data)
    out["id"] = sid
    out["stage_idx"] = sidx
    out["zone"] = zone
    out["width"] = cols
    out["height"] = len(rows)
    out["has_override"] = True
    os.makedirs(ADV_DIR, exist_ok=True)
    dst = os.path.join(ADV_DIR, f"{sid}.json")
    tmp = dst + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
        f.write("\n")
    os.replace(tmp, dst)
    return os.path.relpath(dst, REPO_ROOT)


def reset_level(sid: str):
    _parse_stage_id(sid)
    dst = os.path.join(ADV_DIR, f"{sid}.json")
    if os.path.exists(dst):
        os.remove(dst)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--get", type=str)
    ap.add_argument("--save", nargs=2, metavar=("ID", "JSON_PATH"))
    ap.add_argument("--reset", type=str)
    args = ap.parse_args()

    if args.list:
        print(json.dumps({"success": True, "levels": list_levels()}))
    elif args.get:
        print(json.dumps({"success": True, "data": get_level(args.get)}))
    elif args.save:
        sid, jpath = args.save
        with open(jpath, "r", encoding="utf-8") as f:
            data = json.load(f)
        rel = save_level(sid, data)
        print(json.dumps({"success": True, "id": sid, "path": rel}))
    elif args.reset:
        reset_level(args.reset)
        print(json.dumps({"success": True, "id": args.reset}))
    else:
        ap.error("Specify --list, --get, --save, or --reset")


if __name__ == "__main__":
    main()
