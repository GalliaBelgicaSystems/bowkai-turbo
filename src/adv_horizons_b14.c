#include "game.h"
#include "sfx.h"

/* Bank 14: Flat-stage Layered Biome Horizon Panoramas (Bank 51 Ice & Bank 52 Hell).
   Runs once per stage load inside adv_decode_rle_fixed (with PPU off).
   Compiled with -O -Cl so loops are tiny & fast in BANK14 (8.7 KB free). */

#define B14_IS_GND(x) (((x) >= 0x60 && (x) <= 0x67) || (x) == TILE_ICE)

static const unsigned char b14_qinv[4] = { 0xFC, 0xF3, 0xCF, 0x3F };
static const unsigned char b14_qval[16] = {
    0x00, 0x00, 0x00, 0x00,
    0x01, 0x04, 0x10, 0x40,
    0x02, 0x08, 0x20, 0x80,
    0x03, 0x0C, 0x30, 0xC0
};

static unsigned char b14_2x2_empty(unsigned char r, unsigned char c) {
    unsigned char *p = arena_map + ((unsigned int)r << 8) + c;
    return (unsigned char)((p[0] | p[1] | p[256] | p[257]) == 0);
}

static void b14_set_attr_rc(unsigned char r, unsigned char c, unsigned char pal4) {
    unsigned char sr = (unsigned char)(r + ARENA_ROW_OFF);
    unsigned char q = (unsigned char)((sr & 2) | ((c & 2) >> 1));
    unsigned int idx = (((unsigned int)sr >> 2) << 6) | (c >> 2);
    adv_attrs[idx] = (unsigned char)((adv_attrs[idx] & b14_qinv[q]) | b14_qval[pal4 | q]);
}

static void b14_paint_ridge(unsigned char fr, unsigned char max_c, unsigned char pal4, unsigned char is_hell) {
    unsigned char c, run, i, ph;
    unsigned char *p, *p_dn;
    unsigned char r_top = (unsigned char)(fr - 2);
    for (c = 2; (unsigned char)(c + 6) < max_c; ) {
        audio_pump_fixed();
        run = 0;
        while ((unsigned char)(c + (run << 1)) < max_c && run < 4 &&
               arena_map[((unsigned int)fr << 8) + c + (run << 1)] == 0xF2 &&
               b14_2x2_empty(r_top, (unsigned char)(c + (run << 1)))) {
            run++;
        }
        if (run >= 3) {
            ph = is_hell ? (unsigned char)(((c >> 3) + (fr >> 1)) & 3)
                         : (unsigned char)((c >> 3) & 3);
            p = arena_map + ((unsigned int)r_top << 8) + c;
            p_dn = p + 256;
            if (!is_hell && fr == 17) {
                ph = (unsigned char)((((c >> 3) + 1) & 1) ? 1 : 0);
            }
            if ((ph & 1) == 0 && run >= 4) {
                p[2] = 0xFC; p[3] = 0xFA; p[4] = 0xFB; p[5] = 0xFD;
                p_dn[0] = 0xFC; p_dn[1] = 0xFA; p_dn[2] = 0x01; p_dn[3] = 0x01;
                p_dn[4] = 0x01; p_dn[5] = 0x01; p_dn[6] = 0xFB; p_dn[7] = 0xFD;
                for (i = 0; i < 8; i = (unsigned char)(i + 2)) b14_set_attr_rc(r_top, (unsigned char)(c + i), pal4);
                if (is_hell && r_top >= 13 && b14_2x2_empty((unsigned char)(r_top - 2), (unsigned char)(c + 2))) {
                    arena_map[((unsigned int)(r_top - 1) << 8) + c + 3] = 0xEB;
                    b14_set_attr_rc((unsigned char)(r_top - 2), (unsigned char)(c + 2), 8);
                }
                c = (unsigned char)(c + 10);
            } else if ((ph & 1) == 0) {
                if (!is_hell && fr == 17) {
                    p_dn[0] = 0xFC; p_dn[1] = 0xFA; p_dn[2] = 0xFB;
                    p_dn[3] = 0xFA; p_dn[4] = 0xFB; p_dn[5] = 0xFD;
                } else {
                    p[2] = 0xFC; p[3] = 0xFA; p[4] = 0xFD;
                    p_dn[0] = 0xFC; p_dn[1] = 0xFA; p_dn[2] = 0x01; p_dn[3] = 0x01;
                    p_dn[4] = 0xFB; p_dn[5] = 0xFD;
                    if (is_hell && r_top >= 13 && b14_2x2_empty((unsigned char)(r_top - 2), (unsigned char)(c + 2))) {
                        arena_map[((unsigned int)(r_top - 1) << 8) + c + 3] = 0xEB;
                        b14_set_attr_rc((unsigned char)(r_top - 2), (unsigned char)(c + 2), 8);
                    }
                }
                for (i = 0; i < 6; i = (unsigned char)(i + 2)) b14_set_attr_rc(r_top, (unsigned char)(c + i), pal4);
                c = (unsigned char)(c + 8);
            } else {
                p[2] = 0xFE;
                p_dn[0] = 0xED; p_dn[1] = 0xEC; p_dn[2] = 0xFF;
                p_dn[3] = 0xEE; p_dn[4] = 0xEC; p_dn[5] = 0xED;
                for (i = 0; i < 6; i = (unsigned char)(i + 2)) b14_set_attr_rc(r_top, (unsigned char)(c + i), pal4);
                c = (unsigned char)(c + 8);
            }
        } else {
            c = (unsigned char)(c + 2);
        }
    }
}

/* Bank 51 Ice Biome Layered Horizon Panorama for flat Stage 5 (rows == 26). */
static void adv_paint_ice_horizon_b14(void) {
    unsigned char max_c, c, ph, cld_r;
    unsigned char *p;

    max_c = (unsigned char)(adv.cols & 0xFE);

    /* Pass I1: Calm Frozen Lake horizon strip (r=21..22 ONLY, Pal 0).
       Leave r=23..24 clean dark sky above r=25 crimson pit spikes so every
       pit hazard is 100% unmistakable, and do not clutter walkable snow tops! */
    for (c = 0; c < max_c; c = (unsigned char)(c + 2)) {
        audio_pump_fixed();
        if (b14_2x2_empty(21, c)) {
            p = arena_map + (21U << 8) + c;
            p[0] = 0xF6; p[1] = 0xF7;
            p[256] = 0xF8; p[257] = 0xF9;
            b14_set_attr_rc(21, c, 0);
        }
    }

    /* Pass I2: Distant Snow-Dusted Pine Forest (r=19..20, Pal 0 — calm winter indigo,
       leaving Pal 2 dedicated exclusively to high-contrast crimson danger spikes!) */
    for (c = 0; c < max_c; c = (unsigned char)(c + 2)) {
        audio_pump_fixed();
        if (b14_2x2_empty(19, c)) {
            p = arena_map + (19U << 8) + c;
            p[0] = 0xF2; p[1] = 0xF3;
            p[256] = 0xF4; p[257] = 0xF5;
            b14_set_attr_rc(19, c, 0);
        }
    }

    /* Pass I3: Jagged Snow Alps & Snow Pagoda/Village (r=17..18, Pal 0) */
    b14_paint_ridge(19, max_c, 0, 0);

    /* Pass I5: Layered Fluffy Winter Clouds in Open Sky (r=3, r=5, r=7, Pal 0) */
    for (c = 6; (unsigned char)(c + 6) < max_c; c = (unsigned char)(c + 14)) {
        audio_pump_fixed();
        ph = (unsigned char)((c >> 3) % 3);
        cld_r = (ph == 0) ? 3 : ((ph == 1) ? 7 : 5);
        if (b14_2x2_empty(cld_r, c) && b14_2x2_empty(cld_r, (unsigned char)(c + 2))) {
            p = arena_map + ((unsigned int)cld_r << 8) + c;
            p[0] = 0xE3; p[1] = 0xE4; p[2] = 0xE5;
            b14_set_attr_rc(cld_r, c, 0);
            b14_set_attr_rc(cld_r, (unsigned char)(c + 2), 0);
        }
    }
}

/* Bank 52 Hell Biome Layered Horizon + Boiling Lava Pit Hazards for flat Stages 7 & 8 (rows == 26). */
static void adv_paint_hell_horizon_b14(void) {
    unsigned char max_c, c, cld_r;
    unsigned char *p, *p_dn;

    /* Clamp before giant BG boss chambers (Stage 7 Gashadokuro & Stage 8 Yamata-no-Orochi)! */
    max_c = (!adv.has_portal && (adv.stage == 6 || adv.stage == 7) && adv.boss_col > 0 && adv.boss_col < adv.cols)
            ? (unsigned char)(adv.boss_col & 0xFE) : (unsigned char)(adv.cols & 0xFE);

    /* Pass H1: Actual Lethal Boiling Molten Lava Pits (r=24..25, Pal 3) */
    for (c = 0; c < max_c; c = (unsigned char)(c + 2)) {
        audio_pump_fixed();
        p = arena_map + (25U << 8) + c;
        if ((p[0] == 0 || p[0] == 0x83 || p[0] == 0x84) &&
            (p[1] == 0 || p[1] == 0x83 || p[1] == 0x84)) {
            p[0] = 0x85; p[1] = 0x86;
            b14_set_attr_rc(25, c, 12);
            if (b14_2x2_empty(23, c)) {
                p = arena_map + (24U << 8) + c;
                p[0] = 0x83; p[1] = 0x84;
                b14_set_attr_rc(23, c, 12);
            }
        }
    }

    /* Pass H2: Scorched Black Volcanic Thorn Forest (NO lava in horizon!) */
    for (c = 0; c < max_c; c = (unsigned char)(c + 2)) {
        audio_pump_fixed();
        if (b14_2x2_empty(21, c)) {
            p = arena_map + (21U << 8) + c;
            p[0] = 0xF2; p[1] = 0xF3;
            p[256] = 0xF4; p[257] = 0xF5;
            b14_set_attr_rc(21, c, 8);
        } else {
            p = arena_map + (21U << 8) + c;
            if (!p[0] && !p[1] && B14_IS_GND(p[256]) && B14_IS_GND(p[257])) {
                p[0] = 0xF2; p[1] = 0xF3;
                b14_set_attr_rc(21, c, 4);
            }
        }
        if (b14_2x2_empty(19, c)) {
            p = arena_map + (19U << 8) + c;
            p[0] = 0xF2; p[1] = 0xF3;
            p[256] = 0xF4; p[257] = 0xF5;
            b14_set_attr_rc(19, c, 8);
        } else {
            p = arena_map + (19U << 8) + c;
            if (!p[0] && !p[1] && B14_IS_GND(p[256]) && B14_IS_GND(p[257])) {
                p[0] = 0xF2; p[1] = 0xF3;
                b14_set_attr_rc(19, c, 4);
            }
        }
        p = arena_map + (17U << 8) + c;
        if (!p[0] && !p[1] && B14_IS_GND(p[256]) && B14_IS_GND(p[257])) {
            p[0] = 0xF2; p[1] = 0xF3;
            b14_set_attr_rc(17, c, 4);
        }
        if (b14_2x2_empty(15, c) && B14_IS_GND(arena_map[(17U << 8) + c]) &&
            B14_IS_GND(arena_map[(17U << 8) + c + 1])) {
            p = arena_map + (15U << 8) + c;
            p[0] = 0xF2; p[1] = 0xF3;
            p[256] = 0xF4; p[257] = 0xF5;
            b14_set_attr_rc(15, c, 8);
        }
    }

    /* Pass H3: Erupting Jagged Volcanoes (+ Smoke Plumes) & Burning Villages/Pagodas (Pal 1) */
    b14_paint_ridge(19, max_c, 4, 1);
    b14_paint_ridge(17, max_c, 4, 1);
    b14_paint_ridge(15, max_c, 4, 1);

    /* Pass H4: Billowing 2-Row Dark Ash/Ember Clouds in Open High Sky (r=3..4, r=7..8, Pal 2) */
    for (c = 6; (unsigned char)(c + 6) < max_c; c = (unsigned char)(c + 14)) {
        audio_pump_fixed();
        cld_r = ((c >> 3) & 1) ? 7 : 3;
        if (b14_2x2_empty(cld_r, c) && b14_2x2_empty(cld_r, (unsigned char)(c + 2))) {
            p = arena_map + ((unsigned int)cld_r << 8) + c;
            p_dn = p + 256;
            p[0] = 0xE3; p[1] = 0xE4; p[2] = 0xE4; p[3] = 0xE5;
            p_dn[0] = 0xE6; p_dn[1] = 0xE7; p_dn[2] = 0xE7; p_dn[3] = 0xE8;
            b14_set_attr_rc(cld_r, c, 8);
            b14_set_attr_rc(cld_r, (unsigned char)(c + 2), 8);
        }
    }
}

/* Bank 53 Heaven / Paradise Biome Layered Horizon for flat 26-row stages. */
static void adv_paint_para_horizon_b14(void) {
    unsigned char max_c, c, cld_r;
    unsigned char *p;

    max_c = (unsigned char)(adv.cols & 0xFE);

    /* Pass P1: Sparkling Celestial Lake (r=23..24, Pal 0) + Eden Flower Bushes (r=19..22, Pal 3) */
    for (c = 0; c < max_c; c = (unsigned char)(c + 2)) {
        audio_pump_fixed();
        if (b14_2x2_empty(23, c)) {
            p = arena_map + (23U << 8) + c;
            p[0] = 0xF6; p[1] = 0xF7; p[256] = 0xF8; p[257] = 0xF9;
            b14_set_attr_rc(23, c, 0);
        }
        if (b14_2x2_empty(21, c)) {
            p = arena_map + (21U << 8) + c;
            p[0] = 0xF2; p[1] = 0xF3; p[256] = 0xF4; p[257] = 0xF5;
            b14_set_attr_rc(21, c, 12);
        }
        if (b14_2x2_empty(19, c)) {
            p = arena_map + (19U << 8) + c;
            p[0] = 0xF2; p[1] = 0xF3; p[256] = 0xF4; p[257] = 0xF5;
            b14_set_attr_rc(19, c, 12);
        }
    }

    /* Pass P2: Snow-Capped Golden Mountains & Celestial Palace (r=17..18, Pal 1) */
    b14_paint_ridge(19, max_c, 4, 0);

    /* Pass P3: Fluffy Cyan Sky Clouds (Pal 0) & Golden Rainbows (Pal 1) in high sky */
    for (c = 6; (unsigned char)(c + 6) < max_c; c = (unsigned char)(c + 14)) {
        audio_pump_fixed();
        cld_r = ((c >> 3) & 1) ? 7 : 3;
        if (b14_2x2_empty(cld_r, c) && b14_2x2_empty(cld_r, (unsigned char)(c + 2))) {
            p = arena_map + ((unsigned int)cld_r << 8) + c;
            if (((c >> 3) & 3) == 1) {
                p[0] = 0xC9; p[1] = 0xCA; p[2] = 0xCB; p[3] = 0xCC;
                b14_set_attr_rc(cld_r, c, 4);
                b14_set_attr_rc(cld_r, (unsigned char)(c + 2), 4);
            } else {
                p[0] = 0xE3; p[1] = 0xE4; p[2] = 0xE4; p[3] = 0xE5;
                b14_set_attr_rc(cld_r, c, 0);
                b14_set_attr_rc(cld_r, (unsigned char)(c + 2), 0);
            }
        }
    }
}

void adv_paint_biome_horizon_b14(void) {
    if (adv.rows != 26) return;
    if (adv_custom_chr & 4)       adv_paint_ice_horizon_b14();
    else if (adv_custom_chr & 8)  adv_paint_hell_horizon_b14();
    else if (adv_custom_chr & 16) adv_paint_para_horizon_b14();
}

/* adv_geysers_b14() is implemented in pure 6502 ASM in crt0.s (.segment "BANK14")
   for ~20x faster OAM + hitbox execution (~400 cycles vs ~8,850 cycles in C). */

/* Shared projectile spawner for Blue Ice Oni miniboss (max 2 active enemy projectiles;
   zero C locals -> zero BSS, uses ZP zp_sx=k, zp_sy=n, zp_px=slot, zp_vx/zp_vy/zp_st). */
static void oni_proj_b14(unsigned int sx, unsigned int sy) {
    zp_sy = 0;
    zp_px = 255;
    for (zp_sx = 0; zp_sx < MAX_ARROWS; zp_sx++) {
        zp_tmp = a_state[zp_sx];
        if (zp_tmp == ARROW_FREE) { if (zp_px == 255) zp_px = zp_sx; }
        else if (zp_tmp == ARROW_FLYING && a_owner[zp_sx] != 0) zp_sy++;
    }
    if (zp_sy >= 2 || zp_px == 255) return;
    a_state[zp_px] = ARROW_FLYING;
    adv_ax[zp_px] = sx;
    adv_ay[zp_px] = sy;
    a_px[zp_px] = (unsigned char)(sx - adv.cam_x);
    a_py[zp_px] = (unsigned char)(sy - adv.cam_y);
    a_subx[zp_px] = 0;
    a_suby[zp_px] = 0;
    a_vx[zp_px] = zp_vx;
    a_vy[zp_px] = zp_vy;
    a_owner[zp_px] = 5;
    a_grace[zp_px] = ARROW_GRACE;
    a_dir[zp_px] = zp_st;
    a_age[zp_px] = 0;
    a_kind[zp_px] = ARR_BOLT;
    a_bounce[zp_px] = 0;
}

/* Blue Ice Oni miniboss (EN_ONI = 7) BOSS_ONI-style AI in BANK14 (2.9KB free, zero BSS,
   30Hz step for zero lag!): stalks player, alternates Club Smash ground shockwave and
   High Jump-Slam (exact symmetric parabola -> lands on floor_y + 2 diagonal rising shots). */
/* Touhou-style Bullet-Hell Danmaku AI for Stage 5 Boss Yuki-Onna (BANK14, 0 BSS!).
   Uses 32-slot pool in idle adv_attrs ($7A00..$7AFF) via ASM fast_yuki_emit_b14.
   Slow serene hover + 4 cycling geometric spell-card patterns filling the screen! */
extern void fast_yuki_emit_b14(void);

/* Shared downward-only geometric fan/arc emitter (idx9 in 0..8 = W..S..E, ZERO upward shots!) */
static void yuki_arc_b14(unsigned char cnt, unsigned char step, unsigned char idx) {
    zp_sx = idx;
    while (cnt--) {
        fast_yuki_emit_b14();
        zp_sx = (unsigned char)(zp_sx + step);
        if (zp_sx >= 9) zp_sx -= 9;
    }
}

void adv_yuki_danmaku_b14(void) {
    zp_tmp = 0;
    if (adv.en_hp[0] != 0xAA) {
        memfill((unsigned char *)0x7A00, 0, 24);
        adv_b13_mask = 0;                 /* Skip unused Celeste bank_call_b13(1) in boss arena */
        adv_rbounds[2] = adv_rbounds[5];  /* Skip unused slope/ladder bank_call_b11(3) in boss arena */
        adv.en_hp[0] = 0xAA;
        adv.en_tmr[0] = 0;
        adv.en_tmr[1] = 1;
        adv.en_tmr[2] = 0;
        adv.boss_drop = 0;
        adv.boss_phase = 1;
        adv.boss_tmr = 152;
    }

    /* Spell-card breather (phase 0) vs active downward danmaku storm (phase 1) */
    if (adv.boss_tmr > 0) adv.boss_tmr--;
    else if (adv.boss_phase == 0) {
        adv.boss_phase = 1;
        adv.boss_tmr = 156;
        adv.en_tmr[1] = 1;
    } else {
        adv.boss_phase = 0;
        adv.boss_tmr = 22;
        adv.boss_drop = (unsigned char)((adv.boss_drop + 1) & 3);
        adv.en_tmr[0] = 0;
        return;
    }
    if (!adv.boss_phase) return;
    if (adv.en_tmr[1] > 1) { adv.en_tmr[1]--; return; }

    zp_subx = (adv.boss_hp <= (unsigned char)(adv.boss_max_hp >> 1)) ? 1 : 0;
    zp_suby = adv.en_tmr[0];
    zp_sa = (zp_suby & 1) ? 0x80 : 0;

    if (adv.boss_drop == 0) {
        /* Spell 0: CLASSIC SHMUP DOUBLE SPIRAL — continuous sweeping crimson & gold spiral ribbons! */
        adv.en_tmr[1] = zp_subx ? 6 : 7;
        zp_i = (zp_suby & 8) ? (unsigned char)(8 - (zp_suby & 7)) : (unsigned char)(zp_suby & 7);
        zp_sy = 1; zp_sa = 0;    zp_sx = zp_i; fast_yuki_emit_b14();
        zp_sy = 0; zp_sa = 0x80; zp_sx = (zp_i >= 5) ? (unsigned char)(zp_i - 5) : (unsigned char)(zp_i + 4); fast_yuki_emit_b14();
        if ((zp_suby & 3) == 0) zp_tmp = 1;
    } else if (adv.boss_drop == 1) {
        /* Spell 1: COSINE WAVE CURTAIN — twin diverging undulating cosine ribbons (L crimson, R gold)! */
        adv.en_tmr[1] = zp_subx ? 8 : 10;
        zp_sx = (unsigned char)(zp_suby & 15);
        zp_sy = 3; zp_sa = 0;    fast_yuki_emit_b14(); /* leftward curving cosine wave */
        zp_sy = 4; zp_sa = 0x80; fast_yuki_emit_b14(); /* rightward curving cosine wave */
        if ((zp_suby & 3) == 0) zp_tmp = 1;
    } else if (adv.boss_drop == 2) {
        /* Spell 2: DOUBLE-HELIX COSINE CANNON — blazing railgun-speed braided crimson & gold snakes! */
        adv.en_tmr[1] = zp_subx ? 2 : 3;
        zp_sy = 2; zp_sa = 0;    zp_sx = 0; fast_yuki_emit_b14(); /* phase 0 crimson cannon snake */
        zp_sy = 2; zp_sa = 0x80; zp_sx = 8; fast_yuki_emit_b14(); /* phase 8 gold cannon snake */
        if ((zp_suby & 3) == 0) zp_tmp = 1;
    } else {
        /* Spell 3: AIMED INTERLOCKING SHMUP ARCS — 5-orb crimson & 4-diamond gold centered on player! */
        adv.en_tmr[1] = zp_subx ? 14 : 17;
        zp_sy = (zp_suby & 1);
        yuki_arc_b14((zp_suby & 1) ? 4 : 5, 1, (unsigned char)(zp_vy - 2));
        zp_tmp = 2;
    }
    adv.en_tmr[0] = (unsigned char)((zp_suby + 1) & 15);
}

void adv_step_oni_b14(void) {
    for (zp_i = 0; zp_i < MAX_ADV_ENEMIES; zp_i++) {
        if (adv.en_type[zp_i] != EN_ONI) continue;
        if ((unsigned int)(adv.en_x[zp_i] + 32 - adv.cam_x) >= 312) continue;
        if (adv.rows > 26 && (unsigned int)(adv.en_y[zp_i] + 32 - adv.cam_y) >= 288) continue;
        if (adv.en_tmr[zp_i] > 0) adv.en_tmr[zp_i]--;

        if ((frame_cnt & 1) == 0) {
            zp_vy = adv.en_vy[zp_i];
            zp_vx = adv.en_vx[zp_i];
            if (zp_vy < 0) {
                /* Mid-air Jump-Slam: symmetric parabola (-7..+7 -> exact 0 net dy, lands on floor_y!) */
                adv.en_y[zp_i] = (unsigned int)((signed int)adv.en_y[zp_i] + (signed int)((zp_vy + 15) - 7));
                if (zp_vx < 0) {
                    adv.en_x[zp_i] = (adv.en_x[zp_i] >= adv.en_minx[zp_i] + 2) ? (adv.en_x[zp_i] - 2) : adv.en_minx[zp_i];
                } else {
                    adv.en_x[zp_i] = (adv.en_x[zp_i] + 2 <= adv.en_maxx[zp_i]) ? (adv.en_x[zp_i] + 2) : adv.en_maxx[zp_i];
                }
                zp_vy++;
                if (zp_vy == 0) {
                    shake_tmr = 5;
                    bank_sfx(SFX_BOMB);
                    zp_vx = -28; zp_vy = -44; zp_st = DIR_NW;
                    oni_proj_b14(adv.en_x[zp_i] + 4, adv.en_y[zp_i] + 20);
                    zp_vx =  28; zp_vy = -44; zp_st = DIR_NE;
                    oni_proj_b14(adv.en_x[zp_i] + 24, adv.en_y[zp_i] + 20);
                    adv.en_vy[zp_i] = 68;
                } else {
                    adv.en_vy[zp_i] = zp_vy;
                }
            } else if (zp_vy >= 57) {
                adv.en_vy[zp_i] = (zp_vy > 57) ? (signed char)(zp_vy - 1) : 28;
            } else if (zp_vy >= 41) {
                if (zp_vy > 41) {
                    adv.en_vy[zp_i] = (signed char)(zp_vy - 1);
                } else {
                    shake_tmr = 5;
                    bank_sfx(SFX_BOMB);
                    zp_st = (zp_vx < 0) ? DIR_W : DIR_E;
                    zp_vx = (zp_vx < 0) ? -42 : 42;
                    zp_vy = 0;
                    oni_proj_b14((zp_vx < 0) ? ((adv.en_x[zp_i] >= 4) ? (adv.en_x[zp_i] - 4) : 0) : (adv.en_x[zp_i] + 28),
                                 adv.en_y[zp_i] + 24);
                    adv.en_vy[zp_i] = 68;
                }
            } else {
                zp_sa = (zp_vx == 2 || zp_vx == -2) ? 2 : 1;
                zp_vx = (adv.px + 6 < adv.en_x[zp_i] + 16) ? (signed char)(-zp_sa) : (signed char)zp_sa;
                adv.en_vx[zp_i] = zp_vx;
                if (!ABS_DIFF16_LT(adv.px + 6, adv.en_x[zp_i] + 16, 40)) {
                    if (zp_vx < 0) {
                        adv.en_x[zp_i] = (adv.en_x[zp_i] >= adv.en_minx[zp_i] + 2) ? (adv.en_x[zp_i] - 2) : adv.en_minx[zp_i];
                    } else {
                        adv.en_x[zp_i] = (adv.en_x[zp_i] + 2 <= adv.en_maxx[zp_i]) ? (adv.en_x[zp_i] + 2) : adv.en_maxx[zp_i];
                    }
                }
                if (zp_vy > 1) {
                    adv.en_vy[zp_i] = (signed char)(zp_vy - 1);
                } else if (ABS_DIFF16_LT(adv.px + 6, adv.en_x[zp_i] + 16, 176) &&
                           ABS_DIFF16_LT(adv.py + 8, adv.en_y[zp_i] + 16, 80)) {
                    if (zp_sa == 1) {
                        adv.en_vx[zp_i] = (zp_vx < 0) ? -2 : 2;
                        adv.en_vy[zp_i] = 52;
                    } else {
                        adv.en_vx[zp_i] = (zp_vx < 0) ? -1 : 1;
                        adv.en_vy[zp_i] = -15;
                        bank_sfx(SFX_JUMP);
                    }
                } else {
                    adv.en_vy[zp_i] = 16;
                }
            }
        }
        if (p_alive[0] &&
            (unsigned int)(adv.px + 7 - adv.en_x[zp_i]) < 35 &&
            (unsigned int)(adv.py + 12 - adv.en_y[zp_i]) < 44) {
            bank_hurt_player(0);
        }
    }
}
