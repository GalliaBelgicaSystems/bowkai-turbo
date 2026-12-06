#include "sfx.h"

/* NTSC 2A03 timer periods for Japanese Hirajoshi / In pentatonic notes */
/* Notes: 0=REST, 1=A2, 2=B2, 3=C3, 4=E3, 5=F3, 6=A3, 7=B3, 8=C4, 9=E4, 10=F4, 11=A4, 12=B4, 13=C5, 14=E5, 15=F5 */
static const unsigned int note_periods[16] = {
    0,
    1015, /* 1: A2 */
    904,  /* 2: B2 */
    853,  /* 3: C3 */
    677,  /* 4: E3 */
    639,  /* 5: F3 */
    507,  /* 6: A3 */
    452,  /* 7: B3 */
    426,  /* 8: C4 */
    338,  /* 9: E4 */
    319,  /* 10: F4 */
    253,  /* 11: A4 */
    225,  /* 12: B4 */
    213,  /* 13: C5 */
    169,  /* 14: E5 */
    159   /* 15: F5 */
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
static const unsigned char battle_harm[32] = {
    6, 0, 9, 0, 7, 0, 6, 0,
    8, 0, 9, 0, 10, 0, 7, 0,
    6, 0, 8, 0, 6, 0, 10, 0,
    8, 0, 7, 0, 5, 0, 4, 0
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

static unsigned char sfx_id = 0;
static unsigned char sfx_tmr = 0;
static unsigned char noise_sfx_tmr = 0;
static unsigned char bgm_track = BGM_OFF;
static unsigned char bgm_paused = 0;
static unsigned char bgm_step = 0;
static unsigned char bgm_tick = 0;

static void play_sq1(unsigned char vol, unsigned int per) {
    APU_SQ1_SWEEP = 0x08;
    APU_SQ1_VOL = vol;
    APU_SQ1_LO = (unsigned char)(per & 0xFF);
    APU_SQ1_HI = (unsigned char)((per >> 8) & 0x07) | 0x08;
}

static void play_sq2(unsigned char vol, unsigned int per) {
    APU_SQ2_SWEEP = 0x08;
    APU_SQ2_VOL = vol;
    APU_SQ2_LO = (unsigned char)(per & 0xFF);
    APU_SQ2_HI = (unsigned char)((per >> 8) & 0x07) | 0x08;
}

static void play_tri(unsigned int per) {
    if (per == 0) {
        APU_TRI_CTRL = 0x00;
        return;
    }
    APU_TRI_CTRL = 0xFF;
    APU_TRI_LO = (unsigned char)(per & 0xFF);
    APU_TRI_HI = (unsigned char)((per >> 8) & 0x07) | 0x08;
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
    bgm_paused = 0;
}

void sfx_trigger_b0(unsigned char id) {
    if (id == SFX_NONE) return;
    /* Higher-priority SFX like DEATH/CATCH/WIN don't get cut off by tiny clicks */
    if (sfx_tmr > 0 && (sfx_id == SFX_DEATH || sfx_id == SFX_WIN) && id < SFX_DEATH) {
        return;
    }
    sfx_id = id;
    sfx_tmr = 0;
    switch (id) {
        case SFX_JUMP:   sfx_tmr = 9;  break;
        case SFX_DRAW:   sfx_tmr = 4;  break;
        case SFX_SHOOT:  sfx_tmr = 8;  noise_sfx_tmr = 6; break;
        case SFX_STICK:  sfx_tmr = 5;  noise_sfx_tmr = 4; break;
        case SFX_PICKUP: sfx_tmr = 10; break;
        case SFX_CATCH:  sfx_tmr = 14; break;
        case SFX_DEATH:  sfx_tmr = 20; noise_sfx_tmr = 16; break;
        case SFX_MENU:   sfx_tmr = 4;  break;
        case SFX_ACCEPT: sfx_tmr = 10; break;
        case SFX_WIN:    sfx_tmr = 22; break;
        case SFX_POWERUP:sfx_tmr = 15; break;
        case SFX_BOMB:   sfx_tmr = 18; noise_sfx_tmr = 16; break;
        case SFX_SHIELD: sfx_tmr = 14; noise_sfx_tmr = 6; break;
        default:         sfx_tmr = 6;  break;
    }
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
            p = 360 - ((9 - sfx_tmr) * 24);
            play_sq1(0x76, p);
            break;
        case SFX_DRAW:
            play_sq1(0x34, 420);
            break;
        case SFX_SHOOT:
            p = 180 + ((8 - sfx_tmr) * 28);
            play_sq1(0xB8, p);
            break;
        case SFX_STICK:
            play_sq1(0x35, 520 + (5 - sfx_tmr) * 30);
            break;
        case SFX_PICKUP:
            play_sq1(0x77, sfx_tmr > 5 ? 253 : 169);
            break;
        case SFX_CATCH:
            play_sq1(0xB9, (sfx_tmr & 2) ? 159 : 126);
            break;
        case SFX_DEATH:
            p = 260 + ((20 - sfx_tmr) * 26);
            play_sq1(0x79, p);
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
            play_sq1(0x78, 420 + (18 - sfx_tmr) * 20);
            break;
        case SFX_SHIELD:
            play_sq1(0xB9, (sfx_tmr & 2) ? 169 : 213);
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

    if (bgm_track == BGM_TITLE) tempo = 10;
    else if (bgm_track == BGM_BATTLE) tempo = 7;
    else tempo = 8;
    bgm_tick = tempo;

    if (bgm_track == BGM_TITLE) {
        n = title_lead[bgm_step];
        if (n) play_sq2(0x75, note_periods[n]);
        else APU_SQ2_VOL = 0x30;

        n = title_bass[bgm_step];
        play_tri(note_periods[n]);

        bgm_step = (bgm_step + 1) & 31;
    } else if (bgm_track == BGM_BATTLE) {
        n = battle_lead[bgm_step];
        if (n) play_sq2(0xB6, note_periods[n]);
        else APU_SQ2_VOL = 0x30;

        if (sfx_tmr == 0) {
            n = battle_harm[bgm_step];
            if (n) play_sq1(0x73, note_periods[n]);
            else APU_SQ1_VOL = 0x30;
        }

        n = battle_bass[bgm_step];
        play_tri(note_periods[n]);

        if (noise_sfx_tmr == 0) {
            n = battle_drum[bgm_step];
            if (n == 2) {
                APU_NOISE_VOL = 0x35;
                APU_NOISE_LO = 0x0B;
                APU_NOISE_HI = 0x08;
            } else if (n == 1) {
                APU_NOISE_VOL = 0x32;
                APU_NOISE_LO = 0x02;
                APU_NOISE_HI = 0x08;
            } else {
                APU_NOISE_VOL = 0x30;
            }
        }

        bgm_step = (bgm_step + 1) & 31;
    } else if (bgm_track == BGM_VICTORY) {
        n = win_lead[bgm_step];
        if (n) play_sq2(0xB7, note_periods[n]);
        else APU_SQ2_VOL = 0x30;

        bgm_step++;
        if (bgm_step >= 16) {
            bgm_track = BGM_OFF;
            APU_SQ2_VOL = 0x30;
        }
    }
}
