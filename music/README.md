# BOWKAI TURBO OST (RetroDAW sources)

26 loopable NES tracks (8 core OST + 12 Adventure stage themes + 6 arena fight loops),
composed with [RETRO//DAW](https://foko-games.itch.io/retro-daw)
(`retrodaw --check` clean, verified with `tools/analyze_music.py`).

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
| `title_shinobue` | Title screen | A Insen | 96 | 16 | ~40s |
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
