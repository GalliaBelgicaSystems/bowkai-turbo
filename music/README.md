# BOWKAI TURBO OST (RetroDAW sources)

12 loopable NES tracks, composed with [RETRO//DAW](https://foko-games.itch.io/retro-daw)
(`retrodaw --check` clean, `--render` peaks 0.6–0.75, no clipping).
All leads/harms are `chipsys/nes` (2 pulses), bass is triangle, drums are
`chip` noise for audition (excluded from the `.h` tables by design).

| # | File | Role | Scale | BPM | Bars | Length |
|---|------|------|-------|-----|------|--------|
| 1 | `battle_hirajoshi` | Main battle | A Hirajoshi | 150 | 24 | ~38s |
| 2 | `title_yo_hikari` | Title screen | A Yo | 118 | 24 | ~49s |
| 3 | `stage1_bamboo_run` | Stage 1 | E Yo | 132 | 24 | ~44s |
| 4 | `stage2_oni_assault` | Stage 2 | A Hirajoshi (low) | 148 | 24 | ~39s |
| 5 | `stage3_torii_nagare` | Stage 3 | E Insen | 128 | 24 | ~45s |
| 6 | `stage4_shadow_iwato` | Stage 4 | D Iwato | 142 | 24 | ~41s |
| 7 | `victory_gagaku` | Victory | C Yo | 120 | 24 | ~48s |
| 8 | `overtime_turbo` | Sudden-death overtime | A Kumoi | 160 | 24 | ~36s |
| 9 | `trials_kaze` | Trials time attack | D Yo | 156 | 24 | ~37s |
| 10 | `menu_chaya` | Menu / lobby | A Insen (low) | 100 | 16 | ~38s |
| 11 | `boss_shogun` | Boss / final | E Hirajoshi (low) | 138 | 24 | ~42s |
| 12 | `ending_tera` | Ending | G Yo | 108 | 20 | ~44s |

Files per track: `.rdaw` (source), `.h` (NES period + note tables,
1 byte/16th: 1..96 note, 0 empty, 255 release), `.mp3` (96k preview).
`battle_hirajoshi.wav` is the full-quality render of track 1.

Re-render: `retrodaw --render music/<name>.rdaw out.wav`
(`--check` first; `SONG_ROWS` = bars × 16, 6 frames/row @60Hz).
