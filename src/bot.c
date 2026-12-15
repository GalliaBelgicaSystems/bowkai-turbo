#include "game.h"
#include "sfx.h"

#define b_j zp_i
static unsigned char b_i, b_pad, b_best_idx, b_best_dist;
static unsigned char b_stk_idx, b_stk_dist, b_stk_x, b_stk_y;
static unsigned char b_tx, b_ty, b_adx, b_ady, b_nx, b_ny;
static unsigned char b_cx, b_cy, b_px, b_py, b_ammo, b_gnd, b_wall;
static unsigned char b_t1, b_t2, b_d, b_st, b_diff, b_chk_fly, b_chk_stk, b_cur_tgt, b_teams;
static unsigned char b_tgt[MAX_PLAYERS] = { 255, 255, 255, 255 };

/* Cached per-difficulty parameters (avoid 16-bit cc65 table-compare overhead) */
static unsigned char bd_loaded = 255;
static unsigned char bd_r, bd_lim, bd_so, bd_jdy, bd_wjm;
static unsigned char bd_sb, bd_sm, bd_ht, bd_hr, bd_vt, bd_vr, bd_dt, bd_dr;

/* Aggro / difficulty tuning tables: [BOT_EASY, BOT_MEDIUM, BOT_HARD] */
static const unsigned char bot_danger_r[3]   = {   8,  11,  12 };
static const unsigned char bot_danger_lim[3] = {  17,  23,  25 };
static const unsigned char bot_standoff[3]   = {  44,  24,  12 };
static const unsigned char bot_jump_dy[3]    = {  20,  12,  12 };
static const unsigned char bot_wj_mask[3]    = {   3,   3,   1 };
static const unsigned char bot_shot_base[3]  = {  13,   6,   3 };
static const unsigned char bot_shot_mask[3]  = {   7,   3,   1 };
static const unsigned char bot_h_tol[3]      = {   8,  12,  14 };
static const unsigned char bot_h_rng[3]      = { 130, 180, 224 };
static const unsigned char bot_v_tol[3]      = {   8,  12,  14 };
static const unsigned char bot_v_rng[3]      = { 100, 135, 176 };
static const unsigned char bot_d_tol[3]      = {   8,  12,  18 };
static const unsigned char bot_d_rng[3]      = {  80, 120, 160 };

static void bot_step_player(void) {
    if (!p_alive[b_i]) {
        pad_cur[b_i] = 0;
        return;
    }

    b_diff = bot_diff;
    if (b_diff != bd_loaded) {
        bd_loaded = b_diff;
        bd_r   = bot_danger_r[b_diff];
        bd_lim = bot_danger_lim[b_diff];
        bd_so  = bot_standoff[b_diff];
        bd_jdy = bot_jump_dy[b_diff];
        bd_wjm = bot_wj_mask[b_diff];
        bd_sb  = bot_shot_base[b_diff];
        bd_sm  = bot_shot_mask[b_diff];
        bd_ht  = bot_h_tol[b_diff];
        bd_hr  = bot_h_rng[b_diff];
        bd_vt  = bot_v_tol[b_diff];
        bd_vr  = bot_v_rng[b_diff];
        bd_dt  = bot_d_tol[b_diff];
        bd_dr  = bot_d_rng[b_diff];
    }

    b_pad = 0;
    b_best_idx = 255;
    b_best_dist = 255;
    b_stk_idx = 255;
    b_stk_dist = 255;
    b_px = p_px[b_i];
    b_py = p_py[b_i];
    b_ammo = p_ammo[b_i];
    b_gnd = p_ground[b_i];
    b_wall = p_wall[b_i];

    b_cx = b_px + (PLR_W >> 1);
    b_cy = b_py + (PLR_H >> 1);

    /* 1. Single pass over arrows: catch/dodge danger OR find nearest stuck arrow */
    if (b_diff == BOT_HARD) {
        b_chk_fly = ((frame_cnt & 12) != 0) ? 1 : 0;
        b_chk_stk = (b_ammo == 0 && (frame_cnt & 192) != 192) ? 1 : 0;
    } else if (b_diff == BOT_EASY) {
        b_chk_fly = ((frame_cnt & 12) == 0) ? 1 : 0;
        b_chk_stk = (b_ammo == 0 && !(frame_cnt & 192)) ? 1 : 0;
    } else {
        b_chk_fly = ((frame_cnt >> 2) & 1);
        b_chk_stk = (b_ammo == 0 && !(frame_cnt & 128)) ? 1 : 0;
    }

    if (b_chk_fly || b_chk_stk) {
        b_tx = b_cx; b_tx -= bd_r;
        b_ty = b_cy; b_ty -= bd_r;
        for (b_j = 0; b_j < MAX_ARROWS; b_j++) {
            b_st = a_state[b_j];
            if (b_st == ARROW_FREE) continue;
            if (b_st == ARROW_FLYING) {
                if (!b_chk_fly) continue;
                if (a_owner[b_j] != b_i || a_grace[b_j] == 0) {
                    b_t1 = a_px[b_j]; b_t1 -= b_tx;
                    if (b_t1 < bd_lim) {
                        b_t2 = a_py[b_j]; b_t2 -= b_ty;
                        if (b_t2 < bd_lim) {
                            if (b_diff == BOT_EASY) {
                                b_pad = (b_ammo == 0 && !(p_aipad[b_i] & PAD_B)) ? PAD_B : PAD_A;
                            } else {
                                b_pad = (b_ammo < MAX_AMMO && (((frame_cnt >> 2) + b_i) & 1) && !(p_aipad[b_i] & PAD_B)) ? PAD_B : PAD_A;
                                if (b_diff == BOT_HARD && b_pad == PAD_A && p_dash_cd[b_i] == 0 && !p_draw[b_i]) {
                                    p_dash[b_i] = DASH_FRAMES;
                                    p_dash_cd[b_i] = turbo_mode ? 18 : 28;
                                    p_facing[b_i] = (a_px[b_j] >= b_cx) ? 1 : 0;
                                }
                            }
                            p_aipad[b_i] = b_pad;
                            pad_cur[b_i] = b_pad;
                            return;
                        }
                    }
                }
            } else if (b_chk_stk) {
                b_t1 = a_px[b_j];
                b_t2 = a_py[b_j];
                b_nx = (b_t1 > b_cx) ? (b_t1 - b_cx) : (b_cx - b_t1);
                b_ny = (b_t2 > b_cy) ? (b_t2 - b_cy) : (b_cy - b_t2);
                b_st = (b_nx >> 1) + (b_ny >> 1);
                if (b_st < b_stk_dist) {
                    b_stk_dist = b_st;
                    b_stk_idx = b_j;
                    b_stk_x = b_t1;
                    b_stk_y = b_t2;
                }
            }
        }
    }

    if (b_ammo == 0 && b_stk_idx != 255) {
        b_best_idx = b_stk_idx;
        b_tx = b_stk_x;
        b_ty = b_stk_y;
        b_tgt[b_i] = 255;
    } else {
        /* Scan all other alive players (human or CPU) in rotated order so P1 has no tie bias.
         * Prefers closest vulnerable opponent, with opportunistic LOS bonus & mild anti-thrash hysteresis. */
        b_cur_tgt = b_tgt[b_i];
        b_j = b_i;
        for (b_st = 0; b_st < 3; b_st++) {
            b_j = (unsigned char)((b_j + 1) & 3);
            if (!p_alive[b_j]) continue;
            if (b_teams && !((b_j ^ b_i) & 1)) continue;
            b_t1 = p_px[b_j]; b_t1 += (PLR_W >> 1);
            b_t2 = p_py[b_j]; b_t2 += (PLR_H >> 1);
            b_nx = (b_t1 > b_cx) ? (b_t1 - b_cx) : (b_cx - b_t1);
            b_ny = (b_t2 > b_cy) ? (b_t2 - b_cy) : (b_cy - b_t2);
            b_d = (b_nx >> 1) + (b_ny >> 1);
            if (p_cloak[b_j]) {
                if (b_d < 190) b_d += 64; else b_d = 254;
            } else if (p_invuln[b_j]) {
                if (b_d < 222) b_d += 32; else b_d = 254;
            } else if (b_ammo > 0 && (b_ny <= 12 || b_nx <= 12)) {
                if (b_d > 16) b_d -= 16; else b_d = 0;
            }
            if (b_j == b_cur_tgt && b_d > 6) {
                b_d -= 6;
            }
            if (b_d < b_best_dist) {
                b_best_dist = b_d;
                b_best_idx = b_j;
                b_tx = b_t1;
                b_ty = b_t2;
            }
        }
        b_tgt[b_i] = b_best_idx;
    }

    if (b_best_idx == 255) {
        pad_cur[b_i] = 0;
        return;
    }

    if (b_tx < b_cx) { b_nx = 1; b_adx = b_cx - b_tx; }
    else             { b_nx = 0; b_adx = b_tx - b_cx; }
    if (b_ty < b_cy) { b_ny = 1; b_ady = b_cy - b_ty; }
    else             { b_ny = 0; b_ady = b_ty - b_cy; }

    /* Horizontal pursuit scaled by aggro level */
    if (b_diff == BOT_EASY && (frame_cnt & 12) == 12 && b_gnd) {
        /* Easy bots hesitate periodically */
    } else if (b_ammo > 0 && b_ady < 16 && b_adx < bd_so) {
        /* Hold ground at preferred standoff range */
    } else if (b_adx < 20 && b_ady > 16 && b_gnd) {
        b_pad |= (((frame_cnt >> 4) + b_i) & 1) ? PAD_RIGHT : PAD_LEFT;
    } else if (b_adx > 4) {
        b_pad |= b_nx ? PAD_LEFT : PAD_RIGHT;
    }

    /* Jump if target is higher, headstomp chance, wall ahead, or spike ahead */
    b_t1 = (b_ny && b_ady > bd_jdy) ? 1 : 0;
    if (!b_t1 && b_diff != BOT_EASY && b_adx < 32 && (b_ny || b_ady <= 8)) {
        if (b_diff == BOT_HARD || b_ammo == 0) b_t1 = 1;
    }
    if (b_t1 && (b_gnd || b_wall || (b_diff == BOT_HARD && p_wings[b_i] && p_airjump[b_i]))) {
        b_pad |= PAD_A;
    } else if (b_wall && (((frame_cnt >> 2) + b_i) & bd_wjm) == 0) {
        b_pad |= PAD_A;
    } else {
        b_t1 = b_px;
        if (b_nx) b_t1 -= 6; else b_t1 += (PLR_W + 6);
        b_t2 = b_py; b_t2 += (PLR_H + 4);
        if (FAST_COL(b_t1, b_t2) == COL_SPIKE) {
            b_pad |= PAD_A;
        } else if (b_gnd) {
            b_t2 = b_py; b_t2 += 6;
            if (FAST_COL(b_t1, b_t2) >= COL_SOLID) b_pad |= PAD_A;
        }
    }

    /* Drop through one-way bridge if target is below */
    if (!b_ny && b_ady > 20 && b_gnd) {
        b_t2 = b_py; b_t2 += (PLR_H + 2);
        if (FAST_COL(b_cx, b_t2) == COL_ONEWAY) {
            b_pad |= PAD_DOWN | PAD_A;
        }
    }

    /* Aim & Shoot along 8 directions (aggro scales cadence, tolerance, range) */
    DEC_U8(p_aitmr, b_i);
    if (b_ammo > 0 && p_aitmr[b_i] == 0) {
        b_t1 = 0;
        b_t2 = 0;

        if (b_ady <= bd_ht && b_adx < bd_hr) {
            b_t1 = 1;
            b_t2 = b_nx ? PAD_LEFT : PAD_RIGHT;
        } else if (b_adx <= bd_vt && b_ady < bd_vr) {
            b_t1 = 1;
            b_t2 = b_ny ? PAD_UP : PAD_DOWN;
        } else {
            b_d = (b_adx > b_ady) ? (b_adx - b_ady) : (b_ady - b_adx);
            if (b_d <= bd_dt && b_adx < bd_dr) {
                b_t1 = 1;
                b_t2 = (b_nx ? PAD_LEFT : PAD_RIGHT) | (b_ny ? PAD_UP : PAD_DOWN);
            }
        }

        if (b_t1) {
            b_pad = b_t2 | PAD_B;
            b_d = (unsigned char)(bd_sb + (rand8() & bd_sm));
            p_aitmr[b_i] = b_d;
        }
    }

    if (!b_gnd && (signed char)p_vy[b_i] < -16 && (p_aipad[b_i] & PAD_A)) {
        b_pad |= PAD_A;
    }

    p_aipad[b_i] = b_pad;
    pad_cur[b_i] = b_pad;
}

void bot_update_all_b6(void) {
    unsigned char slot = frame_cnt & 3;
    b_teams = (game_mode == MODE_TEAMS) ? 1 : 0;
    for (b_i = 0; b_i < MAX_PLAYERS; b_i++) {
        if (p_active[b_i] == SLOT_CPU) {
            if (b_i == slot) {
                bot_step_player();
                pad_trig[b_i] = (unsigned char)((pad_cur[b_i] ^ pad_prev[b_i]) & pad_cur[b_i]);
            } else {
                pad_cur[b_i] = p_aipad[b_i];
                pad_trig[b_i] = 0;
            }
        }
    }
}

/* ============================================================================
 * BANK6: Running Ninja basic enemy AI (EN_NINJA = 4)
 *   - Sleeps at spawn (en_vy==0) until entering screen.
 *   - Sprints towards the player (1.5 px/frame at 30Hz), following terrain/slopes
 *     and throwing a horizontal shuriken every ~32 frames with 3-stage animation.
 *   - Exits off-screen left (or right), pauses briefly, then loops back from behind
 *     until the player kills it (1 arrow or headstomp).
 * ============================================================================ */
/* Fast zero-bank-switch flat-map collision for BANK6 (precomputed tile row/col). */
static unsigned char ninja_tile_col_b6(unsigned char r, unsigned char c) {
    if (r >= adv.rows) return COL_EMPTY;
    if (c >= adv.cols) return COL_SOLID;
    return adv_tile_col_fast(arena_map[((unsigned int)r << 8) | c]);
}

void adv_step_ninjas_b6(void) {
    unsigned char i, t, k, n, tall, r, c, ca;
    unsigned int ex, ey, cam0, max_x, pxr, py0, pyb;
    signed char st;

    /* Fast exit if no EN_NINJA is alive in this stage (~55 cycles!) */
    n = 0;
    for (i = 0; i < MAX_ADV_ENEMIES; i++) {
        if (adv.en_type[i] == EN_NINJA) { n = 1; break; }
    }
    if (!n) return;

    cam0 = adv.cam_x;
    max_x = ((unsigned int)adv.cols << 3) - 16;
    tall = (adv.rows > 26);
    pxr = adv.px + PLR_W;
    py0 = adv.py;
    pyb = py0 + PLR_H;

    for (; i < MAX_ADV_ENEMIES; i++) {
        if (adv.en_type[i] != EN_NINJA) continue;
        ex = adv.en_x[i];
        ey = adv.en_y[i];
        st = adv.en_vy[i];

        /* State 0: sleeping at spawn until visible on screen */
        if (st == 0) {
            if ((unsigned int)(ex + 8 - cam0) >= 264) continue;
            if (tall && (ey < adv.cam_y || ey + 16 >= adv.cam_y + 248)) continue;
            adv.en_vy[i] = 1;
            adv.en_vx[i] = (adv.px < ex) ? -1 : 1;
            adv.en_tmr[i] = 18;
            if (adv.en_maxx[i] == 0) adv.en_maxx[i] = ey;
            continue;
        }

        /* State >= 2: exited off-screen — brief cooldown, then come back from behind! */
        if (st >= 2) {
            st--;
            adv.en_vy[i] = st;
            if (st >= 2) continue;
            if (adv.en_vx[i] > 0) {
                ex = (cam0 >= 6) ? (cam0 - 6) : 2;
            } else {
                ex = cam0 + 252;
                if (ex > max_x) ex = max_x;
            }
            ey = (py0 >= ARENA_Y_TOP) ? py0 : ARENA_Y_TOP;
            c = (unsigned char)((ex + 6) >> 3);
            for (k = 0; k < 8; k++) {
                t = tall ? bank_adv_col(ex + 6, ey + 9, 1)
                         : ninja_tile_col_b6((unsigned char)((ey + 9 - ARENA_Y_TOP) >> 3), c);
                if (t >= COL_ONEWAY) {
                    ey = (unsigned int)(((ey + 9 - ARENA_Y_TOP) & (unsigned int)~7) + ARENA_Y_TOP - 8);
                    break;
                }
                ey += 8;
            }
            if (k == 8) ey = adv.en_maxx[i] ? adv.en_maxx[i] : py0;
            adv.en_x[i] = ex;
            adv.en_y[i] = ey;
            adv.en_tmr[i] = 22;
            continue;
        }

        /* State 1: actively sprinting & throwing shurikens */
        if (adv.en_vx[i] < 0) {
            if (ex <= 6 || ex + 10 <= cam0) {
                adv.en_vx[i] = 1;
                adv.en_vy[i] = 15;
                adv.en_x[i] = (cam0 >= 28) ? (cam0 - 28) : 0;
                continue;
            }
            ex -= 3;
        } else {
            if (ex >= cam0 + 258 || ex >= max_x) {
                adv.en_vx[i] = -1;
                adv.en_vy[i] = 15;
                adv.en_x[i] = cam0 + 272;
                continue;
            }
            ex += 3;
        }

        /* Fast terrain following: 1-tile step-up, ledge drop, vault over pits */
        if (!tall) {
            c = (unsigned char)((ex + 6) >> 3);
            ca = (unsigned char)((ex + ((adv.en_vx[i] > 0) ? 10 : 2)) >> 3);
            r = (ey >= ARENA_Y_TOP) ? (unsigned char)((ey - ARENA_Y_TOP) >> 3) : 0;
            if (ninja_tile_col_b6(r, ca) >= COL_SOLID && r > 0 && ninja_tile_col_b6((unsigned char)(r - 1), ca) < COL_SOLID) {
                ey -= 8;
            } else if (ninja_tile_col_b6((unsigned char)(r + 1), c) < COL_ONEWAY) {
                if (ninja_tile_col_b6((unsigned char)(r + 2), c) >= COL_ONEWAY ||
                    ninja_tile_col_b6((unsigned char)(r + 3), c) >= COL_ONEWAY) {
                    ey += 4;
                }
            } else if (((ey + 7 - ARENA_Y_TOP) & 7) < 4 && ninja_tile_col_b6(r, c) >= COL_SOLID && ey >= ARENA_Y_TOP + 2) {
                ey -= 2;
            }
        } else {
            if (bank_adv_col(ex + ((adv.en_vx[i] > 0) ? 10 : 2), ey + 4, 1) >= COL_SOLID &&
                ey >= ARENA_Y_TOP + 8 &&
                bank_adv_col(ex + ((adv.en_vx[i] > 0) ? 10 : 2), ey - 4, 1) < COL_SOLID) {
                ey -= 8;
            } else if (bank_adv_col(ex + 6, ey + 9, 1) < COL_ONEWAY &&
                       bank_adv_col(ex + 6, ey + 21, 1) >= COL_ONEWAY) {
                ey += 4;
            }
        }

        adv.en_x[i] = ex;
        adv.en_y[i] = ey;

        /* Shuriken throw rhythm while running (~32 frames between throws -> 3-4 per pass).
           Defer firing by 1 tick if a bomb burst or column-stream is active on this frame. */
        t = adv.en_tmr[i];
        if (t >= 2) t -= 2;
        else t = 0;
        if (t == 10) {
            if (shake_tmr || adv.crack_q_cnt || (unsigned char)(cam0 >> 3) != adv.last_cam_col) {
                t = 12;
            } else if ((unsigned int)(ex - cam0) < 244) {
                n = 0;
                for (k = 0; k < MAX_ARROWS; k++) {
                    if (a_state[k] == ARROW_FLYING && a_owner[k] != 0) n++;
                }
                if (n < 4) {
                    bank_fire_arrow(5,
                        (adv.en_vx[i] < 0) ? ((ex >= 2) ? (ex - 2) : 0) : (ex + 10),
                        ey + 1,
                        (adv.en_vx[i] < 0) ? DIR_W : DIR_E,
                        ARR_BOLT);
                    bank_sfx(SFX_SHOOT);
                }
            }
        }
        if (t == 0) t = 32;
        adv.en_tmr[i] = t;

        /* Player headstomp or hurt check */
        if (p_alive[0] &&
            (unsigned int)(pxr - ex) <= (PLR_W + 9) &&
            pyb >= ey && py0 <= ey + 9) {
            if (p_vy[0] > 8 && pyb <= ey + 6) {
                p_vy[0] = -46;
                adv.en_type[i] = EN_NONE;
                if ((unsigned int)(ex - cam0) < 248) {
                    zp_sx = (unsigned char)(ex - cam0);
                    zp_sy = (unsigned char)(ey - adv.cam_y);
                    zp_st = SPR_PUFF_L;
                    zp_sa = 2;
                    fast_particle();
                }
                bank_sfx(SFX_BREAK);
            } else {
                bank_hurt_player(0);
            }
        }
    }
}
