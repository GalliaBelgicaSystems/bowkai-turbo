#!/usr/bin/env python3
"""Export pixel-exact NES CHR-ROM tile, sprite, biome theme, and scenic stamp PNGs for the web level editor."""

import json
import os
import re
import sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tiles import BG_PALETTES, BG_STAMPS, BG_THEMES, NES_RGB, SKY_PRESETS, SPR_PALETTES, TILES
from validate import REPO_ROOT
import rom_render

CHR_PATH = os.path.join(REPO_ROOT, "assets", "tiles.chr")
OUT_PUBLIC = os.path.join(REPO_ROOT, "tools", "level_editor", "public")
OUT_TILES = os.path.join(OUT_PUBLIC, "tiles")
OUT_SPRITES = os.path.join(OUT_PUBLIC, "sprites")
OUT_THEMES = os.path.join(OUT_PUBLIC, "themes")


def decode_tile_8x8(chr_data, bank, tile_idx):
    """Return 8x8 list of 2-bit palette indices (0..3) from 128KB CHR-ROM."""
    base = bank * 4096 + tile_idx * 16
    rows = []
    for y in range(8):
        b0 = chr_data[base + y]
        b1 = chr_data[base + y + 8]
        row = []
        for x in range(8):
            bit = 7 - x
            c = ((b0 >> bit) & 1) | (((b1 >> bit) & 1) << 1)
            row.append(c)
        rows.append(row)
    return rows


def render_bg_tile(chr_data, bank, tile_idx, pal_hexes, transparent_bg=False):
    pal = [NES_RGB[c] for c in pal_hexes]
    grid = decode_tile_8x8(chr_data, bank, tile_idx)
    im = Image.new("RGBA", (8, 8))
    px = im.load()
    for y in range(8):
        for x in range(8):
            c = grid[y][x]
            if transparent_bg and c == 0:
                px[x, y] = (0, 0, 0, 0)
            else:
                r, g, b = pal[c]
                px[x, y] = (r, g, b, 255)
    return im


def load_fuji_maps():
    """Parse per-theme 22x10 giant Mt. Fuji tile maps from src/fuji_map.h."""
    hdr = os.path.join(REPO_ROOT, "src", "fuji_map.h")
    with open(hdr, "r", encoding="utf-8") as f:
        txt = f.read()
    vals = [int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]{2}", txt)]
    # 4 themes x 10 rows x 22 cols = 880 entries
    assert len(vals) == 4 * 10 * 22, f"Expected 880 entries in fuji_map.h, got {len(vals)}"
    maps = {}
    for ti, key in enumerate(("japan", "ice", "hell", "sky")):
        base = ti * 220
        cells = []
        for r in range(10):
            for c in range(22):
                v = vals[base + r * 22 + c]
                if v:
                    cells.append([c, r, v])
        maps[key] = cells
    maps["wartorn"] = maps["hell"]
    maps["lv2_bamboo"] = maps["japan"]
    maps["lv3_shrine"] = maps["japan"]
    return maps


def render_stamp_png(chr_data, bank, stamp_def, pal_hexes, cells_override=None):
    """Render a multi-tile scenic stamp with transparent sky (index 0 -> alpha 0)."""
    pal = [NES_RGB[c] for c in pal_hexes]
    w, h = stamp_def["w"] * 8, stamp_def["h"] * 8
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = im.load()
    cells = cells_override if cells_override is not None else stamp_def["cells"]
    for dx, dy, tile_idx in cells:
        grid = decode_tile_8x8(chr_data, bank, tile_idx)
        ox, oy = dx * 8, dy * 8
        for y in range(8):
            for x in range(8):
                c = grid[y][x]
                if c != 0:
                    r, g, b = pal[c]
                    px[ox + x, oy + y] = (r, g, b, 255)
    return im


def render_sprite_8x8(chr_data, tile_idx, pal_idx):
    pal = [NES_RGB[c] for c in SPR_PALETTES[pal_idx]]
    grid = decode_tile_8x8(chr_data, 1, tile_idx)
    im = Image.new("RGBA", (8, 8))
    px = im.load()
    for y in range(8):
        for x in range(8):
            c = grid[y][x]
            if c == 0:
                px[x, y] = (0, 0, 0, 0)
            else:
                r, g, b = pal[c]
                px[x, y] = (r, g, b, 255)
    return im


def render_archer_16x16(chr_data, pal_idx, facing_left=False):
    pal = [NES_RGB[c] for c in SPR_PALETTES[pal_idx]]
    im = Image.new("RGBA", (16, 16))
    px = im.load()
    for q in range(4):
        qx = (q & 1) * 8
        qy = (q >> 1) * 8
        grid = decode_tile_8x8(chr_data, 1, q)
        for y in range(8):
            for x in range(8):
                c = grid[y][x]
                if c != 0:
                    r, g, b = pal[c]
                    px[qx + x, qy + y] = (r, g, b, 255)
    if facing_left:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im


def render_spring_16x16(kind: str):
    """Render crisp 16x16 Sonic OAM spring icon (SPR_PAL 0: black, crimson, cream) for Level Editor palette."""
    tools_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from spring_tiles import get_spring_grids
    up_g, right_g, left_g = get_spring_grids()
    grid = up_g if kind == "spring" else (right_g if kind == "spring_r" else left_g)
    pal = [None, NES_RGB[0x0F], NES_RGB[0x16], NES_RGB[0x37]]
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    px = im.load()
    for y in range(16):
        for x in range(16):
            v = grid[y][x]
            if v:
                r, g, b = pal[v]
                px[x, y] = (r, g, b, 255)
    return im


def main():
    with open(CHR_PATH, "rb") as f:
        chr_data = f.read()
    assert len(chr_data) >= 131072, f"Expected 131072 bytes in {CHR_PATH}, got {len(chr_data)}"

    os.makedirs(OUT_TILES, exist_ok=True)
    os.makedirs(OUT_SPRITES, exist_ok=True)
    os.makedirs(OUT_THEMES, exist_ok=True)

    spring_ids = {"spring", "spring_r", "spring_l"}
    spring_imgs = {sid: render_spring_16x16(sid) for sid in spring_ids}

    # Classic PT0 bank 0 tiles (opaque fallback + transparent sky for live sky tinting)
    for tile in TILES:
        if tile["id"] in spring_imgs:
            spring_imgs[tile["id"]].save(os.path.join(OUT_TILES, f"{tile['id']}.png"))
        else:
            render_bg_tile(chr_data, 0, tile["pt0"], BG_PALETTES[tile["pal"]], transparent_bg=False).save(
                os.path.join(OUT_TILES, f"{tile['id']}.png")
            )

    render_bg_tile(chr_data, 0, 0x02, BG_PALETTES[0]).save(os.path.join(OUT_TILES, "divider.png"))
    render_bg_tile(chr_data, 0, 0x06, BG_PALETTES[3]).save(os.path.join(OUT_TILES, "star_full.png"))
    render_bg_tile(chr_data, 0, 0x04, BG_PALETTES[3]).save(os.path.join(OUT_TILES, "ammo_full.png"))

    # Per-theme transparent-sky tiles + scenic background stamps (with 3-step parallax frames!)
    # For custom Bank-12 auto-skinned tilesets (chr0 >= 48 with roleBounds[0] > 0x60), map core
    # terrain palette icons to their actual skinned CHR slots & subpalettes (matching adv_skin_ice_b12).
    custom_skin_tile_map = {
        "stone_top": (0x60, 1),
        "stone":     (0x64, 2),
        "wood":      (0x64, 2),
        "pillar":    (0x64, 2),
        "bridge":    (0x6D, 0),
        "cracked":   (0x69, 2),
        "crumble":   (0x0D, 3),
        "ice":       (0x0E, 1),
        "spring":    (0x0F, 3),
        "spike_up":  (0x8B, 1),
        "spike_dn":  (0x8C, 1),
        "spike_l":   (0x0B, 1),
        "spike_r":   (0x0C, 1),
        "portal":    (0x17, 0),
    }
    simple_skin_tile_map = {
        "stone_top": (0x60, 2),
        "stone":     (0x62, 2),
        "wood":      (0x62, 2),
        "pillar":    (0x62, 2),
        "bridge":    (0x6D, 2),
        "cracked":   (0x69, 2),
        "crumble":   (0x0D, 2),
        "ice":       (0x0E, 0),
        "spring":    (0x0F, 3),
        "spike_up":  (0x8B, 0),
        "spike_dn":  (0x8C, 0),
        "spike_l":   (0x0B, 0),
        "spike_r":   (0x0C, 0),
        "portal":    (0x17, 0),
    }
    bank0_glyph_ids = {"sw_target", "drill_sw", "locked_door"}
    fuji_maps = load_fuji_maps()
    stamp_png_cnt = 0
    for theme in BG_THEMES:
        tid = theme["id"]
        bank0 = theme["chr0"]
        rb = theme.get("roleBounds")
        use_custom_skin = bool(theme.get("custom") and bank0 >= 48 and isinstance(rb, list) and len(rb) >= 1 and rb[0] > 0x60)
        skin_map = simple_skin_tile_map if bank0 >= 58 else custom_skin_tile_map
        t_tiles_dir = os.path.join(OUT_THEMES, tid, "tiles")
        os.makedirs(t_tiles_dir, exist_ok=True)
        for tile in TILES:
            if tile["id"] in spring_imgs:
                spring_imgs[tile["id"]].save(os.path.join(t_tiles_dir, f"{tile['id']}.png"))
                continue
            if use_custom_skin and tile["id"] in skin_map:
                slot_idx, pal_idx = skin_map[tile["id"]]
            else:
                slot_idx, pal_idx = tile["pt0"], tile["pal"]
            src_bank = bank0
            if use_custom_skin and tile["id"] in bank0_glyph_ids:
                src_bank = 0
            elif slot_idx != 0x00:
                base_off = src_bank * 4096 + slot_idx * 16
                if not any(chr_data[base_off : base_off + 16]):
                    src_bank = 0
                    slot_idx = tile["pt0"]
            render_bg_tile(chr_data, src_bank, slot_idx, theme["palettes"][pal_idx], transparent_bg=True).save(
                os.path.join(t_tiles_dir, f"{tile['id']}.png")
            )
        if theme["hasScenery"]:
            t_stamps_dir = os.path.join(OUT_THEMES, tid, "stamps")
            os.makedirs(t_stamps_dir, exist_ok=True)
            for stamp in BG_STAMPS:
                cells_ov = fuji_maps.get(tid, fuji_maps["japan"]) if stamp["id"] == "fuji" else None
                for p in range(4):
                    pal_hexes = theme["palettes"][p]
                    im0 = render_stamp_png(chr_data, bank0, stamp, pal_hexes, cells_override=cells_ov)
                    im0.save(os.path.join(t_stamps_dir, f"{stamp['id']}_p{p}.png"))
                    stamp_png_cnt += 1
                    if stamp["parallax"]:
                        b1 = (bank0 + 5) if (14 <= bank0 <= 18) else bank0
                        b2 = (bank0 + 10) if (14 <= bank0 <= 18) else bank0
                        im0.save(os.path.join(t_stamps_dir, f"{stamp['id']}_p{p}_f0.png"))
                        render_stamp_png(chr_data, b1, stamp, pal_hexes, cells_override=cells_ov).save(
                            os.path.join(t_stamps_dir, f"{stamp['id']}_p{p}_f1.png")
                        )
                        render_stamp_png(chr_data, b2, stamp, pal_hexes, cells_override=cells_ov).save(
                            os.path.join(t_stamps_dir, f"{stamp['id']}_p{p}_f2.png")
                        )
                        stamp_png_cnt += 3
        custom_els = theme.get("elements") or []
        if custom_els:
            t_els_dir = os.path.join(OUT_THEMES, tid, "elements")
            os.makedirs(t_els_dir, exist_ok=True)
            for el in custom_els:
                for p in range(4):
                    pal_hexes = theme["palettes"][p]
                    im_el = render_stamp_png(chr_data, bank0, el, pal_hexes)
                    im_el.save(os.path.join(t_els_dir, f"{el['id']}_p{p}.png"))
                    stamp_png_cnt += 1

    # Player spawn sprites (P1..P4)
    for p in range(4):
        render_archer_16x16(chr_data, p, facing_left=(p % 2 == 1)).save(
            os.path.join(OUT_SPRITES, f"p{p + 1}.png")
        )

    # Shuriken hazard + Powerup & Chest sprites
    render_sprite_8x8(chr_data, 0x38, 0).save(os.path.join(OUT_SPRITES, "shuriken.png"))
    render_sprite_8x8(chr_data, 0x35, 1).save(os.path.join(OUT_SPRITES, "pup_shield.png"))
    render_sprite_8x8(chr_data, 0x36, 2).save(os.path.join(OUT_SPRITES, "pup_wings.png"))
    render_sprite_8x8(chr_data, 0x37, 0).save(os.path.join(OUT_SPRITES, "pup_bomb.png"))
    render_sprite_8x8(chr_data, 0x3B, 3).save(os.path.join(OUT_SPRITES, "pup_bolt.png"))
    render_sprite_8x8(chr_data, 0x3E, 1).save(os.path.join(OUT_SPRITES, "pup_ricochet.png"))
    render_sprite_8x8(chr_data, 0x3F, 3).save(os.path.join(OUT_SPRITES, "pup_drill.png"))
    render_sprite_8x8(chr_data, 0x40, 2).save(os.path.join(OUT_SPRITES, "pup_bramble.png"))
    render_sprite_8x8(chr_data, 0x41, 0).save(os.path.join(OUT_SPRITES, "pup_cloak.png"))
    render_sprite_8x8(chr_data, 0x42, 3).save(os.path.join(OUT_SPRITES, "chest.png"))

    manifest = {
        "tiles": TILES,
        "themes": BG_THEMES,
        "skies": SKY_PRESETS,
        "stamps": BG_STAMPS,
        "bgPalettes": [[f"#{NES_RGB[c][0]:02x}{NES_RGB[c][1]:02x}{NES_RGB[c][2]:02x}" for c in pal] for pal in BG_PALETTES],
        "sprPalettes": [[f"#{NES_RGB[c][0]:02x}{NES_RGB[c][1]:02x}{NES_RGB[c][2]:02x}" for c in pal] for pal in SPR_PALETTES],
    }
    with open(os.path.join(OUT_PUBLIC, "nes_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")

    rom_cnt = rom_render.prepare_all()

    print(
        f"Exported {len(TILES)} tile PNGs, {len(BG_THEMES)} theme tilesets, "
        f"{stamp_png_cnt} scenic stamp PNGs, 9 sprite PNGs, and {rom_cnt} ROM-exact previews "
        f"to {os.path.relpath(OUT_PUBLIC, REPO_ROOT)}"
    )


if __name__ == "__main__":
    main()
