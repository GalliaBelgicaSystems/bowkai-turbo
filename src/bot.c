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
extern unsigned char __fastcall__ fast_ninja_tick_b6(unsigned char rr);
extern unsigned char __fastcall__ fast_n_tile_b6(unsigned char r);
extern unsigned char __fastcall__ adv_tile_col_fast(unsigned char t);
static unsigned char n_tall, n_c;
static unsigned char n_rr;

/* Fast ASM Wall-Crawling Spider / Hell Fire-Web Spider (EN_SPIDER = 8) AI in BANK6 */
extern unsigned char __fastcall__ fast_spider_step_b6(unsigned char start_slot);

static void adv_step_spiders_b6(void) {
    #define sp_slot b_i
    #define sp_ev   b_pad
    #define sp_k    b_stk_idx
    #define sp_sl   b_stk_dist
    #define sp_n    b_best_idx
    #define sp_wvx  (*(signed char *)&b_stk_y)
    #define sp_wvy  (*(signed char *)&b_nx)
    #define sp_wdir b_best_dist
    #define sp_ex   (*(unsigned int *)&b_tx)
    #define sp_ey   (*(unsigned int *)&b_adx)
    #define sp_dx   (*(signed int *)&b_t1)
    #define sp_dy   (*(signed int *)&b_cx)

    if (!(frame_cnt & 1)) return;
    sp_slot = 0;
    while (sp_slot < MAX_ADV_ENEMIES) {
        sp_ev = fast_spider_step_b6(sp_slot);
        if (!sp_ev) return;
        sp_slot = zp_i;

        sp_ex = adv.en_x[sp_slot];
        sp_ey = adv.en_y[sp_slot];

        if (sp_ev & 1) {
            sp_n = 0;
            sp_sl = 255;
            for (sp_k = 0; sp_k < MAX_ARROWS; sp_k++) {
                if (a_state[sp_k] == ARROW_FREE) {
                    if (sp_sl == 255) sp_sl = sp_k;
                } else if (a_state[sp_k] == ARROW_FLYING && a_owner[sp_k] != 0) {
                    sp_n++;
                }
            }
            if (sp_n < 2 && sp_sl != 255) {
                sp_dx = (signed int)(adv.px + 6) - (signed int)(sp_ex + 6);
                sp_dy = (signed int)(adv.py + 7) - (signed int)(sp_ey + 4);
                if (sp_dx > 20)       { sp_wvx = 28;  sp_wdir = DIR_E; }
                else if (sp_dx < -20) { sp_wvx = -28; sp_wdir = DIR_W; }
                else                  { sp_wvx = 0;   sp_wdir = (sp_dy >= 0) ? DIR_S : DIR_N; }
                if (sp_dy > 20)       { sp_wvy = 28;  sp_wdir = (sp_wvx > 0) ? DIR_SE : ((sp_wvx < 0) ? DIR_SW : DIR_S); }
                else if (sp_dy < -20) { sp_wvy = -28; sp_wdir = (sp_wvx > 0) ? DIR_NE : ((sp_wvx < 0) ? DIR_NW : DIR_N); }
                else                  { sp_wvy = 0; }
                if (sp_wvx && sp_wvy) {
                    sp_wvx = (sp_wvx > 0) ? 22 : -22;
                    sp_wvy = (sp_wvy > 0) ? 22 : -22;
                }
                if (!sp_wvx && !sp_wvy) sp_wvx = (adv.en_vx[sp_slot] < 0) ? -28 : 28;
                a_state[sp_sl]  = ARROW_FLYING;
                adv_ax[sp_sl]   = sp_ex + 6;
                adv_ay[sp_sl]   = sp_ey + 4;
                a_px[sp_sl]     = (unsigned char)(sp_ex + 6 - adv.cam_x);
                a_py[sp_sl]     = (unsigned char)(sp_ey + 4 - adv.cam_y);
                a_subx[sp_sl]   = 0;
                a_suby[sp_sl]   = 0;
                a_vx[sp_sl]     = sp_wvx;
                a_vy[sp_sl]     = sp_wvy;
                a_owner[sp_sl]  = 6;
                a_grace[sp_sl]  = ARROW_GRACE;
                a_dir[sp_sl]    = sp_wdir;
                a_age[sp_sl]    = 0;
                a_kind[sp_sl]   = ARR_BOLT;
                a_bounce[sp_sl] = 0;
                bank_sfx(SFX_SHOOT);
            }
        }
        if (sp_ev & 2) {
            bank_sfx(SFX_JUMP);
        }
        if (sp_ev & 4) {
            p_vy[0] = -46;
            adv.en_type[sp_slot] = EN_NONE;
            if ((unsigned int)(sp_ex - adv.cam_x) < 248) {
                zp_sx = (unsigned char)(sp_ex - adv.cam_x);
                zp_sy = (unsigned char)(sp_ey - adv.cam_y);
                zp_st = SPR_PUFF_L;
                zp_sa = 2;
                fast_particle();
            }
            bank_sfx(SFX_BREAK);
        } else if (sp_ev & 8) {
            bank_hurt_player(0);
        }
        sp_slot++;
    }

    #undef sp_slot
    #undef sp_ev
    #undef sp_k
    #undef sp_sl
    #undef sp_n
    #undef sp_wvx
    #undef sp_wvy
    #undef sp_wdir
    #undef sp_ex
    #undef sp_ey
    #undef sp_dx
    #undef sp_dy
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
    /* Reuse idle multiplayer-bot ZP pool (b_i..bd_dr, 0 stack frame overhead!) */
    #define nj_i   b_i
    #define nj_k   b_pad
    #define nj_n   b_best_idx
    #define nj_r   b_best_dist
    #define nj_ev  b_stk_idx
    #define nj_sl  b_stk_dist
    #define nj_t2  b_stk_x
    #define nj_st  (*(signed char *)&b_stk_y)
    #define nj_vx  (*(signed char *)&b_nx)
    #define nj_ex  (*(unsigned int *)&b_tx)
    #define nj_ey  (*(unsigned int *)&b_adx)
    #define nj_wxl (*(unsigned int *)&b_cx)
    #define nj_cam (*(unsigned int *)&b_px)
    #define nj_mxx (*(unsigned int *)&b_ammo)
    #define nj_py0 (*(unsigned int *)&b_t1)

    if (adv.boss_lock) {
        adv_steer_tsuchi_b6();
        return;
    }
    if (adv_ext_mask & EXT_SPIDER) adv_step_spiders_b6();
    if (adv_b5_shot) return;

    /* Pure 6502 ASM wake + round-robin picker + respawn + physics + collision (~70-420 cyc!) */
    nj_ev = fast_ninja_tick_b6(n_rr);
    n_rr = zp_sa;
    if (!nj_ev) return;

    nj_i = zp_i;
    nj_cam = adv.cam_x;
    n_tall = (adv.rows > 26);
    nj_ex = adv.en_x[nj_i];
    nj_ey = adv.en_y[nj_i];
    nj_vx = adv.en_vx[nj_i];

    if (nj_ev & 1) {
        if (shake_tmr || adv.crack_q_cnt || (unsigned char)(nj_cam >> 3) != adv.last_cam_col) {
            adv.en_tmr[nj_i] = 12;
        } else if ((unsigned int)(nj_ex - nj_cam) < 244 && (!n_tall || (unsigned int)(nj_ey - adv.cam_y) < 232)) {
            nj_n = 0;
            nj_sl = 255;
            for (nj_k = 0; nj_k < MAX_ARROWS; nj_k++) {
                nj_t2 = a_state[nj_k];
                if (nj_t2 == ARROW_FREE) {
                    if (nj_sl == 255) nj_sl = nj_k;
                } else if (nj_t2 == ARROW_FLYING && a_owner[nj_k] != 0) {
                    nj_n++;
                }
            }
            if (nj_n < 2 && nj_sl != 255) {
                if (nj_vx < 0) { nj_wxl = (nj_ex >= 2) ? (nj_ex - 2) : 0; nj_k = DIR_W; nj_st = -48; }
                else           { nj_wxl = nj_ex + 10;                      nj_k = DIR_E; nj_st =  48; }
                a_state[nj_sl] = ARROW_FLYING;
                adv_ax[nj_sl] = nj_wxl;
                adv_ay[nj_sl] = nj_ey + 1;
                a_px[nj_sl] = (unsigned char)(nj_wxl - nj_cam);
                a_py[nj_sl] = (unsigned char)(nj_ey + 1 - adv.cam_y);
                a_subx[nj_sl] = 0;
                a_suby[nj_sl] = 0;
                a_vx[nj_sl] = nj_st;
                a_vy[nj_sl] = 0;
                a_owner[nj_sl] = 5;
                a_grace[nj_sl] = ARROW_GRACE;
                a_dir[nj_sl] = nj_k;
                a_age[nj_sl] = 0;
                a_kind[nj_sl] = ARR_BOLT;
                a_bounce[nj_sl] = 0;
            }
        }
    } else if (nj_ev & 2) {
        bank_sfx(SFX_SHOOT);
    }

    if (nj_ev & 4) {
        p_vy[0] = -46;
        adv.en_type[nj_i] = EN_NONE;
        if ((unsigned int)(nj_ex - nj_cam) < 248) {
            zp_sx = (unsigned char)(nj_ex - nj_cam);
            zp_sy = (unsigned char)(nj_ey - adv.cam_y);
            zp_st = SPR_PUFF_L;
            zp_sa = 2;
            fast_particle();
        }
        bank_sfx(SFX_BREAK);
    } else if (nj_ev & 8) {
        bank_hurt_player(0);
    }
    #undef nj_i
    #undef nj_k
    #undef nj_n
    #undef nj_r
    #undef nj_ev
    #undef nj_sl
    #undef nj_t2
    #undef nj_st
    #undef nj_vx
    #undef nj_ex
    #undef nj_ey
    #undef nj_wxl
    #undef nj_cam
    #undef nj_mxx
    #undef nj_py0
}
