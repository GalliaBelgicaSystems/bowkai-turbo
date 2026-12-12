#!/usr/bin/env python3
"""Create, list, and delete custom NES 4KB CHR0 tilesets (allocated in free banks 48..63).

Usage:
  python3 tools/arena_compiler/tileset_io.py --list
  python3 tools/arena_compiler/tileset_io.py --create <payload.json>
  python3 tools/arena_compiler/tileset_io.py --delete <id>
"""

import argparse
import contextlib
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
            "palettes": [[f"0x{c:02X}" for c in pal] for pal in t["palettes"]],
            "palettesRgb": [
                [f"#{tiles_mod.NES_RGB.get(c, (10, 10, 14))[0]:02x}{tiles_mod.NES_RGB.get(c, (10, 10, 14))[1]:02x}{tiles_mod.NES_RGB.get(c, (10, 10, 14))[2]:02x}" for c in pal]
                for pal in t["palettes"]
            ],
        })
    return {
        "success": True,
        "themes": themes,
        "freeBanks": free_banks,
    }


def _reexport_all():
    import export_editor_assets
    importlib.reload(tiles_mod)
    importlib.reload(export_editor_assets)
    with contextlib.redirect_stdout(sys.stderr):
        export_editor_assets.main()


def _put_subtile(bank_buf: bytearray, slot: int, pixels, ox: int, oy: int):
    h_px = len(pixels)
    w_px = len(pixels[0]) if h_px else 0
    sub = [
        [int(pixels[oy + y][ox + x]) & 3 if (oy + y < h_px and ox + x < w_px) else 0 for x in range(8)]
        for y in range(8)
    ]
    raw = _encode_tile_8x8(sub)
    off = (slot & 255) * 16
    bank_buf[off : off + 16] = raw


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

    # Clone base theme 4KB CHR bank so HUD font ($20..$5A) & unassigned slots stay valid
    bank_buf = bytearray(chr_buf[base_bank * 4096 : (base_bank + 1) * 4096])

    tile_by_id = {t["id"]: t for t in tiles_mod.TILES}
    stamp_by_id = {s["id"]: s for s in tiles_mod.BG_STAMPS}

    assigned_count = 0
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
            # If user supplied a 16x16 (2x2) metatile for stone_top/stone, populate adjacent metatile slots too!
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
        "themes": _fmt_theme_list()["themes"],
    }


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
    args = ap.parse_args()

    if args.list:
        print(json.dumps(_fmt_theme_list()))
    elif args.create:
        print(json.dumps(cmd_create(args.create)))
    elif args.delete:
        print(json.dumps(cmd_delete(args.delete)))
    else:
        ap.error("Specify --list, --create, or --delete")


if __name__ == "__main__":
    main()
