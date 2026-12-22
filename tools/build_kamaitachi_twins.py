#!/usr/bin/env python3
"""
Pack all 23 stances (+ rotated SPIN_DASH2) of the twin sickle-weasels KAMA (red scarf)
and TAICHI (blue scarf) into 32x32 (4x4 = 16 tiles/pose, 4 poses/1KB bank) inside
the existing 6 Kamaitachi 1KB CHR banks 164..169 (leaving bank 170 free!).

Outputs:
  - Patches assets/tiles.chr banks 164..169 (R4 for Kama, R5 for Taichi)
  - Emits src/kama_twins_data.h (attr tables + pose constants in RODATA11)
  - Saves assets/preview_kama_twins.png (showing both Kama RED and Taichi BLUE)
"""
import os
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KAMA_PNG = os.path.join(REPO_ROOT, "assets", "reference", "kama.png")
TAICHI_PNG = os.path.join(REPO_ROOT, "assets", "reference", "taichi.png")
TILES_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
OUT_HDR = os.path.join(REPO_ROOT, "src", "kama_twins_data.h")
OUT_PREV = os.path.join(REPO_ROOT, "assets", "preview_kama_twins.png")

KAMA_BANK_BASE = 164  # Existing Kamaitachi 1KB banks 164..169 (170 stays spare!)

# Exact NES spr_pal[16] RGB colors (matching src/main.c):
#   Pal 0: Black, Crimson (#16), Cream (#37)   -> Kama scarf tile
#   Pal 1: Black, Cobalt  (#12), White (#30)   -> Taichi scarf tile / wind / sickle arcs
#   Pal 2: Black, Jade    (#1A), Cream (#37)
#   Pal 3: Black, Gold    (#27), White (#30)   -> Golden-brown body + white belly/sickle
NES_SPR_PALS = [
    [(18, 18, 28), (15, 15, 15), (200, 48, 36),  (248, 224, 168)],
    [(18, 18, 28), (15, 15, 15), (36, 80, 216),  (248, 248, 248)],
    [(18, 18, 28), (15, 15, 15), (0, 168, 68),   (248, 224, 168)],
    [(18, 18, 28), (15, 15, 15), (248, 184, 56), (248, 248, 248)],
]

# Pose table: (NAME, box=(x0,y0,x1,y1), align, strip_sparkle_dist_margin)
# Rows from projection scan on 2688x1512 sheets; facing RIGHT by default.
POSES = [
    # Bank 164 (0..3)
    ("KT_IDLE",       (175, 260,  405, 460), "bottom"),
    ("KT_RUN1",       (555, 260,  865, 460), "bottom"),
    ("KT_RUN2",       (986, 260, 1280, 460), "bottom"),
    ("KT_JUMP",       (1408, 260, 1693, 460), "center"),
    # Bank 165 (4..7)
    ("KT_FALL",       (1862, 260, 2093, 460), "center"),
    ("KT_LAND",       (2283, 260, 2491, 460), "bottom"),
    ("KT_WINDUP",     (157, 586,  424, 783), "bottom"),
    ("KT_SLASH",      (569, 586,  849, 783), "bottom"),
    # Bank 166 (8..11)
    ("KT_LOW_SWEEP",  (966, 586, 1299, 783), "bottom"),
    ("KT_SPIN_DASH",  (1453, 586, 1657, 783), "center"),
    ("KT_AIR_DIVE",   (1842, 586, 2113, 783), "center"),
    ("KT_WIND_TOSS",  (2234, 586, 2485, 783), "bottom"),
    # Bank 167 (12..15)
    ("KT_GUARD",      (175, 903,  362, 1107), "bottom"),
    ("KT_TAUNT",      (636, 903,  821, 1107), "bottom"),
    ("KT_WALL_CLING", (1034, 903, 1213, 1107), "center"),
    ("KT_WALL_KICK",  (1438, 903, 1680, 1107), "center"),
    # Bank 168 (16..19)
    ("KT_DODGE",      (1882, 903, 2080, 1107), "center"),
    ("KT_SLIDE",      (2266, 903, 2538, 1107), "bottom"),
    ("KT_HURT",       (184, 1234,  394, 1428), "center"),
    ("KT_DIZZY",      (605, 1234,  814, 1428), "bottom"),
    # Bank 169 (20..23)
    ("KT_RETREAT",    (1015, 1234, 1245, 1428), "bottom"),
    ("KT_VICTORY",    (1448, 1234, 1656, 1428), "bottom"),
    ("KT_DEFEATED",   (1844, 1234, 2093, 1428), "bottom"),
    ("KT_SPIN_DASH2", (1453, 586, 1657, 783), "center"),  # rotated 90 deg!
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


def is_fg(r, g, b, a):
    return a >= 128 and not (r > 238 and g > 238 and b > 238)


def is_scarf_pair(kr, kg, kb, tr, tg, tb):
    return (kr - kb > 55 and kr > 110) and (tb - tr > 55 and tb > 95)


def extract_pose_32x32(k_im, t_im, box, align, rotate90=False, allow_scarf=True):
    ks = k_im.crop(box)
    ts = t_im.crop(box)
    if rotate90:
        ks = ks.rotate(90, expand=True)
        ts = ts.rotate(90, expand=True)
    w, h = ks.size
    kpx = ks.load()
    tpx = ts.load()

    # Tight foreground crop based on Kama
    xs, ys = [], []
    for y in range(h):
        for x in range(w):
            if is_fg(*kpx[x, y]):
                xs.append(x)
                ys.append(y)
    if not xs:
        return [bytes(16)] * 16, [0xFF] * 16
    crop = (min(xs), min(ys), max(xs) + 1, max(ys) + 1)
    ks = ks.crop(crop)
    ts = ts.crop(crop)
    sw, sh = ks.size
    kpx = ks.load()
    tpx = ts.load()

    gw = gh = 32
    scale = min(gw / sw, gh / sh)
    nw = max(1, min(gw, int(round(sw * scale))))
    nh = max(1, min(gh, int(round(sh * scale))))
    ox = (gw - nw) // 2
    oy = (gh - nh) if align == "bottom" else (gh - nh) // 2

    # Grid stores (kind, r, g, b) or None; kind in {'scarf', 'dark', 'cool', 'fg'}
    grid = [[None] * gw for _ in range(gh)]
    for ty in range(nh):
        y0 = int(ty * sh / nh)
        y1 = max(y0 + 1, int((ty + 1) * sh / nh))
        for tx in range(nw):
            x0 = int(tx * sw / nw)
            x1 = max(x0 + 1, int((tx + 1) * sw / nw))
            fg_pts = []
            dark_pts = []
            scarf_cnt = 0
            tot = 0
            for sy in range(y0, min(sh, y1)):
                for sx in range(x0, min(sw, x1)):
                    tot += 1
                    kr, kg, kb, ka = kpx[sx, sy]
                    tr, tg, tb, ta = tpx[sx, sy]
                    if is_fg(kr, kg, kb, ka):
                        fg_pts.append((kr, kg, kb))
                        lum = 0.299 * kr + 0.587 * kg + 0.114 * kb
                        if lum < 58:
                            dark_pts.append((kr, kg, kb))
                        if allow_scarf and is_scarf_pair(kr, kg, kb, tr, tg, tb):
                            scarf_cnt += 1
            if len(fg_pts) * 100 >= tot * 35 and fg_pts:
                if dark_pts and len(dark_pts) * 3 >= len(fg_pts):
                    grid[oy + ty][ox + tx] = ("dark", 15, 15, 15)
                elif scarf_cnt * 3 >= len(fg_pts):
                    grid[oy + ty][ox + tx] = ("scarf", 200, 48, 36)
                else:
                    rr = sum(p[0] for p in fg_pts) // len(fg_pts)
                    gg = sum(p[1] for p in fg_pts) // len(fg_pts)
                    bb = sum(p[2] for p in fg_pts) // len(fg_pts)
                    sat_cool = (bb - rr > 28)
                    grid[oy + ty][ox + tx] = ("cool" if sat_cool else "fg", rr, gg, bb)

    # Convert to 16 8x8 NES tiles + attr16 (0..3, 0x04 = scarf tile, 0xFF = empty)
    tiles = []
    attrs = []
    for tr in range(4):
        for tc in range(4):
            g8 = [[0] * 8 for _ in range(8)]
            scarf_n = cool_n = warm_n = fg_n = 0
            for py in range(8):
                for px in range(8):
                    cell = grid[tr * 8 + py][tc * 8 + px]
                    if cell is None:
                        continue
                    fg_n += 1
                    kind, rr, gg, bb = cell
                    if kind == "scarf":
                        scarf_n += 1
                    elif kind == "cool":
                        cool_n += 1
                    elif kind == "fg":
                        lum = 0.299 * rr + 0.587 * gg + 0.114 * bb
                        if lum < 195 and (rr - bb > 25):
                            warm_n += 1
            if fg_n == 0:
                tiles.append(bytes(16))
                attrs.append(0xFF)
                continue

            if scarf_n >= 2:
                # 0x04 marks scarf tile: rendered Pal 0 (red) for Kama, Pal 1 (blue) for Taichi
                attr = 0x04
            elif cool_n > 0 and cool_n * 2 >= warm_n:
                attr = 1  # Cobalt/White wind swirl / sickle slash
            else:
                attr = 3  # Gold/White warm weasel body + white belly/sickle

            for py in range(8):
                for px in range(8):
                    cell = grid[tr * 8 + py][tc * 8 + px]
                    if cell is None:
                        continue
                    kind, rr, gg, bb = cell
                    if kind == "dark":
                        g8[py][px] = 1
                    elif kind == "scarf":
                        g8[py][px] = 2
                    elif attr == 0x04:
                        lum = 0.299 * rr + 0.587 * gg + 0.114 * bb
                        g8[py][px] = 1 if lum < 62 else 3
                    elif attr == 1:
                        lum = 0.299 * rr + 0.587 * gg + 0.114 * bb
                        if lum < 68:
                            g8[py][px] = 1
                        elif lum < 190 or (bb - rr > 28):
                            g8[py][px] = 2
                        else:
                            g8[py][px] = 3
                    else:  # Pal 3: Black / Gold / White
                        lum = 0.299 * rr + 0.587 * gg + 0.114 * bb
                        if lum < 62:
                            g8[py][px] = 1
                        elif lum > 195 and abs(rr - bb) < 42:
                            g8[py][px] = 3  # crisp white sickle / belly / glint
                        elif lum > 192 and gg > 165 and bb > 110:
                            g8[py][px] = 3  # bright cream belly
                        else:
                            g8[py][px] = 2  # warm golden-brown fur
            tiles.append(encode_tile(g8))
            attrs.append(attr)
    return tiles, attrs


def main():
    k_im = Image.open(KAMA_PNG).convert("RGBA")
    t_im = Image.open(TAICHI_PNG).convert("RGBA")
    chr_data = bytearray(open(TILES_CHR, "rb").read())
    assert len(chr_data) == 256 * 1024, f"Unexpected tiles.chr size {len(chr_data)}"

    all_attrs = []
    all_tiles = []
    for idx, (name, box, align) in enumerate(POSES):
        tiles, attrs = extract_pose_32x32(
            k_im, t_im, box, align,
            rotate90=(name == "KT_SPIN_DASH2"),
            allow_scarf=(not name.startswith("KT_SPIN_DASH")),
        )
        all_tiles.append(tiles)
        all_attrs.append(attrs)
        bank = KAMA_BANK_BASE + (idx // 4)
        slot = idx % 4
        base_off = bank * 1024 + slot * 256
        for ti, tb in enumerate(tiles):
            chr_data[base_off + ti * 16 : base_off + (ti + 1) * 16] = tb

    # Also outline Bank 26 SPR_KAMA_WHIRL (0x68..0x6B) so tornado shockwaves pop against sky blue!
    whirl_rows = [
        "...1111111111...",
        "..133222222331..",
        ".13322233322331.",
        ".12233333332221.",
        "..112222222211..",
        "..13333333221...",
        "...122222331....",
        "...133332221....",
        "....1222331.....",
        "....1333221.....",
        ".....12231......",
        ".....13221......",
        "......121.......",
        "......131.......",
        ".......1........",
        "................",
    ]
    wbase = 26 * 4096 + 0x68 * 16
    for ti, (ry, cx) in enumerate(((0, 0), (0, 8), (8, 0), (8, 8))):
        g = [[0 if whirl_rows[ry + r][cx + c] == "." else int(whirl_rows[ry + r][cx + c]) for c in range(8)] for r in range(8)]
        chr_data[wbase + ti * 16 : wbase + (ti + 1) * 16] = encode_tile(g)

    open(TILES_CHR, "wb").write(chr_data)

    # Emit C header (RODATA11)
    lines = [
        "/* Auto-generated by tools/build_kamaitachi_twins.py — do not edit by hand. */",
        "#ifndef KAMA_TWINS_DATA_H",
        "#define KAMA_TWINS_DATA_H",
        "",
        f"#define KT_R4_BANK_BASE {KAMA_BANK_BASE}",
        "",
    ]
    for idx, (name, _, _) in enumerate(POSES):
        lines.append(f"#define {name:<16} {idx}")
    lines.append("")
    lines.append("/* 16 bytes per 32x32 pose (row-major 4x4):")
    lines.append("   0xFF = empty, 0x04 = scarf tile (Pal 0 red for Kama, Pal 1 blue for Taichi), else Pal 0..3 */")
    lines.append(f"static const unsigned char kt_attr[{len(POSES)}][16] = {{")
    for idx, attrs in enumerate(all_attrs):
        vals = ", ".join(f"0x{a:02X}" for a in attrs)
        lines.append(f"    {{ {vals} }}, /* {idx}: {POSES[idx][0]} */")
    lines.append("};")
    lines.append("")
    lines.append("#endif /* KAMA_TWINS_DATA_H */")
    lines.append("")
    open(OUT_HDR, "w").write("\n".join(lines))

    # Build preview image: row 0..3 = Kama (RED scarf), row 4..7 = Taichi (BLUE scarf)
    cols = 6
    rows_per = 4
    pw = 8 + cols * 36
    ph = 16 + rows_per * 2 * 36
    prev = Image.new("RGB", (pw, ph), (28, 56, 108))
    ppx = prev.load()

    def decode_t(b16):
        g = [[0] * 8 for _ in range(8)]
        for r in range(8):
            p0, p1 = b16[r], b16[r + 8]
            for c in range(8):
                g[r][c] = ((p0 >> (7 - c)) & 1) | (((p1 >> (7 - c)) & 1) << 1)
        return g

    for is_taichi in (0, 1):
        for idx in range(len(POSES)):
            r = (idx // cols) + is_taichi * rows_per
            c = idx % cols
            bx = 4 + c * 36
            by = 4 + r * 36 + (8 if is_taichi else 0)
            for ti in range(16):
                a = all_attrs[idx][ti]
                if a == 0xFF:
                    continue
                pal_i = (1 if is_taichi else 0) if a == 0x04 else (a & 3)
                pal = NES_SPR_PALS[pal_i]
                g8 = decode_t(all_tiles[idx][ti])
                tr, tc = ti // 4, ti % 4
                for py in range(8):
                    for px in range(8):
                        v = g8[py][px]
                        if v:
                            ppx[bx + tc * 8 + px, by + tr * 8 + py] = pal[v]
    prev.resize((pw * 3, ph * 3), Image.NEAREST).save(OUT_PREV)
    avg_spr = sum(sum(1 for a in at if a != 0xFF) for at in all_attrs) / len(all_attrs)
    scarf_tiles = sum(sum(1 for a in at if a == 0x04) for at in all_attrs)
    print(f"Packed {len(POSES)} 32x32 poses into banks {KAMA_BANK_BASE}..{KAMA_BANK_BASE+5} "
          f"(avg {avg_spr:.1f} OAM sprites/weasel, {scarf_tiles} dynamic red/blue scarf tiles)")
    print(f"Wrote {OUT_HDR} and {OUT_PREV}")


if __name__ == "__main__":
    main()
