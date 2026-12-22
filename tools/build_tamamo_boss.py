#!/usr/bin/env python3
"""Rebuild Stage 4 Boss Tamamo-no-Mae (48x48 poses 20..28 + 24x16 extended frost whip tip)
from assets/reference/tamamo-no-mae.png into assets/tiles.chr and src/boss48_data.h.

Pose mapping (MMC3 R4 1KB banks 132..140, matching BOSS48_R4_BASE=112 + 20..28):
  20: B48_FOX_R1     (RUN 1)
  21: B48_FOX_R2     (RUN 2)
  22: B48_FOX_R3     (RUN 3)
  23: B48_FOX_R4     (RUN 4)  -- full 4-frame fluid gallop!
  24: B48_FOX_JUP    (JUMP 1) -- rising leap
  25: B48_FOX_JDN    (JUMP 3) -- descending pounce
  26: B48_FOX_WHIP1  (ATTACK 1: crouched tails-flared windup / Kitsunebi cast)
  27: B48_FOX_WHIP2  (ATTACK 2: giant tail coiled overhead)
  28: B48_FOX_WHIP3  (TAIL WHIP: body 0..47 + Bank 8 SPR_FOX_WHIP_TIP 0xF0..0xF5 24x16 frost spark!)
"""

import os
import re
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_PATH = os.path.join(REPO_ROOT, "assets", "reference", "tamamo-no-mae.png")
TILES_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")
BOSS48_H = os.path.join(REPO_ROOT, "src", "boss48_data.h")

BOSS48_R4_BASE = 112
FOX_START_IDX = 20
BASE_SCALE = 48.0 / 515.0

FOX_POSES = [
    ("B48_FOX_R1",    (118,  320,  647,  518), "bottom"),
    ("B48_FOX_R2",    (760,  308, 1285,  514), "bottom"),
    ("B48_FOX_R3",    (1393, 324, 1933,  518), "bottom"),
    ("B48_FOX_R4",    (2040, 313, 2567,  517), "bottom"),
    ("B48_FOX_JUP",   (115,  680,  618,  947), "center"),
    ("B48_FOX_JDN",   (1399, 678, 1875,  947), "center"),
    ("B48_FOX_WHIP1", (141, 1146,  630, 1411), "bottom"),
    ("B48_FOX_WHIP2", (804, 1114, 1245, 1411), "bottom"),
    ("B48_FOX_WHIP3", (1414, 1092, 1998, 1411), "whip"),
]


def encode_tile(grid8: list[list[int]]) -> bytes:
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


def quantize_tamamo_grid(im: Image.Image, box: tuple[int, int, int, int], align: str) -> list[list[int]]:
    sub = im.crop(box)
    sw, sh = sub.size
    spx = sub.load()
    if align == "whip":
        gw, gh = 72, 48
        scale = min(64.0 / sw, 40.0 / sh, BASE_SCALE * 1.09)
        nw = max(1, min(gw, int(round(sw * scale))))
        nh = max(1, min(gh, int(round(sh * scale))))
        ox = 5
        oy = gh - nh
    else:
        gw, gh = 48, 48
        scale = min(48.0 / sw, 46.0 / sh, BASE_SCALE * 1.05)
        nw = max(1, min(gw, int(round(sw * scale))))
        nh = max(1, min(gh, int(round(sh * scale))))
        ox = (gw - nw) // 2
        oy = (gh - nh) if align == "bottom" else (gh - nh) // 2

    grid = [[0] * gw for _ in range(gh)]
    for ty in range(nh):
        y0 = int(ty * sh / nh)
        y1 = max(y0 + 1, int((ty + 1) * sh / nh))
        for tx in range(nw):
            x0 = int(tx * sw / nw)
            x1 = max(x0 + 1, int((tx + 1) * sw / nw))
            cnt = [0, 0, 0, 0]
            for sy in range(y0, min(sh, y1)):
                for sx in range(x0, min(sw, x1)):
                    r, g, b, a = spx[sx, sy]
                    if a < 128:
                        cnt[0] += 1
                    else:
                        lum = 0.299 * r + 0.587 * g + 0.114 * b
                        if lum < 56:
                            cnt[1] += 1
                        elif lum >= 158:
                            cnt[3] += 1
                        else:
                            cnt[2] += 1
            fg = cnt[1] + cnt[2] + cnt[3]
            tot = fg + cnt[0]
            if fg * 3 < tot:
                continue
            if cnt[3] * 3 >= fg and cnt[3] >= cnt[1]:
                v = 3
            elif cnt[1] * 3 >= fg:
                v = 1
            elif cnt[2] >= cnt[1] and cnt[2] >= cnt[3]:
                v = 2
            elif cnt[3] >= cnt[1]:
                v = 3
            else:
                v = 1
            grid[oy + ty][ox + tx] = v
    return grid


def grid48_to_bank_and_attrs(grid: list[list[int]]) -> tuple[bytes, list[int]]:
    tiles = []
    attrs = []
    empty = bytes(16)
    for tr in range(6):
        for tc in range(6):
            g8 = [grid[tr * 8 + py][tc * 8 : tc * 8 + 8] for py in range(8)]
            nz = sum(1 for row in g8 for v in row if v != 0)
            if nz < 2:
                tiles.append(empty)
                attrs.append(0xFF)
            else:
                tiles.append(encode_tile(g8))
                attrs.append(0x01)  # Pal 1: Black / Ice-Blue (0x21 on Stage 4) / White
    bank = b"".join(tiles)
    bank += b"\x00" * (1024 - len(bank))
    return bank, attrs


def build_tamamo_assets() -> tuple[list[bytes], list[list[int]], list[bytes]]:
    im = Image.open(REF_PATH).convert("RGBA")
    banks_1k: list[bytes] = []
    attrs_list: list[list[int]] = []
    whip_tip_tiles: list[bytes] = []
    for name, box, align in FOX_POSES:
        grid = quantize_tamamo_grid(im, box, align)
        bank, attrs = grid48_to_bank_and_attrs(grid)
        banks_1k.append(bank)
        attrs_list.append(attrs)
        if align == "whip":
            # Slice 24x16 extended frost-spark whip tip at x=48..71, y=20..35 -> Bank 8 0xF0..0xF5
            for r in range(2):
                for c in range(3):
                    g8 = [grid[20 + r * 8 + py][48 + c * 8 : 48 + (c + 1) * 8] for py in range(8)]
                    whip_tip_tiles.append(encode_tile(g8))
    return banks_1k, attrs_list, whip_tip_tiles


def update_boss48_header(attrs_list: list[list[int]]) -> None:
    with open(BOSS48_H, "r", encoding="utf-8") as f:
        text = f.read()

    # Replace macro definitions for indices 20..28
    old_macros = [
        "#define B48_FOX_R1           20",
        "#define B48_FOX_R2           21",
        "#define B48_FOX_JUP          22",
        "#define B48_FOX_JDN          23",
        "#define B48_FOX_SGND         24",
        "#define B48_FOX_SAIR         25",
        "#define B48_FOX_WHIP1        26",
        "#define B48_FOX_WHIP2        27",
        "#define B48_FOX_WHIP3        28",
    ]
    new_macros = [f"#define {name:20s} {FOX_START_IDX + i}" for i, (name, _, _) in enumerate(FOX_POSES)]
    old_block = "\n".join(old_macros)
    new_block = "\n".join(new_macros)
    if old_block in text:
        text = text.replace(old_block, new_block, 1)

    # Replace attr rows 20..28
    for i, ((name, _, _), attr36) in enumerate(zip(FOX_POSES, attrs_list)):
        idx = FOX_START_IDX + i
        row_s = ", ".join(f"0x{a:02X}" for a in attr36)
        new_line = f"    {{ {row_s} }}, /* {idx}: {name} */"
        pat = rf"^    \{{ [^}}]+ \}}, /\* {idx}: [^*]+ \*/$"
        text, n = re.subn(pat, new_line, text, flags=re.MULTILINE)
        assert n == 1, f"Failed to update boss48_attr row {idx} in {BOSS48_H}"

    with open(BOSS48_H, "w", encoding="utf-8") as f:
        f.write(text)


def main() -> None:
    banks_1k, attrs_list, whip_tip_tiles = build_tamamo_assets()
    with open(TILES_CHR, "rb") as f:
        chr_mut = bytearray(f.read())

    # Patch R4 1KB pose banks 132..140
    for i, bank in enumerate(banks_1k):
        off = (BOSS48_R4_BASE + FOX_START_IDX + i) * 1024
        chr_mut[off : off + 1024] = bank

    # Patch Bank 8 (4KB) SPR_FOX_WHIP_TIP (0xF0..0xF5)
    b8_base = 8 * 4096
    for i, raw in enumerate(whip_tip_tiles):
        tid = 0xF0 + i
        chr_mut[b8_base + tid * 16 : b8_base + (tid + 1) * 16] = raw

    with open(TILES_CHR, "wb") as f:
        f.write(chr_mut)

    update_boss48_header(attrs_list)
    oam_counts = [sum(1 for a in a36 if a != 0xFF) for a36 in attrs_list]
    print(f"Patched Tamamo-no-Mae 9 poses (1KB banks 132..140, avg {sum(oam_counts)/len(oam_counts):.1f} OAM/pose) + Bank 8 SPR_FOX_WHIP_TIP (0xF0..0xF5)")


if __name__ == "__main__":
    main()
