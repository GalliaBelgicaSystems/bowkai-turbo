#include "game.h"
#include "sfx.h"

/* Bank 2: Powerups, Brambles, Overtime Ghosts, OAM Sprite Builder, Stats/Awards */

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
                                ABS_DIFF_LT(p_px[k] + 6, br_x[i], 10) &&
                                ABS_DIFF_LT(p_py[k] + 7, br_y[i], 10)) {
                                b2_kill_mask |= (unsigned char)(1 << k);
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
                if ((frame_cnt & 30) == 0) {
                    for (k = 0; k < MAX_PLAYERS; k++) {
                        if (p_active[k] && !p_alive[k] && (i == 0 || k != 0)) {
                            gh_active[i] = 1;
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
                        ABS_DIFF_LT(p_px[k] + 4, gh_x[i], 10) &&
                        ABS_DIFF_LT(p_py[k] + 5, gh_y[i], 10)) {
                        b2_kill_mask |= (unsigned char)(1 << k);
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

void spawn_bramble_b2(unsigned char bx, unsigned char by) {
    unsigned char i, best = 0, min_t = 255;
    for (i = 0; i < MAX_BRAMBLES; i++) {
        if (br_tmr[i] == 0) { best = i; break; }
        if (br_tmr[i] < min_t) { min_t = br_tmr[i]; best = i; }
    }
    if (br_tmr[best] == 0) br_active_cnt++;
    br_x[best] = bx;
    br_y[best] = by;
    br_tmr[best] = 180;
}

void build_match_award_b2(char *out) {
    unsigned char i, best_c = 0, ci = 0, best_s = 0, si = 0, best_k = 0, ki = 0, best_sh = 0, shi = 0;
    const char *tag = "SURVIVOR";
    unsigned char pid = 0;
    for (i = 0; i < MAX_PLAYERS; i++) {
        if (!p_active[i]) continue;
        if (stat_catches[i] > best_c) { best_c = stat_catches[i]; ci = i; }
        if (stat_stomps[i] > best_s)  { best_s = stat_stomps[i];  si = i; }
        if (stat_kills[i] > best_k)   { best_k = stat_kills[i];   ki = i; }
        if (stat_shots[i] > best_sh)  { best_sh = stat_shots[i]; shi = i; }
    }
    if (best_s > 0)       { pid = si; tag = "STOMPER"; }
    else if (best_c > 0)  { pid = ci; tag = "CATCH KING"; }
    else if (best_k > 0)  { pid = ki; tag = "SHARPSHOOTER"; }
    else if (best_sh > 0) { pid = shi; tag = "TRIGGER HAPPY"; }

    out[0] = 'P'; out[1] = '1' + pid; out[2] = ':'; out[3] = ' ';
    for (i = 0; tag[i]; i++) out[4 + i] = tag[i];
    out[4 + i] = '\0';
}

/* Sprite rendering (moved cleanly to BANK2; all fast_* helpers reside in fixed PRG3) */
#define PUT_SPR2(sx, sy, tile, attr) do { \
    zp_sx = (sx); \
    zp_sy = (sy); \
    zp_st = (tile); \
    zp_sa = (attr); \
    fast_spr(); \
} while (0)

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
static const unsigned char pup_pals2[9] = { 0, 1, 2, 0, 3, 1, 3, 2, 0 };

#define d_idx zp_i
static unsigned char d_px, d_py, d_sx, d_sy, d_base, d_attr, d_d;

static void draw_archer_oam_b2(void) {
    if (!p_active[d_idx]) return;

    d_px = p_px[d_idx];
    d_py = p_py[d_idx];
    d_sx = d_px - PLR_OX;
    d_sy = d_py - (PLR_OY + 1);
    d_attr = d_idx;

    if (!p_alive[d_idx]) {
        if (game_state == STATE_ROUND_END || game_state == STATE_MATCH_END) {
            d_base = SPR_DEAD;
        } else {
            return;
        }
    } else {
        if (p_invuln[d_idx] > 0 && (frame_cnt & 2)) return;
        if (p_cloak[d_idx] > 0 && !p_draw[d_idx] && (((frame_cnt + d_idx) & 7) != 0)) return;
        if (p_duck[d_idx]) d_sy += 2;

        if (p_draw[d_idx]) {
            d_base = SPR_DRAW;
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

    if (p_alive[d_idx]) {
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
            if (p_draw[d_idx]) {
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

        if (game_state == STATE_MATCH_END && d_idx == winner_id) {
            zp_sx = d_sx; zp_sx += 4;
            zp_sy = d_sy; zp_sy -= 9;
            zp_st = SPR_CROWN;
            zp_sa = 3;
            fast_spr();
        }
    }
}

void render_sprites_b2(void) {
    static unsigned char prev_spr = 0;
    unsigned char i;

    spr_idx = 0;

    if (game_state == STATE_SPLASH || game_state == STATE_MENU) {
        oam_hide_rest(0);
        prev_spr = 0;
        return;
    }

    if (game_state == STATE_TITLE) {
        static const unsigned char tx[4] = { 24, 68, 172, 216 };
        static const unsigned char ta[4] = { 0, 0, OAM_FLIP_H, OAM_FLIP_H };
        for (i = 0; i < 4; i++) {
            d_d = (((frame_cnt >> 5) + i) & 3) == 0;
            zp_sx = tx[i];
            zp_sy = 167;
            zp_st = d_d ? SPR_DRAW : SPR_IDLE;
            zp_sa = i | ta[i];
            fast_archer_oam();
            if (d_d) {
                PUT_SPR2((i < 2) ? (unsigned char)(tx[i] + 17) : (unsigned char)(tx[i] - 9), 169, SPR_AIM_R, i | ta[i]);
            }
        }
        oam_hide_rest(spr_idx);
        prev_spr = spr_idx;
        return;
    }

    d_base = frame_cnt & 3;
    for (i = 0; i < MAX_PLAYERS; i++) {
        d_idx = (d_base + i) & 3;
        if (p_active[d_idx]) draw_archer_oam_b2();
    }

    fast_arrows_oam();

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

    fast_particles_oam();

    i = spr_idx;
    while (i < prev_spr) {
        OAM_BUF[i] = 0xFF;
        i += 4;
    }
    prev_spr = spr_idx;
}
