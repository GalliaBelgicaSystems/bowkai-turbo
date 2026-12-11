# BOWKAI TURBO OST (RetroDAW sources)

34 loopable NES tracks (9 core OST + 12 Adventure stage themes + 7 Yokai boss themes + 6 arena fight loops),
composed with [RETRO//DAW](https://foko-games.itch.io/retro-daw)
(`retrodaw --check` clean, verified with `tools/analyze_music.py`).

## Yokai Boss Themes (`overtime_turbo` vein, 164–182 BPM, 44 bars)

Relentless sudden-death boss energy with zero shrill flutes:
- **Lead**: percussive `SHAMISEN` / `KOTO_ICE` (NES pulse 50%) playing jagged flat-2 & tritone alarm riffs in the warm mid-register.
- **Drone & Bass**: ominous power-fifth `DRONE` + pumping 8th-note octave-slap / gallop / skitter `BASS` (triangle).
- **Drums**: Matsuri Taiko + action snare featuring a pure 4-bar taiko drum-assault break (bars 24–27), a 12-bar `CB` climax (bars 28–39), and a 2-bar suspense countdown drop (bars 40–41).

| File | Boss | Scale | BPM | Bars | Length |
|------|------|-------|-----|------|--------|
| `boss_yukionna` | Yuki-Onna (ice shards) | B Miyako-bushi | 172 | 44 | ~63s |
| `boss_tsuchigumo` | Tsuchigumo (giant spider) | D Iwato | 176 | 44 | ~62s |
| `boss_oni` | Oni (club-smash juggernaut) | E Hirajoshi | 164 | 44 | ~66s |
| `boss_gashadokuro` | Gashadokuro (giant skeleton) | C Iwato | 168 | 44 | ~65s |
| `boss_orochi` | Yamata-no-Orochi (8-headed serpent) | F# Iwato | 182 | 44 | ~60s |
| `boss_nureonna` | Nure-onna (serpent-woman) | F Insen | 174 | 44 | ~63s |
| `boss_tamamo` | 9-Tailed Fox (Tamamo / Yukimura) | G Hirajoshi | 178 | 44 | ~61s |

## Adventure Stage Themes (12 stages, action Japanese run-and-gun, 128–135 BPM)

High-energy 24-bar seamless loops (`A-A'-B-B'-C-A''`) inspired by classic Japanese NES action
run-and-gun soundtracks (*Ninja Gaiden*, *Shadow of the Ninja*, *Getsu Fuma Den*, *Mystical Ninja*):
- **Lead**: expressive `SHINOBUE` flute (triangle) or hollow woody `SHAKUHACHI` (pulse 50%) with 16th-note *meri* pitch ornaments and call-and-response hooks.
- **Rhythm**: driving Tsugaru-`SHAMISEN` pedal/*tataki* riffs and `KOTO` *chirashi* 16th-note pentatonic turnaround sweeps (pulse 50%).
- **Bass**: pumping octave-and-fifth run-and-gun `BASS` (triangle) with 16th-note gallop pickups.
- **Percussion**: `TAIKO` (`chip` O-daiko kick, Okedo/Shime-daiko toms, action backbeat snare, and Kabuki *hyoshigi* clapper turnarounds; excluded from `.h` by design).

| Stage | File | Game Level | Scale | BPM | Bars | Length |
|-------|------|------------|-------|-----|------|--------|
| 1 | `stage1_bamboo_run` | Bamboo Gauntlet | E Insen | 130 | 24 | ~46s |
| 2 | `stage2_oni_assault` | Oni Citadel | A Hirajoshi | 132 | 24 | ~46s |
| 3 | `stage3_torii_nagare` | Mist Temple | D Miyako-bushi | 128 | 24 | ~47s |
| 4 | `stage4_shadow_iwato` | Demon Spire | E Iwato | 134 | 24 | ~45s |
| 5 | `stage5_frost_temple` | Frost Temple | B Miyako-bushi | 128 | 24 | ~47s |
| 6 | `stage6_sky_shrine` | Sky Shrine | D Ritsu | 130 | 24 | ~46s |
| 7 | `stage7_tiger_lair` | Tiger Lair | C# Hirajoshi | 132 | 24 | ~46s |
| 8 | `stage8_crimson_keep` | Crimson Keep | F# Iwato | 134 | 24 | ~45s |
| 9 | `stage9_iron_pagoda` | Iron Pagoda | C Insen | 130 | 24 | ~46s |
| 10 | `stage10_ember_dunes` | Ember Dunes | D Iwato | 135 | 24 | ~45s |
| 11 | `stage11_winter_palace` | Winter Palace | A Miyako-bushi | 130 | 24 | ~46s |
| 12 | `stage12_sky_ascent` | Sky Ascent | E Ritsu | 134 | 24 | ~45s |

## Core OST (Menus, Battle, Boss, Ending)

Dark Samurai-Shodown vibe — wailing triangle **shinobue flute**, low pulse **drone**,
triangle bass, big taiko **don/taka** drums. Hirajoshi / Insen / Iwato scales.

| File | Role | Scale | BPM | Bars | Length |
|------|------|-------|-----|------|--------|
| `battle_hirajoshi` | Main battle | A Hirajoshi | 150 | 24 | ~38s |
| `title_bowkai_turbo` | Title screen (action shamisen/koto anthem + taiko break) | A Hirajoshi | 146 | 32 | ~55s |
| `title_shinobue` | Title screen (ambient alt) | A Insen | 96 | 16 | ~40s |
| `victory_gagaku` | Victory (ceremonial) | C Hirajoshi | 100 | 16 | ~38s |
| `overtime_turbo` | Sudden-death overtime (shamisen alarm + taiko drum assault) | A Iwato | 180 | 44 | ~61s |
| `trials_kaze` | Trials time attack | D Hirajoshi | 144 | 24 | ~40s |
| `menu_chaya` | Menu / lobby | A Insen (low) | 96 | 16 | ~40s |
| `boss_shogun` | Boss / final | E Hirajoshi (low) | 120 | 20 | ~40s |
| `ending_tera` | Ending | G Insen | 108 | 20 | ~44s |

Files per track: `.rdaw` (source), `.h` (NES period + note tables,
1 byte/16th: 1..96 note, 0 empty, 255 release), `.mp3` (preview).
`battle_hirajoshi.wav` is the full-quality render of `battle_hirajoshi`.

Re-render: `retrodaw --render music/<name>.rdaw out.wav`
(`--check` first; `SONG_ROWS` = bars × 16).
Analyze all tracks: `nix-shell -p python3Packages.numpy --run "python3 tools/analyze_music.py"`

## Multiplayer arena fights (short loops, ~11-13s)

Instant-energy 8-bar loops: stabbing pulse RIFF + offbeat CHOP, driving
triangle bass, dense taiko/noise drums with hats and crash fills. No flute.

| File | Arena | BPM | Length |
|------|-------|-----|--------|
| `fight_dojo` | Bamboo Dojo | 160 | ~12s |
| `fight_torii` | Torii Shrine | 156 | ~12s |
| `fight_oni` | Oni Fortress | 172 | ~11s |
| `fight_peaks` | Misty Peaks | 164 | ~12s |
| `fight_temple` | Cloud Temple | 168 | ~11s |
| `fight_keep` | Shadow Keep | 176 | ~11s |
