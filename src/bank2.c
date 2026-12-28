#include "game.h"
#include "sfx.h"

/* Bank 2: Powerups, Brambles, Overtime Ghosts, OAM Sprite Builder, Stats/Awards */

unsigned char br_owner[MAX_BRAMBLES];
static unsigned char gh_src[MAX_GHOSTS];

unsigned char update_powerups_b2(void) {
    unsigned char i, j, t, px, py;
    unsigned char max_a = (variant_mode == VAR_ONESHOT) ? 1 : MAX_AMMO;
    if (game_mode == MODE_TRIALS || game_mode == MODE_RANGE) return SFX_NONE;
    i = frame_cnt & 1; /* Check 1 pedestal per frame to keep CPU budget lean */
    t = pup_type[i];
    if (t == PUP_NONE) {
        if ((ot_active || (frame_cnt & 2) == 0) && pup_tmr[i] > 0) {
            DEC_U8(pup_tmr, i);
            if (pup_tmr[i] == 0) {
                pup_type[i] = (unsigned char)((rand8() & 7) + 1);
                spawn_particle(pup_x[i], pup_y[i], SPR_SPARK, 3);
            }
        }
        return SFX_NONE;
    }

    px = pup_x[i];
    py = pup_y[i];
    for (j = 0; j < MAX_PLAYERS; j++) {
        if (!p_alive[j]) continue;
        if (ABS_DIFF_LT(p_px[j] + 2, px, 13) && ABS_DIFF_LT(p_py[j] + 7, py, 16)) {
            if (t == PUP_SHIELD) {
                p_shield[j] = 1;
            } else if (t == PUP_WINGS) {
                p_wings[j] = 1;
                p_airjump[j] = 1;
            } else if (t == PUP_CLOAK) {
                p_cloak[j] = 240;
            } else {
                if (t == PUP_BOMB)          p_arrtype[j] = ARR_BOMB;
                else if (t == PUP_RICOCHET) p_arrtype[j] = ARR_LASER;
                else if (t == PUP_DRILL)    p_arrtype[j] = ARR_DRILL;
                else if (t == PUP_BRAMBLE)  p_arrtype[j] = ARR_BRAMBLE;
                else                        p_arrtype[j] = ARR_BOLT;
                p_spec_cnt[j] = 2;
                if (p_ammo[j] < max_a) {
                    p_ammo[j] += 2;
                    if (p_ammo[j] > max_a) p_ammo[j] = max_a;
                    hud_dirty |= (unsigned char)(1 << j);
                }
            }
            pup_type[i] = PUP_NONE;
            pup_tmr[i] = 120;
            pup_msg_id = t;
            pup_msg_p = j;
            pup_msg_tmr = 120;
            spawn_particle(px, py, SPR_SPARK, j);
            return SFX_POWERUP;
        }
    }
    return SFX_NONE;
}

static void step_hazards_inner(void) {
    unsigned char i, v;
    for (i = 0; i < MAX_HAZARDS; i++) {
        if (!h_active[i]) continue;
        if (h_vx[i]) {
            v = h_x[i];
            if (h_vx[i] > 0) v++; else v--;
            h_x[i] = v;
            if (v <= h_minx[i] || v >= h_maxx[i]) h_vx[i] = -h_vx[i];
        }
        if (h_vy[i]) {
            v = h_y[i];
            if (h_vy[i] > 0) v++; else v--;
            h_y[i] = v;
            if (v <= h_miny[i] || v >= h_maxy[i]) h_vy[i] = -h_vy[i];
        }
    }
}

unsigned char step_world_b2(unsigned char double_haz) {
    unsigned char i, k, bd, d, dx, dy, tx, ty;
    unsigned char sfx = SFX_NONE;
    unsigned char cnt = 0;
    b2_kill_mask = 0;

    if (h_active[0] || h_active[1]) {
        step_hazards_inner();
        if (double_haz) step_hazards_inner();
    }

    sfx = update_powerups_b2();

    if (br_active_cnt > 0) {
        for (i = 0; i < MAX_BRAMBLES; i++) {
            if (br_tmr[i] > 0) {
                br_tmr[i]--;
                if (br_tmr[i] > 0) {
                    cnt++;
                    if (!((i ^ frame_cnt) & 1)) {
                        for (k = 0; k < MAX_PLAYERS; k++) {
                            if (p_alive[k] && p_invuln[k] == 0 &&
                                !(k == br_owner[i] && br_tmr[i] > 140) &&
                                ABS_DIFF_LT(p_px[k] + 6, br_x[i] + 4, 10) &&
                                ABS_DIFF_LT(p_py[k] + 7, br_y[i] + 4, 10)) {
                                b2_kill_mask |= (unsigned char)(1 << k);
                                b2_killer[k] = br_owner[i];
                            }
                        }
                    }
                } else {
                    SPAWN_VFX((unsigned char)(br_x[i] + 4), (unsigned char)(br_y[i] + 2), VFX_BRAMB_DESP, 12);
                }
            }
        }
        br_active_cnt = cnt;
    }

    if (ot_active && game_mode != MODE_TRIALS && game_mode != MODE_RANGE && !(frame_cnt & 1)) {
        for (i = 0; i < MAX_GHOSTS; i++) {
            if (!gh_active[i]) {
                gh_src[i] = 255;
                if ((frame_cnt & 30) == 0) {
                    for (k = 0; k < MAX_PLAYERS; k++) {
                        if (p_active[k] && !p_alive[k] && !(gh_active[i ^ 1] && gh_src[i ^ 1] == k)) {
                            gh_active[i] = 1;
                            gh_src[i] = k;
                            gh_x[i] = p_px[k];
                            gh_y[i] = p_py[k];
                            break;
                        }
                    }
                }
                continue;
            }
            bd = 255; tx = gh_x[i]; ty = gh_y[i];
            for (k = 0; k < MAX_PLAYERS; k++) {
                if (!p_alive[k]) continue;
                dx = (p_px[k] > gh_x[i]) ? (p_px[k] - gh_x[i]) : (gh_x[i] - p_px[k]);
                dy = (p_py[k] > gh_y[i]) ? (p_py[k] - gh_y[i]) : (gh_y[i] - p_py[k]);
                d = (dx >> 1) + (dy >> 1);
                if (d < bd) { bd = d; tx = p_px[k]; ty = p_py[k]; }
            }
            if (bd < 255) {
                if (gh_x[i] < tx) gh_x[i]++; else if (gh_x[i] > tx) gh_x[i]--;
                if (gh_y[i] < ty) gh_y[i]++; else if (gh_y[i] > ty) gh_y[i]--;
                for (k = 0; k < MAX_PLAYERS; k++) {
                    if (p_alive[k] && p_invuln[k] == 0 &&
                        ABS_DIFF_LT(p_px[k] + 6, gh_x[i] + 4, 10) &&
                        ABS_DIFF_LT(p_py[k] + 7, gh_y[i] + 4, 10)) {
                        b2_kill_mask |= (unsigned char)(1 << k);
                        b2_killer[k] = 255;
                    }
                }
            }
        }
    }

    fast_step_particles();

    if (game_mode == MODE_TRIALS && trials_rem > 0) {
        unsigned char j;
        for (i = 0; i < MAX_ARROWS; i++) {
            if (a_state[i] != ARROW_FLYING) continue;
            for (j = 0; j < MAX_TARGETS; j++) {
                if (tr_alive[j] && ABS_DIFF_LT(a_px[i], tr_x[j], 8) && ABS_DIFF_LT(a_py[i], tr_y[j], 8)) {
                    tr_alive[j] = 0;
                    trials_rem--;
                    hud_dirty |= 0x40;
                    spawn_particle((unsigned char)(tr_x[j] - 4), (unsigned char)(tr_y[j] - 4), SPR_BLAST, 3);
                    sfx = SFX_POWERUP;
                    break;
                }
            }
        }
    }

    return sfx;
}

void update_particles_b2(void) {
    fast_step_particles();
}

void drop_quiver_arrows_b2(unsigned char idx) {
    static const signed char ox[3] = { 0, -5, 5 };
    unsigned char cnt = p_ammo[idx];
    unsigned char k, dx, ax, ay;
    ay = p_py[idx] + 6;
    for (k = 0; k < MAX_ARROWS && cnt > 0; k++) {
        if (a_state[k] == ARROW_FREE) {
            dx = (unsigned char)(cnt - 1);
            ax = p_px[idx] + 6 + ox[dx % 3];
            if (ax < 14) ax = 14;
            if (ax > 240) ax = 240;
            a_state[k] = ARROW_STUCK;
            a_px[k] = ax;
            a_py[k] = ay;
            a_dir[k] = DIR_S;
            a_owner[k] = idx;
            a_age[k] = 0;
            a_kind[k] = ARR_NORMAL;
            a_bounce[k] = 0;
            cnt--;
        }
    }
    p_ammo[idx] = 0;
}

static void demo_ko_b2(unsigned char k) {
    p_alive[k] = 0;
    p_aitmr[k] = 36;
    p_py[k] = 186;
    p_vx[k] = 0;
    p_vy[k] = 0;
    p_draw[k] = 0;
    p_duck[k] = 0;
    p_ground[k] = 1;
    spawn_particle(p_px[k] + 2, 188, SPR_PUFF_L, k);
}

void step_title_demo_b2(void) {
    unsigned char i, k, tgt, bd, d, ax, ay, r;
    signed char avx, avy;

    fast_step_particles();
    if (frame_cnt & 1) return; /* Slow SMB3-style idle title-screen cadence */

    /* Update slow title arrows (0..3) */
    for (i = 0; i < 4; i++) {
        if (a_state[i] == ARROW_FREE) continue;
        if (a_state[i] == ARROW_STUCK) {
            if (++a_age[i] > 48) { a_state[i] = ARROW_FREE; continue; }
            for (k = 0; k < MAX_PLAYERS; k++) {
                if (p_alive[k] && p_ammo[k] < 3 && ABS_DIFF_LT(p_px[k] + 6, a_px[i], 12) && p_py[k] >= 174) {
                    p_ammo[k]++;
                    a_state[i] = ARROW_FREE;
                    spawn_particle(a_px[i] - 3, a_py[i] - 3, SPR_SPARK, k);
                    break;
                }
            }
            continue;
        }
        ax = (unsigned char)(a_px[i] + a_vx[i]);
        ay = (unsigned char)(a_py[i] + a_vy[i]);
        a_px[i] = ax;
        a_py[i] = ay;
        a_age[i]++;
        if ((a_age[i] & 7) == 0 && a_vy[i] < 2) a_vy[i]++;
        avx = a_vx[i]; avy = a_vy[i];
        if (avy < 0)      a_dir[i] = (avx > 0) ? DIR_NE : DIR_NW;
        else if (avy > 0) a_dir[i] = (avx > 0) ? DIR_SE : DIR_SW;
        else              a_dir[i] = (avx >= 0) ? DIR_E : DIR_W;

        if (ax < 14 || ax > 240 || ay < 148) {
            a_state[i] = ARROW_FREE;
            spawn_particle(ax - 3, ay - 3, SPR_PUFF_S, a_owner[i]);
            continue;
        }
        if (ay >= 198) {
            a_state[i] = ARROW_STUCK;
            a_py[i] = 196;
            a_age[i] = 0;
            a_vx[i] = 0;
            a_vy[i] = 0;
            spawn_particle(ax - 3, 192, SPR_PUFF_S, a_owner[i]);
            continue;
        }
        for (k = 0; k < i; k++) {
            if (a_state[k] == ARROW_FLYING && ABS_DIFF_LT(ax, a_px[k], 9) && ABS_DIFF_LT(ay, a_py[k], 9)) {
                a_vx[i] = -a_vx[i];
                a_vx[k] = -a_vx[k];
                a_dir[i] = (a_dir[i] + 4) & 7;
                a_dir[k] = (a_dir[k] + 4) & 7;
                spawn_particle(ax - 3, ay - 3, SPR_SPARK, 3);
            }
        }
        for (k = 0; k < MAX_PLAYERS; k++) {
            if (!p_alive[k] || p_invuln[k] > 0) continue;
            if (k == a_owner[i] && a_age[i] <= 10) continue;
            if (ax >= p_px[k] && ax <= p_px[k] + 12 &&
                ay >= p_py[k] + (p_duck[k] ? 5 : 0) && ay <= p_py[k] + 14) {
                if (p_catch[k] > 0) {
                    if (p_ammo[k] < 3) p_ammo[k]++;
                    p_catch[k] = 8;
                    a_state[i] = ARROW_FREE;
                    spawn_particle(ax - 3, ay - 3, SPR_CATCH2, k);
                    spawn_particle(ax - 3, ay - 3, SPR_SPARK, k);
                } else {
                    a_state[i] = ARROW_FREE;
                    demo_ko_b2(k);
                }
                break;
            }
        }
    }

    /* Update 4 playful slow-motion diorama archers */
    for (i = 0; i < MAX_PLAYERS; i++) {
        if (p_invuln[i] > 0) p_invuln[i]--;
        if (p_catch[i] > 0)  p_catch[i]--;
        if (p_duck[i] > 0)   p_duck[i]--;

        if (!p_alive[i]) {
            if (p_aitmr[i] > 0) {
                p_aitmr[i]--;
            } else {
                p_alive[i] = 1;
                p_invuln[i] = 24;
                p_ammo[i] = 2;
                p_py[i] = 185;
                p_vy[i] = -5;
                p_ground[i] = 0;
                p_vx[i] = (i & 1) ? -1 : 1;
                p_facing[i] = (p_vx[i] < 0) ? 1 : 0;
                spawn_particle(p_px[i] + 2, 186, SPR_PUFF_S, i);
            }
            continue;
        }

        /* Find nearest living opponent */
        tgt = 255; bd = 255;
        for (k = 0; k < MAX_PLAYERS; k++) {
            if (k == i || !p_alive[k]) continue;
            d = (p_px[k] > p_px[i]) ? (p_px[k] - p_px[i]) : (p_px[i] - p_px[k]);
            if (d < bd) { bd = d; tgt = k; }
        }

        /* React to nearby flying arrow: jump, catch parry, or duck */
        for (k = 0; k < 4; k++) {
            if (a_state[k] == ARROW_FLYING && a_owner[k] != i &&
                ABS_DIFF_LT(a_px[k], p_px[i] + 6, 26) && a_py[k] >= 174) {
                r = rand8() & 3;
                if (r == 0 && p_ground[i]) { p_vy[i] = -6; p_ground[i] = 0; }
                else if (r == 1 && p_catch[i] == 0) { p_catch[i] = 10; }
                else if (p_ground[i] && p_duck[i] == 0) { p_duck[i] = 10; p_draw[i] = 0; }
                break;
            }
        }

        if (p_draw[i] > 0) {
            p_vx[i] = 0;
            if (tgt < MAX_PLAYERS) {
                p_facing[i] = (p_px[tgt] < p_px[i]) ? 1 : 0;
                if (p_py[tgt] < 176) p_aim[i] = p_facing[i] ? DIR_NW : DIR_NE;
                else                 p_aim[i] = p_facing[i] ? DIR_W  : DIR_E;
            }
            p_draw[i]--;
            if (p_draw[i] == 0 && p_ammo[i] > 0) {
                for (k = 0; k < 4; k++) {
                    if (a_state[k] == ARROW_FREE) {
                        p_ammo[i]--;
                        a_state[k] = ARROW_FLYING;
                        a_px[k] = p_px[i] + 6;
                        a_py[k] = p_py[i] + 6;
                        a_vx[k] = p_facing[i] ? -2 : 2;
                        a_vy[k] = (p_aim[i] == DIR_NE || p_aim[i] == DIR_NW) ? -1 : 0;
                        a_dir[k] = p_aim[i];
                        a_owner[k] = i;
                        a_age[k] = 0;
                        break;
                    }
                }
                p_aitmr[i] = (unsigned char)(18 + (rand8() & 31));
            }
        } else {
            if (p_aitmr[i] > 0) p_aitmr[i]--;
            if (p_aitmr[i] == 0) {
                r = rand8();
                if (tgt < MAX_PLAYERS && p_ground[i] && p_ammo[i] > 0 && (r & 3) != 0 && bd < 170) {
                    p_draw[i] = 11;
                    p_vx[i] = 0;
                    p_facing[i] = (p_px[tgt] < p_px[i]) ? 1 : 0;
                    p_aim[i] = p_facing[i] ? DIR_W : DIR_E;
                } else {
                    if (p_ground[i] && (r & 1)) {
                        p_vy[i] = -6;
                        p_ground[i] = 0;
                        spawn_particle(p_px[i] + 2, 192, SPR_PUFF_S, i);
                    }
                    if (tgt < MAX_PLAYERS) {
                        p_vx[i] = (p_px[tgt] > p_px[i]) ? 1 : -1;
                    } else {
                        p_vx[i] = (r & 2) ? 1 : -1;
                    }
                    p_facing[i] = (p_vx[i] < 0) ? 1 : 0;
                    p_aim[i] = p_facing[i] ? DIR_W : DIR_E;
                    p_aitmr[i] = (unsigned char)(16 + (r & 31));
                }
            }

            if (!p_duck[i] && p_vx[i] != 0) {
                if (p_px[i] <= 18) p_vx[i] = 1;
                else if (p_px[i] >= 224) p_vx[i] = -1;
                p_px[i] = (unsigned char)(p_px[i] + p_vx[i]);
                p_facing[i] = (p_vx[i] < 0) ? 1 : 0;
                if (p_ground[i]) p_anim[i] += 2;
            }
        }

        if (!p_ground[i]) {
            if ((frame_cnt & 2) == 0 && p_vy[i] < 6) p_vy[i]++;
            p_py[i] = (unsigned char)(p_py[i] + p_vy[i]);
            if (p_py[i] < 154) { p_py[i] = 154; p_vy[i] = 1; }
            if (p_py[i] >= 186) {
                p_py[i] = 186;
                p_vy[i] = 0;
                p_ground[i] = 1;
            } else if (p_vy[i] > 1) {
                for (k = 0; k < MAX_PLAYERS; k++) {
                    if (k != i && p_alive[k] && p_invuln[k] == 0 &&
                        ABS_DIFF_LT(p_px[i], p_px[k], 11) &&
                        p_py[k] >= p_py[i] + 9 && p_py[k] <= p_py[i] + 15) {
                        p_vy[i] = -6;
                        demo_ko_b2(k);
                    }
                }
            }
        }
    }
}

/* Sprite rendering (moved cleanly to BANK2; all fast_* helpers reside in fixed PRG3) */
#define PUT_SPR2(sx, sy, tile, attr) do { \
    if (spr_idx < 252) { \
        zp_sx = (sx); \
        zp_sy = (sy); \
        zp_st = (tile); \
        zp_sa = (attr); \
        fast_spr(); \
    } \
} while (0)

/* Bank 2 lookups (RODATA2; mapped whenever bank2.c executes). */
static const unsigned char aim_flip2[8] = {
    0, 0, 0, OAM_FLIP_H,
    OAM_FLIP_H, OAM_FLIP_H | OAM_FLIP_V, OAM_FLIP_V, OAM_FLIP_V
};
/* Arcade Bank 19 8x16 pickup item tile pairs (top + bottom) */
static const unsigned char pup_top2[9] = {
    0, 0x70, 0x72, SPR_BOMB_V0, SPR_BOLT_V,
    SPR_PRISM_V, SPR_DRILL_V, 0x6C, 0x6F
};
static const unsigned char pup_bot2[9] = {
    0, 0x71, 0x73, SPR_ARR_TAIL_V, SPR_ARR_TAIL_V,
    SPR_ARR_TAIL_V, SPR_ARR_TAIL_V, SPR_ARR_TAIL_V, 0x7C
};
static const unsigned char pup_pals2[9] = { 0, 1, 0, 0, 3, 1, 3, 2, 1 };

#define d_idx zp_i
#pragma bss-name (push, "ZEROPAGE")
static unsigned char d_px, d_py, d_sx, d_sy, d_base, d_attr, d_d, d_alive, d_draw;
#pragma bss-name (pop)

#define draw_archer_oam_b2() fast_archer_full_b2()

/* Floating flashing powerup pickup name above the hero for ~2 seconds (120 frames).
   Reuses static bank2 vars d_px..d_d (0 bytes added to ADV_BSS). */
static void draw_pup_msg_b2(void) {
    if (pup_msg_tmr == 0 || game_state != STATE_PLAY) return;
    pup_msg_tmr--;
    /* Crisp readable flash: ON 12 frames, OFF 4 frames */
    if ((pup_msg_tmr & 15) >= 12) return;
    if (!p_alive[pup_msg_p]) return;
    d_px = p_px[pup_msg_p];
    d_py = p_py[pup_msg_p];
    if (d_py >= 240) return;
    d_sx = (d_px >= 20) ? ((d_px <= 224) ? (unsigned char)(d_px - 18) : 206) : 2;
    d_sy = (d_py >= 22) ? (unsigned char)(d_py - 14) : 8;
    if (game_mode == MODE_ADVENTURE && !adv.boss_lock) {
        if (pup_msg_id <= 5) {
            mmc3_set_r4(R4_ADV_NINJA_LO);
            d_d = (unsigned char)(pup_msg_id - 1);
        } else {
            mmc3_set_r4(R4_ADV_NINJA_HI);
            d_d = (unsigned char)(pup_msg_id - 6);
        }
        d_d <<= 1;
        zp_st = (unsigned char)(SPR_PUP_LBL_BASE + d_d + (d_d << 1));
    } else {
        d_d = (unsigned char)(pup_msg_id - 1);
        d_d <<= 1;
        zp_st = (unsigned char)(SPR_PUP_LBL_BASE + d_d + (d_d << 1));
    }
    zp_sx = d_sx;
    zp_sy = d_sy;
    zp_sa = (pup_msg_id <= 8) ? pup_pals2[pup_msg_id] : 0;
    fast_pup_banner_b2();
}

static void draw_world_oam_b2(void) {
    unsigned char i;
    d_d = (frame_cnt & 8) ? 1 : 0;
    for (i = 0; i < MAX_PUPS; i++) {
        if (pup_type[i]) {
            unsigned char pt = pup_type[i];
            unsigned char sy = (unsigned char)(pup_y[i] - d_d);
            zp_sx = pup_x[i];
            zp_sy = sy;
            zp_st = pup_bot2[pt];
            zp_sa = pup_pals2[pt];
            fast_spr();
            if (sy >= 8) {
                zp_sy = (unsigned char)(sy - 8);
                zp_st = (unsigned char)(pup_top2[pt] | ((pt == PUP_BOMB) ? d_d : 0));
                fast_spr();
            }
        } else if (game_mode != MODE_RANGE && pup_tmr[i] > 0 && pup_tmr[i] < 32) {
            PUT_SPR2(pup_x[i], pup_y[i], SPR_CHEST, 3);
        }
    }

    if (ot_active) {
        for (i = 0; i < MAX_GHOSTS; i++) {
            if (gh_active[i]) {
                PUT_SPR2(gh_x[i], gh_y[i], SPR_GHOST, (frame_cnt & 4) ? 0 : 2);
            }
        }
    }

    if (game_mode == MODE_TRIALS || game_mode == MODE_RANGE) {
        for (i = 0; i < MAX_TARGETS; i++) {
            if (tr_alive[i]) {
                PUT_SPR2((unsigned char)(tr_x[i] - 4), (unsigned char)(tr_y[i] - 4), SPR_TARGET, (frame_cnt & 8) ? 0 : 3);
            }
        }
    }

    if (h_active[0] | h_active[1]) {
        d_base = (frame_cnt & 4) ? SPR_SHURIKEN1 : SPR_SHURIKEN2;
        for (i = 0; i < MAX_HAZARDS; i++) {
            if (h_active[i]) {
                PUT_SPR2(h_x[i], h_y[i], d_base, 0);
            }
        }
    }
    if (pup_msg_tmr) draw_pup_msg_b2();
}

static const unsigned char adv_arr_tile2[8] = {
    SPR_ARROW_R, SPR_ARROW_UR, SPR_ARROW_U, SPR_ARROW_UR,
    SPR_ARROW_R, SPR_ARROW_UR, SPR_ARROW_U, SPR_ARROW_UR
};

static void adv_draw_boss_spr_b2(void) {
    unsigned int dx, sy;
    unsigned char bt, bf, sa, base;
    if (!adv.boss_active || adv.boss_hp == 0) return;
    if (adv.boss_type == BOSS_GASHADOKURO) return; /* Full-height BG boss (CHR0 banks 6/7) */
    if (adv.boss_type != BOSS_OROCHI_FULL) {
        /* All 10 imposing 48x48 multi-palette sprite bosses + new boss projectiles live in BANK11 */
        bank_call_b11(0);
        return;
    }
    /* Full-screen BG boss (CHR0 9/10): Yamata-no-Orochi */
    dx = adv.boss_x - adv.cam_x;
    sy = adv.boss_y - adv.cam_y;
    if (adv.boss_phase <= 1) {
        if (adv.boss_phase != 0 || (frame_cnt & 8)) {
            if (dx < 232 && sy < 216 && spr_idx < 216) {
                zp_sx = (unsigned char)(dx + 4);
                zp_sy = (unsigned char)(sy + 4);
                zp_st = SPR_OROCHI_AURA;
                zp_sa = (unsigned char)(((adv.boss_vx >> 1) & 3) | ((frame_cnt & 4) ? OAM_FLIP_H : 0));
                fast_archer_oam();
            }
        }
    } else if (dx < 232 && sy < 216) {
        d_px = (unsigned char)dx;
        d_py = (unsigned char)sy;
        d_attr = (orochi_cx < orochi_ox) ? OAM_FLIP_H : 0;
        d_base = (adv.boss_phase == 3) ? SPR_OROCHI_HEAD_BITE : SPR_OROCHI_HEAD_OPEN;
        sa = (unsigned char)(2 | d_attr);
        for (bt = 0; bt < 3; bt++) {
            zp_sy = (unsigned char)(d_py + (bt << 3));
            for (bf = 0; bf < 3; bf++) {
                if (spr_idx < 244) {
                    zp_sx = (unsigned char)(d_px + ((d_attr ? (2 - bf) : bf) << 3));
                    zp_st = d_base;
                    zp_sa = sa;
                    fast_spr();
                }
                d_base++;
            }
        }
        if (adv.boss_phase != 3 && spr_idx < 244) {
            zp_sx = (unsigned char)(d_px + (d_attr ? 6 : 10));
            zp_sy = (unsigned char)(d_py + 11);
            zp_st = SPR_OROCHI_MAW;
            zp_sa = d_attr;
            fast_spr();
        }
        d_sx = (unsigned char)(orochi_cx + (d_attr ? 6 : -6));
        d_sy = (unsigned char)(orochi_cy - 2);
        d_alive = (unsigned char)(((signed int)orochi_ox - (signed int)d_sx) >> 3);
        d_draw = (unsigned char)(((signed int)orochi_oy - (signed int)d_sy) >> 3);
        d_d = 255;
        for (bt = 1; bt <= 8; bt++) {
            d_sx = (unsigned char)((signed char)d_sx + (signed char)d_alive);
            d_sy = (unsigned char)((signed char)d_sy + (signed char)d_draw);
            bf = (unsigned char)(d_sx - 8);
            if (bt == 2 || bt == 3) bf = (unsigned char)(bf + (d_attr ? -5 : 5));
            else if (bt == 5 || bt == 6) bf = (unsigned char)(bf + (d_attr ? 4 : -4));
            base = (unsigned char)(d_sy - 8);
            if ((d_d == 255 || (unsigned char)(d_d - base) >= 9) && spr_idx < 232) {
                d_d = base;
                zp_sx = d_attr ? (unsigned char)(bf + 8) : bf;
                zp_sy = base; zp_st = SPR_OROCHI_NECK_G; zp_sa = sa; fast_spr();
                zp_sy = (unsigned char)(base + 8); zp_st = SPR_OROCHI_NECK_G + 1; fast_spr();
                zp_sx = d_attr ? bf : (unsigned char)(bf + 8);
                zp_sy = base; zp_st = SPR_OROCHI_NECK_R; zp_sa = d_attr; fast_spr();
                zp_sy = (unsigned char)(base + 8); zp_st = SPR_OROCHI_NECK_R + 1; fast_spr();
            }
        }
    }
}

extern void __fastcall__ fast_adv_arr_oam_b2(void);

static void adv_draw_arrows_part_b2(void) {
    unsigned char i, k, sx8;
    if (!adv.boss_lock) {
        fast_adv_arr_oam_b2();
        if (brk_active) fast_adv_draw_brk_b2();
        fast_adv_pt_oam_b2();
        return;
    }
    i = (unsigned char)(frame_cnt & 7);
    zp_tmp = 0;
    for (k = 0; k < MAX_ARROWS; k++, i = (unsigned char)((i + 1) & 7)) {
        if (a_state[i] == ARROW_FREE) continue;
        if (a_py[i] >= 232) continue;
        if (adv.boss_lock && adv.cam_x == adv.boss_cam_x) {
            sx8 = (unsigned char)(a_px[i] - 4);
        } else {
            /* a_px is cached every frame in adv_step_b1 (8-bit); the old
               16-bit (adv_ax+4-cam0) recompute is redundant. Cull at 248
               (hardware sprite limit; old 256 threshold kept 8px of
               invisible sprites alive). */
            if (a_px[i] >= 248) continue;
            sx8 = (unsigned char)(a_px[i] - 4);
        }
        if (a_owner[i] != 0) {
            if (adv.boss_lock) {
                if ((adv.boss_type & 3) == 0 || adv.boss_type == BOSS_NUREONNA) {
                    /* 16x16 boss blast (Orochi: 4 elements; Nure-onna: fireball; Daitengu/Kenshin: gust->tornado) */
                    if (spr_idx < 216) {
                        zp_sx = (sx8 >= 4) ? (unsigned char)(sx8 - 4) : 0;
                        zp_sy = (unsigned char)(a_py[i] - 8);
                        zp_sa = (frame_cnt & 4) ? OAM_FLIP_H : 0;
                        if (adv.boss_type == BOSS_NUREONNA) {
                            zp_st = SPR_NURE_FIRE;
                        } else if (adv.boss_type == BOSS_OROCHI_FULL) {
                            zp_st = (unsigned char)(SPR_OROCHI_FIRE + ((a_kind[i] & 3) << 2));
                            zp_sa |= (unsigned char)(a_kind[i] & 3);
                        } else if (a_age[i] < 8) {
                            zp_st = SPR_TENGU_GUST;
                            zp_sa = (unsigned char)(1 | (((unsigned char)a_vx[i] & 0x80) ? OAM_FLIP_H : 0));
                        } else {
                            zp_st = SPR_TENGU_TORNADO;
                            zp_sa |= 1;
                        }
                        fast_archer_oam();
                    }
                    continue;
                }
                if (adv.boss_type == BOSS_TAMAMO) {
                    /* 16x8 blazing blue Kitsunebi fireball (Pal 1 cobalt blue + pure white) */
                    zp_tmp = (a_vx[i] < 0) ? OAM_FLIP_H : 0;
                    zp_sa = (unsigned char)(1 | zp_tmp);
                    zp_sy = (unsigned char)(a_py[i] - 4);
                    zp_sx = sx8;
                    zp_st = zp_tmp ? SPR_FOX_FIRE1 : SPR_FOX_FIRE0;
                    fast_spr();
                    if (sx8 < 244 && spr_idx < 236) {
                        zp_sx = (unsigned char)(sx8 + 8);
                        zp_st = zp_tmp ? SPR_FOX_FIRE0 : SPR_FOX_FIRE1;
                        fast_spr();
                    }
                    continue;
                }
            }
            if (a_owner[i] == 5) {
                static const unsigned char shur_f[4] = {
                    SPR_NINJA_SHUR0, SPR_NINJA_SHUR1, SPR_NINJA_SHUR2, SPR_NINJA_SHUR1
                };
                zp_st = shur_f[(frame_cnt >> 1) & 3];
                zp_sa = 1;
            } else if (a_owner[i] == 6) {
                zp_st = SPR_SPIDER_ORB;
                zp_sa = (unsigned char)(((adv.stage >= 6 && adv.stage < 9) ? ((frame_cnt & 2) ? 0 : 3) : 1)
                        | ((frame_cnt & 4) ? OAM_FLIP_H : 0) | ((frame_cnt & 8) ? OAM_FLIP_V : 0));
            } else {
                zp_st = SPR_FIREBALL;
                zp_sa = (frame_cnt & 2) ? 0 : 3;
            }
        } else if (!adv.boss_lock && a_kind[i] != ARR_NORMAL &&
                   (a_state[i] == ARROW_FLYING || a_kind[i] == ARR_BOMB)) {
            zp_tmp++;
            continue;
        } else if (a_state[i] == ARROW_STUCK && a_kind[i] == ARR_BOMB) {
            zp_st = SPR_BOMB_FLIGHT;
            zp_sa = (frame_cnt & 2) ? 3 : 0;
        } else if (a_state[i] == ARROW_STUCK && (((i ^ frame_cnt) & 31) == 0)) {
            zp_st = SPR_GLINT;
            zp_sa = 0;
        } else {
            unsigned char d = a_dir[i];
            zp_st = adv_arr_tile2[d];
            zp_sa = aim_flip2[d];
            if (a_kind[i] == ARR_BOLT || a_kind[i] == ARR_DRILL) zp_sa |= 3;
            else if (a_kind[i] == ARR_LASER) zp_sa |= ((frame_cnt & 2) ? 1 : 2);
            else if (a_kind[i] == ARR_BOMB && a_state[i] == ARROW_FLYING && (frame_cnt & 2)) {
                zp_st = SPR_BOMB_FLIGHT;
                zp_sa = 0;
            }
        }
        zp_sx = sx8;
        zp_sy = (unsigned char)(a_py[i] - 4);
        fast_spr();
    }
    if (brk_active) fast_adv_draw_brk_b2();
    if (adv.boss_lock) {
        if (adv.boss_active && adv.boss_hp > 0 && adv.boss_type == BOSS_GASHADOKURO) {
            /* Render up to 3 long 48x16 spiky lance-tipped femur bones (6x2 sprites each, Pal 3) */
            for (k = 0; k < 3; k++) {
                unsigned char t = adv.en_type[k], fx, fy, fi;
                if (t == EN_NONE) continue;
                if (t == 2 && adv.en_hp[k] == 1 && adv.en_tmr[k] < 40 && (frame_cnt & 2)) continue;
                if (spr_idx >= 196) break;
                fx = (unsigned char)(adv.en_x[k] >> 4);
                fy = (unsigned char)(adv.en_y[k] >> 4);
                zp_sa = 3;
                for (fi = 0; fi < 6; fi++) {
                    zp_sx = (unsigned char)(fx + (fi << 3));
                    zp_sy = fy;
                    zp_st = (unsigned char)(SPR_FEMUR_TOP + fi);
                    fast_spr();
                    zp_sy = (unsigned char)(fy + 8);
                    zp_st = (unsigned char)(SPR_FEMUR_BOT + fi);
                    fast_spr();
                }
            }
        } else if (adv.boss_active && adv.boss_hp > 0 &&
                   adv.boss_type >= BOSS_YUKIONNA && adv.boss_type <= BOSS_ONI) {
            fast_boss_proj_oam(adv.boss_type);
        }
        fast_particles_oam();
        return;
    }
    fast_adv_pt_oam_b2();
}

extern void __fastcall__ fast_adv_torii_behind_b2(unsigned char oam_start);

/* Draw Adventure P1 and apply Torii right-leg OAM_BEHIND occlusion directly in BANK2 ASM. */
static void adv_draw_player_torii_b2(void) {
    d_idx = 0;
    d_px = spr_idx;
    draw_archer_oam_b2();
    if (adv_custom_chr && spr_idx > d_px && (adv.stage || adv.zone)) {
        fast_adv_torii_behind_b2(d_px);
    }
}

static void adv_render_sprites_b2(void) {
    unsigned char ph;
    unsigned char tall = (adv.rows > 26);

    if (game_state == STATE_PAUSED) {
        /* Keep Sprite 0 active for flat HUD split; tall stages have no split */
        if (!tall) PUT_SPR2(8, (adv_custom_chr & 2) ? 19 : 15, SPR_S0_HIT, 0x23);
        return;
    }
    if (game_state != STATE_PLAY && game_state != STATE_ROUND_IN) {
        return;
    }

    /* Hell (Bank 52) & Heaven/Paradise (Bank 53): zero-IRQ MMC3 R1 4-frame background shimmer/wobble! */
    if ((adv_custom_chr & 24) && (frame_cnt & 7) == 0) {
        static const unsigned char r1_anim_tbl[8] = { 210, 240, 242, 244, 214, 218, 230, 248 };
        *(volatile unsigned char *)0x8000 = 1;
        *(volatile unsigned char *)0x8001 = r1_anim_tbl[((adv_custom_chr & 16) ? 4 : 0) | ((frame_cnt >> 3) & 3)];
    } else if (adv.boss_lock && (adv.boss_type == BOSS_GASHADOKURO || adv.boss_type == BOSS_OROCHI_FULL)) {
        pal_col(0, 0x0F);
        if (adv.boss_type == BOSS_GASHADOKURO) {
            pal_col(13, 0x07); pal_col(14, 0x27); pal_col(15, 0x30);
        } else {
            pal_col(9, 0x07); pal_col(10, 0x16); pal_col(11, 0x27);
        }
    }

    /* Sprite 0: invisible behind-BG trigger bar on scanline 20 (TILE_DIVIDER) for flat split().
       Tall stages now use the exact same 2-row Midnight BG HUD at $2800 via MMC3 scanline IRQ! */
    if (!tall) PUT_SPR2(8, (adv_custom_chr & 2) ? 19 : 15, SPR_S0_HIT, 0x23);

    /* Rotate OAM priority across Player/Boss/Arrows (4-phase) for 8-sprites/scanline fairness */
    ph = frame_cnt & 3;
    if (ph == 0) {
        if (p_active[0]) adv_draw_player_torii_b2();
        if (adv.boss_lock) adv_draw_boss_spr_b2();
        adv_draw_arrows_part_b2();
    } else if (ph == 1) {
        if (p_active[0]) adv_draw_player_torii_b2();
        adv_draw_arrows_part_b2();
        if (adv.boss_lock) adv_draw_boss_spr_b2();
    } else if (ph == 2) {
        if (adv.boss_lock) adv_draw_boss_spr_b2();
        if (p_active[0]) adv_draw_player_torii_b2();
        adv_draw_arrows_part_b2();
    } else {
        adv_draw_arrows_part_b2();
        if (p_active[0]) adv_draw_player_torii_b2();
        if (adv.boss_lock) adv_draw_boss_spr_b2();
    }
    if ((!adv.boss_lock && (zp_tmp | br_active_cnt)) || (puff_tmr[0] | puff_tmr[1] | puff_tmr[2] | puff_tmr[3])) bank_smoke_oam();

    if (adv.boss_lock) {
        if (!adv_custom_chr || tall) bank_adv_clouds();
        else { zp_sa = (adv.stage >= 6) ? 0x20 : 0x21; bank_call_b11(7); }
        return;
    }

    if (pup_msg_tmr) draw_pup_msg_b2();

    /* Enemies & Pickups via fast BANK2 ASM emitters; all hazards (slots 0..7),
       Dash Crystals & 3rd Checkpoint via fast BANK13 ASM emitter. */
    fast_adv_en_oam_b2();
    if (adv_ext_mask & (EXT_PUP | EXT_ONI | EXT_SKEL | EXT_SPIDER)) bank_call_b9(5);

    if (b13_spr_cnt || (adv_b13_mask & 0xDE) || (adv.has_portal && (adv_custom_chr & 2))) bank_call_b13(3);
    if (adv_ext_mask & EXT_GEYSER) bank_adv_geysers_b14();

    if (!adv_custom_chr || tall) bank_adv_clouds();
    else { zp_sa = (adv.stage >= 6) ? 0x20 : 0x21; bank_call_b11(7); }
}

void render_sprites_b2(void) {
    static unsigned char prev_spr = 0;
    unsigned char i, rot;

    spr_idx = 0;

    if (game_state == STATE_SPLASH || game_state == STATE_MENU) {
        if (game_state == STATE_MENU && game_mode == MODE_ADVENTURE) {
            /* Live animated 16x16 hero preview next to HERO row on Adventure Setup screen */
            static const unsigned char prev_poses[4] = { SPR_RUN1, SPR_RUN2, SPR_DRAW, SPR_IDLE };
            static const unsigned char prev_pals[4]  = { 0, 0, 1, 3 };
            zp_sx = 224;
            zp_sy = 66;
            zp_st = prev_poses[(frame_cnt >> 4) & 3];
            zp_sa = prev_pals[adv_hero & 3];
            fast_archer_oam();
        }
        oam_hide_rest(spr_idx);
        prev_spr = spr_idx;
        return;
    }

    if (game_mode == MODE_ADVENTURE && game_state != STATE_TITLE) {
        adv_render_sprites_b2();
        if (adv.rows > 26) fast_tall_clip_oam_b2();
    } else {
        /* Alternate player vs. arrow/world OAM order each frame for 8-sprites/scanline fairness */
        rot = frame_cnt & 3;
        if (frame_cnt & 1) {
            fast_arrows_oam();
            if (game_state != STATE_TITLE) draw_world_oam_b2();
        }
        for (i = 0; i < MAX_PLAYERS; i++) {
            d_idx = (rot + i) & 3;
            if (p_active[d_idx]) draw_archer_oam_b2();
        }
        if (!(frame_cnt & 1)) {
            fast_arrows_oam();
            if (game_state != STATE_TITLE) draw_world_oam_b2();
        }
        if (zp_tmp | br_active_cnt | puff_tmr[0] | puff_tmr[1] | puff_tmr[2] | puff_tmr[3] | (game_mode == MODE_RANGE)) bank_smoke_oam();

        fast_particles_oam();
    }

    fast_oam_hide_b2(prev_spr);
    prev_spr = spr_idx;
}
