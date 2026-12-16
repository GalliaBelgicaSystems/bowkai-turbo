/* BANK13: Celeste / Super Meat Boy Adventure Mechanics Engine
   - Crumble / Falling Blocks (TILE_CRUMBLE 0x0D -> TILE_CRUMBLE_SHK 0x8F -> TILE_EMPTY -> respawn)
   - Bounce Springs (TILE_SPRING 0x0F: high launch + dash/airjump refresh)
   - Slippery Ice Floors (TILE_ICE 0x0E: sets adv_on_ice flag for BANK1 physics)
   - Shootable Target Switch (TILE_TARGET 0x8C) -> Timed Switch Gates (TILE_GATE 0x8D <-> TILE_GATE_OPEN 0x8E)
   - Vertical Saws (HZ_VSAW = 3) & Extra Hazard Slots #4..#7 (ah2_*, raising cap 4 -> 8)
   - Respawning Dash Crystals (PUP_CRYSTAL = 10: resets dash_cd + airjump, respawns in 2.5s)
   - 3rd Checkpoint Flagpole (adv_chk3_x/y/hit) for extra-long stages

   Compiled without -Cl (uses C stack for tiny locals) so ADV_BSS stays compact. */
#include "game.h"
#include "sfx.h"

#define MAX_CRUMBLE 6
#define MAX_SW_GATES 8

#define B13_TILES 0x01
#define B13_VSAW  0x02
#define B13_EX_HZ 0x04
#define B13_CRYS  0x08
#define B13_CHK3  0x10

unsigned char adv_on_ice;
unsigned char adv_b13_mask;
unsigned char ah2_active[MAX_ADV_HAZARDS_EX];
unsigned int  ah2_x[MAX_ADV_HAZARDS_EX];
unsigned int  ah2_y[MAX_ADV_HAZARDS_EX];
signed char   ah2_vx[MAX_ADV_HAZARDS_EX];
unsigned int  ah2_minx[MAX_ADV_HAZARDS_EX];
unsigned int  ah2_maxx[MAX_ADV_HAZARDS_EX];
unsigned char fb_tick2[MAX_ADV_HAZARDS_EX];
unsigned int  adv_chk3_x;
unsigned int  adv_chk3_y;
unsigned char adv_chk3_hit;
unsigned char crys_tmr[MAX_ADV_PUPS];

static unsigned char crm_c[MAX_CRUMBLE];
static unsigned char crm_r[MAX_CRUMBLE];
static unsigned char crm_tmr[MAX_CRUMBLE];
static unsigned char sw_tmr;
static unsigned char sw_cnt;
static unsigned char sw_c[MAX_SW_GATES];
static unsigned char sw_r[MAX_SW_GATES];
static unsigned char *b13_rp;
static unsigned char b13_r, b13_c;

static unsigned char b13_clip_sx(unsigned int wx) {
    unsigned int d = wx - adv.cam_x;
    return (d > 248U) ? 255 : (unsigned char)d;
}

static unsigned char b13_clip_sy(unsigned int wy) {
    unsigned int d = wy - adv.cam_y;
    return (d >= 232U) ? 255 : (unsigned char)d;
}

static void b13_spawn_pt(unsigned int wx, unsigned int wy, unsigned char tile, unsigned char pal) {
    unsigned char pi;
    for (pi = 0; pi < MAX_PARTICLES; pi++) {
        if (pt_tmr[pi] == 0) {
            pt_tmr[pi] = 12;
            adv_pwx[pi] = wx;
            adv_pwy[pi] = wy;
            pt_x[pi] = b13_clip_sx(wx);
            pt_y[pi] = b13_clip_sy(wy);
            pt_tile[pi] = tile;
            pt_pal[pi] = pal;
            return;
        }
    }
}

static unsigned int b13_row_off(unsigned char r) {
    if (adv.rows <= 26) return (unsigned int)r << 8;
    if (adv.cols > 96)  return (unsigned int)r << 7;
    if (adv.cols > 64)  return ((unsigned int)r << 6) + ((unsigned int)r << 5);
    return (unsigned int)r << 6;
}

static void b13_queue_tile(unsigned char cc, unsigned char cr, unsigned char tile) {
    arena_map[b13_row_off(cr) + cc] = tile;
    if (adv.crack_q_cnt < 8) {
        adv.crack_q_c[adv.crack_q_cnt] = cc;
        adv.crack_q_r[adv.crack_q_cnt] = cr;
        adv.crack_q_cnt++;
    }
}

static unsigned char b13_tile_at(unsigned int wx, unsigned int wy) {
    unsigned char col, row;
    if (wy < ARENA_Y_TOP) return TILE_EMPTY;
    col = (unsigned char)(wx >> 3);
    row = (unsigned char)((wy - ARENA_Y_TOP) >> 3);
    if (col >= adv.cols || row >= adv.rows) return TILE_EMPTY;
    return arena_map[b13_row_off(row) + col];
}

static void b13_trigger_crumble(unsigned char cc, unsigned char cr) {
    unsigned char i, free_i = 255;
    if (cc >= adv.cols || cr >= adv.rows) return;
    if (arena_map[b13_row_off(cr) + cc] != TILE_CRUMBLE) return;
    for (i = 0; i < MAX_CRUMBLE; i++) {
        if (crm_tmr[i] != 0 && crm_c[i] == cc && crm_r[i] == cr) return;
        if (crm_tmr[i] == 0 && free_i == 255) free_i = i;
    }
    if (free_i == 255) return;
    crm_c[free_i] = cc;
    crm_r[free_i] = cr;
    crm_tmr[free_i] = 24;
    b13_queue_tile(cc, cr, adv_custom_chr ? 0x69 : TILE_CRUMBLE_SHK);
}

/* fn = 0: Stage load init (PPU off) — scan Celeste tiles/entities and set adv_b13_mask. */
static void adv_celeste_init_b13(void) {
    unsigned char c, mask = 0;
    adv_on_ice = 0;
    sw_tmr = 0;
    sw_cnt = 0;
    adv_chk3_hit = 0;
    for (c = 0; c < MAX_CRUMBLE; c++) crm_tmr[c] = 0;
    for (c = 0; c < MAX_ADV_PUPS; c++) {
        crys_tmr[c] = 0;
        if (adv.ap_type[c] == PUP_CRYSTAL) mask |= B13_CRYS;
    }
    for (c = 0; c < MAX_ADV_HAZARDS; c++) {
        if (adv.ah_active[c] == HZ_VSAW) mask |= B13_VSAW;
    }
    for (c = 0; c < MAX_ADV_HAZARDS_EX; c++) {
        fb_tick2[c] = 0;
        if (ah2_active[c]) mask |= B13_EX_HZ;
    }
    if (adv_chk3_x) mask |= B13_CHK3;
    if (!adv_custom_chr || adv.stage >= 3) {
        unsigned int stride = (adv.rows <= 26) ? 256U : ((adv.cols > 96) ? 128U : ((adv.cols > 64) ? 96U : 64U));
        unsigned char cols = adv.cols;
        unsigned char rows = adv.rows;
        unsigned char cust = adv_custom_chr;
        b13_rp = arena_map;
        for (b13_r = 0; b13_r < rows; b13_r++) {
            for (b13_c = 0; b13_c < cols; b13_c++) {
                unsigned char t = b13_rp[b13_c];
                if (!t) continue;
                if (t == TILE_CRUMBLE || t == TILE_ICE || t == TILE_SPRING) {
                    mask |= B13_TILES;
                    if (cust) { b13_r = rows; break; }
                } else if (!cust && t == TILE_GATE) {
                    mask |= B13_TILES;
                    if (sw_cnt < MAX_SW_GATES) {
                        sw_c[sw_cnt] = b13_c;
                        sw_r[sw_cnt] = b13_r;
                        sw_cnt++;
                    }
                }
            }
            b13_rp += stride;
        }
    }
    adv_b13_mask = mask;
}

/* fn = 2: Arrow struck TILE_TARGET ('G') — open all 'D' gates for 4 seconds! */
static void adv_celeste_switch_b13(void) {
    unsigned char i;
    sw_tmr = 240;
    for (i = 0; i < sw_cnt; i++) {
        if (arena_map[b13_row_off(sw_r[i]) + sw_c[i]] == TILE_GATE) {
            b13_queue_tile(sw_c[i], sw_r[i], TILE_GATE_OPEN);
        }
    }
    b13_spawn_pt(adv.px + 4, adv.py, SPR_SPARK, 3);
    bank_sfx(SFX_POWERUP);
}

static void b13_step_vsaw(unsigned int *hx, unsigned int *hy, signed char *hvx,
                          unsigned int miny, unsigned int maxy) {
    unsigned int y = *hy;
    signed char spd = *hvx;
    if (spd == 0) spd = 1;
    if (spd > 0) {
        y += (unsigned char)(spd << 1);
        if (y >= maxy) { y = maxy; *hvx = -spd; }
    } else {
        unsigned char s = (unsigned char)((-spd) << 1);
        if (y <= miny + s) { y = miny; *hvx = -spd; }
        else y -= s;
    }
    *hy = y;
    if (p_alive[0] && p_invuln[0] == 0 &&
        (unsigned int)(adv.px + PLR_W - *hx) <= (PLR_W + 8) &&
        ABS_DIFF16_LT(adv.py + 7, y + 4, 10)) {
        bank_hurt_player(0);
    }
}

/* fn = 1: Per-frame tick (called from adv_step_b1 when !adv.boss_lock). */
static void adv_celeste_step_b13(void) {
    unsigned char i, t1, t2;
    unsigned char m = adv_b13_mask;
    unsigned int px0, py0;

    if (adv.boss_lock) return;
    px0 = adv.px;
    py0 = adv.py;

    if (m) {
    /* 1..3. Slippery Ice, Bounce Springs, Crumble Blocks (only if stage has Celeste tiles!) */
    if (m & B13_TILES) {
        if (p_ground[0] &&
            b13_tile_at(px0 + (PLR_W >> 1), py0 + PLR_H + 1) == TILE_ICE) {
            adv_on_ice = 1;
        } else {
            adv_on_ice = 0;
        }

        if (p_alive[0]) {
            t1 = b13_tile_at(px0 + 3, py0 + PLR_H - 2);
            t2 = b13_tile_at(px0 + PLR_W - 4, py0 + PLR_H - 2);
            if (t1 == TILE_SPRING || t2 == TILE_SPRING) {
                p_vy[0] = -76;
                p_ground[0] = 0;
                p_coyote[0] = 0;
                p_dash[0] = 0;
                p_dash_cd[0] = 0;
                p_airjump[0] = 1;
                b13_spawn_pt(px0 + 2, py0 + 10, SPR_SPARK, 3);
                bank_sfx(SFX_JUMP);
            }
            if (p_ground[0] && py0 + PLR_H + 1 >= ARENA_Y_TOP) {
                unsigned char fr = (unsigned char)((py0 + PLR_H + 1 - ARENA_Y_TOP) >> 3);
                b13_trigger_crumble((unsigned char)((px0 + 2) >> 3), fr);
                b13_trigger_crumble((unsigned char)((px0 + PLR_W - 3) >> 3), fr);
            }
            if (p_wall[0] != 0 && py0 + 6 >= ARENA_Y_TOP) {
                unsigned char wr = (unsigned char)((py0 + 6 - ARENA_Y_TOP) >> 3);
                unsigned char wc = (p_wall[0] == 1) ? (unsigned char)((px0 - 1) >> 3)
                                                    : (unsigned char)((px0 + PLR_W) >> 3);
                b13_trigger_crumble(wc, wr);
            }
        }
        for (i = 0; i < MAX_CRUMBLE; i++) {
            unsigned char tm = crm_tmr[i];
            if (tm == 0) continue;
            if (tm <= 24) {
                if (tm == 1) {
                    b13_queue_tile(crm_c[i], crm_r[i], TILE_EMPTY);
                    b13_spawn_pt((unsigned int)crm_c[i] << 3,
                                 ARENA_Y_TOP + ((unsigned int)crm_r[i] << 3), SPR_PUFF_S, 1);
                    bank_sfx(SFX_BREAK);
                    crm_tmr[i] = 175;
                } else {
                    crm_tmr[i] = (unsigned char)(tm - 1);
                }
            } else {
                if (tm == 25) {
                    unsigned int gx = (unsigned int)crm_c[i] << 3;
                    unsigned int gy = ARENA_Y_TOP + ((unsigned int)crm_r[i] << 3);
                    if (px0 + PLR_W <= gx || px0 >= gx + 8 || py0 + PLR_H <= gy || py0 >= gy + 8) {
                        b13_queue_tile(crm_c[i], crm_r[i], TILE_CRUMBLE);
                        crm_tmr[i] = 0;
                    }
                } else {
                    crm_tmr[i] = (unsigned char)(tm - 1);
                }
            }
        }
    }

    /* 4. Target Switch Gate timer */
    if (sw_tmr > 0) {
        sw_tmr--;
        if (sw_tmr == 0 && sw_cnt > 0) {
            unsigned char blocked = 0;
            for (i = 0; i < sw_cnt; i++) {
                unsigned int gx = (unsigned int)sw_c[i] << 3;
                unsigned int gy = ARENA_Y_TOP + ((unsigned int)sw_r[i] << 3);
                if (px0 + PLR_W > gx && px0 < gx + 8 && py0 + PLR_H > gy && py0 < gy + 8) {
                    blocked = 1;
                    break;
                }
            }
            if (blocked) {
                sw_tmr = 6;
            } else {
                for (i = 0; i < sw_cnt; i++) {
                    b13_queue_tile(sw_c[i], sw_r[i], TILE_GATE);
                }
                bank_sfx(SFX_CLANG);
            }
        }
    }

    /* 5. Vertical Saws in slots 0..3 (30Hz step, matching horizontal saws) */
    if (m & B13_VSAW) {
        for (i = 0; i < MAX_ADV_HAZARDS; i++) {
            if (adv.ah_active[i] != HZ_VSAW) continue;
            if (((i ^ frame_cnt) & 1) != 0) continue;
            b13_step_vsaw(&adv.ah_x[i], &adv.ah_y[i], &adv.ah_vx[i], adv.ah_minx[i], adv.ah_maxx[i]);
        }
    }

    /* 6. Extra Hazard slots #4..#7 (HZ_SAW, HZ_FIREBAR, HZ_VSAW) */
    if (m & B13_EX_HZ) {
        for (i = 0; i < MAX_ADV_HAZARDS_EX; i++) {
            unsigned char kind = ah2_active[i];
            if (!kind) continue;
            if (kind == HZ_FIREBAR) {
                fb_tick2[i] += ah2_vx[i];
                if (p_alive[0] && p_invuln[0] == 0 &&
                    ABS_DIFF16_LT(px0 + 6, ah2_minx[i], 38) &&
                    ABS_DIFF16_LT(py0 + 7, ah2_y[i], 36)) {
                    unsigned char ang = (unsigned char)((ah2_maxx[i] + (fb_tick2[i] >> 3)) & 31);
                    unsigned int ex = (unsigned int)((int)ah2_minx[i] + fb_off[ang] - 4);
                    unsigned int ay = (unsigned int)((int)ah2_y[i] + fb_off[(unsigned char)((ang + 8) & 31)]);
                    if ((unsigned int)(px0 + PLR_W - ex) <= (PLR_W + 8) &&
                        ABS_DIFF16_LT(py0 + 7, ay, 10)) {
                        bank_hurt_player(0);
                    }
                }
                continue;
            }
            if (((i ^ frame_cnt) & 1) != 0) continue;
            if (kind == HZ_VSAW) {
                b13_step_vsaw(&ah2_x[i], &ah2_y[i], &ah2_vx[i], ah2_minx[i], ah2_maxx[i]);
            } else {
                unsigned int ex = ah2_x[i];
                if (ah2_vx[i] > 0) {
                    ex += 2;
                    if (ex >= ah2_maxx[i]) { ex = ah2_maxx[i]; ah2_vx[i] = -1; }
                } else {
                    ex -= 2;
                    if (ex <= ah2_minx[i]) { ex = ah2_minx[i]; ah2_vx[i] = 1; }
                }
                ah2_x[i] = ex;
                if (p_alive[0] && p_invuln[0] == 0 &&
                    (unsigned int)(px0 + PLR_W - ex) <= (PLR_W + 8) &&
                    ABS_DIFF16_LT(py0 + 7, ah2_y[i] + 4, 10)) {
                    bank_hurt_player(0);
                }
            }
        }
    }

    /* 7. Respawning Dash Crystals (PUP_CRYSTAL = 10) */
    if (m & B13_CRYS) {
        for (i = 0; i < MAX_ADV_PUPS; i++) {
            if (adv.ap_type[i] != PUP_CRYSTAL) continue;
            if (crys_tmr[i] > 0) {
                crys_tmr[i]--;
                if (crys_tmr[i] == 0) {
                    b13_spawn_pt(adv.ap_x[i], adv.ap_y[i], SPR_SPARK, 3);
                }
                continue;
            }
            if (p_alive[0] &&
                (unsigned int)(px0 + PLR_W - adv.ap_x[i]) <= (PLR_W + 10) &&
                ABS_DIFF16_LT(py0 + 7, adv.ap_y[i] + 4, 12)) {
                p_dash_cd[0] = 0;
                p_airjump[0] = 1;
                crys_tmr[i] = 150;
                b13_spawn_pt(adv.ap_x[i], adv.ap_y[i], SPR_CATCH2, 3);
                bank_sfx(SFX_CATCH);
            }
        }
    }
    } /* if (m) */

    /* 8. Checkpoints (chk1, chk2, chk3) — instant frame-1 trigger */
    if (p_alive[0] && (((adv.chk_hit & 3) != 3) || ((m & B13_CHK3) && !adv_chk3_hit))) {
        unsigned char tall = (adv.rows > 26);
        unsigned char ci;
        unsigned int pr = px0 + PLR_W;
        for (ci = 0; ci < 3; ci++) {
            unsigned int fx, fy;
            if (ci == 0) {
                if ((adv.chk_hit & 1) || !adv.chk_x) continue;
                fx = adv.chk_x; fy = adv.chk_y;
            } else if (ci == 1) {
                if ((adv.chk_hit & 2) || !adv.chk2_x) continue;
                fx = adv.chk2_x; fy = adv.chk2_y;
            } else {
                if (adv_chk3_hit || !adv_chk3_x) continue;
                fx = adv_chk3_x; fy = adv_chk3_y;
            }
            if (tall ? (pr >= fx && px0 <= fx + 16 &&
                        py0 + PLR_H >= fy - 8 && py0 <= fy + 16)
                     : (pr >= fx)) {
                if (ci == 0) {
                    adv.chk_hit |= 1;
                    adv.chk_anim = adv_custom_chr ? 32 : 14;
                } else if (ci == 1) {
                    adv.chk_hit |= 2;
                    adv.chk_anim = 14;
                } else {
                    adv_chk3_hit = 1;
                    adv.chk_anim = 14;
                }
                adv_cp_active = 1;
                adv_cp_stage = adv.stage;
                adv_cp_zone = adv.zone;
                adv_cp_x = fx;
                adv_cp_y = fy;
                adv.safe_x = fx;
                adv.safe_y = fy;
                b13_spawn_pt(fx + 4, fy - 6, SPR_SPARK, 3);
                b13_spawn_pt(fx + 4, fy + 2, SPR_SPARK, 0);
                bank_sfx(SFX_POWERUP);
            }
        }
    }
}

static void b13_draw_haz(unsigned char kind, unsigned int hx, unsigned int hy,
                         unsigned int hmin, unsigned int hmax, unsigned char tick) {
    unsigned char sx, sy;
    unsigned char tall = (adv.rows > 26);
    if (kind == HZ_FIREBAR) {
        unsigned char ph;
        unsigned int bx, by;
        if ((unsigned int)(hmin + 32 - adv.cam_x) >= 312) return;
        ph = (unsigned char)((hmax + (tick >> 3)) & 31);
        bx = (unsigned int)((int)hmin + fb_off[ph] - 4);
        by = (unsigned int)((int)hy + fb_off[(unsigned char)((ph + 8) & 31)] - 4);
        sx = b13_clip_sx(bx);
        sy = tall ? b13_clip_sy(by) : ((by < 224) ? (unsigned char)by : 255);
        if (sx >= 248 || sy >= 224) return;
        zp_sx = sx; zp_sy = sy;
        zp_st = SPR_FIREBALL;
        zp_sa = (frame_cnt & 4) ? 0 : 3;
        fast_spr();
    } else {
        sx = b13_clip_sx(hx);
        sy = tall ? b13_clip_sy(hy) : ((hy < 224) ? (unsigned char)hy : 255);
        if (sx >= 248 || sy >= 224) return;
        zp_sx = sx; zp_sy = sy;
        zp_st = (frame_cnt & 4) ? SPR_SHURIKEN1 : SPR_SHURIKEN2;
        zp_sa = (kind == HZ_VSAW) ? 3 : 0;
        fast_spr();
    }
}

/* fn = 3: OAM draw for vertical saws (0..3), extra hazards (4..7), Dash Crystals, 3rd checkpoint. */
static void adv_celeste_oam_b13(void) {
    unsigned char i, sx, sy;
    unsigned char m = adv_b13_mask;
    unsigned char tall;

    if (!m || adv.boss_lock) return;
    tall = (adv.rows > 26);

    /* Vertical saws in slots 0..3 */
    if (m & B13_VSAW) {
        for (i = 0; i < MAX_ADV_HAZARDS; i++) {
            if (adv.ah_active[i] == HZ_VSAW) {
                b13_draw_haz(HZ_VSAW, adv.ah_x[i], adv.ah_y[i], 0, 0, 0);
            }
        }
    }

    /* Extra hazards in slots 4..7 */
    if (m & B13_EX_HZ) {
        for (i = 0; i < MAX_ADV_HAZARDS_EX; i++) {
            if (!ah2_active[i]) continue;
            b13_draw_haz(ah2_active[i], ah2_x[i], ah2_y[i], ah2_minx[i], ah2_maxx[i], fb_tick2[i]);
        }
    }

    /* Dash Crystals (PUP_CRYSTAL = 10) */
    if (m & B13_CRYS) {
        for (i = 0; i < MAX_ADV_PUPS; i++) {
            if (adv.ap_type[i] != PUP_CRYSTAL) continue;
            sx = b13_clip_sx(adv.ap_x[i]);
            sy = tall ? b13_clip_sy(adv.ap_y[i]) : ((adv.ap_y[i] < 224) ? (unsigned char)adv.ap_y[i] : 255);
            if (sx >= 248 || sy >= 224) continue;
            if (crys_tmr[i] == 0) {
                zp_sx = sx;
                zp_sy = (unsigned char)(sy + ((frame_cnt & 8) ? 1 : 0));
                zp_st = (frame_cnt & 4) ? SPR_GLINT : SPR_CATCH1;
                zp_sa = 3;
                fast_spr();
            } else if ((frame_cnt & 4) == 0) {
                zp_sx = (unsigned char)(sx + 2);
                zp_sy = (unsigned char)(sy + 2);
                zp_st = SPR_AIM_DOT;
                zp_sa = 1;
                fast_spr();
            }
        }
    }

    /* 3rd Checkpoint flagpole */
    if (m & B13_CHK3) {
        sx = b13_clip_sx(adv_chk3_x);
        sy = tall ? b13_clip_sy(adv_chk3_y) : ((adv_chk3_y < 224) ? (unsigned char)adv_chk3_y : 255);
        if (sx < 248 && sy >= 12 && sy < 224) {
            unsigned char f_y = adv_chk3_hit ? (unsigned char)(sy - 9) : (unsigned char)(sy + 5);
            zp_sx = sx; zp_sy = (unsigned char)(sy - 10); zp_st = SPR_FLAG_TOP; zp_sa = 3; fast_spr();
            zp_sy = (unsigned char)(sy - 2);  zp_st = SPR_FLAG_POLE; fast_spr();
            zp_sy = (unsigned char)(sy + 6);  fast_spr();
            zp_sx = (unsigned char)(sx + 5); zp_sy = f_y;
            zp_st = adv_chk3_hit ? ((frame_cnt & 8) ? SPR_FLAG_0 : SPR_FLAG_1) : SPR_FLAG_0;
            zp_sa = adv_chk3_hit ? 0 : 1;
            fast_spr();
        }
    }
}

void __fastcall__ adv_b13_dispatch(unsigned char fn) {
    if (fn == 0)      adv_celeste_init_b13();
    else if (fn == 1) adv_celeste_step_b13();
    else if (fn == 2) adv_celeste_switch_b13();
    else              adv_celeste_oam_b13();
}
