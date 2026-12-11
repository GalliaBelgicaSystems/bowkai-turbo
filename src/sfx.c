/* BANK0: Audio engine — 22 SFX + 30 banked RETRO//DAW NES 2A03 BGM tracks.
 *
 * BGM songs live in dedicated MMC1 PRG banks (BANK7, BANK8, BANK9), compiled
 * from music .rdaw files by tools/compile_music.py. On each 16th-note boundary,
 * main.c's audio_frame() switches to the song's bank, calls music_step_bN()
 * to decode 1 row (4 channels) into ZEROPAGE, switches back to BANK0, and
 * calls bgm_apply_b0() to trigger notes. Every other frame stays in BANK0 and
 * steps smooth 60Hz software volume envelopes on SQ2, SQ1, and NOISE drums.
 */
#define MUSIC_DEFINE_TABLES
#include "game.h"
#include "sfx.h"

/* 96-note NES 2A03 Pulse period table (MIDI 24..119 = C1..B8), split LO/HI.
 * Matches RETRO//DAW's NES_PULSE_PERIOD[96]; HI has length-counter bit 0x08. */
static const unsigned char pulse_lo[96] = {
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xF1, 0x7F, 0x13,
    0xAD, 0x4D, 0xF3, 0x9D, 0x4C, 0x00, 0xB8, 0x74, 0x34, 0xF8, 0xBF, 0x89,
    0x56, 0x26, 0xF9, 0xCE, 0xA6, 0x80, 0x5C, 0x3A, 0x1A, 0xFB, 0xDF, 0xC4,
    0xAB, 0x93, 0x7C, 0x67, 0x52, 0x3F, 0x2D, 0x1C, 0x0C, 0xFD, 0xEF, 0xE1,
    0xD5, 0xC9, 0xBD, 0xB3, 0xA9, 0x9F, 0x96, 0x8E, 0x86, 0x7E, 0x77, 0x70,
    0x6A, 0x64, 0x5E, 0x59, 0x54, 0x4F, 0x4B, 0x46, 0x42, 0x3F, 0x3B, 0x38,
    0x34, 0x31, 0x2F, 0x2C, 0x29, 0x27, 0x25, 0x23, 0x21, 0x1F, 0x1D, 0x1B,
    0x1A, 0x18, 0x17, 0x15, 0x14, 0x13, 0x12, 0x11, 0x10, 0x0F, 0x0E, 0x0D
};
static const unsigned char pulse_hi[96] = {
    0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F,
    0x0E, 0x0E, 0x0D, 0x0D, 0x0D, 0x0D, 0x0C, 0x0C, 0x0C, 0x0B, 0x0B, 0x0B,
    0x0B, 0x0B, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x09, 0x09, 0x09,
    0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08
};

/* 96-note NES 2A03 Triangle period table (MIDI 24..119 = C1..B8), split LO/HI.
 * Matches RETRO//DAW's NES_TRIANGLE_PERIOD[96]; HI has length-counter bit 0x08. */
static const unsigned char tri_lo[96] = {
    0xAD, 0x4D, 0xF3, 0x9D, 0x4C, 0x00, 0xB8, 0x74, 0x34, 0xF8, 0xBF, 0x89,
    0x56, 0x26, 0xF9, 0xCE, 0xA6, 0x80, 0x5C, 0x3A, 0x1A, 0xFB, 0xDF, 0xC4,
    0xAB, 0x93, 0x7C, 0x67, 0x52, 0x3F, 0x2D, 0x1C, 0x0C, 0xFD, 0xEF, 0xE1,
    0xD5, 0xC9, 0xBD, 0xB3, 0xA9, 0x9F, 0x96, 0x8E, 0x86, 0x7E, 0x77, 0x70,
    0x6A, 0x64, 0x5E, 0x59, 0x54, 0x4F, 0x4B, 0x46, 0x42, 0x3F, 0x3B, 0x38,
    0x34, 0x31, 0x2F, 0x2C, 0x29, 0x27, 0x25, 0x23, 0x21, 0x1F, 0x1D, 0x1B,
    0x1A, 0x18, 0x17, 0x15, 0x14, 0x13, 0x12, 0x11, 0x10, 0x0F, 0x0E, 0x0D,
    0x0C, 0x0C, 0x0B, 0x0A, 0x0A, 0x09, 0x08, 0x08, 0x07, 0x07, 0x06, 0x06
};
static const unsigned char tri_hi[96] = {
    0x0E, 0x0E, 0x0D, 0x0D, 0x0D, 0x0D, 0x0C, 0x0C, 0x0C, 0x0B, 0x0B, 0x0B,
    0x0B, 0x0B, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x09, 0x09, 0x09,
    0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08
};

/* 60Hz software volume envelopes (8 frames, last value holds until note-off):
 * 0 = SHINOBUE (warm smooth sustain)
 * 1 = SHAMISEN (snappy bachi pluck)
 * 2 = KOTO     (bright fast pluck)
 * 3 = DRONE    (steady dark foundation)
 * 4 = PROWL    (bold arena lead) */
static const unsigned char env_tbl[5][8] = {
    { 5, 7, 8, 8, 8, 7, 7, 6 },
    { 9, 8, 6, 5, 4, 3, 2, 1 },
    { 8, 6, 4, 3, 2, 2, 1, 1 },
    { 5, 5, 5, 4, 4, 4, 3, 3 },
    { 8, 8, 7, 6, 5, 4, 3, 2 }
};

/* NES Noise drum periods & 6-frame decay envelopes for drum codes 1..7:
 * 1=KICK(O-daiko), 2=SNARE, 3=TOM L, 4=TOM H, 5=CLAP(Hyoshigi), 6=C-HAT, 7=O-HAT */
static const unsigned char drm_lo_tbl[8] = {
    0x00, 0x0F, 0x06, 0x0D, 0x09, 0x04, 0x02, 0x03
};
static const unsigned char drm_env_tbl[8][6] = {
    { 0, 0, 0, 0, 0, 0 },
    { 9, 6, 4, 2, 0, 0 },
    { 8, 6, 4, 2, 1, 0 },
    { 7, 5, 3, 1, 0, 0 },
    { 6, 4, 2, 1, 0, 0 },
    { 6, 3, 1, 0, 0, 0 },
    { 3, 1, 0, 0, 0, 0 },
    { 5, 3, 2, 1, 0, 0 }
};

/* Arena -> dedicated fight theme lookup (matches src/arenas_content.h order) */
static const unsigned char arena_bgm_tbl[ARENA_COUNT] = {
    BGM_ARENA_DOJO,
    BGM_ARENA_TORII,
    BGM_ARENA_ONI,
    BGM_ARENA_PEAKS,
    BGM_ARENA_TEMPLE,
    BGM_ARENA_KEEP
};

/* Boss type (0..13 from src/game.h) -> dedicated Yokai boss theme */
static const unsigned char boss_bgm_tbl[14] = {
    BGM_BOSS_SHOGUN,      /*  0: BOSS_TENGU */
    BGM_BOSS_SHOGUN,      /*  1: BOSS_SHOGUN */
    BGM_BOSS_OROCHI,      /*  2: BOSS_OROCHI */
    BGM_BOSS_TAMAMO,      /*  3: BOSS_TAMAMO */
    BGM_BOSS_SHOGUN,      /*  4: BOSS_KENSHIN */
    BGM_BOSS_SHOGUN,      /*  5: BOSS_NOBUNAGA */
    BGM_BOSS_OROCHI,      /*  6: BOSS_SHINGEN */
    BGM_BOSS_TAMAMO,      /*  7: BOSS_YUKIMURA */
    BGM_BOSS_YUKIONNA,    /*  8: BOSS_YUKIONNA */
    BGM_BOSS_TSUCHIGUMO,  /*  9: BOSS_TSUCHIGUMO */
    BGM_BOSS_ONI,         /* 10: BOSS_ONI */
    BGM_BOSS_GASHADOKURO, /* 11: BOSS_GASHADOKURO */
    BGM_BOSS_OROCHI,      /* 12: BOSS_OROCHI_FULL */
    BGM_BOSS_NUREONNA     /* 13: BOSS_NUREONNA */
};

/* ZEROPAGE music decoder state (zero cost in $0300-$07FF BSS / C stack!) */
#pragma bss-name(push, "ZEROPAGE")
unsigned char bgm_local;
unsigned char bgm_need_init;
unsigned char bgm_step_hi;
unsigned char bgm_step_lo;
unsigned char bgm_sq2_cfg;
unsigned char bgm_sq1_cfg;
unsigned int  bgm_total_rows;
unsigned int  bgm_row;
const unsigned char *bgm_p_sq2;
const unsigned char *bgm_p_sq1;
const unsigned char *bgm_p_tri;
unsigned char bgm_w_sq2;
unsigned char bgm_w_sq1;
unsigned char bgm_w_tri;
unsigned char bgm_ev_sq2;
unsigned char bgm_ev_sq1;
unsigned char bgm_ev_tri;
unsigned char bgm_ev_drm;
static unsigned char bgm_track;
static unsigned char bgm_bank;
static unsigned char bgm_paused;
static unsigned char bgm_tick;
static unsigned char bgm_accum_lo;
static unsigned char sq2_on;
static unsigned char sq2_env_pos;
static unsigned char sq1_on;
static unsigned char sq1_env_pos;
static unsigned char drm_kind;
static unsigned char drm_pos;
#pragma bss-name(pop)

static unsigned char sfx_id = 0;
static unsigned char sfx_tmr = 0;
static unsigned int  sfx_per = 0;
static unsigned char noise_sfx_tmr = 0;

static void play_sq1(unsigned char vol, unsigned int per) {
    APU_SQ1_SWEEP = 0x08;
    APU_SQ1_VOL = vol;
    APU_SQ1_LO = (unsigned char)(per & 0xFF);
    APU_SQ1_HI = (unsigned char)((per >> 8) & 0x07) | 0x08;
}

void sfx_init_b0(void) {
    APU_STATUS = 0x0F;
    APU_SQ1_VOL = 0x30;
    APU_SQ2_VOL = 0x30;
    APU_TRI_CTRL = 0x00;
    APU_NOISE_VOL = 0x30;
    sfx_id = SFX_NONE;
    sfx_tmr = 0;
    noise_sfx_tmr = 0;
    bgm_track = BGM_OFF;
    bgm_bank = 0;
    bgm_paused = 0;
    sq2_on = 0;
    sq1_on = 0;
    drm_kind = 0;
}

/* Explicit SFX priority tiers (higher value protects active sound from lower-tier clicks) */
static const unsigned char sfx_prio[22] = {
    0, /* SFX_NONE */
    1, /* SFX_JUMP */
    1, /* SFX_DRAW */
    1, /* SFX_SHOOT */
    1, /* SFX_STICK */
    1, /* SFX_PICKUP */
    2, /* SFX_CATCH */
    3, /* SFX_DEATH */
    1, /* SFX_MENU */
    2, /* SFX_ACCEPT */
    4, /* SFX_WIN */
    2, /* SFX_POWERUP */
    2, /* SFX_BOMB */
    2, /* SFX_SHIELD */
    1, /* SFX_DASH */
    3, /* SFX_OVERTIME */
    2, /* SFX_BOOT */
    1, /* SFX_PORTAL */
    1, /* SFX_BREAK */
    1, /* SFX_CLANG */
    3, /* SFX_HURT */
    0  /* SFX_SLIDE */
};

void sfx_trigger_b0(unsigned char id) {
    if (id == SFX_NONE || id >= sizeof(sfx_prio)) return;
    /* Protect higher-priority SFX (e.g. WIN/DEATH/CATCH) from lower-priority replacement */
    if (sfx_tmr > 0 && sfx_prio[id] < sfx_prio[sfx_id]) {
        return;
    }
    sfx_id = id;
    sfx_tmr = 0;
    /* Mute BGM SQ1 envelope so SFX owns SQ1 cleanly without stale sustain */
    sq1_on = 0;
    switch (id) {
        case SFX_JUMP:     sfx_tmr = 9;  sfx_per = 360; break;
        case SFX_DRAW:     sfx_tmr = 4;  break;
        case SFX_SHOOT:    sfx_tmr = 8;  sfx_per = 180; noise_sfx_tmr = 6; break;
        case SFX_STICK:    sfx_tmr = 5;  sfx_per = 520; noise_sfx_tmr = 4; break;
        case SFX_PICKUP:   sfx_tmr = 10; break;
        case SFX_CATCH:    sfx_tmr = 14; break;
        case SFX_DEATH:    sfx_tmr = 20; sfx_per = 260; noise_sfx_tmr = 16; break;
        case SFX_MENU:     sfx_tmr = 4;  break;
        case SFX_ACCEPT:   sfx_tmr = 10; break;
        case SFX_WIN:      sfx_tmr = 22; break;
        case SFX_POWERUP:  sfx_tmr = 15; break;
        case SFX_BOMB:     sfx_tmr = 18; sfx_per = 420; noise_sfx_tmr = 16; break;
        case SFX_SHIELD:   sfx_tmr = 14; noise_sfx_tmr = 6; break;
        case SFX_DASH:     sfx_tmr = 6;  sfx_per = 320; noise_sfx_tmr = 5; break;
        case SFX_OVERTIME: sfx_tmr = 18; break;
        case SFX_BOOT:     sfx_tmr = 18; break;
        case SFX_PORTAL:   sfx_tmr = 12; break;
        case SFX_BREAK:    sfx_tmr = 10; sfx_per = 300; noise_sfx_tmr = 10; break;
        case SFX_CLANG:    sfx_tmr = 8;  break;
        case SFX_HURT:     sfx_tmr = 12; sfx_per = 220; noise_sfx_tmr = 10; break;
        case SFX_SLIDE:    sfx_tmr = 5;  noise_sfx_tmr = 5; break;
        default:           sfx_tmr = 6;  break;
    }
    if (noise_sfx_tmr > 0) drm_kind = 0;
}

void bgm_start_b0(unsigned char track) {
    if (track >= BGM_COUNT) track = BGM_OFF;
    bgm_track = track;
    bgm_bank = bgm_song_bank[track];
    bgm_local = bgm_song_local[track];
    bgm_need_init = (track != BGM_OFF) ? 1 : 0;
    bgm_tick = 1;
    bgm_accum_lo = 0;
    bgm_paused = 0;
    sq2_on = 0;
    sq1_on = 0;
    drm_kind = 0;
    APU_SQ2_VOL = 0x30;
    APU_TRI_CTRL = 0x00;
    if (noise_sfx_tmr == 0) APU_NOISE_VOL = 0x30;
    if (sfx_tmr == 0) APU_SQ1_VOL = 0x30;
}

void bgm_start_round_b0(void) {
    unsigned char trk;
    if (!music_on) {
        bgm_start_b0(BGM_OFF);
        return;
    }
    if (game_mode == MODE_ADVENTURE) {
        if (adv_boss_rush || (adv.boss_lock && adv.boss_active)) {
            trk = (adv.boss_type < 14) ? boss_bgm_tbl[adv.boss_type] : BGM_BOSS_SHOGUN;
        } else {
            trk = (unsigned char)(BGM_STAGE1 + ((adv.stage < 12) ? adv.stage : 0));
        }
    } else if (game_mode == MODE_TRIALS) {
        trk = BGM_TRIALS;
    } else {
        trk = arena_bgm_tbl[(arena_idx < ARENA_COUNT) ? arena_idx : 0];
    }
    bgm_start_b0(trk);
}

void bgm_pause_b0(unsigned char paused) {
    bgm_paused = paused;
    if (paused) {
        APU_SQ2_VOL = 0x30;
        APU_TRI_CTRL = 0x00;
        if (noise_sfx_tmr == 0) APU_NOISE_VOL = 0x30;
        if (sfx_tmr == 0) APU_SQ1_VOL = 0x30;
    }
}

void bgm_stop_b0(void) {
    bgm_start_b0(BGM_OFF);
}

static void step_sfx(void) {
    unsigned int p;
    if (noise_sfx_tmr > 0) {
        noise_sfx_tmr--;
        if (sfx_id == SFX_SHOOT) {
            APU_NOISE_VOL = 0x30 | (noise_sfx_tmr + 3);
            APU_NOISE_LO = 0x03;
            APU_NOISE_HI = 0x08;
        } else if (sfx_id == SFX_DEATH || sfx_id == SFX_BOMB) {
            APU_NOISE_VOL = 0x30 | (noise_sfx_tmr > 12 ? 12 : noise_sfx_tmr);
            APU_NOISE_LO = (sfx_id == SFX_BOMB) ? 0x0E : 0x0C;
            APU_NOISE_HI = 0x08;
        } else if (sfx_id == SFX_SLIDE) {
            APU_NOISE_VOL = 0x30 | 3;
            APU_NOISE_LO = 0x05;
            APU_NOISE_HI = 0x08;
        } else {
            APU_NOISE_VOL = 0x30 | 4;
            APU_NOISE_LO = 0x0A;
            APU_NOISE_HI = 0x08;
        }
        if (noise_sfx_tmr == 0) {
            APU_NOISE_VOL = 0x30;
        }
    }

    if (sfx_tmr == 0) return;
    sfx_tmr--;

    switch (sfx_id) {
        case SFX_JUMP:
            sfx_per -= 24;
            play_sq1(0x76, sfx_per);
            break;
        case SFX_DRAW:
            play_sq1(0x34, 420);
            break;
        case SFX_SHOOT:
            sfx_per += 28;
            play_sq1(0xB8, sfx_per);
            break;
        case SFX_STICK:
            sfx_per += 30;
            play_sq1(0x35, sfx_per);
            break;
        case SFX_PICKUP:
            play_sq1(0x77, sfx_tmr > 5 ? 253 : 169);
            break;
        case SFX_CATCH:
            play_sq1(0xB9, (sfx_tmr & 2) ? 159 : 126);
            break;
        case SFX_DEATH:
            sfx_per += 26;
            play_sq1(0x79, sfx_per);
            break;
        case SFX_MENU:
            play_sq1(0x75, 225);
            break;
        case SFX_ACCEPT:
            play_sq1(0x78, sfx_tmr > 5 ? 253 : 169);
            break;
        case SFX_WIN:
            if (sfx_tmr > 16) p = 253;
            else if (sfx_tmr > 10) p = 213;
            else p = 169;
            play_sq1(0xB8, p);
            break;
        case SFX_POWERUP:
            if (sfx_tmr > 10) p = 338;
            else if (sfx_tmr > 5) p = 253;
            else p = 169;
            play_sq1(0xB9, p);
            break;
        case SFX_BOMB:
            sfx_per += 20;
            play_sq1(0x78, sfx_per);
            break;
        case SFX_SHIELD:
            play_sq1(0xB9, (sfx_tmr & 2) ? 169 : 213);
            break;
        case SFX_DASH:
            sfx_per -= 24;
            play_sq1(0x76, sfx_per);
            break;
        case SFX_OVERTIME:
            if (sfx_tmr > 12) p = 338;
            else if (sfx_tmr > 6) p = 253;
            else p = 169;
            play_sq1(0xB9, p);
            break;
        case SFX_BOOT:
            if (sfx_tmr > 12) p = 253;      /* A4 */
            else if (sfx_tmr > 6) p = 213;  /* C5 */
            else p = 169;                   /* E5 */
            play_sq1(0xB8, p);
            break;
        case SFX_PORTAL:
            play_sq1(0xB7, (sfx_tmr & 2) ? 142 : 213);
            break;
        case SFX_BREAK:
            sfx_per += 34;
            play_sq1(0x76, sfx_per);
            break;
        case SFX_CLANG:
            play_sq1(0xB9, (sfx_tmr > 4) ? 126 : 169);
            break;
        case SFX_HURT:
            sfx_per += 38;
            play_sq1(0xB9, sfx_per);
            break;
        default:
            break;
    }

    if (sfx_tmr == 0) {
        APU_SQ1_VOL = 0x30;
        sfx_id = SFX_NONE;
    }
}

/* Step 60Hz software volume envelopes for SQ2, SQ1, and NOISE drums. */
static void step_bgm_envelopes(void) {
    unsigned char v;
    if (sq2_on) {
        v = env_tbl[bgm_sq2_cfg & 0x07][sq2_env_pos];
        APU_SQ2_VOL = (bgm_sq2_cfg & 0xC0) | 0x30 | v;
        if (sq2_env_pos < 7) sq2_env_pos++;
    }
    if (sfx_tmr == 0 && sq1_on && bgm_sq1_cfg != 0xFF) {
        v = env_tbl[bgm_sq1_cfg & 0x07][sq1_env_pos];
        if (v > 2) v -= 2;
        else if (v > 0) v = 1;
        APU_SQ1_VOL = (bgm_sq1_cfg & 0xC0) | 0x30 | v;
        if (sq1_env_pos < 7) sq1_env_pos++;
    }
    if (noise_sfx_tmr == 0 && drm_kind) {
        v = drm_env_tbl[drm_kind][drm_pos];
        APU_NOISE_VOL = 0x30 | v;
        if (v == 0 || drm_pos >= 5) {
            drm_kind = 0;
        } else {
            drm_pos++;
        }
    }
}

/* Called every frame from main.c's audio_frame().
 * Returns 0 if no music bank decode is needed this frame, or the PRG bank (7..9)
 * to map before calling music_step_bN() and bgm_apply_b0(). */
unsigned char sfx_pre_b0(void) {
    unsigned int acc;
    step_sfx();

    if (bgm_track == BGM_OFF || bgm_paused) {
        return 0;
    }

    /* Automatically switch to the exact Yokai boss theme the instant any
     * Adventure boss lock engages (covers all 12 stages AND Boss Rush!). */
    if (music_on && game_mode == MODE_ADVENTURE &&
        adv.boss_lock && adv.boss_active && adv.boss_hp > 0 &&
        bgm_track != BGM_VICTORY) {
        unsigned char want = (adv.boss_type < 14) ? boss_bgm_tbl[adv.boss_type] : BGM_BOSS_SHOGUN;
        if (bgm_track != want) {
            bgm_start_b0(want);
        }
    }

    if (bgm_need_init) {
        return bgm_bank;
    }

    step_bgm_envelopes();

    bgm_tick--;
    if (bgm_tick > 0) {
        return 0;
    }

    /* Exact 8.8 fixed-point 60Hz BPM clock */
    acc = (unsigned int)bgm_accum_lo + (unsigned int)bgm_step_lo;
    bgm_accum_lo = (unsigned char)(acc & 0xFF);
    bgm_tick = (unsigned char)(bgm_step_hi + (unsigned char)(acc >> 8));
    if (bgm_tick == 0) bgm_tick = 1;
    return bgm_bank;
}

/* Called right after music_step_bN() returns to BANK0: writes newly triggered
 * notes to NES 2A03 APU registers and arms 60Hz envelopes (zero-click). */
void bgm_apply_b0(void) {
    unsigned char ev, idx, v;

    /* On first row after bgm_need_init, arm the first row's tempo countdown now
     * that music_step_bN() populated bgm_step_hi/lo. */
    if (bgm_row == 1 && bgm_tick <= 1) {
        unsigned int acc = (unsigned int)bgm_accum_lo + (unsigned int)bgm_step_lo;
        bgm_accum_lo = (unsigned char)(acc & 0xFF);
        bgm_tick = (unsigned char)(bgm_step_hi + (unsigned char)(acc >> 8));
        if (bgm_tick == 0) bgm_tick = 1;
    }

    /* SQ2 (Lead) */
    ev = bgm_ev_sq2;
    if (ev == 97) {
        sq2_on = 0;
        APU_SQ2_VOL = 0x30;
    } else if (ev > 0 && ev <= 96) {
        idx = (unsigned char)(ev - 1);
        sq2_on = 1;
        sq2_env_pos = 1;
        v = env_tbl[bgm_sq2_cfg & 0x07][0];
        APU_SQ2_SWEEP = 0x08;
        APU_SQ2_VOL = (bgm_sq2_cfg & 0xC0) | 0x30 | v;
        APU_SQ2_LO = pulse_lo[idx];
        APU_SQ2_HI = pulse_hi[idx];
    }

    /* SQ1 (Rhythm / Drone — yields cleanly to SFX) */
    if (sfx_tmr == 0 && bgm_sq1_cfg != 0xFF) {
        ev = bgm_ev_sq1;
        if (ev == 97) {
            sq1_on = 0;
            APU_SQ1_VOL = 0x30;
        } else if (ev > 0 && ev <= 96) {
            idx = (unsigned char)(ev - 1);
            sq1_on = 1;
            sq1_env_pos = 1;
            v = env_tbl[bgm_sq1_cfg & 0x07][0];
            if (v > 2) v -= 2;
            else if (v > 0) v = 1;
            APU_SQ1_SWEEP = 0x08;
            APU_SQ1_VOL = (bgm_sq1_cfg & 0xC0) | 0x30 | v;
            APU_SQ1_LO = pulse_lo[idx];
            APU_SQ1_HI = pulse_hi[idx];
        }
    }

    /* TRI (Bass) */
    ev = bgm_ev_tri;
    if (ev == 97) {
        APU_TRI_CTRL = 0x00;
    } else if (ev > 0 && ev <= 96) {
        idx = (unsigned char)(ev - 1);
        APU_TRI_CTRL = 0xFF;
        APU_TRI_LO = tri_lo[idx];
        APU_TRI_HI = tri_hi[idx];
    }

    /* NOISE (Taiko / Action Drums — yields cleanly to noise SFX) */
    if (noise_sfx_tmr == 0) {
        ev = bgm_ev_drm;
        if (ev > 0 && ev < 8) {
            drm_kind = ev;
            drm_pos = 1;
            APU_NOISE_VOL = 0x30 | drm_env_tbl[ev][0];
            APU_NOISE_LO = drm_lo_tbl[ev];
            APU_NOISE_HI = 0x08;
        }
    }
}
