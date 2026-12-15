#include "game.h"
#include "sfx.h"
#include "boss48_data.h"

/* Bank 11: Imposing 48x48 Multi-Palette Boss Renderer (all 10 sprite bosses)
   + Custom AI & Projectiles for the 4 New Unique Yokai Bosses:
     - Stage 6  (Sky Shrine):    BOSS_RAIJIN     (Thunder God: vertical lightning + bouncing orbs)
     - Stage 10 (Ember Dunes):   BOSS_USHIONI    (Armored Ox-Spider: frontal horn armor + charge + fire)
     - Stage 11 (Winter Palace): BOSS_KAMAITACHI (Twin Sickle-Weasels: cross-slash + ice tornado + blades)
     - Stage 12 (Sky Ascent):    BOSS_OTAKEMARU  (Demon Emperor: 3 boomerang sacred swords + vortex + storm)
*/

extern unsigned char orochi_ox, orochi_oy, orochi_cx, orochi_cy, orochi_tx, orochi_ty;

static const unsigned char wf4_b11[4] = { 0, 1, 2, 1 };

static unsigned char b11_sp_sx, b11_sp_sy, b11_sp_tmr;
static signed char   b11_sp_vx, b11_sp_vy;
static unsigned char b11_i, b11_px, b11_py, b11_a, b11_b, b11_c;
static unsigned int  b11_u1, b11_u2, b11_minx, b11_maxx;

static void b11_spawn_proj(unsigned char type) {
    for (b11_i = 0; b11_i < 6; b11_i++) {
        if (adv.en_type[b11_i] == EN_NONE) {
            adv.en_type[b11_i] = type;
            adv.en_x[b11_i] = ((unsigned int)b11_sp_sx) << 4;
            adv.en_y[b11_i] = ((unsigned int)b11_sp_sy) << 4;
            adv.en_vx[b11_i] = b11_sp_vx;
            adv.en_vy[b11_i] = b11_sp_vy;
            adv.en_hp[b11_i] = 0;
            adv.en_tmr[b11_i] = b11_sp_tmr;
            return;
        }
    }
}

static void b11_aim_proj(unsigned char type, unsigned char spd) {
    unsigned char px0 = (unsigned char)(p_px[0] + 6);
    unsigned char py0 = (unsigned char)(p_py[0] + 7);
    b11_px = (px0 >= b11_sp_sx) ? (unsigned char)(px0 - b11_sp_sx) : (unsigned char)(b11_sp_sx - px0);
    b11_py = (py0 >= b11_sp_sy) ? (unsigned char)(py0 - b11_sp_sy) : (unsigned char)(b11_sp_sy - py0);
    if (b11_px > (unsigned char)(b11_py << 1)) {
        b11_sp_vx = (px0 < b11_sp_sx) ? -(signed char)spd : (signed char)spd;
        b11_sp_vy = (b11_py > (b11_px >> 2)) ? ((py0 < b11_sp_sy) ? -(signed char)(spd >> 2) : (signed char)(spd >> 2)) : 0;
    } else if (b11_py > (unsigned char)(b11_px << 1)) {
        b11_sp_vy = (py0 < b11_sp_sy) ? -(signed char)spd : (signed char)spd;
        b11_sp_vx = (b11_px > (b11_py >> 2)) ? ((px0 < b11_sp_sx) ? -(signed char)(spd >> 2) : (signed char)(spd >> 2)) : 0;
    } else {
        b11_px = (unsigned char)(spd - (spd >> 2));
        b11_sp_vx = (px0 < b11_sp_sx) ? -(signed char)b11_px : (signed char)b11_px;
        b11_sp_vy = (py0 < b11_sp_sy) ? -(signed char)b11_px : (signed char)b11_px;
    }
    b11_spawn_proj(type);
}

static void b11_draw_16x16(unsigned char sx, unsigned char sy, unsigned char tile, unsigned char attr) {
    if (sy >= 224 || spr_idx >= 232) return;
    zp_sx = sx;
    zp_sy = sy;
    zp_st = tile;
    zp_sa = attr;
    fast_archer_oam();
}

static void b11_draw_vbolt(unsigned char sx, unsigned char y_top, unsigned char y_bot) {
    b11_a = y_top;
    b11_b = (adv.boss_type == BOSS_RAIJIN) ? SPR_RAIJIN_BOLT : SPR_OTA_BOLT;
    b11_c = (unsigned char)(((adv.boss_type == BOSS_RAIJIN) ? 3 : 1) | ((frame_cnt & 2) ? OAM_FLIP_H : 0));
    while (b11_a + 16 <= y_bot && spr_idx < 232) {
        b11_draw_16x16(sx, b11_a, b11_b, b11_c);
        b11_a += 16;
    }
    if (y_bot >= 16 && spr_idx < 232) {
        b11_draw_16x16(sx, (unsigned char)(y_bot - 16), b11_b, b11_c);
    }
}

/* --- 48x48 Multi-Palette Boss Renderer + New Boss Projectiles (fn = 0) --- */
static void adv_draw_boss48_b11(void) {
    if (!adv.boss_lock || !adv.boss_active || adv.boss_hp == 0) return;

    /* 1) Draw the imposing 48x48 boss FIRST so projectiles/lightning can never clip the boss body! */
    if (!(adv.boss_inv > 0 && (frame_cnt & 2))) {
        b11_u1 = adv.boss_x - adv.cam_x;
        b11_u2 = adv.boss_y - adv.cam_y;
        if (b11_u1 < 216 && b11_u2 < 220) {
            b11_b = 0; /* flip */
            b11_c = adv.boss_type;
            if (b11_c == BOSS_NUREONNA) {
                if ((adv.boss_phase == 0 || (adv.boss_phase == 2 && orochi_tx < 232 && orochi_ty < 216)) && spr_idx < 200) {
                    b11_draw_16x16((unsigned char)((adv.boss_phase == 0 ? (unsigned char)b11_u1 : orochi_tx) + 16),
                                   (unsigned char)((adv.boss_phase == 0 ? (unsigned char)b11_u2 : orochi_ty) + 16),
                                   SPR_NURE_HOLE, (unsigned char)(1 | ((frame_cnt & 4) ? OAM_FLIP_H : 0)));
                }
                if (adv.boss_phase == 0) goto after_boss_body;
                b11_a = (unsigned char)(B48_NURE_GLIDE + ((orochi_ox - SPR_BOSS_NURE_GLIDE) >> 4));
                b11_b = (unsigned char)(orochi_oy & OAM_FLIP_H);
            } else if (b11_c == BOSS_ONI) {
                if (adv.boss_phase == 1)      b11_a = B48_ONI_WIND;
                else if (adv.boss_phase == 2) b11_a = B48_ONI_SLAM;
                else if (adv.boss_phase == 3) b11_a = (adv.boss_vy <= 0) ? B48_ONI_JUMP : B48_ONI_FALL;
                else if (adv.boss_vx != 0)    b11_a = (unsigned char)(B48_ONI_W1 + wf4_b11[(frame_cnt >> 3) & 3]);
                else                          b11_a = B48_ONI_IDLE;
                if (adv.boss_dir) b11_b = OAM_FLIP_H;
            } else if (b11_c == BOSS_TSUCHIGUMO) {
                b11_a = (adv.boss_phase != 0) ? B48_TSUCHI_ATK
                                              : (unsigned char)(B48_TSUCHI_W0 + wf4_b11[(frame_cnt >> 3) & 3]);
            } else if (b11_c == BOSS_YUKIONNA) {
                b11_a = (adv.boss_phase != 0) ? B48_YUKI_F1 : B48_YUKI_F0;
                if (adv.boss_dir) b11_b = OAM_FLIP_H;
            } else if (b11_c == BOSS_TAMAMO) {
                if (adv.boss_phase == 2) {
                    if (adv.boss_tmr > 20)      b11_a = B48_FOX_WHIP1;
                    else if (adv.boss_tmr > 12) b11_a = B48_FOX_WHIP2;
                    else                        b11_a = B48_FOX_WHIP3;
                } else if (adv.boss_phase == 1) {
                    if (adv.boss_tmr >= 20)      b11_a = B48_FOX_SGND;
                    else if (adv.boss_tmr <= 14 && !adv.boss_gnd) b11_a = B48_FOX_SAIR;
                    else if (!adv.boss_gnd)      b11_a = (adv.boss_vy <= 0) ? B48_FOX_JUP : B48_FOX_JDN;
                    else                         b11_a = B48_FOX_SGND;
                } else {
                    if (!adv.boss_gnd) b11_a = (adv.boss_vy <= 0) ? B48_FOX_JUP : B48_FOX_JDN;
                    else               b11_a = (frame_cnt & 4) ? B48_FOX_R1 : B48_FOX_R2;
                }
                if (adv.boss_dir) b11_b = OAM_FLIP_H;
            } else if (b11_c == BOSS_RAIJIN) {
                if (adv.boss_inv > 10)        b11_a = B48_RAIJIN_HURT;
                else if (adv.boss_phase == 1) b11_a = B48_RAIJIN_RAISE;
                else if (adv.boss_phase == 2) b11_a = (frame_cnt & 4) ? B48_RAIJIN_DRUM1 : B48_RAIJIN_DRUM2;
                else if (adv.boss_phase == 3) b11_a = B48_RAIJIN_THROW;
                else                          b11_a = (frame_cnt & 8) ? B48_RAIJIN_H0 : B48_RAIJIN_H1;
                if (adv.boss_dir) b11_b = OAM_FLIP_H;
            } else if (b11_c == BOSS_USHIONI) {
                if (adv.boss_inv > 10)        b11_a = B48_USHI_HURT;
                else if (adv.boss_phase == 1) b11_a = (adv.boss_tmr > 34) ? B48_USHI_WINDUP : B48_USHI_CHARGE;
                else if (adv.boss_phase == 2) b11_a = B48_USHI_REAR;
                else if (adv.boss_phase == 3) b11_a = B48_USHI_BREATH;
                else                          b11_a = (frame_cnt & 8) ? B48_USHI_W0 : B48_USHI_W1;
                if (adv.boss_dir) b11_b = OAM_FLIP_H;
            } else if (b11_c == BOSS_KAMAITACHI) {
                if (adv.boss_inv > 10)        b11_a = B48_KAMA_HURT;
                else if (adv.boss_phase == 1) b11_a = (frame_cnt & 4) ? B48_KAMA_SLASH1 : B48_KAMA_SLASH2;
                else if (adv.boss_phase == 2) b11_a = (adv.boss_tmr > 32) ? B48_KAMA_SPIN : B48_KAMA_TORNADO;
                else                          b11_a = (frame_cnt & 8) ? B48_KAMA_IDLE : B48_KAMA_RUN;
                if (adv.boss_phase == 2) {
                    if (frame_cnt & 4) b11_b = OAM_FLIP_H;
                } else if (adv.boss_dir) {
                    b11_b = OAM_FLIP_H;
                }
            } else if (b11_c == BOSS_OTAKEMARU) {
                if (adv.boss_inv > 10)        b11_a = B48_OTA_HURT;
                else if (adv.boss_phase == 1) b11_a = (unsigned char)(B48_OTA_GOLD + orochi_ox);
                else if (adv.boss_phase == 2) b11_a = B48_OTA_VORTEX;
                else if (adv.boss_phase == 3) b11_a = B48_OTA_STORM;
                else                          b11_a = (frame_cnt & 8) ? B48_OTA_H0 : B48_OTA_H1;
                if (adv.boss_phase == 2) {
                    if (frame_cnt & 2) b11_b = OAM_FLIP_H;
                } else if (adv.boss_dir) {
                    b11_b = OAM_FLIP_H;
                }
            } else { /* BOSS_TENGU */
                b11_px = adv.boss_tmr;
                if (adv.boss_inv > 10)                    b11_a = B48_TENGU_HURT;
                else if (b11_px >= 52)                    b11_a = B48_TENGU_THRUST;
                else if (b11_px <= 6)                     b11_a = B48_TENGU_SWING;
                else if (b11_px <= 14)                    b11_a = B48_TENGU_RAISE;
                else if (adv.boss_vy == 1 && b11_px < 42) {
                    b11_a = B48_TENGU_DIVE;
                    if ((unsigned char)adv.boss_vx & 0x80) b11_b = OAM_FLIP_H;
                    goto draw_now;
                } else {
                    b11_a = (unsigned char)(B48_TENGU_WUP + wf4_b11[(frame_cnt >> 3) & 3]);
                }
                if (adv.boss_dir) b11_b = OAM_FLIP_H;
            }

draw_now:
            b11_minx = (unsigned int)(&boss48_attr[0][0]) + ((unsigned int)b11_a << 5) + ((unsigned int)b11_a << 2);
            mmc3_set_r4((unsigned char)(BOSS48_R4_BASE + b11_a));
            zp_px = (unsigned char)(b11_minx & 0xFF);
            zp_py = (unsigned char)(b11_minx >> 8);
            zp_sx = (unsigned char)b11_u1;
            zp_sy = (unsigned char)b11_u2;
            zp_sa = b11_b;
            fast_adv_boss48_oam_b11();

            /* Fox 24x16 extended tail whip strike */
            if (b11_c == BOSS_TAMAMO && adv.boss_phase == 2 && adv.boss_tmr <= 12 && spr_idx < 216) {
                zp_sa = (unsigned char)(1 | b11_b);
                for (zp_i = 0; zp_i < 3; zp_i++) {
                    b11_minx = adv.boss_dir ? (b11_u1 - 8 - ((unsigned int)zp_i << 3))
                                            : (b11_u1 + 48 + ((unsigned int)zp_i << 3));
                    if (b11_minx >= 248U) continue;
                    zp_sx = (unsigned char)b11_minx;
                    zp_sy = (unsigned char)(b11_u2 + 20);
                    zp_st = (unsigned char)(SPR_FOX_WHIP_TIP + zp_i);
                    fast_spr();
                    zp_sy = (unsigned char)(b11_u2 + 28);
                    zp_st = (unsigned char)(SPR_FOX_WHIP_TIP + 3 + zp_i);
                    fast_spr();
                }
            }

            /* Tsuchigumo ceiling silk thread centered over 48x48 spider */
            if (b11_c == BOSS_TSUCHIGUMO && (unsigned char)b11_u2 > ((adv.rows > 26) ? 0 : 24)) {
                b11_px = (adv.rows > 26) ? 0 : 24;
                b11_py = (unsigned char)b11_u2;
                b11_i = 0;
                while (b11_py >= (unsigned char)(b11_px + 8) && spr_idx < 196) {
                    b11_py -= 8;
                    zp_sx = (unsigned char)(b11_u1 + 20);
                    zp_sy = b11_py;
                    zp_st = (b11_i & 1) ? SPR_WEB_STR1 : SPR_WEB_STR0;
                    zp_sa = 1;
                    fast_spr();
                    b11_i++;
                }
            }
        }
    }

after_boss_body:
    /* 2) Draw active projectiles & lightning columns for the 4 new bosses */
    if (adv.boss_type >= BOSS_RAIJIN) {
        for (b11_i = 0; b11_i < 6; b11_i++) {
            b11_a = adv.en_type[b11_i];
            if (b11_a == EN_NONE) continue;
            b11_px = (unsigned char)(adv.en_x[b11_i] >> 4);
            b11_py = (unsigned char)(adv.en_y[b11_i] >> 4);
            if (adv.boss_type == BOSS_RAIJIN) {
                b11_draw_16x16(b11_px, b11_py, SPR_RAIJIN_ORB, (unsigned char)(3 | ((frame_cnt & 4) ? OAM_FLIP_H : 0)));
            } else if (adv.boss_type == BOSS_USHIONI) {
                b11_draw_16x16(b11_px, b11_py, SPR_USHI_FIRE, (unsigned char)(((frame_cnt & 2) ? 3 : 0) | (((unsigned char)adv.en_vx[b11_i] & 0x80) ? OAM_FLIP_H : 0)));
            } else if (adv.boss_type == BOSS_KAMAITACHI) {
                b11_draw_16x16(b11_px, b11_py, (adv.boss_phase == 2) ? SPR_KAMA_WHIRL : SPR_KAMA_BLADE,
                               (unsigned char)(1 | (((unsigned char)adv.en_vx[b11_i] & 0x80) ? OAM_FLIP_H : 0)));
            } else { /* BOSS_OTAKEMARU: 3 Sacred Boomerang Swords (1=Gold, 2=Blue, 3=Red) */
                static const unsigned char ota_st[4] = { SPR_OTA_SWORD_G, SPR_OTA_SWORD_G, SPR_OTA_SWORD_B, SPR_OTA_SWORD_R };
                static const unsigned char ota_pa[4] = { 3, 3, 1, 0 };
                b11_b = ota_pa[b11_a & 3];
                if (adv.en_hp[b11_i] == 1) {
                    if (frame_cnt & 2) b11_b |= OAM_FLIP_H;
                    if (frame_cnt & 4) b11_b |= OAM_FLIP_V;
                } else if ((unsigned char)adv.en_vx[b11_i] & 0x80) {
                    b11_b |= OAM_FLIP_H;
                }
                b11_draw_16x16(b11_px, b11_py, ota_st[b11_a & 3], b11_b);
            }
        }
        if (adv.boss_type == BOSS_RAIJIN) {
            b11_py = (unsigned char)(adv.boss_floor_y - adv.cam_y);
            if (adv.boss_phase == 1 && (frame_cnt & 2)) {
                b11_draw_16x16(orochi_tx, (unsigned char)(b11_py - 16), SPR_RAIJIN_SPARK, 3);
            } else if (adv.boss_phase == 2) {
                b11_px = (unsigned char)(adv.boss_y - adv.cam_y + 36);
                b11_draw_vbolt(orochi_tx, b11_px, b11_py);
                b11_draw_16x16(orochi_tx, (unsigned char)(b11_py - 16), SPR_RAIJIN_SPLASH, 3);
            }
        }
        if (adv.boss_type == BOSS_USHIONI && orochi_ox > 0) {
            b11_draw_16x16(orochi_tx, orochi_ty, SPR_USHI_CLANG, (unsigned char)(3 | ((frame_cnt & 2) ? OAM_FLIP_H : 0)));
        }
        if (adv.boss_type == BOSS_OTAKEMARU && adv.boss_phase == 3) {
            b11_py = (unsigned char)(adv.boss_floor_y - adv.cam_y);
            if (adv.boss_tmr > 18) {
                if (frame_cnt & 2) b11_draw_16x16(orochi_tx, (unsigned char)(b11_py - 16), SPR_OTA_BOLT, 1);
            } else {
                b11_px = (b11_py > 128) ? (unsigned char)(b11_py - 128) : 24;
                b11_draw_vbolt(orochi_tx, b11_px, b11_py);
            }
        }
    }
}

/* --- Custom AI & Projectile Physics for the 4 New Unique Yokai Bosses (fn = 1) --- */
static void adv_step_new_bosses_b11(void) {
    b11_minx = adv.boss_cam_x + 12;
    b11_maxx = adv.boss_cam_x + 196;
    b11_u1 = (adv.boss_floor_y >= 176) ? (adv.boss_floor_y - 152) : 32;  /* band_top */
    b11_u2 = (adv.boss_floor_y >= 48)  ? (adv.boss_floor_y - 48)  : 144; /* band_bot */
    b11_c = (unsigned char)(adv.boss_floor_y - adv.cam_y); /* fl_sy */
    b11_a = (unsigned char)(adv.boss_x - adv.boss_cam_x);  /* bsx */
    b11_b = (unsigned char)(adv.boss_y - adv.cam_y);       /* bsy */

    /* 1) Step active boss projectiles in adv.en_*[0..5] */
    for (b11_i = 0; b11_i < 6; b11_i++) {
        if (adv.en_type[b11_i] == EN_NONE) continue;
        if (adv.boss_type == BOSS_RAIJIN) {
            if ((frame_cnt & 1) == 0 && adv.en_vy[b11_i] < 48) adv.en_vy[b11_i] += 3;
            adv.en_x[b11_i] = (unsigned int)((signed int)adv.en_x[b11_i] + adv.en_vx[b11_i]);
            adv.en_y[b11_i] = (unsigned int)((signed int)adv.en_y[b11_i] + adv.en_vy[b11_i]);
            b11_py = (unsigned char)(adv.en_y[b11_i] >> 4);
            if (b11_py + 14 >= b11_c) {
                adv.en_y[b11_i] = ((unsigned int)(b11_c - 14)) << 4;
                adv.en_vy[b11_i] = -36;
                bank_sfx(SFX_CLANG);
            }
        } else if (adv.boss_type == BOSS_OTAKEMARU) {
            if (adv.en_hp[b11_i] == 0) {
                adv.en_x[b11_i] = (unsigned int)((signed int)adv.en_x[b11_i] + adv.en_vx[b11_i]);
                adv.en_y[b11_i] = (unsigned int)((signed int)adv.en_y[b11_i] + adv.en_vy[b11_i]);
                if (adv.en_tmr[b11_i] > 1) adv.en_tmr[b11_i]--;
                else { adv.en_hp[b11_i] = 1; adv.en_tmr[b11_i] = 10; }
            } else if (adv.en_hp[b11_i] == 1) {
                if (adv.en_tmr[b11_i] > 1) adv.en_tmr[b11_i]--;
                else { adv.en_hp[b11_i] = 2; adv.en_tmr[b11_i] = 90; bank_sfx(SFX_SHOOT); }
            } else {
                b11_px = (unsigned char)(adv.en_x[b11_i] >> 4);
                b11_py = (unsigned char)(adv.en_y[b11_i] >> 4);
                if (b11_px + 12 >= b11_a + 16 && b11_px <= b11_a + 28 &&
                    b11_py + 12 >= b11_b + 16 && b11_py <= b11_b + 28) {
                    adv.en_type[b11_i] = EN_NONE;
                    continue;
                }
                adv.en_vx[b11_i] = (b11_px + 4 < b11_a + 16) ? 38 : ((b11_px > b11_a + 20) ? -38 : 0);
                adv.en_vy[b11_i] = (b11_py + 4 < b11_b + 16) ? 38 : ((b11_py > b11_b + 20) ? -38 : 0);
                adv.en_x[b11_i] = (unsigned int)((signed int)adv.en_x[b11_i] + adv.en_vx[b11_i]);
                adv.en_y[b11_i] = (unsigned int)((signed int)adv.en_y[b11_i] + adv.en_vy[b11_i]);
            }
        } else {
            adv.en_x[b11_i] = (unsigned int)((signed int)adv.en_x[b11_i] + adv.en_vx[b11_i]);
            adv.en_y[b11_i] = (unsigned int)((signed int)adv.en_y[b11_i] + adv.en_vy[b11_i]);
        }

        b11_px = (unsigned char)(adv.en_x[b11_i] >> 4);
        b11_py = (unsigned char)(adv.en_y[b11_i] >> 4);
        if (b11_px < 4 || b11_px > 240 || b11_py < 8 || b11_py > 224 ||
            (adv.boss_type != BOSS_OTAKEMARU && adv.en_tmr[b11_i]-- <= 1) ||
            (adv.boss_type == BOSS_OTAKEMARU && adv.en_hp[b11_i] == 2 && adv.en_tmr[b11_i]-- <= 1)) {
            adv.en_type[b11_i] = EN_NONE;
            continue;
        }
        if (p_alive[0] &&
            (unsigned char)(p_px[0] + PLR_W) > (unsigned char)(b11_px + 2) &&
            p_px[0] < (unsigned char)(b11_px + 14) &&
            (unsigned char)(p_py[0] + PLR_H) > (unsigned char)(b11_py + 2) &&
            p_py[0] < (unsigned char)(b11_py + 14)) {
            bank_hurt_player(0);
            if (adv.boss_type != BOSS_OTAKEMARU) adv.en_type[b11_i] = EN_NONE;
        }
    }

    /* 2) Per-Boss AI */
    if (adv.boss_type == BOSS_RAIJIN) {
        b11_u2 = (adv.boss_floor_y >= 104) ? (adv.boss_floor_y - 96 + ((frame_cnt & 32) ? 8 : 0)) : 48;
        if (adv.boss_y < b11_u2) adv.boss_y++;
        else if (adv.boss_y > b11_u2) adv.boss_y--;

        if (adv.boss_phase == 0) {
            if (adv.boss_vx > 0) {
                adv.boss_x += 2;
                if (adv.boss_x >= b11_maxx) adv.boss_vx = -1;
            } else {
                adv.boss_x -= 2;
                if (adv.boss_x <= b11_minx) adv.boss_vx = 1;
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else {
                if ((adv.boss_drop & 1) == 0) {
                    adv.boss_phase = 1;
                    adv.boss_tmr = 24;
                    orochi_tx = (p_px[0] > 224) ? 224 : p_px[0];
                    bank_sfx(SFX_OVERTIME);
                } else {
                    adv.boss_phase = 3;
                    adv.boss_tmr = 22;
                    b11_sp_sx = (unsigned char)(b11_a + 16);
                    b11_sp_sy = (unsigned char)(b11_b + 24);
                    b11_sp_tmr = 130;
                    b11_sp_vx = adv.boss_dir ? -26 : 26; b11_sp_vy = -16; b11_spawn_proj(1);
                    b11_sp_vx = adv.boss_dir ? -42 : 42; b11_sp_vy = -28; b11_spawn_proj(1);
                    bank_sfx(SFX_SHOOT);
                }
                adv.boss_drop++;
            }
        } else if (adv.boss_phase == 1) {
            b11_u2 = adv.boss_cam_x + orochi_tx;
            if (adv.boss_x + 16 < b11_u2 && adv.boss_x < b11_maxx) adv.boss_x += 2;
            else if (adv.boss_x + 16 > b11_u2 && adv.boss_x > b11_minx) adv.boss_x -= 2;
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else { adv.boss_phase = 2; adv.boss_tmr = 26; shake_tmr = 8; bank_sfx(SFX_BOMB); }
        } else if (adv.boss_phase == 2) {
            if (p_alive[0] &&
                (unsigned char)(p_px[0] + PLR_W) > (unsigned char)(orochi_tx + 2) &&
                p_px[0] < (unsigned char)(orochi_tx + 14)) {
                bank_hurt_player(0);
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else { adv.boss_phase = 0; adv.boss_tmr = 40; }
        } else {
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else { adv.boss_phase = 0; adv.boss_tmr = 36; }
        }
    } else if (adv.boss_type == BOSS_USHIONI) {
        if (orochi_ox > 0) orochi_ox--;
        if (adv.boss_y < b11_u2) {
            adv.boss_y += 3;
            if (adv.boss_y > b11_u2) adv.boss_y = b11_u2;
        } else {
            adv.boss_y = b11_u2;
        }
        adv.boss_gnd = 1;
        if (adv.boss_phase == 0) {
            if ((frame_cnt & 1) == 0) {
                if (adv.boss_dir) { if (adv.boss_x > b11_minx) adv.boss_x--; }
                else              { if (adv.boss_x < b11_maxx) adv.boss_x++; }
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else {
                if ((adv.boss_drop & 1) == 0) {
                    adv.boss_phase = 1;
                    adv.boss_tmr = 52;
                    adv.boss_vx = adv.boss_dir ? -3 : 3;
                    bank_sfx(SFX_OVERTIME);
                } else {
                    adv.boss_phase = 2;
                    adv.boss_tmr = 22;
                    adv.boss_vx = 0;
                }
                adv.boss_drop++;
            }
        } else if (adv.boss_phase == 1) {
            if (adv.boss_tmr <= 34) {
                if (adv.boss_vx < 0) {
                    if (adv.boss_x > b11_minx + 3) adv.boss_x -= 3;
                    else { adv.boss_x = b11_minx; shake_tmr = 6; adv.boss_tmr = 1; }
                } else {
                    if (adv.boss_x + 3 < b11_maxx) adv.boss_x += 3;
                    else { adv.boss_x = b11_maxx; shake_tmr = 6; adv.boss_tmr = 1; }
                }
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else { adv.boss_phase = 2; adv.boss_tmr = 24; adv.boss_vx = 0; }
        } else if (adv.boss_phase == 2) {
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else {
                adv.boss_phase = 3;
                adv.boss_tmr = 26;
                b11_sp_sx = (unsigned char)(b11_a + (adv.boss_dir ? 4 : 36));
                b11_sp_sy = (unsigned char)(b11_b + 16);
                b11_sp_tmr = 110;
                b11_aim_proj(1, 44);
                b11_sp_vx = adv.boss_dir ? -36 : 36; b11_sp_vy = -12; b11_spawn_proj(1);
                bank_sfx(SFX_BOMB);
            }
        } else {
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else { adv.boss_phase = 0; adv.boss_tmr = 38; }
        }
    } else if (adv.boss_type == BOSS_KAMAITACHI) {
        if (adv.boss_phase != 2) {
            if (adv.boss_y < b11_u2) {
                adv.boss_y += 3;
                if (adv.boss_y > b11_u2) adv.boss_y = b11_u2;
            } else {
                adv.boss_y = b11_u2;
            }
            adv.boss_gnd = 1;
        }
        if (adv.boss_phase == 0) {
            if (adv.boss_dir) { if (adv.boss_x > b11_minx + 2) adv.boss_x -= 2; }
            else              { if (adv.boss_x + 2 < b11_maxx) adv.boss_x += 2; }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else {
                if ((adv.boss_drop & 1) == 0) {
                    adv.boss_phase = 1;
                    adv.boss_tmr = 28;
                    adv.boss_vx = adv.boss_dir ? -3 : 3;
                    b11_sp_sx = (unsigned char)(b11_a + 16);
                    b11_sp_tmr = 90;
                    b11_sp_sy = (unsigned char)(b11_b + 24); b11_sp_vx = adv.boss_dir ? -52 : 52; b11_sp_vy = 0;  b11_spawn_proj(1);
                    b11_sp_sy = (unsigned char)(b11_b + 8);  b11_sp_vx = adv.boss_dir ? -44 : 44; b11_sp_vy = 10; b11_spawn_proj(1);
                    bank_sfx(SFX_SHOOT);
                } else {
                    adv.boss_phase = 2;
                    adv.boss_tmr = 46;
                    adv.boss_vx = adv.boss_dir ? -3 : 3;
                    bank_sfx(SFX_OVERTIME);
                }
                adv.boss_drop++;
            }
        } else if (adv.boss_phase == 1) {
            if (adv.boss_vx < 0) {
                if (adv.boss_x > b11_minx + 3) adv.boss_x -= 3; else adv.boss_vx = 3;
            } else {
                if (adv.boss_x + 3 < b11_maxx) adv.boss_x += 3; else adv.boss_vx = -3;
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else { adv.boss_phase = 0; adv.boss_tmr = 32; }
        } else {
            if (adv.boss_tmr <= 32) {
                if (adv.boss_vx < 0) {
                    if (adv.boss_x > b11_minx + 3) adv.boss_x -= 3; else adv.boss_vx = 3;
                } else {
                    if (adv.boss_x + 3 < b11_maxx) adv.boss_x += 3; else adv.boss_vx = -3;
                }
                if (adv.boss_tmr == 16) {
                    b11_sp_sx = (unsigned char)(b11_a + 16);
                    b11_sp_sy = (unsigned char)(b11_b + 16);
                    b11_sp_tmr = 90;
                    b11_aim_proj(1, 46);
                    bank_sfx(SFX_SHOOT);
                }
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else { adv.boss_phase = 0; adv.boss_tmr = 34; }
        }
    } else if (adv.boss_type == BOSS_OTAKEMARU) {
        b11_u2 = b11_u1 + 40;
        if (adv.boss_phase != 2) {
            if (adv.boss_y < b11_u2) adv.boss_y++;
            else if (adv.boss_y > b11_u2) adv.boss_y--;
        }
        if (adv.boss_phase == 0) {
            if (adv.boss_vx > 0) {
                adv.boss_x += 2;
                if (adv.boss_x >= b11_maxx) adv.boss_vx = -1;
            } else {
                adv.boss_x -= 2;
                if (adv.boss_x <= b11_minx) adv.boss_vx = 1;
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else {
                b11_px = adv.boss_drop;
                if (++adv.boss_drop >= 3) adv.boss_drop = 0;
                if (b11_px == 0) {
                    adv.boss_phase = 1;
                    adv.boss_tmr = 34;
                    if (++orochi_ox >= 3) orochi_ox = 0;
                    b11_sp_sx = (unsigned char)(b11_a + 16);
                    b11_sp_sy = (unsigned char)(b11_b + 18);
                    b11_sp_tmr = 24;
                    b11_aim_proj((unsigned char)(orochi_ox + 1), 52);
                    bank_sfx(SFX_SHOOT);
                } else if (b11_px == 1) {
                    adv.boss_phase = 2;
                    adv.boss_tmr = 28;
                    bank_sfx(SFX_OVERTIME);
                } else {
                    adv.boss_phase = 3;
                    adv.boss_tmr = 36;
                    orochi_tx = (p_px[0] > 224) ? 224 : p_px[0];
                    bank_sfx(SFX_OVERTIME);
                }
            }
        } else if (adv.boss_phase == 1) {
            if (adv.boss_tmr == 18) {
                if (++orochi_ox >= 3) orochi_ox = 0;
                b11_sp_sx = (unsigned char)(b11_a + 16);
                b11_sp_sy = (unsigned char)(b11_b + 18);
                b11_sp_tmr = 24;
                b11_aim_proj((unsigned char)(orochi_ox + 1), 52);
                bank_sfx(SFX_SHOOT);
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else { adv.boss_phase = 0; adv.boss_tmr = 28; }
        } else if (adv.boss_phase == 2) {
            if (adv.boss_tmr == 14) {
                adv.boss_x = (adv.boss_x < adv.boss_cam_x + 104) ? (b11_maxx - 8) : (b11_minx + 8);
                adv.boss_y = b11_u1 + 20;
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else { adv.boss_phase = 0; adv.boss_tmr = 22; }
        } else {
            if (adv.boss_tmr == 18) { shake_tmr = 8; bank_sfx(SFX_BOMB); }
            if (adv.boss_tmr <= 18 && p_alive[0] &&
                (unsigned char)(p_px[0] + PLR_W) > (unsigned char)(orochi_tx + 2) &&
                p_px[0] < (unsigned char)(orochi_tx + 14)) {
                bank_hurt_player(0);
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else { adv.boss_phase = 0; adv.boss_tmr = 30; }
        }
    }
}

#define ADV_OV_CHK
#include "adv_overrides.h"

unsigned int  adv_brk_bx;
unsigned int  adv_brk_by;
unsigned char brk_xl[MAX_BRK_DEBRIS];
unsigned char brk_xh[MAX_BRK_DEBRIS];
unsigned char brk_yl[MAX_BRK_DEBRIS];
unsigned char brk_yh[MAX_BRK_DEBRIS];
signed char   brk_vy[MAX_BRK_DEBRIS];
unsigned char brk_active;

/* Custom tileset 45-degree diagonal slopes (0xB0..0xB7 '/', 0xB8..0xBF '\')
   and climbable ladders (0xC0..0xC7) for both flat & tall Adventure stages.
   Reuses b11_* static scratch vars (0 new ADV_BSS bytes). */
static void adv_custom_slope_ladder_b11(void) {
    if (!p_alive[0] || adv.clear) return;
    if (adv.rows <= 26 && !fast_adv_slope_probe_b11()) return;
    b11_c = (adv.rows > 26) ? ((adv.cols > 64) ? 7 : 6) : 8;
    b11_u1 = adv.px + (PLR_W >> 1);
    b11_px = (unsigned char)(b11_u1 >> 3);
    if (b11_px >= adv.cols) return;
    b11_u2 = adv.py + PLR_H;

    /* 1. Diagonal 45-degree slope snap ([b2..b3-1] = /, [b3..b4-1] = \)
       Probe leading edges (right edge for '/', left edge for '\') and snap flush
       at the top 2px of a slope tile so walking off the apex onto flat solid ground
       never snags on the adjacent ground tile's side wall! */
    if (p_vy[0] >= 0 && b11_u2 >= ARENA_Y_TOP && adv_rbounds[2] < adv_rbounds[4]) {
        b11_py = (unsigned char)((b11_u2 - ARENA_Y_TOP) >> 3);
        if (b11_py < adv.rows) {
            b11_a = 0;
            /* 1a. Upward slope '/' — probe right-side leading edge (adv.px + PLR_W - 1) */
            if (adv_rbounds[2] < adv_rbounds[3]) {
                b11_u1 = adv.px + (PLR_W - 1);
                b11_px = (unsigned char)(b11_u1 >> 3);
                if (b11_px < adv.cols) {
                    b11_b = arena_map[((unsigned int)b11_py << b11_c) | b11_px];
                    b11_i = b11_py;
                    if ((b11_b < adv_rbounds[2] || b11_b >= adv_rbounds[3]) && b11_i > 0) {
                        b11_b = arena_map[((unsigned int)(b11_i - 1) << b11_c) | b11_px];
                        if (b11_b >= adv_rbounds[2] && b11_b < adv_rbounds[3]) b11_i--;
                    }
                    if (b11_b >= adv_rbounds[2] && b11_b < adv_rbounds[3]) {
                        b11_a = (unsigned char)(b11_u1 & 7);
                        b11_maxx = (unsigned int)ARENA_Y_TOP + ((unsigned int)b11_i << 3) +
                                   ((b11_a >= 5) ? 0 : (unsigned char)(7 - b11_a));
                        if (b11_u2 + 4 >= b11_maxx) {
                            adv.py = b11_maxx - PLR_H;
                            p_suby[0] = 0; p_vy[0] = 0; p_ground[0] = 1;
                            p_py[0] = (unsigned char)(adv.py - adv.cam_y);
                            b11_a = 1;
                        } else {
                            b11_a = 0;
                        }
                    } else {
                        b11_a = 0;
                    }
                }
            }
            /* 1b. Downward slope '\' — probe left-side leading edge (adv.px + 1) */
            if (!b11_a && adv_rbounds[3] < adv_rbounds[4]) {
                b11_u1 = adv.px + 1;
                b11_px = (unsigned char)(b11_u1 >> 3);
                if (b11_px < adv.cols) {
                    b11_b = arena_map[((unsigned int)b11_py << b11_c) | b11_px];
                    b11_i = b11_py;
                    if ((b11_b < adv_rbounds[3] || b11_b >= adv_rbounds[4]) && b11_i > 0) {
                        b11_b = arena_map[((unsigned int)(b11_i - 1) << b11_c) | b11_px];
                        if (b11_b >= adv_rbounds[3] && b11_b < adv_rbounds[4]) b11_i--;
                    }
                    if (b11_b >= adv_rbounds[3] && b11_b < adv_rbounds[4]) {
                        b11_a = (unsigned char)(b11_u1 & 7);
                        b11_maxx = (unsigned int)ARENA_Y_TOP + ((unsigned int)b11_i << 3) +
                                   ((b11_a <= 1) ? 0 : b11_a);
                        if (b11_u2 + 4 >= b11_maxx) {
                            adv.py = b11_maxx - PLR_H;
                            p_suby[0] = 0; p_vy[0] = 0; p_ground[0] = 1;
                            p_py[0] = (unsigned char)(adv.py - adv.cam_y);
                        }
                    }
                }
            }
        }
    }

    /* Restore center X / feet Y for ladder check below */
    b11_u1 = adv.px + (PLR_W >> 1);
    b11_px = (unsigned char)(b11_u1 >> 3);
    if (b11_px >= adv.cols) return;
    b11_u2 = adv.py + PLR_H;

    /* 2. Climbable ladder ([b4..b5-1]): climb up/down smoothly and hold exact Y when idle */
    if (!(pad_trig[0] & PAD_A) && adv.py + 7 >= ARENA_Y_TOP && adv_rbounds[4] < adv_rbounds[5]) {
        b11_py = (unsigned char)((adv.py + 7 - ARENA_Y_TOP) >> 3);
        b11_i  = (unsigned char)((b11_u2 - ARENA_Y_TOP) >> 3);
        b11_a  = (b11_py < adv.rows) ? arena_map[((unsigned int)b11_py << b11_c) | b11_px] : 0;
        b11_b  = (b11_i  < adv.rows) ? arena_map[((unsigned int)b11_i  << b11_c) | b11_px] : 0;
        if ((b11_a >= adv_rbounds[4] && b11_a < adv_rbounds[5]) || (b11_b >= adv_rbounds[4] && b11_b < adv_rbounds[5])) {
            if (pad_cur[0] & PAD_UP) {
                if (adv.py > ARENA_Y_TOP + 2) {
                    b11_py = (unsigned char)((adv.py - 2 - ARENA_Y_TOP) >> 3);
                    if (adv_tile_col_fast(arena_map[((unsigned int)b11_py << b11_c) | b11_px]) < COL_SOLID)
                        adv.py -= 2;
                }
                p_vy[0] = 0; p_suby[0] = 0; p_ground[0] = 1;
                p_py[0] = (unsigned char)(adv.py - adv.cam_y);
            } else if (pad_cur[0] & PAD_DOWN) {
                b11_py = (unsigned char)((b11_u2 + 2 - ARENA_Y_TOP) >> 3);
                if (b11_py < adv.rows && adv_tile_col_fast(arena_map[((unsigned int)b11_py << b11_c) | b11_px]) < COL_SOLID) {
                    adv.py += 2; p_drop[0] = 4;
                }
                p_vy[0] = 0; p_suby[0] = 0; p_ground[0] = 1;
                p_py[0] = (unsigned char)(adv.py - adv.cam_y);
            } else if (p_vy[0] >= 0) {
                p_vy[0] = 0; p_suby[0] = 0; p_ground[0] = 1;
                p_py[0] = (unsigned char)(adv.py - adv.cam_y);
            }
        }
    }
}

/* Animated BG Torii checkpoint: stays unlit until player passes through,
   ignites flame 1 -> 2 -> 3 -> 4 (8 frames each), then pulses slowly between frames 3 and 4.
   Reuses existing b11_* scratch vars (0 new ADV_BSS bytes). */
static void adv_step_custom_chk_b11(void) {
    if (adv.rows > 26 || !(adv.chk_hit & 1) || adv.boss_lock || !adv_chk_ncells) return;
    if (adv_vram_ack != adv_vram_seq) return;
    b11_a = (unsigned char)((adv.stage << 1) | (adv.zone ? 1 : 0));
    b11_px = adv_chk_col_ov[b11_a];
    if (b11_px == 0xFF) return;
    b11_py = adv_chk_row_ov[b11_a];
    if (adv.chk_anim > 0) {
        b11_b = (unsigned char)(1 + ((32 - adv.chk_anim) >> 3));
        if (b11_b > 4) b11_b = 4;
    } else {
        b11_b = (unsigned char)(3 + ((frame_cnt >> 5) & 1));
    }
    b11_c = 0;
    for (b11_i = 0; b11_i < adv_chk_ncells; b11_i++) {
        b11_sp_sx = (unsigned char)(b11_px + adv_chk_dx[b11_i]);
        b11_sp_sy = (unsigned char)(b11_py + adv_chk_dy[b11_i]);
        if (arena_map[((unsigned int)b11_sp_sy << 8) | b11_sp_sx] != adv_chk_frm[b11_b][b11_i]) {
            b11_c = 1;
            break;
        }
    }
    if (!b11_c) return;
    b11_sp_tmr = 0;
    for (b11_i = 0; b11_i < adv_chk_ncells; b11_i++) {
        b11_sp_sx = (unsigned char)(b11_px + adv_chk_dx[b11_i]);
        b11_sp_sy = (unsigned char)(b11_py + adv_chk_dy[b11_i]);
        b11_a = adv_chk_frm[b11_b][b11_i];
        arena_map[((unsigned int)b11_sp_sy << 8) | b11_sp_sx] = b11_a;
        b11_u1 = (unsigned int)b11_sp_sx << 3;
        if (b11_u1 >= adv.cam_x && b11_u1 < adv.cam_x + 256) {
            b11_u2 = ((b11_sp_sx & 32) ? NAMETABLE_B : NAMETABLE_A) +
                     (((unsigned int)(b11_sp_sy + ARENA_ROW_OFF)) << 5) + (b11_sp_sx & 31);
            vram_buf[b11_sp_tmr++] = MSB(b11_u2);
            vram_buf[b11_sp_tmr++] = LSB(b11_u2);
            vram_buf[b11_sp_tmr++] = b11_a;
        }
    }
    if (b11_sp_tmr) {
        vram_buf[b11_sp_tmr] = NT_UPD_EOF;
        set_vram_update(vram_buf);
        adv_vram_seq++;
    }
}

/* Animated 1-way cloud platforms (cycles cloud_1_way_06 <-> cloud_1_way_07).
   Yields whenever adv_step_custom_chk_b11, adv_step_b1, or bomb break already queued work.
   Uses ASM flat-map tile probe + cell emitter (~80 cycles/tile). */
static void adv_step_custom_cld_b11(void) {
    if (adv.rows > 26 || !adv_cld_ncells || (frame_cnt & 7) || shake_tmr || adv.crack_q_cnt) return;
    if (adv_vram_ack != adv_vram_seq) return;
    b11_a = (unsigned char)((adv.stage << 1) | (adv.zone ? 1 : 0));
    b11_c = adv_cld_cnt[b11_a];
    if (!b11_c) return;
    b11_i = adv_cld_off[b11_a];
    b11_sp_tmr = (unsigned char)(b11_i + b11_c);
    b11_b = (unsigned char)((frame_cnt >> 4) & 1);
    b11_sp_sx = b11_b ? adv_cld_frm[1][0] : adv_cld_frm[0][0];
    zp_sx = (unsigned char)(adv.cam_x >> 3);
    zp_tmp = 0;
    for (; b11_i < b11_sp_tmr; b11_i++) {
        b11_px = adv_cld_col[b11_i];
        if ((unsigned char)(b11_px + 3 - zp_sx) >= 38) continue;
        b11_py = adv_cld_row[b11_i];
        zp_py = (unsigned char)(b11_py + adv_cld_dy[0]);
        if (fast_flat_tile_b11((unsigned char)(b11_px + adv_cld_dx[0])) == b11_sp_sx) continue;
        for (b11_c = 0; b11_c < adv_cld_ncells; b11_c++) {
            zp_px = (unsigned char)(b11_px + adv_cld_dx[b11_c]);
            zp_py = (unsigned char)(b11_py + adv_cld_dy[b11_c]);
            zp_st = b11_b ? adv_cld_frm[1][b11_c] : adv_cld_frm[0][b11_c];
            fast_adv_put_cell_b11();
        }
        break;
    }
    if (zp_tmp) {
        vram_buf[zp_tmp] = NT_UPD_EOF;
        set_vram_update(vram_buf);
        adv_vram_seq++;
    }
}

/* Slow animated water (top_water_1 <-> top_water_3) for custom tileset stages.
   Uses ASM flat-map probe + cell emitter (~1500 cycles vs ~21800 in C). */
static void adv_step_custom_wtr_b11(void) {
    if (adv.rows > 26 || !adv_wtr_ncells || (frame_cnt & 7) != 2 || shake_tmr || adv.crack_q_cnt) return;
    if (adv_vram_ack != adv_vram_seq) return;
    b11_a = (unsigned char)((adv.stage << 1) | (adv.zone ? 1 : 0));
    b11_c = adv_wtr_cnt[b11_a];
    if (!b11_c) return;
    b11_i = adv_wtr_off[b11_a];
    b11_sp_tmr = (unsigned char)(b11_i + b11_c);
    b11_b = (unsigned char)((frame_cnt >> 5) & 1);
    b11_sp_sx = b11_b ? adv_wtr_frm[1][0] : adv_wtr_frm[0][0];
    zp_sx = (unsigned char)(adv.cam_x >> 3);
    zp_tmp = 0;
    for (; b11_i < b11_sp_tmr; b11_i++) {
        b11_px = adv_wtr_col[b11_i];
        if ((unsigned char)(b11_px + 4 - zp_sx) >= 39) continue;
        b11_py = adv_wtr_row[b11_i];
        zp_py = (unsigned char)(b11_py + adv_wtr_dy[0]);
        if (fast_flat_tile_b11((unsigned char)(b11_px + adv_wtr_dx[0])) == b11_sp_sx) continue;
        for (b11_c = 0; b11_c < adv_wtr_ncells; b11_c++) {
            zp_px = (unsigned char)(b11_px + adv_wtr_dx[b11_c]);
            zp_py = (unsigned char)(b11_py + adv_wtr_dy[b11_c]);
            zp_st = b11_b ? adv_wtr_frm[1][b11_c] : adv_wtr_frm[0][b11_c];
            fast_adv_put_cell_b11();
        }
        break;
    }
    if (zp_tmp) {
        vram_buf[zp_tmp] = NT_UPD_EOF;
        set_vram_update(vram_buf);
        adv_vram_seq++;
    }
}

extern void __fastcall__ fast_adv_pcloud_oam_b11(void);

/* Smooth 1px multi-layer OAM_BEHIND parallax clouds via ASM helper in BANK11.
   Only Bank 1 (Daitengu, stage 0) carries the R5 parallax cloud slice during boss lock;
   all stages carry it during normal traversal (!boss_lock). */
static void adv_custom_clouds_b11(void) {
    if (adv.rows > 26 || (adv.boss_lock && adv.stage != 0)) return;
    b11_a = (unsigned char)((adv.stage << 1) | (adv.zone ? 1 : 0));
    b11_c = adv_pcloud_cnt[b11_a];
    if (!b11_c) return;
    b11_px = adv_pcloud_off[b11_a];
    zp_px = b11_px;
    zp_py = (unsigned char)(b11_px + b11_c);
    fast_adv_pcloud_oam_b11();
}

/* Break 2x2 breakable blocks hit by a detonating Bomb Arrow into 4 falling SMB-style chunks.
   Uses only static/ZP scratch (0 software-stack locals). */
static void adv_spawn_brk_4_b11(void) {
    /* Inputs: zp_subx = c0, zp_suby = r0 */
    b11_u1 = (unsigned int)zp_subx << 3;
    b11_u2 = ((unsigned int)zp_suby << 3) + ARENA_Y_TOP;
    zp_tmp = (brk_vy[0] == 127 && brk_vy[1] == 127 && brk_vy[2] == 127 && brk_vy[3] == 127) ? 0 : 4;
    for (zp_i = 0; zp_i < 4; zp_i++) {
        b11_minx = b11_u1 + ((zp_i & 1) ? 8 : 0);
        b11_maxx = b11_u2 + ((zp_i & 2) ? 8 : 0);
        b11_sp_tmr = (unsigned char)(zp_tmp + zp_i);
        brk_xl[b11_sp_tmr] = (unsigned char)b11_minx;
        brk_xh[b11_sp_tmr] = (unsigned char)(b11_minx >> 8);
        brk_yl[b11_sp_tmr] = (unsigned char)b11_maxx;
        brk_yh[b11_sp_tmr] = (unsigned char)(b11_maxx >> 8);
        brk_vy[b11_sp_tmr] = (zp_i & 2) ? -5 : -8;
    }
    brk_active = 1;
}

static void adv_bomb_brk_b11(void) {
    /* Zero stack locals: b11_a=lo, b11_b=hi, b11_c=sh, b11_px=cx, b11_py=cy,
       b11_sp_sx=r_min..r_max, b11_sp_sy=c_min..c_max, zp_sx=rr, zp_sy=cc,
       zp_st=broke, zp_subx=c0, zp_suby=r0, zp_px=qc, zp_py=qr */
    b11_i = (unsigned char)((adv.stage << 1) | (adv.zone ? 1 : 0));
    b11_a = adv_brk_lo_ov[b11_i];
    b11_b = adv_brk_hi_ov[b11_i];
    if (b11_a >= b11_b || adv_brk_by < ARENA_Y_TOP) return;
    if (adv.rows <= 26) {
        zp_st = b11_a;
        zp_sa = b11_b;
        fast_adv_bomb_brk_b11();
        return;
    }
    b11_c = (adv.rows > 26) ? ((adv.cols > 64) ? 7 : 6) : 8;
    b11_px = (unsigned char)(adv_brk_bx >> 3);
    b11_py = (unsigned char)((adv_brk_by - ARENA_Y_TOP) >> 3);
    b11_sp_sx = (b11_py > 0) ? (unsigned char)(b11_py - 1) : 0;
    zp_sa = (unsigned char)(b11_py + 1);
    if (zp_sa >= adv.rows) zp_sa = (unsigned char)(adv.rows - 1);
    b11_sp_sy = (b11_px > 0) ? (unsigned char)(b11_px - 1) : 0;
    b11_sp_vx = (signed char)((b11_px + 1 < adv.cols) ? (b11_px + 1) : (adv.cols - 1));
    zp_st = 0;

    for (zp_sx = b11_sp_sx; zp_sx <= zp_sa; zp_sx++) {
        for (zp_sy = b11_sp_sy; zp_sy <= (unsigned char)b11_sp_vx; zp_sy++) {
            b11_u1 = (b11_c == 8) ? (((unsigned int)zp_sx << 8) | zp_sy)
                                  : (((unsigned int)zp_sx << b11_c) | zp_sy);
            b11_i = arena_map[b11_u1];
            if (b11_i < b11_a || b11_i >= b11_b) continue;
            if (adv.crack_q_cnt > 4) break;
            b11_i = (unsigned char)((b11_i - b11_a) & 3);
            zp_subx = zp_sy;
            if ((b11_i & 1) && zp_subx > 0) zp_subx--;
            zp_suby = zp_sx;
            if ((b11_i & 2) && zp_suby > 0) zp_suby--;
            for (zp_py = zp_suby; zp_py < (unsigned char)(zp_suby + 2) && zp_py < adv.rows; zp_py++) {
                for (zp_px = zp_subx; zp_px < (unsigned char)(zp_subx + 2) && zp_px < adv.cols; zp_px++) {
                    b11_u1 = (b11_c == 8) ? (((unsigned int)zp_py << 8) | zp_px)
                                          : (((unsigned int)zp_py << b11_c) | zp_px);
                    b11_i = arena_map[b11_u1];
                    if (b11_i >= b11_a && b11_i < b11_b) {
                        arena_map[b11_u1] = TILE_EMPTY;
                        if (adv.crack_q_cnt < 8) {
                            adv.crack_q_c[adv.crack_q_cnt] = zp_px;
                            adv.crack_q_r[adv.crack_q_cnt] = zp_py;
                            adv.crack_q_cnt++;
                        }
                    }
                }
            }
            adv_spawn_brk_4_b11();
            zp_st = 1;
        }
    }
    if (zp_st && shake_tmr < 6) shake_tmr = 6;
}

/* Push any 8x8 player OAM sprite (from zp_sx..spr_idx) overlapping a Torii right-leg
   tile behind BG so the hero walks in front of the left leg and behind the right leg.
   Uses only ZP/static scratch (0 stack locals, ~350 cycles). */
static void adv_torii_behind_b11(void) {
    b11_a = (unsigned char)((adv.stage << 1) | (adv.zone ? 1 : 0));
    if (!adv_torii_has[b11_a]) return;
    zp_st = adv_torii_rleg[0];
    zp_sa = adv_torii_rleg[1];
    zp_sy = adv_torii_rleg[2];

    if (adv.rows <= 26) {
        if (!fast_adv_torii_behind_b11()) return;

        b11_u2 = ((unsigned int)zp_subx << 3) - adv.cam_x;
        b11_c = spr_idx;
        for (b11_i = zp_sx; b11_i < b11_c; b11_i += 4) {
            if (OAM_BUF[b11_i] >= 239) continue;
            b11_u1 = (unsigned int)OAM_BUF[b11_i + 3];
            if ((signed int)(b11_u1 + 7) >= (signed int)b11_u2 && (signed int)b11_u1 <= (signed int)(b11_u2 + 7)) {
                OAM_BUF[b11_i + 2] |= OAM_BEHIND;
            }
        }
        return;
    }

    b11_b = (adv.cols > 64) ? 7 : 6;
    b11_c = spr_idx;
    for (b11_i = zp_sx; b11_i < b11_c; b11_i += 4) {
        b11_py = OAM_BUF[b11_i];
        if (b11_py >= 239) continue;
        b11_u1 = (unsigned int)(b11_py + 1) + adv.cam_y;
        if (b11_u1 + 7 < ARENA_Y_TOP) continue;
        b11_sp_sy = (b11_u1 >= ARENA_Y_TOP) ? (unsigned char)((b11_u1 - ARENA_Y_TOP) >> 3) : 0;
        b11_sp_tmr = (unsigned char)((b11_u1 + 7 - ARENA_Y_TOP) >> 3);
        if (b11_sp_tmr >= adv.rows) b11_sp_tmr = (unsigned char)(adv.rows - 1);
        b11_u2 = adv.cam_x + OAM_BUF[b11_i + 3];
        b11_px = (unsigned char)(b11_u2 >> 3);
        b11_sp_sx = (unsigned char)((b11_u2 + 7) >> 3);
        if (b11_sp_sx >= adv.cols) b11_sp_sx = (unsigned char)(adv.cols - 1);
        for (zp_py = b11_sp_sy; zp_py <= b11_sp_tmr; zp_py++) {
            for (zp_px = b11_px; zp_px <= b11_sp_sx; zp_px++) {
                b11_a = arena_map[((unsigned int)zp_py << b11_b) | zp_px];
                if (b11_a == zp_st || b11_a == zp_sa || b11_a == zp_sy) {
                    OAM_BUF[b11_i + 2] |= OAM_BEHIND;
                    zp_py = b11_sp_tmr;
                    break;
                }
            }
        }
    }
}

void __fastcall__ adv_b11_dispatch(unsigned char fn) {
    if (fn == 0)      adv_draw_boss48_b11();
    else if (fn == 1) adv_step_new_bosses_b11();
    else if (fn == 4) { adv_step_custom_chk_b11(); adv_step_custom_cld_b11(); adv_step_custom_wtr_b11(); }
    else if (fn == 5) adv_bomb_brk_b11();
    else if (fn == 6) adv_torii_behind_b11();
    else if (fn == 7) adv_custom_clouds_b11();
    else              {
        adv_custom_slope_ladder_b11();
        if (brk_active == 1) fast_adv_step_brk_b11();
        else if (brk_active) brk_active = 1;
    }
}
