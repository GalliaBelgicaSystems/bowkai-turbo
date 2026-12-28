#!/usr/bin/env python3
"""
Patch 32x32 Blue Ice Oni Miniboss (EN_ONI = 7) animated sprites into assets/tiles.chr:
  - R3_ADV_ICE_ONI = 1KB bank 247 (copy of R3_ADV_ICE bank 246):
      $60..$6F (16 tiles; replaces unused Wanyudo slot on zones with EN_ONI)
  - R5_ADV_ICE_ONI = 1KB bank 250 (copy of Hero traversal R5 bank 55):
      $E0..$EA (11 tiles; replaces unused tall-HUD digit/ammo slots)
      $C0..$C2 (3 tiles; replaces unused Enemy Archer slots on zones with EN_ONI)

Total: 30 tiles = Pose 0 (oni_1.png, Walk 1, 15 non-empty tiles) +
                  Pose 1 (oni_3.png, Walk 2 / Club Swing, 15 non-empty tiles).
Both poses face RIGHT in CHR (H-flipped via OAM_FLIP_H when facing LEFT) and
render with SPR Pal 1 (0x0F Black outline, 0x21 Glacial Ice Blue, 0x30 Snow White).
"""
import os
import sys
from PIL import Image

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SENGOKU_DIR = os.path.join(REPO_ROOT, "assets", "sengoku_bosses")
OUT_CHR = os.path.join(REPO_ROOT, "assets", "tiles.chr")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_bosses48 as gb  # noqa: E402

R3_ADV_ICE = 246
R3_ADV_ICE_ONI = 247
R3_ADV_ICE_ONI_ATK = 254
R5_HERO_BASE = 55
R5_ADV_ICE_ONI = 250
R5_ADV_ICE_ONI_ATK = 255
R3_ADV_SKEL = 216
R5_ADV_ICE_SKEL = 251

# Exact 30 PT1 tile indices allocated to Blue Ice Oni (16 in R3 + 14 in R5)
ONI_SLOTS = (
    [0x60 + i for i in range(16)]
    + [0xE0 + i for i in range(11)]
    + [0xC0, 0xC1, 0xC2]
)


def quantize_blue_oni_32x32(im):
    """Quantize RGBA oni_*.png into a 32x32 2-bit grid (0=trans, 1=black, 2=ice-blue, 3=white)."""
    sub = gb.tight_crop_rgba(im, None, strip_white=True)
    rg = gb.resample_rgba_to_box(sub, 32, 32, align="bottom", flip_h=False, strip_white=True)
    grid = [[0] * 32 for _ in range(32)]
    for y in range(32):
        for x in range(32):
            v = rg[y][x]
            if v is None:
                continue
            r, g, b = v[0], v[1], v[2]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 72:
                grid[y][x] = 1  # Jet black outline/hair/shading
            elif (lum > 168 and (r - g) < 55) or (r > 175 and g > 135 and b < 115):
                grid[y][x] = 3  # Pure white horns, fangs, eyes, tiger-pelt, club glint
            else:
                grid[y][x] = 2  # Glacial ice-blue body & spiked kanabo club
    return grid


def build_oni_tiles_and_luts(poses=("oni_1.png", "oni_3.png")):
    """Return (slot_bytes_dict, luts) where luts is 2x16 tile IDs (0xFF = blank skip)."""
    slot_bytes = {}
    luts = []
    si = 0
    for fn in poses:
        im = Image.open(os.path.join(SENGOKU_DIR, fn)).convert("RGBA")
        grid = quantize_blue_oni_32x32(im)
        lut = []
        for ty in range(4):
            for tx in range(4):
                sub8 = [grid[ty * 8 + dy][tx * 8 : tx * 8 + 8] for dy in range(8)]
                if any(sub8[r][c] != 0 for r in range(8) for c in range(8)):
                    assert si < len(ONI_SLOTS), f"Exceeded {len(ONI_SLOTS)} Blue Oni tile slots!"
                    tid = ONI_SLOTS[si]
                    si += 1
                    slot_bytes[tid] = gb.encode_tile(sub8)
                    lut.append(tid)
                else:
                    lut.append(0xFF)
        luts.append(lut)
    return slot_bytes, luts


def _patch_oni_pair(chr_mut, r3_bank, r5_bank, slot_bytes):
    r3_src = R3_ADV_ICE * 1024
    r3_dst = r3_bank * 1024
    chr_mut[r3_dst : r3_dst + 1024] = chr_mut[r3_src : r3_src + 1024]

    r5_src = R5_HERO_BASE * 1024
    r5_dst = r5_bank * 1024
    chr_mut[r5_dst : r5_dst + 1024] = chr_mut[r5_src : r5_src + 1024]

    for tid, tdata in slot_bytes.items():
        if 0x40 <= tid < 0x80:
            off = r3_dst + (tid - 0x40) * 16
        elif 0xC0 <= tid <= 0xFF:
            off = r5_dst + (tid - 0xC0) * 16
        else:
            raise ValueError(f"Unexpected Blue Oni tile slot 0x{tid:02X}")
        chr_mut[off : off + 16] = tdata


def _sample_rgba_8x8(src_im, box, t1_frac=0.36, t2_frac=0.72):
    crop = src_im.crop(box).resize((8, 8), Image.Resampling.BOX)
    px = crop.load()
    opaque = [
        0.299 * px[x, y][0] + 0.587 * px[x, y][1] + 0.114 * px[x, y][2]
        for y in range(8) for x in range(8) if px[x, y][3] >= 96
    ]
    lo, hi = (min(opaque), max(opaque)) if opaque else (0.0, 255.0)
    span = max(1.0, hi - lo)
    grid = [[0] * 8 for _ in range(8)]
    for y in range(8):
        for x in range(8):
            r, g, b, a = px[x, y]
            if a < 96:
                continue
            f = (0.299 * r + 0.587 * g + 0.114 * b - lo) / span
            if f < t1_frac:
                grid[y][x] = 1
            elif f < t2_frac:
                grid[y][x] = 2
            else:
                grid[y][x] = 3
    return grid


def build_gondola_tiles():
    """Extract clean wheeled gondola end-cap ($4E) & center beam ($4F) from assets/gizmo_sprites.png."""
    gizmo_im = Image.open(os.path.join(REPO_ROOT, "assets", "gizmo_sprites.png")).convert("RGBA")
    return (
        gb.encode_tile(_sample_rgba_8x8(gizmo_im, (0, 0, 213, 255))),
        gb.encode_tile(_sample_rgba_8x8(gizmo_im, (226, 0, 440, 213))),
    )


def patch_chr_bytes(chr_mut):
    """Patch R3_ADV_ICE_ONI/R5_ADV_ICE_ONI (walk), R3_ADV_ICE_ONI_ATK/R5_ADV_ICE_ONI_ATK (wind/slam),
    and unified wheeled gondola tiles ($4E/$4F) across all Adventure traversal R3 banks."""
    plat_end, plat_mid = build_gondola_tiles()
    # Patch $4E/$4F into 4KB Hero traversal banks (13, 21, 22, 23; MP Bank 19 untouched!)
    for bank4k in (13, 21, 22, 23):
        base = bank4k * 4096
        chr_mut[base + 0x4E * 16 : base + 0x4F * 16] = plat_end
        chr_mut[base + 0x4F * 16 : base + 0x50 * 16] = plat_mid
    # Patch local $0E/$0F ($4E/$4F) into 1KB biome R3 banks (183, 216, 246) BEFORE copying 246 -> 247/254!
    for bank1k in (183, 216, 246):
        base = bank1k * 1024
        chr_mut[base + 0x0E * 16 : base + 0x0F * 16] = plat_end
        chr_mut[base + 0x0F * 16 : base + 0x10 * 16] = plat_mid

    walk_bytes, walk_luts = build_oni_tiles_and_luts(("oni_1.png", "oni_3.png"))
    atk_bytes, atk_luts = build_oni_tiles_and_luts(("oni_6.png", "oni_7.png"))

    r5_src = R5_HERO_BASE * 1024
    r5_dst = R5_ADV_ICE_ONI * 1024
    r5_atk_dst = R5_ADV_ICE_ONI_ATK * 1024

    _patch_oni_pair(chr_mut, R3_ADV_ICE_ONI, R5_ADV_ICE_ONI, walk_bytes)
    _patch_oni_pair(chr_mut, R3_ADV_ICE_ONI_ATK, R5_ADV_ICE_ONI_ATK, atk_bytes)

    # 4) Patch 16x8 lance tiles (facing LEFT; H-flipped for RIGHT) into R3_ADV_SKEL (216) $60/$61
    #    before copying 0x20..0x27 -> R5_ADV_ICE_SKEL (251) $E0..$E7. Walk0 is unused since EN_SKEL is stationary.
    lance_tip = [
        [0, 0, 0, 0, 0, 0, 1, 1],
        [0, 0, 0, 0, 1, 1, 3, 1],
        [0, 0, 1, 1, 3, 3, 3, 1],
        [1, 1, 3, 3, 3, 3, 3, 3],
        [1, 1, 3, 3, 3, 3, 3, 3],
        [0, 0, 1, 1, 3, 3, 3, 1],
        [0, 0, 0, 0, 1, 1, 3, 1],
        [0, 0, 0, 0, 0, 0, 1, 1],
    ]
    lance_shaft = [
        [0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2, 2, 2, 2],
        [1, 1, 1, 1, 1, 1, 1, 1],
        [0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0],
    ]
    skel_r5_dst = R5_ADV_ICE_SKEL * 1024
    skel_r3_src = R3_ADV_SKEL * 1024
    chr_mut[skel_r3_src + 0x20 * 16 : skel_r3_src + 0x21 * 16] = gb.encode_tile(lance_tip)
    chr_mut[skel_r3_src + 0x21 * 16 : skel_r3_src + 0x22 * 16] = gb.encode_tile(lance_shaft)

    # Build R5_ADV_ICE_SKEL (bank 251) = Hero R5 (55) + Shield Skeleton 4 poses from R3_ADV_SKEL (216)
    #    Lance ($60..$61) -> $E0..$E1, Brace ($68..$6B) -> $F4..$F7, Thrust ($6C..$6F) -> $E8..$EB
    #    Preserves $C0..$C7 (Skeleton Archer!), $C8..$DF (all special arrows), $EC..$F3 (bomb VFX), & $FA..$FF (prism/puff)!
    chr_mut[skel_r5_dst : skel_r5_dst + 1024] = chr_mut[r5_src : r5_src + 1024]
    # Walk 0 & Walk 1: R3 local 0x20..0x27 ($60..$67) -> R5 local 0x20..0x27 ($E0..$E7)
    chr_mut[skel_r5_dst + 0x20 * 16 : skel_r5_dst + 0x28 * 16] = chr_mut[skel_r3_src + 0x20 * 16 : skel_r3_src + 0x28 * 16]
    # Brace: R3 local 0x28..0x2B ($68..$6B) -> R5 local 0x34..0x37 ($F4..$F7)
    chr_mut[skel_r5_dst + 0x34 * 16 : skel_r5_dst + 0x38 * 16] = chr_mut[skel_r3_src + 0x28 * 16 : skel_r3_src + 0x2C * 16]
    # Thrust: R3 local 0x2C..0x2F ($6C..$6F) -> R5 local 0x28..0x2B ($E8..$EB)
    chr_mut[skel_r5_dst + 0x28 * 16 : skel_r5_dst + 0x2C * 16] = chr_mut[skel_r3_src + 0x2C * 16 : skel_r3_src + 0x30 * 16]

    # 5) Pack the 4 swirling Portal Vortex OAM tiles ($EC..$EF) from Bank 58 (0xE6..0xE9)
    #    into R5_ADV_ICE_ONI (250), R5_ADV_ICE_ONI_ATK (255), and R5_ADV_ICE_SKEL (251), matching R5 bank 252.
    vtx_src = 58 * 4096 + 0xE6 * 16
    if any(chr_mut[vtx_src : vtx_src + 64]):
        chr_mut[r5_dst + 0x2C * 16 : r5_dst + 0x30 * 16] = chr_mut[vtx_src : vtx_src + 64]
        chr_mut[r5_atk_dst + 0x2C * 16 : r5_atk_dst + 0x30 * 16] = chr_mut[vtx_src : vtx_src + 64]
        chr_mut[skel_r5_dst + 0x2C * 16 : skel_r5_dst + 0x30 * 16] = chr_mut[vtx_src : vtx_src + 64]

    return walk_luts + atk_luts


def main():
    with open(OUT_CHR, "rb") as f:
        data = bytearray(f.read())
    luts = patch_chr_bytes(data)
    with open(OUT_CHR, "wb") as f:
        f.write(data)
    print(f"Patched Blue Ice Oni (32x32, 4 poses) into walk R3={R3_ADV_ICE_ONI}/R5={R5_ADV_ICE_ONI}, atk R3={R3_ADV_ICE_ONI_ATK}/R5={R5_ADV_ICE_ONI_ATK}")
    for idx, lut in enumerate(luts):
        print(f"  Pose {idx}: " + ", ".join(f"0x{t:02X}" for t in lut))


if __name__ == "__main__":
    main()
