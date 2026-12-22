# AGENTS.md — Bowkai Turbo (NES / MMC3)

Concise engineering notes and hard-won gotchas for working on this repository.

## Environment & Verification

- Always run builds, Python tools, `fceux`, and `Mesen` inside `nix develop --command ...`.
- Standard build & budget check:
  ```bash
  nix develop --command bash -c 'make && make dist && make size && python3 tools/check_adv_offsets.py'
  ```
- Inspect RAM segment bounds in `build/Bowkai.map`:
  - `ZEROPAGE` must stay `<= $0100`
  - `BSS` starts at `$0300` and shares RAM with the `$00C0` C stack (ends before `$07DE` / `$0800`)
  - `ADV_BSS` (`WRAM_BSS`) starts at `$7D14` and must stay `<= $8000`
- Headless tests:
  - `HOME=/tmp/fceux-home make test` — runs `check_adv_offsets.py`, `check_gen_determinism.py`, and `tools/verify_rom.lua`. Setting a writable `HOME` with `SDL.OpenGL = 0` in `$HOME/.fceux/fceux.cfg` avoids Qt/GLX crashes under `xvfb-run`.
  - `make test-mesen` — builds `build/Bowkai-mesen.nes` and verifies tall-stage PPU/scroll integrity (`MS MESEN-PASS`, `skewMismatch=0`).
  - Note: `tools/verify_rom.lua` writes to `screenshots/` in-place; run `git checkout -- screenshots/` if you don't intend to commit updated captures.
- Benchmark & Ice-stage debug scripts in `tools/bench/` (all resolve symbols dynamically from `build/labels.txt` and write logs to `build/`):
  - `profile_all_ice.lua` — 6-stage cycle, VBlank overrun, and diagonal scroll-clamp profiler (Stages 4-1 through 6-2).
  - `profile_micro.lua` — per-bank, NMI/IRQ, and sub-function micro-profiler (Stages 5-2 and 6-1).
  - `verify_stage5_ice_slopes.lua` — Stage 5-1 slippery ice-top slopes and 4-block Drill gate check.
  - `verify_stage6.lua` — Stage 6-1/6-2 Drill/Prism puzzles, 4-saw elevator shaft, and Raijin lock check.
  - `verify_dynamic_streaming.lua` — dynamic entity streaming and 12-slot hazard pool check.
  - Run any of them via:
    ```bash
    nix develop --command bash -c 'HOME=/tmp/fceux-home QT_QPA_PLATFORM=xcb SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a fceux --sound 0 --loadlua tools/bench/<script>.lua build/Bowkai.nes'
    ```
- Always keep `dist/Bowkai.nes` in sync with `build/Bowkai.nes` (`make dist`) when finishing ROM work.

## 6502 / cc65 Gotchas

- **Z-flag clobber before `rts`:** In `crt0.s`, always put `ldx #0` **before** loading the return value in `A` (`ldx #0; lda #1; rts`), never `lda #1; ldx #0; rts`. Assembly callers that `jsr` a `__fastcall__` helper and immediately branch with `beq`/`bne` will otherwise always see `Z=1` (from `ldx #0`).
- **Avoid cc65 software-stack locals and multi-arg calls in hot loops:** Use `static` vars, `#pragma bss-name (push, "ZEROPAGE")` pools (shared only across non-overlapping sequential calls), or single-byte `__fastcall__` args. This saves both CPU cycles and tight PRG bytes.
- **Keep `ca65` branches in range:** When adding ASM to `crt0.s` (`BANK1`, `BANK2`, `BANK5`, `BANK6`, `BANK13`, `BANK14`), prefer inverted short branches over `jmp` when targets exceed 127 bytes.
- **Zero-page & `ADV_BSS` are nearly full:** Before adding variables, check `build/Bowkai.map` and `make size` (`FIXED`, `PRG1`, `PRG10`, `PRG13` have the least headroom). Reuse idle ZP pools (e.g., multiplayer bot ZP inside Adventure `BANK6`, `vram_buf` during stage loading in `BANK2`).

## Performance & NTSC Frame Budget

- Main-loop CPU budget between `ppu_wait_nmi()` return and VBlank NMI is **~27,300 cycles**. Exceeding it even slightly triggers a mid-frame NMI (~2,400–2,750 cycles) and causes visible lag / 30fps drops.
- **Do not cut visuals, sprites, enemies, hazards, or animations to hit 60 FPS.** Get gains from:
  - Moving per-frame hot loops into pure 6502 ASM in their owning bank (`crt0.s`) and avoiding cross-bank switches on common frames (e.g., in-bank `BANK1` slope probe, in-bank `BANK2` Torii occlusion).
  - Pre-culling off-screen entities using cheap 8-bit tile-column math before 16-bit math.
  - Gating optional per-frame bank calls on active-content bitmasks (e.g., `adv_ext_mask` for `EXT_GEYSER`, `EXT_ONI`, `EXT_SKEL`, `EXT_PUP`; `adv_b13_mask` for `BANK13`/`BANK6`).
  - Staggering rare 1-frame spikes (e.g., streaming, HUD updates, Oni/Archer/Ninja AI ticks, simultaneous crumble triggers) so heavy work doesn't collide on the same frame.
- **Diagonal tall-stage scrolling:** Vertical row streaming has 0-tile slack while horizontal column streaming has 2-tile (16px) slack. Prioritize pending Y rows inside the horizontal slack window to avoid vertical scroll-clamp stalls.
- **When profiling in Lua:** Pin `adv.hp` if testing continuous movement across dense rooms (pit damage bypasses `p_invuln`), and note that `BANK9` music tracks are heavier than `BANK7` tracks — Stage 6-1 is the worst-case stress test.

## Architecture & Invariants

- **Collision class constants (`src/game.h`):** `COL_EMPTY=0`, `COL_PORTAL=1`, `COL_ONEWAY=2`, `COL_SPIKE=3`, `COL_SOLID=4`, `COL_CRACKED=5`. Double-check immediate compares in `crt0.s` against these values (`cmp #2` for `COL_ONEWAY`, not `#3`).
- **`_fast_adv_oni_oam_b9` dual role:** Renders both `EN_ONI` (7) and `EN_SKEL` (6, Shield Skeleton). Any gate around `bank_call_b9(5)` must check `EXT_ONI | EXT_SKEL` (plus `EXT_PUP`).
- **Hardcoded RAM offsets:** `crt0.s` and Lua verification scripts reference `AdvState` (`$7C00`) offsets directly, and `tools/verify_mesen.lua` relies on the link order in `Makefile` matching `build/labels.txt`. Always run `python3 tools/check_adv_offsets.py` after struct or `crt0.s` changes.
- **Dynamic streaming:** When adding/changing entities in `src/adv_stream_b4.c` or `src/adv_celeste_b13.c`, keep `adv_ext_mask` and `adv_b13_mask` synchronized on load, spawn, and despawn.
- **Never edit level JSONs** (e.g., `adventure/stage_4_z1.json` or others) unless the user explicitly asks.
