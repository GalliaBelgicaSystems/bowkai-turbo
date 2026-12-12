#!/usr/bin/env python3
"""Create, list, edit drafts, and delete custom NES 4KB CHR0 tilesets (free banks 48..63).

Usage:
  python3 tools/arena_compiler/tileset_io.py --list
  python3 tools/arena_compiler/tileset_io.py --create <payload.json>
  python3 tools/arena_compiler/tileset_io.py --delete <id>
  python3 tools/arena_compiler/tileset_io.py --list-drafts
  python3 tools/arena_compiler/tileset_io.py --get-draft <id>
  python3 tools/arena_compiler/tileset_io.py --save-draft <payload.json>
  python3 tools/arena_compiler/tileset_io.py --delete-draft <id>
"""

import argparse
import contextlib
import datetime
import importlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiles as tiles_mod
from validate import REPO_ROOT

CHR_PATH = os.path.join(REPO_ROOT, "assets", "tiles.chr")
CUSTOM_TS_JSON = os.path.join(REPO_ROOT, "assets", "custom_tilesets.json")
CUSTOM_TS_DIR = os.path.join(REPO_ROOT, "assets", "custom_tilesets")

BUILTIN_IDS = {"classic", "japan", "lv2_bamboo", "lv3_shrine", "ice", "hell", "wartorn", "sky"}
FREE_BANK_RANGE = list(range(48, 64))  # 16 free 4KB CHR0 banks in 256KB tiles.chr

# Role-tagged 8x8 tile slot pools inside a custom 4KB CHR0 bank (banks 48..63).
# Matches NES ROM collision + slope/ladder physics in crt0.s, adv_bosses_b11.c & arenas.c:
#   solid   : 0x60..0x8F (48 unique tiles -> COL_SOLID)
#   oneway  : 0x90..0x9F (16 unique tiles -> COL_ONEWAY)
#   hazard  : 0xA0..0xAF (16 unique tiles -> COL_SPIKE)
#   slope_l : 0xB0..0xB7 ( 8 unique tiles -> 45-deg rising slope /)
#   slope_r : 0xB8..0xBF ( 8 unique tiles -> 45-deg falling slope \)
#   ladder  : 0xC0..0xC7 ( 8 unique tiles -> climbable ladder)
#   decor   : 0xC8..0xFF + 0x07..0x0F (65 unique tiles -> COL_EMPTY)
ROLE_TILE_POOLS = {
    "solid":   list(range(0x60, 0x90)),
    "oneway":  list(range(0x90, 0xA0)),
    "hazard":  list(range(0xA0, 0xB0)),
    "slope_l": list(range(0xB0, 0xB8)),
    "slope_r": list(range(0xB8, 0xC0)),
    "ladder":  list(range(0xC0, 0xC8)),
    "decor":   list(range(0xC8, 0x100)) + list(range(0x07, 0x10)),
}
ELEMENT_TILE_SLOTS = (
    ROLE_TILE_POOLS["solid"]
    + ROLE_TILE_POOLS["oneway"]
    + ROLE_TILE_POOLS["hazard"]
    + ROLE_TILE_POOLS["slope_l"]
    + ROLE_TILE_POOLS["slope_r"]
    + ROLE_TILE_POOLS["ladder"]
    + ROLE_TILE_POOLS["decor"]
)


def _encode_tile_8x8(grid) -> bytes:
    p0 = bytearray(8)
    p1 = bytearray(8)
    for y in range(8):
        b0 = 0
        b1 = 0
        row = grid[y]
        for x in range(8):
            c = int(row[x]) & 3
            bit = 7 - x
            if c & 1:
                b0 |= 1 << bit
            if c & 2:
                b1 |= 1 << bit
        p0[y] = b0
        p1[y] = b1
    return bytes(p0) + bytes(p1)


def _decode_tile_8x8(bank_buf: bytes, slot: int):
    base = (slot & 255) * 16
    rows = []
    for y in range(8):
        b0 = bank_buf[base + y]
        b1 = bank_buf[base + y + 8]
        row = []
        for x in range(8):
            bit = 7 - x
            row.append(((b0 >> bit) & 1) | (((b1 >> bit) & 1) << 1))
        rows.append(row)
    return rows


def _load_custom_doc() -> dict:
    if not os.path.exists(CUSTOM_TS_JSON):
        return {"version": 1, "tilesets": []}
    with open(CUSTOM_TS_JSON, "r", encoding="utf-8") as f:
        doc = json.load(f)
    doc.setdefault("version", 1)
    doc.setdefault("tilesets", [])
    return doc


def _save_custom_doc(doc: dict) -> None:
    if not doc.get("tilesets"):
        if os.path.exists(CUSTOM_TS_JSON):
            os.remove(CUSTOM_TS_JSON)
        return
    os.makedirs(os.path.dirname(CUSTOM_TS_JSON), exist_ok=True)
    tmp = CUSTOM_TS_JSON + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    os.replace(tmp, CUSTOM_TS_JSON)


def _fmt_theme_list():
    doc = _load_custom_doc()
    used_banks = {int(t["chr0"]) for t in doc.get("tilesets", [])}
    free_banks = [b for b in FREE_BANK_RANGE if b not in used_banks]
    themes = []
    for t in tiles_mod.BG_THEMES:
        themes.append({
            "id": t["id"],
            "name": t["name"],
            "chr0": int(t["chr0"]),
            "defaultSky": t["defaultSky"],
            "hasScenery": bool(t.get("hasScenery", True)),
            "custom": bool(t.get("custom", False)),
            "elements": t.get("elements", []),
            "palettes": [[f"0x{c:02X}" for c in pal] for pal in t["palettes"]],
            "palettesRgb": [
                [
                    f"#{tiles_mod.NES_RGB.get(c, (10, 10, 14))[0]:02x}"
                    f"{tiles_mod.NES_RGB.get(c, (10, 10, 14))[1]:02x}"
                    f"{tiles_mod.NES_RGB.get(c, (10, 10, 14))[2]:02x}"
                    for c in pal
                ]
                for pal in t["palettes"]
            ],
        })
    return {
        "success": True,
        "themes": themes,
        "freeBanks": free_banks,
        "maxElementTiles": len(ELEMENT_TILE_SLOTS),
    }


def _reexport_all():
    import export_editor_assets
    importlib.reload(tiles_mod)
    importlib.reload(export_editor_assets)
    with contextlib.redirect_stdout(sys.stderr):
        export_editor_assets.main()


def _extract_subtile_bytes(pixels, ox: int, oy: int) -> bytes:
    h_px = len(pixels)
    w_px = len(pixels[0]) if h_px else 0
    sub = [
        [int(pixels[oy + y][ox + x]) & 3 if (oy + y < h_px and ox + x < w_px) else 0 for x in range(8)]
        for y in range(8)
    ]
    return _encode_tile_8x8(sub)


def _put_subtile(bank_buf: bytearray, slot: int, pixels, ox: int, oy: int):
    raw = _extract_subtile_bytes(pixels, ox, oy)
    off = (slot & 255) * 16
    bank_buf[off : off + 16] = raw


def _sanitize_slug(s: str, fallback: str = "element") -> str:
    slug = re.sub(r"[^a-z0-9_]+", "_", (s or "").strip().lower()).strip("_")
    return slug[:28] or fallback


def cmd_create(payload_path: str) -> dict:
    with open(payload_path, "r", encoding="utf-8") as f:
        req = json.load(f)

    tid = (req.get("id") or "").strip().lower()
    if not re.match(r"^[a-z][a-z0-9_]{0,23}$", tid):
        raise ValueError(f"Invalid tileset id '{tid}' (use lowercase letters, digits, underscores)")
    if tid in BUILTIN_IDS:
        raise ValueError(f"Cannot overwrite built-in tileset '{tid}'; choose a new ID")

    name = (req.get("name") or tid.replace("_", " ").title()).strip()[:40]
    base_theme_id = req.get("baseTheme") or "japan"
    base_theme = tiles_mod.THEME_BY_ID.get(base_theme_id, tiles_mod.BG_THEMES[0])
    base_bank = int(base_theme["chr0"])

    sky_raw = req.get("sky") or "0x21"
    sky_hex = int(sky_raw, 0) if isinstance(sky_raw, str) else int(sky_raw)
    sky_id = f"0x{sky_hex:02X}"

    raw_pals = req.get("palettes")
    if not isinstance(raw_pals, list) or len(raw_pals) != 4:
        raise ValueError("palettes must be 4 subpalettes of 4 NES colors each")
    palettes = []
    for p in raw_pals:
        if not isinstance(p, list) or len(p) != 4:
            raise ValueError("Each subpalette must contain 4 NES color entries")
        vals = [int(x, 0) if isinstance(x, str) else int(x) for x in p]
        vals[0] = sky_hex  # NES hardware enforces universal BG color 0 across all 4 BG palettes
        palettes.append(vals)

    doc = _load_custom_doc()
    existing = next((t for t in doc["tilesets"] if t["id"] == tid), None)
    if existing:
        target_bank = int(existing["chr0"])
    else:
        used_banks = {int(t["chr0"]) for t in doc["tilesets"]}
        free_banks = [b for b in FREE_BANK_RANGE if b not in used_banks]
        if not free_banks:
            raise ValueError("All 16 spare 4KB CHR banks (48..63) are full! Delete an unused custom tileset first.")
        target_bank = free_banks[0]

    with open(CHR_PATH, "rb") as f:
        chr_buf = bytearray(f.read())

    # Clone base theme 4KB CHR bank so HUD font ($20..$5F) & core terrain defaults stay valid
    bank_buf = bytearray(chr_buf[base_bank * 4096 : (base_bank + 1) * 4096])

    tile_by_id = {t["id"]: t for t in tiles_mod.TILES}
    stamp_by_id = {s["id"]: s for s in tiles_mod.BG_STAMPS}

    assigned_count = 0

    # 1. Backward-compatible explicit assignments
    for item in req.get("assignments") or []:
        target = item.get("target") or ""
        pixels = item.get("pixels")
        if not isinstance(pixels, list) or not pixels:
            continue
        h_px = len(pixels)
        w_px = len(pixels[0])
        tw = max(1, w_px // 8)
        th = max(1, h_px // 8)

        if target.startswith("stamp:"):
            sid = target[len("stamp:"):]
            sdef = stamp_by_id.get(sid)
            if not sdef:
                continue
            for dx, dy, tidx in sdef["cells"]:
                if dx < tw and dy < th:
                    _put_subtile(bank_buf, tidx, pixels, dx * 8, dy * 8)
            assigned_count += 1
        elif target in tile_by_id:
            pt0 = int(tile_by_id[target]["pt0"])
            _put_subtile(bank_buf, pt0, pixels, 0, 0)
            if target == "stone_top" and tw >= 2:
                _put_subtile(bank_buf, 0x19, pixels, 8, 0)
            if target == "stone" and tw >= 2 and th >= 2:
                _put_subtile(bank_buf, 0x1A, pixels, 8, 0)
                _put_subtile(bank_buf, 0x1B, pixels, 0, 8)
                _put_subtile(bank_buf, 0x1C, pixels, 8, 8)
            assigned_count += 1
        elif target.startswith("slot:"):
            base_slot = int(target[5:], 16)
            k = 0
            for ty in range(th):
                for tx in range(tw):
                    _put_subtile(bank_buf, (base_slot + k) & 255, pixels, tx * 8, ty * 8)
                    k += 1
            assigned_count += 1

    # 2. Grouped Custom Elements (arbitrary W x H up to 8x8 tiles each) with role-aware 8x8 deduplication!
    saved_elements = []
    unique_tile_map = {}  # (role, 16-byte raw tile) -> slot index
    role_cursors = {r: 0 for r in ROLE_TILE_POOLS}
    zero_tile = bytes(16)
    used_el_ids = set()

    raw_elements = req.get("elements") or []
    if raw_elements:
        # Clear reusable element tile slots so unused base stamps don't leave junk behind
        for s in ELEMENT_TILE_SLOTS:
            bank_buf[s * 16 : (s + 1) * 16] = zero_tile

    for idx, el in enumerate(raw_elements):
        pixels = el.get("pixels")
        if not isinstance(pixels, list) or not pixels:
            continue
        h_px = len(pixels)
        w_px = len(pixels[0]) if h_px else 0
        tw = max(1, min(8, int(el.get("w") or (w_px // 8) or 1)))
        th = max(1, min(8, int(el.get("h") or (h_px // 8) or 1)))

        base_id = _sanitize_slug(el.get("id") or el.get("name") or f"el_{idx + 1}", f"el_{idx + 1}")
        el_id = base_id
        suffix = 2
        while el_id in used_el_ids:
            el_id = f"{base_id}_{suffix}"
            suffix += 1
        used_el_ids.add(el_id)

        el_name = (el.get("name") or el_id.replace("_", " ").title()).strip()[:36]
        el_pal = int(el.get("pal", 0)) & 3
        el_role = el.get("role") or "decor"
        if el_role not in ROLE_TILE_POOLS:
            el_role = "decor"
        core_target = el.get("coreTarget") or ""

        cells = []
        for ty in range(th):
            for tx in range(tw):
                raw = _extract_subtile_bytes(pixels, tx * 8, ty * 8)
                if raw == zero_tile:
                    continue  # Transparent 8x8 subtile costs 0 CHR slots!
                # For multi-tile 45-degree slopes, assign diagonal cells to slope_l/slope_r and fill cells to decor
                # so players glide smoothly up/down 2x2 or 3x3 ramps without snagging on inner vertical walls!
                cell_role = el_role
                if el_role == "slope_l":
                    diag_y = (th - 1) - (round(tx * (th - 1) / (tw - 1)) if tw > 1 else 0)
                    cell_role = "slope_l" if ty == diag_y else "decor"
                elif el_role == "slope_r":
                    diag_y = round(tx * (th - 1) / (tw - 1)) if tw > 1 else 0
                    cell_role = "slope_r" if ty == diag_y else "decor"
                pool = ROLE_TILE_POOLS[cell_role]
                key = (cell_role, raw)
                slot = unique_tile_map.get(key)
                if slot is None:
                    cur = role_cursors[cell_role]
                    if cur >= len(pool):
                        raise ValueError(
                            f"4KB CHR '{cell_role}' tile pool full ({len(pool)} unique 8x8 tiles max for role '{cell_role}'). "
                            f"Skip or shrink some '{cell_role}' elements before saving (overflowed on '{el_name}')."
                        )
                    slot = pool[cur]
                    role_cursors[cell_role] = cur + 1
                    unique_tile_map[key] = slot
                    bank_buf[slot * 16 : (slot + 1) * 16] = raw
                cells.append([tx, ty, slot])

        # Also optionally populate a core gameplay tile slot (e.g. stone_top, stone, wood, bridge, spike_up)
        if core_target and core_target in tile_by_id:
            pt0 = int(tile_by_id[core_target]["pt0"])
            _put_subtile(bank_buf, pt0, pixels, 0, 0)
            if core_target == "stone_top" and tw >= 2:
                _put_subtile(bank_buf, 0x19, pixels, 8, 0)
            if core_target == "stone" and tw >= 2 and th >= 2:
                _put_subtile(bank_buf, 0x1A, pixels, 8, 0)
                _put_subtile(bank_buf, 0x1B, pixels, 0, 8)
                _put_subtile(bank_buf, 0x1C, pixels, 8, 8)

        if cells:
            saved_elements.append({
                "id": el_id,
                "name": el_name,
                "w": tw,
                "h": th,
                "defaultPal": el_pal,
                "role": el_role,
                "parallax": False,
                "coreTarget": core_target or None,
                "cells": cells,
            })
            assigned_count += 1

    total_unique_used = sum(role_cursors.values())

    # Persist 4KB bank file + patch assets/tiles.chr + update assets/custom_tilesets.json
    os.makedirs(CUSTOM_TS_DIR, exist_ok=True)
    chr_file = os.path.join(CUSTOM_TS_DIR, f"{tid}.chr")
    with open(chr_file, "wb") as f:
        f.write(bank_buf)

    chr_buf[target_bank * 4096 : (target_bank + 1) * 4096] = bank_buf
    tmp_chr = CHR_PATH + ".tmp"
    with open(tmp_chr, "wb") as f:
        f.write(chr_buf)
    os.replace(tmp_chr, CHR_PATH)

    rec = {
        "id": tid,
        "name": name,
        "chr0": target_bank,
        "defaultSky": sky_id,
        "hasScenery": True,
        "palettes": [[f"0x{c:02X}" for c in pal] for pal in palettes],
        "baseTheme": base_theme_id,
        "assignedCount": assigned_count,
        "uniqueTilesUsed": total_unique_used,
        "maxTileSlots": len(ELEMENT_TILE_SLOTS),
        "roleUsage": role_cursors,
        "elements": saved_elements,
    }
    doc["tilesets"] = [t for t in doc["tilesets"] if t["id"] != tid]
    doc["tilesets"].append(rec)
    _save_custom_doc(doc)

    _reexport_all()

    return {
        "success": True,
        "tileset": rec,
        "bank": target_bank,
        "assignedCount": assigned_count,
        "uniqueTilesUsed": total_unique_used,
        "themes": _fmt_theme_list()["themes"],
    }


def _draft_path(did: str) -> str:
    safe = _sanitize_slug(did, "draft")
    return os.path.join(CUSTOM_TS_DIR, f"{safe}.draft.json")


def cmd_list_drafts() -> dict:
    drafts = []
    if os.path.isdir(CUSTOM_TS_DIR):
        for fn in sorted(os.listdir(CUSTOM_TS_DIR)):
            if not fn.endswith(".draft.json"):
                continue
            p = os.path.join(CUSTOM_TS_DIR, fn)
            try:
                with open(p, "r", encoding="utf-8") as f:
                    d = json.load(f)
                items = d.get("items") or []
                drafts.append({
                    "id": d.get("id") or fn[:-11],
                    "name": d.get("name") or fn[:-11],
                    "updatedAt": d.get("updatedAt") or "",
                    "step": d.get("step", 2),
                    "currentIndex": d.get("currentIndex", 0),
                    "totalBoxes": len(items),
                    "keptCount": sum(1 for it in items if it.get("status") == "kept"),
                    "skippedCount": sum(1 for it in items if it.get("status") == "skipped"),
                    "sourceLabel": d.get("sourceLabel") or "",
                })
            except Exception:
                continue
    drafts.sort(key=lambda x: x.get("updatedAt") or "", reverse=True)
    return {"success": True, "drafts": drafts}


def cmd_get_draft(did: str) -> dict:
    p = _draft_path(did)
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8") as f:
            draft = json.load(f)
        return {"success": True, "draft": draft, "fromSavedTileset": False}

    # Fallback: reconstruct an editable draft from an already-saved custom tileset's .chr + elements!
    doc = _load_custom_doc()
    ts = next((t for t in doc.get("tilesets", []) if t["id"] == did), None)
    if not ts:
        raise ValueError(f"Draft or custom tileset '{did}' not found")
    chr_file = os.path.join(CUSTOM_TS_DIR, f"{did}.chr")
    if os.path.exists(chr_file):
        with open(chr_file, "rb") as f:
            bank_buf = f.read()
    else:
        with open(CHR_PATH, "rb") as f:
            full = f.read()
        b = int(ts["chr0"])
        bank_buf = full[b * 4096 : (b + 1) * 4096]

    pals = ts.get("palettes") or [
        ["0x21", "0x07", "0x16", "0x37"],
        ["0x21", "0x0A", "0x19", "0x20"],
        ["0x21", "0x01", "0x11", "0x30"],
        ["0x21", "0x0F", "0x27", "0x30"],
    ]
    items = []
    for idx, el in enumerate(ts.get("elements") or []):
        tw = int(el.get("w", 1))
        th = int(el.get("h", 1))
        pixels = [[0] * (tw * 8) for _ in range(th * 8)]
        for dx, dy, slot in el.get("cells") or []:
            sub = _decode_tile_8x8(bank_buf, int(slot))
            for y in range(8):
                for x in range(8):
                    py, px = dy * 8 + y, dx * 8 + x
                    if py < th * 8 and px < tw * 8:
                        pixels[py][px] = sub[y][x]
        ep = int(el.get("defaultPal", 0)) & 3
        items.append({
            "uid": f"saved_{idx}",
            "name": el.get("name") or el.get("id") or f"Element {idx + 1}",
            "crop": {"x": 0, "y": 0, "w": tw * 8, "h": th * 8},
            "tilesW": tw,
            "tilesH": th,
            "role": el.get("role") or "decor",
            "coreTarget": el.get("coreTarget") or "",
            "status": "kept",
            "localPal": list(pals[ep]),
            "globalPalIdx": ep,
            "useAutoRemap": False,
            "method": "rgb",
            "stripGrid": False,
            "pixels": pixels,
            "edited": True,
        })
    draft = {
        "id": ts["id"],
        "name": ts["name"],
        "baseTheme": ts.get("baseTheme") or "japan",
        "sky": ts.get("defaultSky") or pals[0][0],
        "palettes": pals,
        "step": 3 if items else 1,
        "currentIndex": 0,
        "sourceAssetPath": "",
        "sourceLabel": f"Reopened from saved tileset '{ts['name']}'",
        "items": items,
    }
    return {"success": True, "draft": draft, "fromSavedTileset": True}


def cmd_save_draft(payload_path: str) -> dict:
    with open(payload_path, "r", encoding="utf-8") as f:
        draft = json.load(f)
    did = _sanitize_slug(draft.get("id") or draft.get("name") or "untitled_draft", "untitled_draft")
    draft["id"] = did
    draft["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    os.makedirs(CUSTOM_TS_DIR, exist_ok=True)
    p = _draft_path(did)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(draft, f, separators=(",", ":"))
    os.replace(tmp, p)
    return {
        "success": True,
        "id": did,
        "updatedAt": draft["updatedAt"],
        "drafts": cmd_list_drafts()["drafts"],
    }


def cmd_delete_draft(did: str) -> dict:
    p = _draft_path(did)
    if os.path.exists(p):
        os.remove(p)
    return {"success": True, "deleted": did, "drafts": cmd_list_drafts()["drafts"]}


def cmd_delete(tid: str) -> dict:
    if tid in BUILTIN_IDS:
        raise ValueError(f"Cannot delete built-in tileset '{tid}'")
    doc = _load_custom_doc()
    target = next((t for t in doc["tilesets"] if t["id"] == tid), None)
    if not target:
        raise ValueError(f"Custom tileset '{tid}' not found")
    bank = int(target["chr0"])

    doc["tilesets"] = [t for t in doc["tilesets"] if t["id"] != tid]
    _save_custom_doc(doc)

    chr_file = os.path.join(CUSTOM_TS_DIR, f"{tid}.chr")
    if os.path.exists(chr_file):
        os.remove(chr_file)
    if os.path.isdir(CUSTOM_TS_DIR) and not os.listdir(CUSTOM_TS_DIR):
        os.rmdir(CUSTOM_TS_DIR)

    # Zero out freed 4KB bank in assets/tiles.chr
    if 48 <= bank <= 63 and os.path.exists(CHR_PATH):
        with open(CHR_PATH, "rb") as f:
            chr_buf = bytearray(f.read())
        chr_buf[bank * 4096 : (bank + 1) * 4096] = bytes(4096)
        tmp_chr = CHR_PATH + ".tmp"
        with open(tmp_chr, "wb") as f:
            f.write(chr_buf)
        os.replace(tmp_chr, CHR_PATH)

    # Remove exported public theme dir for deleted custom tileset
    pub_dir = os.path.join(REPO_ROOT, "tools", "level_editor", "public", "themes", tid)
    if os.path.isdir(pub_dir):
        import shutil
        shutil.rmtree(pub_dir, ignore_errors=True)

    _reexport_all()
    return {"success": True, "deleted": tid, "freedBank": bank, "themes": _fmt_theme_list()["themes"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--create", metavar="JSON_PATH")
    ap.add_argument("--delete", metavar="ID")
    ap.add_argument("--list-drafts", action="store_true")
    ap.add_argument("--get-draft", metavar="ID")
    ap.add_argument("--save-draft", metavar="JSON_PATH")
    ap.add_argument("--delete-draft", metavar="ID")
    args = ap.parse_args()

    if args.list:
        print(json.dumps(_fmt_theme_list()))
    elif args.create:
        print(json.dumps(cmd_create(args.create)))
    elif args.delete:
        print(json.dumps(cmd_delete(args.delete)))
    elif args.list_drafts:
        print(json.dumps(cmd_list_drafts()))
    elif args.get_draft:
        print(json.dumps(cmd_get_draft(args.get_draft)))
    elif args.save_draft:
        print(json.dumps(cmd_save_draft(args.save_draft)))
    elif args.delete_draft:
        print(json.dumps(cmd_delete_draft(args.delete_draft)))
    else:
        ap.error("Specify an action flag")


if __name__ == "__main__":
    main()
