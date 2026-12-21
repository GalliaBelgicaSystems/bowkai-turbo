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

# Dynamic role-ordered 8x8 tile packing inside a custom 4KB CHR0 bank (banks 48..63).
# Preserves HUD/font (0x00..0x0A, 0x10..0x1F, 0x20..0x5A) and packs ALL 170 remaining slots
# dynamically across roles with zero wasted per-role headroom:
#   solid     : 0x60 .. b_solid - 1   (b_solid stored at roleBounds[6] when present)
#   breakable : b_solid .. b_brk - 1  (roleBounds[0] = b_brk = end of solid+breakable)
#   oneway    : b_brk .. b_oneway - 1
#   hazard    : b_oneway .. b_hazard - 1
#   slope_l   : b_hazard .. b_slopel - 1
#   slope_r   : b_slopel .. b_sloper - 1
#   ladder    : b_sloper .. b_ladder - 1
#   decor     : b_ladder .. 0xFF, then 0x0B..0x0F, then 0x5B..0x5F
FG_ROLES = ("solid", "breakable", "oneway", "hazard", "slope_l", "slope_r", "ladder")
ALL_TILE_ROLES = FG_ROLES + ("decor",)
DECOR_EXTRA_SLOTS = list(range(0x0B, 0x10)) + list(range(0x5B, 0x60))
ELEMENT_TILE_SLOTS = list(range(0x60, 0x100)) + DECOR_EXTRA_SLOTS
DEFAULT_ROLE_BOUNDS = [0x90, 0xA0, 0xB0, 0xB8, 0xC0, 0xC8]


def _slot_to_role(slot: int, role_bounds=None) -> str:
    b = role_bounds if (isinstance(role_bounds, list) and len(role_bounds) >= 6) else DEFAULT_ROLE_BOUNDS
    if slot < 0x60:
        return "decor"
    if slot < b[0]:
        if len(b) >= 7 and slot >= b[6]:
            return "breakable"
        return "solid"
    if slot < b[1]:
        return "oneway"
    if slot < b[2]:
        return "hazard"
    if slot < b[3]:
        return "slope_l"
    if slot < b[4]:
        return "slope_r"
    if slot < b[5]:
        return "ladder"
    return "decor"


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
            "roleBounds": t.get("roleBounds"),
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
    return _create_from_dict(req)


def _create_from_dict(req: dict) -> dict:
    """Validate, pack CHR slots by role, and persist a custom tileset payload."""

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
    if not isinstance(raw_pals, list) or len(raw_pals) == 0:
        raise ValueError("palettes must contain 1 to 4 subpalettes of 4 NES colors each")
    if len(raw_pals) > 4:
        raise ValueError(f"NES hardware limit: at most 4 BG subpalettes allowed when saving (got {len(raw_pals)})")
    palettes = []
    for p in raw_pals:
        if not isinstance(p, list) or len(p) != 4:
            raise ValueError("Each subpalette must contain 4 NES color entries")
        vals = [int(x, 0) if isinstance(x, str) else int(x) for x in p]
        vals[0] = sky_hex  # NES hardware enforces universal BG color 0 across all 4 BG palettes
        palettes.append(vals)
    while len(palettes) < 4:
        palettes.append([sky_hex, palettes[0][1], palettes[0][2], palettes[0][3]])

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

    # Preserve existing 4KB CHR bank in-place when updating a saved custom tileset so fixed
    # ROM slots (HUD, drill switches, Kirby turf, slopes, horizon tiles, etc.) are NEVER wiped
    # or reshuffled! Brand-new tilesets clone base_theme and dynamically pack from 0x60.
    in_place_update = bool(existing is not None and not req.get("repack"))
    if in_place_update:
        bank_buf = bytearray(_read_custom_bank(existing))
    else:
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

    # 2. Grouped Custom Elements (arbitrary W x H up to 8x8 tiles each) with 2-pass DYNAMIC role packing!
    #    Every single one of the 174 free 8x8 CHR slots is shared dynamically across all roles.
    saved_elements = []
    zero_tile = bytes(16)
    used_el_ids = set()

    raw_elements = req.get("elements") or []
    if raw_elements and not in_place_update:
        for s in ELEMENT_TILE_SLOTS:
            bank_buf[s * 16 : (s + 1) * 16] = zero_tile

    if in_place_update:
        # ---- SAFE IN-PLACE UPDATE: preserve existing CHR slots, roleBounds & non-element tiles ----
        existing_bounds = list(existing.get("roleBounds") or DEFAULT_ROLE_BOUNDS)
        existing_el_by_id = {e["id"]: e for e in (existing.get("elements") or []) if e.get("id")}
        slot_refcount = {}
        el_referenced_slots = set()
        for ex_el in existing.get("elements") or []:
            for _dx, _dy, _sl in ex_el.get("cells") or []:
                sl_i = int(_sl)
                slot_refcount[sl_i] = slot_refcount.get(sl_i, 0) + 1
                el_referenced_slots.add(sl_i)

        # Index existing non-zero tiles by (role, raw_bytes) -> slot (prefer element-referenced slots)
        raw_to_slot = {}
        for s in sorted(el_referenced_slots):
            raw_s = bytes(bank_buf[s * 16 : (s + 1) * 16])
            if raw_s != zero_tile:
                raw_to_slot.setdefault((_slot_to_role(s, existing_bounds), raw_s), s)
        for s in range(0x60, 0x100):
            raw_s = bytes(bank_buf[s * 16 : (s + 1) * 16])
            if raw_s != zero_tile:
                raw_to_slot.setdefault((_slot_to_role(s, existing_bounds), raw_s), s)

        # Free zero slots available for genuinely new 8x8 tiles (never touch HUD/core 0x00..0x5A!)
        free_alloc_pool = list(range(0x60, 0x100)) + list(range(0x5B, 0x60))
        used_new_slots = set()

        def _alloc_free_slot(want_role: str) -> int:
            for s in free_alloc_pool:
                if s in used_new_slots or s in el_referenced_slots:
                    continue
                if bytes(bank_buf[s * 16 : (s + 1) * 16]) != zero_tile:
                    continue
                if _slot_to_role(s, existing_bounds) == want_role:
                    used_new_slots.add(s)
                    return s
            raise ValueError(
                f"No free empty CHR slot left in '{tid}' for role '{want_role}' without shifting existing slots."
            )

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
            if el_role != "bridge" and el_role not in ALL_TILE_ROLES:
                el_role = "decor"
            cell_roles = el.get("cellRoles")
            core_target = el.get("coreTarget") or ""

            orig_cells_src = el.get("origCells")
            if not isinstance(orig_cells_src, list) and el_id in existing_el_by_id:
                orig_cells_src = existing_el_by_id[el_id].get("cells") or []
            orig_cells_map = {}
            if isinstance(orig_cells_src, list):
                for entry in orig_cells_src:
                    if isinstance(entry, (list, tuple)) and len(entry) >= 3:
                        orig_cells_map[(int(entry[0]), int(entry[1]))] = int(entry[2])

            cells = []
            for ty in range(th):
                for tx in range(tw):
                    raw = _extract_subtile_bytes(pixels, tx * 8, ty * 8)
                    if raw == zero_tile:
                        continue
                    cell_role = None
                    if (
                        isinstance(cell_roles, list)
                        and ty < len(cell_roles)
                        and isinstance(cell_roles[ty], list)
                        and tx < len(cell_roles[ty])
                        and cell_roles[ty][tx] in ALL_TILE_ROLES
                    ):
                        cell_role = cell_roles[ty][tx]
                    if cell_role is None:
                        if el_role == "bridge":
                            cell_role = "oneway" if ty == th - 1 else "decor"
                        elif el_role == "slope_l":
                            diag_y = (th - 1) - (round(tx * (th - 1) / (tw - 1)) if tw > 1 else 0)
                            cell_role = "slope_l" if ty == diag_y else "decor"
                        elif el_role == "slope_r":
                            diag_y = round(tx * (th - 1) / (tw - 1)) if tw > 1 else 0
                            cell_role = "slope_r" if ty == diag_y else "decor"
                        else:
                            cell_role = el_role

                    chosen_slot = None
                    old_s = orig_cells_map.get((tx, ty))
                    if old_s is not None and 0 <= old_s < 256:
                        old_raw = bytes(bank_buf[old_s * 16 : (old_s + 1) * 16])
                        old_role = _slot_to_role(old_s, existing_bounds)
                        if old_raw == raw and old_role == cell_role:
                            chosen_slot = old_s
                        elif old_role == cell_role and slot_refcount.get(old_s, 0) <= 1 and old_s >= 0x60:
                            bank_buf[old_s * 16 : (old_s + 1) * 16] = raw
                            raw_to_slot[(cell_role, raw)] = old_s
                            chosen_slot = old_s

                    if chosen_slot is None:
                        reuse = raw_to_slot.get((cell_role, raw))
                        if reuse is not None:
                            chosen_slot = reuse
                        else:
                            chosen_slot = _alloc_free_slot(cell_role)
                            bank_buf[chosen_slot * 16 : (chosen_slot + 1) * 16] = raw
                            raw_to_slot[(cell_role, raw)] = chosen_slot

                    cells.append([tx, ty, chosen_slot])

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

        role_bounds = existing_bounds
        used_slots_final = {int(c[2]) for e in saved_elements for c in e["cells"]}
        total_unique_used = len(used_slots_final)
        role_cursors = {r: 0 for r in ALL_TILE_ROLES}
        for s in used_slots_final:
            role_cursors[_slot_to_role(s, role_bounds)] += 1
    else:
        # ---- BRAND-NEW TILESET: 2-pass dynamic role packing starting at 0x60 ----
        role_unique_tiles = {r: [] for r in ALL_TILE_ROLES}
        role_tile_to_idx = {r: {} for r in ALL_TILE_ROLES}
        staged_elements = []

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
            if el_role != "bridge" and el_role not in ALL_TILE_ROLES:
                el_role = "decor"
            cell_roles = el.get("cellRoles")
            core_target = el.get("coreTarget") or ""

            staged_cells = []
            for ty in range(th):
                for tx in range(tw):
                    raw = _extract_subtile_bytes(pixels, tx * 8, ty * 8)
                    if raw == zero_tile:
                        continue  # Transparent 8x8 subtile costs 0 CHR slots!
                    cell_role = None
                    if (
                        isinstance(cell_roles, list)
                        and ty < len(cell_roles)
                        and isinstance(cell_roles[ty], list)
                        and tx < len(cell_roles[ty])
                        and cell_roles[ty][tx] in ALL_TILE_ROLES
                    ):
                        cell_role = cell_roles[ty][tx]
                    if cell_role is None:
                        if el_role == "bridge":
                            cell_role = "oneway" if ty == th - 1 else "decor"
                        elif el_role == "slope_l":
                            diag_y = (th - 1) - (round(tx * (th - 1) / (tw - 1)) if tw > 1 else 0)
                            cell_role = "slope_l" if ty == diag_y else "decor"
                        elif el_role == "slope_r":
                            diag_y = round(tx * (th - 1) / (tw - 1)) if tw > 1 else 0
                            cell_role = "slope_r" if ty == diag_y else "decor"
                        else:
                            cell_role = el_role
                    rmap = role_tile_to_idx[cell_role]
                    ridx = rmap.get(raw)
                    if ridx is None:
                        ridx = len(role_unique_tiles[cell_role])
                        rmap[raw] = ridx
                        role_unique_tiles[cell_role].append(raw)
                    staged_cells.append((tx, ty, cell_role, ridx))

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

            if staged_cells:
                staged_elements.append((el_id, el_name, tw, th, el_pal, el_role, core_target, staged_cells))

        # Pass 2: validate total capacity (max 160 FG tiles in 0x60..0xFF, max 174 total across all roles)
        fg_total = sum(len(role_unique_tiles[r]) for r in FG_ROLES)
        total_unique_used = fg_total + len(role_unique_tiles["decor"])
        if fg_total > 160:
            raise ValueError(
                f"Interactive/colliding tiles exceed 0x60..0xFF limit ({fg_total} / 160 unique 8x8 tiles). "
                f"Skip or shrink some solid/oneway/hazard/slope/ladder elements."
            )
        if total_unique_used > len(ELEMENT_TILE_SLOTS):
            breakdown = ", ".join(f"{r}:{len(role_unique_tiles[r])}" for r in ALL_TILE_ROLES if role_unique_tiles[r])
            raise ValueError(
                f"4KB NES CHR bank full: {total_unique_used} / {len(ELEMENT_TILE_SLOTS)} unique 8x8 tiles "
                f"({breakdown}). Skip or shrink a few elements in Step 3 to fit within {len(ELEMENT_TILE_SLOTS)} unique tiles."
            )

        # Assign contiguous dynamic slots in role order starting at 0x60
        role_slot_tables = {r: [] for r in ALL_TILE_ROLES}
        cursor = 0x60
        bounds_by_role = {}
        for r in FG_ROLES:
            for raw in role_unique_tiles[r]:
                slot = cursor
                cursor += 1
                role_slot_tables[r].append(slot)
                bank_buf[slot * 16 : (slot + 1) * 16] = raw
            bounds_by_role[r] = cursor
        role_bounds = [
            bounds_by_role["breakable"],
            bounds_by_role["oneway"],
            bounds_by_role["hazard"],
            bounds_by_role["slope_l"],
            bounds_by_role["slope_r"],
            bounds_by_role["ladder"],
            bounds_by_role["solid"],
        ]

        # Decor fills remaining 0x60..0xFF slots first, then overflows seamlessly into 0x0B..0x0F and 0x5B..0x5F!
        decor_pool = list(range(cursor, 0x100)) + DECOR_EXTRA_SLOTS
        for i, raw in enumerate(role_unique_tiles["decor"]):
            slot = decor_pool[i]
            role_slot_tables["decor"].append(slot)
            bank_buf[slot * 16 : (slot + 1) * 16] = raw

        role_cursors = {r: len(role_unique_tiles[r]) for r in ALL_TILE_ROLES}

        for (el_id, el_name, tw, th, el_pal, el_role, core_target, staged_cells) in staged_elements:
            cells = [[tx, ty, role_slot_tables[crole][ridx]] for (tx, ty, crole, ridx) in staged_cells]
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
        "roleBounds": role_bounds,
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


def _read_custom_bank(ts: dict) -> bytes:
    """Load the 4KB CHR bank bytes for a saved custom tileset."""
    chr_file = os.path.join(CUSTOM_TS_DIR, f"{ts['id']}.chr")
    if os.path.exists(chr_file):
        with open(chr_file, "rb") as f:
            return f.read()
    with open(CHR_PATH, "rb") as f:
        full = f.read()
    b = int(ts["chr0"])
    return full[b * 4096 : (b + 1) * 4096]


def _reconstruct_saved_elements(ts: dict) -> list:
    """Reconstruct editable element dicts with decoded pixel grids from a saved custom tileset."""
    bank_buf = _read_custom_bank(ts)
    pals = ts.get("palettes") or [
        ["0x21", "0x07", "0x16", "0x37"],
        ["0x21", "0x0A", "0x19", "0x20"],
        ["0x21", "0x01", "0x11", "0x30"],
        ["0x21", "0x0F", "0x27", "0x30"],
    ]
    out = []
    for idx, el in enumerate(ts.get("elements") or []):
        tw = int(el.get("w", 1))
        th = int(el.get("h", 1))
        pixels = [[0] * (tw * 8) for _ in range(th * 8)]
        cell_roles = [["decor"] * tw for _ in range(th)]
        for dx, dy, slot in el.get("cells") or []:
            sub = _decode_tile_8x8(bank_buf, int(slot))
            if 0 <= dy < th and 0 <= dx < tw:
                cell_roles[dy][dx] = _slot_to_role(int(slot), ts.get("roleBounds"))
            for y in range(8):
                for x in range(8):
                    py, px = dy * 8 + y, dx * 8 + x
                    if py < th * 8 and px < tw * 8:
                        pixels[py][px] = sub[y][x]
        ep = int(el.get("defaultPal", 0)) & 3
        out.append({
            "id": el.get("id") or _sanitize_slug(el.get("name") or f"el_{idx + 1}", f"el_{idx + 1}"),
            "name": el.get("name") or el.get("id") or f"Element {idx + 1}",
            "w": tw,
            "h": th,
            "pal": ep,
            "localPal": list(pals[ep]),
            "role": el.get("role") or "decor",
            "cellRoles": cell_roles,
            "origCells": [list(c) for c in (el.get("cells") or [])],
            "coreTarget": el.get("coreTarget") or "",
            "pixels": pixels,
        })
    return out


def cmd_get_draft(did: str) -> dict:
    p = _draft_path(did)
    doc = _load_custom_doc()
    ts = next((t for t in doc.get("tilesets", []) if t["id"] == did), None)
    use_draft = os.path.exists(p)
    if use_draft and ts is not None:
        # Never load a stale draft over a newer saved custom tileset or CHR bank!
        draft_mt = os.path.getmtime(p)
        chr_p = os.path.join(CUSTOM_TS_DIR, f"{did}.chr")
        saved_mt = max(
            os.path.getmtime(CUSTOM_TS_JSON) if os.path.exists(CUSTOM_TS_JSON) else 0.0,
            os.path.getmtime(chr_p) if os.path.exists(chr_p) else 0.0,
        )
        if saved_mt > draft_mt + 1.0:
            use_draft = False
    if use_draft:
        with open(p, "r", encoding="utf-8") as f:
            draft = json.load(f)
        return {"success": True, "draft": draft, "fromSavedTileset": False}

    # Fallback: reconstruct an editable draft from an already-saved custom tileset's .chr + elements!
    if not ts:
        raise ValueError(f"Draft or custom tileset '{did}' not found")

    pals = ts.get("palettes") or [
        ["0x21", "0x07", "0x16", "0x37"],
        ["0x21", "0x0A", "0x19", "0x20"],
        ["0x21", "0x01", "0x11", "0x30"],
        ["0x21", "0x0F", "0x27", "0x30"],
    ]
    items = []
    for idx, el in enumerate(_reconstruct_saved_elements(ts)):
        tw, th, ep = el["w"], el["h"], el["pal"]
        items.append({
            "uid": f"saved_{idx}",
            "origId": el["id"],
            "origCells": el["origCells"],
            "name": el["name"],
            "crop": {"x": 0, "y": 0, "w": tw * 8, "h": th * 8},
            "tilesW": tw,
            "tilesH": th,
            "role": el["role"],
            "cellRoles": el["cellRoles"],
            "coreTarget": el["coreTarget"],
            "status": "kept",
            "localPal": list(pals[ep]),
            "globalPalIdx": ep,
            "useAutoRemap": False,
            "method": "rgb",
            "stripGrid": False,
            "pixels": el["pixels"],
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


def _parse_nes_hex(val) -> int:
    return (int(val, 0) if isinstance(val, str) else int(val)) & 0x3F


def _rgb_dist_sq(a: tuple, b: tuple) -> int:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def _remap_pixels_to_pal(pixels: list, src_pal: list, dst_pal: list) -> list:
    """Remap 2-bit pixel indices (1..3) from src_pal NES colors to nearest slots in dst_pal."""
    src_ints = [_parse_nes_hex(c) for c in src_pal[:4]]
    dst_ints = [_parse_nes_hex(c) for c in dst_pal[:4]]
    if src_ints[1:4] == dst_ints[1:4]:
        return pixels
    lut = [0, 1, 2, 3]
    for i in (1, 2, 3):
        s_rgb = tiles_mod.NES_RGB.get(src_ints[i], (128, 128, 128))
        best_j = i
        best_d = 10**12
        for j in (1, 2, 3):
            d_rgb = tiles_mod.NES_RGB.get(dst_ints[j], (128, 128, 128))
            d = _rgb_dist_sq(s_rgb, d_rgb)
            if d < best_d:
                best_d = d
                best_j = j
        lut[i] = best_j
    return [[lut[v & 3] for v in row] for row in pixels]


def _pick_best_target_pal(src_pal: list, pixels: list, dst_pals: list) -> int:
    """Pick the subpalette (0..3) in dst_pals whose colors best match src_pal across used pixels."""
    counts = [0, 0, 0, 0]
    for row in pixels:
        for v in row:
            counts[v & 3] += 1
    src_ints = [_parse_nes_hex(c) for c in src_pal[:4]]
    best_p, best_err = 0, 10**15
    for p_idx, dpal in enumerate(dst_pals[:4]):
        dst_ints = [_parse_nes_hex(c) for c in dpal[:4]]
        err = 0
        for i in (1, 2, 3):
            if counts[i] == 0:
                continue
            s_rgb = tiles_mod.NES_RGB.get(src_ints[i], (128, 128, 128))
            min_d = min(
                _rgb_dist_sq(s_rgb, tiles_mod.NES_RGB.get(dst_ints[j], (128, 128, 128)))
                for j in (1, 2, 3)
            )
            err += counts[i] * min_d
        if err < best_err:
            best_err = err
            best_p = p_idx
    return best_p


def _sync_transfer_draft(tid: str, add_els: list, remove_ids: set, target_pals: list) -> None:
    """Keep an existing saved draft JSON consistent when elements move between tilesets."""
    dp = _draft_path(tid)
    if not os.path.exists(dp):
        return
    with open(dp, "r", encoding="utf-8") as f:
        draft = json.load(f)
    items = draft.get("items") or []
    if remove_ids:
        items = [
            it for it in items
            if _sanitize_slug(it.get("name") or it.get("uid") or "", "") not in remove_ids
            and (it.get("name") or "").lower() not in remove_ids
        ]
    for idx, el in enumerate(add_els):
        tw, th, ep = int(el["w"]), int(el["h"]), int(el["pal"]) & 3
        pal_hex = target_pals[ep] if ep < len(target_pals) else target_pals[0]
        items.append({
            "uid": f"xfer_{int(datetime.datetime.now().timestamp())}_{idx}",
            "name": el["name"],
            "crop": {"x": 0, "y": 0, "w": tw * 8, "h": th * 8},
            "tilesW": tw,
            "tilesH": th,
            "role": el.get("role") or "decor",
            "cellRoles": el.get("cellRoles"),
            "coreTarget": el.get("coreTarget") or "",
            "status": "kept",
            "localPal": list(pal_hex),
            "globalPalIdx": ep,
            "useAutoRemap": False,
            "method": "rgb",
            "stripGrid": False,
            "pixels": el["pixels"],
            "edited": True,
        })
    draft["items"] = items
    draft["currentIndex"] = min(int(draft.get("currentIndex") or 0), max(0, len(items) - 1))
    tmp = dp + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(draft, f, separators=(",", ":"))
    os.replace(tmp, dp)


def cmd_transfer_element(payload_path: str) -> dict:
    """Move or copy one or more individual tiles or tile groups into another custom tileset."""
    with open(payload_path, "r", encoding="utf-8") as f:
        req = json.load(f)

    target_tid = (req.get("targetTilesetId") or "").strip().lower()
    source_tid = (req.get("sourceTilesetId") or "").strip().lower() or None
    mode = "copy" if req.get("mode") == "copy" else "move"
    remap_pal = req.get("remapPalette", True)

    if not target_tid:
        raise ValueError("targetTilesetId is required")
    if source_tid and target_tid == source_tid:
        raise ValueError("Source and destination tilesets must be different")

    doc = _load_custom_doc()
    target_ts = next((t for t in doc.get("tilesets", []) if t["id"] == target_tid), None)
    if not target_ts:
        raise ValueError(f"Destination custom tileset '{target_tid}' not found")

    source_ts = None
    source_elements = []
    if source_tid:
        source_ts = next((t for t in doc.get("tilesets", []) if t["id"] == source_tid), None)
        if not source_ts:
            raise ValueError(f"Source custom tileset '{source_tid}' not found")
        source_elements = _reconstruct_saved_elements(source_ts)

    src_ids_raw = list(req.get("sourceElementIds") or [])
    if req.get("sourceElementId"):
        src_ids_raw.append(req["sourceElementId"])
    src_id_set = {str(x).strip().lower() for x in src_ids_raw if str(x).strip()}

    provided_els = list(req.get("elements") or [])
    if req.get("element"):
        provided_els.append(req["element"])

    if not provided_els and src_id_set and source_elements:
        by_id = {e["id"].lower(): e for e in source_elements}
        by_name = {e["name"].lower(): e for e in source_elements}
        for sid in src_ids_raw:
            k = str(sid).strip().lower()
            found = by_id.get(k) or by_name.get(k)
            if not found:
                raise ValueError(f"Element '{sid}' not found in tileset '{source_tid}'")
            provided_els.append(found)

    if not provided_els:
        raise ValueError("No element(s) specified to transfer")

    # Validate before mutating either tileset that moving will not leave source empty
    remaining_source = []
    if source_ts and mode == "move":
        remaining_source = [
            e for e in source_elements
            if e["id"].lower() not in src_id_set and e["name"].lower() not in src_id_set
        ]
        if not remaining_source:
            raise ValueError(
                f"Cannot move the last remaining element from '{source_tid}' (delete the tileset instead)"
            )

    target_elements = _reconstruct_saved_elements(target_ts)
    target_pals = target_ts.get("palettes") or [
        ["0x21", "0x07", "0x16", "0x37"],
        ["0x21", "0x0A", "0x19", "0x20"],
        ["0x21", "0x01", "0x11", "0x30"],
        ["0x21", "0x0F", "0x27", "0x30"],
    ]
    used_ids = {e["id"].lower() for e in target_elements}
    added_els = []
    for i, raw in enumerate(provided_els):
        pixels = raw.get("pixels")
        if not isinstance(pixels, list) or not pixels:
            continue
        base_name = (raw.get("name") or raw.get("id") or f"element_{i + 1}").strip()[:36]
        base_id = _sanitize_slug(raw.get("id") or base_name, f"el_{i + 1}")
        new_id = base_id
        new_name = base_name
        suffix = 2
        while new_id.lower() in used_ids:
            new_id = f"{base_id}_{suffix}"
            new_name = f"{base_name[:30]} {suffix}"
            suffix += 1
        used_ids.add(new_id.lower())

        src_pal = raw.get("localPal")
        if not isinstance(src_pal, list) or len(src_pal) != 4:
            sp_idx = int(raw.get("pal", 0)) & 3
            src_pal = (
                source_ts["palettes"][sp_idx]
                if (source_ts and isinstance(source_ts.get("palettes"), list) and sp_idx < len(source_ts["palettes"]))
                else target_pals[sp_idx]
            )

        req_pal = raw.get("targetPal", raw.get("pal"))
        if req_pal == "auto" or req_pal is None:
            dst_pal_idx = _pick_best_target_pal(src_pal, pixels, target_pals)
        else:
            dst_pal_idx = int(req_pal) & 3

        final_pixels = (
            _remap_pixels_to_pal(pixels, src_pal, target_pals[dst_pal_idx])
            if remap_pal
            else pixels
        )
        added_els.append({
            "id": new_id,
            "name": new_name,
            "w": int(raw.get("w") or max(1, len(pixels[0]) // 8)),
            "h": int(raw.get("h") or max(1, len(pixels) // 8)),
            "pal": dst_pal_idx,
            "role": raw.get("role") or "decor",
            "cellRoles": raw.get("cellRoles"),
            "coreTarget": raw.get("coreTarget") or "",
            "pixels": final_pixels,
        })

    if not added_els:
        raise ValueError("Selected element(s) contain no valid pixel data")

    target_res = _create_from_dict({
        "id": target_tid,
        "name": target_ts["name"],
        "baseTheme": target_ts.get("baseTheme") or "japan",
        "sky": target_ts.get("defaultSky") or target_pals[0][0],
        "palettes": target_pals,
        "elements": target_elements + added_els,
    })
    _sync_transfer_draft(target_tid, added_els, set(), target_pals)

    source_res = None
    if source_ts and mode == "move":
        src_pals = source_ts.get("palettes") or target_pals
        source_res = _create_from_dict({
            "id": source_tid,
            "name": source_ts["name"],
            "baseTheme": source_ts.get("baseTheme") or "japan",
            "sky": source_ts.get("defaultSky") or src_pals[0][0],
            "palettes": src_pals,
            "elements": remaining_source,
        })
        _sync_transfer_draft(source_tid, [], src_id_set, src_pals)

    return {
        "success": True,
        "targetTilesetId": target_tid,
        "sourceTilesetId": source_tid,
        "mode": mode,
        "movedIds": [e["id"] for e in added_els],
        "targetTileset": target_res["tileset"],
        "sourceTileset": source_res["tileset"] if source_res else None,
        "themes": _fmt_theme_list()["themes"],
    }


def cmd_set_element_pal(payload_path: str) -> dict:
    """Update a saved custom element's default global subpalette (0..3) and refresh previews."""
    with open(payload_path, "r", encoding="utf-8") as f:
        req = json.load(f)
    tid = (req.get("tilesetId") or "").strip().lower()
    el_id = (req.get("elementId") or "").strip().lower()
    pal_idx = int(req.get("pal", 0)) & 3
    doc = _load_custom_doc()
    ts = next((t for t in doc.get("tilesets", []) if t["id"] == tid), None)
    if not ts:
        raise ValueError(f"Custom tileset '{tid}' not found")
    elements = _reconstruct_saved_elements(ts)
    matched = False
    for el in elements:
        if el["id"].lower() == el_id or el["name"].lower() == el_id:
            el["pal"] = pal_idx
            matched = True
            break
    if not matched:
        raise ValueError(f"Element '{el_id}' not found in tileset '{tid}'")
    pals = ts.get("palettes") or [
        ["0x21", "0x07", "0x16", "0x37"],
        ["0x21", "0x0A", "0x19", "0x20"],
        ["0x21", "0x01", "0x11", "0x30"],
        ["0x21", "0x0F", "0x27", "0x30"],
    ]
    _create_from_dict({
        "id": tid,
        "name": ts["name"],
        "baseTheme": ts.get("baseTheme") or "japan",
        "sky": ts.get("defaultSky") or pals[0][0],
        "palettes": pals,
        "elements": elements,
    })
    _sync_transfer_draft(tid, [], set(), pals)
    dp = _draft_path(tid)
    if os.path.exists(dp):
        with open(dp, "r", encoding="utf-8") as f:
            draft = json.load(f)
        for it in draft.get("items") or []:
            nm = (it.get("name") or "").lower()
            if _sanitize_slug(nm, "") == el_id or nm == el_id:
                it["globalPalIdx"] = pal_idx
                it["localPal"] = list(pals[pal_idx])
                it["pinnedGlobalPal"] = True
                it["useAutoRemap"] = False
        tmp = dp + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(draft, f, separators=(",", ":"))
        os.replace(tmp, dp)
    return {"success": True, "tilesetId": tid, "elementId": el_id, "pal": pal_idx, "themes": _fmt_theme_list()["themes"]}


def cmd_copy_palettes(payload_path: str) -> dict:
    """Copy all palettes (or one specific subpalette slot) from a built-in/custom tileset into a saved custom tileset."""
    with open(payload_path, "r", encoding="utf-8") as f:
        req = json.load(f)
    src_tid = (req.get("sourceTilesetId") or "").strip().lower()
    dst_tid = (req.get("targetTilesetId") or "").strip().lower()
    if not src_tid or not dst_tid:
        raise ValueError("sourceTilesetId and targetTilesetId are required")
    if src_tid == dst_tid:
        raise ValueError("Source and destination tilesets must be different")

    doc = _load_custom_doc()
    dst_ts = next((t for t in doc.get("tilesets", []) if t["id"] == dst_tid), None)
    if not dst_ts:
        raise ValueError(f"Destination custom tileset '{dst_tid}' not found")

    src_theme = tiles_mod.THEME_BY_ID.get(src_tid)
    if not src_theme:
        src_ts = next((t for t in doc.get("tilesets", []) if t["id"] == src_tid), None)
        if not src_ts:
            raise ValueError(f"Source tileset '{src_tid}' not found")
        src_pals = [[_parse_nes_hex(c) for c in p] for p in src_ts["palettes"]]
        src_sky = _parse_nes_hex(src_ts.get("defaultSky") or src_pals[0][0])
    else:
        src_pals = [list(p) for p in src_theme["palettes"]]
        src_sky = _parse_nes_hex(src_theme.get("defaultSky") or src_pals[0][0])

    dst_pals = [[_parse_nes_hex(c) for c in p] for p in dst_ts["palettes"]]
    dst_sky = _parse_nes_hex(dst_ts.get("defaultSky") or dst_pals[0][0])

    src_slot = req.get("sourcePalIdx")
    dst_slot = req.get("targetPalIdx")
    copy_sky = bool(req.get("copySky", False))

    if copy_sky:
        dst_sky = src_sky
    if src_slot is not None and dst_slot is not None:
        si = int(src_slot) & 3
        di = int(dst_slot) & 3
        dst_pals[di] = [dst_sky, src_pals[si][1], src_pals[si][2], src_pals[si][3]]
    else:
        dst_pals = [[dst_sky, p[1], p[2], p[3]] for p in src_pals[:4]]

    elements = _reconstruct_saved_elements(dst_ts)
    _create_from_dict({
        "id": dst_tid,
        "name": dst_ts["name"],
        "baseTheme": dst_ts.get("baseTheme") or "japan",
        "sky": f"0x{dst_sky:02X}",
        "palettes": [[f"0x{c:02X}" for c in p] for p in dst_pals],
        "elements": elements,
    })

    dp = _draft_path(dst_tid)
    if os.path.exists(dp):
        with open(dp, "r", encoding="utf-8") as f:
            draft = json.load(f)
        hex_pals = [[f"0x{c:02X}" for c in p] for p in dst_pals]
        draft["sky"] = f"0x{dst_sky:02X}"
        if isinstance(draft.get("palettes"), list) and len(draft["palettes"]) > 4:
            # Preserve any extra >P3 visualization scratch palettes while replacing P0..P3
            draft["palettes"] = hex_pals + [
                [draft["sky"], p[1], p[2], p[3]] for p in draft["palettes"][4:]
            ]
        else:
            draft["palettes"] = hex_pals
        tmp = dp + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(draft, f, separators=(",", ":"))
        os.replace(tmp, dp)

    return {"success": True, "targetTilesetId": dst_tid, "themes": _fmt_theme_list()["themes"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--create", metavar="JSON_PATH")
    ap.add_argument("--transfer-element", metavar="JSON_PATH")
    ap.add_argument("--set-element-pal", metavar="JSON_PATH")
    ap.add_argument("--copy-palettes", metavar="JSON_PATH")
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
    elif args.transfer_element:
        print(json.dumps(cmd_transfer_element(args.transfer_element)))
    elif args.set_element_pal:
        print(json.dumps(cmd_set_element_pal(args.set_element_pal)))
    elif args.copy_palettes:
        print(json.dumps(cmd_copy_palettes(args.copy_palettes)))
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
