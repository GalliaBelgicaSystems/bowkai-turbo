#!/usr/bin/env python3
"""Pin Lua test constants to their C/Python sources so they cannot rot silently.

Checks:
  1. tools/verify_rom.lua `local OFF_* = N` values match the AdvState layout
     in src/game.h (ADV_BASE + struct offset).
  2. tools/verify_rom.lua `SPR_FIREBALL_TILE` matches `#define SPR_FIREBALL`.
  3. tools/verify_rom.lua `FB_OFF` matches tools/adv_gen/validator.py
     `_FIREBAR_OFF`.
  4. The built ROM's bytes at SYM `_fb_off` (fixed PRG3, last 16K bank)
     match `_FIREBAR_OFF`.
  5. The generated collision-class LUT (src/adv_col_lut.h for C,
     src/adv_col_lut.inc for crt0's flat asm table) still matches
     tools/gen_col_lut.py, its single source of truth.
  6. tools/verify_rom.lua `run_boss_defeat` width arguments match
     `adv_stage_cols` in src/adventure_levels.h for the stages they walk into.
  7. Bank discipline: only the fixed-bank wrappers (src/bank_x.c), the BANK4
     decode trampoline (src/adv_decode.c) and the main loop (src/main.c) may
     call `mmc1_set_bank` (crt0.s defines it). The NMI handler and every
     other banked module must never switch banks behind the shadow byte.

Run: python3 tools/check_adv_offsets.py  (also wired into `make test`)
"""

import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fail(msg: str) -> int:
    print(f"OFFSET CHECK FAIL: {msg}")
    return 1


def parse_defines(path: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for line in open(path):
        m = re.match(r"#define\s+(\w+)\s+(0x[0-9A-Fa-f]+|\d+)", line)
        if m:
            out[m.group(1)] = int(m.group(2), 0)
    return out


def adv_state_offsets(game_h: str, defines: dict[str, int]) -> dict[str, int]:
    """Compute AdvState member byte offsets from the struct declaration."""
    text = open(game_h).read()
    m = re.search(r"typedef struct \{(.*?)\} AdvState;", text, re.S)
    assert m, "AdvState not found"
    offs: dict[str, int] = {}
    off = 0
    for line in m.group(1).splitlines():
        line = line.split("//")[0].strip().rstrip(";").strip()
        if not line:
            continue
        # Anchored on purpose: a multi-declarator line ("unsigned int a, b;")
        # or a bitfield would otherwise be counted as a single member and
        # silently shift every later offset. Fail loudly instead.
        mm = re.match(r"(unsigned int|unsigned char|signed char|char|int)\s+([A-Za-z_]\w*)(?:\[(\w+)\])?$", line)
        assert mm, f"unparsed member line (multi-declarator or bitfield?): {line!r}"
        typ, name, arr = mm.group(1), mm.group(2), mm.group(3)
        size = 2 if typ in ("unsigned int", "int") else 1
        if arr:
            size *= defines[arr] if arr in defines else int(arr)
        offs[name] = off
        off += size
    return offs


def main() -> int:
    game_h = os.path.join(REPO_ROOT, "src", "game.h")
    lua = os.path.join(REPO_ROOT, "tools", "verify_rom.lua")
    validator = os.path.join(REPO_ROOT, "tools", "adv_gen", "validator.py")
    labels = os.path.join(REPO_ROOT, "build", "labels.txt")
    rom = os.path.join(REPO_ROOT, "build", "Bowkai.nes")
    lua_text = open(lua).read()

    defines = parse_defines(game_h)
    offs = adv_state_offsets(game_h, defines)

    # 1. OFF_* constants used by the Lua adventure section.
    want = {
        "OFF_PX": offs["px"],
        "OFF_PY": offs["py"],
        "OFF_AP_TYPE": offs["ap_type"],
        "OFF_AP_X": offs["ap_x"],
        "OFF_AP_Y": offs["ap_y"],
        "OFF_CAM_X": offs["cam_x"],
        "OFF_CAM_Y": offs["cam_y"],
        "OFF_HP": offs["hp"],
        "OFF_STAGE": offs["stage"],
        "OFF_CLEAR": offs["clear"],
        "OFF_BOSS_LOCK": offs["boss_lock"],
        "OFF_BOSS_ACTIVE": offs["boss_active"],
        "OFF_BOSS_TYPE": offs["boss_type"],
        "OFF_BOSS_HP": offs["boss_hp"],
        "OFF_BOSS_INV": offs["boss_inv"],
        "OFF_BOSS_TMR": offs["boss_tmr"],
        "OFF_BOSS_X": offs["boss_x"],
        "OFF_LAST_CAM_COL": offs["last_cam_col"],
        "OFF_ROWS": offs["rows"],
        "OFF_COLS": offs["cols"],
        "OFF_BOSS_COL": offs["boss_col"],
        "OFF_BOSS_CAM": offs["boss_cam_x"],
        "OFF_CHK_X": offs["chk_x"],
        "OFF_CHK_Y": offs["chk_y"],
        "OFF_CHK_HIT": offs["chk_hit"],
        "OFF_EN_TYPE": offs["en_type"],
        "OFF_EN_X": offs["en_x"],
        "OFF_EN_Y": offs["en_y"],
        "OFF_EN_VX": offs["en_vx"],
        "OFF_EN_TMR": offs["en_tmr"],
        "OFF_CRACK_CNT": offs["crack_q_cnt"],
        "OFF_CRACK_C": offs["crack_q_c"],
        "OFF_CRACK_R": offs["crack_q_r"],
        "OFF_AH_ACTIVE": offs["ah_active"],
        "OFF_AH_X": offs["ah_x"],
        "OFF_AH_Y": offs["ah_y"],
        "OFF_AH_VX": offs["ah_vx"],
        "OFF_AH_MINX": offs["ah_minx"],
        "OFF_AH_MAXX": offs["ah_maxx"],
        "OFF_BOSS_Y": offs["boss_y"],
        "OFF_BOSS_GND": offs["boss_gnd"],
        "OFF_BOSS_FLOOR_Y": offs["boss_floor_y"],
    }
    for name, expected in want.items():
        # Every definition must agree (the same name may be scoped to a Lua
        # function), so a stale copy cannot hide behind a correct one.
        got = [int(v) for v in re.findall(rf"local {name}\s*=\s*(\d+)", lua_text)]
        if not got:
            return fail(f"{name} not found in verify_rom.lua")
        if [v for v in got if v != expected]:
            return fail(f"{name}: lua={got} game.h={expected}")

    # 1b. Raw `ADV_BASE + N` numeric literals are banned outright: every Lua
    #     access must go through a named OFF_* constant (checked against
    #     game.h above), so a struct change cannot leave a silently wrong
    #     number behind.
    for lit in re.finditer(r"ADV_BASE\s*\+\s*(\d+)\b", lua_text):
        return fail(f"verify_rom.lua: raw ADV_BASE + {lit.group(1)} banned, use a named OFF_* constant")

    # 2. Fireball tile constant.
    m = re.search(r"local SPR_FIREBALL_TILE\s*=\s*(0x[0-9A-Fa-f]+|\d+)", lua_text)
    if not m or int(m.group(1), 0) != defines.get("SPR_FIREBALL", -1):
        return fail("SPR_FIREBALL_TILE does not match game.h SPR_FIREBALL")

    # 3. Lua FB_OFF copy vs validator table.
    m = re.search(r"local FB_OFF\s*=\s*\{([^}]*)\}", lua_text)
    assert m, "FB_OFF not found in lua"
    lua_tab = [int(x) for x in m.group(1).split(",")]
    vtext = open(validator).read()
    mv = re.search(r"_FIREBAR_OFF\s*=\s*\[([^\]]*)\]", vtext)
    assert mv, "_FIREBAR_OFF not found in validator.py"
    py_tab = [int(x) for x in mv.group(1).split(",")]
    if lua_tab != py_tab:
        return fail(f"FB_OFF != _FIREBAR_OFF:\n lua={lua_tab}\n py ={py_tab}")

    # 4. ROM bytes at _fb_off vs validator table (fixed PRG3 = last 16K bank).
    syms: dict[str, int] = {}
    for line in open(labels):
        lm = re.match(r"al\s+([0-9A-Fa-f]+)\s+\.(.+)$", line)
        if lm:
            syms[lm.group(2)] = int(lm.group(1), 16)
    addr = syms.get("_fb_off")
    if addr is None:
        return fail("_fb_off missing from labels.txt (rebuild first?)")
    with open(rom, "rb") as f:
        data = f.read()
    prg_banks = data[4]
    assert prg_banks >= 4, "expected >= 4 PRG banks"
    base = 16 + (prg_banks - 1) * 16384
    rom_off = base + (addr - 0xC000)
    rom_tab = [b if b < 128 else b - 256 for b in data[rom_off:rom_off + 32]]
    if rom_tab != py_tab:
        return fail(f"ROM fb_off != _FIREBAR_OFF:\n rom={rom_tab}\n py ={py_tab}")

    # 5. Generated collision LUT still matches its generator (single source
    #    for crt0's asm table and the three C consumers).
    if REPO_ROOT not in sys.path:
        sys.path.insert(0, REPO_ROOT)
    from tools.gen_col_lut import COL_LUT

    def lut16(pat: str, path: str) -> list[int]:
        m = re.search(pat, open(path).read(), re.S)
        assert m, f"LUT not found in {path}"
        nums = [int(x) for x in re.findall(r"\d+", m.group(1))]
        assert len(nums) == 16, f"{path}: {len(nums)} entries, want 16"
        return nums

    lut_h = lut16(r"adv_col_lut_class\[16\]\s*=\s*\{([^}]*)\}",
                  os.path.join(REPO_ROOT, "src", "adv_col_lut.h"))
    lut_asm = lut16(r"\.byte\s+([0-9,\s]+)",
                    os.path.join(REPO_ROOT, "src", "adv_col_lut.inc"))
    if not (lut_h == lut_asm == COL_LUT):
        return fail(f"generated collision LUTs disagree:\n header={lut_h}\n asm={lut_asm}\n py={COL_LUT}")

    # 6. Boss-defeat walk tests hard-code the next stage's width; those numbers
    #    live in the generated header, so check every call in order.
    levels = open(os.path.join(REPO_ROOT, "src", "adventure_levels.h")).read()
    mc = re.search(r"adv_stage_cols\[\d+\]\s*=\s*\{([^}]*)\}", levels)
    if not mc:
        return fail("adv_stage_cols not found in adventure_levels.h")
    stage_cols = [int(x) for x in mc.group(1).split(",")]
    calls = re.findall(r"run_boss_defeat\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", lua_text)
    if len(calls) != len(stage_cols) - 2:
        return fail(f"{len(calls)} run_boss_defeat calls, expected {len(stage_cols) - 2}")
    for i, (_py, _type, cols) in enumerate(calls, start=1):
        if int(cols) != stage_cols[i]:
            return fail(
                f"run_boss_defeat call {i} uses cols={cols}, but adv_stage_cols[{i}] = {stage_cols[i]}"
            )

    # 7. Bank discipline: mmc1_set_bank may only be *called* from the
    #    allow-list below (definition + one reset-time init live in crt0.s).
    #    Anything else -- especially the NMI handler in neslib.sinc -- would
    #    corrupt the mmc1_bank shadow mid-frame.
    allowed_callers = {"bank_x.c", "adv_decode.c", "main.c"}
    src_dir = os.path.join(REPO_ROOT, "src")
    for fname in sorted(os.listdir(src_dir)):
        if not fname.endswith((".c", ".s")) or fname in allowed_callers:
            continue
        text = open(os.path.join(src_dir, fname)).read()
        if fname == "crt0.s":
            if len(re.findall(r"jsr\s+_mmc1_set_bank", text)) > 1:
                return fail("crt0.s: more than the single reset-time mmc1_set_bank call")
            continue
        if re.search(r"mmc1_set_bank\s*\(", text):
            return fail(f"src/{fname}: mmc1_set_bank call outside the bank-switch allow-list")
    neslib = open(os.path.join(REPO_ROOT, "neslib.sinc")).read()
    if re.search(r"mmc1", neslib, re.I):
        return fail("neslib.sinc: NMI library must never touch MMC1")

    print(f"offset check OK: {len(want)} OFFs, SPR_FIREBALL=0x{defines['SPR_FIREBALL']:02X}, "
          f"FB_OFF==validator==ROM({_fb_off_addr(addr)}), collision LUT==generator, "
          f"boss widths==adv_stage_cols, bank discipline OK")
    return 0


def _fb_off_addr(addr: int) -> str:
    return f"${addr:04X}"


if __name__ == "__main__":
    sys.exit(main())
