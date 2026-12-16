#!/usr/bin/env python3
"""
Generate imposing 48x48 (3x hero size) multi-palette NES CHR banks (1KB per pose,
MMC3 R4 $1800-$1BFF, tiles $80..$A3) for all 10 sprite bosses + projectile banks
24..27 for the 4 new Yokai bosses (Raijin, Ushi-oni, Kamaitachi, Otakemaru).
"""
import os
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SENGOKU_DIR = os.path.join(REPO_ROOT, "assets", "sengoku_bosses")
REF_DIR = os.path.join(REPO_ROOT, "assets", "reference")

# Exact NES spr_pal[16] RGB colors (matching src/main.c):
#   Pal 0: Black, Crimson (#16), Cream (#37)
#   Pal 1: Black, Cobalt  (#12), White (#30)
#   Pal 2: Black, Jade    (#1A), Cream (#37)
#   Pal 3: Black, Gold    (#27), White (#30)
NES_SPR_PALS = [
    [(18, 18, 28), (15, 15, 15), (200, 48, 36),  (248, 224, 168)],
    [(18, 18, 28), (15, 15, 15), (36, 80, 216),  (248, 248, 248)],
    [(18, 18, 28), (15, 15, 15), (0, 168, 68),   (248, 224, 168)],
    [(18, 18, 28), (15, 15, 15), (248, 184, 56), (248, 248, 248)],
]


def encode_tile(grid8):
    out = bytearray(16)
    for r in range(8):
        p0 = p1 = 0
        for c in range(8):
            v = grid8[r][c] & 3
            p0 = (p0 << 1) | (v & 1)
            p1 = (p1 << 1) | ((v >> 1) & 1)
        out[r] = p0
        out[r + 8] = p1
    return bytes(out)


def tight_crop_rgba(im, box=None, strip_white=False):
    sub = im.crop(box) if box else im
    w, h = sub.size
    px = sub.load()
    xs, ys = [], []
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a >= 128 and not (strip_white and r > 246 and g > 246 and b > 246):
                xs.append(x)
                ys.append(y)
    if not xs:
        return sub
    return sub.crop((min(xs), min(ys), max(xs) + 1, max(ys) + 1))


def resample_rgba_to_box(sub, gw, gh, align="bottom", flip_h=False, strip_white=False):
    """Sample an RGBA sprite tightly into a gw x gh pixel grid (list of (r,g,b,a) or None)."""
    sw, sh = sub.size
    spx = sub.load()
    scale = min(gw / sw, gh / sh)
    nw = max(1, min(gw, int(round(sw * scale))))
    nh = max(1, min(gh, int(round(sh * scale))))
    ox = (gw - nw) // 2
    if align == "left":
        ox = 0
    elif align == "right":
        ox = gw - nw
    if align == "bottom":
        oy = gh - nh
    elif align == "top":
        oy = 0
    else:
        oy = (gh - nh) // 2

    out = [[None] * gw for _ in range(gh)]
    for ty in range(nh):
        y0 = int(ty * sh / nh)
        y1 = max(y0 + 1, int((ty + 1) * sh / nh))
        for tx in range(nw):
            x0 = int(tx * sw / nw)
            x1 = max(x0 + 1, int((tx + 1) * sw / nw))
            fg = []
            dark = 0
            tot = 0
            for sy in range(y0, min(sh, y1)):
                for sx in range(x0, min(sw, x1)):
                    tot += 1
                    r, g, b, a = spx[sx, sy]
                    if a >= 128 and not (strip_white and r > 246 and g > 246 and b > 246):
                        fg.append((r, g, b))
                        if 0.299 * r + 0.587 * g + 0.114 * b < 45:
                            dark += 1
            if len(fg) * 2 >= tot and fg:
                if dark * 3 >= len(fg):
                    # Preserve crisp 1px dark outlines when downsampling
                    d_fg = [p for p in fg if 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2] < 55]
                    if d_fg:
                        fg = d_fg
                rr = sum(p[0] for p in fg) // len(fg)
                gg = sum(p[1] for p in fg) // len(fg)
                bb = sum(p[2] for p in fg) // len(fg)
                dx = (gw - 1 - (ox + tx)) if flip_h else (ox + tx)
                out[oy + ty][dx] = (rr, gg, bb)
    return out


def quantize_48x48_multipal(rgba_grid, mode):
    """
    Convert a 48x48 RGB/None grid into:
      - tiles: list of 36 16-byte NES tiles (row-major 6x6)
      - attrs: list of 36 bytes (palette 0..3 or 0xFF if empty tile)
    """
    tiles = []
    attrs = []
    empty_tile = bytes(16)

    for tr in range(6):
        for tc in range(6):
            # Gather opaque pixels in this 8x8 tile
            pix = []
            for py in range(8):
                for px in range(8):
                    v = rgba_grid[tr * 8 + py][tc * 8 + px]
                    if v is not None:
                        pix.append(v)
            if len(pix) < 2:
                tiles.append(empty_tile)
                attrs.append(0xFF)
                continue

            # Select best NES sprite palette for this 8x8 tile
            if mode == "crimson":
                pal = 0
            elif mode == "cobalt":
                pal = 1
            elif mode == "gold":
                pal = 3
            elif mode == "raijin":
                n_gold = sum(1 for r, g, b in pix if r > 175 and g > 110 and b < 95)
                n_blue = sum(1 for r, g, b in pix if b > r + 35 and b > 100)
                n_red  = sum(1 for r, g, b in pix if r > 155 and g < 85 and b < 70)
                if n_gold >= max(2, n_blue) and n_gold >= n_red:
                    pal = 3
                elif n_red >= max(3, n_blue) and n_red > n_gold:
                    pal = 0
                else:
                    pal = 1
            elif mode == "ushioni":
                n_gold = sum(1 for r, g, b in pix if r > 180 and g > 120 and b < 90)
                n_red  = sum(1 for r, g, b in pix if r > 125 and g < 95 and b < 80)
                pal = 3 if (n_gold >= 3 and n_gold >= n_red * 0.75) else 0
            elif mode == "kamaitachi":
                n_red  = sum(1 for r, g, b in pix if r > 150 and g < 85 and b < 85)
                n_gold = sum(1 for r, g, b in pix if r > 180 and g > 125 and b < 90)
                if n_red >= 3 and n_red >= n_gold:
                    pal = 0
                elif n_gold >= 3:
                    pal = 3
                else:
                    pal = 1
            elif mode == "otakemaru":
                n_gold = sum(1 for r, g, b in pix if r > 180 and g > 125 and b < 95)
                n_red  = sum(1 for r, g, b in pix if r > 145 and g < 85 and b < 80)
                n_blue = sum(1 for r, g, b in pix if b > r + 25 and b > 90)
                if n_red >= 4 and n_red >= n_gold and n_red >= n_blue:
                    pal = 0
                elif n_gold >= 4 and n_gold >= n_blue:
                    pal = 3
                else:
                    pal = 1
            elif mode == "daitengu":
                pal = 0
            elif mode == "oni":
                pal = 0
            elif mode == "tsuchigumo":
                pal = 3
            elif mode == "fox":
                pal = 1
            elif mode == "yuki":
                pal = 1
            elif mode == "nure":
                pal = 1
            else:
                pal = 0

            # Quantize pixels within this 8x8 tile to 1 (dark), 2 (mid), 3 (bright)
            g8 = [[0] * 8 for _ in range(8)]
            for py in range(8):
                for px in range(8):
                    v = rgba_grid[tr * 8 + py][tc * 8 + px]
                    if v is None:
                        continue
                    r, g, b = v
                    lum = 0.299 * r + 0.587 * g + 0.114 * b
                    if mode == "kamaitachi":
                        # White fur (3), ice-blue/scarf/gold (2), crisp dark outline (1)
                        if lum < 55:
                            c = 1
                        elif (pal == 0 and r > 145 and g < 95) or (pal == 3 and r > 175 and g > 115 and b < 100):
                            c = 2
                        elif pal == 1 and b > r + 15 and lum < 218:
                            c = 2
                        elif lum > 195:
                            c = 3
                        else:
                            c = 2
                    elif mode == "raijin":
                        if lum < 52:
                            c = 1
                        elif lum > 205 and abs(r - b) < 40:
                            c = 3
                        elif pal == 3 and lum > 225:
                            c = 3
                        else:
                            c = 2
                    elif mode == "otakemaru":
                        if lum < 45:
                            c = 1
                        elif lum > 192 and (abs(r - b) < 45 or (pal == 3 and g > 190 and b > 130)):
                            c = 3
                        elif pal == 1 and b > 150 and g > 170:
                            c = 3
                        else:
                            c = 2
                    elif mode == "ushioni":
                        if lum < 48:
                            c = 1
                        elif (pal == 0 and (lum > 185 or (r > 205 and g > 110 and b > 90))) or (pal == 3 and lum > 215):
                            c = 3
                        else:
                            c = 2
                    elif mode == "fox":
                        if lum < 30:
                            c = 1
                        elif lum > 160 or (b > 170 and g > 165 and r > 155):
                            c = 3
                        else:
                            c = 2
                    elif mode == "yuki":
                        if lum < 55:
                            c = 1
                        elif lum > 172:
                            c = 3
                        else:
                            c = 2
                    elif mode == "nure":
                        if lum < 44:
                            c = 1
                        elif (r > 180 and g > 180 and b > 180) or (b > 140 and g > 135):
                            c = 3
                        else:
                            c = 2
                    elif mode == "tsuchigumo":
                        if lum < 48:
                            c = 1
                        elif (r > 180 and g > 180 and b > 180) or (r >= 150 and g < 75 and b < 50):
                            c = 3
                        else:
                            c = 2
                    elif mode == "oni":
                        if lum < 48:
                            c = 1
                        elif lum > 158:
                            c = 3
                        else:
                            c = 2
                    else:  # daitengu
                        if lum < 48:
                            c = 1
                        elif r > 140 and g < 85:
                            c = 2
                        else:
                            c = 3
                    g8[py][px] = c

            tiles.append(encode_tile(g8))
            attrs.append(pal)

    return tiles, attrs


def quantize_proj_16x16(im, box, pal_mode="gold", strip_white=True):
    sub = tight_crop_rgba(im, box, strip_white=strip_white)
    rg = resample_rgba_to_box(sub, 16, 16, align="center", strip_white=strip_white)
    tiles = []
    for tr in range(2):
        for tc in range(2):
            g8 = [[0] * 8 for _ in range(8)]
            for py in range(8):
                for px in range(8):
                    v = rg[tr * 8 + py][tc * 8 + px]
                    if v is None:
                        continue
                    r, g, b = v
                    lum = 0.299 * r + 0.587 * g + 0.114 * b
                    if pal_mode == "glow":
                        # Airy bright glow without heavy black outline
                        c = 3 if lum > 205 else 2
                    elif pal_mode == "ice":
                        if lum < 60:
                            c = 1
                        elif lum > 200:
                            c = 3
                        else:
                            c = 2
                    elif pal_mode == "darkbolt":
                        if lum < 55:
                            c = 1
                        elif lum > 175:
                            c = 3
                        else:
                            c = 2
                    else:
                        if lum < 50:
                            c = 1
                        elif lum > 195:
                            c = 3
                        else:
                            c = 2
                    g8[py][px] = c
            tiles.append(encode_tile(g8))
    return tiles


def build_all_bosses48(pt1_base):
    """
    Build:
      - pt1_new_bosses: dict of 4KB banks ('raijin', 'ushioni', 'kamaitachi', 'otakemaru')
        for MMC3 4KB banks 24..27
      - pose_banks_1k: list of 67 x 1KB (64 tiles) banks for MMC3 1KB banks 112..178
      - pose_attrs: list of 67 x 36-byte per-tile attribute arrays
      - pose_names: list of 67 macro names (B48_*)
    """
    pose_banks_1k = []
    pose_attrs = []
    pose_names = []
    blank = bytes(16)

    def add_pose(name, im, box, mode, align="bottom", flip_h=False, strip_white=False):
        sub = tight_crop_rgba(im, box, strip_white=strip_white)
        rg = resample_rgba_to_box(sub, 48, 48, align=align, flip_h=flip_h, strip_white=strip_white)
        tiles36, attrs36 = quantize_48x48_multipal(rg, mode)
        # Pack into a 1KB bank (64 tiles: 0x80..0xA3 = 36 tiles, 0xA4..0xBF = 28 blank)
        bank1k = tiles36 + [blank] * (64 - 36)
        pose_banks_1k.append(b"".join(bank1k))
        pose_attrs.append(attrs36)
        pose_names.append(name)

    # 1) DAITENGU (8 poses: 0..7, all facing RIGHT by default)
    dt_im = Image.open(os.path.join(REF_DIR, "daitengu-boss.png")).convert("RGBA")
    cw, ch = dt_im.size[0] / 192.0, dt_im.size[1] / 108.0
    def dt_box(x0, y0, x1, y1):
        return (int(x0 * cw), int(y0 * ch), int(x1 * cw), int(y1 * ch))
    add_pose("B48_TENGU_WUP",    dt_im, dt_box(47,  2,  71, 26), "daitengu", "center", flip_h=True)
    add_pose("B48_TENGU_WMID",   dt_im, dt_box(73,  5,  99, 25), "daitengu", "center", flip_h=True)
    add_pose("B48_TENGU_WDN",    dt_im, dt_box(101, 5, 125, 25), "daitengu", "center", flip_h=True)
    add_pose("B48_TENGU_RAISE",  dt_im, dt_box(50, 28,  69, 54), "daitengu", "bottom", flip_h=False)
    add_pose("B48_TENGU_SWING",  dt_im, dt_box(73, 35,  97, 54), "daitengu", "bottom", flip_h=False)
    add_pose("B48_TENGU_THRUST", dt_im, dt_box(100,35, 129, 54), "daitengu", "bottom", flip_h=False)
    add_pose("B48_TENGU_DIVE",   dt_im, dt_box(48, 59,  71, 78), "daitengu", "center", flip_h=False)
    add_pose("B48_TENGU_HURT",   dt_im, dt_box(96, 61, 120, 81), "daitengu", "center", flip_h=False)

    # 2) ONI (8 poses: 8..15, facing RIGHT)
    oni_names = ["IDLE", "W1", "W2", "W3", "JUMP", "FALL", "WIND", "SLAM"]
    for i, nm in enumerate(oni_names):
        im = Image.open(os.path.join(SENGOKU_DIR, f"oni_{i}.png")).convert("RGBA")
        add_pose(f"B48_ONI_{nm}", im, None, "oni", "bottom", strip_white=True)

    # 3) TSUCHIGUMO (4 poses: 16..19)
    for nm, fn in [("W0", "tsuchigumo_walk0.png"), ("W1", "tsuchigumo_walk1.png"),
                   ("W2", "tsuchigumo_walk2.png"), ("ATK", "tsuchigumo_atk.png")]:
        im = Image.open(os.path.join(SENGOKU_DIR, fn)).convert("RGBA")
        add_pose(f"B48_TSUCHI_{nm}", im, None, "tsuchigumo", "center", strip_white=True)

    # 4) TAMAMO-NO-MAE / 9-TAILED FOX (9 poses: 20..28, facing RIGHT)
    fox_a = Image.open(os.path.join(REF_DIR, "9-tail-fox-animations.png")).convert("RGBA")
    fox_w = Image.open(os.path.join(REF_DIR, "9-tail-fox-whip.png")).convert("RGBA")
    add_pose("B48_FOX_R1",    fox_a, (419, 85, 765, 402),   "fox", "bottom", strip_white=True)
    add_pose("B48_FOX_R2",    fox_a, (822, 85, 1179, 402),  "fox", "bottom", strip_white=True)
    add_pose("B48_FOX_JUP",   fox_a, (1615, 85, 1938, 402), "fox", "center", strip_white=True)
    add_pose("B48_FOX_JDN",   fox_a, (2346, 85, 2658, 372), "fox", "center", strip_white=True)
    add_pose("B48_FOX_SGND",  fox_a, (40, 861, 425, 1134),  "fox", "bottom", strip_white=True)
    add_pose("B48_FOX_SAIR",  fox_a, (1111, 861, 1455, 1120),"fox","center", strip_white=True)
    add_pose("B48_FOX_WHIP1", fox_w, (556, 431, 1016, 887), "fox", "bottom", strip_white=True)
    add_pose("B48_FOX_WHIP2", fox_w, (1088, 431, 1602, 887),"fox", "bottom", strip_white=True)
    add_pose("B48_FOX_WHIP3", fox_w, (1650, 431, 2190, 887),"fox", "bottom", strip_white=True)

    # 5) YUKI-ONNA (2 poses: 29..30, authored facing LEFT in sheet -> flip to face RIGHT!)
    for nm, fn in [("F0", "yukionna_moving.png"), ("F1", "yukionna_atk.png")]:
        im = Image.open(os.path.join(SENGOKU_DIR, fn)).convert("RGBA")
        add_pose(f"B48_YUKI_{nm}", im, None, "yuki", "center", flip_h=True)

    # 6) RAIJIN (7 poses: 31..37, Stage 6 Sky Shrine — facing RIGHT; real alpha, keep white hair & cloud!)
    rai_im = Image.open(os.path.join(REF_DIR, "raijin.png")).convert("RGBA")
    add_pose("B48_RAIJIN_H0",    rai_im, (716, 42, 977, 333),   "raijin", "center")
    add_pose("B48_RAIJIN_H1",    rai_im, (1402, 14, 1665, 305), "raijin", "center")
    add_pose("B48_RAIJIN_RAISE", rai_im, (716, 354, 978, 645),  "raijin", "center")
    add_pose("B48_RAIJIN_DRUM1", rai_im, (1055, 354, 1318, 645),"raijin", "center")
    add_pose("B48_RAIJIN_DRUM2", rai_im, (1395, 354, 1672, 645),"raijin", "center")
    add_pose("B48_RAIJIN_THROW", rai_im, (1041, 666, 1346, 956),"raijin", "center")
    add_pose("B48_RAIJIN_HURT",  rai_im, (694, 977, 991, 1268), "raijin", "center")

    # 7) NURE-ONNA (7 poses: 38..44, Stage 9 Iron Pagoda)
    nure_im = Image.open(os.path.join(REF_DIR, "nure-onna.png")).convert("RGBA")
    nc, nr = nure_im.size[0] // 4, nure_im.size[1] // 2
    add_pose("B48_NURE_GLIDE", nure_im, (0,      0, nc,     nr),   "nure", "center")
    add_pose("B48_NURE_ROAR",  nure_im, (nc,     0, 2 * nc, nr),   "nure", "center")
    add_pose("B48_NURE_FLOOR", nure_im, (2 * nc, 0, 3 * nc, nr),   "nure", "bottom")
    add_pose("B48_NURE_CEIL",  nure_im, (3 * nc, 0, 4 * nc, nr),   "nure", "top")
    add_pose("B48_NURE_WALL",  nure_im, (0,     nr, nc,     2*nr), "nure", "right")
    add_pose("B48_NURE_DIVE",  nure_im, (nc,    nr, 2 * nc, 2*nr), "nure", "center")
    add_pose("B48_NURE_RISE",  nure_im, (2 * nc,nr, 3 * nc, 2*nr), "nure", "center")

    # 8) USHI-ONI (7 poses: 45..51, Stage 10 Ember Dunes — facing RIGHT)
    ushi_im = Image.open(os.path.join(REF_DIR, "ushi-oni.png")).convert("RGBA")
    add_pose("B48_USHI_W0",     ushi_im, (645, 85, 963, 283),   "ushioni", "bottom")
    add_pose("B48_USHI_W1",     ushi_im, (1388, 78, 1707, 283), "ushioni", "bottom")
    add_pose("B48_USHI_WINDUP", ushi_im, (999, 389, 1346, 588), "ushioni", "bottom")
    add_pose("B48_USHI_CHARGE", ushi_im, (1374, 382, 1721, 588),"ushioni", "bottom")
    add_pose("B48_USHI_REAR",   ushi_im, (630, 645, 935, 935),  "ushioni", "bottom")
    add_pose("B48_USHI_BREATH", ushi_im, (1353, 659, 1735, 935),"ushioni", "bottom")
    add_pose("B48_USHI_HURT",   ushi_im, (630, 992, 949, 1254), "ushioni", "bottom")

    # 9) KAMAITACHI (7 poses: 52..58, Stage 11 Winter Palace — Twin Sickle-Weasels, facing RIGHT; keep white fur!)
    kama_im = Image.open(os.path.join(REF_DIR, "kamaitachi.png")).convert("RGBA")
    add_pose("B48_KAMA_IDLE",   kama_im, (467, 96, 871, 324),   "kamaitachi", "bottom")
    add_pose("B48_KAMA_RUN",    kama_im, (930, 111, 1323, 324), "kamaitachi", "bottom")
    add_pose("B48_KAMA_SLASH1", kama_im, (924, 361, 1333, 638), "kamaitachi", "bottom")
    add_pose("B48_KAMA_SLASH2", kama_im, (1376, 383, 1801, 648),"kamaitachi", "bottom")
    add_pose("B48_KAMA_SPIN",   kama_im, (935, 691, 1323, 962), "kamaitachi", "center")
    add_pose("B48_KAMA_TORNADO",kama_im, (1402, 701, 1780, 956),"kamaitachi", "center")
    add_pose("B48_KAMA_HURT",   kama_im, (451, 1010, 882, 1264),"kamaitachi", "center")

    # 10) OTAKEMARU (8 poses: 59..66, Stage 12 Sky Ascent FINAL BOSS — facing RIGHT)
    ota_im = Image.open(os.path.join(REF_DIR, "otakemaru.png")).convert("RGBA")
    add_pose("B48_OTA_H0",      ota_im, (1041, 48, 1344, 313),  "otakemaru", "center")
    add_pose("B48_OTA_H1",      ota_im, (1381, 38, 1684, 313),  "otakemaru", "center")
    add_pose("B48_OTA_GOLD",    ota_im, (1030, 372, 1349, 622), "otakemaru", "bottom")
    add_pose("B48_OTA_BLUE",    ota_im, (1371, 372, 1679, 622), "otakemaru", "bottom")
    add_pose("B48_OTA_RED",     ota_im, (1716, 372, 2019, 622), "otakemaru", "bottom")
    add_pose("B48_OTA_VORTEX",  ota_im, (712, 691, 972, 951),   "otakemaru", "center")
    add_pose("B48_OTA_STORM",   ota_im, (1381, 659, 1679, 956), "otakemaru", "bottom")
    add_pose("B48_OTA_HURT",    ota_im, (701, 993, 1004, 1259), "otakemaru", "center")

    assert len(pose_banks_1k) == 67, f"Expected 67 poses, got {len(pose_banks_1k)}"

    # --- Build 4KB projectile base banks 24..27 for the 4 new bosses ---
    def put4(bank, base, tiles4):
        for i in range(4):
            bank[base + i] = tiles4[i]

    # Bank 24: Raijin projectiles (0x60 orb, 0x64 lightning column, 0x68 ground splash, 0x6C spark burst)
    pt1_raijin = list(pt1_base)
    put4(pt1_raijin, 0x60, quantize_proj_16x16(rai_im, (737, 1339, 843, 1438),  "glow", strip_white=False))
    put4(pt1_raijin, 0x64, quantize_proj_16x16(rai_im, (1615, 1289, 1785, 1502),"glow", strip_white=False))
    put4(pt1_raijin, 0x68, quantize_proj_16x16(rai_im, (1402, 1360, 1537, 1487),"glow", strip_white=False))
    put4(pt1_raijin, 0x6C, quantize_proj_16x16(rai_im, (1431, 1034, 1629, 1232),"glow", strip_white=False))

    # Bank 25: Ushi-oni projectiles (0x60 magma fireball, 0x64 ground fire, 0x68 horn deflect spark)
    pt1_ushioni = list(pt1_base)
    put4(pt1_ushioni, 0x60, quantize_proj_16x16(ushi_im, (999, 1346, 1140, 1445),  "gold", strip_white=False))
    put4(pt1_ushioni, 0x64, quantize_proj_16x16(ushi_im, (1275, 1367, 1424, 1487), "gold", strip_white=False))
    put4(pt1_ushioni, 0x68, quantize_proj_16x16(ushi_im, (1551, 1317, 1707, 1480), "glow", strip_white=False))

    # Bank 26: Kamaitachi projectiles (0x60 crescent ice blade, 0x64 wide wave, 0x68 mini whirlwind)
    pt1_kamaitachi = list(pt1_base)
    put4(pt1_kamaitachi, 0x60, quantize_proj_16x16(kama_im, (526, 1360, 616, 1435),  "ice", strip_white=False))
    put4(pt1_kamaitachi, 0x64, quantize_proj_16x16(kama_im, (744, 1355, 993, 1440),  "ice", strip_white=False))
    put4(pt1_kamaitachi, 0x68, quantize_proj_16x16(kama_im, (1100, 1317, 1291, 1477),"ice", strip_white=False))

    # Bank 27: Otakemaru projectiles (0x60 Gold Sword, 0x64 Blue Sword, 0x68 Red Sword, 0x6C Dark Storm Bolt)
    pt1_otakemaru = list(pt1_base)
    put4(pt1_otakemaru, 0x60, quantize_proj_16x16(ota_im, (706, 1339, 876, 1445),   "gold", strip_white=False))
    put4(pt1_otakemaru, 0x64, quantize_proj_16x16(ota_im, (962, 1328, 1079, 1466),  "ice", strip_white=False))
    put4(pt1_otakemaru, 0x68, quantize_proj_16x16(ota_im, (1190, 1328, 1307, 1466), "gold", strip_white=False))
    put4(pt1_otakemaru, 0x6C, quantize_proj_16x16(ota_im, (1865, 1291, 2003, 1498), "darkbolt", strip_white=False))

    # --- Emit src/boss48_data.h (compiled into BANK11 / RODATA11) ---
    hdr_path = os.path.join(REPO_ROOT, "src", "boss48_data.h")
    lines = [
        "/* Auto-generated by tools/gen_bosses48.py — do not edit by hand. */",
        "#ifndef BOSS48_DATA_H",
        "#define BOSS48_DATA_H",
        "",
        "#define BOSS48_R4_BASE 112",
        f"#define BOSS48_POSE_COUNT {len(pose_names)}",
        "",
    ]
    for idx, nm in enumerate(pose_names):
        lines.append(f"#define {nm:20s} {idx}")
    lines.append("")
    lines.append("static const unsigned char boss48_attr[BOSS48_POSE_COUNT][36] = {")
    for idx, attr36 in enumerate(pose_attrs):
        row_s = ", ".join(f"0x{a:02X}" for a in attr36)
        lines.append(f"    {{ {row_s} }}, /* {idx}: {pose_names[idx]} */")
    lines.append("};")
    lines.append("")
    lines.append("#endif /* BOSS48_DATA_H */")
    with open(hdr_path, "w") as f:
        f.write("\n".join(lines) + "\n")

    # --- Render preview_bosses48.png (all 10 bosses' key poses + scale reference) ---
    def decode_t(tb):
        g = [[0] * 8 for _ in range(8)]
        for r in range(8):
            p0, p1 = tb[r], tb[r + 8]
            for c in range(8):
                b = 7 - c
                g[r][c] = ((p0 >> b) & 1) | (((p1 >> b) & 1) << 1)
        return g

    # Show all 10 bosses in a clean 10-row sheet (up to 9 poses/row, 52px pitch)
    boss_groups = [
        ("Daitengu",   0, 8),
        ("Oni",        8, 8),
        ("Tsuchigumo",16, 4),
        ("Tamamo",    20, 9),
        ("Yuki-Onna", 29, 2),
        ("Raijin",    31, 7),
        ("Nure-onna", 38, 7),
        ("Ushi-oni",  45, 7),
        ("Kamaitachi",52, 7),
        ("Otakemaru", 59, 8),
    ]
    pw, ph = 8 + 9 * 52, 8 + 10 * 52
    prev = Image.new("RGB", (pw, ph), (18, 18, 28))
    ppx = prev.load()
    for row_i, (_, start, count) in enumerate(boss_groups):
        for col_i in range(count):
            pid = start + col_i
            bank_bytes = pose_banks_1k[pid]
            attr36 = pose_attrs[pid]
            bx = 6 + col_i * 52
            by = 6 + row_i * 52
            for ti in range(36):
                a = attr36[ti]
                if a == 0xFF:
                    continue
                pal = NES_SPR_PALS[a & 3]
                g8 = decode_t(bank_bytes[ti * 16 : (ti + 1) * 16])
                tr, tc = ti // 6, ti % 6
                for py in range(8):
                    for px in range(8):
                        v = g8[py][px]
                        if v:
                            ppx[bx + tc * 8 + px, by + tr * 8 + py] = pal[v]
    prev.resize((pw * 2, ph * 2), Image.NEAREST).save(os.path.join(REPO_ROOT, "assets", "preview_bosses48.png"))

    non_empty_counts = [sum(1 for a in a36 if a != 0xFF) for a36 in pose_attrs]
    print(
        f"Generated src/boss48_data.h ({len(pose_banks_1k)} 48x48 poses, "
        f"avg {sum(non_empty_counts)/len(non_empty_counts):.1f} OAM sprites/pose, "
        f"max {max(non_empty_counts)}) and assets/preview_bosses48.png"
    )
    return {
        "raijin": pt1_raijin,
        "ushioni": pt1_ushioni,
        "kamaitachi": pt1_kamaitachi,
        "otakemaru": pt1_otakemaru,
    }, pose_banks_1k
