#include "game.h"
#include "sfx.h"

/* Bank 1: Adventure Mode Runtime — Sidescrolling Parkour, 3-HP Combat, Enemies & End Bosses */

typedef char adv_state_fits[0x141 - sizeof(AdvState)];
/* Guard exact AdvState byte size (265B) matching offsets in tools/verify_rom.lua */
typedef char adv_state_sz_lo[1 + sizeof(AdvState) - 265];
typedef char adv_state_sz_hi[1 + 265 - sizeof(AdvState)];

static const signed char adv_dir_vx[8] = { 60,  42,   0, -42, -60, -42,  0, 42 };
static const signed char adv_dir_vy[8] = {  0, -42, -60, -42,   0,  42, 60, 42 };
static const signed char adv_dir_vx_t[8] = { 72,  51,   0, -51, -72, -51,  0, 51 };
static const signed char adv_dir_vy_t[8] = {  0, -51, -72, -51,   0,  51, 72, 51 };
static const signed char adv_dir_vx_b[8] = { 84,  59,   0, -59, -84, -59,  0, 59 };
static const signed char adv_dir_vy_b[8] = {  0, -59, -84, -59,   0,  59, 84, 59 };
static const unsigned char adv_dpad_aim[16] = {
    255,   DIR_N, DIR_S,  DIR_N,
    DIR_W, DIR_NW, DIR_SW, DIR_W,
    DIR_E, DIR_NE, DIR_SE, DIR_E,
    255,   DIR_N, DIR_S,  255
};
/* Boss AI family: Kenshin(4)&3=0 flies as Tengu, Nobunaga(5)&3=1 brawls as
   Shogun, Shingen(6)&3=2 hunts as Orochi, Yukimura(7)&3=3 duels as Tamamo —
   matching adv_boss_base2 art in bank2.c. IDs are numbered to make the
   plain & 3 work (see game.h); PRG1 has no room for a lookup table. */

unsigned char adv_c_cols, adv_c_lock, adv_c_bcol;

#define adv_col_at(wx, wy) (zp_sy = (unsigned char)(wy), fast_adv_col((unsigned int)(wx)))

static void adv_spawn_particle(unsigned int wx, unsigned char wy, unsigned char tile, unsigned char pal) {
    unsigned char i;
    for (i = 0; i < MAX_PARTICLES; i++) {
        if (pt_tmr[i] == 0) {
            pt_tmr[i] = 12;
            adv.pt_wx[i] = wx;
            pt_x[i] = (unsigned char)(wx - adv.cam_x);
            pt_y[i] = wy;
            pt_tile[i] = tile;
            pt_pal[i] = pal;
            return;
        }
    }
}

static void adv_hurt_player(unsigned char is_pit) {
    if (!p_alive[0]) return;
    if (!is_pit && p_invuln[0] > 0) return;

    if (!is_pit && p_shield[0]) {
        p_shield[0] = 0;
        p_invuln[0] = 45;
        p_vy[0] = -36;
        shake_tmr = 6;
        adv_spawn_particle(adv.px + 2, p_py[0] + 2, SPR_CATCH2, 1);
        play_sfx_b1(SFX_SHIELD);
        return;
    }

    adv.hits_taken++;
    if (adv.hp > 1) {
        adv.hp--;
        p_invuln[0] = 75;
        p_dash[0] = 0;
        p_draw[0] = 0;
        shake_tmr = 8;
        hud_dirty |= 0x01;
        adv_spawn_particle(adv.px + 2, p_py[0] + 2, SPR_PUFF_L, 0);
        if (is_pit) {
            adv.px = adv.safe_x;
            p_py[0] = adv.safe_y;
            p_vx[0] = 0;
            p_vy[0] = 0;
            p_ground[0] = 1;
        } else {
            p_vy[0] = -42;
        }
        play_sfx_b1(SFX_HURT);
    } else {
        adv.hp = 0;
        p_alive[0] = 0;
        p_draw[0] = 0;
        p_duck[0] = 0;
        shake_tmr = 12;
        hud_dirty |= 0x01;
        adv_spawn_particle(adv.px + 4, p_py[0] + 4, SPR_PUFF_L, 0);
        adv_spawn_particle(adv.px, p_py[0], SPR_PUFF_S, 0);
        play_sfx_b1(SFX_DEATH);
    }
}

static unsigned char adv_fire_arrow(unsigned char owner, unsigned int wx, unsigned char wy, unsigned char dir, unsigned char kind) {
    unsigned char i, best = 255, max_age = 0;
    for (i = 0; i < MAX_ARROWS; i++) {
        if (a_state[i] == ARROW_FREE) { best = i; break; }
        if (a_state[i] == ARROW_STUCK && a_age[i] >= max_age) { max_age = a_age[i]; best = i; }
    }
    if (best == 255) return 0;
    if (a_state[best] == ARROW_STUCK && a_owner[best] == 0 && p_ammo[0] < MAX_AMMO) {
        p_ammo[0]++;
        hud_dirty |= 1;
    }

    a_state[best] = ARROW_FLYING;
    adv.a_wx[best] = wx;
    a_px[best] = (unsigned char)(wx - adv.cam_x);
    a_py[best] = wy;
    a_subx[best] = 0;
    a_suby[best] = 0;
    if (kind == ARR_BOLT || kind == ARR_LASER) {
        a_vx[best] = adv_dir_vx_b[dir];
        a_vy[best] = adv_dir_vy_b[dir];
    } else if (turbo_mode) {
        a_vx[best] = adv_dir_vx_t[dir];
        a_vy[best] = adv_dir_vy_t[dir];
    } else {
        a_vx[best] = adv_dir_vx[dir];
        a_vy[best] = adv_dir_vy[dir];
    }
    a_owner[best] = owner;
    a_grace[best] = ARROW_GRACE;
    a_dir[best] = dir;
    a_age[best] = 0;
    a_kind[best] = kind;
    a_bounce[best] = (kind == ARR_LASER || kind == ARR_DRILL) ? 3 : 0;
    return 1;
}

static unsigned char adv_append_hud(unsigned char *vbuf, unsigned char pos) {
    unsigned char i;
    vbuf[pos++] = 0x20 | NT_UPD_HORZ;
    vbuf[pos++] = 0x22;
    vbuf[pos++] = (unsigned char)(1 + ADV_MAX_HP + MAX_AMMO);
    for (i = 0; i < ADV_MAX_HP; i++) {
        vbuf[pos++] = (i < adv.hp) ? TILE_HEART_FULL : TILE_HEART_NONE;
    }
    vbuf[pos++] = TILE_EMPTY;
    for (i = 0; i < MAX_AMMO; i++) {
        vbuf[pos++] = (i < p_ammo[0]) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
    }
    if (adv.boss_lock) {
        vbuf[pos++] = 0x20 | NT_UPD_HORZ;
        vbuf[pos++] = 0x34;
        vbuf[pos++] = (unsigned char)(2 + adv.boss_max_hp);
        vbuf[pos++] = 'B';
        vbuf[pos++] = ':';
        for (i = 0; i < adv.boss_max_hp; i++) {
            vbuf[pos++] = (i < adv.boss_hp) ? TILE_HEART_FULL : TILE_HEART_NONE;
        }
    }
    return pos;
}

static void adv_step_player(void) {
    unsigned char pad = pad_cur[0], trig = pad_trig[0];
    unsigned char gnd = p_ground[0], wall = 0, draw = p_draw[0], dash = p_dash[0], duck;
    unsigned char subx = p_subx[0], suby = p_suby[0];
    signed char vx = p_vx[0], vy = p_vy[0];
    signed char accel = turbo_mode ? 7 : MOVE_ACCEL;
    signed char maxvx = turbo_mode ? 32 : MAX_RUN_VX;
    signed char nmaxvx = turbo_mode ? -32 : -MAX_RUN_VX;
    unsigned char dash_len = turbo_mode ? 18 : 28;
    unsigned char t, yt, yb, py = p_py[0], prev_b, c1, c2;
    unsigned int min_x = adv.boss_lock ? (adv.boss_cam_x + 8) : 8;
    unsigned int max_x = ((unsigned int)adv.cols << 3) - 20;
    unsigned int xl, xr;

    if (!p_alive[0]) return;

    zp_i = 0;
    fast_dec_timers();

    if (pad & PAD_LEFT) p_facing[0] = 1;
    else if (pad & PAD_RIGHT) p_facing[0] = 0;
    t = adv_dpad_aim[pad >> 4];
    p_aim[0] = (t == 255) ? (p_facing[0] ? DIR_W : DIR_E) : t;

    if (trig & PAD_B) {
        p_catch[0] = CATCH_FRAMES;
        if (p_ammo[0] > 0) {
            draw = 1;
            play_sfx_b1(SFX_DRAW);
        } else {
            adv_spawn_particle(adv.px + 2, py + 2, SPR_CATCH1, 0);
        }
    }
    if (draw && !(pad & PAD_B)) {
        draw = 0;
        if (p_ammo[0] > 0) {
            unsigned char kind = (p_spec_cnt[0] > 0) ? p_arrtype[0] : ARR_NORMAL;
            if (adv_fire_arrow(0, adv.px + (PLR_W >> 1), py + (PLR_H >> 1) - 1, p_aim[0], kind)) {
                p_ammo[0]--;
                hud_dirty |= 1;
                if (p_spec_cnt[0] > 0) {
                    p_spec_cnt[0]--;
                    if (p_spec_cnt[0] == 0) p_arrtype[0] = ARR_NORMAL;
                }
                play_sfx_b1(SFX_SHOOT);
            }
        }
    }

    if (trig & (PAD_LEFT | PAD_RIGHT)) {
        t = (trig & PAD_LEFT) ? 1 : 2;
        if (p_tap_dir[0] == t && p_tap_tmr[0] > 0 && p_dash_cd[0] == 0) {
            draw = 0;
            dash = DASH_FRAMES;
            p_dash[0] = DASH_FRAMES;
            p_catch[0] = CATCH_FRAMES;
            p_dash_cd[0] = dash_len;
            p_tap_tmr[0] = 0;
            vx = (t == 1) ? -DASH_VX : DASH_VX;
            vy = 0;
            p_facing[0] = (t == 1) ? 1 : 0;
            adv_spawn_particle(adv.px + 2, py + 4, SPR_PUFF_S, 0);
            play_sfx_b1(SFX_DASH);
        } else {
            p_tap_dir[0] = t;
            p_tap_tmr[0] = DASH_TAP_WIN;
        }
    }

    duck = (gnd && (pad & PAD_DOWN) && dash == 0 && !draw) ? 1 : 0;
    p_duck[0] = duck;

    if (dash > 0) {
        vx = p_facing[0] ? -DASH_VX : DASH_VX;
    } else if ((draw && gnd) || duck) {
        if (vx > MOVE_DECEL) vx -= MOVE_DECEL;
        else if (vx < -MOVE_DECEL) vx += MOVE_DECEL;
        else vx = 0;
    } else {
        if (pad & PAD_LEFT) {
            vx -= accel;
            if (vx < nmaxvx) vx = nmaxvx;
        } else if (pad & PAD_RIGHT) {
            vx += accel;
            if (vx > maxvx) vx = maxvx;
        } else {
            if (vx > MOVE_DECEL) vx -= MOVE_DECEL;
            else if (vx < -MOVE_DECEL) vx += MOVE_DECEL;
            else vx = 0;
        }
    }

    /* 16-bit X movement + solid wall collision */
    if (vx != 0) {
        signed int sx = (signed int)subx + vx;
        signed int dx = sx >> 4;
        subx = (unsigned char)(sx & 0x0F);
        if ((signed int)adv.px + dx < (signed int)min_x) {
            adv.px = min_x;
            vx = 0;
        } else {
            adv.px = (unsigned int)((signed int)adv.px + dx);
            if (adv.px > max_x) { adv.px = max_x; vx = 0; }
        }
    }
    xl = adv.px;
    xr = adv.px + (PLR_W - 1);
    yt = py + 2;
    yb = py + (PLR_H - 2);
    if (vx > 0) {
        if (adv_col_at(xr, yt) >= COL_SOLID || adv_col_at(xr, yb) >= COL_SOLID) {
            adv.px = (xr & 0xFFF8U) - PLR_W;
            subx = 15;
            vx = 0;
            if (!gnd) wall = 2;
        }
    } else if (vx < 0) {
        if (adv_col_at(xl, yt) >= COL_SOLID || adv_col_at(xl, yb) >= COL_SOLID) {
            adv.px = (xl & 0xFFF8U) + 8;
            subx = 0;
            vx = 0;
            if (!gnd) wall = 1;
        }
    }
    if (!gnd && wall == 0) {
        if ((pad & PAD_LEFT) && (adv_col_at(adv.px - 1, yt) >= COL_SOLID || adv_col_at(adv.px - 1, yb) >= COL_SOLID)) {
            wall = 1;
            vx = 0;
            subx = 0;
        } else if ((pad & PAD_RIGHT) && (adv_col_at(adv.px + PLR_W, yt) >= COL_SOLID || adv_col_at(adv.px + PLR_W, yb) >= COL_SOLID)) {
            wall = 2;
            vx = 0;
            subx = 15;
        }
    }

    if (gnd) p_coyote[0] = COYOTE_FRAMES;
    else if (p_coyote[0] > 0) p_coyote[0]--;

    if (trig & PAD_A) {
        if ((pad & PAD_DOWN) && gnd && adv_col_at(adv.px + (PLR_W >> 1), py + PLR_H + 1) == COL_ONEWAY) {
            p_drop[0] = 10;
            gnd = 0;
            p_coyote[0] = 0;
        } else {
            p_jbuf[0] = JUMP_BUF_FRAMES;
        }
    } else if (p_jbuf[0] > 0) {
        p_jbuf[0]--;
    }

    if (gnd || wall != 0) p_airjump[0] = 1;
    if (p_jbuf[0] > 0) {
        if (p_coyote[0] > 0) {
            if (dash > 0) {
                dash = 0; p_dash[0] = 0;
                vx = p_facing[0] ? -DASH_VX : DASH_VX;
                adv_spawn_particle(adv.px + 2, py + 8, SPR_SPARK, 0);
            }
            vy = JUMP_VY;
            gnd = 0;
            p_coyote[0] = 0;
            p_jbuf[0] = 0;
            adv_spawn_particle(adv.px + 2, py + 10, SPR_PUFF_S, 0);
            play_sfx_b1(SFX_JUMP);
        } else {
            unsigned char wdir = wall;
            if (wdir == 0 && !gnd) {
                if (adv_col_at(adv.px - 3, yt) >= COL_SOLID || adv_col_at(adv.px - 3, yb) >= COL_SOLID) wdir = 1;
                else if (adv_col_at(adv.px + PLR_W + 2, yt) >= COL_SOLID || adv_col_at(adv.px + PLR_W + 2, yb) >= COL_SOLID) wdir = 2;
            }
            if (wdir != 0) {
                dash = 0; p_dash[0] = 0;
                vy = WALL_JUMP_VY;
                if ((wdir == 1 && ((pad & PAD_LEFT) || ((pad & PAD_UP) && !(pad & PAD_RIGHT)))) ||
                    (wdir == 2 && ((pad & PAD_RIGHT) || ((pad & PAD_UP) && !(pad & PAD_LEFT))))) {
                    vx = (wdir == 1) ? 10 : -10;
                } else {
                    vx = (wdir == 1) ? WALL_JUMP_VX : -WALL_JUMP_VX;
                    p_facing[0] = (wdir == 1) ? 0 : 1;
                }
                p_jbuf[0] = 0;
                adv_spawn_particle(adv.px + 2, py + 6, SPR_PUFF_S, 0);
                play_sfx_b1(SFX_JUMP);
            } else if (p_wings[0] && p_airjump[0]) {
                p_airjump[0] = 0;
                vy = JUMP_VY;
                p_jbuf[0] = 0;
                adv_spawn_particle(adv.px + 2, py + 10, SPR_CATCH1, 0);
                play_sfx_b1(SFX_JUMP);
            }
        }
    }

    if (vy < -22 && !(pad & PAD_A)) vy = -22;
    if (dash > 0) {
        vy = 0;
    } else {
        vy += GRAVITY;
        if (wall != 0 && vy > 0) {
            if (vy > WALL_SLIDE_VY) vy = WALL_SLIDE_VY;
            if ((frame_cnt & 7) == 0) {
                adv_spawn_particle((wall == 1) ? (adv.px - 2) : (adv.px + PLR_W - 4), py + 4, SPR_PUFF_S, 0);
                play_sfx_b1(SFX_SLIDE);
            }
        } else if (vy > MAX_FALL_VY) {
            vy = MAX_FALL_VY;
        }
    }

    /* Y movement + vertical collision (no top/bottom pit wrap in Adventure Mode) */
    prev_b = py + PLR_H;
    {
        signed int sy = (signed int)suby + vy;
        signed int dy = sy >> 4;
        signed int ny = (signed int)py + dy;
        suby = (unsigned char)(sy & 0x0F);
        if (ny < ARENA_Y_TOP) { ny = ARENA_Y_TOP; vy = 0; }
        if (ny > 224) ny = 224;
        py = (unsigned char)ny;
    }
    gnd = 0;
    xl = adv.px + 1;
    xr = adv.px + (PLR_W - 2);
    if (vy < 0) {
        if (adv_col_at(xl, py) >= COL_SOLID || adv_col_at(xr, py) >= COL_SOLID) {
            py = (unsigned char)(((py - ARENA_Y_TOP) & 0xF8) + ARENA_Y_TOP + 8);
            suby = 0;
            vy = 0;
        }
    } else {
        yb = py + PLR_H;
        c1 = adv_col_at(xl, yb);
        c2 = adv_col_at(xr, yb);
        t = (c1 >= COL_SOLID || c2 >= COL_SOLID);
        if (!t && p_drop[0] == 0 && (c1 == COL_ONEWAY || c2 == COL_ONEWAY)) {
            unsigned char ptop = (unsigned char)(((yb - ARENA_Y_TOP) & 0xF8) + ARENA_Y_TOP + 2);
            if (prev_b <= ptop) t = 1;
        }
        if (t) {
            py = (unsigned char)(((yb - ARENA_Y_TOP) & 0xF8) + ARENA_Y_TOP - PLR_H);
            suby = 0;
            vy = 0;
            gnd = 1;
        }
    }

    p_subx[0] = subx;
    p_suby[0] = suby;
    p_vx[0] = vx;
    p_vy[0] = vy;
    p_py[0] = py;
    p_ground[0] = gnd;
    p_wall[0] = wall;
    p_draw[0] = draw;
    p_anim[0]++;

    /* Save safe ledge checkpoint & pit check only outside locked boss chamber */
    if (!adv.boss_lock) {
        if (gnd && adv_col_at(adv.px + 6, py + PLR_H + 1) >= COL_SOLID &&
            adv_col_at(adv.px + 3, py + PLR_H - 2) != COL_SPIKE &&
            adv_col_at(adv.px + 9, py + PLR_H - 2) != COL_SPIKE) {
            adv.safe_x = adv.px;
            adv.safe_y = py;
        }
        if (py >= 216 && adv_col_at(adv.px + 6, 228) == COL_EMPTY) {
            adv_hurt_player(1);
            return;
        }
    }

    /* Spike check (3 HP system, hurts 1 HP & bounces up) */
    if (p_invuln[0] == 0) {
        if (adv_col_at(adv.px + 3, py + PLR_H - 2) == COL_SPIKE ||
            adv_col_at(adv.px + PLR_W - 4, py + PLR_H - 2) == COL_SPIKE ||
            adv_col_at(adv.px + (PLR_W >> 1), py + 3) == COL_SPIKE) {
            adv_hurt_player(0);
            return;
        }
    }
}

static void adv_bomb_splash(unsigned int bx, unsigned char by) {
    unsigned char k;
    for (k = 0; k < MAX_ADV_ENEMIES; k++) {
        if (adv.en_type[k] == EN_NONE) continue;
        if ((unsigned int)(bx + 24 - adv.en_x[k]) <= 48 && ABS_DIFF_LT(by, adv.en_y[k] + 4, 24)) {
            adv.en_type[k] = EN_NONE;
            adv_spawn_particle(adv.en_x[k], adv.en_y[k], SPR_PUFF_L, 2);
        }
    }
    adv_spawn_particle(bx, by, SPR_BLAST, 0);
    play_sfx_b1(SFX_BOMB);
}

static unsigned char adv_emit_tile_clear(unsigned char *vbuf, unsigned char vpos, unsigned char cc, unsigned char cr) {
    unsigned int cadr = ((cc & 32) ? NAMETABLE_B : NAMETABLE_A) + (((unsigned int)(cr + ARENA_ROW_OFF)) << 5) + (cc & 31);
    vbuf[vpos++] = (unsigned char)(cadr >> 8);
    vbuf[vpos++] = (unsigned char)(cadr & 0xFF);
    vbuf[vpos++] = TILE_EMPTY;
    return vpos;
}

static unsigned char adv_step_arrows(unsigned char *vbuf, unsigned char vpos) {
    unsigned char i, k, dir, kind, c1;
    unsigned char any_stuck_onscreen = 0;
    unsigned int old_x, ax, cam0 = adv.cam_x, px0 = adv.px;
    unsigned int world_w = (unsigned int)adv.cols << 3;
    unsigned char old_y, ay, py0 = p_py[0];

    /* Flush any deferred cracked-tile nametable clears from earlier high-traffic frames */
    while (adv.crack_q_cnt > 0 && vpos <= 12) {
        unsigned char qi = --adv.crack_q_cnt;
        unsigned char qc = adv.crack_q_c[qi];
        if ((unsigned int)((((unsigned int)qc << 3) + 7) - cam0) < 279) {
            vpos = adv_emit_tile_clear(vbuf, vpos, qc, adv.crack_q_r[qi]);
        }
    }

    for (i = 0; i < MAX_ARROWS; i++) {
        if (a_state[i] == ARROW_FREE) continue;
        ax = adv.a_wx[i];
        ay = a_py[i];

        if (a_state[i] == ARROW_STUCK) {
            if (a_age[i] != 255) a_age[i]++;
            if ((unsigned int)(ax + 8 - cam0) >= 272 || a_age[i] >= 240) {
                a_state[i] = ARROW_FREE;
                if (p_ammo[0] < MAX_AMMO) {
                    p_ammo[0]++;
                    hud_dirty |= 1;
                }
                continue;
            }
            any_stuck_onscreen = 1;
            if (p_alive[0] && p_ammo[0] < MAX_AMMO &&
                (unsigned int)(ax + 10 - px0) <= 30 &&
                ABS_DIFF_LT(ay, py0 + 7, 12)) {
                p_ammo[0]++;
                a_state[i] = ARROW_FREE;
                hud_dirty |= 1;
                adv_spawn_particle(ax, ay - 3, SPR_SPARK, 0);
                play_sfx_b1(SFX_PICKUP);
            }
            continue;
        }

        /* ARROW_FLYING */
        if (a_owner[i] == 0 && a_grace[i] > 0) a_grace[i]--;
        if (a_age[i] != 255) a_age[i]++;
        kind = a_kind[i];
        old_x = ax;
        old_y = ay;

        if (kind != ARR_BOLT && kind != ARR_LASER && a_age[i] > ARROW_GRAV_DELAY) {
            if (a_vy[i] < 60) a_vy[i] += 2;
        }

        {
            signed int sx = (signed int)a_subx[i] + a_vx[i];
            signed int dx = sx >> 4;
            signed int nx = (signed int)ax + dx;
            signed int sy = (signed int)a_suby[i] + a_vy[i];
            signed int dy = sy >> 4;
            signed int ny = (signed int)ay + dy;
            a_subx[i] = (unsigned char)(sx & 0x0F);
            a_suby[i] = (unsigned char)(sy & 0x0F);

            if (nx < 0 || nx >= (signed int)world_w || ny < ARENA_Y_TOP || ny >= 232 ||
                (unsigned int)(nx + 16 - cam0) >= 296) {
                a_state[i] = ARROW_FREE;
                continue;
            }
            ax = (unsigned int)nx;
            ay = (unsigned char)ny;
            adv.a_wx[i] = ax;
            a_px[i] = (unsigned char)(ax - cam0);
            a_py[i] = ay;
        }

        /* Player hit or Parry/Catch (for enemy bolts or expired grace player arrows) */
        if (p_alive[0] &&
            (unsigned int)(ax - px0) <= PLR_W &&
            ay >= py0 && ay <= py0 + PLR_H &&
            !(a_owner[i] == 0 && a_grace[i] > 0) &&
            !(p_dash[0] >= 3 && p_catch[0] == 0)) {
            if (p_catch[0] > 0 && p_ammo[0] < MAX_AMMO) {
                p_ammo[0]++;
                p_dash_cd[0] = 0;
                p_arrtype[0] = (kind == ARR_BOMB) ? ARR_BOMB : ARR_BOLT;
                if (p_spec_cnt[0] < MAX_AMMO) p_spec_cnt[0]++;
                a_state[i] = ARROW_FREE;
                hud_dirty |= 1;
                adv_spawn_particle(ax, ay - 4, SPR_CATCH2, 0);
                play_sfx_b1(SFX_CATCH);
                continue;
            }
            if (a_owner[i] != 0) {
                a_state[i] = ARROW_FREE;
                adv_hurt_player(0);
                continue;
            }
        }

        /* Player arrows hit Enemies (skipped in locked boss chambers) */
        if (a_owner[i] == 0) {
            unsigned char hit_en = 0;
            if (!adv.boss_lock) {
                for (k = 0; k < MAX_ADV_ENEMIES; k++) {
                    if (adv.en_type[k] == EN_NONE) continue;
                    if ((unsigned int)(ax + 3 - adv.en_x[k]) <= 13 &&
                        ABS_DIFF_LT(ay, adv.en_y[k] + 4, 8)) {
                        hit_en = 1;
                        if (adv.en_hp[k] > 1) {
                            adv.en_hp[k]--;
                        } else {
                            adv.en_type[k] = EN_NONE;
                            adv_spawn_particle(adv.en_x[k], adv.en_y[k], SPR_PUFF_L, 2);
                        }
                        play_sfx_b1(SFX_BREAK);
                        if (kind == ARR_BOMB) {
                            a_state[i] = ARROW_FREE;
                            adv_bomb_splash(ax, ay);
                        } else {
                            a_state[i] = ARROW_FREE;
                            if (p_ammo[0] < MAX_AMMO) {
                                p_ammo[0]++;
                                hud_dirty |= 1;
                            }
                        }
                        break;
                    }
                }
                if (hit_en) continue;
            }

            /* Player arrows hit End Boss (32x32 Sengoku metasprite) */
            if (adv.boss_lock && adv.boss_active && adv.boss_hp > 0 && adv.boss_inv == 0 &&
                (unsigned int)(ax + 3 - adv.boss_x) <= 31 &&
                ay >= adv.boss_y + 2 && ay <= adv.boss_y + 30) {
                unsigned char dmg = (kind == ARR_BOMB) ? 2 : 1;
                if (adv.boss_hp > dmg) adv.boss_hp -= dmg;
                else adv.boss_hp = 0;
                adv.boss_inv = 20;
                hud_dirty |= 2;
                shake_tmr = 6;
                adv_spawn_particle(adv.boss_x + 12, adv.boss_y + 12, (kind == ARR_BOMB) ? SPR_BLAST : SPR_SPARK, 3);
                play_sfx_b1((kind == ARR_BOMB) ? SFX_BOMB : SFX_BREAK);
                /* Drop arrow onto reachable boss arena floor so player never runs dry */
                a_state[i] = ARROW_STUCK;
                a_py[i] = (adv.stage == 0) ? 204 : 196;
                a_vx[i] = 0; a_vy[i] = 0; a_age[i] = 0; a_kind[i] = ARR_NORMAL;
                if (adv.boss_hp == 0) {
                    adv.boss_active = 0;
                    adv.clear = 1;
                    adv_spawn_particle(adv.boss_x + 10, adv.boss_y + 10, SPR_PUFF_L, 3);
                    play_sfx_b1(SFX_WIN);
                }
                continue;
            }
        }

        /* Arrow vs Terrain */
        c1 = adv_col_at(ax, ay);
        if (c1 >= COL_ONEWAY) {
            if (a_owner[i] != 0) {
                a_state[i] = ARROW_FREE;
                continue;
            }
            if (kind == ARR_DRILL && a_bounce[i] > 0 && c1 >= COL_SOLID) {
                if (a_bounce[i] == 3) a_bounce[i] = 2;
                continue;
            }
            if (c1 >= COL_SOLID || c1 == COL_SPIKE ||
                (a_vy[i] > 0 && ((ay - ARENA_Y_TOP) & 7) <= 3)) {
                if (kind == ARR_LASER && a_bounce[i] > 0 && c1 >= COL_SOLID) {
                    unsigned char mask = 0;
                    a_bounce[i]--;
                    if (adv_col_at(old_x, ay) < COL_SOLID) { a_vx[i] = -a_vx[i]; mask = 1; }
                    if (adv_col_at(ax, old_y) < COL_SOLID) { a_vy[i] = -a_vy[i]; mask |= 2; }
                    if (mask == 0) { a_vx[i] = -a_vx[i]; a_vy[i] = -a_vy[i]; }
                    adv.a_wx[i] = old_x;
                    a_py[i] = old_y;
                    dir = (a_vy[i] < -24) ? ((a_vx[i] > 24) ? DIR_NE : ((a_vx[i] < -24) ? DIR_NW : DIR_N)) :
                          ((a_vy[i] > 24) ? ((a_vx[i] > 24) ? DIR_SE : ((a_vx[i] < -24) ? DIR_SW : DIR_S)) :
                                            ((a_vx[i] >= 0) ? DIR_E : DIR_W));
                    a_dir[i] = dir;
                    play_sfx_b1(SFX_CLANG);
                    continue;
                }
                if (c1 == COL_CRACKED) {
                    unsigned char cc = (unsigned char)(ax >> 3);
                    unsigned char cr = (ay - ARENA_Y_TOP) >> 3;
                    arena_map[((unsigned int)cr << 8) + cc] = TILE_EMPTY;
                    if ((unsigned int)((ax + 7) - cam0) < 279) {
                        if (vpos <= 12) {
                            vpos = adv_emit_tile_clear(vbuf, vpos, cc, cr);
                        } else if (adv.crack_q_cnt < 8) {
                            adv.crack_q_c[adv.crack_q_cnt] = cc;
                            adv.crack_q_r[adv.crack_q_cnt] = cr;
                            adv.crack_q_cnt++;
                        }
                    }
                    play_sfx_b1(SFX_BREAK);
                }
                if (kind == ARR_BOMB) {
                    a_state[i] = ARROW_FREE;
                    adv_bomb_splash(ax, ay);
                    continue;
                }
                a_state[i] = ARROW_STUCK;
                a_age[i] = 0;
                a_vx[i] = 0;
                a_vy[i] = 0;
                play_sfx_b1(SFX_STICK);
            }
        } else if (kind == ARR_DRILL && a_bounce[i] == 2) {
            a_bounce[i] = 0;
        }
    }

    /* Anti-softlock quiver recharge if player has 0 arrows and none on-screen */
    if (p_ammo[0] == 0 && !any_stuck_onscreen) {
        adv.recharge_tmr++;
        if (adv.recharge_tmr >= 90) {
            adv.recharge_tmr = 0;
            p_ammo[0] = 1;
            hud_dirty |= 1;
        }
    } else {
        adv.recharge_tmr = 0;
    }

    return vpos;
}

/* Closest 8-way aim direction from (ox, oy) toward player center */
static unsigned char adv_aim_8way_to_p1(unsigned int ox, unsigned char oy) {
    signed int sdx = (signed int)(adv.px + 6) - (signed int)ox;
    signed int sdy = (signed int)(p_py[0] + 7) - (signed int)oy;
    unsigned int adx = (sdx < 0) ? (unsigned int)(-sdx) : (unsigned int)sdx;
    unsigned int ady = (sdy < 0) ? (unsigned int)(-sdy) : (unsigned int)sdy;
    if ((adx >> 1) >= ady) return (sdx >= 0) ? DIR_E : DIR_W;
    if ((ady >> 1) >= adx) return (sdy >= 0) ? DIR_S : DIR_N;
    if (sdy < 0) return (sdx >= 0) ? DIR_NE : DIR_NW;
    return (sdx >= 0) ? DIR_SE : DIR_SW;
}

/* Shared terrain-aware platformer physics (walls, gravity, jumps, one-way drops) for on-foot bosses */
static void adv_step_boss_platformer(unsigned char jump_vy) {
    unsigned int min_bx = adv.boss_cam_x + 8;
    unsigned int max_bx = adv.boss_cam_x + 216;
    signed int nx, ny;
    unsigned int xl, xr;
    unsigned char old_bot, bot, c1, c2, hit;

    if (adv.boss_drop > 0) adv.boss_drop--;

    /* Horizontal step + solid wall collision */
    if (adv.boss_vx != 0) {
        nx = (signed int)adv.boss_x + adv.boss_vx;
        if (nx < (signed int)min_bx) {
            adv.boss_x = min_bx;
            adv.boss_vx = 1;
        } else if (nx > (signed int)max_bx) {
            adv.boss_x = max_bx;
            adv.boss_vx = -1;
        } else {
            adv.boss_x = (unsigned int)nx;
        }
        if (adv.boss_vx > 0) {
            xr = adv.boss_x + 29;
            if (adv_col_at(xr, adv.boss_y + 4) >= COL_SOLID ||
                adv_col_at(xr, adv.boss_y + 26) >= COL_SOLID) {
                adv.boss_x = (xr & 0xFFF8U) - 30;
                if (adv.boss_gnd) { adv.boss_vy = -(signed char)jump_vy; adv.boss_gnd = 0; }
                else adv.boss_vx = -adv.boss_vx;
            }
        } else {
            xl = adv.boss_x + 2;
            if (adv_col_at(xl, adv.boss_y + 4) >= COL_SOLID ||
                adv_col_at(xl, adv.boss_y + 26) >= COL_SOLID) {
                adv.boss_x = (xl & 0xFFF8U) + 6;
                if (adv.boss_gnd) { adv.boss_vy = -(signed char)jump_vy; adv.boss_gnd = 0; }
                else adv.boss_vx = -adv.boss_vx;
            }
        }
    }

    /* Gravity & vertical step */
    if ((frame_cnt & 1) == 0 && adv.boss_vy < 4) adv.boss_vy++;
    old_bot = adv.boss_y + 32;
    ny = (signed int)adv.boss_y + adv.boss_vy;
    if (ny < ARENA_Y_TOP + 8) { ny = ARENA_Y_TOP + 8; adv.boss_vy = 0; }
    if (ny > 192) ny = 192;
    adv.boss_y = (unsigned char)ny;
    adv.boss_gnd = 0;

    xl = adv.boss_x + 4;
    xr = adv.boss_x + 26;
    if (adv.boss_vy < 0) {
        if (adv_col_at(xl, adv.boss_y + 2) >= COL_SOLID ||
            adv_col_at(xr, adv.boss_y + 2) >= COL_SOLID) {
            adv.boss_y = (unsigned char)((((adv.boss_y + 2 - ARENA_Y_TOP) & 0xF8) + ARENA_Y_TOP) + 6);
            adv.boss_vy = 0;
        }
    } else {
        bot = adv.boss_y + 32;
        c1 = adv_col_at(xl, bot);
        c2 = adv_col_at(xr, bot);
        hit = (c1 >= COL_SOLID || c2 >= COL_SOLID);
        if (!hit && adv.boss_drop == 0 && (c1 == COL_ONEWAY || c2 == COL_ONEWAY)) {
            unsigned char ptop = (unsigned char)(((bot - ARENA_Y_TOP) & 0xF8) + ARENA_Y_TOP + 4);
            if (old_bot <= ptop) hit = 1;
        }
        if (hit) {
            adv.boss_y = (unsigned char)((((bot - ARENA_Y_TOP) & 0xF8) + ARENA_Y_TOP) - 32);
            adv.boss_vy = 0;
            adv.boss_gnd = 1;
        }
    }

    /* Grounded boss seeks player vertically across arena platforms */
    if (adv.boss_gnd && p_alive[0]) {
        if (p_py[0] > adv.boss_y + 28 && (frame_cnt & 15) == 0 && adv_col_at(adv.boss_x + 16, adv.boss_y + 33) == COL_ONEWAY) {
            adv.boss_drop = 12;
            adv.boss_gnd = 0;
        } else if (p_py[0] + 18 < adv.boss_y + 16 && (adv.boss_tmr == 18 || adv.boss_tmr == 34)) {
            adv.boss_vy = -(signed char)jump_vy;
            adv.boss_gnd = 0;
        }
    }
}

/* Rotating-firebar tick counters (uchar, wraps every 256 frames; phase =
   (phase0 + (tick >> 3)) & 31). Shared with the bank-2 draw twin; reset per
   stage by adv_load (ADV_BSS has room, unlike banked RAM BSS). */
unsigned char fb_tick[MAX_ADV_HAZARDS];

static void adv_step_enemies_boss(void) {
    unsigned char i;
    unsigned int cam0 = adv.cam_x, px0 = adv.px, ex;
    unsigned char py0 = p_py[0], ey, ay;

    if (!adv.boss_lock) {
    /* Enemies */
    for (i = 0; i < MAX_ADV_ENEMIES; i++) {
        unsigned char et = adv.en_type[i];
        if (et == EN_NONE) continue;
        ex = adv.en_x[i];
        if ((unsigned int)(ex + 24 - cam0) >= 304) continue;
        ey = adv.en_y[i];

        if (et == EN_SLIME) {
            if (adv.en_vx[i] > 0) {
                ex++;
                if (ex >= adv.en_maxx[i]) adv.en_vx[i] = -1;
            } else {
                ex--;
                if (ex <= adv.en_minx[i]) adv.en_vx[i] = 1;
            }
            adv.en_x[i] = ex;
        } else if (et == EN_BAT) {
            if (adv.en_vx[i] != 0) {
                if (adv.en_vx[i] > 0) {
                    ex++;
                    if (ex >= adv.en_maxx[i]) adv.en_vx[i] = -1;
                } else {
                    ex--;
                    if (ex <= adv.en_minx[i]) adv.en_vx[i] = 1;
                }
                adv.en_x[i] = ex;
                if ((frame_cnt & 3) == 0) {
                    ey += ((frame_cnt & 32) ? 1 : -1);
                    adv.en_y[i] = ey;
                }
            } else {
                /* Vertical-patrol guide bat: en_minx/en_maxx hold min_y/max_y */
                if ((frame_cnt & 1) == 0) {
                    if (adv.en_vy[i] >= 0) {
                        ey++;
                        if ((unsigned int)ey >= adv.en_maxx[i]) adv.en_vy[i] = -1;
                    } else {
                        ey--;
                        if ((unsigned int)ey <= adv.en_minx[i]) adv.en_vy[i] = 1;
                    }
                    adv.en_y[i] = ey;
                }
            }
        } else {
            if (adv.en_tmr[i] > 0) {
                adv.en_tmr[i]--;
            } else {
                unsigned char dir;
                if (py0 >= 16 && ey < py0 - 16 &&
                    adv_col_at((px0 < ex) ? (ex - 4) : (ex + 12), ey + 10) < COL_ONEWAY) {
                    dir = (px0 < ex) ? DIR_SW : DIR_SE;
                } else if (ey >= 16 && py0 < ey - 16) {
                    dir = (px0 < ex) ? DIR_NW : DIR_NE;
                } else {
                    dir = (px0 < ex) ? DIR_W : DIR_E;
                }
                adv.en_tmr[i] = 95;
                adv_fire_arrow(4, ex + 4, ey + 3, dir, ARR_BOLT);
            }
        }

        /* Player headstomp or hurt check */
        if (p_alive[0] &&
            (unsigned int)(px0 + PLR_W - ex) <= (PLR_W + 9) &&
            py0 + PLR_H >= ey && py0 <= ey + 9) {
            if (p_vy[0] > 8 && py0 + PLR_H <= ey + 6) {
                p_vy[0] = -46;
                adv.en_type[i] = EN_NONE;
                adv_spawn_particle(ex, ey, SPR_PUFF_L, 2);
                play_sfx_b1(SFX_BREAK);
            } else {
                adv_hurt_player(0);
            }
        }
    }

    /* Moving Sawblades (ah_active==1) & rotating firebars (ah_active!=0,1).
       Firebar packing: ah_minx=center_x, ah_y=center_y, ah_vx=tick speed
       (1/2/4), lo(ah_maxx)=start phase 0..31; fixed 24px arm, tip ball only.
       Both kinds share one hitbox: hazard top-left in ex, its y+4 in ay
       (mirrors tools/adv_gen/validator.py; table is in fixed PRG3). */
    for (i = 0; i < MAX_ADV_HAZARDS; i++) {
        if (!adv.ah_active[i]) continue;
        if (adv.ah_active[i] == HZ_SAW) {
            ex = adv.ah_x[i];
            if (adv.ah_vx[i] > 0) {
                ex++;
                if (ex >= adv.ah_maxx[i]) adv.ah_vx[i] = -1;
            } else {
                ex--;
                if (ex <= adv.ah_minx[i]) adv.ah_vx[i] = 1;
            }
            adv.ah_x[i] = ex;
            ay = adv.ah_y[i] + 4;
        } else {
            fb_tick[i] += adv.ah_vx[i];
            ey = (unsigned char)((adv.ah_maxx[i] + (fb_tick[i] >> 3)) & 31);
            /* Top-left of the drawn tip sprite (bank-2 draws it at -4,-4),
               so the shared sawblade test below lands exactly on the
               visible ball: px in [tip-16, tip+4], |py+7-tip| <= 9. */
            ex = (unsigned int)((int)adv.ah_minx[i] + fb_off[ey] - 4);
            ay = (unsigned char)((int)adv.ah_y[i] + fb_off[(unsigned char)((ey + 8) & 31)]);
        }
        if (p_alive[0] && p_invuln[0] == 0 &&
            (unsigned int)(px0 + PLR_W - ex) <= (PLR_W + 8) &&
            ABS_DIFF_LT(py0 + 7, ay, 10))
            adv_hurt_player(0);
    }

    /* Pickups (Heart / Shield / Wings / Special Arrows) */
    for (i = 0; i < MAX_ADV_PUPS; i++) {
        unsigned char pt = adv.ap_type[i];
        if (pt == PUP_NONE) continue;
        ex = adv.ap_x[i];
        if (p_alive[0] &&
            (unsigned int)(px0 + PLR_W - ex) <= (PLR_W + 10) &&
            ABS_DIFF_LT(py0 + 7, adv.ap_y[i] + 4, 12)) {
            if (pt == PUP_HEART) {
                if (adv.hp >= ADV_MAX_HP) continue;
                adv.hp++;
                hud_dirty |= 1;
            } else if (pt == PUP_SHIELD) {
                p_shield[0] = 1;
            } else if (pt == PUP_WINGS) {
                p_wings[0] = 1;
                p_airjump[0] = 1;
            } else {
                if (pt == PUP_BOMB) p_arrtype[0] = ARR_BOMB;
                else if (pt == PUP_DRILL) p_arrtype[0] = ARR_DRILL;
                else p_arrtype[0] = ARR_BOLT;
                p_spec_cnt[0] = 3;
                if (p_ammo[0] < MAX_AMMO) {
                    p_ammo[0] = MAX_AMMO;
                    hud_dirty |= 1;
                }
            }
            adv.ap_type[i] = PUP_NONE;
            adv_spawn_particle(ex, adv.ap_y[i], SPR_SPARK, 3);
            play_sfx_b1(SFX_POWERUP);
        }
    }
    } /* !adv.boss_lock */

    /* End Boss AI */
    if (adv.boss_lock && adv.boss_active && adv.boss_hp > 0) {
        unsigned int min_bx = adv.boss_cam_x + 12;
        unsigned int max_bx = adv.boss_cam_x + 212;
        if (adv.boss_inv > 0) adv.boss_inv--;
        adv.boss_dir = (adv.px + 6 < adv.boss_x + 16) ? 1 : 0;

        /* Warlord variants reuse the 4 base handlers: Kenshin(4)->Tengu,
           Nobunaga(5)->Shogun via the plain & 3 (IDs chosen for this). */
        { unsigned char bt = (unsigned char)(adv.boss_type & 3);
        if (bt == BOSS_TENGU) {
            /* Daitengu / Kenshin (types 0/5 share Tengu art): airborne boss
               soaring above the arena; Kenshin's only edge is load-time HP/
               palette/first-timer (see adv_load.c), so no extra code here. */
            /* Swooping Daitengu: airborne boss soaring above Dojo platforms */
            if (adv.boss_vx > 0) {
                adv.boss_x += 2;
                if (adv.boss_x >= max_bx) adv.boss_vx = -1;
            } else {
                adv.boss_x -= 2;
                if (adv.boss_x <= min_bx) adv.boss_vx = 1;
            }
            if ((frame_cnt & 1) == 0) {
                if (adv.boss_vy > 0) {
                    adv.boss_y++;
                    if (adv.boss_y >= 152) adv.boss_vy = -1;
                } else {
                    adv.boss_y--;
                    if (adv.boss_y <= 56) adv.boss_vy = 1;
                }
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else {
                adv.boss_tmr = 62;
                adv_fire_arrow(4, adv.boss_x + 14, adv.boss_y + 14,
                    adv_aim_8way_to_p1(adv.boss_x + 16, adv.boss_y + 16), ARR_BOLT);
            }
        } else if (bt == BOSS_SHOGUN) {
            /* Shuten-Doji: Oni Fortress brawler using player-style jumps, Turbo Dash & 8-way aim */
            if (adv.boss_phase == 0) {
                adv.boss_vx = adv.boss_dir ? -1 : 1;
                if (ABS_DIFF_LT(adv.px + 6, adv.boss_x + 16, 40) && adv.boss_gnd) adv.boss_vx = 0;
                adv_step_boss_platformer(5);
                if (adv.boss_tmr > 0) adv.boss_tmr--;
                else {
                    adv.boss_phase = 1;
                    adv.boss_tmr = 22;
                    adv.boss_vx = 0;
                }
            } else if (adv.boss_phase == 1) {
                adv_step_boss_platformer(5);
                if (adv.boss_tmr > 0) adv.boss_tmr--;
                else {
                    adv.boss_phase = 2;
                    adv.boss_tmr = 22;
                    adv.boss_vx = adv.boss_dir ? -3 : 3;
                    adv_fire_arrow(4, adv.boss_x + 14, adv.boss_y + 14,
                        adv_aim_8way_to_p1(adv.boss_x + 16, adv.boss_y + 16), ARR_BOLT);
                }
            } else {
                adv_step_boss_platformer(5);
                if (adv.boss_tmr > 0) adv.boss_tmr--;
                else {
                    adv.boss_phase = 0;
                    adv.boss_tmr = 48;
                }
            }
        } else if (bt == BOSS_OROCHI) {
            /* Yamata-no-Orochi: Torii Shrine agile hunter that leaps tiers and fires 2-bolt volleys */
            if (adv.boss_phase == 0) {
                adv.boss_vx = adv.boss_dir ? -1 : 1;
                adv_step_boss_platformer(5);
                if (adv.boss_tmr > 0) adv.boss_tmr--;
                else {
                    adv.boss_phase = 1;
                    adv.boss_tmr = 16;
                    adv.boss_vx = 0;
                }
            } else {
                adv_step_boss_platformer(5);
                if (adv.boss_tmr > 0) adv.boss_tmr--;
                else {
                    unsigned char adir = adv_aim_8way_to_p1(adv.boss_x + 16, adv.boss_y + 16);
                    unsigned char adir2 = (unsigned char)((adir + 1) & 7);
                    adv.boss_phase = 0;
                    adv.boss_tmr = 44;
                    adv_fire_arrow(4, adv.boss_x + 14, adv.boss_y + 12, adir, ARR_BOLT);
                    adv_fire_arrow(4, adv.boss_x + 14, adv.boss_y + 10, adir2, ARR_BOLT);
                }
            }
        } else {
            /* Tamamo-no-Mae / Yukimura (types 3/7 share Tamamo art): duelists
               with fast leaps, dashes & mid-air 8-way shots; Yukimura differs
               only by load-time HP/palette/opening timer (see adv_load.c). */
            if (adv.boss_phase == 0) {
                adv.boss_vx = adv.boss_dir ? -2 : 2;
                adv_step_boss_platformer(6);
                if (adv.boss_tmr > 0) adv.boss_tmr--;
                else {
                    adv.boss_phase = 1;
                    if (adv.boss_gnd) { adv.boss_vy = -6; adv.boss_gnd = 0; }
                    adv.boss_vx = adv.boss_dir ? -3 : 3;
                    adv.boss_tmr = 26;
                    adv_fire_arrow(4, adv.boss_x + 14, adv.boss_y + 14,
                        adv_aim_8way_to_p1(adv.boss_x + 16, adv.boss_y + 16), ARR_BOLT);
                }
            } else {
                signed char prev_vy = adv.boss_vy;
                adv_step_boss_platformer(6);
                if (prev_vy <= 0 && adv.boss_vy > 0) {
                    adv_fire_arrow(4, adv.boss_x + 14, adv.boss_y + 14,
                        adv_aim_8way_to_p1(adv.boss_x + 16, adv.boss_y + 16), ARR_BOLT);
                }
                if (adv.boss_tmr > 0) adv.boss_tmr--;
                if (adv.boss_gnd && adv.boss_tmr == 0) {
                    adv.boss_phase = 0;
                    adv.boss_tmr = 36;
                }
            }
        }
        } /* shared art handlers selected by (boss_type & 3); warlord IDs alias it */

        /* Player vs Boss collision (headstomp deals 1 damage; body hit hurts player) */
        if (p_alive[0] &&
            adv.px + PLR_W >= adv.boss_x + 2 && adv.px <= adv.boss_x + 28 &&
            p_py[0] + PLR_H >= adv.boss_y + 2 && p_py[0] <= adv.boss_y + 30) {
            if (p_vy[0] > 8 && p_py[0] + PLR_H <= adv.boss_y + 10 && adv.boss_inv == 0) {
                p_vy[0] = -48;
                if (adv.boss_hp > 1) adv.boss_hp--;
                else adv.boss_hp = 0;
                adv.boss_inv = 24;
                hud_dirty |= 2;
                shake_tmr = 6;
                adv_spawn_particle(adv.boss_x + 12, adv.boss_y + 4, SPR_SPARK, 3);
                if (adv.boss_hp == 0) {
                    adv.boss_active = 0;
                    adv.clear = 1;
                    adv_spawn_particle(adv.boss_x + 10, adv.boss_y + 10, SPR_PUFF_L, 3);
                    play_sfx_b1(SFX_WIN);
                } else {
                    play_sfx_b1(SFX_BREAK);
                }
            } else {
                adv_hurt_player(0);
            }
        }
    }
}

void adv_step_b1(unsigned char *vbuf) {
    unsigned char i, vpos = 0;
    unsigned int target_cam;
    unsigned char cam_col;

    adv_c_cols = adv.cols;
    adv_c_lock = adv.boss_lock;
    adv_c_bcol = adv.boss_col;

    adv.time_sub++;
    if (adv.time_sub >= 60) {
        adv.time_sub = 0;
        if (adv.time_sec < 255) adv.time_sec++;
    }

    adv_step_player();

    /* Mid-level Mario-style checkpoint flag trigger */
    if (adv.chk_anim > 0) adv.chk_anim--;
    if (!adv.chk_hit && p_alive[0] && adv.px + PLR_W >= adv.chk_x) {
        adv.chk_hit = 1;
        adv.chk_anim = 14;
        adv_cp_active = 1;
        adv_cp_stage = adv.stage;
        adv_cp_x = adv.chk_x;
        adv_cp_y = adv.chk_y;
        adv.safe_x = adv.chk_x;
        adv.safe_y = adv.chk_y;
        adv_spawn_particle(adv.chk_x + 4, adv.chk_y - 6, SPR_SPARK, 3);
        adv_spawn_particle(adv.chk_x + 4, adv.chk_y + 2, SPR_SPARK, 0);
        play_sfx_b1(SFX_POWERUP);
    }

    /* Camera follow (locks into Boss Arena once cam_x reaches adv.boss_cam_x) */
    if (!adv.boss_lock) {
        target_cam = (adv.px > 104) ? (adv.px - 104) : 0;
        if (target_cam >= adv.boss_cam_x) {
            target_cam = adv.boss_cam_x;
            adv.boss_lock = 1;
            adv_c_lock = 1;
            adv.boss_active = 1;
            hud_dirty |= 2;
        }
        if (target_cam > adv.cam_x + 4) adv.cam_x += 4;
        else if (target_cam + 4 < adv.cam_x) adv.cam_x -= 4;
        else adv.cam_x = target_cam;
    } else if (adv.cam_x < adv.boss_cam_x) {
        adv.cam_x += 4;
        if (adv.cam_x > adv.boss_cam_x) adv.cam_x = adv.boss_cam_x;
    }

    /* Update screen-relative X for player, arrows, particles */
    p_px[0] = (unsigned char)(adv.px - adv.cam_x);

    vpos = adv_step_arrows(vbuf, vpos);
    adv_step_enemies_boss();

    if (adv.boss_lock && adv.cam_x == adv.boss_cam_x) {
        fast_step_particles();
    } else {
        for (i = 0; i < MAX_ARROWS; i++) {
            if (a_state[i] != ARROW_FREE) {
                a_px[i] = (unsigned char)(adv.a_wx[i] - adv.cam_x);
            }
        }
        for (i = 0; i < MAX_PARTICLES; i++) {
            if (pt_tmr[i] > 0) {
                pt_tmr[i]--;
                pt_x[i] = (unsigned char)(adv.pt_wx[i] - adv.cam_x);
            }
        }
    }

    /* Stream 1 nametable column when camera crosses an 8px tile boundary */
    cam_col = (unsigned char)(adv.cam_x >> 3);
    if (cam_col > adv.last_cam_col) {
        adv.last_cam_col = cam_col;
        if (cam_col + 33 < adv.cols) {
            vpos = fast_adv_col_stream(vbuf, vpos, (unsigned char)(cam_col + 33));
        }
    } else if (cam_col < adv.last_cam_col) {
        adv.last_cam_col = cam_col;
        vpos = fast_adv_col_stream(vbuf, vpos, cam_col);
    }

    if (hud_dirty) {
        hud_dirty = 0;
        vpos = adv_append_hud(vbuf, vpos);
    }

    if (vpos > 0) {
        vbuf[vpos] = NT_UPD_EOF;
        set_vram_update(vbuf);
    }
}

void build_match_award_b1(char *out) {
    unsigned char i, pid = 0, best_s = 0, best_c = 0, best_k = 0, best_sh = 0;
    unsigned char si = 0, ci = 0, ki = 0, shi = 0;
    const char *tag = "SURVIVOR";
    char *p;
    for (i = 0; i < MAX_PLAYERS; i++) {
        if (!p_active[i]) continue;
        if (stat_catches[i] > best_c) { best_c = stat_catches[i]; ci = i; }
        if (stat_stomps[i] > best_s)  { best_s = stat_stomps[i];  si = i; }
        if (stat_kills[i] > best_k)   { best_k = stat_kills[i];   ki = i; }
        if (stat_shots[i] > best_sh)  { best_sh = stat_shots[i]; shi = i; }
    }
    if (best_s)       { pid = si; tag = "STOMPER"; }
    else if (best_c)  { pid = ci; tag = "CATCH KING"; }
    else if (best_k)  { pid = ki; tag = "SHARPSHOOTER"; }
    else if (best_sh) { pid = shi; tag = "TRIGGER HAPPY"; }
    out[0] = 'P'; out[1] = '1' + pid; out[2] = ':'; out[3] = ' ';
    p = out + 4;
    while (*tag) *p++ = *tag++;
    *p = '\0';
}
