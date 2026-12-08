# BOWKAI TURBO OST (RetroDAW sources)

12 loopable NES tracks, composed with [RETRO//DAW](https://foko-games.itch.io/retro-daw)
(`retrodaw --check` clean, `--render` peaks 0.5–0.7).
Direction: dark Samurai-Shodown vibe — wailing triangle **shinobue flute**
(long tones with grace-note bends, call-and-response), low pulse **drone**,
sparse triangle bass, big taiko **don/taka** drums. No bright Yo scales;
Hirajoshi / Insen / Iwato only.

Voices: `FLUTE` = triangle, `DRONE` = pulse 50%, `BASS` = triangle,
`DRUMS` = `chip` noise/taiko for audition (excluded from `.h` by design).

| # | File | Role | Scale | BPM | Bars | Length |
|---|------|------|-------|-----|------|--------|
| 1 | `battle_hirajoshi` | Main battle | A Hirajoshi | 150 | 24 | ~38s |
| 2 | `title_shinobue` | Title screen | A Insen | 96 | 16 | ~40s |
| 3 | `stage1_bamboo_run` | Stage 1 | E Insen | 116 | 20 | ~41s |
| 4 | `stage2_oni_assault` | Stage 2 | A Hirajoshi (low) | 128 | 20 | ~38s |
| 5 | `stage3_torii_nagare` | Stage 3 | E Insen | 112 | 20 | ~43s |
| 6 | `stage4_shadow_iwato` | Stage 4 | D Iwato | 120 | 20 | ~40s |
| 7 | `victory_gagaku` | Victory (ceremonial) | C Hirajoshi | 100 | 16 | ~38s |
| 8 | `overtime_turbo` | Sudden-death overtime (drum assault + finale) | A Iwato | 180 | 44 | ~59s |
| 9 | `trials_kaze` | Trials time attack | D Hirajoshi | 144 | 24 | ~40s |
| 10 | `menu_chaya` | Menu / lobby | A Insen (low) | 96 | 16 | ~40s |
| 11 | `boss_shogun` | Boss / final | E Hirajoshi (low) | 120 | 20 | ~40s |
| 12 | `ending_tera` | Ending | G Insen | 108 | 20 | ~44s |

Files per track: `.rdaw` (source), `.h` (NES period + note tables,
1 byte/16th: 1..96 note, 0 empty, 255 release), `.mp3` (96k preview).
`battle_hirajoshi.wav` is the full-quality render of track 1.

Re-render: `retrodaw --render music/<name>.rdaw out.wav`
(`--check` first; `SONG_ROWS` = bars × 16, 6 frames/row @60Hz).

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
