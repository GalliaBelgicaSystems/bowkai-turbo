#include "game.h"

static unsigned char b_i, b_j, b_pad, b_best_idx, b_best_dist;
static unsigned char b_stk_idx, b_stk_dist, b_stk_x, b_stk_y;
static unsigned char b_tx, b_ty, b_adx, b_ady, b_nx, b_ny;
static unsigned char b_cx, b_cy, b_px, b_py, b_ammo, b_gnd, b_wall;
static unsigned char b_t1, b_t2, b_d, b_st;

static void bot_step_player(void) {
    if (!p_alive[b_i]) {
        pad_cur[b_i] = 0;
        return;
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

    /* 1. Single pass over arrows: catch danger OR find nearest stuck arrow */
    if (b_ammo == 0 || ((frame_cnt >> 2) & 1)) {
        for (b_j = 0; b_j < MAX_ARROWS; b_j++) {
            b_st = a_state[b_j];
            if (b_st == ARROW_FREE) continue;
            if (b_st == ARROW_FLYING) {
                if (a_owner[b_j] != b_i || a_grace[b_j] == 0) {
                    b_t1 = (unsigned char)(a_px[b_j] - b_cx + 12);
                    b_t2 = (unsigned char)(a_py[b_j] - b_cy + 12);
                    if (b_t1 < 25 && b_t2 < 25) {
                        b_pad = (((frame_cnt >> 2) + b_i) & 1) ? PAD_B : PAD_A;
                        p_aipad[b_i] = b_pad;
                        pad_cur[b_i] = b_pad;
                        return;
                    }
                }
            } else if (b_ammo == 0 && !(frame_cnt & 128)) {
                b_t1 = a_px[b_j];
                b_t2 = a_py[b_j];
                b_nx = (b_t1 > b_cx) ? (b_t1 - b_cx) : (b_cx - b_t1);
                b_ny = (b_t2 > b_cy) ? (b_t2 - b_cy) : (b_cy - b_t2);
                b_d = (b_nx >> 1) + (b_ny >> 1);
                if (b_d < b_stk_dist) {
                    b_stk_dist = b_d;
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
    } else {
        for (b_j = 0; b_j < MAX_PLAYERS; b_j++) {
            if (b_j != b_i && p_alive[b_j]) {
                b_t1 = p_px[b_j] + (PLR_W >> 1);
                b_t2 = p_py[b_j] + (PLR_H >> 1);
                b_nx = (b_t1 > b_cx) ? (b_t1 - b_cx) : (b_cx - b_t1);
                b_ny = (b_t2 > b_cy) ? (b_t2 - b_cy) : (b_cy - b_t2);
                b_d = (b_nx >> 1) + (b_ny >> 1);
                if (b_d < b_best_dist) {
                    b_best_dist = b_d;
                    b_best_idx = b_j;
                    b_tx = b_t1;
                    b_ty = b_t2;
                }
            }
        }
    }

    if (b_best_idx == 255) {
        pad_cur[b_i] = 0;
        return;
    }

    b_nx = (b_tx < b_cx);
    b_adx = b_nx ? (b_cx - b_tx) : (b_tx - b_cx);
    b_ny = (b_ty < b_cy);
    b_ady = b_ny ? (b_cy - b_ty) : (b_ty - b_cy);

    if (b_ammo > 0 && b_adx < 24 && b_ady < 16) {
        /* Hold ground at close range */
    } else if (b_adx < 20 && b_ady > 16 && b_gnd) {
        b_pad |= (((frame_cnt >> 4) + b_i) & 1) ? PAD_RIGHT : PAD_LEFT;
    } else if (b_adx > 4) {
        b_pad |= b_nx ? PAD_LEFT : PAD_RIGHT;
    }

    /* Jump if target is higher, headstomp chance, wall ahead, or spike ahead */
    if (((b_ny && b_ady > 12) || (b_ammo == 0 && b_adx < 32 && (!b_ny ? (b_ady <= 8) : 1))) && (b_gnd || b_wall)) {
        b_pad |= PAD_A;
    } else if (b_wall && (((frame_cnt >> 2) + b_i) & 3) == 0) {
        b_pad |= PAD_A;
    } else {
        b_t1 = b_nx ? (b_px - 6) : (b_px + PLR_W + 6);
        if (FAST_COL(b_t1, b_py + PLR_H + 4) == COL_SPIKE ||
            (FAST_COL(b_t1, b_py + 6) == COL_SOLID && b_gnd)) {
            b_pad |= PAD_A;
        }
    }

    /* Drop through one-way bridge if target is below */
    if (!b_ny && b_ady > 20 && b_gnd && FAST_COL(b_cx, b_py + PLR_H + 2) == COL_ONEWAY) {
        b_pad |= PAD_DOWN | PAD_A;
    }

    /* Aim & Shoot along 8 directions */
    DEC_U8(p_aitmr, b_i);
    if (b_ammo > 0 && p_aitmr[b_i] == 0) {
        b_t1 = 0;
        b_t2 = 0;

        if (b_ady <= 12 && b_adx < 190) {
            b_t1 = 1;
            b_t2 = b_nx ? PAD_LEFT : PAD_RIGHT;
        } else if (b_adx <= 12 && b_ady < 140) {
            b_t1 = 1;
            b_t2 = b_ny ? PAD_UP : PAD_DOWN;
        } else {
            b_d = (b_adx > b_ady) ? (b_adx - b_ady) : (b_ady - b_adx);
            if (b_d <= 14 && b_adx < 130) {
                b_t1 = 1;
                b_t2 = (b_nx ? PAD_LEFT : PAD_RIGHT) | (b_ny ? PAD_UP : PAD_DOWN);
            }
        }

        if (b_t1) {
            b_pad = b_t2 | PAD_B;
            p_aitmr[b_i] = 5 + (rand8() & 3);
        }
    }

    if (!b_gnd && (signed char)p_vy[b_i] < -16 && (p_aipad[b_i] & PAD_A)) {
        b_pad |= PAD_A;
    }

    p_aipad[b_i] = b_pad;
    pad_cur[b_i] = b_pad;
}

void bot_update_all_b1(void) {
    unsigned char slot = frame_cnt & 3;
    for (b_i = 0; b_i < MAX_PLAYERS; b_i++) {
        if (p_active[b_i] == SLOT_CPU) {
            if (b_i == slot) {
                bot_step_player();
            } else {
                pad_cur[b_i] = p_aipad[b_i];
            }
        }
    }
}
