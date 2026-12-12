#!/usr/bin/env python3
"""Report PRG bank usage from the ld65 map (answers \"how full is fixed?\").

Usage: python3 tools/bank_sizes.py [build/Bowkai.map]

Fixed PRG3 holds main.c, bank_x.c, adv_decode.c, firebar.c, crt0 startup and
all of neslib: it has no slack for the next feature, so every addition there
must be weighed here first. Prints used/free bytes per 16K bank.
"""

import re
import sys

# Segment -> bank, matching nes.cfg. STUBn are the 16-byte reset vectors.
FIXED_SEGS = {"CODE", "RODATA", "STARTUP", "LOWCODE", "INIT", "ONCE", "DATA", "VECTORS"}
BANK_SEGS = {
    0: {"BANK0", "RODATA0", "STUB0"},
    1: {"BANK1", "RODATA1", "STUB1"},
    2: {"BANK2", "RODATA2", "STUB2"},
    3: {"BANK3", "RODATA3", "STUB3"},
    4: {"BANK4", "RODATA4", "STUB4"},
    5: {"BANK5", "RODATA5", "STUB5"},
    6: {"BANK6", "RODATA6", "STUB6"},
    7: {"BANK7", "RODATA7", "STUB7"},
    8: {"BANK8", "RODATA8", "STUB8"},
    9: {"BANK9", "RODATA9", "STUB9"},
    10: {"BANK10", "RODATA10", "STUB10"},
    11: {"BANK11", "RODATA11", "STUB11"},
    12: {"BANK12", "RODATA12", "STUB12"},
    13: {"BANK13", "RODATA13", "STUB13"},
    14: {"BANK14", "RODATA14", "STUB14"},
}
SWAP_CAP = 0x3FF0  # 16K minus the 16-byte stub window
FIXED_CAP = 0x3FFA  # 16K minus the 6-byte vector table


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else "build/Bowkai.map"
    used = {i: 0 for i in BANK_SEGS}
    fixed = 0
    for line in open(path):
        m = re.match(r"\s+(\w+)\s+Offs=\S+\s+Size=([0-9A-Fa-f]+)", line)
        if not m:
            continue
        seg, size = m.group(1), int(m.group(2), 16)
        if seg in FIXED_SEGS:
            fixed += size
        else:
            for bank, segs in BANK_SEGS.items():
                if seg in segs:
                    used[bank] += size
                    break
    print(f"{'bank':<8}{'used':>8}{'free':>8}  contents")
    worst = 0
    for bank in sorted(used):
        free = SWAP_CAP - used[bank]
        worst = max(worst, used[bank] / SWAP_CAP)
        print(f"PRG{bank:<5}{used[bank]:>8}{free:>8}  {sorted(BANK_SEGS[bank])}")
    free = FIXED_CAP - fixed
    print(f"FIXED  {fixed:>8}{free:>8}  fixed PRG3 (CODE/RODATA/STARTUP/...)")
    print(f"fixed headroom: {free} bytes ({100.0 * free / FIXED_CAP:.1f}% free)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
