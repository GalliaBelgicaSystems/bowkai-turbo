#include "game.h"
#include "sfx.h"

/* Global SoA state (fast 6502 8-bit indexed access) */
unsigned char p_active[MAX_PLAYERS];
unsigned char p_alive[MAX_PLAYERS];
unsigned char p_subx[MAX_PLAYERS];
unsigned char p_suby[MAX_PLAYERS];
signed char   p_vx[MAX_PLAYERS];
signed char   p_vy[MAX_PLAYERS];
unsigned char p_px[MAX_PLAYERS];
unsigned char p_py[MAX_PLAYERS];
unsigned char p_facing[MAX_PLAYERS];
unsigned char p_aim[MAX_PLAYERS];
unsigned char p_ground[MAX_PLAYERS];
unsigned char p_wall[MAX_PLAYERS];
unsigned char p_coyote[MAX_PLAYERS];
unsigned char p_jbuf[MAX_PLAYERS];
unsigned char p_drop[MAX_PLAYERS];
unsigned char p_draw[MAX_PLAYERS];
unsigned char p_catch[MAX_PLAYERS];
unsigned char p_ammo[MAX_PLAYERS];
unsigned char p_wins[MAX_PLAYERS];
unsigned char p_anim[MAX_PLAYERS];
unsigned char p_invuln[MAX_PLAYERS];
unsigned char p_aitmr[MAX_PLAYERS];
unsigned char p_aipad[MAX_PLAYERS];
unsigned char p_shield[MAX_PLAYERS];
unsigned char p_wings[MAX_PLAYERS];
unsigned char p_airjump[MAX_PLAYERS];
unsigned char p_arrtype[MAX_PLAYERS];
unsigned char p_spec_cnt[MAX_PLAYERS];

unsigned char a_state[MAX_ARROWS];
unsigned char a_subx[MAX_ARROWS];
unsigned char a_suby[MAX_ARROWS];
signed char   a_vx[MAX_ARROWS];
signed char   a_vy[MAX_ARROWS];
unsigned char a_px[MAX_ARROWS];
unsigned char a_py[MAX_ARROWS];
unsigned char a_owner[MAX_ARROWS];
unsigned char a_grace[MAX_ARROWS];
unsigned char a_dir[MAX_ARROWS];
unsigned char a_age[MAX_ARROWS];
unsigned char a_kind[MAX_ARROWS];

unsigned char pup_type[MAX_PUPS];
unsigned char pup_x[MAX_PUPS];
unsigned char pup_y[MAX_PUPS];
unsigned char pup_tmr[MAX_PUPS];

unsigned char h_active[MAX_HAZARDS];
unsigned char h_x[MAX_HAZARDS];
unsigned char h_y[MAX_HAZARDS];
signed char   h_vx[MAX_HAZARDS];
signed char   h_vy[MAX_HAZARDS];
unsigned char h_minx[MAX_HAZARDS];
unsigned char h_maxx[MAX_HAZARDS];
unsigned char h_miny[MAX_HAZARDS];
unsigned char h_maxy[MAX_HAZARDS];

unsigned char pt_tmr[MAX_PARTICLES];
unsigned char pt_x[MAX_PARTICLES];
unsigned char pt_y[MAX_PARTICLES];
unsigned char pt_tile[MAX_PARTICLES];
unsigned char pt_pal[MAX_PARTICLES];

unsigned char game_state = STATE_TITLE;
unsigned char state_timer = 0;
unsigned char round_num = 1;
unsigned char arena_idx = ARENA_DOJO;
unsigned char arena_opt = 0;     /* 0..5=arena, 6=CYCLE ALL */
unsigned char target_wins = 3;
unsigned char bot_diff = BOT_MEDIUM;
unsigned char music_on = 1;
unsigned char slot_cfg[MAX_PLAYERS] = { SLOT_HUMAN, SLOT_HUMAN, SLOT_OFF, SLOT_OFF };
unsigned char winner_id = 255;
unsigned char frame_cnt = 0;
unsigned char shake_tmr = 0;
unsigned char hud_dirty = 1;

unsigned char pad_cur[MAX_PLAYERS];
unsigned char pad_prev[MAX_PLAYERS];
unsigned char pad_trig[MAX_PLAYERS];

static unsigned char trade_tmr = 0;
static unsigned char menu_cursor = 0;
static unsigned char vram_buf[64];
static const unsigned char bit_mask[4] = { 1, 2, 4, 8 };

/* Palettes */
static const unsigned char bg_pal[16] = {
    0x0F, 0x07, 0x16, 0x37, /* Pal 0: Cedar, Vermilion, Cream (Wood/Torii/Text) */
    0x0F, 0x0A, 0x19, 0x20, /* Pal 1: Forest, Bamboo/Moss, White Stone */
    0x0F, 0x01, 0x11, 0x30, /* Pal 2: Indigo, Steel/Spikes, Silver */
    0x0F, 0x08, 0x27, 0x30  /* Pal 3: Umber, Gold, White (UI/Stars) */
};

static const unsigned char spr_pal[16] = {
    0x0F, 0x0F, 0x16, 0x37, /* P1: Crimson */
    0x0F, 0x0F, 0x12, 0x30, /* P2: Cobalt Blue */
    0x0F, 0x0F, 0x1A, 0x37, /* P3: Jade Green */
    0x0F, 0x0F, 0x27, 0x30  /* P4: Imperial Gold */
};

/* 8-way arrow velocities (8-bit 4.4 fixed point, <= 3.75 px/frame) */
static const signed char dir_vx[8] = { 60,  42,   0, -42, -60, -42,  0, 42 };
static const signed char dir_vy[8] = {  0, -42, -60, -42,   0,  42, 60, 42 };

/* 8-way aim reticle 8-bit unsigned offsets (already includes +2,+3 center offset) */
static const unsigned char aim_px_ox[8] = { 15, 12, 2, 248, 245, 248, 2, 12 };
static const unsigned char aim_px_oy[8] = { 3, 249, 246, 249, 3, 13, 16, 13 };

#define PUT_SPR(sx, sy, tile, attr) do { \
    zp_sx = (sx); \
    zp_sy = (sy); \
    zp_st = (tile); \
    zp_sa = (attr); \
    fast_spr(); \
} while (0)

void spawn_particle(unsigned char x, unsigned char y, unsigned char tile, unsigned char pal) {
    unsigned char i;
    for (i = 0; i < MAX_PARTICLES; i++) {
        if (pt_tmr[i] == 0) {
            pt_tmr[i] = 14;
            pt_x[i] = x;
            pt_y[i] = y;
            pt_tile[i] = tile;
            pt_pal[i] = pal;
            return;
        }
    }
}

static void bank0_sfx(unsigned char id) {
    mmc1_set_bank(0);
    sfx_trigger_b0(id);
}

static void bank0_bgm(unsigned char track) {
    mmc1_set_bank(0);
    bgm_start_b0(music_on ? track : BGM_OFF);
}

static void kill_player(unsigned char idx) {
    if (!p_alive[idx] || p_invuln[idx] > 0) return;
    if (p_shield[idx]) {
        /* TowerFall Mirror Shield absorbs 1 lethal hit and grants brief invulnerability */
        p_shield[idx] = 0;
        p_invuln[idx] = 28;
        if (p_py[idx] >= 184) p_vy[idx] = -44;
        shake_tmr = 6;
        spawn_particle(p_px[idx] + 2, p_py[idx] + 2, SPR_CATCH2, idx);
        spawn_particle(p_px[idx] + 2, p_py[idx] + 2, SPR_SPARK, idx);
        bank0_sfx(SFX_SHIELD);
        return;
    }
    p_alive[idx] = 0;
    p_draw[idx] = 0;
    shake_tmr = 10;
    hud_dirty |= bit_mask[idx];
    spawn_particle(p_px[idx] + 4, p_py[idx] + 4, SPR_PUFF_L, idx);
    spawn_particle(p_px[idx], p_py[idx], SPR_PUFF_S, idx);
    bank0_sfx(SFX_DEATH);
}

static void detonate_bomb(unsigned char bx, unsigned char by, unsigned char owner) {
    unsigned char k;
    spawn_particle(bx - 6, by - 6, SPR_BLAST, owner);
    spawn_particle(bx + 2, by + 2, SPR_BLAST, owner);
    shake_tmr = 8;
    bank0_sfx(SFX_BOMB);
    for (k = 0; k < MAX_PLAYERS; k++) {
        if (p_active[k] && p_alive[k] && p_invuln[k] == 0) {
            if (ABS_DIFF_LT(p_px[k] + 6, bx, 22) && ABS_DIFF_LT(p_py[k] + 7, by, 22)) {
                kill_player(k);
            }
        }
    }
}

/* D-pad nibble (pad >> 4) -> 8-way aim direction (255 = use facing) */
static const unsigned char dpad_to_aim[16] = {
    255,   DIR_N, DIR_S,  DIR_N,
    DIR_W, DIR_NW, DIR_SW, DIR_W,
    DIR_E, DIR_NE, DIR_SE, DIR_E,
    255,   DIR_N, DIR_S,  255
};

static const signed char dir_vx_bolt[8] = { 63,  45,   0, -45, -63, -45,  0, 45 };
static const signed char dir_vy_bolt[8] = {  0, -45, -63, -45,   0,  45, 63, 45 };

static void fire_arrow(unsigned char owner) {
    unsigned char i, best = 255, max_age = 0;
    unsigned char d = p_aim[owner];
    unsigned char sx, sy, kind = ARR_NORMAL;

    if (p_ammo[owner] == 0) return;

    for (i = 0; i < MAX_ARROWS; i++) {
        if (a_state[i] == ARROW_FREE) {
            best = i;
            break;
        }
        if (a_state[i] == ARROW_STUCK && a_age[i] >= max_age) {
            max_age = a_age[i];
            best = i;
        }
    }
    if (best == 255) return;

    DEC_U8(p_ammo, owner);
    hud_dirty |= bit_mask[owner];

    if (p_spec_cnt[owner] > 0) {
        kind = p_arrtype[owner];
        DEC_U8(p_spec_cnt, owner);
        if (p_spec_cnt[owner] == 0) p_arrtype[owner] = ARR_NORMAL;
    }

    sx = p_px[owner] + (PLR_W >> 1);
    sy = p_py[owner] + (PLR_H >> 1) - 1;

    a_state[best] = ARROW_FLYING;
    a_px[best] = sx;
    a_py[best] = sy;
    a_subx[best] = 0;
    a_suby[best] = 0;
    a_vx[best] = (kind == ARR_BOLT) ? dir_vx_bolt[d] : dir_vx[d];
    a_vy[best] = (kind == ARR_BOLT) ? dir_vy_bolt[d] : dir_vy[d];
    a_owner[best] = owner;
    a_grace[best] = ARROW_GRACE;
    a_dir[best] = d;
    a_age[best] = 0;
    a_kind[best] = kind;

    bank0_sfx(SFX_SHOOT);
}

#define u_i zp_i
static unsigned char u_j, u_pad, u_trig, u_prev_b, u_gnd, u_wall, u_draw;
static unsigned char u_xl, u_xr, u_yt, u_yb, u_px, u_py, u_subx, u_suby, u_c1, u_c2, u_t;
static signed char u_vx, u_vy;

void update_players(void) {
    for (u_i = 0; u_i < MAX_PLAYERS; u_i++) {
        if (!p_active[u_i] || !p_alive[u_i]) continue;

        u_pad = pad_cur[u_i];
        u_trig = pad_trig[u_i];
        u_px = p_px[u_i];
        u_py = p_py[u_i];
        u_subx = p_subx[u_i];
        u_suby = p_suby[u_i];
        u_vx = p_vx[u_i];
        u_vy = p_vy[u_i];
        u_gnd = p_ground[u_i];
        u_draw = p_draw[u_i];

        DEC_U8(p_invuln, u_i);
        DEC_U8(p_catch, u_i);
        DEC_U8(p_drop, u_i);

        /* Facing & 8-direction aiming via 16-byte lookup table */
        if (u_pad & PAD_LEFT) p_facing[u_i] = 1;
        else if (u_pad & PAD_RIGHT) p_facing[u_i] = 0;
        u_t = dpad_to_aim[u_pad >> 4];
        p_aim[u_i] = (u_t == 255) ? (p_facing[u_i] ? DIR_W : DIR_E) : u_t;

        /* B button: catch parry window + draw/fire bow */
        if (u_trig & PAD_B) {
            p_catch[u_i] = CATCH_FRAMES;
            if (p_ammo[u_i] > 0) {
                u_draw = 1;
                bank0_sfx(SFX_DRAW);
            } else {
                spawn_particle(u_px + 2, u_py + 2, SPR_CATCH1, u_i);
            }
        }
        if (u_draw && !(u_pad & PAD_B)) {
            u_draw = 0;
            fire_arrow(u_i);
        }

        /* Horizontal acceleration */
        if (u_draw && u_gnd) {
            if (u_vx > MOVE_DECEL) u_vx -= MOVE_DECEL;
            else if (u_vx < -MOVE_DECEL) u_vx += MOVE_DECEL;
            else u_vx = 0;
        } else {
            if (u_pad & PAD_LEFT) {
                u_vx -= MOVE_ACCEL;
                if (u_vx < -MAX_RUN_VX) u_vx = -MAX_RUN_VX;
            } else if (u_pad & PAD_RIGHT) {
                u_vx += MOVE_ACCEL;
                if (u_vx > MAX_RUN_VX) u_vx = MAX_RUN_VX;
            } else {
                if (u_vx > MOVE_DECEL) u_vx -= MOVE_DECEL;
                else if (u_vx < -MOVE_DECEL) u_vx += MOVE_DECEL;
                else u_vx = 0;
            }
        }

        /* X movement via fast 6502 4.4 + wall collision */
        if (u_vx != 0) {
            zp_px = u_px;
            zp_py = u_py;
            zp_subx = u_subx;
            zp_vx = u_vx;
            zp_vy = 0;
            fast_move_4_4();
            u_px = zp_px;
            u_subx = zp_subx;
        }
        u_wall = 0;

        u_xl = u_px;
        u_xr = u_px; u_xr += (PLR_W - 1);
        u_yt = u_py; u_yt += 2;
        u_yb = u_py; u_yb += (PLR_H - 2);

        if (u_vx > 0) {
            if (FAST_COL(u_xr, u_yt) == COL_SOLID || FAST_COL(u_xr, u_yb) == COL_SOLID) {
                u_px = (unsigned char)(u_xr & 0xF8);
                u_px -= PLR_W;
                u_subx = 15;
                u_vx = 0;
                if (!u_gnd) u_wall = 2;
            }
        } else if (u_vx < 0) {
            if (FAST_COL(u_xl, u_yt) == COL_SOLID || FAST_COL(u_xl, u_yb) == COL_SOLID) {
                u_px = (unsigned char)(u_xl & 0xF8);
                u_px += 8;
                u_subx = 0;
                u_vx = 0;
                if (!u_gnd) u_wall = 1;
            }
        }

        /* Coyote time & Jump buffering */
        if (u_gnd) p_coyote[u_i] = COYOTE_FRAMES;
        else DEC_U8(p_coyote, u_i);

        if (u_trig & PAD_A) {
            if ((u_pad & PAD_DOWN) && u_gnd) {
                if (FAST_COL((unsigned char)(u_px + (PLR_W >> 1)), (unsigned char)(u_py + PLR_H + 1)) == COL_ONEWAY) {
                    p_drop[u_i] = 10;
                    u_gnd = 0;
                    p_coyote[u_i] = 0;
                } else {
                    p_jbuf[u_i] = JUMP_BUF_FRAMES;
                }
            } else {
                p_jbuf[u_i] = JUMP_BUF_FRAMES;
            }
        } else {
            DEC_U8(p_jbuf, u_i);
        }

        /* Jump / Wall-Jump / Wings Double-Jump */
        if (u_gnd || u_wall != 0) p_airjump[u_i] = 1;
        if (p_jbuf[u_i] > 0) {
            if (p_coyote[u_i] > 0) {
                u_vy = JUMP_VY;
                u_gnd = 0;
                p_coyote[u_i] = 0;
                p_jbuf[u_i] = 0;
                spawn_particle(u_px + 2, u_py + 10, SPR_PUFF_S, u_i);
                bank0_sfx(SFX_JUMP);
            } else if (u_wall != 0) {
                u_vy = WALL_JUMP_VY;
                u_vx = (u_wall == 1) ? WALL_JUMP_VX : -WALL_JUMP_VX;
                p_facing[u_i] = (u_wall == 1) ? 0 : 1;
                p_jbuf[u_i] = 0;
                spawn_particle(u_px + 2, u_py + 6, SPR_PUFF_S, u_i);
                bank0_sfx(SFX_JUMP);
            } else if (p_wings[u_i] && p_airjump[u_i]) {
                p_airjump[u_i] = 0;
                u_vy = JUMP_VY;
                p_jbuf[u_i] = 0;
                spawn_particle(u_px + 2, u_py + 10, SPR_CATCH1, u_i);
                bank0_sfx(SFX_JUMP);
            }
        }

        /* Variable jump cut */
        if (u_vy < -22 && !(u_pad & PAD_A)) u_vy = -22;

        /* Gravity & Wall-slide clamp */
        u_vy += GRAVITY;
        if (u_wall != 0 && u_vy > WALL_SLIDE_VY) u_vy = WALL_SLIDE_VY;
        else if (u_vy > MAX_FALL_VY) u_vy = MAX_FALL_VY;

        /* Y movement via fast 6502 4.4 + wrap + vertical collision */
        u_prev_b = u_py; u_prev_b += PLR_H;
        zp_py = u_py;
        zp_suby = u_suby;
        zp_vx = 0;
        zp_vy = u_vy;
        fast_move_4_4();
        u_py = zp_py;
        u_suby = zp_suby;
        u_gnd = 0;

        u_xl = u_px; u_xl += 1;
        u_xr = u_px; u_xr += (PLR_W - 2);

        if (u_vy < 0) {
            if (FAST_COL(u_xl, u_py) == COL_SOLID || FAST_COL_SAMEY(u_xr) == COL_SOLID) {
                u_py -= ARENA_Y_TOP;
                u_py &= 0xF8;
                u_py += (ARENA_Y_TOP + 8);
                u_suby = 0;
                u_vy = 0;
            }
        } else {
            u_yb = u_py; u_yb += PLR_H;
            u_c1 = FAST_COL(u_xl, u_yb);
            if (u_c1 == COL_SOLID) {
                u_t = 1;
            } else {
                u_c2 = FAST_COL_SAMEY(u_xr);
                u_t = (u_c2 == COL_SOLID);
                if (!u_t && p_drop[u_i] == 0 && (u_c1 == COL_ONEWAY || u_c2 == COL_ONEWAY)) {
                    u_t = u_yb; u_t -= ARENA_Y_TOP; u_t &= 0xF8; u_t += (ARENA_Y_TOP + 2);
                    u_t = (u_prev_b <= u_t) ? 1 : 0;
                }
            }
            if (u_t) {
                u_py = u_yb; u_py -= ARENA_Y_TOP; u_py &= 0xF8; u_py += (ARENA_Y_TOP - PLR_H);
                u_suby = 0;
                u_vy = 0;
                u_gnd = 1;
            }
        }

        /* Store back before hazard/stomp checks */
        p_subx[u_i] = u_subx;
        p_suby[u_i] = u_suby;
        p_vx[u_i] = u_vx;
        p_vy[u_i] = u_vy;
        p_px[u_i] = u_px;
        p_py[u_i] = u_py;
        p_ground[u_i] = u_gnd;
        p_wall[u_i] = u_wall;
        p_draw[u_i] = u_draw;

        /* Hazard checks (only when vulnerable) */
        if (p_invuln[u_i] == 0) {
            if (arena_idx != ARENA_DOJO && (u_py >= 184 || u_py < 34)) {
                if (FAST_COL((unsigned char)(u_px + 3), (unsigned char)(u_py + PLR_H - 2)) == COL_SPIKE ||
                    FAST_COL_SAMEY((unsigned char)(u_px + PLR_W - 4)) == COL_SPIKE ||
                    FAST_COL((unsigned char)(u_px + (PLR_W >> 1)), (unsigned char)(u_py + 3)) == COL_SPIKE) {
                    kill_player(u_i);
                    continue;
                }
            }

            if (h_active[0]) {
                u_t = u_py; u_t += 12; u_t -= h_y[0];
                if (u_t < 19) {
                    u_c1 = u_px; u_c1 += 10; u_c1 -= h_x[0];
                    if (u_c1 < 17) { kill_player(u_i); continue; }
                }
            }
            if (h_active[1]) {
                u_t = u_py; u_t += 12; u_t -= h_y[1];
                if (u_t < 19) {
                    u_c1 = u_px; u_c1 += 10; u_c1 -= h_x[1];
                    if (u_c1 < 17) { kill_player(u_i); continue; }
                }
            }
        }

        /* Headstomp check */
        if (u_vy > 10) {
            u_yb = u_py; u_yb += PLR_H;
            for (u_j = 0; u_j < MAX_PLAYERS; u_j++) {
                if (u_j != u_i && p_alive[u_j] && p_invuln[u_j] == 0) {
                    u_c1 = u_px; u_c1 -= p_px[u_j]; u_c1 += 10;
                    if (u_c1 < 21) {
                        u_c2 = p_py[u_j];
                        u_t = u_c2; u_t += 7;
                        if (u_yb >= u_c2 && u_yb <= u_t) {
                            p_vy[u_i] = -44;
                            kill_player(u_j);
                        }
                    }
                }
            }
        }

        INC_U8(p_anim, u_i);
    }
}

void update_arrows(void) {
    u_c2 = 0;
    for (u_j = 0; u_j < MAX_PLAYERS; u_j++) {
        if (p_alive[u_j] && p_ammo[u_j] < MAX_AMMO) { u_c2 = 1; break; }
    }

    for (u_i = 0; u_i < MAX_ARROWS; u_i++) {
        u_t = a_state[u_i];
        if (u_t == ARROW_FREE) continue;

        u_c1 = a_age[u_i];
        if (u_c1 != 255) { u_c1++; a_age[u_i] = u_c1; }

        if (u_t == ARROW_STUCK) {
            if (!u_c2 || ((u_i ^ frame_cnt) & 3)) continue;
            zp_px = a_px[u_i];
            zp_py = a_py[u_i];
            u_j = fast_arrow_pickup();
            if (u_j < MAX_PLAYERS) {
                INC_U8(p_ammo, u_j);
                a_state[u_i] = ARROW_FREE;
                hud_dirty |= bit_mask[u_j];
                spawn_particle(zp_px - 3, zp_py - 3, SPR_SPARK, u_j);
                bank0_sfx(SFX_PICKUP);
            }
            continue;
        }

        /* ARROW_FLYING (8-bit 4.4 single step <= 3.94 px/frame; Bolt arrows ignore gravity) */
        DEC_U8(a_grace, u_i);
        u_vx = a_vx[u_i];
        u_vy = a_vy[u_i];
        if (a_kind[u_i] != ARR_BOLT && u_c1 > ARROW_GRAV_DELAY) {
            u_vy += 2;
            if (u_vy > 60) u_vy = 60;
            a_vy[u_i] = u_vy;
            if (!(u_c1 & 3)) {
                if (u_vy < -24)      a_dir[u_i] = (u_vx > 24) ? DIR_NE : ((u_vx < -24) ? DIR_NW : DIR_N);
                else if (u_vy > 24)  a_dir[u_i] = (u_vx > 24) ? DIR_SE : ((u_vx < -24) ? DIR_SW : DIR_S);
                else                 a_dir[u_i] = (u_vx >= 0) ? DIR_E : DIR_W;
            }
        }

        zp_px = a_px[u_i];
        zp_py = a_py[u_i];
        zp_subx = a_subx[u_i];
        zp_suby = a_suby[u_i];
        zp_vx = u_vx;
        zp_vy = u_vy;
        fast_move_4_4();

        zp_st = a_owner[u_i];
        zp_sa = a_grace[u_i];
        u_j = fast_arrow_hit();
        if (u_j < MAX_PLAYERS) {
            if (p_catch[u_j] > 0 && p_ammo[u_j] < MAX_AMMO) {
                INC_U8(p_ammo, u_j);
                if (a_kind[u_i] != ARR_NORMAL) {
                    p_arrtype[u_j] = a_kind[u_i];
                    if (p_spec_cnt[u_j] < MAX_AMMO) INC_U8(p_spec_cnt, u_j);
                }
                a_state[u_i] = ARROW_FREE;
                hud_dirty |= bit_mask[u_j];
                spawn_particle(zp_px - 4, zp_py - 4, SPR_CATCH2, u_j);
                spawn_particle(zp_px - 4, zp_py - 4, SPR_SPARK, u_j);
                bank0_sfx(SFX_CATCH);
            } else {
                a_state[u_i] = ARROW_FREE;
                if (a_kind[u_i] == ARR_BOMB) {
                    detonate_bomb(zp_px, zp_py, a_owner[u_i]);
                } else {
                    kill_player(u_j);
                }
            }
            continue;
        }

        u_c1 = FAST_COL(zp_px, zp_py);
        if (u_c1 != COL_EMPTY &&
            (u_c1 == COL_SOLID || u_c1 == COL_SPIKE ||
            (u_c1 == COL_ONEWAY && u_vy > 0 && ((zp_py - ARENA_Y_TOP) & 7) <= 3))) {
            if (a_kind[u_i] == ARR_BOMB) {
                a_state[u_i] = ARROW_FREE;
                detonate_bomb(zp_px, zp_py, a_owner[u_i]);
                continue;
            }
            if (u_vx > 0) zp_px -= 2; else if (u_vx < 0) zp_px += 2;
            if (u_vy > 0) zp_py -= 2; else if (u_vy < 0) zp_py += 2;
            a_state[u_i] = ARROW_STUCK;
            a_age[u_i] = 0;
            a_vx[u_i] = 0;
            a_vy[u_i] = 0;
            spawn_particle(zp_px - 4, zp_py - 4, SPR_PUFF_S, a_owner[u_i]);
            bank0_sfx(SFX_STICK);
        }

        a_px[u_i] = zp_px;
        a_py[u_i] = zp_py;
        a_subx[u_i] = zp_subx;
        a_suby[u_i] = zp_suby;
    }
}

static void update_powerups(void) {
    u_i = frame_cnt & 1; /* Check 1 pedestal per frame to keep CPU budget lean */
    u_t = pup_type[u_i];
    if (u_t == PUP_NONE) {
        if ((frame_cnt & 2) == 0 && pup_tmr[u_i] > 0) {
            DEC_U8(pup_tmr, u_i);
            if (pup_tmr[u_i] == 0) {
                pup_type[u_i] = (unsigned char)((rand8() & 3) + 1);
                spawn_particle(pup_x[u_i], pup_y[u_i], SPR_SPARK, 3);
            }
        }
        return;
    }

    u_px = pup_x[u_i];
    u_py = pup_y[u_i];
    for (u_j = 0; u_j < MAX_PLAYERS; u_j++) {
        if (!p_alive[u_j]) continue;
        if (ABS_DIFF_LT(p_px[u_j] + 2, u_px, 13) && ABS_DIFF_LT(p_py[u_j] + 3, u_py, 14)) {
            if (u_t == PUP_SHIELD) {
                p_shield[u_j] = 1;
            } else if (u_t == PUP_WINGS) {
                p_wings[u_j] = 1;
                p_airjump[u_j] = 1;
            } else {
                p_arrtype[u_j] = (u_t == PUP_BOMB) ? ARR_BOMB : ARR_BOLT;
                p_spec_cnt[u_j] = 2;
                if (p_ammo[u_j] < MAX_AMMO) {
                    p_ammo[u_j] += 2;
                    if (p_ammo[u_j] > MAX_AMMO) p_ammo[u_j] = MAX_AMMO;
                    hud_dirty |= bit_mask[u_j];
                }
            }
            pup_type[u_i] = PUP_NONE;
            pup_tmr[u_i] = 120;
            spawn_particle(u_px, u_py, SPR_SPARK, u_j);
            bank0_sfx(SFX_POWERUP);
            return;
        }
    }
}

static void update_hazards(void) {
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

static void update_particles(void) {
    unsigned char i;
    for (i = 0; i < MAX_PARTICLES; i++) {
        DEC_U8(pt_tmr, i);
    }
}

static const unsigned char hud_nt_lsb[4] = { 0x23, 0x2B, 0x33, 0x3B };

static void refresh_hud_vram(void) {
    static unsigned char r_i, r_pos, r_mask, r_am;
    if (!hud_dirty) return;
    r_mask = hud_dirty;
    hud_dirty = 0;
    r_pos = 0;

    for (r_i = 0; r_i < MAX_PLAYERS; r_i++) {
        if (!(r_mask & bit_mask[r_i]) || slot_cfg[r_i] == SLOT_OFF) continue;

        /* Row 1: NTADR_A((i<<3)+3, 1) is always $20xx */
        vram_buf[r_pos++] = 0x20 | NT_UPD_HORZ;
        vram_buf[r_pos++] = hud_nt_lsb[r_i];
        vram_buf[r_pos++] = 4;
        vram_buf[r_pos++] = '0' + p_wins[r_i];
        if (!p_alive[r_i]) {
            vram_buf[r_pos++] = TILE_SKULL;
            vram_buf[r_pos++] = TILE_EMPTY;
            vram_buf[r_pos++] = TILE_EMPTY;
        } else {
            r_am = p_ammo[r_i];
            vram_buf[r_pos++] = (r_am > 0) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
            vram_buf[r_pos++] = (r_am > 1) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
            vram_buf[r_pos++] = (r_am > 2) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
        }
    }
    if (r_pos > 0) {
        vram_buf[r_pos] = NT_UPD_EOF;
        set_vram_update(vram_buf);
    }
}

static const unsigned char aim_tile[8] = {
    SPR_AIM_R, SPR_AIM_UR, SPR_AIM_U, SPR_AIM_UR,
    SPR_AIM_R, SPR_AIM_UR, SPR_AIM_U, SPR_AIM_UR
};
static const unsigned char aim_flip[8] = {
    0, 0, 0, OAM_FLIP_H,
    OAM_FLIP_H, OAM_FLIP_H | OAM_FLIP_V, OAM_FLIP_V, OAM_FLIP_V
};

static unsigned char d_idx, d_sx, d_sy, d_base, d_attr, d_d, d_ht;
static void draw_archer_oam(void) {
    if (!p_active[d_idx]) return;

    d_sx = p_px[d_idx]; d_sx -= PLR_OX;
    d_sy = p_py[d_idx]; d_sy -= (PLR_OY + 1);
    d_attr = d_idx;

    if (!p_alive[d_idx]) {
        if (game_state == STATE_ROUND_END || game_state == STATE_MATCH_END) {
            d_base = SPR_DEAD;
        } else {
            return;
        }
    } else {
        if (p_invuln[d_idx] > 0 && (frame_cnt & 2)) return;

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

    if (p_alive[d_idx] && p_catch[d_idx] > 0) {
        d_d = (p_catch[d_idx] & 4) ? SPR_CATCH1 : SPR_CATCH2;
        zp_sx = d_sx; zp_sx += 4;
        zp_sy = d_sy; zp_sy += 3;
        zp_st = d_d;
        zp_sa = d_idx;
        fast_spr();
    }

    if (p_alive[d_idx] && p_ammo[d_idx] > 0) {
        d_d = p_aim[d_idx];
        zp_sx = p_px[d_idx]; zp_sx += aim_px_ox[d_d];
        zp_sy = p_py[d_idx]; zp_sy += aim_px_oy[d_d];
        if (p_draw[d_idx]) {
            zp_st = aim_tile[d_d];
            zp_sa = d_idx | aim_flip[d_d];
        } else {
            zp_st = SPR_AIM_DOT;
            zp_sa = d_idx;
        }
        fast_spr();
    }

    if (p_alive[d_idx]) {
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
    }

    if (game_state == STATE_MATCH_END && d_idx == winner_id && p_alive[d_idx]) {
        zp_sx = d_sx; zp_sx += 4;
        zp_sy = d_sy; zp_sy -= 9;
        zp_st = SPR_CROWN;
        zp_sa = 3;
        fast_spr();
    }
}

static const unsigned char arrow_tile[8] = {
    SPR_ARROW_R, SPR_ARROW_UR, SPR_ARROW_U, SPR_ARROW_UR,
    SPR_ARROW_R, SPR_ARROW_UR, SPR_ARROW_U, SPR_ARROW_UR
};

static const unsigned char pup_tiles[5] = { 0, SPR_PUP_SHIELD, SPR_PUP_WINGS, SPR_PUP_BOMB, SPR_PUP_BOLT };
static const unsigned char pup_pals[5]  = { 0, 1, 2, 0, 3 };

void render_sprites(void) {
    static unsigned char prev_spr = 0;

    spr_idx = 0;

    if (game_state == STATE_TITLE) {
        oam_hide_rest(0);
        prev_spr = 0;
        return;
    }

    d_base = frame_cnt & 3;
    for (u_i = 0; u_i < MAX_PLAYERS; u_i++) {
        d_idx = (d_base + u_i) & 3;
        if (p_active[d_idx]) draw_archer_oam();
    }

    for (u_i = 0; u_i < MAX_ARROWS; u_i++) {
        d_base = a_state[u_i];
        if (d_base == ARROW_FREE) continue;

        if (d_base == ARROW_FLYING && a_kind[u_i] == ARR_BOMB && (frame_cnt & 2)) {
            d_ht = SPR_BOMB_FLIGHT;
            d_attr = a_owner[u_i];
        } else if (d_base == ARROW_STUCK && ((frame_cnt ^ u_i) & 31) == 0) {
            d_ht = SPR_GLINT;
            d_attr = a_owner[u_i];
        } else {
            d_d = a_dir[u_i];
            d_ht = arrow_tile[d_d];
            d_attr = (a_kind[u_i] == ARR_BOLT) ? 3 : a_owner[u_i];
            d_attr |= aim_flip[d_d];
        }
        zp_sx = a_px[u_i]; zp_sx -= 4;
        zp_sy = a_py[u_i]; zp_sy -= 4;
        zp_st = d_ht;
        zp_sa = d_attr;
        fast_spr();
    }

    d_d = (frame_cnt & 8) ? 1 : 0;
    if (pup_type[0]) PUT_SPR(pup_x[0], (unsigned char)(pup_y[0] - d_d), pup_tiles[pup_type[0]], pup_pals[pup_type[0]]);
    if (pup_type[1]) PUT_SPR(pup_x[1], (unsigned char)(pup_y[1] - d_d), pup_tiles[pup_type[1]], pup_pals[pup_type[1]]);

    d_ht = (frame_cnt & 4) ? SPR_SHURIKEN1 : SPR_SHURIKEN2;
    if (h_active[0]) {
        PUT_SPR(h_x[0], h_y[0], d_ht, 0);
    }
    if (h_active[1]) {
        PUT_SPR(h_x[1], h_y[1], d_ht, 0);
    }

    for (u_i = 0; u_i < MAX_PARTICLES; u_i++) {
        if (pt_tmr[u_i] > 0) {
            PUT_SPR(pt_x[u_i], pt_y[u_i], pt_tile[u_i], pt_pal[u_i]);
        }
    }

    u_i = spr_idx;
    while (u_i < prev_spr) {
        OAM_BUF[u_i] = 0xFF;
        u_i += 4;
    }
    prev_spr = spr_idx;
}

static void start_round(void) {
    char rbuf[16];
    ppu_off();
    set_vram_update(NULL);
    mmc1_set_bank(0);
    draw_hud_static_b0();
    load_arena_b0(arena_idx);
    rbuf[0] = 'R'; rbuf[1] = 'O'; rbuf[2] = 'U'; rbuf[3] = 'N'; rbuf[4] = 'D'; rbuf[5] = ' ';
    if (round_num >= 10) {
        rbuf[6] = '0' + (round_num / 10);
        rbuf[7] = '0' + (round_num % 10);
        rbuf[8] = '\0';
    } else {
        rbuf[6] = '0' + round_num;
        rbuf[7] = '\0';
    }
    draw_banner_b0(rbuf, arena_name_b0(arena_idx));
    hud_dirty = 0x0F;
    trade_tmr = 0;
    shake_tmr = 0;
    game_state = STATE_ROUND_IN;
    state_timer = 50;
    ppu_on_all();
    refresh_hud_vram();
    bank0_bgm(BGM_BATTLE);
}

static void clear_banner_reload_arena(void) {
    ppu_off();
    set_vram_update(NULL);
    mmc1_set_bank(0);
    restore_banner_area_b0(arena_idx);
    ppu_on_all();
}

static void start_match(void) {
    unsigned char i, cnt = 0;
    for (i = 0; i < MAX_PLAYERS; i++) {
        p_wins[i] = 0;
        if (slot_cfg[i] != SLOT_OFF) cnt++;
    }
    if (cnt < 2) {
        if (slot_cfg[0] == SLOT_OFF) slot_cfg[0] = SLOT_HUMAN;
        if (slot_cfg[1] == SLOT_OFF) slot_cfg[1] = SLOT_CPU;
    }
    round_num = 1;
    arena_idx = (arena_opt < ARENA_COUNT) ? arena_opt : ARENA_DOJO;
    start_round();
}

static void enter_title(void) {
    ppu_off();
    set_vram_update(NULL);
    oam_clear();
    shake_tmr = 0;
    scroll(0, 0);
    mmc1_set_bank(0);
    draw_title_screen_b0();
    update_title_cursor_b0(menu_cursor);
    game_state = STATE_TITLE;
    ppu_on_all();
    bank0_bgm(BGM_TITLE);
}

static void handle_title_input(void) {
    unsigned char trig = pad_trig[0];
    unsigned char old_cursor = menu_cursor;
    unsigned char opt_changed = 0;

    if (trig & PAD_UP) {
        menu_cursor = (menu_cursor == 0) ? 8 : (menu_cursor - 1);
        bank0_sfx(SFX_MENU);
    } else if (trig & PAD_DOWN) {
        menu_cursor = (menu_cursor == 8) ? 0 : (menu_cursor + 1);
        bank0_sfx(SFX_MENU);
    }

    if ((trig & (PAD_LEFT | PAD_RIGHT)) && menu_cursor < 8) {
        signed char d = (trig & PAD_RIGHT) ? 1 : -1;
        if (menu_cursor < 4) {
            slot_cfg[menu_cursor] = (unsigned char)((slot_cfg[menu_cursor] + 3 + d) % 3);
        } else if (menu_cursor == 4) {
            arena_opt = (unsigned char)((arena_opt + 7 + d) % 7);
        } else if (menu_cursor == 5) {
            target_wins = (target_wins == 3) ? 5 : 3;
        } else if (menu_cursor == 6) {
            bot_diff = (unsigned char)((bot_diff + 3 + d) % 3);
        } else {
            music_on = !music_on;
            bank0_bgm(BGM_TITLE);
        }
        opt_changed = 1;
        bank0_sfx(SFX_MENU);
    }

    if ((trig & PAD_START) || ((trig & PAD_A) && menu_cursor == 8)) {
        bank0_sfx(SFX_ACCEPT);
        start_match();
        return;
    }

    if (menu_cursor != old_cursor || opt_changed) {
        mmc1_set_bank(0);
        build_title_vram_update_b0(vram_buf, old_cursor, menu_cursor, opt_changed);
        set_vram_update(vram_buf);
    }
}

static void poll_all_pads(void) {
    unsigned char i;
    unsigned char raw[4];
    pad_poll4(raw);
    for (i = 0; i < MAX_PLAYERS; i++) {
        pad_prev[i] = pad_cur[i];
        pad_cur[i] = raw[i];
        pad_trig[i] = (unsigned char)((raw[i] ^ pad_prev[i]) & raw[i]);
    }
}

void main(void) {
    unsigned char i;

    ppu_off();
    pal_bg(bg_pal);
    pal_spr(spr_pal);
    bank_bg(0);
    bank_spr(1);

    mmc1_set_bank(0);
    sfx_init_b0();

    enter_title();

    while (1) {
        ppu_wait_nmi();
        set_vram_update(NULL);
        frame_cnt++;

        if (shake_tmr > 0) {
            shake_tmr--;
            scroll((shake_tmr & 2) ? 2 : 0, (shake_tmr & 1) ? 2 : 0);
        } else {
            scroll(0, 0);
        }

        poll_all_pads();
        if (pad_trig[0]) {
            set_rand(((unsigned int)(frame_cnt | 1)) | ((unsigned int)pad_cur[0] << 8));
        }

        if (game_state == STATE_TITLE) {
            handle_title_input();
        } else if (game_state == STATE_ROUND_IN) {
            state_timer--;
            if (state_timer == 0) {
                clear_banner_reload_arena();
                ppu_wait_nmi();
                poll_all_pads();
                game_state = STATE_PLAY;
                render_sprites();
                mmc1_set_bank(0);
                sfx_update_b0();
                continue;
            }
        } else if (game_state == STATE_PLAY) {
            unsigned char alive_cnt = 0;
            unsigned char last_alive = 255;

            if ((pad_cur[0] & PAD_SELECT) && (pad_trig[0] & PAD_START)) {
                enter_title();
                continue;
            }
            if (pad_trig[0] & PAD_START) {
                game_state = STATE_PAUSED;
                mmc1_set_bank(0);
                bgm_pause_b0(1);
                set_vram_update(NULL);
                ppu_off();
                draw_banner_b0("PAUSED", "START:GO   SELECT:MENU");
                ppu_on_all();
                continue;
            }

            mmc1_set_bank(1);
            bot_update_all_b1();
            mmc1_set_bank(0);
            for (i = 0; i < MAX_PLAYERS; i++) {
                if (p_active[i] == SLOT_CPU) {
                    pad_trig[i] = (unsigned char)((pad_cur[i] ^ pad_prev[i]) & pad_cur[i]);
                }
            }

            update_hazards();
            update_players();
            update_arrows();
            update_powerups();
            update_particles();
            refresh_hud_vram();

            for (i = 0; i < MAX_PLAYERS; i++) {
                if (p_active[i] && p_alive[i]) {
                    alive_cnt++;
                    last_alive = i;
                }
            }
            if (alive_cnt <= 1) {
                trade_tmr++;
                if (trade_tmr >= 35) {
                    winner_id = (alive_cnt == 1) ? last_alive : 255;
                    if (winner_id < MAX_PLAYERS) {
                        p_wins[winner_id]++;
                        hud_dirty |= bit_mask[winner_id];
                    }
                    if (winner_id < MAX_PLAYERS && p_wins[winner_id] >= target_wins) {
                        char wbuf[16] = "P1 CHAMPION!";
                        wbuf[1] = '1' + winner_id;
                        game_state = STATE_MATCH_END;
                        set_vram_update(NULL);
                        ppu_off();
                        mmc1_set_bank(0);
                        draw_banner_b0(wbuf, "START:REMATCH SEL:MENU");
                        ppu_on_all();
                        refresh_hud_vram();
                        bank0_bgm(BGM_VICTORY);
                        bank0_sfx(SFX_WIN);
                    } else {
                        char rbuf[16] = "P1 WINS ROUND!";
                        game_state = STATE_ROUND_END;
                        state_timer = 85;
                        set_vram_update(NULL);
                        if (winner_id == 255) {
                            ppu_off();
                            mmc1_set_bank(0);
                            draw_banner_b0("ROUND DRAW!", "NEXT ROUND...");
                            ppu_on_all();
                        } else {
                            rbuf[1] = '1' + winner_id;
                            ppu_off();
                            mmc1_set_bank(0);
                            draw_banner_b0(rbuf, "NEXT ROUND...");
                            ppu_on_all();
                        }
                        refresh_hud_vram();
                        bank0_sfx(SFX_WIN);
                    }
                }
            }
        } else if (game_state == STATE_ROUND_END) {
            update_particles();
            state_timer--;
            if (state_timer == 0) {
                round_num++;
                if (arena_opt == ARENA_COUNT) {
                    arena_idx = (arena_idx + 1) % ARENA_COUNT;
                }
                start_round();
            }
        } else if (game_state == STATE_MATCH_END) {
            update_particles();
            if (pad_trig[0] & PAD_START) {
                bank0_sfx(SFX_ACCEPT);
                start_match();
            } else if (pad_trig[0] & PAD_SELECT) {
                bank0_sfx(SFX_MENU);
                enter_title();
            }
        } else if (game_state == STATE_PAUSED) {
            if (pad_trig[0] & PAD_START) {
                mmc1_set_bank(0);
                bgm_pause_b0(0);
                clear_banner_reload_arena();
                game_state = STATE_PLAY;
            } else if (pad_trig[0] & PAD_SELECT) {
                enter_title();
            }
        }

        render_sprites();
        mmc1_set_bank(0);
        sfx_update_b0();
    }
}
