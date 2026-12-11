#!/usr/bin/env python3
"""Compile RETRO//DAW (.rdaw) songs from music/ into banked NES 2A03 data.

Reads all 30 wired game songs from music/*.rdaw, extracts:
  - Exact 8.8 fixed-point 60Hz tempo (frames per 16th note)
  - Per-track voice duty & envelope profile (SQ2 lead, SQ1 rhythm/drone)
  - Compact RLE 16th-note streams for SQ2 (track 0), SQ1 (track 1), TRI (track 2)
  - Packed 16-step drum patterns + bar chain for NES Noise drums (track 3)

Packs all songs cleanly across dedicated MMC1 PRG banks (BANK7, BANK8, BANK9)
and generates:
  - src/music_defs.h
  - src/music_b7.c
  - src/music_b8.c
  - src/music_b9.c (only if needed; emitted empty stub if 2 banks suffice)
"""
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUSIC_DIR = os.path.join(REPO_ROOT, "music")
SRC_DIR = os.path.join(REPO_ROOT, "src")

# Ordered song manifest: (C_MACRO_NAME, rdaw_basename, loop_flag)
# loop_flag: 1 = seamless loop, 0 = play once (victory fanfare still loops nicely or stops; victory_gagaku is 38s loopable!)
SONGS = [
    ("BGM_TITLE",            "title_bowkai_turbo",   1),
    ("BGM_VICTORY",          "victory_gagaku",       1),
    ("BGM_OVERTIME",         "overtime_turbo",       1),
    ("BGM_TRIALS",           "trials_kaze",          1),
    ("BGM_STAGE1",           "stage1_bamboo_run",    1),
    ("BGM_STAGE2",           "stage2_oni_assault",   1),
    ("BGM_STAGE3",           "stage3_torii_nagare",  1),
    ("BGM_STAGE4",           "stage4_shadow_iwato",  1),
    ("BGM_STAGE5",           "stage5_frost_temple",  1),
    ("BGM_STAGE6",           "stage6_sky_shrine",    1),
    ("BGM_STAGE7",           "stage7_tiger_lair",    1),
    ("BGM_STAGE8",           "stage8_crimson_keep",  1),
    ("BGM_STAGE9",           "stage9_iron_pagoda",   1),
    ("BGM_STAGE10",          "stage10_ember_dunes",  1),
    ("BGM_STAGE11",          "stage11_winter_palace",1),
    ("BGM_STAGE12",          "stage12_sky_ascent",   1),
    ("BGM_BOSS_SHOGUN",      "boss_shogun",          1),
    ("BGM_BOSS_YUKIONNA",    "boss_yukionna",        1),
    ("BGM_BOSS_TSUCHIGUMO",  "boss_tsuchigumo",      1),
    ("BGM_BOSS_ONI",         "boss_oni",             1),
    ("BGM_BOSS_GASHADOKURO", "boss_gashadokuro",     1),
    ("BGM_BOSS_OROCHI",      "boss_orochi",          1),
    ("BGM_BOSS_NUREONNA",    "boss_nureonna",        1),
    ("BGM_BOSS_TAMAMO",      "boss_tamamo",          1),
    ("BGM_ARENA_DOJO",       "fight_dojo",           1),
    ("BGM_ARENA_TORII",      "fight_torii",          1),
    ("BGM_ARENA_ONI",        "fight_oni",            1),
    ("BGM_ARENA_PEAKS",      "fight_peaks",          1),
    ("BGM_ARENA_TEMPLE",     "fight_temple",         1),
    ("BGM_ARENA_KEEP",       "fight_keep",           1),
]

# Drum priority encoding into 1 byte per 16th-note step (0..7)
# 0=rest, 1=KICK, 2=SNARE, 3=TOM L, 4=TOM H, 5=CLAP, 6=C-HAT, 7=O-HAT
DRUM_CODE = {
    "KICK":  1,
    "SNARE": 2,
    "TOM L": 3,
    "TOM H": 4,
    "CLAP":  5,
    "C-HAT": 6,
    "O-HAT": 7,
    "ZAP":   5,
}
# Priority when multiple drum sounds fall on the same 16th-note step:
# Snare & Clap cut through, then Kick (O-daiko), then Toms, then Hats.
DRUM_PRIO = {
    2: 7,  # SNARE
    5: 6,  # CLAP
    1: 5,  # KICK
    4: 4,  # TOM H
    3: 3,  # TOM L
    7: 2,  # O-HAT
    6: 1,  # C-HAT
}

# Envelope profile IDs (lower 4 bits of voice cfg; upper 2 bits = NES duty 0x40=25%, 0x80=50%)
# 0 = SHINOBUE (warm smooth sustain)
# 1 = SHAMISEN (snappy sharp pluck)
# 2 = KOTO     (bright fast pluck)
# 3 = DRONE    (steady mellow pulse)
# 4 = PROWL    (bold arena riff)
def voice_cfg(track):
    if track is None:
        return 0xFF
    name = track.get("name", "").upper()
    psg = track.get("psg", {})
    wf = psg.get("waveform", "pulse")
    duty_val = float(psg.get("duty", 0.5))
    sus = float(psg.get("sustain", 0.7))

    # Duty bits: 0x80 = 50% (warm/woody), 0x40 = 25% (bright/plucky)
    if wf == "triangle":
        duty_bits = 0x80  # Warm hollow 50% square approximates shinobue on NES SQ2
    elif duty_val <= 0.30:
        duty_bits = 0x40
    else:
        duty_bits = 0x80

    if "FLUTE" in name or "SHINOBUE" in name or wf == "triangle":
        env_id = 0
    elif "DRONE" in name:
        env_id = 3
    elif "KOTO" in name:
        env_id = 2
    elif "SHAMISEN" in name or sus <= 0.35:
        env_id = 1
    elif "PROWL" in name:
        env_id = 4
    else:
        env_id = 1 if sus < 0.5 else 0
    return duty_bits | env_id


def extract_track_rows(proj, track_idx, total_rows):
    """Render a melodic track's timeline regions into 16th-note rows:
    0 = hold/empty, 1..96 = note (MIDI 24..119), 97 = explicit note-off.
    """
    rows = [0] * total_rows
    end_rows = [False] * total_rows
    tl = proj.get("timeline", {})
    clips = tl.get("clips", [])
    for reg in tl.get("regions", []):
        if reg.get("track") != track_idx:
            continue
        clip = clips[reg["clip"]]
        r_start = int(reg.get("start", 0))
        r_off = int(reg.get("offset", 0))
        r_len = int(reg.get("len", clip.get("len", total_rows * 24)))
        for n in clip.get("notes", []):
            nt = int(n["tick"]) - r_off
            if nt < 0 or nt >= r_len:
                continue
            abs_tick = r_start + nt
            step = int(round(abs_tick / 24.0))
            if 0 <= step < total_rows:
                midi = int(n["note"])
                val = max(1, min(96, midi - 23))  # MIDI 24 -> 1 .. MIDI 119 -> 96
                rows[step] = val
                nlen = int(n.get("len", 24))
                end_step = int((abs_tick + nlen + 11) // 24)
                if end_step > step and end_step < total_rows:
                    end_rows[end_step] = True

    # Emit explicit note-off (97) only when a note ends before the next note starts
    active = False
    out = [0] * total_rows
    for i in range(total_rows):
        if rows[i] > 0:
            out[i] = rows[i]
            active = True
        elif active and end_rows[i]:
            out[i] = 97  # NOTE_OFF
            active = False
    return out


def rle_encode(rows):
    """Encode 16th-note rows (0=hold, 1..96=note, 97=note-off) into compact RLE bytes:
      0x01..0x60: note (1 row)
      0x61:       note-off (1 row)
      0x81..0xFF: hold 1..127 rows
      0x00:       end marker
    """
    out = []
    i = 0
    n = len(rows)
    while i < n:
        v = rows[i]
        if v == 0:
            run = 0
            while i < n and rows[i] == 0 and run < 127:
                run += 1
                i += 1
            out.append(0x80 | run)
        else:
            out.append(v)
            i += 1
    out.append(0x00)
    return out


def extract_drums(proj, drum_track_idx):
    """Extract drum patterns (16 bytes each) and bar chain (1 byte per bar)."""
    pat_map = {}
    pats_data = []
    for p in proj.get("patterns", []):
        name = p["name"]
        plen = int(p.get("length", 16))
        tlist = p.get("tracks", [])
        steps_out = [0] * 16
        if drum_track_idx < len(tlist):
            tentry = tlist[drum_track_idx]
            for drow in tentry.get("drums", []):
                code = DRUM_CODE.get(drow.get("sound", ""), 0)
                if not code:
                    continue
                sstr = drow.get("steps", "")
                for si in range(min(16, len(sstr))):
                    if sstr[si] == "x":
                        cur = steps_out[si]
                        if cur == 0 or DRUM_PRIO[code] > DRUM_PRIO[cur]:
                            steps_out[si] = code
        pat_map[name] = len(pats_data)
        pats_data.append(steps_out)

    chain_names = proj.get("arrangement", {}).get("chain", [])
    if not pats_data:
        pats_data = [[0] * 16]
    chain_idx = [pat_map.get(cn, 0) for cn in chain_names]
    return pats_data, chain_idx


def compile_song(macro, basename, loop_flag):
    path = os.path.join(MUSIC_DIR, basename + ".rdaw")
    proj = json.load(open(path, encoding="utf-8"))
    bpm = float(proj["transport"]["bpm"])
    # 60 Hz NTSC: 16th-note duration = 15 / bpm seconds = 900 / bpm frames
    fp88 = int(round((900.0 / bpm) * 256.0))
    step_hi = (fp88 >> 8) & 0xFF
    step_lo = fp88 & 0xFF

    tracks = proj["tracks"]
    melodic_idxs = [i for i, t in enumerate(tracks) if t.get("kind") == "melodic"]
    drum_idxs = [i for i, t in enumerate(tracks) if t.get("kind") == "drums"]

    chain = proj.get("arrangement", {}).get("chain", [])
    bars = len(chain)
    if bars == 0:
        # Fallback to max clip length
        clips = proj.get("timeline", {}).get("clips", [])
        bars = max((c["len"] // 384 for c in clips), default=16)
    total_rows = bars * 16

    # Map melodic tracks -> (SQ2 lead, SQ1 rhythm/drone, TRI bass)
    if len(melodic_idxs) >= 3:
        t_sq2, t_sq1, t_tri = melodic_idxs[0], melodic_idxs[1], melodic_idxs[2]
    elif len(melodic_idxs) == 2:
        # Arena fight loops: track 0 = PROWL (lead), track 1 = BASS (triangle)
        t_sq2, t_sq1, t_tri = melodic_idxs[0], None, melodic_idxs[1]
    elif len(melodic_idxs) == 1:
        t_sq2, t_sq1, t_tri = melodic_idxs[0], None, None
    else:
        t_sq2 = t_sq1 = t_tri = None

    sq2_cfg = voice_cfg(tracks[t_sq2] if t_sq2 is not None else None)
    sq1_cfg = voice_cfg(tracks[t_sq1] if t_sq1 is not None else None)

    sq2_rle = rle_encode(extract_track_rows(proj, t_sq2, total_rows)) if t_sq2 is not None else [0x80 | 16, 0x00]
    sq1_rle = rle_encode(extract_track_rows(proj, t_sq1, total_rows)) if t_sq1 is not None else [0x00]
    tri_rle = rle_encode(extract_track_rows(proj, t_tri, total_rows)) if t_tri is not None else [0x00]

    if drum_idxs:
        drm_pats, drm_chain = extract_drums(proj, drum_idxs[0])
    else:
        drm_pats, drm_chain = [[0] * 16], [0] * bars

    drm_pats_flat = [b for pat in drm_pats for b in pat]
    size = len(sq2_rle) + len(sq1_rle) + len(tri_rle) + len(drm_pats_flat) + len(drm_chain) + 18

    return {
        "macro": macro,
        "name": basename,
        "bpm": bpm,
        "loop": loop_flag,
        "bars": bars,
        "rows": total_rows,
        "step_hi": step_hi,
        "step_lo": step_lo,
        "sq2_cfg": sq2_cfg,
        "sq1_cfg": sq1_cfg,
        "sq2_rle": sq2_rle,
        "sq1_rle": sq1_rle,
        "tri_rle": tri_rle,
        "drm_pats": drm_pats_flat,
        "drm_chain": drm_chain,
        "size": size,
    }


def fmt_bytes(arr, indent="    "):
    lines = []
    for i in range(0, len(arr), 16):
        chunk = ", ".join(f"0x{b:02X}" for b in arr[i:i+16])
        lines.append(indent + chunk)
    return ",\n".join(lines)


def write_bank_c(bank_num, songs):
    path = os.path.join(SRC_DIR, f"music_b{bank_num}.c")
    out = []
    out.append(f"/* Auto-generated by tools/compile_music.py — MUSIC BANK {bank_num} */")
    out.append('#include "music_defs.h"')
    out.append("")
    for s in songs:
        nm = s["name"]
        out.append(f"static const unsigned char {nm}_sq2[] = {{\n{fmt_bytes(s['sq2_rle'])}\n}};")
        out.append(f"static const unsigned char {nm}_sq1[] = {{\n{fmt_bytes(s['sq1_rle'])}\n}};")
        out.append(f"static const unsigned char {nm}_tri[] = {{\n{fmt_bytes(s['tri_rle'])}\n}};")
        out.append(f"static const unsigned char {nm}_dp[]  = {{\n{fmt_bytes(s['drm_pats'])}\n}};")
        out.append(f"static const unsigned char {nm}_dc[]  = {{\n{fmt_bytes(s['drm_chain'])}\n}};")
        out.append("")

    out.append(f"static const MusicSongMeta songs_b{bank_num}[{max(1, len(songs))}] = {{")
    if songs:
        for s in songs:
            nm = s["name"]
            out.append(
                f"    {{ {s['step_hi']}, {s['step_lo']}, 0x{s['sq2_cfg']:02X}, 0x{s['sq1_cfg']:02X}, "
                f"{s['rows']}, {s['bars']}, "
                f"{nm}_sq2, {nm}_sq1, {nm}_tri, {nm}_dp, {nm}_dc }},"
            )
    else:
        out.append("    { 7, 0, 0xFF, 0xFF, 16, 1, 0, 0, 0, 0, 0 }")
    out.append("};")
    out.append("")
    out.append(f"void music_step_b{bank_num}(void) {{")
    if songs:
        out.append(f"    const MusicSongMeta *m = &songs_b{bank_num}[bgm_local];")
        out.append("    unsigned char b, bar_idx, pat_idx;")
        out.append("    if (bgm_need_init) {")
        out.append("        bgm_need_init = 0;")
        out.append("        bgm_step_hi = m->step_hi;")
        out.append("        bgm_step_lo = m->step_lo;")
        out.append("        bgm_sq2_cfg = m->sq2_cfg;")
        out.append("        bgm_sq1_cfg = m->sq1_cfg;")
        out.append("        bgm_total_rows = m->rows;")
        out.append("        bgm_row = 0;")
        out.append("        bgm_p_sq2 = m->sq2;")
        out.append("        bgm_p_sq1 = m->sq1;")
        out.append("        bgm_p_tri = m->tri;")
        out.append("        bgm_w_sq2 = 0;")
        out.append("        bgm_w_sq1 = 0;")
        out.append("        bgm_w_tri = 0;")
        out.append("    }")
        out.append("    if (bgm_row >= bgm_total_rows) {")
        out.append("        bgm_row = 0;")
        out.append("        bgm_p_sq2 = m->sq2;")
        out.append("        bgm_p_sq1 = m->sq1;")
        out.append("        bgm_p_tri = m->tri;")
        out.append("        bgm_w_sq2 = 0;")
        out.append("        bgm_w_sq1 = 0;")
        out.append("        bgm_w_tri = 0;")
        out.append("    }")
        out.append("    /* Decode SQ2 */")
        out.append("    bgm_ev_sq2 = 0;")
        out.append("    if (bgm_w_sq2) { bgm_w_sq2--; }")
        out.append("    else {")
        out.append("        b = *bgm_p_sq2++;")
        out.append("        if (b & 0x80) bgm_w_sq2 = (unsigned char)((b & 0x7F) - 1);")
        out.append("        else bgm_ev_sq2 = b;")
        out.append("    }")
        out.append("    /* Decode SQ1 */")
        out.append("    bgm_ev_sq1 = 0;")
        out.append("    if (bgm_sq1_cfg != 0xFF) {")
        out.append("        if (bgm_w_sq1) { bgm_w_sq1--; }")
        out.append("        else {")
        out.append("            b = *bgm_p_sq1++;")
        out.append("            if (b & 0x80) bgm_w_sq1 = (unsigned char)((b & 0x7F) - 1);")
        out.append("            else bgm_ev_sq1 = b;")
        out.append("        }")
        out.append("    }")
        out.append("    /* Decode TRI */")
        out.append("    bgm_ev_tri = 0;")
        out.append("    if (bgm_w_tri) { bgm_w_tri--; }")
        out.append("    else {")
        out.append("        b = *bgm_p_tri++;")
        out.append("        if (b & 0x80) bgm_w_tri = (unsigned char)((b & 0x7F) - 1);")
        out.append("        else bgm_ev_tri = b;")
        out.append("    }")
        out.append("    /* Decode DRUM from bar chain + 16-step pattern */")
        out.append("    bar_idx = (unsigned char)(bgm_row >> 4);")
        out.append("    if (bar_idx >= m->bars) bar_idx = 0;")
        out.append("    pat_idx = m->drm_chain[bar_idx];")
        out.append("    bgm_ev_drm = m->drm_pats[((unsigned int)pat_idx << 4) | (bgm_row & 15)];")
        out.append("    bgm_row++;")
    out.append("}")
    out.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    return path


def write_defs_h(compiled, bank_map, used_banks):
    path = os.path.join(SRC_DIR, "music_defs.h")
    out = []
    out.append("/* Auto-generated by tools/compile_music.py — DO NOT EDIT */")
    out.append("#ifndef MUSIC_DEFS_H")
    out.append("#define MUSIC_DEFS_H")
    out.append("")
    out.append("#define BGM_OFF 0")
    for idx, s in enumerate(compiled, start=1):
        out.append(f"#define {s['macro']:<22s} {idx}")
    out.append(f"#define BGM_COUNT              {len(compiled) + 1}")
    out.append("")
    out.append("typedef struct {")
    out.append("    unsigned char step_hi;")
    out.append("    unsigned char step_lo;")
    out.append("    unsigned char sq2_cfg;")
    out.append("    unsigned char sq1_cfg;")
    out.append("    unsigned int  rows;")
    out.append("    unsigned char bars;")
    out.append("    const unsigned char *sq2;")
    out.append("    const unsigned char *sq1;")
    out.append("    const unsigned char *tri;")
    out.append("    const unsigned char *drm_pats;")
    out.append("    const unsigned char *drm_chain;")
    out.append("} MusicSongMeta;")
    out.append("")
    out.append("/* ZEROPAGE music decoder state (shared between BANK0 and music banks) */")
    out.append("extern unsigned char bgm_local;")
    out.append("extern unsigned char bgm_need_init;")
    out.append("extern unsigned char bgm_step_hi;")
    out.append("extern unsigned char bgm_step_lo;")
    out.append("extern unsigned char bgm_sq2_cfg;")
    out.append("extern unsigned char bgm_sq1_cfg;")
    out.append("extern unsigned int  bgm_total_rows;")
    out.append("extern unsigned int  bgm_row;")
    out.append("extern const unsigned char *bgm_p_sq2;")
    out.append("extern const unsigned char *bgm_p_sq1;")
    out.append("extern const unsigned char *bgm_p_tri;")
    out.append("extern unsigned char bgm_w_sq2;")
    out.append("extern unsigned char bgm_w_sq1;")
    out.append("extern unsigned char bgm_w_tri;")
    out.append("extern unsigned char bgm_ev_sq2;")
    out.append("extern unsigned char bgm_ev_sq1;")
    out.append("extern unsigned char bgm_ev_tri;")
    out.append("extern unsigned char bgm_ev_drm;")
    out.append("#pragma zpsym(\"bgm_local\")")
    out.append("#pragma zpsym(\"bgm_need_init\")")
    out.append("#pragma zpsym(\"bgm_step_hi\")")
    out.append("#pragma zpsym(\"bgm_step_lo\")")
    out.append("#pragma zpsym(\"bgm_sq2_cfg\")")
    out.append("#pragma zpsym(\"bgm_sq1_cfg\")")
    out.append("#pragma zpsym(\"bgm_total_rows\")")
    out.append("#pragma zpsym(\"bgm_row\")")
    out.append("#pragma zpsym(\"bgm_p_sq2\")")
    out.append("#pragma zpsym(\"bgm_p_sq1\")")
    out.append("#pragma zpsym(\"bgm_p_tri\")")
    out.append("#pragma zpsym(\"bgm_w_sq2\")")
    out.append("#pragma zpsym(\"bgm_w_sq1\")")
    out.append("#pragma zpsym(\"bgm_w_tri\")")
    out.append("#pragma zpsym(\"bgm_ev_sq2\")")
    out.append("#pragma zpsym(\"bgm_ev_sq1\")")
    out.append("#pragma zpsym(\"bgm_ev_tri\")")
    out.append("#pragma zpsym(\"bgm_ev_drm\")")
    out.append("")
    for bn in used_banks:
        out.append(f"void music_step_b{bn}(void);")
    out.append("")
    # Bank & local-index tables (placed in RODATA0 by whoever includes with MUSIC_DEFINE_TABLES)
    out.append("#ifdef MUSIC_DEFINE_TABLES")
    banks_arr = [0] + [bank_map[s["macro"]][0] for s in compiled]
    local_arr = [0] + [bank_map[s["macro"]][1] for s in compiled]
    out.append(f"static const unsigned char bgm_song_bank[BGM_COUNT] = {{\n    " +
               ", ".join(str(x) for x in banks_arr) + "\n};")
    out.append(f"static const unsigned char bgm_song_local[BGM_COUNT] = {{\n    " +
               ", ".join(str(x) for x in local_arr) + "\n};")
    out.append("#endif")
    out.append("")
    out.append("#endif /* MUSIC_DEFS_H */")
    out.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    return path


def main():
    compiled = [compile_song(m, b, lp) for m, b, lp in SONGS]
    # Pack greedily into 16K banks starting at BANK7 (leaving ~1.2 KB margin per bank for code + stub)
    BANK_CAP = 15000
    banks = {7: [], 8: [], 9: []}
    bank_used = {7: 0, 8: 0, 9: 0}
    bank_map = {}

    for s in compiled:
        placed = False
        for bn in (7, 8, 9):
            if bank_used[bn] + s["size"] <= BANK_CAP:
                local_idx = len(banks[bn])
                banks[bn].append(s)
                bank_used[bn] += s["size"]
                bank_map[s["macro"]] = (bn, local_idx)
                placed = True
                break
        if not placed:
            print(f"ERROR: song {s['name']} ({s['size']} B) overflowed banks 7..9!", file=sys.stderr)
            return 1

    total = sum(bank_used.values())
    print(f"Compiled {len(compiled)} songs ({total} bytes total):")
    for bn in (7, 8, 9):
        print(f"  BANK{bn}: {len(banks[bn]):2d} songs, ~{bank_used[bn]:5d} / {BANK_CAP} bytes")
        write_bank_c(bn, banks[bn])
    write_defs_h(compiled, bank_map, (7, 8, 9))
    return 0


if __name__ == "__main__":
    sys.exit(main())
