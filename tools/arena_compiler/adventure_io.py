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

_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

REPO_ROOT = os.path.dirname(os.path.dirname(_THIS_DIR))
ADV_DIR = os.path.join(REPO_ROOT, "adventure")
RLE_C = os.path.join(REPO_ROOT, "src", "adv_rle.c")
RLE_HI_C = os.path.join(REPO_ROOT, "src", "adv_rle_hi_b9.c")
Z0_C = os.path.join(REPO_ROOT, "src", "adv_zone0_b6.c")
Z0_HI_C = os.path.join(REPO_ROOT, "src", "adv_zone0_hi_b6.c")

_ADV_PALS_CACHE = None


def load_screens_adv_pals():
    """Parse exact 12x4x4 adv_bg_pals table from src/screens.c (single source of truth with ROM)."""
    global _ADV_PALS_CACHE
    if _ADV_PALS_CACHE is not None:
        return _ADV_PALS_CACHE
    screens_txt = open(os.path.join(REPO_ROOT, "src", "screens.c"), encoding="utf-8").read()
    m = re.search(r"adv_bg_pals\[ADV_STAGE_COUNT\]\[16\]\s*=\s*\{(.*?)\n\};", screens_txt, re.S)
    pal_body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    vals = [int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]{2}", pal_body)]
    assert len(vals) == 12 * 16, f"Expected 192 palette bytes in src/screens.c, got {len(vals)}"
    adv_pals = []
    for s in range(12):
        row = vals[s * 16 : (s + 1) * 16]
        adv_pals.append([row[0:4], row[4:8], row[8:12], row[12:16]])
    _ADV_PALS_CACHE = adv_pals
    return adv_pals


def should_auto_skin_custom(rows, bg_stamps, theme_id: str) -> bool:
    """Return True iff the ROM Bank-12 custom-biome auto-skinner (adv_skin_ice_b12) should run.

    Runs on custom CHR0 banks (>= 48 with standard 0x60+ foreground terrain layout) whenever
    the stage contains RLE ASCII terrain cells in `rows` that are not already covered by
    hand-placed foreground `bg_stamps` (e.g. Stages 2..12, including Stage 3 Z1 with spider
    webs, and user-edited RLE stages — while preserving purely hand-stamped stages like Stage 1 Z1).
    """
    from tiles import THEME_BY_ID, get_stamp_def, get_theme_role_bounds

    tinfo = THEME_BY_ID.get(theme_id or "")
    if not tinfo or not tinfo.get("custom") or int(tinfo.get("chr0", 0)) < 48:
        return False
    rb = get_theme_role_bounds(theme_id)
    if not rb or rb[0] <= 0x60:
        return False
    if not rows:
        return False

    fg_covered = set()
    for st in bg_stamps or []:
        sid = st.get("stamp", "")
        sdef = get_stamp_def(sid, theme_id)
        if not sdef:
            continue
        is_custom_el = sid.startswith("el:") or ("role" in sdef)
        if is_custom_el and sdef.get("role") != "decor":
            sx0 = int(st.get("x", 0))
            sy0 = int(st.get("y", 0))
            for dx, dy, tidx in sdef.get("cells") or []:
                if int(tidx) >= 0x60:
                    fg_covered.add((sx0 + int(dx), sy0 + int(dy)))

    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch != "." and (c, r) not in fg_covered:
                return True
    return False


def should_auto_scenery(stage_data: dict, is_override: bool = False) -> bool:
    """Return True iff Bank-12 Pass-3 procedural auto-scenery (trees/pagodas/cabins/mountains) should run."""
    if isinstance(stage_data, dict) and "auto_scenery" in stage_data:
        return bool(stage_data["auto_scenery"])
    return not is_override


def resolve_adventure_render_config(stage_idx: int, zone: int, req_theme_id=None, req_sky_id=None):
    """Resolve canonical (theme_id, chr0_bank, palettes_4, needs_pal_ov) shared by ROM & Level Editor."""
    from tiles import SKY_BY_ID, THEME_BY_ID

    sidx = stage_idx if 0 <= stage_idx < len(STAGE_META) else 0
    meta = STAGE_META[sidx]
    default_theme = get_default_theme(sidx, zone)
    default_sky = meta["sky"]
    theme_id = req_theme_id or default_theme
    sky_id = req_sky_id or default_sky
    tdef = THEME_BY_ID.get(theme_id) or THEME_BY_ID.get(default_theme)
    adv_pals = load_screens_adv_pals()
    base_stage_pals = adv_pals[sidx]

    bank = int(tdef["chr0"]) if tdef else 48
    if sidx >= 3 and theme_id == default_theme:
        if sky_id == default_sky:
            palettes_4 = [list(p) for p in base_stage_pals]
        else:
            sky_hex = SKY_BY_ID.get(sky_id, {"hex": base_stage_pals[0][0]})["hex"]
            palettes_4 = [[sky_hex, p[1], p[2], p[3]] for p in base_stage_pals]
    elif tdef:
        sky_hex = SKY_BY_ID.get(sky_id, {"hex": int(tdef["palettes"][0][0])})["hex"]
        palettes_4 = [[sky_hex, int(p[1]), int(p[2]), int(p[3])] for p in tdef["palettes"]]
    else:
        palettes_4 = [list(p) for p in base_stage_pals]

    needs_pal_ov = (palettes_4 != base_stage_pals)
    return theme_id, bank, palettes_4, needs_pal_ov

STAGE_META = [
    {"stage": 0,  "title": "TENGU SAKURA VALE",  "theme": "japan_simple", "sky": "0x11", "boss": "Daitengu"},
    {"stage": 1,  "title": "ONI BAMBOO HILLS",   "theme": "japan_simple", "sky": "0x11", "boss": "Oni"},
    {"stage": 2,  "title": "TSUCHIGUMO SHRINE",  "theme": "japan_simple", "theme_z1": "japan_simple_spider", "sky": "0x11", "boss": "Tsuchigumo"},
    {"stage": 3,  "title": "DEMON SPIRE",        "theme": "japan_ice_biome",          "sky": "0x02", "boss": "Tamamo-no-Mae"},
    {"stage": 4,  "title": "FROST TEMPLE",       "theme": "japan_ice_biome",          "sky": "0x11", "boss": "Kamaitachi"},
    {"stage": 5,  "title": "SKY SHRINE",         "theme": "japan_ice_biome",          "sky": "0x21", "boss": "Yuki-onna"},
    {"stage": 6,  "title": "TIGER LAIR",         "theme": "japan_hell_biome",         "sky": "0x06", "boss": "Gashadokuro"},
    {"stage": 7,  "title": "CRIMSON KEEP",       "theme": "japan_hell_biome",         "sky": "0x06", "boss": "Yamata-no-Orochi"},
    {"stage": 8,  "title": "IRON PAGODA",        "theme": "japan_hell_biome",         "sky": "0x06", "boss": "Nure-onna"},
    {"stage": 9,  "title": "LOTUS GARDENS",      "theme": "japan_paradise_biome",     "sky": "0x21", "boss": "Ushi-oni"},
    {"stage": 10, "title": "CLOUD PALACE",       "theme": "japan_paradise_biome",     "sky": "0x22", "boss": "Raijin"},
    {"stage": 11, "title": "SKY ASCENT",         "theme": "japan_paradise_biome",     "sky": "0x12", "boss": "Otakemaru"},
]


def get_default_theme(stage_idx: int, zone: int = 1) -> str:
    if not (0 <= stage_idx < len(STAGE_META)):
        return "japan_base_front_element"
    meta = STAGE_META[stage_idx]
    if zone == 1 and meta.get("theme_z1"):
        return meta["theme_z1"]
    return meta["theme"]


def get_default_bg_stamps(stage_idx: int, zone: int = 1):
    """Return built-in ROM backdrop stamps for procedural stages (e.g. Stage 3 Z1 Tsuchigumo spider webs)."""
    if stage_idx == 2 and zone == 1:
        stamps = []
        for wrow, wy in ((0, 1), (1, 8), (2, 14)):
            for wcol, wx in ((0, 202), (1, 209), (2, 216), (3, 223)):
                stamps.append({"stamp": f"el:spider_web_r{wrow}c{wcol}", "x": wx, "y": wy, "pal": 0})
        return stamps
    return []


EN_NAME_TO_ID = {"0": 0, "EN_SLIME": 1, "EN_BAT": 2, "EN_ARCHER": 3, "EN_NINJA": 4, "EN_RAIJIN": 5, "EN_SKEL": 6, "EN_ONI": 7, "EN_SPIDER": 8}
EN_ID_TO_LABEL = {
    1: "Wanyudo / Slime", 2: "Tengu / Bat", 3: "Skeleton Archer",
    4: "Running Ninja", 5: "Ko-Raijin", 6: "Shield Skeleton", 7: "Blue Ice Oni", 8: "Wall Spider",
}
PUP_NAME_TO_ID = {
    "PUP_NONE": 0, "PUP_SHIELD": 1, "PUP_WINGS": 2,
    "PUP_BOMB": 3, "PUP_DRILL": 4, "PUP_BOLT": 5, "PUP_RICOCHET": 6,
    "PUP_HEART": 9, "PUP_CRYSTAL": 10,
}
PUP_ID_TO_LABEL = {
    1: "Shield", 2: "Wings", 3: "Bomb Arrow", 4: "Drill Arrow", 5: "Bolt Arrow",
    6: "Prism Arrow", 9: "Heart", 10: "Dash Crystal",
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
    """Parse packed pool (base_pool + base[] ptrs + base_cnt[]) or legacy 2D name[N][M]."""
    base = name[:-5] if name.endswith("_data") else name
    m_pool = re.search(rf"{re.escape(base)}_pool\[\d+\]\s*=\s*\{{(.*?)\n\}};", txt, re.S)
    if m_pool:
        pool = []
        for inner in re.findall(r"\{\s*([^}]+)\s*\}", m_pool.group(1)):
            pool.append([p.strip() for p in inner.split(",")])
        m_ptrs = re.search(rf"\b{re.escape(base)}\[\d+\]\s*=\s*\{{([^}}]+)\}};", txt, re.S)
        m_cnts = re.search(rf"\b{re.escape(base)}_cnt\[\d+\]\s*=\s*\{{([^}}]+)\}};", txt, re.S)
        assert m_ptrs and m_cnts, f"Packed pointer/count tables for {base} not found"
        offs = [int(x) for x in re.findall(r"\[(\d+)\]", m_ptrs.group(1))]
        cnts = [int(x) for x in re.findall(r"\d+", m_cnts.group(1))]
        assert len(offs) == len(cnts), f"Length mismatch for {base}: {len(offs)} vs {len(cnts)}"
        return [pool[o : o + c] for o, c in zip(offs, cnts)]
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
            "label": {2: "Firebar", 3: "V-Saw", 4: "H-Plat", 5: "V-Plat", 6: "Geyser"}.get(kind, "Saw"),
            "x": int(parts[1]),
            "y": int(parts[2]),
            "vx": int(parts[3]),
            "minx": int(parts[4]),
            "maxx": int(parts[5]),
            "tmr": int(parts[6]),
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
                "theme": get_default_theme(sidx, 0),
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
            "theme": get_default_theme(sidx, 1),
            "sky": meta["sky"],
            "boss": meta["boss"],
            "boss_col": b4_boss[sidx],
            "has_portal": False,
            "has_override": ov,
        })
        idx += 1
    return items


def _default_spawn(rows):
    """Find default P1 spawn (col, row) near col 3 scanning bottom-up."""
    nrows = len(rows)
    spawn_c = 3
    spawn_r = max(1, nrows - 5)
    for r in range(nrows - 1, 2, -1):
        if rows[r][spawn_c] in ("#", "%", "=", "|") and rows[r - 1][spawn_c] == ".":
            spawn_r = max(1, r - 2)
            break
    return [{"player": 1, "x": spawn_c, "y": spawn_r}]


def get_level(sid: str):
    sidx, zone = _parse_stage_id(sid)
    meta = STAGE_META[sidx]
    ov_path = os.path.join(ADV_DIR, f"{sid}.json")
    if os.path.exists(ov_path):
        with open(ov_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["has_override"] = True
        data.setdefault("auto_scenery", False)
        if not data.get("spawns") and isinstance(data.get("rows"), list) and data["rows"]:
            data["spawns"] = _default_spawn(data["rows"])
        else:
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
                hz["label"] = {2: "Firebar", 3: "V-Saw", 4: "H-Plat", 5: "V-Plat", 6: "Geyser"}.get(kind, "Saw")
            hz.setdefault("tmr", 0)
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

    # Find P1 spawn row near col 3 (bottom-up scan matching compile_adventure.py & adv_load.c)
    default_spawns = _default_spawn(rows)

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
        "theme": get_default_theme(sidx, zone),
        "sky": meta["sky"],
        "auto_scenery": True,
        "bg_stamps": get_default_bg_stamps(sidx, zone),
        "rows": rows,
        "spawns": default_spawns,
        "powerups": [],
        "hazards": [],
        "boss_col": boss_col,
        "boss_floor_row": 0,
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
