#include "game.h"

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
