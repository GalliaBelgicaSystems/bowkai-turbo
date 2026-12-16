# BOWKAI TURBO

**BOWKAI TURBO** is an 8-bit NES local-multiplayer archery arena game (`256x240` NTSC) built natively for the NES hardware target using **cc65** and **NESlib** (MMC1 / Mapper 1). Heavily inspired by [**TowerFall Ascension**](https://www.towerfall-game.com/) by Maddy Makes Games, it brings fast couch-multiplayer archery to NES hardware with two-button controls, 8-direction aiming, **Turbo Dash** dodge bursts, **Turbo Counter-Arrows** on parry, **Sudden Death Turbo Overtime**, and Japanese-inspired arenas at a steady 60.0 FPS.

![BOWKAI 4-CPU gameplay in Torii Shrine](screenshots/gameplay.gif)
*4-player CPU-only match (`BOTS: HARD`) in `TORII SHRINE` — running natively on NES hardware at 60.0 FPS.*

## Features

- **Game Modes (`FFA`, `TEAMS 2V2`, `TRIALS`):**
  - **Free-For-All (`FFA`):** Classic 2–4 archer last-standing rounds (`FIRST TO 3` or `FIRST TO 5`).
  - **2v2 Teams (`TEAMS 2V2`):** `P1+P3` vs `P2+P4` with friendly-fire arrow & headstomp protection.
  - **Trials Time Attack (`TRIALS`):** Solo 6-target course (`MAX_TARGETS = 6`) with live HUD countdown timer and clear time tracking.
- **Match Variants (`RULES`):** `CLASSIC`, `WINGS UP` (everyone starts with Tengu Wings), `SHIELDS` (everyone starts with Mirror Shield), `BOMBS` (starting quiver loaded with Bomb Arrows), and `ONE-SHOT` (1-arrow quiver limit).
- **Two-Button Archery & TowerFall Tech:**
  - 8-direction bow aiming via D-pad (`E, NE, N, NW, W, SW, S, SE`).
  - Quiver limit of `MAX_AMMO = 3` arrows per player (or `1` in `ONE-SHOT`); fired arrows stick into walls/platforms for recovery, and eliminated archers drop their remaining quiver arrows onto the stage.
  - **Mid-Air Arrow Clashes:** Flying arrows colliding in mid-air deflect in a spark burst (`SFX_CLANG`).
  - **Arrow Catching & Turbo Counter-Arrows:** Pressing **B** opens a `CATCH_FRAMES = 12` frame parry window that catches incoming enemy arrows into your quiver, resets your dash cooldown, and upgrades your next shot into a high-velocity zero-gravity **Turbo Counter-Arrow** (`ARR_BOLT`).
  - **Turbo Dash, Dash-Cancel & Hyper-Jump:** Double-tap Left/Right for a `3.375 px/frame` zero-gravity horizontal burst with spark trails that dodges arrows (`p_dash >= 3`), dash-cancels an active bow draw (`u_draw = 0`), or chains into a ground **Hyper-Jump** carrying dash speed into the air.
  - **Crouch / Ducking (`Down`):** Holding **Down** while grounded ducks low, shrinking the archer's top arrow hurtbox by `5 px`.
  - **Sudden Death Overtime & Revenge Ghosts:** Rounds lasting past 12s (`TURBO`) / 15s (`NORMAL`) enter **Turbo Overtime**: faster BGM tempo, 2× shuriken speed, faster powerup respawns, emergency quiver refill, and lethal **Revenge Ghosts** spawned by eliminated archers.
  - **Final-Kill Slow-Mo & Post-Match Awards:** Final eliminations play in dramatic half-speed slow-mo, and match champions earn a TowerFall title badge (`STOMPER`, `CATCH KING`, `SHARPSHOOTER`, `TRIGGER HAPPY`, or `SURVIVOR`).
- **6 Arenas (`CYCLE ALL` supported) & Interactive Tiles:**
  1. `BAMBOO DOJO` — Pagoda room with shoji windows, foliage stalks, and multi-tier bridges.
  2. `TORII SHRINE` — Sanctuary with torii gates, floor spikes, vertical wrap gap, and a patrolling hazard.
  3. `ONI FORTRESS` — Twin-tower stronghold with **Destructible Cracked Stone** (`*` blocks shattered by arrows or Bomb blasts), ceiling & floor spikes, vertical wrap shafts, and dual patrolling hazards.
  4. `MISTY PEAKS` — Floating cliff islands above an open sky/abyss vertical wrap chasm with a mid-gap patrolling hazard.
  5. `CLOUD TEMPLE` — Twin wrap corridors with a linked **Warp Portal** pair (`O` tiles teleporting both archers and arrows across the chamber) and a vertical hazard.
  6. `SHADOW KEEP` — Steep twin keep with spike trenches, vaulted treasure ledges, and intersecting horizontal & vertical patrolling hazards.
- **TowerFall-Inspired Powerups (`MAX_PUPS = 2` pedestals per arena):** See [Powerups](#powerups) below (8 randomized chest drops).
- **Original 2A03 APU Audio:** Custom Japanese pentatonic BGM (`BGM_TITLE`, `BGM_BATTLE`, `BGM_VICTORY`) and 19 synthesized SFX (`SFX_JUMP`–`SFX_CLANG`, including `SFX_PORTAL`, `SFX_BREAK`, `SFX_CLANG`).
- **Boot & Title Sequence:** Gallia Belgica Systems boot splash screen (`STATE_SPLASH`), beveled **BOWKAI TURBO** title screen (`STATE_TITLE`), flicker-free 12-row Match Setup lobby (`STATE_MENU`), pause menu, and instant rematch (`START`) or menu return (`SELECT`).

## Powerups

Each arena features **`MAX_PUPS = 2`** rotating pedestals placed via the [Arena Editor](tools/level_editor/). When respawning, a **Treasure Chest** telegraph appears just before opening into a random powerup (~4 seconds cooldown, or ~2 seconds during **Turbo Overtime**).

| Sprite | Powerup | Constant | Effect |
|---|---|---|---|
| ![Mirror Shield](screenshots/pup_shield.png) | **Mirror Shield** | `PUP_SHIELD` | Absorbs **1 lethal hit** (enemy arrow, headstomp, hazard, bramble, or spike), grants **28 frames** of invulnerability with screen shake (`SFX_SHIELD`), and bounces the archer upward if near spikes. |
| ![Tengu Wings](screenshots/pup_wings.png) | **Tengu Wings** | `PUP_WINGS` | Grants a **mid-air double jump** (press **A** while airborne). Refreshes every time you touch the ground or wall-slide (`u_gnd \|\| u_wall != 0`). |
| ![Bomb Arrows](screenshots/pup_bomb.png) | **Bomb Arrows** | `PUP_BOMB` | Grants `+2` quiver ammo and loads **2 explosive arrows** (`ARR_BOMB`) that detonate in a lethal **22 px** blast radius and shatter nearby cracked stone (`SFX_BOMB`). |
| ![Bolt Arrows](screenshots/pup_bolt.png) | **Bolt Arrows** | `PUP_BOLT` | Grants `+2` quiver ammo and loads **2 high-velocity arrows** (`ARR_BOLT`, `84` subpx/frame = `5.25 px/frame`) that fly straight with **zero gravity drop**. *(Also awarded for 1 shot on a **Turbo Counter-Arrow** catch!)* |
| ![Laser / Ricochet Arrows](screenshots/pup_ricochet.png) | **Ricochet (Prism) Arrows** | `PUP_RICOCHET` | Grants `+2` quiver ammo and loads **2 bouncing arrows** (`ARR_LASER`) that fly straight at Bolt speed and ricochet off solid walls up to **3 times** (`SFX_CLANG`). |
| ![Drill Arrows](screenshots/pup_drill.png) | **Drill Arrows** | `PUP_DRILL` | Grants `+2` quiver ammo and loads **2 burrowing arrows** (`ARR_DRILL`) that bore straight through **1 solid wall** before re-emerging on the far side. |
| ![Bramble Arrows](screenshots/pup_bramble.png) | **Bramble Arrows** | `PUP_BRAMBLE` | Grants `+2` quiver ammo and loads **2 thorn-spawning arrows** (`ARR_BRAMBLE`) that erupt into a temporary lethal **Bramble Patch** hazard (`3s` duration) upon impact. |
| ![Stealth Cloak](screenshots/pup_cloak.png) | **Shadow Cloak** | `PUP_CLOAK` | Veils the archer in flickering stealth camouflage (`p_cloak = 240` frames) while not drawing a bow, causing enemy CPU bots to treat the archer as obscured. |

## Credits & Acknowledgments

- **Author:** Bruno Rodrigues (**Gallia Belgica Systems**).
- **Inspiration:** Heavily inspired by [**TowerFall Ascension**](https://www.towerfall-game.com/) by Maddy Makes Games (archer movement, wall-jumping, limited-quiver arrow recovery, dodge-dashing, arrow catching, headstomps, and powerup pedestals).
- **Art Assets:** Environment tiles and archer sprites adapted from [**Platformer Art: Pixel Redux**](https://kenney.nl/assets/platformer-art-pixel-redux) by [**Kenney**](https://www.kenney.nl/) (`CC0 1.0 Universal` — see [assets/kenney/License.txt](assets/kenney/License.txt)).
- **Tooling & Libraries:** Built with [cc65](https://cc65.github.io/) and Shiru's [NESlib](https://shiru.untergrund.net/code.shtml).

## License

Copyright (c) 2026 Bruno Rodrigues (Gallia Belgica Systems) — Licensed under the EUPL.

- **Code (`src/`, `tools/`, `Makefile`, `nes.cfg`, `flake.nix`, and custom additions in `crt0.s`):** Licensed under the [**European Union Public Licence v. 1.2 (EUPL-1.2)**](LICENSE). You may use, modify, and redistribute the code — provided that derivative source stays under the EUPL (or a compatible licence listed in its Appendix) and copyright/attribution notices are preserved.
- **Third-Party Code (`neslib.h`, `neslib.sinc`, upstream `crt0.s` startup):** Vendored Shiru / clbr `NESlib` (`zlib` license / Public Domain as noted in each file header).
- **Kenney Art Assets (`assets/kenney/`):** Released by Kenney under `CC0 1.0 Universal` ([assets/kenney/License.txt](assets/kenney/License.txt)).
- **Gallia Belgica Systems Branding (`assets/gallia_belgica_systems.png`):** © Gallia Belgica Systems.

## Controls

| Input | Action |
|---|---|
| **D-Pad Left / Right** | Run / Wall-slide; double-tap for **Turbo Dash**, dash-cancel, or **Hyper-Jump** |
| **D-Pad Down** (grounded) | Crouch / duck low (shrinks top arrow hurtbox by `5 px`) |
| **D-Pad (8 directions)** | Aim bow (`E, NE, N, NW, W, SW, S, SE`) |
| **A** | Jump (tap for short hop, hold for full height) / Wall-jump / Wall-climb / Wall-bounce / Double-jump (with Wings) |
| **Down + A** | Drop through one-way wooden platforms & bridges |
| **B** | Hold & release to draw and shoot; press cleanly to parry/catch incoming arrows |
| **Select** (Adventure Mode) | Single-tap **Turbo Dash** (in facing direction, when **Start** is not held) |
| **Start** | Start match / Pause / Unpause / Rematch |
| **Select + Start** (during play) | Return to menu / title screen |

## Movement & Tech

- **Run & Variable-Height Jump:** Responsive ground & air control (`1.625 px/frame`, `2.0 px/frame` in Turbo) with early **A**-release short hops, **5-frame Coyote Time** after stepping off a ledge, and **5-frame Jump Buffering** before landing.
- **Crouch / Duck & Drop-Through:** Holding **Down** while grounded ducks low to shrink your top arrow hurtbox by `5 px`. Pressing **Down + A** drops cleanly through one-way platforms.
- **Wall-Slide, Wall-Jump & Wall-Climb:** Pressing toward a solid wall while falling slows your descent to a wall-slide (`0.625 px/frame`). Pressing **A** within `3 px` of a wall performs a **Wall-Jump** (`vx = ±30`, `vy = -52`); holding **toward the wall** or **Up** while pressing **A** performs a tight **Wall-Climb** (`vx = ±10`) to ascend a single vertical wall.
- **Turbo Dash & Dash-Cancel:** Double-tap **Left/Right** (or single-tap **Select** in Adventure Mode) for an `8`-frame zero-gravity horizontal burst (`3.375 px/frame`) that dodges arrows, opens a parry/catch window, and instantly **Dash-Cancels** an active bow draw.
- **Hyper-Jump (`Dash → A` while grounded):** Jumping out of a ground dash carries full `3.375 px/frame` horizontal speed into a long, low arc. In Adventure Mode, air overspeed bleeds gradually on odd frames instead of clamping to run speed, letting you clear wide chasms and low spiked ceilings.
- **Wall-Bounce (`Dash → A` against a wall — Adventure Mode):** Wall-jumping during an active dash launches extra high (`vy = -66`) and immediately resets dash cooldown so you can chain into an air-dash.
- **Dash Refresh & Tengu Wings Double-Jump:** With **Tengu Wings**, press **A** mid-air for an extra jump (refreshes on ground or wall contact). In Adventure Mode, landing trims remaining dash cooldown to `<= 6` frames and wall-jumping resets dash cooldown to `0` immediately.
- **Headstomp & Grounded Aim-Lock:** Landing on top of a rival archer or enemy eliminates them and bounces you upward. Releasing a grounded bow shot holds your footing until the D-pad is released so angled shots don't walk you off ledges.
- **Adventure Platforming Interactions:**
  - **Bounce Springs:** Auto-launch high (`vy = -76`) and refresh both dash cooldown and Wings air-jump.
  - **Dash Crystals:** Mid-air pickups that instantly refresh dash cooldown + Wings air-jump and respawn after `2.5s` for multi-dash chasm chains.
  - **Crumble Blocks:** Shake when stood on or wall-slid against, break after `24` frames, and respawn after `~2.5s`.
  - **Slippery Ice:** Reduced traction (`accel = decel = 1`) for momentum slides and extended jumps.
  - **Target Switches & Timed Gates:** Shoot a target switch with an arrow to open linked gates for `4s`.
  - **Cracked Stone & Warp Portals:** Shatter cracked blocks with arrows or Bomb blasts; step through Warp Portals to warp across chambers (Arena) or advance from Zone 0 to Zone 1 (Adventure).

## Building & Testing

This repository includes a reproducible Nix development environment (`flake.nix` / `flake.lock`) matching the `../blockenheld` NES toolchain (`cc65`, `neslib`, `fceux`, `mesen`, `python3`, `pillow`, `xvfb-run`).

```bash
# Regenerate custom 8KB CHR-ROM sprite/tile sheet (optional, prebuilt in assets/tiles.chr)
nix develop path:. --command make assets

# Validate and compile arenas/*.json into src/arenas_defs.h & src/arenas_content.h
nix develop path:. --command make arenas

# Build build/Bowkai.nes (iNES MMC1 ROM, 73,744 bytes)
nix develop path:. --command make

# Build release copy dist/Bowkai.nes
nix develop path:. --command make dist

# Run automated headless FCEUX verification & 60.0 FPS lag check
nix develop path:. --command make test

# Launch the web-based NES Level & Tile Editor (Vite + React, opens on http://localhost:4000)
nix develop path:. --command make editor
```

You can launch the ROM interactively in an emulator inside the Nix shell:

```bash
nix develop path:. --command fceux build/Bowkai.nes
```

## ROM & Project Structure

- **Mapper / Memory (`nes.cfg`):** Mapper 1 (MMC1), `4 x 16 KiB` PRG-ROM (`64 KiB`), `1 x 8 KiB` CHR-ROM (`8 KiB`), `8 KiB` WRAM (`$6000–$7FFF`), vertical mirroring, iNES total size `73,744` bytes.
- `crt0.s` — NESlib startup (`USE_NESLIB_EXTRAS = 1`), MMC1 bank switcher, zero-page & Structure-of-Arrays (SoA) bindings, and 6502 hot-path routines (`col_at_px`, `fast_col`, `fast_spr`, `fast_archer_oam`, `fast_arrows_oam`, `fast_particles_oam`, `fast_step_particles`, `fast_particle`, `fast_move_4_4`, `fast_arrow_hit`, `fast_arrow_pickup`, `fast_arrow_clash`, `fast_dec_timers`, `fast_arrow_load`, `fast_arrow_save`).
- `src/main.c` — Fixed-bank (`PRG` bank 3) core game loop, physics, archery, cracked-brick/portal handling, HUD VRAM updates, and round/match state machine.
- `src/game.h` — Constants, SoA declarations, zero-page symbols (`#pragma zpsym`), and bank 0/1/2 function prototypes.
- `src/bank2.c` — Bank 2 world tick (`step_world_b2`: rotating powerups, Bramble patches, Overtime Revenge Ghosts, Trials targets, dropped quiver recovery, post-match awards, and `render_sprites_b2`).
- `arenas/` — JSON arena definitions (`dojo.json`–`castle.json`) and ordered `registry.json` source of truth.
- `tools/arena_compiler/` — Arena validator (`validate.py` checking NES 2×2 attribute-block alignment, spawn safety, and hazard bounds), compiler (`compile.py` generating `src/arenas_defs.h` & `src/arenas_content.h`), semantic analyzer (`describe.py`), decompiler (`decompile.py`), and CHR-to-PNG exporter (`export_editor_assets.py`).
- `tools/level_editor/` — Browser-based NES Arena Editor (Vite + React + TypeScript, matching `../kaartenheld/tools/level_editor`) with horizontal symmetry toggle, 2×2 NES attribute-clash highlighter, spawn/powerup/hazard layers, live validation, ROM compilation, and one-click emulator launch.
- `src/arenas.c` — Bank 0 data-driven arena loader (`load_arena_b0`, `restore_banner_area_b0`) powered by compiled `src/arenas_content.h`.
- `src/screens.c` / `src/splash_logo_map.h` — Bank 0 Gallia Belgica splash (`draw_splash_screen_b0`), title screen (`draw_title_screen_b0`), match setup screen (`draw_menu_screen_b0`), row-1 HUD renderer (`draw_hud_static_b0`), and round/pause/victory banners (`draw_banner_b0`).
- `src/sfx.c` / `src/sfx.h` — Bank 0 NES 2A03 APU sound engine and pentatonic music sequencer.
- `src/bot.c` — Bank 1 CPU archer AI (`bot_update_all_b1`).
- `assets/gallia_belgica_systems.png` & `assets/kenney/` — Gallia Belgica Systems boot logo and CC0 source tilesheet (`tilemap_packed.png`, `tilemap.png`, `backgrounds.png`, `Sample.png`, `License.txt`) from Kenney's *Platformer Art: Pixel Redux*.
- `tools/generate_chr.py` — Quantizes and converts the Gallia Belgica Systems boot logo, beveled **BOWKAI** title lettering, and Kenney *Platformer Art: Pixel Redux* sprites/tiles from `assets/kenney/tilemap_packed.png` (alongside the 8x8 bitmap font, 8-direction arrows, and architectural tiles) into 8KB NES 2bpp `assets/tiles.chr` (8,192 bytes), `src/splash_logo_map.h`, and `assets/chr_preview.png`.
- `tools/verify_rom.lua` — Automated headless FCEUX test suite verifying splash/title/menu flow (`ppu_off=0`), movement/jump/gravity, Turbo Dash & Counter-Arrows, 8-dir shooting & arrow recovery, cycling across all 6 arenas (`BAMBOO DOJO` through `SHADOW KEEP`), Sudden Death Overtime, and `0` lag frames at `60.0` FPS.
