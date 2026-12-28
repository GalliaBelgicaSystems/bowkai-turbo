#!/usr/bin/env python3
"""
Build and patch 16x16 Wall-Crawling Spider Enemy (EN_SPIDER = 8) sprites into assets/tiles.chr:
  - R5_ADV_SPIDER = 1KB bank 217 (copy of Hero traversal R5 bank 55 + Portal Vortex $EC..$EF):
      $E0..$E3: Walk 1 (facing LEFT, Pal 0: black/crimson/amber)
      $E4..$E7: Walk 2 (facing LEFT, Pal 0)
      $F4..$F7: Wall-Crawl (Walk 1 rotated 90 deg CW: feet on LEFT wall, head UP; H-flip=RIGHT, V-flip=DOWN)
      $E8, $E9, $EA, $F8: Jump / Spit Windup (reared up menacingly, facing LEFT)
      $F9: 8x8 Web / Fire Web projectile (Hell Pal 0/3 flashing crimson/gold; non-Hell Pal 1 silk)

Preserves $C0..$C7 (Skeleton Archer!), $C8..$DF (all special arrows), $EC..$EF (Portal Vortex),
$F0..$F3 (bomb VFX), and $FA..$FF (prism/puff). Never touches banks 254/255.
"""
import os
import sys
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_IMG = os.path.join(REPO_ROOT, "assets", "reference", "spider-enemy.png")
OUT_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_bosses48 as gb  # noqa: E402

R5_HERO_BASE = 55
R5_ADV_SPIDER = 217

# Exact bounding boxes detected in spider-enemy.png (2688x1512 RGBA)
BOX_WALK1 = (557, 284, 882, 504)
BOX_WALK2 = (1396, 284, 1744, 504)
BOX_SPIT = (535, 924, 882, 1155)


def quantize_spider_16x16(im, box):
    """Quantize a cropped spider pose into a 16x16 2-bit grid (0=trans, 1=black, 2=crimson, 3=amber)."""
    sub = im.crop(box).convert("RGBA")
    # Tight-crop non-transparent, non-white pixels
    w, h = sub.size
    px = sub.load()
    xs, ys = [], []
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a >= 128 and not (r > 240 and g > 240 and b > 240):
                xs.append(x)
                ys.append(y)
    sub = sub.crop((min(xs), min(ys), max(xs) + 1, max(ys) + 1))
    sw, sh = sub.size
    scale = min(16.0 / sw, 16.0 / sh)
    nw = max(1, min(16, int(round(sw * scale))))
    nh = max(1, min(16, int(round(sh * scale))))
    ox = (16 - nw) // 2
    oy = 16 - nh
    spx = sub.load()
    grid = [[0] * 16 for _ in range(16)]
    for ty in range(nh):
        sy0 = int(ty * sh / nh)
        sy1 = max(sy0 + 1, int((ty + 1) * sh / nh))
        for tx in range(nw):
            sx0 = int(tx * sw / nw)
            sx1 = max(sx0 + 1, int((tx + 1) * sw / nw))
            cnt = [0, 0, 0, 0]
            for sy in range(sy0, min(sh, sy1)):
                for sx in range(sx0, min(sw, sx1)):
                    r, g, b, a = spx[sx, sy]
                    if a < 128 or (r > 240 and g > 240 and b > 240):
                        cnt[0] += 1
                    elif r < 55 and g < 55 and b < 55:
                        cnt[1] += 1
                    elif r > 130 and g < 75 and b < 50:
                        cnt[2] += 1
                    else:
                        cnt[3] += 1
            fg = cnt[1] + cnt[2] + cnt[3]
            tot = fg + cnt[0]
            if tot == 0 or fg * 3 < tot:
                continue
            if cnt[1] * 2 >= fg:
                grid[oy + ty][ox + tx] = 1
            elif cnt[2] >= 2 and cnt[2] * 4 >= fg:
                grid[oy + ty][ox + tx] = 2
            else:
                grid[oy + ty][ox + tx] = 3
    return grid


def rot90_cw_16(grid):
    """Rotate 16x16 grid 90 deg CW: feet cling to LEFT wall (x=0), head points UP (y=0)."""
    return [[grid[15 - x][y] for x in range(16)] for y in range(16)]


def slice_16x16_tiles(grid):
    """Return [TL, TR, BL, BR] encoded 16-byte NES 2bpp tiles."""
    out = []
    for ty in (0, 8):
        for tx in (0, 8):
            sub8 = [grid[ty + dy][tx : tx + 8] for dy in range(8)]
            out.append(gb.encode_tile(sub8))
    return out


# Crisp 8x8 star-web projectile (readable in both Hell Pal 0/3 Fire Web and non-Hell Pal 1 Silk Web)
WEB_ORB_8X8 = [
    [0, 0, 1, 2, 2, 1, 0, 0],
    [0, 1, 2, 3, 3, 2, 1, 0],
    [1, 2, 3, 2, 2, 3, 2, 1],
    [2, 3, 2, 3, 3, 2, 3, 2],
    [2, 3, 2, 3, 3, 2, 3, 2],
    [1, 2, 3, 2, 2, 3, 2, 1],
    [0, 1, 2, 3, 3, 2, 1, 0],
    [0, 0, 1, 2, 2, 1, 0, 0],
]


def build_spider_tiles():
    im = Image.open(SRC_IMG).convert("RGBA")
    walk1 = quantize_spider_16x16(im, BOX_WALK1)
    walk2 = quantize_spider_16x16(im, BOX_WALK2)
    wall = rot90_cw_16(walk1)
    spit = quantize_spider_16x16(im, BOX_SPIT)
    return {
        "walk1": (walk1, slice_16x16_tiles(walk1)),
        "walk2": (walk2, slice_16x16_tiles(walk2)),
        "wall": (wall, slice_16x16_tiles(wall)),
        "spit": (spit, slice_16x16_tiles(spit)),
        "web": (WEB_ORB_8X8, gb.encode_tile(WEB_ORB_8X8)),
    }


def _put_r5(chr_mut, bank_dst, tid, tdata):
    assert 0xC0 <= tid <= 0xFF, f"Bad R5 tid 0x{tid:02X}"
    off = bank_dst + (tid - 0xC0) * 16
    chr_mut[off : off + 16] = tdata


def patch_chr_bytes(chr_mut):
    """Patch 1KB bank 217 (R5_ADV_SPIDER) in-place."""
    tiles = build_spider_tiles()
    r5_src = R5_HERO_BASE * 1024
    r5_dst = R5_ADV_SPIDER * 1024

    # 1) Base copy of Hero R5 (55)
    chr_mut[r5_dst : r5_dst + 1024] = chr_mut[r5_src : r5_src + 1024]

    # 2) Copy 4 Portal Vortex OAM tiles ($EC..$EF) from Bank 58 (0xE6..0xE9)
    vtx_src = 58 * 4096 + 0xE6 * 16
    if any(chr_mut[vtx_src : vtx_src + 64]):
        chr_mut[r5_dst + 0x2C * 16 : r5_dst + 0x30 * 16] = chr_mut[vtx_src : vtx_src + 64]

    # 3) Write 17 Spider tiles: Walk1 ($E0..$E3), Walk2 ($E4..$E7), Wall ($F4..$F7),
    #    Jump/Spit ($E8,$E9,$EA,$F8), Web/Fire Web ($F9)
    for i, tid in enumerate((0xE0, 0xE1, 0xE2, 0xE3)):
        _put_r5(chr_mut, r5_dst, tid, tiles["walk1"][1][i])
    for i, tid in enumerate((0xE4, 0xE5, 0xE6, 0xE7)):
        _put_r5(chr_mut, r5_dst, tid, tiles["walk2"][1][i])
    for i, tid in enumerate((0xF4, 0xF5, 0xF6, 0xF7)):
        _put_r5(chr_mut, r5_dst, tid, tiles["wall"][1][i])
    for i, tid in enumerate((0xE8, 0xE9, 0xEA, 0xF8)):
        _put_r5(chr_mut, r5_dst, tid, tiles["spit"][1][i])
    _put_r5(chr_mut, r5_dst, 0xF9, tiles["web"][1])
    return tiles


def main():
    with open(OUT_CHR, "rb") as f:
        data = bytearray(f.read())
    tiles = patch_chr_bytes(data)
    with open(OUT_CHR, "wb") as f:
        f.write(data)
    print(f"Patched Wall Spider (EN_SPIDER=8, 17 tiles) into R5={R5_ADV_SPIDER}")
    chars = ".123"
    for name in ("walk1", "walk2", "wall", "spit", "web"):
        print(f"=== {name} ===")
        for row in tiles[name][0]:
            print("  " + "".join(chars[c] for c in row))


if __name__ == "__main__":
    main()
