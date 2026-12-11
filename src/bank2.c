#include "game.h"
#include "sfx.h"

/* Bank 2: Powerups, Brambles, Overtime Ghosts, OAM Sprite Builder, Stats/Awards */

static unsigned char br_owner[MAX_BRAMBLES];
static unsigned char gh_src[MAX_GHOSTS];

unsigned char update_powerups_b2(void) {
    unsigned char i, j, t, px, py;
    unsigned char max_a = (variant_mode == VAR_ONESHOT) ? 1 : MAX_AMMO;
    if (game_mode == MODE_TRIALS) return SFX_NONE;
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
        if (ABS_DIFF_LT(p_px[j] + 2, px, 13) && ABS_DIFF_LT(p_py[j] + 3, py, 14)) {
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
                                ABS_DIFF_LT(p_px[k] + 6, br_x[i] + 4, 10) &&
                                ABS_DIFF_LT(p_py[k] + 7, br_y[i] + 4, 10)) {
                                b2_kill_mask |= (unsigned char)(1 << k);
                                b2_killer[k] = br_owner[i];
                            }
                        }
                    }
                }
            }
        }
        br_active_cnt = cnt;
    }

    if (ot_active && game_mode != MODE_TRIALS && !(frame_cnt & 1)) {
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

void spawn_bramble_b2(unsigned char bx, unsigned char by, unsigned char owner) {
    unsigned char i, best = 0, min_t = 255;
    for (i = 0; i < MAX_BRAMBLES; i++) {
        if (br_tmr[i] == 0) { best = i; break; }
        if (br_tmr[i] < min_t) { min_t = br_tmr[i]; best = i; }
    }
    if (br_tmr[best] == 0) br_active_cnt++;
    br_x[best] = bx;
    br_y[best] = by;
    br_tmr[best] = 180;
    br_owner[best] = owner;
}

static void demo_ko_b2(unsigned char k) {
    p_alive[k] = 0;
    p_aitmr[k] = 36;
    p_py[k] = 170;
    p_vx[k] = 0;
    p_vy[k] = 0;
    p_draw[k] = 0;
    p_duck[k] = 0;
    p_ground[k] = 1;
    spawn_particle(p_px[k] + 2, 172, SPR_PUFF_L, k);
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
                if (p_alive[k] && p_ammo[k] < 3 && ABS_DIFF_LT(p_px[k] + 6, a_px[i], 12) && p_py[k] >= 158) {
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

        if (ax < 14 || ax > 240 || ay < 130) {
            a_state[i] = ARROW_FREE;
            spawn_particle(ax - 3, ay - 3, SPR_PUFF_S, a_owner[i]);
            continue;
        }
        if (ay >= 182) {
            a_state[i] = ARROW_STUCK;
            a_py[i] = 180;
            a_age[i] = 0;
            a_vx[i] = 0;
            a_vy[i] = 0;
            spawn_particle(ax - 3, 176, SPR_PUFF_S, a_owner[i]);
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
                p_py[i] = 169;
                p_vy[i] = -5;
                p_ground[i] = 0;
                p_vx[i] = (i & 1) ? -1 : 1;
                p_facing[i] = (p_vx[i] < 0) ? 1 : 0;
                spawn_particle(p_px[i] + 2, 170, SPR_PUFF_S, i);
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
                ABS_DIFF_LT(a_px[k], p_px[i] + 6, 26) && a_py[k] >= 158) {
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
                if (p_py[tgt] < 160) p_aim[i] = p_facing[i] ? DIR_NW : DIR_NE;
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
                        spawn_particle(p_px[i] + 2, 176, SPR_PUFF_S, i);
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
            if (p_py[i] < 134) { p_py[i] = 134; p_vy[i] = 1; }
            if (p_py[i] >= 170) {
                p_py[i] = 170;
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
    zp_sx = (sx); \
    zp_sy = (sy); \
    zp_st = (tile); \
    zp_sa = (attr); \
    fast_spr(); \
} while (0)

/* Fixed PRG3: bank 2's own rodata is full (level RLE), and fixed-bank
   lookups are safe from any bank. */
#pragma rodata-name (push, "RODATA")
static const unsigned char aim_px_ox2[8] = { 15, 12, 2, 248, 245, 248, 2, 12 };
static const unsigned char aim_px_oy2[8] = { 3, 249, 246, 249, 3, 13, 16, 13 };
static const unsigned char aim_tile2[8] = {
    SPR_AIM_R, SPR_AIM_UR, SPR_AIM_U, SPR_AIM_UR,
    SPR_AIM_R, SPR_AIM_UR, SPR_AIM_U, SPR_AIM_UR
};
static const unsigned char aim_flip2[8] = {
    0, 0, 0, OAM_FLIP_H,
    OAM_FLIP_H, OAM_FLIP_H | OAM_FLIP_V, OAM_FLIP_V, OAM_FLIP_V
};
static const unsigned char pup_tiles2[9] = {
    0, SPR_PUP_SHIELD, SPR_PUP_WINGS, SPR_PUP_BOMB, SPR_PUP_BOLT,
    SPR_PUP_RICOCHET, SPR_PUP_DRILL, SPR_PUP_BRAMBLE, SPR_PUP_CLOAK
};
static const unsigned char pup_pals2[9] = { 0, 1, 0, 0, 3, 1, 3, 2, 1 };
#pragma rodata-name (pop)

#define d_idx zp_i
static unsigned char d_px, d_py, d_sx, d_sy, d_base, d_attr, d_d, d_alive, d_draw;

static void draw_archer_oam_b2(void) {
    d_px = p_px[d_idx];
    d_py = p_py[d_idx];
    d_sx = d_px - PLR_OX;
    d_sy = d_py - (PLR_OY + 1);
    d_attr = d_idx;
    d_alive = p_alive[d_idx];
    d_draw = p_draw[d_idx];

    if (!d_alive) {
        if (game_state == STATE_ROUND_END || game_state == STATE_MATCH_END || game_state == STATE_TITLE) {
            d_base = SPR_DEAD;
        } else {
            return;
        }
    } else {
        if (p_invuln[d_idx] > 0 && (frame_cnt & 2)) return;
        if (p_cloak[d_idx] > 0 && !d_draw && (((frame_cnt ^ d_idx) & 7) != 0)) return;

        if ((game_state == STATE_MATCH_END &&
             ((game_mode == MODE_ADVENTURE) ? adv.clear :
              ((game_mode == MODE_TEAMS) ? ((d_idx & 1) == winner_id) : (d_idx == winner_id)))) ||
            (game_mode == MODE_ADVENTURE && adv.clear)) {
            d_base = SPR_WIN;
        } else if (game_mode == MODE_ADVENTURE && p_invuln[d_idx] > 55) {
            d_base = SPR_WALL;
        } else if (d_draw) {
            unsigned char aim = p_aim[d_idx];
            d_base = (aim == DIR_N || aim == DIR_NE || aim == DIR_NW) ? SPR_DRAW_UP : SPR_DRAW;
        } else if (p_duck[d_idx]) {
            d_base = SPR_DUCK;
        } else if (!p_ground[d_idx]) {
            d_base = p_wall[d_idx] ? SPR_WALL : SPR_JUMP;
        } else if (p_vx[d_idx] != 0) {
            d_base = (p_anim[d_idx] & 8) ? SPR_RUN1 : SPR_RUN2;
        } else {
            d_base = SPR_IDLE;
        }
    }

    if (p_facing[d_idx]) d_attr |= OAM_FLIP_H;
    zp_sx = d_sx;
    zp_sy = d_sy;
    zp_st = d_base;
    zp_sa = d_attr;
    fast_archer_oam();

    if (d_alive) {
        if (p_catch[d_idx] > 0) {
            d_d = (p_catch[d_idx] & 4) ? SPR_CATCH1 : SPR_CATCH2;
            zp_sx = d_sx; zp_sx += 4;
            zp_sy = d_sy; zp_sy += 3;
            zp_st = d_d;
            zp_sa = d_idx;
            fast_spr();
        }

        if (p_ammo[d_idx] > 0) {
            d_d = p_aim[d_idx];
            zp_sx = d_px; zp_sx += aim_px_ox2[d_d];
            zp_sy = d_py; zp_sy += aim_px_oy2[d_d];
            if (d_draw) {
                zp_st = aim_tile2[d_d];
                zp_sa = d_idx | aim_flip2[d_d];
            } else {
                zp_st = SPR_AIM_DOT;
                zp_sa = d_idx;
            }
            fast_spr();
        }

        if (p_shield[d_idx] && (!p_wings[d_idx] || (frame_cnt & 4))) {
            zp_sx = d_sx; zp_sx += 10;
            zp_sy = d_sy; zp_sy += 2;
            zp_st = SPR_PUP_SHIELD;
            zp_sa = 1;
            fast_spr();
        } else if (p_wings[d_idx]) {
            zp_sx = d_sx; zp_sx += 10;
            zp_sy = d_sy; zp_sy += 2;
            zp_st = SPR_PUP_WINGS;
            zp_sa = 2;
            fast_spr();
        }

        if (game_state == STATE_MATCH_END &&
            ((game_mode == MODE_TEAMS) ? ((d_idx & 1) == winner_id) : (d_idx == winner_id))) {
            zp_sx = d_sx; zp_sx += 4;
            zp_sy = d_sy; zp_sy -= 9;
            zp_st = SPR_CROWN;
            zp_sa = 3;
            fast_spr();
        }
    }
}

static void draw_world_oam_b2(void) {
    unsigned char i;
    d_d = (frame_cnt & 8) ? 1 : 0;
    if (pup_type[0]) {
        zp_sx = pup_x[0];
        zp_sy = pup_y[0]; if (d_d) zp_sy--;
        zp_st = pup_tiles2[pup_type[0]];
        zp_sa = pup_pals2[pup_type[0]];
        fast_spr();
    } else if (pup_tmr[0] > 0 && pup_tmr[0] < 32) {
        PUT_SPR2(pup_x[0], pup_y[0], SPR_CHEST, 3);
    }
    if (pup_type[1]) {
        zp_sx = pup_x[1];
        zp_sy = pup_y[1]; if (d_d) zp_sy--;
        zp_st = pup_tiles2[pup_type[1]];
        zp_sa = pup_pals2[pup_type[1]];
        fast_spr();
    } else if (pup_tmr[1] > 0 && pup_tmr[1] < 32) {
        PUT_SPR2(pup_x[1], pup_y[1], SPR_CHEST, 3);
    }

    if (br_active_cnt > 0) {
        for (i = 0; i < MAX_BRAMBLES; i++) {
            if (br_tmr[i] > 0) {
                PUT_SPR2(br_x[i], br_y[i], SPR_BRAMBLE, 2);
            }
        }
    }

    if (ot_active) {
        for (i = 0; i < MAX_GHOSTS; i++) {
            if (gh_active[i]) {
                PUT_SPR2(gh_x[i], gh_y[i], SPR_GHOST, (frame_cnt & 4) ? 0 : 2);
            }
        }
    }

    if (game_mode == MODE_TRIALS) {
        for (i = 0; i < MAX_TARGETS; i++) {
            if (tr_alive[i]) {
                PUT_SPR2((unsigned char)(tr_x[i] - 4), (unsigned char)(tr_y[i] - 4), SPR_TARGET, (frame_cnt & 8) ? 0 : 3);
            }
        }
    }

    d_base = (frame_cnt & 4) ? SPR_SHURIKEN1 : SPR_SHURIKEN2;
    if (h_active[0]) {
        PUT_SPR2(h_x[0], h_y[0], d_base, 0);
    }
    if (h_active[1]) {
        PUT_SPR2(h_x[1], h_y[1], d_base, 0);
    }
}

static const unsigned char adv_arr_tile2[8] = {
    SPR_ARROW_R, SPR_ARROW_UR, SPR_ARROW_U, SPR_ARROW_UR,
    SPR_ARROW_R, SPR_ARROW_UR, SPR_ARROW_U, SPR_ARROW_UR
};

/* 8 bosses share 4 sengoku metasprite pairs (PT1 0x60-0xDF is full), so the
   base tile is indexed by BOSS_FAMILY; only the palette row is per boss. */
static const unsigned char adv_boss_base2[4] = {
    SPR_BOSS_TENGU_F0, SPR_BOSS_SHOGUN_F0, SPR_BOSS_OROCHI_F0, SPR_BOSS_TAMAMO_F0
};
static const unsigned char adv_boss_pal2[8] = { 0, 0, 2, 3, 1, 3, 1, 2 };

/* 16-way Yuki-Onna ice shard tile & OAM attribute LUTs (Pal 1: Cobalt/White). */
static const unsigned char yuki_shard_tile2[16] = {
    SPR_ICE_SHARD_H, SPR_ICE_SHARD_D, SPR_ICE_SHARD_D, SPR_ICE_SHARD_D,
    SPR_ICE_SHARD_V, SPR_ICE_SHARD_D, SPR_ICE_SHARD_D, SPR_ICE_SHARD_D,
    SPR_ICE_SHARD_H, SPR_ICE_SHARD_D, SPR_ICE_SHARD_D, SPR_ICE_SHARD_D,
    SPR_ICE_SHARD_V, SPR_ICE_SHARD_D, SPR_ICE_SHARD_D, SPR_ICE_SHARD_D
};
static const unsigned char yuki_shard_attr2[16] = {
    1,
    1,
    1,
    1,
    1,
    1 | OAM_FLIP_H,
    1 | OAM_FLIP_H,
    1 | OAM_FLIP_H,
    1 | OAM_FLIP_H,
    1 | OAM_FLIP_H | OAM_FLIP_V,
    1 | OAM_FLIP_H | OAM_FLIP_V,
    1 | OAM_FLIP_H | OAM_FLIP_V,
    1 | OAM_FLIP_V,
    1 | OAM_FLIP_V,
    1 | OAM_FLIP_V,
    1 | OAM_FLIP_V
};

static void adv_draw_boss_spr_b2(unsigned int cam0) {
    unsigned int dx, sy;
    unsigned char bt, bf, atk, sa, base;
    if (!adv.boss_lock || !adv.boss_active || adv.boss_hp == 0) return;
    if (adv.boss_type == BOSS_GASHADOKURO) return; /* Full-height BG boss (CHR0 banks 6/7) */
    if (adv.boss_type == BOSS_OROCHI_FULL) {
        /* Full-screen BG boss (CHR0 9/10):
           Phase 0..1: 16x16 charge aura on active BG head.
           Phase 2..4: descending green-and-crimson neck/throat + 24x24 lunging/biting dragon head! */
        dx = adv.boss_x - cam0;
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
            /* Reuse static bank2 vars d_px..d_draw (0 bytes added to ADV_BSS) */
            d_px = (unsigned char)dx;
            d_py = (unsigned char)sy;
            d_attr = (orochi_cx < orochi_ox) ? OAM_FLIP_H : 0;
            d_base = (adv.boss_phase == 3) ? SPR_OROCHI_HEAD_BITE : SPR_OROCHI_HEAD_OPEN;
            sa = (unsigned char)(2 | d_attr);
            /* 1) Draw 24x24 (3x3) lunging (open jaws) or biting (clamped jaws) dragon head */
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
            /* Open-jaw crimson gullet/throat interior */
            if (adv.boss_phase != 3 && spr_idx < 244) {
                zp_sx = (unsigned char)(d_px + (d_attr ? 6 : 10));
                zp_sy = (unsigned char)(d_py + 11);
                zp_st = SPR_OROCHI_MAW;
                zp_sa = d_attr;
                fast_spr();
            }
            /* 2) Sinuous green & crimson-ribbed neck/throat in pure 8-bit steps (start at bt=1 behind skull) */
            d_sx = (unsigned char)(orochi_cx + (d_attr ? 6 : -6));
            d_sy = (unsigned char)(orochi_cy - 2);
            d_alive = (unsigned char)(((signed int)orochi_ox - (signed int)d_sx) >> 3); /* signed 8-bit dx/8 */
            d_draw = (unsigned char)(((signed int)orochi_oy - (signed int)d_sy) >> 3);  /* signed 8-bit dy/8 */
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
        return;
    }
    if (adv.boss_inv > 0 && (frame_cnt & 2)) return;
    dx = adv.boss_x - cam0;
    if (dx >= 224) return;
    sy = adv.boss_y - adv.cam_y;
    if (sy >= 224) return;
    if (adv.boss_type == BOSS_NUREONNA) {
        if ((adv.boss_phase == 0 || (adv.boss_phase == 2 && orochi_tx < 232 && orochi_ty < 216)) && spr_idx < 200) {
            zp_sx = (unsigned char)((adv.boss_phase == 0 ? (unsigned char)dx : orochi_tx) + 8);
            zp_sy = (unsigned char)((adv.boss_phase == 0 ? (unsigned char)sy : orochi_ty) + 8);
            zp_st = SPR_NURE_HOLE;
            zp_sa = (unsigned char)(1 | ((frame_cnt & 4) ? OAM_FLIP_H : 0));
            fast_archer_oam();
        }
        if (adv.boss_phase == 0) return;
        base = orochi_ox;
        atk = 0;
        sa = orochi_oy;
    } else if (adv.boss_type == BOSS_ONI) {
        /* Oni: 8 poses in CHR1 bank 4 (0x60 idle, 0x70..0x90 walk, 0xA0 jump, 0xB0 fall, 0xC0 windup, 0xD0 slam) */
        if (adv.boss_phase == 1)      base = SPR_BOSS_ONI_WIND;
        else if (adv.boss_phase == 2) base = SPR_BOSS_ONI_SLAM;
        else if (adv.boss_phase == 3) base = (adv.boss_vy <= 0) ? SPR_BOSS_ONI_JUMP : SPR_BOSS_ONI_FALL;
        else if (adv.boss_vx != 0) {
            unsigned char wf = (unsigned char)((frame_cnt >> 3) & 3);
            if (wf == 3) wf = 1;
            base = (unsigned char)(SPR_BOSS_ONI_W1 + (wf << 4));
        } else {
            base = SPR_BOSS_ONI_IDLE;
        }
        atk = 0;
        sa = 0; /* Crimson red Oni + cream/gold horns, loincloth & spiked club */
        if (adv.boss_dir) sa |= OAM_FLIP_H;
    } else if (adv.boss_type == BOSS_TSUCHIGUMO) {
        /* Tsuchigumo: 3-frame leg walk animation while dangling (phase 0), web-spit pose (phase 1) */
        if (adv.boss_phase != 0) {
            base = SPR_BOSS_TSUCHI_ATK;
            atk = 0;
        } else {
            /* 3-frame walk cycle (0, 1, 2) without pulling modulo into FIXED */
            unsigned char wf = (unsigned char)((frame_cnt >> 3) & 3);
            if (wf == 3) wf = 1; /* smooth 0 -> 1 -> 2 -> 1 scuttle */
            base = SPR_BOSS_TSUCHI_W0;
            atk = (unsigned char)(wf << 4);
        }
        sa = 3; /* Golden-amber spider body + white fangs & eye glints */
    } else if (adv.boss_type == BOSS_YUKIONNA) {
        /* Yuki-Onna: moving pose while floating (phase 0), ice-shards pose while casting (phase 1) */
        base = SPR_BOSS_YUKI_F0;
        atk = (adv.boss_phase != 0) ? 0x10 : 0;
        sa = 1; /* Cobalt Blue + Pure White + Black */
        if (!adv.boss_dir) sa |= OAM_FLIP_H;
    } else if (adv.boss_type == BOSS_TAMAMO || adv.boss_type == BOSS_YUKIMURA) {
        /* 9-Tailed Fox (CHR1 bank 8): running, jumping, Kitsunebi fireballs, dedicated tail whip */
        if (adv.boss_phase == 2) {
            if (adv.boss_tmr > 20)      base = SPR_BOSS_FOX_WHIP1;
            else if (adv.boss_tmr > 12) base = SPR_BOSS_FOX_WHIP2;
            else                        base = SPR_BOSS_FOX_WHIP3;
        } else if (adv.boss_phase == 1) {
            if (adv.boss_tmr >= 20)      base = SPR_BOSS_FOX_SGND;
            else if (adv.boss_tmr <= 14 && !adv.boss_gnd) base = SPR_BOSS_FOX_SAIR;
            else if (!adv.boss_gnd)      base = (adv.boss_vy <= 0) ? SPR_BOSS_FOX_JUP : SPR_BOSS_FOX_JDN;
            else                         base = SPR_BOSS_FOX_SGND;
        } else {
            if (!adv.boss_gnd) base = (adv.boss_vy <= 0) ? SPR_BOSS_FOX_JUP : SPR_BOSS_FOX_JDN;
            else               base = (frame_cnt & 4) ? SPR_BOSS_FOX_R1 : SPR_BOSS_FOX_R2;
        }
        atk = 0;
        sa = 1; /* Midnight Cobalt Blue + Pure White tail tips & Kitsunebi + Black */
        if (adv.boss_dir) sa |= OAM_FLIP_H;
    } else {
        bt = (unsigned char)(adv.boss_type & 7);   /* palette row */
        bf = (unsigned char)BOSS_FAMILY(adv.boss_type);  /* metasprite pair */
        base = adv_boss_base2[bf];
        atk = (adv.boss_phase == 1 || adv.boss_tmr < 14 || (frame_cnt & 16)) ? 0x10 : 0;
        sa = adv_boss_pal2[bt];
        if (bf == BOSS_SHOGUN && adv.boss_phase == 1 && (frame_cnt & 4)) sa = 3;
        if (!adv.boss_dir) sa |= OAM_FLIP_H;
    }
    zp_sx = (unsigned char)dx;
    zp_sy = (unsigned char)sy;
    zp_st = (unsigned char)(base + atk);
    zp_sa = sa;
    fast_adv_boss_oam();

    if ((adv.boss_type == BOSS_TAMAMO || adv.boss_type == BOSS_YUKIMURA) &&
        adv.boss_phase == 2 && adv.boss_tmr <= 12 && spr_idx < 216) {
        /* Draw 24x16 extended tail whip tip + electric spark (3x2 sprites) in front of fox */
        zp_sa = sa;
        for (zp_i = 0; zp_i < 3; zp_i++) {
            unsigned int wx = adv.boss_dir ? (dx - 8 - ((unsigned int)zp_i << 3))
                                           : (dx + 32 + ((unsigned int)zp_i << 3));
            if (wx >= 248U) continue;
            zp_sx = (unsigned char)wx;
            zp_sy = (unsigned char)(sy + 12);
            zp_st = (unsigned char)(SPR_FOX_WHIP_TIP + zp_i);
            fast_spr();
            zp_sy = (unsigned char)(sy + 20);
            zp_st = (unsigned char)(SPR_FOX_WHIP_TIP + 3 + zp_i);
            fast_spr();
        }
    }

    if (adv.boss_type == BOSS_TSUCHIGUMO && (unsigned char)sy > ((adv.rows > 26) ? 0 : 24)) {
        /* Draw vertical spider silk thread from spider top upward to ceiling,
           reserving OAM headroom (spr_idx < 196) so player/arrows/webs never wrap OAM_BUF. */
        unsigned char y_min = (adv.rows > 26) ? 0 : 24;
        unsigned char wy = (unsigned char)sy;
        unsigned char si = 0;
        while (wy >= (unsigned char)(y_min + 8) && spr_idx < 196) {
            wy -= 8;
            zp_sx = (unsigned char)(dx + 12);
            zp_sy = wy;
            zp_st = (si & 1) ? SPR_WEB_STR1 : SPR_WEB_STR0;
            zp_sa = 1; /* Pure white + pale silk blue */
            fast_spr();
            si++;
        }
        if (wy > y_min && spr_idx < 196) {
            zp_sx = (unsigned char)(dx + 12);
            zp_sy = y_min;
            zp_st = (si & 1) ? SPR_WEB_STR1 : SPR_WEB_STR0;
            zp_sa = 1;
            fast_spr();
        }
    }
}

static void adv_draw_arrows_part_b2(unsigned int cam0) {
    unsigned char i = (unsigned char)(frame_cnt & 7), k, sx8;
    (void)cam0;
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
                if (adv.boss_type == BOSS_OROCHI_FULL || adv.boss_type == BOSS_NUREONNA) {
                    /* 16x16 boss blast (Orochi: 4 elements; Nure-onna: crimson-gold fireball) */
                    if (spr_idx < 216) {
                        zp_sx = (sx8 >= 4) ? (unsigned char)(sx8 - 4) : 0;
                        zp_sy = (unsigned char)(a_py[i] - 8);
                        if (adv.boss_type == BOSS_NUREONNA) {
                            zp_st = SPR_NURE_FIRE;
                            zp_sa = (unsigned char)((frame_cnt & 4) ? OAM_FLIP_H : 0);
                        } else {
                            zp_st = (unsigned char)(SPR_OROCHI_FIRE + ((a_kind[i] & 3) << 2));
                            zp_sa = (unsigned char)((a_kind[i] & 3) | ((frame_cnt & 4) ? OAM_FLIP_H : 0));
                        }
                        fast_archer_oam();
                    }
                    continue;
                }
                if (adv.boss_type == BOSS_TAMAMO || adv.boss_type == BOSS_YUKIMURA) {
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
            zp_st = SPR_FIREBALL;
            zp_sa = (frame_cnt & 2) ? 0 : 3;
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
            unsigned char srot = (unsigned char)(frame_cnt % MAX_ADV_ENEMIES);
            for (k = 0; k < MAX_ADV_ENEMIES; k++) {
                unsigned char t, d;
                if (spr_idx >= 220) break;
                i = (unsigned char)(k + srot);
                if (i >= MAX_ADV_ENEMIES) i -= MAX_ADV_ENEMIES;
                t = adv.en_type[i];
                if (t == EN_NONE) continue;
                zp_sx = (unsigned char)(adv.en_x[i] >> 4);
                zp_sy = (unsigned char)(adv.en_y[i] >> 4);
                if (adv.boss_type == BOSS_ONI) {
                    if (t == 1) {
                        /* 16x16 Club Smash Ground Wave alternating between 3 sprites (0xEE, 0xF2, 0xF6) */
                        if (spr_idx >= 208) continue;
                        d = adv.en_hp[i];
                        if (d >= 3) d = 0;
                        zp_st = (unsigned char)(SPR_ONI_WAVE0 + (d << 2));
                        zp_sa = (unsigned char)(3 | ((adv.en_vx[i] > 0) ? OAM_FLIP_H : 0));
                        fast_archer_oam();
                        continue;
                    }
                    zp_st = SPR_ONI_ROCK;
                    zp_sa = (unsigned char)(3 | (((frame_cnt + i) & 4) ? OAM_FLIP_H : 0) | (((frame_cnt + i) & 8) ? OAM_FLIP_V : 0));
                } else if (adv.boss_type == BOSS_TSUCHIGUMO) {
                    zp_st = SPR_SPIDER_WEB;
                    zp_sa = (unsigned char)(1 | (((frame_cnt + i) & 4) ? OAM_FLIP_H : 0) | (((frame_cnt + i) & 8) ? OAM_FLIP_V : 0));
                } else {
                    d = (unsigned char)((t - 1) & 15);
                    zp_st = yuki_shard_tile2[d];
                    zp_sa = yuki_shard_attr2[d];
                }
                fast_spr();
            }
        }
        fast_particles_oam();
        return;
    }
    for (i = 0; i < MAX_PARTICLES; i++) {
        if (pt_tmr[i] == 0) continue;
        if (pt_y[i] >= 232) continue;
        /* pt_x cached in adv_step_b1; avoids a 16-bit subtract per particle. */
        if (pt_x[i] >= 248) continue;
        zp_sx = pt_x[i];
        zp_sy = pt_y[i];
        zp_st = pt_tile[i];
        zp_sa = pt_pal[i];
        fast_spr();
    }
}

static void adv_render_sprites_b2(void) {
    unsigned char i, st, sa, ph;
    unsigned int cam0 = adv.cam_x, cam1 = adv.cam_y, dx;
    unsigned char tall = (adv.rows > 26);

    if (game_state == STATE_PAUSED) {
        /* Keep Sprite 0 active for HUD split while hiding gameplay sprites behind banner */
        PUT_SPR2(8, 15, SPR_S0_HIT, 0x23);
        return;
    }
    if (game_state != STATE_PLAY && game_state != STATE_ROUND_IN) {
        return;
    }

    /* Sprite 0: invisible behind-BG trigger bar on scanline 20 (TILE_DIVIDER) for split().
       Tall stages scroll the full screen and draw the HUD as sprites instead. */
    if (!tall) PUT_SPR2(8, 15, SPR_S0_HIT, 0x23);
    else bank_adv_hud();

    d_idx = 0;
    /* Rotate OAM priority across Player/Boss/Arrows (4-phase) for 8-sprites/scanline fairness */
    ph = frame_cnt & 3;
    if (ph == 0) {
        if (p_active[0]) draw_archer_oam_b2();
        adv_draw_boss_spr_b2(cam0);
        adv_draw_arrows_part_b2(cam0);
    } else if (ph == 1) {
        adv_draw_arrows_part_b2(cam0);
        adv_draw_boss_spr_b2(cam0);
        if (p_active[0]) draw_archer_oam_b2();
    } else if (ph == 2) {
        adv_draw_boss_spr_b2(cam0);
        if (p_active[0]) draw_archer_oam_b2();
        adv_draw_arrows_part_b2(cam0);
    } else {
        adv_draw_arrows_part_b2(cam0);
        if (p_active[0]) draw_archer_oam_b2();
        adv_draw_boss_spr_b2(cam0);
    }

    if (adv.boss_lock) return;

    /* Mid-level Checkpoint Flagpoles (chk1 + optional chk2) */
    if (adv.chk_x) {
        dx = adv.chk_x - cam0;
        if (dx < 248) {
            unsigned int sy = tall ? (adv.chk_y - cam1) : adv.chk_y;
            if (sy >= 12 && sy < 224) {
                unsigned char cx = (unsigned char)dx;
                unsigned char cys = (unsigned char)sy;
                unsigned char fhit = (unsigned char)(adv.chk_hit & 1);
                unsigned char f_y = fhit ? (unsigned char)(cys - 9 + adv.chk_anim) : (unsigned char)(cys + 5);
                st = fhit ? ((frame_cnt & 8) ? SPR_FLAG_0 : SPR_FLAG_1) : SPR_FLAG_0;
                sa = fhit ? 0 : 1;
                PUT_SPR2(cx, (unsigned char)(cys - 10), SPR_FLAG_TOP, 3);
                PUT_SPR2(cx, (unsigned char)(cys - 2),  SPR_FLAG_POLE, 3);
                PUT_SPR2(cx, (unsigned char)(cys + 6),  SPR_FLAG_POLE, 3);
                PUT_SPR2((unsigned char)(cx + 5), f_y, st, sa);
            }
        }
    }
    if (adv.chk2_x) {
        dx = adv.chk2_x - cam0;
        if (dx < 248) {
            unsigned int sy = tall ? (adv.chk2_y - cam1) : adv.chk2_y;
            if (sy >= 12 && sy < 224) {
                unsigned char cx = (unsigned char)dx;
                unsigned char cys = (unsigned char)sy;
                unsigned char fhit = (unsigned char)(adv.chk_hit & 2);
                unsigned char f_y = fhit ? (unsigned char)(cys - 9 + adv.chk_anim) : (unsigned char)(cys + 5);
                st = fhit ? ((frame_cnt & 8) ? SPR_FLAG_0 : SPR_FLAG_1) : SPR_FLAG_0;
                sa = fhit ? 0 : 1;
                PUT_SPR2(cx, (unsigned char)(cys - 10), SPR_FLAG_TOP, 3);
                PUT_SPR2(cx, (unsigned char)(cys - 2),  SPR_FLAG_POLE, 3);
                PUT_SPR2(cx, (unsigned char)(cys + 6),  SPR_FLAG_POLE, 3);
                PUT_SPR2((unsigned char)(cx + 5), f_y, st, sa);
            }
        }
    }

    /* Enemies (cull X before Y so offscreen enemies skip Y math completely) */
    d_base = (unsigned char)(frame_cnt & 12); /* 0, 4, 8, 12: 4-frame 16x16 tile offset */
    for (i = 0; i < MAX_ADV_ENEMIES; i++) {
        unsigned char et = adv.en_type[i];
        if (et == EN_NONE) continue;
        dx = adv.en_x[i] - cam0;
        if (dx >= 248) continue;
        if (tall) {
            unsigned int esy = adv.en_y[i] - cam1;
            if (esy >= 224) continue;
            zp_sy = (unsigned char)esy;
        } else {
            zp_sy = (unsigned char)adv.en_y[i];
        }
        if (et <= EN_BAT) {
            /* Wanyudo (EN_SLIME: 0x60..0x6C) & Flying Tengu (EN_BAT: 0x70..0x7C) — 16x16 hero-sized */
            zp_sx = (unsigned char)((unsigned char)dx - 4);
            if (zp_sx < 240 && spr_idx < 240) {
                if (et == EN_SLIME) {
                    zp_sy -= 8;
                    zp_st = (unsigned char)(SPR_WANYUDO_0 + d_base);
                } else {
                    zp_sy -= 4;
                    zp_st = (unsigned char)(SPR_TENGU_EN_0 + d_base);
                }
                zp_sa = (adv.en_vx[i] >= 0) ? OAM_FLIP_H : 0;
                fast_archer_oam();
            }
            continue;
        } else {
            st = (adv.en_tmr[i] < 18) ? SPR_SENTRY2 : SPR_SENTRY1;
            sa = (adv.px < adv.en_x[i]) ? OAM_FLIP_H : 0;
        }
        zp_sx = (unsigned char)dx; zp_st = st; zp_sa = sa;
        fast_spr();
    }

    /* Pickups (cull X first) */
    d_d = (frame_cnt & 8) ? 1 : 0;
    for (i = 0; i < MAX_ADV_PUPS; i++) {
        unsigned char pt = adv.ap_type[i];
        if (pt == PUP_NONE) continue;
        dx = adv.ap_x[i] - cam0;
        if (dx >= 248) continue;
        if (tall) {
            unsigned int psy = adv.ap_y[i] - cam1;
            if (psy >= 224) continue;
            zp_sy = (unsigned char)(psy - d_d);
        } else {
            zp_sy = (unsigned char)(adv.ap_y[i] - d_d);
        }
        if (pt == PUP_HEART) {
            st = SPR_HEART;
            sa = 0;
        } else {
            st = pup_tiles2[pt];
            sa = pup_pals2[pt];
        }
        zp_sx = (unsigned char)dx; zp_st = st; zp_sa = sa;
        fast_spr();
    }

    /* Moving Sawblades (1) & rotating single-ball Firebars (tip ball only;
       reuses dx/ph, no new locals) */
    st = (frame_cnt & 4) ? SPR_SHURIKEN1 : SPR_SHURIKEN2;
    for (i = 0; i < MAX_ADV_HAZARDS; i++) {
        if (!adv.ah_active[i]) continue;
        if (adv.ah_active[i] == HZ_SAW) {
            dx = adv.ah_x[i] - cam0;
            if (dx >= 248) continue;
            if (tall) {
                unsigned int hsy = adv.ah_y[i] - cam1;
                if (hsy >= 224) continue;
                zp_sy = (unsigned char)hsy;
            } else {
                zp_sy = (unsigned char)adv.ah_y[i];
            }
            zp_sx = (unsigned char)dx; zp_st = st; zp_sa = 0;
            fast_spr();
        } else {
            /* Rotating fireball: cull offscreen pivot X before fb_off Y math */
            if ((unsigned int)(adv.ah_minx[i] + 32 - cam0) >= 312) continue;
            ph = (unsigned char)((adv.ah_maxx[i] + (fb_tick[i] >> 3)) & 31);
            dx = adv.ah_minx[i] - cam0 + (unsigned int)fb_off[ph] - 4;
            if (dx >= 244) continue;
            { unsigned int fsy = (unsigned int)((int)adv.ah_y[i] + fb_off[(unsigned char)((ph + 8) & 31)] - 4) - cam1;
            if (fsy < 232) {
                zp_sx = (unsigned char)dx;
                zp_sy = (unsigned char)fsy;
                zp_st = SPR_FIREBALL;
                zp_sa = 0;
                fast_spr();
            } }
        }
    }
}

void render_sprites_b2(void) {
    static unsigned char prev_spr = 0;
    unsigned char i, rot;

    spr_idx = 0;

    if (game_state == STATE_SPLASH || game_state == STATE_MENU) {
        oam_hide_rest(0);
        prev_spr = 0;
        return;
    }

    if (game_mode == MODE_ADVENTURE && game_state != STATE_TITLE) {
        adv_render_sprites_b2();
        i = spr_idx;
        while (i < prev_spr) {
            OAM_BUF[i] = 0xFF;
            i += 4;
        }
        prev_spr = spr_idx;
        return;
    }

    /* Use a local rotation base (draw_archer_oam_b2 overwrites static d_base) and
       alternate player vs. arrow/world OAM order each frame for 8-sprites/scanline fairness */
    rot = frame_cnt & 3;
    if (frame_cnt & 1) {
        fast_arrows_oam();
        if (game_state != STATE_TITLE) draw_world_oam_b2();
        for (i = 0; i < MAX_PLAYERS; i++) {
            d_idx = (rot + i) & 3;
            if (p_active[d_idx]) draw_archer_oam_b2();
        }
    } else {
        for (i = 0; i < MAX_PLAYERS; i++) {
            d_idx = (rot + i) & 3;
            if (p_active[d_idx]) draw_archer_oam_b2();
        }
        fast_arrows_oam();
        if (game_state != STATE_TITLE) draw_world_oam_b2();
    }

    fast_particles_oam();

    i = spr_idx;
    while (i < prev_spr) {
        OAM_BUF[i] = 0xFF;
        i += 4;
    }
    prev_spr = spr_idx;
}
