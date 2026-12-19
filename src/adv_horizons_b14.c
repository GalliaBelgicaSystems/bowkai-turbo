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

    /* Pass I1: Frozen Lake (r=21..24, Pal 0) + r=22 ground spruces (r=21, Pal 1) */
    for (c = 0; c < max_c; c = (unsigned char)(c + 2)) {
        unsigned char e21 = b14_2x2_empty(21, c);
        unsigned char e23 = b14_2x2_empty(23, c);
        if (e21) {
            p = arena_map + (21U << 8) + c;
            p[0] = 0xF6; p[1] = 0xF7;
            p[256] = 0xF8; p[257] = 0xF9;
            b14_set_attr_rc(21, c, 0);
            if (e23) {
                p = arena_map + (23U << 8) + c;
                p[0] = 0xF9; p[1] = 0xF8;
                p[256] = 0xF8; p[257] = 0xF9;
                b14_set_attr_rc(23, c, 0);
            }
        } else {
            if (e23) {
                p = arena_map + (23U << 8) + c;
                p[0] = 0xF6; p[1] = 0xF7;
                p[256] = 0xF8; p[257] = 0xF9;
                b14_set_attr_rc(23, c, 0);
            }
            p = arena_map + (21U << 8) + c;
            if (!p[0] && !p[1] && B14_IS_GND(p[256]) && B14_IS_GND(p[257])) {
                p[0] = 0xF2; p[1] = 0xF3;
                b14_set_attr_rc(21, c, 4);
            }
        }
    }

    /* Pass I2: Snow-Dusted Pine Forest (r=19..20, Pal 2) + r=20 terrace spruces (Pal 1) */
    for (c = 0; c < max_c; c = (unsigned char)(c + 2)) {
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
    }

    /* Pass I3: Jagged Snow Alps & Snow Pagoda/Village (r=17..18, Pal 0) */
    b14_paint_ridge(19, max_c, 0, 0);

    /* Pass I4: High-Ridge Snowy Spruces (r=17, Pal 1) + Alps/Village behind them (r=15..16, Pal 0) */
    for (c = 0; c < max_c; c = (unsigned char)(c + 2)) {
        p = arena_map + (17U << 8) + c;
        if (!p[0] && !p[1] && B14_IS_GND(p[256]) && B14_IS_GND(p[257])) {
            p[0] = 0xF2; p[1] = 0xF3;
            b14_set_attr_rc(17, c, 4);
        }
    }
    b14_paint_ridge(17, max_c, 0, 0);

    /* Pass I5: Layered Fluffy Winter Clouds in Open Sky (r=3, r=5, r=7, Pal 0) */
    for (c = 6; (unsigned char)(c + 6) < max_c; c = (unsigned char)(c + 14)) {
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

static void b14_put_spr(unsigned char sx, unsigned char sy, unsigned char tl, unsigned char at) {
    if (spr_idx >= 248 || sy >= 232) return;
    OAM_BUF[spr_idx + 0] = sy;
    OAM_BUF[spr_idx + 1] = tl;
    OAM_BUF[spr_idx + 2] = at;
    OAM_BUF[spr_idx + 3] = sx;
    spr_idx = (unsigned char)(spr_idx + 4);
}

/* Animated 8-frame Ice & Hell Geyser Hazards (HZ_GEYSER=6, slots 0..7):
   Handles eruption SFX, lethal plume hitbox, and OAM rendering in BANK14 (6.5 KB free!). */
void adv_geysers_b14(void) {
    unsigned char i, ph, ht, sx, sy, pal, k, sh, tl, at, tall;
    unsigned int x, y, dy;
    tall = (adv.rows > 26);
    pal = (adv.stage >= 9) ? 3 : ((adv.stage >= 6) ? 0 : 1); /* Pal 3 Paradise Gold/White Light, Pal 0 Hell crimson/gold, Pal 1 Ice cyan/white */
    for (i = 0; i < MAX_ADV_HAZARDS_ALL; i++) {
        if (i < MAX_ADV_HAZARDS) {
            if (adv.ah_active[i] != HZ_GEYSER) continue;
            x = adv.ah_x[i];
            y = adv.ah_y[i];
            ph = (unsigned char)((frame_cnt + (unsigned char)adv.ah_vx[i]) & 127);
            ht = (unsigned char)adv.ah_minx[i];
        } else {
            k = (unsigned char)(i - MAX_ADV_HAZARDS);
            if (ah2_active[k] != HZ_GEYSER) continue;
            x = ah2_x[k];
            y = ah2_y[k];
            ph = (unsigned char)((frame_cnt + (unsigned char)ah2_vx[k]) & 127);
            ht = (unsigned char)ah2_minx[k];
        }
        if (ht < 3 || ht > 6) ht = 5;
        if (x < adv.cam_x || x >= adv.cam_x + 240U) continue;
        sx = (unsigned char)(x - adv.cam_x);
        if (tall) {
            dy = y - adv.cam_y;
            if (dy < 16U || dy >= 232U) continue;
            sy = (unsigned char)dy;
        } else {
            if (y < 16U || y >= 232U) continue;
            sy = (unsigned char)y;
        }
        if (game_state == STATE_PLAY && ph == 56) {
            bank_sfx(SFX_GEYSER);
        }
        b14_put_spr(sx, (unsigned char)(sy - 1), SPR_GEYSER_VENT, pal);
        b14_put_spr((unsigned char)(sx + 8), (unsigned char)(sy - 1), SPR_GEYSER_VENT, (unsigned char)(pal | OAM_FLIP_H));

        if (ph < 44 || ph >= 122) continue;
        if (ph < 56) {
            k = (unsigned char)(sy - 9 - ((frame_cnt >> 2) & 1));
            b14_put_spr(sx, k, SPR_GEYSER_BURST, pal);
            b14_put_spr((unsigned char)(sx + 8), k, SPR_GEYSER_BURST, (unsigned char)(pal | OAM_FLIP_H));
        } else if (ph >= 114) {
            b14_put_spr(sx, (unsigned char)(sy - 9), SPR_GEYSER_SPLASH, pal);
            b14_put_spr((unsigned char)(sx + 8), (unsigned char)(sy - 9), SPR_GEYSER_SPLASH, (unsigned char)(pal | OAM_FLIP_H));
        } else {
            if (ph < 66 || ph >= 104) sh = (ht >= 5) ? 2 : 1;
            else                      sh = (unsigned char)(ht - 2);
            if (game_state == STATE_PLAY && p_alive[0] && !p_invuln[0]) {
                k = (ph < 66 || ph >= 104) ? ((ht >= 5) ? 28 : 22) : (unsigned char)(ht << 3);
                if (adv.px + 10 >= x + 3 && adv.px + 2 <= x + 13 &&
                    adv.py + 14 >= y - k + 2 && adv.py + 2 <= y) {
                    bank_hurt_player(0);
                }
            }
            tl = (ph >= 80 && ph < 104) ? SPR_GEYSER_SHAFT1 : SPR_GEYSER_SHAFT0;
            for (k = 0; k < sh; k++) {
                at = (tl == SPR_GEYSER_SHAFT1 && ((k ^ (frame_cnt >> 2)) & 1))
                     ? (unsigned char)(pal | OAM_FLIP_H) : pal;
                if (sy > (unsigned char)(9 + (k << 3))) {
                    b14_put_spr((unsigned char)(sx + 4), (unsigned char)(sy - 9 - (k << 3)), tl, at);
                }
            }
            if (sy > (unsigned char)(17 + (sh << 3))) {
                k = (unsigned char)(sy - 9 - (sh << 3));
                b14_put_spr(sx, k, SPR_GEYSER_CAP_B, pal);
                b14_put_spr((unsigned char)(sx + 8), k, SPR_GEYSER_CAP_B, (unsigned char)(pal | OAM_FLIP_H));
                b14_put_spr(sx, (unsigned char)(k - 8), SPR_GEYSER_CAP_T, pal);
                b14_put_spr((unsigned char)(sx + 8), (unsigned char)(k - 8), SPR_GEYSER_CAP_T, (unsigned char)(pal | OAM_FLIP_H));
            }
        }
    }
}
