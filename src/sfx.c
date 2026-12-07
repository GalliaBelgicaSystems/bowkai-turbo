#include "sfx.h"

/* NTSC 2A03 timer periods split into lo/hi bytes (hi pre-OR'd with $08 length counter) */
static const unsigned char note_lo[23] = {
    0,
    1015 & 0xFF, 904 & 0xFF, 853 & 0xFF, 677 & 0xFF,
    639 & 0xFF,  507 & 0xFF, 452 & 0xFF, 426 & 0xFF,
    338 & 0xFF,  319 & 0xFF, 253 & 0xFF, 225 & 0xFF,
    213 & 0xFF,  169 & 0xFF, 159 & 0xFF,
    760 & 0xFF,  569 & 0xFF, 380 & 0xFF, 284 & 0xFF,
    190 & 0xFF,  142 & 0xFF, 126 & 0xFF
};
static const unsigned char note_hi[23] = {
    0,
    (1015 >> 8) | 0x08, (904 >> 8) | 0x08, (853 >> 8) | 0x08, (677 >> 8) | 0x08,
    (639 >> 8) | 0x08,  (507 >> 8) | 0x08, (452 >> 8) | 0x08, (426 >> 8) | 0x08,
    (338 >> 8) | 0x08,  (319 >> 8) | 0x08, (253 >> 8) | 0x08, (225 >> 8) | 0x08,
    (213 >> 8) | 0x08,  (169 >> 8) | 0x08, (159 >> 8) | 0x08,
    (760 >> 8) | 0x08,  (569 >> 8) | 0x08, (380 >> 8) | 0x08, (284 >> 8) | 0x08,
    (190 >> 8) | 0x08,  (142 >> 8) | 0x08, (126 >> 8) | 0x08
};

enum {
    N_R = 0,
    N_A2 = 1,  N_B2,  N_C3,  N_E3,  N_F3,
    N_A3,      N_B3,  N_C4,  N_E4,  N_F4,
    N_A4,      N_B4,  N_C5,  N_E5,  N_F5,
    N_D3 = 16, N_G3,  N_D4,  N_G4,  N_D5,  N_G5,  N_A5
};

/* Title BGM (32 steps, tempo 10 frames/step) */
static const unsigned char title_lead[32] = {
    11, 0, 12, 13, 14, 0, 13, 12,
    11, 0, 9,  10, 9,  0, 6,  0,
    11, 0, 13, 14, 15, 0, 14, 13,
    12, 11, 9, 10, 11, 0, 0,  0
};
static const unsigned char title_bass[32] = {
    6, 0, 6, 0, 9, 0, 9, 0,
    5, 0, 5, 0, 4, 0, 4, 0,
    6, 0, 6, 0, 10, 0, 10, 0,
    7, 0, 4, 0, 6, 0, 6, 0
};

/* Battle BGM (32 steps, energetic tempo 7 frames/step) */
static const unsigned char battle_lead[32] = {
    11, 11, 14, 13, 12, 11, 9,  11,
    13, 0,  14, 15, 14, 13, 12, 9,
    11, 12, 13, 14, 11, 0,  15, 14,
    13, 12, 11, 9,  10, 9,  6,  0
};
static const unsigned char battle_harm[16] = {
    6, 9, 7, 6,  8, 9, 10, 7,
    6, 8, 6, 10, 8, 7, 5,  4
};
static const unsigned char battle_bass[32] = {
    6, 6, 0, 6, 9, 6, 7, 6,
    8, 8, 0, 8, 5, 5, 4, 4,
    6, 6, 0, 6, 10, 10, 9, 6,
    8, 7, 6, 4, 5, 4, 6, 4
};
static const unsigned char battle_drum[32] = {
    2, 0, 1, 0, 2, 1, 1, 0,
    2, 0, 1, 0, 2, 0, 1, 1,
    2, 0, 1, 0, 2, 1, 1, 0,
    2, 1, 2, 0, 2, 1, 2, 1
};

/* Victory Fanfare (16 steps, one-shot) */
static const unsigned char win_lead[16] = {
    11, 12, 13, 14, 0, 14, 15, 14,
    13, 14, 15, 0, 0, 0, 0, 0
};

/* Shared Japanese Taiko drum grooves (16 steps = 1 bar) */
static const unsigned char matsuri_drum[16] = {
    2, 0, 1, 0,  3, 0, 1, 2,
    0, 0, 2, 0,  3, 1, 0, 1
};
static const unsigned char oni_drum[16] = {
    2, 0, 1, 0,  3, 0, 2, 1,
    2, 1, 0, 2,  3, 0, 1, 3
};

/* Stage 1 (Bamboo Gauntlet / Dojo / Peaks): 120 BPM (7/8 ticks), bright Yo pentatonic */
static const unsigned char s1_lead[64] = {
    N_E5, N_R,  N_D5, N_C5,  N_A4, N_R,  N_C5, N_D5,  N_E5, N_R,  N_G5, N_R,  N_E5, N_D5, N_C5, N_R,
    N_D5, N_R,  N_E5, N_G5,  N_A5, N_R,  N_G5, N_E5,  N_D5, N_C5, N_A4, N_C5, N_D5, N_R,  N_R,  N_R,
    N_E5, N_R,  N_D5, N_C5,  N_A4, N_R,  N_C5, N_D5,  N_E5, N_G5, N_A5, N_R,  N_G5, N_E5, N_D5, N_R,
    N_C5, N_D5, N_E5, N_R,   N_D5, N_C5, N_A4, N_G4,  N_A4, N_R,  N_C5, N_R,  N_A4, N_R,  N_R,  N_R
};
static const unsigned char s1_harm[16] = {
    N_A3, N_E4, N_A3, N_E4, N_C4, N_G4, N_C4, N_G4,
    N_D4, N_A4, N_E4, N_B4, N_G3, N_D4, N_A3, N_E4
};
static const unsigned char s1_bass[32] = {
    N_A2, N_R, N_A3, N_R,  N_A2, N_R, N_A3, N_R,  N_C3, N_R, N_C4, N_R,  N_C3, N_R, N_G3, N_R,
    N_D3, N_R, N_D4, N_R,  N_E3, N_R, N_E4, N_R,  N_G3, N_R, N_D3, N_R,  N_A2, N_R, N_E3, N_R
};

/* Stage 2 (Oni Citadel / Fortress): 128.6 BPM (7 ticks), driving Hirajoshi combat groove */
static const unsigned char s2_lead[64] = {
    N_A4, N_A4, N_C5, N_R,   N_E5, N_R,  N_F5, N_E5,  N_C5, N_B4, N_A4, N_B4, N_C5, N_R,  N_E5, N_R,
    N_F5, N_R,  N_E5, N_C5,  N_B4, N_R,  N_C5, N_B4,  N_A4, N_R,  N_F4, N_E4, N_E4, N_R,  N_R,  N_R,
    N_A4, N_C5, N_E5, N_R,   N_F5, N_E5, N_C5, N_E5,  N_A5, N_R,  N_F5, N_E5, N_C5, N_B4, N_A4, N_R,
    N_F5, N_R,  N_E5, N_C5,  N_B4, N_C5, N_B4, N_A4,  N_A4, N_R,  N_E5, N_R,  N_A4, N_R,  N_R,  N_R
};
static const unsigned char s2_harm[16] = {
    N_E4, N_C4, N_A4, N_E4, N_F4, N_C4, N_E4, N_B3,
    N_F4, N_C4, N_E4, N_B3, N_A3, N_E4, N_E4, N_C4
};
static const unsigned char s2_bass[32] = {
    N_A2, N_A2, N_R, N_A3,  N_A2, N_R, N_A3, N_E3,  N_F3, N_F3, N_R, N_F3,  N_E3, N_R, N_B2, N_E3,
    N_F3, N_F3, N_R, N_C3,  N_E3, N_R, N_B2, N_E3,  N_A2, N_A3, N_E3, N_C3, N_A2, N_R, N_E3, N_R
};

/* Stage 3 (Mist Temple / Torii Shrine): 120 BPM (7/8 ticks), flowing E-In-sen koto groove */
static const unsigned char s3_lead[64] = {
    N_E5, N_R,  N_B4, N_C5,  N_E5, N_R,  N_F5, N_R,   N_E5, N_C5, N_B4, N_A4, N_B4, N_R,  N_R,  N_R,
    N_C5, N_R,  N_B4, N_A4,  N_F4, N_R,  N_A4, N_B4,  N_C5, N_E5, N_F5, N_E5, N_E5, N_R,  N_R,  N_R,
    N_A5, N_R,  N_F5, N_E5,  N_C5, N_R,  N_E5, N_F5,  N_E5, N_C5, N_B4, N_C5, N_E5, N_R,  N_R,  N_R,
    N_F5, N_E5, N_C5, N_B4,  N_A4, N_B4, N_C5, N_A4,  N_B4, N_R,  N_E5, N_R,  N_E5, N_R,  N_R,  N_R
};
static const unsigned char s3_harm[16] = {
    N_E4, N_B4, N_C5, N_B4, N_A4, N_E4, N_F4, N_E4,
    N_C4, N_G4, N_A4, N_E4, N_F4, N_C5, N_B4, N_E4
};
static const unsigned char s3_bass[32] = {
    N_E3, N_R, N_E4, N_R,  N_C3, N_R, N_C4, N_R,  N_A2, N_R, N_A3, N_R,  N_E3, N_R, N_B2, N_R,
    N_F3, N_R, N_C3, N_R,  N_A2, N_R, N_E3, N_R,  N_F3, N_R, N_A3, N_R,  N_E3, N_R, N_B2, N_R
};

/* Stage 4 (Demon Spire / Shadow Castle): 128.6 BPM (7 ticks), heroic Yo climax */
static const unsigned char s4_lead[64] = {
    N_D5, N_R,  N_E5, N_G5,  N_A5, N_R,  N_G5, N_E5,  N_D5, N_R,  N_B4, N_D5, N_E5, N_R,  N_R,  N_R,
    N_G5, N_R,  N_E5, N_D5,  N_C5, N_R,  N_D5, N_E5,  N_D5, N_B4, N_A4, N_G4, N_A4, N_R,  N_R,  N_R,
    N_D5, N_E5, N_G5, N_R,   N_A5, N_G5, N_E5, N_G5,  N_A5, N_R,  N_G5, N_E5, N_D5, N_B4, N_A4, N_R,
    N_C5, N_D5, N_E5, N_G5,  N_E5, N_D5, N_B4, N_A4,  N_D5, N_R,  N_A5, N_R,  N_D5, N_R,  N_R,  N_R
};
static const unsigned char s4_harm[16] = {
    N_D4, N_A4, N_D4, N_A4, N_B3, N_G4, N_E4, N_B4,
    N_C4, N_G4, N_D4, N_A4, N_G3, N_D4, N_A3, N_E4
};
static const unsigned char s4_bass[32] = {
    N_D3, N_D3, N_R, N_D4,  N_D3, N_R, N_A3, N_D4,  N_G3, N_G3, N_R, N_D3,  N_E3, N_R, N_B3, N_E3,
    N_C3, N_C3, N_R, N_G3,  N_D3, N_R, N_A3, N_D3,  N_G3, N_R, N_D3, N_R,  N_A2, N_R, N_D3, N_R
};

/* Indexed by track - BGM_STAGE1 (0..3); odd indices use 128.6 BPM & oni_drum */
static const unsigned char * const stage_lead[4] = { s1_lead, s2_lead, s3_lead, s4_lead };
static const unsigned char * const stage_harm[4] = { s1_harm, s2_harm, s3_harm, s4_harm };
static const unsigned char * const stage_bass[4] = { s1_bass, s2_bass, s3_bass, s4_bass };

static unsigned char sfx_id = 0;
static unsigned char sfx_tmr = 0;
static unsigned int  sfx_per = 0;
static unsigned char noise_sfx_tmr = 0;
static unsigned char bgm_track = BGM_OFF;
static unsigned char bgm_paused = 0;
static unsigned char bgm_step = 0;
static unsigned char bgm_tick = 0;
static unsigned char bgm_battle_tempo = 7;

static void play_sq1(unsigned char vol, unsigned int per) {
    APU_SQ1_SWEEP = 0x08;
    APU_SQ1_VOL = vol;
    APU_SQ1_LO = (unsigned char)(per & 0xFF);
    APU_SQ1_HI = (unsigned char)((per >> 8) & 0x07) | 0x08;
}

#define PLAY_SQ1_NOTE(vol, idx) do { \
    APU_SQ1_SWEEP = 0x08; \
    APU_SQ1_VOL = (vol); \
    APU_SQ1_LO = note_lo[idx]; \
    APU_SQ1_HI = note_hi[idx]; \
} while (0)

#define PLAY_SQ2_NOTE(vol, idx) do { \
    APU_SQ2_SWEEP = 0x08; \
    APU_SQ2_VOL = (vol); \
    APU_SQ2_LO = note_lo[idx]; \
    APU_SQ2_HI = note_hi[idx]; \
} while (0)

#define PLAY_TRI_NOTE(idx) do { \
    if (!(idx)) { \
        APU_TRI_CTRL = 0x00; \
    } else { \
        APU_TRI_CTRL = 0xFF; \
        APU_TRI_LO = note_lo[idx]; \
        APU_TRI_HI = note_hi[idx]; \
    } \
} while (0)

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
    bgm_paused = 0;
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
    switch (id) {
        case SFX_JUMP:   sfx_tmr = 9;  sfx_per = 360; break;
        case SFX_DRAW:   sfx_tmr = 4;  break;
        case SFX_SHOOT:  sfx_tmr = 8;  sfx_per = 180; noise_sfx_tmr = 6; break;
        case SFX_STICK:  sfx_tmr = 5;  sfx_per = 520; noise_sfx_tmr = 4; break;
        case SFX_PICKUP: sfx_tmr = 10; break;
        case SFX_CATCH:  sfx_tmr = 14; break;
        case SFX_DEATH:  sfx_tmr = 20; sfx_per = 260; noise_sfx_tmr = 16; break;
        case SFX_MENU:   sfx_tmr = 4;  break;
        case SFX_ACCEPT: sfx_tmr = 10; break;
        case SFX_WIN:    sfx_tmr = 22; break;
        case SFX_POWERUP:sfx_tmr = 15; break;
        case SFX_BOMB:   sfx_tmr = 18; sfx_per = 420; noise_sfx_tmr = 16; break;
        case SFX_SHIELD: sfx_tmr = 14; noise_sfx_tmr = 6; break;
        case SFX_DASH:   sfx_tmr = 6;  sfx_per = 320; noise_sfx_tmr = 5; break;
        case SFX_OVERTIME: sfx_tmr = 18; break;
        case SFX_BOOT:   sfx_tmr = 18; break;
        case SFX_PORTAL: sfx_tmr = 12; break;
        case SFX_BREAK:  sfx_tmr = 10; sfx_per = 300; noise_sfx_tmr = 10; break;
        case SFX_CLANG:  sfx_tmr = 8;  break;
        case SFX_HURT:   sfx_tmr = 12; sfx_per = 220; noise_sfx_tmr = 10; break;
        case SFX_SLIDE:  sfx_tmr = 5;  noise_sfx_tmr = 5; break;
        default:         sfx_tmr = 6;  break;
    }
}

void bgm_set_tempo_b0(unsigned char tempo) {
    bgm_battle_tempo = tempo;
    if (bgm_tick > tempo) bgm_tick = tempo;
}

void bgm_start_b0(unsigned char track) {
    bgm_track = track;
    bgm_step = 0;
    bgm_tick = 1;
    bgm_paused = 0;
    APU_SQ2_VOL = 0x30;
    APU_TRI_CTRL = 0x00;
    if (noise_sfx_tmr == 0) APU_NOISE_VOL = 0x30;
    if (sfx_tmr == 0) APU_SQ1_VOL = 0x30;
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

void sfx_update_b0(void) {
    unsigned char n, tempo;

    step_sfx();

    if (bgm_track == BGM_OFF || bgm_paused) {
        return;
    }

    bgm_tick--;
    if (bgm_tick > 0) return;

    if (bgm_track == BGM_TITLE) {
        bgm_tick = 10;
        n = title_lead[bgm_step];
        if (n) PLAY_SQ2_NOTE(0x75, n);
        else APU_SQ2_VOL = 0x30;

        n = title_bass[bgm_step];
        PLAY_TRI_NOTE(n);

        bgm_step = (bgm_step + 1) & 31;
    } else if (bgm_track == BGM_VICTORY) {
        bgm_tick = 8;
        n = win_lead[bgm_step];
        if (n) PLAY_SQ2_NOTE(0xB7, n);
        else APU_SQ2_VOL = 0x30;

        bgm_step++;
        if (bgm_step >= 16) {
            bgm_track = BGM_OFF;
            APU_SQ2_VOL = 0x30;
        }
    } else {
        const unsigned char *ld;
        const unsigned char *hm;
        const unsigned char *bs;
        const unsigned char *dr;
        unsigned char s32 = bgm_step & 31;
        unsigned char dr_step;
        unsigned char lmask;

        if (bgm_track >= BGM_STAGE1 && bgm_track <= BGM_STAGE4) {
            unsigned char si = bgm_track - BGM_STAGE1;
            ld = stage_lead[si];
            hm = stage_harm[si];
            bs = stage_bass[si];
            dr = (si & 1) ? oni_drum : matsuri_drum;
            lmask = 63;
            tempo = (si & 1) ? 7 : ((bgm_step & 1) ? 8 : 7);
            dr_step = bgm_step & 15;
        } else {
            ld = battle_lead;
            hm = battle_harm;
            bs = battle_bass;
            dr = battle_drum;
            lmask = 31;
            tempo = bgm_battle_tempo;
            dr_step = s32;
        }
        bgm_tick = tempo;

        n = ld[bgm_step];
        if (n) PLAY_SQ2_NOTE(0xB6, n);
        else APU_SQ2_VOL = 0x30;

        if (sfx_tmr == 0) {
            n = (bgm_step & 1) ? 0 : hm[(bgm_step >> 1) & 15];
            if (n) PLAY_SQ1_NOTE(0x73, n);
            else APU_SQ1_VOL = 0x30;
        }

        n = bs[s32];
        PLAY_TRI_NOTE(n);

        if (noise_sfx_tmr == 0) {
            n = dr[dr_step];
            if (n == 2) {
                APU_NOISE_VOL = 0x36;
                APU_NOISE_LO = 0x0C;
                APU_NOISE_HI = 0x08;
            } else if (n == 3) {
                APU_NOISE_VOL = 0x34;
                APU_NOISE_LO = 0x05;
                APU_NOISE_HI = 0x08;
            } else if (n == 1) {
                APU_NOISE_VOL = 0x32;
                APU_NOISE_LO = 0x02;
                APU_NOISE_HI = 0x08;
            } else {
                APU_NOISE_VOL = 0x30;
            }
        }

        bgm_step = (bgm_step + 1) & lmask;
    }
}
