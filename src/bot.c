#include "game.h"
#include "sfx.h"

#define b_j zp_i
#pragma bss-name (push, "ZEROPAGE")
static unsigned char b_i, b_pad, b_best_idx, b_best_dist;
static unsigned char b_stk_idx, b_stk_dist, b_stk_x, b_stk_y;
static unsigned char b_tx, b_ty, b_adx, b_ady, b_nx, b_ny;
static unsigned char b_cx, b_cy, b_px, b_py, b_ammo, b_gnd, b_wall;
static unsigned char b_t1, b_t2, b_d, b_st, b_diff, b_chk_fly, b_chk_stk, b_cur_tgt, b_teams;
#pragma bss-name (pop)
static unsigned char b_tgt[MAX_PLAYERS] = { 255, 255, 255, 255 };

/* Cached per-difficulty parameters (avoid 16-bit cc65 table-compare overhead) */
static unsigned char bd_loaded = 255;
#pragma bss-name (push, "ZEROPAGE")
static unsigned char bd_r, bd_lim, bd_so, bd_jdy, bd_wjm;
static unsigned char bd_sb, bd_sm, bd_ht, bd_hr, bd_vt, bd_vr, bd_dt, bd_dr;
#pragma bss-name (pop)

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
                b_st = (unsigned char)(b_nx >> 1);
                b_st += (unsigned char)(b_ny >> 1);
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
            b_d = (unsigned char)(b_nx >> 1);
            b_d += (unsigned char)(b_ny >> 1);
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

/* Defensive, Arrow-Dodging, Hit-and-Run Tamamo-no-Mae AI (BANK6, 1500+B free, 0 BSS!).
   Output zp_tmp bitmask: 1=Kitsunebi, 2=step platformer, 4=whip hitbox, 8=whip SFX, 16=collect Prism refill. */
static void adv_tamamo_ai_b6(void) {
    zp_sa = 0;
    zp_px = (unsigned char)(adv.boss_x - adv.boss_cam_x);
    zp_py = (unsigned char)(adv.boss_y - adv.boss_cam_y);
    zp_sx = p_px[0];
    zp_st = (unsigned char)(zp_px + 18);
    zp_sy = (zp_sx > zp_st) ? (unsigned char)(zp_sx - zp_st) : (unsigned char)(zp_st - zp_sx);
    zp_subx = (zp_px <= 24);
    zp_suby = (zp_px >= 184);

    /* 1. Bottom-left Prism Arrow refill pickup touch check */
    if (adv.en_type[9] == 0x55 && p_alive[0]) {
        zp_st = (unsigned char)(adv.boss_floor_y - adv.boss_cam_y - 16);
        if (zp_sx >= 8 && zp_sx <= 40 && p_py[0] >= (unsigned char)(zp_st - 16) && p_py[0] <= (unsigned char)(zp_st + 16)) {
            zp_sa |= 16;
        }
    }

    /* 2. Agile Arrow Dodge: leap over direct/unbounced shots! Slope-bounced Prism Arrows (bounce < 3) hit! */
    if (adv.boss_gnd && (adv.boss_phase == 0 || adv.boss_phase == 3)) {
        zp_sx = (unsigned char)(zp_px + 24);
        for (zp_i = 0; zp_i < MAX_ARROWS; zp_i++) {
            if (a_state[zp_i] == ARROW_FLYING && a_owner[zp_i] == 0) {
                if (a_kind[zp_i] == ARR_LASER && a_bounce[zp_i] < 3) continue;
                zp_st = a_px[zp_i];
                if ((a_vx[zp_i] > 0 && zp_st < zp_sx && (unsigned char)(zp_sx - zp_st) < 72) ||
                    (a_vx[zp_i] < 0 && zp_st > zp_sx && (unsigned char)(zp_st - zp_sx) < 72)) {
                    zp_st = a_py[zp_i];
                    if (zp_st >= zp_py && zp_st <= (unsigned char)(zp_py + 56)) {
                        adv.boss_vy = -6;
                        adv.boss_gnd = 0;
                        adv.boss_vx = adv.boss_dir ? (zp_suby ? -3 : 2) : (zp_subx ? 3 : -2);
                        break;
                    }
                }
            }
        }
    }

    /* 3. Defensive Hit-and-Run State Machine:
       0=Keep Distance, 3=Lunge Forward, 2=Tail Whip, 1=Jump Back,
       4=Vault-Escape LEFT across platforms, 5=Vault-Escape RIGHT across platforms */
    if (adv.boss_phase == 4) {
        /* Committed cross-arena escape LEFT across upper platforms! */
        adv.boss_dir = 1;
        adv.boss_vx = -3;
        if (adv.boss_gnd && zp_px > 48) {
            adv.boss_vy = -7;
            adv.boss_gnd = 0;
        }
        zp_sa |= 2;
        if (adv.boss_tmr > 0) adv.boss_tmr--;
        if ((zp_px <= 44 && adv.boss_gnd) || adv.boss_tmr == 0) {
            adv.boss_phase = 0;
            adv.boss_tmr = 44;
        }
    } else if (adv.boss_phase == 5) {
        /* Committed cross-arena escape RIGHT across upper platforms! */
        adv.boss_dir = 0;
        adv.boss_vx = 3;
        if (adv.boss_gnd && zp_px < 164) {
            adv.boss_vy = -7;
            adv.boss_gnd = 0;
        }
        zp_sa |= 2;
        if (adv.boss_tmr > 0) adv.boss_tmr--;
        if ((zp_px >= 164 && adv.boss_gnd) || adv.boss_tmr == 0) {
            adv.boss_phase = 0;
            adv.boss_tmr = 44;
        }
    } else if (adv.boss_phase == 0) {
        if (zp_sy < 108) {
            if (adv.boss_dir && zp_px >= 164) {
                /* Cornered on right: vault onto platforms and bound all the way to the left! */
                adv.boss_phase = 4;
                adv.boss_tmr = 72;
                adv.boss_dir = 1;
                adv.boss_vx = -3;
                if (adv.boss_gnd) { adv.boss_vy = -7; adv.boss_gnd = 0; }
            } else if (!adv.boss_dir && zp_px <= 44) {
                /* Cornered on left: vault onto platforms and bound all the way to the right! */
                adv.boss_phase = 5;
                adv.boss_tmr = 72;
                adv.boss_dir = 0;
                adv.boss_vx = 3;
                if (adv.boss_gnd) { adv.boss_vy = -7; adv.boss_gnd = 0; }
            } else {
                adv.boss_vx = adv.boss_dir ? 2 : -2;
            }
        } else {
            adv.boss_vx = (zp_sy > 148) ? (adv.boss_dir ? -1 : 1) : 0;
        }
        zp_sa |= 2;
        if (adv.boss_phase == 0) {
            if (adv.boss_tmr > 0) {
                adv.boss_tmr--;
            } else if (((frame_cnt >> 2) ^ adv.boss_hp) & 1) {
                adv.boss_phase = 3;
                adv.boss_tmr = 46;
            } else {
                zp_sa |= 1;
                adv.boss_tmr = 52;
            }
        }
    } else if (adv.boss_phase == 3) {
        adv.boss_vx = adv.boss_dir ? -3 : 3;
        zp_sa |= 2;
        if (adv.boss_gnd && zp_sy < 56) {
            adv.boss_phase = 2;
            adv.boss_vx = 0;
            adv.boss_tmr = 30;
        } else if (adv.boss_tmr > 0) {
            adv.boss_tmr--;
        } else {
            adv.boss_phase = 1;
            if (adv.boss_gnd) { adv.boss_vy = -6; adv.boss_gnd = 0; }
            adv.boss_vx = adv.boss_dir ? (zp_suby ? -3 : 3) : (zp_subx ? 3 : -3);
            adv.boss_tmr = 26;
        }
    } else if (adv.boss_phase == 2) {
        adv.boss_vx = 0;
        if (adv.boss_tmr == 12) zp_sa |= 8;
        if (adv.boss_tmr <= 12 && adv.boss_tmr >= 3) zp_sa |= 4;
        if (adv.boss_tmr > 0) {
            adv.boss_tmr--;
        } else if (adv.boss_dir && zp_px >= 156) {
            adv.boss_phase = 4;
            adv.boss_tmr = 72;
            adv.boss_vy = -7;
            adv.boss_gnd = 0;
            adv.boss_vx = -3;
        } else if (!adv.boss_dir && zp_px <= 52) {
            adv.boss_phase = 5;
            adv.boss_tmr = 72;
            adv.boss_vy = -7;
            adv.boss_gnd = 0;
            adv.boss_vx = 3;
        } else {
            adv.boss_phase = 1;
            adv.boss_vy = -6;
            adv.boss_gnd = 0;
            adv.boss_vx = adv.boss_dir ? 3 : -3;
            adv.boss_tmr = 26;
        }
    } else {
        zp_sa |= 2;
        if (adv.boss_tmr == 14) zp_sa |= 1;
        if (adv.boss_tmr > 0) adv.boss_tmr--;
        if (adv.boss_gnd && adv.boss_tmr == 0) {
            adv.boss_phase = 0;
            adv.boss_tmr = 54;
        }
    }
    zp_tmp = zp_sa;
}

void bot_update_all_b6(void) {
    unsigned char slot = frame_cnt & 3;
    if (game_mode == MODE_ADVENTURE) { adv_tamamo_ai_b6(); return; }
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
/* Fast zero-bank-switch WRAM arena_map ($6000) tile & slope helpers for BANK6 Running Ninja.
   On flat maps (!n_tall), 26-entry row pointer LUT avoids 16-bit shift & JSR overhead in cc65. */
static const unsigned char * const n_flat_rows[26] = {
    arena_map + 0x0000U, arena_map + 0x0100U, arena_map + 0x0200U, arena_map + 0x0300U,
    arena_map + 0x0400U, arena_map + 0x0500U, arena_map + 0x0600U, arena_map + 0x0700U,
    arena_map + 0x0800U, arena_map + 0x0900U, arena_map + 0x0A00U, arena_map + 0x0B00U,
    arena_map + 0x0C00U, arena_map + 0x0D00U, arena_map + 0x0E00U, arena_map + 0x0F00U,
    arena_map + 0x1000U, arena_map + 0x1100U, arena_map + 0x1200U, arena_map + 0x1300U,
    arena_map + 0x1400U, arena_map + 0x1500U, arena_map + 0x1600U, arena_map + 0x1700U,
    arena_map + 0x1800U, arena_map + 0x1900U
};
extern unsigned char __fastcall__ fast_n_tile_b6(unsigned char r);
extern unsigned char __fastcall__ fast_ninja_step_b6(unsigned char slot);
static unsigned char n_rows, n_cols, n_tall, n_c;
static unsigned char n_rr;

static unsigned char __fastcall__ n_col_rc_b6(unsigned char r) {
    if (r >= n_rows) return COL_EMPTY;
    if (n_c >= n_cols) return COL_SOLID;
    if (!n_tall) return adv_tile_col_fast(n_flat_rows[r][n_c]);
    zp_px = n_c;
    return adv_tile_col_fast(fast_n_tile_b6(r));
}

/* Intelligent player-evading web-kiting steering for Boss #3 (Tsuchigumo) in PRG6.
   Picks a safe vantage perch on the opposite web quadrant from the player, arcs
   above/below the player if they block the direct path, sprints away when approached,
   and fires immediately (boss_tmr = 0) once safely perched in shooting position. */
static signed char __fastcall__ tsuchi_dir_b6(unsigned char tgt) {
    if (n_c < tgt) return ((unsigned char)(tgt - n_c) > 3) ? 1 : 0;
    return ((unsigned char)(n_c - tgt) > 3) ? -1 : 0;
}

static void adv_steer_tsuchi_b6(void) {
    unsigned char bx, by, tx, ty, dx, dy;
    if (!adv.boss_active || adv.boss_phase) return;
    bx = (unsigned char)(adv.boss_x - adv.boss_cam_x);
    by = (unsigned char)(adv.boss_y - adv.cam_y);
    tx = (p_px[0] < 120) ? 136 : 36;
    if (adv.boss_drop & 1) tx += 32;
    ty = (p_py[0] > 116) ? 54 : 100;
    if (adv.boss_drop & 2) ty += 26;
    dx = (unsigned char)(bx + 96 - p_px[0]);
    dy = (unsigned char)(by + 84 - p_py[0]);
    if (dx < 152 && dy < 128) {
        adv.boss_dir = 1;
        if (dy >= 20 && dy < 108) ty = (p_py[0] > 108) ? 50 : 128;
    } else {
        adv.boss_dir = 0;
    }
    n_c = bx; adv.boss_vx = tsuchi_dir_b6(tx);
    n_c = by; adv.boss_vy = tsuchi_dir_b6(ty);
    if (!adv.boss_vx && !adv.boss_vy && !adv.boss_dir) adv.boss_tmr = 0;
}

void adv_step_ninjas_b6(void) {
    unsigned char i, k, n, n_ord, r, ev, sl_r, t2;
    unsigned int ex, ey, wx_lead, cam0, max_x, py0;
    signed char st, vx;

    if (adv.boss_lock) {
        adv_steer_tsuchi_b6();
        return;
    }

    /* Fast exit & strict 1-active-ninja-per-frame cap (~400 cycles via ASM fast_ninja_step_b6!).
       Wake sleeping ninjas cheaply every 4th frame; round-robin active ninjas at 1/frame (30Hz for 1-2). */
    cam0 = adv.cam_x;
    n_tall = (adv.rows > 26);

    /* Blue Ice Oni miniboss (EN_ONI = 7): BOSS_ONI-style AI in BANK14 (2.9KB free, zero FIXED cost). */
    zp_sa = 0x3C;
    bank_adv_geysers_b14();
    zp_sa = 0;

    if ((frame_cnt & 7) == 0) {
        for (i = 0; i < MAX_ADV_ENEMIES; i++) {
            if (adv.en_type[i] == EN_NINJA && adv.en_vy[i] == 0) {
                ex = adv.en_x[i];
                if ((unsigned int)(ex + 8 - cam0) < 264) {
                    ey = adv.en_y[i];
                    if (!n_tall || (ey >= adv.cam_y && ey + 16 < adv.cam_y + 248)) {
                        adv.en_vy[i] = 1;
                        adv.en_vx[i] = (adv.px < ex) ? -1 : 1;
                        adv.en_tmr[i] = 18;
                        adv.en_minx[i] = 0x0100;
                        if (adv.en_maxx[i] == 0) adv.en_maxx[i] = ey;
                    }
                }
            }
        }
        return;
    }

    /* Pick at most ONE active ninja to step this frame (1 active -> 30Hz; 2+ -> 1/frame round-robin). */
    n = 0;
    n_ord = 255;
    for (k = 0; k < MAX_ADV_ENEMIES; k++) {
        i = (unsigned char)(n_rr + k);
        if (i >= MAX_ADV_ENEMIES) i = (unsigned char)(i - MAX_ADV_ENEMIES);
        if (adv.en_type[i] == EN_NINJA && adv.en_vy[i] != 0) {
            if (n_ord == 255) n_ord = i;
            n++;
        }
    }
    if (n == 0) return;
    if (n == 1 && (frame_cnt & 1)) return;
    i = n_ord;
    n_rr = (unsigned char)(i + 1);
    if (n_rr >= MAX_ADV_ENEMIES) n_rr = 0;

    st = adv.en_vy[i];
    /* State >= 2: exited off-screen — brief cooldown, then come back from behind! */
    if (st >= 2) {
        st--;
        adv.en_vy[i] = st;
        if (st >= 2) return;
        n_rows = adv.rows;
        n_cols = adv.cols;
        max_x = ((unsigned int)n_cols << 3) - 16;
        py0 = adv.py;
        if (adv.en_vx[i] > 0) {
            ex = (cam0 >= 6) ? (cam0 - 6) : 2;
        } else {
            ex = cam0 + 252;
            if (ex > max_x) ex = max_x;
        }
        ey = (py0 >= ARENA_Y_TOP) ? py0 : ARENA_Y_TOP;
        n_c = (unsigned char)((ex + 6) >> 3);
        r = (unsigned char)((ey + 9 - ARENA_Y_TOP) >> 3);
        for (k = 0; k < 8; k++) {
            if (n_col_rc_b6(r) >= COL_ONEWAY) {
                ey = ((unsigned int)r << 3) + (ARENA_Y_TOP - 8);
                break;
            }
            r++;
        }
        if (k == 8) ey = adv.en_maxx[i] ? adv.en_maxx[i] : py0;
        adv.en_x[i] = ex;
        adv.en_y[i] = ey;
        adv.en_minx[i] = 0x0100;
        adv.en_tmr[i] = 22;
        return;
    }

    /* State 1: blazing-fast ASM physics + timer + collision (~400 cycles)! */
    ev = fast_ninja_step_b6(i);
    if (!ev) return;

    ex = adv.en_x[i];
    ey = adv.en_y[i];
    vx = adv.en_vx[i];

    if (ev & 1) {
        if (shake_tmr || adv.crack_q_cnt || (unsigned char)(cam0 >> 3) != adv.last_cam_col) {
            adv.en_tmr[i] = 12;
        } else if ((unsigned int)(ex - cam0) < 244 && (!n_tall || (unsigned int)(ey - adv.cam_y) < 232)) {
            n = 0;
            sl_r = 255;
            for (k = 0; k < MAX_ARROWS; k++) {
                t2 = a_state[k];
                if (t2 == ARROW_FREE) {
                    if (sl_r == 255) sl_r = k;
                } else if (t2 == ARROW_FLYING && a_owner[k] != 0) {
                    n++;
                }
            }
            if (n < 2 && sl_r != 255) {
                if (vx < 0) { wx_lead = (ex >= 2) ? (ex - 2) : 0; k = DIR_W; st = -48; }
                else        { wx_lead = ex + 10;                  k = DIR_E; st =  48; }
                a_state[sl_r] = ARROW_FLYING;
                adv_ax[sl_r] = wx_lead;
                adv_ay[sl_r] = ey + 1;
                a_px[sl_r] = (unsigned char)(wx_lead - cam0);
                a_py[sl_r] = (unsigned char)(ey + 1 - adv.cam_y);
                a_subx[sl_r] = 0;
                a_suby[sl_r] = 0;
                a_vx[sl_r] = st;
                a_vy[sl_r] = 0;
                a_owner[sl_r] = 5;
                a_grace[sl_r] = ARROW_GRACE;
                a_dir[sl_r] = k;
                a_age[sl_r] = 0;
                a_kind[sl_r] = ARR_BOLT;
                a_bounce[sl_r] = 0;
            }
        }
    } else if (ev & 2) {
        bank_sfx(SFX_SHOOT);
    }

    if (ev & 4) {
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
    } else if (ev & 8) {
        bank_hurt_player(0);
    }
}

/* ==========================================================================
   Title Screen Animated 3-Variant Lightning Engine (BANK6; art draw in BANK12)
   Uses WRAM $6000..$6007 (idle on title) + ZP temps -> 0 BSS bytes!
   ========================================================================== */
#define TITLE_BOLTS_ONLY
#include "title_screen_data.h"

#define TL_TMR  arena_map[0]
#define TL_WAIT arena_map[1]
#define TL_BOLT arena_map[2]
#define TL_X    arena_map[3]
#define TL_FLIP arena_map[4]
#define TL_LAST arena_map[5]

static const unsigned char title_bolt_xs[6] = { 8, 192, 24, 204, 16, 180 };

void step_title_lightning_b6(void) {
    if (!TL_TMR) {
        if (TL_WAIT) {
            TL_WAIT--;
        } else {
            zp_i = rand8();
            TL_BOLT = (unsigned char)(TL_BOLT + 1 + (zp_i & 1));
            if (TL_BOLT >= 3) TL_BOLT = (unsigned char)(TL_BOLT - 3);
            zp_tmp = (unsigned char)(TL_LAST + 1 + ((zp_i >> 2) & 3));
            while (zp_tmp >= 6) zp_tmp = (unsigned char)(zp_tmp - 6);
            TL_LAST = zp_tmp;
            TL_X = title_bolt_xs[zp_tmp];
            TL_FLIP = (zp_tmp & 1) ? OAM_FLIP_H : 0;
            TL_TMR = 18;
        }
        oam_hide_rest(spr_idx);
        return;
    }

    if (TL_TMR >= 15) {
        zp_i = 0; zp_tmp = 0x0C;
    } else if (TL_TMR >= 11) {
        zp_i = 1; zp_tmp = (TL_TMR <= 12) ? 0x11 : 0x0C;
    } else if (TL_TMR >= 5) {
        zp_i = 2; zp_tmp = (TL_TMR >= 8 || TL_TMR == 6) ? 0x2C : 0x11;
    } else {
        zp_i = 3; zp_tmp = 0x0C;
    }
    pal_col(9, zp_tmp);
    pal_col(13, zp_tmp);

    zp_sx = (unsigned char)(TITLE_BOLT_R4_BASE + (TL_BOLT << 1));
    *(volatile unsigned char *)0x8000 = 4;
    *(volatile unsigned char *)0x8001 = zp_sx;
    *(volatile unsigned char *)0x8000 = 5;
    *(volatile unsigned char *)0x8001 = (unsigned char)(zp_sx + 1);

    zp_sy = (unsigned char)((TL_BOLT << 2) | zp_i);
    *(unsigned int *)(arena_map + 6) = title_bolt_off[zp_sy];
    zp_px = title_bolt_cnt[zp_sy];
    zp_st = title_bolt_tile0[zp_sy];
    zp_sa = (unsigned char)(OAM_BEHIND | 3 | TL_FLIP);

    while (zp_px--) {
        if (spr_idx >= 248) break;
        zp_py = title_bolt_xy[(*(unsigned int *)(arena_map + 6))++];
        zp_sx = (unsigned char)(zp_py & 0x0F);
        zp_sy = (unsigned char)(zp_py >> 4);
        OAM_BUF[spr_idx + 0] = (unsigned char)(zp_sy << 3);
        OAM_BUF[spr_idx + 1] = zp_st++;
        OAM_BUF[spr_idx + 2] = zp_sa;
        OAM_BUF[spr_idx + 3] = (unsigned char)(TL_X + ((TL_FLIP ? (unsigned char)(5 - zp_sx) : zp_sx) << 3));
        spr_idx = (unsigned char)(spr_idx + 4);
    }
    oam_hide_rest(spr_idx);

    TL_TMR--;
    if (!TL_TMR) {
        pal_col(9, 0x0C);
        pal_col(13, 0x0C);
        zp_i = rand8();
        TL_WAIT = ((zp_i & 7) == 0) ? 16 : (unsigned char)(52 + (zp_i & 63));
    }
}
