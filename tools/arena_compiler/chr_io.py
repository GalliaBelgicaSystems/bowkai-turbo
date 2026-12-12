#!/usr/bin/env python3
"""Read, edit, create, and revert NES 2-bitplane CHR tiles for the Bowkai Turbo Level/Tile Editor.

Usage:
  python3 tools/arena_compiler/chr_io.py --bank <theme_id>
  python3 tools/arena_compiler/chr_io.py --save <payload.json>
  python3 tools/arena_compiler/chr_io.py --revert <theme_id> <slot[,slot2,...]>
"""

import argparse
import contextlib
import json
import os
import re
import sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tiles import BG_THEMES, NES_RGB, SPR_PALETTES, TILES
from validate import REPO_ROOT
import export_editor_assets

CHR_PATH = os.path.join(REPO_ROOT, "assets", "tiles.chr")
OVERRIDES_PATH = os.path.join(REPO_ROOT, "assets", "chr_overrides.json")
CUSTOM_PNG_DIR = os.path.join(REPO_ROOT, "assets", "custom_tiles")

THEME_MAP = {t["id"]: t for t in BG_THEMES}

# Complete catalog of ALL 4KB CHR banks packed in assets/tiles.chr
EXTRA_CHR_BANKS = [
    # Giant BG Boss Tilesets (PT0)
    {
        "id": "gasha_idle",
        "group": "Giant BG Bosses (PT0)",
        "name": "Gashadokuro BG — Idle (Bank 6)",
        "chr0": 6,
        "defaultSky": "0x0F",
        "isSprites": False,
        "palettes": [
            [0x0F, 0x07, 0x16, 0x37],
            [0x0F, 0x00, 0x10, 0x37],
            [0x0F, 0x00, 0x10, 0x30],
            [0x0F, 0x08, 0x27, 0x30],
        ],
    },
    {
        "id": "gasha_roar",
        "group": "Giant BG Bosses (PT0)",
        "name": "Gashadokuro BG — Roar (Bank 7)",
        "chr0": 7,
        "defaultSky": "0x0F",
        "isSprites": False,
        "palettes": [
            [0x0F, 0x07, 0x16, 0x37],
            [0x0F, 0x00, 0x10, 0x37],
            [0x0F, 0x00, 0x10, 0x30],
            [0x0F, 0x08, 0x27, 0x30],
        ],
    },
    {
        "id": "orochi_0",
        "group": "Giant BG Bosses (PT0)",
        "name": "Yamata-no-Orochi BG — Frame 0 (Bank 9)",
        "chr0": 9,
        "defaultSky": "0x0F",
        "isSprites": False,
        "palettes": [
            [0x0F, 0x06, 0x16, 0x27],
            [0x0F, 0x00, 0x16, 0x27],
            [0x0F, 0x1A, 0x16, 0x37],
            [0x0F, 0x08, 0x27, 0x30],
        ],
    },
    {
        "id": "orochi_1",
        "group": "Giant BG Bosses (PT0)",
        "name": "Yamata-no-Orochi BG — Frame 1 (Bank 10)",
        "chr0": 10,
        "defaultSky": "0x0F",
        "isSprites": False,
        "palettes": [
            [0x0F, 0x06, 0x16, 0x27],
            [0x0F, 0x00, 0x16, 0x27],
            [0x0F, 0x1A, 0x16, 0x37],
            [0x0F, 0x08, 0x27, 0x30],
        ],
    },
    # Heroes, Enemies & VFX Sprite Banks (PT1)
    {"id": "sprites",       "group": "Heroes, Enemies & VFX (PT1)", "name": "Bowkai + Daitengu Boss (Bank 1)",               "chr0": 1,  "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "adv_enemies",   "group": "Heroes, Enemies & VFX (PT1)", "name": "Bowkai + Adv Enemies + 5-Arrows (Bank 13)",     "chr0": 13, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "arcade_spr",    "group": "Heroes, Enemies & VFX (PT1)", "name": "Multiplayer / Trials + 5-Arrows (Bank 19)",     "chr0": 19, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "teleport",      "group": "Heroes, Enemies & VFX (PT1)", "name": "Zone Teleportation Beam VFX (Bank 20)",         "chr0": 20, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "hero_samurai",  "group": "Heroes, Enemies & VFX (PT1)", "name": "Playable Hero: Samurai (Bank 21)",              "chr0": 21, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "hero_ninja",    "group": "Heroes, Enemies & VFX (PT1)", "name": "Playable Hero: Ninja (Bank 22)",                "chr0": 22, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "hero_ashigaru", "group": "Heroes, Enemies & VFX (PT1)", "name": "Playable Hero: Ashigaru (Bank 23)",             "chr0": 23, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    # Boss Sprite Banks (PT1)
    {"id": "boss_yuki",       "group": "Boss Sprite Banks (PT1)", "name": "Boss: Yuki-Onna (Bank 2)",            "chr0": 2,  "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "boss_tsuchi",     "group": "Boss Sprite Banks (PT1)", "name": "Boss: Tsuchigumo (Bank 3)",           "chr0": 3,  "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "boss_oni",        "group": "Boss Sprite Banks (PT1)", "name": "Boss: Oni (Bank 4)",                  "chr0": 4,  "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "boss_gasha_spr",  "group": "Boss Sprite Banks (PT1)", "name": "Boss: Gashadokuro Femur (Bank 5)",    "chr0": 5,  "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "boss_tamamo",     "group": "Boss Sprite Banks (PT1)", "name": "Boss: Tamamo-no-Mae 9-Tail (Bank 8)", "chr0": 8,  "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "boss_orochi_spr", "group": "Boss Sprite Banks (PT1)", "name": "Boss: Orochi Attacks (Bank 11)",      "chr0": 11, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "boss_nure",       "group": "Boss Sprite Banks (PT1)", "name": "Boss: Nure-Onna (Bank 12)",           "chr0": 12, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "boss_raijin",     "group": "Boss Sprite Banks (PT1)", "name": "Boss: Raijin (Bank 24)",              "chr0": 24, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "boss_ushioni",    "group": "Boss Sprite Banks (PT1)", "name": "Boss: Ushi-Oni (Bank 25)",            "chr0": 25, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "boss_kamaitachi", "group": "Boss Sprite Banks (PT1)", "name": "Boss: Kamaitachi (Bank 26)",          "chr0": 26, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
    {"id": "boss_otakemaru",  "group": "Boss Sprite Banks (PT1)", "name": "Boss: Otakemaru Final (Bank 27)",     "chr0": 27, "defaultSky": "0x0F", "isSprites": True, "palettes": SPR_PALETTES},
]
EXTRA_BANK_MAP = {b["id"]: b for b in EXTRA_CHR_BANKS}


def list_all_banks() -> list:
    out = []
    for t in BG_THEMES:
        out.append({
            "id": t["id"],
            "name": f"{t['name']} (Bank {t['chr0']})",
            "bank": t["chr0"],
            "group": "World & Level Tilesets (PT0)",
            "isSprites": False,
        })
    for b in EXTRA_CHR_BANKS:
        out.append({
            "id": b["id"],
            "name": b["name"],
            "bank": b["chr0"],
            "group": b["group"],
            "isSprites": b["isSprites"],
        })
    return out


def get_theme_spec(theme_id: str) -> dict:
    if theme_id in THEME_MAP:
        spec = dict(THEME_MAP[theme_id])
        spec["isSprites"] = False
        return spec
    if theme_id in EXTRA_BANK_MAP:
        return dict(EXTRA_BANK_MAP[theme_id])
    raise ValueError(f"Unknown theme/bank '{theme_id}'")


def encode_tile_8x8(grid) -> bytes:
    """Encode 8x8 list of 2-bit palette indices (0..3) into 16 NES CHR bytes."""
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


def decode_tile_str(chr_bytes: bytes, bank: int, slot: int) -> str:
    """Decode one 8x8 CHR tile into a 64-character string of '0'..'3'."""
    base = bank * 4096 + slot * 16
    out = []
    for y in range(8):
        b0 = chr_bytes[base + y]
        b1 = chr_bytes[base + y + 8]
        for x in range(8):
            bit = 7 - x
            c = ((b0 >> bit) & 1) | (((b1 >> bit) & 1) << 1)
            out.append(str(c))
    return "".join(out)


def load_overrides() -> dict:
    if not os.path.exists(OVERRIDES_PATH):
        return {"version": 1, "tiles": {}, "custom": []}
    with open(OVERRIDES_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("version", 1)
    data.setdefault("tiles", {})
    data.setdefault("custom", [])
    return data


def save_overrides(data: dict) -> None:
    if not data.get("tiles") and not data.get("custom"):
        if os.path.exists(OVERRIDES_PATH):
            os.remove(OVERRIDES_PATH)
        return
    os.makedirs(os.path.dirname(OVERRIDES_PATH), exist_ok=True)
    tmp = OVERRIDES_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    os.replace(tmp, OVERRIDES_PATH)


def apply_chr_overrides(chr_buf: bytearray) -> int:
    """Apply all saved tile overrides from assets/chr_overrides.json into a mutable CHR buffer."""
    ov = load_overrides()
    tiles = ov.get("tiles", {})
    applied = 0
    for key, rec in tiles.items():
        try:
            bank_s, slot_s = key.split(":")
            bank = int(bank_s)
            slot = int(slot_s)
            raw = bytes.fromhex(rec["hex"])
            if len(raw) != 16:
                continue
            off = bank * 4096 + slot * 16
            if 0 <= off and off + 16 <= len(chr_buf):
                chr_buf[off : off + 16] = raw
                applied += 1
        except Exception:
            continue
    return applied


def _rgb_hex(nes_byte: int) -> str:
    r, g, b = NES_RGB.get(nes_byte, (10, 10, 14))
    return f"#{r:02x}{g:02x}{b:02x}"


def _find_free_slots(chr_bytes: bytes, bank: int, count: int) -> list:
    """Find `count` empty CHR slots (preferring contiguous runs in $60..$FF, avoiding ASCII $20..$5A & $00..$07)."""
    reserved = set(range(0x00, 0x08)) | set(range(0x20, 0x5B))
    empty = set()
    for s in range(256):
        if s in reserved:
            continue
        off = bank * 4096 + s * 16
        if all(b == 0 for b in chr_bytes[off : off + 16]):
            empty.add(s)
    # 1. Prefer contiguous run in upper slots ($60..$FF) then lower slots
    search_order = list(range(0x60, 256 - count + 1)) + list(range(0x08, max(0x08, 0x60 - count + 1)))
    for start in search_order:
        if all((start + k) in empty for k in range(count)):
            return [start + k for k in range(count)]
    # 2. Fallback: gather any non-contiguous empty slots
    ordered_empty = [s for s in list(range(0x60, 256)) + list(range(0x08, 0x60)) if s in empty]
    if len(ordered_empty) >= count:
        return ordered_empty[:count]
    raise ValueError(f"Only {len(ordered_empty)} free CHR slot(s) available in bank {bank} (need {count})")


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9_]+", "_", name.lower().strip()).strip("_")
    return s[:32] or "tile"


def _save_tile_png(pixels, w_px: int, h_px: int, pal_hexes: list, out_path: str) -> None:
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    im = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
    px = im.load()
    rgbs = [NES_RGB.get(c, (10, 10, 14)) for c in pal_hexes]
    for y in range(h_px):
        for x in range(w_px):
            c = int(pixels[y][x]) & 3
            if c == 0:
                px[x, y] = (0, 0, 0, 0)
            else:
                r, g, b = rgbs[c]
                px[x, y] = (r, g, b, 255)
    im.save(out_path)


def cmd_bank(theme_id: str) -> dict:
    spec = get_theme_spec(theme_id)
    bank = spec["chr0"]
    with open(CHR_PATH, "rb") as f:
        chr_bytes = f.read()

    ov = load_overrides()
    ov_tiles = ov.get("tiles", {})

    tiles = []
    empty_slots = []
    overridden_slots = []
    for s in range(256):
        tstr = decode_tile_str(chr_bytes, bank, s)
        tiles.append(tstr)
        if tstr == "0" * 64:
            empty_slots.append(s)
        if f"{bank}:{s}" in ov_tiles:
            overridden_slots.append(s)

    named_tiles = []
    if not spec["isSprites"]:
        for t in TILES:
            named_tiles.append({
                "char": t["char"],
                "id": t["id"],
                "name": t["name"],
                "slot": t["pt0"],
                "pal": t["pal"],
                "category": t.get("collision", "solid"),
            })

    custom_tiles = [c for c in ov.get("custom", []) if c.get("theme") == theme_id or c.get("bank") == bank]
    palettes_rgb = [[_rgb_hex(c) for c in pal] for pal in spec["palettes"]]
    palettes_nes = [[f"0x{c:02X}" for c in pal] for pal in spec["palettes"]]

    return {
        "success": True,
        "theme": theme_id,
        "themeName": spec["name"],
        "bank": bank,
        "isSprites": spec["isSprites"],
        "palettes": palettes_rgb,
        "palettesNes": palettes_nes,
        "namedTiles": named_tiles,
        "customTiles": custom_tiles,
        "tiles": tiles,
        "overriddenSlots": overridden_slots,
        "emptySlots": empty_slots,
    }


def cmd_save(payload_path: str) -> dict:
    with open(payload_path, "r", encoding="utf-8") as f:
        req = json.load(f)

    theme_id = req.get("theme", "japan")
    spec = get_theme_spec(theme_id)
    bank = spec["chr0"]
    mode = req.get("mode", "overwrite")
    if "tilesW" in req or "tilesH" in req:
        tiles_w = int(req.get("tilesW", 1))
        tiles_h = int(req.get("tilesH", 1))
    else:
        sz = int(req.get("size", 8))
        if sz not in (8, 16):
            raise ValueError(f"Unsupported tile size {sz}; must be 8 or 16")
        tiles_w = sz // 8
        tiles_h = sz // 8
    if not (1 <= tiles_w <= 8 and 1 <= tiles_h <= 8):
        raise ValueError(f"tilesW/tilesH must be 1..8, got {tiles_w}x{tiles_h}")
    w_px = tiles_w * 8
    h_px = tiles_h * 8
    size = w_px if w_px == h_px else max(w_px, h_px)
    pal = int(req.get("pal", 0)) & 3
    pixels = req.get("pixels")
    if not isinstance(pixels, list) or len(pixels) != h_px or any(len(r) != w_px for r in pixels):
        raise ValueError(f"pixels must be a {h_px}x{w_px} grid of values in 0..3")
    name = (req.get("name") or "").strip()

    with open(CHR_PATH, "rb") as f:
        chr_buf = bytearray(f.read())

    # Slice (tiles_h*8) x (tiles_w*8) into row-major 8x8 sub-tiles
    sub_grids = []
    for ty in range(tiles_h):
        for tx in range(tiles_w):
            sub_grids.append(
                [[int(pixels[ty * 8 + y][tx * 8 + x]) & 3 for x in range(8)] for y in range(8)]
            )

    n_slots = len(sub_grids)
    req_slots = req.get("slots")
    if mode == "create" and (not req_slots or req_slots == "auto"):
        slots = _find_free_slots(chr_buf, bank, n_slots)
    else:
        if isinstance(req_slots, list) and len(req_slots) == n_slots:
            slots = [int(s) for s in req_slots]
        else:
            base_slot = int(req.get("slot", 0x10))
            slots = [(base_slot + k) & 255 for k in range(n_slots)]

    for s in slots:
        if not (0 <= s <= 255):
            raise ValueError(f"Invalid CHR slot {s}")

    ov = load_overrides()
    ov_tiles = ov["tiles"]

    for slot, sub in zip(slots, sub_grids):
        raw = encode_tile_8x8(sub)
        off = bank * 4096 + slot * 16
        key = f"{bank}:{slot}"
        orig_hex = ov_tiles[key]["orig_hex"] if key in ov_tiles else bytes(chr_buf[off : off + 16]).hex()
        chr_buf[off : off + 16] = raw
        ov_tiles[key] = {
            "theme": theme_id,
            "bank": bank,
            "slot": slot,
            "pal": pal,
            "name": name or ov_tiles.get(key, {}).get("name") or f"tile_{slot:02x}",
            "hex": raw.hex(),
            "orig_hex": orig_hex,
            "created": mode == "create",
        }

    # Save custom tile entry + clean PNG snapshot
    slug = _slug(name or f"tile_{slots[0]:02x}")
    png_name = f"{theme_id}_{slots[0]:02x}_{slug}.png"
    png_abs = os.path.join(CUSTOM_PNG_DIR, png_name)
    _save_tile_png(pixels, w_px, h_px, spec["palettes"][pal], png_abs)

    if mode == "create":
        ov["custom"] = [c for c in ov["custom"] if not (c.get("bank") == bank and c.get("slots") == slots)]
        ov["custom"].append({
            "id": f"{theme_id}_{slots[0]:02x}_{slug}",
            "name": name or f"Custom ${slots[0]:02X}",
            "theme": theme_id,
            "bank": bank,
            "size": size,
            "tilesW": tiles_w,
            "tilesH": tiles_h,
            "slots": slots,
            "pal": pal,
            "png": os.path.relpath(png_abs, REPO_ROOT),
        })

    # Write CHR atomically, save overrides JSON, and refresh editor PNGs immediately
    tmp_chr = CHR_PATH + ".tmp"
    with open(tmp_chr, "wb") as f:
        f.write(chr_buf)
    os.replace(tmp_chr, CHR_PATH)
    save_overrides(ov)

    # Re-export editor public PNGs so Level Editor reflects changes live
    with contextlib.redirect_stdout(sys.stderr):
        export_editor_assets.main()

    return {
        "success": True,
        "theme": theme_id,
        "bank": bank,
        "mode": mode,
        "size": size,
        "tilesW": tiles_w,
        "tilesH": tiles_h,
        "slots": slots,
        "png": os.path.relpath(png_abs, REPO_ROOT),
    }


def cmd_revert(theme_id: str, slots_csv: str) -> dict:
    spec = get_theme_spec(theme_id)
    bank = spec["chr0"]
    slots = [int(s.strip(), 0) for s in slots_csv.split(",") if s.strip()]
    ov = load_overrides()
    ov_tiles = ov["tiles"]

    with open(CHR_PATH, "rb") as f:
        chr_buf = bytearray(f.read())

    reverted = []
    for slot in slots:
        key = f"{bank}:{slot}"
        if key in ov_tiles:
            orig = bytes.fromhex(ov_tiles[key]["orig_hex"])
            off = bank * 4096 + slot * 16
            if len(orig) == 16 and 0 <= off and off + 16 <= len(chr_buf):
                chr_buf[off : off + 16] = orig
            del ov_tiles[key]
            reverted.append(slot)

    # Remove any custom tile list entries whose slots were reverted
    rev_set = set(reverted)
    ov["custom"] = [
        c for c in ov.get("custom", [])
        if not (c.get("bank") == bank and any(s in rev_set for s in c.get("slots", [])))
    ]

    tmp_chr = CHR_PATH + ".tmp"
    with open(tmp_chr, "wb") as f:
        f.write(chr_buf)
    os.replace(tmp_chr, CHR_PATH)
    save_overrides(ov)
    with contextlib.redirect_stdout(sys.stderr):
        export_editor_assets.main()

    return {"success": True, "theme": theme_id, "bank": bank, "reverted": reverted}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-banks", action="store_true")
    ap.add_argument("--bank", metavar="THEME")
    ap.add_argument("--save", metavar="JSON_PATH")
    ap.add_argument("--revert", nargs=2, metavar=("THEME", "SLOTS_CSV"))
    args = ap.parse_args()

    if args.list_banks:
        print(json.dumps({"success": True, "banks": list_all_banks()}))
    elif args.bank:
        print(json.dumps(cmd_bank(args.bank)))
    elif args.save:
        print(json.dumps(cmd_save(args.save)))
    elif args.revert:
        print(json.dumps(cmd_revert(args.revert[0], args.revert[1])))
    else:
        ap.error("Specify --list-banks, --bank, --save, or --revert")


if __name__ == "__main__":
    main()
